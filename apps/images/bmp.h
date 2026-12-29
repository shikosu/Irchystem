/* bmp.h : les variables de bmp.c. À part, pour un programme à deux banques de code (rapport 16) : la banque qui les crée laisse
   BM_G vide, l'autre le met à extern. */
#ifndef BM_G
#define BM_G
#endif
enum { BM_MAX = 1280 };
enum { BM_OK = 0, BM_INTROUVABLE, BM_INCONNU, BM_COUPE, BM_GRAND, BM_CARTE, BM_PLEINE, BM_ECRITURE, BM_PASBMP };

BM_G int bm_l, bm_h, bm_bpp;            /* de l'image ouverte */
BM_G int bm_haut_en_bas;                /* 1 : la première ligne du fichier est celle du haut */
BM_G int bm_rang;                       /* lignes déjà rendues par bm_ligne() */
BM_G int bm_mots;                       /* mots d'une ligne du fichier */
BM_G int bm_format;                     /* 1, 4, 8, 24, 32, 565, 555 ; 33 : 32 bits en ordre inhabituel */
BM_G int bm_pos[3];                     /* format 33 : place (0 à 3) de R, V, B dans les 4 octets */
BM_G int bm_pix[BM_MAX + 2];
BM_G int bm_brut[BM_MAX * 2 + 4];       /* les mots d'une ligne : octet du fichier d'abord en poids fort */
BM_G int bm_pal[256];
BM_G unsigned bm_sec[256], bm_fat[256];
BM_G int bm_i;                          /* prochain octet dans bm_sec (512 : il faut le suivant) */
BM_G int bm_faute;
BM_G unsigned bm_clh, bm_cll;           /* cluster en cours */
BM_G int bm_cls;                        /* prochain secteur dans ce cluster */
BM_G unsigned bm_fah, bm_fal;           /* secteur de FAT présent dans bm_fat */
BM_G int bm_fok;

