/* faces.c : préparer les faces, dans la banque 4 : normales, triangles. */

void vecteur(int *d, int a, int b) {   /* du sommet a au sommet b */
    int *p, *q;
    p = S + a * 3; q = S + b * 3;
    d[0] = q[0] - p[0]; d[1] = q[1] - p[1]; d[2] = q[2] - p[2];
}
void normale(int k) {              /* somme des produits vectoriels de l'éventail : juste aussi pour une face concave */
    int u[3], v[3], h[3], i, j, a, b, *c, n;
    unsigned l[3];
    c = C + FD[k];
    n = FD[k + 1] - FD[k];
    h[0] = h[1] = h[2] = 0;
    l[0] = l[1] = l[2] = 0;
    vecteur(u, c[0], c[1]);
    for (j = 2; j < n; j++) {
        vecteur(v, c[0], c[j]);
        for (i = 0; i < 3; i++) {
            a = i == 2 ? 0 : i + 1;
            b = i ? i - 1 : 2;
            acl = l[i]; ach = h[i];
            ajoute(u[a], v[b]);
            ajoute(-u[b], v[a]);
            l[i] = acl; h[i] = ach;
        }
        u[0] = v[0]; u[1] = v[1]; u[2] = v[2];
    }
    for (j = 0; j < 31 && abs(h[0]) < 0x2000 && abs(h[1]) < 0x2000 && abs(h[2]) < 0x2000; j++)
        for (i = 0; i < 3; i++) { h[i] = h[i] << 1 | l[i] >> 15; l[i] <<= 1; }
    acl = ach = 0;
    for (i = 0; i < 3; i++) ajoute(h[i], h[i]);
    a = racine();
    for (i = 0; i < 3; i++) FN[k * 3 + i] = a ? muldiv(h[i], 32256, a) : 0;
}

int axu, axv;                      /* les deux axes gardés pour regarder la face à plat, dans le sens direct */
int cote(int a, int b, int c) {    /* le sommet c est à gauche de a -> b : 1 ; à droite : -1 ; aligné : 0 */
    int *p, *q, *r;
    p = S + a * 3; q = S + b * 3; r = S + c * 3;
    acl = ach = 0;
    ajoute(q[axu] - p[axu], r[axv] - p[axv]);
    ajoute(p[axv] - q[axv], r[axu] - p[axu]);
    return ach < 0 ? -1 : ach || acl ? 1 : 0;
}
int oreille(int *c, int *r, int n, int i) {   /* le coin r[i] peut-il être coupé ? */
    int a, b, d, j, s;
    a = c[r[i ? i - 1 : n - 1]]; b = c[r[i]]; d = c[r[i + 1 < n ? i + 1 : 0]];
    if (cote(a, b, d) <= 0) return 0;
    for (j = 0; j < n; j++) {
        s = c[r[j]];
        if (s != a && s != b && s != d && cote(a, b, s) >= 0 && cote(b, d, s) >= 0 && cote(d, a, s) >= 0) return 0;
    }
    return 1;
}
void triangule(int k) {            /* FT[k] : -1 si la face est convexe, sinon ses triangles dans T */
    int r[64], *c, *m, *t, n, i, j, x, y, z;
    c = C + FD[k];
    n = FD[k + 1] - FD[k];
    m = FN + k * 3;
    x = abs(m[0]); y = abs(m[1]); z = abs(m[2]);
    i = x >= y && x >= z ? 0 : y >= z ? 1 : 2;
    axu = i == 2 ? 0 : i + 1;
    axv = i ? i - 1 : 2;
    if (m[i] < 0) { x = axu; axu = axv; axv = x; }
    if (FT[k] < 0) {
        FT[k] = -1;
        for (i = 0; i < n; i++) if (cote(c[i], c[i + 1 < n ? i + 1 : 0], c[i + 2 < n ? i + 2 : i + 2 - n]) < 0) break;
        if (i == n) return;
        if (n == 4) { if ((i & 1) == 0) FT[k] = -2; return; }     /* le coin rentrant, i + 1, est sur la bonne diagonale */
        if (nt + n - 2 > NTMAX) { refuse("trop de faces concaves"); return; }
        FT[k] = nt * 2;
        nt += n - 2;
    }
    t = T + FT[k];
    for (i = 0; i < n; i++) r[i] = i;
    while (n > 2) {
        for (i = 0; i < n && !oreille(c, r, n, i); i++) ;
        if (i == n) i = 1;         /* face qui se coupe, ou coins alignés : on avance quand même */
        *t++ = r[i ? i - 1 : n - 1];
        *t++ = r[i] << 8 | r[i + 1 < n ? i + 1 : 0];
        n--;
        for (j = i; j < n; j++) r[j] = r[j + 1];
    }
}
void prepare(int k) {
    normale(k);
    triangule(k);
    FN[k * 3 + 2] = -FN[k * 3 + 2];    /* la carte compte z vers le fond */
}
void face_neuve(int k, int c) {    /* la face k vient d'être lue : c, sa couleur */
    FC[k] = c;
    FT[k] = -1;
    prepare(k);
}
void prepare_faces(int tout) {     /* comme refaire() */
    int k, p, *c, *fin;
    if (tout == 2) {
        nt = 0;
        for (k = 0; k < NFMAX; k++) FT[k] = -1;
    }
    for (k = 0; k < nf; k++) {
        fin = C + FD[k + 1];
        c = C + FD[k];
        for (p = sel[*c]; c != fin && sel[*c] == p; c++) ;
        if (tout || c != fin) prepare(k);      /* tous ses coins ensemble, ou aucun : même direction, mêmes triangles */
    }
    traits(tout);
}
