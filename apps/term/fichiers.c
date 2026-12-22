/* fichiers.c : les commandes de fichiers du Terminal (contrat 08 §4.1, lot 2B) : ls, cat, rm. Les autres (cp, mv, wc, head, tail, grep,
   hexdump, df) sont des programmes texte à part : apps/cp.c, mv.c, wc.c, head.c, tail.c, grep.c, hexdump.c, df.c, avec apps/term/texte.h
   (décision du coordinateur, 22/12 : le Terminal dépassait 8 192 mots). Inclus par terminal.c APRÈS les primitives du §4.6 (ecrit, ecrit_n, ecrit_32, faute, faute_txt, interrompu,
   option, erreur_arg, cede) : ce fichier ne parle jamais à la fenêtre, seulement à elles.

   Chaque commande est une fonction int c_NOM(int n, char **a) : a[0] est le mot tapé, elle rend le code du §3.5.
   Les fichiers se lisent par le flux du moniteur en mode 0 (2 octets par mot, octet haut d'abord, CR gardés), par blocs de
   256 mots rangés dans tlire[] de libc.c (on n'appelle jamais lire() ici) ; la taille exacte vient de fichier_op(4).
   Les compteurs de plus de 16 bits sont des paires {haut, bas}. Pas de gros tableau local : tout est global (préfixe fx_). */

char fx_l[204];                    /* une ligne ; un nom rempli d'espaces ; un message composé */
char fx_p[80];                     /* un chemin composé (cp, mv) */
int fx_t[3];                       /* fichier_op(4) : taille haute, taille basse, attributs */
unsigned fx_rh, fx_rl;             /* octets du fichier ouvert pas encore lus */
int fx_pos, fx_nb;                 /* octet courant et octets du bloc dans tlire[] */
int fx_err;                        /* 1 : la lecture a échoué */
int fx_cont;                       /* fx_ligne : 1 si la ligne continue au prochain appel */

/* « CMD : arrêté » (Échap, §3.8) */
int fx_stop(char *c) {
    faute_txt(c, "arr\xEAt\xE9");
    return 130;
}

int fx_maj(int c) { return c >= 'a' && c <= 'z' ? c - 32 : c; }

/* « CMD : il manque... / trop d'arguments » (k : voir erreur_arg) ; rend 2 */
int fx_arg(char *c, int k) {
    erreur_arg(c, k);
    return 2;
}

void fx_cat(char *d, char *s) { strcpy(d + strlen(d), s); }

/* s (puis « / » si dos) écrit sur w colonnes au moins, complété d'espaces */
void fx_pad(char *s, int dos, int w) {
    int i;
    for (i = 0; s[i] && i < 60; i++) fx_l[i] = s[i];
    if (dos) fx_l[i++] = '/';
    while (i < w) fx_l[i++] = ' ';
    fx_l[i] = 0;
    ecrit(fx_l);
}

int fx_zero(unsigned *p) { return !p[0] && !p[1]; }

/* L'octet i du bloc */
int fx_o(int i) {
    int w;
    w = tlire[i >> 1];
    return (i & 1 ? w : w >> 8) & 255;
}

/* Ouvre NOM en lecture ; fx_rh:fx_rl = sa taille. Rend 0, ou écrit le message et rend 1. */
int fx_ouvre(char *nom) {
    int r;
    r = fichier_op(4, nom, fx_t);
    if (!r && fx_t[2] & 0x10) r = -2;
    if (!r) r = fichier_op(1, nom, 0);
    if (r) {
        faute(nom, r == -6 ? -1 : r);          /* un nom qui ne peut pas exister est « introuvable » */
        return 1;
    }
    fx_rh = fx_t[0];
    fx_rl = fx_t[1];
    fx_pos = fx_nb = fx_err = 0;
    return 0;
}

/* Le bloc suivant dans tlire[] (512 octets au plus, sans dépasser la taille) ; rend son nombre d'octets, 0 à la fin. */
int fx_bloc(void) {
    unsigned c;
    if (fx_zero(&fx_rh)) return 0;
    if (apific(7, tlire, 0, TLIRE)) c = 0; else c = nbfic << 1;
    if (!c) {
        fx_err = 1;                /* le fichier devait encore avoir des octets */
        return 0;
    }
    if (!fx_rh && fx_rl < c) c = fx_rl;
    if (fx_rl < c) fx_rh--;
    fx_rl -= c;
    return c;
}

/* La ligne suivante dans fx_l (sans LF ni CR). coupe = 1 : seulement ses 200 premiers caractères (le reste est jeté) ;
   coupe = 0 : par morceaux de 200 ; fx_cont = 1 si la ligne continue au prochain appel. Rend 0 à la fin du fichier. */
int fx_ligne(int coupe) {
    int c, k, vu;
    k = vu = fx_cont = 0;
    for (;;) {
        if (fx_pos >= fx_nb) {
            fx_nb = fx_bloc();
            fx_pos = 0;
            if (!fx_nb) break;
        }
        if (k == 200 && !coupe) {
            fx_cont = 1;
            break;
        }
        c = fx_o(fx_pos++);
        vu = 1;
        if (c == '\n') break;
        if (c != '\r' && c && k < 200) fx_l[k++] = c;
    }
    fx_l[k] = 0;
    return vu;
}

/* Rend 1 (et écrit le message) si la lecture a échoué */
int fx_fin(char *nom) {
    if (!fx_err) return 0;
    faute(nom, -8);
    return 1;
}

/* ---- ls ---- */
void fx_ent(char *nom, int *t, int lg, int k) {
    int dos;
    dos = t[2] & 0x10;
    if (lg) {                      /* nom sur 12 colonnes, une espace, taille exacte sur 10 */
        fx_pad(nom, 0, 12);
        ecrit(" ");
        if (dos) ecrit(" <dossier>"); else ecrit_32(t[0], t[1], 10);
        ecrit("\n");
        return;
    }
    if (k & 1) ecrit("   ");        /* deux par ligne : nom sur 12 colonnes, taille sur 6, 3 espaces entre les deux */
    fx_pad(nom, dos, 12);
    if (dos) ecrit(" <DOS>"); else ecrit_n(t[0] ? 65535 : t[1], 6);
    if (k & 1) ecrit("\n");
}

int c_ls(int n, char **a) {
    int dr, i, k, r, t[3];
    char nom[16], *p, *b;
    i = option(a, n, "l", &dr);
    if (i < 0) return 2;
    if (n - i > 1) return fx_arg(a[0], 1);
    p = i < n ? a[i] : "";
    if (*p) {
        r = fichier_op(4, p, t);
        if (r) {
            if (r == -1) faute_txt(p, "dossier introuvable"); else faute(p, r);
            return 1;
        }
        if (!(t[2] & 0x10)) {      /* un fichier : sa seule ligne */
            for (b = p; *p; p++) if (*p == '/') b = p + 1;
            for (k = 0; b[k] && k < 13; k++) nom[k] = fx_maj(b[k]);
            nom[k] = 0;
            fx_ent(nom, t, dr & 1, 0);
            if (!(dr & 1)) ecrit("\n");
            return 0;
        }
    }
    for (k = 0; (r = lister(p, k, nom, t)) > 0; k++) {
        fx_ent(nom, t, dr & 1, k);
        if (interrompu()) return fx_stop(a[0]);
    }
    if (r < 0) {
        faute(*p ? p : a[0], r);
        return 1;
    }
    if (k & 1 && !(dr & 1)) ecrit("\n");
    return 0;
}

/* ---- cat, rm ---- */
int c_cat(int n, char **a) {
    int i, r;
    if (n < 2) return fx_arg(a[0], 3);
    r = 0;
    for (i = 1; i < n; i++) {
        if (fx_ouvre(a[i])) {
            r = 1;
            continue;
        }
        while (fx_ligne(0)) {
            ecrit(fx_l);
            if (!fx_cont) ecrit("\n");
            if (interrompu()) return fx_stop(a[0]);
        }
        if (fx_fin(a[i])) r = 1;
    }
    return r;
}

int c_rm(int n, char **a) {
    int i, e, r;
    if (n < 2) return fx_arg(a[0], 3);
    r = 0;
    for (i = 1; i < n; i++) {
        if (interrompu()) return fx_stop(a[0]);
        e = fichier_op(3, a[i], 0);
        if (e) {
            faute(a[i], e == -6 ? -1 : e);
            r = 1;
        }
    }
    return r;
}

/* ---- noms et nombres, pour systeme.c ---- */
int fx_meme(char *x, char *y) {     /* mêmes noms, majuscules et minuscules confondues */
    while (*x && fx_maj(*x) == fx_maj(*y)) {
        x++;
        y++;
    }
    return !*x && !*y;
}

void fx_hex(char *d, unsigned v, int k) {     /* les k chiffres hexadécimaux de v (majuscules) en d */
    int c;
    while (k--) {
        c = v & 15;
        d[k] = c + (c < 10 ? '0' : 'A' - 10);
        v >>= 4;
    }
}
