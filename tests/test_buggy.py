"""Adaptateur 3D Buggy (exporters/buggy.py) : recette d'un modèle fini, report dans la fiche, publication.

Le script de l'éditeur de circuits et Godot sont remplacés par de petits faux : on vérifie ce que l'adaptateur
leur passe et ce qu'il fait de leur réponse, pas la recette elle-même (testée dans le dépôt du site).
"""
import json
import os
import stat
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from exporters import buggy, library  # noqa: E402

FAKE_FROM_MESH = r'''
import json, sys
a = sys.argv[1:]
opt = lambda k: a[a.index(k) + 1] if k in a else None
parts = [{"t": "box", "at": [0, 0, 0], "size": [1, 1, 1], "color": "#808080"}] * 3
json.dump({"kinds": {opt("--id"): {"name": opt("--name"), "parts": parts}}}, open(opt("--out"), "w"))
json.dump({"parts": 3, "cost": 36, "refused": [], "colours": ["#808080"], "size_m": [1, 1, 1],
           "score": {"1%": {"f": 0.5}, "3%": {"f": 1.0}}, "argv": a}, open(opt("--report"), "w"))
open(opt("--picture"), "wb").write(b"png")
'''

FAKE_GODOT = r'''#!/usr/bin/env python3
import json, sys
a = sys.argv[1:]
src, out = a[a.index("--") + 1], a[a.index("--") + 2]
kinds = json.load(open(src))["kinds"]
json.dump({"v": 1, "void": [], "kinds": {k: {"parts": len(r["parts"]) - KEEP_LESS, "cost": 36, "tris": 36,
           "hit": "solid", "caps": [[0, 0, 1, 1, 0.5, 1]], "min": [-0.5, 0, -0.5], "max": [0.5, 1, 0.5],
           "lod_at": 40.0, "far": {"tris": 24}} for k, r in kinds.items()}}, open(out, "w"))
'''


@pytest.fixture
def cfg(tmp_path):
    tool = tmp_path / "from_mesh.py"
    tool.write_text(FAKE_FROM_MESH)
    data = tmp_path / "data"
    for d in ("workspace", "cache"):
        (data / d).mkdir(parents=True)
    return {"paths": {"data_root": data, "workspace": data / "workspace", "cache": data / "cache"},
            "godot": {"executable": str(tmp_path / "godot"),
                      "targets": [{"id": "3d_buggy", "path": str(tmp_path / "jeu"), "recipe_tool": str(tool)}]}}


def _model(folder: Path, meta: dict, *, meta_beside_export: bool) -> Path:
    export = folder / "export"
    export.mkdir(parents=True)
    (export / "model_high.glb").write_bytes(b"glb")
    (export.parent if meta_beside_export else export).joinpath("metadata.json").write_text(json.dumps(meta))
    return export


def test_kind_id():
    assert buggy.kind_id("hippocampe-kampot") == "hippocampe_kampot"
    assert buggy.kind_id("Scooter Rouge 2") == "scooter_rouge_2"
    assert len(buggy.kind_id("x" * 80)) == 48
    with pytest.raises(ValueError):
        buggy.kind_id("---")


def test_scale_comes_from_the_measure_or_must_be_given():
    measured = {"measured": True, "scale": {"known": True}}
    assert buggy.scale_args(measured, None)[0] == ["--scale", "1"]
    assert buggy.scale_args(measured, 1.1)[0] == ["--height", "1.1"]          # donnée : elle l'emporte, et c'est dit
    assert "remplace" in buggy.scale_args(measured, 1.1)[1]
    for meta in ({"method": "génératif", "measured": False, "scale": None},
                 {"measured": True, "scale": {"known": False}}):
        with pytest.raises(ValueError, match="--height"):
            buggy.scale_args(meta, None)
    with pytest.raises(ValueError):
        buggy.scale_args(measured, 80)                                          # au-delà du format des circuits


def test_recipe_of_a_generated_model(cfg):
    folder = cfg["paths"]["workspace"] / "generatif" / "hippocampe-kampot"
    export = _model(folder, {"method": "génératif", "measured": False, "scale": None}, meta_beside_export=True)
    (export / "buggy").mkdir()
    (export / "buggy" / buggy.GAME_CHECK).write_text("ancien")                  # reste d'une recette précédente
    block = buggy.make_recipe(cfg, "workspace/generatif/hippocampe-kampot", height=4.0, game_check=False)
    assert block["kind"] == "hippocampe_kampot" and block["parts"] == 3 and block["f_score"] == {"1%": 0.5, "3%": 1.0}
    assert block["scale"].startswith("hauteur donnée : 4 m")
    assert not (export / "buggy" / buggy.GAME_CHECK).exists()
    recipes = json.loads((export / "buggy" / "recipe.json").read_text())
    assert recipes["v"] == 1 and list(recipes["kinds"]) == ["hippocampe_kampot"]   # lisible par le jeu et l'atelier
    argv = json.loads((export / "buggy" / "recipe_report.json").read_text())["argv"]
    assert argv[argv.index("--height") + 1] == "4" and argv[0].endswith("model_high.glb")
    meta = json.loads((folder / "metadata.json").read_text())
    assert meta["adapters"]["3d_buggy"]["files"]["recipe"] == "buggy/recipe.json"
    assert "game" not in meta["adapters"]["3d_buggy"]


def test_recipe_checked_by_the_game(cfg, tmp_path, monkeypatch):
    _model(cfg["paths"]["workspace"] / "lampe", {"id": "lampe", "name": "Lampe bleue", "measured": True,
                                                  "scale": {"known": True}}, meta_beside_export=False)
    game = tmp_path / "copie"
    (game / "tools").mkdir(parents=True)
    (game / "tools" / "recipe_check.gd").write_text("")
    monkeypatch.setattr(buggy, "game_copy", lambda cfg, refresh=False: {
        "path": game, "revision": "abc1234", "game_main": "abc1234", "stale": False, "built_s": None})
    godot = Path(cfg["godot"]["executable"])
    for keep_less, ok in ((0, True), (1, False)):                                # le jeu garde tout, puis en écarte une
        godot.write_text(FAKE_GODOT.replace("KEEP_LESS", str(keep_less)))
        godot.chmod(godot.stat().st_mode | stat.S_IEXEC)
        block = buggy.make_recipe(cfg, "lampe")
        assert block["name"] == "Lampe bleue" and block["scale"].startswith("échelle mesurée")
        g = block["game"]
        assert g["ok"] is ok and g["parts"] == 3 and g["parts_kept"] == 3 - keep_less and g["capsules"] == 1
        assert block["files"]["game_check"] == "buggy/recipe_game_check.json"


def test_missing_game_check_tool_is_reported_not_fatal(cfg, tmp_path, monkeypatch):
    _model(cfg["paths"]["workspace"] / "lampe", {"measured": True, "scale": {"known": True}}, meta_beside_export=False)
    (tmp_path / "copie").mkdir()
    monkeypatch.setattr(buggy, "game_copy", lambda cfg, refresh=False: {
        "path": tmp_path / "copie", "revision": "old", "game_main": "new", "stale": True, "built_s": None})
    block = buggy.make_recipe(cfg, "lampe")
    assert block["game"]["ok"] is None and "recipe_check.gd" in block["game"]["error"]


def test_unknown_model(cfg):
    with pytest.raises(FileNotFoundError):
        buggy.make_recipe(cfg, "absent", height=1.0)


def test_carry_over_only_when_the_recipe_is_newer(tmp_path):
    export = tmp_path / "export"
    (export / "buggy").mkdir(parents=True)
    model, recipe = export / "model_high.glb", export / "buggy" / "recipe.json"
    model.write_bytes(b"glb")
    recipe.write_text("{}")
    old = {"adapters": {"3d_buggy": {"kind": "x"}}}
    now = time.time()
    os.utime(model, (now - 10, now - 10))
    assert buggy.carry_over(old, export) == {"kind": "x"}
    os.utime(model, (now + 10, now + 10))                                       # modèle refait après la recette
    assert buggy.carry_over(old, export) is None
    assert buggy.carry_over(None, export) is None


def test_publish_carries_a_valid_recipe_and_drops_a_stale_one(tmp_path):
    export, lib = tmp_path / "export", tmp_path / "library"
    (export / "buggy").mkdir(parents=True)
    for name in library.FILES.values():
        (export / name).write_bytes(b"x")
    (export / "buggy" / "recipe.json").write_text("{}")
    meta = {"id": "lampe", "name": "Lampe", "category": None, "method": "photogrammétrie", "measured": True,
            "scale": {"known": True}, "unit": "m", "size": {}, "triangles": {"game": 1}, "textures": {"game": []},
            "files": dict(library.FILES), "godot": {"high_loads": True, "game_loads": True},
            "adapters": {"3d_buggy": {"kind": "lampe", "files": {"recipe": "buggy/recipe.json"}}}}
    (export / "metadata.json").write_text(json.dumps(meta))
    entry = library.publish(export, lib)
    assert (lib / "objects/lampe/buggy/recipe.json").is_file()
    assert entry["adapters"] == {"3d_buggy": {"kind": "lampe", "files": {"recipe": "buggy/recipe.json"}}}
    del meta["adapters"]                                                        # objet refait, recette pas encore
    (export / "metadata.json").write_text(json.dumps(meta))
    entry = library.publish(export, lib, replace=True)
    assert not (lib / "objects/lampe/buggy").exists() and entry["adapters"] == {}
