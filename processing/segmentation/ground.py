"""Détourage : retirer le sol sous l'objet et garder l'objet visé par les caméras.

Appliqué au maillage brut d'OpenMVS (scene_mesh.ply), avant la texture : l'atlas ne sert alors qu'à l'objet.

1. Point visé : intersection, au sens des moindres carrés, des axes optiques des caméras.
2. Plan du sol : RANSAC sur les sommets, limité aux plans à moins de `max_tilt_deg` de la verticale
   estimée par les caméras et situés sous le point visé ; ajusté ensuite sur ses inliers.
3. Coupe le long du plan relevé d'une marge (triangles coupés proprement, sommets partagés).
4. Garde le morceau le plus proche du point visé, et les morceaux d'au moins `min_part_ratio` de sa taille.

Tout est en numpy : ni scipy ni graphe externe.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np


# --- Caméras ---------------------------------------------------------------------------------

def camera_focus(sparse_model: Path) -> dict:
    """Point que les caméras regardent, et verticale moyenne des caméras, dans le repère de la reconstruction."""
    import pycolmap

    rec = pycolmap.Reconstruction(Path(sparse_model))
    centres, axes, ups = [], [], []
    for img in rec.images.values():
        if not img.has_pose:
            continue
        world_from_cam = img.cam_from_world().inverse()
        rot = world_from_cam.rotation.matrix()
        centres.append(world_from_cam.translation)
        axes.append(rot @ np.array([0.0, 0.0, 1.0]))
        ups.append(rot @ np.array([0.0, -1.0, 0.0]))
    centres, axes = np.array(centres), np.array(axes)
    a = np.zeros((3, 3))
    b = np.zeros(3)
    for c, d in zip(centres, axes):
        m = np.eye(3) - np.outer(d, d)
        a += m
        b += m @ c
    focus = np.linalg.solve(a, b)
    up = np.mean(ups, axis=0)
    up /= np.linalg.norm(up)
    miss = [float(np.linalg.norm((np.eye(3) - np.outer(d, d)) @ (focus - c))) for c, d in zip(centres, axes)]
    return {"focus": focus, "up": up, "cameras": len(centres),
            "camera_ring_min": float(horizontal_distance(centres, focus, up).min()),
            "camera_distance_median": float(np.median(np.linalg.norm(centres - focus, axis=1))),
            "axis_miss_median": float(np.median(miss))}


# --- Plan du sol ------------------------------------------------------------------------------

def fit_ground_plane(vertices: np.ndarray, up: np.ndarray, focus: np.ndarray, *, tolerance: float,
                     max_tilt_deg: float = 25.0, iterations: int = 600, sample: int = 60000,
                     min_inlier_fraction: float = 0.05, seed: int = 0) -> dict:
    """Plan n·x = d (n orienté vers le haut) qui porte le plus de sommets, sous le point visé."""
    rng = np.random.default_rng(seed)
    v = vertices if len(vertices) <= sample else vertices[rng.choice(len(vertices), sample, replace=False)]
    cos_tilt = np.cos(np.radians(max_tilt_deg))
    best = (0, None, None)
    for _ in range(iterations):
        p = v[rng.choice(len(v), 3, replace=False)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        norm = np.linalg.norm(n)
        if norm < 1e-12:
            continue
        n /= norm
        if n @ up < 0:
            n = -n
        if n @ up < cos_tilt:
            continue
        d = n @ p[0]
        if n @ focus - d <= 0:          # le sol doit être sous le point visé
            continue
        count = int((np.abs(v @ n - d) < tolerance).sum())
        if count > best[0]:
            best = (count, n, d)
    count, n, d = best
    if n is None or count < min_inlier_fraction * len(v):
        return {"found": False, "inlier_fraction": round(count / max(len(v), 1), 4)}
    # Ajustement aux moindres carrés sur les inliers (deux passes).
    for _ in range(2):
        inl = v[np.abs(v @ n - d) < tolerance]
        centre = inl.mean(axis=0)
        _, _, vt = np.linalg.svd(inl - centre, full_matrices=False)
        n = vt[-1] if vt[-1] @ up > 0 else -vt[-1]
        d = n @ centre
    resid = inl @ n - d
    return {"found": True, "normal": n, "offset": float(d), "inliers": int(len(inl)),
            "inlier_fraction": round(len(inl) / len(v), 4), "inlier_rms": float(np.sqrt((resid ** 2).mean())),
            "tilt_from_camera_up_deg": float(np.degrees(np.arccos(np.clip(n @ up, -1, 1))))}


# --- Coupe et morceaux ------------------------------------------------------------------------

def cut_below_plane(vertices: np.ndarray, faces: np.ndarray, normal: np.ndarray, offset: float):
    """Garde la partie du maillage où n·x >= offset. Les triangles à cheval sont coupés le long du plan ;
    un nouveau sommet par arête coupée, partagé par les deux triangles qui la bordent."""
    s = vertices @ normal - offset
    above = s >= 0
    fa = above[faces]
    n_above = fa.sum(axis=1)
    keep = faces[n_above == 3]
    mixed = faces[(n_above == 1) | (n_above == 2)]
    new_vertices = [vertices]
    edge_vertex: dict[tuple[int, int], int] = {}
    next_id = len(vertices)

    def on_edge(i, j):
        nonlocal next_id
        key = (i, j) if i < j else (j, i)
        if key not in edge_vertex:
            t = s[i] / (s[i] - s[j])
            new_vertices.append((vertices[i] + t * (vertices[j] - vertices[i]))[None, :])
            edge_vertex[key] = next_id
            next_id += 1
        return edge_vertex[key]

    out = [keep]
    for f in mixed:
        up_flags = above[f]
        # Faire tourner le triangle (en gardant son orientation) pour que le sommet isolé soit en premier.
        lone = int(np.nonzero(up_flags != (up_flags.sum() == 2))[0][0]) if up_flags.sum() != 0 else 0
        a, b, c = f[lone], f[(lone + 1) % 3], f[(lone + 2) % 3]
        ab, ac = on_edge(a, b), on_edge(a, c)
        if above[a]:                       # un sommet au-dessus : un petit triangle
            out.append(np.array([[a, ab, ac]]))
        else:                              # deux sommets au-dessus : un quadrilatère, deux triangles
            out.append(np.array([[ab, b, c], [ab, c, ac]]))
    all_v = np.vstack(new_vertices)
    all_f = np.vstack(out) if out else np.zeros((0, 3), dtype=np.int64)
    used = np.unique(all_f)
    remap = np.full(len(all_v), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    return all_v[used], remap[all_f]


def face_components(n_vertices: int, faces: np.ndarray) -> np.ndarray:
    """Numéro de morceau de chaque face (faces reliées par un sommet commun). Union-find vectorisé."""
    parent = np.arange(n_vertices)
    a = faces[:, 0]
    for col in (1, 2):
        b = faces[:, col]
        while True:
            ra, rb = parent[a], parent[b]
            while True:                    # compression complète des chemins
                ra2, rb2 = parent[ra], parent[rb]
                if np.array_equal(ra2, ra) and np.array_equal(rb2, rb):
                    break
                ra, rb = ra2, rb2
            diff = ra != rb
            if not diff.any():
                break
            lo, hi = np.minimum(ra[diff], rb[diff]), np.maximum(ra[diff], rb[diff])
            np.minimum.at(parent, hi, lo)
    root = parent.copy()
    while True:
        nxt = root[root]
        if np.array_equal(nxt, root):
            break
        root = nxt
    _, labels = np.unique(root[faces[:, 0]], return_inverse=True)
    return labels


def horizontal_distance(points: np.ndarray, focus: np.ndarray, up: np.ndarray) -> np.ndarray:
    """Distance à l'axe vertical qui passe par `focus`."""
    d = np.asarray(points, float) - focus
    return np.linalg.norm(d - np.outer(d @ up, up), axis=1)


def isolate_object(vertices: np.ndarray, faces: np.ndarray, normal, offset: float, focus: np.ndarray,
                   *, margin: float, min_part_ratio: float = 0.02, ring: float | None = None):
    """Coupe sous le plan relevé de `margin`, puis garde le morceau visé et les morceaux assez gros.

    `ring` : un morceau dont la distance médiane à l'axe vertical du point visé dépasse `ring` est écarté, quelle
    que soit sa taille. Les photos tournent autour de l'objet : ce qui est au-delà est le décor (arbres, murs,
    premier vrai objet, un scooter dans une cour, le 2026-12-05 : 550 000 faces de décor gardées sans cette règle).
    """
    v, f = cut_below_plane(vertices, faces, np.asarray(normal, float), offset + margin)
    if len(f) == 0:
        return v, f, {"parts": 0, "kept_parts": 0}
    labels = face_components(len(v), f)
    sizes = np.bincount(labels)
    nearest_vertex = int(np.argmin(np.linalg.norm(v - focus, axis=1)))
    main = labels[np.nonzero((f == nearest_vertex).any(axis=1))[0][0]]
    keep_labels = np.nonzero(sizes >= max(1, min_part_ratio * sizes[main]))[0]
    dropped_outside = 0
    if ring is not None:
        hd = horizontal_distance(v, focus, np.asarray(normal, float))
        inside = []
        for label in keep_labels:
            idx = np.unique(f[labels == label])
            if np.median(hd[idx]) <= ring:
                inside.append(label)
        dropped_outside = len(keep_labels) - len(inside)
        keep_labels = np.asarray(inside, dtype=np.int64)
    keep_labels = np.union1d(keep_labels, [main])
    f2 = f[np.isin(labels, keep_labels)]
    used = np.unique(f2)
    remap = np.full(len(v), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    return v[used], remap[f2], {"parts": int(len(sizes)), "kept_parts": int(len(keep_labels)),
                                "main_part_faces": int(sizes[main]), "dropped_outside_ring": dropped_outside}


def median_edge(vertices: np.ndarray, faces: np.ndarray, sample: int = 100000) -> float:
    f = faces[:sample]
    e = np.linalg.norm(vertices[f[:, 0]] - vertices[f[:, 1]], axis=1)
    return float(np.median(e))


# --- Fichier à fichier ------------------------------------------------------------------------

def _read_ply(path: Path):
    import trimesh

    m = trimesh.load(path, process=False, force="mesh")
    return np.asarray(m.vertices, dtype=np.float64), np.asarray(m.faces, dtype=np.int64)


def _write_ply(path: Path, vertices: np.ndarray, faces: np.ndarray) -> None:
    """PLY binaire minimal (sommets float, faces), lisible par OpenMVS."""
    header = ("ply\nformat binary_little_endian 1.0\ncomment Chantrea 3D Factory, ground removal\n"
              f"element vertex {len(vertices)}\nproperty float x\nproperty float y\nproperty float z\n"
              f"element face {len(faces)}\nproperty list uchar int vertex_indices\nend_header\n")
    face_rec = np.zeros(len(faces), dtype=[("n", "u1"), ("i", "<i4", 3)])
    face_rec["n"] = 3
    face_rec["i"] = faces
    with open(path, "wb") as fh:
        fh.write(header.encode("ascii"))
        fh.write(vertices.astype("<f4").tobytes())
        fh.write(face_rec.tobytes())


def remove_ground(mesh_in: Path, mesh_out: Path, sparse_model: Path, *, margin_edges: float = 3.0,
                  tolerance_edges: float = 2.0, max_tilt_deg: float = 25.0, ring_ratio: float = 0.75) -> dict:
    """Détoure `mesh_in` et écrit `mesh_out`. Renvoie le plan, le point visé et les chiffres."""
    v, f = _read_ply(Path(mesh_in))
    cam = camera_focus(Path(sparse_model))
    edge = median_edge(v, f)
    plane = fit_ground_plane(v, cam["up"], cam["focus"], tolerance=tolerance_edges * edge, max_tilt_deg=max_tilt_deg)
    report = {"input_faces": int(len(f)), "median_edge": round(edge, 6),
              "focus": [round(float(x), 6) for x in cam["focus"]],
              "camera_up": [round(float(x), 6) for x in cam["up"]],
              "axis_miss_median": round(cam["axis_miss_median"], 6), "plane": {},
              "ring": round(ring_ratio * cam["camera_ring_min"], 6)}
    ring = ring_ratio * cam["camera_ring_min"]
    if plane["found"]:
        margin = max(margin_edges * edge, 3.0 * plane["inlier_rms"])
        v2, f2, parts = isolate_object(v, f, plane["normal"], plane["offset"], cam["focus"], margin=margin, ring=ring)
        report["plane"] = {"found": True, "normal": [round(float(x), 6) for x in plane["normal"]],
                           "offset": round(plane["offset"], 6), "inlier_fraction": plane["inlier_fraction"],
                           "inlier_rms": round(plane["inlier_rms"], 6), "margin": round(margin, 6),
                           "tilt_from_camera_up_deg": round(plane["tilt_from_camera_up_deg"], 3)}
    else:
        # Pas de sol net : on ne coupe rien, on garde seulement le morceau visé.
        v2, f2, parts = isolate_object(v, f, -cam["up"], -np.inf, cam["focus"], margin=0.0, ring=ring)
        report["plane"] = {"found": False, "inlier_fraction": plane["inlier_fraction"]}
    report.update(parts)
    report["output_faces"] = int(len(f2))
    _write_ply(Path(mesh_out), v2, f2)
    return report
