#!/usr/bin/env python3
"""Copie locale de three.js, pour que la vue 3D de l'interface ne dépende pas du réseau.

    python3 tools/fetch_three.py

L'interface charge three.js depuis un CDN ; quand celui-ci ne répond pas, la vue 3D retombe sur l'aperçu fixe.
Ce script récupère la version figée ci-dessous dans l'archive publiée sur le registre npm, vérifie son empreinte
SHA-512 (celle que le registre annonce pour cette version, recopiée ici), et n'en garde que les fichiers dont la
page a besoin : les trois modules qu'elle importe, ceux qu'ils importent à leur tour, et la licence.

Les fichiers vont dans third_party/three/ (non versionné, comme le reste de third_party/). Le serveur de
l'interface s'en sert dès qu'ils sont là, et seulement si la version est celle que la page attend ; sinon il
laisse le CDN. Bibliothèque standard seulement ; une seule requête, sans rien qui identifie la machine.
"""
from __future__ import annotations

import base64
import hashlib
import io
import posixpath
import re
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "third_party" / "three"

VERSION = "0.170.0"                       # la version nommée dans la carte d'import de gui/index.html
URL = f"https://registry.npmjs.org/three/-/three-{VERSION}.tgz"
SHA512 = "FQK+LEpYc0fBD+J8g6oSEyyNzjp+Q7Ks1C568WWaoMRLW+TkNNWmenWeGgJjV105Gd+p/2ql1ZcjYvNiPZBhuQ=="
ENTRIES = ["build/three.module.js", "examples/jsm/loaders/GLTFLoader.js", "examples/jsm/controls/OrbitControls.js"]
IMPORT = re.compile(r"""(?:from|import)\s*['"](\.{1,2}/[^'"]+)['"]""")


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "fetch-three/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def needed(archive: tarfile.TarFile, entries: list[str]) -> dict[str, bytes]:
    """Les fichiers demandés et tous ceux qu'ils importent par un chemin relatif, lus dans l'archive."""
    members = {m.name: m for m in archive.getmembers() if m.isfile()}
    found: dict[str, bytes] = {}
    todo = list(entries)
    while todo:
        rel = todo.pop()
        if rel in found:
            continue
        member = members.get(f"package/{rel}")
        if member is None:
            raise FileNotFoundError(f"absent de l'archive : {rel}")
        found[rel] = archive.extractfile(member).read()
        for target in IMPORT.findall(found[rel].decode("utf-8", "replace")):
            other = posixpath.normpath(posixpath.join(posixpath.dirname(rel), target))
            if other.startswith(".."):
                raise ValueError(f"{rel} importe hors de l'archive : {target}")
            todo.append(other)
    return found


def install(data: bytes, dest: Path = DEST, *, sha512: str = SHA512, version: str = VERSION) -> dict[str, str]:
    """Vérifie l'archive, puis écrit les fichiers utiles dans `dest`. Rend l'empreinte SHA-256 de chacun."""
    got = base64.b64encode(hashlib.sha512(data).digest()).decode()
    if got != sha512:
        raise ValueError(f"empreinte SHA-512 inattendue : {got}\nattendue : {sha512}\nrien n'est écrit")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        files = needed(archive, ENTRIES)
        licence = archive.extractfile("package/LICENSE").read()
    sums = {}
    for rel, content in sorted(files.items()):
        out = dest / rel                              # chemins choisis ici, jamais ceux de l'archive
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(content)
        sums[rel] = hashlib.sha256(content).hexdigest()
    (dest / "LICENSE").write_bytes(licence)
    (dest / "VERSION").write_text(f"{version}\nnpm three, sha512-{sha512}\n", encoding="utf-8")
    return sums


def main() -> int:
    print(f"three.js {VERSION} : {URL}")
    try:
        data = download(URL)
        sums = install(data)
    except (OSError, ValueError, KeyError) as exc:
        print("échec :", exc)
        return 1
    total = sum((DEST / rel).stat().st_size for rel in sums)
    print(f"archive de {len(data) / 2**20:.1f} Mio vérifiée (SHA-512) ; {len(sums)} fichiers gardés, {total / 2**20:.2f} Mio, dans {DEST}")
    for rel, digest in sums.items():
        print(f"  {digest}  {rel}")
    print("le serveur de l'interface s'en sert à son prochain démarrage de page (rien d'autre à régler)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
