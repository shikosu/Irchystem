/* valeur.c : calculer une variable (« i », « t[3] », « *p », « p->x », « a.b[i] ») dans la fonction choisie, l'écrire en texte, la changer.
   Banque 2. Un type est un texte (rapport 38 §2.1) : i u c v f, *T, [n]T, s<n>. */
enum { NTY = 40, V_NOM = 1, V_PTR, V_CHAMP, V_ECRIT, V_HORS };     /* erreurs : nom inconnu, pas un pointeur, pas ce champ, mal écrit, un pointeur
                                      qui ne mène pas dans la mémoire du programme */

int lit_noms(int a, char *d) {     /* un nom ou un type de B_NOMS ; rend sa longueur */
    int k;
    for (k = 0; k < NTY - 1 && (d[k] = lis1(bk[B_NOMS], a + k)); k++) ;
    d[k] = 0;
    return k;
}
int lit_nom(int n) { return lit_noms(n, txt); }

int meme(int a, char *n, int l) {  /* le nom rangé en a est-il n[0 .. l - 1] ? */
    int k;
    for (k = 0; k < l; k++) if (lis1(bk[B_NOMS], a + k) != n[k]) return 0;
    return !lis1(bk[B_NOMS], a + l);
}

int locales(void) {                /* les variables que voit la fonction choisie là où elle en est : nvl, vln, vla, vlt */
    int k, i, n, fin, a, w[4];
    nvl = 0;
    a = apc[choisi];
    if (!avecsym || (k = fonction(a)) < 0) return 0;
    i = lis1(bk[B_SYM], ST_FON + 4 * k + 3);
    fin = k + 1 < nfon ? lis1(bk[B_SYM], ST_FON + 4 * k + 7) : nloc;
    for (n = 0; i < fin; i++) {
        lire_banque(bk[B_SYM], ST_LOC + 4 * i, w, 4);
        if (w[0] > a) break;
        if (!w[1]) { n -= w[2]; continue; }                        /* la fin d'un bloc */
        if (n < NLOC) {
            vln[n] = w[1] & 0x7FFF;
            vla[n] = w[1] & 0x8000 ? w[2] : asp[choisi] + w[2];
            vlt[n] = w[3];
        }
        n++;
    }
    return nvl = n < NLOC ? n : NLOC;
}

int lettre(int c) { return (c | 32) >= 'a' && (c | 32) <= 'z' || c == '_'; }
int chiffre(int c) { return c >= '0' && c <= '9'; }

int entier(char *t) { int n; for (n = 0; chiffre(*t); t++) n = n * 10 + *t - '0'; return n; }
char *apres(char *t) { while (*t && *t++ != ']') ; return t; }     /* ce qui suit « [n] » */

int taille_t(char *t);
int taille_s(int s) {              /* la taille de la struct s : le bout de son champ le plus loin */
    int k, m, n, w[4];
    char u[NTY];
    for (m = k = 0; k < nglo; k++) {
        lire_banque(bk[B_SYM], ST_GLO + 4 * k, w, 4);
        if (w[3] != s) continue;
        lit_noms(w[2], u);
        n = w[1] + taille_t(u);
        if (n > m) m = n;
    }
    return m;
}
int taille_t(char *t) {
    if (*t == '[') return entier(t + 1) * taille_t(apres(t));
    return *t == 's' ? taille_s(entier(t + 1)) : 1;
}

/* Le nom n[0 .. l - 1] parmi les globales (s = -1) ou les champs de la struct s */
int cherche_glo(char *n, int l, int s, int *a, char *t) {
    int k, w[4];
    for (k = 0; k < nglo; k++) {
        lire_banque(bk[B_SYM], ST_GLO + 4 * k, w, 4);
        if (w[3] != s || !meme(w[0], n, l)) continue;
        *a = w[1];
        lit_noms(w[2], t);
        return 1;
    }
    return 0;
}

int vise(int *a, char *t) {        /* (*a, t) devient ce qu'il pointe */
    if (*t == '*') {
        *a = lit_mem(*a);
        strcpy(t, t + 1);
        if ((unsigned)*a < 0xA000 || (unsigned)*a >= 0xE000) return V_HORS;
    }
    else if (*t == '[') strcpy(t, apres(t));
    else return V_PTR;
    return 0;
}

int prim(char **pp, int *a, char *t);
int nombre(char **pp, int *v) {    /* un nombre (12, -3, 0x1F, 'A') ou la valeur d'une variable */
    char *p, t[NTY];
    int n, m, b, c, r;
    p = *pp;
    while (*p == ' ') p++;
    m = *p == '-';
    if (m) p++;
    if (*p == '\'' && p[1] && p[2] == '\'') { n = p[1]; p += 3; }
    else if (chiffre(*p)) {
        b = 10;
        if (*p == '0' && (p[1] | 32) == 'x') { b = 16; p += 2; }
        for (n = 0; ; p++) {
            c = chiffre(*p) ? *p - '0' : lettre(*p) ? (*p | 32) - 'a' + 10 : 99;
            if (c >= b) break;
            n = n * b + c;
        }
        if (lettre(*p)) return V_ECRIT;
    } else {
        if ((r = prim(&p, &n, t))) return r;
        if (*t != '[') n = lit_mem(n);
    }
    *v = m ? -n : n;
    *pp = p;
    return 0;
}

int prim(char **pp, int *a, char *t) {             /* l'adresse et le type de ce qui est écrit en *pp */
    char *p, *q;
    int r, i, k;
    p = *pp;
    while (*p == ' ') p++;
    if (*p == '*') {
        p++;
        if ((r = prim(&p, a, t)) || (r = vise(a, t))) return r;
        *pp = p;
        return 0;
    }
    if (*p == '(') {
        p++;
        if ((r = prim(&p, a, t))) return r;
        if (*p++ != ')') return V_ECRIT;
    } else {
        if (!lettre(*p)) return V_ECRIT;
        for (q = p; lettre(*q) || chiffre(*q); q++) ;
        for (k = nvl - 1; k >= 0 && !meme(vln[k], p, q - p); k--) ;    /* la plus proche d'abord */
        if (k >= 0) { *a = vla[k]; lit_noms(vlt[k], t); }
        else if (!cherche_glo(p, q - p, -1, a, t)) return V_NOM;
        p = q;
    }
    while (1) {
        while (*p == ' ') p++;
        if (*p == '[') {
            p++;
            if ((r = nombre(&p, &i)) || (r = vise(a, t))) return r;
            while (*p == ' ') p++;
            if (*p++ != ']') return V_ECRIT;
            *a += i * taille_t(t);
        } else if (*p == '.' || *p == '-' && p[1] == '>') {
            if (*p == '-') { p++; if ((r = vise(a, t))) return r; }
            p++;
            if (*t != 's') return V_CHAMP;
            for (q = p; lettre(*q) || chiffre(*q); q++) ;
            i = *a;
            if (!cherche_glo(p, q - p, entier(t + 1), a, t)) return V_CHAMP;
            *a += i;
            p = q;
        } else break;
    }
    *pp = p;
    return 0;
}

/* La condition du point d'arrêt i : 1 vraie, 0 fausse, -1 elle ne se calcule pas */
int condition(int i) {
    char *p, t[NTY];
    int a, b, o, e;
    locales();
    p = pte[i];
    if (prim(&p, &a, t)) return -1;
    a = lit_mem(a);
    while (*p == ' ') p++;
    o = *p++;
    e = *p == '=';
    if (e) p++;
    if (nombre(&p, &b)) return -1;
    while (*p == ' ') p++;
    if (*p) return -1;
    if (o == '=' && e) return a == b;
    if (o == '!' && e) return a != b;
    if (o != '<' && o != '>') return -1;
    if (e && a == b) return 1;
    if (*t != 'i') { a ^= 0x8000; b ^= 0x8000; }                   /* sans signe */
    return o == '<' ? a < b : a > b;
}

/* ---- le texte d'une valeur ---- */
void aj(int c) { if (vn < NVAL) val[vn++] = c; }
void ajt(char *s) { while (*s) aj(*s++); }
void ajcar(int c) { aj(c >= 32 && c < 127 || c >= 160 && c < 256 ? c : '.'); }

void ajchaine(int a, int max) {
    int c;
    aj('"');
    for (; max > 0 && vn < NVAL && (c = lit_mem(a)); a++, max--) ajcar(c);
    aj('"');
}

/* mode : 0 selon le type, 1 hexadécimal, 2 caractère */
void ajvaleur(int a, char *t, int mode) {
    char n[8], u[NTY];
    int v, k, i, w[4];
    if (*t == '[') {
        k = entier(t + 1);
        t = apres(t);
        if (*t == 'c' && !mode) { ajchaine(a, k); return; }
        v = taille_t(t);
        aj('{');
        for (i = 0; i < k && vn < NVAL; i++, a += v) { if (i) ajt(", "); ajvaleur(a, t, mode); }
        aj('}');
        return;
    }
    if (*t == 's') {
        v = entier(t + 1);
        aj('{');
        for (i = k = 0; k < nglo && vn < NVAL; k++) {
            lire_banque(bk[B_SYM], ST_GLO + 4 * k, w, 4);
            if (w[3] != v) continue;
            if (i++) ajt(", ");
            lit_noms(w[2], u);
            ajvaleur(a + w[1], u, mode);
        }
        aj('}');
        return;
    }
    v = lit_mem(a);
    if (mode == 2) { aj('\''); ajcar(v); aj('\''); return; }
    if (mode == 1 || *t == '*' || *t == 'f' || *t == 'v') {
        ajt("0x");
        cath(n, v);
        ajt(n);
        if (mode) return;
        if (t[0] == '*' && t[1] == 'c' && v) { aj(' '); ajchaine(v, 255); }
        if (t[0] == '*' && t[1] == 'f' && avecsym && (k = fonction(v)) >= 0) {
            aj(' ');
            lit_noms(lis1(bk[B_SYM], ST_FON + 4 * k + 1), u);
            ajt(u);
        }
        return;
    }
    if (*t == 'i' && v < 0) { aj('-'); v = -v; }
    catn(n, v);
    ajt(n);
    if (*t == 'c' && v >= 32) { ajt(" '"); ajcar(v); aj('\''); }
}
int texte_val(int a, char *t, int mode) {
    vn = 0;
    ajvaleur(a, t, mode);
    if (vn >= NVAL) val[NVAL - 1] = val[NVAL - 2] = val[NVAL - 3] = '.';
    val[vn] = 0;
    return 0;
}

/* L'expression ex : sa valeur dans val. Rend 0, ou V_... */
int val_expr(int mode) {
    char *p, t[NTY];
    int a, r;
    p = ex;
    val[0] = 0;
    if ((r = prim(&p, &a, t))) return r;
    while (*p == ' ') p++;
    if (*p) return V_ECRIT;
    return texte_val(a, t, mode);
}
int val_loc(int k, int mode) {     /* la locale k : son nom dans ligne, sa valeur dans val */
    char t[NTY];
    lit_noms(vlt[k], t);
    texte_val(vla[k], t, mode);
    return lit_nom(vln[k]);
}
int change(void) {                 /* l'expression ex reçoit la valeur écrite dans ligne. Rend 0, ou V_... */
    char *p, t[NTY];
    int a, v, r;
    p = ex;
    if ((r = prim(&p, &a, t))) return r;
    if (*t == '[' || *t == 's') return V_ECRIT;
    p = txt;
    if ((r = nombre(&p, &v))) return r;
    while (*p == ' ') p++;
    if (*p) return V_ECRIT;
    if ((unsigned)a >> 13 != 5) return V_HORS;     /* une constante */
    met_mem(a, v);
    return 0;
}
