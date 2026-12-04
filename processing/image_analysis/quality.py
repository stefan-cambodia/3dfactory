"""Analyse des photos d'un objet avant reconstruction : lisibilité, EXIF, flou, exposition, quasi-doublons,
cohérence du lot. Produit un rapport ; ne modifie aucune photo.

Mesures, faites sur une copie en niveaux de gris dont le grand côté est ramené à 1600 px (l'échelle à laquelle
la reconstruction dense travaille) :

- flou, en pixels : sur les contours marqués, rapport entre le gradient à petite échelle (σ = 1) et à grande
  échelle (σ = 3). Pour un contour net ce rapport est élevé ; il baisse quand le contour s'étale, et on en tire
  l'écart-type du flou. Les contours sont classés par direction : un bougé n'étale que les contours qui lui sont
  perpendiculaires, on retient donc la direction la plus floue. Dans chaque direction on regarde le quart de
  contours le plus net : un arrière-plan flou ne condamne pas une photo dont l'objet est net.
  Étalonnage du 2026-12-04 sur les vues de synthèse (1600×1200) : nettes 0,9 px ; flou gaussien ajouté de 1, 2 et
  3 px → 1,3, 2,2 et 3,2 px ; bougé de 9 px → 3,0 à 3,4 px. Avec un bruit fort (σ = 3 niveaux), l'estimation
  plafonne vers 2,5 à 3 px. Premières vraies photos (téléphone, 12 Mpx, le 2026-12-04) : 0 à 0,5 px, parce
  qu'une photo réduite de 4000 à 1600 px a des contours plus raides que le modèle de l'estimateur ; il n'y avait
  pas de photo floue dans ce lot, les seuils restent donc à éprouver sur un vrai bougé.
- quasi-doublons : empreinte de différences 16×16 ; deux vues de synthèse voisines (15°) diffèrent d'au moins
  24 % des bits, une copie réencodée, réduite ou décalée de quelques pixels de 11 % au plus.

La position GPS n'est jamais copiée dans le rapport : seule sa présence est signalée.
"""
from __future__ import annotations

import time
from collections import Counter
from pathlib import Path

from processing.image_analysis.prepare import EXIF_IFD, TAG_FOCAL, TAG_FOCAL_35, TAG_MAKE, TAG_MODEL, open_image

ANALYSIS_SIDE = 1600
FINE_SIGMA, COARSE_SIGMA, DIRECTION_BINS = 1.0, 3.0, 6
BLUR_WARN_PX = 1.6          # un peu floue : gardée, signalée
BLUR_REJECT_PX = 2.4        # floue : écartée, si elle l'est aussi nettement plus que le lot
BLUR_REJECT_RELATIVE = 1.5  # … c'est-à-dire au moins 1,5 fois le flou médian du lot
NEAR_DUPLICATE_DISTANCE = 0.12
BURNT_WARN, DARK_WARN = 0.20, 0.50
TAG_EXPOSURE, TAG_FNUMBER, TAG_ISO, TAG_DATE, GPS_IFD = 0x829A, 0x829D, 0x8827, 0x9003, 0x8825


def blur_px(grey) -> dict:
    """Flou estimé d'une image en niveaux de gris (float32) : pire direction et ensemble, en pixels."""
    import cv2
    import numpy as np

    fine = cv2.GaussianBlur(grey, (0, 0), FINE_SIGMA)
    coarse = cv2.GaussianBlur(grey, (0, 0), COARSE_SIGMA)
    gxc, gyc = cv2.Sobel(coarse, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(coarse, cv2.CV_32F, 0, 1, ksize=3)
    gxf, gyf = cv2.Sobel(fine, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(fine, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.hypot(gxc, gyc)
    high = float(np.percentile(mag, 97))
    if high <= 1e-3:
        return {"worst": None, "overall": None, "edges": 0}
    # Le Sobel 3×3 a un gain de 4 par rapport au gradient : Canny reçoit des seuils à la même échelle.
    edges = cv2.Canny(np.clip(coarse, 0, 255).astype(np.uint8), high * 0.5 / 4, high / 4, L2gradient=True) > 0
    edges &= mag > high * 0.5
    count = int(edges.sum())
    if count < 500:
        return {"worst": None, "overall": None, "edges": count}
    ratio = (gxf[edges] * gxc[edges] + gyf[edges] * gyc[edges]) / (mag[edges] ** 2)
    theta = np.arctan2(gyc[edges], gxc[edges]) % np.pi
    bins = np.minimum((theta / np.pi * DIRECTION_BINS).astype(int), DIRECTION_BINS - 1)

    def sigma(r: float) -> float:
        r = max(float(r), 1.0001)
        return float(np.sqrt(max((COARSE_SIGMA**2 - r * r * FINE_SIGMA**2) / (r * r - 1), 0.0)))

    per_direction = [sigma(np.percentile(ratio[bins == k], 75)) for k in range(DIRECTION_BINS)
                     if (bins == k).sum() >= max(100, 0.04 * count)]
    return {"worst": round(max(per_direction), 2) if per_direction else None,
            "overall": round(sigma(np.percentile(ratio, 75)), 2), "edges": count}


def difference_hash(grey, n: int = 16):
    import cv2

    small = cv2.resize(grey, (n + 1, n), interpolation=cv2.INTER_AREA)
    return (small[:, 1:] > small[:, :-1]).ravel()


def _exif_summary(im) -> dict:
    exif = im.getexif()
    sub = exif.get_ifd(EXIF_IFD)

    def number(value, digits=4):
        try:
            return round(float(value), digits) if value is not None and float(value) > 0 else None
        except (TypeError, ValueError, ZeroDivisionError):
            return None

    def text(value):
        return value.strip("\x00 ") or None if isinstance(value, str) else None

    iso = sub.get(TAG_ISO)
    if isinstance(iso, (tuple, list)):
        iso = iso[0] if iso else None
    return {"make": text(exif.get(TAG_MAKE)), "model": text(exif.get(TAG_MODEL)),
            "focal_mm": number(sub.get(TAG_FOCAL), 2), "focal_35mm": number(sub.get(TAG_FOCAL_35), 1),
            "exposure_s": number(sub.get(TAG_EXPOSURE), 6), "f_number": number(sub.get(TAG_FNUMBER), 1),
            "iso": int(iso) if isinstance(iso, (int, float)) else None, "taken": text(sub.get(TAG_DATE)),
            "has_gps": bool(exif.get_ifd(GPS_IFD))}


def analyze_photo(path: Path) -> tuple[dict, object]:
    """Mesures d'une photo. Renvoie (fiche, empreinte) ; l'empreinte est None si la photo est illisible."""
    import numpy as np
    from PIL import Image, ImageOps

    entry: dict = {"name": Path(path).name, "readable": False, "issues": []}
    try:
        with open_image(path) as im:
            entry["format"] = im.format
            entry.update(_exif_summary(im))
            im = ImageOps.exif_transpose(im)
            entry["width"], entry["height"] = im.size
            if im.mode in ("I;16", "I;16L", "I;16B", "I"):
                im = im.point(lambda v: v / 256)
            grey_im = im.convert("L")
            if max(grey_im.size) > ANALYSIS_SIDE:
                f = ANALYSIS_SIDE / max(grey_im.size)
                grey_im = grey_im.resize((round(grey_im.size[0] * f), round(grey_im.size[1] * f)),
                                         Image.Resampling.LANCZOS)
            grey = np.asarray(grey_im, dtype=np.float32)
    except Exception as exc:  # fichier tronqué, format inconnu : la photo est écartée, l'analyse continue
        entry["issues"].append(f"illisible ({type(exc).__name__})")
        return entry, None
    entry["readable"] = True
    entry["megapixels"] = round(entry["width"] * entry["height"] / 1e6, 2)
    entry["orientation"] = "portrait" if entry["height"] > entry["width"] else "paysage"
    blur = blur_px(grey)
    entry["blur_px"], entry["blur_overall_px"], entry["edge_pixels"] = blur["worst"], blur["overall"], blur["edges"]
    entry["mean_luma"] = round(float(grey.mean()), 1)
    entry["dark_fraction"] = round(float((grey <= 8).mean()), 4)
    entry["burnt_fraction"] = round(float((grey >= 247).mean()), 4)
    return entry, difference_hash(grey)


def analyze_set(paths: list[Path], *, min_count: int = 5, recommended_count: int = 20, max_side_px: int = 3200,
                log=print) -> dict:
    """Analyse un lot de photos et rend le rapport : fiche par photo, quasi-doublons, messages, verdict."""
    import numpy as np

    t = time.perf_counter()
    photos, hashes = [], {}
    for path in sorted(paths, key=lambda p: Path(p).name.lower()):
        entry, h = analyze_photo(Path(path))
        photos.append(entry)
        if h is not None:
            hashes[entry["name"]] = h
        log(f"analysée : {entry['name']}" + ("" if entry["readable"] else " (illisible)"))

    readable = [p for p in photos if p["readable"]]
    blurs = [p["blur_px"] for p in readable if p["blur_px"] is not None]
    median_blur = float(np.median(blurs)) if blurs else None
    for p in photos:
        p["use"], p["verdict"] = True, "ok"
        if not p["readable"]:
            p["use"], p["verdict"] = False, "écartée"
            continue
        if p["blur_px"] is None:
            p["issues"].append("presque aucun contour : image unie ou très floue")
            p["verdict"] = "à surveiller"
        elif p["blur_px"] >= BLUR_REJECT_PX and p["blur_px"] >= BLUR_REJECT_RELATIVE * median_blur:
            p["issues"].append(f"floue : {p['blur_px']} px (médiane du lot {median_blur:.1f} px)")
            p["use"], p["verdict"] = False, "écartée"
        elif p["blur_px"] >= BLUR_WARN_PX:
            p["issues"].append(f"un peu floue : {p['blur_px']} px")
            p["verdict"] = "à surveiller"
        if p["burnt_fraction"] > BURNT_WARN:
            p["issues"].append(f"{p['burnt_fraction']:.0%} de l'image brûlée (blanc sans détail)")
            p["verdict"] = "à surveiller" if p["use"] else p["verdict"]
        if p["dark_fraction"] > DARK_WARN:
            p["issues"].append(f"{p['dark_fraction']:.0%} de l'image bouchée (noir sans détail)")
            p["verdict"] = "à surveiller" if p["use"] else p["verdict"]

    names = [p["name"] for p in readable]
    near = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            d = float(np.mean(hashes[a] != hashes[b]))
            if d <= NEAR_DUPLICATE_DISTANCE:
                near.append({"a": a, "b": b, "distance": round(d, 3)})

    usable = [p for p in photos if p["use"]]
    messages: list[dict] = []

    def say(level: str, text: str):
        messages.append({"level": level, "text": text})

    count = len(usable)
    if count < min_count:
        say("bloquant", f"{count} photo(s) utilisable(s) : il en faut au moins {min_count} pour la photogrammétrie, "
            f"et plutôt {recommended_count}. Avec une ou deux photos, il reste le mode génératif "
            "(tools/generate_from_photos.py), dont la forme est inventée.")
    elif count < 10:
        say("avertissement", f"{count} photos : l'alignement échoue ou reste partiel dans la plupart des cas. "
            f"En un seul tour, cela fait un pas d'environ {360 / count:.0f}° entre deux prises ; "
            "au-delà de 20 à 25°, les photos voisines ne se raccordent plus.")
    elif count < recommended_count:
        say("avertissement", f"{count} photos : possible, mais {recommended_count} ou plus donnent un tour complet "
            f"sans trou (pas d'environ {360 / count:.0f}° en un seul tour).")
    excluded = [p["name"] for p in photos if not p["use"]]
    if excluded:
        say("avertissement", f"{len(excluded)} photo(s) écartée(s) : " + ", ".join(excluded))
    watch = [p["name"] for p in usable if p["verdict"] != "ok"]
    if watch:
        say("avertissement", f"{len(watch)} photo(s) à surveiller (gardées) : " + ", ".join(watch))
    if median_blur is not None and median_blur >= BLUR_WARN_PX:
        say("avertissement", f"le lot entier manque de netteté (flou médian {median_blur:.1f} px à l'échelle de "
            "travail) : mise au point, bougé ou photos trop petites. Le modèle sera mou.")
    if near:
        say("information", f"{len(near)} paire(s) de photos presque identiques : elles n'apportent pas d'angle "
            "nouveau (" + ", ".join(f"{n['a']} ≈ {n['b']}" for n in near[:5]) + ("…" if len(near) > 5 else "") + ").")

    cameras = Counter(" ".join(v for v in (p["make"], p["model"]) if v) or "inconnu" for p in usable)
    sizes = Counter((p["width"], p["height"]) for p in usable)
    focals = Counter(p["focal_35mm"] or p["focal_mm"] for p in usable)
    if len(cameras) > 1:
        say("avertissement", "plusieurs appareils : " + ", ".join(f"{k} ({v})" for k, v in cameras.most_common())
            + ". Chaque appareil aura son propre réglage de focale, moins sûr.")
    if len(sizes) > 1:
        orientations = Counter(p["orientation"] for p in usable)
        detail = ", ".join(f"{w}×{h} ({n})" for (w, h), n in sizes.most_common())
        say("avertissement", "photos de tailles différentes : " + detail
            + (" ; portrait et paysage mélangés" if len(orientations) > 1 else "")
            + ". Mieux vaut garder le même cadrage du début à la fin.")
    if len(focals) > 1:
        say("avertissement", "focale variable (zoom utilisé) : "
            + ", ".join(f"{k} mm ({v})" for k, v in focals.most_common()) + ". Ne pas zoomer pendant la prise de vue.")
    small = [p["name"] for p in usable if max(p["width"], p["height"]) < 1200]
    if small:
        say("avertissement", f"{len(small)} photo(s) de moins de 1200 px de côté : peu de détail à reconstruire.")
    big = sum(1 for p in usable if max(p["width"], p["height"]) > max_side_px)
    if big:
        say("information", f"{big} photo(s) seront réduites à {max_side_px} px de grand côté pour la reconstruction ; "
            "les originaux sont conservés.")
    if any(p.get("has_gps") for p in photos):
        say("information", "certaines photos portent une position GPS : elle reste dans les originaux, elle n'est "
            "copiée ni dans ce rapport ni dans les copies de travail.")

    levels = {m["level"] for m in messages}
    verdict = "bloquant" if "bloquant" in levels else "avertissements" if "avertissement" in levels else "ok"
    return {
        "analyzed": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.perf_counter() - t, 1),
        "count": len(photos), "usable": count, "verdict": verdict,
        # Une seule caméra pour l'alignement si tout le lot a la même taille, le même appareil et la même focale.
        "single_camera": len(sizes) <= 1 and len(cameras) <= 1 and len(focals) <= 1,
        "cameras": dict(cameras), "sizes": [[w, h, n] for (w, h), n in sizes.most_common()],
        "median_blur_px": None if median_blur is None else round(median_blur, 2),
        "messages": messages, "near_duplicates": near,
        "thresholds": {"analysis_side_px": ANALYSIS_SIDE, "blur_warn_px": BLUR_WARN_PX,
                       "blur_reject_px": BLUR_REJECT_PX, "blur_reject_relative": BLUR_REJECT_RELATIVE,
                       "near_duplicate_distance": NEAR_DUPLICATE_DISTANCE, "burnt_warn": BURNT_WARN,
                       "dark_warn": DARK_WARN, "min_count": min_count, "recommended_count": recommended_count},
        "photos": photos,
    }


def format_report(report: dict) -> str:
    """Résumé lisible du rapport d'analyse."""
    lines = [f"{report['usable']} photo(s) utilisable(s) sur {report['count']} — verdict : {report['verdict']}"]
    if report.get("cameras"):
        lines.append("appareil : " + ", ".join(f"{k} ({v})" for k, v in report["cameras"].items()))
    if report.get("sizes"):
        lines.append("tailles : " + ", ".join(f"{w}×{h} ({n})" for w, h, n in report["sizes"]))
    if report.get("median_blur_px") is not None:
        lines.append(f"flou médian : {report['median_blur_px']} px à l'échelle de travail (net : moins de 1 px)")
    for m in report["messages"]:
        lines.append(f"[{m['level']}] {m['text']}")
    for p in report["photos"]:
        if p["issues"]:
            lines.append(f"  {p['name']} — {p['verdict']} : " + " ; ".join(p["issues"]))
    return "\n".join(lines)
