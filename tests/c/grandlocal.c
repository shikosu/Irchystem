/* tableaux locaux loin dans la pile, écrits et relus partout */
#include "libc.h"
int somme(int *p, int n) { int s = 0; while (n--) s += *p++; return s; }
int f(int k) {
    int a[100], b[300], c[40];
    int i;
    for (i = 0; i < 100; i++) a[i] = i;
    for (i = 0; i < 300; i++) b[i] = 1;
    for (i = 0; i < 40; i++) c[i] = 2;
    a[99] = 1000; b[299] = 500; c[39] = k; b[0] = a[50] + c[0];
    return somme(a, 100) + somme(b, 300) + somme(c, 40);
}
int main(void) {
    printf("%d %d\n", f(7), f(-7));
    return 0;
}
