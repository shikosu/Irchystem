/* appels.h : les fonctions appelées d'une banque à l'autre (relie.py lit cette liste ; une seule liste par banque). Trois arguments au plus ; jamais l'adresse d'une
   chaîne, d'un tableau const ou d'une fonction : elle ne vaut que dans sa banque. */
/* vers la banque 2 */
int tape(int t, int signe, int entier);
int tapee(int entier);
int ouvre_outil(int t);                  /* la touche ouvre-t-elle un outil ? */
void touche_outil(int t);          /* une touche pendant un outil */
void dessine_outil(void);          /* son bandeau, et le contour */
int extrude(int t);                /* les faces choisies à t de leur départ ; 0 : refusé */
void commence(void);               /* avant un changement de faces, et après */
void finit(void);
void contour_clic(int x, int y);
void clic_couleur(int x);
void duplique(void);                  /* Ctrl+D */
void contour_bouge(int x, int y);
/* vers la banque 3 */
void debut(void);
void montre_liste(void);
void choisit(int i);
void touche_liste(int t);
void dessine_liste(void);
void garde(int sous);              /* Ctrl+S */
void touche_garde(int t);          /* une touche pendant un nom ou une question */
void dessine_garde(void);
int libre(int a);                  /* peut-on fermer l'objet ? Sinon la question est posée */
int touche_outil_ou_question(int t);
void montre_etat(void);
void traits(int tout);             /* refaire les marques des traits */
/* vers la banque 1 */
void prepare(int k);
void boite(void);
void depart(void);
void compte(void);
void ancre(void);
void refaire(int tout);
int face_choisie(int k);
void compte_aretes(void);
void supprime(void);
void tasse(int tout);
void empile(void);
void depile(void);
int ouvre_outil(int t);                  /* de la banque 3 à la 2 : la banque 1 relaie ; tape et tapee aussi */
void traits(int tout);             /* de la banque 2 à la 3, pareil */
int tape(int t, int signe, int entier);
int tapee(int entier);
