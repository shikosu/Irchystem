/* banque2.c : la deuxième banque de code du modeleur (rapport 16) : les outils.
   Ses variables propres sont au bout de cette banque (ZONE2) ; aucune n'a de valeur de départ : const, ou rien. */
#include "irx.h"
#include "im1.h"
#include "banques.h"
#define G extern
#include "vars.h"
#include "appels.h"
#include "commun.c"
#include "calcul.c"                /* sa copie, et ses accumulateurs */
#include "contour.c"
#include "ajouts.c"
#include "outils.c"
asm(".include \"adresses.s\"");   /* fait par relie.py */
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
