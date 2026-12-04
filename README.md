# Chantrea 3D Factory

Atelier local qui transforme des photos d'objets réels en modèles 3D texturés, optimisés et utilisables dans Godot. Photogrammétrie sur CPU, finition dans Blender, sans CUDA.

## État

Au 2026-12-04 : environnement Python et OpenMVS (conteneur) installés. **La chaîne complète fonctionne sur un jeu d'images de synthèse** : photos → alignement → maillage texturé → finition Blender → GLB chargés par Godot 4.7.2, en 2 min 40 s. Pas encore essayée sur de vraies photos ; les commandes `chantrea-3d` restent à écrire.

Essai de bout en bout :

```
blender -b --factory-startup --python tools/make_synthetic_views.py -- <dossier>      # jeu de synthèse
.venv/bin/python -B tools/smoke_test_chain.py <dossier> --threads 12 --memory-gb 6    # chaîne complète
.venv/bin/python -B tools/compare_to_truth.py <dossier>                                # écart de forme avec la vérité
.venv/bin/python -B -m pytest tests                                                    # tests
```

Fidélité mesurée sur la synthèse : précision médiane 1,9 mm sur un objet de 2,65 m, 96 % de la surface visible retrouvée. Le sol est retiré par notre propre détourage (`processing/segmentation/ground.py`) ; le recadrage d'OpenMVS, qui coupait le bas de l'objet, est désactivé. Le suivi à jour est dans la page publiée « Suivi Chantrea 3D Factory » (source : `docs/suivi/index.html`).

| Document | Contenu |
|---|---|
| `docs/AUDIT_PHASE1.md` | état de la machine, logiciels, incompatibilités, architecture, plan |
| `docs/JOURNAL.md` | journal des installations et des modifications |
| `config/settings.yaml` | chemins, limites de ressources, jeux cibles |
| `config/hardware.yaml` | matériel relevé et ce qui a été validé par test |
| `config/pipelines.yaml` | moteurs de reconstruction retenus et écartés |

## Où vivent les fichiers

- **Ici, sur le disque interne** : le code, la configuration, la documentation, les tests.
- **Sur le disque externe** (`/run/media/stefan/KODAK/chantrea-3d-factory/`) : photos importées, fichiers intermédiaires, bibliothèque d'objets, aperçus, journaux. Le chemin se change dans `config/settings.yaml`, clé `paths.data_root`.

Le disque externe doit être monté avant tout traitement. S'il ne l'est pas : `udisksctl mount -b /dev/sda1`.

## Chaîne prévue

1. **Import et analyse** des photos : formats, EXIF, doublons, flou, rapport de qualité.
2. **Préparation** : conversion sans déformation, originaux conservés.
3. **Reconstruction** : alignement avec pycolmap, nuage dense et maillage avec OpenMVS, détourage du sol, puis texture avec OpenMVS.
4. **Optimisation** dans Blender sans interface : nettoyage, échelle, décimation, UV, cuisson, LOD, collisions.
5. **Export** : `model_high.glb`, `model_game.glb`, `preview.png`, `metadata.json`.
6. **Publication** : bibliothèque générique, puis un adaptateur par jeu Godot (3D Buggy, Cambodia Rally).

## Commandes prévues

Pas encore écrites.

```
chantrea-3d import ./photos/objet001
chantrea-3d analyze objet001
chantrea-3d reconstruct objet001
chantrea-3d optimize objet001
chantrea-3d export objet001
chantrea-3d publish objet001
```

## Composants tiers

Non versionnés ici (`third_party/` est ignoré par git) ; à récupérer aux révisions suivantes :

| Dossier | Source | Révision | Licence |
|---|---|---|---|
| `third_party/TripoSR` | https://github.com/VAST-AI-Research/TripoSR | `107cefdc244c39106fa830359024f6a2f1c78871` | MIT |
| `third_party/trellis.cpp` | https://github.com/pwilkin/trellis.cpp (sous-module `thirdparty/ggml` : `f8697b33795db2ee6a2569b40853ca6aaa69f9b9`) | `7c600c64b547fddb989c66df0b1cb045add788ed` | MIT |
| `third_party/trellis-bin` | binaire publié `trellis-vulkan-linux-x64.tar.gz`, version 0.8.1 (une seule photo) | sha256 `8c2ed7f76ab9f09d3e24dae82b1a52a75d308e853bdfd289e26d57b1f422f33b` | MIT |
| `third_party/vulkan-headers` | https://github.com/KhronosGroup/Vulkan-Headers | `v1.4.363` (même version que le chargeur Vulkan du système) | Apache-2.0 / MIT |
| `third_party/vulkan-local` | https://github.com/KhronosGroup/SPIRV-Headers, installé dans ce dossier | `vulkan-sdk-1.4.363.0` | MIT |

Compilation de `trellis-cli` (Vulkan, sans `sudo`) :

```
cmake -S third_party/trellis.cpp -B third_party/trellis.cpp/build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DGGML_VULKAN=ON -DGGML_CCACHE=OFF -DTRELLIS_WEBP=OFF \
  -DVulkan_INCLUDE_DIR=$PWD/third_party/vulkan-headers/include -DVulkan_LIBRARY=/usr/lib/libvulkan.so \
  -DCMAKE_PREFIX_PATH=$PWD/third_party/vulkan-local -DCMAKE_CXX_FLAGS="-isystem $PWD/third_party/vulkan-local/include"
ninja -C third_party/trellis.cpp/build -j 8 trellis-cli
```

Poids des modèles : `python3 tools/fetch_models.py triposr trellis512` (révisions et empreintes figées dans le script).
