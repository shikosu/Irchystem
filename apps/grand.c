/* grand.c : « Grand », programme de mesure (rapport 05 §7) : une zone utile de 520 x 520 entièrement
   redessinée à chaque image (IMAGE) : fond, damier de 8 x 8 cases qui glisse, et montrer(). */
#include "irx.h"

enum { L = 520, H = 520, C = 65 };

int main(void) {
    struct evt e;
    int f, i, j, d, c1, c2;
    f = fenetre("Grand", L, H);
    if (f < 0) return 1;
    images(f, 1);
    d = 0;
    c1 = rvb(250, 200, 60); c2 = rvb(60, 120, 250);
    for (;;) {
        if (evenement(f, &e) == FERMER) return 0;
        if (e.type != IMAGE) continue;
        d = (d + 2) % (2 * C);
        effacer(f, c1);
        for (j = 0; j < 8; j++)
            for (i = (j & 1) - 1; i < 8; i += 2) rect(f, i * C + d - C, j * C, C, C, c2);
        montrer(f);
    }
}
