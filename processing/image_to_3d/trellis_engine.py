"""Moteur génératif TRELLIS.2 par trellis.cpp (C++/GGML, Vulkan) : une ou plusieurs photos, un GLB texturé.

GÉOMÉTRIE INVENTÉE pour tout ce que les photos ne montrent pas. Échelle inconnue. Jamais une mesure.

- Binaire : third_party/trellis.cpp/build/trellis-cli, compilé ici (la version publiée 0.8.1 ne prend
  qu'une photo) ; à défaut, third_party/trellis-bin/trellis-cli (une photo seulement).
- Poids : <data_root>/models/trellis2-q4 (quantification q4, résolution 512), voir tools/fetch_models.py.
- Les photos lui sont données déjà détourées (RGBA) : BiRefNet, son détourage intégré, ne sert qu'avec CUDA.
- Deuxième photo : azimut en degrés depuis la première prise de vue, positif en tournant vers la droite
  du photographe (90 = profil pris depuis sa droite, 180 = de dos). Repère de sortie : glTF, Y vers le haut,
  face de la première photo vers +Z.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BUILT = ROOT / "third_party" / "trellis.cpp" / "build" / "trellis-cli"
RELEASE = ROOT / "third_party" / "trellis-bin" / "trellis-cli"

RES512_FILES = ("dinov3.gguf", "ss_flow.gguf", "ss_dec.gguf", "shape_flow_512.gguf", "shape_dec.gguf",
                "tex_flow_512.gguf", "tex_dec.gguf")


def binary(views: int = 1) -> Path:
    if BUILT.exists():
        return BUILT
    if views > 1:
        raise FileNotFoundError("plusieurs photos : il faut le binaire compilé (third_party/trellis.cpp/build)")
    if RELEASE.exists():
        return RELEASE
    raise FileNotFoundError("trellis-cli introuvable")


def missing_weights(models: Path, res: int = 512) -> list[str]:
    names = list(RES512_FILES) + (["shape_flow_1024.gguf", "tex_flow_1024.gguf"] if res >= 1024 else [])
    return [n for n in names if not (models / n).is_file() or not (models / (n + ".sha256ok")).is_file()]


def generate(images: list[Path], azimuths: list[float], out_glb: Path, models: Path, *, res: int = 512,
             seed: int = 42, faces: int | None = None, steps: int | None = None, threads: int | None = None,
             timeout_s: int = 4 * 3600, log_path: Path | None = None) -> dict:
    """Lance trellis-cli et renvoie durée, pic de mémoire (processus et descendants) et code retour."""
    from processing.monitor import PeakMemory

    exe = binary(len(images))
    cmd = [str(exe), str(images[0]), str(out_glb), "--models", str(models), "--res", str(res),
           "--seed", str(seed), "--webp", "off", "--backend", "Vulkan", "--require-gpu"]
    for img, az in zip(images[1:], azimuths[1:]):
        cmd += ["--view", f"{img}:{az:g}"]
    if faces:
        cmd += ["--faces", str(faces)]
    if steps:
        cmd += ["--steps", str(steps)]
    if threads:
        cmd += ["--threads", str(threads)]
    env = dict(os.environ, TMPDIR=str(out_glb.parent))
    t = time.perf_counter()
    with PeakMemory() as mem:
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s, env=env)
            code, output = proc.returncode, proc.stdout + proc.stderr
        except subprocess.TimeoutExpired as e:
            code, output = "timeout", (e.stdout or b"").decode(errors="replace") + (e.stderr or b"").decode(errors="replace")
    if log_path:
        Path(log_path).write_text(output, encoding="utf-8")
    ok = code == 0 and out_glb.is_file()
    return {"ok": ok, "returncode": code, "seconds": round(time.perf_counter() - t, 1), "peak_rss_gib": mem.gib,
            "binary": str(exe.relative_to(ROOT)), "command": [Path(c).name if os.sep in c else c for c in cmd],
            "res": res, "seed": seed, "views": len(images), "azimuths": azimuths[:len(images)],
            "tail": "" if ok else "\n".join(output.splitlines()[-20:])}


def built_commit() -> str | None:
    src = ROOT / "third_party" / "trellis.cpp"
    if not shutil.which("git") or not src.exists():
        return None
    r = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or None
