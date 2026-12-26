/* PLEIN8.c : plein() ou outil() sur GIF.IMX, la ligne choisie par la lettre donnée en argument ; au retour, écrit « @PLEIN8 lettre code » sur l'UART et rend 0.
   a : sans banque ; b : un chemin, des espaces en trop, la banque 32 ; c : la banque 320 ; d : outil() sans banque ; e : ligne trop longue pour y ajouter la banque */
#include "irx8.h"
struct suite { int pad[57]; int (*plein)(); };
#define TS ((struct suite *)0x1040)
char arg[10], sor[60];
int main() {
    int r, c;
    NK->lire_arguments(arg, 10);
    c = arg[0];
    r = 0;
    if (c == 'a') r = TS->plein("gif.imx femme.ima", sor, 60);
    if (c == 'b') r = TS->plein("  /gif.imx   femme.ima   32", sor, 60);
    if (c == 'c') r = TS->plein("gif.imx femme.ima 320", sor, 60);
    if (c == 'd') r = NK->outil("gif femme.ima", sor, 60);
    if (c == 'e') r = TS->plein("gif.imx                                                          femme.ima", sor, 60);
    ps("@PLEIN8 "); pc(c); pc(' '); pn(r); pc('\n');
    return 0;
}
