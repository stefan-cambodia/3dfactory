"""Surveillance de la batterie pendant une reconstruction (processing/power_watch.py) et ses points d'arrêt."""
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from processing import power_watch  # noqa: E402
from processing.photogrammetry import colmap_sfm, openmvs  # noqa: E402


class Battery:
    def __init__(self, percent, plugged=False):
        self.percent, self.plugged = percent, plugged

    def __call__(self):
        return self.percent, self.plugged


def _watch(battery, **kw):
    return power_watch.BatteryWatch(stop_percent=15, kill_percent=8, interval=3600, read=battery,
                                    log=lambda *_: None, **kw)


def test_thresholds(monkeypatch):
    battery, killed = Battery(50), []
    with _watch(battery) as w:
        assert power_watch.current() is w and not w.stop_requested()
        battery.percent = 14
        w.check()
        assert w.stop_requested() and not w.kill_requested() and "14 %" in power_watch.reason()
        with w.killer(lambda: killed.append(1)):
            battery.percent = 7
            w.check()
        assert w.kill_requested() and killed == [1]
    assert power_watch.current() is None and not power_watch.stop_requested()


def test_mains_power_or_no_battery_never_stops():
    for battery in (Battery(3, plugged=True), Battery(None, None)):
        w = _watch(battery)
        w.check()
        assert not w.stop_requested()


def test_hard_exit_when_nothing_external_runs(monkeypatch):
    saved = []
    monkeypatch.setattr(power_watch.os, "_exit", lambda code: (_ for _ in ()).throw(SystemExit(code)))
    w = _watch(Battery(5), on_hard_exit=saved.append)
    with pytest.raises(SystemExit) as exc:
        w.check()
    assert exc.value.code == power_watch.EXIT_CODE and "5 %" in saved[0]


def test_a_running_tool_is_killed():
    battery = Battery(50)
    with _watch(battery) as w:
        proc = subprocess.Popen(["sleep", "30"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        t = time.monotonic()
        with w.killer(proc.kill):                         # comme openmvs.run_tool avec `docker kill`
            battery.percent = 6
            w.check()
            _, _, killed = power_watch.wait_or_kill(proc, proc.kill, poll=0.1)
    assert w.kill_requested() and proc.returncode == -9 and time.monotonic() - t < 5


def test_openmvs_does_not_start_a_step_once_stop_is_asked(tmp_path, monkeypatch):
    monkeypatch.setattr(openmvs, "run_tool", lambda *a, **k: pytest.fail("aucune étape ne doit partir"))
    with _watch(Battery(12)):
        out = openmvs.reconstruct(tmp_path, log=lambda *_: None)
    assert out["ok"] is False and out["failed_step"] == "interface" and "12 %" in out["stopped"]


def test_openmvs_step_killed_midway_leaves_no_product(tmp_path, monkeypatch):
    (tmp_path / "mvs").mkdir()
    (tmp_path / "mvs" / "scene.mvs").write_text("fait")             # interface déjà faite

    def run_tool(tool, args, scene_dir, **kw):
        (tmp_path / "mvs" / "scene_dense.ply").write_text("à moitié écrit")
        return {"tool": tool, "returncode": -9, "seconds": 1.0, "peak_memory_gib": 0, "tail": "",
                "killed": "batterie à 7 %, sous 8 %"}

    monkeypatch.setattr(openmvs, "run_tool", run_tool)
    out = openmvs.reconstruct(tmp_path, log=lambda *_: None)
    assert out["failed_step"] == "dense" and out["stopped"].startswith("batterie")
    assert not (tmp_path / "mvs" / "scene_dense.ply").exists()           # la relance refera le nuage dense


def test_alignment_stops_between_its_steps(tmp_path):
    from PIL import Image

    images = tmp_path / "images"
    images.mkdir()
    for i in range(3):
        Image.new("RGB", (64, 48), (i * 40, 90, 120)).save(images / f"p{i}.jpg")
    with _watch(Battery(10)):
        out = colmap_sfm.run_sfm(images, tmp_path / "sfm", threads=1, memory_gb=1, log=lambda *_: None)
    assert out["ok"] is False and out["failed_step"] == "extraction" and not (tmp_path / "sfm" / "database.db").exists()
    (tmp_path / "sfm" / ".extraction_done").touch()                       # extraction faite, appariement coupé
    with _watch(Battery(10)):
        out = colmap_sfm.run_sfm(images, tmp_path / "sfm", threads=1, memory_gb=1, log=lambda *_: None)
    assert out["failed_step"] == "appariement"
