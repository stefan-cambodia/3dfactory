"""Remplaçant de torchmcubes : géométrie et orientation, à travers le code de TripoSR lui-même.

Lancé avec l'environnement génératif : .venv-gen/bin/python -m pytest tests/test_image_to_3d.py
"""
import sys
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "processing" / "image_to_3d" / "shims"))
sys.path.insert(0, str(ROOT / "third_party" / "TripoSR"))


def test_sphere_through_triposr_helper():
    import numpy as np
    import trimesh
    from tsr.models.isosurface import MarchingCubeHelper

    res = 64
    helper = MarchingCubeHelper(res)
    g = helper.grid_vertices                                    # points de la grille dans [0, 1]
    # Densité « intérieure positive » décentrée, comme TripoSR : level = -(densité - seuil).
    centre = torch.tensor([0.55, 0.45, 0.5])
    density = 0.3 - (g - centre).norm(dim=1)
    v, f = helper(-(density - 0.0))
    v, f = v.numpy(), f.numpy()
    r = np.linalg.norm(v - centre.numpy(), axis=1)
    assert abs(r.mean() - 0.3) < 0.01                          # bonne surface, bon centre (axes justes)
    mesh = trimesh.Trimesh(v, f, process=False)
    outward = ((mesh.face_normals * (mesh.triangles_center - centre.numpy())).sum(1) > 0).mean()
    assert outward > 0.99                                       # faces orientées vers l'extérieur
