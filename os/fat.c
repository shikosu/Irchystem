/* fat.c : les fonctions 49 à 56 et 60 du noyau (rapport 08 §2.1, §2.4 et §6 ; rapport 18) : les fichiers et les dossiers de la carte SD.

   Lot 1B : la racine, 49 à 52. Lot 4A : les chemins partout, le dossier courant de chaque place (§6.2, §6.3), les
   fonctions 53 à 56, et « abandonner » une écriture ratée (fichier_op(5), choix T22 : fermer() de la libc des .IRX
   après une erreur, outil() après l'outil, finit() quand le programme qui écrivait s'arrête sans fermer). Rapport 18 : la
   carte pleine sans gel : la place libre cherchée par le noyau (fa_libre) et retenue (cn_…), la fonction 60. Jamais 0
   dans la table : un appel à l'adresse 0 relancerait le moniteur (§2.1).

   Les chemins (§6.2) : « / » sépare les noms ; un chemin qui commence par « / » part de la racine, sinon du dossier
   courant de l'appelant. fa_chemin() en fait d'abord la FORME PROPRE (fa_ab : "" pour la racine, "/A/B/X.C" sinon, noms
   8.3 en majuscules, « . » et « .. » déjà résolus sur le texte, « .. » de la racine = la racine), puis fa_descend()
   suit fa_ab depuis la racine, dossier par dossier. Le dossier courant d'une place est gardé sous cette forme (sans le
   « / » de la racine) dans la banque 41, en 128 p + 64 (§2.6) ; le noyau lui-même (courante = −1 : DEMARRE.TXT, le
   menu du fond) travaille à la racine. Un dossier est donc retrouvé par son chemin, et non par son cluster : c'est
   pourquoi enlever ou renommer le dossier courant d'un programme vivant, ou l'un de ses parents, est refusé (−9).

   Deux écrivains sur la même carte (§6.4, voie N) :
   - le CONTENU des fichiers reste au moniteur : ouvrir (op 6), créer (op 8), écrire (op 9), supprimer (op 5), par l'API 0x15 ;
     mais le noyau met d'abord FS_HINT sur un cluster libre (à la création, puis à chaque cluster par ecrire_carte()). Pour un
     fichier d'un dossier, le noyau met FS_ROOT sur ce dossier le temps des ops 1 et 6, 8 ou 5, puis le remet à la
     racine (dir_open relit FS_ROOT à chaque opération ; l'op 10 retrouve son entrée par W_DLBA et W_DOFF) ;
   - le noyau écrit lui-même les STRUCTURES : entrées de dossier (renommer, déplacer, effacer les noms longs, créer et
     enlever un dossier), FAT (toutes les copies, en gardant les 4 bits hauts d'une entrée), FSInfo (mis à « inconnu »,
     comme fsi_inv), et agrandit un dossier plein d'un cluster mis à zéro (le moniteur n'agrandit jamais un dossier :
     fs_slot rend E_FULLD).
   Pour rester d'accord avec le moniteur, le noyau : appelle l'op 0 (monter) avant tout ; relit la géométrie dans le BPB
   et refuse d'écrire (−8) si le moniteur en a une autre (carte changée ?) ; refuse d'écrire (−9) si un flux d'écriture
   est ouvert (X_WON) ; prend ses clusters là où fa_libre() a mis FS_HINT et l'avance ; met FC_LBA à 0xFFFFFFFF après chaque
   écriture de la FAT (le moniteur relira son secteur de FAT) ; remet FS_ROOT sur la racine avant de rendre la main. Il
   ne garde rien d'un appel à l'autre (sdok = 0 au début de chaque appel et après chaque appel du moniteur), sauf le
   curseur de lister() (comme dossier()), le compte en cours de place_carte(), et les secteurs de FAT où il n'y a plus rien
   de libre (banque 45 : voir « les clusters libres », plus bas, et comment le noyau sait ce que le moniteur a rendu).

   Ordre des écritures, pour qu'une coupure au milieu ne perde rien : un cluster est pris (FAT), mis à zéro, puis
   seulement chaîné ou nommé dans un dossier ; une entrée déplacée est d'abord écrite à sa nouvelle place, puis effacée
   de l'ancienne (avec ses noms longs du même secteur, dans la même écriture) ; un dossier enlevé est d'abord effacé de
   son parent, puis sa chaîne est libérée. Au pire, une coupure laisse un cluster perdu. FSInfo est mis à « inconnu »
   avant de prendre ou de rendre un cluster, jamais pour renommer.

   Pas de tableau en variable locale : les fonctions n_… tournent sur la pile du programme (§2.5). Les tampons sont
   globaux, et sur l'IM-1 ils sont dans tdem (lancer.c), dont le texte (DEMARRE.TXT) ne sert qu'au départ : sdb (sd.c,
   mots 0 à 255), puis fa_ch, fa_n83, fa_nm, fa_de et fa_e (mots 256 à 370), fa_ab, fa_ab2 et fa_cw (mots 384 à 703 ; la
   montre se sert de 384 à 587 pendant une recherche, gpu.c), et des tableaux de lancer.c (mots 704 à 1071) ;
   les 850 derniers mots de tdem (1198 à 2047) gardent les lignes du menu du fond. Sur le Mac (banc du
   lot 1B et du lot 4A), ce sont des tableaux à eux, le moniteur est mon_mac et sa RAM mram_mac (moniteur.h). */
#include "moniteur.h"

int temps(void);

/* ---- le moniteur ---- */
#ifdef IM1
int fa_mon(int op, char *nom) {
    int r;
    r = apific(op, nom, 0, 0);
    sdok = 0;                      /* le moniteur a pu écrire */
    return r;
}
#else
int (*mon_mac)(int op, char *nom);
int fa_mon(int op, char *nom) {
    sdok = 0;
    return mon_mac ? mon_mac(op, nom) : 0x1001;
}
#endif

/* Un code du moniteur → un code du §2.4. */
int fa_code(int r) {
    if (!r) return 0;
    if (r == E_NOTF) return -1;
    if (r == E_ISDIR) return -2;
    if (r == E_NAME) return -6;
    if (r == E_FULLD || r == E_FULLC) return -7;
    return -8;
}

/* ---- chemins et noms ---- */
#ifdef IM1                         /* sur l'IM-1, dans tdem après sdb (voir sd.c) : mots 256 à 703 */
#define fa_ch ((char *)tdem + 256)
#define fa_n83 ((char *)tdem + 320)
#define fa_nm ((char *)tdem + 331)
#define fa_de ((char *)tdem + 344)
#define fa_e ((unsigned *)tdem + 355)
#define fa_ab ((char *)tdem + 384)
#define fa_ab2 ((char *)tdem + 512)
#define fa_cw ((char *)tdem + 640)
#else
char fa_ch[64], fa_n83[11], fa_nm[13], fa_de[11], fa_ab[128], fa_ab2[128], fa_cw[64];
mot16 fa_e[16];
#endif
/* fa_ch : le chemin recopié (il peut être dans la banque de code du programme) ; fa_n83 : un nom, en 8.3 : 11
   caractères en majuscules, complétés par des espaces ; fa_nm : le même, « NOM.EXT », pour l'op 1 du moniteur ;
   fa_de : le nom 8.3 de « de » (renommer) ; fa_e : les 32 octets de l'entrée gardée (fa_garde) ; fa_ab : la forme
   propre du chemin (127 caractères au plus : dossier courant de 63, plus 64) ; fa_ab2 : celle de « de » (renommer) ;
   fa_cw : un dossier courant lu dans la banque 41. */
int fa_dos;                        /* 1 : un dossier est attendu (le chemin finit par "/", ".", "..") */
int fa_sl;                         /* 1 : le chemin a un "/" */
int fa_nb;                         /* le nombre de noms de fa_ab (0 : la racine) */
char *fa_interdit = "\"*+,/:;<=>?[\\]|";   /* comme x_pnup du moniteur */
char *fa_pt = "..          ";      /* « .. » puis « . » (fa_pt + 1), complétés à 11 caractères */

/* s → fa_n83 et fa_nm ; s finit par 0 ou "/". Rend 0, ou −6 si ce n'est pas un nom 8.3 permis. */
int fa_nom83(char *s) {
    int i, j, b, c;
    char *p;
    for (i = 0; i < 11; i++) fa_n83[i] = ' ';
    j = b = 0;                     /* j : caractères de la partie ; b : 0 la base, 8 l'extension */
    for (i = 0; (c = s[i] & 255) && c != '/'; i++) {
        if (c == '.') {
            if (b || !j) return -6;            /* deux points, ou rien avant le point */
            b = 8;
            j = 0;
            continue;
        }
        for (p = fa_interdit; *p && *p != c; p++) ;
        if (*p || c <= ' ' || c == 127 || j == (b ? 3 : 8)) return -6;
        if (c >= 'a' && c <= 'z') c -= 32;
        fa_n83[b + j++] = c;
    }
    if (!b && !j || (fa_n83[0] & 255) == 0xE5) return -6;   /* vide ; 0xE5 en tête : une entrée effacée */
    for (i = j = 0; i < 11; i++) {
        if (i == 8 && fa_n83[8] != ' ') fa_nm[j++] = '.';
        if (fa_n83[i] != ' ') fa_nm[j++] = fa_n83[i];
    }
    fa_nm[j] = 0;
    return 0;
}

/* Le dossier courant de la place p (sa forme propre : "" pour la racine) dans d (64 cases) ; p = −1 : la racine. */
void fa_cwd(int p, char *d) {
    d[0] = 0;
    if (p >= 0) bk_lit(B_ARGS, 128 * p + 64, d, 64);
}

/* 1 si le chemin propre b est a, ou est dans a. */
int fa_dans(char *a, char *b) {
    int i;
    for (i = 0; a[i] && a[i] == b[i]; i++) ;
    return !a[i] && (!b[i] || b[i] == '/');
}

/* Recopie le chemin s (fa_ch) et en fait la forme propre (fa_ab, fa_nb, fa_dos), depuis le dossier courant de
   l'appelant s'il ne commence pas par "/". d = 1 : il désigne un dossier, 8 niveaux au plus ; sinon 9 noms au plus (un
   fichier dans un dossier du 8e niveau). Rend 0, ou −6 (plus de 63 caractères, nom invalide, trop de niveaux). Rien
   n'est lu sur la carte : « A/.. » vaut « . » même si A n'existe pas. */
int fa_chemin(char *s, int d) {
    int i, j, n;
    char *p;
    mo_fin();                      /* la montre garde ce qu'elle cache dans fa_ab et fa_ab2 (gpu.c) */
    for (n = 0; n < 64 && (fa_ch[n] = s[n] & 255); n++) ;
    if (n == 64) return -6;
    n = fa_nb = fa_dos = fa_sl = 0;
    fa_ab[0] = 0;
    if (fa_ch[0] != '/') {
        fa_cwd(courante, fa_ab);
        for (; fa_ab[n]; n++) if (fa_ab[n] == '/') fa_nb++;
    }
    for (i = 0; fa_ch[i]; i = j) {
        for (j = i; fa_ch[j] && fa_ch[j] != '/'; j++) ;
        if (j == i) {              /* un "/" */
            j++;
            fa_sl = 1;
            continue;
        }
        fa_dos = fa_ch[j] == '/';
        if (fa_ch[i] == '.' && (j == i + 1 || fa_ch[i + 1] == '.' && j == i + 2)) {
            fa_dos = 1;
            if (j == i + 2 && n) {     /* ".." : on remonte d'un nom */
                while (fa_ab[--n] != '/') ;
                fa_nb--;
            }
        } else {
            if (fa_nom83(fa_ch + i)) return -6;
            fa_ab[n++] = '/';
            for (p = fa_nm; *p; ) fa_ab[n++] = *p++;
            fa_nb++;
        }
    }
    fa_ab[n] = 0;
    return fa_nb > 9 - d ? -6 : 0;
}

/* ---- les clusters libres (rapport 18) ----
   Ce que le noyau sait : un bit par secteur de FAT, dans la banque 45 (mots 0 à 4095). 0 : lu en entier sans y trouver de cluster
   libre, et rien n'y a été rendu depuis. 1 : on ne sait pas, il faudra le lire. Le noyau ne se trompe donc que dans un sens : il
   peut relire un secteur pour rien, jamais refuser une place qui existe ; et un cluster n'est pris qu'après avoir été lu libre.
   Un bit revient à 1 (cn_bit) dès qu'un cluster du secteur est rendu :
   - par le noyau : fat_ecrit() d'un 0 ;
   - par l'op 5 du moniteur (fichier_op(3)) : la chaîne est suivie avant (cn_chaine) ;
   - par l'op 10, que le programme appelle sans passer par le noyau : à la création (op 8), l'ancienne chaîne (W_OCL) est suivie, et
     ses secteurs notés à part (mots 4096 à 8191) ; cn_vu() les verse dans les premiers quand le flux est fermé.
   cn_vu(), au début de chaque appel et de chaque recherche, regarde aussi si le moniteur a rendu une chaîne sans que le noyau le
   sache (un programme qui appelle les ops 5 ou 8 lui-même) : le noyau laisse 0xFFFF dans le mot haut de T2, que chain_free est seul
   à écrire (jamais plus que 0x0FFF), et dans FS_ATTR, que fs_find est seul à écrire (un octet). Dans le doute, tout revient à 1 :
   chaîne rendue par on ne sait qui, carte montée de nouveau (FS_OK = 0) ou qui n'est plus la même, erreur de lecture, outil().
   Au-delà de 65 536 secteurs de FAT (8 millions de clusters), rien n'est retenu : ces secteurs sont toujours relus. */
enum { B_LIBRE = 45, CN_MOTS = 4096 };
#ifdef IM1
#define CN ((unsigned *)0xC000)    /* vu par BANK1, rendu aussitôt */
#else
mot16 CN[2 * CN_MOTS];
int BANK1;
#endif
int cn_ok;                         /* 0 : tout est à oublier */
int cn_att;                        /* 1 : un flux d'écriture créé par le noyau n'a pas été vu fermé ; 2 : et son ancienne chaîne est mal connue */

/* Le secteur de FAT (h, l) a peut-être un cluster libre ; a = CN_MOTS : il en aura quand le flux sera fermé. */
void cn_bit(int a, mot16 h, mot16 l) {
    int b;
    if (h) return;
    b = BANK1;
    BANK1 = B_LIBRE;
    CN[a + (l >> 4)] |= 1 << (l & 15);
    BANK1 = b;
}

void cn_vers(mot16 h, mot16 l) {   /* la prochaine recherche partira du cluster (h, l) */
    MRAM[FS_HINT] = l;
    MRAM[FS_HINT + 1] = h;
}

/* Ce que le moniteur a rendu depuis la dernière fois. */
void cn_vu(void) {
    int i, b, f;
    f = MRAM[T2 + 1] != 0xFFFF;
    b = BANK1;
    BANK1 = B_LIBRE;
    if (cn_att && !MRAM[X_WON]) {              /* fermé : l'ancienne chaîne est rendue */
        for (i = 0; i < CN_MOTS; i++) {
            CN[i] |= CN[i + CN_MOTS];
            CN[i + CN_MOTS] = 0;
        }
        if (f && cn_att == 1 && MRAM[FS_ATTR] == 0xFFFF) {     /* et rien d'autre : aucun nom cherché depuis la création */
            f = 0;
            cn_vers(MRAM[W_OCL + 1] & 0x0FFF, MRAM[W_OCL]);
        }
        cn_att = 0;
    }
    if (f || !cn_ok || !MRAM[FS_OK]) {
        for (i = 0; i < CN_MOTS; i++) {
            CN[i] = 0xFFFF;
            if (!cn_att) CN[i + CN_MOTS] = 0;
        }
        cn_ok = 1;
    }
    BANK1 = b;
    MRAM[T2 + 1] = 0xFFFF;
}

/* ---- le début de chaque fonction ---- */
/* Le début de chaque fonction : sdok = 0, la carte montée par le moniteur (op 0), la géométrie relue (sd.c).
   m = 1 : une opération du moniteur va suivre ; m = 2 : le noyau ou le moniteur va écrire. Alors le moniteur doit
   avoir la même carte que le noyau (fa_accord), et FS_ROOT est mis sur la racine ; pour écrire, pas de flux d'écriture ouvert. */
int fa_accord(void) {
    return MRAM[FS_SH] == spcd && MRAM[FS_NFAT] == nfat && MRAM[FS_FAT] == fatl && MRAM[FS_FAT + 1] == fath
        && MRAM[FS_DAT] == datl && MRAM[FS_DAT + 1] == dath && MRAM[FS_FSZ] == fszl && MRAM[FS_FSZ + 1] == fszh
        && MRAM[FS_MAXCL] == mxl && MRAM[FS_MAXCL + 1] == mxh;
}
int fa_prepare(int m) {
    sdok = 0;
    cn_vu();
    if (fa_mon(0, 0) || !geometrie()) return cn_ok = 0, -8;
    if (!m) return 0;
    if (m == 2 && MRAM[X_WON]) return -9;
    if (!fa_accord()) return cn_ok = 0, -8;
    MRAM[FS_ROOT] = racl;
    MRAM[FS_ROOT + 1] = rach;
    return 0;
}

/* ---- la FAT ---- */
mot16 nx_h, nx_l;                  /* fat_suivant : le cluster suivant */

int fa_inf(mot16 ah, mot16 al, mot16 bh, mot16 bl) { return ah < bh || ah == bh && al < bl; }
int fa_valide(mot16 h, mot16 l) { return (h || l >= 2) && fa_inf(h, l, mxh, mxl); }
mot16 fa_sw(mot16 v) { return v << 8 | v >> 8; }   /* un mot de sdb ↔ un nombre de 16 bits « petit-boutiste » */

/* Le cluster qui suit (ch, cl) : rend 1 (nx_h, nx_l), 0 en fin de chaîne, −1 si la FAT ne se lit pas ou si la
   chaîne est abîmée : 0, 1, au-delà de la carte, (ch, cl) lui-même, ou un cluster libre dans la FAT (le noyau
   écrirait dans un cluster qui n'est à personne). Le secteur de FAT du suivant est le plus souvent le même : déjà lu. */
int fat_suivant(mot16 ch, mot16 cl) {
    int k;
    k = fat_pos(ch, cl);
    if (k < 0) return -1;
    nx_l = le16(k);
    nx_h = le16(k + 2) & 0x0FFF;
    if (nx_h == 0x0FFF && nx_l >= 0xFFF8) return 0;
    if (!fa_valide(nx_h, nx_l) || nx_h == ch && nx_l == cl) return -1;
    k = fat_pos(nx_h, nx_l);
    if (k < 0 || !le16(k) && !(le16(k + 2) & 0x0FFF)) return -1;
    return 1;
}

/* L'entrée de FAT du cluster (ch, cl) ← (vh, vl), dans toutes les copies de la FAT ; les 4 bits hauts restent. Rend 1
   si tout est écrit. */
int fat_ecrit(mot16 ch, mot16 cl, mot16 vh, mot16 vl) {
    mot16 h, l;
    int k, i;
    MRAM[FC_LBA] = MRAM[FC_LBA + 1] = 0xFFFF;      /* le moniteur relira son secteur de FAT */
    k = fat_pos(ch, cl);
    if (k < 0) return 0;
    if (!vh && !vl) cn_bit(0, fo_h, fo_l);         /* un cluster rendu */
    k >>= 1;
    sdb[k] = fa_sw(vl);
    sdb[k + 1] = (vh & 255) << 8 | sdb[k + 1] & 0xF0 | vh >> 8 & 0x0F;
    h = fo_h; l = fo_l;
    ajoute32(&h, &l, fath, fatl);
    for (i = 0; i < nfat; i++) {
        if (!sd_ecrit(h, l)) return 0;
        ajoute32(&h, &l, fszh, fszl);
    }
    return 1;
}

/* Libère la chaîne qui commence en (ch, cl), cluster par cluster (comme chain_free du moniteur). Elle s'arrête au bout,
   ou devant un cluster qui n'est pas à elle (déjà libre, hors de la carte : une chaîne abîmée ne fait rien libérer de
   plus). La recherche suivante partira d'elle. Rend 0 ou −8. */
int fa_libere(mot16 ch, mot16 cl) {
    int r;
    if (fa_valide(ch, cl)) cn_vers(ch, cl);
    while (fa_valide(ch, cl)) {
        r = fat_suivant(ch, cl);
        if (!fat_ecrit(ch, cl, 0, 0)) return -8;
        if (r <= 0) break;
        ch = nx_h; cl = nx_l;
    }
    return 0;
}

/* Avant la 1re écriture depuis le montage : FSInfo (s'il est là) dit « nombre de clusters libres et prochain cluster
   libre inconnus » (0xFFFFFFFF), comme fsi_inv du moniteur ; puis FS_DIRTY = 1. */
int fa_fsi(void) {
    mot16 h, l;
    int i;
    if (MRAM[FS_DIRTY]) return 0;
    l = MRAM[FS_FSI];
    h = MRAM[FS_FSI + 1];
    if (h || l) {
        if (!sd_lit(h, l)) return -8;
        if (sdb[0] == 0x5252 && sdb[1] == 0x6141 && sdb[242] == 0x7272 && sdb[243] == 0x4161) {   /* RRaA … rrAa */
            for (i = 244; i < 248; i++) sdb[i] = 0xFFFF;
            if (!sd_ecrit(h, l)) return -8;
        }
    }
    MRAM[FS_DIRTY] = 1;
    return 0;
}

/* Note (cn_bit) les secteurs de FAT de la chaîne (ch, cl), que le moniteur va rendre. Rend 0, ou 1 si elle n'a pas pu être
   suivie jusqu'au bout (abîmée, ou plus de 65 535 clusters) : il faudra tout oublier quand elle sera rendue. */
int cn_chaine(int a, mot16 ch, mot16 cl) {
    mot16 n;
    int r;
    n = 0;
    while (fa_valide(ch, cl)) {
        r = fat_suivant(ch, cl);
        cn_bit(a, ch >> 7, ch << 9 | cl >> 7);
        if (!r) break;
        if (r < 0 || !++n) return 1;
        ch = nx_h; cl = nx_l;
    }
    return 0;
}

/* La 1re entrée libre de p à e (non compris), 0 s'il n'y en a pas. */
mot16 *fa_vide(mot16 *p, mot16 *e) {
    for (; p < e; p += 2) if (!*p && !(p[1] & 0xFF0F)) return p;
    return 0;
}

/* Met FS_HINT sur un cluster libre : le premier à partir de FS_HINT, un tour au plus, en ne lisant que les secteurs de FAT qui
   peuvent en avoir un ; le moniteur (op 9) ou fa_alloue() le prendra. La montre au bout de 300 ms. Rend 0, −7 (carte pleine) ou −8.
   Le secteur de FAT que le moniteur a déjà en mémoire (FATBUF) est regardé d'abord : le plus souvent, rien n'est lu. Celui
   où la place est trouvée y est mis : chaque secteur n'est lu qu'une fois (cp : la source et DEST se disputent FATBUF). */
int fa_libre(void) {
    mot16 h, l, dh, dl, fh, fl, th, tl, *p, *e;
    int i, r, b;
    sdok = 0;
    mo_t = temps();
    cn_vu();
    l = MRAM[FS_HINT];
    h = MRAM[FS_HINT + 1];
    if (!fa_valide(h, l)) cn_vers(h = 0, l = 2);
    i = (l & 127) << 1;
    dl = l = h << 9 | l >> 7;      /* des secteurs, depuis le début de la FAT : celui de FS_HINT, et le dernier (e : sa fin) */
    dh = h >>= 7;
    fh = mxh; fl = mxl;
    ajoute32(&fh, &fl, 0xFFFF, 0xFFFF);
    e = sdb + ((fl & 127) << 1) + 2;
    fl = fh << 9 | fl >> 7;
    fh >>= 7;
    p = MRAM + FATBUF + i;
    r = -7;
    b = BANK1;
    BANK1 = B_LIBRE;
    do {
        if (h || CN[l >> 4] >> (l & 15) & 1) {
            th = h; tl = l;
            ajoute32(&th, &tl, fath, fatl);
            if (p && MRAM[FC_LBA] == tl && MRAM[FC_LBA + 1] == th && !*p && !(p[1] & 0xFF0F)) { r = 0; break; }
            if (!sd_lit(th, tl)) { cn_ok = 0; r = -8; break; }
            p = fa_vide(sdb + i, h == fh && l == fl ? e : sdb + SD_SECT);
            if (!p && i) p = fa_vide(sdb + (h || l ? 0 : 4), sdb + i);     /* le début du 1er secteur */
            if (p) {
                cn_vers(h << 7 | l >> 9, (l << 7) + (p - sdb >> 1));
                for (i = 0; i < SD_SECT; i++) MRAM[FATBUF + i] = sdb[i];      /* le moniteur n'aura pas à le relire */
                MRAM[FC_LBA] = tl;
                MRAM[FC_LBA + 1] = th;
                r = 0;
                break;
            }
            if (!h) CN[l >> 4] &= ~(1 << (l & 15));
            mo_tic();
        }
        p = 0;
        i = 0;
        ajoute32(&h, &l, 0, 1);
        if (fa_inf(fh, fl, h, l)) { h = l = 0; i = 4; }    /* on repart du cluster 2 */
    } while (h != dh || l != dl);
    BANK1 = b;
    mo_fin();
    return r;
}

/* Prend un cluster libre, le marque fin de chaîne et avance FS_HINT (comme alloc_one) ; rend 0 (al_h, al_l), −7 ou −8. */
mot16 al_h, al_l;
int fa_alloue(void) {
    int e;
    e = fa_libre();
    if (e) return e;
    al_l = MRAM[FS_HINT];
    al_h = MRAM[FS_HINT + 1];
    if (!fat_ecrit(al_h, al_l, 0x0FFF, 0xFFFF)) return -8;
    if (!++MRAM[FS_HINT]) MRAM[FS_HINT + 1]++;
    return 0;
}

/* Les 16 mots d'une entrée de dossier en d : le nom n (11 octets) ; l'attribut (octet 11) reste ; l'octet 12 (minuscules
   à la Windows) à 0, comme fa_change. */
void fa_nommer(mot16 *d, char *n) {
    int i;
    for (i = 0; i < 5; i++) d[i] = (n[2 * i] & 255) << 8 | n[2 * i + 1] & 255;
    d[5] = (n[10] & 255) << 8 | d[5] & 255;
    d[6] &= 255;
}

/* L'entrée de dossier qui commence au mot w de sdb : le nom n (11 octets), attribut 0x10 (dossier), date 0x835D comme
   le moniteur, premier cluster (h, l), taille 0. */
void fa_entree(int w, char *n, mot16 h, mot16 l) {
    int i;
    for (i = 0; i < 16; i++) sdb[w + i] = 0;
    sdb[w + 5] = 0x10;
    fa_nommer(sdb + w, n);
    sdb[w + 8] = sdb[w + 9] = sdb[w + 12] = 0x835D;
    sdb[w + 10] = fa_sw(h);
    sdb[w + 13] = fa_sw(l);
}

/* Met à zéro le cluster (al_h, al_l) qui vient d'être pris ; d = 1 : son 1er secteur commence par « . » (lui-même) et
   « .. » ((fz_h, fz_l) : son parent, 0 pour la racine). Rend 0, ou −8 après avoir rendu le cluster (s'il se peut). */
mot16 fz_h, fz_l;
int fa_zero(int d) {
    int i, j, e;
    e = 0;
    for (i = 0; i < 1 << spcd; i++) {
        for (j = 0; j < SD_SECT; j++) sdb[j] = 0;
        if (!i && d) {
            fa_entree(0, fa_pt + 1, al_h, al_l);
            fa_entree(16, fa_pt, fz_h, fz_l);
        }
        secteur(al_h, al_l, i);
        if (!sd_ecrit(sch, scl)) e = -8;
    }
    if (e) fat_ecrit(al_h, al_l, 0, 0);
    return e;
}

/* ---- le parcours d'un dossier, entrée par entrée ---- */
mot16 pa_ch, pa_cl;                /* le cluster courant (au bout : le dernier) */
int pa_sec, pa_ent, pa_n;          /* le secteur dans le cluster, l'entrée (0 à 15), les secteurs passés */

void pa_debut(mot16 ch, mot16 cl) {
    pa_ch = ch; pa_cl = cl;
    pa_sec = pa_ent = pa_n = 0;
}

/* Lit le secteur de l'entrée courante ; rend son octet dans sdb ((sch, scl) : le secteur), −1 si la carte ne se lit pas. */
int pa_lit(void) { return lit_cluster(pa_ch, pa_cl, pa_sec) ? pa_ent << 5 : -1; }

/* Passe à l'entrée suivante : 1, 0 au bout de la chaîne, −1 si la carte ne se lit pas ou si la chaîne est abîmée. */
int pa_suivante(void) {
    int r;
    if (++pa_ent < 16) return 1;
    pa_ent = 0;
    if (++pa_n == 4096) return -1; /* 65 536 entrées au plus dans un dossier : la chaîne boucle */
    if (++pa_sec < 1 << spcd) return 1;
    pa_sec = 0;
    r = fat_suivant(pa_ch, pa_cl);
    if (r > 0) { pa_ch = nx_h; pa_cl = nx_l; }
    return r;
}

/* ---- chercher un nom ---- */
mot16 tr_h, tr_l;                  /* l'entrée trouvée : son secteur, son octet dans le secteur, son attribut */
int tr_k, tr_a;
mot16 li_h, li_l;                  /* la première place libre sûre : 0xE5 qui ne suit pas un nom long, ou la fin */
int li_k;                          /* −1 : aucune */
int nlibres;                       /* places libres comme fs_slot du moniteur les voit (0x00 ou 0xE5) */
mot16 ln_h[3], ln_l[3];            /* les noms longs juste devant l'entrée trouvée : un secteur et un octet de départ */
int ln_k[3], ln_n;                 /* par secteur touché (ln_n > 3 : suite trop longue, on n'y touche pas) */
int fa_masque = 8;                 /* attributs des entrées que le nom ne désigne pas : 8 (volume), ou 0x0E (comme le moniteur) */

/* Cherche le nom n (11 octets) dans le dossier (ch, cl), jusqu'à la marque de fin. n = 0 : compte les places libres
   jusqu'au bout de la chaîne. Rend 1 (trouvé : tr_…, ln_…), 0 (absent ; (pa_ch, pa_cl) : le dernier cluster si la
   chaîne est finie sans marque de fin), ou −8. */
int fa_cherche(mot16 ch, mot16 cl, char *n) {
    int k, c, a, i, r, suite;
    pa_debut(ch, cl);
    li_k = -1;
    nlibres = suite = 0;
    while (1) {
        k = pa_lit();
        if (k < 0) return -8;
        c = octet(k);
        a = octet(k + 11);
        if (!c || c == 0xE5) {
            nlibres++;
            if (li_k < 0 && (!c || !suite)) { li_h = sch; li_l = scl; li_k = k; }
            if (!c && n) return 0;
            suite = 0;
        } else if (a == 0x0F) {    /* un morceau de nom long */
            if (!suite) ln_n = 0;
            if (!suite || !k) {
                if (ln_n < 3) { ln_h[ln_n] = sch; ln_l[ln_n] = scl; ln_k[ln_n] = k; }
                ln_n++;
            }
            suite = 1;
        } else {
            if (n && !(a & fa_masque)) {
                for (i = 0; i < 11 && octet(k + i) == (n[i] & 255); i++) ;
                if (i == 11) {
                    tr_h = sch; tr_l = scl; tr_k = k; tr_a = a;
                    if (!suite) ln_n = 0;
                    return 1;
                }
            }
            suite = 0;
        }
        r = pa_suivante();
        if (r <= 0) return r ? -8 : 0;
    }
}

/* Le premier cluster de l'entrée trouvée (tr_k, dans sdb). */
mot16 fp_h, fp_l;
void fa_premier(void) {
    fp_h = le16(tr_k + 20) & 0x0FFF;
    fp_l = le16(tr_k + 26);
}

/* Suit fa_ab depuis la racine : (rs_h, rs_l) reçoit le dossier de son dernier nom, et ce nom est dans fa_n83 et fa_nm ;
   tout = 1 : le dernier nom aussi doit être un dossier, et (rs_h, rs_l) est ce dossier. Rend 1 (rs : la racine, ou le
   dossier du chemin si tout = 1), 0 (rs : le dossier du dernier nom), ou −1 (un nom manque), −3 (ce n'est pas un
   dossier), −8. */
mot16 rs_h, rs_l;
int fa_descend(int tout) {
    int i, e;
    rs_h = rach; rs_l = racl;
    if (!fa_nb) return 1;
    i = 0;
    while (1) {                    /* fa_ab[i] = "/" */
        fa_nom83(fa_ab + ++i);
        while (fa_ab[i] && fa_ab[i] != '/') i++;
        if (!fa_ab[i] && !tout) return 0;
        e = fa_cherche(rs_h, rs_l, fa_n83);
        if (e <= 0) return e ? e : -1;
        if (!(tr_a & 0x10)) return -3;
        fa_premier();
        if (!fa_valide(fp_h, fp_l)) return -8;
        rs_h = fp_h; rs_l = fp_l;
        if (!fa_ab[i]) return 1;
    }
}

/* Le dossier désigné par s : (rs_h, rs_l), et sa forme propre dans fa_ab ; m comme fa_prepare. Rend 0 ou un code. */
int fa_dossier(char *s, int m) {
    int e;
    e = fa_chemin(s, 1);
    if (!e) e = fa_prepare(m);
    if (!e) e = fa_descend(1);
    return e < 0 ? e : 0;
}

/* 1 si le dossier fa_ab est le dossier courant d'un programme vivant (pas fini), ou l'un de ses parents (§6.3). */
int fa_occupe(void) {
    int p;
    for (p = 0; p < NPLACE; p++)
        if (etat[p] != LIBRE && etat[p] != FINI) {
            fa_cwd(p, fa_cw);
            if (fa_dans(fa_ab, fa_cw)) return 1;
        }
    return 0;
}

/* L'entrée gardée par fa_garde : son secteur, son octet, son attribut ; ses noms longs : un secteur et un octet de
   départ par secteur touché. */
mot16 fd_h, fd_l, fd_lh[3], fd_ll[3];
int fd_k, fd_a, fd_lk[3], fd_n;

/* Efface (0xE5), dans sdb qui contient le secteur (h, l), ceux des noms longs notés qui y sont. */
void fa_ln_ici(mot16 h, mot16 l) {
    int i, k;
    if (fd_n > 3) return;
    for (i = 0; i < fd_n; i++)
        if (fd_lh[i] == h && fd_ll[i] == l)
            for (k = fd_lk[i]; k < 512 && octet(k + 11) == 0x0F && octet(k) && octet(k) != 0xE5; k += 32) pose(k, 0xE5);
}

/* Efface les noms longs notés, secteur par secteur ; sauf = 1 : pas ceux du secteur de l'entrée (fa_change les y
   efface, dans la même écriture que l'entrée). Rend 0 ou −8. */
int fa_efface_ln(int sauf) {
    int i;
    if (fd_n > 3) return 0;
    for (i = 0; i < fd_n; i++) {
        if (sauf && fd_lh[i] == fd_h && fd_ll[i] == fd_l) continue;
        if (!sd_lit(fd_lh[i], fd_ll[i])) return -8;
        fa_ln_ici(fd_lh[i], fd_ll[i]);
        if (!sd_ecrit(fd_lh[i], fd_ll[i])) return -8;
    }
    return 0;
}

/* Garde l'entrée trouvée (sa place, ses noms longs, ses 32 octets) avant de chercher autre chose. */
void fa_garde(void) {
    int i;
    fd_h = tr_h; fd_l = tr_l; fd_k = tr_k; fd_a = tr_a; fd_n = ln_n;
    for (i = 0; i < 3; i++) { fd_lh[i] = ln_h[i]; fd_ll[i] = ln_l[i]; fd_lk[i] = ln_k[i]; }
    for (i = 0; i < 16; i++) fa_e[i] = sdb[(tr_k >> 1) + i];
}

/* L'entrée gardée effacée (n = 0) ou renommée en n (11 octets ; l'octet 12, minuscules à la Windows, remis à 0), avec
   ses noms longs du même secteur dans la même écriture ; puis ceux d'un secteur d'avant, s'il y en a. Une panne entre
   les deux laisse au pire un nom long orphelin, jamais deux entrées pour un même fichier. */
int fa_change(char *n) {
    int i;
    if (!sd_lit(fd_h, fd_l)) return -8;
    if (n) {
        for (i = 0; i < 11; i++) pose(fd_k + i, n[i]);
        pose(fd_k + 12, 0);
    } else pose(fd_k, 0xE5);
    fa_ln_ici(fd_h, fd_l);
    if (!sd_ecrit(fd_h, fd_l)) return -8;
    return fa_efface_ln(1);
}

/* Ajoute un cluster vide au bout du dossier dont (pa_ch, pa_cl) est le dernier cluster : il est pris, mis à zéro,
   puis chaîné ; sa 1re entrée devient la place libre (li_…). Rend 0 ou un code. */
int fa_agrandit(void) {
    mot16 dh, dl;
    int e;
    dh = pa_ch; dl = pa_cl;
    e = fa_fsi();
    if (!e) e = fa_alloue();
    if (!e) e = fa_zero(0);        /* si la mise à zéro rate, le dossier n'a pas bougé et le cluster est rendu */
    if (e) return e;
    secteur(al_h, al_l, 0);
    li_h = sch; li_l = scl; li_k = 0;
    /* L'accroche : si elle rate à moitié (FAT 1 écrite, pas la FAT 2), le cluster reste pris ; au pire il est perdu,
       mais aucune chaîne ne mène à un cluster libre. */
    if (!fat_ecrit(dh, dl, al_h, al_l)) return -8;
    return 0;
}

/* ---- fichier_op(5) : abandonner l'écriture en cours (choix T22, version 0x0802) ----
   Le flux d'écriture du moniteur écrit en copie : l'op 8 garde l'ancienne chaîne (W_OCL) et l'entrée du dossier (W_DLBA,
   W_DOFF) ; chaque op 9 prend ses clusters un à un (alloc_one : marqué fin de chaîne, puis accroché au précédent par
   fat_set) et écrit les données ; seule l'op 10 (fw_ent) met la nouvelle chaîne (W_FC) dans l'entrée et libère
   l'ancienne. Quand une op 9 a raté (carte pleine : alloc_one ne prend rien), tous les clusters pris jusque-là forment
   une chaîne finie qui part de W_FC, et que personne d'autre ne connaît. Abandonner : X_WON = 0 (le flux est fermé) et
   cette chaîne est libérée, dans toutes les copies de la FAT ; l'entrée du dossier n'est pas touchée : l'ancien
   fichier reste tel quel (ou absent, s'il n'existait pas). Sans flux ouvert, rien n'est fait (0). */
int fa_abandonne(void) {
    int e;
    e = fa_prepare(1);
    if (e || !MRAM[X_WON]) return e;
    MRAM[X_WON] = 0;
    cn_att = 0;                    /* l'ancienne chaîne reste au fichier */
    e = fa_fsi();
    if (!e) e = fa_libere(MRAM[W_FC + 1] & 0x0FFF, MRAM[W_FC]);
    return e;
}

/* Le programme qui a ouvert le flux d'écriture (fichier_op(2)) : s'il s'arrête sans avoir fermé son fichier (fin sans
   fermer(), terminer(), kill), finit() (noyau.c) abandonne son écriture : sinon X_WON resterait à 1 et toute écriture
   du noyau rendrait −9 jusqu'au prochain départ, et la chaîne commencée serait perdue. */
int fa_wplace = -1;
void fa_fin(int p) {
    if (p != fa_wplace) return;
    fa_wplace = -1;
    if (MRAM[X_WON]) fa_abandonne();
}

/* Les ops 1 (le nom fa_nm) et op du moniteur, dans le dossier (rs_h, rs_l) : FS_ROOT y est mis le temps des deux
   opérations, puis remis sur la racine, même en cas d'erreur (§6.4). Les deux marques de cn_vu() sont remises. Rend un code du §2.4. */
int fa_moniteur(int op) {
    int e;
    MRAM[FS_ROOT] = rs_l;
    MRAM[FS_ROOT + 1] = rs_h;
    e = fa_code(fa_mon(1, fa_nm));
    if (!e) e = fa_code(fa_mon(op, 0));
    MRAM[FS_ROOT] = racl;
    MRAM[FS_ROOT + 1] = rach;
    MRAM[T2 + 1] = MRAM[FS_ATTR] = 0xFFFF;
    return e;
}

/* ---- 49 : ouvrir, créer, supprimer, décrire ; 5 : abandonner ---- */
int n_fichier_op(int op, char *chemin, int *t) {
    int e;
    if (op == 5) return fa_abandonne();
    if (op < 1 || op > 4) return -11;
    e = fa_chemin(chemin, 0);
    if (!e) e = fa_prepare(op == 4 ? 0 : op == 1 ? 1 : 2);
    if (!e) e = fa_descend(0);
    if (e < 0) return e;
    if (e) {                       /* la racine elle-même */
        if (op != 4) return -2;
        t[0] = t[1] = 0;
        t[2] = 0x10;
        return 0;
    }
    fa_masque = op & 1 ? 0x0E : 8; /* ouvrir et supprimer : l'entrée que le moniteur trouvera */
    e = fa_cherche(rs_h, rs_l, fa_n83);
    fa_masque = 8;
    if (e < 0) return e;
    if (e) {
        if (op == 4) {
            if (fa_dos && !(tr_a & 0x10)) return -3;
            t[0] = le16(tr_k + 30);
            t[1] = le16(tr_k + 28);
            t[2] = tr_a;
            return 0;
        }
        if (tr_a & 0x10) return -2;
        if (fa_dos) return -3;
        if (tr_a & 6) return -4;   /* créer : un fichier caché ou système ; le moniteur ne le voit pas, il en ferait un double */
        fa_garde();
        fp_h = fa_sw(fa_e[10]) & 0x0FFF;
        fp_l = fa_sw(fa_e[13]);
        if (op > 1 && film >= 0 && fp_h == film_h && fp_l == film_l) return -9;      /* la vidéo que l'on regarde (rapport 26) */
        if (op == 3 && cn_chaine(0, fp_h, fp_l)) cn_ok = 0;    /* le moniteur va la rendre */
    } else {
        if (op != 2) return -1;
        if (fa_dos) return -3;
        if (!nlibres) {            /* le dossier est plein : le moniteur ne l'agrandit pas */
            e = fa_agrandit();
            if (e) return e;
        }
    }
    e = fa_moniteur(op == 1 ? 6 : op == 2 ? 8 : 5);
    if (e) return e;
    if (op == 2) {
        fa_wplace = courante;
        cn_att = 1 + cn_chaine(CN_MOTS, MRAM[W_OCL + 1] & 0x0FFF, MRAM[W_OCL]);    /* l'op 10 la rendra */
        fa_libre();                /* la place du 1er cluster ; carte pleine : c'est l'écriture qui le dira, comme avant */
    }
    if (op == 3) {
        cn_vers(fp_h, fp_l);       /* la prochaine recherche partira de ce qui vient d'être rendu */
        e = fa_efface_ln(0);       /* le moniteur n'efface que l'entrée 8.3 : ses noms longs aussi */
    }
    return e;
}

/* ---- 60 : ecrire_carte (rapport 18) ----
   L'op 9 du moniteur, un cluster à la fois : avant chacun de ceux qui commencent un cluster, FS_HINT est mis sur un cluster libre.
   Sans flux ouvert, ou si le moniteur a une autre carte que le noyau, ou si la FAT ne se lit pas : l'op 9 telle quelle. */
int n_ecrire_carte(int *adr, int mode, int n) {
    unsigned m, k;
    int r, fin, impair;
    while (n && MRAM[X_WON] && fa_accord()) {
        m = ((256 << spcd) << 1) - 1;          /* octets par cluster, moins 1 (128 secteurs : 0xFFFF) */
        k = m - (MRAM[FS_LEN] & m);            /* octets jusqu'au bout du cluster, moins 1 */
        fin = n - 1 <= k;                      /* tout y tient */
        impair = !mode && !(k & 1);            /* il faudrait couper un mot en deux : le moniteur fait tout le reste */
        if (k == m || impair && !fin) {        /* un cluster de plus */
            r = fa_libre();
            if (r == -7) return E_FULLC;
            if (r) break;
        }
        if (fin || impair) break;
        k++;
        r = apific(9, adr, mode, k);
        if (r) return r;
        adr += mode ? k : k >> 1;
        n -= k;
    }
    return apific(9, adr, mode, n);
}

/* Ouvre en lecture (flux du moniteur) le programme nom, pour lancer() et outil() (§2.2) : un chemin s'il a un "/" ; sinon
   il est cherché dans le dossier courant de l'appelant, puis à la racine. c reçoit son nom 8.3 (« PONG.IRX »). Rend 1
   si le flux est ouvert. FS_ROOT revient à la racine. */
int fa_ouvre(char *nom, char *c) {
    int e;
    if (sortie || fa_chemin(nom, 0) || !fa_nb || fa_dos || fa_prepare(1)) return 0;   /* étape 2 de l'arrêt : on ne lance plus rien (rapport 11 §3) */
    e = fa_descend(0);
    if (!e) e = fa_moniteur(6);
    if (e && !fa_sl) {             /* un nom seul : puis à la racine */
        fa_nom83(fa_ch);
        rs_h = rach; rs_l = racl;
        e = fa_moniteur(6);
    }
    copie_nom(c, fa_nm, NOMFIC);
    return !e;
}

/* ---- 50 : lister ---- */
int ls_n = -1, ls_bout;            /* le dernier n rendu ; 0 on continue, 1 fin, −8 erreur */
mot16 ls_dh, ls_dl, ls_ch, ls_cl;  /* le dossier listé ; le curseur (copie de pa_…) */
int ls_sec, ls_ent, ls_pn;

void ls_garde(void) { ls_ch = pa_ch; ls_cl = pa_cl; ls_sec = pa_sec; ls_ent = pa_ent; ls_pn = pa_n; }
void ls_reprend(void) { pa_ch = ls_ch; pa_cl = ls_cl; pa_sec = ls_sec; pa_ent = ls_ent; pa_n = ls_pn; }

/* L'entrée suivante à montrer (pas effacée, pas un nom long ni un volume, ni « . » ni « .. ») : rend 1 (dans nom et t
   si nom ≠ 0, et son premier cluster dans fp_h, fp_l), 0 à la fin, −8. */
int ls_entree(char *nom, int *t) {
    int k, c, a, r, v;
    while (!ls_bout) {
        k = pa_lit();
        if (k < 0) return -8;
        c = octet(k);
        if (!c) { ls_bout = 1; break; }
        a = octet(k + 11);
        v = c != 0xE5 && a != 0x0F && !(a & 8) && c != '.';
        if (v && nom) {            /* comme entree() de sd.c */
            nom_entree(k, nom);
            t[0] = le16(k + 30);
            t[1] = le16(k + 28);
            t[2] = a;
            tr_k = k;
            fa_premier();
        }
        r = pa_suivante();
        if (r <= 0) ls_bout = r ? -8 : 1;
        if (v) return 1;
    }
    return ls_bout < 0 ? -8 : 0;
}

int n_lister(char *chemin, int n, char *nom, int *t) {
    int r, e;
    e = fa_dossier(chemin, 0);
    if (e) return e;
    if (n < 0) return 0;
    if (n && n == ls_n + 1 && rs_h == ls_dh && rs_l == ls_dl) {   /* on reprend où l'appel d'avant s'est arrêté */
        ls_reprend();
    } else {
        pa_debut(rs_h, rs_l);
        ls_bout = 0;
        ls_dh = rs_h; ls_dl = rs_l;
        for (r = 0; r < n; r++) {
            e = ls_entree(0, 0);
            if (e <= 0) { ls_n = -1; return e; }
        }
    }
    e = ls_entree(nom, t);
    ls_n = e > 0 ? n : -1;
    ls_garde();
    return e;
}

/* ---- 51 : renommer ----
   de : un fichier ou un dossier ; vers : un nom libre (de y est renommé, ou déplacé si son dossier est un autre), ou un
   dossier qui existe (de y va sous son nom). Un dossier déplacé reçoit le nouveau cluster de son « .. ». Refusé : la
   racine, ou un dossier dans lui-même (−10) ; le dossier courant d'un programme vivant ou l'un de ses parents (−9). */
int n_renommer(char *de, char *vers) {
    int r, e, i;
    mot16 dh, dl;
    e = fa_chemin(de, 0);
    if (e) return e;
    if (!fa_nb) return -10;        /* renommer la racine */
    e = fa_chemin(vers, 0);
    if (!e) e = fa_prepare(2);
    if (e) return e;
    fa_chemin(de, 0);
    for (i = 0; (fa_ab2[i] = fa_ab[i]); i++) ;
    r = fa_dos;
    e = fa_descend(0);
    if (e < 0) return e;
    for (i = 0; i < 11; i++) fa_de[i] = fa_n83[i];
    dh = rs_h; dl = rs_l;          /* le dossier de « de » */
    e = fa_cherche(dh, dl, fa_de);
    if (e <= 0) return e ? e : -1;
    if (r && !(tr_a & 0x10)) return -3;
    fa_garde();
    if (fd_a & 0x10) {
        if (fa_occupe()) return -9;
        fa_chemin(vers, 0);
        if (fa_dans(fa_ab2, fa_ab)) return -10;   /* un dossier dans lui-même */
    } else fa_chemin(vers, 0);
    r = fa_descend(0);
    if (r < 0) return r;
    if (!r) {
        e = fa_cherche(rs_h, rs_l, fa_n83);
        if (e < 0) return e;
        if (e) {                   /* vers existe */
            if (tr_h == fd_h && tr_l == fd_l && tr_k == fd_k) return 0;   /* lui-même */
            if (!(tr_a & 0x10)) return -4;   /* un fichier de ce nom existe déjà */
            fa_premier();          /* vers est un dossier : de y va, sous son nom */
            if (!fa_valide(fp_h, fp_l)) return -8;
            rs_h = fp_h; rs_l = fp_l;
            r = 1;
        } else if (fa_dos) return -3;
    }
    if (r) {                       /* dans le dossier (rs_h, rs_l), sous son nom */
        if (rs_h == dh && rs_l == dl) return 0;   /* il y est déjà */
        for (i = 0; i < 11; i++) fa_n83[i] = fa_de[i];
        e = fa_cherche(rs_h, rs_l, fa_n83);
        if (e) return e < 0 ? e : -4;
    } else if (rs_h == dh && rs_l == dl) return fa_change(fa_n83);   /* même dossier : renommé sur place ; ni cluster
                                                                         pris ni rendu : FSInfo reste juste */
    /* vers un autre dossier (rs_h, rs_l), sous le nom fa_n83 ; fa_cherche vient d'y noter la place libre */
    fa_nommer(fa_e, fa_n83);
    if (li_k < 0) {                /* le dossier est plein : un cluster de plus (fa_agrandit s'occupe de FSInfo) */
        e = fa_agrandit();
        if (e) return e;
    }
    if (!sd_lit(li_h, li_l)) return -8;     /* 1. l'entrée à sa nouvelle place */
    for (i = 0; i < 16; i++) sdb[(li_k >> 1) + i] = fa_e[i];
    if (!sd_ecrit(li_h, li_l)) return -8;
    if (fd_a & 0x10) {              /* 2. un dossier déplacé : son « .. » */
        fp_h = fa_sw(fa_e[10]) & 0x0FFF;
        fp_l = fa_sw(fa_e[13]);
        if (rs_h == rach && rs_l == racl) rs_h = rs_l = 0;  /* « .. » de la racine : 0 */
        if (fa_valide(fp_h, fp_l) && lit_cluster(fp_h, fp_l, 0) && sdb[16] == 0x2E2E && sdb[17] == 0x2020) {
            sdb[26] = fa_sw(rs_h);
            sdb[29] = fa_sw(rs_l);
            if (!sd_ecrit(sch, scl)) return -8;
        }
    }
    return fa_change(0);       /* 3. l'ancienne entrée et ses noms longs effacées */
}

/* ---- 52 : place_carte ---- */
int pl_place = -2;                 /* la place qui compte (−2 : aucun compte en cours) */
unsigned pl_t;                     /* l'heure de son dernier appel */
mot16 pl_ih, pl_il, pl_fh, pl_fl;  /* le prochain secteur de la FAT (depuis son début), les clusters libres comptés */

void fa_ko(int *t, mot16 h, mot16 l) {        /* clusters → Ko */
    int i;
    if (!spcd) { l = l >> 1 | h << 15; h >>= 1; }
    for (i = 1; i < spcd; i++) { h = h << 1 | l >> 15; l <<= 1; }
    t[0] = h;
    t[1] = l;
}

int n_place_carte(int *t) {
    int e, i, j, n;
    mot16 h, l, fh, fl;
    e = fa_prepare(0);
    if (e) return e;
    if (pl_place != courante || (unsigned)(temps() - pl_t) > 2000) {   /* un nouveau compte */
        pl_ih = pl_il = pl_fh = pl_fl = 0;
        pl_place = courante;
        mo_t = temps();            /* la montre, au bout de 300 ms ; elle reste d'un appel à l'autre (tours() l'enlève au besoin) */
    }
    pl_t = temps();
    h = mxh; l = mxl;              /* secteurs de FAT à lire : (clusters + 127) / 128 */
    ajoute32(&h, &l, 0, 127);
    fl = l >> 7 | h << 9;
    fh = h >> 7;
    for (i = 0; i < 256 && fa_inf(pl_ih, pl_il, fh, fl); i++) {
        h = pl_ih; l = pl_il;
        ajoute32(&h, &l, fath, fatl);
        if (!sd_lit(h, l)) { pl_place = -2; cn_ok = 0; mo_fin(); return -8; }
        mo_tic();
        ajoute32(&pl_ih, &pl_il, 0, 1);
        n = pl_ih == fh && pl_il == fl && mxl & 127 ? mxl & 127 : 128;   /* le dernier secteur : en partie */
        for (j = !pl_ih && pl_il == 1 ? 2 : 0; j < n; j++)               /* les clusters 0 et 1 ne comptent pas */
            if (!sdb[2 * j] && !(sdb[2 * j + 1] & 0xFF0F)) ajoute32(&pl_fh, &pl_fl, 0, 1);
    }
    fa_ko(t, pl_fh, pl_fl);
    h = mxh; l = mxl;
    ajoute32(&h, &l, 0xFFFF, 0xFFFE);      /* clusters 2 à max - 1 */
    fa_ko(t + 2, h, l);
    t[4] = 1 << spcd;
    if (fa_inf(pl_ih, pl_il, fh, fl)) return 1;
    mo_fin();
    pl_place = -2;                 /* fini : l'appel suivant recommence */
    return 0;
}

/* ---- 53 à 56 : les dossiers (lot 4A, §6) ---- */

/* 53 : le dossier courant de l'appelant devient chemin (sa forme propre, 63 caractères au plus). */
int n_changer_dossier(char *chemin) {
    int e, n;
    e = fa_dossier(chemin, 0);
    if (e) return e;
    for (n = 0; fa_ab[n]; n++) ;
    if (n > 63) return -6;
    if (courante >= 0) bk_ecrit(B_ARGS, 128 * courante + 64, fa_ab, n + 1);
    return 0;
}

/* 54 : mon dossier courant, « / » ou « /A/B » (max − 1 caractères au plus, puis 0) ; rend la longueur écrite. */
int n_dossier_courant(char *d, int max) {
    int n;
    fa_cwd(courante, fa_cw);
    if (!fa_cw[0]) {
        fa_cw[0] = '/';
        fa_cw[1] = 0;
    }
    for (n = 0; n < max - 1 && fa_cw[n]; n++) d[n] = fa_cw[n];
    if (max > 0) d[n] = 0;
    return n;
}

/* 55 : un dossier neuf : un cluster pris et mis à zéro, avec « . » et « .. », puis son entrée dans le parent (agrandi
   s'il est plein). */
int n_creer_dossier(char *chemin) {
    int e;
    e = fa_chemin(chemin, 1);
    if (!e) e = fa_prepare(2);
    if (!e) e = fa_descend(0);
    if (e) return e < 0 ? e : -4;  /* « / » existe déjà */
    e = fa_cherche(rs_h, rs_l, fa_n83);
    if (e) return e < 0 ? e : -4;
    e = fa_fsi();
    if (!e && li_k < 0) e = fa_agrandit();
    if (!e) e = fa_alloue();
    if (e) return e;
    fz_h = rs_h; fz_l = rs_l;
    if (rs_h == rach && rs_l == racl) fz_h = fz_l = 0;   /* « .. » de la racine : 0 */
    e = fa_zero(1);
    if (e) return e;
    if (!sd_lit(li_h, li_l)) return -8;
    fa_entree(li_k >> 1, fa_n83, al_h, al_l);
    return sd_ecrit(li_h, li_l) ? 0 : -8;
}

/* 56 : enlève un dossier vide (rien que « . », « .. », des entrées effacées, des noms longs, un nom de volume) : son
   entrée d'abord, puis sa chaîne. */
int n_enlever_dossier(char *chemin) {
    int e;
    e = fa_chemin(chemin, 1);
    if (!e) e = fa_prepare(2);
    if (!e) e = fa_descend(0);
    if (e) return e < 0 ? e : -10; /* « / » */
    e = fa_cherche(rs_h, rs_l, fa_n83);
    if (e <= 0) return e ? e : -1;
    if (!(tr_a & 0x10)) return -3;
    fa_premier();
    fa_garde();
    if (fa_occupe()) return -9;
    if (!fa_valide(fp_h, fp_l)) return -8;
    pa_debut(fp_h, fp_l);
    ls_bout = 0;
    ls_n = -1;                     /* le curseur de lister() ne vaut plus */
    e = ls_entree(0, 0);
    if (e) return e < 0 ? e : -5;
    e = fa_fsi();
    if (!e) e = fa_change(0);
    if (!e) e = fa_libere(fp_h, fp_l);
    return e;
}
