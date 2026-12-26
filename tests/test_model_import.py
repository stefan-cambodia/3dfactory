"""Import d'un modèle déjà fait, archive .zip de photos, publication d'un modèle généré."""
import json
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from exporters import buggy, library  # noqa: E402
from processing import model_import  # noqa: E402
from processing.image_analysis import importer  # noqa: E402


def test_mtl_keeps_only_colour_rewritten_as_plain_jpeg(tmp_path):
    from PIL import Image

    src = tmp_path / "ailleurs"
    src.mkdir()
    Image.new("RGBA", (8, 8), (200, 10, 10, 128)).save(src / "bois.png")
    out = tmp_path / "conv"
    out.mkdir()
    (out / "model.obj").write_text("mtllib model.mtl\nv 0 0 0\n")
    (out / "model.mtl").write_text("newmtl bois\nKd 1 1 1\n"
                                   f"map_Kd -s 1 1 1 {src / 'bois.png'}\n"
                                   f"map_Bump -bm 0.5 {src / 'normales.png'}\n"
                                   "map_Kd introuvable.png\n")
    r = model_import.rewrite_textures(out / "model.obj")
    mtl = (out / "model.mtl").read_text()
    assert "map_Kd texture_00.jpg" in mtl and "map_Bump" not in mtl and "Kd 1 1 1" in mtl
    assert r["alpha_dropped"] == ["bois.png"] and r["missing"] == ["introuvable.png"]
    assert r["dropped"] == ["map_bump normales.png"]
    with Image.open(out / "texture_00.jpg") as im:
        assert im.format == "JPEG" and im.mode == "RGB" and "icc_profile" not in im.info


def test_unknown_format_and_existing_model_are_refused(tmp_path):
    cfg = {"paths": {"workspace": tmp_path / "ws"}}
    (tmp_path / "x.dae").write_text("")
    with pytest.raises(ValueError, match="format"):
        model_import.import_model(cfg, tmp_path / "x.dae", model_id="x")
    with pytest.raises(ValueError):
        model_import.model_dir(cfg, "../x")
    (tmp_path / "x.glb").write_bytes(b"glb")
    (cfg["paths"]["workspace"] / "importes" / "x" / "export").mkdir(parents=True)
    (cfg["paths"]["workspace"] / "importes" / "x" / "export" / "metadata.json").write_text("{}")
    with pytest.raises(FileExistsError):
        model_import.import_model(cfg, tmp_path / "x.glb", model_id="x")


def test_zip_photos_are_extracted_flat_and_safe(tmp_path):
    archive = tmp_path / "lot.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("lot/IMG_1.jpg", b"a")
        zf.writestr("lot/b/IMG_1.jpg", b"b")                 # même nom, autre sous-dossier
        zf.writestr("../../evasion.jpg", b"c")               # chemin qui sortirait du dossier
        zf.writestr("__MACOSX/lot/._IMG_1.jpg", b"d")
        zf.writestr("lot/lisez-moi.txt", b"e")
    staging = tmp_path / "attente"
    r = importer.extract_zip(archive, staging, {"jpg", "jpeg"}, free_margin_bytes=0)
    names = sorted(p.name for p in staging.iterdir())
    assert names == ["IMG_1.jpg", "b_IMG_1.jpg", "evasion.jpg"] and r["photos"] == 3
    assert not (tmp_path / "evasion.jpg").exists() and [i["file"] for i in r["ignored"]] == ["lot/lisez-moi.txt"]


def test_imported_model_in_metres_needs_no_height_for_the_recipe():
    meta = {"method": "importé", "measured": False, "scale": {"known": True}}
    args, basis = buggy.scale_args(meta, None)
    assert args == ["--scale", "1"] and "importé" in basis
    with pytest.raises(ValueError):
        buggy.scale_args({"method": "importé", "measured": False, "scale": {"known": False}}, None)


def test_generated_model_is_published_with_a_library_card(tmp_path):
    folder = tmp_path / "ws" / "generatif" / "hippocampe"
    export = folder / "export"
    export.mkdir(parents=True)
    for name in library.FILES.values():
        (export / name).write_bytes(b"x")
    (export / "mesh_stats.json").write_text(json.dumps({"bbox_size": [0.4, 0.3, 1.0], "high_triangles": 9,
                                                        "game_triangles": 5, "textures_game": [[512, 512]]}))
    folder_meta = {"method": "génératif", "engine": "TRELLIS.2", "warning": "inventé", "source_photos": ["a.jpg"],
                   "created": "2026-12-04 22:35:17", "place": {"city": "Ville"},
                   "location": {"lat": 10.5, "lon": 104.25, "uncertainty_m": 5.0, "source_kind": "gps", "source": "GPS"}}
    godot = {"model_high.glb": {"ok": True}, "model_game.glb": {"ok": True, "size": [0.4, 1.0, 0.3]}}
    meta = library.generated_metadata(folder_meta, export, "hippocampe", godot)
    assert meta["measured"] is False and meta["scale"]["known"] is False and meta["engine"] == "TRELLIS.2"
    entry = library.publish(export, tmp_path / "lib", category="statues", meta=meta)
    assert entry["id"] == "hippocampe" and entry["method"] == "génératif" and entry["size"]["y"] == 1.0
    assert entry["location"]["lat"] == 10.5 and entry["place"]["city"] == "Ville"   # la position suit le modèle publié
    assert json.loads((tmp_path / "lib/objects/hippocampe/metadata.json").read_text())["warning"] == "inventé"
    assert not (export / "metadata.json").exists()                     # la fiche de génération reste à sa place
    # Republié sans redire le nom ni la catégorie : ceux de la bibliothèque restent (la fiche est refaite sans eux).
    lib = tmp_path / "lib"
    library.publish(export, lib, replace=True, name="Hippocampe du quai",
                    meta=library.generated_metadata(folder_meta, export, "hippocampe", godot))
    entry = library.publish(export, lib, replace=True, meta=library.generated_metadata(folder_meta, export, "hippocampe", godot))
    assert entry["name"] == "Hippocampe du quai" and entry["category"] == "statues"
    assert library.read_index(lib)["objects"][0]["name"] == "Hippocampe du quai"
    named = library.generated_metadata({**folder_meta, "name": "Seahorse"}, export, "hippocampe", godot)
    assert library.publish(export, lib, replace=True, meta=named)["name"] == "Seahorse"      # le nom de la fiche prime
    assert library.publish(export, lib, replace=True, name="Autre", category="art", meta=named)["category"] == "art"
    godot["model_game.glb"]["ok"] = False
    with pytest.raises(ValueError):
        library.publish(export, tmp_path / "lib", replace=True,
                        meta=library.generated_metadata(folder_meta, export, "hippocampe", godot))


@pytest.mark.skipif(not shutil.which("blender"), reason="Blender absent")
def test_blend_file_goes_through_blender(tmp_path):
    """Vrai Blender : un .blend à deux objets visibles et un caché devient un OBJ à deux objets."""
    import subprocess

    make = tmp_path / "make.py"
    make.write_text("import bpy, sys\nbpy.ops.wm.read_factory_settings(use_empty=True)\n"
                    "bpy.ops.mesh.primitive_cube_add(size=1)\nbpy.ops.mesh.primitive_cylinder_add(radius=0.1, location=(1, 0, 0))\n"
                    "bpy.ops.mesh.primitive_cube_add(size=0.2, location=(0, 0, 3)); bpy.context.object.hide_set(True)\n"
                    "bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])\n")
    blend = tmp_path / "essai.blend"
    subprocess.run(["blender", "-b", "--factory-startup", "--python", str(make), "--", str(blend)],
                   capture_output=True, check=True)
    r = model_import.convert(blend, tmp_path / "conv")
    assert r["objects"] == 2 and r["hidden_or_other"] == 1 and Path(r["obj"]).is_file()
