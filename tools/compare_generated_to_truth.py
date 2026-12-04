#!/usr/bin/env python3
"""Écart de forme entre un modèle GÉNÉRÉ (1 ou 2 photos) et la géométrie vraie d'un jeu de synthèse.

    .venv/bin/python -B tools/compare_generated_to_truth.py <dossier généré> --truth <dossier de synthèse>

Un modèle généré n'a ni caméras ni échelle : on le recale sur la forme vraie elle-même (similitude : échelle,
rotation, translation), en partant de 24 orientations autour de la verticale, affinées par ICP avec
correspondances dans les deux sens. Deux recalages : « debout » (rotation autour de la verticale seulement,
l'usage réel d'un modèle posé dans un jeu) et « libre » (rotation quelconque). Tous deux regardent la forme :
l'écart mesuré est un minimum. La photogrammétrie, elle, est recalée par ses caméras sans regarder la forme (tools/compare_to_truth.py).

Mêmes mesures que compare_to_truth.py : précision, complétude, F-score à 1, 2 et 5 % de la plus grande
dimension. Écrit <dossier généré>/truth_report.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_to_truth import GROUND_MARGIN_M, Surface, _sample, _umeyama, evaluate_mesh  # noqa: E402


def _glb_blender_frame(path: Path):
    """Sommets du GLB dans le repère de Blender (Z vers le haut), là où finish_mesh.py l'a posé."""
    mesh = trimesh.load(path, force="mesh", process=False)
    v = np.asarray(mesh.vertices, dtype=np.float64)
    return np.column_stack([v[:, 0], -v[:, 2], v[:, 1]]), np.asarray(mesh.faces)


class _Nearest:
    """Plus proche voisin exact (kd-tree simple de FLANN, algorithme 4)."""

    def __init__(self, points: np.ndarray):
        self.points = np.ascontiguousarray(points, dtype=np.float32)
        self.index = cv2.flann_Index(self.points, {"algorithm": 4})

    def query(self, q: np.ndarray):
        idx, d2 = self.index.knnSearch(np.ascontiguousarray(q, dtype=np.float32), 1, params={"checks": -1})
        return idx[:, 0], np.sqrt(d2[:, 0])


def _yaw(deg: float) -> np.ndarray:
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def _upright_similarity(src: np.ndarray, dst: np.ndarray):
    """Comme _umeyama, mais la rotation est limitée à un tour autour de Z (le modèle reste debout)."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    theta = np.arctan2((xs[:, 0] * xd[:, 1] - xs[:, 1] * xd[:, 0]).sum(), (xs[:, :2] * xd[:, :2]).sum())
    r = _yaw(np.degrees(theta))
    s = float(((r @ xs.T).T * xd).sum() / (xs ** 2).sum())
    return s, r, mu_d - s * r @ mu_s


def align_to_truth(gen: np.ndarray, truth: np.ndarray, *, upright: bool, iterations: int = 40, starts: int = 24):
    """Similitude (s, R, t) qui amène `gen` sur `truth`. Renvoie aussi l'écart quadratique final.
    upright : rotation autour de la verticale seulement ; sinon rotation libre."""
    fit = _upright_similarity if upright else _umeyama
    nt = _Nearest(truth)
    gc, tc = gen.mean(0), truth.mean(0)
    s0 = np.sqrt(((truth - tc) ** 2).sum(1).mean() / ((gen - gc) ** 2).sum(1).mean())
    best = None
    for k in range(starts):
        r = _yaw(360.0 * k / starts)
        s, t = s0, tc - s0 * (r @ gc)
        for _ in range(iterations):
            g = (s * (r @ gen.T)).T + t
            i_gt, d_gt = nt.query(g)                       # modèle → vérité
            i_tg, d_tg = _Nearest(g).query(truth)          # vérité → modèle
            src = np.vstack([gen, gen[i_tg]])
            dst = np.vstack([truth[i_gt], truth])
            s, r, t = fit(src, dst)
        g = (s * (r @ gen.T)).T + t
        err = np.sqrt((np.concatenate([nt.query(g)[1], _Nearest(g).query(truth)[1]]) ** 2).mean())
        if best is None or err < best[3]:
            best = (s, r, t, err, 360.0 * k / starts)
    return best


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("generated", type=Path)
    ap.add_argument("--truth", type=Path, required=True)
    ap.add_argument("--samples", type=int, default=50000)
    ap.add_argument("--align-points", type=int, default=6000)
    a = ap.parse_args()
    gen_dir, truth_dir = a.generated.resolve(), a.truth.resolve()

    parts = [trimesh.load(truth_dir / f"truth_{n}.ply", process=False) for n in ("rock", "block")]
    surfaces = [Surface(np.asarray(m.vertices, float), np.asarray(m.faces)) for m in parts]
    allv = np.vstack([m.vertices for m in parts])
    lo, hi = allv.min(0), allv.max(0)
    size = float((hi - lo).max())
    visible = []
    for i, m in enumerate(parts):
        p = _sample(np.asarray(m.vertices, float), np.asarray(m.faces), a.samples // 2, seed=10 + i)
        other = surfaces[1 - i].signed_distance(p)
        visible.append(p[(other > 0) & (p[:, 2] > GROUND_MARGIN_M)])
    truth_points = np.vstack(visible)

    v, f = _glb_blender_frame(gen_dir / "export" / "model_high.glb")
    gen_pts = _sample(v, f, a.align_points, seed=3)
    rng = np.random.default_rng(4)
    tr_pts = truth_points[rng.choice(len(truth_points), min(a.align_points, len(truth_points)), replace=False)]
    report = {"generated": str(gen_dir), "truth": str(truth_dir), "reference_size_m": round(size, 4),
              "alignments": []}
    for upright, label in ((True, "debout : rotation autour de la verticale, échelle, position (usage réel)"),
                           (False, "libre : rotation quelconque (le plus favorable au modèle)")):
        s, r, t, err, start = align_to_truth(gen_pts, tr_pts, upright=upright)
        tilt = float(np.degrees(np.arccos(np.clip(r[2, 2], -1, 1))))
        to_truth = lambda x, s=s, r=r, t=t: (s * (r @ x.T)).T + t  # noqa: E731
        al = {"method": label, "upright": upright, "scale": round(float(s), 5),
              "residual_rms_m": round(float(err), 4), "residual_rms_pct": round(100 * float(err) / size, 2),
              "vertical_tilt_deg": round(tilt, 2), "best_start_yaw_deg": start, "meshes": []}
        for glb in ("model_high.glb", "model_game.glb"):
            path = gen_dir / "export" / glb
            if path.exists():
                v, f = _glb_blender_frame(path)
                al["meshes"].append(evaluate_mesh(glb, to_truth(v), f, surfaces, truth_points, lo, hi, size,
                                                  a.samples))
        report["alignments"].append(al)
        print(f"recalage {label.split(' :')[0]} : échelle {al['scale']}, écart {al['residual_rms_m'] * 100:.1f} cm "
              f"({al['residual_rms_pct']} %), inclinaison {al['vertical_tilt_deg']}°")
        for m in al["meshes"]:
            if not m["ok"]:
                print("  ", m["name"], ":", m["reason"])
                continue
            acc, th = m["accuracy"], m["thresholds"]
            print(f"   {m['name']} : précision médiane {acc['median_m'] * 100:.1f} cm ({acc['median_pct']} %), "
                  f"90e centile {acc['p90_m'] * 100:.1f} cm | F-score 1 % {th['1%']['f_score']}, "
                  f"2 % {th['2%']['f_score']}, 5 % {th['5%']['f_score']} | complétude à 2 % {th['2%']['recall']}, "
                  f"à 5 % {th['5%']['recall']}")
    (gen_dir / "truth_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
