/* assembler.c : morceau, copie, couleur, symétrie (rapport 20), dans la banque 3.
   fond, et prof et ordre de la banque 4 (prof_de, ordre_de), servent de brouillon : l'affichage les refait. */

int nds, ndf, ndc;                 /* ce que les faces choisies utilisent : sommets, faces, coins */

int prof_de(int k) { return lis(b4, ZPROF + k); }
int ordre_de(int s) { return lis(b4, ZORDRE + s); }
int couleur_de(int k) { return lis(b4, ZFC + k); }
void prof_(int k, int v) { ecris_mot(b4, ZPROF + k, v); }

/* ---- les faces choisies : prof[k] = 1 ; leurs sommets : fond[s] = 1 ---- */
int choisies(void) {
    int i, k;
    nds = ndf = ndc = 0;
    for (i = 0; i < NSMAX; i++) fond[i] = 0;
    for (k = 0; k < nf; k++) {
        prof_(k, i = face_choisie(k));
        if (!i) continue;
        ndf++;
        for (i = FD[k]; i < FD[k + 1]; i++) { ndc++; if (!fond[C[i]]) { fond[C[i]] = 1; nds++; } }
    }
    if (!ndf) dit("choisis d'abord une face");
    return ndf;
}

void morceau(void) {               /* L : de face en face, jusqu'à ce que plus rien ne change */
    int i, k, n, ch;
    if (!nsel) { dit("choisis d'abord quelque chose"); return; }
    do {
        ch = 0;
        for (k = 0; k < nf; k++) {
            for (n = 0, i = FD[k]; i < FD[k + 1]; i++) n += sel[C[i]];
            if (!n || n == FD[k + 1] - FD[k]) continue;
            for (i = FD[k]; i < FD[k + 1]; i++) sel[C[i]] = 1;
            ch = 1;
        }
    } while (ch);
    compte();
}

void duplique(void) {                 /* Ctrl+D : à + 10 mm sur X */
    int i, k, n, *p;
    if (!choisies()) return;
    for (i = 0; i < ns; i++) if (fond[i] && S[i * 3] > BORNE - 100) { dit("au-del\xE0 de 999,9 mm"); return; }
    if (!tient(nds, ndf, ndc)) return;
    commence();
    n = ns;
    for (i = 0; i < n; i++) {
        if (!fond[i]) continue;
        fond[i] = ns;              /* le numéro de sa copie */
        p = S + i * 3;
        sommet_neuf(p[0] + 100, p[1], p[2]);
    }
    n = nf;
    for (k = 0; k < n; k++) {
        if (!prof_de(k)) continue;
        for (i = FD[k]; i < FD[k + 1]; i++) coin(fond[C[i]]);
        clot(couleur_de(k));
    }
    finit();
}

/* ---- couleur ---- */
const char palette[76] = "Couleur   1 vert   2 gris   3 rouge   4 bleu   5 jaune   6 orange   7 peau";
void colore(int c) {               /* puis plus rien n'est choisi : une face choisie est orange, on ne verrait pas sa couleur */
    int i, k, ch;
    ch = 0;
    for (k = 0; k < nf; k++) {
        prof_(k, i = face_choisie(k));
        if (i) ch |= couleur_de(k) != c;
    }
    if (ch) {
        empile();
        for (k = 0; k < nf; k++) if (prof_de(k)) ecris_mot(b4, ZFC + k, c);
        traits(1);
    }
    for (i = 0; i < NSMAX; i++) sel[i] = 0;
    mode = 0;
    compte();
}
void clic_couleur(int x) {         /* sur un nom, ou sur le carré qui le précède : deux caractères avant son chiffre */
    int i, c;
    x = x - 8 >> 3;
    if (x > 74) return;
    for (i = c = 0; i <= x + 2 && palette[i]; i++) if (palette[i] >= '1' && palette[i] <= '7') c = palette[i] - '0';
    if (c) colore(c - 1);
}
void dessine_couleurs(void) {       /* le bandeau de T */
    int i;
    cat(lig, palette);
    bandeau(lig, refus ? erreur : "1 \xE0 7, ou clic sur un nom     \xC9chap : abandonner");
    for (i = 0; palette[i]; i++)
        if (palette[i] >= '1' && palette[i] <= '7') rect(f, i * 8 - 8, YB + 4, 12, 12, ramp[(palette[i] - '1') * 32 + 24]);
}

/* ---- symétrie : le miroir est le zéro de l'axe a ---- */
int prolonge(int k, int a) {       /* la face et son reflet n'en font qu'une : le rang du premier coin de l'arête du miroir ; -1 : non */
    int i, n, m, r, *c;
    c = C + FD[k];
    n = FD[k + 1] - FD[k];
    if (n > 33 || lis(b4, ZFN + k * 3 + a)) return -1;
    r = -1;
    for (i = m = 0; i < n; i++) {
        if (S[c[i] * 3 + a]) continue;
        m++;
        if (!S[c[i + 1 < n ? i + 1 : 0] * 3 + a]) r = i;
    }
    return m == 2 ? r : -1;
}
void symetrie(int a) {
    int i, j, k, n, m, d, u, v, *c, *p, *q;
    choisies();
    for (i = m = 0; i < ns; i++) {
        if (!fond[i]) continue;
        d = S[i * 3 + a];
        if (d) m |= d < 0 ? 1 : 2; else nds--;
    }
    if (m == 3) { dit("la s\xE9lection traverse le miroir"); return; }
    if (!m) { dit("tout est dans le miroir"); return; }
    for (k = 0; k < nf; k++) {     /* prof : 1, à refléter ; 2, une cloison, à enlever ; 3 + r, à prolonger */
        if (!prof_de(k)) continue;
        for (i = FD[k]; i < FD[k + 1] && !S[C[i] * 3 + a]; i++) ;
        if (i == FD[k + 1]) { prof_(k, 2); ndf--; ndc -= FD[k + 1] - FD[k]; }
        else { i = prolonge(k, a); prof_(k, i < 0 ? 1 : 3 + i); }
    }
    if (!tient(nds, ndf, ndc)) return;
    commence();
    n = ns;
    for (i = 0; i < n; i++) {      /* fond : le numéro du reflet ; lui-même sur le miroir ; -1 : ne bouge pas, et reste même s'il ne sert à rien */
        if (!fond[i]) { fond[i] = -1; continue; }
        sel[i] = 1;
        fond[i] = i;
        p = S + i * 3;
        if (!p[a]) continue;
        fond[i] = ns;
        sommet_neuf(a == 0 ? -p[0] : p[0], a == 1 ? -p[1] : p[1], a == 2 ? -p[2] : p[2]);
    }
    /* Les faces se récrivent dans tampon : celles d'origine, avec leur reflet s'il les prolonge ; puis les autres reflets. n <= k : ce qui
       reste à lire de FD, FC et prof n'est pas encore récrit. */
    c = C;
    for (j = n = k = 0; k < nf; k++) {
        i = FD[k + 1] - (c - C);   /* ses coins */
        d = prof_de(k);
        if (d != 2) {
            if (d < 3) for (m = 0; m < i; m++) tampon[j++] = c[m];
            else {                 /* de la fin de l'arête du miroir à son début, puis le reflet du reste, à l'envers */
                for (m = 0; m < i; m++) { v = d - 2 + m; tampon[j++] = c[v < i ? v : v - i]; }
                for (m = i - 2; m > 0; m--) { v = d - 2 + m; tampon[j++] = fond[c[v < i ? v : v - i]]; }
            }
            prof_(n, d);
            ecris_mot(b4, ZFC + n++, couleur_de(k));
            FD[n] = j;
        }
        c += i;
    }
    for (k = 0, m = n; k < m; k++) {
        if (prof_de(k) != 1) continue;
        for (i = FD[k + 1] - 1; i >= FD[k]; i--) tampon[j++] = fond[tampon[i]];
        ecris_mot(b4, ZFC + n++, couleur_de(k));
        FD[n] = j;
    }
    nf = n;
    /* Les sommets du miroir au milieu d'une ligne droite, partout où ils servent : ordre = 1 ; 2 : ils restent */
    for (i = 0; i < NSMAX; i++) ecris_mot(b4, ZORDRE + i, 0);
    for (k = 0; k < nf; k++)
        for (i = FD[k]; i < FD[k + 1]; i++) {
            v = tampon[i];
            u = tampon[i > FD[k] ? i - 1 : FD[k + 1] - 1];
            p = S + v * 3;
            if (p[a]) continue;
            q = S + u * 3;
            c = S + tampon[i + 1 < FD[k + 1] ? i + 1 : FD[k]] * 3;
            for (d = m = 0; m < 3; m++) if (m == a ? !q[a] || q[a] != -c[a] : q[m] != p[m] || c[m] != p[m]) d = 1;
            ecris_mot(b4, ZORDRE + v, ordre_de(v) | 1 + d);
        }
    for (i = j = k = 0; k < nf; k++) {
        for (d = FD[k + 1]; i < d; i++) if (ordre_de(tampon[i]) != 1) C[j++] = tampon[i];
        FD[k + 1] = j;
    }
    nc = j;
    tasse(0);
    finit();
}
