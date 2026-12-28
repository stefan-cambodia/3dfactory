"""Taille réelle et variante d'un modèle généré : la finition (Blender) et le contrôle Godot sont simulés."""
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from exporters import buggy, library  # noqa: E402
from processing import generated_model, model_import  # noqa: E402

BBOX = (0.43, 0.30, 1.0)          # modèle brut : x, y, z (haut) dans Blender, sans unité


@pytest.fixture
def cfg(tmp_path):
    root = tmp_path / "data"
    return {"paths": {"data_root": root, "workspace": root / "workspace"}, "godot": {"executable": "godot"}}


@pytest.fixture
def fakes(monkeypatch):
    """Finition et Godot simulés. `state` permet de provoquer un échec et de relire les options passées."""
    from exporters.godot import check
    from processing.optimization import finish

    state = {"finish_ok": True, "godot_ok": True, "calls": []}

    def finish_in_blender(mesh, out, tex_dir, *, orientation=None, **kw):
        state["calls"].append(list(orientation or []))
        if not state["finish_ok"]:
            return {"ok": False, "error": "Blender a échoué", "seconds": 0.1}
        opts = dict(zip(orientation[::2], orientation[1::2]))
        factor, scale = 1.0, {"known": False}
        if "--scale-height" in opts:
            factor = float(opts["--scale-height"]) / BBOX[2]
            scale = {"known": True, "factor": factor, "basis": "hauteur au-dessus du sol", "metres": float(opts["--scale-height"])}
        elif "--scale-longest" in opts:
            factor = float(opts["--scale-longest"]) / max(BBOX)
            scale = {"known": True, "factor": factor, "basis": "plus grande dimension", "metres": float(opts["--scale-longest"])}
        box = [round(v * factor, 4) for v in BBOX]
        stats = {"bbox_size": box, "top_above_ground": box[2], "scale": scale, "high_triangles": 900,
                 "game_triangles": 100, "collision": {"type": "convex", "points": [[0, 0, 0]]}, "blender": "5.3.0"}
        out = Path(out)
        for name in ("model_high.glb", "model_game.glb", "preview.png"):
            (out / name).write_bytes(f"{name} refait à {factor:.4f} depuis {Path(mesh).name}".encode())
        (out / "mesh_stats.json").write_text(json.dumps(stats))
        return {"ok": True, "stats": stats, "seconds": 1.0, "peak_memory_gib": 0.5}

    monkeypatch.setattr(finish, "finish_in_blender", finish_in_blender)
    monkeypatch.setattr(check, "check_glb", lambda path, exe=None: {"ok": state["godot_ok"]})
    return state


def _model(cfg, name="statue", *, recipe_size=(1.72, 3.99, 1.2), raw=True) -> Path:
    """Modèle généré fini, sans taille réelle, avec une recette faite à 4 m de haut."""
    folder = cfg["paths"]["workspace"] / "generatif" / name
    (folder / "export" / "buggy").mkdir(parents=True)
    for f in ("model_high.glb", "model_game.glb", "preview.png"):
        (folder / "export" / f).write_bytes(b"avant")
    (folder / "export" / "mesh_stats.json").write_text(json.dumps({"bbox_size": list(BBOX), "scale": {"known": False}}))
    (folder / "input_1.png").write_bytes(b"png")
    if raw:
        (folder / "raw").mkdir()
        (folder / "raw" / "mesh.obj").write_text("v 0 0 0\n")
    recipe = folder / "export" / "buggy" / "recipe.json"
    recipe.write_text("{}")
    now = time.time()
    for old in [folder / "export" / "model_high.glb"] + ([folder / "raw" / "mesh.obj"] if raw else []):
        os.utime(old, (now - 100, now - 100))                    # la recette a été faite après le modèle
    (folder / "metadata.json").write_text(json.dumps({
        "method": "génératif", "measured": False, "warning": "Forme inventée. Échelle inconnue. Pas une mesure.",
        "engine": "TRELLIS.2", "scale": None,
        "source_photos": ["/photos/face.jpg"], "azimuths_deg": [0.0], "name": "Statue dorée",
        "location": {"lat": 10.5, "lon": 104.25, "source_kind": "osm"}, "place": {"city": "Ville"},
        "adapters": {"3d_buggy": {"kind": name.replace("-", "_"), "size_m": list(recipe_size), "scale": "hauteur donnée : 4 m"}}}))
    return folder


def test_a_recipe_follows_a_model_that_was_only_rescaled(tmp_path):
    export = tmp_path / "export"
    (export / "buggy").mkdir(parents=True)
    model, recipe, raw = export / "model_high.glb", export / "buggy" / "recipe.json", tmp_path / "mesh.obj"
    for f in (model, recipe, raw):
        f.write_text("x")
    now = time.time()
    os.utime(raw, (now - 100, now - 100))
    os.utime(recipe, (now - 50, now - 50))
    os.utime(model, (now, now))                                  # finition refaite après la recette
    old = {"adapters": {"3d_buggy": {"kind": "x", "size_m": [8.11, 2.64, 4.82]}}}
    assert buggy.carry_over(old, export) is None
    assert buggy.carry_over(old, export, origin=raw, size=[7.99, 2.68, 4.70]) == old["adapters"]["3d_buggy"]
    assert buggy.carry_over(old, export, origin=raw, size=[7.99, 4.0, 4.70]) is None        # autre taille
    assert buggy.carry_over(old, export, origin=raw, size=[0.97, 0.33, 0.57]) is None       # modèle resté sans unité
    os.utime(raw, (now - 10, now - 10))                          # maillage refait après la recette
    assert buggy.carry_over(old, export, origin=raw, size=[7.99, 2.68, 4.70]) is None
    assert buggy.same_size([0.02, 0.5, 0.02], [0.05, 0.5, 0.05]) and not buggy.same_size(None, [1, 1, 1])


def test_a_given_size_is_applied_kept_and_reaches_the_library_and_the_recipe(cfg, fakes):
    folder = _model(cfg)
    ref = "workspace/generatif/statue"
    with pytest.raises(ValueError):
        buggy.scale_args(json.loads((folder / "metadata.json").read_text()), None)   # sans taille : hauteur exigée
    done = generated_model.refinish(cfg, ref, height=4, log=lambda *_: None)
    meta = json.loads((folder / "metadata.json").read_text())
    assert meta["scale"] == {"known": True, "given": True, "basis": "hauteur au-dessus du sol", "metres": 4.0,
                             "note": generated_model.GIVEN_NOTE}
    assert done["size"] == [1.72, 4.0, 1.2] and done["recipe"] == "gardée"
    assert meta["adapters"]["3d_buggy"]["kind"] == "statue" and (folder / "export/buggy/recipe.json").is_file()
    assert meta["name"] == "Statue dorée" and meta["location"]["source_kind"] == "osm"      # le reste de la fiche suit
    assert meta["warning"] == "Forme inventée. Taille donnée, pas mesurée. Pas une mesure."
    assert meta["size"] == {"x": 1.72, "y": 4.0, "z": 1.2} and meta["unit"] == "m" and meta["height_above_ground"] == 4.0
    assert b"refait" in (folder / "export/model_high.glb").read_bytes() and not (folder / "export.part").exists()
    # Même forme : l'aperçu d'avant reste, à l'octet près (l'envoi à l'éditeur ne voit pas de changement).
    assert (folder / "export/preview.png").read_bytes() == b"avant"
    assert buggy.scale_args(meta, None) == (["--scale", "1"], "taille donnée au modèle (mètres), forme non mesurée")
    card = library.generated_metadata(meta, folder / "export", "statue", {"model_high.glb": {"ok": True}, "model_game.glb": {"ok": True}})
    assert card["scale"]["known"] and card["scale"]["given"] and card["unit"] == "m" and card["measured"] is False
    assert card["size"]["y"] == 4.0 and card["height_above_ground"] == 4.0
    # Refaite sans redire la taille : elle est gardée.
    generated_model.refinish(cfg, ref, log=lambda *_: None)
    assert fakes["calls"][-1] == ["--up", "0,0,1", "--scale-height", "4"]
    assert json.loads((folder / "metadata.json").read_text())["scale"]["metres"] == 4.0
    # Une autre taille : la recette ne vaut plus, elle part avec son dossier.
    done = generated_model.refinish(cfg, ref, longest=8, log=lambda *_: None)
    meta = json.loads((folder / "metadata.json").read_text())
    assert done["recipe"] == "à refaire" and "adapters" not in meta and not (folder / "export/buggy").exists()
    assert meta["scale"]["basis"] == "plus grande dimension" and done["size"][1] == 8.0
    with pytest.raises(ValueError):
        generated_model.refinish(cfg, ref, height=4, longest=8)


def test_a_model_without_given_size_stays_unknown_in_the_library(cfg, fakes):
    folder = _model(cfg)
    generated_model.refinish(cfg, "workspace/generatif/statue", log=lambda *_: None)
    meta = json.loads((folder / "metadata.json").read_text())
    assert meta["scale"] is None and "Échelle inconnue." in meta["warning"] and "size" not in meta and "unit" not in meta
    card = library.generated_metadata(meta, folder / "export", "statue", {"model_high.glb": {"ok": True}, "model_game.glb": {"ok": True}})
    assert card["scale"]["known"] is False and "height_above_ground" not in card and "inconnue" in card["unit"]


def test_a_failed_finish_leaves_the_export_as_it_was(cfg, fakes):
    folder = _model(cfg)
    before = json.loads((folder / "metadata.json").read_text())
    for key in ("finish_ok", "godot_ok"):
        fakes.update(finish_ok=True, godot_ok=True)
        fakes[key] = False
        with pytest.raises(RuntimeError):
            generated_model.refinish(cfg, "workspace/generatif/statue", height=4, log=lambda *_: None)
        assert (folder / "export/model_high.glb").read_bytes() == b"avant" and not (folder / "export.part").exists()
        assert json.loads((folder / "metadata.json").read_text()) == before


def test_only_a_generated_model_with_its_raw_mesh_is_refinished(cfg, fakes):
    _model(cfg, "sans-brut", raw=False)
    with pytest.raises(FileNotFoundError, match="variant"):
        generated_model.refinish(cfg, "workspace/generatif/sans-brut", height=4)
    imported = cfg["paths"]["workspace"] / "importes" / "banc" / "export"
    imported.mkdir(parents=True)
    (imported / "model_high.glb").write_bytes(b"x")
    (imported / "metadata.json").write_text(json.dumps({"method": "importé"}))
    with pytest.raises(ValueError, match="modèle généré"):
        generated_model.refinish(cfg, "workspace/importes/banc", height=4)


def _conversion(monkeypatch):
    def convert(source, out, blender="blender"):
        out.mkdir(parents=True, exist_ok=True)
        (out / "model.obj").write_text(f"# depuis {Path(source).name}\n")
        return {"obj": str(out / "model.obj"), "objects": 2, "seconds": 0.1}

    monkeypatch.setattr(model_import, "convert", convert)
    monkeypatch.setattr(model_import, "rewrite_textures", lambda obj: {"missing": [], "dropped": []})


def test_a_variant_keeps_the_origin_of_its_model_and_gets_its_own_finish(cfg, fakes, monkeypatch, tmp_path):
    _model(cfg)
    _conversion(monkeypatch)
    edited = tmp_path / "statue avec socle.blend"
    edited.write_bytes(b"blend retouche")
    parent = "workspace/generatif/statue"
    done = generated_model.make_variant(cfg, parent, edited, variant_id="statue-socle", note="socle ajouté",
                                        height=6.5, log=lambda *_: None)
    folder = cfg["paths"]["workspace"] / "generatif" / "statue-socle"
    meta = json.loads((folder / "metadata.json").read_text())
    assert meta["method"] == "génératif" and meta["measured"] is False and "Taille donnée" in meta["warning"]
    assert meta["engine"] == "TRELLIS.2" and meta["source_photos"] == ["/photos/face.jpg"]
    assert meta["variant_of"]["id"] == "statue" and meta["variant_of"]["note"] == "socle ajouté"
    assert meta["variant_of"]["path"] == "workspace/generatif/statue" and meta["variant_of"]["source_name"] == edited.name
    assert meta["location"]["source_kind"] == "osm" and meta["place"] == {"city": "Ville"} and meta["name"] == "Statue dorée"
    assert meta["scale"]["metres"] == 6.5 and meta["scale"]["given"] and done["size"][1] == 6.5
    assert "adapters" not in meta and done["recipe"] is None             # la recette du modèle de départ ne suit pas
    assert (folder / "source/retouche.blend").read_bytes() == b"blend retouche"
    assert (folder / "input_1.png").is_file() and (folder / "export/model_game.glb").is_file()
    assert fakes["calls"][-1] == ["--up", "0,0,1", "--min-island-ratio", "0", "--scale-height", "6.5"]
    card = library.generated_metadata(meta, folder / "export", "statue-socle", {"model_high.glb": {"ok": True}, "model_game.glb": {"ok": True}})
    assert card["variant_of"]["id"] == "statue" and card["method"] == "génératif"
    # La variante se refait comme un modèle généré, à partir de sa conversion, à la même taille.
    generated_model.refinish(cfg, "workspace/generatif/statue-socle", log=lambda *_: None)
    assert fakes["calls"][-1] == ["--up", "0,0,1", "--min-island-ratio", "0", "--scale-height", "6.5"]
    with pytest.raises(FileExistsError):
        generated_model.make_variant(cfg, parent, edited, variant_id="statue-socle")
    with pytest.raises(ValueError, match="autre nom"):
        generated_model.make_variant(cfg, parent, edited, variant_id="statue")
    _model(cfg, "autre")
    with pytest.raises(ValueError, match="propre calcul"):
        generated_model.make_variant(cfg, parent, edited, variant_id="autre", replace=True)
    (tmp_path / "notes.txt").write_text("x")
    with pytest.raises(ValueError, match="format"):
        generated_model.make_variant(cfg, parent, tmp_path / "notes.txt", variant_id="x")


def test_a_hand_made_variant_is_taken_in_place_with_its_recipe_and_position(cfg, fakes, monkeypatch):
    """Le cas de la statue avec socle : dossier fait à la main, GLB retouché dans export/, recette déjà faite."""
    _model(cfg)
    _conversion(monkeypatch)
    folder = _model(cfg, "statue-socle", recipe_size=(2.8, 6.38, 1.95), raw=False)
    (folder / "export" / "model_high.glb").write_bytes(b"glb avec socle")
    os.utime(folder / "export" / "model_high.glb", (time.time() - 100,) * 2)
    meta = json.loads((folder / "metadata.json").read_text())
    meta["location"]["source_kind"] = "gps"                       # position propre à la variante : elle est gardée
    (folder / "metadata.json").write_text(json.dumps(meta))
    done = generated_model.make_variant(cfg, "workspace/generatif/statue", folder / "export" / "model_high.glb",
                                        variant_id="statue-socle", height=6.5, replace=True, log=lambda *_: None)
    meta = json.loads((folder / "metadata.json").read_text())
    assert (folder / "source/retouche.glb").read_bytes() == b"glb avec socle"            # le travail fait main est gardé
    assert b"refait" in (folder / "export/model_high.glb").read_bytes()
    assert b"refait" in (folder / "export/preview.png").read_bytes()                    # autre forme : aperçu à elle
    generated_model.refinish(cfg, "workspace/generatif/statue-socle", height=7, log=lambda *_: None)
    assert b"6.5" not in (folder / "export/model_high.glb").read_bytes()
    first = (folder / "export/preview.png").read_bytes()
    os.utime(folder / "source/retouche.glb", (time.time() + 5,) * 2)                     # retouche reprise depuis
    generated_model.refinish(cfg, "workspace/generatif/statue-socle", height=8, log=lambda *_: None)
    assert (folder / "export/preview.png").read_bytes() != first
    assert done["recipe"] == "gardée" and meta["adapters"]["3d_buggy"]["kind"] == "statue_socle"
    assert meta["location"]["source_kind"] == "gps" and meta["variant_of"]["id"] == "statue"


def test_a_variant_of_a_scaled_model_is_in_metres_without_saying_it_again(cfg, fakes, monkeypatch, tmp_path):
    _model(cfg)
    _conversion(monkeypatch)
    generated_model.refinish(cfg, "workspace/generatif/statue", height=4, log=lambda *_: None)
    edited = tmp_path / "sans-arc.glb"
    edited.write_bytes(b"glb")
    generated_model.make_variant(cfg, "workspace/generatif/statue", edited, variant_id="sans-arc", log=lambda *_: None)
    folder = cfg["paths"]["workspace"] / "generatif" / "sans-arc"
    meta = json.loads((folder / "metadata.json").read_text())
    assert meta["scale"]["known"] and meta["scale"]["metres"] is None and "départ" in meta["scale"]["basis"]
    assert "--scale-height" not in fakes["calls"][-1] and meta["name"] == "Statue dorée"
    parent = cfg["paths"]["workspace"] / "generatif" / "statue" / "metadata.json"
    unnamed = json.loads(parent.read_text())
    del unnamed["name"]
    parent.write_text(json.dumps(unnamed))
    generated_model.make_variant(cfg, "workspace/generatif/statue", edited, variant_id="sans-nom", log=lambda *_: None)
    assert "name" not in json.loads((folder.parent / "sans-nom" / "metadata.json").read_text())   # la bibliothèque garde le sien
    assert buggy.scale_args(meta, None)[0] == ["--scale", "1"]
    card = library.generated_metadata(meta, folder / "export", "sans-arc", {"model_high.glb": {"ok": True}, "model_game.glb": {"ok": True}})
    assert card["scale"]["known"] and card["unit"] == "m"
    generated_model.refinish(cfg, "workspace/generatif/sans-arc", log=lambda *_: None)      # la taille reste connue
    assert json.loads((folder / "metadata.json").read_text())["scale"]["known"]
