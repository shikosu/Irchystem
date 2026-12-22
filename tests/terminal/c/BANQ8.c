/* BANQ8.c : le banc de lire_banque / ecrire_banque (lib/banques.s, contrat 08 §5.4, §8 : « 8 192 mots au hasard, aller et retour égaux, BANK0 remis »).
   Ouvre une petite fenêtre (pour rester en vie), puis, avec mes deux premières banques en plus (banque(0) et banque(1)) :
     - écrit 8 192 mots pseudo-aléatoires (suite de graine 1234) dans la banque 0 et 8 192 autres (graine 777) dans la banque 1, par blocs de 256 mots ;
     - les relit par lire_banque et les compare à la même suite (@BANQ8 R0 n, @BANQ8 R1 n : n mots faux) ;
     - un mot seul au bout de la banque (adresse 8191), un appel de 0 mot, des longueurs de 1 à 7 mots à des adresses impaires, un bloc de 2 048 mots (graine 4242) en 3000 de la banque 0 ;
     - après chaque appel, BANK0 (0xF060) doit valoir ce qu'il valait au début (@BANQ8 B n : n appels qui l'ont changé).
   À la fin « @BANQ8 FIN » et le programme attend FERMER ; le banc relit alors la SDRAM de l'émulateur (les mêmes suites, calculées en Python) sans passer par lire_banque.
   Le protocole : @BANQ8 DEBUT b0 b1 bank0 | R0 n | R1 n | EDGE mot8191 mot8190 mot0 | ODD k n | BIG n | B n | FIN. */
#include "irx8.h"
#include "banques.h"
int buf[2048]; int rd[2048]; int seed; int bk, mal;
int alea() { seed = seed * 25173 + 13849; return seed; }
void rempli(int n) { int i; for (i = 0; i < n; i++) buf[i] = alea(); }
void garde() { if (*(unsigned *)0xF060 != bk) mal++; }
int main() {
    struct evt e; int f, b0, b1, k, i, n, bad;
    f = NK->fenetre("BANQ8", 100, 40);
    NK->effacer(f, 0xFFFF);
    NK->montrer(f);
    b0 = NK->banque(0); b1 = NK->banque(1);
    bk = *(unsigned *)0xF060;
    ps("@BANQ8 DEBUT "); pn(b0); pc(' '); pn(b1); pc(' '); pn(bk); pc('\n');
    seed = 1234;
    for (k = 0; k < 32; k++) { rempli(256); ecrire_banque(b0, k * 256, buf, 256); garde(); }
    seed = 777;
    for (k = 0; k < 32; k++) { rempli(256); ecrire_banque(b1, k * 256, buf, 256); garde(); }
    bad = 0; seed = 1234;
    for (k = 0; k < 32; k++) { lire_banque(b0, k * 256, rd, 256); garde(); for (i = 0; i < 256; i++) if (rd[i] != alea()) bad++; }
    ps("@BANQ8 R0 "); pn(bad); pc('\n');
    bad = 0; seed = 777;
    for (k = 0; k < 32; k++) { lire_banque(b1, k * 256, rd, 256); garde(); for (i = 0; i < 256; i++) if (rd[i] != alea()) bad++; }
    ps("@BANQ8 R1 "); pn(bad); pc('\n');
    /* un mot au bout de la banque 0 ; un appel de 0 mot ; le voisin ne bouge pas */
    buf[0] = 0x1234; ecrire_banque(b0, 8191, buf, 1); garde();
    rd[0] = 0; lire_banque(b0, 8191, rd, 1); garde();
    n = rd[0];
    rd[1] = 0; lire_banque(b0, 8190, rd + 1, 1); garde();
    buf[0] = 0x5555; ecrire_banque(b0, 0, buf, 0); garde();
    rd[2] = 0; lire_banque(b0, 0, rd + 2, 1); garde();
    ps("@BANQ8 EDGE "); ph(n); pc(' '); ph(rd[1]); pc(' '); ph(rd[2]); pc('\n');
    /* longueurs de 1 à 7 mots à des adresses impaires, banque 1 */
    for (n = 1; n <= 7; n++) {
        seed = n * 100; rempli(n);
        ecrire_banque(b1, 100 * n + 1, buf, n); garde();
        for (i = 0; i < 8; i++) rd[i] = 0;
        lire_banque(b1, 100 * n + 1, rd, n); garde();
        bad = 0; for (i = 0; i < n; i++) if (rd[i] != buf[i]) bad++;
        for (i = n; i < 8; i++) if (rd[i] != 0) bad++;
        ps("@BANQ8 ODD "); pn(n); pc(' '); pn(bad); pc('\n');
    }
    /* un bloc de 2 048 mots en 3000 de la banque 0 */
    seed = 4242; rempli(2048);
    ecrire_banque(b0, 3000, buf, 2048); garde();
    for (i = 0; i < 2048; i++) rd[i] = 0;
    lire_banque(b0, 3000, rd, 2048); garde();
    bad = 0; for (i = 0; i < 2048; i++) if (rd[i] != buf[i]) bad++;
    ps("@BANQ8 BIG "); pn(bad); pc('\n');
    ps("@BANQ8 B "); pn(mal); pc('\n');
    ps("@BANQ8 FIN\n");
    while (1) { NK->evenement(f, &e); if (e.type == E_FERMER) return 0; }
}
