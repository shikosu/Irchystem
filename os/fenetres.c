/* fenetres.c : les fenêtres d'Irchystem (rapport 05 §7) : liste et ordre, cadres, rectangles abîmés,
   composition de l'écran caché, menu du fond. Aucun accès direct à la carte : tout passe par gpu.c.

   Le cadre est exactement celui de fenetre() dans maquettes/bureau.py, dessiné directement à l'écran
   et coupé au rectangle que l'on recompose (au lieu d'une surface à lui : même image, moins de mémoire). */

enum { BARRE = 22, BORD = 5, NFEN = 20, NEVT = 32, NDMG = 24, NTITRE = 40 };
enum { GRIS_ = 0xCE79, CLAIR_ = 0xFFFF, SOMBRE_ = 0x6B6D, FOND_ = 0x4518 };

struct fen {
    int prise;                     /* 0 = place libre */
    int place;                     /* programme qui l'a créée */
    int x, y;                      /* coin haut gauche du cadre à l'écran */
    int w, h;                      /* zone utile demandée */
    int W, H;                      /* cadre */
    struct surface s;              /* zone utile (largeur paire) */
    char titre[NTITRE + 1];
    int images;                    /* 1 : un IMAGE à chaque image */
    int nev;                       /* événements en attente (32 places, §8), le plus ancien d'abord */
    int plein;                     /* « file pleine » déjà écrit sur l'UART (jusqu'à ce que la file se vide) */
    struct evt *ev;                /* le plus ancien, dans FILES : à lire quand BANK1 = B_FILES */
    unsigned seq;                  /* son numéro d'ordre, si nev > 0 (cherche() n'a pas à lire la SDRAM) */
    int bur;                       /* bureau (rapport 06), 0 à 3 ; -1 : sur tous les bureaux */
};
struct fen fens[NFEN];
int lmin[NFEN], hmin[NFEN];        /* zone utile la plus petite quand on l'étire (rapport 30 §2) ; lmin = 0 : elle ne s'étire pas */
int rept[NFEN];                    /* 1 : une touche tenue s'y répète (rapport 05 §6, fonction 69) */
enum { LMAX = ECRAN_L - 2 * BORD - 1, HMAX = ECRAN_H - BARRE - BORD };   /* la plus grande zone utile */

/* Les files d'événements (rapport 29) : 32 places de 8 mots par fenêtre, en rond, celles de la fenêtre f au mot 256 f. */
struct fev { struct evt e; unsigned seq; };        /* un événement et son numéro d'ordre */
enum { B_FILES = 46 };
#ifdef IM1
#define FILES ((struct fev *)0xC000)   /* vu par BANK1, rendu aussitôt */
#else
struct fev FILES[NFEN * NEVT];
int BANK1;                         /* (celui de fat.c) */
#endif
void cerne(int x, int y, int l, int h);
void copie_titre(struct fen *w, char *s);
int ordre[NFEN], nordre;           /* du fond vers l'avant */
int active = -1;                   /* fenêtre qui a le clavier */
int casx = 40, casy = 40;          /* prochaine place en cascade */
int baff;                          /* bureau affiché (rapport 06 §1) */

int vue(struct fen *w) { return w->bur == baff || w->bur < 0; }   /* sur le bureau affiché */

/* ---- rectangles abîmés : ceux de cette image (liste dcur), ceux de l'image d'avant (l'autre : double
   tampon), et la liste 2 que compose() dessine (les deux, fusionnées) ---- */
int dx0[3][NDMG], dy0[3][NDMG], dx1[3][NDMG], dy1[3][NDMG], ndmg[3];
int dcur;                          /* liste de l'image en cours */

int blocs(int x0, int y0, int x1, int y1) { return (x1 - x0 + 15 >> 4) * (y1 - y0 + 15 >> 4); }   /* aire en cases de 16 x 16 */

/* Ajoute (x, y) - (x1, y1) à la liste k. Deux rectangles dont l'union ne coûte pas plus que les deux
   (en cases de 16 x 16) n'en font qu'un : un rectangle dans un autre, le pointeur ou une fenêtre qui
   bouge un peu. */
void ajoute(int k, int x, int y, int x1, int y1) {
    int i, n, a, b, c, d;
    n = ndmg[k];
    i = 0;
    while (i < n) {
        a = x < dx0[k][i] ? x : dx0[k][i];
        b = y < dy0[k][i] ? y : dy0[k][i];
        c = x1 > dx1[k][i] ? x1 : dx1[k][i];
        d = y1 > dy1[k][i] ? y1 : dy1[k][i];
        if (blocs(a, b, c, d) <= blocs(x, y, x1, y1) + blocs(dx0[k][i], dy0[k][i], dx1[k][i], dy1[k][i])) {
            x = a; y = b; x1 = c; y1 = d;          /* on fusionne, et on recommence : il a grandi */
            n--;
            dx0[k][i] = dx0[k][n]; dy0[k][i] = dy0[k][n]; dx1[k][i] = dx1[k][n]; dy1[k][i] = dy1[k][n];
            i = 0;
        } else i++;
    }
    if (n == NDMG) {               /* liste pleine : le dernier grandit */
        n--;
        if (dx0[k][n] < x) x = dx0[k][n];
        if (dy0[k][n] < y) y = dy0[k][n];
        if (dx1[k][n] > x1) x1 = dx1[k][n];
        if (dy1[k][n] > y1) y1 = dy1[k][n];
    }
    dx0[k][n] = x; dy0[k][n] = y; dx1[k][n] = x1; dy1[k][n] = y1;
    ndmg[k] = n + 1;
}

void abime(int x, int y, int l, int h) {
    int x1, y1;
    x1 = x + l; y1 = y + h;
    if (x < 0) x = 0;
    if (y < 0) y = 0;
    if (x1 > ECRAN_L) x1 = ECRAN_L;
    if (y1 > ECRAN_H) y1 = ECRAN_H;
    if (x < x1 && y < y1) ajoute(dcur, x, y, x1, y1);
}

void abime_cadre(struct fen *w) { if (vue(w)) abime(w->x, w->y, w->W, w->H); }
void abime_barre(struct fen *w) { if (vue(w)) abime(w->x, w->y, w->W, BARRE); }
void abime_zone(struct fen *w) { if (vue(w)) abime(w->x + BORD, w->y + BARRE, w->s.large, w->h); }

/* ---- dessin coupé au rectangle (kx0, ky0) - (kx1, ky1) de l'écran ---- */
int kx0, ky0, kx1, ky1;
int ox, oy;                        /* origine de ce que l'on dessine (coin du cadre) */

void krect(int x, int y, int l, int h, int c) {
    int x1, y1;
    x += ox; y += oy;
    x1 = x + l; y1 = y + h;
    if (x < kx0) x = kx0;
    if (y < ky0) y = ky0;
    if (x1 > kx1) x1 = kx1;
    if (y1 > ky1) y1 = ky1;
    if (x < x1 && y < y1) grect(x, y, x1 - x, y1 - y, c);
}

void kblit(int cle, int sx, int sy, int l, int h, int x, int y) {   /* la source est déjà choisie */
    int x1, y1;
    x += ox; y += oy;
    x1 = x + l; y1 = y + h;
    if (x < kx0) { sx += kx0 - x; x = kx0; }
    if (y < ky0) { sy += ky0 - y; y = ky0; }
    if (x1 > kx1) x1 = kx1;
    if (y1 > ky1) y1 = ky1;
    if (x < x1 && y < y1) gblit(cle, sx, sy, x1 - x, y1 - y, x, y);
}

/* Texte (n caractères au plus) coupé au rectangle de dessin ; papier CLE = transparent. Ancienne carte : un BLIT par
   caractère depuis une police coloriée. v2 (§10.2) : SET_TEXT et GLYPH pour les caractères entiers dans le rectangle, BLIT
   (coupé par kblit) pour les autres, la police n'étant coloriée qu'à ce moment ; même image au pixel près. */
void ktexte(int x, int y, char *s, int n, int encre, int papier) {
    int c, i, ax, ay, k, a, b;
    ax = x + ox; ay = y + oy;      /* dans la cible */
    a = b = 0;
    if (gcarte & 2 && encre != CLE && ay >= ky0 && ay <= ky1 - 16) {    /* v2 : les caractères entiers, qui se suivent */
        for (a = 0; a < n && s[a] & 255 && ax + 8 * a < kx0; a++) ;
        for (b = a; b < n && s[b] & 255 && ax + 8 * b <= kx1 - 8; b++) {
            if (b == a) gset_texte(ax + 8 * a, ay, encre, papier);
            gglyphe(s[b] & 255);
        }
    }
    k = papier == CLE;
    for (i = 0; i < n && (c = s[i] & 255); i++) {
        if ((i < a || i >= b) && ax < kx1 && ax > kx0 - 8 && ay < ky1 && ay > ky0 - 16) {   /* coupé : l'ancien BLIT */
            gsource(gpolice(encre, papier));
            if (k) gcle(CLE);
            kblit(k, (c & 15) << 3, c & 0xF0, 8, 16, x, y);
        }
        x += 8;
        ax += 8;
    }
}

void gtexte(int x, int y, char *s, int encre, int papier) {    /* texte() des programmes : dans toute la cible */
    kx0 = ky0 = ox = oy = 0;
    kx1 = gc_w;
    ky1 = gc_ht;
    ktexte(x, y, s, 32767, encre, papier);
}

/* Comme krect, sans la zone utile (zx0, zy0) - (zx1, zy1) que la copie de la surface recouvrira :
   même image, bien moins de pixels. */
int zx0, zy0, zx1, zy1;
void khors(int x, int y, int l, int h, int c) {
    int x1, y1, a, b;
    x1 = x + l; y1 = y + h;
    if (x >= zx1 || x1 <= zx0 || y >= zy1 || y1 <= zy0) { krect(x, y, l, h, c); return; }
    if (y < zy0) krect(x, y, l, zy0 - y, c);          /* bandes du haut et du bas, toute la largeur */
    if (y1 > zy1) krect(x, zy1, l, y1 - zy1, c);
    a = y > zy0 ? y : zy0;         /* côtés, à la hauteur de la zone */
    b = y1 < zy1 ? y1 : zy1;
    if (x < zx0) krect(x, a, zx0 - x, b - a, c);
    if (x1 > zx1) krect(zx1, a, x1 - zx1, b - a, c);
}

int coupe(int x, int y, int l, int h) {      /* resserre le rectangle de dessin ; 0 = rien à dessiner */
    if (kx0 < x) kx0 = x;
    if (ky0 < y) ky0 = y;
    if (kx1 > x + l) kx1 = x + l;
    if (ky1 > y + h) ky1 = y + h;
    return kx0 < kx1 && ky0 < ky1;
}

/* Le cadre et la zone utile de w, dans le rectangle de dessin : fenetre() de bureau.py. */
void dessine_fen(struct fen *w) {
    int W, H, i, n, x;
    if (!coupe(w->x, w->y, w->W, w->H)) return;
    ox = w->x; oy = w->y;
    W = w->W; H = w->H;
    if (kx0 < ox + BORD || ky0 < oy + BARRE || kx1 > ox + BORD + w->s.large || ky1 > oy + BARRE + w->h) {
        zx0 = BORD; zy0 = BARRE; zx1 = BORD + w->s.large; zy1 = BARRE + w->h;
        khors(0, 0, W, H, 0);
        khors(1, 1, W - 2, H - 2, GRIS_);
        krect(1, 1, W - 2, 1, CLAIR_);
        krect(1, 1, 1, H - 2, CLAIR_);
        cerne(1, 1, 12, 12); cerne(W - 13, 1, 12, 12); cerne(1, H - 13, 12, 12); cerne(W - 13, H - 13, 12, 12);
        krect(4, 4, W - 8, BARRE - 5, GRIS_);
        krect(8, 5, 14, 13, SOMBRE_);
        krect(8, 5, 13, 12, CLAIR_);
        krect(9, 6, 12, 11, GRIS_);
        for (i = 0; i < 4; i++) krect(11 + i, 9 + i, 8 - 2 * i, 1, SOMBRE_);
        n = strlen(w->titre);
        x = W - 8 * n >> 1;                             /* (W - 8 n) // 2 : >> arrondit vers le bas */
        if (8 * n > W - 36) {      /* trop long (§7 bis) : ce qui tient entre x = 23, après le bouton, et le coin (x < W - 13) */
            n = W < 36 ? 0 : (W - 36) >> 3;
            x = 23;
        }
        ktexte(x, 3, w->titre, n, 0, CLE);
        if (w == fens + active) ktexte(x + 1, 3, w->titre, n, 0, CLE);   /* gras : deux copies */
        khors(BORD - 1, BARRE - 1, w->w + 2, w->h + 2, 0);
    }
    gsource(&w->s);
    kblit(0, 0, 0, w->s.large, w->h, BORD, BARRE);
}

void cerne(int x, int y, int l, int h) {     /* quatre traits noirs d'un pixel : un coin de redimensionnement (12 x 12), ou le contour */
    krect(x, y, l, 1, 0);
    krect(x, y + h - 1, l, 1, 0);
    krect(x, y, 1, h, 0);
    krect(x + l - 1, y, 1, h, 0);
}

/* ---- les menus (§7 bis) : celui du fond (une ligne par programme, puis « Quitter Irchystem » et « Éteindre ») et celui d'une
   fenêtre (« Mettre en arrière », « Fermer »). Un seul ouvert à la fois, même aspect ; mtextes et mnb sont refaits
   à chaque ouverture ---- */
enum { NMENU = 17, MLIGNE = 18, NOMMENU = 24 };   /* 16 lignes par page (rapport 33), et « < NOM » dans celle d'un dossier : les places
                                      gardées dans tdem (lancer.c) ; « Quitter Irchystem » et « Éteindre » n'en ont pas besoin */
int menu_ouvert, mx, my, ml, mh, mnb, mchoix = -1;
int mfen = -1;                     /* le menu ouvert est celui de la fenêtre mfen ; -1 : celui du fond */
char *mtextes[NMENU + 1];
int mdossiers;                     /* un bit par ligne (0 à 15) : c'est un dossier (rapport 33) */

void menu_place(void) {
    int i, n;
    ml = 0;
    for (i = 0; i < mnb; i++) {
        n = 8 * strlen(mtextes[i]) + 16;
        if (n > ml) ml = n;
    }
    mh = 4 + MLIGNE * mnb + 4;
    if (mx + ml > ECRAN_L) mx = ECRAN_L - ml;
    if (my + mh > ECRAN_H) my = ECRAN_H - mh;
    if (mx < 0) mx = 0;
    if (my < 0) my = 0;
}

void dessine_menu(void) {
    int i, c, b;
    if (!coupe(mx, my, ml, mh)) return;
    ox = mx; oy = my;
    krect(0, 0, ml, mh, 0);
    krect(1, 1, ml - 2, mh - 2, GRIS_);
    krect(1, 1, ml - 2, 1, CLAIR_);
    krect(1, 1, 1, mh - 2, CLAIR_);
    for (i = 0, b = 1; i < mnb; i++, b <<= 1) {
        c = 0;
        if (i == mchoix) {
            krect(4, 4 + MLIGNE * i, ml - 8, MLIGNE, SOMBRE_);
            c = 0xFFFF;
        }
        ktexte(8, 5 + MLIGNE * i, mtextes[i], NOMMENU, c, CLE);
        if (mdossiers & b) ktexte(ml - 16, 5 + MLIGNE * i, ">", 1, c, CLE);   /* à droite : « Quitter Irchystem » fait le menu assez large */
    }
}

int menu_ligne(int x, int y) {     /* ligne du menu sous (x, y), ou -1 */
    if (x < mx + 4 || x >= mx + ml - 4) return -1;
    y -= my + 4;
    if (y < 0 || y >= MLIGNE * mnb) return -1;
    return y / MLIGNE;
}

/* ---- composition ---- */
int px, py;                        /* le pointeur */
int cox, coy, col, coh;            /* le contour de la fenêtre que l'on étire (rapport 30 §2), à l'écran ; col = 0 : aucun */

/* Les quatre traits du contour, un par un : le rectangle entier ferait tout recomposer à chaque image. */
void abime_contour(void) {
    if (!col) return;
    abime(cox, coy, col, 1);
    abime(cox, coy + coh - 1, col, 1);
    abime(cox, coy, 1, coh);
    abime(cox + col - 1, coy, 1, coh);
}

/* Le contour devient (x, y, l, h) : l'ancien est effacé des deux écrans, comme tout ce qui est abîmé. */
void contour(int x, int y, int l, int h) {
    if (x == cox && y == coy && l == col && h == coh) return;
    abime_contour();
    cox = x; coy = y; col = l; coh = h;
    abime_contour();
}
void etire_suit(void);             /* entrees.c : contour() d'après le geste en cours */

void dessine_rect(int x0, int y0, int x1, int y1) {
    int i, k;
    struct fen *w;
    k = -1;                        /* la fenêtre la plus en avant qui couvre tout le rectangle */
    for (i = nordre - 1; i >= 0 && k < 0; i--) {
        w = fens + ordre[i];
        if (vue(w) && w->x <= x0 && w->y <= y0 && w->x + w->W >= x1 && w->y + w->H >= y1) k = i;
    }
    if (k < 0) {
        grect(x0, y0, x1 - x0, y1 - y0, cfond);
        k = 0;
    }
    for (i = k; i < nordre; i++) {
        if (!vue(fens + ordre[i])) continue;
        kx0 = x0; ky0 = y0; kx1 = x1; ky1 = y1;
        dessine_fen(fens + ordre[i]);
    }
    if (menu_ouvert) {
        kx0 = x0; ky0 = y0; kx1 = x1; ky1 = y1;
        dessine_menu();
    }
    kx0 = x0; ky0 = y0; kx1 = x1; ky1 = y1;
    ox = oy = 0;
    if (col) cerne(cox, coy, col, coh);
    gsource(&gcurs);
    gcle(CLE);
    kblit(1, 0, 0, CURS_L, CURS_H, px, py);
}

/* Recompose l'écran caché et le montre ; rend 0 s'il n'y avait rien à refaire. L'écran caché a manqué
   les rectangles de l'image d'avant (dessinés dans l'autre) : on refait les deux listes, fusionnées. */
int compose(void) {
    int a, i;
    a = dcur ^ 1;
    etire_suit();
    if (!ndmg[0] && !ndmg[1]) return 0;
    ndmg[2] = 0;
    for (i = 0; i < ndmg[dcur]; i++) ajoute(2, dx0[dcur][i], dy0[dcur][i], dx1[dcur][i], dy1[dcur][i]);
    for (i = 0; i < ndmg[a]; i++) ajoute(2, dx0[a][i], dy0[a][i], dx1[a][i], dy1[a][i]);
    gcible(gcache());
    for (i = 0; i < ndmg[2]; i++) dessine_rect(dx0[2][i], dy0[2][i], dx1[2][i], dy1[2][i]);
    gechange();
    mo_x = px; mo_y = py;
    dcur = a;                      /* la liste courante devient celle d'avant, l'autre repart à vide */
    ndmg[a] = 0;
    return 1;
}

/* ---- la liste des fenêtres ---- */
int fen_sous(int x, int y) {       /* fenêtre la plus en avant sous (x, y), ou -1 */
    int i;
    struct fen *w;
    for (i = nordre - 1; i >= 0; i--) {
        w = fens + ordre[i];
        if (vue(w) && x >= w->x && y >= w->y && x < w->x + w->W && y < w->y + w->H) return ordre[i];
    }
    return -1;
}

int devant_vue(void) {             /* la plus en avant des fenêtres du bureau affiché, ou -1 */
    int i;
    for (i = nordre - 1; i >= 0; i--) if (vue(fens + ordre[i])) return ordre[i];
    return -1;
}

int dans_zone(struct fen *w, int x, int y) {
    x -= w->x + BORD;
    y -= w->y + BARRE;
    return x >= 0 && y >= 0 && x < w->w && y < w->h;
}

void devant(int f) {               /* passe devant les autres */
    int i;
    if (nordre && ordre[nordre - 1] == f) return;
    for (i = 0; ordre[i] != f; i++) ;
    for (; i < nordre - 1; i++) ordre[i] = ordre[i + 1];
    ordre[i] = f;
    abime_cadre(fens + f);
}

void borne(struct fen *w) {        /* au moins 32 pixels de la barre restent à l'écran */
    if (w->x > ECRAN_L - 32) w->x = ECRAN_L - 32;
    if (w->x < 32 - w->W) w->x = 32 - w->W;
    if (w->y > ECRAN_H - BARRE) w->y = ECRAN_H - BARRE;
    if (w->y < 0) w->y = 0;
}

void deplace(int f, int x, int y) {
    struct fen *w;
    w = fens + f;
    abime_cadre(w);
    w->x = x;
    w->y = y;
    borne(w);
    abime_cadre(w);
}

int taille_ok(int l, int h) { return l >= 1 && h >= 1 && l <= LMAX && h <= HMAX; }

/* La zone utile de w, qui vient de changer de surface : ses tailles, et une image blanche. */
void taille(struct fen *w, int l, int h) {
    w->w = l; w->h = h;
    w->W = (l + 2 * BORD + 1) & -2;
    w->H = h + BARRE + BORD;
    gcible(&w->s);
    gefface(0xFFFF);
}

/* Nouvelle fenêtre : rend son numéro, ou -1. */
int nouvelle(int place, char *titre, int l, int h) {
    int f;
    struct fen *w;
    if (!taille_ok(l, h)) return -1;
    for (f = 0; f < NFEN && fens[f].prise; f++) ;
    if (f == NFEN) return -1;
    w = fens + f;
    if (!gsurface(&w->s, l, h)) return -1;
    w->prise = 1;
    w->place = place;
    taille(w, l, h);               /* zone utile neuve : blanche */
    lmin[f] = 0;
    rept[f] = 0;
    copie_titre(w, titre);
    w->images = 0;
    w->nev = 0;
    w->plein = 0;                  /* (la fenêtre d'avant a pu se fermer file pleine) */
    w->ev = &FILES[NEVT * f].e;
    w->bur = baff;                 /* elle naît sur le bureau affiché (rapport 06 §1 bis) */
    if (casx + w->W > ECRAN_L || casy + w->H > ECRAN_H) casx = casy = 40;
    w->x = casx; w->y = casy;
    casx += 24; casy += 24;
    ordre[nordre++] = f;
    abime_cadre(w);
    return f;
}

void copie_titre(struct fen *w, char *s) {
    int i;
    for (i = 0; i < NTITRE && s[i]; i++) w->titre[i] = s[i] & 255;
    w->titre[i] = 0;
}

void enleve(int f) {               /* ferme la fenêtre f (sans prévenir son programme) */
    int i;
    struct fen *w;
    w = fens + f;
    if (!w->prise) return;
    abime_cadre(w);
    grend(&w->s);
    w->prise = 0;
    w->nev = 0;
    for (i = 0; ordre[i] != f; i++) ;
    nordre--;
    for (; i < nordre; i++) ordre[i] = ordre[i + 1];
}
