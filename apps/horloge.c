/* horloge.c : l'Horloge d'Irchystem (rapport 06 §4) : le cadran de horloge() de maquettes/bureau.py (60 traits
   bleus, deux aiguilles noires) et une trotteuse rouge de 1 px. Elle se redessine quand heure() change.
   Les points viennent de horloge.h (apps/horloge_tables.py) : les mêmes que ceux de bureau.py, au pixel près. */
#include "irx.h"
#include "horloge.h"

enum { L = 170, C = 85, ROUGE = 0xD8E3 };          /* ROUGE = rvb(220, 30, 30) */

int f;

int nib(int k, int i) { return PAT[3 * k + (i >> 2)] >> (12 - 4 * (i & 3)) & 15; }

/* Une aiguille à l'angle a (demi-degrés) : 2 e + 1 traits, des pieds (C + d cos a, C + d sin a) à la pointe p. */
void aiguille(int a, unsigned p, int e) {
    int d, kc, ks;
    kc = HA[a] >> 8;
    ks = HA[a] & 255;
    for (d = -e; d <= e; d++)
        ligne(f, C + nib(kc, d + 4) - 4, C + nib(ks, d + 4) - 4, p >> 8, p & 255, NOIR);
}

void dessine(int h, int m, int s) {
    int i;
    effacer(f, BLANC);
    for (i = 0; i < 60; i++) ligne(f, TIC[2 * i] >> 8, TIC[2 * i] & 255, TIC[2 * i + 1] >> 8, TIC[2 * i + 1] & 255, BLEU);
    i = h % 12 * 60 + m;           /* petite aiguille : 30° par heure + 0,5° par minute */
    aiguille(i, HT[i], 4);
    aiguille(12 * m, MT[m], 3);    /* grande : 6° par minute */
    ligne(f, C, C, ST[s] >> 8, ST[s] & 255, ROUGE);
    montrer(f);
}

int main(void) {
    struct evt e;
    int h, m, s, vh, vm, vs;
    f = fenetre("Horloge", L, L);
    if (f < 0) return 1;
    images(f, 1);
    vh = -1;
    while (evenement(f, &e) != FERMER) {
        if (e.type != IMAGE) continue;
        heure(&h, &m, &s);
        if (h == vh && m == vm && s == vs) continue;
        vh = h; vm = m; vs = s;
        dessine(h, m, s);
    }
    return 0;
}
