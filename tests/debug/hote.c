/* hote.c : essaie l'interpréteur du débogueur (apps/debug/interp.s) dans build/emu, sans le noyau ; fabriqué et lancé par test_interp.py.

   En mémoire au départ : ce programme en 0x1000 ; les adresses de tests/debug/hote.h (écrites par test_interp.py) ; en 0xA000 (banque 0),
   le .IRX essayé ; en 0xC000 (banque 1), l'interpréteur. P = banque 2, F = 3, D = 4.
   MODE 0 : d'une traite, par tranches ; 1 : pas à pas, avec une trace comme celle d'« emu -t » (TRACE instructions au plus) ; 2 : d'une
   traite, avec un point d'arrêt sur une instruction sur sept, passé par un pas ; 3 : comme 0, pour mesurer la vitesse. */
#include "libc.h"
#include "hote.h"
#define BANK0 (*(int *)0xF060)
#define A ((unsigned *)0xA000)
#define ET ((int *)A_ET)
int interp(int pas);
asm(".equ _interp, A_INTERP");

int bloc[256];
void copie_banque(int de, int vers) {
    int i, k;
    for (i = 0; i < 8192; i += 256) {
        BANK0 = de;
        for (k = 0; k < 256; k++) bloc[k] = A[i + k];
        BANK0 = vers;
        for (k = 0; k < 256; k++) A[i + k] = bloc[k];
    }
}
void hex(unsigned v) { int i; for (i = 12; i >= 0; i -= 4) putchar("0123456789ABCDEF"[v >> i & 15]); }

unsigned original(int a) { unsigned v; BANK0 = 2; v = A[a]; BANK0 = 0; return v; }

int main(void) {
    int i, x, n;
    unsigned v;
    n = 0;
    copie_banque(0, 2);
    copie_banque(0, 3);
    BANK0 = 3;
    for (i = 0; i < 25; i++) A[i] = 0xFFFF;
    for (i = FINCODE - 0xC000; i < 8192; i++) A[i] = 0xFFFF;
    if (MODE == 2) for (i = MAIN - 0xC000; i < FINCODE - 0xC000; i += 7) A[i] = 0x9BBB;
    for (i = LDATA; i < LDATA + BSS - 0xA000; i++) {       /* les données */
        v = original(i - 0xC000);
        BANK0 = 4;
        A[i - LDATA] = v;
    }
    BANK0 = 4;
    for (i = BSS - 0xA000; i < END - 0xA000; i++) A[i] = 0;
    BANK0 = 2;                     /* le pont, dans la banque du programme */
    for (i = 1; i < A_PONTFIN - 0xC000; i++) A[i] = ((unsigned *)0xC000)[i];
    A[A_PICI - 0xC000] = 1;
    BANK0 = 0;
    ET[0] = 0;
    ET[1] = REG1; ET[2] = REG2; ET[3] = REG3; ET[4] = REG4; ET[5] = REG5;
    ET[6] = 0xBFFF; ET[7] = REG7;
    ET[8] = 4; ET[9] = 3; ET[13] = END; ET[14] = 2; ET[15] = A_PA0;
    ET[34] = 1; ET[37] = 4;
    ET[35] = MAIN;
    *(int *)A_PA0 = REG7;
    ((int *)A_PA0)[3] = 1;
    while (1) {
        ET[-19] = 1000;
        if (MODE == 1) {
            if (++n > TRACE) break;
            putchar('=');
            hex(ET[35]);
            for (i = 1; i < 8; i++) { putchar(' '); hex(ET[i]); }
            putchar('\n');
        }
        *(int *)0xF0F8 = 1;        /* le chronomètre d'emu : l'interpréteur seul */
        x = interp(MODE == 1);
        *(int *)0xF0F8 = 0;
        if (x == 1) { n++; x = interp(1); }
        if (x == 5) {              /* division par zéro : faite comme le processeur, puis on continue */
            BANK0 = 2;
            v = A[ET[35] - 0xC000];
            BANK0 = 0;
            i = v >> 6 & 7;
            i = v & 1 ? ET[i] : -1;
            if (v >> 9 & 7) ET[v >> 9 & 7] = i;
            ET[35]++;
            continue;
        }
        if (x == 0 || x == 2) continue;
        if (x == 3 && ET[36] == 17) break;
        break;
    }
    puts("");
    puts("@");
    hex(x); putchar(' '); hex(ET[35]); putchar(' '); hex(ET[36]); putchar(' '); hex(ET[34]); putchar(' '); hex(n);
    for (i = 1; i < 8; i++) { putchar(' '); hex(ET[i]); }
    puts("");
    if (MODE == 3) return 0;       /* une mesure */
    BANK0 = 4;                     /* emu -m garde ses données */
    ((int (*)(void))0x9FFF)();
    return 0;
}
