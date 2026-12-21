/* 60 lignes tracées dans une image de 128 x 96 en RAM */
#include "perf.h"
int img[128 * 96];
void noyau(int x0, int y0, int x1, int y1, int c);

#ifdef ASM
asm(".include \"bresenham.s\"");
#else
void noyau(int x0, int y0, int x1, int y1, int c) {
    int dx, dy, sx, sy, err, e2;
    int *p, *fin;
    sx = 1; dx = x1 - x0;
    if (dx < 0) { sx = -1; dx = -dx; }
    sy = 128; dy = y0 - y1;
    if (dy > 0) { sy = -128; dy = -dy; }
    err = dx + dy;
    p = img + y0 * 128 + x0;
    fin = img + y1 * 128 + x1;
    while (1) {
        *p = c;
        if (p == fin) return;
        e2 = err + err;
        if (e2 >= dy) { err += dy; p += sx; }
        if (e2 <= dx) { err += dx; p += sy; }
    }
}
#endif

int main(void) {
    int i, x0, y0, x1, y1;
    for (i = 0; i < 60; i++) {
        x0 = hasard() & 127; x1 = hasard() & 127;
        y0 = hasard() % 96; y1 = hasard() % 96;
        CHRONO = 1;
        noyau(x0, y0, x1, y1, i + 1);
        CHRONO = 0;
    }
    printf("%x\n", somme(img, 128 * 96));
    return 0;
}
