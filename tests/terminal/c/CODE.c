/* CODE.c : « CODE n » rend n par return ; « CODE qn » fait quitter(n) ; sans argument rend 0. */
#include "irx8.h"
char buf[40];
int main() {
    int n = 0, i = 0, q = 0;
    NK->lire_arguments(buf, 40);
    if (buf[0] == 113) { q = 1; i = 1; }
    while (buf[i] >= 48 && buf[i] <= 57) n = n * 10 + buf[i++] - 48;
    if (q) NK->quitter(n);
    return n;
}
