/* trois_d.h (FAUX) : ma lecture du contrat 07 v0.2 §1, écrite d'après le contrat seul, pour essayer les bancs de tests/3d. (La vraie est lib/trois_d.h.) */
#ifndef TROIS_D_FAUX
#define TROIS_D_FAUX
struct objet { int n; int *xyz; int na; int *aretes; int couleur; };
struct camera { int x, y, z, cap, site, focale, cx, cy; };
void tourner(int *m9, int ax, int ay, int az);
void composer(int *m9, int *a9, int *b9);
void voir(int f, struct camera *c);
int dessiner(int f, struct objet *o, int *m9, int x, int y, int z, struct camera *c);
int sinus(int a);
int cosinus(int a);
#include "trois_d.c"
#endif
