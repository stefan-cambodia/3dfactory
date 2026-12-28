"""Lire un extrait local d'OpenStreetMap (fichier .osm.pbf), sans réseau.

Le recalage d'un objet (processing/osm_snap.py) interroge le service Overpass : une requête par objet, avec sa
position approchée. Pour repérer ce qui borde un trajet entier (processing/route_scout.py), il faudrait envoyer
le trajet : on lit à la place un extrait déjà présent sur la machine (`osm.extract` dans config/settings.yaml,
par exemple celui d'un pays chez Geofabrik). Rien ne sort de la machine.

On n'en tire que ce qu'un objet modélisé peut être (les sortes de `osm_snap.KINDS`) : points et lignes fermées
(le centre d'un rond-point, le contour d'une pagode). Les relations sont laissées de côté. Le résultat a la
forme d'une réponse d'Overpass (`{"elements": [...]}`), pour que `osm_snap.candidates` s'en serve tel quel ; il
est gardé dans cache/osm/ sur le disque de données, et refait si le fichier change.

Format : https://wiki.openstreetmap.org/wiki/PBF_Format. Seuls les blocs compressés par zlib sont lus (c'est ce
qu'écrivent Geofabrik et osmium par défaut). Données © OpenStreetMap contributors, licence ODbL.
"""
from __future__ import annotations

import hashlib
import json
import struct
import time
import zlib
from pathlib import Path

import numpy as np

from processing import osm_snap


def _fields(buf):
    """Champs d'un message protobuf : (numéro, type, valeur). Type 0 : un entier ; type 2 : une tranche d'octets."""
    i, n = 0, len(buf)
    while i < n:
        key = shift = 0
        while True:
            b = buf[i]
            i += 1
            key |= (b & 0x7F) << shift
            if b < 0x80:
                break
            shift += 7
        wire = key & 7
        if wire == 0:
            value = shift = 0
            while True:
                b = buf[i]
                i += 1
                value |= (b & 0x7F) << shift
                if b < 0x80:
                    break
                shift += 7
            yield key >> 3, 0, value
        elif wire == 2:
            size = shift = 0
            while True:
                b = buf[i]
                i += 1
                size |= (b & 0x7F) << shift
                if b < 0x80:
                    break
                shift += 7
            yield key >> 3, 2, buf[i:i + size]
            i += size
        elif wire in (1, 5):                      # nombres à taille fixe : aucun dans ce qu'on lit
            i += 8 if wire == 1 else 4
        else:
            raise ValueError(f"fichier .osm.pbf illisible (type de champ {wire})")


def _varints(buf) -> np.ndarray:
    """Tous les entiers d'une suite compacte (« packed »), d'un coup."""
    b = np.frombuffer(buf, np.uint8)
    if not b.size:
        return np.empty(0, np.uint64)
    ends = np.flatnonzero(b < 0x80)
    starts = np.empty_like(ends)
    starts[0] = 0
    starts[1:] = ends[:-1] + 1
    sizes = ends - starts + 1
    out = np.zeros(ends.size, np.uint64)
    for k in range(int(sizes.max())):
        m = sizes > k
        out[m] |= (b[starts[m] + k].astype(np.uint64) & np.uint64(0x7F)) << np.uint64(7 * k)
    return out


def _packed(buf) -> list[int]:
    """Les entiers d'une courte suite compacte (étiquettes d'une ligne) : plus vite fait à la main."""
    out, value, shift = [], 0, 0
    for b in buf:
        value |= (b & 0x7F) << shift
        if b < 0x80:
            out.append(value)
            value = shift = 0
        else:
            shift += 7
    return out


def _signed(u: np.ndarray) -> np.ndarray:
    """Entiers « zigzag » (sint64) : 0, -1, 1, -2…"""
    return (u >> np.uint64(1)).astype(np.int64) ^ -(u & np.uint64(1)).astype(np.int64)


def _int64(v: int) -> int:
    return v - (1 << 64) if v >= 1 << 63 else v


def blocks(path: Path):
    """Les blocs du fichier, décompressés : ("OSMHeader" ou "OSMData", octets)."""
    with open(path, "rb") as f:
        while True:
            head = f.read(4)
            if len(head) < 4:
                return
            kind, size = "", 0
            for num, _, v in _fields(f.read(struct.unpack(">I", head)[0])):
                if num == 1:
                    kind = bytes(v).decode()
                elif num == 3:
                    size = v
            raw = None
            for num, _, v in _fields(memoryview(f.read(size))):
                if num == 1:
                    raw = bytes(v)
                elif num == 3:
                    raw = zlib.decompress(v)
                elif num in (4, 5, 6, 7):
                    raise ValueError(f"{Path(path).name} : compression non lue (lzma, lz4 ou zstd), seul zlib l'est")
            if raw is not None:
                yield kind, raw


def _header(raw: bytes) -> tuple[int | None, dict | None]:
    """Date des données (secondes) et emprise de l'extrait, lues dans son en-tête ; None si elles n'y sont pas."""
    stamp, bbox = None, None
    for num, wire, v in _fields(memoryview(raw)):
        if num == 32 and wire == 0:
            stamp = v
        elif num == 1 and wire == 2:
            edge = {n: _signed(np.array([x], np.uint64)).item() * 1e-9 for n, w, x in _fields(v) if w == 0}
            if len(edge) == 4:
                bbox = {"west": round(edge[1], 6), "east": round(edge[2], 6), "north": round(edge[3], 6), "south": round(edge[4], 6)}
    return stamp, bbox


def covers(extract: dict | None, lat: float, lon: float) -> bool:
    """La position est-elle dans l'emprise de l'extrait ? Sans emprise connue, on ne peut pas le dire : oui."""
    box = (extract or {}).get("bbox")
    return not box or (box["south"] <= lat <= box["north"] and box["west"] <= lon <= box["east"])


def _block(raw: bytes) -> tuple[list[bytes], list, int, int, int]:
    strings, groups, granularity, lat0, lon0 = [], [], 100, 0, 0
    for num, _, v in _fields(memoryview(raw)):
        if num == 1:
            strings = [bytes(s) for n, _, s in _fields(v) if n == 1]
        elif num == 2:
            groups.append(v)
        elif num == 17:
            granularity = v
        elif num == 19:
            lat0 = _int64(v)
        elif num == 20:
            lon0 = _int64(v)
    return strings, groups, granularity, lat0, lon0


def _wanted(strings: list[bytes], kinds) -> set[tuple[int, int]]:
    """Couples (clé, valeur) cherchés, en numéros de la table de chaînes du bloc."""
    where = {s: i for i, s in enumerate(strings)}
    return {(where[k.encode()], where[v.encode()]) for k, v, _ in kinds
            if k.encode() in where and v.encode() in where}


def _tags(strings: list[bytes], keys, vals) -> dict:
    return {strings[k].decode("utf-8", "replace"): strings[v].decode("utf-8", "replace") for k, v in zip(keys, vals)}


def read(path: Path, kinds=osm_snap.KINDS) -> dict:
    """Points et lignes de l'extrait qui portent une des étiquettes de `kinds`, en forme de réponse d'Overpass."""
    path = Path(path)
    stamp, bbox = None, None
    ways, needed = [], set()
    # Premier passage : les lignes (elles donnent la liste des points dont il faudra la position).
    for kind, raw in blocks(path):
        if kind == "OSMHeader":
            stamp, bbox = _header(raw)
            continue
        strings, groups, *_ = _block(raw)
        pairs = _wanted(strings, kinds)
        if not pairs:
            continue
        keys_wanted = {k for k, _ in pairs}
        for group in groups:
            for num, _, way in _fields(group):
                if num != 3:
                    continue
                wid, keys, vals, refs = 0, b"", b"", b""
                for n, _, v in _fields(way):
                    if n == 1:
                        wid = v
                    elif n == 2:
                        keys = v
                    elif n == 3:
                        vals = v
                    elif n == 8:
                        refs = v
                k = _packed(keys)
                if keys_wanted.isdisjoint(k):
                    continue
                v = _packed(vals)
                if pairs.isdisjoint(zip(k, v)):
                    continue
                nodes = np.cumsum(_signed(_varints(refs))).tolist()
                ways.append({"type": "way", "id": wid, "tags": _tags(strings, k, v), "nodes": nodes})
                needed.update(nodes)
    need = np.array(sorted(needed), np.int64)
    where: dict[int, tuple[float, float]] = {}
    elements = []
    # Second passage : les points, ceux qui portent une étiquette cherchée et ceux des lignes retenues.
    for kind, raw in blocks(path):
        if kind != "OSMData":
            continue
        strings, groups, granularity, lat0, lon0 = _block(raw)
        pairs = _wanted(strings, kinds)
        keys_wanted = np.array(sorted({k for k, _ in pairs}), np.uint64)
        for group in groups:
            for num, _, part in _fields(group):
                if num == 1:                                   # point écrit seul (rare : les fichiers les groupent)
                    nid, keys, vals, lat, lon = 0, b"", b"", 0, 0
                    for n, _, v in _fields(part):
                        if n == 1:
                            nid = _signed(np.array([v], np.uint64)).item()
                        elif n == 2:
                            keys = v
                        elif n == 3:
                            vals = v
                        elif n == 8:
                            lat = _signed(np.array([v], np.uint64)).item()
                        elif n == 9:
                            lon = _signed(np.array([v], np.uint64)).item()
                    here = (1e-9 * (lat0 + granularity * lat), 1e-9 * (lon0 + granularity * lon))
                    k, v = _packed(keys), _packed(vals)
                    if nid in needed:
                        where[nid] = here
                    if not pairs.isdisjoint(zip(k, v)):
                        elements.append({"type": "node", "id": nid, "lat": round(here[0], 7), "lon": round(here[1], 7),
                                         "tags": _tags(strings, k, v)})
                elif num == 2:                                 # points groupés (« dense »)
                    ids = lats = lons = kv = None
                    for n, _, v in _fields(part):
                        if n == 1:
                            ids = np.cumsum(_signed(_varints(v)))
                        elif n == 8:
                            lats = v
                        elif n == 9:
                            lons = v
                        elif n == 10:
                            kv = v
                    if ids is None or not ids.size:
                        continue
                    picked: dict[int, dict | None] = {}
                    if need.size:
                        at = np.searchsorted(need, ids)
                        at[at == need.size] = 0
                        for i in np.flatnonzero(need[at] == ids).tolist():
                            picked[i] = None
                    if kv is not None and keys_wanted.size:
                        kv = _varints(kv)
                        ends = np.flatnonzero(kv == 0)           # un zéro ferme la liste de chaque point
                        starts = np.empty_like(ends)
                        if ends.size:
                            starts[0] = 0
                            starts[1:] = ends[:-1] + 1
                        owner = np.cumsum(kv == 0) - (kv == 0)
                        owner = np.minimum(owner, max(ends.size - 1, 0))
                        is_key = ((np.arange(kv.size) - starts[owner]) % 2 == 0) & (kv != 0) if ends.size else kv != 0
                        for i in np.unique(owner[is_key & np.isin(kv, keys_wanted)]).tolist():
                            flat = kv[starts[i]:ends[i]].tolist()
                            k, v = flat[0::2], flat[1::2]
                            if not pairs.isdisjoint(zip(k, v)):
                                picked[i] = _tags(strings, k, v)
                    if not picked:
                        continue
                    lats = np.cumsum(_signed(_varints(lats)))
                    lons = np.cumsum(_signed(_varints(lons)))
                    for i, tags in picked.items():
                        nid = int(ids[i])
                        here = (1e-9 * (lat0 + granularity * int(lats[i])), 1e-9 * (lon0 + granularity * int(lons[i])))
                        if nid in needed:
                            where[nid] = here
                        if tags is not None:
                            elements.append({"type": "node", "id": nid, "lat": round(here[0], 7),
                                             "lon": round(here[1], 7), "tags": tags})
    incomplete = 0
    for way in ways:
        nodes = way.pop("nodes")
        if any(n not in where for n in nodes) or not nodes:
            incomplete += 1                      # un point de la ligne est hors de l'extrait
            continue
        way["geometry"] = [{"lat": round(where[n][0], 7), "lon": round(where[n][1], 7)} for n in nodes]
        elements.append(way)
    elements.sort(key=lambda e: (osm_snap.TYPE_ORDER[e["type"]], e["id"]))
    return {"elements": elements, "incomplete_ways": incomplete, "attribution": osm_snap.ATTRIBUTION,
            "extract": {"file": path.name, "bytes": path.stat().st_size, "bbox": bbox,
                        "data_date": time.strftime("%Y-%m-%d", time.gmtime(stamp)) if stamp else None}}


def landmarks(path: Path, cache_dir: Path | None = None, kinds=osm_snap.KINDS) -> dict:
    """`read`, gardé dans le cache tant que le fichier (taille, date) et les sortes cherchées ne changent pas."""
    path = Path(path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"extrait OpenStreetMap introuvable : {path}")
    st = path.stat()
    key = hashlib.sha256(f"{path.name}|{st.st_size}|{st.st_mtime_ns}|{list(kinds)}|v2".encode()).hexdigest()[:24]
    cached = Path(cache_dir) / f"extrait-{key}.json" if cache_dir else None
    if cached and cached.is_file():
        return json.loads(cached.read_text(encoding="utf-8"))
    data = read(path, kinds)
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


# ------------------------------------------------------------------------------------- limites administratives
def boundaries(path: Path) -> dict:
    """Les limites administratives de l'extrait : pour chaque relation, ses étiquettes et ses lignes de contour.

    Trois passages : les relations (`boundary=administrative` avec un `admin_level`), leurs lignes, les points
    de ces lignes. Une relation dont une ligne manque (coupée par le bord de l'extrait) est marquée incomplète.
    """
    path = Path(path)
    relations, way_ids = [], set()
    for kind, raw in blocks(path):
        if kind != "OSMData":
            continue
        strings, groups, *_ = _block(raw)
        where = {s: i for i, s in enumerate(strings)}
        if b"boundary" not in where or b"administrative" not in where or b"admin_level" not in where:
            continue
        admin, level = (where[b"boundary"], where[b"administrative"]), where[b"admin_level"]
        for group in groups:
            for num, _, rel in _fields(group):
                if num != 4:
                    continue
                rid, keys, vals, members, types = 0, b"", b"", b"", b""
                for n, _, v in _fields(rel):
                    if n == 1:
                        rid = v
                    elif n == 2:
                        keys = v
                    elif n == 3:
                        vals = v
                    elif n == 9:
                        members = v
                    elif n == 10:
                        types = v
                k, v = _packed(keys), _packed(vals)
                if admin not in zip(k, v) or level not in k:
                    continue
                ids = np.cumsum(_signed(_varints(members))).tolist()
                mine = [i for i, t in zip(ids, _packed(types)) if t == 1]            # 1 : une ligne
                relations.append({"id": rid, "tags": _tags(strings, k, v), "ways": mine})
                way_ids.update(mine)
    wanted_ways = np.array(sorted(way_ids), np.int64)
    way_nodes: dict[int, list[int]] = {}
    node_ids: set[int] = set()
    for kind, raw in blocks(path):
        if kind != "OSMData" or not wanted_ways.size:
            continue
        _, groups, *_ = _block(raw)
        for group in groups:
            for num, _, way in _fields(group):
                if num != 3:
                    continue
                wid = refs = None
                for n, _, v in _fields(way):
                    if n == 1:
                        wid = v
                        if wid not in way_ids:
                            break
                    elif n == 8:
                        refs = v
                if wid in way_ids and refs is not None:
                    way_nodes[wid] = np.cumsum(_signed(_varints(refs))).tolist()
                    node_ids.update(way_nodes[wid])
    need = np.array(sorted(node_ids), np.int64)
    where_node: dict[int, tuple[float, float]] = {}
    for kind, raw in blocks(path):
        if kind != "OSMData" or not need.size:
            continue
        _, groups, granularity, lat0, lon0 = _block(raw)
        for group in groups:
            for num, _, part in _fields(group):
                if num != 2:
                    continue
                ids = lats = lons = None
                for n, _, v in _fields(part):
                    if n == 1:
                        ids = np.cumsum(_signed(_varints(v)))
                    elif n == 8:
                        lats = v
                    elif n == 9:
                        lons = v
                if ids is None or not ids.size:
                    continue
                at = np.searchsorted(need, ids)
                at[at == need.size] = 0
                hit = np.flatnonzero(need[at] == ids)
                if not hit.size:
                    continue
                lats = np.cumsum(_signed(_varints(lats)))
                lons = np.cumsum(_signed(_varints(lons)))
                for i in hit.tolist():
                    where_node[int(ids[i])] = (1e-9 * (lat0 + granularity * int(lats[i])), 1e-9 * (lon0 + granularity * int(lons[i])))
    lines = {wid: np.array([where_node[n] for n in nodes]) for wid, nodes in way_nodes.items()
             if nodes and all(n in where_node for n in nodes)}
    return {"relations": relations, "lines": lines}


def _inside(lat: float, lon: float, lines: list[np.ndarray]) -> bool:
    """La position est-elle dans le contour fait de ces lignes ? Règle pair-impair : un rayon vers l'est coupe
    le contour un nombre impair de fois. Les enclaves (contours intérieurs) se comptent d'elles-mêmes."""
    crossings = 0
    for line in lines:
        a, b = line[:-1], line[1:]
        straddle = (a[:, 0] > lat) != (b[:, 0] > lat)
        if not straddle.any():
            continue
        a, b = a[straddle], b[straddle]
        crossings += int(np.count_nonzero(lon < a[:, 1] + (lat - a[:, 0]) * (b[:, 1] - a[:, 1]) / (b[:, 0] - a[:, 0])))
    return crossings % 2 == 1


def place(path: Path, lat: float, lon: float, cache_dir: Path | None = None) -> dict | None:
    """Pays, province, ville et commune où se trouve (lat, lon), d'après les limites de l'extrait. Sans réseau.

    Même résultat que `osm_snap.place` (qui interroge Overpass), gardé de même par carré d'environ 100 m.
    Environ 10 s la première fois pour une position. None si aucune limite complète ne contient la position.
    """
    path = Path(path).expanduser()
    st = path.stat()
    key = hashlib.sha256(f"{path.name}|{st.st_size}|{st.st_mtime_ns}|lieu|{lat:.3f}|{lon:.3f}".encode()).hexdigest()[:24]
    cached = Path(cache_dir) / f"lieu-{key}.json" if cache_dir else None
    if cached and cached.is_file():
        return json.loads(cached.read_text(encoding="utf-8"))
    data = boundaries(path)
    by_level: dict[str, dict] = {}
    for rel in sorted(data["relations"], key=lambda r: r["id"]):
        level = rel["tags"].get("admin_level")
        if not level or level in by_level or not rel["ways"] or any(w not in data["lines"] for w in rel["ways"]):
            continue                                   # contour incomplet : on ne peut pas dire dedans ou dehors
        if _inside(lat, lon, [data["lines"][w] for w in rel["ways"]]):
            by_level[level] = rel["tags"]
    found = osm_snap.place_from_levels(by_level)
    if found:
        found["source"] = f"OpenStreetMap, limites administratives (extrait {path.name})"
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    return found
