"""Recaler la position d'un objet sur OpenStreetMap : centre d'un rond-point, monument, statue, œuvre, fontaine.

La position tirée du GPS d'un téléphone est juste à 5 à 15 m près (processing/geolocation.py). Un monument de
rond-point, une statue ou une fontaine sont souvent dans OpenStreetMap, à quelques décimètres près : on cherche
autour de la position GPS, dans le rayon de son incertitude (plus une marge), les éléments qui peuvent être
l'objet, et on en propose la position. Le choix reste à l'utilisateur ; le plus proche est retenu d'office
seulement s'il est dans le rayon d'incertitude.

Requête : service Overpass public (config/settings.yaml, `osm.overpass_url`), sous un nom d'application neutre,
une requête par recalage demandé, réponse gardée dans cache/osm/ sur le disque de données. Seule la position
approchée de l'objet part dans la requête. Données © OpenStreetMap contributors, licence ODbL : la mention suit
la position dans la fiche.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_URL = "https://overpass-api.de/api/interpreter"
# Serveurs de secours, essayés dans l'ordre si le premier est surchargé (502, 504, délai dépassé).
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
USER_AGENT = "chantrea-3d-factory/1.0 (atelier local de modèles 3D)"
ATTRIBUTION = "© OpenStreetMap contributors (ODbL)"
R_EARTH = 6378137.0

# Ce qu'un objet modélisé peut être, du plus sûr au moins sûr, avec son nom lisible.
KINDS = [
    ("junction", "roundabout", "rond-point (centre)"),
    ("junction", "circular", "giratoire (centre)"),
    ("highway", "mini_roundabout", "mini rond-point"),
    ("historic", "monument", "monument"),
    ("historic", "memorial", "mémorial"),
    ("memorial", "statue", "statue"),
    ("historic", "statue", "statue"),
    ("tourism", "artwork", "œuvre d'art"),
    ("amenity", "fountain", "fontaine"),
    ("man_made", "obelisk", "obélisque"),
    ("man_made", "monument", "monument"),
    ("amenity", "place_of_worship", "lieu de culte"),
]


def query_text(lat: float, lon: float, radius_m: float) -> str:
    r = int(math.ceil(radius_m))
    lines = [f'  nwr(around:{r},{lat:.6f},{lon:.6f})["{k}"="{v}"];' for k, v, _ in KINDS]
    return "[out:json][timeout:25];\n(\n" + "\n".join(lines) + "\n);\nout tags geom;\n"


def fetch(query: str, cache_dir: Path | None, url: str = DEFAULT_URL, timeout: float = 40) -> dict:
    """Réponse d'Overpass ; reprise du cache si la même requête a déjà été faite."""
    key = hashlib.sha256((url + "\n" + query).encode()).hexdigest()[:24]
    cached = Path(cache_dir) / f"{key}.json" if cache_dir else None
    if cached and cached.is_file():
        return json.loads(cached.read_text(encoding="utf-8"))
    data, errors = None, []
    for one in [url, *[m for m in MIRRORS if m != url]]:
        req = urllib.request.Request(one, data=urllib.parse.urlencode({"data": query}).encode(),
                                     headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8"))
            break
        except (OSError, ValueError) as exc:          # serveur surchargé (502, 504, délai) : le suivant
            errors.append(f"{one} : {exc}")
    if data is None:
        raise OSError("; ".join(errors))
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(data), encoding="utf-8")
    return data


def display_name(tags: dict) -> str | None:
    """Nom à montrer : français, sinon anglais, sinon le nom local (souvent en khmer)."""
    return tags.get("name:fr") or tags.get("name:en") or tags.get("name") or tags.get("name:km")


# Niveaux administratifs d'OpenStreetMap au Cambodge : 2 pays, 4 province, 6 district ou ville (krong),
# 8 commune ou quartier (sangkat). Ailleurs les niveaux diffèrent un peu : la ville est le premier niveau
# trouvé parmi 6, 7, 8.
CITY_LEVELS = ("6", "7", "8")


def place(lat: float, lon: float, *, cache_dir: Path | None, url: str = DEFAULT_URL) -> dict | None:
    """Pays, province, ville et commune où se trouve (lat, lon), d'après les limites administratives d'OSM.

    Requête lente (≈ 40 s sur le service public) : la réponse est gardée par carré d'environ 100 m.
    """
    q = (f"[out:json][timeout:60];is_in({lat:.3f},{lon:.3f})->.a;"
         "area.a[boundary=administrative][admin_level];out tags;")
    data = fetch(q, cache_dir, url, timeout=90)
    by_level = {}
    for el in data.get("elements", []):
        t = el.get("tags") or {}
        if t.get("admin_level"):
            by_level.setdefault(t["admin_level"], t)
    return place_from_levels(by_level)


def place_from_levels(by_level: dict) -> dict | None:
    """La fiche de lieu, d'après les étiquettes de la limite qui contient la position à chaque niveau."""
    if not by_level:
        return None
    pick = lambda lv: display_name(by_level[lv]) if lv in by_level else None
    city_level = next((lv for lv in CITY_LEVELS if lv in by_level), None)
    return {"country": pick("2"), "province": pick("4"), "city": pick(city_level) if city_level else pick("4"),
            "commune": pick("8") if city_level != "8" else None,
            "names": {lv: {k: v for k, v in t.items() if k.startswith("name")} for lv, t in sorted(by_level.items())},
            "source": "OpenStreetMap, limites administratives", "attribution": ATTRIBUTION}


TYPE_ORDER = {"node": 0, "way": 1, "relation": 2}


def _dist(lat0: float, lon0: float, lat: float, lon: float) -> float:
    """Distance plane (projection équirectangulaire locale, rayon 6 378 137 m, cos de la latitude de départ)."""
    return math.hypot(math.radians(lon - lon0) * R_EARTH * math.cos(math.radians(lat0)),
                      math.radians(lat - lat0) * R_EARTH)


def _centre(el: dict) -> tuple[float, float] | None:
    if el.get("type") == "node":
        return el.get("lat"), el.get("lon")
    geom = el.get("geometry")
    if geom:
        pts = [(g["lat"], g["lon"]) for g in geom if g]
        if len(pts) > 2 and pts[0] == pts[-1]:
            pts = pts[:-1]                       # anneau fermé : le premier point n'est compté qu'une fois
        if pts:
            return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    b = el.get("bounds")
    if b:
        return (b["minlat"] + b["maxlat"]) / 2, (b["minlon"] + b["maxlon"]) / 2
    return None


def candidates(data: dict, lat: float, lon: float) -> list[dict]:
    """Éléments qui peuvent être l'objet, du plus proche au plus loin, avec leur position."""
    out = []
    seen = set()
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        rank = next((i for i, (k, v, _) in enumerate(KINDS) if tags.get(k) == v), None)
        label = KINDS[rank][2] if rank is not None else None
        c = _centre(el)
        ref = f"{el.get('type')}/{el.get('id')}"
        if label is None or c is None or c[0] is None or ref in seen:
            continue
        seen.add(ref)
        names = {k: tags[k] for k in ("name:fr", "name:en", "name", "name:km") if tags.get(k)}
        out.append({"element": ref, "what": label, "name": display_name(tags), "names": names,
                    "wikidata": tags.get("wikidata"),
                    "lat": round(c[0], 7), "lon": round(c[1], 7), "distance_m": round(_dist(lat, lon, *c), 1),
                    "_order": (rank, TYPE_ORDER.get(el.get("type"), 3), int(el.get("id") or 0))})
    # Ordre : la distance (arrondie à 0,1 m) d'abord ; à distance égale, le rang de l'étiquette dans KINDS,
    # puis node < way < relation, puis le plus petit identifiant. Le même ordre dans l'éditeur de circuits.
    out.sort(key=lambda c: (c["distance_m"], c["_order"]))
    for c in out:
        del c["_order"]
    return out


def _within(el: dict, lat: float, lon: float, radius_m: float) -> bool:
    """Comme `around` d'Overpass : un point dans le rayon, ou une ligne dont un point ou un segment y passe."""
    if el.get("type") == "node":
        return el.get("lat") is not None and _dist(lat, lon, el["lat"], el["lon"]) <= radius_m
    k = math.radians(1) * R_EARTH
    pts = [((g["lon"] - lon) * k * math.cos(math.radians(lat)), (g["lat"] - lat) * k) for g in el.get("geometry") or [] if g]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] or pts):
        dx, dy = x1 - x0, y1 - y0
        t = 0.0 if not (dx or dy) else max(0.0, min(1.0, -(x0 * dx + y0 * dy) / (dx * dx + dy * dy)))
        if math.hypot(x0 + t * dx, y0 + t * dy) <= radius_m:
            return True
    return False


def search(lat: float, lon: float, uncertainty_m: float, *, cache_dir: Path | None, url: str = DEFAULT_URL,
           margin_m: float = 25.0, local: dict | None = None) -> dict:
    """Cherche autour de (lat, lon) ; rend la requête faite, les candidats et celui retenu d'office (ou None).

    `local` : les éléments d'un extrait lu sur place (processing/osm_extract.py). Aucune requête n'est alors
    faite ; les mêmes règles s'appliquent, sur des données à la date de l'extrait.
    """
    radius = uncertainty_m + margin_m
    if local is not None:
        ex = local.get("extract") or {}
        data = {"elements": [e for e in local.get("elements", []) if _within(e, lat, lon, radius)]}
        service = f"extrait local {ex.get('file') or ''} (données du {ex.get('data_date') or 'date inconnue'})"
    else:
        data, service = fetch(query_text(lat, lon, radius), cache_dir, url), url
    found = candidates(data, lat, lon)
    near = [c for c in found if c["distance_m"] <= uncertainty_m]
    return {"queried": time.strftime("%Y-%m-%d %H:%M:%S"), "radius_m": round(radius, 1), "service": service,
            "local": local is not None, "candidates": found[:12], "auto": near[0]["element"] if near else None,
            "attribution": ATTRIBUTION}
