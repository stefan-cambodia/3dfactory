"""Reconstruction dense, maillage et texture avec OpenMVS 2.4.0, dans un conteneur Docker.

OpenMVS (AGPL-3.0) est appelé comme un programme séparé : aucun de ses composants n'est lié
à ce code. Le conteneur tourne sans réseau, sous l'identifiant de l'utilisateur, avec un
plafond de mémoire et de processeurs.
"""
from __future__ import annotations

import json
import os
import itertools
import subprocess
import time
from pathlib import Path

from processing import power_watch

IMAGE = "chantrea-openmvs:2.4.0"
PEAK_MARK = "CHANTREA_PEAK_BYTES="


_counter = itertools.count()


def image_available(image: str = IMAGE) -> bool:
    r = subprocess.run(["docker", "image", "inspect", image], capture_output=True)
    return r.returncode == 0


def run_tool(tool: str, args: list[str], scene_dir: Path, *, memory_gb: float = 10, cpus: int = 16,
             log_path: Path | None = None, image: str = IMAGE) -> dict:
    """Lance un outil OpenMVS dans le conteneur, `scene_dir` monté sur /work.

    Renvoie la durée, le code de retour et le pic de mémoire du conteneur (lu dans son cgroup).
    """
    scene_dir = Path(scene_dir).resolve()
    inner = " ".join([tool] + [_quote(a) for a in args])
    # Le pic de mémoire est lu dans le cgroup du conteneur, une fois l'outil terminé.
    script = f'{inner}; code=$?; echo "{PEAK_MARK}$(cat /sys/fs/cgroup/memory.peak 2>/dev/null || echo 0)"; exit $code'
    # Un nom, pour pouvoir arrêter le conteneur : tuer le seul client `docker run` le laisserait tourner.
    name = f"chantrea-mvs-{os.getpid()}-{next(_counter)}"
    cmd = [
        "docker", "run", "--rm", "--name", name, "--network", "none",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--memory", f"{memory_gb}g", "--cpus", str(cpus),
        "-v", f"{scene_dir}:/work", "-w", "/work",
        image, "sh", "-c", script,
    ]
    def kill():
        subprocess.run(["docker", "kill", name], capture_output=True)

    t = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    watch = power_watch.current()
    if watch is None:
        stdout, stderr, killed = *proc.communicate(), False
    else:
        with watch.killer(kill):
            stdout, stderr, killed = power_watch.wait_or_kill(proc, kill)
    duration = time.perf_counter() - t
    output = stdout + stderr
    peak = 0
    for line in output.splitlines():
        if line.startswith(PEAK_MARK):
            try:
                peak = int(line[len(PEAK_MARK):])
            except ValueError:
                peak = 0
    if log_path is not None:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n===== {tool} {' '.join(args)} =====\n{output}\n")
    return {"tool": tool, "returncode": proc.returncode, "seconds": round(duration, 1),
            "killed": power_watch.reason() if killed else None,
            "peak_memory_gib": round(peak / 2**30, 2), "tail": "\n".join(output.splitlines()[-12:])}


def _quote(value: str) -> str:
    return "'" + str(value).replace("'", "'\\''") + "'"


def reconstruct(dense_dir: Path, *, threads: int = 16, memory_gb: float = 10, resolution_level: int = 1,
                max_resolution: int = 2560, refine: bool = False, texture_size_multiple: int = 0,
                seam_leveling: bool = False, crop_to_roi: bool = False, roi_border_pct: float = 0,
                mesh_filter=None, log=print) -> dict:
    """Du modèle COLMAP corrigé (`dense_dir`) au maillage texturé.

    Sous surveillance de la batterie (processing/power_watch) : aucune étape ne commence une fois l'arrêt
    demandé (`stopped` dans le résultat), et une étape arrêtée en cours voit son résultat partiel effacé.

    Étapes : InterfaceCOLMAP, DensifyPointCloud, ReconstructMesh, filtre du maillage (facultatif, par
    exemple le détourage du sol), RefineMesh (facultatif), TextureMesh.
    Les fichiers sont écrits dans `dense_dir/mvs/`. Une étape dont le résultat existe n'est pas refaite.

    `seam_leveling` est désactivé par défaut : avec les binaires officiels 2.4.0, l'égalisation des
    raccords a rendu noires 99,8 % des faces texturées (essai de synthèse du 2026-12-04 ; 69 % avec la
    seule égalisation locale, 0 % sans aucune). Sans elle, les raccords entre pièces peuvent se voir.

    `crop_to_roi` est désactivé par défaut : le recadrage d'OpenMVS sur la région d'intérêt qu'il estime
    (fait deux fois, au nuage dense puis au maillage) a coupé les 30 cm du bas d'un objet de 2,1 m
    (essai du 2026-12-04). Le sol est retiré ensuite par `mesh_filter`. `roi_border_pct` ne sert qu'avec
    le recadrage.

    `mesh_filter(entrée, sortie) -> dict` reçoit le maillage brut et écrit le maillage à texturer ;
    son rapport est gardé à côté, dans un fichier JSON, pour les reprises.
    """
    dense_dir = Path(dense_dir)
    mvs = dense_dir / "mvs"
    mvs.mkdir(exist_ok=True)
    log_path = mvs / "openmvs.log"
    common = ["--max-threads", str(threads), "-w", "/work/mvs", "-v", "2"]
    crop = ["--crop-to-roi", "1", "--roi-border", f"{roi_border_pct:g}"] if crop_to_roi else ["--crop-to-roi", "0"]
    results: list[dict] = []
    out = {"steps": results, "log": str(log_path)}

    def stopped(step_id):
        out.update(ok=False, failed_step=step_id, stopped=power_watch.reason())
        log(f"{step_id} : pas lancée ({power_watch.reason()}) ; la relance reprendra ici")
        return False

    def run(step_id, tool, args, product):
        if (mvs / product).exists():
            log(f"{step_id} : déjà fait")
            results.append({"step": step_id, "skipped": True})
            return True
        if power_watch.stop_requested():
            return stopped(step_id)
        r = run_tool(tool, args + common, dense_dir, memory_gb=memory_gb, cpus=threads, log_path=log_path)
        r["step"] = step_id
        results.append(r)
        if r.get("killed"):
            # Résultat peut-être écrit à moitié : il ne doit pas passer pour fini à la relance.
            (mvs / product).unlink(missing_ok=True)
            out.update(ok=False, failed_step=step_id, stopped=r["killed"])
            log(f"{step_id} : arrêtée en cours ({r['killed']}) au bout de {r['seconds']} s ; elle sera refaite")
            return False
        log(f"{step_id} : {r['seconds']} s, pic mémoire {r['peak_memory_gib']} Gio, code {r['returncode']}")
        if r["returncode"] != 0 or not (mvs / product).exists():
            out.update(ok=False, failed_step=step_id)
            return False
        return True

    if not (run("interface", "InterfaceCOLMAP", ["-i", "/work", "-o", "scene.mvs", "--image-folder", "/work/images"], "scene.mvs")
            and run("dense", "DensifyPointCloud", ["-i", "scene.mvs", "-o", "scene_dense.mvs", "--resolution-level",
                                                   str(resolution_level), "--max-resolution", str(max_resolution),
                                                   "--remove-dmaps", "1"] + crop, "scene_dense.ply")
            and run("mesh", "ReconstructMesh", ["-i", "scene_dense.mvs", "-p", "scene_dense.ply", "-o", "scene_mesh.mvs"]
                    + crop, "scene_mesh.ply")):
        return out

    mesh_file = "scene_mesh.ply"
    if mesh_filter is not None:
        filtered, info_file = mvs / "scene_mesh_object.ply", mvs / "scene_mesh_object.json"
        if not (filtered.exists() and info_file.exists()) and power_watch.stop_requested():
            stopped("mesh_filter")
            return out
        if filtered.exists() and info_file.exists():
            log("filtre du maillage : déjà fait")
            out["mesh_filter"] = json.loads(info_file.read_text(encoding="utf-8"))
        else:
            t = time.perf_counter()
            info = mesh_filter(mvs / "scene_mesh.ply", filtered)
            info["seconds"] = round(time.perf_counter() - t, 1)
            info_file.write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
            out["mesh_filter"] = info
            log(f"filtre du maillage : {info['seconds']} s")
        if out["mesh_filter"].get("output_faces", 1) == 0:
            out.update(ok=False, failed_step="mesh_filter")
            return out
        mesh_file = filtered.name

    if refine:
        refined = mesh_file.replace(".ply", "_refine.ply")
        if not run("refine", "RefineMesh", ["-i", "scene_dense.mvs", "-m", mesh_file, "-o", refined.replace(".ply", ".mvs"),
                                            "--resolution-level", str(max(resolution_level, 1)), "--scales", "1"], refined):
            return out
        mesh_file = refined

    texture_args = ["-i", "scene_dense.mvs", "-m", mesh_file, "-o", "scene_texture.mvs", "--export-type", "obj",
                    "--max-texture-size", "4096"]
    if not seam_leveling:
        texture_args += ["--global-seam-leveling", "0", "--local-seam-leveling", "0"]
    if texture_size_multiple:
        texture_args += ["--texture-size-multiple", str(texture_size_multiple)]
    if not run("texture", "TextureMesh", texture_args, "scene_texture.obj"):
        return out
    out.update(ok=True, textured_mesh=str(mvs / "scene_texture.obj"), mesh=str(mvs / mesh_file))
    return out
