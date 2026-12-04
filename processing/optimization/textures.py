"""Réduction des textures pour la version jeu d'un modèle, hors de Blender.

Pourquoi hors de Blender : Blender 5.3 ajoute un profil ICC (segment APP2) à tout JPEG qu'il
réencode, et Godot 4.7.2 refuse alors l'image (ERR_PARSE_ERROR, constaté le 2026-12-04).
Pillow n'écrit ni profil ICC ni EXIF tant qu'on ne les lui donne pas.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path


def textures_of_obj(obj_path: Path) -> list[Path]:
    """Textures de couleur (map_Kd) déclarées par le ou les fichiers MTL d'un OBJ."""
    obj_path = Path(obj_path)
    found: list[Path] = []
    for line in obj_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("mtllib "):
            continue
        mtl = obj_path.parent / line[7:].strip()
        if not mtl.is_file():
            continue
        for mline in mtl.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\s*map_Kd\s+(?:-\S+\s+\S+\s+)*(.+)$", mline)
            if m:
                tex = (mtl.parent / m.group(1).strip()).resolve()
                if tex.is_file() and tex not in found:
                    found.append(tex)
    return found


def prepare_game_textures(textures: list[Path], out_dir: Path, max_size: int = 1024, quality: int = 88) -> list[dict]:
    """Écrit dans `out_dir` une copie de chaque texture, réduite si son grand côté dépasse `max_size`.

    Le nom de fichier est conservé : le script Blender retrouve chaque texture par son nom.
    """
    from PIL import Image

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = []
    for src in textures:
        dst = out_dir / Path(src).name
        with Image.open(src) as im:
            size = im.size
            if max(size) <= max_size:
                shutil.copyfile(src, dst)
                report.append({"file": dst.name, "size": list(size), "resized": False})
                continue
            factor = max_size / max(size)
            new_size = (max(1, round(size[0] * factor)), max(1, round(size[1] * factor)))
            small = im.convert("RGB").resize(new_size, Image.Resampling.LANCZOS)
        if dst.suffix.lower() in (".jpg", ".jpeg"):
            small.save(dst, "JPEG", quality=quality, optimize=True)
        else:
            small.save(dst)
        report.append({"file": dst.name, "size": list(new_size), "resized": True, "from": list(size)})
    return report


def uv_texture_check(obj_path: Path, dark_threshold: int = 30) -> dict:
    """Part des coordonnées UV qui tombent sur un pixel noir de la texture (convention OBJ : v vers le haut).

    Une texture saine en a très peu. Une part élevée signale une texture ratée (pièces noires) ou des UV
    décalées : le modèle paraîtrait noir dans le jeu, même s'il se charge sans erreur.
    """
    import numpy as np
    from PIL import Image

    obj_path = Path(obj_path)
    tex = textures_of_obj(obj_path)
    if not tex:
        return {"ok": False, "reason": "aucune texture déclarée"}
    uv = np.array([line.split()[1:3] for line in obj_path.read_text(encoding="utf-8", errors="replace").splitlines()
                   if line.startswith("vt ")], dtype=float)
    if uv.size == 0:
        return {"ok": False, "reason": "aucune coordonnée UV"}
    with Image.open(tex[0]) as im:
        pixels = np.asarray(im.convert("RGB"), dtype=np.int32)
    h, w = pixels.shape[:2]
    x = np.clip((uv[:, 0] * w).astype(int), 0, w - 1)
    y = np.clip(((1.0 - uv[:, 1]) * h).astype(int), 0, h - 1)
    sampled = pixels[y, x]
    return {"ok": True, "texture": tex[0].name, "uv_count": int(len(uv)), "textures": len(tex),
            "dark_fraction": round(float((sampled.sum(axis=1) < dark_threshold).mean()), 4),
            "mean_rgb": [int(v) for v in sampled.mean(axis=0)]}
