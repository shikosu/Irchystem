/* edit.c : EDIT.IRX, l'éditeur de texte d'Irchystem (rapport 08 §5). Lancé par « edit FICHIER ».

   Zone utile de 648 x 500, fond BLANC, texte NOIR en caractères de 8 x 16 : 80 colonnes x 30 lignes (le caractère (c, l) est en
   x = 4 + 8 c, y = 2 + 16 l), puis la ligne d'état (bande GRIS de y = 484 à 500). Curseur : pavé noir de 8 x 15, le caractère
   dessous en blanc. Une ligne de plus de 80 colonnes : tout le texte se décale de 40 colonnes quand le curseur sort à droite
   (ou revient quand il sort à gauche). Une tabulation du fichier occupe une case ; la touche Tab tape 4 espaces.

   Où est le texte (rapport 35 §1) : dans les banques en plus du programme, banque(0) à banque(12) : une ligne par case de 128
   mots, 64 cases par banque, donc 832 lignes. Une case est la suite d'octets « longueur, caractères 1 à 255 », deux par mot,
   le premier dans l'octet bas. La banque(13) est le journal des actions annulables. num[0 .. nl - 1] donne la case de chaque
   ligne, dans l'ordre, num[nl .. 831] les cases libres : insérer une ligne décale num[], aucune ligne n'est recopiée.
   La ligne en cours d'édition est dans lg[] (le cache de la ligne lgy), dépliée ; elle est réécrite à chaque changement.

   Règle d'irx.h : pas d'evenement() avec un fichier ouvert. Le fichier est lu en entier avant la boucle et écrit en entier d'un coup. */
#include "irx.h"
#include "banques.h"
#include "arret.h"
#include "plus.h"

enum {
    LC = 80, HL = 30,              /* colonnes et lignes visibles */
    LARGE = 648, HAUT = 500, XT = 4, YT = 2, YETAT = 484, DEC = 40,
    NLMAX = 832, LMAX = 255, NMES = 76, CASE = 0x3FF,
    JN = 8192, JH = 8, FRAPPE_MAX = 40,           /* journal : sa taille, l'en-tête d'un enregistrement ; caractères par action tapée */
    G_AUTRE = 0, G_FRAPPE, G_SUPPR, G_ARRIERE,     /* le genre d'une modification */
    O_RIEN = 0, O_FRAPPE, O_EFFACE,                /* l'action encore ouverte : la modification suivante peut s'y ajouter */
    S_MEM = 0, S_PRESSE, S_JOURNAL,                /* d'où vient le texte à insérer */
    M_NORM = 0, M_QUIT, M_CHERCHE, M_LIGNE, M_FIN,      /* ce que fait le clavier */
    DOUBLE = 400,                                   /* ms entre les deux clics d'un double clic */
    MAJ_G = 0x171, MAJ_D = 0x175,                   /* tenue() : les touches Maj (TOUCHES[7], rapport 01) */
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
int modif, mode, suite, tmod;
char nom[64];                      /* le fichier, en majuscules */
char mes[100];                /* le message de la ligne d'état */
char sais[44], chaine[44];         /* ce qu'on tape ; le dernier texte cherché */
char sortie[800];                  /* ce qu'écrit un outil (cc, as) */
/* le texte à insérer : sn caractères (10 = fin de ligne), lus par car_source() */
int sk, sn, srev, cdeb;
int *smem;
unsigned sdeb;                     /* S_JOURNAL : l'adresse du premier mot */
int tamp[128];                     /* un morceau du presse-papiers ou du journal */
int ajout[264];                    /* le texte d'une touche : un caractère, Entrée et son retrait, 4 espaces */
int queue[256];                    /* la fin de la ligne coupée par une modification */
int fy, fx;                        /* où finit le texte mesuré par fin_source() */
/* le journal (rapport 35 §2) : en anneau dans banque(13) ; jbas, jpos, jfin : la plus ancienne action, la fin de ce qui est fait, la
   fin de ce qu'on peut refaire (compteurs sur 16 bits, adresse = compteur & 8191). Un enregistrement : genre (1 : premier de son
   action, 2 : ancien texte à l'envers), numéro d'action, ligne, colonne, caractères d'avant, d'après, curseur d'avant (ligne,
   colonne), l'ancien texte, le nouveau (deux caractères par mot), sa longueur totale. */
unsigned jbas, jpos, jfin, jact, dr, ja;
int dh[JH];                        /* l'en-tête du dernier enregistrement écrit (en dr) */
int jw[64], jwk, jwn;              /* écriture d'un texte dans le journal */
int serie, base_id, enr_id;        /* numéros d'action : le dernier donné, celui d'avant la plus ancienne, celui de l'état enregistré */
int ouvert, nfr, chaine_act, perdu;
int py1, px1, py2, px2;            /* le passage que modifie() remplace */
int sel, ay, ax;                   /* 1 : une sélection est ouverte, de l'ancre (ay, ax) au curseur (vide s'ils se confondent) */
int sy1, sx1, sy2, sx2;            /* ses bornes, rendues par bornes() */
int vsel;                          /* 1 : l'écran montre une sélection */
int glisse, gmx, gmy, gtic;        /* 1 : on sélectionne à la souris ; la dernière place du pointeur */
int dms, dly, dlx;                 /* le dernier clic, pour le double clic */
int pp_ligne;                      /* 1 : j'ai copié des lignes entières sans sélection ; pp_n, pp_somme : le presse-papiers d'alors */
int pp_n, pp_somme;

int bornes(void);
void surligne(int r);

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
    do { t[k++] = '0' + (unsigned)n % 10; n = (unsigned)n / 10; } while (n);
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
    if (lgy != y) { lis(num[y] & CASE, lg); lgy = y; }
}

int longueur(int y) {
    int t[1], c;
    if (y == lgy) return lg[0];
    c = num[y] & CASE;
    lire_banque(bk[c >> 6], (c & 63) << 7, t, 1);
    return t[0] & 255;
}

void renverse(int i, int j) {      /* num[i .. j - 1] dans l'autre sens */
    int t;
    for (j--; i < j; i++, j--) { t = num[i]; num[i] = num[j]; num[j] = t; }
}

void tourne(int a, int m, int b) { /* num[m .. b - 1] passe devant num[a .. m - 1] : des lignes enlevées ou ajoutées d'un coup */
    renverse(a, m);
    renverse(m, b);
    renverse(a, b);
}

/* ---- le texte à insérer ---- */
void jlis(unsigned p, int *d, int n) {   /* n mots du journal à partir du compteur p */
    int a, k;
    a = p & (JN - 1);
    k = JN - a;
    if (n > k) { lire_banque(bk[13], 0, d + k, n - k); n = k; }
    lire_banque(bk[13], a, d, n);
}

void jecr(unsigned p, int *d, int n) {
    int a, k;
    a = p & (JN - 1);
    k = JN - a;
    if (n > k) { ecrire_banque(bk[13], 0, d + k, n - k); n = k; }
    ecrire_banque(bk[13], a, d, n);
}

void src_mem(int *p, int n) { sk = S_MEM; smem = p; sn = n; }
void src_presse(int n) { sk = S_PRESSE; sn = n; cdeb = -1; }
void src_journal(unsigned a, int n, int rev) { sk = S_JOURNAL; sdeb = a; sn = n; srev = rev; cdeb = -1; }

int car_source(int i) {            /* le caractère i du texte à insérer */
    int w;
    if (sk == S_MEM) return smem[i];
    if (sk == S_PRESSE) {
        if (cdeb < 0 || i < cdeb || i >= cdeb + 128) { cdeb = i & ~127; presse(PRESSE_LIT, cdeb, tamp, 128); }
        return tamp[i - cdeb] & 255;
    }
    if (srev) i = sn - 1 - i;
    w = i >> 1;
    if (cdeb < 0 || w < cdeb || w >= cdeb + 128) { cdeb = w & ~127; jlis(sdeb + cdeb, tamp, 128); }
    w = tamp[w - cdeb];
    return i & 1 ? (unsigned)w >> 8 : w & 255;
}

void fin_source(int y, int x) {    /* (fy, fx) : où finit le texte à insérer s'il commence en (y, x) */
    int i;
    for (i = 0; i < sn; i++)
        if (car_source(i) == 10) { y++; x = 0; } else x++;
    fy = y;
    fx = x;
}

/* ---- remplacer un passage : de (y1, x1) à (y2, x2), par le texte à insérer ---- */
int tient(void) {                  /* 0 ; 1 : une ligne de plus de 255 caractères ; 2 : plus de 832 lignes */
    int i, l, k;
    l = px1;
    k = 0;
    for (i = 0; i < sn; i++) {
        if (car_source(i) == 10) { k++; l = 0; }
        else if (++l > LMAX) return 1;
    }
    if (l + longueur(py2) - px2 > LMAX) return 1;
    return nl - (py2 - py1) + k > NLMAX ? 2 : 0;
}

void brut(int y1, int x1, int y2, int x2) {   /* le fait, sans le journal ; le curseur va à la fin du texte inséré */
    int i, k, t, y, c, n;
    n = nl;
    charge(y2);
    t = lg[0] - x2;
    for (i = 0; i < t; i++) queue[i] = lg[x2 + 1 + i];
    charge(y1);
    if (y2 > y1) { tourne(y1 + 1, y2 + 1, nl); nl -= y2 - y1; }
    k = 0;
    for (i = 0; i < sn; i++) if (car_source(i) == 10) k++;
    if (k) { tourne(y1 + 1, nl, nl + k); nl += k; }
    lg[0] = x1;
    y = y1;
    for (i = 0; i < sn; i++) {
        c = car_source(i);
        if (c == 10) { ecris(num[y] & CASE, lg); y++; lg[0] = 0; }
        else lg[++lg[0]] = c;
    }
    cy = y;
    cx = lg[0];
    sel = 0;
    for (i = 0; i < t; i++) lg[cx + 1 + i] = queue[i];
    lg[0] = cx + t;
    ecris(num[y] & CASE, lg);
    lgy = y;
    if (nl != n || y2 > y1 || k) tout = 1;
}

/* ---- le journal ---- */
int mots(int n) { return (unsigned)(n + 1) / 2; }

int taille(int *h) { return JH + 1 + mots(h[4]) + mots(h[5]); }

void ferme(void) { ouvert = O_RIEN; }   /* un déplacement, un enregistrement : la suite est une autre action */

int etat_id(void) {                /* le numéro de la dernière action faite */
    int l, id;
    if (jpos == jbas) return base_id;
    jlis(jpos - 1, &l, 1);
    jlis(jpos - l + 1, &id, 1);
    return id;
}

void oublie(void) {                /* l'action ne tient pas : le journal est vidé, et le dit */
    jbas = jfin = jpos;
    base_id = ++serie;
    perdu = 1;
    ouvert = O_RIEN;
    msg("trop gros pour \xEAtre annul\xE9");
}

int fais_place(int besoin) {            /* oublie les plus vieilles actions jusqu'à avoir besoin mots ; 0 s'il faudrait oublier celle-ci */
    int h[JH];
    int k;
    while ((unsigned)(jpos - jbas + besoin) > JN) {
        if (jbas == jact) return 0;
        jlis(jbas + 1, &base_id, 1);
        do {
            jlis(jbas, h, JH);
            jbas += taille(h);
            if (jbas == jpos) break;
            jlis(jbas, &k, 1);
        } while (!(k & 1));
    }
    return 1;
}

void jw_debut(unsigned a) { ja = a; jwk = jwn = 0; }

void jw_vide(void) { jecr(ja, jw, jwk); ja += jwk; jwk = 0; }

void jw_car(int c) {
    if (jwn++ & 1) { jw[jwk++] |= c << 8; if (jwk == 64) jw_vide(); }
    else jw[jwk] = c;
}

void jw_fin(void) {
    if (jwn & 1) jwk++;
    if (jwk) jw_vide();
}

unsigned compte(int y1, int x1, int y2, int x2) {   /* les caractères du passage, fins de ligne comprises ; 60 000 au plus */
    unsigned n;
    int y;
    if (y1 == y2) return x2 - x1;
    n = longueur(y1) - x1 + 1 + x2;
    for (y = y1 + 1; y < y2 && n < 60000; y++) n += longueur(y) + 1;
    return n < 60000 ? n : 60000;
}

void jw_passage(int y1, int x1, int y2, int x2) {   /* le texte du passage, dans le journal */
    int y, i, n;
    for (y = y1; y <= y2; y++) {
        charge(y);
        n = y == y2 ? x2 : lg[0];
        for (i = y == y1 ? x1 : 0; i < n; i++) jw_car(lg[i + 1]);
        if (y < y2) jw_car(10);
    }
}

void suite_car(int *n, int debut, int c) {   /* un caractère de plus au bout d'un texte du dernier enregistrement */
    int w;
    unsigned a;
    a = dr + JH + debut + (*n >> 1);
    if (*n & 1) { jlis(a, &w, 1); w |= c << 8; } else w = c;
    jecr(a, &w, 1);
    (*n)++;
}

void suite_fin(void) {             /* récrit l'en-tête et la longueur du dernier enregistrement, allongé */
    int l;
    l = taille(dh);
    jecr(dr, dh, JH);
    jecr(dr + l - 1, &l, 1);
    jpos = jfin = dr + l;
}

/* note la modification qui va être faite (le texte à insérer est prêt) */
void note(int y1, int x1, int y2, int x2, int genre) {
    int classe, cont, l, i;
    unsigned avant;
    jfin = jpos;                   /* ce qu'on pouvait refaire est perdu */
    classe = genre == G_FRAPPE ? O_FRAPPE : genre == G_AUTRE ? O_RIEN : O_EFFACE;
    cont = chaine_act || (classe && classe == ouvert && (classe != O_FRAPPE || nfr + sn <= FRAPPE_MAX));
    ouvert = classe;
    if (!cont) { jact = jpos; serie++; perdu = 0; nfr = 0; }
    if (genre == G_FRAPPE) nfr += sn;
    if (perdu) return;
    avant = compte(y1, x1, y2, x2);
    if (cont && genre == G_FRAPPE && !avant && !chaine_act) {        /* la frappe continue : le nouveau texte s'allonge */
        if (!fais_place(sn / 2 + 1)) { oublie(); return; }
        for (i = 0; i < sn; i++) suite_car(&dh[5], mots(dh[4]), car_source(i));
        suite_fin();
        return;
    }
    if (cont && classe == O_EFFACE && !chaine_act
            && (genre == G_ARRIERE ? (dh[0] & 2) && y2 == dh[2] && x2 == dh[3] : !(dh[0] & 2) && y1 == dh[2] && x1 == dh[3])) {
        if (!fais_place(1)) { oublie(); return; }
        dh[2] = y1;
        dh[3] = x1;
        charge(y1);
        suite_car(&dh[4], 0, x1 < lg[0] ? lg[x1 + 1] : 10);
        suite_fin();
        return;
    }
    l = JH + 1 + mots(avant) + mots(sn);
    if (avant > 16000 || l > JN || !fais_place(l)) { oublie(); return; }
    dr = jpos;
    dh[0] = (cont ? 0 : 1) | (genre == G_ARRIERE ? 2 : 0);
    dh[1] = serie;
    dh[2] = y1;
    dh[3] = x1;
    dh[4] = avant;
    dh[5] = sn;
    dh[6] = cy;
    dh[7] = cx;
    jw_debut(dr + JH);
    jw_passage(y1, x1, y2, x2);
    jw_fin();
    jw_debut(dr + JH + mots(avant));
    for (i = 0; i < sn; i++) jw_car(car_source(i));
    jw_fin();
    suite_fin();
}

void maj_modif(void) { modif = etat_id() != enr_id; }

/* le passage (py1, px1) - (py2, px2) devient le texte à insérer ; 0 si c'est refusé (message écrit) */
int modifie(int genre) {
    int r;
    r = tient();
    if (r) {
        msg(r == 2 ? "plein (832 lignes)" : genre == G_FRAPPE ? "ligne pleine (255 caract\xE8res)" : "ligne trop longue");
        return 0;
    }
    note(py1, px1, py2, px2, genre);
    brut(py1, px1, py2, px2);
    maj_modif();
    return 1;
}

void annule(void) {                /* Ctrl+Z */
    int h[JH];
    int l;
    ferme();
    if (jpos == jbas) { msg("rien \xE0 annuler"); return; }
    do {
        jlis(jpos - 1, &l, 1);
        jpos -= l;
        jlis(jpos, h, JH);
        src_journal(jpos + JH + mots(h[4]), h[5], 0);
        fin_source(h[2], h[3]);
        src_journal(jpos + JH, h[4], h[0] & 2);
        brut(h[2], h[3], fy, fx);
    } while (!(h[0] & 1));
    cy = h[6];
    cx = h[7];
    maj_modif();
    tout = 1;
}

void refait(void) {                /* Ctrl+Y */
    int h[JH];
    int k;
    ferme();
    if (jpos == jfin) { msg("rien \xE0 refaire"); return; }
    do {
        jlis(jpos, h, JH);
        src_journal(jpos + JH, h[4], h[0] & 2);
        fin_source(h[2], h[3]);
        src_journal(jpos + JH + mots(h[4]), h[5], 0);
        brut(h[2], h[3], fy, fx);
        jpos += taille(h);
        if (jpos == jfin) break;
        jlis(jpos, &k, 1);
    } while (!(k & 1));
    maj_modif();
    tout = 1;
}

/* ---- le dessin ---- */
void trame(int y) {                /* rb = les 80 colonnes visibles de la ligne y */
    int i, n, c;
    for (i = 0; i < LC; i++) rb[i] = ' ';
    rb[LC] = 0;
    if (y >= nl) return;
    if (y != lgy) lis(num[y] & CASE, tp);
    n = (y == lgy ? lg[0] : tp[0]) - x0;
    if (n > LC) n = LC;
    for (i = 0; i < n; i++) {
        c = y == lgy ? lg[x0 + 1 + i] : tp[x0 + 1 + i];
        rb[i] = c < 32 ? ' ' : c;
    }
}

void surligne(int r) {             /* les colonnes choisies de la rangée r, en blanc sur BLEU ; une fin de ligne prise : une case de plus */
    int a, b, c;
    a = y0 + r == sy1 ? sx1 : 0;
    b = y0 + r == sy2 ? sx2 : longueur(y0 + r) + 1;
    a -= x0;
    b -= x0;
    if (a < 0) a = 0;
    if (b > LC) b = LC;
    if (a >= b) return;
    c = rb[b];
    rb[b] = 0;
    texte(f, XT + 8 * a, YT + 16 * r, rb + a, BLANC, BLEU);
    rb[b] = c;
}

void rangee(int r) {               /* dessine la rangée r (0 à 29) ; le curseur si c'est la sienne */
    int x, y;
    char s[2];
    trame(y0 + r);
    y = YT + 16 * r;
    texte(f, XT, y, rb, NOIR, BLANC);
    if (vsel && y0 + r >= sy1 && y0 + r <= sy2) surligne(r);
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
        p = catn(p, cx + 1);
        if (bornes()) {
            p = cat(p, "  ");
            p = catn(p, compte(sy1, sx1, sy2, sx2));
            cat(p, " choisis");
        }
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
    int r, a, b, choix;
    if (!libre_vue && defile()) tout = 1;
    choix = bornes();
    if (!choix && vsel) tout = 1;
    vsel = choix;
    if (tout) for (r = 0; r < HL; r++) rangee(r);
    else {
        a = ancien;
        b = cy - y0;
        if (a > b) { a = b; b = ancien; }
        for (r = 0; r < HL; r++)   /* avec une sélection, tout ce que le curseur a traversé */
            if (r == a || r == b || (choix && r > a && r < b)) rangee(r);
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

/* ---- la sélection ---- */
int bornes(void) {                 /* 1 s'il y a des caractères choisis : de (sy1, sx1) à (sy2, sx2) */
    if (!sel || (ay == cy && ax == cx)) return 0;
    if (ay < cy || (ay == cy && ax < cx)) { sy1 = ay; sx1 = ax; sy2 = cy; sx2 = cx; }
    else { sy1 = cy; sx1 = cx; sy2 = ay; sx2 = ax; }
    return 1;
}

void passage(int y1, int x1, int y2, int x2) { py1 = y1; px1 = x1; py2 = y2; px2 = x2; }

void passage_choisi(void) {        /* la sélection, sinon le curseur */
    if (bornes()) passage(sy1, sx1, sy2, sx2);
    else passage(cy, cx, cy, cx);
}

int efface_choix(void) {           /* la sélection effacée ; 0 s'il n'y en a pas */
    if (!bornes()) return 0;
    ferme();
    passage_choisi();
    src_mem(ajout, 0);
    modifie(G_AUTRE);
    return 1;
}

void etend(int maj) {              /* avant un déplacement : Maj étend la sélection, sinon elle est abandonnée */
    if (!maj) sel = 0;
    else if (!sel) { sel = 1; ay = cy; ax = cx; }
}

void tout_choisir(void) {
    sel = 1;
    ay = ax = 0;
    cy = nl - 1;
    cx = longueur(cy);
}

/* Tab et Maj+Tab sur des lignes choisies : 4 espaces de plus ou de moins, en une action */
int retrait_de(int y) {            /* ce que Maj+Tab enlève à la ligne y : une tabulation, ou jusqu'à 4 espaces */
    int k;
    charge(y);
    if (lg[0] && lg[1] == 9) return 1;
    for (k = 0; k < 4 && k < lg[0] && lg[k + 1] == ' '; k++) ;
    return k;
}

void decale(int maj) {
    int y, y1, y2, k, a0, c0, ya, yc, da, dc, debut;
    bornes();
    y1 = sy1;
    y2 = sx2 ? sy2 : sy2 - 1;      /* la ligne où la sélection finit en colonne 0 n'est pas prise */
    if (!maj) for (y = y1; y <= y2; y++) if (longueur(y) + 4 > LMAX) { msg("ligne trop longue"); return; }
    ya = ay; a0 = ax; yc = cy; c0 = cx;
    da = dc = 0;
    debut = 1;
    ferme();
    for (y = y1; y <= y2; y++) {
        k = maj ? retrait_de(y) : 0;
        if (maj && !k) continue;
        passage(y, 0, y, k);
        ajout[0] = ajout[1] = ajout[2] = ajout[3] = ' ';
        src_mem(ajout, maj ? 0 : 4);
        if (debut) { cy = yc; cx = c0; }   /* le curseur d'avant l'action */
        modifie(G_AUTRE);
        chaine_act = 1;
        debut = 0;
        if (y == ya) da = maj ? -k : 4;
        if (y == yc) dc = maj ? -k : 4;
    }
    chaine_act = 0;
    sel = 1;
    ay = ya;
    ax = a0 ? a0 + da : 0;
    cy = yc;
    cx = c0 ? c0 + dc : 0;
    if (ax < 0) ax = 0;
    if (cx < 0) cx = 0;
    tout = 1;
}

/* ---- les touches qui modifient ---- */
void frappe(int *t, int n) {       /* des caractères tapés (à la place de la sélection) */
    passage_choisi();
    src_mem(t, n);
    modifie(G_FRAPPE);
}

void insere(int c) { ajout[0] = c; frappe(ajout, 1); }

void efface_un(int y1, int x1, int y2, int x2, int genre) {
    passage(y1, x1, y2, x2);
    src_mem(ajout, 0);
    modifie(genre);
}

void arriere(void) {
    if (efface_choix()) return;
    if (cx) efface_un(cy, cx - 1, cy, cx, G_ARRIERE);
    else if (cy) efface_un(cy - 1, longueur(cy - 1), cy, 0, G_ARRIERE);
}

void suppr(void) {
    if (efface_choix()) return;
    if (cx < longueur(cy)) efface_un(cy, cx, cy, cx + 1, G_SUPPR);
    else if (cy < nl - 1) efface_un(cy, cx, cy + 1, 0, G_SUPPR);
}

void entree(void) {                /* coupe la ligne au curseur, avec le retrait de la ligne */
    int n;
    passage_choisi();
    charge(py1);
    ajout[0] = 10;
    for (n = 0; n < px1 && (lg[n + 1] == ' ' || lg[n + 1] == 9); n++) ajout[n + 1] = lg[n + 1];
    src_mem(ajout, n + 1);
    modifie(G_AUTRE);
}

/* ---- le presse-papiers du système ---- */
int pp_taille(void) { return presse(PRESSE_NB, 0, tamp, 0); }

int pp_calcul(void) {              /* une somme du presse-papiers : a-t-il changé ? */
    int i, k, n, s, pos;
    n = pp_taille();
    s = 0;
    for (pos = 0; pos < n; pos += k) {
        k = presse(PRESSE_LIT, pos, tamp, 128);
        if (k <= 0) break;
        for (i = 0; i < k; i++) s = s * 31 + tamp[i];
    }
    return s;
}

void pp_note(int ligne) {
    pp_ligne = ligne;
    pp_n = pp_taille();
    pp_somme = pp_calcul();
}

/* ajoute au presse-papiers le passage (y1, x1) - (y2, x2) et, si fin, une fin de ligne ; 0 s'il n'y tient pas (rien n'est fait) */
int pp_ajoute(int y1, int x1, int y2, int x2, int fin, int vide) {
    int y, i, n, k;
    if (compte(y1, x1, y2, x2) + fin > PRESSE_MAX - (vide ? 0 : pp_taille())) { msg("trop long pour le presse-papiers"); return 0; }
    if (vide) presse(PRESSE_VIDE, 0, tamp, 0);
    k = 0;
    for (y = y1; y <= y2; y++) {
        charge(y);
        n = y == y2 ? x2 : lg[0];
        for (i = y == y1 ? x1 : 0; i < n + (y < y2 || fin); i++) {
            tp[k++] = i < n ? lg[i + 1] : 10;
            if (k == 256) { presse(PRESSE_AJOUTE, 0, tp, k); k = 0; }
        }
    }
    if (k) presse(PRESSE_AJOUTE, 0, tp, k);
    return 1;
}

void copier(void) {                /* Ctrl+C : la sélection, sinon la ligne du curseur avec sa fin */
    if (bornes()) {
        if (pp_ajoute(sy1, sx1, sy2, sx2, 0, 1)) { pp_note(0); msg("copi\xE9"); }
    } else if (pp_ajoute(cy, 0, cy, longueur(cy), 1, 1)) { pp_note(1); msg("ligne copi\xE9e"); }
}

void enleve_ligne(void) {          /* la ligne du curseur, avec sa fin */
    if (cy < nl - 1) efface_un(cy, 0, cy + 1, 0, G_AUTRE);
    else if (cy) efface_un(cy - 1, longueur(cy - 1), cy, longueur(cy), G_AUTRE);
    else efface_un(0, 0, 0, longueur(0), G_AUTRE);
    cx = 0;
}

void coupe(int encore) {           /* Ctrl+K ; encore : la touche d'avant était Ctrl+K aussi, la ligne s'ajoute */
    sel = 0;
    if (encore && (!pp_ligne || pp_taille() != pp_n)) encore = 0;
    if (pp_ajoute(cy, 0, cy, longueur(cy), 1, !encore)) { pp_note(1); enleve_ligne(); }
}

void coupe_choix(void) {           /* Ctrl+X */
    if (!bornes()) { coupe(0); return; }
    if (pp_ajoute(sy1, sx1, sy2, sx2, 0, 1)) { pp_note(0); efface_choix(); }
}

/* Ctrl+V : au curseur, à la place de la sélection. Des lignes entières copiées ici sans sélection, et le presse-papiers inchangé
   depuis : au-dessus de la ligne du curseur, qui descend avec lui. */
void colle_pp(void) {
    int n, x, y, k;
    n = pp_taille();
    if (!n) { msg("presse-papiers vide"); return; }
    if (bornes() || !pp_ligne || n != pp_n || pp_calcul() != pp_somme) {
        passage_choisi();
        src_presse(n);
        modifie(G_AUTRE);
        return;
    }
    x = cx;
    y = cy;
    passage(y, 0, y, 0);
    src_presse(n);
    if (modifie(G_AUTRE)) {        /* le curseur reste sur sa ligne, descendue */
        k = longueur(cy);
        cx = x < k ? x : k;
    }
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
    enr_id = etat_id();
    ferme();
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
void ctrl(int t, int encore, int maj) {   /* Ctrl + t */
    if (t >= 'A' && t <= 'Z') t += 32;
    tout = 1;
    if (t == T_DEBUT || t == T_FIN) etend(maj);
    else if (t == 'z' || t == 'y') sel = 0;
    if (t == 's') enregistre();
    else if (t == 'q') quitte();
    else if (t == 'f') ouvre_invite(M_CHERCHE);
    else if (t == 'g') ouvre_invite(M_LIGNE);
    else if (t == 'a') tout_choisir();
    else if (t == 'k') { coupe(encore); suite = 1; }
    else if (t == 'x') coupe_choix();
    else if (t == 'c') copier();
    else if (t == 'v') colle_pp();
    else if (t == 'z') { if (maj) refait(); else annule(); }
    else if (t == 'y') refait();
    else if (t == T_DEBUT) cy = cx = 0;
    else if (t == T_FIN) { cy = nl - 1; cx = longueur(cy); }
}

void simple(int t, int maj) {      /* une touche sans Ctrl */
    if (t == 0x12B) t = T_TAB;     /* Maj+Tab, Maj+Entrée, Maj+Retour arrière : le moniteur n'a pas de caractère pour eux */
    if (t == 0x128) t = T_ENTREE;
    if (t == 0x12A) t = T_ARRIERE;
    if (t >= T_DEBUT && t <= T_HAUT && t != T_SUPPR) {
        if (!maj && (t == T_GAUCHE || t == T_DROITE) && bornes()) {   /* la sélection : au début, ou à la fin */
            cy = t == T_GAUCHE ? sy1 : sy2;
            cx = t == T_GAUCHE ? sx1 : sx2;
            sel = 0;
            return;
        }
        etend(maj);
    }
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
    else if (t == T_TAB && bornes()) decale(maj);
    else if (t == T_TAB) { ajout[0] = ajout[1] = ajout[2] = ajout[3] = ' '; frappe(ajout, 4); }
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
    if (mods & 0x99 || !(t >= 32 && t < 256 && t != 127 || t == T_TAB || t == T_ARRIERE || t == T_SUPPR || t == 0x12A || t == 0x12B)) ferme();   /* d'affilée : seuls la frappe et l'effacement */
    if (mods & 0x11) ctrl(t, k, mods & 0x22);
    else if (!(mods & 0x88)) simple(t, mods & 0x22);
}

int lettre(int c) {                /* un caractère de mot, pour le double clic */
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || (c >= 192 && c != 215 && c != 247);
}

int choisit_mot(void) {            /* le mot sous le curseur ; 0 s'il n'y en a pas */
    int a, b;
    charge(cy);
    for (a = cx; a > 0 && lettre(lg[a]); a--) ;
    for (b = cx; b < lg[0] && lettre(lg[b + 1]); b++) ;
    if (a == b) return 0;
    sel = 1;
    ay = cy;
    ax = a;
    cx = b;
    return 1;
}

void vise(int x, int y) {          /* le curseur sous le point (x, y) de la fenêtre, dans la vue */
    int c, n;
    cy = y < YT ? y0 : y0 + (y - YT) / 16;
    if (cy >= y0 + HL) cy = y0 + HL - 1;
    if (cy >= nl) cy = nl - 1;
    if (cy < 0) cy = 0;
    c = x < XT ? x0 : x0 + (x - XT) / 8;
    n = longueur(cy);
    cx = c < n ? c : n;
}

void clic(int x, int y) {          /* bouton gauche enfoncé : place le curseur ; Maj : étend ; deux fois : le mot */
    int maj, t;
    if (mode || y >= YETAT) return;
    libre_vue = 0;                 /* le curseur vient dans la vue affichée : pas de saut */
    suite = 0;
    mes[0] = 0;
    ferme();
    maj = tenue(MAJ_G) || tenue(MAJ_D);
    if (maj && !sel) { sel = 1; ay = cy; ax = cx; }
    vise(x, y);
    t = ms();
    if (!maj && dly == cy && dlx == cx && (unsigned)(t - dms) < DOUBLE && choisit_mot()) dly = -1;
    else {
        if (!maj) { sel = 1; ay = cy; ax = cx; }
        dly = cy;
        dlx = cx;
        dms = t;
        glisse = 1;
        gmx = x;
        gmy = y;
    }
    tout = 1;
}

void fin_glisse(void) {
    glisse = 0;
    images(f, 0);
}

void tire(int x, int y) {          /* le pointeur bouge, bouton tenu ; au-dessus ou au-dessous du texte, IMAGE fait défiler */
    gmx = x;
    gmy = y;
    images(f, y < YT || y >= YETAT);
    vise(x, y);
}

int defile_glisse(void) {          /* une image sur deux ; 1 si la vue a bougé */
    int n;
    if (++gtic & 1) return 0;
    if (gmy < YT) { if (!y0) return 0; y0--; }
    else if (gmy >= YETAT) { if (y0 + HL >= nl) return 0; y0++; }
    else return 0;
    vise(gmx, gmy);
    tout = 1;
    return 1;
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
    if (version() < 0x0F01) { msg("il faut Irchystem 0x0F01 ou plus"); mode = M_FIN; }
    else if (bk[13] < 0) { msg("pas assez de banques"); mode = M_FIN; }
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
        else if (t == BOUGE && glisse) {
            if (e.boutons & B_GAUCHE) tire(e.x, e.y); else { fin_glisse(); continue; }
        } else if (t == LACHE && glisse && e.boutons == B_GAUCHE) { fin_glisse(); continue; }
        else if (t == IMAGE && glisse) { if (!defile_glisse()) continue; }
        else if (t != MOLETTE || !molette(e.touche)) continue;
        affiche();
    }
}
