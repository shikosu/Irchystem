# 24. Le modeleur : ne garder que les traits utiles

**v1.0, 27/12/2026** : fait (§5), essayé par Téo sur les vraies cartes (« tout est bon »). Le contrat (§1 à 4) a été écrit avant le code et accepté par Téo. Étape C du [rapport 22](22_plus_de_faces.md). Choix de Téo : le modeleur choisit seul, une touche réaffiche tout.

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

## 5. Réalisé

| Fichier | Rôle |
|---|---|
| `apps/modele/traits.c` | nouveau, banque 3 : la table des voisines et des marques, 1 280 mots au bout de la banque |
| `modele.c` | F, et `face()` qui choisit les traits à chaque image |
| `edition.c`, `lecture.c`, `assembler.c` | refaire la table quand les faces, les normales ou les couleurs changent |
| `relie.py` | refuse de fabriquer si les variables de la banque 3 touchent la table |
| `tests/modele/banc_traits.py` | les bancs, 377 cas |

**Place** : 300 mots de plus en banque 1 (il en reste 146), 9 en banque 2, 423 en banque 3 ; j'avais estimé 300 à 450 en tout. Pile : 164 mots au plus, 193 jamais touchés.

**Le seuil** est à 40,9° et non 40° : les cotes sont au dixième de millimètre, et un cylindre de 9 côtés (40° exactement) garderait sinon des traits au hasard.

**Vitesses** (émulateur, images/s)

| | Avant | Après |
|---|---|---|
| Rotation, personnage, sphère, pièce : un tour entier | 60 | 60 |
| Tirer un choix : pièce, personnage, sphère | 59, 44, 54 | 59, 42, 48 |
| Tirer tout : pièce, personnage, sphère | 60, 29, 32 | 59, 25, 30 |

La première écriture descendait à 53 en rotation sur le personnage. Trois corrections : le regard de chaque face n'est calculé qu'une fois, les coins partent sans appel de fonction au-delà de 255 sommets, et le cas « rien n'est choisi » a sa boucle à lui. Tirer coûte un peu plus qu'avant : les plis des faces qui bougent sont recalculés à chaque image.

**Bancs** : 377 cas pour les traits, 0 échec ; chaque trait envoyé à la carte est comparé au contrat, et la table à un calcul à part. Les 50 groupes de bancs d'avant passent dans les deux modes, 0 échec. Six programmes volontairement faux sont tous attrapés.
