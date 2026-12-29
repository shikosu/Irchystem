/* texte.c : le texte dans ses cases, le texte à insérer, les commentaires, modifier et annuler (le journal). Banque 1, inclus par edit.c. */
/* ---- les cases ---- */
void lis(int c, int *d) {          /* la case c (longueur et caractères, un par mot) dans d[0 .. 255] */
    int b, o, k, n, w;
    b = bk[c >> 6];
    o = (c & 63) << 7;
    lire_banque(b, o, d, 1);
    n = (d[0] & 255) / 2 + 1;
    if (n > 1) lire_banque(b, o + 1, d + 1, n - 1);
    for (k = n - 1; k >= 0; k--) { w = d[k]; d[2 * k + 1] = (unsigned)w >> 8; d[2 * k] = w & 255; }   /* sur place, de la fin */
}

void ecris(int c, int *d) {
    int k, n;
    n = d[0] / 2 + 1;
    for (k = 0; k < n; k++) emb[k] = d[2 * k] | d[2 * k + 1] << 8;
    ecrire_banque(bk[c >> 6], (c & 63) << 7, emb, n);
}

void charge(int y) {               /* lg = la ligne y */
    if (lgy != y) { lis(num[y] & CASE, lg); lgy = y; }
}

int longueur(int y) {
    int t[1], c;
    if (y == lgy) return lg[0];
    c = num[y] & CASE;
    lire_banque(bk[c >> 6], (c & 63) << 7, t, 1);
    return t[0] & 255;
}

void renverse(int i, int j) {      /* num[i .. j - 1] dans l'autre sens */
    int t;
    for (j--; i < j; i++, j--) { t = num[i]; num[i] = num[j]; num[j] = t; }
}

void tourne(int a, int m, int b) { /* num[m .. b - 1] passe devant num[a .. m - 1] : des lignes enlevées ou ajoutées d'un coup */
    renverse(a, m);
    renverse(m, b);
    renverse(a, b);
}

/* ---- le texte à insérer ---- */
void jlis(unsigned p, int *d, int n) {   /* n mots du journal à partir du compteur p */
    int a, k;
    a = p % JN;
    k = JN - a;
    if (n > k) { lire_banque(bk[13], JDEB, d + k, n - k); n = k; }
    lire_banque(bk[13], JDEB + a, d, n);
}

void jecr(unsigned p, int *d, int n) {
    int a, k;
    a = p % JN;
    k = JN - a;
    if (n > k) { ecrire_banque(bk[13], JDEB, d + k, n - k); n = k; }
    ecrire_banque(bk[13], JDEB + a, d, n);
}

void src_mem(int *p, int n) { sk = S_MEM; smem = p; sn = n; }
void src_presse(int n) { sk = S_PRESSE; sn = n; cdeb = -1; }
void src_journal(unsigned a, int n, int rev) { sk = S_JOURNAL; sdeb = a; sn = n; srev = rev; cdeb = -1; }

int car_source(int i) {            /* le caractère i du texte à insérer */
    int w;
    if (sk == S_MEM) return smem[i];
    if (sk == S_PRESSE) {
        if (cdeb < 0 || i < cdeb || i >= cdeb + 128) { cdeb = i & ~127; presse(PRESSE_LIT, cdeb, tamp, 128); }
        return tamp[i - cdeb] & 255;
    }
    if (srev) i = sn - 1 - i;
    w = i >> 1;
    if (cdeb < 0 || w < cdeb || w >= cdeb + 128) { cdeb = w & ~127; jlis(sdeb + cdeb, tamp, 128); }
    w = tamp[w - cdeb];
    return i & 1 ? (unsigned)w >> 8 : w & 255;
}

void fin_source(int y, int x) {    /* (fy, fx) : où finit le texte à insérer s'il commence en (y, x) */
    int i;
    for (i = 0; i < sn; i++)
        if (car_source(i) == 10) { y++; x = 0; } else x++;
    fy = y;
    fx = x;
}

/* ---- les commentaires sur plusieurs lignes ---- */
void changees(int y1, int y2) {    /* les lignes y1 à y2 vont changer */
    if (sale > y1) sale = y1;
    if (sale_fin <= y2) sale_fin = y2 + 1;
}

void assure(int y) {               /* les bits justes jusqu'à la ligne y ; rien n'est relu au-delà de ce qui a changé */
    int i, e, *s;
    while (sale < y && sale < nl - 1) {
        i = sale;
        if (i == lgy) s = lg;
        else { lis(num[i] & CASE, tp); s = tp; }
        e = colorie(s, num[i] >> 15 & 1, 0);
        if (e == (num[i + 1] >> 15 & 1)) {
            if (i + 1 >= sale_fin) { sale = PROPRE; return; }
        } else {
            num[i + 1] ^= 0x8000;
            if (i + 1 >= y0 && i + 1 < y0 + HL) recolore = 1;
        }
        sale = i + 1;
    }
    if (sale >= nl - 1) sale = PROPRE;
    else if (sale_fin <= sale) sale_fin = sale + 1;
}

/* ---- remplacer un passage : de (y1, x1) à (y2, x2), par le texte à insérer ---- */
int tient(void) {                  /* 0 ; 1 : une ligne de plus de 255 caractères ; 2 : plus de 832 lignes */
    int i, l, k;
    l = px1;
    k = 0;
    for (i = 0; i < sn; i++) {
        if (car_source(i) == 10) { k++; l = 0; }
        else if (++l > LMAX) return 1;
    }
    if (l + longueur(py2) - px2 > LMAX) return 1;
    return nl - (py2 - py1) + k > NLMAX ? 2 : 0;
}

void brut(int y1, int x1, int y2, int x2) {   /* le fait, sans le journal ; le curseur va à la fin du texte inséré */
    int i, k, t, y, c, n;
    n = nl;
    changees(y1, y2);
    charge(y2);
    t = lg[0] - x2;
    for (i = 0; i < t; i++) queue[i] = lg[x2 + 1 + i];
    charge(y1);
    if (y2 > y1) { tourne(y1 + 1, y2 + 1, nl); nl -= y2 - y1; }
    k = 0;
    for (i = 0; i < sn; i++) if (car_source(i) == 10) k++;
    if (k) { tourne(y1 + 1, nl, nl + k); nl += k; }
    lg[0] = x1;
    y = y1;
    for (i = 0; i < sn; i++) {
        c = car_source(i);
        if (c == 10) { ecris(num[y] & CASE, lg); y++; lg[0] = 0; }
        else lg[++lg[0]] = c;
    }
    cy = y;
    cx = lg[0];
    sel = 0;
    if (sale_fin > y2 + 1) sale_fin += y - y2;    /* les lignes d'après se sont déplacées */
    else sale_fin = y + 1;
    for (i = 0; i < t; i++) lg[cx + 1 + i] = queue[i];
    lg[0] = cx + t;
    ecris(num[y] & CASE, lg);
    lgy = y;
    if (nl != n || y2 > y1 || k) tout = 1;
}

/* ---- le journal ---- */
int mots(int n) { return (unsigned)(n + 1) / 2; }

int taille(int *h) { return JH + 1 + mots(h[4]) + mots(h[5]); }

void ferme(void) { ouvert = O_RIEN; }   /* un déplacement, un enregistrement : la suite est une autre action */

int etat_id(void) {                /* le numéro de la dernière action faite */
    int l, id;
    if (jpos == jbas) return base_id;
    jlis(jpos - 1, &l, 1);
    jlis(jpos - l + 1, &id, 1);
    return id;
}

void oublie(void) {                /* l'action ne tient pas : le journal est vidé, et le dit */
    jbas = jpos = jfin = jact = 0;
    base_id = ++serie;
    perdu = 1;
    ouvert = O_RIEN;
    msg("trop gros pour \xEAtre annul\xE9");
}

int fais_place(int besoin) {            /* oublie les plus vieilles actions jusqu'à avoir besoin mots ; 0 s'il faudrait oublier celle-ci */
    int h[JH];
    int k;
    while (jpos - jbas + besoin > JN) {
        if (jbas == jact) return 0;
        jlis(jbas + 1, &base_id, 1);
        do {
            jlis(jbas, h, JH);
            jbas += taille(h);
            if (jbas == jpos) break;
            jlis(jbas, &k, 1);
        } while (!(k & 1));
    }
    if (jbas >= JN) { jbas -= JN; jpos -= JN; jfin -= JN; jact -= JN; dr -= JN; }   /* les compteurs ne débordent jamais */
    return 1;
}

void jw_debut(unsigned a) { ja = a; jwk = jwn = 0; }

void jw_vide(void) { jecr(ja, jw, jwk); ja += jwk; jwk = 0; }

void jw_car(int c) {
    if (jwn++ & 1) { jw[jwk++] |= c << 8; if (jwk == 64) jw_vide(); }
    else jw[jwk] = c;
}

void jw_fin(void) {
    if (jwn & 1) jwk++;
    if (jwk) jw_vide();
}

unsigned compte(int y1, int x1, int y2, int x2) {   /* les caractères du passage, fins de ligne comprises ; 60 000 au plus */
    unsigned n;
    int y;
    if (y1 == y2) return x2 - x1;
    n = longueur(y1) - x1 + 1 + x2;
    for (y = y1 + 1; y < y2 && n < 60000; y++) n += longueur(y) + 1;
    return n < 60000 ? n : 60000;
}

void jw_passage(int y1, int x1, int y2, int x2) {   /* le texte du passage, dans le journal */
    int y, i, n;
    for (y = y1; y <= y2; y++) {
        charge(y);
        n = y == y2 ? x2 : lg[0];
        for (i = y == y1 ? x1 : 0; i < n; i++) jw_car(lg[i + 1]);
        if (y < y2) jw_car(10);
    }
}

void suite_car(int *n, int debut, int c) {   /* un caractère de plus au bout d'un texte du dernier enregistrement */
    int w;
    unsigned a;
    a = dr + JH + debut + (*n >> 1);
    if (*n & 1) { jlis(a, &w, 1); w |= c << 8; } else w = c;
    jecr(a, &w, 1);
    (*n)++;
}

void suite_fin(void) {             /* récrit l'en-tête et la longueur du dernier enregistrement, allongé */
    int l;
    l = taille(dh);
    jecr(dr, dh, JH);
    jecr(dr + l - 1, &l, 1);
    jpos = jfin = dr + l;
}

/* note la modification qui va être faite (le texte à insérer est prêt) */
void note(int y1, int x1, int y2, int x2, int genre) {
    int classe, cont, l, i;
    unsigned avant;
    jfin = jpos;                   /* ce qu'on pouvait refaire est perdu */
    classe = genre == G_FRAPPE ? O_FRAPPE : genre == G_AUTRE ? O_RIEN : O_EFFACE;
    cont = chaine_act || (classe && classe == ouvert && (classe != O_FRAPPE || nfr + sn <= FRAPPE_MAX));
    ouvert = classe;
    if (!cont) { jact = jpos; serie++; perdu = 0; nfr = 0; }
    if (genre == G_FRAPPE) nfr += sn;
    if (perdu) return;
    avant = compte(y1, x1, y2, x2);
    if (cont && genre == G_FRAPPE && !avant && !chaine_act) {        /* la frappe continue : le nouveau texte s'allonge */
        if (!fais_place(sn / 2 + 1)) { oublie(); return; }
        for (i = 0; i < sn; i++) suite_car(&dh[5], mots(dh[4]), car_source(i));
        suite_fin();
        return;
    }
    if (cont && classe == O_EFFACE && !chaine_act
            && (genre == G_ARRIERE ? (dh[0] & 2) && y2 == dh[2] && x2 == dh[3] : !(dh[0] & 2) && y1 == dh[2] && x1 == dh[3])) {
        if (!fais_place(1)) { oublie(); return; }
        dh[2] = y1;
        dh[3] = x1;
        charge(y1);
        suite_car(&dh[4], 0, x1 < lg[0] ? lg[x1 + 1] : 10);
        suite_fin();
        return;
    }
    l = JH + 1 + mots(avant) + mots(sn);
    if (avant > 2 * JN || l > JN || !fais_place(l)) { oublie(); return; }
    dr = jpos;
    dh[0] = (cont ? 0 : 1) | (genre == G_ARRIERE ? 2 : 0);
    dh[1] = serie;
    dh[2] = y1;
    dh[3] = x1;
    dh[4] = avant;
    dh[5] = sn;
    dh[6] = cy;
    dh[7] = cx;
    jw_debut(dr + JH);
    jw_passage(y1, x1, y2, x2);
    jw_fin();
    jw_debut(dr + JH + mots(avant));
    for (i = 0; i < sn; i++) jw_car(car_source(i));
    jw_fin();
    suite_fin();
}

void maj_modif(void) { modif = etat_id() != enr_id; }

/* le passage (py1, px1) - (py2, px2) devient le texte à insérer ; 0 si c'est refusé (message écrit) */
int modifie(int genre) {
    int r;
    r = tient();
    if (r) {
        msg(r == 2 ? "plein (832 lignes)" : genre == G_FRAPPE ? "ligne pleine (255 caract\xE8res)" : "ligne trop longue");
        return 0;
    }
    note(py1, px1, py2, px2, genre);
    brut(py1, px1, py2, px2);
    maj_modif();
    return 1;
}

void annule(void) {                /* Ctrl+Z */
    int h[JH];
    int l;
    ferme();
    if (jpos == jbas) { msg("rien \xE0 annuler"); return; }
    do {
        jlis(jpos - 1, &l, 1);
        jpos -= l;
        jlis(jpos, h, JH);
        src_journal(jpos + JH + mots(h[4]), h[5], 0);
        fin_source(h[2], h[3]);
        src_journal(jpos + JH, h[4], h[0] & 2);
        brut(h[2], h[3], fy, fx);
    } while (!(h[0] & 1));
    cy = h[6];
    cx = h[7];
    maj_modif();
    tout = 1;
}

void refait(void) {                /* Ctrl+Y */
    int h[JH];
    int k;
    ferme();
    if (jpos == jfin) { msg("rien \xE0 refaire"); return; }
    do {
        jlis(jpos, h, JH);
        src_journal(jpos + JH, h[4], h[0] & 2);
        fin_source(h[2], h[3]);
        src_journal(jpos + JH + mots(h[4]), h[5], 0);
        brut(h[2], h[3], fy, fx);
        jpos += taille(h);
        if (jpos == jfin) break;
        jlis(jpos, &k, 1);
    } while (!(k & 1));
    maj_modif();
    tout = 1;
}
