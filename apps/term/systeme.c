/* systeme.c : les commandes de programmes et de système du Terminal (contrat 08 §4.2, lot 2B) : ps, kill, mem, uptime,
   version, carte, bureau. Inclus par terminal.c APRÈS fichiers.c (fx_pad et le tampon fx_l y sont) et les primitives du §4.6.
   Chaque commande est int c_NOM(int n, char **a) ; elle écrit par ecrit() et ses cousines, jamais dans la fenêtre. */

char *sy_cartes[4] = { "\xE9tape 9", "\xE9tape 10 avec LINE_V", "v2", "v2 avec LINE_V" };

void sy_deux(unsigned v) {         /* v sur deux chiffres */
    char b[3];
    b[0] = '0' + v / 10;
    b[1] = '0' + v % 10;
    b[2] = 0;
    ecrit(b);
}

/* mots × 64, à partir d'un nombre de blocs de 64 mots : (v >> 10, v << 6) */
void sy_mots(unsigned v) { ecrit_32(v >> 10, v << 6, 0); }

int c_ps(int n, char **a) {
    int p, me, t[5];
    unsigned s;
    char nom[16];
    if (n > 1) return fx_arg(a[0], 1);
    ecrit("  N  NOM          FEN  MOTS  TEMPS  PARENT\n");
    me = ma_place();
    for (p = 0; p < 16; p++) {
        if (info_place(p, nom, t) != 1) continue;
        ecrit(p == me ? "*" : " ");
        ecrit_n(p, 2);
        ecrit("  ");
        fx_pad(nom, 0, 12);
        ecrit(" ");
        ecrit_n(t[0], 3);
        ecrit(" ");
        ecrit_n(t[2], 5);
        ecrit(" ");
        s = t[1];
        ecrit_n(s / 60, 3);
        ecrit(":");
        sy_deux(s % 60);
        if (t[3] >= 0) {
            ecrit("  ");
            ecrit_n(t[3], 0);
        }
        ecrit("\n");
    }
    return 0;
}

int c_kill(int n, char **a) {
    int dr, i, p, e, nb, soi, num, t[5];
    char nom[16], *s;
    i = option(a, n, "9", &dr);
    if (i < 0) return 2;
    if (i >= n || n - i > 1) return fx_arg(a[0], i >= n ? 0 : 1);
    s = a[i];
    num = *s != 0;                            /* un numéro de place, sinon un nom (avec ou sans .IRX) */
    for (p = 0; s[p]; p++) if (s[p] < '0' || s[p] > '9') num = 0;
    p = atoi(s);
    fx_p[0] = 0;
    if (strlen(s) < 20) {
        strcpy(fx_p, s);
        for (e = 0; s[e] && s[e] != '.'; e++) ;
        if (!s[e]) fx_cat(fx_p, ".IRX");
    }
    nb = soi = 0;
    for (e = 0; e < 16; e++)
        if (info_place(e, nom, t) == 1 && (num ? e == p : fx_meme(nom, fx_p))) {
            if (terminer(e, dr & 1) == -2) soi = 1; else nb++;
        }
    if (soi) faute_txt(a[0], "c'est le Terminal lui-m\xEAme");
    else if (!nb && num) {
        strcpy(fx_l, s);
        fx_cat(fx_l, " : pas de programme");
        faute_txt(a[0], fx_l);
    } else if (!nb) faute_txt(s, "pas de programme");
    return soi || !nb;
}

int c_mem(int n, char **a) {
    int t[5];
    if (n > 1) return fx_arg(a[0], 1);
    memoire_libre(t, 5);
    ecrit("programmes       ");
    ecrit_n(16 - t[0], 0);
    ecrit(" sur 16\nfen\xEAtres         ");
    ecrit_n(20 - t[1], 0);
    ecrit(" sur 20\ncarte graphique  ");
    sy_mots(t[2]);
    ecrit(" mots libres, plus grand morceau ");
    sy_mots(t[3]);
    ecrit("\npile du noyau    ");
    ecrit_n(t[4], 0);
    ecrit(" mots jamais touch\xE9s\n");
    return 0;
}

void sy_hms(int h, int m, int s) {
    sy_deux(h);
    ecrit(":");
    sy_deux(m);
    ecrit(":");
    sy_deux(s);
}

int c_uptime(int n, char **a) {
    int h, m, s, d[4], t[5];
    if (n > 1) return fx_arg(a[0], 1);
    heure(&h, &m, &s);
    depuis_depart(d);
    memoire_libre(t, 5);
    sy_hms(h, m, s);
    ecrit("  en marche depuis ");
    ecrit_n(d[0], 0);
    ecrit(" j ");
    sy_hms(d[1], d[2], d[3]);
    ecrit(", ");
    ecrit_n(16 - t[0], 0);
    ecrit(" programmes\n");
    return 0;
}

int c_version(int n, char **a) {
    char b[5];
    if (n > 1) return fx_arg(a[0], 1);
    fx_hex(b, version(), 4);
    b[4] = 0;
    ecrit("Irchystem 0.8, noyau ");
    ecrit(b);
    ecrit(", Terminal 0.8\n");
    return 0;
}

int c_carte(int n, char **a) {
    int k;
    if (n > 1) return fx_arg(a[0], 1);
    k = carte();
    ecrit("carte graphique : ");
    ecrit(k >= 0 && k < 4 ? sy_cartes[k] : "inconnue");
    ecrit(" (carte() = ");
    ecrit_n(k, 0);
    ecrit(")\n");
    return 0;
}

int c_bureau(int n, char **a) {
    char *s;
    if (n > 2) return fx_arg(a[0], 1);
    if (n == 1) {
        ecrit("bureau ");
        ecrit_n(bureau() + 1, 0);
        ecrit("\n");
        return 0;
    }
    s = a[1];
    if (s[1] || s[0] < '1' || s[0] > '4') {
        faute_txt(a[0], "de 1 \xE0 4");
        return 2;
    }
    aller_bureau(s[0] - '1');
    return 0;
}
