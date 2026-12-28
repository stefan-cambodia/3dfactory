"""Modèle généré par IA : lui donner sa taille réelle, ou en garder une variante retouchée à la main.

Un modèle généré sort sans unité, à peu près 1 de haut. Sa taille ne se mesure pas : elle se donne (la hauteur
de la statue, la longueur de la sculpture). La finition met alors le modèle à l'échelle, comme pour un fichier
importé, et la fiche dit que la dimension est **donnée**, pas mesurée ; la forme reste inventée par l'IA. Sans
cela, seule la recette 3D Buggy connaissait la taille : la bibliothèque gardait un calmar de 33 cm.

Une variante est un modèle généré retouché dans Blender (un socle ajouté, une pièce retirée). Elle passe par la
même finition, reçoit son aperçu et sa version jeu, et garde l'origine du modèle de départ : moteur, photos,
avertissement, position. Le fichier retouché est copié dans le dossier de la variante, où il sert à refaire la
finition.

Dans les deux cas la finition est faite à part, contrôlée par Godot, puis mise en place : un échec laisse
l'export tel qu'il était.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

FOLDER = "generatif"
GENERATED = "génératif"
GIVEN_NOTE = "dimension donnée, pas mesurée ; la forme reste inventée par l'IA"
# L'avertissement d'un modèle généré dit « Échelle inconnue. » : faux dès qu'une taille lui a été donnée.
NO_SCALE, GIVEN_SCALE = "Échelle inconnue.", "Taille donnée, pas mesurée."
PARENT_NOTE = "unités du modèle de départ, déjà à l'échelle ; la forme reste inventée par l'IA"
# Ce qu'une variante reprend de la fiche du modèle de départ : son origine, pas sa finition.
LINEAGE = ("method", "measured", "warning", "engine", "engine_license", "engine_commit", "device",
           "source_photos", "azimuths_deg", "res", "seed", "weights_sha256", "up_axis", "category")
WHERE = ("location", "place", "names", "name_from", "name_source", "name_previous", "wikidata")


def _write_json(path: Path, data) -> None:
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def _generated(cfg: dict, ref: str) -> tuple[Path, dict]:
    """Dossier et fiche d'un modèle généré (fiche au-dessus de export/), ou ValueError."""
    from exporters import buggy

    export, meta_path, meta = buggy.model_folder(cfg, ref)
    if meta.get("method") != GENERATED or meta_path.parent == export:
        raise ValueError("ce n'est pas un modèle généré : un objet photographié se met à l'échelle à la finition "
                         "(optimize --height), un fichier importé à l'import (model --height)")
    return meta_path.parent, meta


def size_options(meta: dict, height: float | None, longest: float | None) -> list[str]:
    """Options d'échelle de la finition : la dimension donnée maintenant, sinon celle que la fiche porte déjà."""
    if height and longest:
        raise ValueError("donner une hauteur ou une plus grande dimension, pas les deux")
    for value in (height, longest):
        if value is not None and not 0.001 <= value <= 1000:
            raise ValueError("dimension hors limites (0,001 à 1000 m)")
    if height:
        return ["--scale-height", f"{height:g}"]
    if longest:
        return ["--scale-longest", f"{longest:g}"]
    s = meta.get("scale") or {}
    if s.get("known") and s.get("metres"):
        return ["--scale-longest" if s.get("basis") == "plus grande dimension" else "--scale-height", f"{s['metres']:g}"]
    return []


def scale_block(stats: dict, previous: dict | None = None, from_scaled_parent: bool = False) -> dict | None:
    """Bloc `scale` de la fiche d'après les chiffres de la finition (mesh_stats.json)."""
    s = stats.get("scale") or {}
    if s.get("known"):
        return {"known": True, "given": True, "basis": s.get("basis"), "metres": s.get("metres"), "note": GIVEN_NOTE}
    old = (previous or {}).get("scale") or {}
    if from_scaled_parent or (old.get("known") and old.get("metres") is None):
        # Variante tirée d'un modèle déjà à l'échelle, sans dimension redonnée : ses unités sont des mètres.
        return {"known": True, "given": True, "basis": "taille du modèle de départ", "metres": None,
                "note": PARENT_NOTE}
    return None


def _finish(cfg: dict, folder: Path, mesh: Path, options: list[str], *, game_triangles: int, game_texture: int,
            log, same_shape_as: Path | None = None) -> tuple[dict, dict]:
    """Finition dans un dossier provisoire, contrôle Godot, puis mise en place dans export/ (buggy/ y reste).

    `same_shape_as` : le fichier dont la forme dépend, quand la finition est seulement refaite (autre taille).
    L'aperçu, cadré sur l'objet, est alors le même à quelques pixels près : celui d'avant est gardé s'il est plus
    récent que ce fichier. Sans cela l'envoi à l'éditeur, qui compare les images à l'octet, croirait le modèle changé.
    """
    from exporters.godot import check
    from processing.optimization import finish

    part = folder / "export.part"
    if part.exists():
        shutil.rmtree(part)
    part.mkdir(parents=True)
    log("finition : mise à l'échelle, version jeu, aperçu, enveloppe de collision…")
    fin = finish.finish_in_blender(mesh, part, folder / "game_textures", game_triangles=game_triangles,
                                   game_texture=game_texture, blender=shutil.which("blender") or "blender",
                                   orientation=options)
    if not fin["ok"]:
        shutil.rmtree(part, ignore_errors=True)
        raise RuntimeError("finition impossible, l'export est resté tel quel :\n" + fin.get("error", ""))
    godot_exe = str(Path(cfg["godot"]["executable"]).expanduser())
    godot = {n: check.check_glb(part / n, godot_exe) for n in ("model_high.glb", "model_game.glb")}
    log("Godot : " + ", ".join(f"{n} {'chargé' if g.get('ok') else 'REFUSÉ'}" for n, g in godot.items()))
    if not all(g.get("ok") for g in godot.values()):
        shutil.rmtree(part, ignore_errors=True)
        raise RuntimeError("Godot refuse le modèle refait : l'export est resté tel quel")
    export = folder / "export"
    export.mkdir(exist_ok=True)
    preview = export / "preview.png"
    keep_preview = same_shape_as is not None and preview.is_file() and Path(same_shape_as).is_file() \
        and preview.stat().st_mtime >= Path(same_shape_as).stat().st_mtime
    for p in sorted(part.iterdir()):
        target = export / p.name
        if keep_preview and p.name == preview.name:
            p.unlink()
            continue
        if target.is_dir():
            shutil.rmtree(target)
        os.replace(p, target)
    part.rmdir()
    return fin, godot


def _size(stats: dict, godot: dict) -> list[float]:
    """Taille en repère glTF (Y vers le haut), lue par Godot sinon tirée de la boîte de Blender (Z vers le haut)."""
    game = godot.get("model_game.glb", {})
    return list(game.get("size") or [stats["bbox_size"][0], stats["bbox_size"][2], stats["bbox_size"][1]])


def _settle(folder: Path, meta: dict, previous: dict | None, fin: dict, godot: dict, *, origin: Path,
            from_scaled_parent: bool = False) -> dict:
    """Écrit la fiche après une finition ; rend le compte rendu de l'opération."""
    from exporters import buggy

    stats = fin["stats"]
    size = _size(stats, godot)
    meta = dict(meta)
    meta["scale"] = scale_block(stats, previous, from_scaled_parent)
    if isinstance(meta.get("warning"), str):
        said, right = (NO_SCALE, GIVEN_SCALE) if meta["scale"] else (GIVEN_SCALE, NO_SCALE)
        meta["warning"] = meta["warning"].replace(said, right)
    # La taille n'entre dans la fiche que si elle est réelle (donnée) : la galerie et l'interface la lisent là.
    for key in ("size", "unit", "height_above_ground"):
        meta.pop(key, None)
    if meta["scale"]:
        meta.update(size={"x": size[0], "y": size[1], "z": size[2]}, unit="m",
                    height_above_ground=stats.get("top_above_ground"))
    meta["files"] = {"high": "export/model_high.glb", "game": "export/model_game.glb", "preview": "export/preview.png"}
    meta["triangles"] = {"high": stats.get("high_triangles"), "game": stats.get("game_triangles")}
    meta["collision"] = stats.get("collision")
    meta["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    had = ((previous or {}).get("adapters") or {}).get(buggy.TARGET)
    kept = buggy.carry_over(previous, folder / "export", origin=origin, size=size)
    adapters = {k: v for k, v in (meta.get("adapters") or {}).items() if k != buggy.TARGET}
    if kept:
        adapters[buggy.TARGET] = kept
    elif (folder / "export" / "buggy").is_dir():
        shutil.rmtree(folder / "export" / "buggy")          # recette d'un modèle qui n'est plus celui-ci
    meta["adapters"] = adapters
    if not adapters:
        del meta["adapters"]
    _write_json(folder / "metadata.json", meta)
    return {"ok": True, "folder": folder, "meta": meta, "size": size, "scale": meta["scale"],
            "top_above_ground": stats.get("top_above_ground"), "recipe": "gardée" if kept else "à refaire" if had else None,
            "seconds": fin["seconds"], "peak_memory_gib": fin.get("peak_memory_gib")}


def _origin(folder: Path, meta: dict) -> tuple[Path, Path, list[str]]:
    """(maillage à finir, fichier d'origine dont dépend la forme, options d'orientation) d'un modèle généré."""
    variant = meta.get("variant_of") or {}
    if variant:
        mesh = folder / (meta.get("raw_mesh") or "conversion/model.obj")
        origin = folder / variant.get("source_file", "")
        return mesh, origin if origin.is_file() else mesh, ["--up", "0,0,1", "--min-island-ratio", "0"]
    mesh = folder / (meta.get("raw_mesh") or "raw/mesh.obj")
    return mesh, mesh, ["--up", "0,0,1"]


def refinish(cfg: dict, ref: str, *, height: float | None = None, longest: float | None = None,
             game_triangles: int = 5000, game_texture: int = 1024, log=print) -> dict:
    """Refait la finition d'un modèle généré à partir de son maillage brut, à la taille donnée (ou gardée)."""
    folder, meta = _generated(cfg, ref)
    mesh, origin, orientation = _origin(folder, meta)
    if not mesh.is_file():
        raise FileNotFoundError(f"maillage brut absent ({mesh.relative_to(folder)}) : ce modèle ne peut pas être "
                                "refait ici. Une retouche faite à la main se reprend par chantrea-3d variant.")
    options = orientation + size_options(meta, height, longest)
    fin, godot = _finish(cfg, folder, mesh, options, game_triangles=game_triangles, game_texture=game_texture, log=log,
                         same_shape_as=origin)
    return _settle(folder, meta, meta, fin, godot, origin=origin)


def make_variant(cfg: dict, parent_ref: str, source: Path, *, variant_id: str, name: str | None = None,
                 note: str | None = None, height: float | None = None, longest: float | None = None,
                 replace: bool = False, game_triangles: int = 5000, game_texture: int = 1024, log=print) -> dict:
    """Fait d'un fichier retouché une variante du modèle généré `parent_ref`, dans generatif/<variant_id>/."""
    from processing import model_import

    parent_dir, parent = _generated(cfg, parent_ref)
    source = Path(source).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"fichier introuvable : {source}")
    if source.suffix.lower() not in model_import.FORMATS:
        raise ValueError(f"format non pris en charge : {source.suffix or 'sans extension'} "
                         f"({', '.join(model_import.FORMATS)})")
    if not model_import.ID_RE.match(variant_id):
        raise ValueError("nom de variante invalide : minuscules, chiffres, tirets")
    folder = cfg["paths"]["workspace"] / FOLDER / variant_id
    if folder.resolve() == parent_dir.resolve():
        raise ValueError("donner à la variante un autre nom que celui du modèle de départ")
    existing = None
    if (folder / "metadata.json").is_file():
        existing = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        if (folder / "raw").is_dir():
            raise ValueError(f"« {variant_id} » est un modèle généré, avec son propre calcul : choisir un autre nom")
        if not replace:
            raise FileExistsError(f"« {variant_id} » existe déjà : choisir un autre nom, ou remplacer")
    options = size_options(existing or {}, height, longest)
    parent_scaled = bool((parent.get("scale") or {}).get("known"))

    # Le fichier retouché est gardé dans le dossier de la variante : la finition réécrit export/, où il peut être.
    folder.mkdir(parents=True, exist_ok=True)
    kept_source = folder / "source" / f"retouche{source.suffix.lower()}"
    kept_source.parent.mkdir(exist_ok=True)
    if source != kept_source.resolve():
        shutil.copy2(source, kept_source.with_name(kept_source.name + ".part"))
        for old in kept_source.parent.glob("retouche.*"):
            if not old.name.endswith(".part"):
                old.unlink()
        os.replace(kept_source.with_name(kept_source.name + ".part"), kept_source)
    conv_dir = folder / "conversion"
    if conv_dir.exists():
        shutil.rmtree(conv_dir)
    log(f"lecture de {source.name} par Blender…")
    conv = model_import.convert(kept_source, conv_dir, shutil.which("blender") or "blender")
    tex = model_import.rewrite_textures(Path(conv["obj"]))
    if tex["missing"]:
        log(f"attention : image(s) introuvable(s), variante sans cette texture : {', '.join(tex['missing'][:4])}")

    fin, godot = _finish(cfg, folder, Path(conv["obj"]), ["--up", "0,0,1", "--min-island-ratio", "0", *options],
                         game_triangles=game_triangles, game_texture=game_texture, log=log)
    meta = {k: parent[k] for k in LINEAGE if k in parent}
    where = existing if (existing or {}).get("location") else parent
    meta.update({k: where[k] for k in WHERE if k in where})
    # Sans nom donné, la fiche n'en porte pas : la publication garde alors celui de la bibliothèque.
    if found := name or (existing or {}).get("name") or parent.get("name"):
        meta["name"] = found
    meta["created"] = (existing or {}).get("created") or time.strftime("%Y-%m-%d %H:%M:%S")
    meta["raw_mesh"] = Path(conv["obj"]).relative_to(folder).as_posix()
    meta["variant_of"] = {"id": parent_dir.name,
                          "path": parent_dir.relative_to(cfg["paths"]["data_root"]).as_posix(),
                          "note": note or ((existing or {}).get("variant_of") or {}).get("note"),
                          "source_file": kept_source.relative_to(folder).as_posix(),
                          "source_name": source.name, "made": time.strftime("%Y-%m-%d %H:%M:%S")}
    for key in ("gallery", "gallery_note", "adapters"):
        if key in (existing or {}):
            meta[key] = existing[key]
    # Les images détourées données au moteur accompagnent la variante, comme la fiche le dit de son origine.
    for p in sorted(parent_dir.glob("input_*.png")):
        if not (folder / p.name).exists():
            shutil.copy2(p, folder / p.name)
    done = _settle(folder, meta, existing, fin, godot, origin=kept_source,
                   from_scaled_parent=parent_scaled and not options)
    done["conversion"] = {"objects": conv.get("objects"), "seconds": conv.get("seconds"), "textures": tex}
    return done
