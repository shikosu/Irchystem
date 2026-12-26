/* ESSFLUX.c : banc S103 (rapport 11 §3.4) : un programme qui garde le flux d'écriture du moniteur OUVERT et ne le ferme jamais ; « arrêté de force », son écriture doit être
   abandonnée (l'ancien fichier reste entier). « essflux NOM » : ouvre une fenêtre (à droite de l'écran), creer(NOM), écrit 3000 octets, puis 256 à chaque image (il y a
   donc une écriture en cours au moment de l'arrêt) ; FERMER : l'écrit sur l'UART et continue. Sur l'UART : « @ESSARR FLUX r » (r = creer), « @ESSARR FERMER w ».
   (Un programme ne doit pas rendre la main avec un fichier ouvert : celui-ci désobéit exprès.) */
#include "irx8.h"
#include "libc.h"
char nom[32];
void ecrit(int n) { while (n--) ecrire('x'); }
int main() {
    struct evt e;
    int f, i, j;
    NK->lire_arguments(nom, 32);
    for (i = 0; nom[i] == ' '; i++) ;
    for (j = 0; nom[i] && nom[i] != ' '; i++, j++) nom[j] = nom[i];
    nom[j] = 0;
    f = NK->fenetre("ESSFLUX", 150, 50);
    NK->placer(f, 960, 620);
    NK->effacer(f, 0x001F);
    NK->montrer(f);
    i = creer(nom);
    if (i) ecrit(3000);
    ps("@ESSARR FLUX "); pn(i); pc('\n');
    NK->images(f, 1);
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) ps("@ESSARR FERMER w\n");
        if (e.type == E_IMAGE) ecrit(256);
    }
}
