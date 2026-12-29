/* charge.c : lire NOM.IRX, NOM.SYM (rapport 38 §2.1) et les sources ; préparer un départ. Banque 2. */

/* Aucun tour ne dure longtemps : un fichier est lu brut dans la SDRAM (BRUT : les banques que le programme recevra), puis découpé. Entre
   deux morceaux, souffle() (banque 1) montre l'avancement et rend la main s'il est temps. */
enum { BRUT = B_PROG, NBRUT = 0x7E00 };            /* mots au plus : quatre banques, moins un secteur */

void mots_brut(int b, unsigned i, int n, int ecrit) {  /* tamp : les n mots à partir du mot i, dans les banques bk[b] et suivantes ; un bloc de 256 */
    if (ecrit) ecrire_banque(bk[b] + (i >> 13), i & 0x1FFF, tamp, n);
    else lire_banque(bk[b] + (i >> 13), i & 0x1FFF, tamp, n);
}

/* Le fichier « chemin » en entier, à partir du mot i de la banque b, max mots au plus : bn = mots lus. Rend 0, 1 (absent), 2 (trop long :
   bn = max). C'est la première moitié de l'avancement. */
int lit_brut(int b, unsigned i, unsigned max) {
    int t[3];
    unsigned n;
    if (fichier_op(4, chemin, t) || t[2] & 0x10 || fichier_op(1, chemin, 0)) return 1;
    n = (unsigned)t[1] >> 1 | t[0] << 15;          /* mots attendus : pour l'avancement seulement */
    if (t[0] > 1 || n > max) n = max;
    for (bn = 0; !apific(7, tamp, 0, 256) && nbfic; bn += nbfic) {
        if (bn + nbfic > max) return 2;
        mots_brut(b, i + bn, nbfic, 1);
        souffle((bn >> 5) * 50 / ((n >> 5) + 1));
    }
    return 0;
}

int lit_nomf(char *ext) {          /* NOM + ext dans BRUT, pour car() */
    cat(cat(chemin, nom), ext);
    tn = ti = bi = 0;
    return lit_brut(BRUT, 0, NBRUT);
}

int car(void) {                    /* caractère suivant du fichier lu par lit_nomf(), -1 à la fin */
    int w;
    if (ti == tn) {
        tn = bn - bi < 256 ? bn - bi : 256;
        ti = 0;
        if (!tn) return -1;
        souffle(50 + (bi >> 5) * 50 / ((bn >> 5) + 1));
        mots_brut(BRUT, bi, tn, 0);
        bi += tn;
        tn *= 2;
    }
    w = tamp[ti >> 1];
    return ti++ & 1 ? w & 255 : w >> 8 & 255;
}

void remplit(int b, int a, int n, int v) {         /* n mots de la banque b, à partir de a, valent v */
    int i, k;
    for (i = 0; i < 256; i++) tamp[i] = v;
    for (; n > 0; n -= k, a += k) {
        k = n < 256 ? n : 256;
        ecrire_banque(b, a, tamp, k);
    }
}
void recopie(int b1, int a1, int b2, int a2, int n) {              /* n mots de la banque b1 à la banque b2 */
    int k;
    for (; n > 0; n -= k, a1 += k, a2 += k) {
        k = n < 256 ? n : 256;
        lire_banque(b1, a1, tamp, k);
        ecrire_banque(b2, a2, tamp, k);
    }
}

int const16(int i) { return tamp[i] & 255 | tamp[i + 1] << 8; }    /* LLI, LUI */

/* NOM.IRX, dans P. Rend 0, ou le numéro d'un message (debug.c) : 1 absent, 2 pas un programme .IRX ordinaire, 3 deux banques de code. */
int charge_prog(void) {
    int k, t[3];
    cat(cat(chemin, nom), ".BK2");
    if (!fichier_op(4, chemin, t)) return 3;
    if ((k = lit_nomf(".IRX"))) return k;
    if (bn > 8193 || lis1(bk[BRUT], 0) != 0xC000) return 2;
    nmots = bn - 1;                /* sans le mot d'adresse */
    recopie(bk[BRUT], 1, bk[B_P], 0, nmots < 8191 ? nmots : 8191);
    if (nmots == 8192) ecris1(bk[B_P], 8191, lis1(bk[BRUT + 1], 0));
    /* le départ irx0.s : ses 24 premiers mots disent où sont les données ; puis l'appel de main */
    lire_banque(bk[B_P], 0, tamp, 32);
    if (nmots < 30 || tamp[0] != 0x4CFF || tamp[1] != 0x5CBF || (tamp[2] & 0xFF00) != 0x4200 || tamp[4] != 0x4400 || tamp[5] != 0x54A0) return 2;
    a_ldata = const16(2);
    a_bss = const16(6);
    a_end = const16(17);
    k = tamp[24];
    if ((k & 0xF000) == 0x7000) { adepart = 0xC019; amain = adepart + (k << 4 >> 4); }
    else { adepart = 0xC01B; amain = const16(24); }                /* main est loin : as a allongé l'appel */
    fincode = a_ldata;
    return 0;
}

/* ---- NOM.SYM ---- */
int nombre16(int c, int b) {       /* un nombre en base b à partir du caractère c */
    int v, k, n;
    for (v = n = 0; ; c = car(), n++) {
        k = c >= 'A' ? c - 'A' + 10 : c - '0';
        if (k < 0 || k >= b) break;                                /* le caractère qui le finit est pris */
        v = v * b + k;
    }
    if (!n || c != ' ' && c != 10) abime = 1;
    return v;
}
int mot_nom(void) {                /* le mot suivant, rangé dans B_NOMS sans son « _ » ; rend sa place */
    int c, d, n, w[34];
    d = nnoms;
    n = 0;
    c = car();
    if (c == '_') c = car();
    for (; c > ' '; c = car()) if (n < 33) w[n++] = c;
    if (!n || c != ' ' && c != 10) abime = 1;
    w[n++] = 0;
    if (nnoms + n > 8192) { trop = 1; return 0; }
    ecrire_banque(bk[B_NOMS], nnoms, w, n);
    nnoms += n;
    return d;
}
void range_sym(int *table, int deb, int fin, int a, int b, int c, int d) {     /* une entrée de plus */
    int w[4];
    if (deb + 4 * *table + 4 > fin) { trop = 1; return; }
    w[0] = a; w[1] = b; w[2] = c; w[3] = d;
    ecrire_banque(bk[B_SYM], deb + 4 * (*table)++, w, 4);
}

int cherche_fic(void) {            /* le fichier dont le nom suit ; son numéro, -1 : trop de fichiers */
    char t[14];
    int i, c;
    for (i = 0; (c = car()) > ' '; ) if (i < 13) t[i++] = c >= 'a' && c <= 'z' ? c - 32 : c;
    t[i] = 0;
    for (i = 0; i < nfic; i++) if (!strcmp(fnom[i], t)) return i;
    if (nfic == NFICS) return -1;
    strcpy(fnom[nfic], t);
    return nfic++;
}

/* 0 ; 1 : absent ; 2 : ce n'est pas celui de ce programme ; 3 : illisible, ou aucune ligne de source. Pas 0 : on fait comme s'il n'y était pas */
int refuse_sym(int r) { avecsym = nfon = nglo = nloc = nfic = trop = 0; fincode = a_ldata; return r; }
int charge_sym(void) {
    int c, a, t, n, v, k, f, nl;
    refuse_sym(nl = abime = 0);
    f = -1;
    remplit(bk[B_LIG], 0, 8192, 0);
    ecris1(bk[B_NOMS], 0, 0);      /* le nom 0 : vide */
    nnoms = 1;
    if ((k = lit_nomf(".SYM")) == 1) return 1;
    if (k) trop = 1;
    while ((c = car()) >= 0 && !abime) {
        if (c < ' ') continue;
        a = 0;                     /* quatre chiffres hexadécimaux, puis un signe */
        for (k = 0; k < 4; k++) {
            n = c > '9' ? c - 'A' + 10 : c - '0';
            if (n < 0 || n > 15 || c > '9' && c < 'A') abime = 1;
            a = a << 4 | n;
            c = car();
        }
        t = c;
        if ((unsigned)a >> 13 != 6) abime = 1;                     /* toujours une place dans le code */
        if (t == '!') fincode = a;
        else if (t == ' ') {       /* une fonction */
            n = mot_nom();
            range_sym(&nfon, ST_FON, ST_GLO, a, n, -1, nloc);
            ecris1(bk[B_LIG], a, 0);
            continue;
        } else if (t == '"') {     /* son fichier */
            f = cherche_fic();
            if (nfon && nfon < 512) ecris1(bk[B_SYM], ST_FON + 4 * nfon - 2, f);
            continue;
        } else if (t == ':') {
            v = nombre16(car(), 10);
            nl++;
            if (f >= 0 && v < 8192) ecris1(bk[B_LIG], a, f + 1 << 13 | v);
            continue;
        } else if (t == '}') {
            v = nombre16(car(), 10);
            range_sym(&nloc, ST_LOC, ST_FIN, a, 0, v, 0);
            continue;
        } else if (t == '@' || t == '&' || t == '#' || t == '.') {
            n = mot_nom();
            v = nombre16(car(), t == '&' || t == '#' ? 16 : 10);
            k = t == '.' ? nombre16(car(), 10) : -1;
            if (t == '.') range_sym(&nglo, ST_GLO, ST_LOC, n, k, mot_nom(), v);         /* champ k de la struct v */
            else if (t != '#') range_sym(&nloc, ST_LOC, ST_FIN, a, t == '&' ? n | 0x8000 : n, v, mot_nom());
            else if (v != -1) range_sym(&nglo, ST_GLO, ST_LOC, n, v, mot_nom(), -1);
            else {                 /* une variable qui n'est pas dans le programme : son nom est oublié */
                nnoms = n;
                while (car() >= ' ') ;
            }
            continue;
        }
        if (t != '!' || car() != 10) abime = 1;                    /* un signe inconnu */
    }
    if (abime || !nl) return refuse_sym(3);
    if (fincode > a_ldata) return refuse_sym(2);
    for (k = 0; k < nfon; k++) if (lis1(bk[B_SYM], ST_FON + 4 * k) == amain) { avecsym = 1; return 0; }
    return refuse_sym(2);
}

/* ---- les sources, tous lus au départ : pendant que le programme tourne, le seul flux de lecture du moniteur est à lui ---- */
/* Rend le numéro du premier fichier introuvable, -1 : tous là ; trop : il n'y a plus de place. */
int charge_src(void) {
    int i, k, c, w, li, r, n, idx[64], ni;
    unsigned p, d;                 /* caractères déjà pris */
    r = -1;
    p = li = 0;
    for (i = 0; i < nfic; i++) {
        fdeb[i] = li;
        flig[i] = 0;
        for (k = strlen(nom); k > 0 && nom[k - 1] != '/'; k--) ;   /* à côté du programme */
        memcpy(chemin, nom, k);
        strcpy(chemin + k, fnom[i]);
        k = lit_brut(B_TXT, p >> 1, (TMAX - p) >> 1);
        if (k == 1) { if (r < 0) r = i; continue; }
        if (k) trop = 1;
        idx[0] = p;
        ni = 1;
        for (d = 0; d < bn; d += n) {              /* où commence chaque ligne */
            if (li >= 8192 - 600) { trop = 1; break; }
            n = bn - d < 256 ? bn - d : 256;
            souffle(50 + (d >> 5) * 50 / ((bn >> 5) + 1));
            mots_brut(B_TXT, (p >> 1) + d, n, 0);
            for (k = 0; k < 2 * n; k++) {
                w = tamp[k >> 1];
                c = k & 1 ? w & 255 : w >> 8 & 255;
                if (c != 10) continue;
                if (ni == 64) { ecrire_banque(bk[B_IDX], li, idx, 64); li += 64; ni = 0; }
                idx[ni++] = p + 2 * d + k + 1;
            }
        }
        p += 2 * d;
        ecrire_banque(bk[B_IDX], li, idx, ni);
        li += ni;
        flig[i] = li - fdeb[i];
        ecris1(bk[B_IDX], li++, p);        /* la fin de la dernière ligne */
        while (p & 511) p++;       /* le fichier suivant commence un bloc : jamais à cheval sur deux banques */
    }
    return r;
}

/* La ligne n (1 à flig) du fichier i, dans d : au plus max caractères à partir de la colonne col, tabulations en espaces ; rend sa longueur. */
int lit_ligne(int i, int n, int col) {
    int b[2], p, k, c, x, w[64], pw;
    x = 0;
    pw = -1;
    if (n >= 1 && n <= flig[i]) {
        lire_banque(bk[B_IDX], fdeb[i] + n - 1, b, 2);
        for (p = b[0]; p < b[1] && x < 126 + col; p++) {
            k = p >> 7;
            if (k != pw) {
                pw = k;
                lire_banque(bk[p & 0x4000 ? B_TXT2 : B_TXT], (p & 0x3F80) >> 1, w, 64);
            }
            c = w[p >> 1 & 63];
            c = p & 1 ? c & 255 : c >> 8 & 255;
            if (c == 10 || c == 13 || !c) continue;
            if (c == 9) c = ' ';
            if ((c == 0xC2 || c == 0xC3) && p + 1 < b[1]) {        /* UTF-8 du Mac */
                k = lis1(bk[p + 1 & 0x4000 ? B_TXT2 : B_TXT], (p + 1 & 0x3FFF) >> 1);
                k = p & 1 ? k >> 8 & 255 : k & 255;
                if (k >= 0x80 && k < 0xC0) { c = (c & 3) << 6 | k & 63; p++; }
            }
            if (x >= col) txt[x - col] = c;
            x++;
        }
    }
    txt[x > col ? x - col : 0] = 0;
    return x;
}

/* ---- un départ : le programme tel qu'au premier tour, juste avant l'appel de main ---- */
void depart(void) {
    int i, *p;
    recopie(bk[B_P], 0, bk[B_F], 0, 8192);
    remplit(bk[B_F], 0, 24, RESERVE);              /* là où est le pont, et tout ce qui n'est pas du code */
    remplit(bk[B_F], fincode - 0xC000, 8192 - (fincode - 0xC000), RESERVE);
    p = (int *)0xC000;             /* le pont (pont.s) : je suis dans la banque de l'interpréteur */
    for (i = 1; p + i < pontfin; i++) tamp[i] = p[i];
    tamp[p_ici - p] = bk[B_CODE2];
    ecrire_banque(bk[B_P], 1, tamp + 1, i - 1);
    remplit(bk[B_D], 0, 8192, 0xA5A5);             /* une variable locale jamais écrite se voit : -23131 */
    recopie(bk[B_P], a_ldata & 0x1FFF, bk[B_D], 0, a_bss - 0xA000);
    remplit(bk[B_D], a_bss - 0xA000, a_end - a_bss, 0);
    for (i = 0; i < 8; i++) et[i] = 0;
    et[6] = 0xBFFF;
    et[7] = adepart;
    et[E_D] = et[E_DN] = bk[B_D];
    et[E_F] = bk[B_F];
    et[E_P] = bk[B_P];
    et[E_MIN] = a_end;
    et[E_B0] = bk[B_PROG];
    et[E_B1] = bk[B_PROG] + NBPROG;
    et[E_PC] = amain;
    et[E_TOP] = PA0;
    et[E_PROF] = 1;
    p = (int *)PA0;
    p[0] = adepart; p[1] = 0xBFFF; p[2] = amain; p[3] = 1;
    saute = attend_e = nfen = 0;
    pasq = 0;
    for (i = 0; i < npt; i++) ptc[i] = 0;
    pose_points();
}
