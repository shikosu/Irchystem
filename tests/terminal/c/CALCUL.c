/* CALCUL.c : un programme qui calcule : une petite fenêtre animée (une IMAGE par image) ; à chaque image il occupe le processeur pendant 12 ms (attente active sur ms()). */
#include "irx8.h"
int main() {
    struct evt e; int f, t;
    f = NK->fenetre("CALC", 100, 40);
    NK->images(f, 1);
    NK->montrer(f);
    ps("@CALCUL OUVERT "); pn(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) return 0;
        t = NK->ms();
        while (((NK->ms() - t) & 0xFFFF) < 12) ;
    }
}
