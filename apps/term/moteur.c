/* moteur.c : faire les commandes d'une ligne ou d'un script une à une (rapport 31). En banque de code 2 (rapport 16) : inclus par banque2.c.

   Deux « contextes » : 0, la ligne tapée (lbuf) ; 1, le script (script[]), qui peut avoir été lancé par la ligne. Le texte reste tel quel : on y
   avance de commande en commande (x_pos), et chaque commande n'est développée qu'au moment où elle part. Une commande par tour (IMAGE), sauf la
   première d'une ligne tapée, faite tout de suite. Les blocs ouverts (if, while, for) sont dans une pile à part (bl_*), et un bloc qui commence est
   d'abord contrôlé en entier (verif()). Aucune récursion : la pile du Terminal est petite. */

enum { O_FIN, O_NL, O_PV, O_AMP, O_ET, O_OU, O_TUBE };       /* ce qui suit une commande */
enum { K_IF = 1, K_THEN, K_ELIF, K_ELSE, K_FI, K_WHILE, K_FOR, K_DO, K_DONE };    /* les mots des blocs */
enum { E_COND, E_SOUPLE, E_CORPS, E_SINON, E_DO };           /* verif() : où l'on en est dans un bloc */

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

/* Le mot des blocs qui commence la commande que lit_tok() vient de rendre : 0 sinon. Sa longueur dans t_n. */
int mot_cle(char *s) {
    char m[8];
    int n, c;
    for (n = 0; t_a + n < t_b; n++) {
        c = s[t_a + n];
        if (blanc(c) || c == '>') break;
        if (n == 5) return 0;
        m[n] = c >= 'A' && c <= 'Z' ? c + 32 : c;
    }
    m[n] = 0;
    t_n = n;
    if (!strcmp(m, "if")) return K_IF;
    if (!strcmp(m, "then")) return K_THEN;
    if (!strcmp(m, "elif")) return K_ELIF;
    if (!strcmp(m, "else")) return K_ELSE;
    if (!strcmp(m, "fi")) return K_FI;
    if (!strcmp(m, "while")) return K_WHILE;
    if (!strcmp(m, "for")) return K_FOR;
    if (!strcmp(m, "do")) return K_DO;
    if (!strcmp(m, "done")) return K_DONE;
    return 0;
}

/* Ne reste-t-il que des blancs, des lignes vides et des commentaires à partir de s + p ? */
int rien(char *s, int p) {
    for (;;) {
        while (blanc(s[p]) || s[p] == '\n') p++;
        if (s[p] != '#') return !s[p];
        while (s[p] && s[p] != '\n') p++;
    }
}

/* ---- le contrôle ---- */
int pas_la(char *m) { faute_txt(m, "pas \xE0 sa place"); return -1; }

char *nom_op(int op) { return op == O_PV ? ";" : op == O_AMP ? "&" : op == O_ET ? "&&" : op == O_OU ? "||" : "|"; }

/* Le premier mot de la commande, pour un message */
char *premier(char *s, char *m) {
    int n;
    for (n = 0; t_a + n < t_b && !blanc(s[t_a + n]) && n < 20; n++) m[n] = s[t_a + n];
    m[n] = 0;
    return m;
}

/* « for NOM in ... » : le nom et le « in » (rend 0, message écrit, sinon) */
int entete_for(char *s) {
    char m[24];
    int i, k, n;
    for (i = t_a + 3; i < t_b && blanc(s[i]); i++) ;
    for (n = 0; i < t_b && !blanc(s[i]) && n < 20; i++) m[n++] = s[i];
    m[n] = 0;
    if (!nom_valide(m)) { faute_txt(n ? m : "for", "variable invalide"); return 0; }
    while (i < t_b && blanc(s[i])) i++;
    k = i + 1 < t_b && (s[i] | 32) == 'i' && (s[i + 1] | 32) == 'n' && (i + 2 == t_b || blanc(s[i + 2]));
    if (!k) pas_la("for");
    return k;
}

/* La commande complète qui commence en s + p, à la ligne lig : sa fin, ou -1 (message écrit, nligne = la ligne fautive) si elle est mal faite.
   Rien n'en est fait avant que tout soit contrôlé. */
int verif(char *s, int p, int lig) {
    int typ[8], etat[8], debut[8];
    int d, besoin, clos, vide, k;
    char m[24];
    d = 0;
    besoin = 0;                                /* l'opérateur qui attend une commande, 0 sinon */
    clos = 0;                                  /* on vient de fermer un bloc : seul un opérateur peut suivre */
    vide = 1;                                  /* la liste en cours n'a pas encore de commande */
    for (;;) {
        lit_tok(s, p);
        nligne = lig;
        if (t_a == t_b) {
            if (t_op > O_NL) {
                if (!clos) return pas_la(nom_op(t_op));
                if (t_op == O_TUBE) { faute_txt(clos == K_FI ? "fi" : "done", "pas dans un tube"); return -1; }
            } else if (t_op == O_FIN) {
                if (besoin) return pas_la(nom_op(besoin));
                if (!d) return t_suite;
                nligne = debut[d - 1];
                texte_seul(typ[d - 1] == B_SI ? "il manque fi" : "il manque done");
                return -1;
            } else if (besoin) {               /* « a && » au bout d'une ligne : la suite est à la ligne */
                lig++;
                p = t_suite;
                continue;
            } else if (d && etat[d - 1] == E_DO) {
                etat[d - 1] = E_SOUPLE;
            }
        } else if ((k = mot_cle(s))) {
            premier(s, m);
            minuscules(m);
            if (clos) return pas_la(m);
            if (k == K_IF || k == K_WHILE || k == K_FOR) {
                if (besoin == O_TUBE) { faute_txt(m, "pas dans un tube"); return -1; }
                if (d && (etat[d - 1] == E_COND || etat[d - 1] == E_DO)) return pas_la(m);
                if (d == NPROF) { texte_seul("trop de blocs (8 au plus)"); return -1; }
                typ[d] = k == K_IF ? B_SI : k == K_WHILE ? B_TQ : B_POUR;
                etat[d] = E_COND;
                debut[d] = lig;
                d++;
                vide = 1;
                besoin = 0;
                if (k == K_FOR) {
                    if (!entete_for(s)) return -1;
                    if (t_op > O_PV) return pas_la(nom_op(t_op));
                    etat[d - 1] = t_op == O_PV ? E_DO : E_SOUPLE;
                    if (t_op == O_NL) lig++;
                    p = t_suite;
                    continue;
                }
                p = t_a + t_n;
                continue;
            }
            if (!d) return pas_la(m);
            if (k == K_THEN || k == K_DO) {
                if ((k == K_THEN) != (typ[d - 1] == B_SI)) return pas_la(m);
                if (!(etat[d - 1] == E_COND && !vide || etat[d - 1] == E_SOUPLE && vide || etat[d - 1] == E_DO)) return pas_la(m);
                etat[d - 1] = E_CORPS;
                vide = 1;
            } else {
                /* un corps vide est permis (rapport 31 §9) ; une condition vide ne l'est pas */
                if (besoin || etat[d - 1] == E_COND || etat[d - 1] == E_DO) return pas_la(m);
                if (k == K_DONE) {
                    if (typ[d - 1] == B_SI) return pas_la(m);
                    d--;
                    clos = K_DONE;
                    vide = 0;
                } else {
                    if (typ[d - 1] != B_SI || k != K_FI && etat[d - 1] == E_SINON) return pas_la(m);
                    if (k == K_FI) { d--; clos = K_FI; vide = 0; }
                    else { etat[d - 1] = k == K_ELIF ? E_COND : E_SINON; vide = 1; }
                }
            }
            besoin = 0;
            p = t_a + t_n;
            continue;
        } else {
            if (clos || d && etat[d - 1] == E_DO) return pas_la(premier(s, m));
            vide = 0;
        }
        clos = 0;
        besoin = t_op >= O_ET ? t_op : 0;
        if (t_op == O_NL) {
            if (!d) return t_suite;
            if (etat[d - 1] == E_COND && !vide) { etat[d - 1] = E_SOUPLE; vide = 1; }
            lig++;
        }
        p = t_suite;
    }
}

/* ---- sauter ---- */
void avance(int cx) {                      /* la commande lue par lit_tok() est passée */
    x_pos[cx] = t_suite;
    if (t_op == O_NL) x_lig[cx]++;
}

/* Jusqu'au « elif », « else », « fi » ou « done » du bloc en cours, qui est lu ; rend son numéro */
int saute_bloc(char *s, int cx) {
    int d, k;
    d = 0;
    for (;;) {
        lit_tok(s, x_pos[cx]);
        if (t_a == t_b || !(k = mot_cle(s))) {
            avance(cx);
            if (t_op == O_FIN && t_a == t_b) return 0;
            continue;
        }
        x_pos[cx] = t_a + t_n;
        if (k == K_IF || k == K_WHILE) d++;
        else if (k == K_FOR) { d++; avance(cx); }
        else if (k == K_FI || k == K_DONE) {
            if (!d) return k;
            d--;
        } else if ((k == K_ELSE || k == K_ELIF) && !d) return k;
    }
}

/* Passe la commande suivante sans la faire (avec ses tubes, ou le bloc entier) ; rend l'opérateur qui la suit */
int saute(char *s, int cx) {
    int d, k, vu;
    d = vu = 0;
    for (;;) {
        lit_tok(s, x_pos[cx]);
        if (t_a == t_b) {
            avance(cx);
            if (vu && !d) return t_op;
            if (t_op == O_FIN) return O_FIN;
            continue;
        }
        if ((k = mot_cle(s))) {
            x_pos[cx] = t_a + t_n;
            if (k == K_IF || k == K_WHILE) d++;
            else if (k == K_FOR) { d++; avance(cx); }
            else if (k == K_FI || k == K_DONE) { if (!--d) vu = 1; }
            continue;
        }
        avance(cx);
        if (!d && t_op != O_TUBE) return t_op;
    }
}

/* Le bloc qui commence ici est-il suivi d'un « && » ou d'un « || » ? (on va voir, puis on revient) */
int suivi_chaine(char *s, int cx) {
    int p, l, k;
    p = x_pos[cx];
    l = x_lig[cx];
    do k = saute_bloc(s, cx); while (k && k != K_FI && k != K_DONE);
    lit_tok(s, x_pos[cx]);
    x_pos[cx] = p;
    x_lig[cx] = l;
    return t_op == O_ET || t_op == O_OU;
}

/* « then » ou « do », s'il y en a un (sur la même ligne ou plus bas) */
void passe_then(char *s, int cx) {
    int k;
    for (;;) {
        lit_tok(s, x_pos[cx]);
        if (t_a != t_b || t_op != O_NL) break;
        avance(cx);
    }
    if (t_a != t_b && ((k = mot_cle(s)) == K_THEN || k == K_DO)) x_pos[cx] = t_a + t_n;
}

/* N'y a-t-il rien entre s + p et le mot k (« fi » ou « done ») ? Le corps est alors vide, et son code est 0. */
int corps_vide(char *s, int p, int k) {
    for (;;) {
        lit_tok(s, p);
        if (t_a != t_b) return mot_cle(s) == k;
        if (t_op != O_NL) return 0;
        p = t_suite;
    }
}

/* La condition est-elle finie après l'opérateur op ? (à la fin de la ligne, ou devant « then » ou « do ») */
int fin_cond(char *s, int cx, int op) {
    int k;
    if (op <= O_NL) return 1;
    if (op > O_AMP) return 0;
    lit_tok(s, x_pos[cx]);
    if (t_a == t_b) return t_op <= O_NL;
    return (k = mot_cle(s)) == K_THEN || k == K_DO;
}

/* ---- for ---- */
/* Un mot de plus dans la liste du bloc b, gardée en SDRAM (banque 10) ; rend 0 si elle est pleine */
int ajoute_mot(int b, char *m) {
    int n, k;
    n = strlen(m) + 1;
    if (bl_ffin[b] + n > NFOR) return 0;
    k = bk;
    bk = banque(B_FOR);
    bk_ecrire(m, bl_ffin[b], n);
    bk = k;
    bl_ffin[b] += n;
    return 1;
}

/* La liste des mots de « for NOM in MOTS... » : variables et jokers remplacés une fois, au départ. Rend 0 si c'est mal écrit. */
int pour_debut(char *s, int cx, int b) {
    char d[80], *m, *v;
    int i, c, q, in, r;
    c = s[t_b];
    s[t_b] = 0;
    r = developpe(s + t_a + 3, lex);
    s[t_b] = c;
    avance(cx);
    bl_mot[b] = bl_ffin[b] = b ? bl_ffin[b - 1] : 0;
    if (r) return 0;
    lp = lex;
    for (i = 0; ; i++) {
        wq = wb;
        while (*lp == ' ') lp++;
        if (!*lp) return i >= 2;
        if (*lp == '>') { pas_la("for"); return 0; }
        q = in = 0;
        for (v = lp; *v && (in || *v != ' ' && *v != '>'); v++) if (*v == '"') { in = !in; q = 1; }
        if (!(m = lit_mot())) return 0;
        if (i == 0) {
            if (!nom_valide(m)) { faute_txt(m, "variable invalide"); return 0; }
            strcpy(bl_var[b], m);
        } else if (i > 1) {
            if (!q && joker(m)) {
                jk_debut(m, 1);
                while (jk_suivant(d) > 0) if (!ajoute_mot(b, d)) { texte_seul("for : trop de mots"); return 0; }
            } else if (!ajoute_mot(b, m)) { texte_seul("for : trop de mots"); return 0; }
        }
    }
}

/* Le mot suivant dans la variable : 1 ; 0 : il n'y en a plus ; -1 : valeur refusée */
int pour_suivant(int b) {
    char d[84];
    int k;
    if (bl_mot[b] >= bl_ffin[b]) return 0;
    k = bk;
    bk = banque(B_FOR);
    bk_lire(d, bl_mot[b], 81);
    bk = k;
    bl_mot[b] += strlen(d) + 1;
    return met_var(bl_var[b], d) ? -1 : 1;
}

/* ---- break et continue ---- */
int sort_de(char **a, int n, int quoi) {
    int i;
    if (n > 1) { erreur_arg(a[0], 1); return 2; }
    for (i = nbl - 1; i >= x_base[script_on]; i--)
        if (bl_type[i] != B_SI) {
            saut = quoi;
            return 0;
        }
    pas_la(a[0]);
    return 2;
}

int c_break(int n, char **a) { return sort_de(a, n, 1); }
int c_continue(int n, char **a) { return sort_de(a, n, 2); }

/* ---- la fin d'une ligne, d'un script ---- */
void fin_tout(int code) {                  /* la ligne ou le script sont finis : l'invite */
    ligne_on = script_on = 0;
    nbl = saut = 0;
    tb_in = tb_out = 0;
    ligne_code = code_ret = code;
    maj_images();
    invite();
}

void fin_script_seul(void) {
    int i;
    script_on = quitte_s = saut = 0;
    nbl = x_base[1];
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
    if (lect) {                            /* read : ce qui était tapé reste à l'écran, sur sa ligne */
        curseur(0);
        ap = ncmd = lect = 0;
        if (col) a_la_ligne();
    }
    if (script_on) {
        msg_script(130, n);
        fin_script_seul();
    }
    ech_arret = 0;
    if (more_on) { efface_ligne(); more_on = 0; }
    mode_ecr = 0;                          /* l'écran : la commande coupée écrivait peut-être dans un tube */
    fin_tout(130);
}

/* « done » : le tour suivant (1), ou la boucle est finie (0 : le bloc est enlevé, code_ret est son code) */
int tour_suivant(int cx) {
    int b, r;
    b = nbl - 1;
    r = 1;
    if (bl_type[b] == B_POUR && (r = pour_suivant(b)) < 0) bl_code[b] = 2;
    if (r <= 0) {
        nbl--;
        code_ret = bl_code[b];
        return 0;
    }
    x_pos[cx] = bl_deb[b];
    x_lig[cx] = bl_lig[b];
    bl_cond[b] = bl_type[b] == B_TQ;
    return 1;
}

/* Ce qui suit un « fi » ou un « done » */
void apres_bloc(char *s, int cx) {
    lit_tok(s, x_pos[cx]);
    x_op[cx] = t_op;
    avance(cx);
}

/* La commande (ou le bloc) vient de finir avec le code c : ce qui suit dépend de l'opérateur. compte : une erreur arrête le script. */
void apres(int c, int compte) {
    int cx, op, b, k, cond;
    char *s;
    for (;;) {
        cx = script_on;
        s = cx ? script : lbuf;
        if (!quitte_s) {
            if (ech_arret || interrompu()) { abandon(nligne); return; }
            if (saut) {                        /* break, continue : jusqu'au « done » de la boucle */
                while (bl_type[nbl - 1] == B_SI) {
                    while (saute_bloc(s, cx) != K_FI) ;
                    nbl--;
                }
                k = saut;
                saut = 0;
                saute_bloc(s, cx);
                bl_code[nbl - 1] = code_ret = 0;
                if (k == 2 && tour_suivant(cx)) return;
                if (k == 1) nbl--;
                apres_bloc(s, cx);
                c = code_ret;
                compte = 0;
                continue;
            }
            op = x_op[cx];
            if (op == O_TUBE) {                /* la commande suivante du tube : ce qui vient d'être écrit est son entrée */
                tb_k = tb_in ? !tb_k : 0;
                tb_nl = tb_ln;
                tb_in = 1;
                tb_out = 0;
                return;
            }
            tb_in = tb_out = 0;
            while (op == O_ET && c || op == O_OU && !c) {
                op = saute(s, cx);
                compte = 0;                    /* ce n'est pas la dernière du « && » : son code n'arrête pas le script */
            }
            x_code[cx] = c;
            b = nbl - 1;
            cond = nbl > x_base[cx] && bl_cond[b];
            if (!(cx && compte && c && !cond && !(nbl > x_base[cx] && bl_exempt[b]) && op != O_ET && op != O_OU)) {
                if (cond && fin_cond(s, cx, op)) {
                    passe_then(s, cx);
                    bl_cond[b] = 0;
                    if (!c) return;
                    if (bl_type[b] == B_SI) {
                        if ((k = saute_bloc(s, cx)) == K_ELIF) { bl_cond[b] = 1; return; }
                        if (k == K_ELSE) {
                            if (corps_vide(s, x_pos[cx], K_FI)) code_ret = 0;
                            return;
                        }
                        code_ret = 0;
                    } else {
                        saute_bloc(s, cx);
                        code_ret = bl_code[b];
                    }
                    nbl--;
                    apres_bloc(s, cx);
                    c = code_ret;
                    compte = 0;
                    continue;
                }
                if (nbl > x_base[cx] || !rien(s, x_pos[cx])) return;
            } else msg_script(c, nligne);
        }
        if (!cx) break;
        fin_script_seul();
        if (!ligne_on) break;
        ligne_code = code_ret = c;             /* le « sh » de la ligne est fini */
        compte = 1;
        maj_images();
    }
    fin_tout(c);
}

/* Le bloc en cours est fini (ou ne peut pas commencer), avec le code c */
void fin_bloc(int cx, int c, int compte) {
    nbl--;
    apres_bloc(cx ? script : lbuf, cx);
    code_ret = ligne_code = c;
    apres(c, compte);
}

/* Le tube qui commence en s + x_pos : « CMD : pas dans un tube » (et 0) si l'une de ses commandes changerait le Terminal lui-même.
   (Les blocs sont déjà refusés par verif().) Rien n'est fait dans ce cas, et tout le tube est passé. */
int tube_permis(char *s, int cx) {
    int p, l, i, bon;
    char m[24];
    p = x_pos[cx];
    l = x_lig[cx];
    bon = 1;
    for (;;) {
        lit_tok(s, x_pos[cx]);
        avance(cx);
        if (t_a == t_b) {
            if (t_op == O_FIN) break;
            continue;
        }
        premier(s, m);
        minuscules(m);
        for (i = 0; m[i] && m[i] != '='; i++) ;
        if (bon && (m[i] || !strcmp(m, "cc") || !strcmp(m, "as") || !strcmp(m, "cd") || !strcmp(m, "sh") || !strcmp(m, "exit")
                    || s[t_b - 1] == '&' && blanc(s[t_b - 2]))) {
            faute_txt(premier(s, m), "pas dans un tube");
            bon = 0;
        }
        if (t_op != O_TUBE) break;
    }
    x_op[cx] = t_op;
    if (bon) {
        x_pos[cx] = p;
        x_lig[cx] = l;
    }
    return bon;
}

/* Fait la prochaine commande */
void pas(void) {
    int cx, p, b, c, r, k;
    char *s;
    cx = script_on;
    s = cx ? script : lbuf;
    p = x_pos[cx];
    if ((cx || p) && interrompu()) { abandon(x_lig[cx]); return; }
    for (;;) {
        p = x_pos[cx];
        if (nbl == x_base[cx] && p >= x_fin[cx]) {
            if (!s[p]) {                       /* rien du tout : un script vide */
                x_op[cx] = O_FIN;
                apres(x_code[cx], 0);
                return;
            }
            if ((r = verif(s, p, x_lig[cx])) < 0) {
                code_ret = 2;
                if (cx) {
                    msg_script(2, nligne);
                    fin_script_seul();
                    if (ligne_on) { nligne = x_lig[0]; ligne_code = 2; apres(2, 1); return; }
                }
                fin_tout(2);
                return;
            }
            x_fin[cx] = r;
        }
        lit_tok(s, p);
        if (t_a == t_b) { avance(cx); continue; }
        if (!(k = mot_cle(s))) break;
        nligne = x_lig[cx];
        x_pos[cx] = t_a + t_n;
        if (k == K_IF || k == K_WHILE || k == K_FOR) {
            b = nbl++;
            bl_type[b] = k == K_IF ? B_SI : k == K_WHILE ? B_TQ : B_POUR;
            bl_cond[b] = k != K_FOR;
            bl_code[b] = 0;
            bl_lig[b] = x_lig[cx];
            bl_mot[b] = bl_ffin[b] = b ? bl_ffin[b - 1] : 0;
            bl_exempt[b] = b > x_base[cx] && bl_exempt[b - 1];
            if (k == K_FOR) {
                r = pour_debut(s, cx, b);
                passe_then(s, cx);
                if (suivi_chaine(s, cx)) bl_exempt[b] = 1;
                bl_deb[b] = x_pos[cx];
                bl_lig[b] = x_lig[cx];
                if (r) r = pour_suivant(b);
                else r = -1;
                if (r <= 0) {                  /* aucun mot, ou mal écrit */
                    saute_bloc(s, cx);
                    fin_bloc(cx, r ? 2 : 0, r != 0);
                    return;
                }
            } else {
                bl_deb[b] = x_pos[cx];
                if (suivi_chaine(s, cx)) bl_exempt[b] = 1;
            }
        } else if (k == K_ELIF || k == K_ELSE) {       /* la fin de la branche faite */
            while (saute_bloc(s, cx) != K_FI) ;
            fin_bloc(cx, code_ret, 0);
            return;
        } else if (k == K_FI) {
            fin_bloc(cx, code_ret, 0);
            return;
        } else if (k == K_DONE) {
            r = corps_vide(s, bl_deb[nbl - 1], K_DONE);
            if (r) code_ret = 0;
            bl_code[nbl - 1] = code_ret;
            if (!tour_suivant(cx)) {
                apres_bloc(s, cx);
                apres(code_ret, 0);
                return;
            }
            if (r) return;                             /* aucune commande à faire : la main au bureau à chaque tour */
        }
    }
    nligne = x_lig[cx];
    if (t_op == O_TUBE && !tb_in) {
        if (!tube_permis(s, cx)) {
            ligne_code = code_ret = 2;
            apres(2, 1);
            return;
        }
        lit_tok(s, p);
    }
    x_op[cx] = t_op;
    tb_out = t_op == O_TUBE;
    avance(cx);
    b = t_b;
    c = s[b];
    s[b] = 0;
    r = lance(s + t_a);
    s[b] = c;
    if (r) apres(ligne_code, 1);
}

void demarre_ligne(void) {                 /* la ligne tapée, dans lbuf */
    x_pos[0] = x_fin[0] = x_code[0] = x_base[0] = nbl = 0;
    x_lig[0] = 1;
    if (rien(lbuf, 0)) { invite(); return; }
    ligne_on = 1;
    pas();
    maj_images();
}
