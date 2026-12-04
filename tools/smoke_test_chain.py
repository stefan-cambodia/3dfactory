#!/usr/bin/env python3
"""Essai de bout en bout de la chaîne installée, avec mesures.

    .venv/bin/python tools/smoke_test_chain.py <dossier contenant images/> \
        [--threads 12] [--memory-gb 8] [--max-image-size 3200] [--resolution-level 1] \
        [--game-triangles 5000] [--refine] [--keep-ground | --openmvs-crop [--roi-border 0]]

Enchaîne : alignement (pycolmap), dense + maillage + texture (OpenMVS en conteneur),
finition (Blender sans interface), contrôle de chargement (Godot sans interface).
Écrit <dossier>/smoke_report.json. Une étape déjà faite n'est pas refaite.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from exporters.godot import check  # noqa: E402
from processing.monitor import PeakMemory  # noqa: E402
from processing.optimization import finish, textures  # noqa: E402
from processing.segmentation import ground  # noqa: E402
from processing.photogrammetry import colmap_sfm, openmvs  # noqa: E402


def _dir_size_gib(path: Path) -> float:
    total = 0
    for base, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return round(total / 2**30, 3)


def _orientation_args(report: dict) -> list[str]:
    """Verticale pour Blender : normale du sol si le détourage l'a trouvé, sinon celle des caméras."""
    plane = report["stages"].get("ground", {}).get("plane", {})
    if plane.get("found"):
        return ["--up", ",".join(str(v) for v in plane["normal"]), "--ground-offset", str(plane["offset"])]
    return ["--up", ",".join(str(v) for v in report["stages"]["coverage"]["up"])]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("work", type=Path, help="dossier de l'essai, qui contient images/")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--memory-gb", type=float, default=8)
    ap.add_argument("--max-image-size", type=int, default=3200)
    ap.add_argument("--resolution-level", type=int, default=1)
    ap.add_argument("--game-triangles", type=int, default=5000)
    ap.add_argument("--game-texture", type=int, default=1024)
    ap.add_argument("--refine", action="store_true")
    ap.add_argument("--keep-ground", action="store_true", help="ne pas détourer le sol")
    ap.add_argument("--openmvs-crop", action="store_true",
                    help="ancien comportement : recadrage d'OpenMVS (coupe le bas de l'objet), sans détourage")
    ap.add_argument("--roi-border", type=float, default=0, help="avec --openmvs-crop : marge de la région, en %%")
    ap.add_argument("--godot", default=os.path.expanduser("~/.local/bin/godot"))
    a = ap.parse_args()

    work = a.work.resolve()
    images = work / "images"
    report: dict = {"work": str(work), "started": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "threads": a.threads, "memory_limit_gb": a.memory_gb, "stages": {}}
    load = os.getloadavg()
    report["machine"] = {"load_avg_1min": round(load[0], 1), "logical_cpus": os.cpu_count()}
    try:
        import psutil
        report["machine"]["available_ram_gib"] = round(psutil.virtual_memory().available / 2**30, 1)
        battery = psutil.sensors_battery()
        report["machine"]["on_ac_power"] = None if battery is None else bool(battery.power_plugged)
    except Exception:  # la mesure ne doit jamais empêcher l'essai
        pass

    def save():
        (work / "smoke_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")

    for tool, ok in (("docker", shutil.which("docker")), ("blender", shutil.which("blender")),
                     ("godot", os.path.exists(a.godot)), ("image OpenMVS", openmvs.image_available())):
        if not ok:
            print(f"ÉCHEC : {tool} introuvable")
            return 2

    # 1. Alignement
    t = time.perf_counter()
    with PeakMemory() as mem:
        sfm = colmap_sfm.run_sfm(images, work / "sfm", threads=a.threads, max_image_size=a.max_image_size,
                                 memory_gb=a.memory_gb)
    sfm["seconds"] = round(time.perf_counter() - t, 1)
    sfm["peak_memory_gib"] = mem.gib
    report["stages"]["sfm"] = sfm
    save()
    if not sfm["ok"]:
        print("ÉCHEC de l'alignement :", sfm["reason"])
        return 1
    print(f"alignement : {sfm['registered']}/{sfm['images']} images, {sfm['points3d']} points, "
          f"erreur {sfm['mean_reprojection_error_px']} px, {sfm['seconds']} s")
    report["stages"]["coverage"] = colmap_sfm.camera_coverage(Path(sfm["sparse_model"]))
    print("couverture :", report["stages"]["coverage"])

    # 2. Dense, maillage, texture
    t = time.perf_counter()
    mesh_filter = None
    if not (a.keep_ground or a.openmvs_crop):
        def mesh_filter(src, dst):
            return ground.remove_ground(src, dst, Path(sfm["sparse_model"]))
    mvs = openmvs.reconstruct(Path(sfm["dense_dir"]), threads=a.threads, memory_gb=a.memory_gb,
                              resolution_level=a.resolution_level, refine=a.refine,
                              crop_to_roi=a.openmvs_crop, roi_border_pct=a.roi_border, mesh_filter=mesh_filter)
    if "mesh_filter" in mvs:
        report["stages"]["ground"] = mvs["mesh_filter"]
        g = mvs["mesh_filter"]
        print(f"détourage : sol {'trouvé' if g['plane'].get('found') else 'non trouvé'}, "
              f"{g['input_faces']} → {g['output_faces']} faces, {g['parts']} morceaux, {g['kept_parts']} gardé(s)")
    mvs["seconds"] = round(time.perf_counter() - t, 1)
    report["stages"]["openmvs"] = mvs
    save()
    if not mvs["ok"]:
        print("ÉCHEC d'OpenMVS à l'étape", mvs["failed_step"], "- journal :", mvs["log"])
        print(mvs["steps"][-1].get("tail", ""))
        return 1

    # Contrôle de la texture : un modèle aux faces noires se charge sans erreur mais est inutilisable.
    uvc = textures.uv_texture_check(Path(mvs["textured_mesh"]))
    report["stages"]["texture_check"] = uvc
    save()
    print("contrôle de texture :", uvc)
    if not uvc.get("ok") or uvc["dark_fraction"] > 0.05:
        print("ÉCHEC : texture inutilisable (plus de 5 % des UV sur du noir)")
        return 1

    # 3. Finition Blender
    out = work / "export"
    blender = finish.finish_in_blender(Path(mvs["textured_mesh"]), out, work / "game_textures",
                                       game_triangles=a.game_triangles, game_texture=a.game_texture,
                                       orientation=_orientation_args(report))
    report["stages"]["blender"] = blender
    save()
    stats = blender["stats"]
    if not blender["ok"]:
        print("ÉCHEC de la finition Blender")
        print(blender["error"])
        return 1
    print(f"Blender : {stats['raw_triangles']} triangles bruts, {stats['high_triangles']} nettoyés, "
          f"{stats['game_triangles']} pour le jeu, {blender['seconds']} s")

    # 4. Contrôle Godot
    godot = {}
    for name in ("model_high.glb", "model_game.glb"):
        godot[name] = check.check_glb(out / name, a.godot)
        print(f"Godot, {name} :", godot[name])
    report["stages"]["godot"] = godot

    # Comparaison à la vérité, si le jeu d'images est de synthèse.
    truth_file = work / "ground_truth.json"
    if truth_file.exists():
        truth = json.loads(truth_file.read_text(encoding="utf-8"))
        report["truth"] = {"true_focal_px": truth["focal_px"], "estimated_focal_px": sfm["focal_px"],
                           "focal_error_percent": round(100 * abs(sfm["focal_px"] - truth["focal_px"]) / truth["focal_px"], 2),
                           "true_object_triangles": truth["object_triangles"]}

    report["workspace_gib"] = _dir_size_gib(work)
    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    report["ok"] = all(g.get("ok") for g in godot.values())
    save()
    print("RÉSULTAT :", "chaîne complète OK" if report["ok"] else "ÉCHEC au contrôle Godot",
          "| espace de travail :", report["workspace_gib"], "Gio | rapport :", work / "smoke_report.json")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
