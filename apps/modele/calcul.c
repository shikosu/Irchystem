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

/* ---- les angles : 256 pas par tour, Q14 (16 384 = 1), comme trois_d.c mais avec un quart de table : 191 mots de moins ---- */
const int quart[65] = {                  /* arrondi de 16384 · sin(2π·a/256) */
    0, 402, 804, 1205, 1606, 2006, 2404, 2801, 3196, 3590, 3981, 4370, 4756,
    5139, 5520, 5897, 6270, 6639, 7005, 7366, 7723, 8076, 8423, 8765, 9102, 9434,
    9760, 10080, 10394, 10702, 11003, 11297, 11585, 11866, 12140, 12406, 12665, 12916, 13160,
    13395, 13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978, 15137, 15286, 15426, 15557,
    15679, 15791, 15893, 15986, 16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379, 16384
};
int sinus(int a) {
    int k;
    k = a & 127;
    k = quart[k > 64 ? 128 - k : k];
    return a & 128 ? -k : k;
}
int sin16(unsigned a) {            /* 65 536 pas par tour, Q14 : la table, corrigée par ses voisins (sin(a+b), b petit) */
    int k, b, s;
    k = a >> 8;
    b = (a & 255) * 201 + 64 >> 7;
    s = sinus(k);
    acl = 8192;
    ach = 0;
    ajoute(s, 16384 - mulh(b * 2, b));
    ajoute(sinus(k + 64), b);
    return ach << 2 | acl >> 14;
}
int prod3(int *a, int *b) {        /* (a0·b0 + a1·b1 + a2·b2) / 16 384, au plus proche */
    acl = 8192;
    ach = 0;
    ajoute(a[0], b[0]); ajoute(a[1], b[1]); ajoute(a[2], b[2]);
    return ach << 2 | acl >> 14;
}
void vue_de(int *m, int cap, int site) {   /* m = Rx(-site) · Ry(-cap) */
    int c, s, d, t;
    c = sinus(cap + 64); s = sinus(cap);
    d = sinus(site + 64); t = sinus(site);
    m[0] = c;                m[1] = 0;  m[2] = -s;
    m[3] = muldiv(t, s, 16384);  m[4] = d;  m[5] = muldiv(t, c, 16384);
    m[6] = muldiv(d, s, 16384);  m[7] = -t; m[8] = muldiv(d, c, 16384);
}
