/* modele.c : le modeleur, étapes 1 « Voir » (rapport 14) et 2 « Choisir et déplacer » (rapport 15). Étapes 3 « Créer » (rapport 17), 4 « Garder » (rapport 19).

   Bouton droit : tourner     milieu, ou Maj + droit : déplacer     molette, + - : zoom     Espace : rotation seule
   F : les traits utiles, ou tous (rapport 24)
   1 opaque, 2 transparent, 3 fil de fer     D : vue de départ     O : la liste des objets

   Gauche : choisir, ou tirer une flèche     A : tout     G : grille     Ctrl+Z, Ctrl+Y     Ctrl+S     Échap
   I : insérer un fichier     R : tourner     S : agrandir (rapport 21)

   Quatre banques de code (rapports 16, 19 et 28). Ici, la banque 1 : la boucle, edition.c (la sélection, les flèches, annuler), objet.c
   (la boîte), calcul.c (l'arithmétique sur 32 bits). banque2.c : les outils ; banque3.c : les fichiers, placer, assembler ; banque4.c :
   l'affichage, avec les tableaux qui ne servent qu'à lui. Les variables : vars.h.
   La carte graphique fait la rotation et la projection ; le tri des faces (peintre) se fait ici. */
#include "irx.h"
#include "im1.h"
#include "banques.h"
#define G
#include "vars.h"
#include "appels.h"
#include "commun.c"
#include "calcul.c"
#include "vue.c"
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

#include "edition.c"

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
    if (liste) effacer(f, BLANC);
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
    else if (t == 'f' || t == 'F') { tous = !tous; dit(tous ? "traits : tous" : "traits : les utiles"); }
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
    for (n = 0; n < 1024; n++) tampon[n] = 0;      /* le reste à zéro : ses variables propres sont au bout */
    for (; k < 8192; k += n) {
        n = k & 1023 ? 1024 - (k & 1023) : 1024;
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
    int i, bouton, bx, by, a0, b0, t, n, ax, ay, attente;
    if (version() < 0x0C01) { puts("MODELE : noyau 0x0C01 attendu"); return 1; }
    f = fenetre("Modele", L, H);
    if (f < 0) return 1;
    b4 = banque(2);
    b5 = banque(3);
    i = (carte() & 1) == 0 ? 3 : 0;
    for (n = 2; n < 5 && !i; n++) i = charge(n);
    if (i) {
        effacer(f, BLANC);
        cat(cat(lig, nom + 1), i == 1 ? " introuvable." : " ne va pas avec ce MODELE.IRX : copier les quatre.");
        texte(f, 8, 8, i == 3 ? "La carte graphique ne conna\xEEt pas LINE_V." : lig, NOIR, TRANSPARENT);
        montrer(f);
        while (evenement(f, &e) != FERMER) ;
        return 2;
    }
    ecris_mot(b5, ZDEB, 0);        /* « annuler » commence ici */
    rendu = OPAQUE;
    grille = 2;
    axe = -1;
    depart();
    couleurs_vues();
    debut();
    mode = quitte = 0;
    etat = -1;
    attente = geste = bouton = bx = by = a0 = b0 = n = 0;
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
        if (attente && e.type != BOUGE) { attente = 0; if (geste == TIRER) tire(ax, ay); }     /* une fois par image, avant tout autre événement */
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
            if (geste == TIRER) { ax = e.x - bx; ay = e.y - by; attente = 1; images(f, 1); }
            else if (geste == 1) penche(a0 + (e.x - bx >> 1), b0 + (e.y - by >> 1));
            else if (geste == 2) { dx = borne(a0 + e.x - bx, PANMAX); dy = borne(b0 + e.y - by, PANMAX); redessine(); }
        } else if (e.type == BOUGE && mode == CONTOUR) contour_bouge(e.x, e.y);
        if (e.type != IMAGE) continue;
        if (!tourne) { t = ms(); n = 0; if (!sale) { if (!geste) images(f, 0); continue; } }
        else {
            cap = cap + 1 & 255;
            n++;
            i = ms() - t;
            if (i >= 1000) { ips = (n * 500 + (i >> 2)) / (i >> 1); n = 0; t += i; }
        }
        sale = 0;
        dessine();
        if (!tourne && !geste) images(f, 0);
    }
    return 0;
}
