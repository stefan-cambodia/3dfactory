"""Détourage d'une photo pour les moteurs génératifs : rembg (u2net), objet recentré dans un carré.

Commun à TripoSR (qui veut un fond gris) et à TRELLIS.2 (qui garde la transparence d'une image déjà détourée).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


def new_session(model: str = "u2net"):
    import rembg

    return rembg.new_session(model)


def cut_out(photo: Path, session, *, foreground_ratio: float = 0.85) -> tuple[Image.Image, dict]:
    """RGBA carré : l'objet détouré, centré, occupant `foreground_ratio` du côté.

    Une image dont le fond est déjà transparent (détourage retouché à la main, par exemple pour retirer un
    poteau resté derrière l'objet) n'est pas redétourée ; `session` peut alors être None.
    """
    with Image.open(photo) as im:
        im = ImageOps.exif_transpose(im)
        ready = im.mode in ("RGBA", "LA") and np.asarray(im.getchannel("A")).min() < 128
        rgba = im.convert("RGBA") if ready else None
        im = im.convert("RGB")
    if rgba is None:   # une image qui arrive déjà détourée (fond transparent) est prise telle quelle
        import rembg

        rgba = rembg.remove(im, session=session)
    alpha = np.asarray(rgba)[:, :, 3]
    ys, xs = np.nonzero(alpha > 127)
    if len(xs) == 0:
        raise ValueError(f"aucun objet détouré dans {photo}")
    info = {"source_size": list(im.size), "already_cut_out": bool(ready),
            "foreground_fraction": round(float((alpha > 127).mean()), 4),
            "touches_border": bool(xs.min() == 0 or ys.min() == 0 or xs.max() == im.size[0] - 1
                                   or ys.max() == im.size[1] - 1)}
    crop = rgba.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    side = int(round(max(crop.size) / foreground_ratio))
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(crop, ((side - crop.size[0]) // 2, (side - crop.size[1]) // 2))
    return square, info


def on_grey(rgba: Image.Image, grey: float = 0.5) -> Image.Image:
    a = np.asarray(rgba).astype(np.float32) / 255.0
    rgb = a[:, :, :3] * a[:, :, 3:4] + (1 - a[:, :, 3:4]) * grey
    return Image.fromarray((rgb * 255.0 + 0.5).astype(np.uint8))
