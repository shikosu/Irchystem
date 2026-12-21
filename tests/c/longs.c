/* nombres de 32 bits à la main : 100! ne tient pas, 2^31 oui */
#include "libc.h"
struct l { unsigned h, l; };
void add(struct l *a, struct l *b) { unsigned s = a->l + b->l; a->h += b->h + (s < b->l); a->l = s; }
void mul(struct l *a, unsigned k) { unsigned h = mulhu(a->l, k); a->l *= k; a->h = a->h * k + h; }
int main(void) {
    struct l a, b;
    int i;
    a.h = 0; a.l = 1;
    for (i = 1; i <= 12; i++) mul(&a, i);
    printf("%04x%04x\n", a.h, a.l);         /* 12! = 479001600 = 1c8cfc00 */
    b.h = 0; b.l = 1;
    for (i = 0; i < 31; i++) add(&b, &b);
    printf("%04x%04x\n", b.h, b.l);
    return 0;
}
