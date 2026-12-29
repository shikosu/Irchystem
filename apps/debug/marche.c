/* marche.c : faire avancer le programme : points d'arrêt, pas, pile des appels, où l'on en est. Banque 2. */

int lit_nom(int n);                 /* valeur.c */

/* ---- où est-on ? ---- */
int fonction(int a) {              /* le rang de la fonction qui contient l'adresse a, -1 : aucune (la table est rangée par adresses) */
    int g, d, m;
    if ((unsigned)a >= fincode || (unsigned)a < 0xC000) return -1;
    g = 0;
    d = nfon;
    while (g < d) {
        m = g + d >> 1;
        if ((unsigned)lis1(bk[B_SYM], ST_FON + 4 * m) <= a) g = m + 1; else d = m;
    }
    return g - 1;
}
int f_debut(int k) { return k < nfon ? lis1(bk[B_SYM], ST_FON + 4 * k) : fincode; }

/* La ligne de l'adresse a : ((fichier + 1) << 13 | ligne), 0 : aucune. Au début d'une fonction, avant sa première ligne : celle-ci. */
int ligne_de(int a) {
    int k, i, v, deb, fin;
    if (!avecsym || (k = fonction(a)) < 0) return 0;
    deb = f_debut(k);
    fin = f_debut(k + 1);
    for (i = a; i >= deb; i--) if ((v = lis1(bk[B_LIG], i))) return v;
    for (i = a; i < fin; i++) if ((v = lis1(bk[B_LIG], i))) return v;
    return 0;
}
int avant_lignes(int a) {          /* a est-elle avant la première ligne de sa fonction (sa pile n'est pas encore faite) ? */
    int k, deb;
    if ((k = fonction(a)) < 0) return 0;
    for (deb = f_debut(k); a >= deb; a--) if (lis1(bk[B_LIG], a)) return 0;
    return 1;
}

int nom_fonction(int a) {          /* « fac », ou « 0x1234 », dans ligne[] ; rend sa ligne (0 : aucune) */
    int k;
    if (avecsym && (k = fonction(a)) >= 0) lit_nom(lis1(bk[B_SYM], ST_FON + 4 * k + 1));
    else cath(cat(txt, "0x"), a);
    return ligne_de(a);
}

/* ---- points d'arrêt ---- */
void pose(int a, int oui) { ecris1(bk[B_F], a, oui ? ARRET : lis1(bk[B_P], a)); }
void pose_points(void) { int i; for (i = 0; i < npt; i++) pose(pta[i], 1); }

/* Met ou enlève le point d'arrêt de la ligne l (code de ligne_de), ou de la première qui a du code après elle. Rend 0 : aucune ;
   -1 : il y en a déjà NPT ; -2 : enlevé ; sinon la ligne où il est. */
int bascule(int l) {
    int w[64], i, k, v, m, a;
    m = a = 0;
    for (i = 0; i < fincode - 0xC000; i += 64) {
        lire_banque(bk[B_LIG], i, w, 64);
        for (k = 0; k < 64 && 0xC000 + i + k != fincode; k++) if ((v = w[k]) && (v ^ l) >> 13 == 0 && (v - l & 0x1FFF) < 4096 && (!m || (v - m & 0x1FFF) >= 4096)) {
            m = v;
            a = 0xC000 + i + k;
        }
    }
    if (!m) return 0;
    for (i = 0; i < npt; i++) if (ptl[i] == m) {
        pose(pta[i], 0);
        npt--;
        for (; i < npt; i++) {
            ptl[i] = ptl[i + 1]; pta[i] = pta[i + 1]; ptn[i] = ptn[i + 1]; ptc[i] = ptc[i + 1];
            strcpy(pte[i], pte[i + 1]);
        }
        return -2;
    }
    if (npt == NPT) return -1;
    ptl[npt] = m;
    pta[npt] = a;
    ptn[npt] = ptc[npt] = pte[npt][0] = 0;
    npt++;
    pose(a, 1);
    return m;
}

int condition(int i);              /* valeur.c */
int point(int i) {                 /* le point d'arrêt i vient d'être atteint : 0, on continue ; sinon X_POINT ou X_COND */
    ptc[i]++;
    if (ptn[i] && (unsigned)ptc[i] < ptn[i]) return 0;
    if (!pte[i][0]) return X_POINT;
    choisi = 0;
    apc[0] = et[E_PC];
    asp[0] = et[6];
    i = condition(i);
    return i < 0 ? X_COND : i ? X_POINT : 0;
}

/* ---- les pas ----
   Pour s'arrêter à la ligne suivante, un arrêt est posé au début de toutes les autres lignes de la fonction (« entrer » : du programme), et
   là où elle rend la main ; ils sont enlevés au premier arrêt. Entre les deux, le programme va à toute vitesse. */
void marque_lignes(int oui) {
    int w[64], i, k, n, f, d, e;
    f = fonction(pas_pc);          /* la ligne d'où l'on part n'arrête pas, sauf dans une autre fonction écrite sur la même ligne */
    d = f < 0 ? 0 : f_debut(f);
    e = f < 0 ? 0 : f_debut(f + 1);
    for (i = pas_a; i < pas_b; i += 64) {
        n = pas_b - i;
        if (n > 64) n = 64;
        lire_banque(bk[B_LIG], i & 0x1FFF, w, n);
        for (k = 0; k < n; k++) if (w[k] && (w[k] != pas_lig || i + k < d || i + k >= e)) pose(i + k, oui);
    }
}

int *appel_vrai(int *p, int *d) {  /* le dernier vrai appel à partir de p, de numéro d'ordre *d ; 0 : aucun. as fait parfois un saut long
                                      par JAL, que l'interpréteur a pris pour un appel : il n'arrive pas au début d'une fonction */
    int k;
    while (*d > 0 && p[3] == *d) {
        if (!avecsym || (k = fonction(p[2])) < 0 || f_debut(k) == p[2]) return p;
        --*d;
        p = p == (int *)PA0 ? (int *)(PA1 - 4) : p - 4;
    }
    return 0;
}

/* quoi : 1 ligne suivante, 2 entrer, 3 sortir, 4 la première ligne de main. Sans symboles, une ligne est une instruction. */
void debut_pas(int quoi) {
    int i, k, d, *p;
    pas_sp = et[6];
    pas_prof = et[E_PROF];
    pas_lig = quoi == 4 ? 0 : ligne_de(et[E_PC]);
    pas_a = pas_b = pas_ret = 0;
    pas_pc = et[E_PC];
    saute = quoi != 4;             /* main commence peut-être par sa première ligne : ne pas la dépasser */
    if (avecsym && !pas_lig && quoi < 3) quoi = 3;                 /* dans une bibliothèque : jusqu'au programme */
    pasq = quoi;
    k = fonction(et[E_PC]);
    if (avecsym && k >= 0 && quoi != 3) {
        i = quoi == 2 || quoi == 4;                                /* tout le programme (main(argc, argv) part d'une bibliothèque) */
        pas_a = i ? 0xC000 : f_debut(k);
        pas_b = i ? fincode : f_debut(k + 1);
        if (!i && avant_lignes(et[E_PC])) pas_sp = 0;
    }
    d = pas_prof;
    if ((avecsym || quoi == 3) && (p = appel_vrai((int *)et[E_TOP], &d)) && p[0] != adepart) pas_ret = p[0];
    marque_lignes(1);
    if (pas_ret) pose(pas_ret, 1);
}
void fin_pas(void) {
    if (pasq) {
        pasq = 0;
        marque_lignes(0);
        if (pas_ret) pose(pas_ret, 0);
        pose_points();
    }
}

/* Avance un peu. Rend X_TEMPS (il faut rappeler), ou pourquoi le programme s'arrête. */
int avance(void) {
    int r, i, a;
    et[E_QUANTUM] = COMPTE;
    if (saute) {
        saute = 0;
        r = interp(1);
        if (r != X_PAS) return r;
        if (!pasq || avecsym || pasq == 3) return X_TEMPS;
        if (pasq != 1 || et[E_PROF] <= pas_prof) return X_LIGNE;
        pas_prof = et[E_PROF];     /* sans symboles, « ligne suivante » passe par-dessus un appel */
        pas_ret = ((int *)et[E_TOP])[0];
        pose(pas_ret, 1);
        return X_TEMPS;
    }
    r = interp(0);
    if (r != X_POINT) return r;
    a = et[E_PC];
    for (i = 0; i < npt; i++) if (pta[i] == a && (r = point(i))) return r;
    if (pasq && (a == pas_ret && et[E_PROF] < pas_prof
                 || a >= pas_a && a < pas_b && lis1(bk[B_LIG], a) && (pasq == 2 || pasq == 4 || (unsigned)et[6] >= pas_sp))) return X_LIGNE;
    saute = 1;                     /* pas pour nous : l'instruction se fait, et l'on continue */
    return X_TEMPS;
}

/* Le programme vient de s'arrêter : ses registres et la pile de ses appels. */
void releve(void) {
    int i, d, *p;
    fin_pas();
    for (i = 0; i < 8; i++) reg[i] = et[i];
    pc = et[E_PC];
    napp = 1;
    choisi = 0;
    apc[0] = pc;
    asp[0] = reg[6];
    d = appels = et[E_PROF];
    p = (int *)et[E_TOP];
    while ((p = appel_vrai(p, &d)) && p[0] != adepart && napp < NAPP) {
        apc[napp] = p[0] - 1;      /* l'instruction de l'appel */
        asp[napp++] = p[1];
        d--;
        p = p == (int *)PA0 ? (int *)(PA1 - 4) : p - 4;
    }
}
