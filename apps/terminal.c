/* terminal.c : le Terminal d'Irchystem (rapport 06 §3).

   Zone utile de 600 x 340, comme terminal() de maquettes/bureau.py : fond BLANC, marge grise de 10 px et son trait
   noir, 21 lignes de 73 colonnes en NOIR sur BLANC à partir de x = 15 (y = 2 + 16 ligne), un curseur noir de 8 x 15.
   Plein, le texte remonte d'une ligne (copie() à droite de la marge, puis la dernière ligne effacée).

   Commandes : ls, cat NOM, rm NOM, cc NOM.C (compile et assemble : NOM.IRX), as NOM.S, NOM ou NOM & (lance NOM.IRX),
   heure [HH:MM[:SS]], efface, aide. Les noms vont en majuscules sur la carte SD. */
#include "irx.h"

enum { L = 600, H = 340, NL = 21, NC = 73, X0 = 15, XM = 11, MAXC = 60, NHIST = 8, NSORTIE = 1600 };

int f;
int lig, col;                      /* où l'on écrit */
char cmd[MAXC + 1];                /* la commande tapée */
int ncmd;
char hist[NHIST][MAXC + 1];        /* les commandes d'avant, la plus récente en 0 */
int nhist, hpos;                   /* hpos : 0 = la ligne en cours, k = hist[k - 1] */
char sortie[NSORTIE];
char tmp[2 * MAXC + 48];

void fond(void) {
    effacer(f, BLANC);
    rect(f, 0, 0, 10, H, GRIS);
    rect(f, 10, 0, 1, H, NOIR);
    rect(f, 2, 4, 6, H - 40, SOMBRE);
}

void curseur(int oui) { rect(f, X0 + 8 * col, 2 + 16 * lig, 8, 15, oui ? NOIR : BLANC); }

void a_la_ligne(void) {
    col = 0;
    if (lig < NL - 1) { lig++; return; }
    copie(f, XM, 18, L - XM, 16 * (NL - 1), XM, 2);  /* tout remonte d'une ligne, la marge ne bouge pas */
    rect(f, XM, 2 + 16 * (NL - 1), L - XM, 16, BLANC);
}

/* Écrit s à partir de (lig, col) : \n passe à la ligne, \r est ignoré, une tabulation fait une espace ; une ligne de
   plus de 73 colonnes continue sur la suivante. */
void ecrit(char *s) {
    char b[NC + 1];
    int k, c;
    while (*s) {
        c = *s & 255;
        if (c == '\n') { s++; a_la_ligne(); continue; }
        if (c == '\r') { s++; continue; }
        if (col == NC) a_la_ligne();
        k = 0;
        while ((c = *s & 255) && c != '\n' && c != '\r' && col + k < NC) {
            b[k++] = c == '\t' ? ' ' : c;
            s++;
        }
        b[k] = 0;
        texte(f, X0 + 8 * col, 2 + 16 * lig, b, NOIR, BLANC);
        col += k;
    }
}

void ligne_finie(void) { if (col) a_la_ligne(); }

/* n en décimal, à droite sur l chiffres (l = 0 : sans espaces) */
void nombre(char *d, unsigned n, int l) {
    char t[6];
    int k, i;
    k = 0;
    do { t[k++] = '0' + n % 10; n /= 10; } while (n);
    for (i = k; i < l; i++) *d++ = ' ';
    while (k) *d++ = t[--k];
    *d = 0;
}

void deux(char *d, int n) { d[0] = '0' + n / 10; d[1] = '0' + n % 10; d[2] = 0; }

void majuscules(char *s) { for (; *s; s++) if (*s >= 'a' && *s <= 'z') *s -= 32; }

void invite(void) {
    ecrit("irchystem> ");
    curseur(1);
}

/* ---- les commandes ---- */
void ls(void) {
    char nom[14];
    int n, t, i;
    n = 0;
    while (dossier(n, nom, &t)) {  /* deux par ligne : nom sur 12 colonnes, taille sur 6, 3 espaces entre les deux */
        if (n & 1) ecrit("   ");
        for (i = 0; nom[i]; i++) tmp[i] = nom[i];
        for (; i < 12; i++) tmp[i] = ' ';
        nombre(tmp + 12, t, 6);
        ecrit(tmp);
        if (n & 1) ecrit("\n");
        n++;
    }
    ligne_finie();
}

void introuvable(char *nom) {
    ecrit(nom);
    ecrit(" : fichier introuvable\n");
}

void cat(char *nom) {
    char b[2];
    int c;
    if (!ouvrir(nom)) { introuvable(nom); return; }
    b[1] = 0;
    while ((c = lire()) >= 0) {
        b[0] = c;
        ecrit(b);
    }
    ligne_finie();
}

/* outil(l) ; écrit ce que l'outil a écrit ; rend son code */
int lance_outil(char *l, char *prog) {
    int r;
    r = outil(l, sortie, NSORTIE);
    if (r == -1 && !sortie[0]) introuvable(prog);
    else {
        ecrit(sortie);
        ligne_finie();
    }
    return r;
}

/* base = nom sans son extension */
void base(char *d, char *nom) {
    while (*nom && *nom != '.') *d++ = *nom++;
    *d = 0;
}

void cc(char *nom) {
    char b[MAXC + 1];
    if (!ouvrir(nom)) { introuvable(nom); return; }
    base(b, nom);
    strcpy(tmp, "cc.imx -t 0xC000 -d 0xA000 -s IRX0.S ");
    strcpy(tmp + strlen(tmp), nom);
    if (lance_outil(tmp, "CC.IMX")) return;
    strcpy(tmp, "as.imx ");
    strcpy(tmp + 7, b);
    strcpy(tmp + strlen(tmp), ".S ");
    strcpy(tmp + strlen(tmp), b);
    strcpy(tmp + strlen(tmp), ".IRX");
    lance_outil(tmp, "AS.IMX");
}

void as(char *nom) {
    char b[MAXC + 1];
    if (!ouvrir(nom)) { introuvable(nom); return; }
    base(b, nom);
    strcpy(tmp, "as.imx ");
    strcpy(tmp + 7, nom);
    strcpy(tmp + strlen(tmp), " ");
    strcpy(tmp + strlen(tmp), b);
    strcpy(tmp + strlen(tmp), ".IRX");
    lance_outil(tmp, "AS.IMX");
}

int chiffres(char *s, int *v) {    /* deux chiffres */
    if (s[0] < '0' || s[0] > '9' || s[1] < '0' || s[1] > '9') return 0;
    *v = (s[0] - '0') * 10 + s[1] - '0';
    return 1;
}

void cmd_heure(char *a) {
    int h, m, s, n;
    if (!*a) {
        heure(&h, &m, &s);
        deux(tmp, h); tmp[2] = ':';
        deux(tmp + 3, m); tmp[5] = ':';
        deux(tmp + 6, s); tmp[8] = '\n'; tmp[9] = 0;
        ecrit(tmp);
        return;
    }
    n = strlen(a);
    s = 0;
    if ((n == 5 || n == 8) && chiffres(a, &h) && a[2] == ':' && chiffres(a + 3, &m) && h < 24 && m < 60
        && (n == 5 || a[5] == ':' && chiffres(a + 6, &s) && s < 60)) {
        regler_heure(h, m, s);
        return;
    }
    ecrit("heure : de 00:00 \xE0 23:59\n");
}

void aide(void) {
    ecrit("ls             les fichiers de la carte SD\n");
    ecrit("cat NOM        affiche un fichier texte\n");
    ecrit("rm NOM         supprime un fichier\n");
    ecrit("cc NOM.C       compile et assemble : NOM.IRX\n");
    ecrit("as NOM.S       assemble : NOM.IRX\n");
    ecrit("NOM, NOM &     lance NOM.IRX\n");
    ecrit("heure [HH:MM]  affiche (ou r\xE8gle) l'heure\n");
    ecrit("efface         vide le Terminal\n");
}

/* Le mot suivant de *p dans d (au plus n caractères) ; saute les espaces avant et après. */
void mot(char **p, char *d, int n) {
    char *s;
    s = *p;
    while (*s == ' ') s++;
    while (*s && *s != ' ') {
        if (n > 0) { *d++ = *s; n--; }
        s++;
    }
    *d = 0;
    while (*s == ' ') s++;
    *p = s;
}

void lancer_prog(char *c) {
    char nom[MAXC + 6];
    int i;
    strcpy(nom, c);
    majuscules(nom);
    for (i = 0; nom[i] && nom[i] != '.'; i++) ;
    if (!nom[i]) strcpy(nom + i, ".IRX");
    if (!ouvrir(nom)) {
        ecrit(c);
        ecrit(" : commande inconnue\n");
        return;
    }
    if (lancer(nom) < 0) {
        ecrit(nom);
        ecrit(" : pas de place\n");
    }
}

void execute(void) {
    char c[MAXC + 1], a[MAXC + 1], *p;
    p = cmd;
    mot(&p, c, MAXC);
    if (!c[0]) return;
    if (!strcmp(c, "efface")) {
        fond();
        lig = col = 0;
        return;
    }
    if (!strcmp(c, "ls")) { ls(); return; }
    if (!strcmp(c, "aide")) { aide(); return; }
    if (!strcmp(c, "heure")) { cmd_heure(p); return; }
    mot(&p, a, MAXC);
    majuscules(a);
    if (!strcmp(c, "cat") || !strcmp(c, "rm") || !strcmp(c, "cc") || !strcmp(c, "as")) {
        if (!a[0]) {
            ecrit(c);
            ecrit(" : il manque le nom du fichier\n");
        } else if (c[0] == 'c' && c[1] == 'a') cat(a);
        else if (c[0] == 'r') { if (!supprimer(a)) introuvable(a); }
        else if (c[1] == 'c') cc(a);
        else as(a);
        return;
    }
    lancer_prog(c);                /* NOM ou NOM & */
}

/* ---- la ligne en cours ---- */
void montre_cmd(char *s) {         /* remplace ce qui est tapé par s */
    curseur(0);
    col -= ncmd;
    rect(f, X0 + 8 * col, 2 + 16 * lig, 8 * (ncmd + 1), 16, BLANC);
    strcpy(cmd, s);
    ncmd = strlen(cmd);
    ecrit(cmd);
    curseur(1);
}

void touche(int t) {
    char b[2];
    int i;
    if (t == T_ENTREE) {
        curseur(0);
        cmd[ncmd] = 0;
        a_la_ligne();
        if (ncmd) {
            for (i = NHIST - 1; i > 0; i--) strcpy(hist[i], hist[i - 1]);
            strcpy(hist[0], cmd);
            if (nhist < NHIST) nhist++;
        }
        for (i = 0; cmd[i] >= 'A' && cmd[i] <= 'Z' || cmd[i] >= 'a' && cmd[i] <= 'z'; i++)
            if (cmd[i] <= 'Z') cmd[i] += 32;       /* le nom de la commande, en minuscules */
        execute();
        ncmd = 0;
        hpos = 0;
        invite();
    } else if (t == T_ARRIERE) {
        if (!ncmd) return;
        curseur(0);
        ncmd--;
        col--;
        rect(f, X0 + 8 * col, 2 + 16 * lig, 8, 16, BLANC);
        curseur(1);
    } else if (t == T_HAUT) {
        if (hpos < nhist) hpos++;
        if (hpos) montre_cmd(hist[hpos - 1]);
    } else if (t == T_BAS) {
        if (hpos > 0) hpos--;
        montre_cmd(hpos ? hist[hpos - 1] : "");
    } else if (t >= 32 && t < 256 && t != 127 && ncmd < MAXC) {
        curseur(0);
        cmd[ncmd++] = t;
        b[0] = t; b[1] = 0;
        ecrit(b);
        curseur(1);
    }
}

int main(void) {
    struct evt e;
    f = fenetre("Terminal", L, H);
    if (f < 0) return 1;
    fond();
    invite();
    montrer(f);
    while (evenement(f, &e) != FERMER) {
        if (e.type == TOUCHE) {
            touche(e.touche);
            montrer(f);
        }
    }
    return 0;
}
