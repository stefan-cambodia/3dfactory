#!/usr/bin/env python3
"""Galerie des modèles : une page HTML avec la capture de chaque modèle fini, pour l'artefact « Modèles Chantrea ».

    .venv/bin/python tools/build_gallery.py [--out <dossier>]

Lit les fiches (metadata.json) du disque de données : objets de photogrammétrie (workspace/<id>/export/),
modèles générés (workspace/*/<nom>/) et modèles importés ou construits à la main (workspace/importes/<id>/export/).
Écrit <out>/index.html et <out>/img/<id>.png (défaut : previews/galerie/ sur le disque de données, hors du dépôt
git, qui est public).

Écartés : les essais (dossiers qui commencent par « _ »), tout modèle fait à partir de la médiathèque privée
(~/videcode/phlov-footage), qui ne doit jamais être publiée, et tout modèle dont la fiche porte
`"gallery": false` (un essai raté gardé sur le disque, ou une variante qu'on ne veut pas montrer), ainsi qu'une
photogrammétrie dont moins de la moitié des photos se sont alignées (un morceau d'objet).
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from processing import settings  # noqa: E402
from exporters.library import height_above_ground  # noqa: E402

PRIVATE = Path.home() / "videcode" / "phlov-footage"


def _private(meta: dict) -> bool:
    return any(str(p).startswith(str(PRIVATE)) or "geomedia" in str(p) for p in meta.get("source_photos") or [])


def _fragment(meta: dict) -> bool:
    """Photogrammétrie dont moins de la moitié des photos se sont alignées : un morceau d'objet, pas un modèle
    (statue dorée de Kep, 7 photos sur 18 : un seul côté, avec le scooter garé devant)."""
    photos = meta.get("photos") or {}
    return meta.get("method") == "photogrammétrie" and bool(photos.get("used")) \
        and (photos.get("aligned") or 0) / photos["used"] < 0.5


def collect(cfg: dict) -> list[dict]:
    ws, lib = cfg["paths"]["workspace"], cfg["paths"]["library"]
    published = {o["id"]: o for o in (json.loads((lib / "index.json").read_text(encoding="utf-8"))
                                      if (lib / "index.json").is_file() else {"objects": []})["objects"]}
    out = []
    paths = sorted(ws.glob("*/export/metadata.json")) + sorted(p for p in ws.glob("*/*/metadata.json")
                                                                if p.parent.name != "export") \
        + sorted(ws.glob("importes/*/export/metadata.json"))
    for meta_path in paths:
        rel = meta_path.relative_to(ws).parts
        if any(p.startswith("_") for p in rel) or not (meta_path.parent / "export" / "preview.png").is_file() \
                and not (meta_path.parent / "preview.png").is_file():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if _private(meta) or meta.get("gallery") is False or _fragment(meta):
            continue
        preview = meta_path.parent / "preview.png"
        if not preview.is_file():
            preview = meta_path.parent / "export" / "preview.png"
        generated = meta.get("method") == "génératif"
        key = "-".join(rel[:-2] if not generated else rel[:-1])
        buggy = (meta.get("adapters") or {}).get("3d_buggy")
        out.append({
            "id": key, "name": meta.get("name") if meta.get("name") and meta.get("name") != meta.get("id")
            else (buggy or {}).get("name") or _pretty(rel[-3] if not generated else rel[-2]),
            "generated": generated, "imported": meta.get("method") == "importé", "engine": meta.get("engine"),
            "photos": (meta.get("photos") or {}).get("aligned") if not generated else len(meta.get("source_photos") or []),
            "photos_total": (meta.get("photos") or {}).get("imported"),
            "size": meta.get("size") if (meta.get("scale") or {}).get("known") else None,
            "height": height_above_ground(meta),
            "triangles": meta.get("triangles") or {}, "created": (meta.get("created") or "")[:10],
            "published": (meta.get("id") or rel[-2]) in published,
            "recipe_parts": buggy.get("parts") if buggy else None, "preview": preview})
    out.sort(key=lambda m: (m["generated"], m["imported"], m["created"]), reverse=False)
    return out


def _pretty(folder: str) -> str:
    names = {"hippocampe-kampot": "Hippocampe du quai de Kampot", "statue_trellis_1photo": "Statue du parc de Kampot",
             "statue_trellis_2photos": "Statue du parc de Kampot", "statue_triposr": "Statue du parc de Kampot"}
    return names.get(folder, folder.replace("-", " ").replace("_", " ").capitalize())


def _fmt(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace(".", ",")


def card(m: dict) -> str:
    e = html.escape
    facts = []
    if m["generated"]:
        facts.append(f"{e(m['engine'] or 'IA')}, {m['photos']} photo{'s' if m['photos'] > 1 else ''}")
    elif m["imported"]:
        facts.append("formes simples, d'après une photo du lieu")
    else:
        facts.append(f"photogrammétrie, {m['photos']} photos alignées sur {m['photos_total']}")
    if m["size"]:
        s = m["size"]
        facts.append(f"{_fmt(s['x'])} × {_fmt(s['z'])} m au sol, {_fmt(m['height'] or s['y'])} m de haut"
                     + (" (taille donnée, pas mesurée)" if m["generated"] else ""))
    elif not m["generated"] and not m["imported"]:
        facts.append("échelle pas encore fixée")
    t = m["triangles"]
    if t.get("high"):
        n = lambda x: f"{x:,}".replace(",", "\u202f")
        facts.append(f"{n(t['high'])} triangles, {n(t.get('game', 0))} pour le jeu")
    if m["recipe_parts"]:
        facts.append(f"recette 3D Buggy : {m['recipe_parts']} pièces")
    tag = ('<span class="tag gen">généré par IA, non mesuré</span>' if m["generated"]
           else '<span class="tag gen">construit à la main, non mesuré</span>' if m["imported"]
           else '<span class="tag mes">mesuré</span>')
    if m["published"]:
        tag += '<span class="tag pub">dans la bibliothèque</span>'
    return (f'<figure class="card"><div class="plate"><img src="img/{e(m["id"])}.png" alt="{e(m["name"])}" '
            f'loading="lazy"></div><figcaption><h3>{e(m["name"])}</h3><div class="tags">{tag}</div>'
            f'<ul>{"".join(f"<li>{e(x)}</li>" for x in facts)}</ul><time>{e(m["created"])}</time></figcaption></figure>')


PAGE = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Modèles Chantrea</title>
<meta name="claude:search" content="Galerie des modèles 3D faits par Chantrea 3D Factory : une capture par modèle, sur une planche de studio. Trois familles : mesurés par photogrammétrie, générés par IA à partir d'une ou deux photos, construits à la main. Chaque carte donne la taille, le nombre de triangles et la recette pour le jeu.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Kantumruy+Pro:wght@500;600&family=Inter:wght@400;500&display=swap" rel="stylesheet">
<style>
/* VOICE  calme, un catalogue d'atelier : les objets d'abord, peu de mots.
   IDEA   la planche de studio : chaque modèle posé sur son disque éclairé, comme une prise de vue produit.
   PICTURE les captures elles-mêmes, grandes, sur un halo.
   COLOUR nuit bleu-gris, halo clair, latérite (le socle rouge, la pierre d'Angkor) en accent ; le jour, gris pierre.
   TYPE   Kantumruy Pro pour les titres, Inter pour le texte. LAYOUT grille de planches, deux familles. */
:root{color-scheme:light dark;--bg:light-dark(#e4e2dd,#11161c);--ink:light-dark(#1b1f24,#e9ecef);--muted:light-dark(#555b62,#9aa4ae);
--plate:light-dark(#f7f6f3,#1c242d);--halo:light-dark(#ffffff,#3a4654);--acc:#c4553b;--gen:light-dark(#6b4fa0,#b59be6);--line:light-dark(#cfccc5,#2a333d)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;overflow-x:clip}
header,section{padding:clamp(24px,4vw,56px) max(5vw,16px);max-width:1340px;margin:0 auto}
header{padding-bottom:8px}
h1{font:600 clamp(32px,5vw,48px)/1.05 "Kantumruy Pro",sans-serif;margin:0 0 10px;text-wrap:balance}
h2{font:600 22px/1.2 "Kantumruy Pro",sans-serif;margin:0 0 4px}
.lead{color:var(--muted);max-width:62ch;margin:0}
.sub{color:var(--muted);margin:0 0 22px;font-size:15px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:22px}
.card{margin:0;background:var(--plate);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.plate{aspect-ratio:1;background:radial-gradient(circle at 50% 58%,var(--halo) 0,transparent 62%);display:grid;place-items:center}
.plate img{width:100%;height:100%;object-fit:contain;filter:drop-shadow(0 14px 18px rgb(0 0 0/.28))}
figcaption{padding:14px 16px 16px;border-top:1px solid var(--line);display:flex;flex-direction:column;gap:6px;flex:1}
h3{font:600 18px/1.25 "Kantumruy Pro",sans-serif;margin:0}
.tags{display:flex;flex-wrap:wrap;gap:6px}
.tag{font-size:13px;padding:2px 9px;border-radius:99px;border:1px solid currentColor}
.tag.mes{color:var(--acc)}.tag.gen{color:var(--gen)}.tag.pub{color:var(--muted)}
ul{margin:4px 0 0;padding:0;list-style:none;font-size:14px;color:var(--muted)}
li{padding:2px 0}
time{margin-top:auto;font-size:13px;color:var(--muted)}
footer{max-width:1340px;margin:0 auto;padding:8px max(5vw,16px) 40px;color:var(--muted);font-size:13px}
</style></head><body>
<header><h1>Modèles Chantrea</h1>
<p class="lead">Les objets modélisés par Chantrea 3D Factory, chacun montré par sa capture. __COUNT__</p></header>
<section><h2>Mesurés, à partir d'un tour de photos</h2><p class="sub">Photogrammétrie : la forme vient des photos, à l'échelle réelle quand une dimension est connue.</p>
<div class="grid">__MEASURED__</div></section>
<section><h2>Générés par IA, à partir d'une ou deux photos</h2><p class="sub">La face cachée est inventée par le modèle : forme plausible, pas mesurée. Une taille, quand elle est dite, a été donnée et non mesurée.</p>
<div class="grid">__GENERATED__</div></section>
__IMPORTED__<footer>Mis à jour le __DATE__.</footer>
</body></html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    cfg = settings.load()
    out = a.out or cfg["paths"]["previews"] / "galerie"
    (out / "img").mkdir(parents=True, exist_ok=True)
    models = collect(cfg)
    for m in models:
        shutil.copyfile(m["preview"], out / "img" / f"{m['id']}.png")
    measured = [m for m in models if not m["generated"] and not m["imported"]]
    generated = [m for m in models if m["generated"]]
    imported = [m for m in models if m["imported"]]
    import time
    built = ("" if not imported else
             '<section><h2>Construits à la main</h2><p class="sub">Quand ni le tour de photos ni l\'IA ne donnent '
             'une forme juste : des formes simples assemblées d\'après une photo, à la taille estimée.</p>'
             f'<div class="grid">{"".join(map(card, imported))}</div></section>\n')
    page = (PAGE.replace("__MEASURED__", "".join(map(card, measured)))
            .replace("__GENERATED__", "".join(map(card, generated)))
            .replace("__IMPORTED__", built)
            .replace("__COUNT__", f"{len(measured)} mesuré{'s' if len(measured) > 1 else ''}, "
                                  f"{len(generated)} généré{'s' if len(generated) > 1 else ''}"
                                  + (f", {len(imported)} construit{'s' if len(imported) > 1 else ''} à la main"
                                     if imported else "") + ".")
            .replace("__DATE__", time.strftime("%d/%m/%Y à %H h %M")))
    (out / "index.html").write_text(page, encoding="utf-8")
    print(f"{len(models)} modèles -> {out / 'index.html'}")
    for m in models:
        print(" ", m["id"], "|", m["name"], "|", "généré" if m["generated"] else "construit" if m["imported"] else "mesuré")
    return 0


if __name__ == "__main__":
    sys.exit(main())
