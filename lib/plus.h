/* plus.h : les fonctions 62 à 69 du noyau (rapport 30, version 0x0F01 ; 66 : rapport 36, 0x0F02) : presse-papiers, fenêtres que l'on étire, réglages. À inclure
   après irx.h. À part, comme arret.h, pour qu'irx.h ne prenne pas plus de place de noms dans cc.
   Avant 0x0F01, ces places de la table sont vides (un appel relancerait le moniteur) : regarder version() d'abord. */
struct noyau_plus {
    int (*presse)(int op, int pos, int *d, int n);                 /* 62 */
    void (*etirable)(int f, int lmin, int hmin);                   /* 63 */
    int (*redimensionner)(int f, int large, int haut);             /* 64 */
    int (*reglage)(int op, int v);                                 /* 65 */
    int (*temps_place)(int p, unsigned *t);                        /* 66 : version 0x0F02 */
    int (*passer_devant)(int f);                                   /* 67 : version 0x0F03 */
    int (*entree_prete)(void);                                     /* 68 */
    int (*repetition)(int f, int oui);                             /* 69 : version 0x0F04 */
};
#define NOYAU_PLUS ((struct noyau_plus *)0x107E)   /* 0x1040 + 62 */

/* Le presse-papiers : un seul texte pour tout le système, un caractère par mot, 8 192 au plus, lignes finies par '\n'. Copier : vider,
   puis ajouter, sans evenement() entre les deux.
   PRESSE_NB : le nombre de caractères gardés ; PRESSE_VIDE : 0 ; PRESSE_AJOUTE : met d[0..n-1] à la fin, rend le nombre mis (moins que n :
   c'est plein) ; PRESSE_LIT : copie dans d au plus n caractères à partir de pos, rend leur nombre. -10 : op, pos ou n faux. */
enum { PRESSE_NB = 0, PRESSE_VIDE, PRESSE_AJOUTE, PRESSE_LIT, PRESSE_MAX = 8192 };
int presse(int op, int pos, int *d, int n) { return NOYAU_PLUS->presse(op, pos, d, n); }

/* L'événement TAILLE : l'utilisateur a étiré la fenêtre ; x, y = la zone utile demandée. Rien n'a encore changé : c'est au programme
   d'appeler redimensionner(), puis de tout redessiner. */
enum { TAILLE = 10 };
void etirable(int f, int lmin, int hmin) { NOYAU_PLUS->etirable(f, lmin, hmin); }      /* jamais sous lmin x hmin ; lmin = 0 : ne s'étire plus */
int redimensionner(int f, int large, int haut) { return NOYAU_PLUS->redimensionner(f, large, haut); }   /* 1 : zone utile blanche, images
                                   cachées rendues ; 0 : la fenêtre garde sa taille et son image */

/* Les réglages : reglage(REG_FOND, 0) lit, reglage(REG_ECRIT + REG_FOND, v) écrit (0 ; -10 : valeur ou op faux). Rien n'est écrit
   sur la carte SD : REGLAGES.TXT est lu une fois au départ. */
enum { REG_FOND = 0, REG_SOURIS, REG_ECRIT = 16 };     /* couleur RGB565 ; vitesse de la souris en seizièmes, 4 à 64 */
int reglage(int op, int v) { return NOYAU_PLUS->reglage(op, v); }

/* Le temps de processeur de la place p depuis son lancement, en ms sur 32 bits : t[0] fort, t[1] faible. Rend 1 ; 0 : place libre ;
   -1 : p hors de 0 à 15. Version 0x0F02. */
int temps_place(int p, unsigned *t) { return NOYAU_PLUS->temps_place(p, t); }

/* Version 0x0F03 (rapport 38 §7). passer_devant : ma fenêtre f passe devant et prend le clavier, comme par un clic sur son cadre ; 1, ou
   0 (pas à moi, ou sur un autre bureau). entree_prete : le nombre de caractères que lire_parent() rendrait sans attendre ; 0 : il
   attendrait ; -1 : la fin de l'entrée, ou pas de parent. */
int passer_devant(int f) { return NOYAU_PLUS->passer_devant(f); }
int entree_prete(void) { return NOYAU_PLUS->entree_prete(); }

/* Version 0x0F04. Dans ma fenêtre f, une touche tenue se répète (oui = 1) : après 0,4 s, 30 TOUCHE par seconde au plus, jamais plus d'une
   en attente. Caractères, flèches, Début, Fin, Page haut et bas, Suppr, Retour arrière ; ni Entrée, ni Échap, ni F1 à F12, ni avec Ctrl ou
   Alt. Au départ : non. Rend 1, ou 0 (pas à moi, ou noyau plus ancien : rien ne se passe). */
int repetition(int f, int oui) { return version() >= 0x0F04 ? NOYAU_PLUS->repetition(f, oui) : 0; }
