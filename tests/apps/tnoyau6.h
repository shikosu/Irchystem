/* tnoyau.h : MA déclaration de la table du noyau, d'après les contrats 05 §6 et 06 §1 seuls (entrées 0 à 33).
   Chaque entrée est un mot à l'adresse 0x1040 + indice ; on l'appelle par pointeur de fonction. */
#ifndef TNOYAU6_H
#define TNOYAU6_H

struct evt { int type, f, x, y, boutons, touche, mods; };

struct noyau {
    int (*version)();      /*  0 */
    int (*fenetre)();      /*  1 (titre, large, haut) */
    int (*fermer_fenetre)();/*  2 (f) */
    int (*titre)();        /*  3 (f, s) */
    int (*placer)();       /*  4 (f, x, y) */
    int (*evenement)();    /*  5 (f, struct evt *) */
    int (*images)();       /*  6 (f, oui) */
    int (*montrer)();      /*  7 (f) */
    int (*effacer)();      /*  8 (f, c) */
    int (*rect)();         /*  9 (f, x, y, l, h, c) */
    int (*ligne)();        /* 10 (f, x0, y0, x1, y1, c) */
    int (*texte)();        /* 11 (f, x, y, s, encre, papier) */
    int (*copie)();        /* 12 (f, sx, sy, l, h, x, y) */
    int (*cible)();        /* 13 */
    int (*place)();        /* 14 */
    int (*ms)();           /* 15 */
    int (*lancer)();       /* 16 (nom) */
    int (*quitter)();      /* 17 (code) */
    int (*banque)();       /* 18 */
    int (*ecran_large)();  /* 19 */
    int (*ecran_haut)();   /* 20 */
    int (*carte)();        /* 21 */
    int (*sommets)();      /* 22 */
    int (*matrice)();      /* 23 */
    int (*sommet)();       /* 24 */
    int (*lignes)();       /* 25 */
    int (*dossier)();      /* 26 (n, nom, int *taille) */
    int (*outil)();        /* 27 (ligne, sortie, max) */
    int (*heure)();        /* 28 (int *h, int *m, int *s) */
    int (*regler_heure)(); /* 29 (h, m, s) */
    int (*bureau)();       /* 30 */
    int (*aller_bureau)(); /* 31 (n) */
    int (*fenetres)();     /* 32 (int *t, max) */
    int (*envoyer)();      /* 33 (f, n) */
};
#define NK ((struct noyau *)0x1040)

#define E_FERMER 1
#define E_IMAGE 2
#define E_BOUGE 3
#define E_APPUI 4
#define E_LACHE 5
#define E_TOUCHE 6
#define E_ACTIVE 7
#define E_INACTIVE 8

/* ma sortie sur l'UART : une ligne par message, préfixe '@' */
#define UST (*(unsigned *)0xF040)
#define UDA (*(unsigned *)0xF041)
void pc(int c) { while (!(UST & 2)) ; UDA = c; }
void ps(char *s) { while (*s) pc(*s++); }
void pn(int n) {                       /* entier décimal signé */
    char b[8]; int i = 0;
    if (n < 0) { pc('-'); n = 0 - n; }
    if (n == 0) { pc('0'); return; }
    while (n) { b[i++] = '0' + n % 10; n = n / 10; }
    while (i) pc(b[--i]);
}
void pe(char *nom, struct evt *e) {    /* @NOM type f x y boutons touche mods */
    pc('@'); ps(nom);
    pc(' '); pn(e->type); pc(' '); pn(e->f); pc(' '); pn(e->x); pc(' '); pn(e->y);
    pc(' '); pn(e->boutons); pc(' '); pn(e->touche); pc(' '); pn(e->mods); pc('\n');
}
#endif
