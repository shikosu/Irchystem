/* dessin.c : DESSIN.IRX (rapport 36 §3). « dessin [NOM.BMP] » : ce dessin (ou une feuille neuve qui prendra ce nom s'il n'existe pas),
   sinon une feuille de 400 x 300. Les .BMP sont lus et écrits par images/bmp.c. Il faut version() >= 0x0F01 (sinon un message, et la
   fenêtre se ferme à la première touche ou au premier clic).

   Deux banques de code (rapport 16), à copier ensemble à la racine : DESSIN.IRX (ce fichier : la boucle, les gestes, le dessin sur la
   feuille, annuler) et DESSIN.BK2 (dessin/banque2.c : outils, palette, état, dialogues, barres, les .BMP) ; fabriqués par
   dessin/faire.sh. Sans la seconde : « DESSIN.BK2 introuvable. » (ou « DESSIN.BK2 ne va pas : copier les deux. »).

   ---- La fenêtre : « Dessin - NOM * », zone utile 592 x 450, pas étirable ----
   Outils, fond GRIS, x 0-67, y 0-395 : cases de 32 x 32 à 2 colonnes (x = 2 et 34), rangées y = 2 + 32 r ; la case choisie est BLEUE.
     r = 0 : crayon, gomme ; 1 : ligne, remplir ; 2 : rectangle vide, plein ; 3 : ellipse vide, pleine ; 4 : pipette, texte ;
     5 : choisir ; 6 : annuler, refaire.
     Traits : 4 cases 32 x 32, (2, 226) 1 px, (34, 226) 2, (2, 258) 4, (34, 258) 8 ; la choisie est BLEUE.
     Boutons « Nouveau » (2, 292), « Ouvrir » (2, 314), « Sauver » (2, 336), 64 x 21.
   La feuille : la vue est x 68-579, y 0-383 (512 x 384), la feuille en haut à gauche, gris SOMBRE autour. Barres de défilement x 580-591
     et y 384-395 (piste GRIS, curseur SOMBRE, absent si tout tient) ; molette : 32 px par cran (Maj : de côté) ; flèches : 32 px.
   Palette, y 396-431, fond GRIS : 16 couleurs en une rangée, la k-ième en (68 + 24 k, 402), 22 x 24 ; « + » (couleur au choix) en
     (456, 402), 24 x 24. À gauche, la première couleur (8, 400, 32 x 22) sur la deuxième (28, 410, 32 x 20). Clic gauche : la première ;
     droit : la deuxième. Couleurs (r, v, b) : (0,0,0) (255,255,255) (128,128,128) (192,192,192) (160,0,0) (240,40,40) (255,140,0)
     (255,230,0) (0,120,0) (100,220,60) (0,190,190) (0,50,200) (90,170,255) (140,50,180) (255,120,180) (140,80,30).
   État, y 432-449, fond GRIS : « Crayon  2 px  x, y   400 × 300  NOM », ou le message.
   Dialogues : un cadre de 352 x 160 en (148, 112), bandeau BLEU ; boutons en y = 232 (96 x 24) : x = 164 « Oui », 276 « Non » ou « OK »,
     388 « Annuler ». Nouveau : les champs en (372, 144) et (372, 180), 64 x 24. Nom : (164, 172), 320 x 24. Couleur : curseurs R, V, B
     en y = 142, 170, 198, la valeur 0 à 255 = x - 172.

   ---- Les outils ----
   Le bouton gauche dessine avec la première couleur, le droit avec la deuxième ; la gomme avec la deuxième (droit : la première).
   Trait t (1, 2, 4, 8) : un tampon dont le coin est en (x - t / 2, y - t / 2) : carré pour 1 et 2 ; disque pour 4 (rangées de 2, 4, 4,
   2 pixels, centrées) et pour 8 (4, 6, 8, 8, 8, 8, 6, 4). Une ligne : Bresenham (err = dx + dy, e2 = 2 err), un tampon par point.
   Crayon et gomme : chaque relevé est relié au précédent par une ligne.
   Ligne, rectangle, ellipse : de l'appui au lâcher, les bouts ramenés dans la feuille ; on les voit pendant qu'on tire. Maj : ligne à
   0, 45 ou 90 degrés (à plat si |dy| x 12 < |dx| x 5), carré et cercle (côté = le plus grand des deux écarts, limité par la feuille).
   Rectangle vide : ses quatre côtés comme des lignes ; plein : les pixels de x0 à x1 et de y0 à y1 compris.
   Ellipse dans la boîte x0..x1, y0..y1 : A = x1 - x0 + 1, B = y1 - y0 + 1 ; à la rangée y, dy = |2y - y0 - y1|,
   s = racine entière de (B² - dy²) x 1024, d = A x s / (32 B) (entier) ; la rangée va de xa = plafond((x0 + x1 - d) / 2) à
   xb = plancher((x0 + x1 + d) / 2), et xb = xa si xb < xa. Pleine : ces pixels. Vide : à la première et à la dernière rangée toute la
   rangée ; aux autres, de xa à max(xa, max des deux xa voisins - 1) et de min(xb, min des deux xb voisins + 1) à xb ; chaque
   pixel avec le tampon.
   Remplir : les pixels de même couleur qui se touchent par un côté ; au plus 150 ms d'affilée (Échap : annule).
   Pipette : clic gauche : la première couleur ; droit : la deuxième.
   Texte : un clic pose le coin haut gauche à (x, y - 8) ; on tape (60 caractères au plus, police 8 x 16, fond transparent, première
   couleur) ; Entrée, un clic ailleurs ou un autre outil : posé ; Échap : abandonné ; Retour arrière : efface.
   Choisir : tirer trace un rectangle en pointillé ; tirer depuis l'intérieur le déplace (la place quittée prend la deuxième couleur),
   avec Ctrl tenu au lâcher : le copie ; Suppr : l'efface (deuxième couleur) ; Échap : plus rien de choisi.
   Annuler : Ctrl+Z ; refaire : Ctrl+Y (ou Ctrl+Maj+Z). Mémoire graphique : la fenêtre et, cachées dessous, deux fois sa taille
   (799 200 mots, feuille comprise ; une fois si la carte n'a pas la place), plus 10 banques de SDRAM pour annuler (dessin/anneau.c).
   Chaque opération ne garde que le rectangle qu'elle a touché, 32 au plus. Quand le bureau est libre au lancement, sur 400 x 300 :
   4 niveaux si chacune touche toute la feuille, 10 au moins pour des opérations d'un quart de feuille ; sur 640 x 480 : 1 au moins.
   Touches : c crayon, g gomme, l ligne, f remplir, r rectangle (R : plein), e ellipse (E : pleine), p pipette, t texte, s choisir,
   1 à 4 (ou & é " ') le trait.

   ---- Fichiers et questions ----
   Ctrl+N nouveau (demande largeur et hauteur, 1 à 640 x 1 à 480), Ctrl+O ouvrir, Ctrl+S enregistrer (demande le nom s'il n'y en a
   pas ; Ctrl+Maj+S : sous un autre nom). « .BMP » est ajouté à un nom sans point. Dans un dialogue : Entrée valide, Échap abandonne,
   Tab change de champ ; boutons « OK » et « Annuler ».
   « Fermer » ou « Éteindre » pendant ce temps est retenu : fait à la fin ; si l'enregistrement a raté ou a été arrêté (Échap), la
   question « Enregistrer ? » est posée.
   Lire et enregistrer avancent par tranches de 40 ms, le bureau vivant : « Lecture... 37 % (Échap : annuler) », « Enregistrement...
   37 % (Échap : annuler) » ; pendant ce temps rien d'autre n'agit (« Fermer » attend la fin). L'écriture garde le flux du moniteur
   ouvert d'une image à l'autre, comme FICHIERS.IRX (rapport 34 §4) : les autres programmes ne peuvent alors pas écrire. Abandonnée,
   elle laisse l'ancien fichier intact.
   Travail non enregistré (Ctrl+N, Ctrl+O, « Fermer ») : « Enregistrer ? o / n / Échap » (boutons Oui, Non, Annuler) ; et arret().
   Messages : « Enregistrement... », « NOM enregistré. », « NOM : carte pleine. », « NOM : la carte ne s'écrit pas. », « NOM : enregistrement annulé. », « Lecture... », « lecture annulée »,
   « remplissage incomplet : trop compliqué »,
   « NOM : » + message de bmp.c, « nouveau dessin », « image trop grande (640 x 480) », « pas assez de mémoire ». */
#include "irx.h"
#include "im1.h"
#include "plus.h"
#include "arret.h"
#include "banques.h"
#include "saisie.h"
#define G
#include "dessin/vars.h"
#include "images/bmp.h"
#include "dessin/appels.h"
#include "dessin/commun.c"


void mon_titre(void);
void continue_suite(void);

void message(char *s) {
    int i;
    for (i = 0; s[i] && i < 54; i++) mes[i] = s[i];
    mes[i] = 0;
}

void nom_message(char *n, char *s) {   /* « NOM : message » */
    char t[140];
    cat(cat(cat(t, n), " : "), s);
    message(t);
}

void message_nom(char *s) { nom_message(nom, s); }

/* ---- les surfaces de la carte ---- */
void cible_bloc(unsigned b, int large, int haut) {
    unsigned a[2];
    adresse_bloc(a, b);
    cible(f);
    place(5);
    gfx(0x0100, a[0], a[1], large, haut);
}

void source_bloc(unsigned b, int large, int haut) {  /* après cible_...() : cible() remet la cible sur la fenêtre */
    unsigned a[2];
    adresse_bloc(a, b);
    place(5);
    gfx(0x0102, a[0], a[1], large, haut);
}

void cible_fen(void) {
    cible(f);
    place(5);
    gfx(0x0100, adr[0], adr[1], LARGE, HAUTEUR);
}

void blit(int cle, int x, int y, int l, int h, int a, int b) {
    if (l <= 0 || h <= 0) return;
    place(7);
    gfx(0x0500 | cle, x, y, l, h, a, b);
}

void attend_carte(void) { while (GFX_STAT & 2) ; }

/* n mots de la feuille ou de la réserve, à partir du bloc b, ligne y de largeur large, colonne x */

/* la feuille (bloc 0) et sa copie d'avant l'opération (bloc sblocs) */
void feuille_cible(void) {
    cible_bloc(0, sls, sh);
    cx0 = cy0 = 0;
    cx1 = sw;
    cy1 = sh;
    offx = offy = 0;
    suit = 1;
}

void vue_cible(void) {             /* la fenêtre, limitée à ce qu'on voit de la feuille */
    cible_fen();
    cx0 = VX;
    cy0 = 0;
    cx1 = VX + (sw - scx < VL ? sw - scx : VL);
    cy1 = sh - scy < VH ? sh - scy : VH;
    offx = VX - scx;
    offy = 0 - scy;
    suit = 0;
}

/* ---- les formes : tout passe par boite() ---- */
void boite(int x, int y, int l, int h) {           /* coordonnées de la feuille */
    int a, b, c, d;
    a = x + offx;
    b = y + offy;
    c = a + l;
    d = b + h;
    if (a < cx0) a = cx0;
    if (b < cy0) b = cy0;
    if (c > cx1) c = cx1;
    if (d > cy1) d = cy1;
    if (a >= c || b >= d) return;
    place(6);
    gfx(0x0300, a, b, c - a, d - b, encre);
    if (suit) {
        if (a < bx0) bx0 = a;
        if (b < by0) by0 = b;
        if (c > bx1) bx1 = c;
        if (d > by1) by1 = d;
    }
}

void tampon(int x, int y) {
    x -= ep >> 1;
    y -= ep >> 1;
    if (ep == 4) {
        boite(x + 1, y, 2, 1);
        boite(x, y + 1, 4, 2);
        boite(x + 1, y + 3, 2, 1);
    } else if (ep == 8) {
        boite(x + 2, y, 4, 1);
        boite(x + 1, y + 1, 6, 1);
        boite(x, y + 2, 8, 4);
        boite(x + 1, y + 6, 6, 1);
        boite(x + 2, y + 7, 4, 1);
    } else boite(x, y, ep, ep);
}

void trait(int x0, int y0, int x1, int y1) {
    int dx, dy, sx, sy, e, e2;
    dx = abs(x1 - x0);
    dy = 0 - abs(y1 - y0);
    sx = x0 < x1 ? 1 : -1;
    sy = y0 < y1 ? 1 : -1;
    e = dx + dy;
    for (;;) {
        tampon(x0, y0);
        if (x0 == x1 && y0 == y1) break;
        e2 = 2 * e;
        if (e2 >= dy) { e += dy; x0 += sx; }
        if (e2 <= dx) { e += dx; y0 += sy; }
    }
}

unsigned racine32(unsigned h, unsigned l) {        /* racine entière de (h, l) */
    unsigned r, t;
    int i;
    r = 0;
    for (i = 15; i >= 0; i--) {
        t = r | 1 << i;
        if (mulhu(t, t) < h || (mulhu(t, t) == h && t * t <= l)) r = t;
    }
    return r;
}

void rangee_ellipse(int x0, int x1, int y0, int y1, int y, int *a, int *b) {
    int dy, A, B, d;
    unsigned h, l;
    A = x1 - x0 + 1;
    B = y1 - y0 + 1;
    dy = 2 * y - y0 - y1;
    if (dy < 0) dy = 0 - dy;
    /* (B² - dy²) x 1024 = (B - dy)(B + dy) x 1024 */
    l = (B - dy) * (B + dy);
    h = mulhu(B - dy, B + dy);
    h = h << 10 | l >> 6;
    l <<= 10;
    d = muldiv(A, racine32(h, l), 32 * B);
    *a = (x0 + x1 - d + 1) >> 1;
    *b = (x0 + x1 + d) >> 1;
    if (*b < *a) *b = *a;
}

void ellipse(int x0, int y0, int x1, int y1, int plein) {
    int y, a, b, pa, pb, na, nb, i, j;
    pa = pb = 0;
    rangee_ellipse(x0, x1, y0, y1, y0, &a, &b);
    for (y = y0; y <= y1; y++) {
        na = a;
        nb = b;
        if (y < y1) rangee_ellipse(x0, x1, y0, y1, y + 1, &na, &nb);
        if (plein) boite(a, y, b - a + 1, 1);
        else if (y == y0 || y == y1) trait(a, y, b, y);
        else {
            i = (pa > na ? pa : na) - 1;
            j = (pb < nb ? pb : nb) + 1;
            trait(a, y, i > a ? i : a, y);
            trait(j < b ? j : b, y, b, y);
        }
        pa = a;
        pb = b;
        a = na;
        b = nb;
    }
}

int borne(int v, int m) { return v < 0 ? 0 : v > m ? m : v; }

/* la forme de l'outil, de (px0, py0) à (px1, py1) (contraintes comprises), dans la cible choisie */
void forme(void) {
    int x0, y0, x1, y1, t;
    x0 = px0;
    y0 = py0;
    x1 = px1;
    y1 = py1;
    encre = bouton_g == B_DROIT ? c2 : c1;
    if (outil_ == LIGNE) { trait(x0, y0, x1, y1); return; }
    if (x0 > x1) { t = x0; x0 = x1; x1 = t; }
    if (y0 > y1) { t = y0; y0 = y1; y1 = t; }
    if (outil_ == RECTP) boite(x0, y0, x1 - x0 + 1, y1 - y0 + 1);
    else if (outil_ == RECT) {
        trait(x0, y0, x1, y0);
        trait(x0, y1, x1, y1);
        trait(x0, y0, x0, y1);
        trait(x1, y0, x1, y1);
    } else ellipse(x0, y0, x1, y1, outil_ == ELLP);
}

void bout(int x, int y) {          /* le deuxième point d'une forme : (px1, py1) */
    int dx, dy, ax, ay, n, mx, my;
    px1 = borne(x, sw - 1);
    py1 = borne(y, sh - 1);
    if (!(TOUCHES[7] & 0x22)) return;
    dx = px1 - px0;
    dy = py1 - py0;
    ax = abs(dx);
    ay = abs(dy);
    mx = dx < 0 ? px0 : sw - 1 - px0;  /* la place de ce côté */
    my = dy < 0 ? py0 : sh - 1 - py0;
    if (outil_ == LIGNE) {
        if (muldiv(ay, 12, 1) < muldiv(ax, 5, 1)) { py1 = py0; return; }
        if (muldiv(ax, 12, 1) < muldiv(ay, 5, 1)) { px1 = px0; return; }
    }
    n = ax > ay ? ax : ay;
    if (n > mx) n = mx;
    if (n > my) n = my;
    px1 = px0 + (dx < 0 ? 0 - n : n);
    py1 = py0 + (dy < 0 ? 0 - n : n);
}

/* ---- annuler et refaire (les copies sont faites par la banque 2 : dessin/anneau.c) ---- */
void debut_op(void) {              /* la copie d'avant */
    u_debut();
    bx0 = by0 = 30000;
    bx1 = by1 = -30000;
}

void marque(void) {
    modif = 1;
    arret(ARRET_RETIENS);
    mon_titre();
}

void fin_op(void) {                /* range le rectangle touché (l'état d'avant) pour Ctrl+Z */
    if (bx1 <= bx0 || by1 <= by0) return;
    u_fin();
    marque();
}

void annule(void) {
    if (!pos) { message("rien \xE0 annuler"); return; }
    u_echange(--pos);
    marque();
}

void refait(void) {
    if (pos >= nu) { message("rien \xE0 refaire"); return; }
    u_echange(pos++);
    marque();
}

/* ---- le texte ---- */
/* dessine le texte sur fond transparent dans la bande d'état, puis le copie avec la clé à (x, y) de la cible, coupé à (cx0, cy0, cx1, cy1) */
void pose_texte(int x, int y) {
    int l, sx, sy, h, c;
    l = 8 * strlen(txt);
    if (!l) return;
    c = coulT == TRANSPARENT ? TRANSPARENT ^ 1 : coulT;
    rect(f, VX, YE, l, 16, TRANSPARENT);
    texte(f, VX, YE, txt, c, TRANSPARENT);
    sx = sy = 0;
    h = 16;
    x += offx;
    y += offy;
    if (x < cx0) { sx = cx0 - x; l -= sx; x = cx0; }
    if (y < cy0) { sy = cy0 - y; h -= sy; y = cy0; }
    if (x + l > cx1) l = cx1 - x;
    if (y + h > cy1) h = cy1 - y;
    if (l <= 0 || h <= 0) return;
    cible(f);
    if (suit) cible_bloc(0, sls, sh); else cible_fen();
    place(7);
    gfx(0x0102, adr[0], adr[1], LARGE, HAUTEUR);
    gfx(0x0600, TRANSPARENT);
    blit(1, VX + sx, YE + sy, l, h, x, y);
    if (suit) {
        if (x < bx0) bx0 = x;
        if (y < by0) by0 = y;
        if (x + l > bx1) bx1 = x + l;
        if (y + h > by1) by1 = y + h;
    }
}

void valide_texte(void) {
    if (!saisit) return;
    saisit = 0;
    if (!txt[0]) return;
    debut_op();
    feuille_cible();
    pose_texte(tx, ty);
    fin_op();
}

/* ---- la vue ---- */
void pointille(int x0, int y0, int x1, int y1) {   /* le tour du rectangle choisi, à l'écran (coordonnées de la feuille) */
    int x, y;
    for (x = x0 - 1; x <= x1 + 1; x += 4) {
        encre = NOIR; boite(x, y0 - 1, 2, 1); boite(x, y1 + 1, 2, 1);
        encre = BLANC; boite(x + 2, y0 - 1, 2, 1); boite(x + 2, y1 + 1, 2, 1);
    }
    for (y = y0 - 1; y <= y1 + 1; y += 4) {
        encre = NOIR; boite(x0 - 1, y, 1, 2); boite(x1 + 1, y, 1, 2);
        encre = BLANC; boite(x0 - 1, y + 2, 1, 2); boite(x1 + 1, y + 2, 1, 2);
    }
}

void vue(void) {
    int l, h, x, y;
    l = sw - scx < VL ? sw - scx : VL;
    h = sh - scy < VH ? sh - scy : VH;
    if (l < VL) rect(f, VX + l, 0, VL - l, VH, SOMBRE);
    if (h < VH) rect(f, VX, h, l, VH - h, SOMBRE);
    cible_fen();
    source_bloc(0, sls, sh);
    blit(0, scx, scy, l, h, VX, 0);
    if (saisit) {
        x = strlen(txt);
        x = tx + 8 * (curs < x ? curs : x);
        vue_cible();
        pose_texte(tx, ty);
        vue_cible();
        encre = coulT;
        boite(x, ty, 1, 16);
    } else if (geste == G_FORME) {
        vue_cible();
        forme();
    } else if (geste == G_DEPL) {
        vue_cible();
        if (!(TOUCHES[7] & 0x11)) { encre = c2; boite(sx0, sy0, sx1 - sx0 + 1, sy1 - sy0 + 1); }
        /* la copie, coupée à ce qu'on voit */
        x = sx0 + ddx;
        y = sy0 + ddy;
        l = sx1 - sx0 + 1;
        h = sy1 - sy0 + 1;
        {
            int a, b;
            a = b = 0;
            if (x + offx < cx0) a = cx0 - x - offx;
            if (y + offy < cy0) b = cy0 - y - offy;
            if (x + offx + l > cx1) l = cx1 - x - offx;
            if (y + offy + h > cy1) h = cy1 - y - offy;
            source_bloc(0, sls, sh);
            blit(0, sx0 + a, sy0 + b, l - a, h - b, x + offx + a, y + offy + b);
        }
        pointille(x, y, x + sx1 - sx0, y + sy1 - sy0);
    }
    if (sel && geste != G_DEPL) {
        vue_cible();
        pointille(sx0, sy0, sx1, sy1);
    }
    cible_fen();
    dessine_barres();
}

/* ---- les outils et la palette ---- */
void mon_titre(void) {
    char t[80], *s;
    int n;
    s = cat(t, "Dessin");
    if (nom[0]) {
        s = cat(s, " - ");
        n = strlen(nom);
        s = cat(s, n > 28 ? nom + n - 28 : nom);
    }
    if (modif) cat(s, " *");
    titre(f, t);
}

/* ---- les dialogues ---- */
void tout(void) {
    sali = 0;
    vue();
    outils();
    palette();
    etat();
    dialogue();
    montrer(f);
}

void retouche(void) {              /* après un geste sur la feuille */
    if (sali) { tout(); return; }
    vue();
    etat();
    dialogue();
    montrer(f);
}

/* ---- la feuille neuve, les fichiers ---- */
int tient(int l, int h) {          /* la feuille dans la carte, et au moins une copie à côté */
    unsigned b;
    b = blocs_de(l + 1 & -2, h);
    return b <= cap && b <= cap + (nbu << 7) - b;
}

void pose_taille(int l, int h) {
    sw = l;
    sh = h;
    sls = l + 1 & -2;
    sblocs = blocs_de(sls, h);
    scx = scy = 0;
    nu = pos = 0;
    sel = saisit = 0;
    geste = G_RIEN;
    px0 = py0 = px1 = py1 = 0;
}

void propre(void) {
    modif = 0;
    arret(ARRET_LAISSE);
    mon_titre();
}

void feuille_neuve(int l, int h) {
    pose_taille(l, h);
    cible_bloc(0, sls, sh);
    place(3);
    gfx(0x0201, BLANC, 0);
    nom[0] = 0;
    propre();
}

void images_oui(void) {
    int oui;
    oui = pend != 0;
    if (oui != en_images) images(f, en_images = oui);
}

/* lecture : les lignes vont dans la réserve ; la feuille d'avant reste tant qu'on n'a pas tout lu */
char lire_nom[64];
int fait_pc;                       /* l'avancement montré, en % */
int pose_y;                        /* les lignes lues sont toutes là : la prochaine à mettre dans la feuille ; -1 sinon */

void avancement(char *quoi, int n, int sur) {      /* « quoi 37 % (Échap : annuler) » quand le nombre change */
    char t[60], *p;
    n = muldiv(n, 100, sur);
    if (n == fait_pc) return;
    fait_pc = n;
    p = cat(nombre(cat(cat(t, quoi), "... "), n), " % (\xC9" "chap : annuler)");
    message(t);
    etat();
    montrer(f);
}

void ouvre(char *n) {
    char t[48];
    int e;
    e = bm_ouvre(n);
    if (!e && (bm_l > SMAX_L || bm_h > SMAX_H)) e = BM_GRAND;
    strcpy(lire_nom, n);
    if (!e && (!tient(bm_l, bm_h) || blocs_de(bm_l + 1 & -2, bm_h) > cap + (nbu << 7) - sblocs)) {
        nom_message(lire_nom, "pas assez de m\xE9moire");
        return;
    }
    if (e) {
        if (e == BM_GRAND) strcpy(t, "image trop grande (640 \xD7 480)"); else bm_texte(e, t);
        nom_message(lire_nom, t);
        return;
    }
    nu = pos = 0;                  /* la réserve d'annulation sert à la lecture */
    pend = 2;
    pose_y = -1;
    fait_pc = -1;
    message("Lecture...");
    images_oui();
}

void lit_un_peu(void) {
    unsigned t;
    int y;
    t = ms();
    attend_carte();
    while (pose_y < 0) {
        y = bm_ligne();
        if (y < 0) {
            pend = 0;
            bm_texte(BM_CARTE, mes);
            break;
        }
        u_charge_ligne(y);
        if (bm_rang == bm_h) pose_y = 0;
        if (ms() - t >= 40) break;
    }
    while (pend && pose_y >= 0 && ms() - t < 40) {     /* la nouvelle image prend la place de l'ancienne : plus d'Échap */
        pose_y = u_charge_fin(pose_y);
        if (pose_y == bm_h) {
            pend = 0;
            pose_taille(bm_l, bm_h);
            strcpy(nom, lire_nom);
            mes[0] = 0;
            propre();
        }
    }
    images_oui();
    if (pend) { if (pose_y < 0) avancement("Lecture", bm_rang, bm_h); } else tout();
}

/* ---- enregistrer par tranches (rapport 34 §4) : le flux d'écriture du moniteur reste ouvert d'une image à l'autre ; tant qu'il
   l'est, le noyau refuse les autres écritures. À chaque reprise, on vérifie que c'est toujours le nôtre, tel qu'on l'a laissé. ---- */
#define X_WON  (*(unsigned *)0x7E87)
#define W_FC   ((unsigned *)0x7ED6)
#define FS_LEN ((unsigned *)0x7ED8)

int enr_y;                         /* la prochaine ligne à écrire ; -2 : le fichier n'est pas encore créé */
int enr_w[4];

void retiens_flux(void) {
    enr_w[0] = W_FC[0];
    enr_w[1] = W_FC[1];
    enr_w[2] = FS_LEN[0];
    enr_w[3] = FS_LEN[1];
}

int mon_flux(void) { return X_WON == 1 && W_FC[0] == enr_w[0] && W_FC[1] == enr_w[1] && FS_LEN[0] == enr_w[2] && FS_LEN[1] == enr_w[3]; }

void rate_enregistre(char *s) {    /* l'ancien fichier reste */
    pend = 0;
    images_oui();
    message_nom(s);
    if (!quitter_apres) arret(ARRET_ANNULE);     /* sinon la question vient, et l'arrêt attend la réponse */
    suite = S_RIEN;
    tout();
}

void arrete_enregistre(void) {     /* Échap */
    if (enr_y != -2 && mon_flux()) fichier_op(5, 0, 0);
    rate_enregistre("enregistrement annul\xE9.");
}

void refus(int e) {
    char t[48];
    if (e == BM_PLEINE) strcpy(t, "carte pleine."); else bm_texte(e, t);
    rate_enregistre(t);
}

void enregistre_un_peu(void) {
    unsigned t;
    int e;
    t = ms();
    if (enr_y == -2) {
        attend_carte();
        e = bm_ecrit_debut(nom, sw, sh);
        if (e > 0) { refus(e); return; }
        enr_y = sh - 1;
        if (e < 0) { fichier_op(5, 0, 0); refus(BM_PLEINE); return; }
        retiens_flux();
    } else if (!mon_flux()) {
        refus(BM_ECRITURE);
        return;
    }
    attend_carte();
    while (enr_y >= 0 && ms() - t < 40) {
        e = bm_ecrit_ligne(enr_y, sw);
        if (e) {
            fichier_op(5, 0, 0);
            refus(e == 0x1004 || e == 0x1005 ? BM_PLEINE : BM_ECRITURE);
            return;
        }
        enr_y--;
        retiens_flux();
    }
    if (enr_y >= 0) { avancement("Enregistrement", sh - 1 - enr_y, sh); return; }
    necrire = erfic = 0;
    if (!fermer()) { refus(BM_PLEINE); return; }
    pend = 0;
    images_oui();
    message_nom("enregistr\xE9.");
    propre();
    continue_suite();
    tout();
}

void enregistre(void) {            /* à partir de la prochaine IMAGE */
    pend = 1;
    enr_y = -2;
    fait_pc = -1;
    message("Enregistrement...");
    images_oui();
}

void sous_quel_nom(void) {
    mode = M_SAUVER;
    strcpy(saisie, nom);
    curs = 99;
}

void sauve(void) {
    if (nom[0]) enregistre(); else sous_quel_nom();
}

void ouvre_dialogue(int m) {
    mode = m;
    champ = 0;
    curs = 99;
    if (m == M_NOUV) { nombre(sl, 400); nombre(sh_, 300); }
    if (m == M_OUVRIR) saisie[0] = 0;
}

void continue_suite(void) {        /* le travail est enregistré (ou abandonné) */
    int s;
    s = suite;
    suite = S_RIEN;
    if (s == S_QUITTER) quitter(0);
    if (s == S_NOUV) ouvre_dialogue(M_NOUV);
    if (s == S_OUVRIR) ouvre_dialogue(M_OUVRIR);
}

void demande(int s) {              /* nouveau, ouvrir ou quitter : la question d'abord */
    valide_texte();
    suite = s;
    if (modif) mode = M_QUEST; else continue_suite();
}

void abandonne(void) {
    mode = M_NORM;
    suite = S_RIEN;
    arret(ARRET_ANNULE);
    mes[0] = 0;
}

void nom_saisi(char *d) {          /* « NOM » -> « NOM.BMP », en majuscules */
    int i, point;
    point = 0;
    for (i = 0; saisie[i]; i++) {
        d[i] = saisie[i] >= 'a' && saisie[i] <= 'z' ? saisie[i] - 32 : saisie[i];
        if (d[i] == '/') point = 0;
        if (d[i] == '.') point = 1;
    }
    d[i] = 0;
    if (!point && i) cat(d + i, ".BMP");
}

void valide_dialogue(void) {
    char n[64];
    int l, h, m;
    m = mode;
    mode = M_NORM;
    if (m == M_NOUV) {
        l = atoi(sl);
        h = atoi(sh_);
        if (l < 1 || l > SMAX_L || h < 1 || h > SMAX_H) { mode = M_NOUV; message("de 1 \xE0 640 \xD7 480"); }
        else if (!tient(l, h)) message("pas assez de m\xE9moire");
        else { feuille_neuve(l, h); message("nouveau dessin"); }
    } else if (m == M_OUVRIR) {
        nom_saisi(n);
        if (n[0]) ouvre(n);
    } else if (m == M_SAUVER) {
        nom_saisi(n);
        if (n[0]) { strcpy(nom, n); enregistre(); }
        else suite = S_RIEN;
    } else if (m == M_COUL) {
        if (champ) c2 = rvb(rv[0], rv[1], rv[2]);
        else c1 = rvb(rv[0], rv[1], rv[2]);
    } else if (m == M_QUEST) sauve();
}

void touche_dialogue(int c) {
    char *s;
    int n, max;
    if (c == T_ECHAP) { abandonne(); return; }
    if (mode == M_QUEST) {
        if (c == 'o' || c == 'O') { mode = M_NORM; sauve(); }
        else if (c == 'n' || c == 'N') { mode = M_NORM; arret(ARRET_LAISSE); continue_suite(); }
        return;
    }
    if (c == T_ENTREE) { valide_dialogue(); return; }
    if (mode == M_COUL) return;
    if (c == T_TAB && mode == M_NOUV) { champ = !champ; curs = 99; return; }
    s = mode == M_NOUV ? (champ ? sh_ : sl) : saisie;
    max = mode == M_NOUV ? 4 : 40;
    n = strlen(s);
    if (curs > n) curs = n;
    if (saisie_touche(s, &curs, c)) ;
    else if (n < max && c > 32 && c < 256 && (mode != M_NOUV || (c >= '0' && c <= '9'))) saisie_met(s, &curs, c);
    else if (mode == M_NOUV && n < max) {        /* la rangée des chiffres d'un AZERTY, sans Maj */
        char *p;
        int k;
        p = "\xE0&\xE9\"'(-\xE8_\xE7";
        for (k = 0; k < 10; k++)
            if (c == p[k]) saisie_met(s, &curs, '0' + k);
    }
}

int dans(int x, int y, int x0, int y0, int l, int h) { return x >= x0 && x < x0 + l && y >= y0 && y < y0 + h; }

void curseur_couleur(int x) {
    rv[geste == G_CUR ? bouton_g : 0] = borne(x - 172, 255);
}

void clic_dialogue(int x, int y) {
    int k;
    if (y >= 232 && y < 256) {
        if (mode == M_QUEST) {
            if (dans(x, y, 164, 232, 96, 24)) { mode = M_NORM; sauve(); }
            else if (dans(x, y, 276, 232, 96, 24)) { mode = M_NORM; arret(ARRET_LAISSE); continue_suite(); }
            else if (dans(x, y, 388, 232, 96, 24)) abandonne();
        } else if (dans(x, y, 276, 232, 96, 24)) valide_dialogue();
        else if (dans(x, y, 388, 232, 96, 24)) abandonne();
        return;
    }
    if (mode == M_NOUV && x >= 372 && x < 436) { champ = y >= 172; curs = 99; }
    if (mode == M_COUL)
        for (k = 0; k < 3; k++)
            if (dans(x, y, 166, 142 + 28 * k, 270, 16)) {
                geste = G_CUR;
                bouton_g = k;
                curseur_couleur(x);
            }
}

/* ---- remplir : par lignes, sans récursion ; les points à reprendre sont dans les banques ---- */
int bk[3];
unsigned ngraines;                 /* 13 x 4 096 au plus : sans signe */
int nbanques, deborde;
int ancienne, nouvelle;            /* la couleur à remplacer, la neuve */
int coupee;                        /* la rangée rendue par rang() est une copie (elle est à cheval sur deux pages) */
int copie_y[4];                    /* les copies gardées dans bm_brut, par rang de page ; -1 : rien */

void pousse(int x, int y) {
    int g[2];
    if (ngraines >= (unsigned)nbanques * NSEED) { deborde = 1; return; }
    g[0] = x;
    g[1] = y;
    ecrire_banque(bk[ngraines >> 12], (ngraines & 4095) << 1, g, 2);
    ngraines++;
}

/* La rangée y de la feuille : vue dans la fenêtre de la carte (lire un pixel = un LW), ou, à cheval sur deux pages de 4 096 mots,
   copiée dans bm_brut (coupee = 1 : ce qu'on y change est à recopier). Bon jusqu'au rang() suivant. */
int *rang(int y) {
    unsigned a[2], h, l, m;
    int *r, k;
    adresse_bloc(a, 0);
    h = a[0] + mulhu(y, sls);
    m = y * sls;
    l = m + a[1];
    h += l < m;
    coupee = (l & 0xFFF) + sw > 4096;
    if (coupee) {                  /* une rangée coupée par page au plus : la copie de la page est gardée */
        k = l >> 12 & 3;
        r = bm_brut + k * SMAX_L;
        if (copie_y[k] != y) {
            gm_copie(0, sls, y, 0, r, sw, 0);
            copie_y[k] = y;
        }
        return r;
    }
    GWIN_BANK = h << 4 | l >> 12;
    return (int *)GFX_FENETRE + (l & 0xFFF);
}

void voisins(int y, int a, int b) {
    int *r, x, dedans;
    r = rang(y);
    dedans = 0;
    for (x = a; x <= b; x++) {
        if (r[x] != ancienne) dedans = 0;
        else if (!dedans) { pousse(x, y); dedans = 1; }
    }
}

void remplit_un_peu(void) {
    unsigned t;
    int g[2], x, y, a, b, *r, i, n;
    t = ms();
    attend_carte();
    n = 0;
    for (i = 0; i < 4; i++) copie_y[i] = -1;
    while (ngraines) {
        if (!(++n & 7) && ms() - t >= 150) break;
        ngraines--;
        lire_banque(bk[ngraines >> 12], (ngraines & 4095) << 1, g, 2);
        x = g[0];
        y = g[1];
        r = rang(y);
        if (r[x] != ancienne) continue;
        for (a = x; a > 0 && r[a - 1] == ancienne; a--) ;
        for (b = x; b < sw - 1 && r[b + 1] == ancienne; b++) ;
        for (i = a; i <= b; i++) r[i] = nouvelle;
        if (coupee) gm_copie(0, sls, y, a, r + a, b - a + 1, 1);
        if (a < bx0) bx0 = a;
        if (b >= bx1) bx1 = b + 1;
        if (y < by0) by0 = y;
        if (y >= by1) by1 = y + 1;
        if (y > 0) voisins(y - 1, a, b);
        if (y < sh - 1) voisins(y + 1, a, b);
    }
    if (!ngraines) {
        pend = 0;
        mes[0] = 0;
        if (deborde) message("remplissage incomplet : trop compliqu\xE9");
        fin_op();
    }
    images_oui();
}

void remplit(int x, int y, int c) {
    int *r, i;
    attend_carte();
    for (i = 0; i < 4; i++) copie_y[i] = -1;
    r = rang(y);
    ancienne = r[x];
    nouvelle = c;
    if (ancienne == c || !nbanques) return;
    debut_op();
    ngraines = 0;
    deborde = 0;
    pousse(x, y);
    pend = 3;
    message("Remplissage... (\xC9" "chap : annuler)");
    images_oui();
}

void arrete_remplir(void) {        /* Échap : la feuille d'avant */
    pend = 0;
    ngraines = 0;
    u_rend();
    message("remplissage annul\xE9");
    images_oui();
}

/* ---- la souris sur la feuille ---- */
void defile(int x, int y) {
    scx = borne(x, sw > VL ? sw - VL : 0);
    scy = borne(y, sh > VH ? sh - VH : 0);
}

void appui(int x, int y, int b) {
    int fx, fy, v;
    fx = x - VX + scx;
    fy = y + scy;
    if (fx >= sw || fy >= sh) { valide_texte(); sel = 0; return; }
    px0 = px1 = fx;
    py0 = py1 = fy;
    if (saisit) { valide_texte(); if (outil_ != TEXTE) return; }
    encre = b == B_DROIT ? c2 : c1;
    if (outil_ == CRAYON || outil_ == GOMME) {
        if (outil_ == GOMME) encre = b == B_DROIT ? c1 : c2;
        geste = G_TRAIT;
        debut_op();
        feuille_cible();
        tampon(fx, fy);
    } else if (outil_ == REMPLIR) remplit(fx, fy, encre);
    else if (outil_ == PIPETTE) {
        attend_carte();
        gm_copie(0, sls, fy, fx, &v, 1, 0);
        if (b == B_DROIT) c2 = v; else c1 = v;
        palette();
    } else if (outil_ == TEXTE) {
        saisit = 1;
        tx = fx;
        ty = fy - 8;
        coulT = encre;
        txt[0] = 0;
        curs = 0;
    } else if (outil_ == CHOISIR) {
        if (sel && fx >= sx0 && fx <= sx1 && fy >= sy0 && fy <= sy1) {
            geste = G_DEPL;
            ddx = ddy = 0;
        } else {
            geste = G_SEL;
            sel = 0;
        }
    } else geste = G_FORME;
}

void bouge(int x, int y) {
    int fx, fy, l;
    if (geste == G_VBARRE) { l = muldiv(VH, VH, sh); defile(scx, muldiv(borne(y - (l >> 1), VH - l), sh - VH, VH - l)); return; }
    if (geste == G_HBARRE) { l = muldiv(VL, VL, sw); defile(muldiv(borne(x - VX - (l >> 1), VL - l), sw - VL, VL - l), scy); return; }
    if (geste == G_CUR) { curseur_couleur(x); return; }
    fx = x - VX + scx;
    fy = y + scy;
    if (geste == G_TRAIT) {
        feuille_cible();
        trait(px1, py1, fx, fy);
        px1 = fx;
        py1 = fy;
    } else if (geste == G_FORME) bout(fx, fy);
    else if (geste == G_SEL) {
        px1 = borne(fx, sw - 1);
        py1 = borne(fy, sh - 1);
        sx0 = px0 < px1 ? px0 : px1;
        sx1 = px0 < px1 ? px1 : px0;
        sy0 = py0 < py1 ? py0 : py1;
        sy1 = py0 < py1 ? py1 : py0;
        sel = 1;
    } else if (geste == G_DEPL) {
        px1 = fx;
        py1 = fy;
        ddx = fx - px0;
        ddy = fy - py0;
    } else {
        px1 = fx;
        py1 = fy;
    }
}

void deplace(void) {               /* le rectangle choisi va à (sx0 + ddx, sy0 + ddy) */
    int l, h, nx, ny, copier;
    copier = TOUCHES[7] & 0x11;
    if (!ddx && !ddy) return;
    l = sx1 - sx0 + 1;
    h = sy1 - sy0 + 1;
    nx = sx0 + ddx;
    ny = sy0 + ddy;
    debut_op();
    feuille_cible();
    if (!copier) { encre = c2; boite(sx0, sy0, l, h); }
    u_colle();
    {
        int a, b, c, d;
        a = nx < 0 ? 0 : nx;
        b = ny < 0 ? 0 : ny;
        c = nx + l > sw ? sw : nx + l;
        d = ny + h > sh ? sh : ny + h;
        if (a < c && b < d) {
            if (a < bx0) bx0 = a;
            if (b < by0) by0 = b;
            if (c > bx1) bx1 = c;
            if (d > by1) by1 = d;
            sx0 = a; sy0 = b; sx1 = c - 1; sy1 = d - 1;
        } else sel = 0;
    }
    fin_op();
}

void lache(void) {
    int g;
    g = geste;
    geste = G_RIEN;
    if (g == G_TRAIT) fin_op();
    else if (g == G_FORME) {
        debut_op();
        feuille_cible();
        forme();
        fin_op();
    } else if (g == G_DEPL) deplace();
}

void choisit_outil(int k) {
    valide_texte();
    outil_ = k;
    if (k != CHOISIR) sel = 0;
}

void clic(int x, int y, int b) {
    int k;
    mes[0] = 0;
    bouton_g = b;                  /* le LACHE de ce bouton finit le geste */
    if (mode) { clic_dialogue(x, y); tout(); return; }
    if (x >= VX && x < VX + VL && y < VH) {
        appui(x, y, b);
        retouche();
        return;
    }
    if (x >= VX + VL && y < VH) { if (sh > VH) { geste = G_VBARRE; bouge(x, y); } }
    else if (x >= VX && y >= VH && y < VH + 12) { if (sw > VL) { geste = G_HBARRE; bouge(x, y); } }
    else if (x < VX && y < VH) {
        for (k = 0; k < 11; k++)
            if (dans(x, y, 2 + 32 * (k & 1), 2 + 32 * (k >> 1), 32, 32)) choisit_outil(k);
        if (dans(x, y, 2, 194, 32, 32)) { valide_texte(); annule(); }
        else if (dans(x, y, 34, 194, 32, 32)) { valide_texte(); refait(); }
        for (k = 0; k < 4; k++)
            if (dans(x, y, 2 + 32 * (k & 1), 226 + 32 * (k >> 1), 32, 32)) ep = 1 << k;
        if (dans(x, y, 2, 292, 64, 21)) demande(S_NOUV);
        else if (dans(x, y, 2, 314, 64, 21)) demande(S_OUVRIR);
        else if (dans(x, y, 2, 336, 64, 21)) { valide_texte(); sauve(); }
    } else if (y >= YP && y < YE) {
        for (k = 0; k < NCOUL; k++)
            if (dans(x, y, VX + 24 * k, YP + 6, 22, 24)) {
                if (b == B_DROIT) c2 = coul[k]; else c1 = coul[k];
                if (saisit && b != B_DROIT) coulT = c1;
            }
        if (dans(x, y, 456, YP + 6, 24, 24)) {
            mode = M_COUL;
            champ = b == B_DROIT;
            k = champ ? c2 : c1;
            rv[0] = k >> 8 & 0xF8 | k >> 13 & 7;
            rv[1] = k >> 3 & 0xFC | k >> 9 & 3;
            rv[2] = k << 3 & 0xF8 | k >> 2 & 7;
        }
    }
    tout();
}

/* ---- le clavier ---- */
void controle(int c, int mods) {
    if (c >= 'A' && c <= 'Z') c += 32;
    valide_texte();
    if (c == 'z') { if (mods & 0x22) refait(); else annule(); }
    else if (c == 'y') refait();
    else if (c == 's') { if (mods & 0x22 || !nom[0]) sous_quel_nom(); else enregistre(); }
    else if (c == 'o') demande(S_OUVRIR);
    else if (c == 'n') demande(S_NOUV);
}

void clavier(int c, int mods) {
    int n;
    char *p;
    if (c != T_ECHAP || pend != 3) mes[0] = 0;
    if (mode) { touche_dialogue(c); return; }
    if (mods & 0x11) { controle(c, mods); return; }
    if (saisit) {
        n = strlen(txt);
        if (c == T_ENTREE) valide_texte();
        else if (c == T_ECHAP) saisit = 0;
        else {
            if (curs > n) curs = n;
            if (!saisie_touche(txt, &curs, c) && c >= 32 && c < 256 && c != 127 && n < 60) saisie_met(txt, &curs, c);
        }
        return;
    }
    if (c == T_ECHAP) { sel = 0; geste = G_RIEN; }
    else if (c == T_SUPPR && sel) {
        debut_op();
        feuille_cible();
        encre = c2;
        boite(sx0, sy0, sx1 - sx0 + 1, sy1 - sy0 + 1);
        fin_op();
    } else if (c == T_GAUCHE) defile(scx - 32, scy);
    else if (c == T_DROITE) defile(scx + 32, scy);
    else if (c == T_HAUT) defile(scx, scy - 32);
    else if (c == T_BAS) defile(scx, scy + 32);
    else if (c == 'c') choisit_outil(CRAYON);
    else if (c == 'g') choisit_outil(GOMME);
    else if (c == 'l') choisit_outil(LIGNE);
    else if (c == 'f') choisit_outil(REMPLIR);
    else if (c == 'r') choisit_outil(RECT);
    else if (c == 'R') choisit_outil(RECTP);
    else if (c == 'e') choisit_outil(ELL);
    else if (c == 'E') choisit_outil(ELLP);
    else if (c == 'p') choisit_outil(PIPETTE);
    else if (c == 't') choisit_outil(TEXTE);
    else if (c == 's') choisit_outil(CHOISIR);
    else {
        p = "1&2\xE9" "3\"4'";
        for (n = 0; n < 8; n++) if (c == p[n]) ep = 1 << (n >> 1);
    }
}

/* ---- le départ ---- */
int reserve(void) {                /* sous la fenêtre : deux fois elle (800 000 mots en tout), sinon une */
    int n;
    for (n = 2; n > 0; n--) {
        if (!cacher(f, n, adr)) continue;
        cap = n == 2 ? 8325 : 4162;   /* n x 592 x 450 / 64 */
        base_l = adr[1] + (unsigned)(LARGE * HAUTEUR);
        base_h = adr[0] + mulhu(LARGE, HAUTEUR) + (base_l < adr[1]);
        return 1;
    }
    return 0;
}

int trop_vieux(char *s) {
    struct evt e;
    f = fenetre("Dessin", 360, 48);
    if (f < 0) return 1;
    effacer(f, GRIS);
    texte(f, 8, 8, s, NOIR, TRANSPARENT);
    montrer(f);
    for (;;) {
        evenement(f, &e);
        if (e.type == FERMER || e.type == TOUCHE || e.type == APPUI) return 1;
    }
}

/* DESSIN.BK2 -> banque(0) (rapport 16 §2) ; 0 : bon, 1 : absent, 2 : fabriqué pour un autre DESSIN.IRX */
extern int _ldata[];               /* __ldata : la fin de mon code et de mes constantes */
int charge_banque(void) {
    int k, n, *p;
    if (fichier_op(1, "/DESSIN.BK2", 0) && fichier_op(1, "DESSIN.BK2", 0)) return 1;
    if (apific(7, &n, 0, 1) || !nbfic) return 1;
    for (k = 0; !apific(7, tlire, 0, TLIRE) && nbfic; k += n) {
        n = nbfic;
        if (n > 8192 - k) return 2;
        ecrire_banque(banque(0), k, tlire, n);
    }
    lire_banque(banque(0), 0, &n, 1);          /* son premier mot : la somme des miens */
    for (p = (int *)0xC000; p != _ldata; p++) n -= *p;
    return k && !n ? 0 : 2;
}

void couleurs(void) {
    coul[0] = NOIR;              coul[1] = BLANC;               coul[2] = rvb(128, 128, 128);  coul[3] = rvb(192, 192, 192);
    coul[4] = rvb(160, 0, 0);    coul[5] = rvb(240, 40, 40);    coul[6] = rvb(255, 140, 0);    coul[7] = rvb(255, 230, 0);
    coul[8] = rvb(0, 120, 0);    coul[9] = rvb(100, 220, 60);   coul[10] = rvb(0, 190, 190);   coul[11] = rvb(0, 50, 200);
    coul[12] = rvb(90, 170, 255); coul[13] = rvb(140, 50, 180); coul[14] = rvb(255, 120, 180); coul[15] = rvb(140, 80, 30);
}

int main(void) {
    struct evt e;
    char a[64], *p;
    int i, t[3];
    if (version() < 0x0F01) return trop_vieux("Il faut un noyau 0x0F01 ou plus r\xE9" "cent.");
    i = charge_banque();
    if (i) return trop_vieux(i == 1 ? "DESSIN.BK2 introuvable." : "DESSIN.BK2 ne va pas : copier les deux.");
    f = fenetre("Dessin", LARGE, HAUTEUR);
    if (f < 0) return 1;
    repetition(f, 1);
    ep = 1;
    couleurs();
    c1 = NOIR;
    c2 = BLANC;
    for (i = 0; i < NBU && (bku[i] = banque(i + 1)) >= 0; i++) ;
    nbu = i;
    if (!reserve() || !tient(400, 300)) {
        fermer_fenetre(f);
        return trop_vieux("Pas assez de m\xE9moire graphique.");
    }
    for (i = 0; i < 3 && (bk[i] = banque(NBU + 1 + i)) >= 0; i++) ;      /* banque(0) : le code ; 1 à 10 : annuler */
    nbanques = i;
    feuille_neuve(400, 300);
    a[0] = 0;
    lire_arguments(a, 64);
    for (p = a; *p == ' '; p++) ;
    for (i = 0; p[i] && p[i] != ' ' && i < 43; i++) saisie[i] = p[i];
    saisie[i] = 0;
    if (i) {
        nom_saisi(a);
        if (fichier_op(4, a, t) == -1) { strcpy(nom, a); message("nouveau dessin"); mon_titre(); }
        else ouvre(a);
    }
    tout();
    for (;;) {
        if (quitter_apres && !pend) {       /* « Fermer » ou « Éteindre » reçu pendant une lecture ou un enregistrement */
            quitter_apres = 0;
            demande(S_QUITTER);
            tout();
        }
        evenement(f, &e);
        if (e.type == IMAGE) {
            if (pend == 1) enregistre_un_peu();
            else if (pend == 2) lit_un_peu();
            else if (pend == 3) { remplit_un_peu(); tout(); }
            continue;
        }
        if (pend) {                /* une lecture, un enregistrement ou un remplissage : le reste attend */
            if (e.type == TOUCHE && e.touche == T_ECHAP) {
                if (pend == 1) arrete_enregistre();
                else if (pend == 2) { if (pose_y < 0) { pend = 0; images_oui(); message("lecture annul\xE9" "e"); tout(); } }
                else { arrete_remplir(); tout(); }
                continue;
            }
            if (e.type == FERMER) {
                if (pend == 3) arrete_remplir();
                else quitter_apres = 1;
            }
            if (pend) continue;
        }
        if (e.type == FERMER) { demande(S_QUITTER); tout(); }
        else if (e.type == TOUCHE) {
            clavier(e.touche, e.mods);
            tout();
        } else if (e.type == APPUI) {
            if (geste == G_RIEN && e.boutons != B_MILIEU) clic(e.x, e.y, e.boutons);
        } else if (e.type == BOUGE) {
            if (geste != G_RIEN) {
                bouge(e.x, e.y);
                if (geste == G_CUR) tout(); else retouche();
            } else if (!mode && e.x >= VX && e.x < VX + VL && e.y < VH) {
                px1 = e.x - VX + scx;
                py1 = e.y + scy;
                if (!mes[0]) { etat(); montrer(f); }
            }
        } else if (e.type == LACHE) {
            if (geste != G_RIEN && (geste == G_CUR || e.boutons == bouton_g)) { lache(); tout(); }
        } else if (e.type == MOLETTE) {
            if (mode || geste != G_RIEN) continue;
            if (TOUCHES[7] & 0x22) defile(scx - 32 * e.touche, scy);
            else defile(scx, scy - 32 * e.touche);
            retouche();
        }
    }
}
