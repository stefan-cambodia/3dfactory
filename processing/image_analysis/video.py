"""Entrée vidéo : un tour filmé de l'objet, dont on tire les images les plus nettes.

Trente à soixante secondes en tournant lentement autour de l'objet donnent 60 à 150 vues, plus qu'une série de
photos. Deux passes de ffmpeg, sans fichier intermédiaire :

1. examen : la vidéo est lue à quelques images par seconde, en petit et en niveaux de gris ; chaque image reçoit
   une note de netteté (dérivée seconde dans la direction la plus floue, sur ses zones les plus détaillées)
   et une empreinte ;
2. extraction : la durée est coupée en autant de tranches que d'images voulues, la plus nette de chaque tranche
   est gardée, sauf si la caméra n'a pas bougé depuis la précédente ; ces images-là sont relues en pleine
   taille et écrites en JPEG par Pillow.

La vidéo d'origine n'est pas modifiée. Limites connues : une image de vidéo est moins définie qu'une photo
(compression, obturateur déroulant) ; une vidéo HDR (HLG, PQ) est ramenée en SDR par la chaîne zscale et tonemap
de ffmpeg, dont le rendu des couleurs n'a pas été vérifié sur une vraie vidéo de téléphone.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

SCORE_WIDTH = 640
MIN_CHANGE = 0.03          # part de l'empreinte qui doit changer entre deux images gardées (caméra immobile sinon)
HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}
HDR_TO_SDR = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
              "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")


def probe(path: Path) -> dict:
    """Taille affichée (rotation comprise), durée, cadence, codec et caractère HDR d'une vidéo."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,codec_name,color_transfer,duration:"
                        "stream_tags=rotate:stream_side_data=rotation:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise ValueError(f"vidéo illisible : {Path(path).name} ({r.stderr.strip()[:200]})")
    data = json.loads(r.stdout or "{}")
    if not data.get("streams"):
        raise ValueError(f"aucune piste vidéo dans {Path(path).name}")
    stream = data["streams"][0]
    rotation = 0
    for side in stream.get("side_data_list", []):
        if "rotation" in side:
            rotation = int(round(float(side["rotation"])))
    if not rotation and stream.get("tags", {}).get("rotate"):
        rotation = int(stream["tags"]["rotate"])
    width, height = int(stream["width"]), int(stream["height"])
    if abs(rotation) % 180 == 90:
        width, height = height, width
    num, _, den = stream.get("avg_frame_rate", "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    duration = float(stream.get("duration") or data.get("format", {}).get("duration") or 0)
    return {"width": width, "height": height, "rotation": rotation, "fps": round(fps, 3),
            "duration_s": round(duration, 3), "codec": stream.get("codec_name"),
            "hdr": stream.get("color_transfer") in HDR_TRANSFERS, "color_transfer": stream.get("color_transfer")}


def sharpness(grey) -> float:
    """Netteté relative d'une image en niveaux de gris, pour comparer des images voisines.

    Dérivée seconde dans quatre directions (horizontale, verticale, deux diagonales) ; pour chacune, variance
    moyenne sur le quart de zones le plus détaillé (un fond uni ou flou ne tire pas la note vers le bas) ; on
    garde la direction la plus faible. Un bougé n'étale les détails que dans son sens : le laplacien, qui mêle
    toutes les directions, ne le voit qu'à moitié (essai du 2026-12-04 : rapport de 2,3 seulement entre une
    image nette et la même bougée de 17 px).
    """
    import cv2
    import numpy as np

    kernels = (np.array([[1, -2, 1]], np.float32), np.array([[1], [-2], [1]], np.float32),
               np.array([[1, 0, 0], [0, -2, 0], [0, 0, 1]], np.float32),
               np.array([[0, 0, 1], [0, -2, 0], [1, 0, 0]], np.float32))
    h, w = grey.shape
    n = 6
    worst = None
    for kernel in kernels:
        d = cv2.filter2D(grey, cv2.CV_32F, kernel)
        tiles = [d[i * h // n:(i + 1) * h // n, j * w // n:(j + 1) * w // n].var() for i in range(n) for j in range(n)]
        score = float(np.sort(tiles)[-(n * n // 4):].mean())
        worst = score if worst is None else min(worst, score)
    return worst


def _read_frames(cmd: list[str], frame_bytes: int):
    """Lance ffmpeg et rend ses images brutes une à une."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        while True:
            data = proc.stdout.read(frame_bytes)
            if len(data) < frame_bytes:
                break
            yield data
    finally:
        proc.stdout.close()
        error = proc.stderr.read().decode(errors="replace")
        proc.stderr.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg a échoué : " + error.strip()[-300:])


def score_frames(path: Path, info: dict, *, sample_fps: float = 6.0) -> list[dict]:
    """Examine la vidéo à `sample_fps` images par seconde : rang, instant, netteté et empreinte de chaque image."""
    import numpy as np

    from processing.image_analysis.quality import difference_hash

    w = min(SCORE_WIDTH, info["width"]) // 2 * 2
    h = max(2, round(w * info["height"] / info["width"] / 2) * 2)
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vf", f"fps={sample_fps:g},scale={w}:{h}",
           "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    scores = []
    for index, data in enumerate(_read_frames(cmd, w * h)):
        grey = np.frombuffer(data, dtype=np.uint8).reshape(h, w).astype(np.float32)
        scores.append({"index": index, "time_s": round(index / sample_fps, 3), "sharpness": sharpness(grey),
                       "hash": difference_hash(grey)})
    return scores


def choose_frames(scores: list[dict], count: int, min_change: float = MIN_CHANGE) -> list[dict]:
    """La plus nette de chaque tranche de temps, sans les images où la caméra n'a pas bougé depuis la précédente."""
    import numpy as np

    if not scores:
        return []
    windows = np.array_split(np.arange(len(scores)), min(count, len(scores)))
    best = [max((scores[i] for i in window), key=lambda s: s["sharpness"]) for window in windows if len(window)]
    kept: list[dict] = []
    for frame in best:
        if kept and float(np.mean(frame["hash"] != kept[-1]["hash"])) < min_change:
            continue
        kept.append(frame)
    return kept


def extract_frames(path: Path, info: dict, chosen: list[dict], out_dir: Path, *, sample_fps: float = 6.0,
                   quality: int = 95, undistort=None, crop_bottom: float = 0.0) -> list[dict]:
    """Relit en pleine taille les images choisies et les écrit en JPEG dans `out_dir`. Rend nom, instant, netteté.

    `undistort` : redresseur d'objectif (lens.Undistorter) ou None ; `crop_bottom` : part du bas de l'image retirée
    (caméra sur la poitrine : guidon, mains, genoux, qui bougent avec la caméra et tromperaient l'alignement).
    """
    import numpy as np
    from PIL import Image

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h = info["width"], info["height"]
    select = "+".join(f"eq(n\\,{f['index']})" for f in chosen)
    chain = (HDR_TO_SDR if info["hdr"] else "") + f"fps={sample_fps:g},select='{select}'"
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vf", chain, "-fps_mode", "passthrough",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    stem = Path(path).stem
    written = []
    for frame, data in zip(chosen, _read_frames(cmd, w * h * 3)):
        name = f"{stem}_{frame['time_s']:08.3f}s.jpg"
        rgb = np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)
        if undistort is not None:
            rgb = undistort(rgb)
        if crop_bottom > 0:
            rgb = rgb[: int(round(h * (1 - crop_bottom)))]
        Image.fromarray(np.ascontiguousarray(rgb)).save(out_dir / name, "JPEG", quality=quality, subsampling=0)
        written.append({"name": name, "time_s": frame["time_s"], "sharpness": round(frame["sharpness"], 1)})
    if len(written) != len(chosen):
        raise RuntimeError(f"{len(written)} image(s) extraite(s) sur {len(chosen)} attendue(s)")
    return written


def frames_from_video(path: Path, out_dir: Path, *, count: int = 80, sample_fps: float = 6.0, log=print,
                      undistort: bool = True, crop_bottom: float = 0.0) -> dict:
    """Examine la vidéo, choisit jusqu'à `count` images nettes et les écrit dans `out_dir`. Rend le rapport.

    Une vidéo GoPro (polynôme d'objectif dans ses métadonnées) est redressée, sauf `undistort=False`.
    """
    from processing.image_analysis import lens as lens_mod

    path = Path(path)
    info = probe(path)
    log(f"vidéo {path.name} : {info['duration_s']:.1f} s, {info['width']}×{info['height']}, {info['fps']:g} i/s, "
        f"{info['codec']}" + (" (HDR, ramenée en SDR)" if info["hdr"] else ""))
    scores = score_frames(path, info, sample_fps=sample_fps)
    chosen = choose_frames(scores, count)
    if not chosen:
        raise ValueError(f"aucune image lisible dans {path.name}")
    lens = lens_mod.gopro_lens(path) if undistort and not info["rotation"] else None
    und = lens_mod.Undistorter(lens, info["width"], info["height"]) if lens else None
    if und:
        log(f"  objectif GoPro redressé (polynôme des métadonnées) : champ horizontal {und.hfov_deg:.0f}°")
    if crop_bottom:
        log(f"  bas de l'image retiré : {crop_bottom:.0%} (caméra portée : guidon, mains)")
    frames = extract_frames(path, info, chosen, out_dir, sample_fps=sample_fps, undistort=und, crop_bottom=crop_bottom)
    static = min(count, len(scores)) - len(chosen)
    log(f"  {len(scores)} images examinées, {len(frames)} retenues"
        + (f" ({static} tranche(s) écartée(s) : caméra immobile)" if static else ""))
    return {"video": path.name, **info, "sample_fps": sample_fps, "examined": len(scores), "requested": count,
            "static_windows_dropped": static, "frames": frames,
            "undistorted": ({**und.describe(), "camera": lens.get("camera")} if und else None),
            "crop_bottom": crop_bottom or None}


def grab_frame(path: Path, time_s: float, out_dir: Path, *, undistort: bool = True, quality: int = 95) -> dict:
    """Une image de la vidéo à l'instant `time_s`, en pleine définition, redressée si c'est une GoPro.

    Écrit `<vidéo>_<instant>s.jpg` et sa fiche `.json` (vidéo d'origine, instant, redressement) dans `out_dir`.
    Ni position ni date ne sont copiées dans l'image.
    """
    import json

    import numpy as np
    from PIL import Image

    from processing.image_analysis import lens as lens_mod

    path, out_dir = Path(path), Path(out_dir)
    info = probe(path)
    if not 0 <= time_s <= info["duration_s"]:
        raise ValueError(f"instant hors de la vidéo : {time_s} s (durée {info['duration_s']:.1f} s)")
    w, h = info["width"], info["height"]
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{time_s:.3f}", "-i", str(path), "-frames:v", "1"]
    if info["hdr"]:
        cmd += ["-vf", HDR_TO_SDR.rstrip(",")]
    cmd += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    data = next(_read_frames(cmd, w * h * 3), None)
    if data is None:
        raise RuntimeError(f"aucune image à {time_s} s dans {path.name}")
    rgb = np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)
    lens = lens_mod.gopro_lens(path) if undistort and not info["rotation"] else None
    corrected = None
    if lens:
        und = lens_mod.Undistorter(lens, w, h)
        rgb, corrected = und(rgb), {**und.describe(), "lens": lens}
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"{path.stem}_{time_s:08.2f}s.jpg"
    Image.fromarray(rgb).save(out_dir / name, "JPEG", quality=quality, subsampling=0)
    sheet = {"v": 1, "video": str(path), "time_s": round(time_s, 3), "size": [w, h], "codec": info["codec"],
             "undistorted": corrected, "note": None if corrected or not undistort else
             "pas de polynôme d'objectif dans la vidéo (pas une GoPro, ou image tournée) : image telle quelle"}
    (out_dir / (name[:-4] + ".json")).write_text(json.dumps(sheet, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"path": str(out_dir / name), **sheet}
