/* irx8.h : MA déclaration de la table du noyau, d'après les contrats 05 §6, 06 §1, 07 (34 et 35) et 08 §2.1 (36 à 56) seuls : entrées 0 à 56.
   Chaque entrée est un mot à l'adresse 0x1040 + indice ; on l'appelle par pointeur de fonction (comme tests/apps/tnoyau6.h, qu'elle étend).
   Pas de lib/irx.h : un banc qui recopie le code ne prouve rien. */
#ifndef IRX8_H
#define IRX8_H

struct evt { int type, f, x, y, boutons, touche, mods; };

struct noyau {
    int (*version)();        /*  0 */
    int (*fenetre)();        /*  1 (titre, large, haut) */
    int (*fermer_fenetre)(); /*  2 (f) */
    int (*titre)();          /*  3 (f, s) */
    int (*placer)();         /*  4 (f, x, y) */
    int (*evenement)();      /*  5 (f, struct evt *) */
    int (*images)();         /*  6 (f, oui) */
    int (*montrer)();        /*  7 (f) */
    int (*effacer)();        /*  8 (f, c) */
    int (*rect)();           /*  9 (f, x, y, l, h, c) */
    int (*ligne)();          /* 10 (f, x0, y0, x1, y1, c) */
    int (*texte)();          /* 11 (f, x, y, s, encre, papier) */
    int (*copie)();          /* 12 (f, sx, sy, l, h, x, y) */
    int (*cible)();          /* 13 */
    int (*place)();          /* 14 */
    int (*ms)();             /* 15 */
    int (*lancer)();         /* 16 (nom) */
    int (*quitter)();        /* 17 (code) */
    int (*banque)();         /* 18 */
    int (*ecran_large)();    /* 19 */
    int (*ecran_haut)();     /* 20 */
    int (*carte)();          /* 21 */
    int (*sommets)();        /* 22 */
    int (*matrice)();        /* 23 */
    int (*sommet)();         /* 24 */
    int (*lignes)();         /* 25 */
    int (*dossier)();        /* 26 (n, nom, int *taille) */
    int (*outil)();          /* 27 (ligne, sortie, max) */
    int (*heure)();          /* 28 (int *h, int *m, int *s) */
    int (*regler_heure)();   /* 29 (h, m, s) */
    int (*bureau)();         /* 30 */
    int (*aller_bureau)();   /* 31 (n) */
    int (*fenetres)();       /* 32 (int *t, max) */
    int (*envoyer)();        /* 33 (f, n) */
    int (*tenue)();          /* 34 (code) */
    int (*souris)();         /* 35 (f, int *x, int *y) */
    int (*lancer_avec)();    /* 36 (nom, ligne, lien) */
    int (*lire_arguments)(); /* 37 (d, max) */
    int (*ma_place)();       /* 38 () */
    int (*info_place)();     /* 39 (p, nom, int *t) */
    int (*terminer)();       /* 40 (p, force) */
    int (*memoire_libre)();  /* 41 (int *t, max) */
    int (*depuis_depart)();  /* 42 (int *t) */
    int (*vers_parent)();    /* 43 (s, n) */
    int (*lire_enfant)();    /* 44 (p, d, max) */
    int (*vers_enfant)();    /* 45 (p, s, n) */
    int (*lire_parent)();    /* 46 (d, max) */
    int (*fin_enfant)();     /* 47 (p, int *code) */
    int (*detacher)();       /* 48 (p) */
    int (*fichier_op)();     /* 49 (op, chemin, int *t) */
    int (*lister)();         /* 50 (chemin, n, nom, int *t) */
    int (*renommer)();       /* 51 (de, vers) */
    int (*place_carte)();    /* 52 (int *t) */
    int (*changer_dossier)();/* 53 (chemin) */
    int (*dossier_courant)();/* 54 (d, max) */
    int (*creer_dossier)();  /* 55 (chemin) */
    int (*enlever_dossier)();/* 56 (chemin) */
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
void ph(int n) { int i, d; for (i = 12; i >= 0; i -= 4) { d = (n >> i) & 15; pc(d < 10 ? 48 + d : 55 + d); } }   /* 4 chiffres hexadécimaux */
void ph2(int n) { int d; d = (n >> 4) & 15; pc(d < 10 ? 48 + d : 55 + d); d = n & 15; pc(d < 10 ? 48 + d : 55 + d); }  /* 2 chiffres : un octet */
#endif
