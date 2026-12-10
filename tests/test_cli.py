"""Commande chantrea-3d, étapes légères : import, analyse, état, export des métadonnées et publication.

Le disque de données est remplacé par un dossier temporaire (CHANTREA_DATA_ROOT). Les étapes lourdes
(reconstruction, Blender, Godot) sont couvertes par l'essai de bout en bout, pas ici.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import chantrea_3d  # noqa: E402
from exporters import library  # noqa: E402
from test_image_analysis import save, scene  # noqa: E402


@pytest.fixture
def data_root(tmp_path, monkeypatch):
    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("CHANTREA_DATA_ROOT", str(root))
    _free_space_floor(monkeypatch, 0)        # le dossier temporaire est en mémoire vive : quelques Gio seulement
    return root


def _free_space_floor(monkeypatch, gib: float) -> None:
    real = chantrea_3d.settings.load

    def load():
        cfg = real()
        cfg["resources"]["min_free_data_disk_gb"] = gib
        return cfg

    monkeypatch.setattr(chantrea_3d.settings, "load", load)


def _photos(folder: Path, count: int) -> Path:
    folder.mkdir()
    for i in range(count):
        save(scene(i, (800, 600)), folder / f"IMG_{i:02d}.jpg", quality=90)
    return folder


def test_import_analyze_status(data_root, tmp_path, capsys):
    src = _photos(tmp_path / "Lampe Bleue", 6)
    assert chantrea_3d.main(["import", str(src)]) == 0
    assert (data_root / "input/objects/lampe-bleue/import.json").is_file()
    assert len(list((data_root / "input/objects/lampe-bleue/original").iterdir())) == 6

    assert chantrea_3d.main(["analyze", "lampe-bleue"]) == 0
    analysis = json.loads((data_root / "input/objects/lampe-bleue/analysis.json").read_text())
    assert analysis["usable"] == 6 and analysis["verdict"] == "avertissements"     # 6 photos : trop peu, signalé
    assert len(analysis["photo_key"]) == 6

    capsys.readouterr()
    assert chantrea_3d.main(["status"]) == 0
    line = capsys.readouterr().out
    assert "lampe-bleue : 6 photo(s)" in line and "analyse avertissements (6/6)" in line

    # Étapes dans le désordre : message clair, rien de lancé.
    assert chantrea_3d.main(["export", "lampe-bleue"]) == 2
    assert "l'étape optimize n'est pas faite" in capsys.readouterr().out
    assert chantrea_3d.main(["analyze", "inconnu"]) == 2


def test_too_few_photos_is_blocking(data_root, tmp_path, capsys):
    src = _photos(tmp_path / "trois", 3)
    assert chantrea_3d.main(["import", str(src), "--id", "Essai 3"]) == 0
    assert chantrea_3d.main(["analyze", "essai-3"]) == 1
    assert "bloquant" in capsys.readouterr().out


def test_missing_data_disk_stops_everything(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CHANTREA_DATA_ROOT", str(tmp_path / "absent"))
    assert chantrea_3d.main(["status"]) == 2
    assert "disque de données absent" in capsys.readouterr().out


def test_low_disk_space_stops_before_writing(data_root, tmp_path, monkeypatch, capsys):
    src = _photos(tmp_path / "plein", 5)
    _free_space_floor(monkeypatch, 10**6)
    assert chantrea_3d.main(["import", str(src)]) == 2
    assert "Gio libres, il en faut" in capsys.readouterr().out
    assert not (data_root / "input").exists()                         # rien n'a été écrit


def _fake_report() -> dict:
    return {"stages": {
        "sfm": {"images": 24, "registered": 24, "mean_reprojection_error_px": 0.41},
        "coverage": {"largest_azimuth_gap_deg": 15.0, "elevation_min_deg": 20.0, "elevation_max_deg": 45.0},
        "ground": {"plane": {"found": True}},
        "texture_check": {"dark_fraction": 0.0},
        "blender": {"ok": True, "stats": {
            "blender": "5.3.0", "bbox_size": [0.4, 0.3, 0.35], "high_triangles": 200000, "game_triangles": 5000,
            "textures_high": [[4096, 4096]], "textures_game": [[1024, 1024]], "high_glb_bytes": 9000000,
            "game_glb_bytes": 400000,
            "collision": {"type": "convex", "points": [[0, 0, 0], [0.4, 0, 0], [0, 0.35, 0], [0, 0, 0.3]],
                          "faces": 4, "outside_max": 0.0},
            "scale": {"known": True, "factor": 0.17, "basis": "hauteur au-dessus du sol", "metres": 0.35}}},
        "godot": {"model_high.glb": {"ok": True, "godot": "4.7.2-stable"},
                  "model_game.glb": {"ok": True, "godot": "4.7.2-stable", "size": [0.4, 0.35, 0.3]}}}}


def test_metadata_and_publish(tmp_path):
    export, lib = tmp_path / "export", tmp_path / "library"
    export.mkdir()
    meta = library.build_metadata("lampe", _fake_report(), name="Lampe bleue", analysis={"verdict": "ok"},
                                  photos_imported=26)
    assert meta["measured"] is True and meta["scale"]["known"] and meta["unit"] == "m"
    assert meta["size"] == {"x": 0.4, "y": 0.35, "z": 0.3} and meta["collision_hint"]["center"] == [0.0, 0.175, 0.0]
    assert meta["photos"] == {"imported": 26, "used": 24, "aligned": 24}
    assert meta["collision"]["type"] == "convex" and len(meta["collision"]["points"]) == 4   # enveloppe de la finition
    assert str(Path.home()) not in json.dumps(meta)                   # aucun chemin personnel dans la fiche
    (export / "metadata.json").write_text(json.dumps(meta))

    with pytest.raises(FileNotFoundError):                            # GLB absents : refus
        library.publish(export, lib)
    for name in library.FILES.values():
        (export / name).write_bytes(b"contenu " + name.encode())
    entry = library.publish(export, lib, category="mobilier")
    assert entry["path"] == "objects/lampe" and entry["category"] == "mobilier"
    assert (lib / "objects/lampe/model_game.glb").read_bytes() == b"contenu model_game.glb"
    index = json.loads((lib / "index.json").read_text())
    assert [o["id"] for o in index["objects"]] == ["lampe"] and index["version"] == 1

    with pytest.raises(FileExistsError):                              # pas d'écrasement silencieux
        library.publish(export, lib)
    library.publish(export, lib, replace=True, name="Lampe")
    index = json.loads((lib / "index.json").read_text())
    assert len(index["objects"]) == 1 and index["objects"][0]["name"] == "Lampe"


def test_unknown_scale_and_failed_godot_check(tmp_path):
    report = _fake_report()
    report["stages"]["blender"]["stats"]["scale"] = {"known": False}
    report["stages"]["godot"]["model_game.glb"]["ok"] = False
    del report["stages"]["blender"]["stats"]["collision"]         # finition faite avant l'enveloppe convexe
    meta = library.build_metadata("x", report)
    assert meta["collision"] is None
    assert meta["scale"]["known"] is False and "inconnue" in meta["unit"] and meta["scale"]["note"]
    export = tmp_path / "export"
    export.mkdir()
    (export / "metadata.json").write_text(json.dumps(meta))
    for name in library.FILES.values():
        (export / name).write_bytes(b"x")
    with pytest.raises(ValueError):                                   # Godot ne l'a pas chargé : pas publié
        library.publish(export, tmp_path / "library")


def test_reference_height_is_above_ground_not_box():
    """Le scooter : sommet à 1,076 m du sol, boîte de 1,032 m (bas des pneus coupé avec le sol). Une mesure sur
    photo part du point où la roue touche le sol : la référence doit être 1,076 m (défaut trouvé le 10 décembre)."""
    from exporters.library import height_above_ground

    old = {"scale": {"known": True, "basis": "hauteur au-dessus du sol", "metres": 1.076}, "size": {"y": 1.032}}
    assert height_above_ground(old) == 1.076
    assert height_above_ground({**old, "height_above_ground": 1.08}) == 1.08
    assert height_above_ground({"scale": {"known": True, "basis": "longueur", "metres": 1.87}}) is None
    assert height_above_ground({"scale": {"known": False}, "height_above_ground": 2.0}) is None


def test_export_takes_identity_from_published_sheet(tmp_path):
    """La finition retire export/metadata.json : l'export reprend alors nom, ville et position de la fiche publiée."""
    cfg = {"paths": {"library": tmp_path / "lib"}}
    work = tmp_path / "work"
    (work / "export").mkdir(parents=True)
    pub = cfg["paths"]["library"] / "objects" / "obj"
    pub.mkdir(parents=True)
    (pub / "metadata.json").write_text(json.dumps({"name": "Nom OSM", "location": {"pick": "osm", "gps": {}}}))
    assert chantrea_3d._previous_meta(cfg, "obj", work)["name"] == "Nom OSM"
    (work / "export" / "metadata.json").write_text(json.dumps({"name": "Fiche de l'export"}))
    assert chantrea_3d._previous_meta(cfg, "obj", work)["name"] == "Fiche de l'export"
    assert chantrea_3d._previous_meta(cfg, "autre", tmp_path / "rien") == {}
