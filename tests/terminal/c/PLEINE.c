/* PLEINE.c : le pilote des bancs de la carte pleine (rapport 18, S112+). Lancé par DEMARRE.TXT (Api=), il lit une commande par ligne sur l'UART, répond
   « @P ... » puis « @P OK ». Il choisit lui-même par où écrire, quelle que soit la libc avec laquelle il est compilé :
     mode 0 = l'op 9 du moniteur (un programme d'avant)   mode 1 = la fonction 60 (0 dans la table : op 9)   mode 2 = ecrire()/fermer() de la libc
     V                                     version() et l'entrée 60 de la table
     W mode cr nom taille graine morceau   créer (cr 1 = fichier_op(2), 0 = ops 1 et 8 du moniteur), écrire `taille` octets par morceaux, fermer (op 10) ;
                                           si l'écriture rate : fichier_op(5). Rend : créer écrire octets fermer par60
     D noyau nom                           supprimer (1 : fichier_op(3) ; 0 : ops 1 et 5 du moniteur, sans le noyau)
     M chemin / R chemin                   creer_dossier / enlever_dossier          N de vers : renommer
     O ligne... / P ligne...               outil() / plein()
     CP arguments...                       BIN/CP.IRX (attaché), jusqu'à sa fin
     PC / PCI / PC1 / PCA                  place_carte jusqu'à 0 (d'affilée ; un appel par image) ; abandonné après un appel, après huit
     Q mode nom taille graine              comme W 'mode 1 nom...', après avoir dessiné dans ma surface SANS montrer()
     L arguments...                        lancer PLEINE.IRX (un enfant détaché)    T p : terminer(p, 1)
     G nom / K nom / NN nom                écrire 1 cluster (fonction 60) AU MILIEU d'un dessin : commandes après cible() ; pixels par GWIN_BANK
                                           dans une image de cacher() ; juste après montrer(). Rend le code (et, pour K, GWIN_BANK avant et après)
     A                                     arret(ARRET_ETEINT)
   Enfant (arguments « t nom taille graine comment ») : ouvre une fenêtre, crée le fichier, écrit, et GARDE le flux ouvert (comment = w) ou rend la main sans fermer (f). */
#include "irx.h"
#include "arret.h"
#define UST (*(unsigned *)0xF040)
#define UDA (*(unsigned *)0xF041)

struct suite { int pad[60]; int (*ecrire_carte)(); };
#define SUITE ((struct suite *)0x1040)

void pc_(int c) { while (!(UST & 2)) ; UDA = c; }
void ps_(char *s) { while (*s) pc_(*s++); }
void pn_(int n) {
    char b[8]; int i = 0;
    if (n < 0) { pc_('-'); n = 0 - n; }
    if (n == 0) { pc_('0'); return; }
    while (n) { b[i++] = '0' + (unsigned)n % 10; n = (unsigned)n / 10; }
    while (i) pc_(b[--i]);
}
void ph_(int n) { int i, d; for (i = 3; i >= 0; i--) { d = (n >> (4 * i)) & 15; pc_(d < 10 ? 48 + d : 55 + d); } }
void col_(int n) { pc_(' '); pn_(n); }
void pu_(unsigned n) { char b[8]; int i = 0; do { b[i++] = '0' + n % 10; n /= 10; } while (n); pc_(' '); while (i) pc_(b[--i]); }

char ligne_[140]; int nl_;
char nom_[48]; char nom2_[48]; char bout_[40];
int tamp[1024];
int tpc[5];
int fen;

void mot_(char **p, char *d) {
    int i = 0;
    while (**p == 32) (*p)++;
    while (**p && **p != 32 && i < 46) { d[i++] = **p; (*p)++; }
    d[i] = 0;
}
int ent_(char **p) {
    int v = 0;
    while (**p == 32) (*p)++;
    while (**p >= 48 && **p <= 57) { v = v * 10 + (**p - 48); (*p)++; }
    return v;
}
/* un nombre jusqu'à 2^31 : haut * 65536 + bas, donné en deux mots */
int octet_(unsigned i, unsigned h, int graine) { return (graine * 31 + i * 7 + (i >> 8) * 13 + h * 5) & 255; }

int w_rc, w_close, w_60; unsigned w_bas, w_haut;

/* écrit kh * 65536 + kb octets dans le flux ouvert ; rend 0 ou le code */
int remplir_(int mode, unsigned kh, unsigned kb, int graine, int morceau) {
    unsigned bas = 0, haut = 0, i, n, reste;
    int r = 0;
    w_60 = mode == 1 && SUITE->ecrire_carte != 0;
    while (haut < kh || bas < kb) {
        n = morceau;
        if (haut == kh) { if (kb - bas < n) n = kb - bas; }
        else if (haut + 1 == kh && bas) {          /* le morceau peut passer dans la dernière tranche de 64 Ko */
            reste = 0 - bas;
            if (reste < n && kb < n - reste) n = reste + kb;
        }
        for (i = 0; i < n; i++) {
            tamp[i] = octet_(bas, haut, graine);
            bas++;
            if (!bas) haut++;
        }
        if (mode == 2) {
            for (i = 0; i < n; i++) if (!ecrire(tamp[i])) { r = 0x1005; break; }
        } else if (w_60) r = SUITE->ecrire_carte(tamp, 1, n);
        else r = apific(9, tamp, 1, n);
        if (r) break;
    }
    w_bas = bas; w_haut = haut;
    return r;
}

int creer_(int cr, char *nom) {
    int r;
    if (cr == 1) return fichier_op(2, nom, 0);
    r = apific(1, nom, 0, 0);
    if (r && r != 0x1002) return r;
    return apific(8, 0, 0, 0);
}

void ecriture_(int mode, int cr, char *nom, unsigned kh, unsigned kb, int graine, int morceau) {
    int rc, rw = 0, rf = 0;
    w_bas = w_haut = 0; w_60 = 0;
    if (mode == 2) rc = !creer(nom);
    else rc = creer_(cr, nom);
    if (!rc) {
        rw = remplir_(mode, kh, kb, graine, morceau);
        if (mode == 2) rf = !fermer();
        else if (rw) fichier_op(5, 0, 0);
        else rf = apific(10, 0, 0, 0);
    }
    ps_("@P W"); col_(rc); col_(rw); pu_(w_haut); pu_(w_bas); col_(rf); col_(w_60); pc_('\n');
}

#define G_FREE (*(unsigned *)0xF0A2)
#define G_CMD  (*(unsigned *)0xF0A3)
#define G_STAT (*(unsigned *)0xF0A1)
#define G_BANK (*(unsigned *)0xF0A8)
#define G_PAGE ((unsigned *)0xE000)

int un_cluster(char *nom) {
    int r = creer_(1, nom);
    if (r) return r;
    r = remplir_(1, 0, 100, 5, 100);
    if (r) { fichier_op(5, 0, 0); return r; }
    return apific(10, 0, 0, 0);
}

/* commandes envoyées à la carte par le programme lui-même, la 1re coupée en deux par l'écriture */
void dessin_cible(char *nom) {
    int r;
    effacer(fen, 0xFFFF);
    cible(fen);
    place(40);
    while (G_FREE < 40) ;
    G_CMD = 0x0300; G_CMD = 10; G_CMD = 5;
    r = un_cluster(nom);
    G_CMD = 60; G_CMD = 20; G_CMD = 0x07E0;
    G_CMD = 0x0300; G_CMD = 100; G_CMD = 30; G_CMD = 80; G_CMD = 25; G_CMD = 0x001F;
    montrer(fen);
    ps_("@P G"); col_(r); pc_('\n');
}

/* des pixels écrits par la fenêtre 0xE000 dans la surface (image cachée), GWIN_BANK posé une fois par page */
void dessin_cache(char *nom) {
    unsigned adr[2], k, lo, hi, avant = 0, apres = 0;
    int r = -99, i;
    if (cacher(fen, 1, adr)) {
        while (G_STAT & 2) ;
        lo = adr[1]; hi = adr[0];
        for (k = 0; k < 26400; k++) {
            if (!k || !(lo & 0xFFF)) G_BANK = hi << 4 | lo >> 12;
            if (k == 17601) {
                avant = G_BANK;
                r = un_cluster(nom);
                apres = G_BANK;
            }
            G_PAGE[lo & 0xFFF] = k * 7;
            lo++;
            if (!lo) hi++;
        }
        copie(fen, 0, 60, 220, 60, 0, 0);
        montrer(fen);
    }
    ps_("@P K"); col_(r); pc_(' '); ph_(avant); pc_(' '); ph_(apres); pc_('\n');
}

/* juste après montrer() : l'image n'a peut-être pas encore changé */
void dessin_montre(char *nom) {
    int r;
    effacer(fen, 0xF800);
    montrer(fen);
    r = un_cluster(nom);
    ps_("@P NN"); col_(r); pc_('\n');
}

void commande(void) {
    char *p = ligne_;
    int mode, cr, graine, morceau, r, n, code, k;
    unsigned kh, kb;
    mot_(&p, bout_);
    if (!strcmp(bout_, "V")) {
        ps_("@P V "); ph_(version()); pc_(' '); ph_((int)SUITE->ecrire_carte); pc_('\n');
    } else if (!strcmp(bout_, "W") || !strcmp(bout_, "Q")) {
        if (bout_[0] == 'Q') { rect(fen, 0, 0, 200, 40, 0xF800); mode = ent_(&p); cr = 1; }
        else { mode = ent_(&p); cr = ent_(&p); }
        mot_(&p, nom_); kh = ent_(&p); kb = ent_(&p); graine = ent_(&p); morceau = ent_(&p);
        if (morceau < 1 || morceau > 1024) morceau = 1024;
        ecriture_(mode, cr, nom_, kh, kb, graine, morceau);
    } else if (!strcmp(bout_, "D")) {
        mode = ent_(&p); mot_(&p, nom_);
        if (mode) r = fichier_op(3, nom_, 0);
        else { r = apific(1, nom_, 0, 0); if (!r) r = apific(5, 0, 0, 0); }
        ps_("@P D"); col_(r); pc_('\n');
    } else if (!strcmp(bout_, "M")) { mot_(&p, nom_); ps_("@P M"); col_(creer_dossier(nom_)); pc_('\n'); }
    else if (!strcmp(bout_, "R")) { mot_(&p, nom_); ps_("@P R"); col_(enlever_dossier(nom_)); pc_('\n'); }
    else if (!strcmp(bout_, "N")) { mot_(&p, nom_); mot_(&p, nom2_); ps_("@P N"); col_(renommer(nom_, nom2_)); pc_('\n'); }
    else if (!strcmp(bout_, "O") || !strcmp(bout_, "P")) {
        while (*p == 32) p++;
        if (bout_[0] == 'O') r = outil(p, (char *)tamp, 1000);
        else r = plein(p, (char *)tamp, 1000);
        ps_("@P "); ps_(bout_); col_(r); pc_('\n');
    } else if (!strcmp(bout_, "G") || !strcmp(bout_, "K") || !strcmp(bout_, "NN")) {
        mot_(&p, nom_);
        if (bout_[0] == 'G') dessin_cible(nom_);
        else if (bout_[0] == 'K') dessin_cache(nom_);
        else dessin_montre(nom_);
    } else if (!strcmp(bout_, "CP")) {
        while (*p == 32) p++;
        n = lancer_avec("BIN/CP.IRX", p, 1);
        code = 12345;
        r = n;
        if (n >= 0) {
            struct evt e;
            while (1) {
                k = lire_enfant(n, (char *)tamp, 500);
                r = fin_enfant(n, &code);
                if (r) break;
                evenement(fen, &e);
            }
        }
        ps_("@P CP"); col_(n); col_(r); col_(code); pc_('\n');
    } else if (!strcmp(bout_, "PC") || !strcmp(bout_, "PCI") || !strcmp(bout_, "PC1") || !strcmp(bout_, "PCA")) {
        n = 0; r = 1;
        while (r > 0) {
            r = place_carte(tpc);
            n++;
            if (bout_[2] == '1' || bout_[2] == 'A' && n == 8) break;    /* abandonné : un appel, ou huit (environ 2 s) */
            if ((bout_[2] == 'I' || bout_[2] == 'A') && r > 0) {
                struct evt e;
                do evenement(fen, &e); while (e.type != IMAGE);
            }
        }
        ps_("@P "); ps_(bout_); col_(n); col_(r); pc_(' '); ph_(tpc[0]); pc_(' '); ph_(tpc[1]); pc_('\n');
    } else if (!strcmp(bout_, "L")) {
        while (*p == 32) p++;
        r = lancer_avec("PLEINE.IRX", p, 0);
        ps_("@P L"); col_(r); pc_('\n');
    } else if (!strcmp(bout_, "T")) { ps_("@P T"); col_(terminer(ent_(&p), 1)); pc_('\n'); }
    else if (!strcmp(bout_, "A")) { ps_("@P A"); col_(arret(ARRET_ETEINT)); pc_('\n'); }
    else { ps_("@P INCONNU\n"); }
    ps_("@P OK\n");
}

int enfant(char *args) {
    char *p = args;
    int f, taille, graine, rc, rw;
    struct evt e;
    mot_(&p, bout_); mot_(&p, nom_); taille = ent_(&p); graine = ent_(&p); mot_(&p, bout_);
    f = fenetre("ENFANT", 150, 50);
    placer(f, 960, 620);
    montrer(f);
    rc = creer_(1, nom_);
    rw = rc ? 0 : remplir_(1, 0, taille, graine, 512);
    ps_("@P TENU"); col_(rc); col_(rw); pc_('\n');
    if (bout_[0] == 'f') return 0;
    while (1) evenement(f, &e);
    return 0;
}

int main(void) {
    struct evt e;
    int c;
    lire_arguments(ligne_, 100);
    if (ligne_[0] == 't' && ligne_[1] == 32) return enfant(ligne_);
    fen = fenetre("PLEINE", 220, 60);
    effacer(fen, 0xFFFF);
    texte(fen, 8, 8, "PLEINE S112", 0, 0xF81F);
    montrer(fen);
    images(fen, 1);
    ps_("@P OUVERT\n");
    nl_ = 0;
    while (1) {
        evenement(fen, &e);
        if (e.type == FERMER) return 0;
        while (UST & 1) {
            c = UDA;
            if (c == 10 || c == 13) { if (nl_) { ligne_[nl_] = 0; nl_ = 0; commande(); } }
            else if (nl_ < 130) ligne_[nl_++] = c;
        }
    }
    return 0;
}
