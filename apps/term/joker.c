/* joker.c : les jokers des noms de fichiers (rapport 10 §3), pour le Terminal (ls, cat, la touche Tab) et pour les programmes de texte.h
   (cp, mv, rm, grep, wc). « * » : zéro caractère ou plus ; « ? » : un seul. Seulement dans le dernier nom d'un chemin (A/B/x*.C).
   Majuscules et minuscules confondues. C'est la commande qui cherche les fichiers, pas le shell : un programme ne reçoit que
   63 caractères d'arguments, et « rm *.S » doit pouvoir en trouver des centaines. */

#ifndef TERM_VARS                 /* dans le Terminal (deux banques de code), ces variables sont déclarées dans vars.h */
char jk_p[66];                     /* le chemin du dossier, avec son « / » ; vide : le dossier courant */
char *jk_m;                        /* le motif */
int jk_k;                          /* n° de la prochaine entrée du dossier (lister) ; après un effacement : jk_k-- */
int jk_f;                          /* 1 : pas les dossiers */
int jk_t[3];                       /* lister : taille haute, taille basse, attributs */
#endif

int joker(char *s) {
    for (; *s; s++) if (*s == '*' || *s == '?') return 1;
    return 0;
}

int jk_va(char *m, char *n) {      /* le nom n répond-il au motif m ? */
    for (; *m; m++, n++) {
        if (*m == '*') {
            for (m++; !jk_va(m, n); n++) if (!*n) return 0;
            return 1;
        }
        if (!*n || *m != '?' && fx_maj(*m) != fx_maj(*n)) return 0;
    }
    return !*n;
}

void jk_debut(char *s, int f) {
    int i;
    strcpy(jk_p, s);
    jk_m = s;
    for (i = 0; s[i]; i++) if (s[i] == '/') jk_m = s + i + 1;
    jk_p[jk_m - s] = 0;
    jk_k = 0;
    jk_f = f;
}

/* Le fichier suivant : son chemin dans d (80 caractères). Rend 1, 0 à la fin, ou un code d'erreur (< 0). */
int jk_suivant(char *d) {
    char nom[14];
    int r;
    while ((r = lister(jk_p, jk_k, nom, jk_t)) > 0) {
        jk_k++;
        if (jk_f && jk_t[2] & 0x10 || !jk_va(jk_m, nom)) continue;
        strcpy(d, jk_p);
        strcpy(d + strlen(d), nom);
        break;
    }
    return r;
}

#ifndef TERM_VARS
char jk_d[80];                     /* le fichier en cours de pour_tous() */
#endif

/* fn(chemin) sur s, ou sur chaque fichier qui répond si s a un joker ; rend 1 si l'un a échoué, 130 dès que fn le rend (Échap). */
int pour_tous(char *s, int (*fn)(char *)) {
    int r, k, n;
    if (!joker(s)) return fn(s);
    jk_debut(s, 1);
    for (k = n = 0; (r = jk_suivant(jk_d)) > 0; n++) {
        r = fn(jk_d);
        if (r == 130) return r;
        k |= r;
    }
    if (r < 0 || !n) {
        faute(s, r == -1 ? -12 : r ? r : -1);
        return 1;
    }
    return k;
}
