# 24. Le modeleur : ne garder que les traits utiles

**v0.2, 27/12/2026**, accepté par Téo. Contrat, écrit avant le code. Étape C du [rapport 22](22_plus_de_faces.md). Choix de Téo : le modeleur choisit seul, une touche réaffiche tout.

**Fini quand** un cylindre de 64 côtés s'affiche sans ses 64 traits verticaux, avec son contour, et que le personnage reste lisible.

## 1. Quels traits restent

En vue opaque, une arête est tracée si **une** de ces conditions est vraie :

| Condition | Exemple |
|---|---|
| ses deux faces n'ont pas la même couleur | le bord d'une étoile |
| elles font un pli de plus de **40°** | l'arête d'une boîte, un chanfrein à 45° |
| une seule des deux est tournée vers nous | le contour, qui suit la vue |
| elle n'a qu'une face, ou plus de deux | le bord d'un trou |
| ses deux bouts sont choisis | la sélection, en orange |

Un cylindre de 9 côtés et plus paraît donc lisse (pli de 40° ou moins) ; à 8 côtés, ses arêtes restent.

## 2. La touche

- **F** : traits choisis, ou tous les traits. Au lancement : traits choisis. Le choix reste jusqu'à la fermeture.
- Le bandeau le dit un instant : `traits : les utiles` ou `traits : tous`.
- En transparent et en fil de fer, tous les traits restent.
- Un trait caché **se choisit toujours** au clic ; il apparaît alors en orange.
- Rien ne change dans les fichiers.

## 3. Dans le programme

- Pour chaque coin, le modeleur garde la face voisine et trois marques (bord, couleur, pli) : 1 280 mots, dans la place libre de la banque 3 (2 242 mots). Calculé quand les faces changent ; un tirage ne recalcule que les plis.
- Estimation : 300 à 450 mots de code, surtout en banque 3 ; il en reste 446 en banque 1. Mes estimations ont souvent été trop basses.
- Vitesse à tenir : rotation à 60 images par seconde sur le personnage et la sphère.

## 4. Bancs

Chaque condition seule ; pli de 39° et de 41° ; contour sous 32 vues ; objet ouvert ; F, sélection et clic sur un trait caché ; après extruder, couleur, annuler. Bancs d'avant : repassés avec tous les traits, puis un passage avec les traits choisis.
