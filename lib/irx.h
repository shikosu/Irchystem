/* irx.h : ce qu'un programme d'Irchystem appelle (rapport 05 §6).

   Un programme .IRX est compilé par
       cc -t 0xC000 -d 0xA000 -s irx0.s prog.c      puis      as prog.s PROG.IRX
   Son code tourne dans sa banque de code (BANK1, 0xC000), ses variables et sa pile dans sa banque
   de données (BANK0, 0xA000-0xBFFF). Il appelle le noyau par la table de 0x1040.

   Règles :
   - un programme garde la main jusqu'à son prochain evenement() : la boucle d'un programme est
         f = fenetre("Titre", 300, 200);
         while (evenement(f, &e) != FERMER) { ...dessiner..., montrer(f); }
         quitter(0);                     (ou sortir de main)
   - rect, ligne, texte, copie, effacer et les fonctions 3D dessinent dans la SURFACE de la fenêtre :
     rien ne paraît à l'écran avant montrer(f) ;
   - pas d'evenement() avec un fichier ouvert (le moniteur n'en ouvre qu'un en lecture à la fois) ;
   - pas non plus d'evenement(), de vers_parent() ni de lire_parent() avec un fichier ouvert (ils peuvent rendre la main) :
     putchar(), puts() et printf() appellent vers_parent() ;
   - matrice() et sommets() ne restent pas d'un tour à l'autre : un autre programme a pu s'en servir.
     On les redonne avant ses sommets, à chaque image. */
#ifndef IRX_H
#define IRX_H
#ifndef IRX_NOYAU                  /* le noyau (os/noyau.c) ne prend que les déclarations */
#define putchar putchar_irx        /* rapport 08 §2.3 : puts() et printf() écrivent dans le Terminal qui a lancé le programme, */
#define getchar getchar_irx        /* getchar() lit son entrée (jamais le clavier) : définies dans libirx.c */
#include "libc.h"
#endif

struct evt { int type, f, x, y, boutons, touche, mods; };

enum {                             /* types d'événements (§8) */
    FERMER = 1, IMAGE, BOUGE, APPUI, LACHE, TOUCHE, ACTIVE, INACTIVE,
    MOLETTE                        /* 0x0C01, rapport 13 : à la fenêtre sous le pointeur, active ou non ; x, y et boutons comme BOUGE,
                                      touche = les crans : + vers l'avant (on remonte), - vers soi (on descend), jamais 0 */
};
enum { B_GAUCHE = 1, B_DROIT = 2, B_MILIEU = 4 };          /* boutons */
enum {                             /* touches spéciales : 0x100 + code HID */
    T_ENTREE = 13, T_ECHAP = 27, T_ARRIERE = 8, T_TAB = 9,
    T_F1 = 0x13A, T_F12 = 0x145, T_INSER = 0x149, T_DEBUT = 0x14A, T_PGHAUT = 0x14B, T_SUPPR = 0x14C,
    T_FIN = 0x14D, T_PGBAS = 0x14E, T_DROITE = 0x14F, T_GAUCHE = 0x150, T_BAS = 0x151, T_HAUT = 0x152,
    T_ESPACE = 0x12C               /* pour tenue() (TOUCHE donne 32 pour l'espace) */
};
enum {                             /* couleurs du bureau (RGB565, maquettes/bureau.py) */
    NOIR = 0, BLANC = 0xFFFF, GRIS = 0xCE79, CLAIR = 0xFFFF, SOMBRE = 0x6B6D, FOND = 0x4518, BLEU = 0x29FB,
    TRANSPARENT = 0xF81F           /* papier de texte() : fond transparent (la clé des BLIT, CLE de bureau.py) */
};

#ifndef IRX_NOYAU                  /* le noyau n'a besoin ni de la table ni des prototypes : chaque nom de plus use la place des noms de cc */
/* La table du noyau en 0x1040 : un pointeur par fonction, dans l'ordre du §6 (numéros définitifs). */
struct noyau {
    int (*version)(void);                                          /* 0 */
    int (*fenetre)(char *titre, int large, int haut);              /* 1 */
    void (*fermer_fenetre)(int f);                                 /* 2 */
    void (*titre)(int f, char *s);                                 /* 3 */
    void (*placer)(int f, int x, int y);                           /* 4 */
    int (*evenement)(int f, struct evt *e);                        /* 5 */
    void (*images)(int f, int oui);                                /* 6 */
    void (*montrer)(int f);                                        /* 7 */
    void (*effacer)(int f, int c);                                 /* 8 */
    void (*rect)(int f, int x, int y, int l, int h, int c);        /* 9 */
    void (*ligne)(int f, int x0, int y0, int x1, int y1, int c);   /* 10 */
    void (*texte)(int f, int x, int y, char *s, int encre, int papier);   /* 11 */
    void (*copie)(int f, int sx, int sy, int l, int h, int x, int y);     /* 12 */
    void (*cible)(int f);                                          /* 13 */
    void (*place)(int n);                                          /* 14 */
    int (*ms)(void);                                               /* 15 */
    int (*lancer)(char *nom);                                      /* 16 */
    void (*quitter)(int code);                                     /* 17 */
    int (*banque)(int n);                                          /* 18 */
    int (*ecran_large)(void);                                      /* 19 */
    int (*ecran_haut)(void);                                       /* 20 */
    int (*carte)(void);                                            /* 21 */
    void (*sommets)(int f, int vue_x, int vue_y, int focale);      /* 22 */
    void (*matrice)(int *m9, int *t3);                             /* 23 */
    void (*sommet)(int i, int x, int y, int z, int c);             /* 24 */
    void (*lignes)(int i0, int i1, int i2);                        /* 25 */
    int (*dossier)(int n, char *nom, int *taille);                 /* 26 : rapport 06 */
    int (*outil)(char *ligne, char *sortie, int max);              /* 27 */
    void (*heure)(int *h, int *m, int *s);                         /* 28 */
    void (*regler_heure)(int h, int m, int s);                     /* 29 */
    int (*bureau)(void);                                           /* 30 */
    void (*aller_bureau)(int n);                                   /* 31 */
    int (*fenetres)(int *t, int max);                              /* 32 */
    void (*envoyer)(int f, int n);                                 /* 33 */
    int (*tenue)(int code);                                        /* 34 : rapport 07 */
    int (*souris)(int f, int *x, int *y);                          /* 35 */
    int (*lancer_avec)(char *nom, char *ligne, int lien);          /* 36 : rapport 08 */
    int (*lire_arguments)(char *d, int max);                       /* 37 */
    int (*ma_place)(void);                                         /* 38 */
    int (*info_place)(int p, char *nom, int *t);                   /* 39 */
    int (*terminer)(int p, int force);                             /* 40 */
    int (*memoire_libre)(int *t, int max);                         /* 41 */
    void (*depuis_depart)(int *t);                                 /* 42 */
    int (*vers_parent)(char *s, int n);                            /* 43 */
    int (*lire_enfant)(int p, char *d, int max);                   /* 44 */
    int (*vers_enfant)(int p, char *s, int n);                     /* 45 */
    int (*lire_parent)(char *d, int max);                          /* 46 */
    int (*fin_enfant)(int p, int *code);                           /* 47 */
    void (*detacher)(int p);                                       /* 48 */
    int (*fichier_op)(int op, char *chemin, int *t);               /* 49 */
    int (*lister)(char *chemin, int n, char *nom, int *t);         /* 50 */
    int (*renommer)(char *de, char *vers);                         /* 51 */
    int (*place_carte)(int *t);                                    /* 52 */
    int (*changer_dossier)(char *chemin);                          /* 53 : rend -11 avant la version 0x0802 */
    int (*dossier_courant)(char *d, int max);                      /* 54 */
    int (*creer_dossier)(char *chemin);                            /* 55 */
    int (*enlever_dossier)(char *chemin);                          /* 56 */
    int (*plein)(char *ligne, char *sortie, int max);              /* 57 : rapport 09, version 0x0901 */
    int (*cacher)(int f, int n, unsigned *adr);                    /* 58 : version 0x0902 */
    int (*arret)(int quoi);                                        /* 59 : rapport 11, version 0x0B01 ; arret() est dans arret.h */
    int (*ecrire_carte)(int *adr, int mode, int n);                /* 60 : rapport 18, version 0x0D01 */
    int (*priorite)(int m, unsigned ch, unsigned cl);              /* 61 : rapport 26, version 0x0E01 ; appel par NOYAU-> (apps/video.c) */
};
#define NOYAU ((struct noyau *)0x1040)

int version(void);
int fenetre(char *titre, int large, int haut);
void fermer_fenetre(int f);
void titre(int f, char *s);
void placer(int f, int x, int y);
int evenement(int f, struct evt *e);
void images(int f, int oui);
void montrer(int f);
void effacer(int f, int c);
void rect(int f, int x, int y, int l, int h, int c);
void ligne(int f, int x0, int y0, int x1, int y1, int c);
void texte(int f, int x, int y, char *s, int encre, int papier);   /* papier TRANSPARENT : fond transparent ;
                                   toute autre couleur (BLANC compris) est opaque */
void copie(int f, int sx, int sy, int l, int h, int x, int y);
void cible(int f);
void place(int n);
int ms(void);
int lancer(char *nom);
void quitter(int code);
int banque(int n);
int ecran_large(void);
int ecran_haut(void);
int carte(void);
void sommets(int f, int vue_x, int vue_y, int focale);
void matrice(int *m9, int *t3);
void sommet(int i, int x, int y, int z, int c);
void lignes(int i0, int i1, int i2);
/* rapport 06 */
int dossier(int n, char *nom, int *taille);   /* n-ième fichier (n = 0, 1…) du dossier racine : nom 8.3 (13 caractères avec le 0) ;
                                   rend 0 après le dernier */
int outil(char *ligne, char *sortie, int max);  /* « cc.imx -o x.s x.c » : un programme du moniteur ; rend son code (-1 : pas lancé) */
void heure(int *h, int *m, int *s);
void regler_heure(int h, int m, int s);
int bureau(void);                  /* bureau affiché, 0 à 3 */
void aller_bureau(int n);
int fenetres(int *t, int max);     /* 6 mots par fenêtre : numéro, x, y, largeur, hauteur du cadre, bureau (-1 : tous) */
void envoyer(int f, int n);        /* n = -1 : sur tous les bureaux */
/* rapport 07 */
int tenue(int code);               /* 1 si la touche (0x100 + code HID : T_HAUT, T_GAUCHE, T_ESPACE…) est enfoncée maintenant
                                   et que la fenêtre active est à l'appelant ; sinon 0 */
int souris(int f, int *x, int *y); /* le pointeur dans la zone utile de f (il peut être dehors) ; rend les boutons tenus
                                   (B_GAUCHE, B_DROIT, B_MILIEU) si f est la fenêtre active, sinon 0 */
/* rapport 08 : programmes, arguments, sorties (36 à 48), fichiers et dossiers (49 à 56). Détails : rapports/08_terminal.md §2. */
int lancer_avec(char *nom, char *ligne, int lien);   /* ligne : 63 caractères au plus (sinon -1) ; lien = 1 : attaché à moi */
int lire_arguments(char *d, int max);   /* mes arguments (max - 1 caractères au plus, puis 0) ; rend leur longueur */
int ma_place(void);                /* de 0 à 15 */
int info_place(int p, char *nom, int *t);   /* 0 libre, -1 hors de 0-15, 1 sinon ; t : fenêtres, secondes de processeur, mots de
                                   code, place du parent (-1), état (0 prêt, 1 attend un événement, 2 attend d'écrire, 3 attend
                                   son entrée, 4 fini) */
int terminer(int p, int force);    /* 0 ; -1 place libre ; -2 c'est moi (appeler quitter()) */
int memoire_libre(int *t, int max);   /* places libres, fenêtres libres, blocs de 64 mots libres, plus grand morceau, pile du noyau */
void depuis_depart(int *t);        /* jours, heures, minutes, secondes depuis le départ du noyau */
int vers_parent(char *s, int n);   /* écrit dans ma sortie (peut rendre la main : pas de fichier ouvert) */
int lire_enfant(int p, char *d, int max);   /* la sortie de l'enfant attaché p ; -1 si ce n'est pas le mien */
int vers_enfant(int p, char *s, int n);     /* son entrée ; n = -1 : fin de l'entrée */
int lire_parent(char *d, int max); /* mon entrée ; attend au moins un caractère ; 0 à la fin */
int fin_enfant(int p, int *code);  /* 1 si l'enfant est fini et sa sortie lue : code reçu, place libérée */
void detacher(int p);
int fichier_op(int op, char *chemin, int *t);   /* 1 ouvrir, 2 créer, 3 supprimer, 4 décrire (t : taille haute, basse, attributs) ;
                                   5 (0x0802) abandonner l'écriture en cours (chemin ignoré) : le fichier en train d'être écrit
                                   n'est pas remplacé, ses clusters sont rendus ; fermer() s'en sert après une erreur */
int lister(char *chemin, int n, char *nom, int *t);
int renommer(char *de, char *vers);
int place_carte(int *t);
/* 53 à 56 : -11 (« pas encore ») avant la version 0x0802. Les chemins (§6.2) : « / » entre les noms, depuis la racine
   s'ils commencent par « / », sinon depuis mon dossier courant ; « . », « .. » ; 63 caractères, 8 niveaux au plus. */
int changer_dossier(char *chemin);          /* cd ; mon dossier courant, hérité de celui qui m'a lancé (la racine pour
                                   le menu du fond et DEMARRE.TXT) */
int dossier_courant(char *d, int max);      /* « / » ou « /A/B » ; rend la longueur écrite */
int creer_dossier(char *chemin);
int enlever_dossier(char *chemin);          /* vide ; -9 si c'est le dossier courant d'un programme (ou l'un de ses parents) */
/* rapport 09 (version 0x0901) */
int plein(char *ligne, char *sortie, int max);   /* comme outil(), mais le programme du moniteur prend l'écran, le clavier et le son
                                   (« play.imx jami.imv ») ; tout le reste attend ; le bureau revient à la fin */
int cacher(int f, int n, unsigned *adr);   /* (0x0902) n images cachées sous la zone utile de f, de la même taille : la k-ième (de 0 à n - 1)
                                   se montre par copie(f, 0, haut * (k + 1), large, haut, 0, 0) puis montrer(f). adr[0], adr[1] :
                                   l'adresse de la surface dans la carte (fort, faible), pour y écrire des pixels par GWIN_BANK (im1.h).
                                   La zone utile devient blanche ; effacer(f) efface aussi les images cachées ; rend 0 si la place
                                   manque (il n'y en a alors plus) ; n = 0 les rend ; elles partent avec la fenêtre */
/* rapport 18 (version 0x0D01) */
int ecrire_carte(int *adr, int mode, int n);   /* ajoute n octets au fichier créé par fichier_op(2), comme l'op 9 du moniteur : mode 0, 2 octets par
                                   mot ; mode 1, un octet par mot ; rend 0 ou le code du moniteur (0x1005 : carte pleine). Le noyau
                                   cherche les clusters libres, vite ; avec un noyau plus ancien, c'est l'op 9 elle-même */
int rvb(int r, int v, int b);      /* composantes de 0 à 255 -> RGB565 */

#include "libirx.c"
#endif
#endif
