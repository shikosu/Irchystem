/* objet.c : l'objet en mémoire et sa lecture dans un fichier .OBJ (rapport 14 §2). */

enum { NSMAX = 256, NFMAX = 256, NCMAX = 1024, NTMAX = 256, NCF = 64, BORNE = 9999 };

int ns, nf, nc, nt, na, ferme;     /* sommets, faces, coins, triangles des faces concaves, arêtes, volume fermé */
int S[768];                        /* x, y, z en 1/10 de mm, repère du fichier */
int C[1024];                       /* les coins : numéros de sommets, face après face */
int FD[257];                       /* premier coin de la face ; FD[nf] = nc */
int FT[256];                       /* éventail depuis son coin 0 (-1) ou 1 (-2) ; sinon sa place dans T, gardée tant que l'objet est ouvert */
int FC[256];                       /* sa couleur : 0 à 5 */
int FN[768];                       /* sa normale, longueur 32 256, dans le repère de la vue (z vers le fond) */
int T[512];                        /* un triangle : a, puis b << 8 | c (coins de la face) */
int bm[3], rayon, dec;             /* unités de la vue : 4 096 à 17 320 du milieu au sommet le plus loin (rayon).
                                      bm : le double du milieu de la boîte ; dec : le décalage à gauche */
int tampon[1024];                  /* ne sert qu'un instant : arêtes comptées ici, ou noms de la liste */

/* ---- lire le texte ---- */
int car, nolig;                    /* le caractère en cours, sa ligne */
char *erreur;                      /* 0 : tout va bien */

void suite(void) { car = lire(); }
void blancs(void) { while (car == ' ' || car == 9) suite(); }
int fin_mot(void) { return car < 0 || car == 10 || car == ' ' || car == 9; }
void refuse(char *m) { if (!erreur) erreur = m; }

int decimal(void) {                /* un nombre en mm, rendu en 1/10 de mm */
    int n, neg, k, chiffres;
    blancs();
    neg = car == '-';
    if (neg || car == '+') suite();
    n = chiffres = 0;
    for (k = 0; k < 3; ) {         /* k = 0 : partie entière ; 1 : les dixièmes ; 2 : le chiffre de l'arrondi */
        if (car >= '0' && car <= '9') {
            chiffres = 1;
            if (k < 2) {
                n = n * 10 + car - '0';
                if (n > (k ? BORNE : BORNE / 10)) { refuse("au-del\xE0 de 999,9 mm"); return 0; }
                if (k) k = 2;
            } else {
                if (car >= '5') n++;
                k = 3;
            }
            suite();
        } else if (car == '.' && k == 0) { k = 1; suite(); }
        else break;
    }
    if (k < 2) n = n * 10;
    while (k == 3 && car >= '0' && car <= '9') suite();
    if (!chiffres || !fin_mot()) refuse("nombre attendu");
    if (n > BORNE) refuse("au-del\xE0 de 999,9 mm");
    return neg ? -n : n;
}
int numero(void) {                 /* un coin de face : a, a/t, a/t/n ou a//n ; rend le numéro du sommet depuis 0 */
    int n, neg;
    neg = car == '-';
    if (neg) suite();
    if (car < '0' || car > '9') { refuse("nombre attendu"); return 0; }
    for (n = 0; car >= '0' && car <= '9'; suite()) if (n < 1000) n = n * 10 + car - '0';
    if (car == '/') while (!fin_mot()) suite();
    if (!fin_mot()) { refuse("nombre attendu"); return 0; }
    n = neg ? ns - n : n - 1;
    if (n < 0 || n >= ns) { refuse("sommet inconnu"); return 0; }
    return n;
}
char mot[8];                       /* le mot suivant, en minuscules, coupé à 7 lettres */
void lit_mot(int fin) {            /* fin : un caractère qui l'arrête aussi, 0 sinon */
    int i;
    blancs();
    for (i = 0; !fin_mot() && car != fin; suite()) if (i < 7) mot[i++] = car >= 'A' && car <= 'Z' ? car + 32 : car;
    mot[i] = 0;
}
char *couleurs[6] = { "vert", "gris", "rouge", "bleu", "jaune", "orange" };
int couleur(void) {
    int i;
    lit_mot('.');
    for (i = 0; i < 6; i++) if (!strcmp(mot, couleurs[i])) return i;
    return 1;
}

/* ---- préparer une face ---- */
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
int vue(int s, int i) { return (S[s * 3 + i] * 2 - bm[i]) << dec >> 1; }   /* une coordonnée, en unités de la vue */

/* ---- l'objet entier ---- */
void boite(void) {                 /* bm, dec, rayon : sur les sommets dont une face se sert */
    int i, j, v, bas, haut, e;
    e = 1;
    for (i = 0; i < 3; i++) {
        bas = BORNE; haut = -BORNE;
        for (j = 0; j < nc; j++) { v = S[C[j] * 3 + i]; if (v < bas) bas = v; if (v > haut) haut = v; }
        bm[i] = bas + haut;
        if (haut - bas > e) e = haut - bas;
    }
    for (dec = 0; e < 8192; dec++) e <<= 1;
    rayon = 1;
    for (j = 0; j < nc; j++) {
        acl = ach = 0;
        for (i = 0; i < 3; i++) { v = vue(C[j], i); ajoute(v, v); }
        v = racine();
        if (v > rayon) rayon = v;
    }
}
void compte_aretes(void) {         /* une arête : ses deux coins ; fermé : chacune revient une fois, dans l'autre sens */
    int i, j, k, a, b, meme, autre, avant;
    for (k = i = 0; k < nf; k++)
        for (; i < FD[k + 1]; i++) tampon[i] = C[i] << 8 | C[i + 1 < FD[k + 1] ? i + 1 : FD[k]];
    na = 0;
    ferme = 1;
    for (i = 0; i < nc; i++) {
        a = tampon[i];
        b = a << 8 | a >> 8 & 255;
        meme = autre = avant = 0;
        for (j = 0; j < nc; j++) {
            k = tampon[j];
            if (k == a) meme++;
            else if (k == b) autre++;
            else continue;
            if (j < i) avant = 1;
        }
        if (!avant) na++;
        if (meme != 1 || autre != 1) ferme = 0;
    }
}
int face_lue(void) {               /* les coins d'une ligne « f » */
    int n;
    if (nf == NFMAX) { refuse("trop de faces"); return 0; }
    for (n = 0; ; n++) {
        blancs();
        if (car < 0 || car == 10 || n == NCF) break;
        if (nc + n == NCMAX) { refuse("trop de coins"); return 0; }
        C[nc + n] = numero();
        if (erreur) return 0;
    }
    if (n < 3 || car >= 0 && car != 10) { refuse("une face a de 3 \xE0 64 coins"); return 0; }
    nc += n;
    return 1;
}
int lit_objet(char *nom) {         /* 1 : ouvert ; 0 : refusé, erreur est écrite (nolig 0 : elle vaut pour tout le fichier) */
    int r, i, c;
    ns = nf = nc = nt = na = nolig = 0;
    c = 0;
    erreur = 0;
    plire = flire = 0;
    r = fichier_op(1, nom, 0);
    if (r) { erreur = r == -1 || r == -2 || r == -6 ? "introuvable" : "la carte ne se lit pas"; return 0; }
    FD[0] = 0;
    nolig = 1;
    for (suite(); car >= 0; suite(), nolig++) {
        lit_mot(0);
        if (!strcmp(mot, "v")) {
            if (ns == NSMAX) refuse("trop de sommets");
            else {
                for (i = 0; i < 3 && !erreur; i++) S[ns * 3 + i] = decimal();
                ns++;
            }
        } else if (!strcmp(mot, "f")) {
            if (face_lue()) { FC[nf] = c; FD[nf + 1] = nc; FT[nf] = -1; prepare(nf); nf++; }
        } else if (!strcmp(mot, "usemtl")) c = couleur();
        if (erreur) { nf = 0; return 0; }
        while (car >= 0 && car != 10) suite();
        if (car < 0) break;
    }
    if (apific(7, tlire, 1, TLIRE) || nbfic) refuse("la carte ne se lit pas");   /* lire() rend -1 aussi pour une erreur */
    else if (!nf) refuse("aucune face");
    if (!erreur) {
        boite();
        compte_aretes();
    }
    if (erreur) { nolig = nf = 0; return 0; }
    return 1;
}
