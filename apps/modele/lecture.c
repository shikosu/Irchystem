/* lecture.c : lire un fichier .OBJ (rapport 14 §2), dans la banque 2. prepare() et boite() sont dans la banque 1. */

/* ---- le texte ---- */
int car, nolig;                    /* le caractère en cours, sa ligne */

void suite(void) { car = lire(); }
void blancs(void) { while (car == ' ' || car == 9) suite(); }
int fin_mot(void) { return car < 0 || car == 10 || car == ' ' || car == 9; }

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
const char couleurs[6][8] = { "vert", "gris", "rouge", "bleu", "jaune", "orange" };
int couleur(void) {
    int i;
    lit_mot('.');
    for (i = 0; i < 6; i++) if (!strcmp(mot, couleurs[i])) return i;
    return 1;
}

/* ---- l'objet entier ---- */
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
        if (erreur[0]) return 0;
    }
    if (n < 3 || car >= 0 && car != 10) { refuse("une face a de 3 \xE0 64 coins"); return 0; }
    nc += n;
    return 1;
}
int lit_objet(char *nom) {         /* 1 : ouvert ; 0 : refusé, erreur est écrite (nolig 0 : elle vaut pour tout le fichier) */
    int r, i, c;
    ns = nf = nc = nt = na = nolig = 0;
    c = 0;
    erreur[0] = 0;
    plire = flire = 0;
    r = fichier_op(1, nom, 0);
    if (r) { refuse(r == -1 || r == -2 || r == -6 ? "introuvable" : "la carte ne se lit pas"); return 0; }
    FD[0] = 0;
    nolig = 1;
    for (suite(); car >= 0; suite(), nolig++) {
        lit_mot(0);
        if (!strcmp(mot, "v")) {
            if (ns == NSMAX) refuse("trop de sommets");
            else {
                for (i = 0; i < 3 && !erreur[0]; i++) S[ns * 3 + i] = decimal();
                ns++;
            }
        } else if (!strcmp(mot, "f")) {
            if (face_lue()) { FC[nf] = c; FD[nf + 1] = nc; FT[nf] = -1; prepare(nf); nf++; }
        } else if (!strcmp(mot, "usemtl")) c = couleur();
        if (erreur[0]) { nf = 0; return 0; }
        while (car >= 0 && car != 10) suite();
        if (car < 0) break;
    }
    if (apific(7, tlire, 1, TLIRE) || nbfic) refuse("la carte ne se lit pas");   /* lire() rend -1 aussi pour une erreur */
    else if (!nf) refuse("aucune face");
    if (!erreur[0]) {
        boite();
        compte_aretes();
    }
    if (erreur[0]) { nolig = nf = 0; return 0; }
    return 1;
}
