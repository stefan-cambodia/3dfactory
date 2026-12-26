"""Chaîne de photogrammétrie par étapes : reconstruction, finition, contrôle Godot.

Commun à l'essai de bout en bout (tools/smoke_test_chain.py) et à la commande chantrea-3d. Chaque étape
complète `report["stages"]`, appelle `save()` après chaque résultat et renvoie True si elle a réussi.
Une étape déjà faite n'est pas refaite (reprise gérée par colmap_sfm et openmvs).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from exporters.godot import check
from processing.monitor import PeakMemory
from processing.optimization import crop, finish, textures
from processing.photogrammetry import colmap_sfm, openmvs
from processing.segmentation import ground

MAX_DARK_UV = 0.05   # au-delà, la texture est jugée inutilisable (voir textures.uv_texture_check)
# En deçà, pas de calcul dense : premier lot réel (parc de Kampot, 2026-12-04), 4 photos alignées sur 22, trois
# vues du lac prises du même endroit et une de la statue, 42 points ; OpenMVS n'en aurait rien tiré d'utile.
MIN_ALIGNED = 5


def dir_size_gib(path: Path) -> float:
    total = 0
    for base, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return round(total / 2**30, 3)


def machine_state() -> dict:
    state = {"load_avg_1min": round(os.getloadavg()[0], 1), "logical_cpus": os.cpu_count()}
    try:
        import psutil
        state["available_ram_gib"] = round(psutil.virtual_memory().available / 2**30, 1)
        battery = psutil.sensors_battery()
        state["on_ac_power"] = None if battery is None else bool(battery.power_plugged)
    except Exception:  # la mesure ne doit jamais empêcher le traitement
        pass
    return state


def full_run(stages: dict) -> bool:
    """Vrai si la dernière reconstruction a tout calculé, sans reprendre une étape déjà faite : sa durée et son
    coût en batterie valent alors pour annoncer la suivante (processing/power_cost.py)."""
    timings = stages.get("sfm", {}).get("timings") or {}
    steps = stages.get("openmvs", {}).get("steps") or []
    return all(k in timings for k in ("extraction_s", "matching_s", "mapping_s", "undistort_s")) \
        and bool(steps) and not any(s.get("skipped") for s in steps)


def past_reconstructions(workspace: Path) -> list[dict]:
    """Les reconstructions complètes déjà faites, d'après les rapports des objets : photos, durée, coût mesuré.

    Écartés : les essais (`_…`), les reprises, et les lots dont moins des trois quarts des photos se sont
    alignées (le calcul dense y est bien plus court qu'il ne le serait pour un lot qui se raccorde)."""
    runs = []
    if not Path(workspace).is_dir():
        return runs
    for path in sorted(Path(workspace).glob("*/report.json")):
        if path.parent.name.startswith("_"):
            continue
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        stages = report.get("stages") or {}
        sfm = stages.get("sfm") or {}
        photos, seconds = (report.get("photos") or {}).get("used"), report.get("reconstruct_seconds")
        if not (report.get("reconstructed") and photos and seconds and full_run(stages)):
            continue
        if not sfm.get("images") or sfm.get("registered", 0) / sfm["images"] < 0.75:
            continue
        power = (report.get("power") or {}).get("reconstruct")
        runs.append({"id": path.parent.name, "photos": photos, "seconds": seconds,
                     "power": power if (power or {}).get("full") else None})
    return runs


def orientation_args(report: dict) -> list[str]:
    """Verticale pour Blender : normale du sol si le détourage l'a trouvé, sinon celle des caméras."""
    plane = report["stages"].get("ground", {}).get("plane", {})
    if plane.get("found"):
        return ["--up", ",".join(str(v) for v in plane["normal"]), "--ground-offset", str(plane["offset"])]
    return ["--up", ",".join(str(v) for v in report["stages"]["coverage"]["up"])]


def reconstruct(images: Path, work: Path, report: dict, save, *, threads: int = 12, memory_gb: float = 8,
                max_image_size: int = 3200, resolution_level: int = 1, refine: bool = False,
                keep_ground: bool = False, openmvs_crop: bool = False, roi_border: float = 0,
                single_camera: bool = True, align_only: bool = False, log=print) -> bool:
    """Alignement (pycolmap), puis nuage dense, maillage, détourage du sol et texture (OpenMVS).

    `align_only` s'arrête après l'alignement : il dit quelles photos se raccordent, sans lancer le calcul dense.
    """
    stages = report.setdefault("stages", {})
    t = time.perf_counter()
    with PeakMemory() as mem:
        sfm = colmap_sfm.run_sfm(images, work / "sfm", threads=threads, max_image_size=max_image_size,
                                 memory_gb=memory_gb, single_camera=single_camera, log=log)
    sfm["seconds"] = round(time.perf_counter() - t, 1)
    sfm["peak_memory_gib"] = mem.gib
    stages["sfm"] = sfm
    save()
    if not sfm["ok"]:
        log(f"{'ARRÊT' if sfm.get('stopped') else 'ÉCHEC'} de l'alignement : {sfm['reason']}")
        return False
    log(f"alignement : {sfm['registered']}/{sfm['images']} images, {sfm['points3d']} points, "
        f"erreur {sfm['mean_reprojection_error_px']} px, {sfm['seconds']} s")
    stages["coverage"] = colmap_sfm.camera_coverage(Path(sfm["sparse_model"]))
    log(f"couverture : {stages['coverage']}")
    save()
    if align_only:
        return True
    if sfm["registered"] < MIN_ALIGNED:
        sfm["too_few_aligned"] = True
        save()
        log(f"ÉCHEC : {sfm['registered']} photo(s) alignée(s) sur {sfm['images']}, il en faut au moins "
            f"{MIN_ALIGNED} qui se raccordent. Les photos doivent montrer le même objet, chacune recouvrant "
            "largement sa voisine (un pas de 10 à 15° en tournant autour).")
        return False

    t = time.perf_counter()
    mesh_filter = None
    if not (keep_ground or openmvs_crop):
        def mesh_filter(src, dst):
            return ground.remove_ground(src, dst, Path(sfm["sparse_model"]))
    mvs = openmvs.reconstruct(Path(sfm["dense_dir"]), threads=threads, memory_gb=memory_gb,
                              resolution_level=resolution_level, refine=refine, crop_to_roi=openmvs_crop,
                              roi_border_pct=roi_border, mesh_filter=mesh_filter, log=log)
    if "mesh_filter" in mvs:
        stages["ground"] = g = mvs["mesh_filter"]
        log(f"détourage : sol {'trouvé' if g['plane'].get('found') else 'non trouvé'}, "
            f"{g['input_faces']} → {g['output_faces']} faces, {g['parts']} morceaux, {g['kept_parts']} gardé(s)")
    mvs["seconds"] = round(time.perf_counter() - t, 1)
    stages["openmvs"] = mvs
    save()
    if not mvs["ok"] and mvs.get("stopped"):
        log(f"ARRÊT d'OpenMVS à l'étape {mvs['failed_step']} : {mvs['stopped']}")
        return False
    if not mvs["ok"]:
        log(f"ÉCHEC d'OpenMVS à l'étape {mvs['failed_step']} - journal : {mvs['log']}")
        if mvs["steps"]:
            log(mvs["steps"][-1].get("tail", ""))
        return False

    # Contrôle de la texture : un modèle aux faces noires se charge sans erreur mais est inutilisable.
    uvc = textures.uv_texture_check(Path(mvs["textured_mesh"]))
    stages["texture_check"] = uvc
    save()
    log(f"contrôle de texture : {uvc}")
    if not uvc.get("ok") or uvc["dark_fraction"] > MAX_DARK_UV:
        log(f"ÉCHEC : texture inutilisable (plus de {MAX_DARK_UV:.0%} des UV sur du noir)")
        return False
    return True


def optimize(work: Path, report: dict, save, *, game_triangles: int = 5000, game_texture: int = 1024,
             scale_args: list[str] | None = None, log=print) -> bool:
    """Finition dans Blender : découpe si des boîtes sont tracées, nettoyage, verticale, pose au sol, échelle si
    connue, version jeu, aperçu."""
    stages = report["stages"]
    mesh = Path(stages["openmvs"]["textured_mesh"])
    cut, stale = crop.load(work, mesh)
    if stale:
        log(f"AVERTISSEMENT : {stale}")
    blender = finish.finish_in_blender(mesh, work / "export",
                                       work / "game_textures", game_triangles=game_triangles,
                                       game_texture=game_texture,
                                       orientation=orientation_args(report) + list(scale_args or [])
                                       + (["--crop", str(work / crop.FILE)] if cut else []))
    if stale:
        blender["crop_ignored"] = stale
    stages["blender"] = blender
    stages.pop("godot", None)  # les GLB viennent de changer : l'ancien contrôle ne vaut plus
    save()
    if not blender["ok"]:
        log("ÉCHEC de la finition Blender")
        log(blender["error"])
        return False
    stats = blender["stats"]
    if c := stats.get("crop"):
        log(f"découpe : {c['boxes']} boîte(s), {c['faces_removed']} faces retirées sur {c['faces_before']}")
    log(f"Blender : {stats['raw_triangles']} triangles bruts, {stats['high_triangles']} nettoyés, "
        f"{stats['game_triangles']} pour le jeu, {blender['seconds']} s")
    return True


def godot_check(work: Path, report: dict, save, *, godot: str = check.GODOT, log=print) -> bool:
    """Chargement des deux GLB dans Godot sans interface, textures comprises."""
    results = {}
    for name in ("model_high.glb", "model_game.glb"):
        results[name] = check.check_glb(work / "export" / name, godot)
        log(f"Godot, {name} : {results[name]}")
    report["stages"]["godot"] = results
    save()
    return all(g.get("ok") for g in results.values())


def load_report(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else {}
