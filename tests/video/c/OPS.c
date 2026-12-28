/* OPS.c : « ops OP CHEMIN » : fichier_op(OP, CHEMIN) ; OP = 2 (créer / remplacer) ou 3 (supprimer). UART : @OPS OP résultat.
   Après une création réussie, fichier_op(5) abandonne l'écriture : le fichier n'est pas remplacé. */
#include "commun.h"
int t[4];
int main() {
    int op, r;
    lire_args(); op = nombre();
    while (arg[apos] == ' ') apos++;
    r = NK->fichier_op(op, arg + apos, t);
    ps("@OPS "); pn(op); pc(' '); pn(r); pc('\n');
    if (op == 2 && r == 0) NK->fichier_op(5, arg + apos, t);
    return 0;
}
