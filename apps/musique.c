/* musique.c : MUSIQUE.IRX, le lecteur de musique (rapport 37). « musique [CHEMIN/][NOM.WAV] », un clic dans « Médias » ou dans
   « Fichiers ». La lecture et le son suivent apps/video.c (rapport 26 §4) :

     microSD --remplit()--> l'anneau (les 14 banques de la place, 448 secteurs)
     l'anneau --alimente()--> 256 échantillons mono de 16 bits (dans la banque du code)
     --reech()--> tampon[] (2 048 mots de 2 échantillons de 8 bits, 15 750 Hz) --pousse()--> la file de son
   Rien ne reste ouvert sur la microSD d'un tour à l'autre. tampon[] garde les 1 024 derniers mots donnés à la file : après une
   pause, ou si un autre programme a touché à AUD_CTRL, ceux qu'elle n'avait pas joués lui sont rendus.

   ---- La conversion, au mot près ----
   F = fréquence du fichier (8 000 à 48 000). Échantillon m(i) de la trame i, sur 16 bits signés :
     16 bits : L (petit-boutiste) ; en stéréo floor((L + R) / 2).
     8 bits  : (octet - 128) x 256 ; en stéréo floor((L + R) / 2) de ces deux valeurs.
   N = trames entières présentes = min(taille de « data », taille du fichier - début de « data ») div octets par trame.
   Échantillons joués : floor(N x 15750 / F). Le n-ième, y(n), est un entier exact de 16 bits signés :
     F >= 15 750 : la moyenne de ce que le fichier joue pendant [n / 15750, (n + 1) / 15750[. En 1/15750 de trame, la trame i
       couvre [15750 i, 15750 (i + 1)[ et l'échantillon [n F, (n + 1) F[ :
       y(n) = floor( somme des m(i) x longueur commune / F ). (F = 15 750 : y(n) = m(n).)
     F < 15 750 : interpolation linéaire. p = n F, i = p div 15750, r = p mod 15750 :
       y(n) = floor( (m(i) x (15750 - r) + m(i + 1) x r) / 15750 ), avec m(N) = m(N - 1).
     floor : vers moins l'infini.
   Tramage (l'erreur du précédent ajoutée au suivant) : e = 0 au début du fichier et après un saut ;
       v = min(y(n) + e, 32767) ; octet = floor(v / 256) + 128 ; e = v - 256 x floor(v / 256) (de 0 à 255).
   Mot envoyé à AUD_DATA : octet(2k) x 256 + octet(2k + 1) ; un dernier échantillon seul est suivi de 0x80.
   Un saut (flèches, barre) va à une seconde entière s : n repart de 15 750 s, la trame s x F, e = 0, les mots s'apparient à partir
   de là. Le résultat est celui du fichier entier à partir de cet échantillon, au tramage près.

   ---- La fenêtre : « Musique », 400 x 260 à l'ouverture, étirable (400 x 220 au moins) ----
   Positions dans la zone utile ; L x H sa taille.
     y 0-19     fond GRIS : le nom du fichier en (8, 2), suivi de « (pause) », « (fini) » ou rien ; à droite, fini en x = L - 8, le
                temps « m:ss / m:ss » (écoulé / total, secondes entières ; rien sans morceau). Sans morceau : « Musique ».
     y 20-35    fond GRIS : la barre x 8 à L - 9, y 23-32, blanche à bord noir, remplie en BLEU de (L - 16) x écoulé div total.
                Clic (y 20-35) : seconde (x - 8) x total div (L - 16).
     y 36-99    fond NOIR : la forme du son, vert 0x07E0, (L - 16) div 3 colonnes de 2 px à partir de x = 8, une par mot (2
                échantillons), redessinée 20 fois par seconde pendant la lecture. Un message la remplace : texte BLANC en (8, 60).
     y 102      la liste, fond BLANC, lignes de 16 px, (H - 130) div 16 lignes : les .WAV du dossier, par ordre des codes. Ligne
                choisie : fond SOMBRE, texte BLANC. Le morceau chargé est précédé de « » ». x >= L - 8 : ascenseur (un clic monte ou
                descend d'une page).
     y H-24     boutons blancs à bord noir, 20 px de haut : « Préc. » (x 8-55), « Jouer » ou « Pause » (60-123), « Suiv. » (128-175),
                « - » (180-203), « + » (208-231), « Rép. tout », « Rép. un » ou « Rép. rien » (236-315) ; puis « vol 8 » en (324, H-22).
   Gestes : clic sur une ligne, ou Entrée : jouer ce morceau. Espace : pause, reprise (ou jouer le choisi). Flèches gauche, droite :
   -5 s, +5 s. N, P : suivant, précédent (en boucle). + (ou =), -, molette : volume 1 à 8 (AUD_CTRL[6:4] = 8 - volume ; 8 au
   départ). R : répéter tout (au départ), un, rien. Haut, bas, Page haut, Page bas : choisir. Échap ou « Fermer » : fermer.
   À la fin : « tout » le suivant (après le dernier, le premier) ; « un » le même ; « rien » le suivant, et arrêt après le dernier.
   Cachée, la musique continue. En pause, le programme rend sa place de lecteur (priorite(-1)) et coupe l'ampli.
   Messages : « le son est pris par un autre programme », « format non reconnu », « fichier introuvable », « erreur de lecture »,
   « aucun .WAV ici ». Sur la sortie : « musique : il faut le noyau 0f01 », « musique : plus de place pour une fenêtre ». */
#include "irx.h"
#include "plus.h"
#include "im1.h"

enum { NSEC = 448, NM = 256, NT = 2048, AVANCE = 1023, SORTIE_F = 15750, PAR_SEC = 7875 };
enum { MAXE = 160, NNOM = 13 };
enum { ARRET = 0, JOUE, PAUSE, FINI };
enum { YB = 20, YF = 36, HF = 64, YL = 102 };
/* l'état du changement de fréquence, partagé avec reech() */
enum { SPT = 0, SFIN, SREM, SNEED, SALO, SAHI, SE, SDEMI, SWR, SNB, SDEN, SNUM, SP, SR, SD, SMODE, NS };

#define FS_SH  (*(unsigned *)0x7EA1)      /* la géométrie de la carte, chez le moniteur (comme apps/video.c) */
#define FS_FAT ((unsigned *)0x7EA3)
#define FS_DAT ((unsigned *)0x7EA7)
#define FS_CL  ((unsigned *)0x7EC8)

struct long32 { unsigned h, l; };
struct pos { unsigned s; int r; unsigned o; };   /* un mot du fichier : secteur (compté sans fin), sa place dans l'anneau, mot */

int f = -1, L = 400, H = 260;

/* ---- la liste ---- */
char noms[MAXE][NNOM];
int ne, haut, sel, cour = -1;      /* cour : la ligne du morceau chargé, -1 s'il n'est pas dans la liste */

/* ---- le morceau ---- */
char morceau[NNOM];                /* vide : aucun */
int etat, repete;                  /* repete : 0 tout, 1 un, 2 rien */
int volume = 8;
char *msg;
unsigned F;                        /* sa fréquence */
int voies, bits, taille_bloc;      /* octets par trame : 1, 2 ou 4 */
struct long32 debut_d, nf, nsor, taille_f;   /* le début de « data », les trames, les échantillons joués, la taille du fichier */
unsigned total;                    /* secondes */

/* ---- le fichier et l'anneau (comme video.c) ---- */
int bq[14], moi;
unsigned ts;                       /* secteurs lus depuis le dernier saut */
int tr, fini_lu;
struct long32 reste_s;             /* secteurs du fichier pas encore lus */
struct long32 ic;                  /* le rang du cluster en cours dans le fichier */
/* les repères : le cluster de rang i x 2^jalon, noté au passage, pour ne pas repartir du début de la chaîne à chaque saut */
unsigned rep_h[64], rep_l[64];
int nrep, jalon;
unsigned clh, cll, cl0h, cl0l;
int cls;
unsigned fat[256], fah, fal, sec[256];
int fok, sd_faute;
struct pos ep;                     /* le prochain mot à convertir */
int demi;                          /* 8 bits mono : 1, on en est à l'octet bas du mot */
unsigned bout[2], tmp[2];
struct long32 reste_n, reste_o;    /* trames pas encore converties, échantillons pas encore produits */
struct long32 lu_k;                /* l'en-tête : le secteur du fichier qui est dans sec (si sec_ok) */
int sec_ok;

/* ---- la sortie ---- */
int S[NS];
unsigned tampon[NT];               /* les mots produits (S[SWR]) et donnés à la file (rd) */
unsigned rd;
unsigned sb;                       /* la seconde du dernier saut */
unsigned secp, remp;               /* mots donnés à la file depuis : secondes entières et reste (7 875 mots par seconde) */
int niveau;                        /* mots dans la file après le dernier envoi */
int ctrl = 0x80;                   /* ce qu'on a écrit dans AUD_CTRL */
int vide;                          /* tours depuis que tout est joué */
int prio = -2;
int cachee, compteur, vu_t = -1;   /* vu_t : le temps écrit à l'écran */
unsigned *M;                       /* les 256 échantillons mono (u = m + 32768), dans la banque du code */
int *mbk;                          /* la banque vue par les boucles de mélange */

/* ---- les boucles en assembleur ----
   Les mélangeurs lisent l'anneau dans la fenêtre 0xA000 (la banque mbk) et écrivent dans M, dans la banque du code : ni la pile ni les
   variables ne sont là pendant ce temps. La banque du programme se retrouve à partir de n'importe laquelle des siennes (video.c). */
unsigned *tampon_m(void);
void sd_vers(unsigned *d, int bk);                          /* un secteur de la microSD */
void lit2(unsigned *src, unsigned *d, int bk);              /* deux mots, vers une variable */
void m16s(unsigned *src, unsigned *d, int n);               /* n trames de 16 bits stéréo */
void m16m(unsigned *src, unsigned *d, int n);               /* n trames de 16 bits mono */
void m8s(unsigned *src, unsigned *d, int n);                /* n trames de 8 bits stéréo */
void m8m(unsigned *src, unsigned *d, int n);                /* n MOTS de 8 bits mono : 2 n trames */
void reech(int *s);                /* produit S[SNB] octets au plus, jusqu'à épuiser M (S[SPT] à S[SFIN]) */
asm(".func mbuf\n"
"        .space 257\n"
".func _tampon_m\n"
"        LI   R1,mbuf\n"
"        RET\n"
".func _sd_vers\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,0xF060\n"
"        SW   R2,0(R7)\n"
"        LI   R3,0xF050\n"
"        LI   R4,256\n"
"        ADD  R4,R4,R1\n"
"mu_sdv1:   LW   R5,2(R3)\n"
"        TST  R5\n"
"        BNE  mu_sdv1\n"
"        LW   R5,3(R3)\n"
"        SW   R5,0(R1)\n"
"        INC  R1\n"
"        CMP  R1,R4\n"
"        BNE  mu_sdv1\n"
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
"        J    rends\n"
/* entrée commune des mélangeurs : R1 la source, R2 la destination, R3 la fin de la destination */
".func _m16s\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,_mbk\n"
"        LW   R4,0(R7)\n"
"        LI   R7,0xF060\n"
"        SW   R4,0(R7)\n"
"        ADD  R3,R3,R2\n"
"mu_ms1:    LW   R4,0(R1)\n"
"        SLLI R7,R4,8\n"
"        SRLI R4,R4,8\n"
"        ADD  R4,R4,R7\n"
"        LW   R5,1(R1)\n"
"        SLLI R7,R5,8\n"
"        SRLI R5,R5,8\n"
"        ADD  R5,R5,R7\n"
"        AND  R7,R4,R5\n"
"        SLLI R7,R7,15\n"
"        SRLI R7,R7,15\n"
"        SRAI R4,R4,1\n"
"        SRAI R5,R5,1\n"
"        ADD  R4,R4,R5\n"
"        ADD  R4,R4,R7\n"
"        LI   R5,0x8000\n"
"        XOR  R4,R4,R5\n"
"        SW   R4,0(R2)\n"
"        ADDI R1,R1,2\n"
"        INC  R2\n"
"        CMP  R2,R3\n"
"        BLTU mu_ms1\n"
"        J    rends\n"
".func _m16m\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,_mbk\n"
"        LW   R4,0(R7)\n"
"        LI   R7,0xF060\n"
"        SW   R4,0(R7)\n"
"        ADD  R3,R3,R2\n"
"        LI   R5,0x8000\n"
"mu_mm1:    LW   R4,0(R1)\n"
"        SLLI R7,R4,8\n"
"        SRLI R4,R4,8\n"
"        ADD  R4,R4,R7\n"
"        XOR  R4,R4,R5\n"
"        SW   R4,0(R2)\n"
"        INC  R1\n"
"        INC  R2\n"
"        CMP  R2,R3\n"
"        BLTU mu_mm1\n"
"        J    rends\n"
".func _m8s\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,_mbk\n"
"        LW   R4,0(R7)\n"
"        LI   R7,0xF060\n"
"        SW   R4,0(R7)\n"
"        ADD  R3,R3,R2\n"
"mu_hs1:    LW   R4,0(R1)\n"
"        SRLI R5,R4,8\n"
"        SLLI R4,R4,8\n"
"        SRLI R4,R4,8\n"
"        ADD  R4,R4,R5\n"
"        SLLI R4,R4,7\n"
"        SW   R4,0(R2)\n"
"        INC  R1\n"
"        INC  R2\n"
"        CMP  R2,R3\n"
"        BLTU mu_hs1\n"
"        J    rends\n"
".func _m8m\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LI   R7,_mbk\n"
"        LW   R4,0(R7)\n"
"        LI   R7,0xF060\n"
"        SW   R4,0(R7)\n"
"        ADD  R3,R3,R3\n"
"        ADD  R3,R3,R2\n"
"mu_hm1:    LW   R4,0(R1)\n"
"        SRLI R5,R4,8\n"
"        SLLI R5,R5,8\n"
"        SW   R5,0(R2)\n"
"        SLLI R4,R4,8\n"
"        SW   R4,1(R2)\n"
"        INC  R1\n"
"        ADDI R2,R2,2\n"
"        CMP  R2,R3\n"
"        BLTU mu_hm1\n"
"        J    rends\n");
/* Le changement de fréquence. R1 : l'état ; R4, R5 : la somme (poids faible, poids fort).
   La somme vaut Σ u x poids, les poids faisant D : q = floor(somme / D) = y + 32768. Elle est estimée par
   ((somme >> t) x R) >> 15, R = floor((2^(15 + t) - 1) / D), t = le nombre de bits de D, P = 2^(16 - t) ; puis corrigée. */
asm(".func _reech\n"
"        ADDI R6,R6,-3\n"
"        SW   R4,0(R6)\n"
"        SW   R5,1(R6)\n"
"        SW   R7,2(R6)\n"
"        LW   R4,4(R1)\n"
"        LW   R5,5(R1)\n"
"        LW   R7,15(R1)\n"
"        TST  R7\n"
"        BNE  mu_rmonte\n"
/* descendre : la moyenne. rem : ce qui reste de la trame en cours ; need : ce qu'il manque à l'échantillon */
"mu_rin:    LW   R2,0(R1)\n"
"        LW   R7,1(R1)\n"
"        CMP  R2,R7\n"
"        BGEU mu_rfin\n"
"        LW   R2,0(R2)\n"
"        LW   R3,2(R1)\n"
"        LW   R7,3(R1)\n"
"        CMP  R7,R3\n"
"        BLTU mu_rpart\n"
"        SUB  R7,R7,R3\n"      /* la trame finit dans cet échantillon */
"        SW   R7,3(R1)\n"
"        MUL  R7,R2,R3\n"
"        ADD  R4,R4,R7\n"
"        BGEU mu_rin1\n"
"        INC  R5\n"
"mu_rin1:   MULHU R7,R2,R3\n"
"        ADD  R5,R5,R7\n"
"        LW   R7,10(R1)\n"
"        SW   R7,2(R1)\n"
"        LW   R7,0(R1)\n"
"        INC  R7\n"
"        SW   R7,0(R1)\n"
"        LW   R7,3(R1)\n"
"        TST  R7\n"
"        BNE  mu_rin\n"
"        B    mu_rdiv\n"
"mu_rpart:  SUB  R3,R3,R7\n"      /* l'échantillon finit dans cette trame */
"        SW   R3,2(R1)\n"
"        MUL  R3,R2,R7\n"
"        ADD  R4,R4,R3\n"
"        BGEU mu_rpa1\n"
"        INC  R5\n"
"mu_rpa1:   MULHU R7,R2,R7\n"
"        ADD  R5,R5,R7\n"
"        B    mu_rdiv\n"
/* monter : entre a (S[SNEED]) et la suivante, au point r (S[SREM]) */
"mu_rmonte: LW   R2,0(R1)\n"
"        LW   R7,1(R1)\n"
"        CMP  R2,R7\n"
"        BGEU mu_rfin\n"
"        LW   R2,0(R2)\n"
"        LW   R3,2(R1)\n"
"        MUL  R4,R2,R3\n"
"        MULHU R5,R2,R3\n"
"        LW   R7,10(R1)\n"
"        SUB  R7,R7,R3\n"
"        LW   R2,3(R1)\n"
"        MUL  R3,R2,R7\n"
"        MULHU R7,R2,R7\n"
"        ADD  R4,R4,R3\n"
"        BGEU mu_rmo1\n"
"        INC  R5\n"
"mu_rmo1:   ADD  R5,R5,R7\n"
/* diviser R5:R4 par D */
"mu_rdiv:   LW   R7,12(R1)\n"
"        MUL  R2,R5,R7\n"
"        MULHU R3,R4,R7\n"
"        ADD  R2,R2,R3\n"
"        LW   R7,13(R1)\n"
"        MULHU R2,R2,R7\n"
"        ADD  R2,R2,R2\n"      /* q estimé, jamais trop grand */
"        LW   R3,14(R1)\n"
"        MUL  R7,R2,R3\n"
"        SUB  R4,R4,R7\n"
"        BGEU mu_rdv1\n"
"        DEC  R5\n"
"mu_rdv1:   MULHU R7,R2,R3\n"
"        SUB  R5,R5,R7\n"
"mu_rdv2:   TST  R5\n"
"        BNE  mu_rdv3\n"
"        CMP  R4,R3\n"
"        BLTU mu_rdv5\n"
"mu_rdv3:   INC  R2\n"
"        SUB  R4,R4,R3\n"
"        BGEU mu_rdv2\n"
"        DEC  R5\n"
"        B    mu_rdv2\n"
/* le tramage */
"mu_rdv5:   LW   R7,6(R1)\n"
"        ADD  R2,R2,R7\n"
"        BGEU mu_rtr1\n"
"        LI   R2,0xFFFF\n"
"mu_rtr1:   SLLI R7,R2,8\n"
"        SRLI R7,R7,8\n"
"        SW   R7,6(R1)\n"
"        SRLI R2,R2,8\n"
/* deux octets par mot ; DEMI = le premier (en haut) + 1, ou 0 */
"        LW   R7,7(R1)\n"
"        TST  R7\n"
"        BNE  mu_rmot\n"
"        SLLI R2,R2,8\n"
"        INC  R2\n"
"        SW   R2,7(R1)\n"
"        B    mu_rsuite\n"
"mu_rmot:   DEC  R7\n"
"        ADD  R7,R7,R2\n"
"        SW   R0,7(R1)\n"
"        LW   R3,8(R1)\n"
"        SLLI R2,R3,5\n"
"        SRLI R2,R2,5\n"
"        INC  R3\n"
"        SW   R3,8(R1)\n"
"        LI   R3,_tampon\n"
"        SWX  R7,R3,R2\n"
"mu_rsuite: LW   R7,15(R1)\n"
"        TST  R7\n"
"        BNE  mu_ravance\n"
"        LW   R7,11(R1)\n"
"        SW   R7,3(R1)\n"
"        LI   R4,0\n"
"        LI   R5,0\n"
"        LW   R7,9(R1)\n"
"        DEC  R7\n"
"        SW   R7,9(R1)\n"
"        TST  R7\n"
"        BNE  mu_rin\n"
"        B    mu_rfin\n"
"mu_ravance:\n"                    /* r += num ; r >= den : la trame suivante */
"        LW   R7,2(R1)\n"
"        LW   R3,11(R1)\n"
"        ADD  R7,R7,R3\n"
"        LW   R3,10(R1)\n"
"        CMP  R7,R3\n"
"        BLTU mu_rav1\n"
"        SUB  R7,R7,R3\n"
"        LW   R2,0(R1)\n"
"        LW   R3,0(R2)\n"
"        SW   R3,3(R1)\n"
"        INC  R2\n"
"        SW   R2,0(R1)\n"
"mu_rav1:   SW   R7,2(R1)\n"
"        LW   R7,9(R1)\n"
"        DEC  R7\n"
"        SW   R7,9(R1)\n"
"        TST  R7\n"
"        BNE  mu_rmonte\n"
"mu_rfin:   SW   R4,4(R1)\n"
"        SW   R5,5(R1)\n"
"        LW   R4,0(R6)\n"
"        LW   R5,1(R6)\n"
"        LW   R7,2(R6)\n"
"        ADDI R6,R6,3\n"
"        RET\n");

char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

char *nombre(char *d, unsigned n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}

/* ---- des nombres de 32 bits ---- */
void ajoute32(struct long32 *a, unsigned n) { a->l += n; if (a->l < n) a->h++; }

void ote32(struct long32 *a, unsigned n) { if (a->l < n) a->h--; a->l -= n; }

int moins32(struct long32 *a, struct long32 *b) { return a->h < b->h || a->h == b->h && a->l < b->l; }

void sous32(struct long32 *a, struct long32 *b) {    /* a -= b */
    a->h -= b->h + (a->l < b->l);
    a->l -= b->l;
}

int nul32(struct long32 *a) { return !(a->h | a->l); }

/* (h x 65536 + l) div d, avec h < d */
unsigned div32(unsigned h, unsigned l, unsigned d) {
    int i, c;
    for (i = 0; i < 16; i++) {
        c = h >> 15;
        h = h << 1 | l >> 15;
        l <<= 1;
        if (c || h >= d) { h -= d; l |= 1; }
    }
    return l;
}

void fois32(struct long32 *r, unsigned a, unsigned b) { r->h = mulhu(a, b); r->l = a * b; }

/* ---- la carte SD (comme video.c) ---- */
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
    if (c == 12) sd_x(0xFF);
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
                if (++tr == NSEC) tr = 0;
                ts++;
            }
            while (SD_STATUS & 1) ;
            r = SD_WLAST;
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

void secteur_du_cluster(unsigned *h, unsigned *l) {   /* le secteur (compte de la carte) du secteur cls du cluster en cours */
    unsigned a, b, c;
    int i;
    a = clh - (cll < 2);
    b = cll - 2;
    for (i = FS_SH; i; i--) { a = a << 1 | b >> 15; b <<= 1; }
    c = b + FS_DAT[0];
    a += FS_DAT[1] + (c < b);
    b = c + cls;
    a += b < c;
    *h = a;
    *l = b;
}

void note_repere(void) {           /* ic vient d'avancer d'un cluster */
    if (!(ic.l & (1u << jalon) - 1) && (ic.h << 16 - jalon | ic.l >> jalon) == nrep && nrep < 64) {
        rep_h[nrep] = clh;
        rep_l[nrep++] = cll;
    }
}

/* Se placer au secteur k du fichier (cls < taille d'un cluster après) ; 0 : la chaîne est trop courte */
int place_secteur(struct long32 *k) {
    struct long32 c, r;
    int i;
    c.h = k->h; c.l = k->l;
    for (i = FS_SH; i; i--) { c.l = c.l >> 1 | c.h << 15; c.h >>= 1; }
    i = c.h << 16 - jalon | c.l >> jalon;              /* le repère d'avant c, le plus proche */
    if (i >= nrep) i = nrep - 1;
    r.h = (unsigned)i >> 16 - jalon;
    r.l = i << jalon;
    if (moins32(&c, &ic) || moins32(&ic, &r)) {
        clh = rep_h[i]; cll = rep_l[i]; ic.h = r.h; ic.l = r.l;
    }
    while (moins32(&ic, &c)) {
        if (!suivant(&clh, &cll)) return 0;
        ajoute32(&ic, 1);
        note_repere();
    }
    cls = k->l & (1 << FS_SH) - 1;
    return 1;
}

/* Au plus n secteurs du fichier vers l'anneau, qui a la place : une commande par suite de clusters voisins */
void remplit(int n) {
    unsigned h, l, a, b;
    int m, i, spc;
    spc = 1 << FS_SH;
    while (n > 0 && !fini_lu) {
        if (!reste_s.h && reste_s.l < n) n = reste_s.l;
        if (!n) { fini_lu = 1; return; }
        if (cls == spc) {
            if (!suivant(&clh, &cll)) { fini_lu = 1; return; }
            ajoute32(&ic, 1);
            note_repere();
            cls = 0;
        }
        a = clh; b = cll;
        for (m = spc - cls; m < n; m += spc) {
            h = a; l = b;
            if (!suivant(&h, &l) || l != b + 1 || h != a + !l) break;
            a = h; b = l;
        }
        if (m > n) m = n;
        secteur_du_cluster(&h, &l);
        i = sd_lit(h, l, m, 0);
        if (i < m) { sd_faute = fini_lu = 1; return; }
        cls += m;
        while (cls > spc) { cls -= spc; if (!++cll) clh++; ajoute32(&ic, 1); note_repere(); }
        ote32(&reste_s, m);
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
    while (p->r >= NSEC) p->r -= NSEC;
}

unsigned dispo(struct pos *p) {    /* mots lus à partir de p, 32 768 au plus */
    int d;
    d = ts - p->s;
    if (d <= 0) return 0;
    if (d > 128) return 32768u;
    return (d << 8) - p->o;
}

unsigned *ici(struct pos *p) { return (unsigned *)0xA000 + ((p->r & 31) << 8) + p->o; }

unsigned mot(struct pos *p) {      /* le mot en p, et p avance */
    unsigned *s;
    int fin;
    s = ici(p);
    fin = (p->r & 31) == 31 && p->o == 255;    /* lit2 ne doit pas sortir de la banque */
    lit2(s - fin, tmp, bq[p->r >> 5]);
    avance(p, 1);
    return tmp[fin];
}

unsigned regarde(struct pos *p) {   /* le mot en p, sans avancer */
    struct pos q;
    q.s = p->s; q.r = p->r; q.o = p->o;
    return mot(&q);
}

/* ---- de l'anneau aux échantillons mono ---- */
/* Remplit M d'au plus NM échantillons ; rend leur nombre (0 : rien de lu, ou tout est converti) */
int alimente(void) {
    int k, n, w, b;
    unsigned a, c, *s;
    k = 0;
    while (k < NM && !nul32(&reste_n)) {
        n = NM - k;
        if (!reste_n.h && reste_n.l < n) n = reste_n.l;
        a = dispo(&ep);
        if (!a) break;
        c = 8192 - ((ep.r & 31) << 8) - ep.o;      /* jusqu'au bout de la banque */
        s = ici(&ep);
        b = bq[ep.r >> 5];
        if (taille_bloc == 1) {
            if (demi || n < 2) {                   /* un seul octet de ce mot */
                w = regarde(&ep);
                if (demi) { M[k] = w << 8; avance(&ep, 1); }
                else M[k] = w & 0xFF00;
                demi = !demi;
                k++;
                ote32(&reste_n, 1);
                continue;
            }
            w = n >> 1;
            if (w > a) w = a;
            if (w > c) w = c;
            mbk = (int *)b;
            m8m(s, M + k, w);
            avance(&ep, w);
            n = w << 1;
        } else {
            w = taille_bloc >> 1;
            if (a < w) break;
            if (c < w) {                           /* la trame est à cheval sur deux banques */
                bout[0] = mot(&ep);
                bout[1] = mot(&ep);
                mbk = (int *)moi;
                m16s(bout, M + k, 1);
                k++;
                ote32(&reste_n, 1);
                continue;
            }
            if (w == 2) { a >>= 1; c >>= 1; }
            if (n > a) n = a;
            if (n > c) n = c;
            mbk = (int *)b;
            if (taille_bloc == 4) m16s(s, M + k, n);
            else if (bits == 16) m16m(s, M + k, n);
            else m8s(s, M + k, n);
            avance(&ep, w == 2 ? n << 1 : n);
        }
        k += n;
        ote32(&reste_n, n);
    }
    return k;
}

/* Produit des mots tant qu'il y a de la place (AVANCE mots d'avance sur la file) et de quoi */
void convertit(void) {
    unsigned n;
    int k, place_;
    while (!nul32(&reste_o)) {
        place_ = AVANCE - (S[SWR] - rd);
        if (place_ <= 0) return;
        if (S[SPT] == S[SFIN]) {
            k = alimente();
            if (!k) {
                if (!nul32(&reste_n) || !S[SMODE]) return;
                M[0] = S[SNEED];           /* après la dernière trame, la même : m(N) = m(N - 1) */
                k = 1;
            }
            S[SPT] = (int)M;
            S[SFIN] = (int)(M + k);
        }
        n = place_ + place_;
        if (S[SDEMI]) n--;
        if (!reste_o.h && reste_o.l < n) n = reste_o.l;
        S[SNB] = n;
        reech(S);
        ote32(&reste_o, n - S[SNB]);
    }
    if (S[SDEMI]) {                /* un échantillon seul à la fin */
        tampon[S[SWR] & NT - 1] = S[SDEMI] - 1 + 0x80;
        S[SWR]++;
        S[SDEMI] = 0;
    }
}

/* ---- la file de son ---- */
void son(int c) {                  /* seulement si nous sommes le lecteur : sinon le son est à un autre */
    if (prio < 0) return;
    ctrl = c;
    AUD_CTRL = c;
}

int reglage_vol(void) { return 8 - volume << 4; }

void pousse(void) {
    int n, k, lv;
    lv = AUD_STAT & 0x7FF;
    n = 1024 - lv;
    k = S[SWR] - rd;
    if (n > k) n = k;
    niveau = lv + n;
    for (k = 0; k < n; k++) AUD_DATA = tampon[rd++ & NT - 1];
    remp += n;
    while (remp >= PAR_SEC) { remp -= PAR_SEC; secp++; }
}

void reprend(int n) {              /* les n derniers mots donnés à la file sont à redonner */
    rd -= n;
    if (remp < n) {
        if (secp) { secp--; remp += PAR_SEC; }
        else n = remp;
    }
    remp -= n;
    niveau = 0;
}

unsigned ecoule(void) {            /* secondes du morceau jouées */
    unsigned s;
    int lv;
    s = sb + secp;
    lv = etat == JOUE ? AUD_STAT & 0x7FF : 0;
    if (lv > remp && secp) s--;
    if (s > total || etat == FINI) s = total;
    return s;
}

void ralentit(int m) {
    if (m != prio) NOYAU->priorite(m, cl0h, cl0l);
    prio = m;
}

void rend(void) {                  /* on n'est plus le lecteur */
    if (prio >= -1) NOYAU->priorite(-1, cl0h, cl0l);
    prio = -2;
}

/* ---- le morceau : son en-tête ---- */
/* Le mot à l'octet o (pair) du fichier ; -1 : il n'est pas lisible */
int lit_mot(struct long32 *o) {
    struct long32 k;
    unsigned h, l;
    if (!moins32(o, &taille_f)) return -1;
    k.h = o->h >> 9;
    k.l = o->h << 7 | o->l >> 9;
    if (k.h != lu_k.h || k.l != lu_k.l || !sec_ok) {
        sec_ok = 0;
        if (!place_secteur(&k)) return -1;
        secteur_du_cluster(&h, &l);
        if (!sd_lit(h, l, 1, sec)) return -1;
        lu_k.h = k.h; lu_k.l = k.l;
        sec_ok = 1;
    }
    return sec[o->l >> 1 & 255];
}

/* Lit l'en-tête : 0 si tout va bien, 1 format non reconnu, 2 erreur de lecture */
int en_tete(void) {
    struct long32 o, d, suite, lg;
    unsigned id0, id1, a, b;
    int i, n, a_fmt, a_data;
    sec_ok = 0;
    o.h = 0; o.l = 0;
    if (taille_f.h == 0 && taille_f.l < 12) return 1;
    if (lit_mot(&o) != 0x5249) return sec_ok ? 1 : 2;
    ajoute32(&o, 2);
    if (lit_mot(&o) != 0x4646) return 1;
    o.l = 8;
    if (lit_mot(&o) != 0x5741) return 1;
    o.l = 10;
    if (lit_mot(&o) != 0x5645) return 1;
    o.l = 12;
    a_fmt = a_data = 0;
    for (n = 0; n < 200 && !(a_fmt && a_data); n++) {
        d.h = o.h; d.l = o.l;
        ajoute32(&d, 8);
        if (moins32(&taille_f, &d)) break;
        id0 = lit_mot(&o); ajoute32(&o, 2);
        id1 = lit_mot(&o); ajoute32(&o, 2);
        lg.l = retourne(lit_mot(&o)); ajoute32(&o, 2);
        lg.h = retourne(lit_mot(&o));
        if (!sec_ok) return 2;
        suite.h = d.h; suite.l = d.l;                  /* le morceau suivant : la taille, arrondie au pair */
        suite.h += lg.h;
        ajoute32(&suite, lg.l);
        if (lg.l & 1) ajoute32(&suite, 1);
        if (moins32(&suite, &d)) suite.h = 0xFFFF;     /* une taille absurde */
        if (id0 == 0x666D && id1 == 0x7420) {          /* « fmt » */
            if (!lg.h && lg.l < 16) return 1;
            o.h = d.h; o.l = d.l;
            a = retourne(lit_mot(&o)); ajoute32(&o, 2);
            voies = retourne(lit_mot(&o)); ajoute32(&o, 2);
            F = retourne(lit_mot(&o)); ajoute32(&o, 2);
            b = retourne(lit_mot(&o)); ajoute32(&o, 6);
            taille_bloc = retourne(lit_mot(&o)); ajoute32(&o, 2);
            bits = retourne(lit_mot(&o));
            if (a == 0xFFFE) {
                if (!lg.h && lg.l < 40) return 1;
                o.h = d.h; o.l = d.l;
                ajoute32(&o, 24);
                a = retourne(lit_mot(&o));
            }
            if (!sec_ok) return 2;
            if (a != 1 || b || F < 8000 || F > 48000 || voies < 1 || voies > 2 || bits != 8 && bits != 16
                || taille_bloc != voies * (bits >> 3)) return 1;
            a_fmt = 1;
        } else if (id0 == 0x6461 && id1 == 0x7461) {   /* « data » */
            debut_d.h = d.h; debut_d.l = d.l;
            nf.h = lg.h; nf.l = lg.l;
            a_data = 1;
        }
        if (suite.h == 0xFFFF) break;
        o.h = suite.h; o.l = suite.l;
    }
    if (!a_fmt || !a_data) return 1;
    d.h = taille_f.h; d.l = taille_f.l;                /* un fichier coupé : on joue ce qui est là */
    sous32(&d, &debut_d);
    if (moins32(&d, &nf)) { nf.h = d.h; nf.l = d.l; }
    for (i = taille_bloc; i > 1; i >>= 1) { nf.l = nf.l >> 1 | nf.h << 15; nf.h >>= 1; }
    /* nsor = floor(nf x 15750 / F) */
    a = nf.h / F;
    b = div32(nf.h % F, nf.l, F);
    id0 = nf.l - b * F;
    fois32(&nsor, b, SORTIE_F);
    nsor.h += a * SORTIE_F;
    fois32(&d, id0, SORTIE_F);
    ajoute32(&nsor, div32(d.h, d.l, F));
    if (nul32(&nsor)) return 1;
    total = div32(nsor.h % SORTIE_F, nsor.l, SORTIE_F);
    if (nsor.h >= SORTIE_F) total = 0xFFFF;
    return 0;
}

/* ---- se placer, jouer ---- */
/* Tout repart de la seconde s (s x F < nf et s x 15750 < nsor). Rend 0 si la carte ne suit pas */
int saute_a(unsigned s) {
    struct long32 t, o, k, o2;
    unsigned a, b;
    int i, g;
    fois32(&t, s, F);                          /* la trame */
    fois32(&o2, s, SORTIE_F);
    reste_n.h = nf.h; reste_n.l = nf.l;
    sous32(&reste_n, &t);
    reste_o.h = nsor.h; reste_o.l = nsor.l;
    sous32(&reste_o, &o2);
    o.h = t.h; o.l = t.l;
    for (i = taille_bloc; i > 1; i >>= 1) { o.h = o.h << 1 | o.l >> 15; o.l <<= 1; }
    o.h += debut_d.h;
    ajoute32(&o, debut_d.l);
    k.h = o.h >> 9;
    k.l = o.h << 7 | o.l >> 9;
    if (!place_secteur(&k)) return 0;
    reste_s.h = taille_f.h >> 9;               /* les secteurs du fichier, moins ceux d'avant */
    reste_s.l = taille_f.h << 7 | taille_f.l >> 9;
    if (taille_f.l & 511) ajoute32(&reste_s, 1);
    sous32(&reste_s, &k);
    ts = tr = fini_lu = sd_faute = 0;
    ep.s = ep.r = 0;
    ep.o = o.l >> 1 & 255;
    demi = o.l & 1;
    for (a = F, b = SORTIE_F; b; ) { g = a % b; a = b; b = g; }      /* a : le pgcd */
    S[SPT] = S[SFIN] = (int)M;
    S[SALO] = S[SAHI] = S[SE] = S[SDEMI] = 0;
    S[SWR] = rd = 0;
    S[SDEN] = SORTIE_F / a;
    S[SNUM] = F / a;
    S[SMODE] = F < SORTIE_F;
    S[SD] = S[SMODE] ? S[SDEN] : S[SNUM];
    for (i = 0; i < 16 && (unsigned)S[SD] >> i; i++) ;      /* i : le nombre de bits de D */
    S[SP] = 1u << 16 - i;
    /* R = floor((2^(15 + i) - 1) / D) */
    S[SR] = div32((1u << i - 1) - 1, 0xFFFF, S[SD]);    /* (2^(i-1) - 1) x 65536 + 65535 = 2^(15+i) - 1 */
    S[SREM] = S[SMODE] ? 0 : S[SDEN];
    S[SNEED] = S[SNUM];
    sb = s;
    secp = remp = 0;
    niveau = vide = 0;
    return 1;
}

int amorce_montee(void) {          /* F < 15 750 : la première trame est a */
    int k;
    if (!S[SMODE]) return 0;
    k = alimente();
    if (!k) return 0;
    S[SNEED] = M[0];
    S[SPT] = (int)(M + 1);
    S[SFIN] = (int)(M + k);
    return 1;
}

int debut_fait;                    /* 1 : les premiers mots sont prêts (amorce_montee() faite) */

/* Lit et convertit assez pour que la file ait de quoi, puis la lance */
void demarre_son(void) {
    int i;
    son(0x82 | reglage_vol());
    for (i = 0; i < 8; i++) {
        if (dispo(&ep) < 2048 && !fini_lu) remplit(8);
        if (!debut_fait) debut_fait = !S[SMODE] || amorce_montee();
        if (debut_fait) convertit();
        pousse();
        if (niveau >= 768 || nul32(&reste_o) && rd == S[SWR] || sd_faute) break;
    }
    son(3 | reglage_vol());
}

int va(unsigned s) {
    if (!saute_a(s)) return 0;
    debut_fait = 0;
    return 1;
}

/* ---- la fenêtre ---- */
void texte_temps(char *d, unsigned s) {
    d = nombre(d, s / 60);
    *d++ = ':';
    *d++ = '0' + s % 60 / 10;
    *d++ = '0' + s % 10;
    *d = 0;
}

void dessine_haut(void) {
    char b[40], t[24], *p;
    unsigned e;
    int w, n;
    struct long32 q;
    rect(f, 0, 0, L, YF, GRIS);
    p = cat(b, morceau[0] ? morceau : "Musique");
    if (etat == PAUSE) cat(p, " (pause)");
    else if (etat == FINI) cat(p, " (fini)");
    texte(f, 8, 2, b, NOIR, TRANSPARENT);
    e = 0;
    if (etat != ARRET) {
        e = ecoule();
        texte_temps(t, e);
        for (n = 0; t[n]; n++) ;
        cat(t + n, " / ");
        texte_temps(t + n + 3, total);
        for (n = 0; t[n]; n++) ;
        texte(f, L - 8 - 8 * n, 2, t, NOIR, TRANSPARENT);
    }
    vu_t = e;
    rect(f, 8, 23, L - 16, 10, NOIR);
    rect(f, 9, 24, L - 18, 8, BLANC);
    if (etat != ARRET && total) {
        fois32(&q, e, L - 16);
        w = div32(q.h, q.l, total);
        if (w > L - 18) w = L - 18;
        rect(f, 9, 24, w, 8, BLEU);
    }
}

void dessine_forme(void) {
    int i, n, x, a, b, c, d, av;
    unsigned v, j;
    rect(f, 0, YF, L, HF, NOIR);
    if (msg) {
        texte(f, 8, 60, msg, BLANC, TRANSPARENT);
        return;
    }
    if (etat != JOUE) return;
    j = rd - (AUD_STAT & 0x7FF);
    n = (L - 16) / 3;
    av = S[SWR] - j;
    if (n > av) n = av;
    d = -1;
    for (i = 0, x = 8; i < n; i++, x += 3) {
        v = tampon[j++ & NT - 1];
        a = 63 - (v >> 10);
        b = 63 - (v >> 2 & 63);
        if (d < 0) d = a;
        c = a < b ? a : b;
        if (d < c) c = d;
        if (a < b) a = b;
        if (d > a) a = d;
        rect(f, x, YF + c, 2, a - c + 1, 0x07E0);
        d = b;
    }
}

int nl(void) { return (H - 130) >> 4; }

void dessine_ligne(int i) {
    char b[NNOM + 3];
    int y;
    y = YL + 16 * (i - haut);
    rect(f, 0, y, L - 8, 16, i == sel && i < ne ? SOMBRE : BLANC);
    if (i >= ne) return;
    cat(cat(b, i == cour ? "\xBB " : "  "), noms[i]);
    texte(f, 8, y, b, i == sel ? BLANC : NOIR, TRANSPARENT);
}

void dessine_liste(void) {
    int i, n, t, h;
    n = nl();
    rect(f, 0, YL - 2, L, H - 26 - YL + 2, BLANC);
    for (i = 0; i < n; i++) dessine_ligne(haut + i);
    if (ne > n) {
        t = 16 * n;
        h = t * n / ne;
        if (h < 8) h = 8;
        rect(f, L - 8, YL, 8, t, GRIS);
        rect(f, L - 7, YL + mulhu((t - h) * haut, 65535u / (ne - n) + 1), 6, h, SOMBRE);
    }
}

void bouton(int x, int l, char *s) {
    int n;
    for (n = 0; s[n]; n++) ;
    rect(f, x, H - 24, l, 20, NOIR);
    rect(f, x + 1, H - 23, l - 2, 18, BLANC);
    texte(f, x + (l - 8 * n >> 1), H - 22, s, NOIR, TRANSPARENT);
}

void dessine_bas(void) {
    char b[8];
    rect(f, 0, H - 26, L, 26, GRIS);
    bouton(8, 48, "Pr\xE9" "c.");
    bouton(60, 64, etat == JOUE ? "Pause" : "Jouer");
    bouton(128, 48, "Suiv.");
    bouton(180, 24, "-");
    bouton(208, 24, "+");
    bouton(236, 80, repete == 0 ? "R\xE9p. tout" : repete == 1 ? "R\xE9p. un" : "R\xE9p. rien");
    cat(b, "vol 0");
    b[4] = '0' + volume;
    texte(f, 324, H - 22, b, NOIR, TRANSPARENT);
}

void dessine(void) {
    rect(f, 0, YF + HF, L, H - YF - HF, BLANC);
    dessine_haut();
    dessine_forme();
    dessine_liste();
    dessine_bas();
    montrer(f);
}

void dit(char *s) { msg = s; }

/* ---- les morceaux ---- */
void arrete(char *s) {             /* plus de morceau ; s : pourquoi */
    son(0x80);
    rend();
    etat = ARRET;
    dit(s);
}

void pause_(void) {
    int t;
    son(2 | reglage_vol());        /* la file ne se vide plus ; le mot en cours finit */
    for (t = ms(); ms() - t < 2; ) ;
    t = AUD_STAT & 0x7FF;
    son(0x80);
    reprend(t);
    rend();
    etat = PAUSE;
}

/* Le fichier morceau : sa taille et son premier cluster ; 0 : il n'y est pas */
int ouvre(int *t) {
    if (fichier_op(4, morceau, t) || t[2] & 0x10 || !ouvrir(morceau)) return 0;
    return 1;
}

int prend_son(void) {              /* 1 : nous sommes le lecteur */
    prio = -2;
    if (NOYAU->priorite(0, cl0h, cl0l)) { dit("le son est pris par un autre programme"); return 0; }
    prio = 0;
    return 1;
}

void joue(char *nom) {
    int t[3], r, i;
    unsigned a_c;
    son(0x80);
    etat = ARRET;
    dit(0);
    if (nom != morceau) strcpy(morceau, nom);
    cour = -1;
    for (i = 0; i < ne; i++) if (!strcmp(noms[i], morceau)) cour = i;
    if (cour >= 0) {
        sel = cour;
        if (sel < haut) haut = sel;
        if (sel >= haut + nl()) haut = sel - nl() + 1;
    }
    if (!ouvre(t)) { rend(); dit("fichier introuvable"); return; }
    cl0l = FS_CL[0];
    cl0h = FS_CL[1];
    taille_f.h = t[0]; taille_f.l = t[1];
    if (!prend_son()) return;
    clh = cl0h; cll = cl0l; ic.h = ic.l = 0; cls = 0; fok = 0;
    /* au plus 64 repères pour tout le fichier : un tous les 2^jalon clusters (un au moins, pour que 16 - jalon reste < 16) */
    a_c = (taille_f.h << 7 | taille_f.l >> 9) >> FS_SH;
    for (jalon = 1; a_c >> jalon >= 63; jalon++) ;
    rep_h[0] = cl0h; rep_l[0] = cl0l; nrep = 1;
    r = en_tete();
    if (r) { arrete(r == 1 ? "format non reconnu" : "erreur de lecture"); return; }
    if (!va(0)) { arrete("erreur de lecture"); return; }
    etat = JOUE;
    demarre_son();
}

void repart(void) {                /* après une pause */
    int t[3];
    dit(0);
    if (!ouvre(t) || t[0] != taille_f.h || t[1] != taille_f.l || FS_CL[0] != cl0l || FS_CL[1] != cl0h) {
        arrete("fichier introuvable");
        return;
    }
    if (!prend_son()) return;
    etat = JOUE;
    demarre_son();
}

void voisin(int d) {               /* le suivant (1) ou le précédent (-1) de la liste */
    int i;
    if (!ne) return;
    i = cour < 0 ? sel : cour + d;
    if (i >= ne) i = 0;
    if (i < 0) i = ne - 1;
    joue(noms[i]);
}

void finit(void) {
    if (repete == 1) joue(morceau);
    else if (repete == 0 && ne || cour >= 0 && cour + 1 < ne) voisin(1);
    else {
        son(0x80);
        rend();
        etat = FINI;
    }
}

void aller(unsigned s) {           /* à la seconde s */
    struct long32 a;
    if (etat == ARRET) return;
    fois32(&a, s, SORTIE_F);
    if (!moins32(&a, &nsor)) { finit(); return; }
    son(0x80);
    if (etat == FINI) etat = PAUSE;
    if (!va(s)) { arrete("erreur de lecture"); return; }
    if (etat == JOUE) demarre_son();
}

void espace(void) {
    if (etat == JOUE) pause_();
    else if (etat == PAUSE) repart();
    else if (etat == FINI) joue(morceau);
    else if (ne) joue(noms[sel]);
}

/* ---- un tour, à chaque image de l'écran ---- */
void tour(void) {
    int n, plein_;
    if ((AUD_CTRL & 0x73) != (ctrl & 0x73)) {       /* un autre programme (PLAY.IMX, FILM.IMX) a touché au son */
        n = niveau;
        son(0x82 | reglage_vol());
        reprend(n);
        pousse();
        son(3 | reglage_vol());
    }
    pousse();
    convertit();
    pousse();
    plein_ = ts - ep.s;
    n = NSEC - plein_;
    if (n > 16) n = plein_ < 112 ? 32 : 16;
    if (n > NSEC - plein_) n = NSEC - plein_;
    if (!fini_lu && (n >= 8 || !reste_s.h && reste_s.l < 8)) remplit(n);
    convertit();
    pousse();
    plein_ = ts - ep.s;
    ralentit(fini_lu || plein_ >= 96 ? 0 : plein_ >= 40 ? 1 : 2);
    if (sd_faute || fini_lu && !nul32(&reste_o) && !dispo(&ep) && S[SPT] == S[SFIN] && rd == S[SWR]) {
        arrete("erreur de lecture");
        dessine();
        return;
    }
    if (nul32(&reste_o) && rd == S[SWR] && !(AUD_STAT & 0x7FF)) {
        if (++vide == 2) { finit(); dessine(); }    /* le dernier mot est joué lui aussi */
    } else vide = 0;
}

/* ---- se voir (comme video.c) ---- */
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
    y = t[6 * i + 2] + t[6 * i + 4] - H - 5;
    return voit(t, i + 1, n, x < 0 ? 0 : x, y < 0 ? 0 : y,
                x + L > ecran_large() ? ecran_large() : x + L, y + H > ecran_haut() ? ecran_haut() : y + H);
}

/* ---- la liste ---- */
int fin_wav(char *n) {
    int k;
    k = strlen(n) - 4;
    return k > 0 && !strcmp(n + k, ".WAV");
}

void lit_dossier(void) {
    char n[NNOM + 1];
    int t[3], i, k;
    ne = 0;
    for (k = 0; lister(".", k, n, t) > 0 && ne < MAXE; k++) {
        if (t[2] & 0x10 || !fin_wav(n)) continue;
        for (i = ne; i > 0 && strcmp(n, noms[i - 1]) < 0; i--) strcpy(noms[i], noms[i - 1]);
        strcpy(noms[i], n);
        ne++;
    }
}

/* ---- les gestes ---- */
void choisit(int i) {
    int n;
    if (i >= ne) i = ne - 1;
    if (i < 0) i = 0;
    sel = i;
    n = nl();
    if (i < haut) haut = i;
    if (i >= haut + n) haut = i - n + 1;
}

void change_volume(int d) {
    volume += d;
    if (volume < 1) volume = 1;
    if (volume > 8) volume = 8;
    if (etat == JOUE) son(3 | reglage_vol());
}

void recule_avance(int d) {
    unsigned s;
    if (etat == ARRET) return;
    s = ecoule();
    if (d < 0) aller(s < 5 ? 0 : s - 5);
    else aller(s + 5);
}

void clic(int x, int y) {
    struct long32 q;
    int i, n;
    if (y >= H - 24) {
        if (x >= 8 && x < 56) voisin(-1);
        else if (x >= 60 && x < 124) espace();
        else if (x >= 128 && x < 176) voisin(1);
        else if (x >= 180 && x < 204) change_volume(-1);
        else if (x >= 208 && x < 232) change_volume(1);
        else if (x >= 236 && x < 316) repete = (repete + 1) % 3;
    } else if (y >= YB && y < YF) {
        if (x >= 8 && x < L - 8) {
            fois32(&q, x - 8, total);
            aller(div32(q.h, q.l, L - 16));
        }
    } else if (y >= YL) {
        n = nl();
        i = (y - YL) >> 4;
        if (i >= n) return;
        if (x >= L - 8 && ne > n) {
            haut += i < n >> 1 ? -n : n;
            if (haut > ne - n) haut = ne - n;
            if (haut < 0) haut = 0;
        } else if (haut + i < ne) joue(noms[haut + i]);
    }
}

void touche(int c) {
    if (c == ' ') espace();
    else if (c == T_ENTREE) { if (ne) joue(noms[sel]); }
    else if (c == T_GAUCHE) recule_avance(-1);
    else if (c == T_DROITE) recule_avance(1);
    else if (c == 'n' || c == 'N') voisin(1);
    else if (c == 'p' || c == 'P') voisin(-1);
    else if (c == '+' || c == '=') change_volume(1);
    else if (c == '-') change_volume(-1);
    else if (c == 'r' || c == 'R') repete = (repete + 1) % 3;
    else if (c == T_HAUT) choisit(sel - 1);
    else if (c == T_BAS) choisit(sel + 1);
    else if (c == T_PGHAUT) choisit(sel - nl());
    else if (c == T_PGBAS) choisit(sel + nl());
}

/* « CHEMIN/NOM » : on va dans CHEMIN ; rend le nom, ou 0 */
char *argument(char *a) {
    char *p, *q;
    int i;
    for (i = 0; a[i]; i++) if (a[i] >= 'a' && a[i] <= 'z') a[i] -= 32;
    if (!changer_dossier(a)) return 0;
    for (p = q = a; *p; p++) if (*p == '/') q = p + 1;
    if (q > a) {
        if (q == a + 1) changer_dossier("/");
        else { q[-1] = 0; changer_dossier(a); }
    }
    return q;
}

int main(void) {
    struct evt e;
    char a[64], *p;
    int i, v;
    if (version() < 0x0F01) { puts("musique : il faut le noyau 0f01"); return 1; }
    p = 0;
    if (lire_arguments(a, 64)) p = argument(a);
    f = fenetre("Musique", L, H);
    if (f < 0) { puts("musique : plus de place pour une fen\xEAtre"); return 1; }
    etirable(f, 400, 220);
    for (i = 0; i < 14; i++) bq[i] = banque(i);
    moi = BANK0;
    M = tampon_m();
    lit_dossier();
    if (!ne) dit("aucun .WAV ici");
    images(f, 1);
    if (p && *p) {
        if (strlen(p) < NNOM) joue(p);
        else dit("fichier introuvable");
    }
    dessine();
    while (evenement(f, &e) != FERMER) {
        if (e.type == IMAGE) {
            if (etat == JOUE) tour();
            if (!(++compteur & 7)) cachee = !visible();
            if (etat == JOUE && !cachee && !(compteur % 3)) {
                if (ecoule() != vu_t) dessine_haut();
                dessine_forme();
                montrer(f);
            }
            continue;
        }
        if (e.type == TOUCHE) {
            if (e.touche == T_ECHAP) break;
            touche(e.touche);
        } else if (e.type == APPUI) {
            if (e.boutons != B_GAUCHE) continue;
            clic(e.x, e.y);
        } else if (e.type == MOLETTE) change_volume(e.touche);
        else if (e.type == TAILLE) {
            if (!redimensionner(f, e.x, e.y)) continue;
            L = e.x; H = e.y;
            choisit(sel);
        } else continue;
        dessine();
    }
    son(0x80);
    rend();
    fermer_fenetre(f);
    return 0;
}
