/* vague.c : la Vague d'Irchystem (rapport 06 §5) : une grille de 28 x 22 cases qui ondule, vue penchée comme vague()
   de maquettes/bureau.py, dessinée par la carte : matrice(), sommets(), sommet() et lignes() (LINE_V).
   Les sinus et la forme des rides viennent de vague.h (apps/vague_tables.py) : ici, rien que des entiers.

   La carte n'a que 256 places de sommets : on envoie une rangée à la fois (29 sommets, places 0-28 ou 32-60), et l'on
   trace ses traits vers la rangée d'avant, encore là. Une image par IMAGE reçu ; l'onde avance avec ms(). */
#include "irx.h"
#include "vague.h"

enum { L = 520, NX = 28, NY = 22, FOCALE = 582 };
int M[9] = { 16384, 0, 0,  0, 11168, 11988,  0, 11988, -11168 };   /* penchée de 0,75 rad (Q14) */
int T[3] = { 0, 0, 3072 };                                          /* à 3 unités */

int f;

int ride(int r, int t) { return (r >> 8) * SIN[(r + 64 - t) & 255]; }

void dessine(int t1, int t2) {
    int i, j, a, b, n, z;
    effacer(f, NOIR);
    sommets(f, L / 2, L / 2, FOCALE);
    matrice(M, T);
    n = 0;
    for (j = 0; j <= NY; j++) {
        b = (j & 1) << 5;
        a = b ^ 32;
        for (i = 0; i <= NX; i++, n++) {
            z = ride(RA[n], t1) + ride(RB[n], t2) >> 5;
            sommet(b + i, XS[i], YS[j], z, BLANC);
        }
        for (i = 0; i <= NX; i++) {
            if (!j) { if (i < NX) lignes(b + i, b + i + 1, b + i + 1); }
            else lignes(a + i, b + i, i < NX ? b + i + 1 : b + i);
        }
    }
    montrer(f);
}

int main(void) {
    struct evt e;
    int t, d, r, t1, t2;
    f = fenetre("Vague", L, L);
    if (f < 0) return 1;
    images(f, 1);
    t = ms();
    r = t1 = t2 = 0;
    dessine(0, 0);
    while (evenement(f, &e) != FERMER) {
        if (e.type != IMAGE) continue;
        d = ms() - t;              /* (16 bits : la différence reste juste) */
        t += d;
        r += d;
        while (r >= 6) { r -= 6; t1++; if (t1 & 1) t2++; }   /* une ride : un tour en 1,5 s ; l'autre, en 3 s */
        dessine(t1, t2);
    }
    return 0;
}
