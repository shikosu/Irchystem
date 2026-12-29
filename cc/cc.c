/* cc.c : le compilateur C de l'IM-1, écrit dans le C qu'il compile.

   cc [-c] [-a] [-t adresse] [-d adresse] [-s depart.s] [-I dossier] [-o sortie.s] programme.c

     -c   recopie chaque ligne de C en commentaire
     -a   ancien cœur : ni LWX, SWX, ni SLLI, SRLI, SRAI (ISA v1.1)
     -t   adresse du code (défaut 0x1000)
     -d   adresse des variables, si elles ne suivent pas le code
     -s   fichier de départ (défaut crt0.s)
     -o   fichier produit (défaut : programme.s) ; un seul programme .c, et cc n'écrit jamais sur un fichier d'entrée

   Chemin d'une fonction :
     cclex.c   caractères -> mots du langage ; #define, #include, #ifdef
     ccexp.c   mots -> arbre d'une expression, constantes calculées
     ccgen.c   arbre -> instructions sur des registres virtuels, en nombre illimité
     ccdecl.c  déclarations, instructions (if, while, switch…), fonctions
     ccopt.c   sauts, calculs répétés ; boucles : calculs sortis, compteurs suivis
     ccreg.c   registres virtuels -> R1 à R5 et R7 (coloriage de graphe)
     ccsor.c   dernières retouches, sortie rapide avant le cadre, texte assembleur
   Rien n'est écrit avant la fin de la fonction. */

#ifdef IM1
#define MAXNOM 1180                /* noms (3 x 1180 mots) et texte (4600) remplissent la fenêtre 0 */
#define MAXTXT 4600
#define TXTADR 0xADD4
#else
#define MAXNOM 4000                /* sur le Mac : le noyau (contrat 08) dépasse les tables de l'IM-1 ; */
#define MAXTXT 16000               /* il n'est compilé que par cc.mac */
#endif
#include "commun.c"

/* Banques de SDRAM, sur l'IM-1. Fenêtre 0 (0xA000) : noms, ou symboles et types, ou graphe,
   ou ensembles de vie. Fenêtre 1 (0xC000) : les instructions de la fonction en cours. */
enum { B_NOM = 2, B_SYM, B_ENS, B_GRA, B_INS = 7 };

enum {
    NTYP = 180, NSYM = 900, NNOD = 170,
#ifdef DEBOG
    NINS = 1024,                   /* ccg : toute la banque ; les variables en mémoire font plus d'instructions */
#else
    NINS = 832,                    /* instructions par fonction */
#endif
    NV = 512,                      /* registres virtuels par fonction */
    NLABF = 500,                   /* étiquettes par fonction */
    NENS = 8192,
    NMOV = 120,                    /* copies que le coloriage essaie de supprimer */
    NCAS = 200, NAV = 20, NMB = 160
};

/* ---- types ---- */
enum { T_VOID, T_INT, T_UNS, T_CHR, T_PTR, T_ARR, T_STR, T_FUN };
struct type {
    int k;
    struct type *b;                /* type visé, type des cases, type rendu */
    int n;                         /* taille en mots ; T_FUN : nombre d'arguments, -1 inconnu */
    struct type *p;                /* « pointeur vers ce type », créé une seule fois */
    struct sym *m;                 /* champs d'une struct */
};
#ifdef IM1
#define types ((struct type *)0xBC20)  /* dans la banque des symboles, après eux */
#else
struct type types[NTYP];
#endif
int ntyp;
struct type *tvoid, *tint, *tuns, *tchr;

/* ---- symboles ---- */
enum { S_CLE = 1, S_MAC, S_CST, S_TYP, S_VAR, S_FUN, S_INT, S_LOC, S_TAB, S_CHP, S_TAG };
struct sym {
    int k;
    struct type *t;
    int v;                         /* valeur, registre virtuel, décalage */
    struct nom *n;
    struct sym *o;                 /* symbole de même nom qu'il cache */
    struct sym *x;                 /* champ suivant */
    int a;                         /* étiquette de la variable ; fonction : 1 = écrite */
    int c;                         /* fonction : registres détruits */
};

/* Adresses symboliques des instructions : > 0 numéro de symbole, < 0 étiquette L<n>. Les
   premiers numéros désignent des zones de la pile, placées quand la fonction est finie. */
enum { Z_ARG4 = 1, Z_REJ, Z_SCA, Z_TAB, Z_ENT, Z_VAR, NZONE };

/* ---- arbre d'une expression ---- */
struct node {
    int op;
    struct type *t;
    struct node *l, *r;
    int v, s;
};

/* ---- instructions ---- */
struct ins {
    int op;                        /* 0 à 7 ALU, 8 à 15 MUL et DIV, puis ci-dessous */
    int d, a, b;                   /* registres : 0 à 7 vrais, 8 et plus virtuels */
    int s, v;                      /* adresse ou constante */
    struct ins *n, *p;
};
enum {
    ADD, SUB, AND, OR, XOR, SLL, SRL, SRA, MUL, MULHU, MULH, DIVU = 12, REMU, DIV, REM,
    ADDI, LW, SW, LI, MOV,
    BR, SET = BR + 10,             /* + condition */
    B = SET + 10, LAB, CALL, RET, JR, JT, ASM, LBEG, LEND, DEB, TAIL,
    LWX, SWX,                      /* ISA v1.2, mis seulement juste avant d'écrire le texte */
    /* seulement dans l'arbre */
    N_VAR = 60, N_MEM, N_AFF, N_OPA, N_POST, N_CALL, N_COND, N_ET, N_OU, N_NON, N_VIRG, N_GFX
};
enum { EQ, NE, LT, GE, LTU, GEU, GT, LE, GTU, LEU };

#ifdef IM1
#define syms ((struct sym *)0xA000)
#define inss ((struct ins *)0xC000)
#ifdef DEBOG
int vk[NV], vs[NV], vv[NV];        /* en RAM : ccg a la place des passes d'optimisation qu'il ne fait pas */
#else
#define vk ((int *)0xDA00)
#define vs ((int *)0xDC00)
#define vv ((int *)0xDE00)
#endif
void b0(int n) { *(int *)0xF060 = n; }
void b1(int n) { *(int *)0xF061 = n; }
#else
struct sym syms[NSYM];
struct ins inss[NINS];
int vk[NV], vs[NV], vv[NV];
void b0(int n) {}
void b1(int n) {}
#endif
#ifdef IM1
enum { sans = 0 };
#else
int sans;                          /* -x n : passes à sauter, pour chercher une faute de cc */
#endif
struct node nods[NNOD];
int isa12 = 1;                     /* 0 = ancien cœur, ISA v1.1 (option -a) */
int nsym, nlocs;                   /* symboles globaux vers le haut, locaux vers le bas */
int nnod;
int nlab;                          /* étiquettes données dans tout le programme */

int w16(int v) {                   /* ramène à 16 bits signés */
#ifdef IM1
    return v;
#else
    return ((v & 0xFFFF) ^ 0x8000) - 0x8000;
#endif
}

/* ---- sortie ---- */
void finmots(void);
int sect;                          /* section en cours : 'o', 'n', 'a', 's' */

void sors(char *s) { while (*s) ecrire(*s++); }
void sorn(int n) {
    unsigned u;
    u = n & 0xFFFF;
    if (n < 0) { ecrire('-'); u = (0 - u) & 0xFFFF; }
    if (u > 9) sorn(u / 10);
    ecrire('0' + u % 10);
}
void sornom(struct nom *n) {       /* le nom précédé de _ */
    int i, *p;
    b0(B_NOM);
    p = txt + n->tx;
    ecrire('_');
    for (i = 0; i < p[0]; i++) ecrire(i & 1 ? p[1 + (i >> 1)] >> 8 : p[1 + (i >> 1)] & 255);
    b0(B_SYM);
}
void sorsym(int s, int v) {        /* adresse symbolique + v */
    if (s < 0) { ecrire('L'); sorn(-s); }
    else if (s == Z_VAR) sors("__v");
    else if (s) sornom(syms[s].n);
    if (v || !s) {
        if (s && v > 0) ecrire('+');
        sorn(v);
    }
}
void section(int c) {
    finmots();
    if (sect != c) {
        sect = c;
        sors(c == 'o' ? ".code\n" : c == 'n' ? ".const\n" : c == 'a' ? ".data\n" : ".bss\n");
    }
}

#include "cclex.c"
#include "ccexp.c"
#include "ccgen.c"
#include "ccopt.c"
#include "ccreg.c"
#include "ccsor.c"
#include "ccdecl.c"

int adr(char *s) {
    int i;
    for (i = 0; *s && i < 8; i++) id[i] = *s++;
    id[i] = 0;
    nombre(id);
    return nbv;
}

int memenom(char *a, char *b) {    /* même nom de fichier, sans regarder les majuscules (FAT32) */
    int x, y;
    do {
        x = *a++; y = *b++;
        if (x >= 'a' && x <= 'z') x -= 32;
        if (y >= 'a' && y <= 'z') y -= 32;
        if (x != y) return 0;
    } while (x);
    return 1;
}

int main(int argc, char **argv) {
    int i, c;
    char *a, *sortie, *dep, *org, *dat;
    a = sortie = org = dat = 0;
    dep = "crt0.s";
    b1(B_INS);
    for (i = 1; i < argc; i++) {
        c = argv[i][0] == '-' ? argv[i][1] : 0;
        if (!c) {
            if (a) { aff("cc : un seul .c (sortie : -o)\n"); return 1; }
            a = argv[i];
        }
        else if (c == 'c') comment = 1;
        else if (c == 'a') isa12 = 0;
        else if (i + 1 < argc) {
            i++;
            if (c == 't') org = argv[i];
            else if (c == 'd') dat = argv[i];
            else if (c == 's') dep = argv[i];
            else if (c == 'o') sortie = argv[i];
#ifndef IM1
            else if (c == 'I' && ndos < 9) dossier[ndos++] = argv[i];
            else if (c == 'x') sans = atoi(argv[i]);
#endif
        }
    }
    if (!a) { aff("usage : cc [-c] [-a] [-t code] [-d variables] [-s depart.s] [-o sortie.s] programme.c\n"); return 1; }
    copnom(fnom[0], a, 0);
    if (sortie) copnom(fsor, sortie, 0); else copnom(fsor, a, ".s");
    if (memenom(fsor, fnom[0]) || memenom(fsor, dep)) { aff(fsor); aff(" : c'est une entree\n"); return 1; }
    if (!ouvrir(fnom[0])) erreur("fichier introuvable");
    if (!creer(fsor)) erreur("ecriture impossible");
    fscree = 1;
    if (org) { sors(".org "); sorn(w16(adr(org))); ecrire('\n'); }
    if (dat) { sors(".dorg "); sorn(w16(adr(dat))); ecrire('\n'); }
    sect = 'o';
    sors(".include \""); sors(dep); sors("\"\n");
    debut();
    programme();
    if (!fermer()) erreur("ecriture impossible");
    return 0;
}
