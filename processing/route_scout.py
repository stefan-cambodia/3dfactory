"""Repérer, le long d'un trajet, ce qu'OpenStreetMap connaît et qui pourrait se modéliser.

Entrée : un trajet (suite de positions) et les éléments d'un extrait local d'OpenStreetMap
(processing/osm_extract.py). Sortie : les monuments, statues, œuvres, fontaines, ronds-points et lieux de culte
à moins de `within_m` du trajet, avec leur distance à la route, l'endroit du trajet où l'on passe au plus près
et le côté. Tout se fait sur la machine : le trajet n'est envoyé nulle part.

Ce que la liste vaut :
- elle dit ce qu'OpenStreetMap connaît, pas ce qui existe : au Cambodge beaucoup de monuments n'y sont pas
  (le calmar et le coquillage de Kep, par exemple). Un rond-point sans monument connu mérite un coup d'œil ;
- la distance est celle du centre de l'élément au tracé, pas à l'endroit d'où on le voit ;
- un trajet tiré de photos de téléphone est juste à 5 à 15 m près (processing/geolocation.py).

Le rapport porte des positions : il reste sur le disque de données, jamais dans le dépôt ni dans la galerie.
"""
from __future__ import annotations

import json
import math
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from processing import osm_snap

R_EARTH = osm_snap.R_EARTH
DEFAULT_WITHIN_M = 50.0
NEAR_MODEL_MARGIN_M = 10.0          # un modèle de la bibliothèque à moins de son incertitude + cette marge
SAME_THING_M = 25.0                 # deux éléments de même nom à moins de cette distance : le même objet, dessiné deux fois

# Trois familles, de ce qui se photographie le mieux à ce qui se modélise le moins bien.
GROUPS = [("monument", "Monuments, statues, œuvres, fontaines"),
          ("roundabout", "Ronds-points sans monument connu d'OpenStreetMap"),
          ("worship", "Lieux de culte")]
_GROUP_OF = {"junction": "roundabout", "highway": "roundabout", "amenity=place_of_worship": "worship"}
GENERIC_NAMES = {"trajectory", "trace", "gps_track", "route", "track"}


def _group(key: str, value: str) -> str:
    return _GROUP_OF.get(f"{key}={value}") or _GROUP_OF.get(key) or "monument"


def load_route(path: Path) -> dict:
    """Un trajet : {"name", "file", "points": [(lat, lon), …]}.

    Lit un GeoJSON (la plus longue ligne), un GPX, et les fichiers du projet phlov : `trajectory.json` (trajet
    recalé sur les routes) et `gps_track.json` (points du GPS).
    """
    path = Path(path).expanduser()
    if path.suffix.lower() == ".gpx":
        root = ET.parse(path).getroot()
        points = [(float(p.get("lat")), float(p.get("lon"))) for p in root.iter()
                  if p.tag.rsplit("}", 1)[-1] in ("trkpt", "rtept")]
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data.get("route"), dict) and data["route"].get("points"):
            points = [(p[0], p[1]) for p in data["route"]["points"]]
        elif data.get("fields") and data.get("points"):
            i, j = data["fields"].index("lat"), data["fields"].index("lon")
            points = [(p[i], p[j]) for p in data["points"]]
        else:
            lines = []
            for feature in data.get("features") or [data]:
                geom = feature.get("geometry") or feature
                if geom.get("type") == "LineString":
                    lines.append(geom["coordinates"])
                elif geom.get("type") == "MultiLineString":
                    lines.extend(geom["coordinates"])
            points = [(c[1], c[0]) for c in max(lines, key=len)] if lines else []
    clean = []
    for lat, lon in points:
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError(f"{path.name} : position hors de la Terre ({lat}, {lon})")
        if not clean or clean[-1] != (lat, lon):
            clean.append((float(lat), float(lon)))
    if len(clean) < 2:
        raise ValueError(f"{path.name} : pas de trajet lisible (GeoJSON, GPX, trajectory.json ou gps_track.json)")
    name = path.parent.name if path.stem.lower() in GENERIC_NAMES else path.stem
    return {"name": name, "file": str(path), "points": clean}


def _plane(points: list[tuple[float, float]]):
    """Passage en mètres autour du trajet (projection équirectangulaire locale, comme osm_snap._dist)."""
    lat0 = sum(p[0] for p in points) / len(points)
    lon0 = sum(p[1] for p in points) / len(points)
    kx, ky = math.radians(1) * R_EARTH * math.cos(math.radians(lat0)), math.radians(1) * R_EARTH
    return lambda lat, lon: ((lon - lon0) * kx, (lat - lat0) * ky)


def length_m(points: list[tuple[float, float]]) -> float:
    to_m = _plane(points)
    xy = np.array([to_m(*p) for p in points])
    return float(np.hypot(*(xy[1:] - xy[:-1]).T).sum())


def _diameter(el: dict, centre: tuple[float, float]) -> float | None:
    """Diamètre moyen d'une ligne fermée (anneau d'un rond-point), en mètres."""
    geom = el.get("geometry") or []
    if len(geom) < 4 or geom[0] != geom[-1]:
        return None
    return round(2 * sum(osm_snap._dist(centre[0], centre[1], g["lat"], g["lon"]) for g in geom[:-1]) / (len(geom) - 1), 1)


def along(points: list[tuple[float, float]], elements: list[dict], within_m: float = DEFAULT_WITHIN_M,
          kinds=osm_snap.KINDS) -> list[dict]:
    """Les éléments à moins de `within_m` du trajet, dans l'ordre où on les croise."""
    to_m = _plane(points)
    xy = np.array([to_m(*p) for p in points])
    a, d = xy[:-1], xy[1:] - xy[:-1]
    seg = np.hypot(d[:, 0], d[:, 1])
    start = np.concatenate(([0.0], np.cumsum(seg)))
    lo, hi = xy.min(axis=0) - within_m, xy.max(axis=0) + within_m
    found = []
    for el in elements:
        tags = el.get("tags") or {}
        rank = next((i for i, (k, v, _) in enumerate(kinds) if tags.get(k) == v), None)
        centre = osm_snap._centre(el)
        if rank is None or centre is None or centre[0] is None:
            continue
        p = np.array(to_m(*centre))
        if (p < lo).any() or (p > hi).any():
            continue
        t = np.clip(((p - a) * d).sum(axis=1) / (seg * seg), 0.0, 1.0)
        off = p - (a + t[:, None] * d)
        dist = np.hypot(off[:, 0], off[:, 1])
        i = int(dist.argmin())
        if dist[i] > within_m:
            continue
        near = dist <= within_m
        key, value, label = kinds[rank]
        group = _group(key, value)
        cross = d[i, 0] * (p[1] - a[i, 1]) - d[i, 1] * (p[0] - a[i, 0])
        found.append({
            "element": f"{el['type']}/{el['id']}", "what": label, "group": group,
            "name": osm_snap.display_name(tags),
            "names": {k: tags[k] for k in ("name:fr", "name:en", "name", "name:km") if tags.get(k)},
            "wikidata": tags.get("wikidata"), "lat": round(centre[0], 7), "lon": round(centre[1], 7),
            "diameter_m": _diameter(el, centre),
            "distance_m": round(float(dist[i]), 1), "at_m": round(float(start[i] + t[i] * seg[i]), 1),
            # Autour d'un rond-point le centre est toujours du même côté : le côté n'apprend rien.
            "side": None if group == "roundabout" else "gauche" if cross > 0 else "droite",
            "passes": int(near[0]) + int(np.count_nonzero(near[1:] & ~near[:-1])),
            "_order": (rank, osm_snap.TYPE_ORDER.get(el["type"], 3), int(el["id"])),
        })
    found.sort(key=lambda f: (f["at_m"], f["_order"]))
    for f in found:
        del f["_order"]
    return found


def models(library: Path) -> list[dict]:
    """Les modèles de la bibliothèque qui ont une position, avec l'élément OpenStreetMap choisi s'il y en a un."""
    library = Path(library)
    try:
        index = json.loads((library / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for entry in index.get("objects", []):
        loc = entry.get("location") or {}
        if loc.get("lat") is None or loc.get("lon") is None:
            continue
        element = None
        try:
            card = json.loads((library / entry.get("path", "") / entry.get("metadata", "metadata.json")).read_text(encoding="utf-8"))
            full = card.get("location") or {}
            if full.get("source_kind") == "osm":
                element = (full.get("osm") or {}).get("chosen")
        except (OSError, ValueError):
            pass
        out.append({"id": entry["id"], "name": entry.get("name") or entry["id"], "lat": loc["lat"], "lon": loc["lon"],
                    "uncertainty_m": float(loc.get("uncertainty_m") or 15.0), "element": element})
    return out


def model_of(item: dict, known: list[dict]) -> dict | None:
    """Le modèle de la bibliothèque qui est cet élément (sûr) ou qui se trouve au même endroit (à vérifier)."""
    for m in known:
        if m["element"] and m["element"] == item["element"]:
            return {"id": m["id"], "name": m["name"], "sure": True}
    radius = (item.get("diameter_m") or 0) / 2
    best = None
    for m in known:
        dist = osm_snap._dist(item["lat"], item["lon"], m["lat"], m["lon"])
        if dist <= max(m["uncertainty_m"] + NEAR_MODEL_MARGIN_M, radius) and (best is None or dist < best[0]):
            best = (dist, m)
    if best:
        return {"id": best[1]["id"], "name": best[1]["name"], "sure": False, "distance_m": round(best[0], 1)}
    return None


def scout(routes: list[dict], data: dict, *, within_m: float = DEFAULT_WITHIN_M, known: list[dict] | None = None) -> dict:
    """Rapport pour plusieurs trajets : chaque élément une seule fois, avec les trajets qui y passent."""
    merged: dict[str, dict] = {}
    listed = []
    for route in routes:
        found = along(route["points"], data.get("elements", []), within_m)
        listed.append({"name": route["name"], "file": route["file"], "length_m": round(length_m(route["points"]), 1),
                       "found": len(found)})
        for f in found:
            seen = {"route": route["name"], **{k: f.pop(k) for k in ("distance_m", "at_m", "side", "passes")}}
            merged.setdefault(f["element"], {**f, "routes": []})["routes"].append(seen)
    items = list(merged.values())
    # Un monument posé au centre d'un rond-point : le rond-point n'est plus à lister à part.
    rings = [i for i in items if i["group"] == "roundabout" and i.get("diameter_m")]
    for item in items:
        if item["group"] != "monument":
            continue
        for ring in rings:
            if osm_snap._dist(item["lat"], item["lon"], ring["lat"], ring["lon"]) <= ring["diameter_m"] / 2 + 3:
                item["roundabout"] = {"element": ring["element"], "diameter_m": ring["diameter_m"]}
                ring.setdefault("holds", []).append(item["element"])
                break
    by_ref = {i["element"]: i for i in items}
    for item in items:
        item["routes"].sort(key=lambda r: (r["distance_m"], r["route"]))
        item["distance_m"] = item["routes"][0]["distance_m"]
        item["model"] = model_of(item, known or [])
    for item in items:
        # Le modèle recalé sur le centre du rond-point est celui du monument qui s'y trouve.
        ring = by_ref.get((item.get("roundabout") or {}).get("element"))
        if ring and (ring.get("model") or {}).get("sure"):
            item["model"] = dict(ring["model"])
    order = {g: i for i, (g, _) in enumerate(GROUPS)}
    items.sort(key=lambda i: (order[i["group"]], i["routes"][0]["route"], i["routes"][0]["at_m"], i["element"]))
    # Le même objet dessiné deux fois dans OpenStreetMap (un point et un contour) : une seule ligne.
    kept: list[dict] = []
    for item in items:
        twin = next((k for k in kept if item.get("name") and k.get("name") == item["name"] and k["group"] == item["group"]
                     and osm_snap._dist(k["lat"], k["lon"], item["lat"], item["lon"]) <= SAME_THING_M), None)
        if twin:
            twin.setdefault("also", []).append(item["element"])
        else:
            kept.append(item)
    items = kept
    return {"made": time.strftime("%Y-%m-%d %H:%M:%S"), "within_m": within_m, "extract": data.get("extract"),
            "attribution": data.get("attribution") or osm_snap.ATTRIBUTION, "routes": listed, "landmarks": items}


def _n(value: float, digits: int = 1) -> str:
    return f"{round(value, digits):g}".replace(".", ",")


def listed(report: dict, group: str) -> list[dict]:
    """Les éléments d'une famille à montrer : un rond-point dont le monument est déjà listé n'est pas répété."""
    return [i for i in report["landmarks"] if i["group"] == group and not i.get("holds")]


def summary(report: dict, *, worship: bool = False) -> list[str]:
    """Le rapport en lignes à lire : une par élément, par famille. Sans aucune position."""
    ex = report.get("extract") or {}
    total = sum(r["length_m"] for r in report["routes"])
    lines = [f"OpenStreetMap : extrait {ex.get('file')}, données du {ex.get('data_date') or 'date inconnue'} "
             "(lu sur place, aucune requête)",
             f"{len(report['routes'])} trajet(s), {_n(total / 1000)} km ; à moins de {_n(report['within_m'])} m du tracé :"]
    shown = []
    for group, title in GROUPS:
        items = listed(report, group)
        shown.extend(items)
        if group == "worship" and not worship:
            lines.append(f"{title} : {len(items)} (--worship pour la liste)")
            continue
        lines.append(f"{title} : {len(items)}")
        for i in items:
            first = i["routes"][0]
            where = f"{first['route']} km {_n(first['at_m'] / 1000)}"
            if len(i["routes"]) > 1:
                where += f" (+{len(i['routes']) - 1} trajet(s))"
            side = f" à {first['side']}" if first.get("side") else ""
            extra = []
            if i.get("diameter_m"):
                extra.append(f"diamètre {_n(i['diameter_m'], 0)} m")
            if i.get("roundabout"):
                extra.append(f"au centre d'un rond-point de {_n(i['roundabout']['diameter_m'], 0)} m")
            if i.get("model"):
                m = i["model"]
                extra.append(f"déjà modélisé : {m['id']}" if m["sure"]
                             else f"peut-être déjà modélisé : {m['id']} (à {_n(m['distance_m'], 0)} m)")
            name = f"« {i['name']} »" if i.get("name") else "(sans nom)"
            lines.append(f"  {i['what']:<20} {name}  {_n(first['distance_m'], 0)} m{side}, {where}"
                         + (" ; " + " ; ".join(extra) if extra else "") + f"  [{i['element']}]")
    sure = sum(1 for i in shown if (i.get("model") or {}).get("sure"))
    maybe = sum(1 for i in shown if i.get("model") and not i["model"]["sure"])
    lines.append(f"{len(shown)} éléments ; déjà modélisés : {sure} ; peut-être déjà modélisés (à vérifier) : {maybe}")
    return lines
