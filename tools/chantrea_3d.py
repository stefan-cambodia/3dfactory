#!/usr/bin/env python3
"""chantrea-3d : des photos d'un objet réel à un modèle 3D prêt pour Godot (photogrammétrie, sur CPU).

    chantrea-3d import <dossier, photos ou .zip…> [--id …]      copie les photos, sans toucher aux originaux
    chantrea-3d import <vidéo> [--frames 80]                    un tour filmé : garde les images les plus nettes
    chantrea-3d analyze <id>                                    rapport de qualité des photos
    chantrea-3d reconstruct <id>                                alignement, maillage, détourage du sol, texture
    chantrea-3d optimize <id> [--height 0.35 | --longest 1.2]   finition Blender ; dimension réelle en mètres
    chantrea-3d crop <id> [--remove x0,y0,z0,x1,y1,z1] [--keep …] [--clear]   découpe par boîtes, appliquée à la finition
    chantrea-3d export <id> [--name "Nom lisible"]              contrôle Godot et metadata.json
    chantrea-3d publish <id> [--category mobilier]              ajout à la bibliothèque générique
    chantrea-3d recipe <id ou dossier> [--height 2.4]          adaptateur 3D Buggy : recette de pièces simples
    chantrea-3d model <fichier.blend|.glb|.obj|.fbx…>         modèle déjà fait : finition, contrôle Godot
    chantrea-3d locate <id ou dossier> [--osm] [--pick …]      position sur la Terre (GPS, OpenStreetMap, saisie)
    chantrea-3d send <id ou dossier>                           recette et position vers l'éditeur de circuits
    chantrea-3d scout [trajet…] [--within 50]                  ce qu'OpenStreetMap connaît le long des trajets (sans réseau)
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
import os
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
            report = video.frames_from_video(path, staging, count=a.frames, sample_fps=a.sample_fps,
                                             undistort=not getattr(a, "no_undistort", False),
                                             crop_bottom=getattr(a, "crop_bottom", 0.0) or 0.0)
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
    object_id = importer.slugify(a.id or (first.name if first.is_dir() else first.stem
                                          if _is_video(first) or first.suffix.lower() == ".zip"
                                          else first.parent.name))
    a.id = object_id
    accepted = {e.lower() for e in cfg["images"]["accepted_formats"]}
    zips = [s for s in sources if s.is_file() and s.suffix.lower() == ".zip"]
    zip_staging = None
    if zips:
        zip_staging = cfg["paths"]["cache"] / "zip_photos" / object_id
        if zip_staging.is_dir():   # reste d'un import interrompu de cette même commande
            shutil.rmtree(zip_staging)
        for z in zips:
            try:
                r = importer.extract_zip(z, zip_staging, accepted)
            except (ValueError, OSError) as exc:
                raise Stop(f"archive illisible : {exc}") from None
            print(f"archive {r['archive']} : {r['photos']} photo(s) ; {len(r['ignored'])} autre(s) fichier(s) laissé(s)")
        sources = [s for s in sources if s not in zips] + [zip_staging]
    videos = [s for s in sources if _is_video(s)]
    staging, origins, video_reports = None, None, []
    if videos:
        staging, origins, video_reports = _video_frames(cfg, a, videos, object_id)
        sources = [s for s in sources if not _is_video(s)] + [staging]
    try:
        manifest = importer.import_photos(sources, _dirs(cfg, object_id)[0], accepted, object_id=object_id,
                                          origins=origins)
    finally:
        for wait in (staging, zip_staging):
            if wait is not None and wait.is_dir():
                shutil.rmtree(wait)   # dossier d'attente de cette commande : les images sont dans original/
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
    from processing import power_watch

    def hard_exit(reason):   # arrêt immédiat pendant une étape de pycolmap : le rapport dit où on en était
        report["stopped"] = {"reason": reason, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "immediate": True}
        report["reconstructed"] = False
        _write(report_path, report)

    report.pop("stopped", None)
    watch = power_watch.BatteryWatch(stop_percent=cfg["resources"].get("stop_battery_percent", 15),
                                     kill_percent=cfg["resources"].get("kill_battery_percent", 8),
                                     on_hard_exit=hard_exit)
    from processing import power_cost
    with preflight.heavy_job_lock(), watch, power_cost.Meter() as meter:
        ok = chain.reconstruct(work / "images", work, report, lambda: _write(report_path, report), threads=threads,
                               memory_gb=memory, max_image_size=cfg["images"]["max_side_px"],
                               resolution_level=a.resolution_level, refine=a.refine, keep_ground=a.keep_ground,
                               single_camera=analysis["single_camera"], align_only=a.align_only)
    # Coût réel en batterie, gardé dans le rapport ; `full` : rien n'a été repris d'un calcul précédent.
    if cost := meter.result():
        cost["full"] = bool(ok and not a.align_only and chain.full_run(report["stages"]))
        report.setdefault("power", {})["reconstruct"] = cost
        print(power_cost.phrase(cost))
    stopped = report["stages"].get("sfm", {}).get("stopped") or report["stages"].get("openmvs", {}).get("stopped")
    if stopped:
        report["stopped"] = {"reason": stopped, "at": time.strftime("%Y-%m-%d %H:%M:%S")}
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
    if stopped:
        print(f"ARRÊT : {stopped}. Les étapes finies sont gardées. Une fois la batterie rechargée : "
              f"chantrea-3d reconstruct {a.id}{' --force' if a.force else ''}")
        return power_watch.EXIT_CODE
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


def _previous_meta(cfg: dict, object_id: str, work: Path) -> dict:
    """Fiche dont l'export reprend le nom, la ville et la position choisie. La finition retire celle de l'export
    (ses GLB changent) : on prend alors la fiche publiée, sinon un modèle refait à une autre échelle perdait son nom
    OpenStreetMap et retombait sur le GPS des photos (vu le 10 décembre sur le rond-point)."""
    return (_read(work / "export" / "metadata.json")
            or _read(cfg["paths"]["library"] / "objects" / object_id / "metadata.json") or {})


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
    from processing import power_cost
    with preflight.heavy_job_lock(), power_cost.Meter() as meter:
        ok = chain.optimize(work, report, lambda: _write(report_path, report), game_triangles=a.game_triangles,
                            game_texture=a.game_texture, scale_args=scale_args)
    if cost := meter.result():
        report.setdefault("power", {})["optimize"] = cost
        _write(report_path, report)
        print(power_cost.phrase(cost))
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


# ------------------------------------------------------------------------------------------------------------ crop
def cmd_crop(cfg: dict, a) -> int:
    """Boîtes de découpe, dans le repère du modèle fini (mètres si l'échelle est connue, Y vers le haut, sol à 0).

    Sans option : les montre. --remove / --keep : ajoute des boîtes ; --clear : les retire toutes. La découpe
    s'applique à la prochaine finition (chantrea-3d optimize), sur le maillage d'origine.
    """
    from processing.optimization import crop

    _guard(cfg, a, heavy=False)
    report, _path, work = _report(cfg, a.id, "optimize")
    st = crop.state(work, report)
    boxes = [] if a.clear else list(st["boxes"])
    for mode, specs in (("remove", a.remove or []), ("keep", a.keep or [])):
        for spec in specs:
            try:
                v = [float(x) for x in spec.split(",")]
            except ValueError:
                raise Stop(f"boîte illisible : {spec!r} (attendu x0,y0,z0,x1,y1,z1)")
            if len(v) != 6:
                raise Stop(f"boîte illisible : {spec!r} (attendu x0,y0,z0,x1,y1,z1)")
            boxes.append({"mode": mode, "min": [min(v[i], v[i + 3]) for i in range(3)],
                          "max": [max(v[i], v[i + 3]) for i in range(3)]})
    if a.clear or a.remove or a.keep:
        try:
            st = crop.save_view_boxes(work, report, boxes)
        except ValueError as exc:
            raise Stop(str(exc))
    if st["stale"]:
        print(st["stale"])
    word = {"remove": "retirer", "keep": "garder"}
    for i, b in enumerate(st["boxes"], 1):
        lo, hi = b["min"], b["max"]
        print(f"{i}. {word[b['mode']]} : x {lo[0]:.3f} à {hi[0]:.3f}, y {lo[1]:.3f} à {hi[1]:.3f}, "
              f"z {lo[2]:.3f} à {hi[2]:.3f}")
    if not st["boxes"]:
        print("aucune boîte de découpe")
    if m := st["in_model"]:
        print(f"modèle actuel : {m['faces_removed']} faces retirées par {m['boxes']} boîte(s)")
    if st["pending"]:
        print(f"suite : chantrea-3d optimize {a.id} (avec la même --height) pour appliquer la découpe")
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
    previous = _previous_meta(cfg, a.id, work)
    meta = library.build_metadata(a.id, report, name=a.name or previous.get("name"),
                                  analysis=_read(_dirs(cfg, a.id)[0] / "analysis.json"),
                                  photos_imported=len(manifest["photos"]))
    from exporters import buggy
    if kept := buggy.carry_over(previous, work / "export"):
        meta["adapters"] = {buggy.TARGET: kept}
    # Où est l'objet : une seule position tirée du GPS des originaux (rien n'est recopié des photos elles-mêmes).
    from processing import geolocation
    originals = [_dirs(cfg, a.id)[0] / "original" / p["name"] for p in manifest["photos"]]
    gps = geolocation.estimate(geolocation.read_positions(originals), len(originals))
    if gps:
        gps["first_photo"] = manifest["photos"][0]["name"]
    for key in ("place", "names", "name_from", "name_source", "name_previous", "wikidata"):
        if key in previous and not (a.name and key.startswith("name")):
            meta[key] = previous[key]
    if a.name:
        meta["name_source"] = "donné à l'export"
    # Le choix fait avant (OpenStreetMap, saisie, cap) est gardé ; seule la mesure GPS est refaite.
    old = previous.get("location") or {}
    location = {k: old[k] for k in ("osm", "manual", "pick", "heading") if k in old and "gps" in old}
    location["gps"] = gps
    geolocation.resolve(location)
    if location.get("lat") is not None:
        meta["location"] = location
        if gps:
            print(f"position GPS : {gps['distinct_fixes']} position(s) distincte(s) sur {gps['photos_with_gps']} "
                  f"photo(s), à ±{gps['uncertainty_m']:g} m ; retenue : {location['source']}")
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
    meta = None
    if "/" in a.id:
        # Dossier d'un modèle importé (fiche dans export/) ou généré (fiche à côté : refaite ici pour la bibliothèque).
        from exporters import buggy
        from exporters.godot import check
        try:
            export, meta_path, folder_meta = buggy.model_folder(cfg, a.id)
        except FileNotFoundError as exc:
            raise Stop(str(exc)) from None
        if meta_path.parent != export:
            godot_exe = str(Path(cfg["godot"]["executable"]).expanduser())
            godot = {n: check.check_glb(export / n, godot_exe) for n in ("model_high.glb", "model_game.glb")}
            meta = library.generated_metadata(folder_meta, export, importer.slugify(export.parent.name), godot)
    else:
        _manifest(cfg, a.id)
        export = _dirs(cfg, a.id)[1] / "export"
    try:
        entry = library.publish(export, cfg["paths"]["library"], category=a.category, name=a.name,
                                replace=a.replace, meta=meta, credit=cfg.get("credit") or "Chantrea Systems")
    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        raise Stop(str(exc)) from None
    print(f"« {entry['id']} » publié dans la bibliothèque : {cfg['paths']['library'] / entry['path']}")
    print("catalogue :", cfg["paths"]["library"] / "index.json")
    return 0


# ---------------------------------------------------------------------------------------------- locate, send
def _local_osm(cfg: dict, a, lat: float, lon: float) -> tuple[Path, dict] | None:
    """L'extrait local d'OpenStreetMap et ce qu'on en a tiré, s'il peut servir pour cette position.

    None : pas d'extrait indiqué ou trouvé, `--overpass` demandé, ou position hors de l'emprise de l'extrait.
    """
    from processing import osm_extract

    extract = (cfg.get("osm") or {}).get("extract")
    if not extract or getattr(a, "overpass", False):
        return None
    path = Path(os.path.expanduser(str(extract)))
    if not path.is_file():
        print(f"attention : extrait OpenStreetMap introuvable ({path.name}) : recherche en ligne")
        return None
    try:
        data = osm_extract.landmarks(path, cfg["paths"]["cache"] / "osm")
    except (OSError, ValueError) as exc:
        print(f"attention : extrait OpenStreetMap illisible ({exc}) : recherche en ligne")
        return None
    if not osm_extract.covers(data.get("extract"), lat, lon):
        print(f"attention : position hors de l'extrait {path.name} : recherche en ligne")
        return None
    return path, data


def cmd_locate(cfg: dict, a) -> int:
    """Position de l'objet sur la Terre : GPS des photos, recalage OpenStreetMap, choix, saisie, cap."""
    from exporters import buggy
    from processing import geolocation, osm_extract, osm_snap

    _guard(cfg, a, heavy=False)
    try:
        export, meta_path, meta = buggy.model_folder(cfg, a.ref)
    except FileNotFoundError as exc:
        raise Stop(str(exc)) from None
    loc = dict(meta.get("location") or {})
    if a.photos:
        # Photos du lieu données à la main : pour un modèle importé ou construit, qui n'a pas de lot de photos.
        photos = geolocation.photo_files([Path(p).expanduser() for p in a.photos])
        gps = geolocation.from_photos(photos)
        if not gps:
            raise Stop(f"--photos : aucune position GPS dans {len(photos)} photo(s) (WhatsApp et Telegram la retirent)")
        loc["gps"] = gps
        if loc.get("pick") not in ("osm", "manual"):
            loc["pick"] = "gps"
        print(f"GPS de {gps['photos_with_gps']} photo(s) sur {gps['photos']} : ±{gps['uncertainty_m']:g} m")
    elif "gps" not in loc and meta.get("method") == "photogrammétrie" and meta.get("id"):
        manifest = _manifest(cfg, meta["id"])
        originals = [_dirs(cfg, meta["id"])[0] / "original" / p["name"] for p in manifest["photos"]]
        loc["gps"] = geolocation.estimate(geolocation.read_positions(originals), len(originals))
        if loc["gps"]:
            loc["gps"]["first_photo"] = manifest["photos"][0]["name"]
    elif not loc.get("gps") and meta.get("source_photos"):
        # Modèle généré : il se place d'après les photos dont il est tiré.
        loc["gps"] = geolocation.from_photos(meta["source_photos"])
        if loc["gps"]:
            print(f"GPS des photos sources : {loc['gps']['photos_with_gps']} sur {loc['gps']['photos']}, "
                  f"±{loc['gps']['uncertainty_m']:g} m")
    if a.at:
        try:
            lat, lon = (float(x) for x in a.at.replace(" ", "").split(","))
        except ValueError:
            raise Stop("--at attend « latitude,longitude », en degrés décimaux") from None
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise Stop("--at : position hors de la Terre")
        loc["manual"], loc["pick"] = {"lat": lat, "lon": lon, "uncertainty_m": 1.0}, "manual"
    if a.osm:
        centre = loc.get("gps") or loc.get("manual") or ({"lat": loc["lat"], "lon": loc["lon"]} if "lat" in loc else None)
        if not centre:
            raise Stop("pas de position de départ : photos sans GPS ; donner --at latitude,longitude")
        unc = (loc.get("gps") or {}).get("uncertainty_m") or 15.0
        url = (cfg.get("osm") or {}).get("overpass_url") or osm_snap.DEFAULT_URL
        local = _local_osm(cfg, a, centre["lat"], centre["lon"])
        if local:
            ex = local[1].get("extract") or {}
            print(f"OpenStreetMap : recherche dans un rayon de {unc + 25:g} m (extrait local {ex.get('file')}, "
                  f"données du {ex.get('data_date') or 'date inconnue'} ; aucune requête)")
            found = osm_snap.search(centre["lat"], centre["lon"], unc, cache_dir=None, local=local[1])
        else:
            print(f"OpenStreetMap : recherche dans un rayon de {unc + 25:g} m ({url})")
            try:
                found = osm_snap.search(centre["lat"], centre["lon"], unc, cache_dir=cfg["paths"]["cache"] / "osm", url=url)
            except OSError as exc:
                raise Stop(f"OpenStreetMap injoignable : {exc}") from None
        found["chosen"] = found["auto"]
        loc["osm"] = found
        if found["auto"] and not a.at:
            loc["pick"] = "osm"
        for c in found["candidates"]:
            print(f"  {c['element']:>18}  {c['what']:<22} {c['distance_m']:>6g} m  {c.get('name') or ''}")
        if not found["candidates"]:
            print("  aucun élément qui puisse être l'objet")
        elif not found["auto"]:
            print(f"  aucun dans le rayon d'incertitude ({unc:g} m) : position GPS gardée ; --pick <élément> pour choisir")
    if a.pick:
        if a.pick in ("gps", "manual"):
            if not loc.get(a.pick):
                raise Stop(f"pas de position {a.pick}")
            loc["pick"] = a.pick
        else:
            cands = (loc.get("osm") or {}).get("candidates") or []
            if a.pick not in {c["element"] for c in cands}:
                raise Stop(f"{a.pick} n'est pas parmi les candidats OpenStreetMap : relancer avec --osm")
            loc["osm"]["chosen"], loc["pick"] = a.pick, "osm"
    if a.heading is not None:
        loc["heading"] = None if a.heading.lower() in ("none", "route", "") else round(float(a.heading) % 360, 1)
    geolocation.resolve(loc)
    if loc.get("lat") is None:
        raise Stop("aucune position : photos sans GPS ; donner --at latitude,longitude")
    meta["location"] = loc
    # Nom : celui de l'élément OpenStreetMap retenu devient le nom de l'objet (une fois par élément choisi).
    chosen = next((c for c in (loc.get("osm") or {}).get("candidates", [])
                   if loc.get("source_kind") == "osm" and c["element"] == loc["osm"].get("chosen")), None)
    if chosen and chosen.get("name") and not a.keep_name and meta.get("name_from") != chosen["element"]:
        if meta.get("name") and meta.get("name") != chosen["name"]:
            meta["name_previous"] = meta["name"]
        meta.update(name=chosen["name"], names=chosen.get("names"), name_from=chosen["element"],
                    name_source=f"OpenStreetMap {chosen['element']}")
        if chosen.get("wikidata"):
            meta["wikidata"] = chosen["wikidata"]
        print(f"nom : « {chosen['name']} » (OpenStreetMap {chosen['element']})")
    if a.place or a.osm:
        url = (cfg.get("osm") or {}).get("overpass_url") or osm_snap.DEFAULT_URL
        local = _local_osm(cfg, a, loc["lat"], loc["lon"])
        if local:
            print("ville : limites administratives de l'extrait local (quelques secondes la première fois ; aucune requête)…")
            try:
                where = osm_extract.place(local[0], loc["lat"], loc["lon"], cfg["paths"]["cache"] / "osm")
            except (OSError, ValueError) as exc:
                where = None
                print(f"  ville non trouvée : extrait illisible ({exc})")
            else:
                if not where:
                    print("  ville non trouvée dans l'extrait" + (" : celle de la fiche est gardée" if meta.get("place") else ""))
        else:
            print("ville : limites administratives d'OpenStreetMap (requête lente, environ 40 s la première fois)…")
            try:
                where = osm_snap.place(loc["lat"], loc["lon"], cache_dir=cfg["paths"]["cache"] / "osm", url=url)
            except OSError as exc:
                where = None
                print(f"  ville non trouvée : OpenStreetMap injoignable ({exc})")
        if where:
            meta["place"] = where
            print(f"  {where.get('city')}, {where.get('province')}, {where.get('country')}")
    from exporters import library
    library._write_json(meta_path, meta)
    print(f"position retenue : {loc['lat']}, {loc['lon']} à ±{loc['uncertainty_m']:g} m ({loc['source']}) ; "
          f"cap : {'vers la route' if loc.get('heading') is None else str(loc['heading']) + '°'}")
    if meta.get("published") or (cfg["paths"]["library"] / "objects" / str(meta.get("id")) / "metadata.json").is_file():
        print("le modèle est dans la bibliothèque : le republier pour y porter la position")
    return 0


def _scout_routes(cfg: dict) -> list[Path]:
    """Les trajets nommés dans `scout.routes` (motifs avec * ; ~ et {data_root} développés)."""
    import glob

    found = []
    for pattern in (cfg.get("scout") or {}).get("routes") or []:
        pattern = os.path.expanduser(str(pattern).replace("{data_root}", str(cfg["paths"]["data_root"])))
        found.extend(Path(p) for p in sorted(glob.glob(pattern)))
    return found


def _video_sizes(report: dict) -> dict:
    """La définition de chaque vidéo où un élément repéré est devant la caméra : elle dit ce que vaut l'image."""
    from processing.image_analysis import video

    sizes = {}
    if not shutil.which("ffprobe"):
        return sizes
    for item in report["landmarks"]:
        for seen in item["routes"]:
            for view in seen.get("views") or []:
                if view["video"] not in sizes:
                    try:
                        info = video.probe(Path(view["video"]))
                        sizes[view["video"]] = {"width": info["width"], "height": info["height"]}
                    except (OSError, ValueError, RuntimeError, KeyError):
                        sizes[view["video"]] = None
    return {k: v for k, v in sizes.items() if v}


def cmd_scout(cfg: dict, a) -> int:
    """Ce qu'OpenStreetMap connaît le long des trajets : monuments, statues, ronds-points, lieux de culte."""
    from processing import osm_extract, route_scout

    extract = a.extract or (cfg.get("osm") or {}).get("extract")
    if not extract:
        raise Stop("pas d'extrait OpenStreetMap : `osm.extract` dans config/settings.yaml, ou --extract fichier.osm.pbf")
    files = [Path(p).expanduser() for p in a.routes] or _scout_routes(cfg)
    if not files:
        raise Stop("aucun trajet : en donner un (GeoJSON, GPX, trajectory.json), ou remplir `scout.routes` "
                   "dans config/settings.yaml")
    _guard(cfg, a, heavy=False)
    routes, names = [], set()
    for f in files:
        try:
            route = route_scout.load_route(f)
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            if a.routes:
                raise Stop(f"trajet illisible : {f} ({exc})") from None
            print(f"attention : trajet ignoré, illisible : {f.parent.name}/{f.name} ({type(exc).__name__})")
            continue
        base, n = route["name"], 2
        while route["name"] in names:
            route["name"], n = f"{base}-{n}", n + 1
        names.add(route["name"])
        routes.append(route)
    if not routes:
        raise Stop("aucun trajet lisible")
    within = a.within or (cfg.get("scout") or {}).get("within_m") or route_scout.DEFAULT_WITHIN_M
    try:
        data = osm_extract.landmarks(Path(extract), cfg["paths"]["cache"] / "osm")
    except (OSError, ValueError) as exc:
        raise Stop(str(exc)) from None
    report = route_scout.scout(routes, data, within_m=float(within), known=route_scout.models(cfg["paths"]["library"]))
    report["videos"] = _video_sizes(report)
    out = cfg["paths"]["workspace"] / "reperage" / "reperage.json"
    _write(out, report)
    for line in route_scout.summary(report, worship=a.worship):
        print(line)
    print(f"rapport (avec les positions, à garder hors du dépôt) : {out}")
    return 0


def cmd_situate(cfg: dict, a) -> int:
    """Situe une photo isolée dans la reconstruction d'un objet (pour mesurer sans erreur de perspective)."""
    from processing.photogrammetry import photo_in_model as pm

    _guard(cfg, a, heavy=False)
    work = cfg["paths"]["workspace"] / a.id
    problem = pm.situation_problem(work)
    if problem:
        raise Stop(f"{a.id} : {problem}")
    photo = Path(a.photo)
    if not photo.is_file():
        raise Stop(f"photo introuvable : {photo}")
    target = pm.situated_file(photo, work)
    if target.is_file() and not a.again:
        print(f"déjà située : {target}")
        return 0
    staging = cfg["paths"]["cache"] / "situate" / a.id
    try:
        loc = pm.locate(photo, work / "sfm", staging, exclude=a.exclude, threads=min(4, os.cpu_count() or 1))
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    loc |= {"photo": str(photo), "object": a.id, "made": time.strftime("%Y-%m-%dT%H:%M:%S")}
    target.parent.mkdir(exist_ok=True)
    tmp = target.with_name(target.name + ".part")
    tmp.write_text(json.dumps(loc, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, target)
    if not loc["ok"]:
        raise Stop(f"photo non située : {loc['reason']}")
    print(f"située : {target}")
    return 0


FRAMES_FOLDER = ("input", "images-video")   # images tirées des vidéos, sur le disque de données


def cmd_frame(cfg: dict, a) -> int:
    """Une image d'une vidéo, en pleine définition, redressée si c'est une GoPro."""
    from processing.image_analysis import video

    _guard(cfg, a, heavy=False)
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise Stop("ffmpeg et ffprobe sont nécessaires pour lire une vidéo")
    src = Path(a.video)
    if not src.is_file():
        raise Stop(f"vidéo introuvable : {src}")
    out = Path(a.out) if a.out else cfg["paths"]["data_root"].joinpath(*FRAMES_FOLDER)
    try:
        r = video.grab_frame(src, a.at, out, undistort=not a.raw)
    except (ValueError, RuntimeError) as exc:
        raise Stop(str(exc)) from None
    und = r["undistorted"]
    print(f"image : {r['path']}")
    print(f"  {src.name} à {r['time_s']} s, {r['size'][0]}×{r['size'][1]}"
          + (f", redressée (objectif GoPro, champ horizontal {und['horizontal_fov_deg']}°)" if und else
             f" ; {r['note']}" if r["note"] else ", telle quelle"))
    return 0


def _day(iso: str | None) -> str:
    """« 16/12 à 15 h 06 » (heure d'ici) d'une date ISO en temps universel, pour les messages."""
    import calendar
    try:
        t = time.localtime(calendar.timegm(time.strptime(iso or "", "%Y-%m-%dT%H:%M:%SZ")))
    except ValueError:
        return iso or "date inconnue"
    return time.strftime("%d/%m à %H h %M", t)


def cmd_send(cfg: dict, a) -> int:
    from exporters import circuit_editor

    _guard(cfg, a, heavy=False, writes=False)
    try:
        path, pkg = circuit_editor.send(cfg, a.ref, with_landmark=not a.no_landmark, again=a.again)
    except (OSError, ValueError) as exc:
        raise Stop(str(exc)) from None
    mark = pkg["landmark"]
    if pkg.get("_unchanged"):
        # Rien n'a changé depuis le dernier envoi : rien n'est réécrit, la réponse de l'éditeur est gardée.
        answer = pkg.get("taken") or pkg.get("refused") or {}
        print(f"déjà envoyé, rien n'a changé depuis : révision {pkg['revision']} du {_day(pkg.get('made'))} ({path})")
        if pkg.get("status") == "taken":
            print(f"  l'éditeur de circuits l'a prise le {_day(answer.get('date'))} : il n'y a rien à faire")
        elif pkg.get("status") == "refused":
            print(f"  l'éditeur de circuits l'a refusée le {_day(answer.get('date'))}"
                  + (f" : « {answer['note']} »" if answer.get("note") else ""))
        else:
            print("  elle attend dans l'éditeur de circuits : l'ouvrir, onglet Objets, encadré « Arrivés de la "
                  "Factory », bouton « Prendre ». Cela ne se fait pas ici.")
        print("  pour renvoyer quand même le même contenu : chantrea-3d send … --again")
        return 0
    print(f"envoyé à l'éditeur de circuits : {path} (révision {pkg['revision']})")
    print(f"  recette « {pkg['name']} » ({pkg['kind']}), {pkg['model']['parts']} pièces")
    print("  " + (f"monument à {mark['lat']}, {mark['lon']} ({pkg['position']['source']})" if mark
                  else "sans position : l'objet se posera à la main"))
    print(f"  git : {pkg['_git']}")
    print("  suite, dans l'éditeur de circuits : onglet Objets, encadré « Arrivés de la Factory », bouton « Prendre »")
    return 0


# ----------------------------------------------------------------------------------------------------------- model
def cmd_model(cfg: dict, a) -> int:
    from processing import model_import

    _guard(cfg, a, heavy=False)
    if not shutil.which("blender"):
        raise Stop("Blender introuvable : chantrea-3d doctor")
    source = Path(a.file).expanduser()
    model_id = importer.slugify(a.id or source.stem)
    try:
        with preflight.heavy_job_lock():
            meta = model_import.import_model(cfg, source, model_id=model_id, name=a.name,
                                             real_size=not a.unknown_scale, height=a.height, longest=a.longest,
                                             game_triangles=a.game_triangles, game_texture=a.game_texture,
                                             replace=a.replace)
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as exc:
        raise Stop(f"ÉCHEC : {exc}") from None
    s = meta["size"]
    print(f"modèle « {model_id} » : {meta['triangles']['high']} triangles (complet), {meta['triangles']['game']} (jeu), "
          f"{s['x']:.3f} × {s['z']:.3f} au sol, {s['y']:.3f} de haut ({meta['unit']}), {meta['seconds']} s")
    folder = f"workspace/{model_import.FOLDER}/{model_id}"
    print("dossier :", cfg["paths"]["data_root"] / folder)
    if not (meta["godot"]["high_loads"] and meta["godot"]["game_loads"]):
        print("ÉCHEC : Godot ne charge pas correctement le modèle ; il ne peut pas être publié")
        return 1
    print(f"suite : chantrea-3d publish {folder} [--category …]   ou   chantrea-3d recipe {folder}")
    return 0


def _refinished(cfg: dict, done: dict, what: str) -> None:
    """Compte rendu commun à scale et variant."""
    s, scale = done["size"], done["scale"] or {}
    rel = done["folder"].relative_to(cfg["paths"]["data_root"]).as_posix()
    unit = "m" if scale.get("known") else "unité du modèle, échelle réelle inconnue"
    print(f"{what} : {s[0]:.3f} × {s[2]:.3f} au sol, {s[1]:.3f} de haut ({unit}), finition en {done['seconds']} s")
    if scale.get("known"):
        print("  taille " + (f"donnée ({scale['basis']} : {scale['metres']:g} m)" if scale.get("metres")
                             else "reprise du modèle de départ") + ", pas mesurée : la forme reste inventée par l'IA")
    else:
        print("  sans taille réelle : chantrea-3d scale " + rel + " --height <mètres>")
    if done["recipe"] == "gardée":
        print("  recette 3D Buggy gardée : même modèle, à la taille qu'elle avait déjà")
    elif done["recipe"] == "à refaire":
        print(f"  recette 3D Buggy retirée, le modèle a changé : chantrea-3d recipe {rel}")
    print(f"dossier : {done['folder']}")
    print(f"suite : chantrea-3d publish {rel} --replace   (la bibliothèque reçoit le modèle à cette taille)")


def cmd_scale(cfg: dict, a) -> int:
    from processing import generated_model

    _guard(cfg, a, heavy=False)
    if not shutil.which("blender"):
        raise Stop("Blender introuvable : chantrea-3d doctor")
    try:
        with preflight.heavy_job_lock():
            done = generated_model.refinish(cfg, a.ref, height=a.height, longest=a.longest,
                                            game_triangles=a.game_triangles, game_texture=a.game_texture)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        raise Stop(f"ÉCHEC : {exc}") from None
    _refinished(cfg, done, f"modèle généré « {done['folder'].name} » refait")
    return 0


def cmd_variant(cfg: dict, a) -> int:
    from processing import generated_model

    _guard(cfg, a, heavy=False)
    if not shutil.which("blender"):
        raise Stop("Blender introuvable : chantrea-3d doctor")
    source = Path(a.file).expanduser()
    variant_id = importer.slugify(a.id or source.stem)
    try:
        with preflight.heavy_job_lock():
            done = generated_model.make_variant(cfg, a.ref, source, variant_id=variant_id, name=a.name, note=a.note,
                                                height=a.height, longest=a.longest, replace=a.replace,
                                                game_triangles=a.game_triangles, game_texture=a.game_texture)
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as exc:
        raise Stop(f"ÉCHEC : {exc}") from None
    origin = done["meta"]["variant_of"]
    _refinished(cfg, done, f"variante « {variant_id} » de {origin['id']}" + (f" ({origin['note']})" if origin.get("note") else ""))
    return 0


# ---------------------------------------------------------------------------------------------------------- recipe
def cmd_recipe(cfg: dict, a) -> int:
    from exporters import buggy

    _guard(cfg, a, heavy=False)
    try:
        block = buggy.make_recipe(cfg, a.ref, height=a.height, name=a.name, kind=a.kind, turn=a.turn, tries=a.tries,
                                  game_check=not a.no_game_check, refresh_game=a.refresh_game)
    except (FileNotFoundError, ValueError, KeyError, RuntimeError) as exc:
        raise Stop(str(exc)) from None
    f = block["f_score"]
    print(f"recette 3D Buggy « {block['name']} » (sorte {block['kind']}) : {block['parts']} pièces, coût {block['cost']}, "
          f"{block['colours']} couleurs, {block['size_m']} m ; F {f['1%']} à 1 %, {f['3%']} à 3 % ; "
          f"{block['seconds']} s, {block['peak_memory_gib']} Gio au plus")
    if block["refused"]:
        print("attention :", block["warning"])
    g = block.get("game")
    if g and g.get("ok") is None:
        print("contrôle par le jeu non fait :", g["error"])
    elif g:
        print(f"le jeu (3D Buggy {g['game_revision']}) {'la construit' if g['ok'] else 'NE LA CONSTRUIT PAS EN ENTIER'} : "
              f"{g.get('parts_kept')} pièces gardées sur {g.get('parts')}, {g.get('triangles')} triangles, "
              f"{g.get('capsules')} capsules de collision"
              + (f" (copie du jeu faite en {g['copy_built_s']} s)" if g.get("copy_built_s") else ""))
        if g["stale_copy"]:
            print(f"attention : copie du jeu en retard ({g['game_revision']}, main est à {g['game_main']}) : "
                  "--refresh-game pour la refaire")
    export = buggy.model_folder(cfg, a.ref)[0]
    print("fichiers :", export / buggy.OUT_DIR)
    print("à coller dans l'atelier de l'éditeur de circuits : « La recette en texte (JSON) », puis « Appliquer ce texte »")
    return 1 if block["refused"] or (g and g.get("ok") is False) else 0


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
        p.add_argument("--crop-bottom", type=float, default=0.0,
                       help="vidéo : part du bas de l'image à retirer, de 0 à 0,6 (caméra sur la poitrine : guidon, mains)")
        p.add_argument("--no-undistort", action="store_true", help="vidéo GoPro : ne pas redresser l'objectif")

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
    p = sub.add_parser("crop", help="découpe par boîtes (passant, véhicule, décor), appliquée à la finition")
    p.add_argument("id")
    p.add_argument("--remove", action="append", metavar="x0,y0,z0,x1,y1,z1", help="retirer ce que la boîte contient")
    p.add_argument("--keep", action="append", metavar="x0,y0,z0,x1,y1,z1", help="ne garder que ce que la boîte contient")
    p.add_argument("--clear", action="store_true", help="retirer toutes les boîtes")
    p.set_defaults(func=cmd_crop)
    p = sub.add_parser("export", help="contrôle Godot et metadata.json")
    p.add_argument("id")
    p.add_argument("--name", help="nom lisible de l'objet")
    p.set_defaults(func=cmd_export)
    p = sub.add_parser("publish", help="ajouter le modèle à la bibliothèque générique")
    p.add_argument("id", help="identifiant d'objet, ou dossier de modèle (workspace/importes/…, workspace/generatif/…)")
    p.add_argument("--category")
    p.add_argument("--name")
    p.add_argument("--replace", action="store_true", help="remplacer un objet déjà publié")
    p.set_defaults(func=cmd_publish)
    p = sub.add_parser("recipe", help="adaptateur 3D Buggy : le modèle fini réécrit en recette de pièces simples")
    p.add_argument("ref", help="identifiant d'objet, ou dossier d'un modèle généré (workspace/generatif/…)")
    p.add_argument("--height", type=float, help="hauteur réelle en mètres (obligatoire sans échelle mesurée)")
    p.add_argument("--name", help="nom de la recette dans l'éditeur (60 caractères au plus)")
    p.add_argument("--kind", help="identifiant de sorte, [a-z0-9_] (défaut : tiré de l'identifiant de l'objet)")
    p.add_argument("--turn", type=float, default=0.0, help="degrés autour de la verticale pour amener la face avant en +Z")
    p.add_argument("--tries", type=int, help="grilles essayées (défaut du script : 5 ; 1 : plus rapide)")
    p.add_argument("--no-game-check", action="store_true", help="ne pas faire construire la recette par le jeu")
    p.add_argument("--refresh-game", action="store_true",
                   help="refaire la copie du jeu servant au contrôle si main du jeu a changé (≈ 40 s)")
    p.set_defaults(func=cmd_recipe)

    p = sub.add_parser("model", help="importer un modèle 3D déjà fait (.blend, .glb, .obj, .fbx…) : finition, contrôle Godot")
    p.add_argument("file", help="fichier 3D : " + " ".join(f"*{e}" for e in ("blend", "glb", "gltf", "obj", "fbx", "ply", "stl", "usd")))
    p.add_argument("--id", help="identifiant (défaut : nom du fichier)")
    p.add_argument("--name", help="nom lisible")
    p.add_argument("--unknown-scale", action="store_true", help="les unités du fichier ne sont pas des mètres réels")
    p.add_argument("--replace", action="store_true", help="refaire un modèle déjà importé sous ce nom")
    optimize_options(p)
    p.set_defaults(func=cmd_model)
    p = sub.add_parser("scale", help="donner sa taille réelle à un modèle généré (refait sa finition, quelques secondes)")
    p.add_argument("ref", help="dossier du modèle généré, ex. workspace/generatif/statue")
    optimize_options(p)
    p.set_defaults(func=cmd_scale)
    p = sub.add_parser("variant", help="garder une retouche faite dans Blender comme variante d'un modèle généré")
    p.add_argument("ref", help="dossier du modèle généré de départ")
    p.add_argument("file", help="fichier retouché : .blend, .glb, .obj…")
    p.add_argument("--id", help="nom de la variante (défaut : nom du fichier)")
    p.add_argument("--name", help="nom lisible")
    p.add_argument("--note", help="ce qui a été changé, ex. « socle ajouté »")
    p.add_argument("--replace", action="store_true", help="refaire une variante déjà faite sous ce nom")
    optimize_options(p)
    p.set_defaults(func=cmd_variant)
    p = sub.add_parser("locate", help="position de l'objet sur la Terre : GPS des photos, OpenStreetMap, choix")
    p.add_argument("ref", help="identifiant d'objet, ou dossier de modèle")
    p.add_argument("--osm", action="store_true",
                   help="chercher l'objet dans OpenStreetMap autour de la position GPS (dans l'extrait local `osm.extract` "
                        "s'il existe, sans réseau ; sinon par le service Overpass)")
    p.add_argument("--overpass", action="store_true",
                   help="interroger le service Overpass même si un extrait local existe (données du jour)")
    p.add_argument("--pick", help="gps, manual, ou un élément OpenStreetMap (node/…, way/…) parmi les candidats")
    p.add_argument("--at", help="position saisie : latitude,longitude (degrés décimaux)")
    p.add_argument("--photos", nargs="+", metavar="PHOTO",
                   help="lire la position dans le GPS de ces photos du lieu (fichiers ou dossier) : modèle importé ou construit")
    p.add_argument("--heading", help="cap de la face avant, degrés depuis le nord ; « route » : vers la route")
    p.add_argument("--place", action="store_true", help="chercher la ville (limites administratives d'OSM ; fait avec --osm)")
    p.add_argument("--keep-name", action="store_true", help="ne pas prendre le nom de l'élément OpenStreetMap retenu")
    p.set_defaults(func=cmd_locate)
    p = sub.add_parser("scout", help="ce qu'OpenStreetMap connaît le long des trajets : monuments, ronds-points (sans réseau)")
    p.add_argument("routes", nargs="*", metavar="TRAJET",
                   help="GeoJSON, GPX, trajectory.json ou gps_track.json ; sans trajet : ceux de `scout.routes`")
    p.add_argument("--within", type=float, help="distance au tracé, en mètres (défaut 50)")
    p.add_argument("--extract", help="extrait OpenStreetMap .osm.pbf (défaut : `osm.extract`)")
    p.add_argument("--worship", action="store_true", help="lister aussi les lieux de culte")
    p.set_defaults(func=cmd_scout)
    p = sub.add_parser("situate", help="situer une photo isolée dans la reconstruction d'un objet (mesure sans perspective)")
    p.add_argument("id")
    p.add_argument("photo")
    p.add_argument("--again", action="store_true", help="refaire même si la photo est déjà située")
    p.add_argument("--exclude", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_situate)
    p = sub.add_parser("frame", help="tirer une image d'une vidéo (redressée si GoPro)")
    p.add_argument("video")
    p.add_argument("--at", type=float, required=True, help="instant, en secondes")
    p.add_argument("--raw", action="store_true", help="ne pas redresser l'objectif")
    p.add_argument("--out", help="dossier de sortie (défaut : input/images-video du disque de données)")
    p.set_defaults(func=cmd_frame)
    p = sub.add_parser("send", help="envoyer recette et position à l'éditeur de circuits (boîte de dépôt)")
    p.add_argument("ref", help="identifiant d'objet, ou dossier de modèle")
    p.add_argument("--no-landmark", action="store_true", help="la recette seule, sans position")
    p.add_argument("--again", action="store_true",
                   help="renvoyer même si rien n'a changé depuis le dernier envoi (nouvelle révision)")
    p.set_defaults(func=cmd_send)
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
