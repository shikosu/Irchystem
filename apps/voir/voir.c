/* voir.c : montrer un gros objet 3D (rapport 25).   voir NOM   ouvre NOM.V3D, préparé sur le Mac par v3d.py, sinon NOM.OBJ (rapport 27, obj.c).

   Bouton droit : tourner     milieu, ou Maj + droit : déplacer     molette, + - : zoom     flèches : tourner
   Espace : rotation seule     D : vue de départ     O : la liste des .V3D et .OBJ du dossier (sans nom, VOIR commence par elle)

   L'objet est une liste de commandes (VERTEX, TRI) rangée une fois dans la carte graphique, derrière la fenêtre. Une image : effacer la
   couleur et la profondeur, envoyer la matrice, puis CALL ; la carte lit la liste, tourne, projette et peint avec son tampon Z.
   Mémoire de la carte, par la fonction cacher() : la zone utile, puis 640 x 480 mots de Z, puis la liste. */
#include "irx.h"
#include "im1.h"
#include "banques.h"
#include "calcul.c"

enum { L = 640, H = 480, YB = 444, CX = 320, CY = 222, P100 = 400, PMAX = 1600, PANMAX = 800, MAJ = 0x22, ENTETE = 16, MAXE = 60 };
const int zooms[13] = { 50, 59, 71, 84, 100, 119, 141, 168, 200, 238, 283, 336, 400 };

int f, m[9], cap, site, dx, dy, p4;           /* p4 : le zoom, en quarts de pour cent */
int objet, tourne, ips, sale;                 /* objet : une liste valable est dans la carte */
unsigned adr[2], zh, zl, lh, ll;              /* la carte : la zone utile, le Z, la liste (fort, faible) */
unsigned ah, al;                              /* où j'écris */
unsigned tete[ENTETE], perdus, inconnus, nim;
int tampon[1024];                             /* un morceau de fichier, ou les noms de la liste, 13 caractères chacun */
int liste, ne, rang;                          /* la liste est montrée ; ses noms ; celui qui est choisi */
int som[1280];                                /* obj.c : les sommets d'un paquet, commandes VERTEX */
char raison[48];                              /* obj.c : un refus avec son numéro de ligne */
int der;                                      /* l'heure du dernier tour() */
char nom[64], voulu[64], lig[120], mes[120];  /* l'objet montré ; celui qu'on demande ; le bandeau ; un refus */

char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }
char *nombre(char *d, unsigned n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}
void redessine(void) { sale = 1; images(f, 1); }

void bandeau(void) {                          /* lig, au bas de la fenêtre */
    rect(f, 0, YB, L, H - YB, GRIS);
    rect(f, 0, YB, L, 1, NOIR);
    texte(f, 8, YB + 2, lig, NOIR, TRANSPARENT);
    montrer(f);
}
int tour(void) {                              /* rendre la main jusqu'à l'image suivante ; rend 1 si Échap a été tapé */
    struct evt e;
    int t, r;
    r = 0;
    images(f, 1);
    while ((t = evenement(f, &e)) != IMAGE) {
        if (t == FERMER) quitter(0);
        if (t == TOUCHE && e.touche == T_ECHAP) r = 1;
    }
    der = ms();
    return r;
}

/* ---- un .V3D vers la carte ---- */
void avance(unsigned n) { al += n; if (al < n) ah++; }
unsigned envoie(int *p, int n) {              /* n mots à {ah, al} ; rend leur somme. La fenêtre 0xE000 montre 4 096 mots de la carte */
    int *q, *fin;
    unsigned o, k, s;
    s = 0;
    while (n) {
        o = al & 0xFFF;
        k = 4096 - o;
        if (k > (unsigned)n) k = n;
        GWIN_BANK = ah << 4 | al >> 12;
        q = (int *)GFX_FENETRE + o;
        for (fin = p + k; p != fin; ) { s += *p; *q++ = *p++; }
        n -= k;
        avance(k);
    }
    return s;
}
int lit(int *d, int n) { return !apific(7, d, 0, n) && nbfic == n; }       /* n mots, tous */
char *charge_v3d(int *t) {                    /* voulu -> la carte ; rend 0, ou le refus. Un en-tête refusé laisse l'objet d'avant */
    int n;
    unsigned h, l, s, k, *e;
    e = (unsigned *)tampon;
    if (fichier_op(1, voulu, 0)) return "ne s'ouvre pas";
    if (!lit(tampon, ENTETE) || e[0] != 0x5633) return "n'est pas un .V3D";
    if (e[1] != 0x4401) return "vient d'une autre version de v3d.py";
    h = e[2]; l = e[3];
    if (h > 4 || h == 4 && l > 43856) return "est trop gros";                   /* 306 000 mots */
    k = l + ENTETE;                           /* la taille : 2 octets par mot, en-tête compris */
    if (t[1] != k << 1 || t[0] != ((h + (k < l)) << 1 | k >> 15)) return "est ab\xEEm\xE9 : mauvaise longueur";
    for (n = s = k = 0; n < 8; n++) { s += e[6 + n]; if (s < e[6 + n]) k++; }
    if (s != l || k != h || e[5] != 3 && e[5] != 7) return "est ab\xEEm\xE9 : mauvais en-t\xEAte";
    for (n = 0; n < ENTETE; n++) tete[n] = e[n];
    objet = 0;
    while (GFX_STAT & 2) ;                    /* la carte lit peut-être encore l'ancienne liste */
    ah = lh; al = ll;
    s = 0;
    while (h || l) {
        n = h || l > 1024 ? 1024 : l;
        if (!lit(tampon, n)) return "ne se lit pas jusqu'au bout";
        s += envoie(tampon, n);
        if (l < (unsigned)n) h--;
        l -= n;
    }
    if (s != tete[14]) return "est ab\xEEm\xE9 : mauvaise somme";
    objet = 1;
    return 0;
}

#include "obj.c"

int finit(char *s, char *f) {                 /* le nom s finit par f (4 caractères), et a quelque chose devant */
    int n;
    n = strlen(s) - 4;
    return n > 0 && !strcmp(s + n, f);
}
int absent(int *t) { return fichier_op(4, voulu, t) || t[2] & 0x10; }
char *charge(void) {                          /* sans point dans le nom : le .V3D, sinon le .OBJ */
    int t[3];
    char *p, *q, *r;
    for (p = q = voulu; *p; p++) if (*p == '/') q = p + 1;
    for (; *q && *q != '.'; q++) ;
    if (*q) { if (absent(t)) return "introuvable"; }
    else {
        cat(p, ".V3D");
        if (absent(t)) {
            cat(p, ".OBJ");
            if (absent(t)) { *p = 0; return "introuvable, ni en .V3D ni en .OBJ"; }
        }
    }
    r = finit(voulu, ".OBJ") ? charge_obj(t) : charge_v3d(t);
    if (!r) strcpy(nom, voulu);
    return r;
}

/* ---- la vue ---- */
void depart(void) { cap = 236; site = 8; dx = dy = 0; p4 = P100; }
int borne(int v, int b) { return v > b ? b : v < -b ? -b : v; }
void zoom(int n) {                            /* de cran en cran ; ce qui est au milieu de la fenêtre y reste */
    int p, i;
    p = p4;
    for (; n > 0; n--) { for (i = 0; i < 12 && zooms[i] * 4 <= p; i++) ; p = zooms[i] * 4; }
    for (; n < 0; n++) { for (i = 12; i > 0 && zooms[i] * 4 >= p; i--) ; p = zooms[i] * 4; }
    if (p == p4) return;
    dx = borne(muldiv(dx, p, p4), PANMAX);
    dy = borne(muldiv(dy, p, p4), PANMAX);
    p4 = p;
    redessine();
}
void penche(int a, int b) { cap = a & 255; site = borne(b, 64); tourne = 0; redessine(); }

/* ---- la liste ---- */
void montre_liste(void) {                     /* les 60 premiers .V3D et .OBJ du dossier courant, triés ; mes : ce qu'il faut dire en bas */
    char n[14], *p;
    int t[3], i, k, r;
    p = (char *)tampon;
    ne = rang = tourne = 0;
    liste = 1;
    for (k = 0; (r = lister(".", k, n, t)) > 0; k++) {
        if (t[2] & 0x10 || !finit(n, ".V3D") && !finit(n, ".OBJ")) continue;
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
        else if (!ne) strcpy(mes, "aucun .V3D ni .OBJ ici");
    }
    redessine();
}
void ouvre(void) {                            /* voulu -> l'objet montré ; un refus montre la liste */
    char *r;
    mes[0] = 0;
    cat(cat(lig, "Lecture de "), voulu);
    bandeau();
    tour();                                   /* montrer() ne paraît à l'écran qu'une fois la main rendue */
    r = charge();
    if (r) { cat(cat(cat(mes, voulu), " "), r); montre_liste(); return; }
    liste = tourne = 0;
    depart();
    redessine();
}
void choisit(int i) {
    if (i < 0 || i >= ne) return;
    strcpy(voulu, (char *)tampon + i * 13);
    ouvre();
}
void touche_liste(int t) {
    int s;
    if (t == T_ENTREE) { choisit(rang); return; }
    if (t == T_ECHAP || t == 'o' || t == 'O') {
        if (objet) { liste = mes[0] = 0; redessine(); }
        return;
    }
    s = rang + (t == T_BAS ? 1 : t == T_HAUT ? -1 : t == T_DROITE ? 20 : t == T_GAUCHE ? -20 : 0);
    if (s >= 0 && s < ne && s != rang) { rang = s; redessine(); }
}
void dessine_liste(void) {
    int i;
    dossier_courant(cat(lig, "Objets de "), 64);
    texte(f, 8, 8, lig, NOIR, TRANSPARENT);
    for (i = 0; i < ne; i++) {
        if (i == rang) rect(f, 208 * (i / 20), 30 + 20 * (i % 20), 208, 20, SOMBRE);
        texte(f, 8 + 208 * (i / 20), 32 + 20 * (i % 20), (char *)tampon + i * 13, i == rang ? BLANC : NOIR, TRANSPARENT);
    }
}

/* ---- une image ---- */
void scene(void) {
    int i;
    vue_de(m, cap, site);
    cible(f);
    place(13);
    gfx(0x0100, adr[0], adr[1], L, H);        /* où peindre */
    gfx(0x0101, zh, zl, L, H);                /* le tampon Z */
    gfx(0x0203, 0xE73C, 0);                   /* effacer les deux */
    place(21);
    gfx(0x0900, tete[5]);
    /* le point le plus loin du centre est à 13 000 : 200 pixels à 100 %. La profondeur est divisée par 16 (de 13 300 à 14 924) : presque
       pas de perspective, et toujours au delà de K = 13 000, sinon la carte écrase Z à 65 535 */
    gfx(0x1200, CX + dx << 4, CY + dy << 4, muldiv(p4, 217, P100), 13000, 100);
    gfx(0x1100, m[0], m[1], m[2], m[3], m[4], m[5], m[6] >> 4, m[7] >> 4, m[8] >> 4, 0, 0, 14112);
    ah = lh; al = ll;
    for (i = 6; i < 14 && tete[i]; i++) {     /* 65 535 mots au plus par CALL ; les morceaux finissent entre deux commandes */
        place(4);
        gfx(0x1700, ah, al, tete[i]);
        avance(tete[i]);
    }
    place(2);
    gfx(0x0900, 3);
}
void dessine(void) {
    char *d;
    if (liste) { rect(f, 0, 0, L, YB, BLANC); dessine_liste(); }              /* pas effacer() : il viderait aussi l'objet rangé dans la carte */
    else scene();
    d = lig;
    lig[0] = 0;
    if (liste) strcpy(lig, mes);
    else {
        d = nombre(cat(cat(d, nom), "   "), tete[4]);
        d = nombre(cat(d, " triangles   "), p4 >> 2);
        d = cat(d, " %");
        if (tourne && ips) cat(nombre(cat(d, "   "), ips), " images/s");
    }
    bandeau();
    texte(f, 8, YB + 19, liste ? "clic, ou fl\xE8ches puis Entr\xE9e : ouvrir     \xC9chap : retour" :
          "droit : tourner  milieu : d\xE9placer  molette : zoom  Espace  D : d\xE9part  O : ouvrir", SOMBRE, TRANSPARENT);
    perdus += *(unsigned *)0xF0B3;            /* deux compteurs de la carte, remis à zéro quand on les lit */
    inconnus += *(unsigned *)0xF0B2;
    if (perdus || inconnus) {
        d = nombre(cat(lig, "CARTE : mots perdus "), perdus);
        nombre(cat(d, ", commandes inconnues "), inconnus);
        texte(f, 8, 8, lig, NOIR, BLANC);
    }
    montrer(f);
    nim++;
}

void touche(int t) {
    if (liste) { touche_liste(t); return; }
    if (t == '+' || t == '=') zoom(1);
    else if (t == '-') zoom(-1);
    else if (t == T_DROITE) penche(cap + 8, site);
    else if (t == T_GAUCHE) penche(cap - 8, site);
    else if (t == T_BAS) penche(cap, site + 8);
    else if (t == T_HAUT) penche(cap, site - 8);
    else if (t == ' ') { tourne = !tourne; ips = 0; redessine(); }
    else if (t == 'd' || t == 'D' || t == T_DEBUT) { depart(); redessine(); }
    else if (t == 'o' || t == 'O') { mes[0] = 0; montre_liste(); }
}
void debut(void) {                            /* le nom donné au Terminal, en majuscules */
    char *p;
    int i;
    lig[0] = 0;
    lire_arguments(lig, 64);
    for (p = lig; *p == ' '; p++) ;
    for (i = 0; *p && *p != ' ' && i < 58; p++) voulu[i++] = *p >= 'a' && *p <= 'z' ? *p - 32 : *p;
    voulu[i] = 0;
    if (!i) { montre_liste(); return; }
    ouvre();
}

int main(void) {
    struct evt e;
    int i, geste, bouton, bx, by, a0, b0, t, n;
    unsigned o;
    if (version() < 0x0C01) { puts("VOIR : noyau 0x0C01 attendu"); return 1; }
    f = fenetre("Voir", L, H);
    if (f < 0) { puts("VOIR : plus de place pour une fen\xEAtre"); return 1; }
    i = carte() & 2 ? cacher(f, 2, adr) ? 0 : 1 : 2;
    if (i) {
        effacer(f, BLANC);
        texte(f, 8, 8, i == 1 ? "La carte graphique n'a plus de place : fermer une fen\xEAtre, puis relancer VOIR." :
              "La carte graphique ne conna\xEEt pas CALL.", NOIR, TRANSPARENT);
        montrer(f);
        while (evenement(f, &e) != FERMER) ;
        return 2;
    }
    o = L * H;                                /* 307 200 = {4, 45 056} ; 512 mots de plus : la couleur et le Z d'un pixel dans deux banques */
    zh = adr[0] + mulhu(L, H); zl = adr[1] + o; if (zl < o) zh++;
    lh = zh + mulhu(L, H); ll = zl + o; if (ll < o) lh++;
    zl += 512; if (zl < 512) zh++;
    ll += 1024; if (ll < 1024) lh++;
    depart();
    debut();
    i = *(unsigned *)0xF0B3; i = *(unsigned *)0xF0B2;                         /* ce qui s'est perdu avant moi */
    redessine();
    geste = bouton = bx = by = a0 = b0 = n = 0;
    t = ms();
    while (evenement(f, &e) != FERMER) {
        if (e.type == TOUCHE) touche(e.touche);
        else if (e.type == MOLETTE) { if (!liste) zoom(e.touche); }
        else if (e.type == APPUI) {
            if (liste) {
                if (e.boutons == B_GAUCHE && e.y >= 30 && e.y < 430 && e.x < 624) choisit(e.x / 208 * 20 + (e.y - 30) / 20);
            } else if (!geste && e.boutons != B_GAUCHE) {
                bouton = e.boutons;
                geste = bouton == B_MILIEU || TOUCHES[7] & MAJ ? 2 : 1;
                bx = e.x; by = e.y;
                a0 = geste == 1 ? cap : dx;
                b0 = geste == 1 ? site : dy;
            }
        } else if (e.type == LACHE) { if (geste && e.boutons == bouton) geste = 0; }
        else if (liste) geste = 0;
        else if (e.type == BOUGE && geste) {
            if (geste == 1) penche(a0 + (e.x - bx >> 1), b0 + (e.y - by >> 1));
            else { dx = borne(a0 + e.x - bx, PANMAX); dy = borne(b0 + e.y - by, PANMAX); redessine(); }
        }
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
