/* lancer.c : charger un programme .IRX dans une place, et DEMARRE.TXT (rapport 05 §9).

   Un .IRX est un .IMX à l'adresse 0xC000 : un mot d'adresse, puis le code, les constantes et l'image
   des données (8 192 mots au plus), octet haut d'abord. On le lit par l'API fichiers du moniteur
   (0x15, lecture en flux, ops 1, 6 et 7), directement dans la banque de code de la place, vue par
   BANK1 le temps de la lecture. */

enum { NPLACE = 16, LIBRE = 0, PRET, ATTEND, ATT_ECR, ATT_ENT, FINI };   /* info_place() rend etat - 1 (rapport 08 §2.1) */
enum { NOMFIC = 12 };

int etat[NPLACE];                  /* LIBRE, PRET (pas encore parti, ou à reprendre), ATTEND (dans evenement()), ATT_ECR (attend
                                      de la place dans sa sortie), ATT_ENT (attend son entrée), FINI (enfant attaché fini, code
                                      et sortie pas encore lus par son parent) */
int attend_f[NPLACE];              /* la fenêtre qu'il attend (-1 : n'importe laquelle des siennes) */
/* ctx, nomp, code_fin, cpus, cpum et mots (368 mots) ne servent qu'à une place prise, et lancer_arg() les remplit : sur l'IM-1 ils sont dans
   tdem (mots 704 à 1071), que le texte de DEMARRE.TXT n'occupe plus dès le premier programme lancé (rapport 18 : la pile du noyau
   garde ses 1 000 mots). */
#ifdef IM1
asm(".equ _nomp, _police + 704");
asm(".equ _ctx, _police + 912");
asm(".equ _code_fin, _police + 1008");
asm(".equ _cpus, _police + 1024");
asm(".equ _cpum, _police + 1040");
asm(".equ _mots, _police + 1056");
extern
#endif
int ctx[NPLACE][6];                /* R4 R5 R6 R7 BANK0 BANK1 : changer.s */
#ifdef IM1
extern
#endif
char nomp[NPLACE][NOMFIC + 1];     /* nom du fichier, pour les messages */

/* ---- rapport 08 §2.2 à §2.6 : arguments, sortie et entrée des programmes texte, parent ----
   La sortie (512 caractères) et l'entrée (256) de chaque place sont des anneaux en SDRAM (banques 42 et 43, un caractère
   par mot) ; les arguments (63 caractères au plus) sont dans la banque 41, en 128 p. Les index restent en RAM. */
enum { B_ARGS = 41, B_SORTIE = 42, B_ENTREE = 43, TSORTIE = 512, TENTREE = 256, NARGS = 63 };
int parent[NPLACE];                /* place du parent si le programme est attaché, sinon -1 (valable si etat != LIBRE) */
#ifdef IM1
extern int code_fin[NPLACE], mots[NPLACE];
extern unsigned cpus[NPLACE], cpum[NPLACE];
#else
int code_fin[NPLACE];              /* son code, quand il est fini */
unsigned cpus[NPLACE], cpum[NPLACE];   /* temps de processeur : secondes, et millisecondes en plus */
int mots[NPLACE];                  /* mots de code lus au lancement */
#endif
int ocnt[NPLACE], orp[NPLACE];     /* sortie : caractères en attente, index de lecture */
int icnt[NPLACE], irp[NPLACE];     /* entrée : de même */
int ifin[NPLACE];                  /* 1 : l'entrée est finie (le parent l'a dit, ou s'est détaché) */

/* Copie de n mots entre la RAM et une banque de SDRAM (b), vue par BANK1 le temps de la copie : d et s ne sont jamais dans
   la banque de code de l'appelant (les chaînes des programmes sont recopiées avant). */
#ifdef IM1
void bk_lit(int b, int adr, char *d, int n) {
    int b1, i;
    b1 = BANK1;
    BANK1 = b;
    for (i = 0; i < n; i++) d[i] = FENETRE1[adr + i];
    BANK1 = b1;
}
void bk_ecrit(int b, int adr, char *s, int n) {
    int b1, i;
    b1 = BANK1;
    BANK1 = b;
    for (i = 0; i < n; i++) FENETRE1[adr + i] = s[i];
    BANK1 = b1;
}
#else
unsigned mbanc[7][8192];           /* sur le Mac : les banques 41 à 47 */
void bk_lit(int b, int adr, char *d, int n) { int i; for (i = 0; i < n; i++) d[i] = mbanc[b - B_ARGS][adr + i]; }
void bk_ecrit(int b, int adr, char *s, int n) { int i; for (i = 0; i < n; i++) mbanc[b - B_ARGS][adr + i] = s[i]; }
#endif

/* Ajoute à l'anneau de la place p (banque b, taille t, une puissance de 2) au plus n caractères de s ; rend le nombre mis. */
int an_ecrit(int b, int t, int p, int *rp, int *cnt, char *s, int n) {
    int m, w, k;
    m = t - *cnt;
    if (n < m) m = n;
    w = (*rp + *cnt) & (t - 1);
    k = t - w;
    if (k > m) k = m;
    bk_ecrit(b, t * p + w, s, k);
    if (m > k) bk_ecrit(b, t * p, s + k, m - k);
    *cnt += m;
    return m;
}

/* Retire de l'anneau au plus n caractères, dans d ; rend le nombre lu. */
int an_lit(int b, int t, int p, int *rp, int *cnt, char *d, int n) {
    int m, r, k;
    m = *cnt;
    if (n < m) m = n;
    r = *rp;
    k = t - r;
    if (k > m) k = m;
    bk_lit(b, t * p + r, d, k);
    if (m > k) bk_lit(b, t * p, d + k, m - k);
    *rp = (r + m) & (t - 1);
    *cnt -= m;
    return m;
}

/* Les deux ci-dessous passent par un tampon de 32 caractères : s et d sont ceux d'un programme (s peut être dans sa banque
   de code, que bk_lit et bk_ecrit ne dérangent qu'un instant). an_met rend le nombre de caractères acceptés (la place peut
   manquer), an_prend le nombre lus. */
int an_met(int b, int t, int p, int *rp, int *cnt, char *s, int n) {
    char c[32];
    int a, k, m, i;
    for (a = 0; a < n; a += m) {
        k = n - a;
        if (k > 32) k = 32;
        for (i = 0; i < k; i++) c[i] = s[a + i] & 255;
        m = an_ecrit(b, t, p, rp, cnt, c, k);
        if (m < k) return a + m;   /* pleine */
    }
    return n;
}

int an_prend(int b, int t, int p, int *rp, int *cnt, char *d, int max) {
    char c[32];
    int a, k, m, i;
    for (a = 0; a < max; a += m) {
        k = max - a;
        if (k > 32) k = 32;
        m = an_lit(b, t, p, rp, cnt, c, k);
        for (i = 0; i < m; i++) d[a + i] = c[i];
        if (m < k) return a + m;   /* vide */
    }
    return max;
}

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
int fa_ouvre(char *nom, char *c);  /* fat.c : un programme ouvert par son chemin, ou cherché dans le dossier courant puis à la racine */

/* Lance le programme nom avec la ligne d'arguments (63 caractères au plus) ; lien = 1 : attaché à l'appelant (rapport 08
   §2.2). Rend sa place, ou -1. nom et ligne peuvent être dans la banque de code de l'appelant : on les recopie d'abord.
   nom : un chemin (§6.2), ou un nom cherché dans le dossier courant de l'appelant, puis à la racine (fa_ouvre). Le
   programme prend le dossier courant de l'appelant ; lancé par le noyau (menu du fond, DEMARRE.TXT), la racine (§6.3). */
int lancer_arg(char *nom, char *ligne, int lien) {
    char n[NOMFIC + 1], a[NARGS + 1];
    int p, b1, k, en_tete, x, nm;
    for (k = 0; k <= NARGS && ligne[k]; k++) a[k] = ligne[k] & 255;
    if (k > NARGS) return -1;      /* plus de 63 caractères : rien n'est lancé */
    a[k] = 0;
    for (p = 0; p < NPLACE && etat[p] != LIBRE; p++) ;
    if (p == NPLACE || !fa_ouvre(nom, n)) return -1;
    if (lit_mots(&en_tete, 1) != 1 || en_tete != 0xC000) return -1;
    b1 = BANK1;
    BANK1 = 64 + 16 * p;
    k = lit_mots(FENETRE1, 8192);
    if (k == 8192 && lit_mots(&x, 1) != 0) k = -1;           /* trop grand */
    BANK1 = b1;
    if (k <= 0) return -1;
    nm = k;
    ctx[p][0] = ctx[p][1] = 0;
    ctx[p][2] = 0xBFFF;
    ctx[p][3] = 0xC000;
    ctx[p][4] = 65 + 16 * p;
    ctx[p][5] = 64 + 16 * p;
    copie_nom(nomp[p], n, NOMFIC); /* son nom 8.3, en majuscules (fa_ouvre) : les messages, info_place */
    bk_ecrit(B_ARGS, 128 * p, a, NARGS + 1);
    BANK1 = B_ARGS;                /* le dossier courant : celui de l'appelant, ou la racine ("") */
    for (k = 0; k < 64; k++) FENETRE1[128 * p + 64 + k] = courante >= 0 ? FENETRE1[128 * courante + 64 + k] : 0;
    BANK1 = b1;
    parent[p] = lien && courante >= 0 ? courante : -1;
    code_fin[p] = 0;
    ocnt[p] = orp[p] = icnt[p] = irp[p] = ifin[p] = 0;
    cpus[p] = cpum[p] = 0;
    mots[p] = nm;
    etat[p] = PRET;
    return p;
}

int lancer(char *nom) { return lancer_arg(nom, "", 0); }

/* ---- DEMARRE.TXT : une ligne par programme, « VAGUE.IRX », « Vague=VAGUE.IRX » ou « Pong=JEUX/PONG.IRX » ----
   Lignes vides et lignes commençant par # ignorées. Le fichier est lu en entier avant de lancer
   quoi que ce soit (le moniteur n'a qu'un flux de lecture). Le fichier : 24 caractères au plus, un chemin depuis la
   racine (rapport 08 §6.6).

   Les lignes du menu du fond, celles de la page montrée (noms : 17 x 25 mots ; fichiers : 17 x 25 mots, rapport 08 §6.6) sont les 850 derniers
   mots de tdem (lot 4A : les tableaux mnom, 425 mots, et mfic, 221 mots, quittent les variables du noyau : 646 mots de
   plus pour sa pile, malgré les chemins de 24 caractères) : DEMARRE.TXT est lu dans les
   1 198 premiers mots de tdem, analysé, puis seulement les programmes sont lancés (fa_ouvre se sert du début de tdem,
   mots 0 à 703, voir fat.c, et lancer_arg() des mots 704 à 1071 ; le texte n'y sert plus). Les autres pages prennent leur
   place : celles de DEMARRE.TXT sont gardées dans la banque 41, après les arguments (rapport 33). */
enum { TDEM = 2048, NOMDEM = 24, TTEXTE = TDEM - NMENU * (NOMMENU + NOMDEM + 2) };
extern int tdem[];                 /* TDEM mots : la place de la police, copiée en SDRAM au départ (gpolice_range(), gpu.c) */
asm(".equ _tdem, _police");
char *menu_nom(int i) { return (char *)tdem + TTEXTE + (NOMMENU + 1) * i; }
char *menu_fic(int i) { return (char *)tdem + TDEM - NMENU * (NOMDEM + 1) + (NOMDEM + 1) * i; }
asm(".equ _mnom, _police + 1198");  /* le nom « mnom » (17 x 25 mots) reste dans noyau.sym pour les bancs : tdem + TTEXTE */

int lit_texte(char *nom, int max) {          /* au plus max caractères du fichier, dans tdem ; rend leur nombre */
    int k;
    if (!ouvre_lecture(nom)) return 0;
    k = 0;
    while (k < max) {
        if (apific(7, tdem + k, 1, max - k) || !nbfic) break;
        k += nbfic;
    }
    return k;
}
#else
int lancer_arg(char *nom, char *ligne, int lien) { (void)nom; (void)ligne; (void)lien; return -1; }
int lancer(char *nom) { (void)nom; return -1; }
int lit_texte(char *nom, int max) { (void)nom; (void)max; return 0; }
enum { TTEXTE = 0 };
int tdem[1];
enum { NOMDEM = 24 };
char mnom[NMENU * (NOMMENU + NOMDEM + 2)];       /* les noms, puis les fichiers, comme dans tdem */
char *menu_nom(int i) { return mnom + (NOMMENU + 1) * i; }
char *menu_fic(int i) { return mnom + NMENU * (NOMMENU + 1) + (NOMDEM + 1) * i; }
#endif

/* Les programmes du menu du fond : les ndem lignes de DEMARRE.TXT d'abord ; menu_fond() (noyau.c) ajoute ceux de la
   carte à chaque ouverture. Dans la banque 41, à partir de DEM : les LDEM mots des lignes gardées dans tdem, noms puis fichiers. */
int ndem;
enum { DEM = 2048, LDEM = NMENU * (NOMMENU + NOMDEM + 2) };

void demarre(void) {
    int n, i, j, k, e, c;
    char *m, *f;
    n = lit_texte("DEMARRE.TXT", TTEXTE);
    mnb = 0;
    i = 0;
    while (i < n && mnb < NMENU - 1) {
        for (j = i; j < n && tdem[j] != '\n' && tdem[j] != '\r'; j++) ;    /* la ligne i..j */
        while (i < j && (tdem[i] == ' ' || tdem[i] == '\t')) i++;
        k = j;
        while (k > i && (tdem[k - 1] == ' ' || tdem[k - 1] == '\t')) k--;
        if (k > i && tdem[i] != '#') {
            m = menu_nom(mnb);
            f = menu_fic(mnb);
            for (e = i; e < k && tdem[e] != '='; e++) ;
            c = 0;
            if (e < k) {           /* Nom=FICHIER */
                while (i < e && c < NOMMENU) m[c++] = tdem[i++] & 255;
                i = e + 1;
            }
            m[c] = 0;
            for (c = 0; i < k && c < NOMDEM; i++) f[c++] = tdem[i] & 255;
            f[c] = 0;
            if (!m[0]) {           /* sans nom : celui du fichier (le dernier nom du chemin), sans « .IRX » */
                for (e = c = 0; f[c]; c++) if (f[c] == '/') e = c + 1;
                for (c = 0; f[e + c] && f[e + c] != '.' && c < NOMMENU; c++) m[c] = f[e + c];
                m[c] = 0;
            }
            mnb++;
        }
        i = j + 1;
    }
    ndem = mnb;
    bk_ecrit(B_ARGS, DEM, menu_nom(0), LDEM);
    for (i = 0; i < ndem; i++) lancer(menu_fic(i));
}
