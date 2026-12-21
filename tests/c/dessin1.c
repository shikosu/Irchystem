/* bibliothèque de dessin : mots envoyés à la carte */
#include "libc.h"
#include "dessin.h"
struct surface a, b;
int main(void) {
    printf("%d\n", gdebut());
    printf("%d %d\n", gsurface(&a, 1280, 720), gsurface(&b, 101, 50));
    printf("%x %x %d %x %x %d\n", a.h, a.l, a.large, b.h, b.l, b.large);
    gcible(&b);
    grect(1, 2, 3, 4, rvb(255, 128, 8));
    gligne(-1, -2, 300, 400, 0x1F);
    gsource(&a); gsource(&a);
    gcopie(0, 0, 10, 20, 30, 40);
    gechange(&a);
    return 0;
}
