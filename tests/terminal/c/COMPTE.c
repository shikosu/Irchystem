/* COMPTE.c : COMPTE N écrit les N lignes « 1 », « 2 »... « N » (N = 10 sans argument), une ligne par appel de vers_parent ; rend 0. */
#include "irx8.h"
char buf[40]; char s[12];
int main() {
    int n = 0, i = 0, k, m, j;
    NK->lire_arguments(buf, 40);
    while (buf[i] >= 48 && buf[i] <= 57) n = n * 10 + buf[i++] - 48;
    if (i == 0) n = 10;
    for (k = 1; k <= n; k++) {
        m = 0; j = k;
        while (j) { s[m++] = 48 + j % 10; j = j / 10; }
        j = 0;
        while (m) buf[j++] = s[--m];
        buf[j++] = 10;
        NK->vers_parent(buf, j);
    }
    return 0;
}
