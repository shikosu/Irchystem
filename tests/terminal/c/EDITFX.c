/* EDITFX.c : un FAUX éditeur, pour essayer le banc S87 (scenarios8e.py) sans le vrai EDIT.IRX : il ne fait que ce qu'il faut pour vérifier la lecture de l'écran, les touches et la souris
   du banc. Fenêtre « FX.C » de 648 × 500 ; trois lignes de texte (la deuxième commence par une tabulation) ; le curseur (pavé noir de 8 × 15, caractère en blanc) ; la bande d'état GRIS
   (« FX.C  ligne L/3  col C », message à droite). Les flèches déplacent le curseur dans ces trois lignes ; toute autre touche est seulement annoncée.
   UART : « @EDITFX K touche mods » à chaque touche, « @EDITFX A x y boutons » à chaque appui, « @EDITFX FERMER » puis il rend 0. Argument « q » : FERMER est ignoré. */
#include "irx8.h"
char args[16]; char tx[3][20]; char etat[40]; char msg[24];
int f, cl, cc, sourd;

void entier(char *d, int *p, int n) {
    char b[8]; int i = 0, k;
    if (n == 0) { d[(*p)++] = 48; return; }
    while (n) { b[i++] = 48 + n % 10; n = n / 10; }
    while (i) { k = --i; d[(*p)++] = b[k]; }
}
int longueur(char *s) { int n = 0; while (s[n]) n++; return n; }
void dessiner() {
    int l, k, p = 0, x, y;
    char ch[2];
    NK->effacer(f, 0xFFFF);
    for (l = 0; l < 3; l++) {
        for (k = 0; tx[l][k]; k++) {
            ch[0] = tx[l][k] == 9 ? 32 : tx[l][k]; ch[1] = 0;
            if (ch[0] != 32) NK->texte(f, 4 + 8 * k, 2 + 16 * l, ch, 0, 0xF81F);
        }
    }
    x = 4 + 8 * cc; y = 2 + 16 * cl;
    NK->rect(f, x, y, 8, 15, 0);
    ch[0] = tx[cl][cc] ? (tx[cl][cc] == 9 ? 32 : tx[cl][cc]) : 32; ch[1] = 0;
    if (ch[0] != 32) NK->texte(f, x, y, ch, 0xFFFF, 0xF81F);
    NK->rect(f, 0, 484, 648, 16, 0xCE79);
    etat[0] = 'F'; etat[1] = 'X'; etat[2] = '.'; etat[3] = 'C'; etat[4] = 32; etat[5] = 32;
    p = 6;
    etat[p++] = 'l'; etat[p++] = 'i'; etat[p++] = 'g'; etat[p++] = 'n'; etat[p++] = 'e'; etat[p++] = 32;
    entier(etat, &p, cl + 1); etat[p++] = '/'; etat[p++] = '3'; etat[p++] = 32; etat[p++] = 32;
    etat[p++] = 'c'; etat[p++] = 'o'; etat[p++] = 'l'; etat[p++] = 32;
    entier(etat, &p, cc + 1); etat[p] = 0;
    NK->texte(f, 4, 484, etat, 0, 0xCE79);
    if (msg[0]) NK->texte(f, 648 - 4 - 8 * longueur(msg), 484, msg, 0, 0xCE79);
    NK->montrer(f);
}
void texte3(int l, char *s) { int k = 0; while (s[k]) { tx[l][k] = s[k]; k++; } tx[l][k] = 0; }
int main() {
    struct evt e; int p;
    NK->lire_arguments(args, 16);
    sourd = args[0] == 'q';
    texte3(0, "int main() {"); texte3(1, "    return 0;"); texte3(2, "}");
    tx[1][0] = 9;
    f = NK->fenetre("FX.C", 648, 500);
    dessiner();
    ps("@EDITFX OUVERT "); pn(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) {
            ps("@EDITFX FERMER\n");
            if (sourd) continue;
            return 0;
        }
        if (e.type == E_TOUCHE) {
            ps("@EDITFX K "); pn(e.touche); pc(32); pn(e.mods); pc('\n');
            if (e.touche == 0x150 && cc > 0) cc--;
            if (e.touche == 0x14F && tx[cl][cc]) cc++;
            if (e.touche == 0x152 && cl > 0) cl--;
            if (e.touche == 0x151 && cl < 2) cl++;
            if (cc > longueur(tx[cl])) cc = longueur(tx[cl]);
            p = 0; msg[p++] = 'k'; entier(msg, &p, e.touche); msg[p++] = '/'; entier(msg, &p, e.mods); msg[p] = 0;
            dessiner();
        }
        if (e.type == E_APPUI) {
            ps("@EDITFX A "); pn(e.x); pc(32); pn(e.y); pc(32); pn(e.boutons); pc('\n');
            cl = (e.y - 2) / 16; if (cl > 2) cl = 2; if (cl < 0) cl = 0;
            cc = (e.x - 4) / 8; if (cc < 0) cc = 0; if (cc > longueur(tx[cl])) cc = longueur(tx[cl]);
            dessiner();
        }
    }
}
