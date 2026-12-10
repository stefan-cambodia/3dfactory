# Feuille de route de Chantrea 3D Factory

Mise à jour le 11 décembre 2026. Ce qui est fait est dans `docs/JOURNAL.md` ; cette page dit ce qui vient, dans l'ordre.

## Fait le 6 décembre : le rond-point au globe

Fait par toi dans l'interface : photo du scooter située dans le modèle, hauteur mesurée, finition à 4,98 m, recette 3D Buggy de 185 pièces, publication, envoi ; l'éditeur l'a pris et posé sur le circuit test5. Galerie mise à jour le 10 décembre.

## Maintenant : finir le rond-point

| # | Étape | Qui | État |
|---|---|---|---|
| 1 | Hauteur revue le 10 décembre : 4,77 m (rétroviseurs seuls, référence du scooter corrigée à 1,076 m), contre 4,98 m. Finition, recette, publication, révision 2 envoyée | moi | **fait le 10 décembre** |
| 1 bis | ~~Prendre la révision 2 dans l'éditeur de circuits~~ | toi, session de l'éditeur | **fait** le 10/12 à 20 h 37 (test5) |
| 2 | Côté manquant (entre 07:16:40 et 07:17:00) : 5 ou 6 photos, puis « Ajouter des photos… » et reconstruction ; 2 ou 3 autres photos du scooter garé près du socle affineraient la hauteur | toi, puis l'interface | quand tu repasses |

## Ensuite : avec l'éditeur de circuits

7. **Dossier de dépôt** : `/run/media/stefan/KODAK/editeur-circuits-depot/` est **retenu** ; c'est un dossier du disque externe réservé aux paquets. **Git** : la Factory fait un commit et pousse après chaque envoi si ce dossier est un dépôt git. Le dépôt est créé (privé : `stefan-cambodia/editeur-circuits-depot`).
8. **Étapes 31 et 32 de l'éditeur** (recevoir les paquets, recaler sur OpenStreetMap) : sur `main` du site, à lancer par toi dans la session de l'éditeur. Les cas d'essai partagés (`tests/cases/geo/`) tiennent les deux codes au même point.
9. ~~Premier aller-retour réel~~ : **fait le 6 décembre** (rond-point posé sur le circuit test5).

## Puis : les outils de la Factory

10. ~~Mesure sur photo sans erreur de perspective~~ : **faite le 5 décembre**, essayée le 6 sur une vraie photo du scooter ; hauteur de référence corrigée le 10.
10 bis. ~~Ergonomie de l'interface~~ : **passe faite le 10 décembre** (barre de raccourcis, hauteurs, mesures, état des envois, essais rangés). Les deux colonnes d'une fiche se rééquilibrent depuis le même soir.
11. ~~Découpe dans la vue 3D~~ : **faite le 11 décembre** (outil « ✂ Découper », commande `chantrea-3d crop`). Essayée sur un objet fabriqué ; reste à s'en servir sur un vrai modèle (un passant ou un véhicule dans une reconstruction).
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

- GitHub : tout est poussé, découpe comprise (`67fb3e5`, 11 décembre). Je ne commite et ne pousse que sur ta demande.
- Les décisions du projet de contributions (15), quand tu veux.
