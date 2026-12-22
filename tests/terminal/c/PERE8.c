/* PERE8.c : un père qui part avant son enfant. Argument : f = l'enfant (ECHO8) a fini avant que je parte ; w = l'enfant a une fenêtre (FENETRE) ;
   sinon COMPTE 3000, bloqué sortie pleine. Écrit « @PERE8 ENFANT p », attend 15 images, écrit « @PERE8 FIN » et rend 0. */
#include "irx8.h"
char buf[20];
int main() {
    struct evt e; int f, p, n = 0;
    NK->lire_arguments(buf, 20);
    f = NK->fenetre("PERE8", 120, 40);
    NK->images(f, 1);
    NK->montrer(f);
    if (buf[0] == 102) p = NK->lancer_avec("ECHO8.IRX", "x", 1);
    else if (buf[0] == 119) p = NK->lancer_avec("FENETRE.IRX", "", 1);
    else p = NK->lancer_avec("COMPTE.IRX", "3000", 1);
    ps("@PERE8 ENFANT "); pn(p); pc(' '); pn(NK->ma_place()); pc('\n');
    while (n < 15) { NK->evenement(f, &e); if (e.type == E_IMAGE) n++; }
    ps("@PERE8 FIN\n");
    return 0;
}
