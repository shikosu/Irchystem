/* deuxb2.c : la banque 2 de l'essai (rapport 16). Pas de variable à elle : celles de la banque 1, déclarées extern et nommées dans faire.sh. */
#include "im1.h"
#include "irx.h"
extern int f, tours;
int fa(int x);                     /* dans la banque 1 */
int fb(int n);                     /* dans la banque 1 */
asm(".include \"vars.s\"");

int g(int a, int b, int c) { if (!b && !c) return fb(a); return fa(a) + b + c; }

int boucle(int n) {
    struct evt e;
    int k;
    k = 0;
    while (tours < n) {
        evenement(f, &e);          /* change de tâche pendant que BANK1 = banque 2 */
        tours++;
        rect(f, tours % 280, 60, 8, 8, tours * 77);
        texte(f, 8, 30, "chaine de la banque 2", 0, -1);
        montrer(f);
        k += fa(1);
    }
    return k;
}
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
