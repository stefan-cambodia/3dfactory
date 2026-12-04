# Journal des installations et des modifications

Une entrée par intervention. On y note ce qui a été installé, créé, modifié ou supprimé, avec la commande et la raison.

---

## 2026-12-04, 7 h 00 à 8 h 45 — Modélisation à partir d'une ou deux photos (génératif) : installation

**`sudo` : non utilisé. Système : rien de modifié (ni paquet, ni pilote, ni Mesa). Suppressions : uniquement des fichiers de téléchargement interrompus que je venais de créer (`*.incomplete`, `*.lock`, `*.metadata` sous `models/triposr/.cache/`).**

Décision reçue : « Les deux, dans cet ordre » (TripoSR, puis TRELLIS.2 par trellis.cpp) et « Nouvel env., même version » (PyTorch). Rappel tenu : la géométrie générée est **inventée** pour les faces non vues et sans échelle ; chaque sortie porte `"measured": false` et un avertissement dans `metadata.json`. La photogrammétrie reste la référence ; la version 1 ne dépend pas du génératif.

### Installé ou téléchargé

| Quoi | Où | Taille | Détail |
|---|---|---|---|
| Environnement `.venv-gen` (Python 3.12) | disque interne | **7,7 Go** (prévu : 4 à 5) | torch 2.15.0+xpu (même version que l'existant), torchvision 0.29.2+xpu, transformers 5.25.1, rembg 2.0.88, onnxruntime 1.32.0, xatlas, moderngl, trimesh, omegaconf, einops, scikit-image, pytest. `pip --no-cache-dir` : pas de cache pip ajouté. XPU vu : « Intel(R) Arc(TM) Graphics ». `.venv` et `~/videcode/cambodia/.venv-ml` non touchés. |
| TripoSR (code) | `third_party/TripoSR` | 64 Mo | commit `107cefdc`, MIT ; non modifié. |
| `torchmcubes` remplacé | `processing/image_to_3d/shims/` | — | extension à compiler remplacée par scikit-image ; axes et orientation vérifiés (`tests/test_image_to_3d.py`). |
| Poids TripoSR | `models/triposr/model.ckpt` (KODAK) | 1,6 Go | révision `5b521936`, sha256 `429e2c6b…` vérifié par `tools/fetch_models.py`. `hf_hub_download` restait bloqué à 0 octet (transfert « xet ») : remplacé par curl avec reprise. **En cours à 8 h 45.** |
| Configuration DINO | `models/dino-vitb16/config.json` | 1 Ko | lue sur disque : aucun accès réseau pendant un calcul. |
| Détourage rembg u2net | `models/rembg/u2net.onnx` | 176 Mo | md5 `60024c5c…`, identique à celui attendu par rembg. |
| trellis.cpp (code) | `third_party/trellis.cpp` | 121 Mo + ggml 30 Mo | commit `7c600c64` (24/11), MIT ; sous-module ggml `f8697b33`. |
| trellis.cpp, binaire publié | `third_party/trellis-bin` | 63 Mo | v0.8.1, sha256 `8c2ed7f7…`. **Ne prend qu'une photo** (pas d'option `--view`). |
| En-têtes Vulkan et SPIR-V | `third_party/vulkan-headers`, `third_party/vulkan-local` | 45 Mo + 4 Mo | `v1.4.363`, version du chargeur Vulkan installé ; dans le projet, pas dans `/usr`. |
| `trellis-cli` compilé (Vulkan) | `third_party/trellis.cpp/build` | 320 Mo | 2 min sur 8 cœurs ; accepte `--view photo:angle`. Commande dans le README. |
| Poids TRELLIS.2 q4, résolution 512 | `models/trellis2-q4/` (KODAK) | 3,9 Gio | dépôt `ilintar/trellis2-gguf` révision `a57397bd`, empreintes figées. BiRefNet non pris (son détourage ne marche qu'avec CUDA) : on détoure avant, avec rembg. **En attente derrière TripoSR.** |

Effet de bord : `cache/huggingface/` et `models/triposr/.cache/huggingface/` créés sur KODAK par la première tentative (quelques octets).

Vulkan voit « Intel(R) Arc(tm) Graphics (MTL) », pilote Mesa 26.3.1. Aucun calcul TRELLIS.2 lancé à ce stade : rien ne prouve encore qu'il aboutit sur ce pilote.

### Code

| Fichier | Rôle |
|---|---|
| `tools/generate_from_photos.py` (nouveau) | commande : 1 ou 2 photos → détourage → moteur → finition Blender → contrôle Godot → `metadata.json` « génératif, non mesuré ». `--engine auto|trellis|triposr`. Deux photos avec TRELLIS.2 : `--angle2` obligatoire (180 = de dos). Avec TripoSR : deux modèles candidats, non fusionnés. |
| `processing/image_to_3d/matting.py`, `triposr_engine.py`, `trellis_engine.py` (nouveaux) | détourage commun ; TripoSR sur XPU (repli CPU) ; trellis-cli en Vulkan, `--require-gpu`, PNG (`--webp off`), délai maximal 4 h. |
| `tools/fetch_models.py` (nouveau) | téléchargements à révision figée, reprise, sha256, **pause sous 20 % de batterie sans secteur** (exFAT sans journal). |
| `processing/monitor.py`, `processing/optimization/finish.py`, `exporters/godot/check.py` (nouveaux) | pic mémoire, finition Blender et contrôle Godot sortis de `smoke_test_chain.py` pour servir aux deux chaînes. Non-régression : chaîne de synthèse complète OK (Blender 16 s, deux GLB acceptés par Godot), `pytest` 8 réussis. |

### Dépôt git

À la demande : `git init`, premier commit, dépôt **public** https://github.com/stefan-cambodia/3dfactory (branche `main`). Exclus : `.venv*`, `third_party/`, poids et GLB (révisions tierces dans le README). Auteur des commits : adresse noreply GitHub, réglée dans la configuration **locale** du dépôt ; la configuration git globale n'est pas modifiée. Premier commit réécrit une fois pour cela (`1cced96` → `5732ce0`, poussé en force sur un dépôt créé quelques minutes plus tôt).

---

## 2026-12-04, 6 h 00 à 6 h 55 — Détourage du sol

**Installations : aucune. `sudo` : non utilisé. Suppressions : le dossier `workspace/_essai_synthetique_4/` que je venais de créer sur le disque externe (copie d'images), déplacé vers le dossier temporaire de session.**

Décision reçue : écrire le détourage du sol plutôt que d'utiliser le recadrage d'OpenMVS.

### Ce qui a changé

| Fichier | Changement |
|---|---|
| `processing/segmentation/ground.py` (nouveau) | point visé par les caméras (intersection des axes optiques) ; plan du sol par RANSAC, limité à 25° de la verticale des caméras et situé sous le point visé, puis ajusté aux moindres carrés ; coupe nette le long du plan relevé d'une marge (3 arêtes médianes) ; garde le morceau visé et ceux d'au moins 2 % de sa taille. En numpy seul : découpe des triangles et séparation en morceaux écrites ici, faute de scipy. |
| `processing/photogrammetry/openmvs.py` | recadrage d'OpenMVS désactivé par défaut (`--crop-to-roi 0` au nuage dense et au maillage) ; filtre du maillage appliqué entre ReconstructMesh et TextureMesh, donc la texture ne couvre que l'objet ; rapport du filtre gardé dans `scene_mesh_object.json` pour les reprises. |
| `blender/scripts/finish_mesh.py` | `--ground-offset` : le plan du sol devient Z = 0 ; sa normale sert de verticale. |
| `tools/smoke_test_chain.py` | détourage par défaut ; `--keep-ground` pour s'en passer, `--openmvs-crop` pour l'ancien comportement. |
| `tools/compare_to_truth.py` | mesure aussi le plan du sol trouvé (angle de la normale, hauteur). |
| `tests/test_ground.py` (nouveau) | plan incliné de 8° retrouvé à moins de 0,5°, coupe nette et orientée, morceaux, débris écarté, lecture et écriture PLY. `pytest tests` : 8 réussis. |

### Essai

Dans le dossier temporaire de session (mémoire vive), et non sur le disque externe : PC sur batterie à 18 %, une coupure pendant une écriture sur l'exFAT sans journal pouvait abîmer le volume. Rapports recopiés ensuite dans `workspace/_essai_synthetique_4_rapports/`.

| | Recadrage OpenMVS (avant) | Détourage (maintenant) |
|---|---|---|
| Sol trouvé | — | oui, 43 % des sommets ; normale à 0,036° de la vraie, hauteur à 6,2 mm |
| Faces : maillage brut → objet | — | 420 977 → 240 199 ; 3 morceaux, 1 gardé ; 0,7 s |
| Complétude à 2 % (5,3 cm) | 77 % | **96,1 %** (`model_high.glb`), 95,5 % (`model_game.glb`) |
| F-score à 2 % | 0,873 | **0,979** / 0,977 |
| Précision médiane | 1,6 mm | 1,9 mm |
| Triangles du GLB de jeu sur l'objet | 5 000 | 4 828 sur 5 000 (le reste : les 5 premiers cm, non évalués) |
| Durée de la chaîne | 2 min 40 s | à peu près la même (texture 15 s au lieu de 23 s) |

Contrepartie connue : la marge de coupe retire environ 2,6 cm à la base de l'objet (3 arêtes médianes, soit environ 1 % de sa hauteur ici), pour ne garder aucun reste de sol.

Les 4 % qui manquent encore : le dessous, jamais vu par les caméras, et le creux entre le bloc et le rocher.

---

## 2026-12-04, 5 h 15 à 6 h 00 — Mesure de l'écart de forme avec la vérité

**Installations : aucune. `sudo` : non utilisé. Suppressions : uniquement des sorties de maillage et de texture d'OpenMVS dans `workspace/_essai_synthetique_3/` (refaites ensuite).**

### Ce qui a été ajouté

| Fichier | Rôle |
|---|---|
| `tools/make_synthetic_views.py` | exporte maintenant la géométrie vraie : `truth_rock.ply`, `truth_block.ply`. Relancé sur `_essai_synthetique_2` : `ground_truth.json` est ressorti identique à l'octet près, la scène est donc reproductible. |
| `blender/scripts/finish_mesh.py` | enregistre dans `mesh_stats.json` la transformation appliquée au modèle (`output_from_reconstruction`) |
| `tools/compare_to_truth.py` | recalage par les centres des caméras (similitude, sans ajuster la forme), précision, complétude, F-score à 1, 2 et 5 % de la taille, erreur de la verticale. Écrit `truth_report.json`. |
| `tests/test_compare_to_truth.py` | 3 tests : distance signée exacte à un pavé, égalité avec le calcul exhaustif sur une sphère fine, recalage. `pytest tests` : 3 réussis. |
| `processing/photogrammetry/openmvs.py`, `tools/smoke_test_chain.py` | option `roi_border_pct` / `--roi-border`, transmise à DensifyPointCloud et à ReconstructMesh. Défaut inchangé (0). |

Les distances sont exactes (point–triangle). Sans scipy ni rtree, et sans rien installer, les triangles candidats sont trouvés avec FLANN d'OpenCV, plus une garantie par tranches de taille de triangle. Défaut rencontré en chemin : **l'arbre FLANN aléatoire d'OpenCV (`algorithm 1`) renvoie de faux plus proches voisins même en recherche illimitée** ; l'arbre unique (`algorithm 4`) est exact.

### Résultats (`_essai_synthetique_2`, objet de 2,65 m, 50 000 points par sens)

| Mesure | Maillage OpenMVS | `model_high.glb` | `model_game.glb` (5 000 triangles) |
|---|---|---|---|
| Précision médiane | 1,6 mm (0,06 %) | 1,6 mm | 1,7 mm |
| Précision, 90e centile | 5,0 mm | 5,0 mm | 5,2 mm |
| Biais (signé moyen) | +0,3 mm | +0,3 mm | +0,2 mm |
| Complétude à 2 % (5,3 cm) | 77 % | 77 % | 77 % |
| F-score à 2 % | 0,873 | 0,873 | 0,873 |

Recalage : écart des caméras 2,8 mm en moyenne quadratique. Verticale estimée : 0,011° d'erreur.

**Défaut trouvé : le bas de l'objet manque.** Le point le plus bas du modèle est à 30 cm au-dessus du sol. OpenMVS estime une région d'intérêt (« ROI ») à partir de 68 % des points épars, puis y recadre le nuage dense et le maillage : les 30 cm du bas partent avec le sol. Les manques sont des parois verticales entre 7 et 41 cm de haut, que la plupart des caméras voyaient de face.

Essai dans `_essai_synthetique_3` (mêmes images, alignement recopié) avec `--roi-border 25` :

- appliquée au seul nuage dense, la marge ne change rien : ReconstructMesh recadre à nouveau (209 302 faces retirées) ;
- appliquée aux deux étapes, plus rien n'est recadré : le modèle contient tout le sol filmé (8,4 × 7,3 unités), et le GLB de jeu n'a plus que 2 110 de ses 5 000 triangles sur l'objet ;
- mesuré au-dessus du sol, l'objet est alors presque complet : complétude à 2 % de **96 %**, F-score de **0,979**, précision médiane 2,0 mm. Les 4 % restants : le dessous jamais vu par les caméras et le creux entre le bloc et le rocher.

Conclusion : il faut une étape de détourage (retirer le sol nous-mêmes), plutôt que le recadrage d'OpenMVS. Pas encore écrite : la proposition attend une décision.

---

## 2026-12-04, 4 h 30 à 5 h 15 — Essai de bout en bout sur images de synthèse, quatre défauts corrigés

**Installations : aucune. `sudo` : non utilisé. Suppressions : uniquement des fichiers produits par ces essais, dans `workspace/_essai_synthetique_2/sfm/dense/mvs/` (sorties de texture refaites) et dans le dossier temporaire de session.**

État au départ : PC sur batterie (67 %, puis 59 %), 7 à 9 Gio de mémoire disponible, charge moyenne de 5 à 12 (d'autres conteneurs tournent), 121 Gio libres sur le disque interne, 489 Gio sur le disque externe.

### Commandes

| Action | Commande |
|---|---|
| Rendu des 8 vues manquantes et de la vérité géométrique (CPU, Cycles) | `blender -b --factory-startup --python tools/make_synthetic_views.py -- <externe>/workspace/_essai_synthetique --threads 12` |
| Essai de la chaîne, 1er passage | `.venv/bin/python -B tools/smoke_test_chain.py <externe>/workspace/_essai_synthetique --threads 12 --memory-gb 6` |
| Copie des 24 images dans un dossier neuf, pour un passage complet | `<externe>/workspace/_essai_synthetique_2/` |
| Essais isolés : extraction SIFT à 12 et 4 fils, TextureMesh avec et sans égalisation des raccords, lecture JPEG par Godot | dossier temporaire de session |
| Essai de la chaîne après corrections | même commande, sur `_essai_synthetique_2` |

### Résultats du passage complet (dossier neuf, 4 h 40 à 4 h 42)

| Étape | Durée | Pic mémoire |
|---|---|---|
| Alignement pycolmap : 24/24 images, 1 267 points, erreur 0,75 px, focale à 0,09 % de la vraie | 14 s | 6,41 Gio (12 fils), 5,38 Gio après plafond |
| OpenMVS dense | 84 s | 0,81 Gio |
| OpenMVS maillage (256 000 triangles) | 16 s | 0,33 Gio |
| OpenMVS texture (atlas 4096) | 18 à 23 s | 0,79 Gio |
| Blender : nettoyage, export haut et jeu (5 000 triangles), aperçu | 17 s | 1,14 Gio |
| Godot 4.7.2 : chargement de `model_high.glb` / `model_game.glb` | 0,7 s / 23 ms | — |

Total : environ 2 min 40 s. Espace de travail : 0,1 Gio. Rapports : `smoke_report.json` et `smoke_report_passage_complet.json` dans le dossier de l'essai.

### Défauts trouvés et corrigés

1. **Texture noire, défaut d'OpenMVS 2.4.0.** Avec l'égalisation des raccords (activée par défaut), 99,8 % des coordonnées UV tombaient sur des pixels noirs ; 69 % sans l'égalisation globale seule ; 0 % sans aucune. Correction : les deux égalisations sont désactivées par défaut (`openmvs.reconstruct(seam_leveling=False)`). Contrepartie : les raccords entre pièces de texture peuvent se voir.
2. **Texture du modèle de jeu illisible dans Godot.** Blender 5.3 ajoute un profil ICC à tout JPEG qu'il réencode, et Godot 4.7.2 refuse alors l'image (`ERR_PARSE_ERROR` ; même JPEG sans ce segment : lu sans erreur). La version haute n'était pas touchée, car Blender recopie le fichier d'origine. Correction : la texture du modèle de jeu est réduite avec Pillow hors de Blender (`processing/optimization/textures.py`), et Blender reçoit le fichier déjà réduit.
3. **Modèle renversé.** L'axe Y de COLMAP pointe vers le bas. Correction : la verticale est estimée à partir des caméras (moyenne de leurs axes « haut »), Blender redresse le modèle et pose sa base au niveau 0. L'échelle reste sans unité.
4. **Mémoire de l'extraction SIFT.** Environ 0,26 Gio par mégapixel et par fil : 6,35 Gio à 12 fils, 2,22 Gio à 4 fils, sur des images de 1,9 Mpx. Avec de vraies photos ramenées à 3200 px, 12 fils demanderaient environ 25 Gio. Correction : le nombre de fils d'extraction est calculé à partir du budget mémoire (10 fils ici pour 6 Gio, pic mesuré 5,38 Gio ; 2 fils pour des photos de 7,7 Mpx). Coefficient à revérifier sur de vraies photos.

Corrections de mesure et de contrôle :

- Les pics de mémoire de l'essai étaient faux (`ru_maxrss` attribue aux enfants la mémoire du parent au moment du lancement) : ils sont maintenant relevés toutes les 0,2 s sur le processus et ses descendants.
- La sonde Godot échoue désormais si le fichier déclare une texture que Godot n'a pas chargée.
- L'essai échoue si plus de 5 % des UV tombent sur du noir (`uv_texture_check`).
- L'aperçu était éclairé par un fond presque noir : fond clair et soleil ajoutés.

### Fichiers modifiés ou créés

`processing/photogrammetry/colmap_sfm.py`, `processing/photogrammetry/openmvs.py`, `processing/optimization/textures.py` (nouveau), `blender/scripts/finish_mesh.py`, `tools/smoke_test_chain.py`, `tools/godot_check_glb.gd`, `README.md`, `docs/suivi/index.html`.

### Pas encore vérifié

- La fidélité géométrique par rapport à la vérité : la reconstruction n'a pas d'échelle, la comparaison demande un recalage qui n'est pas encore écrit.
- Rien n'a encore été essayé sur de vraies photos.

### Effets de bord

- Caches de shaders Blender et Mesa alimentés par les rendus, comme lors de l'audit (non mesuré cette fois).
- `~/.local/share/godot/app_userdata/` : journaux de la sonde Godot.

---

## 2026-12-03, 19 h 15 à 19 h 40 — Installations, premiers modules (entrée reconstituée le 4 décembre)

La session s'est interrompue avant la mise à jour du journal. Cette entrée a été écrite le 2026-12-04 à partir des fichiers présents sur le disque. Les durées et les commandes exactes de la veille n'ont pas été conservées.

**`sudo` : non utilisé. Suppressions : aucune.**

Installations :

| Quoi | Où | Taille |
|---|---|---|
| Environnement Python 3.14.10 (`python3.14 -m venv .venv`), paquets listés dans `requirements/base.txt`, versions figées dans `requirements/lock.txt` | `.venv/` dans le projet, disque interne | 457 Mio |
| Binaires officiels OpenMVS 2.4.0 (`OpenMVS_Ubuntu_x64.zip`, AGPL-3.0), sha256 `7104ae1d…ca8d00`, vérifiée de nouveau le 4 décembre | `cache/openmvs-2.4.0/` sur le disque externe | 158 Mio (zip) et binaires extraits |
| Image Docker `chantrea-openmvs:2.4.0`, construite avec `tools/docker/openmvs/Dockerfile`, à partir d'`ubuntu:24.04` et de `libgomp1` | stockage Docker, disque interne | 333 Mo |
| Image de base `ubuntu:24.04`, déjà présente ou tirée pour la construction | stockage Docker | 78 Mo |

Fichiers créés dans le projet : `processing/photogrammetry/colmap_sfm.py`, `processing/photogrammetry/openmvs.py`, `blender/scripts/finish_mesh.py`, `tools/make_synthetic_views.py`, `tools/smoke_test_chain.py`, `tools/godot_check_glb.gd`, `tools/godot_probe/`, `tools/docker/openmvs/Dockerfile`, `requirements/*.txt`, `.gitignore`, les `__init__.py` des paquets.

Sur le disque externe : `cache/pip/` (vide), `workspace/_essai_synthetique/` (16 vues de synthèse rendues sur 24) et `workspace/_essai_partiel/` (14 vues et une base d'alignement entamée).

Effet de bord : `~/.cache/pip` existe depuis 19 h 56 et contient quelques dossiers.

---

## 2026-12-03, 18 h 00 à 18 h 10 — Disque externe, squelette, page de suivi

**Installations : aucune. Suppressions : aucune (hors mes propres fichiers d'essai). `sudo` : jamais utilisé.**

Décisions reçues :

- Les données de travail vont sur le disque externe, dans un dossier à sa racine.
- Jeux cibles : 3D Buggy et Cambodia Rally, d'autres jeux possibles plus tard.
- Une page de suivi (artefact) est tenue à jour à chaque étape.
- Objet de test : pas encore décidé.
- Restent sans réponse : la voie d'installation d'OpenMVS, le sort des caches du disque interne.

Actions :

| Action | Commande ou fichier |
|---|---|
| Montage du disque externe, sans sudo | `udisksctl mount -b /dev/sda1`, monté sur `/run/media/stefan/KODAK` |
| Dossier de travail sur le disque externe | `mkdir -p /run/media/stefan/KODAK/chantrea-3d-factory/{input/objects,workspace,library/objects,library/categories,previews,models,logs,cache}` et un `LISEZMOI.txt` |
| Essais de capacité du disque | liens, exécution, casse, SQLite, débit sur 512 Mio ; fichiers d'essai retirés ensuite |
| Arborescence du projet sur le disque interne | `config`, `requirements`, `processing/*`, `blender/*`, `exporters/*`, `tests`, `tools`, `docs/suivi` |
| Fichiers créés | `README.md`, `config/settings.yaml`, `config/hardware.yaml`, `config/pipelines.yaml`, `docs/suivi/index.html` |
| Page de suivi publiée | artefact privé « Suivi Chantrea 3D Factory », publié depuis `docs/suivi/index.html` |

Relevés :

- Disque externe : disque dur USB de 932 Gio (un seul volume exFAT, étiquette KODAK), 613 Gio libres. Il contenait déjà trois dossiers, non touchés.
- exFAT sur ce montage : pas de liens symboliques, pas de liens physiques, noms insensibles à la casse, scripts exécutables, SQLite utilisable.
- Débit séquentiel sans cache : 100 Mo/s en écriture et en lecture.
- Disque interne : 12 Gio libres à 18 h 02.

Effet de bord : le contrôle visuel de la page a lancé Chrome sans interface avec un profil placé dans le dossier temporaire de session.

Le montage n'est pas permanent : après un redémarrage ou un rebranchement, il faut remonter le disque (KDE le propose, ou `udisksctl mount -b /dev/sda1`).

---

## 2026-12-03 — Phase 1 : audit

**Installations : aucune. Suppressions : aucune. `sudo` : jamais utilisé. Configuration système : inchangée.**

### Lectures

- Système : `lscpu`, `free`, `zramctl`, `lspci`, `lsblk`, `df`, `du`, `btrfs filesystem df/usage`, `findmnt`, `pacman -Q/-Qs/-Si`, `paccache -dk1` (simulation, rien supprimé), `sysctl -n`, `/proc`, `/sys`.
- Graphique et calcul : `vulkaninfo`, `glxinfo`, `clinfo`, `vainfo`, `sycl-ls`.
- Docker, en lecture : `docker version`, `info`, `system df`, `images`, `ps`, `stats --no-stream`.
- Dépôts locaux, en lecture : `buggyboy`, `cambo-rally`, `stefan-cambodia.github.io`, `phlov-footage` (métadonnées EXIF de taille et de modèle d'appareil uniquement, ni pixels ni coordonnées), `ChantreaAssetLab`.

### Requêtes réseau, en lecture

- Index PyPI et AUR : noms de paquets uniquement.
- Deux recherches documentaires déléguées (photogrammétrie sans CUDA, modèles Image-to-3D), avec consigne de n'utiliser aucun identifiant personnel ni nom de projet.

### Tests exécutés

| Test | Commande | Écrit où |
|---|---|---|
| PyTorch XPU | `~/videcode/cambodia/.venv-ml/bin/python -B -I xpu_probe.py` (environnement existant, non modifié) | dossier temporaire de session |
| Blender sans interface, 3 lancements | `blender -b --factory-startup --python chain_test.py -- eevee \| cycles_cpu \| cycles_gpu` | dossier temporaire de session |
| Godot sans interface | `godot --headless --path <projet de test> -s probe.gd` | dossier temporaire de session |

### Fichiers créés dans le projet

- `docs/AUDIT_PHASE1.md`
- `docs/JOURNAL.md`

### Effets de bord hors du projet

Ces tests ont alimenté des caches du dossier personnel, ce que je n'avais pas anticipé. Total : environ 150 Mio.

| Emplacement | Ajout | Origine |
|---|---|---|
| `~/.cache/libsycl_cache` | 228 fichiers, 144 Mio | noyaux SYCL compilés à la volée (PyTorch XPU et Cycles oneAPI) |
| `~/.cache/blender/vk-spirv-cache` | 231 fichiers, 4,3 Mio | shaders Vulkan de Blender |
| `~/.cache/mesa_shader_cache` | 172 fichiers, 3 Mio | shaders Mesa |
| `~/.cache/neo_compiler_cache` | 2 fichiers, négligeable | compilateur du pilote Intel |
| `~/.local/share/godot/app_userdata/glb-probe/` | 1 journal, 4 Kio | projet de test Godot |

Tous sont régénérables. Ils évitent une recompilation aux lancements suivants. Rien n'a été supprimé ; pour les retirer : `rm -rf ~/.cache/libsycl_cache ~/.local/share/godot/app_userdata/glb-probe`.

Le dossier temporaire de session (`/tmp/claude-1000/s/574901620013/scratchpad`, 1,8 Mio, en mémoire vive) disparaît au redémarrage.

### Espace disque

14 à 15 Gio libres au début de l'audit, 14 Gio à la fin. L'essentiel de la variation vient des autres activités de la machine.
