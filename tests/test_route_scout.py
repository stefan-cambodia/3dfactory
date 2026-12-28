"""Repérage le long d'un trajet : lecture d'un extrait OpenStreetMap local, croisement avec un trajet, rapport.

Tout est inventé, construit en mètres autour du point fictif des cas de géolocalisation : aucune position réelle,
aucun trajet réel. L'extrait .osm.pbf est écrit ici, octet par octet, d'après la description du format.
"""
import json
import re
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import chantrea_3d  # noqa: E402
from make_geo_cases import at  # noqa: E402
from processing import osm_extract, osm_snap, route_scout  # noqa: E402


# ------------------------------------------------------------------------------------ écrire un petit .osm.pbf
def _varint(n: int) -> bytes:
    n &= (1 << 64) - 1
    out = bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out)


def _zigzag(n: int) -> int:
    return (n << 1) ^ (n >> 63)


def _field(num: int, value) -> bytes:
    if isinstance(value, bytes):
        return _varint(num << 3 | 2) + _varint(len(value)) + value
    return _varint(num << 3) + _varint(value)


def _packed(values, *, signed=False, delta=False) -> bytes:
    out, last = bytearray(), 0
    for v in values:
        out += _varint(_zigzag(v - last) if signed else v)
        last = v if delta else 0
    return bytes(out)


def _blob(kind: str, raw: bytes) -> bytes:
    blob = _field(2, len(raw)) + _field(3, zlib.compress(raw))
    header = _field(1, kind.encode()) + _field(3, len(blob))
    return struct.pack(">I", len(header)) + header + blob


class Block:
    """Un bloc de données : sa table de chaînes, ses points (groupés ou seuls) et ses lignes."""

    def __init__(self, granularity=100, lat_offset=0, lon_offset=0):
        self.strings, self.groups = [b""], []
        self.granularity, self.lat_offset, self.lon_offset = granularity, lat_offset, lon_offset

    def s(self, text: str) -> int:
        raw = text.encode()
        if raw not in self.strings:
            self.strings.append(raw)
        return self.strings.index(raw)

    def units(self, lat: float, lon: float) -> tuple[int, int]:
        return (round((lat * 1e9 - self.lat_offset) / self.granularity),
                round((lon * 1e9 - self.lon_offset) / self.granularity))

    def dense(self, nodes: list[tuple[int, float, float, dict]]) -> None:
        units = [self.units(lat, lon) for _, lat, lon, _ in nodes]
        body = _field(1, _packed([n[0] for n in nodes], signed=True, delta=True))
        body += _field(8, _packed([u[0] for u in units], signed=True, delta=True))
        body += _field(9, _packed([u[1] for u in units], signed=True, delta=True))
        if any(tags for *_, tags in nodes):
            flat = []
            for *_, tags in nodes:
                for k, v in tags.items():
                    flat += [self.s(k), self.s(v)]
                flat.append(0)
            body += _field(10, _packed(flat))
        self.groups.append(_field(2, body))

    def node(self, nid: int, lat: float, lon: float, tags: dict) -> None:
        u = self.units(lat, lon)
        body = _field(1, _zigzag(nid)) + _field(2, _packed([self.s(k) for k in tags]))
        body += _field(3, _packed([self.s(v) for v in tags.values()])) + _field(8, _zigzag(u[0])) + _field(9, _zigzag(u[1]))
        self.groups.append(_field(1, body))

    def way(self, wid: int, refs: list[int], tags: dict) -> None:
        body = _field(1, wid) + _field(2, _packed([self.s(k) for k in tags]))
        body += _field(3, _packed([self.s(v) for v in tags.values()])) + _field(8, _packed(refs, signed=True, delta=True))
        self.groups.append(_field(3, body))

    def relation(self, rid: int, ways: list[int], tags: dict, role: str = "outer") -> None:
        body = _field(1, rid) + _field(2, _packed([self.s(k) for k in tags]))
        body += _field(3, _packed([self.s(v) for v in tags.values()])) + _field(8, _packed([self.s(role)] * len(ways)))
        body += _field(9, _packed(ways, signed=True, delta=True)) + _field(10, _packed([1] * len(ways)))
        self.groups.append(_field(4, body))

    def raw(self) -> bytes:
        table = b"".join(_field(1, s) for s in self.strings)
        out = _field(1, table) + b"".join(_field(2, g) for g in self.groups)
        out += _field(17, self.granularity) + _field(19, self.lat_offset) + _field(20, self.lon_offset)
        return out


def write_pbf(path: Path, blocks: list[Block], stamp: int = 1_794_441_600, bbox=None) -> Path:   # 2026-11-12, en secondes
    header = _field(4, b"OsmSchema-V0.6") + _field(4, b"DenseNodes") + _field(32, stamp)
    if bbox:                                                    # ouest, est, nord, sud, en degrés
        header = _field(1, b"".join(_field(i + 1, _zigzag(round(v * 1e9))) for i, v in enumerate(bbox))) + header
    path.write_bytes(_blob("OSMHeader", header) + b"".join(_blob("OSMData", b.raw()) for b in blocks))
    return path


def ring(centre_east: float, centre_north: float, radius: float) -> list[tuple[float, float]]:
    return [at(centre_east + dx, centre_north + dy) for dx, dy in ((radius, 0), (0, radius), (-radius, 0), (0, -radius))]


@pytest.fixture
def extract(tmp_path) -> Path:
    """Le long d'une route qui monte plein nord : une stèle à droite, une statue à gauche, un rond-point et son
    monument, une fontaine trop loin, un café (qui ne compte pas) et une œuvre dont un point manque."""
    first = Block()
    first.dense([(101, *at(10, 300), {"historic": "monument", "name": "Stèle", "name:fr": "Stèle du gué"}),
                 (102, *at(0, 0), {}),
                 (103, *at(5, 310), {"amenity": "cafe", "name": "Café"}),
                 (105, *at(-20, 700), {"historic": "memorial", "memorial": "statue", "name:en": "Rider"}),
                 (106, *at(80, 500), {"amenity": "fountain"}),
                 (107, *at(15.5, 900), {"historic": "monument"})])
    first.node(104, *at(-30, 100), {"man_made": "obelisk"})
    # Second bloc : d'autres réglages de précision, et des points sans aucune étiquette.
    second = Block(granularity=1000, lat_offset=500, lon_offset=-1500)
    second.dense([(201 + i, lat, lon, {}) for i, (lat, lon) in enumerate(ring(15, 900, 12))])
    third = Block()
    third.way(301, [201, 202, 203, 204, 201], {"junction": "roundabout", "highway": "tertiary"})
    third.way(302, [201, 202], {"highway": "residential"})
    third.way(303, [201, 999], {"tourism": "artwork"})
    return write_pbf(tmp_path / "pays.osm.pbf", [first, second, third])


# ---------------------------------------------------------------------------------------------- lire l'extrait
def test_compact_integers_are_read_whatever_their_length():
    values = [0, 1, 127, 128, 300, 2 ** 31, 2 ** 40 + 7, -1, -2 ** 33]
    assert osm_extract._varints(_packed(values)).tolist() == [v & (2 ** 64 - 1) for v in values]
    assert osm_extract._signed(osm_extract._varints(_packed(values, signed=True))).tolist() == values
    assert osm_extract._packed(_packed([5, 300, 0, 70000])) == [5, 300, 0, 70000]
    assert osm_extract._varints(b"").size == 0


def test_the_extract_gives_points_and_closed_lines_with_their_tags(extract):
    data = osm_extract.read(extract)
    by_ref = {f"{e['type']}/{e['id']}": e for e in data["elements"]}
    assert sorted(by_ref) == ["node/101", "node/104", "node/105", "node/106", "node/107", "way/301"]
    assert data["incomplete_ways"] == 1                                  # way/303 : un de ses points manque
    assert data["extract"] == {"file": "pays.osm.pbf", "bytes": extract.stat().st_size, "data_date": "2026-11-12", "bbox": None}
    assert by_ref["node/101"]["tags"] == {"historic": "monument", "name": "Stèle", "name:fr": "Stèle du gué"}
    for ref, where in (("node/101", at(10, 300)), ("node/104", at(-30, 100)), ("node/107", at(15.5, 900))):
        assert by_ref[ref]["lat"] == pytest.approx(where[0], abs=1.1e-7)
        assert by_ref[ref]["lon"] == pytest.approx(where[1], abs=1.1e-7)
    way = by_ref["way/301"]
    assert len(way["geometry"]) == 5 and way["geometry"][0] == way["geometry"][-1]
    centre = osm_snap._centre(way)
    assert osm_snap._dist(*centre, *at(15, 900)) < 0.2                   # précision du second bloc : 1e-6 degré
    # Même forme qu'une réponse d'Overpass : le recalage s'en sert tel quel.
    found = osm_snap.candidates(data, *at(15, 900))
    assert [c["element"] for c in found[:2]] == ["way/301", "node/107"] and found[0]["what"] == "rond-point (centre)"


def test_the_extract_is_read_once_then_taken_from_the_cache(extract, tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    first = osm_extract.landmarks(extract, cache)
    kept = list(cache.glob("extrait-*.json"))
    assert len(kept) == 1 and len(first["elements"]) == 6
    monkeypatch.setattr(osm_extract, "read", lambda *a, **k: pytest.fail("relu alors qu'il est dans le cache"))
    assert osm_extract.landmarks(extract, cache) == first
    with pytest.raises(FileNotFoundError):
        osm_extract.landmarks(tmp_path / "absent.osm.pbf", cache)


def test_a_block_packed_otherwise_than_zlib_is_refused(tmp_path):
    blob = _field(2, 10) + _field(7, b"zstd")
    header = _field(1, b"OSMData") + _field(3, len(blob))
    path = tmp_path / "autre.osm.pbf"
    path.write_bytes(struct.pack(">I", len(header)) + header + blob)
    with pytest.raises(ValueError, match="zlib"):
        osm_extract.read(path)


# --------------------------------------------------------------------------------------------------- un trajet
NORTH = [at(0, 0), at(0, 500), at(0, 1000)]


def test_routes_are_read_from_geojson_gpx_and_the_ride_files(tmp_path):
    lonlat = [[lon, lat] for lat, lon in NORTH]
    (tmp_path / "boucle").mkdir()
    geo = tmp_path / "boucle" / "trace.geojson"
    geo.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": lonlat[0]}, "properties": {}},
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": lonlat[:2]}, "properties": {}},
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": lonlat + [lonlat[-1]]}, "properties": {}}]}))
    route = route_scout.load_route(geo)
    assert route["name"] == "boucle" and route["points"] == NORTH          # la plus longue ligne, sans point répété
    assert route_scout.length_m(route["points"]) == pytest.approx(1000, abs=0.5)

    ride = tmp_path / "balade.json"
    ride.write_text(json.dumps({"recording": "x", "route": {"points": [list(p) for p in NORTH], "s": [0, 500, 1000]}}))
    assert route_scout.load_route(ride)["points"] == NORTH and route_scout.load_route(ride)["name"] == "balade"
    track = tmp_path / "gps_track.json"
    track.write_text(json.dumps({"fields": ["t_recording_s", "lat", "lon"], "points": [[i, *p] for i, p in enumerate(NORTH)]}))
    assert route_scout.load_route(track)["points"] == NORTH and route_scout.load_route(track)["name"] == tmp_path.name
    gpx = tmp_path / "tour.gpx"
    gpx.write_text('<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
                   + "".join(f'<trkpt lat="{lat}" lon="{lon}"/>' for lat, lon in NORTH) + "</trkseg></trk></gpx>")
    assert route_scout.load_route(gpx)["points"] == NORTH

    empty = tmp_path / "vide.geojson"
    empty.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    with pytest.raises(ValueError, match="pas de trajet"):
        route_scout.load_route(empty)


def filmed_ride(root: Path, name: str = "2031-01-01_GL0001") -> Path:
    """Une balade filmée rangée comme celles du projet de vidéos : 1 km plein nord à 10 m/s, puis le retour.

    Deux images par seconde ; deux chapitres (60 s, puis 140 s), dont les fichiers sont ailleurs sur la machine.
    """
    folder, work, card = root / "video" / name, root / "video" / "work" / name, root / "carte"
    for d in (folder, work, card):
        d.mkdir(parents=True)
    frames = [[i, i * 0.5, *at(0, i * 5), 0.0, i * 5.0, 1] for i in range(200)]
    frames += [[200 + i, 100 + i * 0.5, *at(0, 1000 - i * 5), 180.0, 1000 + i * 5.0, 1] for i in range(201)]
    frames.insert(3, [-1, 1.2, None, None, None, None, 0])                      # un instant sans position : ignoré
    (folder / "trajectory.json").write_text(json.dumps({
        "recording": name, "duration_s": 200.0, "route": {"points": [list(p) for p in NORTH + NORTH[1::-1]]},
        "frame_fields": ["i", "t", "lat", "lon", "heading_deg", "s_m", "moving"], "frames": frames}))
    (folder / "recording.json").write_text(json.dumps({"chapters": [
        {"n": 1, "file": "GL010001.LRV", "start_s": 0.0, "duration_s": 60.0},
        {"n": 2, "file": "GL020001.LRV", "start_s": 60.0, "duration_s": 140.0}]}))
    for f in ("GL010001.LRV", "GL020001.LRV"):
        (card / f).write_bytes(b"")
    (work / "originals.json").write_text(json.dumps({"chapters": [str(card / "GL010001.LRV"), str(card / "GL020001.LRV")]}))
    return folder / "trajectory.json"


def test_a_filmed_ride_says_when_a_landmark_is_in_front_of_the_camera(tmp_path):
    file = filmed_ride(tmp_path)
    route = route_scout.load_route(file)
    card = tmp_path / "carte"
    assert route["name"] == "2031-01-01_GL0001" and len(route["film"]["timeline"]) == 401
    assert route["film"]["videos"] == [{"file": str(card / "GL010001.LRV"), "start_s": 0.0, "duration_s": 60.0},
                                       {"file": str(card / "GL020001.LRV"), "start_s": 60.0, "duration_s": 140.0}]

    # Une statue à 10 m à gauche de la route, 700 m après le départ : vue à l'aller, puis au retour.
    out, back = route_scout.views(route["film"], *at(-10, 700))
    # À l'aller, elle sort du champ (40° de part et d'autre du cap) 12 m avant d'y être : dernière image à 685 m.
    # L'image retenue n'est pas cette dernière, où elle est au bord : c'est la plus proche à moins de 20° de l'axe.
    assert (out["t_s"], out["from_s"], out["to_s"]) == (67.0, 62.5, 68.5)
    assert out["distance_m"] == pytest.approx(31.6, abs=0.1) and out["bearing_deg"] == -18        # à gauche
    assert (out["video"], out["video_t_s"]) == (str(card / "GL020001.LRV"), 7.0)                  # second chapitre
    assert (back["t_s"], back["bearing_deg"], back["video_t_s"]) == (127.0, 18, 67.0)             # à droite au retour
    assert route_scout.views(route["film"], *at(-200, 700)) == []                                 # trop loin
    near = route_scout.views(route["film"], *at(-10, 30))
    assert [(v["video"], v["video_t_s"]) for v in near][0] == (str(card / "GL010001.LRV"), 0.0)   # premier chapitre

    # Un fichier manque : la copie d'un seul tenant le remplace, et l'instant est celui de l'enregistrement.
    (card / "GL020001.LRV").unlink()
    assert "film" not in route_scout.load_route(file)
    proxy = file.parent.parent / "work" / file.parent.name / "proxy.mp4"
    proxy.write_bytes(b"")
    film = route_scout.load_route(file)["film"]
    assert film["videos"] == [{"file": str(proxy), "start_s": 0.0, "duration_s": 200.0}]
    assert [(v["video"], v["video_t_s"]) for v in route_scout.views(film, *at(-10, 700))] == [(str(proxy), 67.0), (str(proxy), 127.0)]


def test_the_report_carries_the_filmed_passages(extract, tmp_path, monkeypatch, capsys):
    file = filmed_ride(tmp_path)
    data = osm_extract.read(extract)
    plain = {"name": "trace", "file": "x", "points": NORTH}
    report = route_scout.scout([route_scout.load_route(file), plain], data, within_m=40)
    assert [(r["name"], r["filmed"]) for r in report["routes"]] == [("2031-01-01_GL0001", True), ("trace", False)]
    stele = next(i for i in report["landmarks"] if i["name"] == "Stèle du gué")
    by_route = {r["route"]: r for r in stele["routes"]}
    assert "views" not in by_route["trace"]
    seen = by_route["2031-01-01_GL0001"]["views"]
    assert [(v["t_s"], v["bearing_deg"]) for v in seen] == [(27.0, 18), (167.0, -18)]             # à droite, puis à gauche
    assert any("« Stèle du gué »" in line and "devant la caméra : 2 passage(s)" in line for line in route_scout.summary(report))

    # La commande note la définition des vidéos quand elle se lit ; ici ce sont des fichiers vides : rien, sans échec.
    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("CHANTREA_DATA_ROOT", str(root))
    real = chantrea_3d.settings.load

    def load():
        cfg = real()
        cfg["resources"]["min_free_data_disk_gb"] = 0
        cfg["osm"]["extract"] = str(extract)
        cfg["scout"] = {"routes": [str(tmp_path / "video" / "*" / "trajectory.json")], "within_m": 40}
        return cfg

    monkeypatch.setattr(chantrea_3d.settings, "load", load)
    assert chantrea_3d.main(["scout"]) == 0
    assert "devant la caméra : 2 passage(s)" in capsys.readouterr().out
    written = json.loads((root / "workspace" / "reperage" / "reperage.json").read_text())
    assert written["videos"] == {} and written["routes"][0]["filmed"] is True
    monkeypatch.setattr(chantrea_3d, "_video_sizes", lambda report: {v["video"]: {"width": 640, "height": 480}
                        for i in report["landmarks"] for r in i["routes"] for v in r.get("views") or []})
    assert chantrea_3d.main(["scout"]) == 0
    written = json.loads((root / "workspace" / "reperage" / "reperage.json").read_text())
    assert set(written["videos"]) == {str(tmp_path / "carte" / f) for f in ("GL010001.LRV", "GL020001.LRV")}


def test_what_lies_along_a_route_comes_in_order_with_distance_and_side(extract):
    found = route_scout.along(NORTH, osm_extract.read(extract)["elements"], within_m=50)
    assert [f["element"] for f in found] == ["node/104", "node/101", "node/105", "way/301", "node/107"]
    obelisk, stele, statue, roundabout, centre = found
    assert (obelisk["what"], obelisk["side"], obelisk["distance_m"], obelisk["at_m"]) == ("obélisque", "gauche", 30.0, 100.0)
    assert (stele["name"], stele["side"], stele["distance_m"], stele["at_m"]) == ("Stèle du gué", "droite", 10.0, 300.0)
    assert stele["names"] == {"name:fr": "Stèle du gué", "name": "Stèle"} and stele["group"] == "monument"
    assert (statue["what"], statue["name"], statue["side"]) == ("mémorial", "Rider", "gauche")
    assert roundabout["group"] == "roundabout" and roundabout["side"] is None
    assert roundabout["diameter_m"] == pytest.approx(24, abs=0.3) and roundabout["distance_m"] == pytest.approx(15, abs=0.2)
    assert centre["distance_m"] == pytest.approx(15.5, abs=0.2) and all(f["passes"] == 1 for f in found)
    # La fontaine est à 80 m : hors de la bande de 50 m, dans celle de 100 m.
    assert "node/106" in [f["element"] for f in route_scout.along(NORTH, osm_extract.read(extract)["elements"], within_m=100)]


def test_passing_twice_is_counted_twice(extract):
    there_and_back = [at(0, 0), at(0, 1000), at(400, 1000), at(400, 0), at(5, 0), at(5, 400)]
    found = {f["element"]: f for f in route_scout.along(there_and_back, osm_extract.read(extract)["elements"], within_m=50)}
    assert found["node/101"]["passes"] == 2 and found["node/107"]["passes"] == 1
    assert found["node/101"]["distance_m"] == pytest.approx(5, abs=0.1)      # le retour passe plus près


# -------------------------------------------------------------------------------------------------- le rapport
def _known():
    lat, lon = at(-22, 690)
    return [{"id": "rond-point-nord", "name": "Rond-point nord", "lat": 0.0, "lon": 0.0, "uncertainty_m": 2.0, "element": "way/301"},
            {"id": "cavalier", "name": "Cavalier", "lat": lat, "lon": lon, "uncertainty_m": 15.0, "element": None}]


def test_report_merges_routes_roundabouts_and_models(extract):
    data = osm_extract.read(extract)
    routes = [{"name": "nord", "file": "nord.json", "points": NORTH},
              {"name": "court", "file": "court.json", "points": [at(8, 250), at(8, 350)]}]
    report = route_scout.scout(routes, data, within_m=50, known=_known())
    assert [(r["name"], r["found"]) for r in report["routes"]] == [("nord", 5), ("court", 1)]
    by_ref = {i["element"]: i for i in report["landmarks"]}
    stele = by_ref["node/101"]
    assert [r["route"] for r in stele["routes"]] == ["court", "nord"] and stele["distance_m"] == 2.0   # le plus près d'abord
    assert stele["model"] is None
    # Le monument au centre du rond-point : c'est lui qu'on liste, avec le modèle recalé sur le rond-point.
    assert by_ref["node/107"]["roundabout"] == {"element": "way/301", "diameter_m": by_ref["way/301"]["diameter_m"]}
    assert by_ref["way/301"]["holds"] == ["node/107"]
    assert by_ref["way/301"]["model"] == {"id": "rond-point-nord", "name": "Rond-point nord", "sure": True}
    assert by_ref["node/107"]["model"]["id"] == "rond-point-nord" and by_ref["node/107"]["model"]["sure"]
    # Un modèle sans élément OpenStreetMap, à dix mètres de la statue : peut-être elle, à vérifier.
    assert by_ref["node/105"]["model"]["id"] == "cavalier" and not by_ref["node/105"]["model"]["sure"]
    assert [i["element"] for i in route_scout.listed(report, "roundabout")] == []
    assert [i["group"] for i in report["landmarks"]] == ["monument"] * 4 + ["roundabout"]

    text = "\n".join(route_scout.summary(report))
    assert "2 trajet(s), 1,1 km ; à moins de 50 m" in text and "données du 2026-11-12" in text
    assert "« Stèle du gué »  2 m à droite, court km 0,1 (+1 trajet(s))" in text
    assert "au centre d'un rond-point de 24 m ; déjà modélisé : rond-point-nord" in text
    assert "peut-être déjà modélisé : cavalier" in text
    assert "4 éléments ; déjà modélisés : 1 ; peut-être déjà modélisés (à vérifier) : 1" in text
    assert not re.search(r"\d\.\d{4,}", text)                               # aucune position dans ce qui s'affiche


def test_the_same_thing_drawn_twice_is_listed_once():
    point = {"type": "node", "id": 1, "lat": at(10, 100)[0], "lon": at(10, 100)[1], "tags": {"tourism": "artwork", "name": "Naga"}}
    outline = {"type": "way", "id": 2, "tags": {"tourism": "artwork", "name": "Naga"},
               "geometry": [{"lat": lat, "lon": lon} for lat, lon in ring(14, 104, 3)] + [{"lat": ring(14, 104, 3)[0][0], "lon": ring(14, 104, 3)[0][1]}]}
    other = {"type": "node", "id": 3, "lat": at(10, 600)[0], "lon": at(10, 600)[1], "tags": {"tourism": "artwork", "name": "Naga"}}
    report = route_scout.scout([{"name": "nord", "file": "f", "points": NORTH}], {"elements": [point, outline, other]})
    assert [(i["element"], i.get("also")) for i in report["landmarks"]] == [("node/1", ["way/2"]), ("node/3", None)]


def test_models_of_the_library_are_read_with_their_chosen_element(tmp_path):
    lib = tmp_path / "library"
    (lib / "objects" / "stele").mkdir(parents=True)
    (lib / "objects" / "sans-lieu").mkdir()
    lat, lon = at(10, 300)
    (lib / "index.json").write_text(json.dumps({"objects": [
        {"id": "stele", "name": "Stèle", "path": "objects/stele", "metadata": "metadata.json",
         "location": {"lat": lat, "lon": lon, "uncertainty_m": 2.0, "source_kind": "osm"}},
        {"id": "sans-lieu", "path": "objects/sans-lieu", "metadata": "metadata.json"}]}))
    (lib / "objects" / "stele" / "metadata.json").write_text(json.dumps(
        {"location": {"source_kind": "osm", "osm": {"chosen": "node/101", "candidates": []}}}))
    known = route_scout.models(lib)
    assert [(m["id"], m["element"], m["uncertainty_m"]) for m in known] == [("stele", "node/101", 2.0)]
    assert route_scout.models(tmp_path / "absente") == []


# ------------------------------------------------------------------------------------------------- la commande
def test_scout_command_writes_the_report_on_the_data_disk(extract, tmp_path, monkeypatch, capsys):
    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("CHANTREA_DATA_ROOT", str(root))
    (root / "workspace" / "boucle").mkdir(parents=True)
    (root / "workspace" / "boucle" / "trace.geojson").write_text(json.dumps(
        {"type": "LineString", "coordinates": [[lon, lat] for lat, lon in NORTH]}))
    real = chantrea_3d.settings.load

    def load():
        cfg = real()
        cfg["resources"]["min_free_data_disk_gb"] = 0
        cfg["osm"]["extract"] = str(extract)
        cfg["scout"] = {"routes": ["{data_root}/workspace/*/trace.geojson", str(tmp_path / "rien" / "*.json")], "within_m": 40}
        return cfg

    monkeypatch.setattr(chantrea_3d.settings, "load", load)
    assert chantrea_3d.main(["scout"]) == 0
    out = capsys.readouterr().out
    assert "1 trajet(s), 1 km ; à moins de 40 m du tracé" in out and "« Stèle du gué »  10 m à droite, boucle km 0,3" in out
    assert "Lieux de culte : 0 (--worship pour la liste)" in out
    report = json.loads((root / "workspace" / "reperage" / "reperage.json").read_text())
    assert report["within_m"] == 40 and len(report["landmarks"]) == 5 and report["routes"][0]["name"] == "boucle"
    assert len(list((root / "cache" / "osm").glob("extrait-*.json"))) == 1

    assert chantrea_3d.main(["scout", str(tmp_path / "absent.geojson")]) == 2
    assert "trajet illisible" in capsys.readouterr().out
    assert chantrea_3d.main(["scout", "--extract", str(tmp_path / "absent.osm.pbf")]) == 2
    assert "introuvable" in capsys.readouterr().out


# ------------------------------------------------------------------------------------ recalage et ville, sans réseau
def square(block: Block, first_id: int, east: float, north: float, half: float) -> list[int]:
    """Quatre points en carré autour de (east, north) ; rend leurs numéros, dans l'ordre du tour."""
    corners = [(east - half, north - half), (east + half, north - half), (east + half, north + half), (east - half, north + half)]
    block.dense([(first_id + i, *at(e, n), {}) for i, (e, n) in enumerate(corners)])
    return [first_id + i for i in range(4)]


@pytest.fixture
def country(tmp_path) -> Path:
    """L'extrait de la route, plus des limites : une province en deux lignes, une ville, une commune, un village
    troué là où se trouve la stèle, et un pays voisin dont une ligne manque."""
    marks = Block()
    marks.dense([(101, *at(10, 300), {"historic": "monument", "name": "Stèle", "name:fr": "Stèle du gué"}),
                 (105, *at(-20, 700), {"historic": "memorial", "name:en": "Rider"})])
    lines = Block()
    p = square(lines, 1001, 0, 500, 5000)
    c = square(lines, 1011, 0, 500, 2000)
    q = square(lines, 1021, 0, 300, 400)
    v = square(lines, 1031, 0, 300, 100)
    hole = square(lines, 1041, 10, 300, 30)
    lines.way(2001, [p[0], p[1], p[2]], {"boundary": "administrative"})
    lines.way(2002, [p[2], p[3], p[0]], {"boundary": "administrative"})
    lines.way(2003, c + c[:1], {})
    lines.way(2004, q + q[:1], {})
    lines.way(2005, v + v[:1], {})
    lines.way(2006, hole + hole[:1], {})
    lines.way(2007, [p[0], p[1]], {})
    admin = Block()
    admin.relation(3001, [2001, 2002], {"type": "boundary", "boundary": "administrative", "admin_level": "4", "name": "ខេត្ត", "name:fr": "Province du Gué"})
    admin.relation(3002, [2003], {"boundary": "administrative", "admin_level": "6", "name:en": "Ford Town"})
    admin.relation(3003, [2004], {"boundary": "administrative", "admin_level": "8", "name:en": "North Quarter"})
    admin.relation(3004, [2005, 2006], {"boundary": "administrative", "admin_level": "9", "name:en": "Village"})
    admin.relation(3005, [2007, 9999], {"boundary": "administrative", "admin_level": "2", "name:en": "Neighbour"})
    admin.relation(3006, [2003], {"boundary": "protected_area", "admin_level": "6", "name:en": "Park"})
    west, south = at(-9000, -9000)[1], at(-9000, -9000)[0]
    east, north = at(9000, 9000)[1], at(9000, 9000)[0]
    (tmp_path / "avec-limites").mkdir()
    return write_pbf(tmp_path / "avec-limites" / "pays.osm.pbf", [marks, lines, admin], bbox=(west, east, north, south))


def test_the_extract_says_what_it_covers(country, extract):
    info = osm_extract.read(country)["extract"]
    assert info["bbox"]["south"] < at(0, 0)[0] < info["bbox"]["north"] and info["bbox"]["west"] < at(0, 0)[1] < info["bbox"]["east"]
    assert osm_extract.covers(info, *at(10, 300)) and not osm_extract.covers(info, *at(20000, 300))
    assert osm_extract.covers(osm_extract.read(extract)["extract"], 48.0, 2.0)       # emprise inconnue : on ne refuse pas


def test_search_in_the_extract_follows_the_same_rules_without_any_request(country, monkeypatch):
    monkeypatch.setattr(osm_snap, "fetch", lambda *a, **k: pytest.fail("requête alors que l'extrait est donné"))
    data = osm_extract.read(country)
    found = osm_snap.search(*at(12, 296), 15.0, cache_dir=None, local=data)
    assert [c["element"] for c in found["candidates"]] == ["node/101"] and found["auto"] == "node/101"
    assert found["local"] and found["service"] == "extrait local pays.osm.pbf (données du 2026-11-12)"
    assert found["candidates"][0]["distance_m"] == pytest.approx(4.5, abs=0.1) and found["radius_m"] == 40.0
    far = osm_snap.search(*at(40, 300), 15.0, cache_dir=None, local=data)             # à 30 m : candidat, pas retenu d'office
    assert [c["element"] for c in far["candidates"]] == ["node/101"] and far["auto"] is None
    assert osm_snap.search(*at(60, 300), 15.0, cache_dir=None, local=data)["candidates"] == []
    # Une ligne compte dès qu'un de ses segments passe dans le rayon, même si ses points sont loin.
    edge = {"type": "way", "id": 7, "tags": {"amenity": "place_of_worship"},
            "geometry": [{"lat": lat, "lon": lon} for lat, lon in (at(-200, 20), at(200, 20), at(200, 220), at(-200, 220), at(-200, 20))]}
    assert osm_snap._within(edge, *at(0, 0), 25.0) and not osm_snap._within(edge, *at(0, 0), 15.0)


def test_the_town_is_found_in_the_boundaries_of_the_extract(country, tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    here = osm_extract.place(country, *at(60, 320), cache)
    assert (here["country"], here["province"], here["city"], here["commune"]) == (None, "Province du Gué", "Ford Town", "North Quarter")
    assert sorted(here["names"]) == ["4", "6", "8", "9"] and here["names"]["4"] == {"name": "ខេត្ត", "name:fr": "Province du Gué"}
    assert here["source"] == "OpenStreetMap, limites administratives (extrait pays.osm.pbf)"
    # La stèle est dans le trou du village : le niveau 9 ne la contient pas.
    assert sorted(osm_extract.place(country, *at(10, 300), cache)["names"]) == ["4", "6", "8"]
    # Hors de la ville mais dans la province ; puis hors de tout.
    out = osm_extract.place(country, *at(3000, 500), cache)
    assert (out["province"], out["city"], out["commune"]) == ("Province du Gué", "Province du Gué", None)
    assert osm_extract.place(country, *at(8000, 500), cache) is None
    # Gardé par carré d'environ 100 m : la même position ne relit pas l'extrait.
    monkeypatch.setattr(osm_extract, "boundaries", lambda *a: pytest.fail("extrait relu alors que le lieu est dans le cache"))
    assert osm_extract.place(country, *at(60, 320), cache) == here


def test_locate_uses_the_extract_and_asks_nothing_online(country, tmp_path, monkeypatch, capsys):
    import urllib.request
    root = tmp_path / "data"
    folder = root / "workspace" / "generatif" / "stele"
    (folder / "export").mkdir(parents=True)
    (folder / "export" / "model_high.glb").write_bytes(b"glb")
    (folder / "metadata.json").write_text(json.dumps({"method": "génératif", "measured": False}))
    monkeypatch.setenv("CHANTREA_DATA_ROOT", str(root))
    real = chantrea_3d.settings.load

    def load():
        cfg = real()
        cfg["resources"]["min_free_data_disk_gb"] = 0
        cfg["osm"]["extract"] = str(country)
        return cfg

    monkeypatch.setattr(chantrea_3d.settings, "load", load)
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("requête réseau pendant un recalage local"))
    ref = "workspace/generatif/stele"
    lat, lon = at(13, 297)
    assert chantrea_3d.main(["locate", ref, "--at", f"{lat},{lon}", "--osm"]) == 0
    out = capsys.readouterr().out
    assert "extrait local pays.osm.pbf, données du 2026-11-12 ; aucune requête" in out and "limites administratives de l'extrait local" in out
    assert "Ford Town, Province du Gué" in out and "monument" in out
    card = json.loads((folder / "metadata.json").read_text())
    assert card["location"]["osm"]["local"] and card["location"]["source_kind"] == "manual"     # position saisie : elle reste
    assert card["place"]["city"] == "Ford Town" and card["place"]["commune"] == "North Quarter"
    assert chantrea_3d.main(["locate", ref, "--pick", "node/101"]) == 0
    card = json.loads((folder / "metadata.json").read_text())
    assert card["location"]["source_kind"] == "osm" and card["name"] == "Stèle du gué"
    assert (card["location"]["lat"], card["location"]["lon"]) == pytest.approx(at(10, 300), abs=1e-6)

    # Hors de l'emprise de l'extrait, ou avec --overpass : la recherche en ligne reprend (ici refusée, donc arrêt).
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("pas de réseau")))
    far = at(20000, 300)
    assert chantrea_3d.main(["locate", ref, "--at", f"{far[0]},{far[1]}", "--osm"]) == 2
    out = capsys.readouterr().out
    assert "hors de l'extrait pays.osm.pbf" in out and "OpenStreetMap injoignable" in out
    assert chantrea_3d.main(["locate", ref, "--at", f"{lat},{lon}", "--osm", "--overpass"]) == 2
    assert "OpenStreetMap injoignable" in capsys.readouterr().out
