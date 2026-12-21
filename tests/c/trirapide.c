/* tri rapide de 500 nombres */
#include "libc.h"
int t[500];
void tri(int *a, int n) {
    int i, j, p, x;
    if (n < 2) return;
    p = a[n / 2];
    i = 0; j = n - 1;
    while (i <= j) {
        while (a[i] < p) i++;
        while (a[j] > p) j--;
        if (i <= j) { x = a[i]; a[i] = a[j]; a[j] = x; i++; j--; }
    }
    tri(a, j + 1);
    tri(a + i, n - i);
}
int main(void) {
    int i;
    unsigned g;
    g = 1;
    for (i = 0; i < 500; i++) { g = g * 25173 + 13849; t[i] = g; }
    tri(t, 500);
    for (i = 1; i < 500; i++) if (t[i - 1] > t[i]) puts("faux");
    puts("trie");
    return 0;
}
