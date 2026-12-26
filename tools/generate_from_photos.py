#!/usr/bin/env python3
"""Modèle 3D à partir d'une ou deux photos, par IA générative. GÉOMÉTRIE INVENTÉE, échelle inconnue.

    .venv-gen/bin/python -B tools/generate_from_photos.py <photo> [<photo2> --angle2 180] --out <dossier> \
        [--engine auto|trellis|triposr] [--game-triangles 5000] [--game-texture 1024]

Pour des mesures fidèles, il faut la photogrammétrie (20 à 40 photos) : ce mode-ci complète, il ne remplace pas.

Moteurs :
- trellis (TRELLIS.2 par trellis.cpp, Vulkan) : une ou deux photos fusionnées en un seul modèle. Pour la
  deuxième, --angle2 donne l'angle de prise de vue depuis la première, positif en tournant vers la droite du
  photographe : 90 = depuis sa droite, 180 = de dos, -90 ou 270 = depuis sa gauche.
- triposr (TripoSR) : une photo ; avec deux photos, deux modèles candidats, un par photo, non fusionnés.
- auto : trellis si ses poids et son binaire sont présents, sinon triposr.

Écrit dans <dossier>/ : input_<n>.png (photos détourées), raw/ (sortie brute du moteur), export/model_high.glb,
export/model_game.glb, export/preview.png, metadata.json, report.json. Avec triposr et deux photos, un
sous-dossier 1/ et 2/ par photo.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

WARNING = ("Géométrie inventée : seules les faces vues sur les photos s'appuient sur elles ; le reste est déduit "
           "par le modèle. Échelle inconnue. Ne pas utiliser comme mesure.")


def _data_root() -> Path:
    import yaml

    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    return Path(cfg["paths"]["data_root"])


def _finish_and_check(mesh: Path, d: Path, a) -> dict:
    from exporters.godot import check
    from processing.optimization import finish

    # Les deux moteurs livrent l'objet avec le haut sur +Z une fois dans Blender : on le pose sur Z = 0.
    blender = finish.finish_in_blender(mesh, d / "export", d / "game_textures", game_triangles=a.game_triangles,
                                       game_texture=a.game_texture, orientation=["--up", "0,0,1"])
    godot = {n: check.check_glb(d / "export" / n) for n in ("model_high.glb", "model_game.glb")} \
        if blender["ok"] else {}
    ok = blender["ok"] and bool(godot) and all(g.get("ok") for g in godot.values())
    print("finition :", "OK" if ok else "ÉCHEC", "| Godot :",
          {n: (g.get("ok"), g.get("triangles"), g.get("textures")) for n, g in godot.items()},
          "" if blender["ok"] else blender.get("error", ""))
    return {"ok": ok, "blender": blender, "godot": godot}


def _metadata(d: Path, *, engine: str, license_: str, commit, photos, azimuths, device, finished: dict, extra=None):
    stats = finished["blender"].get("stats") or {}
    meta = {"method": "génératif", "measured": False, "warning": WARNING, "engine": engine,
            "engine_license": license_, "engine_commit": commit, "device": device,
            "source_photos": [str(p.resolve()) for p in photos], "azimuths_deg": azimuths, "scale": None,
            "up_axis": "+Y (glTF)", "files": {"high": "export/model_high.glb", "game": "export/model_game.glb",
                                              "preview": "export/preview.png"},
            "triangles": {"high": stats.get("high_triangles"), "game": stats.get("game_triangles")},
            "collision": stats.get("collision"),
            "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    meta.update(extra or {})
    from exporters import buggy
    from processing import geolocation
    old = d / "metadata.json"
    previous = json.loads(old.read_text(encoding="utf-8")) if old.is_file() else None
    kept = buggy.carry_over(previous, d / "export")
    if kept:
        meta["adapters"] = {buggy.TARGET: kept}
    # Où est l'objet : une position tirée du GPS des photos sources (aucune position de photo n'est recopiée) ;
    # un modèle refait garde le nom, la ville et le choix de position de sa fiche précédente.
    for key in ("name", "category"):
        if (previous or {}).get(key):
            meta[key] = previous[key]
    meta.update(geolocation.carry(previous, geolocation.from_photos(photos)))
    (d / "metadata.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("photos", type=Path, nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--engine", default="auto", choices=["auto", "trellis", "triposr"])
    ap.add_argument("--angle2", type=float, help="angle de la 2e photo depuis la 1re, en degrés (trellis)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--foreground-ratio", type=float, default=0.85)
    ap.add_argument("--game-triangles", type=int, default=5000)
    ap.add_argument("--game-texture", type=int, default=1024)
    # TripoSR
    ap.add_argument("--device", default="auto", choices=["auto", "xpu", "cpu"])
    ap.add_argument("--mc-resolution", type=int, default=256)
    ap.add_argument("--texture-resolution", type=int, default=1024)
    # TRELLIS.2
    ap.add_argument("--res", type=int, default=512, choices=[512, 1024])
    ap.add_argument("--faces", type=int, help="triangles du modèle brut (défaut du moteur : 150 000 à 512)")
    ap.add_argument("--steps", type=int, help="pas d'échantillonnage (défaut du moteur : 12)")
    ap.add_argument("--timeout-hours", type=float, default=4.0)
    ap.add_argument("--attention", default="default", choices=["default", "fast", "exact"],
                    help="trellis : calcul de l'attention ; exact = sans FlashAttention, référence lente")
    ap.add_argument("--finish-only", action="store_true",
                    help="trellis : reprendre un modèle brut déjà calculé (raw/trellis.glb) et ne refaire que la "
                         "finition et le contrôle Godot")
    ap.add_argument("--min-available-gb", type=float, default=1.0,
                    help="arrêt du calcul si la mémoire disponible de la machine passe dessous (trellis)")
    a = ap.parse_args()
    if len(a.photos) > 2:
        print("ce mode prend une ou deux photos ; au-delà, utiliser la photogrammétrie")
        return 2
    for p in a.photos:
        if not p.is_file():
            print(f"photo introuvable : {p}")
            return 2
        if p.suffix.lower() in (".heic", ".heif"):
            try:
                import pillow_heif
                pillow_heif.register_heif_opener()
            except ImportError:
                print(f"{p.name} : l'environnement génératif ne lit pas le format HEIC. Donner un JPEG ou un PNG, par "
                      "exemple une copie de travail faite par chantrea-3d (workspace/<id>/images/).")
                return 2

    models = _data_root() / "models"
    os.environ.setdefault("U2NET_HOME", str(models / "rembg"))      # modèle de détourage, sur le disque externe
    os.environ.setdefault("HF_HUB_OFFLINE", "1")                   # aucun téléchargement pendant le calcul

    from processing.image_to_3d import matting, trellis_engine
    from processing.monitor import PeakMemory

    engine = a.engine
    if engine == "auto":
        try:
            trellis_engine.binary(len(a.photos))
            engine = "trellis" if not trellis_engine.missing_weights(models / "trellis2-q4", a.res) else "triposr"
        except FileNotFoundError:
            engine = "triposr"
    if engine == "trellis" and len(a.photos) == 2 and a.angle2 is None:
        print("deux photos avec trellis : donner --angle2 (ex. 180 pour une photo de dos, 90 depuis la droite)")
        return 2

    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {"engine": engine, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
              "photos": [str(p.resolve()) for p in a.photos], "results": []}
    previous = None
    if a.finish_only:
        old = json.loads((out / "report.json").read_text(encoding="utf-8")) if (out / "report.json").is_file() else {}
        previous = next((r["generation"] for r in old.get("results", []) if r.get("generation", {}).get("ok")), None)
        if engine != "trellis" or previous is None or not (out / "raw" / "trellis.glb").is_file():
            print("--finish-only : aucun modèle brut TRELLIS.2 réussi dans", out)
            return 2
        report["matting"], report["started"] = old.get("matting", []), old.get("started", report["started"])

    def save():
        (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")

    # Détourage (rembg, u2net), commun aux deux moteurs.
    t = time.perf_counter()
    session = None if previous else matting.new_session("u2net")
    cutouts = []
    for i, p in enumerate([] if previous else a.photos, start=1):
        rgba, info = matting.cut_out(p, session, foreground_ratio=a.foreground_ratio)
        rgba.save(out / f"input_{i}.png")
        cutouts.append(rgba)
        report.setdefault("matting", []).append(info)
        if info["touches_border"]:
            print(f"attention : l'objet de la photo {i} touche le bord de l'image, il sera tronqué")
    if not previous:
        report["matting_seconds"] = round(time.perf_counter() - t, 1)
    save()

    if engine == "trellis":
        missing = trellis_engine.missing_weights(models / "trellis2-q4", a.res)
        if missing:
            print("poids TRELLIS.2 manquants ou non vérifiés :", ", ".join(missing),
                  "\n→ python3 tools/fetch_models.py trellis512")
            return 2
        azimuths = [0.0] + ([a.angle2] if len(a.photos) == 2 else [])
        (out / "raw").mkdir(exist_ok=True)
        from processing import power_cost
        with power_cost.Meter() as meter:
            gen = previous or trellis_engine.generate(
                [out / f"input_{i}.png" for i in range(1, len(a.photos) + 1)], azimuths, out / "raw" / "trellis.glb",
                models / "trellis2-q4", res=a.res, seed=a.seed, faces=a.faces, steps=a.steps,
                timeout_s=int(a.timeout_hours * 3600), log_path=out / "raw" / "trellis.log",
                min_available_gib=a.min_available_gb, attention=a.attention)
        if not previous and (cost := meter.result()):      # coût réel en batterie de cette génération
            gen["power"] = cost
            print(power_cost.phrase(cost))
        print(f"TRELLIS.2 : {'OK' if gen['ok'] else 'ÉCHEC'} en {gen['seconds']} s, pic du processus "
              f"{gen['peak_rss_gib']} Gio, mémoire disponible de la machine {gen['available_ram_start_gib']} → "
              f"{gen['available_ram_lowest_gib']} Gio au plus bas",
              f"| arrêté : {gen['stopped']}" if gen["stopped"] else "", gen["tail"])
        result = {"generation": gen}
        if gen["ok"]:
            # Passage par un OBJ et une texture JPEG écrite par Pillow : voir trellis_engine.to_obj.
            result["converted"] = trellis_engine.to_obj(out / "raw" / "trellis.glb", out / "raw" / "mesh.obj")
            result.update(_finish_and_check(out / "raw" / "mesh.obj", out, a))
            _metadata(out, engine="TRELLIS.2 (trellis.cpp, q4)", license_="MIT ; DINOv3 sous licence Meta",
                      commit=trellis_engine.built_commit() if "build" in gen["binary"] else "v0.8.1",
                      photos=a.photos, azimuths=azimuths, device="Vulkan", finished=result,
                      extra={"res": a.res, "seed": a.seed})
        else:
            result["ok"] = False
        report["results"].append(result)
    else:
        from processing.image_to_3d.triposr_engine import TripoSR, sha256

        with PeakMemory() as mem:
            tsr = TripoSR(models / "triposr", models / "dino-vitb16" / "config.json", device=a.device)
        report.update(device=tsr.device, triposr_commit=tsr.commit, load_seconds=tsr.load_seconds,
                      weights_sha256=sha256(models / "triposr" / "model.ckpt"), load_peak_rss_gib=mem.gib)
        print(f"TripoSR chargé sur {tsr.device} en {tsr.load_seconds} s")
        for i, (photo, rgba) in enumerate(zip(a.photos, cutouts), start=1):
            d = out if len(a.photos) == 1 else out / str(i)
            raw = d / "raw"
            raw.mkdir(parents=True, exist_ok=True)
            t0 = time.perf_counter()
            from processing import power_cost
            with PeakMemory() as mem, power_cost.Meter() as meter:
                image = tsr.prepare_photo(rgba, raw / "input_grey.png")
                gen = tsr.generate(image, raw, mc_resolution=a.mc_resolution,
                                   texture_resolution=a.texture_resolution)
            gen["peak_rss_gib"] = mem.gib
            if cost := meter.result():
                gen["power"] = cost
            print(f"photo {i} : {gen['triangles']} triangles, modèle {gen['timings']['model_s']} s, "
                  f"maillage {gen['timings']['mesh_s']} s, texture {gen['timings']['texture_s']} s, pic {mem.gib} Gio")
            result = {"photo": str(photo.resolve()), "generation": gen}
            result.update(_finish_and_check(raw / "mesh.obj", d, a))
            result["seconds"] = round(time.perf_counter() - t0, 1)
            _metadata(d, engine="TripoSR", license_="MIT", commit=tsr.commit, photos=[photo], azimuths=[0.0],
                      device=tsr.device, finished=result, extra={"weights_sha256": report["weights_sha256"]})
            report["results"].append(result)
            save()
        if len(a.photos) == 2:
            report["note"] = "TripoSR ne lit qu'une photo : deux modèles candidats, un par photo, non fusionnés."

    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    report["ok"] = bool(report["results"]) and all(r["ok"] for r in report["results"])
    save()
    print("RÉSULTAT :", "OK" if report["ok"] else "ÉCHEC", "|", out)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
