"""Découpe d'un modèle de photogrammétrie par des boîtes tracées dans la vue 3D.

Une boîte « retirer » enlève ce qu'elle contient (un passant, un véhicule, un bout de décor) ; une boîte « garder »
enlève tout ce qui est hors d'elle (et hors des autres boîtes « garder »). Une face part si son centre est retiré.

Les boîtes sont tracées sur le modèle fini, dans le repère du GLB (mètres si l'échelle est connue, Y vers le haut,
sol à 0). Elles sont gardées dans le repère de la reconstruction, qui ne change pas d'une finition à l'autre : une
nouvelle échelle ne les déplace pas. La finition les applique au maillage d'origine, avant la pose au sol et la mise
à l'échelle ; retirer une boîte de la liste rend donc ce qu'elle avait enlevé.

Fichier : workspace/<id>/crop.json. Il porte l'empreinte du maillage d'OpenMVS (taille, date) : une nouvelle
reconstruction change le repère, et la découpe est alors ignorée plutôt qu'appliquée au mauvais endroit.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np

FILE = "crop.json"
MODES = ("remove", "keep")
MAX_BOXES = 20

# glTF (Y vers le haut) → Blender (Z vers le haut), comme l'exporteur glTF de Blender : (x, y, z) → (x, -z, y).
GLTF_TO_BLENDER = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=float)
CUBE = np.array([[x, y, z, 1.0] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])


def fingerprint(mesh: Path) -> dict:
    st = Path(mesh).stat()
    return {"bytes": st.st_size, "mtime": int(st.st_mtime)}


def view_from_reconstruction(output_from_reconstruction) -> np.ndarray:
    """Matrice 4×4 qui mène un point de la reconstruction dans le repère du GLB affiché."""
    placed = np.eye(4) if output_from_reconstruction is None else np.array(output_from_reconstruction, dtype=float)
    return np.linalg.inv(GLTF_TO_BLENDER) @ placed


def to_stored(view_box: dict, view_from_rec: np.ndarray) -> dict:
    """Boîte du GLB ({mode, min, max}) → boîte gardée : la matrice qui mène la reconstruction au cube [-1, 1]³."""
    mode = view_box.get("mode")
    if mode not in MODES:
        raise ValueError(f"mode de boîte inconnu : {mode!r}")
    lo, hi = (np.array([float(v) for v in view_box[k]], dtype=float) for k in ("min", "max"))
    if lo.shape != (3,) or hi.shape != (3,) or not np.all(np.isfinite(lo)) or not np.all(np.isfinite(hi)):
        raise ValueError("boîte illisible")
    if np.any(hi - lo <= 1e-9):
        raise ValueError("boîte vide")
    centre, half = (lo + hi) / 2, (hi - lo) / 2
    unit_from_view = np.diag([*(1 / half), 1.0]) @ np.block([[np.eye(3), -centre[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]])
    return {"mode": mode, "unit_from_reconstruction": (unit_from_view @ view_from_rec).round(12).tolist()}


def to_view(stored: dict, view_from_rec: np.ndarray) -> dict:
    """Boîte gardée → boîte du GLB actuel (la boîte alignée sur les axes qui contient ses coins)."""
    rec_from_unit = np.linalg.inv(np.array(stored["unit_from_reconstruction"], dtype=float))
    corners = (view_from_rec @ rec_from_unit @ CUBE.T).T[:, :3]
    return {"mode": stored["mode"], "min": corners.min(axis=0).round(6).tolist(),
            "max": corners.max(axis=0).round(6).tolist()}


def save(work: Path, mesh: Path, view_boxes: list, output_from_reconstruction) -> dict | None:
    """Écrit la découpe (ou la retire si la liste est vide). Rend ce qui est écrit."""
    target = Path(work) / FILE
    if not view_boxes:
        target.unlink(missing_ok=True)
        return None
    if len(view_boxes) > MAX_BOXES:
        raise ValueError(f"{MAX_BOXES} boîtes au plus")
    vfr = view_from_reconstruction(output_from_reconstruction)
    data = {"v": 1, "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "mesh": fingerprint(mesh),
            "boxes": [to_stored(b, vfr) for b in view_boxes]}
    tmp = target.with_name(target.name + ".part")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, target)
    return data


def load(work: Path, mesh: Path) -> tuple[dict | None, str | None]:
    """(découpe, None) si elle vaut pour ce maillage ; (None, raison) si elle est périmée ; (None, None) sans découpe."""
    try:
        data = json.loads((Path(work) / FILE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, None
    except (OSError, ValueError):
        return None, "fichier de découpe illisible"
    try:
        current = fingerprint(mesh)
    except OSError:
        return None, "maillage de la reconstruction introuvable"
    if data.get("mesh") != current:
        return None, f"découpe tracée le {data.get('saved')} sur une reconstruction refaite depuis : ignorée"
    return data, None


def keep_mask(points_rec: np.ndarray, boxes: list[dict]) -> np.ndarray:
    """Pour des points de la reconstruction (N × 3) : True pour ceux que la découpe garde.

    Même règle que la finition Blender (blender/scripts/finish_mesh.py, _crop) et que l'aperçu de la vue 3D.
    """
    pts = np.c_[points_rec, np.ones(len(points_rec))]
    keep_boxes = [b for b in boxes if b["mode"] == "keep"]
    inside = lambda b: np.all(np.abs((np.array(b["unit_from_reconstruction"]) @ pts.T).T[:, :3]) <= 1, axis=1)
    mask = np.zeros(len(pts), bool) if keep_boxes else np.ones(len(pts), bool)
    for b in keep_boxes:
        mask |= inside(b)
    for b in boxes:
        if b["mode"] == "remove":
            mask &= ~inside(b)
    return mask


def state(work: Path, report: dict) -> dict | None:
    """Ce que la vue 3D doit savoir : boîtes dans le repère du GLB actuel, et si la finition les a appliquées.

    `in_model` : la découpe faite par la dernière finition (ou None) ; `pending` : la liste enregistrée diffère de
    ce que le modèle actuel a subi, il faut refaire la finition.
    """
    stages = report.get("stages", {})
    mesh = stages.get("openmvs", {}).get("textured_mesh")
    stats = (stages.get("blender") or {}).get("stats") or {}
    if not mesh or not stats:
        return None
    in_model = stats.get("crop")
    data, stale = load(work, Path(mesh))
    if stale:
        return {"boxes": [], "saved": None, "stale": stale, "in_model": in_model, "pending": bool(in_model)}
    if data is None:
        return {"boxes": [], "saved": None, "stale": None, "in_model": in_model, "pending": bool(in_model)}
    vfr = view_from_reconstruction(stats.get("output_from_reconstruction"))
    return {"boxes": [to_view(b, vfr) for b in data["boxes"]], "saved": data["saved"], "stale": None,
            "in_model": in_model, "pending": (in_model or {}).get("saved") != data["saved"]}


def save_view_boxes(work: Path, report: dict, view_boxes: list) -> dict:
    """Enregistre des boîtes tracées sur le GLB actuel ; rend le nouvel état."""
    stages = report.get("stages", {})
    mesh = stages.get("openmvs", {}).get("textured_mesh")
    stats = (stages.get("blender") or {}).get("stats")
    if not mesh or not stats:
        raise ValueError("la finition n'est pas faite : pas de modèle sur lequel tracer la découpe")
    if not isinstance(view_boxes, list) or not all(isinstance(b, dict) for b in view_boxes):
        raise ValueError("boîtes : une liste")
    save(work, Path(mesh), view_boxes, stats.get("output_from_reconstruction"))
    return state(work, report)
