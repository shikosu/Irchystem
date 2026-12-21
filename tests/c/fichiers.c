/* créer, écrire, relire et supprimer un fichier */
#include "libc.h"
int main(void) {
    int i, c, n, s;
    if (!creer("essai.txt")) { puts("creation impossible"); return 1; }
    for (i = 0; i < 1000; i++) { ecrire('0' + i % 10); if (i % 100 == 99) ecrire('\n'); }
    if (!fermer()) puts("fermeture");
    if (!ouvrir("essai.txt")) puts("ouverture");
    n = s = 0;
    while ((c = lire()) >= 0) { n++; if (c != '\n') s += c - '0'; }
    printf("%d %d %d\n", n, s, lire());
    printf("%d ", supprimer("essai.txt"));
    printf("%d\n", ouvrir("essai.txt"));
    return 0;
}
