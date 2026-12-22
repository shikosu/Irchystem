/* suivre.c : le plus petit programme d'Irchystem qui fasse quelque chose.
   Une fenêtre de 300 x 200, un texte, et un carré rouge qui suit la souris. La ligne « Fermer » du menu de la fenêtre (son bouton est
   en haut à gauche) envoie FERMER : le programme ferme sa fenêtre et sort. Rapports 05 (noyau) et lib/irx.h. */
#include "irx.h"

enum { L = 300, H = 200, T = 24 };          /* zone utile de la fenêtre, côté du carré */

int main(void) {
    struct evt e;
    int f, mx, my;
    f = fenetre("Suivre", L, H);            /* -1 si le noyau n'a plus de place */
    if (f < 0) return 1;
    images(f, 1);                           /* le noyau envoie un événement IMAGE à chaque image (60 par seconde) */
    mx = L / 2;
    my = H / 2;
    for (;;) {
        if (evenement(f, &e) == FERMER) break;      /* rend la main aux autres programmes tant qu'il n'y a rien */
        if (e.type == BOUGE) {                      /* e.x, e.y : le pointeur dans la zone utile (il peut en sortir) */
            mx = e.x;
            my = e.y;
        }
        if (e.type != IMAGE) continue;              /* on dessine une fois par image, pas à chaque mouvement */
        if (mx < T / 2) mx = T / 2;                 /* le carré reste dans la zone */
        if (mx > L - T / 2) mx = L - T / 2;
        if (my < T / 2) my = T / 2;
        if (my > H - T / 2) my = H - T / 2;
        effacer(f, BLANC);
        texte(f, 8, 8, "Bouge la souris", NOIR, TRANSPARENT);
        rect(f, mx - T / 2, my - T / 2, T, T, rvb(220, 30, 30));
        montrer(f);                                 /* rien n'est visible avant montrer() */
    }
    fermer_fenetre(f);
    return 0;
}
