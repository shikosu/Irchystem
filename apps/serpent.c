/* serpent.c : « Serpent » (rapport 32 §4) : 30 x 20 cases de 16 px, un fruit à manger, ne toucher ni les murs ni soi-même.

   DISPOSITION (zone utile de 480 x 344)
   Bandeau : rect(0, 0, 480, 24) GRIS, un trait NOIR en y = 23. Textes NOIR en y = 4 : « Score N » à x = 8, « Record N » à x = 160,
   « Vitesse N » à x = 384 (N de 1 à 11).
   Grille : la case (colonne c de 0 à 29, rangée r de 0 à 19) est le carré (16 c, 24 + 16 r, 16, 16), fond NOIR.
   Corps : rect(16 c + 1, 25 + 16 r, 14, 14) rvb(60,190,70). Tête : le même carré rvb(190,250,90), avec deux yeux NOIRS de 2 x 2
   du côté où elle va. Fruit : rect(16 c + 3, 27 + 16 r, 10, 10) rvb(230,50,50).
   Messages : BLANC, centrés, en y = 104 : « Flèches ou Espace : commencer », « Pause : P pour reprendre », « Perdu ! N : nouvelle
   partie », « Gagné ! N : nouvelle partie ».

   JEU
   Au départ : 3 cases en (13, 10), (14, 10), (15, 10), la tête à droite ; pas de fruit avant le premier geste. On commence par
   Espace ou par une flèche qui n'est pas un demi-tour (←, au départ, ne fait rien).
   Deux directions au plus sont gardées d'avance ; une flèche égale à la dernière gardée (ou à la direction) ou à son contraire
   est ignorée. Un pas toutes les 160 - 10 (score / 5) ms, jamais moins de 60 ms ; 4 pas au plus par image.
   Un fruit : un point et une case de plus, au pas où la tête y arrive. Le fruit suivant est la k-ième case libre (par rangées),
   k = mulhu(g, nombre de cases libres), avec g = 25173 g + 13849 (16 bits) refait à chaque tirage.
   Les 600 cases remplies : gagné.
   P : pause ; la fenêtre qui perd le clavier met en pause (P pour reprendre) ; N : nouvelle partie ; Échap : quitter.
   « serpent 7 » fixe la graine ; sinon elle vient de ms() au premier geste.

   La partie « règles » ne dépend pas de irx.h : un banc la compile avec ESSAI défini. */

#ifndef ESSAI
#include "irx.h"
#endif

/* ================= les règles ================= */

enum {
    NC = 30, NR = 20, NCASES = NC * NR,
    DROITE = 0, BAS = 1, GAUCHE = 2, HAUT = 3,     /* le contraire : (d + 2) & 3 */
    ATTENTE = 0, JEU = 1, PERDU = 2, GAGNE = 3
};

int corps[NCASES];                     /* anneau des cases du serpent ; corps[tete] : la tête */
int occupe[NCASES];
int tete, longueur, sens, gardes[2], ng, fruit, etat, score, record;
unsigned graine = 1;

int hasard(int n) {
    graine = graine * 25173 + 13849;
    return mulhu(graine, n);
}

int queue(void) {
    int i;
    i = tete - longueur + 1;
    return corps[i < 0 ? i + NCASES : i];
}

int periode(void) {                    /* en ms */
    int p;
    p = 160 - 10 * (score / 5);
    return p < 60 ? 60 : p;
}

void placer_fruit(void) {              /* la k-ième case libre */
    int i, k;
    k = hasard(NCASES - longueur);
    for (i = 0; i < NCASES; i++)
        if (!occupe[i] && !k--) break;
    fruit = i;
}

void nouvelle_partie(void) {
    int i;
    for (i = 0; i < NCASES; i++) occupe[i] = 0;
    for (i = 0; i < 3; i++) {
        corps[i] = 10 * NC + 13 + i;
        occupe[corps[i]] = 1;
    }
    tete = 2; longueur = 3; sens = DROITE; ng = 0; score = 0;
    fruit = -1;
    etat = ATTENTE;
}

/* une flèche : 1 si la direction est gardée */
int tourner_vers(int d) {
    int dernier;
    dernier = ng ? gardes[ng - 1] : sens;
    if (d == dernier || d == ((dernier + 2) & 3) || ng == 2) return 0;
    gardes[ng++] = d;
    return 1;
}

void commencer(void) {
    if (etat != ATTENTE) return;
    etat = JEU;
    placer_fruit();
}

void pas(void) {
    int c, x, y, q, grandit;
    if (etat != JEU) return;
    if (ng) {
        sens = gardes[0];
        gardes[0] = gardes[1];
        ng--;
    }
    c = corps[tete];
    x = c % NC; y = c / NC;
    if (sens == DROITE) x++;
    else if (sens == BAS) y++;
    else if (sens == GAUCHE) x--;
    else y--;
    if (x < 0 || x >= NC || y < 0 || y >= NR) { etat = PERDU; return; }
    c = y * NC + x;
    grandit = c == fruit;
    q = queue();
    if (occupe[c] && (grandit || c != q)) { etat = PERDU; return; }   /* la case que la queue quitte est permise */
    if (!grandit) { occupe[q] = 0; longueur--; }
    tete = tete == NCASES - 1 ? 0 : tete + 1;
    corps[tete] = c;
    occupe[c] = 1;
    longueur++;
    if (grandit) {
        score++;
        if (score > record) record = score;
        if (longueur == NCASES) { etat = GAGNE; fruit = -1; }
        else placer_fruit();
    }
}

#ifndef ESSAI
/* ================= la fenêtre ================= */

enum { W = 480, H = 344, Y0 = 24, C = 16 };

int f;
int pause, image_demandee, semee;
unsigned t_prec;
int du;                                /* ms pas encore jouées */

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
    rect(f, 0, 0, W, Y0 - 1, GRIS);
    rect(f, 0, Y0 - 1, W, 1, NOIR);
    nombre(8, "Score ", score);
    nombre(160, "Record ", record);
    nombre(384, "Vitesse ", 1 + (160 - periode()) / 10);
}

void vider(int c) { rect(f, c % NC * C, Y0 + c / NC * C, C, C, NOIR); }

void case_corps(int c) { rect(f, c % NC * C + 1, Y0 + c / NC * C + 1, C - 2, C - 2, rvb(60, 190, 70)); }

void case_tete(int c) {
    int x, y, ax, ay;
    x = c % NC * C; y = Y0 + c / NC * C;
    rect(f, x + 1, y + 1, C - 2, C - 2, rvb(190, 250, 90));
    ax = sens == GAUCHE ? 3 : 11;          /* les deux yeux, du côté où elle va */
    ay = sens == HAUT ? 3 : 11;
    if (sens == DROITE || sens == GAUCHE) {
        rect(f, x + ax, y + 4, 2, 2, NOIR);
        rect(f, x + ax, y + 10, 2, 2, NOIR);
    } else {
        rect(f, x + 4, y + ay, 2, 2, NOIR);
        rect(f, x + 10, y + ay, 2, 2, NOIR);
    }
}

void case_fruit(void) {
    if (fruit >= 0) rect(f, fruit % NC * C + 3, Y0 + fruit / NC * C + 3, C - 6, C - 6, rvb(230, 50, 50));
}

void tout_dessiner(void) {
    int i, k;
    char *s;
    bandeau();
    rect(f, 0, Y0, W, H - Y0, NOIR);
    k = tete;
    for (i = 1; i < longueur; i++) {
        k = k ? k - 1 : NCASES - 1;
        case_corps(corps[k]);
    }
    case_tete(corps[tete]);
    case_fruit();
    s = pause ? "Pause : P pour reprendre" : etat == ATTENTE ? "Fl\xe8" "ches ou Espace : commencer"
        : etat == PERDU ? "Perdu ! N : nouvelle partie" : etat == GAGNE ? "Gagn\xe9 ! N : nouvelle partie" : "";
    if (*s) texte(f, W / 2 - 4 * strlen(s), 104, s, BLANC, TRANSPARENT);
    montrer(f);
}

/* IMAGE seulement en jeu : en attente, en pause ou à la fin, rien ne bouge. */
void changement(void) {
    int oui;
    oui = !pause && etat == JEU;
    if (oui != image_demandee) {
        image_demandee = oui;
        images(f, oui);
        t_prec = ms();
        du = 0;
    }
    tout_dessiner();
}

/* un pas, et le dessin de ce qu'il change */
void pas_dessine(void) {
    int q, h, fr, s;
    q = queue(); h = corps[tete]; fr = fruit; s = score;
    pas();
    if (etat != JEU) return;
    if (!occupe[q]) vider(q);
    case_corps(h);
    case_tete(corps[tete]);
    if (fruit != fr) case_fruit();
    if (score != s) bandeau();
}

void image(void) {
    unsigned t, d;
    int n;
    t = ms();
    d = t - t_prec;
    t_prec = t;
    if (d > 1000) d = 1000;
    du += d;
    for (n = 0; n < 4 && etat == JEU && du >= periode(); n++) {
        du -= periode();
        pas_dessine();
    }
    if (etat != JEU) { changement(); return; }
    if (du >= periode()) du = 0;           /* le retard au-delà de 4 pas est perdu */
    if (n) montrer(f);
}

void recommencer(void) {
    nouvelle_partie();
    pause = 0;
    changement();
}

void geste(void) {
    if (!semee) { graine = ms(); semee = 1; }
}

void touche(int t) {
    int d;
    geste();
    if (t == 'n' || t == 'N') { recommencer(); return; }
    if ((t == 'p' || t == 'P') && (etat == ATTENTE || etat == JEU)) { pause = !pause; changement(); return; }
    if (pause) return;
    d = t == T_DROITE ? DROITE : t == T_BAS ? BAS : t == T_GAUCHE ? GAUCHE : t == T_HAUT ? HAUT : -1;
    if (etat == JEU) {
        if (d >= 0) tourner_vers(d);
    } else if (etat == ATTENTE && (t == ' ' || (d >= 0 && d != GAUCHE))) {
        if (d >= 0) tourner_vers(d);
        commencer();
        changement();
    }
}

int main(void) {
    struct evt e;
    char a[16];
    if (lire_arguments(a, 16) > 0) { graine = atoi(a); semee = 1; }
    f = fenetre("Serpent", W, H);
    if (f < 0) return 1;
    recommencer();
    while (evenement(f, &e) != FERMER) {
        if (e.type == IMAGE) {
            if (!pause && etat == JEU) image();
        } else if (e.type == APPUI) geste();
        else if (e.type == TOUCHE) {
            if (e.touche == T_ECHAP) break;
            touche(e.touche);
        } else if (e.type == INACTIVE) {
            if (!pause && (etat == ATTENTE || etat == JEU)) { pause = 1; changement(); }
        }
    }
    return 0;
}
#endif
