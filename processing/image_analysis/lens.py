"""Redresser les images d'une GoPro : son objectif « Wide » courbe fortement les lignes droites.

La GoPro écrit dans chaque vidéo (métadonnées GoPro, lues par exiftool) le polynôme de son objectif :
`PolynomialCoefficients` r0…r10, avec `LensProjection` = GPRO. Il donne l'angle d'un rayon, en radians, à partir de
la distance au centre de l'image, normalisée par la demi-diagonale : θ = Σ cᵢ rⁱ, r = 1 dans les coins. Sur la
LIT HERO (vidéo de Kampot du 29/11/2026), θ(1) = 80° : 160° de diagonale.

Vérifié à l'œil sur une image de cette vidéo : avec la demi-diagonale, la route, le trottoir et la façade d'un
bâtiment redeviennent droits ; avec la demi-largeur, le polynôme serait évalué au-delà de 1 dans les coins, hors de
son domaine.

L'image redressée est une vue « sténopé » de même taille. Sa focale garde l'échelle du centre (f = demi-diagonale /
c₁) : le centre n'est ni agrandi ni réduit. Les bords, très étirés par le redressement, sont rognés par le cadre,
soit environ 98° de champ horizontal sur une image 4:3 au lieu de 140° ou plus.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def gopro_lens(video: Path) -> dict | None:
    """Polynôme d'objectif d'une vidéo GoPro, ou None (autre caméra, ou métadonnées absentes)."""
    exiftool = shutil.which("exiftool")
    if not exiftool:
        return None
    out = subprocess.run([exiftool, "-j", "-n", "-Model", "-LensProjection", "-PolynomialPower",
                          "-PolynomialCoefficients", "-FieldOfView", "-ImageWidth", "-ImageHeight", str(video)],
                         capture_output=True, text=True, timeout=120)
    try:
        tags = json.loads(out.stdout)[0]
    except (ValueError, IndexError):
        return None
    coeffs = tags.get("PolynomialCoefficients")
    if tags.get("LensProjection") != "GPRO" or not coeffs:
        return None
    if isinstance(coeffs, str):
        coeffs = [float(c) for c in coeffs.split()]
    power = tags.get("PolynomialPower") or []
    if isinstance(power, str):
        power = [x.strip() for x in power.split(",")]
    if power and list(power) != [f"r{i}" for i in range(len(coeffs))]:
        return None   # forme inattendue : ne pas deviner
    if len(coeffs) < 2 or coeffs[1] <= 0:
        return None
    return {"camera": tags.get("Model"), "field_of_view": tags.get("FieldOfView"), "coefficients": coeffs,
            "normalisation": "demi-diagonale de l'image", "source": "métadonnées GoPro (PolynomialCoefficients)"}


class Undistorter:
    """Redresse des images de taille (width, height) d'après le polynôme ; les cartes sont calculées une fois."""

    def __init__(self, lens: dict, width: int, height: int):
        import cv2
        import numpy as np

        coeffs = lens["coefficients"]
        norm = ((width ** 2 + height ** 2) ** 0.5) / 2
        self.focal = norm / coeffs[1]
        self.size = (width, height)
        rs = np.linspace(0.0, 1.05, 6000)
        theta = np.polyval(coeffs[::-1], rs)
        rising = np.diff(theta) > 0                    # la table n'est inversée que là où θ croît avec r
        last = int(np.argmin(rising)) if not rising.all() else len(rising)
        rs, theta = rs[:last + 1], theta[:last + 1]
        u, v = np.meshgrid(np.arange(width, dtype=np.float64) - width / 2 + 0.5,
                           np.arange(height, dtype=np.float64) - height / 2 + 0.5)
        rho = np.hypot(u, v)
        ang = np.arctan(rho / self.focal)
        r = np.interp(ang, theta, rs, right=np.nan)
        scale = np.where(rho > 0, r * norm / np.maximum(rho, 1e-9), 0.0)
        self.map_x = (u * scale + width / 2 - 0.5).astype(np.float32)
        self.map_y = (v * scale + height / 2 - 0.5).astype(np.float32)
        self.hfov_deg = float(np.degrees(2 * np.arctan(width / 2 / self.focal)))
        self._cv2 = cv2

    def __call__(self, rgb):
        """Image redressée (tableau numpy H×W×3), même taille ; ce qui sort du champ de l'objectif est noir."""
        cv2 = self._cv2
        return cv2.remap(rgb, self.map_x, self.map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                         borderValue=(0, 0, 0))

    def describe(self) -> dict:
        return {"focal_px": round(self.focal, 1), "horizontal_fov_deg": round(self.hfov_deg, 1),
                "size": list(self.size)}
