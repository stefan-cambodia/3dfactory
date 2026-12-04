# Chantrea 3D Factory — Phase 1 : rapport d'audit

Date de l'audit : 2026-12-03. Aucune installation, aucune suppression, aucune modification système.

Convention de lecture :

- **[mesuré]** : relevé ou testé réellement sur cette machine pendant l'audit.
- **[lu]** : lu dans un fichier ou un dépôt local.
- **[doc]** : tiré de la documentation ou des dépôts des projets, **non testé ici**. À confirmer en Phase 4.

---

## 1. Conclusions en une page

1. **Le disque est le premier obstacle.** Il reste 14 Gio sur 954 Gio, et ce chiffre a baissé de 1 Gio pendant l'audit sans que j'écrive quoi que ce soit de notable. Rien ne doit être installé avant d'avoir libéré de la place ou branché un disque externe. Environ 77 Gio de caches régénérables ont été repérés (section 4) ; je n'y ai pas touché.
2. **L'Intel Arc est réellement exploitable.** PyTorch 2.15 XPU fonctionne (testé dans un environnement existant), Blender 5.3 rend avec Cycles oneAPI sur l'Arc, et SYCL voit le GPU par Level Zero et OpenCL.
3. **Mais la photogrammétrie dense ne profite pas de l'Arc.** COLMAP n'a de reconstruction dense que pour CUDA ou AMD ; Meshroom exige CUDA. La seule chaîne sans CUDA confirmée est **pycolmap (CPU) → OpenMVS (CPU) → Blender**. Le GPU servira à Blender (rendu, cuisson des textures) et plus tard aux modules d'IA.
4. **5 à 20 photos, c'est peu pour de la photogrammétrie classique.** Avec 5 à 10 photos, l'alignement échoue ou reste partiel dans la plupart des cas. 20 photos suffisent pour un tour à hauteur constante ; un objet complet en demande plutôt 50 à 100. L'outil doit le dire dans son rapport d'analyse plutôt que produire un mauvais modèle en silence.
5. **L'éditeur de circuits n'est pas un projet Godot.** C'est une page web dont la bibliothèque d'objets est générée par le jeu Godot 3D Buggy. Les 454 objets du jeu sont tous des maillages procéduraux en GDScript : le dépôt ne contient aucun GLB et le jeu n'en charge aucun. Intégrer un objet scanné demande donc un module additif dans le jeu (section 7), à valider avant d'y toucher.
6. **La fin de chaîne déjà installée fonctionne.** Blender sans interface (décimation, UV, export GLB, aperçu) puis chargement du GLB par Godot 4.7.2 : testé de bout en bout.
7. **Aucun modèle Image-to-3D n'est démontré sur cette configuration.** SF3D et TripoSR sont plausibles sur CPU, TRELLIS.2 a des essais sur GPU Intel mais sans marge de mémoire. Rien n'est à installer pour la version 1 (section 6).

---

## 2. État de la machine

### 2.1 Matériel [mesuré]

| Élément | Relevé |
|---|---|
| Processeur | Intel Core Ultra 7 155H, 16 cœurs / 22 threads : 6 cœurs P (threads 0-11), 10 cœurs E (threads 12-21) |
| Jeux d'instructions | AVX2, AVX-VNNI, FMA, F16C. Pas d'AVX-512 |
| GPU | Intel Arc Graphics Meteor Lake, PCI 8086:7d55, 128 unités d'exécution, FP16 et FP64 pris en charge |
| Pilote noyau | i915 (le module xe est présent mais non utilisé) |
| RAM physique | 15 Gio utilisables (16 Go nominal) |
| ZRAM | 15,2 Gio, zstd |
| Disque | NVMe SK Hynix 954 Gio, btrfs, compression zstd:3 |
| Disque externe | aucun branché au moment de l'audit |

### 2.2 Mémoire : ne pas confondre

| Notion | Réalité sur cette machine |
|---|---|
| RAM physique | 15 Gio. C'est la seule mémoire réelle. |
| VRAM dédiée | **0.** Il n'y en a pas. |
| Mémoire unifiée | Le GPU puise dans la même RAM. Mesa annonce « 15 582 Mo de mémoire vidéo » et OpenCL 13,86 Gio : c'est un plafond partagé, pas de la mémoire en plus. |
| ZRAM | Du swap compressé **dans** la RAM. Il retarde la saturation, il n'ajoute pas de mémoire physique. |
| Allocation unique maximale sur le GPU | 4 Gio (limite du pilote OpenCL/Level Zero). Un tenseur plus gros échoue. |
| `/tmp` | tmpfs de 7,7 Gio, donc **en RAM**. Les fichiers intermédiaires ne doivent pas y aller. |

Au moment de l'audit [mesuré] : 10 Gio de RAM utilisés, 5,1 Gio disponibles, 8,3 Gio déjà dans le swap ZRAM. Mémoire que PyTorch XPU voyait libre pour le GPU : **2,47 Gio sur 13,86**. Charge système de 34 pour 22 threads, sur batterie, profil d'énergie « économie ».

Ce qui occupait la machine : 6 sessions Claude, une machine virtuelle QEMU (0,9 Gio en RAM et 3,2 Gio en swap), 13 conteneurs Docker, 57 processus PostgreSQL, Chrome, Godot. Ni `systemd-oomd` ni `earlyoom` ne sont actifs : en cas de saturation, c'est le noyau qui tue un processus, tardivement.

Conséquence : une reconstruction dense doit tourner seule, sur secteur, avec la VM et les conteneurs inutiles arrêtés.

### 2.3 Pile graphique et calcul [mesuré]

| Composant | Version | État |
|---|---|---|
| Mesa | 26.3.1 | OpenGL 4.6, Vulkan 1.4.363 |
| OpenCL | Intel NEO 26.40 (OpenCL 3.0) et rusticl | GPU visible par les deux |
| Level Zero | chargeur 1.34, pilote GPU 1.18 | présent |
| VA-API | pilote iHD 26.3.5 | présent |
| Runtime oneAPI | 2026.2 dans `/opt/intel/oneapi` (1 Gio) | SYCL, OpenMP, TBB. `sycl-ls` voit l'Arc par Level Zero et par OpenCL |
| Compilateur DPC++ (`icx`, `icpx`) | absent | inutile pour la version 1 |
| CUDA | absent | `torch.cuda.is_available()` renvoie False |

### 2.4 Tests réels effectués

**PyTorch XPU** (environnement existant `~/videcode/cambodia/.venv-ml`, torch 2.15.0+xpu, Python 3.12, lancé sans écrire de bytecode) :

| Test | CPU | XPU (Arc) |
|---|---|---|
| `torch.xpu.is_available()` | | True, 1 périphérique, « Intel(R) Arc(TM) Graphics » |
| Produit matriciel 2048², float32 | 391 ms | 8,1 ms |
| Produit matriciel 2048², float16 | | 10,4 ms |
| 3 convolutions 3×3 à 64 canaux, image 512² | 1 252 ms | 40 ms (31 ms en float16) |
| Cohérence CPU / XPU | | écart relatif 3 × 10⁻⁷ |

Réserve : les temps CPU ont été pris avec une charge de 34, sur batterie, en profil « économie ». Ils sont pessimistes. Le test prouve que XPU fonctionne et calcule juste ; il ne mesure pas l'écart réel CPU/GPU.

**Blender 5.3 sans interface** (`blender -b`, fichiers écrits dans le dossier temporaire de session) :

| Étape | Résultat |
|---|---|
| Maillage de 81 920 faces, décimation à 4 096 | OK, 5,8 s |
| Normales cohérentes et dépliage UV | OK, 0,2 s |
| Export GLB avec texture 1024² | OK, 0,9 s, 679 Kio |
| Aperçu EEVEE 512 px | OK, 44,7 s au premier lancement (construction du cache de shaders Vulkan) |
| Aperçu Cycles CPU, 32 échantillons | OK, 1,1 s |
| Aperçu Cycles oneAPI sur l'Arc, 32 échantillons | OK, 3,0 s chargement du noyau compris |

Sur une scène aussi petite, le CPU est plus rapide que le GPU. Le gain de l'Arc reste à mesurer sur la cuisson de textures (Phase 4).

**Godot 4.7.2 sans interface** : chargement du GLB ci-dessus par `GLTFDocument` en 52 ms, 1 maillage, 4 096 triangles, UV et normales présents, texture 1024² reconnue.

---

## 3. Logiciels

### 3.1 Déjà disponibles [mesuré]

| Domaine | Présent |
|---|---|
| Système | CachyOS, noyau 6.18.65-1-cachyos-lts, KDE Plasma sous Wayland, shell de connexion fish |
| Python | 3.14.10 (système), 3.12.11, 3.11.18 ; pip 26.2, pipx |
| Développement | git 2.56, git-lfs, cmake 4.5, gcc 16.2, clang 23, ninja, rust 1.92, node 26 |
| Docker | 29.10.1, pilote overlay2, racine `/var/lib/docker` |
| Blender | 5.3.0 (paquet Arch, Python 3.14, numpy, import/export glTF, OpenImageIO, USD, OpenVDB) ; Cycles voit le CPU et l'Arc en oneAPI |
| Godot | 4.7.2 stable dans `~/.local/opt/godot`, gabarits d'export 4.7.2 |
| Images | ffmpeg 9.1, exiftool, ImageMagick 7 (HEIC en lecture et écriture), libheif (`heif-convert`), libraw |
| Bibliothèques C++ | OpenCV 5.1.0, ceres-solver 2.2, boost 1.92, suitesparse, embree, OpenVDB |
| IA déjà sur disque | torch 2.15.0+xpu (Python 3.12) dans `~/videcode/cambodia/.venv-ml` ; OpenVINO 2024.6 dans `~/.venvs/openvino` ; poids SAM 2.1 small et Depth Anything V2 small dans le cache Hugging Face ; Ollama 0.32 avec 10 modèles |
| Mesure | nvtop, btop, sensors |

### 3.2 Absents [mesuré]

COLMAP, OpenMVS, Meshroom / AliceVision, MeshLab, Open3D, pymeshlab, trimesh, rembg, gltfpack, f3d, uv, conda, `intel_gpu_top`, GNU `time`. Aucun PyTorch au niveau système.

### 3.3 Disponibilité à l'installation [mesuré sur les index]

| Paquet | Dépôts officiels | AUR | PyPI (roues Linux x86_64) |
|---|---|---|---|
| COLMAP | non | `colmap` 4.2.0-4 | `pycolmap` 4.2.1, cp310 à cp314, 36 Mio, BSD-3 |
| OpenMVS | non | `openmvs` 2.4.0-3 | non |
| Open3D | non | `open3d` 0.19.0 | `open3d-cpu` 0.20.0 (≈ 100 Mio), `open3d-xpu` 0.20.0 (≈ 95 Mio), cp310 à cp314. La roue `open3d` de 382 Mio est la version CUDA : à éviter |
| MeshLab | non | `meshlab` 2025.07-2 | `pymeshlab` 2025.7, 102 Mio, GPL-3 |
| Meshroom | non | `meshroom` 2025.1.8-1 | non |
| Divers | `python-trimesh`, `f3d`, `uv`, `cgal`, `openvino`, `python-pytorch` | `meshoptimizer` | `pillow-heif` 1.9.0 (cp311 à cp315), `xatlas`, `trimesh`, `psutil` |

### 3.4 Environnements PyTorch déjà présents [mesuré]

| Environnement | Python | torch | Taille | Remarque |
|---|---|---|---|---|
| `~/videcode/cambodia/.venv-ml` | 3.12 | 2.15.0+xpu | 7,2 Gio | XPU validé par le test ci-dessus |
| `~/videcode/muz/vsm-studio/analyse/.venv` | 3.14 | 2.13.0+xpu | 11 Gio | contient aussi des bibliothèques NVIDIA inutilisables ici |
| `~/videcode/muz/detect/.venv` | 3.14 | 2.13.0 (build CUDA) | 5,4 Gio | bibliothèques NVIDIA inutilisables ici |
| `~/open-webui-venv` | 3.11 | 2.8.0 (build CUDA) | 9,2 Gio | bibliothèques NVIDIA inutilisables ici |

Simple constat : je ne propose de toucher à aucun de ces environnements. La version 1 de la Factory n'a pas besoin de PyTorch. Si un module d'IA est ajouté plus tard, la version retenue sera **2.15.0+xpu**, la seule validée.

---

## 4. Stockage

### 4.1 État [mesuré]

| Mesure | Valeur |
|---|---|
| Taille du système de fichiers | 954 Gio |
| Utilisé | 938 Gio (99 %) |
| Libre | 14 Gio, en baisse pendant l'audit |
| btrfs, données | 937,6 Gio alloués, 922,7 utilisés (98,4 %) |
| btrfs, métadonnées | 8 Gio alloués, 6,24 utilisés (78 %) |
| btrfs, espace non alloué | 1 Mio |
| Snapshots | aucun (snapper installé mais sans configuration) |

Le système de fichiers est entièrement alloué. Si les métadonnées se remplissent, btrfs refusera d'écrire alors qu'il reste de la place pour les données. C'est un risque pour toute la machine, indépendamment de ce projet.

### 4.2 Principaux consommateurs du dossier personnel [mesuré avec `du`, donc avant compression]

| Dossier | Taille | Nature |
|---|---|---|
| `~/videcode` | 205 Gio | dont `muz` 114, `android` 34, `angkor` 14, `cambodia` 13 |
| `~/Téléchargements` | 133 Gio | personnel |
| `~/.cache` | 79 Gio | caches (détail ci-dessous) |
| `~/piwigo` | 51 Gio | personnel |
| `~/Musique` | 44 Gio | personnel |
| `~/downloads` | 43 Gio | personnel |
| `~/vigie-vm` | 40 Gio | machine virtuelle |
| `~/cpc-power` | 32 Gio | personnel |
| `~/.local` | 26 Gio | dont Steam 14 |
| `~/Android`, `~/.android` | 26 et 19 Gio | SDK et émulateurs |
| Docker (`/var/lib/docker`) | ≈ 105 Go | 217 images (71 Go), 26 conteneurs (10,9 Go), 42 volumes (22,7 Go) |
| Cache pacman (`/var/cache/pacman/pkg`) | 43 Gio | 4 871 paquets |

### 4.3 Caches régénérables repérés (rien n'a été supprimé)

| Cache | Taille | Ce qu'on perd en le vidant | Commande (non exécutée) |
|---|---|---|---|
| Anciennes versions de paquets pacman | **34,1 Gio** récupérables en gardant une version [mesuré par simulation] | la possibilité de revenir à une version plus ancienne sans la retélécharger | `sudo paccache -rk1` |
| `~/.cache/yay/linux-mainline` | 32 Gio | l'arbre de compilation d'un noyau AUR | `rm -rf ~/.cache/yay/linux-mainline` |
| `~/.cache/yay/0ad-git` | 11 Gio | l'arbre de compilation de 0 A.D. | `rm -rf ~/.cache/yay/0ad-git` |
| `~/.cache/pip` | 14 Gio | il faudra retélécharger les roues lors d'une réinstallation | `pip cache purge` |
| `~/.cache/thumbnails` | 3,8 Gio | les vignettes sont recalculées | `rm -rf ~/.cache/thumbnails/*` |
| Images Docker orphelines | 149 images ; Docker estime 17,6 Go récupérables sur les images | des couches à reconstruire | `docker image prune` (orphelines uniquement) |

Je déconseille de toucher aux volumes Docker et aux conteneurs arrêtés sans les avoir examinés un par un : ils peuvent contenir des données.

### 4.4 Besoin du projet (estimations, à mesurer en Phase 3 et 4)

| Poste | Estimation |
|---|---|
| Environnement Python de la version 1 | 0,4 à 0,6 Gio |
| OpenMVS (conteneur ou compilation) | 1 à 2 Gio |
| Espace de travail par objet, 20 photos de 12 Mpx | 2 à 6 Gio, purgeable après validation |
| Bibliothèque d'objets finis | quelques dizaines de Mio par objet |
| Module d'IA optionnel (torch XPU et poids) | 8 à 15 Gio, hors version 1 |

Pour travailler sans risque il faut **au moins 30 à 40 Gio libres** sur le NVMe.

### 4.5 Stratégie recommandée

1. Libérer d'abord les caches régénérables les plus gros : cache pacman (34 Gio) et arbres de compilation yay (43 Gio). Cela redonne environ 77 Gio sans toucher à un seul fichier personnel.
2. Garder l'espace de travail actif sur le NVMe : la reconstruction dense fait beaucoup d'entrées-sorties.
3. Mettre sur disque externe ce qui est volumineux et peu sollicité : archives de photos, modèles haute résolution, futurs poids de modèles. Format ext4 ou btrfs (pas exFAT ni NTFS : liens symboliques, droits et débit). Un SSD USB 3 est préférable à un disque à plateaux.
4. Tous les chemins lourds (`workspace`, `library`, `models`) seront configurables dans `config/settings.yaml`, et chaque commande vérifiera l'espace libre avant de démarrer.

---

## 5. Photogrammétrie sans CUDA

Sources documentaires, rien n'a été exécuté. Les points marqués « à vérifier » le seront à l'installation.

### 5.1 COLMAP 4.2 et pycolmap [doc]

| Étape | CUDA obligatoire ? | Sur CPU ? |
|---|---|---|
| Extraction SIFT et appariement | non | oui, sans écran |
| Reconstruction incrémentale, hiérarchique et globale (GLOMAP intégré depuis 4.0) | non | oui |
| Correction de distorsion, fusion stéréo, maillage de Poisson, simplification | non | oui, mais la fusion a besoin des cartes de profondeur de l'étape suivante |
| **Stéréo dense (`patch_match_stereo`)** | **oui : CUDA ou AMD HIP** | **non. Aucune voie OpenCL, SYCL ou Vulkan** |

- La roue PyPI `pycolmap` est une version CPU. À vérifier : elle semble compilée sans ONNX (donc sans ALIKED / LightGlue intégrés) et sans CGAL (donc sans maillage de Delaunay).
- Le paquet AUR `colmap` active CUDA par défaut et tire Qt5, CGAL et OpenImageIO : lourd et inutile ici.
- L'image Docker officielle de COLMAP est une image CUDA de 3,4 Go : inutile ici.
- Licence BSD-3 : usage commercial permis.

### 5.2 OpenMVS 2.4.0 [doc]

| Module | CUDA | CPU |
|---|---|---|
| `DensifyPointCloud` | optionnel | oui |
| `ReconstructMesh`, `RefineMesh`, `TextureMesh` | aucune exigence documentée | oui (à confirmer par test) |
| `InterfaceCOLMAP` | non | lit les fichiers `sparse/` de COLMAP ; compatibilité avec COLMAP 4.x probable mais non testée |

- Réglages de mémoire : `--resolution-level`, `--max-resolution`, `--number-views`, `--max-threads`, `--sub-scene-memory`.
- Temps et mémoire pour 20 images de 12 Mpx : **aucun chiffre fiable n'existe**. La seule référence publiée date de 2016 (209 images de 16 Mpx : 3 h 21 et 24 Go). À mesurer en Phase 4.
- Licence AGPL-3.0. Les maillages produits ne sont pas couverts par la licence et peuvent être vendus. L'obligation de fournir les sources ne joue que si l'on distribue le programme ou si on l'offre modifié en service réseau. La Factory l'appellera comme un programme séparé, en ligne de commande.

Voies d'installation :

| Voie | Pour | Contre |
|---|---|---|
| **A. Binaire officiel Ubuntu (zip de 158 Mio) dans un conteneur Ubuntu 24.04** | rapide, isolé, aucune dépendance système | à vérifier : binaire CPU ? dépendances à l'exécution ? |
| **B. Compilation dans un conteneur à partir d'un Dockerfile gardé dans le projet** | reproductible, isolé du rythme des mises à jour d'Arch, limites de mémoire et de CPU par Docker | image de 1 à 1,5 Gio, compilation à faire une fois |
| C. Paquet AUR `openmvs` | binaire natif | lance `vcpkg` et un téléchargement pendant la préparation ; compatibilité avec OpenCV 5.1 non vérifiée ; chaque mise à jour de Boost, CGAL ou OpenCV peut casser le binaire ; demande sudo |

Recommandation : essayer A, passer à B si le binaire ne tourne pas. C en dernier recours. C'est un cas où Docker apporte une vraie valeur : il protège une pile C++ fragile contre une distribution en mise à jour continue.

### 5.3 Solutions écartées [doc]

| Solution | Raison |
|---|---|
| Stéréo dense de COLMAP | CUDA ou AMD uniquement |
| Meshroom / AliceVision 2025.1 | l'étape de cartes de profondeur exige CUDA. Le mode « brouillon » sur CPU donne une qualité faible. Une version SYCL est fusionnée en développement mais non publiée et non testée sur Intel |
| Gaussian splatting (2DGS, SuGaR, gsplat) | rastériseurs CUDA ; licences de recherche pour certains |
| Brush (WebGPU) | fonctionnerait peut-être sur l'Arc, mais ne produit pas de maillage |
| DUSt3R, MASt3R, Pi3, VGGT-1B, SuperPoint | licences non commerciales |

### 5.4 Pistes pour les jeux de photos trop clairsemés [doc, non testé]

À étudier après la version 1, sur PyTorch XPU :

| Outil | Licence | Poids | Rôle |
|---|---|---|---|
| ALIKED ou DISK avec LightGlue | BSD-3 / Apache-2.0 | petits | appariement robuste aux grands écarts d'angle, injecté dans la base COLMAP |
| Depth Anything 3 Base | Apache-2.0 | 542 Mo | poses et profondeurs à partir de vues non calibrées |
| MapAnything (poids Apache) | Apache-2.0 | 4,9 Go | poses et cartes de points, export COLMAP |

Aucun retour d'expérience sur Intel Arc n'a été trouvé pour ces trois outils.

### 5.5 Combien de photos, et comment [doc]

- Chaque point de la surface doit être vu dans au moins 3 images ; il faut 60 à 80 % de recouvrement entre deux prises voisines.
- **5 à 10 photos** : des pas de 36 à 72° dépassent ce que SIFT sait apparier. L'alignement se scinde ou ne retient qu'une partie des images, et la reconstruction dense laisse des trous.
- **20 photos** : un tour complet à pas de 18° environ, à hauteur constante (20 à 30° au-dessus de l'horizontale). Le dessus et le dessous manqueront.
- **Objet complet** : 2 ou 3 tours, soit 50 à 100 photos.
- Conditions : lumière diffuse, pas de zoom, objet occupant 60 à 80 % du cadre, sol texturé. Les surfaces brillantes ou transparentes (carrosserie, vitres) échouent quelle que soit la quantité de photos.
- Piste pratique : une vidéo de 30 à 60 secondes en tournant autour de l'objet, dont on extrait les images nettes avec ffmpeg (déjà installé). C'est le moyen le plus simple d'obtenir 60 à 150 vues.

---

## 6. Image-to-3D génératif

Sources documentaires, rien n'a été installé ni exécuté.

**Verdict : aucune source ne montre un modèle Image-to-3D tournant sur un GPU intégré Meteor Lake avec 16 Go.** Deux modèles anciens sont plausibles sur CPU seul. Un seul modèle récent a de vrais essais sur GPU Intel, mais sa consommation de mémoire ne laisse aucune marge ici. La règle du cahier des charges s'applique donc : **rien n'est installé** tant qu'un essai réel n'a pas été fait, et cet essai attendra que le disque le permette.

### 6.1 Comparatif [doc]

| Modèle | Licence (usage commercial) | Téléchargement | Mémoire minimale rapportée | Blocage hors CUDA | Preuve sur CPU | Preuve sur GPU Intel | Plusieurs vues | Verdict ici |
|---|---|---|---|---|---|---|---|---|
| TripoSR | MIT, code et poids (oui) | 1,68 Go | ≈ 6 Go | aucun blocage dur ; `torchmcubes` à compiler | repli CPU prévu ; 3,9 s puis 9,9 s d'extraction, processeur non précisé | une contribution non fusionnée ajoute `--device xpu`, testée sur une carte Arc Pro B70 dédiée seulement | non | faisable sur CPU ; qualité la plus faible |
| Stable Fast 3D (SF3D) | Stability Community : gratuit sous 1 M$ de chiffre d'affaires annuel ; obligation d'inscription : sources contradictoires. Poids sous accès contrôlé | 4,02 Go | ≈ 6 Go | aucun : les deux extensions C++ se compilent sans CUDA | mode CPU officiel ; « environ 30 secondes » selon le mainteneur, matériel non précisé | aucune | non | faisable sur CPU ; portage XPU à écrire |
| SPAR3D | comme SF3D | 7,33 Go | 7 à 10,5 Go | comme SF3D | « vraiment lent », sans chiffre | aucune | non | n'apporte rien de plus que SF3D ici |
| Hunyuan3D-2mini et 2mv, forme seule | licence Tencent : usage commercial non interdit, mais licence **inapplicable dans l'UE, au Royaume-Uni et en Corée du Sud** | 3,8 à 4,9 Go | 6 Go | forme : aucun ; texture : rastériseur compilé avec le compilateur CUDA | « très long », sans chiffre | un seul essai trouvé, en échec | oui (2mv, forme seule) | pas de texture ; portage à faire |
| Hunyuan3D-2.1 | comme ci-dessus | 7,4 Go | 10 Go pour la forme, 21 Go pour la texture | rastériseur CUDA | aucune | aucune | non | infaisable |
| TRELLIS.2 par `trellis.cpp` (Vulkan, sans Python) | MIT ; modèle auxiliaire DINOv3 sous licence Meta | 6,55 Go en quantification q4 | 5,6 Go à la résolution 512 ; 8,9 Gio à 1024 | aucun | résolution 1024 en 2 h 30 sur 20 cœurs | Arc B580 dédiée : 148 s à 512 ; un GPU intégré Intel : environ 5 h à 1024 ; un UHD 630 : blocage du GPU | oui | faisable avec risque (pilote, durée) |
| TRELLIS.2 par ComfyUI sur XPU | ComfyUI GPL-3 (outil) ; poids MIT | ≈ 9 Go | **13,9 à 14,8 Go de mémoire GPU** | aucun | aucune | préréglage Intel AI Playground : 25 à 28 minutes sur un GPU intégré Arc B390 ; un bug de valeurs NaN est corrigé dans torch 2.15.0 | oui (variante Pixal3D) | mémoire sans marge sur 16 Go partagés |
| TRELLIS v1, TripoSG, ReLi3D, SAM 3D Objects, InstantMesh, CRM, LGM, Unique3D, Direct3D-S2, Step1X-3D, Hi3DGen | diverses | | 8 à 32 Go | spconv, kaolin, nvdiffrast, tiny-cuda-nn, rastériseurs CUDA | | | | infaisables ici |

### 6.2 Limites de PyTorch XPU sur ce type de GPU [doc]

- La documentation de PyTorch 2.15 ne cite Meteor Lake-H que pour Windows 11 et Ubuntu. CachyOS n'est pas une plateforme annoncée, même si XPU y fonctionne ici [mesuré].
- Échec reproduit à exactement 4 Gio par allocation sur un 155H. Une variable d'environnement de contournement circule sous deux orthographes ; elle n'est confirmée par aucune source officielle.
- La mémoire XPU est la RAM du système. Son épuisement se traduit par une simple erreur `UR_RESULT_ERROR_OUT_OF_RESOURCES`.
- Un repli automatique sur CPU pour les opérateurs manquants n'est documenté nulle part.

### 6.3 Fidélité

SF3D, SPAR3D, TripoSR et Hunyuan3D-2mini partent d'une seule image et **inventent les faces non vues**. Les variantes à plusieurs vues améliorent l'arrière au prix de l'avant (mesure publiée par `trellis.cpp` : erreur de la vue arrière de 36,4 à 19,8, mais recouvrement de la vue avant de 0,94 à 0,85) et peuvent changer la pose de l'objet. Aucun de ces modèles ne produit une géométrie mesurée : la photogrammétrie reste la référence, le génératif un complément.

### 6.4 Candidats à un essai réel, plus tard et dans cet ordre

| Rang | Candidat | À vérifier d'abord | Disque |
|---|---|---|---|
| 1 | SF3D sur CPU : la sortie la plus proche du besoin (maillage léger, UV, texture, valeurs de rugosité et de métal) | la compilation des deux extensions C++ avec GCC 16 et torch 2.15 ; la position de licence | 5 à 6 Go |
| 2 | TripoSR sur CPU : licence MIT, le plus petit | la compilation de `torchmcubes` ; ses dépendances anciennes | ≈ 2,5 Go |
| 3 | TRELLIS.2 par `trellis.cpp`, Vulkan, q4, résolution 512 : seul candidat de qualité actuelle, accepte plusieurs vues | qu'un passage à 512 se termine sur ce pilote Vulkan sans perte du périphérique, avec un pic de RAM nettement sous 16 Go | 6,55 Go |

La version 1 ne dépend pas de cette fonction : l'architecture prévoit une interface commune de moteur de reconstruction, et un moteur génératif s'y branchera sans réécrire le reste.

---

## 7. Intégration Godot : ce qui existe réellement

### 7.1 Cartographie [lu]

| Élément | Emplacement | Nature |
|---|---|---|
| Éditeur de circuits | `~/videcode/www/stefan-cambodia.github.io/tools/circuit-editor/` (dépôt `stefan-cambodia.github.io`) ; copie installée dans `~/.local/share/editeur-circuits/` | **page web** (HTML et JavaScript), ouverte dans Chrome en mode application. Ce n'est pas un projet Godot |
| Bibliothèque d'objets de l'éditeur | `objects-library.js` à côté de la page | fichier **généré** : liste des objets et atlas de vignettes WebP. « Ne pas modifier à la main » |
| Générateur de la bibliothèque | `tools/object_library.gd` du jeu 3D Buggy | script Godot, a besoin d'un écran, environ 40 secondes |
| Jeu de référence | `~/videcode/android/buggyboy` (dépôt `3d-buggy`, branche `main`), Godot 4.7, rendu Mobile, cible Android et PC | contient tout le système d'objets posés |
| Jeu dérivé | `~/videcode/android/cambo-rally` (dépôt `cambo-rally`, Cambodia Rally) | d'après la documentation de ChantreaAssetLab, la pose d'objets n'y est pas encore câblée de bout en bout ; `object_library.gd` n'existe que dans les copies de `buggyboy` [mesuré] |
| Format des circuits | `.cambotrack.json` version 1 (`FORMAT.md`, `cambotrack.schema.json`) | champ `objects` : `[sorte, x, z, cap, taille]`, 2 000 objets au plus |
| Médiathèque partagée | `~/videcode/phlov-footage/geomedia/` | une fiche JSON par photo, identifiant = 16 premiers chiffres hexadécimaux du SHA-256. Dépôt privé : ne jamais rien en publier |
| Demandes d'amélioration | `geomedia/requests/<id>.json`, lues par `tools/model_requests.py` | l'éditeur y dépose « améliorer cet objet » avec des photos |
| ChantreaAssetLab | `~/open-webui-venv/audioengine/ChantreaAssetLab` (créé le 2026-12-02, 664 Kio, hors git) | squelette d'un atelier voisin : photo → fiche JSON → générateurs procéduraux |

Photos de la médiathèque [mesuré, métadonnées seulement] : 33 HEIC et 4 JPEG, toutes en 4000 × 3000 (12 Mpx), Samsung Galaxy A56.

### 7.2 Comment un objet entre aujourd'hui dans la bibliothèque [lu]

1. Un module GDScript décrit l'objet en code : `kinds()` donne ses identifiants, `build(kind)` renvoie `{mesh, lod, shadow, range, lod_at}` (un `ArrayMesh`, un maillage lointain, la portée d'affichage). Origine au sol au centre de l'emprise, +Y vers le haut, +Z la face avant.
2. Le module est inscrit dans `PropFactory._MODULES` (petits objets, dessinés par MultiMesh) ou dans `StructureFactory` (constructions, un nœud chacune).
3. `CustomObjects.catalogue()` en déduit la liste des objets posables : `[sorte, famille, groupe]`.
4. `tools/object_library.gd` rend une vignette par objet et écrit `objects-library.js`. Chaque ligne porte : `id`, `f` (famille), `g` (groupe), `n` (nom français), `w`, `d`, `h` (dimensions), `cx`, `cz`, `t` (case de l'atlas), et selon le cas `afloat`, `foot` (emprise), `ph` (photo d'origine : nom, fiche de la médiathèque, date).
5. Le fichier est copié dans le dépôt du site, puis `editeur-circuits.sh --install` met à jour la copie installée.
6. Un objet « d'après photo » est déclaré dans `FROM_PHOTO` ; l'éditeur le range dans la famille « D'après photo ». Un seul existe : la statue équestre de Kampot, modélisée à la main en 787 lignes de GDScript.
7. Dans le jeu, une sorte inconnue est simplement ignorée : un circuit n'est jamais refusé pour cela.

### 7.3 Écarts avec un objet scanné [lu et mesuré]

| Point | Jeu aujourd'hui | Sortie brute de photogrammétrie |
|---|---|---|
| Source de la géométrie | code GDScript, 0 fichier GLB, OBJ ou .blend dans le dépôt | maillage importé |
| Chargement de GLB | aucun dans le code | nécessaire |
| Matériaux | matériaux PBR partagés (`Mats`, `PhotoMats`), pas de texture propre à un objet | une texture propre par objet, donc un appel de dessin et de la mémoire en plus par objet |
| Budget de triangles | un arbre : 520 triangles au plus ; sa version lointaine : 70 au plus | des centaines de milliers à des millions |
| Cible | téléphones Android, rendu Mobile | |
| Poids des textures du jeu | 39 Mio pour tout le jeu | une seule texture 4K non compressée pèse davantage |
| Collisions | capsules `[ax, az, bx, bz, rayon, hauteur]` | à dériver de l'emprise |

Le modèle « jeu » devra donc être très réduit : ordre de grandeur de 1 000 à 5 000 triangles, texture de 512 ou 1024 pixels, version lointaine de quelques centaines de triangles. Les budgets exacts seront fixés en Phase 2 avec les outils de mesure du jeu (`tools/gfx_bench.py`).

### 7.4 Contrat d'intégration proposé (rien n'est modifié à ce stade)

Deux niveaux, pour ne pas lier la Factory à un seul jeu :

**Niveau 1 : bibliothèque générique** (dans la Factory, utilisable par tout projet Godot 4)

```
library/objects/<id>/
    model_high.glb      modèle haute résolution, conservé
    model_game.glb      modèle optimisé
    preview.png         miniature
    metadata.json       identifiant, nom, catégorie, dimensions réelles, triangles,
                        textures, collisions, photos d'origine (fiches geomedia),
                        moteur et paramètres de reconstruction, version, dates
library/index.json      catalogue de tous les objets
```

**Niveau 2 : adaptateur « 3D Buggy / éditeur de circuits »** (`exporters/godot/`), additif :

1. Un nouveau module dans le jeu, par exemple `src/art/props/scanned_props.gd`, qui respecte le contrat existant (`kinds()` et `build(kind)`) et lit des maillages préparés à partir des GLB de la Factory.
2. Son inscription dans `PropFactory._MODULES`, un libellé de groupe dans `tools/object_library.gd` (« Objets scannés ») et une entrée `FROM_PHOTO` par objet.
3. La commande `chantrea-3d publish` copie le modèle et son manifeste dans le jeu, relance `tools/object_library.gd`, copie `objects-library.js` dans le dépôt du site et relance `editeur-circuits.sh --install`.
4. Le tout sur une branche git dédiée, avec les tests existants du jeu (`tests/run_tests.gd`, `test_custom_objects`) avant toute fusion. Aucun objet existant n'est remplacé.

Points à décider en Phase 2 : accepter ou non des fichiers binaires dans le dépôt du jeu (il n'en contient aucun aujourd'hui) ; budgets de triangles et de textures ; jeu cible en premier.

### 7.5 ChantreaAssetLab

Ce projet d'hier vise le même but par une autre méthode (analyse par IA puis générateurs procéduraux) et prévoit son propre registre SQLite. Pour éviter deux bibliothèques concurrentes, je recommande : la Factory reste indépendante, comme demandé ; la seule liste qui fait foi pour l'éditeur reste celle du jeu (`CustomObjects.catalogue()`) ; les deux ateliers y publient par le même adaptateur.

---

## 8. Incompatibilités et risques

| # | Constat | Gravité | Réponse |
|---|---|---|---|
| 1 | Disque plein à 99 %, btrfs entièrement alloué | bloquant | libérer des caches ou ajouter un disque avant toute installation |
| 2 | 16 Go partagés entre CPU et GPU, déjà occupés aux deux tiers et 8 Gio en swap au repos | fort | traitement séquentiel, plafonds de mémoire, arrêt des charges voisines pendant une reconstruction |
| 3 | Pas de CUDA : stéréo dense de COLMAP et Meshroom inutilisables | structurel | OpenMVS sur CPU |
| 4 | 5 à 20 photos : insuffisant pour un objet complet | fort | rapport d'analyse explicite, guide de prise de vue, entrée vidéo |
| 5 | `/tmp` est en RAM | moyen | espace de travail sur disque, jamais dans `/tmp` |
| 6 | Allocation GPU limitée à 4 Gio d'un bloc | moyen | ne concerne que les futurs modules d'IA |
| 7 | Sur batterie en profil « économie » lors de l'audit | moyen | vérifier secteur et profil avant un traitement lourd, et prévenir sans rien changer |
| 8 | L'éditeur n'est pas un projet Godot ; le jeu n'a aucun chemin d'import de GLB | structurel | module additif dans le jeu (section 7.4) |
| 9 | Budgets Android très serrés face à la photogrammétrie | fort | réduction forte et cuisson des textures dans Blender |
| 10 | OpenMVS absent des dépôts, compatibilité OpenCV 5.1 inconnue | moyen | conteneur |
| 11 | Python système 3.14 en mise à jour continue | faible | versions figées dans `requirements/`, environnement reconstruit à chaque changement de version mineure |
| 12 | Recouvrement de but avec ChantreaAssetLab | organisation | section 7.5 |
| 13 | Outils de mesure absents (`time`, `intel_gpu_top`) | faible | mesure par psutil et par `/proc/<pid>/fdinfo`, sans sudo |

---

## 9. Architecture recommandée pour la version 1

```
photos (HEIC, JPEG)
   │
   ▼  A. import / analyse        Python : Pillow, pillow-heif, OpenCV, exiftool
   │     formats, dimensions, EXIF, doublons, flou, exposition, rapport de qualité
   ▼  B. préparation             conversion sans déformation, originaux conservés,
   │                             réduction de taille facultative, masques facultatifs
   ▼  C. reconstruction          interface commune « moteur de reconstruction »
   │     ├─ moteur par défaut :  pycolmap (SIFT et alignement sur CPU)
   │     │                       → OpenMVS (dense, maillage, affinage, texture, CPU)
   │     └─ moteur génératif :   emplacement prévu, non installé
   ▼  D. optimisation            Blender 5.3 sans interface : nettoyage, normales,
   │                             mise à l'échelle, origine au sol, décimation, UV,
   │                             cuisson des textures (Cycles, Arc ou CPU), LOD, collisions
   ▼  E. export                  model_high.glb, model_game.glb, preview.png, metadata.json
   ▼  F. publication             library/index.json, puis adaptateur Godot
```

| Choix | Raison |
|---|---|
| Python 3.14 dans un environnement virtuel du projet | c'est la version de Blender : les scripts Blender pourront importer le code de la Factory. Toutes les dépendances de la version 1 ont une roue cp314 [mesuré] |
| Pas de PyTorch dans la version 1 | inutile pour la photogrammétrie ; évite 7 Gio et une version de plus |
| `venv` et `pip` standard, versions figées | aucun paquet système à ajouter, aucun sudo |
| OpenMVS en conteneur | isolement et plafonds de ressources |
| Blender comme outil de finition | déjà installé, validé sans interface, GPU Arc reconnu |
| Reprise sur interruption | chaque étape écrit son état et ses résultats dans le dossier de l'objet ; une étape terminée n'est pas refaite |
| Garde-fous | avant chaque étape : espace disque, mémoire disponible, alimentation ; un seul traitement lourd à la fois (verrou) |
| Interface | ligne de commande `chantrea-3d` : `import`, `analyze`, `reconstruct`, `optimize`, `export`, `publish`, plus `status` et `doctor` |

---

## 10. Plan d'installation progressif

Chaque étape attend un accord explicite. Les tailles sont des estimations à mesurer.

| Étape | Contenu | Taille | sudo |
|---|---|---|---|
| 0 | Décision de stockage : libérer des caches, brancher un disque, ou les deux | libère 34 à 77 Gio | oui pour le cache pacman |
| 1 | Squelette du projet, dépôt git local, journal | < 1 Mio | non |
| 2 | Environnement Python et dépendances de la version 1 | 0,4 à 0,6 Gio | non |
| 3 | Étapes A et B (import, analyse, préparation) avec leurs tests | 0 | non |
| 4 | Alignement avec pycolmap sur un vrai jeu de photos | espace de travail | non |
| 5 | OpenMVS en conteneur, voie A puis B si nécessaire | 1 à 2 Gio | non |
| 6 | Scripts Blender (optimisation, export, miniature) | 0 | non |
| 7 | Mesures de la Phase 4 : temps, mémoire, CPU, GPU, espace, qualité | espace de travail | non |
| 8 | Adaptateur Godot sur une branche dédiée du jeu | quelques Mio | non |
| plus tard | Module d'IA (segmentation, appariement appris, Image-to-3D) | 8 à 15 Gio | non |

## 11. Commandes prévues

Aucune n'a été exécutée.

```sh
# Étape 0 — au choix, après accord
sudo paccache -rk1                              # 34,1 Gio, garde la dernière version de chaque paquet
rm -rf ~/.cache/yay/linux-mainline              # 32 Gio, arbre de compilation
rm -rf ~/.cache/yay/0ad-git                     # 11 Gio, arbre de compilation
pip cache purge                                 # 14 Gio
docker image prune                              # images orphelines uniquement

# Étape 1 — squelette
cd ~/videcode/3dfactory/chantrea-3d-factory
git init
mkdir -p config requirements input/objects processing/{image_analysis,segmentation,photogrammetry,image_to_3d,reconstruction,optimization} \
         blender/{scripts,templates} exporters/{gltf,godot} library/{objects,categories} previews logs tests tools

# Étape 2 — environnement Python
python3.14 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install pycolmap==4.2.1 opencv-python-headless numpy pillow pillow-heif psutil pyyaml trimesh
.venv/bin/pip freeze > requirements/lock.txt

# Étape 5 — OpenMVS, voie A
docker pull ubuntu:24.04
#   téléchargement du zip officiel OpenMVS 2.4.0 (158 Mio) dans tools/docker/openmvs/
docker build -t chantrea-openmvs:2.4.0 tools/docker/openmvs
docker run --rm --memory=10g --cpus=16 -v "$PWD/workspace:/work" chantrea-openmvs:2.4.0 DensifyPointCloud --help

# Vérifications sans installation, à chaque étape
df -h ~ ; free -h ; .venv/bin/python -m pytest tests
```

## 12. Décisions attendues

1. **Stockage** : quels caches puis-je vider, et un disque externe sera-t-il branché ?
2. **OpenMVS** : accord pour la voie conteneur (A puis B) ?
3. **Jeu cible** : 3D Buggy d'abord (c'est lui qui génère la bibliothèque de l'éditeur), Cambodia Rally ensuite ?
4. **ChantreaAssetLab** : la Factory reste-t-elle bien indépendante, avec le jeu comme seule liste de référence ?
5. **Jeu de test** : quel objet réel photographier pour la Phase 4 ? Idéalement 20 à 40 photos d'un objet mat, en un tour complet.

### Réponses reçues le 2026-12-03

| # | Réponse |
|---|---|
| 1 | Le disque externe est branché ; les données de travail vont dans un dossier à sa racine. Rien n'a été dit sur les caches : aucun n'est vidé. |
| 2 | Pas de réponse : OpenMVS reste à valider avant installation. |
| 3 | 3D Buggy et Cambodia Rally, et peut-être d'autres jeux plus tard. D'où une bibliothèque générique et un adaptateur par jeu. |
| 4 | Pas de réponse explicite : la Factory reste indépendante par défaut. |
| 5 | Pas encore décidé. |

Constat fait en créant le dossier : le disque externe est un disque dur USB en **exFAT** (613 Gio libres, 100 Mo/s mesurés). Ce format n'a ni liens symboliques ni droits Unix. Les données y vont sans difficulté ; l'environnement Python et le code restent sur le disque interne.
