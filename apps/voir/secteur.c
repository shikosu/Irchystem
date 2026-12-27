/* secteur.c : lire un fichier secteur par secteur en gardant le bureau vivant (repris d'apps/medias.c, rapport 09 §9). Inclus par obj.c.
   Le moniteur ne donne que le premier cluster : après, aucun fichier n'est ouvert, et evenement() est permis entre deux secteurs. */
unsigned sec[256], fat[256];                  /* le secteur lu, 2 octets par mot, le premier en poids fort ; un secteur de la FAT */
unsigned clh, cll, fah, fal;                  /* le cluster en cours ; le secteur de FAT gardé, si fok */
int cls, fok;                                 /* le prochain secteur dans le cluster */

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
