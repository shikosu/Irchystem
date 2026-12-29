/* banque3.c : la troisième banque de code du modeleur (rapport 19) : les fichiers (lire un objet, la liste, le départ, enregistrer), placer, assembler.
   Ses variables propres (celles de libc aussi) sont au bout de cette banque (ZONE3) ; aucune n'a de valeur de départ : const, ou rien. */
#include "irx.h"
#include "arret.h"
#include "im1.h"
#include "banques.h"
#include "saisie.h"
#define G extern
#include "vars.h"
#include "appels.h"
#include "commun.c"
#include "calcul.c"
#include "ajouts.c"
#include "assembler.c"
#include "lecture.c"
void ouvre(void);                  /* liste.c */
#include "garder.c"
void plainte(char *n);
int tourne_un(int c, int a, int x, int b, int y);
#include "placer.c"
#include "liste.c"
asm(".include \"adresses.s\"");   /* fait par relie.py */
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
