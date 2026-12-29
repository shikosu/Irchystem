/* TIC.c : ouvre une petite fenêtre animée et écrit « @TIC n » sur l'UART toutes les 20 images reçues : tant que n monte, le bureau vit (rapport 31 §2). */
#include "irx8.h"
int main() {
    struct evt e; int f, k = 0, n = 0;
    f = NK->fenetre("TIC", 120, 40);
    NK->placer(f, 900, 480);            /* loin du Terminal : son texte reste lisible */
    NK->effacer(f, 0xFFFF);
    NK->montrer(f);
    NK->images(f, 1);
    ps("@TIC OUVERT "); pn(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) return 0;
        if (e.type == E_IMAGE && ++k == 20) { k = 0; ps("@TIC "); pn(++n); pc('\n'); }
    }
}
