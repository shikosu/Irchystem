/* fichiers.c : FICHIERS.IRX, le gestionnaire de fichiers (rapport 34). « fichiers [DOSSIER] » : ce dossier, sinon le dossier
   courant. Plusieurs fenêtres : plusieurs fois le programme.

   ---- La fenêtre : « Fichiers », 440 x 380 à l'ouverture ----
     y 0-20      le chemin, fond GRIS : le bouton « ^ » (x 2-21, y 2-18) puis le chemin en x = 28 (s'il est trop long : « ... » et
                 sa fin). Trait noir en y = 21.
     y 22-327    la liste, fond BLANC : 17 lignes de 18 px (ligne i : y = 22 + 18 i). Icône 16 x 16 en x = 6, nom en x = 28 ; à
                 droite, fini en x = 420 : « dossier » ou la taille exacte en octets, les milliers séparés d'une espace (« 1 204 »).
                 Ligne choisie : fond BLEU, texte BLANC. Ascenseur en x 428-439 : piste GRIS, curseur SOMBRE ; un clic sur la
                 piste monte ou descend d'une page.
     y 328-353   les boutons, fond GRIS, trait noir en y = 328 ; chacun de y 330 à 351, fond BLANC, bord noir : « Ouvrir » (x 3),
                 « Copier » (63), « Couper » (123), « Coller » (183), « Renommer » (243), « Suppr. » (319), « +Doss. » (379).
                 Texte NOIR, ou SOMBRE quand le bouton ne peut rien faire.
     y 354-379   l'état, fond GRIS, trait noir en y = 354, texte en (6, 359). À gauche : « 12 éléments » (« 1 élément »,
                 « dossier vide ») ou « 3 choisis, 4 132 octets » (« 1 choisi, 1 204 octets » ; les dossiers comptent pour 0).
                 À droite : « 12 Mo libres » (sous 10 Mo : « 9 216 Ko libres »), « place : calcul... » pendant le compte,
                 « place : ? » si la carte ne se lit pas. Un message prend toute la ligne jusqu'à l'action suivante.
   Icônes : dossier (jaune), programme .IRX .IMX (petite fenêtre à barre bleue), texte .TXT .C .H .S .SH .ASM (page à lignes),
   image et vidéo .IMA .IMV (cadre vert à montagne), objet 3D .OBJ .V3D (cube en traits rouges), autre (page cornée).

   ---- Messages du bas ----
     « 400 premiers sur N »                      « la carte ne se lit pas »
     « NOM : dossier introuvable »               « NOM : introuvable »
     « pas de programme pour NOM »               « NOM : se lance depuis le Terminal » (un .IRX de /BIN)
     « PROG.IRX introuvable »                    « plus de place pour PROG.IRX »
     « chemin trop long »
*/
#include "irx.h"
#include "im1.h"
#include "banques.h"
#include "arret.h"

enum { L0 = 440, H0 = 380, YL = 22, RH = 18, BAS = 52, MAXE = 400, NNOM = 13, TE = 16, PMAX = 128, COURT = 63 };
enum { G_DOSSIER = 0, G_PROG, G_TEXTE, G_IMAGE, G_OBJET, G_AUTRE };
enum { K_F2 = 0x13B, K_F5 = 0x13E, K_F7 = 0x140 };
enum { NBT = 7, B_OUVRIR = 0, B_COPIER, B_COUPER, B_COLLER, B_RENOMMER, B_SUPPR, B_DOSS };

int f;                             /* la fenêtre */
int L = L0, H = H0, NR = 17;       /* sa zone utile, ses lignes */
char ici[PMAX];                    /* le dossier montré : « / » ou « /A/B » */

/* ---- les entrées : TE mots chacune dans banque(0) (nom, genre et attributs, taille) ; ord[] : leur ordre ---- */
int bk_e, bk_x;                    /* les banques des entrées, et des noms gardés pendant qu'on relit */
int ord[MAXE], sel[MAXE], ne;      /* à la place i : la case de l'entrée, choisie ou non */
int haut, cur = -1, ancre = -1;    /* 1re ligne montrée, ligne du clavier, départ d'un choix par Maj */
int ent[TE];                       /* l'entrée lue : ent[0..12] le nom, ent[13] genre << 8 | attributs, ent[14] et [15] la taille */
int ent2[TE];
char msg[80];                      /* le message du bas */
int libre_t[5], libre_et;          /* place_carte : 1 le compte est en cours, 0 fait, -1 raté */
unsigned clic_t;                   /* le dernier appui, pour le double clic */
int clic_i = -1;

/* ---- textes ---- */
char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

/* h:l sur 32 bits, les milliers séparés d'une espace ; rend la fin */
char *nombre(char *d, unsigned h, unsigned l) {
    char t[16];
    int k, c;
    unsigned x, q, r;
    k = c = 0;
    do {
        r = h % 10;
        h /= 10;
        x = r << 8 | l >> 8;
        q = x / 10;
        r = x % 10;
        x = r << 8 | (l & 255);
        l = q << 8 | x / 10;
        if (c == 3) { t[k++] = ' '; c = 0; }
        t[k++] = '0' + x % 10;
        c++;
    } while (h || l);
    while (k) *d++ = t[--k];
    *d = 0;
    return d;
}

char *nb(char *d, unsigned n) { return nombre(d, 0, n); }

void message(char *s) {
    int i;
    for (i = 0; i < 78 && s[i]; i++) msg[i] = s[i];
    msg[i] = 0;
}

void message2(char *nom, char *s) {   /* « NOM : s » */
    char t[160];
    cat(cat(cat(t, nom), " : "), s);
    message(t);
}

void message3(char *a, char *b) {
    char t[160];
    cat(cat(t, a), b);
    message(t);
}

/* ---- chemins ----
   Un chemin passé au noyau tient en 63 caractères : au-delà, on se place dans un des dossiers du début et on donne la suite.
   Le programme reste sinon à la racine : il ne retient aucun dossier (un dossier courant ne s'enlève pas). */
int deplace_cd;                    /* 1 : court() a changé de dossier */
char ct[PMAX];

char *court(char *p) {
    int n, k, i;
    n = strlen(p);
    if (n <= COURT) return p;
    for (k = 0, i = 1; i <= COURT && i < n; i++) if (p[i] == '/') k = i;
    for (i = 0; i < k; i++) ct[i] = p[i];
    ct[k] = 0;
    changer_dossier(ct);
    deplace_cd = 1;
    return p + k + 1;
}

void revient(void) {
    if (deplace_cd) changer_dossier("/");
    deplace_cd = 0;
}

int op(int o, char *p, int *t) {
    int r;
    r = fichier_op(o, court(p), t);
    revient();
    return r;
}

int liste(char *p, int n, char *nom, int *t) {
    int r;
    r = lister(court(p), n, nom, t);
    revient();
    return r;
}

/* d <- dir/nom ; 0 si c'est trop long */
int joint(char *d, char *dir, char *nom) {
    int n;
    n = strlen(dir);
    if (n + strlen(nom) + 2 > PMAX) return 0;
    if (d != dir) strcpy(d, dir);
    if (n > 1) d[n++] = '/';
    strcpy(d + n, nom);
    return 1;
}

char *dernier(char *p) {           /* le dernier nom d'un chemin */
    char *q;
    for (q = p; *p; p++) if (*p == '/') q = p + 1;
    return q;
}

void parent(char *p) {             /* coupe le dernier nom ; « / » reste « / » */
    char *q;
    q = dernier(p);
    if (q > p + 1) q--;
    *q = 0;
}

int egal_ext(char *n, char *e) {   /* l'extension de n est e (sans le point) */
    int i;
    for (i = 0; n[i] && n[i] != '.'; i++) ;
    return n[i] && !strcmp(n + i + 1, e);
}

int genre_de(char *n, int attr) {
    if (attr & 0x10) return G_DOSSIER;
    if (egal_ext(n, "IRX") || egal_ext(n, "IMX")) return G_PROG;
    if (egal_ext(n, "TXT") || egal_ext(n, "C") || egal_ext(n, "H") || egal_ext(n, "S") || egal_ext(n, "SH") || egal_ext(n, "ASM")) return G_TEXTE;
    if (egal_ext(n, "IMA") || egal_ext(n, "IMV")) return G_IMAGE;
    if (egal_ext(n, "OBJ") || egal_ext(n, "V3D")) return G_OBJET;
    return G_AUTRE;
}

/* ---- la liste ---- */
void ent_lit(int i, int *d) { lire_banque(bk_e, ord[i] * TE, d, TE); }
int ent_genre(int *e) { return e[13] >> 8; }

int avant(int *a, int *b) {        /* a se range avant b : les dossiers, puis par nom */
    int x, y;
    x = ent_genre(a) != G_DOSSIER;
    y = ent_genre(b) != G_DOSSIER;
    if (x != y) return x < y;
    return strcmp(a, b) < 0;
}

int cherche_nom(char *nom) {       /* sa place, ou -1 */
    int i;
    for (i = 0; i < ne; i++) {
        ent_lit(i, ent2);
        if (!strcmp(ent2, nom)) return i;
    }
    return -1;
}

/* Relit le dossier ; ne garde rien de choisi. */
void lit_dossier(void) {
    int t[3], n, r, a, b, m, i;
    char nom[16];
    ne = 0;
    haut = 0;
    cur = ancre = clic_i = -1;
    for (n = 0; (r = liste(ici, n, nom, t)) > 0; n++) {
        if (ne == MAXE) continue;
        for (i = 0; i < NNOM; i++) ent[i] = 0;
        strcpy(ent, nom);
        ent[13] = genre_de(nom, t[2]) << 8 | (t[2] & 255);
        ent[14] = t[0];
        ent[15] = t[1];
        ecrire_banque(bk_e, ne * TE, ent, TE);
        for (a = 0, b = ne; a < b; ) {      /* sa place, par moitiés */
            m = (a + b) >> 1;
            ent_lit(m, ent2);
            if (avant(ent, ent2)) b = m;
            else a = m + 1;
        }
        for (i = ne; i > a; i--) ord[i] = ord[i - 1];
        ord[a] = ne;
        sel[ne] = 0;
        ne++;
    }
    if (r < 0) message("la carte ne se lit pas");
    else if (n > MAXE) {
        char s[40];
        nb(cat(s, "400 premiers sur "), n);
        message(s);
    }
}

int nsel(void) {
    int i, n;
    for (i = n = 0; i < ne; i++) n += sel[i];
    return n;
}

int premier_sel(void) {
    int i;
    for (i = 0; i < ne; i++) if (sel[i]) return i;
    return -1;
}

void vide_sel(void) {
    int i;
    for (i = 0; i < ne; i++) sel[i] = 0;
}

/* ---- le dessin ---- */
void cadre(int x, int y, int l, int h, int c) {
    rect(f, x, y, l, 1, c);
    rect(f, x, y + h - 1, l, 1, c);
    rect(f, x, y, 1, h, c);
    rect(f, x + l - 1, y, 1, h, c);
}

void page_blanche(int x, int y) {
    rect(f, x + 2, y, 12, 16, BLANC);
    cadre(x + 2, y, 12, 16, NOIR);
}

void icone(int x, int y, int g) {
    int k;
    if (g == G_DOSSIER) {
        rect(f, x, y + 2, 7, 3, NOIR);
        rect(f, x + 1, y + 3, 5, 2, 0xFE60);
        rect(f, x, y + 4, 16, 11, NOIR);
        rect(f, x + 1, y + 5, 14, 9, 0xFE60);
    } else if (g == G_PROG) {
        rect(f, x + 1, y + 2, 14, 12, BLANC);
        rect(f, x + 1, y + 2, 14, 4, BLEU);
        cadre(x, y + 1, 16, 14, NOIR);
        rect(f, x + 3, y + 8, 6, 1, SOMBRE);
        rect(f, x + 3, y + 11, 9, 1, SOMBRE);
    } else if (g == G_IMAGE) {
        rect(f, x + 1, y + 2, 14, 12, 0x9E1F);
        cadre(x, y + 1, 16, 14, NOIR);
        rect(f, x + 3, y + 4, 3, 3, 0xFE60);
        for (k = 0; k < 6; k++) rect(f, x + 9 - k, y + 8 + k, 2 * k + 1, 1, 0x2444);
    } else if (g == G_OBJET) {
        cadre(x + 1, y + 5, 10, 10, 0xB000);
        cadre(x + 5, y + 1, 10, 10, 0xB000);
        ligne(f, x + 1, y + 5, x + 5, y + 1, 0xB000);
        ligne(f, x + 10, y + 5, x + 14, y + 1, 0xB000);
        ligne(f, x + 1, y + 14, x + 5, y + 10, 0xB000);
        ligne(f, x + 10, y + 14, x + 14, y + 10, 0xB000);
    } else {
        page_blanche(x, y);
        if (g == G_TEXTE) for (k = 4; k < 14; k += 3) rect(f, x + 4, y + k, 8, 1, SOMBRE);
        else {
            rect(f, x + 9, y, 5, 5, GRIS);
            cadre(x + 9, y, 5, 5, NOIR);
        }
    }
}

void dessine_ligne(int k) {        /* la k-ième ligne montrée */
    int i, y, fond, enc;
    char s[20];
    i = haut + k;
    y = YL + RH * k;
    fond = i < ne && sel[i] ? BLEU : BLANC;
    enc = i < ne && sel[i] ? BLANC : NOIR;
    rect(f, 0, y, L - 12, RH, fond);
    if (i >= ne) return;
    ent_lit(i, ent);
    icone(6, y + 1, ent_genre(ent));
    texte(f, 28, y + 1, ent, enc, fond);
    if (ent_genre(ent) == G_DOSSIER) strcpy(s, "dossier");
    else nombre(s, ent[14], ent[15]);
    texte(f, L - 20 - 8 * strlen(s), y + 1, s, enc, fond);
}

int ascenseur(int *y) {            /* sa hauteur ; *y : son haut */
    int t, h;
    t = RH * NR - 4;
    if (ne <= NR) { *y = YL + 2; return t; }
    h = t / (ne / NR + 1);
    if (h < 12) h = 12;
    *y = YL + 2 + mulhu((t - h) * haut, 65535u / (ne - NR) + 1);
    return h;
}

void dessine_liste(void) {
    int k, y, h;
    for (k = 0; k < NR; k++) dessine_ligne(k);
    rect(f, 0, YL + RH * NR, L - 12, H - BAS - YL - RH * NR, BLANC);
    rect(f, L - 12, YL, 12, H - BAS - YL, GRIS);
    if (ne <= NR) return;
    h = ascenseur(&y);
    rect(f, L - 10, y, 8, h, SOMBRE);
}

void dessine_chemin(void) {
    char s[80];
    int n, m;
    rect(f, 0, 0, L, YL - 1, GRIS);
    rect(f, 0, YL - 1, L, 1, NOIR);
    rect(f, 2, 2, 20, 17, BLANC);
    cadre(2, 2, 20, 17, NOIR);
    texte(f, 8, 3, "^", ici[1] ? NOIR : SOMBRE, TRANSPARENT);
    n = strlen(ici);
    m = (L - 34) >> 3;
    if (m > 70) m = 70;
    if (n <= m) strcpy(s, ici);
    else cat(cat(s, "..."), ici + n - m + 3);
    texte(f, 28, 3, s, NOIR, TRANSPARENT);
}

char *nom_bouton[NBT] = { "Ouvrir", "Copier", "Couper", "Coller", "Renommer", "Suppr.", "+Doss." };
int x_bouton[NBT] = { 3, 63, 123, 183, 243, 319, 379 };
int l_bouton(int b) { return 8 * strlen(nom_bouton[b]) + 10; }

int cnb;                           /* le presse-papiers de la fenêtre : nombre de noms */

int peut(int b) {
    int n;
    if (b == B_DOSS) return 1;
    if (b == B_COLLER) return cnb > 0;
    n = nsel();
    if (b == B_OUVRIR || b == B_RENOMMER) return n == 1;
    return n > 0;
}

void bouton(int x, int y, int l, char *s, int encre) {
    rect(f, x, y, l, 22, BLANC);
    cadre(x, y, l, 22, NOIR);
    texte(f, x + ((l - 8 * strlen(s)) >> 1), y + 3, s, encre, TRANSPARENT);
}

void dessine_boutons(void) {
    int b;
    rect(f, 0, H - BAS, L, 26, GRIS);
    rect(f, 0, H - BAS, L, 1, NOIR);
    for (b = 0; b < NBT; b++) bouton(x_bouton[b], H - BAS + 2, l_bouton(b), nom_bouton[b], peut(b) ? NOIR : SOMBRE);
}

void dessine_etat(void) {
    char s[80], *p;
    int i, n;
    unsigned h, l;
    rect(f, 0, H - 26, L, 26, GRIS);
    rect(f, 0, H - 26, L, 1, NOIR);
    if (msg[0]) {
        for (i = 0; msg[i] && i < (L - 8) >> 3 && i < 78; i++) s[i] = msg[i];
        s[i] = 0;
        texte(f, 6, H - 21, s, NOIR, TRANSPARENT);
        return;
    }
    n = nsel();
    if (n) {
        h = l = 0;
        for (i = 0; i < ne; i++) if (sel[i]) {
            ent_lit(i, ent);
            if (ent_genre(ent) != G_DOSSIER) {
                l += ent[15];
                if (l < (unsigned)ent[15]) h++;
                h += ent[14];
            }
        }
        p = nb(s, n);
        p = cat(p, n > 1 ? " choisis, " : " choisi, ");
        p = nombre(p, h, l);
        cat(p, " octets");
    } else if (!ne) strcpy(s, "dossier vide");
    else cat(nb(s, ne), ne > 1 ? " \xE9l\xE9ments" : " \xE9l\xE9ment");
    texte(f, 6, H - 21, s, NOIR, TRANSPARENT);
    if (libre_et == 1) strcpy(s, "place : calcul...");
    else if (libre_et) strcpy(s, "place : ?");
    else {
        h = libre_t[0];
        l = libre_t[1];
        if (h || l >= 10240) cat(nb(s, h << 6 | l >> 10), " Mo libres");
        else cat(nb(s, l), " Ko libres");
    }
    texte(f, L - 6 - 8 * strlen(s), H - 21, s, NOIR, TRANSPARENT);
}

void dessine(void) {
    dessine_chemin();
    dessine_liste();
    dessine_boutons();
    dessine_etat();
    montrer(f);
}

/* ---- la place libre, par tranches ---- */
void compte_libre(void) {
    libre_et = 1;
    images(f, 1);
}

void avance_libre(void) {
    int r;
    r = place_carte(libre_t);
    if (r == 1) return;
    libre_et = r;
    images(f, 0);
    dessine_etat();
    montrer(f);
}

/* ---- défiler, choisir ---- */
void cale(void) {
    if (haut > ne - NR) haut = ne - NR;
    if (haut < 0) haut = 0;
}

void montre_ligne(int i) {         /* la ligne i reste visible */
    if (i < haut) haut = i;
    if (i >= haut + NR) haut = i - NR + 1;
    cale();
}

void choisit_seul(int i) {
    vide_sel();
    cur = ancre = i;
    if (i >= 0) {
        sel[i] = 1;
        montre_ligne(i);
    }
}

void jusque(int i) {               /* de l'ancre à i */
    int a, b;
    if (ancre < 0) ancre = cur < 0 ? i : cur;
    a = ancre < i ? ancre : i;
    b = ancre < i ? i : ancre;
    vide_sel();
    for (; a <= b; a++) sel[a] = 1;
    cur = i;
    montre_ligne(i);
}

/* ---- aller dans un dossier, ouvrir ---- */
void entre(char *chemin) {
    int t[3];
    if (strlen(chemin) > COURT) { message("chemin trop long"); return; }
    if (op(4, chemin, t) || !(t[2] & 0x10)) { message2(dernier(chemin), "dossier introuvable"); return; }
    strcpy(ici, chemin);
    msg[0] = 0;
    lit_dossier();
}

void remonte(void) {
    char quitte[16], p[PMAX];
    int i;
    if (!ici[1]) return;
    strcpy(quitte, dernier(ici));
    strcpy(p, ici);
    parent(p);
    entre(p);
    i = cherche_nom(quitte);
    if (i >= 0) choisit_seul(i);
}

/* Relit ; si le dossier n'existe plus, le premier parent qui reste. Ce qui était choisi le reste. */
void relit(void) {
    int i, k, n, h, t[3];
    h = haut;
    for (i = n = 0; i < ne; i++) if (sel[i]) {
        ent_lit(i, ent);
        ecrire_banque(bk_x, n++ * TE, ent, NNOM);
    }
    while (ici[1] && (op(4, ici, t) || !(t[2] & 0x10))) {
        parent(ici);
        n = h = 0;
    }
    lit_dossier();
    for (k = 0; k < n; k++) {
        lire_banque(bk_x, k * TE, ent, NNOM);
        i = cherche_nom(ent);
        if (i >= 0) {
            sel[i] = 1;
            cur = ancre = i;
        }
    }
    haut = h;
    cale();
}

void lance(char *prog, char *nom) {
    int t[3], r;
    if (op(4, prog, t)) { message3(prog + 1, " introuvable"); return; }
    changer_dossier(ici);
    r = lancer_avec(prog, nom, 0);
    changer_dossier("/");
    if (r < 0) message3("plus de place pour ", prog + 1);
}

void ouvre(int i) {
    char p[PMAX], nom[16];
    int g, t[3];
    if (i < 0 || i >= ne) return;
    ent_lit(i, ent);
    g = ent_genre(ent);
    strcpy(nom, ent);
    if (!joint(p, ici, nom)) { message("chemin trop long"); return; }
    if (op(4, p, t) || (t[2] & 0x10) != (ent[13] & 0x10)) { message2(nom, "introuvable"); relit(); return; }
    if (g == G_DOSSIER) entre(p);
    else if (egal_ext(nom, "IRX")) {
        if (!strcmp(ici, "/BIN")) message2(nom, "se lance depuis le Terminal");
        else if (strlen(p) > COURT) message("chemin trop long");
        else lance(p, "");
    } else if (g == G_TEXTE) lance("/EDIT.IRX", nom);
    else if (g == G_IMAGE) lance("/MEDIAS.IRX", nom);
    else if (g == G_OBJET) lance(egal_ext(nom, "OBJ") && op(4, "/VOIR.IRX", t) ? "/MODELE.IRX" : "/VOIR.IRX", nom);
    else message3("pas de programme pour ", nom);
}

/* ---- souris et clavier ---- */
int ligne_a(int x, int y) {        /* l'entrée sous (x, y), ou -1 */
    int k;
    if (x < 0 || x >= L - 12 || y < YL || y >= YL + RH * NR) return -1;
    k = haut + (y - YL) / RH;
    return k < ne ? k : -1;
}

int bouton_a(int x, int y) {
    int b;
    if (y < H - BAS + 2 || y >= H - BAS + 24) return -1;
    for (b = 0; b < NBT; b++) if (x >= x_bouton[b] && x < x_bouton[b] + l_bouton(b)) return b;
    return -1;
}

int ctrl_tenu(void) { return tenue(0x170) || tenue(0x174); }
int maj_tenue(void) { return tenue(0x171) || tenue(0x175); }

void action(int b) {
    if (!peut(b)) return;
    if (b == B_OUVRIR) ouvre(premier_sel());
}

void clic_liste(int i) {
    int d;
    d = i >= 0 && i == clic_i && (unsigned)(ms() - clic_t) < 400;
    clic_i = i;
    clic_t = ms();
    if (ctrl_tenu()) {
        clic_i = -1;
        if (i >= 0) {
            sel[i] = !sel[i];
            cur = ancre = i;
        }
    } else if (maj_tenue()) {
        clic_i = -1;
        if (i >= 0) jusque(i);
    } else if (i < 0) {
        vide_sel();
        cur = ancre = -1;
    } else if (d) {
        clic_i = -1;
        ouvre(i);
    } else choisit_seul(i);
}

void appui(int x, int y) {
    int a, h;
    msg[0] = 0;
    if (y < YL) {
        if (x >= 2 && x < 22 && y >= 2 && y < 19) remonte();
    } else if (y < H - BAS) {
        if (x >= L - 12) {         /* l'ascenseur : une page */
            h = ascenseur(&a);
            if (y < a) haut -= NR;
            else if (y >= a + h) haut += NR;
            cale();
        } else clic_liste(ligne_a(x, y));
    } else {
        a = bouton_a(x, y);
        if (a >= 0) action(a);
    }
    dessine();
}

void va(int i, int mods) {         /* au clavier */
    if (!ne) return;
    if (i >= ne) i = ne - 1;
    if (i < 0) i = 0;
    if (mods & 0x22) jusque(i);
    else choisit_seul(i);
}

void touche(int c, int mods) {
    int i;
    msg[0] = 0;
    if (mods & 0x11) {
        if (c >= 'A' && c <= 'Z') c += 32;
        if (c == 'a') {
            for (i = 0; i < ne; i++) sel[i] = 1;
        }
    } else if (c == T_HAUT) va(cur - 1, mods);
    else if (c == T_BAS) va(cur + 1, mods);
    else if (c == T_PGHAUT) va(cur - NR, mods);
    else if (c == T_PGBAS) va(cur + NR, mods);
    else if (c == T_DEBUT) va(0, mods);
    else if (c == T_FIN) va(ne - 1, mods);
    else if (c == T_ENTREE) { if (nsel() == 1) ouvre(premier_sel()); }
    else if (c == T_ARRIERE) remonte();
    else if (c == K_F5) { relit(); compte_libre(); }
    dessine();
}

void molette(int n) {
    int h;
    h = haut;
    haut -= 3 * n;
    cale();
    if (h == haut) return;
    dessine_liste();
    montrer(f);
}

void depart(void) {                /* le dossier de l'argument, sinon le courant */
    char a[PMAX];
    int i;
    a[0] = 0;
    lire_arguments(a, 64);
    for (i = 0; a[i]; i++) if (a[i] >= 'a' && a[i] <= 'z') a[i] -= 32;
    while (i && a[i - 1] == ' ') a[--i] = 0;
    if (a[0] && changer_dossier(a)) message2(a, "dossier introuvable");
    dossier_courant(ici, PMAX);
    changer_dossier("/");
}

int main(void) {
    struct evt e;
    int t;
    if (version() < 0x0D01) return 1;
    bk_e = banque(0);
    bk_x = banque(3);
    if (bk_x < 0) return 1;
    depart();
    f = fenetre("Fichiers", L, H);
    if (f < 0) return 1;
    lit_dossier();
    compte_libre();
    dessine();
    for (;;) {
        t = evenement(f, &e);
        if (t == FERMER) break;
        if (t == APPUI) { if (e.boutons == B_GAUCHE) appui(e.x, e.y); }
        else if (t == TOUCHE) touche(e.touche, e.mods);
        else if (t == MOLETTE) molette(e.touche);
        else if (t == IMAGE) { if (libre_et == 1) avance_libre(); }
    }
    return 0;
}
