/* modele.c : le modeleur, étapes 1 « Voir » (rapport 14) et 2 « Choisir et déplacer » (rapport 15). Étapes 3 « Créer » (rapport 17), 4 « Garder » (rapport 19).

   Bouton droit : tourner     milieu, ou Maj + droit : déplacer     molette, + - : zoom     Espace : rotation seule
   1 opaque, 2 transparent, 3 fil de fer     D : vue de départ     O : la liste des objets

   Gauche : choisir, ou tirer une flèche     A : tout     G : grille     Ctrl+Z, Ctrl+Y     Ctrl+S     Échap
   I : insérer un fichier     R : tourner     S : agrandir (rapport 21)

   Trois banques de code (rapports 16 et 19). Ici, la banque 1, ce qui tourne à chaque image : edition.c (la sélection, les flèches, annuler),
   objet.c (normales, triangles), calcul.c (l'arithmétique sur 32 bits). Dans les autres, ce qui tourne une fois par action :
   banque2.c, les outils ; banque3.c, les fichiers. Les variables : vars.h.
   La carte graphique fait la rotation et la projection ; le tri des faces (peintre) se fait ici. */
#include "irx.h"
#include "im1.h"
#include "banques.h"
#define G
#include "vars.h"
int zone2[ZONE2], zone3[ZONE3];    /* les variables propres aux banques 2 et 3 : elles seules s'en servent (banque1.s les cite) */
#include "appels.h"
#include "commun.c"
#include "calcul.c"
#include "objet.c"

const int zooms[17] = { 50, 59, 71, 84, 100, 119, 141, 168, 200, 238, 283, 336, 400, 476, 566, 673, 800 };
const int teintes[42] = {          /* rouge, vert, bleu de la face la plus sombre, puis ce qu'ajoute chacun des 31 pas */
    30, 70, 40, 4, 5, 4,    60, 60, 64, 5, 5, 5,    80, 25, 25, 5, 3, 3,
    30, 50, 90, 3, 4, 5,    90, 80, 20, 5, 5, 3,    90, 50, 20, 5, 4, 2,
    110, 75, 62, 4, 4, 4
};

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
   la moyenne des coins se trompait dans une vue sur onze (rapport 14 §7). L'ordre de l'image d'avant est déjà presque bon.
   Objet ouvert : on voit aussi l'intérieur. Une face vue de dos passe d'après son coin le plus LOIN : elle est alors toujours dessinée avant
   une face de devant qui la cache (rapport 17 §12). */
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
        if (!ferme && regard(FN + i * 3) >= 0)
            for (c = C + FD[i]; c != fin; c++) if (fond[*c] > p) p = fond[*c];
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
            if (rendu == OPAQUE && v >= 0) {
                if (ferme) continue;
                v >>= 1;           /* l'intérieur, plus sombre */
            }
            v = abs(v) >> 8;
            face(k, 1, face_choisie(k) ? 0xFDEC : ramp[FC[k] * 32 + (v > 31 ? 31 : v)], rendu == OPAQUE);
        }
    }
    if (rendu != OPAQUE) for (i = 0; i < nf; i++) face(i, 0, 0, 1);
    place(2);
    gfx(0x0900, 3);
}

/* ---- la fenêtre ---- */
void infos(void) {
    char *d;
    if (nsel) { infos_choix(); return; }
    d = cat(lig, nom);
    if (pos != enreg) d = cat(d, " *");
    d = nombre(cat(d, "   "), ns);
    d = nombre(cat(d, " sommets  "), na);
    d = nombre(cat(d, " ar\xEAtes  "), nf);
    d = cat(cat(d, " faces  "), !nf ? "vide   " : ferme ? "ferm\xE9   " : "ouvert   ");
    d = cat(nombre(d, p4 >> 3), " %");
    if (tourne && ips) cat(nombre(cat(d, "   "), ips), " images/s");
    lig[78] = 0;
}
void dessine(void) {
    effacer(f, liste ? BLANC : 0xE73C);
    if (!liste) {
        scene();
        if (nsel) marques();
        if (mode >= NOMMER) dessine_garde();
        else if (mode) dessine_outil();
        else {
            infos();
            bandeau(lig, refus ? erreur : nsel ?
                    "E extruder  K chanfrein  M miroir  R tourner  S taille  T couleur  Ctrl+D X L" :
                    "N nouveau  B bo\xEEte  C cylindre  P contour  O ouvrir  I ins\xE9rer  Ctrl+S  Espace");
        }
    } else {
        dessine_liste();
    }
    montrer(f);
}

/* ---- les gestes ---- */
void touche(int t) {
    int r;
    if (liste) { touche_liste(t); return; }
    r = t == '1' || t == '&' ? OPAQUE : t == '2' || t == 0xE9 ? VERRE : t == '3' || t == '"' ? FIL : 0;    /* AZERTY : avec ou sans Maj */
    if (touche_outil_ou_question(t)) return;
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

extern int _ldata[];               /* __ldata : la fin de mon code et de mes constantes */
int charge(int no) {               /* MODELE.BK<no> -> banque(no - 2) ; 0 : bon, 1 : absent, 2 : fabriqué pour un autre MODELE.IRX (rapport 16 §2) */
    int k, n, *p;
    strcpy(nom, "/MODELE.BK");
    nom[10] = '0' + no;
    nom[11] = 0;
    if (fichier_op(1, nom + 1, 0) && fichier_op(1, nom, 0)) return 1;
    if (apific(7, &n, 0, 1) || !nbfic) return 1;
    for (k = 0; !apific(7, tampon, 0, 1024) && nbfic; k += n) {
        n = nbfic;
        if (n > 8192 - k) return 2;
        ecrire_banque(banque(no - 2), k, tampon, n);
    }
    lire_banque(banque(no - 2), 0, &n, 1);         /* son premier mot : la somme des miens */
    for (p = (int *)0xC000; p != _ldata; p++) n -= *p;
    return k && !n ? 0 : 2;
}

void couleurs_vues(void) {          /* ramp : 32 teintes par couleur */
    const int *q;
    int i, j;
    q = teintes;
    for (i = 0; i < 7; i++, q += 6)
        for (j = 0; j < 32; j++) ramp[i * 32 + j] = rvb(q[0] + j * q[3], q[1] + j * q[4], q[2] + j * q[5]);
}

int main(void) {
    struct evt e;
    int i, bouton, bx, by, a0, b0, t, n;
    if (version() < 0x0C01) { puts("MODELE : noyau 0x0C01 attendu"); return 1; }
    f = fenetre("Modele", L, H);
    if (f < 0) return 1;
    i = (carte() & 1) == 0 ? 3 : charge(2);
    if (!i) i = charge(3);
    if (i) {
        effacer(f, BLANC);
        cat(cat(lig, nom + 1), i == 1 ? " introuvable." : " ne va pas avec ce MODELE.IRX : copier les trois.");
        texte(f, 8, 8, i == 3 ? "La carte graphique ne conna\xEEt pas LINE_V." : lig, NOIR, TRANSPARENT);
        montrer(f);
        while (evenement(f, &e) != FERMER) ;
        return 2;
    }
    rendu = OPAQUE;
    grille = 2;
    axe = -1;
    depart();
    couleurs_vues();
    debut();
    mode = quitte = 0;
    etat = -1;
    geste = bouton = bx = by = a0 = b0 = n = 0;
    t = ms();
    while (!quitte) {
        i = pos == enreg ? 0 : nc ? 3 : 1;
        if (i != etat) { etat = i; montre_etat(); }            /* avant de rendre la main : l'arrêt doit le savoir */
        if (evenement(f, &e) == FERMER) {
            if (geste == TIRER || mode && mode < NOMMER) touche_edition(T_ECHAP, 0);
            mode = 0;
            if (libre(FIN)) break;
            continue;
        }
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
                else if (mode == CONTOUR && e.y < YB) contour_clic(e.x, e.y);
                else if (mode == COULEUR && e.y >= YB && e.y < YB + 18) clic_couleur(e.x);
            } else {
                bouton = e.boutons;
                geste = bouton == B_MILIEU || TOUCHES[7] & MAJ ? 2 : mode == CONTOUR ? 4 : 1;      /* 4 : rien */
                bx = e.x; by = e.y;
                a0 = geste == 1 ? cap : dx;
                b0 = geste == 1 ? site : dy;
            }
        } else if (e.type == LACHE) { if (geste && e.boutons == bouton) { if (geste == TIRER) fin_tirage(); geste = 0; } }
        else if (liste) geste = 0;
        else if (e.type == BOUGE && geste) {
            if (geste == TIRER) tire(e.x - bx, e.y - by);
            else if (geste == 1) penche(a0 + (e.x - bx >> 1), b0 + (e.y - by >> 1));
            else if (geste == 2) { dx = borne(a0 + e.x - bx, PANMAX); dy = borne(b0 + e.y - by, PANMAX); redessine(); }
        } else if (e.type == BOUGE && mode == CONTOUR) contour_bouge(e.x, e.y);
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
