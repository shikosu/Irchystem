/* API8.c : le pilote du banc du Terminal (contrat 08 §8) : appelle les fonctions 36 à 56 du noyau sur ordre reçu par l'UART, comme API6 pour 26 à 33.
   Une commande = une ligne de deux lettres puis des arguments ; chaque commande finie écrit « @API8 OK ». Les réponses sont « @API8 CODE valeurs... ».
   Les octets sont écrits en hexadécimal (2 chiffres) ; « - » veut dire « rien ». Une fonction dont l'entrée de la table vaut 0 n'est PAS appelée
   (appeler l'adresse 0 relancerait le moniteur) : « @API8 ABSENT n ».
     LA lien nom ligne   lancer_avec                  LE p max      lire_enfant            VE p hex | VE p -1   vers_enfant      VF p n   n octets a, b, c...
     FE p                fin_enfant                   DE p          detacher               MP                   ma_place
     IP p                info_place                   TE p force    terminer               ML                   memoire_libre (max 8)
     MN max              memoire_libre(t, max) : @API8 MN rendu t0..t7 (cases non écrites : 30583)
     DD                  depuis_depart                VR            version                LL nom               lancer
     AR max              lire_arguments (les miens)   VP hex        vers_parent            LP max               lire_parent
     RN de vers          renommer                     FO op chemin  fichier_op             LS chemin | LS -     lister n = 0, 1... jusqu'à 0
     LN chemin n         un seul appel de lister      PC            place_carte jusqu'à 0  RM adresse          un mot de la RAM
     FR n   FW hex   FX  FS  CR nom   OU nom   SU nom     flux du moniteur par libc (lire, ecrire, fermer, creer, ouvrir, supprimer ; FS : somme de contrôle jusqu'à la fin)
     W (fenetres)  H h m s  T  M  N  Q                                                                                                                 */
#include "irx8.h"
/*LIBC*/
#include "libc.h"
/*FINLIBC*/
char ligne[210]; int nl;
char nom[24]; char nom2[24]; char buf[540]; int tab[48]; int code;

void rep(char *c) { ps("@API8 "); ps(c); }
void pf(char *s, int n) { rep(s); pc(' '); pn(n); pc('\n'); }
int ent(char **p) {                       /* entier décimal (signé) à la position *p ; saute les espaces */
    int v = 0, neg = 0;
    while (**p == 32) (*p)++;
    if (**p == 45) { neg = 1; (*p)++; }
    while (**p >= 48 && **p <= 57) { v = v * 10 + (**p - 48); (*p)++; }
    return neg ? 0 - v : v;
}
void mot(char **p, char *d) {             /* le mot suivant (sans espace) dans d */
    int i = 0;
    while (**p == 32) (*p)++;
    while (**p && **p != 32 && i < 22) { d[i++] = **p; (*p)++; }
    d[i] = 0;
}
int hexv(int c) { if (c >= 48 && c <= 57) return c - 48; if (c >= 65 && c <= 70) return c - 55; if (c >= 97 && c <= 102) return c - 87; return 0 - 1; }
int dehex(char *p, char *d, int max) {
    int n = 0, a, b;
    while (n < max) {
        a = hexv(p[0]); if (a < 0) break;
        b = hexv(p[1]); if (b < 0) break;
        d[n++] = a * 16 + b; p += 2;
    }
    return n;
}
void enhex(char *s, int n) { int i; for (i = 0; i < n; i++) ph2(s[i]); if (n <= 0) pc('-'); }
void vide3(char *d) { if (d[0] == 45 && !d[1]) d[0] = 0; }    /* « - » : la chaîne vide */

/* l'indice de la table de la commande (0 : pas une fonction de la table) */
int indice(int k, int k2) {
    int c = k * 256 + k2;
    if (c == 0x4C41) return 36;       /* LA */
    if (c == 0x4152) return 37;       /* AR */
    if (c == 0x4D50) return 38;       /* MP */
    if (c == 0x4950) return 39;       /* IP */
    if (c == 0x5445) return 40;       /* TE */
    if (c == 0x4D4C || c == 0x4D4E) return 41;   /* ML MN */
    if (c == 0x4444) return 42;       /* DD */
    if (c == 0x5650) return 43;       /* VP */
    if (c == 0x4C45) return 44;       /* LE */
    if (c == 0x5645 || c == 0x5646) return 45;   /* VE VF */
    if (c == 0x4C50) return 46;       /* LP */
    if (c == 0x4645) return 47;       /* FE */
    if (c == 0x4445) return 48;       /* DE */
    if (c == 0x464F) return 49;       /* FO */
    if (c == 0x4C53 || c == 0x4C4E) return 50;   /* LS LN */
    if (c == 0x524E) return 51;       /* RN */
    if (c == 0x5043) return 52;       /* PC */
    return 0;
}

int c_prog(int c, char *p) {
    int a, b, r, i;
    if (c == 0x4C41) {                                  /* LA lien nom ligne... : la ligne = ce qui suit UNE espace après le nom */
        a = ent(&p); mot(&p, nom);
        if (*p == 32) p++;
        pf("LA", NK->lancer_avec(nom, p, a));
    } else if (c == 0x4C4C) { mot(&p, nom); pf("LL", NK->lancer(nom)); }
    else if (c == 0x4C45) {                             /* LE p max */
        a = ent(&p); b = ent(&p);
        if (b > 520) b = 520;
        r = NK->lire_enfant(a, buf, b);
        rep("LE "); pn(r); pc(' '); enhex(buf, r); pc('\n');
    } else if (c == 0x5645) {                           /* VE p hex | VE p -1 */
        a = ent(&p);
        while (*p == 32) p++;
        if (*p == 45) r = NK->vers_enfant(a, buf, 0 - 1);
        else { b = dehex(p, buf, 100); r = NK->vers_enfant(a, buf, b); }
        pf("VE", r);
    } else if (c == 0x5646) {                           /* VF p n : n octets 'a' + i % 26 */
        a = ent(&p); b = ent(&p);
        if (b > 520) b = 520;
        for (i = 0; i < b; i++) buf[i] = 97 + i % 26;
        pf("VF", NK->vers_enfant(a, buf, b));
    } else if (c == 0x4645) {                           /* FE p */
        a = ent(&p); code = 12345;
        r = NK->fin_enfant(a, &code);
        rep("FE "); pn(r); pc(' '); pn(code); pc('\n');
    } else if (c == 0x4445) { NK->detacher(ent(&p)); }
    else if (c == 0x4D50) pf("MP", NK->ma_place());
    else if (c == 0x4950) {                             /* IP p : nom et les 5 mots */
        a = ent(&p);
        nom[0] = 0; for (i = 0; i < 5; i++) tab[i] = 30583;
        r = NK->info_place(a, nom, tab);
        rep("IP "); pn(r); pc(' '); ps(nom[0] ? nom : "-");
        for (i = 0; i < 5; i++) { pc(' '); pn(tab[i]); }
        pc('\n');
    } else if (c == 0x5445) { a = ent(&p); b = ent(&p); pf("TE", NK->terminer(a, b)); }
    else return 0;
    return 1;
}

int c_sys(int c, char *p) {
    int a, r, i;
    if (c == 0x4D4C || c == 0x4D4E) {                   /* ML : max 8 ; MN max */
        a = c == 0x4D4C ? 8 : ent(&p);
        for (i = 0; i < 8; i++) tab[i] = 30583;
        r = NK->memoire_libre(tab, a);
        rep("ML "); pn(r);
        for (i = 0; i < 8; i++) { pc(' '); pn(tab[i]); }
        pc('\n');
    } else if (c == 0x4444) {
        for (i = 0; i < 4; i++) tab[i] = 30583;
        NK->depuis_depart(tab);
        rep("DD"); for (i = 0; i < 4; i++) { pc(' '); pn(tab[i]); } pc('\n');
    } else if (c == 0x5652) { rep("VR "); ph(NK->version()); pc('\n'); }
    else if (c == 0x4152) {                             /* AR max : mes arguments */
        a = ent(&p);
        for (i = 0; i < 30; i++) buf[i] = 1;
        r = NK->lire_arguments(buf, a);
        i = 0; while (i < 30 && buf[i] != 1 && buf[i]) i++;
        rep("AR "); pn(r); pc(' '); enhex(buf, i); pc(' '); pn(buf[a]); pc('\n');
    } else if (c == 0x5650) {                           /* VP hex */
        a = dehex(p + 1, buf, 100);
        pf("VP", NK->vers_parent(buf, a));
    } else if (c == 0x4C50) {                           /* LP max */
        a = ent(&p);
        r = NK->lire_parent(buf, a);
        rep("LP "); pn(r); pc(' '); enhex(buf, r); pc('\n');
    } else return 0;
    return 1;
}

int c_fich(int c, char *p) {
    int a, r, i, n;
    if (c == 0x524E) { mot(&p, nom); mot(&p, nom2); pf("RN", NK->renommer(nom, nom2)); }          /* RN de vers */
    else if (c == 0x464F) {                                                                    /* FO op chemin */
        a = ent(&p); mot(&p, nom); vide3(nom);
        for (i = 0; i < 3; i++) tab[i] = 30583;
        r = NK->fichier_op(a, nom, tab);
        rep("FO "); pn(r);
        for (i = 0; i < 3; i++) { pc(' '); ph(tab[i]); }
        pc('\n');
    } else if (c == 0x4C53) {                                                                  /* LS chemin : lister jusqu'à 0 */
        mot(&p, nom2); vide3(nom2);
        n = 0; r = 1;
        while (n < 600) {
            r = NK->lister(nom2, n, nom, tab);
            if (r != 1) break;
            rep("LS "); pn(n); pc(' '); ps(nom); pc(' '); ph(tab[0]); pc(' '); ph(tab[1]); pc(' '); ph(tab[2]); pc('\n');
            n++;
        }
        rep("LSFIN "); pn(n); pc(' '); pn(r); pc('\n');
    } else if (c == 0x4C4E) {                                                                  /* LN chemin n */
        mot(&p, nom2); vide3(nom2); a = ent(&p);
        nom[0] = 0;
        for (i = 0; i < 3; i++) tab[i] = 30583;
        r = NK->lister(nom2, a, nom, tab);
        rep("LN "); pn(r); pc(' '); ps(nom[0] ? nom : "-");
        for (i = 0; i < 3; i++) { pc(' '); ph(tab[i]); }
        pc('\n');
    } else if (c == 0x5043) {                                                                  /* PC : place_carte jusqu'à 0 */
        n = 0; r = 1;
        for (i = 0; i < 5; i++) tab[i] = 30583;
        while (r == 1 && n < 4000) { r = NK->place_carte(tab); n++; }
        rep("PC "); pn(n); pc(' '); pn(r);
        for (i = 0; i < 4; i++) { pc(' '); ph(tab[i]); }
        pc(' '); pn(tab[4]); pc('\n');
    } else return 0;
    return 1;
}

int c_div(int c, char *p) {
    int a, b, r, i, n;
    if (c == 0x524D) { a = ent(&p); rep("RM "); pn(a); pc(' '); ph(*(unsigned *)a); pc('\n'); }          /* RM adresse */
    else if (c == 0x5700) {                                                                    /* W : fenetres */
        r = NK->fenetres(tab, 40);
        pf("W", r);
        for (i = 0; i < r; i++) { ps("@API8 WF "); pn(i); for (b = 0; b < 6; b++) { pc(' '); pn(tab[6 * i + b]); } pc('\n'); }
    }
    else if (c == 0x4800) { a = ent(&p); b = ent(&p); r = ent(&p); NK->regler_heure(a, b, r); }
    else if (c == 0x5400) { NK->heure(&a, &b, &r); ps("@API8 T "); pn(a); pc(' '); pn(b); pc(' '); pn(r); pc('\n'); }
    else if (c == 0x4D00) pf("M", NK->ms());
    else if (c == 0x4E00) pf("N", 0 - 1);
    else if (c == 0x5100) NK->quitter(0);
    /*LIBC*/
    else if (c == 0x4652) {                                                                    /* FR n : n octets du flux de lecture (lire) */
        a = ent(&p); if (a > 500) a = 500;
        for (i = 0; i < a; i++) { r = lire(); if (r < 0) break; buf[i] = r; }
        rep("FR "); pn(i); pc(' '); enhex(buf, i); pc('\n');
    } else if (c == 0x4657) {                                                                  /* FW hex : écrire */
        a = dehex(p + 1, buf, 100); r = 1;
        for (i = 0; i < a; i++) r = ecrire(buf[i]);
        rep("FW "); pn(a); pc(' '); pn(r); pc('\n');
    } else if (c == 0x4658) pf("FX", fermer());
    else if (c == 0x4653) {                                                                    /* FS : somme de Fletcher des octets jusqu'à la fin (CR retirés) */
        a = 0; b = 0; i = 0; n = 0;
        while ((r = lire()) >= 0) { a = (a + r) & 0xFFFF; b = (b + a) & 0xFFFF; i = (i + 1) & 0xFFFF; if (i == 0) n++; }
        rep("FS "); pn(n); pc(' '); ph(i); pc(' '); ph(a); pc(' '); ph(b); pc('\n');
    }
    else if (c == 0x4352) { mot(&p, nom); pf("CR", creer(nom)); }
    else if (c == 0x4F55) { mot(&p, nom); pf("OU", ouvrir(nom)); }
    else if (c == 0x5355) { mot(&p, nom); pf("SU", supprimer(nom)); }
    /*FINLIBC*/
    else return 0;
    return 1;
}

void commande(void) {
    int c = ligne[0] * 256 + ligne[1], x, ok;
    char *p = ligne + 2;
    if (ligne[1] == 0 || ligne[1] == 32) { c = ligne[0] * 256; p = ligne + 1; }      /* commande d'une lettre */
    x = indice(ligne[0], ligne[1]);
    if (x && *(int *)(0x1040 + x) == 0) pf("ABSENT", x);
    else {
        ok = c_prog(c, p);
        if (!ok) ok = c_sys(c, p);
        if (!ok) ok = c_fich(c, p);
        if (!ok) ok = c_div(c, p);
        if (!ok) { ps("@API8 INCONNU "); ps(ligne); pc('\n'); }
    }
    ps("@API8 OK\n");
}
int main() {
    struct evt e; int f, c;
    f = NK->fenetre("API8", 220, 60);
    pf("OUVERT", f);
    NK->effacer(f, 0xFFFF);
    NK->texte(f, 8, 8, "API8 36-56", 0, 0xF81F);
    NK->montrer(f);
    NK->images(f, 1);
    nl = 0;
    while (1) {
        NK->evenement(-1, &e);
        if (e.type == E_FERMER) { pf("FIN", 3); return 3; }
        while (UST & 1) {
            c = UDA;
            if (c == 10 || c == 13) { if (nl) { ligne[nl] = 0; commande(); nl = 0; } }
            else if (nl < 205) ligne[nl++] = c;
        }
    }
}
