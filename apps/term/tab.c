/* tab.c : la touche Tab du Terminal (rapport 10 §2) ; en banque de code 2 (rapport 16), inclus par banque2.c.
   Le mot tapé juste avant le curseur est complété : le premier de la ligne par une commande ou un programme (dossier courant, /BIN, racine), les autres
   (et tout mot avec un « / ») par un fichier ou un dossier. On ajoute ce que toutes les réponses ont en commun ; une seule réponse : aussi
   une espace, ou « / » après un dossier. Rien à ajouter et plusieurs réponses : elles s'affichent, et la ligne revient dessous. */

void tb_reponse(char *n, int dos) {
    int i;
    if (tb_liste) {
        if (col > NC - 14) a_la_ligne();
        fx_pad(n, dos, 14);
        return;
    }
    if (!tb_n++) strcpy(tb_c, n);
    for (i = 0; tb_c[i] && fx_maj(tb_c[i]) == fx_maj(n[i]); i++) ;
    tb_c[i] = 0;
    i = strlen(n);
    if (i > tb_max) tb_max = i;
    tb_dos = dos;
}

void tb_dossier(char *s, int progs) {      /* les noms qui répondent au motif s ; progs : seulement les .IRX, sans leur extension */
    char d[80], *p;
    int k;
    jk_debut(s, progs);
    while (jk_suivant(d) > 0) {
        p = d + strlen(jk_p);
        if (progs) {
            k = strlen(p) - 4;
            if (k < 1 || strcmp(p + k, ".IRX")) continue;
            p[k] = 0;
        }
        tb_reponse(p, jk_t[2] & 0x10);
    }
}

void tb_cherche(char *w, int prem) {       /* w : le mot, avec « * » au bout */
    char s[MAXC + 8], m[16];
    int k;
    if (!prem) { tb_dossier(w, 0); return; }
    for (k = 0; nom_cmd(k, m); k++) if (jk_va(w, m)) tb_reponse(m, 0);
    if (jk_va(w, "if")) tb_reponse("if", 0);
    if (jk_va(w, "while")) tb_reponse("while", 0);
    if (jk_va(w, "for")) tb_reponse("for", 0);
    tb_dossier(w, 1);
    strcpy(cat(s, "/BIN/"), w);
    tb_dossier(s, 1);
    if (dossier_courant(jk_p, 64) > 1) { strcpy(s + 1, w); tb_dossier(s, 1); }     /* la racine, si on n'y est pas déjà */
}

int separe(int c) { return c == ' ' || c == '>' || c == '"' || c == ';' || c == '|' || c == '&'; }

/* Le mot qui commence en cmd + d est-il à la place d'une commande ? Au début, après « ; », « | », « & », ou après then, do, else, if... */
int place_cmd(int d) {
    char *m[] = { "if", "then", "elif", "else", "while", "do" };
    int i, j, k, n;
    for (i = d; i && cmd[i - 1] == ' '; i--) ;
    if (!i || cmd[i - 1] == ';' || cmd[i - 1] == '|' || cmd[i - 1] == '&') return 1;
    for (j = i; j && !separe(cmd[j - 1]); j--) ;
    for (k = 0; k < 6; k++) {
        for (n = 0; m[k][n] && j + n < i && (cmd[j + n] | 32) == m[k][n]; n++) ;
        if (!m[k][n] && j + n == i) return 1;
    }
    return 0;
}

void tabulation(void) {
    char w[MAXC + 3], *p;
    int d, i, k, prem, min, fin, c, a;
    cmd[ncmd] = 0;
    a = ap;
    fin = ncmd - ap;               /* le curseur : ce qui suit ne compte pas */
    c = cmd[fin];
    cmd[fin] = 0;
    for (d = fin; d && !separe(cmd[d - 1]); d--) ;
    prem = place_cmd(d);
    min = 1;                       /* on complète en minuscules, sauf si le mot a une majuscule */
    k = d;                         /* le début du dernier nom */
    for (i = d; cmd[i]; i++) {
        if (cmd[i] == '/') { k = i + 1; prem = 0; }
        if (cmd[i] >= 'A' && cmd[i] <= 'Z') min = 0;
    }
    k = fin - k;                   /* caractères déjà tapés */
    strcpy(w, cmd + d);
    cmd[fin] = c;
    if (joker(w)) return;
    strcpy(w + strlen(w), "*");
    tb_n = tb_max = tb_liste = 0;
    tb_cherche(w, prem);
    if (!tb_n) return;
    i = strlen(tb_c);
    if (i > k || i == tb_max) {
        if (min) minuscules(tb_c);
        for (p = tb_c + k; *p && ncmd < maxcmd; p++) tape(*p);
        if (!*p && i == tb_max && ncmd < maxcmd) tape(tb_dos ? '/' : ' ');
        return;
    }
    curseur(0);
    ap = 0;                        /* invite() dessine le curseur au bout */
    a_la_ligne();
    tb_liste = 1;
    tb_cherche(w, prem);
    invite();
    ncmd = 0;
    montre_cmd(cmd);
    curseur(0);
    ap = a;
    curseur(1);
}
