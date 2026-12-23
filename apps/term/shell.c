/* shell.c : le shell du Terminal (rapport 08 §3, §4.3, §4.5) ; inclus par terminal.c, après les commandes de fichiers et de système.

   Une ligne passe par : developpe() (variables, commentaire), decoupe() (mots, guillemets, redirection), puis la commande de
   la table (c_NOM) ou un programme NOM.IRX. lance_ligne() rend 1 quand la ligne est finie (son code est dans ligne_code et
   dans $?), 0 quand elle continue sur plusieurs tours : un programme attaché (suivi() à chaque IMAGE) ou un script (pas_script()
   à chaque IMAGE, une ligne par tour). apres_ligne() dit ce qui suit une ligne finie : l'invite, ou la ligne suivante du script. */

enum { NLIG = 120, NMOTS = 16, NMOT = 63, NVAR = 16, NSCRIPT = 2048, NARGS = 63 };

int lance_ligne(char *src);

/* ---- l'état du shell ---- */
char vnom[NVAR][9], vval[NVAR][41];    /* les variables, dans l'ordre de création */
int nvar;
int code_ret;                      /* $? */
int ligne_code;                    /* le code de la dernière ligne (une ligne vide : 0, sans toucher à $?) */
int pendant;                       /* la ligne continue (programme attaché, script) */
char lex[NLIG + 1];                /* la ligne développée */
char wb[NLIG + NMOTS + 4];         /* les mots, sans leurs guillemets, chacun fini par 0 */
char *wq;
char *mot[NMOTS];
int nmot;
char *rcible;                      /* la redirection : le nom du fichier (dans wb) */
int rmode;                         /* 0 : aucune, 1 : >, 2 : >> */
char numv[8];
/* le script */
char script[NSCRIPT + 1];
int nscript, spos, nligne, quitte_s;
char sbuf[NLIG + 16];
char *sp[10];                      /* $0 à $9 : 0 hors d'un script */
char snom[14];
/* le programme attaché */
char pnom[NMOT + 6];
int arret, envoi, dep;

void texte_seul(char *m) { ecran_ecrit(m); ecran_ecrit("\n"); }

char *cat(char *d, char *s) {          /* copie s en d ; rend la fin de d */
    while (*s) *d++ = *s++;
    *d = 0;
    return d;
}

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
char *lp;                          /* où l'on en est dans la ligne développée */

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

void minuscules(char *s) { for (; *s; s++) if (*s >= 'A' && *s <= 'Z') *s += 32; }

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
        if (apific(9, tlire, 0, n)) { erfic = 1; break; }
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

/* ---- cc et as (§3.5) ; efface, echo, set, unset, exit ---- */
/* outil(l), ou plein(l) si gd ; sa sortie : à l'écran, ou ajoutée à la sortie gardée en mémoire ; rend son code */
int lance_outil(char *l, char *prog, int gd) {
    int r, n;
    r = gd ? plein(l, sortie, NSORTIE) : outil(l, sortie, NSORTIE);
    sortie[NSORTIE - 1] = 0;
    if (r == -1 && !sortie[0]) { faute_txt(prog, mess[1]); return -1; }
    ecrit(sortie);
    n = strlen(sortie);
    if (n && sortie[n - 1] != '\n') ecrit("\n");
    return r;
}

void base(char *d, char *nom) {        /* nom sans son extension */
    while (*nom && *nom != '.') *d++ = *nom++;
    *d = 0;
}

/* cc ou as sur le fichier u (un nom, sans chemin : le Terminal est déjà dans son dossier) */
int compile_ici(char *u, int tout) {
    char b[NMOT + 1], *p;
    int t[3], r;
    if ((r = fichier_op(4, u, t)) || t[2] & 0x10) { faute(u, r ? r : -2); return 1; }
    base(b, u);
    if (tout) {
        p = cat(tmp, "cc.imx -t 0xC000 -d 0xA000 -s IRX0.S ");
        cat(p, u);
        if ((r = lance_outil(tmp, "CC.IMX", 0))) return r;
        p = cat(tmp, "as.imx ");
        p = cat(p, b);
        p = cat(p, ".S ");
    } else {
        p = cat(tmp, "as.imx ");
        p = cat(p, u);
        p = cat(p, " ");
    }
    p = cat(p, b);
    cat(p, ".IRX");
    return lance_outil(tmp, "AS.IMX", 0);
}

/* ---- gif, play et run (rapport 09) : les programmes du moniteur en plein écran ---- */
/* Lance tmp ; le code que rendent ces programmes ne veut rien dire : 1 si leur bilan parle d'une erreur, sinon 0. */
int lance_media(char *prog) {
    char *p, *q, *e;
    if (strlen(tmp) > 75) { faute_txt(prog, "ligne trop longue"); return 2; }
    if (lance_outil(tmp, prog, 1) == -1 && !sortie[0]) return 127;
    for (p = sortie; *p; p++) {
        for (q = p, e = "erreur "; *e && *q == *e; q++) e++;
        if (!*e) return 1;
    }
    return 0;
}

/* Ajoute à tmp la 1re banque de SDRAM après la dernière place prise : GIF.IMX y met ses images (§4). */
void ajoute_banque(void) {
    char b[14];
    int p, t[5];
    for (p = 15; p > 0 && !info_place(p, b, t); p--) ;
    nombre(cat(tmp + strlen(tmp), " "), 80 + 16 * p, 0);
}

/* gif (quoi = 2) ou play (3) sur le fichier u du dossier courant ; sa marque dit le programme : .IMV est fait pour PLAY ou pour FILM */
int media_ici(char *u, int quoi) {
    char m[5], *prog;
    int t[3], r, i;
    if ((r = fichier_op(4, u, t)) || t[2] & 0x10) { faute(u, r ? r : -2); return 1; }
    if (!ouvrir(u)) { faute(u, -8); return 1; }
    for (i = 0; i < 4; i++) m[i] = lire();
    m[4] = 0;
    prog = 0;
    if (quoi == 2) { if (!strcmp(m, "IMA1")) prog = "GIF.IMX"; }
    else if (!strcmp(m, "IMV1")) prog = "PLAY.IMX";
    else if (!strcmp(m, "IMV2")) prog = "FILM.IMX";
    if (!prog) { faute_txt(u, quoi == 2 ? "ce n'est pas un GIF (.IMA)" : "ce n'est pas une vid\xE9o (.IMV)"); return 1; }
    cat(cat(cat(tmp, prog), " "), u);
    if (quoi == 2) ajoute_banque();
    return lance_media(prog);
}

int c_run(int n, char **a) {           /* run PROG[.IMX] [ARG...] */
    char *p;
    int i, gif;
    if (n < 2) { erreur_arg(a[0], 0); return 2; }
    p = tmp;
    majuscules(a[1]);
    gif = !strcmp(a[1], "GIF") || !strcmp(a[1], "GIF.IMX");
    if (gif && n > 3) n = 3;           /* sa banque, c'est ajoute_banque() qui la choisit : une autre écraserait des programmes */
    for (i = 1; i < n; i++) {
        if (p - tmp + strlen(a[i]) > 80) { faute_txt(a[0], "ligne trop longue"); return 2; }
        if (i > 1) p = cat(p, " ");
        p = cat(p, a[i]);
    }
    if (gif && n == 3) ajoute_banque();
    return lance_media(a[1]);
}

/* cc et as (§3.5, §6.5). « cc CHEMIN/NOM.C » : le Terminal va dans CHEMIN le temps des outils (CC.IMX n'accepte que des noms 8.3), puis revient ;
   NOM.S et NOM.IRX sont à côté de NOM.C. */
int compile(int n, char **a, int tout) {
    char u[NMOT + 1], d[NMOT + 1], v[NMOT + 1], *q, *p;
    int r, k;
    if (n < 2 || n > 2) { erreur_arg(a[0], n < 2 ? 3 : 1); return 2; }
    strcpy(u, a[1]);
    majuscules(u);
    for (q = p = u; *p; p++) if (*p == '/') q = p + 1;
    if (q == u) return tout > 1 ? media_ici(u, tout) : compile_ici(u, tout);
    k = q - u;                             /* le dossier : u jusqu'au dernier « / » (gardé tout seul : la racine) */
    memcpy(d, u, k);
    d[k > 1 ? k - 1 : k] = 0;
    dossier_courant(v, NMOT + 1);
    if ((r = changer_dossier(d))) { faute(d, r == -1 ? -12 : r); return 1; }
    r = tout > 1 ? media_ici(q, tout) : compile_ici(q, tout);
    changer_dossier(v);
    return r;
}

int c_cc(int n, char **a) { return compile(n, a, 1); }
int c_as(int n, char **a) { return compile(n, a, 0); }
int c_gif(int n, char **a) { return compile(n, a, 2); }      /* CHEMIN/NOM.IMA : comme cc, le Terminal va dans le dossier */
int c_play(int n, char **a) { return compile(n, a, 3); }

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

int lance_prog(void);
/* « aide » seul : la liste courte (§4.5). « aide CMD » : AIDE.IRX, qui lit AIDE.TXT. */
int c_aide(int n, char **a) {
    if (n > 1) return lance_prog();
    ecrit("fichiers   : ls cat rm cp mv wc head tail grep hexdump df\n");
    ecrit("dossiers   : cd pwd mkdir rmdir\n");
    ecrit("programmes : ps kill mem uptime version carte bureau heure\n");
    ecrit("             cc as edit ; NOM [ARG...] [&] lance NOM.IRX\n");
    ecrit("m\xE9dias     : gif play ; run PROG.IMX [ARG...]\n");
    ecrit("shell      : echo set unset sh exit efface aide ; NOM=valeur ; > >>\n");
    ecrit("aide CMD   : la syntaxe d'une commande\n");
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

void apres_ligne(void) {
    if (script_on) verifie_script();
    else invite();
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

int lance_prog(void) {
    char nom[NMOT + 6], chem[NMOT + 12], *s;
    int i, det, n, r;
    if (!trouve_prog(mot[0], nom, chem)) { faute_txt(mot[0], "commande inconnue"); return 127; }
    det = nmot > 1 && !strcmp(mot[nmot - 1], "&");
    n = nmot - det;
    s = tmp;
    *s = 0;
    for (i = 1; i < n; i++) {                 /* un mot vide ou à espaces reprend ses guillemets */
        if (i > 1) *s++ = ' ';
        for (r = 0; mot[i][r] && mot[i][r] != ' '; r++) ;
        if (mot[i][0] && !mot[i][r]) s = cat(s, mot[i]);
        else {
            *s++ = '"';
            s = cat(s, mot[i]);
            *s++ = '"';
        }
    }
    if (s - tmp > NARGS) { faute_txt(mot[0], "arguments trop longs (63 au plus)"); return 2; }
    if ((r = lancer_avec(chem, tmp, !det)) < 0) { faute_txt(nom, "pas de place"); return 1; }
    if (det) return 0;
    prog = r;
    strcpy(pnom, nom);
    arret = envoi = ncmd = 0;
    pendant = 1;
    maj_images();
    return 0;
}

void fin_prog(int code) {
    prog = -1;
    envoi = ncmd = 0;
    curseur(0);
    ligne_finie();
    fini(code);
    maj_images();
    apres_ligne();
}

/* À chaque IMAGE : la sortie du programme à l'écran, Échap, sa fin, ou sa fenêtre (qui le détache) */
void suivi(void) {
    char b[65], nm[16];
    int n, k, t[5], code;
    curseur(0);
    if (!arret && interrompu()) { terminer(prog, 1); arret = 1; }
    if (!arret && info_place(prog, nm, t) == 1 && t[0] > 0) {   /* il a ouvert une fenêtre : il continue seul, sa sortie n'est plus lue */
        detacher(prog);
        fin_prog(0);
        return;
    }
    for (k = 0; k < 8; k++) {
        n = lire_enfant(prog, b, 64);
        if (n <= 0) break;
        b[n] = 0;
        ecrit(b);
    }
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
    if (envoi) return;
    if (t == T_ENTREE) {
        curseur(0);
        cmd[ncmd++] = '\n';
        a_la_ligne();
        envoi = 1;
        dep = 0;
        curseur(1);
    } else if (t == T_ARRIERE) {
        if (ncmd && col) recule();
    } else if ((e->mods & 17) && (t | 32) == 'd') vers_enfant(prog, cmd, -1);
    else if (t >= 32 && t < 256 && t != 127 && ncmd < MAXC && col < NC - 1) tape(t);
}

/* ---- la table des commandes (§3.4, §4.6) : le mode dit comment la sortie est redirigée ---- */
enum { FLUX = 0, MEMOIRE = 1, SANS = 2 };
struct commande { char *nom; int (*fn)(int, char **); int mode; };
struct commande table[] = {
    { "efface", c_efface, FLUX }, { "aide", c_aide, FLUX }, { "echo", c_echo, FLUX },
    { "set", c_set, FLUX }, { "unset", c_unset, FLUX }, { "sh", c_sh, SANS }, { "exit", c_exit, FLUX },
    { "cc", c_cc, MEMOIRE }, { "as", c_as, MEMOIRE },
    { "gif", c_gif, MEMOIRE }, { "play", c_play, MEMOIRE }, { "run", c_run, MEMOIRE },
    { "ls", c_ls, FLUX }, { "cat", c_cat, FLUX }, { "rm", c_rm, MEMOIRE }, { "cd", c_cd, MEMOIRE }, { "pwd", c_pwd, FLUX },
    { 0, 0, 0 }
};

/* ---- une ligne ---- */
int lance_ligne(char *src) {
    int c, i, m;
    struct commande *t;
    pendant = 0;
    ligne_code = 0;
    if ((c = developpe(src, lex)) || (c = decoupe())) return fini(c);
    if (!nmot) return 1;
    for (i = 0; mot[0][i] && mot[0][i] != '='; i++) ;
    if (mot[0][i]) return fini(assigne());
    minuscules(mot[0]);
    for (t = table; t->nom && strcmp(t->nom, mot[0]); t++) ;
    m = t->nom ? t->mode : MEMOIRE;
    if (m == SANS && rmode) { faute_txt(mot[0], "pas de redirection"); return fini(2); }
    if (rmode && ouvre_redir(m == MEMOIRE)) return fini(1);
    c = t->nom ? t->fn(nmot, mot) : lance_prog();
    if (pendant) return 0;
    return fini(c);
}

/* Les deux routines qui copient entre ma banque de données (BANK0) et ma première banque en plus (bk = banque(0) = 1 + ma banque
   de données). Pendant qu'une banque en plus est dans BANK0, aucun accès à la pile ni aux variables : tout est dans les registres
   (R4 : le numéro de ma banque de données, en plus ou moins 1 ; R5 : l'adresse de BANK0 ; R7 : le mot). */
asm(".func _bk_ecrire\n"
    "  ADDI R6,R6,-3\n  SW R4,0(R6)\n  SW R5,1(R6)\n  SW R7,2(R6)\n"
    "  LI R4,_bk\n  LW R4,0(R4)\n  DEC R4\n  LI R5,0xF060\n  LI R7,0xA000\n  ADD R2,R2,R7\n  TST R3\n  BEQ bkef\n"
    "bkew: LW R7,0(R1)\n  INC R4\n  SW R4,0(R5)\n  SW R7,0(R2)\n  DEC R4\n  SW R4,0(R5)\n"
    "  INC R1\n  INC R2\n  DEC R3\n  BNE bkew\n"
    "bkef: LW R4,0(R6)\n  LW R5,1(R6)\n  LW R7,2(R6)\n  ADDI R6,R6,3\n  RET\n"
    ".func _bk_lire\n"
    "  ADDI R6,R6,-3\n  SW R4,0(R6)\n  SW R5,1(R6)\n  SW R7,2(R6)\n"
    "  LI R4,_bk\n  LW R4,0(R4)\n  DEC R4\n  LI R5,0xF060\n  LI R7,0xA000\n  ADD R2,R2,R7\n  TST R3\n  BEQ bklf\n"
    "bklw: INC R4\n  SW R4,0(R5)\n  LW R7,0(R2)\n  DEC R4\n  SW R4,0(R5)\n  SW R7,0(R1)\n"
    "  INC R1\n  INC R2\n  DEC R3\n  BNE bklw\n"
    "bklf: LW R4,0(R6)\n  LW R5,1(R6)\n  LW R7,2(R6)\n  ADDI R6,R6,3\n  RET\n");
