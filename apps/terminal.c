/* terminal.c : le Terminal d'Irchystem (rapport 06 §3, puis rapport 08 : un Terminal complet).

   Zone utile de 600 x 340, comme terminal() de maquettes/bureau.py : fond BLANC, marge grise de 10 px et son trait
   noir, 21 lignes de 73 colonnes en NOIR sur BLANC à partir de x = 15 (y = 2 + 16 ligne), un curseur noir de 8 x 15.
   Plein, le texte remonte d'une ligne (copie() à droite de la marge, puis la dernière ligne effacée).

   Ce fichier : l'écran, la sortie des commandes (rapport 08 §4.6), la ligne tapée et la boucle d'événements.
   Les morceaux sont dans apps/term/. Le code est en DEUX banques (rapport 16) : TERMINAL.IRX et TERMINAL.BK2, faits par apps/term/faire.sh.
   Banque 1 (ce fichier) : l'écran, la saisie, les redirections, les programmes attachés, la table des commandes.
       commun.c                les petites fonctions, dans les deux banques
       dossiers.c              cd et pwd (lot 4B)
       shell.c                 le shell : redirections, programmes attachés, la table des commandes (lot 2A)
       charge.c                la lecture de TERMINAL.BK2 au départ
   Banque 2 (banque2.c) : ce qui tourne une fois par ligne tapée ; le futur shell y aura sa place.
       analyse.c               variables, mots, redirection, scripts
       fichiers.c              les commandes de fichiers qui restent dedans (lot 2B) : c_ls, c_cat
       joker.c                 les jokers * et ? (rapport 10 §3), inclus par fichiers.c et par texte.h
       tab.c                   la touche Tab (rapport 10 §2)
       outils.c                cc, as, gif, play, run
   vars.h : les variables que les deux banques voient ; appels.h : les fonctions appelées d'une banque à l'autre ; passage.s, relie.py.
   Chaque commande est une fonction  int c_NOM(int n, char **a) : a[0] est le mot tapé, n le nombre de mots ; elle rend son code (§3.5).

   Ce que terminal.c offre aux commandes (§4.6) :
       ecrit(s)                  la sortie de la commande : l'écran, ou le fichier si elle est redirigée
       ecrit_n(n, largeur)       nombre décimal à droite sur « largeur » colonnes (0 : sans espaces)
       ecrit_32(h, l, largeur)   pareil sur 32 bits (h : poids fort, l : poids faible)
       faute(nom, code)          « NOM : message » à l'écran (NOM en majuscules), d'après un code du §2.4
       faute_txt(nom, msg)       « NOM : msg » à l'écran
       erreur_arg(cmd, k)        « CMD : il manque un argument » (k = 0), « trop d'arguments » (1), « nombre invalide » (2),
                                 « il manque le nom du fichier » (3) ; à l'écran ; la commande rend 2
       interrompu()              1 si Échap est tenue (commun.c)
   (option(), qui lit les -x -yz, est dans fichiers.c, sa seule utilisatrice. La banque 2 appelle ces fonctions par banque2.c.)
   Les messages d'erreur vont toujours à l'écran, même si la sortie est redirigée.

   Lot 4B : tout le reste est en programmes texte attachés (apps/bin/, texte.h ou irx.h), mis dans /BIN de la carte (choix T21) : cp, mv, wc, head, tail,
   grep, hexdump, df, heure, aide CMD (lot 2B) et mkdir, rmdir, ps, kill, mem, uptime, version, carte, bureau (lot 4B : TERMINAL.IRX dépassait le seuil de
   7 200 mots avec cd, pwd, l'invite, /BIN et cc dans un dossier). Un nom de commande sans « / » est cherché dans le dossier courant, puis /BIN, puis la
   racine (trouve_prog() : shell.c). */
#include "irx.h"

#define G
#include "term/vars.h"
#include "term/appels.h"
#include "term/commun.c"

enum { ECRAN = 0, FICHIER, TAMPON, TUBE };         /* où va ecrit() */

int f;
int lig;                           /* où l'on écrit (col : vars.h) */
char hist[NHIST][MAXC + 1];        /* les commandes d'avant, la plus récente en 0 */
int rep, rep_t;                    /* la touche qui se répète (0 : aucune), et l'heure (ms) de son prochain pas */
int nhist, hpos;                   /* hpos : 0 = la ligne en cours, k = hist[k - 1] */
int nsortie, coupe;                /* la sortie d'une commande redirigée en mémoire (§3.4) : dans la 2e banque en plus, 8 000 caractères ; */
char stg[NSTG];                    /* par paquets de NSTG, passés par stg[] (bk_ecrire, bk_lire : shell.c) */
int nstg;                          /* banque(0) : le code de la banque 2 ; banque(1) : la sortie gardée */
int prog = -1;                     /* la place du programme attaché, -1 s'il n'y en a pas (shell.c) */
/* Le texte passé (rapport 10 §1) : un anneau de NR lignes de NC caractères, RB par banque, dans les banques en plus 2 à 5. */
enum { RB = 112, NR = 448 };
char ici[NC + 1];                  /* la ligne en cours, de 0 à col - 1 ; rangée quand elle finit */
int rt, rn;                        /* la place de la prochaine ligne ; le nombre de lignes rangées */
int vue;                           /* de combien de lignes on est remonté ; 0 : on voit la fin */

void fond(void) {
    effacer(f, BLANC);
    rect(f, 0, 0, 10, H, GRIS);
    rect(f, 10, 0, 1, H, NOIR);
    rect(f, 2, 4, 6, H - 40, SOMBRE);
    vue = 0;
}

void bk_ecrire(char *src, int dst, int n);     /* n mots de src (banque de données) vers la banque bk, à partir de 0xA000 + dst */
void bk_lire(char *dst, int src, int n);       /* l'inverse */

void anneau(char *p, int r, int range) {       /* range la ligne p à la place r, ou la relit */
    int b;
    b = bk;
    bk = banque(2 + r / RB);
    r = r % RB * NC;
    if (range) bk_ecrire(p, r, NC); else bk_lire(p, r, NC);
    bk = b;
}

void curseur(int oui) {            /* au bout de la ligne : un pavé noir ; sur un caractère : ce caractère en blanc sur noir */
    char b[2];
    if (vue) return;
    if (ap) {
        b[0] = ici[col - ap]; b[1] = 0;
        texte(f, X0 + 8 * (col - ap), 2 + 16 * lig, b, oui ? BLANC : NOIR, oui ? NOIR : BLANC);
    } else rect(f, X0 + 8 * col, 2 + 16 * lig, 8, 15, oui ? NOIR : BLANC);
}

/* Redessine les 21 lignes, remontées de v lignes ; v = 0 : l'écran tel qu'il était. */
void voir(int v) {
    char b[NC + 1];
    int i, k, d;
    if (v > rn - lig) v = rn - lig;
    if (v < 0) v = 0;
    if (v == vue) return;
    vue = v;
    for (i = 0; i < NL; i++) {
        d = lig + v - i;           /* la ligne à dessiner est d lignes avant celle en cours */
        k = 0;
        if (d > 0) {
            if (d <= rn) { anneau(b, (rt + NR - d) % NR, 0); k = NC; }
        } else if (!d) for (; k < col; k++) b[k] = ici[k];
        while (k < NC) b[k++] = ' ';
        b[NC] = 0;
        texte(f, X0, 2 + 16 * i, b, NOIR, BLANC);
    }
    curseur(1);
}

void a_la_ligne(void) {
    voir(0);
    while (col < NC) ici[col++] = ' ';
    anneau(ici, rt, 1);
    if (++rt == NR) rt = 0;
    if (rn < NR) rn++;
    col = 0;
    if (lig < NL - 1) { lig++; return; }
    copie(f, XM, 18, L - XM, 16 * (NL - 1), XM, 2);  /* tout remonte d'une ligne, la marge ne bouge pas */
    rect(f, XM, 2 + 16 * (NL - 1), L - XM, 16, BLANC);
}

/* Écrit s à l'écran à partir de (lig, col) : \n passe à la ligne, \r est ignoré, une tabulation fait une espace ; une
   ligne de plus de 73 colonnes continue sur la suivante. */
void ecran_ecrit(char *s) {
    char b[NC + 1];
    int k, c;
    if (*s) voir(0);
    while (*s) {
        c = *s & 255;
        if (c == '\n') { s++; a_la_ligne(); continue; }
        if (c == '\r') { s++; continue; }
        if (col == NC) a_la_ligne();
        k = 0;
        while ((c = *s & 255) && c != '\n' && c != '\r' && col + k < NC) {
            ici[col + k] = b[k] = c == '\t' ? ' ' : c;
            k++;
            s++;
        }
        b[k] = 0;
        texte(f, X0 + 8 * col, 2 + 16 * lig, b, NOIR, BLANC);
        col += k;
    }
}

void ligne_finie(void) { if (col) a_la_ligne(); }

/* ---- la sortie des commandes (§4.6) ---- */

void vide_stg(void) {
    int b;
    b = bk;
    if (mode_ecr == TUBE) {            /* le tampon que l'entrée n'occupe pas */
        bk = banque(B_TUBE + 2 * (tb_in ? !tb_k : 0) + nsortie / 8192);
        bk_ecrire(stg, nsortie % 8192, nstg);
    } else bk_ecrire(stg, nsortie, nstg);
    bk = b;
    nsortie += nstg;
    nstg = 0;
}

void ecrit(char *s) {
    if (mode_ecr == ECRAN) { ecran_ecrit(s); return; }
    if (mode_ecr == FICHIER) {
        while (*s) ecrire(*s++);
        return;
    }
    for (; *s; s++) {
        if (nsortie + nstg == (mode_ecr == TUBE ? NTUBE : NBANC)) coupe = 1;
        else {
            stg[nstg++] = *s;
            if (nstg == NSTG) vide_stg();
        }
    }
}

int div10(unsigned *h, unsigned *l) {      /* (h, l) / 10 sur 32 bits ; rend le reste */
    unsigned a, q;
    q = *h % 10;
    *h /= 10;
    a = q * 256 + (*l >> 8);
    q = a / 10;
    a = a % 10 * 256 + (*l & 255);
    *l = q * 256 + a / 10;
    return a % 10;
}

void ecrit_32(unsigned h, unsigned l, int largeur) {
    char t[12];
    int k;
    k = 11;
    t[11] = 0;
    do { t[--k] = '0' + div10(&h, &l); } while (h | l);
    while (11 - k < largeur) t[--k] = ' ';
    ecrit(t + k);
}

void ecrit_n(unsigned n, int largeur) { ecrit_32(0, n, largeur); }

/* Les morceaux de messages : chacun n'existe qu'une fois (as ne regroupe pas les chaînes identiques). */
char *mess[] = { "", "fichier introuvable", "c'est un dossier", "ce n'est pas un dossier", "existe d\xE9j\xE0", "dossier pas vide",
    "nom invalide", "carte pleine", "erreur de la carte SD", "occup\xE9", "impossible", "pas encore", "dossier introuvable" };   /* -12 : -1 d'un dossier (cd, ls) */
char *argm[] = { "il manque un argument", "trop d'arguments", "nombre invalide", "il manque le nom du fichier" };

void faute_txt(char *nom, char *msg) {
    ecran_ecrit(nom);
    ecran_ecrit(" : ");
    ecran_ecrit(msg);
    ecran_ecrit("\n");
}

void faute(char *nom, int code) {
    char u[NC];
    int i;
    for (i = 0; nom[i] && i < NC - 1; i++) u[i] = nom[i];
    u[i] = 0;
    majuscules(u);
    if (code > -1 || code < -12) code = -8;
    faute_txt(u, mess[-code]);
}

void erreur_arg(char *c, int k) { faute_txt(c, argm[k]); }

int charge;                        /* 1 : TERMINAL.BK2 est en train d'être lu (charge.c) */
void maj_images(void) { images(f, prog >= 0 || ligne_on || script_on || rep || charge); }

/* ---- la ligne en cours ---- */
void invite(void) {                /* à la racine : irchystem> ; ailleurs : le dossier courant, irchystem /A/B> (choix T3) */
    char d[64], *p;
    int n;
    ligne_finie();
    ecran_ecrit("irchystem");
    n = dossier_courant(d, 64);
    if (n > 1) {                   /* trop long (plus de 40 caractères) : « ... » et la fin, pour garder 19 caractères à taper */
        p = d;
        ecran_ecrit(" ");
        if (n > 40) {
            ecran_ecrit("...");
            p += n - 37;
        }
        ecran_ecrit(p);
    }
    ecran_ecrit("> ");
    maxcmd = 72 - col;
    if (maxcmd > MAXC) maxcmd = MAXC;
    curseur(1);
}

void montre_cmd(char *s) {         /* remplace ce qui est tapé par s */
    curseur(0);
    ap = 0;
    col -= ncmd;
    rect(f, X0 + 8 * col, 2 + 16 * lig, 8 * (ncmd + 1), 16, BLANC);
    strcpy(cmd, s);
    ncmd = strlen(cmd);
    ecran_ecrit(cmd);
    curseur(1);
}

void tape(int t) {                 /* un caractère de plus, là où est le curseur : la suite de la ligne avance */
    int i;
    curseur(0);
    for (i = ncmd; i > ncmd - ap; i--) cmd[i] = cmd[i - 1];
    cmd[i] = t;
    cmd[++ncmd] = 0;
    col -= ap;
    ecran_ecrit(cmd + i);
    curseur(1);
}

void recule(void) {                /* Retour arrière : enlève le caractère avant le curseur, la suite recule ; il en faut un (ncmd > ap) */
    int i;
    curseur(0);
    ncmd--;
    for (i = ncmd - ap; i < ncmd; i++) cmd[i] = cmd[i + 1];
    cmd[ncmd] = 0;
    col -= ap + 1;
    ecran_ecrit(cmd + ncmd - ap);
    rect(f, X0 + 8 * col, 2 + 16 * lig, 8, 16, BLANC);
    curseur(1);
}

/* Le caractère avant le curseur est-il à moi ? Non au début de ce qui est tapé ; ni, si un programme a écrit au milieu de la saisie,
   là où l'écran n'est plus la ligne tapée. ← et Retour arrière s'arrêtent là. */
int avant(void) { return ap < ncmd && ap < col && ici[col - ap - 1] == cmd[ncmd - ap - 1]; }

/* Les touches qui déplacent le curseur ou effacent : flèches gauche et droite, Début, Fin, Retour arrière et Suppr (le caractère sous le
   curseur : un pas à droite puis Retour arrière). 1 si t en est une ; toutes, sauf Début et Fin, se répètent quand elles sont tenues. */
int fleche(int t) {
    curseur(0);
    if (t == T_GAUCHE) { if (avant()) ap++; }
    else if (t == T_DROITE) { if (ap) ap--; }
    else if (t == T_ARRIERE) { if (avant()) recule(); }
    else if (t == T_SUPPR) { if (ap) { ap--; recule(); } }
    else if (t == T_DEBUT) while (avant()) ap++;
    else if (t == T_FIN) ap = 0;
    else { curseur(1); return 0; }
    curseur(1);
    if (t != T_DEBUT && t != T_FIN) {
        rep = t;
        rep_t = ms() + 400;
        maj_images();
    }
    return 1;
}

/* À chaque IMAGE : une touche tenue se répète, après 400 ms, tous les 40 ms ; relâchée (ou une autre touche tapée) : c'est fini. */
void repete(void) {
    if (!rep || (ligne_on || script_on) && prog < 0 && !lect || !tenue(rep == T_ARRIERE ? K_ARRIERE : rep)) { rep = 0; maj_images(); return; }
    if (ms() - rep_t < 0) return;
    fleche(rep);
    rep_t = ms() + 40;
}

#include "term/dossiers.c"
#include "term/test.c"
#include "term/shell.c"
#include "term/calcul.c"
#include "term/tube.c"
#include "term/charge.c"

/* ---- les touches ---- */
void entree(void) {
    int i;
    curseur(0);
    ap = 0;
    cmd[ncmd] = 0;
    a_la_ligne();
    if (ncmd) {
        for (i = NHIST - 1; i > 0; i--) strcpy(hist[i], hist[i - 1]);
        strcpy(hist[0], cmd);
        if (nhist < NHIST) nhist++;
    }
    strcpy(lbuf, cmd);
    ncmd = 0;
    hpos = 0;
    demarre_ligne();
}

void touche(int t) {
    if (t == T_ENTREE) entree();
    else if (t == T_TAB) tabulation();
    else if (t == T_HAUT) {
        if (hpos < nhist) hpos++;
        if (hpos) montre_cmd(hist[hpos - 1]);
    } else if (t == T_BAS) {
        if (hpos > 0) hpos--;
        montre_cmd(hpos ? hist[hpos - 1] : "");
    } else if (!fleche(t) && t >= 32 && t < 256 && t != 127 && ncmd < maxcmd) tape(t);
}

int profil;                        /* /PROFIL.SH attend que la banque 2 soit là : l'invite aussi */

void ouvert(void) {                /* la banque 2 est là */
    bk = banque(1);
    if (profil && !lance_profil()) invite();
    profil = 0;
    maj_images();
}

int main(void) {
    struct evt e;
    int v, t[3];
    f = fenetre("Terminal", L, H);
    if (f < 0) return 1;
    mab = banque(0) - 1;           /* mes variables sont dans la banque d'avant (irx.h) */
    fond();
    /* sans argument : /PROFIL.SH d'abord, s'il y en a un (regardé avant d'ouvrir TERMINAL.BK2) */
    profil = !lire_arguments(tmp, 2) && !fichier_op(4, "/PROFIL.SH", t) && !(t[2] & 0x10);
    if (ouvre_bk2()) return sans_bk2(1);
    bk = banque(1);
    if (!profil) invite();
    maj_images();
    montrer(f);
    while (evenement(f, &e) != FERMER) {
        if (charge && (e.type == IMAGE || e.type == TOUCHE && (e.touche == T_ENTREE || e.touche == T_TAB))) {
            if (e.type == IMAGE) {
                v = lit_bk2(MORCEAU);
                if (v) v = ouvre_bk2() ? 1 : finit_bk2(0);
            } else v = finit_bk2(1);
            if (v) return sans_bk2(v);
            if (!charge) ouvert();
            if (e.type == IMAGE && !rep) { montrer(f); continue; }
        }
        if (e.type == TOUCHE) {
            rep = 0;
            if (e.touche == T_PGHAUT) voir(vue + NL - 1);
            else if (e.touche == T_PGBAS) voir(vue - NL + 1);
            else if (voir(0), prog >= 0) touche_prog(&e);
            else if (lect) touche_lect(&e);
            else if (more_on) touche_more(e.touche);
            else if (!ligne_on && !script_on) touche(e.touche);
        } else if (e.type == MOLETTE) {        /* 3 lignes par cran (rapport 13), comme Page haut et Page bas */
            rep = 0;
            v = vue;
            voir(v + 3 * e.touche);
            if (v == vue) continue;            /* au bord : rien à redessiner */
        } else if (e.type == IMAGE) {
            repete();
            if (prog >= 0) suivi();
            else if (lect || more_on) { if (interrompu()) abandon(nligne); }
            else if (ligne_on || script_on) pas();
        }
        montrer(f);
    }
    if (prog >= 0) terminer(prog, 1);
    return 0;
}
