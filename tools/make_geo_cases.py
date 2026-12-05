"""Fabrique les cas d'essai partagés du placement (tests/cases/geo/*.json).

Cas inventés, construits en mètres autour d'un point fictif : aucune position de photo réelle n'entre dans le
dépôt public. Chaque cas donne les entrées (positions des photos, réponse Overpass enregistrée) et le résultat
attendu, calculé par processing/geolocation.py et processing/osm_snap.py. L'éditeur de circuits (portage
JavaScript) se tient à ces fichiers ; tests/test_geo_cases.py y tient la Factory.

    python tools/make_geo_cases.py        # réécrit les fichiers ; à relancer seulement si la règle change
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from processing import geolocation, osm_snap  # noqa: E402

OUT = ROOT / "tests" / "cases" / "geo"
R = 6378137.0
LAT0, LON0 = 11.0, 104.5          # point fictif (campagne cambodgienne), pas un lieu photographié


def at(east_m: float, north_m: float, lat0: float = LAT0, lon0: float = LON0) -> tuple[float, float]:
    """Point à (est, nord) mètres de (lat0, lon0), même projection plane que le code."""
    lat = lat0 + math.degrees(north_m / R)
    lon = lon0 + math.degrees(east_m / (R * math.cos(math.radians(lat0))))
    return round(lat, 7), round(lon, 7)


def photos(fixes: list[tuple[float, float, int]]) -> list[dict]:
    """fixes : (est, nord, nombre de photos portant cette même position)."""
    out, n = [], 0
    for e, nn, count in fixes:
        lat, lon = at(e, nn)
        for _ in range(count):
            n += 1
            out.append({"name": f"photo_{n:03d}.jpg", "lat": lat, "lon": lon, "ele": None})
    return out


def node(i, e, n, **tags):
    lat, lon = at(e, n)
    return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": tags}


def ring(i, centre_e, centre_n, radius, points=8, closed=True, **tags):
    geom = [dict(zip(("lat", "lon"), at(centre_e + radius * math.cos(2 * math.pi * k / points),
                                        centre_n + radius * math.sin(2 * math.pi * k / points))))
            for k in range(points)]
    if closed:
        geom.append(dict(geom[0]))
    return {"type": "way", "id": i, "tags": tags, "geometry": geom}


CASES = [
    ("rond_point_dans_l_incertitude",
     "Trois positions distinctes, répétées (seules les distinctes comptent). Un rond-point (anneau fermé, son centre) "
     "à 6 m : dans l'incertitude, retenu d'office. Un monument plus loin, hors incertitude mais dans le rayon.",
     photos([(-9, 0, 10), (5, 4, 7), (4, -4, 5)]), 22,
     [ring(100, 6, 0, 12, junction="roundabout", name="Rond-point essai"),
      node(200, 0, 30, historic="monument", **{"name:en": "Test monument", "name": "វិមាន"})]),
    ("monument_hors_incertitude",
     "Une seule position distincte : incertitude 5 m (le minimum). Monument à 12 m : montré, pas retenu.",
     photos([(0, 0, 8)]), 8,
     [node(300, 12, 0, historic="monument", **{"name:fr": "Monument d'essai"})]),
    ("egalite_de_distance",
     "Deux éléments à la même distance (8 m, est et nord) : la statue passe avant la fontaine (rang dans la liste "
     "des étiquettes), le premier est retenu.",
     photos([(-10, 0, 1), (10, 0, 1)]), 2,
     [node(401, 0, 8, amenity="fountain"), node(400, 8, 0, historic="statue", name="Statue essai")]),
    ("egalite_meme_etiquette",
     "Deux monuments à 7 m, même étiquette : node avant way, puis le plus petit identifiant.",
     photos([(-10, 0, 1), (10, 0, 1)]), 2,
     [ring(52, 0, 7, 0.0001, points=4, closed=True, historic="monument"),
      node(51, 7, 0, historic="monument"), node(50, -7, 0, historic="monument")]),
    ("rien_autour",
     "Aucun élément ; les éléments sans étiquette retenue sont ignorés. Photos sans GPS comptées dans le total.",
     photos([(0, 0, 3), (3, 4, 2)]), 9,
     [node(600, 2, 2, amenity="bench"), node(601, -3, 1, shop="bakery")]),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, note, pics, total, elements in CASES:
        gps = geolocation.estimate(pics, total)
        overpass = {"version": 0.6, "generator": "cas d'essai Chantrea 3D Factory (inventé)", "elements": elements}
        radius = gps["uncertainty_m"] + 25.0
        found = osm_snap.candidates(overpass, gps["lat"], gps["lon"])
        near = [c for c in found if c["distance_m"] <= gps["uncertainty_m"]]
        case = {
            "v": 1, "case": name, "note": note,
            "rules": "docs/PROMPT_EDITEUR_CIRCUITS.md, section 2 ; code : processing/geolocation.py, processing/osm_snap.py",
            "input": {"photos": [{k: p[k] for k in ("name", "lat", "lon")} for p in pics], "photos_total": total,
                      "overpass_response": overpass},
            "expected": {
                "gps": {k: gps[k] for k in ("lat", "lon", "uncertainty_m", "spread_m", "photos_with_gps",
                                            "photos", "distinct_fixes")},
                "query": {"radius_m": round(radius, 1), "radius_in_query": math.ceil(radius),
                          "text": osm_snap.query_text(gps["lat"], gps["lon"], radius)},
                "candidates": [{k: c[k] for k in ("element", "what", "name", "lat", "lon", "distance_m")} for c in found],
                "auto": near[0]["element"] if near else None,
            },
        }
        (OUT / f"{name}.json").write_text(json.dumps(case, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{name}: auto={case['expected']['auto']}, "
              + ", ".join(f"{c['element']} {c['distance_m']} m" for c in found))


if __name__ == "__main__":
    main()
