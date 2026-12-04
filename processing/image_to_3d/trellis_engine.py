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


def _must_stop(min_available_gib: float, min_battery: int | None) -> str | None:
    """Raison d'arrêter le calcul pour protéger la machine, ou None."""
    import psutil

    from processing import preflight

    mem, swap = psutil.virtual_memory(), psutil.swap_memory()
    available = mem.available / 2**30
    if available < min_available_gib:
        return f"mémoire disponible tombée à {available:.1f} Gio (seuil {min_available_gib} Gio)"
    if swap.total and swap.free / 2**30 < 0.5 and available < 2 * min_available_gib:
        return f"fichier d'échange plein et {available:.1f} Gio de mémoire disponible"
    if min_battery is not None:
        power = preflight.power()
        if power["on_ac"] is False and power["battery_percent"] is not None and power["battery_percent"] < min_battery:
            return f"batterie à {power['battery_percent']} % sans secteur (seuil {min_battery} %)"
    return None


def generate(images: list[Path], azimuths: list[float], out_glb: Path, models: Path, *, res: int = 512,
             seed: int = 42, faces: int | None = None, steps: int | None = None, threads: int | None = None,
             timeout_s: int = 4 * 3600, log_path: Path | None = None, min_available_gib: float = 1.0,
             min_battery: int | None = 20, attention: str = "default") -> dict:
    """Lance trellis-cli et renvoie durée, mémoire et code retour. Le journal s'écrit au fil de l'eau.

    Le calcul est surveillé toutes les 2 s et arrêté si la mémoire disponible de la machine passe sous
    `min_available_gib`, si le fichier d'échange est plein, si la batterie passe sous `min_battery` % sans
    secteur, ou au bout de `timeout_s`. La mémoire du GPU intégré est de la mémoire vive : elle n'apparaît pas
    dans celle du processus, d'où le relevé de la mémoire disponible de la machine entière.

    `attention` : "default" (FlashAttention, K/V en BF16), "fast" (K/V en F16) ou "exact" (sans FlashAttention :
    juste sur tout matériel selon trellis.cpp, environ 2,7 fois plus lent). La carte Intel n'a pas le format BF16
    (« bf16: 0 ») et le premier modèle obtenu, le 2026-12-04, est sorti penché de 54° avec des couleurs plus
    saturées que la photo : "exact" sert de référence pour savoir si l'attention rapide y est pour quelque chose.
    """
    import psutil

    from processing.monitor import PeakMemory

    exe = binary(len(images))
    cmd = [str(exe), str(images[0]), str(out_glb), "--models", str(models), "--res", str(res),
           "--seed", str(seed), "--webp", "off", "--backend", "Vulkan", "--require-gpu", "--verbose"]
    for img, az in zip(images[1:], azimuths[1:]):
        cmd += ["--view", f"{img}:{az:g}"]
    if faces:
        cmd += ["--faces", str(faces)]
    if steps:
        cmd += ["--steps", str(steps)]
    if threads:
        cmd += ["--threads", str(threads)]
    cmd += {"default": [], "fast": ["--fa-fast"], "exact": ["--no-fa"]}[attention]
    # Le pilote i915 annule toute requête GPU restée plus de 20 s en file (i915.request_timeout_ms, réservé à
    # root). Par défaut ggml met en file tout un passage du réseau d'un coup (13 à 20 s dès la première étape,
    # ici) : « Fence expiration time out », « GPU HANG », puis « device lost » (essai du 2026-12-04).
    # GGML_VK_SERIALIZE_SUBMISSIONS fait attendre la fin de chaque morceau avant d'envoyer le suivant.
    env = dict(os.environ, TMPDIR=str(out_glb.parent))
    env.setdefault("GGML_VK_SERIALIZE_SUBMISSIONS", "1")
    log_path = Path(log_path) if log_path else out_glb.with_suffix(".log")
    available_start = lowest = psutil.virtual_memory().available / 2**30
    stopped = None
    t = time.perf_counter()
    with open(log_path, "w", encoding="utf-8") as log_file, PeakMemory() as mem:
        proc = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT, env=env)
        while True:
            try:
                proc.wait(timeout=2)
                break
            except subprocess.TimeoutExpired:
                pass
            lowest = min(lowest, psutil.virtual_memory().available / 2**30)
            stopped = "délai dépassé" if time.perf_counter() - t > timeout_s else _must_stop(min_available_gib,
                                                                                            min_battery)
            if stopped:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                break
    code = proc.returncode
    output = log_path.read_text(encoding="utf-8", errors="replace")
    ok = stopped is None and code == 0 and out_glb.is_file()
    return {"ok": ok, "returncode": code, "stopped": stopped, "seconds": round(time.perf_counter() - t, 1),
            "peak_rss_gib": mem.gib, "available_ram_start_gib": round(available_start, 2),
            "available_ram_lowest_gib": round(lowest, 2),
            "binary": str(exe.relative_to(ROOT)), "command": [Path(c).name if os.sep in c else c for c in cmd],
            "res": res, "seed": seed, "views": len(images), "azimuths": azimuths[:len(images)],
            "attention": attention,
            "tail": "" if ok else "\n".join(output.splitlines()[-20:])}


def to_obj(glb: Path, obj: Path) -> dict:
    """Réécrit le GLB brut en OBJ, MTL et texture JPEG (à côté de `obj`), pour la finition commune.

    Pourquoi : les textures du GLB sont des PNG embarqués. Blender les réencode en JPEG à l'export et y ajoute
    un profil ICC que Godot 4.7.2 refuse (« texture déclarée mais illisible », essai du 2026-12-04). Écrite ici
    par Pillow, la texture est recopiée telle quelle par Blender. Seule la couleur est gardée : la carte de
    métal et de rugosité de TRELLIS.2 n'est pas reprise (une seule texture par objet dans le budget des jeux).
    Repère : glTF (Y vers le haut) tourné en Z vers le haut, comme le maillage de TripoSR.
    """
    import numpy as np
    import trimesh

    from processing.image_to_3d.triposr_engine import write_obj

    mesh = trimesh.load(glb, force="mesh", process=False)
    v = np.asarray(mesh.vertices, dtype=np.float64)
    vertices = np.column_stack([v[:, 0], -v[:, 2], v[:, 1]])
    uv = getattr(mesh.visual, "uv", None)
    texture = getattr(getattr(mesh.visual, "material", None), "baseColorTexture", None)
    if uv is None or texture is None:
        raise ValueError(f"{Path(glb).name} : pas de texture de couleur ou pas d'UV")
    obj = Path(obj)
    obj.parent.mkdir(parents=True, exist_ok=True)
    rgb = texture.convert("RGB")
    rgb.info.clear()
    rgb.save(obj.with_name("texture.jpg"), "JPEG", quality=92)
    write_obj(obj, vertices, np.asarray(mesh.faces), np.asarray(uv, dtype=np.float64), "texture.jpg")
    return {"vertices": int(len(vertices)), "triangles": int(len(mesh.faces)), "texture": list(rgb.size),
            "dropped_maps": [name for name in ("metallicRoughnessTexture", "normalTexture", "emissiveTexture")
                             if getattr(mesh.visual.material, name, None) is not None]}


def built_commit() -> str | None:
    src = ROOT / "third_party" / "trellis.cpp"
    if not shutil.which("git") or not src.exists():
        return None
    r = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or None
