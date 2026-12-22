/* fil.c : essai des fonctions 3D du noyau (sommets, matrice, sommet, lignes : rapport 05 §6, n° 22 à 25).
   Dessine une fois cinq cubes en fil de fer avec des matrices fixes, dont des sommets derrière (ze <= NEAR) et
   hors format (au-delà de 2 048 pixels), puis attend FERMER. Avec LINE_V (carte de l'étape 10) ou sans (le noyau
   projette et trace par LINE), la zone utile doit être la même au pixel près. */
#include "irx.h"

int cube[8][3] = {
    {-100, -100, -100}, {100, -100, -100}, {100, 100, -100}, {-100, 100, -100},
    {-100, -100, 100}, {100, -100, 100}, {100, 100, 100}, {-100, 100, 100}
};
/* Q2.14 : 16384 = 1 ; cos 30° = 14189, sin 30° = 8192 ; cos 45° = sin 45° = 11585 */
int mats[5][12] = {
    {16384, 0, 0, 0, 16384, 0, 0, 0, 16384, 0, 0, 500},
    {14189, 0, 8192, 0, 16384, 0, -8192, 0, 14189, -60, 20, 450},
    {11585, -11585, 0, 8192, 8192, -11585, 8192, 8192, 11585, 40, -30, 380},
    {16384, 0, 0, 0, 14189, -8192, 0, 8192, 14189, 0, 0, 90},      /* des sommets derrière le plan proche */
    {11585, 0, 11585, 0, 16384, 0, -11585, 0, 11585, 9000, 0, 300}    /* hors format : x au-delà de 2 048 px */
};
int coul[5];

int main(void) {
    struct evt e;
    int f, k, i, m[9], t[3];
    f = fenetre("Fil", 320, 240);
    if (f < 0) return 1;
    coul[0] = NOIR; coul[1] = rvb(200, 0, 0); coul[2] = rvb(0, 140, 0); coul[3] = BLEU; coul[4] = rvb(200, 0, 200);
    effacer(f, BLANC);
    sommets(f, 160, 120, 300);
    for (k = 0; k < 5; k++) {
        for (i = 0; i < 9; i++) m[i] = mats[k][i];
        for (i = 0; i < 3; i++) t[i] = mats[k][9 + i];
        matrice(m, t);
        for (i = 0; i < 8; i++) sommet(8 * k + i, cube[i][0], cube[i][1], cube[i][2], coul[k] + i);
        lignes(8 * k, 8 * k + 1, 8 * k + 2);       /* deux traits par commande */
        lignes(8 * k + 2, 8 * k + 3, 8 * k);
        lignes(8 * k + 4, 8 * k + 5, 8 * k + 6);
        lignes(8 * k + 6, 8 * k + 7, 8 * k + 4);
        for (i = 0; i < 4; i++) lignes(8 * k + i, 8 * k + 4 + i, 8 * k + 4 + i);   /* un seul trait (i2 = i1) */
    }
    lignes(200, 201, 202);                           /* sommets jamais écrits : rien */
    montrer(f);
    while (evenement(f, &e) != FERMER) ;
    return 0;
}
