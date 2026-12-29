/* vars.h : les constantes de l'éditeur et les variables que ses DEUX banques de code voient (rapport 16). edit.c l'inclut avec « G » vide
   (la banque 1 les déclare), banque2.c avec « G extern » ; relie.py donne à la banque 2 leurs adresses. Aucune n'a de valeur de départ. */
enum {
    LCMAX = 160,                                   /* colonnes au plus, fenêtre étirée */
    LARGE = 648, HAUT = 500, LMIN = 328, HMIN = 132,   /* la fenêtre à l'ouverture, et la plus petite */
    XT = 4, YT = 2, DEC = 40,
    NLMAX = 832, LMAX = 255, NMES = 76, CASE = 0x3FF,
    JN = 4352, JDEB = 8192 - JN,                   /* le journal : sa taille et sa place, en haut de banque(13), après le code de la banque 2 */
    JH = 8, FRAPPE_MAX = 40,                       /* l'en-tête d'un enregistrement ; caractères par action tapée */
    G_AUTRE = 0, G_FRAPPE, G_SUPPR, G_ARRIERE,     /* le genre d'une modification */
    O_RIEN = 0, O_FRAPPE, O_EFFACE,                /* l'action encore ouverte : la modification suivante peut s'y ajouter */
    S_MEM = 0, S_PRESSE, S_JOURNAL,                /* d'où vient le texte à insérer */
    C_NOIR = 0, C_MOT, C_CHAINE, C_COM, C_DIRECTIVE, C_NOMBRE,   /* les couleurs, dans coul[] */
    PROPRE = 0x7FFF,                               /* sale : tous les bits « dans un commentaire » sont justes */
    M_NORM = 0, M_QUIT, M_CHERCHE, M_LIGNE, M_REMPL, M_PAR, M_OUI, M_AIDE, M_FIN,   /* ce que fait le clavier */
    DOUBLE = 400,                                  /* ms entre les deux clics d'un double clic */
    MAJ_G = 0x171, MAJ_D = 0x175,                  /* tenue() : les touches Maj (TOUCHES[7], rapport 01) */
    K_F1 = 0x13A, K_F2 = 0x13B, K_F3 = 0x13C, K_F4 = 0x13D, K_F5 = 0x13E, K_F6 = 0x13F, K_F8 = 0x141, K_F10 = 0x143   /* 0x100 + code HID */
};

/* ---- la fenêtre et la vue ---- */
G int f;                             /* la fenêtre */
G int large, haut;                   /* sa zone utile */
G int LC, HL, yetat;                 /* colonnes et lignes visibles ; le haut de la ligne d'état */
G int cy, cx;                        /* le curseur : ligne, colonne (0 à la longueur de la ligne) */
G int y0, x0;                        /* la première ligne et la première colonne visibles */
G int libre_vue;                     /* 1 : la molette a bougé la vue, elle ne suit plus le curseur (jusqu'à une touche ou un clic) */
G int ancien;                        /* la rangée du curseur avant la touche */
G int tout;                          /* 1 : redessiner toute la zone de texte */
G int modif, mode, suite, tmod;
G char nom[64];                      /* le fichier, en majuscules */
G char mes[100];                     /* le message de la ligne d'état */
G char sais[44], chaine[44], par[44];   /* ce qu'on tape ; le texte cherché ; celui qui le remplace */
G int curs;                             /* la place du curseur dans sais (saisie.h) ; 99 : au bout */
G char sortie[800];                  /* ce qu'écrit un outil (cc, as) */
G int errpos;                        /* F4 : la place dans sortie[] de l'erreur montrée ; -1 : pas d'erreur */

/* ---- le texte ---- */
G int bk[14];                        /* mes banques en plus : banque(0) à banque(13) */
G int num[NLMAX];                    /* num[0 .. nl - 1] : la case de chaque ligne (bit 15 : elle commence dans un commentaire) ; ensuite,
                                        les cases libres */
G int nl;                            /* nombre de lignes (1 au moins) */
G int lg[256], lgy;                  /* la ligne lgy, en cours d'édition : lg[0] = longueur, lg[1...] = caractères */
G int tp[256];                       /* tampon de travail */

/* le texte à insérer : sn caractères (10 = fin de ligne), lus par car_source() */
G int sk, sn, srev, cdeb;
G int *smem;
G unsigned sdeb;                     /* S_JOURNAL : l'adresse du premier mot */
G int tamp[128];                     /* un morceau du presse-papiers ou du journal */
G int ajout[264];                    /* le texte d'une touche : un caractère, Entrée et son retrait, 4 espaces */
G int py1, px1, py2, px2;            /* le passage que modifie() remplace */

/* ---- les couleurs (rapport 35 §6) ---- */
G int typ, couleurs;                 /* 0 : tout en noir ; 1 : C (.C, .H) ; 2 : assembleur (.S, .ASM) ; F8 : couleurs, oui ou non */
G int teinte[256];                   /* la couleur (T_...) du caractère i de la ligne que colorie() vient de lire */

/* ---- annuler (le journal est décrit dans edit.c) ---- */
G unsigned jbas, jpos, jfin;
G int serie, base_id, enr_id;        /* numéros d'action : le dernier donné, celui d'avant la plus ancienne, celui de l'état enregistré */
G int ouvert, chaine_act;

/* ---- la sélection ---- */
G int sel, ay, ax;                   /* 1 : une sélection est ouverte, de l'ancre (ay, ax) au curseur (vide s'ils se confondent) */
G int sy1, sx1, sy2, sx2;            /* ses bornes, rendues par bornes() */

/* ---- remplacer ---- */
G int ry, rx, oy, ox, tour, nremp;   /* où l'on cherche ; d'où l'on est parti ; 1 : revenu au début du fichier ; les remplacements */
