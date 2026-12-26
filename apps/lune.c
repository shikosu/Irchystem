/* lune.c : Lune (rapport 07 §3) : poser le module sur l'aire plate, à la souris ou au clavier.

   Zone utile de 700 x 356 comme lune() de maquettes/bureau.py : le sol (grille de 18 x 18 cases en fil de
   fer, deux objets de 190 sommets), le module (octaèdre et quatre pieds), le tableau de bord (72 px en bas).

   Monde (unités du sol) : une case = 64 ; x à droite, y en haut, z vers le fond. L'aire plate fait 3 x 3 cases,
   de x = −96 à 96 et de z = −96 à 96, à l'altitude 0. Le jeu se passe dans le plan z = 0 : le module monte,
   descend et glisse de gauche à droite. Caméra fixe en (0, 474, −816), sans cap ni site, centre (350, 68) :
   l'horizon est en haut de la zone, l'aire vers le bas, le module au départ (altitude 400) sous le texte.
   La molette (rapport 13) change la focale, de 220 à 400 (310 au départ ; plus près, le module au départ sortirait par le haut) ; le centre suit pour que le milieu de l'aire reste
   à la ligne 248. Seul le dessin change : le jeu calcule en unités du sol.

   Calcul en virgule fixe : vitesses en 1/16384 d'unité par pas, 30 pas par seconde de temps réel (comptés
   avec ms() ; à chaque IMAGE, les pas dus, 4 au plus, puis un dessin). Gravité 16 par pas² (chute libre de 400 à l'aire : 905 pas, 30,2 s) ; poussée 2,5 g = 40. */
#include "irx.h"
#include "trois_d.h"

enum {
    W = 700, H = 356, BAS = 72, HV = 284,
    R = 32, PIED = 48,             /* module : rayon de l'octaèdre, hauteur des pieds sous son centre */
    DEPART = 400,                  /* altitude des pieds au départ */
    G = 16, POUSSEE = 40,          /* par pas², en 1/16384 d'unité par pas */
    XLIM = 856,                    /* le module reste dans la zone : centre à 350 ± 325 px, 23 px au plus autour */
    YHAUT = 621,                   /* plafond : le sommet du haut (y + 32, profondeur 816) sur la ligne 0 de la zone */
    VMAX = 30000,
    VPOSE = 1092,                  /* moins de 2 unités/s : 1092 · 30 / 16384 = 1,9995 */
    ANGLE_POSE = 7,
    FMIN = 220, FDEP = 310, FMAX = 400, CRAN = 30,   /* la focale, et ce que lui fait un cran de molette */
    YAIRE = 248,                   /* la ligne de l'écran où est le milieu de l'aire, à toute focale */
    ATTENTE = 0, JEU = 1, FIN = 2,
    SOURIS = 0, CLAVIER = 1
};

/* ---- le sol : 19 x 19 sommets ---- */
int haut[361];
int s1[570], s2[570];              /* rangées 0 à 9, puis 9 à 18 (la rangée 9 est dans les deux) */
int a1[702], a2[666];
struct objet sol1, sol2;

/* ---- le module ---- */
int mod_s[30] = {
    R, 0, 0,   0, 0, R,   0 - R, 0, 0,   0, 0, 0 - R,          /* équateur : 0 à 3 */
    0, R, 0,   0, 0 - R, 0,                                    /* haut 4, bas 5 */
    R, 0 - PIED, 0,   0, 0 - PIED, R,   0 - R, 0 - PIED, 0,   0, 0 - PIED, 0 - R   /* pieds : 6 à 9 */
};
int mod_a[32] = { 4,0, 0,5,  4,1, 1,5,  4,2, 2,5,  4,3, 3,5,  0,1, 1,2,  2,3, 3,0,  0,6, 1,7, 2,8, 3,9 };
struct objet module;
int pied_x[3] = { R, 0, 0 - R };   /* les pieds vus dans le plan du jeu (avant et arrière confondus) */

struct camera cam;
int ident[9] = { 16384, 0, 0, 0, 16384, 0, 0, 0, 16384 };

int f;                             /* la fenêtre */
int etat, partie, raz, score;
int x, xf, y, yf, vx, vy, angle, carbu;   /* y : altitude du centre du module ; xf, yf : fractions (1/16384) */
int mode, attend, amx, amy;
char msg[24];
int kx, k0, k1;                    /* la focale divisée par la profondeur (816, 784, 848), en 1/32768 (zoom()) */
int tout;                          /* 1 : tout redessiner (au départ et à chaque changement d'état) */
int bx0, by0, bx1, by1;            /* le cadre du module à l'écran, au dernier dessin (vide si bx1 <= bx0) */
char d_alt[16], d_vit[16], d_sco[16];   /* le tableau de bord affiché */
int d_bar;
unsigned graine = 7;
unsigned npas;                     /* pas joués depuis le lancement (pour les mesures) */
unsigned t_prec;                   /* ms() au dernier IMAGE */
unsigned t_fin;                    /* ms() à la fin de la dernière partie (rapport 07 v0.4 : 1 s sans relance) */
int reste;                         /* fraction de pas due, en centièmes */

int hasard(int n) {
    graine = graine * 25173 + 13849;
    return (graine >> 5) % n;
}

int aire(int i, int j) { return i >= 8 && i <= 11 && j >= 1 && j <= 4; }

void fait_sol(void) {
    int i, j, k, n, b;
    for (j = 0; j < 19; j++)
        for (i = 0; i < 19; i++)
            haut[19 * j + i] = aire(i, j) ? 0 : hasard(25);
    for (k = 0; k < 18; k++) {     /* des bosses, comme la maquette, mais pas autour de l'aire */
        i = 1 + hasard(17);
        j = 1 + hasard(17);
        b = 105 + hasard(86);
        if (i >= 7 && i <= 12 && j <= 5) continue;
        haut[19 * j + i] = b;
    }
    for (j = 0; j < 19; j++)
        for (i = 0; i < 19; i++) {
            if (j <= 9) {
                k = 3 * (19 * j + i);
                s1[k] = 64 * i - 608; s1[k + 1] = haut[19 * j + i]; s1[k + 2] = 64 * j - 160;
            }
            if (j >= 9) {
                k = 3 * (19 * (j - 9) + i);
                s2[k] = 64 * i - 608; s2[k + 1] = haut[19 * j + i]; s2[k + 2] = 64 * j - 160;
            }
        }
    /* les arêtes en chemins : une rangée, puis une colonne (deux arêtes de suite = un LINE_V) */
    n = 0;
    for (j = 0; j <= 9; j++)
        for (i = 0; i < 18; i++) { a1[n++] = 19 * j + i; a1[n++] = 19 * j + i + 1; }
    for (i = 0; i < 19; i++)
        for (j = 0; j < 9; j++) { a1[n++] = 19 * j + i; a1[n++] = 19 * (j + 1) + i; }
    sol1.n = 190; sol1.xyz = s1; sol1.na = n / 2; sol1.aretes = a1; sol1.couleur = BLANC;
    n = 0;
    for (j = 1; j <= 9; j++)
        for (i = 0; i < 18; i++) { a2[n++] = 19 * j + i; a2[n++] = 19 * j + i + 1; }
    for (i = 0; i < 19; i++)
        for (j = 0; j < 9; j++) { a2[n++] = 19 * j + i; a2[n++] = 19 * (j + 1) + i; }
    sol2.n = 190; sol2.xyz = s2; sol2.na = n / 2; sol2.aretes = a2; sol2.couleur = BLANC;
}

/* Le sol dans le plan du jeu (z = 0, entre les rangées 2 et 3), sous x ; 0 hors de la grille. */
int sol(int px) {
    int u, i, h0, h1;
    u = px + 608;
    if (u < 0 || u >= 1152) return 0;
    i = u >> 6;
    h0 = (haut[38 + i] + haut[57 + i]) >> 1;
    h1 = (haut[39 + i] + haut[58 + i]) >> 1;
    return h0 + ((h1 - h0) * (u & 63) >> 6);
}

/* Le pied k (0 à 2) tourné de l'angle : décalage par rapport au centre du module. */
int pied_dx(int k) { return mulh(4 * pied_x[k], cosinus(angle)) + mulh(4 * (0 - PIED), sinus(angle)); }
int pied_dy(int k) { return mulh(4 * pied_x[k], 0 - sinus(angle)) + mulh(4 * (0 - PIED), cosinus(angle)); }

int altitude(void) {               /* des pieds au-dessus de l'aire */
    int k, a, m;
    m = 32767;
    for (k = 0; k < 3; k++) {
        a = y + pied_dy(k);
        if (a < m) m = a;
    }
    return m;
}

void avance(int *p, int *pf, int v) {
    *p += v >> 14;
    *pf += v & 16383;
    if (*pf >= 16384) { *pf -= 16384; (*p)++; }
}

int q14(int a, int b) { return (mulh(a, b * 8) + 1) >> 1; }   /* a·b / 16384, au plus proche (a en Q14, b < 4096) */

/* ---- texte ---- */
int chiffres(char *s, int n, int k) {   /* n (≥ 0) sur k chiffres, ou sans zéros devant si k = 0 ; rend la longueur */
    char t[8];
    int i, l;
    l = 0;
    do { t[l++] = '0' + n % 10; n = n / 10; } while (n && l < 7);
    while (l < k) t[l++] = '0';
    for (i = 0; i < l; i++) s[i] = t[l - 1 - i];
    s[l] = 0;
    return l;
}

void centre(char *s) {
    int n;
    n = strlen(s);
    texte(f, W / 2 - 4 * n, 46, s, BLANC, NOIR);
}

/* Le tableau de bord : seulement ce qui a changé, sauf si tout. */
void valeur(char *s, char *vu, int x, int y) {
    if (!tout && !strcmp(s, vu)) return;
    strcpy(vu, s);
    texte(f, x, y, s, NOIR, GRIS);
}

void tableau(void) {
    char s[24];
    unsigned u;
    int w, a, v, t;
    t = tout;
    if (cam.focale > FDEP) tout = 1;   /* de plus près, le sol descend jusque sur les textes : tout le tableau est refait */
    if (tout) {
        rect(f, 0, HV, W, BAS, GRIS);
        rect(f, 0, HV, W, 1, CLAIR);
        texte(f, 14, HV + 8, "Carburant", NOIR, GRIS);
    } else {                       /* les rangées de devant du sol descendent jusqu'à HV + 7, sous le haut du tableau */
        rect(f, 0, HV, W, 8, GRIS);
        rect(f, 0, HV, W, 1, CLAIR);
    }
    u = 79 * carbu;                /* 158 · carburant / 1000 = 79 · carburant / 500, sur 17 bits */
    w = carbu >= 830 ? (u + 36) / 500 + 131 : u / 500;
    if (tout || w != d_bar) {
        rect(f, 14, HV + 30, 160, 16, NOIR);
        if (w > 0) rect(f, 15, HV + 31, w, 14, BLANC);
        d_bar = w;
    }
    a = altitude();
    if (a < 0) a = 0;
    if (a > 9999) a = 9999;
    strcpy(s, "Altitude  ");
    chiffres(s + 10, a, 4);
    valeur(s, d_alt, W / 2 - 30, HV + 8);
    v = mulh(vy, 120);             /* unités par seconde : vy · 30 / 16384, au plus proche */
    if ((unsigned)(vy * 120) & 0x8000) v++;
    strcpy(s, "Vitesse  ");
    s[9] = v < 0 ? '-' : '+';
    if (v < 0) v = 0 - v;
    if (v > 9999) v = 9999;
    chiffres(s + 10, v, 4);
    valeur(s, d_vit, W / 2 - 30, HV + 30);
    strcpy(s, "Score  ");
    chiffres(s + 7, score, 0);
    valeur(s, d_sco, W - 110, HV + 8);
    tout = t;
}

/* Le cadre du module à l'écran (centre en (x, y, 0), sommets à 58 unités au plus, profondeur 816 ± 32) :
   u · focale / 784 et u · focale / 848, le plus petit pour le bord gauche ou haut, le plus grand pour le bord droit ou bas.
   (2 u) · k / 65536 : k reste sous 32768 (16719 à la focale 400), et |2 u| sous 1829. */
int ecran_min(int u) { int a, b; a = mulh(2 * u, k0); b = mulh(2 * u, k1); return a < b ? a : b; }
int ecran_max(int u) { int a, b; a = mulh(2 * u, k0); b = mulh(2 * u, k1); return a > b ? a : b; }

/* La focale fo, et tout ce qui en dépend. fo · 32768 / 816 = 40,157 fo, / 784 = 41,796 fo, / 848 = 38,642 fo : la partie entière,
   puis le reste par mulh (32 fo : 19 840 au plus). Le milieu de l'aire est 474 plus bas que la caméra, à la profondeur 816 :
   474 fo / 816 lignes sous le centre, au plus proche (180 à la focale 310, 232 à 400). */
void zoom(int fo) {
    cam.focale = fo;
    cam.cy = YAIRE - (mulh(8 * fo, 19035) + 2 >> 2);
    kx = 40 * fo + mulh(32 * fo, 324);
    k0 = 41 * fo + mulh(32 * fo, 1630);
    k1 = 38 * fo + mulh(32 * fo, 1314);
}

int molette(int n) {               /* n crans ; 1 si la focale a changé */
    int fo;
    fo = cam.focale;
    for (; n > 0 && fo < FMAX; n--) fo += CRAN;
    for (; n < 0 && fo > FMIN; n++) fo -= CRAN;
    if (fo > FMAX) fo = FMAX;
    if (fo < FMIN) fo = FMIN;
    if (fo == cam.focale) return 0;
    zoom(fo);
    return 1;
}

void cadre_module(void) {
    bx0 = W / 2 + ecran_min(x - 58) - 2;
    bx1 = W / 2 + ecran_max(x + 58) + 3;
    by0 = cam.cy + ecran_min(474 - y - 58) - 2;
    by1 = cam.cy + ecran_max(474 - y + 58) + 3;
    if (bx0 < 0) bx0 = 0;
    if (bx1 > W) bx1 = W;
    if (by0 < 0) by0 = 0;
    if (by1 > HV) by1 = HV;
}

/* Une image. Le sol ne bouge pas : hors du jeu tout est redessiné ; en jeu, seul le cadre où était le module
   est effacé, puis tout le sol (ses traits retombent sur eux-mêmes ailleurs) et le module sont retracés. */
void dessine(void) {
    int m[9];
    if (tout) rect(f, 0, 0, W, HV, NOIR);
    else if (bx1 > bx0 && by1 > by0) rect(f, bx0, by0, bx1 - bx0, by1 - by0, NOIR);
    voir(f, &cam);
    dessiner(f, &sol1, ident, 0, 0, 0, &cam);
    dessiner(f, &sol2, ident, 0, 0, 0, &cam);
    tourner(m, 0, 0, 0 - angle);   /* angle > 0 : penché vers la droite */
    dessiner(f, &module, m, x, y, 0, &cam);
    cadre_module();
    if (tout && etat == ATTENTE) centre("Un bouton de la souris pour commencer");
    else if (tout && etat == FIN) centre(msg);
    tableau();
    montrer(f);
    tout = 0;
}

void place_depart(void) {
    int p[4];
    p[0] = -320; p[1] = -160; p[2] = 160; p[3] = 320;
    x = partie ? p[hasard(4)] : 0;
    xf = 0; y = DEPART + PIED; yf = 0;
    vx = 0; vy = 0; angle = 0;
    carbu = 1000;
}

void commencer(int par_souris) {
    if (!partie) graine = graine ^ ms();
    place_depart();
    partie++;
    if (raz) score = 0;
    raz = 0;
    etat = JEU;
    tout = 1;
    attend = 1;                    /* le bouton ou la touche qui a fait commencer ne pousse pas */
    mode = par_souris ? SOURIS : CLAVIER;
    souris(f, &amx, &amy);
    t_prec = ms();
    reste = 0;
}

/* Les pas dus depuis le dernier IMAGE : 30 par seconde de temps réel, 4 au plus (le retard au-delà est perdu). */
int pas_dus(void) {
    unsigned t, d;
    int n;
    t = ms();
    d = t - t_prec;
    t_prec = t;
    if (d > 1000) d = 1000;
    reste += 3 * d;                /* 30 pas par seconde = 3 centièmes de pas par ms */
    n = reste / 100;
    reste -= 100 * n;
    return n > 4 ? 4 : n;
}

void fin(void) {
    int k, px, ok, n;
    ok = vy <= VPOSE && vy >= 0 - VPOSE && vx <= VPOSE && vx >= 0 - VPOSE && angle <= ANGLE_POSE && angle >= 0 - ANGLE_POSE;
    for (k = 0; k < 3; k++) {
        px = x + pied_dx(k);
        if (px < -96 || px > 96) ok = 0;
    }
    if (ok) {
        y -= altitude();           /* les pieds sur l'aire */
        yf = 0;
        n = 100 + carbu / 10;
        if (score < 30000) score += n;
        strcpy(msg, "Pos\xe9 ! +");
        chiffres(msg + 8, n, 0);
    } else {
        strcpy(msg, "\xc9cras\xe9");
        raz = 1;
    }
    vx = 0; vy = 0;
    etat = FIN;
    t_fin = ms();
    tout = 1;
}

void pas(void) {
    int b, mx, my, kh, ks, kg, kd, pousse, xs, cible, k;
    npas++;
    b = souris(f, &mx, &my);
    kh = tenue(T_HAUT); ks = tenue(T_ESPACE); kg = tenue(T_GAUCHE); kd = tenue(T_DROITE);
    if (attend && !(b & 7) && !ks && !tenue(0x128)) attend = 0;       /* 0x128 : Entrée */
    pousse = kh || (!attend && ((b & B_GAUCHE) || ks));
    if (kh || ks || kg || kd) mode = CLAVIER;
    if (mx != amx || my != amy || (!attend && (b & B_GAUCHE))) mode = SOURIS;
    amx = mx; amy = my;
    if (mode == CLAVIER) {
        if (kg) angle -= 8;
        if (kd) angle += 8;
    } else {
        xs = W / 2 + mulh(2 * x, kx);  /* x · focale / 816 : le module à l'écran */
        cible = mx < xs - 16 ? -32 : mx > xs + 16 ? 32 : 0;
        if (angle < cible) { angle += 8; if (angle > cible) angle = cible; }
        else if (angle > cible) { angle -= 8; if (angle < cible) angle = cible; }
    }
    if (angle > 32) angle = 32;
    if (angle < -32) angle = -32;
    vy -= G;
    if (pousse && carbu > 0) {
        vx += q14(sinus(angle), POUSSEE);
        vy += q14(cosinus(angle), POUSSEE);
        carbu--;
    }
    if (vx > VMAX) vx = VMAX;
    if (vx < 0 - VMAX) vx = 0 - VMAX;
    if (vy > VMAX) vy = VMAX;
    if (vy < 0 - VMAX) vy = 0 - VMAX;
    avance(&x, &xf, vx);
    avance(&y, &yf, vy);
    if (x > XLIM) { x = XLIM; xf = 0; vx = 0; }
    if (x < 0 - XLIM) { x = 0 - XLIM; xf = 0; vx = 0; }
    if (y > YHAUT || (y == YHAUT && vy > 0)) { y = YHAUT; yf = 0; if (vy > 0) vy = 0; }   /* plafond */
    for (k = 0; k < 3; k++)
        if (y + pied_dy(k) <= sol(x + pied_dx(k))) { fin(); return; }
}

int main(void) {
    struct evt e;
    int n;
    unsigned d;
    f = fenetre("Lune", W, H);
    if (f < 0) return 1;
    fait_sol();
    module.n = 10; module.xyz = mod_s; module.na = 16; module.aretes = mod_a; module.couleur = BLANC;
    cam.x = 0; cam.y = 474; cam.z = -816; cam.cap = 0; cam.site = 0; cam.cx = W / 2; zoom(FDEP);
    place_depart();
    etat = ATTENTE;
    tout = 1;
    dessine();
    images(f, 1);
    while (evenement(f, &e) != FERMER) {
        if (e.type == IMAGE) {
            if (etat == JEU) {
                n = pas_dus();         /* 0 : rien n'a bougé, pas de dessin */
                if (n) {
                    while (n-- && etat == JEU) pas();
                    dessine();
                }
            }
        } else if (e.type == MOLETTE) {
            if (molette(e.touche)) { tout = 1; dessine(); }
        } else if (etat != JEU && (e.type == APPUI || (e.type == TOUCHE && (e.touche == ' ' || e.touche == T_ENTREE)))) {
            if (etat == FIN) {             /* v0.4 : 1 s sans relance, l'appui qui poussait à la pose ne relance pas */
                d = ms();
                d -= t_fin;                /* sans signe : juste aussi quand ms() repasse par 0 */
                if (d < 1000) continue;
            }
            commencer(e.type == APPUI);
            dessine();
        }
    }
    return 0;
}
