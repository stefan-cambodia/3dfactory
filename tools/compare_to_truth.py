#!/usr/bin/env python3
"""Écart de forme entre une reconstruction et la géométrie vraie d'un jeu de synthèse.

    .venv/bin/python -B tools/compare_to_truth.py <dossier de l'essai> [--samples 50000]

Le dossier doit contenir ground_truth.json, truth_rock.ply et truth_block.ply
(tools/make_synthetic_views.py), sfm/ et, si possible, export/ (tools/smoke_test_chain.py).

Recalage : similitude (échelle, rotation, translation) calculée sur les centres des caméras,
dont la position vraie est connue. La forme elle-même n'est pas ajustée : l'écart mesuré
comprend donc l'erreur d'alignement, comme pour un vrai objet mis à l'échelle par ses caméras.

Mesures (distances en mètres dans le repère de la scène, puis en % de la plus grande dimension) :
- précision : distance des points du modèle à la surface vraie ;
- complétude : part de la surface vraie visible retrouvée à moins d'un seuil ;
- F-score aux seuils de 1, 2 et 5 % ;
- angle entre la verticale estimée et la vraie.

Distances exactes point–triangle, triangles candidats trouvés par l'arbre FLANN d'OpenCV.
Écrit <dossier>/truth_report.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

GROUND_MARGIN_M = 0.05     # en dessous, la surface touche le sol ou y entre : invisible, ignorée
CROP_MARGIN_M = 0.25       # marge horizontale autour de l'objet vrai pour isoler le modèle du sol
THRESHOLDS_PCT = (1.0, 2.0, 5.0)


# --- Géométrie -------------------------------------------------------------------------------

def _closest_on_triangles(p, a, b, c):
    """Point le plus proche de p sur les triangles (a, b, c), par régions de Voronoï (Ericson)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = p - b
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = p - c
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = va + vb + vc
        res = a + ab * (vb / denom)[..., None] + ac * (vc / denom)[..., None]           # intérieur
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        res = np.where(((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0))[..., None], b + (c - b) * w[..., None], res)
        w = d2 / (d2 - d6)
        res = np.where(((vb <= 0) & (d2 >= 0) & (d6 <= 0))[..., None], a + ac * w[..., None], res)
        res = np.where(((d6 >= 0) & (d5 <= d6))[..., None], c, res)
        v = d1 / (d1 - d3)
        res = np.where(((vc <= 0) & (d1 >= 0) & (d3 <= 0))[..., None], a + ab * v[..., None], res)
        res = np.where(((d3 >= 0) & (d4 <= d3))[..., None], b, res)
        res = np.where(((d1 <= 0) & (d2 <= 0))[..., None], a, res)
    return res


class Surface:
    """Distance signée exacte d'un nuage de points à un maillage (signe : normale du triangle le plus proche).

    Les triangles sont rangés par taille (rayon centre–sommet), en tranches qui doublent. Chaque tranche
    a son arbre FLANN à arbre unique (recherche exacte) et son rayon maximal r. Garantie, tranche par
    tranche : le plus proche de ses triangles a son centre à moins de d + r du point (d : meilleure
    distance déjà trouvée). Si le k-ième centre renvoyé est plus loin, la tranche est réglée ; sinon on
    élargit (k = 24, 128, 1024), puis on calcule sur tous les triangles assez proches de la tranche.
    """

    SMALL = 64                 # tranche plus petite : tous ses triangles sont candidats
    STEPS = (24, 128, 1024)

    def __init__(self, vertices: np.ndarray, faces: np.ndarray):
        self.tri = vertices[faces].astype(np.float64)
        n = np.cross(self.tri[:, 1] - self.tri[:, 0], self.tri[:, 2] - self.tri[:, 0])
        self.normals = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
        self.centres = self.tri.mean(axis=1)
        radii = np.linalg.norm(self.tri - self.centres[:, None, :], axis=-1).max(axis=1)
        base = max(float(np.median(radii)) * 2, 1e-12)
        level = np.maximum(0, np.ceil(np.log2(np.maximum(radii, 1e-300) / base))).astype(int)
        self.buckets = []
        for lv in np.unique(level):
            ids = np.nonzero(level == lv)[0]
            tree = None
            if len(ids) > self.SMALL:
                # Arbre unique (FLANN_INDEX_KDTREE_SINGLE) : recherche exacte. L'arbre aléatoire (algorithm 1)
                # renvoie de faux plus proches voisins même avec checks illimité (vérifié le 2026-12-04).
                tree = cv2.flann_Index(self.centres[ids].astype(np.float32), {"algorithm": 4, "leaf_max_size": 10})
            self.buckets.append((ids, float(radii[ids].max()), tree))
        self.fallbacks = 0

    def _eval(self, p, idx):
        """Distance signée de chaque point de p au meilleur de ses triangles candidats idx (n, k)."""
        out = np.empty(len(p))
        step = max(1, 2_000_000 // max(1, idx.shape[1]))          # borne la mémoire des calculs
        for s in range(0, len(p), step):
            pp, ii = p[s:s + step], idx[s:s + step]
            t = self.tri[ii]
            q = np.repeat(pp[:, None, :], ii.shape[1], axis=1)
            closest = _closest_on_triangles(q, t[:, :, 0], t[:, :, 1], t[:, :, 2])
            d = np.linalg.norm(q - closest, axis=-1)
            best = d.argmin(axis=1)
            rows = np.arange(len(pp))
            sign = np.sign(((pp - closest[rows, best]) * self.normals[ii[rows, best]]).sum(-1))
            out[s:s + step] = d[rows, best] * np.where(sign == 0, 1.0, sign)
        return out

    def _best(self, p, idx):
        return self._eval(p, idx)

    def signed_distance(self, points: np.ndarray, chunk: int = 20000) -> np.ndarray:
        points = np.asarray(points, dtype=np.float64)
        out = np.empty(len(points))
        for s in range(0, len(points), chunk):
            p = points[s:s + chunk]
            res = np.full(len(p), np.inf)

            def keep(rows, r):
                better = np.abs(r) < np.abs(res[rows])
                res[rows[better]] = r[better]

            for ids, rmax, tree in self.buckets:
                if tree is None:
                    keep(np.arange(len(p)), self._eval(p, np.broadcast_to(ids, (len(p), len(ids)))))
                    continue
                pending = np.arange(len(p))
                for k in self.STEPS:
                    k = min(k, len(ids))
                    q = p[pending]
                    idx, d2 = tree.knnSearch(q.astype(np.float32), k, params={"checks": -1})
                    keep(pending, self._eval(q, ids[idx.astype(np.int64)]))
                    if k == len(ids):
                        pending = pending[:0]
                        break
                    kth = np.sqrt(np.maximum(d2[:, -1].astype(np.float64), 0)) * (1 - 1e-6) - 1e-5  # marge float32
                    pending = pending[kth < np.abs(res[pending]) + rmax]              # garantie non acquise
                    if len(pending) == 0:
                        break
                for i in pending:                                                     # dernier recours
                    near = ids[np.linalg.norm(self.centres[ids] - p[i], axis=1) <= abs(res[i]) + rmax]
                    if len(near):
                        keep(np.array([i]), self._eval(p[i:i + 1], near[None, :]))
                    self.fallbacks += 1
            out[s:s + chunk] = res
        return out


def _umeyama(src: np.ndarray, dst: np.ndarray):
    """Similitude dst ≈ s·R·src + t (moindres carrés)."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    u, sig, vt = np.linalg.svd(xd.T @ xs / len(src))
    d = np.ones(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        d[-1] = -1
    r = u @ np.diag(d) @ vt
    s = (sig * d).sum() / xs.var(0).sum()
    return s, r, mu_d - s * r @ mu_s


def _sample(vertices, faces, count, seed=0):
    mesh = trimesh.Trimesh(vertices, faces, process=False)
    pts, _ = trimesh.sample.sample_surface(mesh, count, seed=seed)
    return np.asarray(pts)


# --- Chargements ----------------------------------------------------------------------------

def _camera_alignment(work: Path, truth: dict):
    import pycolmap

    sparse = sorted((work / "sfm" / "sparse").glob("*/images.bin"))
    rec = pycolmap.Reconstruction(sparse[0].parent)
    true_pos = {v["name"]: np.array(v["position"]) for v in truth["views"]}
    src, dst = [], []
    for img in rec.images.values():
        if img.has_pose and img.name in true_pos:
            src.append(img.cam_from_world().inverse().translation)
            dst.append(true_pos[img.name])
    src, dst = np.array(src), np.array(dst)
    s, r, t = _umeyama(src, dst)
    resid = np.linalg.norm((s * (r @ src.T)).T + t - dst, axis=1)
    return s, r, t, {"cameras_used": int(len(src)), "scale": round(float(s), 6),
                     "camera_residual_rms_m": round(float(np.sqrt((resid ** 2).mean())), 5),
                     "camera_residual_max_m": round(float(resid.max()), 5)}


def _glb_in_reconstruction_frame(path: Path, output_from_reconstruction):
    """Sommets du GLB ramenés dans le repère de la reconstruction (avant redressement par Blender)."""
    mesh = trimesh.load(path, force="mesh", process=False)
    v = np.asarray(mesh.vertices, dtype=np.float64)
    blender = np.column_stack([v[:, 0], -v[:, 2], v[:, 1]])       # glTF Y-haut -> Blender Z-haut
    m = np.array(output_from_reconstruction)
    back = (np.linalg.inv(m) @ np.column_stack([blender, np.ones(len(v))]).T).T[:, :3]
    return back, np.asarray(mesh.faces)


# --- Évaluation -----------------------------------------------------------------------------

def _crop(vertices, faces, lo, hi):
    """Garde les faces au-dessus du sol et dans la boîte de l'objet vrai élargie."""
    tri = vertices[faces]
    inside = ((tri[..., 2] > GROUND_MARGIN_M).all(1)
              & (tri[..., 0] > lo[0] - CROP_MARGIN_M).all(1) & (tri[..., 0] < hi[0] + CROP_MARGIN_M).all(1)
              & (tri[..., 1] > lo[1] - CROP_MARGIN_M).all(1) & (tri[..., 1] < hi[1] + CROP_MARGIN_M).all(1)
              & (tri[..., 2] < hi[2] + CROP_MARGIN_M).all(1))
    return faces[inside]


def _stats(d: np.ndarray, size: float) -> dict:
    a = np.abs(d)
    return {"median_m": round(float(np.median(a)), 5), "mean_m": round(float(a.mean()), 5),
            "p90_m": round(float(np.percentile(a, 90)), 5), "p99_m": round(float(np.percentile(a, 99)), 5),
            "max_m": round(float(a.max()), 5), "signed_mean_m": round(float(d.mean()), 5),
            "median_pct": round(float(100 * np.median(a) / size), 3),
            "p90_pct": round(float(100 * np.percentile(a, 90) / size), 3)}


def evaluate_mesh(name, verts_truth_frame, faces, truth_surfaces, truth_points, lo, hi, size, samples):
    kept = _crop(verts_truth_frame, faces, lo, hi)
    if len(kept) == 0:
        return {"name": name, "ok": False, "reason": "aucune face dans la zone de l'objet"}
    pts = _sample(verts_truth_frame, kept, samples, seed=1)
    # Précision : distance à l'union des deux parties = la plus petite des deux.
    d_parts = np.stack([s.signed_distance(pts) for s in truth_surfaces])
    acc = d_parts[np.abs(d_parts).argmin(0), np.arange(len(pts))]
    comp = np.abs(Surface(verts_truth_frame, kept).signed_distance(truth_points))
    res = {"name": name, "ok": True, "triangles_total": int(len(faces)), "triangles_on_object": int(len(kept)),
           "accuracy": _stats(acc, size), "completeness_distance": _stats(comp, size), "thresholds": {}}
    for pct in THRESHOLDS_PCT:
        tau = size * pct / 100
        p = float((np.abs(acc) < tau).mean())
        r = float((comp < tau).mean())
        res["thresholds"][f"{pct:g}%"] = {"tau_m": round(tau, 4), "precision": round(p, 4), "recall": round(r, 4),
                                          "f_score": round(2 * p * r / (p + r), 4) if p + r else 0.0}
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("work", type=Path)
    ap.add_argument("--samples", type=int, default=50000)
    a = ap.parse_args()
    work = a.work.resolve()
    truth = json.loads((work / "ground_truth.json").read_text(encoding="utf-8"))

    parts = [trimesh.load(work / f"truth_{n}.ply", process=False) for n in ("rock", "block")]
    surfaces = [Surface(np.asarray(m.vertices, float), np.asarray(m.faces)) for m in parts]
    allv = np.vstack([m.vertices for m in parts])
    lo, hi = allv.min(0), allv.max(0)
    size = float((hi - lo).max())

    # Surface vraie visible : chaque partie hors de l'autre, au-dessus du sol.
    visible = []
    for i, m in enumerate(parts):
        p = _sample(np.asarray(m.vertices, float), np.asarray(m.faces), a.samples // 2, seed=10 + i)
        other = surfaces[1 - i].signed_distance(p)
        visible.append(p[(other > 0) & (p[:, 2] > GROUND_MARGIN_M)])
    truth_points = np.vstack(visible)

    s, r, t, align = _camera_alignment(work, truth)
    to_truth = lambda v: (s * (r @ v.T)).T + t  # noqa: E731
    report = {"work": str(work), "object_size_m": [round(float(x), 4) for x in hi - lo],
              "reference_size_m": round(size, 4), "truth_visible_points": int(len(truth_points)),
              "alignment": align, "meshes": []}

    # Rapport de l'essai de bout en bout, ou celui de la commande chantrea-3d.
    smoke = next((work / n for n in ("smoke_report.json", "report.json") if (work / n).exists()), None)
    stages = json.loads(smoke.read_text(encoding="utf-8")).get("stages", {}) if smoke else {}
    coverage = stages.get("coverage", {})
    plane = stages.get("ground", {}).get("plane", {})
    if plane.get("found"):
        n = r @ np.array(plane["normal"])
        n /= np.linalg.norm(n)
        foot = to_truth(np.array(plane["normal"]) * plane["offset"])   # point du plan estimé, repère vrai
        report["ground_plane"] = {"normal_error_deg": round(float(np.degrees(np.arccos(np.clip(n[2], -1, 1)))), 3),
                                  # hauteur du plan estimé à l'aplomb de l'origine ; le vrai sol est Z = 0
                                  "height_error_m": round(float((n @ foot) / n[2]), 5)}
    if "up" in coverage:
        up = r @ np.array(coverage["up"])
        report["vertical_error_deg"] = round(float(np.degrees(np.arccos(np.clip(up[2] / np.linalg.norm(up), -1, 1)))), 3)

    raw = next((work / "sfm" / "dense" / "mvs").glob("scene_mesh.ply"), None)
    if raw:
        m = trimesh.load(raw, process=False)
        report["meshes"].append(evaluate_mesh("OpenMVS, maillage brut", to_truth(np.asarray(m.vertices, float)),
                                              np.asarray(m.faces), surfaces, truth_points, lo, hi, size, a.samples))
    stats_file = work / "export" / "mesh_stats.json"
    stats = json.loads(stats_file.read_text(encoding="utf-8")) if stats_file.exists() else {}
    for glb in ("model_high.glb", "model_game.glb"):
        path = work / "export" / glb
        if path.exists() and "output_from_reconstruction" in stats:
            v, f = _glb_in_reconstruction_frame(path, stats["output_from_reconstruction"])
            report["meshes"].append(evaluate_mesh(glb, to_truth(v), f, surfaces, truth_points, lo, hi, size, a.samples))

    (work / "truth_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"recalage : échelle {align['scale']}, écart des caméras {align['camera_residual_rms_m'] * 100:.2f} cm (moyenne quadratique)")
    if "vertical_error_deg" in report:
        print(f"verticale estimée : {report['vertical_error_deg']}° d'erreur")
    if "ground_plane" in report:
        gp = report["ground_plane"]
        print(f"plan du sol : normale à {gp['normal_error_deg']}°, hauteur à {gp['height_error_m'] * 1000:.1f} mm")
    for m in report["meshes"]:
        if not m["ok"]:
            print(m["name"], ":", m["reason"])
            continue
        acc, th = m["accuracy"], m["thresholds"]
        print(f"{m['name']} ({m['triangles_on_object']} triangles sur l'objet) : précision médiane "
              f"{acc['median_m'] * 100:.2f} cm ({acc['median_pct']} %), 90e centile {acc['p90_m'] * 100:.2f} cm, "
              f"biais {acc['signed_mean_m'] * 100:+.2f} cm | F-score 1 % {th['1%']['f_score']}, 2 % {th['2%']['f_score']}, "
              f"5 % {th['5%']['f_score']} | complétude à 2 % {th['2%']['recall']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
