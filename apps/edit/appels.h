/* appels.h : les fonctions appelées d'une banque de code à l'autre (rapport 16 ; relie.py lit cette liste). Trois arguments au plus ; jamais
   l'adresse d'une chaîne, d'un tableau const ou d'une fonction : elle ne vaut que dans sa banque. */
/* vers la banque 2 */
int lit_fichier(void);
int enregistre(void);
void compile(void);
void lance(int deb);
void erreur_suivante(void);
void quitte(void);
void reponse(int t);
void saisie(int t);
void ouvre_invite(int m);
void suivant(int d);
void decale(int maj);
int colorie(int *s, int com, int voir);
/* vers la banque 1 */
int lire(void);
int ecrire(int c);
int fermer(void);
int atoi(char *s);
void raz_fichier(void);
void charge(int y);
int longueur(int y);
void lis(int c, int *d);
void ecris(int c, int *d);
int modifie(int genre);
int bornes(void);
void ferme(void);
int etat_id(void);
void va_ligne(int n);
void marque(int quoi);
