/* medias.c : « Médias » (rapport 09 §9) : les GIF (.IMA) et les vidéos (.IMV) de la carte dans une fenêtre, et les GIF joués dans une
   deuxième.

   La liste : les dossiers d'abord (« .. » remonte), puis les médias, par ordre alphabétique. Un clic (ou les flèches et Entrée) ouvre :
   un dossier, un GIF dans sa fenêtre, une vidéo dans la sienne (VIDEO.IRX, rapport 26 ; sans lui, en plein écran), ou un .WAV dans
   MUSIQUE.IRX (rapport 37).
   Un GIF en 65 536 couleurs (marque IMA2, rapport 09 §10) joue en plein écran, par GIF.IMX.
   « medias NOM » dans le Terminal : ce média seul, sans la liste (ou la liste de ce dossier).

   Un GIF en fenêtre :
   1. cacher() réserve ses N images dans la carte graphique, sous la zone utile de la fenêtre ;
   2. à chaque image de l'écran, pendant PART ms, on lit des secteurs du fichier et on les convertit (4 bits par pixel -> RGB565,
      par la palette du fichier) directement dans la carte : le bureau reste vivant ;
   3. ensuite, montrer une image n'est plus qu'une copie faite par la carte (copie()).
   Un GIF trop long pour la mémoire libre : la fenêtre le dit, et un clic dedans le joue en plein écran (choix M2).

   Lecture de la carte SD : le moniteur n'a qu'un flux pour tout le monde, et evenement() est interdit pendant qu'il sert. On ne
   lui demande donc que l'en-tête et le premier cluster ; les secteurs sont lus ici, un par un, comme sd.c du noyau : rien ne
   reste ouvert d'un tour à l'autre. */
#include "irx.h"
#include "im1.h"
#include "plus.h"

enum { L = 320, NR = 16, YL = 21, YE = YL + 16 * NR + 1, H = YE + 20, X0 = 15, NCOL = 37 };   /* la liste */
enum { GL = 256, GH = 144, SPI = 36, NIMAX = 224, PART = 8 };   /* un GIF ; SPI : secteurs par image */
enum { MAXE = 160, NNOM = 13 };
enum { DOSSIER = 0, GIF, VIDEO, SON };

/* ---- la liste ---- */
int f = -1;
char noms[MAXE][NNOM];
int genre[MAXE], ko[MAXE], ne;
int haut, sel;                     /* première ligne montrée, ligne choisie */
char ici[64];                      /* le dossier montré (le dossier courant du programme) */
char etat[NCOL + 3];               /* la ligne du bas */
int un_seul;                       /* lancé avec un nom : pas de liste */

/* ---- le GIF ---- */
int g = -1;                        /* sa fenêtre */
char gnom[NNOM], gici[64];           /* son nom, son dossier */
int gn, gk, gch, gtrop;            /* images, celle qu'on voit, 1 : chargement, 1 : trop long pour la fenêtre */
int gsect, gimg;                   /* chargement : secteurs de l'image en cours, images finies */
unsigned gah, gal;                 /* où va le prochain pixel, dans la carte graphique */
unsigned gtgt;                     /* GFX_VFRAME de l'image suivante */
unsigned hdr[256], pal[16], sec[256], fat[256];
unsigned clh, cll;                 /* cluster en cours */
int cls;                           /* prochain secteur dans ce cluster */
unsigned fah, fal;                 /* secteur de FAT présent dans fat */
int fok;

char tl[80], sortie[164];

char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

char *nombre(char *d, unsigned n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}

/* ---- la carte SD (comme os/sd.c) ---- */
int sd_x(int b) {
    SD_DATA = b;
    while (SD_STATUS & 1) ;
    return SD_DATA;
}

int sd_lit(unsigned h, unsigned l, unsigned *d) {  /* le secteur (h, l) dans d ; 1 si tout va bien */
    unsigned i;
    int r;
    SD_CTRL = 2;
    sd_x(0xFF);
    SD_CTRL = 3;
    sd_x(0x51);                    /* CMD17 */
    sd_x(h >> 8); sd_x(h & 255); sd_x(l >> 8); sd_x(l & 255);
    sd_x(0xFF);
    for (i = 0; i < 10 && (r = sd_x(0xFF)) & 0x80; i++) ;
    if (r == 0) {
        for (i = 0; i < 40000 && (r = sd_x(0xFF)) != 0xFE; i++) ;
        if (r == 0xFE) {
            SD_WORD = 0;
            for (i = 0; i < 256; i++) {
                while (SD_STATUS & 1) ;
                *d++ = SD_WORD;
            }
            while (SD_STATUS & 1) ;
        }
    } else r = 0;
    SD_CTRL = 2;
    sd_x(0xFF);
    return r == 0xFE;
}

/* La géométrie de la carte, chez le moniteur (os/moniteur.h) : FS_SH, FS_FAT et FS_DAT (poids faible, poids fort), et FS_CL, le premier
   cluster du fichier qu'il vient d'ouvrir. */
#define FS_SH  (*(unsigned *)0x7EA1)
#define FS_FAT ((unsigned *)0x7EA3)
#define FS_DAT ((unsigned *)0x7EA7)
#define FS_CL  ((unsigned *)0x7EC8)

unsigned retourne(unsigned v) { return v << 8 | v >> 8; }

/* Le secteur suivant du fichier dans sec ; 0 : erreur ou fin de la chaîne. */
int secteur(void) {
    unsigned h, l, a;
    if (cls == 1 << FS_SH) {       /* cluster suivant : son numéro est dans la FAT, 128 par secteur */
        cls = 0;
        l = FS_FAT[0] + (clh << 9 | cll >> 7);
        h = FS_FAT[1] + (clh >> 7) + (l < FS_FAT[0]);
        if (!fok || h != fah || l != fal) {
            fok = sd_lit(h, l, fat);
            fah = h; fal = l;
            if (!fok) return 0;
        }
        a = (cll & 127) << 1;
        cll = retourne(fat[a]);
        clh = retourne(fat[a + 1]) & 0x0FFF;
        if (!clh && cll < 2 || clh == 0x0FFF && cll >= 0xFFF7) return 0;
    }
    h = clh - (cll < 2);
    l = cll - 2;
    if (FS_SH) { h = h << FS_SH | l >> 16 - FS_SH; l <<= FS_SH; }
    a = l + FS_DAT[0];
    h += FS_DAT[1] + (a < l);
    l = a + cls;
    h += l < a;
    cls++;
    return sd_lit(h, l, sec);
}

/* n mots de 4 pixels (4 bits chacun) -> 4 n pixels RGB565 en d */
void depaquete(unsigned *s, unsigned *d, unsigned *p, int n);
asm(".func _depaquete\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LW   R4,3(R6)\n"
"        ADD  R4,R4,R1\n"
"dpq:    LW   R5,0(R1)\n"
"        SRLI R7,R5,12\n"
"        LWX  R7,R3,R7\n"
"        SW   R7,0(R2)\n"
"        SLLI R5,R5,4\n"
"        SRLI R7,R5,12\n"
"        LWX  R7,R3,R7\n"
"        SW   R7,1(R2)\n"
"        SLLI R5,R5,4\n"
"        SRLI R7,R5,12\n"
"        LWX  R7,R3,R7\n"
"        SW   R7,2(R2)\n"
"        SLLI R5,R5,4\n"
"        SRLI R7,R5,12\n"
"        LWX  R7,R3,R7\n"
"        SW   R7,3(R2)\n"
"        ADDI R2,R2,4\n"
"        INC  R1\n"
"        CMP  R1,R4\n"
"        BNE  dpq\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        LW   R7,2(R6)\n"
"        ADDI R6,R6,3\n"
"        RET\n");

/* ---- la fenêtre de la liste ---- */
void dessine_etat(void) {
    if (f < 0) return;
    rect(f, 0, YE, L, H - YE, GRIS);
    rect(f, 0, YE, L, 1, NOIR);
    texte(f, 8, YE + 2, etat, NOIR, TRANSPARENT);
    montrer(f);
}

void message(char *s) {            /* sans liste : dans le Terminal */
    int i;
    if (un_seul) { puts(s); return; }
    for (i = 0; i < NCOL + 2 && s[i]; i++) etat[i] = s[i];
    etat[i] = 0;
    dessine_etat();
}

void message2(char *nom, char *s) {   /* « NOM : message » */
    cat(cat(cat(tl, nom), " : "), s);
    message(tl);
}

void dessine_ligne(int i) {        /* l'entrée i, à sa place (ou une ligne blanche) */
    char b[NCOL + 1], n[8];
    int k, y;
    y = YL + 16 * (i - haut);
    for (k = 0; k < NCOL; k++) b[k] = ' ';
    b[NCOL] = 0;
    if (i < ne) {
        for (k = 0; noms[i][k]; k++) b[1 + k] = noms[i][k];
        cat(b + 17, genre[i] == DOSSIER ? "dossier" : genre[i] == GIF ? "GIF" : genre[i] == SON ? "son" : "vid\xE9o");
        if (genre[i] != DOSSIER) {
            for (k = 17; b[k]; k++) ;
            b[k] = ' ';
            nombre(n, ko[i]);
            for (k = 0; n[k]; k++) ;
            cat(b + 33 - k, n);
            cat(b + 33, " Ko");
        } else for (k = 24; k < NCOL; k++) b[k] = ' ';
    }
    texte(f, X0, y, b, i == sel && i < ne ? BLANC : NOIR, i == sel && i < ne ? SOMBRE : BLANC);
}

int ascenseur(int *y) {            /* sa hauteur ; *y : son haut */
    int t, h;
    t = 16 * NR - 6;
    if (ne <= NR) { *y = YL + 3; return t; }
    h = t * NR / ne;
    if (h < 12) h = 12;
    *y = YL + 3 + mulhu((t - h) * haut, 65535u / (ne - NR) + 1);
    return h;
}

void dessine(void) {
    char b[NCOL + 3];
    int i, y, h;
    rect(f, 0, 0, L, YE, BLANC);
    rect(f, 0, 0, L, YL - 1, GRIS);
    rect(f, 0, YL - 1, L, 1, NOIR);
    for (i = 0; i < NCOL + 1 && ici[i]; i++) b[i] = ici[i];          /* le début d'un chemin trop long */
    b[i] = 0;
    texte(f, 8, 2, b, NOIR, TRANSPARENT);
    rect(f, 0, YL, 10, YE - YL, GRIS);
    rect(f, 10, YL, 1, YE - YL, NOIR);
    h = ascenseur(&y);
    rect(f, 2, y, 6, h, SOMBRE);
    for (i = 0; i < NR; i++) dessine_ligne(haut + i);
    dessine_etat();
}

int fin_nom(char *n, char *ext) {
    int k;
    k = strlen(n) - 4;
    return k > 0 && !strcmp(n + k, ext);
}

void lit_dossier(void) {
    char n[NNOM + 1];
    int t[3], i, j, k, r, q;
    dossier_courant(ici, 64);
    ne = haut = sel = 0;
    etat[0] = 0;
    if (ici[1]) { strcpy(noms[0], ".."); genre[0] = DOSSIER; ne = 1; }
    j = ne;                        /* « .. » reste en tête */
    for (k = 0; (r = lister(".", k, n, t)) > 0; k++) {
        if (t[2] & 0x10) q = DOSSIER;
        else if (fin_nom(n, ".IMA")) q = GIF;
        else if (fin_nom(n, ".IMV")) q = VIDEO;
        else if (fin_nom(n, ".WAV")) q = SON;
        else continue;
        if (ne == MAXE) { strcpy(etat, "liste coup\xE9e : 160 lignes au plus"); break; }
        for (i = ne; i > j && (q != DOSSIER && genre[i - 1] == DOSSIER ? 0 : q == DOSSIER && genre[i - 1] != DOSSIER ? 1 : strcmp(n, noms[i - 1]) < 0); i--) {
            strcpy(noms[i], noms[i - 1]);
            genre[i] = genre[i - 1];
            ko[i] = ko[i - 1];
        }
        strcpy(noms[i], n);
        genre[i] = q;
        ko[i] = t[0] << 6 | (unsigned)t[1] >> 10;  /* 65 535 au plus : 64 Mo */
        if (t[0] >= 1024) ko[i] = 0xFFFF;
        ne++;
    }
    if (r < 0) strcpy(etat, "la carte ne se lit pas");
    else if (ne == j) strcpy(etat, "aucun GIF ni vid\xE9o ici");
}

/* ---- plein écran ---- */
void joue_plein(char *prog, char *nom) {
    char *p, *q, *e;
    int k;
    cat(cat(cat(tl, prog), " "), nom);
    sortie[0] = 0;
    k = plein(tl, sortie, 160);
    if (k == -1 && !sortie[0]) { message2(prog, "introuvable"); return; }
    for (p = sortie; *p; p++) {    /* le bilan ; l'écran n'en montre que ce qui tient */
        for (q = p, e = "erreur"; *e && *q == *e; q++) e++;
        if (!*e) {
            if (*q == ',') message2(prog, "pas pr\xE9vu pour Irchystem");      /* le noyau n'a pas voulu d'un vieux GIF.IMX */
            else message2(nom, p);
            return;
        }
    }
    message2(nom, "fini");
}

/* ---- le GIF en fenêtre ---- */
void montre(int k) {
    copie(g, 0, GH * (k + 1), GL, GH, 0, 0);
    montrer(g);
}

void ferme_gif(void) {
    if (g >= 0) fermer_fenetre(g);
    g = -1;
    gch = gtrop = 0;
}

void a_cote(void) {                /* la fenêtre du GIF à droite de la liste, ou à gauche si elle n'y tient pas */
    int t[6 * 20], n, i, x;
    if (f < 0) return;
    n = fenetres(t, 20);
    for (i = 0; i < n; i++)
        if (t[6 * i] == f) {
            x = t[6 * i + 1] + t[6 * i + 3] + 8;
            if (x + GL + 10 > ecran_large()) x = t[6 * i + 1] - GL - 18;
            if (x >= 0) placer(g, x, t[6 * i + 2]);
        }
}

void lance_gif(void) {             /* l'en-tête est dans hdr, le premier cluster dans (clh, cll) */
    unsigned adr[2];
    int i, c, v[5];
    if (g < 0) {
        g = fenetre(gnom, GL, GH);
        if (g < 0) { message2(gnom, "plus de place pour une fen\xEAtre"); return; }
        images(g, 1);
        a_cote();
    } else titre(g, gnom);
    gn = hdr[5];
    gch = gtrop = 0;
    if (!cacher(g, gn, adr)) {
        gtrop = 1;
        memoire_libre(v, 5);
        cat(nombre(tl, gn), " images : trop long pour une");
        texte(g, 8, 32, tl, NOIR, BLANC);
        cat(nombre(cat(tl, "fen\xEAtre ("), v[3] / 576), " au plus maintenant)");
        texte(g, 8, 48, tl, NOIR, BLANC);
        texte(g, 8, 80, "Clique ici : plein \xE9" "cran", BLEU, BLANC);
        montrer(g);
        return;
    }
    for (i = 0; i < 16; i++) {     /* 12 bits {R, V, B} -> RGB565, chaque quartet doublé comme par la carte */
        c = hdr[16 + i];
        pal[i] = rvb((c >> 8 & 15) * 17, (c >> 4 & 15) * 17, (c & 15) * 17);
    }
    gal = adr[1] + GL * GH;
    gah = adr[0] + (gal < adr[1]);
    fok = gsect = gimg = gk = 0;
    cls = 1;                       /* le secteur 0 est l'en-tête */
    gch = 1;
    while (GFX_STAT & 2) ;         /* ce qu'on dessinait encore dans cette mémoire */
}

void secteur_carte(void) {         /* sec : 1 024 pixels vers la carte ; une page de GWIN_BANK fait 4 096 mots */
    int i, n, o;
    for (i = 0; i < 256; i += n) {
        o = gal & 0xFFF;
        n = 256 - i;
        if (n > (4096 - o) >> 2) n = (4096 - o) >> 2;      /* gal est un multiple de 64 */
        GWIN_BANK = gah << 4 | gal >> 12;
        depaquete(sec + i, GFX_FENETRE + o, pal, n);
        gal += n << 2;
        if (gal < (unsigned)(n << 2)) gah++;
    }
}

void charge(void) {                /* un peu du fichier : PART ms */
    int t;
    t = ms();
    do {
        if (!secteur()) {
            message2(gnom, "la carte ne se lit pas");
            ferme_gif();
            return;
        }
        secteur_carte();
        if (++gsect == SPI) {
            gsect = 0;
            montre(gimg);          /* un premier tour, à la vitesse du chargement */
            if (++gimg == gn) {
                gch = 0;
                gk = gn - 1;
                gtgt = GFX_VFRAME + hdr[32 + gk];
                return;
            }
        }
    } while (ms() - t < PART);
}

void anime(void) {                 /* l'image due maintenant ; celles qu'on n'a pas pu montrer à temps sont sautées */
    int k;
    if ((int)(GFX_VFRAME - gtgt) > 120) gtgt = GFX_VFRAME;    /* après un arrêt (plein écran, compilation) : on repart d'ici */
    k = gk;
    while ((int)(GFX_VFRAME - gtgt) >= 0) {
        if (++k == gn) k = 0;
        gtgt += hdr[32 + k];
    }
    if (k != gk) montre(gk = k);
}

/* Ouvre le fichier nom du dossier courant ; rend 0 si c'est fait. */
int ouvre_media(char *nom) {
    unsigned h, l;
    int t[3], n, i;
    if (fin_nom(nom, ".WAV")) {    /* le lecteur de musique (rapport 37) */
        if (lancer_avec("MUSIQUE.IRX", nom, 0) >= 0) return 0;
        message2(nom, "MUSIQUE.IRX introuvable");
        return 1;
    }
    if (fichier_op(4, nom, t) || !ouvrir(nom)) { message2(nom, "fichier introuvable"); return 1; }
    l = FS_CL[0];
    h = FS_CL[1];
    for (n = 0; n < 256 && !apific(7, (int *)sec + n, 0, 256 - n) && nbfic; n += nbfic) ;    /* sec : hdr sert au GIF qui joue */
    i = n == 256 && sec[0] == 0x494D ? sec[1] : 0;                 /* « IM », puis « A1 », « A2 », « V1 », « V2 » ou « V3 » */
    if ((i == 0x5631 || i == 0x5632 || i == 0x5633) && lancer_avec("VIDEO.IRX", nom, 0) >= 0) return 0;     /* en fenêtre (rapports 26 et 39) ; sinon en plein écran */
    if (i == 0x5633) { message2(nom, "il faut VIDEO.IRX"); return 1; }             /* IMV3 n'a pas de lecteur en plein écran */
    if (i == 0x4132 || i == 0x5631 || i == 0x5632) {
        joue_plein(i == 0x4132 ? "GIF.IMX" : i == 0x5631 ? "PLAY.IMX" : "FILM.IMX", nom);
        return 0;
    }
    if (i != 0x4131 || sec[3] != GL || sec[4] != GH || sec[5] < 1 || sec[5] > NIMAX) {
        message2(nom, "ni un GIF ni une vid\xE9o");
        return 1;
    }
    if ((t[0] << 7 | (unsigned)t[1] >> 9) < 1 + SPI * sec[5]) { message2(nom, "fichier coup\xE9"); return 1; }
    memcpy(hdr, sec, 256);
    for (i = 32; i < 256; i++) if (!hdr[i]) hdr[i] = 1;            /* une durée nulle ferait tourner anime() sans fin */
    clh = h;
    cll = l;
    strcpy(gnom, nom);
    dossier_courant(gici, 64);
    etat[0] = 0;
    dessine_etat();
    lance_gif();
    return g < 0;
}

void ouvre_ligne(int i) {
    char n[NNOM];
    if (i < 0 || i >= ne) return;
    sel = i;
    strcpy(n, noms[i]);
    if (genre[i] == DOSSIER) {
        if (changer_dossier(n)) { message2(n, "dossier introuvable"); return; }
        lit_dossier();
        dessine();
        return;
    }
    dessine();
    ouvre_media(n);
}

void defile(int h) {               /* la première ligne montrée */
    if (h > ne - NR) h = ne - NR;
    if (h < 0) h = 0;
    haut = h;
    dessine();
}

void molette(int n) {              /* 3 lignes par cran (rapport 13) ; la ligne choisie ne change pas */
    int h;
    h = haut;
    n = h - 3 * n;
    if (n > ne - NR) n = ne - NR;
    if (n < 0) n = 0;
    if (n != h) defile(n);
}

void choisit(int i) {              /* la ligne choisie, au clavier : elle reste visible */
    if (i >= ne) i = ne - 1;
    if (i < 0) i = 0;
    sel = i;
    defile(i < haut ? i : i >= haut + NR ? i - NR + 1 : haut);
}

void clic(int x, int y) {
    int a, h;
    if (y < YL || y >= YL + 16 * NR) return;
    if (x > 10) { ouvre_ligne(haut + ((y - YL) >> 4)); return; }
    h = ascenseur(&a);             /* la marge : une page vers le haut ou vers le bas */
    if (y < a) defile(haut - NR);
    else if (y >= a + h) defile(haut + NR);
}

void touche(int c) {
    if (c == T_HAUT) choisit(sel - 1);
    else if (c == T_BAS) choisit(sel + 1);
    else if (c == T_PGHAUT) choisit(sel - NR);
    else if (c == T_PGBAS) choisit(sel + NR);
    else if (c == T_DEBUT) choisit(0);
    else if (c == T_FIN) choisit(ne - 1);
    else if (c == T_ENTREE) ouvre_ligne(sel);
    else if (c == T_ARRIERE && ici[1]) { changer_dossier(".."); lit_dossier(); dessine(); }
}

/* « medias CHEMIN/NOM » : on va dans CHEMIN ; rend 0 si NOM est un média ouvert, 1 après une faute, -1 si c'est un dossier. */
int argument(char *a) {
    char *p, *q;
    int i;
    for (i = 0; a[i]; i++) if (a[i] >= 'a' && a[i] <= 'z') a[i] -= 32;
    if (!changer_dossier(a)) return -1;
    for (p = q = a; *p; p++) if (*p == '/') q = p + 1;
    if (q > a) {
        i = q[-1];
        if (q > a + 1) q[-1] = 0;  /* « /NOM » : la racine */
        else { changer_dossier("/"); q[-1] = 0; }
        if (*a && changer_dossier(a)) { message2(a, "dossier introuvable"); return 1; }
    }
    if (strlen(q) >= NNOM) { message2(q, "fichier introuvable"); return 1; }
    return ouvre_media(q);
}

int main(void) {
    struct evt e;
    char a[64];
    int r;
    if (version() < 0x0902) return 1;
    if (lire_arguments(a, 64)) {
        un_seul = 1;
        r = argument(a);
        if (r > 0) { return 1; }
        if (r < 0) un_seul = 0;
    }
    if (!un_seul) {
        f = fenetre("M\xE9" "dias", L, H);
        if (f < 0) return 1;
        repetition(f, 1);
        lit_dossier();
        dessine();
    }
    while (f >= 0 || g >= 0) {
        evenement(-1, &e);
        if (e.type == FERMER) {
            if (e.f == g) ferme_gif();
            else if (e.f == f) { fermer_fenetre(f); f = -1; }
        } else if (g >= 0 && e.f == g) {
            if (e.type == IMAGE) {
                if (gch) charge();
                else if (!gtrop) anime();
            } else if (e.type == TOUCHE && e.touche == T_ECHAP) ferme_gif();
            else if (e.type == APPUI && gtrop) {                   /* trop long pour la fenêtre : plein écran (M2) */
                changer_dossier(gici);
                joue_plein("GIF.IMX", gnom);
                if (f >= 0) changer_dossier(ici);
            }
        } else if (f >= 0 && e.f == f) {
            if (e.type == APPUI) clic(e.x, e.y);
            else if (e.type == TOUCHE) touche(e.touche);
            else if (e.type == MOLETTE) molette(e.touche);
        }
    }
    return 0;
}
