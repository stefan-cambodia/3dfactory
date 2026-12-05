"""La Factory tenue aux cas d'essai partagés avec l'éditeur de circuits (tests/cases/geo, tools/make_geo_cases.py)."""
import json
from pathlib import Path

import pytest

from processing import geolocation, osm_snap

CASES = sorted((Path(__file__).parent / "cases" / "geo").glob("*.json"))


def test_cases_exist():
    assert len(CASES) >= 5


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_shared_case(path, monkeypatch):
    case = json.loads(path.read_text(encoding="utf-8"))
    inp, exp = case["input"], case["expected"]
    gps = geolocation.estimate([{**p, "ele": None} for p in inp["photos"]], inp["photos_total"])
    assert {k: gps[k] for k in exp["gps"]} == exp["gps"]
    asked = []
    monkeypatch.setattr(osm_snap, "fetch", lambda q, cache, url=None, timeout=None: asked.append(q) or inp["overpass_response"])
    found = osm_snap.search(gps["lat"], gps["lon"], gps["uncertainty_m"], cache_dir=None)
    assert asked == [exp["query"]["text"]]
    assert found["radius_m"] == exp["query"]["radius_m"]
    assert [{k: c[k] for k in ("element", "what", "name", "lat", "lon", "distance_m")} for c in found["candidates"]] \
        == exp["candidates"]
    assert found["auto"] == exp["auto"]
