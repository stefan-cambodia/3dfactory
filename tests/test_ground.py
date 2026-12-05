"""Détourage du sol sur une scène connue : sol bruité, boîte posée dessus, petit débris à côté."""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from processing.segmentation.ground import (cut_below_plane, face_components, fit_ground_plane,  # noqa: E402
                                            isolate_object)


def _grid(size=6.0, n=60, noise=0.002, seed=0):
    xs = np.linspace(-size / 2, size / 2, n)
    gx, gy = np.meshgrid(xs, xs)
    rng = np.random.default_rng(seed)
    v = np.column_stack([gx.ravel(), gy.ravel(), rng.normal(0, noise, gx.size)])
    f = []
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j, (i + 1) * n + j + 1
            f += [[a, b, d], [a, d, c]]
    return v, np.array(f)


def _scene(tilt_deg=0.0):
    gv, gf = _grid()
    box = trimesh.creation.box(extents=(1.0, 1.0, 1.0)).subdivide().subdivide().subdivide()
    bv = np.asarray(box.vertices) + [0.0, 0.0, 0.5]          # posée sur le sol
    junk = trimesh.creation.box(extents=(0.05, 0.05, 0.05))
    jv = np.asarray(junk.vertices) + [2.0, 2.0, 0.6]          # débris en l'air
    v = np.vstack([gv, bv, jv])
    f = np.vstack([gf, np.asarray(box.faces) + len(gv), np.asarray(junk.faces) + len(gv) + len(bv)])
    t = np.radians(tilt_deg)
    rot = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    return v @ rot.T, f, rot


def test_fit_ground_plane_tilted():
    v, f, rot = _scene(tilt_deg=8.0)
    up_cam = np.array([0.0, 0.0, 1.0])                         # verticale approximative, 8° d'erreur
    focus = rot @ np.array([0.0, 0.0, 0.5])
    plane = fit_ground_plane(v, up_cam, focus, tolerance=0.01)
    assert plane["found"]
    true_n = rot @ np.array([0.0, 0.0, 1.0])
    assert np.degrees(np.arccos(plane["normal"] @ true_n)) < 0.5
    assert abs(plane["offset"]) < 0.005
    assert plane["inlier_rms"] < 0.004


def test_cut_is_clean_and_keeps_orientation():
    box = trimesh.creation.box(extents=(1.0, 1.0, 1.0)).subdivide()
    v, f = cut_below_plane(np.asarray(box.vertices), np.asarray(box.faces), np.array([0, 0, 1.0]), -0.2)
    assert v[:, 2].min() >= -0.2 - 1e-12
    cut = trimesh.Trimesh(v, f, process=False)
    # Bord ouvert : une seule boucle, à la hauteur de coupe, et aucune arête bordée par plus de deux faces.
    edges = np.sort(cut.edges, axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    assert counts.max() == 2
    boundary = np.unique(edges, axis=0)[counts == 1]
    assert np.allclose(v[boundary.ravel(), 2], -0.2)
    # Orientation conservée : normales toujours vers l'extérieur.
    centres = v[f].mean(axis=1)
    assert ((cut.face_normals * centres).sum(axis=1) > 0).all()


def test_face_components():
    a = trimesh.creation.box()
    b = trimesh.creation.box()
    v = np.vstack([a.vertices, np.asarray(b.vertices) + 5])
    f = np.vstack([a.faces, np.asarray(b.faces) + len(a.vertices)])
    labels = face_components(len(v), f)
    assert len(np.unique(labels)) == 2
    assert len(np.unique(labels[:12])) == 1 and len(np.unique(labels[12:])) == 1


def test_isolate_object_keeps_box_only():
    v, f, _ = _scene()
    plane = fit_ground_plane(v, np.array([0.0, 0.0, 1.0]), np.array([0.0, 0.0, 0.5]), tolerance=0.01)
    v2, f2, info = isolate_object(v, f, plane["normal"], plane["offset"], np.array([0.0, 0.0, 0.5]), margin=0.01)
    assert info["kept_parts"] == 1
    lo, hi = v2.min(axis=0), v2.max(axis=0)
    assert np.allclose(lo[:2], [-0.5, -0.5], atol=1e-9) and np.allclose(hi, [0.5, 0.5, 1.0], atol=1e-9)
    assert abs(lo[2] - (plane["offset"] + 0.01)) < 0.006


def test_ply_roundtrip(tmp_path):
    from processing.segmentation.ground import _read_ply, _write_ply

    box = trimesh.creation.box()
    v, f = np.asarray(box.vertices), np.asarray(box.faces)
    _write_ply(tmp_path / "m.ply", v, f)
    v2, f2 = _read_ply(tmp_path / "m.ply")
    assert np.allclose(v2, v, atol=1e-6) and (f2 == f).all()


def test_big_scenery_outside_the_camera_ring_is_dropped():
    """Premier vrai objet (scooter, 5/12) : un mur du décor, aussi gros que l'objet, était gardé."""
    v, f, _ = _scene()
    wall = trimesh.creation.box(extents=(0.3, 3.0, 2.0)).subdivide().subdivide().subdivide()
    wv = np.asarray(wall.vertices) + [2.6, 0.0, 1.0]           # posé sur le sol, loin de l'objet
    v = np.vstack([v, wv])
    f = np.vstack([f, np.asarray(wall.faces) + len(v) - len(wv)])
    plane = fit_ground_plane(v, np.array([0.0, 0.0, 1.0]), np.array([0.0, 0.0, 0.5]), tolerance=0.01)
    focus = np.array([0.0, 0.0, 0.5])
    _, _, info = isolate_object(v, f, plane["normal"], plane["offset"], focus, margin=0.01)
    assert info["kept_parts"] == 2                              # sans cercle : le mur reste
    v2, _, info = isolate_object(v, f, plane["normal"], plane["offset"], focus, margin=0.01, ring=2.0)
    assert info["kept_parts"] == 1 and info["dropped_outside_ring"] == 1 and v2[:, 0].max() <= 0.5 + 1e-9
