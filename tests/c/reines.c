/* huit reines */
#include "libc.h"
int col[8], n;
int libre(int l, int c) {
    int i;
    for (i = 0; i < l; i++) if (col[i] == c || abs(col[i] - c) == l - i) return 0;
    return 1;
}
void place(int l) {
    int c;
    if (l == 8) { n++; return; }
    for (c = 0; c < 8; c++) if (libre(l, c)) { col[l] = c; place(l + 1); }
}
int main(void) { place(0); printf("%d solutions\n", n); return 0; }
