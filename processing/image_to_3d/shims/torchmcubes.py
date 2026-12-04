"""Remplaçant de `torchmcubes` (à compiler, non installé) pour TripoSR, fondé sur scikit-image.

Même contrat que torchmcubes.marching_cubes(volume, seuil) : sommets en coordonnées de grille,
dans l'ordre (axe 2, axe 1, axe 0), et faces orientées vers l'extérieur une fois que TripoSR a
remis les axes dans l'ordre (vérifié par tests/test_image_to_3d.py). Calcul sur CPU.
"""
import numpy as np
import torch
from skimage.measure import marching_cubes as _sk_marching_cubes


def marching_cubes(volume: torch.Tensor, threshold: float):
    vol = volume.detach().float().cpu().numpy()
    if not (vol.min() < threshold < vol.max()):
        return torch.zeros((0, 3), dtype=torch.float32), torch.zeros((0, 3), dtype=torch.int64)
    verts, faces, _normals, _values = _sk_marching_cubes(vol, level=threshold)
    verts = np.ascontiguousarray(verts[:, ::-1])          # (i, j, k) -> (k, j, i), comme torchmcubes
    faces = np.ascontiguousarray(faces[:, ::-1])          # l'inversion des axes inverse l'orientation
    return torch.from_numpy(verts.astype(np.float32)), torch.from_numpy(faces.astype(np.int64))
