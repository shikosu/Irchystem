/* commun.c : les petites fonctions que les deux banques de code ont chacune. */
char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

/* h:l sur 32 bits, les milliers séparés d'une espace ; rend la fin */
char *nombre(char *d, unsigned h, unsigned l) {
    char t[16];
    int k, c;
    unsigned x, q, r;
    k = c = 0;
    do {
        r = h % 10;
        h /= 10;
        x = r << 8 | l >> 8;
        q = x / 10;
        r = x % 10;
        x = r << 8 | (l & 255);
        l = q << 8 | x / 10;
        if (c == 3) { t[k++] = ' '; c = 0; }
        t[k++] = '0' + x % 10;
        c++;
    } while (h || l);
    while (k) *d++ = t[--k];
    *d = 0;
    return d;
}

char *nb(char *d, unsigned n) { return nombre(d, 0, n); }

void ent_lit(int i, int *d) { lire_banque(bk_e, ord[i] * TE, d, TE); }
int ent_genre(int *e) { return e[13] >> 8; }

int nsel(void) {
    int i, n;
    for (i = n = 0; i < ne; i++) n += sel[i];
    return n;
}

int peut(int b) {                  /* le bouton b peut-il faire quelque chose ? */
    int n;
    if (b == B_DOSS) return 1;
    if (b == B_COLLER) return cnb > 0;
    n = nsel();
    if (b == B_OUVRIR || b == B_RENOMMER) return n == 1;
    return n > 0;
}

/* « 3 fichiers » ; « 1 dossier » */
char *compte(char *p, unsigned n, char *mot) {
    p = cat(nb(p, n), " ");
    p = cat(p, mot);
    if (n > 1) p = cat(p, "s");
    return p;
}
