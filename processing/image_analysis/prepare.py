"""Préparation des photos pour la reconstruction : JPEG droit, en sRGB, réduit sans déformation.

Les originaux ne sont pas touchés : on écrit des copies de travail dans <workspace>/<id>/images/.
- l'orientation EXIF est appliquée aux pixels (les outils de reconstruction ne la lisent pas tous) ;
- HEIC, PNG, TIFF et WebP deviennent des JPEG ; un profil de couleur est converti en sRGB ;
- une photo dont le grand côté dépasse `max_side` est réduite, proportions gardées ;
- l'EXIF réécrit ne garde que la marque, le modèle et les focales (départ du calcul de la focale par COLMAP) :
  ni position GPS, ni date, ni vignette.
Reprise : une copie déjà faite avec la même source et les mêmes réglages n'est pas refaite.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

REPORT = "prepare.json"
EXIF_IFD = 0x8769
TAG_MAKE, TAG_MODEL, TAG_ORIENTATION = 0x010F, 0x0110, 0x0112
TAG_FOCAL, TAG_FOCAL_35 = 0x920A, 0xA405


def open_image(path: Path):
    """Ouvre une image, HEIC compris. Renvoie l'objet Pillow (à fermer par l'appelant)."""
    from PIL import Image

    if Path(path).suffix.lower() in (".heic", ".heif"):
        import pillow_heif

        pillow_heif.register_heif_opener()
    return Image.open(path)


def to_srgb_rgb(im):
    """Image RGB 8 bits en sRGB. Renvoie (image, True si un profil de couleur a été converti)."""
    from PIL import Image, ImageCms

    icc = im.info.get("icc_profile")
    if im.mode in ("I;16", "I;16L", "I;16B", "I"):
        im = im.point(lambda v: v / 256).convert("L")
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
    if im.mode == "RGBA":
        flat = Image.new("RGB", im.size, (255, 255, 255))
        flat.paste(im, mask=im.getchannel("A"))
        im = flat
    converted = False
    if icc:
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            name = (ImageCms.getProfileDescription(source) or "").strip().lower()
            if "srgb" not in name:
                im = ImageCms.profileToProfile(im.convert("RGB"), source, ImageCms.createProfile("sRGB"),
                                               outputMode="RGB")
                converted = True
        except Exception:  # profil illisible : on garde les valeurs telles quelles
            converted = False
    return im.convert("RGB"), converted


def _focal_exif(exif) -> "tuple[bytes, dict]":
    """EXIF minimal pour la copie de travail : marque, modèle, focales."""
    from PIL import Image

    out = Image.Exif()
    kept = {}
    for tag, key in ((TAG_MAKE, "make"), (TAG_MODEL, "model")):
        value = exif.get(tag)
        if isinstance(value, str) and value.strip("\x00 "):
            out[tag] = value.strip("\x00 ")
            kept[key] = out[tag]
    sub = exif.get_ifd(EXIF_IFD)
    sub_out = out.get_ifd(EXIF_IFD)
    for tag, key in ((TAG_FOCAL, "focal_mm"), (TAG_FOCAL_35, "focal_35mm")):
        value = sub.get(tag)
        try:
            if value is not None and float(value) > 0:
                sub_out[tag] = value
                kept[key] = round(float(value), 2)
        except (TypeError, ValueError, ZeroDivisionError):
            pass
    return (out.tobytes() if kept else b""), kept


def settings_key(max_side: int, quality: int) -> str:
    return f"jpeg q{quality} 4:4:4, grand côté ≤ {max_side}"


def fingerprint(entries: list[dict]) -> str:
    """Empreinte du lot préparé : change dès qu'une photo ou un réglage change."""
    text = "\n".join(f"{e['output']}|{e['sha256']}|{e['settings']}" for e in sorted(entries, key=lambda e: e["output"]))
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def output_names(photos: list[dict]) -> list[tuple[dict, str]]:
    """Nom de la copie de travail de chaque photo, unique même sans tenir compte de la casse."""
    used: set[str] = set()
    out = []
    for photo in sorted(photos, key=lambda p: p["name"].lower()):
        stem, n = Path(photo["name"]).stem, 1
        output = f"{stem}.jpg"
        while output.lower() in used:  # IMG_1.HEIC et IMG_1.JPG : deux copies distinctes
            n += 1
            output = f"{stem}_{n}.jpg"
        used.add(output.lower())
        out.append((photo, output))
    return out


def planned_fingerprint(photos: list[dict], *, max_side: int = 3200, quality: int = 95) -> str:
    """Empreinte qu'aurait le lot une fois préparé, sans rien écrire."""
    key = settings_key(max_side, quality)
    return fingerprint([{"output": output, "sha256": photo["sha256"], "settings": key}
                        for photo, output in output_names(photos)])


def prepare(photos: list[dict], original_dir: Path, work_dir: Path, *, max_side: int = 3200, quality: int = 95,
            log=print) -> dict:
    """Écrit les copies de travail des `photos` (entrées du manifeste d'import : name, sha256) dans work_dir/images/.

    Renvoie le rapport, aussi écrit dans work_dir/prepare.json. Les copies d'un lot précédent qui ne font plus
    partie des photos demandées sont retirées (elles fausseraient l'alignement) ; seuls les fichiers que ce
    rapport avait lui-même créés sont concernés.
    """
    from PIL import Image, ImageOps

    work_dir, original_dir = Path(work_dir), Path(original_dir)
    images = work_dir / "images"
    images.mkdir(parents=True, exist_ok=True)
    report_path = work_dir / REPORT
    previous = {}
    if report_path.is_file():
        previous = {e["name"]: e for e in json.loads(report_path.read_text(encoding="utf-8")).get("photos", [])}
    key = settings_key(max_side, quality)
    entries, used_outputs = [], set()
    made = skipped = 0
    for photo, output in output_names(photos):
        used_outputs.add(output.lower())
        old = previous.get(photo["name"])
        if (old and old.get("sha256") == photo["sha256"] and old.get("settings") == key
                and old.get("output") == output and (images / output).is_file()):
            entries.append(old)
            skipped += 1
            continue
        with open_image(original_dir / photo["name"]) as im:
            source_size = list(im.size)
            source_format = im.format
            exif_bytes, kept = _focal_exif(im.getexif())
            orientation = im.getexif().get(TAG_ORIENTATION, 1)
            im = ImageOps.exif_transpose(im)
            rgb, converted = to_srgb_rgb(im)
        if max(rgb.size) > max_side:
            factor = max_side / max(rgb.size)
            rgb = rgb.resize((max(1, round(rgb.size[0] * factor)), max(1, round(rgb.size[1] * factor))),
                             Image.Resampling.LANCZOS)
        rgb.info.clear()   # ni commentaire, ni profil, ni autre champ hérité de l'original
        rgb.save(images / output, "JPEG", quality=quality, subsampling=0, **({"exif": exif_bytes} if exif_bytes else {}))
        entries.append({"name": photo["name"], "sha256": photo["sha256"], "output": output, "settings": key,
                        "source_format": source_format, "source_size": source_size, "size": list(rgb.size),
                        "resized": list(rgb.size) != (source_size if orientation not in (5, 6, 7, 8)
                                                      else source_size[::-1]),
                        "rotated": orientation not in (1, None), "colour_converted": converted, "exif_kept": kept})
        made += 1
        log(f"préparée : {output} {rgb.size[0]}×{rgb.size[1]}")
    stale = [e["output"] for e in previous.values() if e["output"].lower() not in used_outputs]
    for name in stale:
        (images / name).unlink(missing_ok=True)
    report = {"settings": key, "max_side": max_side, "count": len(entries), "made": made, "reused": skipped,
              "removed_stale": stale, "fingerprint": fingerprint(entries),
              "sizes": sorted({tuple(e["size"]) for e in entries}), "photos": entries}
    report_path.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return report
