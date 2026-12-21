/* quelle fenêtre est sous la souris ? (liste chaînée, 200 essais) */
#include "perf.h"
struct fen { struct fen *suiv; int x, y, l, h; };
struct fen f[12];
struct fen *noyau(struct fen *f, int x, int y);

#ifdef ASM
asm(".include \"fenetres.s\"");
#else
struct fen *noyau(struct fen *f, int x, int y) {
    for (; f; f = f->suiv)
        if (x >= f->x && x < f->x + f->l && y >= f->y && y < f->y + f->h) return f;
    return 0;
}
#endif

int main(void) {
    int i, s, x, y;
    struct fen *r;
    for (i = 0; i < 12; i++) {
        f[i].x = hasard() % 1000; f[i].y = hasard() % 600;
        f[i].l = 50 + hasard() % 300; f[i].h = 50 + hasard() % 200;
        f[i].suiv = i < 11 ? f + i + 1 : 0;
    }
    s = 0;
    for (i = 0; i < 200; i++) {
        x = hasard() % 1280; y = hasard() % 720;
        CHRONO = 1;
        r = noyau(f, x, y);
        CHRONO = 0;
        s = s * 13 + (r ? r - f : 99);
    }
    printf("%x\n", s);
    return 0;
}
