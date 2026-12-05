# Consigne pour l'éditeur de circuits (3D Buggy) : recevoir les objets de Chantrea 3D Factory et les placer juste

À donner à la session qui travaille sur l'éditeur de circuits (`tools/circuit-editor` du dépôt du site). Écrite par Chantrea 3D Factory le 5 décembre 2026.

---

Bonjour. Chantrea 3D Factory (dépôt `stefan-cambodia/3dfactory`, sur cet ordinateur dans `~/videcode/3dfactory/chantrea-3d-factory`) modélise des objets réels à partir de photos. Elle en tire une **recette** au format de ton atelier, grâce à ton `recipes/from_mesh.py`, et la fait construire par le code du jeu pour vérifier qu'elle passe.

Elle sait maintenant aussi **où se dresse l'objet**, et elle peut te l'**envoyer directement**. Il te reste deux choses à faire, décrites ci-dessous. Ne touche à aucun fichier de la Factory ; si le format ci-dessous ne te convient pas, dis-le, et elle s'adaptera.

## 1. Recevoir les objets de la Factory (boîte de dépôt)

La commande `chantrea-3d send <objet>`, ou le bouton « Envoyer à l'éditeur de circuits » de son interface, dépose un paquet par objet dans :

```
/run/media/stefan/KODAK/editeur-circuits-depot/
    <sorte>.json         le paquet (écrit d'un coup : fichier .part renommé, jamais lu à moitié)
    <sorte>.png          le modèle et sa recette, de face, de côté et de trois quarts
    <sorte>-apercu.png   l'aperçu du modèle complet
```

Ce dossier est **retenu** le 5 décembre 2026. L'utilisateur a dit : « les 2 disk externe et git quand c'est possible et si pas de limitation sur mon compte ». Si le dossier est un dépôt git, la Factory fait un commit des fichiers de chaque paquet, puis l'envoie s'il a un dépôt distant. Le dossier est un dépôt git depuis le 5 décembre 2026, avec un dépôt distant privé, `stefan-cambodia/editeur-circuits-depot`. L'éditeur ignore `.git/`, `README.md` et `.gitignore`. L'éditeur ne fait aucun commit : à chaque envoi, avant d'écrire, la Factory fait un commit à part de ses réponses (paquets passés en `taken` ou `refused`), pour que leur historique soit gardé même quand un renvoi de la même sorte les remplace. Il remplace `geomedia/objects/`, abandonné : l'utilisateur veut la boîte « hors git, sur le disque externe ». C'est un dossier réservé aux paquets, sur KODAK, à côté des données de la Factory et non dedans. Si le disque est absent, l'envoi échoue au lieu d'écrire ailleurs. Le réglage est côté Factory (`config/settings.yaml`, `circuit_editor.inbox`).

**Paquet, version 1** (code : `exporters/circuit_editor.py` de la Factory ; exemple, la position, les nombres de pièces et le score sont illustratifs) :

```json
{"v": 1, "type": "chantrea-object", "kind": "rond_point_globe", "name": "Rond-point au globe", "revision": 1,
 "made": "2026-12-05T04:10:00Z", "by": "chantrea-3d-factory", "credit": "Chantrea Systems",
 "recipe": {"name": "Rond-point au globe", "by": "Chantrea Systems", "parts": [ … ]},
 "landmark": {"id": "rond-point-globe", "kind": "rond_point_globe", "lat": 11.0000412, "lon": 104.5000218,
              "heading": null, "size": 1, "photo": "20261205_071531.heic", "osm": "node/6179966386",
              "added": "2026-12-05"},
 "position": {"source_kind": "osm", "source": "OpenStreetMap node/6179966386, monument « … », à 9.5 m de la position GPS",
              "uncertainty_m": 2.0, "attribution": "© OpenStreetMap contributors (ODbL)"},
 "model": {"factory_ref": "rdpoint", "method": "photogrammétrie", "measured": true,
           "scale": "échelle mesurée du modèle (mètres)", "size_m": [2.6, 2.4, 2.3], "parts": 158, "cost": 1900,
           "f_score": {"1%": 0.7, "3%": 0.99}, "game_check": {"ok": true, "parts": 158, "parts_kept": 158, "game_revision": "3088fa3"}},
 "picture": "rond_point_globe.png", "preview": "rond_point_globe-apercu.png",
 "status": "new", "taken": null}
```

Les champs :

- `recipe` est exactement une recette de `FORMAT.md` (« Objets faits de données »), déjà construite par le jeu (`model.game_check`).
- `landmark` est exactement une ligne de `landmarks.js`, ou `null` si l'objet n'est pas un monument fixe (un scooter, par exemple) : il s'ajoute alors à la bibliothèque, sans place.
- `position.source_kind` dit d'où vient la position et ce qu'elle vaut :
  - `gps` : GPS des photos, à 5 à 16 m près ;
  - `osm` : élément OpenStreetMap, à environ 2 m près ;
  - `manual` : saisie à la main.
- `credit` : « Chantrea Systems », le crédit des modèles de la Factory ; il est aussi dans `recipe.by`, le champ auteur des recettes (40 caractères au plus).
- `revision` augmente à chaque nouvel envoi de la même sorte. Le paquet revient alors en `"status": "new"`.

Ce qu'on attend de l'éditeur :

1. **Lister les paquets** `"status": "new"`, par exemple dans l'onglet Objets (« Arrivés de la Factory »), avec l'image, le nom, le nombre de pièces et la position avec sa source et sa précision.
2. **Prendre** un paquet :
   - la recette entre dans la bibliothèque de l'ordinateur, comme « Appliquer ce texte » dans l'atelier ;
   - si `landmark` n'est pas `null`, le monument entre dans les monuments connus. Ils sont dans `landmarks.js`, livré avec la page, plus ceux de l'ordinateur : il faut un endroit pour ces derniers, par exemple une clé `circuit-editor.landmarks` ;
   - l'éditeur réécrit le paquet avec `"status": "taken"` et `"taken": {"date": "<ISO>", "note": "…"}`, ou `"status": "refused"` avec la raison.
   
   C'est le même aller-retour que pour les demandes d'amélioration (`geomedia/requests/`).
3. Ensuite, comme d'habitude : « Partager sur le site » pour la recette, et un commit de la ligne dans `landmarks.js` pour que le monument vaille pour tous. L'éditeur peut proposer le texte de cette ligne.

**Accès** : par un accès de Chrome en lecture et en écriture à ce seul dossier, à part de la médiathèque. L'éditeur ne lit aucun fichier `.part`, seulement `<sorte>.json` et les deux images nommées par le paquet.

## 2. Recaler les monuments sur OpenStreetMap, dans l'éditeur aussi

Le GPS d'un téléphone est trop grossier pour placer un monument. Mesuré le 5 décembre 2026 (Galaxy A56) :

- 69 photos d'un scooter ne portent que 6 positions distinctes, et 22 photos d'un rond-point seulement 3 : le téléphone garde une position ancienne, puis saute de 13 à 29 m ;
- le centre de ces positions tombe sur l'objet à 8 à 16 m près, assez pour poser un monument de rond-point sur la chaussée ;
- elles ne donnent ni le cap ni l'échelle.

OpenStreetMap, lui, avait le monument du rond-point (« Seals with globe & heart », `node/6179966386`), à 9,5 m de la position GPS.

La Factory recale donc ainsi (code : `processing/geolocation.py` et `processing/osm_snap.py`, dans le dépôt public de la Factory). Ce serait bien que l'éditeur fasse **la même chose**, pour que les deux tombent au même endroit :

1. **Position GPS d'un lot de photos** : la moyenne des positions *distinctes* (arrondies à 6 décimales), car une position répétée sur dix photos ne compte qu'une fois. Incertitude : la plus grande distance d'une position distincte à cette moyenne, 5 m au moins.
2. **Recherche** : une requête Overpass dans un rayon égal à l'incertitude plus 25 m, sur ces étiquettes, dans cet ordre :
   - `junction=roundabout`, `junction=circular` : le centre de l'anneau, moyenne des nœuds, le nœud de fermeture compté une fois ;
   - `highway=mini_roundabout` ;
   - `historic=monument|memorial|statue`, `memorial=statue` ;
   - `tourism=artwork`, `amenity=fountain` ;
   - `man_made=obelisk|monument` ;
   - `amenity=place_of_worship`.
   
   Pour une voie ou une relation, prendre le centre de la géométrie (`out tags geom`).
3. **Choix** : le candidat le plus proche est retenu d'office seulement s'il est **dans le rayon d'incertitude**. Sinon, on garde la position GPS et on montre les candidats. L'auteur peut toujours prendre un autre candidat, revenir au GPS, ou déplacer à la main.
4. **Où s'en servir** :
   - pour un `monument_pending` posé d'après une photo marquée « Monument » ;
   - pour un monument de `landmarks.js` sans `osm` ;
   - et à la réception d'un paquet `"source_kind": "gps"`.
   
   Dans `landmarks.js`, le champ `osm` garde l'élément retenu. La mention « © OpenStreetMap contributors » est déjà affichée par l'éditeur.
5. **Le cap** n'est donné ni par le GPS ni par OpenStreetMap. `null` (« vers la route ») reste le défaut ; l'auteur le règle dans l'éditeur, et la Factory le reprend s'il est saisi chez elle (`chantrea-3d locate <objet> --heading <degrés>`).

**Précisions pour que les deux codes tombent au même point** (ajoutées après la réponse de l'éditeur, 5 décembre 2026) :

- **Distance** : plane, projection équirectangulaire locale. `est = radians(Δlon) × 6 378 137 × cos(radians(lat0))`, `nord = radians(Δlat) × 6 378 137`, distance = `hypot(est, nord)`. `lat0` est la latitude de départ : la moyenne GPS pour l'incertitude, la position GPS pour la distance d'un candidat. Pas de haversine : à moins de 100 m, l'écart est négligeable, mais il changerait les arrondis.
- **Arrondis** :
  - moyenne GPS à 6 décimales ;
  - incertitude et écart à 0,1 m ;
  - candidats à 7 décimales, distance à 0,1 m ;
  - rayon de la requête arrondi à l'entier supérieur dans le texte Overpass.
- **Ordre des candidats** : la distance arrondie d'abord. À distance égale, le rang de la première étiquette reconnue dans la liste ci-dessus, puis node avant way avant relation, puis le plus petit identifiant. L'ordre des étiquettes ne sert donc qu'à départager.
- **Retenu d'office** : le premier de cet ordre, si sa distance arrondie est inférieure ou égale à l'incertitude arrondie.
- **Cas d'essai partagés** : `tests/cases/geo/*.json` dans le dépôt de la Factory. Chaque cas contient :
  - les positions des photos, le total de photos et la réponse Overpass enregistrée ;
  - le résultat attendu : position, incertitude et nombre de positions distinctes du lot, texte exact de la requête, candidats avec leur distance, élément retenu ou `null`.
  
  Ce sont des cas inventés autour d'un point fictif, aucune position de photo réelle ne va dans le dépôt public. Ils sont refaits par `tools/make_geo_cases.py`, et la Factory s'y tient par `tests/test_geo_cases.py`.

Pour essayer, la Factory peut déposer un paquet à la demande :

```
cd ~/videcode/3dfactory/chantrea-3d-factory
./chantrea-3d send scooter
```

Le scooter est sans monument utile : `--no-landmark` le dépose comme recette seule. Le rond-point suivra dès que sa hauteur est connue, ce qui fixera l'échelle de sa recette.
