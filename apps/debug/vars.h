/* vars.h : les constantes du débogueur et les variables que ses DEUX banques de code voient (rapport 16). debug.c l'inclut avec « G » vide
   (la banque 1 les déclare), banque2.c avec « G extern » ; relie.py donne à la banque 2 leurs adresses. Aucune n'a de valeur de départ. */
enum {
    /* mes banques de SDRAM : bk[...] */
    B_CODE2 = 0, B_P, B_F, B_D,                    /* DEBUG.BK2 ; le programme : son code, sa copie à exécuter, ses données (interp.s) */
    B_LIG, B_TXT, B_TXT2, B_IDX,                   /* la ligne de chaque adresse ; le texte des sources (2 caractères par mot) ; le début de chaque ligne */
    B_NOMS, B_SYM,                                 /* noms et types, finis par 0 ; fonctions, globales, champs, locales */
    B_PROG, NBPROG = 4,                            /* celles que le programme essayé reçoit de banque() */
    /* pourquoi interp() s'arrête (interp.s) */
    X_TEMPS = 0, X_POINT, X_PAS, X_NOYAU, X_APRES, X_DIV0, X_ACCES, X_PILE, X_SAUT, X_BANQUE, X_BANK1,
    X_FIN, X_ARRET, X_OUTIL, X_BANQUES, X_LIGNE, X_COND,   /* et le débogueur : fini, F6, outil() ou plein(), trop de banques, un pas fini, condition fausse */
    /* l'état du programme */
    RIEN = 0, ARRETE, MARCHE, FINI,
    NFICS = 6, NPT = 16, NCOND = 24, NAPP = 24, NVOIR = 12, NEXP = 28, NLOC = 24, NGARDE = 24, NVAL = 84,
    TMAX = 0x8000,                                 /* caractères de source */
    ST_FON = 0, ST_GLO = 2048, ST_LOC = 4096, ST_FIN = 8192   /* dans B_SYM, quatre mots chacun */
};

G int bk[14];
G int tamp[256], tn, ti;                           /* tampon des fichiers et des recopies ; car() : caractères dans tamp, pris */
G unsigned bn, bi;                                 /* mots du fichier lu par lit_brut() ; pris par car() */
G char nom[64], args[64];                          /* le programme, sans extension, et ses arguments */
G char txt[128];                                   /* un texte pour l'autre banque */
G char chemin[72];

/* ---- le programme essayé ---- */
G int etat, raison, info;                          /* RIEN... ; pourquoi il est arrêté (X_...), et le détail : adresse, code de fin */
G int pc, reg[8];                                  /* relevés à l'arrêt */
G int nmots, fincode, adepart, amain;              /* mots du .IRX ; fin du code ; adresse de retour de main ; main */
G int a_ldata, a_bss, a_end;
G int avecsym;                                     /* 1 : NOM.SYM est lu */
G int saute;                                       /* 1 : la prochaine instruction se fait seule (elle est peut-être sous un point d'arrêt) */

/* ---- symboles et sources ---- */
G int nnoms, nfon, nglo, nloc;                     /* mots pris dans B_NOMS ; entrées de chaque table */
G int nfic;
G char fnom[NFICS][14];
G int fdeb[NFICS], flig[NFICS];                    /* sa première entrée dans B_IDX ; ses lignes (0 : pas lu) */
G int abime;                                       /* 1 : NOM.SYM ne se lit pas */
G int trop;                                        /* 1 : tout n'a pas tenu */

/* ---- points d'arrêt ---- */
G int npt;
G int ptl[NPT], pta[NPT];                          /* sa ligne ((fichier + 1) << 13 | ligne) ; son adresse */
G int ptn[NPT], ptc[NPT];                          /* au bout de n passages ; passages comptés */
G char pte[NPT][NCOND];                            /* sa condition, "" : aucune */

/* ---- un pas en cours ---- */
G int pasq;                                        /* 0 : aucun ; 1 ligne suivante ; 2 entrer ; 3 sortir ; 4 jusqu'au début de main */
G int pas_pc, pas_sp, pas_prof, pas_lig, pas_ret, pas_a, pas_b;   /* R6, profondeur et ligne au départ ; adresse de retour ; les lignes de pas_a à pas_b - 1 sont marquées */

/* ---- la pile des appels, telle qu'on la montre ---- */
G int napp, appels;                                /* rangées ; profondeur réelle */
G int apc[NAPP], asp[NAPP];                        /* où en est chaque fonction, et son R6 ; 0 : celle qui tourne */
G int choisi;                                      /* celle dont on montre le source et les variables */

/* ---- variables ---- */
G char ex[NEXP];                                   /* l'expression à calculer */
G int nvl, vln[NLOC], vla[NLOC], vlt[NLOC];        /* les variables locales de la fonction choisie : nom, adresse, type */
G char val[NVAL + 4];                              /* le texte d'une valeur, */
G int vn;                                          /* et sa longueur */

/* ---- le noyau à sa place ---- */
G int attend_e;                                    /* 0 ; 1 : le programme est dans evenement() ; 2 : dans lire_parent(), sans rien à lire */
G int ev_f, ev_adr;                                /* ce qu'il a donné : fenêtre, adresse ; ou place, adresse */
G int nfen, fens_p[20];                            /* ses fenêtres */
G int f6_vu;                                       /* 1 : F6 l'a arrêté par tenue() ; l'événement de cette touche ne compte plus */
