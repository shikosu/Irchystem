/* pointeurs de fonction, tables, rappels */
#include "libc.h"
int plus(int a, int b) { return a + b; }
int moins(int a, int b) { return a - b; }
int fois(int a, int b) { return a * b; }
int (*table[3])(int, int) = { plus, moins, fois };
int applique(int (*f)(int, int), int a, int b) { return f(a, b); }
struct bouton { char *nom; void (*action)(int); };
int total;
void ajoute(int n) { total += n; }
void vide(int n) { total = n; }
struct bouton b[2] = { { "plus", ajoute }, { "zero", vide } };
int main(void) {
    int i;
    int (*g)(int, int);
    for (i = 0; i < 3; i++) printf("%d ", table[i](20, 6));
    g = moins;
    printf("%d %d %d\n", g(1, 2), (*g)(5, 1), applique(&fois, 7, 8));
    b[0].action(5); b[0].action(6);
    printf("%s %d ", b[0].nom, total);
    b[1].action(0);
    printf("%s %d %d\n", b[1].nom, total, g == moins);
    return 0;
}
