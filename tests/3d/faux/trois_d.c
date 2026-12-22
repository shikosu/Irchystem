/* trois_d.c (FAUX) : ma lecture du contrat 07 v0.2 §1 (conventions exactes). Sinus : table de 256 valeurs arrondies au plus proche ; produit : chaque terme
   (somme a·b + 8192) >> 14 sur 32 bits (calculée par mulh et le poids faible, sans long). */
int td_sin[256] = {
  0, 402, 804, 1205, 1606, 2006, 2404, 2801,
  3196, 3590, 3981, 4370, 4756, 5139, 5520, 5897,
  6270, 6639, 7005, 7366, 7723, 8076, 8423, 8765,
  9102, 9434, 9760, 10080, 10394, 10702, 11003, 11297,
  11585, 11866, 12140, 12406, 12665, 12916, 13160, 13395,
  13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978,
  15137, 15286, 15426, 15557, 15679, 15791, 15893, 15986,
  16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379,
  16384, 16379, 16364, 16340, 16305, 16261, 16207, 16143,
  16069, 15986, 15893, 15791, 15679, 15557, 15426, 15286,
  15137, 14978, 14811, 14635, 14449, 14256, 14053, 13842,
  13623, 13395, 13160, 12916, 12665, 12406, 12140, 11866,
  11585, 11297, 11003, 10702, 10394, 10080, 9760, 9434,
  9102, 8765, 8423, 8076, 7723, 7366, 7005, 6639,
  6270, 5897, 5520, 5139, 4756, 4370, 3981, 3590,
  3196, 2801, 2404, 2006, 1606, 1205, 804, 402,
  0, -402, -804, -1205, -1606, -2006, -2404, -2801,
  -3196, -3590, -3981, -4370, -4756, -5139, -5520, -5897,
  -6270, -6639, -7005, -7366, -7723, -8076, -8423, -8765,
  -9102, -9434, -9760, -10080, -10394, -10702, -11003, -11297,
  -11585, -11866, -12140, -12406, -12665, -12916, -13160, -13395,
  -13623, -13842, -14053, -14256, -14449, -14635, -14811, -14978,
  -15137, -15286, -15426, -15557, -15679, -15791, -15893, -15986,
  -16069, -16143, -16207, -16261, -16305, -16340, -16364, -16379,
  -16384, -16379, -16364, -16340, -16305, -16261, -16207, -16143,
  -16069, -15986, -15893, -15791, -15679, -15557, -15426, -15286,
  -15137, -14978, -14811, -14635, -14449, -14256, -14053, -13842,
  -13623, -13395, -13160, -12916, -12665, -12406, -12140, -11866,
  -11585, -11297, -11003, -10702, -10394, -10080, -9760, -9434,
  -9102, -8765, -8423, -8076, -7723, -7366, -7005, -6639,
  -6270, -5897, -5520, -5139, -4756, -4370, -3981, -3590,
  -3196, -2801, -2404, -2006, -1606, -1205, -804, -402};
#ifdef MAC_TEST
void sommets(int f, int vx, int vy, int focale);
void matrice(int *m9, int *t3);
void sommet(int i, int x, int y, int z, int c);
void lignes(int i0, int i1, int i2);
void td_sommets(int f, int x, int y, int fo) { sommets(f, x, y, fo); }
void td_matrice(int *m, int *t) { matrice(m, t); }
void td_sommet(int i, int x, int y, int z, int c) { sommet(i, x, y, z, c); }
void td_lignes(int a, int b, int c) { lignes(a, b, c); }
#else
#define TDK ((int (**)())0x1040)
void td_sommets(int f, int x, int y, int fo) { TDK[22](f, x, y, fo); }
void td_matrice(int *m, int *t) { TDK[23](m, t); }
void td_sommet(int i, int x, int y, int z, int c) { TDK[24](i, x, y, z, c); }
void td_lignes(int a, int b, int c) { TDK[25](a, b, c); }
#endif
int td_p3(int a0, int b0, int a1, int b1, int a2, int b2) {
    int hi; unsigned l0, l1, l2, sl, sh, lo;
    hi = mulh(a0, b0) + mulh(a1, b1) + mulh(a2, b2);
    l0 = (unsigned)(a0 * b0) & 0xFFFF; l1 = (unsigned)(a1 * b1) & 0xFFFF; l2 = (unsigned)(a2 * b2) & 0xFFFF;
    sl = (l0 & 255) + (l1 & 255) + (l2 & 255);
    sh = (l0 >> 8) + (l1 >> 8) + (l2 >> 8) + (sl >> 8);
    hi = hi + (sh >> 8);
    lo = ((sh & 255) << 8) | (sl & 255);
    if (lo >= 0xE000) { hi = hi + 1; lo = lo - 0xE000; } else lo = lo + 8192;
    return (hi << 2) + (lo >> 14);
}
int sinus(int a) { return td_sin[a & 255]; }
int cosinus(int a) { return td_sin[(a + 64) & 255]; }
void composer(int *m9, int *a9, int *b9) {
    int r[9]; int i, j;
    for (i = 0; i < 3; i++) for (j = 0; j < 3; j++)
        r[i * 3 + j] = td_p3(a9[i * 3], b9[j], a9[i * 3 + 1], b9[3 + j], a9[i * 3 + 2], b9[6 + j]);
    for (i = 0; i < 9; i++) m9[i] = r[i];
}
void td_rx(int *m, int a) { int i; for (i = 0; i < 9; i++) m[i] = 0; m[0] = 16384; m[4] = cosinus(a); m[5] = 0 - sinus(a); m[7] = sinus(a); m[8] = cosinus(a); }
void td_ry(int *m, int a) { int i; for (i = 0; i < 9; i++) m[i] = 0; m[0] = cosinus(a); m[2] = sinus(a); m[4] = 16384; m[6] = 0 - sinus(a); m[8] = cosinus(a); }
void td_rz(int *m, int a) { int i; for (i = 0; i < 9; i++) m[i] = 0; m[0] = cosinus(a); m[1] = 0 - sinus(a); m[3] = sinus(a); m[4] = cosinus(a); m[8] = 16384; }
void tourner(int *m9, int ax, int ay, int az) {
    int x[9], y[9], z[9];
    td_rx(x, ax); td_ry(y, ay); td_rz(z, az);
    composer(y, y, x);
    composer(m9, z, y);
}
void voir(int f, struct camera *c) { td_sommets(f, c->cx, c->cy, c->focale); }
int dessiner(int f, struct objet *o, int *m9, int x, int y, int z, struct camera *c) {
    int rx[9], ry[9], v[9], m[9], t[3], d[3], i, a, b, n;
    if (o->n > 256) return 0 - 1;
    td_rx(rx, c->site); td_ry(ry, 0 - c->cap);
    composer(v, rx, ry);                                 /* V = Rx(site)·Ry(−cap) */
    composer(m, v, m9);
    d[0] = x - c->x; d[1] = y - c->y; d[2] = z - c->z;
    for (i = 0; i < 3; i++) t[i] = td_p3(v[i * 3], d[0], v[i * 3 + 1], d[1], v[i * 3 + 2], d[2]);
    td_matrice(m, t);
    n = o->n;
    for (i = 0; i < n; i++) td_sommet(i, o->xyz[3 * i], o->xyz[3 * i + 1], o->xyz[3 * i + 2], o->couleur);
    i = 0;
    while (i < o->na) {
        a = o->aretes[2 * i]; b = o->aretes[2 * i + 1];
        if (i + 1 < o->na && o->aretes[2 * i + 2] == b) { td_lignes(a, b, o->aretes[2 * i + 3]); i = i + 2; }
        else { td_lignes(a, b, b); i = i + 1; }
    }
    return 0;
}
