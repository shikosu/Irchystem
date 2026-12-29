/* video.c : VIDEO.IRX, un film IMV3, IMV2 ou IMV1 dans une fenêtre, avec le son (rapports 26 §4 et 39). « video NOM.IMV & », ou un clic dans « Médias ».

   À chaque image de l'écran :
     microSD --remplit()--> l'anneau (les 14 banques de la place, 448 secteurs)
     l'anneau --eclaire()--> la file de son ; elle note où commence chaque image, et à quel mot de son elle est due
     l'anneau --decode()--> l'image de travail --agrandit()--> la zone utile --montrer()--> le bureau
   Rien ne reste ouvert sur la microSD d'un tour à l'autre. L'horloge est le nombre de mots de son joués : après un programme qui a
   gardé la main trop longtemps, le son et l'image reprennent d'eux-mêmes au même endroit.

   Mémoire de la carte graphique : cacher(f, 1). Dans l'image cachée, à partir d'une page de 4 096 mots : 2 images de travail de
   512 x 184 (23 pages chacune), puis une rangée de 5 tuiles de 64 x 64. L'image k se dessine sur une copie de l'image k - 1.
   Le format est décrit dans outils/mkfilm.py d'IM-1, la méthode vient de son exemples/film.asm.

   IMV1 (outils/mkimv.py, rapport 26 §4.6) : des jetons (saute, copie, remplit) sur des mots de 4 pixels à palette, ou de 16 pixels à deux
   couleurs. L'image de travail a 256 pixels par ligne : les mots s'y écrivent à la suite, et « saute » y laisse les pixels en place. En
   couleur par case, un mot ne suffit pas à connaître ses pixels : l'image et ses couleurs restent dans la dernière banque de l'anneau.

   IMV3 (outils/mkimv3.py, rapport 39 §7) : 640 x 360, dessiné tout droit dans la surface de la fenêtre (le noyau ne la compose que quand on
   rend la main). Dans les images cachées (cacher(f, 2)) : une copie de l'image d'avant, source des copies et du décalage, puis l'atelier.
   Le processeur y écrit les blocs dessinés (64 mots de suite par bloc, puis un BLIT de 8 de large) et, en demi-définition, des bandes de
   8 macroblocs qui servent de texture (64 x 8), agrandies 2 fois par des triangles. */
#include "irx.h"
#include "im1.h"

enum { L = 640, H = 360, NSEC = 448, PLEIN = 336, NQ = 16, PAGES = 23 };
enum { CHARGE = 0, JOUE, FINI, ERREUR };

#define FS_SH  (*(unsigned *)0x7EA1)      /* la géométrie de la carte, chez le moniteur (comme apps/medias.c) */
#define FS_FAT ((unsigned *)0x7EA3)
#define FS_DAT ((unsigned *)0x7EA7)
#define FS_CL  ((unsigned *)0x7EC8)

struct pos { unsigned s; int r; unsigned o; };   /* un mot du fichier : secteur (compte sans fin), sa place dans l'anneau, mot */

int f = -1, mode, pause, cachee;
char nom[64], tl[80], sortie[164];
unsigned nimg;                     /* images du film */
int fps, avec_son;

/* ---- le fichier et l'anneau ---- */
int bq[14];                        /* les banques de l'anneau */
unsigned ts;                       /* secteurs lus depuis le début du film */
int nsec = NSEC;                   /* secteurs de l'anneau : une banque de moins en couleur par case */
int tr, fini_lu;                   /* place du prochain secteur dans l'anneau ; 1 : tout le fichier est lu */
unsigned resth, restl;             /* secteurs du fichier pas encore lus */
int enmoins;                       /* mots du dernier secteur qui sont après la fin du fichier (un IMV1 ne finit pas sur un secteur) */
unsigned clh, cll, cl0h, cl0l;     /* cluster en cours, premier cluster */
int cls;                           /* prochain secteur dans ce cluster */
unsigned fat[256], fah, fal, sec[256];
int fok, sd_faute;

/* ---- l'éclaireur et le décodeur ---- */
struct pos ep, ip[NQ];             /* l'éclaireur ; où commencent les blocs de chaque image */
unsigned du[NQ];                   /* le moment où elle est due (mots de son, ou ms sans son) */
int eph;                           /* 0 : nombre de mots de son, 1 : le son, 2 à 6 : les cinq groupes */
unsigned en, ek, dk;               /* mots de son qui restent ; images éclairées, images décodées */
unsigned hist[2050];                /* les derniers mots donnés à la file : FILM.IMX la vide, on les rendra */
unsigned pousse, tms, acc;         /* mots donnés à la file ; sans son : temps joué, et le reste de 1000 / fps */
int mauvais;                       /* un nombre impossible dans le fichier */
int tard;                          /* tours pendant lesquels on ralentit encore les autres après un retard */
int attend_im;                     /* 1 : la file s'est vidée pendant un blocage ; le son attend que l'image l'ait rattrapé */
int vide;                          /* tours depuis que la file est vide, à la fin du film */
int prio = -2;

/* ---- IMV1 ---- */
int v1, fl;                        /* 1 : IMV1 ; le mot 9 de son en-tête */
int np;                            /* suites de jetons par image */
unsigned *J;                       /* la table jtab, dans la banque du code : elle reste visible quand l'anneau est en 0xA000 */
enum { JN = 16, JPAS, JRESTE, JDST, JSH, JMOI, JANNEAU, JETAT, JR6, JFIN, JSAUT, JPAGE = 28 };
enum { ATTR = 0xAC00 };            /* dans la banque d'état : l'image, 384 mots de couleurs, puis 384 marques « à redessiner » */

/* ---- IMV3 ---- */
int v3;
int coupe;                         /* 1 : l'éclaireur a trouvé un enregistrement faux ; on montre tout ce qui le précède, puis (erreur) */
enum { NSLOT = 256, NBANDE = 32, PREF = 57, FILE3 = 64 };       /* pages de la copie ; mots réservés d'un coup dans la file */
unsigned prf, atl;                 /* pages de la copie de l'image d'avant, et de l'atelier (4 pages de blocs, puis 4 de bandes) */
unsigned *V;                       /* vsec */
int bande, mb0, nmb, res;          /* prochaines places de l'atelier ; la bande en cours (1er macrobloc, nombre) ; mots réservés */
int sans_plein;                    /* images pendant lesquelles le titre dit que F ne fait rien */
unsigned reste;                    /* mots de l'image pas encore lus */
unsigned quadr[38];                /* les deux triangles d'une bande */
struct pos p3;

/* ---- la carte graphique ---- */
unsigned sh, sl, pb;               /* la zone utile ; première page des images de travail */
int w;                             /* l'image de travail où va la prochaine image */
int apres;                         /* mots envoyés depuis la dernière copie de travail */
unsigned quads[3][205];
unsigned tmp[2], bout[66];
unsigned *bsrc;
int bbk, moi;

/* ---- les boucles en assembleur. src est dans la fenêtre 0xA000, vue par la banque bk : ni la pile ni les variables ne sont là pendant
   ce temps. La banque du programme se retrouve à partir de n'importe laquelle des siennes : (bk & ~15) + 1. ---- */
void sd_vers(unsigned *d, int bk);                          /* un secteur de la microSD */
void son_vers(unsigned *src, int n, int bk);                /* n mots vers la file de son */
void lit2(unsigned *src, unsigned *d, int bk);              /* deux mots, vers une variable */
void brut(unsigned *src, unsigned *d, int bk);              /* 64 pixels ; d : 1re ligne du bloc, en 0xE000 */
void deux(unsigned *src, unsigned *d, int bk);              /* c0, c1, 4 masques de deux lignes */
void quart(unsigned *src, unsigned *d, int bk);             /* c0, c1, un masque : 4 x 4 pixels */
void envoie(unsigned *t, int n);                            /* n mots à GFX_CMD */
asm(".func _sd_vers\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R2,0(R7)\n"
"        LI   R3,0xF050\n"
"        LI   R4,256\n"
"        ADD  R4,R4,R1\n"
"sdv1:   LW   R5,2(R3)\n"
"        TST  R5\n"
"        BNE  sdv1\n"
"        LW   R5,3(R3)\n"
"        SW   R5,0(R1)\n"
"        INC  R1\n"
"        CMP  R1,R4\n"
"        BNE  sdv1\n"
"rends:  LI   R7,0xF060\n"
"        LW   R3,0(R7)\n"
"        SRLI R3,R3,4\n"
"        SLLI R3,R3,4\n"
"        INC  R3\n"
"        SW   R3,0(R7)\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        LW   R7,2(R6)\n"
"        ADDI R6,R6,3\n"
"        RET\n"
".func _son_vers\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n"
"        LI   R4,0xF071\n"
"        ADD  R2,R2,R1\n"
"sov1:   LW   R5,0(R1)\n"
"        SW   R5,0(R4)\n"
"        INC  R1\n"
"        CMP  R1,R2\n"
"        BNE  sov1\n"
"        J    rends\n"
".func _lit2\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n"
"        LW   R4,0(R1)\n"
"        LW   R5,1(R1)\n"
"        SRLI R3,R3,4\n"
"        SLLI R3,R3,4\n"
"        INC  R3\n"
"        SW   R3,0(R7)\n"
"        SW   R4,0(R2)\n"
"        SW   R5,1(R2)\n"
"        J    rends\n");
asm(".func _brut\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n"
"        LI   R3,512\n"
"        LI   R4,0xF000\n"
"bru1:   LW   R5,0(R1)\n"
"        LW   R7,1(R1)\n"
"        SW   R5,0(R2)\n"
"        SW   R7,1(R2)\n"
"        LW   R5,2(R1)\n"
"        LW   R7,3(R1)\n"
"        SW   R5,2(R2)\n"
"        SW   R7,3(R2)\n"
"        LW   R5,4(R1)\n"
"        LW   R7,5(R1)\n"
"        SW   R5,4(R2)\n"
"        SW   R7,5(R2)\n"
"        LW   R5,6(R1)\n"
"        LW   R7,7(R1)\n"
"        SW   R5,6(R2)\n"
"        SW   R7,7(R2)\n"
"        ADDI R1,R1,8\n"
"        ADD  R2,R2,R3\n"
"        CMP  R2,R4\n"
"        BLTU bru1\n"
"        J    rends\n");
/* un pixel : le bit de tête du masque R3 choisit R4 (c0) ou R4 ^ R5 (c1) */
asm(".func _deux\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n"
"        LW   R4,0(R1)\n"
"        LW   R5,1(R1)\n"
"        XOR  R5,R5,R4\n"
"        ADDI R1,R1,2\n"
"deu1:   LW   R3,0(R1)\n"
"        INC  R1\n"
"deu2:\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,4(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,5(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,6(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,7(R2)\n        SLLI R3,R3,1\n"
"        LI   R7,512\n"
"        ADD  R2,R2,R7\n"
"        AND  R7,R2,R7\n"
"        TST  R7\n"
"        BNE  deu2\n"
"        LI   R7,0xF000\n"
"        CMP  R2,R7\n"
"        BLTU deu1\n"
"        J    rends\n"
".func _quart\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n"
"        LW   R4,0(R1)\n"
"        LW   R5,1(R1)\n"
"        XOR  R5,R5,R4\n"
"        LW   R3,2(R1)\n"
"qua1:\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n"
"        LI   R7,512\n"
"        ADD  R2,R2,R7\n"
"        LI   R7,0x0600\n"
"        AND  R7,R2,R7\n"
"        TST  R7\n"
"        BNE  qua1\n"
"        J    rends\n"
".func _envoie\n"
"        ADDI R6,R6,-1\n"
"        SW   R4,0(R6)\n"
"        LI   R3,0xF0A3\n"
"        ADD  R2,R2,R1\n"
"env1:   LW   R4,0(R1)\n"
"        SW   R4,0(R3)\n"
"        INC  R1\n"
"        CMP  R1,R2\n"
"        BNE  env1\n"
"        LW   R4,0(R6)\n"
"        INC  R6\n"
"        RET\n");

/* ---- les jetons des IMV1. jtab : les 16 couleurs, puis les variables JN à JPAGE. R6 sert de registre : la pile est gardée dans JR6. ---- */
unsigned *jt(void);                                         /* l'adresse de jtab */
unsigned *jetons(unsigned *src, int bk);                    /* une suite, jusqu'au bout de la banque ; rend où elle s'est arrêtée.
                                                               J[JFIN] : 0 la banque est finie, 1 la suite est finie, 2 erreur */
unsigned *passe(unsigned *src, unsigned *lim, int bk);      /* la même chose sans rien dessiner, jusqu'à lim */
void case16(int i, unsigned *d, int bk);                    /* deux cases de 8 x 8, si leur marque est mise */
void efface_etat(int bk);
asm(".func jtab\n"
"        .space 32\n"
".func _jt\n"
"        LI   R1,jtab\n"
"        RET\n"
".func _efface_etat\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R1,0(R7)\n"
"        LI   R2,0xA000\n"
"        LI   R3,0xAF00\n"
"eff1:   SW   R0,0(R2)\n"
"        INC  R2\n"
"        CMP  R2,R3\n"
"        BNE  eff1\n"
"        J    rends\n");
asm(".func _jetons\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R4,jtab\n"
"        LI   R5,0xF060\n"
"        SW   R2,22(R4)\n"
"        SW   R6,24(R4)\n"
"        SW   R2,0(R5)\n"
"        LW   R2,19(R4)\n"
"        LW   R3,16(R4)\n"
"        TST  R3\n"
"        BNE  jmot\n"          /* la suite d'un jeton coupé par la fin d'une banque */
"jtok:   LI   R7,0xC000\n"
"        CMP  R1,R7\n"
"        BEQ  jsus\n"
"        LW   R5,0(R1)\n"
"        INC  R1\n"
"        TST  R5\n"
"        BEQ  jfin\n"
"        SLLI R3,R5,2\n"
"        SRLI R3,R3,2\n"
"        SRLI R5,R5,14\n"
"        LW   R7,18(R4)\n"
"        CMP  R7,R3\n"
"        BLTU jerr\n"          /* plus de mots que l'image n'en a encore */
"        SUB  R7,R7,R3\n"
"        SW   R7,18(R4)\n"
"        TST  R5\n"
"        BEQ  jsau\n"
"        LI   R7,2\n"
"        SUB  R7,R7,R5\n"      /* le pas dans la source : 1 copie, 0 remplit, -1 interdit */
"        SW   R7,17(R4)\n"
"        TST  R7\n"
"        BLT  jerr\n"
"        TST  R3\n"
"        BEQ  jerr\n"
"jmot:   LI   R7,0xC000\n"
"        CMP  R1,R7\n"
"        BEQ  jsus\n"
"        LW   R5,0(R1)\n"
"        LW   R7,17(R4)\n"
"        ADD  R1,R1,R7\n"
"        LW   R7,20(R4)\n"
"        ADDI R7,R7,-2\n"
"        TST  R7\n"
"        BLT  jem0\n"
"        BNE  jem1\n"
"        LI   R6,15\n"         /* quatre pixels à palette */
"        SRLI R7,R5,12\n"
"        ADD  R7,R7,R4\n"
"        LW   R7,0(R7)\n"
"        SW   R7,0(R2)\n"
"        SRLI R7,R5,8\n"
"        AND  R7,R7,R6\n"
"        ADD  R7,R7,R4\n"
"        LW   R7,0(R7)\n"
"        SW   R7,1(R2)\n"
"        SRLI R7,R5,4\n"
"        AND  R7,R7,R6\n"
"        ADD  R7,R7,R4\n"
"        LW   R7,0(R7)\n"
"        SW   R7,2(R2)\n"
"        AND  R7,R5,R6\n"
"        ADD  R7,R7,R4\n"
"        LW   R7,0(R7)\n"
"        SW   R7,3(R2)\n"
"        ADDI R2,R2,4\n"
"jpag:   SLLI R7,R2,4\n"       /* la fenêtre de 4 096 mots est finie : la page suivante */
"        TST  R7\n"
"        BNE  jsui\n"
"        LW   R7,28(R4)\n"
"        INC  R7\n"
"        SW   R7,28(R4)\n"
"        LI   R5,0xF0A8\n"
"        SW   R7,0(R5)\n"
"        LI   R2,0xE000\n"
"jsui:   DEC  R3\n"
"        TST  R3\n"
"        BNE  jmot\n"
"        LW   R7,17(R4)\n"
"        TST  R7\n"
"        BNE  jtok\n"
"        INC  R1\n"
"        B    jtok\n");
asm("jsau:   LW   R7,20(R4)\n"
"        SLL  R3,R3,R7\n"
"        LI   R7,0x0FFF\n"
"        AND  R5,R2,R7\n"
"        SUB  R2,R2,R5\n"
"        ADD  R3,R3,R5\n"
"        AND  R5,R3,R7\n"
"        ADD  R2,R2,R5\n"
"        SRLI R3,R3,12\n"
"        TST  R3\n"
"        BEQ  jtok\n"
"        LW   R7,28(R4)\n"
"        ADD  R7,R7,R3\n"
"        SW   R7,28(R4)\n"
"        LI   R5,0xF0A8\n"
"        SW   R7,0(R5)\n"
"        LI   R3,0\n"
"        B    jtok\n"
"jem1:   LW   R6,1(R4)\n"      /* seize pixels à deux couleurs */
"        LW   R4,0(R4)\n"
"        XOR  R6,R6,R4\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,4(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,5(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,6(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,7(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,8(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,9(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,10(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,11(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,12(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,13(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,14(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,15(R2)\n        SLLI R5,R5,1\n"
"        ADDI R2,R2,16\n"
"        LI   R4,jtab\n"
"        B    jpag\n"
"jem0:   LI   R6,0xF060\n"     /* un mot dans la banque d'état, et sa marque */
"        LW   R7,23(R4)\n"
"        SW   R7,0(R6)\n"
"        SW   R5,0(R2)\n"
"        LI   R7,0x0FFF\n"
"        AND  R5,R2,R7\n"
"        LI   R7,0x0C00\n"
"        CMP  R5,R7\n"
"        BLTU jeb\n"
"        SUB  R5,R5,R7\n"
"        B    jec\n"
"jeb:    SRLI R7,R5,7\n"
"        SLLI R7,R7,4\n"
"        SLLI R5,R5,12\n"
"        SRLI R5,R5,12\n"
"        ADD  R5,R5,R7\n"
"jec:    LI   R7,0xAD80\n"
"        ADD  R5,R5,R7\n"
"        SW   R6,0(R5)\n"
"        INC  R2\n"
"        LW   R7,22(R4)\n"
"        SW   R7,0(R6)\n"
"        B    jsui\n"
"jsus:   LI   R5,0\n"
"        B    jend\n"
"jerr:   LI   R5,2\n"
"        B    jen0\n"
"jfin:   LI   R5,1\n"
"jen0:   LI   R3,0\n"
"jend:   SW   R5,25(R4)\n"
"        SW   R3,16(R4)\n"
"        SW   R2,19(R4)\n"
"jens:   LW   R5,21(R4)\n"
"        LI   R7,0xF060\n"
"        SW   R5,0(R7)\n"
"        LW   R6,24(R4)\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        LW   R7,2(R6)\n"
"        ADDI R6,R6,3\n"
"        RET\n");
asm(".func _passe\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R4,jtab\n"
"        SW   R6,24(R4)\n"
"        LI   R5,0xF060\n"
"        SW   R3,0(R5)\n"
"        LW   R3,26(R4)\n"
"pas1:   ADD  R1,R1,R3\n"
"        CMP  R1,R2\n"
"        BGEU passus\n"
"        LW   R5,0(R1)\n"
"        INC  R1\n"
"        TST  R5\n"
"        BEQ  pasfin\n"
"        SLLI R3,R5,2\n"
"        SRLI R3,R3,2\n"
"        SRLI R5,R5,14\n"
"        DEC  R5\n"
"        TST  R5\n"
"        BEQ  pas1\n"          /* copie : n mots à passer */
"        LI   R3,0\n"
"        TST  R5\n"
"        BLT  pas1\n"          /* saute : aucun */
"        INC  R3\n"
"        DEC  R5\n"
"        TST  R5\n"
"        BEQ  pas1\n"          /* remplit : un */
"        LI   R5,2\n"
"        LI   R3,0\n"
"        B    pasr\n"
"passus: SUB  R3,R1,R2\n"
"        MOV  R1,R2\n"
"        LI   R5,0\n"
"        B    pasr\n"
"pasfin: LI   R5,1\n"
"        LI   R3,0\n"
"pasr:   SW   R5,25(R4)\n"
"        SW   R3,26(R4)\n"
"        J    jens\n"
".func _case16\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R4,jtab\n"
"        SW   R6,24(R4)\n"
"        LI   R5,0xF060\n"
"        SW   R3,0(R5)\n"
"        LI   R7,0xAD80\n"
"        ADD  R7,R7,R1\n"
"        LW   R5,0(R7)\n"
"        TST  R5\n"
"        BEQ  jens\n"
"        SW   R0,0(R7)\n"
"        LI   R7,0xAC00\n"
"        ADD  R7,R7,R1\n"
"        LW   R5,0(R7)\n"      /* fond et encre de la case de gauche, puis de celle de droite */
"        SRLI R7,R1,4\n"
"        SLLI R7,R7,7\n"
"        SLLI R1,R1,12\n"
"        SRLI R1,R1,12\n"
"        ADD  R1,R1,R7\n"
"        LI   R7,0xA000\n"
"        ADD  R1,R1,R7\n"
"        LI   R3,0\n"
"cas1:   LI   R7,jtab\n"
"        SRLI R4,R5,12\n"
"        ADD  R4,R4,R7\n"
"        LW   R4,0(R4)\n"
"        SLLI R6,R5,4\n"
"        SRLI R6,R6,12\n"
"        ADD  R6,R6,R7\n"
"        LW   R6,0(R6)\n"
"        XOR  R6,R6,R4\n"
"        SLLI R5,R5,8\n"
"        SW   R5,27(R7)\n"
"cas2:   LW   R5,0(R1)\n"
"        TST  R3\n"
"        BEQ  cas3\n"
"        SLLI R5,R5,8\n"
"cas3:\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,4(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,5(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,6(R2)\n        SLLI R5,R5,1\n"
"        SRAI R7,R5,15\n        AND  R7,R7,R6\n        XOR  R7,R7,R4\n        SW   R7,7(R2)\n        SLLI R5,R5,1\n"
"        LI   R7,256\n"
"        ADD  R2,R2,R7\n"
"        ADDI R1,R1,16\n"
"        LI   R7,0x0070\n"
"        AND  R7,R1,R7\n"
"        TST  R7\n"
"        BNE  cas2\n"
"        LI   R4,jtab\n"
"        TST  R3\n"
"        BNE  jens\n"
"        INC  R3\n"
"        LI   R7,128\n"
"        SUB  R1,R1,R7\n"
"        LI   R7,2040\n"
"        SUB  R2,R2,R7\n"
"        LW   R5,27(R4)\n"
"        B    cas1\n");

/* ---- les décodeurs d'IMV3 : src dans la fenêtre 0xA000 (banque bk), dst dans l'atelier (0xE000). Lignes à 8 mots (blocs) ou à 64
   (bandes de texture). niveaux : c0, c1, puis 8 lignes de 2 bits par pixel ; vpal : les 4 couleurs, et la moyenne de c0 et c1. ---- */
void brut64(unsigned *src, unsigned *d, int bk);
void quart64(unsigned *src, unsigned *d, int bk);
void deux64(unsigned *src, unsigned *d, int bk);            /* c0, c1, 4 masques de deux lignes */
unsigned *vs(void);                /* vsec : [0] entrées restantes, [1] la place suivante de l'atelier, [2] sa 1re page, [6] 0 niveaux, 1 quarts, 2 brut */
int secc(unsigned *src, int n, int bk);                    /* n copies de suite ; rend 1 si l'une est fausse */
int secu(unsigned *src, int n, int bk);                    /* n unis */
int secb(unsigned *src, int n, int bk);                    /* n blocs dessinés dans l'atelier puis copiés à leur place */
asm(".func _brut64\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n"
"        MOV  R4,R1\n"
"        ADDI R4,R4,31\n"
"        ADDI R4,R4,31\n"
"        ADDI R4,R4,2\n"
"bb64:\n"
"        LW   R5,0(R1)\n"
"        LW   R7,1(R1)\n"
"        SW   R5,0(R2)\n"
"        SW   R7,1(R2)\n"
"        LW   R5,2(R1)\n"
"        LW   R7,3(R1)\n"
"        SW   R5,2(R2)\n"
"        SW   R7,3(R2)\n"
"        LW   R5,4(R1)\n"
"        LW   R7,5(R1)\n"
"        SW   R5,4(R2)\n"
"        SW   R7,5(R2)\n"
"        LW   R5,6(R1)\n"
"        LW   R7,7(R1)\n"
"        SW   R5,6(R2)\n"
"        SW   R7,7(R2)\n"
"        ADDI R1,R1,8\n"
"        LI   R7,64\n"
"        ADD  R2,R2,R7\n"
"        CMP  R1,R4\n"
"        BLTU bb64\n"
"        J    rends\n");
asm(".func _quart64\n        ADDI R6,R6,-3\n        SW   R4,0(R6)\n        SW   R5,1(R6)\n        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n        SW   R3,0(R7)\n        LW   R4,0(R1)\n        LW   R5,1(R1)\n        XOR  R5,R5,R4\n"
"        LW   R3,2(R1)\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n"
"        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n"
"        LI   R7,64\n        ADD  R2,R2,R7\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n"
"        SW   R7,0(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n"
"        SW   R7,1(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n"
"        SW   R7,2(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n"
"        SW   R7,3(R2)\n        SLLI R3,R3,1\n        J    rends\n");
asm(".func _deux64\n        ADDI R6,R6,-3\n        SW   R4,0(R6)\n        SW   R5,1(R6)\n        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n        SW   R3,0(R7)\n        LW   R4,0(R1)\n        LW   R5,1(R1)\n        XOR  R5,R5,R4\n"
"        LW   R3,2(R1)\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,4(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,5(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,6(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,7(R2)\n"
"        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,4(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,5(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,6(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,7(R2)\n        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n"
"        LW   R3,3(R1)\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,4(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,5(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,6(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,7(R2)\n"
"        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,4(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,5(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,6(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,7(R2)\n        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n"
"        LW   R3,4(R1)\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,4(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,5(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,6(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,7(R2)\n"
"        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,4(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,5(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,6(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,7(R2)\n        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n"
"        LW   R3,5(R1)\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,4(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,5(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,6(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,7(R2)\n"
"        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,4(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,5(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,6(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n"
"        XOR  R7,R7,R4\n        SW   R7,7(R2)\n        SLLI R3,R3,1\n        LI   R7,64\n        ADD  R2,R2,R7\n"
"        J    rends\n");
asm(".func vsec\n"
"        .space 8\n"
".func _secc\n"
"        ADDI R6,R6,-3\n        SW   R4,0(R6)\n        SW   R5,1(R6)\n        SW   R7,2(R6)\n        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n        LI   R4,vsec\n        SW   R2,0(R4)\n"
"seccb:\n"
"        LW   R3,0(R1)\n        SLLI R4,R3,4\n        SRLI R4,R4,4\n        SRLI R3,R3,12\n        INC  R3\n"
"        LI   R7,3600\n        CMP  R4,R7\n        BGEU sfaux\n        LI   R5,26215\n        MULHU R5,R4,R5\n"
"        SRLI R5,R5,5\n        LI   R7,80\n        MUL  R7,R5,R7\n        SUB  R4,R4,R7\n        ADD  R7,R4,R3\n"
"        LI   R2,81\n        CMP  R7,R2\n        BGEU sfaux\n        SLLI R4,R4,3\n        SLLI R5,R5,3\n"
"        SLLI R3,R3,3\n        LI   R7,vsec\n        SW   R4,3(R7)\n        SW   R5,4(R7)\n        SW   R3,5(R7)\n"
"        LW   R7,1(R1)\n        SLLI R2,R7,8\n        SRAI R2,R2,8\n        ADD  R2,R2,R4\n        SRAI R7,R7,8\n"
"        ADD  R7,R7,R5\n        LI   R4,353\n        CMP  R7,R4\n        BGEU sfaux\n        LI   R4,641\n"
"        SUB  R4,R4,R3\n        CMP  R2,R4\n        BGEU sfaux\n        LI   R4,0xF0A3\n        LI   R5,0x0500\n"
"        SW   R5,0(R4)\n        SW   R2,0(R4)\n        SW   R7,0(R4)\n        SW   R3,0(R4)\n        LI   R5,8\n"
"        SW   R5,0(R4)\n        LI   R7,vsec\n        LW   R5,3(R7)\n        SW   R5,0(R4)\n        LW   R5,4(R7)\n"
"        SW   R5,0(R4)\n        ADDI R1,R1,2\n        LI   R4,vsec\n        LW   R2,0(R4)\n        DEC  R2\n"
"        SW   R2,0(R4)\n        TST  R2\n        BNE  seccb\n        LI   R1,0\n        J    rends\n"
"sfaux:\n"
"        LI   R1,1\n        J    rends\n");
asm(".func _secu\n"
"        ADDI R6,R6,-3\n        SW   R4,0(R6)\n        SW   R5,1(R6)\n        SW   R7,2(R6)\n        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n        LI   R4,vsec\n        SW   R2,0(R4)\n"
"secub:\n"
"        LW   R3,0(R1)\n        SLLI R4,R3,4\n        SRLI R4,R4,4\n        SRLI R3,R3,12\n        INC  R3\n"
"        LI   R7,3600\n        CMP  R4,R7\n        BGEU sfaux\n        LI   R5,26215\n        MULHU R5,R4,R5\n"
"        SRLI R5,R5,5\n        LI   R7,80\n        MUL  R7,R5,R7\n        SUB  R4,R4,R7\n        ADD  R7,R4,R3\n"
"        LI   R2,81\n        CMP  R7,R2\n        BGEU sfaux\n        SLLI R4,R4,3\n        SLLI R5,R5,3\n"
"        SLLI R3,R3,3\n        LI   R7,0xF0A3\n        LI   R2,0x0300\n        SW   R2,0(R7)\n        SW   R4,0(R7)\n"
"        SW   R5,0(R7)\n        SW   R3,0(R7)\n        LI   R2,8\n        SW   R2,0(R7)\n        LW   R2,1(R1)\n"
"        SW   R2,0(R7)\n        ADDI R1,R1,2\n        LI   R4,vsec\n        LW   R2,0(R4)\n        DEC  R2\n"
"        SW   R2,0(R4)\n        TST  R2\n        BNE  secub\n        LI   R1,0\n        J    rends\n");
asm(".func vpal\n"
"        .space 5\n"
".func _secb\n"
"        ADDI R6,R6,-3\n        SW   R4,0(R6)\n        SW   R5,1(R6)\n        SW   R7,2(R6)\n        LI   R7,0xF060\n"
"        SW   R3,0(R7)\n        LI   R4,vsec\n        SW   R2,0(R4)\n"
"bloc:\n"
"        LW   R4,0(R1)\n        LI   R7,3600\n        CMP  R4,R7\n        BGEU sfaux\n        LI   R5,26215\n"
"        MULHU R5,R4,R5\n        SRLI R5,R5,5\n        LI   R7,80\n        MUL  R7,R5,R7\n        SUB  R4,R4,R7\n"
"        SLLI R4,R4,3\n        SLLI R5,R5,3\n        LI   R2,vsec\n        SW   R4,3(R2)\n        SW   R5,4(R2)\n"
"        LW   R7,1(R2)\n        SRLI R3,R7,6\n        LW   R4,2(R2)\n        ADD  R3,R3,R4\n        LI   R4,0xF0A8\n"
"        SW   R3,0(R4)\n        SLLI R7,R7,10\n        SRLI R7,R7,4\n        LI   R4,0xE000\n        ADD  R7,R7,R4\n"
"        INC  R1\n        LW   R4,6(R2)\n        MOV  R2,R7\n        TST  R4\n        BEQ  niv\n"
"        DEC  R4\n        TST  R4\n        BEQ  qua\n        MOV  R4,R1\n        ADDI R4,R4,31\n"
"        ADDI R4,R4,31\n        ADDI R4,R4,2\n"
"bru:\n"
"        LW   R5,0(R1)\n        LW   R7,1(R1)\n        SW   R5,0(R2)\n        SW   R7,1(R2)\n        LW   R5,2(R1)\n"
"        LW   R7,3(R1)\n        SW   R5,2(R2)\n        SW   R7,3(R2)\n        LW   R5,4(R1)\n        LW   R7,5(R1)\n"
"        SW   R5,4(R2)\n        SW   R7,5(R2)\n        LW   R5,6(R1)\n        LW   R7,7(R1)\n        SW   R5,6(R2)\n"
"        SW   R7,7(R2)\n        ADDI R1,R1,8\n        ADDI R2,R2,8\n        CMP  R1,R4\n        BLTU bru\n"
"        B    blit\n"
"qua:\n"
"        LI   R4,vsec\n        LI   R5,4\n        SW   R5,7(R4)\n"
"qu1:\n"
"        LW   R4,0(R1)\n        LW   R5,1(R1)\n        XOR  R5,R5,R4\n        LW   R3,2(R1)\n        SRAI R7,R3,15\n"
"        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n"
"        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n"
"        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n"
"        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n        ADDI R2,R2,8\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n        SLLI R3,R3,1\n"
"        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n        SLLI R3,R3,1\n"
"        ADDI R2,R2,8\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,0(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,1(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,2(R2)\n"
"        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n        SW   R7,3(R2)\n"
"        SLLI R3,R3,1\n        ADDI R2,R2,8\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n"
"        SW   R7,0(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n"
"        SW   R7,1(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n"
"        SW   R7,2(R2)\n        SLLI R3,R3,1\n        SRAI R7,R3,15\n        AND  R7,R7,R5\n        XOR  R7,R7,R4\n"
"        SW   R7,3(R2)\n        SLLI R3,R3,1\n        ADDI R1,R1,3\n        ADDI R2,R2,-20\n        LI   R4,vsec\n"
"        LW   R5,7(R4)\n        DEC  R5\n        SW   R5,7(R4)\n        TST  R5\n        BEQ  blit\n"
"        SLLI R5,R5,15\n        TST  R5\n        BNE  qu1\n        ADDI R2,R2,24\n        B    qu1\n"
"niv:\n"
"        LI   R4,vpal\n        LW   R7,0(R1)\n        SW   R7,0(R4)\n        LW   R7,1(R1)\n        SW   R7,3(R4)\n"
"        LW   R7,0(R4)\n        LW   R3,3(R4)\n        XOR  R5,R7,R3\n        AND  R7,R7,R3\n        LI   R3,0xF7DE\n"
"        AND  R5,R5,R3\n        SRLI R5,R5,1\n        ADD  R7,R7,R5\n        SW   R7,4(R4)\n        LW   R7,0(R4)\n"
"        LW   R3,4(R4)\n        XOR  R5,R7,R3\n        AND  R7,R7,R3\n        LI   R3,0xF7DE\n        AND  R5,R5,R3\n"
"        SRLI R5,R5,1\n        ADD  R7,R7,R5\n        SW   R7,1(R4)\n        LW   R7,4(R4)\n        LW   R3,3(R4)\n"
"        XOR  R5,R7,R3\n        AND  R7,R7,R3\n        LI   R3,0xF7DE\n        AND  R5,R5,R3\n        SRLI R5,R5,1\n"
"        ADD  R7,R7,R5\n        SW   R7,2(R4)\n        ADDI R1,R1,2\n        MOV  R5,R1\n        ADDI R5,R5,8\n"
"ni1:\n"
"        LW   R3,0(R1)\n        INC  R1\n        SRLI R7,R3,14\n        ADD  R7,R7,R4\n        LW   R7,0(R7)\n"
"        SW   R7,0(R2)\n        SLLI R3,R3,2\n        SRLI R7,R3,14\n        ADD  R7,R7,R4\n        LW   R7,0(R7)\n"
"        SW   R7,1(R2)\n        SLLI R3,R3,2\n        SRLI R7,R3,14\n        ADD  R7,R7,R4\n        LW   R7,0(R7)\n"
"        SW   R7,2(R2)\n        SLLI R3,R3,2\n        SRLI R7,R3,14\n        ADD  R7,R7,R4\n        LW   R7,0(R7)\n"
"        SW   R7,3(R2)\n        SLLI R3,R3,2\n        SRLI R7,R3,14\n        ADD  R7,R7,R4\n        LW   R7,0(R7)\n"
"        SW   R7,4(R2)\n        SLLI R3,R3,2\n        SRLI R7,R3,14\n        ADD  R7,R7,R4\n        LW   R7,0(R7)\n"
"        SW   R7,5(R2)\n        SLLI R3,R3,2\n        SRLI R7,R3,14\n        ADD  R7,R7,R4\n        LW   R7,0(R7)\n"
"        SW   R7,6(R2)\n        SLLI R3,R3,2\n        SRLI R7,R3,14\n        ADD  R7,R7,R4\n        LW   R7,0(R7)\n"
"        SW   R7,7(R2)\n        SLLI R3,R3,2\n        ADDI R2,R2,8\n        CMP  R1,R5\n        BLTU ni1\n"
"blit:\n"
"        LI   R4,0xF0A3\n        LI   R5,0x0500\n        SW   R5,0(R4)\n        SW   R0,0(R4)\n        LI   R5,vsec\n"
"        LW   R7,1(R5)\n        SLLI R3,R7,3\n        SW   R3,0(R4)\n        LI   R3,8\n        SW   R3,0(R4)\n"
"        SW   R3,0(R4)\n        LW   R3,3(R5)\n        SW   R3,0(R4)\n        LW   R3,4(R5)\n        SW   R3,0(R4)\n"
"        INC  R7\n        SLLI R7,R7,8\n        SRLI R7,R7,8\n        SW   R7,1(R5)\n        LW   R2,0(R5)\n"
"        DEC  R2\n        SW   R2,0(R5)\n        TST  R2\n        BEQ  bfin\n        J    bloc\n"
"bfin:\n"
"        LI   R1,0\n        J    rends\n");
asm(".func _vs\n"
"        LI   R1,vsec\n"
"        RET\n");

char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

/* a * b / c, sans déborder ; b et c petits */
unsigned quota(unsigned a, unsigned b, unsigned c) { return a / c * b + a % c * b / c; }

/* ---- la carte SD ---- */
int sd_x(int b) {
    SD_DATA = b;
    while (SD_STATUS & 1) ;
    return SD_DATA;
}

int commande(int c, unsigned h, unsigned l) {
    int i, r;
    sd_x(0xFF);
    sd_x(0x40 | c);
    sd_x(h >> 8); sd_x(h & 255); sd_x(l >> 8); sd_x(l & 255);
    sd_x(0xFF);
    if (c == 12) sd_x(0xFF);       /* l'octet qui suit CMD12 est à jeter */
    for (i = 0; i < 16 && (r = sd_x(0xFF)) & 0x80; i++) ;
    return r;
}

/* n secteurs de suite à partir de (h, l) : dans d, ou dans l'anneau si d vaut 0. Rend le nombre de secteurs lus. */
int sd_lit(unsigned h, unsigned l, int n, unsigned *d) {
    int k, r;
    unsigned t;
    SD_CTRL = 2;
    sd_x(0xFF);
    SD_CTRL = 3;
    k = 0;
    if (!commande(18, h, l)) {
        while (k < n) {
            t = TIMER_MS;
            while ((r = sd_x(0xFF)) == 0xFF && TIMER_MS - t < 250) ;
            if (r != 0xFE) break;
            SD_WORD = 0;
            if (d) sd_vers(d, moi);
            else {
                sd_vers((unsigned *)0xA000 + ((tr & 31) << 8), bq[tr >> 5]);
                if (++tr == nsec) tr = 0;
                ts++;
            }
            while (SD_STATUS & 1) ;
            r = SD_WLAST;          /* le CRC */
            k++;
        }
        commande(12, 0, 0);
        t = TIMER_MS;
        while (sd_x(0xFF) != 0xFF && TIMER_MS - t < 250) ;
    }
    SD_CTRL = 2;
    sd_x(0xFF);
    return k;
}

unsigned retourne(unsigned v) { return v << 8 | v >> 8; }

/* Le cluster qui suit (*h, *l) dans la FAT ; 0 : fin de la chaîne, ou erreur */
int suivant(unsigned *h, unsigned *l) {
    unsigned a, b;
    b = FS_FAT[0] + (*h << 9 | *l >> 7);
    a = FS_FAT[1] + (*h >> 7) + (b < FS_FAT[0]);
    if (!fok || a != fah || b != fal) {
        fok = sd_lit(a, b, 1, fat);
        fah = a; fal = b;
        if (!fok) { sd_faute = 1; return 0; }
    }
    b = (*l & 127) << 1;
    *l = retourne(fat[b]);
    *h = retourne(fat[b + 1]) & 0x0FFF;
    return !(!*h && *l < 2 || *h == 0x0FFF && *l >= 0xFFF7);
}

/* Au plus n secteurs du fichier vers l'anneau, qui a la place : une commande par suite de clusters voisins */
void remplit(int n) {
    unsigned h, l, a, b;
    int m, i, spc;
    spc = 1 << FS_SH;
    while (n > 0 && !fini_lu) {
        if (!resth && restl <= n) n = restl;
        if (!n) { fini_lu = 1; return; }
        if (cls == spc) {
            if (!suivant(&clh, &cll)) { fini_lu = 1; return; }
            cls = 0;
        }
        a = clh; b = cll;
        for (m = spc - cls; m < n; m += spc) {     /* les clusters voisins */
            h = a; l = b;
            if (!suivant(&h, &l) || l != b + 1 || h != a + !l) break;
            a = h; b = l;
        }
        if (m > n) m = n;
        h = clh - (cll < 2);
        l = cll - 2;
        for (i = FS_SH; i; i--) { h = h << 1 | l >> 15; l <<= 1; }
        a = l + FS_DAT[0];
        h += FS_DAT[1] + (a < l);
        l = a + cls;
        h += l < a;
        i = sd_lit(h, l, m, 0);
        if (i < m) { sd_faute = fini_lu = 1; return; }
        cls += m;
        while (cls > spc) { cls -= spc; if (!++cll) clh++; }
        if (restl < m) resth--;
        restl -= m;
        n -= m;
    }
}

/* ---- l'anneau ---- */
void avance(struct pos *p, unsigned n) {
    unsigned o;
    p->s += n >> 8;
    p->r += n >> 8;
    o = p->o + (n & 255);
    if (o > 255) { p->s++; p->r++; }
    p->o = o & 255;
    while (p->r >= nsec) p->r -= nsec;
}

unsigned dispo(struct pos *p) {    /* mots lus à partir de p, 32 768 au plus */
    int d;
    d = ts - p->s;
    if (d <= 0) return 0;
    if (d > 128) return 32768u;
    d = (d << 8) - p->o;           /* (128 secteurs : 0x8000, positif sans signe) */
    if (enmoins && !(resth | restl)) d = (unsigned)d > enmoins ? d - enmoins : 0;
    return d;
}

unsigned mot(struct pos *p) {      /* le mot en p, et p avance */
    unsigned *s;
    s = (unsigned *)0xA000 + ((p->r & 31) << 8) + p->o;
    if ((p->r & 31) == 31 && p->o == 255) s--;     /* lit2 ne doit pas sortir de la banque */
    lit2(s, tmp, bq[p->r >> 5]);
    s = tmp + ((p->r & 31) == 31 && p->o == 255);
    avance(p, 1);
    return *s;
}

/* Les n mots en p (66 au plus) d'un seul tenant : bsrc, vu par la banque bbk. p avance. */
void bloc(struct pos *p, int n) {
    int i;
    bsrc = (unsigned *)0xA000 + ((p->r & 31) << 8) + p->o;
    bbk = bq[p->r >> 5];
    if ((p->r & 31) == 31 && p->o + n > 256) {     /* à cheval sur deux banques */
        for (i = 0; i < n; i++) bout[i] = mot(p);
        bsrc = bout;
        bbk = moi;
    } else avance(p, n);
}

/* ---- l'éclaireur : il donne le son à la file dès qu'elle a de la place, et saute par-dessus les blocs ---- */
void retiens(unsigned *s, int n, int bk) {         /* n mots donnés à la file, copiés dans hist (deux par deux, un de trop peut-être) */
    int i;
    unsigned k;
    for (i = 0; i < n; i += 2) {
        k = pousse + i & 2047;
        lit2(s + i, hist + k, bk);
        if (k == 2047) hist[0] = hist[2048];
    }
}

int taille(int g) { return g == 2 ? 65 : g == 3 ? 7 : g == 4 ? 13 : 2; }

unsigned *ici(struct pos *p) { return (unsigned *)0xA000 + ((p->r & 31) << 8) + p->o; }

void eclaire1(void) {              /* IMV1 : passer des jetons, jusqu'au bout de la banque, de la suite ou de ce qui est lu */
    unsigned n, k, *s, *t;
    s = ici(&ep);
    n = dispo(&ep);
    k = (unsigned *)0xC000 - s;
    t = passe(s, s + (n < k ? n : k), bq[ep.r >> 5]);
    avance(&ep, t - s);
    if (J[JFIN] == 2) mauvais = 1;
    else if (J[JFIN] && ++eph == 2 + np) eph = 7;
}

/* IMV3 : l'enregistrement en ep est-il là en entier ? Sinon on n'en prend rien, pas même le son : d'un fichier coupé, on joue
   exactement les images dont tous les mots sont là (rapport 39 §9). Un nombre impossible : coupe, on s'arrête avant lui. */
int entier(void) {
    struct pos q;
    unsigned n, l, d;
    q = ep;
    d = dispo(&ep);
    n = mot(&q);
    if (n > 1024 || n && !avec_son) { coupe = 1; return 0; }
    if (d < n + 2) return 0;
    avance(&q, n);
    l = mot(&q);
    if (l < 11 || l > 5500) { coupe = 1; return 0; }
    return d >= n + l + 2;
}

void eclaire(void) {
    unsigned n, k;
    while (ek < nimg && ek - dk < NQ - 1 && !mauvais && !coupe) {
        if (eph == 1) {
            if (en) {
                n = 1024 - (AUD_STAT & 0x7FF);
                if (n > en) n = en;
                k = dispo(&ep);
                if (n > k) n = k;
                k = 8192 - ((ep.r & 31) << 8) - ep.o;
                if (n > k) n = k;
                if (!n) return;
                son_vers((unsigned *)0xA000 + ((ep.r & 31) << 8) + ep.o, n, bq[ep.r >> 5]);
                retiens((unsigned *)0xA000 + ((ep.r & 31) << 8) + ep.o, n, bq[ep.r >> 5]);
                avance(&ep, n);
                pousse += n;
                en -= n;
                continue;
            }
            ip[ek & NQ - 1] = ep;
            eph = 2;
        }
        if (eph == 7) {            /* l'image est-elle lue en entier ? */
            if ((int)(ts - ep.s) < 0 || ts == ep.s && ep.o) return;
            eph = 0;
            ek++;
            ip[ek & NQ - 1] = ep;
            continue;
        }
        if (!dispo(&ep)) return;
        if (v3 && !eph && !entier()) return;
        if (v1 && eph) { eclaire1(); continue; }
        n = mot(&ep);
        if (eph == 0) {
            if (n > (v1 ? 16384 : 1024) || n && !avec_son) { mauvais = 1; return; }
            if (avec_son) du[ek & NQ - 1] = v1 && ek ? pousse - 7875 / fps : pousse;     /* IMV1 : le son a une image d'avance */
            else {
                du[ek & NQ - 1] = tms;
                acc += 1000;
                tms += acc / fps;
                acc %= fps;
            }
            en = n;
            eph = 1;
            continue;
        }
        if (v3) {                  /* IMV3 : la longueur de l'image, qu'on passe d'un coup */
            avance(&ep, n);
            eph = 7;
            continue;
        }
        if (n > 920) { mauvais = 1; return; }
        avance(&ep, n * taille(eph));
        eph++;
    }
}

/* ---- la carte graphique ---- */
void pl(int n) { place(n); apres += n; }

void surface(int code, unsigned page, int l, int h) {   /* SET_TARGET (0x0100) ou SET_SOURCE (0x0102) sur cette page */
    pl(5);
    GFX_CMD = code; GFX_CMD = page >> 4; GFX_CMD = page << 12; GFX_CMD = l; GFX_CMD = h;
}

int ncol = 5, cote = 128, xg, bas = 56;            /* tuiles par rangée, leur taille à l'écran, le bord gauche, lignes utiles de la 3e rangée */

void prepare_quads(void) {         /* par rangée de tuiles : ncol fois LOAD_TEX et deux triangles */
    int j, i, t, k, v;
    unsigned *q, a;
    a = pb + 2 * PAGES;
    for (j = 0; j < 3; j++) {
        q = quads[j];
        for (i = 0; i < ncol; i++) {
            *q++ = 0x150F; *q++ = a + i >> 4; *q++ = a + i << 12;
            for (t = 0; t < 2; t++) {
                *q++ = 0x1600;
                for (k = 0; k < 3; k++) {          /* sommets 0 1 2, puis 1 3 2 : bit 0 = droite, bit 1 = bas */
                    v = t && k < 2 ? 1 + 2 * k : k;
                    *q++ = xg + (i + (v & 1)) * cote << 4;
                    *q++ = (j + (v >> 1)) * cote << 4;
                    *q++ = 0;
                    *q++ = 0xFFFF;
                    *q++ = (v & 1) << 14;
                    *q++ = v >> 1 << 14;
                }
            }
        }
    }
}

void agrandit(void) {              /* l'image de travail w, agrandie dans la zone utile */
    int j, i;
    pl(2);
    GFX_CMD = 0x0900; GFX_CMD = 0; /* ni Z ni mélange */
    if (carte() & 2) { pl(2); GFX_CMD = 0x1C00; GFX_CMD = 0x000F; }
    for (j = 0; j < 3; j++) {
        if (v1) surface(0x0102, pb + PAGES * w, 256, 192);
        else surface(0x0102, pb + PAGES * w, 512, 184);
        surface(0x0100, pb + 2 * PAGES, 64, 320);
        pl(7 * ncol);
        for (i = 0; i < ncol; i++) {
            GFX_CMD = 0x0500; GFX_CMD = i << 6; GFX_CMD = j << 6; GFX_CMD = 64; GFX_CMD = j == 2 ? bas : 64; GFX_CMD = 0; GFX_CMD = i << 6;
        }
        pl(5);
        GFX_CMD = 0x0100; GFX_CMD = sh; GFX_CMD = sl; GFX_CMD = L; GFX_CMD = H;
        if (v1 && j == 2) apres = 0;               /* cette commande-ci prise, l'image de travail est libre */
        pl(41 * ncol);
        envoie(quads[j], 41 * ncol);
    }
}

unsigned *ou(unsigned p, int n) {  /* la place p, pour n blocs : le 1er pixel en 0xE000 ; 0 : hors de l'image */
    if (p >> 11 > 22 || (p >> 5 & 63) + n > 40) { mauvais = 1; return 0; }
    GWIN_BANK = pb + PAGES * w + (p >> 11);
    return GFX_FENETRE + (p >> 2 & 0x1F8);
}

void suites(struct pos *p, int bouge) {
    unsigned n, a;
    int x, y, l, dx, dy;
    for (n = mot(p); n && !mauvais; n--) {
        bloc(p, 2);
        lit2(bsrc, tmp, bbk);
        a = tmp[0];
        l = (a & 31) + 1;
        if (!ou(a, l)) return;
        x = a >> 2 & 0x1F8;
        y = a >> 8 & 0xF8;
        l <<= 3;
        a = tmp[1];
        if (bouge) {
            dy = y + ((int)a >> 8);
            dx = x + ((int)(a << 8) >> 8);
            if (dy < 0 || dy > 176 || dx < 0 || dx + l > 320) { mauvais = 1; return; }
            pl(7);
            GFX_CMD = 0x0500; GFX_CMD = dx; GFX_CMD = dy; GFX_CMD = l; GFX_CMD = 8; GFX_CMD = x; GFX_CMD = y;
        } else {
            pl(6);
            GFX_CMD = 0x0300; GFX_CMD = x; GFX_CMD = y; GFX_CMD = l; GFX_CMD = 8; GFX_CMD = a;
        }
    }
}

/* L'image dk, dessinée sur la copie de la précédente ; voir : 1, elle est agrandie dans la fenêtre */
void decode(int voir) {
    struct pos p;
    unsigned n, *d;
    p = ip[dk & NQ - 1];
    cible(f);                      /* le noyau ne suppose plus rien de l'état de la carte */
    while (1024 - (int)GFX_FREE > apres) ;         /* la copie de la précédente est finie */
    for (n = mot(&p); n && !mauvais; n--) {
        bloc(&p, 65);
        lit2(bsrc, tmp, bbk);
        if (d = ou(tmp[0], 1)) brut(bsrc + 1, d, bbk);
    }
    for (n = mot(&p); n && !mauvais; n--) {
        bloc(&p, 7);
        lit2(bsrc, tmp, bbk);
        if (d = ou(tmp[0], 1)) deux(bsrc + 1, d, bbk);
    }
    for (n = mot(&p); n && !mauvais; n--) {
        bloc(&p, 13);
        lit2(bsrc, tmp, bbk);
        if (!(d = ou(tmp[0], 1))) break;
        quart(bsrc + 1, d, bbk);
        quart(bsrc + 4, d + 4, bbk);
        quart(bsrc + 7, d + 2048, bbk);
        quart(bsrc + 10, d + 2052, bbk);
    }
    surface(0x0100, pb + PAGES * w, 512, 184);
    surface(0x0102, pb + PAGES * (w ^ 1), 512, 184);
    if (!mauvais) suites(&p, 0);
    if (!mauvais) suites(&p, 1);
    if (!mauvais) {                /* une image fausse ne se montre pas */
        surface(0x0100, pb + PAGES * (w ^ 1), 512, 184);
        surface(0x0102, pb + PAGES * w, 512, 184);
        pl(7);
        GFX_CMD = 0x0500; GFX_CMD = 0; GFX_CMD = 0; GFX_CMD = 320; GFX_CMD = 184; GFX_CMD = 0; GFX_CMD = 0;
        surface(0x0100, pb + PAGES * (w ^ 1), 512, 184);
        apres = 0;                 /* cette commande-ci prise, la copie est finie */
        if (voir) agrandit();
        w ^= 1;
        dk++;
    }
    pl(2);
    GFX_CMD = 0x0900; GFX_CMD = 3; /* l'état que le noyau laisse */
    if (voir && !mauvais) montrer(f);
}

/* La même chose pour un IMV1. Double tampon : l'image k se dessine sur k - 2, donc dans les deux images de travail tour à tour. */
void decode1(int voir) {
    struct pos p;
    unsigned *s, *t, a;
    int i, cases;
    p = ip[dk & NQ - 1];
    cible(f);
    while (1024 - (int)GFX_FREE > apres) ;         /* la carte n'a plus besoin de cette image de travail */
    cases = fl & 2;
    a = pb + PAGES * w;
    for (i = 0; i < np && !mauvais; i++) {
        J[JN] = 0;
        J[JRESTE] = cases && !i ? 384 : 3072;
        J[JDST] = !cases ? 0xE000 : i ? 0xA000 : ATTR;
        GWIN_BANK = J[JPAGE] = a + 3 * i;          /* 4 bits : une suite fait 48 lignes, soit 3 pages */
        do {
            s = ici(&p);
            t = jetons(s, bq[p.r >> 5]);
            avance(&p, t - s);
        } while (!J[JFIN]);
        if (J[JFIN] == 2) mauvais = 1;
    }
    if (mauvais) return;
    if (cases) for (i = 0; i < 384; i++) {
        GWIN_BANK = a + (i >> 5);
        case16(i, GFX_FENETRE + ((i & 16) << 7) + ((i & 15) << 4), J[JETAT]);
    }
    if (voir) {
        agrandit();
        pl(2);
        GFX_CMD = 0x0900; GFX_CMD = 3;
        montrer(f);
    }
    if (fl & 16) w ^= 1;
    dk++;
}

/* ---- IMV3 : une image dessinée dans la surface de la fenêtre ---- */
void file3(int n) {                /* n mots de plus dans la file de la carte : on en réserve beaucoup à la fois */
    if ((res -= n) >= 0) return;
    res = n > FILE3 ? n : FILE3;
    place(res);
    res -= n;
}

void cible3(int code, int copie) { /* SET_TARGET ou SET_SOURCE : la copie (1) ou la surface de la fenêtre (0), 640 x 360 */
    file3(5);
    GFX_CMD = code; GFX_CMD = copie ? prf >> 4 : sh; GFX_CMD = copie ? prf << 12 : sl; GFX_CMD = L; GFX_CMD = H;
}

void blit3(int sx, int sy, int l, int h, int x, int y) {
    file3(7);
    GFX_CMD = 0x0500; GFX_CMD = sx; GFX_CMD = sy; GFX_CMD = l; GFX_CMD = h; GFX_CMD = x; GFX_CMD = y;
}

void etat3(int e) { file3(2); GFX_CMD = 0x0900; GFX_CMD = e; }

int entete3(int taille) {          /* le nombre d'entrées d'une section, qui doit tenir dans l'image */
    unsigned n;
    if (mauvais || !reste) { mauvais = 1; return 0; }
    n = mot(&p3);
    reste--;
    if (n > 3600 || mulhu(n, taille) || n * taille > reste) { mauvais = 1; return 0; }
    reste -= n * taille;
    return n;
}

int bx, by;                        /* la place du bloc lu */
int place8(unsigned a) {           /* le bloc a (0 à 3 599) -> bx, by en pixels */
    int y;
    if (a >= 3600) { mauvais = 1; return 0; }
    y = mulhu(a, 26215) >> 5;      /* a / 80 */
    bx = a - y * 80 << 3;
    by = y << 3;
    return 1;
}

/* Jusqu'à 32 entrées de la section qui se suivent dans la même banque de l'anneau (celle à cheval sur deux passe par bout) : bsrc, bbk ;
   p3 avance. Rend leur nombre, la place dans la file de la carte étant prête (mots par entrée). */
int paquet(int n, int taille, int mots) {
    int k;
    k = (8192u - ((p3.r & 31) << 8) - p3.o) / taille;
    if (!k) { bloc(&p3, taille); k = 1; }
    else {
        if (k > n) k = n;
        if (k > 32) k = 32;
        bsrc = ici(&p3);
        bbk = bq[p3.r >> 5];
        avance(&p3, k * taille);
    }
    file3(k * mots);
    return k;
}

void vers_copie(void) {            /* sections 1 et 2 : des suites */
    int n, k;
    for (n = entete3(2); n && !mauvais; n -= k) {
        k = paquet(n, 2, 7);
        if (secc(bsrc, k, bbk)) mauvais = 1;
    }
    for (n = entete3(2); n && !mauvais; n -= k) {
        k = paquet(n, 2, 6);
        if (secu(bsrc, k, bbk)) mauvais = 1;
    }
}

unsigned coin[5];                  /* place, puis les 4 couleurs des coins */
void degrade(int x, int y, int c) {       /* un carré de c pixels : deux triangles Gouraud, (hg, hd, bg) et (hd, bd, bg) */
    int x1, y1;
    unsigned hg, hd, bg, bd;
    x <<= 4; y <<= 4;
    x1 = x + (c << 4); y1 = y + (c << 4);
    hg = coin[1]; hd = coin[2]; bg = coin[3]; bd = coin[4];
    file3(26);
    GFX_CMD = 0x1000;
    GFX_CMD = x; GFX_CMD = y; GFX_CMD = 0; GFX_CMD = hg;
    GFX_CMD = x1; GFX_CMD = y; GFX_CMD = 0; GFX_CMD = hd;
    GFX_CMD = x; GFX_CMD = y1; GFX_CMD = 0; GFX_CMD = bg;
    GFX_CMD = 0x1000;
    GFX_CMD = x1; GFX_CMD = y; GFX_CMD = 0; GFX_CMD = hd;
    GFX_CMD = x1; GFX_CMD = y1; GFX_CMD = 0; GFX_CMD = bd;
    GFX_CMD = x; GFX_CMD = y1; GFX_CMD = 0; GFX_CMD = bg;
}

void degrades(int c) {             /* sections 3 (c = 8) et 4 (c = 16) */
    int n, k;
    unsigned a;
    for (n = entete3(5); n && !mauvais; n--) {
        bloc(&p3, 5);
        for (k = 0; k < 4; k += 2) {
            lit2(bsrc + k, tmp, bbk);
            coin[k] = tmp[0]; coin[k + 1] = tmp[1];
        }
        lit2(bsrc + 3, tmp, bbk);
        coin[4] = tmp[1];
        a = coin[0];
        if (c == 8) {
            if (!place8(a)) return;
        } else {
            if (a >= 920) { mauvais = 1; return; }
            by = mulhu(a, 1639);           /* a / 40 */
            bx = a - by * 40 << 4;
            by <<= 4;
        }
        degrade(bx, by, c);
    }
}

void blocs8(int quoi) {            /* sections 5 à 7 : niveaux (11 mots), quarts (13), brut (65) ; chaque bloc passe par l'atelier */
    int n, k, taille;
    taille = quoi == 5 ? 11 : quoi == 6 ? 13 : 65;
    V[6] = quoi - 5;
    for (n = entete3(taille); n && !mauvais; n -= k) {
        k = paquet(n, taille, 7);
        if (secb(bsrc, k, bbk)) mauvais = 1;
    }
}

void agrandit3(void) {             /* la bande en cours devient une texture de 64 x 8, agrandie sur ses nmb macroblocs */
    unsigned a, page, x0, y0, x1, y1, u, *q;
    int k, i;
    if (!nmb) return;
    a = (bande & 7) << 9;
    page = atl + 4 + (bande >> 3);
    file3(3);
    GFX_CMD = 0x1503; GFX_CMD = page >> 4; GFX_CMD = page << 12 | a;
    y0 = mulhu(mb0, 1639);
    x0 = (mb0 - y0 * 40) << 8;          /* en 1/16 de pixel */
    y0 <<= 8;
    x1 = x0 + (nmb << 8);
    y1 = y0 + 256;
    u = nmb << 11;                      /* 8 texels par macrobloc, en 1/256 */
    q = quadr;
    q[1] = x0; q[2] = y0; q[5] = 0; q[6] = 0;              /* hg, hd, bg */
    q[7] = x1; q[8] = y0; q[11] = u; q[12] = 0;
    q[13] = x0; q[14] = y1; q[17] = 0; q[18] = 2048;
    q[20] = x1; q[21] = y0; q[24] = u; q[25] = 0;          /* hd, bd, bg */
    q[26] = x1; q[27] = y1; q[30] = u; q[31] = 2048;
    q[32] = x0; q[33] = y1; q[36] = 0; q[37] = 2048;
    file3(38);
    envoie(quadr, 38);
    bande = bande + 1 & NBANDE - 1;
    nmb = 0;
}

void demis(int quoi) {             /* sections 8 à 10 : deux couleurs (7), quarts (13), brut (65), en demi-définition */
    int n, taille;
    unsigned a, *d, *s;
    taille = quoi == 8 ? 7 : quoi == 9 ? 13 : 65;
    for (n = entete3(taille); n && !mauvais; n--) {
        bloc(&p3, taille);
        lit2(bsrc, tmp, bbk);
        a = tmp[0];
        if (a >= 920) { mauvais = 1; return; }
        if (nmb == 8 || a != mb0 + nmb || nmb && a == mulhu(a, 1639) * 40) agrandit3();     /* pas la suite de la bande */
        if (!nmb) mb0 = a;
        GWIN_BANK = atl + 4 + (bande >> 3);
        d = GFX_FENETRE + ((bande & 7) << 9) + (nmb << 3);
        s = bsrc + 1;
        if (quoi == 8) deux64(s, d, bbk);
        else if (quoi == 10) brut64(s, d, bbk);
        else {
            quart64(s, d, bbk);
            quart64(s + 3, d + 4, bbk);
            quart64(s + 6, d + 256, bbk);
            quart64(s + 9, d + 260, bbk);
        }
        nmb++;
    }
}

/* La copie de l'image juste finie : la source des copies et du décalage de la suivante, et de quoi la remettre si la suivante est fausse.
   Faite à la fin, pour que la carte graphique y travaille pendant que le processeur rend la main. */
void garde3(void) {
    cible3(0x0102, 0);
    cible3(0x0100, 1);
    blit3(0, 0, L, H, 0, 0);
}

/* L'image dk, dessinée sur la précédente. */
void decode3(int voir) {
    int dx, dy, x0, y0, l, h;
    unsigned v;
    p3 = ip[dk & NQ - 1];
    cible(f);
    res = 0;
    cible3(0x0102, 1);
    cible3(0x0100, 0);
    reste = mot(&p3);
    if (reste < 11 || reste > 5500) mauvais = 1;
    else {
        v = mot(&p3);
        reste--;
        if (v) {                   /* le décalage de toute l'image : ce qui reste dedans */
            dy = (int)v >> 8;
            dx = (int)(v << 8) >> 8;
            x0 = dx < 0 ? -dx : 0; y0 = dy < 0 ? -dy : 0;
            l = L - (dx < 0 ? -dx : dx); h = H - (dy < 0 ? -dy : dy);
            blit3(x0 + dx, y0 + dy, l, h, x0, y0);
        }
    }
    if (!mauvais) vers_copie();
    etat3(4);                      /* Gouraud seul : ni Z ni mélange */
    if (!mauvais) degrades(8);
    if (!mauvais) degrades(16);
    file3(5);
    GFX_CMD = 0x0102; GFX_CMD = atl >> 4; GFX_CMD = atl << 12; GFX_CMD = 8; GFX_CMD = NSLOT * 8;
    if (!mauvais) blocs8(5);
    if (!mauvais) blocs8(6);
    if (!mauvais) blocs8(7);
    etat3(0);                      /* la texture telle quelle (couleur blanche) */
    nmb = 0;
    if (!mauvais) demis(8);
    if (!mauvais) demis(9);
    if (!mauvais) demis(10);
    if (!mauvais) agrandit3();
    if (reste) mauvais = 1;
    if (mauvais) {                 /* la dernière image juste revient */
        cible3(0x0102, 1);
        cible3(0x0100, 0);
        blit3(0, 0, L, H, 0, 0);
    }
    etat3(3);                      /* l'état que le noyau laisse */
    if (mauvais) { montrer(f); return; }
    dk++;
    garde3();
    if (voir) montrer(f);
}

/* ---- lire, montrer, attendre ---- */
void nomme(void) {                 /* le titre */
    char *p, *q;
    for (p = q = nom; *p; p++) if (*p == '/') q = p + 1;
    cat(cat(tl, q), sans_plein ? " (pas de plein \xE9" "cran)" : mode == ERREUR ? " (erreur)" : mode == FINI ? " (fini)" : pause ? " (pause)" : "");
    titre(f, tl);
}

void ralentit(int m) {
    if (m != prio) NOYAU->priorite(m, cl0h, cl0l);
    prio = m;
}

void silence(void) { AUD_CTRL = 2; }               /* la file garde ses mots */

void debut(void) {                 /* au début du film ; les images de travail sont noires */
    int i;
    AUD_CTRL = 0x82;
    clh = cl0h; cll = cl0l;
    ts = tr = fini_lu = cls = sd_faute = mauvais = coupe = 0;
    ep.s = ep.r = 0;
    ep.o = 256;                    /* l'en-tête */
    avance(&ep, 0);
    ip[0] = ep;
    eph = en = ek = dk = pousse = tms = acc = tard = w = vide = attend_im = 0;
    mode = CHARGE;
    cible(f);
    if (v1) { J[JN] = J[JSAUT] = 0; if (fl & 2) efface_etat(J[JETAT]); }
    if (v3) {                      /* l'image d'avant la première est noire */
        rect(f, 0, 0, L, H, NOIR);
        cible(f);
        V[1] = bande = nmb = 0;
        res = 0;
        garde3();
    } else for (i = 0; i < 2; i++) {
        if (v1) surface(0x0100, pb + PAGES * i, 256, 192);
        else surface(0x0100, pb + PAGES * i, 512, 184);
        pl(3);
        GFX_CMD = 0x0201; GFX_CMD = v1 ? J[0] : 0; GFX_CMD = 0;
    }
    while (GFX_STAT & 2) ;
    apres = 0;
}

unsigned resth0, restl0, horl;     /* horl : ms jouées, sans son */

void repart(void) {
    resth = resth0; restl = restl0;
    horl = 0;
    debut();
}

/* L'image k est éclairée, et son moment est venu. Un balayage dure 131 mots de son : avec un seul seuil, les tours tomberaient tantôt
   juste avant, tantôt juste après, et les images resteraient 1, 2 ou 3 balayages. Deux seuils, plus écartés que 131 mots : tôt (1 balayage
   et demi d'avance) si l'image d'avant a déjà eu deux balayages, sinon tard. */
int due(unsigned k, int tot) {
    if (k == ek) return 0;
    if (avec_son) return (int)(pousse - (AUD_STAT & 0x7FF) - du[k & NQ - 1]) >= (tot ? -200 : -40);
    return (int)(horl - du[k & NQ - 1]) >= (tot ? -25 : -5);
}

/* Un pixel de (x0, y0) - (x1, y1) se voit-il encore sous les fenêtres i, i + 1... de t ? */
int voit(int *t, int i, int n, int x0, int y0, int x1, int y1) {
    int a, b, c, d, *q;
    if (x0 >= x1 || y0 >= y1) return 0;
    for (; i < n; i++) {
        q = t + 6 * i;
        if (q[5] != -1 && q[5] != bureau()) continue;
        a = q[1]; b = q[2]; c = a + q[3]; d = b + q[4];
        if (a >= x1 || b >= y1 || c <= x0 || d <= y0) continue;
        if (b > y0 && voit(t, i + 1, n, x0, y0, x1, b)) return 1;
        if (d < y1 && voit(t, i + 1, n, x0, d, x1, y1)) return 1;
        if (b < y0) b = y0;
        if (d > y1) d = y1;
        return voit(t, i + 1, n, x0, b, a, d) || voit(t, i + 1, n, c, b, x1, d);
    }
    return 1;
}

int visible(void) {
    int t[6 * 20], n, i, x, y;
    n = fenetres(t, 20);
    for (i = 0; i < n && t[6 * i] != f; i++) ;
    if (i == n || t[6 * i + 5] != -1 && t[6 * i + 5] != bureau()) return 0;
    x = t[6 * i + 1] + (t[6 * i + 3] - L >> 1);
    y = t[6 * i + 2] + t[6 * i + 4] - H - 5;       /* la bordure du bas fait 5 points, comme celles des côtés */
    return voit(t, i + 1, n, x < 0 ? 0 : x, y < 0 ? 0 : y,
                x + L > ecran_large() ? ecran_large() : x + L, y + H > ecran_haut() ? ecran_haut() : y + H);
}

void termine(int m) {
    mode = m;
    if (m == ERREUR) AUD_CTRL = 0x80;
    ralentit(0);
    nomme();
}

void lit_un_peu(int dt) {          /* plus l'anneau est vide, plus on lit ; 0,8 ms par secteur */
    int plein_, n;
    plein_ = ts - ip[dk & NQ - 1].s;
    n = plein_ >= PLEIN ? dt >> 1 : plein_ >= 224 ? dt * 11 >> 4 : dt;
    if (n < 8) n = 8;
    if (n > 32) n = 32;
    if (n > nsec - plein_) n = nsec - plein_;
    if (n >= 8 || !resth && restl < 8) remplit(n);
}

int tms_avant, depuis;              /* depuis : balayages depuis la dernière image montrée */
void tour(void) {                  /* une image de l'écran */
    int dt, n, voir, reste;
    dt = ms() - tms_avant;
    tms_avant += dt;
    if (dt > 40 || dt < 0) dt = 40;                /* un programme a gardé la main : la vidéo l'a attendu */
    if (mode == FINI && !(AUD_STAT & 0x7FF) && ++vide == 2) AUD_CTRL = 0x80;       /* le dernier mot de son est joué lui aussi */
    if (mode > JOUE) return;
    if (mode == JOUE && avec_son && !(AUD_STAT & 0x7FF)) { silence(); attend_im = 1; }
    eclaire();
    if (mode == JOUE) {
        if (!attend_im) AUD_CTRL = 3;              /* à chaque tour : PLAY.IMX ou FILM.IMX ont pu l'arrêter */
        horl += dt;
        depuis++;
        if (v3) lit_un_peu(dt);                    /* lire d'abord : la carte graphique finit pendant ce temps la composition et l'échange */
        for (n = voir = 0; !voir && !mauvais && due(dk, depuis > 1); n++) {
            voir = !due(dk + 1, 0) || n > 1 && ms() - tms_avant > 30;          /* en retard : on rattrape, 30 ms par tour */
            if (v3) decode3(voir); else if (v1) decode1(voir); else decode(voir);
        }
        if (n) depuis = 0;
        if (attend_im && (dk == nimg || dk != ek && !due(dk, 0))) { attend_im = 0; AUD_CTRL = 3; }
        if (n > 1) { if ((tard += 60) > 240) tard = 240; }         /* le retard dure : 1 tour sur 8 aux autres */
        else if (tard) tard--;
    }
    if (dk == nimg) { termine(FINI); return; }
    if (!v3 || mode != JOUE) lit_un_peu(dt);
    eclaire();
    if (sd_faute || mauvais) { termine(ERREUR); return; }
    if (coupe && ek == dk || fini_lu && ek == dk && (eph != 1 || !dispo(&ep))) {
        if (v3 && avec_son) {      /* IMV3 : d'abord le son qui attend dans la file, et son dernier mot (comme à la fin) */
            if (AUD_STAT & 0x7FF) { AUD_CTRL = 3; vide = 0; return; }
            if (++vide < 2) return;
        }
        termine(ERREUR);
        return;
    }
    reste = ts - ip[dk & NQ - 1].s;
    if (mode == CHARGE) {
        ralentit(2);
        if (reste >= PLEIN || fini_lu) mode = JOUE;
    } else if (!fini_lu && ek == dk && (AUD_STAT & 0x7FF) < 32) {  /* plus rien d'avance : on s'arrête net */
        silence();
        mode = CHARGE;
    } else {
        n = fini_lu || reste >= 224 ? 0 : reste >= 112 ? 1 : reste >= 56 ? 2 : 3;
        reste = !tard ? 0 : tard <= 120 ? 1 : 2;
        ralentit(n > reste ? n : reste);
    }
}

void regle(void) {                 /* après un changement de pause ou de cachee */
    if (mode > JOUE) return;
    if (pause || cachee) { silence(); ralentit(0); }
    tms_avant = ms();
}

void plein_ecran(void) {
    unsigned k;
    if (v3) { sans_plein = 60; nomme(); return; }  /* FILM.IMX ne lit pas IMV3 : F ne fait rien, le titre le dit une seconde */
    if (mode <= JOUE) pause = 1;
    regle();
    k = pousse - (AUD_STAT & 0x7FF);
    cat(cat(tl, v1 ? "PLAY.IMX " : "FILM.IMX "), nom);
    plein(tl, sortie, 160);
    if (mode <= JOUE) {            /* les mots qui attendaient dans la file y retournent */
        AUD_CTRL = 0x82;
        for (; k != pousse; k++) AUD_DATA = hist[k & 2047];
    } else AUD_CTRL = 0x80;
    nomme();
}

/* « video CHEMIN/NOM » : on va dans CHEMIN (FILM.IMX ne connaît que le dossier courant), nom ne garde que NOM */
int ouvre(void) {
    char *p, *q;
    int i, t[3];
    for (p = nom, q = 0; *p; p++) {
        if (*p >= 'a' && *p <= 'z') *p -= 32;
        if (*p == '/') q = p;
    }
    if (q) {
        *q = 0;
        if (changer_dossier(q == nom ? "/" : nom)) return 0;
        for (p = nom, q++; *p++ = *q++; ) ;
    }
    if (fichier_op(4, nom, t) || t[2] & 0x10 || !ouvrir(nom)) return 0;
    cl0l = FS_CL[0];
    cl0h = FS_CL[1];
    resth0 = (unsigned)t[0] >> 9;                  /* sans un dernier secteur incomplet (voir prepare()) */
    restl0 = t[0] << 7 | (unsigned)t[1] >> 9;
    enmoins = t[1] >> 1 & 255;
    for (i = 0; i < 256 && !apific(7, (int *)sec + i, 0, 256 - i) && nbfic; i += nbfic) ;
    return i == 256 ? 1 : -1;
}

unsigned cga[16] = { 0, 0x00A, 0x0A0, 0x0AA, 0xA00, 0xA0A, 0xA50, 0xAAA, 0x555, 0x55F, 0x5F5, 0x5FF, 0xF55, 0xF5F, 0xFF5, 0xFFF };

unsigned rgb(unsigned c) {         /* 4 bits par canal -> RGB565 */
    unsigned a, b;
    a = c >> 8 & 15; b = c >> 4 & 15; c &= 15;
    return (a << 1 | a >> 3) << 11 | (b << 2 | b >> 2) << 5 | c << 1 | c >> 3;
}

int regle1(void) {                 /* l'en-tête d'un IMV1 : 0, un genre qu'on ne connaît pas */
    int i, n;
    n = fl & 4;
    if (fl & ~31 || sec[3] != 256 || sec[4] != (n ? 144 : 192) || (n ? fl & 2 : fl & 24)) return 0;
    np = n ? 3 : fl & 2 ? 2 : 1;
    J = jt();
    for (i = 0; i < 16; i++) J[i] = rgb(fl & 8 ? sec[16 + i] : cga[i]);
    if (!(fl & 6)) {               /* deux couleurs : le fond et l'encre du mot 10 */
        J[0] = rgb(cga[sec[10] >> 4 & 15]);
        J[1] = rgb(cga[sec[10] & 15]);
    }
    J[JSH] = n ? 2 : fl & 2 ? 0 : 4;
    ncol = 4;
    cote = n ? 160 : 120;
    xg = n ? 0 : 80;
    bas = n ? 16 : 64;
    return 1;
}

int faute(char *s) { cat(cat(cat(tl, nom), " : "), s); puts(tl); return 1; }

int prepare(void) {                /* le fichier, la priorité, la fenêtre et sa mémoire ; 0 si tout va bien */
    unsigned adr[2], a;
    int i;
    i = ouvre();
    if (!i) return faute("fichier introuvable");
    v1 = sec[1] == 0x5631;
    v3 = sec[1] == 0x5633;
    fl = sec[9];
    if (i < 0 || sec[0] != 0x494D || !v1 && !v3 && sec[1] != 0x5632 || sec[2] != 1 || sec[5] < 1 || sec[5] > 60 || !(sec[7] | sec[8])
        || (v1 ? !regle1() : sec[3] != (v3 ? L : 320) || sec[4] != (v3 ? H : 180))
        || v3 && (sec[5] > 30 || sec[6] != 15750)) return faute("pas une vid\xE9o");
    if ((v1 || v3) && enmoins) {   /* on lira aussi le dernier secteur, jusqu'à la fin du fichier */
        enmoins = 256 - enmoins;
        if (!++restl0) resth0++;
    } else enmoins = 0;
    fps = sec[5];
    nimg = sec[8] ? 65535u : sec[7];
    avec_son = sec[9] & 1;
    if (NOYAU->priorite(0, cl0h, cl0l)) return faute("une vid\xE9o joue d\xE9j\xE0");
    prio = 0;
    f = fenetre(nom, L, H);
    if (f < 0) return faute("plus de place pour une fen\xEAtre");
    if (!cacher(f, v3 ? 2 : 1, adr)) {
        fermer_fenetre(f);
        return faute("m\xE9moire de la carte graphique pleine : ferme une fen\xEAtre");
    }
    sh = adr[0]; sl = adr[1];
    a = sl + 0x8400;               /* l'image cachée : 640 x 360 = 0x38400 mots plus loin */
    pb = (sh + 3 + (a < sl)) << 4 | a >> 12;
    if (a & 0xFFF) pb++;
    if (v3) {                      /* la copie de l'image d'avant (57 pages), puis l'atelier (8 pages) */
        prf = pb;
        atl = pb + PREF;
        V = vs();
        V[2] = atl;
    }
    for (i = 0; i < 14; i++) bq[i] = banque(i);
    moi = BANK0;
    if (v1) {
        J[JMOI] = moi;
        J[JETAT] = bq[13];
        if (fl & 2) nsec = NSEC - 32;
    }
    prepare_quads();
    for (i = 0; i < 38; i++) quadr[i] = 0;
    quadr[0] = quadr[19] = 0x1600;                 /* deux TRI_TEX */
    for (i = 4; i < 19; i += 6) quadr[i] = quadr[i + 19] = 0xFFFF;
    rect(f, 0, 0, L, H, NOIR);
    montrer(f);
    images(f, 1);
    repart();
    nomme();
    tms_avant = ms();
    return 0;
}

int main(void) {
    struct evt e;
    int n, v;
    if (version() < 0x0E01) { puts("video : il faut le noyau 0e01"); return 1; }
    if (!lire_arguments(nom, 64)) { puts("usage : video FICHIER.IMV &"); return 1; }
    if (prepare()) return 1;
    n = 0;
    while (evenement(f, &e) != FERMER) {
        if (e.type == IMAGE) {
            if (!(++n & 7) && (v = !visible()) != cachee) { cachee = v; regle(); }
            if (sans_plein && !--sans_plein) nomme();
            if (!pause && !cachee) tour();
        } else if (e.type == TOUCHE) {
            if (e.touche == T_ECHAP) break;
            if (e.touche == ' ') {
                if (mode > JOUE) { pause = 0; repart(); } else pause = !pause;
                regle();
                nomme();
            } else if (e.touche == 'f' || e.touche == 'F') plein_ecran();
        }
    }
    AUD_CTRL = 0x80;
    fermer_fenetre(f);
    return 0;
}
