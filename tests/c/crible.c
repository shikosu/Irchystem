/* nombres premiers sous 2 000 */
#include "libc.h"
char t[2000];
int main(void) {
    int i, j, n;
    n = 0;
    for (i = 2; i < 2000; i++) if (!t[i]) { n++; for (j = i + i; j < 2000; j += i) t[j] = 1; }
    printf("%d premiers\n", n);
    return 0;
}
