/* vars.h : les constantes du Terminal et les variables que ses DEUX banques de code voient (rapport 16). terminal.c l'inclut avec « G » vide (la
   banque 1 les déclare), banque2.c avec « G extern » ; relie.py donne à la banque 2 leurs adresses. Aucune n'a de valeur de départ.
   Les variables qu'une seule banque cite et qui sont propres à la banque 1 restent dans terminal.c, shell.c. */
#define TERM_VARS

enum { L = 600, H = 340, NL = 21, NC = 73, X0 = 15, XM = 11, MAXC = 60, NHIST = 8, NSORTIE = 1600, NBANC = 8000, NSTG = 64 };
enum { K_ECHAP = 0x129, K_ARRIERE = 0x12A };       /* tenue() : 0x100 + code HID (TOUCHE donne T_ARRIERE = 8) */
enum { NLIG = 120, NMOTS = 16, NMOT = 63, NVAR = 16, NSCRIPT = 2048, NARGS = 63 };

/* ---- la saisie et la sortie ---- */
G char cmd[MAXC + 1];              /* la commande tapée */
G int ncmd, maxcmd;                /* maxcmd : 72 moins la longueur de l'invite, 60 au plus */
G int ap;                          /* caractères de cmd après le curseur (flèches gauche et droite) ; 0 : il est au bout */
G int col;                         /* la colonne où l'on écrit */
G char sortie[NSORTIE];            /* ce que écrit un outil (cc, as) : 1 600 caractères au plus */
G char tmp[2 * MAXC + 48];
G int script_on;                   /* un script tourne */

/* ---- le moteur (moteur.c) : 0, la ligne tapée ; 1, le script ---- */
G char lbuf[MAXC + 1];             /* la ligne tapée en train d'être faite (cmd[] sert à l'entrée des programmes) */
G int ligne_on;                    /* la ligne tapée n'est pas finie */
G int x_pos[2], x_lig[2];          /* où l'on en est dans le texte, et à quelle ligne */
G int x_fin[2];                    /* la fin de la commande complète déjà contrôlée */
G int x_op[2], x_code[2];          /* ce qui suit la commande en cours ; le code de la dernière */
G int t_a, t_b, t_op, t_suite;     /* lit_tok() */
G int ech_arret;                   /* Échap a arrêté le programme attaché */
G int ech_ign, ech_t;              /* interrompu() : Échap prise par read ou more, et l'heure (ms) */
G int lect;                        /* read attend sa ligne */
G char rd_nom[10];                 /* la variable de read */
G int dv_let;                      /* developpe() : pour let, une variable vide vaut 0 */
/* les tubes (tube.c) et more */
enum { B_TUBE = 6, NTUBE = 16000 };
G int tb_in, tb_out;               /* la commande en cours lit un tube ; écrit dans un tube */
G int tb_k, tb_nl;                 /* le tampon de son entrée (0 ou 1) et sa longueur */
G int tb_ln;                       /* la longueur de ce qu'elle a écrit dans le tube */
G int more_on;                     /* more attend une touche */
G int mode_ecr;                    /* ecrit() : 0 l'écran, le flux d'écriture de libc, sortie gardée ou tube (terminal.c) */
G int t_n;                         /* mot_cle() : la longueur du mot */
/* les blocs ouverts, ceux de la ligne puis ceux du script */
enum { NPROF = 8, NBL = 2 * NPROF, B_FOR = 10, NFOR = 8000 };
enum { B_SI = 1, B_TQ, B_POUR };
G int nbl, x_base[2];              /* les blocs ouverts ; le premier de chaque contexte */
G int bl_type[NBL], bl_cond[NBL];  /* bl_cond : 1 dans la condition d'un if ou d'un while */
G int bl_deb[NBL], bl_lig[NBL];    /* où reprend un tour de boucle */
G int bl_code[NBL];                /* le code de la boucle : celui du dernier tour */
G int bl_exempt[NBL];              /* suivi d'un « && » ou d'un « || » : rien de ce qu'il fait n'arrête le script (comme sh -e) */
G int bl_mot[NBL], bl_ffin[NBL];   /* for : le mot suivant et la fin de sa liste, dans banque(B_FOR) */
G char bl_var[NBL][9];
G int saut;                        /* 1 : break ; 2 : continue */
G int bk;                          /* la banque de bk_ecrire() et bk_lire() (shell.c) */

/* ---- l'état du shell ---- */
G char vnom[NVAR][9], vval[NVAR][41];  /* les variables, dans l'ordre de création */
G int nvar;
G int code_ret;                    /* $? */
G int ligne_code;                  /* le code de la dernière ligne (une ligne vide : 0, sans toucher à $?) */
G int pendant;                     /* la ligne continue (programme attaché, script) */
G char lex[NLIG + 1];              /* la ligne développée */
G char wb[NLIG + NMOTS + 4];       /* les mots, sans leurs guillemets, chacun fini par 0 */
G char *wq;
G char *lp;                        /* où l'on en est dans la ligne développée */
G char *mot[NMOTS];
G int nmot;
G char *rcible;                    /* la redirection : le nom du fichier (dans wb) */
G int rmode;                       /* 0 : aucune, 1 : >, 2 : >> */
G char numv[8];
/* le script */
G char script[NSCRIPT + 1];
G int nscript, nligne, quitte_s;    /* nligne : la ligne de la commande en cours */
G char sbuf[NLIG + 16];
G char *sp[10];                    /* $0 à $9 : 0 hors d'un script */
G char snom[NMOT + 1];

/* ---- ls, cat (fichiers.c) ---- */
G char fx_l[204];                  /* une ligne ; un nom rempli d'espaces ; un message composé */
G int fx_t[3];                     /* fichier_op(4) : taille haute, taille basse, attributs */
G unsigned fx_rh, fx_rl;           /* octets du fichier ouvert pas encore lus */
G int fx_pos, fx_nb;               /* octet courant et octets du bloc dans tlire[] */
G int fx_err;                      /* 1 : la lecture a échoué */
G int fx_cont;                     /* fx_ligne : 1 si la ligne continue au prochain appel */

/* ---- les jokers (joker.c) ---- */
G char jk_p[66];                   /* le chemin du dossier, avec son « / » ; vide : le dossier courant */
G char *jk_m;                      /* le motif */
G int jk_k;                        /* n° de la prochaine entrée du dossier (lister) ; après un effacement : jk_k-- */
G int jk_f;                        /* 1 : pas les dossiers */
G int jk_t[3];                     /* lister : taille haute, taille basse, attributs */
G char jk_d[80];                   /* le fichier en cours de pour_tous() */

/* ---- la touche Tab (tab.c) ---- */
G char tb_c[14];                   /* ce que les réponses ont en commun */
G int tb_n, tb_max, tb_dos, tb_liste;  /* réponses ; longueur de la plus longue ; la dernière est un dossier ; 1 : on les affiche */
