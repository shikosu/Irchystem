/* switch : cas serrés, écartés, sans break, default au milieu */
#include "libc.h"
int f(int x) {
    switch (x) {
    case 1: return 10;
    case 2:
    case 3: return 23;
    case 4: x = 100;
    case 5: x += 5; break;
    default: return -1;
    case 6: x = 6;
    }
    return x;
}
char *g(int x) {
    switch (x) {
    case -300: return "moins 300";
    case 0: return "zero";
    case 'A': return "A";
    case 1000: return "mille";
    case 32767: return "max";
    case -32767 - 1: return "min";
    }
    return "?";
}
int main(void) {
    int i;
    for (i = 0; i < 8; i++) printf("%d ", f(i));
    putchar('\n');
    printf("%s %s %s %s %s %s %s\n", g(-300), g(0), g(65), g(1000), g(32767), g(-32767 - 1), g(5));
    switch (3) { }
    switch (i) { default: puts("defaut"); }
    return 0;
}
