/* PRINTF8.c : le seul programme d'essai qui prend lib/irx.h (la libc des .IRX, contrat 08 §2.3) : printf, puts, putchar vont dans ma sortie ; getchar lit mon entrée.
   Écrit « n=42 ok », « abc », « x » (une ligne chacun), puis « @PRINTF8 GC a b » sur l'UART : deux getchar() de suite ; rend 3. */
#include "irx.h"
#define PUART (*(unsigned *)0xF040)
void u_c(int c) { while (!(PUART & 2)) ; *(unsigned *)0xF041 = c; }
void u_s(char *s) { while (*s) u_c(*s++); }
void u_n(int n) {
    char b[8]; int i = 0;
    if (n < 0) { u_c('-'); n = 0 - n; }
    if (n == 0) { u_c('0'); return; }
    while (n) { b[i++] = '0' + n % 10; n = n / 10; }
    while (i) u_c(b[--i]);
}
int main() {
    int a, b;
    printf("n=%d %s\n", 42, "ok");
    puts("abc");
    putchar('x');
    putchar('\n');
    a = getchar();
    b = getchar();
    u_s("@PRINTF8 GC "); u_n(a); u_c(' '); u_n(b); u_c('\n');
    return 3;
}
