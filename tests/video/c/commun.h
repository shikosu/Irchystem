/* commun.h : lecture des arguments des programmes d'essai de la vidéo (nombres décimaux non signés séparés par des espaces).
   irx8.h (tests/terminal) donne la table du noyau des entrées 0 à 56, les événements et l'UART. */
#include "irx8.h"
#define E_QUIT 0
char arg[64];
int apos;
void lire_args() { int n; n = NK->lire_arguments(arg, 64); apos = 0; }
unsigned nombre() {
    unsigned v;
    v = 0;
    while (arg[apos] == ' ') apos++;
    while (arg[apos] >= '0' && arg[apos] <= '9') { v = v * 10 + (arg[apos] - '0'); apos++; }
    return v;
}
