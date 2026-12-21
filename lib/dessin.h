/* dessin.h : dessiner avec la carte graphique. Tout passe par sa file de commandes : une
   fonction revient dès que ses mots sont dans la file, et la carte dessine pendant que le
   programme continue. Couleurs : RGB565, voir rvb(). */
#ifndef DESSIN
#define DESSIN
#include "im1.h"

struct surface {                   /* une image dans la mémoire de la carte */
    unsigned h, l;                 /* adresse : bits 21-16, puis 15-0 */
    int large, haut;               /* en pixels ; la largeur est paire */
};

int gdebut(void);                  /* 0 = pas de carte graphique ; vide la mémoire d'images */
void gplace(int n);                /* attend n places dans la file (1024 au plus) */
int gsurface(struct surface *s, int large, int haut);              /* réserve ; 0 = plus de place */
void gaffiche(struct surface *s, int mode);        /* mode : 1 normal, 5 pixels doublés, + 8 texte */
void gechange(struct surface *s);  /* s devient l'image affichée au prochain balayage */
void gattend(void);                /* attend que tout soit dessiné */

void gcible(struct surface *s);    /* où l'on dessine */
void gsource(struct surface *s);   /* d'où l'on copie */
void gefface(int c);               /* toute la cible */
void grect(int x, int y, int l, int h, int c);
void gligne(int x0, int y0, int x1, int y1, int c);
void gcopie(int sx, int sy, int l, int h, int x, int y);
void gcle(int c);                  /* couleur transparente de gsprite */
void gsprite(int sx, int sy, int l, int h, int x, int y);

void gencre(int encre, int papier);                /* couleurs du texte */
void gtexte(int x, int y, char *s);                /* caractères de 8 x 16 */

int rvb(int r, int v, int b);      /* composantes de 0 à 255 */

#include "dessin.c"
#endif
