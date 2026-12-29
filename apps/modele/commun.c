/* commun.c : les petites fonctions dont plusieurs banques se servent ; chacune a sa copie (as enlève celles qu'elle ne cite pas). */

char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }
char *nombre(char *d, unsigned n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}
void redessine(void) { sale = 1; images(f, 1); }
void refuse(char *m) { if (!erreur[0]) strcpy(erreur, m); }
void dit(char *m) { erreur[0] = 0; refuse(m); refus = 1; redessine(); }   /* un refus, au bandeau jusqu'au geste suivant */
void bandeau(char *a, char *b) {
    rect(f, 0, YB, L, H - YB, GRIS);
    rect(f, 0, YB, L, 1, NOIR);
    texte(f, 8, YB + 2, a, NOIR, TRANSPARENT);
    texte(f, 8, YB + 19, b, SOMBRE, TRANSPARENT);
}
int lis(int b, int a) { int v; lire_banque(b, a, &v, 1); return v; }      /* un mot d'une autre banque : une centaine de cycles */
void ecris_mot(int b, int a, int v) { ecrire_banque(b, a, &v, 1); }
