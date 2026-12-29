/* vue.c : de l'objet à l'écran (rapport 14 §3), et les faces choisies. Les banques 1 et 4 en ont chacune une copie. */

int vue(int s, int i) { return (S[s * 3 + i] * 2 - bm[i]) << dec >> 1; }   /* une coordonnée, en unités de la vue */

void angle(void) {                 /* M = Rx(-site) · Ry(-cap), sans perspective : ze = tz partout */
    vue_de(m, cap, site);
    tz = 16384;
    foc = muldiv(p4, tz >> 2, rayon);
    while (foc > 1023) { foc = foc + 1 >> 1; tz >>= 1; }
}
/* ---- à l'écran ---- */
int ecran(int *v, int l, int f) {  /* v en unités de la vue ; l = 0 : décalage en x, 3 : en y (vers le haut) ; fois f / tz */
    int p, k;
    p = prod3(m + l, v);
    acl = tz >> 1; ach = 0;
    ajoute(p, f);
    for (k = tz; k < 16384; k <<= 1) { ach = ach << 1 | acl >> 15; acl <<= 1; }
    return ach << 2 | acl >> 14;
}
void point(int *v, int *x, int *y) { *x = CX + dx + ecran(v, 0, foc); *y = CY + dy - ecran(v, 3, foc); }
void sommet_ecran(int s, int *x, int *y) {
    int v[3];
    v[0] = vue(s, 0); v[1] = vue(s, 1); v[2] = -vue(s, 2);
    point(v, x, y);
}
int le_long, trop;                 /* pour segment() : distance depuis a, le long du segment ; ce qui dépasse son bout (<= 0 : rien) */
int segment(int x, int y, int ax, int ay, int vx, int vy) {     /* distance de (x, y) à la droite a, a + v ; 99 : avant a */
    int l, d;
    x -= ax; y -= ay;
    acl = ach = 0;
    ajoute(vx, vx); ajoute(vy, vy);
    l = racine();
    if (!l) return 99;
    acl = ach = 0;
    ajoute(x, vx); ajoute(y, vy);
    le_long = divise(l);
    trop = le_long - l;
    acl = ach = 0;
    ajoute(x, vy); ajoute(-y, vx);
    d = abs(divise(l));
    return le_long < 0 ? 99 : d;
}

int face_choisie(int k) {
    int *c, *fin;
    if (!nsel) return 0;
    for (c = C + FD[k], fin = C + FD[k + 1]; c != fin; c++) if (!sel[*c]) return 0;
    return 1;
}
