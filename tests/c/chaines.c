/* strlen, strcpy, strcmp, atoi, chaînes collées */
#include "libc.h"
char s[40];
char msg[] = "tableau";
char *tab[] = { "un", "deux", "trois" };
int main(void) {
    char l[] = "local";
    int i;
    strcpy(s, "abc");
    strcpy(s + strlen(s), "def");
    printf("%s %d %d %d %d\n", s, strlen(s), strcmp("abc", "abd") < 0, strcmp("b", "abc") > 0, strcmp("x", "x"));
    printf("%d %d %d %d\n", atoi("123"), atoi("-45"), atoi("  7z"), sizeof(msg));
    l[0] = 'L';
    for (i = 0; i < 3; i++) printf("%s,", tab[i]);
    printf("%s %s %c\n", l, msg, "texte"[2]);
    puts("colle" "es \"guillemets\" \\ ;");
    puts("");
    return 0;
}
