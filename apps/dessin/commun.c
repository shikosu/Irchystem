/* commun.c : les petites fonctions que les deux banques de code de Dessin ont chacune (rapport 16). */
char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

char *nombre(char *d, int n) {
    if (n < 0) { *d++ = '-'; n = 0 - n; }
    if ((unsigned)n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}

void adresse_bloc(unsigned *a, unsigned b) {       /* l'adresse du bloc b de la réserve */
    unsigned l;
    l = b << 6;
    a[1] = base_l + l;
    a[0] = base_h + (b >> 10) + (a[1] < l);
}

/* n mots de la réserve : le bloc b, puis la ligne y d'une surface de largeur large, la colonne x ; ecrit : de d vers la carte */
void gm_copie(unsigned b, int large, int y, int x, int *d, int n, int ecrit) {
    unsigned a[2], h, l, m;
    int k, o;
    adresse_bloc(a, b);
    h = a[0] + mulhu(y, large);
    l = y * large;
    m = l + x;
    h += m < l;
    l = m + a[1];
    h += l < m;
    while (n) {
        o = l & 0xFFF;
        k = 4096 - o;
        if (k > n) k = n;
        GWIN_BANK = h << 4 | l >> 12;
        if (ecrit) memcpy((int *)GFX_FENETRE + o, d, k);
        else memcpy(d, (int *)GFX_FENETRE + o, k);
        d += k;
        n -= k;
        l += k;
        if (l < (unsigned)k) h++;
    }
}

int muldiv(unsigned a, unsigned b, unsigned c) {   /* a x b / c sur 32 bits */
    unsigned h, l, q;
    int i;
    l = a * b;
    h = mulhu(a, b);
    q = 0;
    for (i = 0; i < 16; i++) {
        h = h << 1 | l >> 15;
        l <<= 1;
        q <<= 1;
        if (h >= c) { h -= c; q |= 1; }
    }
    return q;
}

void cadre(int x, int y, int l, int h, int c, int bord) {
    rect(f, x, y, l, h, bord);
    rect(f, x + 1, y + 1, l - 2, h - 2, c);
}

unsigned blocs_de(int l, int h) {  /* blocs de 64 mots pour l x h (l paire) */
    unsigned lo;
    lo = l * h;
    return (mulhu(l, h) << 10 | lo >> 6) + ((lo & 63) != 0);
}
