/* #define, #ifdef imbriqués, macros qui en citent d'autres */
#include "libc.h"
#define TAILLE 5
#define DOUBLE (TAILLE * 2)
#define TEXTE "defini"
#define BOUCLE for (i = 0; i < TAILLE; i++)
#define VIDE
#ifdef IM1
#define CIBLE "im1"
#else
#define CIBLE "mac"
#endif
#ifndef TAILLE
int erreur ici;
#else
#ifdef RIEN
encore une erreur
#else
int ok = 1;
#endif
#endif
#ifdef VIDE
int vide VIDE = 2;
#endif
#undef TAILLE
#define TAILLE 7   /* commentaire */
int t[TAILLE];
int main(void) {
    int i;
    printf("%d %s %s %d %d %d\n", DOUBLE, TEXTE, CIBLE, ok, vide, sizeof(t));
    BOUCLE t[i] = i; // commentaire de fin
    printf("%d /* pas un commentaire */ // non plus\n", t[6]);
    return 0;
}
