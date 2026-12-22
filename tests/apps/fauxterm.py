#!/usr/bin/env python3
"""fauxterm.py : un FAUX Terminal (TERMINAL.IRX) écrit par moi d'après le rapport 06 §3, seulement pour essayer le banc des scénarios « Terminal » (OCR de
l'écran, saisie, ←, ↑/↓, Entrée, défilement) sur le vrai noyau du rapport 05 : il ne sait ni ls, ni cat, ni cc… (les vrais seront ceux de `apps/`). Commandes :
`aide`, `efface`, `heure` (14:05:09 fixe) ; 60 caractères au plus par commande, flèches ←/→ sans effet (contrat 06 v0.2), sinon « NOM: commande inconnue »."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import progs6 as P6   # noqa: E402

FAUXTERM_C = r'''#include "tnoyau6.h"
char L[21][74]; int n; int nh; char H[8][70]; int ih;
void dessine(int f) {
    int i, m;
    NK->rect(f, 0, 0, 600, 340, 0xFFFF);
    NK->rect(f, 0, 0, 10, 340, 0xCE79);
    NK->rect(f, 10, 0, 1, 340, 0);
    NK->rect(f, 2, 4, 6, 300, 0x6B6D);
    for (i = 0; i <= n; i++) NK->texte(f, 15, 2 + 16 * i, L[i], 0, 0xFFFF);
    m = 0; while (L[n][m]) m++;
    NK->rect(f, 15 + 8 * m, 2 + 16 * n, 8, 15, 0);
    NK->montrer(f);
}
void ligne_vide() { int i, j;
    if (n < 20) { n++; L[n][0] = 0; return; }
    for (i = 0; i < 20; i++) { for (j = 0; j < 74; j++) L[i][j] = L[i + 1][j]; }
    L[20][0] = 0;
}
void sortie(char *s) { int j = 0; while (s[j]) { L[n][j] = s[j]; j++; } L[n][j] = 0; ligne_vide(); }
void invite() { char *p = "irchystem> "; int j = 0; while (p[j]) { L[n][j] = p[j]; j++; } L[n][j] = 0; }
int egal(char *a, char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }
void entree() {
    char *c = L[n] + 11; int j, k;
    if (*c) {
        if (nh < 8) nh++;
        for (k = 7; k > 0; k--) for (j = 0; j < 70; j++) H[k][j] = H[k - 1][j];
        for (j = 0; j < 70; j++) H[0][j] = c[j];
    }
    ih = -1;
    ligne_vide();
    if (egal(c, "aide")) { sortie("ls cat rm cc as heure efface aide"); }
    else if (egal(c, "efface")) { for (j = 0; j < 21; j++) L[j][0] = 0; n = 0; }
    else if (egal(c, "heure")) { sortie("14:05:09"); }
    else if (*c) { sortie("commande inconnue"); }
    invite();
}
void rappel(int d) { char *c = L[n] + 11; int j;
    ih += d; if (ih < -1) ih = -1; if (ih >= nh) ih = nh - 1;
    if (ih < 0) { c[0] = 0; return; }
    for (j = 0; j < 70; j++) c[j] = H[ih][j];
}
int main() {
    struct evt e; int f, m;
    f = NK->fenetre("Terminal", 600, 340);
    pc('@'); ps("TERM OUVERT "); pn(f); pc('\n');
    n = 0; nh = 0; ih = -1; invite();
    dessine(f);
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) return 0;
        if (e.type == E_TOUCHE) {
            m = 0; while (L[n][m]) m++;
            if (e.touche == 13) entree();
            else if (e.touche == 8) { if (m > 11) L[n][m - 1] = 0; }
            else if (e.touche == 0x152) rappel(1);
            else if (e.touche == 0x151) rappel(-1);
            else if (e.touche >= 32 && e.touche < 256 && m < 71) { L[n][m] = e.touche; L[n][m + 1] = 0; }
            else continue;
            dessine(f);
        }
    }
}
'''

if __name__ == '__main__':
    p = P6.compiler_c('FAUXTERM', FAUXTERM_C)
    print(p, os.path.getsize(p) // 2, 'mots')
