/* struct : champs, pointeurs, listes chaînées, copie, tableaux de struct */
#include "libc.h"
struct point { int x, y; };
struct rect { struct point a, b; char *nom; int t[3]; };
struct cell { int v; struct cell *suiv; };
struct rect r = { { 1, 2 }, { 30, 40 }, "ecran", { 7, 8, 9 } };
struct point tp[4] = { { 1, 1 }, { 2, 4 }, { 3, 9 } };
int aire(struct rect *p) { return (p->b.x - p->a.x) * (p->b.y - p->a.y); }
int main(void) {
    struct rect s;
    struct cell c[5], *p;
    int i, n;
    printf("%d %s %d %d\n", aire(&r), r.nom, r.t[1], sizeof(struct rect));
    s = r;
    s.a.x = 0; s.t[2] = 100;
    printf("%d %d %d %d\n", aire(&s), aire(&r), s.t[2], r.t[2]);
    for (i = 0; i < 5; i++) { c[i].v = i * i; c[i].suiv = i < 4 ? &c[i + 1] : 0; }
    n = 0;
    for (p = c; p; p = p->suiv) n += p->v;
    printf("%d\n", n);
    n = 0;
    for (struct point *q = tp; q < tp + 4; q++) n = n * 10 + q->y;
    printf("%d %d\n", n, tp[1].x);
    tp[3] = tp[2];
    printf("%d %d\n", tp[3].x, (&tp[3])->y);
    return 0;
}
