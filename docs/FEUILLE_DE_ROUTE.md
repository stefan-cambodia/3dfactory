# Feuille de route de Chantrea 3D Factory

Mise à jour le 5 décembre 2026. Ce qui est fait est dans `docs/JOURNAL.md` ; cette page dit ce qui vient, dans l'ordre.

## Maintenant : le rond-point au globe (6 décembre au matin)

| # | Étape | Qui | État |
|---|---|---|---|
| 1 | Photos, d'après `docs/GUIDE_PRISE_DE_VUE.md` : 5 ou 6 pour le côté manquant (entre 07:16:40 et 07:17:00, sans le scooter), puis 3 ou 4 avec le scooter garé contre le socle | toi | prévu demain matin |
| 2 | « Ajouter des photos… » (côté manquant), puis alignement et reconstruction, environ 20 min | interface | prêt |
| 3 | Finition sans échelle, puis « 📐 Mesurer sur une photo… » avec les photos du scooter, **situées dans le modèle** : hauteur réelle par la moyenne de 3 ou 4 mesures, sans erreur de perspective | interface | prêt (mesure située depuis le 5 décembre au soir) |
| 4 | Finition à l'échelle, export, recette 3D Buggy, publication | interface | prêt |
| 5 | Envoi à l'éditeur de circuits | interface | prêt (dossier retenu sur KODAK) |
| 6 | Galerie « Modèles Chantrea » avec le rond-point à l'échelle | moi | après 4 |

## Ensuite : avec l'éditeur de circuits

7. **Dossier de dépôt** : `/run/media/stefan/KODAK/editeur-circuits-depot/` est **retenu** ; c'est un dossier du disque externe réservé aux paquets. **Git** : la Factory fait un commit et pousse après chaque envoi si ce dossier est un dépôt git. Le dépôt est créé (privé : `stefan-cambodia/editeur-circuits-depot`).
8. **Étapes 31 et 32 de l'éditeur** (recevoir les paquets, recaler sur OpenStreetMap) : sur `main` du site, à lancer par toi dans la session de l'éditeur. Les cas d'essai partagés (`tests/cases/geo/`) tiennent les deux codes au même point.
9. Premier aller-retour réel : rond-point envoyé, pris par l'éditeur, posé sur un circuit de Kampot.

## Puis : les outils de la Factory

10. ~~Mesure sur photo sans erreur de perspective~~ : **faite le 5 décembre**. Reste à l'essayer sur les vraies photos du scooter, demain matin.
11. **Découpe dans la vue 3D** : retirer d'un modèle un passant, un véhicule ou un bout de décor avec une boîte, sans passer par Blender.
12. **Coût réel des calculs en batterie** : chaque calcul note la batterie au début et à la fin depuis le 5 décembre. Au bout de quelques reconstructions, les estimations de la fiche deviennent des mesures.
13. **Vraie vidéo** : l'entrée vidéo n'est essayée que sur une vidéo de synthèse. Un tour filmé à la GoPro (redressement en place depuis le 5 décembre) ou au téléphone reste à faire.
13 bis. **Repérer les monuments le long des balades** : croiser les trajets de phlov avec OpenStreetMap, pour lister ce qui mérite d'être photographié. Seule la balade de Kampot a un trajet pour l'instant.
14. **Adaptateur Cambodia Rally**, sur le modèle de celui de 3D Buggy.

## Plus tard : les monuments des autres (`docs/PROJET_CONTRIBUTIONS.md`)

15. Tes cinq décisions : la voie d'envoi, la licence, qui trie, les langues du guide, une page publique ou non. Le crédit est décidé : « Chantrea Systems ».
16. Le guide de prise de vue sur le site, d'après `docs/GUIDE_PRISE_DE_VUE.md`.
17. Un onglet « Demandes » dans l'interface : demande reçue, vérifiée ou refusée, puis modélisée, envoyée, et enfin dans le jeu.
18. Peut-être une page publique « Monuments du Cambodge », avec une galerie et une carte par ville.

## En attente de toi

- Pousser sur GitHub : **36 fichiers changés** depuis le dernier envoi (`3bb3e9e`). Je ne commite et ne pousse que sur ta demande.
- Les décisions du projet de contributions (15), quand tu veux.
