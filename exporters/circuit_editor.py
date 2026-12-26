"""Envoi d'un objet fini à l'éditeur de circuits (3D Buggy) : un paquet déposé dans sa boîte de dépôt.

L'éditeur de circuits (dépôt du site, tools/circuit-editor) ne lit pas le disque de données de la Factory. La
Factory dépose donc, dans un dossier partagé de cet ordinateur (config/settings.yaml, `circuit_editor.inbox` :
un dossier réservé aux paquets sur le disque externe, que l'éditeur ouvre en lecture et en écriture par Chrome),
un paquet par objet, que l'éditeur lit et marque pris, comme il le fait déjà pour les demandes d'amélioration
de la médiathèque (geomedia/requests/).

    <inbox>/<sorte>.json       le paquet (format ci-dessous), écrit d'un coup (fichier .part renommé)
    <inbox>/<sorte>.png        l'image du modèle et de sa recette (from_mesh.py --picture)
    <inbox>/<sorte>-apercu.png l'aperçu du modèle complet

Paquet, version 1 :

    {"v": 1, "type": "chantrea-object", "kind": "<sorte>", "name": "…", "revision": 1,
     "made": "<ISO 8601 UTC>", "by": "chantrea-3d-factory", "credit": "Chantrea Systems",
     "recipe": {…recette, telle que dans FORMAT.md « Objets faits de données »…},
     "landmark": {"id", "kind", "lat", "lon", "heading", "size", "photo", "osm", "added"} ou null,
     "position": {"source_kind": "gps"|"osm"|"manual", "source": "…", "uncertainty_m": 2.0,
                  "attribution": "© OpenStreetMap contributors (ODbL)" ou absent} ou null,
     "model": {"factory_ref", "method", "measured", "scale", "size_m", "parts", "cost", "f_score", "game_check"},
     "picture": "<sorte>.png", "preview": "<sorte>-apercu.png",
     "status": "new", "taken": null}

L'éditeur écrit en retour "status": "taken" (ou "refused") et "taken": {"date", "note"}, en ne remplaçant que ces
deux entrées dans le texte, pour que git ne voie changer que deux lignes : elles restent donc au premier niveau,
et le fichier est écrit par json.dumps(indent=1, ensure_ascii=False). Si ce format change, l'éditeur réécrit le
fichier entier. Un nouvel envoi de la
même sorte remplace le paquet, avec "revision" + 1 et "status": "new".

Un envoi dont rien n'a changé (même recette, même position, mêmes images) ne réécrit rien : la révision et la
réponse de l'éditeur restent. Sinon chaque clic sur « Envoyer » remettait à « new » un paquet déjà pris, et
l'éditeur le présentait de nouveau comme arrivé (vu les 16 et 17 décembre : cinq révisions identiques).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from pathlib import Path

from exporters import buggy

FORMAT_VERSION = 1
# Ce qui change d'un envoi à l'autre sans que le contenu change : ne compte pas pour dire « rien n'a changé ».
VOLATILE = ("made", "revision", "status", "taken", "refused")


def inbox(cfg: dict) -> Path:
    raw = (cfg.get("circuit_editor") or {}).get("inbox") or "~/.local/share/editeur-circuits-depot"
    return Path(os.path.expanduser(str(raw)))


def _on_mounted_disk(path: Path) -> bool:
    """Un chemin sous /run/media, /media ou /mnt doit être sur un disque monté, pas dans le dossier système."""
    path = path.resolve()
    if not str(path).startswith(("/run/media/", "/media/", "/mnt/")):
        return True
    p = path
    while not os.path.ismount(p):
        p = p.parent
    return str(p) not in ("/", "/run", "/run/media", "/media", "/mnt")


def package(cfg: dict, ref: str, *, with_landmark: bool = True) -> dict:
    """Le paquet d'un modèle fini qui a sa recette 3D Buggy (sans l'écrire)."""
    from processing import geolocation

    export, meta_path, meta = buggy.model_folder(cfg, ref)
    block = (meta.get("adapters") or {}).get(buggy.TARGET)
    if not block:
        raise ValueError("pas de recette 3D Buggy pour ce modèle : la faire d'abord (chantrea-3d recipe)")
    recipe_file = export / block["files"]["recipe"]
    kinds = json.loads(recipe_file.read_text(encoding="utf-8")).get("kinds") or {}
    kind = block["kind"]
    if not re.fullmatch(r"[a-z0-9_]{1,48}", kind or ""):
        raise ValueError(f"sorte {kind!r} refusée par l'éditeur : [a-z0-9_], 48 caractères au plus")
    if kind not in kinds:
        raise ValueError(f"la recette {recipe_file.name} ne contient pas la sorte {kind!r}")
    loc = meta.get("location") or {}
    mark = geolocation.landmark(loc, kind=kind, photo=(loc.get("gps") or {}).get("first_photo"),
                                added=time.strftime("%Y-%m-%d")) if with_landmark else None
    game = block.get("game") or {}
    return {
        "v": FORMAT_VERSION, "type": "chantrea-object", "kind": kind, "name": block.get("name") or meta.get("name"),
        "made": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by": "chantrea-3d-factory",
        "credit": buggy.credit(cfg),
        "recipe": {**kinds[kind], "by": kinds[kind].get("by") or buggy.credit(cfg)[:40]},
        "landmark": mark,
        "position": None if not mark else {k: loc.get(k) for k in ("source_kind", "source", "uncertainty_m",
                                                                    "attribution") if loc.get(k) is not None},
        "model": {"factory_ref": meta.get("id") or export.parent.name, "method": meta.get("method"),
                  "measured": meta.get("measured"), "scale": block.get("scale"), "size_m": block.get("size_m"),
                  "parts": block.get("parts"), "cost": block.get("cost"), "f_score": block.get("f_score"),
                  "game_check": {k: game.get(k) for k in ("ok", "parts", "parts_kept", "game_revision")} if game else None},
        "picture": f"{kind}.png", "preview": f"{kind}-apercu.png",
        "status": "new", "taken": None,
        "_files": {"picture": export / block["files"]["picture"], "preview": export / "preview.png"},
    }


def _content(pkg: dict) -> dict:
    return {k: v for k, v in pkg.items() if k not in VOLATILE and not k.startswith("_")}


def _settle(pkg: dict, previous: dict | None) -> tuple[dict, dict]:
    """Met un paquet tout juste construit dans l'état où il serait écrit, et rend aussi ses fichiers d'image : un
    monument déjà envoyé garde sa date d'ajout, une image absente est notée absente."""
    files = pkg.pop("_files")
    if pkg["landmark"] and ((previous or {}).get("landmark") or {}).get("added"):
        pkg["landmark"]["added"] = previous["landmark"]["added"]
    for key in ("picture", "preview"):
        if not files[key].is_file():
            pkg[key] = None
    return pkg, files


def _same(pkg: dict, files: dict, previous: dict | None, box: Path) -> bool:
    """Vrai si la boîte contient déjà exactement ce paquet, images comprises."""
    import filecmp

    if not previous or _content(pkg) != _content(previous):
        return False
    for key in ("picture", "preview"):
        if pkg.get(key) and not ((box / pkg[key]).is_file() and filecmp.cmp(files[key], box / pkg[key], shallow=False)):
            return False
    return True


def delivery(cfg: dict, kind: str | None, ref: str | None = None) -> dict | None:
    """Où en est le dernier envoi de cette sorte : révision, date d'envoi, réponse de l'éditeur. None si rien
    n'a été envoyé, ou si la boîte est inaccessible (disque absent).

    Avec `ref` (le modèle regardé) : `changed` dit si ce modèle a changé depuis l'envoi (recette, position,
    images), et `other` nomme le modèle envoyé quand ce n'est pas celui-ci (deux modèles de la même sorte).
    """
    if not kind or not re.fullmatch(r"[a-z0-9_]{1,48}", kind):
        return None
    try:
        pkg = json.loads((inbox(cfg) / f"{kind}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    answer = pkg.get("taken") or pkg.get("refused") or {}
    out = {"kind": kind, "revision": pkg.get("revision"), "made": pkg.get("made"),
           "status": pkg.get("status") or "new", "answered": answer.get("date"), "note": answer.get("note"),
           "landmark": pkg.get("landmark") is not None}
    if ref:
        try:
            fresh, files = _settle(package(cfg, ref), pkg)
            sent_ref = (pkg.get("model") or {}).get("factory_ref")
            if sent_ref and sent_ref != fresh["model"]["factory_ref"]:
                out["other"] = sent_ref
            else:
                # Parti sans position alors que le modèle en a une : si elle existait déjà à l'envoi, c'était
                # voulu (case « monument fixe » décochée) et seul le reste est comparé.
                if pkg.get("landmark") is None and fresh["landmark"] is not None and not _located_since(cfg, ref, pkg):
                    fresh, files = _settle(package(cfg, ref, with_landmark=False), pkg)
                out["changed"] = not _same(fresh, files, pkg, inbox(cfg))
        except (OSError, ValueError, KeyError):
            pass   # modèle illisible ou sans recette : on dit seulement où en est l'envoi
    return out


def _located_since(cfg: dict, ref: str, previous: dict) -> bool:
    """Vrai si la fiche du modèle a été réécrite après l'envoi `previous` (sa position peut donc dater d'après)."""
    import calendar

    meta_path = buggy.model_folder(cfg, ref)[1]
    try:
        sent = calendar.timegm(time.strptime(previous.get("made") or "", "%Y-%m-%dT%H:%M:%SZ"))
    except ValueError:
        return True
    return meta_path.stat().st_mtime > sent


def send(cfg: dict, ref: str, *, with_landmark: bool = True, again: bool = False) -> tuple[Path, dict]:
    """Dépose le paquet dans la boîte de l'éditeur. Rend (chemin du paquet, paquet).

    Si la boîte contient déjà exactement ce paquet, rien n'est écrit : le paquet rendu est celui de la boîte
    (sa révision, la réponse de l'éditeur), avec `_unchanged`. `again` force un nouvel envoi du même contenu.
    """
    pkg = package(cfg, ref, with_landmark=with_landmark)     # un modèle sans recette est refusé avant tout
    box = inbox(cfg)
    # Le dossier est créé s'il manque, mais jamais son parent : disque externe absent = envoi refusé, plutôt
    # qu'un dépôt écrit ailleurs (dans le point de montage vide, par exemple).
    if not box.parent.is_dir() or not _on_mounted_disk(box.parent):
        raise OSError(f"boîte de dépôt inaccessible : {box.parent} absent ou disque non monté")
    target = box / f"{pkg['kind']}.json"
    try:
        previous = json.loads(target.read_text(encoding="utf-8")) if target.is_file() else None
    except ValueError:
        previous = None                                       # paquet illisible : il sera remplacé
    pkg, files = _settle(pkg, previous)
    if not again and _same(pkg, files, previous, box):
        return target, {**previous, "_unchanged": True, "_git": "rien à enregistrer"}
    box.mkdir(exist_ok=True)
    keep_editor_answers(box)
    pkg["revision"] = (previous or {}).get("revision", 0) + 1
    for key in ("picture", "preview"):
        if pkg[key]:
            shutil.copyfile(files[key], box / (pkg[key] + ".part"))
            os.replace(box / (pkg[key] + ".part"), box / pkg[key])
    tmp = target.with_name(target.name + ".part")
    tmp.write_text(json.dumps(pkg, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, target)
    pkg["_git"] = keep_in_git(box, [target.name] + [pkg[k] for k in ("picture", "preview") if pkg.get(k)],
                              f"Envoi {pkg['kind']}, révision {pkg['revision']}")
    return target, pkg


def keep_editor_answers(box: Path) -> None:
    """Avant d'écrire un paquet : garder dans git les réponses de l'éditeur, que le nouvel envoi remplacerait."""
    import subprocess

    if (box / ".git").exists():
        try:
            _commit_editor_answers(box, ["git", "-C", str(box), "-c", "core.fileMode=false"], set())
        except (OSError, subprocess.SubprocessError):
            pass   # git indisponible : keep_in_git le dira


def _commit_editor_answers(box: Path, git: list[str], skip: set[str]) -> None:
    """Commit à part des réponses de l'éditeur : il réécrit `status` et `taken` d'un paquet sans faire de commit.

    Seuls les paquets suivis, modifiés, lisibles et dont l'état n'est plus « new » sont pris, avant qu'un nouvel envoi
    de la même sorte ne les remplace : l'historique garde ainsi la prise ou le refus.
    """
    import subprocess

    out = subprocess.run(git + ["status", "--porcelain", "-z", "--", "*.json"], capture_output=True, text=True,
                         timeout=60).stdout
    answers = []
    for entry in filter(None, out.split("\0")):
        if entry[:2] != " M" or entry[3:] in skip or "/" in entry[3:]:
            continue
        try:
            pkg = json.loads((box / entry[3:]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if pkg.get("type") == "chantrea-object" and pkg.get("status") in ("taken", "refused"):
            answers.append((entry[3:], f"{pkg.get('kind')} ({pkg['status']})"))
    if answers:
        files = [a for a, _ in answers]
        subprocess.run(git + ["commit", "-m", "Réponse de l'éditeur : " + ", ".join(d for _, d in answers), "--", *files],
                       capture_output=True, timeout=60)


def keep_in_git(box: Path, names: list[str], message: str) -> str:
    """Si la boîte est un dépôt git, commit des fichiers du paquet, puis envoi s'il a un dépôt distant.

    Rien n'est créé ici : ni dépôt, ni dépôt distant (décision de l'utilisateur). Un échec de git n'annule pas
    l'envoi, qui est déjà sur le disque : il est rapporté. Le disque externe (exFAT) n'a pas de journal et s'est
    déjà déconnecté : l'envoi au dépôt distant suit chaque commit.
    """
    import subprocess

    if not (box / ".git").exists():
        return "pas un dépôt git : paquet sur le disque seulement"
    git = ["git", "-C", str(box), "-c", "core.fileMode=false"]
    try:
        subprocess.run(git + ["add", "--", *names], check=True, capture_output=True, timeout=60)
        r = subprocess.run(git + ["commit", "-m", message, "--", *names], capture_output=True, text=True, timeout=60)
        if r.returncode and "nothing" not in (r.stdout + r.stderr):
            return f"commit refusé : {(r.stderr or r.stdout).strip()[:200]}"
        remotes = subprocess.run(git + ["remote"], capture_output=True, text=True, timeout=30).stdout.split()
        if not remotes:
            return "commit fait (dépôt local, sans dépôt distant)"
        p = subprocess.run(git + ["push", "--quiet"], capture_output=True, text=True, timeout=180)
        return "commit fait et envoyé" if p.returncode == 0 else f"commit fait, envoi échoué : {p.stderr.strip()[:200]}"
    except (OSError, subprocess.SubprocessError) as exc:
        return f"git indisponible : {exc}"
