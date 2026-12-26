"""Où se trouve l'objet sur la Terre, d'après la position GPS de ses photos d'origine.

Une seule position est tirée du lot, celle de l'objet. Aucune position de photo n'est recopiée nulle part ;
les copies de travail restent sans GPS (prepare.py). La position va dans la fiche du modèle (disque de données,
bibliothèque locale), pour placer l'objet dans l'éditeur de circuits (landmarks.js : monuments modélisés).

Ce que vaut le GPS d'un téléphone, mesuré le 2026-12-05 (Galaxy A56, scooter et rond-point) :
- le téléphone ne prend pas une position par photo : 69 photos du scooter n'en portent que 6 distinctes, les 22
  du rond-point 3 ; il garde une ancienne position puis saute de 13 à 29 m ;
- recalées sur la reconstruction, ces positions ne donnent ni l'échelle (0,38 au lieu de 1 sur le scooter) ni
  l'orientation : elles sont trop grossières à côté d'un tour de 2 à 4 m de rayon ;
- leur centre tombe bien sur l'objet (0,3 et 0,9 m du centre du tour), avec l'erreur du GPS lui-même.

D'où : position = moyenne des positions **distinctes** (une position gardée par le téléphone et répétée sur dix
photos ne compte qu'une fois) ; incertitude = la plus grande distance d'une position distincte à cette moyenne,
5 m au moins (précision ordinaire d'un téléphone en ville). Ni cap, ni échelle.
"""
from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

R_EARTH = 6378137.0
MIN_UNCERTAINTY_M = 5.0
FEW_FIXES_UNCERTAINTY_M = 15.0     # moins de trois positions distinctes : on ne sait pas où est l'objet autour


def read_positions(photos: list[Path]) -> list[dict]:
    """Positions GPS (lat, lon, ele) lues par exiftool dans les photos ; celles qui n'en ont pas sont omises."""
    exiftool = shutil.which("exiftool")
    if not exiftool or not photos:
        return []
    out = subprocess.run([exiftool, "-q", "-n", "-T", "-FileName", "-GPSLatitude", "-GPSLongitude", "-GPSAltitude",
                          *map(str, photos)], capture_output=True, text=True, timeout=300).stdout
    found = []
    for line in out.splitlines():
        cols = line.split("\t")
        if len(cols) < 4 or cols[1] in ("-", "") or cols[2] in ("-", ""):
            continue
        try:
            lat, lon = float(cols[1]), float(cols[2])
        except ValueError:
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
            continue
        ele = float(cols[3]) if cols[3] not in ("-", "") else None
        found.append({"name": cols[0], "lat": lat, "lon": lon, "ele": ele})
    return found


def _metres(lat0: float, lon0: float, lat: float, lon: float) -> tuple[float, float]:
    return (math.radians(lon - lon0) * R_EARTH * math.cos(math.radians(lat0)), math.radians(lat - lat0) * R_EARTH)


def estimate(positions: list[dict], photos_total: int) -> dict | None:
    """Position de l'objet et son incertitude ; None sans aucune position."""
    if not positions:
        return None
    distinct = sorted({(round(p["lat"], 6), round(p["lon"], 6)) for p in positions})
    lat = sum(d[0] for d in distinct) / len(distinct)
    lon = sum(d[1] for d in distinct) / len(distinct)
    spread = max(math.hypot(*_metres(lat, lon, d[0], d[1])) for d in distinct)
    eles = sorted(p["ele"] for p in positions if p["ele"] is not None)
    return {
        "lat": round(lat, 6), "lon": round(lon, 6),
        "uncertainty_m": round(max(MIN_UNCERTAINTY_M, spread), 1),
        "spread_m": round(spread, 1),
        "ele_m": eles[len(eles) // 2] if eles else None,
        "photos_with_gps": len(positions), "photos": photos_total, "distinct_fixes": len(distinct),
        "source": "GPS des photos d'origine (moyenne des positions distinctes)",
        "heading": None,
        "note": "ni cap ni échelle : le GPS d'un téléphone est trop grossier pour les donner",
    }


def from_photos(photos: list) -> dict | None:
    """Position tirée du GPS d'un lot de photos (fichiers existants seulement), avec le nom de la première ; None
    si aucune ne porte de position. Sert aux modèles qui n'ont pas de lot importé : un modèle généré se place
    d'après les photos dont il est tiré, un modèle importé d'après des photos du lieu."""
    photos = [Path(p) for p in photos if Path(p).is_file()]
    gps = estimate(read_positions(photos), len(photos))
    if gps:
        gps["first_photo"] = photos[0].name
        if gps["distinct_fixes"] < 3:
            # Une ou deux positions : ce n'est pas un tour de l'objet, dont le centre tomberait sur lui. La position
            # est celle du photographe, à la distance de prise de vue (5 à 15 m pour un monument cadré en entier).
            gps["uncertainty_m"] = max(gps["uncertainty_m"], FEW_FIXES_UNCERTAINTY_M)
            gps["source"] = "GPS des photos sources (position du photographe, à quelques mètres de l'objet)"
            gps["note"] = "une ou deux positions seulement : l'objet est à quelques mètres ; ni cap ni échelle"
    return gps


def photo_files(sources: list) -> list[Path]:
    """Photos nommées par `sources` : des fichiers, ou des dossiers dont on prend les images (sans descendre)."""
    kinds = {".jpg", ".jpeg", ".heic", ".heif", ".png", ".tif", ".tiff", ".webp"}
    out: list[Path] = []
    for src in map(Path, sources):
        if src.is_dir():
            out += sorted(f for f in src.iterdir() if f.is_file() and f.suffix.lower() in kinds)
        elif src.is_file():
            out.append(src)
    return out


CARRIED = ("place", "names", "name_from", "name_source", "name_previous", "wikidata")   # suivent la position


def carry(previous: dict | None, gps: dict | None) -> dict:
    """Ce qu'une fiche refaite reprend de l'ancienne : le choix de position fait avant (OpenStreetMap, saisie,
    cap), la ville et le nom tiré d'OpenStreetMap. Seule la mesure GPS est refaite. Rend les entrées à poser
    dans la nouvelle fiche (`location` absente s'il n'y a aucune position)."""
    previous = previous or {}
    old = previous.get("location") or {}
    location = {k: old[k] for k in ("osm", "manual", "pick", "heading") if k in old}
    location["gps"] = gps if gps else old.get("gps")
    resolve(location)
    out = {k: previous[k] for k in CARRIED if k in previous}
    if location.get("lat") is not None:
        out["location"] = location
    return out


def resolve(location: dict) -> dict:
    """Recalcule la position retenue d'après les sources gardées dans `location` et le choix de l'utilisateur.

    `location` : {"gps": estimate(…) ou None, "osm": osm_snap.search(…) + "chosen" ou None,
                  "manual": {"lat", "lon"} ou None, "pick": "gps" | "osm" | "manual" | None, "heading": …}.
    Sans choix : la position saisie à la main, sinon l'élément OpenStreetMap retenu, sinon le GPS.
    Ajoute lat, lon, uncertainty_m, source_kind, source. Rend `location`.
    """
    gps, osm, manual = location.get("gps"), location.get("osm"), location.get("manual")
    chosen = None
    if osm and osm.get("chosen"):
        chosen = next((c for c in osm.get("candidates", []) if c["element"] == osm["chosen"]), None)
    pick = location.get("pick") or ("manual" if manual else "osm" if chosen else "gps" if gps else None)
    if pick == "manual" and manual:
        location.update(lat=round(manual["lat"], 7), lon=round(manual["lon"], 7), uncertainty_m=manual.get("uncertainty_m", 1.0),
                        source_kind="manual", source="saisie à la main")
    elif pick == "osm" and chosen:
        far = f", à {chosen['distance_m']:g} m de la position GPS" if gps else ""
        location.update(lat=chosen["lat"], lon=chosen["lon"], uncertainty_m=2.0, source_kind="osm",
                        source=f"OpenStreetMap {chosen['element']}, {chosen['what']}"
                               + (f" « {chosen['name']} »" if chosen.get("name") else "") + far,
                        attribution=osm.get("attribution"))
    elif gps:
        location.update(lat=gps["lat"], lon=gps["lon"], uncertainty_m=gps["uncertainty_m"], source_kind="gps",
                        source=gps["source"])
        location.pop("attribution", None)
    else:
        for k in ("lat", "lon", "uncertainty_m", "source_kind", "source", "attribution"):
            location.pop(k, None)
    location["pick"] = pick
    location.setdefault("heading", None)
    return location


def landmark(location: dict, *, kind: str, photo: str | None, added: str, size: float = 1) -> dict | None:
    """Monument modélisé pour l'éditeur de circuits (landmarks.js), ou None sans position."""
    if location.get("lat") is None:
        return None
    osm = location.get("osm") or {}
    out = {"id": kind.replace("_", "-"), "kind": kind, "lat": round(location["lat"], 7),
           "lon": round(location["lon"], 7), "heading": location.get("heading"), "size": size}
    if photo:
        out["photo"] = photo
    if location.get("source_kind") == "osm" and osm.get("chosen"):
        out["osm"] = osm["chosen"]
    out["added"] = added
    return out


def landmark_line(location: dict, *, landmark_id: str, kind: str, photo: str | None, added: str,
                  heading: float | None = None, size: float = 1) -> str:
    """Ligne de landmarks.js (éditeur de circuits, « Monuments ») pour ce monument modélisé."""
    h = "null" if heading is None else f"{heading:g}"
    photo_part = f", photo: '{photo}'" if photo else ""
    return (f"{{ id: '{landmark_id}', kind: '{kind}', lat: {location['lat']}, lon: {location['lon']}, "
            f"heading: {h}, size: {size:g}{photo_part}, added: '{added}' }}")
