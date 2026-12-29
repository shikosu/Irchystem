/* edit.c : EDIT.IRX, l'éditeur de texte d'Irchystem (rapport 08 §5). Lancé par « edit FICHIER ».

   Zone utile de 648 x 500, fond BLANC, texte NOIR en caractères de 8 x 16 : 80 colonnes x 30 lignes (le caractère (c, l) est en
   x = 4 + 8 c, y = 2 + 16 l), puis la ligne d'état (bande GRIS de y = 484 à 500). Curseur : pavé noir de 8 x 15, le caractère
   dessous en blanc. Une ligne de plus de 80 colonnes : tout le texte se décale de 40 colonnes quand le curseur sort à droite
   (ou revient quand il sort à gauche). Une tabulation du fichier occupe une case ; la touche Tab tape 4 espaces.

   Où est le texte (rapport 35 §1) : dans les banques en plus du programme, banque(0) à banque(12) : une ligne par case de 128
   mots, 64 cases par banque, donc 832 lignes. Une case est la suite d'octets « longueur, caractères 1 à 255 », deux par mot,
   le premier dans l'octet bas. La banque(13) est le presse-papiers (32 lignes). num[0 .. nl - 1] donne la case de chaque
   ligne, dans l'ordre, num[nl .. 831] les cases libres : insérer une ligne décale num[], aucune ligne n'est recopiée.
   La ligne en cours d'édition est dans lg[] (le cache de la ligne lgy), dépliée ; elle est réécrite à chaque changement.

   Règle d'irx.h : pas d'evenement() avec un fichier ouvert. Le fichier est lu en entier avant la boucle et écrit en entier d'un coup. */
#include "irx.h"
#include "banques.h"
#include "arret.h"

enum {
    LC = 80, HL = 30,              /* colonnes et lignes visibles */
    LARGE = 648, HAUT = 500, XT = 4, YT = 2, YETAT = 484, DEC = 40,
    NLMAX = 832, LMAX = 255, NPP = 32, NMES = 76,
    M_NORM = 0, M_QUIT, M_CHERCHE, M_LIGNE, M_FIN,      /* ce que fait le clavier */
    K_F2 = 0x13B, K_F3 = 0x13C, K_F5 = 0x13E, K_F6 = 0x13F, K_F10 = 0x143     /* 0x100 + code HID */
};

int f;                             /* la fenêtre */
int bk[14];                        /* mes banques en plus : banque(0) à banque(13) */
int num[NLMAX];                    /* num[0 .. nl - 1] : la case de chaque ligne ; ensuite, les cases libres */
int nl;                            /* nombre de lignes (1 au moins) */
int lg[256], lgy = -1;             /* la ligne lgy, en cours d'édition : lg[0] = longueur, lg[1...] = caractères */
int tp[256];                       /* tampon de travail */
int emb[128];                      /* une case, à deux caractères par mot */
char rb[LC + 1];                   /* les colonnes visibles d'une ligne */
int cy, cx;                        /* le curseur : ligne, colonne (0 à la longueur de la ligne) */
int y0, x0;                        /* la première ligne et la première colonne visibles */
int libre_vue;                     /* 1 : la molette a bougé la vue, elle ne suit plus le curseur (jusqu'à une touche ou un clic) */
int ancien;                        /* la rangée du curseur avant la touche */
int tout;                          /* 1 : redessiner toute la zone de texte */
int modif, mode, suite, npp, tmod;
char nom[64];                      /* le fichier, en majuscules */
char mes[100];                /* le message de la ligne d'état */
char sais[44], chaine[44];         /* ce qu'on tape ; le dernier texte cherché */
char sortie[800];                  /* ce qu'écrit un outil (cc, as) */

/* ---- petites fonctions de texte ---- */
char *cat(char *d, char *s) {
    while (*s) *d++ = *s++;
    *d = 0;
    return d;
}

char *catn(char *d, int n) {
    char t[6];
    int k;
    k = 0;
    do { t[k++] = '0' + n % 10; n /= 10; } while (n);
    while (k) *d++ = t[--k];
    *d = 0;
    return d;
}

void msg(char *s) {
    int i;
    for (i = 0; s[i] && i < NMES; i++) mes[i] = s[i];
    mes[i] = 0;
}

/* ---- les cases ---- */
void lis(int c, int *d) {          /* la case c (longueur et caractères, un par mot) dans d[0 .. 255] */
    int b, o, k, n, w;
    b = bk[c >> 6];
    o = (c & 63) << 7;
    lire_banque(b, o, d, 1);
    n = (d[0] & 255) / 2 + 1;
    if (n > 1) lire_banque(b, o + 1, d + 1, n - 1);
    for (k = n - 1; k >= 0; k--) { w = d[k]; d[2 * k + 1] = (unsigned)w >> 8; d[2 * k] = w & 255; }   /* sur place, de la fin */
}

void ecris(int c, int *d) {
    int k, n;
    n = d[0] / 2 + 1;
    for (k = 0; k < n; k++) emb[k] = d[2 * k] | d[2 * k + 1] << 8;
    ecrire_banque(bk[c >> 6], (c & 63) << 7, emb, n);
}

void charge(int y) {               /* lg = la ligne y */
    if (lgy != y) { lis(num[y], lg); lgy = y; }
}

void range(void) { ecris(num[lgy], lg); modif = 1; }

int longueur(int y) {
    int t[1], c;
    if (y == lgy) return lg[0];
    c = num[y];
    lire_banque(bk[c >> 6], (c & 63) << 7, t, 1);
    return t[0] & 255;
}

int ajoute_ligne(int y) {          /* une ligne vide en y ; 0 s'il n'y a plus de place */
    int i, c;
    int z[2];
    if (nl >= NLMAX) return 0;
    c = num[nl];
    for (i = nl; i > y; i--) num[i] = num[i - 1];
    num[y] = c;
    nl++;
    lgy = -1;
    z[0] = z[1] = 0;
    ecris(c, z);
    return 1;
}

void retire_ligne(int y) {
    int i, c;
    c = num[y];
    for (i = y; i < nl - 1; i++) num[i] = num[i + 1];
    nl--;
    num[nl] = c;
    lgy = -1;
}

/* ---- le dessin ---- */
void trame(int y) {                /* rb = les 80 colonnes visibles de la ligne y */
    int i, n, c;
    for (i = 0; i < LC; i++) rb[i] = ' ';
    rb[LC] = 0;
    if (y >= nl) return;
    if (y != lgy) lis(num[y], tp);
    n = (y == lgy ? lg[0] : tp[0]) - x0;
    if (n > LC) n = LC;
    for (i = 0; i < n; i++) {
        c = y == lgy ? lg[x0 + 1 + i] : tp[x0 + 1 + i];
        rb[i] = c < 32 ? ' ' : c;
    }
}

void rangee(int r) {               /* dessine la rangée r (0 à 29) ; le curseur si c'est la sienne */
    int x, y;
    char s[2];
    trame(y0 + r);
    y = YT + 16 * r;
    texte(f, XT, y, rb, NOIR, BLANC);
    if (y0 + r == cy) {
        x = XT + 8 * (cx - x0);
        s[0] = rb[cx - x0];
        s[1] = 0;
        rect(f, x, y, 8, 15, NOIR);
        texte(f, x, y, s, BLANC, TRANSPARENT);
    }
}

void pose(char *b, int c, char *s) {
    while (*s && c < LC) b[c++] = *s++;
}

void barre(void) {                 /* la ligne d'état */
    char b[LC + 1], ti[100], *p;
    int i, n, c;
    for (i = 0; i < LC; i++) b[i] = ' ';
    b[LC] = 0;
    if (mode == M_CHERCHE || mode == M_LIGNE) {
        p = cat(ti, mode == M_CHERCHE ? "Chercher : " : "Aller \xE0 la ligne : ");
        cat(p, sais);
        pose(b, 0, ti);
        b[strlen(ti)] = '_';
    } else {
        p = cat(ti, nom[0] ? nom : "-");
        p = cat(p, "  ligne ");
        p = catn(p, cy + 1);
        p = cat(p, "/");
        p = catn(p, nl);
        p = cat(p, "  col ");
        catn(p, cx + 1);
        pose(b, 0, ti);
        n = strlen(mes);
        c = LC - n;
        if (c < strlen(ti) + 2) c = strlen(ti) + 2;
        pose(b, c, mes);
    }
    rect(f, 0, YETAT, LARGE, 16, GRIS);
    texte(f, XT, YETAT, b, NOIR, GRIS);
}

int defile(void) {                 /* la vue suit le curseur ; 1 si elle a bougé */
    int a, b;
    a = x0;
    b = y0;
    while (cx >= x0 + LC) x0 += DEC;
    while (cx < x0) x0 -= DEC;
    if (cy < y0) y0 = cy;
    if (cy >= y0 + HL) y0 = cy - HL + 1;
    return a != x0 || b != y0;
}

/* L'arrêt d'Irchystem attend un texte modifié (rapport 11 §5) : la marque suit modif, au même moment que l'étoile du titre, donc
   avant de rendre la main. Un noyau d'avant 0x0B01 n'a pas la fonction 59. */
void marque(int quoi) { if (version() >= 0x0B01) arret(quoi); }

void titre_fenetre(void) {
    char t[72];
    cat(cat(t, nom[0] ? nom : "EDIT"), modif ? " *" : "");
    titre(f, t);
    tmod = modif;
    marque(modif ? ARRET_RETIENS : ARRET_LAISSE);
}

void affiche(void) {
    int r;
    if (!libre_vue && defile()) tout = 1;
    if (tout) for (r = 0; r < HL; r++) rangee(r);
    else {
        if (ancien >= 0 && ancien < HL && ancien != cy - y0) rangee(ancien);
        if (cy >= y0 && cy < y0 + HL) rangee(cy - y0);   /* hors de la vue (molette) : pas dessiné */
    }
    barre();
    if (modif != tmod) titre_fenetre();
    montrer(f);
    tout = 0;
}

/* ---- se déplacer ---- */
void vertical(int d) {             /* d lignes plus bas (ou plus haut) */
    int n;
    cy += d;
    if (cy < 0) cy = 0;
    if (cy >= nl) cy = nl - 1;
    n = longueur(cy);
    if (cx > n) cx = n;
}

void gauche(void) {
    if (cx) cx--;
    else if (cy) { cy--; cx = longueur(cy); }
}

void droite(void) {
    if (cx < longueur(cy)) cx++;
    else if (cy < nl - 1) { cy++; cx = 0; }
}

void page(int d) {                 /* PgHaut, PgBas : 30 lignes */
    int m;
    y0 += d * HL;
    m = nl > HL ? nl - HL : 0;
    if (y0 > m) y0 = m;
    if (y0 < 0) y0 = 0;
    vertical(d * HL);
    tout = 1;
}

int molette(int n) {               /* n crans : la vue bouge de 3 n lignes, pas le curseur (rapport 13 §3) ; 1 si elle a bougé */
    int v, m;
    if (mode) return 0;
    m = nl > HL ? nl - HL : 0;
    if (m < y0) m = y0;            /* après des lignes enlevées à la fin, la vue peut être plus bas que la dernière page */
    v = y0 - 3 * n;
    if (v > m) v = m;
    if (v < 0) v = 0;
    if (v == y0) return 0;
    y0 = v;
    libre_vue = tout = 1;
    return 1;
}

void va_ligne(int n) {             /* le début de la ligne n (à partir de 1) */
    if (n > nl) n = nl;
    if (n < 1) n = 1;
    cy = n - 1;
    cx = 0;
}

/* ---- modifier le texte ---- */
void insere(int c) {
    int i;
    charge(cy);
    if (lg[0] >= LMAX) { msg("ligne pleine (255 caract\xE8res)"); return; }
    for (i = lg[0]; i > cx; i--) lg[i + 1] = lg[i];
    lg[cx + 1] = c;
    lg[0]++;
    cx++;
    range();
}

void efface(int k) {               /* le caractère k de la ligne cy */
    int i;
    charge(cy);
    for (i = k + 1; i < lg[0]; i++) lg[i] = lg[i + 1];
    lg[0]--;
    range();
}

int colle(int y) {                 /* la ligne y + 1 au bout de la ligne y ; 0 si la ligne serait trop longue */
    int a, b, i;
    charge(y);
    a = lg[0];
    b = longueur(y + 1);
    if (a + b > LMAX) { msg("ligne trop longue"); return 0; }
    lis(num[y + 1], tp);
    for (i = 0; i < b; i++) lg[a + 1 + i] = tp[1 + i];
    lg[0] = a + b;
    range();
    retire_ligne(y + 1);
    tout = 1;
    return 1;
}

void arriere(void) {
    int a;
    if (cx) { efface(cx - 1); cx--; }
    else if (cy) {
        a = longueur(cy - 1);
        if (colle(cy - 1)) { cy--; cx = a; }
    }
}

void suppr(void) {
    if (cx < longueur(cy)) efface(cx);
    else if (cy < nl - 1) colle(cy);
}

void entree(void) {                /* coupe la ligne au curseur, avec le retrait de la ligne */
    int i, n, a;
    charge(cy);
    if (!ajoute_ligne(cy + 1)) { msg("plein (832 lignes)"); return; }
    a = lg[0];
    for (n = 0; n < cx && (lg[n + 1] == ' ' || lg[n + 1] == 9); n++) ;
    tp[0] = n + a - cx;
    for (i = 0; i < n; i++) tp[1 + i] = lg[1 + i];
    for (i = cx; i < a; i++) tp[1 + n + i - cx] = lg[1 + i];
    ecris(num[cy + 1], tp);
    lg[0] = cx;
    ecris(num[cy], lg);
    modif = 1;
    cy++;
    cx = n;
    tout = 1;
}

/* ---- le presse-papiers : banque(13), une case de 256 mots par ligne ---- */
void coupe(int encore) {           /* Ctrl+K ; encore : la touche d'avant était Ctrl+K aussi */
    if (!encore) npp = 0;
    if (npp >= NPP) { msg("presse-papiers plein (32 lignes)"); return; }
    charge(cy);
    ecrire_banque(bk[13], npp << 8, lg, lg[0] + 1);
    npp++;
    if (nl == 1) { lg[0] = 0; range(); }
    else {
        retire_ligne(cy);
        if (cy >= nl) cy = nl - 1;
        modif = 1;
    }
    cx = 0;
}

void copie_ligne(void) {                 /* Ctrl+C */
    charge(cy);
    ecrire_banque(bk[13], 0, lg, lg[0] + 1);
    npp = 1;
    msg("ligne copi\xE9e");
}

void colle_pp(void) {              /* Ctrl+V : avant la ligne du curseur */
    int i;
    if (!npp) { msg("presse-papiers vide"); return; }
    if (nl + npp > NLMAX) { msg("plein (832 lignes)"); return; }
    for (i = 0; i < npp; i++) {
        ajoute_ligne(cy + i);
        lire_banque(bk[13], i << 8, tp, 1);
        if (tp[0] > 0) lire_banque(bk[13], (i << 8) + 1, tp + 1, tp[0]);
        ecris(num[cy + i], tp);
    }
    cy += npp;
    modif = 1;
    vertical(0);
}

/* ---- chercher ---- */
int dans(int d, int fin) {         /* la place de chaine dans lg, de d à fin ; -1 si elle n'y est pas */
    int p, j, n;
    n = strlen(chaine);
    for (p = d; p <= fin && p + n <= lg[0]; p++) {
        for (j = 0; j < n && lg[p + 1 + j] == chaine[j]; j++) ;
        if (j == n) return p;
    }
    return -1;
}

void trouve(void) {                /* chaine après le curseur, puis depuis le début du fichier */
    int k, y, p;
    if (!chaine[0]) { msg("rien \xE0 chercher"); return; }
    for (k = 0; k <= nl; k++) {
        y = (cy + k) % nl;
        charge(y);
        p = k == 0 ? dans(cx + 1, LMAX) : k == nl ? dans(0, cx) : dans(0, LMAX);
        if (p >= 0) {
            cy = y;
            cx = p;
            return;
        }
    }
    msg("pas trouv\xE9");
}

void ouvre_invite(int m) {
    mode = m;
    sais[0] = 0;
}

void suivant(void) {               /* F3 */
    if (chaine[0]) trouve(); else ouvre_invite(M_CHERCHE);
}

void saisie(int t) {               /* une touche pendant « Chercher » ou « Aller à la ligne » */
    int n, m;
    n = strlen(sais);
    if (t == T_ECHAP) mode = M_NORM;
    else if (t == T_ENTREE) {
        m = mode;
        mode = M_NORM;
        if (m == M_LIGNE) { if (sais[0]) va_ligne(atoi(sais)); }
        else {
            if (sais[0]) strcpy(chaine, sais);
            trouve();
        }
    } else if (t == T_ARRIERE) { if (n) sais[n - 1] = 0; }
    else if (t >= 32 && t < 256 && n < (mode == M_LIGNE ? 6 : 40) && (mode == M_CHERCHE || (t >= '0' && t <= '9'))) {
        sais[n] = t;
        sais[n + 1] = 0;
    }
}

/* ---- le fichier ---- */
int trop(int y) {                  /* le fichier ne tient pas : -1 */
    char *p;
    p = cat(mes, "trop grand : ligne ");
    catn(p, y);
    return -1;
}

int lit_fichier(void) {            /* 0 lu ; 1 nouveau fichier ; -1 refusé (message écrit) */
    int r, c, n;
    plire = flire = 0;
    r = fichier_op(1, nom, 0);
    if (r == -1) return 1;
    if (r == -2) { msg("c'est un dossier"); return -1; }
    if (r) { msg(r == -6 ? "nom invalide" : "erreur de la carte SD"); return -1; }
    n = nl = 0;
    for (;;) {
        c = lire();
        if (c == 10 || (c < 0 && n)) {
            if (nl >= NLMAX) return trop(nl + 1);
            tp[0] = n;
            ecris(num[nl], tp);
            nl++;
            n = 0;
            if (c < 0) break;
        } else if (c < 0) break;
        else {
            if (n >= LMAX) return trop(nl + 1);
            tp[1 + n++] = c;
        }
    }
    return nl ? 0 : 1;
}

int enregistre(void) {             /* 1 si c'est fait */
    int y, k, r;
    char *p;
    necrire = erfic = 0;
    r = fichier_op(2, nom, 0);
    if (r) {
        msg(r == -7 ? "erreur : carte pleine" : r == -6 ? "erreur : nom invalide" : r == -9 ? "erreur : occup\xE9" : "erreur : carte SD");
        return 0;
    }
    for (y = 0; y < nl; y++) {
        lis(num[y], tp);
        for (k = 0; k < tp[0]; k++) ecrire(tp[1 + k]);
        ecrire(10);
    }
    if (!fermer()) { msg("erreur : carte pleine"); return 0; }
    modif = 0;
    p = cat(mes, "enregistr\xE9 : ");
    p = catn(p, nl);
    cat(p, " lignes");
    return 1;
}

/* ---- compiler (F5), lancer (F6) ---- */
char *base(char *d) {              /* le nom sans son extension, dans d ; rend la fin de d */
    int n, i;
    n = strlen(nom);
    for (i = n; i > 0 && nom[i] != '.' && nom[i] != '/'; i--) ;
    if (nom[i] != '.') i = n;
    for (n = 0; n < i; n++) d[n] = nom[n];
    d[n] = 0;
    return d + n;
}

void premiere_ligne(char *s) {     /* mes = la première ligne qui n'est pas vide de ce qu'a écrit un outil */
    int i;
    while (*s == '\n' || *s == ' ') s++;
    for (i = 0; s[i] && s[i] != '\n' && i < NMES; i++) mes[i] = s[i];
    mes[i] = 0;
}

int ligne_erreur(void) {           /* mes commence par NOM: puis un nombre : ce nombre ; sinon 0 */
    int n, i;
    n = strlen(nom);
    for (i = 0; i < n; i++) if (mes[i] != nom[i]) return 0;
    if (mes[n] != ':' || mes[n + 1] < '0' || mes[n + 1] > '9') return 0;
    return atoi(mes + n + 1);
}

int lance_outil(char *l, char *qui) {   /* le code de l'outil ; sa première ligne dans mes s'il y a une erreur */
    int r;
    r = outil(l, sortie, 800);
    sortie[799] = 0;
    if (r == -1 && !sortie[0]) { cat(cat(mes, qui), " introuvable"); return -1; }
    if (r) {
        premiere_ligne(sortie);
        if (!mes[0]) { cat(mes, qui); cat(mes + strlen(mes), " : erreur"); }
    }
    return r;
}

void compile(void) {
    char l[140], b[70], *p;
    int r, n;
    n = strlen(nom);
    if (n < 2 || nom[n - 2] != '.' || nom[n - 1] != 'C') { msg("F5 : seulement un fichier .C"); return; }
    if (!enregistre()) return;
    base(b);
    p = cat(l, "cc.imx -t 0xC000 -d 0xA000 -s IRX0.S ");
    cat(p, nom);
    tout = 1;
    if ((r = lance_outil(l, "CC.IMX"))) {
        n = ligne_erreur();
        if (n) va_ligne(n);
        return;
    }
    p = cat(l, "as.imx ");
    p = cat(p, b);
    p = cat(p, ".S ");
    p = cat(p, b);
    cat(p, ".IRX");
    if (lance_outil(l, "AS.IMX")) return;
    cat(cat(mes, b), ".IRX fait");
}

void lance(void) {                 /* F6 */
    char b[70];
    int r;
    cat(base(b), ".IRX");
    r = lancer(b);
    if (r < 0) cat(cat(mes, b), " : impossible"); else cat(cat(mes, b), " lanc\xE9");
}

/* ---- quitter ---- */
void quitte(void) {                /* Ctrl+Q, F10, FERMER */
    if (modif) { mode = M_QUIT; msg("Enregistrer ? o / n / \xC9chap"); }
    else quitter(0);
}

void reponse(int t) {              /* la réponse à « Enregistrer ? » */
    if (t == 'o' || t == 'O') {
        if (enregistre()) quitter(0);
        mode = M_NORM;             /* pas enregistré (carte pleine...) : il reste ouvert, l'arrêt demandé est annulé */
        marque(ARRET_ANNULE);
    } else if (t == 'n' || t == 'N') quitter(0);
    else if (t == T_ECHAP) { mode = M_NORM; mes[0] = 0; marque(ARRET_ANNULE); }
}

/* ---- le clavier ---- */
void ctrl(int t, int encore) {     /* Ctrl + t */
    if (t >= 'A' && t <= 'Z') t += 32;
    tout = 1;
    if (t == 's') enregistre();
    else if (t == 'q') quitte();
    else if (t == 'f') ouvre_invite(M_CHERCHE);
    else if (t == 'g') ouvre_invite(M_LIGNE);
    else if (t == 'k') { coupe(encore); suite = 1; }
    else if (t == 'c') copie_ligne();
    else if (t == 'v') colle_pp();
    else if (t == T_DEBUT) cy = cx = 0;
    else if (t == T_FIN) { cy = nl - 1; cx = longueur(cy); }
}

void simple(int t) {               /* une touche sans Ctrl */
    if (t == T_GAUCHE) gauche();
    else if (t == T_DROITE) droite();
    else if (t == T_HAUT) vertical(-1);
    else if (t == T_BAS) vertical(1);
    else if (t == T_DEBUT) cx = 0;
    else if (t == T_FIN) cx = longueur(cy);
    else if (t == T_PGHAUT) page(-1);
    else if (t == T_PGBAS) page(1);
    else if (t == T_ENTREE) entree();
    else if (t == T_ARRIERE) arriere();
    else if (t == T_SUPPR) suppr();
    else if (t == T_TAB) { insere(' '); insere(' '); insere(' '); insere(' '); }
    else if (t == K_F2) enregistre();
    else if (t == K_F10) quitte();
    else if (t == K_F3) { suivant(); tout = 1; }
    else if (t == K_F5) compile();
    else if (t == K_F6) lance();
    else if (t >= 32 && t < 256 && t != 127) insere(t);
}

void clavier(int t, int mods) {
    int k;
    if (mode == M_FIN) quitter(1);
    if (libre_vue) {               /* après la molette : la vue revient d'abord sur le curseur */
        libre_vue = 0;
        if (defile()) tout = 1;
    }
    k = suite;
    suite = 0;
    if (mode == M_QUIT) { reponse(t); return; }
    if (mode) { saisie(t); return; }
    mes[0] = 0;
    if (mods & 0x11) ctrl(t, k);
    else if (!(mods & 0x88)) simple(t);
}

void clic(int x, int y) {
    int c;
    if (mode || y >= YETAT) return;
    libre_vue = 0;                 /* le curseur vient dans la vue affichée : pas de saut */
    suite = 0;
    mes[0] = 0;
    cy = y0 + (y - YT) / 16;
    if (cy >= nl) cy = nl - 1;
    if (cy < y0) cy = y0;
    c = x0 + (x - XT) / 8;
    if (x < XT) c = x0;
    cx = longueur(cy);
    if (c < cx) cx = c;
}

void init_vide(void) {             /* un texte d'une ligne vide */
    nl = 1;
    tp[0] = tp[1] = 0;
    ecris(num[0], tp);
    lgy = -1;
}

int main(void) {
    struct evt e;
    char a[64], *p;
    int i, t, r;
    for (i = 0; i < 14; i++) bk[i] = banque(i);
    for (i = 0; i < NLMAX; i++) num[i] = i;
    a[0] = 0;
    lire_arguments(a, 64);
    for (p = a; *p == ' '; p++) ;
    for (i = 0; *p && *p != ' ' && i < 63; i++, p++) nom[i] = *p >= 'a' && *p <= 'z' ? *p - 32 : *p;
    nom[i] = 0;
    f = fenetre(nom[0] ? nom : "EDIT", LARGE, HAUT);
    if (f < 0) return 1;
    titre_fenetre();
    effacer(f, BLANC);
    if (bk[13] < 0) { msg("pas assez de banques"); mode = M_FIN; }
    else if (!nom[0]) { msg("il manque le nom du fichier"); mode = M_FIN; }
    else {
        init_vide();
        r = lit_fichier();
        if (r < 0) mode = M_FIN;
        else if (r > 0) msg("nouveau fichier");
        if (r || !nl) init_vide();
    }
    if (mode) init_vide();
    tout = 1;
    affiche();
    for (;;) {
        t = evenement(f, &e);
        ancien = cy - y0;
        if (t == FERMER) quitte();
        else if (t == TOUCHE) clavier(e.touche, e.mods);
        else if (t == APPUI && e.boutons == B_GAUCHE) clic(e.x, e.y);
        else if (t != MOLETTE || !molette(e.touche)) continue;
        affiche();
    }
}
