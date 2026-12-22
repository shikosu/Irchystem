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
enum { BLOC0 = 0x8084, BLOC1 = 0xFC00, NLIB = 48 };    /* blocs de 64 mots des surfaces de fenêtres */

struct surface {                   /* une image dans la mémoire de la carte */
    unsigned h, l;                 /* adresse : bits 21-16, puis 15-0 */
    int large, haut;               /* en pixels ; la largeur est paire */
};

struct surface gecran[2];          /* écrans A et B */
int gvisible;                      /* celui que l'on voit ; on dessine dans l'autre */
struct surface gcurs;              /* le pointeur */
int gcarte;                        /* carte() : bit 0 = LINE_V */
int glibre;                        /* places que l'on sait libres dans la file */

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

/* ---- polices : 8 au plus, coloriées quand un couple de couleurs sert pour la première fois ----
   La 0 et la 1 sont celles du noyau (noir et blanc sur transparent) ; quand les 8 sont prises, la
   dernière est recoloriée pour chaque nouveau couple. Papier transparent = CLE (TRANSPARENT d'irx.h,
   rapport 05 v0.4) : la police est dessinée sur CLE et copiée avec la clé. */
struct surface gpol[8];
int gnpol, gencres[8], gpapiers[8];

#ifdef IM1
extern unsigned police[];          /* lib/police.s : 8 mots par caractère, deux lignes par mot */
void gcolorie(struct surface *p, int encre, int papier) {
    unsigned a, *d, *q, b;
    int c, y, x;
    gattend();
    for (c = 0; c < 256; c++) {
        a = p->l + ((c & 0xF0) << 7) + ((c & 15) << 3);
        q = police + (c << 3);
        for (y = 0; y < 16; y++) {
            GWIN_BANK = p->h << 4 | a >> 12;
            d = GFX_FENETRE + (a & 0xFFF);
            b = y & 1 ? *q++ << 8 : *q;
            for (x = 0; x < 8; x++) {
                *d++ = b & 0x8000 ? encre : papier;
                b <<= 1;
            }
            a += 128;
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

/* Texte dans la cible : un BLIT par caractère (rapport 05 §10 ; la carte refaite aura TEXT). */
void gtexte(int x, int y, char *s, int encre, int papier) {
    int c, k;
    gsource(gpolice(encre, papier));
    k = papier == CLE;
    if (k) gcle(CLE);
    while ((c = *s++ & 255)) {
        gblit(k, (c & 15) << 3, c & 0xF0, 8, 16, x, y);
        x += 8;
    }
}

/* ---- le pointeur : CURSEUR de maquettes/bureau.py, X = blanc, . = noir, le reste transparent ---- */
char *gforme[] = {
    "X           ", "XX          ", "X.X         ", "X..X        ", "X...X       ", "X....X      ",
    "X.....X     ", "X......X    ", "X.......X   ", "X........X  ", "X.....XXXXX ", "X..X..X     ",
    "X.X X..X    ", "XX  X..X    ", "X    X..X   ", "     X..X   ", "      XX    "
};
enum { CURS_L = 12, CURS_H = 17 };

#ifdef IM1
void gpointeur(void) {
    unsigned *d;
    char *l;
    int y, x;
    gattend();
    GWIN_BANK = gcurs.h << 4 | gcurs.l >> 12;
    d = GFX_FENETRE + (gcurs.l & 0xFFF);
    for (y = 0; y < CURS_H; y++) {
        l = gforme[y];
        for (x = 0; x < CURS_L; x++) *d++ = l[x] == 'X' ? 0xFFFF : l[x] == '.' ? 0 : CLE;
    }
}
#else
void gpointeur(void) { if (gjournal) fprintf(gjournal, "M %X %X\n", gcurs.h, gcurs.l); }
#endif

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
    gpolice(0, CLE);               /* police 0 : noir sur transparent ; 1 : blanc sur transparent */
    gpolice(0xFFFF, CLE);
    gpointeur();
    gvisible = 0;
    for (i = 0; i < 2; i++) { gcible(gecran + i); gefface(0x4518); }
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
   projetés, avec les règles exactes du §11.1 (calculs sur 32 bits), et trace les traits par LINE comme LINE_V
   (§29 : LINE(xA >> 4, yA >> 4, xB >> 4, yB >> 4, cA) ; un trait dont un sommet est absent, derrière ou hors format
   n'est pas tracé). Même image, au pixel près. */
enum { NEAR = 1 };
int vm[9], vt[3], vcx, vcy, vf;
int vxs[256], vys[256], vcoul[256];
char vok[256];                     /* 1 : sommet utilisable */

void gvue(int cx, int cy, int f) {
    vcx = cx << 4; vcy = cy << 4; vf = f & 1023;
    gplace(6);
    gfx(0x1200, vcx, vcy, vf, 256, NEAR);
}
void gmatrice(int *m, int *t) {
    int i;
    for (i = 0; i < 9; i++) vm[i] = m[i];
    for (i = 0; i < 3; i++) vt[i] = t[i];
    gplace(13);
    gfx(0x1100, m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], t[0], t[1], t[2]);
}
void glignev(int i0, int i1, int i2) { gplace(2); gfx(0x1F00 | (i0 & 255), (i1 & 255) << 8 | (i2 & 255)); }

#ifdef IM1
unsigned ah, al, qh, ql;           /* nombres de 32 bits : poids fort, poids faible */
int vhors;

void gmac(int a, int b) {          /* (ah:al) += a * b, signés */
    unsigned lo, n;
    lo = a * b;
    n = al + lo;
    ah += mulh(a, b) + (n < lo);
    al = n;
}

int gsat(unsigned h, unsigned l) { /* sat16 */
    if (h == 0 && !(l & 0x8000) || h == 0xFFFF && (l & 0x8000)) return l;
    return (int)h < 0 ? -32768 : 32767;
}

int gcoord(int r, int x, int y, int z) {   /* sat16(((m[r][0] x + m[r][1] y + m[r][2] z + 8192) >> 14) + t[r]) */
    unsigned h, l, n;
    int t;
    ah = 0; al = 8192;
    gmac(vm[3 * r], x);
    gmac(vm[3 * r + 1], y);
    gmac(vm[3 * r + 2], z);
    l = ah << 2 | al >> 14;
    h = (int)ah >> 14;
    t = vt[r];
    n = l + t;
    h += (t < 0 ? 0xFFFF : 0) + (n < l);
    return gsat(h, n);
}

void gdiv(unsigned h, unsigned l, unsigned d) {   /* (qh:ql) = (h:l) / d, d de 2 à 32 767 */
    unsigned r;
    int i;
    r = 0; qh = ql = 0;
    for (i = 0; i < 32; i++) {
        r = r << 1 | h >> 15;
        h = h << 1 | l >> 15;
        l <<= 1;
        qh = qh << 1 | ql >> 15;
        ql <<= 1;
        if (r >= d) { r -= d; ql |= 1; }
    }
}

/* c + sgn(e f) floor((|e f| 16 + (ze >> 1)) / ze), ou c - ... si moins ; vhors = 1 si hors de 16 bits */
int gproj(int e, int ze, int c, int moins) {
    unsigned h, l, n;
    int neg;
    l = e * vf;
    h = mulh(e, vf);
    neg = (int)h < 0;
    if (neg) { l = -l; h = ~h + (l == 0); }
    h = h << 4 | l >> 12;
    l <<= 4;
    n = l + (ze >> 1);
    h += n < l;
    gdiv(h, n, ze);
    if (neg != moins) { ql = -ql; qh = ~qh + (ql == 0); }
    n = ql + c;
    qh += (c < 0 ? 0xFFFF : 0) + (n < ql);
    if (!(qh == 0 && !(n & 0x8000) || qh == 0xFFFF && (n & 0x8000))) vhors = 1;
    return n;
}

void gsommet(int i, int x, int y, int z, int c) {
    int xe, ye, ze;
    gplace(5);
    gfx(0x1300 | (i & 255), x, y, z, c);
    if (gcarte & 1) return;
    i &= 255;
    vok[i] = 0;
    xe = gcoord(0, x, y, z);
    ye = gcoord(1, x, y, z);
    ze = gcoord(2, x, y, z);
    if (ze <= NEAR) return;    /* derrière */
    vhors = 0;
    vxs[i] = gproj(xe, ze, vcx, 0);
    vys[i] = gproj(ye, ze, vcy, 1);
    vcoul[i] = c;
    vok[i] = !vhors;
}

void glignes(int i0, int i1, int i2) {
    i0 &= 255; i1 &= 255; i2 &= 255;
    if (gcarte & 1) { glignev(i0, i1, i2); return; }
    if (vok[i0] && vok[i1]) gligne(vxs[i0] >> 4, vys[i0] >> 4, vxs[i1] >> 4, vys[i1] >> 4, vcoul[i0]);
    if (i2 != i1 && vok[i1] && vok[i2]) gligne(vxs[i1] >> 4, vys[i1] >> 4, vxs[i2] >> 4, vys[i2] >> 4, vcoul[i1]);
}
#else
void gsommet(int i, int x, int y, int z, int c) { gplace(5); gfx(0x1300 | (i & 255), x, y, z, c); }
void glignes(int i0, int i1, int i2) { glignev(i0, i1, i2); }
#endif
