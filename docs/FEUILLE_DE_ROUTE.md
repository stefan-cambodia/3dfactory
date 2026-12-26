# Feuille de route de Chantrea 3D Factory

Mise à jour le 26 décembre 2026. Ce qui est fait est dans `docs/JOURNAL.md` ; cette page dit ce qui vient, dans l'ordre.

## Fait depuis le 11 décembre

- **16 décembre, boucle de Kep** : cinq monuments modélisés et envoyés à l'éditeur de circuits. Garuda et dauphins par photogrammétrie ; statue dorée et calmar par TRELLIS.2 ; coquillage « I ♥ Kep » construit à la main en formes simples.
- **26 décembre** : un envoi identique ne crée plus de révision ; un modèle généré reçoit la position de ses photos sources ; chaque calcul mesure son coût en batterie (étape 12) ; galerie à 11 modèles.
- **26 décembre, à ton accord** : statue dorée recalée sur OpenStreetMap (±2 m) ; calmar et coquillage absents d'OpenStreetMap, gardés à ±15 m ; les trois republiés et renvoyés à l'éditeur avec leur position. Une republication ne perd plus le nom donné à un modèle généré.
- **26 décembre, 13 h** : Garuda et dauphins recalés sur le centre de leur rond-point (±2 m), republiés (la bibliothèque a maintenant leur recette) et renvoyés.

## Maintenant : à faire par toi

| # | Quoi | Où |
|---|---|---|
| 1 | **Prendre** les cinq monuments de Kep, renvoyés avec leur position : Garuda (révision 6), dauphins (révision 4), statue dorée (révision 3), calmar (révision 2), coquillage (révision 2). Le rond-point de Kampot (révision 4) y attend aussi, identique à ce que l'éditeur a déjà pris | éditeur de circuits, onglet Objets, encadré « Arrivés de la Factory » |
| 2 | Statue dorée : la bibliothèque a la version sans socle, l'éditeur la version avec socle. Laquelle garder ? | à me dire |
| 3 | Le monument sans nom d'OpenStreetMap à 16 m de la photo du coquillage : est-ce lui ? D'après les ombres, non. Si oui, je le choisis | à me dire |
| 4 | Calmar et coquillage restent à ±15 m : les poser à l'œil dans l'éditeur, ou me donner leur position | éditeur de circuits |

## Ensuite : le rond-point de Kampot

- Côté manquant (entre 07:16:40 et 07:17:00) : 5 ou 6 photos, puis « Ajouter des photos… » et reconstruction. Toujours pas photographié (22 photos).
- 2 ou 3 photos du scooter garé près du socle affineraient la hauteur (4,77 m aujourd'hui).

## Puis : les outils de la Factory

11. ~~Découpe dans la vue 3D~~ : faite le 11 décembre, **utilisée sur un vrai modèle le 16** (gazon détaché des dauphins de Kep).
12. ~~Coût réel des calculs en batterie~~ : **mesure en place le 26 décembre**, dans chaque reconstruction, finition et génération, quel que soit le lanceur. Les durées annoncées viennent déjà de trois reconstructions réelles (0,29 à 0,67 min par photo). Le coût en pour-cent s'affichera dès la prochaine reconstruction complète.
12 bis. **Variante d'un modèle généré** (socle ajouté, pièce retirée) : aujourd'hui elle n'a ni aperçu ni version jeu à elle, et l'aperçu envoyé à l'éditeur est celui du modèle de départ. À faire passer par la finition comme un modèle importé.
12 ter. **Hauteur d'un modèle généré** : `publish` ne garde pas la hauteur donnée à `recipe --height` ; la bibliothèque ne connaît donc pas la taille réelle de la statue ni du calmar.
13. **Vraie vidéo** : l'entrée vidéo n'est essayée que sur une vidéo de synthèse. Un tour filmé à la GoPro (redressement en place depuis le 5 décembre) ou au téléphone reste à faire.
13 bis. **Repérer les monuments le long des balades** : croiser les trajets de phlov avec OpenStreetMap, pour lister ce qui mérite d'être photographié. La boucle de Kep a maintenant son tracé (4,5 km) à côté de la balade de Kampot.
14. **Adaptateur Cambodia Rally** : **bloqué par le jeu**. Vérifié le 26 décembre : aucune branche de Cambodia Rally ne lit les recettes de 3D Buggy (`object_recipe.gd`, `recipe_check.gd`), et sa branche principale n'a pas les circuits personnalisés. Il faut d'abord porter les recettes dans le jeu (session du jeu) ; l'adaptateur de la Factory suit alors celui de 3D Buggy, presque sans code.

## Plus tard : les monuments des autres (`docs/PROJET_CONTRIBUTIONS.md`)

15. Tes cinq décisions : la voie d'envoi, la licence, qui trie, les langues du guide, une page publique ou non. Le crédit est décidé : « Chantrea Systems ».
16. Le guide de prise de vue sur le site, d'après `docs/GUIDE_PRISE_DE_VUE.md`.
17. Un onglet « Demandes » dans l'interface : demande reçue, vérifiée ou refusée, puis modélisée, envoyée, et enfin dans le jeu.
18. Peut-être une page publique « Monuments du Cambodge », avec une galerie et une carte par ville.

## En attente de toi

- Les quatre points du tableau « Maintenant ».
- GitHub : tout est poussé, travail du 26 décembre compris (`be210bb`) ; je ne commite et ne pousse que sur ta demande. L'identifiant OpenStreetMap du rond-point de Kampot n'est plus dans les fichiers, mais il reste dans l'historique public depuis le 5 décembre : dis-moi si tu veux que je réécrive l'historique pour l'en retirer.
- Porter les recettes dans Cambodia Rally (étape 14), si tu veux ses monuments aussi dans ce jeu.
- Les décisions du projet de contributions (15), quand tu veux.
