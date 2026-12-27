/* placer.c : insérer un fichier, tourner, agrandir (rapport 21), dans la banque 3. */

int ax;                            /* tourner : l'axe, 0 à 2 ; agrandir : 3, les trois ensemble */

/* ---- R et S : la sélection, autour de son centre ---- */
/* Les nouvelles cotes vont dans tampon ; l'objet ne change que si toutes conviennent. c : le double du centre ; d : le double de l'écart
   d'un sommet au centre. Tout se calcule donc sur des entiers exacts, et une seule division arrondit. */
int essaie(int i, int v) { tampon[i] = v; return abs(v) > BORNE; }
void change(int v) {               /* v : l'angle ou le pourcentage, en dixièmes */
    int i, j, u, w, q, co, si, h, g, k, c[3], *p, dehors, bouge;
    for (j = 0; j < 3; j++) c[j] = smin[j] + smax[j];
    u = ax < 2 ? ax + 1 : 0;       /* l'axe u tourne vers l'axe w */
    w = u < 2 ? u + 1 : 0;
    dehors = q = 0;
    if (mode == TOURNER) {
        q = v % 900 ? 4 : v / 900 & 3;             /* des quarts de tour ; 4 : un autre angle */
        ach = v % 3600; acl = 0;
        i = divise(3600);          /* 65 536 pas par tour */
        si = sin16(i);
        co = sin16(i + 0x4000);
        /* Quart de tour : la demi-somme et la demi-différence des centres. Si elles tombent entre deux dixièmes, on monte ou on descend
           selon l'axe où est le demi : quatre quarts de tour ramènent alors au départ. */
        h = (c[u] >> 1) + (c[w] >> 1) + (c[u] & 1);
        g = (c[w] >> 1) - (c[u] >> 1);
        k = (c[u] & 1) - (c[w] & 1);
    }
    for (i = 0; i < ns * 3; i += 3) {
        p = S + i;
        for (j = 0; j < 3; j++) tampon[i + j] = p[j];
        if (!sel[i / 3]) continue;
        if (mode == TAILLE) {
            for (j = 0; j < 3; j++) {
                if (ax < 3 && j != ax) continue;
                acl = ach = 0;
                ajoute(c[j], 1000);
                ajoute(p[j] * 2 - c[j], v);
                if (abs(ach) >= 0x3E0) dehors = 1;     /* le quotient ne tiendrait pas dans un mot */
                else dehors |= essaie(i + j, divise(2000));
            }
        } else if (q == 1) dehors |= essaie(i + u, h - p[w]) | essaie(i + w, g + p[u]);
        else if (q == 2) dehors |= essaie(i + u, c[u] - p[u]) | essaie(i + w, c[w] - p[w]);
        else if (q == 3) dehors |= essaie(i + u, k - g + p[w]) | essaie(i + w, h - p[u]);
        else if (q == 4) {
            dehors |= essaie(i + u, tourne_un(c[u], p[u] * 2 - c[u], co, c[w] - p[w] * 2, si));
            dehors |= essaie(i + w, tourne_un(c[w], p[u] * 2 - c[u], si, p[w] * 2 - c[w], co));
        }
    }
    if (dehors) { dit("au-del\xE0 de 999,9 mm"); return; }
    for (bouge = i = 0; i < ns * 3; i++) if (tampon[i] != S[i]) bouge = 1;
    for (k = 0; k < nf; k++)       /* une arête dont les deux bouts se rejoignent */
        for (i = FD[k]; i < FD[k + 1]; i++) {
            u = C[i] * 3;
            w = C[i + 1 < FD[k + 1] ? i + 1 : FD[k]] * 3;
            for (j = q = h = 0; j < 3; j++) { q |= tampon[u + j] != tampon[w + j]; h |= S[u + j] != S[w + j]; }
            if (h && !q) { dit("trop petit : des coins se confondent"); return; }
        }
    mode = 0;
    if (!bouge) return;
    ancre();
    empile();
    for (i = 0; i < ns * 3; i++) S[i] = tampon[i];
    refaire(1);
}
int tourne_un(int c, int a, int x, int b, int y) {     /* (c + (a·x + b·y) / 16 384) / 2, au plus proche */
    acl = 16384;
    ach = 0;
    ajoute(c, 16384);
    ajoute(a, x);
    ajoute(b, y);
    return ach << 1 | acl >> 15;
}
void touche_place(int t) {         /* une touche pendant R ou S */
    int v;
    if (t == T_ECHAP) { mode = nsais = 0; return; }
    if (t >= 'a' && t <= 'z') t -= 32;
    if (t >= 'X' && t <= 'Z') { t -= 'X'; ax = mode == TAILLE && ax == t ? 3 : t; return; }
    if (tape(t, mode == TOURNER, 0) || t != T_ENTREE) return;
    if (!nsais && mode == TAILLE) { mode = 0; return; }    /* les 100 % affichés */
    if (!nsais || sais[nsais - 1] == '-') return;
    v = tapee(0);
    if (mode == TOURNER ? abs(v) > 3600 : !v) dit(mode == TOURNER ? "de -360 \xE0 360 degr\xE9s" : "de 0,1 \xE0 999,9 %");
    else change(v);
}
void dessine_place(void) {
    char *d;
    int i;
    d = cat(lig, mode == TOURNER ? "Tourner" : "Taille");
    if (ax < 3) { d = cat(d, "   axe "); *d++ = 'X' + ax; }
    d = cat(d, mode == TOURNER ? "   angle " : "   ");
    for (i = 0; i < nsais; i++) *d++ = sais[i];
    if (!nsais && mode == TAILLE) d = cat(d, "100");
    cat(d, mode == TOURNER ? "_ \xB0" : "_ %");
    bandeau(lig, refus ? erreur : mode == TOURNER ? "X, Y, Z : l'axe   angle en degr\xE9s, puis Entr\xE9e   \xC9chap : abandonner" :
            "X, Y, Z : cet axe seulement   pourcentage, puis Entr\xE9e   \xC9chap : abandonner");
}

/* ---- I : la liste, puis le fichier à la suite de l'objet ---- */
int ouvre_place(int t) {           /* la touche ouvre-t-elle R, S ou I ? */
    if (t >= 'a' && t <= 'z') t -= 32;
    if (liste || t != 'R' && t != 'S' && t != 'I') return 0;
    tourne = nsais = refus = 0;
    axe = -1;
    if (t == 'I') { mes[0] = 0; montre_liste(); liste = INSERER; }
    else if (!nsel) dit("choisis d'abord quelque chose");
    else { mode = t == 'R' ? TOURNER : TAILLE; ax = t == 'R' ? 2 : 3; }
    redessine();
    return 1;
}
void insere(void) {                /* le fichier voulu */
    int s, k, c, p, i, bon;
    s = ns; k = nf; c = nc; p = perte;
    ancre();
    bon = lit_objet(voulu, 1);
    perte = p;                     /* ce fichier-là n'est pas celui qu'on enregistrera */
    if (bon) {                     /* l'état d'avant : les mêmes tableaux, moins longs */
        i = ns; bon = nf; p = nc;
        ns = s; nf = k; nc = c;
        empile();
        ns = i; nf = bon; nc = p;
        for (i = 0; i < NSMAX; i++) sel[i] = i >= s && i < ns;
        liste = 0;
    } else { ns = s; nf = k; nc = c; }
    refaire(2);                    /* avant la liste : les deux se servent de tampon */
    if (!bon) { plainte(voulu); liste = INSERER; }
    else if (!c) depart();
}
