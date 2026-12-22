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
int rvb(int r, int v, int b) { return (r & 0xF8) << 8 | (v & 0xFC) << 3 | (b >> 3 & 31); }
