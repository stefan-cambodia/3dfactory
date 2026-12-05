"""Mesure sur une photo située dans la reconstruction : géométrie sur une caméra fabriquée, sans perspective."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pycolmap = pytest.importorskip("pycolmap")
from processing.photogrammetry import photo_in_model as pm  # noqa: E402


def _camera_looking_north(height=1.2, back=8.0, w=1600, h=1200, f=1400.0):
    """Appareil à `height` m du sol, `back` m au sud de l'origine, regardant vers le nord (+y), horizontal."""
    # repère caméra COLMAP : x à droite, y vers le bas, z vers l'avant ; monde : x est, y nord, z haut
    R = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], dtype=float)
    centre = np.array([0.0, -back, height])
    loc = {"camera": {"model": "PINHOLE", "width": w, "height": h, "params": [f, f, w / 2, h / 2]},
           "rotation": R.tolist(), "translation": (-R @ centre).tolist()}

    def frac(p):
        c = R @ (np.asarray(p, float) - centre)
        return [(f * c[0] / c[2] + w / 2) / w, (f * c[1] / c[2] + h / 2) / h]
    return loc, frac


@pytest.mark.parametrize("depth", [-1.5, 0.0, 2.5])
def test_height_is_right_wherever_the_reference_stands(depth):
    """Le scooter devant, à côté ou derrière le monument : même hauteur, là où le rapport de longueurs se tromperait."""
    loc, frac = _camera_looking_north()
    M = np.eye(4)
    foot, top = [0.7, depth, 0.0], [0.7, depth, 1.032]
    assert pm.measure(loc, M, "height", frac(foot), frac(top)) == pytest.approx(1.032, abs=1e-6)
    assert pm.measure(loc, M, "height", frac(top), frac(foot)) == pytest.approx(1.032, abs=1e-6)   # ordre libre
    a, b = [-0.9, depth, 0.0], [0.97, depth + 0.1, 0.0]
    assert pm.measure(loc, M, "ground", frac(a), frac(b)) == pytest.approx(np.hypot(1.87, 0.1), abs=1e-6)


def test_model_frame_with_scale_and_rotation():
    """La matrice de la finition (rotation, échelle, translation) est appliquée aux rayons."""
    loc, frac = _camera_looking_north()
    th = np.radians(30)
    M = np.eye(4)
    M[:3, :3] = 2.0 * np.array([[np.cos(th), -np.sin(th), 0], [np.sin(th), np.cos(th), 0], [0, 0, 1]])
    M[:3, 3] = [0.3, -0.2, 0.0]
    assert pm.measure(loc, M, "height", frac([0.2, 1.0, 0]), frac([0.2, 1.0, 1.0])) == pytest.approx(2.0, abs=1e-6)


def test_point_above_horizon_cannot_be_a_foot():
    loc, frac = _camera_looking_north()
    with pytest.raises(ValueError):
        pm.measure(loc, np.eye(4), "ground", frac([0, 5, 3.0]), frac([1, 5, 0]))


def test_portrait_photo_uses_the_rotated_camera():
    cam = pycolmap.Camera(model="SIMPLE_RADIAL", width=3200, height=2400, params=[2235.0, 1600, 1200, 0.05])
    same, refine = pm._camera_for(cam, (3200, 2400))
    assert not refine and list(same.params) == pytest.approx([2235.0, 1600, 1200, 0.05])
    turned, refine = pm._camera_for(cam, (2400, 3200))
    assert not refine and list(turned.params) == pytest.approx([2235.0, 1200, 1600, 0.05])
    other, refine = pm._camera_for(cam, (1600, 1200))
    assert refine and other.params[0] == pytest.approx(1117.5)


def test_no_reconstruction_no_situation(tmp_path):
    assert pm.situation_problem(tmp_path) == "pas de reconstruction"
