"""La chaîne s'arrête après l'alignement quand trop peu de photos se raccordent, sans lancer OpenMVS."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from processing import chain  # noqa: E402


def _fake_sfm(registered: int, images: int = 22):
    names = [f"p{i:02d}.jpg" for i in range(images)]
    return {"ok": True, "images": images, "registered": registered, "unregistered": names[registered:],
            "models": 1, "model_images": {"0": names[:registered]}, "points3d": 42,
            "mean_reprojection_error_px": 0.4, "sparse_model": "sparse/0", "dense_dir": "dense"}


@pytest.mark.parametrize("registered, dense_expected", [(4, False), (5, True)])
def test_dense_stage_needs_enough_aligned_photos(tmp_path, monkeypatch, registered, dense_expected):
    monkeypatch.setattr(chain.colmap_sfm, "run_sfm", lambda *a, **k: _fake_sfm(registered))
    monkeypatch.setattr(chain.colmap_sfm, "camera_coverage", lambda *a, **k: {"cameras": registered})
    called = []

    def fake_openmvs(*a, **k):
        called.append(True)
        return {"ok": False, "failed_step": "essai", "log": "-", "steps": []}

    monkeypatch.setattr(chain.openmvs, "reconstruct", fake_openmvs)
    report, lines = {}, []
    ok = chain.reconstruct(tmp_path, tmp_path, report, lambda: None, log=lines.append)

    assert ok is False                      # OpenMVS factice échoue de toute façon
    assert bool(called) is dense_expected
    assert report["stages"]["sfm"].get("too_few_aligned", False) is not dense_expected
    if not dense_expected:
        assert any("il en faut au moins 5" in line for line in lines)


def test_align_only_reports_even_with_few_photos(tmp_path, monkeypatch):
    monkeypatch.setattr(chain.colmap_sfm, "run_sfm", lambda *a, **k: _fake_sfm(2))
    monkeypatch.setattr(chain.colmap_sfm, "camera_coverage", lambda *a, **k: {"cameras": 2})
    report = {}
    assert chain.reconstruct(tmp_path, tmp_path, report, lambda: None, align_only=True, log=lambda *_: None)
    assert "too_few_aligned" not in report["stages"]["sfm"]
