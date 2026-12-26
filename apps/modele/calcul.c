/* calcul.c : les calculs du modeleur, en entiers (rapport 14). Un accumulateur de 32 bits, une division, une racine. */

unsigned acl;                      /* l'accumulateur : 32 bits signés */
int ach;

void ajoute(int a, int b) {        /* + a·b */
    unsigned p;
    p = a * b;
    ach += mulh(a, b);
    acl += p;
    if (acl < p) ach++;
}
int divise(int c) {                /* accumulateur / c (c > 0), au plus proche ; le quotient doit tenir en 16 bits */
    unsigned h, l, d;
    int i, neg;
    h = ach; l = acl; d = c;
    neg = ach < 0;
    if (neg) { l = -l; h = ~h; if (l == 0) h++; }
    l += d >> 1;
    if (l < d >> 1) h++;
    for (i = 0; i < 16; i++) {     /* le reste (h) reste sous d, donc sous 32 768 */
        h = h << 1 | l >> 15;
        l <<= 1;
        if (h >= d) { h -= d; l++; }
    }
    return neg ? -l : l;
}
int muldiv(int a, int b, int c) {  /* a·b / c, au plus proche */
    acl = ach = 0;
    ajoute(a, b);
    return divise(c);
}
int racine(void) {                 /* racine carrée de l'accumulateur (positif) */
    unsigned r, b, t, h;
    r = 0;
    for (b = 0x8000; b; b >>= 1) {
        t = r | b;
        h = mulhu(t, t);
        if (h < (unsigned)ach || h == ach && t * t <= acl) r = t;
    }
    return r;
}
