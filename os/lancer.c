/* lancer.c : charger un programme .IRX dans une place, et DEMARRE.TXT (rapport 05 §9).

   Un .IRX est un .IMX à l'adresse 0xC000 : un mot d'adresse, puis le code, les constantes et l'image
   des données (8 192 mots au plus), octet haut d'abord. On le lit par l'API fichiers du moniteur
   (0x15, lecture en flux, ops 1, 6 et 7), directement dans la banque de code de la place, vue par
   BANK1 le temps de la lecture. */

enum { NPLACE = 16, LIBRE = 0, PRET, ATTEND };
enum { NOMFIC = 12 };

int etat[NPLACE];                  /* LIBRE, PRET (pas encore parti, ou à reprendre), ATTEND (dans evenement()) */
int attend_f[NPLACE];              /* la fenêtre qu'il attend (-1 : n'importe laquelle des siennes) */
int ctx[NPLACE][6];                /* R4 R5 R6 R7 BANK0 BANK1 : changer.s */
char nomp[NPLACE][NOMFIC + 1];     /* nom du fichier, pour les messages */

void copie_nom(char *d, char *s, int n) {
    int i;
    for (i = 0; i < n && s[i]; i++) d[i] = s[i] & 255;
    d[i] = 0;
}

#ifdef IM1
int apific(int op, int *adr, int mode, int n);
extern int nbfic;

/* Lit au plus n mots du fichier ouvert en a ; rend le nombre de mots lus, -1 si erreur. */
int lit_mots(int *a, int n) {
    int t;
    t = 0;
    while (t < n) {
        if (apific(7, a + t, 0, n - t)) return -1;
        if (!nbfic) break;
        t += nbfic;
    }
    return t;
}

int ouvre_lecture(char *nom) { return !apific(1, nom, 0, 0) && !apific(6, 0, 0, 0); }

/* Lance le programme nom ; rend sa place, ou -1. */
int lancer(char *nom) {
    char n[NOMFIC + 1];
    int p, b1, k, en_tete, x;
    copie_nom(n, nom, NOMFIC);     /* nom peut être dans la banque de code de l'appelant */
    for (p = 0; p < NPLACE && etat[p] != LIBRE; p++) ;
    if (p == NPLACE || !ouvre_lecture(n)) return -1;
    if (lit_mots(&en_tete, 1) != 1 || en_tete != 0xC000) return -1;
    b1 = BANK1;
    BANK1 = 64 + 16 * p;
    k = lit_mots(FENETRE1, 8192);
    if (k == 8192 && lit_mots(&x, 1) != 0) k = -1;           /* trop grand */
    BANK1 = b1;
    if (k <= 0) return -1;
    ctx[p][0] = ctx[p][1] = 0;
    ctx[p][2] = 0xBFFF;
    ctx[p][3] = 0xC000;
    ctx[p][4] = 65 + 16 * p;
    ctx[p][5] = 64 + 16 * p;
    copie_nom(nomp[p], n, NOMFIC);
    for (k = 0; nomp[p][k]; k++) if (nomp[p][k] >= 'a' && nomp[p][k] <= 'z') nomp[p][k] -= 32;   /* les messages : HOG.IRX */
    etat[p] = PRET;
    return p;
}

/* ---- DEMARRE.TXT : une ligne par programme, « VAGUE.IRX » ou « Vague=VAGUE.IRX » ----
   Lignes vides et lignes commençant par # ignorées. Le fichier est lu en entier avant de lancer
   quoi que ce soit (le moniteur n'a qu'un flux de lecture). */
enum { TDEM = 2048 };
int tdem[TDEM];

int lit_demarre(void) {            /* rend le nombre de caractères */
    int k;
    if (!ouvre_lecture("DEMARRE.TXT")) return 0;
    k = 0;
    while (k < TDEM) {
        if (apific(7, tdem + k, 1, TDEM - k) || !nbfic) break;
        k += nbfic;
    }
    return k;
}
#else
int lancer(char *nom) { return -1; }
int lit_demarre(void) { return 0; }
int tdem[1];
#endif

/* Les programmes du menu du fond : les ndem lignes de DEMARRE.TXT d'abord ; menu_fond() (noyau.c) ajoute ceux de la
   carte à chaque ouverture. */
char mnom[NMENU][NOMMENU + 1], mfic[NMENU][NOMFIC + 1];
int ndem;

void demarre(void) {
    int n, i, j, k, e, c;
    n = lit_demarre();
    mnb = 0;
    i = 0;
    while (i < n && mnb < NMENU - 1) {
        for (j = i; j < n && tdem[j] != '\n' && tdem[j] != '\r'; j++) ;    /* la ligne i..j */
        while (i < j && (tdem[i] == ' ' || tdem[i] == '\t')) i++;
        k = j;
        while (k > i && (tdem[k - 1] == ' ' || tdem[k - 1] == '\t')) k--;
        if (k > i && tdem[i] != '#') {
            for (e = i; e < k && tdem[e] != '='; e++) ;
            c = 0;
            if (e < k) {           /* Nom=FICHIER */
                while (i < e && c < NOMMENU) mnom[mnb][c++] = tdem[i++] & 255;
                i = e + 1;
            }
            mnom[mnb][c] = 0;
            for (c = 0; i < k && c < NOMFIC; i++) mfic[mnb][c++] = tdem[i] & 255;
            mfic[mnb][c] = 0;
            if (!mnom[mnb][0]) {   /* sans nom : celui du fichier, sans « .IRX » */
                for (c = 0; mfic[mnb][c] && mfic[mnb][c] != '.' && c < NOMMENU; c++) mnom[mnb][c] = mfic[mnb][c];
                mnom[mnb][c] = 0;
            }
            mnb++;
        }
        i = j + 1;
    }
    ndem = mnb;
    for (i = 0; i < ndem; i++) lancer(mfic[i]);
}
