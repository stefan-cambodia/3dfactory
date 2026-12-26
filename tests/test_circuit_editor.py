"""Envoi à l'éditeur de circuits : paquet dans la boîte de dépôt, révision, sans recette refusé."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from exporters import circuit_editor  # noqa: E402


def _model(tmp_path, *, recipe=True, location=True):
    ws = tmp_path / "data" / "workspace"
    export = ws / "lampe" / "export"
    (export / "buggy").mkdir(parents=True)
    (export / "model_high.glb").write_bytes(b"glb")
    (export / "preview.png").write_bytes(b"png")
    (export / "buggy" / "recipe.png").write_bytes(b"pic")
    (export / "buggy" / "recipe.json").write_text(json.dumps({"v": 1, "kinds": {"lampe": {"name": "Lampe", "parts": []}}}))
    meta = {"id": "lampe", "name": "Lampe", "method": "photogrammétrie", "measured": True}
    if recipe:
        meta["adapters"] = {"3d_buggy": {"kind": "lampe", "name": "Lampe", "parts": 0, "game": {"ok": True},
                                         "files": {"recipe": "buggy/recipe.json", "picture": "buggy/recipe.png"}}}
    if location:
        meta["location"] = {"lat": 10.5, "lon": 104.25, "uncertainty_m": 2.0, "source_kind": "osm", "source": "OSM",
                            "heading": None, "gps": {"first_photo": "a.heic"},
                            "osm": {"chosen": "node/1", "candidates": []}, "pick": "osm"}
    (export / "metadata.json").write_text(json.dumps(meta))
    box = tmp_path / "depot"
    return {"paths": {"workspace": ws, "data_root": tmp_path / "data"}, "circuit_editor": {"inbox": str(box)}}, box


def test_package_is_dropped_whole_and_revised(tmp_path):
    cfg, box = _model(tmp_path)
    path, pkg = circuit_editor.send(cfg, "lampe")
    assert path == box / "lampe.json" and sorted(p.name for p in box.iterdir()) == ["lampe-apercu.png", "lampe.json", "lampe.png"]
    on_disk = json.loads(path.read_text())
    assert on_disk["v"] == 1 and on_disk["status"] == "new" and on_disk["revision"] == 1
    assert on_disk["recipe"]["name"] == "Lampe" and on_disk["landmark"]["osm"] == "node/1"
    assert on_disk["recipe"]["by"] == "Chantrea Systems" and on_disk["credit"] == "Chantrea Systems"
    assert on_disk["landmark"]["photo"] == "a.heic" and on_disk["position"]["source_kind"] == "osm"
    on_disk["status"] = "taken"                                   # l'éditeur l'a pris
    path.write_text(json.dumps(on_disk))
    _, pkg = circuit_editor.send(cfg, "lampe", with_landmark=False)
    assert pkg["revision"] == 2 and pkg["status"] == "new" and pkg["landmark"] is None


def test_no_recipe_no_send(tmp_path):
    cfg, box = _model(tmp_path, recipe=False)
    with pytest.raises(ValueError, match="recette"):
        circuit_editor.send(cfg, "lampe")
    assert not box.exists()


def test_send_refuses_an_absent_disk(tmp_path):
    from exporters import circuit_editor
    assert circuit_editor._on_mounted_disk(tmp_path)
    assert not circuit_editor._on_mounted_disk(Path("/run/media/personne/DISQUE"))   # point de montage vide


def test_package_is_committed_when_the_box_is_a_git_repo(tmp_path):
    import subprocess
    cfg, box = _model(tmp_path)
    _, pkg = circuit_editor.send(cfg, "lampe")
    assert pkg["_git"].startswith("pas un dépôt git")
    subprocess.run(["git", "init", "-q", str(box)], check=True)
    for k, v in (("user.name", "essai"), ("user.email", "essai@example.invalid")):
        subprocess.run(["git", "-C", str(box), "config", k, v], check=True)
    _, pkg = circuit_editor.send(cfg, "lampe", again=True)
    assert pkg["_git"] == "commit fait (dépôt local, sans dépôt distant)"
    log = subprocess.run(["git", "-C", str(box), "log", "--format=%s", "--name-only"], capture_output=True, text=True).stdout
    assert "Envoi lampe, révision 2" in log and "lampe.json" in log and "lampe.png" in log
    remote = tmp_path / "distant.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    subprocess.run(["git", "-C", str(box), "remote", "add", "origin", str(remote)], check=True)
    subprocess.run(["git", "-C", str(box), "push", "-q", "-u", "origin", "HEAD"], check=True, capture_output=True)
    _, pkg = circuit_editor.send(cfg, "lampe", again=True)
    assert pkg["_git"] == "commit fait et envoyé"
    # L'éditeur prend le paquet sans commit (status et taken réécrits) ; l'envoi suivant garde cette réponse à part.
    path = box / "lampe.json"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('"status": "new"', '"status": "taken"').replace(
        '"taken": null', '"taken": {"date": "2026-12-06T08:00:00Z", "note": "pris"}'), encoding="utf-8")
    circuit_editor.send(cfg, "lampe", again=True)
    log = subprocess.run(["git", "-C", str(box), "log", "--format=%s", "-3"], capture_output=True, text=True).stdout
    assert log.splitlines()[:2] == ["Envoi lampe, révision 4", "Réponse de l'éditeur : lampe (taken)"]
    shown = subprocess.run(["git", "-C", str(box), "show", "HEAD~1:lampe.json"], capture_output=True, text=True).stdout
    assert '"status": "taken"' in shown


def _taken(path):
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('"status": "new"', '"status": "taken"').replace(
        '"taken": null', '"taken": {"date": "2026-12-16T08:06:00Z", "note": "pris"}'), encoding="utf-8")


def test_sending_the_same_thing_again_changes_nothing(tmp_path):
    """Vu les 16 et 17 décembre : chaque clic sur « Envoyer » remettait à « new » un paquet déjà pris."""
    cfg, box = _model(tmp_path)
    path, first = circuit_editor.send(cfg, "lampe")
    # Le monument garde sa date d'ajout : un envoi fait un autre jour n'est pas un changement.
    pkg = json.loads(path.read_text())
    pkg["landmark"]["added"] = "2026-12-01"
    path.write_text(json.dumps(pkg, indent=1, ensure_ascii=False), encoding="utf-8")
    _taken(path)
    before = path.read_bytes()
    _, again = circuit_editor.send(cfg, "lampe")
    assert again["_unchanged"] and again["revision"] == 1 and again["status"] == "taken"
    assert again["taken"]["note"] == "pris" and path.read_bytes() == before
    assert circuit_editor.delivery(cfg, "lampe", "lampe")["changed"] is False
    # Forcé : nouvelle révision du même contenu, date d'ajout gardée.
    _, forced = circuit_editor.send(cfg, "lampe", again=True)
    assert forced["revision"] == 2 and forced["status"] == "new" and forced["landmark"]["added"] == "2026-12-01"
    # La recette change : c'est un vrai nouvel envoi.
    recipe = tmp_path / "data" / "workspace" / "lampe" / "export" / "buggy" / "recipe.json"
    recipe.write_text(json.dumps({"v": 1, "kinds": {"lampe": {"name": "Lampe", "parts": [{"s": "box"}]}}}))
    assert circuit_editor.delivery(cfg, "lampe", "lampe")["changed"] is True
    _, changed = circuit_editor.send(cfg, "lampe")
    assert changed["revision"] == 3 and "_unchanged" not in changed
    # Une image refaite aussi.
    (tmp_path / "data" / "workspace" / "lampe" / "export" / "preview.png").write_bytes(b"autre image")
    assert circuit_editor.delivery(cfg, "lampe", "lampe")["changed"] is True
    assert circuit_editor.send(cfg, "lampe")[1]["revision"] == 4


def test_delivery_tells_a_position_added_after_the_send_and_another_model(tmp_path):
    import os
    cfg, box = _model(tmp_path, location=False)
    path, pkg = circuit_editor.send(cfg, "lampe")
    assert pkg["landmark"] is None
    state = circuit_editor.delivery(cfg, "lampe", "lampe")
    assert state["changed"] is False and state["landmark"] is False
    # La position arrive après l'envoi (chantrea-3d locate) : le paquet est à renvoyer.
    meta_path = tmp_path / "data" / "workspace" / "lampe" / "export" / "metadata.json"
    meta = json.loads(meta_path.read_text())
    meta["location"] = {"lat": 10.5, "lon": 104.25, "uncertainty_m": 5.0, "source_kind": "gps", "source": "GPS",
                        "heading": None, "gps": {"first_photo": "a.jpg"}, "pick": "gps"}
    meta_path.write_text(json.dumps(meta))
    later = os.path.getmtime(meta_path) + 3600
    os.utime(meta_path, (later, later))
    assert circuit_editor.delivery(cfg, "lampe", "lampe")["changed"] is True
    assert circuit_editor.send(cfg, "lampe")[1]["landmark"]["lat"] == 10.5
    # Envoyé exprès sans position alors qu'elle existait : rien à renvoyer.
    path.unlink()
    old = os.path.getmtime(meta_path) - 7200
    os.utime(meta_path, (old, old))
    circuit_editor.send(cfg, "lampe", with_landmark=False)
    assert circuit_editor.delivery(cfg, "lampe", "lampe")["changed"] is False
    # Un autre modèle de la même sorte est dans la boîte : on le dit, sans parler de changement.
    sent = json.loads(path.read_text())
    sent["model"]["factory_ref"] = "lampe-avec-socle"
    path.write_text(json.dumps(sent))
    state = circuit_editor.delivery(cfg, "lampe", "lampe")
    assert state["other"] == "lampe-avec-socle" and "changed" not in state
