/* MOLETTE.c : le programme d'essai des bancs S104 à S107 (rapport 13 : la molette). « molette NOM X Y » : une fenêtre de 300 x 200 dont le cadre est en (X, Y),
   et une petite fenêtre témoin en bas à droite de l'écran. Chaque événement de la grande fenêtre est écrit sur l'UART :
       @MOL NOM E type f x y boutons touche mods
   Commandes (touches à la grande fenêtre ; l'événement TOUCHE est écrit comme les autres) :
       D  faire la sourde oreille 8 s : seuls les événements de la petite fenêtre sont lus, la file de la grande se remplit
       b  aller sur le bureau 1, y rester 3 s, revenir
       o  outil("cc.imx ... BONJOUR.C")
   La petite fenêtre est créée d'abord : la grande est devant et active au départ. */
#include "irx8.h"
char args[40], sortie[64];
char nom;
int f, g;
struct evt e, eg;

void debut(char *mot) { ps("@MOL "); pc(nom); pc(' '); ps(mot); }
void val(int n) { pc(' '); pn(n); }
void attendre(int ms) {                 /* par les IMAGE de la petite fenêtre : la file de la grande n'est pas lue */
    int t0;
    t0 = NK->ms();
    NK->images(g, 1);
    while ((unsigned)(NK->ms() - t0) < (unsigned)ms) NK->evenement(g, &eg);
    NK->images(g, 0);
}
int nombre(int *i) {
    int n = 0;
    while (args[*i] == ' ') (*i)++;
    while (args[*i] >= '0' && args[*i] <= '9') n = n * 10 + args[(*i)++] - '0';
    return n;
}
int main() {
    int i = 0, x, y, r;
    NK->lire_arguments(args, 40);
    while (args[i] == ' ') i++;
    nom = args[i++];
    x = nombre(&i);
    y = nombre(&i);
    g = NK->fenetre("T", 40, 20);
    NK->placer(g, 1180, 640);
    NK->effacer(g, 0x0000);
    NK->montrer(g);
    f = NK->fenetre("MOLETTE", 300, 200);
    NK->placer(f, x, y);
    NK->effacer(f, nom == 'a' ? 0xF800 : 0x07E0);
    NK->montrer(f);
    debut("VERSION"); val(NK->version()); pc('\n');
    debut("OUVERT"); val(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        debut("E"); val(e.type); val(e.f); val(e.x); val(e.y); val(e.boutons); val(e.touche); val(e.mods); pc('\n');
        if (e.type == E_FERMER) break;
        if (e.type != E_TOUCHE) continue;
        if (e.touche == 'D') {
            debut("SOURD"); pc('\n');
            attendre(8000);
            debut("ENTEND"); pc('\n');
        }
        if (e.touche == 'b') {
            NK->aller_bureau(1);
            debut("PARTI"); pc('\n');
            attendre(3000);
            NK->aller_bureau(0);
            debut("REVENU"); pc('\n');
        }
        if (e.touche == 'o') {
            debut("OUTIL-DEBUT"); pc('\n');
            r = NK->outil("cc.imx -t 0xC000 -d 0xA000 -s IRX0.S BONJOUR.C", sortie, 60);
            debut("OUTIL"); val(r); pc('\n');
        }
    }
    return 0;
}
