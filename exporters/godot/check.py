"""Contrôle qu'un GLB se charge dans Godot sans interface, textures comprises (tools/godot_check_glb.gd)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from processing.monitor import last_result

ROOT = Path(__file__).resolve().parent.parent.parent
GODOT = os.path.expanduser("~/.local/bin/godot")


def check_glb(path: Path, godot: str = GODOT) -> dict:
    proc = subprocess.run([godot, "--headless", "--path", str(ROOT / "tools/godot_probe"),
                           "-s", str(ROOT / "tools/godot_check_glb.gd"), "--", str(path)],
                          capture_output=True, text=True)
    return last_result(proc.stdout) or {"ok": False, "error": (proc.stdout + proc.stderr)[-400:]}
