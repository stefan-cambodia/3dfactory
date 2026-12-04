"""Garde-fous : disque, mémoire, batterie, verrou d'un seul calcul lourd, arrêt du moteur génératif."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from processing import preflight  # noqa: E402
from processing.image_to_3d import trellis_engine  # noqa: E402


def _cfg(root: Path) -> dict:
    return {"paths": {"data_root": root},
            "resources": {"min_free_data_disk_gb": 0, "min_free_system_disk_gb": 0, "min_available_ram_gb": 6,
                          "min_battery_percent": 20, "ac_power": "warn"}}


def test_absent_data_disk_blocks(tmp_path):
    blocking, _, _ = preflight.check(_cfg(tmp_path / "absent"))
    assert len(blocking) == 1 and "disque de données absent" in blocking[0]


def test_low_battery_blocks_heavy_work_only(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, "available_ram_gib", lambda: 12.0)
    monkeypatch.setattr(preflight, "power", lambda: {"on_ac": False, "battery_percent": 15})
    blocking, _, _ = preflight.check(_cfg(tmp_path), heavy=True)
    assert len(blocking) == 1 and "batterie à 15 %" in blocking[0]
    assert preflight.check(_cfg(tmp_path), heavy=False)[0] == []          # un import léger reste permis
    monkeypatch.setattr(preflight, "power", lambda: {"on_ac": False, "battery_percent": 60})
    blocking, warnings, _ = preflight.check(_cfg(tmp_path), heavy=True)
    assert blocking == [] and "sur batterie" in warnings[0]
    monkeypatch.setattr(preflight, "power", lambda: {"on_ac": True, "battery_percent": 15})
    assert preflight.check(_cfg(tmp_path), heavy=True) [:2] == ([], [])   # sur secteur : rien à signaler


def test_low_memory_blocks_and_budget_follows(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, "power", lambda: {"on_ac": True, "battery_percent": 100})
    monkeypatch.setattr(preflight, "available_ram_gib", lambda: 4.9)
    blocking, _, state = preflight.check(_cfg(tmp_path), heavy=True)
    assert "mémoire disponible : 4.9 Gio" in blocking[0] and state["available_ram_gib"] == 4.9
    cfg = {"resources": {"memory_limit_gb": 10}}
    assert preflight.memory_budget_gib(cfg) == 3.9                        # ce qui est disponible, moins la marge
    monkeypatch.setattr(preflight, "available_ram_gib", lambda: 14.0)
    assert preflight.memory_budget_gib(cfg) == 10.0                       # jamais plus que la limite des réglages
    monkeypatch.setattr(preflight, "available_ram_gib", lambda: 2.0)
    assert preflight.memory_budget_gib(cfg) == 3.0                        # plancher


def test_only_one_heavy_job(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    with preflight.heavy_job_lock("essai"):
        with pytest.raises(preflight.Busy):
            with preflight.heavy_job_lock("essai"):
                pass
    with preflight.heavy_job_lock("essai"):                               # libéré à la sortie
        pass


def test_generative_run_stops_when_machine_is_short(monkeypatch):
    import psutil

    class Mem:
        def __init__(self, available):
            self.available = available * 2**30

    class Swap:
        def __init__(self, free):
            self.total, self.free = 15 * 2**30, free * 2**30

    monkeypatch.setattr(preflight, "power", lambda: {"on_ac": True, "battery_percent": 50})
    monkeypatch.setattr(psutil, "virtual_memory", lambda: Mem(5.0))
    monkeypatch.setattr(psutil, "swap_memory", lambda: Swap(4.0))
    assert trellis_engine._must_stop(1.0, 20) is None
    monkeypatch.setattr(psutil, "virtual_memory", lambda: Mem(0.8))
    assert "mémoire disponible" in trellis_engine._must_stop(1.0, 20)
    monkeypatch.setattr(psutil, "virtual_memory", lambda: Mem(1.6))
    monkeypatch.setattr(psutil, "swap_memory", lambda: Swap(0.2))
    assert "fichier d'échange plein" in trellis_engine._must_stop(1.0, 20)
    monkeypatch.setattr(psutil, "swap_memory", lambda: Swap(4.0))
    monkeypatch.setattr(preflight, "power", lambda: {"on_ac": False, "battery_percent": 12})
    assert "batterie à 12 %" in trellis_engine._must_stop(1.0, 20)


def test_trellis_is_launched_with_serialized_gpu_submissions(tmp_path, monkeypatch):
    """Sans cette variable, le pilote i915 annule le calcul au bout de 20 s en file (GPU HANG, device lost)."""
    seen = {}

    class FakeProcess:
        returncode = 0

        def __init__(self, cmd, stdout=None, stderr=None, env=None):
            seen.update(cmd=cmd, env=env)
            (tmp_path / "out.glb").write_bytes(b"glb")

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(trellis_engine, "binary", lambda views=1: trellis_engine.ROOT / "trellis-cli")
    monkeypatch.setattr(trellis_engine.subprocess, "Popen", FakeProcess)
    result = trellis_engine.generate([tmp_path / "a.png", tmp_path / "b.png"], [0.0, 180.0], tmp_path / "out.glb",
                                     tmp_path / "models")
    assert result["ok"] and result["stopped"] is None
    assert seen["env"]["GGML_VK_SERIALIZE_SUBMISSIONS"] == "1"
    assert "--require-gpu" in seen["cmd"] and f"{tmp_path / 'b.png'}:180" in seen["cmd"]
