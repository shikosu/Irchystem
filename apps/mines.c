/* mines.c : « Démineur » (rapport 32 §5). Trois grilles : 9 x 9 et 10 mines (touche 1), 16 x 16 et 40 (2), 30 x 16 et 99 (3).

   DISPOSITION (zone utile de 24 C x (32 + 24 R) : 216 x 248, 384 x 416, 720 x 416)
   Bandeau : rect(0, 0, L, 32) GRIS. Mines restantes (mines - drapeaux, peut être négatif) : rect(8, 6, 40, 20) NOIR, le nombre
   rvb(255,60,60) aligné à droite (dernier caractère fini à x = 44), en y = 8. Temps en secondes (999 au plus) : rect(L - 48, 6,
   40, 20) NOIR, pareil, dernier caractère fini à x = L - 12. Au milieu, NOIR, centré, y = 8 : « Gagné ! », « Perdu », « Pause ».
   Grille : la case (colonne c, rangée r) est le carré (24 c, 32 + 24 r, 24, 24).
   Fermée : fond GRIS, 2 px CLAIR en haut et à gauche, 2 px SOMBRE en bas et à droite.
   Ouverte : rvb(230,230,230), un trait SOMBRE en haut et à gauche (1 px). Chiffre 8 x 16 en (24 c + 8, 36 + 24 r) : 1
   rvb(0,0,220), 2 rvb(0,120,0), 3 rvb(210,0,0), 4 rvb(0,0,120), 5 rvb(130,40,0), 6 rvb(0,120,120), 7 NOIR, 8 SOMBRE.
   Drapeau (sur une case fermée) : mât NOIR rect(x + 12, y + 5, 2, 13), pied rect(x + 7, y + 18, 12, 2), fanion rvb(220,0,0)
   en trois bandes au gauche du mât, de (x + 6, y + 5) à (x + 11, y + 13).
   Mine : case ouverte, carré NOIR rect(x + 7, y + 7, 11, 11), pointes d'1 px en croix de x + 4 à x + 20 et de y + 4 à y + 20,
   un reflet BLANC 2 x 2 en (x + 9, y + 9). Celle qu'on a ouverte : fond rvb(230,40,40).
   Drapeau faux (partie perdue) : la case montre le drapeau barré d'une croix NOIRE de (x + 4, y + 4) à (x + 19, y + 19).

   JEU
   Gauche : ouvrir une case fermée sans drapeau ; sur un chiffre : ouvrir ses voisines. Droit : poser ou ôter un drapeau (permis
   avant le premier clic). Milieu : sur un chiffre, ouvrir ses voisines. Les voisines ne s'ouvrent que si le nombre de drapeaux
   autour est le chiffre ; celles qui ont un drapeau restent fermées.
   Les mines sont posées au premier clic d'ouverture, hors de la case cliquée et de ses voisines : on range les cases permises
   (par rangées), puis pour i = 0 à mines - 1 on échange la i-ième avec la (i + k)-ième, k = mulhu(g, restantes), avec
   g = 25173 g + 13849 (16 bits) refait à chaque tirage ; les mines sont les premières.
   Gagné : toutes les cases sans mine sont ouvertes (les drapeaux se posent sur les mines). Perdu : toutes les mines se
   montrent (sauf celles sous un drapeau, qui le gardent) et les drapeaux faux sont barrés.
   Le temps part au premier clic d'ouverture. Il s'arrête en pause (P, ou la fenêtre qui perd le clavier) ; P ou un clic dans
   la fenêtre le relance (le clic joue). N : nouvelle partie ; 1, 2, 3 : la grille (la fenêtre se recrée) ; Échap : quitter.
   « mines 7 » fixe la graine ; sinon elle vient de ms() au premier geste.

   La partie « règles » ne dépend pas de irx.h : un banc la compile avec ESSAI défini. */

#ifndef ESSAI
#include "irx.h"
#endif

/* ================= les règles ================= */

enum { MINE = 9, NMAX = 480, FERMEE = 0, OUVERTE = 1, DRAPEAU = 2, ATTENTE = 0, JEU = 1, PERDU = 2, GAGNE = 3 };

int autour[NMAX], vue[NMAX];               /* autour : les mines voisines (0 à 8), ou MINE ; vue : FERMEE, OUVERTE, DRAPEAU */
int pile[NMAX];                            /* les cases à zéro à déplier ; au tirage, les cases permises */
int nc, nr, ncases, nmines, etat, drapeaux, ouvertes, fatale;
unsigned graine = 1;

int hasard(int n) {
    graine = graine * 25173 + 13849;
    return mulhu(graine, n);
}

void nouvelle_partie(int niveau) {     /* 1, 2 ou 3 */
    int i;
    nc = niveau == 1 ? 9 : niveau == 2 ? 16 : 30;
    nr = niveau == 1 ? 9 : 16;
    nmines = niveau == 1 ? 10 : niveau == 2 ? 40 : 99;
    ncases = nc * nr;
    for (i = 0; i < NMAX; i++) { vue[i] = FERMEE; autour[i] = 0; }
    etat = ATTENTE;
    drapeaux = 0; ouvertes = 0; fatale = -1;
}

/* les voisines de i dans v (8 au plus) ; rend leur nombre */
int voisines(int i, int *v) {
    int x, y, a, b, n;
    x = i % nc; y = i / nc;
    n = 0;
    for (b = y - 1; b <= y + 1; b++)
        for (a = x - 1; a <= x + 1; a++)
            if (a >= 0 && a < nc && b >= 0 && b < nr && (a != x || b != y)) v[n++] = b * nc + a;
    return n;
}

void poser_mines(int premier) {
    int i, j, k, n, t, v[8], x, y;
    x = premier % nc; y = premier / nc;
    n = 0;
    for (i = 0; i < ncases; i++)
        if (abs(i % nc - x) > 1 || abs(i / nc - y) > 1) pile[n++] = i;
    for (i = 0; i < nmines; i++) {
        j = i + hasard(n - i);
        t = pile[i]; pile[i] = pile[j]; pile[j] = t;
        autour[pile[i]] = MINE;
    }
    for (i = 0; i < ncases; i++) {
        if (autour[i] == MINE) continue;
        k = voisines(i, v);
        while (k--) autour[i] += autour[v[k]] == MINE;
    }
}

/* ouvre la case i (fermée, sans drapeau), et toute la zone si elle n'a aucune mine autour ; sans récursion */
void decouvrir(int i) {
    int n, k, c, v[8];
    if (vue[i] != FERMEE) return;
    vue[i] = OUVERTE;
    if (autour[i] == MINE) {
        if (fatale < 0) fatale = i;
        etat = PERDU;
        return;
    }
    ouvertes++;
    if (autour[i]) return;
    n = 0;
    pile[n++] = i;                         /* une case n'y entre qu'une fois : elle est ouverte en y entrant */
    while (n) {
        k = voisines(pile[--n], v);
        while (k--) {
            c = v[k];
            if (vue[c] != FERMEE) continue;
            vue[c] = OUVERTE;
            ouvertes++;
            if (!autour[c]) pile[n++] = c;
        }
    }
}

void fin_eventuelle(void) {
    int i;
    if (etat != JEU || ouvertes != ncases - nmines) return;
    etat = GAGNE;
    for (i = 0; i < ncases; i++)
        if (autour[i] == MINE) vue[i] = DRAPEAU;
    drapeaux = nmines;
}

/* les voisines d'un chiffre, si le compte de drapeaux est bon */
void ouvrir_voisines(int i) {
    int k, n, d, v[8];
    if (etat != JEU || vue[i] != OUVERTE || !autour[i]) return;
    k = voisines(i, v);
    d = 0;
    for (n = 0; n < k; n++) d += vue[v[n]] == DRAPEAU;
    if (d != autour[i]) return;
    for (n = 0; n < k; n++) decouvrir(v[n]);
    fin_eventuelle();
}

void ouvrir_case(int i) {              /* le clic gauche */
    if (etat == ATTENTE) {
        if (vue[i] != FERMEE) return;
        poser_mines(i);
        etat = JEU;
    }
    if (etat != JEU) return;
    if (vue[i] == OUVERTE) { ouvrir_voisines(i); return; }
    decouvrir(i);
    fin_eventuelle();
}

void marquer(int i) {                  /* le clic droit */
    if (etat != ATTENTE && etat != JEU) return;
    if (vue[i] == OUVERTE) return;
    if (vue[i] == FERMEE) { vue[i] = DRAPEAU; drapeaux++; }
    else { vue[i] = FERMEE; drapeaux--; }
}

#ifndef ESSAI
/* ================= la fenêtre ================= */

enum { C = 24, Y0 = 32 };

int f = -1;
int niveau = 1, largeur, hauteur;
int pause, chrono, image_demandee, semee;
int secondes, milli;
unsigned t_prec;
int dessine_de[NMAX];                  /* ce que montre chaque case */
int sec_vues, mines_vues;

int couleur_chiffre(int n) {
    if (n == 1) return rvb(0, 0, 220);
    if (n == 2) return rvb(0, 120, 0);
    if (n == 3) return rvb(210, 0, 0);
    if (n == 4) return rvb(0, 0, 120);
    if (n == 5) return rvb(130, 40, 0);
    if (n == 6) return rvb(0, 120, 120);
    return n == 7 ? NOIR : SOMBRE;
}

/* n (de -999 à 999) dans un cadre noir de 40 x 20 */
void compteur(int x, int n) {
    char s[8], d[8];
    int i, k, neg;
    neg = n < 0;
    if (neg) n = 0 - n;
    i = 0;
    do { d[i++] = '0' + n % 10; n = n / 10; } while (n && i < 3);
    if (neg) d[i++] = '-';
    k = 0;
    while (i) s[k++] = d[--i];
    s[k] = 0;
    rect(f, x, 6, 40, 20, NOIR);
    texte(f, x + 36 - 8 * k, 8, s, rvb(255, 60, 60), TRANSPARENT);
}

void bandeau(void) {
    char *s;
    rect(f, 0, 0, largeur, Y0, GRIS);
    compteur(8, nmines - drapeaux);
    compteur(largeur - 48, secondes);
    s = etat == GAGNE ? "Gagn\xe9 !" : etat == PERDU ? "Perdu" : pause ? "Pause" : "";
    if (*s) texte(f, largeur / 2 - 4 * strlen(s), 8, s, NOIR, TRANSPARENT);
    sec_vues = secondes;
    mines_vues = nmines - drapeaux;
}

/* ce que doit montrer la case : 0 à 8 ouverte, 9 fermée, 10 drapeau, 11 mine, 12 mine ouverte, 13 drapeau faux */
int image_case(int i) {
    if (etat == PERDU) {
        if (i == fatale) return 12;
        if (vue[i] == DRAPEAU) return autour[i] == MINE ? 10 : 13;
        if (autour[i] == MINE) return vue[i] == OUVERTE ? 12 : 11;
    }
    if (vue[i] == DRAPEAU) return 10;
    if (vue[i] == FERMEE) return 9;
    return autour[i];
}

void dessine_case(int i) {
    int x, y, k;
    char s[2];
    x = i % nc * C; y = Y0 + i / nc * C;
    k = image_case(i);
    dessine_de[i] = k;
    if (k == 9 || k == 10 || k == 13) {
        rect(f, x, y, C, C, SOMBRE);
        rect(f, x, y, C - 2, C - 2, CLAIR);
        rect(f, x + 2, y + 2, C - 4, C - 4, GRIS);
        if (k == 9) return;
        rect(f, x + 12, y + 5, 2, 13, NOIR);
        rect(f, x + 7, y + 18, 12, 2, NOIR);
        rect(f, x + 9, y + 5, 3, 9, rvb(220, 0, 0));
        rect(f, x + 6, y + 7, 3, 5, rvb(220, 0, 0));
        rect(f, x + 4, y + 9, 2, 1, rvb(220, 0, 0));
        if (k == 13) {
            ligne(f, x + 4, y + 4, x + 19, y + 19, NOIR);
            ligne(f, x + 5, y + 4, x + 19, y + 18, NOIR);
            ligne(f, x + 19, y + 4, x + 4, y + 19, NOIR);
            ligne(f, x + 18, y + 4, x + 4, y + 18, NOIR);
        }
        return;
    }
    rect(f, x, y, C, C, SOMBRE);
    rect(f, x + 1, y + 1, C - 1, C - 1, k == 12 ? rvb(230, 40, 40) : rvb(230, 230, 230));
    if (k >= 11) {
        rect(f, x + 12, y + 4, 1, 17, NOIR);
        rect(f, x + 4, y + 12, 17, 1, NOIR);
        ligne(f, x + 6, y + 6, x + 18, y + 18, NOIR);
        ligne(f, x + 18, y + 6, x + 6, y + 18, NOIR);
        rect(f, x + 7, y + 7, 11, 11, NOIR);
        rect(f, x + 9, y + 9, 2, 2, BLANC);
    } else if (k) {
        s[0] = '0' + k; s[1] = 0;
        texte(f, x + 8, y + 4, s, couleur_chiffre(k), TRANSPARENT);
    }
}

void tout_dessiner(void) {
    int i;
    bandeau();
    for (i = 0; i < ncases; i++) dessine_case(i);
    montrer(f);
}

/* les cases qui ont changé, et le bandeau */
void retoucher(void) {
    int i;
    for (i = 0; i < ncases; i++)
        if (dessine_de[i] != image_case(i)) dessine_case(i);
    bandeau();
    montrer(f);
}

/* IMAGE seulement quand le temps tourne. */
void regler_chrono(void) {
    int oui;
    oui = etat == JEU && !pause;
    if (oui == image_demandee) return;
    image_demandee = oui;
    images(f, oui);
    t_prec = ms();
}

void compter(void) {                   /* le temps passé depuis le dernier appel */
    unsigned t, d;
    t = ms();
    d = t - t_prec;
    t_prec = t;
    if (d > 1000) d = 1000;
    milli += d;
    while (milli >= 1000) {
        milli -= 1000;
        if (secondes < 999) secondes++;
    }
}

void recommencer(void) {
    nouvelle_partie(niveau);
    pause = 0; secondes = 0; milli = 0;
    regler_chrono();
    tout_dessiner();
}

/* la fenêtre de la grille choisie : la neuve d'abord, puis l'ancienne s'en va ; 0 si la place manque */
int ouvrir_fenetre(int n) {
    int g, l, h;
    l = C * (n == 1 ? 9 : n == 2 ? 16 : 30);
    h = Y0 + C * (n == 1 ? 9 : 16);
    g = fenetre("D\xe9mineur", l, h);
    if (g < 0) return 0;
    if (f >= 0) fermer_fenetre(f);
    f = g;
    niveau = n; largeur = l; hauteur = h;
    image_demandee = 0;
    recommencer();
    return 1;
}

void reprendre(void) {
    if (!pause) return;
    pause = 0;
    regler_chrono();
    retoucher();
}

void suspendre(void) {
    if (pause || etat != JEU) return;
    compter();
    pause = 1;
    regler_chrono();
    retoucher();
}

void geste(void) {
    if (!semee) { graine = ms(); semee = 1; }
}

void clic(int x, int y, int b) {
    int i;
    reprendre();
    if (x < 0 || y < Y0 || x >= largeur || y >= hauteur) return;
    i = (y - Y0) / C * nc + x / C;
    if (etat == PERDU || etat == GAGNE) return;
    if (etat == JEU) compter();
    if (b == B_GAUCHE) ouvrir_case(i);
    else if (b == B_DROIT) marquer(i);
    else ouvrir_voisines(i);
    regler_chrono();
    retoucher();
}

int main(void) {
    struct evt e;
    char a[16];
    if (lire_arguments(a, 16) > 0) { graine = atoi(a); semee = 1; }
    if (!ouvrir_fenetre(1)) return 1;
    while (evenement(f, &e) != FERMER) {
        if (e.type == IMAGE) {
            if (etat != JEU || pause) continue;
            compter();
            if (secondes != sec_vues) { compteur(largeur - 48, secondes); sec_vues = secondes; montrer(f); }
        } else if (e.type == APPUI) {
            geste();
            clic(e.x, e.y, e.boutons);
        } else if (e.type == TOUCHE) {
            if (e.touche == T_ECHAP) break;
            geste();
            if (e.touche == 'n' || e.touche == 'N') recommencer();
            else if (e.touche == 'p' || e.touche == 'P') { if (pause) reprendre(); else suspendre(); }
            else if (e.touche >= '1' && e.touche <= '3') ouvrir_fenetre(e.touche - '0');
        } else if (e.type == INACTIVE) suspendre();
    }
    return 0;
}
#endif
