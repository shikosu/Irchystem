/* libc.c : la partie de la bibliothèque écrite en C (incluse par libc.h). */

void puts(char *s) {
    while (*s) putchar(*s++);
    putchar('\n');
}

int abs(int n) { return n < 0 ? -n : n; }

int atoi(char *s) {
    int n, m;
    n = 0;
    while (*s == ' ') s++;
    m = *s == '-';
    if (m || *s == '+') s++;
    while (*s >= '0' && *s <= '9') n = n * 10 + *s++ - '0';
    return m ? -n : n;
}

void printf(char *f, ...) {
    int *a, c, zero, n;
    unsigned u, base;
    char *p, *s;
    char t[8];
    p = f;
    a = &f + 1;
    t[7] = 0;
    while ((c = *p++)) {
        if (c != '%') { putchar(c); continue; }
        c = *p++;
        zero = ' ';
        if (c == '0') { zero = c; c = *p++; }
        for (n = 0; c >= '0' && c <= '9'; c = *p++) n = n * 10 + c - '0';
        s = t + 7;
        if (c == 's') s = *a++;
        else if (c == 'd' || c == 'u' || c == 'x') {
            u = *a++;
            base = c == 'x' ? 16 : 10;
            if (c == 'd' && u & 0x8000) u = -u; else c = 0;
            do {
                *--s = "0123456789abcdef"[u % base];
                u /= base;
            } while (u);
            if (c) {               /* négatif */
                if (zero == '0') { putchar('-'); n--; } else *--s = '-';
            }
        } else *--s = c == 'c' ? *a++ : c;
        n -= strlen(s);
        while (n-- > 0) putchar(zero);
        while (*s) putchar(*s++);
    }
}

/* ---- fichiers ---- */
int nbfic;                         /* mots lus par la dernière lecture */
int apific(int op, int *adr, int mode, int n);

enum { TLIRE = 256, TECRIRE = 256 };
int tlire[TLIRE], *plire, *flire;
int tecrire[TECRIRE], necrire, erfic;

/* Un programme d'Irchystem (irx.h lu avant libc.c) ouvre, crée et supprime par le noyau (rapport 08 §2.1, fonction 49) :
   noms vérifiés, dossier agrandi s'il est plein, rien d'écrit si un fichier est déjà ouvert en écriture. La lecture et
   l'écriture restent au moniteur. Les programmes du moniteur (.IMX : cc, as) gardent l'API 0x15 seule : pour eux, le
   code est celui d'avant, à l'octet près. */
#ifdef IRX_H
int fichier_op(int op, char *chemin, int *t);   /* irx.h la déclare aussi, mais après avoir lu libc.h */
#endif
int ouvrir(char *nom) {
    plire = flire = 0;
#ifdef IRX_H
    return !fichier_op(1, nom, 0);
#else
    return !apific(1, nom, 0, 0) && !apific(6, 0, 0, 0);
#endif
}

int lire(void) {
    if (plire == flire) {
        plire = tlire;
        if (apific(7, tlire, 1, TLIRE)) nbfic = 0;
        flire = tlire + nbfic;
        if (!nbfic) return -1;
    }
    return *plire++;
}

int creer(char *nom) {
    necrire = erfic = 0;
#ifdef IRX_H
    return !fichier_op(2, nom, 0);
#else
    return !apific(1, nom, 0, 0) && !apific(8, 0, 0, 0);
#endif
}

void videfic(void) {
    if (necrire && apific(9, tecrire, 1, necrire)) erfic = 1;
    necrire = 0;
}

int ecrire(int c) {
    tecrire[necrire++] = c;
    if (necrire == TECRIRE) videfic();
    return 1;
}

int fermer(void) {
    videfic();
    return !apific(10, 0, 0, 0) && !erfic;
}

#ifdef IRX_H
int supprimer(char *nom) { return !fichier_op(3, nom, 0); }
#else
int supprimer(char *nom) { return !apific(1, nom, 0, 0) && !apific(5, 0, 0, 0); }
#endif

asm(".include \"libc.s\"");
