/* appels.h : les fonctions de la banque 2 que la banque 1 appelle (relie.py lit cette liste). Trois arguments au plus ; jamais
   l'adresse d'une chaîne ou d'un tableau const : elle ne vaut que dans sa banque. La banque 2 n'appelle jamais la banque 1. */
/* vers la banque 2 */
void dessine(void);
void dessine_bas(void);
void dessine_liste(void);
void dessine_etat(void);
int ascenseur(int *y);             /* sa hauteur ; *y : son haut */
int bouton_a(int x, int y);        /* le bouton sous (x, y), ou -1 */
int reponse_a(int x, int y);       /* la réponse sous (x, y), ou -1 */
void ajoute_erreur(char *d, int r);    /* le texte de l'erreur r au bout de d */
void bilan(char *d);               /* « 3 fichiers copiés »... */
void texte_suppr(void);            /* la question de la suppression, dans qtexte */
void texte_conflit(void);          /* « 3 fichiers existent déjà » */
void texte_glisser(int cible, int copie);   /* « Déplacer 2 éléments dans NOM », dans msg */
void texte_orphelin(char *d, char *nom, int r);   /* « carte illisible ; ancien NOM : dans ~R0.TMP » */
int interdit(int c);               /* ce caractère ne va pas dans un nom */
void texte_refus(int c);           /* une touche refusée dans un nom, dans msg */
int secteur(void);                 /* le secteur suivant de la source, dans sec ; 0 : erreur */
