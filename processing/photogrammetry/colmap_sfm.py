"""Alignement des photos avec pycolmap, sur CPU.

Extraction SIFT, appariement exhaustif (adapté à quelques dizaines d'images), reconstruction
incrémentale, puis correction de distorsion pour l'étape dense. Aucune étape n'a besoin d'un GPU.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path


# Extraction SIFT sur CPU : environ 0,26 Gio par mégapixel et par fil, plus 0,2 Gio de base.
# Mesuré le 2026-12-04 sur 24 images de 1,9 Mpx : 6,35 Gio avec 12 fils, 2,22 Gio avec 4 fils.
# À revérifier sur de vraies photos de 7 à 12 Mpx.
SIFT_GIB_PER_MPX_THREAD = 0.27
SIFT_BASE_GIB = 0.3


def extraction_threads(image_dir: Path, names: list[str], *, threads: int, max_image_size: int,
                       memory_gb: float) -> tuple[int, float]:
    """Nombre de fils d'extraction qui tient dans `memory_gb`, et taille de travail en mégapixels."""
    from PIL import Image

    largest = 0.0
    for name in names:
        with Image.open(Path(image_dir) / name) as im:  # lit l'en-tête seulement
            w, h = im.size
        scale = min(1.0, max_image_size / max(w, h))
        largest = max(largest, w * h * scale * scale / 1e6)
    per_thread = SIFT_GIB_PER_MPX_THREAD * max(largest, 0.1)
    fit = int((memory_gb - SIFT_BASE_GIB) // per_thread)
    return max(1, min(threads, fit)), round(largest, 2)


def run_sfm(image_dir: Path, work_dir: Path, *, threads: int = 16, max_image_size: int = 3200,
            memory_gb: float = 10, single_camera: bool = True, log=print) -> dict:
    """Aligne les images de `image_dir` et écrit le résultat dans `work_dir`.

    Écrit `work_dir/database.db`, `work_dir/sparse/<n>/` et `work_dir/dense/` (images corrigées
    et modèle au format COLMAP, prêts pour OpenMVS). Renvoie un résumé chiffré.
    Reprise : une étape dont le résultat existe déjà n'est pas refaite.
    """
    import pycolmap

    image_dir, work_dir = Path(image_dir), Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    database = work_dir / "database.db"
    sparse_dir = work_dir / "sparse"
    dense_dir = work_dir / "dense"
    names = sorted(p.name for p in image_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".tif", ".tiff"})
    if len(names) < 3:
        raise ValueError(f"il faut au moins 3 images, {len(names)} trouvée(s) dans {image_dir}")
    timings: dict[str, float] = {}
    ex_threads, work_mpx = extraction_threads(image_dir, names, threads=threads, max_image_size=max_image_size,
                                              memory_gb=memory_gb)

    features_done = work_dir / ".features_done"
    if not features_done.exists():
        if database.exists():
            database.unlink()
        t = time.perf_counter()
        extraction = pycolmap.FeatureExtractionOptions()
        extraction.num_threads = ex_threads
        log(f"extraction : {ex_threads} fil(s) pour des images de {work_mpx} Mpx, budget {memory_gb} Gio")
        extraction.max_image_size = max_image_size
        extraction.use_gpu = False
        pycolmap.extract_features(
            database_path=database, image_path=image_dir, image_names=names,
            camera_mode=pycolmap.CameraMode.SINGLE if single_camera else pycolmap.CameraMode.AUTO,
            extraction_options=extraction, device=pycolmap.Device.cpu)
        timings["extraction_s"] = round(time.perf_counter() - t, 1)
        log(f"extraction des points d'intérêt : {timings['extraction_s']} s")

        t = time.perf_counter()
        matching = pycolmap.FeatureMatchingOptions()
        matching.num_threads = threads
        matching.use_gpu = False
        pycolmap.match_exhaustive(database_path=database, matching_options=matching, device=pycolmap.Device.cpu)
        timings["matching_s"] = round(time.perf_counter() - t, 1)
        log(f"appariement exhaustif : {timings['matching_s']} s")
        features_done.touch()

    if not any(sparse_dir.glob("*/images.bin")):
        if sparse_dir.exists():
            shutil.rmtree(sparse_dir)
        sparse_dir.mkdir(parents=True)
        t = time.perf_counter()
        options = pycolmap.IncrementalPipelineOptions()
        options.num_threads = threads
        pycolmap.incremental_mapping(database_path=database, image_path=image_dir, output_path=sparse_dir, options=options)
        timings["mapping_s"] = round(time.perf_counter() - t, 1)
        log(f"reconstruction incrémentale : {timings['mapping_s']} s")

    models = {}
    for sub in sorted(sparse_dir.iterdir()):
        if (sub / "images.bin").exists():
            models[sub.name] = pycolmap.Reconstruction(sub)
    if not models:
        return {"ok": False, "reason": "aucun modèle : les images ne se recouvrent pas assez", "images": len(names),
                "registered": 0, "timings": timings}
    best_name, best = max(models.items(), key=lambda kv: kv[1].num_reg_images())

    if not (dense_dir / "sparse" / "images.bin").exists():
        if dense_dir.exists():
            shutil.rmtree(dense_dir)
        t = time.perf_counter()
        pycolmap.undistort_images(output_path=dense_dir, input_path=sparse_dir / best_name, image_path=image_dir)
        timings["undistort_s"] = round(time.perf_counter() - t, 1)
        log(f"correction de distorsion : {timings['undistort_s']} s")

    camera = next(iter(best.cameras.values()))
    registered = sorted(img.name for img in best.images.values() if img.has_pose)
    return {
        "ok": True,
        "images": len(names),
        "registered": len(registered),
        "unregistered": sorted(set(names) - set(registered)),
        "models": len(models),
        # Photos de chaque groupe aligné : plusieurs groupes signifient que le lot ne se raccorde pas d'un seul tenant.
        "model_images": {name: sorted(img.name for img in rec.images.values() if img.has_pose)
                         for name, rec in models.items()},
        "points3d": best.num_points3D(),
        "mean_reprojection_error_px": round(best.compute_mean_reprojection_error(), 3),
        "mean_track_length": round(best.compute_mean_track_length(), 2),
        "camera_model": camera.model.name,
        "focal_px": round(float(camera.focal_length), 1),
        "image_size": [camera.width, camera.height],
        "sparse_model": str(sparse_dir / best_name),
        "dense_dir": str(dense_dir),
        "timings": timings,
        "extraction_threads": ex_threads,
        "working_megapixels": work_mpx,
    }


def camera_coverage(sparse_model: Path) -> dict:
    """Répartition des caméras autour de l'objet : azimuts couverts et plus grand trou, en degrés.

    Le centre est le barycentre des points 3D ; la verticale est la moyenne des axes « haut » des caméras.
    """
    import numpy as np
    import pycolmap

    rec = pycolmap.Reconstruction(Path(sparse_model))
    pts = np.array([p.xyz for p in rec.points3D.values()])
    centre = np.median(pts, axis=0)
    centres, ups = [], []
    for img in rec.images.values():
        if not img.has_pose:
            continue
        world_from_cam = img.cam_from_world().inverse()
        centres.append(world_from_cam.translation)
        ups.append(world_from_cam.rotation.matrix() @ np.array([0.0, -1.0, 0.0]))
    centres = np.array(centres)
    up = np.mean(ups, axis=0)
    up /= np.linalg.norm(up)
    rel = centres - centre
    height = rel @ up
    flat = rel - np.outer(height, up)
    ref = flat[0] / np.linalg.norm(flat[0])
    side = np.cross(up, ref)
    az = np.degrees(np.arctan2(flat @ side, flat @ ref)) % 360.0
    elev = np.degrees(np.arctan2(height, np.linalg.norm(flat, axis=1)))
    order = np.sort(az)
    gaps = np.diff(np.concatenate([order, [order[0] + 360.0]]))
    return {
        "cameras": int(len(az)),
        "largest_azimuth_gap_deg": round(float(gaps.max()), 1),
        "median_azimuth_step_deg": round(float(np.median(gaps)), 1),
        "up": [round(float(v), 6) for v in up],  # verticale estimée, dans le repère de la reconstruction
        "elevation_min_deg": round(float(elev.min()), 1),
        "elevation_max_deg": round(float(elev.max()), 1),
    }
