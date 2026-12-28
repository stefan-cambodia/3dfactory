"""Adaptateur 3D Buggy : un modèle fini réécrit en recette de pièces simples, que le jeu construit lui-même.

Voie choisie le 4 décembre 2026 (feuille de route de l'éditeur de circuits, étape 28) : la Factory fait la
forme, et `recipes/from_mesh.py` de l'éditeur de circuits la réécrit en boîtes, cylindres et cônes colorés
(190 pièces au plus), sans rien inventer. Le jeu ne reçoit ni GLB ni texture : la recette est du texte, à coller
dans l'atelier de l'éditeur (« La recette en texte (JSON) », puis « Appliquer ce texte ») et à corriger.

Le script de l'éditeur est appelé là où il est (`godot.targets[3d_buggy].recipe_tool` de config/settings.yaml),
sans copie ni modification : il appartient au dépôt du site. Sa révision est notée dans la fiche.

Sorties, à côté du modèle : export/buggy/recipe.json (`{"kinds": {<sorte>: <recette>}}`), recipe_report.json (la
mesure : score F de surface à 1 % et 3 % de la taille), recipe.png (modèle et recette côte à côte) et
recipe_game_check.json (ce que le code du jeu en construit : pièces gardées, coût, triangles, collisions). Ce
contrôle se fait sur une copie de `main` du jeu, dans le cache du disque de données (game_copy).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

TARGET = "3d_buggy"
OUT_DIR = "buggy"
FILES = {"recipe": "recipe.json", "report": "recipe_report.json", "picture": "recipe.png"}
GAME_CHECK = "recipe_game_check.json"     # ce que le code du jeu construit de la recette (tools/recipe_check.gd)
KIND_RE = re.compile(r"^[a-z0-9_]{1,48}$")
NAME_MAX = 60


def target(cfg: dict) -> dict:
    for t in cfg.get("godot", {}).get("targets", []):
        if t.get("id") == TARGET:
            return t
    raise KeyError(f"cible {TARGET} absente de config/settings.yaml (godot.targets)")


def tool_path(cfg: dict) -> Path:
    raw = target(cfg).get("recipe_tool")
    if not raw:
        raise FileNotFoundError("godot.targets[3d_buggy].recipe_tool n'est pas réglé dans config/settings.yaml")
    path = Path(os.path.expanduser(str(raw)))
    if not path.is_file():
        raise FileNotFoundError(f"script de l'éditeur de circuits introuvable : {path}")
    return path


def tool_revision(tool: Path) -> str | None:
    """Révision git du script de l'éditeur, avec « +modifs » s'il diffère de cette révision."""
    r = subprocess.run(["git", "-C", str(tool.parent), "log", "-1", "--format=%h", "--", tool.name],
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return None
    dirty = subprocess.run(["git", "-C", str(tool.parent), "status", "--porcelain", "--", tool.name],
                           capture_output=True, text=True).stdout.strip()
    return r.stdout.strip() + ("+modifs" if dirty else "")


def kind_id(text: str) -> str:
    """Identifiant de sorte du format des circuits ([a-z0-9_], 48 caractères au plus) tiré d'un nom d'objet."""
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:48].strip("_")
    if not s:
        raise ValueError(f"impossible de tirer un identifiant de sorte de {text!r}")
    return s


def credit(cfg: dict) -> str:
    """Le crédit des modèles de la Factory (config/settings.yaml, `credit`)."""
    return str(cfg.get("credit") or "Chantrea Systems")


def model_folder(cfg: dict, ref: str) -> tuple[Path, Path, dict]:
    """Retrouve un modèle fini à partir d'un identifiant d'objet ou d'un dossier de modèle généré.

    Rend (dossier export/, chemin de sa fiche metadata.json, fiche). Un objet de photogrammétrie a sa fiche dans
    workspace/<id>/export/ ; un modèle généré l'a dans son dossier, au-dessus de export/.
    """
    candidates = []
    if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", ref):
        candidates.append(cfg["paths"]["workspace"] / ref / "export")
    p = Path(os.path.expanduser(ref))
    if not p.is_absolute():
        p = cfg["paths"]["data_root"] / p
    candidates += [p / "export", p] if p.name != "export" else [p]
    for export in candidates:
        if not (export / "model_high.glb").is_file():
            continue
        for meta_path in (export / "metadata.json", export.parent / "metadata.json"):
            if meta_path.is_file():
                return export, meta_path, json.loads(meta_path.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"aucun modèle fini pour {ref!r} : il faut export/model_high.glb et sa fiche "
                            "metadata.json (étape export, ou un modèle généré)")


def scale_args(meta: dict, height: float | None) -> tuple[list[str], str]:
    """Options d'échelle pour from_mesh.py, et d'où vient l'échelle (pour la fiche)."""
    given = bool((meta.get("scale") or {}).get("given"))        # modèle généré mis à la taille qu'on lui a donnée
    known = bool((meta.get("scale") or {}).get("known")) and (meta.get("measured") or meta.get("method") == "importé"
                                                              or given)
    if height is not None:
        if not 0.01 <= height <= 60:
            raise ValueError("hauteur hors des limites du format des circuits (0,01 à 60 m)")
        return ["--height", f"{height:g}"], (f"hauteur donnée : {height:g} m" + (" (remplace l'échelle mesurée)"
                                                                               if known else ""))
    if known:
        return ["--scale", "1"], ("échelle mesurée du modèle (mètres)" if meta.get("measured")
                                  else "taille donnée au modèle (mètres), forme non mesurée" if given
                                  else "échelle du fichier importé (mètres)")
    raise ValueError("ce modèle n'a pas d'échelle réelle (modèle généré, ou photogrammétrie sans dimension) : "
                     "donner sa hauteur en mètres avec --height")


def make_recipe(cfg: dict, ref: str, *, height: float | None = None, name: str | None = None,
                kind: str | None = None, turn: float = 0.0, tries: int | None = None,
                python: str | None = None, game_check: bool = True, refresh_game: bool = False) -> dict:
    """Écrit la recette d'un modèle fini, la fait construire par le code du jeu (`game_check`), et note le tout
    dans la fiche. Rend le bloc ajouté à la fiche."""
    from processing.monitor import PeakMemory

    export, meta_path, meta = model_folder(cfg, ref)
    tool = tool_path(cfg)
    kind = kind or kind_id(meta.get("id") or export.parent.name)
    if not KIND_RE.match(kind):
        raise ValueError(f"identifiant de sorte invalide : {kind!r} ([a-z0-9_], 48 caractères au plus)")
    name = (name or meta.get("name") or meta.get("id") or export.parent.name)[:NAME_MAX]
    scale, scale_basis = scale_args(meta, height)
    out = export / OUT_DIR
    out.mkdir(exist_ok=True)
    for f in list(FILES.values()) + [GAME_CHECK]:     # pas de reste d'une recette précédente si celle-ci échoue
        (out / f).unlink(missing_ok=True)
    argv = [python or sys.executable, "-B", "-I", str(tool), str(export / "model_high.glb"), *scale,
            "--name", name, "--id", kind, "--turn", f"{turn:g}",
            "--out", str(out / FILES["recipe"]), "--report", str(out / FILES["report"]),
            "--picture", str(out / FILES["picture"])]
    if tries is not None:
        argv += ["--tries", str(int(tries))]
    t0 = time.monotonic()
    with PeakMemory() as peak:
        r = subprocess.run(argv, capture_output=True, text=True)
    seconds = round(time.monotonic() - t0, 1)
    report_path = out / FILES["report"]
    if r.returncode not in (0, 1) or not report_path.is_file():
        raise RuntimeError(f"from_mesh.py a échoué (code {r.returncode}) :\n{(r.stderr or r.stdout)[-2000:]}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    recipes = json.loads((out / FILES["recipe"]).read_text(encoding="utf-8"))
    recipe = recipes["kinds"][kind]
    # Auteur de la recette (champ `by` du format, 40 caractères au plus ; le jeu ne le lit pas).
    recipe["by"] = credit(cfg)[:40]
    recipe["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    # Le champ « v » du format des circuits : le fichier est alors un bloc `recipes` que le jeu lit tel quel ;
    # l'atelier de l'éditeur, qui ne prend que `kinds`, l'ignore.
    _write_json(out / FILES["recipe"], {"v": 1, **recipes})
    score = report.get("score") or {}
    block = {
        "kind": kind, "name": name,
        "files": {k: f"{OUT_DIR}/{v}" for k, v in FILES.items()},
        "parts": len(recipe.get("parts", [])), "cost": report.get("cost"), "colours": len(report.get("colours", [])),
        "refused": report.get("refused") or [],
        "size_m": report.get("size_m"), "scale": scale_basis, "turn_deg": turn,
        "f_score": {"1%": (score.get("1%") or {}).get("f"), "3%": (score.get("3%") or {}).get("f")},
        "tool": {"path": "tools/circuit-editor/recipes/from_mesh.py (dépôt du site)", "revision": tool_revision(tool)},
        "seconds": seconds, "peak_memory_gib": peak.gib,
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "use": "atelier de l'éditeur de circuits : « La recette en texte (JSON) », puis « Appliquer ce texte »",
    }
    if block["refused"]:
        block["warning"] = "le format des circuits refuse une partie de la recette : voir recipe_report.json"
    if game_check:
        try:
            block["game"] = check_in_game(cfg, out / FILES["recipe"], kind, len(recipe.get("parts", [])),
                                          refresh=refresh_game)
            block["files"]["game_check"] = f"{OUT_DIR}/{GAME_CHECK}"
        except (FileNotFoundError, RuntimeError) as exc:
            block["game"] = {"ok": None, "error": str(exc)}
    meta.setdefault("adapters", {})[TARGET] = block
    _write_json(meta_path, meta)
    return block


def _write_json(path: Path, data) -> None:
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------- contrôle par le code du jeu
def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} : {r.stderr.strip()}")
    return r.stdout.strip()


def game_copy(cfg: dict, *, refresh: bool = False) -> dict:
    """Copie de `main` du jeu (git archive, puis import de Godot sans interface), dans le cache du disque de
    données. Le dossier de travail du jeu n'est jamais touché : d'autres sessions y travaillent, et Godot y
    écrirait ses caches.

    Refaite seulement quand la révision du jeu a changé et que `refresh` est demandé ; sinon une copie en retard
    sert quand même, et le résultat le dit (`stale`).
    """
    import io
    import shutil
    import tarfile

    game = Path(os.path.expanduser(target(cfg)["path"]))
    head = _git(game, "rev-parse", "--short", "main")
    root = cfg["paths"]["cache"] / "buggy_check"
    copy, stamp = root / "game", root / "revision.txt"
    current = stamp.read_text(encoding="utf-8").strip() if stamp.is_file() else None
    usable = current is not None and (copy / ".godot" / "global_script_class_cache.cfg").is_file()
    if usable and (current == head or not refresh):
        return {"path": copy, "revision": current, "game_main": head, "stale": current != head, "built_s": None}
    t0 = time.monotonic()
    part = root / "game.part"
    if part.exists():
        shutil.rmtree(part)                         # reste d'une copie interrompue, faite par cette fonction
    part.mkdir(parents=True)
    data = subprocess.run(["git", "-C", str(game), "archive", "--format=tar", "main"], capture_output=True,
                          check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(part, filter="data")
    godot = str(Path(os.path.expanduser(cfg["godot"]["executable"])))
    r = subprocess.run([godot, "--headless", "--path", str(part), "--import"], capture_output=True, text=True,
                       timeout=1800)
    (root / "import.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    if r.returncode != 0 or not (part / ".godot" / "global_script_class_cache.cfg").is_file():
        raise RuntimeError(f"l'import de la copie du jeu a échoué (code {r.returncode}) : voir {root / 'import.log'}")
    if copy.exists():
        shutil.rmtree(copy)                         # l'ancienne copie, faite par cette fonction
    os.replace(part, copy)
    stamp.write_text(head + "\n", encoding="utf-8")
    return {"path": copy, "revision": head, "game_main": head, "stale": False,
            "built_s": round(time.monotonic() - t0, 1)}


def check_in_game(cfg: dict, recipe_file: Path, kind: str, parts: int, *, refresh: bool = False) -> dict:
    """Fait construire la recette par le code du jeu (tools/recipe_check.gd de 3D Buggy) et rend ce qu'il en garde.

    ok : la sorte est lue, n'est pas vide, et toutes ses pièces sont gardées.
    """
    copy = game_copy(cfg, refresh=refresh)
    tool = copy["path"] / "tools" / "recipe_check.gd"
    if not tool.is_file():
        raise FileNotFoundError(f"tools/recipe_check.gd absent de la révision {copy['revision']} du jeu")
    answer = recipe_file.with_name(GAME_CHECK)
    answer.unlink(missing_ok=True)
    godot = str(Path(os.path.expanduser(cfg["godot"]["executable"])))
    t0 = time.monotonic()
    r = subprocess.run([godot, "--headless", "--path", str(copy["path"]), "-s", "tools/recipe_check.gd", "--",
                        str(recipe_file), str(answer)], capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not answer.is_file():
        raise RuntimeError(f"recipe_check.gd a échoué (code {r.returncode}) : {(r.stderr or r.stdout)[-1500:]}")
    out = json.loads(answer.read_text(encoding="utf-8"))
    got = (out.get("kinds") or {}).get(kind)
    void = kind in (out.get("void") or [])
    result = {"ok": bool(got) and not void and got.get("parts") == parts,
              "game_revision": copy["revision"], "stale_copy": copy["stale"], "game_main": copy["game_main"],
              "seconds": round(time.monotonic() - t0, 1), "copy_built_s": copy["built_s"], "void": void}
    if got:
        result.update({"parts_kept": got.get("parts"), "parts": parts, "cost": got.get("cost"),
                       "triangles": got.get("tris"), "hit": got.get("hit"), "capsules": len(got.get("caps") or []),
                       "bounds": [got.get("min"), got.get("max")], "lod_at_m": got.get("lod_at"),
                       "far_triangles": (got.get("far") or {}).get("tris")})
    return result


def same_size(a, b, *, tolerance: float = 0.05, floor_m: float = 0.05) -> bool:
    """Deux tailles [x, y, z] égales à 5 % près (et 5 cm) : celle d'une recette et celle du modèle qu'elle décrit."""
    try:
        return len(a) == len(b) == 3 and all(abs(x - y) <= max(tolerance * max(abs(x), abs(y)), floor_m)
                                             for x, y in zip(a, b))
    except TypeError:
        return False


def carry_over(previous: dict | None, export: Path, *, origin: Path | None = None,
               size: list | None = None) -> dict | None:
    """Le bloc 3d_buggy d'une ancienne fiche, s'il vaut encore : sa recette est plus récente que le modèle.

    Sert aux étapes qui réécrivent la fiche (export, finition d'un modèle généré) : une recette faite sur un
    modèle refait depuis ne doit pas suivre, elle serait fausse.

    `origin` et `size` : la finition vient d'être refaite à partir du fichier `origin`, et le modèle mesure `size`
    ([x, y, z] en mètres, Y vers le haut). Si la recette est plus récente que ce fichier et a déjà cette taille,
    c'est le même modèle, seulement remis à l'échelle : la recette, déjà en mètres, vaut encore.
    """
    block = ((previous or {}).get("adapters") or {}).get(TARGET)
    if not block:
        return None
    recipe, model = export / OUT_DIR / FILES["recipe"], export / "model_high.glb"
    if not (recipe.is_file() and model.is_file()):
        return None
    if recipe.stat().st_mtime >= model.stat().st_mtime:
        return block
    if origin is not None and size and Path(origin).is_file() \
            and recipe.stat().st_mtime >= Path(origin).stat().st_mtime and same_size(block.get("size_m"), size):
        return block
    return None
