/* banque2.c : la deuxième banque de code du modeleur (rapport 16) : lire un objet, la liste, le départ. Bientôt les outils de l'étape 3.
   Ses variables propres (celles de libc et de lecture.c) sont dans zone2 de la banque 1 ; aucune n'a de valeur de départ : const, ou rien. */
#include "irx.h"
#include "im1.h"
#define G extern
#include "vars.h"
#include "appels.h"
#include "commun.c"
#include "lecture.c"
#include "liste.c"
asm(".include \"adresses.s\"");   /* fait par relie.py */
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
