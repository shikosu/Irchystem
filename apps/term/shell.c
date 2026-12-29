/* shell.c : le shell du Terminal (rapport 08 §3, §4.3, §4.5), sa part de la banque de code 1 ; inclus par terminal.c. L'analyse des lignes et les
   scripts sont dans analyse.c, cc, as, gif, play et run dans outils.c (banque 2).

   Une commande (moteur.c découpe la ligne) passe par : developpe() (variables, commentaire), decoupe() (mots, guillemets, redirection), puis la commande de
   la table (c_NOM) ou un programme NOM.IRX. lance() rend 1 quand la commande est finie (son code est dans ligne_code et
   dans $?), 0 quand elle continue sur plusieurs tours : un programme attaché (suivi() à chaque IMAGE) ou un script (pas()
   à chaque IMAGE, une commande par tour). apres() dit ce qui suit une commande finie. */

/* ---- l'état du shell (le reste est dans vars.h) ---- */
enum { SUIVI_AMP = 3 };             /* moteur.c : O_AMP, la commande est suivie d'un « & » et d'une autre */
/* le programme attaché */
char pnom[NMOT + 6];
int arret, envoi, dep;
int marq, en_faute, tb_pos;        /* la marque donnée au programme (1 : il lit un tube ; 2 : il écrit dans un tube) ; il écrit une erreur ;
                                      ce qui lui a été donné de l'entrée (-1 : tout, et la fin) */

/* ---- redirections (§3.4) ---- */
int ancien;                        /* >> sur un fichier qui existe */

void recopie(void) {               /* l'ancien contenu de rcible dans le flux d'écriture, octet pour octet (mode 0 du moniteur) */
    int t[3], n;
    unsigned h, l;
    fichier_op(4, rcible, t);
    h = t[0];
    l = t[1];
    while (h | l) {
        if (apific(7, tlire, 0, TLIRE) || !nbfic) { erfic = 1; break; }     /* lecture ou écriture ratée : fermer() abandonne (T22) */
        n = nbfic * 2;
        if (!h && l < n) n = l;
        if (ecrire_carte(tlire, 0, n)) { erfic = 1; break; }
        if (l < n) h--;
        l -= n;
    }
}

/* Crée rcible en écriture (avec >>, l'ancien contenu d'abord). Rend 0 ou 1 (message écrit). */
int ouvre_flux(void) {
    int t[3], r;
    plire = flire = 0;
    necrire = erfic = 0;
    ancien = rmode == 2 && !fichier_op(4, rcible, t);
    if (ancien && (r = fichier_op(1, rcible, 0))) { faute(rcible, r); return 1; }
    if ((r = fichier_op(2, rcible, 0))) { faute(rcible, r); return 1; }
    if (ancien) recopie();
    return 0;
}

int ouvre_redir(int tampon) {
    int t[3];
    if (!fichier_op(4, rcible, t) && t[2] & 0x10) { faute(rcible, -2); return 1; }
    nsortie = nstg = coupe = 0;
    if (tampon) { mode_ecr = TAMPON; return 0; }
    if (ouvre_flux()) return 1;
    mode_ecr = FICHIER;
    return 0;
}

/* La commande est finie : ferme la redirection ; rend le code */
int ferme_redir(int c) {
    int m, i, j, n;
    m = mode_ecr;
    if (m == TUBE) {
        vide_stg();
        tb_ln = nsortie;
        if (coupe) faute_txt("tube", "sortie coup\xE9e \xE0 16000 caract\xE8res");
    }
    mode_ecr = ECRAN;
    if (m == TAMPON) {
        vide_stg();
        if (ouvre_flux()) return c ? c : 1;
        for (i = 0; i < nsortie; i += NSTG) {
            n = nsortie - i < NSTG ? nsortie - i : NSTG;
            bk_lire(stg, i, n);
            for (j = 0; j < n; j++) ecrire(stg[j]);
        }
        m = FICHIER;
        if (coupe) faute_txt(mot[0], "sortie coup\xE9e \xE0 8000 caract\xE8res");
    }
    if (m == FICHIER && !fermer()) {      /* erfic : l'écriture a été abandonnée (carte pleine, le plus souvent), l'ancien fichier est intact */
        faute(rcible, erfic ? -7 : -8);
        if (!c) c = 1;
    }
    return c;
}

int fini(int c) {
    c = ferme_redir(c);
    ligne_code = code_ret = c;
    pendant = 0;
    return 1;
}

int c_efface(int n, char **a) {
    fond();
    lig = col = 0;
    return 0;
}

int c_echo(int n, char **a) {
    int i;
    for (i = 1; i < n; i++) {
        if (i > 1) ecrit(" ");
        ecrit(a[i]);
    }
    ecrit("\n");
    return 0;
}

int c_exit(int n, char **a) {
    int c;
    c = 0;
    if (n > 2) { erreur_arg(a[0], 1); return 2; }
    if (n == 2) {
        if (a[1][0] < '0' || a[1][0] > '9') { erreur_arg(a[0], 2); return 2; }
        c = atoi(a[1]);
    }
    if (script_on) { quitte_s = 1; return c; }
    quitter(c);
    return c;
}

/* ---- programmes (§3.6) ---- */
int existe(char *nom) {                /* un fichier (pas un dossier) de ce nom */
    int t[3];
    return !fichier_op(4, nom, t) && !(t[2] & 0x10);
}

/* Le fichier du programme de la commande cmd : son nom en majuscules, avec .IRX s'il n'a pas de point, dans nom ; le chemin à lancer dans chem.
   Rend 1 s'il existe. Un nom sans « / » est cherché dans le dossier courant, puis dans /BIN, puis à la racine (choix T21) ; avec « / », tel quel. */
int trouve_prog(char *cmd, char *nom, char *chem) {
    int i, d, t;
    strcpy(nom, cmd);
    majuscules(nom);
    d = t = 0;
    for (i = 0; nom[i]; i++) {         /* t : « / » dans le nom ; d : le dernier morceau a un point */
        if (nom[i] == '/') t = 1, d = 0;
        else if (nom[i] == '.') d = 1;
    }
    if (!d) strcpy(nom + i, ".IRX");
    strcpy(chem, nom);
    if (existe(chem)) return 1;        /* tel quel : un chemin, ou le dossier courant */
    if (t) return 0;
    strcpy(chem, "/BIN/");
    strcpy(chem + 5, nom);
    if (existe(chem)) return 1;
    chem[0] = '/';
    strcpy(chem + 1, nom);
    return existe(chem);               /* la racine (les programmes à fenêtre y restent) */
}

/* Les programmes de /BIN qui savent lire un tube (texte.h) ; les suivants savent seulement y distinguer leurs erreurs */
char *texte_prog[] = { "WC.IRX", "GREP.IRX", "HEAD.IRX", "TAIL.IRX", "HEXDUMP.IRX", "CP.IRX", "MV.IRX", "RM.IRX", "DF.IRX" };

int marque(char *chem) {
    char d[64];
    int i;
    if (chem[0] == '/' && chem[1] == 'B' && chem[2] == 'I' && chem[3] == 'N' && chem[4] == '/') chem += 5;
    else {
        dossier_courant(d, 64);
        if (strcmp(d, "/BIN")) return 0;
    }
    for (i = 0; i < 9; i++) if (!strcmp(chem, texte_prog[i])) return (i < 5 && tb_in) | (tb_out ? 2 : 0);
    return 0;
}

int lance_prog(void) {
    char nom[NMOT + 6], chem[NMOT + 12], *s;
    int i, det, n, r;
    if (!trouve_prog(mot[0], nom, chem)) { faute_txt(mot[0], "commande inconnue"); return 127; }
    det = nmot > 1 && !strcmp(mot[nmot - 1], "&");
    n = nmot - det;
    s = tmp;
    marq = tb_in || tb_out ? marque(chem) : 0;
    if (marq) *s++ = marq;                    /* un caractère qui ne se tape pas, devant les arguments (texte.h) */
    *s = 0;
    for (i = 1; i < n; i++) {                 /* un mot vide ou à espaces reprend ses guillemets */
        if (i > 1) *s++ = ' ';
        for (r = 0; mot[i][r] && mot[i][r] != ' '; r++) ;
        if (mot[i][0] && !mot[i][r]) s = cat(s, mot[i]);
        else {
            *s++ = '"';
            s = cat(s, mot[i]);
            *s++ = '"';
            *s = 0;                           /* le guillemet a pris la place du 0 */
        }
    }
    if (s - tmp > NARGS) { faute_txt(mot[0], "arguments trop longs (63 au plus)"); return 2; }
    if ((r = lancer_avec(chem, tmp, !det)) < 0) { faute_txt(nom, "pas de place"); return 1; }
    if (det) return 0;
    prog = r;
    strcpy(pnom, nom);
    arret = envoi = ncmd = en_faute = tb_pos = 0;
    pendant = 1;
    maj_images();
    return 0;
}

void fin_prog(int code) {
    prog = -1;
    ap = envoi = ncmd = 0;
    curseur(0);
    ligne_finie();
    fini(code);
    maj_images();
    apres(code, 1);
}

/* La sortie d'un programme dans un tube : ses messages d'erreur, entre les caractères 2 et 3, vont à l'écran */
void trie(char *p) {
    char *q;
    int c;
    for (;;) {
        for (q = p; *q && *q != 2 && *q != 3; q++) ;
        c = *q;
        *q = 0;
        if (*p) { if (en_faute) ecran_ecrit(p); else ecrit(p); }
        if (!c) return;
        en_faute = c == 2;
        p = q + 1;
    }
}

int tube_lit(char *d, int off, int n);     /* tube.c */

void donne_entree(void) {          /* le tube vers l'entrée du programme, ce qu'il peut prendre ; puis la fin */
    char b[64];
    int k, n;
    for (k = 0; k < 4; k++) {
        n = tube_lit(b, tb_pos, 64);
        if (!n) {
            vers_enfant(prog, b, -1);
            tb_pos = -1;
            return;
        }
        n = vers_enfant(prog, b, n);
        if (n <= 0) return;
        tb_pos += n;
    }
}

/* À chaque IMAGE : la sortie du programme à l'écran, Échap, sa fin, ou sa fenêtre (qui le détache) */
void suivi(void) {
    char b[65], nm[16];
    int n, k, t[5], code;
    curseur(0);
    if (!arret && interrompu()) { terminer(prog, 1); arret = ech_arret = 1; }
    if (!arret && info_place(prog, nm, t) == 1 && t[0] > 0) {   /* il a ouvert une fenêtre : il continue seul, sa sortie n'est plus lue */
        detacher(prog);
        fin_prog(0);
        return;
    }
    for (k = 0; k < 8; k++) {
        n = lire_enfant(prog, b, 64);
        if (n <= 0) break;
        b[n] = 0;
        ap = 0;                    /* il écrit à la suite : le curseur retourne au bout */
        if (marq & 2) trie(b);
        else ecrit(b);
    }
    if (tb_in && tb_pos >= 0) donne_entree();
    if (envoi) {                   /* la ligne tapée (avec son \n) vers l'entrée du programme ; le reste attend le tour suivant */
        n = vers_enfant(prog, cmd + dep, ncmd - dep);
        if (n > 0) dep += n;
        if (n < 0 || dep >= ncmd) envoi = ncmd = 0;
    }
    if ((n = fin_enfant(prog, &code))) {
        if (arret) {
            ligne_finie();
            faute_txt(pnom, "arr\xEAt\xE9");
            code = 130;
        }
        fin_prog(n < 0 ? 1 : code);
        return;
    }
    curseur(1);
}

void touche_prog(struct evt *e) {      /* une touche pendant qu'un programme est attaché : sa ligne d'entrée */
    int t;
    t = e->touche;
    if (envoi || tb_in) return;             /* son entrée est le tube */
    if (t == T_ENTREE) {
        curseur(0);
        ap = 0;
        cmd[ncmd++] = '\n';
        a_la_ligne();
        envoi = 1;
        dep = 0;
        curseur(1);
    } else if (fleche(t)) ;
    else if ((e->mods & 17) && (t | 32) == 'd') vers_enfant(prog, cmd, -1);
    else if (t >= 32 && t < 256 && t != 127 && ncmd < MAXC && col < NC - 1) tape(t);
}

/* ---- la table des commandes (§3.4, §4.6) : le mode dit comment la sortie est redirigée ---- */
enum { FLUX = 0, MEMOIRE = 1, SANS = 2 };
int c_let(int n, char **a), c_read(int n, char **a);      /* calcul.c, plus loin */
int c_more(int n, char **a);                              /* tube.c, plus loin */
struct commande { char *nom; int (*fn)(int, char **); int mode; };
struct commande table[] = {
    { "efface", c_efface, FLUX }, { "echo", c_echo, FLUX },
    { "set", c_set, FLUX }, { "unset", c_unset, FLUX }, { "sh", c_sh, SANS }, { "exit", c_exit, FLUX },
    { "cc", c_cc, MEMOIRE }, { "as", c_as, MEMOIRE },
    { "gif", c_gif, MEMOIRE }, { "play", c_play, MEMOIRE }, { "run", c_run, MEMOIRE },
    { "test", c_test, FLUX }, { "[", c_test, FLUX }, { "true", c_true, FLUX }, { "false", c_false, FLUX },
    { "more", c_more, FLUX }, { "let", c_let, FLUX }, { "read", c_read, SANS },
    { "break", c_break, FLUX }, { "continue", c_continue, FLUX },
    { "ls", c_ls, FLUX }, { "cat", c_cat, FLUX }, { "cd", c_cd, MEMOIRE }, { "pwd", c_pwd, FLUX },
    { 0, 0, 0 }
};

int nom_cmd(int k, char *d) {          /* pour Tab (banque 2), qui ne peut pas lire les noms de la table : la k-ième dans d ; 0 : il n'y en a plus */
    if (!table[k].nom) return 0;
    strcpy(d, table[k].nom);
    return 1;
}

/* ---- une commande ---- */
int lance(char *src) {
    int c, i, m;
    struct commande *t;
    pendant = 0;
    ligne_code = 0;
    for (m = 0; src[m] == ' ' || src[m] == '\t'; m++) ;
    dv_let = (src[m] | 32) == 'l' && (src[m + 1] | 32) == 'e' && (src[m + 2] | 32) == 't' && src[m + 3] == ' ';
    if ((c = developpe(src, lex)) || (c = decoupe())) return fini(c);
    if (!nmot) return 1;
    for (i = 0; mot[0][i] && mot[0][i] != '='; i++) ;
    if (mot[0][i]) return fini(assigne());
    minuscules(mot[0]);
    for (t = table; t->nom && strcmp(t->nom, mot[0]); t++) ;
    m = t->nom ? t->mode : MEMOIRE;
    if (t->nom && x_op[script_on] == SUIVI_AMP && nmot > 1 && !strcmp(mot[nmot - 1], "&")) nmot--;    /* « a & b » : a n'a pas le « & » */
    if (m == SANS && rmode) { faute_txt(mot[0], "pas de redirection"); return fini(2); }
    tb_ln = 0;
    if (rmode) { if (ouvre_redir(m == MEMOIRE)) return fini(1); }
    else if (tb_out) {
        nsortie = nstg = coupe = 0;
        mode_ecr = TUBE;
    }
    c = t->nom ? t->fn(nmot, mot) : lance_prog();
    if (pendant) return 0;
    return fini(c);
}

/* Les deux routines qui copient entre ma banque de données (mab) et la banque en plus bk. Pendant que bk est dans BANK0, aucun accès à
   la pile ni aux variables : tout est dans les registres (R4 : mab ; R6 : bk ; R5 : l'adresse de BANK0 ; R7 : le mot). Il en faut un de
   plus que ce qui reste : R6, la pile, est gardé dans bk_sp le temps de la copie (l'IM-1 n'a pas d'interruption). */
int mab, bk_sp;
asm(".func _bk_ecrire\n"
    "  ADDI R6,R6,-3\n  SW R4,0(R6)\n  SW R5,1(R6)\n  SW R7,2(R6)\n  LI R4,_bk_sp\n  SW R6,0(R4)\n"
    "  LI R4,_mab\n  LW R4,0(R4)\n  LI R6,_bk\n  LW R6,0(R6)\n  LI R5,0xF060\n  LI R7,0xA000\n  ADD R2,R2,R7\n  TST R3\n  BEQ bkef\n"
    "bkew: LW R7,0(R1)\n  SW R6,0(R5)\n  SW R7,0(R2)\n  SW R4,0(R5)\n"
    "  INC R1\n  INC R2\n  DEC R3\n  BNE bkew\n"
    "bkef: LI R6,_bk_sp\n  LW R6,0(R6)\n  LW R4,0(R6)\n  LW R5,1(R6)\n  LW R7,2(R6)\n  ADDI R6,R6,3\n  RET\n"
    ".func _bk_lire\n"
    "  ADDI R6,R6,-3\n  SW R4,0(R6)\n  SW R5,1(R6)\n  SW R7,2(R6)\n  LI R4,_bk_sp\n  SW R6,0(R4)\n"
    "  LI R4,_mab\n  LW R4,0(R4)\n  LI R6,_bk\n  LW R6,0(R6)\n  LI R5,0xF060\n  LI R7,0xA000\n  ADD R2,R2,R7\n  TST R3\n  BEQ bklf\n"
    "bklw: SW R6,0(R5)\n  LW R7,0(R2)\n  SW R4,0(R5)\n  SW R7,0(R1)\n"
    "  INC R1\n  INC R2\n  DEC R3\n  BNE bklw\n"
    "bklf: LI R6,_bk_sp\n  LW R6,0(R6)\n  LW R4,0(R6)\n  LW R5,1(R6)\n  LW R7,2(R6)\n  ADDI R6,R6,3\n  RET\n");
