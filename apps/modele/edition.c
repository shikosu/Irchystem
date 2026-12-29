/* edition.c : choisir et déplacer (rapport 15). La sélection est un ensemble de sommets ; arêtes et faces choisies s'en déduisent. */

const int grilles[5] = { 1, 5, 10, 50, 100 }, couls[4] = { 0xF800, 0x0560, 0x001F, 0xE600 };

/* ---- la sélection ---- */
void compte(void) {                /* nsel, smin, smax ; la sélection a changé, ou bougé */
    int i, j, v, *p;
    nsel = 0;
    for (j = 0; j < 3; j++) { smin[j] = BORNE; smax[j] = -BORNE; }
    p = S;
    for (i = 0; i < ns; i++, p += 3) {
        if (!sel[i]) continue;
        nsel++;
        for (j = 0; j < 3; j++) { v = p[j]; if (v < smin[j]) smin[j] = v; if (v > smax[j]) smax[j] = v; }
    }
    redessine();
}
void change_choix(int *c, int n, int ajoute_) {   /* ces n sommets : seuls, ou ajoutés (enlevés s'ils y étaient tous) */
    int i, v;
    v = 1;
    if (ajoute_) {
        for (i = 0; i < n && sel[c[i]]; i++) ;
        v = i < n;
    } else for (i = 0; i < NSMAX; i++) sel[i] = 0;
    for (i = 0; i < n; i++) sel[c[i]] = v;
    axe = -1;
    nsais = 0;
    compte();
}
/* ---- les flèches ---- */
void fleches(void) {               /* gx, gy, fx, fy, fl */
    int i, v[3], x, y;
    for (i = 0; i < 3; i++) v[i] = (smin[i] + smax[i] - bm[i]) << dec >> 1;
    v[2] = -v[2];
    point(v, &gx, &gy);
    for (i = 0; i < 4; i++) {
        if (i < 3) { v[0] = v[1] = v[2] = 0; v[i] = i == 2 ? -16384 : 16384; }
        else for (x = 0; x < 3; x++) v[x] = dir[x];
        x = muldiv(prod3(m, v), 60, 16384);
        y = -muldiv(prod3(m + 3, v), 60, 16384);
        fx[i] = x; fy[i] = y;
        acl = ach = 0;
        ajoute(x, x); ajoute(y, y);
        fl[i] = gx < 0 || gx >= L || gy < 0 || gy >= YB ? 0 : racine();
    }
}
int active(int i) { return mode ? mode == EXTRUDE && i == 3 : i < 3; }      /* cette flèche se montre-t-elle ? */
void marques(void) {               /* les sommets choisis, puis les flèches */
    int i, x, y, t;
    for (i = 0; i < ns; i++) {
        if (!sel[i]) continue;
        sommet_ecran(i, &x, &y);
        if (x >= 2 && x < L - 2 && y >= 2 && y < YB) rect(f, x - 2, y - 2, 5, 5, CHOISI);
    }
    fleches();
    for (i = 0; i < 4; i++) {
        if (fl[i] < 15 || !active(i)) continue;
        x = gx + fx[i]; y = gy + fy[i];
        ligne(f, gx, gy, x, y, couls[i]);
        if (abs(fx[i]) > abs(fy[i])) ligne(f, gx, gy + 1, x, y + 1, couls[i]);
        else ligne(f, gx + 1, gy, x + 1, y, couls[i]);
        t = axe == i ? 5 : 3;
        if (x >= t && x < L - t && y >= t) rect(f, x - t, y - t, t * 2 + 1, t * 2 + 1, couls[i]);
    }
}

/* ---- annuler : 35 niveaux au plus (rapport 28 §4) ----
   Les états se suivent en rond dans banque(4) à banque(13), chacun de sa vraie taille. Une adresse compte des paires de mots : 40 960 en
   tout. debut_de(n) : celle de l'état n, dans la banque des traits (ZDEB). Un état : ns, nf, nc, puis S, C, FD avec les couleurs. */
enum { TOUR = 40960, CASES = NIVEAUX + 2 };       /* 36 états, et le début du suivant */
unsigned ou;                       /* où lire ou écrire la suite */
int demi;                          /* le mot dans la paire */
unsigned debut_de(int n) { return lis(b5, ZDEB + n % CASES); }
void bloc(int *p, int n, int ecrit) {
    int a, k;
    while (n) {
        a = (ou & 4095) * 2 + demi;
        k = 8192 - a;
        if (k > n) k = n;
        if (ecrit) ecrire_banque(banque(4 + (ou >> 12)), a, p, k);
        else lire_banque(banque(4 + (ou >> 12)), a, p, k);
        p += k;
        n -= k;
        a += k;
        ou = (ou & 0xF000) + (a >> 1);
        demi = a & 1;
        if (ou >= TOUR) ou -= TOUR;
    }
}
void etat_banque(int n, int ecrit) {
    int k, t[3];
    unsigned v;
    ou = debut_de(n);
    demi = 0;
    if (ecrit) {
        t[0] = ns; t[1] = nf; t[2] = nc;
        for (k = 0; k < nf; k++) FD[k] = FD[k] << 3 | lis(b4, ZFC + k);        /* la couleur avec le premier coin */
        for (; bas < n; bas++) {   /* la place : les plus vieux états s'en vont */
            v = debut_de(bas) - ou;
            if (debut_de(bas) < ou) v += TOUR;
            if (v >= ns * 3 + nc + nf + 4 >> 1) break;
        }
    }
    bloc(t, 3, ecrit);
    if (!ecrit) { ns = t[0]; nf = t[1]; nc = t[2]; }
    bloc(S, ns * 3, ecrit);
    bloc(C, nc, ecrit);
    bloc(FD, nf, ecrit);
    for (k = 0; k < nf; k++) {
        if (!ecrit) ecris_mot(b4, ZFC + k, FD[k] & 7);
        FD[k] >>= 3;
    }
    FD[nf] = nc;
    if (ecrit) ecris_mot(b5, ZDEB + (n + 1) % CASES, demi ? ou + 1 < TOUR ? ou + 1 : 0 : ou);
}
void empile(void) {                /* avant un changement : garde l'état présent, un niveau de plus */
    haut0 = haut;
    enreg0 = enreg;
    if (enreg > pos) enreg = -1;   /* l'état enregistré était dans la suite qu'on abandonne */
    etat_banque(pos, 1);
    haut = ++pos;
    if (pos - bas > NIVEAUX) bas = pos - NIVEAUX;
}
void depile(void) { etat_banque(--pos, 0); haut = haut0; enreg = enreg0; }     /* le changement n'a pas lieu */

/* ---- la vue suit l'objet : ce qui ne bouge pas reste à sa place à l'écran ---- */
void ancre(void) {
    int i;
    angle();
    for (i = 0; i < 3; i++) abm[i] = bm[i];
    adec = dec; arayon = rayon; ap = p4; adx = dx; ady = dy; atz = tz; afoc = foc;
}
int glisse(int *v, int l, int s) { /* le milieu de la boîte a bougé de v / 2 >> s : combien de pixels */
    int q;
    q = muldiv(prod3(m + l, v), p4, rayon);
    for (; s; s--) q = borne(q, 8000) * 2;
    return q + 4 >> 3;
}
void recadre(void) {
    int v[3], i, s;
    p4 = muldiv(ap, rayon, arayon);
    for (i = dec; i < adec; i++) p4 = p4 > PMAX / 2 ? PMAX : p4 * 2;
    for (i = adec; i < dec; i++) p4 >>= 1;
    if (p4 > PMAX) p4 = PMAX;
    if (p4 < 20) p4 = 20;
    for (i = 0; i < 3; i++) v[i] = bm[i] - abm[i];
    v[2] = -v[2];
    for (s = dec; s && abs(v[0]) < 0x2000 && abs(v[1]) < 0x2000 && abs(v[2]) < 0x2000; s--) { v[0] <<= 1; v[1] <<= 1; v[2] <<= 1; }
    dx = borne(adx + glisse(v, 0, s), PANMAX);
    dy = borne(ady - glisse(v, 3, s), PANMAX);
}
void refaire(int tout) {           /* 0 : les sommets choisis ont bougé ; 1 : tout a pu bouger ; 2 : les faces ne sont plus les mêmes */
    if (tout == 2) compte_aretes();
    prepare_faces(tout);           /* avant boite() : fond et tampon y servent encore aux traits */
    boite();
    recadre();
    compte();
}

/* ---- déplacer ---- */
void deplace(int t) {              /* la sélection à t (1/10 de mm) de son départ, sur l'axe actif */
    int i;
    if (t == fait) return;
    if (axe == 3) { if (!extrude(t)) geste = 0; return; }
    if (!pousse) {
        empile();
        pousse = 1;
    }
    for (i = 0; i < ns; i++) if (sel[i]) S[i * 3 + axe] += t - fait;
    fait = t;
    refaire(0);
}
void fin_tirage(void) {
    if (pousse && !fait) { pos--; haut = haut0; enreg = enreg0; }
    if (axe == 3 && fait) { mode = 0; axe = -1; }  /* à zéro, l'outil reste ouvert */
    pousse = fait = 0;
    redessine();
}
void tire(int x, int y) {          /* le pointeur est à (x, y) de l'appui */
    int ux, uy, l, r, e, g, a, b, v[3];
    v[0] = v[1] = v[2] = 0;
    if (axe == 3) for (e = 0; e < 3; e++) v[e] = dir[e];
    else v[axe] = axe == 2 ? -16384 : 16384;
    ux = prod3(m, v) >> 6; uy = -prod3(m + 3, v) >> 6;     /* l'axe à l'écran, 256 s'il est dans son plan */
    acl = ach = 0;
    ajoute(ux, ux); ajoute(uy, uy);
    l = racine();
    acl = ach = 0;
    ajoute(x * 4, ux); ajoute(y * 4, uy);
    r = muldiv(divise(l), 256, l);                 /* le long de l'axe, en quarts de pixel */
    for (e = -adec - 2; atz >> e + adec + 2 > 1; e++) ;            /* r · 2^e / afoc : en 1/10 de mm */
    if (e < 0) r = muldiv(r, 1, afoc << -e);
    else r = mulh(abs(r), 1 << e) >= afoc >> 1 ? r < 0 ? -20000 : 20000 : muldiv(r, 1 << e, afoc);
    g = grilles[grille];
    r = borne(r, 20000);
    r = (r < 0 ? r - (g >> 1) : r + (g >> 1)) / g * g;
    a = axe == 3 ? 0 : -BORNE - smin[axe] + fait;  /* smin et smax ont déjà bougé de fait */
    b = axe == 3 ? 0 : BORNE - smax[axe] + fait;
    if (axe == 3) { a = tmin; b = tmax; }
    deplace(r < a ? a : r > b ? b : r);
}
void appui(int x, int y, int maj) {
    int i;
    angle();
    refus = 0;
    if (nsel) {
        fleches();
        for (i = 0; i < 4; i++)
            if (active(i) && fl[i] >= 15 && segment(x, y, gx, gy, fx[i], fy[i]) <= 5 && le_long >= 10 && trop <= 8) {
                axe = i;
                geste = TIRER;
                nsais = fait = pousse = 0;
                ancre();
                redessine();
                return;
            }
    }
    if (!mode) choisit_ici(x, y, maj);
}
void valeur(void) {                /* Entrée : la valeur tapée */
    int v;
    v = tapee(0);
    if (smin[axe] + v < -BORNE || smax[axe] + v > BORNE) { dit("au-del\xE0 de 999,9 mm"); return; }
    ancre();
    pousse = fait = 0;
    deplace(v);
    pousse = fait = 0;
}
int touche_edition(int t, int mods) {   /* 1 : la touche est pour l'édition */
    int i, k, e;
    if (geste == TIRER) {
        if (t == T_ECHAP) { deplace(0); fin_tirage(); geste = mode = 0; if (axe == 3) axe = -1; }
        return 1;
    }
    if (refus) { refus = 0; redessine(); }
    if (mode) {
        if (mods & 0x11) ;         /* Ctrl + une lettre n'en écrit pas une */
        else if (mode < NOMMER) touche_outil(t);
        else touche_garde(t);
        return 1;
    }
    if (mods & 0x11) {             /* Ctrl */
        t |= 32;
        if (t == 's') { garde(mods & MAJ); return 1; }
        if (t == 'd') { duplique(); return 1; }
        k = pos;
        if (t == 'z' && pos > bas) { etat_banque(pos, 1); k--; }
        if (t == 'y' && pos < haut) k++;
        if (k != pos) {
            ancre();
            pos = k;
            i = ns; e = nf; k = nc;
            etat_banque(pos, 0);
            if (i != ns || e != nf || k != nc) {
                for (i = 0; i < NSMAX; i++) sel[i] = 0;
                axe = -1;
                nsais = 0;
            }
            refaire(2);            /* mêmes nombres ne veut pas dire mêmes faces : une demi-boîte au miroir */
        }
        return 1;
    }
    if (t == 'a' || t == 'A') {
        k = nsel < ns;
        for (i = 0; i < ns; i++) sel[i] = k;
        axe = -1;
        compte();
        return 1;
    }
    if (t == 'g' || t == 'G') { grille = grille < 4 ? grille + 1 : 0; redessine(); return 1; }
    if (t == T_ECHAP) {
        if (geste) geste = 0;
        else if (nsais) nsais = 0;
        else if (axe >= 0) axe = -1;
        else change_choix(sel, 0, 0);
        redessine();
        return 1;
    }
    if (axe < 0) return 0;
    if (t == T_ENTREE) { if (nsais && sais[nsais - 1] != '-') valeur(); }
    else if (!tape(t, 1, 0)) return 0;
    redessine();
    return 1;
}

/* ---- le bandeau ---- */
char *mm(char *d, int v) {         /* 1/10 de mm : -12,5 */
    if (v < 0) { *d++ = '-'; v = -v; }
    d = nombre(d, v / 10);
    *d++ = ',';
    return nombre(d, v % 10);
}
void infos_choix(void) {
    char *d;
    int i;
    d = nombre(lig, nsel);
    d = cat(d, nsel > 1 ? " sommets choisis   centre " : " sommet choisi   centre ");
    for (i = 0; i < 3; i++) d = cat(mm(d, smin[i] + smax[i] >> 1), i < 2 ? "  " : " mm   grille ");
    i = grilles[grille];
    d = cat(i < 10 ? mm(d, i) : nombre(d, i / 10), " mm");
    if (axe >= 0) {
        d = cat(d, "   ");
        *d++ = 'X' + axe;
        d = cat(d, " : ");
        if (geste == TIRER) { if (fait >= 0) *d++ = '+'; d = mm(d, fait); }
        else { for (i = 0; i < nsais; i++) *d++ = sais[i]; *d++ = '_'; }
        cat(d, " mm");
    }
    lig[78] = 0;
}

/* ---- supprimer ---- */
void tasse(int tout) {             /* enlève les sommets qui ne servent à aucune face ; tout = 0 : sauf ceux dont fond est négatif */
    int i, j, n, *c;
    for (i = 0; i < NSMAX; i++) tampon[i] = -1;
    for (c = C, i = 0; i < nc; i++) tampon[*c++] = 0;
    for (n = i = 0; i < ns; i++) {
        if (tampon[i] && (tout || fond[i] >= 0)) continue;
        for (j = 0; j < 3; j++) S[n * 3 + j] = S[i * 3 + j];
        sel[n] = sel[i];
        tampon[i] = n++;
    }
    for (i = n; i < ns; i++) sel[i] = 0;
    ns = n;
    for (c = C, i = 0; i < nc; i++, c++) *c = tampon[*c];
}
void supprime(void) {
    int i, j, k, n, d, tout;
    if (!nsel) { dit("choisis d'abord quelque chose"); return; }
    tout = 0;
    for (k = 0; k < nf; k++) if (face_choisie(k)) tout = 1;        /* des faces entières : elles seules */
    for (k = 0; k < nf; k++) {
        d = tout ? face_choisie(k) : 0;
        if (!tout) for (i = FD[k]; i < FD[k + 1]; i++) d |= sel[C[i]];
        tampon[NSMAX + k] = d;
    }
    commence();
    for (n = i = j = k = 0; k < nf; k++) {         /* i lit les coins, j les récrit */
        d = FD[k + 1];
        if (tampon[NSMAX + k]) { i = d; continue; }
        for (; i < d; i++) C[j++] = C[i];
        ecris_mot(b4, ZFC + n++, lis(b4, ZFC + k));
        FD[n] = j;                 /* n <= k : FD[k + 1] est déjà lu */
    }
    nf = n;
    nc = j;
    tasse(1);
    finit();
}
