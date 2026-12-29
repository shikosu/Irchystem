/* outils.c : cc, as, gif, play et run (rapports 08 §3.5 et 09). En banque de code 2 (rapport 16) : inclus par banque2.c. */

/* outil(l), ou plein(l) si gd ; sa sortie : à l'écran, ou ajoutée à la sortie gardée en mémoire ; rend son code */
int lance_outil(char *l, char *prog, int gd) {
    int r, n;
    r = gd ? plein(l, sortie, NSORTIE) : outil(l, sortie, NSORTIE);
    sortie[NSORTIE - 1] = 0;
    if (r == -1 && !sortie[0]) { faute(prog, -1); return -1; }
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
        for (q = p, e = "erreur"; *e && *q == *e; q++) e++;    /* « erreur 200A » du programme, « erreur, pas prevu… » du noyau */
        if (!*e) return 1;
    }
    return 0;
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
    if (quoi == 2) { if (!strcmp(m, "IMA1") || !strcmp(m, "IMA2")) prog = "GIF.IMX"; }
    else if (!strcmp(m, "IMV1")) prog = "PLAY.IMX";
    else if (!strcmp(m, "IMV2")) prog = "FILM.IMX";
    else if (!strcmp(m, "IMV3")) { faute_txt(u, "en fen\xEAtre : medias NOM &"); return 1; }    /* pas de plein écran (rapport 39 §3) */
    if (!prog) { faute_txt(u, quoi == 2 ? "ce n'est pas un GIF (.IMA)" : "ce n'est pas une vid\xE9o (.IMV)"); return 1; }
    cat(cat(cat(tmp, prog), " "), u);
    return lance_media(prog);
}

int c_run(int n, char **a) {           /* run PROG[.IMX] [ARG...] */
    char *p;
    int i;
    if (n < 2) { erreur_arg(a[0], 0); return 2; }
    p = tmp;
    majuscules(a[1]);
    for (i = 1; i < n; i++) {
        if (p - tmp + strlen(a[i]) > 80) { faute_txt(a[0], "ligne trop longue"); return 2; }
        if (i > 1) p = cat(p, " ");
        p = cat(p, a[i]);
    }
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
