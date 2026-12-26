/* sd.c : la carte SD lue et écrite par le noyau lui-même (rapport 06 §1 et §1 bis ; rapport 08 §6.4) : les secteurs,
   la géométrie de la FAT32, et dossier() (le dossier racine). Les fonctions 49 à 56 sont dans fat.c.

   Sur l'IM-1 : SPI (SD_CTRL, SD_DATA, SD_STATUS, et SD_WORD pour lire les 256 mots d'un secteur). La carte est déjà en
   mode SPI : le moniteur l'a initialisée pour charger IRCHYS.IMX. Comme lui : table de partitions MBR (type 0B ou 0C) ou
   disque sans partitions, 512 octets par secteur, cartes SDHC/SDXC (adresse = numéro de secteur). Un mot = 2 octets,
   l'octet HAUT d'abord (comme le moniteur). Les nombres de 32 bits sont des paires (poids fort, poids faible).
   Sur le Mac (banc du lot 1B, et mac_essai) : la carte est un fichier image (sd_fd) ; sans image, rien ne se lit.

   Un seul tampon de secteur (sdb), pour les dossiers comme pour la FAT. Il garde le secteur (sdh, sdl) tant que sdok = 1 ;
   fat.c met sdok à 0 au début de chaque appel et après chaque appel du moniteur, qui a pu écrire entre-temps.

   Sur l'IM-1, sdb n'a pas de place à lui : ce sont les 256 premiers mots de tdem (lancer.c, 2 048 mots), comme le
   permet le rapport 08 §2.5 ; fat.c y met aussi ses noms et chemins (mots 256 à 703, lot 4A). Le texte de
   DEMARRE.TXT n'y sert qu'au départ : demarre() le lit et l'analyse avant de lancer quoi que ce soit (fat.c remet
   sdok à 0 au début de chaque appel : aucun secteur n'est cru en place). Les 850 derniers mots de tdem gardent les
   lignes du menu du fond (lancer.c), loin des mots 0 à 703. Si tdem resservait encore autrement, il faudrait remettre
   sdok à 0 après. */

#ifdef IM1
#define mot16 unsigned
#else
typedef unsigned short mot16;      /* sur le Mac aussi, les calculs de 32 bits se font sur des paires de mots de 16 bits */
#endif

enum { SD_SECT = 256 };
#ifdef IM1
#define sdb ((unsigned *)tdem)     /* le secteur lu ou écrit (répertoire, FAT, FSInfo) : voir plus haut */
#else
mot16 sdb[SD_SECT];
#endif
mot16 sdh, sdl;                    /* son numéro */
int sdok;                          /* 1 : sdb est le contenu du secteur (sdh, sdl) */
/* la géométrie, relue par monte() */
mot16 fath, fatl;                  /* 1er secteur de la FAT */
mot16 dath, datl;                  /* 1er secteur des données (cluster 2) */
int spcd;                          /* log2 (secteurs par cluster) */
int nfat;                          /* nombre de FAT */
mot16 fszh, fszl;                  /* secteurs par FAT */
mot16 rach, racl;                  /* 1er cluster du dossier racine (le BPB : la vraie racine) */
mot16 mxh, mxl;                    /* 1er numéro de cluster qui n'existe pas (comme FS_MAXCL du moniteur) */
/* le parcours de dossier() : dossier(n + 1) reprend où dossier(n) s'est arrêté */
int dn = -1;                       /* le dernier fichier rendu (-1 : on repart du début) */
mot16 dch, dcl;                    /* cluster courant du répertoire */
int dsec, dent, dfin;              /* secteur dans le cluster, prochaine entrée (0 à 15), fin atteinte */

#ifdef IM1
int sd_x(int b) {
    SD_DATA = b;
    while (SD_STATUS & 1) ;
    return SD_DATA;
}

/* Envoie une commande de lecture ou d'écriture (CMD17, CMD24) du secteur (h, l) ; rend la réponse R1 de la carte. */
int sd_cmd(int c, mot16 h, mot16 l) {
    int i, r;
    SD_CTRL = 2;                   /* CS relâché (vitesse rapide), 8 coups d'horloge, CS repris */
    sd_x(0xFF);
    SD_CTRL = 3;
    sd_x(0x40 | c);
    sd_x(h >> 8); sd_x(h & 255); sd_x(l >> 8); sd_x(l & 255);
    sd_x(0xFF);
    for (i = 0; i < 10 && (r = sd_x(0xFF)) & 0x80; i++) ;
    return r;
}

/* Lit le secteur (h, l) dans sdb ; rend 1 si tout va bien. */
int sd_lit(mot16 h, mot16 l) {
    unsigned i;
    int r;
    if (sdok && sdh == h && sdl == l) return 1;
    sdok = 0;
    if (sd_cmd(17, h, l) == 0) {   /* CMD17 : un secteur */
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

/* Écrit sdb dans le secteur (h, l) (CMD24, comme sd_wrx du moniteur) ; rend 1 si la carte l'a pris et a fini de
   l'écrire (1 s au plus). Ensuite sdb est le contenu de ce secteur. */
int sd_ecrit(mot16 h, mot16 l) {
    unsigned i, t;
    int r;
    sdok = 0;
    if (sd_cmd(24, h, l) == 0) {
        sd_x(0xFF);                /* 1 octet d'espacement, puis le jeton « début de données » */
        sd_x(0xFE);
        for (i = 0; i < SD_SECT; i++) {
            sd_x(sdb[i] >> 8);
            sd_x(sdb[i] & 255);
        }
        sd_x(0xFF);                /* 2 octets de CRC (ignorés en mode SPI) */
        sd_x(0xFF);
        if ((sd_x(0xFF) & 0x1F) == 5) {      /* xxx00101 : données acceptées */
            t = TIMER_MS;          /* la carte tient MISO à 0 pendant l'écriture */
            while ((r = sd_x(0xFF)) != 0xFF && TIMER_MS - t < 1000) ;
            if (r == 0xFF) {
                sdok = 1;
                sdh = h; sdl = l;
            }
        }
    }
    SD_CTRL = 2;
    sd_x(0xFF);
    return sdok;
}

/* Attend que la carte ait fini sa dernière écriture (rapport 11 §3) : sélectionnée, elle tient MISO à 0 tant qu'elle est
   « occupée ». Sans limite de temps : l'écran d'arrêt ne doit jamais dire à tort qu'on peut la retirer. */
void sd_finie(void) {
    SD_CTRL = 3;
    sd_x(0xFF);
    while (sd_x(0xFF) != 0xFF) ;
    SD_CTRL = 2;
    sd_x(0xFF);
}
#else
#include <unistd.h>
int sd_fd = -1;                    /* l'image de la carte (banc du lot 1B) ; -1 : pas de carte */
long sd_nlu, sd_necrit;            /* secteurs lus et écrits (mesures du banc) */
long sd_panne = -1;                /* banc : nombre d'écritures permises avant une « panne » de la carte (-1 : jamais) */

int sd_lit(mot16 h, mot16 l) {
    unsigned char b[512];
    int i;
    if (sdok && sdh == h && sdl == l) return 1;
    sdok = 0;
    if (sd_fd < 0 || pread(sd_fd, b, 512, ((long)h << 16 | l) * 512L) != 512) return 0;
    for (i = 0; i < SD_SECT; i++) sdb[i] = b[2 * i] << 8 | b[2 * i + 1];
    sd_nlu++;
    sdok = 1;
    sdh = h; sdl = l;
    return 1;
}

int sd_ecrit(mot16 h, mot16 l) {
    unsigned char b[512];
    int i;
    sdok = 0;
    if (sd_panne == 0) return 0;
    if (sd_panne > 0) sd_panne--;
    for (i = 0; i < SD_SECT; i++) {
        b[2 * i] = sdb[i] >> 8;
        b[2 * i + 1] = sdb[i] & 255;
    }
    if (sd_fd < 0 || pwrite(sd_fd, b, 512, ((long)h << 16 | l) * 512L) != 512) return 0;
    sd_necrit++;
    sdok = 1;
    sdh = h; sdl = l;
    return 1;
}
#endif

int octet(int k) { return k & 1 ? sdb[k >> 1] & 255 : sdb[k >> 1] >> 8; }
mot16 le16(int k) { return octet(k) | octet(k + 1) << 8; }
void pose(int k, int v) {          /* l'octet k de sdb ← v */
    if (k & 1) sdb[k >> 1] = sdb[k >> 1] & 0xFF00 | v & 255;
    else sdb[k >> 1] = sdb[k >> 1] & 255 | (v & 255) << 8;
}

void ajoute32(mot16 *h, mot16 *l, mot16 bh, mot16 bl) {
    mot16 s;
    s = *l + bl;
    *h += bh + (s < bl);
    *l = s;
}

/* Le secteur s du cluster (ch, cl) : dat + (cl - 2) << spcd + s, dans (sch, scl). */
mot16 sch, scl;
void secteur(mot16 ch, mot16 cl, int s) {
    mot16 h, l;
    h = ch - (cl < 2);
    l = cl - 2;
    if (spcd) {
        h = h << spcd | l >> 16 - spcd;
        l <<= spcd;
    }
    ajoute32(&h, &l, dath, datl);
    ajoute32(&h, &l, 0, s);
    sch = h; scl = l;
}

int lit_cluster(mot16 ch, mot16 cl, int s) {
    secteur(ch, cl, s);
    return sd_lit(sch, scl);
}

/* Lit dans sdb le secteur de la 1re FAT qui a l'entrée du cluster (ch, cl) ; rend l'octet de l'entrée, −1 si la carte
   ne se lit pas. (fo_h, fo_l) : le numéro de ce secteur depuis le début de la FAT (cluster / 128). */
mot16 fo_h, fo_l;
int fat_pos(mot16 ch, mot16 cl) {
    mot16 h, l;
    h = fo_h = ch >> 7;
    l = fo_l = ch << 9 | cl >> 7;
    ajoute32(&h, &l, fath, fatl);
    return sd_lit(h, l) ? (cl & 127) << 2 : -1;
}

/* Cluster suivant de (dch, dcl) dans la FAT ; rend 0 en fin de chaîne (ou si la FAT ne se lit pas). */
int suivant(void) {
    int k;
    k = fat_pos(dch, dcl);
    if (k < 0) return 0;
    dcl = le16(k);
    dch = le16(k + 2) & 0x0FFF;
    if (dch == 0x0FFF && dcl >= 0xFFF8) return 0;
    return dch || dcl >= 2;
}

/* Lit le secteur 0, la partition et son secteur de démarrage : la géométrie (comme fs_mount du moniteur) ; rend 1 si
   c'est une FAT32 que le moniteur sait lire. */
int geometrie(void) {
    mot16 ph, pl, res, th, tl, c;
    int i;
    sdok = 0;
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
    nfat = octet(16);
    fszl = le16(36); fszh = le16(38);          /* secteurs par FAT */
    racl = le16(44); rach = le16(46) & 0x0FFF; /* cluster du dossier racine */
    tl = le16(32); th = le16(34);              /* secteurs de la partition */
    if (!th && !tl) tl = le16(19);
    fath = ph; fatl = pl;
    ajoute32(&fath, &fatl, 0, res);
    dath = fath; datl = fatl;
    for (i = 0; i < nfat; i++) ajoute32(&dath, &datl, fszh, fszl);
    /* clusters : (secteurs - (réservés + FAT)) >> spcd, + 2 ; jamais plus que la FAT n'en décrit (128 par secteur) */
    res = dath - ph - (datl < pl);
    c = datl - pl;
    ajoute32(&th, &tl, ~res, ~c);
    ajoute32(&th, &tl, 0, 1);      /* - (dat - partition) */
    for (i = 0; i < spcd; i++) {
        tl = tl >> 1 | th << 15;
        th >>= 1;
    }
    mxh = th; mxl = tl;
    ajoute32(&mxh, &mxl, 0, 2);
    th = fszh << 7 | fszl >> 9;
    tl = fszl << 7;
    if (mxh > th || mxh == th && mxl > tl) { mxh = th; mxl = tl; }
    return 1;
}

/* Prépare le parcours du dossier racine pour dossier(). */
int monte(void) {
    dn = -1;
    dfin = 1;
    if (!geometrie()) return 0;
    dch = rach; dcl = racl;
    dsec = dent = dfin = 0;
    return 1;
}

/* Le nom de l'entrée qui commence à l'octet k de sdb : « NOM.EXT » ou « NOM », en majuscules, dans t (13 cases). */
void nom_entree(int k, char *t) {
    int c, i, n;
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
}

/* Le fichier suivant du dossier : nom 8.3 dans t (« NOM.EXT », ou « NOM »), taille dans *ta ; rend 0 à la fin. */
int entree(char *t, int *ta) {
    int k, c, a;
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
        nom_entree(k, t);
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
