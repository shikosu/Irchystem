/* division par constante et par zéro, tous les signes */
#include "libc.h"
int v[8] = { 0, 1, -1, 99, -100, 12345, -32767 - 1, 32767 };
int z;
int main(void) {
    int i, x;
    for (i = 0; i < 8; i++) {
        x = v[i];
        printf("%d %d %d %d %d %d %d\n", x / 10, x % 10, x / 7, x / -3, x / 8, x % 8, x % -5);
    }
    for (i = 0; i < 8; i++) {
        unsigned y = v[i];
        printf("%u %u %u %u\n", y / 10, y % 10, y / 7, y / 641);
    }
    printf("%d %d %u %u\n", 100 / z, 100 % z, 100u / z, 100u % z);
    return 0;
}
