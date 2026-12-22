/* compteur.c : « Compteur », programme d'essai de l'étape 5 : compte les images (événement IMAGE)
   et fait courir une barre ; un clic dans la fenêtre met en pause ou repart. */
#include "irx.h"

enum { L = 240, H = 96 };

char txt[8];

void nombre(unsigned n) {          /* n en décimal, sur 5 chiffres */
    int i;
    for (i = 4; i >= 0; i--) { txt[i] = '0' + n % 10; n /= 10; }
    txt[5] = 0;
}

int main(void) {
    struct evt e;
    int f, x, marche;
    unsigned n;
    f = fenetre("Compteur", L, H);
    if (f < 0) return 1;
    images(f, 1);
    n = 0; x = 0; marche = 1;
    for (;;) {
        if (evenement(f, &e) == FERMER) return 0;
        if (e.type == APPUI) { marche = !marche; images(f, marche); }
        if (e.type != IMAGE) continue;
        n++;
        x = (x + 4) % (L - 40);
        effacer(f, BLANC);
        nombre(n);
        texte(f, L / 2 - 20, 24, txt, NOIR, TRANSPARENT);
        rect(f, x, 60, 40, 16, rvb(0, 160, 0));
        montrer(f);
    }
}
