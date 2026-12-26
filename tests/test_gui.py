"""Interface graphique : jeton, chemins permis, traduction des demandes en commandes, calculs et arrêt."""
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gui import server  # noqa: E402


@pytest.fixture
def data(tmp_path, monkeypatch):
    from PIL import Image

    root = tmp_path / "data"
    monkeypatch.setenv("CHANTREA_DATA_ROOT", str(root))
    obj = root / "input" / "objects" / "obj1"
    (obj / "original").mkdir(parents=True)
    photos = []
    for name in ("a.heic", "b.jpg", "c.jpg"):
        if name.endswith(".jpg"):
            Image.new("RGB", (64, 48), (200, 80, 40)).save(obj / "original" / name)
        photos.append({"name": name, "sha256": name, "bytes": 1})
    (obj / "import.json").write_text(json.dumps({"photos": photos}))
    work = root / "workspace" / "obj1"
    work.mkdir(parents=True)
    # l'alignement nomme les copies de travail en .jpg, y compris celle de la photo HEIC
    (work / "report.json").write_text(json.dumps({"stages": {"sfm": {
        "ok": True, "images": 3, "registered": 2, "model_images": {"0": ["a.jpg", "b.jpg"]}}}}))
    (root / "workspace" / "outside.glb").write_bytes(b"glTF")
    (root / "sources").mkdir()
    return root


@pytest.fixture
def running(data):
    app = server.App(0)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.app = app
    app.port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield app, f"http://127.0.0.1:{app.port}"
    httpd.shutdown()


def _get(url, token=None, host=None):
    req = urllib.request.Request(url, headers={k: v for k, v in (("X-Token", token), ("Host", host)) if v})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def test_token_and_host_are_required(running):
    app, base = running
    assert _get(base + "/api/objects")[0] == 403
    assert _get(base + "/api/objects", token="faux")[0] == 403
    assert _get(base + "/api/objects", token=app.token, host="exemple.com")[0] == 403
    assert _get(base + "/", token=None)[0] == 403
    code, body = _get(base + "/api/objects", token=app.token)
    assert code == 200 and json.loads(body)[0]["id"] == "obj1"


def test_data_files_stay_inside_data_root(running, data):
    app, base = running
    assert _get(f"{base}/data/workspace/outside.glb?t={app.token}")[0] == 200
    for bad in ("../../../etc/passwd", "%2e%2e/%2e%2e/%2e%2e/etc/hostname", "input/objects/obj1/import.json.bak"):
        assert _get(f"{base}/data/{bad}?t={app.token}")[0] == 404
    code, body = _get(f"{base}/thumb/object?id=obj1&name=b.jpg&t={app.token}")
    assert code == 200 and body[:2] == b"\xff\xd8"
    assert _get(f"{base}/thumb/object?id=obj1&name=../../x&t={app.token}")[0] == 404


def test_alignment_groups_match_heic_originals(data):
    cfg = server.settings.load()
    detail = server.object_detail(cfg, "obj1")
    groups = {p["name"]: p["group"] for p in detail["photos"]}
    assert groups == {"a.heic": 1, "b.jpg": 1, "c.jpg": None}
    assert server.object_summary(cfg, "obj1")["steps"]["align"] == "2/3"


def test_requests_become_known_commands_only(data):
    cfg = server.settings.load()
    kind, _, target, argv = server.build_job(cfg, {"kind": "optimize", "id": "obj1", "options": {"height": "0.35"}})
    assert argv[-4:] == ["optimize", "obj1", "--height", "0.35"]
    _, _, _, argv = server.build_job(cfg, {"kind": "reconstruct", "id": "obj1",
                                           "options": {"align_only": True, "refine": False}})
    assert "--align-only" in argv and "--refine" not in argv
    _, _, target, argv = server.build_job(cfg, {"kind": "import", "id": "Ma Statue", "sources": [str(data / "sources")]})
    assert target == "ma-statue" and argv[-3:] == [str(data / "sources"), "--id", "ma-statue"]
    _, _, target, argv = server.build_job(cfg, {"kind": "recipe", "id": "obj1", "options": {"turn": "90"}})
    assert target == "obj1" and argv[-4:] == ["recipe", "obj1", "--turn", "90.0"]
    gen = cfg["paths"]["workspace"] / "generatif" / "statue" / "export"
    gen.mkdir(parents=True)
    (gen / "model_high.glb").write_bytes(b"glb")
    _, _, target, argv = server.build_job(cfg, {"kind": "recipe", "path": "workspace/generatif/statue",
                                                "options": {"height": "4", "refresh_game": True}})
    assert target == "workspace/generatif/statue" and argv[-5:] == ["recipe", str(gen.parent), "--refresh-game",
                                                                     "--height", "4.0"]
    for bad in ({"kind": "recipe", "path": "../../etc"}, {"kind": "recipe", "path": "input/objects/obj1"},
                {"kind": "recipe", "path": "workspace/generatif/statue", "options": {"height": "100"}}):
        with pytest.raises(ValueError):
            server.build_job(cfg, bad)
    for bad in ({"kind": "rm"}, {"kind": "analyze", "id": "../obj1"}, {"kind": "analyze", "id": "absent"},
                {"kind": "import", "sources": ["/etc"]}, {"kind": "optimize", "id": "obj1", "options": {"height": "-1"}},
                {"kind": "generate", "photos": [str(data / "sources")]}):
        with pytest.raises(ValueError):
            server.build_job(cfg, bad)


def test_one_job_at_a_time_and_stop(data):
    cfg = server.settings.load()
    jobs = server.Jobs(cfg)
    job = jobs.start("essai", "essai", None, [sys.executable, "-c", "import time; print('prêt' + 'e', flush=True); time.sleep(60)"])
    with pytest.raises(RuntimeError):
        jobs.start("essai", "deux", None, [sys.executable, "-c", "pass"])
    for _ in range(50):
        if "prête" in jobs.tail(job["n"], 0)["text"]:   # absent de la ligne de commande recopiée en tête
            break
        time.sleep(0.1)
    assert jobs.stop()
    job["proc"].wait(timeout=10)
    for _ in range(50):
        if job["finished"]:
            break
        time.sleep(0.1)
    assert job["status"] == "stopped" and job["returncode"] != 0
    assert "KeyboardInterrupt" in jobs.tail(job["n"], 0)["text"]
    done = jobs.start("essai", "trois", None, [sys.executable, "-c", "print('fini')"])
    done["proc"].wait(timeout=10)
    time.sleep(0.3)
    assert done["status"] == "ok"


def test_model_import_publish_and_blender_requests(data, monkeypatch):
    cfg = server.settings.load()
    (data / "sources" / "fontaine.blend").write_bytes(b"BLENDER")
    (data / "sources" / "notes.txt").write_text("x")
    kind, label, target, argv = server.build_job(cfg, {"kind": "model", "file": str(data / "sources" / "fontaine.blend"),
                                                       "options": {"real_size": False, "height": "2.5", "replace": True}})
    assert target == "workspace/importes/fontaine"
    assert argv[-8:] == ["model", str(data / "sources" / "fontaine.blend"), "--id", "fontaine", "--replace",
                         "--unknown-scale", "--height", "2.5"]
    for bad in ({"kind": "model", "file": str(data / "sources" / "notes.txt")}, {"kind": "model", "file": "/etc/passwd"},
                {"kind": "import", "sources": [str(data / "sources" / "notes.txt")]}):
        with pytest.raises(ValueError):
            server.build_job(cfg, bad)
    imp = cfg["paths"]["workspace"] / "importes" / "fontaine" / "export"
    imp.mkdir(parents=True)
    (imp / "model_high.glb").write_bytes(b"glb")
    _, label, target, argv = server.build_job(cfg, {"kind": "publish", "path": "workspace/importes/fontaine",
                                                    "options": {"category": "Mobilier Urbain"}})
    assert target == "workspace/importes/fontaine" and argv[-4:] == ["publish", "workspace/importes/fontaine",
                                                                      "--category", "mobilier-urbain"]
    with pytest.raises(ValueError):
        server.build_job(cfg, {"kind": "publish", "path": "workspace/obj1"})       # pas un modèle importé ou généré
    # le nom du journal d'un calcul visant un dossier ne crée pas de sous-dossier
    jobs = server.Jobs(cfg)
    job = jobs.start("publish", "essai", "workspace/importes/fontaine", [sys.executable, "-c", "pass"])
    assert Path(job["log"]).parent == cfg["paths"]["logs"] / "gui" and "/" not in Path(job["log"]).name
    while jobs.current["status"] == "running":
        time.sleep(0.05)
    # Blender : un GLB du disque de données seulement, lancé détaché
    started = []
    monkeypatch.setattr(server.subprocess, "Popen", lambda argv, **kw: started.append((argv, kw)) or type("P", (), {"pid": 1})())
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/" + name)
    r = server.open_in_blender(cfg, {"paths": ["workspace/importes/fontaine/export/model_high.glb"]})
    assert r["opened"] == "model_high.glb" and started[-1][1]["start_new_session"] is True
    assert started[-1][0][-1] == str(imp / "model_high.glb")
    for bad in ({"path": "../../etc/passwd"}, {"path": "workspace/outside.glb/../../sources/fontaine.blend"},
                {"path": "input/objects/obj1/original/b.jpg"}, {"source_of": "workspace/obj1"}):
        with pytest.raises(ValueError):
            server.open_in_blender(cfg, bad)
    meta = {"id": "fontaine", "source": {"file": str(data / "sources" / "fontaine.blend")}}
    (imp / "metadata.json").write_text(json.dumps(meta))
    r = server.open_in_blender(cfg, {"source_of": "workspace/importes/fontaine"})
    assert started[-1][0][1:] == [str(data / "sources" / "fontaine.blend")]        # un .blend s'ouvre tel quel
    assert server.imported_models(cfg)[0]["source_exists"] is True
    assert server.mount_data_disk(cfg)["mounted"] is True                           # déjà là : rien à faire


def test_locate_and_send_requests(data):
    cfg = server.settings.load()
    _, _, target, argv = server.build_job(cfg, {"kind": "locate", "id": "obj1",
                                                "options": {"osm": True, "pick": "node/1234567890", "heading": "route"}})
    assert target == "obj1" and argv[-6:] == ["locate", "obj1", "--osm", "--pick", "node/1234567890", "--heading", "route"][-6:]
    _, _, _, argv = server.build_job(cfg, {"kind": "locate", "id": "obj1", "options": {"lat": "10.5", "lon": "104.25"}})
    assert argv[-2:] == ["--at", "10.5,104.25"]
    _, _, _, argv = server.build_job(cfg, {"kind": "send", "id": "obj1", "options": {"no_landmark": True}})
    assert argv[-3:] == ["send", "obj1", "--no-landmark"]
    _, _, _, argv = server.build_job(cfg, {"kind": "send", "id": "obj1", "options": {"again": True}})
    assert argv[-3:] == ["send", "obj1", "--again"]
    model = cfg["paths"]["workspace"] / "generatif" / "statue" / "export"
    model.mkdir(parents=True)
    (model / "model_high.glb").write_bytes(b"glb")
    _, _, _, argv = server.build_job(cfg, {"kind": "locate", "path": "workspace/generatif/statue", "options": {}})
    assert argv[-2:] == ["locate", "workspace/generatif/statue"]      # bouton « Lire la position dans les photos sources »
    for bad in ({"kind": "locate", "id": "obj1", "options": {"pick": "node/1; rm"}},
                {"kind": "locate", "id": "obj1", "options": {"lat": "95", "lon": "1"}},
                {"kind": "locate", "id": "obj1", "options": {"lat": "10"}},
                {"kind": "send", "path": "workspace/obj1"}):
        with pytest.raises(ValueError):
            server.build_job(cfg, bad)


def test_measures_are_kept_and_checked(data):
    cfg = server.settings.load()
    good = {"how": "photo", "photo": "a.heic", "what": "hauteur", "ref_label": "Honda Wave 110 : hauteur totale 1,032 m",
            "ref_m": 1.032, "ref_px": 216.0, "obj_px": 720.0, "result_m": 3.44, "at": "2026-12-06T07:00:00",
            "extra": "ignoré"}
    assert server.save_measures(cfg, {"id": "obj1", "measures": [good, {"how": "3d", "result_m": 2.5}]}) == {"saved": 2}
    kept = server.object_detail(cfg, "obj1")["measures"]
    assert [m["result_m"] for m in kept] == [3.44, 2.5] and "extra" not in kept[0]
    for bad in ({"id": "../x", "measures": []}, {"id": "nope", "measures": []},
                {"id": "obj1", "measures": [{"how": "photo"}]},            # sans résultat
                {"id": "obj1", "measures": [{"how": "rm", "result_m": 1}]},  # façon inconnue
                {"id": "obj1", "measures": [{"how": "3d", "result_m": float("nan")}]},
                {"id": "obj1", "measures": [good] * 51}):
        with pytest.raises(ValueError):
            server.save_measures(cfg, bad)
    summary = server.object_summary(cfg, "obj1")
    assert summary["scale_known"] is False and summary["recipe"] is False and summary["located"] is False


def test_job_history_is_kept_with_battery_and_duration(data, monkeypatch):
    cfg = server.settings.load()
    monkeypatch.setattr(server.preflight, "power", lambda: {"on_ac": False, "battery_percent": 77})
    jobs = server.Jobs(cfg)
    job = jobs.start("analyze", "Analyse essai", "obj1", [sys.executable, "-c", "print('ok')"])
    for _ in range(100):
        if job["status"] != "running":
            break
        time.sleep(0.05)
    assert job["status"] == "ok"
    for _ in range(40):                      # l'enregistrement suit la fin du processus
        if (cfg["paths"]["logs"] / "gui" / "history.json").is_file():
            break
        time.sleep(0.05)
    again = server.Jobs(cfg)                 # comme après un redémarrage de l'interface
    kept = again.history[0]
    assert kept["label"] == "Analyse essai" and kept["battery"] == [77, 77] and kept["seconds"] is not None
    assert again.counter == job["n"] and "proc" not in kept


def test_import_options_for_a_chest_camera(data):
    cfg = server.settings.load()
    _, _, _, argv = server.build_job(cfg, {"kind": "import", "id": "tour", "sources": [str(data / "sources")],
                                           "options": {"crop_bottom": 0.4, "no_undistort": True}})
    assert argv[argv.index("--crop-bottom") + 1] == "0.4" and "--no-undistort" in argv
    with pytest.raises(ValueError):
        server.build_job(cfg, {"kind": "import", "sources": [str(data / "sources")], "options": {"crop_bottom": 0.9}})
    gl = data / "sources" / "GL010043.LRV"; gx = data / "sources" / "GX010043.MP4"
    gl.write_bytes(b"x"); gx.write_bytes(b"x")
    assert server.gopro_full(gl) == gx and server.gopro_proxy(gx) == gl


def test_delivery_reads_editor_answer(tmp_path):
    """État du dernier envoi à l'éditeur : révision, réponse ; rien si la boîte ou le paquet manque."""
    from exporters import circuit_editor

    cfg = {"circuit_editor": {"inbox": str(tmp_path / "boite")}}
    assert circuit_editor.delivery(cfg, "rdpoint") is None
    (tmp_path / "boite").mkdir()
    (tmp_path / "boite" / "rdpoint.json").write_text(json.dumps(
        {"revision": 2, "made": "2026-12-10T11:15:00Z", "status": "taken",
         "taken": {"date": "2026-12-10T12:00:00Z", "note": "prise"}}), encoding="utf-8")
    d = circuit_editor.delivery(cfg, "rdpoint")
    assert (d["revision"], d["status"], d["answered"], d["note"]) == (2, "taken", "2026-12-10T12:00:00Z", "prise")
    assert circuit_editor.delivery(cfg, "../rdpoint") is None and circuit_editor.delivery(cfg, None) is None
