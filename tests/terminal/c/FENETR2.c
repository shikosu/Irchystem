/* FENETR2.c : ouvre une petite fenêtre (200 × 100) et n'écrit RIEN dans sa sortie tant qu'on ne la ferme pas. FERMER : écrit « apres » dans ma sortie (le Terminal l'a
   détaché : ce texte ne doit PAS arriver à l'écran), @FENETR2 FERMER sur l'UART, rend 9. Avec l'argument « s » (sourd) : FERMER est seulement annoncé (@FENETR2 SOURD) et
   ignoré, seul terminer(p, 1) l'arrête. Sert aux bancs S85 (kill) et S86 (contrat 08 §3.6 : « sa sortie d'après n'est pas écrite ») : une petite fenêtre ne cache pas le Terminal. */
#include "irx8.h"
char buf[8];
int main() {
    struct evt e; int f, sourd;
    NK->lire_arguments(buf, 8);
    sourd = buf[0] == 115;
    f = NK->fenetre("FEN2", 200, 100);
    NK->effacer(f, 0xFFFF);
    NK->montrer(f);
    ps("@FENETR2 OUVERT "); pn(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) {
            if (sourd) { ps("@FENETR2 SOURD\n"); continue; }
            NK->vers_parent("apres\n", 6);
            ps("@FENETR2 FERMER\n");
            return 9;
        }
    }
}
