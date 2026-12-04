"""Garde-fous avant une étape : disque de données, espace libre, mémoire, alimentation, un seul calcul lourd.

`check()` ne modifie rien : il renvoie ce qui bloque et ce qui mérite un avertissement.
"""
from __future__ import annotations

import os
import shutil
from contextlib import contextmanager
from pathlib import Path


class Busy(RuntimeError):
    """Un autre traitement lourd de la Factory tient le verrou."""


def power() -> dict:
    """Secteur branché ou non, et niveau de batterie (None s'il n'y a pas de batterie)."""
    supplies = Path("/sys/class/power_supply")
    on_ac, level = None, None
    if supplies.is_dir():
        for p in supplies.iterdir():
            try:
                if (p / "online").exists():
                    on_ac = bool(on_ac) or (p / "online").read_text().strip() == "1"
                if p.name.startswith("BAT") and (p / "capacity").exists():
                    level = int((p / "capacity").read_text())
            except (OSError, ValueError):
                pass
    return {"on_ac": on_ac, "battery_percent": level}


def available_ram_gib() -> float:
    import psutil

    return psutil.virtual_memory().available / 2**30


def check(cfg: dict, *, heavy: bool = False, writes_data: bool = True) -> tuple[list[str], list[str], dict]:
    """Renvoie (blocages, avertissements, relevés).

    `heavy` : étape gourmande en mémoire et en calcul (alignement, OpenMVS, Blender).
    `writes_data` : l'étape écrit sur le disque de données.
    """
    res = cfg.get("resources", {})
    blocking: list[str] = []
    warnings: list[str] = []
    state: dict = {}
    data_root = cfg["paths"]["data_root"]
    if not data_root.is_dir():
        blocking.append(f"disque de données absent : {data_root} n'existe pas. S'il n'est pas monté : "
                        "udisksctl mount -b /dev/sda1")
        return blocking, warnings, state

    free_data = shutil.disk_usage(data_root).free / 2**30
    free_system = shutil.disk_usage(Path.home()).free / 2**30
    state.update(free_data_gib=round(free_data, 1), free_system_gib=round(free_system, 1))
    if writes_data and free_data < res.get("min_free_data_disk_gb", 20):
        blocking.append(f"disque de données : {free_data:.1f} Gio libres, il en faut "
                        f"{res.get('min_free_data_disk_gb', 20)}")
    if free_system < res.get("min_free_system_disk_gb", 5):
        blocking.append(f"disque interne : {free_system:.1f} Gio libres, il en faut "
                        f"{res.get('min_free_system_disk_gb', 5)}")

    pw = power()
    state.update(pw)
    on_battery = pw["on_ac"] is False and pw["battery_percent"] is not None
    if on_battery and writes_data and heavy and pw["battery_percent"] < res.get("min_battery_percent", 20):
        # Le disque de données est en exFAT, sans journal : une coupure pendant une longue écriture peut l'abîmer.
        blocking.append(f"batterie à {pw['battery_percent']} % sans secteur : pas de traitement lourd sur le disque "
                        "de données (exFAT, sans journal). Brancher le chargeur.")
    elif on_battery and heavy:
        mode = res.get("ac_power", "warn")
        text = f"sur batterie ({pw['battery_percent']} %)"
        if mode == "require":
            blocking.append(text + " : le secteur est exigé (resources.ac_power)")
        elif mode == "warn":
            warnings.append(text + " : un traitement lourd la vide vite")

    if heavy:
        ram = available_ram_gib()
        state["available_ram_gib"] = round(ram, 1)
        if ram < res.get("min_available_ram_gb", 6):
            blocking.append(f"mémoire disponible : {ram:.1f} Gio, il en faut {res.get('min_available_ram_gb', 6)} "
                            "(fermer des applications, ou --force)")
    return blocking, warnings, state


def memory_budget_gib(cfg: dict, margin: float = 1.0, floor: float = 3.0) -> float:
    """Plafond de mémoire d'un traitement lourd : la limite des réglages, sans dépasser ce qui est disponible."""
    limit = float(cfg.get("resources", {}).get("memory_limit_gb", 10))
    return round(max(floor, min(limit, available_ram_gib() - margin)), 1)


@contextmanager
def heavy_job_lock(name: str = "chantrea-3d-factory"):
    """Verrou « un seul calcul lourd à la fois ». Libéré tout seul à la fin du processus, même s'il plante."""
    import fcntl

    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    if not runtime.is_dir():
        import tempfile
        runtime = Path(tempfile.gettempdir())
    path = runtime / f"{name}.lock"
    handle = open(path, "a+")
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.seek(0)
            raise Busy("un autre traitement lourd de la Factory est en cours : "
                       + (handle.read().strip() or "inconnu")) from None
        handle.seek(0)
        handle.truncate()
        handle.write(f"pid {os.getpid()}\n")
        handle.flush()
        yield
    finally:
        handle.close()
