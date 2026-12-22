/* echo.c : « Écho », programme d'essai de l'étape 5 : écrit les touches tapées quand sa fenêtre est
   active. Entrée passe à la ligne, ← efface ; les touches spéciales s'écrivent <xxx>. */
#include "irx.h"

enum { COL = 48, LIG = 12, L = COL * 8 + 16, H = LIG * 16 + 16 };

char ecrit[LIG][COL + 1];
int nl, nc;                        /* ligne et colonne du curseur */
int f;

void ligne_ecran(int i) {
    rect(f, 0, 8 + 16 * i, L, 16, BLANC);
    texte(f, 8, 8 + 16 * i, ecrit[i], NOIR, TRANSPARENT);
    if (i == nl) rect(f, 8 + 8 * nc, 8 + 16 * i + 14, 8, 2, NOIR);   /* le curseur */
}

void tout(void) {
    int i;
    effacer(f, BLANC);
    for (i = 0; i < LIG; i++) ligne_ecran(i);
}

void nouvelle_ligne(void) {
    int i;
    if (nl == LIG - 1) {           /* tout remonte d'une ligne */
        for (i = 0; i < LIG - 1; i++) strcpy(ecrit[i], ecrit[i + 1]);
        ecrit[LIG - 1][0] = 0;
        nc = 0;
        tout();
        return;
    }
    nl++; nc = 0;
    ligne_ecran(nl - 1);
    ligne_ecran(nl);
}

void ajoute(int c) {
    if (nc == COL) nouvelle_ligne();
    ecrit[nl][nc++] = c;
    ecrit[nl][nc] = 0;
}

char *hex = "0123456789ABCDEF";

int main(void) {
    struct evt e;
    int t;
    f = fenetre("Écho", L, H);
    if (f < 0) return 1;
    tout();
    montrer(f);
    while (evenement(f, &e) != FERMER) {
        if (e.type != TOUCHE) continue;
        t = e.touche;
        if (t == T_ENTREE) nouvelle_ligne();
        else if (t == T_ARRIERE) {
            if (nc) ecrit[nl][--nc] = 0;
            ligne_ecran(nl);
        } else {
            if (t >= 0x100 || t < 32) {
                ajoute('<');
                ajoute(hex[t >> 8 & 15]); ajoute(hex[t >> 4 & 15]); ajoute(hex[t & 15]);
                t = '>';
            }
            ajoute(t);
            ligne_ecran(nl);
        }
        montrer(f);
    }
    return 0;
}
