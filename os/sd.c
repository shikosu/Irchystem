/* sd.c : dossier() (rapport 06 §1 et §1 bis) : le dossier racine de la carte SD, lu par le noyau lui-même
   (SPI : SD_CTRL, SD_DATA, SD_STATUS, et SD_WORD pour les 256 mots d'un secteur) et la FAT32.

   La carte est déjà en mode SPI : le moniteur l'a initialisée pour charger IRCHYS.IMX. Comme lui :
   table de partitions MBR (type 0B ou 0C) ou disque sans partitions, 512 octets par secteur, cartes
   SDHC/SDXC (adresse = numéro de secteur). Un mot = 2 octets, l'octet HAUT d'abord (comme le moniteur).
   Les nombres de 32 bits sont des paires (poids fort, poids faible). On ne fait que lire. */

#ifdef IM1
enum { SD_SECT = 256 };
unsigned sdb[SD_SECT];             /* le secteur lu (répertoire, ou FAT) */
unsigned sdh, sdl;                 /* son numéro */
int sdok;                          /* 1 : sdb contient le secteur (sdh, sdl) */
unsigned fath, fatl;               /* 1er secteur de la FAT */
unsigned dath, datl;               /* 1er secteur des données (cluster 2) */
int spcd;                          /* log2 (secteurs par cluster) */
/* le parcours du dossier : dossier(n + 1) reprend où dossier(n) s'est arrêté */
int dn = -1;                       /* le dernier fichier rendu (-1 : on repart du début) */
unsigned dch, dcl;                 /* cluster courant du répertoire */
int dsec, dent, dfin;              /* secteur dans le cluster, prochaine entrée (0 à 15), fin atteinte */

int sd_x(int b) {
    SD_DATA = b;
    while (SD_STATUS & 1) ;
    return SD_DATA;
}

/* Lit le secteur (h, l) dans sdb ; rend 1 si tout va bien. */
int sd_lit(unsigned h, unsigned l) {
    unsigned i;
    int r;
    if (sdok && sdh == h && sdl == l) return 1;
    sdok = 0;
    SD_CTRL = 2;                   /* CS relâché (vitesse rapide), 8 coups d'horloge, CS repris */
    sd_x(0xFF);
    SD_CTRL = 3;
    sd_x(0x40 | 17);               /* CMD17 : un secteur */
    sd_x(h >> 8); sd_x(h & 255); sd_x(l >> 8); sd_x(l & 255);
    sd_x(0xFF);
    for (i = 0; i < 10 && (r = sd_x(0xFF)) & 0x80; i++) ;
    if (r == 0) {
        for (i = 0; i < 40000 && (r = sd_x(0xFF)) != 0xFE; i++) ;   /* le jeton de début */
        if (r == 0xFE) {
            SD_WORD = 0;           /* 1er mot ; chaque lecture de SD_WORD rend le mot et lance le suivant */
            for (i = 0; i < SD_SECT; i++) {
                while (SD_STATUS & 1) ;
                sdb[i] = SD_WORD;
            }
            while (SD_STATUS & 1) ;   /* le dernier échange lancé : les 2 octets de CRC */
            sdok = 1;
            sdh = h; sdl = l;
        }
    }
    SD_CTRL = 2;
    sd_x(0xFF);
    return sdok;
}

int octet(int k) { return k & 1 ? sdb[k >> 1] & 255 : sdb[k >> 1] >> 8; }
unsigned le16(int k) { return octet(k) | octet(k + 1) << 8; }

void ajoute32(unsigned *h, unsigned *l, unsigned bh, unsigned bl) {
    unsigned s;
    s = *l + bl;
    *h += bh + (s < bl);
    *l = s;
}

/* Le secteur s du cluster (ch, cl) : dat + (cl - 2) << spcd + s. */
int lit_cluster(unsigned ch, unsigned cl, int s) {
    unsigned h, l;
    h = ch - (cl < 2);
    l = cl - 2;
    if (spcd) {
        h = h << spcd | l >> 16 - spcd;
        l <<= spcd;
    }
    ajoute32(&h, &l, dath, datl);
    ajoute32(&h, &l, 0, s);
    return sd_lit(h, l);
}

/* Cluster suivant de (dch, dcl) dans la FAT ; rend 0 en fin de chaîne (ou si la FAT ne se lit pas). */
int suivant(void) {
    unsigned h, l, k;
    h = dch >> 7;                  /* secteur de la FAT : fat + cluster / 128 */
    l = dch << 9 | dcl >> 7;
    ajoute32(&h, &l, fath, fatl);
    k = (dcl & 127) << 2;
    if (!sd_lit(h, l)) return 0;
    dcl = le16(k);
    dch = le16(k + 2) & 0x0FFF;
    if (dch == 0x0FFF && dcl >= 0xFFF8) return 0;
    return dch || dcl >= 2;
}

/* Lit le secteur 0, la partition et son secteur de démarrage ; prépare le parcours du dossier racine. */
int monte(void) {
    unsigned ph, pl, res, fh, fl, c;
    int i, nf;
    sdok = 0;
    dn = -1;
    dfin = 1;
    if (!sd_lit(0, 0) || le16(510) != 0xAA55) return 0;
    ph = pl = 0;
    c = octet(0);
    if (c != 0xEB && c != 0xE9) {  /* table de partitions : la première de type 0B ou 0C */
        for (i = 0; i < 4 && (c = octet(450 + 16 * i)) != 0x0B && c != 0x0C; i++) ;
        if (i == 4) return 0;
        pl = le16(454 + 16 * i);
        ph = le16(456 + 16 * i);
        if (!sd_lit(ph, pl) || le16(510) != 0xAA55) return 0;
    }
    if (le16(11) != 512 || le16(17) || le16(22)) return 0;     /* 512 octets par secteur, FAT32 */
    c = octet(13);
    for (spcd = 0; spcd < 8 && 1 << spcd != c; spcd++) ;
    if (spcd == 8) return 0;
    res = le16(14);
    nf = octet(16);
    fl = le16(36); fh = le16(38);  /* secteurs par FAT */
    dcl = le16(44); dch = le16(46) & 0x0FFF;   /* cluster du dossier racine */
    fath = ph; fatl = pl;
    ajoute32(&fath, &fatl, 0, res);
    dath = fath; datl = fatl;
    for (i = 0; i < nf; i++) ajoute32(&dath, &datl, fh, fl);
    dsec = dent = dfin = 0;
    return 1;
}

/* Le fichier suivant du dossier : nom 8.3 dans t (« NOM.EXT », ou « NOM »), taille dans *ta ; rend 0 à la fin. */
int entree(char *t, int *ta) {
    int k, c, a, i, n;
    while (!dfin) {
        if (dent == 16) {
            dent = 0;
            if (++dsec == 1 << spcd) {
                dsec = 0;
                if (!suivant()) { dfin = 1; return 0; }
            }
        }
        if (!lit_cluster(dch, dcl, dsec)) { dfin = 1; return 0; }
        k = dent++ << 5;           /* l'entrée : 32 octets */
        c = octet(k);
        if (c == 0) { dfin = 1; return 0; }
        a = octet(k + 11);
        if (c == 0xE5 || a == 0x0F || a & 0x18) continue;   /* effacée, morceau de nom long, volume, dossier */
        n = 0;
        for (i = 0; i < 8; i++) {
            c = octet(k + i);
            if (i == 0 && c == 0x05) c = 0xE5;
            if (c != ' ') n = i + 1;
            t[i] = c;
        }
        if (octet(k + 8) != ' ') {
            t[n++] = '.';
            for (i = 8; i < 11 && (c = octet(k + i)) != ' '; i++) t[n++] = c;
        }
        t[n] = 0;
        for (i = 0; i < n; i++) if (t[i] >= 'a' && t[i] <= 'z') t[i] -= 32;
        *ta = le16(k + 30) ? 0xFFFF : le16(k + 28);
        return 1;
    }
    return 0;
}

int n_dossier(int n, char *nom, int *taille) {
    char t[13];
    int s, i;
    if (n < 0) return 0;
    if (n != dn + 1 || n == 0) {   /* on repart du début (n = 0 : la carte a pu changer) */
        if (!monte()) return 0;
        while (dn + 1 < n) {
            if (!entree(t, &s)) return 0;
            dn++;
        }
    }
    if (!entree(t, &s)) return 0;
    dn = n;
    for (i = 0; t[i]; i++) nom[i] = t[i];
    nom[i] = 0;
    *taille = s;
    return 1;
}
#else
int n_dossier(int n, char *nom, int *taille) { (void)n; (void)nom; (void)taille; return 0; }
#endif
