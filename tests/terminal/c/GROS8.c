/* GROS8.c : remplit la mémoire de la carte graphique (banc S14, rapport 09 §10). Argument : le nombre de blocs de 64 mots à laisser libres.
   Une fenêtre de 64 x 1 pixels, puis cacher() : sa surface prend tout le plus grand morceau libre, moins R blocs. Écrit « @GROS8 haut bas n » sur l'UART
   (adresse de la surface dans la carte, n images cachées d'un bloc chacune) et reste ouvert. */
#include "irx8.h"
struct suite { int pad[58]; int (*cacher)(); };
#define TS ((struct suite *)0x1040)
char arg[10];
int t[6];
unsigned adr[2];
struct evt e;
int main() {
    int f, r, i, n;
    NK->lire_arguments(arg, 10);
    r = 0;
    for (i = 0; arg[i] >= '0' && arg[i] <= '9'; i++) r = 10 * r + arg[i] - '0';
    f = NK->fenetre("Gros", 64, 1);
    NK->memoire_libre(t, 5);
    n = t[3] - r;                                  /* le bloc de la fenêtre est rendu par cacher() */
    if (!TS->cacher(f, n, adr)) { n = n - 1; if (!TS->cacher(f, n, adr)) n = -1; }
    ps("@GROS8 "); ph(adr[0]); pc(' '); ph(adr[1]); pc(' '); pn(n); pc('\n');
    while (NK->evenement(f, &e) != E_FERMER) ;
    return 0;
}
