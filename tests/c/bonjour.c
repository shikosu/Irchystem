/* printf : tous les formats */
#include "libc.h"
int main(void) {
    printf("Bonjour %d %u %x %c %s %%\n", -5, 65535, 48879, 'Z', "ok");
    printf("[%5d][%05d][%1d]\n", 42, -42, 7);
    printf("[%4x][%04x][%6s][%3c]\n", 10, 10, "abc", 'q');
    printf("%d %d %u\n", -32767 - 1, 32767, 0);
    return 0;
}
