/* modele.c : prototype du modeleur 3D (rapport 12, étape 0), pour l'essai sur les vraies cartes. Il ne modifie rien et n'écrit aucun fichier.

   Glisser (bouton gauche) : tourner     clic : choisir une face     Espace : rotation seule     + - ou molette : zoom
   1 peintre, 2 tampon Z, 3 transparent  N : 1, 4, 8, 16 pièces      C : contrôle (les pixels de la carte contre ceux de l'émulateur) */
#include "irx.h"
#include "im1.h"
#include "trois_d.h"
#include "forme.h"
#include "attendu.h"               /* ATT[3] : les sommes que donne l'émulateur (faire.sh) */

enum { W = 640, H = 480, NF = 50, NT = 124, LOIN = 14112, PEINTRE = 1, TAMPON, VERRE };
#ifndef GFX_LOST
#define GFX_LOST (*(unsigned *)0xF0B3)   /* mots de commande perdus, puis commandes inconnues : la lecture remet à 0 */
#endif
#ifndef GFX_CERR
#define GFX_CERR (*(unsigned *)0xF0B2)
#endif
enum { T_MOLETTE = 9 };            /* MOLETTE, rapport 13 : pas encore dans irx.h */

int f, m[9], teinte[NF], face[NF], ordre[NF], prof[NF];
int mode, np, focale, ax, ay, tourne;
int sel, selk, dms;                /* face choisie (-1), sa pièce, durée du choix */
unsigned adr[2], zh, zl, ramp[32];
unsigned perdus, inconnus;
int ctl;                           /* contrôle : 0 non, 1 à 3 le mode à vérifier, 4 fini */
unsigned som[3];
char lig[80];

/* ---- texte ---- */
char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }
char *nombre(char *d, unsigned n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}
char *hexa(char *d, unsigned n) {
    int i, c;
    for (i = 12; i >= 0; i -= 4) { c = n >> i & 15; *d++ = c < 10 ? '0' + c : 'A' + c - 10; }
    *d = 0;
    return d;
}

/* ---- la scène ---- */
void sommets_env(int base, int n, int quoi, int k) {   /* quoi : 0 les teintes, 1 noir, 2 numéros de face */
    int i, *p, c, g;
    p = XYZ;
    for (i = 0; i < n; i++, p += 3) {
        if ((i & 31) == 0) place(160);
        g = PROV[i];
        c = quoi == 1 ? 0 : quoi == 2 ? k * NF + g + 1 : g == sel && k == selk ? 0xFC60 : teinte[g];
        gfx(0x1300 | base + i, p[0], p[1], p[2], c);
    }
}
void triangles(int a, int n) {
    int i, *p;
    p = TRI + a * 3;
    for (i = 0; i < n; i++, p += 3) {
        if ((i & 63) == 0) place(128);
        gfx(0x1400 | p[0], p[1] << 8 | p[2]);
    }
}
void aretes(int toutes) {          /* tampon Z : seulement celles d'une face visible */
    int i, *p;
    p = ARE;
    for (i = 0; i < 112; i++, p += 4) {
        if ((i & 63) == 0) place(128);
        if (toutes || face[p[2]] || face[p[3]]) gfx(0x1F00 | p[0], p[1] << 8 | p[1]);
    }
}
void lumiere(void) {               /* teinte et sens de chaque face ; lumière dans l'axe du regard */
    int i, *p, v;
    p = NOR;
    for (i = 0; i < NF; i++, p += 3) {
        v = mulh(m[6], p[0] << 9) + mulh(m[7], p[1] << 9) + mulh(m[8], p[2] << 9);
        face[i] = v < 0;
        if (v < 0) v = -v;
        v >>= 8;
        teinte[i] = ramp[v > 31 ? 31 : v];
    }
}
void trier(void) {                 /* du fond vers l'avant ; l'ordre de l'image d'avant est déjà presque bon */
    int i, j, k, *p;
    p = CEN;
    for (i = 0; i < NF; i++, p += 3) prof[i] = mulh(m[6], p[0]) + mulh(m[7], p[1]) + mulh(m[8], p[2]);
    for (i = 1; i < NF; i++) {
        k = ordre[i];
        for (j = i; j > 0 && prof[ordre[j - 1]] < prof[k]; j--) ordre[j] = ordre[j - 1];
        ordre[j] = k;
    }
}
void peintre(void) {               /* chaque face visible, puis ses arêtes (sommets noirs : numéros + 96) */
    int i, j, k, b, *q;
    for (i = 0; i < NF; i++) {
        k = ordre[i];
        if (!face[k]) continue;
        if (k < 48) {
            triangles(k * 2, 2);
            place(4);
            q = QUA + k * 4;
            gfx(0x1F00 | q[0] + 96, q[1] + 96 << 8 | q[2] + 96);
            gfx(0x1F00 | q[2] + 96, q[3] + 96 << 8 | q[0] + 96);
        } else {
            triangles(k == 48 ? 96 : 110, 14);
            place(16);
            b = k == 48 ? 96 : 144;
            for (j = 0; j < 16; j += 2) gfx(0x1F00 | b + j, b + j + 1 << 8 | b + (j + 2 & 15));
        }
    }
}
void pose(int k) {                 /* vue presque sans perspective : 3e ligne de la matrice / 16 */
    int tx, ty, tz;
    tx = ty = 0;
    tz = LOIN;
    if (np > 1) {
        tz = 28000;
        tx = ((k & 3) * 2 - 3) * 2800;
        ty = ((k >> 2) * 2 - (np - 1 >> 2)) * (np > 8 ? 1500 : 4000);
    }
    place(19);
    gfx(0x1200, W << 3, H << 3, focale, 13000, 100);
    gfx(0x1100, m[0], m[1], m[2], m[3], m[4], m[5], m[6] >> 4, m[7] >> 4, m[8] >> 4, tx, ty, tz);
}
void debut(int fond) {
    cible(f);
    place(13);
    gfx(0x0100, adr[0], adr[1], W, H);
    gfx(0x0101, zh, zl, W, H);
    gfx(0x0203, fond, 0);
}
void etat(int s) { place(2); gfx(0x0900, s); }

void dessine(void) {
    int k;
    tourner(m, ax, ay, 0);
    debut(0xE73C);
    lumiere();
    if (mode == PEINTRE) trier();
    for (k = 0; k < np; k++) {
        pose(k);
        sommets_env(0, 96, 0, k);
        if (mode == PEINTRE) {
            sommets_env(96, 64, 1, k);
            etat(0x0008);
            peintre();
        } else {
            etat(mode == VERRE ? 0x0020 : 0x000B);
            triangles(0, NT);
            sommets_env(0, 64, 1, k);
            aretes(mode == VERRE);
        }
    }
    etat(3);
}

/* ---- relire la carte ---- */
unsigned pixel(int x, int y) {
    unsigned a, o, h;
    o = y * W;
    h = adr[0] + mulhu(y, W);
    a = adr[1] + o;
    if (a < o) h++;
    a += x;
    if (a < (unsigned)x) h++;
    GWIN_BANK = h << 4 | a >> 12;
    return GFX_FENETRE[a & 0xFFF];
}
void choisir(int x, int y) {       /* les faces dessinées avec leur numéro, un pixel relu ; l'image est refaite avant montrer() */
    int k, t;
    unsigned n;
    if (x < 0 || y < 0 || x >= W || y >= H) return;
    t = ms();
    tourner(m, ax, ay, 0);
    debut(0);
    for (k = 0; k < np; k++) {
        pose(k);
        sommets_env(0, 96, 2, k);
        etat(0x000B);
        triangles(0, NT);
    }
    while (GFX_STAT & 2) ;
    n = pixel(x, y);
    sel = -1;
    if (n) { sel = (n - 1) % NF; selk = (n - 1) / NF; }
    dms = ms() - t;
}
unsigned somme(void) {             /* tous les pixels de la vue, dans l'ordre */
    unsigned s, *p, *fin;
    int y;
    while (GFX_STAT & 2) ;
    s = 0;
    for (y = 0; y < H; y++) {
        int x;
        x = 0;
        while (x < W) {
            s += pixel(x, y);
            s = s << 1 | s >> 15;
            x += 1;
        }
    }
    return s;
}
void controle(void) {              /* une pose fixe dans chaque mode ; un mode par image, pour rendre la main */
    int o[7];
    o[0] = mode; o[1] = np; o[2] = focale; o[3] = ax; o[4] = ay; o[5] = sel; o[6] = tourne;
    mode = ctl; np = 1; focale = 600; ax = 12; ay = 30; sel = -1;
    dessine();
    som[ctl - 1] = somme();
    ctl++;
    mode = o[0]; np = o[1]; focale = o[2]; ax = o[3]; ay = o[4]; sel = o[5]; tourne = o[6];
}

void ecrit(int y) { texte(f, 8, y, lig, NOIR, TRANSPARENT); }
void infos(int ips) {
    char *d;
    int i;
    perdus += GFX_LOST;
    inconnus += GFX_CERR;
    d = cat(lig, mode == PEINTRE ? "1 peintre   " : mode == TAMPON ? "2 tampon Z   " : "3 transparent   ");
    d = nombre(d, np * NT);
    d = cat(d, " triangles   ");
    d = nombre(d, ips);
    d = cat(d, " images/s   perdus ");
    d = nombre(d, perdus);
    d = cat(d, "   inconnus ");
    nombre(d, inconnus);
    ecrit(6);
    if (sel >= 0) {
        d = cat(lig, "face ");
        d = nombre(d, sel);
        d = cat(d, "   piece ");
        d = nombre(d, selk + 1);
        d = cat(d, "   ");
        d = nombre(d, dms);
        cat(d, " ms");
        ecrit(24);
    }
    if (ctl == 4) {
        d = cat(lig, "controle ");
        for (i = 0; i < 3; i++) {
            d = cat(d, "  ");
            d = nombre(d, i + 1);
            d = cat(d, ": ");
            d = hexa(d, som[i]);
            d = cat(d, som[i] == ATT[i] ? " OK" : " ECHEC");
        }
        ecrit(42);
    }
    cat(lig, "glisser: tourner  clic: face  Espace  + -  1 2 3: rendu  N: pieces  C: test");
    ecrit(H - 20);
}

void zoom(int n) {
    focale += 30 * n;
    if (focale < 150) focale = 150;
    if (focale > 1000) focale = 1000;
}
void touche(int t) {
    if (t == '1' || t == '&') mode = PEINTRE;          /* AZERTY : avec ou sans Maj */
    else if (t == '2' || t == 0xE9) mode = TAMPON;
    else if (t == '3' || t == '"') mode = VERRE;
    else if (t == ' ') tourne = !tourne;
    else if (t == '+' || t == '=') zoom(1);
    else if (t == '-') zoom(-1);
    else if (t == 'c' || t == 'C') ctl = 1;
    else if (t == 'n' || t == 'N') { np = np == 1 ? 4 : np == 16 ? 1 : np * 2; sel = -1; }
}

int main(void) {
    struct evt e;
    int i, t, n, ips, tient, bx, by, lx, ly, bouge, z, vieux;
    unsigned o;
    if (version() < 0x0902) return 1;
    f = fenetre("Modele 3D (prototype)", W, H);
    if (f < 0) return 1;
    if ((carte() & 1) == 0 || !cacher(f, 2, adr)) {
        effacer(f, BLANC);
        texte(f, 8, 8, carte() & 1 ? "Pas assez de memoire dans la carte graphique : ferme une grande fenetre et relance." :
                                     "La carte graphique ne connait pas LINE_V.", NOIR, TRANSPARENT);
        montrer(f);
        while (evenement(f, &e) != FERMER) ;
        return 2;
    }
    o = W * H;                     /* le plan Z : dans la 1re image cachée, décalé de 512 mots (autre banque de la SDRAM) */
    zh = adr[0] + mulhu(W, H);
    zl = adr[1] + o;
    if (zl < o) zh++;
    zl += 512;
    if (zl < 512) zh++;
    for (i = 0; i < 32; i++) ramp[i] = rvb(30 + i * 4, 70 + i * 5, 40 + i * 4);
    for (i = 0; i < NF; i++) ordre[i] = i;
    mode = PEINTRE; np = 1; focale = 600; ax = 10; ay = 0; tourne = 1; sel = -1;
    perdus = inconnus = 0;
    i = GFX_LOST;
    i = GFX_CERR;                  /* les compteurs repartent de zéro */
    vieux = version() < 0x0C01;    /* noyau sans MOLETTE : on lit SOU_Z nous-mêmes (0 sur l'ancienne carte E/S) */
    z = *(int *)0xF006;
    t = ms(); n = ips = tient = bouge = bx = by = lx = ly = 0;
    images(f, 1);
    while (evenement(f, &e) != FERMER) {
        if (e.type == TOUCHE) touche(e.touche);
        else if (e.type == T_MOLETTE) zoom(e.touche);
        else if (e.type == APPUI && e.boutons == B_GAUCHE) { tient = 1; bouge = 0; bx = lx = e.x; by = ly = e.y; }
        else if (e.type == BOUGE && tient) {
            if (abs(e.x - bx) > 3 || abs(e.y - by) > 3) bouge = 1;
            if (bouge) { tourne = 0; ay += (e.x >> 1) - (lx >> 1); ax += (e.y >> 1) - (ly >> 1); lx = e.x; ly = e.y; }
        } else if (e.type == LACHE && tient) {
            tient = 0;
            if (!bouge) { tourne = 0; choisir(e.x, e.y); }
        }
        if (e.type != IMAGE) continue;
        if (vieux) { i = *(int *)0xF006; if (i != z) zoom(i - z); z = i; }
        if (ctl >= 1 && ctl <= 3) { controle(); t = ms(); n = 0; }
        if (tourne) ay++;
        dessine();
        n++;
        i = ms() - t;
        if (i >= 1000) { ips = (n * 500 + (i >> 2)) / (i >> 1); n = 0; t += i; }
        infos(ips);
        montrer(f);
    }
    return 0;
}
