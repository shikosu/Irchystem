/* trois_d.h : la bibliothèque 3D d'Irchystem (rapport 07 §1). Tout en entiers ; angles sur 256 pas par tour ;
   sinus et cosinus en Q14 (16 384 = 1). La carte fait les produits par la matrice, la projection et le tracé
   (SET_VIEW, SET_MATRIX, VERTEX, LINE_V : fonctions 22 à 25 du noyau).

   Repère de la carte : x vers la droite, y vers le haut, z droit devant la caméra ; l'écran reçoit
   xs = cx + f·xe/ze, ys = cy − f·ye/ze. Matrices : 9 entiers en Q14 rangés par lignes (m9[3·i + j]).

   Un objet :
       int cube_s[24] = { -100,-100,-100, 100,-100,-100, ... };    x, y, z de chaque sommet
       int cube_a[24] = { 0,1, 1,2, 2,3, 3,0, ... };               deux numéros par arête
       struct objet cube = { 8, cube_s, 12, cube_a, BLANC };
   puis, à chaque image :
       voir(f, &cam);  tourner(m, ax, ay, az);  dessiner(f, &cube, m, x, y, z, &cam);  montrer(f);
   Les arêtes rangées en chemins (a-b, b-c, c-d…) partent deux par deux (un LINE_V pour deux).

   Ce fichier inclut trois_d.c (une seule unité de compilation). Sur l'IM-1, trois_d.c appelle le noyau
   par sa table de 0x1040 (irx.h n'est pas nécessaire) ; ailleurs (clang, sur le Mac), il appelle
   sommets(), matrice(), sommet() et lignes(), que l'essai fournit. */
#ifndef TROIS_D_H
#define TROIS_D_H

struct objet {                     /* un objet en fil de fer */
    int n;  int *xyz;              /* n sommets (256 au plus) : x, y, z à la suite */
    int na; int *aretes;           /* na arêtes : deux numéros de sommets à la suite */
    int couleur;
};
struct camera { int x, y, z, cap, site, focale, cx, cy; };   /* position, angles, focale en pixels,
                                                                 centre de l'image dans la zone utile */

int  sinus(int a);                 /* Q14, a en pas de 1/256 de tour (toute valeur : modulo 256) */
int  cosinus(int a);
void tourner(int *m9, int ax, int ay, int az);     /* m9 = Rz(az)·Ry(ay)·Rx(ax), en Q14 */
void composer(int *m9, int *a9, int *b9);          /* m9 = a9·b9 ; m9 peut être a9 ou b9 */
void voir(int f, struct camera *c);                /* SET_VIEW : centre (cx, cy), focale */
int  dessiner(int f, struct objet *o, int *m9, int x, int y, int z, struct camera *c);
                                   /* l'objet tourné de m9 et posé en (x, y, z) : 0, ou −1 (rien) si o->n > 256 */

#include "trois_d.c"
#endif
