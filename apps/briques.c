/* briques.c : « Briques », le casse-briques (rapport 32 §3). 5 rangées de 10 briques, 3 vies, des niveaux de plus en plus rapides.

   DISPOSITION (zone utile de 480 x 400)
   Bandeau : rect(0, 0, 480, 24) GRIS, un trait NOIR en y = 23. Textes NOIR en y = 4 : « Score N » à x = 8, « Record N » à x = 128,
   « Niveau N » à x = 272, « Vies N » à x = 416.
   Terrain : y de 24 à 399, fond NOIR. Les murs sont les bords gauche et droit de la zone et la ligne 24.
   Briques : la brique (colonne c de 0 à 9, rangée r de 0 à 4) occupe la case (48 c, 48 + 16 r, 48, 16) et se dessine
   rect(48 c + 1, 49 + 16 r, 46, 14). Couleurs par rangée, du haut : rvb(220,50,50), rvb(240,140,30), rvb(240,220,40),
   rvb(60,190,70), rvb(50,120,230). La balle rebondit sur la case entière.
   Raquette : 64 x 8, ligne 376 à 383, bord gauche de 0 à 416 (au départ 208) : GRIS, sa ligne du haut BLANC.
   Balle : carré BLANC de 8 x 8. Posée sur la raquette avant le lancement : (raquette + 28, 368).
   Messages : BLANC, centrés, en y = 240 : « Clic ou Espace : lancer la balle », « Pause : P pour reprendre »,
   « Perdu ! N : nouvelle partie ».

   JEU
   Souris : quand le pointeur bouge dans la zone utile, le milieu de la raquette va sous lui. Flèches ← → tenues : 6 px par pas.
   60 pas par seconde de temps réel (4 au plus par image). Positions de la balle en 1/64 de pixel. Vitesse au niveau n :
   4 q 64es par pas, q = 48 + 48 (n - 1) / 10, n plafonné à 11 (de 3 à 6 px par pas, soit 180 à 360 px/s).
   Angle sur la raquette : e = milieu de la balle - milieu de la raquette (px), i = |e| · 8 / 36 (0 à 7), l'angle sur la
   verticale vaut 8, 17, 26, 35, 44, 53, 61 ou 70° (jamais plus plat que 20° sur l'horizontale), du côté de e (e = 0 : le côté
   que la balle avait déjà). Au lancement : i de 1 à 3 et le côté au hasard.
   La balle avance par morceaux d'un pixel au plus, en x puis en y : elle ne peut rien traverser. Toutes les briques touchées par
   un même morceau cassent (10 points chacune). Si la raquette arrive sur une balle qui descend, la balle est remise dessus.
   P : pause ; la fenêtre qui perd le clavier met en pause (P pour reprendre) ; N : nouvelle partie ; Échap : quitter.
   « briques 7 » fixe la graine ; sinon elle vient de ms() au premier geste.

   La partie « règles » ne dépend pas de irx.h : un banc la compile avec ESSAI défini. */

#ifndef ESSAI
#include "irx.h"
#endif

/* ================= les règles ================= */

enum {
    W = 480, H = 400, HAUT = 24,
    NC = 10, NR = 5, BL = 48, BH = 16, BY = 48,
    RL = 64, RY = 376, RH = 8, T = 8,          /* la raquette ; T : le côté de la balle */
    XMAX = 64 * (W - T),
    PAS_FLECHE = 6,
    ATTENTE = 0, JEU = 1, FIN = 2
};

int brique[NC * NR];                   /* 1 : debout */
int reste_briques;
int etat, raquette, bx, by, vx, vy, vies, niveau, score, record;
unsigned graine = 1;

int sinus_t[8] = { 36, 75, 112, 147, 178, 204, 224, 240 };     /* 256 · sinus de l'angle sur la verticale */
int cosinus_t[8] = { 254, 245, 230, 210, 184, 154, 124, 88 };

int hasard(int n) {                    /* de 0 à n - 1 */
    graine = graine * 25173 + 13849;
    return mulhu(graine, n);
}

int q_niveau(void) {
    int n;
    n = niveau > 11 ? 11 : niveau;
    return 48 + 48 * (n - 1) / 10;
}

void diriger(int i, int gauche) {      /* la balle repart vers le haut, à l'angle i */
    int q;
    q = q_niveau();
    vx = q * sinus_t[i] >> 6;
    if (gauche) vx = 0 - vx;
    vy = 0 - (q * cosinus_t[i] >> 6);
}

void poser_balle(void) {
    bx = 64 * (raquette + (RL - T) / 2);
    by = 64 * (RY - T);
    vx = 0; vy = 0;
}

void placer_raquette(int x) {          /* x : son bord gauche */
    if (x < 0) x = 0;
    if (x > W - RL) x = W - RL;
    raquette = x;
    if (etat == ATTENTE) poser_balle();
}

void monter_briques(void) {
    int i;
    for (i = 0; i < NC * NR; i++) brique[i] = 1;
    reste_briques = NC * NR;
}

void nouvelle_partie(void) {
    monter_briques();
    vies = 3; niveau = 1; score = 0;
    etat = ATTENTE;
    placer_raquette((W - RL) / 2);
}

void lancer_balle(void) {
    int i;
    if (etat != ATTENTE) return;
    i = 1 + hasard(3);
    diriger(i, hasard(2));
    etat = JEU;
}

/* Casse les briques sous le carré de la balle en (x, y) ; rend 1 s'il y en avait. */
int casser(int x, int y) {
    int c, r, c1, r0, r1, touche;
    r0 = y >> 6;
    r1 = (y + 64 * T - 1) >> 6;
    if (r1 < BY || r0 >= BY + NR * BH) return 0;
    r0 = r0 < BY ? 0 : (r0 - BY) / BH;
    r1 = (r1 - BY) / BH;
    if (r1 >= NR) r1 = NR - 1;
    c1 = ((x + 64 * T - 1) >> 6) / BL;
    touche = 0;
    for (r = r0; r <= r1; r++)
        for (c = (x >> 6) / BL; c <= c1; c++)
            if (brique[r * NC + c]) {
                brique[r * NC + c] = 0;
                reste_briques--;
                if (score < 32000) score += 10;
                if (score > record) record = score;
                touche = 1;
            }
    return touche;
}

void rebond_raquette(void) {
    int x0, y0, e, i;
    if (vy <= 0) return;
    x0 = bx >> 6;
    y0 = by >> 6;
    if ((by + 64 * T - 1) >> 6 < RY || y0 >= RY + RH) return;
    if ((bx + 64 * T - 1) >> 6 < raquette || x0 >= raquette + RL) return;
    by = 64 * (RY - T);
    e = x0 + T / 2 - (raquette + RL / 2);
    i = abs(e) * 8 / 36;
    if (i > 7) i = 7;
    diriger(i, e < 0 || (!e && vx < 0));
}

#ifdef ESSAI
void controle(void);                   /* le banc regarde la balle après chaque morceau */
#endif

/* Un pas du jeu (la balle seulement). */
void pas(void) {
    int n, k, p;
    if (etat != JEU) return;
    n = q_niveau() / 16 + 1;           /* |vx| et |vy| font 4 q au plus, quel que soit l'angle : 64 au plus par morceau */
    for (k = 0; k < n; k++) {
        p = bx + (vx * (k + 1) / n - vx * k / n);
        if (p < 0) { p = 0 - p; vx = 0 - vx; }
        if (p > XMAX) { p = XMAX - (p - XMAX); vx = 0 - vx; }
        if (casser(p, by)) vx = 0 - vx;
        else bx = p;
        p = by + (vy * (k + 1) / n - vy * k / n);
        if (p < 64 * HAUT) { p = 64 * HAUT + (64 * HAUT - p); vy = 0 - vy; }
        if (casser(bx, p)) vy = 0 - vy;
        else by = p;
        rebond_raquette();
#ifdef ESSAI
        controle();
#endif
        if (!reste_briques) {                     /* niveau suivant */
            niveau++;
            monter_briques();
            etat = ATTENTE;
            poser_balle();
            return;
        }
        if (by >= 64 * H) {                       /* perdue */
            vies--;
            etat = vies ? ATTENTE : FIN;
            poser_balle();
            return;
        }
    }
}

#ifndef ESSAI
/* ================= la fenêtre ================= */

int f;
int pause, image_demandee, semee;
int amx;                               /* le dernier x du pointeur vu */
unsigned t_prec;
int reste;                             /* fraction de pas due, en centièmes */
int vu[NC * NR], ox, oy, or_, vs, vr, vn, vv;   /* ce qui est dessiné */

int couleur(int r) {
    if (r == 0) return rvb(220, 50, 50);
    if (r == 1) return rvb(240, 140, 30);
    if (r == 2) return rvb(240, 220, 40);
    if (r == 3) return rvb(60, 190, 70);
    return rvb(50, 120, 230);
}

void nombre(int x, char *s, int n) {
    char t[20], d[8];
    int i, k;
    strcpy(t, s);
    k = strlen(t);
    i = 0;
    do { d[i++] = '0' + n % 10; n = n / 10; } while (n);
    while (i) t[k++] = d[--i];
    t[k] = 0;
    texte(f, x, 4, t, NOIR, GRIS);
}

void bandeau(void) {
    rect(f, 0, 0, W, HAUT - 1, GRIS);
    rect(f, 0, HAUT - 1, W, 1, NOIR);
    nombre(8, "Score ", score);
    nombre(128, "Record ", record);
    nombre(272, "Niveau ", niveau);
    nombre(416, "Vies ", vies);
    vs = score; vr = record; vn = niveau; vv = vies;
}

void dessine_raquette(void) {
    rect(f, raquette, RY, RL, RH, GRIS);
    rect(f, raquette, RY, RL, 1, BLANC);
    or_ = raquette;
}

/* Tout : au départ et à chaque changement d'état. */
void tout_dessiner(void) {
    int i;
    char *s;
    bandeau();
    rect(f, 0, HAUT, W, H - HAUT, NOIR);
    for (i = 0; i < NC * NR; i++) {
        vu[i] = brique[i];
        if (brique[i]) rect(f, i % NC * BL + 1, BY + i / NC * BH + 1, BL - 2, BH - 2, couleur(i / NC));
    }
    dessine_raquette();
    ox = bx >> 6; oy = by >> 6;
    rect(f, ox, oy, T, T, BLANC);
    s = pause ? "Pause : P pour reprendre" : etat == ATTENTE ? "Clic ou Espace : lancer la balle"
        : etat == FIN ? "Perdu ! N : nouvelle partie" : "";
    if (*s) texte(f, W / 2 - 4 * strlen(s), 240, s, BLANC, TRANSPARENT);
    montrer(f);
}

/* En jeu et en attente : ce qui a changé. */
void retoucher(void) {
    int i, x, y, change;
    x = bx >> 6; y = by >> 6;
    change = x != ox || y != oy || raquette != or_;
    if (change) {
        rect(f, ox, oy, T, T, NOIR);
        if (raquette != or_) rect(f, or_, RY, RL, RH, NOIR);
    }
    for (i = 0; i < NC * NR; i++)
        if (vu[i] && !brique[i]) {
            rect(f, i % NC * BL, BY + i / NC * BH, BL, BH, NOIR);
            vu[i] = 0;
            change = 1;
        }
    if (score != vs || record != vr) { bandeau(); change = 1; }
    if (!change) return;
    dessine_raquette();
    if (etat == ATTENTE) texte(f, W / 2 - 128, 240, "Clic ou Espace : lancer la balle", BLANC, TRANSPARENT);
    rect(f, x, y, T, T, BLANC);
    ox = x; oy = y;
    montrer(f);
}

/* IMAGE seulement quand quelque chose peut bouger. */
void regler_images(void) {
    int oui;
    oui = !pause && etat != FIN;
    if (oui == image_demandee) return;
    image_demandee = oui;
    images(f, oui);
    t_prec = ms();
    reste = 0;
}

void changement(void) {                /* état ou pause changés */
    regler_images();
    tout_dessiner();
}

int pas_dus(void) {                    /* 60 par seconde = 6 centièmes de pas par ms ; 4 au plus, le reste est perdu */
    unsigned t, d;
    int n;
    t = ms();
    d = t - t_prec;
    t_prec = t;
    if (d > 1000) d = 1000;
    reste += 6 * d;
    n = reste / 100;
    reste -= 100 * n;
    return n > 4 ? 4 : n;
}

void image(void) {
    int n, mx, my, avant, niv, x;
    avant = etat;
    niv = niveau;
    souris(f, &mx, &my);
    if (mx != amx && mx >= 0 && mx < W && my >= 0 && my < H) placer_raquette(mx - RL / 2);
    amx = mx;
    for (n = pas_dus(); n > 0; n--) {
        x = raquette;
        if (tenue(T_GAUCHE)) x -= PAS_FLECHE;
        if (tenue(T_DROITE)) x += PAS_FLECHE;
        if (x != raquette) placer_raquette(x);
        pas();
        if (etat != avant || niveau != niv) break;
    }
    if (etat != avant || niveau != niv) changement();
    else retoucher();
}

void geste(void) {
    if (!semee) { graine = ms(); semee = 1; }
}

void recommencer(void) {
    int my;
    nouvelle_partie();
    pause = 0;
    souris(f, &amx, &my);
    changement();
}

void demande_lancer(void) {
    if (pause || etat != ATTENTE) return;
    lancer_balle();
    t_prec = ms();
    reste = 0;
    changement();
}

int main(void) {
    struct evt e;
    char a[16];
    if (lire_arguments(a, 16) > 0) { graine = atoi(a); semee = 1; }
    f = fenetre("Briques", W, H);
    if (f < 0) return 1;
    recommencer();
    while (evenement(f, &e) != FERMER) {
        if (e.type == IMAGE) {
            if (!pause && etat != FIN) image();
        } else if (e.type == APPUI) {
            geste();
            if (e.boutons == B_GAUCHE) demande_lancer();
        } else if (e.type == TOUCHE) {
            if (e.touche == T_ECHAP) break;
            geste();
            if (e.touche == ' ') demande_lancer();
            else if (e.touche == 'n' || e.touche == 'N') recommencer();
            else if ((e.touche == 'p' || e.touche == 'P') && etat != FIN) { pause = !pause; changement(); }
        } else if (e.type == INACTIVE) {
            if (!pause && etat != FIN) { pause = 1; changement(); }
        }
    }
    return 0;
}
#endif
