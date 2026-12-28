/* COUVRE.c : « couvre X Y L H [NOM] » : une fenêtre de zone utile L x H, cadre en (X, Y), pour recouvrir la vidéo. Touche q : quitte. */
#include "commun.h"
int main() {
    struct evt e; int f, x, y, l, h;
    lire_args(); x = nombre(); y = nombre(); l = nombre(); h = nombre();
    f = NK->fenetre("COUVRE", l, h);
    NK->placer(f, x, y);
    NK->effacer(f, 0x07E0); NK->montrer(f);
    ps("@COUVRE OUVERT "); pn(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) return 0;
        if (e.type == E_TOUCHE && e.touche == 'q') { ps("@COUVRE FIN\n"); return 0; }
    }
}
