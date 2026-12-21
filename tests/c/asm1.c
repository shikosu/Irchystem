/* asm dans une fonction et hors des fonctions */
#include "libc.h"
int triple(int n);
asm(".func _triple\n        ADD  R2,R1,R1\n        ADD  R1,R1,R2\n        RET");
int tas(void) { asm("MOV R1,R6"); }
int g;
int main(void) {
    int a = 5;
    asm("LI R1,_g\nLLI R2,42\nSW R2,0(R1)");
    printf("%d %d %d\n", triple(14), g, a);
    printf("%d\n", tas() == tas());
    return 0;
}
