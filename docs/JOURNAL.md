# Journal des installations et des modifications

Une entrée par intervention. On y note ce qui a été installé, créé, modifié ou supprimé, avec la commande et la raison.

---

## 2026-12-28, 13 h 16 — La statue sans socle retirée de la bibliothèque

**Suppression, à ta demande** (« retire la statue sans socle ») : `library/objects/statue-doree-kep-v2/` sur KODAK et sa ligne du catalogue. La bibliothèque compte 7 modèles.

- L'atelier (`workspace/generatif/statue-doree-kep-v2/`) n'est pas touché : modèles, aperçu et recette retirés y sont, identiques à l'octet (vérifié avant). Seule la fiche publiée disparaît ; une republication la refait.
- L'éditeur de circuits n'est pas concerné : il a la version avec socle (`statue_doree_kep`, révision 4).

---

## 2026-12-28, 13 h 14 — Les balades se choisissent dans « Image d'une vidéo… »

**Installations : aucune. Suppressions : aucune. Commité et poussé sur le dépôt public après accord (« oui, commite et pousse »).** Demande : « continue ».

- Défaut vu à l'essai du repérage : les copies `GL….LRV` des balades, seules sur la machine, n'étaient pas listées dans « Image d'une vidéo… ». Elles le sont, sauf à côté de leur `GX….MP4`. Elles ne le sont pas dans « Nouvel objet… », dont l'import les refuse.
- « Tirer cette image » essayé sur un `.LRV`, vers un dossier temporaire : image 640 × 480 redressée.
- 150 tests réussis, 1 sauté. Contrôle dans Chrome sans fenêtre : les six vidéos de la balade sont listées, aucune erreur.

---

## 2026-12-28, jusqu'à 13 h 12 — Du repérage à l'image (étape 13 quater)

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune. Commité et poussé sur le dépôt public après accord (« oui, commite et pousse »).** Demande : « continue » (deux fois ; la première session s'est coupée après le code et ses tests, avant les essais et le journal).

- `chantrea-3d scout` note, pour chaque élément qu'une balade filmée passe devant, l'instant, la distance, le côté et le fichier vidéo. La fiche du « Repérage » montre ces images ; « Ouvrir la vidéo à cet instant » ouvre « Image d'une vidéo… » au bon endroit.
- **Règle changée après essai sur les vraies vidéos.** L'image retenue était la plus proche : l'élément y était presque toujours à 30–40° de côté, au bord ou derrière un rétroviseur. C'est maintenant la plus proche **à moins de 20° de l'axe**. La statue dorée de Kep y est entière, le monument aux phoques aussi.
- **Ce que cela vaut** (les 19 monuments, statues et œuvres, regardés un par un à l'œil) : 2 bien nets, quelques autres reconnaissables mais petits, la plupart non identifiables sur l'image proposée. Seules les copies 640 × 480 des balades sont sur la machine : assez pour reconnaître certains, pas pour générer un modèle.
- Contrôle dans Chrome sans fenêtre, sur les vraies données : vignettes affichées, fenêtre ouverte à l'instant voulu, aucune erreur, aucune demande hors de la machine. « Tirer cette image » n'a pas été cliqué. 149 tests réussis, 1 sauté.
- Effets de bord : sur KODAK, rapport de repérage refait et vignettes en cache (`cache/gui_thumbs/`) ; un serveur d'essai (port 8799) lancé et arrêté.

---

## 2026-12-28, 12 h 04 à 12 h 30 — Statue avec socle, recalage sans réseau, three.js en local (étapes 12 quater et 13 ter)

**Installations : une copie de three.js dans le projet (1,4 Mio, voir plus bas). `sudo` : non utilisé. Suppressions : mes dossiers d'essai et un fichier de cache que j'avais créé le matin.** Demande : « avec socle, ok pour les 3 propositions » (commit et push, copie locale de three.js, recalage sur l'extrait local).

### Statue dorée de Kep : la version avec socle

- Publiée dans la bibliothèque sous le nom « Statue dorée de Kep » (`statue-doree-kep-socle`) : 2,5 × 2,5 m au sol, 6,5 m de haut, en mètres, avec sa recette de 128 pièces, sa position (±2 m) et sa ville. Fichiers identiques à ceux de l'atelier, à l'octet.
- **L'ancienne n'est pas supprimée** : elle reste dans la bibliothèque, renommée « Statue dorée de Kep (sans socle) », pour que les deux ne portent pas le même nom. La retirer serait une suppression : je ne la fais pas sans demande.
- Envoyée à l'éditeur de circuits : `statue_doree_kep` **révision 4**, avec l'aperçu qui montre le socle, commitée et poussée sur le dépôt privé de la boîte de dépôt. La révision 3 n'avait pas été prise.
- Galerie : la version avec socle y remplace l'autre (`"gallery": false` passé de l'une à l'autre dans leurs fiches d'atelier). Toujours 11 modèles.
- Avant de rien changer, les cinq fiches touchées ont été copiées dans le dossier temporaire de la session.

### Recalage sans réseau (étape 13 ter)

- `chantrea-3d locate --osm` cherche maintenant l'objet dans l'extrait local d'OpenStreetMap quand il existe, avec les mêmes règles que par Overpass (rayon, ordre des candidats, choix d'office). Aucune requête : la position approchée de l'objet ne part plus nulle part.
- La ville vient elle aussi de l'extrait : ses limites administratives sont lues (relations, lignes, points), puis une règle pair-impair dit dans quelles limites tombe la position. 5 s la première fois pour une position, au lieu de 40 s par Overpass ; résultat gardé par carré d'environ 100 m.
- Overpass reste : `--overpass` (bouton « Chercher en ligne (Overpass) » dans l'interface) pour des données du jour ; et d'office quand il n'y a pas d'extrait, ou que la position sort de son emprise (lue dans l'en-tête du fichier).
- La fiche dit où la recherche a été faite (« extrait local …, données du … » ou « service Overpass, en ligne »), et l'interface l'affiche.

Vérifications sur les données réelles, sans rien y écrire :

| Contrôle | Résultat |
|---|---|
| Six recalages déjà faits par Overpass, refaits dans l'extrait | mêmes candidats, mêmes distances, même choix d'office, six fois sur six |
| Ville des huit modèles de la bibliothèque | pays, province, ville et commune identiques pour sept ; le huitième (coquillage) gagne sa ville et sa commune, qu'Overpass n'avait pas rendues |
| Limites incomplètes dans l'extrait | 138 sur 484, coupées par le bord de l'extrait : écartées. Au niveau des provinces, ce sont toutes celles de pays voisins ; les 25 du Cambodge sont complètes |
| `locate --osm` de bout en bout, sur une copie de la statue | même position, même élément, même ville, nom gardé ; 12 s |

Écart attendu : Overpass rend aujourd'hui des noms chinois ajoutés à OpenStreetMap depuis le 12 novembre ; l'extrait ne les a pas.

### Vue 3D sans réseau (étape 12 quater)

- **Téléchargé, à ton accord** : l'archive `three-0.170.0.tgz` du registre npm (6,8 Mio), la version que la page nommait déjà. Empreinte SHA-512 vérifiée contre celle que le registre annonce, figée dans `tools/fetch_three.py`. L'archive n'est pas gardée ; quatre fichiers en sont tirés, plus la licence (MIT), dans `third_party/three/` : 1,4 Mio, hors du dépôt comme le reste de `third_party/`.
- Le serveur de l'interface sert ces fichiers et réécrit la carte d'import de la page quand la copie est là, à la bonne version ; l'en-tête de sécurité n'autorise alors plus le CDN. Sans copie, rien ne change.
- Contrôle dans Chrome sans fenêtre, sur les vraies données en lecture : la statue avec socle s'affiche en 3D, quatre fichiers demandés à la copie locale, **aucune demande hors de la machine**, aucune erreur.

### Réglages propres à la machine

Le matin, `config/settings.yaml` avait reçu les chemins de l'extrait et des trajets, qui sont dans d'autres projets. Le dépôt étant public, ils sont passés dans `config/settings.local.yaml`, ignoré par git ; `processing/settings.py` le fusionne avec les réglages partagés. Un modèle (`settings.local.example.yaml`) et un test gardent le fichier public sans chemin vers un autre projet. La suite passe avec et sans ce fichier local.

### Fichiers et tests

Nouveaux : `tools/fetch_three.py`, `tests/test_settings.py`, `config/settings.local.example.yaml`. Modifiés : `processing/osm_extract.py` (emprise, limites administratives, ville), `processing/osm_snap.py`, `processing/settings.py`, `tools/chantrea_3d.py`, `gui/server.py`, `gui/index.html`, `config/settings.yaml`, `.gitignore`, `tests/test_route_scout.py`, `tests/test_gui.py`, `README.md`. **147 tests réussis, 1 sauté.**

### GitHub

À ton accord, le travail du 28 décembre (matin compris) est commité et poussé sur le dépôt public : commit `80a59cf` sur `main`, 23 fichiers. Contrôle avant l'envoi, sur les 3 713 lignes du diff : aucune coordonnée ; les seuls identifiants OpenStreetMap sont ceux, inventés, des tests ; ni nom, ni courriel, ni chemin personnel, ni chemin vers un autre projet ; ni `settings.local.yaml`, ni `third_party/`, ni modèle. Cette note, la feuille de route et le suivi suivent dans un second commit.

### Effets de bord

- Sur KODAK : bibliothèque (une entrée ajoutée, une renommée, catalogue), boîte de dépôt (révision 4), deux fiches d'atelier (drapeau de galerie), galerie refaite, rapport de repérage refait, cache `cache/osm/` (extrait relu avec son emprise ; l'ancien fichier du matin retiré).
- Requêtes sortantes : deux au registre npm (la fiche de la version, puis l'archive), sans rien qui identifie la machine ; le push de la boîte de dépôt vers son dépôt privé. Aucune à OpenStreetMap.
- Deux serveurs d'essai (port 8799) lancés et arrêtés ; deux dossiers d'essai sur KODAK créés et retirés.

---

## 2026-12-28, 8 h 57 à 11 h 45 — Repérage des monuments le long des trajets (étape 13 bis)

**Installations : aucune. `sudo` : non utilisé. Suppressions : mon dossier d'essai seulement. Requêtes à OpenStreetMap : aucune.** Demande : « continue », sans réponse aux trois questions du matin (statue, commit, three.js) : je n'y ai donc pas touché, et j'ai pris l'étape suivante de la feuille de route qui ne dépend pas de toi.

### Ce qui est nouveau

- **`chantrea-3d scout`** : croise des trajets avec OpenStreetMap et liste ce qui se trouve à moins de 50 m du tracé et qui pourrait se modéliser : monuments, statues, œuvres, fontaines, ronds-points, lieux de culte. Pour chacun : distance au tracé, côté, endroit du trajet, nombre de passages, et le modèle de la bibliothèque s'il existe déjà.
- **Sans réseau.** Envoyer un trajet entier à Overpass aurait fait sortir tes balades de la machine. Un extrait du Cambodge (Geofabrik, 41 Mio, données du 12 novembre 2026) était déjà sur le disque, téléchargé par un autre projet : il est lu sur place. Aucun outil pour ce format n'était installé ; j'ai écrit un lecteur (`processing/osm_extract.py`, bibliothèque standard et numpy) plutôt que d'en installer un.
- **Onglet « Repérage » dans l'interface** : vue d'ensemble (trajets, comptes, bouton « Refaire le repérage »), une fiche par élément (noms, rond-point, trajets qui y passent, lien vers la carte, modèle déjà fait), et une ligne sur l'accueil.

Fichiers : `processing/osm_extract.py`, `processing/route_scout.py`, `tests/test_route_scout.py` (nouveaux) ; `tools/chantrea_3d.py`, `config/settings.yaml` (`osm.extract`, bloc `scout`), `gui/server.py`, `gui/index.html`, `tests/test_gui.py`, `README.md`.

### Vérifications

- **Le lecteur contre Overpass** : les 7 éléments déjà reçus d'Overpass (réponses gardées dans `cache/osm/` depuis les recalages) sont retrouvés dans l'extrait, à la même place (écart 0,0 m) et avec les mêmes étiquettes. Le monument du rond-point de Kampot y est, sous son nom.
- **Tout le Cambodge en 6,1 s** : 4 493 éléments des sortes cherchées (dont 3 411 lieux de culte, 389 ronds-points, 313 monuments, 223 œuvres), aucune ligne incomplète. Les fois suivantes, le résultat vient du cache (1 s).
- **Tests** : extrait `.osm.pbf` inventé et écrit par le test lui-même (points groupés, point seul, lignes, deux précisions, point manquant, compression non lue), trajets dans les quatre formats, distances et côtés calculés à la main, deux passages, fusion de plusieurs trajets, modèle sûr ou « peut-être », doublon, commande, interface. Aucune position réelle. **139 réussis, 1 sauté** (127 ce matin).
- **Interface**, sur une copie d'essai (`cache/_essai_reperage/` sur KODAK, port 8799, Chrome sans fenêtre) : onglet, vue d'ensemble, fiche, bouton vers la bibliothèque, recherche, repérage relancé à 30 m depuis la page (1 s). Défaut trouvé et corrigé : le cinquième onglet débordait de la colonne et ne se cliquait pas ; les onglets passent sur deux rangs. Les lignes du repérage n'ont plus de case d'image vide, et un titre trop long se coupe.

### Résultat sur tes trajets

Sept trajets, 124,5 km : six balades filmées (trajets du projet de vidéos, lus seulement) et la boucle de Kep.

| Famille | Trouvés | Déjà modélisés |
|---|---|---|
| Monuments, statues, œuvres, fontaines | 19 | 4 sûrs, 1 à vérifier |
| Ronds-points sans monument connu | 1 | 0 |
| Lieux de culte | 6 | 0 |

- Les quatre modèles reconnus : rond-point de Kampot, statue dorée, dauphins et Garuda de Kep. Pour ces deux derniers, le modèle est recalé sur le centre du rond-point et OpenStreetMap a un monument au même endroit : il est compté comme déjà fait.
- « À vérifier » : le monument sans nom à 16 m du coquillage, la question déjà ouverte.
- Le calmar n'apparaît pas : il n'est pas dans OpenStreetMap. C'est la limite de la liste, écrite dans l'interface.
- Restent **14 monuments, statues ou œuvres pas encore modélisés**, dont quatre au centre d'un rond-point. La liste, avec les positions, est dans l'onglet « Repérage » et dans `workspace/reperage/reperage.json` ; elle n'est pas recopiée ici, le dépôt étant public.
- Un des éléments étiquetés « œuvre d'art » est en fait une boutique : erreur d'étiquette dans OpenStreetMap, laissée telle quelle.

### Effets de bord

- Lu, jamais écrit : l'extrait OpenStreetMap d'un autre projet, les trajets du projet de vidéos, `library/index.json`.
- Écrit sur KODAK : `workspace/reperage/reperage.json` (le rapport) et `cache/osm/extrait-….json` (ce que le lecteur a tiré de l'extrait, 1,9 Mio).
- `config/settings.yaml` nomme maintenant deux dossiers d'autres projets (l'extrait et les trajets). Ils seraient visibles au prochain envoi sur le dépôt public : à regarder avant de pousser.
- Dossier d'essai (9,5 Mio) et serveur d'essai : créés par moi, retirés et arrêté.
- Pendant le contrôle, la page a demandé la bibliothèque 3D à jsDelivr, comme à chaque ouverture d'un modèle.
- Batterie : 58 % à 8 h 57, 46 % à 9 h 23 ; la machine s'est mise en veille pendant l'essai de l'interface et s'est rechargée (98 % à 11 h 26).

### Pas fait

- Le recalage d'un objet (`locate --osm`) interroge toujours Overpass. Il pourrait lire le même extrait, sans réseau et sans panne 502 ; les données dateraient alors de l'extrait. À décider.
- Rien de commité ni de poussé. Les trois questions du matin restent ouvertes.

---

## 2026-12-28, 7 h 17 à 8 h 05 — Taille réelle et variantes des modèles générés (étapes 12 bis et 12 ter)

**Installations : aucune. `sudo` : non utilisé. Suppressions : mon dossier d'essai seulement.** Demande : « continue ».

Une première session a écrit le code et ses tests entre 7 h 17 et 7 h 20, puis s'est coupée avant de rien noter ici ; elle n'avait rien touché sur KODAK. Reprise à 7 h 39 : essais sur de vrais modèles, interface, application, cette entrée.

### Ce qui est nouveau

- **`chantrea-3d scale <modèle généré> --height <m>`** (ou `--longest`) : la finition est refaite à la taille donnée, en une dizaine de secondes, à partir du maillage brut. La fiche dit que la dimension est donnée et non mesurée (`scale.given`), le modèle reste « non mesuré ». La bibliothèque le reçoit alors en mètres, avec sa hauteur au-dessus du sol ; avant, seule la recette 3D Buggy connaissait la taille, et la bibliothèque gardait un calmar de 33 cm.
- **`chantrea-3d variant <modèle généré> <fichier retouché>`** : un fichier retouché dans Blender (socle ajouté, pièce retirée) devient un modèle à part dans `generatif/<nom>/`, avec son aperçu, sa version jeu, son enveloppe de collision et son contrôle par Godot. Il garde l'origine du modèle de départ (moteur, photos, avertissement, position) et le nomme dans `variant_of`. La retouche est copiée dans `source/`.
- **Recette gardée quand elle vaut encore** : après un simple changement de taille, la recette 3D Buggy reste si elle avait déjà cette taille à 5 % près ; sinon elle est retirée avec son dossier. Une fois la taille donnée, `recipe` ne demande plus `--height`.
- **Interface** : sur chaque modèle généré, une fiche « Taille réelle » et un bouton « Garder une retouche comme variante… » (la boîte « Ouvrir un fichier 3D » sert aux deux usages) ; une variante dit de quel modèle elle vient, et sa retouche gardée s'ouvre dans Blender.
- Dans les deux commandes, la finition est faite dans `export.part/`, contrôlée par Godot, puis mise en place : un échec laisse l'export tel qu'il était.

Fichiers : `processing/generated_model.py` et `tests/test_generated_model.py` (nouveaux) ; `exporters/buggy.py`, `exporters/library.py`, `tools/chantrea_3d.py`, `gui/server.py`, `gui/index.html`, `tools/build_gallery.py`, `tests/test_gui.py`, `README.md`.

### Essais avant de toucher aux vrais modèles

Trois modèles (statue dorée, sa variante avec socle faite à la main le 16 décembre, calmar) et leurs fiches de bibliothèque ont été copiés dans `cache/_essai_variantes/` sur KODAK, dates des fichiers gardées. Le dossier temporaire de la session ne convenait pas : il est en mémoire vive, avec 3 Gio libres, et le garde-fou des commandes en exige 20. L'essai sur KODAK a aussi l'avantage de se faire sur exFAT, comme le vrai travail.

- `scale`, `variant` puis `publish` y ont donné les tailles attendues, noms gardés, recettes gardées.
- L'interface a été lancée sur ces copies (port 8799) et pilotée par Chrome sans fenêtre : fiches, boîte de dialogue, saisies refusées (aucune dimension, ou les deux), puis une vraie mise à la taille lancée depuis la page.
- Le serveur d'essai a été arrêté et le dossier d'essai retiré (228 Mio).

### Défauts trouvés en chemin, corrigés et testés

1. **Un modèle seulement remis à l'échelle passait pour « modifié depuis l'envoi ».** L'aperçu était recalculé : 46 pixels sur 262 144 différaient, de 5 niveaux au plus, et l'envoi à l'éditeur compare les images à l'octet. Un changement de taille garde maintenant l'aperçu existant, tant que le maillage d'origine n'a pas changé.
2. Une variante sans nom recevait son identifiant pour nom, ce qui aurait masqué le nom de la bibliothèque à la publication. Elle n'en porte plus.
3. L'avertissement de la fiche disait encore « Échelle inconnue. » après une taille donnée : il dit « Taille donnée, pas mesurée. ».
4. La galerie ne lisait pas la taille d'un modèle généré : la fiche la porte maintenant (`size`, `unit`, `height_above_ground`), et la galerie précise « taille donnée, pas mesurée ».

### Sur les vrais modèles

Hauteurs reprises de celles données aux recettes le 16 décembre.

| Modèle | Taille donnée | Résultat | Recette | Bibliothèque |
|---|---|---|---|---|
| `statue-doree-kep-v2` | 4 m de haut | 1,75 × 1,22 m au sol | gardée | republiée, en mètres |
| `calmar-kep` | 2,68 m de haut | 8,00 × 4,70 m au sol | gardée | republié, en mètres |
| `statue-doree-kep-socle` (variante) | 6,5 m de haut | 2,50 × 2,50 m au sol | gardée | pas publiée |

- Statue et calmar gardent leur nom, leur ville, leur position et leur recette dans la bibliothèque. Leurs aperçus, recalculés avant la correction n° 1, ont été remis à l'identique depuis la copie envoyée à l'éditeur : le calmar est de nouveau « inchangé depuis l'envoi » (révision 2).
- **Variante avec socle** : faite en place sur le dossier du 16 décembre. Le GLB retouché à la main est gardé dans `source/retouche.glb` (15 Mio). Elle a maintenant **son aperçu, qui montre le socle**, et une version jeu de 5 000 triangles, qu'elle n'avait pas. Son GLB complet passe de 15 à 5 Mio : mêmes 143 766 triangles, mais les sommets sont partagés entre faces voisines (97 000 au lieu de 431 000), comme pour tout fichier importé ; la texture est réencodée en JPEG.
- Elle n'est **ni publiée ni renvoyée** : le choix entre la statue avec et sans socle reste à faire. L'interface la dit, à raison, « modifiée depuis l'envoi » : l'aperçu parti en révision 3 était celui de la statue sans socle. Elle reste hors de la galerie (`"gallery": false`, note mise à jour).
- Fiches d'avant (trois de travail, deux de bibliothèque, le catalogue) copiées dans le dossier temporaire de la session.
- Galerie refaite et page « Modèles Chantrea » mise à jour : statue et calmar y ont leur taille.

### Constat hors du sujet

Le CDN jsDelivr répond 403 depuis cette connexion ce matin (unpkg répond 200). La vue 3D de l'interface, qui y charge three.js, montre donc l'aperçu fixe. Rien n'a été changé là-dessus.

**127 tests réussis, 1 sauté** (118 le 26 décembre). Batterie : 97 % à 7 h 39, 89 % à 7 h 58. Rien de commité ni de poussé.

---

## 2026-12-26, 16 h 53 — Travail du jour commité et poussé sur GitHub

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.** Demande : « oui, commite et pousse ».

- Contrôle avant l'envoi, sur les 1 079 lignes ajoutées et sur tout l'arbre suivi : les seules coordonnées et les seuls identifiants OpenStreetMap sont ceux, inventés, des cas de test ; ni nom, ni courriel, ni chemin personnel ; aucun modèle, photo ou poids suivi par git.
- Commit `be210bb` sur `main`, poussé sur le dépôt public `stefan-cambodia/3dfactory` : 22 fichiers (20 modifiés, 2 nouveaux : `processing/power_cost.py`, `tests/test_power_cost.py`).
- Reste dans l'historique public depuis le 5 décembre : l'identifiant OpenStreetMap du rond-point de Kampot. Il n'est plus dans les fichiers ; le retirer de l'historique demanderait de le réécrire, ce que je ne fais pas sans demande.

---

## 2026-12-26, 13 h 07 à 13 h 12 — Recalage et renvoi du Garuda et des dauphins de Kep

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune. Code : inchangé.** Demande : « oui, recale le Garuda et les dauphins et renvoie ».

### Recalage

| Modèle | Ce qu'OpenStreetMap a autour | Position retenue |
|---|---|---|
| Garuda | le centre d'un rond-point à 3,8 m de la moyenne GPS, et un monument sans nom à 1,4 m de ce centre | **centre du rond-point, ±2 m** (retenu d'office) |
| Dauphins | le centre d'un rond-point à 18,9 m, et à 0,7 m de ce centre un monument nommé « Vishnu Statue » | **centre du rond-point, ±2 m** (choisi par moi, `locate dauphins-kep --pick way/…`) |

Les dauphins étaient hors du rayon d'incertitude (14,8 m) : la règle automatique gardait la position GPS. Ce qui m'a fait choisir le rond-point :

- les photos montrent les dauphins au centre d'un îlot de rond-point, bordure rayée comprise ;
- OpenStreetMap ne connaît qu'un rond-point à moins de 200 m de la moyenne GPS (requête de contrôle) ;
- le téléphone n'a noté que 4 positions pour 25 photos, à 6, 8 et deux fois 32 m de ce centre : la moyenne de positions aussi rares ne vaut pas mieux que 19 m.

J'ai pris le centre du rond-point et non le point « Vishnu Statue » : le nom ne correspond pas à ce qui est photographié, et il n'est pas repris dans la fiche (le nom reste « Dauphins bleus de Kep »). L'étiquette d'OpenStreetMap est sans doute ancienne ou fausse ; à vérifier sur place si tu veux la corriger là-bas.

Même constat pour le Garuda : 7 positions pour 53 photos. Requêtes à Overpass : quatre (deux recherches, la ville, le contrôle des ronds-points), plus un premier essai en panne de réseau, relancé.

### Bibliothèque et envois

- Republication essayée d'abord dans un dossier temporaire : noms gardés (« Garuda du rond-point de Kep », « Dauphins bleus de Kep »), fichiers de modèle identiques à l'octet près. Elle ajoute la position, la ville, **et la recette 3D Buggy**, qui manquait à ces deux fiches : elles avaient été publiées le 16 décembre quelques minutes avant que la recette soit faite.
- Envoyés, commités et poussés sur le dépôt privé : **garuda_kep révision 6, dauphins_kep révision 4**, « à prendre » dans l'éditeur. Un second envoi du Garuda n'a rien réécrit.
- Les cinq monuments de Kep ont maintenant une position dans l'éditeur : trois à ±2 m (Garuda, dauphins, statue dorée), deux à ±15 m (calmar, coquillage).

118 tests réussis, 1 sauté. Batterie : 81 % à 13 h 07 (80 % à 10 h 16), 78 % à 13 h 11. Rien de commité ni de poussé sur le dépôt public.

---

## 2026-12-26, 10 h 08 à 10 h 16 — Recalage sur OpenStreetMap et renvoi de trois monuments de Kep

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.** Demande : « oui, recale sur OpenStreetMap et renvoie » (statue dorée, calmar, coquillage).

### Recalage (`chantrea-3d locate <modèle> --osm`)

| Modèle | Ce qu'OpenStreetMap a autour | Position retenue |
|---|---|---|
| Statue dorée | un `historic=monument` sans nom, à 6 m de la moyenne GPS (`node/…`) | **OpenStreetMap, ±2 m** |
| Calmar géant | rien dans 40 m ; dans 60 m, deux cafés, une pharmacie, des toilettes, le marché | GPS des photos, ±15 m |
| Coquillage « I ♥ Kep » | un `historic=monument` sans nom, à 16,2 m : hors du rayon d'incertitude (15 m) | GPS de la photo, ±15 m |

Un monument sans nom n'est pas une preuve : je l'ai vérifié sur les photos avant d'envoyer, avec la direction du soleil (azimut 195° à 12 h 34, 208° à 13 h 10 le 15 décembre, calculé).

- **Statue : c'est bien elle.** Le point OpenStreetMap est entre les deux prises de vue (13 m devant la vue de face, 3 m devant la vue de dos, prise au pied du socle). La vue de face est éclairée de l'arrière gauche, la vue de dos est à contre-jour : c'est ce que donnent ces deux directions à cette heure.
- **Coquillage : ce n'est probablement pas lui.** Les ombres viennent vers l'appareil, qui regarde donc vers le sud, la mer derrière le monument ; d'après sa taille dans l'image il est à 7 ou 9 m devant. Le point OpenStreetMap est à 16 m *derrière* le photographe : il faudrait 24 m d'erreur de GPS. La règle automatique l'avait déjà écarté ; il reste dans la fiche parmi les candidats (`--pick` pour le choisir si tu sais que c'est lui).
- **Calmar** : il n'est pas dans OpenStreetMap. Ses deux photos sont prises de part et d'autre, à 12 m l'une de l'autre : leur moyenne tombe près de lui.

Requêtes envoyées à Overpass : six (trois recherches d'objet, la ville, et deux recherches élargies à 60 m que j'ai faites pour le calmar et le coquillage). Seule une position approchée part dans une requête. Réponses gardées dans `cache/osm/` sur KODAK. Ville trouvée pour les trois : Kep.

### Défaut trouvé en chemin : la republication perdait le nom

Essayée d'abord dans un dossier temporaire, la republication aurait remplacé « Calmar géant de Kep » et « Statue dorée de Kep » par `calmar-kep` et `statue-doree-kep-v2` : la fiche d'un modèle généré est refaite à chaque publication, sans le nom donné la première fois. Le bouton « Republier » de l'interface avait le même effet.

Corrigé dans `exporters/library.py` (`publish`) : une republication garde le nom et la catégorie de la bibliothèque quand on n'en donne pas d'autres et que la fiche n'en porte pas. Test ajouté dans `tests/test_model_import.py`. **118 tests réussis, 1 sauté.**

### Bibliothèque et envois

- Republiés avec leur position et leur ville (`publish --replace`) : `calmar-kep`, `coquillage-kep`, `statue-doree-kep-v2`. Fichiers identiques, noms gardés. Fiches d'avant copiées dans le dossier temporaire de la session.
- Envoyés à l'éditeur de circuits, commités et poussés sur le dépôt privé : **calmar_kep révision 2, statue_doree_kep révision 3** (modèle avec socle, comme la révision 2), **coquillage_kep révision 2**. Les trois sont « à prendre » dans l'éditeur.
- Un second envoi du calmar n'a rien réécrit : la correction du matin tient sur les vraies données.

### Effets de bord et restes

- La bibliothèque a toujours la statue sans socle, l'éditeur la statue avec socle : question ouverte. Les deux fiches portent la même position.
- Le cap des trois est resté « vers la route ». D'après les photos, la statue regarde vers le sud-sud-est (environ 155°) et l'enseigne du coquillage vers le nord : non inscrit, faute de savoir comment l'éditeur oriente la face avant d'un modèle généré.
- Garuda et dauphins de Kep : position GPS à ±28 m et ±15 m, non recalés (pas demandé). Le Garuda est au centre d'un rond-point, qu'OpenStreetMap connaît sûrement.
- Batterie : 84 % à 10 h 08, 81 % à 10 h 15. Rien de commité ni de poussé sur le dépôt public.

---

## 2026-12-26 — Reprise : envois sans doublon, position des modèles générés, coût en batterie mesuré (étape 12)

**Installations : aucune. `sudo` : non utilisé. Suppressions : une image de la galerie devenue inutile** (`previews/galerie/img/statue-doree-kep.png`, sur KODAK) **et mes fichiers d'essai.** Demande : « continue ».

À la reprise, la session du 16 décembre n'avait laissé ni entrée de journal ni feuille de route à jour : elle est reconstituée plus bas, d'après les traces. En relisant ces traces, deux défauts sont apparus ; ils passent avant la suite de la feuille de route.

### 1. Un envoi identique ne crée plus de révision

Constat : entre le 16 et le 17 décembre, le Garuda est monté à la révision 5, les dauphins à la 3 et le rond-point à la 4, sans que rien n'ait changé dans les paquets (comparés un à un dans le dépôt de la boîte : seule la date d'ajout du monument différait). Chaque clic sur « Envoyer » remettait à « nouveau » un paquet que l'éditeur avait déjà pris, et l'éditeur le présentait de nouveau comme arrivé. La Factory affichait alors « pas encore pris », ce qui poussait à renvoyer.

- `chantrea-3d send` compare le paquet à celui de la boîte (recette, position, images). Si rien n'a changé, rien n'est écrit : la révision et la réponse de l'éditeur restent. La commande dit où en est le paquet : pris, refusé, ou en attente dans l'éditeur (onglet Objets, encadré « Arrivés de la Factory », bouton « Prendre »).
- Un monument garde sa date d'ajout d'un envoi à l'autre.
- `send --again` force une nouvelle révision du même contenu, pour le cas où l'éditeur aurait perdu le paquet.
- Interface, carte « Position et éditeur de circuits » : le bandeau dit maintenant l'un de ces quatre états : prise par l'éditeur ; en attente dans l'éditeur, avec le chemin jusqu'au bouton « Prendre » ; modèle changé depuis l'envoi, à renvoyer ; paquet venu d'un autre modèle de la même sorte. Le bouton devient « Renvoyer quand même (nouvelle révision) », sans couleur, quand il n'y a rien à renvoyer. À l'accueil : « révision N à prendre dans l'éditeur de circuits » ou « modifié depuis l'envoi : à renvoyer ».

### 2. Un modèle généré a une position

Constat : la statue dorée, le calmar et le coquillage sont partis vers l'éditeur « sans position », alors que leurs photos sources portent toutes un GPS. La commande ne lisait le GPS que pour un lot de photogrammétrie. Ta tentative du 16 décembre à 15 h 37 (« Recaler sur OpenStreetMap » sur la statue) avait échoué pour une autre raison : le service Overpass répondait par une erreur 502.

- `chantrea-3d locate <modèle généré>` lit la position dans les photos dont le modèle est tiré. Une génération neuve le fait d'office.
- `chantrea-3d locate <modèle> --photos <fichiers ou dossier>` : pour un modèle importé ou construit à la main, d'après des photos du lieu.
- Marge honnête : avec moins de trois positions distinctes, ce n'est pas un tour de l'objet. La position est celle du photographe, à la distance de prise de vue ; l'incertitude annoncée est de 15 m au moins, et la source le dit (« position du photographe, à quelques mètres de l'objet »).
- Une fiche refaite garde son choix : un modèle régénéré ou réimporté conserve la position choisie (OpenStreetMap, saisie, cap), la ville et le nom. Avant, ils étaient perdus.
- La fiche publiée d'un modèle généré emporte sa position et sa ville dans la bibliothèque (elles restaient dans le dossier de travail).
- Interface : bouton « Lire la position dans les photos sources » sur un modèle généré qui n'en a pas.

Fait sur les vrais modèles (lecture locale, aucune requête réseau ; fiches d'avant gardées dans le dossier temporaire de session) :

| Modèle | Photos sources avec GPS | Position retenue |
|---|---|---|
| Calmar géant de Kep | 2 sur 2 | ±15 m, à 240 m du Garuda |
| Statue dorée de Kep (version envoyée, avec socle) | 2 sur 2 | ±15 m, à 290 m du Garuda |
| Statue dorée de Kep (version de la bibliothèque, sans socle) | 2 sur 2 | la même |
| Coquillage « I ♥ Kep » | 1 sur 1 (donnée par `--photos`) | ±15 m, à 1,2 km du Garuda |

**Rien n'a été renvoyé à l'éditeur ni republié** : les trois paquets sont marqués « modèle changé depuis l'envoi, à renvoyer » dans l'interface. Un recalage sur OpenStreetMap, à ta demande, ramènerait ±15 m à ±2 m.

### 3. Étape 12 : le coût réel d'un calcul en batterie

Constat : depuis le 5 décembre, seule l'interface notait la batterie d'un calcul, en pour-cent entiers. Les reconstructions du 16 décembre, lancées par la commande, n'ont donc laissé aucune mesure : après cinq reconstructions, l'interface annonçait toujours « pas encore mesuré ».

- La mesure se fait dans le calcul lui-même (`processing/power_cost.py`) : énergie de la batterie au début et à la fin, lue en wattheures (`energy_now`), donc juste même pour un calcul court. Elle va dans le rapport de l'objet (`report.json`, entrée `power`) pour la reconstruction et la finition, et dans le rapport de génération pour TRELLIS.2 et TripoSR. La commande l'affiche en fin de calcul.
- Avant une reconstruction, l'interface annonce la durée et le coût d'après les reconstructions **complètes** déjà faites, lues dans les rapports. Sont écartés : les essais, les reprises (le scooter, repris à la texture) et les lots dont moins des trois quarts des photos se sont alignées (la statue, 7 sur 18).
- Durées mesurées, reprises des rapports existants : dauphins 25 photos en 7,1 min, Garuda 53 photos en 27,7 min, rond-point 22 photos en 14,8 min. L'annonce passe de « 0,7 à 0,9 min par photo » à « 0,29 à 0,67 min par photo (d'après 3 reconstructions) ».
- Le coût en batterie, lui, reste « pas encore mesuré » jusqu'à la prochaine reconstruction : aucune mesure propre n'existe pour le passé. Indications du 16 décembre, à ne pas prendre pour des mesures (elles englobent d'autres travaux) : 40 % → 29 % en 12 minutes autour de la reconstruction des dauphins ; 73 % → 29 % en 50 minutes pour deux générations TRELLIS.2 (27 minutes de calcul) et leurs suites.

### 4. Étape 14 (Cambodia Rally) : bloquée par le jeu

Vérifié, en lecture seule, dans le dépôt de Cambodia Rally : aucune de ses branches ne contient le lecteur de recettes de 3D Buggy (`src/art/object_recipe.gd`, `tools/recipe_check.gd`), et `main` n'a pas les circuits personnalisés. Un adaptateur écrit maintenant ne pourrait être essayé sur rien. Il faut d'abord que le jeu reçoive les recettes (portage depuis 3D Buggy, dans une session du jeu). Rien n'a été écrit dans ce dépôt.

### Galerie

- `tools/build_gallery.py` prend aussi les modèles construits à la main (troisième famille), nomme un modèle généré d'après sa recette, et écarte : une fiche marquée `"gallery": false`, et une photogrammétrie dont moins de la moitié des photos se sont alignées.
- Écartés ainsi : le premier essai de la statue (deux objets fusionnés), l'essai TRELLIS.2 du coquillage (masse floue), la variante de la statue avec socle (son aperçu est celui de la version sans socle), et le fragment de statue en photogrammétrie. Les fichiers restent sur le disque.
- Galerie refaite et mise à jour : 11 modèles (4 mesurés, 6 générés, 1 construit à la main), dont les cinq monuments de Kep.

### Fichiers

- nouveaux : `processing/power_cost.py`, `tests/test_power_cost.py` ;
- modifiés : `exporters/circuit_editor.py`, `exporters/library.py`, `processing/geolocation.py`, `processing/chain.py`, `processing/model_import.py`, `tools/chantrea_3d.py`, `tools/generate_from_photos.py`, `tools/build_gallery.py`, `gui/server.py`, `gui/index.html`, `README.md`, et les tests `test_circuit_editor.py`, `test_geolocation.py`, `test_cli.py`, `test_gui.py`, `test_model_import.py`.

**118 tests réussis, 1 sauté** (109 avant). Contrôle dans l'interface sur une copie du serveur (port 8799, arrêtée ensuite), sur les vrais modèles : les quatre états du bandeau s'affichent, aucune erreur de page.

### Effets de bord

- Sur KODAK : la position ajoutée à quatre fiches de modèles (tableau plus haut) ; `"gallery": false` et sa raison dans trois fiches de modèles générés ; la galerie refaite (`previews/galerie/`).
- Réseau : les captures de contrôle ont chargé, comme à chaque ouverture, la police de la galerie (Google Fonts) et la bibliothèque 3D de l'interface (jsDelivr). Aucune requête à OpenStreetMap, rien d'envoyé à l'éditeur ni à GitHub.
- Ton interface n'était pas lancée : elle prendra le nouveau code à sa prochaine ouverture.
- Batterie : 94 % à 9 h 43, 84 % à 10 h 05 (aucun calcul lourd : tests, captures et la machine au repos).
- Confidentialité : l'identifiant OpenStreetMap du rond-point de Kampot, encore écrit dans trois fichiers du dépôt (ce journal, la consigne de l'éditeur, un test), est remplacé dans la copie de travail. Il reste dans l'historique public depuis le 5 décembre : le retirer de l'historique serait une décision à part.
- Page de suivi et feuille de route mises à jour ; rien n'est commité ni poussé.

Points vus au passage, laissés en l'état :

- La bibliothèque contient la statue **sans** socle (`statue-doree-kep-v2`), l'éditeur a reçu la version **avec** socle, et l'image d'aperçu envoyée à l'éditeur montre la statue sans socle. La version avec socle n'a ni aperçu ni version jeu à elle.
- `publish` ne garde toujours pas la hauteur donnée à `recipe --height` pour un modèle généré.

---

## 2026-12-16 et 17 — Boucle du marché au crabe de Kep : cinq monuments (écrit le 26 décembre, d'après les traces)

**Entrée reconstituée** : la session du 16 décembre s'est arrêtée sans écrire ce journal. Sources : les rapports et fiches des objets sur KODAK, l'historique de l'interface, le dépôt de la boîte de dépôt, et les lignes de la page de suivi écrites ce jour-là. Aucun code n'a changé ce jour-là. Installations et `sudo` : aucune trace.

Le 16 au matin : 629 photos de la boucle du 15 décembre extraites sur KODAK (`raw/`), avec leur tracé GPS de 4,5 km et 48 groupes de photos (`workspace/kep-carbmarket/`). Cinq monuments à modéliser ; les autres groupes sont des tours sur place, gardés comme référence pour la route.

| Monument | Voie | Modèle | Recette 3D Buggy | Envoi à l'éditeur |
|---|---|---|---|---|
| Garuda du rond-point | photogrammétrie : 50 photos alignées sur 53, 28 min | 48 690 triangles ; plus grande dimension fixée à 10 m (estimation du rond-point), soit 4,36 m de haut ; 56° peu photographiés | 148 pièces, F 1,00 à 3 % | révisions 1 puis 2 (nom corrigé) ; prise |
| Dauphins bleus | photogrammétrie : 20 photos sur 25, 7 min | 142 467 triangles ; 5 m de haut (hauteur donnée) ; un morceau de gazon détaché retiré par une boîte de découpe (5 890 faces) ; 107° peu photographiés | 171 pièces, F 0,998 à 3 % | révision 1 ; prise |
| Statue dorée | photogrammétrie écartée (7 photos sur 18, surface dorée et brillante, un seul côté) ; TRELLIS.2 sur deux photos, face recadrée au-dessus du socle et dos | premier essai raté (le socle gardé sur une seule photo : deux objets fusionnés) ; second essai, 648 s, 143 754 triangles | sans socle : 185 pièces à 4 m ; avec un socle cubique de 2,5 m (estimation) : 128 pièces, 6,4 m | révision 1 (sans socle), révision 2 (avec socle), sans position ; prise |
| Calmar géant (pris d'abord pour un crabe) | TRELLIS.2, deux vues opposées, 1 006 s | 142 318 triangles, qualité moyenne | 167 pièces, 8,1 m de long | révision 1, sans position ; prise |
| Coquillage « I ♥ Kep » | TRELLIS.2 raté (lames fines séparées par du vide : masse bleue floue, 609 s) ; construit en formes simples par un script (13 lames en éventail, enseigne, cœur, socle), 4 m de haut d'après ta mesure | 3 360 triangles | 138 pièces, F 1,00 à 3 % | révision 1, sans position ; **pas encore prise** |

- Toutes les recettes ont été construites par la copie du jeu à jour (`d7ba839`), pièces toutes gardées.
- Publiés dans la bibliothèque : Garuda, dauphins, statue (version sans socle), calmar, coquillage.
- Première découpe sur un vrai modèle (étape 11) : le gazon des dauphins.
- L'entrée de menu « Éditeur de circuits » a été remise à jour à ta demande (copie installée du 11 décembre).

Ensuite, depuis l'interface (16 décembre à 14 h 46 et 15 h 36, 17 décembre à 9 h 36) : renvois des dauphins, du Garuda et du rond-point, identiques aux précédents, d'où les révisions 3 à 5 ; « Recaler sur OpenStreetMap » sur la statue, en échec (Overpass en erreur 502) ; analyse des photos des dauphins relancée. État laissé dans la boîte : Garuda révision 5, dauphins révision 3, rond-point révision 4 et coquillage révision 1 « à prendre » ; statue et calmar pris.

Batterie le 16 : 95 % à 10 h 21, 40 % à 12 h 06, 29 % à 12 h 18 ; après recharge, 73 % à 14 h 46, 29 % à 15 h 36.

---

## 2026-12-11 — Découpe dans la vue 3D (étape 11 de la feuille de route)

**Installations : aucune. `sudo` : non utilisé. Suppressions : seulement mes données d'essai** (`build/essai-decoupe-data`, créé puis retiré). Demande : « continue de suivre la roadmap ». KODAK n'était pas monté : tout est essayé sur un objet fabriqué, sans toucher aux vrais modèles.

But : retirer d'un modèle un passant, un véhicule ou un bout de décor sans passer par Blender.

- **Dans l'interface** : bouton « ✂ Découper » dans la vue 3D d'un objet fini. On trace une ou plusieurs boîtes : un clic sur le modèle place la boîte choisie, des curseurs règlent ses bords. Chaque boîte peut « retirer ce qu'elle contient » ou « ne garder que ce qu'elle contient ». L'aperçu montre en direct le modèle tel que la finition le laissera, avec la même règle (une face part si son centre est retiré).
- **Enregistrement** : « Enregistrer la découpe », puis « Refaire la finition ». L'étape Finition signale une découpe enregistrée mais pas encore appliquée.
- **Repère des boîtes** : elles sont tracées en mètres sur le modèle fini, mais gardées dans le repère de la reconstruction (`workspace/<id>/crop.json`). Une finition à une autre échelle ne les déplace donc pas.
- **Finition** : `blender/scripts/finish_mesh.py --crop` applique les boîtes au maillage d'origine, avant la pose au sol et l'échelle. Retirer une boîte rend ce qu'elle enlevait.
- **Reconstruction refaite** : le fichier porte l'empreinte du maillage d'OpenMVS. Si la reconstruction est refaite, la découpe est ignorée, avec un avertissement, plutôt qu'appliquée au mauvais endroit.
- **Fiche** : une ligne « Découpe » (faces retirées, nombre de boîtes). Des faces sont retirées, rien n'est ajouté ni inventé.
- **Commande** : `chantrea-3d crop <id>` montre les boîtes. `--remove` et `--keep x0,y0,z0,x1,y1,z1` en ajoutent, `--clear` les retire toutes.

**Défaut corrigé au passage** : « Refaire la finition » partait avec le champ hauteur vide, et une finition relancée ainsi perdait l'échelle (le rond-point serait retombé en unités de reconstruction). Les champs reprennent maintenant l'échelle de la finition précédente.

Fichiers :
- nouveaux : `processing/optimization/crop.py`, `tests/test_crop.py` (6 tests, dont une vraie finition Blender) ;
- modifiés : `blender/scripts/finish_mesh.py`, `processing/chain.py`, `tools/chantrea_3d.py`, `exporters/library.py`, `gui/server.py` (`/api/crop`), `gui/index.html`, `README.md`.

Essai :
- objet fabriqué : deux cubes, un « monument » et un « passant », 3 photos unies, sous `build/` (ignoré par git, le scratchpad en mémoire n'ayant pas les 20 Gio demandés par la garde) ;
- dans l'interface : boîte tracée, aperçu « 12 triangles retirés sur 24 », enregistrée, finition relancée depuis l'interface ;
- résultat : le monument seul, 2 m de haut, échelle reprise ; la boîte a suivi le modèle recentré ;
- aucune erreur de page ; serveur d'essai (port 8799) arrêté, données d'essai supprimées.

**109 tests réussis, 1 sauté.** Poussé sur GitHub à ta demande (`67fb3e5`, sur `main`), après vérification qu'aucune position ni donnée personnelle n'y entrait.

Effet de bord : aucun sur les vrais modèles. Ton interface (port 8765) doit être relancée pour avoir l'outil.

---


**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.** Demande : « commite et pousse sur GitHub ».

Avant l'envoi, le diff a été fouillé : coordonnées, identifiants OpenStreetMap, nom, adresse, chemins personnels. Deux lignes de ce journal ont été rendues neutres : l'identifiant OpenStreetMap du rond-point (il donne sa position exacte) et le chemin d'une photo dans le dossier de téléchargements. Commit `c77e39a` sur `main`, poussé sur `stefan-cambodia/3dfactory` ; puis cette note, la feuille de route et le suivi dans un second commit.

---


**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.** Demande : « oui, rééquilibre les colonnes ».

Avant, la vue 3D et les photos étaient à gauche, et les six autres cartes empilées à droite. Sur le rond-point, la colonne de droite mesurait 3 532 px et celle de gauche 1 478 px, d'où un grand vide en bas à gauche.

Maintenant (`gui/index.html`, fonction `balanceColumns`) :
- la vue 3D et les photos restent à gauche, les étapes à droite ;
- les cartes suivantes (Blender, Fiche, Recette, Position) se partagent dans leur ordre : les premières sous les étapes, les dernières sous les photos ;
- le point de coupe est celui qui rend les deux hauteurs le plus égales possible. Il est recalculé quand la largeur change ;
- en fenêtre étroite (une colonne), l'ordre de lecture reste celui d'avant.

La barre de raccourcis passe au-dessus des deux colonnes et gagne « Photos ». L'image de la recette a une proportion fixe (780 × 564), pour que sa hauteur soit connue avant le chargement.

| Fiche (fenêtre 1366 px) | Avant : gauche / droite | Après : gauche / droite |
|---|---|---|
| Rond-point (22 photos) | 1 478 / 3 532 px | 2 178 / 2 608 px (Position passe à gauche) |
| Scooter (69 photos) | 2 569 / 3 430 px | 3 168 / 2 590 px |

Vérifié par des captures sur une copie du serveur (port 8799, arrêtée ensuite) : aucune erreur de page, raccourcis justes dans les deux colonnes. **103 tests réussis, 1 sauté.**

Effet de bord : aucun ; le serveur n'a pas changé.

Vu au passage sur la carte Position : l'éditeur de circuits a **pris la révision 2** du rond-point le 10/12 à 20 h 37 (« mise dans le circuit test5 à la place de la révision 1 »).

---

## 2026-12-10, soir — Ergonomie de l'interface

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.** Demande : « travaille sur l'ergonomie de l'interface de la Factory ».

Méthode : une copie du serveur sur le port 8799 (la tienne, sur 8765, n'a pas été touchée), des captures de chaque vue par Playwright et Chrome sans fenêtre, puis les mêmes captures après les corrections. Aucune erreur de page.

| Constat | Correction |
|---|---|
| La barre de raccourcis (Étapes, Blender, Fiche, Recette, Position) restait collée en haut, mais elle laissait passer le texte au-dessus d'elle et cachait des boutons (« Republier ») | barre opaque jusqu'au bord du panneau ; une carte atteinte par un raccourci s'arrête sous la barre |
| La vue 3D donnait la hauteur de la boîte (rond-point 4,72 m, scooter 1,03 m) au lieu de la hauteur au-dessus du sol (4,77 m et 1,076 m) ; la règle 📏 calculait la hauteur réelle sur cette même boîte | la vue 3D et la règle prennent la hauteur au-dessus du sol (objets, bibliothèque) ; une bulle explique la différence |
| La finition listait les six mesures une à une, sans dire laquelle comptait, avec « 4.77 » écrit avec un point | une ligne : nombre, moyenne, étendue, valeur retenue si elle diffère ; le détail au survol ; écriture française |
| Rien ne disait si l'éditeur de circuits avait pris le dernier envoi | carte Position : « Révision 2 envoyée le … : pas encore pris par l'éditeur » (ou pris, ou refusé, avec sa note) ; à l'accueil, une pastille tant que l'éditeur ne l'a pas pris |
| Les essais (`_essai_…`) étaient mêlés aux vrais modèles générés | rangés à la fin, sous un titre « Essais » |
| La mesure sur photo proposait l'objet mesuré comme sa propre référence | retiré de la liste |
| `chantrea-3d-gui --stop` rendait la main avant la fin du serveur : un redémarrage aussitôt après échouait | `--stop` attend que le serveur soit arrêté (5 s au plus) |

Fichiers : `gui/index.html`, `gui/server.py` (`top_above_ground` dans la fiche, état des envois), `exporters/circuit_editor.py` (`delivery`), `chantrea-3d-gui`, test ajouté dans `tests/test_gui.py`. **103 tests réussis, 1 sauté.**

Pas fait ce soir-là : quand la colonne de droite est longue, celle de gauche (vue 3D et photos) laisse un grand vide en bas. Fait ensuite (entrée ci-dessus).

Ton interface (port 8765) tourne encore avec l'ancien serveur : la relancer pour voir ces changements.

---

## 2026-12-10, 18 h 15 à 18 h 25 — Rond-point refait à 4,77 m, révision 2 envoyée

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune (la révision 1 de la fiche, du rapport et de la recette est gardée dans le dossier temporaire de session).** Accord : « oui, refais-le à 4,77 m et envoie ».

| Étape | Commande | Résultat |
|---|---|---|
| Finition | `chantrea-3d optimize rdpoint --height 4.77 --force` | 5,29 × 4,51 m au sol, 4,77 m au-dessus du sol (4,735 m de boîte) ; 43 s. `--force` : 4,1 Gio libres pour un seuil de 5, alors que la même finition a pris 1,05 Gio au plus le 6 décembre |
| Contrôle Godot | `chantrea-3d export rdpoint --name "Seals with globe & heart"` | les deux GLB chargés, textures lues |
| Nom, ville, position | repris de la fiche de la révision 1 | position OpenStreetMap à ±2 m (nœud du monument), ville Kampot ; aucune requête réseau |
| Recette 3D Buggy | `chantrea-3d recipe rdpoint --kind rdpoint --refresh-game` | 185 pièces, coût 2 272, F 0,997 à 3 % ; construite par le jeu (`3088fa3`), 185 gardées ; 107 s, 1,79 Gio |
| Publication | `chantrea-3d publish rdpoint --replace` | bibliothèque, recette comprise |
| Envoi | `chantrea-3d send rdpoint` | révision 2 ; commits `db7632a` (réponse « taken » de l'éditeur à la révision 1) et `30be8e3`, poussés sur le dépôt privé |

**Défaut trouvé et corrigé** : la finition retire `export/metadata.json`, puisque ses GLB changent. L'export suivant n'avait donc plus de fiche dont reprendre le nom OpenStreetMap, la ville et la position choisie : il retombait sur le GPS des photos (±16 m) et sur l'identifiant de l'objet. Le 6 décembre, l'interface avait refait la requête OpenStreetMap ; la commande, elle, ne le faisait pas. L'export reprend désormais ces champs dans la fiche publiée quand celle de l'export manque (`_previous_meta` dans `tools/chantrea_3d.py`, test ajouté). **102 tests réussis, 1 sauté.**

Galerie republiée (4,77 m). Batterie : 95 % au début, 93 % à la fin.

À faire dans l'éditeur de circuits : prendre la révision 2 (le circuit test5 a la révision 1, 4 % plus grande).

---

## 2026-12-10, 18 h 00 à 18 h 15 — Bilan du 6 décembre ; hauteur de référence du scooter corrigée

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Demande : « continue de suivre la roadmap ». KODAK rebranché à 18 h 00 ; le noyau signale de nouveau un volume « not properly unmounted » (même message que le 5 décembre ; rien à signaler à la lecture).

**Ce qui s'est fait le 6 décembre, dans l'interface, sans session Claude** (relevé sur le disque) :

| Heure | Étape |
|---|---|
| 08 h 37 | Une photo du scooter blanc contre le socle (photo de téléphone, 1994 × 1496) située dans le modèle : 384 points cohérents, 0,6 px |
| 08 h 41 | Six mesures de hauteur : quatre jusqu'aux rétroviseurs (4,27 à 4,93 m), deux d'après les pneus (5,42 et 6,10 m) |
| 08 h 43 | Finition à l'échelle : **4,98 m** au-dessus du sol (moyenne des six), boîte de 5,52 × 4,71 × 4,93 m ; publié dans la bibliothèque |
| 08 h 45 | Recette 3D Buggy : 185 pièces, toutes gardées par le jeu |
| 08 h 46 | Envoi à l'éditeur (révision 1) ; pris à 08 h 50, posé sur le circuit test5 (commits du site du 6 décembre) |

Le côté manquant n'a pas été photographié : le modèle a toujours 22 photos.

**Défaut trouvé et corrigé** : dans « Mesurer sur une photo », la hauteur de référence d'un objet de la bibliothèque était la hauteur de sa boîte (`size.y`). Pour le scooter, c'est 1,032 m, car le bas des pneus (4,6 cm) est coupé avec le sol ; son sommet est à 1,076 m du sol. Or on clique le point où la roue touche le sol : toute mesure faite avec le scooter sortait **4,3 % trop petite**.

- `exporters/library.py` : la fiche porte `height_above_ground` (le `top_above_ground` de la finition), et l'index aussi ; `height_above_ground(meta)` la retrouve pour les fiches plus anciennes, d'après l'échelle quand elle a été donnée par cette hauteur.
- `gui/server.py` : l'index d'avant cette date est complété au vol d'après la fiche.
- `gui/index.html` : la référence « hauteur totale » est la hauteur au-dessus du sol (scooter 1,076 m, rond-point 4,98 m) ; avertissement quand les mesures s'écartent de plus de ±8 % ; aide et `docs/GUIDE_PRISE_DE_VUE.md` corrigés (rétroviseur proche puis lointain, pas de petite référence).
- `tools/build_gallery.py` : la galerie donne la hauteur au-dessus du sol.
- Test ajouté (`tests/test_cli.py`). **101 réussis, 1 sauté.**

**Hauteur du rond-point, revue** :

- Rétroviseur proche et rétroviseur lointain s'écartent de ±6 % dans des sens opposés : le sommet cliqué n'est pas sur la verticale du pied (la roue est au milieu, les rétroviseurs de part et d'autre). Leur moyenne est juste au premier ordre.
- Les deux mesures d'après les pneus (0,56 m, environ 130 px sur la photo) sont hors de la série, et elles tirent la moyenne vers le haut.
- Moyenne des quatre mesures aux rétroviseurs, référence corrigée : **4,78 m**. Mes propres clics sur la même photo (pieds des deux roues, deux rétroviseurs) donnent **4,75 m**. Estimation retenue : **4,77 m environ**, soit 4 % de moins que les 4,98 m publiés.
- Recoupement : à 4,98 m, l'appareil des 22 photos du tour est à 1,47 m du sol en médiane (1,41 à 1,55) ; à 4,77 m, il serait à 1,41 m. Les deux valeurs sont plausibles pour un téléphone tenu debout : ce contrôle ne départage pas les deux échelles.
- L'empattement mesuré au sol (pieds des deux roues) donne 1,02 m dans le modèle publié, au lieu d'environ 1,23 m. Une mesure au sol vue de biais dépend beaucoup du plan du sol : elle n'est pas retenue.

Rien n'est refait sans accord : refaire la finition à 4,77 m, la recette, la publication et un envoi en révision 2.

Galerie « Modèles Chantrea » republiée avec le rond-point à l'échelle (étape 6 de la feuille de route). Disque interne : 161 Gio libres ; KODAK : 351 Gio.

Effets de bord : aucun (la galerie recopie les aperçus existants, sans rendu).

---

## 2026-12-05, soir — Envoi sur GitHub

Demande : « commit, push, on reprend demain matin cette session ». Commit `da10d79` sur `main` de `stefan-cambodia/3dfactory`, poussé : 47 fichiers, 100 tests réussis. Vérifié avant l'envoi : aucun nom ni e-mail. La seule position réelle, celle du rond-point dans l'exemple de paquet de `docs/PROMPT_EDITEUR_CIRCUITS.md`, a été remplacée par une position inventée.

---

## 2026-12-05, soir — Mesure sur photo sans erreur de perspective

**Installations : aucune. `sudo` : non utilisé. Suppressions : ma fiche d'essai `workspace/rdpoint/photos_situees/` ; aucune mesure enregistrée sur le rond-point.**

Demande : « ok continue ». Point 10 de la feuille de route, choisi parce qu'il sert dès les photos de demain matin.

**Le défaut corrigé** : la mesure « par rapport de longueurs » suppose le scooter à la même distance de l'appareil que le monument. À 8 m, un scooter garé 1 m devant paraît 14 % trop grand.

**La méthode** (`processing/photogrammetry/photo_in_model.py`, commande `situate`) :
1. La photo est préparée comme celles de l'objet. Ses points SIFT sont extraits par COLMAP dans une base temporaire ; la base de l'objet n'est que lue.
2. Ils sont appariés aux points des photos du modèle qui ont un point 3D (test de Lowe 0,8). La position de l'appareil en sort par `pycolmap.estimate_and_refine_absolute_pose`, avec la caméra de la reconstruction, tournée si la photo est en portrait.
3. Dans le repère du modèle fini (`output_from_reconstruction` de la finition : sol en z = 0), le pied cliqué est l'intersection de son rayon avec le sol ; le sommet, le point de la verticale du pied le plus proche de son rayon. L'échelle est (taille réelle) / (taille dans le modèle), et la hauteur du monument s'en déduit, **sans le cliquer**.

**Vérifié sur le rond-point**, en situant deux de ses photos sans qu'elles s'aident d'elles-mêmes :

| Photo | Points cohérents | Écart de position | Écart d'angle | Hauteur retrouvée | Longueur au sol |
|---|---|---|---|---|---|
| 07:16:01 | 670 sur 1 836 | 0,02 mm pour 3,9 m (0,00 %) | 0,002° | −0,01 % | −0,01 % |
| 07:17:18 | 2 310 sur 3 669 | 1,1 mm pour 4,3 m (0,02 %) | 0,009° | −0,01 % | +0,03 % |

Environ 16 s par photo, HEIC d'origine compris. Dans l'interface (Chrome, Playwright) : « Situer la photo dans le modèle » dans l'outil de mesure, puis un clic sur le pied et un sur le sommet. On retrouve la valeur attendue, sans erreur de page. Tests : géométrie sur une caméra fabriquée (scooter devant, à côté, derrière ; matrice avec rotation et échelle ; caméra en portrait) : **100 réussis, 1 sauté**.

**Pas encore essayé** : sur de vraies photos du scooter. La précision réelle dépendra des clics (le point où la roue touche le sol) et de la planéité de la chaussée. Un scooter noir est déjà garé contre le socle sur les photos du 5 décembre, mais ce n'est pas celui du catalogue : sa hauteur est inconnue.

---

## 2026-12-05, fin d'après-midi — Vidéos GoPro : image redressée, import d'un tour filmé

**Installations : aucune. `sudo` : non utilisé. Suppressions : mes dossiers et images d'essai sur KODAK (`cache/_essai_video_rdpoint`, deux images de `input/images-video`).**

Demande : « vois ce que tu pourrais faire avec les vidéos, il y en a plein sur le disque KODAK, filmées en scooter avec la caméra sur ma poitrine ». Puis « ok » à la proposition : d'abord tirer une image d'une vidéo, puis accepter les vidéos GoPro.

**Constat, en lecture seule :**
- `KODAK/Videos` et `cambosdia` : environ 12 h de 4K, toutes d'une GoPro **LIT HERO**, objectif « Wide ». **Pas de GPS** : le flux GPMF n'a que le gyroscope et l'accéléromètre.
- Le projet cambodia/phlov traite déjà ces balades : images, trajet d'après les photos de téléphone, arrêts, masque du guidon. Je n'y ai rien écrit.
- **Essai** sur la balade de Kampot du 29/11 (`~/kampvid/GX010078.MP4`), qui passe deux fois au rond-point au globe selon la trajectoire de phlov. Images tirées dans un dossier d'essai, puis effacées.
  - Au premier passage, le monument n'apparaît pas : la trajectoire ne repose que sur 9 positions.
  - Au second, présent seulement en copie 640 × 480, il est petit, loin et vu d'un seul côté.
  - Le guidon et les mains masquent la moitié basse de l'image.
  - **Conclusion : on ne modélise pas un monument croisé en roulant.**

**Construit :**

| Fichier | Ajout |
|---|---|
| `processing/image_analysis/lens.py` (nouveau) | Polynôme d'objectif GoPro lu par exiftool (`PolynomialCoefficients` r0…r10, `LensProjection` GPRO). θ = Σ cᵢ rⁱ, avec r normalisé par la demi-diagonale ; vérifié à l'œil sur des images 4:3 (Kampot) et 16:9 (temple, septembre) : route, façade, troncs et barrière redeviennent droits. Image redressée de même taille, focale = demi-diagonale / c₁ (le centre garde son échelle), environ 98 à 103° de champ horizontal. |
| `processing/image_analysis/video.py` | `grab_frame` : une image pleine définition à un instant donné, redressée si GoPro, avec sa fiche `.json`. L'import vidéo redresse les GoPro (`--no-undistort` pour s'en passer) et peut couper le bas de l'image (`--crop-bottom`, caméra sur la poitrine). |
| `tools/chantrea_3d.py` | Commande `frame <vidéo> --at <s> [--raw] [--out]`. Les images vont dans `input/images-video/` du disque de données. Environ 11 s pour une image 4K. |
| `gui/server.py`, `gui/index.html` | Bouton et dialogue **« Image d'une vidéo… »** : choix de la vidéo, curseur et pas de ±0,2, 1 et 10 s, aperçu par la copie basse définition de la GoPro (`GL…LRV`), image pleine définition tirée de `GX…MP4`, puis « Générer un modèle depuis cette image… », qui ouvre « Générer » avec l'image choisie. Case « caméra sur la poitrine » dans « Nouvel objet ». |
| Tests | Redressement (valeurs calculées à la main), coupe du bas, image d'une vidéo sans GoPro, options de l'import, couple LRV et MP4 : **93 réussis, 1 sauté**. Dialogue essayé dans Chrome par Playwright, sans erreur. |

**Pas encore essayé** : un vrai tour filmé à la GoPro (ou au téléphone) jusqu'au modèle.

**Retour de l'éditeur de circuits** (buggyboy-05) : côté éditeur des étapes 31 et 32 écrit (PR #24 du site, non fusionnée). Il a vérifié les cinq cas partagés et le vrai rond-point (même requête, `node/…`, 9,5 m), sans rien écrire chez nous. L'éditeur ne fait pas de commit. La Factory garde donc ses réponses dans git : à chaque envoi, avant d'écrire, un commit à part « Réponse de l'éditeur : <sorte> (taken|refused) » (`keep_editor_answers`). Test ajouté, toujours 93 réussis.

---

## 2026-12-05, après-midi — Ergonomie et fonctions de l'interface ; mesure de l'échelle ; feuille de route

**Installations : aucune. `sudo` : non utilisé. Suppressions : seulement mes dossiers d'essai sur KODAK et dans le dossier temporaire.**

Demande de l'utilisateur : « demain matin, j'irai faire la photo, trop de monde en journée… continue le reste, travaille l'ergonomie de l'éditeur, ses fonctionnalités, ajoutes-en si utiles aux projets, mets ta feuille de route à jour ».

Ce que les captures montraient :
- l'accueil ne disait rien de l'état des objets ;
- la liste n'avait pas de recherche ;
- la fiche d'un objet empilait cinq cartes sans repère ;
- la légende de la vue 3D débordait ;
- **rien ne permettait de mesurer**, alors que l'échelle du rond-point en dépend.

| Fichier | Changement |
|---|---|
| `gui/index.html` | **Accueil « Atelier »** : par objet, ce qui reste à faire (échelle inconnue, côté peu photographié, recette, position, publication), lots inutilisables repliés, bibliothèque par ville, derniers calculs avec durée et batterie ; le titre y ramène. **Recherche** dans la liste (nom, identifiant, ville, sans accents). **Règle 📏** dans la vue 3D : deux clics donnent une distance ; avec sa distance réelle, elle propose la hauteur réelle à la finition. **« 📐 Mesurer sur une photo… »** : référence connue (objets mesurés de la bibliothèque, le scooter : 1,032 m de haut, 1,870 m de long, ou une longueur saisie), deux segments à cliquer et à ajuster, plusieurs mesures, moyenne et écart, résultat porté au formulaire de la finition ; photo de l'objet ou du disque. **Côté peu photographié** : bandeau avec l'angle et les deux photos qui le bordent. **« Ajouter des photos… »** sur la fiche. Raccourcis vers les cartes. Note d'échelle sortie de la légende. **Fin de calcul** annoncée : titre de l'onglet et notification du bureau si acceptée. Estimation de durée avant la reconstruction. Guide de prise de vue dans l'aide. Icône d'onglet intégrée. |
| `gui/server.py` | Résumé d'objet : échelle connue, recette, position, angle manquant, ville. `POST /api/measures` : mesures gardées dans `workspace/<objet>/mesures.json`, contrôlées (50 au plus, nombres finis, façon `photo` ou `3d`). **Historique des calculs gardé** dans `logs/gui/history.json` (60), avec durée et batterie au début et à la fin. |
| `processing/photogrammetry/colmap_sfm.py` | La couverture nomme les deux photos qui bordent le plus grand trou (`gap_between`). Recalculé, sans autre changement, pour le rond-point (trou de 83° entre 07:16:40 et 07:17:00) et le scooter. |
| `exporters/circuit_editor.py`, `config/settings.yaml` | Dossier de dépôt **proposé** : `/run/media/stefan/KODAK/editeur-circuits-depot/` (voir plus bas). Un envoi échoue si le disque est absent ; le parent du dossier n'est jamais créé. Remplacement d'un coup vérifié sur l'exFAT de KODAK. |
| `docs/GUIDE_PRISE_DE_VUE.md` (nouveau) | Règles de prise de vue, échelle par le scooter, plan pour le rond-point demain. Les photos avec le scooter ne vont pas dans l'objet, sinon le scooter entre dans le modèle. |
| `docs/FEUILLE_DE_ROUTE.md` (nouveau) | Ce qui vient, dans l'ordre, et ce qui attend l'utilisateur. |
| Tests | Mesures, historique, disque absent. **88 réussis, 1 sauté.** Interface essayée dans Chrome par Playwright : accueil, recherche, règle, mesure sur photo (sans rien enregistrer sur le vrai rond-point), aucune erreur de page. |

**Dossier de dépôt de l'éditeur.** `geomedia/objects/` est abandonné : d'après la session phlov, l'utilisateur veut la boîte « hors git, sur le disque externe ». La session phlov a annulé son commit dans phlov-footage. Je n'y ai jamais rien écrit. Ma proposition, transmise à buggyboy-05 : `/run/media/stefan/KODAK/editeur-circuits-depot/`, un dossier réservé aux paquets, à côté des données de la Factory. **À confirmer par l'utilisateur.** Rien n'y est déposé.

**Suite.** Réponse de l'utilisateur, transmise par buggyboy-05 : « les 2 disk externe et git quand c'est possible et si pas de limitation sur mon compte ».
- Le dossier sur KODAK est retenu.
- `exporters/circuit_editor.py` : si la boîte est un dépôt git, chaque envoi fait un commit des trois fichiers du paquet, puis un push s'il existe un dépôt distant. Un échec de git est signalé sans annuler l'envoi, déjà écrit sur le disque.
- Ni le dépôt ni le dépôt distant ne sont créés. Créer un dépôt **privé** sur le compte GitHub reste la décision de l'utilisateur : jamais dans le dépôt public, car les paquets portent des positions.
- Test avec un dépôt local puis un dépôt distant d'essai : 89 réussis, 1 sauté.
- **Accord de l'utilisateur** (« oui »). Créés :
  - le dossier `/run/media/stefan/KODAK/editeur-circuits-depot/` ;
  - un dépôt git, branche `main`, `core.fileMode=false` sur exFAT ;
  - un `README.md` et un `.gitignore` qui écarte les `*.part` ;
  - le dépôt **privé** `stefan-cambodia/editeur-circuits-depot`, par `gh repo create --private`, avec un premier commit envoyé (`main` suit `origin/main`).
  
  Aucun paquet n'est déposé pour l'instant.
- L'utilisateur lance les étapes 31 et 32 de l'éditeur (« go 31 32 »). À la demande de buggyboy-05 :
  - `*.crswap` (fichiers temporaires de Chrome) est ajouté au `.gitignore` de la boîte ;
  - **le paquet d'essai du scooter est déposé** (`send scooter --no-landmark` : révision 1, 161 pièces, sans position), commité (`e806019`) et poussé ;
  - format noté dans `exporters/circuit_editor.py` : l'éditeur ne réécrit que les lignes `status` et `taken` du premier niveau.

---

## 2026-12-05, 13 h 30 — Boîte de dépôt déplacée dans la médiathèque

Décision de l'utilisateur (« oui ») : la Factory dépose les objets pour l'éditeur de circuits dans `~/videcode/phlov-footage/geomedia/objects/`, comme l'éditeur le proposait.
- **Changé** : `config/settings.yaml` (`circuit_editor.inbox`), la docstring de `exporters/circuit_editor.py`, `README.md` et `docs/PROMPT_EDITEUR_CIRCUITS.md` (l'accès passe par Chrome, sans relais).
- **Pas encore fait** : aucun paquet n'est déposé, et le dossier `geomedia/objects/` sera créé au premier envoi.
- **À savoir** : la médiathèque est un dépôt git privé, où `geomedia/objects/` n'est pas exclu ; les paquets y apparaîtront comme fichiers nouveaux. Je ne touche ni à son `.gitignore` ni à ses fichiers ; c'est à la session de l'éditeur, ou à l'utilisateur, de décider s'ils sont suivis.
- L'ancien dossier `~/.local/share/editeur-circuits-depot/` n'a jamais reçu de paquet réel : rien à déplacer.
- Tests : 85 réussis, 1 sauté.
- Réponse de buggyboy-05 :
  - la feuille de route le dit, dans l'étape 31, PR n° 22 du site, en attente de fusion ;
  - pour git, il recommande à l'utilisateur d'exclure `geomedia/objects/` (une ligne dans `geomedia/.gitignore`), parce que c'est une boîte de transit que `send` sait refaire ;
  - il ne touche pas à phlov-footage, moi non plus.

---

## 2026-12-05, 13 h 00 à 13 h 30 — Réponse de l'éditeur de circuits ; cas d'essai partagés du placement

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Réponse de buggyboy-05 :
- les deux ajouts sont devenus les étapes 31 (recevoir les objets) et 32 (recaler sur OSM) de la feuille de route de l'éditeur, dans la PR n° 21 du dépôt du site, non fusionnée ; c'est l'utilisateur qui fusionne et lance les étapes ;
- le format du paquet v1 lui convient ;
- pour l'accès à la boîte, il propose `geomedia/objects/` dans la médiathèque plutôt que le relais. L'éditeur y lit et y écrit déjà par Chrome, et l'éditeur publié le pourrait aussi, alors que le relais n'existe que dans la page installée et voudrait un secret. **Décision laissée à l'utilisateur** ; en attendant, la boîte reste `~/.local/share/editeur-circuits-depot/` ;
- il a demandé des cas d'essai partagés pour que son portage JavaScript tombe au même point que la Factory.

Changements :

| Fichier | Changement |
|---|---|
| `processing/osm_snap.py` | Départage écrit : à distance égale (arrondie à 0,1 m), le rang de l'étiquette dans `KINDS`, puis node < way < relation, puis le plus petit identifiant. Avant, l'ordre de la réponse d'Overpass départageait. Formule de distance documentée (plane, équirectangulaire locale). |
| `tools/make_geo_cases.py`, `tests/cases/geo/*.json` (nouveaux) | 5 cas inventés autour d'un point fictif, sans aucune position de photo réelle, puisque le dépôt est public. Chacun a ses entrées (photos, réponse Overpass) et son résultat attendu (position, incertitude, texte de requête, candidats ordonnés, élément retenu). |
| `tests/test_geo_cases.py` (nouveau) | La Factory tenue à ces cas. Suite : **85 réussis, 1 sauté**. |
| `exporters/circuit_editor.py` | Refuse une sorte hors `[a-z0-9_]{1,48}` (règle de l'éditeur). |
| `docs/PROMPT_EDITEUR_CIRCUITS.md` | Précisions : distance, arrondis, ordre, seuil, cas partagés. |

« scooter » n'est le nom d'aucune sorte connue de l'éditeur : pas de conflit.

---

## 2026-12-05, 12 h 45 à 13 h 00 — Crédit « Chantrea Systems » ; feuille de route envoyée à buggyboy-05

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Décisions de l'utilisateur :
- « crédit Chantrea Systems » ;
- « envoie à buggyboy-05 ce qu'il doit ajouter à sa roadmap » ;
- « rond-point plus tard, te fournir une photo avec le scooter à côté » : la hauteur du rond-point se mesurera d'après un scooter garé à côté (Honda Wave 110, 1,87 m de long).

**Crédit** :
- `config/settings.yaml` : `credit: Chantrea Systems` ;
- dans les recettes, champ `by` (40 caractères au plus, prévu par le format des circuits) et date `updated` ;
- dans le paquet envoyé à l'éditeur (`credit`, `recipe.by`) ;
- dans la fiche et le catalogue de la bibliothèque, à la publication.

Les recettes déjà faites recevront le crédit à leur prochaine réécriture ; le paquet l'ajoute de toute façon.

Tests : 79 réussis, 1 sauté, avec une vérification du crédit dans le paquet.

**Message à buggyboy-05** (même machine), délivré dans sa boîte : les deux ajouts de feuille de route de `docs/PROMPT_EDITEUR_CIRCUITS.md`, résumés.
- Recevoir les paquets de la boîte de dépôt : format v1, prise ou refus avec réponse, accès proposé par le relais `tuiles-osm.py`.
- Recaler les monuments sur OpenStreetMap avec les mêmes règles que la Factory, nom compris.

Pas encore de réponse.

---

## 2026-12-05, 12 h 15 à 12 h 45 — Nom et ville d'après OpenStreetMap ; bibliothèque rangée par ville ; projet de contributions

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Demandes de l'utilisateur :
- « si on connaît le nom de l'objet via OpenStreetMap ou autres, ça doit devenir le nom de l'objet dans notre bibliothèque » ;
- « elle doit aussi pouvoir les classer par villes » ;
- « commence à envisager un [système pour] que d'autres personnes [fassent] modéliser les monuments qu'elles veulent en envoyant leurs photos ».

| Fichier | Changement |
|---|---|
| `processing/osm_snap.py` | Noms des candidats : français, sinon anglais, sinon le nom local ; toutes les langues gardées, et l'identifiant Wikidata s'il existe. `place()` : pays, province, ville et commune d'après les limites administratives d'OSM (`is_in`, environ 40 s, mise en cache par carré de 100 m). Serveur Overpass de secours quand le premier est surchargé (502 reçu ce midi). |
| `tools/chantrea_3d.py` | `locate --osm` donne à l'objet le nom de l'élément retenu (l'ancien nom est gardé dans `name_previous`, l'origine dans `name_source` ; `--keep-name` pour refuser) et cherche la ville ; `--place` cherche la ville seule. `export` garde nom, noms et ville. |
| `exporters/library.py` | Catalogue : `place` (ville, province, pays, commune) et `name_source`. |
| `gui/server.py`, `gui/index.html` | Liste de la bibliothèque rangée par ville (« Lieu inconnu » en dernier) ; lieu et origine du nom dans la fiche ; ville et bouton « Chercher la ville » dans la carte de position, avec une mise en garde (un véhicule prendrait le nom d'un monument voisin). |
| `tests/test_geolocation.py` | Lecture des villes (réponse simulée). Suite : 79 réussis, 1 sauté. |
| `docs/PROJET_CONTRIBUTIONS.md` (nouveau) | Projet à discuter : parcours d'une demande, trois voies d'envoi (lien ou .zip ; par l'éditeur ; formulaire du site avec stockage), droits, crédit, vie privée, capacité, décisions à prendre. |

**Résultats :**
- Rond-point : nom « Seals with globe & heart » (nom anglais d'OSM, `node/…`), à Kampot, province de Kampot, Cambodge.
- Scooter : ville seule, d'après le GPS (pas de recalage OSM : c'est un véhicule) ; republié pour que la ville entre au catalogue.
- Interface redémarrée.

Requêtes sortantes : Overpass (le monument du rond-point, depuis le cache ; zones administratives du rond-point et du scooter), position approchée seulement.

Batterie à 22 % à la fin : plus de calcul lourd.

---

## 2026-12-05, 11 h 00 à 12 h 15 — Position : OpenStreetMap ; envoi direct à l'éditeur de circuits ; consigne pour l'éditeur

**Installations : aucune. `sudo` : non utilisé. Suppressions : seulement ma boîte d'essai, dans le dossier temporaire de session.**

Décision de l'utilisateur : « les 2 méthodes par la factory, pour les futurs jeux ou projets, mais prépare aussi le prompt à envoyer à l'éditeur de circuit de 3D Buggy afin qu'ils puissent aussi le faire, et de la factory pouvoir les envoyer direct à l'éditeur de circuit ».

| Fichier | Ajout |
|---|---|
| `processing/osm_snap.py` (nouveau) | Requête Overpass autour de la position GPS, rayon = incertitude + 25 m, sur rond-point, monument, mémorial, statue, œuvre, fontaine, obélisque, lieu de culte. Pour un anneau, le centre. Le plus proche est retenu d'office seulement s'il est dans l'incertitude. Réponse gardée dans `cache/osm/` ; nom d'application neutre ; mention ODbL dans la fiche. |
| `processing/geolocation.py` | `resolve` : position saisie > élément OpenStreetMap choisi > GPS, ou le choix explicite de l'utilisateur. `landmark` : ligne de `landmarks.js`. La fiche garde les sources (`gps`, `osm`, `manual`), le choix (`pick`) et le cap. |
| `tools/chantrea_3d.py` | `locate <objet> [--osm] [--pick gps\|manual\|node/…] [--at lat,lon] [--heading deg\|route]` et `send <objet> [--no-landmark]`. `export` refait la mesure GPS mais garde le choix fait. |
| `exporters/circuit_editor.py` (nouveau) | Paquet v1 (recette, monument, position et sa source, mesures du modèle, images) déposé d'un coup dans la boîte de dépôt `~/.local/share/editeur-circuits-depot/`, réglable (`circuit_editor.inbox`). La révision monte à chaque envoi ; l'éditeur répond par `status`. |
| `exporters/library.py` | L'entrée du catalogue porte la position, pour tout jeu ou projet. |
| `gui/server.py`, `gui/index.html` | Calculs `locate` et `send`. Carte « Position et éditeur de circuits » sur les objets, les modèles générés et les modèles importés : position et source, lien vers la carte, candidats OpenStreetMap à prendre, retour au GPS, saisie de la position et du cap, « Envoyer à l'éditeur de circuits » (monument fixe ou recette seule), ligne `landmarks.js` en secours. |
| `config/settings.yaml` | `osm.overpass_url`, `circuit_editor.inbox`. |
| `docs/PROMPT_EDITEUR_CIRCUITS.md` (nouveau) | Consigne pour la session de l'éditeur de circuits : lire la boîte de dépôt (proposition : par le relais `tuiles-osm.py`), prendre ou refuser un paquet, et recaler les monuments sur OpenStreetMap avec les mêmes règles que la Factory. |

**Essais réels :**
- **Rond-point** : OpenStreetMap a le monument « Seals with globe & heart » (`node/…`), à 9,5 m de la position GPS (incertitude 16 m), retenu d'office. Précision : de ±16 m à environ ±2 m. Le choix survit à un nouvel export.
- **Scooter** : envoi vers une boîte d'essai, deux fois. Le paquet, les deux images et la révision 2 sont bons ; boîte d'essai effacée ensuite. Rien n'a été déposé dans la vraie boîte.
- Interface redémarrée (aucun calcul en cours) ; carte vérifiée par capture.
- Tests : **78 réussis, 1 sauté** (5 nouveaux ; OpenStreetMap simulé, sans réseau).

Requête sortante : deux requêtes Overpass, la position approchée du rond-point seulement, sous le nom « chantrea-3d-factory/1.0 ».

---

## 2026-12-05, 10 h 30 à 11 h 00 — Seuil de mémoire à 5 Gio ; KODAK réparé ; position des objets par le GPS

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Décisions de l'utilisateur : « ok 5 G », « efface l'indicateur ». Pour la hauteur du rond-point, « on reviendra plus tard ». Et : « si les photos ont les données de géolocalisation, il faut pouvoir les utiliser afin de placer l'objet correctement dans l'éditeur de circuit ».

**Mémoire** : `config/settings.yaml`, `min_available_ram_gb` passe de 6 à 5.

**KODAK**, batterie à 69 %, aucun processus sur le disque :
- démonté ;
- udisks `Filesystem.Repair`, 114 s : `true` ;
- `Filesystem.Check` : `true` ;
- remonté. Le noyau ne signale plus « not properly unmounted ».

**GPS, mesure d'abord** (`gps_fit.py`, dans le dossier temporaire). J'ai recalé les positions des caméras de la reconstruction sur le GPS des photos d'origine :

| | scooter | rond-point |
|---|---|---|
| photos avec GPS | 69/69 | 22/22 |
| positions distinctes | 6 | 3 |
| dispersion | 11 × 9 m | 21 × 20 m |
| échelle tirée du GPS | 0,38 (vraie : 1) | inutilisable |
| centre du GPS à l'objet | 0,3 m | 0,9 m |

Le téléphone (Galaxy A56) garde une position ancienne, puis saute de 13 à 29 m. Le GPS ne donne donc ni l'échelle ni le cap, seulement une position, avec l'erreur du GPS.

**Règle changée, à la demande de l'utilisateur** : la position GPS n'était jamais recopiée. Désormais **une seule position par objet**, celle de l'objet, est calculée et écrite dans sa fiche. Aucune position de photo n'est recopiée, les copies de travail restent sans GPS, et la galerie publique n'en montre aucune.

| Fichier | Changement |
|---|---|
| `processing/geolocation.py` (nouveau) | lit les positions avec exiftool. Position de l'objet = moyenne des positions **distinctes** (une position répétée ne compte qu'une fois). Incertitude = plus grand écart à cette moyenne, 5 m au moins. Pas de cap. Fournit aussi la ligne de `landmarks.js`. |
| `tools/chantrea_3d.py` | `export` écrit `location` dans la fiche. |
| `gui/index.html` | carte « Place dans l'éditeur de circuits » : position, incertitude, lien OpenStreetMap ouvert par l'utilisateur, ligne `landmarks.js` à copier une fois la recette faite. |
| `tests/test_geolocation.py` (nouveau) | 2 tests. Suite : 73 réussis, 1 sauté. |

Ré-export de `rdpoint` (±16 m, 3 positions) et de `scooter` (±8 m, 6 positions). Le scooter publié n'est pas republié.

Rien n'est écrit dans `landmarks.js` (dépôt du site, autre projet) et aucune requête n'est faite vers l'extérieur. Deux suites possibles, en attente de décision :
- recaler la position sur OpenStreetMap, par exemple le centre du rond-point ;
- ajouter la ligne au fichier des monuments.

---

## 2026-12-05, 10 h 05 à 10 h 30 — Galerie des modèles ; l'interface fait toute la chaîne

**Installations : aucune. `sudo` : non utilisé. Suppressions : seulement mes propres fichiers d'essai, listés en fin d'entrée.**

### Galerie « Modèles Chantrea » (second artefact)

Demande : « afficher une capture des modèles que l'on crée ».

`tools/build_gallery.py` (nouveau) lit les fiches du disque de données et écrit `previews/galerie/` sur KODAK (index.html et une capture par modèle). Il écarte :
- les essais (dossiers en `_`) ;
- tout modèle tiré de la médiathèque privée (statue équestre de geomedia).

La page compte 2 modèles mesurés (rond-point, scooter) et 4 générés (hippocampe, trois statues de Kampot). Vérifiée par capture en largeur bureau, puis publiée en artefact privé.

`publish_files` refuse les fichiers de KODAK : la page est copiée dans le dossier temporaire de session, puis publiée.

### Interface : toute la chaîne sans terminal

Demande : « faire toute la chaîne à partir des photos, exporter vers Blender ou la bibliothèque, ouvrir depuis la bibliothèque ou depuis un fichier Blender, de façon autonome ».

Elle savait déjà importer des photos ou une vidéo, analyser, aligner, reconstruire, finir, exporter, publier les objets de photogrammétrie et faire la recette 3D Buggy. Il manquait :

| Fichier | Ajout |
|---|---|
| `blender/scripts/to_obj.py` (nouveau) | Blender sans interface ouvre un .blend (ou importe .glb .gltf .obj .fbx .ply .stl .usd*) et écrit un OBJ : objets visibles seulement, modificateurs appliqués, images de couleur écrites à part. |
| `processing/model_import.py` (nouveau) | Import d'un modèle déjà fait, en quatre temps : conversion ; textures réécrites en JPEG par Pillow, sans profil ICC (Godot) ; finition commune **sans retrait des petits morceaux** (`--min-island-ratio 0`) ; contrôle Godot. La fiche est au format de la bibliothèque, dans `workspace/importes/<id>/export/`. Les unités du fichier sont lues comme des mètres, sauf `--unknown-scale`, `--height` ou `--longest`. |
| `tools/chantrea_3d.py` | Nouvelle commande `model <fichier>`. `publish` accepte aussi le dossier d'un modèle importé ou généré : la fiche de bibliothèque d'un modèle généré est refaite, avec un nouveau contrôle Godot. `import` accepte un .zip. |
| `processing/image_analysis/importer.py` | `extract_zip` : seules les photos sortent, à plat dans un dossier d'attente. Aucun chemin ne sort de ce dossier, les noms en double sont départagés, et la place libre est vérifiée avant. |
| `exporters/library.py` | `publish(meta=…)` publie une fiche fournie ; `generated_metadata` construit celle d'un modèle généré, marqué non mesuré. |
| `exporters/buggy.py` | Un modèle importé en mètres a une échelle connue : la recette n'exige pas de hauteur. |
| `gui/server.py` | Liste `/api/imported`. `POST /api/blender` ouvre Blender avec son interface, détaché du serveur : un GLB du disque de données, ou le fichier d'origine d'un modèle importé. `POST /api/mount` monte KODAK par udisks. Calculs `model` et `publish` par dossier ; le sélecteur montre les .zip et les fichiers 3D. **Bug corrigé** : le nom du journal d'un calcul visant un dossier contenait des « / », et l'écriture du journal aurait échoué. |
| `gui/index.html` | Bouton « Ouvrir un fichier 3D… » et onglet « Importés ». Cartes « Blender », « Bibliothèque d'objets » et « Recette pour 3D Buggy » sur les objets, les modèles générés et les modèles importés ; « Ouvrir dans Blender » dans la bibliothèque. Pour un modèle importé : « Ouvrir le fichier d'origine » et « Réimporter le fichier d'origine ». La puce « disque non monté » monte le disque. Formulaires des cartes alignés, longs chemins coupés. |
| `tools/show_in_blender.py` (nouveau, tiré du dossier temporaire) | Ouvre un ou plusieurs modèles côte à côte dans Blender, en vue « matériau ». |

**Essais réels :**
- Un .blend fait pour l'essai (caisse texturée par une image empaquetée, petite poignée, un objet caché) donne 2 objets, poignée gardée, texture suivie, 1,25 × 0,6 × 1 m. Godot charge les deux GLB, en 11 s.
- Le GLB du scooter réimporté garde 1,871 m de long, en 102 s.
- Sur un disque de données d'essai (KODAK, `cache/_essai_interface`), la publication d'un modèle importé et celle de l'hippocampe généré passent, et un .zip de 3 photos s'importe (le .txt est laissé).
- Par le serveur, « Ouvrir dans Blender » ouvre bien les deux GLB côte à côte.
- Captures de la fiche « importé ».
- Tests : **71 réussis, 1 sauté** (7 nouveaux, dont un avec le vrai Blender).

Serveur de l'interface redémarré (aucun calcul en cours) : l'ancienne fenêtre, avec son jeton périmé, est à refermer.

Incident : `kill $(pgrep -f "gui/server.py --port 8799")` a tué mon propre shell, piège déjà noté. Le serveur d'essai est bien arrêté.

**Supprimé (mes essais uniquement)** : `workspace/importes/essai-caisse`, `workspace/importes/essai-scooter-glb`, `cache/_essai_interface`, et dans le dossier temporaire de session `ziptest/`, `data/` et les profils Chrome.

Reste ouvert :
- l'adaptateur Cambodia Rally (« à écrire » dans la configuration) ;
- l'échelle du rond-point ;
- le seuil de mémoire ;
- l'indicateur de KODAK.

---

## 2026-12-05, 9 h 42 à 10 h 05 — Réveil : KODAK vérifié ; rond-point modélisé (sans échelle)

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Réveil à 9 h 42, batterie à 100 %. KODAK est resté monté pendant la veille.

**Vérification de KODAK**, sans `sudo` :
- `udisksctl unmount -b /dev/sda1` ;
- puis udisks `Filesystem.Check` (en lecture seule) par `gdbus`, 110 s : **`true`, volume cohérent** ;
- remonté avec `udisksctl mount`. Le catalogue et le scooter sont lisibles.

exFAT affiche encore « not properly unmounted » au montage : une vérification en lecture seule ne remet pas l'indicateur à zéro. Il faudrait `Filesystem.Repair`, qui écrit sur le disque ; non lancé, en attente de ta décision.

**Rond-point `rdpoint`** :
- Reconstruction avec `--force` (5,9 Gio disponibles pour un seuil de 6), sous la nouvelle surveillance de la batterie : 890 s en tout.
- Alignement **22/22** en 186 s (erreur 0,9 px), nuage dense 610 s, maillage 44 s, texture 35 s. 3,1 Gio au plus.
- Un secteur de **83°** n'est vu par aucune photo.
- Le retrait du sol garde 1 morceau (453 000 faces) ; la règle du cercle des caméras n'a rien eu à écarter.
- Texture : 4,0 % de zones noires.
- Finition et export **sans échelle** : 2,65 × 2,37 × 2,26 unités. Godot accepte les deux GLB (452 834 et 4 999 triangles).
- Aperçu : panneau en cœur lisible, globe, un dauphin, socle rouge. Second dauphin peu net (secteur non photographié), dessus du socle bruité (photos prises au ras de la chaussée), un morceau de moto garée à droite.
- Ouvert dans Blender sur l'écran.

Pendant ce calcul, odoo-fb faisait tourner une génération Docker et sa suite de tests : 4,3 Gio disponibles, échange en zram presque plein (0,35 Gio libre), charge moyenne de 21. Aucun arrêt du noyau pour manque de mémoire.

Incident de ma part : `pkill -f "journalctl -k -f -n 0"` a tué mon propre shell (code 144). C'est le piège déjà noté ; seule la finition, lancée dans la même commande, n'est pas partie. Relancée ensuite.

---

## 2026-12-05, 7 h 50 à 8 h 05 — Scooter : premier vrai objet modélisé ; le décor hors du cercle des caméras est écarté

**Installations : aucune. `sudo` : non utilisé.** Suppressions : les sorties du retrait du sol et de la texture du scooter (`sfm/dense/mvs/scene_mesh_object.*`, `scene_texture*`), produites par la chaîne, pour les refaire.

Reconstruction du scooter terminée en 56 min (nuage dense 35 min, maillage 3,5 min, texture 3 min ; 4,3 Gio au plus), batterie 78 → 35 %.

**Défaut trouvé sur ce premier objet réel.** La première finition donnait 7,3 × 5,3 m au sol. Le retrait du sol avait gardé deux morceaux : le scooter (672 000 faces, à moins de 1,7 unité du point visé) et le décor (550 000 faces, de 2,7 à 52 unités), gardé parce qu'il dépassait 2 % de la taille du morceau principal. Les caméras tournaient à 2,8 à 4,5 unités. Correction dans `processing/segmentation/ground.py` : un morceau dont la distance médiane à l'axe vertical du point visé dépasse 75 % de celle de la caméra la plus proche est écarté (`ring`, noté dans le rapport, avec `dropped_outside_ring`). Test ajouté (`test_big_scenery_outside_the_camera_ring_is_dropped`). Retrait du sol et texture refaits en 2 min 14 s : 1 morceau gardé, 1,5 % de texture noire.

| | |
|---|---|
| Échelle | hauteur au-dessus du sol 1,076 m (milieu des hauteurs publiées des Wave 110, 1 071 à 1 081 mm) |
| Recoupement | **longueur obtenue 1,870 m** (publiée : 1 870 à 1 921 mm) ; largeur 0,73 m (publiée : 0,69 à 0,71) |
| Boîte englobante | 1,870 × 1,032 × 0,726 m : le bas des pneus (≈ 4,6 cm) est coupé avec le sol |
| Godot | deux GLB acceptés (671 726 et 5 000 triangles, texture 1024) |
| Aperçu | scooter reconnaissable : carrosserie, selle, moteur, échappement, roues à rayons, rétroviseurs |
| Recette 3D Buggy | 161 pièces, coût 1 968, F 0,71 à 1 % et 1,0 à 3 %, 59 s ; le jeu garde les 161 pièces, 5 capsules de collision. Les roues ajourées deviennent des blocs pleins. Face avant le long de X : `--turn` à régler si le jeu doit la tourner vers la route. |

Modèle ouvert dans Blender sur l'écran, à la demande (« show blender »), par un script du dossier temporaire de session.

À 8 h 10, à ta demande (« oui ») : `chantrea-3d publish scooter --category vehicules`. Dans `library/objects/scooter/` : les deux GLB (78 Mo et 1 Mo), l'aperçu, la fiche et la recette 3D Buggy (`buggy/`) ; l'entrée du catalogue `index.json` nomme la recette. La fiche ne contient aucun chemin personnel. La plaque d'immatriculation est lisible dans la texture.

Vers 08 h 18, à ta demande : les trois autres sessions prévenues (odoo-fb, buggyboy-05, security-ed) ; odoo-fb s'est mise au repos (travail commité, sa génération Docker reprend au réveil) ; `sync`, puis `systemctl suspend`, batterie à 25 % environ. Aucun calcul de la Factory en cours. Au réveil : reconstruction de `rdpoint`.

---

## 2026-12-05, 6 h 40 à 7 h 50 — Adaptateur 3D Buggy ; surveillance de la batterie ; scooter et rond-point

**Installations : aucune. `sudo` : non utilisé. Suppressions : seulement des fichiers que j'avais créés (essais dans `cache/buggy_check/`).** Recherche web : dimensions publiques de la Honda Wave 110, sans aucun identifiant.

### Adaptateur 3D Buggy (demande : « adaptateur 3d buggy »)

Les deux questions en attente (binaires dans le dépôt du jeu, branche dédiée) ne se posent plus. Le 4 décembre, une autre session a mis en place, à ta demande, une autre voie (feuille de route de l'éditeur, étape 28). Le jeu ne charge aucun GLB. `tools/circuit-editor/recipes/from_mesh.py`, dans le dépôt du site, réécrit un modèle de la Factory en « recette » de 190 pièces au plus. Le jeu construit cette recette lui-même ; tu l'as validée sur la statue du parc (« oui »). L'adaptateur suit donc cette voie, **sans rien modifier au jeu ni à l'éditeur**.

| Fichier | Changement |
|---|---|
| `exporters/buggy.py` (nouveau) | `make_recipe` lance `from_mesh.py` là où il est (chemin dans `config/settings.yaml`, `godot.targets[3d_buggy].recipe_tool`) et range `export/buggy/recipe.json` (avec `"v": 1` : le même fichier se colle dans l'atelier et se lit par le jeu), `recipe_report.json` et `recipe.png`. Sa fiche reçoit un bloc `adapters.3d_buggy` : sorte, pièces, coût, score F, révision du script, durée, mémoire. Il faut une hauteur (`--height`) quand le modèle n'a pas d'échelle mesurée. `check_in_game` fait construire la recette par `tools/recipe_check.gd` du jeu, sur une **copie de `main` du jeu** (`git archive`, puis import Godot sans interface) rangée dans `cache/buggy_check/` de KODAK. Le dossier de travail du jeu n'est pas touché, car d'autres sessions y travaillent. `carry_over` : une recette faite avant que le modèle soit refait ne suit pas dans la nouvelle fiche. |
| `tools/chantrea_3d.py` | commande `recipe <id ou dossier> [--height] [--name] [--kind] [--turn] [--no-game-check] [--refresh-game]` ; l'étape `export` garde une recette encore valable |
| `tools/generate_from_photos.py` | idem pour la fiche d'un modèle généré |
| `exporters/library.py` | la publication copie `buggy/` si la fiche la tient pour valable, et l'enlève sinon |
| `gui/server.py`, `gui/index.html` | carte « Recette pour 3D Buggy » (objets et modèles générés) : mesure, contrôle par le jeu, image, bouton « Copier la recette » ; tâche `recipe` |
| `tests/test_buggy.py` (nouveau), `tests/test_gui.py` | 9 tests de plus |

Essai sur le rocher de l'essai vidéo (échelle mesurée) : 152 pièces, coût 1 980 sur 3 000, F 0,36 à 1 % et 1,0 à 3 %, 58 s, 1,6 Gio au plus. Le jeu (3D Buggy `3088fa3`) garde les 152 pièces : 1 980 triangles, 16 capsules de collision. Copie du jeu : 250 Mo, plus 221 Mo d'import Godot (38 s). Premier essai du contrôle : 0 recette lue, car `from_mesh.py` n'écrit pas le champ `v` ; d'où le `"v": 1` ajouté.

### Surveillance de la batterie pendant une reconstruction (demande : « oui »)

Constat, d'après la configuration et le journal du système :
- veille automatique désactivée (KDE) ;
- UPower agit à 2 % (`CriticalPowerAction=Auto`) ;
- échange en zram seulement et pas de paramètre `resume` : pas de mise en veille prolongée possible, donc l'action à 2 % serait très probablement un arrêt net.

| Fichier | Changement |
|---|---|
| `processing/power_watch.py` (nouveau) | relevé toutes les 30 s, sans effet sur secteur. Sous `stop_battery_percent` (15) : aucune étape ne commence. Sous `kill_battery_percent` (8) : l'outil en cours est arrêté. Si rien d'externe ne tourne (pycolmap), le processus se termine (code 75) après avoir enregistré son rapport. |
| `processing/photogrammetry/openmvs.py` | conteneurs nommés (`docker kill` possible) ; étape arrêtée : son produit partiel est effacé, pour qu'il ne passe pas pour fini à la relance |
| `processing/photogrammetry/colmap_sfm.py` | arrêt entre extraction, appariement, reconstruction et correction ; marqueurs `.extraction_done`, `.mapping_running`, `.undistort_running` (une étape coupée est refaite, l'extraction finie n'est pas refaite) |
| `tools/chantrea_3d.py`, `config/settings.yaml`, GUI | surveillance active pendant `reconstruct` ; message et code 75 ; l'interface dit quand et pourquoi la reconstruction s'est arrêtée |
| `tests/test_power_watch.py` (nouveau) | 7 tests. Suite complète : 63 réussis, 1 sauté. |

La reconstruction du scooter, lancée avant ce code, n'en profite pas : une surveillance externe applique les mêmes seuils à son conteneur OpenMVS.

**KODAK n'est pas sain.** Cette nuit à 1 h 07, machine éveillée, le disque s'est déconnecté (`usb 4-2: USB disconnect`, `Buffer I/O error on dev sda1 … lost sync page write`). Au montage de ce matin, exFAT a signalé : « Volume was not properly unmounted. Some data may be corrupt. » Cause inconnue (câble ou alimentation USB ?). Aucune vérification n'a encore été faite : il faut démonter le disque, donc attendre la fin des calculs.

### Scooter (Honda Wave 110) et rond-point

- `scooter-1-001.zip` décompressé dans `cache/zip/scooter-1-001/` (164 Mo). Objet `scooter` : 69 HEIC, toutes nettes (flou médian 0,26 px), un tour complet, hauteur de prise basse (élévation −14° à −1°). La plaque d'immatriculation est lisible.
- Reconstruction lancée avec `--force` : 5,5 Gio disponibles pour un seuil de 6, le reste étant pris par les autres programmes ; la chaîne se plafonne à 4,9 Gio. Alignement : **69/69 photos**, 19 622 points, erreur 1,38 px, 837 s, dont 626 s d'extraction avec 2 fils.
- Échelle prévue : hauteur hors tout publiée pour les Wave 110, **1 071 à 1 081 mm** selon les versions (1000PS, Ultimatespecs, Bikez), à condition que les rétroviseurs soient reconstruits. Recoupement par la longueur : 1 870 à 1 921 mm.
- `rdpoint-1-001.zip` décompressé dans `cache/zip/rdpoint-1-001/` (44 Mo). Objet `rdpoint` : 22 photos nettes (flou médian 0,07 px) d'un monument de rond-point (globe tenu par deux dauphins, panneau en cœur, socle rond), un tour complet ; des motos garées contre le socle changent d'une photo à l'autre. Reconstruction en attente de la fin du scooter.

Effets de bord : copies du jeu dans `cache/buggy_check/` de KODAK et dans `workspace/_essai_cli/cache/buggy_check/` (environ 470 Mo chacune) ; planches de photos dans le dossier temporaire de session.

---

## 2026-12-05, 6 h 10 à 6 h 40 — TRELLIS.2 en attention exacte : l'attention rapide mise hors de cause

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Demande : « reprise ». Chantier en attente depuis la veille : TRELLIS.2 en attention exacte, à lancer batterie chargée. Batterie à 98 %. KODAK n'était plus monté : `udisksctl mount -b /dev/sda1`.

Commande, même vue (synthèse à 135°, `view_006.jpg`), même graine (42) et même résolution (512) que l'essai du 4/12 :

`.venv-gen/bin/python -B -u tools/generate_from_photos.py …/_essai_synthetique_3/images/view_006.jpg --engine trellis --attention exact --out …/workspace/_essai_generatif_trellis_vue135_exact`

`trellis-cli` a bien reçu `--no-fa`, et la ligne « FlashAttention precision » est absente de son journal.

| | Attention rapide (4/12) | Attention exacte (5/12) |
|---|---|---|
| Calcul TRELLIS.2 | 722 s | 581 s |
| Mémoire du processus, au plus haut | 0,9 Gio | 0,89 Gio |
| Mémoire disponible de la machine | 5,4 → 3,7 Gio | 6,7 → 5,1 Gio |
| Batterie | ≈ 1 %/min | 98 → 90 % en 10 min (finition comprise) |
| Godot | deux GLB acceptés | deux GLB acceptés (144 591 et 4 999 triangles, texture 1024) |
| Inclinaison trouvée au recalage libre | 54° | 53,9° |
| Posé tel quel : précision médiane, F-score à 5 % | 11,6 cm, 0,49 | 11,3 cm, 0,49 |
| Orientation libre : précision médiane, F-score à 5 % | 6,7 cm, 0,76 | 6,8 cm, 0,75 |
| Saturation moyenne de la texture (photo : 73) | 97 | 108 |

Lecture : forme, pente et écarts sont les mêmes à la mesure près, et les couleurs ne se rapprochent pas de la photo. **La pente de 54° et la saturation ne viennent pas de l'attention rapide** : elles tiennent au modèle et à cette vue de synthèse. Le mode par défaut reste l'attention rapide. Contrairement à la documentation de trellis.cpp (environ 2,7 fois plus lent), le mode exact n'a pas été plus lent ici ; je ne l'explique pas, et une seule mesure de chaque côté ne suffit pas à dire qu'il est plus rapide.

Le redressement des modèles générés reste donc à faire autrement ; sur de vraies photos, les modèles sont sortis debout (journal du 4/12 au soir).

Sorties sur KODAK : `workspace/_essai_generatif_trellis_vue135_exact/` (68 Mo, dont `truth_report.json` et `raw/run_stdout.log`).

Effets de bord : journal du calcul dans le dossier temporaire de session, recopié dans le dossier de sortie.

---

## 2026-12-04, 22 h 30 à 23 h 15 — Version jeu cuite : nouveau dépliage et texture neuve

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Demande : « commence les 2 chantiers » (le dépliage et la cuisson, puis TRELLIS.2 en attention exacte).

### Chantier 1 : dépliage et cuisson, fait

Avant, la version jeu était le modèle décimé avec ses UV d'origine. Chez OpenMVS, ces UV sont découpées en centaines d'îlots, et la décimation abîme leurs coutures.

| Fichier | Changement |
|---|---|
| `blender/scripts/finish_mesh.py` | `_bake_game`, utilisé par défaut (`--game-uv bake`). Étapes : copie décimée ; dépliage neuf (Smart UV Project, 66°) ; cuisson Cycles sur le processeur, couleur diffuse seule, du modèle complet vers la copie ; texels non atteints repérés par une couleur de départ, puis remplis ; JPEG écrit par Pillow (sans le profil ICC que Godot refuse). Le matériau d'origine est copié, avec sa rugosité et son spéculaire : un matériau neuf rendait le modèle plus clair de 8/255. En cas d'échec de la cuisson, la finition reprend l'ancienne méthode et le note dans `bake_error` (vérifié en provoquant un échec). `--game-uv keep` force l'ancienne méthode. |
| `exporters/library.py` | la fiche dit comment la texture de jeu a été faite (`pipeline.game_texture`). |

Mesures : rendus sous 4 angles de la version jeu, comparés à ceux du modèle complet ; écart moyen par pixel, sur 255.

| Modèle | Ancienne version jeu | Version cuite | Temps de la cuisson |
|---|---|---|---|
| Rocher (essai vidéo) | 3,05 | 1,19 | 9 s (dépliage 7 s, cuisson 0,8 s) |
| Hippocampe (TRELLIS.2) | 7,31 | 5,81 | 6 s |

Aucun texel non atteint dans les îlots. Part de la texture utilisée : 56 % pour le rocher, 23 % pour l'hippocampe. Rangement « concave » des îlots essayé : 32 % pour l'hippocampe mais 51 % pour le rocher, et trois fois plus lent ; non retenu.

Godot 4.7.2 charge les deux nouvelles versions jeu. Les modèles refaits sont l'objet d'essai `essai-video` (`optimize` puis `export`) et l'hippocampe (`--finish-only`). Tests : 48 réussis, 1 sauté.

### Chantier 2 : TRELLIS.2 en attention exacte, pas lancé

Le calcul coûte environ 40 % de batterie. Elle était à 51 % : il finirait vers 11 %, sous le seuil de 20 % retenu pour le disque KODAK (exFAT, sans journal). À lancer au réveil, batterie chargée.

Effets de bord : essais de finition et rendus dans le dossier temporaire de session.

---

## 2026-12-04, 22 h 10 à 22 h 25 — Enveloppe de collision des modèles

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Point de la feuille de route : la finition pour le jeu. Fait : une forme de collision.

| Fichier | Changement |
|---|---|
| `blender/scripts/finish_mesh.py` | `_convex_collision` : enveloppe convexe simplifiée de la version jeu. Les points sont les sommets les plus avancés dans des directions réparties sur la sphère ; leur enveloppe est calculée par Blender. 128 points au plus (option `--collision-points`), dans les axes du GLB. Écrite dans `mesh_stats.json`, clé `collision` ; calcul en 0,1 à 0,4 s. |
| `exporters/library.py`, `tools/generate_from_photos.py` | l'enveloppe passe dans `metadata.json`, pour la photogrammétrie comme pour les modèles générés, à côté de la boîte englobante. |
| `gui/server.py`, `gui/index.html` | la fiche d'un modèle indique son enveloppe. |
| `tests/test_cli.py` | l'enveloppe est dans la fiche, et une fiche plus ancienne, sans enveloppe, reste lisible. Suite : 48 réussis, 1 sauté. |

Choix : l'enveloppe est **dans la fiche, pas dans le GLB**. Les suffixes de nom reconnus par Godot (`-colonly`, `-convcolonly`) ne valent qu'à l'import dans l'éditeur. Un jeu qui chargerait le GLB pendant la partie afficherait l'enveloppe comme un maillage.

Mesures. Comme l'enveloppe ne garde que certains sommets du modèle, celui-ci en dépasse un peu. L'écart est mesuré face par face : c'est une borne basse, il peut être un peu plus grand près d'une arête.

| Modèle | 64 points | 128 points (retenu) | 256 points |
|---|---|---|---|
| Rocher de synthèse, 2,5 m | 10 cm | 5,3 cm (115 points, 226 faces) | 1,9 cm |
| Hippocampe, 1 unité de haut | 1,6 cm | 0,3 cm (43 points) | — |

Vérifié dans Godot 4.7.2 sans interface (script d'essai dans le dossier temporaire de session) : une `ConvexPolygonShape3D` faite de ces points, posée dans une `StaticBody3D`, est touchée par trois rayons lancés de face, de côté et d'en haut, aux bons endroits.

Finition refaite avec l'enveloppe, sans relancer de calcul lourd :

- l'hippocampe, par `--finish-only` ;
- l'objet d'essai `essai-video`, par `optimize` puis `export`.

Niveaux de détail : non faits ici. Godot les calcule lui-même à l'import d'un GLB.

Effets de bord : `~/.local/share/godot/app_userdata/collision-probe/` (un journal de Godot, quelques Kio), et des essais de finition dans le dossier temporaire de session.

---

## 2026-12-04, 21 h 55 à 22 h 10 — Entrée vidéo validée de bout en bout sur synthèse

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Mémoire disponible remontée à 6,5 Gio, au-dessus du seuil : l'essai lourd en attente a tourné **sans rien forcer**. Il a été lancé depuis une interface d'essai (port 8797) ouverte sur `workspace/_essai_cli/`, sur batterie (65 %).

| Étape | Résultat |
|---|---|
| Reconstruction de `essai-video` (24 images tirées de la vidéo H.264 de synthèse) | 137,6 s ; **24 images alignées sur 24**, 1 208 points, erreur 0,79 px (photos d'origine : 1 262 points, 0,74 px) ; sol trouvé ; texture sans zone noire |
| Finition, hauteur 2,0475 m | 2,55 × 2,06 m au sol, 2,02 m de haut |
| Export | Godot accepte les deux GLB (227 765 et 4 999 triangles) |
| Mémoire disponible au plus bas | 3,3 Gio (les autres programmes compris) |
| Batterie | 65 → 64 % |

Mesure contre la vérité (`tools/compare_to_truth.py`). Comme la vidéo défile à 2 images par seconde, l'image à 0,5 × i s correspond à la vue i ; la vérité a été renommée en conséquence dans un dossier du dossier temporaire de session. Rapport copié dans `workspace/essai-video/truth_report.json` du dossier d'essai.

| | Vidéo | Photos (même objet, 4/12) |
|---|---|---|
| Précision médiane | 2,1 mm (0,08 %) | 1,9 mm |
| F-score à 1 % / 2 % / 5 % | 0,970 / 0,977 / 0,988 | — |
| Complétude à 2 % | 95,8 % | 96 % |
| Version jeu (4 825 triangles sur l'objet) | 2,1 mm, complétude 95,6 % | — |

**L'entrée vidéo donne la même fidélité que les photos**, sur une vidéo propre. Reste à voir une vraie vidéo de téléphone : compression plus forte, obturateur déroulant, mise au point qui varie.

---

## 2026-12-04, 21 h 10 à 21 h 35 — Photos des zips des derniers jours ; hippocampe généré

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.** Un téléchargement imprévu, voir plus bas.

Demande reçue : « vas y avec les photos transmises par zip ces derniers jours ». Outre `3dfactory-1-001.zip`, déjà traité, Téléchargements contient trois zips :

| Zip (laissé intact) | Décompressé dans `cache/zip/` | Objet | Analyse |
|---|---|---|---|
| `monuments , house -1-001.zip` (1/12) | `monuments-house-1-001/`, 47 Mo | `monuments-house`, 18 HEIC | avertissements : moins de 20 photos, zoom utilisé (13 à 230 mm) |
| `testcircuit2-1-001.zip` (1/12) | `testcircuit2-1-001/`, 56 Mo | `testcircuit2`, 14 photos | avertissements : moins de 20 photos |
| `small circuit-1-001.zip` (27/11) | `small-circuit-1-001/`, 50 Mo | `small-circuit`, 23 HEIC | 2 photos floues écartées (2,7 et 2,8 px), 1 surexposée à 26 % |

Import et analyse lancés depuis l'interface. Positions GPS non recopiées.

Lecture des planches : ce sont des **repérages de rues et de lieux** pour les circuits, une ou deux photos par endroit, pas des tours d'objet. La photogrammétrie ne peut rien en tirer. L'alignement n'a pas été lancé : il ne pouvait rien donner, et la mémoire (5,5 Gio) le bloquait.

Plusieurs monuments y sont seuls et dégagés, donc utilisables pour la génération à partir d'une photo. J'ai retenu l'hippocampe du quai (photo `20261201_131236`). La tour de l'horloge a été écartée : prise à 230 mm, son pied est caché par les arbres.

- Recadrage sans métadonnées : `workspace/generatif/sources/hippocampe.jpg`.
- Le détourage automatique (u2net) laisse tomber le socle doré. Le socle a été rajouté d'après sa couleur (doré contre gris), en ne gardant que le plus grand morceau, comblé ligne par ligne. Résultat : `hippocampe_detoure.png`.
- Génération TRELLIS.2 lancée depuis l'interface. Sortie : `workspace/generatif/hippocampe-kampot/`.

| | |
|---|---|
| Durée | 544 s ; aucune erreur du pilote |
| Mémoire | 0,67 Gio pour le processus ; mémoire disponible de la machine 5,4 → 3,7 Gio au plus bas |
| Batterie | 94 % → 78 %, chargeur débranché |
| Godot | les deux GLB sont acceptés (148 266 et 4 999 triangles, texture 1024) |
| Résultat | hippocampe reconnaissable sous les quatre angles, **debout**, sur un socle à gradins ; il est plus bleu-violet que sur la photo, où il est brun foncé ; deux petites taches noires au pied du socle, reprises du bas de la découpe |

**Téléchargement imprévu, de mon fait.** Pour vérifier le détourage, j'ai appelé le module de détourage directement, sans la variable `U2NET_HOME` que pose le script de génération. rembg a alors téléchargé son modèle u2net (176 Mo) dans `~/.rembg/models/u2net/u2net.onnx`, sur le disque interne. Ce dossier a été créé par cette commande, à 21 h 17 ; le fichier est identique à `models/rembg/u2net.onnx` sur KODAK. Il n'était pas supprimé, la décision t'appartenant. **À 21 h 50, à ta demande : `~/.rembg` supprimé** (le dossier et ce seul fichier, après les avoir listés) ; la copie sur KODAK reste.

Précision reçue à 21 h 40 : le portable ne peut pas travailler branché sur secteur. Il se recharge en veille, et les calculs se font sur batterie. Je ne demande donc plus de brancher le chargeur ; un calcul lourd se prévoit d'après la charge restante. Repères mesurés : une génération TRELLIS.2 coûte de 15 à 17 % de batterie ; la machine au repos consomme environ 18 W, soit à peu près 3 h d'autonomie à 72 %. Le seuil de 20 % reste en place : en dessous, pas de calcul lourd sur KODAK, qui est en exFAT, sans journal.

Effets de bord :

- sur KODAK : `cache/zip/` (153 Mo de plus), `input/objects/{monuments-house,testcircuit2,small-circuit}/`, `workspace/generatif/` ;
- sur le disque interne : `~/.rembg/` (176 Mo), supprimé ensuite à ta demande.

À ta demande, ensuite : commit et push sur `main` des retouches de l'interface (un fichier d'état par port, case « passer outre la mémoire juste ») et de ce journal.

---

## 2026-12-04, 21 h 00 à 21 h 10 — Reprise : essai lourd retenu par la mémoire

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

État à la reprise : batterie à 94 % mais chargeur débranché, KODAK monté, aucune nouvelle photo. Mémoire disponible 5,5 Gio, sous le seuil de 6 Gio des calculs lourds ; 12 Gio occupés dans la mémoire compressée (ZRAM), par les autres programmes ouverts.

Essai prévu : reconstruire `essai-video` (24 images tirées de la vidéo de synthèse) depuis l'interface, lancée sur le dossier d'essai `workspace/_essai_cli/`. Le garde-fou l'a arrêté avant de commencer : « mémoire disponible : 5.5 Gio, il en faut 6 ». **Je ne l'ai pas forcé** : passer outre un garde-fou revient à toi. Rien n'a donc tourné.

Code :

| Fichier | Changement |
|---|---|
| `gui/server.py`, `chantrea-3d-gui` | un fichier d'état par port. Un serveur d'essai sur un autre port n'écrase plus celui du serveur principal ; avant, le lanceur aurait perdu la trace du serveur principal. |
| `gui/index.html` | case « passer outre la mémoire juste » pour l'alignement, la reconstruction et la finition. Elle n'existait que pour une analyse bloquante : sans elle, l'interface ne pouvait rien lancer dès que la mémoire était juste. |

Tests de l'interface : 5 réussis.

---

## 2026-12-04, 19 h 30 à 19 h 45 — Interface graphique

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune.**

Demande reçue : « travaille sur le graphical user interface ». Il n'en existait aucune. Modèle suivi : l'éditeur de circuits (une page en un seul fichier, ouverte dans Chrome en mode application, avec un petit relais Python local).

| Fichier | Rôle |
|---|---|
| `gui/server.py` (nouveau) | serveur local, bibliothèque standard de Python, lancé avec `.venv`. N'écoute que sur 127.0.0.1 et vérifie le nom d'hôte ; jeton tiré au démarrage, exigé à chaque requête. Lit l'état des objets, des modèles générés et de la bibliothèque. Lance les commandes existantes, une à la fois, d'après une liste fermée d'options, sans shell. Sortie écrite dans `logs/gui/` sur KODAK. Bouton d'arrêt : Ctrl+C envoyé au calcul, puis arrêt forcé au bout de 20 s. Sélecteur de fichiers limité au dossier personnel, aux disques montés et au disque de données. Vignettes JPEG sans métadonnées (ni GPS ni date), gardées dans `cache/gui_thumbs/`. |
| `gui/index.html` (nouveau) | la page. Barre de l'état de la machine. Trois listes : objets, modèles générés, bibliothèque. Fiche d'un objet : photos avec flou et groupe d'alignement, sept étapes avec leurs options et l'étape suivante mise en avant, visionneuse 3D (version jeu ou complète, grille au sol, dimensions). Fenêtres « Nouvel objet » (photos, dossier ou vidéo, puis analyse) et « Générer » (une ou deux photos, moteur, angle de la deuxième). Console du calcul en direct. Les modèles générés portent un bandeau « non mesuré ». |
| `chantrea-3d-gui` (nouveau) | lanceur : démarre le serveur s'il ne tourne pas, ouvre la fenêtre ; `--stop`, `--url`. |
| `tests/test_gui.py` (nouveau) | 5 tests : jeton et hôte, fichiers confinés au disque de données, groupes d'alignement des photos HEIC, demandes refusées, un calcul à la fois et arrêt. Suite complète : 48 réussis, 1 sauté. |
| `README.md` | section « Interface graphique ». |

La vue 3D charge three.js 0.170 depuis le CDN jsDelivr, comme l'éditeur de circuits charge Leaflet. C'est une requête réseau du navigateur, sans installation. Sans réseau, la page montre l'aperçu fixe.

Défauts trouvés en essayant, et corrigés :

- **Le bouton « Arrêter » était sans effet.** Le serveur lancé en arrière-plan ignore Ctrl+C, et ses calculs héritaient de ce réglage. Le serveur rétablit maintenant le comportement normal au démarrage. Un test le garde.
- Les photos HEIC paraissaient hors de tout groupe d'alignement : l'alignement nomme les copies JPEG. Le rapprochement se fait maintenant par le nom sans extension.
- Sur le lot du parc, « Reconstruire » était proposé comme étape suivante alors que seules 4 photos se raccordent. Il ne l'est plus, et un bandeau l'explique.

Vérifié :

- par l'API sur les vraies données : 1 objet, 7 modèles générés, vignette HEIC en 0,9 s, refus sans jeton, avec un autre hôte ou avec un chemin qui sort du dossier ;
- import puis analyse lancés depuis l'interface sur 10 vues de synthèse, dans un dossier d'essai ;
- calcul refusé quand un autre tourne ; arrêt effectif ;
- rendus de la page et des deux fenêtres dans un Chrome sans interface ; modèle généré affiché en 3D ;
- lanceur : démarrage, réutilisation du serveur déjà lancé, arrêt.

Non vérifié : la fenêtre réelle sur ton bureau (je ne l'ai pas ouverte), et un calcul lourd lancé depuis l'interface (batterie à 23 % à 19 h 43).

Effets de bord :

- sur KODAK, `workspace/_essai_gui/` (22 Mo, dossier d'essai) et `cache/gui_thumbs/` (6 Mo) ;
- sur le disque interne, `~/.local/state/chantrea-3d-factory/gui-server.log`, la sortie du serveur quand il est lancé par le lanceur ;
- dans le dossier temporaire de session, un profil Chrome pour les rendus.

### Entrée dans le menu des applications (19 h 50, à la demande)

`./chantrea-3d-gui --install` (option ajoutée au lanceur, avec `--uninstall` qui retire exactement ces deux fichiers) a écrit :

- `~/.local/share/applications/chantrea-3d-factory.desktop`, entrée « Chantrea 3D Factory » (catégorie Graphisme), qui lance `chantrea-3d-gui` depuis le dossier du projet ; validée par `desktop-file-validate` ;
- `~/.local/share/icons/hicolor/scalable/apps/chantrea-3d-factory.svg`, l'icône.

Puis `update-desktop-database` sur ce dossier et `kbuildsycoca6`, qui rafraîchit le cache du menu de KDE dans `~/.cache`. Contrairement à l'éditeur de circuits, rien n'est copié : l'entrée dépend du dossier du projet et de son environnement `.venv`. Si le projet change de dossier, relancer `--install`.

Ensuite, à la demande : commit et push sur `main`.

---

## 2026-12-04, 18 h 00 à 19 h 30 — Premières vraies photos : un tour du parc, pas d'un objet

**Installations : aucune. `sudo` : non utilisé. Suppressions : aucune** (hors un dossier d'attente de la commande, que celle-ci crée et retire elle-même).

Reçu : `~/Téléchargements/3dfactory-1-001.zip` (61 Mo), 22 photos HEIC d'un téléphone Samsung Galaxy A56 5G, prises entre 16 h 49 et 16 h 55 dans un parc de Kampot. Le zip est laissé intact. Il a été décompressé dans `cache/zip/3dfactory-1-001/` sur KODAK (62 Mo), puis importé sous l'identifiant `kampot-parc`. La session s'est interrompue vers 18 h 18. Cette entrée a été reconstituée à 18 h 30 à partir des fichiers présents sur le disque.

| Étape | Résultat |
|---|---|
| `import`, `analyze` (18 h 03) | 22 photos, 4000×3000, un seul appareil, verdict `ok`, flou médian 0,21 px. Toutes portent une position GPS : elle n'est pas recopiée dans les copies de travail. |
| `reconstruct --align-only` (18 h 05 à 18 h 09, sur batterie à 95 %) | **4 photos alignées sur 22**, 42 points. Ce sont trois vues du lac prises du même endroit et une vue de la statue, raccordées sans doute par le soleil. Extraction en 2 fils (226 s) pour tenir dans 5 Gio, pic à 4,3 Gio. |

Lecture : les photos font le tour du **parc**, pas d'un objet. On y voit le pavillon (3 photos, sous trois angles éloignés), la statue de la sirène (4 photos, à environ 90° l'une de l'autre), le lac, les jardins, une barque et un portail. La photogrammétrie demande 20 à 40 photos **du même objet**, chacune recouvrant largement sa voisine. Ce lot ne peut donc pas donner de modèle mesuré. L'analyse disait `ok` parce qu'elle juge chaque photo, pas leur recouvrement : c'est le rôle de `--align-only`.

Étalonnage : vraies photos de téléphone, flou 0 à 0,5 px, plus bas que le « net » des vues de synthèse (0,9 px). Aucune photo floue dans ce lot : les seuils restent à éprouver sur un vrai bougé.

### Repli génératif sur deux sujets

Recadrages tirés des copies de travail, sans métadonnées, dans `workspace/kampot-generatif/sources/` :

- statue de face (photo de 16 h 52 01) et de dos (16 h 52 35) ;
- pavillon depuis deux points (16 h 49 35 et 16 h 50 18).

Détourage automatique (u2net), puis retouche par script (`sources/nettoie.py`) : retrait d'un lampadaire resté derrière la statue et de quelques fils.

Générations de la statue, relancées à 18 h 27 sur batterie (85 %), via `sh lance_statue.sh` :

| Moteur | Durée | Résultat |
|---|---|---|
| TripoSR, photo de face | 114 s | Godot accepte les deux GLB (82 654 et 5 000 triangles). Socle et rocher justes, figure grossière, grande queue de poisson presque absente, couleurs assombries. Debout. |
| TRELLIS.2, photo de face | 602 s, 0,7 Gio pour le processus (mémoire disponible de la machine : 6,9 → 4,8 Gio) | Godot accepte les deux GLB (147 081 et 4 995 triangles). Figure, couronne, lotus et queue reconnaissables. **Debout**, alors que la vue de synthèse était sortie penchée de 54°. Aucune erreur du pilote dans le journal du noyau. |
| TRELLIS.2, face et dos (dos déclaré à 180°) | 1 042 s, soit 1,7 fois une photo ; 0,7 Gio pour le processus (mémoire disponible : 7,0 → 3,3 Gio) | Godot accepte les deux GLB (140 292 et 4 993 triangles). Debout. Aucune erreur du pilote dans le journal du noyau. |

Batterie : 85 % à 18 h 27, 73 % à 18 h 41.

Comparaison à une photo et à deux, faite à 19 h 25 sur des rendus des quatre côtés (rendus dans le dossier temporaire de session, rien d'écrit dans le projet). Il n'existe pas de vérité mesurée pour cette statue : **c'est un jugement à l'œil, pas une mesure**.

- Avec la photo de dos, la nageoire de la queue prend sa vraie forme, large et en deux lobes, vue de dos comme de profil ; à une photo, elle était plus petite et inventée. La tige du lotus suit mieux la photo.
- La texture est un peu plus sombre et plus marbrée, et la surface plus bosselée.
- Le profil reste juste dans les deux cas : socle, rocher, buste, couronne.

Je n'ai pas réglé l'angle de la photo de dos : il est déclaré à 180°, alors que la photo de 16 h 52 35 n'est pas prise exactement à l'opposé.

Le lampadaire derrière la statue, sur la photo de dos, est bien retiré : 0 % de pixels opaques sur sa tête et 2,6 % sur son mât. L'aperçu de l'outil de lecture montre encore le lampadaire parce qu'il ignore la transparence ; c'est le canal alpha qui compte.

### Statue équestre, tirée de la médiathèque (19 h 00 à 19 h 15)

Une génération TRELLIS.2 a été lancée à 19 h 00 sur une photo de la médiathèque privée : un cavalier en bronze sur un haut piédestal, vu de profil. Le découpage ne garde que le cheval et le cavalier. La session s'est interrompue avant que cette étape soit notée ; je n'ai retrouvé aucune trace écrite de la demande. Les fichiers sont dans `workspace/geomedia-monuments/`, sur KODAK. Rien de ce dossier n'entre dans le dépôt ni dans la page de suivi.

| | |
|---|---|
| Durée | 862 s, sur batterie ; mémoire disponible au plus bas : 3,3 Gio |
| Godot | les deux GLB sont acceptés |
| Taille | 1,00 × 1,00 × 0,88, sans échelle |
| Forme | cheval et cavalier reconnaissables et cohérents sous les quatre angles, debout ; bras tendu, queue, rênes et tapis de selle doré présents ; crinière en crête dentelée |
| Défaut | sous les sabots, **une dalle octogonale noire inventée**, absente de la photo : sans doute la bande sombre du bas de la découpe, prise pour un socle |

Batterie : 35 % à 19 h 23, sur batterie.

À 19 h 35, à la demande : tout le travail de la soirée committé et poussé sur `main` (`9c6cfa5`). Le dossier de la médiathèque reste hors du dépôt.

Redressement automatique essayé et **écarté** : la « pose stable » de trimesh, qui cherche la face d'appui la plus probable, trouve bien la statue de TripoSR debout (5° d'écart), mais couche à 107° celle de TRELLIS.2, pourtant droite. Sur le modèle de synthèse penché de 54°, aucune de ses poses ne correspond au bon redressement. Rien n'a été intégré au code.

### Code

| Fichier | Changement |
|---|---|
| `processing/photogrammetry/colmap_sfm.py` | liste des photos de chaque groupe aligné. |
| `processing/chain.py`, `tools/chantrea_3d.py` | `reconstruct --align-only` : alignement seul, puis dit quelles photos se raccordent. **Nouveau, 18 h 30** : sous 5 photos alignées, arrêt avant OpenMVS, avec un message qui explique la prise de vue ; les groupes sont aussi listés quand la reconstruction échoue. |
| `processing/image_to_3d/matting.py` | un PNG déjà détouré (fond transparent, retouché à la main) est pris tel quel. |
| `tools/generate_from_photos.py` | message clair si on lui donne du HEIC, que l'environnement génératif ne lit pas. |
| `processing/image_analysis/quality.py` | étalonnage noté pour les vraies photos. |
| `tests/test_matting.py`, `tests/test_chain_guard.py` (nouveaux) | 2 et 3 tests. Suite complète : 43 réussis, 1 sauté. |

Effets de bord : `cache/zip/3dfactory-1-001/` (62 Mo), `input/objects/kampot-parc/` (62 Mo), `workspace/kampot-parc/` (142 Mo), `workspace/kampot-generatif/`, tous sur KODAK.

---

## 2026-12-04, 16 h 27 à 16 h 40 — Entrée vidéo : un tour filmé à la place des photos

**Installations : aucune (ffmpeg 9.1 était déjà là). `sudo` : non utilisé. Suppressions : aucune.**

Demande reçue : suivre la feuille de route. Ses deux premiers points étaient bloqués : essais TRELLIS.2 (portable sur batterie, 28 % à 16 h 27 et en baisse) et essai sur un vrai objet (aucune photo déposée). L'adaptateur 3D Buggy attend deux décisions. Fait à la place : l'entrée vidéo, qui ne demande ni secteur ni décision.

| Fichier | Rôle |
|---|---|
| `processing/image_analysis/video.py` (nouveau) | deux passes de ffmpeg, sans fichier intermédiaire. Examen : la vidéo est lue à 6 images par seconde, en petit ; chaque image reçoit une note de netteté et une empreinte. Extraction : la durée est coupée en autant de tranches que d'images voulues (80 par défaut), la plus nette de chaque tranche est gardée, sauf si la caméra n'a pas bougé ; ces images sont relues en pleine taille et écrites en JPEG par Pillow. |
| `processing/image_analysis/importer.py` | provenance notée dans le manifeste pour une image tirée d'une vidéo (vidéo et instant). |
| `tools/chantrea_3d.py` | `import <vidéo> [--frames 80] [--sample-fps 6]` ; refus sous 20 % de batterie sans secteur. |
| `tests/test_video.py` (nouveau) | 6 tests sur de petites vidéos fabriquées par les tests. |

Défaut trouvé en chemin : la première note de netteté (laplacien) ne séparait une image nette de la même, bougée de 17 px, que d'un rapport 2,3, parce qu'un bougé laisse nets les contours qui lui sont parallèles. Remplacée par la dérivée seconde dans quatre directions, en gardant la plus faible.

Vérifié : la plus nette de chaque tranche est bien choisie (jamais une image bougée) et c'est bien elle qui est écrite ; caméra immobile, une seule image gardée ; vidéo de téléphone tenue en portrait, images droites ; vidéo illisible refusée ; import relancé, rien en double ; vidéo d'origine intacte.

Essai sur un cas réaliste : vidéo H.264 fabriquée à partir des 24 vues de synthèse (1600×1200, 5 Mo), importée dans le dossier d'essai `workspace/_essai_cli/` puis analysée, 11 s en tout. Flou des images tirées de la vidéo : 0,90 à 1,00 px, médiane 0,94 ; photos d'origine : 0,89 à 0,99, médiane 0,93.

Non fait ou non vérifié :

- la reconstruction à partir de ces images (calcul lourd, remis à quand le portable sera sur secteur) ;
- une vraie vidéo de téléphone : compression plus forte, obturateur déroulant, mise au point qui pompe ;
- la conversion HDR vers SDR : elle s'exécute sur une vidéo marquée HDR fabriquée ici, mais la justesse des couleurs n'est pas vérifiée.

Effet de bord : `input/objects/essai-video/` dans le dossier d'essai sur KODAK (13 Mo). Batterie à 25 % à 16 h 33.

---

## 2026-12-04, 15 h 40 à 16 h 15 — TRELLIS.2 : premier modèle sur la carte Intel, deux défauts corrigés

**Installations : aucune. `sudo` : non utilisé. Pilote, noyau, Mesa : non touchés. Suppressions : aucune.** Rien n'a été recompilé ; `third_party/` n'est pas modifié.

Sur batterie pendant tout l'essai : 63 % à 15 h 40, 40 % à 16 h 08. Le calcul sur le GPU coûte environ 1 % par minute.

### Essai 1 (15 h 40) : arrêt par le pilote graphique au bout de 3 min 24 s

`tools/generate_from_photos.py view_006.jpg --engine trellis` (vue de synthèse à 135°). Les six premiers pas de la première étape passent (13 à 15 s par passage du réseau, aucune valeur invalide), puis un passage dure 20,03 s et rend des valeurs énormes, et le suivant échoue : `ggml_vulkan: device lost`. Journal du noyau au même instant : six `Fence expiration time out i915…trellis-cli`, puis `GPU HANG` et `context reset due to GPU hang`.

Cause : le pilote i915 annule toute requête restée plus de 20 s en file (`i915.request_timeout_ms`, lisible et modifiable par root seulement). Or ggml met en file un passage entier du réseau d'un seul coup. Ce n'est pas un manque de mémoire : 3,4 Gio restaient disponibles.

Correction sans toucher au système : variable `GGML_VK_SERIALIZE_SUBMISSIONS=1`, prévue par ggml, qui attend la fin de chaque morceau avant d'envoyer le suivant. Posée par `processing/image_to_3d/trellis_engine.py`, gardée par un test. Journal du premier essai conservé : `raw/trellis_essai1_gpu_hang.log`.

### Essai 2 (15 h 45 à 15 h 57) : le calcul aboutit

| | |
|---|---|
| Durée totale | 722 s (12 min) pour une photo, résolution 512, poids q4 |
| Étapes | structure 325 s, forme 119 s, texture 72 s, le reste en décodage et en finition du maillage |
| Erreurs du pilote | aucune |
| Mémoire | 0,9 Gio pour le processus ; la mémoire disponible de la machine passe de 5,4 à 3,7 Gio (le GPU puise dans la mémoire vive) |
| Sortie brute | 143 702 triangles, texture 1024, plus une carte métal et rugosité |

Deuxième défaut, à la finition : Godot refuse la texture (« déclarée mais illisible »). C'est le piège déjà connu, annoncé pour ce moteur : le GLB de TRELLIS.2 embarque des PNG, Blender les réencode en JPEG avec un profil ICC. Correction : `trellis_engine.to_obj` réécrit le GLB en OBJ avec une texture JPEG produite par Pillow, que Blender recopie telle quelle. Seule la couleur est gardée ; la carte métal et rugosité n'est pas reprise. Après correction : deux GLB acceptés par Godot (143 701 et 4 999 triangles, texture 1024), aucune zone noire dans la texture. La finition a été refaite seule (`--finish-only`, nouveau), sans relancer les 12 min de calcul.

### Mesure contre la vérité (`tools/compare_generated_to_truth.py`), même vue que TripoSR

| | TRELLIS.2, posé tel quel | TRELLIS.2, orientation libre | TripoSR, posé tel quel |
|---|---|---|---|
| Inclinaison trouvée | — | **54°** | 6° en libre |
| Précision médiane | 11,6 cm (4,4 %) | 6,7 cm (2,5 %) | 5,2 cm (2,0 %) |
| F-score à 2 % / 5 % | 0,19 / 0,49 | 0,42 / 0,76 | 0,46 / 0,80 |
| Complétude à 5 % | 43 % | 74 % | 74 % |

Lecture : TRELLIS.2 a bien fait le rocher et son bloc, mais l'a **posé penché de 54°**, le bloc en dessous comme un socle. Tel quel, le modèle est donc faux dans un jeu ; remis dans le bon sens, il vaut à peu près TripoSR, sans le dépasser. Ses couleurs sont plus nettes que celles de TripoSR mais plus saturées que la photo. À l'aperçu seul, j'avais d'abord cru à une forme sans rapport avec la photo : c'est la mesure qui a tranché.

Non établi : si l'attention rapide de trellis.cpp (FlashAttention, données en BF16, alors que la carte annonce `bf16: 0`) joue sur l'orientation ou les couleurs. Sa documentation dit que ce chemin peut fausser le résultat selon le matériel et donne un mode exact, environ 2,7 fois plus lent. Option ajoutée pour l'essayer : `--attention exact`. Pas lancé, faute de batterie.

Pas fait non plus : l'essai à deux photos (12 min de GPU de plus), et tout essai sur une vraie photo.

### Code

| Fichier | Changement |
|---|---|
| `processing/image_to_3d/trellis_engine.py` | envoi au GPU par morceaux ; surveillance de la mémoire, du fichier d'échange, de la batterie et du délai ; `to_obj` ; choix du mode d'attention. |
| `tools/generate_from_photos.py` | `--finish-only`, `--attention`, `--min-available-gb` ; passage par l'OBJ pour TRELLIS.2. |
| `tests/test_guards.py` | le lancement de TRELLIS.2 porte bien la variable d'envoi par morceaux. |

Essai rangé dans `workspace/_essai_generatif_trellis_vue135/` sur KODAK (67 Mo).

### Dépôt git

À la demande, vers 16 h 20 : branche `commande-chantrea-3d` créée à partir de `main`, trois commits (`d9c062a` TripoSR et mesure des modèles générés, `e5912f0` commande `chantrea-3d`, `8d53b57` TRELLIS.2), poussée sur GitHub. Contrôle avant envoi : ni adresse, ni chemin personnel, ni contenu de la médiathèque dans ce qui part. Puis, à la demande (« fusion »), branche fusionnée dans `main` en avance rapide et `main` poussée. Enfin, à la demande (« supprime »), branche supprimée en local et sur GitHub, après vérification que tout son contenu est dans `main`.

---

## 2026-12-04, 15 h 15 à 15 h 45 — Import, analyse et préparation des photos ; commande `chantrea-3d` ; échelle ; bibliothèque

**Installations : aucune (tout était déjà dans `.venv`). `sudo` : non utilisé. Suppressions : aucune.**

Avant : les poids de TRELLIS.2 ont fini d'arriver à 15 h 34, 7 fichiers sur 7 vérifiés par leur empreinte (3,9 Gio dans `models/trellis2-q4/`).

### Code

| Fichier | Rôle |
|---|---|
| `processing/image_analysis/importer.py` (nouveau) | copie des photos dans `input/objects/<id>/original/`, vérifiée par SHA-256 ; doublons exacts écartés ; noms contrôlés sans tenir compte de la casse (exFAT) ; manifeste `import.json`. Les sources ne sont jamais modifiées. |
| `processing/image_analysis/quality.py` (nouveau) | flou estimé en pixels, par direction (un bougé n'étale que les contours qui lui sont perpendiculaires) ; zones brûlées ou bouchées ; photos presque identiques ; appareil, tailles et focales du lot ; verdict `ok`, `avertissements` ou `bloquant`. La position GPS n'est jamais recopiée, seule sa présence est signalée. |
| `processing/image_analysis/prepare.py` (nouveau) | copies de travail dans `workspace/<id>/images/` : orientation appliquée, HEIC, PNG, TIFF et WebP convertis en JPEG sRGB, réduction sans déformation à 3200 px, EXIF limité à l'appareil et aux focales (ni GPS, ni date, ni commentaire). |
| `processing/chain.py` (nouveau) | les étapes de la chaîne (reconstruction, finition, contrôle Godot), sorties de `tools/smoke_test_chain.py` pour servir aussi à la commande. |
| `processing/preflight.py`, `processing/settings.py` (nouveaux) | garde-fous avant chaque étape (disque de données monté, espace libre, mémoire disponible, batterie), plafond de mémoire calculé sur ce qui est disponible, verrou « un seul calcul lourd à la fois ». |
| `blender/scripts/finish_mesh.py` | `--scale-height` et `--scale-longest` : une dimension réelle en mètres met le modèle à l'échelle (mesurée après nettoyage, depuis le sol). |
| `exporters/library.py` (nouveau) | `metadata.json` d'un modèle (méthode, échelle connue ou non, taille, triangles, textures, qualité, outils) et bibliothèque : `library/objects/<id>/` et `library/index.json`. Refuse un modèle que Godot n'a pas chargé et n'écrase pas un objet publié sans `--replace`. |
| `tools/chantrea_3d.py`, `chantrea-3d` (nouveaux) | la commande : `import`, `analyze`, `reconstruct`, `optimize`, `export`, `publish`, `run`, `status`, `doctor`. |
| `processing/image_to_3d/trellis_engine.py` | calcul TRELLIS.2 surveillé toutes les 2 s : arrêt si la mémoire disponible de la machine passe sous un seuil, si le fichier d'échange est plein, si la batterie passe sous 20 % sans secteur, ou au délai. Journal écrit au fil de l'eau. |
| `config/settings.yaml` | `resources.min_battery_percent: 20`. |
| `tests/test_image_analysis.py`, `test_cli.py`, `test_guards.py` (nouveaux) | 22 tests sur des images fabriquées par les tests eux-mêmes ; aucune photo réelle lue. |

### Étalonnage de l'analyse (vues de synthèse, 1600×1200)

| Image | Flou estimé |
|---|---|
| nette | 0,9 px |
| flou ajouté de 1 / 2 / 3 px | 1,3 / 2,2 / 3,2 px |
| bougé de 5 / 9 / 15 px | 1,7 / 3,0 à 3,4 / 4,2 à 4,8 px |
| fond flou, centre net | 1,4 à 2,3 px (signalée, pas écartée) |

Avec un bruit fort ajouté, l'estimation plafonne vers 2,5 à 3 px. Seuils : signalée à partir de 1,6 px ; écartée à partir de 2,4 px si elle est aussi 1,5 fois plus floue que la médiane du lot. Deux vues voisines (pas de 15°) diffèrent de 24 % au moins dans leur empreinte ; une copie réencodée, réduite ou décalée, de 11 % au plus ; seuil des quasi-doublons : 12 %. **Ces seuils viennent d'images de synthèse : à revoir sur de vraies photos.**

### Essai de bout en bout par la commande (24 vues de synthèse)

Dans un dossier d'essai séparé, `workspace/_essai_cli/` sur KODAK (variable `CHANTREA_DATA_ROOT`), pour ne pas mettre un objet de test dans la vraie bibliothèque.

Le premier lancement (`chantrea-3d run`) s'est arrêté de lui-même avant la reconstruction : 4,9 Gio de mémoire disponible pour un seuil de 6 (machine très chargée par d'autres travaux, fichier d'échange occupé à 11 Gio sur 15). Relancé avec `--threads 8 --memory-gb 3 --force`.

| Étape | Durée | Pic de mémoire | Résultat |
|---|---|---|---|
| `import` puis `analyze` | 11 s | — | 24 photos, verdict `ok`, flou 0,89 à 0,99 px, aucun quasi-doublon |
| `reconstruct` | 196 s | 2,8 Gio (alignement, 5 fils) ; 0,6 Gio (OpenMVS) | 24 images alignées sur 24, sol trouvé, texture saine |
| `optimize --height 2.0475` | 20 s | 0,8 Gio | 240 268 triangles, 4 999 pour le jeu |
| `export` | 1 s | — | deux GLB chargés par Godot 4.7.2, `metadata.json` |
| `publish --category essai` | < 1 s | — | objet dans `library/objects/essai-synthese/`, catalogue à jour |

Contre la vérité (`tools/compare_to_truth.py`) : précision médiane 2,2 mm, F-score à 2 % de 0,978, complétude 96 % ; mêmes chiffres que ce matin, donc rien n'a régressé. **Échelle : facteur 1,1590 trouvé à partir de la hauteur donnée, contre 1,1566 par les caméras, soit 0,2 % d'écart (4 mm sur 2 m).** L'écart vient du plan du sol, estimé 7,6 mm trop haut.

`tools/smoke_test_chain.py`, qui passe maintenant par `processing/chain.py`, a été relancé sur une copie de cet essai (calculs repris, finition et contrôle Godot refaits) : chaîne complète OK.

Avec un plafond de 3 Gio, la chaîne est donc passée sans peine sur ce petit jeu. Le seuil de 6 Gio disponibles est prudent pour de vraies photos, plus grandes ; à ajuster quand elles auront été mesurées.

### Effets de bord

- `workspace/_essai_cli/` sur KODAK : 0,3 Go (photos, intermédiaires, bibliothèque d'essai, et la copie `essai_smoke/`).
- Les tests écrivent leurs images dans `/tmp/pytest-of-stefan/` (mémoire vive, 3 Mo ; pytest ne garde que les trois derniers lancements).
- La session précédente a laissé 147 Mo en mémoire vive dans son dossier temporaire (`essai4`, `verif_icp`) ; non supprimés.

---

## 2026-12-04, 10 h 15 à 11 h 00 — TripoSR : premiers essais, trois corrections, mesure contre la vérité

**Installations : aucune. `sudo` : non utilisé. Suppressions : `raw/texture.png` du premier essai (fichier que je venais de produire, remplacé par `texture.jpg`).**

Avant : à 9 h 07, le PC est mis en veille pour recharger (demande reçue) ; téléchargeur arrêté après les poids de TripoSR, vérifiés. Un `curl` resté orphelin (ma commande d'arrêt s'était tuée elle-même) a été arrêté à la main ; 7 Mo de `dinov3.gguf` reçus, repris ensuite. Reprise à 10 h 14, batterie à 93 %, puis téléchargement de TRELLIS.2 relancé (`tools/fetch_models.py trellis512`, environ 190 Kio/s).

### Corrections (TripoSR n'est pas modifié ; tout est dans `processing/image_to_3d/triposr_engine.py`)

| Défaut | Cause | Correction |
|---|---|---|
| Chargement refusé : clés manquantes et en trop | transformers 5 a renommé les couches du ViT DINO ; les poids portent les noms de transformers 4 | renommage des clés au chargement, puis chargement strict (aucune clé laissée de côté) |
| Cuisson de la texture : tenseurs sur deux périphériques | le code de TripoSR crée les positions sur le CPU et lit le résultat sans `.cpu()` : il ne marche que tout sur CPU | requête des couleurs enveloppée : envoi sur la carte Intel, retour sur le CPU |
| Godot : « texture déclarée mais illisible » | texture PNG réencodée en JPEG par Blender, avec le profil ICC que Godot 4.7.2 refuse (piège déjà connu) | TripoSR écrit `texture.jpg` avec Pillow ; Blender la recopie telle quelle |

### Essais (images de synthèse, objet de 2,65 m)

`tools/generate_from_photos.py <vue> --engine triposr`, carte Intel (XPU) :

| | Vue 0° (de face) | Vue 135° (en biais) |
|---|---|---|
| Chargement du modèle | 29 à 35 s | 35 s |
| Inférence / maillage / texture | 16 s / 34 s / 91 s | 24 s / 32 s / 163 s |
| Pic de mémoire | 2,5 Gio | 1,8 Gio |
| Triangles bruts → jeu | 125 772 → 5 000 | 195 288 → 5 000 |
| Godot (deux GLB, texture 1024) | OK | OK |

Mesure : nouvel outil `tools/compare_generated_to_truth.py`. Un modèle généré n'a ni caméras ni échelle, on le recale donc sur la forme vraie (ICP de similitude, 24 départs), soit **debout** (rotation autour de la verticale seulement : l'usage réel), soit **libre**. Ce recalage regarde la forme : l'écart est un minimum. Contrôle sur le modèle de photogrammétrie : F-score à 2 % de 0,980 par la forme contre 0,979 par les caméras.

| Recalage debout | Vue 0° | Vue 135° | Photogrammétrie (24 vues) |
|---|---|---|---|
| Précision médiane | 14,2 cm (5,4 %) | 5,2 cm (2,0 %) | 0,19 cm (0,07 %) |
| F-score à 2 % / 5 % | 0,18 / 0,41 | 0,46 / 0,80 | 0,98 / 0,99 |
| Complétude à 5 % | 37 % | 74 % | 98 % |

Lecture : la vue de face cache la plus grande dimension de l'objet (2,65 m dans l'axe de visée) ; TripoSR l'invente deux fois trop courte. La vue en biais en montre davantage et le résultat est bien meilleur. Recalage libre de la vue à 135° : inclinaison de 6° seulement, donc la chaîne pose bien le modèle debout. Texture floue et délavée dans les deux cas. L'objet de synthèse (rocher à motif coloré) n'est pas représentatif d'un vrai objet : il faut un essai sur photo réelle.

Essais rangés dans `workspace/_essai_generatif_triposr_vue000/` et `_vue135/` (photos détourées, sortie brute, GLB, `metadata.json` « génératif, non mesuré », `truth_report.json`). Test ajouté (recalage debout) : `pytest` 9 réussis dans `.venv`, 1 dans `.venv-gen`.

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
