"""Import des photos d'un objet : copie dans <input>/<id>/original/, à l'identique, avec un manifeste.

Les fichiers d'origine ne sont jamais modifiés ni supprimés. Chaque copie est vérifiée par son empreinte
SHA-256, calculée pendant la lecture de la source ; un fichier déjà importé (même empreinte) n'est pas recopié.
Le disque de données est en exFAT : noms insensibles à la casse, d'où le contrôle des noms en minuscules.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import unicodedata
import shutil
from pathlib import Path

VIDEO_EXTENSIONS = {"mp4", "mov", "m4v", "avi", "mkv", "mts", "3gp", "webm"}
MANIFEST = "import.json"


def slugify(name: str) -> str:
    """Identifiant d'objet : minuscules ASCII, chiffres, tirets et tirets bas."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9_]+", "-", text).strip("-_")
    return text or "objet"


def extract_zip(archive: Path, staging: Path, accepted: set[str], *, free_margin_bytes: int = 2 << 30) -> dict:
    """Sort d'une archive .zip les seules images acceptées, à plat dans `staging` (jamais hors de ce dossier).

    Les noms gardent leur dernier élément ; deux images de même nom dans des sous-dossiers différents sont
    départagées par le nom du sous-dossier. Refuse l'archive si le disque n'a pas la place.
    """
    import zipfile

    archive, staging = Path(archive), Path(staging)
    with zipfile.ZipFile(archive) as zf:
        members = [m for m in zf.infolist() if not m.is_dir()]
        keep, ignored = [], []
        for m in members:
            parts = Path(m.filename.replace("\\", "/")).parts
            name = parts[-1] if parts else ""
            if not name or name.startswith(".") or "__MACOSX" in parts:
                continue
            if name.lower().rsplit(".", 1)[-1] in accepted and "." in name:
                keep.append((m, parts))
            else:
                ignored.append({"file": m.filename, "reason": "pas une photo acceptée"})
        need = sum(m.file_size for m, _ in keep)
        staging.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(staging).free - need < free_margin_bytes:
            raise ValueError(f"{archive.name} : {need / 2**30:.1f} Gio à extraire, pas assez de place")
        used: set[str] = set()
        for m, parts in keep:
            name = parts[-1]
            if name.lower() in used:
                name = "_".join(parts[-2:]) if len(parts) > 1 else name
                stem, dot, ext = name.rpartition(".")
                n = 2
                while name.lower() in used:
                    name, n = f"{stem}-{n}.{ext}", n + 1
            used.add(name.lower())
            with zf.open(m) as src, open(staging / name, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
    return {"archive": archive.name, "photos": len(keep), "bytes": need, "ignored": ignored}


def list_sources(sources: list[Path], accepted: set[str]) -> tuple[list[Path], list[dict]]:
    """Fichiers acceptés (dans l'ordre des noms) et fichiers laissés de côté, avec la raison."""
    files: list[Path] = []
    ignored: list[dict] = []
    for src in sources:
        src = Path(src)
        if src.is_dir():
            candidates = sorted((p for p in src.iterdir() if p.is_file()), key=lambda p: p.name.lower())
        elif src.is_file():
            candidates = [src]
        else:
            ignored.append({"file": str(src), "reason": "introuvable"})
            continue
        for p in candidates:
            ext = p.suffix.lower().lstrip(".")
            if p.name.startswith("."):
                continue
            if ext in accepted:
                files.append(p)
            elif ext in VIDEO_EXTENSIONS:
                ignored.append({"file": p.name, "reason": "vidéo : la donner elle-même à la commande import"})
            else:
                ignored.append({"file": p.name, "reason": "format non accepté"})
    return files, ignored


def read_manifest(object_dir: Path) -> dict | None:
    path = Path(object_dir) / MANIFEST
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _copy_with_hash(src: Path, dst: Path) -> tuple[str, int]:
    """Copie `src` vers `dst` en un seul passage de lecture ; renvoie (sha256, taille)."""
    digest, size = hashlib.sha256(), 0
    part = dst.with_name(dst.name + ".part")
    with open(src, "rb") as fin, open(part, "wb") as fout:
        while chunk := fin.read(2**22):
            digest.update(chunk)
            fout.write(chunk)
            size += len(chunk)
        fout.flush()
        os.fsync(fout.fileno())
    if part.stat().st_size != size:
        part.unlink()
        raise OSError(f"copie incomplète de {src.name}")
    os.replace(part, dst)
    try:  # la date de prise de vue du fichier est gardée quand le disque le permet
        st = src.stat()
        os.utime(dst, (st.st_atime, st.st_mtime))
    except OSError:
        pass
    return digest.hexdigest(), size


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(2**22):
            digest.update(chunk)
    return digest.hexdigest()


def import_photos(sources: list[Path], object_dir: Path, accepted: set[str], *, object_id: str,
                  origins: dict[str, dict] | None = None, log=print) -> dict:
    """Copie les photos de `sources` (dossiers ou fichiers) dans `object_dir/original/` et tient le manifeste.

    Relancé sur un objet existant, il n'ajoute que les photos nouvelles. `origins` donne, par nom de fichier,
    la provenance à noter à la place du chemin de la source (image tirée d'une vidéo : vidéo et instant).
    """
    object_dir = Path(object_dir)
    original = object_dir / "original"
    files, ignored = list_sources(sources, accepted)
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    manifest = read_manifest(object_dir) or {"id": object_id, "created": now, "photos": []}
    known_hashes = {p["sha256"]: p["name"] for p in manifest["photos"]}
    used_names = {p["name"].lower() for p in manifest["photos"]}
    added, duplicates = [], []
    if files:
        original.mkdir(parents=True, exist_ok=True)
    for src in files:
        digest = _sha256(src)
        if digest in known_hashes:
            duplicates.append({"file": src.name, "same_as": known_hashes[digest]})
            continue
        name, n = src.name, 1
        while name.lower() in used_names:  # même nom, autre contenu : on numérote
            n += 1
            name = f"{src.stem}_{n}{src.suffix}"
        copied, size = _copy_with_hash(src, original / name)
        if copied != digest:
            (original / name).unlink()
            raise OSError(f"{src.name} a changé pendant la copie")
        entry = {"name": name, "source": str(src.resolve()), "bytes": size, "sha256": digest, "imported": now}
        if origins and src.name in origins:
            entry.pop("source")
            entry["origin"] = origins[src.name]
        manifest["photos"].append(entry)
        known_hashes[digest] = name
        used_names.add(name.lower())
        added.append(name)
        log(f"importée : {name} ({size / 2**20:.1f} Mio)")
    manifest["photos"].sort(key=lambda p: p["name"].lower())
    manifest["updated"] = now
    manifest["last_import"] = {"when": now, "added": added, "duplicates": duplicates, "ignored": ignored}
    if manifest["photos"]:
        object_dir.mkdir(parents=True, exist_ok=True)
        (object_dir / MANIFEST).write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    return manifest
