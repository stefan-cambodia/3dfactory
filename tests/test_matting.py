"""Détourage pour les moteurs génératifs : une image déjà détourée est prise telle quelle, recentrée dans un carré."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from processing.image_to_3d import matting  # noqa: E402


def test_ready_cutout_is_kept_and_centred(tmp_path):
    rgba = np.zeros((300, 400, 4), np.uint8)
    rgba[100:250, 50:150] = (200, 120, 80, 255)                 # objet de 100 × 150, décentré
    path = tmp_path / "objet.png"
    Image.fromarray(rgba).save(path)

    square, info = matting.cut_out(path, session=None)          # aucun détoureur n'est appelé
    assert info["already_cut_out"] and not info["touches_border"]
    assert square.size[0] == square.size[1] == round(150 / 0.85)
    alpha = np.asarray(square)[:, :, 3]
    ys, xs = np.nonzero(alpha)
    assert (xs.max() - xs.min() + 1, ys.max() - ys.min() + 1) == (100, 150)
    side = square.size[0]
    assert abs((xs.min() + xs.max() + 1) / 2 - side / 2) <= 1 and abs((ys.min() + ys.max() + 1) / 2 - side / 2) <= 1
    assert tuple(np.asarray(square)[ys[0], xs[0], :3]) == (200, 120, 80)

    grey = matting.on_grey(square)                               # fond gris pour TripoSR
    assert grey.mode == "RGB" and tuple(np.asarray(grey)[0, 0]) == (128, 128, 128)


def test_object_touching_the_border_is_reported(tmp_path):
    rgba = np.zeros((200, 200, 4), np.uint8)
    rgba[0:120, 60:140] = (90, 90, 90, 255)                     # coupé par le haut de l'image
    path = tmp_path / "coupe.png"
    Image.fromarray(rgba).save(path)
    _, info = matting.cut_out(path, session=None)
    assert info["touches_border"]
