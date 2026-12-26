/* contour.c : le contour point par point (rapport 17 §3), et ce que lui et le chanfrein vérifient sur un polygone (banque 2).
   Un polygone à plat : ses x dans tampon[0..63], ses y dans tampon[64..127]. */

enum { PY = 64 };
int tient(int s, int k, int c);    /* outils.c */
void sommet_neuf(int x, int y, int z);
void coin(int s);
void clot(int couleur);
int npt;                           /* points posés */
int ptx, pty;                      /* le pointeur, sur la grille, 1/10 de mm */
int vcap, vsite, vdx, vdy, vp4;    /* la vue d'avant */
int champ, nchamps, val[3];        /* la saisie : valeur active, leur nombre, les valeurs (1/10 de mm, ou un nombre de côtés) */
const int pas[5] = { 1, 5, 10, 50, 100 };          /* comme grilles (edition.c) */

int vers(int a, int b, int c) {    /* c est à gauche de a -> b : 1 ; à droite : -1 ; aligné : 0 */
    int *p;
    p = tampon;
    acl = ach = 0;
    ajoute(p[b] - p[a], p[PY + c] - p[PY + a]);
    ajoute(p[PY + a] - p[PY + b], p[c] - p[a]);
    return ach < 0 ? -1 : ach || acl ? 1 : 0;
}
int entre(int a, int b, int c) {   /* c, aligné avec a et b, est-il entre eux ? */
    int *p, i;
    p = tampon;
    for (i = 0; i < 2; i++, p += PY)
        if (p[c] < p[a] && p[c] < p[b] || p[c] > p[a] && p[c] > p[b]) return 0;
    return 1;
}
int coupe(int a, int b, int c, int d) {        /* les segments ab et cd se touchent */
    int u, v, w, x;
    u = vers(a, b, c); v = vers(a, b, d); w = vers(c, d, a); x = vers(c, d, b);
    if (u * v < 0 && w * x < 0) return 1;
    return !u && entre(a, b, c) || !v && entre(a, b, d) || !w && entre(c, d, a) || !x && entre(c, d, b);
}
int replie(int a, int b, int c) {  /* bc revient sur ab */
    return !vers(a, b, c) && (entre(a, b, c) || entre(b, c, a));
}
int croise(int n) {                /* le polygone fermé de n points se coupe-t-il ? */
    int i, j;
    for (i = 0; i < n; i++) {
        if (replie(i ? i - 1 : n - 1, i, i + 1 < n ? i + 1 : 0)) return 1;
        for (j = i + 2; j < n; j++)
            if ((i || j < n - 1) && coupe(i, i + 1, j, j + 1 < n ? j + 1 : 0)) return 1;
    }
    return 0;
}

/* ---- écran et millimètres : la vue est de face, la carte met (2v - m) · p4 · 2^dec / (8 · rayon) pixels ---- */
int pixels(int v, int m) {
    int i;
    acl = ach = 0;
    ajoute(v, p4); ajoute(v, p4); ajoute(-m, p4);
    for (i = dec; i < 3; i++) { acl = acl >> 1 | ach << 15; ach >>= 1; }
    for (i = 3; i < dec; i++) {
        if (ach >= 0x2000 || ach < -0x2000) break;
        ach = ach << 1 | acl >> 15;
        acl <<= 1;
    }
    if (abs(ach) >= rayon >> 3) return ach < 0 ? -8000 : 8000;
    return divise(rayon);
}
int millimetres(int q, int m) {    /* le contraire, au pas de la grille le plus proche */
    int i, g;
    acl = ach = 0;
    ajoute(q, rayon);
    for (i = dec; i < 2; i++) { ach = ach << 1 | acl >> 15; acl <<= 1; }
    for (i = 2; i < dec; i++) { acl = acl >> 1 | ach << 15; ach >>= 1; }
    i = abs(ach) >= p4 >> 2 ? ach < 0 ? -BORNE : BORNE : divise(p4) + (m >> 1);
    if (i > BORNE) i = BORNE;
    if (i < -BORNE) i = -BORNE;
    g = pas[grille];
    i = (i < 0 ? i - (g >> 1) : i + (g >> 1)) / g * g;
    return i > BORNE ? i - g : i < -BORNE ? i + g : i;
}
int px(int i) { return CX + dx + pixels(tampon[i], bm[0]); }
int py(int i) { return CY + dy - pixels(tampon[PY + i], bm[1]); }

/* ---- l'outil ---- */
void vue_avant(void) { cap = vcap; site = vsite; dx = vdx; dy = vdy; p4 = vp4; mode = 0; redessine(); }
void contour_debut(void) {
    vcap = cap; vsite = site; vdx = dx; vdy = dy; vp4 = p4;
    cap = site = 0;
    if (!nc) { depart(); vcap = cap; vsite = site; vdx = vdy = 0; vp4 = p4; cap = site = 0; }
    mode = CONTOUR;
    npt = champ = 0;
    nchamps = 2;
    val[0] = val[1] = ptx = pty = 0;
}
void en_coupe(void) { dit("ce trait en coupe un autre"); }
void contour_fin(void) {
    int i, j, k, n, *p;
    n = npt;
    p = tampon;
    if (n < 3) { dit("il faut au moins 3 points"); return; }
    if (croise(n)) { en_coupe(); return; }
    if (!tient(n, 1, n)) return;
    for (i = j = 0; i < n; i++) if (p[i] < p[j] || p[i] == p[j] && p[PY + i] < p[PY + j]) j = i;
    k = vers(j ? j - 1 : n - 1, j, j + 1 < n ? j + 1 : 0);         /* au coin le plus à gauche : le sens du dessin */
    vue_avant();
    commence();
    for (i = 0; i < n; i++) {
        coin(ns);
        sommet_neuf(p[k > 0 ? i : n - 1 - i], p[PY + (k > 0 ? i : n - 1 - i)], 0);
    }
    clot(1);
    finit();
}
void pose_point(int x, int y) {
    int i, n;
    n = npt;
    if (n == 64) { dit("64 points au plus"); return; }
    tampon[n] = x;
    tampon[PY + n] = y;
    for (i = 0; i < n; i++) if (tampon[i] == x && tampon[PY + i] == y) { dit("point d\xE9j\xE0 pos\xE9"); return; }
    if (n > 1 && replie(n - 2, n - 1, n)) { en_coupe(); return; }
    for (i = 0; i < n - 2; i++) if (coupe(i, i + 1, n - 1, n)) { en_coupe(); return; }
    npt++;
    redessine();
}
void contour_bouge(int x, int y) {
    x = millimetres(x - CX - dx, bm[0]);
    y = millimetres(CY + dy - y, bm[1]);
    if (x == ptx && y == pty) return;
    ptx = x; pty = y;
    redessine();
}
void contour_clic(int x, int y) {
    int a, b;
    redessine();
    if (npt > 2) {
        a = px(0) - x; b = py(0) - y;
        if (abs(a) < 7 && abs(b) < 7 && a * a + b * b <= 36) { contour_fin(); return; }
    }
    ptx = pty = 20000;
    contour_bouge(x, y);
    if (npt > 2 && ptx == tampon[0] && pty == tampon[PY]) { contour_fin(); return; }     /* la grille y ramène */
    pose_point(ptx, pty);
}
void contour_dessine(void) {
    int i, x, y, a, b;
    a = b = 0;
    for (i = 0; i < npt; i++) {
        x = px(i); y = py(i);
        if (i) ligne(f, a, b, x, y, NOIR);
        a = x; b = y;
    }
    if (npt) ligne(f, a, b, CX + dx + pixels(ptx, bm[0]), CY + dy - pixels(pty, bm[1]), SOMBRE);
    for (i = npt - 1; i >= 0; i--) {
        x = px(i); y = py(i);
        if (x >= 2 && x < L - 2 && y >= 2 && y < YB) rect(f, x - 2, y - 2, 5, 5, i ? CHOISI : 0x0560);
    }
}
