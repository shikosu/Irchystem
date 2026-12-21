/* caractères Latin-1 écrits en UTF-8 sur le Mac */
#include "libc.h"
int main(void) {
    char *s = "é à ç";
    printf("%d %d %d %d %d\n", strlen(s), s[0], s[2], s[4], 'ê');
    return 0;
}
