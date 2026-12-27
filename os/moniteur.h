/* moniteur.h : la RAM du moniteur dont le noyau dépend (rapport 08 §6.4, voie N). Recopié de outils/fs_fragment.asm
   et de outils/monitor_ext.asm d'IM-1-irchystem (les .equ de monitor_uart.asm) : mêmes noms, mêmes adresses. Si le
   moniteur change, ces adresses doivent changer avec lui (le banc S81 les compare).

   Les nombres de 32 bits du moniteur sont rangés (poids faible, poids fort) : FS_HINT est le mot bas, FS_HINT + 1 le haut.
   Le noyau lit et écrit ces mots par MRAM[adresse]. Il n'écrit jamais dans SECBUF (0x7C00) ; dans FATBUF (0x7D00),
   seulement un secteur de FAT entier qu'il vient de lire, avec son numéro dans FC_LBA (fa_libre, fat.c). */
#ifndef MONITEUR_H
#define MONITEUR_H

#define X_RON    0x7E80                /* 1 = flux de lecture ouvert (monitor_ext.asm) */
#define X_WON    0x7E87                /* 1 = flux d'écriture ouvert : le noyau n'écrit rien (−9) */
#define SD_OK    0x0F04                /* 1 = carte initialisée (sd_fragment.asm) */
#define FS_OK    0x7EA0                /* 1 = carte montée */
#define FS_SH    0x7EA1                /* log2 (secteurs par cluster) */
#define FS_FAT   0x7EA3                /* (2) 1er secteur de la FAT 1 */
#define FS_FSZ   0x7EA5                /* (2) secteurs par FAT */
#define FS_DAT   0x7EA7                /* (2) 1er secteur des données (cluster 2) */
#define FS_ROOT  0x7EA9                /* (2) 1er cluster du dossier où travaillent les opérations 1 à 8 */
#define FS_NFAT  0x7EAB                /* nombre de FAT */
#define FS_MAXCL 0x7EAC                /* (2) 1er numéro de cluster qui n'existe pas */
#define FS_FSI   0x7EAE                /* (2) secteur FSInfo (0 = aucun) */
#define FS_DIRTY 0x7EB0                /* 1 = FSInfo déjà mis à « inconnu » depuis le montage */
#define FS_HINT  0x7EB1                /* (2) où chercher un cluster libre */
#define FATBUF   0x7D00                /* (256) le secteur de FAT du moniteur */
#define FC_LBA   0x7EB3                /* (2) secteur de FAT présent dans FATBUF (0xFFFFFFFF = aucun) */
#define T2       0x7EBD                /* (2) écrit par chain_free seul : le moniteur a rendu une chaîne (fat.c, cn_vu) */
#define FS_ATTR  0x7ECA                /* attributs du fichier trouvé : écrit par fs_find seul (cn_vu) */
#define W_OCL    0x7ED4                /* (2) l'ancienne chaîne du fichier que l'on remplace : rendue par l'op 10 */
#define FS_LEN   0x7ED8                /* (2) octets écrits dans le flux d'écriture */
#define W_FC     0x7ED6                /* (2) 1er cluster de la chaîne que le flux d'écriture est en train d'écrire (op 9) ;
                                          0 tant que rien n'est écrit. Lu par « abandonner » (fichier_op(5), rapport 08 T22) */

/* codes d'erreur de l'API 0x15 */
#define E_NOTF   0x1002
#define E_NAME   0x1003
#define E_FULLD  0x1004
#define E_FULLC  0x1005
#define E_ISDIR  0x1008

#ifdef IM1
#define MRAM ((unsigned *)0)           /* MRAM[FS_OK] : le mot 0x7EA0 */
int apific(int op, int *adr, int mode, int n);   /* lib/libc.s : l'API fichiers 0x15 du moniteur */
#else
unsigned short mram_mac[0x7F00];       /* sur le Mac : la RAM du moniteur du banc (lot 1B) */
#define MRAM mram_mac
int (*op9_mac)(int *adr, int mode, int n);     /* l'op 9 du moniteur du banc (tests/noyau/mac_carte.c) */
int apific(int op, int *adr, int mode, int n) { return op == 9 && op9_mac ? op9_mac(adr, mode, n) : 0x1001; }
#endif
#endif
