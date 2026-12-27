/* libirx.c : les appels au noyau, par sa table de 0x1040 (incluse par irx.h). Une fonction que le
   programme n'appelle pas ne prend pas de place. */

int version(void) { return NOYAU->version(); }
int fenetre(char *titre, int large, int haut) { return NOYAU->fenetre(titre, large, haut); }
void fermer_fenetre(int f) { NOYAU->fermer_fenetre(f); }
void titre(int f, char *s) { NOYAU->titre(f, s); }
void placer(int f, int x, int y) { NOYAU->placer(f, x, y); }
int evenement(int f, struct evt *e) { return NOYAU->evenement(f, e); }
void images(int f, int oui) { NOYAU->images(f, oui); }
void montrer(int f) { NOYAU->montrer(f); }
void effacer(int f, int c) { NOYAU->effacer(f, c); }
void rect(int f, int x, int y, int l, int h, int c) { NOYAU->rect(f, x, y, l, h, c); }
void ligne(int f, int x0, int y0, int x1, int y1, int c) { NOYAU->ligne(f, x0, y0, x1, y1, c); }
void texte(int f, int x, int y, char *s, int encre, int papier) { NOYAU->texte(f, x, y, s, encre, papier); }
void copie(int f, int sx, int sy, int l, int h, int x, int y) { NOYAU->copie(f, sx, sy, l, h, x, y); }
void cible(int f) { NOYAU->cible(f); }
void place(int n) { NOYAU->place(n); }
int ms(void) { return NOYAU->ms(); }
int lancer(char *nom) { return NOYAU->lancer(nom); }
void quitter(int code) { NOYAU->quitter(code); }
int banque(int n) { return NOYAU->banque(n); }
int ecran_large(void) { return NOYAU->ecran_large(); }
int ecran_haut(void) { return NOYAU->ecran_haut(); }
int carte(void) { return NOYAU->carte(); }
void sommets(int f, int vue_x, int vue_y, int focale) { NOYAU->sommets(f, vue_x, vue_y, focale); }
void matrice(int *m9, int *t3) { NOYAU->matrice(m9, t3); }
void sommet(int i, int x, int y, int z, int c) { NOYAU->sommet(i, x, y, z, c); }
void lignes(int i0, int i1, int i2) { NOYAU->lignes(i0, i1, i2); }
int dossier(int n, char *nom, int *taille) { return NOYAU->dossier(n, nom, taille); }
int outil(char *ligne, char *sortie, int max) { return NOYAU->outil(ligne, sortie, max); }
void heure(int *h, int *m, int *s) { NOYAU->heure(h, m, s); }
void regler_heure(int h, int m, int s) { NOYAU->regler_heure(h, m, s); }
int bureau(void) { return NOYAU->bureau(); }
void aller_bureau(int n) { NOYAU->aller_bureau(n); }
int fenetres(int *t, int max) { return NOYAU->fenetres(t, max); }
void envoyer(int f, int n) { NOYAU->envoyer(f, n); }
int tenue(int code) { return NOYAU->tenue(code); }
int souris(int f, int *x, int *y) { return NOYAU->souris(f, x, y); }
int lancer_avec(char *nom, char *ligne, int lien) { return NOYAU->lancer_avec(nom, ligne, lien); }
int lire_arguments(char *d, int max) { return NOYAU->lire_arguments(d, max); }
int ma_place(void) { return NOYAU->ma_place(); }
int info_place(int p, char *nom, int *t) { return NOYAU->info_place(p, nom, t); }
int terminer(int p, int force) { return NOYAU->terminer(p, force); }
int memoire_libre(int *t, int max) { return NOYAU->memoire_libre(t, max); }
void depuis_depart(int *t) { NOYAU->depuis_depart(t); }
int vers_parent(char *s, int n) { return NOYAU->vers_parent(s, n); }
int lire_enfant(int p, char *d, int max) { return NOYAU->lire_enfant(p, d, max); }
int vers_enfant(int p, char *s, int n) { return NOYAU->vers_enfant(p, s, n); }
int lire_parent(char *d, int max) { return NOYAU->lire_parent(d, max); }
int fin_enfant(int p, int *code) { return NOYAU->fin_enfant(p, code); }
void detacher(int p) { NOYAU->detacher(p); }
int fichier_op(int op, char *chemin, int *t) { return NOYAU->fichier_op(op, chemin, t); }
int lister(char *chemin, int n, char *nom, int *t) { return NOYAU->lister(chemin, n, nom, t); }
int renommer(char *de, char *vers) { return NOYAU->renommer(de, vers); }
int place_carte(int *t) { return NOYAU->place_carte(t); }
int changer_dossier(char *chemin) { return NOYAU->changer_dossier(chemin); }
int dossier_courant(char *d, int max) { return NOYAU->dossier_courant(d, max); }
int creer_dossier(char *chemin) { return NOYAU->creer_dossier(chemin); }
int enlever_dossier(char *chemin) { return NOYAU->enlever_dossier(chemin); }
int plein(char *ligne, char *sortie, int max) { return NOYAU->plein(ligne, sortie, max); }
int cacher(int f, int n, unsigned *adr) { return NOYAU->cacher(f, n, adr); }
int ecrire_carte(int *adr, int mode, int n) {      /* avant 0x0D01, la place 60 de la table vaut 0 */
    if (NOYAU->ecrire_carte) return NOYAU->ecrire_carte(adr, mode, n);
    return apific(9, adr, mode, n);
}
/* putchar() et getchar() des .IRX (irx.h les renomme avant libc.h) : la sortie et l'entrée du programme texte (rapport 08 §2.3) */
void putchar_irx(int c) {
    char ch;
    ch = c;
    NOYAU->vers_parent(&ch, 1);
}
int getchar_irx(void) {
    char ch;
    if (NOYAU->lire_parent(&ch, 1) < 1) return -1;
    return ch;
}
int rvb(int r, int v, int b) { return (r & 0xF8) << 8 | (v & 0xFC) << 3 | (b >> 3 & 31); }
