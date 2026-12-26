"""Import d'un modèle 3D déjà fait (fichier Blender, glTF, OBJ, FBX…) dans la chaîne, sans photos.

Le modèle suit ensuite le même chemin qu'un objet reconstruit : finition commune (version jeu allégée, aperçu,
enveloppe de collision), contrôle par Godot, fiche metadata.json au format de la bibliothèque, puis publication
ou recette 3D Buggy. Dossier : <workspace>/importes/<id>/ (fiche dans export/, comme la photogrammétrie).

Étapes :
1. Blender, sans interface, ouvre le fichier (blender/scripts/to_obj.py) et l'écrit en OBJ : maillages
   visibles, modificateurs appliqués, Z vers le haut, mètres.
2. Les images de couleur sont réécrites en JPEG par Pillow, sans profil ICC (Godot 4.7.2 refuse les JPEG de
   Blender) ; les autres cartes (normales, rugosité…) ne sont pas reprises : une texture de couleur par objet,
   comme pour les autres modèles des jeux.
3. Finition (processing/optimization/finish.py) sans retrait des petits morceaux : dans un modèle fait main,
   une vis ou un rétroviseur sont voulus, pas des débris de reconstruction.
4. Contrôle des deux GLB par Godot.

Échelle : un fichier Blender est en mètres ; on la tient pour réelle (`real_size`), sauf avis contraire, ou si
une hauteur ou une plus grande dimension est donnée.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from processing.monitor import PeakMemory, last_result

ROOT = Path(__file__).resolve().parent.parent
FOLDER = "importes"
FORMATS = (".blend", ".glb", ".gltf", ".obj", ".fbx", ".ply", ".stl", ".usd", ".usda", ".usdc", ".usdz")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
FILES = {"high": "model_high.glb", "game": "model_game.glb", "preview": "preview.png"}


def model_dir(cfg: dict, model_id: str) -> Path:
    if not ID_RE.match(model_id):
        raise ValueError(f"identifiant invalide : {model_id!r} (minuscules, chiffres, - et _)")
    return cfg["paths"]["workspace"] / FOLDER / model_id


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def convert(source: Path, out: Path, blender: str = "blender") -> dict:
    """Étape 1 : fichier 3D → out/model.obj (+ MTL), images de couleur notées en chemins absolus."""
    source = Path(source).resolve()
    out.mkdir(parents=True, exist_ok=True)
    script = str(ROOT / "blender/scripts/to_obj.py")
    pre = [str(source)] if source.suffix.lower() == ".blend" else []
    cmd = [blender, "-b", *pre, "--factory-startup", "--python", script, "--", "--input", str(source),
           "--out", str(out)]
    t = time.perf_counter()
    with PeakMemory() as mem:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    result = last_result(proc.stdout)
    if proc.returncode != 0 or result is None:
        tail = "\n".join((proc.stdout + proc.stderr).splitlines()[-12:])
        raise RuntimeError(f"Blender n'a pas pu lire {source.name} :\n{tail}")
    result["seconds"] = round(time.perf_counter() - t, 1)
    result["peak_memory_gib"] = mem.gib
    return result


MAP_RE = re.compile(r"^\s*(map_\w+|bump|disp|decal|refl|norm)\s+(.*)$", re.IGNORECASE)


def _path_of(arg: str) -> str:
    """Chemin d'une ligne map_… du MTL, sans ses options (-bm 1.0, -s 1 1 1, …)."""
    words = arg.split()
    i = 0
    while i < len(words) and words[i].startswith("-"):
        i += 1
        while i < len(words) and re.fullmatch(r"-?[0-9.]+|on|off", words[i]):
            i += 1
    return " ".join(words[i:])


def rewrite_textures(obj: Path) -> dict:
    """Étape 2 : chaque map_Kd devient un JPEG écrit par Pillow à côté de l'OBJ ; les autres cartes sont ôtées."""
    from PIL import Image

    obj = Path(obj)
    done: dict[str, str] = {}
    report = {"color": [], "dropped": [], "missing": [], "alpha_dropped": []}
    for line in obj.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("mtllib "):
            continue
        mtl = obj.parent / line[7:].strip()
        if not mtl.is_file():
            continue
        lines = []
        for mline in mtl.read_text(encoding="utf-8", errors="replace").splitlines():
            m = MAP_RE.match(mline)
            if not m:
                lines.append(mline)
                continue
            key, src = m.group(1).lower(), _path_of(m.group(2))
            if key != "map_kd":
                report["dropped"].append(f"{key} {Path(src).name}")
                continue
            path = Path(src) if os.path.isabs(src) else (mtl.parent / src)
            if src not in done:
                if not path.is_file():
                    report["missing"].append(src)
                    continue
                name = f"texture_{len(done):02d}.jpg"
                try:
                    with Image.open(path) as im:
                        if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
                            report["alpha_dropped"].append(path.name)
                        rgb = im.convert("RGB")
                except OSError as exc:
                    report["missing"].append(f"{src} ({exc})")
                    continue
                rgb.info.clear()
                rgb.save(obj.parent / name, "JPEG", quality=92)
                done[src] = name
                report["color"].append({"from": path.name, "to": name, "size": list(rgb.size)})
            lines.append(f"map_Kd {done[src]}")
        mtl.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def import_model(cfg: dict, source: Path, *, model_id: str, name: str | None = None, real_size: bool = True,
                 height: float | None = None, longest: float | None = None, game_triangles: int = 5000,
                 game_texture: int = 1024, replace: bool = False, log=print) -> dict:
    """Importe `source` ; rend la fiche écrite dans export/metadata.json (ok = Godot charge les deux GLB)."""
    from exporters import buggy
    from exporters import library
    from exporters.godot import check
    from processing.optimization import finish

    source = Path(source).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"fichier introuvable : {source}")
    fmt = source.suffix.lower()
    if fmt not in FORMATS:
        raise ValueError(f"format non pris en charge : {fmt or 'sans extension'} ({', '.join(FORMATS)})")
    if height and longest:
        raise ValueError("donner une hauteur ou une plus grande dimension, pas les deux")
    d = model_dir(cfg, model_id)
    export = d / "export"
    previous = None
    if (export / "metadata.json").is_file():
        if not replace:
            raise FileExistsError(f"« {model_id} » existe déjà : choisir un autre nom, ou remplacer")
        previous = json.loads((export / "metadata.json").read_text(encoding="utf-8"))
    blender = shutil.which("blender") or "blender"
    t0 = time.perf_counter()

    conv_dir = d / "conversion"
    if conv_dir.exists():
        shutil.rmtree(conv_dir)
    log(f"lecture de {source.name} par Blender…")
    conv = convert(source, conv_dir, blender)
    log(f"conversion : {conv['objects']} objet(s), {len(conv.get('images', []))} image(s), {conv['seconds']} s")
    tex = rewrite_textures(Path(conv["obj"]))
    if tex["dropped"]:
        log(f"cartes non reprises (seule la couleur l'est) : {', '.join(tex['dropped'][:6])}"
            + (" …" if len(tex["dropped"]) > 6 else ""))
    if tex["missing"]:
        log(f"attention : image(s) introuvable(s), modèle sans cette texture : {', '.join(tex['missing'][:4])}")

    scale = []
    if height:
        scale = ["--scale-height", f"{height:g}"]
    elif longest:
        scale = ["--scale-longest", f"{longest:g}"]
    for stale in (export, d / "game_textures"):
        if stale.exists():
            keep_buggy = stale == export and (stale / "buggy").is_dir()
            for p in stale.iterdir():
                if keep_buggy and p.name == "buggy":
                    continue
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    log("finition : version jeu, aperçu, enveloppe de collision…")
    fin = finish.finish_in_blender(Path(conv["obj"]), export, d / "game_textures", game_triangles=game_triangles,
                                   game_texture=game_texture, blender=blender,
                                   orientation=["--up", "0,0,1", "--min-island-ratio", "0", *scale])
    if not fin["ok"]:
        raise RuntimeError("finition impossible :\n" + fin.get("error", ""))
    stats = fin["stats"]
    log(f"finition : {stats['high_triangles']} triangles, {stats['game_triangles']} pour le jeu, {fin['seconds']} s")
    godot_exe = str(Path(cfg["godot"]["executable"]).expanduser())
    godot = {n: check.check_glb(export / n, godot_exe) for n in ("model_high.glb", "model_game.glb")}
    log("Godot : " + ", ".join(f"{n} {'chargé' if g.get('ok') else 'REFUSÉ'}" for n, g in godot.items()))

    s = stats.get("scale") or {}
    known = bool(s.get("known")) or real_size
    if s.get("known"):
        scale_meta = {"known": True, "basis": s.get("basis"), "metres": s.get("metres"),
                      "note": "dimension donnée à l'import"}
    elif real_size:
        unit_scale = conv.get("unit_scale")
        scale_meta = {"known": True, "basis": "unités du fichier lues comme des mètres", "metres": None,
                      "note": None if unit_scale in (None, 1, 1.0) else
                      f"échelle d'unité du fichier .blend : {unit_scale} (non appliquée)"}
    else:
        scale_meta = {"known": False, "basis": None, "metres": None,
                      "note": "taille du fichier sans unité réelle : donner une dimension à l'import"}
    game = godot.get("model_game.glb", {})
    size = game.get("size") or [stats["bbox_size"][0], stats["bbox_size"][2], stats["bbox_size"][1]]
    meta = {
        "id": model_id,
        "name": name or (previous or {}).get("name") or model_id,
        "category": (previous or {}).get("category"),
        "method": "importé",
        "measured": False,
        "source": {"file": str(source), "format": fmt.lstrip("."), "bytes": source.stat().st_size,
                   "sha256": _sha256(source)},
        "scale": scale_meta,
        "unit": "m" if known else "unité du fichier (échelle réelle inconnue)",
        "size": {"x": size[0], "y": size[1], "z": size[2]},
        "up_axis": "+Y (glTF)",
        "origin": "au niveau du sol, au centre de l'emprise",
        "collision_hint": {"type": "box", "size": list(size), "center": [0.0, round(size[1] / 2, 4), 0.0]},
        "collision": stats.get("collision"),
        "files": dict(FILES),
        "triangles": {"high": stats.get("high_triangles"), "game": stats.get("game_triangles")},
        "textures": {"high": stats.get("textures_high"), "game": stats.get("textures_game")},
        "bytes": {"high": stats.get("high_glb_bytes"), "game": stats.get("game_glb_bytes")},
        "conversion": {"objects": conv.get("objects"), "hidden_or_other": conv.get("hidden_or_other"),
                       "images": [i.get("name") for i in conv.get("images", [])], "textures": tex,
                       "unit_scale": conv.get("unit_scale")},
        "pipeline": {"conversion": f"Blender {conv.get('blender', '')}".strip(),
                     "finish": f"Blender {stats.get('blender', '')}".strip(),
                     "game_texture": stats.get("game_uv"),
                     "checked_with": f"Godot {game.get('godot', '')}".strip(),
                     "factory_commit": library.factory_commit()},
        "godot": {"high_loads": bool(godot.get("model_high.glb", {}).get("ok")), "game_loads": bool(game.get("ok"))},
        "seconds": round(time.perf_counter() - t0, 1),
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    if kept := buggy.carry_over(previous, export):
        meta["adapters"] = {buggy.TARGET: kept}
    elif (export / "buggy").is_dir():
        shutil.rmtree(export / "buggy")
    # Un modèle réimporté garde sa position, sa ville et son nom OpenStreetMap (ils ne dépendent pas du fichier).
    from processing import geolocation
    meta.update(geolocation.carry(previous, None))
    library._write_json(export / "metadata.json", meta)
    (d / "report.json").write_text(json.dumps({"conversion": conv, "textures": tex, "finish": fin, "godot": godot},
                                              indent=1, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(conv_dir, ignore_errors=True)       # intermédiaire refait à chaque import
    return meta
