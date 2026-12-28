/* BUR.c : « bur » : une petite fenêtre présente sur tous les bureaux (envoyer(f, -1)). Touches 0 à 3 : aller_bureau(n) ; q : quitte. */
#include "commun.h"
int main() {
    struct evt e; int f;
    f = NK->fenetre("BUR", 100, 40);
    NK->placer(f, 1100, 600);
    NK->effacer(f, 0xFFE0); NK->montrer(f);
    NK->envoyer(f, -1);
    ps("@BUR OUVERT "); pn(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) return 0;
        if (e.type == E_TOUCHE) {
            if (e.touche >= '0' && e.touche <= '3') { NK->aller_bureau(e.touche - '0'); ps("@BUR B "); pn(NK->bureau()); pc('\n'); }
            if (e.touche == 'q') { ps("@BUR FIN\n"); return 0; }
        }
    }
}
