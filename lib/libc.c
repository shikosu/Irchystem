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
   chemins depuis son dossier courant (§6.2), noms vérifiés, dossier agrandi s'il est plein, rien d'écrit si un fichier
   est déjà ouvert en écriture. La lecture reste au moniteur ; l'écriture passe par ecrire_carte() (rapport 18), qui trouve la place. Une écriture ratée (carte pleine) ne
   remplace pas le fichier : fermer() l'abandonne (fichier_op(5), choix T22) au lieu de la fermer.
   Les programmes du moniteur (.IMX : cc, as) gardent l'API 0x15 seule. Lancés par outil(), ils travaillent dans le
   dossier courant de l'appelant (FS_ROOT, §6.5) : ouvrir() y cherche d'abord, puis à la racine (IRX.H, LIBC.S…) : FS_OK
   = 0 fait remonter la carte par l'op 6 suivante (fs_ens), ce qui remet FS_ROOT sur la racine ; puis FS_ROOT est remis.
   À l'invite « > », FS_ROOT est déjà la racine : rien ne change. fermer() d'un .IMX ferme toujours (op 10) : sans
   noyau, une écriture ratée laisse le fichier coupé (cc et as l'effacent alors eux-mêmes). */
#ifdef IRX_H
int fichier_op(int op, char *chemin, int *t);   /* irx.h les déclare aussi, mais après avoir lu libc.h */
int ecrire_carte(int *adr, int mode, int n);
#endif
int ouvrir(char *nom) {
#ifndef IRX_H
    unsigned *m, h, l;
    int r;
#endif
    plire = flire = 0;
#ifdef IRX_H
    return !fichier_op(1, nom, 0);
#else
    if (apific(1, nom, 0, 0)) return 0;
    if (!apific(6, 0, 0, 0)) return 1;
    m = (unsigned *)0x7EA0;        /* FS_OK ; FS_ROOT en 0x7EA9 (2 mots) */
    l = m[9];
    h = m[10];
    *m = 0;
    r = !apific(6, 0, 0, 0);
    m[9] = l;
    m[10] = h;
    return r;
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

/* Après une erreur d'écriture (carte pleine), plus rien n'est envoyé au moniteur : sinon chaque tampon refait son tour
   de la FAT pour rien. ecrire() rend alors 0. */
void videfic(void) {
#ifdef IRX_H
    if (necrire && !erfic && ecrire_carte(tecrire, 1, necrire)) erfic = 1;
#else
    if (necrire && !erfic && apific(9, tecrire, 1, necrire)) erfic = 1;
#endif
    necrire = 0;
}

int ecrire(int c) {
    tecrire[necrire++] = c;
    if (necrire == TECRIRE) videfic();
    return !erfic;
}

int fermer(void) {
    videfic();
#ifdef IRX_H
    if (erfic) {                   /* l'ancien fichier reste tel quel, les clusters déjà écrits sont rendus (T22) */
        fichier_op(5, 0, 0);
        return 0;
    }
#endif
    return !apific(10, 0, 0, 0) && !erfic;
}

#ifdef IRX_H
int supprimer(char *nom) { return !fichier_op(3, nom, 0); }
#else
int supprimer(char *nom) { return !apific(1, nom, 0, 0) && !apific(5, 0, 0, 0); }
#endif

asm(".include \"libc.s\"");
