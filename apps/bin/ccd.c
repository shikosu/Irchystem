/* ccd.c : CCD.IRX (/BIN), « ccd NOM.C » : compile pour le débogueur (rapport 38 §2). CCG.IMX, puis ASG.IMX : NOM.S, NOM.IRX et NOM.SYM, à
   côté de NOM.C. Comme cc (rapport 08 §3.5) : « ccd CHEMIN/NOM.C » travaille dans CHEMIN. */
#include "irx.h"

char a[64], l[128], sortie[2500], b[64];

char *cat(char *d, char *s) {
    while (*s) *d++ = *s++;
    *d = 0;
    return d;
}

int outil_(char *prog) {           /* lance l, montre ce que l'outil a écrit ; rend son code */
    int r, n;
    r = outil(l, sortie, 2500);
    if (r == -1 && !sortie[0]) { printf("ccd : %s est introuvable, ou ne peut pas \xEAtre lanc\xE9\n", prog); return 1; }
    printf("%s", sortie);
    n = strlen(sortie);
    if (n && sortie[n - 1] != '\n') putchar('\n');
    return r;
}

int main(void) {
    char *n, *p, *q;
    int t[3], r;
    if (!lire_arguments(a, 64)) { puts("usage : ccd NOM.C"); return 2; }
    for (n = p = a; *p && *p != ' '; p++) {
        if (*p >= 'a' && *p <= 'z') *p -= 32;
        if (*p == '/') n = p + 1;
    }
    if (*p) { puts("ccd : trop d'arguments"); return 2; }
    if (p - n < 3 || p[-1] != 'C' || p[-2] != '.') { printf("ccd : %s : il faut un fichier .C\n", a); return 2; }
    if (n != a) {                  /* CCG.IMX n'accepte que des noms 8.3 : on va dans le dossier (chaque programme a le sien) */
        q = n - 1;
        *q = 0;
        if (changer_dossier(q == a ? "/" : a)) { printf("ccd : %s : pas un dossier\n", a); return 1; }
    }
    if (fichier_op(4, n, t) || t[2] & 0x10) { printf("ccd : %s : introuvable\n", n); return 1; }
    cat(cat(l, "ccg.imx -t 0xC000 -d 0xA000 -s IRX0.S "), n);
    if ((r = outil_("CCG.IMX"))) return r;
    strcpy(b, n);
    b[strlen(b) - 2] = 0;
    cat(cat(cat(cat(cat(l, "asg.imx "), b), ".S "), b), ".IRX");
    return outil_("ASG.IMX");
}
