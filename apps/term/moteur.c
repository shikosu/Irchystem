/* moteur.c : faire les commandes d'une ligne ou d'un script une à une (rapport 31). En banque de code 2 (rapport 16) : inclus par banque2.c.

   Deux « contextes » : 0, la ligne tapée (lbuf) ; 1, le script (script[]), qui peut avoir été lancé par la ligne. Le texte reste tel quel : on y
   avance de commande en commande (x_pos), et chaque commande n'est développée qu'au moment où elle part. Une commande par tour (IMAGE), sauf la
   première d'une ligne tapée, faite tout de suite. Aucune récursion : la pile du Terminal est petite. */

enum { O_FIN, O_NL, O_PV, O_AMP, O_ET, O_OU, O_TUBE };       /* ce qui suit une commande */

int blanc(int c) { return c == ' ' || c == '\t'; }

/* La commande qui commence en s + p : de t_a à t_b (sans l'opérateur), suivie de t_op ; le reste commence en t_suite. Entre guillemets, rien
   n'est un opérateur. « & » seul (entre espaces) reste dans la commande, comme avant ; suivi d'autre chose, il la finit aussi. */
void lit_tok(char *s, int p) {
    int q, c, k;
    while (blanc(s[p])) p++;
    t_a = p;
    for (q = 0; ; p++) {
        c = s[p];
        if (!c || c == '\n') break;
        if (c == '"') q = !q;
        if (q) continue;
        if (c == '#' && (p == t_a || blanc(s[p - 1]))) break;
        if (c == ';') { t_op = O_PV; t_b = p; t_suite = p + 1; return; }
        if (c == '|') {
            t_b = p;
            if (s[p + 1] == '|') { t_op = O_OU; t_suite = p + 2; }
            else { t_op = O_TUBE; t_suite = p + 1; }
            return;
        }
        if (c != '&') continue;
        if (s[p + 1] == '&') { t_op = O_ET; t_b = p; t_suite = p + 2; return; }
        if (p != t_a && !blanc(s[p - 1])) continue;
        c = s[p + 1];
        if (c && !blanc(c) && c != '\n' && c != ';' && c != '|') continue;
        for (k = p + 1; blanc(s[k]); k++) ;
        if (p != t_a && (!s[k] || s[k] == '\n' || s[k] == '#')) continue;       /* au bout de la ligne : comme avant */
        t_op = O_AMP;
        t_b = p == t_a ? p : p + 1;
        t_suite = p + 1;
        return;
    }
    t_b = p;                                   /* la fin de la ligne, ou un commentaire */
    while (s[p] && s[p] != '\n') p++;
    t_op = s[p] ? O_NL : O_FIN;
    t_suite = p + (s[p] != 0);
}

/* Ne reste-t-il que des blancs, des lignes vides et des commentaires à partir de s + p ? */
int rien(char *s, int p) {
    for (;;) {
        while (blanc(s[p]) || s[p] == '\n') p++;
        if (s[p] != '#') return !s[p];
        while (s[p] && s[p] != '\n') p++;
    }
}

/* « MOT : pas à sa place » */
int pas_la(char *m) { faute_txt(m, "pas \xE0 sa place"); return -1; }

char *nom_op(int op) { return op == O_PV ? ";" : op == O_AMP ? "&" : op == O_ET ? "&&" : op == O_OU ? "||" : "|"; }

/* La commande complète qui commence en s + p, à la ligne lig : sa fin, ou -1 (message écrit, nligne = la ligne fautive) si elle est mal faite.
   Rien n'en est fait avant que tout soit contrôlé. */
int verif(char *s, int p, int lig) {
    int besoin;                                /* l'opérateur qui attend une commande, 0 sinon */
    besoin = 0;
    for (;;) {
        lit_tok(s, p);
        nligne = lig;
        if (t_a == t_b) {
            if (t_op > O_NL) return pas_la(nom_op(t_op));
            if (!besoin) return t_suite;
            if (t_op == O_FIN) return pas_la(nom_op(besoin));
        } else {
            besoin = t_op >= O_ET ? t_op : 0;
            if (!besoin && t_op <= O_NL) return t_suite;
        }
        if (t_op == O_NL) lig++;
        p = t_suite;
    }
}

/* Passe la commande suivante sans la faire (avec ses tubes) ; rend l'opérateur qui la suit */
int saute(char *s, int cx) {
    for (;;) {
        lit_tok(s, x_pos[cx]);
        x_pos[cx] = t_suite;
        if (t_op == O_NL) x_lig[cx]++;
        if (t_a != t_b && t_op != O_TUBE) return t_op;
        if (t_op == O_FIN) return O_FIN;
    }
}

void fin_tout(int code) {                  /* la ligne ou le script sont finis : l'invite */
    ligne_on = script_on = 0;
    ligne_code = code_ret = code;
    maj_images();
    invite();
}

void fin_script_seul(void) {
    int i;
    script_on = quitte_s = 0;
    for (i = 0; i < 10; i++) sp[i] = 0;
}

/* « sh : arrêté (ligne N) » (Échap), ou « sh : FICHIER ligne N : arrêt (code C) » (rapport 08 §3.7, choix T8) */
void msg_script(int code, int n) {
    char *p;
    p = cat(tmp, "sh : ");
    if (code == 130) p = cat(p, "arr\xEAt\xE9 (ligne ");
    else {
        p = cat(p, snom);
        p = cat(p, " ligne ");
    }
    nombre(p, n, 0);
    p += strlen(p);
    p = cat(p, code == 130 ? ")" : " : arr\xEAt (code ");
    if (code != 130) {
        nombre_s(p, code);
        cat(p + strlen(p), ")");
    }
    texte_seul(tmp);
}

void abandon(int n) {                      /* Échap : tout s'arrête, à la ligne n du script */
    if (script_on) {
        msg_script(130, n);
        fin_script_seul();
    }
    ech_arret = 0;
    fin_tout(130);
}

/* La commande (ou le script) vient de finir avec le code c : ce qui suit dépend de l'opérateur, et dans un script une erreur arrête tout. */
void apres(int c) {
    int cx, op, compte;
    char *s;
    for (;;) {
        cx = script_on;
        s = cx ? script : lbuf;
        if (!quitte_s) {
            if (ech_arret || interrompu()) { abandon(nligne); return; }
            op = x_op[cx];
            compte = 1;
            while (op == O_ET && c || op == O_OU && !c) {
                op = saute(s, cx);
                compte = 0;                /* ce n'est pas la dernière du « && » : son code n'arrête pas le script */
            }
            x_code[cx] = c;
            if (!(cx && compte && c && op != O_ET && op != O_OU)) {
                if (!rien(s, x_pos[cx])) return;
            } else msg_script(c, nligne);
        }
        if (!cx) break;
        fin_script_seul();
        if (!ligne_on) break;
        ligne_code = code_ret = c;         /* le « sh » de la ligne est fini */
        maj_images();
    }
    fin_tout(c);
}

/* Fait la prochaine commande */
void pas(void) {
    int cx, p, b, c, r;
    char *s;
    cx = script_on;
    s = cx ? script : lbuf;
    p = x_pos[cx];
    if ((cx || p) && interrompu()) { abandon(x_lig[cx]); return; }
    for (;;) {
        p = x_pos[cx];
        if (p >= x_fin[cx]) {
            if (!s[p]) {                   /* rien du tout : un script vide */
                x_op[cx] = O_FIN;
                apres(x_code[cx]);
                return;
            }
            if ((r = verif(s, p, x_lig[cx])) < 0) {
                code_ret = 2;
                if (cx) {
                    msg_script(2, nligne);
                    fin_script_seul();
                    if (ligne_on) { x_pos[cx] = 0; nligne = x_lig[0]; apres(2); return; }
                }
                fin_tout(2);
                return;
            }
            x_fin[cx] = r;
        }
        lit_tok(s, p);
        if (t_a != t_b) break;
        x_pos[cx] = t_suite;
        if (t_op == O_NL) x_lig[cx]++;
    }
    nligne = x_lig[cx];
    x_op[cx] = t_op;
    x_pos[cx] = t_suite;
    if (t_op == O_NL) x_lig[cx]++;
    b = t_b;
    c = s[b];
    s[b] = 0;
    r = lance(s + t_a);
    s[b] = c;
    if (r) apres(ligne_code);
}

void demarre_ligne(void) {                 /* la ligne tapée, dans lbuf */
    x_pos[0] = x_fin[0] = x_code[0] = 0;
    x_lig[0] = 1;
    if (rien(lbuf, 0)) { invite(); return; }
    ligne_on = 1;
    pas();
    maj_images();
}
