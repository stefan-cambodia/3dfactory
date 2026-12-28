"""Réglages : le fichier partagé et son complément propre à une machine (hors du dépôt)."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from processing import settings  # noqa: E402

SHARED = """paths:
  data_root: /disque
  cache: "{data_root}/cache"
osm:
  overpass_url: https://exemple.invalid/api
  extract:
scout:
  routes: ["{data_root}/workspace/*/trace.geojson"]
  within_m: 50
"""


def test_machine_local_settings_complete_the_shared_ones(tmp_path, monkeypatch):
    monkeypatch.delenv("CHANTREA_DATA_ROOT", raising=False)
    shared = tmp_path / "settings.yaml"
    shared.write_text(SHARED)
    cfg = settings.load(shared)
    assert cfg["osm"] == {"overpass_url": "https://exemple.invalid/api", "extract": None}
    assert cfg["paths"]["cache"] == Path("/disque/cache")

    (tmp_path / "settings.local.yaml").write_text(
        "osm:\n  extract: ~/cartes/pays.osm.pbf\nscout:\n  routes: [~/traces/*.gpx]\npaths:\n  data_root: /autre\n")
    cfg = settings.load(shared)
    assert cfg["osm"] == {"overpass_url": "https://exemple.invalid/api", "extract": "~/cartes/pays.osm.pbf"}   # fusion par clé
    assert cfg["scout"] == {"routes": ["~/traces/*.gpx"], "within_m": 50}                                    # la liste remplace
    assert cfg["paths"]["data_root"] == Path("/autre") and cfg["paths"]["cache"] == Path("/autre/cache")

    (tmp_path / "settings.local.yaml").write_text("# rien\n")
    assert settings.load(shared)["scout"]["routes"] == ["{data_root}/workspace/*/trace.geojson"]


def test_shared_settings_name_no_other_project():
    """Le dépôt est public : les chemins vers d'autres dossiers de la machine vont dans settings.local.yaml."""
    shared = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert not shared["osm"].get("extract")
    assert all(str(r).startswith("{data_root}/") for r in shared["scout"]["routes"])
    example = yaml.safe_load((ROOT / "config" / "settings.local.example.yaml").read_text(encoding="utf-8"))
    assert set(example) == {"osm", "scout"} and "videcode" not in (ROOT / "config" / "settings.local.example.yaml").read_text()
    assert "config/settings.local.yaml" in (ROOT / ".gitignore").read_text().split()
