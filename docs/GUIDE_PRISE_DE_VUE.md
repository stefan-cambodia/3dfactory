# Guide de prise de vue

Rédigé le 5 décembre 2026, d'après les premiers objets réels :
- le scooter : 69 photos, toutes alignées ;
- le rond-point : 22 photos, avec un côté manquant de 83°.

Il vaut pour toi, et plus tard pour les personnes qui enverront leurs photos (`docs/PROJET_CONTRIBUTIONS.md`).

## Pour un modèle mesuré (photogrammétrie)

1. **Un seul objet, en entier** dans le cadre, sur chaque photo. Il doit être immobile, et de préférence mat : le verre et le chrome se reconstruisent mal.
2. **Un tour complet**, de **20 à 40 photos** à la même distance, une tous les **10 à 20°** : deux ou trois pas de côté à 5 m. Chaque photo partage les deux tiers de son image avec la précédente.
3. **Sans trou** : l'interface montre le plus grand angle sans photo. Au-delà de 40°, il manque un côté, et elle dit entre quelles deux photos en reprendre.
4. **Une seule hauteur suffit**, à hauteur d'homme. Un second tour plus haut, bras levé, aide pour le dessus d'un socle.
5. **Réglages du téléphone** :
   - **ni zoom**, **ni mode portrait** (arrière-plan flou), **ni filtre** ;
   - le même objectif d'un bout à l'autre ;
   - **GPS allumé** : il donne la position de l'objet sur la carte.
6. **Lumière égale** : le matin, ou par ciel couvert. Éviter le contre-jour et les ombres franches qui tournent avec le soleil.
7. **Peu de passage** : les gens et les véhicules qui bougent brouillent le modèle. D'où le matin tôt pour un rond-point.
8. **Envoi en fichiers** : WhatsApp et Telegram compressent les photos et retirent le GPS, sauf en mode « fichier » ou « document ». Un .zip, ou un dossier, convient.

## Pour l'échelle

Le modèle sort sans taille réelle. Il en faut **une seule dimension** :

- **mesurée au mètre ruban** : la hauteur totale, le diamètre du socle, la hauteur d'une marche. On la tape à la finition (« Hauteur réelle » ou « plus grande dimension »), ou on la donne à la règle 📏 de la vue 3D, entre les deux points correspondants ;
- **ou un objet de taille connue posé à côté**, mesuré sur une photo (« 📐 Mesurer sur une photo… »). Le scooter du catalogue mesure **1,076 m de haut** (rétroviseurs compris, du sol) et **1,870 m de long**. Mesurer la hauteur deux fois, jusqu'au rétroviseur proche puis jusqu'au lointain : chacun écarte la mesure de 6 % environ, dans un sens opposé, et la moyenne des deux est juste. Éviter les petites références (un pneu) : quelques pixels d'erreur y font 10 à 20 %.

### Avec le scooter (rond-point, prévu le 6 décembre au matin)

- Le garer **près du socle**, à 1 ou 2 m, roues sur la chaussée, béquille latérale, de profil par rapport à l'appareil.
- Faire **3 ou 4 photos**, chacune d'un côté différent, **comme celles du tour** : même distance (4 à 6 m), même hauteur, le monument bien visible. L'outil retrouve où l'appareil se tenait grâce aux points communs avec les photos du modèle : plus la photo leur ressemble, mieux c'est. Le scooter doit être entier, **roues comprises**, loin des bords de l'image.
- Dans l'outil (« 📐 Mesurer sur une photo… », puis « Une photo du disque… ») :
  - « Situer la photo dans le modèle » (environ 20 s) ;
  - cliquer **le bas de la roue arrière, là où elle touche le sol**, puis le haut du rétroviseur, juste au-dessus. Le monument n'a pas besoin d'être cliqué : sa hauteur sort du modèle ;
  - une mesure par photo ; la moyenne va à la finition, et l'écart entre les mesures donne la précision.
- Avec cette méthode, le scooter n'a plus besoin d'être à la même distance de l'appareil que le monument : la perspective est prise en compte. Sans elle (photo non située), il faut qu'il soit tout contre le socle.
- **Ordre** : d'abord ajouter les photos du côté manquant, reconstruire, puis faire une **finition sans échelle** ; ensuite mesurer, puis refaire la finition avec la hauteur. L'outil refuse de situer une photo dans une reconstruction plus récente que la finition.
- **Ces photos ne vont pas dans l'objet** : avec elles, le scooter entrerait dans le modèle du rond-point. Dans l'outil, les prendre par « Une photo du disque… ».

### Compléter le côté manquant du rond-point

L'interface montre le trou de 83°, entre les photos de **07:16:40** et **07:17:00**.
- Reprendre **5 ou 6 photos** en allant de l'une à l'autre, à la même hauteur et à la même distance que le premier tour, **sans le scooter**.
- Puis, sur la fiche : « Ajouter des photos… », refaire l'alignement et la reconstruction.

## Avec la GoPro (vidéo)

La Factory redresse l'objectif « Wide » de la GoPro d'après le polynôme que la caméra enregistre dans chaque vidéo.
- **Un tour filmé exprès** peut remplacer les photos : à pied, caméra tenue en main vers l'objet, un tour complet lent (30 à 60 s), à distance constante. Pas encore essayé sur une vraie vidéo de GoPro.
- **Caméra sur la poitrine, en scooter** : cocher « caméra sur la poitrine » à l'import, pour couper le bas de l'image (guidon, mains). Un monument croisé en roulant ne suffit pas : on ne le voit que d'un côté, petit et loin (essai du 5 décembre sur la balade de Kampot).
- **Une image d'une balade**, pour un modèle généré ou pour mesurer : « Image d'une vidéo… ».

## Pour un modèle généré (une ou deux photos)

- Une photo de trois quarts, objet entier, fond simple ; une seconde de dos si possible.
- Le modèle sera « non mesuré » : sa forme cachée est inventée. Il convient au décor, jamais à la mesure.
