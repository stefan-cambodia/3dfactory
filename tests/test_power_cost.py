"""Coût réel d'un calcul en batterie (processing/power_cost.py) et ce que les calculs passés apprennent."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from processing import chain, power_cost  # noqa: E402


def _supplies(root: Path, *, now_uwh=None, full_uwh=None, capacity=None, online=0) -> Path:
    (root / "BAT0").mkdir(parents=True, exist_ok=True)
    (root / "ADP0").mkdir(exist_ok=True)
    (root / "ADP0" / "online").write_text(f"{online}\n")
    for name, value in (("energy_now", now_uwh), ("energy_full", full_uwh), ("capacity", capacity)):
        if value is not None:
            (root / "BAT0" / name).write_text(f"{value}\n")
    return root


def test_reads_energy_when_the_battery_gives_it(tmp_path):
    r = power_cost.read(_supplies(tmp_path / "a", now_uwh=69_780_000, full_uwh=76_030_000, capacity=92))
    assert r == {"on_ac": False, "percent": 91.8, "wh": 69.78, "full_wh": 76.03}
    r = power_cost.read(_supplies(tmp_path / "b", capacity=40, online=1))        # pour-cent entiers seulement
    assert r == {"on_ac": True, "percent": 40.0, "wh": None, "full_wh": None}
    assert power_cost.read(tmp_path / "absent")["percent"] is None


def _meter(states, seconds):
    it, clock = iter(states), iter([1000.0, 1000.0 + seconds])
    with power_cost.Meter(read=lambda: next(it), clock=lambda: next(clock)) as m:
        pass
    return m.result()


def test_cost_of_a_job():
    start = {"on_ac": False, "percent": 92.4, "wh": 70.25, "full_wh": 76.03}
    end = {"on_ac": False, "percent": 87.1, "wh": 66.22, "full_wh": 76.03}
    cost = _meter([start, end], 675)
    assert cost["battery"] == [92.4, 87.1] and cost["percent"] == 5.3 and cost["wh"] == 4.03
    assert cost["watts"] == 21.5 and cost["usable"] is True and cost["seconds"] == 675
    assert power_cost.phrase(cost) == "batterie 92,4 → 87,1 % (−5,3 %, 4,03 Wh, 21,5 W en moyenne)"
    plugged = _meter([start, dict(end, on_ac=True, percent=95.0, wh=72.2)], 675)
    assert plugged["usable"] is False and "pas une mesure" in power_cost.phrase(plugged)
    none = {"on_ac": None, "percent": None, "wh": None, "full_wh": None}
    assert _meter([none, none], 10) is None and power_cost.phrase(None) is None


def test_past_runs_announce_the_next_one(tmp_path):
    def report(name, photos, seconds, *, registered=None, skipped=False, power=None, done=True):
        d = tmp_path / name
        d.mkdir()
        timings = {} if skipped else {"extraction_s": 1, "matching_s": 1, "mapping_s": 1, "undistort_s": 1}
        (d / "report.json").write_text(json.dumps({
            "reconstructed": done, "reconstruct_seconds": seconds, "photos": {"used": photos},
            "stages": {"sfm": {"images": photos, "registered": registered or photos, "timings": timings},
                       "openmvs": {"steps": [{"step": "dense", "skipped": True} if skipped else {"step": "dense", "seconds": 9}]}},
            **({"power": {"reconstruct": power}} if power else {})}))

    cost = {"seconds": 600, "battery": [90.0, 82.0], "percent": 8.0, "on_ac": False, "usable": True, "full": True}
    report("dauphins", 25, 450)                                                   # avant la mesure : durée seulement
    report("garuda", 50, 1500, power=dict(cost, seconds=1500, percent=21.0))
    report("rond-point", 20, 600, power=cost)
    report("repris", 69, 130, skipped=True, power=cost)                           # reprise : ni durée ni coût
    report("peu-alignees", 18, 140, registered=7)                                 # lot qui ne se raccorde pas
    report("_essai", 10, 60)
    report("pas-finie", 30, 200, done=False)
    runs = chain.past_reconstructions(tmp_path)
    assert [r["id"] for r in runs] == ["dauphins", "garuda", "rond-point"]
    s = power_cost.summary(runs)
    assert s["runs"] == 3 and s["min_per_photo"] == [0.3, 0.5]
    assert s["measured"] == 2 and s["percent_per_min"] == round((21 / 25 + 8 / 10) / 2, 2)
    # Mesures inutilisables : sur secteur, ou calcul trop court pour que la batterie ait bougé.
    quiet = power_cost.summary([{"photos": 10, "seconds": 60, "power": dict(cost, seconds=60)},
                                {"photos": 10, "seconds": 600, "power": dict(cost, on_ac=True, usable=False)}])
    assert quiet["runs"] == 2 and quiet["measured"] == 0 and quiet["percent_per_min"] is None
    assert power_cost.summary([]) == {"runs": 0, "min_per_photo": None, "measured": 0, "percent_per_min": None}
    assert chain.past_reconstructions(tmp_path / "absent") == []
