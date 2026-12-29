/* as.c : l'assembleur de l'IM-1, écrit dans le C de cc.c.

   as [-s] [-I dossier] programme.s [sortie.imx]

   Même langage qu'outils/im1asm.py d'IM-1 (ISA v1.2 comprise : LWX SWX SLLI SRLI SRAI), et en plus :
     .space n            n mots à 0
     .code .const .data .bss   sections, rangées dans cet ordre ; .bss n'est pas dans le fichier
     .dorg n             adresse des données et des variables si elles ne suivent pas le code
     .func nom           début d'un morceau : il disparaît si personne ne cite ses étiquettes ;
                         sans nom, le morceau est toujours gardé
     .chars "texte"      comme .string, sans le 0 final
     \xHH                dans une chaîne, le caractère de code HH
   Étiquettes fournies : __ldata (données dans le fichier), __data, __bss, __end.

   Un branchement trop loin est allongé tout seul ; R7 est alors détruit :
     B, J      JAL (2 048 mots), puis LLI R7 / LUI R7 / JALR R0,R7,0
     Bcc       condition inverse par-dessus la forme longue de B
     CALL      LLI R7 / LUI R7 / JALR R7,R7,0

   Méthode : on relit le texte entier jusqu'à ce que plus aucune étiquette ne bouge. Une
   forme allongée ne raccourcit jamais, donc cela s'arrête. */

#define AS
#define MAXNOM 1020
#define MAXTXT 5000
#include "commun.c"

enum {
    NLAB = 7000,                   /* étiquettes L1 à L6999, celles que produit cc */
    NSITE = 1200,                  /* branchements, 8 par case */
    NMORC = 1000,                  /* morceaux */
    NREF = 5000,                   /* citations entre morceaux */
    NIMG = 0x6C00                  /* mots du programme */
};

/* Rangs des mots connus : les 16 premiers sont les instructions à 3 registres. */
enum {
    K_ADDI = 17, K_LW, K_SW, K_LLI, K_LUI,
    K_B, K_BGT = K_B + 7, K_J, K_JAL, K_CALL, K_JALR, K_HALT, K_NOP, K_MOV, K_CMP, K_TST,
    K_NEG, K_INC, K_DEC, K_RET, K_JR, K_LI, K_PUSH, K_POP,
    K_LWX, K_SWX, K_SLLI, K_SRLI, K_SRAI,     /* ISA v1.2, nouveau cœur seulement */
    K_ORG, K_WORD, K_STRING, K_EQU, K_INCL, K_SPACE,
    K_CODE, K_CONST, K_DATA, K_BSS, K_FUNC, K_CHARS, K_DORG
};

int lab[NLAB];                     /* valeur des étiquettes L<n> + 1 ; 0 = inconnue */
int fait[NLAB / 16 + 1];           /* un bit par L<n> : parité du dernier tour qui l'a définie */
int avant;                         /* 1 = la dernière étiquette lue vaut encore sa place d'avant */
int decal;                         /* de combien le code a glissé depuis le tour d'avant */
int site[NSITE];                   /* taille choisie pour chaque branchement : 0, 1 ou 2 */
int nsite;
int refs[NREF], nref;              /* noms cités par chaque morceau */
int prem[NMORC];                   /* première citation du morceau */
int viv[NMORC];                    /* 0 = jamais cité, 1 = à visiter, 2 = gardé */
int morc, nmorc;                   /* morceau en cours, dernier numéro donné */
int saute;                         /* 1 = morceau abandonné, on ne le lit pas */

int sec, loc[4], tai[4], base[4];  /* section ; position ; taille au tour d'avant ; adresse */
int org, dorg, dorgok;
int tour, chg;                     /* numéro du tour ; 1 = quelque chose a bougé */
int faute;                         /* 1 = une valeur était hors limites dans ce tour */
int strict;                        /* 1 = dernier tour, relu pour montrer l'erreur */

int *p;                            /* caractère en cours de la ligne */
struct nom *n__ld, *n__da, *n__bs, *n__en;
int max;                           /* dernier mot écrit de l'image */

#ifdef IM1
/* L'image est en SDRAM, à partir de la banque 8, vue par la fenêtre 1. */
void ecrimg(unsigned a, int w) {
    *(int *)0xF061 = 8 + (a >> 13);
    *(int *)(0xC000 + (a & 0x1FFF)) = w;
}
int lisimg(unsigned a) {
    *(int *)0xF061 = 8 + (a >> 13);
    return *(int *)(0xC000 + (a & 0x1FFF));
}
#else
int img[NIMG];
void ecrimg(int a, int w) { img[a] = w; }
int lisimg(int a) { return img[a]; }
#endif

/* Une valeur hors limites n'est une erreur que si le tour est le dernier. */
void hors(char *m) {
    if (strict) erreur(m);
    faute = 1;
}

void mot(int w) {
    unsigned a;
    if (sec != 3) {
        a = loc[sec] + base[sec] - org;
        if (sec == 2) a = loc[2] + tai[0] + tai[1];
        if (a >= NIMG) hors("programme trop grand");
        else ecrimg(a, w & 0xFFFF);
    } else if (w) hors("valeur dans .bss");
    loc[sec]++;
}

void esp(void) { while (*p == ' ' || *p == 9) p++; }

void virg(void) {
    esp();
    if (*p != ',') erreur("',' attendue");
    p++;
}

/* Étiquette L<n> : numéro, ou 0 si id[] est un autre nom. */
int numlab(void) {
    int i, v;
    if (id[0] != 'L' || idl < 2 || id[1] == '0') return 0;
    v = 0;
    for (i = 1; i < idl; i++) {
        if (!chiffre(id[i]) || v >= NLAB / 10) return 0;
        v = v * 10 + id[i] - '0';
    }
    return v;
}

int valeur(void) {                 /* valeur de l'étiquette dont le nom est dans id[] */
    int k;
    struct nom *n;
    if ((k = numlab())) {
        if (!lab[k]) {
            if (tour > 1) erreur("etiquette inconnue");
            chg = 1;
            return 0;
        }
        avant = fait[k >> 4] >> (k & 15) & 1 ^ tour & 1;
        return lab[k] - 1;
    }
    n = cherche();
    if (tour == 1 && n->vu != morc) {
        n->vu = morc;
        if (nref == NREF) erreur("trop de references");
        refs[nref++] = n - noms;
    }
    if (!n->def) {
        if (tour > 1) {
            p -= idl;              /* id[] est déjà tassé : on relit le nom dans la ligne */
            while (lettre(*p) || chiffre(*p)) putchar(*p++);
            aff(" : ");
            erreur("etiquette inconnue");
        }
        chg = 1;
        return 0;
    }
    avant = n->def != tour;
    return n->val;
}

int terme(void) {
    int v;
    esp();
    if (*p == '-') { p++; return -terme(); }
    if (*p == 39 && p[1] && p[2] == 39) {
        v = p[1];
        p += 3;
        return v;
    }
    if (chiffre(*p)) { p = nombre(p); return nbv; }
    p = lirenom(p);
    if (!idl) erreur("valeur attendue");
    return valeur();
}

int expr(void) {
    int v;
    v = terme();
    while (1) {
        esp();
        if (*p == '+') { p++; v += terme(); }
        else if (*p == '-') { p++; v -= terme(); }
        else return v & 0xFFFF;
    }
}

int reg(void) {
    esp();
    if ((*p | 32) != 'r' || p[1] < '0' || p[1] > '7' || lettre(p[2]) || chiffre(p[2]))
        erreur("registre attendu");
    p += 2;
    return p[-1] - '0';
}

/* Valeur signée sur n bits, rendue sur ces n bits. */
int imm(int v, int n) {
    int m;
    m = 1 << (n - 1);
    if (((v + m) & 0xFFFF) >= m + m) hors("valeur hors limites");
    return v & (m + m - 1);
}

int imm8(void) {
    int v;
    v = expr();
    if (v & 0xFF00) hors("valeur hors limites");
    return v & 0xFF;
}

/* Taille d'un branchement : 0 = 9 bits, 1 = 12 bits (JAL), 2 = adresse complète. */
int taille(int t, int cond, int appel) {
    int d, z, k, s;
    k = nsite >> 3;
    s = (nsite & 7) * 2;
    if (k == NSITE) erreur("trop de branchements");
    nsite++;
    z = site[k] >> s & 3;
    if (tour == 2) chg = 1;        /* le tri vient de tout décaler : on mesure au tour suivant */
    if (tour > 2) {
        /* une étiquette plus loin n'a pas encore glissé : on compare les places d'avant */
        d = t - (loc[sec] + base[sec] + 1);
        if (avant) d += decal;
        if (z == 0 && (appel || ((d + 256) & 0xFFFF) >= 512)) { z = 1; if (!appel) chg = 1; }
        if (cond && z) d -= cond;
        if (z == 1 && ((d + 2048) & 0xFFFF) >= 4096) { z = 2; chg = 1; }
        site[k] = site[k] & ~(3 << s) | z << s;
    }
    return z;
}

void lli(int r, int v) {
    mot(0x4000 | r << 9 | v & 0xFF);
    mot(0x5000 | r << 9 | v >> 8 & 0xFF);
}

int dep(int t, int n) { return imm(t - (loc[sec] + base[sec] + 1), n); }

/* Saut vers t : lien = 7 pour un CALL, 0 sinon. */
void loin(int t, int z, int lien) {
    if (z < 2) mot(0x7000 | dep(t, 12));
    else {
        lli(7, t);
        mot(0x81C0 | lien << 9);
    }
}

void branche(int c, int t) {
    int z, s;
    s = c == 7 ? 2 : 1;            /* BGT n'a pas d'inverse : un B de plus */
    if (!c) s = 0;
    z = taille(t, s, 0);
    if (!z) mot(0x6000 | c << 9 | dep(t, 9));
    else {
        s = z == 1 ? 1 : 3;
        if (c == 7) { mot(0x6E01); mot(0x6000 | s); }
        else if (c) mot(0x6000 | (((c - 1) ^ 1) + 1) << 9 | s);
        loin(t, z, 0);
    }
}

/* Chaîne entre guillemets : mot par mot, ou dans fnom d'un .include. */
void chaine(void) {
    int c, i;
    esp();
    if (*p != '"') erreur("'\"' attendu");
    p++;
    while (*p != '"') {
        c = *p++;
        if (!c) erreur("chaine non fermee");
        if (c == 92) {
            c = *p++;
            if (c == 'n' || c == 'r') c = 13;
            else if (c == '0') c = 0;
            else if (c == 'e') c = 27;
            else if (c == 'x') {
                c = 0;
                for (i = 0; i < 2; i++) {
                    if (!chiffre(*p) && (*p | 32) - 'a' > 5) erreur("\\x : 2 chiffres hexa");
                    c = c * 16 + (chiffre(*p) ? *p - '0' : (*p | 32) - 'a' + 10);
                    p++;
                }
            } else if (c != 92 && c != '"') erreur("caractere \\ inconnu");
        } else if (c >= 0xC2 && c <= 0xC3 && *p >= 0x80 && *p < 0xC0)
            c = (c & 3) << 6 | *p++ & 63;          /* UTF-8 du Mac : é, à… en un caractère */
        mot(c);
    }
    p++;
}

void morceau(int garde) {          /* début d'un morceau */
    if (++nmorc == NMORC) erreur("trop de fonctions");
    morc = nmorc;
    if (tour == 1) { prem[morc] = nref; viv[morc] = garde; }
    saute = !viv[morc] && tour > 1;
}

void defnom(struct nom *n, int v) {
    if (tour == 1) {
        if (n->def) erreur("etiquette en double");
        n->def = 1;
        n->ck = morc;
        chg = 1;
    } else if (n->val != v) chg = 1;
    n->def = tour;
    n->val = v;
}

void defid(int v) {                /* donne la valeur v à l'étiquette qui est dans id[] */
    int k;
    if (!idl) erreur("nom attendu");
    if ((k = numlab())) {
        if (tour == 1 && lab[k]) erreur("etiquette en double");
        if (lab[k] != v + 1) chg = 1;
        if (!sec && tour > 1) decal = v + 1 - lab[k];
        lab[k] = v + 1;
        fait[k >> 4] = fait[k >> 4] & ~(1 << (k & 15)) | (tour & 1) << (k & 15);
    } else defnom(cherche(), v);
}

#ifdef DEBOG
/* ---- NOM.SYM, pour le débogueur (asg.c, rapport 38 §2) ----
   Écrit pendant une dernière lecture du texte (sy = 1). Une ligne par renseignement : quatre chiffres hexa (l'adresse atteinte dans
   le code), un signe, la suite. « HHHH _nom » : une étiquette du code ; les autres signes viennent des marques « ;! » de cc
   (ccsor.c), recopiées telles quelles, où %nom devient la valeur de nom (FFFF : une variable que personne ne cite). */
int sy;
void ecrhex(int v) {
    int i;
    for (i = 12; i >= 0; i -= 4) ecrire("0123456789ABCDEF"[v >> i & 15]);
}
void marque(int *q) {
    int v;
    struct nom *n;
    ecrhex(loc[0] + base[0]);
    while (*q) {
        if (*q != '%') { ecrire(*q++); continue; }
        q = lirenom(q + 1);
        if ((v = numlab())) v = lab[v] - 1;
        else {
            n = cherche();
            v = n->def && viv[n->ck] ? n->val : 0xFFFF;
        }
        ecrhex(v);
    }
    ecrire('\n');
}
#endif

void etiq(void) {                 /* étiquette du code : elle dit aussi de combien le code a glissé */
    int v;
    struct nom *n;
    v = (loc[sec] + base[sec]) & 0xFFFF;
#ifdef DEBOG
    int i;
    if (sy && !sec && id[0] == '_') {
        ecrhex(v);
        ecrire(' ');
        for (i = 0; i < idl; i++) ecrire(id[i]);
        ecrire('\n');
    }
#endif
    if (!idl || numlab()) defid(v);
    else {
        n = cherche();             /* cherche() tasse id[] : une seule fois */
        if (!sec && tour > 1 && n->def) decal = v - n->val;
        defnom(n, v);
    }
}

int chercheop(void) {              /* rang de l'instruction ou directive qui est dans id[] */
    int i;
    for (i = 0; i < idl; i++) if (id[i] >= 'a' && id[i] <= 'z' && id[0] != '.') id[i] -= 32;
    return cherche()->k;
}

void directive(int k) {
    int v, *q;
    char nf[NFIC];
    if (k == K_ORG) {
        v = expr();
        if (!loc[0] && !sec) {
            if (org != v) chg = 1;
            org = base[0] = v;
        } else {
            v = (v - base[sec] - loc[sec]) & 0xFFFF;
            if (v > 0x7000) erreur(".org en arriere");
            while (v--) mot(0);
        }
    } else if (k == K_WORD) {
        mot(expr());
        esp();
        while (*p == ',') { p++; mot(expr()); esp(); }
    } else if (k == K_STRING) { chaine(); mot(0); }
    else if (k == K_CHARS) chaine();
    else if (k == K_EQU) {
        esp();
        q = p;
        p = lirenom(p);
        virg();
        v = expr();
        lirenom(q);                /* expr() a pu changer id[] */
        defid(v);
    } else if (k == K_INCL) {
        esp();
        if (*p++ != '"') erreur("'\"' attendu");
        v = 0;
        while (*p != '"') {
            if (!*p || v == NFIC - 1) erreur("nom de fichier invalide");
            nf[v++] = *p++;
        }
        nf[v] = 0;
        inclure(nf);
        morceau(1);
        ln[0] = 0;
        p = ln;
    } else if (k == K_SPACE) {
        v = expr();
        if (sec == 3) loc[3] += v;
        else while (v--) mot(0);
    } else if (k <= K_BSS) sec = k - K_CODE;
    else if (k == K_FUNC) {
        esp();
        p = lirenom(p);
        morceau(!idl);
        if (saute) *p = 0;
        else if (idl) etiq();
    } else {
        dorg = expr();
        dorgok = 1;
    }
}

void instr(int k) {
    int d, a, w, t;
    if (k <= 16) {
        d = reg(); virg();
        a = reg(); virg();
        w = k <= 8 ? k - 1 : 0xA000 + k - 9;
        mot(w | d << 9 | a << 6 | reg() << 3);
        return;
    }
    if (k >= K_B && k <= K_J) { branche(k == K_J ? 0 : k - K_B, expr()); return; }
    if (k == K_JAL || k == K_CALL) {
        t = expr();
        loin(t, taille(t, 0, 1), 7);
        return;
    }
    if (k == K_HALT) { mot(0x9000); return; }
    if (k == K_NOP) { mot(0); return; }
    if (k == K_RET) { mot(0x81C0); return; }
    d = reg();
    w = d << 9;
    if (k == K_TST) mot(3 | d << 6);
    else if (k == K_INC) mot(0x1001 | w | d << 6);
    else if (k == K_DEC) mot(0x103F | w | d << 6);
    else if (k == K_JR) mot(0x8000 | d << 6);
    else if (k == K_PUSH) { mot(0x1DBF); mot(0x3180 | w); }
    else if (k == K_POP) { mot(0x2180 | w); mot(0x1D81); }
    else {
        virg();
        if (k == K_ADDI || k == K_JALR) {
            a = reg();
            virg();
            mot((k == K_ADDI ? 0x1000 : 0x8000) | w | a << 6 | imm(expr(), 6));
        } else if (k == K_LW || k == K_SW) {
            esp();
            a = *p == '(' ? 0 : expr();
            if (*p++ != '(') erreur("'(' attendue");
            w = (k == K_LW ? 0x2000 : 0x3000) | w | reg() << 6;
            esp();
            if (*p++ != ')') erreur("')' attendue");
            mot(w | imm(a, 6));
        } else if (k == K_LWX || k == K_SWX || k >= K_SLLI) {
            a = reg();
            virg();
            if (k < K_SLLI) mot(0xD000 | w | a << 6 | reg() << 3 | k - K_LWX);
            else {
                t = expr();
                if (t & 0xFFF0) hors("valeur hors limites");
                mot(0xE000 | w | a << 6 | (k - K_SLLI) << 4 | t & 15);
            }
        } else if (k == K_LLI) mot(0x4000 | w | imm8());
        else if (k == K_LUI) mot(0x5000 | w | imm8());
        else if (k == K_MOV) mot(w | reg() << 6);
        else if (k == K_CMP) mot(1 | d << 6 | reg() << 3);
        else if (k == K_NEG) mot(1 | w | reg() << 3);
        else lli(d, expr());
    }
}

/* Une ligne : étiquettes, puis instruction ou directive. */
void uneligne(void) {
    int k, *q;
    p = ln;
#ifdef DEBOG
    if (sy && !saute && *p == ';' && p[1] == '!') marque(p + 2);
#endif
    while (1) {
        esp();
        if (!*p || *p == ';') return;
        if (*p == '.') {
            q = p + 1;
            q = lirenom(q);
            while (idl) { id[idl] = id[idl - 1]; idl--; }
            idl = q - p;
            id[0] = '.';
            p = q;
        } else {
            p = lirenom(p);
            if (!idl) erreur("instruction attendue");
        }
        if (*p == ':') {
            p++;
            if (!saute) etiq();
        } else {
            k = chercheop();
            if (!k) erreur("instruction inconnue");
            if (saute && k != K_FUNC && k != K_INCL && (k < K_CODE || k > K_BSS)) return;
            if (k >= K_ORG) directive(k); else instr(k);
            esp();
            if (*p && *p != ';' && !saute) erreur("fin de ligne attendue");
            return;
        }
    }
}

void place(struct nom *n, int v) {
    n->def = 1;
    v = v & 0xFFFF;
    if (n->val != v) chg = 1;
    n->val = v;
}

/* Lecture complète du texte. */
void lecture(void) {
    int i, f;
    tour++;
    chg = 0; faute = 0; nsite = 0; morc = nmorc = 1; saute = sec = decal = 0;
    lig = 0; fp = 0;
    for (i = 0; i < 4; i++) loc[i] = 0;
    if (!ouvrir(fnom[0])) erreur("fichier introuvable");
    f = 0;
    while (ligne()) {
        if (fp < f) morceau(1);    /* fin d'un fichier inclus : on revient au morceau gardé */
        f = fp;
        uneligne();
    }
    for (i = 0; i < 4; i++) {
        if (tai[i] != loc[i]) chg = 1;
        tai[i] = loc[i];
    }
    base[1] = org + tai[0];
    i = base[1] + tai[1];
    place(n__ld, i);
    base[2] = dorgok ? dorg : i;
    base[3] = base[2] + tai[2];
    place(n__da, base[2]);
    place(n__bs, base[3]);
    place(n__en, base[3] + tai[3]);
}

/* Garde les morceaux que l'on atteint depuis ceux qui restent toujours. */
void tri(void) {
    int i, j, f, ch;
    struct nom *n;
    prem[nmorc + 1] = nref;
    do {
        ch = 0;
        for (i = 1; i <= nmorc; i++) if (viv[i] == 1) {
            viv[i] = 2;
            f = prem[i + 1];
            for (j = prem[i]; j < f; j++) {
                n = noms + refs[j];
                if (n->def && !viv[n->ck]) { viv[n->ck] = 1; ch = 1; }
            }
        }
    } while (ch);
}

struct nom *defaut(char *s) {
    for (idl = 0; *s; s++) id[idl++] = *s;
    return cherche();
}

void initab(void) {
    int k;
    char *s;
    s = "ADD SUB AND OR XOR SLL SRL SRA MUL MULHU MULH ? DIVU REMU DIV REM ADDI LW SW LLI LUI B BEQ BNE BLT BGE BLTU BGEU BGT J JAL CALL JALR HALT NOP MOV CMP TST NEG INC DEC RET JR LI PUSH POP LWX SWX SLLI SRLI SRAI .org .word .string .equ .include .space .code .const .data .bss .func .chars .dorg ";
    for (k = 1; *s; k++) {
        for (idl = 0; *s != ' '; s++) id[idl++] = *s;
        s++;
        cherche()->k = k;
    }
    n__ld = defaut("__ldata");
    n__da = defaut("__data");
    n__bs = defaut("__bss");
    n__en = defaut("__end");
}

void ecrimot(int w) { ecrire(w >> 8 & 0xFF); ecrire(w & 0xFF); }

#ifndef IM1
void symboles(void) {              /* option -s : la table, pour la mise au point */
    int i, j, w;
    struct nom *n;
    for (n = noms; n < noms + nnom; n++) if (n->def && (n->ck == 0 || viv[n->ck])) {
        printf("%04X ", n->val);
        for (i = 0; i < txt[n->tx]; i++) {
            w = txt[n->tx + 1 + (i >> 1)];
            putchar(i & 1 ? w >> 8 : w & 255);
        }
        putchar('\n');
    }
    for (j = 1; j < NLAB; j++) if (lab[j]) printf("%04X L%d\n", lab[j] - 1, j);
}
#endif

int main(int argc, char **argv) {
    int i, n, os;
    char *a, *sortie;
    os = 0; sortie = 0; a = 0;
    for (i = 1; i < argc; i++) {
        if (argv[i][0] != '-') {
            if (a) sortie = argv[i]; else a = argv[i];
        }
#ifndef IM1
        else if (argv[i][1] == 's') os = 1;
        else if (argv[i][1] == 'I' && i + 1 < argc && ndos < 9) dossier[ndos++] = argv[++i];
#endif
        else a = 0;
    }
    if (!a) { aff("usage : as programme.s [sortie.imx]\n"); return 1; }
    copnom(fnom[0], a, 0);
    if (sortie) copnom(fsor, sortie, 0); else copnom(fsor, a, ".imx");
    initab();
    org = base[0] = 0x1000;
    viv[0] = 2; viv[1] = 1;
    lecture();
    tri();
    do lecture(); while (chg);
    if (faute) { strict = 1; lecture(); }
    n = tai[0] + tai[1] + tai[2];
    if (!creer(fsor)) erreur("ecriture impossible");
    fscree = 1;
    ecrimot(org);
    for (i = 0; i < n; i++) ecrimot(lisimg(i));
    if (!fermer()) erreur("ecriture impossible");
#ifdef DEBOG
    copnom(fsor, fsor, ".SYM");
    if (!creer(fsor)) erreur("ecriture impossible");
    ecrhex(base[1]);
    ecrire('!');
    ecrire('\n');
    sy = 1;
    lecture();
    if (!fermer()) erreur("ecriture impossible");
#endif
    affn(n); aff(" mots, "); affn(tai[3]); aff(" de variables\n");
#ifndef IM1
    if (os) symboles();
#endif
    return 0;
}
