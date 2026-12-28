#!/usr/bin/env python3
"""Interface graphique de Chantrea 3D Factory : un petit serveur local et une page (gui/index.html).

    ./chantrea-3d-gui            démarre le serveur s'il ne tourne pas et ouvre la fenêtre
    .venv/bin/python -B gui/server.py [--port 8765]

Le serveur n'écoute que sur 127.0.0.1. Chaque requête de l'API doit porter le jeton tiré au démarrage
(en-tête X-Token, ou ?t= pour les fichiers) : une autre page ouverte dans le navigateur ne peut donc ni lire
les dossiers ni lancer de calcul. Les calculs passent par les commandes existantes (tools/chantrea_3d.py,
tools/generate_from_photos.py), lancées une à la fois, avec leurs propres garde-fous ; leur sortie est écrite
dans logs/gui/ sur le disque de données. Rien n'est jamais passé à un shell.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import mimetypes
import os
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from processing import preflight, settings  # noqa: E402
from processing import model_import  # noqa: E402
from processing.optimization import crop  # noqa: E402
from processing.image_analysis import importer  # noqa: E402

PAGE = Path(__file__).resolve().parent / "index.html"
# Copie locale de three.js (tools/fetch_three.py). Si elle est là, à la version que la page nomme, la page s'en
# sert et ne demande plus rien au CDN ; sinon la carte d'import de la page reste celle du CDN.
VENDOR_THREE = ROOT / "third_party" / "three"
CDN = "https://cdn.jsdelivr.net"
DEFAULT_PORT = 8765


def state_file(port: int) -> Path:
    """Adresse et jeton du serveur, pour le lanceur. Un fichier par port : un serveur d'essai ne cache pas l'autre."""
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    return runtime / ("chantrea-3d-gui.json" if port == DEFAULT_PORT else f"chantrea-3d-gui-{port}.json")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
MEASURES = "mesures.json"   # mesures d'échelle faites dans l'interface (workspace/<objet>/)
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
PHOTO_EXT = {"jpg", "jpeg", "png", "heic", "heif", "tif", "tiff", "webp"}
SERVED_EXT = {".glb", ".png", ".jpg", ".jpeg", ".json", ".log", ".txt"}
PY = str(ROOT / ".venv" / "bin" / "python")
PY_GEN = str(ROOT / ".venv-gen" / "bin" / "python")
CLI = str(ROOT / "tools" / "chantrea_3d.py")
GEN = str(ROOT / "tools" / "generate_from_photos.py")
SHOW = str(ROOT / "tools" / "show_in_blender.py")
MODEL_EXT = {e.lstrip(".") for e in model_import.FORMATS}


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _under(path: Path, roots: list[Path]) -> bool:
    path = path.resolve()
    return any(path == r or r in path.parents for r in (x.resolve() for x in roots))


def _browse_roots(cfg: dict) -> list[Path]:
    """Dossiers que le sélecteur de fichiers peut parcourir : le dossier personnel et les disques montés."""
    return [Path.home(), Path(f"/run/media/{os.environ.get('USER', '')}"), cfg["paths"]["data_root"]]


# ----------------------------------------------------------------------------------------------------- machine
def heavy_lock_holder() -> str | None:
    """Le verrou « un seul calcul lourd » est-il tenu par un processus vivant ? (sans le prendre)"""
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    text = (runtime / "chantrea-3d-factory.lock").read_text() if (runtime / "chantrea-3d-factory.lock").is_file() \
        else ""
    m = re.match(r"pid (\d+)", text)
    if not m:
        return None
    try:
        cmd = Path(f"/proc/{m.group(1)}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        return None
    return cmd.strip() if "chantrea" in cmd else None


def machine(cfg: dict) -> dict:
    import shutil

    import psutil

    data_root = cfg["paths"]["data_root"]
    out = {"data_root": str(data_root), "mounted": data_root.is_dir(), "power": preflight.power(),
           "available_ram_gib": round(psutil.virtual_memory().available / 2**30, 1),
           "total_ram_gib": round(psutil.virtual_memory().total / 2**30, 1),
           "free_system_gib": round(shutil.disk_usage(Path.home()).free / 2**30, 1),
           "cpu_percent": psutil.cpu_percent(interval=None), "heavy_lock": heavy_lock_holder(),
           "limits": {k: cfg["resources"].get(k) for k in ("min_available_ram_gb", "min_free_data_disk_gb",
                                                          "min_free_system_disk_gb", "min_battery_percent")},
           "generative_env": Path(PY_GEN).is_file()}
    # Extrait local d'OpenStreetMap : s'il est là, le recalage et la ville se cherchent sur place, sans réseau.
    extract = (cfg.get("osm") or {}).get("extract")
    out["osm_extract"] = Path(extract).name if extract and Path(os.path.expanduser(str(extract))).is_file() else None
    if out["mounted"]:
        out["free_data_gib"] = round(shutil.disk_usage(data_root).free / 2**30, 1)
    return out


# ------------------------------------------------------------------------------------------- Blender, montage
def open_in_blender(cfg: dict, body: dict) -> dict:
    """Ouvre Blender avec son interface, détaché de ce serveur : un GLB fini (path, relatif au disque de données,
    dans workspace/ ou library/), ou le fichier d'origine d'un modèle importé, ou la retouche gardée d'une variante
    de modèle généré (source_of : son dossier)."""
    import shutil

    blender = shutil.which("blender")
    if not blender:
        raise ValueError("Blender introuvable")
    data_root = cfg["paths"]["data_root"]
    allowed = [cfg["paths"]["workspace"], cfg["paths"]["library"]]
    if body.get("source_of"):
        rel = str(body["source_of"])
        folder = (data_root / rel).resolve()
        meta = _read(folder / "export" / "metadata.json") if ".." not in Path(rel).parts \
            and _under(folder, [cfg["paths"]["workspace"] / model_import.FOLDER]) else None
        src = Path((meta or {}).get("source", {}).get("file") or "")
        if not meta and ".." not in Path(rel).parts and _under(folder, [cfg["paths"]["workspace"]]):
            # Variante d'un modèle généré : sa retouche, gardée dans son dossier.
            meta = _read(folder / "metadata.json")
            kept = (folder / str(((meta or {}).get("variant_of") or {}).get("source_file") or "-")).resolve()
            src = kept if _under(kept, [folder]) else Path("")
        if not meta or not src.is_file():
            raise ValueError("fichier d'origine introuvable")
        if src.suffix.lower() == ".blend":
            argv, what = [blender, str(src)], src.name
        else:
            argv, what = [blender, "--python", SHOW, "--", str(src)], src.name
    else:
        paths = body.get("paths") or [body.get("path")]
        files = []
        for rel in paths[:3]:
            rel = str(rel or "")
            p = (data_root / rel).resolve()
            if ".." in Path(rel).parts or not _under(p, allowed) or p.suffix.lower() != ".glb" or not p.is_file():
                raise ValueError(f"modèle introuvable : {rel!r}")
            files.append(str(p))
        if not files:
            raise ValueError("aucun modèle")
        argv, what = [blender, "--python", SHOW, "--", *files], ", ".join(Path(f).name for f in files)
    logs = cfg["paths"]["logs"] / "gui"
    logs.mkdir(parents=True, exist_ok=True)
    with open(logs / "blender.log", "ab") as log:
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True, cwd=str(Path.home()))
    return {"pid": proc.pid, "opened": what}


def mount_data_disk(cfg: dict) -> dict:
    """Monte le disque de données par udisks (sans sudo), d'après le nom de volume dans le chemin configuré."""
    data_root = cfg["paths"]["data_root"]
    if data_root.is_dir():
        return {"mounted": True, "message": "déjà monté"}
    media = Path(f"/run/media/{os.environ.get('USER', '')}")
    if media not in data_root.parents:
        raise ValueError(f"le disque de données n'est pas sous {media} : le monter à la main")
    label = data_root.relative_to(media).parts[0]
    device = Path("/dev/disk/by-label") / label
    if not device.exists():
        raise ValueError(f"volume « {label} » absent : brancher le disque")
    proc = subprocess.run(["udisksctl", "mount", "-b", str(device)], capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise ValueError((proc.stderr or proc.stdout).strip()[-300:] or "montage refusé")
    return {"mounted": data_root.is_dir(), "message": proc.stdout.strip()}


# ----------------------------------------------------------------------------------------------------- objects
def object_ids(cfg: dict) -> list[str]:
    root = cfg["paths"]["input"]
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if (p / importer.MANIFEST).is_file())


def object_summary(cfg: dict, object_id: str) -> dict:
    object_dir, work = cfg["paths"]["input"] / object_id, cfg["paths"]["workspace"] / object_id
    manifest = importer.read_manifest(object_dir) or {"photos": []}
    analysis = _read(object_dir / "analysis.json")
    report = _read(work / "report.json") or {}
    stages = report.get("stages", {})
    published = _read(cfg["paths"]["library"] / "objects" / object_id / "metadata.json")
    meta = _read(work / "export" / "metadata.json")
    sfm = stages.get("sfm", {})
    return {
        "id": object_id, "name": (meta or {}).get("name") or (published or {}).get("name"),
        "photos": len(manifest["photos"]),
        "videos": len(manifest.get("videos", [])),
        "steps": {
            "import": True if manifest["photos"] else None,
            "analyze": None if not analysis else analysis["verdict"],
            "align": None if not sfm else (f"{sfm['registered']}/{sfm['images']}" if sfm.get("ok") else False),
            "reconstruct": report.get("reconstructed"),
            "optimize": stages.get("blender", {}).get("ok"),
            "export": report.get("exported") if meta else None,
            "publish": bool(published) or None,
        },
        "thumb": manifest["photos"][0]["name"] if manifest["photos"] else None,
        "preview": (work / "export" / "preview.png").is_file(),
        # Pour l'accueil : ce qui manque encore à un modèle fini.
        "scale_known": bool(((stages.get("blender", {}).get("stats") or {}).get("scale") or {}).get("known")),
        "recipe": bool(((meta or {}).get("adapters") or {}).get("3d_buggy")),
        "located": bool(((meta or {}).get("location") or {}).get("lat")),
        "gap_deg": (stages.get("coverage") or {}).get("largest_azimuth_gap_deg"),
        "city": ((meta or {}).get("place") or {}).get("city"),
        "sent": _delivery(cfg, meta, object_id),
    }


def _delivery(cfg: dict, meta: dict | None, ref: str | None = None) -> dict | None:
    """État du dernier envoi à l'éditeur de circuits, d'après la sorte de la recette ; avec `ref` (identifiant
    d'objet ou dossier de modèle), dit aussi si le modèle a changé depuis cet envoi."""
    from exporters import circuit_editor

    return circuit_editor.delivery(cfg, (((meta or {}).get("adapters") or {}).get("3d_buggy") or {}).get("kind"), ref)


# ------------------------------------------------------------------------------------------- images de vidéo
def gopro_full(src: Path) -> Path:
    """La vidéo pleine définition d'une copie GoPro basse définition (GL010043.LRV → GX010043.MP4), sinon elle-même."""
    if src.suffix.lower() == ".lrv" and src.name[:2].upper() == "GL":
        for ext in (".MP4", ".mp4"):
            full = src.with_name("GX" + src.stem[2:] + ext)
            if full.is_file():
                return full
    return src


def gopro_proxy(src: Path) -> Path:
    """Pour un aperçu rapide : la copie basse définition GoPro si elle existe (GX…MP4 → GL…LRV)."""
    if src.name[:2].upper() == "GX":
        for ext in (".LRV", ".lrv"):
            low = src.with_name("GL" + src.stem[2:] + ext)
            if low.is_file():
                return low
    return src


def video_info(src: Path) -> dict:
    from processing.image_analysis import lens, video

    full = gopro_full(src)
    info = video.probe(full)
    gp = lens.gopro_lens(full)
    return {"path": str(full), "name": full.name, "duration_s": info["duration_s"], "width": info["width"],
            "height": info["height"], "fps": info["fps"], "gopro": bool(gp), "camera": (gp or {}).get("camera"),
            "proxy": gopro_proxy(full).name if gopro_proxy(full) != full else None}


def video_preview(cfg: dict, src: Path, t: float, side: int) -> bytes:
    """Aperçu d'un instant d'une vidéo (non redressé), depuis la copie basse définition GoPro si elle existe."""
    import hashlib

    src = gopro_proxy(gopro_full(src))
    st = src.stat()
    key = hashlib.sha1(f"{src}|{st.st_size}|{int(st.st_mtime)}|{t:.1f}|{side}".encode()).hexdigest()[:20] + ".jpg"
    cache = cfg["paths"]["cache"] / "gui_thumbs"
    if (cache / key).is_file():
        return (cache / key).read_bytes()
    data = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(0.0, t):.2f}", "-i", str(src),
                           "-frames:v", "1", "-vf", f"scale={side}:-2", "-f", "image2", "-c:v", "mjpeg", "-q:v", "4",
                           "-"], capture_output=True, timeout=60, check=True).stdout
    if not data:
        raise ValueError("pas d'image à cet instant")
    cache.mkdir(parents=True, exist_ok=True)
    (cache / key).write_bytes(data)
    return data


def grab_frame(cfg: dict, src: Path, t: float, undistort: bool) -> dict:
    """Tire l'image pleine définition par la commande `frame` (même chemin qu'en ligne de commande)."""
    if not cfg["paths"]["data_root"].is_dir():
        raise ValueError("disque de données absent")
    argv = [PY, "-B", CLI, "frame", str(gopro_full(src)), "--at", f"{t:.3f}"] + ([] if undistort else ["--raw"])
    r = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=180)
    if r.returncode:
        raise ValueError((r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else "échec")
    line = next((l for l in r.stdout.splitlines() if l.startswith("image : ")), None)
    if not line:
        raise ValueError("image non écrite")
    out = Path(line[len("image : "):])
    sheet = _read(out.with_suffix(".json")) or {}
    return {"path": str(out), "rel": str(out.relative_to(cfg["paths"]["data_root"])), "undistorted": sheet.get("undistorted"),
            "note": sheet.get("note"), "text": r.stdout.strip()}


# --------------------------------------------------------------------- photo située dans la reconstruction
def situate_problem(work: Path) -> str | None:
    from processing.photogrammetry import photo_in_model as pm

    return pm.situation_problem(work)


def _situate_photo(cfg: dict, body: dict) -> tuple[str, Path]:
    """Objet et photo d'une demande : une photo de l'objet (par son nom) ou une photo du disque (chemin)."""
    object_id = str(body.get("id") or "")
    if not ID_RE.match(object_id) or not (cfg["paths"]["workspace"] / object_id).is_dir():
        raise ValueError("objet inconnu")
    if body.get("photo"):
        name = Path(str(body["photo"])).name
        photo = cfg["paths"]["input"] / object_id / "original" / name
    else:
        photo = Path(str(body.get("path") or ""))
        if not _under(photo, _browse_roots(cfg)):
            raise ValueError("photo hors des dossiers permis")
    if not photo.is_file() or photo.suffix.lower().lstrip(".") not in PHOTO_EXT:
        raise ValueError("photo introuvable")
    return object_id, photo


def situate(cfg: dict, body: dict) -> dict:
    """Situe la photo (commande `situate`, environ 20 s), puis rend sa fiche."""
    from processing.photogrammetry import photo_in_model as pm

    object_id, photo = _situate_photo(cfg, body)
    work = cfg["paths"]["workspace"] / object_id
    if (problem := pm.situation_problem(work)):
        raise ValueError(problem)
    r = subprocess.run([PY, "-B", CLI, "situate", object_id, str(photo)], cwd=ROOT, capture_output=True, text=True,
                       timeout=600)
    sheet = _read(pm.situated_file(photo, work))
    if r.returncode or not sheet:
        lines = (r.stdout + r.stderr).strip().splitlines()
        raise ValueError(lines[-1] if lines else "échec")
    return {k: sheet.get(k) for k in ("ok", "reason", "inliers", "matches", "reprojection_px_median", "seconds")}


def measure_situated(cfg: dict, body: dict) -> dict:
    """Taille, dans le repère du modèle, de la référence cliquée sur une photo située ; et hauteur du modèle."""
    from processing.photogrammetry import photo_in_model as pm

    object_id, photo = _situate_photo(cfg, body)
    work = cfg["paths"]["workspace"] / object_id
    sheet = _read(pm.situated_file(photo, work))
    if not sheet or not sheet.get("ok"):
        raise ValueError("photo pas encore située")
    pts = body.get("points")
    if not (isinstance(pts, list) and len(pts) == 2 and all(isinstance(p, list) and len(p) == 2 for p in pts)):
        raise ValueError("deux points attendus")
    a, b = ([float(v) for v in p] for p in pts)
    if not all(math.isfinite(v) and -0.5 <= v <= 1.5 for v in a + b):
        raise ValueError("points hors de la photo")
    frame = pm.model_frame(work)
    size = pm.measure(sheet, frame["M"], str(body.get("kind")), a, b)
    if not size > 0:
        raise ValueError("mesure nulle ou négative : le pied et le sommet sont-ils bien cliqués ?")
    return {"size": size, "top": frame["top"], "scale_factor": frame["scale_factor"]}


def save_measures(cfg: dict, body: dict) -> dict:
    """Garde les mesures d'échelle d'un objet (photo ou vue 3D), pour savoir d'où vient sa hauteur réelle."""
    object_id = str(body.get("id") or "")
    if not ID_RE.match(object_id) or not (cfg["paths"]["workspace"] / object_id).is_dir():
        raise ValueError("objet inconnu")
    raw = body.get("measures")
    if not isinstance(raw, list) or len(raw) > 50:
        raise ValueError("mesures : une liste de 50 au plus")
    text = lambda v, n=120: str(v)[:n] if v is not None else None
    num = lambda v: round(float(v), 6) if isinstance(v, (int, float)) and math.isfinite(v) and v >= 0 else None
    clean = []
    for m in raw:
        if not isinstance(m, dict):
            raise ValueError("mesure illisible")
        entry = {"how": text(m.get("how"), 20), "photo": text(m.get("photo")), "what": text(m.get("what"), 40),
                 "ref_label": text(m.get("ref_label")), "ref_m": num(m.get("ref_m")), "ref_px": num(m.get("ref_px")),
                 "obj_px": num(m.get("obj_px")), "result_m": num(m.get("result_m")), "at": text(m.get("at"), 25)}
        if m.get("situated"):
            entry |= {"situated": True, "ref_kind": text(m.get("ref_kind"), 10), "ref_model": num(m.get("ref_model")),
                      "top_model": num(m.get("top_model"))}
        if entry["result_m"] is None or entry["how"] not in ("photo", "3d"):
            raise ValueError("mesure sans résultat")
        clean.append(entry)
    target = cfg["paths"]["workspace"] / object_id / MEASURES
    tmp = target.with_name(target.name + ".part")
    tmp.write_text(json.dumps({"v": 1, "measures": clean}, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, target)
    return {"saved": len(clean)}


def object_detail(cfg: dict, object_id: str) -> dict:
    object_dir, work = cfg["paths"]["input"] / object_id, cfg["paths"]["workspace"] / object_id
    manifest = importer.read_manifest(object_dir)
    if manifest is None:
        raise LookupError(object_id)
    analysis = _read(object_dir / "analysis.json") or {}
    report = _read(work / "report.json") or {}
    stages = report.get("stages", {})
    by_name = {p["name"]: p for p in analysis.get("photos", [])}
    sfm = stages.get("sfm", {})
    groups = sorted(sfm.get("model_images", {}).values(), key=len, reverse=True) if sfm.get("ok") else []
    # L'alignement nomme les copies de travail (JPEG) : on rapproche par le nom sans extension.
    group_of = {Path(n).stem: i + 1 for i, g in enumerate(groups) for n in g}
    photos = []
    for p in manifest["photos"]:
        a = by_name.get(p["name"], {})
        photos.append({"name": p["name"], "bytes": p.get("bytes"), "origin": p.get("origin"),
                       "verdict": a.get("verdict"), "use": a.get("use"), "issues": a.get("issues", []),
                       "blur_px": a.get("blur_px"), "taken": a.get("taken"), "size": [a.get("width"), a.get("height")],
                       "group": group_of.get(Path(p["name"]).stem) if sfm.get("ok") else None})
    blender = stages.get("blender", {}).get("stats", {})
    files = {k: (work / "export" / f).is_file() for k, f in
             (("high", "model_high.glb"), ("game", "model_game.glb"), ("preview", "preview.png"))}
    published = _read(cfg["paths"]["library"] / "objects" / object_id / "metadata.json")
    return {
        "summary": object_summary(cfg, object_id),
        "photos": photos,
        "videos": manifest.get("videos", []),
        "analysis": {k: analysis.get(k) for k in ("verdict", "count", "usable", "median_blur_px", "messages",
                                                  "near_duplicates", "cameras", "analyzed", "single_camera")},
        "alignment": None if not sfm else {
            "ok": sfm.get("ok"), "images": sfm.get("images"), "registered": sfm.get("registered"),
            "groups": [len(g) for g in groups], "error_px": sfm.get("mean_reprojection_error_px"),
            "seconds": sfm.get("seconds")},
        "coverage": stages.get("coverage"),
        "reconstruct": {"done": report.get("reconstructed"), "seconds": report.get("reconstruct_seconds"),
                        "stopped": report.get("stopped"),
                        "started": report.get("started"),
                        "texture_dark_fraction": stages.get("texture_check", {}).get("dark_fraction")},
        "optimize": None if not blender else {"bbox": blender.get("bbox_size"), "scale": blender.get("scale"),
                                              "top_above_ground": blender.get("top_above_ground"),
                                              "triangles": [blender.get("high_triangles"),
                                                            blender.get("game_triangles")]},
        "export": _read(work / "export" / "metadata.json"),
        "published": published,
        "measures": (_read(work / MEASURES) or {}).get("measures", []),
        "situate": situate_problem(work),
        "crop": crop.state(work, report),
        "files": files,
        # Durée et coût en batterie des reconstructions déjà faites, pour annoncer la suivante.
        "costs": reconstruct_costs(cfg),
        "power": report.get("power"),
    }


def reconstruct_costs(cfg: dict) -> dict:
    from processing import chain, power_cost

    return power_cost.summary(chain.past_reconstructions(cfg["paths"]["workspace"]))


def save_crop(cfg: dict, body: dict) -> dict:
    """Boîtes de découpe tracées dans la vue 3D, sur le GLB actuel ; la finition suivante les applique."""
    object_id = str(body.get("id") or "")
    work = cfg["paths"]["workspace"] / object_id
    if not ID_RE.match(object_id) or not work.is_dir():
        raise ValueError("objet inconnu")
    return crop.save_view_boxes(work, _read(work / "report.json") or {}, body.get("boxes"))


def generated_models(cfg: dict) -> list[dict]:
    """Modèles faits par l'IA générative : tout dossier du workspace dont metadata.json dit « génératif »."""
    out = []
    root = cfg["paths"]["workspace"]
    if not root.is_dir():
        return out
    published = _published_ids(cfg)
    for meta_path in sorted(root.glob("*/metadata.json")) + sorted(root.glob("*/*/metadata.json")) \
            + sorted(root.glob("*/*/*/metadata.json")):
        meta = _read(meta_path)
        if not meta or meta.get("method") != "génératif":
            continue
        d = meta_path.parent
        rel = d.relative_to(cfg["paths"]["data_root"]).as_posix()
        report = _read(d / "report.json") or {}
        seconds = sum((r.get("generation") or {}).get("seconds") or 0 for r in report.get("results", []))
        variant = meta.get("variant_of") or None
        box = (_read(d / "export" / "mesh_stats.json") or {}).get("bbox_size")      # Blender : Z vers le haut
        out.append({"path": rel, "name": d.name, "group": d.parent.name, "engine": meta.get("engine"),
                    "scale": meta.get("scale"), "size": {"x": box[0], "y": box[2], "z": box[1]} if box else None,
                    "variant_of": variant and {k: variant.get(k) for k in ("id", "path", "note", "source_name", "made")},
                    "variant_source": bool(variant) and (d / str(variant.get("source_file") or "-")).is_file(),
                    "refinish": (d / (meta.get("raw_mesh") or "raw/mesh.obj")).is_file(),
                    "photos": len(meta.get("source_photos", [])), "azimuths": meta.get("azimuths_deg"),
                    "triangles": meta.get("triangles"), "created": meta.get("created"),
                    "warning": meta.get("warning"), "seconds": round(seconds) or None,
                    "collision": _collision_summary(meta.get("collision")),
                    "files": {k: f"{rel}/{v}" for k, v in (meta.get("files") or {}).items()
                              if (d / v).is_file()},
                    "inputs": [f"{rel}/{p.name}" for p in sorted(d.glob("input_*.png"))],
                    "library_id": importer.slugify(d.name), "published": importer.slugify(d.name) in published,
                    "buggy": (meta.get("adapters") or {}).get("3d_buggy"), "location": meta.get("location"), "place": meta.get("place"),
                    "sent": _delivery(cfg, meta, rel)})
    out.sort(key=lambda m: m.get("created") or "", reverse=True)
    return out


def _published_ids(cfg: dict) -> set[str]:
    return {o["id"] for o in (_read(cfg["paths"]["library"] / "index.json") or {"objects": []})["objects"]}


def imported_models(cfg: dict) -> list[dict]:
    """Modèles 3D déjà faits, importés d'un fichier (workspace/importes/<id>/, fiche dans export/)."""
    root = cfg["paths"]["workspace"] / model_import.FOLDER
    out = []
    if not root.is_dir():
        return out
    published = _published_ids(cfg)
    for meta_path in sorted(root.glob("*/export/metadata.json")):
        meta = _read(meta_path)
        if not meta:
            continue
        d = meta_path.parent.parent
        rel = d.relative_to(cfg["paths"]["data_root"]).as_posix()
        source = meta.get("source") or {}
        out.append({"path": rel, "id": meta.get("id"), "name": meta.get("name"), "category": meta.get("category"),
                    "source": source, "source_exists": bool(source.get("file")) and Path(source["file"]).is_file(),
                    "scale": meta.get("scale"), "unit": meta.get("unit"), "size": meta.get("size"),
                    "triangles": meta.get("triangles"), "textures": meta.get("textures"),
                    "conversion": meta.get("conversion"), "godot": meta.get("godot"), "created": meta.get("created"),
                    "seconds": meta.get("seconds"), "collision": _collision_summary(meta.get("collision")),
                    "files": {k: f"{rel}/export/{v}" for k, v in (meta.get("files") or {}).items()
                              if (d / "export" / v).is_file()},
                    "published": meta.get("id") in published,
                    "buggy": (meta.get("adapters") or {}).get("3d_buggy"), "location": meta.get("location"), "place": meta.get("place"),
                    "sent": _delivery(cfg, meta, rel)})
    out.sort(key=lambda m: m.get("created") or "", reverse=True)
    return out


def _collision_summary(col: dict | None) -> dict | None:
    """Ce que la page affiche de l'enveloppe de collision (sans la liste des points)."""
    if not col:
        return None
    return {"type": col.get("type"), "points": len(col.get("points", [])), "outside_max": col.get("outside_max")}


def library(cfg: dict) -> dict:
    index = _read(cfg["paths"]["library"] / "index.json") or {"objects": []}
    from exporters.library import height_above_ground

    for o in index.get("objects", []):
        if "height_above_ground" not in o:
            meta = _read(cfg["paths"]["library"] / o["path"] / (o.get("metadata") or "metadata.json")) or {}
            o["height_above_ground"] = height_above_ground(meta) if o.get("scale_known") else None
        o["files_url"] = {k: f"library/{o['path']}/{v}" for k, v in (o.get("files") or {}).items()}
    return index


def page_html() -> tuple[str, bool]:
    """La page, et si elle se sert de la copie locale de three.js (même version que celle qu'elle nomme)."""
    html = PAGE.read_text(encoding="utf-8")
    wanted = re.search(re.escape(CDN) + r"/npm/three@([0-9.]+)/", html)
    try:
        have = (VENDOR_THREE / "VERSION").read_text(encoding="utf-8").split()[0]
    except (OSError, IndexError):
        have = None
    if not wanted or have != wanted.group(1) or not (VENDOR_THREE / "build" / "three.module.js").is_file():
        return html, False
    return html.replace(f"{CDN}/npm/three@{have}/", "/vendor/three/"), True


def scout_report(cfg: dict) -> dict:
    """Le dernier repérage le long des trajets (chantrea-3d scout), et ce qu'il faut pour le refaire."""
    import glob

    conf, osm = cfg.get("scout") or {}, cfg.get("osm") or {}
    extract = Path(os.path.expanduser(str(osm["extract"]))) if osm.get("extract") else None
    routes = 0
    for pattern in conf.get("routes") or []:
        routes += len(glob.glob(os.path.expanduser(str(pattern).replace("{data_root}", str(cfg["paths"]["data_root"])))))
    report = _read(cfg["paths"]["workspace"] / "reperage" / "reperage.json")
    if report:
        for r in report.get("routes", []):
            r.pop("file", None)                      # le chemin d'un trajet n'a rien à faire dans la page
    return {"report": report,
            "configured": {"extract": extract.name if extract else None, "extract_found": bool(extract and extract.is_file()),
                           "routes": routes, "within_m": conf.get("within_m") or 50}}


# -------------------------------------------------------------------------------------------------- thumbnails
_thumb_lock = threading.Semaphore(3)


def thumbnail(cfg: dict, source: Path, side: int = 360) -> bytes:
    """Vignette JPEG sans métadonnées (ni GPS ni date), gardée dans cache/gui_thumbs/ du disque de données."""
    from PIL import Image, ImageOps

    st = source.stat()
    import hashlib

    key = hashlib.sha1(f"{source}|{st.st_size}|{int(st.st_mtime)}|{side}".encode()).hexdigest()[:20] + ".jpg"
    cache = cfg["paths"]["cache"] / "gui_thumbs"
    hit = cache / key
    if hit.is_file():
        return hit.read_bytes()
    with _thumb_lock:
        if source.suffix.lower() in (".heic", ".heif"):
            import pillow_heif
            pillow_heif.register_heif_opener()
        with Image.open(source) as im:
            im.draft("RGB", (side * 2, side * 2))
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                flat = Image.new("RGB", im.size, (128, 128, 128))
                flat.paste(im, mask=im.getchannel("A"))
                im = flat
            im = im.convert("RGB")
            im.thumbnail((side, side))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=82)
    data = buf.getvalue()
    try:
        cache.mkdir(parents=True, exist_ok=True)
        hit.write_bytes(data)
    except OSError:
        pass
    return data


# ---------------------------------------------------------------------------------------------------------- jobs
class Jobs:
    """Un calcul à la fois, lancé par l'interface. Sortie écrite au fil de l'eau dans logs/gui/."""

    KEEP = 60   # calculs gardés dans l'historique (logs/gui/history.json)

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.current: dict | None = None
        self.history: list[dict] = self._load()
        self.counter = max((j.get("n", 0) for j in self.history), default=0)

    # Historique gardé d'un lancement à l'autre, avec la batterie au début et à la fin de chaque calcul : c'est
    # ainsi que le coût réel d'une étape en batterie se mesure, au lieu de s'estimer.
    def _history_file(self) -> Path:
        return self.cfg["paths"]["logs"] / "gui" / "history.json"

    def _load(self) -> list[dict]:
        try:
            jobs = json.loads(self._history_file().read_text(encoding="utf-8")).get("jobs", [])
        except (OSError, ValueError):
            return []
        for j in jobs:
            if j.get("status") == "running":
                j["status"] = "interrompu"   # le serveur s'est arrêté pendant le calcul
        return jobs[:self.KEEP]

    def _save(self) -> None:
        try:
            target = self._history_file()
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".part")
            tmp.write_text(json.dumps({"v": 1, "jobs": [self.public(j) for j in self.history]}, indent=1,
                                      ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, target)
        except OSError:
            pass   # disque de données absent : l'historique reste en mémoire

    def public(self, job: dict | None) -> dict | None:
        if job is None:
            return None
        out = {k: job.get(k) for k in ("n", "kind", "label", "target", "argv_text", "started", "finished",
                                       "status", "returncode", "log", "battery", "seconds")}
        if out["seconds"] is None and job.get("t0"):
            out["seconds"] = round(time.time() - job["t0"])
        return out

    def start(self, kind: str, label: str, target: str | None, argv: list[str], *, cwd: Path = ROOT) -> dict:
        with self.lock:
            if self.current and self.current["status"] == "running":
                raise RuntimeError(f"un calcul est déjà en cours : {self.current['label']}")
            self.counter += 1
            logs = self.cfg["paths"]["logs"] / "gui"
            logs.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            safe = re.sub(r"[^\w.-]+", "_", target)[-80:] if target else ""
            log = logs / f"{stamp}-{kind}{'-' + safe if safe else ''}.log"
            argv_text = " ".join(a if re.match(r"^[\w./:=+-]+$", a) else repr(a) for a in argv)
            fh = open(log, "w", encoding="utf-8")
            fh.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} {argv_text}\n")
            fh.flush()
            env = dict(os.environ, PYTHONUNBUFFERED="1")
            proc = subprocess.Popen(argv, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    env=env, start_new_session=True)
            job = {"n": self.counter, "kind": kind, "label": label, "target": target, "argv_text": argv_text,
                   "started": time.strftime("%Y-%m-%d %H:%M:%S"), "finished": None, "status": "running",
                   "returncode": None, "log": str(log), "proc": proc, "fh": fh, "t0": time.time(),
                   "battery": [preflight.power().get("battery_percent"), None], "seconds": None}
            self.current = job
            threading.Thread(target=self._wait, args=(job,), daemon=True).start()
            return job

    def _wait(self, job: dict) -> None:
        code = job["proc"].wait()
        job["fh"].write(f"\n# fin {time.strftime('%Y-%m-%d %H:%M:%S')}, code {code}\n")
        job["fh"].close()
        with self.lock:
            job["returncode"] = code
            job["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
            job["seconds"] = round(time.time() - job["t0"])
            job["battery"][1] = preflight.power().get("battery_percent")
            if job["status"] == "running":
                job["status"] = "ok" if code == 0 else "failed"
            self.history.insert(0, job)
            del self.history[self.KEEP:]
            self._save()

    def stop(self) -> bool:
        job = self.current
        if not job or job["status"] != "running":
            return False
        job["status"] = "stopped"
        try:
            os.killpg(job["proc"].pid, signal.SIGINT)   # comme Ctrl+C : les commandes se terminent proprement
        except ProcessLookupError:
            return True

        def escalate():
            time.sleep(20)
            if job["proc"].poll() is None:
                try:
                    os.killpg(job["proc"].pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        threading.Thread(target=escalate, daemon=True).start()
        return True

    def tail(self, n: int, offset: int) -> dict:
        job = self.current if self.current and self.current["n"] == n else \
            next((j for j in self.history if j["n"] == n), None)
        if job is None or not Path(job["log"]).is_file():
            raise LookupError(n)
        with open(job["log"], "rb") as fh:
            fh.seek(offset)
            data = fh.read(512 * 1024)
        return {"job": self.public(job), "text": data.decode("utf-8", errors="replace"), "offset": offset + len(data)}


def _num(v, kind=float, lo=None, hi=None):
    if v in (None, ""):
        return None
    x = kind(v)
    if (lo is not None and x < lo) or (hi is not None and x > hi):
        raise ValueError(f"valeur hors limites : {v}")
    return x


def build_job(cfg: dict, body: dict) -> tuple[str, str, str | None, list[str]]:
    """Traduit une demande de la page en ligne de commande, en ne gardant que des options connues."""
    kind = body.get("kind")
    o = body.get("options") or {}
    cli = [PY, "-B", "-u", CLI]

    def need_id():
        object_id = body.get("id", "")
        if not ID_RE.match(object_id) or not (cfg["paths"]["input"] / object_id / importer.MANIFEST).is_file():
            raise ValueError(f"objet inconnu : {object_id!r}")
        return object_id

    def flag(name, opt):
        return [opt] if o.get(name) else []

    if kind == "import":
        sources = [Path(s) for s in body.get("sources", [])]
        if not sources:
            raise ValueError("aucune source choisie")
        for s in sources:
            if not s.exists() or not _under(s, _browse_roots(cfg)):
                raise ValueError(f"source introuvable ou hors des dossiers permis : {s}")
            if s.is_file() and s.suffix.lower().lstrip(".") not in PHOTO_EXT | importer.VIDEO_EXTENSIONS | {"zip"}:
                raise ValueError(f"ni photo, ni vidéo, ni archive .zip : {s.name}")
        argv = cli + ["import", *map(str, sources)]
        object_id = None
        if body.get("id"):
            object_id = importer.slugify(body["id"])
            argv += ["--id", object_id]
        if (f := _num(o.get("frames"), int, 5, 400)) is not None:
            argv += ["--frames", str(f)]
        if (c := _num(o.get("crop_bottom"), float, 0, 0.6)):
            argv += ["--crop-bottom", f"{c:g}"]
        if o.get("no_undistort"):
            argv += ["--no-undistort"]
        return kind, f"Import{' de ' + object_id if object_id else ''}", object_id, argv
    if kind == "analyze":
        object_id = need_id()
        return kind, f"Analyse de {object_id}", object_id, cli + ["analyze", object_id]
    if kind == "reconstruct":
        object_id = need_id()
        argv = cli + ["reconstruct", object_id]
        argv += flag("align_only", "--align-only") + flag("restart", "--restart") + flag("force", "--force") \
            + flag("refine", "--refine") + flag("keep_ground", "--keep-ground") + flag("all_photos", "--all-photos")
        if (r := _num(o.get("resolution_level"), int, 0, 3)) is not None:
            argv += ["--resolution-level", str(r)]
        label = ("Alignement seul" if o.get("align_only") else "Reconstruction") + f" de {object_id}"
        return kind, label, object_id, argv
    if kind == "optimize":
        object_id = need_id()
        argv = cli + ["optimize", object_id] + flag("force", "--force")
        if (h := _num(o.get("height"), float, 0.001, 1000)) is not None:
            argv += ["--height", str(h)]
        elif (L := _num(o.get("longest"), float, 0.001, 1000)) is not None:
            argv += ["--longest", str(L)]
        if (t := _num(o.get("game_triangles"), int, 200, 200000)) is not None:
            argv += ["--game-triangles", str(t)]
        if (t := _num(o.get("game_texture"), int, 128, 4096)) is not None:
            argv += ["--game-texture", str(t)]
        return kind, f"Finition de {object_id}", object_id, argv
    if kind == "export":
        object_id = need_id()
        argv = cli + ["export", object_id]
        if o.get("name"):
            argv += ["--name", str(o["name"])[:120]]
        return kind, f"Export de {object_id}", object_id, argv
    def model_path(*folders):
        rel = str(body.get("path") or "")
        folder = (cfg["paths"]["data_root"] / rel).resolve()
        roots = [cfg["paths"]["workspace"] / f for f in folders]
        if not rel or ".." in Path(rel).parts or not _under(folder, roots) \
                or not (folder / "export" / "model_high.glb").is_file():
            raise ValueError(f"modèle introuvable : {rel!r}")
        return rel, folder

    if kind == "model":
        src = Path(str(body.get("file") or ""))
        if not src.is_file() or not _under(src, _browse_roots(cfg)) or src.suffix.lower().lstrip(".") not in MODEL_EXT:
            raise ValueError(f"fichier 3D introuvable ou refusé : {src}")
        model_id = importer.slugify(body.get("id") or src.stem)
        if not NAME_RE.match(model_id):
            raise ValueError("nom invalide")
        argv = cli + ["model", str(src), "--id", model_id] + flag("replace", "--replace")
        if o.get("name"):
            argv += ["--name", str(o["name"])[:120]]
        if o.get("real_size") is False:
            argv += ["--unknown-scale"]
        if (h := _num(o.get("height"), float, 0.001, 1000)) is not None:
            argv += ["--height", str(h)]
        elif (L := _num(o.get("longest"), float, 0.001, 1000)) is not None:
            argv += ["--longest", str(L)]
        if (t := _num(o.get("game_triangles"), int, 200, 200000)) is not None:
            argv += ["--game-triangles", str(t)]
        return kind, f"Import du modèle {src.name}", f"workspace/{model_import.FOLDER}/{model_id}", argv
    def size_args():
        if (h := _num(o.get("height"), float, 0.001, 1000)) is not None:
            return ["--height", str(h)]
        if (L := _num(o.get("longest"), float, 0.001, 1000)) is not None:
            return ["--longest", str(L)]
        return []

    if kind == "scale":
        # Taille réelle d'un modèle généré : sa finition est refaite à cette taille.
        rel, folder = model_path("generatif", "kampot-generatif")
        return kind, f"Taille réelle de {folder.name}", rel, cli + ["scale", rel] + size_args()
    if kind == "variant":
        # Fichier retouché dans Blender, gardé comme variante d'un modèle généré.
        rel, folder = model_path("generatif", "kampot-generatif")
        src = Path(str(body.get("file") or ""))
        if not src.is_file() or not _under(src, _browse_roots(cfg)) or src.suffix.lower().lstrip(".") not in MODEL_EXT:
            raise ValueError(f"fichier 3D introuvable ou refusé : {src}")
        variant_id = importer.slugify(body.get("id") or src.stem)
        if not NAME_RE.match(variant_id):
            raise ValueError("nom invalide")
        argv = cli + ["variant", rel, str(src), "--id", variant_id] + flag("replace", "--replace") + size_args()
        if o.get("name"):
            argv += ["--name", str(o["name"])[:120]]
        if o.get("note"):
            argv += ["--note", str(o["note"])[:120]]
        return kind, f"Variante {variant_id} de {folder.name}", f"workspace/generatif/{variant_id}", argv
    if kind == "publish":
        if body.get("path"):
            rel, folder = model_path(model_import.FOLDER, "generatif", "kampot-generatif")
            ref, target = rel, rel
        else:
            ref = target = need_id()
        argv = cli + ["publish", ref] + flag("replace", "--replace")
        if o.get("category"):
            argv += ["--category", importer.slugify(str(o["category"]))]
        if o.get("name"):
            argv += ["--name", str(o["name"])[:120]]
        return kind, f"Publication de {Path(target).name}", target, argv
    if kind in ("locate", "send"):
        if body.get("path"):
            ref, _ = model_path(model_import.FOLDER, "generatif", "kampot-generatif")
        else:
            ref = need_id()
        argv = cli + [kind, ref]
        if kind == "send":
            argv += flag("no_landmark", "--no-landmark") + flag("again", "--again")
            return kind, f"Envoi de {Path(ref).name} à l'éditeur de circuits", ref, argv
        argv += flag("osm", "--osm") + flag("place", "--place") + flag("keep_name", "--keep-name") + flag("overpass", "--overpass")
        pick = str(o.get("pick") or "")
        if pick:
            if not re.fullmatch(r"gps|manual|(node|way|relation)/\d{1,15}", pick):
                raise ValueError("choix de position inconnu")
            argv += ["--pick", pick]
        if o.get("lat") not in (None, "") or o.get("lon") not in (None, ""):
            lat, lon = _num(o.get("lat"), float, -90, 90), _num(o.get("lon"), float, -180, 180)
            if lat is None or lon is None:
                raise ValueError("latitude et longitude, toutes les deux")
            argv += ["--at", f"{lat},{lon}"]
        if o.get("heading") == "route":
            argv += ["--heading", "route"]
        elif (h := _num(o.get("heading"), float, 0, 360)) is not None:
            argv += ["--heading", str(h)]
        return kind, f"Position de {Path(ref).name}", ref, argv
    if kind == "doctor":
        return kind, "Diagnostic", None, cli + ["doctor"]
    if kind == "scout":
        argv = cli + ["scout"]
        if (w := _num(o.get("within"), float, 5, 500)) is not None:
            argv += ["--within", f"{w:g}"]
        return kind, "Repérage le long des trajets", None, argv
    if kind == "recipe":
        # Un objet de photogrammétrie (id) ou un modèle généré (path, relatif au disque de données).
        if body.get("path"):
            rel = str(body["path"])
            folder = (cfg["paths"]["data_root"] / rel).resolve()
            if ".." in Path(rel).parts or not _under(folder, [cfg["paths"]["workspace"]]) \
                    or not (folder / "export" / "model_high.glb").is_file():
                raise ValueError(f"modèle introuvable : {rel!r}")
            ref, target, label = str(folder), rel, folder.name
        else:
            ref = target = label = need_id()
        argv = cli + ["recipe", ref] + flag("refresh_game", "--refresh-game")
        if (h := _num(o.get("height"), float, 0.01, 60)) is not None:
            argv += ["--height", str(h)]
        if (t := _num(o.get("turn"), float, -360, 360)) is not None:
            argv += ["--turn", str(t)]
        if o.get("name"):
            argv += ["--name", str(o["name"])[:60]]
        return kind, f"Recette 3D Buggy de {label}", target, argv
    if kind == "generate":
        if not Path(PY_GEN).is_file():
            raise ValueError("l'environnement génératif .venv-gen manque")
        photos = [Path(p) for p in body.get("photos", [])]
        if not 1 <= len(photos) <= 2:
            raise ValueError("une ou deux photos")
        for p in photos:
            if not p.is_file() or not _under(p, _browse_roots(cfg)) or p.suffix.lower().lstrip(".") not in PHOTO_EXT:
                raise ValueError(f"photo introuvable ou refusée : {p}")
        name = importer.slugify(body.get("name") or photos[0].stem)
        if not NAME_RE.match(name):
            raise ValueError("nom de sortie invalide")
        out = cfg["paths"]["workspace"] / "generatif" / name
        if (out / "report.json").is_file() and not o.get("overwrite"):
            raise ValueError(f"« {name} » existe déjà : choisir un autre nom")
        engine = o.get("engine", "auto")
        if engine not in ("auto", "trellis", "triposr"):
            raise ValueError("moteur inconnu")
        argv = [PY_GEN, "-B", "-u", GEN, *map(str, photos), "--out", str(out), "--engine", engine]
        if len(photos) == 2 and (ang := _num(o.get("angle2"), float, -360, 360)) is not None:
            argv += ["--angle2", str(ang)]
        if o.get("attention") in ("fast", "exact"):
            argv += ["--attention", o["attention"]]
        return kind, f"Génération « {name} » ({engine})", name, argv
    raise ValueError(f"demande inconnue : {kind!r}")


# --------------------------------------------------------------------------------------------------------- serveur
class Handler(BaseHTTPRequestHandler):
    server_version = "chantrea-3d-gui"

    @property
    def app(self) -> "App":
        return self.server.app  # type: ignore[attr-defined]

    def log_message(self, fmt, *args):   # pas de journal par requête
        pass

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, data, code: int = 200) -> None:
        self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, code: int, text: str) -> None:
        self._json({"error": text}, code)

    def _local_host(self) -> bool:
        # protège d'une page tierce qui ferait pointer un nom de domaine sur 127.0.0.1
        return self.headers.get("Host", "") in (f"127.0.0.1:{self.app.port}", f"localhost:{self.app.port}")

    def _allowed(self, query: dict) -> bool:
        if not self._local_host():
            return False
        token = self.headers.get("X-Token") or (query.get("t") or [""])[0]
        return secrets.compare_digest(token, self.app.token)

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        path = unquote(url.path)
        if path in ("/", "/index.html"):
            if not self._allowed(q):
                return self._send(403, "Ouvrir l'interface avec ./chantrea-3d-gui".encode(), "text/plain; charset=utf-8")
            html, local = page_html()
            cdn = "" if local else " " + CDN
            return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8",
                              {"Content-Security-Policy": f"default-src 'self'; script-src 'self' 'unsafe-inline'{cdn}; "
                               "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                               f"connect-src 'self'{cdn} blob: data:; frame-ancestors 'none'"})
        if path.startswith("/vendor/three/"):
            # Code libre et public, demandé par la carte d'import (qui ne peut pas porter le jeton) : servi sans
            # jeton, mais à cette machine seulement (en-tête Host), et rien d'autre que les .js de la copie locale.
            src = (VENDOR_THREE / path[len("/vendor/three/"):]).resolve()
            if not self._local_host() or not _under(src, [VENDOR_THREE.resolve()]) or src.suffix != ".js" or not src.is_file():
                return self._error(404, "introuvable")
            return self._send(200, src.read_bytes(), "text/javascript; charset=utf-8")
        if not self._allowed(q):
            return self._error(403, "jeton absent ou faux")
        cfg = self.app.cfg
        try:
            if path == "/api/state":
                job = self.app.jobs.current
                return self._json({"machine": machine(cfg), "job": self.app.jobs.public(job),
                                   "history": [self.app.jobs.public(j) for j in self.app.jobs.history[:30]]})
            if path == "/api/objects":
                return self._json([object_summary(cfg, i) for i in object_ids(cfg)])
            if path.startswith("/api/objects/"):
                object_id = path.split("/")[3]
                if not ID_RE.match(object_id):
                    return self._error(404, "objet inconnu")
                return self._json(object_detail(cfg, object_id))
            if path == "/api/generated":
                return self._json(generated_models(cfg))
            if path == "/api/imported":
                return self._json(imported_models(cfg))
            if path == "/api/library":
                return self._json(library(cfg))
            if path == "/api/scout":
                return self._json(scout_report(cfg))
            if path == "/api/browse":
                return self._json(self._browse(cfg, (q.get("path") or [""])[0]))
            if path == "/api/log":
                return self._json(self.app.jobs.tail(int(q["n"][0]), int((q.get("from") or ["0"])[0])))
            if path == "/thumb/object":
                object_id, name = q["id"][0], q["name"][0]
                if not ID_RE.match(object_id) or "/" in name or name.startswith("."):
                    return self._error(404, "introuvable")
                src = cfg["paths"]["input"] / object_id / "original" / name
                return self._send(200, thumbnail(cfg, src, int((q.get("side") or ["360"])[0])), "image/jpeg")
            if path == "/thumb/video":
                try:
                    src = self._video_path(q.get("path", [""])[0])
                    t = float(q["at"][0])
                    side = min(1280, max(120, int((q.get("side") or ["960"])[0])))
                    return self._send(200, video_preview(cfg, src, t, side), "image/jpeg")
                except (ValueError, KeyError, OSError, subprocess.SubprocessError):
                    return self._error(404, "image introuvable")
            if path == "/api/video":
                try:
                    return self._json(video_info(self._video_path(q.get("path", [""])[0])))
                except (ValueError, OSError, subprocess.SubprocessError) as exc:
                    return self._error(400, str(exc))
            if path == "/thumb/file":
                src = Path(q["path"][0])
                if not src.is_file() or not _under(src, _browse_roots(cfg)) \
                        or src.suffix.lower().lstrip(".") not in PHOTO_EXT:
                    return self._error(404, "introuvable")
                return self._send(200, thumbnail(cfg, src, int((q.get("side") or ["240"])[0])), "image/jpeg")
            if path.startswith("/data/"):
                rel = path[len("/data/"):]
                src = (cfg["paths"]["data_root"] / rel)
                if not _under(src, [cfg["paths"]["data_root"]]) or not src.is_file() \
                        or src.suffix.lower() not in SERVED_EXT:
                    return self._error(404, "introuvable")
                ctype = "model/gltf-binary" if src.suffix.lower() == ".glb" else \
                    (mimetypes.guess_type(src.name)[0] or "application/octet-stream")
                return self._send(200, src.read_bytes(), ctype)
        except LookupError:
            return self._error(404, "introuvable")
        except (KeyError, ValueError) as exc:
            return self._error(400, str(exc))
        except OSError as exc:
            return self._error(500, str(exc))
        return self._error(404, "introuvable")

    def do_POST(self):
        url = urlparse(self.path)
        if not self._allowed(parse_qs(url.query)):
            return self._error(403, "jeton absent ou faux")
        length = int(self.headers.get("Content-Length") or 0)
        if length > 64 * 1024:
            return self._error(413, "demande trop grande")
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._error(400, "JSON illisible")
        cfg = self.app.cfg
        if url.path == "/api/jobs":
            if not cfg["paths"]["data_root"].is_dir():
                return self._error(409, f"disque de données absent : {cfg['paths']['data_root']}. "
                                        "S'il n'est pas monté : udisksctl mount -b /dev/sda1")
            try:
                kind, label, target, argv = build_job(cfg, body)
                job = self.app.jobs.start(kind, label, target, argv)
            except ValueError as exc:
                return self._error(400, str(exc))
            except RuntimeError as exc:
                return self._error(409, str(exc))
            return self._json({"job": self.app.jobs.public(job)})
        if url.path == "/api/jobs/stop":
            return self._json({"stopped": self.app.jobs.stop()})
        if url.path == "/api/frame":
            try:
                return self._json(grab_frame(cfg, self._video_path(str(body.get("path") or "")),
                                             float(body.get("t")), bool(body.get("undistort", True))))
            except (ValueError, TypeError, OSError, subprocess.SubprocessError, RuntimeError) as exc:
                return self._error(400, str(exc))
        if url.path in ("/api/situate", "/api/measure-situated"):
            try:
                return self._json((situate if url.path == "/api/situate" else measure_situated)(cfg, body))
            except (ValueError, TypeError, OSError, subprocess.SubprocessError) as exc:
                return self._error(400, str(exc))
        if url.path == "/api/crop":
            try:
                return self._json(save_crop(cfg, body))
            except (ValueError, TypeError, KeyError, OSError) as exc:
                return self._error(400, str(exc))
        if url.path == "/api/measures":
            try:
                return self._json(save_measures(cfg, body))
            except ValueError as exc:
                return self._error(400, str(exc))
        if url.path in ("/api/blender", "/api/mount"):
            try:
                return self._json(open_in_blender(cfg, body) if url.path == "/api/blender" else mount_data_disk(cfg))
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                return self._error(400, str(exc))
        return self._error(404, "introuvable")

    def _video_path(self, raw: str) -> Path:
        src = Path(raw)
        if not src.is_file() or not _under(src, _browse_roots(self.app.cfg)) \
                or src.suffix.lower().lstrip(".") not in importer.VIDEO_EXTENSIONS | {"lrv"}:
            raise ValueError("vidéo introuvable ou hors des dossiers permis")
        return src

    def _browse(self, cfg: dict, raw: str) -> dict:
        roots = _browse_roots(cfg)
        path = Path(raw).expanduser() if raw else Path.home()
        if not path.is_dir() or not _under(path, roots):
            path = Path.home()
        path = path.resolve()
        entries = []
        try:
            children = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError as exc:
            return {"path": str(path), "error": str(exc), "entries": [], "places": self._places(cfg)}
        for p in children:
            if p.name.startswith("."):
                continue
            try:
                if p.is_dir():
                    entries.append({"name": p.name, "type": "dir"})
                else:
                    ext = p.suffix.lower().lstrip(".")
                    kind = "photo" if ext in PHOTO_EXT else "video" if ext in importer.VIDEO_EXTENSIONS \
                        else "zip" if ext == "zip" else "model" if ext in MODEL_EXT else None
                    # Copie basse définition d'une GoPro restée seule : listée à part, car « Image d'une vidéo… »
                    # sait la lire mais pas l'import d'un tour filmé. À côté de sa GX….MP4, elle ferait doublon.
                    if ext == "lrv" and gopro_full(p) == p:
                        kind = "proxy"
                    if kind:
                        entries.append({"name": p.name, "type": kind, "bytes": p.stat().st_size})
            except OSError:
                continue
        parent = path.parent if path != path.parent and _under(path.parent, roots) else None
        return {"path": str(path), "parent": str(parent) if parent else None, "entries": entries,
                "places": self._places(cfg)}

    @staticmethod
    def _places(cfg: dict) -> list[dict]:
        home = Path.home()
        places = [{"label": "Dossier personnel", "path": str(home)}]
        for name in ("Téléchargements", "Downloads", "Images", "Pictures", "Vidéos", "Videos"):
            if (home / name).is_dir():
                places.append({"label": name, "path": str(home / name)})
        if cfg["paths"]["data_root"].is_dir():
            places.append({"label": "Disque de données", "path": str(cfg["paths"]["data_root"])})
        return places


class App:
    def __init__(self, port: int):
        self.cfg = settings.load()
        self.port = port
        self.token = secrets.token_urlsafe(24)
        self.jobs = Jobs(self.cfg)


def main() -> int:
    ap = argparse.ArgumentParser(description="interface graphique locale de Chantrea 3D Factory")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    a = ap.parse_args()
    app = App(a.port)
    httpd = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    httpd.daemon_threads = True
    httpd.app = app  # type: ignore[attr-defined]
    url = f"http://127.0.0.1:{a.port}/?t={app.token}"
    # Le jeton est rangé dans le dossier d'exécution de l'utilisateur (lisible par lui seul) pour le lanceur.
    STATE_FILE = state_file(a.port)
    STATE_FILE.write_text(json.dumps({"pid": os.getpid(), "port": a.port, "url": url}), encoding="utf-8")
    os.chmod(STATE_FILE, 0o600)
    print("Chantrea 3D Factory, interface :", url, flush=True)

    def bye(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, bye)
    # Lancé en arrière-plan (nohup … &), le serveur hérite d'un Ctrl+C ignoré, que ses calculs hériteraient à leur
    # tour : le bouton « Arrêter » serait sans effet. On rétablit le comportement normal.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if app.jobs.current and app.jobs.current["status"] == "running":
            print("calcul en cours laissé à lui-même :", app.jobs.current["label"], flush=True)
        try:
            if json.loads(STATE_FILE.read_text()).get("pid") == os.getpid():
                STATE_FILE.unlink()
        except (OSError, ValueError):
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
