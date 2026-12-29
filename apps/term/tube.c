/* tube.c : les tubes et more (rapport 31 §4). Banque de code 1 : inclus par terminal.c après shell.c.
   « a | b » : a finit avant que b commence. Sa sortie est gardée en SDRAM, 16 000 caractères au plus, dans l'un des deux tampons (deux banques
   chacun : banque(6) et (7), banque(8) et (9)) ; b lit l'un pendant qu'il écrit dans l'autre, et ainsi de suite (moteur.c les échange). */

/* Jusqu'à n caractères de l'entrée, à partir de off : rend leur nombre (0 : la fin) */
int tube_lit(char *d, int off, int n) {
    int m, b;
    if (n > tb_nl - off) n = tb_nl - off;
    if (n <= 0) return 0;
    m = 8192 - off % 8192;
    if (n > m) n = m;
    b = bk;
    bk = banque(B_TUBE + 2 * tb_k + off / 8192);
    bk_lire(d, off % 8192, n);
    bk = b;
    return n;
}

/* « cat » sans nom de fichier : l'entrée, telle quelle */
int cat_tube(void) {
    char b[65];
    int p, n;
    for (p = 0; (n = tube_lit(b, p, 64)); p += n) {
        b[n] = 0;
        ecrit(b);
        if (interrompu()) { faute_txt("cat", "arr\xEAt\xE9"); return 130; }
    }
    return 0;
}

/* ---- more ----
   Le fichier ne peut pas rester ouvert d'un tour à l'autre : à chaque page on le rouvre et on saute ce qui a été montré. */
int mo_tube;                       /* 1 : l'entrée ; 0 : le fichier mo_nom */
char mo_nom[NMOT + 1];
unsigned mo_h, mo_l;               /* caractères déjà montrés */
int mo_vu;                         /* le caractère suivant, déjà lu ; -2 : pas encore */

int mo_car(void) {                 /* le caractère suivant, sans le prendre ; -1 : la fin */
    char c;
    if (mo_vu != -2) return mo_vu;
    if (mo_tube) mo_vu = tube_lit(&c, mo_l, 1) ? c : -1;
    else mo_vu = lire();
    return mo_vu;
}

void mo_pris(void) {
    mo_vu = -2;
    if (!++mo_l) mo_h++;
}

/* nl lignes de l'écran : 1 s'il en reste, 0 à la fin, -1 si le fichier ne s'ouvre pas */
int mo_page(int nl) {
    char b[NC + 2];
    unsigned h, l;
    int k, c;
    mo_vu = -2;
    if (!mo_tube) {
        if (!ouvrir(mo_nom)) { faute(mo_nom, -8); return -1; }
        h = mo_h;
        for (l = mo_l; h | l; l--) {
            lire();
            if (!l) h--;
        }
    }
    while (nl--) {
        if (mo_car() < 0) return 0;
        for (k = 0; (c = mo_car()) >= 0; mo_pris()) {
            if (c == '\n') { mo_pris(); break; }
            if (!c || c == '\r') continue;
            if (k == NC) break;            /* une ligne de plus de 73 colonnes continue dessous */
            b[k++] = c;
        }
        b[k++] = '\n';
        b[k] = 0;
        ecrit(b);
    }
    return mo_car() >= 0;
}

int c_more(int n, char **a) {
    int t[3], r;
    if (n > 2) { erreur_arg(a[0], 1); return 2; }
    mo_tube = n < 2;
    if (mo_tube && !tb_in) { erreur_arg(a[0], 3); return 2; }
    mo_h = mo_l = 0;
    if (!mo_tube) {
        strcpy(mo_nom, a[1]);
        majuscules(mo_nom);
        if ((r = fichier_op(4, mo_nom, t)) || t[2] & 0x10) { faute(mo_nom, r ? r : -2); return 1; }
    }
    if (mode_ecr != ECRAN) {       /* redirigé ou dans un tube : comme cat */
        while ((r = mo_page(1)) > 0) ;
        return r < 0;
    }
    if ((r = mo_page(NL - 1)) <= 0) return r < 0;
    more_on = pendant = 1;
    ecran_ecrit("-- suite --");
    maj_images();
    return 0;
}

void efface_ligne(void) {          /* « -- suite -- » s'en va */
    rect(f, XM, 2 + 16 * lig, L - XM, 16, BLANC);
    col = 0;
}

void touche_more(int t) {
    int r;
    if (t != ' ' && t != T_ENTREE && (t | 32) != 'q' && t != T_ECHAP) return;
    efface_ligne();
    r = 0;
    if (t == T_ECHAP) echap_prise();
    else if (t == ' ' || t == T_ENTREE) r = mo_page(t == ' ' ? NL - 1 : 1);
    if (r > 0) { ecran_ecrit("-- suite --"); return; }
    more_on = 0;
    fini(r < 0);
    maj_images();
    apres(ligne_code, 1);
}
