/* commun.c : les petites fonctions qui sont dans les DEUX banques de code du Terminal (rapport 16) : inclus par terminal.c et par banque2.c.
   as ne garde dans chaque banque que celles qu'elle cite. */

char *cat(char *d, char *s) {          /* copie s en d ; rend la fin de d */
    while (*s) *d++ = *s++;
    *d = 0;
    return d;
}

void minuscules(char *s) { for (; *s; s++) if (*s >= 'A' && *s <= 'Z') *s += 32; }

/* n en décimal, à droite sur l chiffres (l = 0 : sans espaces) */
void nombre(char *d, unsigned n, int l) {
    char t[6];
    int k, i;
    k = 0;
    do { t[k++] = '0' + n % 10; n /= 10; } while (n);
    for (i = k; i < l; i++) *d++ = ' ';
    while (k) *d++ = t[--k];
    *d = 0;
}

void nombre_s(char *d, int n) {            /* avec son signe */
    if (n < 0) { *d++ = '-'; n = -n; }
    nombre(d, n, 0);
}

void majuscules(char *s) { for (; *s; s++) if (*s >= 'a' && *s <= 'z') *s -= 32; }

int interrompu(void) {             /* Échap est-elle tenue ? Pas tant qu'elle est celle qui vient de finir read ou more (0,7 s) */
    if (!tenue(K_ECHAP)) return ech_ign = 0;
    if (ech_ign && ms() - ech_t < 700) return 0;
    ech_ign = 0;
    return 1;
}
