"""Lecture de config/settings.yaml, chemins développés.

La variable d'environnement CHANTREA_DATA_ROOT remplace `paths.data_root` : elle sert aux tests et aux essais
qui ne doivent pas écrire sur le disque de données.

Un fichier `settings.local.yaml`, à côté et hors du dépôt, complète ou remplace ces réglages : il porte ce qui
ne vaut que pour une machine, comme le chemin d'un extrait OpenStreetMap ou de trajets rangés dans d'autres
projets. Une section s'y fusionne clé par clé ; une liste ou une valeur y remplace celle de settings.yaml.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


LOCAL_NAME = "settings.local.yaml"


def _merge(base: dict, extra: dict) -> dict:
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


def load(path: Path | None = None) -> dict:
    import yaml

    path = Path(path or ROOT / "config" / "settings.yaml")
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    local = path.with_name(LOCAL_NAME)
    if local.is_file():
        _merge(cfg, yaml.safe_load(local.read_text(encoding="utf-8")) or {})
    data_root = Path(os.path.expanduser(os.environ.get("CHANTREA_DATA_ROOT") or cfg["paths"]["data_root"]))
    paths = {"data_root": data_root}
    for key, value in cfg["paths"].items():
        if key != "data_root":
            paths[key] = Path(os.path.expanduser(str(value).replace("{data_root}", str(data_root))))
    cfg["paths"] = paths
    return cfg
