/* FENETRE.c : ouvre une fenêtre de 600 × 340 (comme le Terminal), écrit « fenetre ouverte » dans ma sortie, puis attend. FERMER : écrit @FENETRE FERMER, rend 7.
   Avec l'argument « s » (sourd) : FERMER est écrit (@FENETRE SOURD) mais ignoré ; seul terminer(p, 1) l'arrête. */
#include "irx8.h"
char buf[8];
int main() {
    struct evt e; int f, sourd;
    NK->lire_arguments(buf, 8);
    sourd = buf[0] == 115;
    f = NK->fenetre("FEN8", 600, 340);
    NK->effacer(f, 0xFFFF);
    NK->montrer(f);
    ps("@FENETRE OUVERT "); pn(f); pc('\n');
    NK->vers_parent("fenetre ouverte\n", 16);
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) {
            if (sourd) { ps("@FENETRE SOURD\n"); continue; }
            ps("@FENETRE FERMER\n");
            return 7;
        }
    }
}
