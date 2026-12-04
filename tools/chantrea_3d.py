#!/usr/bin/env python3
"""chantrea-3d : des photos d'un objet réel à un modèle 3D prêt pour Godot (photogrammétrie, sur CPU).

    chantrea-3d import <dossier ou photos…> [--id objet001]     copie les photos, sans toucher aux originaux
    chantrea-3d import <vidéo> [--frames 80]                    un tour filmé : garde les images les plus nettes
    chantrea-3d analyze <id>                                    rapport de qualité des photos
    chantrea-3d reconstruct <id>                                alignement, maillage, détourage du sol, texture
    chantrea-3d optimize <id> [--height 0.35 | --longest 1.2]   finition Blender ; dimension réelle en mètres
    chantrea-3d export <id> [--name "Nom lisible"]              contrôle Godot et metadata.json
    chantrea-3d publish <id> [--category mobilier]              ajout à la bibliothèque générique
    chantrea-3d run <dossier> [--id …] [--height …]             import, analyse, reconstruction, finition, export
    chantrea-3d status [<id>]                                   où en est chaque objet
    chantrea-3d doctor                                          état des outils et de la machine

Les données vivent sous `paths.data_root` (config/settings.yaml) : input/objects/<id>/ pour les photos,
workspace/<id>/ pour les intermédiaires, library/ pour les modèles publiés. Une étape déjà faite n'est pas
refaite. Avant chaque étape lourde : espace disque, mémoire disponible, alimentation, un seul calcul à la fois.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from processing import preflight, settings  # noqa: E402
from processing.image_analysis import importer  # noqa: E402


class Stop(Exception):
    """Arrêt propre d'une commande, avec un message pour l'utilisateur."""


def _dirs(cfg: dict, object_id: str) -> tuple[Path, Path]:
    return cfg["paths"]["input"] / object_id, cfg["paths"]["workspace"] / object_id


def _guard(cfg: dict, a, *, heavy: bool, writes: bool = True) -> dict:
    blocking, warnings, state = preflight.check(cfg, heavy=heavy, writes_data=writes)
    for w in warnings:
        print("attention :", w)
    if blocking:
        hard = [b for b in blocking if "mémoire disponible" not in b]
        if hard or not getattr(a, "force", False):
            raise Stop("arrêt avant de commencer :\n  - " + "\n  - ".join(blocking))
        print("attention (--force) :", "; ".join(blocking))
    return state


def _manifest(cfg: dict, object_id: str) -> dict:
    manifest = importer.read_manifest(_dirs(cfg, object_id)[0])
    if not manifest:
        raise Stop(f"objet inconnu : {object_id}. Commencer par : chantrea-3d import <dossier> --id {object_id}")
    return manifest


def _photo_key(manifest: dict) -> list[str]:
    return sorted(p["sha256"] for p in manifest["photos"])


def _read(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------- import
def _is_video(path: Path) -> bool:
    return path.is_file() and path.suffix.lower().lstrip(".") in importer.VIDEO_EXTENSIONS


def _video_frames(cfg: dict, a, videos: list[Path], object_id: str) -> tuple[Path, dict, list[dict]]:
    """Tire les images nettes des vidéos dans un dossier d'attente. Rend ce dossier, les provenances, les rapports."""
    from processing.image_analysis import video

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise Stop("ffmpeg et ffprobe sont nécessaires pour lire une vidéo")
    power = preflight.power()
    floor = cfg["resources"].get("min_battery_percent", 20)
    if power["on_ac"] is False and power["battery_percent"] is not None and power["battery_percent"] < floor:
        raise Stop(f"batterie à {power['battery_percent']} % sans secteur : pas d'extraction de vidéo vers le disque "
                   "de données (exFAT, sans journal). Brancher le chargeur.")
    staging = cfg["paths"]["cache"] / "video_frames" / object_id
    if staging.is_dir():   # reste d'un import interrompu : images que cette commande avait elle-même extraites
        shutil.rmtree(staging)
    origins, reports = {}, []
    for path in videos:
        try:
            report = video.frames_from_video(path, staging, count=a.frames, sample_fps=a.sample_fps)
        except (ValueError, RuntimeError) as exc:
            raise Stop(str(exc)) from None
        for frame in report["frames"]:
            origins[frame["name"]] = {"video": path.name, "time_s": frame["time_s"]}
        reports.append({k: v for k, v in report.items() if k != "frames"} | {"kept": len(report["frames"])})
    return staging, origins, reports


def cmd_import(cfg: dict, a) -> int:
    _guard(cfg, a, heavy=False)
    sources = [Path(s) for s in a.sources]
    first = sources[0]
    object_id = importer.slugify(a.id or (first.name if first.is_dir() else first.stem if _is_video(first)
                                          else first.parent.name))
    a.id = object_id
    accepted = {e.lower() for e in cfg["images"]["accepted_formats"]}
    videos = [s for s in sources if _is_video(s)]
    staging, origins, video_reports = None, None, []
    if videos:
        staging, origins, video_reports = _video_frames(cfg, a, videos, object_id)
        sources = [s for s in sources if not _is_video(s)] + [staging]
    try:
        manifest = importer.import_photos(sources, _dirs(cfg, object_id)[0], accepted, object_id=object_id,
                                          origins=origins)
    finally:
        if staging is not None and staging.is_dir():
            shutil.rmtree(staging)   # dossier d'attente de cette commande : les images sont dans original/
    if video_reports and manifest["photos"]:
        manifest.setdefault("videos", []).extend(video_reports)
        _write(_dirs(cfg, object_id)[0] / importer.MANIFEST, manifest)
    last = manifest["last_import"]
    print(f"objet « {object_id} » : {len(last['added'])} photo(s) ajoutée(s), {len(manifest['photos'])} au total")
    for d in last["duplicates"]:
        print(f"  déjà importée, non recopiée : {d['file']} (= {d['same_as']})")
    for i in last["ignored"]:
        print(f"  laissé de côté : {i['file']} ({i['reason']})")
    if not manifest["photos"]:
        raise Stop("aucune photo acceptée dans la source ("
                   + ", ".join(sorted(accepted)) + ")")
    print(f"suite : chantrea-3d analyze {object_id}")
    return 0


# --------------------------------------------------------------------------------------------------------- analyze
def _analysis(cfg: dict, object_id: str, *, refresh: bool, quiet: bool = False) -> dict:
    from processing.image_analysis import quality

    manifest = _manifest(cfg, object_id)
    object_dir = _dirs(cfg, object_id)[0]
    path = object_dir / "analysis.json"
    report = _read(path)
    if report and not refresh and report.get("photo_key") == _photo_key(manifest):
        return report
    img = cfg["images"]
    report = quality.analyze_set([object_dir / "original" / p["name"] for p in manifest["photos"]],
                                 min_count=img["min_count"], recommended_count=img["recommended_count"],
                                 max_side_px=img["max_side_px"], log=(lambda *_: None) if quiet else print)
    report["id"], report["photo_key"] = object_id, _photo_key(manifest)
    _write(path, report)
    return report


def cmd_analyze(cfg: dict, a) -> int:
    from processing.image_analysis import quality

    _guard(cfg, a, heavy=False)
    report = _analysis(cfg, a.id, refresh=True)
    print(quality.format_report(report))
    print("rapport :", _dirs(cfg, a.id)[0] / "analysis.json")
    if report["verdict"] == "bloquant":
        return 1
    print(f"suite : chantrea-3d reconstruct {a.id}")
    return 0


# ----------------------------------------------------------------------------------------------------- reconstruct
def cmd_reconstruct(cfg: dict, a) -> int:
    from processing import chain
    from processing.image_analysis import prepare, quality
    from processing.photogrammetry import openmvs

    state = _guard(cfg, a, heavy=True)
    if not shutil.which("docker") or not openmvs.image_available():
        raise Stop("Docker ou l'image OpenMVS manque : chantrea-3d doctor")
    manifest = _manifest(cfg, a.id)
    object_dir, work = _dirs(cfg, a.id)
    analysis = _analysis(cfg, a.id, refresh=False)
    if analysis["verdict"] == "bloquant" and not a.force:
        print(quality.format_report(analysis))
        raise Stop("l'analyse des photos bloque la reconstruction (--force pour essayer quand même)")
    usable = {p["name"] for p in analysis["photos"] if p["readable"] and (p["use"] or a.all_photos)}
    photos = [p for p in manifest["photos"] if p["name"] in usable]
    if len(photos) < 3:
        raise Stop(f"{len(photos)} photo(s) utilisable(s) : il en faut au moins 3 pour un alignement")

    report_path = work / "report.json"
    report = chain.load_report(report_path)
    max_side = cfg["images"]["max_side_px"]
    old = report.get("photos", {}).get("fingerprint")
    changed = bool(old) and old != prepare.planned_fingerprint(photos, max_side=max_side)
    if changed and not a.restart:
        raise Stop("le lot de photos a changé depuis la dernière reconstruction : relancer avec --restart "
                   "(les intermédiaires de cet objet, sfm/ et export/, seront refaits)")
    if a.restart:   # intermédiaires de cet objet, produits par cette commande
        for sub in ("sfm", "export", "game_textures"):
            if (work / sub).is_dir():
                shutil.rmtree(work / sub)
        report = {}
    prepared = prepare.prepare(photos, object_dir / "original", work, max_side=max_side, log=lambda *_: None)
    print(f"préparation : {prepared['count']} photo(s), {prepared['made']} écrite(s), {prepared['reused']} reprise(s)")

    threads = a.threads or int(cfg["resources"].get("max_threads", 12))
    memory = a.memory_gb or preflight.memory_budget_gib(cfg)
    report.update(id=a.id, work=str(work), started=time.strftime("%Y-%m-%d %H:%M:%S"), threads=threads,
                  memory_limit_gb=memory, machine=dict(chain.machine_state(), **state))
    report["photos"] = {"imported": len(manifest["photos"]), "used": len(photos),
                        "fingerprint": prepared["fingerprint"], "single_camera": analysis["single_camera"],
                        "analysis_verdict": analysis["verdict"]}
    report.setdefault("stages", {})
    for stale in ("blender", "godot"):   # la reconstruction repart : la finition et l'export devront suivre
        report["stages"].pop(stale, None)
    _invalidate_export(work, report)
    print(f"reconstruction de « {a.id} » : {len(photos)} photos, {threads} fils, {memory} Gio au plus")
    t = time.perf_counter()
    with preflight.heavy_job_lock():
        ok = chain.reconstruct(work / "images", work, report, lambda: _write(report_path, report), threads=threads,
                               memory_gb=memory, max_image_size=cfg["images"]["max_side_px"],
                               resolution_level=a.resolution_level, refine=a.refine, keep_ground=a.keep_ground,
                               single_camera=analysis["single_camera"], align_only=a.align_only)
    report["reconstruct_seconds"] = round(time.perf_counter() - t, 1)
    report["reconstructed"] = ok and not a.align_only
    _write(report_path, report)
    sfm = report["stages"].get("sfm", {})
    partial = sfm.get("ok") and sfm["registered"] < sfm["images"]
    if sfm.get("ok") and (a.align_only or sfm.get("models", 1) > 1 or not ok):
        groups = sorted(sfm.get("model_images", {}).values(), key=len, reverse=True)
        print(f"photos alignées : {sfm['registered']} sur {sfm['images']}, en {len(groups)} groupe(s)")
        for i, names in enumerate(groups, start=1):
            print(f"  groupe {i} ({len(names)} photos) : " + ", ".join(names))
        alone = sorted(set(sfm.get("unregistered", [])) - {n for g in groups for n in g})
        if alone:
            print(f"  dans aucun groupe ({len(alone)}) : " + ", ".join(alone))
    if not ok:
        return 1
    if a.align_only:
        print(f"alignement seul terminé en {report['reconstruct_seconds']} s. Pour la suite : "
              f"chantrea-3d reconstruct {a.id}")
        return 0
    if partial and sfm.get("models", 1) == 1:   # sinon déjà listées avec les groupes
        print(f"attention : {sfm['images'] - sfm['registered']} photo(s) non alignée(s) : "
              + ", ".join(sfm["unregistered"]))
    gap = report["stages"]["coverage"]["largest_azimuth_gap_deg"]
    if gap > 60:
        print(f"attention : un secteur de {gap:.0f}° autour de l'objet n'est vu par aucune photo ; "
              "cette face sera absente ou déformée")
    print(f"reconstruction terminée en {report['reconstruct_seconds']} s. Suite : chantrea-3d optimize {a.id}"
          " [--height <mètres>]")
    return 0


# -------------------------------------------------------------------------------------------------------- optimize
def _invalidate_export(work: Path, report: dict) -> None:
    """Les GLB vont changer : la fiche de l'export précédent ne les décrit plus, elle est retirée."""
    report.pop("exported", None)
    (work / "export" / "metadata.json").unlink(missing_ok=True)


def _report(cfg: dict, object_id: str, needs: str) -> tuple[dict, Path, Path]:
    from processing import chain

    _manifest(cfg, object_id)
    work = _dirs(cfg, object_id)[1]
    report_path = work / "report.json"
    report = chain.load_report(report_path)
    done = {"reconstruct": bool(report.get("reconstructed")),
            "optimize": bool(report.get("stages", {}).get("blender", {}).get("ok"))}
    if not done[needs]:
        raise Stop(f"l'étape {needs} n'est pas faite pour « {object_id} » : chantrea-3d {needs} {object_id}")
    return report, report_path, work


def cmd_optimize(cfg: dict, a) -> int:
    from processing import chain

    _guard(cfg, a, heavy=True)
    if not shutil.which("blender"):
        raise Stop("Blender introuvable : chantrea-3d doctor")
    report, report_path, work = _report(cfg, a.id, "reconstruct")
    scale_args: list[str] = []
    if a.height and a.longest:
        raise Stop("donner --height ou --longest, pas les deux")
    if a.height:
        scale_args = ["--scale-height", str(a.height)]
    elif a.longest:
        scale_args = ["--scale-longest", str(a.longest)]
    _invalidate_export(work, report)
    with preflight.heavy_job_lock():
        ok = chain.optimize(work, report, lambda: _write(report_path, report), game_triangles=a.game_triangles,
                            game_texture=a.game_texture, scale_args=scale_args)
    if not ok:
        return 1
    stats = report["stages"]["blender"]["stats"]
    x, y, z = stats["bbox_size"]
    if stats["scale"]["known"]:
        print(f"taille : {x:.3f} × {y:.3f} m au sol, {z:.3f} m de haut ({stats['scale']['basis']} = "
              f"{stats['scale']['metres']} m)")
    else:
        print(f"taille : {x:.3f} × {y:.3f} × {z:.3f} en unités de la reconstruction. L'échelle réelle est inconnue : "
              "relancer avec --height <mètres> ou --longest <mètres> pour la fixer.")
    print(f"suite : chantrea-3d export {a.id}")
    return 0


# ---------------------------------------------------------------------------------------------------------- export
def cmd_export(cfg: dict, a) -> int:
    from exporters import library
    from processing import chain

    _guard(cfg, a, heavy=False)
    report, report_path, work = _report(cfg, a.id, "optimize")
    ok = chain.godot_check(work, report, lambda: _write(report_path, report),
                           godot=str(Path(cfg["godot"]["executable"]).expanduser()))
    manifest = _manifest(cfg, a.id)
    previous = _read(work / "export" / "metadata.json") or {}
    meta = library.build_metadata(a.id, report, name=a.name or previous.get("name"),
                                  analysis=_read(_dirs(cfg, a.id)[0] / "analysis.json"),
                                  photos_imported=len(manifest["photos"]))
    _write(work / "export" / "metadata.json", meta)
    report["workspace_gib"] = chain.dir_size_gib(work)
    report["exported"] = ok
    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _write(report_path, report)
    if not ok:
        print("ÉCHEC : Godot ne charge pas correctement le modèle ; il ne peut pas être publié")
        return 1
    print(f"export de « {a.id} » : {meta['triangles']['high']} triangles (complet), {meta['triangles']['game']} (jeu), "
          f"texture jeu {meta['textures']['game']}, taille {meta['size']} en {meta['unit']}")
    print("dossier :", work / "export")
    print(f"suite : chantrea-3d publish {a.id} [--category …]")
    return 0


# --------------------------------------------------------------------------------------------------------- publish
def cmd_publish(cfg: dict, a) -> int:
    from exporters import library

    _guard(cfg, a, heavy=False)
    _manifest(cfg, a.id)
    work = _dirs(cfg, a.id)[1]
    try:
        entry = library.publish(work / "export", cfg["paths"]["library"], category=a.category, name=a.name,
                                replace=a.replace)
    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        raise Stop(str(exc)) from None
    print(f"« {entry['id']} » publié dans la bibliothèque : {cfg['paths']['library'] / entry['path']}")
    print("catalogue :", cfg["paths"]["library"] / "index.json")
    return 0


# ------------------------------------------------------------------------------------------------------------- run
def cmd_run(cfg: dict, a) -> int:
    for step in (cmd_import, cmd_analyze, cmd_reconstruct, cmd_optimize, cmd_export):
        print(f"\n=== {step.__name__[4:]} ===")
        code = step(cfg, a)
        if code != 0 and not (step is cmd_analyze and a.force):
            return code
    return 0


# ---------------------------------------------------------------------------------------------------------- status
def _object_status(cfg: dict, object_id: str) -> dict:
    object_dir, work = _dirs(cfg, object_id)
    manifest = importer.read_manifest(object_dir) or {"photos": []}
    analysis = _read(object_dir / "analysis.json")
    report = _read(work / "report.json") or {}
    stages = report.get("stages", {})
    published = _read(cfg["paths"]["library"] / "objects" / object_id / "metadata.json")
    return {"id": object_id, "photos": len(manifest["photos"]),
            "analyze": None if not analysis else f"{analysis['verdict']} ({analysis['usable']}/{analysis['count']})",
            "reconstruct": report.get("reconstructed"),
            "optimize": stages.get("blender", {}).get("ok"),
            "export": report.get("exported") if (work / "export" / "metadata.json").is_file() else None,
            "publish": None if not published else published.get("published")}


def cmd_status(cfg: dict, a) -> int:
    _guard(cfg, a, heavy=False, writes=False)
    root = cfg["paths"]["input"]
    ids = [a.id] if a.id else sorted(p.name for p in root.iterdir() if (p / importer.MANIFEST).is_file()) \
        if root.is_dir() else []
    if not ids:
        print("aucun objet importé. Commencer par : chantrea-3d import <dossier de photos>")
        return 0

    def mark(v):
        return "—" if v is None else "oui" if v is True else "ÉCHEC" if v is False else str(v)

    for object_id in ids:
        s = _object_status(cfg, object_id)
        print(f"{s['id']} : {s['photos']} photo(s) | analyse {mark(s['analyze'])} | reconstruction "
              f"{mark(s['reconstruct'])} | finition {mark(s['optimize'])} | export {mark(s['export'])} | "
              f"publié {mark(s['publish'])}")
    return 0


# ---------------------------------------------------------------------------------------------------------- doctor
def cmd_doctor(cfg: dict, a) -> int:
    import subprocess

    from processing.photogrammetry import openmvs

    ok = True

    def line(label: str, good: bool, detail: str = ""):
        nonlocal ok
        ok = ok and good
        print(f"{'OK    ' if good else 'MANQUE'}  {label}{' : ' + detail if detail else ''}")

    blocking, warnings, state = preflight.check(cfg, heavy=True)
    line("disque de données", cfg["paths"]["data_root"].is_dir(), str(cfg["paths"]["data_root"])
         + (f", {state['free_data_gib']} Gio libres" if "free_data_gib" in state else ""))
    if "free_system_gib" in state:
        line("disque interne", state["free_system_gib"] >= cfg["resources"].get("min_free_system_disk_gb", 5),
             f"{state['free_system_gib']} Gio libres")
    if "available_ram_gib" in state:
        line("mémoire disponible", state["available_ram_gib"] >= cfg["resources"].get("min_available_ram_gb", 6),
             f"{state['available_ram_gib']} Gio (budget d'un traitement : {preflight.memory_budget_gib(cfg)} Gio)")
    if state.get("battery_percent") is not None:
        print(f"        alimentation : {'secteur' if state.get('on_ac') else 'batterie'}, {state['battery_percent']} %")
    try:
        import pycolmap
        line("pycolmap", True, pycolmap.__version__)
    except Exception as exc:
        line("pycolmap", False, str(exc))
    line("Docker", bool(shutil.which("docker")))
    line("image OpenMVS", bool(shutil.which("docker")) and openmvs.image_available(), openmvs.IMAGE)
    blender = shutil.which("blender")
    version = subprocess.run([blender, "--version"], capture_output=True, text=True).stdout.splitlines()[0] \
        if blender else ""
    line("Blender", bool(blender), version)
    godot = Path(cfg["godot"]["executable"]).expanduser()
    version = subprocess.run([str(godot), "--version"], capture_output=True, text=True).stdout.strip() \
        if godot.is_file() else ""
    line("Godot", godot.is_file(), version)
    for w in warnings:
        print("attention :", w)
    for b in blocking:
        print("bloquant  :", b)
    return 0 if ok and not blocking else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="chantrea-3d", description=__doc__.split("\n")[0],
                                 epilog="Détail des étapes : chantrea-3d <commande> --help")
    sub = ap.add_subparsers(dest="command", required=True)

    def reconstruct_options(p):
        p.add_argument("--threads", type=int, help="fils de calcul (défaut : resources.max_threads)")
        p.add_argument("--memory-gb", type=float, help="plafond de mémoire (défaut : selon la mémoire disponible)")
        p.add_argument("--resolution-level", type=int, default=1, help="nuage dense : 0 pleine taille, 1 moitié")
        p.add_argument("--refine", action="store_true", help="affinage du maillage par OpenMVS (long)")
        p.add_argument("--keep-ground", action="store_true", help="ne pas retirer le sol")
        p.add_argument("--all-photos", action="store_true", help="garder aussi les photos écartées par l'analyse")
        p.add_argument("--align-only", action="store_true",
                       help="s'arrêter après l'alignement : dit quelles photos se raccordent entre elles")
        p.add_argument("--restart", action="store_true",
                       help="refaire depuis l'alignement (à utiliser aussi après un changement d'option)")
        p.add_argument("--force", action="store_true", help="passer outre l'analyse bloquante ou la mémoire juste")

    def optimize_options(p):
        p.add_argument("--height", type=float, help="hauteur réelle de l'objet au-dessus du sol, en mètres")
        p.add_argument("--longest", type=float, help="plus grande dimension réelle de l'objet, en mètres")
        p.add_argument("--game-triangles", type=int, default=5000)
        p.add_argument("--game-texture", type=int, default=1024)

    def import_options(p):
        p.add_argument("--frames", type=int, default=80, help="vidéo : nombre d'images à garder (défaut 80)")
        p.add_argument("--sample-fps", type=float, default=6.0,
                       help="vidéo : images examinées par seconde pour choisir les plus nettes (défaut 6)")

    p = sub.add_parser("import", help="copier les photos d'un objet, ou tirer les images nettes d'une vidéo")
    p.add_argument("sources", nargs="+", help="dossier de photos, photos, ou vidéo d'un tour de l'objet")
    p.add_argument("--id", help="identifiant de l'objet (défaut : nom du dossier ou de la vidéo)")
    import_options(p)
    p.set_defaults(func=cmd_import)
    p = sub.add_parser("analyze", help="rapport de qualité des photos")
    p.add_argument("id")
    p.set_defaults(func=cmd_analyze)
    p = sub.add_parser("reconstruct", help="alignement, maillage, détourage du sol, texture")
    p.add_argument("id")
    reconstruct_options(p)
    p.set_defaults(func=cmd_reconstruct)
    p = sub.add_parser("optimize", help="finition Blender : nettoyage, échelle, version jeu, aperçu")
    p.add_argument("id")
    optimize_options(p)
    p.add_argument("--force", action="store_true", help="passer outre la mémoire juste")
    p.set_defaults(func=cmd_optimize)
    p = sub.add_parser("export", help="contrôle Godot et metadata.json")
    p.add_argument("id")
    p.add_argument("--name", help="nom lisible de l'objet")
    p.set_defaults(func=cmd_export)
    p = sub.add_parser("publish", help="ajouter le modèle à la bibliothèque générique")
    p.add_argument("id")
    p.add_argument("--category")
    p.add_argument("--name")
    p.add_argument("--replace", action="store_true", help="remplacer un objet déjà publié")
    p.set_defaults(func=cmd_publish)
    p = sub.add_parser("run", help="import, analyse, reconstruction, finition et export à la suite")
    p.add_argument("sources", nargs="+")
    p.add_argument("--id")
    p.add_argument("--name")
    import_options(p)
    reconstruct_options(p)
    optimize_options(p)
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("status", help="où en est chaque objet")
    p.add_argument("id", nargs="?")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("doctor", help="état des outils et de la machine")
    p.set_defaults(func=cmd_doctor)

    a = ap.parse_args(argv)
    try:
        return a.func(settings.load(), a)
    except Stop as stop:
        print(stop)
        return 2
    except preflight.Busy as busy:
        print(busy)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
