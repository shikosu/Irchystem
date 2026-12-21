/* rotation et perspective de 200 points (Q14) */
#include "perf.h"
struct point { int x, y, z; };
struct point p[200];
int e[400];
int m[9] = { 14000, -5000, 6660, 8513, 11585, -9000, -4500, 11000, 12000 };
void noyau(struct point *p, struct point *f, int *e);

#ifdef ASM
asm(".include \"proj3d.s\"");
#else
void noyau(struct point *p, struct point *f, int *e) {
    int x, y, z;
    for (; p != f; p++) {
        x = mulh(m[0], p->x) + mulh(m[1], p->y) + mulh(m[2], p->z);
        y = mulh(m[3], p->x) + mulh(m[4], p->y) + mulh(m[5], p->z);
        z = mulh(m[6], p->x) + mulh(m[7], p->y) + mulh(m[8], p->z) + 500;
        *e++ = 640 + x * 100 / z;
        *e++ = 360 - y * 100 / z;
    }
}
#endif

int main(void) {
    int i;
    for (i = 0; i < 200; i++) {
        p[i].x = hasard() % 1000 - 500;
        p[i].y = hasard() % 1000 - 500;
        p[i].z = hasard() % 1000 - 500;
    }
    CHRONO = 1;
    noyau(p, p + 200, e);
    CHRONO = 0;
    printf("%d %d %x\n", e[0], e[1], somme(e, 400));
    return 0;
}
