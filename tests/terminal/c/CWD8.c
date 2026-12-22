/* CWD8.c : écrit son dossier courant (dossier_courant, n° 54) : dans sa sortie (« /A/B\n »), et sur l'UART (« @CWD8 DIR /A/B »). Rend 0.
   Sert à S88f (le dossier courant est hérité du lanceur ; un programme du menu ou de DEMARRE.TXT a la racine). Avec l'argument « a » : attend FERMER (fenêtre de 100 × 60). */
#include "irx8.h"
char b[100]; char a[8];
int main() {
    int n; struct evt e; int f;
    NK->lire_arguments(a, 8);
    n = NK->dossier_courant(b, 98);
    NK->vers_parent(b, n);
    NK->vers_parent("\n", 1);
    ps("@CWD8 DIR "); ps(b); pc('\n');
    if (a[0] == 97) {
        f = NK->fenetre("CWD8", 100, 60);
        NK->effacer(f, 0xFFFF);
        NK->montrer(f);
        while (1) { NK->evenement(f, &e); if (e.type == E_FERMER) return 0; }
    }
    return 0;
}
