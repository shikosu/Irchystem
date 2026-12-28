/* PRIO.c : « prio CH CL » : le faux lecteur de vidéo des bancs (contrat 26 §4.3). Touches de sa fenêtre :
   0 1 2 3 : priorite(m, ch, cl) ; m : priorite(-1) ; a : priorite(-2) ; b : priorite(4) ; z : priorite(100) ; q : quitte.
   « prio CH CL s » : sourd, il ignore FERMER (pour voir qu'un arrêt demandé ne ralentit personne tant que le lecteur est là).
   Sur l'UART : @PRIO V version ; @PRIO OUVERT f ; @PRIO R m résultat. La fonction 61 n'est appelée qu'à partir de la version 0x0E01. */
#include "commun.h"
struct pr { int (*f)(); };
unsigned ch, cl;
void essai(int m) {
    int r;
    r = 999;
    if (NK->version() >= 3585) r = ((struct pr *)0x107D)->f(m, ch, cl);
    ps("@PRIO R "); pn(m); pc(' '); pn(r); pc('\n');
}
int main() {
    struct evt e; int f, t, sourd;
    lire_args(); ch = nombre(); cl = nombre();
    while (arg[apos] == ' ') apos++;
    sourd = arg[apos] == 's';
    f = NK->fenetre("PRIO", 120, 40);
    NK->placer(f, 1100, 440);
    NK->effacer(f, 0xFFFF); NK->montrer(f);
    ps("@PRIO V "); pn(NK->version()); pc('\n');
    ps("@PRIO OUVERT "); pn(f); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) { ps("@PRIO FERMER\n"); if (!sourd) return 0; }
        if (e.type == E_TOUCHE) {
            t = e.touche;
            if (t >= '0' && t <= '3') essai(t - '0');
            else if (t == 'm') essai(-1);
            else if (t == 'a') essai(-2);
            else if (t == 'b') essai(4);
            else if (t == 'z') essai(100);
            else if (t == 'q') { ps("@PRIO FIN\n"); return 0; }
        }
    }
}
