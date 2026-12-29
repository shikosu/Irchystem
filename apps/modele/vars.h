/* vars.h : les variables du modeleur, lues par ses quatre banques de code (rapports 16 et 28). La banque 1 les crée (G vide) ; les autres les
   connaît par extern (G = extern), et relie.py lui donne leurs adresses. Une par ligne ou plusieurs, mais toujours après G. */

enum { L = 640, H = 480, YB = 444, CX = 320, CY = 222, MAXE = 60, OPAQUE = 1, VERRE, FIL, P100 = 800, PMAX = 3200 };
enum { MAJ = 0x22, PANMAX = 900 };
enum { NSMAX = 512, NFMAX = 512, NCMAX = 2048, NTMAX = 256, NCF = 64, BORNE = 9999 };
enum { CHOISI = 0xFA00, TIRER = 3, NIVEAUX = 35 };
enum { BOITE = 1, CYLINDRE, CHANFREIN, CONTOUR, EXTRUDE, COULEUR, MIROIR, NOMMER, QUESTION, TOURNER, TAILLE };      /* mode ; à partir de NOMMER : banque 3 */
enum { FIN = 1, TOUCHER, OUVRIR };  /* ce qui attend la réponse à une question */
enum { VOISINE = 0x3FF, BORD = 0x400, LIMITE = 0x800, PLI = 0x1000, FAIT = 0x2000, SEULE = 0x4000 };       /* une marque des traits (traits.c) */
enum { ZONE2 = 48, ZONE3 = 576, ZONE4 = 4256 };    /* mots laissés aux variables propres aux banques 2, 3 et 4, à la fin de leur banque de code (rapport 23) */

/* Au bout de la banque 4, les tableaux de l'affichage ; elle les lit directement, les autres par lis(b4, ZFC + k) et ecris_mot(). */
enum { ZFN = 8192 - 3 * NFMAX, ZFC = ZFN - NFMAX, ZFT = ZFC - NFMAX, ZPROF = ZFT - NFMAX, ZORDRE = ZPROF - NSMAX, ZT = ZORDRE - 2 * NTMAX };
#define FN ((int *)(0xC000 + ZFN))                /* la normale d'une face, longueur 32 256, dans le repère de la vue (z vers le fond) */
#define FC ((int *)(0xC000 + ZFC))                /* sa couleur : 0 à 6 */
#define FT ((int *)(0xC000 + ZFT))                /* éventail depuis son coin 0 (-1) ou 1 (-2) ; sinon sa place dans T, gardée tant que l'objet est ouvert */
#define T ((int *)(0xC000 + ZT))                  /* un triangle : a, puis b << 8 | c (coins de la face) */
#define prof ((int *)(0xC000 + ZPROF))
#define ordre ((int *)(0xC000 + ZORDRE))
/* Dans banque(3), des données seules : les marques des traits, une par coin, puis les débuts des états d'« annuler » */
enum { ZDEB = NCMAX };

/* l'objet (objet.c, lecture.c) */
G int ns, nf, nc, nt, na, ferme;   /* sommets, faces, coins, triangles des faces concaves, arêtes, volume fermé */
G int S[1536];                     /* x, y, z en 1/10 de mm, repère du fichier */
G int C[2048];                     /* les coins : numéros de sommets, face après face */
G int FD[513];                     /* premier coin de la face ; FD[nf] = nc */
G int bm[3], rayon, dec;           /* unités de la vue : 4 096 à 17 320 du milieu au sommet le plus loin (rayon).
                                      bm : le double du milieu de la boîte ; dec : le décalage à gauche */
G int tampon[2048];                /* ne sert qu'un instant : arêtes comptées ici, ou noms de la liste, 13 mots chacun */
G char erreur[44];                 /* vide : tout va bien. Une copie : le message peut être dans l'une ou l'autre banque */

/* la vue et la fenêtre (modele.c, liste.c) */
G int f, m[9];
G int cap, site, dx, dy, p4, rendu, tourne;    /* la vue (rapport 14 §3) ; p4 : le rayon P en quarts de pixel */
G int foc, tz;                     /* P / R = foc / tz */
G int tous;                        /* F : 1, tous les traits ; 0, les utiles (rapport 24) */
G int objet;                       /* un objet est ouvert, même vide */
enum { INSERER = 2 };              /* liste : celle de I */
G int liste;                       /* la liste est affichée (1 : ouvrir, 2 : insérer) ; ses noms sont dans tampon */
G int sale;                        /* il faut redessiner */
G int fond[512], ramp[224], ips;
G int b4, b5;                      /* les numéros de la banque de code 4 et de celle des marques */
G int nvu;                         /* faces à dessiner, dans prof (trier) */
G char nom[68], lig[120], mes[100];

/* choisir et déplacer (edition.c) */
G int sel[512], nsel;              /* 1 : sommet choisi ; leur nombre */
G int smin[3], smax[3];            /* la boîte de la sélection, 1/10 de mm */
G int axe, grille, geste;          /* axe actif (-1 : aucun) ; rang dans grilles ; geste en cours : 1 tourne, 2 déplace la vue, 3 TIRER */
G int gx, gy, fx[4], fy[4], fl[4]; /* départ des flèches à l'écran ; chacune : vecteur et longueur ; la 4e : extruder */
G int fait, pousse;                /* déplacement déjà appliqué par le tirage ; il a son niveau d'annulation */
G int refus, nsais;                /* le bandeau montre erreur ; caractères tapés dans sais */
G char sais[8];
G int pos, bas, haut, haut0;       /* annuler : l'état présent, le plus ancien, le plus récent */
G int abm[3], adec, arayon, ap, adx, ady, atz, afoc;   /* la vue au début du geste */

/* créer (outils.c, contour.c) */
G int mode;                        /* l'outil ou la question en cours ; 0 : rien */
G int dir[3];                      /* extruder : la direction, longueur 16 384, repère de la vue (z vers le fond) */
G int tmin, tmax;                  /* extruder : les valeurs permises */

/* garder (garder.c) */
G int enreg, enreg0;               /* l'état d'« annuler » qui est dans le fichier ; -1 : plus aucun */
G int perte;                       /* le fichier ouvert contient ce que le modeleur ne garde pas */
G int etat;                        /* ce que montre le titre : 1 l'étoile, 2 l'arrêt attend ; -1 : à refaire */
G int quitte;                      /* la réponse est donnée : finir */
