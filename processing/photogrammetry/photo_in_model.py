"""Situer une photo isolée dans une reconstruction déjà faite, puis y mesurer au sol, sans erreur de perspective.

Pourquoi : la mesure « par rapport de longueurs » sur une photo suppose l'objet de référence (le scooter) à la même
distance de l'appareil que l'objet mesuré. Garé 1 m devant un monument vu à 8 m, il paraît 14 % trop grand (8 / 7).

Comment :
1. La photo est préparée comme celles de la reconstruction (orientation, sRGB, grand côté ≤ 3200), et ses points
   d'intérêt SIFT sont extraits par COLMAP, dans une base temporaire. La base de l'objet n'est que lue.
2. Ils sont appariés aux points des photos de la reconstruction qui ont un point 3D ; chaque appariement donne un
   couple (pixel, point 3D). La position et l'orientation de l'appareil en sortent par RANSAC puis affinage
   (pycolmap.estimate_and_refine_absolute_pose), avec la caméra de la reconstruction (même téléphone).
3. Tout est ensuite ramené dans le repère du modèle fini (`output_from_reconstruction` de la finition) : sol en z = 0,
   verticale z. Le pied d'un objet posé au sol est l'intersection de son rayon avec le sol ; son sommet, le point de
   la verticale passant par ce pied le plus proche du rayon du sommet. Une longueur au sol se mesure entre deux pieds.

Le rapport (taille réelle de la référence) / (sa taille dans le modèle) donne l'échelle ; la hauteur réelle du
modèle en découle (sa hauteur au-dessus du sol, comme `--scale-height` de la finition). Le monument n'a pas besoin
d'être cliqué.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import time
from pathlib import Path

import numpy as np

RATIO = 0.8            # test de Lowe pour l'appariement des descripteurs
MIN_INLIERS = 40       # en dessous, la photo n'est pas considérée comme située


def _read_blobs(db: Path, table: str, dtype, image_ids=None) -> dict[int, np.ndarray]:
    """Lit `keypoints` ou `descriptors` d'une base COLMAP, en lecture seule."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        out = {}
        for image_id, rows, cols, data in con.execute(f"SELECT image_id, rows, cols, data FROM {table}"):
            if image_ids is None or image_id in image_ids:
                out[image_id] = np.frombuffer(data, dtype=dtype).reshape(rows, cols) if rows else \
                    np.zeros((0, cols), dtype)
        return out
    finally:
        con.close()


def _db_image_ids(db: Path) -> dict[str, int]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return {name: i for i, name in con.execute("SELECT image_id, name FROM images")}
    finally:
        con.close()


def prepare_photo(src: Path, out: Path, max_side: int = 3200) -> dict:
    """Comme la préparation des photos d'un objet : orientation appliquée, sRGB, grand côté ≤ max_side."""
    from PIL import Image, ImageOps

    from processing.image_analysis import prepare

    with prepare.open_image(src) as im:
        exif = im.getexif()
        model = str(exif.get(prepare.TAG_MODEL) or "").strip("\x00 ") or None
        im = ImageOps.exif_transpose(im)
        rgb, _ = prepare.to_srgb_rgb(im)
    factor = min(1.0, max_side / max(rgb.size))
    if factor < 1:
        rgb = rgb.resize((max(1, round(rgb.size[0] * factor)), max(1, round(rgb.size[1] * factor))),
                         Image.Resampling.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(out, "JPEG", quality=95, subsampling=0)
    return {"size": list(rgb.size), "camera_model": model}


def _camera_for(rec_camera, size):
    """Caméra de la reconstruction adaptée à la taille de la photo (même téléphone ; tournée si portrait)."""
    import pycolmap

    w, h = size
    if (w, h) == (rec_camera.width, rec_camera.height):
        return pycolmap.Camera(model=rec_camera.model, width=w, height=h, params=list(rec_camera.params)), False
    p = list(rec_camera.params)
    if (w, h) == (rec_camera.height, rec_camera.width) and rec_camera.model.name in ("SIMPLE_RADIAL", "SIMPLE_PINHOLE",
                                                                                        "RADIAL", "PINHOLE"):
        if rec_camera.model.name == "PINHOLE":
            p = [p[1], p[0], p[3], p[2]]
        else:
            p[1], p[2] = p[2], p[1]
        return pycolmap.Camera(model=rec_camera.model, width=w, height=h, params=p), False
    k = max(w, h) / max(rec_camera.width, rec_camera.height)
    f = p[0] * k
    return pycolmap.Camera(model="SIMPLE_RADIAL", width=w, height=h, params=[f, w / 2, h / 2, 0.0]), True


def locate(photo: Path, sfm_dir: Path, work: Path, *, exclude: str | None = None, threads: int = 4,
           log=print) -> dict:
    """Situe `photo` dans la reconstruction de `sfm_dir` (sparse/0 et database.db). Rend la pose et sa qualité.

    `exclude` : nom d'une image de la reconstruction à ne pas utiliser (essais : situer une photo déjà alignée
    sans s'aider d'elle-même).
    """
    import pycolmap

    t0 = time.perf_counter()
    rec = pycolmap.Reconstruction(str(sfm_dir / "sparse" / "0"))
    db = sfm_dir / "database.db"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    prep = prepare_photo(photo, work / "images" / "photo.jpg")
    pycolmap.extract_features(database_path=work / "photo.db", image_path=work / "images", image_names=["photo.jpg"],
                              camera_mode=pycolmap.CameraMode.SINGLE,
                              extraction_options=_extraction(threads), device=pycolmap.Device.cpu)
    kp_new = _read_blobs(work / "photo.db", "keypoints", np.float32)
    desc_new = _read_blobs(work / "photo.db", "descriptors", np.uint8)
    (new_id,) = kp_new.keys()
    kp_new, desc_new = kp_new[new_id][:, :2].astype(np.float64), desc_new[new_id]

    ids = _db_image_ids(db)
    used = {ids[im.name]: im for im in rec.images.values() if im.name in ids and im.name != exclude}
    descs = _read_blobs(db, "descriptors", np.uint8, set(used))
    import cv2

    matcher = cv2.BFMatcher(cv2.NORM_L2)
    q = desc_new.astype(np.float32)
    best: dict[int, tuple[float, int]] = {}            # point 3D → (distance, indice du point de la photo)
    for image_id, im in used.items():
        with_3d = [(i, p.point3D_id) for i, p in enumerate(im.points2D) if p.has_point3D()]
        if not with_3d:
            continue
        idx = np.array([i for i, _ in with_3d])
        train = descs[image_id][idx].astype(np.float32)
        for pair in matcher.knnMatch(q, train, k=2):
            if len(pair) < 2 or pair[0].distance >= RATIO * pair[1].distance:
                continue
            m = pair[0]
            pid = with_3d[m.trainIdx][1]
            if pid not in best or m.distance < best[pid][0]:
                best[pid] = (m.distance, m.queryIdx)
    if len(best) < MIN_INLIERS:
        return {"ok": False, "reason": f"trop peu de points communs avec la reconstruction ({len(best)})",
                "matches": len(best), "size": prep["size"]}
    pids = list(best)
    pts2d = np.array([kp_new[best[p][1]] for p in pids])
    pts3d = np.array([rec.points3D[p].xyz for p in pids])
    rec_cam = next(iter(rec.cameras.values()))
    camera, refine_focal = _camera_for(rec_cam, prep["size"])
    est = pycolmap.AbsolutePoseEstimationOptions()
    est.ransac.max_error = 6.0
    ref = pycolmap.AbsolutePoseRefinementOptions()
    ref.refine_focal_length = refine_focal
    ref.refine_extra_params = False
    r = pycolmap.estimate_and_refine_absolute_pose(pts2d, pts3d, camera, est, ref)
    if not r or int(r["num_inliers"]) < MIN_INLIERS:
        n = int(r["num_inliers"]) if r else 0
        return {"ok": False, "reason": f"pose non trouvée ({n} points cohérents sur {len(pids)})",
                "matches": len(pids), "size": prep["size"]}
    pose = r["cam_from_world"]
    inl = np.asarray(r["inlier_mask"], bool)
    proj = np.array([camera.img_from_cam(pose * x) for x in pts3d[inl]])
    err = np.linalg.norm(proj - pts2d[inl], axis=1)
    out = {"ok": True, "size": prep["size"], "matches": len(pids), "inliers": int(inl.sum()),
           "reprojection_px_median": round(float(np.median(err)), 2),
           "camera": {"model": camera.model.name, "width": camera.width, "height": camera.height,
                      "params": [float(v) for v in camera.params], "focal_refined": refine_focal},
           "rotation": pose.rotation.matrix().tolist(), "translation": [float(v) for v in pose.translation],
           "centre": [float(v) for v in pose.inverse().translation],
           "seconds": round(time.perf_counter() - t0, 1)}
    log(f"photo située : {out['inliers']} points cohérents sur {out['matches']}, "
        f"écart médian {out['reprojection_px_median']} px, {out['seconds']} s")
    return out


def _extraction(threads: int):
    import pycolmap

    o = pycolmap.FeatureExtractionOptions()
    o.num_threads = threads
    o.max_image_size = 3200
    o.use_gpu = False
    return o


# ------------------------------------------------------------------------------------------------- mesure
def _ray(loc: dict, xy_frac, M: np.ndarray):
    """Origine et direction (repère du modèle fini) du rayon passant par un point de la photo (fractions 0–1)."""
    import pycolmap

    c = loc["camera"]
    cam = pycolmap.Camera(model=c["model"], width=c["width"], height=c["height"], params=c["params"])
    px = np.array([xy_frac[0] * c["width"], xy_frac[1] * c["height"]], dtype=np.float64)
    n = np.asarray(cam.cam_from_img(px), dtype=np.float64)
    R, t = np.array(loc["rotation"]), np.array(loc["translation"])
    d_world = R.T @ np.array([n[0], n[1], 1.0])
    centre = -R.T @ t
    A, b = M[:3, :3], M[:3, 3]
    o, d = A @ centre + b, A @ d_world
    return o, d / np.linalg.norm(d)


def _on_ground(o, d):
    if d[2] >= -1e-6:
        raise ValueError("ce point n'est pas sous l'horizon : il ne peut pas toucher le sol")
    return o + d * (-o[2] / d[2])


def measure(loc: dict, M, kind: str, a, b) -> float:
    """Taille dans le repère du modèle fini : `height` (a, b : pied et sommet, dans n'importe quel ordre) ou
    `ground` (a, b : deux points au sol)."""
    M = np.asarray(M, dtype=np.float64)
    if kind == "ground":
        pa, pb = _on_ground(*_ray(loc, a, M)), _on_ground(*_ray(loc, b, M))
        return float(np.linalg.norm(pa - pb))
    if kind != "height":
        raise ValueError(f"mesure inconnue : {kind}")
    foot, top = (a, b) if a[1] >= b[1] else (b, a)      # le pied est le plus bas sur la photo
    base = _on_ground(*_ray(loc, foot, M))
    o, d = _ray(loc, top, M)
    # point de la verticale (base + s·z) le plus proche du rayon o + u·d
    z = np.array([0.0, 0.0, 1.0])
    w0 = base - o
    bb, dd, ee = z @ d, z @ w0, d @ w0
    den = 1 - bb * bb
    if den < 1e-9:
        raise ValueError("le rayon du sommet est vertical : mesure impossible")
    s = (bb * ee - dd) / den
    return float(s)


def model_frame(workspace: Path) -> dict:
    """Repère du modèle fini : matrice depuis la reconstruction, hauteur du modèle au-dessus du sol, échelle."""
    stats = json.loads((workspace / "export" / "mesh_stats.json").read_text(encoding="utf-8"))
    sparse = workspace / "sfm" / "sparse" / "0" / "images.bin"
    if not stats.get("output_from_reconstruction"):
        raise ValueError("le modèle n'a pas été fini depuis cette reconstruction (pas de repère)")
    if sparse.stat().st_mtime > (workspace / "export" / "mesh_stats.json").stat().st_mtime:
        raise ValueError("la reconstruction est plus récente que la finition : refaire d'abord la finition")
    return {"M": stats["output_from_reconstruction"], "top": stats["top_above_ground"],
            "on_ground_plane": bool(stats.get("placed_on_ground_plane")),
            "scale_factor": (stats.get("scale") or {}).get("factor") if (stats.get("scale") or {}).get("known") else None}


SITUATED = "photos_situees"   # dossier, dans l'espace de travail de l'objet : une fiche JSON par photo située


def situated_file(photo: Path, workspace: Path) -> Path:
    return workspace / SITUATED / (photo_key(photo, workspace) + ".json")


def situation_problem(workspace: Path) -> str | None:
    """Pourquoi on ne peut pas situer une photo dans ce modèle, ou None."""
    if not (workspace / "sfm" / "sparse" / "0" / "images.bin").is_file() or not (workspace / "sfm" / "database.db").is_file():
        return "pas de reconstruction"
    try:
        model_frame(workspace)
    except FileNotFoundError:
        return "pas encore de finition"
    except (ValueError, KeyError) as exc:
        return str(exc)
    return None


def photo_key(photo: Path, workspace: Path) -> str:
    st, sp = photo.stat(), (workspace / "sfm" / "sparse" / "0" / "images.bin").stat()
    return hashlib.sha1(f"{photo}|{st.st_size}|{int(st.st_mtime)}|{int(sp.st_mtime)}".encode()).hexdigest()[:16]
