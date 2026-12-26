"""Position d'un objet tirée du GPS de ses photos : positions répétées comptées une fois, incertitude honnête."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from processing import geolocation  # noqa: E402


def test_repeated_fixes_count_once_and_uncertainty_has_a_floor():
    a, b = {"lat": 10.0, "lon": 104.0, "ele": -5.0}, {"lat": 10.0001, "lon": 104.0, "ele": -4.0}
    loc = geolocation.estimate([dict(a, name=str(i)) for i in range(9)] + [dict(b, name="z")], 10)
    assert loc["distinct_fixes"] == 2 and loc["photos_with_gps"] == 10
    assert loc["lat"] == 10.00005                                  # moyenne des deux positions, pas des dix photos
    assert loc["spread_m"] == 5.6 and loc["uncertainty_m"] == loc["spread_m"]
    one = geolocation.estimate([a], 1)
    assert one["spread_m"] == 0 and one["uncertainty_m"] == geolocation.MIN_UNCERTAINTY_M and one["heading"] is None
    assert geolocation.estimate([], 3) is None


def test_landmark_line_matches_the_editor_format():
    line = geolocation.landmark_line({"lat": 10.5, "lon": 104.25}, landmark_id="rond-point", kind="rond_point",
                                     photo="a.heic", added="2026-12-05")
    assert line == ("{ id: 'rond-point', kind: 'rond_point', lat: 10.5, lon: 104.25, heading: null, size: 1, "
                    "photo: 'a.heic', added: '2026-12-05' }")


def test_resolve_prefers_manual_then_osm_then_gps():
    gps = geolocation.estimate([{"lat": 10.0, "lon": 104.0, "ele": None}], 1)
    osm = {"candidates": [{"element": "node/1", "what": "monument", "name": "Phoques", "lat": 10.00005,
                           "lon": 104.0, "distance_m": 5.5}], "chosen": "node/1", "attribution": "© OSM"}
    loc = geolocation.resolve({"gps": gps, "osm": osm})
    assert loc["source_kind"] == "osm" and loc["lat"] == 10.00005 and loc["uncertainty_m"] == 2.0
    assert "Phoques" in loc["source"] and loc["attribution"] == "© OSM"
    loc["manual"] = {"lat": 11.0, "lon": 105.0}
    loc["pick"] = "manual"
    assert geolocation.resolve(loc)["source_kind"] == "manual" and loc["lat"] == 11.0
    loc["pick"] = "gps"
    assert geolocation.resolve(loc)["lat"] == 10.0 and "attribution" not in loc
    mark = geolocation.landmark(dict(loc, pick="osm", source_kind="osm", lat=1, lon=2), kind="rond_point",
                                photo="a.heic", added="2026-12-05")
    assert mark["id"] == "rond-point" and mark["osm"] == "node/1" and mark["heading"] is None


def test_osm_candidates_ring_centre_and_auto_pick(monkeypatch):
    from processing import osm_snap
    ring = [{"lat": 10.0001, "lon": 104.0}, {"lat": 10.0, "lon": 104.0001}, {"lat": 9.9999, "lon": 104.0},
            {"lat": 10.0, "lon": 103.9999}, {"lat": 10.0001, "lon": 104.0}]           # anneau fermé
    data = {"elements": [
        {"type": "way", "id": 7, "tags": {"junction": "roundabout"}, "geometry": ring},
        {"type": "node", "id": 9, "lat": 10.0003, "lon": 104.0, "tags": {"amenity": "fountain", "name": "Fontaine"}},
        {"type": "node", "id": 3, "lat": 10.0, "lon": 104.0, "tags": {"shop": "bakery"}}]}
    found = osm_snap.candidates(data, 10.00002, 104.0)
    assert [c["element"] for c in found] == ["way/7", "node/9"]
    assert found[0]["lat"] == 10.0 and found[0]["what"].startswith("rond-point")
    monkeypatch.setattr(osm_snap, "fetch", lambda q, cache, url=None: data)
    r = osm_snap.search(10.00002, 104.0, 5.0, cache_dir=None)
    assert r["auto"] == "way/7" and r["radius_m"] == 30.0
    assert osm_snap.search(10.0005, 104.0, 5.0, cache_dir=None)["auto"] is None   # rien dans l'incertitude
    q = osm_snap.query_text(10.5, 104.25, 30.2)
    assert "around:31,10.500000,104.250000" in q and '"junction"="roundabout"' in q


def test_place_from_administrative_areas(monkeypatch):
    from processing import osm_snap
    data = {"elements": [
        {"tags": {"admin_level": "2", "name": "ព្រះរាជាណាចក្រកម្ពុជា", "name:fr": "Cambodge"}},
        {"tags": {"admin_level": "4", "name": "ខេត្តកំពត", "name:en": "Kampot"}},
        {"tags": {"admin_level": "6", "name": "កំពត", "name:en": "Kampot"}},
        {"tags": {"admin_level": "8", "name": "ឧទ្ទ", "name:en": "Sangkat 1"}}]}
    monkeypatch.setattr(osm_snap, "fetch", lambda q, cache, url=None, timeout=None: data)
    p = osm_snap.place(10.6, 104.18, cache_dir=None)
    assert (p["country"], p["province"], p["city"], p["commune"]) == ("Cambodge", "Kampot", "Kampot", "Sangkat 1")
    assert p["names"]["6"]["name"] == "កំពត"                         # le nom khmer est gardé
    assert osm_snap.display_name({"name": "ក", "name:en": "Seals"}) == "Seals"


def _photo_with_gps(path, lat, lon):
    """Petite image portant une position GPS inventée, écrite par exiftool."""
    import subprocess
    from PIL import Image
    Image.new("RGB", (32, 24), (90, 120, 150)).save(path, quality=80)
    if lat is not None:
        subprocess.run(["exiftool", "-q", "-overwrite_original", f"-GPSLatitude={lat}", "-GPSLatitudeRef=N",
                        f"-GPSLongitude={lon}", "-GPSLongitudeRef=E", str(path)], check=True)
    return path


def test_position_from_any_set_of_photos(tmp_path):
    """Un modèle généré ou importé se place d'après des photos qui ne sont pas un lot importé."""
    import shutil
    import pytest
    if not shutil.which("exiftool"):
        pytest.skip("exiftool absent")
    a = _photo_with_gps(tmp_path / "face.jpg", 10.5, 104.25)
    b = _photo_with_gps(tmp_path / "dos.jpg", 10.5001, 104.25)
    _photo_with_gps(tmp_path / "sans.jpg", None, None)
    (tmp_path / "notes.txt").write_text("pas une photo")
    files = geolocation.photo_files([tmp_path])
    assert [f.name for f in files] == ["dos.jpg", "face.jpg", "sans.jpg"]
    gps = geolocation.from_photos([a, b, tmp_path / "absente.jpg"])
    assert gps["photos"] == 2 and gps["photos_with_gps"] == 2 and gps["first_photo"] == "face.jpg"
    assert gps["lat"] == 10.50005 and gps["lon"] == 104.25
    # Deux positions ne font pas un tour de l'objet : c'est la position du photographe, avec une marge honnête.
    assert gps["uncertainty_m"] == geolocation.FEW_FIXES_UNCERTAINTY_M and "photographe" in gps["source"]
    assert geolocation.from_photos([tmp_path / "sans.jpg"]) is None and geolocation.from_photos([]) is None


def test_a_remade_sheet_keeps_the_chosen_position_and_the_name():
    gps = geolocation.estimate([{"lat": 10.0, "lon": 104.0, "ele": None}], 1)
    osm = {"candidates": [{"element": "node/1", "what": "monument", "name": "Phoques", "lat": 10.00005,
                           "lon": 104.0, "distance_m": 5.5}], "chosen": "node/1", "attribution": "© OSM"}
    previous = {"name": "Phoques", "name_from": "node/1", "place": {"city": "Ville"},
                "location": geolocation.resolve({"gps": gps, "osm": osm, "heading": 90.0})}
    kept = geolocation.carry(previous, None)             # fiche refaite, sans nouvelle mesure GPS
    assert kept["location"]["source_kind"] == "osm" and kept["location"]["heading"] == 90.0
    assert kept["location"]["gps"]["lat"] == 10.0 and kept["place"] == {"city": "Ville"} and kept["name_from"] == "node/1"
    moved = geolocation.estimate([{"lat": 10.2, "lon": 104.0, "ele": None}], 1)
    assert geolocation.carry(previous, moved)["location"]["gps"]["lat"] == 10.2      # la mesure GPS, elle, est refaite
    assert geolocation.carry(None, gps)["location"]["source_kind"] == "gps"
    assert geolocation.carry(None, None) == {} and geolocation.carry({"name": "x"}, None) == {}
