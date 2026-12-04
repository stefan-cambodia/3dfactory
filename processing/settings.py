"""Lecture de config/settings.yaml, chemins développés.

La variable d'environnement CHANTREA_DATA_ROOT remplace `paths.data_root` : elle sert aux tests et aux essais
qui ne doivent pas écrire sur le disque de données.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(path: Path | None = None) -> dict:
    import yaml

    cfg = yaml.safe_load(Path(path or ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    data_root = Path(os.path.expanduser(os.environ.get("CHANTREA_DATA_ROOT") or cfg["paths"]["data_root"]))
    paths = {"data_root": data_root}
    for key, value in cfg["paths"].items():
        if key != "data_root":
            paths[key] = Path(os.path.expanduser(str(value).replace("{data_root}", str(data_root))))
    cfg["paths"] = paths
    return cfg
