/* char est non signé, sur 16 bits */
#include "libc.h"
char c = 200;
int main(void) {
    char d;
    d = 'a';
    d++;
    printf("%c %d %d\n", d, c, c > 100);
    c = -1;
    printf("%u %d\n", c, c > 0);
    printf("%d %d %d %d\n", '\n', '\t', '\x41', '\\');
    printf("%d %d %d\n", sizeof(char), sizeof(int), sizeof(char *));
    return 0;
}
