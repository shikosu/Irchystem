/* TICK.c : « tick NOM X Y [p|s] » : compte les tours où il a la main (un événement IMAGE par tour du noyau).
   UART : @NOM OUVERT f, @NOM K à chaque IMAGE, @NOM T code à chaque touche, @NOM FERMER. p : lance un enfant attaché « FILS » (au-dessous) ; s : sourd, FERMER est dit mais ignoré. */
#include "commun.h"
char nom[12];
void dire(char *s) { pc('@'); ps(nom); pc(' '); ps(s); }
int main() {
    struct evt e; int f, x, y, i, p, sourd;
    lire_args();
    i = 0;
    while (arg[apos] == ' ') apos++;
    while (arg[apos] && arg[apos] != ' ' && i < 10) nom[i++] = arg[apos++];
    nom[i] = 0;
    x = nombre(); y = nombre();
    while (arg[apos] == ' ') apos++;
    p = arg[apos] == 'p';
    sourd = arg[apos] == 's';
    f = NK->fenetre(nom, 100, 40);
    NK->placer(f, x, y);
    NK->effacer(f, 0xFFFF); NK->montrer(f);
    if (p) NK->lancer_avec("TICK.IRX", "FILS 900 600", 1);
    NK->images(f, 1);
    dire("OUVERT "); pn(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_IMAGE) dire("K\n");
        if (e.type == E_TOUCHE) { dire("T "); pn(e.touche); pc('\n'); }
        if (e.type == E_FERMER) { dire("FERMER\n"); if (!sourd) return 0; }
    }
}
