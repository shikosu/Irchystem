/* carre.c : « Carré », programme d'essai de l'étape 5 : un carré bleu suit le pointeur dans la
   fenêtre ; le bouton gauche le rend rouge tant qu'il est tenu. */
#include "irx.h"

enum { L = 320, H = 240, C = 24 };

int main(void) {
    struct evt e;
    int f, x, y, coul;
    f = fenetre("Carré", L, H);
    if (f < 0) return 1;
    x = L / 2; y = H / 2;
    coul = BLEU;
    for (;;) {
        effacer(f, BLANC);
        rect(f, x - C / 2, y - C / 2, C, C, coul);
        texte(f, 8, H - 20, "Bougez la souris ici", NOIR, TRANSPARENT);
        montrer(f);
        do {
            if (evenement(f, &e) == FERMER) return 0;
        } while (e.type != BOUGE && e.type != APPUI && e.type != LACHE);
        x = e.x; y = e.y;
        if (e.type == APPUI && e.boutons == B_GAUCHE) coul = rvb(220, 0, 0);
        if (e.type == LACHE && e.boutons == B_GAUCHE) coul = BLEU;
    }
}
