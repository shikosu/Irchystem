/* images.c : IMAGES.IRX, la visionneuse (rapport 36 §2). « images [FICHIER.BMP] » : ce fichier, sinon la première image .BMP du
   dossier courant. La lecture des .BMP est dans images/bmp.c. Il faut version() >= 0x0F01 (sinon un message, et la fenêtre se
   ferme à la première touche ou au premier clic).

   ---- La fenêtre : « Images », zone utile 520 x 400 à l'ouverture, étirable (200 x 150 au moins) ----
   Titre : « NOM  L×H  (3/12) » (rang dans les .BMP du dossier, ordre des codes des caractères) ; « Images » sans image.
   Fond rvb(40, 40, 40). L'image garde ses proportions, centrée.
     ajustée (au départ, touche 0 ou à) : elle tient dans la fenêtre et n'est jamais agrandie. Image plus large que la fenêtre en
              proportion (iw x H > ih x W) : largeur = W, hauteur = ih x W / iw ; sinon hauteur = H, largeur = iw x H / ih (entiers,
              arrondis vers le bas, 1 au moins). Coin haut gauche en ((W - largeur) / 2, (H - hauteur) / 2).
     zoom ½, 1, 2 ou 4 fois : largeur = iw x z, hauteur = ih x z (vers le bas, 1 au moins). Plus petite que la fenêtre sur un axe :
              centrée sur cet axe ; plus grande : déplaçable en glissant avec le bouton gauche, sans jamais laisser de vide.
   Le pixel (x, y) montré est le pixel (x' x iw / largeur, y' x ih / hauteur) de l'image, x' et y' comptés depuis le coin montré
   (le plus proche, sans moyenne).
   Touches : 1 ou & : taille réelle ; + = et - ) : le zoom d'après ou d'avant autour du pointeur (molette aussi ; depuis
   « ajustée », le premier zoom plus grand, ou plus petit, que ce que l'on voit) ; ← → Page haut Page bas : l'image d'avant ou
   d'après, en boucle ; F : présentation (l'image suivante 5 s après la fin de chaque lecture, jusqu'à une touche ou un clic) ;
   Échap : arrête la lecture ou la présentation, sinon quitte.
   Pendant une lecture : « NOM : 37 % » au milieu (blanc sur SOMBRE), une barre dessous ; le bureau reste vivant. Échap ou une
   touche l'arrête (« lecture arrêtée ») puis fait son effet (Échap : rien de plus). Les touches d'affichage (0, à, 1, &, + = - ),
   molette) et un étirement ne l'arrêtent pas : ils changent l'affichage à venir ; après un arrêt, ils relisent l'image.
   Messages, en blanc sur une bande SOMBRE de 20 px en bas : « NOM : fichier introuvable », « NOM : format non reconnu »,
   « NOM : fichier coupé ou faux », « NOM : image trop grande », « NOM : la carte ne se lit pas », « NOM : pas assez de mémoire »,
   « lecture arrêtée », « mémoire : image chargée en plus petit » ; au milieu sans image : « aucune image .BMP dans ce dossier ».
   Un fichier qu'on refuse laisse à l'écran l'image d'avant.

   Où est l'image : dans la mémoire de la carte graphique, sous la zone utile (cacher), à sa vraie taille. Si la place manque : un
   pixel sur 2, sur 4... Étirer la fenêtre rend cette mémoire : l'image est relue. Les noms du dossier (512 au plus) sont dans
   banque(0).

   Le bureau reste vivant : la lecture avance par tranches de 25 ms, et une image ajustée ou zoomée est peinte du haut vers le bas par
   tranches de 40 ms (elle paraît au fur et à mesure). À la taille gardée, c'est la carte qui copie, d'un coup. */
#include "irx.h"
#include "im1.h"
#include "plus.h"
#include "banques.h"
#include "images/bmp.c"

enum { L0 = 520, H0 = 400, LMIN = 200, HMIN = 150, NMAX = 512, NNOM = 16, PART = 25, PEINT = 40 };   /* ms d'affilée : lire, peindre */
enum { FOND_V = 0x2945 };          /* rvb(40, 40, 40) */

int f, larg, haut, pas;            /* la zone utile, et la largeur paire de sa surface */
unsigned adr[2];                   /* la surface dans la carte */
unsigned base_h, base_l;           /* l'image gardée, sous la zone utile */
int bk;
int idx[NMAX], nn, cur = -1;       /* les noms (rang dans la banque), triés ; celui qu'on montre */
char nom[NNOM + 1];                /* le nom demandé */
int iw, ih;                        /* l'image gardée (0 : aucune) : sa vraie taille */
int red, gw, gh, gpas;             /* un pixel sur red ; la taille gardée ; sa largeur paire */
int zoom;                          /* 0 : ajustée ; sinon le double du facteur : 1, 2, 4, 8 */
int dw, dh, ox, oy;                /* l'image à l'écran : taille, coin (négatif si elle dépasse) */
int lecture;                       /* 1 : on lit */
int arretee;                       /* 1 : la lecture a été arrêtée ; une touche d'affichage ou un étirement relit */
int lues, pourcent;
int niw, nih;                      /* la taille de celle qu'on lit */
char msg[64];
int glisse, gx, gy;
int presentation;
unsigned t_pres;
int en_images;
/* l'image en train d'être peinte, par tranches : ce qui a été calculé à son début */
int peint;                         /* 1 : il reste des lignes */
int a_refaire;                     /* on a glissé pendant ce temps : recommencer après */
int px0, py, py1, pn, psy, perr, pq, pr, pdh, psx0, psx1, pdeja, pdirect;

void charge(int i);

char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

char *nombre(char *d, unsigned n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}

/* a x b / c, arrondi vers le bas (le produit sur 32 bits ; le quotient doit tenir en 16) */
int muldiv(unsigned a, unsigned b, unsigned c) {
    unsigned h, l, q;
    int i;
    l = a * b;
    h = mulhu(a, b);
    q = 0;
    for (i = 0; i < 16; i++) {
        h = h << 1 | l >> 15;
        l <<= 1;
        q <<= 1;
        if (h >= c) { h -= c; q |= 1; }
    }
    return q;
}

/* ---- la mémoire de la carte ---- */
void gm_copie(unsigned h, unsigned l, int *d, int n, int ecrit) {    /* n mots à partir de l'adresse (h, l) */
    int k, o;
    while (n) {
        o = l & 0xFFF;
        k = 4096 - o;
        if (k > n) k = n;
        GWIN_BANK = h << 4 | l >> 12;
        if (ecrit) memcpy((int *)GFX_FENETRE + o, d, k);
        else memcpy(d, (int *)GFX_FENETRE + o, k);
        d += k;
        n -= k;
        l += k;
        if (l < (unsigned)k) h++;
    }
}

void attend_carte(void) { while (GFX_STAT & 2) ; }

/* l'adresse du mot y x large + x à partir de (h0, l0), dans a[0] (fort) et a[1] */
void adresse(unsigned *a, unsigned h0, unsigned l0, unsigned y, unsigned large, unsigned x) {
    unsigned h, l, m;
    h = mulhu(y, large);
    l = y * large;
    m = l + x;
    h += m < l;
    l = m + l0;
    h += l < m;
    a[0] = h + h0;
    a[1] = l;
}

/* ---- les noms du dossier ---- */
void nom_de(int i, char *d) { lire_banque(bk, idx[i] * NNOM, (int *)d, NNOM); }

int est_bmp(char *n) {
    int k;
    k = strlen(n) - 4;
    return k > 0 && !strcmp(n + k, ".BMP");
}

void liste(void) {
    char n[NNOM], m[NNOM];
    int t[3], k, r, a, b, c, i;
    nn = 0;
    for (k = 0; (r = lister(".", k, n, t)) > 0 && nn < NMAX; k++) {
        if ((t[2] & 0x10) || !est_bmp(n)) continue;
        a = 0;
        b = nn;
        while (a < b) {            /* la place par dichotomie */
            c = (a + b) >> 1;
            nom_de(c, m);
            if (strcmp(n, m) < 0) b = c; else a = c + 1;
        }
        for (i = nn; i > a; i--) idx[i] = idx[i - 1];
        idx[a] = nn;
        ecrire_banque(bk, nn * NNOM, (int *)n, NNOM);
        nn++;
    }
}

int rang(char *n) {
    char m[NNOM];
    int i;
    for (i = 0; i < nn; i++) {
        nom_de(i, m);
        if (!strcmp(n, m)) return i;
    }
    return -1;
}

/* ---- le dessin ---- */
void demande_images(void) {
    int oui;
    oui = lecture || presentation || peint;
    if (oui != en_images) images(f, en_images = oui);
}

void mon_titre(void) {
    char t[64], *s;
    if (!iw && !lecture) { titre(f, nom[0] ? nom : "Images"); return; }
    s = cat(cat(t, nom), "  ");
    s = nombre(s, lecture ? niw : iw);
    s = cat(s, "\xD7");
    s = nombre(s, lecture ? nih : ih);
    if (cur >= 0) {
        s = nombre(cat(s, "  ("), cur + 1);
        cat(nombre(cat(s, "/"), nn), ")");
    }
    titre(f, t);
}

void bande(void) {
    if (!msg[0]) return;
    rect(f, 0, haut - 20, larg, 20, SOMBRE);
    texte(f, 8, haut - 18, msg, BLANC, TRANSPARENT);
}

int plus_large(void) {             /* iw x haut > ih x larg */
    unsigned h1, l1, h2, l2;
    h1 = mulhu(iw, haut); l1 = iw * haut;
    h2 = mulhu(ih, larg); l2 = ih * larg;
    return h1 > h2 || (h1 == h2 && l1 > l2);
}

/* d[i] = s[x[i]], pour i de 0 à n - 1 (n >= 1) */
void prend(int *d, int *s, int *x, int n);
asm(".func _prend\n"
"        ADDI R6,R6,-2\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        LW   R4,2(R6)\n"
"prd:    LW   R5,0(R3)\n"
"        LWX  R5,R2,R5\n"
"        SW   R5,0(R1)\n"
"        INC  R1\n"
"        INC  R3\n"
"        ADDI R4,R4,-1\n"
"        BNE  prd\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        ADDI R6,R6,2\n"
"        RET\n");

/* les bords, puis l'image ; (ox, oy, dw, dh) sont à jour. Les copies de la carte sont faites tout de suite ; sinon on prépare, et
   peint_lignes() pose les lignes, quelques dizaines de ms à la fois */
void peint_image(void) {
    int x0, x1, y0, y1, n, x, v, q, r, errx, sx;
    int *xt;
    peint = 0;
    x0 = ox > 0 ? ox : 0;
    y0 = oy > 0 ? oy : 0;
    x1 = ox + dw < larg ? ox + dw : larg;
    y1 = oy + dh < haut ? oy + dh : haut;
    if (x0) rect(f, 0, 0, x0, haut, FOND_V);
    if (x1 < pas) rect(f, x1, 0, pas - x1, haut, FOND_V);
    if (y0) rect(f, x0, 0, x1 - x0, y0, FOND_V);
    if (y1 < haut) rect(f, x0, y1, x1 - x0, haut - y1, FOND_V);
    if (x1 <= x0 || y1 <= y0) return;
    if (dw == gw && dh == gh) {    /* à la taille gardée : la carte copie */
        cible(f);
        place(12);
        gfx(0x0102, base_h, base_l, gpas, gh);
        gfx(0x0500, x0 - ox, y0 - oy, x1 - x0, y1 - y0, x0, y0);
        return;
    }
    n = x1 - x0;
    xt = bm_brut;                  /* la ligne du fichier ne sert pas quand on dessine */
    /* la colonne gardée de chaque colonne montrée : floor((x - ox) * gw / dw) */
    v = x0 - ox;
    sx = muldiv(v, gw, dw);
    errx = v * gw - sx * dw;       /* le reste, exact même si les produits débordent */
    q = gw / dw;
    r = gw % dw;
    for (x = 0; x < n; x++) {
        xt[x] = sx;
        sx += q;
        errx += r;
        if (errx >= dw) { errx -= dw; sx++; }
    }
    psx0 = xt[0];
    psx1 = xt[n - 1] + 1;
    for (x = 0; x < n; x++) xt[x] -= psx0;
    v = y0 - oy;
    psy = muldiv(v, gh, dh);
    perr = v * gh - psy * dh;
    pq = gh / dh;
    pr = gh % dh;
    pdh = dh;
    px0 = x0;
    pn = n;
    py = y0;
    py1 = y1;
    pdeja = -1;
    pdirect = 0;
    peint = 1;
}

void peint_lignes(void) {
    int x, k, o, n, sx0, sx1;
    unsigned a[2], t;
    int *srow, *xt;
    t = ms();
    attend_carte();
    xt = bm_brut;
    srow = bm_brut + BM_MAX + 2;
    n = pn;
    sx0 = psx0;
    sx1 = psx1;
    while (py < py1 && ms() - t < PEINT) {
        if (psy != pdeja) {
            pdeja = psy;
            adresse(a, base_h, base_l, psy, gpas, sx0);
            o = a[1] & 0xFFF;
            /* très réduite : lire dans la carte les seuls pixels montrés, si la ligne tient dans une page */
            pdirect = sx1 - sx0 > n + (n >> 2) && sx1 - sx0 <= 4096 - o;
            if (pdirect) {
                GWIN_BANK = a[0] << 4 | a[1] >> 12;
                prend(srow, (int *)GFX_FENETRE + o, xt, n);
            } else gm_copie(a[0], a[1], srow, sx1 - sx0, 0);
        }
        adresse(a, adr[0], adr[1], py, pas, px0);
        if (pdirect) gm_copie(a[0], a[1], srow, n, 1);
        else
        for (x = 0; x < n; x += k) {
            o = a[1] & 0xFFF;
            k = 4096 - o;
            if (k > n - x) k = n - x;
            GWIN_BANK = a[0] << 4 | a[1] >> 12;
            prend((int *)GFX_FENETRE + o, srow, xt + x, k);
            a[1] += k;
            if (a[1] < (unsigned)k) a[0]++;
        }
        psy += pq;
        perr += pr;
        if (perr >= pdh) { perr -= pdh; psy++; }
        py++;
    }
    if (py >= py1) peint = 0;
}

/* la taille et le coin de l'image à l'écran */
void place_image(void) {
    if (!zoom) {
        if (iw <= larg && ih <= haut) { dw = iw; dh = ih; }
        else if (plus_large()) { dw = larg; dh = muldiv(ih, larg, iw); }
        else { dh = haut; dw = muldiv(iw, haut, ih); }
    } else {
        dw = muldiv(iw, zoom, 2);
        dh = muldiv(ih, zoom, 2);
    }
    if (!dw) dw = 1;
    if (!dh) dh = 1;
    if (dw <= larg) ox = (larg - dw) >> 1;
    else {
        if (ox > 0) ox = 0;
        if (ox < larg - dw) ox = larg - dw;
    }
    if (dh <= haut) oy = (haut - dh) >> 1;
    else {
        if (oy > 0) oy = 0;
        if (oy < haut - dh) oy = haut - dh;
    }
}

void dessine(void) {
    char t[64];
    int l, x;
    peint = a_refaire = 0;
    if (lecture) {
        rect(f, 0, 0, pas, haut, FOND_V);
        x = larg / 2 - 96;
        rect(f, x, haut / 2 - 22, 192, 44, SOMBRE);
        cat(nombre(cat(cat(t, nom), " : "), pourcent), " %");
        l = strlen(t);
        texte(f, larg / 2 - 4 * l, haut / 2 - 18, t, BLANC, TRANSPARENT);
        rect(f, x + 8, haut / 2 + 6, 176, 8, NOIR);
        rect(f, x + 8, haut / 2 + 6, muldiv(176, pourcent, 100), 8, BLEU);
    } else if (iw) {
        place_image();
        peint_image();
        if (peint) peint_lignes();
    } else {
        rect(f, 0, 0, pas, haut, FOND_V);
        if (!msg[0]) {
            x = larg / 2 - 140;
            texte(f, x < 0 ? 0 : x, haut / 2 - 8, "aucune image .BMP dans ce dossier", BLANC, TRANSPARENT);
        }
    }
    bande();
    montrer(f);
    demande_images();
}

void continue_peinture(void) {     /* une tranche de plus */
    peint_lignes();
    bande();
    montrer(f);
    if (!peint && a_refaire) dessine();
    else demande_images();
}

void message(char *s) {
    char *p;
    int i;
    p = msg;
    for (i = 0; s[i] && i < 62; i++) *p++ = s[i];
    *p = 0;
}

void message_nom(char *s) {
    char t[64];
    cat(cat(cat(t, nom), " : "), s);
    message(t);
}

/* ---- la lecture ---- */
void arrete_lecture(void) {
    lecture = 0;
    arretee = 1;
    iw = ih = 0;
    message("lecture arr\xEAt\xE9" "e");
    demande_images();
    mon_titre();
    dessine();
}

/* la place pour une image de w x h, un pixel sur r ; 0 si la carte n'a pas assez de mémoire */
int reserve(int w, int h, int r) {
    unsigned zl, zh, nl, nh, sl, sh, a;
    int n;
    red = r;
    gw = (w + r - 1) / r;
    gh = (h + r - 1) / r;
    gpas = gw + 1 & -2;
    zl = pas * haut;
    zh = mulhu(pas, haut);
    nl = gpas * gh;
    nh = mulhu(gpas, gh);
    sl = zl;
    sh = zh;
    for (n = 1; sh < nh || (sh == nh && sl < nl); n++) {
        a = sl + zl;
        sh += zh + (a < sl);
        sl = a;
    }
    if (!cacher(f, n, adr)) return 0;
    base_l = adr[1] + zl;
    base_h = adr[0] + zh + (base_l < zl);
    return 1;
}

void charge(int i) {               /* l'image i de la liste ; -1 : celle qui s'appelle nom */
    int e, r;
    if (i >= 0) { cur = i; nom_de(i, nom); }
    msg[0] = 0;
    lecture = arretee = 0;
    peint = 0;                     /* bm_brut va servir à lire */
    e = bm_ouvre(nom);
    if (e) {
        message_nom(bm_erreur(e));
        mon_titre();
        if (iw) { titre(f, nom); }
        demande_images();
        dessine();
        t_pres = ms();
        return;
    }
    niw = bm_l;
    nih = bm_h;
    iw = ih = 0;
    for (r = 1; r <= 16 && !reserve(niw, nih, r); r += r) ;
    if (r > 16) {
        message_nom("pas assez de m\xE9moire");
        mon_titre();
        demande_images();
        dessine();
        return;
    }
    lecture = 1;
    lues = pourcent = 0;
    ox = oy = 0;
    demande_images();
    mon_titre();
    dessine();
}

void lit_un_peu(void) {
    unsigned t, a[2];
    int y, x, p;
    t = ms();
    attend_carte();
    do {
        y = bm_ligne();
        if (y < 0) {
            lecture = 0;
            message_nom(bm_erreur(BM_CARTE));
            demande_images();
            mon_titre();
            dessine();
            return;
        }
        if (red == 1 || !(y % red)) {
            if (red > 1) {
                for (x = 1; x < gw; x++) bm_pix[x] = bm_pix[x * red];
                y /= red;
            }
            adresse(a, base_h, base_l, y, gpas, 0);
            gm_copie(a[0], a[1], bm_pix, gw, 1);
        }
        lues++;
    } while (lues < nih && ms() - t < PART);
    if (lues == nih) {
        lecture = 0;
        iw = niw;
        ih = nih;
        if (red > 1) message("m\xE9moire : image charg\xE9" "e en plus petit");
        demande_images();
        mon_titre();
        dessine();
        t_pres = ms();
        return;
    }
    p = muldiv(lues, 100, nih);
    if (p != pourcent) {
        pourcent = p;
        dessine();
    }
}

/* ---- les gestes ---- */
void change(int d) {               /* l'image d'avant ou d'après */
    if (nn) charge(cur < 0 ? (d > 0 ? 0 : nn - 1) : (cur + d + nn) % nn);
}

/* le zoom z autour du point (x, y) de la fenêtre : le pixel de l'image qui y était y reste */
void met_zoom(int z, int x, int y) {
    int u, v, nl, nh;
    if (!iw || lecture) return;
    place_image();
    u = x - ox;
    v = y - oy;
    if (u < 0) u = 0;
    if (v < 0) v = 0;
    if (u >= dw) u = dw - 1;
    if (v >= dh) v = dh - 1;
    zoom = z;
    if (z) {
        nl = muldiv(iw, z, 2);
        nh = muldiv(ih, z, 2);
        ox = x - muldiv(u, nl ? nl : 1, dw);
        oy = y - muldiv(v, nh ? nh : 1, dh);
    }
    msg[0] = 0;
    dessine();
}

int zoom_voisin(int d) {           /* le zoom d'après (d > 0) ou d'avant celui qu'on voit, pour l'image iw x ih ; 0 : aucun */
    int z, w, h;
    if (zoom) z = d > 0 ? zoom * 2 : zoom >> 1;
    else {
        place_image();
        for (z = d > 0 ? 1 : 8; z && z <= 8; z = d > 0 ? z * 2 : z >> 1) {
            w = muldiv(iw, z, 2);
            h = muldiv(ih, z, 2);
            if (d > 0 ? w > dw || h > dh : w < dw && h < dh) break;
        }
    }
    return z < 1 || z > 8 ? 0 : z;
}

/* Sans image à l'écran (lecture en cours ou arrêtée) : on change seulement l'affichage à venir, et une lecture arrêtée repart.
   z = -1 : le zoom d'après, -2 : celui d'avant. */
void affichage_a_venir(int z) {
    if (z < 0) {
        iw = niw;
        ih = nih;
        z = zoom_voisin(z == -1 ? 1 : -1);
        iw = ih = 0;
        if (z) zoom = z;
    } else zoom = z;
    if (arretee) charge(-1);
}

void cran(int d, int x, int y) {   /* d > 0 : plus grand */
    int z;
    if (lecture || arretee) { affichage_a_venir(d > 0 ? -1 : -2); return; }
    if (!iw) return;
    z = zoom_voisin(d);
    if (z) met_zoom(z, x, y);
}

int touche(int c) {                /* 0 : quitter */
    int x, y, z;
    if (c >= 'A' && c <= 'Z') c += 32;
    z = -3;                        /* l'affichage demandé, si c'est une touche d'affichage */
    if (c == '1' || c == '&') z = 2;
    else if (c == '0' || c == 0xE0) z = 0;
    else if (c == '+' || c == '=') z = -1;
    else if (c == '-' || c == ')') z = -2;
    if (z != -3 && (lecture || arretee)) {     /* elle n'arrête pas la lecture : elle la relance avec ce nouvel affichage */
        presentation = 0;
        demande_images();
        affichage_a_venir(z);
        return 1;
    }
    if (lecture) {
        arrete_lecture();
        if (c == T_ECHAP) { presentation = 0; demande_images(); return 1; }
    }
    if (presentation) {
        presentation = 0;
        demande_images();
        if (c == T_ECHAP || c == 'f') return 1;
    }
    if (c == T_ECHAP) return 0;
    souris(f, &x, &y);
    if (x < 0 || x >= larg || y < 0 || y >= haut) { x = larg / 2; y = haut / 2; }
    if (c == T_GAUCHE || c == T_PGHAUT) change(-1);
    else if (c == T_DROITE || c == T_PGBAS) change(1);
    else if (c == '1' || c == '&') met_zoom(2, x, y);
    else if (c == '0' || c == 0xE0) met_zoom(0, x, y);
    else if (c == '+' || c == '=') cran(1, x, y);
    else if (c == '-' || c == ')') cran(-1, x, y);
    else if (c == 'f' && nn) {
        presentation = 1;
        t_pres = ms();
        demande_images();
    }
    return 1;
}

void argument(char *a) {           /* « DOSSIER/NOM.BMP » : on va dans le dossier, nom = le fichier */
    char *p, *q;
    int i;
    while (*a == ' ') a++;
    for (i = 0; a[i]; i++) if (a[i] >= 'a' && a[i] <= 'z') a[i] -= 32;
    while (i && a[i - 1] == ' ') a[--i] = 0;
    for (p = q = a; *p; p++) if (*p == '/') q = p + 1;
    if (q > a) {
        i = q - a == 1;            /* « /NOM » : la racine */
        q[-1] = 0;
        changer_dossier(i ? "/" : a);
    }
    for (i = 0; q[i] && i < NNOM - 1; i++) nom[i] = q[i];
    nom[i] = 0;
}

int trop_vieux(void) {
    struct evt e;
    f = fenetre("Images", 360, 48);
    if (f < 0) return 1;
    effacer(f, GRIS);
    texte(f, 8, 8, "Il faut un noyau 0x0F01 ou plus r\xE9" "cent.", NOIR, TRANSPARENT);
    montrer(f);
    for (;;) {
        evenement(f, &e);
        if (e.type == FERMER || e.type == TOUCHE || e.type == APPUI) return 1;
    }
}

int main(void) {
    struct evt e;
    char a[64];
    if (version() < 0x0F01) return trop_vieux();
    f = fenetre("Images", L0, H0);
    if (f < 0) return 1;
    etirable(f, LMIN, HMIN);
    larg = L0;
    haut = H0;
    pas = L0;
    bk = banque(0);
    if (!cacher(f, 0, adr)) { adr[0] = adr[1] = 0; }
    a[0] = 0;
    lire_arguments(a, 64);
    argument(a);
    liste();
    if (nom[0]) {
        cur = rang(nom);
        charge(-1);
    } else if (nn) charge(0);
    else dessine();
    for (;;) {
        evenement(f, &e);
        if (e.type == FERMER) break;
        if (e.type == IMAGE) {
            if (lecture) lit_un_peu();
            else if (peint) continue_peinture();
            else if (presentation && ms() - t_pres >= 5000) {
                t_pres = ms();
                change(1);
            }
        } else if (e.type == TOUCHE) {
            if (!touche(e.touche)) break;
        } else if (e.type == APPUI) {
            if (presentation) { presentation = 0; demande_images(); }
            if (e.boutons == B_GAUCHE) { glisse = 1; gx = e.x; gy = e.y; }
        } else if (e.type == LACHE) glisse = 0;
        else if (e.type == BOUGE) {
            if (glisse && (e.boutons & B_GAUCHE) && iw && !lecture && (dw > larg || dh > haut)) {
                ox += e.x - gx;
                oy += e.y - gy;
                gx = e.x;
                gy = e.y;
                msg[0] = 0;
                if (peint) a_refaire = 1; else dessine();
            }
        } else if (e.type == MOLETTE) cran(e.touche, e.x, e.y);
        else if (e.type == TAILLE) {
            if (!redimensionner(f, e.x, e.y)) continue;
            larg = e.x;
            haut = e.y;
            pas = larg + 1 & -2;
            if (iw || lecture || arretee) {    /* la mémoire cachée est rendue : on relit */
                iw = ih = 0;
                charge(-1);
            } else dessine();
        }
    }
    fermer_fenetre(f);
    return 0;
}
