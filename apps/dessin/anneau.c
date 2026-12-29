/* anneau.c : la réserve d'annulation de Dessin (dans la deuxième banque de code). La feuille et la réserve sont une seule mémoire M :
   d'abord les « cap » blocs de 64 mots de la carte graphique cachés sous la fenêtre (à partir de base_h, base_l), puis nbu banques
   de SDRAM du programme (bku[], 128 blocs chacune). La feuille est au début de M (sblocs blocs) ; le reste est un anneau de
   R = cap + 128 nbu - sblocs blocs. Un enregistrement est un rectangle de la feuille (l'état d'avant), lignes de (l + 1) & -2 mots,
   qui commence à un bloc de l'anneau et peut en faire le tour. Les copies sont faites par la carte quand les deux bouts sont dans la
   carte, sinon ligne par ligne par le processeur. La fenêtre elle-même sert de brouillon entre deux dessins (sali = 1 : à
   redessiner en entier). */
enum { P_FEUILLE = 0, P_ANNEAU, P_FEN };
enum { BANDE = 400 };              /* lignes à la fois dans le brouillon : 640 x 400 tient dans 592 x 450 */

/* (h, l) : où commence la première ligne, en mots depuis le début de M, de l'anneau ou de la fenêtre ; x : la colonne dans la ligne.
   Les deux restent à part parce que la carte veut une adresse paire pour une surface (elle ignore le bit 0) : h:l l'est toujours. */
struct place { int genre; unsigned h, l; int pas, x; };

void mots_de(unsigned *h, unsigned *l, unsigned blocs) { *h = blocs >> 10; *l = blocs << 6; }

unsigned anneau_blocs(void) { return cap + (nbu << 7) - sblocs; }

void avance(struct place *p, unsigned y, int x) {          /* y lignes plus bas, x colonnes à droite */
    unsigned h, l;
    h = mulhu(y, p->pas);
    l = y * p->pas;
    p->l += l;
    p->h += h + (p->l < l);
    p->x += x;
}

void met_place(struct place *p, int genre, int pas) {
    p->genre = genre;
    p->pas = pas;
    p->h = p->l = 0;
    p->x = 0;
}

void au_bloc(struct place *p, unsigned bloc, int pas) {    /* la place d'un enregistrement de l'anneau */
    p->genre = P_ANNEAU;
    p->pas = pas;
    p->x = 0;
    mots_de(&p->h, &p->l, bloc);
}

/* la position (h, l) de la ligne r : dans l'anneau, ramenée dans le tour */
void position(struct place *p, int r, unsigned *h, unsigned *l) {
    unsigned a, b, rh, rl;
    a = mulhu(r, p->pas);
    b = r * p->pas + p->l;
    a += p->h + (b < p->l);
    if (p->genre == P_ANNEAU) {
        mots_de(&rh, &rl, anneau_blocs());
        if (a > rh || (a == rh && b >= rl)) { a -= rh + (b < rl); b -= rl; }
    }
    *h = a;
    *l = b;
}

/* n mots de la ligne r de la place, à partir de la colonne x, de ou vers le tampon d */
void rangee_de(struct place *p, int r, int x, int *d, int n, int ecrit) {
    unsigned h, l, mh, ml, gh, gl, k, o, reste;
    position(p, r, &h, &l);
    x += p->x;
    l += x;
    h += l < (unsigned)x;
    while (n) {
        k = n;
        if (p->genre == P_ANNEAU) {
            mots_de(&gh, &gl, anneau_blocs());
            if (h > gh || (h == gh && l >= gl)) { h -= gh + (l < gl); l -= gl; }
            reste = gl - l;
            if (gh - h - (gl < l) == 0 && reste < k) k = reste;
            mots_de(&mh, &ml, sblocs);
            ml += l;
            mh += h + (ml < l);
        } else { mh = h; ml = l; }
        mots_de(&gh, &gl, cap);
        if (p->genre == P_FEN) {
            gh = adr[0];
            gl = adr[1] + ml;
            gh += mh + (gl < ml);
        } else if (mh < gh || (mh == gh && ml < gl)) {             /* dans la carte */
            reste = gl - ml;
            if (gh - mh - (gl < ml) == 0 && reste < k) k = reste;
            gl = base_l + ml;
            gh = base_h + mh + (gl < ml);
        } else {                                                   /* dans les banques */
            reste = ml - gl;                                       /* moins de 10 x 8 192 mots */
            o = reste >> 13 | (mh - gh - (ml < gl)) << 3;
            reste &= 8191;
            if (k > 8192 - reste) k = 8192 - reste;
            if (ecrit) ecrire_banque(bku[o], reste, d, k);
            else lire_banque(bku[o], reste, d, k);
            d += k;
            n -= k;
            l += k;
            h += l < k;
            continue;
        }
        o = gl & 0xFFF;
        if (k > 4096 - o) k = 4096 - o;
        GWIN_BANK = gh << 4 | gl >> 12;
        if (ecrit) memcpy((int *)GFX_FENETRE + o, d, k);
        else memcpy(d, (int *)GFX_FENETRE + o, k);
        d += k;
        n -= k;
        l += k;
        h += l < k;
    }
}

/* combien de lignes de w mots, à partir de la ligne r, sont d'un seul tenant dans la carte (480 au plus) ; *ah, *al : leur adresse */
int d_un_tenant(struct place *p, int r, int w, unsigned *ah, unsigned *al) {
    unsigned h, l, lh, ll, th, tl, q, bas;
    int i;
    position(p, r, &h, &l);
    if (p->genre == P_FEN) {
        *al = adr[1] + l;
        *ah = adr[0] + h + (*al < l);
        return 480;
    }
    if (p->genre == P_FEUILLE) {
        mots_de(&lh, &ll, cap);
        *al = base_l + l;
        *ah = base_h + h + (*al < l);
    } else {                       /* la limite : la fin de la carte ou celle de l'anneau */
        unsigned sh_h, sh_l;
        mots_de(&lh, &ll, cap > sblocs ? cap - sblocs : 0);
        mots_de(&th, &tl, anneau_blocs());
        if (th < lh || (th == lh && tl < ll)) { lh = th; ll = tl; }
        mots_de(&sh_h, &sh_l, sblocs);
        sh_l += l;
        sh_h += h + (sh_l < l);
        *al = base_l + sh_l;
        *ah = base_h + sh_h + (*al < sh_l);
    }
    w += p->x;
    tl = l + w;                    /* la fin de la ligne r */
    th = h + (tl < l);
    if (th > lh || (th == lh && tl > ll)) return 0;
    bas = ll - tl;
    q = lh - th - (ll < tl);       /* (q, bas) : les mots libres après elle */
    if (q >= (unsigned)p->pas) return 480;
    l = 0;
    for (i = 0; i < 16; i++) {     /* (q, bas) / pas */
        q = q << 1 | bas >> 15;
        bas <<= 1;
        l <<= 1;
        if (q >= (unsigned)p->pas) { q -= p->pas; l |= 1; }
    }
    return l >= 479 ? 480 : l + 1;
}

/* w x h mots de la place s à la place d (les lignes dans l'ordre : la destination peut chevaucher la source si elle est avant) */
void copie_place(struct place *s, struct place *d, int w, int h) {
    int r, k, n;
    unsigned sh_, sl_, dh_, dl_;
    for (r = 0; r < h; r += k) {
        k = d_un_tenant(s, r, w, &sh_, &sl_);
        n = d_un_tenant(d, r, w, &dh_, &dl_);
        if (n < k) k = n;
        if (h - r < k) k = h - r;
        if (k > 0) {
            cible(f);
            place(5);
            gfx(0x0100, dh_, dl_, d->pas, k);
            place(5);
            gfx(0x0102, sh_, sl_, s->pas, k);
            blit(0, s->x, 0, w, k, d->x, 0);
        } else {
            attend_carte();
            rangee_de(s, r, 0, bm_brut, w, 0);
            rangee_de(d, r, 0, bm_brut, w, 1);
            k = 1;
        }
    }
}

unsigned taille_u(int i) { return blocs_de(uw[i] + 1 & -2, uh[i]); }

void oublie_premier(void) {
    int i;
    for (i = 0; i < nu - 1; i++) {
        uoff[i] = uoff[i + 1];
        ux[i] = ux[i + 1];
        uy[i] = uy[i + 1];
        uw[i] = uw[i + 1];
        uh[i] = uh[i + 1];
    }
    nu--;
    if (pos) pos--;
}

/* Avant une opération dont on ne sait pas encore ce qu'elle touchera : toute la feuille est copiée dans un enregistrement en
   attente (pas compté), les plus anciens lui laissant la place. Ce qu'on pouvait refaire est perdu. */
void u_debut(void) {
    struct place s, d;
    unsigned r, pris, o;
    int i;
    nu = pos;
    r = anneau_blocs();
    for (;;) {
        pris = 0;
        for (i = 0; i < nu; i++) pris += taille_u(i);
        if (!nu || (pris <= r - sblocs && nu < NU)) break;
        oublie_premier();
    }
    o = 0;
    if (nu) {
        o = uoff[nu - 1];
        pris = taille_u(nu - 1);
        o = pris >= r - o ? pris - (r - o) : o + pris;
    }
    uoff[nu] = o;
    ux[nu] = uy[nu] = 0;
    uw[nu] = sw;
    uh[nu] = sh;
    met_place(&s, P_FEUILLE, sls);
    au_bloc(&d, o, sls);
    copie_place(&s, &d, sls, sh);
}

/* L'opération est finie : l'enregistrement en attente est réduit au rectangle touché (bx0, by0, bx1, by1), et compté. */
void u_fin(void) {
    struct place s, b, d;
    int l, h, p, y, k;
    if (bx1 <= bx0 || by1 <= by0) return;
    l = bx1 - bx0;
    h = by1 - by0;
    p = l + 1 & -2;
    if (l < sw || h < sh) {
        for (y = 0; y < h; y += k) {
            k = h - y < BANDE ? h - y : BANDE;
            au_bloc(&s, uoff[nu], sls);
            avance(&s, by0 + y, bx0);
            met_place(&b, P_FEN, p);
            au_bloc(&d, uoff[nu], p);
            avance(&d, y, 0);
            copie_place(&s, &b, l, k);
            copie_place(&b, &d, l, k);
            sali = 1;
        }
        ux[nu] = bx0;
        uy[nu] = by0;
        uw[nu] = l;
        uh[nu] = h;
    }
    nu++;
    pos = nu;
}

/* la feuille et l'enregistrement i échangent leurs pixels */
void u_echange(int i) {
    struct place s, r, b;
    int l, p, y, k;
    l = uw[i];
    p = l + 1 & -2;
    for (y = 0; y < uh[i]; y += k) {
        k = uh[i] - y < BANDE ? uh[i] - y : BANDE;
        met_place(&s, P_FEUILLE, sls);
        avance(&s, uy[i] + y, ux[i]);
        au_bloc(&r, uoff[i], p);
        avance(&r, y, 0);
        met_place(&b, P_FEN, p);
        copie_place(&s, &b, l, k);
        copie_place(&r, &s, l, k);
        copie_place(&b, &r, l, k);
    }
    sali = 1;
}

/* L'opération en attente est abandonnée : la feuille revient. */
void u_rend(void) {
    struct place s, d;
    au_bloc(&s, uoff[nu], sls);
    met_place(&d, P_FEUILLE, sls);
    copie_place(&s, &d, sls, sh);
}

/* Le rectangle choisi, pris dans la copie d'avant, est posé à sa nouvelle place (coupé à la feuille). */
void u_colle(void) {
    struct place s, d;
    int x, y, l, h, a, b;
    x = sx0 + ddx;
    y = sy0 + ddy;
    l = sx1 - sx0 + 1;
    h = sy1 - sy0 + 1;
    a = x < 0 ? 0 - x : 0;
    b = y < 0 ? 0 - y : 0;
    if (x + l > sw) l = sw - x;
    if (y + h > sh) h = sh - y;
    if (l <= a || h <= b) return;
    au_bloc(&s, uoff[nu], sls);
    avance(&s, sy0 + b, sx0 + a);
    met_place(&d, P_FEUILLE, sls);
    avance(&d, y + b, x + a);
    copie_place(&s, &d, l - a, h - b);
}

/* La lecture d'une image : ses lignes vont au début de l'anneau, à côté de la feuille d'avant, qui reste tant qu'on n'a pas tout. */
void u_charge_ligne(int y) {
    struct place d;
    au_bloc(&d, 0, bm_l + 1 & -2);
    rangee_de(&d, y, 0, bm_pix, bm_l, 1);
}

/* L'image lue devient la feuille, 64 lignes à partir de y à la fois (à appeler avant de changer sblocs) ; rend la suivante. La feuille
   commence avant la source : les lignes copiées dans l'ordre ne l'abîment pas. La fenêtre n'est pas touchée. */
int u_charge_fin(int y) {
    struct place s, d;
    int p, k, sur;
    p = bm_l + 1 & -2;
    k = bm_h - y < 64 ? bm_h - y : 64;
    sur = mulhu(sblocs, 64) || (sblocs << 6) >= (unsigned)(k * p);     /* la source est assez loin : la carte peut copier */
    au_bloc(&s, 0, p);
    avance(&s, y, 0);
    met_place(&d, P_FEUILLE, p);
    avance(&d, y, 0);
    if (sur) copie_place(&s, &d, bm_l, k);
    else {                         /* une feuille d'avant minuscule : ligne par ligne, par le processeur */
        k = 1;
        attend_carte();
        rangee_de(&s, 0, 0, bm_brut, bm_l, 0);
        rangee_de(&d, 0, 0, bm_brut, bm_l, 1);
    }
    return y + k;
}
