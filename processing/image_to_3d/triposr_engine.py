"""Moteur génératif TripoSR : un maillage texturé à partir d'une seule photo.

GÉOMÉTRIE INVENTÉE : seule la face vue sur la photo s'appuie sur elle ; le reste est déduit par le modèle.
Ne jamais présenter ce résultat comme mesuré. Échelle inconnue.

Tourne dans l'environnement génératif (.venv-gen, torch 2.15.0+xpu). Le code de TripoSR (third_party/TripoSR,
licence MIT) n'est pas modifié : on l'importe tel quel, avec deux adaptations faites ici :
- `torchmcubes` (extension à compiler) est remplacé par shims/torchmcubes.py (scikit-image) ;
- la configuration DINO est lue sur le disque : aucun accès réseau pendant un calcul.
Repère du maillage produit : Z vers le haut (TripoSR le tourne pour son propre visualiseur Y-haut).
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TRIPOSR_DIR = ROOT / "third_party" / "TripoSR"
SHIMS_DIR = Path(__file__).resolve().parent / "shims"


def _paths() -> None:
    for p in (str(SHIMS_DIR), str(TRIPOSR_DIR)):
        if p not in sys.path:
            sys.path.insert(0, p)


def pick_device(requested: str = "auto") -> str:
    import torch

    if requested == "auto":
        return "xpu" if hasattr(torch, "xpu") and torch.xpu.is_available() else "cpu"
    return requested


class TripoSR:
    def __init__(self, model_dir: Path, dino_config: Path, *, device: str = "auto", chunk_size: int = 8192):
        _paths()
        import torch
        import tsr.models.tokenizers.image as tokenizer_module

        def local_only(repo_id: str, filename: str, **_kw):
            if repo_id == "facebook/dino-vitb16" and filename == "config.json":
                return str(dino_config)
            raise RuntimeError(f"téléchargement non prévu pendant un calcul : {repo_id}/{filename}")

        tokenizer_module.hf_hub_download = local_only
        from tsr.system import TSR

        self.device = pick_device(device)
        t = time.perf_counter()
        self.model = _load_tsr(TSR, Path(model_dir))
        self.model.renderer.set_chunk_size(chunk_size)
        self.model.to(self.device)
        # bake_texture de TripoSR crée les positions sur le CPU et lit le résultat par .numpy() : il ne marche
        # que si tout est sur le CPU. On envoie les positions sur le périphérique du modèle et on rapatrie.
        renderer = self.model.renderer
        query = renderer.query_triplane

        def query_on_device(decoder, positions, triplane):
            out = query(decoder, positions.to(triplane.device), triplane)
            return {k: v.cpu() if hasattr(v, "cpu") else v for k, v in out.items()}

        renderer.query_triplane = query_on_device
        self.load_seconds = round(time.perf_counter() - t, 1)
        self.torch = torch
        self.commit = _git_commit(TRIPOSR_DIR)

    @staticmethod
    def prepare_photo(cutout, out_png: Path):
        """Objet détouré (RGBA carré, voir matting.py) posé sur fond gris : l'entrée attendue par TripoSR."""
        from processing.image_to_3d.matting import on_grey

        prepared = on_grey(cutout)
        prepared.save(out_png)
        return prepared

    def generate(self, image, out_dir: Path, *, mc_resolution: int = 256, texture_resolution: int = 1024) -> dict:
        """Écrit out_dir/mesh.obj, mesh.mtl et texture.png. Renvoie les durées et la mémoire."""
        import numpy as np
        from PIL import Image
        from tsr.bake_texture import bake_texture

        torch = self.torch
        out_dir.mkdir(parents=True, exist_ok=True)
        timings = {}
        if self.device == "xpu":
            torch.xpu.reset_peak_memory_stats()
        t = time.perf_counter()
        with torch.no_grad():
            scene_codes = self.model([image], device=self.device)
        self._sync()
        timings["model_s"] = round(time.perf_counter() - t, 1)
        t = time.perf_counter()
        meshes = self.model.extract_mesh(scene_codes, False, resolution=mc_resolution)
        timings["mesh_s"] = round(time.perf_counter() - t, 1)
        mesh = meshes[0]
        t = time.perf_counter()
        bake = bake_texture(mesh, self.model, scene_codes[0], texture_resolution)
        timings["texture_s"] = round(time.perf_counter() - t, 1)
        vertices = mesh.vertices[bake["vmapping"]]
        write_obj(out_dir / "mesh.obj", vertices, bake["indices"], bake["uvs"], "texture.jpg")
        # JPEG écrit par Pillow : Blender l'exporte tel quel. Un PNG serait réencodé en JPEG par Blender, avec
        # un profil ICC que Godot 4.7.2 refuse (voir processing/optimization/textures.py).
        rgb = (np.clip(bake["colors"][:, :, :3], 0, 1) * 255.0 + 0.5).astype(np.uint8)
        Image.fromarray(rgb).transpose(Image.FLIP_TOP_BOTTOM).save(out_dir / "texture.jpg", "JPEG", quality=92)
        result = {"device": self.device, "timings": timings, "vertices": int(len(vertices)),
                  "triangles": int(len(bake["indices"])), "mc_resolution": mc_resolution,
                  "texture_resolution": texture_resolution}
        if self.device == "xpu":
            result["xpu_peak_allocated_gib"] = round(torch.xpu.max_memory_allocated() / 2**30, 2)
        return result

    def _sync(self):
        if self.device == "xpu":
            self.torch.xpu.synchronize()


# transformers 5 a renommé les couches du ViT ; les poids de TripoSR portent les noms de transformers 4.
_VIT_RENAMES = (
    (".encoder.layer.", ".layers."),
    (".attention.attention.query.", ".attention.q_proj."),
    (".attention.attention.key.", ".attention.k_proj."),
    (".attention.attention.value.", ".attention.v_proj."),
    (".attention.output.dense.", ".attention.o_proj."),
    (".intermediate.dense.", ".mlp.fc1."),
    (".output.dense.", ".mlp.fc2."),
)


def _load_tsr(TSR, model_dir: Path):
    """TSR.from_pretrained, avec les clés du ViT renommées si la version de transformers l'exige.
    Chargement strict : une seule clé manquante ou en trop fait échouer."""
    import torch
    from omegaconf import OmegaConf

    cfg = OmegaConf.load(model_dir / "config.yaml")
    OmegaConf.resolve(cfg)
    model = TSR(cfg)
    ckpt = torch.load(model_dir / "model.ckpt", map_location="cpu", weights_only=True)
    expected = set(model.state_dict())
    if not set(ckpt) <= expected:
        renamed = {}
        for k, v in ckpt.items():
            if k.startswith("image_tokenizer.model.") and k not in expected:
                for a, b in _VIT_RENAMES:
                    k = k.replace(a, b)
            renamed[k] = v
        ckpt = renamed
    model.load_state_dict(ckpt, strict=True)
    return model


def write_obj(path: Path, vertices, faces, uvs, texture_name: str) -> None:
    """OBJ + MTL avec une texture de couleur : ce que blender/scripts/finish_mesh.py sait importer.
    (xatlas.export, qu'utilise TripoSR, n'écrit pas de matériau : Blender ne trouverait pas la texture.)"""
    path = Path(path)
    mtl = path.with_suffix(".mtl")
    mtl.write_text(f"newmtl material_0\nKa 1 1 1\nKd 1 1 1\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {texture_name}\n",
                   encoding="utf-8")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# Chantrea 3D Factory, TripoSR (géométrie générée)\nmtllib {mtl.name}\nusemtl material_0\n")
        f.writelines(f"v {x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in vertices)
        f.writelines(f"vt {u:.6f} {v:.6f}\n" for u, v in uvs)
        f.writelines(f"f {a + 1}/{a + 1} {b + 1}/{b + 1} {c + 1}/{c + 1}\n" for a, b, c in faces)


def sha256(path: Path, block: int = 2**22) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(block):
            h.update(chunk)
    return h.hexdigest()


def _git_commit(path: Path) -> str | None:
    r = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or None
