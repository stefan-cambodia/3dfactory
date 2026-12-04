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
