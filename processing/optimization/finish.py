"""Finition d'un maillage texturé dans Blender sans interface : appel de blender/scripts/finish_mesh.py.

Commun à la photogrammétrie et au moteur génératif. Les textures de la version jeu sont d'abord réduites
avec Pillow (voir textures.py : Blender 5.3 ajoute un profil ICC que Godot 4.7.2 refuse).
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

from processing.monitor import PeakMemory, last_result
from processing.optimization import textures

ROOT = Path(__file__).resolve().parent.parent.parent


def finish_in_blender(mesh: Path, out: Path, tex_dir: Path, *, game_triangles: int = 5000, game_texture: int = 1024,
                      orientation: list[str] | None = None, blender: str = "blender") -> dict:
    """Écrit dans `out` model_high.glb, model_game.glb, preview.png et mesh_stats.json."""
    t = time.perf_counter()
    tex_report = textures.prepare_game_textures(textures.textures_of_obj(Path(mesh)), tex_dir, max_size=game_texture)
    with PeakMemory() as mem:
        proc = subprocess.run(
            [blender, "-b", "--factory-startup", "--python", str(ROOT / "blender/scripts/finish_mesh.py"), "--",
             "--input", str(mesh), "--out", str(out), "--game-triangles", str(game_triangles),
             "--game-texture", str(game_texture), "--game-texture-dir", str(tex_dir), *(orientation or [])],
            capture_output=True, text=True)
    stats = last_result(proc.stdout)
    result = {"ok": proc.returncode == 0 and stats is not None, "returncode": proc.returncode,
              "seconds": round(time.perf_counter() - t, 1), "peak_memory_gib": mem.gib,
              "game_textures": tex_report, "stats": stats}
    if not result["ok"]:
        result["error"] = "\n".join((proc.stdout + proc.stderr).splitlines()[-15:])
    return result
