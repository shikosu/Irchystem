/* calcul.c : let et read (rapport 31 §3). Banque de code 1 : inclus par terminal.c après shell.c. */

/* ---- let ---- */
/* Un nombre décimal ou 0x... en s, en 16 bits (il déborde comme un int de cc) : rend ce qui suit, 0 s'il n'y en a pas */
char *lit_nombre(char *s, int *v) {
    int c, base, k;
    unsigned u;
    base = 10;
    if (*s == '0' && (s[1] | 32) == 'x') { base = 16; s += 2; }
    for (u = 0, k = 0; ; s++, k++) {
        c = *s;
        if (c >= '0' && c <= '9') c -= '0';
        else if (base == 16 && (c | 32) >= 'a' && (c | 32) <= 'f') c = (c | 32) - 'a' + 10;
        else break;
        u = u * base + c;
    }
    *v = u;
    c = *s | 32;
    return !k || c >= 'a' && c <= 'z' || *s == '_' || *s >= '0' && *s <= '9' ? 0 : s;
}

int prio(int o) { return o == '(' ? 0 : o == '+' || o == '-' ? 1 : o == 'n' ? 3 : o == '*' || o == '/' || o == '%' ? 2 : -1; }

/* Une opération : rend 1 si c'est une division par zéro */
int reduit(int *v, int *nv, int o) {
    int a, b;
    if (o == 'n') { v[*nv - 1] = -v[*nv - 1]; return 0; }
    b = v[--*nv];
    a = v[*nv - 1];
    if ((o == '/' || o == '%') && !b) return 1;
    v[*nv - 1] = o == '+' ? a + b : o == '-' ? a - b : o == '*' ? a * b : o == '/' ? a / b : a % b;
    return 0;
}

/* L'expression s (priorités du C, division vers zéro) : *r, et 0 ; 1 : division par zéro ; 2 : mal écrite.
   Sans récursion : les valeurs et les opérateurs en attente sont dans sortie[] (libre hors de cc et as). */
int calcule(char *s, int *r) {
    char *o, *q, nom[10];
    int *v, nv, no, c, k, x, attend, zero, neg;
    v = (int *)sortie;
    o = sortie + 128;
    nv = no = zero = 0;
    attend = 1;                                /* un nombre, un nom, « - » ou « ( » */
    for (;;) {
        while (*s == ' ' || *s == '\t') s++;
        c = *s;
        if (!attend) {
            if (!c) break;
            if (c == ')') {
                while (no && o[no - 1] != '(') zero |= reduit(v, &nv, o[--no]);
                if (!no) return 2;
                no--;
                s++;
                continue;
            }
            if ((k = prio(c)) < 1 || c == 'n') return 2;
            while (no && prio(o[no - 1]) >= k) zero |= reduit(v, &nv, o[--no]);
            o[no++] = c;
            s++;
            attend = 1;
            continue;
        }
        if (c == '-' || c == '(') { o[no++] = c == '-' ? 'n' : c; s++; continue; }
        if (c == '+') { s++; continue; }
        if (c >= '0' && c <= '9') {
            if (!(s = lit_nombre(s, &x))) return 2;
        } else {                               /* une variable, avec ou sans « $ » ; vide : 0 */
            if (c == '$') s++;
            for (k = 0; (*s | 32) >= 'a' && (*s | 32) <= 'z' || *s >= '0' && *s <= '9' || *s == '_'; s++) if (k < 9) nom[k++] = *s;
            nom[k] = 0;
            if (!k || nom[0] >= '0' && nom[0] <= '9') return 2;
            x = 0;
            if ((k = cherche_var(nom, k)) >= 0 && *vval[k]) {
                q = vval[k];
                neg = *q == '-';
                if (neg || *q == '+') q++;
                if (!(q = lit_nombre(q, &x)) || *q) return 2;
                if (neg) x = -x;
            }
        }
        v[nv++] = x;
        attend = 0;
    }
    while (no) {
        if (o[no - 1] == '(') return 2;
        zero |= reduit(v, &nv, o[--no]);
    }
    *r = v[0];
    return zero;
}

int c_let(int n, char **a) {
    char *p, *e, *f, v[8];
    int i, r, x;
    if (n < 2) { erreur_arg(a[0], 0); return 2; }
    for (p = tmp, i = 1; i < n; i++) {         /* l'expression peut avoir des espaces : les mots sont recollés */
        if (i > 1) *p++ = ' ';
        p = cat(p, a[i]);
    }
    *p = 0;
    for (e = tmp; *e && *e != '='; e++) ;
    if (!*e) { ecran_ecrit("expression invalide\n"); return 2; }
    for (f = e; f > tmp && f[-1] == ' '; f--) ;
    *f = 0;
    for (p = tmp; *p == ' '; p++) ;
    if (!nom_valide(p)) { faute_txt(p, "variable invalide"); return 2; }
    r = calcule(e + 1, &x);
    if (r == 2) { ecran_ecrit("expression invalide\n"); return 2; }
    if (r) { ecran_ecrit("division par z\xE9ro\n"); return 1; }
    nombre_s(v, x);
    return met_var(p, v);
}

/* ---- read ---- */
int c_read(int n, char **a) {
    if (n < 2) { erreur_arg(a[0], 0); return 2; }
    if (n > 2) { erreur_arg(a[0], 1); return 2; }
    if (!nom_valide(a[1])) { faute_txt(a[1], "variable invalide"); return 2; }
    strcpy(rd_nom, a[1]);
    lect = pendant = 1;
    ncmd = ap = 0;
    cmd[0] = 0;
    curseur(1);
    maj_images();
    return 0;
}

void fin_lect(int c) {
    int r;
    cmd[ncmd] = 0;
    curseur(0);
    ap = 0;
    if (ncmd || !c) a_la_ligne();          /* Ctrl+D sans rien de tapé : rien n'est écrit */
    lect = 0;
    r = met_var(rd_nom, cmd);
    ncmd = 0;
    fini(r ? r : c);
    maj_images();
    apres(ligne_code, 1);
}

void echap_prise(void) {           /* Échap a fini more (code 0) : tenue, elle n'arrête la ligne qu'après 0,7 s */
    ech_ign = 1;
    ech_t = ms();
}

void touche_lect(struct evt *e) {
    int t;
    t = e->touche;
    if (t == T_ENTREE) fin_lect(0);
    else if (t == T_ECHAP) abandon(nligne);          /* comme partout : toute la ligne s'arrête, 130 (rapport 31 §9) */
    else if (fleche(t)) ;
    else if ((e->mods & 17) && (t | 32) == 'd') fin_lect(1);      /* Ctrl+D : la fin de l'entrée */
    else if (t >= 32 && t < 256 && t != 127 && ncmd < 40 && col < NC - 1) tape(t);
}
