/* edition.c : choisir et déplacer (rapport 15). La sélection est un ensemble de sommets ; arêtes et faces choisies s'en déduisent. */

enum { CHOISI = 0xFA00, TIRER = 3, NIVEAUX = 41, ETAT = 2730 };

int sel[256], nsel;                /* 1 : sommet choisi ; leur nombre */
int smin[3], smax[3];              /* la boîte de la sélection, 1/10 de mm */
int axe, grille, geste;            /* axe actif (-1 : aucun) ; rang dans grilles ; geste en cours : 1 tourne, 2 déplace la vue, 3 TIRER */
int gx, gy, fx[3], fy[3], fl[3];   /* départ des flèches à l'écran ; chacune : vecteur et longueur */
int fait, pousse;                  /* déplacement déjà appliqué par le tirage ; il a son niveau d'annulation */
int refus, nsais;
char sais[8];
int pos, bas, haut, haut0;         /* annuler : l'état présent, le plus ancien, le plus récent */
int abm[3], adec, arayon, ap, adx, ady, atz, afoc;     /* la vue au début du geste */
int grilles[5] = { 1, 5, 10, 50, 100 }, couls[3] = { 0xF800, 0x0560, 0x001F };

/* ---- à l'écran ---- */
int ecran(int *v, int l, int f) {  /* v en unités de la vue ; l = 0 : décalage en x, 3 : en y (vers le haut) ; fois f / tz */
    return muldiv(prod3(m + l, v), f, tz);
}
void point(int *v, int *x, int *y) { *x = CX + dx + ecran(v, 0, foc); *y = CY + dy - ecran(v, 3, foc); }
void sommet_ecran(int s, int *x, int *y) {
    int v[3];
    v[0] = vue(s, 0); v[1] = vue(s, 1); v[2] = -vue(s, 2);
    point(v, x, y);
}
int le_long;                       /* pour segment() : distance depuis a, le long du segment */
int segment(int x, int y, int ax, int ay, int vx, int vy) {     /* distance de (x, y) au segment a, a + v ; 99 : à côté */
    int l, d;
    x -= ax; y -= ay;
    acl = ach = 0;
    ajoute(vx, vx); ajoute(vy, vy);
    l = racine();
    if (!l) return 99;
    acl = ach = 0;
    ajoute(x, vx); ajoute(y, vy);
    le_long = divise(l);
    acl = ach = 0;
    ajoute(x, vy); ajoute(-y, vx);
    d = abs(divise(l));
    return le_long < 0 || le_long > l + 8 ? 99 : d;
}

/* ---- la sélection ---- */
int face_choisie(int k) {
    int *c, *fin;
    if (!nsel) return 0;
    for (c = C + FD[k], fin = C + FD[k + 1]; c != fin; c++) if (!sel[*c]) return 0;
    return 1;
}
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
    } else for (i = 0; i < 256; i++) sel[i] = 0;
    for (i = 0; i < n; i++) sel[c[i]] = v;
    axe = -1;
    nsais = 0;
    compte();
}
/* Les faces, de l'avant vers le fond, jusqu'à celle qui est sous le pointeur : ce qui est derrière elle est caché. En transparent et en
   fil de fer, on continue pour les sommets et les arêtes. */
void choisit_ici(int x, int y, int maj) {
    int *px, *py, i, j, k, n, a, b, *c, d, ds, da, s[1], ar[2], touchee, dedans, devant;
    px = tampon; py = tampon + 256;
    for (i = 0; i < ns; i++) sommet_ecran(i, px + i, py + i);
    trier();
    ds = 7; da = 6;
    touchee = -1;
    for (i = nf - 1; i >= 0; i--) {
        k = ordre[i];
        devant = regard(FN + k * 3) < 0;
        if (rendu == OPAQUE && !devant) continue;
        c = C + FD[k];
        n = FD[k + 1] - FD[k];
        dedans = 0;
        for (j = 0; j < n; j++) {
            a = c[j];
            b = c[j + 1 < n ? j + 1 : 0];
            if (abs(px[a] - x) < 7 && abs(py[a] - y) < 7) {
                acl = ach = 0;
                ajoute(px[a] - x, px[a] - x); ajoute(py[a] - y, py[a] - y);
                d = racine();
                if (d < ds) { ds = d; s[0] = a; }
            }
            if ((py[a] > y) != (py[b] > y)) {      /* l'arête coupe la ligne du pointeur : est-ce à sa droite ? */
                acl = ach = 0;
                ajoute(px[b] - px[a], y - py[a]); ajoute(px[a] - x, py[b] - py[a]);
                if (ach < 0 != py[b] > py[a]) dedans = !dedans;
            }
            d = segment(x, y, px[a], py[a], px[b] - px[a], py[b] - py[a]);
            if (d < da) { da = d; ar[0] = a; ar[1] = b; }
        }
        if (dedans && devant && touchee < 0) { touchee = k; if (rendu == OPAQUE) break; }
    }
    if (ds < 7) change_choix(s, 1, maj);
    else if (da < 6) change_choix(ar, 2, maj);
    else if (touchee >= 0) change_choix(C + FD[touchee], FD[touchee + 1] - FD[touchee], maj);
    else if (!maj) change_choix(ar, 0, 0);
}

/* ---- les flèches ---- */
void fleches(void) {               /* gx, gy, fx, fy, fl */
    int i, v[3], x, y;
    for (i = 0; i < 3; i++) v[i] = (smin[i] + smax[i] - bm[i]) << dec >> 1;
    v[2] = -v[2];
    point(v, &gx, &gy);
    for (i = 0; i < 3; i++) {
        x = muldiv(m[i], 60, 16384);
        y = -muldiv(m[3 + i], 60, 16384);
        if (i == 2) { x = -x; y = -y; }
        fx[i] = x; fy[i] = y;
        acl = ach = 0;
        ajoute(x, x); ajoute(y, y);
        fl[i] = gx < 0 || gx >= L || gy < 0 || gy >= YB ? 0 : racine();
    }
}
void marques(void) {               /* les sommets choisis, puis les flèches */
    int i, x, y, t;
    for (i = 0; i < ns; i++) {
        if (!sel[i]) continue;
        sommet_ecran(i, &x, &y);
        if (x >= 2 && x < L - 2 && y >= 2 && y < YB) rect(f, x - 2, y - 2, 5, 5, CHOISI);
    }
    fleches();
    for (i = 0; i < 3; i++) {
        if (fl[i] < 15) continue;
        x = gx + fx[i]; y = gy + fy[i];
        ligne(f, gx, gy, x, y, couls[i]);
        if (abs(fx[i]) > abs(fy[i])) ligne(f, gx, gy + 1, x, y + 1, couls[i]);
        else ligne(f, gx + 1, gy, x + 1, y, couls[i]);
        t = axe == i ? 5 : 3;
        if (x >= t && x < L - t && y >= t) rect(f, x - t, y - t, t * 2 + 1, t * 2 + 1, couls[i]);
    }
}

/* ---- annuler : NIVEAUX + 1 états en rond dans les banques, trois par banque ---- */
void etat_banque(int n, int ecrit) {
    int b, a;
    n %= NIVEAUX + 1;
    b = banque(n / 3);
    a = n % 3 * ETAT;
    if (ecrit) {
        ecrire_banque(b, a, S, 768);
        ecrire_banque(b, a + 768, C, 1024);
        ecrire_banque(b, a + 1792, FD, 257);
        ecrire_banque(b, a + 2049, FC, 256);
        ecrire_banque(b, a + 2305, &ns, 3);
    } else {
        lire_banque(b, a, S, 768);
        lire_banque(b, a + 768, C, 1024);
        lire_banque(b, a + 1792, FD, 257);
        lire_banque(b, a + 2049, FC, 256);
        lire_banque(b, a + 2305, &ns, 3);
    }
}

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
void refaire(int tout) {           /* des sommets ont bougé */
    int k, p, *c, *fin;
    for (k = 0; k < nf; k++) {
        fin = C + FD[k + 1];
        c = C + FD[k];
        for (p = sel[*c]; c != fin && sel[*c] == p; c++) ;
        if (tout || c != fin) prepare(k);      /* tous ses coins ensemble, ou aucun : même direction, mêmes triangles */
    }
    boite();
    recadre();
    compte();
}

/* ---- déplacer ---- */
void deplace(int t) {              /* la sélection à t (1/10 de mm) de son départ, sur l'axe actif */
    int i;
    if (t == fait) return;
    if (!pousse) {
        haut0 = haut;
        etat_banque(pos, 1);
        haut = ++pos;
        if (pos - bas > NIVEAUX) bas = pos - NIVEAUX;
        pousse = 1;
    }
    for (i = 0; i < ns; i++) if (sel[i]) S[i * 3 + axe] += t - fait;
    fait = t;
    refaire(0);
}
void fin_tirage(void) {
    if (pousse && !fait) { pos--; haut = haut0; }
    pousse = fait = 0;
    redessine();
}
void tire(int x, int y) {          /* le pointeur est à (x, y) de l'appui */
    int ux, uy, l, r, e, g, a, b;
    ux = m[axe] >> 6; uy = -m[3 + axe] >> 6;       /* l'axe à l'écran, 256 s'il est dans son plan */
    if (axe == 2) { ux = -ux; uy = -uy; }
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
    a = -BORNE - smin[axe] + fait;                 /* smin et smax ont déjà bougé de fait */
    b = BORNE - smax[axe] + fait;
    deplace(r < a ? a : r > b ? b : r);
}
void appui(int x, int y, int maj) {
    int i;
    angle();
    refus = 0;
    if (nsel) {
        fleches();
        for (i = 0; i < 3; i++)
            if (fl[i] >= 15 && segment(x, y, gx, gy, fx[i], fy[i]) <= 5 && le_long >= 10) {
                axe = i;
                geste = TIRER;
                nsais = fait = pousse = 0;
                ancre();
                redessine();
                return;
            }
    }
    choisit_ici(x, y, maj);
}
void valeur(void) {                /* Entrée : la valeur tapée */
    int i, n, neg, v;
    neg = sais[0] == '-';
    n = v = 0;
    for (i = neg; i < nsais; i++) {
        if (sais[i] == ',') n = 1;
        else { v = v * 10 + sais[i] - '0'; if (n) n = 2; }
    }
    if (n < 2) v *= 10;
    if (neg) v = -v;
    nsais = 0;
    if (smin[axe] + v < -BORNE || smax[axe] + v > BORNE) { refus = 1; return; }
    ancre();
    pousse = fait = 0;
    deplace(v);
    pousse = fait = 0;
}
int touche_edition(int t, int mods) {   /* 1 : la touche est pour l'édition */
    int i, k, e;
    if (geste == TIRER) {
        if (t == T_ECHAP) { deplace(0); fin_tirage(); geste = 0; }
        return 1;
    }
    if (refus) { refus = 0; redessine(); }
    if (mods & 0x11) {             /* Ctrl */
        t |= 32;
        k = pos;
        if (t == 'z' && pos > bas) { etat_banque(pos, 1); k--; }
        if (t == 'y' && pos < haut) k++;
        if (k != pos) {
            ancre();
            pos = k;
            etat_banque(pos, 0);
            refaire(1);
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
    if (t == '.') t = ',';
    for (i = e = 0, k = -1; i < nsais; i++) {      /* e : chiffres avant la virgule ; k : sa place */
        if (sais[i] == ',') k = i;
        else if (sais[i] != '-' && k < 0) e++;
    }
    if (t == T_ENTREE) { if (e) valeur(); }
    else if (t == T_ARRIERE) { if (nsais) nsais--; }
    else if (t >= '0' && t <= '9') { if (k < 0 ? e < 3 : nsais == k + 1) sais[nsais++] = t; }
    else if (t == ',') { if (e && k < 0) sais[nsais++] = t; }
    else if (t == '-') { if (!nsais) sais[nsais++] = t; }
    else return 0;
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
