/* modele.c : le modeleur, étapes 1 « Voir » (rapport 14) et 2 « Choisir et déplacer » (rapport 15). N'écrit aucun fichier.

   Bouton droit : tourner     milieu, ou Maj + droit : déplacer     molette, + - : zoom     Espace : rotation seule
   1 opaque, 2 transparent, 3 fil de fer     D : vue de départ     O : la liste des objets

   Gauche : choisir, ou tirer une flèche     A : tout     G : grille     Ctrl+Z, Ctrl+Y     Échap

   edition.c : la sélection, les flèches, annuler ; objet.c : la lecture et la préparation (normales, triangles) ; calcul.c : l'arithmétique sur 32 bits.
   La carte graphique fait la rotation et la projection ; le tri des faces (peintre) se fait ici. */
#include "irx.h"
#include "im1.h"
#include "banques.h"
#include "calcul.c"
#include "objet.c"

enum { L = 640, H = 480, YB = 444, CX = 320, CY = 222, MAXE = 60, OPAQUE = 1, VERRE, FIL, P100 = 800, PMAX = 3200 };
enum { MAJ = 0x22, PANMAX = 900 };

int f, m[9];
int cap, site, dx, dy, p4, rendu, tourne;      /* la vue (§3) ; p4 : le rayon P en quarts de pixel */
int foc, tz;                       /* P / R = foc / tz */
int liste, ne, rang;                /* la liste est affichée ; ses noms sont dans tampon, 13 mots chacun */
int sale;                          /* il faut redessiner */
int ordre[256], prof[256], fond[256], ramp[192], ips;
char nom[68], lig[120], mes[100];
int zooms[17] = { 50, 59, 71, 84, 100, 119, 141, 168, 200, 238, 283, 336, 400, 476, 566, 673, 800 };
int teintes[36] = {                /* rouge, vert, bleu de la face la plus sombre, puis ce qu'ajoute chacun des 31 pas */
    30, 70, 40, 4, 5, 4,    60, 60, 64, 5, 5, 5,    80, 25, 25, 5, 3, 3,
    30, 50, 90, 3, 4, 5,    90, 80, 20, 5, 5, 3,    90, 50, 20, 5, 4, 2
};

/* ---- texte ---- */
char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }
char *nombre(char *d, unsigned n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}
void redessine(void) { sale = 1; images(f, 1); }

/* ---- la vue ---- */
void depart(void) { cap = 236; site = 12; dx = dy = 0; p4 = P100; }
int borne(int v, int b) { return v > b ? b : v < -b ? -b : v; }
void zoom(int n) {
    int p, i;
    p = p4;
    for (; n > 0; n--) { for (i = 0; i < 16 && zooms[i] * 4 <= p; i++) ; if (zooms[i] * 4 > p) p = zooms[i] * 4; }
    for (; n < 0; n++) { for (i = 16; i > 0 && zooms[i] * 4 >= p; i--) ; if (zooms[i] * 4 < p) p = zooms[i] * 4; }
    if (p == p4) return;
    dx = borne(muldiv(dx, p, p4), PANMAX);
    dy = borne(muldiv(dy, p, p4), PANMAX);
    p4 = p;
    redessine();
}
void penche(int a, int b) {        /* un geste de rotation */
    cap = a & 255;
    site = borne(b, 64);
    tourne = 0;
    redessine();
}

void angle(void) {                 /* M = Rx(-site) · Ry(-cap), sans perspective : ze = tz partout */
    vue_de(m, cap, site);
    tz = 16384;
    foc = muldiv(p4, tz >> 2, rayon);
    while (foc > 1023) { foc = foc + 1 >> 1; tz >>= 1; }
}
void pose(void) {
    angle();
    place(19);
    gfx(0x1200, CX + dx << 4, CY + dy << 4, foc, 20000, 1);
    gfx(0x1100, m[0], m[1], m[2], m[3], m[4], m[5], 0, 0, 0, 0, 0, tz);
}
int regard(int *v) { return mulh(m[6], v[0]) + mulh(m[7], v[1]) + mulh(m[8], v[2]); }   /* v le long du regard : > 0 vers le fond */

/* Du fond vers l'avant, d'après le coin le plus PROCHE de chaque face : aucune erreur sur la pièce et quatre prismes concaves, alors que
   la moyenne des coins se trompait dans une vue sur onze (rapport 14 §7). L'ordre de l'image d'avant est déjà presque bon. */
void trier(void) {
    int i, j, k, p, *v, *c, *fin, d, x, y, z;
    d = dec;
    x = bm[0]; y = bm[1]; z = bm[2];
    v = S;
    for (i = 0; i < ns; i++, v += 3)
        fond[i] = mulh(m[6], (v[0] * 2 - x) << d >> 1) + mulh(m[7], (v[1] * 2 - y) << d >> 1) + mulh(m[8], (z - v[2] * 2) << d >> 1);
    c = C;
    for (i = 0; i < nf; i++) {
        p = 32767;
        for (fin = C + FD[i + 1]; c != fin; c++) if (fond[*c] < p) p = fond[*c];
        prof[i] = p;
    }
    for (i = 1; i < nf; i++) {
        k = ordre[i];
        p = prof[k];
        for (j = i; j > 0 && prof[ordre[j - 1]] < p; j--) ordre[j] = ordre[j - 1];
        ordre[j] = k;
    }
}

#include "edition.c"

/* Une face : ses coins en noir (sommets 0 à 63 de la carte), puis ses triangles, puis ses arêtes. Un triangle a la couleur de son
   premier sommet : le sommet 64 est ce coin, répété en couleur. */
void face(int k, int plein, int teinte, int aretes) {   /* plein : ses triangles, de cette teinte */
    int i, n, t, j, *c, *s, *q, x, y, z, d, o;
    c = C + FD[k];
    n = FD[k + 1] - FD[k];
    d = dec;
    x = bm[0]; y = bm[1]; z = bm[2];
    place(n * 5);
    for (i = 0; i < n; i++) {
        s = S + c[i] * 3;
        o = nsel && sel[c[i]] && sel[c[i + 1 < n ? i + 1 : 0]] ? CHOISI : 0;     /* l'arête de ce coin au suivant */
        gfx(0x1300 | i, (s[0] * 2 - x) << d >> 1, (s[1] * 2 - y) << d >> 1, (z - s[2] * 2) << d >> 1, o);
    }
    if (plein) {
        place(n * 7);
        t = FT[k];
        j = t == -2;
        for (i = 0; i < n - 2; i++) {
            if (t >= 0) { j = T[t]; q = T + t + 1; t += 2; }
            if (i == 0 || t >= 0) {
                s = S + c[j] * 3;
                gfx(0x1340, (s[0] * 2 - x) << d >> 1, (s[1] * 2 - y) << d >> 1, (z - s[2] * 2) << d >> 1, teinte);
            }
            if (t >= 0) gfx(0x1440, *q);
            else gfx(0x1440, i + 1 + j << 8 | (i + 2 + j < n ? i + 2 + j : 0));
        }
    }
    if (aretes) {
        place(n + 1);
        for (i = 0; i < n; i += 2) gfx(0x1F00 | i, (i + 1 < n ? i + 1 : 0) << 8 | (i + 2 < n ? i + 2 : i + 2 - n));
    }
}
void scene(void) {
    int i, k, v;
    cible(f);
    pose();
    place(2);
    gfx(0x0900, rendu == VERRE ? 0x0020 : 0);
    if (rendu != FIL) {
        trier();
        for (i = 0; i < nf; i++) {
            k = ordre[i];
            v = regard(FN + k * 3);
            if (rendu == OPAQUE && v >= 0) continue;
            v = abs(v) >> 8;
            face(k, 1, face_choisie(k) ? 0xFDEC : ramp[FC[k] * 32 + (v > 31 ? 31 : v)], rendu == OPAQUE);
        }
    }
    if (rendu != OPAQUE) for (i = 0; i < nf; i++) face(i, 0, 0, 1);
    place(2);
    gfx(0x0900, 3);
}

/* ---- la fenêtre ---- */
void bandeau(char *a, char *b) {
    rect(f, 0, YB, L, H - YB, GRIS);
    rect(f, 0, YB, L, 1, NOIR);
    texte(f, 8, YB + 2, a, NOIR, TRANSPARENT);
    texte(f, 8, YB + 19, b, SOMBRE, TRANSPARENT);
}
void infos(void) {
    char *d;
    if (nsel) { infos_choix(); return; }
    d = cat(lig, nom);
    if (pos) d = cat(d, " *");
    d = nombre(cat(d, "   "), ns);
    d = nombre(cat(d, " sommets  "), na);
    d = nombre(cat(d, " ar\xEAtes  "), nf);
    d = cat(cat(d, " faces  "), ferme ? "ferm\xE9   " : "ouvert   ");
    d = cat(nombre(d, p4 >> 3), " %");
    if (tourne && ips) cat(nombre(cat(d, "   "), ips), " images/s");
    lig[78] = 0;
}
void dessine(void) {
    int i;
    char *s;
    effacer(f, liste ? BLANC : 0xE73C);
    if (!liste) {
        scene();
        if (nsel) marques();
        infos();
        bandeau(lig, refus ? "au-del\xE0 de 999,9 mm" : nsel ?
                "tirer une fl\xE8che, ou clic et valeur  G grille  A tout  Ctrl+Z annuler  \xC9chap" : "droit tourner  milieu d\xE9placer  molette zoom  1 2 3 rendu  Espace  D  O ouvrir");
    } else {
        s = cat(lig, "Objets de ");
        dossier_courant(s, 64);
        texte(f, 8, 8, lig, NOIR, TRANSPARENT);
        for (i = 0; i < ne; i++) {
            if (i == rang) rect(f, 208 * (i / 20), 30 + 20 * (i % 20), 208, 20, SOMBRE);
            texte(f, 8 + 208 * (i / 20), 32 + 20 * (i % 20), (char *)tampon + i * 13, i == rang ? BLANC : NOIR, TRANSPARENT);
        }
        bandeau(mes, "clic, ou fl\xE8ches puis Entr\xE9e : ouvrir     \xC9chap : retour");
    }
    montrer(f);
}

/* ---- la liste ---- */
void montre_liste(void) {          /* les 60 premiers .OBJ du dossier courant, triés */
    char n[14], *p;
    int t[3], i, k, r;
    p = tampon;
    ne = rang = tourne = 0;
    liste = 1;
    for (k = 0; (r = lister(".", k, n, t)) > 0; k++) {
        i = strlen(n) - 4;
        if (t[2] & 0x10 || i < 1 || strcmp(n + i, ".OBJ")) continue;
        i = ne;
        if (ne == MAXE) {
            if (strcmp(n, p + 13 * (MAXE - 1)) > 0) continue;
            i--;
        } else ne++;
        for (; i > 0 && strcmp(n, p + 13 * (i - 1)) < 0; i--) strcpy(p + 13 * i, p + 13 * (i - 1));
        strcpy(p + 13 * i, n);
    }
    if (!mes[0]) {
        if (r < 0) strcpy(mes, "la carte ne se lit pas");
        else if (!ne) strcpy(mes, "aucun .OBJ ici");
    }
    redessine();
}
void ouvre(void) {                 /* nom -> l'objet ; un refus montre la liste */
    char *d;
    int i;
    mes[0] = 0;
    if (lit_objet(nom)) {
        for (i = 0; i < nf; i++) ordre[i] = i;
        cat(cat(lig, "Modele - "), nom);
        titre(f, lig);
        liste = tourne = nsel = pos = bas = haut = refus = 0;
        axe = -1;
        for (i = 0; i < 256; i++) sel[i] = 0;
        depart();
        redessine();
        return;
    }
    d = cat(mes, nom);
    if (nolig) d = nombre(cat(d, " ligne "), nolig);
    cat(cat(d, " : "), erreur);
    titre(f, "Modele");
    montre_liste();
}
void choisit(int i) {
    if (i < 0 || i >= ne) return;
    strcpy(nom, (char *)tampon + i * 13);
    ouvre();
}
void touche_liste(int t) {
    int s;
    if (t == T_ENTREE) { choisit(rang); return; }
    if (t == T_ECHAP || t == 'o' || t == 'O') {
        if (nf) { liste = 0; redessine(); }
        return;
    }
    s = rang + (t == T_BAS ? 1 : t == T_HAUT ? -1 : t == T_DROITE ? 20 : t == T_GAUCHE ? -20 : 0);
    if (s >= 0 && s < ne && s != rang) { rang = s; redessine(); }
}

/* ---- les gestes ---- */
void touche(int t) {
    int r;
    if (liste) { touche_liste(t); return; }
    r = t == '1' || t == '&' ? OPAQUE : t == '2' || t == 0xE9 ? VERRE : t == '3' || t == '"' ? FIL : 0;    /* AZERTY : avec ou sans Maj */
    if (r) { rendu = r; redessine(); }
    else if (t == '+' || t == '=') zoom(1);
    else if (t == '-') zoom(-1);
    else if (t == T_DROITE) penche(cap + 8, site);
    else if (t == T_GAUCHE) penche(cap - 8, site);
    else if (t == T_BAS) penche(cap, site + 8);
    else if (t == T_HAUT) penche(cap, site - 8);
    else if (t == ' ') { tourne = !tourne; ips = 0; redessine(); }
    else if (t == 'd' || t == 'D' || t == T_DEBUT) { depart(); redessine(); }
    else if (t == 'o' || t == 'O') { mes[0] = 0; montre_liste(); }
}

int main(void) {
    struct evt e;
    char *p;
    int i, j, *q, bouton, bx, by, a0, b0, t, n, pt;
    if (version() < 0x0C01) { puts("MODELE : noyau 0x0C01 attendu"); return 1; }
    f = fenetre("Modele", L, H);
    if (f < 0) return 1;
    if ((carte() & 1) == 0) {
        effacer(f, BLANC);
        texte(f, 8, 8, "La carte graphique ne conna\xEEt pas LINE_V.", NOIR, TRANSPARENT);
        montrer(f);
        while (evenement(f, &e) != FERMER) ;
        return 2;
    }
    q = teintes;
    for (i = 0; i < 6; i++, q += 6)
        for (j = 0; j < 32; j++) ramp[i * 32 + j] = rvb(q[0] + j * q[3], q[1] + j * q[4], q[2] + j * q[5]);
    rendu = OPAQUE;
    grille = 2;
    axe = -1;
    depart();
    /* le nom, en majuscules ; .OBJ s'il n'a pas de point */
    lig[0] = 0;
    lire_arguments(lig, 64);
    for (p = lig; *p == ' '; p++) ;
    for (i = pt = 0; *p && *p != ' '; p++) {
        if (*p == '.') pt = 1;
        if (*p == '/') pt = 0;
        nom[i++] = *p >= 'a' && *p <= 'z' ? *p - 32 : *p;
    }
    nom[i] = 0;
    if (i) { if (!pt) strcpy(nom + i, ".OBJ"); ouvre(); }
    else montre_liste();
    geste = bouton = bx = by = a0 = b0 = n = 0;
    t = ms();
    while (evenement(f, &e) != FERMER) {
        if (e.type == TOUCHE) { if (liste || !touche_edition(e.touche, e.mods)) touche(e.touche); }
        else if (e.type == MOLETTE) { if (!liste && geste != TIRER) zoom(e.touche); }
        else if (e.type == APPUI) {
            if (liste) {
                if (e.boutons == B_GAUCHE && e.y >= 30 && e.y < 430) {
                    i = e.x / 208;
                    if (i < 3) choisit(i * 20 + (e.y - 30) / 20);
                }
            } else if (geste) ;
            else if (e.boutons == B_GAUCHE) {
                if (e.y < YB) appui(e.x, e.y, TOUCHES[7] & MAJ);
                if (geste) { bouton = B_GAUCHE; bx = e.x; by = e.y; }
            } else {
                bouton = e.boutons;
                geste = bouton == B_MILIEU || TOUCHES[7] & MAJ ? 2 : 1;
                bx = e.x; by = e.y;
                a0 = geste == 1 ? cap : dx;
                b0 = geste == 1 ? site : dy;
            }
        } else if (e.type == LACHE) { if (geste && e.boutons == bouton) { if (geste == TIRER) fin_tirage(); geste = 0; } }
        else if (liste) geste = 0;
        else if (e.type == BOUGE && geste) {
            if (geste == TIRER) tire(e.x - bx, e.y - by);
            else if (geste == 1) penche(a0 + (e.x - bx >> 1), b0 + (e.y - by >> 1));
            else { dx = borne(a0 + e.x - bx, PANMAX); dy = borne(b0 + e.y - by, PANMAX); redessine(); }
        }
        if (e.type != IMAGE) continue;
        if (!tourne) { t = ms(); n = 0; if (!sale) continue; }
        else {
            cap = cap + 1 & 255;
            n++;
            i = ms() - t;
            if (i >= 1000) { ips = (n * 500 + (i >> 2)) / (i >> 1); n = 0; t += i; }
        }
        sale = 0;
        dessine();
        if (!tourne) images(f, 0);
    }
    return 0;
}
