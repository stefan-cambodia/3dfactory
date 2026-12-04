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

from processing import chain  # noqa: E402
from processing.photogrammetry import openmvs  # noqa: E402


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
                    "threads": a.threads, "memory_limit_gb": a.memory_gb, "stages": {},
                    "machine": chain.machine_state()}

    def save():
        (work / "smoke_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")

    for tool, ok in (("docker", shutil.which("docker")), ("blender", shutil.which("blender")),
                     ("godot", os.path.exists(a.godot)), ("image OpenMVS", openmvs.image_available())):
        if not ok:
            print(f"ÉCHEC : {tool} introuvable")
            return 2

    # 1 et 2. Alignement, puis dense, maillage, détourage du sol, texture et son contrôle
    if not chain.reconstruct(images, work, report, save, threads=a.threads, memory_gb=a.memory_gb,
                             max_image_size=a.max_image_size, resolution_level=a.resolution_level,
                             refine=a.refine, keep_ground=a.keep_ground, openmvs_crop=a.openmvs_crop,
                             roi_border=a.roi_border):
        return 1
    sfm = report["stages"]["sfm"]

    # 3. Finition Blender
    if not chain.optimize(work, report, save, game_triangles=a.game_triangles, game_texture=a.game_texture):
        return 1

    # 4. Contrôle Godot
    godot_ok = chain.godot_check(work, report, save, godot=a.godot)

    # Comparaison à la vérité, si le jeu d'images est de synthèse.
    truth_file = work / "ground_truth.json"
    if truth_file.exists():
        truth = json.loads(truth_file.read_text(encoding="utf-8"))
        report["truth"] = {"true_focal_px": truth["focal_px"], "estimated_focal_px": sfm["focal_px"],
                           "focal_error_percent": round(100 * abs(sfm["focal_px"] - truth["focal_px"]) / truth["focal_px"], 2),
                           "true_object_triangles": truth["object_triangles"]}

    report["workspace_gib"] = chain.dir_size_gib(work)
    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    report["ok"] = godot_ok
    save()
    print("RÉSULTAT :", "chaîne complète OK" if report["ok"] else "ÉCHEC au contrôle Godot",
          "| espace de travail :", report["workspace_gib"], "Gio | rapport :", work / "smoke_report.json")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
