/* trois_d.c : la bibliothèque 3D (rapport 07 §1). Inclus par trois_d.h. Les noms internes commencent par td_. */

#ifdef IM1
#define td_sommets ((int (**)())0x1040)[22]    /* la table du noyau (rapport 05 §6) */
#define td_matrice ((int (**)())0x1040)[23]
#define td_sommet  ((int (**)())0x1040)[24]
#define td_lignes  ((int (**)())0x1040)[25]
#else
void sommets(int f, int vue_x, int vue_y, int focale);     /* fournies par l'essai (rapport 07 §1.4) */
void matrice(int *m9, int *t3);
void sommet(int i, int x, int y, int z, int c);
void lignes(int i0, int i1, int i2);
#define td_sommets sommets
#define td_matrice matrice
#define td_sommet  sommet
#define td_lignes  lignes
#endif

int td_sin[256] = {               /* arrondi de 16384 · sin(2π·a/256) */
    0, 402, 804, 1205, 1606, 2006, 2404, 2801, 3196, 3590, 3981, 4370, 4756, 5139, 5520, 5897,
    6270, 6639, 7005, 7366, 7723, 8076, 8423, 8765, 9102, 9434, 9760, 10080, 10394, 10702, 11003, 11297,
    11585, 11866, 12140, 12406, 12665, 12916, 13160, 13395, 13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978,
    15137, 15286, 15426, 15557, 15679, 15791, 15893, 15986, 16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379,
    16384, 16379, 16364, 16340, 16305, 16261, 16207, 16143, 16069, 15986, 15893, 15791, 15679, 15557, 15426, 15286,
    15137, 14978, 14811, 14635, 14449, 14256, 14053, 13842, 13623, 13395, 13160, 12916, 12665, 12406, 12140, 11866,
    11585, 11297, 11003, 10702, 10394, 10080, 9760, 9434, 9102, 8765, 8423, 8076, 7723, 7366, 7005, 6639,
    6270, 5897, 5520, 5139, 4756, 4370, 3981, 3590, 3196, 2801, 2404, 2006, 1606, 1205, 804, 402,
    0, -402, -804, -1205, -1606, -2006, -2404, -2801, -3196, -3590, -3981, -4370, -4756, -5139, -5520, -5897,
    -6270, -6639, -7005, -7366, -7723, -8076, -8423, -8765, -9102, -9434, -9760, -10080, -10394, -10702, -11003, -11297,
    -11585, -11866, -12140, -12406, -12665, -12916, -13160, -13395, -13623, -13842, -14053, -14256, -14449, -14635, -14811, -14978,
    -15137, -15286, -15426, -15557, -15679, -15791, -15893, -15986, -16069, -16143, -16207, -16261, -16305, -16340, -16364, -16379,
    -16384, -16379, -16364, -16340, -16305, -16261, -16207, -16143, -16069, -15986, -15893, -15791, -15679, -15557, -15426, -15286,
    -15137, -14978, -14811, -14635, -14449, -14256, -14053, -13842, -13623, -13395, -13160, -12916, -12665, -12406, -12140, -11866,
    -11585, -11297, -11003, -10702, -10394, -10080, -9760, -9434, -9102, -8765, -8423, -8076, -7723, -7366, -7005, -6639,
    -6270, -5897, -5520, -5139, -4756, -4370, -3981, -3590, -3196, -2801, -2404, -2006, -1606, -1205, -804, -402,
};

int sinus(int a) { return td_sin[a & 255]; }
int cosinus(int a) { return td_sin[a + 64 & 255]; }

/* (a0·b0 + a1·b1 + a2·b2 + 8192) >> 14, la somme sur 32 bits (rapport 07 §1.1) */
#ifdef IM1
int td_prod3(int a0, int b0, int a1, int b1, int a2, int b2) {
    unsigned l, p;
    int h;
    l = 8192;
    p = a0 * b0; h = mulh(a0, b0); l += p; if (l < p) h++;
    p = a1 * b1; h += mulh(a1, b1); l += p; if (l < p) h++;
    p = a2 * b2; h += mulh(a2, b2); l += p; if (l < p) h++;
    return h << 2 | l >> 14;
}
#else
int td_prod3(int a0, int b0, int a1, int b1, int a2, int b2) {
    return (a0 * b0 + a1 * b1 + a2 * b2 + 8192) >> 14;
}
#endif

void composer(int *m9, int *a9, int *b9) {
    int r[9], i, j;
    for (i = 0; i < 3; i++)
        for (j = 0; j < 3; j++)
            r[3 * i + j] = td_prod3(a9[3 * i], b9[j], a9[3 * i + 1], b9[3 + j], a9[3 * i + 2], b9[6 + j]);
    for (i = 0; i < 9; i++) m9[i] = r[i];
}

void td_rx(int *m, int a) {        /* [[1, 0, 0], [0, c, −s], [0, s, c]] */
    int c, s;
    c = cosinus(a); s = sinus(a);
    m[0] = 16384; m[1] = 0; m[2] = 0;
    m[3] = 0; m[4] = c; m[5] = 0 - s;
    m[6] = 0; m[7] = s; m[8] = c;
}

void td_ry(int *m, int a) {        /* [[c, 0, s], [0, 1, 0], [−s, 0, c]] */
    int c, s;
    c = cosinus(a); s = sinus(a);
    m[0] = c; m[1] = 0; m[2] = s;
    m[3] = 0; m[4] = 16384; m[5] = 0;
    m[6] = 0 - s; m[7] = 0; m[8] = c;
}

void tourner(int *m9, int ax, int ay, int az) {
    int x[9], y[9];
    int c, s;
    td_rx(x, ax);
    td_ry(y, ay);
    composer(y, y, x);             /* Ry·Rx */
    c = cosinus(az); s = sinus(az);
    x[0] = c; x[1] = 0 - s; x[2] = 0;    /* Rz */
    x[3] = s; x[4] = c; x[5] = 0;
    x[6] = 0; x[7] = 0; x[8] = 16384;
    composer(m9, x, y);
}

void voir(int f, struct camera *c) { td_sommets(f, c->cx, c->cy, c->focale); }

int dessiner(int f, struct objet *o, int *m9, int x, int y, int z, struct camera *c) {
    int v[9], m[9], t[3], d[3];
    int i, n, na, p, q;
    int *s, *a;
    (void)f;                       /* la cible est la zone de voir() */
    n = o->n;
    if (n > 256) return -1;
    td_rx(v, c->site);             /* V = Rx(site)·Ry(−cap) : le monde vu de la caméra */
    td_ry(m, 0 - c->cap);
    composer(v, v, m);
    composer(m, v, m9);
    d[0] = x - c->x; d[1] = y - c->y; d[2] = z - c->z;
    for (i = 0; i < 3; i++) t[i] = td_prod3(v[3 * i], d[0], v[3 * i + 1], d[1], v[3 * i + 2], d[2]);
    td_matrice(m, t);
    s = o->xyz;
    for (i = 0; i < n; i++) td_sommet(i, s[3 * i], s[3 * i + 1], s[3 * i + 2], o->couleur);
    a = o->aretes;                 /* (a, b) puis (b, c) : un LINE_V(a, b, c) ; une arête seule : LINE_V(a, b, b) */
    na = o->na;
    i = 0;
    while (i < na) {
        p = a[2 * i]; q = a[2 * i + 1];
        if (i + 1 < na && a[2 * i + 2] == q) {
            td_lignes(p, q, a[2 * i + 3]);
            i += 2;
        } else {
            td_lignes(p, q, q);
            i++;
        }
    }
    return 0;
}
