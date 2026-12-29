/* vars.h : les variables de Dessin, lues par ses deux banques de code (rapport 16). La banque 1 (apps/dessin.c) les crée (G vide) ;
   la banque 2 les connaît par extern, et relie.py lui donne leurs adresses. SANS valeur de départ (main les donne). */
enum { LARGE = 592, HAUTEUR = 450, VX = 68, VL = 512, VH = 384, YP = VH + 12, YE = HAUTEUR - 18, SMAX_L = 640, SMAX_H = 480, NU = 32, NCOUL = 16,
       NSEED = 4096, NBU = 10 };
enum { CRAYON = 0, GOMME, LIGNE, REMPLIR, RECT, RECTP, ELL, ELLP, PIPETTE, TEXTE, CHOISIR, NOUTIL };
enum { M_NORM = 0, M_QUEST, M_NOUV, M_OUVRIR, M_SAUVER, M_COUL };
enum { S_RIEN = 0, S_QUITTER, S_NOUV, S_OUVRIR };          /* après la question « Enregistrer ? » */
enum { G_RIEN = 0, G_TRAIT, G_FORME, G_SEL, G_DEPL, G_HBARRE, G_VBARRE, G_CUR };

G int f;
G unsigned adr[2];                   /* la surface de la fenêtre dans la carte */
G unsigned base_h, base_l;           /* la réserve cachée sous elle */
G unsigned cap;                      /* sa taille en blocs de 64 mots */
G int bku[NBU], nbu;                 /* les banques de SDRAM qui la prolongent (anneau.c) */
G int sali;                          /* le brouillon a sali la fenêtre : tout redessiner */
G int sw, sh, sls;                   /* la feuille : taille et largeur paire */
G unsigned sblocs;                   /* ses blocs */
G int scx, scy;                      /* le défilement */
G int outil_, ep;
G int c1, c2;                        /* les deux couleurs */
G int coul[NCOUL];
G int modif;
G char nom[64];
G char mes[56];
G int mode, suite, champ;
G char sl[8], sh_[8], saisie[44];
G int rv[3];                         /* la couleur au choix */
G int geste, bouton_g;               /* le geste en cours et son bouton */
G int px0, py0, px1, py1;            /* appui et dernier relevé, dans la feuille */
G int sel, sx0, sy0, sx1, sy1;       /* le rectangle choisi (bords compris) */
G int ddx, ddy;                      /* son déplacement en cours */
G int saisit;                        /* 1 : on tape du texte en (tx, ty) */
G int tx, ty, coulT;
G char txt[64];
G int curs;                          /* la place du curseur dans le champ actif (saisie.h) ; 99 : au bout */
G int pend;                          /* 1 : enregistrer à la prochaine IMAGE ; 2 : lecture en cours ; 3 : remplissage */
G int quitter_apres;
/* le dessin : où vont les rectangles */
G int cx0, cy0, cx1, cy1, offx, offy, suit, encre;
G int bx0, by0, bx1, by1;            /* ce qu'on a touché de la feuille */
/* annuler */
G unsigned uoff[NU];
G int ux[NU], uy[NU], uw[NU], uh[NU];
G int nu, pos;
G int en_images;
