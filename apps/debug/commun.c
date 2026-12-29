/* commun.c : les petites fonctions de texte, dans les DEUX banques de code (une chaîne écrite dans le code d'une banque ne se lit que d'elle) */
char *cat(char *d, char *s) {
    while (*s) *d++ = *s++;
    *d = 0;
    return d;
}
char *catn(char *d, unsigned n) {
    char t[6];
    int k;
    k = 0;
    do { t[k++] = '0' + n % 10; n /= 10; } while (n);
    while (k) *d++ = t[--k];
    *d = 0;
    return d;
}
char *cath(char *d, unsigned n) {
    int i;
    for (i = 12; i >= 0; i -= 4) *d++ = "0123456789ABCDEF"[n >> i & 15];
    *d = 0;
    return d;
}
