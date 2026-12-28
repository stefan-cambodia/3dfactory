# Chantrea 3D Factory

Atelier local qui transforme des photos d'objets réels en modèles 3D texturés, optimisés et utilisables dans Godot. Photogrammétrie sur CPU, finition dans Blender, sans CUDA.

## État

Au 2026-12-04 : la commande `chantrea-3d` enchaîne import, analyse des photos, reconstruction, finition Blender, export et publication dans la bibliothèque. **Validée de bout en bout sur un jeu d'images de synthèse**, modèles chargés par Godot 4.7.2. Premières vraies photos reçues le 4 décembre, mais d'un parc et non d'un seul objet : pas encore de modèle mesuré sur un objet réel. Une interface graphique locale reprend toute la chaîne (`./chantrea-3d-gui`).

```
./chantrea-3d doctor                                  # outils, disques, mémoire, alimentation
./chantrea-3d import ~/photos/objet001                # copie les photos ; les originaux ne sont pas touchés
./chantrea-3d import ~/videos/tour.mp4 --frames 80    # ou un tour filmé : garde les 80 images les plus nettes
./chantrea-3d import ~/Téléchargements/lot.zip        # ou une archive .zip de photos
./chantrea-3d analyze objet001                        # flou, exposition, doublons, cohérence du lot
./chantrea-3d reconstruct objet001                    # alignement, maillage, détourage du sol, texture
./chantrea-3d reconstruct objet001 --align-only       # seulement dire quelles photos se raccordent
./chantrea-3d optimize objet001 --height 0.35         # finition ; hauteur réelle en mètres (ou --longest)
./chantrea-3d crop objet001 --remove 1.5,0,-1,4.5,3,1  # découpe par boîte (repère du modèle fini), à la finition suivante
./chantrea-3d export objet001 --name "Lampe bleue"    # contrôle Godot et metadata.json
./chantrea-3d publish objet001 --category mobilier    # ajout à la bibliothèque et au catalogue
./chantrea-3d run ~/photos/objet001 --height 0.35     # tout d'un coup, jusqu'à l'export
./chantrea-3d model ~/blender/fontaine.blend          # un modèle déjà fait (.blend .glb .gltf .obj .fbx .ply .stl .usd)
./chantrea-3d publish workspace/importes/fontaine     # publier un modèle importé ou généré, par son dossier
./chantrea-3d scale workspace/generatif/statue --height 4   # taille réelle d'un modèle généré (donnée, pas mesurée)
./chantrea-3d variant workspace/generatif/statue ~/blender/statue-socle.blend --note "socle ajouté"   # retouche gardée comme variante
./chantrea-3d recipe scooter                          # recette de pièces simples pour 3D Buggy
./chantrea-3d locate rdpoint --osm                   # position : GPS des photos, recalée sur OpenStreetMap (extrait local, sinon Overpass)
./chantrea-3d locate workspace/generatif/statue      # modèle généré : GPS des photos dont il est tiré
./chantrea-3d locate workspace/importes/fontaine --photos ~/photos/lieu   # modèle importé : GPS de photos du lieu
./chantrea-3d send scooter                            # recette et position vers l'éditeur de circuits (boîte de dépôt)
./chantrea-3d scout                                   # monuments et ronds-points qu'OpenStreetMap connaît le long des trajets (sans réseau)
./chantrea-3d frame GX010043.MP4 --at 246.7           # une image 4K d'une vidéo, redressée si GoPro
./chantrea-3d situate rdpoint photo_scooter.heic      # situer une photo dans la reconstruction (mesure sans perspective)
./chantrea-3d status                                  # où en est chaque objet
```

### Interface graphique

```
./chantrea-3d-gui           # ouvre l'interface dans une fenêtre à part (Chrome en mode application)
./chantrea-3d-gui --stop    # arrête le petit serveur local ; un calcul en cours va jusqu'au bout
./chantrea-3d-gui --install # ajoute « Chantrea 3D Factory » au menu des applications (--uninstall pour le retirer)
```

La même chaîne, à la souris : choisir des photos ou une vidéo dans un sélecteur de fichiers, voir chaque photo avec son flou et son groupe d'alignement, lancer les étapes une à une avec leurs options, suivre la sortie du calcul en direct et l'arrêter, tourner autour du modèle obtenu en 3D. Elle montre aussi les modèles générés par IA (marqués « non mesuré »), les modèles importés et la bibliothèque.

Elle fait toute la chaîne sans terminal :
- **entrées** : des photos, une vidéo ou une archive .zip (« Nouvel objet… ») ; une ou deux photos pour l'IA (« Générer… ») ; un fichier 3D déjà fait, Blender ou autre (« Ouvrir un fichier 3D… ») ;
- **sorties** : « Ouvrir dans Blender » sur chaque modèle fini, y compris dans la bibliothèque ; « Publier dans la bibliothèque » pour tout modèle que Godot charge ; « Recette pour 3D Buggy ». Pour Cambodia Rally, l'adaptateur reste à écrire ;
- **aller-retour avec Blender** : ouvrir le fichier d'origine d'un modèle importé, le retoucher, l'enregistrer, puis « Réimporter le fichier d'origine » ;
- **modèle généré** : « Taille réelle » lui donne sa hauteur ou sa plus grande dimension, et le met en mètres ; « Garder une retouche comme variante… » fait d'un fichier retouché dans Blender (un socle ajouté, une pièce retirée) un modèle à part, avec son aperçu et sa version jeu ;
- **repérage** : l'onglet « Repérage » liste ce qu'OpenStreetMap connaît le long des trajets (monuments, statues, œuvres, fontaines, ronds-points, lieux de culte), dit ce qui est déjà modélisé et se refait d'un bouton ; la carte est lue dans un extrait gardé sur la machine, aucun trajet n'est envoyé ;
- **du repérage à l'image** : pour un élément qu'une balade filmée passe devant, la fiche montre l'image à cet instant et ouvre la vidéo à cet endroit (calculé d'après le trajet, juste à quelques secondes près) ;
- **position sur la Terre** : tirée du GPS des photos d'origine (une seule position par objet, à 5 à 16 m près avec un téléphone), recalée à la demande sur OpenStreetMap (centre d'un rond-point, monument, statue, œuvre, fontaine), ou saisie. Avec un extrait local (`osm.extract`), le recalage et la recherche de la ville se font sur place, sans réseau ; « Chercher en ligne (Overpass) » reste là pour des données du jour ; elle suit le modèle dans la bibliothèque, pour tout jeu ou projet. Un modèle généré reçoit celle de ses photos sources (à ±15 m : c'est la position du photographe, pas un tour de l'objet) ; un modèle importé ou construit, celle de photos du lieu (`locate --photos`) ;
- **vidéos GoPro** : l'objectif « Wide » est redressé d'après le polynôme enregistré dans chaque vidéo, dans « Image d'une vidéo… » comme à l'import d'un tour filmé, et le bas de l'image (guidon, mains) peut être coupé pour une caméra portée sur la poitrine ;
- **mesurer sans perspective** : une photo isolée est située dans la reconstruction ; il suffit d'y cliquer le pied et le sommet d'un objet de taille connue, posé n'importe où sur le sol, pour connaître l'échelle ;
- **mesurer** : règle dans la vue 3D, ou mesure sur une photo d'après un objet de taille connue (le scooter du catalogue), avec la moyenne de plusieurs mesures, pour donner l'échelle à la finition ; voir `docs/GUIDE_PRISE_DE_VUE.md` ;
- **coût en batterie** : chaque reconstruction, finition ou génération note dans son rapport l'énergie de la batterie au début et à la fin (en wattheures, `processing/power_cost.py`), qu'elle soit lancée par l'interface ou par la commande ; la durée et le coût annoncés avant une reconstruction viennent des reconstructions complètes déjà faites ;
- **accueil** : ce qui reste à faire par objet, derniers calculs avec leur durée et leur coût en batterie ; recherche dans les listes ; « Ajouter des photos… » sur la fiche d'un objet, avec le côté peu photographié indiqué ;
- **envoi à l'éditeur de circuits** : recette, position et images déposées dans un dossier réservé du disque externe (`circuit_editor.inbox`, refusé si le disque est absent) (format dans `exporters/circuit_editor.py`, consigne pour l'éditeur dans `docs/PROMPT_EDITEUR_CIRCUITS.md`). Un envoi dont rien n'a changé ne réécrit rien (`send --again` pour forcer) : la fiche dit si le paquet attend d'être « pris » dans l'éditeur, s'il l'a été, ou si le modèle a changé depuis et doit être renvoyé ;
- si le disque de données n'est pas monté, la puce rouge de la barre du haut le monte (udisks, sans mot de passe).

D'un fichier 3D, l'import garde les objets visibles, modificateurs appliqués, et la couleur des matériaux ; les autres cartes (normales, rugosité) sont laissées. Les unités du fichier sont lues comme des mètres, sauf avis contraire. Les petites pièces ne sont pas retirées comme des débris de reconstruction. Une barre en haut affiche l'espace disque, la mémoire disponible et la batterie.

Fonctionnement : `gui/server.py` (bibliothèque standard de Python, aucune installation) n'écoute que sur 127.0.0.1 et exige un jeton tiré au démarrage ; il ne fait que lancer les commandes ci-dessus et `tools/generate_from_photos.py`, une à la fois, avec leurs propres garde-fous, et écrit leur sortie dans `logs/gui/` sur le disque de données. La page `gui/index.html` tient en un fichier ; la vue 3D charge three.js depuis la copie locale `third_party/three/` (`tools/fetch_three.py`) et ne demande alors rien au réseau ; sans cette copie, depuis le CDN jsDelivr, et l'aperçu fixe s'il ne répond pas. Vignettes sans métadonnées dans `cache/gui_thumbs/`.

Chaque étape lourde vérifie d'abord l'espace disque, la mémoire disponible et l'alimentation, et refuse de tourner en même temps qu'une autre. Une étape déjà faite n'est pas refaite ; `reconstruct --restart` repart de l'alignement. La reconstruction n'a pas d'unité : sans `--height` ou `--longest`, la forme est juste mais la taille arbitraire, et la fiche du modèle le dit.

Essais et mesures sur le jeu de synthèse :

```
blender -b --factory-startup --python tools/make_synthetic_views.py -- <dossier>      # jeu de synthèse
.venv/bin/python -B tools/smoke_test_chain.py <dossier> --threads 12 --memory-gb 6    # chaîne complète, sans la commande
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

## Où vivent les données d'un objet

```
input/objects/<id>/original/      photos importées, copies à l'identique
input/objects/<id>/import.json    manifeste : noms, tailles, empreintes
input/objects/<id>/analysis.json  rapport d'analyse, photo par photo
workspace/<id>/images/            copies de travail : JPEG droits, sRGB, 3200 px au plus, sans GPS
workspace/<id>/sfm/               alignement, nuage dense, maillage, texture
workspace/<id>/export/            model_high.glb, model_game.glb, preview.png, metadata.json
workspace/<id>/report.json        mesures de chaque étape
library/objects/<id>/             modèle publié : les quatre fichiers de l'export
library/index.json                catalogue de la bibliothèque
```

`workspace/` peut être purgé : tout s'y refait à partir de `input/`. La bibliothèque ne dépend d'aucun jeu ; les fiches n'y portent ni chemin du disque, ni nom de photo, ni position.

## Chaîne

1. **Import** (`processing/image_analysis/importer.py`) : copie vérifiée par empreinte, doublons exacts écartés, formats JPEG, PNG, HEIC, TIFF, WebP. **Ou une vidéo** (`video.py`, avec ffmpeg) : un tour de 30 à 60 s filmé lentement ; la durée est coupée en tranches, l'image la plus nette de chacune est gardée, les passages où la caméra ne bouge pas sont écartés, une vidéo tenue en portrait sort droite. Une vidéo HDR est ramenée en SDR, sans que le rendu des couleurs ait été vérifié sur une vraie vidéo de téléphone.
2. **Analyse** (`quality.py`) : flou estimé en pixels, par direction, pour voir aussi un bougé ; zones brûlées ou bouchées ; photos presque identiques ; appareil, taille et focale du lot. Une photo illisible ou nettement floue est écartée, le reste est signalé. Moins de 5 photos : arrêt, avec renvoi vers le mode génératif.
3. **Préparation** (`prepare.py`) : orientation appliquée, conversion en JPEG sRGB, réduction sans déformation, EXIF limité à l'appareil et aux focales.
4. **Reconstruction** (`processing/chain.py`) : alignement avec pycolmap, nuage dense et maillage avec OpenMVS, détourage du sol, texture avec OpenMVS, contrôle de la texture.
5. **Optimisation** dans Blender sans interface : nettoyage, verticale, pose au sol, mise à l'échelle si une dimension est donnée, décimation, texture réduite, aperçu, enveloppe convexe de collision (128 points au plus, dans `metadata.json`, clé `collision` : de quoi faire un `ConvexPolygonShape3D`). Version jeu : nouveau dépliage UV et couleur du modèle complet cuite dans une texture neuve (`--game-uv keep` pour l'ancienne méthode, qui garde les UV d'origine). Les niveaux de détail sont laissés à Godot, qui les calcule à l'import.
6. **Export** : `model_high.glb`, `model_game.glb`, `preview.png`, contrôle de chargement dans Godot, `metadata.json`.
7. **Publication** (`exporters/library.py`) : bibliothèque générique. Les adaptateurs par jeu (3D Buggy, Cambodia Rally) restent à écrire.

Les seuils de l'analyse sont étalonnés sur des images de synthèse ; ils seront à revoir sur de vraies photos.

## Modèle à partir d'une ou deux photos (génératif)

`tools/generate_from_photos.py` (environnement `.venv-gen`) : TripoSR ou TRELLIS.2. La géométrie des faces non vues est inventée et l'échelle inconnue ; chaque sortie est marquée « générée, non mesurée ». Voir l'aide de la commande.

L'objet est détouré automatiquement. Si le détourage garde un élément du décor (un poteau derrière l'objet), on peut le retoucher et donner à la place un PNG à fond transparent : il est pris tel quel. Les photos HEIC ne sont pas lues par cet environnement : donner un JPEG, par exemple une copie de travail de `workspace/<id>/images/`.

```
.venv-gen/bin/python -B tools/generate_from_photos.py photo.jpg --engine triposr --out <dossier>
.venv-gen/bin/python -B tools/generate_from_photos.py photo.jpg --engine trellis --out <dossier> [--attention exact]
.venv-gen/bin/python -B tools/generate_from_photos.py photo.jpg --engine trellis --out <dossier> --finish-only   # refaire la finition seule
.venv/bin/python -B tools/compare_generated_to_truth.py <dossier> --truth <jeu de synthèse>                       # écart de forme
```

État au 2026-12-04, sur une vue de synthèse :

| | TripoSR (PyTorch XPU) | TRELLIS.2 q4, 512 (Vulkan) |
|---|---|---|
| Durée | 3 à 4 min | 12 min |
| Aboutit, GLB acceptés par Godot | oui | oui |
| Écart médian, modèle posé tel quel | 5,2 cm sur 2,65 m | **11,6 cm** : l'objet est livré penché de 54° |
| Écart médian, orientation libre | 5,2 cm | 6,7 cm |
| Couleurs | floues, délavées | nettes mais plus saturées que la photo |

Deux réglages sont nécessaires à TRELLIS.2 sur cette machine, tous deux dans `processing/image_to_3d/trellis_engine.py` :

- `GGML_VK_SERIALIZE_SUBMISSIONS=1` : sans lui, le pilote i915 annule le calcul après 20 s en file d'attente (« GPU HANG », « device lost »).
- la sortie GLB est réécrite en OBJ avec une texture JPEG produite par Pillow : sinon Blender réencode les PNG embarqués avec un profil ICC que Godot refuse.

Le calcul est arrêté de lui-même si la mémoire disponible de la machine, le fichier d'échange ou la batterie passent sous leurs seuils.

### Taille réelle et variantes (`processing/generated_model.py`)

Un modèle généré sort sans unité, à peu près 1 de haut. Sa taille ne se mesure pas, elle se donne :

```
./chantrea-3d scale workspace/generatif/statue --height 4      # ou --longest 8 : la plus grande dimension
./chantrea-3d publish workspace/generatif/statue --replace     # la bibliothèque le reçoit en mètres
```

La finition est refaite à cette taille en une dizaine de secondes, à partir du maillage brut. La fiche dit que la dimension est **donnée** (`scale.given`), le modèle reste « non mesuré » et sa forme inventée. La recette 3D Buggy est gardée quand elle avait déjà cette taille (à 5 % près), sinon elle est retirée et à refaire ; une fois la taille donnée, `recipe` ne demande plus `--height`. L'aperçu d'avant est gardé : seule la taille change, et l'envoi à l'éditeur de circuits ne voit pas de changement.

Une retouche faite dans Blender (un socle ajouté, une pièce retirée) se garde comme **variante**, sous son propre nom :

```
./chantrea-3d variant workspace/generatif/statue ~/blender/statue-socle.blend --id statue-socle --height 6.5 --note "socle ajouté"
```

Le fichier retouché est copié dans `generatif/<variante>/source/`, converti comme un fichier importé, puis reçoit sa finition : aperçu, version jeu, enveloppe de collision, contrôle par Godot. La variante garde l'origine du modèle de départ (moteur, photos, avertissement, position) et le nomme dans `variant_of`. Sans `--height`, la variante d'un modèle déjà en mètres reste en mètres. Dans les deux commandes, la finition est faite à part puis mise en place : un échec laisse l'export tel qu'il était.

## Repérage le long des trajets (`processing/osm_extract.py`, `processing/route_scout.py`)

Que photographier ? La commande croise des trajets (une balade filmée, le tracé d'un lot de photos) avec un extrait d'OpenStreetMap **déjà présent sur la machine**, et liste ce qui se trouve à moins de 50 m du tracé et qui pourrait se modéliser.

```
./chantrea-3d scout                          # les trajets de `scout.routes` (config/settings.yaml)
./chantrea-3d scout ~/traces/tour.gpx --within 30 --worship
```

- **Sans réseau** : l'extrait est un fichier `.osm.pbf` (un pays entier chez Geofabrik fait quelques dizaines de Mio), indiqué par `osm.extract`. Il est lu sur place, par un lecteur écrit ici (bibliothèque standard et numpy, rien à installer) : 6 s pour le Cambodge la première fois, puis le résultat est gardé dans `cache/osm/`. Aucun trajet ne part vers un service.
- **Le recalage s'en sert aussi** : `locate --osm` cherche l'objet dans l'extrait, avec les mêmes règles que par Overpass, et la ville dans ses limites administratives (5 s la première fois, au lieu de 40). Sur les six recalages déjà faits par Overpass, mêmes candidats, mêmes distances, même choix. Les données sont celles de la date de l'extrait : `--overpass` (ou « Chercher en ligne » dans l'interface) interroge le service public, qui sert aussi d'office quand il n'y a pas d'extrait ou que la position en sort.
- **Trajets lus** : GeoJSON (la plus longue ligne), GPX, et les fichiers du projet de vidéos (`trajectory.json`, `gps_track.json`). Ils ne sont que lus.
- **Ce qui est cherché** : les mêmes sortes que le recalage (`osm_snap.KINDS`), en trois familles : monuments, statues, œuvres et fontaines ; ronds-points sans monument connu ; lieux de culte. Un monument au centre d'un rond-point est listé une fois, avec le diamètre du rond-point.
- **Pour chaque élément** : distance au tracé, côté, endroit du trajet (km), nombre de passages, trajets qui y passent ; et le modèle de la bibliothèque s'il existe (sûr quand le modèle est recalé sur cet élément, « peut-être » quand il est seulement au même endroit).
- **Dans les vidéos** : pour un trajet de balade filmée (position et cap de la caméra à chaque instant), le rapport donne l'instant où chaque élément est devant la caméra, à moins de 80 m : le plus proche à moins de 20° de l'axe. Sur des copies 640 × 480, un monument est souvent trop petit pour être reconnu.
- **Limites** : la liste dit ce qu'OpenStreetMap connaît, pas tout ce qui existe ; les relations ne sont pas lues ; la date des données est celle de l'extrait, écrite dans le rapport.
- **Le rapport porte des positions** : il est écrit dans `workspace/reperage/reperage.json` sur le disque de données, jamais dans le dépôt. Ce qui s'affiche dans le terminal n'en contient pas.

### Réglages propres à la machine

Le chemin de l'extrait et ceux des trajets rangés ailleurs sur la machine ne vont pas dans `config/settings.yaml`, qui est public : ils se donnent dans `config/settings.local.yaml`, ignoré par git (modèle : `config/settings.local.example.yaml`). Ce fichier complète ou remplace les réglages partagés, section par section.

## Composants tiers

Non versionnés ici (`third_party/` est ignoré par git) ; à récupérer aux révisions suivantes :

| Dossier | Source | Révision | Licence |
|---|---|---|---|
| `third_party/TripoSR` | https://github.com/VAST-AI-Research/TripoSR | `107cefdc244c39106fa830359024f6a2f1c78871` | MIT |
| `third_party/trellis.cpp` | https://github.com/pwilkin/trellis.cpp (sous-module `thirdparty/ggml` : `f8697b33795db2ee6a2569b40853ca6aaa69f9b9`) | `7c600c64b547fddb989c66df0b1cb045add788ed` | MIT |
| `third_party/trellis-bin` | binaire publié `trellis-vulkan-linux-x64.tar.gz`, version 0.8.1 (une seule photo) | sha256 `8c2ed7f76ab9f09d3e24dae82b1a52a75d308e853bdfd289e26d57b1f422f33b` | MIT |
| `third_party/vulkan-headers` | https://github.com/KhronosGroup/Vulkan-Headers | `v1.4.363` (même version que le chargeur Vulkan du système) | Apache-2.0 / MIT |
| `third_party/three` | three.js, archive `three-0.170.0.tgz` du registre npm ; quatre fichiers gardés (`python3 tools/fetch_three.py`) | `0.170.0`, sha512 vérifiée par le script | MIT |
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

Vue 3D de l'interface : `python3 tools/fetch_three.py` copie three.js dans `third_party/three/` (1,4 Mio). Le serveur de l'interface s'en sert dès qu'elle est là, à la version que la page attend, et la page ne demande alors plus rien au réseau. Sans cette copie, three.js vient du CDN jsDelivr, et la vue retombe sur l'aperçu fixe quand il ne répond pas.
