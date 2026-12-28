"""Fiche d'un modèle (metadata.json) et bibliothèque générique : un dossier par objet et un catalogue.

    library/objects/<id>/model_high.glb, model_game.glb, preview.png, metadata.json
    library/objects/<id>/buggy/recipe.json, …       recette 3D Buggy, si elle a été faite (exporters/buggy.py)
    library/index.json

La bibliothèque ne dépend d'aucun jeu : chaque jeu a son adaptateur, qui lit ce catalogue. Une fiche porte au
plus une position, celle de l'objet (jamais celles des photos), pour le placer dans l'éditeur de circuits : la
bibliothèque reste sur le disque de données et n'entre pas dans le dépôt public.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = {"high": "model_high.glb", "game": "model_game.glb", "preview": "preview.png"}
INDEX_VERSION = 1


def factory_commit() -> str | None:
    if not shutil.which("git"):
        return None
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True).stdout
    return r.stdout.strip() + ("+modifs" if dirty.strip() else "")


def build_metadata(object_id: str, report: dict, *, name: str | None = None, analysis: dict | None = None,
                   photos_imported: int | None = None) -> dict:
    """Fiche d'un modèle de photogrammétrie, à partir du rapport de la chaîne."""
    stages = report["stages"]
    stats = stages["blender"]["stats"]
    sfm, godot = stages["sfm"], stages.get("godot", {})
    game = godot.get("model_game.glb", {})
    scale = stats.get("scale", {"known": False})
    size = game.get("size") or [stats["bbox_size"][0], stats["bbox_size"][2], stats["bbox_size"][1]]
    unit = "m" if scale.get("known") else "unité de la reconstruction (échelle réelle inconnue)"
    try:
        import pycolmap
        sfm_tool = f"pycolmap {pycolmap.__version__}"
    except Exception:
        sfm_tool = "pycolmap"
    from processing.photogrammetry import openmvs

    return {
        "id": object_id,
        "name": name or object_id,
        "category": None,
        "method": "photogrammétrie",
        "measured": True,
        "scale": {"known": bool(scale.get("known")), "basis": scale.get("basis"), "metres": scale.get("metres"),
                  "note": None if scale.get("known") else
                  "forme mesurée, taille arbitraire : donner une dimension réelle à l'étape optimize"},
        "unit": unit,
        "size": {"x": size[0], "y": size[1], "z": size[2]},
        # Sommet au-dessus du sol réel. La boîte (size.y) peut être plus basse : ce qui touche le sol (bas des
        # pneus…) est coupé avec lui. C'est cette hauteur-ci qui sert de référence sur une photo.
        "height_above_ground": stats.get("top_above_ground") if scale.get("known") else None,
        "up_axis": "+Y (glTF)",
        "origin": "au niveau du sol, au centre de l'emprise",
        # Boîte englobante, pour une collision simple ; à affiner par jeu.
        "collision_hint": {"type": "box", "size": [size[0], size[1], size[2]], "center": [0.0, round(size[1] / 2, 4), 0.0]},
        # Enveloppe convexe simplifiée (≤ 128 points, axes du GLB), de quoi faire un ConvexPolygonShape3D.
        "collision": stats.get("collision"),
        "files": dict(FILES),
        "triangles": {"high": stats.get("high_triangles"), "game": stats.get("game_triangles")},
        # Découpe tracée dans la vue 3D : des faces retirées (rien d'ajouté ni d'inventé).
        "crop": stats.get("crop"),
        "textures": {"high": stats.get("textures_high"), "game": stats.get("textures_game")},
        "bytes": {"high": stats.get("high_glb_bytes"), "game": stats.get("game_glb_bytes")},
        "photos": {"imported": photos_imported, "used": sfm.get("images"), "aligned": sfm.get("registered")},
        "quality": {
            "reprojection_error_px": sfm.get("mean_reprojection_error_px"),
            "largest_azimuth_gap_deg": stages.get("coverage", {}).get("largest_azimuth_gap_deg"),
            "elevation_deg": [stages.get("coverage", {}).get("elevation_min_deg"),
                              stages.get("coverage", {}).get("elevation_max_deg")],
            "ground_found": stages.get("ground", {}).get("plane", {}).get("found"),
            "dark_uv_fraction": stages.get("texture_check", {}).get("dark_fraction"),
            "photo_analysis": None if analysis is None else analysis.get("verdict"),
            "median_blur_px": None if analysis is None else analysis.get("median_blur_px"),
        },
        "pipeline": {"alignment": sfm_tool, "dense_mesh_texture": f"OpenMVS ({openmvs.IMAGE})",
                     "finish": f"Blender {stats.get('blender', '')}".strip(),
                     "game_texture": stats.get("game_uv"),
                     "checked_with": f"Godot {game.get('godot', '')}".strip(), "factory_commit": factory_commit()},
        "godot": {"high_loads": bool(godot.get("model_high.glb", {}).get("ok")),
                  "game_loads": bool(game.get("ok"))},
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def generated_metadata(folder_meta: dict, export_dir: Path, model_id: str, godot: dict) -> dict:
    """Fiche de bibliothèque d'un modèle généré par IA, à partir de sa fiche de génération, des chiffres de la
    finition (export/mesh_stats.json) et d'un contrôle Godot `godot` ({nom de GLB: résultat})."""
    stats = json.loads((Path(export_dir) / "mesh_stats.json").read_text(encoding="utf-8"))
    game = godot.get("model_game.glb", {})
    size = game.get("size") or [stats["bbox_size"][0], stats["bbox_size"][2], stats["bbox_size"][1]]
    keep = ("engine", "engine_license", "engine_commit", "device", "warning", "azimuths_deg", "adapters",
            "location", "place", "names", "name_from", "name_source", "name_previous", "wikidata", "variant_of")
    # Taille réelle : seulement si elle a été donnée et appliquée par la finition (processing/generated_model.py).
    # Elle n'est pas mesurée, et la fiche le dit ; les GLB sont alors en mètres, comme ceux des autres méthodes.
    given = folder_meta.get("scale") or {}
    known = bool(given.get("known")) and bool((stats.get("scale") or {}).get("known") or given.get("metres") is None)
    scale = {"known": True, "given": True, "basis": given.get("basis"), "metres": given.get("metres"),
             "note": given.get("note") or "dimension donnée, pas mesurée"} if known else \
        {"known": False, "basis": None, "metres": None, "note": "forme inventée par l'IA, sans échelle"}
    return {
        "id": model_id, "name": folder_meta.get("name") or model_id, "category": folder_meta.get("category"),
        "method": "génératif", "measured": False,
        "scale": scale, **({"height_above_ground": stats.get("top_above_ground")} if known else {}),
        "unit": "m" if known else "unité du modèle (échelle réelle inconnue)",
        "size": {"x": size[0], "y": size[1], "z": size[2]},
        "up_axis": "+Y (glTF)", "origin": "au niveau du sol, au centre de l'emprise",
        "collision_hint": {"type": "box", "size": list(size), "center": [0.0, round(size[1] / 2, 4), 0.0]},
        "collision": stats.get("collision"), "files": dict(FILES),
        "triangles": {"high": stats.get("high_triangles"), "game": stats.get("game_triangles")},
        "textures": {"high": stats.get("textures_high"), "game": stats.get("textures_game")},
        "bytes": {"high": stats.get("high_glb_bytes"), "game": stats.get("game_glb_bytes")},
        "photos": {"used": len(folder_meta.get("source_photos") or [])},
        "pipeline": {"finish": f"Blender {stats.get('blender', '')}".strip(),
                     "checked_with": f"Godot {game.get('godot', '')}".strip(), "factory_commit": factory_commit()},
        "godot": {"high_loads": bool(godot.get("model_high.glb", {}).get("ok")), "game_loads": bool(game.get("ok"))},
        "created": folder_meta.get("created"),
        **{k: folder_meta[k] for k in keep if k in folder_meta},
    }


def _write_json(path: Path, data) -> None:
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def height_above_ground(meta: dict) -> float | None:
    """Hauteur réelle du sommet au-dessus du sol, en mètres, ou None. Fiches d'avant le 10 décembre : tirée de
    l'échelle quand elle a été donnée par cette hauteur même."""
    if not (meta.get("scale") or {}).get("known"):
        return None
    if meta.get("height_above_ground") is not None:
        return meta["height_above_ground"]
    s = meta["scale"]
    return s.get("metres") if s.get("basis") == "hauteur au-dessus du sol" else None


def read_index(library: Path) -> dict:
    path = Path(library) / "index.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"version": INDEX_VERSION, "objects": []}


def publish(export_dir: Path, library: Path, *, category: str | None = None, name: str | None = None,
            replace: bool = False, meta: dict | None = None, credit: str | None = None) -> dict:
    """Copie un modèle exporté dans la bibliothèque et met le catalogue à jour. Renvoie l'entrée du catalogue.

    Refuse un modèle que Godot n'a pas chargé, et un objet déjà publié sauf `replace`. `meta` : fiche à
    publier, quand elle n'est pas export/metadata.json (modèle généré : voir generated_metadata).

    Une republication garde le nom et la catégorie déjà donnés dans la bibliothèque, quand on n'en donne pas
    d'autres et que la fiche n'en porte pas : la fiche d'un modèle généré est refaite à chaque fois, sans le
    nom choisi à la première publication (« Calmar géant de Kep » redevenait « calmar-kep »).
    """
    export_dir, library = Path(export_dir), Path(library)
    meta_path = export_dir / "metadata.json"
    if meta is None:
        if not meta_path.is_file():
            raise FileNotFoundError("metadata.json absent : lancer d'abord l'étape export")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta = dict(meta)
    if not (meta.get("godot", {}).get("game_loads") and meta.get("godot", {}).get("high_loads")):
        raise ValueError("Godot n'a pas chargé ce modèle : il n'est pas publié")
    for f in FILES.values():
        if not (export_dir / f).is_file():
            raise FileNotFoundError(f"fichier manquant dans l'export : {f}")
    target = library / "objects" / meta["id"]
    if target.exists() and not replace:
        raise FileExistsError(f"{meta['id']} est déjà dans la bibliothèque : --replace pour le remplacer")
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        previous = json.loads((target / "metadata.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = {}
    if category is not None:
        meta["category"] = category
    elif meta.get("category") is None and previous.get("category") is not None:
        meta["category"] = previous["category"]
    if name is not None:
        meta["name"] = name
    elif meta.get("name") in (None, "", meta["id"]) and previous.get("name") not in (None, "", meta["id"]):
        meta["name"] = previous["name"]
    meta["published"] = now
    if credit:
        meta["credit"] = credit
    target.mkdir(parents=True, exist_ok=True)
    for f in FILES.values():
        shutil.copyfile(export_dir / f, target / f)
    # Recettes des adaptateurs (3D Buggy : export/buggy/), seulement celles que la fiche tient pour valables.
    adapters = meta.get("adapters") or {}
    if (export_dir / "buggy").is_dir() and "3d_buggy" in adapters:
        shutil.copytree(export_dir / "buggy", target / "buggy", dirs_exist_ok=True)
    elif (target / "buggy").is_dir():
        shutil.rmtree(target / "buggy")       # recette d'une version précédente de l'objet : elle ne vaut plus
    _write_json(target / "metadata.json", meta)
    entry = {"id": meta["id"], "name": meta["name"], "category": meta["category"], "method": meta["method"],
             "measured": meta["measured"], "scale_known": meta["scale"]["known"], "unit": meta["unit"],
             "size": meta["size"], "height_above_ground": height_above_ground(meta), "triangles_game": meta["triangles"]["game"],
             "textures_game": meta["textures"]["game"], "path": f"objects/{meta['id']}", "files": meta["files"],
             "metadata": "metadata.json", "published": now,
             "adapters": {k: {"kind": v.get("kind"), "files": v.get("files")} for k, v in adapters.items()},
             "place": None if not meta.get("place") else
             {k: meta["place"].get(k) for k in ("city", "province", "country", "commune")},
             "name_source": meta.get("name_source"), "credit": meta.get("credit"),
             "location": None if not (meta.get("location") or {}).get("lat") else
             {k: meta["location"].get(k) for k in ("lat", "lon", "uncertainty_m", "heading", "source_kind", "source",
                                                  "attribution") if meta["location"].get(k) is not None}}
    index = read_index(library)
    index["objects"] = sorted([o for o in index["objects"] if o["id"] != meta["id"]] + [entry], key=lambda o: o["id"])
    index["version"], index["updated"] = INDEX_VERSION, now
    _write_json(library / "index.json", index)
    return entry
