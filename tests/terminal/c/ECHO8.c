/* ECHO8.c : écrit ses arguments puis une fin de ligne, dans ma sortie (vers_parent) ; rend 0. */
#include "irx8.h"
char buf[100];
int main() {
    int n;
    n = NK->lire_arguments(buf, 100);
    NK->vers_parent(buf, n);
    NK->vers_parent("\n", 1);          /* une chaîne de la banque de code : le noyau doit la recopier (contrat 08 §2.5) */
    return 0;
}
