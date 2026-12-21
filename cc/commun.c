/* commun.c : ce que cc.c et as.c partagent : fichiers, lecture par lignes,
   #include et .include, messages d'erreur, table des noms.

   Le même source sert sur le Mac (clang) et sur l'IM-1 (cc). Sur le Mac un int
   fait 32 bits : partout où un calcul peut dépasser 16 bits, w16() le ramène. */

#ifdef IM1
#include "libc.h"
#define NFIC 14                    /* noms 8.3 */
#else
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define NFIC 300
#endif

enum { LMAX = 320, NINC = 6 };

int ln[LMAX + 2];                  /* la ligne en cours, un caractère par case, finie par 0 */
int lig;                           /* son numéro */
char fnom[NINC][NFIC];             /* fichiers ouverts, du premier au dernier inclus */
int flig[NINC];                    /* où on en était dans chacun (numéro de ligne) */
int fp;                            /* niveau d'inclusion */
char fsor[NFIC];                   /* fichier produit */
int fscree;                        /* 1 = le fichier produit est ouvert */

#ifndef IM1
/* Le Mac imite les fonctions de fichiers de la bibliothèque de l'IM-1 :
   un seul fichier lu et un seul écrit à la fois. */
FILE *fe, *fs;
char *dossier[9];                  /* où chercher un fichier inclus : -I */
int ndos;

int ouvrir(char *nom) {
    char ch[2 * NFIC];
    int i;
    if (fe) fclose(fe);
    fe = fopen(nom, "rb");
    for (i = 0; !fe && i < ndos; i++) {
        snprintf(ch, sizeof ch, "%s/%s", dossier[i], nom);
        fe = fopen(ch, "rb");
    }
    return fe != 0;
}
int lire(void) {
    int c;
    do c = getc(fe); while (c == 13);
    return c;
}
int creer(char *nom) { fs = fopen(nom, "wb"); return fs != 0; }
int ecrire(int c) { putc(c, fs); return 1; }
int fermer(void) { return !fclose(fs); }
int supprimer(char *nom) { return !remove(nom); }
#endif

void aff(char *s) { while (*s) putchar(*s++); }

void affn(int n) {
    if (n > 9) affn(n / 10);
    putchar('0' + n % 10);
}

void abandon(void) {               /* le fichier à moitié écrit est effacé */
    if (fscree) { fermer(); supprimer(fsor); }
    exit(1);
}

/* Erreur : fichier:ligne: message, puis arrêt. */
void ou(void) { aff(fnom[fp]); putchar(':'); affn(lig); aff(": "); }
void erreur(char *m) {
    ou(); aff(m); putchar('\n');
    abandon();
}

/* ---- lecture par lignes ---- */

/* Copie un nom de fichier ; ext != 0 : remplace l'extension. */
void copnom(char *d, char *s, char *ext) {
    char *p, *f;
    p = d; f = 0;
    while (*s) {
        if (p == d + NFIC - 1) erreur("nom de fichier trop long");
        if (*s == '.') f = p;
        if (*s == '/') f = 0;
        *p++ = *s++;
    }
    if (ext) {
        if (f) p = f;
        if (p > d + NFIC - 5) erreur("nom de fichier trop long");
        while (*ext) *p++ = *ext++;
    }
    *p = 0;
}

int lligne(void) {                 /* une ligne du fichier ouvert ; 0 = fin */
    int c, *p, *f;
    c = lire();
    if (c < 0) return 0;
    p = ln; f = ln + LMAX;
    lig++;
    while (c >= 0 && c != 10) {
        if (p == f) erreur("ligne trop longue");
        *p++ = c;
        c = lire();
    }
    *p = 0;
    return 1;
}

/* Ligne suivante, à travers les fichiers inclus. La lecture ne sait pas se placer dans
   un fichier : au retour d'une inclusion on rouvre et on relit jusqu'au bon endroit. */
int ligne(void) {
    int n;
    while (!lligne()) {
        if (!fp) return 0;
        fp--;
        if (!ouvrir(fnom[fp])) erreur("fichier introuvable");
        n = flig[fp];
        lig = 0;
        while (lig < n) lligne();
    }
    return 1;
}

void inclure(char *nom) {
    flig[fp] = lig;
    if (fp == NINC - 1) erreur("trop de fichiers inclus");
    fp++;
    copnom(fnom[fp], nom, 0);
    if (!ouvrir(nom)) {
        fp--;
        ou(); aff("fichier introuvable : "); aff(nom); putchar('\n');
        abandon();
    }
    lig = 0;
}

/* ---- table des noms ---- */

/* Chaque nom différent n'existe qu'une fois. Son texte est rangé deux caractères par case. */
struct nom {
    struct nom *suiv;              /* suivant dans la même case de hachage */
    int tx;                        /* début du texte dans txt[] ; premier mot = longueur */
#ifdef AS
    int val;                       /* valeur de l'étiquette */
    int k;                         /* numéro d'instruction ou de directive (0 = aucune) */
    int def;                       /* 1 = définie */
    int ck;                        /* morceau qui la définit */
    int vu;                        /* dernier morceau qui l'a citée */
#else
    struct sym *s;                 /* symbole visible sous ce nom, 0 = aucun */
#endif
};

enum { NHACH = 256 };
struct nom *hach[NHACH];

/* L'appelant fixe MAXNOM, MAXTXT et, pour l'IM-1, l'adresse des tables en SDRAM. */
#ifdef IM1
#define noms ((struct nom *)0xA000)
#else
struct nom noms[MAXNOM];
#endif
#ifdef TXTADR
#define txt ((int *)TXTADR)
#else
int txt[MAXTXT];
#endif
int id[34], idl;                   /* le dernier nom lu et sa longueur */
int nnom, ntxt;

/* Trouve le nom qui est dans id[] ; le crée s'il est nouveau. */
struct nom *cherche(void) {
    int h, i, w, *p;
    struct nom *n;
    h = idl;
    for (i = 0; i < idl; i++) h = (h * 5 + id[i]) & 0x7FF;
    h = (h ^ h >> 5) & (NHACH - 1);
    id[idl] = 0;
    w = (idl + 1) >> 1;
    for (i = 0; i < w; i++) id[i] = id[i + i] | id[i + i + 1] << 8;
    for (n = hach[h]; n; n = n->suiv) {
        p = txt + n->tx;
        if (*p++ == idl) {
            i = 0;
            while (i < w && p[i] == id[i]) i++;
            if (i == w) return n;
        }
    }
    if (nnom == MAXNOM || ntxt + w >= MAXTXT) erreur("trop de noms");
    n = noms + nnom++;
#ifdef AS
    n->val = n->k = n->def = n->ck = n->vu = 0;
#else
    n->s = 0;
#endif
    n->suiv = hach[h];
    hach[h] = n;
    n->tx = ntxt;
    txt[ntxt++] = idl;
    for (i = 0; i < w; i++) txt[ntxt++] = id[i];
    return n;
}

int lettre(int c) {
    return (c | 32) >= 'a' && (c | 32) <= 'z' || c == '_';
}
int chiffre(int c) { return c >= '0' && c <= '9'; }

/* Lit un nom dans id[] ; rend l'adresse du caractère qui suit. */
int *lirenom(int *p) {
    int n;
    n = 0;
    while (lettre(*p) || chiffre(*p)) {
        if (n == 32) erreur("nom trop long");
        id[n++] = *p++;
    }
    idl = n;
    return p;
}

/* Lit un nombre : décimal, 0x, 0b. Résultat dans nbv, sur 16 bits. */
int nbv, nbhex;
int *nombre(int *p) {
    int c, b;
    unsigned v;
    b = 10; v = 0; nbhex = 0;
    if (*p == '0') {
        c = p[1] | 32;
        if (c == 'x') b = 16;
        if (c == 'b') b = 2;
        if (b != 10) { p += 2; nbhex = 1; }
    }
    while (1) {
        c = *p;
        if (chiffre(c)) c -= '0';
        else if (lettre(c)) c = (c | 32) - 'a' + 10;
        else break;
        if (c == 30) break;        /* suffixe u du C */
        if (c >= b) erreur("nombre invalide");
        if (b == 10 && (v > 6553 || v == 6553 && c > 5)) erreur("nombre trop grand");
        v = (v * b + c) & 0xFFFF;
        p++;
    }
    nbv = v;
    return p;
}
