/* eteindre.c : ETEINDRE.IRX (/BIN), la commande eteindre (rapport 11 §4) : demande au noyau d'arrêter Irchystem, comme « Éteindre » dans le
   menu du fond, et finit aussitôt. Un texte pas enregistré est attendu ; à la fin, l'écran d'arrêt. */
#include "irx.h"
#include "arret.h"

char a[8];

int main(void) {
    if (lire_arguments(a, 8)) {
        puts("eteindre : trop d'arguments");
        return 2;
    }
    if (version() < 0x0B01) {      /* pas de fonction 59 */
        puts("eteindre : IRCHYS.IMX est trop ancien");
        return 1;
    }
    arret(ARRET_ETEINT);
    return 0;
}
