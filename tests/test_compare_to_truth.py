"""Contrôle des distances exactes de tools/compare_to_truth.py sur un cube, où la réponse est analytique."""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from compare_to_truth import Surface, _umeyama  # noqa: E402


def _box_signed_distance(p, half):
    q = np.abs(p) - half
    outside = np.linalg.norm(np.maximum(q, 0), axis=1)
    inside = np.minimum(q.max(axis=1), 0)
    return outside + inside


def test_signed_distance_box():
    box = trimesh.creation.box(extents=(2.0, 1.0, 0.5))
    rng = np.random.default_rng(0)
    p = rng.uniform(-2, 2, size=(5000, 3))
    d = Surface(np.asarray(box.vertices, float), np.asarray(box.faces)).signed_distance(p, chunk=777)
    ref = _box_signed_distance(p, np.array([1.0, 0.5, 0.25]))
    assert np.abs(np.abs(d) - np.abs(ref)).max() < 1e-9
    far = np.abs(ref) > 1e-6
    assert (np.sign(d[far]) == np.sign(ref[far])).all()


def test_signed_distance_fine_sphere():
    """Maillage fin : le bon triangle doit figurer parmi les candidats de l'arbre."""
    sphere = trimesh.creation.icosphere(subdivisions=5, radius=1.0)
    rng = np.random.default_rng(1)
    p = rng.normal(size=(3000, 3))
    p *= (rng.uniform(0.5, 1.5, size=3000) / np.linalg.norm(p, axis=1))[:, None]

    # Une icosphère est inscrite dans la sphère : écart borné par la flèche des facettes (< 2 mm ici).
    surf = Surface(np.asarray(sphere.vertices, float), np.asarray(sphere.faces))
    d = surf.signed_distance(p)
    assert np.abs(d - (np.linalg.norm(p, axis=1) - 1.0)).max() < 2e-3
    # Et identique au calcul exhaustif sur tous les triangles.
    some = p[:200]
    full = np.array([surf._best(some[i:i + 1], np.arange(len(surf.tri))[None, :])[0] for i in range(len(some))])
    assert np.abs(d[:200] - full).max() < 1e-12


def test_umeyama_recovers_similarity():
    rng = np.random.default_rng(2)
    src = rng.normal(size=(24, 3))
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    r = q * np.sign(np.linalg.det(q))
    dst = 3.7 * (r @ src.T).T + np.array([1.0, -2.0, 0.5])
    s, r2, t = _umeyama(src, dst)
    assert abs(s - 3.7) < 1e-9 and np.allclose(r2, r) and np.allclose(t, [1.0, -2.0, 0.5])


def test_upright_alignment_recovers_yaw_and_scale():
    """Recalage « debout » des modèles générés : un nuage tourné de 70° autour de Z, mis à l'échelle 0,4 et
    déplacé, est ramené sur l'original."""
    import compare_generated_to_truth as cg

    rng = np.random.default_rng(0)
    truth = rng.normal(size=(3000, 3)) * np.array([2.0, 1.0, 0.6])     # anisotrope : yaw identifiable
    r = cg._yaw(70.0)
    gen = (0.4 * (r @ truth.T)).T + np.array([5.0, -2.0, 1.0])
    s, r_est, t, err, _ = cg.align_to_truth(gen, truth, upright=True, iterations=30, starts=8)
    assert abs(s - 2.5) < 0.01
    assert abs(r_est[2, 2] - 1.0) < 1e-9
    assert err < 1e-3
