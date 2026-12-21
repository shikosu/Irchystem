/* grands switch : table de sauts et recherche par moitiés */
#include "libc.h"
int dense(int x) {
    switch (x) {
    case 10: return 1; case 11: return 2; case 12: return 3; case 13: return 4;
    case 14: return 5; case 16: return 6; case 17: return 7; case 18: return 8; case 19: return 9;
    }
    return 0;
}
int large(int x) {
    switch (x) {
    case -20000: return 1; case -300: return 2; case -1: return 3; case 0: return 4;
    case 7: return 5; case 90: return 6; case 1234: return 7; case 9999: return 8; case 30000: return 9;
    }
    return 0;
}
int v[12] = { -20000, -300, -1, 0, 7, 90, 1234, 9999, 30000, 8, -32767, 32767 };
int main(void) {
    int i;
    for (i = 8; i < 22; i++) printf("%d", dense(i));
    printf(" %d %d\n", dense(-1), dense(-32767));
    for (i = 0; i < 12; i++) printf("%d", large(v[i]));
    putchar('\n');
    return 0;
}
