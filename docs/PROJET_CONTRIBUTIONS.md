# Projet : faire modéliser les monuments que d'autres personnes photographient

État : **à discuter**. Rien n'est construit. Rédigé le 5 décembre 2026.

## Le but

Une personne photographie un monument qui lui tient à cœur (une statue de rond-point, un stupa, un portail de pagode) et envoie ses photos. La Factory en fait un modèle mesuré, puis :
- sa recette pour 3D Buggy ;
- sa place exacte (OpenStreetMap) ;
- son nom et sa ville.

L'éditeur de circuits le pose ensuite de lui-même sur tout circuit qui passe à côté. La personne voit son monument dans le jeu, à son nom si elle le souhaite.

## Ce qui existe déjà

| Pièce | Où |
|---|---|
| Des photos d'un tour complet au modèle mesuré, avec contrôle par Godot | Factory, photogrammétrie (15 à 60 min par objet, sur la batterie du portable) |
| Photos, vidéo ou archive .zip en entrée | interface de la Factory |
| Analyse rapide des photos (flou, nombre, doublons) et alignement seul (quelques minutes) | Factory : de quoi répondre vite « il manque des photos » |
| Position, nom et ville d'après le GPS et OpenStreetMap | Factory (`chantrea-3d locate`) |
| Recette et position envoyées à l'éditeur | Factory (`chantrea-3d send`), et l'éditeur à compléter (`docs/PROMPT_EDITEUR_CIRCUITS.md`) |
| Demandes d'amélioration d'un objet, avec aller-retour d'état | éditeur de circuits (`geomedia/requests/`) |
| Envoi au site avec un jeton (circuits, recettes partagées) | éditeur de circuits, site `stefan-cambodia.github.io` (GitHub Pages, sans serveur) |

**Ce qui manque :**
- un moyen de **recevoir** des photos de quelqu'un d'autre : le site est statique et ne peut pas stocker d'envoi ;
- une **file des demandes**, avec leur état ;
- les **règles** : droits, crédit, vie privée, tri des demandes.

## Le parcours proposé

1. **Guide de prise de vue**, une page du site : 20 à 40 photos en un tour complet, une tous les 10 à 20°, à hauteur d'homme puis un peu plus haut, GPS du téléphone allumé, sans zoom, sans personne en gros plan. C'est ce qui a manqué au rond-point : un secteur de 83° sans photo, et le dessus du socle peu visible.
2. **Envoi** : les photos, le nom du monument s'il est connu, un pseudonyme pour le crédit, et l'accord de licence. Plusieurs voies possibles, voir plus bas.
3. **Tri**, fait par toi : accepter ou refuser. Le portable ne fait qu'un calcul à la fois, sur batterie : il faut choisir.
4. **Vérification rapide**, automatique, quelques minutes : analyse des photos et alignement seul. On peut répondre tout de suite « 12 photos seulement, il en faut 20 » ou « un côté manque ».
5. **Modèle**, puis **position, nom et ville** d'après OpenStreetMap, puis **recette**, contrôlée par le jeu.
6. **Envoi à l'éditeur de circuits**, puis partage sur le site.
7. **Réponse** à la personne : l'image du modèle, et où le voir dans le jeu.

Dans l'interface de la Factory, cela ferait un onglet **« Demandes »** : une ligne par demande, avec son auteur, son monument, sa ville et son état. Les états : reçue, vérifiée, refusée (avec la raison), en calcul, modélisée, envoyée à l'éditeur, dans le jeu.

## Les voies d'envoi (à choisir)

| Voie | Pour la personne | Pour toi | Coût, risques |
|---|---|---|---|
| **A. Ce qui marche déjà** : la personne envoie un .zip ou un lien (Google Photos, Drive, Telegram, WhatsApp) | rien à installer | tu déposes le .zip dans l'interface, et la demande s'ouvre avec auteur et licence | aucun service à tenir. WhatsApp et Telegram compressent les photos et retirent le GPS : demander l'envoi « en fichier » |
| **B. Par l'éditeur de circuits** : « Demander un modèle de ce monument », pour qui fait déjà des circuits | dans l'outil qu'elle utilise | les demandes arrivent comme celles d'amélioration | les photos doivent encore voyager : même problème de stockage que C, ou un lien comme en A |
| **C. Un formulaire sur le site**, avec un petit service de stockage (par exemple un worker et un stockage de fichiers à quota gratuit) | le plus simple : un formulaire et un bouton | la Factory relève les demandes d'elle-même | un compte à ouvrir et un service public à tenir (abus, spam, fichiers illicites), donc un filtre. À faire seulement si le volume le justifie |

Ma recommandation : **commencer par A**, en y ajoutant tout de suite le guide de prise de vue et l'onglet « Demandes ». Ajouter **B** quand l'éditeur saura recevoir les paquets de la Factory, et **C** seulement s'il y a assez de demandes.

## Droits, crédit, vie privée

- **Licence** : la personne donne ses photos pour le modèle, sous une licence à choisir. Le modèle et la recette pourraient être en CC BY 4.0, avec crédit, ou en CC0. Le monument lui-même est dans l'espace public, mais certaines œuvres récentes ont un auteur : à garder en tête pour la publication.
- **Crédit** : un pseudonyme dans la recette (`by`) et dans le monument, ou rien si la personne le préfère.
- **Vie privée** :
  - les photos restent sur KODAK et ne sont jamais publiées ;
  - les copies de travail sont déjà sans GPS ni date ;
  - seule la position **du monument** sort, avec la ville ;
  - les personnes et les plaques présentes sur les photos ne vont pas dans le modèle, qui ne garde que l'objet détouré ;
  - le contact de la personne (pour lui répondre) reste dans la demande et ne sort pas.
- **Ce qu'on refuse** : les lieux privés, les objets qui ne sont pas des monuments ou du décor public, et les photos de personnes.

## Capacité

Un objet demande environ 15 min de calcul pour 22 photos, jusqu'à une heure pour 70, plus quelques minutes de recette. Le portable tourne sur batterie et ne fait qu'un calcul lourd à la fois. Comptons **quelques monuments par jour**, pas plus. Le tri (étape 3) n'est donc pas une formalité.

## À décider

1. La voie d'envoi pour commencer : A, comme je le propose, B ou C.
2. La licence demandée (CC BY 4.0 ou CC0) et la forme du crédit.
3. Qui trie : toi seul, ou aussi d'autres personnes plus tard.
4. Le guide de prise de vue sur le site : en français, anglais et khmer, comme l'éditeur ?
5. Où vont les modèles finis : seulement 3D Buggy, ou aussi une page publique « Monuments du Cambodge » (galerie, carte par ville) ?
