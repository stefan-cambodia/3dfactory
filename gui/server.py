#!/usr/bin/env python3
"""Interface graphique de Chantrea 3D Factory : un petit serveur local et une page (gui/index.html).

    ./chantrea-3d-gui            démarre le serveur s'il ne tourne pas et ouvre la fenêtre
    .venv/bin/python -B gui/server.py [--port 8765]

Le serveur n'écoute que sur 127.0.0.1. Chaque requête de l'API doit porter le jeton tiré au démarrage
(en-tête X-Token, ou ?t= pour les fichiers) : une autre page ouverte dans le navigateur ne peut donc ni lire
les dossiers ni lancer de calcul. Les calculs passent par les commandes existantes (tools/chantrea_3d.py,
tools/generate_from_photos.py), lancées une à la fois, avec leurs propres garde-fous ; leur sortie est écrite
dans logs/gui/ sur le disque de données. Rien n'est jamais passé à un shell.
"""
from __future__ import annotations

import argparse
import io
import json
import mimetypes
import os
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from processing import preflight, settings  # noqa: E402
from processing.image_analysis import importer  # noqa: E402

PAGE = Path(__file__).resolve().parent / "index.html"
DEFAULT_PORT = 8765


def state_file(port: int) -> Path:
    """Adresse et jeton du serveur, pour le lanceur. Un fichier par port : un serveur d'essai ne cache pas l'autre."""
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    return runtime / ("chantrea-3d-gui.json" if port == DEFAULT_PORT else f"chantrea-3d-gui-{port}.json")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
PHOTO_EXT = {"jpg", "jpeg", "png", "heic", "heif", "tif", "tiff", "webp"}
SERVED_EXT = {".glb", ".png", ".jpg", ".jpeg", ".json", ".log", ".txt"}
PY = str(ROOT / ".venv" / "bin" / "python")
PY_GEN = str(ROOT / ".venv-gen" / "bin" / "python")
CLI = str(ROOT / "tools" / "chantrea_3d.py")
GEN = str(ROOT / "tools" / "generate_from_photos.py")


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _under(path: Path, roots: list[Path]) -> bool:
    path = path.resolve()
    return any(path == r or r in path.parents for r in (x.resolve() for x in roots))


def _browse_roots(cfg: dict) -> list[Path]:
    """Dossiers que le sélecteur de fichiers peut parcourir : le dossier personnel et les disques montés."""
    return [Path.home(), Path(f"/run/media/{os.environ.get('USER', '')}"), cfg["paths"]["data_root"]]


# ----------------------------------------------------------------------------------------------------- machine
def heavy_lock_holder() -> str | None:
    """Le verrou « un seul calcul lourd » est-il tenu par un processus vivant ? (sans le prendre)"""
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    text = (runtime / "chantrea-3d-factory.lock").read_text() if (runtime / "chantrea-3d-factory.lock").is_file() \
        else ""
    m = re.match(r"pid (\d+)", text)
    if not m:
        return None
    try:
        cmd = Path(f"/proc/{m.group(1)}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        return None
    return cmd.strip() if "chantrea" in cmd else None


def machine(cfg: dict) -> dict:
    import shutil

    import psutil

    data_root = cfg["paths"]["data_root"]
    out = {"data_root": str(data_root), "mounted": data_root.is_dir(), "power": preflight.power(),
           "available_ram_gib": round(psutil.virtual_memory().available / 2**30, 1),
           "total_ram_gib": round(psutil.virtual_memory().total / 2**30, 1),
           "free_system_gib": round(shutil.disk_usage(Path.home()).free / 2**30, 1),
           "cpu_percent": psutil.cpu_percent(interval=None), "heavy_lock": heavy_lock_holder(),
           "limits": {k: cfg["resources"].get(k) for k in ("min_available_ram_gb", "min_free_data_disk_gb",
                                                          "min_free_system_disk_gb", "min_battery_percent")},
           "generative_env": Path(PY_GEN).is_file()}
    if out["mounted"]:
        out["free_data_gib"] = round(shutil.disk_usage(data_root).free / 2**30, 1)
    return out


# ----------------------------------------------------------------------------------------------------- objects
def object_ids(cfg: dict) -> list[str]:
    root = cfg["paths"]["input"]
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if (p / importer.MANIFEST).is_file())


def object_summary(cfg: dict, object_id: str) -> dict:
    object_dir, work = cfg["paths"]["input"] / object_id, cfg["paths"]["workspace"] / object_id
    manifest = importer.read_manifest(object_dir) or {"photos": []}
    analysis = _read(object_dir / "analysis.json")
    report = _read(work / "report.json") or {}
    stages = report.get("stages", {})
    published = _read(cfg["paths"]["library"] / "objects" / object_id / "metadata.json")
    meta = _read(work / "export" / "metadata.json")
    sfm = stages.get("sfm", {})
    return {
        "id": object_id, "name": (meta or {}).get("name") or (published or {}).get("name"),
        "photos": len(manifest["photos"]),
        "videos": len(manifest.get("videos", [])),
        "steps": {
            "import": True if manifest["photos"] else None,
            "analyze": None if not analysis else analysis["verdict"],
            "align": None if not sfm else (f"{sfm['registered']}/{sfm['images']}" if sfm.get("ok") else False),
            "reconstruct": report.get("reconstructed"),
            "optimize": stages.get("blender", {}).get("ok"),
            "export": report.get("exported") if meta else None,
            "publish": bool(published) or None,
        },
        "thumb": manifest["photos"][0]["name"] if manifest["photos"] else None,
        "preview": (work / "export" / "preview.png").is_file(),
    }


def object_detail(cfg: dict, object_id: str) -> dict:
    object_dir, work = cfg["paths"]["input"] / object_id, cfg["paths"]["workspace"] / object_id
    manifest = importer.read_manifest(object_dir)
    if manifest is None:
        raise LookupError(object_id)
    analysis = _read(object_dir / "analysis.json") or {}
    report = _read(work / "report.json") or {}
    stages = report.get("stages", {})
    by_name = {p["name"]: p for p in analysis.get("photos", [])}
    sfm = stages.get("sfm", {})
    groups = sorted(sfm.get("model_images", {}).values(), key=len, reverse=True) if sfm.get("ok") else []
    # L'alignement nomme les copies de travail (JPEG) : on rapproche par le nom sans extension.
    group_of = {Path(n).stem: i + 1 for i, g in enumerate(groups) for n in g}
    photos = []
    for p in manifest["photos"]:
        a = by_name.get(p["name"], {})
        photos.append({"name": p["name"], "bytes": p.get("bytes"), "origin": p.get("origin"),
                       "verdict": a.get("verdict"), "use": a.get("use"), "issues": a.get("issues", []),
                       "blur_px": a.get("blur_px"), "taken": a.get("taken"), "size": [a.get("width"), a.get("height")],
                       "group": group_of.get(Path(p["name"]).stem) if sfm.get("ok") else None})
    blender = stages.get("blender", {}).get("stats", {})
    files = {k: (work / "export" / f).is_file() for k, f in
             (("high", "model_high.glb"), ("game", "model_game.glb"), ("preview", "preview.png"))}
    published = _read(cfg["paths"]["library"] / "objects" / object_id / "metadata.json")
    return {
        "summary": object_summary(cfg, object_id),
        "photos": photos,
        "videos": manifest.get("videos", []),
        "analysis": {k: analysis.get(k) for k in ("verdict", "count", "usable", "median_blur_px", "messages",
                                                  "near_duplicates", "cameras", "analyzed", "single_camera")},
        "alignment": None if not sfm else {
            "ok": sfm.get("ok"), "images": sfm.get("images"), "registered": sfm.get("registered"),
            "groups": [len(g) for g in groups], "error_px": sfm.get("mean_reprojection_error_px"),
            "seconds": sfm.get("seconds")},
        "coverage": stages.get("coverage"),
        "reconstruct": {"done": report.get("reconstructed"), "seconds": report.get("reconstruct_seconds"),
                        "started": report.get("started"),
                        "texture_dark_fraction": stages.get("texture_check", {}).get("dark_fraction")},
        "optimize": None if not blender else {"bbox": blender.get("bbox_size"), "scale": blender.get("scale"),
                                              "triangles": [blender.get("high_triangles"),
                                                            blender.get("game_triangles")]},
        "export": _read(work / "export" / "metadata.json"),
        "published": published,
        "files": files,
    }


def generated_models(cfg: dict) -> list[dict]:
    """Modèles faits par l'IA générative : tout dossier du workspace dont metadata.json dit « génératif »."""
    out = []
    root = cfg["paths"]["workspace"]
    if not root.is_dir():
        return out
    for meta_path in sorted(root.glob("*/metadata.json")) + sorted(root.glob("*/*/metadata.json")) \
            + sorted(root.glob("*/*/*/metadata.json")):
        meta = _read(meta_path)
        if not meta or meta.get("method") != "génératif":
            continue
        d = meta_path.parent
        rel = d.relative_to(cfg["paths"]["data_root"]).as_posix()
        report = _read(d / "report.json") or {}
        seconds = sum((r.get("generation") or {}).get("seconds") or 0 for r in report.get("results", []))
        out.append({"path": rel, "name": d.name, "group": d.parent.name, "engine": meta.get("engine"),
                    "photos": len(meta.get("source_photos", [])), "azimuths": meta.get("azimuths_deg"),
                    "triangles": meta.get("triangles"), "created": meta.get("created"),
                    "warning": meta.get("warning"), "seconds": round(seconds) or None,
                    "collision": _collision_summary(meta.get("collision")),
                    "files": {k: f"{rel}/{v}" for k, v in (meta.get("files") or {}).items()
                              if (d / v).is_file()},
                    "inputs": [f"{rel}/{p.name}" for p in sorted(d.glob("input_*.png"))]})
    out.sort(key=lambda m: m.get("created") or "", reverse=True)
    return out


def _collision_summary(col: dict | None) -> dict | None:
    """Ce que la page affiche de l'enveloppe de collision (sans la liste des points)."""
    if not col:
        return None
    return {"type": col.get("type"), "points": len(col.get("points", [])), "outside_max": col.get("outside_max")}


def library(cfg: dict) -> dict:
    index = _read(cfg["paths"]["library"] / "index.json") or {"objects": []}
    for o in index.get("objects", []):
        o["files_url"] = {k: f"library/{o['path']}/{v}" for k, v in (o.get("files") or {}).items()}
    return index


# -------------------------------------------------------------------------------------------------- thumbnails
_thumb_lock = threading.Semaphore(3)


def thumbnail(cfg: dict, source: Path, side: int = 360) -> bytes:
    """Vignette JPEG sans métadonnées (ni GPS ni date), gardée dans cache/gui_thumbs/ du disque de données."""
    from PIL import Image, ImageOps

    st = source.stat()
    import hashlib

    key = hashlib.sha1(f"{source}|{st.st_size}|{int(st.st_mtime)}|{side}".encode()).hexdigest()[:20] + ".jpg"
    cache = cfg["paths"]["cache"] / "gui_thumbs"
    hit = cache / key
    if hit.is_file():
        return hit.read_bytes()
    with _thumb_lock:
        if source.suffix.lower() in (".heic", ".heif"):
            import pillow_heif
            pillow_heif.register_heif_opener()
        with Image.open(source) as im:
            im.draft("RGB", (side * 2, side * 2))
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                flat = Image.new("RGB", im.size, (128, 128, 128))
                flat.paste(im, mask=im.getchannel("A"))
                im = flat
            im = im.convert("RGB")
            im.thumbnail((side, side))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=82)
    data = buf.getvalue()
    try:
        cache.mkdir(parents=True, exist_ok=True)
        hit.write_bytes(data)
    except OSError:
        pass
    return data


# ---------------------------------------------------------------------------------------------------------- jobs
class Jobs:
    """Un calcul à la fois, lancé par l'interface. Sortie écrite au fil de l'eau dans logs/gui/."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.current: dict | None = None
        self.history: list[dict] = []
        self.counter = 0

    def public(self, job: dict | None) -> dict | None:
        if job is None:
            return None
        return {k: job[k] for k in ("n", "kind", "label", "target", "argv_text", "started", "finished",
                                    "status", "returncode", "log")}

    def start(self, kind: str, label: str, target: str | None, argv: list[str], *, cwd: Path = ROOT) -> dict:
        with self.lock:
            if self.current and self.current["status"] == "running":
                raise RuntimeError(f"un calcul est déjà en cours : {self.current['label']}")
            self.counter += 1
            logs = self.cfg["paths"]["logs"] / "gui"
            logs.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            log = logs / f"{stamp}-{kind}{'-' + target if target else ''}.log"
            argv_text = " ".join(a if re.match(r"^[\w./:=+-]+$", a) else repr(a) for a in argv)
            fh = open(log, "w", encoding="utf-8")
            fh.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} {argv_text}\n")
            fh.flush()
            env = dict(os.environ, PYTHONUNBUFFERED="1")
            proc = subprocess.Popen(argv, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    env=env, start_new_session=True)
            job = {"n": self.counter, "kind": kind, "label": label, "target": target, "argv_text": argv_text,
                   "started": time.strftime("%Y-%m-%d %H:%M:%S"), "finished": None, "status": "running",
                   "returncode": None, "log": str(log), "proc": proc, "fh": fh}
            self.current = job
            threading.Thread(target=self._wait, args=(job,), daemon=True).start()
            return job

    def _wait(self, job: dict) -> None:
        code = job["proc"].wait()
        job["fh"].write(f"\n# fin {time.strftime('%Y-%m-%d %H:%M:%S')}, code {code}\n")
        job["fh"].close()
        with self.lock:
            job["returncode"] = code
            job["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
            if job["status"] == "running":
                job["status"] = "ok" if code == 0 else "failed"
            self.history.insert(0, job)
            del self.history[20:]

    def stop(self) -> bool:
        job = self.current
        if not job or job["status"] != "running":
            return False
        job["status"] = "stopped"
        try:
            os.killpg(job["proc"].pid, signal.SIGINT)   # comme Ctrl+C : les commandes se terminent proprement
        except ProcessLookupError:
            return True

        def escalate():
            time.sleep(20)
            if job["proc"].poll() is None:
                try:
                    os.killpg(job["proc"].pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        threading.Thread(target=escalate, daemon=True).start()
        return True

    def tail(self, n: int, offset: int) -> dict:
        job = self.current if self.current and self.current["n"] == n else \
            next((j for j in self.history if j["n"] == n), None)
        if job is None:
            raise LookupError(n)
        with open(job["log"], "rb") as fh:
            fh.seek(offset)
            data = fh.read(512 * 1024)
        return {"job": self.public(job), "text": data.decode("utf-8", errors="replace"), "offset": offset + len(data)}


def _num(v, kind=float, lo=None, hi=None):
    if v in (None, ""):
        return None
    x = kind(v)
    if (lo is not None and x < lo) or (hi is not None and x > hi):
        raise ValueError(f"valeur hors limites : {v}")
    return x


def build_job(cfg: dict, body: dict) -> tuple[str, str, str | None, list[str]]:
    """Traduit une demande de la page en ligne de commande, en ne gardant que des options connues."""
    kind = body.get("kind")
    o = body.get("options") or {}
    cli = [PY, "-B", "-u", CLI]

    def need_id():
        object_id = body.get("id", "")
        if not ID_RE.match(object_id) or not (cfg["paths"]["input"] / object_id / importer.MANIFEST).is_file():
            raise ValueError(f"objet inconnu : {object_id!r}")
        return object_id

    def flag(name, opt):
        return [opt] if o.get(name) else []

    if kind == "import":
        sources = [Path(s) for s in body.get("sources", [])]
        if not sources:
            raise ValueError("aucune source choisie")
        for s in sources:
            if not s.exists() or not _under(s, _browse_roots(cfg)):
                raise ValueError(f"source introuvable ou hors des dossiers permis : {s}")
        argv = cli + ["import", *map(str, sources)]
        object_id = None
        if body.get("id"):
            object_id = importer.slugify(body["id"])
            argv += ["--id", object_id]
        if (f := _num(o.get("frames"), int, 5, 400)) is not None:
            argv += ["--frames", str(f)]
        return kind, f"Import{' de ' + object_id if object_id else ''}", object_id, argv
    if kind == "analyze":
        object_id = need_id()
        return kind, f"Analyse de {object_id}", object_id, cli + ["analyze", object_id]
    if kind == "reconstruct":
        object_id = need_id()
        argv = cli + ["reconstruct", object_id]
        argv += flag("align_only", "--align-only") + flag("restart", "--restart") + flag("force", "--force") \
            + flag("refine", "--refine") + flag("keep_ground", "--keep-ground") + flag("all_photos", "--all-photos")
        if (r := _num(o.get("resolution_level"), int, 0, 3)) is not None:
            argv += ["--resolution-level", str(r)]
        label = ("Alignement seul" if o.get("align_only") else "Reconstruction") + f" de {object_id}"
        return kind, label, object_id, argv
    if kind == "optimize":
        object_id = need_id()
        argv = cli + ["optimize", object_id] + flag("force", "--force")
        if (h := _num(o.get("height"), float, 0.001, 1000)) is not None:
            argv += ["--height", str(h)]
        elif (L := _num(o.get("longest"), float, 0.001, 1000)) is not None:
            argv += ["--longest", str(L)]
        if (t := _num(o.get("game_triangles"), int, 200, 200000)) is not None:
            argv += ["--game-triangles", str(t)]
        if (t := _num(o.get("game_texture"), int, 128, 4096)) is not None:
            argv += ["--game-texture", str(t)]
        return kind, f"Finition de {object_id}", object_id, argv
    if kind == "export":
        object_id = need_id()
        argv = cli + ["export", object_id]
        if o.get("name"):
            argv += ["--name", str(o["name"])[:120]]
        return kind, f"Export de {object_id}", object_id, argv
    if kind == "publish":
        object_id = need_id()
        argv = cli + ["publish", object_id] + flag("replace", "--replace")
        if o.get("category"):
            argv += ["--category", importer.slugify(str(o["category"]))]
        if o.get("name"):
            argv += ["--name", str(o["name"])[:120]]
        return kind, f"Publication de {object_id}", object_id, argv
    if kind == "doctor":
        return kind, "Diagnostic", None, cli + ["doctor"]
    if kind == "generate":
        if not Path(PY_GEN).is_file():
            raise ValueError("l'environnement génératif .venv-gen manque")
        photos = [Path(p) for p in body.get("photos", [])]
        if not 1 <= len(photos) <= 2:
            raise ValueError("une ou deux photos")
        for p in photos:
            if not p.is_file() or not _under(p, _browse_roots(cfg)) or p.suffix.lower().lstrip(".") not in PHOTO_EXT:
                raise ValueError(f"photo introuvable ou refusée : {p}")
        name = importer.slugify(body.get("name") or photos[0].stem)
        if not NAME_RE.match(name):
            raise ValueError("nom de sortie invalide")
        out = cfg["paths"]["workspace"] / "generatif" / name
        if (out / "report.json").is_file() and not o.get("overwrite"):
            raise ValueError(f"« {name} » existe déjà : choisir un autre nom")
        engine = o.get("engine", "auto")
        if engine not in ("auto", "trellis", "triposr"):
            raise ValueError("moteur inconnu")
        argv = [PY_GEN, "-B", "-u", GEN, *map(str, photos), "--out", str(out), "--engine", engine]
        if len(photos) == 2 and (ang := _num(o.get("angle2"), float, -360, 360)) is not None:
            argv += ["--angle2", str(ang)]
        if o.get("attention") in ("fast", "exact"):
            argv += ["--attention", o["attention"]]
        return kind, f"Génération « {name} » ({engine})", name, argv
    raise ValueError(f"demande inconnue : {kind!r}")


# --------------------------------------------------------------------------------------------------------- serveur
class Handler(BaseHTTPRequestHandler):
    server_version = "chantrea-3d-gui"

    @property
    def app(self) -> "App":
        return self.server.app  # type: ignore[attr-defined]

    def log_message(self, fmt, *args):   # pas de journal par requête
        pass

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, data, code: int = 200) -> None:
        self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, code: int, text: str) -> None:
        self._json({"error": text}, code)

    def _allowed(self, query: dict) -> bool:
        host = self.headers.get("Host", "")
        if host not in (f"127.0.0.1:{self.app.port}", f"localhost:{self.app.port}"):
            return False   # protège d'une page tierce qui ferait pointer un nom de domaine sur 127.0.0.1
        token = self.headers.get("X-Token") or (query.get("t") or [""])[0]
        return secrets.compare_digest(token, self.app.token)

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        path = unquote(url.path)
        if path in ("/", "/index.html"):
            if not self._allowed(q):
                return self._send(403, "Ouvrir l'interface avec ./chantrea-3d-gui".encode(), "text/plain; charset=utf-8")
            return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8",
                              {"Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline' "
                               "https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                               "connect-src 'self' https://cdn.jsdelivr.net blob: data:; frame-ancestors 'none'"})
        if not self._allowed(q):
            return self._error(403, "jeton absent ou faux")
        cfg = self.app.cfg
        try:
            if path == "/api/state":
                job = self.app.jobs.current
                return self._json({"machine": machine(cfg), "job": self.app.jobs.public(job),
                                   "history": [self.app.jobs.public(j) for j in self.app.jobs.history[:8]]})
            if path == "/api/objects":
                return self._json([object_summary(cfg, i) for i in object_ids(cfg)])
            if path.startswith("/api/objects/"):
                object_id = path.split("/")[3]
                if not ID_RE.match(object_id):
                    return self._error(404, "objet inconnu")
                return self._json(object_detail(cfg, object_id))
            if path == "/api/generated":
                return self._json(generated_models(cfg))
            if path == "/api/library":
                return self._json(library(cfg))
            if path == "/api/browse":
                return self._json(self._browse(cfg, (q.get("path") or [""])[0]))
            if path == "/api/log":
                return self._json(self.app.jobs.tail(int(q["n"][0]), int((q.get("from") or ["0"])[0])))
            if path == "/thumb/object":
                object_id, name = q["id"][0], q["name"][0]
                if not ID_RE.match(object_id) or "/" in name or name.startswith("."):
                    return self._error(404, "introuvable")
                src = cfg["paths"]["input"] / object_id / "original" / name
                return self._send(200, thumbnail(cfg, src, int((q.get("side") or ["360"])[0])), "image/jpeg")
            if path == "/thumb/file":
                src = Path(q["path"][0])
                if not src.is_file() or not _under(src, _browse_roots(cfg)) \
                        or src.suffix.lower().lstrip(".") not in PHOTO_EXT:
                    return self._error(404, "introuvable")
                return self._send(200, thumbnail(cfg, src, int((q.get("side") or ["240"])[0])), "image/jpeg")
            if path.startswith("/data/"):
                rel = path[len("/data/"):]
                src = (cfg["paths"]["data_root"] / rel)
                if not _under(src, [cfg["paths"]["data_root"]]) or not src.is_file() \
                        or src.suffix.lower() not in SERVED_EXT:
                    return self._error(404, "introuvable")
                ctype = "model/gltf-binary" if src.suffix.lower() == ".glb" else \
                    (mimetypes.guess_type(src.name)[0] or "application/octet-stream")
                return self._send(200, src.read_bytes(), ctype)
        except LookupError:
            return self._error(404, "introuvable")
        except (KeyError, ValueError) as exc:
            return self._error(400, str(exc))
        except OSError as exc:
            return self._error(500, str(exc))
        return self._error(404, "introuvable")

    def do_POST(self):
        url = urlparse(self.path)
        if not self._allowed(parse_qs(url.query)):
            return self._error(403, "jeton absent ou faux")
        length = int(self.headers.get("Content-Length") or 0)
        if length > 64 * 1024:
            return self._error(413, "demande trop grande")
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._error(400, "JSON illisible")
        cfg = self.app.cfg
        if url.path == "/api/jobs":
            if not cfg["paths"]["data_root"].is_dir():
                return self._error(409, f"disque de données absent : {cfg['paths']['data_root']}. "
                                        "S'il n'est pas monté : udisksctl mount -b /dev/sda1")
            try:
                kind, label, target, argv = build_job(cfg, body)
                job = self.app.jobs.start(kind, label, target, argv)
            except ValueError as exc:
                return self._error(400, str(exc))
            except RuntimeError as exc:
                return self._error(409, str(exc))
            return self._json({"job": self.app.jobs.public(job)})
        if url.path == "/api/jobs/stop":
            return self._json({"stopped": self.app.jobs.stop()})
        return self._error(404, "introuvable")

    def _browse(self, cfg: dict, raw: str) -> dict:
        roots = _browse_roots(cfg)
        path = Path(raw).expanduser() if raw else Path.home()
        if not path.is_dir() or not _under(path, roots):
            path = Path.home()
        path = path.resolve()
        entries = []
        try:
            children = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError as exc:
            return {"path": str(path), "error": str(exc), "entries": [], "places": self._places(cfg)}
        for p in children:
            if p.name.startswith("."):
                continue
            try:
                if p.is_dir():
                    entries.append({"name": p.name, "type": "dir"})
                else:
                    ext = p.suffix.lower().lstrip(".")
                    kind = "photo" if ext in PHOTO_EXT else "video" if ext in importer.VIDEO_EXTENSIONS else None
                    if kind:
                        entries.append({"name": p.name, "type": kind, "bytes": p.stat().st_size})
            except OSError:
                continue
        parent = path.parent if path != path.parent and _under(path.parent, roots) else None
        return {"path": str(path), "parent": str(parent) if parent else None, "entries": entries,
                "places": self._places(cfg)}

    @staticmethod
    def _places(cfg: dict) -> list[dict]:
        home = Path.home()
        places = [{"label": "Dossier personnel", "path": str(home)}]
        for name in ("Téléchargements", "Downloads", "Images", "Pictures", "Vidéos", "Videos"):
            if (home / name).is_dir():
                places.append({"label": name, "path": str(home / name)})
        if cfg["paths"]["data_root"].is_dir():
            places.append({"label": "Disque de données", "path": str(cfg["paths"]["data_root"])})
        return places


class App:
    def __init__(self, port: int):
        self.cfg = settings.load()
        self.port = port
        self.token = secrets.token_urlsafe(24)
        self.jobs = Jobs(self.cfg)


def main() -> int:
    ap = argparse.ArgumentParser(description="interface graphique locale de Chantrea 3D Factory")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    a = ap.parse_args()
    app = App(a.port)
    httpd = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    httpd.daemon_threads = True
    httpd.app = app  # type: ignore[attr-defined]
    url = f"http://127.0.0.1:{a.port}/?t={app.token}"
    # Le jeton est rangé dans le dossier d'exécution de l'utilisateur (lisible par lui seul) pour le lanceur.
    STATE_FILE = state_file(a.port)
    STATE_FILE.write_text(json.dumps({"pid": os.getpid(), "port": a.port, "url": url}), encoding="utf-8")
    os.chmod(STATE_FILE, 0o600)
    print("Chantrea 3D Factory, interface :", url, flush=True)

    def bye(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, bye)
    # Lancé en arrière-plan (nohup … &), le serveur hérite d'un Ctrl+C ignoré, que ses calculs hériteraient à leur
    # tour : le bouton « Arrêter » serait sans effet. On rétablit le comportement normal.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if app.jobs.current and app.jobs.current["status"] == "running":
            print("calcul en cours laissé à lui-même :", app.jobs.current["label"], flush=True)
        try:
            if json.loads(STATE_FILE.read_text()).get("pid") == os.getpid():
                STATE_FILE.unlink()
        except (OSError, ValueError):
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
