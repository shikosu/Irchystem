/* mem.c : MEM.IRX (/BIN), la commande mem du Terminal (rapport 08 §4.2) sortie du Terminal faute de place (lot 4B, §7).
   Les places et les fenêtres prises (mem ne se compte pas : sa propre place est ôtée), la carte graphique libre et la pile du noyau. */
#include "term/texte.h"

/* mots × 64, à partir d'un nombre de blocs de 64 mots : (v >> 10, v << 6) */
void mots(unsigned v) { ecrit_32(v >> 10, v << 6, 0); }

int main(void) {
    int t[5], n;
    char a[8];
    if (lire_arguments(a, 8)) {
        faute_txt("mem", "trop d'arguments");
        return tx_fin(2);
    }
    memoire_libre(t, 5);
    ecrit("programmes       ");
    ecrit_n(15 - t[0], 0);
    ecrit(" sur 16\nfen\xEAtres         ");
    ecrit_n(20 - t[1], 0);
    ecrit(" sur 20\ncarte graphique  ");
    mots(t[2]);
    ecrit(" mots libres, plus grand morceau ");
    mots(t[3]);
    ecrit("\npile du noyau    ");
    ecrit_n(t[4], 0);
    ecrit(" mots jamais touch\xE9s\n");
    return tx_fin(0);
}
