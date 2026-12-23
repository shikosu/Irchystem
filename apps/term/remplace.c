/* remplace.c : ce que cp et mv ont en commun (rapport 10 §3) : comparer deux chemins, et demander avant de remplacer des fichiers. */
#include "term/demande.c"

char cp_a[72], cp_b[72];

/* d <- le chemin complet de s : depuis le dossier courant si besoin, en majuscules, sans « . » ni « .. » ni « / » en double (« » pour la racine) */
void cp_canon(char *d, char *s) {
    int n, k, c;
    d[0] = 0;
    if (*s != '/') dossier_courant(d, 64);
    n = strlen(d);
    if (n == 1) n = 0;
    while (*s) {
        while (*s == '/') s++;
        for (k = 0; s[k] && s[k] != '/'; k++) ;
        if (k == 2 && s[0] == '.' && s[1] == '.') {
            while (n && d[n - 1] != '/') n--;
            if (n) n--;
        } else if (k && (k > 1 || *s != '.')) {
            d[n++] = '/';
            for (c = 0; c < k && n < 70; c++) d[n++] = fx_maj(s[c]);
        }
        s += k;
    }
    d[n] = 0;
}

/* SOURCE a un joker, dest est un dossier : combien de fichiers y seraient remplacés ? Aucun : 1, sans question. Sinon « remplacer 3 fichiers ? o/n » :
   1 si oui, 0 si non, 130 si Échap est tenue pendant le compte. Un dossier du même nom ne compte pas (il ne sera pas remplacé), ni un fichier
   copié ou déplacé sur lui-même (cp *.C .). */
int remplace(char *source, char *dest, char *fait) {
    char d[80];
    int nb, t[3];
    nb = 0;
    jk_debut(source, 1);
    while (jk_suivant(d) > 0) {
        if (interrompu()) return 130;
        fx_dans(dest, d);
        if (fichier_op(4, fx_p, t) || t[2] & 0x10) continue;
        cp_canon(cp_a, d);
        cp_canon(cp_b, fx_p);
        if (strcmp(cp_a, cp_b)) nb++;
    }
    return nb ? demande("remplacer ", nb, fait) : 1;
}
