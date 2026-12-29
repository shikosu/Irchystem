/* reglages.c : REGLAGES.IRX, les réglages d'Irchystem (rapport 36 §4) : la couleur du fond, la vitesse de la souris, l'heure. Ce qu'on
   change se voit tout de suite ; « Enregistrer » l'écrit dans /REGLAGES.TXT (rapport 30 §3), que le noyau relit au démarrage.
   Il faut version() >= 0x0F01 (sinon un message, et la fenêtre se ferme à la première touche ou au premier clic).

   ---- La fenêtre : « Réglages », zone utile 400 x 384, fond GRIS, police 8 x 16, pas étirable ----
   y 8        « Fond du bureau » en (12, 8).
   y 28-81    12 couleurs : 2 rangées de 6 cases 44 x 24 à bord NOIR, case (c, r) en (12 + 50 c, 28 + 30 r) ; celle qui est la couleur du
              fond a un double cadre (BLANC puis NOIR) autour. Couleurs (r, v, b), dans l'ordre : (69,163,197) (0,128,128) (40,110,70)
              (100,80,150) (128,40,50) (190,110,40) / (70,80,100) (128,128,128) (16,16,16) (110,170,220) (180,100,140) (180,160,110).
              À droite, l'aperçu : 60 x 54 en (326, 28), la couleur du fond.
   y 92, 116, 140   curseurs « Rouge », « Vert », « Bleu » (texte en (12, y)) : rail de x = 72 à 327 (valeur 0 à 255 = x - 72), poignée
              7 x 16 centrée sur 72 + v ; la valeur en chiffres en (340, y). Clic, glisser, molette (1 par cran).
   y 168      trait SOMBRE.
   y 176      « Souris : ×1,00 » en (12, 176) (vitesse / 16, deux décimales). y 198 : « lente » en (12, 198), rail de x = 72 à 312
              (4 à 64 : x = 72 + 4 (v - 4)), « rapide » en (324, 198).
   y 222-277  la zone d'essai, BLANC à bord noir, (12, 222, 376 x 56) : un carré rouge de 14 x 14 qu'on clique ; il saute ailleurs.
              « Essai : clique le carré (n) » en haut à gauche, n le nombre de carrés cliqués.
   y 286      trait SOMBRE.
   y 296-319  « Heure » en (12, 300) ; les heures dans un champ 32 x 24 en (68, 296), « : » en (104, 300), les minutes en (116, 296). Le champ
              choisi (clic) a le fond BLEU et le texte BLANC. Molette sur un champ : ± 1 (en boucle). Au clavier : deux chiffres, flèches
              haut et bas, Tab change de champ. Une case 14 x 14 en (176, 301), et « heure de départ » en (196, 300).
   y 330-355  boutons « Enregistrer » (12, 330, 120 x 26) et « Annuler » (144, 330, 96 x 26) : BLANC à bord noir.
   y 362      le message, en (12, 362).

   « Annuler », « Fermer » et Échap remettent le fond et la souris comme à l'ouverture (ou comme au dernier « Enregistrer ») ;
   Échap et « Fermer » ferment ensuite, « Annuler » non. L'heure n'est jamais remise. Ctrl+S enregistre.

   Messages : « Enregistré dans REGLAGES.TXT. » ; « Annulé. » ; « Carte pleine : rien n'est changé. » ; « La carte ne s'écrit pas. » ;
   « REGLAGES.TXT ne se lit pas. » ; « REGLAGES.TXT trop long : pas touché. » (plus de 2 500 octets).

   L'écriture de REGLAGES.TXT : les lignes inconnues et les commentaires restent, octet pour octet (fins de ligne \r\n gardées).
   La première ligne « fond= » et la première « souris= » sont remplacées sur place (les suivantes enlevées) ; absentes, elles sont
   ajoutées à la fin. « heure=HH:MM » seulement si la case est cochée (cochée à l'ouverture si le fichier en a une) ; la ligne du
   fichier reste telle quelle tant qu'on n'a ni changé l'heure ni recoché la case ; décochée, les lignes « heure= » sont enlevées.
   Le noyau ne lit que les 1 024 premiers caractères : si une de nos lignes tombait au-delà, elles passent toutes en tête. */
#include "irx.h"
#include "im1.h"
#include "plus.h"

enum { L = 400, H = 384, TMAX = 2500, NCOUL = 12 };
enum { K_FOND = 0, K_SOURIS, K_HEURE, NK };

int f;
int fond, vitesse;                 /* les réglages montrés */
int fond0, vitesse0;               /* à l'ouverture (ou au dernier enregistrement) */
int rv[3];                         /* rouge, vert, bleu, de 0 à 255 */
int coul[NCOUL];
int hh, mm;                        /* l'heure montrée */
int champ = -1;                    /* 0 : heures, 1 : minutes */
int chiffres;                      /* chiffres déjà tapés dans le champ */
int depart, depart_fichier, heure_changee;
int saisi = -1;                    /* le curseur qu'on tient : 0-2 couleurs, 3 souris */
int cible_x = 180, cible_y = 30, touches, graine = 1;
char msg[48];
char t[TMAX + 80], s[TMAX + 160];  /* le fichier lu, le fichier à écrire */
int ligne_new[20];

int composante(int c, int k) {     /* RGB565 -> 0 à 255 */
    int v;
    if (k == 0) { v = c >> 11 & 31; return v << 3 | v >> 2; }
    if (k == 1) { v = c >> 5 & 63; return v << 2 | v >> 4; }
    v = c & 31;
    return v << 3 | v >> 2;
}

void cadre(int x, int y, int l, int h, int c, int bord) {
    rect(f, x, y, l, h, bord);
    rect(f, x + 1, y + 1, l - 2, h - 2, c);
}

char *cat(char *d, char *x) { while (*x) *d++ = *x++; *d = 0; return d; }

char *nombre(char *d, int n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}

char *deux(char *d, int n) {
    *d++ = '0' + n / 10;
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}

/* ---- le dessin ---- */
void dessine_fond(void) {          /* les 12 cases, l'aperçu, les curseurs rouge, vert, bleu */
    char b[8];
    int i, x, y, k;
    rect(f, 0, 24, L, 144, GRIS);
    for (i = 0; i < NCOUL; i++) {
        x = 12 + 50 * (i % 6);
        y = 28 + 30 * (i / 6);
        if (coul[i] == fond) {
            rect(f, x - 3, y - 3, 50, 30, NOIR);
            rect(f, x - 2, y - 2, 48, 28, BLANC);
        }
        cadre(x, y, 44, 24, coul[i], NOIR);
    }
    cadre(326, 28, 60, 54, fond, NOIR);
    for (k = 0; k < 3; k++) {
        y = 92 + 24 * k;
        texte(f, 12, y, k == 0 ? "Rouge" : k == 1 ? "Vert" : "Bleu", NOIR, TRANSPARENT);
        rect(f, 72, y + 6, 256, 4, SOMBRE);
        rect(f, 72, y + 7, rv[k], 2, k == 0 ? rvb(220, 0, 0) : k == 1 ? rvb(0, 150, 0) : rvb(0, 0, 220));
        cadre(72 + rv[k] - 3, y, 7, 16, BLANC, NOIR);
        nombre(b, rv[k]);
        texte(f, 340, y, b, NOIR, TRANSPARENT);
    }
}

void dessine_souris(void) {
    char b[24], *p;
    int v;
    rect(f, 0, 174, L, 44, GRIS);
    v = vitesse * 25 >> 2;         /* centièmes */
    p = cat(b, "Souris : \xD7");
    p = nombre(p, v / 100);
    *p++ = ',';
    deux(p, v % 100);
    texte(f, 12, 176, b, NOIR, TRANSPARENT);
    texte(f, 12, 198, "lente", NOIR, TRANSPARENT);
    rect(f, 72, 204, 241, 4, SOMBRE);
    cadre(72 + 4 * (vitesse - 4) - 3, 198, 7, 16, BLANC, NOIR);
    texte(f, 324, 198, "rapide", NOIR, TRANSPARENT);
}

void dessine_essai(void) {
    char b[40], *p;
    cadre(12, 222, 376, 56, BLANC, NOIR);
    p = cat(b, "Essai : clique le carr\xE9 (");
    p = nombre(p, touches);
    cat(p, ")");
    texte(f, 18, 224, b, SOMBRE, BLANC);
    cadre(12 + cible_x, 222 + cible_y, 14, 14, rvb(220, 30, 30), NOIR);
}

void dessine_heure(void) {
    char b[4];
    int k, x;
    rect(f, 0, 292, L, 30, GRIS);
    texte(f, 12, 300, "Heure", NOIR, TRANSPARENT);
    for (k = 0; k < 2; k++) {
        x = k ? 116 : 68;
        cadre(x, 296, 32, 24, champ == k ? BLEU : BLANC, NOIR);
        deux(b, k ? mm : hh);
        texte(f, x + 8, 300, b, champ == k ? BLANC : NOIR, TRANSPARENT);
    }
    texte(f, 104, 300, ":", NOIR, TRANSPARENT);
    cadre(176, 301, 14, 14, BLANC, NOIR);
    if (depart) {
        ligne(f, 179, 307, 182, 311, NOIR);
        ligne(f, 179, 308, 182, 312, NOIR);
        ligne(f, 182, 311, 187, 304, NOIR);
        ligne(f, 182, 312, 187, 305, NOIR);
    }
    texte(f, 196, 300, "heure de d\xE9part", NOIR, TRANSPARENT);
}

void dessine_message(void) {
    rect(f, 0, 362, L, 16, GRIS);
    texte(f, 12, 362, msg, NOIR, TRANSPARENT);
}

void bouton(int x, int l, char *s2) {
    cadre(x, 330, l, 26, BLANC, NOIR);
    texte(f, x + (l - 8 * strlen(s2)) / 2, 335, s2, NOIR, TRANSPARENT);
}

void dessine(void) {
    effacer(f, GRIS);
    texte(f, 12, 8, "Fond du bureau", NOIR, TRANSPARENT);
    dessine_fond();
    rect(f, 12, 168, L - 24, 1, SOMBRE);
    dessine_souris();
    dessine_essai();
    rect(f, 12, 286, L - 24, 1, SOMBRE);
    dessine_heure();
    bouton(12, 120, "Enregistrer");
    bouton(144, 96, "Annuler");
    dessine_message();
}

void message(char *x) {
    strcpy(msg, x);
    dessine_message();
}

/* ---- les réglages ---- */
void depuis_fond(int c) {
    int k;
    fond = c;
    for (k = 0; k < 3; k++) rv[k] = composante(c, k);
    reglage(REG_ECRIT + REG_FOND, c);
}

void met_composante(int k, int v) {
    if (v < 0) v = 0;
    if (v > 255) v = 255;
    if (v == rv[k]) return;
    rv[k] = v;
    fond = rvb(rv[0], rv[1], rv[2]);
    reglage(REG_ECRIT + REG_FOND, fond);
    dessine_fond();
}

void met_vitesse(int v) {
    if (v < 4) v = 4;
    if (v > 64) v = 64;
    if (v == vitesse) return;
    vitesse = v;
    reglage(REG_ECRIT + REG_SOURIS, v);
    dessine_souris();
}

void change_champ(int k, int v) {  /* le champ k prend la valeur v : l'heure est réglée tout de suite */
    int h, m, sec;
    heure(&h, &m, &sec);
    if (k) mm = (v + 60) % 60; else hh = (v + 24) % 24;
    regler_heure(hh, mm, sec);
    heure_changee = 1;
    dessine_heure();
}

void revient(void) {
    depuis_fond(fond0);
    vitesse = vitesse0;
    reglage(REG_ECRIT + REG_SOURIS, vitesse);
}

/* ---- REGLAGES.TXT ---- */
/* t = le fichier ; rend sa longueur, 0 s'il n'existe pas, -1 s'il ne se lit pas, -2 s'il est trop long */
int lit(void) {
    int d[3], n, k, i, r;
    int w[128];
    r = fichier_op(4, "/REGLAGES.TXT", d);
    if (r == -1) return 0;
    if (r || (d[2] & 0x10)) return -1;
    if (d[0] || (unsigned)d[1] > TMAX) return -2;
    n = d[1];
    if (!n) return 0;
    if (!ouvrir("/REGLAGES.TXT")) return -1;
    for (k = 0; k < n; k += 2 * nbfic) {
        if (apific(7, w, 0, 128) || !nbfic) return -1;
        for (i = 0; i < nbfic; i++) {
            t[k + 2 * i] = (unsigned)w[i] >> 8;
            t[k + 2 * i + 1] = w[i] & 255;
        }
    }
    t[n] = 0;
    return n;
}

int genre_ligne(char *p) {         /* -1 : ligne inconnue ou commentaire ; sinon K_... */
    char *noms, c;
    int k, i;
    for (k = 0; k < NK; k++) {
        noms = k == K_FOND ? "FOND=" : k == K_SOURIS ? "SOURIS=" : "HEURE=";
        for (i = 0; noms[i]; i++) {
            c = p[i];
            if (c >= 'a' && c <= 'z') c -= 32;
            if (c != noms[i]) break;
        }
        if (!noms[i]) return k;
    }
    return -1;
}

char *valeur(char *d, int k) {     /* la ligne du réglage k, sans fin de ligne */
    int i, v;
    if (k == K_FOND) {
        d = cat(d, "fond=");
        for (i = 0; i < 3; i++) {
            v = rv[i];
            *d++ = "0123456789ABCDEF"[v >> 4];
            *d++ = "0123456789ABCDEF"[v & 15];
        }
        *d = 0;
        return d;
    }
    if (k == K_SOURIS) return nombre(cat(d, "souris="), vitesse);
    d = deux(cat(d, "heure="), hh);
    *d++ = ':';
    return deux(d, mm);
}

/* Compose le nouveau fichier dans s. tete : nos lignes d'abord. Rend sa longueur, ou -1 si une de nos lignes finit au-delà des
   1 024 premiers caractères (\r ôtés), ou -2 s'il ne tient pas. */
int compose(int n, int tete) {
    int i, j, k, fin, crlf, faits[NK], veut[NK], cr, loin;
    char *d;
    crlf = 0;
    for (i = 0; i < n; i++)
        if (t[i] == '\n') { crlf = i && t[i - 1] == '\r'; break; }
    veut[K_FOND] = veut[K_SOURIS] = 1;
    veut[K_HEURE] = depart;
    faits[0] = faits[1] = faits[2] = 0;
    d = s;
    cr = loin = 0;
    if (tete)
        for (k = 0; k < NK; k++)
            if (veut[k]) {
                if (k == K_HEURE && !heure_changee && depart_fichier) continue;    /* gardée à sa place */
                d = valeur(d, k);
                if (crlf) *d++ = '\r';
                *d++ = '\n';
                faits[k] = 1;
            }
    for (i = 0; i < n; i = j) {
        for (j = i; j < n && t[j] != '\n'; j++) ;
        fin = j;
        if (j < n) j++;            /* la ligne : i à j, son texte : i à fin */
        if (fin > i && t[fin - 1] == '\r') fin--;
        k = genre_ligne(t + i);
        if (k >= 0) {
            if (!veut[k] || faits[k]) continue;
            faits[k] = 1;
            if (k == K_HEURE && !heure_changee && depart_fichier) {
                while (i < j) *d++ = t[i++];
            } else {
                d = valeur(d, k);
                for (i = fin; i < j; i++) *d++ = t[i];
            }
            if (j == n && (d == s || d[-1] != '\n')) { if (crlf) *d++ = '\r'; *d++ = '\n'; }
        } else while (i < j) *d++ = t[i++];
        if (k >= 0) {
            int q;
            cr = 0;
            for (q = 0; q < d - s; q++) cr += s[q] == '\r';
            if (d - s - cr - 1 > 1024) loin = 1;
        }
        if (d - s > TMAX + 60) return -2;
    }
    for (k = 0; k < NK; k++)
        if (veut[k] && !faits[k]) {
            if (d != s && d[-1] != '\n') { if (crlf) *d++ = '\r'; *d++ = '\n'; }
            d = valeur(d, k);
            if (crlf) *d++ = '\r';
            *d++ = '\n';
            cr = 0;
            for (i = 0; i < d - s; i++) cr += s[i] == '\r';
            if (d - s - cr - 1 > 1024) loin = 1;
        }
    return loin && !tete ? -1 : d - s;
}

void enregistre(void) {
    int n, m, i, r;
    n = lit();
    if (n == -2) { message("REGLAGES.TXT trop long : pas touch\xE9."); return; }
    if (n < 0) { message("REGLAGES.TXT ne se lit pas."); return; }
    m = compose(n, 0);
    if (m == -1) m = compose(n, 1);
    if (m < 0) { message("REGLAGES.TXT trop long : pas touch\xE9."); return; }
    necrire = erfic = 0;
    r = fichier_op(2, "/REGLAGES.TXT", 0);
    if (r) { message(r == -7 ? "Carte pleine : rien n'est chang\xE9." : "La carte ne s'\xE9" "crit pas."); return; }
    for (i = 0; i < m; i++) ecrire(s[i]);
    if (!fermer()) { message("Carte pleine : rien n'est chang\xE9."); return; }
    fond0 = fond;
    vitesse0 = vitesse;
    depart_fichier = depart;
    if (depart) heure_changee = 0;
    message("Enregistr\xE9 dans REGLAGES.TXT.");
}

void au_depart(void) {             /* la case « heure de départ » : cochée si le fichier a une ligne « heure= » */
    int n, i;
    n = lit();
    for (i = 0; i < n; i++)
        if ((!i || t[i - 1] == '\n') && genre_ligne(t + i) == K_HEURE) depart = depart_fichier = 1;
}

/* ---- la souris et le clavier ---- */
void tire(int x) {
    if (saisi < 3) met_composante(saisi, x - 72);
    else met_vitesse(4 + (x - 72 + 2) / 4);
}

int dans(int x, int y, int x0, int y0, int l, int h) { return x >= x0 && x < x0 + l && y >= y0 && y < y0 + h; }

void clic(int x, int y) {
    int i, k;
    for (i = 0; i < NCOUL; i++)
        if (dans(x, y, 12 + 50 * (i % 6), 28 + 30 * (i / 6), 44, 24)) { depuis_fond(coul[i]); dessine_fond(); return; }
    for (k = 0; k < 3; k++)
        if (dans(x, y, 66, 92 + 24 * k, 268, 16)) { saisi = k; tire(x); return; }
    if (dans(x, y, 66, 196, 253, 20)) { saisi = 3; tire(x); return; }
    if (dans(x, y, 12 + cible_x, 222 + cible_y, 14, 14)) {
        touches++;
        graine = graine * 25173 + 13849;
        cible_x = 6 + (unsigned)graine % 350;
        cible_y = 18 + (ms() + touches * 7) % 22;
        dessine_essai();
        return;
    }
    if (dans(x, y, 68, 296, 32, 24) || dans(x, y, 116, 296, 32, 24)) {
        champ = x >= 116;
        chiffres = 0;
        dessine_heure();
        return;
    }
    if (dans(x, y, 172, 298, 150, 20)) {
        depart = !depart;
        if (depart) heure_changee = 1;
        dessine_heure();
        return;
    }
    if (dans(x, y, 12, 330, 120, 26)) enregistre();
    else if (dans(x, y, 144, 330, 96, 26)) {
        revient();
        dessine_fond();
        dessine_souris();
        message("Annul\xE9.");
    }
}

void molette(int x, int y, int n) {
    int k;
    for (k = 0; k < 3; k++)
        if (dans(x, y, 66, 92 + 24 * k, 300, 16)) met_composante(k, rv[k] + n);
    if (dans(x, y, 66, 196, 253, 20)) met_vitesse(vitesse + n);
    if (dans(x, y, 68, 296, 32, 24)) change_champ(0, hh + n % 24);
    if (dans(x, y, 116, 296, 32, 24)) change_champ(1, mm + n % 60);
}

int touche(int c, int mods) {      /* 0 : quitter */
    int v, max, h, m, sec;
    if (c == T_ECHAP) return 0;
    if (mods & 0x11) {
        if (c == 's' || c == 'S') enregistre();
        return 1;
    }
    if (c == T_TAB) { champ = champ == 0; chiffres = 0; dessine_heure(); return 1; }
    if (champ < 0) return 1;
    max = champ ? 59 : 23;
    v = champ ? mm : hh;
    if (c == T_HAUT) change_champ(champ, v + 1);
    else if (c == T_BAS) change_champ(champ, v + max);
    else if (c >= '0' && c <= '9') {
        c -= '0';
        if (chiffres == 1 && v * 10 + c <= max) { change_champ(champ, v * 10 + c); chiffres = 2; }
        else { change_champ(champ, c); chiffres = 1; }
        if (chiffres == 2 || v > max) chiffres = 0;
    } else if (c == T_ENTREE) { champ = -1; heure(&h, &m, &sec); dessine_heure(); }
    return 1;
}

int trop_vieux(void) {
    struct evt e;
    f = fenetre("R\xE9glages", 360, 48);
    if (f < 0) return 1;
    effacer(f, GRIS);
    texte(f, 8, 8, "Il faut un noyau 0x0F01 ou plus r\xE9" "cent.", NOIR, TRANSPARENT);
    montrer(f);
    for (;;) {
        evenement(f, &e);
        if (e.type == FERMER || e.type == TOUCHE || e.type == APPUI) return 1;
    }
}

int main(void) {
    struct evt e;
    int k, h, m, sec;
    if (version() < 0x0F01) return trop_vieux();
    f = fenetre("R\xE9glages", L, H);
    if (f < 0) return 1;
    coul[0] = 0x4518;           coul[1] = rvb(0, 128, 128);    coul[2] = rvb(40, 110, 70);
    coul[3] = rvb(100, 80, 150); coul[4] = rvb(128, 40, 50);   coul[5] = rvb(190, 110, 40);
    coul[6] = rvb(70, 80, 100);  coul[7] = rvb(128, 128, 128); coul[8] = rvb(16, 16, 16);
    coul[9] = rvb(110, 170, 220); coul[10] = rvb(180, 100, 140); coul[11] = rvb(180, 160, 110);
    fond = fond0 = reglage(REG_FOND, 0);
    for (k = 0; k < 3; k++) rv[k] = composante(fond, k);
    vitesse = vitesse0 = reglage(REG_SOURIS, 0);
    heure(&hh, &mm, &sec);
    au_depart();
    dessine();
    montrer(f);
    images(f, 1);                  /* l'heure qui passe : on ne redessine qu'au changement de minute */
    for (;;) {
        evenement(f, &e);
        if (e.type == FERMER) break;
        if (e.type == IMAGE) {
            heure(&h, &m, &sec);
            if (h == hh && m == mm) continue;
            hh = h;
            mm = m;
            dessine_heure();
        } else if (e.type == APPUI && e.boutons == B_GAUCHE) clic(e.x, e.y);
        else if (e.type == BOUGE && saisi >= 0 && (e.boutons & B_GAUCHE)) tire(e.x);
        else if (e.type == LACHE) saisi = -1;
        else if (e.type == MOLETTE) molette(e.x, e.y, e.touche);
        else if (e.type == TOUCHE) { if (!touche(e.touche, e.mods)) break; }
        else continue;
        montrer(f);
    }
    revient();
    fermer_fenetre(f);
    return 0;
}
