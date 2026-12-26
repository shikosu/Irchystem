/* deuxb.c : essai du code en deux banques (rapport 16). Banque 1 : lit DEUXB.BK2 dans banque(0), l'appelle, et affiche le verdict. */
#include "im1.h"
#include "irx.h"
#include "libc.h"
#include "banques.h"
int res[8], f, tours, faux, tampon[256];
int g(int a, int b, int c);        /* dans la banque 2 */
int boucle(int n);                 /* dans la banque 2 */
asm(".func _g\n ADDI R6,R6,-3\n SW R7,0(R6)\n LI R7,tab\n B va\n");
asm(".func _boucle\n ADDI R6,R6,-3\n SW R7,0(R6)\n LI R7,tab+1\n B va\n");

int fa(int x) { return 3 * x + 1; }
int fb(int n) { return n <= 0 ? 7 : g(n - 1, 0, 0) + 1; }      /* banque 1 -> 2 -> 1 -> 2... */

void dit(int y, char *s, int bon) { texte(f, 8, y, s, 0, -1); texte(f, 230, y, bon ? "OK" : "ECHEC", bon ? 0x0400 : 0xF800, -1); }

int main(void) {
    struct evt e;
    int k, n, i;
    tours = k = 0;
    f = fenetre("Deux banques", 300, 130);
    if (ouvrir("DEUXB.BK2") && !apific(7, &n, 0, 1))
        while (!apific(7, tampon, 0, 256) && nbfic) {
            n = nbfic;
            ecrire_banque(banque(0), k, tampon, n);
            k += n;
        }
    res[0] = k;
    if (!k) {
        dit(8, "DEUXB.BK2 absent", 0);
        montrer(f);
    } else {
        res[1] = banque(0) - BANK1;
        res[2] = g(20, 300, 4000);
        res[3] = fb(30);
        for (i = 0; i < 20000; i++) if (g(i, 1, 2) != 3 * i + 4) faux++;
        images(f, 1);
        res[4] = boucle(500);
        images(f, 0);
        effacer(f, 0xFFFF);
        dit(8, "aller et retour", res[2] == 4361);
        dit(30, "30 appels l'un dans l'autre", res[3] == 37);
        dit(52, "20 000 appels", !faux);
        dit(74, "500 images en banque 2", res[4] == 2000);
        montrer(f);
        res[5] = 1234;
    }
    while (evenement(f, &e) != FERMER) ;
    return 0;
}
