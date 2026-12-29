/* saisie.h : un curseur dans un texte qu'on tape sur une ligne (rapport 34 §9). s : le texte ; *pos : la place du curseur, de 0 à strlen(s).
   Le programme garde ses propres règles (longueur, caractères permis, Entrée, Échap). À inclure une fois, après irx.h. */

/* Les touches qui bougent ou effacent : ← → Début Fin, Retour arrière (le caractère d'avant), Suppr (celui sous le curseur ; au bout du
   texte : tout). 1 si la touche en est une. */
int saisie_touche(char *s, int *pos, int t) {
    int n, p;
    n = strlen(s);
    p = *pos;
    if (p > n) p = n;
    if (t == T_GAUCHE) { if (p) p--; }
    else if (t == T_DROITE) { if (p < n) p++; }
    else if (t == T_DEBUT) p = 0;
    else if (t == T_FIN) p = n;
    else if (t == T_SUPPR && p == n) s[p = 0] = 0;
    else if (t == T_SUPPR || t == T_ARRIERE) {
        if (t == T_ARRIERE && !p) return 1;
        if (t == T_ARRIERE) p--;
        for (n = p; s[n]; n++) s[n] = s[n + 1];
    } else return 0;
    *pos = p;
    return 1;
}

/* met c à la place du curseur ; s doit avoir la place d'un caractère de plus */
void saisie_met(char *s, int *pos, int c) {
    int n;
    for (n = strlen(s) + 1; n > *pos; n--) s[n] = s[n - 1];
    s[(*pos)++] = c;
}
