# Feuille de route de Chantrea 3D Factory

Mise à jour le 28 décembre 2026. Ce qui est fait est dans `docs/JOURNAL.md` ; cette page dit ce qui vient, dans l'ordre.

## Fait depuis le 11 décembre

- **16 décembre, boucle de Kep** : cinq monuments modélisés et envoyés à l'éditeur de circuits. Garuda et dauphins par photogrammétrie ; statue dorée et calmar par TRELLIS.2 ; coquillage « I ♥ Kep » construit à la main en formes simples.
- **26 décembre** : un envoi identique ne crée plus de révision ; un modèle généré reçoit la position de ses photos sources ; chaque calcul mesure son coût en batterie (étape 12) ; galerie à 11 modèles.
- **26 décembre, à ton accord** : statue dorée recalée sur OpenStreetMap (±2 m) ; calmar et coquillage absents d'OpenStreetMap, gardés à ±15 m ; les trois republiés et renvoyés à l'éditeur avec leur position. Une republication ne perd plus le nom donné à un modèle généré.
- **26 décembre, 13 h** : Garuda et dauphins recalés sur le centre de leur rond-point (±2 m), republiés (la bibliothèque a maintenant leur recette) et renvoyés.
- **28 décembre, midi, à ton accord** : statue dorée avec socle publiée et renvoyée (révision 4) ; le recalage et la ville se cherchent dans l'extrait local, sans réseau ; la vue 3D charge three.js depuis une copie locale.
- **28 décembre, fin de matinée** : repérage le long des trajets (`chantrea-3d scout`, onglet « Repérage »). Sur sept trajets (124,5 km), OpenStreetMap connaît 19 monuments, statues ou œuvres à moins de 50 m, dont 14 pas encore modélisés. Lu dans un extrait gardé sur la machine : aucun trajet n'est envoyé.
- **28 décembre** : un modèle généré reçoit sa taille réelle (`scale`, fiche « Taille réelle ») et une retouche faite dans Blender se garde comme variante (`variant`, « Garder une retouche comme variante… »). Statue dorée (4 m) et calmar (2,68 m) sont en mètres dans la bibliothèque ; la statue avec socle (6,5 m) a son propre aperçu et sa version jeu.

## Maintenant : à faire par toi

| # | Quoi | Où |
|---|---|---|
| 1 | **Prendre** les cinq monuments de Kep, renvoyés avec leur position : Garuda (révision 6), dauphins (révision 4), statue dorée (**révision 4**, avec socle, du 28 décembre), calmar (révision 2), coquillage (révision 2). Le rond-point de Kampot (révision 4) y attend aussi, identique à ce que l'éditeur a déjà pris | éditeur de circuits, onglet Objets, encadré « Arrivés de la Factory » |
| 2 | Statue dorée : ~~laquelle garder ?~~ **avec socle**, choisie le 28 décembre, publiée et renvoyée. L'ancienne reste dans la bibliothèque sous le nom « Statue dorée de Kep (sans socle) » : la retirer ou la laisser ? | à me dire |
| 3 | Le monument sans nom d'OpenStreetMap à 16 m de la photo du coquillage : est-ce lui ? D'après les ombres, non. Si oui, je le choisis | à me dire |
| 4 | Calmar et coquillage restent à ±15 m : les poser à l'œil dans l'éditeur, ou me donner leur position | éditeur de circuits |
| 5 | Choisir les prochains monuments à photographier parmi les 14 que le repérage a trouvés le long de tes trajets (quatre sont au centre d'un rond-point) | interface, onglet « Repérage » |

## Ensuite : le rond-point de Kampot

- Côté manquant (entre 07:16:40 et 07:17:00) : 5 ou 6 photos, puis « Ajouter des photos… » et reconstruction. Toujours pas photographié (22 photos).
- 2 ou 3 photos du scooter garé près du socle affineraient la hauteur (4,77 m aujourd'hui).

## Puis : les outils de la Factory

11. ~~Découpe dans la vue 3D~~ : faite le 11 décembre, **utilisée sur un vrai modèle le 16** (gazon détaché des dauphins de Kep).
12. ~~Coût réel des calculs en batterie~~ : **mesure en place le 26 décembre**, dans chaque reconstruction, finition et génération, quel que soit le lanceur. Les durées annoncées viennent déjà de trois reconstructions réelles (0,29 à 0,67 min par photo). Le coût en pour-cent s'affichera dès la prochaine reconstruction complète.
12 bis. ~~Variante d'un modèle généré~~ : **faite le 28 décembre** (`chantrea-3d variant`, et dans l'interface). Elle passe par la finition comme un fichier importé, garde l'origine du modèle de départ, et sa retouche reste dans son dossier. Appliquée à la statue avec socle.
12 ter. ~~Hauteur d'un modèle généré~~ : **faite le 28 décembre** (`chantrea-3d scale`, fiche « Taille réelle »). La taille est donnée, jamais mesurée, et la fiche le dit ; la bibliothèque reçoit le modèle en mètres. Appliquée à la statue dorée et au calmar.
12 quater. ~~Vue 3D sans réseau~~ : **faite le 28 décembre, à ton accord**. three.js 0.170.0 est copié dans `third_party/three/` (1,4 Mio, `tools/fetch_three.py`, empreinte vérifiée) ; la page ne demande plus rien au réseau. Sans cette copie, elle retombe sur le CDN.
13. **Vraie vidéo** : l'entrée vidéo n'est essayée que sur une vidéo de synthèse. Un tour filmé à la GoPro (redressement en place depuis le 5 décembre) ou au téléphone reste à faire.
13 bis. ~~Repérer les monuments le long des balades~~ : **fait le 28 décembre** (`chantrea-3d scout`, onglet « Repérage »). Les trajets sont croisés avec un extrait d'OpenStreetMap gardé sur la machine (données du 12 novembre 2026), sans aucune requête. La liste dit ce qu'OpenStreetMap connaît, pas tout ce qui existe : le calmar de Kep, par exemple, n'y est pas.
13 ter. ~~Recalage sans réseau~~ : **fait le 28 décembre, à ton accord**. `locate --osm` lit l'extrait local (candidats et ville), avec les mêmes résultats qu'Overpass sur les six recalages déjà faits. « Chercher en ligne (Overpass) » reste pour des données du jour.
13 quater. ~~Du repérage à l'image~~ : **fait le 28 décembre**. La fiche d'un élément repéré montre les instants où une balade filmée passe devant, et ouvre « Image d'une vidéo… » à cet endroit. Résultat modeste : sur 19 monuments, 2 sont bien nets ; les copies 640 × 480 ne suffisent pas pour générer un modèle. Avec les vidéos pleine définition des cartes (`GX….MP4`) rangées à côté des copies, « Tirer cette image » les prendrait d'office.
14. **Adaptateur Cambodia Rally** : **bloqué par le jeu**. Vérifié le 26 décembre : aucune branche de Cambodia Rally ne lit les recettes de 3D Buggy (`object_recipe.gd`, `recipe_check.gd`), et sa branche principale n'a pas les circuits personnalisés. Il faut d'abord porter les recettes dans le jeu (session du jeu) ; l'adaptateur de la Factory suit alors celui de 3D Buggy, presque sans code.

## Plus tard : les monuments des autres (`docs/PROJET_CONTRIBUTIONS.md`)

15. Tes cinq décisions : la voie d'envoi, la licence, qui trie, les langues du guide, une page publique ou non. Le crédit est décidé : « Chantrea Systems ».
16. Le guide de prise de vue sur le site, d'après `docs/GUIDE_PRISE_DE_VUE.md`.
17. Un onglet « Demandes » dans l'interface : demande reçue, vérifiée ou refusée, puis modélisée, envoyée, et enfin dans le jeu.
18. Peut-être une page publique « Monuments du Cambodge », avec une galerie et une carte par ville.

## En attente de toi

- Les cinq points du tableau « Maintenant ».
- GitHub : le travail du 28 décembre est commité et poussé, à ton accord (`80a59cf`). Les chemins vers tes autres projets sont dans `config/settings.local.yaml`, hors du dépôt. L'identifiant OpenStreetMap du rond-point de Kampot n'est plus dans les fichiers, mais il reste dans l'historique public depuis le 5 décembre : dis-moi si tu veux que je réécrive l'historique pour l'en retirer.
- Porter les recettes dans Cambodia Rally (étape 14), si tu veux ses monuments aussi dans ce jeu.
- Les décisions du projet de contributions (15), quand tu veux.
