/* noyau.c : le noyau d'Irchystem (rapport 05) : la boucle par image, les tâches, et les fonctions que
   les programmes appellent par la table de 0x1040 (irx_table.s).

   IRCHYS.IMX est compilé en une seule unité : ce fichier inclut les autres (os/faire.sh).
       cc -t 0x1000 -s crt0_noyau.s -I os -I lib -o noyau.s os/noyau.c      puis      as -I os -I lib noyau.s IRCHYS.IMX

   Les fonctions n_... tournent sur la pile du PROGRAMME qui appelle (dans sa banque de données) : elles
   ne changent pas BANK0 (sauf changer.s, qui change aussi la pile), et lancer() ne change BANK1 que
   le temps de lire le fichier. Le noyau ne garde aucun pointeur vers la mémoire d'un programme. */
#define IRX_NOYAU
#ifdef IM1
#include "im1.h"
#include "libc.h"
#else
#include "mac.h"
#endif
#include "irx.h"
#include "gpu.c"
#include "fenetres.c"
#include "entrees.c"
#include "lancer.c"
#include "sd.c"
#include "outil.c"

int courante = -1;                 /* place du programme qui tourne ; -1 : le noyau */
int ctxn[6];                       /* le contexte du noyau pendant qu'un programme tourne */
int sortie, sortie_n;              /* « Quitter Irchystem » : images qui restent avant l'arrêt forcé */
int lents;                         /* tours de plus de 100 ms (pour les essais) */

#ifdef IM1
void changer(int *de, int *vers);
asm(".include \"changer.s\"");
asm(".include \"police.s\"");

void uart(int c) {
    while (!(UART_STATUS & 2)) ;
    UART_DATA = c;
}
void uart_txt(char *s) { while (*s) uart(*s++); }
void uart_nb(unsigned n) {
    if (n >= 10) uart_nb(n / 10);
    uart('0' + n % 10);
}
int temps(void) { return TIMER_MS; }
#else
void changer(int *de, int *vers) { (void)de; (void)vers; }   /* sur le Mac : pas de tâches */
#endif

int mien(int f) { return f >= 0 && f < NFEN && fens[f].prise && fens[f].place == courante; }

/* ---- les fonctions de la table (§6) ---- */
int n_version(void) { return 0x0701; }   /* étape 7 (rapport 07 §2) */

int n_fenetre(char *t, int l, int h) {
    int f;
    if (courante < 0) return -1;
    f = nouvelle(courante, t, l, h);
    if (f >= 0) activer(f);
    return f;
}

void n_fermer_fenetre(int f) { if (mien(f)) ferme(f); }

void n_titre(int f, char *s) {
    if (!mien(f)) return;
    copie_titre(fens + f, s);
    abime_barre(fens + f);
}

void n_placer(int f, int x, int y) { if (mien(f)) deplace(f, x, y); }

int n_evenement(int f, struct evt *e) {
    int p, k;
    p = courante;
    if (f >= 0 && !mien(f)) {      /* pas (ou plus) à lui : qu'il s'arrête */
        e->type = FERMER; e->f = f;
        return FERMER;
    }
    while ((k = cherche(p, f)) < 0) {
        etat[p] = ATTEND;
        attend_f[p] = f;
        changer(ctx[p], ctxn);     /* le noyau reprend ; on revient ici au tour suivant */
    }
    *e = fens[k].ev[0];
    retire(fens + k, 0);
    return e->type;
}

void n_images(int f, int oui) { if (mien(f)) fens[f].images = oui; }
void n_montrer(int f) { if (mien(f)) abime_zone(fens + f); }

struct surface *zone(int f) {      /* cible = la zone utile de f, ou 0 */
    if (!mien(f)) return 0;
    gcible(&fens[f].s);
    return &fens[f].s;
}

void n_effacer(int f, int c) { if (zone(f)) gefface(c); }
void n_rect(int f, int x, int y, int l, int h, int c) { if (zone(f)) grect(x, y, l, h, c); }
void n_ligne(int f, int x0, int y0, int x1, int y1, int c) { if (zone(f)) gligne(x0, y0, x1, y1, c); }
void n_texte(int f, int x, int y, char *s, int encre, int papier) { if (zone(f)) gtexte(x, y, s, encre, papier); }

void n_copie(int f, int sx, int sy, int l, int h, int x, int y) {
    struct surface *s;
    if (!(s = zone(f))) return;
    gsource(s);
    gblit(0, sx, sy, l, h, x, y);
}

void n_cible(int f) {
    if (!zone(f)) return;
    glibrecmd = 1;                 /* le programme va envoyer ses commandes : on ne suppose plus rien */
    ginvalide();
}

void n_place(int n) {
    if (n > 1024) n = 1024;
#ifdef IM1
    while (GFX_FREE < n) ;
#endif
    glibre = 0;
    glibrecmd = 1;
}

int n_ms(void) { return temps(); }
int n_lancer(char *nom) { return lancer(nom); }

/* La place p s'arrête : ses fenêtres se ferment, ses banques sont rendues (rien à faire : elles
   resservent au prochain programme de la place). */
void finit(int p) {
    int f;
    for (f = 0; f < NFEN; f++) if (fens[f].prise && fens[f].place == p) ferme(f);
    etat[p] = LIBRE;
}

void n_quitter(int code) {
    int p;
    p = courante;
    if (p < 0) return;
    finit(p);
    changer(ctx[p], ctxn);         /* ne revient jamais : la place est libre */
}

int n_banque(int n) { return n < 0 || n > 13 || courante < 0 ? -1 : 66 + 16 * courante + n; }
int n_ecran_large(void) { return ECRAN_L; }
int n_ecran_haut(void) { return ECRAN_H; }
int n_carte(void) { return gcarte; }

void n_sommets(int f, int vx, int vy, int focale) { if (zone(f)) gvue(vx, vy, focale); }
void n_matrice(int *m, int *t) { gmatrice(m, t); }
void n_sommet(int i, int x, int y, int z, int c) { gsommet(i, x, y, z, c); }
void n_lignes(int i0, int i1, int i2) { glignes(i0, i1, i2); }

/* ---- rapport 06 : l'heure (TIMER_MS, 16 bits, relu au moins une fois par image) ---- */
int hh, hm, hs;
unsigned hms, hder;

void seconde(void) {
    if (++hs < 60) return;
    hs = 0;
    if (++hm < 60) return;
    hm = 0;
    if (++hh == 24) hh = 0;
}

void maj_heure(void) {
    unsigned t, d;
    t = temps();
    d = t - hder;
    hder = t;
    while (d >= 1000) { d -= 1000; seconde(); }
    hms += d;
    if (hms >= 1000) { hms -= 1000; seconde(); }
}

void n_heure(int *h, int *m, int *s) {
    maj_heure();
    *h = hh; *m = hm; *s = hs;
}

void n_regler_heure(int h, int m, int s) {
    if (h < 0 || h > 23 || m < 0 || m > 59 || s < 0 || s > 59) return;
    hh = h; hm = m; hs = s;
    hms = 0;
    hder = temps();
}

/* ---- rapport 06 : les quatre bureaux ---- */
int n_bureau(void) { return baff; }

void lache_cachees(void) {         /* ce qu'on glissait ou tenait n'est plus visible : on le lâche */
    if (prise_f >= 0 && !vue(fens + prise_f)) prise_f = -1;
    if (glisse_f >= 0 && !vue(fens + glisse_f)) glisse_f = -1;
    if (menu_ouvert && mfen >= 0 && !vue(fens + mfen)) menu_ferme();   /* le menu d'une fenêtre qui n'est plus là */
}

void n_aller_bureau(int n) {
    if (n < 0 || n > 3 || n == baff) return;
    menu_ferme();
    baff = n;
    abime(0, 0, ECRAN_L, ECRAN_H);
    lache_cachees();
    activer(devant_vue());         /* la plus en avant de celles qu'on voit (§1 bis) */
}

int n_fenetres(int *t, int max) {
    int i, k;
    struct fen *w;
    k = 0;
    for (i = 0; i < nordre && k < max; i++) {
        w = fens + ordre[i];
        t[0] = ordre[i]; t[1] = w->x; t[2] = w->y; t[3] = w->W; t[4] = w->H; t[5] = w->bur;
        t += 6;
        k++;
    }
    return k;
}

void n_envoyer(int f, int n) {
    struct fen *w;
    if (f < 0 || f >= NFEN || !fens[f].prise || n < -1 || n > 3) return;
    w = fens + f;
    if (w->bur == n) return;
    abime_cadre(w);                /* là où elle était, si on la voyait */
    w->bur = n;
    abime_cadre(w);                /* là où elle est, si on la voit */
    lache_cachees();
    if (active == f && !vue(w)) activer(devant_vue());   /* elle part : la plus en avant de celles qu'on voit */
}

/* ---- rapport 07 §2 : touches et boutons tenus ---- */
int n_tenue(int code) {            /* code = 0x100 + code HID (0 à 0x7F) : le bit de TOUCHES (rapport 01) */
    int c;
    c = code - 0x100;
    if (c < 0 || c > 0x7F || active < 0 || !mien(active)) return 0;
    return TOUCHES[c >> 4] >> (c & 15) & 1;
}

int n_souris(int f, int *x, int *y) {
    struct fen *w;
    if (!mien(f)) return 0;
    w = fens + f;
    *x = px - w->x - BORD;
    *y = py - w->y - BARRE;
    if (f != active || glisse_f >= 0 || menu_ouvert) return 0;   /* pendant qu'on glisse un cadre ou que le menu est ouvert : rien */
    return sb & 7;                 /* les boutons relevés à cette image */
}

void file_pleine(int p) {          /* une fois par file pleine (§8) */
#ifdef IM1
    uart_txt("Irchystem : file pleine (");
    uart_txt(p >= 0 ? nomp[p] : "?");
    uart_txt(")\n");
#endif
}

/* ---- les menus ---- */
int meme_nom(char *a, char *b) {   /* deux noms de fichier égaux, majuscules et minuscules confondues */
    int c, d;
    do {
        c = *a++ & 255;
        d = *b++ & 255;
        if (c >= 'a' && c <= 'z') c -= 32;
        if (d >= 'a' && d <= 'z') d -= 32;
        if (c != d) return 0;
    } while (c);
    return 1;
}

/* Les lignes du menu du fond, refaites à chaque ouverture (§7 bis, v0.7) : celles de DEMARRE.TXT, puis les autres
   .IRX de la carte dans l'ordre de dossier(), sous leur nom de fichier sans .IRX (16 lignes de programme au plus),
   puis « Quitter Irchystem ». dossier() lit la carte lui-même (SPI) : le flux de lecture du moniteur n'est pas touché. */
void menu_fond(void) {
    char t[14];
    int n, i, k, ta;
    mnb = ndem;
    for (n = 0; mnb < NMENU - 1 && n_dossier(n, t, &ta); n++) {
        for (k = 0; t[k]; k++) ;
        if (k < 5 || !meme_nom(t + k - 4, ".IRX")) continue;
        for (i = 0; i < ndem && !meme_nom(mfic[i], t); i++) ;
        if (i < ndem) continue;    /* déjà dans DEMARRE.TXT */
        copie_nom(mfic[mnb], t, NOMFIC);
        copie_nom(mnom[mnb], t, k - 4);
        mnb++;
    }
    for (i = 0; i < mnb; i++) mtextes[i] = mnom[i];
    mtextes[mnb++] = "Quitter Irchystem";
}

void menu_choisit(int i) {
    int f;
    if (mfen >= 0) {               /* le menu de la fenêtre mfen (v0.7) */
        if (i == 0) arriere(mfen);
        else poste(mfen, FERMER, 0, 0, 0, 0, 0);
        return;
    }
    if (i < mnb - 1) {
        if (lancer(mfic[i]) < 0) {
#ifdef IM1
            uart_txt("Irchystem : impossible de lancer ");
            uart_txt(mfic[i]);
            uart('\n');
#endif
        }
        return;
    }
    if (!sortie) {                 /* « Quitter Irchystem » : FERMER à toutes les fenêtres, 60 images pour finir (§9) */
        sortie = 1;
        sortie_n = 59;             /* cette image-ci, puis 59 : 60 images (§9) */
        for (f = 0; f < NFEN; f++) poste(f, FERMER, 0, 0, 0, 0, 0);
    }
}

/* ---- les tâches : un tour à chacune de celles qui ont de quoi faire ---- */
void tours(void) {
    int p, t;
    for (p = 0; p < NPLACE; p++) {
        if (etat[p] == LIBRE || (etat[p] == ATTEND && cherche(p, attend_f[p]) < 0)) continue;
        courante = p;
        etat[p] = PRET;
        t = temps();
        pause_ms = 0;
        changer(ctxn, ctx[p]);
        t = temps() - t - pause_ms;
        courante = -1;
        if (glibrecmd) {           /* il a parlé à la carte lui-même */
            glibrecmd = 0;
            glibre = 0;
            ginvalide();
        }
#ifdef IM1
        lire_entrees();            /* §8 v0.5 : la souris est relue chaque fois qu'un programme rend la main */
#endif
        if (t > 100) {
            lents++;
#ifdef IM1
            uart_txt("Irchystem : ");
            uart_txt(nomp[p]);
            uart_txt(" a garde la main ");
            uart_nb(t);
            uart_txt(" ms\n");
#endif
        }
    }
}

int vivants(void) {
    int p, n;
    n = 0;
    for (p = 0; p < NPLACE; p++) if (etat[p] != LIBRE) n++;
    return n;
}

/* Une image : entrées, IMAGE, tours, composition. */
void une_image(void) {
    int f;
#ifdef IM1
    lire_entrees();
#endif
    maj_heure();
    for (f = 0; f < NFEN; f++) if (fens[f].prise && fens[f].images) poste(f, IMAGE, 0, 0, 0, 0, 0);
    tours();
    compose();
}

#ifdef IM1
int main(void) {
    int v, p;
    if (!gdebut()) {
        puts("Irchystem : pas de carte graphique (ou elle ne repond pas)\n");
        return 1;
    }
    entrees_debut();
    hder = temps();
    px = ECRAN_L / 2; py = ECRAN_H / 2;
    abime(0, 0, ECRAN_L, ECRAN_H);
    demarre();
    while (!sortie || (vivants() && sortie_n-- > 0)) {
        v = GFX_VFRAME;
        une_image();
        while (GFX_VFRAME == v) ;  /* l'image suivante (tout de suite si ce tour en a duré plus d'une) */
    }
    for (p = 0; p < NPLACE; p++) if (etat[p] != LIBRE) finit(p);
    gfin();
    return 0;
}
#endif
