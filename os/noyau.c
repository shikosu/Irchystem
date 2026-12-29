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
int courante = -1;                 /* place du programme qui tourne ; -1 : le noyau (avant les #include : fat.c s'en sert) */
int film = -1, film_m;             /* place du lecteur de vidéo (-1 : aucun) et ralenti des autres, 0 à 3 (rapport 26 §4.3) */
unsigned film_h, film_l;           /* premier cluster du fichier qu'il lit : ni effacé ni remplacé (fat.c) */
int sortie;                        /* étape 2 de l'arrêt (rapport 11 §3) : 1 « Éteindre », 2 « Quitter Irchystem » ; 0 sinon (fat.c s'en sert) */
#include "gpu.c"
#include "fenetres.c"
#include "entrees.c"
#include "lancer.c"
#include "sd.c"
#include "fat.c"                   /* fonctions 49 à 56 (rapport 08 §2.1) : lot 1B puis 4A */
#include "outil.c"

int ctxn[6];                       /* le contexte du noyau pendant qu'un programme tourne */
int sortie_n;                      /* étape 2 : images qui restent avant l'arrêt forcé */
int voulu;                         /* l'arrêt demandé, étape 1 : 1 « Éteindre », 2 « Quitter Irchystem » ; 0 : aucun */
int retenu;                        /* un bit par place : « j'ai un travail pas enregistré » (arret(2)) */
int attendu = -1, rappel;          /* étape 1 : la place dont on attend la réponse ; 1 : FERMER est à lui envoyer */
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
int n_version(void) { return 0x0F04; }   /* repetition() (rapport 05 §6) */

int n_fenetre(char *t, int l, int h) {
    int f;
    if (courante < 0) return -1;
    f = nouvelle(courante, t, l, h);
    if (f >= 0) activer(f);
    return f;
}

int nb_fenetres(int p);            /* plus bas */
void n_fermer_fenetre(int f) {
    if (!mien(f)) return;
    ferme(f);
    if (!nb_fenetres(courante)) retenu &= ~(1 << courante);    /* sans fenêtre, il ne peut plus rien demander : l'arrêt ne l'attend plus (rapport 11) */
}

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
    sort_evt(fens + k, e);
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

/* n images cachées, de la taille de la zone utile, sous celle-ci dans la même surface (rapport 09 §9) : la k-ième commence
   à la ligne haut * (k + 1) ; copie() la montre. adr reçoit l'adresse de la surface (bits 21-16, puis 15-0) : le programme
   y écrit ses pixels par GWIN_BANK. La zone utile redevient blanche. Rend 0 si la place manque : il n'y a alors aucune
   image cachée. Tout est rendu avec la fenêtre (grend : la surface entière). */
int n_cacher(int f, int n, unsigned *adr) {
    struct fen *w;
    int r;
    if (!mien(f)) return 0;
    w = fens + f;
    if (n < 0 || n >= 32767 / w->h) return 0;
    grend(&w->s);
    r = w->h * (n + 1);
    r = mulhu(w->s.large, r) < 64 && gsurface(&w->s, w->w, r);     /* 64 x 65 536 mots : toute la carte ; au-delà, gblocs() déborderait */
    if (!r) gsurface(&w->s, w->w, w->h);           /* elle tient : on vient de la rendre */
    zone(f);
    grect(0, 0, w->s.large, w->h, 0xFFFF);
    abime_zone(w);
    adr[0] = w->s.h;
    adr[1] = w->s.l;
    return r;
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

/* L'enfant attaché q continue seul : sa sortie est jetée, son entrée est finie, sa place se libère à sa fin (§2.2).
   S'il est déjà fini, sa place se libère tout de suite. */
void detache(int q) {
    parent[q] = -1;
    if (etat[q] == FINI) etat[q] = LIBRE;
    else {
        ocnt[q] = 0;
        ifin[q] = 1;
    }
}

/* La place p s'arrête avec ce code : ses fenêtres se ferment, ses enfants sont détachés, ses banques sont rendues (rien à
   faire : elles resservent au prochain programme de la place). Attachée, elle reste prise (FINI) jusqu'à ce que son parent
   ait lu sa sortie et appelé fin_enfant() (§2.2). Un fichier qu'elle écrivait encore est abandonné (fa_fin, lot 4A). */
void finit(int p, int code) {
    int f, q;
    fa_fin(p);                     /* un fichier en cours d'écriture, pas fermé : abandonné (fat.c, T22) */
    retenu &= ~(1 << p);           /* sa marque part avec lui (rapport 11 §2) */
    if (attendu == p) attendu = -1;
    if (film == p) {
        film = -1;
#ifdef IM1
        AUD_CTRL = AUD_CTRL & 0x70 | 0x80;     /* arrêté de force, il n'a pas pu le faire : ampli éteint, file vidée, volume gardé (rapport 37 §3) */
#endif
    }
    for (f = 0; f < NFEN; f++) if (fens[f].prise && fens[f].place == p) ferme(f);
    for (q = 0; q < NPLACE; q++) if (q != p && etat[q] != LIBRE && parent[q] == p) detache(q);
    if (etat[p] != LIBRE && parent[p] >= 0) {
        etat[p] = FINI;
        code_fin[p] = code;
    } else etat[p] = LIBRE;
}

void n_quitter(int code) {
    int p;
    p = courante;
    if (p < 0) return;
    finit(p, code);
    changer(ctx[p], ctxn);         /* ne revient jamais : la place est libre */
}

/* ---- rapport 08 §2 : programmes, arguments, sorties et entrées (fonctions 36 à 48) ---- */
void maj_heure(void);             /* plus bas */
int dj, dh, dm, ds;                /* depuis le départ du noyau (rapport 08 §2.1, n° 42) : jours, heures, minutes, secondes */
unsigned dms;
int n_lancer_avec(char *nom, char *ligne, int lien) { return lancer_arg(nom, ligne, lien); }

int n_lire_arguments(char *d, int max) {
    char a[NARGS + 1];
    int n;
    if (max < 1) return 0;
    n = 0;
    if (courante >= 0) {
        bk_lit(B_ARGS, 128 * courante, a, NARGS + 1);
        while (n < max - 1 && n < NARGS && a[n]) { d[n] = a[n]; n++; }
    }
    d[n] = 0;
    return n;
}

int n_ma_place(void) { return courante; }

int nb_fenetres(int p) {
    int f, n;
    n = 0;
    for (f = 0; f < NFEN; f++) if (fens[f].prise && fens[f].place == p) n++;
    return n;
}

int n_info_place(int p, char *nom, int *t) {
    if (p < 0 || p >= NPLACE) return -1;
    if (etat[p] == LIBRE) return 0;
    copie_nom(nom, nomp[p], NOMFIC);
    t[0] = nb_fenetres(p);
    t[1] = cpus[p];
    t[2] = mots[p];
    t[3] = parent[p];
    t[4] = etat[p] - PRET;         /* 0 prêt, 1 attend un événement, 2 attend de pouvoir écrire, 3 attend son entrée, 4 fini */
    return 1;
}

/* Fonction 66 (rapport 36 §5, version 0x0F02) : le temps de processeur de la place p depuis son lancement, en ms sur 32 bits
   (t[0] : mot fort, t[1] : mot faible), comme info_place() mais plus fin. Rend comme info_place(). */
int n_temps_place(int p, unsigned *t) {
    if (p < 0 || p >= NPLACE) return -1;
    if (etat[p] == LIBRE) return 0;
    t[0] = mulhu(cpus[p], 1000);
    t[1] = cpus[p] * 1000 + cpum[p];
    if (t[1] < cpum[p]) t[0]++;
    return 1;
}

int n_terminer(int p, int force) {
    int f, n;
    if (p < 0 || p >= NPLACE || etat[p] == LIBRE) return -1;
    if (p == courante) return -2;
    if (etat[p] == FINI) return 0; /* déjà fini : son parent n'a qu'à lire son code */
    n = 0;
    if (!force)
        for (f = 0; f < NFEN; f++)
            if (fens[f].prise && fens[f].place == p) { poste(f, FERMER, 0, 0, 0, 0, 0); n++; }
    if (!n) finit(p, -1);
    return 0;
}

/* La pile du noyau (celle de main, tours et compose ; les fonctions n_... tournent sur celle des programmes) : main la
   peint d'un motif de __end jusqu'à 64 mots sous sa propre pile ; on compte les mots qui l'ont encore, depuis le bas. */
enum { MOTIF = 0x5AA5 };
unsigned *pile_haut;               /* la fin de ce qui a été peint */
#ifdef IM1
extern unsigned _end[];            /* __end : fin des variables du noyau */
void peint_pile(unsigned *haut, int marge) {
    unsigned *q;
    haut -= marge;
    pile_haut = haut;
    for (q = _end; q < haut; q++) *q = MOTIF;
}
int pile_libre(void) {
    unsigned *q;
    for (q = _end; q < pile_haut && *q == MOTIF; q++) ;
    return q - _end;
}
#else
int pile_libre(void) { return 0; }
#endif

int n_memoire_libre(int *t, int max) {
    int v[5], i, n, f;
    n = 0;
    for (i = 0; i < NPLACE; i++) n += etat[i] == LIBRE;
    v[0] = n;
    n = 0;
    for (f = 0; f < NFEN; f++) n += fens[f].prise == 0;
    v[1] = n;
    glibres(v + 2, v + 3);
    v[4] = pile_libre();
    for (i = 0; i < 5 && i < max; i++) t[i] = v[i];
    return i;
}

void n_depuis_depart(int *t) {
    maj_heure();
    t[0] = dj; t[1] = dh; t[2] = dm; t[3] = ds;
}

int enfant(int p) {                /* p est un enfant attaché de l'appelant */
    return courante >= 0 && p >= 0 && p < NPLACE && etat[p] != LIBRE && parent[p] == courante;
}

int n_vers_parent(char *s, int n) {
    int p, a;
    p = courante;
    if (n <= 0) return 0;
    if (p < 0 || parent[p] < 0) return n;          /* pas attaché : jeté */
    for (a = 0; a < n; ) {
        if (parent[p] < 0) return n;               /* détaché pendant l'attente : le reste est jeté */
        a += an_met(B_SORTIE, TSORTIE, p, orp + p, ocnt + p, s + a, n - a);
        if (a < n) {               /* sortie pleine : on attend que le parent lise */
            etat[p] = ATT_ECR;
            changer(ctx[p], ctxn);
        }
    }
    return n;
}

int n_lire_enfant(int p, char *d, int max) {
    if (!enfant(p)) return -1;
    return an_prend(B_SORTIE, TSORTIE, p, orp + p, ocnt + p, d, max);
}

int n_vers_enfant(int p, char *s, int n) {
    if (!enfant(p)) return -1;
    if (n < 0) {                   /* fin de l'entrée */
        ifin[p] = 1;
        return 0;
    }
    if (ifin[p] || etat[p] == FINI) return n;      /* plus personne ne lira : accepté et jeté */
    return an_met(B_ENTREE, TENTREE, p, irp + p, icnt + p, s, n);
}

int n_lire_parent(char *d, int max) {
    int p;
    p = courante;
    if (p < 0 || parent[p] < 0 || max <= 0) return 0;
    while (!icnt[p] && !ifin[p]) {
        etat[p] = ATT_ENT;
        changer(ctx[p], ctxn);
    }
    return an_prend(B_ENTREE, TENTREE, p, irp + p, icnt + p, d, max);
}

/* Fonctions 67 et 68 (rapport 38 §7, version 0x0F03). */
int n_entree_prete(void) {         /* ce que lire_parent() rendrait tout de suite : le nombre de caractères ; 0 : il attendrait ; -1 : la fin */
    int p;
    p = courante;
    if (p < 0 || parent[p] < 0) return -1;
    return icnt[p] ? icnt[p] : -(ifin[p] != 0);
}

int n_passer_devant(int f) {       /* ma fenêtre passe devant et prend le clavier, comme par un clic sur son cadre ; 0 : pas à moi, ou sur un autre bureau */
    if (!mien(f) || !vue(fens + f)) return 0;
    activer(f);
    devant(f);
    return 1;
}

int n_repetition(int f, int oui) {  /* fonction 69, version 0x0F04 : une touche tenue se répète, ou non, dans ma fenêtre f */
    if (!mien(f)) return 0;
    rept[f] = oui != 0;
    return 1;
}

int n_fin_enfant(int p, int *code) {
    if (!enfant(p)) return -1;
    if (etat[p] != FINI || ocnt[p]) return 0;
    *code = code_fin[p];
    etat[p] = LIBRE;
    parent[p] = -1;
    return 1;
}

void n_detacher(int p) { if (enfant(p)) detache(p); }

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

void seconde_dep(void) {
    if (++ds < 60) return;
    ds = 0;
    if (++dm < 60) return;
    dm = 0;
    if (++dh < 24) return;
    dh = 0;
    dj++;
}

void maj_heure(void) {
    unsigned t, d;
    t = temps();
    d = t - hder;
    hder = t;
    while (d >= 1000) { d -= 1000; seconde(); seconde_dep(); }
    hms += d;
    dms += d;
    if (hms >= 1000) { hms -= 1000; seconde(); }
    if (dms >= 1000) { dms -= 1000; seconde_dep(); }
}

void n_heure(int *h, int *m, int *s) {
    maj_heure();
    *h = hh; *m = hm; *s = hs;
}

void n_regler_heure(int h, int m, int s) {
    if (h < 0 || h > 23 || m < 0 || m > 59 || s < 0 || s > 59) return;
    maj_heure();                   /* le temps depuis le départ ne doit rien perdre */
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
    if (etire) glisse_f = -1;      /* même celle qui est sur tous les bureaux (rapport 30 §2) */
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
    int c, p;
    c = code - 0x100;
    p = courante;                  /* rapport 08 §3.8 : un programme attaché voit les touches de la fenêtre de son parent */
    if (c < 0 || c > 0x7F || active < 0) return 0;
    if (!mien(active) && !(p >= 0 && parent[p] >= 0 && fens[active].prise && fens[active].place == parent[p])) return 0;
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

/* ---- rapport 11 : l'arrêt, le même pour « Éteindre », eteindre et « Quitter Irchystem » ---- */
int demande(int q) {               /* q : 1 éteindre, 2 quitter ; redemander renvoie FERMER au programme attendu, la dernière demande compte */
    if (sortie) return -9;
    voulu = q;
    rappel = 1;
    return 0;
}

int n_arret(int quoi) {
    if (quoi == 1) return demande(1);
    if (quoi == 2) {               /* sans fenêtre, il ne peut rien demander à personne : pas de marque */
        if (nb_fenetres(courante)) retenu |= 1 << courante;
    }
    else if (quoi == 3) retenu &= ~(1 << courante);
    else {
        if (quoi || !voulu || sortie && !retenu) return -10;
        voulu = sortie = 0;        /* à l'étape 2 aussi, si un programme marqué la retient */
        attendu = -1;
    }
    return 0;
}

/* Une fois par image, avant les tours. Étape 1 : les programmes marqués, un par un, sans limite de temps ; celui qu'on attend
   passe devant, sur son bureau, et reçoit FERMER une fois (et une de plus à chaque nouvelle demande). Plus de marque : étape 2, FERMER à toutes les fenêtres et 60 images pour finir (rapport 05 §9). */
void arret_avance(void) {
    int f, i;
    if (!voulu || sortie) return;
    if (!retenu) {
        sortie = voulu;
        sortie_n = 59;             /* cette image-ci, puis 59 : 60 images */
        for (f = 0; f < NFEN; f++) poste(f, FERMER, 0, 0, 0, 0, 0);
        return;
    }
    if (attendu < 0 || !(retenu >> attendu & 1)) {
        for (attendu = 0; !(retenu >> attendu & 1); attendu++) ;
        rappel = 1;
    }
    if (!rappel) return;
    rappel = 0;
    for (i = nordre - 1; i >= 0 && fens[ordre[i]].place != attendu; i--) ;
    if (i < 0) return;             /* (un programme marqué a toujours une fenêtre) */
    f = ordre[i];                  /* la plus en avant des siennes */
    menu_ferme();
    n_aller_bureau(fens[f].bur);   /* (-1, sur tous les bureaux : on reste où l'on est) */
    devant(f);
    activer(f);
    poste(f, FERMER, 0, 0, 0, 0, 0);
}

/* ---- rapport 30 : presse-papiers, fenêtres que l'on étire, réglages (fonctions 62 à 65) ---- */
enum { B_PRESSE = 47, PRESSE = 8192 };         /* un caractère par mot ; la SDRAM ne se lit que d'après npresse */
int npresse;

int n_presse(int op, int pos, int *d, int n) {
    char c[32];
    int a, i, k;
    if (op < 0 || op > 3 || pos < 0 || n < 0) return -10;
    if (op == 1) npresse = 0;
    if (op < 2) return npresse;
    k = op == 2 ? PRESSE - npresse : npresse - pos;
    if (k < 0) k = 0;
    if (n > k) n = k;
    if (op == 3) {
        bk_lit(B_PRESSE, pos, (char *)d, n);   /* d est dans la banque de données du programme (BANK0) */
        return n;
    }
    for (a = 0; a < n; a += k) {   /* d peut être dans sa banque de code, que bk_ecrit() cache : par petits morceaux */
        k = n - a;
        if (k > 32) k = 32;
        for (i = 0; i < k; i++) c[i] = d[a + i] & 255;
        bk_ecrit(B_PRESSE, npresse, c, k);
        npresse += k;
    }
    return n;
}

void n_etirable(int f, int l, int h) {
    if (!mien(f)) return;
    if (etire && glisse_f == f) glisse_f = -1;
    lmin[f] = l < 0 ? 0 : l > LMAX ? LMAX : l;
    hmin[f] = h < 1 ? 1 : h > HMAX ? HMAX : h;
}

int n_redimensionner(int f, int l, int h) {
    struct fen *w;
    if (!mien(f)) return 0;
    if (etire && glisse_f == f) glisse_f = -1;
    w = fens + f;
    if (!taille_ok(l, h) || !grefait(&w->s, l, h)) return 0;
    abime_cadre(w);
    taille(w, l, h);
    borne(w);                      /* un cadre qui sortait à gauche, rétréci, ne disparaît pas */
    abime_cadre(w);
    return 1;
}

int n_reglage(int op, int v) {
    if (op == 0) return cfond;
    if (op == 1) return vsouris;
    if (op == 16) {
        cfond = v;
        abime(0, 0, ECRAN_L, ECRAN_H);
    } else if (op == 17 && v >= 4 && v <= 64) vsouris = v;
    else return -10;
    return 0;
}

/* Le nombre écrit de t à fin, en base b ; -1 : ce n'en est pas un (ou il est trop grand). */
int nombre(int *t, int *fin, int b) {
    int v, c;
    if (t >= fin) return -1;
    for (v = 0; t < fin; t++) {
        c = *t - '0';
        if (c > 9) c = c < 17 ? 16 : c - 7;    /* 'A' - '0' = 17 */
        if (c < 0 || c >= b || v > 999) return -1;
        v = v * b + c;
    }
    return v;
}

int *apres(int *t, char *nom) {    /* ce qui suit nom au début de t, ou 0 */
    while (*nom) if (*t++ != *nom++) return 0;
    return t;
}

/* REGLAGES.TXT (rapport 30 §3) : une ligne « nom=valeur » par réglage, lue dans tdem avant tout le reste ; une ligne inconnue ou
   fausse est sautée. */
enum { REGMAX = 1024 };
void reglages(void) {
    int n, r, v, b, *t, *q, *a, *fin;
    n = lit_texte("REGLAGES.TXT", REGMAX + 1);   /* un de plus : une ligne coupée se reconnaît, et ne compte pas */
    for (t = tdem; t < tdem + n; t = q + 1) {
        for (q = t; q < tdem + n && *q != '\n'; q++) if (*q >= 'a' && *q <= 'z') *q -= 32;
        if (q > tdem + REGMAX) break;
        fin = q;
        if (fin > t && fin[-1] == '\r') fin--;
        if ((a = apres(t, "FOND="))) {
            if (fin - a != 6) continue;
            r = nombre(a, a + 2, 16);
            v = nombre(a + 2, a + 4, 16);
            b = nombre(a + 4, fin, 16);
            if (r >= 0 && v >= 0 && b >= 0) n_reglage(16, (r & 0xF8) << 8 | (v & 0xFC) << 3 | b >> 3);     /* rvb() */
        } else if ((a = apres(t, "SOURIS="))) n_reglage(17, nombre(a, fin, 10));     /* -1 y est refusé, comme par n_regler_heure() */
        else if ((a = apres(t, "HEURE=")) && fin - a == 5 && a[2] == ':') n_regler_heure(nombre(a, a + 2, 10), nombre(a + 3, fin, 10), 0);
    }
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

/* Le menu du fond (§7 bis ; rapport 33) : une page de la racine, ou d'un dossier de la racine. Ce que désigne une ligne : un fichier ;
   « >JEUX », un dossier ; « > », la racine ; « < », la page suivante (aucun nom de fichier n'a ces deux signes). */
char mdos[14] = "/";               /* le dossier de la page : « / » ou « /JEUX » */
int mdeb;                          /* le rang, dans tout le menu, de sa première ligne */
int mvu;                           /* les lignes rencontrées en la remplissant */
int msuite;                        /* le rang où commence la page suivante (0 : la première) */

void menu_pose(char *nom, char *fic) {         /* la ligne mnb : son nom, et ce qu'elle désigne */
    copie_nom(mtextes[mnb] = menu_nom(mnb), nom, NOMMENU);
    copie_nom(menu_fic(mnb++), fic, NOMDEM);
}

/* Une ligne de plus, un fichier ou un dossier (dos = 1). Celles des pages d'avant ne font que compter ; la première qui n'a plus de
   place met msuite (15 lignes par page dès qu'il y en a plus de 16 en tout). */
void menu_ajoute(char *nom, char *fic, int dos) {
    int k;
    k = mvu++ - mdeb;
    if (k < 0) return;
    if (k == (mdeb ? 15 : 16)) {
        msuite = mdeb + 15;
        if (!mdeb) mnb--;          /* la 16e ligne ira sur la page suivante */
        return;
    }
    if (dos) mdossiers |= 1 << mnb;
    menu_pose(nom, fic);
}

void menu_parcourt(mot16 ch, mot16 cl) {       /* le parcours d'un dossier commence, par ls_entree() */
    pa_debut(ch, cl);
    ls_bout = 0;
    ls_n = -1;                     /* le curseur de lister() ne vaut plus */
}

int irx_suivant(char *t) {         /* le .IRX suivant du dossier parcouru, dans t ; rend la longueur de son nom sans .IRX, ou 0 */
    int k, u[3];
    while (ls_entree(t, u) > 0) {
        for (k = 0; t[k]; k++) ;
        if (k > 4 && !(u[2] & 0x10) && meme_nom(t + k - 4, ".IRX")) return k - 4;
    }
    return 0;
}

int dans_demarre(char *t) {        /* 1 : le fichier t est déjà dans DEMARRE.TXT */
    char f[NOMDEM + 1];
    int i;
    for (i = 0; i < ndem; i++) {
        bk_lit(B_ARGS, DEM + NMENU * (NOMMENU + 1) + (NOMDEM + 1) * i, f, NOMDEM + 1);
        if (meme_nom(f, t)) return 1;
    }
    return 0;
}

/* Les lignes de la page du dossier dos ("" : la racine) qui commence au rang deb, refaites à chaque fois, puis montrées en (mx, my). La racine : les
   lignes de DEMARRE.TXT, puis les autres .IRX dans l'ordre de la carte, sous leur nom de fichier sans .IRX, puis les dossiers qui ont
   au moins un .IRX, sauf BIN (ses programmes écrivent dans un Terminal) ; enfin « Quitter Irchystem » et « Éteindre » (rapport 11 §4).
   Un dossier : « < NOM », puis ses .IRX. 16 lignes au plus ; s'il y en a d'autres, la 16e est « Suite... ». */
void menu_fond(char *dos, int deb) {
    char t[NOMFIC + 3], f[NOMFIC + 1];
    int i, k, e, d, u[3];
    copie_nom(mdos + 1, dos, NOMFIC);
    mdeb = deb;
    mnb = mvu = mdossiers = msuite = 0;
    while ((e = fa_dossier(mdos, 0)) && mdos[1] + mdeb) mdos[1] = mdeb = 0;    /* il ne se lit plus : la première page de la racine */
    d = mdos[1] != 0;              /* 1 : pas la racine */
    if (d) {
        t[0] = '<';
        t[1] = ' ';
        copie_nom(t + 2, mdos + 1, NOMFIC);
        menu_pose(t, ">");
    } else {
        bk_lit(B_ARGS, DEM, menu_nom(0), LDEM);
        for (i = 0; i < ndem; i++) menu_ajoute(menu_nom(i), menu_fic(i), 0);    /* (chacune à sa place, ou plus haut) */
    }
    if (!e) {
        menu_parcourt(rs_h, rs_l);
        while (!msuite && (k = irx_suivant(t))) {
            if (!d && dans_demarre(t)) continue;
            copie_nom(f, t, k);
            menu_ajoute(f, t, 0);
        }
        if (!d) {
            menu_parcourt(rs_h, rs_l);
            t[0] = '>';
            while (!msuite && ls_entree(t + 1, u) > 0) {
                if (!(u[2] & 0x10) || meme_nom(t + 1, "BIN")) continue;
                ls_garde();        /* on y cherche un .IRX, puis on reprend la racine */
                i = ls_bout;
                menu_parcourt(fp_h, fp_l);
                k = irx_suivant(f);
                ls_reprend();
                ls_bout = i;
                if (k) menu_ajoute(t + 1, t, 1);
            }
        }
    }
    if (mdeb + msuite) {
        mdossiers &= ~(1 << mnb);
        menu_pose("Suite...", "<");
    }
    if (!d) {
        mtextes[mnb] = "Quitter Irchystem";
        mtextes[mnb + 1] = "\xC9teindre";
        mnb += 2;
    }
    menu_montre();
}

void menu_choisit(int i) {
    char c[NOMDEM + 15], *f;
    f = menu_fic(i);
    if (mfen >= 0) {               /* le menu de la fenêtre mfen (v0.7) */
        if (i == 0) arriere(mfen);
        else poste(mfen, FERMER, 0, 0, 0, 0, 0);
    } else if (!mdos[1] && i >= mnb - 2) demande(mnb - i);     /* la dernière ligne : 1, éteindre ; celle d'avant : 2, quitter */
    else if (*f == '<') menu_fond(mdos + 1, msuite);           /* une autre page, au même coin : elle reste ouverte */
    else if (*f == '>') menu_fond(f + 1, 0);
    else {
        copie_nom(c, mdos, 13);    /* son chemin : « /JEUX/PONG.IRX », ou « //PONG.IRX » à la racine */
        i = strlen(c);
        c[i] = '/';
        copie_nom(c + i + 1, f, NOMDEM);
        i = lancer(c);
        if (i >= 0) {
            if (mdos[1]) bk_ecrit(B_ARGS, 128 * i + 64, mdos, 14);     /* un dossier est le dossier courant de ses programmes */
        }
#ifdef IM1
        else {
            uart_txt("Irchystem : impossible de lancer ");
            uart_txt(f);
            uart('\n');
        }
#endif
    }
}

/* ---- rapport 26 §4.3 : le lecteur de vidéo passe avant les autres ---- */
unsigned ntour;
int n_priorite(int m, unsigned ch, unsigned cl) {
    if (m < -1 || m > 3 || courante < 0) return -10;
    if (film >= 0 && film != courante) return -9;
    film = m < 0 ? -1 : courante;
    film_m = m;
    film_h = ch;
    film_l = cl;
    return 0;
}

int saute(int p) {                 /* 1 : la place p passe son tour (ses événements l'attendent) */
    int q;
    struct fen *w;
    if (film < 0 || film_m <= 0 || p == film || voulu) return 0;
    if (film_m < 3) {
        if (!(ntour + p & (film_m == 1 ? 3 : 7))) return 0;
        if (active >= 0) {         /* la fenêtre active et ses enfants attachés */
            q = fens[active].place;
            if (q == p || parent[p] == q) return 0;
        }
    }
    for (w = fens; w < fens + NFEN; w++)
        if (w->prise && w->place == p && a_type(w, FERMER)) return 0;
    return 1;
}

/* ---- les tâches : un tour à chacune de celles qui ont de quoi faire ---- */
void tours(void) {
    int p, t;
    ntour++;
    for (p = 0; p < NPLACE; p++) {
        if (etat[p] == LIBRE || etat[p] == FINI || (etat[p] == ATTEND && cherche(p, attend_f[p]) < 0)) continue;
        if (etat[p] == ATT_ECR && ocnt[p] >= TSORTIE && parent[p] >= 0) continue;     /* sa sortie est toujours pleine */
        if (etat[p] == ATT_ENT && !icnt[p] && !ifin[p]) continue;                     /* rien à lire encore */
        if (saute(p)) continue;
        courante = p;
        etat[p] = PRET;
        t = temps();
        pause_ms = 0;
        changer(ctxn, ctx[p]);
        mo_fin();                  /* un compte de la carte (df) laissé au milieu : la flèche revient (rapport 18 §4) */
        t = temps() - t - pause_ms;
        courante = -1;
        cpum[p] += t;              /* temps de processeur de la place (info_place) ; t < 1 000 le plus souvent */
        while (cpum[p] >= 1000) { cpum[p] -= 1000; cpus[p]++; }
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
    for (p = 0; p < NPLACE; p++) if (etat[p] != LIBRE && etat[p] != FINI) n++;
    return n;
}

/* Une image : entrées, IMAGE, tours, composition. */
void une_image(void) {
    int f;
#ifdef IM1
    lire_entrees();
#endif
    touche_repete();
    maj_heure();
    arret_avance();
    for (f = 0; f < NFEN; f++) if (fens[f].prise && fens[f].images) poste(f, IMAGE, 0, 0, 0, 0, 0);
    tours();
    compose();
}

#ifdef IM1
void centre(int y, char *s) { gtexte((ECRAN_L - 8 * strlen(s)) / 2, y, s, 0, CLE); }

/* L'écran d'arrêt (rapport 11 §3), quand la carte SD a fini sa dernière écriture. Ne revient jamais : plus rien ne lit ni n'écrit
   la microSD, S1 redémarre. Le moniteur ne remet pas SD_OK ni FS_OK à 0 au reset : on le fait ici, pour qu'il initialise et remonte
   la carte si on l'a retirée puis remise. */
void eteint(void) {
    sd_finie();
    MRAM[SD_OK] = MRAM[FS_OK] = 0;
    gcible(gcache());
    gefface(FOND_);
    centre(340, "Irchystem est arr\xEAt\xE9.");
    centre(364, "Tu peux d\xE9brancher l'IM-1 ou retirer la microSD. S1 : red\xE9marrer.");
    gechange();
    for (;;) ;
}

int main(void) {
    int v, p;
    peint_pile((unsigned *)&v, 64);
    gpolice_range();               /* avant tout ce qui se sert de tdem */
    hder = temps();
    reglages();                    /* le fond a sa couleur dès la première image */
    if (!gdebut()) {
        puts("Irchystem : pas de carte graphique (ou elle ne repond pas)\n");
        return 1;
    }
    entrees_debut();
    px = ECRAN_L / 2; py = ECRAN_H / 2;
    abime(0, 0, ECRAN_L, ECRAN_H);
    demarre();
    while (!sortie || (vivants() && (retenu || sortie_n-- > 0))) {     /* marqué depuis l'étape 2 (une touche tapée juste avant) : on l'attend encore */
        v = GFX_VFRAME;
        une_image();
        while (GFX_VFRAME == v) ;  /* l'image suivante (tout de suite si ce tour en a duré plus d'une) */
    }
    for (p = 0; p < NPLACE; p++) if (etat[p] != LIBRE) finit(p, -1);
    if (MRAM[X_WON]) fa_abandonne();   /* une écriture restée ouverte : l'ancien fichier reste entier (rapport 11 §3) */
    if (sortie == 1) eteint();
    gfin();
    return 0;
}
#endif
