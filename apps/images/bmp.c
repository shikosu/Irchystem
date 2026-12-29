/* bmp.c : lire et écrire des .BMP (rapport 36 §1), commun à IMAGES.IRX et DESSIN.IRX (inclus par eux, après irx.h et im1.h).

   Lecture : bm_ouvre(chemin) lit les en-têtes et la palette (0, ou un code BM_...), puis bm_ligne() donne les lignes une à une,
   converties en RGB565 dans bm_pix[0 .. bm_l - 1], et dit leur place (0 = en haut). Les secteurs sont lus ici, un par un (comme
   medias.c) : rien ne reste ouvert d'un appel à l'autre, on peut appeler evenement() entre deux lignes.
   Formats lus : 1, 4, 8 bits avec palette ; 16 bits (555 ; 555 ou 565 par masques) ; 24 et 32 bits (32 : masques d'octets
   entiers, dans n'importe quel ordre) ; en-têtes de 40, 56, 108 et 124 octets ; lignes de bas en haut ou de haut en bas ;
   1 280 x 1 280 au plus. RLE et le reste : BM_INCONNU. Un fichier plus court que ce qu'il annonce : BM_COUPE.
   555 -> 565 : le vert prend son bit de poids fort en plus (g6 = g5 * 2 + g5 / 16).

   Écriture : bm_ecrit(chemin, l, h, fn) écrit 16 bits RGB565 (BI_BITFIELDS, masques F800 07E0 001F), de bas en haut ; fn(y, d) met
   la ligne y (0 = en haut) dans d[0 .. l - 1]. En cas d'échec l'ancien fichier reste tel quel. Rend 0 ou un code BM_... */

enum { BM_MAX = 1280 };
enum { BM_OK = 0, BM_INTROUVABLE, BM_INCONNU, BM_COUPE, BM_GRAND, BM_CARTE, BM_PLEINE, BM_ECRITURE, BM_PASBMP };

int bm_l, bm_h, bm_bpp;            /* de l'image ouverte */
int bm_haut_en_bas;                /* 1 : la première ligne du fichier est celle du haut */
int bm_rang;                       /* lignes déjà rendues par bm_ligne() */
int bm_mots;                       /* mots d'une ligne du fichier */
int bm_format;                     /* 1, 4, 8, 24, 32, 565, 555 ; 33 : 32 bits en ordre inhabituel */
int bm_pos[3];                     /* format 33 : place (0 à 3) de R, V, B dans les 4 octets */
int bm_pix[BM_MAX + 2];
int bm_brut[BM_MAX * 2 + 4];       /* les mots d'une ligne : octet du fichier d'abord en poids fort */
int bm_pal[256];
unsigned bm_sec[256], bm_fat[256];
int bm_i;                          /* prochain octet dans bm_sec (512 : il faut le suivant) */
int bm_faute;
unsigned bm_clh, bm_cll;           /* cluster en cours */
int bm_cls;                        /* prochain secteur dans ce cluster */
unsigned bm_fah, bm_fal;           /* secteur de FAT présent dans bm_fat */
int bm_fok;

char *bm_erreur(int c) {
    if (c == BM_INTROUVABLE) return "fichier introuvable";
    if (c == BM_INCONNU) return "format non reconnu";
    if (c == BM_COUPE) return "fichier coup\xE9 ou faux";
    if (c == BM_GRAND) return "image trop grande";
    if (c == BM_PLEINE) return "carte pleine";
    if (c == BM_ECRITURE) return "la carte ne s'\xE9" "crit pas";
    if (c == BM_PASBMP) return "ce n'est pas un .BMP";
    return "la carte ne se lit pas";
}

/* ---- la carte SD (comme os/sd.c et apps/medias.c) ---- */
int bm_sd_x(int b) {
    SD_DATA = b;
    while (SD_STATUS & 1) ;
    return SD_DATA;
}

void bm_sd_mots(unsigned *d);      /* les 256 mots du secteur (une instruction près du plus vite que la carte donne) */
asm(".func _bm_sd_mots\n"
"        ADDI R6,R6,-2\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        LI   R4,0xF052\n"           /* SD_STATUS ; SD_WORD juste après */
"        LI   R2,256\n"
"bmsd:   LW   R5,0(R4)\n"
"        SLLI R5,R5,15\n"
"        BNE  bmsd\n"
"        LW   R5,1(R4)\n"
"        SW   R5,0(R1)\n"
"        INC  R1\n"
"        ADDI R2,R2,-1\n"
"        BNE  bmsd\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        ADDI R6,R6,2\n"
"        RET\n");

int bm_sd_lit(unsigned h, unsigned l, unsigned *d) {
    unsigned i;
    int r;
    SD_CTRL = 2;
    bm_sd_x(0xFF);
    SD_CTRL = 3;
    bm_sd_x(0x51);                 /* CMD17 */
    bm_sd_x(h >> 8); bm_sd_x(h & 255); bm_sd_x(l >> 8); bm_sd_x(l & 255);
    bm_sd_x(0xFF);
    for (i = 0; i < 10 && (r = bm_sd_x(0xFF)) & 0x80; i++) ;
    if (r == 0) {
        for (i = 0; i < 40000 && (r = bm_sd_x(0xFF)) != 0xFE; i++) ;
        if (r == 0xFE) {
            SD_WORD = 0;
            bm_sd_mots(d);
            while (SD_STATUS & 1) ;
        }
    } else r = 0;
    SD_CTRL = 2;
    bm_sd_x(0xFF);
    return r == 0xFE;
}

#define BM_FS_SH  (*(unsigned *)0x7EA1)
#define BM_FS_FAT ((unsigned *)0x7EA3)
#define BM_FS_DAT ((unsigned *)0x7EA7)
#define BM_FS_CL  ((unsigned *)0x7EC8)

unsigned bm_retourne(unsigned v) { return v << 8 | v >> 8; }

/* Le secteur suivant du fichier : dans bm_sec si lit ; 0 : erreur ou fin de la chaîne. */
int bm_secteur(int lit) {
    unsigned h, l, a;
    if (bm_cls == 1 << BM_FS_SH) {
        bm_cls = 0;
        l = BM_FS_FAT[0] + (bm_clh << 9 | bm_cll >> 7);
        h = BM_FS_FAT[1] + (bm_clh >> 7) + (l < BM_FS_FAT[0]);
        if (!bm_fok || h != bm_fah || l != bm_fal) {
            bm_fok = bm_sd_lit(h, l, bm_fat);
            bm_fah = h; bm_fal = l;
            if (!bm_fok) return 0;
        }
        a = (bm_cll & 127) << 1;
        bm_cll = bm_retourne(bm_fat[a]);
        bm_clh = bm_retourne(bm_fat[a + 1]) & 0x0FFF;
        if (!bm_clh && bm_cll < 2 || bm_clh == 0x0FFF && bm_cll >= 0xFFF7) return 0;
    }
    h = bm_clh - (bm_cll < 2);
    l = bm_cll - 2;
    if (BM_FS_SH) { h = h << BM_FS_SH | l >> 16 - BM_FS_SH; l <<= BM_FS_SH; }
    a = l + BM_FS_DAT[0];
    h += BM_FS_DAT[1] + (a < l);
    l = a + bm_cls;
    h += l < a;
    bm_cls++;
    if (!lit) return 1;
    return bm_sd_lit(h, l, bm_sec);
}

int bm_octet(void) {
    int i;
    if (bm_i == 512) {
        if (!bm_secteur(1)) { bm_faute = 1; return 0; }
        bm_i = 0;
    }
    i = bm_i++;
    return i & 1 ? bm_sec[i >> 1] & 255 : bm_sec[i >> 1] >> 8;
}

void bm_lit_mots(int *d, int n) {  /* n mots, soit 2 n octets */
    int k, a;
    while (n) {
        if (bm_i == 512) {
            if (!bm_secteur(1)) { bm_faute = 1; return; }
            bm_i = 0;
        }
        if (bm_i & 1) {
            a = bm_octet() << 8;
            *d++ = a | bm_octet();
            n--;
            continue;
        }
        k = 256 - (bm_i >> 1);
        if (k > n) k = n;
        memcpy(d, (int *)bm_sec + (bm_i >> 1), k);
        d += k;
        n -= k;
        bm_i += 2 * k;
    }
}

/* ---- les conversions (R1 = source, R2 = destination) ---- */
void bm_c24(int *s, int *d, int paires);       /* 3 mots -> 2 pixels */
asm(".func _bm_c24\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"bm24:   LW   R4,0(R1)\n"           /* B0 V0 */
"        SRLI R7,R4,11\n"
"        SLLI R4,R4,8\n"
"        SRLI R4,R4,10\n"
"        SLLI R4,R4,5\n"
"        OR   R7,R7,R4\n"
"        LW   R4,1(R1)\n"           /* R0 B1 */
"        SRLI R5,R4,11\n"
"        SLLI R5,R5,11\n"
"        OR   R7,R7,R5\n"
"        SW   R7,0(R2)\n"
"        SLLI R7,R4,8\n"
"        SRLI R7,R7,11\n"
"        LW   R4,2(R1)\n"           /* V1 R1 */
"        SRLI R5,R4,10\n"
"        SLLI R5,R5,5\n"
"        OR   R7,R7,R5\n"
"        SLLI R4,R4,8\n"
"        SRLI R4,R4,11\n"
"        SLLI R4,R4,11\n"
"        OR   R7,R7,R4\n"
"        SW   R7,1(R2)\n"
"        ADDI R1,R1,3\n"
"        ADDI R2,R2,2\n"
"        ADDI R3,R3,-1\n"
"        BNE  bm24\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        LW   R7,2(R6)\n"
"        ADDI R6,R6,3\n"
"        RET\n");

void bm_c32(int *s, int *d, int n);            /* 2 mots (B V, R x) -> 1 pixel */
asm(".func _bm_c32\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"bm32:   LW   R4,0(R1)\n"
"        SRLI R7,R4,11\n"
"        SLLI R4,R4,8\n"
"        SRLI R4,R4,10\n"
"        SLLI R4,R4,5\n"
"        OR   R7,R7,R4\n"
"        LW   R5,1(R1)\n"
"        SRLI R5,R5,11\n"
"        SLLI R5,R5,11\n"
"        OR   R7,R7,R5\n"
"        SW   R7,0(R2)\n"
"        ADDI R1,R1,2\n"
"        INC  R2\n"
"        ADDI R3,R3,-1\n"
"        BNE  bm32\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        LW   R7,2(R6)\n"
"        ADDI R6,R6,3\n"
"        RET\n");

void bm_echange(int *s, int *d, int n);        /* échange les deux octets de chaque mot */
asm(".func _bm_echange\n"
"        ADDI R6,R6,-2\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"bmech:  LW   R4,0(R1)\n"
"        SRLI R5,R4,8\n"
"        SLLI R4,R4,8\n"
"        OR   R4,R4,R5\n"
"        SW   R4,0(R2)\n"
"        INC  R1\n"
"        INC  R2\n"
"        ADDI R3,R3,-1\n"
"        BNE  bmech\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        ADDI R6,R6,2\n"
"        RET\n");

void bm_c8(int *s, int *d, int *pal, int mots);        /* 2 index par mot */
asm(".func _bm_c8\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LW   R4,3(R6)\n"
"        ADD  R4,R4,R1\n"
"        SW   R4,3(R6)\n"
"bm8:    LW   R4,0(R1)\n"
"        SRLI R5,R4,8\n"
"        LWX  R7,R3,R5\n"
"        SW   R7,0(R2)\n"
"        SLLI R4,R4,8\n"
"        SRLI R4,R4,8\n"
"        LWX  R7,R3,R4\n"
"        SW   R7,1(R2)\n"
"        ADDI R2,R2,2\n"
"        INC  R1\n"
"        LW   R7,3(R6)\n"
"        CMP  R1,R7\n"
"        BNE  bm8\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        LW   R7,2(R6)\n"
"        ADDI R6,R6,3\n"
"        RET\n");

int bm_oct(int k) {                /* l'octet k d'une ligne en 32 bits */
    return k & 1 ? bm_brut[k >> 1] & 255 : (unsigned)bm_brut[k >> 1] >> 8;
}

void bm_convertit(void) {
    int x, w, k, i, r, g, b, n;
    if (bm_format == 24) bm_c24(bm_brut, bm_pix, bm_l + 1 >> 1);
    else if (bm_format == 32) bm_c32(bm_brut, bm_pix, bm_l);
    else if (bm_format == 565) bm_echange(bm_brut, bm_pix, bm_l);
    else if (bm_format == 8) bm_c8(bm_brut, bm_pix, bm_pal, bm_l + 1 >> 1);
    else if (bm_format == 555) {
        for (x = 0; x < bm_l; x++) {
            w = bm_retourne(bm_brut[x]);
            g = w >> 5 & 31;
            bm_pix[x] = (w & 0x7C00) << 1 | g << 6 | g >> 4 << 5 | w & 31;
        }
    } else if (bm_format == 4) {
        for (x = 0, k = 0; x < bm_l; k++) {
            w = bm_brut[k];
            for (i = 0; i < 4; i++) {
                bm_pix[x++] = bm_pal[(unsigned)w >> 12];
                w <<= 4;
            }
        }
    } else if (bm_format == 1) {
        for (x = 0, k = 0; x < bm_l; k++) {
            w = bm_brut[k];
            n = bm_l - x;
            if (n > 16) n = 16;
            for (i = 0; i < n; i++) {
                bm_pix[x++] = bm_pal[(unsigned)w >> 15];
                w <<= 1;
            }
        }
    } else {                       /* 32 bits, masques dans le désordre */
        for (x = 0; x < bm_l; x++) {
            r = bm_oct(4 * x + bm_pos[0]);
            g = bm_oct(4 * x + bm_pos[1]);
            b = bm_oct(4 * x + bm_pos[2]);
            bm_pix[x] = rvb(r, g, b);
        }
    }
}

int bm_b(int k) {                  /* l'octet k du premier secteur (les en-têtes) */
    return k & 1 ? bm_sec[k >> 1] & 255 : bm_sec[k >> 1] >> 8;
}
unsigned bm_w(int k) { return bm_b(k) | bm_b(k + 1) << 8; }

/* le masque des 4 octets en k : la place (0 à 3) de l'octet entier qu'il désigne, ou -1 */
int bm_place(int k) {
    int i, n, p;
    n = 0;
    p = -1;
    for (i = 0; i < 4; i++) {
        if (bm_b(k + i) == 255) { p = i; n++; }
        else if (bm_b(k + i)) return -1;
    }
    return n == 1 ? p : -1;
}

int bm_ouvre(char *chemin) {
    int t[3], r, hs, comp, i, n, pal, a, v, c, rr, gg, bb;
    unsigned th, tl, off, taille_l, taille_h, fin_tete;
    r = fichier_op(4, chemin, t);
    if (r == -8) return BM_CARTE;
    if (r || (t[2] & 0x10)) return BM_INTROUVABLE;
    th = t[0];
    tl = t[1];
    if (!th && tl < 54) return BM_COUPE;
    if (!ouvrir(chemin)) return BM_CARTE;
    bm_cll = BM_FS_CL[0];
    bm_clh = BM_FS_CL[1];
    bm_cls = 0;
    bm_fok = bm_faute = 0;
    bm_i = 512;
    bm_rang = 0;
    if (!bm_secteur(1)) return BM_CARTE;
    if (bm_b(0) != 'B' || bm_b(1) != 'M') return BM_INCONNU;
    hs = bm_w(14);
    if (bm_w(16) || (hs != 40 && hs != 56 && hs != 108 && hs != 124)) return BM_INCONNU;
    if (!th && tl < 14 + hs) return BM_COUPE;
    off = bm_w(10);
    if (bm_w(12)) return BM_COUPE;             /* des données au-delà de 65 535 : pas d'un BMP sensé */
    bm_bpp = bm_w(28);
    comp = bm_w(30);
    if (bm_w(32)) return BM_INCONNU;
    bm_l = bm_w(18);
    if (bm_w(20)) return bm_w(20) < 0x8000 ? BM_GRAND : BM_COUPE;
    bm_h = bm_w(22);
    v = bm_w(24);
    bm_haut_en_bas = 0;
    if (v == 0xFFFF && (unsigned)bm_h > 0x8000) { bm_h = 0 - bm_h; bm_haut_en_bas = 1; }
    else if (v) return (unsigned)v < 0x8000 ? BM_GRAND : BM_COUPE;
    if (!bm_l || !bm_h) return BM_COUPE;
    if ((unsigned)bm_l > BM_MAX || (unsigned)bm_h > BM_MAX) return BM_GRAND;
    if (bm_bpp != 1 && bm_bpp != 4 && bm_bpp != 8 && bm_bpp != 16 && bm_bpp != 24 && bm_bpp != 32) return BM_INCONNU;
    if (comp && !((comp == 3 || comp == 6) && (bm_bpp == 16 || bm_bpp == 32))) return BM_INCONNU;
    bm_format = bm_bpp;
    fin_tete = 14 + hs;
    if (comp) {
        if (hs == 40) fin_tete += comp == 6 ? 16 : 12;
        if (!th && tl < fin_tete) return BM_COUPE;
        if (bm_bpp == 16) {
            if (bm_w(56) || bm_w(60) || bm_w(64)) return BM_INCONNU;
            rr = bm_w(54); gg = bm_w(58); bb = bm_w(62);
            if (rr == 0xF800 && gg == 0x07E0 && bb == 0x001F) bm_format = 565;
            else if (rr == 0x7C00 && gg == 0x03E0 && bb == 0x001F) bm_format = 555;
            else return BM_INCONNU;
        } else {
            for (i = 0; i < 3; i++) if ((bm_pos[i] = bm_place(54 + 4 * i)) < 0) return BM_INCONNU;
            bm_format = bm_pos[0] == 2 && bm_pos[1] == 1 && bm_pos[2] == 0 ? 32 : 33;
        }
    } else if (bm_bpp == 16) bm_format = 555;
    if (off < fin_tete) return BM_COUPE;
    taille_l = (unsigned)(bm_l * bm_bpp + 31) >> 5 << 2;       /* octets d'une ligne : 5 120 au plus */
    bm_mots = taille_l >> 1;
    taille_h = mulhu(taille_l, bm_h);
    taille_l = taille_l * bm_h + off;
    taille_h += taille_l < off;
    if (th < taille_h || (th == taille_h && tl < taille_l)) return BM_COUPE;
    /* la palette, puis jusqu'aux pixels : on avance octet par octet (la palette) puis par secteurs entiers */
    bm_i = 0;
    pal = 0;
    if (bm_bpp <= 8) {
        pal = 1 << bm_bpp;
        v = bm_w(46);
        if (v && !bm_w(48) && (unsigned)v < pal) pal = v;
        if ((off - fin_tete) >> 2 < pal) pal = (off - fin_tete) >> 2;
        memset(bm_pal, 0, 256);
    }
    a = 0;
    if (pal) {
        for (; a < fin_tete; a++) bm_octet();
        for (i = 0; i < pal; i++) {
            bb = bm_octet();
            gg = bm_octet();
            rr = bm_octet();
            bm_octet();
            bm_pal[i] = rvb(rr, gg, bb);
        }
        a += 4 * pal;
    }
    n = off - a;                   /* octets à passer */
    if ((unsigned)n > 512 - bm_i) {
        n -= 512 - bm_i;
        bm_i = 512;
        for (c = (unsigned)n >> 9; c; c--) if (!bm_secteur(0)) return BM_CARTE;
        n &= 511;
        if (n) {
            if (!bm_secteur(1)) return BM_CARTE;
            bm_i = n;
        }
    } else bm_i += n;
    return bm_faute ? BM_CARTE : BM_OK;
}

/* La ligne suivante du fichier dans bm_pix ; rend sa place dans l'image (0 en haut), ou -1 si la carte ne se lit pas. */
int bm_ligne(void) {
    int y;
    if (bm_rang >= bm_h) return -1;
    bm_lit_mots(bm_brut, bm_mots);
    if (bm_faute) return -1;
    bm_convertit();
    y = bm_haut_en_bas ? bm_rang : bm_h - 1 - bm_rang;
    bm_rang++;
    return y;
}

/* ---- l'écriture ---- */
void bm_met32(int *d, unsigned v) {            /* 4 octets poids faible d'abord, dans deux mots */
    d[0] = bm_retourne(v);
    d[1] = 0;
}

int bm_ecrit(char *chemin, int l, int h, void (*fn)(int y, int *d)) {
    int r, y, n;
    unsigned oh, ol, a;
    int *e;
    r = fichier_op(2, chemin, 0);
    if (r) return r == -7 ? BM_PLEINE : BM_ECRITURE;
    n = (l + 1 & -2) * 2;          /* octets d'une ligne */
    ol = n * h;
    oh = mulhu(n, h);
    e = bm_brut;
    memset(e, 0, 33);
    e[0] = 0x424D;                 /* « BM » */
    a = ol + 66;
    bm_met32(e + 1, a);            /* taille du fichier */
    e[2] = bm_retourne(oh + (a < ol));
    bm_met32(e + 5, 66);           /* début des pixels */
    bm_met32(e + 7, 40);
    bm_met32(e + 9, l);
    bm_met32(e + 11, h);
    e[13] = 0x0100;                /* 1 plan, */
    e[14] = 0x1000;                /* 16 bits */
    bm_met32(e + 15, 3);           /* BI_BITFIELDS */
    bm_met32(e + 17, ol);
    e[18] = bm_retourne(oh);
    bm_met32(e + 19, 2835);        /* 72 points par pouce */
    bm_met32(e + 21, 2835);
    bm_met32(e + 27, 0xF800);
    bm_met32(e + 29, 0x07E0);
    bm_met32(e + 31, 0x001F);
    r = ecrire_carte(e, 0, 66);
    for (y = h - 1; y >= 0 && !r; y--) {
        bm_pix[l] = 0;             /* le complément à 4 octets */
        fn(y, bm_pix);
        bm_echange(bm_pix, bm_brut, n >> 1);
        r = ecrire_carte(bm_brut, 0, n);
    }
    necrire = erfic = 0;
    if (r) erfic = 1;
    if (!fermer()) return BM_PLEINE;
    return BM_OK;
}
