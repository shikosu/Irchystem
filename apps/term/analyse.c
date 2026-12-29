/* analyse.c : ce que le shell fait d'une ligne avant de la lancer (rapport 08 §3.2, §3.3) : variables, mots, redirection, set et unset ;
   et les scripts (sh, §3.7). En banque de code 2 (rapport 16) : inclus par banque2.c. */

void texte_seul(char *m) { ecran_ecrit(m); ecran_ecrit("\n"); }

int est_nom(int c) { return c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || c >= '0' && c <= '9' || c == '_'; }

/* ---- variables (§3.3) ---- */
int cherche_var(char *nom, int n) {    /* la variable de ce nom (n caractères) : son indice, ou -1 */
    int i, k;
    if (n > 8) return -1;
    for (i = 0; i < nvar; i++) {
        for (k = 0; k < n && (vnom[i][k] | 32) == (nom[k] | 32); k++) ;
        if (k == n && !vnom[i][n]) return i;
    }
    return -1;
}

/* Le texte de ce qui suit un « $ » : *k caractères consommés ; 0 si ce n'est pas une variable ($ reste tel quel). */
char *valeur(char *s, int *k) {
    int i, c;
    c = *s;
    *k = 1;
    if (c == '?') { nombre_s(numv, code_ret); return numv; }
    if (c >= '0' && c <= '9') return sp[c - '0'] ? sp[c - '0'] : "";
    if (!est_nom(c)) return 0;
    for (i = 0; est_nom(s[i]); i++) ;
    *k = i;
    i = cherche_var(s, i);
    return i < 0 ? "" : vval[i];
}

/* d <- s avec les variables remplacées et sans commentaire (« # » au début d'un mot, hors guillemets) ; rend 0 ou 2 */
int developpe(char *s, char *d) {
    int q, deb, n, k, c;
    char *v, un[2];
    q = 0;
    deb = 1;
    n = 0;
    un[1] = 0;
    while ((c = *s)) {
        if (c == '"') q = !q;
        if (c == '#' && deb && !q) break;
        deb = c == ' ' && !q;
        v = c == '$' ? valeur(s + 1, &k) : 0;
        if (v) s += k + 1;
        else { un[0] = c; v = un; s++; }
        for (; *v; v++) {
            if (n == NLIG) { texte_seul("ligne trop longue"); return 2; }
            d[n++] = *v;
        }
    }
    d[n] = 0;
    return 0;
}

/* ---- les mots (§3.2) ---- */
char *lit_mot(void) {                  /* un mot à partir de lp, écrit dans wb ; 0 si un guillemet n'est pas fermé, ou si le mot est trop long */
    char *deb;
    int in;
    in = 0;
    deb = wq;
    for (; *lp && (in || *lp != ' ' && *lp != '>'); lp++)
        if (*lp == '"') in = !in;
        else *wq++ = *lp;
    *wq++ = 0;
    if (in) texte_seul("guillemet non ferm\xE9");
    else if (wq - deb <= NMOT + 1) return deb;
    else texte_seul("mot trop long");
    return 0;
}

int decoupe(void) {                    /* lex -> mot[], nmot, rcible, rmode ; rend 0 ou 2 */
    char *m;
    nmot = rmode = 0;
    rcible = 0;
    wq = wb;
    lp = lex;
    for (;;) {
        while (*lp == ' ') lp++;
        if (!*lp) return 0;
        if (*lp == '>') {
            if (rmode) { texte_seul("une seule redirection"); return 2; }
            rmode = *++lp == '>' ? 2 : 1;
            if (rmode == 2) lp++;
            while (*lp == ' ') lp++;
            if (!(rcible = lit_mot())) return 2;
            if (!*rcible) { erreur_arg(">", 3); return 2; }
        } else {
            if (nmot == NMOTS) { texte_seul("trop de mots"); return 2; }
            if (!(m = lit_mot())) return 2;
            mot[nmot++] = m;
        }
    }
}

/* NOM=valeur (§3.3) : mot[0] contient « = » ; le nom est coupé sur place (le mot est dans wb) */
int assigne(void) {
    char *s, *v;
    int k, i, mal;
    s = mot[0];
    for (k = 0; s[k] != '='; k++) ;
    v = s + k + 1;
    s[k] = 0;
    mal = nmot > 1 || k < 1 || k > 8 || s[0] >= '0' && s[0] <= '9';
    for (i = 0; i < k; i++) if (!est_nom(s[i])) mal = 1;
    if (mal) { faute_txt(k ? s : "=", "variable invalide"); return 2; }
    if (strlen(v) > 40) { faute_txt(s, "valeur trop longue (40 au plus)"); return 2; }
    if ((i = cherche_var(s, k)) < 0) {
        if (nvar == NVAR) { texte_seul("trop de variables (16 au plus)"); return 1; }
        strcpy(vnom[i = nvar++], s);
    }
    strcpy(vval[i], v);
    return 0;
}

int c_set(int n, char **a) {
    int i;
    for (i = 0; i < nvar; i++) {
        ecrit(vnom[i]);
        ecrit("=");
        ecrit(vval[i]);
        ecrit("\n");
    }
    return 0;
}

int c_unset(int n, char **a) {
    int i, j, k;
    if (n < 2) { erreur_arg(a[0], 0); return 2; }
    for (k = 1; k < n; k++) {
        i = cherche_var(a[k], strlen(a[k]));
        if (i < 0) continue;
        for (nvar--; i < nvar; i++) {
            strcpy(vnom[i], vnom[i + 1]);
            strcpy(vval[i], vval[i + 1]);
        }
    }
    return 0;
}

/* ---- sh (§3.7) ---- */
void fin_script(int code) {
    int i;
    script_on = quitte_s = pendant = 0;
    for (i = 0; i < 10; i++) sp[i] = 0;
    ligne_code = code_ret = code;
    maj_images();
    invite();
}

int c_sh(int n, char **a) {
    char u[NMOT + 1], *p;
    int t[3], r, c, i;
    if (script_on) { faute_txt(a[0], "pas de sh dans un script"); return 2; }
    if (n < 2) { erreur_arg(a[0], 3); return 2; }
    strcpy(u, a[1]);
    majuscules(u);
    if ((r = fichier_op(4, u, t)) || t[2] & 0x10) { faute(u, r ? r : -2); return 1; }
    ouvrir(u);
    nscript = 0;
    while ((c = lire()) >= 0) {
        if (nscript == NSCRIPT) {
            faute_txt(a[0], "trop long (2048 caract\xE8res au plus)");
            return 1;
        }
        script[nscript++] = c;
    }
    script[nscript] = 0;
    p = sbuf;
    for (i = 1; i < n && i < 11; i++) {      /* $0 : le script, $1 à $9 : ses arguments */
        sp[i - 1] = p;
        p = cat(p, a[i]) + 1;
    }
    strcpy(snom, u);
    spos = nligne = quitte_s = 0;
    script_on = pendant = 1;
    maj_images();
    return 0;
}

/* Une ligne de script vient de finir : continuer, ou arrêter le script (§3.7, choix T8) */
void verifie_script(void) {
    char *p;
    if (quitte_s) { fin_script(ligne_code); return; }
    if (!ligne_code) return;
    p = cat(tmp, "sh : ");
    if (ligne_code == 130) p = cat(p, "arr\xEAt\xE9 (ligne ");
    else {
        p = cat(p, snom);
        p = cat(p, " ligne ");
    }
    nombre(p, nligne, 0);
    p += strlen(p);
    p = cat(p, ligne_code == 130 ? ")" : " : arr\xEAt (code ");
    if (ligne_code != 130) {
        nombre_s(p, ligne_code);
        cat(p + strlen(p), ")");
    }
    texte_seul(tmp);
    fin_script(ligne_code);
}

void pas_script(void) {                /* une ligne du script par tour */
    char *l, *e;
    if (interrompu()) {
        nligne++;
        ligne_code = 130;
        verifie_script();
        return;
    }
    if (spos >= nscript) { fin_script(0); return; }
    nligne++;
    l = script + spos;
    for (e = l; *e && *e != '\n'; e++) ;
    spos = e - script + (*e != 0);
    *e = 0;
    if (lance_ligne(l)) verifie_script();
}
