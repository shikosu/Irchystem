/* dessin.c : voir dessin.h. Commandes de la carte : rapport 16 d'IM-1, §10. */

int glibre;                        /* places que l'on sait libres dans la file */

void gplace(int n) {               /* lire GFX_FREE est lent : on compte de notre côté */
    glibre -= n;
    if (glibre < 0) {
        while ((glibre = GFX_FREE) < n) ;
        glibre -= n;
    }
}

int rvb(int r, int v, int b) { return (r & 0xF8) << 8 | (v & 0xFC) << 3 | (b >> 3 & 31); }

/* ---- mémoire de la carte : 0x3F0000 mots, distribués dans l'ordre ---- */
unsigned gmemh, gmeml;
struct surface gpol[8];            /* polices déjà coloriées, voir gencre() */
int gnpol, gencres[8], gpapiers[8];
struct surface *gsrc;              /* source actuelle, 0 = inconnue */

int gdebut(void) {
    gmemh = gmeml = gnpol = glibre = 0;
    gsrc = 0;
    return GFX_ID == 0x6F01;
}

int gsurface(struct surface *s, int large, int haut) {
    unsigned l, h;
    large = (large + 1) & -2;
    l = gmeml + large * haut;
    h = gmemh + mulhu(large, haut) + (l < gmeml);
    if (h >= 0x3F) return 0;
    s->h = gmemh; s->l = gmeml;
    s->large = large; s->haut = haut;
    gmemh = h; gmeml = l;
    return 1;
}

void gaffiche(struct surface *s, int mode) {
    DISP_BASE_H = s->h;
    DISP_BASE_L = s->l;
    DISP_W = s->large;
    DISP_H = s->haut;
    GFX_DISP = mode;
}
void gechange(struct surface *s) { gplace(3); gfx(0x0701, s->h, s->l); }
void gattend(void) { while (GFX_STAT & 2) ; }

/* ---- commandes ---- */
void gcible(struct surface *s) { gplace(5); gfx(0x0100, s->h, s->l, s->large, s->haut); }
void gsource(struct surface *s) {
    if (gsrc == s) return;
    gsrc = s;
    gplace(5);
    gfx(0x0102, s->h, s->l, s->large, s->haut);
}
void gefface(int c) { gplace(3); gfx(0x0201, c, 0); }
void grect(int x, int y, int l, int h, int c) { gplace(6); gfx(0x0300, x, y, l, h, c); }
void gligne(int x0, int y0, int x1, int y1, int c) { gplace(6); gfx(0x0400, x0, y0, x1, y1, c); }
void gcopie(int sx, int sy, int l, int h, int x, int y) { gplace(7); gfx(0x0500, sx, sy, l, h, x, y); }
void gsprite(int sx, int sy, int l, int h, int x, int y) { gplace(7); gfx(0x0501, sx, sy, l, h, x, y); }
void gcle(int c) { gplace(2); gfx(0x0600, c); }

/* ---- texte ----
   La police est coloriée une fois pour chaque couple de couleurs, dans une image de 128 x 256 ;
   écrire un caractère n'est plus qu'une copie de 8 x 16. */
extern unsigned police[];          /* police.s : 8 mots par caractère, deux lignes par mot */

/* Dessine la police dans l'image p, par la fenêtre 0xE000 : une page de 4 096 mots contient
   deux rangées de 16 caractères. */
void gcolorie(struct surface *p, int encre, int papier) {
    unsigned a, h, o, *d, *q, b;
    int c, y, x;
    gattend();
    for (c = 0; c < 256; c++) {
        o = ((c & 0xF0) << 7) + ((c & 15) << 3);
        a = p->l + o;
        h = p->h + (a < o);        /* la retenue : une police peut passer d'une banque de 64 K mots à la suivante */
        q = police + (c << 3);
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

struct surface *gpolice;           /* police en cours */

void gencre(int encre, int papier) {
    int i;
    unsigned l;
    for (i = 0; i < gnpol; i++)
        if (gencres[i] == encre && gpapiers[i] == papier) { gpolice = gpol + i; return; }
    if (i == 8) i = gnpol = 7;     /* la dernière place sert pour tous les couples en trop */
    else {
        l = gmeml;                 /* police à un multiple de 8 mots : les 8 pixels d'une ligne restent dans la page de la fenêtre */
        gmeml = (gmeml + 7) & -8;
        if (gmeml < l) gmemh++;
        if (!gsurface(gpol + i, 128, 256)) return;
    }
    gpolice = gpol + i;
    gencres[i] = encre;
    gpapiers[i] = papier;
    gnpol++;
    gcolorie(gpolice, encre, papier);
}

void gtexte(int x, int y, char *s) {
    int c;
    if (!gpolice) return;
    gsource(gpolice);
    while ((c = *s++)) {
        gplace(7);
        gfx(0x0500, (c & 15) << 3, c & 0xF0, 8, 16, x, y);
        x += 8;
    }
}

asm(".include \"police.s\"");
