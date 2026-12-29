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
void clic_couleur(int x);
void duplique(void);               /* Ctrl+D */
int choisies(void);
void morceau(void);
void colore(int c);
void symetrie(int a);
void dessine_couleurs(void);
/* vers la banque 4 */
void scene(void);
void choisit_ici(int x, int y, int maj);
void prepare_faces(int tout);
void face_neuve(int k, int c);
void traits(int tout);             /* refaire les marques des traits */
/* vers la banque 1 */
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
void change_choix(int *c, int n, int ajoute_);
/* entre les banques 2, 3 et 4 : la banque 1 relaie */
int ouvre_outil(int t);
int tape(int t, int signe, int entier);
int tapee(int entier);
void commence(void);
void finit(void);
int choisies(void);
void morceau(void);
void colore(int c);
void symetrie(int a);
void dessine_couleurs(void);
void face_neuve(int k, int c);
void traits(int tout);
