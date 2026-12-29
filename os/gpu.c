/* gpu.c : le pilote de la carte graphique (rapport 05 §10). C'est le SEUL fichier du noyau qui écrit
   dans GFX_CMD ou dans les registres de la carte ; quand la carte refaite (rapport 17 d'IM-1-gfx) sera
   là, seul ce fichier changera. Repris de lib/dessin.c.

   Mémoire de la carte (rapport 05 §4), en mots de 16 bits :
     0x000000  écran A, 1280 x 720          0x0E1000  écran B (double tampon)
     0x1C2000  8 polices coloriées de 128 x 256 (32 768 mots chacune)
     0x202000  le pointeur (12 x 17)         0x202100 - 0x3EFFFF  surfaces des fenêtres, par blocs de 64 mots

   Sur le Mac (sans IM1), les commandes sont écrites dans un journal (gjournal) : les essais les
   rejouent dans gfx_model.py. */

enum { ECRAN_L = 1280, ECRAN_H = 720, CLE = 0xF81F };
#ifdef IM1
#define GFX_CAPS (*(unsigned *)0xF0B4)   /* rapport 18 d'IM-1-gfx §2 : 2 = carte v2, 0 = étapes 9 et 10 */
#endif
enum { BLOC0 = 0x8084, BLOC1 = 0xFC00, NLIB = 48 };    /* blocs de 64 mots des surfaces de fenêtres */

struct surface {                   /* une image dans la mémoire de la carte */
    unsigned h, l;                 /* adresse : bits 21-16, puis 15-0 */
    int large, haut;               /* en pixels ; la largeur est paire */
};

struct surface gecran[2];          /* écrans A et B */
int gvisible;                      /* celui que l'on voit ; on dessine dans l'autre */
struct surface gcurs;              /* le pointeur */
int gcarte;                        /* carte() : bit 0 = LINE_V, bit 1 = carte v2 (rapport 18 d'IM-1-gfx ; §10.1) */
int glibre;                        /* places que l'on sait libres dans la file */
int cfond = 0x4518;                /* la couleur du fond : le réglage 0 (rapport 30 §3) */

/* ---- l'accès à la carte ---- */
int glibrecmd;                     /* 1 : un programme envoie ses propres commandes (cible()) : on ne suppose rien */
#ifdef IM1
void gplace(int n) {               /* lire GFX_FREE est lent : on compte de notre côté */
    glibre -= n;
    if (glibre < 0 || glibrecmd) {
        while ((glibre = GFX_FREE) < n) ;
        glibre -= n;
    }
}
void gattend(void) { while (GFX_STAT & 2) ; }
#endif

/* ---- ce que la carte a déjà reçu : on ne le redonne pas ---- */
unsigned gc_h, gc_l, gs_h, gs_l;
int gc_w, gc_ht, gs_w, gk;
int gc_ok, gs_ok, gk_ok;

void ginvalide(void) { gc_ok = gs_ok = gk_ok = 0; }

void gcible(struct surface *s) {
    if (gc_ok && gc_h == s->h && gc_l == s->l && gc_w == s->large && gc_ht == s->haut) return;
    gc_h = s->h; gc_l = s->l; gc_w = s->large; gc_ht = s->haut;
    gc_ok = !glibrecmd;
    gplace(5);
    gfx(0x0100, s->h, s->l, s->large, s->haut);
}
void gsource(struct surface *s) {
    if (gs_ok && gs_h == s->h && gs_l == s->l && gs_w == s->large) return;
    gs_h = s->h; gs_l = s->l; gs_w = s->large;
    gs_ok = !glibrecmd;
    gplace(5);
    gfx(0x0102, s->h, s->l, s->large, s->haut);
}
void gcle(int c) {
    if (gk_ok && gk == c) return;
    gk = c;
    gk_ok = !glibrecmd;
    gplace(2);
    gfx(0x0600, c);
}

void gefface(int c) { gplace(3); gfx(0x0201, c, 0); }
void grect(int x, int y, int l, int h, int c) { gplace(6); gfx(0x0300, x, y, l, h, c); }
void gligne(int x0, int y0, int x1, int y1, int c) { gplace(6); gfx(0x0400, x0, y0, x1, y1, c); }
void gblit(int cle, int sx, int sy, int l, int h, int x, int y) { gplace(7); gfx(0x0500 | cle, sx, sy, l, h, x, y); }

/* ---- surfaces des fenêtres : liste des blocs libres, rangée par adresse ---- */
unsigned libd[NLIB], libn[NLIB];
int nlib;

unsigned gblocs(int large, int haut) {          /* blocs de 64 mots pour large x haut */
    unsigned lo;
    lo = large * haut;
    return (mulhu(large, haut) << 10 | lo >> 6) + ((lo & 63) != 0);
}

int gsurface(struct surface *s, int large, int haut) {   /* 0 = plus de place */
    unsigned n, d;
    int i;
    large = (large + 1) & -2;
    n = gblocs(large, haut);
    for (i = 0; i < nlib; i++) if (libn[i] >= n) break;
    if (i == nlib) return 0;
    d = libd[i];
    libd[i] += n;
    libn[i] -= n;
    if (!libn[i]) {
        nlib--;
        for (; i < nlib; i++) { libd[i] = libd[i + 1]; libn[i] = libn[i + 1]; }
    }
    s->h = d >> 10;
    s->l = (d & 1023) << 6;
    s->large = large;
    s->haut = haut;
    return 1;
}

/* Les blocs libres de la carte (n° 41) : leur nombre, et le plus grand morceau d'un seul tenant. */
void glibres(int *total, int *plus) {
    int i;
    unsigned t, g;
    t = g = 0;
    for (i = 0; i < nlib; i++) {
        t += libn[i];
        if (libn[i] > g) g = libn[i];
    }
    *total = t;
    *plus = g;
}

/* La 1re page de 4 096 mots au-dessus de la dernière surface (rapport 09 §10.1) : les blocs d'après sont tous libres. */
int gpage(void) {
    unsigned d;
    d = BLOC1;
    if (nlib && libd[nlib - 1] + libn[nlib - 1] == d) d = libd[nlib - 1];
    return d + 63 >> 6;
}

void grend(struct surface *s) {
    unsigned d, n;
    int i, j;
    d = s->h << 10 | s->l >> 6;
    n = gblocs(s->large, s->haut);
    for (i = 0; i < nlib && libd[i] < d; i++) ;
    if (i && libd[i - 1] + libn[i - 1] == d) {          /* collé au bloc d'avant */
        libn[i - 1] += n;
        if (i < nlib && d + n == libd[i]) {
            libn[i - 1] += libn[i];
            nlib--;
            for (j = i; j < nlib; j++) { libd[j] = libd[j + 1]; libn[j] = libn[j + 1]; }
        }
        return;
    }
    if (i < nlib && d + n == libd[i]) { libd[i] = d; libn[i] += n; return; }
    if (nlib == NLIB) return;      /* liste pleine : ces blocs sont perdus jusqu'au départ suivant */
    for (j = nlib; j > i; j--) { libd[j] = libd[j - 1]; libn[j] = libn[j - 1]; }
    libd[i] = d;
    libn[i] = n;
    nlib++;
}

/* La surface s passe à large x haut ; son image est perdue. Rend 0 si la place manque, même en rendant s (avec les blocs libres
   qui la touchent) : rien n'a changé alors (rapport 30 §2). */
int grefait(struct surface *s, int large, int haut) {
    unsigned d, n, v, m;
    int i;
    d = s->h << 10 | s->l >> 6;
    n = v = gblocs(s->large, s->haut);
    m = gblocs(large + 1 & -2, haut);
    for (i = 0; i < nlib && libn[i] < m; i++) if (libd[i] + libn[i] == d || libd[i] == d + n) v += libn[i];
    if (i == nlib && v < m) return 0;
    grend(s);
    return gsurface(s, large, haut);
}

/* ---- polices : 8 au plus, coloriées quand un couple de couleurs sert pour la première fois ----
   La 0 et la 1 sont celles du noyau (noir et blanc sur transparent) ; quand les 8 sont prises, la
   dernière est recoloriée pour chaque nouveau couple. Papier transparent = CLE (TRANSPARENT d'irx.h,
   rapport 05 v0.4) : la police est dessinée sur CLE et copiée avec la clé. */
struct surface gpol[8];
int gnpol, gencres[8], gpapiers[8];

#ifdef IM1
/* La police (lib/police.s : 8 mots par caractère, deux lignes par mot) arrive avec le noyau, mais ne sert qu'ici : au départ,
   gpolice_range() la copie dans la banque 44 de SDRAM, et ses 2 048 mots de RAM deviennent tdem (lancer.c), mis à zéro. */
enum { B_POLICE = 44 };
extern unsigned police[];
void bk_lit(int b, int adr, char *d, int n);       /* lancer.c */
void gpolice_range(void) {
    int i, b1;
    b1 = BANK1;
    BANK1 = B_POLICE;
    for (i = 0; i < 2048; i++) { FENETRE1[i] = police[i]; police[i] = 0; }
    BANK1 = b1;
}
void gcolorie(struct surface *p, int encre, int papier) {
    unsigned a, h, o, *d, *q, b, m[8];
    int c, y, x;
    gattend();
    for (c = 0; c < 256; c++) {
        o = ((c & 0xF0) << 7) + ((c & 15) << 3);
        a = p->l + o;
        h = p->h + (a < o);        /* la retenue : une police peut passer d'une banque de 64 K mots à la suivante */
        bk_lit(B_POLICE, c << 3, (char *)m, 8);
        q = m;
        for (y = 0; y < 16; y++) {
            GWIN_BANK = h << 4 | a >> 12;
            d = GFX_FENETRE + (a & 0xFFF);
            b = y & 1 ? *q++ << 8 : *q;
            for (x = 0; x < 8; x++) {
                *d++ = b & 0x8000 ? encre : papier;
                b <<= 1;
            }
            a += 128;
            if (a < 128) h++;
        }
    }
}
#else
void gcolorie(struct surface *p, int encre, int papier) {
    if (gjournal) fprintf(gjournal, "P %X %X %X %X\n", p->h, p->l, encre & 0xFFFF, papier & 0xFFFF);
}
#endif

struct surface *gpolice(int encre, int papier) {
    int i;
    for (i = 0; i < gnpol; i++) if (gencres[i] == encre && gpapiers[i] == papier) return gpol + i;
    if (i == 8) i = 7;
    else gnpol++;
    gencres[i] = encre;
    gpapiers[i] = papier;
    gcolorie(gpol + i, encre, papier);
    return gpol + i;
}

/* v2 (§10.2 ; rapport 18 §4) : SET_TEXT (5 mots ; p0 = 1 : papier transparent), puis GLYPH (1 mot) par caractère ; la
   carte avance x de 8 à chaque GLYPH. Seulement pour des caractères entiers dans la cible : voir ktexte(). */
void gset_texte(int x, int y, int encre, int papier) { gplace(5); gfx(0x0A00 | (papier == CLE), x, y, encre, papier); }
void gglyphe(int c) { gplace(1); gfx(0x0B00 | c); }

/* ---- le pointeur : CURSEUR de maquettes/bureau.py ; et la montre de l'attente (rapport 18 §4) ----
   Une ligne de 12 pixels = 2 mots, colonne 0 en bit 11 : ses pixels noirs, puis ses pixels blancs ; le reste est transparent. */
enum { CURS_L = 12, CURS_H = 17 };
unsigned gfleche[] = {
    0x000, 0x800, 0x000, 0xC00, 0x400, 0xA00, 0x600, 0x900, 0x700, 0x880, 0x780, 0x840,
    0x7C0, 0x820, 0x7E0, 0x810, 0x7F0, 0x808, 0x7F8, 0x804, 0x7C0, 0x83E, 0x6C0, 0x920,
    0x460, 0xA90, 0x060, 0xC90, 0x030, 0x848, 0x030, 0x048, 0x000, 0x030
};
unsigned gmontre[] = {
    0x1F8, 0x000, 0x108, 0x0F0, 0x168, 0x090, 0x3FC, 0x000, 0x606, 0x1F8, 0xC43, 0x3BC,
    0x841, 0x7BE, 0x841, 0x7BE, 0x841, 0x7BE, 0x879, 0x786, 0x801, 0x7FE, 0xC03, 0x3FC,
    0x606, 0x1F8, 0x3FC, 0x000, 0x168, 0x090, 0x108, 0x0F0, 0x1F8, 0x000
};
int mo_x, mo_y;                    /* où est le pointeur sur l'écran visible : compose() */
int mo_on;                         /* 1 : la montre y est à la place de la flèche */
unsigned mo_t;                     /* le début de l'attente */

#ifdef IM1
void gpointeur(void) {
    unsigned *d, *f, m;
    int y;
    gattend();
    GWIN_BANK = gcurs.h << 4 | gcurs.l >> 12;
    d = GFX_FENETRE + (gcurs.l & 0xFFF);
    f = gfleche;
    for (y = 0; y < CURS_H; y++) {
        for (m = 0x800; m; m >>= 1) *d++ = f[0] & m ? 0 : f[1] & m ? 0xFFFF : CLE;
        f += 2;
    }
}

/* met = 1 : la montre à la place de la flèche, sur l'écran visible ; ce qu'il y avait est gardé dans tdem (mots 384 à 587 : fa_ab et fa_ab2
   de fat.c, dont une recherche n'a plus besoin ; fa_chemin(), qui les remplit, appelle mo_fin() d'abord). met = 0 : il est remis. Tout passe par la fenêtre 0xE000 (GWIN_BANK est rendu) : rien n'est envoyé dans la file de commandes,
   le programme peut donc être au milieu de ses dessins, même avec ses propres commandes (cible()). Un pixel que la flèche
   cachait et que la montre laisse voir (ses coins) prend la couleur du fond juste à sa droite. */
extern int tdem[];                 /* lancer.c */
int temps(void);                   /* noyau.c */
void mo_dessine(int met) {
    unsigned h, l, a, m, v, fond, g, *p, *q, *w, *f;
    int x, y;
    g = GWIN_BANK;
    fond = cfond;
    q = (unsigned *)tdem + 384;
    f = gfleche;
    w = gmontre;
    for (y = mo_y; w < gmontre + 2 * CURS_H && y < ECRAN_H; y++) {
        l = y * ECRAN_L + gecran[gvisible].l;       /* le début de la ligne */
        h = mulhu(y, ECRAN_L) + gecran[gvisible].h + (l < gecran[gvisible].l);
        for (x = CURS_L - 1; x >= 0; x--) {
            if (mo_x + x >= ECRAN_L) continue;
            a = l + mo_x + x;
            GWIN_BANK = h + (a < l) << 4 | a >> 12;
            p = GFX_FENETRE + (a & 0xFFF);
            if (met) {
                m = 0x800 >> x;
                v = q[x] = *p;
                if ((f[0] | f[1]) & m) v = fond;
                else fond = v;
                *p = w[0] & m ? 0 : w[1] & m ? 0xFFFF : v;
            } else *p = q[x];
        }
        q += CURS_L;
        f += 2;
        w += 2;
    }
    GWIN_BANK = g;
}
#else
void gpointeur(void) { if (gjournal) fprintf(gjournal, "M %X %X\n", gcurs.h, gcurs.l); }
void mo_dessine(int met) { (void)met; }
#endif

/* Une attente commence par mo_t = temps() ; mo_tic() à chaque secteur lu ; mo_fin() à la fin. */
void mo_tic(void) {
    if (mo_on || (unsigned)(temps() - mo_t) <= 300) return;
    mo_on = 1;
    mo_dessine(1);
}
void mo_fin(void) {
    if (!mo_on) return;
    mo_on = 0;
    mo_dessine(0);
}

/* ---- départ et fin ---- */
int gdebut(void) {                 /* 0 = pas de carte graphique utilisable */
    int i;
#ifdef IM1
    int t;
    if (GFX_ID != 0x6F01) return 0;
    t = TIMER_MS;
    while (!(GFX_STAT & 0x100)) if (TIMER_MS - t > 3000) return 0;     /* auto-test de la SDRAM */
    if ((GFX_STAT & 0x230) != 0x30) return 0;                          /* SDRAM prête, 720p, pas d'erreur */
    gcarte = GFX_STAT >> 12 & 1;
    if (GFX_CAPS >= 2) gcarte |= 2;                                     /* carte v2 (§10.1) */
#endif
    glibre = 0;
    glibrecmd = 0;
    ginvalide();
    gecran[0].h = 0; gecran[0].l = 0;
    gecran[1].h = 0x0E; gecran[1].l = 0x1000;
    for (i = 0; i < 2; i++) { gecran[i].large = ECRAN_L; gecran[i].haut = ECRAN_H; }
    for (i = 0; i < 8; i++) {
        gpol[i].h = 0x1C + (i >> 1);
        gpol[i].l = i & 1 ? 0xA000 : 0x2000;
        gpol[i].large = 128;
        gpol[i].haut = 256;
    }
    gnpol = 0;
    gcurs.h = 0x20; gcurs.l = 0x2000; gcurs.large = CURS_L; gcurs.haut = CURS_H;
    libd[0] = BLOC0;
    libn[0] = BLOC1 - BLOC0;
    nlib = 1;
    if (!(gcarte & 2)) {           /* ancienne carte : police 0 noir et 1 blanc sur transparent ; v2 : à la demande (§10.2) */
        gpolice(0, CLE);
        gpolice(0xFFFF, CLE);
    }
    gpointeur();
    gvisible = 0;
    for (i = 0; i < 2; i++) { gcible(gecran + i); gefface(cfond); }
#ifdef IM1
    gattend();
    DISP_BASE_H = 0;
    DISP_BASE_L = 0;
    DISP_W = ECRAN_L;
    DISP_H = ECRAN_H;
    GFX_DISP = 1;                  /* image F16 x 1, sans le texte */
#endif
    return 1;
}

void gfin(void) {                  /* rend l'affichage du moniteur */
#ifdef IM1
    gattend();
    GFX_DISP = 0;
    DISP_BASE_H = 0;
    DISP_BASE_L = 0;
    DISP_W = 640;
    DISP_H = 360;
#endif
}

#ifdef IM1
/* Après un programme en plein écran (outil.c) : l'affichage du noyau, encore éteint (GFX_DISP = 0), et l'état du moteur au reset ;
   la carte a oublié sa cible et sa source. */
void gretour(void) {
    struct surface *s;
    gattend();
    s = gecran + gvisible;
    DISP_BASE_H = s->h;
    DISP_BASE_L = s->l;
    DISP_W = ECRAN_L;
    DISP_H = ECRAN_H;
    glibre = 0;
    ginvalide();
    gplace(2);
    gfx(0x0900, 3);                /* SET_STATE : GIF.IMX et FILM.IMX le laissent à 0 */
}
#endif

/* L'écran caché devient visible au prochain blanking. SWAP p[0] = 0 : le moteur n'attend pas ce blanking, il passe
   tout de suite aux commandes suivantes (les dessins des programmes dans leurs fenêtres). Seule l'écriture dans l'écran
   caché doit attendre que l'échange soit pris : gcache() l'attend. */
int gswap;                         /* 1 : un SWAP envoyé n'est peut-être pas encore pris par l'affichage */
void gechange(void) {
    struct surface *s;
    gvisible ^= 1;
    s = gecran + gvisible;
    gplace(3);
    gfx(0x0700, s->h, s->l);
    gswap = 1;
}
/* L'écran caché, prêt à recevoir des écritures : le dernier SWAP est exécuté (DISP_BASE = l'écran visible) et le
   blanking qui le suit est passé (GFX_STAT[3] = 0). DISP_BASE est lu AVANT GFX_STAT : l'échange vu dans DISP_BASE
   était donc déjà décodé quand GFX_STAT[3] est lu à 0. */
struct surface *gcache(void) {
#ifdef IM1
    struct surface *s;
    unsigned l, h, st;
    if (gswap) {
        s = gecran + gvisible;
        do {
            l = DISP_BASE_L;
            h = DISP_BASE_H;
            st = GFX_STAT;
        } while (l != s->l || h != s->h || st & 8);
        gswap = 0;
    }
#endif
    return gecran + (gvisible ^ 1);
}

/* ---- 3D (rapport 16 §10.3, §11) ----
   Sans LINE_V (GFX_STAT[12] = 0, carte d'avant l'étape 10), le noyau garde lui aussi la matrice, la vue et les sommets
   projetés, avec les règles exactes du §11.1 (gfx_model R24 : somme sur 34 bits, sans repli), et trace les traits par
   LINE comme LINE_V (§29 : LINE(xA >> 4, yA >> 4, xB >> 4, yB >> 4, cA) ; un trait dont un sommet est absent, derrière
   ou hors format n'est pas tracé). Même image, au pixel près. gsommet et glignes sont en assembleur (repli3d.s). */
enum { NEAR = 1 };
int vm[9], vt[3], vcx, vcy, vf;
int vmt[15];                       /* ligne r : m[r][0], m[r][1], m[r][2], puis t[r]·16 384 + 8 192 sur 32 bits (bas, haut) */
int vsom[1024];                    /* sommet i : [4i] x, [4i+1] y (en pixels : S12.4 >> 4), [4i+2] couleur, [4i+3] 1 = utilisable */

void gvue(int cx, int cy, int f) {
    vcx = cx << 4; vcy = cy << 4; vf = f & 1023;
    gplace(6);
    gfx(0x1200, vcx, vcy, vf, 256, NEAR);
}
void gmatrice(int *m, int *t) {
    int i;
    for (i = 0; i < 9; i++) vm[i] = m[i];
    for (i = 0; i < 3; i++) {
        vt[i] = t[i];
        vmt[5 * i] = m[3 * i];
        vmt[5 * i + 1] = m[3 * i + 1];
        vmt[5 * i + 2] = m[3 * i + 2];
        vmt[5 * i + 3] = (t[i] & 3) << 14 | 8192;
        vmt[5 * i + 4] = t[i] >> 2;
    }
    gplace(13);
    gfx(0x1100, m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], t[0], t[1], t[2]);
}
void glignev(int i0, int i1, int i2) { gplace(2); gfx(0x1F00 | (i0 & 255), (i1 & 255) << 8 | (i2 & 255)); }

#ifdef IM1
/* xe, ye ou ze quand x, y ou z sort de [-16 384, 16 383] (rare ; sinon repli3d.s fait le calcul sur 32 bits) : la somme
   des trois produits peut alors dépasser 32 bits. Elle est tenue sur 48 bits (e:h:l). */
int gcoord_exact(int r, int x, int y, int z) {
    unsigned l, h, n, p, t;
    int e, k, m, v;
    l = 8192; h = 0; e = 0;
    for (k = 0; k < 3; k++) {
        v = k == 0 ? x : k == 1 ? y : z;
        m = vm[3 * r + k];
        p = m * v;
        n = l + p;
        if (n < p) { h++; if (h == 0) e++; }
        l = n;
        p = mulh(m, v);
        n = h + p;
        if (n < h) e++;
        if ((int)p < 0) e--;
        h = n;
    }
    if (e != ((int)h < 0 ? -1 : 0)) return e < 0 ? -32768 : 32767;    /* |somme| >= 2^31 */
    l = h << 2 | l >> 14;          /* somme >> 14, sur 32 bits (h:l) */
    h = (int)h >> 14;
    t = vt[r];
    n = l + t;
    h += ((int)t < 0 ? 0xFFFF : 0) + (n < l);
    if (h == 0 && !(n & 0x8000) || h == 0xFFFF && (n & 0x8000)) return n;
    return (int)h < 0 ? -32768 : 32767;
}
void gsommet(int i, int x, int y, int z, int c);
void glignes(int i0, int i1, int i2);
asm(".include \"repli3d.s\"");
#else
void gsommet(int i, int x, int y, int z, int c) { gplace(5); gfx(0x1300 | (i & 255), x, y, z, c); }
void glignes(int i0, int i1, int i2) { glignev(i0, i1, i2); }
#endif
