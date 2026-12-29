/* banque2.c : la deuxième banque de code du Terminal (rapport 16) : l'analyse des lignes, les scripts, ls, cat, Tab, cc, as, gif, play, run.
   Elle n'a AUCUNE variable à elle : toutes sont dans la banque 1 (vars.h), libc comprise. Ses chaînes sont dans son code : elles ne passent à la
   banque 1 que recopiées dans la pile (plus bas). */
#define LIBC                       /* pas libc.h : ses variables sont celles de la banque 1 ; ses fonctions en assembleur : libc.s */
#define NULL 0
int strlen(char *s);
char *strcpy(char *d, char *s);
int strcmp(char *a, char *b);
void *memcpy(void *d, void *s, int n);
int apific(int op, int *adr, int mode, int n);
enum { TLIRE = 256 };
extern int nbfic, tlire[TLIRE];
#include "irx.h"
#define G extern
#include "term/vars.h"
#include "term/appels.h"
#include "term/commun.c"

/* Une chaîne en 0xC000 ou plus est dans CETTE banque de code : la banque 1 lirait autre chose à la même adresse. Elle la reçoit recopiée
   dans la pile (les chaînes écrites ici ont moins de NVU caractères : relie.py le vérifie) ; une chaîne en données passe telle quelle. */
enum { NVU = 64 };

char *vu(char *s, char *d) {
    if ((unsigned)s < 0xC000) return s;
    strcpy(d, s);
    return d;
}

void ecrit(char *s) { char b[NVU]; ecrit_1(vu(s, b)); }
void ecran_ecrit(char *s) { char b[NVU]; ecran_ecrit_1(vu(s, b)); }
void faute(char *nom, int code) { char b[NVU]; faute_1(vu(nom, b), code); }
void faute_txt(char *nom, char *msg) { char b[NVU], c[NVU]; faute_txt_1(vu(nom, b), vu(msg, c)); }
void erreur_arg(char *c, int k) { char b[NVU]; erreur_arg_1(vu(c, b), k); }

#include "term/analyse.c"
#include "term/moteur.c"
#include "term/fichiers.c"
#include "term/tab.c"
#include "term/outils.c"
asm(".include \"libc.s\"");
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
