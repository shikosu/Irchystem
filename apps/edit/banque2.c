/* banque2.c : la deuxième banque de code de l'éditeur (rapport 16) : les questions de la ligne d'état (chercher, remplacer, aller à la
   ligne, quitter), le fichier, compiler et lancer, le retrait des lignes choisies.
   Elle n'a AUCUNE variable à elle : toutes sont dans la banque 1 (vars.h). Ses chaînes sont dans son code : ne jamais les donner à une
   fonction de la banque 1. */
#define LIBC                       /* pas libc.h : ses variables sont celles de la banque 1 ; strlen et strcpy : libc.s */
#define NULL 0
int strlen(char *s);
char *strcpy(char *d, char *s);
int strcmp(char *a, char *b);
void *memcpy(void *d, void *s, int n);
int apific(int op, int *adr, int mode, int n);
enum { TLIRE = 256 };
extern int nbfic, tlire[TLIRE];
#include "irx.h"
#include "arret.h"
#include "saisie.h"
#define G extern
#include "edit/vars.h"
#include "edit/appels.h"
#include "edit/commun.c"

/* ---- les couleurs ---- */
int lettre_c(int c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }

int chiffre(int c) { return c >= '0' && c <= '9'; }

int mot_du_c(int *s, int n) {      /* les n caractères de s forment-ils un mot du langage ? */
    char *m;
    int i;
    if (n < 2 || n > 8 || s[0] < 'a' || s[0] > 'w') return 0;
    m = " auto break case char const continue default do double else enum extern float for goto if int long register return short"
        " signed sizeof static struct switch typedef union unsigned void volatile while ";
    for (; *m; m++) {
        if (*m != ' ' || m[1] != s[0]) continue;
        for (i = 1; i < n && m[i + 1] == s[i]; i++) ;
        if (i == n && m[n + 1] == ' ') return 1;
    }
    return 0;
}

/* La ligne s (s[0] = longueur) lue depuis un commentaire (com = 1) ou non : teinte[] reçoit la couleur de chaque caractère ; rend 1 si
   la ligne finit dans un commentaire. voir = 0 : seule la fin compte, les mots du langage ne sont pas cherchés. */
int colorie(int *s, int com, int voir) {
    int i, j, n, c, k, debut;
    n = s[0];
    s++;                           /* s[0 .. n - 1] : les caractères */
    debut = 1;                     /* rien que des blancs avant : un « # » ouvre une directive */
    for (i = 0; i < n; i = j) {
        c = s[i];
        j = i + 1;
        k = C_NOIR;
        if (com) {
            k = C_COM;
            if (c == '*' && j < n && s[j] == '/') { j++; com = 0; }
        } else if (typ == 2 && c == ';') { k = C_COM; j = n; }
        else if (c == '"' || c == '\'') {
            k = C_CHAINE;
            while (j < n && s[j] != c) j += s[j] == '\\' ? 2 : 1;
            if (j < n) j++;
            if (j > n) j = n;
        } else if (typ == 2) ;
        else if (c == '/' && j < n && s[j] == '*') { k = C_COM; j++; com = 1; }
        else if (c == '/' && j < n && s[j] == '/') { k = C_COM; j = n; }
        else if (c == '#' && debut) {
            k = C_DIRECTIVE;
            while (j < n && (s[j] == ' ' || s[j] == 9)) j++;
            while (j < n && lettre_c(s[j])) j++;
        } else if (chiffre(c)) {
            k = C_NOMBRE;
            while (j < n && (lettre_c(s[j]) || chiffre(s[j]) || s[j] == '.')) j++;
        } else if (lettre_c(c)) {
            while (j < n && (lettre_c(s[j]) || chiffre(s[j]))) j++;
            if (voir && mot_du_c(s + i, j - i)) k = C_MOT;
        }
        if (c != ' ' && c != 9) debut = 0;
        for (c = i; c < j; c++) teinte[c] = k;
    }
    return com;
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

void trouve(int sens) {            /* chaine après le curseur (sens 1) ou avant lui (-1), en faisant le tour du fichier */
    int k, y, p, q;
    if (!chaine[0]) { msg("rien \xE0 chercher"); return; }
    for (k = 0; k <= nl; k++) {
        y = sens > 0 ? (cy + k) % nl : (cy + nl - k % nl) % nl;
        charge(y);
        if (sens > 0) p = k == 0 ? dans(cx + 1, LMAX) : k == nl ? dans(0, cx) : dans(0, LMAX);
        else {                     /* la dernière place avant le curseur ; au retour, la dernière à partir de lui */
            p = -1;
            for (q = dans(k == nl ? cx : 0, k == 0 ? cx - 1 : LMAX); q >= 0; q = dans(q + 1, k == 0 ? cx - 1 : LMAX)) p = q;
        }
        if (p >= 0) {
            cy = y;
            cx = p;
            sel = 0;
            return;
        }
    }
    msg("pas trouv\xE9");
}

void ouvre_invite(int m) {         /* une question dans la ligne d'état ; la sélection d'une seule ligne est proposée */
    int n, i;
    mode = m;
    sais[0] = 0;
    curs = 99;
    if ((m == M_CHERCHE || m == M_REMPL) && bornes() && sy1 == sy2) {
        charge(sy1);
        n = sx2 - sx1;
        if (n > 40) n = 40;
        for (i = 0; i < n; i++) sais[i] = lg[sx1 + 1 + i];
        sais[n] = 0;
    }
}

void suivant(int sens) {           /* F3, Maj+F3 */
    if (chaine[0]) trouve(sens); else ouvre_invite(M_CHERCHE);
}

/* ---- remplacer : de (ry, rx) jusqu'à la fin, puis du début jusqu'au point de départ (oy, ox) ---- */
int cherche(void) {                /* la suivante à remplacer : le curseur dessus, et elle est choisie ; 0 : il n'y en a plus */
    int p, n;
    n = strlen(chaine);
    for (;;) {
        charge(ry);
        p = dans(rx, tour && ry == oy ? ox - n : LMAX);
        if (p >= 0) {
            cy = ry;
            cx = p;
            sel = 1;
            ay = ry;
            ax = p + n;
            return 1;
        }
        if (tour && ry == oy) return 0;
        rx = 0;
        if (++ry >= nl) { ry = 0; tour = 1; }
    }
}

int remplace_un(void) {            /* l'occurrence sous le curseur ; 0 si la ligne serait trop longue (message écrit) */
    int n, m;
    n = strlen(chaine);
    m = strlen(par);
    py1 = py2 = cy;
    px1 = cx;
    px2 = cx + n;
    sk = S_MEM;
    smem = par;
    sn = m;
    if (!modifie(G_AUTRE)) return 0;
    nremp++;
    if (tour && cy == oy) ox += m - n;
    rx = cx;                       /* après le texte mis : qu'il contienne le texte cherché ne boucle pas */
    return 1;
}

void fin_remplace(void) {
    char b[NMES + 24], *p;
    mode = M_NORM;
    sel = 0;
    p = catn(b, nremp);
    p = cat(p, " remplac\xE9s");
    if (mes[0]) { p = cat(p, " ; "); cat(p, mes); }      /* « ligne trop longue », « trop gros pour être annulé » */
    msg(b);
}

void demande(void) { msg("remplacer ? o / n / t / \xC9chap"); }

void choix_remplace(int t) {       /* la réponse sur une occurrence */
    if (t == 'o' || t == 'O') {
        if (!remplace_un() || !cherche()) fin_remplace(); else if (!mes[0]) demande();
    } else if (t == 'n' || t == 'N') {
        rx = cx + strlen(chaine);
        if (cherche()) demande(); else fin_remplace();
    } else if (t == 't' || t == 'T') {
        while (remplace_un()) {
            chaine_act = 1;        /* tout le reste : une seule action */
            if (!cherche()) break;
        }
        chaine_act = 0;
        fin_remplace();
    } else if (t == T_ECHAP) fin_remplace();
    else demande();
}

/* ---- une touche pendant une question ---- */
void saisie(int t) {
    int n, m;
    if (mode == M_OUI) { choix_remplace(t); return; }
    n = strlen(sais);
    if (t == T_ECHAP) mode = M_NORM;
    else if (t == T_ENTREE) {
        m = mode;
        mode = M_NORM;
        if (m == M_LIGNE) {
            if (sais[0]) { sel = 0; va_ligne(atoi(sais)); }
        } else if (m == M_CHERCHE) {
            if (sais[0]) strcpy(chaine, sais);
            trouve(1);
        } else if (m == M_REMPL) {
            if (sais[0]) strcpy(chaine, sais);
            if (chaine[0]) { mode = M_PAR; sais[0] = 0; curs = 0; }
            else msg("rien \xE0 chercher");
        } else {
            strcpy(par, sais);
            if (bornes()) { ry = sy1; rx = sx1; }
            else { ry = cy; rx = cx; }
            oy = ry;
            ox = rx;
            tour = nremp = 0;
            if (cherche()) { mode = M_OUI; demande(); }
            else msg("pas trouv\xE9");
        }
    } else {
        if (curs > n) curs = n;
        if (!saisie_touche(sais, &curs, t) && t >= 32 && t < 256 && t != 127 && n < (mode == M_LIGNE ? 6 : 40)
            && (mode != M_LIGNE || (t >= '0' && t <= '9'))) saisie_met(sais, &curs, t);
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
    raz_fichier();
    r = fichier_op(2, nom, 0);
    if (r) {
        msg(r == -7 ? "erreur : carte pleine" : r == -6 ? "erreur : nom invalide" : r == -9 ? "erreur : occup\xE9" : "erreur : carte SD");
        return 0;
    }
    for (y = 0; y < nl; y++) {
        lis(num[y] & CASE, tp);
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

/* ---- compiler (F5), l'erreur suivante (F4), lancer (F6), déboguer (Maj+F6, rapport 38) ---- */
char *base(char *d) {              /* le nom sans son extension, dans d ; rend la fin de d */
    int n, i;
    n = strlen(nom);
    for (i = n; i > 0 && nom[i] != '.' && nom[i] != '/'; i--) ;
    if (nom[i] != '.') i = n;
    for (n = 0; n < i; n++) d[n] = nom[n];
    d[n] = 0;
    return d + n;
}

void montre_ligne(int k) {         /* mes = la ligne de sortie[] qui commence en k */
    int i;
    for (i = 0; sortie[k + i] && sortie[k + i] != '\n' && i < NMES; i++) mes[i] = sortie[k + i];
    mes[i] = 0;
}

int ligne_erreur(int k) {          /* sortie[k...] commence par NOM: puis un nombre : ce nombre ; sinon 0 */
    int i, n;
    for (i = 0; nom[i]; i++) if (sortie[k + i] != nom[i]) return 0;
    if (sortie[k + i] != ':') return 0;
    n = 0;
    for (i++; sortie[k + i] >= '0' && sortie[k + i] <= '9'; i++) n = n * 10 + sortie[k + i] - '0';
    return n;
}

int ligne_suivante(int k) {        /* le début de la ligne de sortie[] après celle de k ; -1 : c'était la dernière */
    while (sortie[k] && sortie[k] != '\n') k++;
    while (sortie[k] == '\n' || sortie[k] == ' ') k++;
    return sortie[k] ? k : -1;
}

void erreur_suivante(void) {       /* F4 : après la dernière, on reprend à la première */
    int k, essai, n;
    if (errpos < 0) { msg("pas d'erreur"); return; }
    k = errpos;
    for (essai = 0; essai < 2; essai++) {
        for (k = essai ? 0 : ligne_suivante(k); k >= 0; k = ligne_suivante(k)) {
            n = ligne_erreur(k);
            if (n) {
                errpos = k;
                sel = 0;
                va_ligne(n);
                montre_ligne(k);
                return;
            }
        }
    }
}

int lance_outil(char *l, char *qui) {   /* le code de l'outil ; sa première ligne dans mes s'il y a une erreur */
    int r, k;
    r = outil(l, sortie, 800);
    sortie[799] = 0;
    if (r == -1 && !sortie[0]) { cat(cat(mes, qui), " introuvable"); return -1; }
    if (r) {
        for (k = 0; sortie[k] == '\n' || sortie[k] == ' '; k++) ;
        montre_ligne(k);
        if (!mes[0]) { cat(cat(mes, qui), " : erreur"); }
    }
    return r;
}

int fabrique(int deb) {            /* deb = 1 : pour le débogueur, par ccg et asg ; rend 1 si tout est fait */
    char l[140], b[70], *p;
    int r, n, k;
    n = strlen(nom);
    if (n < 2 || nom[n - 2] != '.' || nom[n - 1] != 'C') { msg(deb ? "Maj+F6 : seulement un fichier .C" : "F5 : seulement un fichier .C"); return 0; }
    if (!enregistre()) return 0;
    errpos = -1;
    base(b);
    p = cat(cat(l, deb ? "ccg" : "cc"), ".imx -t 0xC000 -d 0xA000 -s IRX0.S ");
    cat(p, nom);
    tout = 1;
    if ((r = lance_outil(l, deb ? "CCG.IMX" : "CC.IMX"))) {
        for (k = 0; sortie[k] == '\n' || sortie[k] == ' '; k++) ;
        n = ligne_erreur(k);
        if (n) { errpos = k; sel = 0; va_ligne(n); }
        return 0;
    }
    p = cat(cat(l, deb ? "asg" : "as"), ".imx ");
    p = cat(p, b);
    p = cat(p, ".S ");
    p = cat(p, b);
    cat(p, ".IRX");
    if (lance_outil(l, deb ? "ASG.IMX" : "AS.IMX")) return 0;
    cat(cat(mes, b), ".IRX fait");
    return 1;
}
void compile(void) { fabrique(0); }

void lance(int deb) {              /* F6 ; deb : Maj+F6 */
    char b[70];
    int r;
    if (deb && !fabrique(1)) return;
    cat(base(b), deb ? "" : ".IRX");
    r = deb ? lancer_avec("DEBUG.IRX", b, 0) : lancer(b);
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

/* ---- Tab et Maj+Tab sur des lignes choisies : 4 espaces de plus ou de moins, en une action ---- */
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
        py1 = py2 = y;
        px1 = 0;
        px2 = k;
        ajout[0] = ajout[1] = ajout[2] = ajout[3] = ' ';
        sk = S_MEM;
        smem = ajout;
        sn = maj ? 0 : 4;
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

asm(".include \"libc.s\"");
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
