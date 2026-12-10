"""Découpe par boîtes : repères (GLB affiché ↔ reconstruction), règle de découpe, et finition Blender réelle."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from processing.optimization import crop

ROOT = Path(__file__).resolve().parent.parent


def _placed(seed=3):
    """Une pose quelconque, comme celle que la finition écrit : rotation, translation, puis échelle."""
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(q) < 0:
        q[:, 0] *= -1
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = q, rng.normal(size=3)
    return (np.diag([2.5, 2.5, 2.5, 1.0]) @ m).tolist()


def test_box_survives_the_trip_through_the_reconstruction_frame():
    vfr = crop.view_from_reconstruction(_placed())
    box = {"mode": "remove", "min": [-0.4, 0.0, -1.2], "max": [0.6, 1.8, 0.3]}
    back = crop.to_view(crop.to_stored(box, vfr), vfr)
    assert back["mode"] == "remove"
    assert np.allclose(back["min"], box["min"], atol=1e-6) and np.allclose(back["max"], box["max"], atol=1e-6)


def test_box_follows_a_new_scale():
    """Une boîte tracée à une échelle suit le modèle quand la finition suivante en change : elle grandit avec lui."""
    p1 = np.array(_placed())
    p2 = np.diag([2.0, 2.0, 2.0, 1.0]) @ p1
    box = {"mode": "keep", "min": [-1.0, 0.0, -1.0], "max": [1.0, 2.0, 1.0]}
    stored = crop.to_stored(box, crop.view_from_reconstruction(p1.tolist()))
    again = crop.to_view(stored, crop.view_from_reconstruction(p2.tolist()))
    assert np.allclose(again["min"], [-2, 0, -2], atol=1e-6) and np.allclose(again["max"], [2, 4, 2], atol=1e-6)


def test_keep_and_remove_rule():
    vfr = crop.view_from_reconstruction(None)
    # Sans pose, le GLB affiché est le repère de Blender vu en Y vers le haut : (x, y, z) Blender = (x, -z, y) glTF.
    keep = crop.to_stored({"mode": "keep", "min": [-1, -1, -1], "max": [1, 1, 1]}, vfr)
    hole = crop.to_stored({"mode": "remove", "min": [0.5, -1, -1], "max": [1, 1, 1]}, vfr)
    pts = np.array([[0, 0, 0], [0.8, 0, 0], [3, 0, 0], [0, 0, 0.9]])
    assert crop.keep_mask(pts, [keep]).tolist() == [True, True, False, True]
    assert crop.keep_mask(pts, [keep, hole]).tolist() == [True, False, False, True]
    assert crop.keep_mask(pts, [hole]).tolist() == [True, False, True, True]


def test_bad_boxes_are_refused(tmp_path):
    vfr = crop.view_from_reconstruction(None)
    for bad in ({"mode": "cut", "min": [0, 0, 0], "max": [1, 1, 1]}, {"mode": "keep", "min": [0, 0, 0], "max": [1, 0, 1]},
                {"mode": "keep", "min": [0, 0], "max": [1, 1]}, {"mode": "keep", "min": [0, 0, "x"], "max": [1, 1, 1]}):
        with pytest.raises((ValueError, KeyError)):
            crop.to_stored(bad, vfr)


def test_new_reconstruction_makes_the_crop_stale(tmp_path):
    mesh = tmp_path / "scene.obj"
    mesh.write_text("v 0 0 0\n")
    report = {"stages": {"openmvs": {"textured_mesh": str(mesh)}, "blender": {"stats": {"output_from_reconstruction": _placed()}}}}
    st = crop.save_view_boxes(tmp_path, report, [{"mode": "remove", "min": [0, 0, 0], "max": [1, 1, 1]}])
    assert len(st["boxes"]) == 1 and st["pending"] and not st["stale"]
    mesh.write_text("v 0 0 0\nv 1 1 1\n")          # reconstruction refaite : autre maillage
    st = crop.state(tmp_path, report)
    assert st["boxes"] == [] and "refaite" in st["stale"]
    data, why = crop.load(tmp_path, mesh)
    assert data is None and why
    assert crop.save_view_boxes(tmp_path, report, [])["boxes"] == []
    assert not (tmp_path / crop.FILE).exists()


def _two_cubes(path: Path):
    """Un « monument » (cube de 1 au centre) et un « passant » (cube de 1 à 3 m sur X), en triangles."""
    verts, faces = [], []
    for ox in (0.0, 3.0):
        base = len(verts)
        verts += [(ox + x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
        for a, b, c, d in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            faces += [(base + a, base + b, base + c), (base + a, base + c, base + d)]
    path.write_text("".join(f"v {x} {y} {z}\n" for x, y, z in verts)
                    + "".join(f"f {a + 1} {b + 1} {c + 1}\n" for a, b, c in faces))


def _finish(mesh, out, *extra):
    proc = subprocess.run(["blender", "-b", "--factory-startup", "--python", str(ROOT / "blender/scripts/finish_mesh.py"),
                           "--", "--input", str(mesh), "--out", str(out), "--up", "0,0,1", "--game-uv", "keep", *extra],
                          capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    return json.loads((out / "mesh_stats.json").read_text())


@pytest.mark.skipif(not shutil.which("blender"), reason="Blender absent")
def test_blender_removes_the_box_traced_at_another_scale(tmp_path):
    mesh = tmp_path / "scene.obj"
    _two_cubes(mesh)
    first = _finish(mesh, tmp_path / "a", "--scale-height", "2")
    assert first["bbox_size"] == pytest.approx([8.0, 2.0, 2.0], abs=1e-3)    # deux cubes, 4 m de long × 2
    # Boîte tracée sur ce premier modèle, autour du « passant » (GLB : X le long, Y en haut, Z = -Y de Blender).
    vfr = crop.view_from_reconstruction(first["output_from_reconstruction"])
    centre = (vfr @ np.array([3.5, 0.5, 0.5, 1.0]))[:3]
    box = {"mode": "remove", "min": (centre - 1.2).tolist(), "max": (centre + 1.2).tolist()}
    report = {"stages": {"openmvs": {"textured_mesh": str(mesh)}, "blender": {"stats": first}}}
    crop.save_view_boxes(tmp_path, report, [box])
    # Nouvelle finition à une autre échelle : la boîte, gardée dans le repère de la reconstruction, vise juste.
    second = _finish(mesh, tmp_path / "b", "--scale-height", "5", "--crop", str(tmp_path / crop.FILE))
    assert second["crop"]["faces_removed"] == 12 and second["crop"]["faces_before"] == 24
    assert second["bbox_size"] == pytest.approx([5.0, 5.0, 5.0], abs=1e-3)   # le monument seul, à 5 m
    report["stages"]["blender"]["stats"] = second
    st = crop.state(tmp_path, report)
    assert not st["pending"] and st["in_model"]["faces_removed"] == 12
