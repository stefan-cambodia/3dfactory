#!/usr/bin/env python3
"""Télécharge les poids des moteurs génératifs sur le disque de données, à des révisions figées.

    python3 tools/fetch_models.py [triposr] [trellis512] [trellis1024] [--min-battery 20]

- reprise après coupure (curl -C -), par tranches de 10 min : un débit bloqué ne fige pas le téléchargement ;
- empreinte SHA-256 vérifiée à la fin de chaque fichier ; un fichier faux est renommé en .bad, jamais utilisé ;
- en batterie sous --min-battery %, pause jusqu'au retour du secteur (le disque de données est en exFAT,
  sans journal : pas d'écriture longue quand une coupure d'alimentation menace).
Bibliothèque standard seulement, plus curl.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TRIPOSR = "https://huggingface.co/stabilityai/TripoSR/resolve/5b521936b01fbe1890f6f9baed0254ab6351c04a/"
TRELLIS = "https://huggingface.co/ilintar/trellis2-gguf/resolve/a57397bd3d351599d9729fc144b3f87c3f87d65b/q4/"

# (dossier sous models/, nom, url, taille, sha256)
SETS = {
    "triposr": [
        ("triposr", "model.ckpt", TRIPOSR + "model.ckpt", 1677246742,
         "429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee"),
    ],
    # Résolution 512 (« --res 512 ») sans BiRefNet : le détourage est fait avant, par rembg.
    "trellis512": [
        ("trellis2-q4", "dinov3.gguf", TRELLIS + "dinov3.gguf", 172662976,
         "6473cf96fd275bf84f5cc0556975a2abaa10b641e4a07101dcad561df1917ef2"),
        ("trellis2-q4", "ss_dec.gguf", TRELLIS + "ss_dec.gguf", 147379392,
         "2790b5eecb261cc877d9bf175ce2bd6dd48cd65be8c042c5f5bc023dfca01cf7"),
        ("trellis2-q4", "ss_flow.gguf", TRELLIS + "ss_flow.gguf", 730496672,
         "a43c6393ee4a763a03e382de750d4f62752bacf969940442fd856230e62b88c2"),
        ("trellis2-q4", "shape_flow_512.gguf", TRELLIS + "shape_flow_512.gguf", 730520576,
         "de7b87a92280035258c94314258e3b8314de39e5f001eac1ada0b4087785fb63"),
        ("trellis2-q4", "shape_dec.gguf", TRELLIS + "shape_dec.gguf", 845423552,
         "79a52ddfed3454f724683940c11cfbfcf76c427ab3b7fdeb4c3cfc6d26647de4"),
        ("trellis2-q4", "tex_flow_512.gguf", TRELLIS + "tex_flow_512.gguf", 730548224,
         "fff7bca6418ad607b8b9ff24034ff63f591d0a9b72f308960bffd6f5cd17390b"),
        ("trellis2-q4", "tex_dec.gguf", TRELLIS + "tex_dec.gguf", 845414272,
         "20b208e402db907c6800dd4ad486a0d6e927e4511a6ff87fb51049794988927b"),
    ],
    # Cascade 1024 (plus fine, beaucoup plus lente) : en plus du jeu 512.
    "trellis1024": [
        ("trellis2-q4", "shape_flow_1024.gguf", TRELLIS + "shape_flow_1024.gguf", 730520576,
         "54e49e3408b9f77bdc85c3f5a400a58a1d9fc091e111986eda7caeaea621b305"),
        ("trellis2-q4", "tex_flow_1024.gguf", TRELLIS + "tex_flow_1024.gguf", 730548224,
         "028d3be82075f8a4d8b4bd08985e1215ac3783ed332dbf7e8fd6535fcdd3d5a8"),
    ],
}


def data_root() -> Path:
    for line in (ROOT / "config" / "settings.yaml").read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("data_root:"):
            return Path(s.split(":", 1)[1].strip().strip("\"'"))
    raise SystemExit("data_root introuvable dans config/settings.yaml")


def on_battery_below(limit: int) -> int | None:
    ps = Path("/sys/class/power_supply")
    if any((p / "online").exists() and (p / "online").read_text().strip() == "1" for p in ps.iterdir()):
        return None
    for bat in ps.glob("BAT*"):
        level = int((bat / "capacity").read_text())
        if level < limit:
            return level
    return None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(2**22):
            h.update(chunk)
    return h.hexdigest()


def fetch(dest: Path, url: str, size: int, digest: str, min_battery: int) -> bool:
    done = dest.with_suffix(dest.suffix + ".sha256ok")
    if dest.exists() and done.exists() and dest.stat().st_size == size:
        print(f"déjà là et vérifié : {dest.name}")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    t0, start = time.time(), dest.stat().st_size if dest.exists() else 0
    while not dest.exists() or dest.stat().st_size < size:
        level = on_battery_below(min_battery)
        if level is not None:
            print(f"batterie à {level} % sans secteur : pause (nouvel essai dans 5 min)", flush=True)
            time.sleep(300)
            continue
        subprocess.run(["curl", "-sSL", "--fail", "--retry", "5", "--max-time", "600", "-C", "-",
                        "-o", str(dest), url])
        have = dest.stat().st_size if dest.exists() else 0
        rate = (have - start) / max(time.time() - t0, 1) / 1024
        print(f"{dest.name} : {have / 2**20:.0f} / {size / 2**20:.0f} Mio ({rate:.0f} Kio/s en moyenne)", flush=True)
    if dest.stat().st_size != size or sha256(dest) != digest:
        dest.rename(dest.with_suffix(dest.suffix + ".bad"))
        print(f"EMPREINTE FAUSSE : {dest.name} mis de côté en .bad")
        return False
    done.write_text(digest + "\n")
    print(f"vérifié : {dest.name}")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("sets", nargs="*", default=["triposr", "trellis512"], choices=sorted(SETS))
    ap.add_argument("--min-battery", type=int, default=20)
    a = ap.parse_args()
    models = data_root() / "models"
    ok = True
    for name in a.sets:
        for folder, fname, url, size, digest in SETS[name]:
            ok &= fetch(models / folder / fname, url, size, digest, a.min_battery)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
