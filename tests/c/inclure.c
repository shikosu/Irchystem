/* #include imbriqué et retour au bon endroit */
#include "libc.h"
#include "inclus1.h"
int apres = UN + 1;
#include "inclus1.h"
int main(void) {
    printf("%d %d %d\n", UN, deux(), apres);
    return 0;
}
