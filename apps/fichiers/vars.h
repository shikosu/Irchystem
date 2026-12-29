/* vars.h : les variables du gestionnaire de fichiers, lues par ses deux banques de code (rapport 16). La banque 1 (apps/fichiers.c)
   les crée (G vide) ; la banque 2 les connaît par extern (G = extern), et relie.py lui donne leurs adresses. Toujours après G, et
   SANS valeur de départ (main les donne). */

enum { L0 = 440, H0 = 380, YL = 22, RH = 18, BAS = 52, MAXE = 400, NNOM = 13, TE = 16, PMAX = 128, COURT = 63 };
enum { G_DOSSIER = 0, G_PROG, G_TEXTE, G_IMAGE, G_OBJET, G_AUTRE };
enum { K_F2 = 0x13B, K_F5 = 0x13E, K_F7 = 0x140 };
enum { NBT = 7, B_OUVRIR = 0, B_COPIER, B_COUPER, B_COLLER, B_RENOMMER, B_SUPPR, B_DOSS };
/* ce que fait le clavier : la liste, un nom qu'on écrit, une question */
enum { M_NORM = 0, M_NOM, M_QUEST };
enum { Q_SUPPR = 0, Q_REMPL, Q_PROT, Q_ARRET };
/* le travail en cours (rapport 34 §4) */
enum { J_NON = 0, J_COPIE, J_DEPL, J_SUPPR, J_RENOMME };
enum { PH_EXAMEN = 1, PH_FAIT, PH_FICHIER };
enum { P_DEMANDER = 0, P_REMPLACER, P_PASSER };
enum { NIV = 12, PART = 12 };      /* PART : ms de travail par image */

G int f;                           /* la fenêtre */
G int L, H, NR;                    /* sa zone utile, ses lignes */
G char ici[PMAX];                  /* le dossier montré : « / » ou « /A/B » */

/* les entrées : TE mots chacune dans banque(bk_e) (nom, genre et attributs, taille) ; ord[] : leur ordre */
G int bk_e, bk_x;                  /* les banques des entrées, et des noms gardés pendant qu'on relit */
G int ord[MAXE], sel[MAXE], ne;    /* à la place i : la case de l'entrée ; choisie ou non (par case de la liste) */
G int haut, cur, ancre;            /* 1re ligne montrée, ligne du clavier, départ d'un choix par Maj */
G int ent[TE];                     /* l'entrée lue : ent[0..12] le nom, ent[13] genre << 8 | attributs, ent[14] et [15] la taille */
G int ent2[TE];
G char msg[80];                    /* le message du bas */
G int libre_t[5], libre_et;        /* place_carte : 1 le compte est en cours, 0 fait, -1 raté */

G int mode, qui;                   /* M_..., et la question posée */
G char qtexte[80];
G char saisie[16];                 /* le nom qu'on écrit */
G int pos;                         /* le curseur dedans (lib/saisie.h) */
G int ren;                         /* la ligne que l'on renomme ; -1 : un nouveau dossier */
G int cnb;                         /* le presse-papiers de la fenêtre : nombre de noms */
G char orph;                       /* le chiffre du ~Rn.TMP où l'ancien fichier est resté ; 0 : aucun */
G int cible_g;                     /* glisser : la ligne du dossier visé, -2 « ^ », -1 rien */

G int bk_p, bk_j;                  /* les noms retenus (Copier, Couper) et ceux du travail en cours */
G int job, ph;
G int nit, it, niv;                /* les noms du travail, celui où l'on en est, la profondeur */
G char nm[16];                     /* le nom de l'entrée en cours */
G unsigned nf, nd, nconf;          /* l'examen : fichiers, dossiers, déjà là */
G unsigned fait, faitd, passe;     /* faits, dossiers enlevés, passés */
G unsigned tot, avc;               /* secteurs à copier, copiés */

/* la copie d'un fichier */
G unsigned sec[256], fat[256];
G unsigned clh, cll, fah, fal;     /* le cluster en cours de la source ; le secteur de FAT présent dans fat */
G int cls, fok;
G unsigned eh, el, wfh, wfl;       /* octets écrits ; 1er cluster de ma copie */
