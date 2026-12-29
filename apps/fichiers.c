/* fichiers.c : FICHIERS.IRX, le gestionnaire de fichiers (rapport 34). « fichiers [DOSSIER] » : ce dossier, sinon le dossier
   courant. Plusieurs fenêtres : plusieurs fois le programme. Deux banques de code (rapport 16) : FICHIERS.IRX (ce fichier : la
   boucle, les gestes, le travail) et FICHIERS.BK2 (apps/fichiers/banque2.c : le dessin, les textes composés, la lecture de la
   carte), à copier ensemble à la racine ; fabriqués par apps/fichiers/faire.sh. Sans la seconde, la fenêtre dit
   « FICHIERS.BK2 introuvable. » (ou « FICHIERS.BK2 ne va pas : copier les deux. »). Données : banque(0) est le code, les entrées
   sont dans banque(1), les noms retenus (Copier, Couper) dans banque(2), ceux du travail dans banque(3), banque(4) sert à relire.

   ---- La fenêtre : « Fichiers », 440 x 380 à l'ouverture ----
   Positions dans la zone utile ; L x H sa taille (440 x 380).
     y 0-20      le chemin, fond GRIS : le bouton « ^ » (blanc à bord noir, x 2-21, y 2-18), puis le chemin en (28, 3) ; trop long :
                 « ... » et sa fin. Trait NOIR en y = 21.
     y 22-327    la liste, fond BLANC : 17 lignes de 18 px (ligne k : y = 22 + 18 k). Icône 16 x 16 en (6, y + 1), nom en x = 28 ;
                 à droite, fini en x = 420 : « dossier » ou la taille exacte en octets, les milliers séparés d'une espace
                 (« 1 204 »). Dossiers d'abord, puis fichiers, dans l'ordre des codes des caractères. Ligne choisie : fond BLEU,
                 texte BLANC. Ascenseur x 428-439 : piste GRIS, curseur SOMBRE (absent si tout tient) ; un clic sur la piste
                 monte ou descend d'une page. Molette : 3 lignes par cran.
     y 328-353   les boutons, fond GRIS, trait NOIR en y = 328 ; chacun de y 330 à 351, BLANC à bord noir : « Ouvrir » (x 3 à 60),
                 « Copier » (63-120), « Couper » (123-180), « Coller » (183-240), « Renommer » (243-316), « Suppr. » (319-376),
                 « +Doss. » (379-436). Texte NOIR, ou SOMBRE quand le bouton ne peut rien faire (Ouvrir et Renommer : un seul
                 choix ; Copier, Couper, Suppr. : au moins un ; Coller : quelque chose de retenu).
     y 354-379   l'état, fond GRIS, trait NOIR en y = 354, texte en (6, 359). À gauche : « 12 éléments » (« 1 élément »,
                 « dossier vide ») ou « 3 choisis, 4 132 octets » (« 1 choisi, 1 204 octets » ; les dossiers comptent 0). À
                 droite : « 12 Mo libres » (sous 10 Mo : « 9 216 Ko libres »), « place : calcul... »,
                 « place : ? ». Un message prend toute la ligne jusqu'au geste suivant (appui ou touche).
   Icônes : dossier (jaune 0xFE60), programme .IRX .IMX (petite fenêtre à barre BLEU), texte .TXT .C .H .S .SH .ASM (page à
   lignes), image, vidéo et son .IMA .IMV .BMP .WAV (ciel bleu clair, montagne verte ; .BMP : ouvert par IMAGES.IRX, .WAV : par
   MUSIQUE.IRX), objet 3D .OBJ .V3D (cube en traits rouges), autre (page
   cornée).

   ---- Gestes ----
   Clic : choisit la ligne ; Ctrl + clic : ajoute ou retire ; Maj + clic : de l'ancre jusque-là ; clic sous la dernière ligne :
   rien de choisi. Deux appuis en moins de 400 ms sur la même ligne, ou Entrée (un seul choix) : ouvrir. Retour arrière ou « ^ » :
   le dossier parent, celui qu'on quitte choisi. Flèches, Page haut, Page bas, Début, Fin (avec Maj : étendre) ; Ctrl+A ; Ctrl+C,
   Ctrl+X, Ctrl+V ; F2 ; Suppr ; F7 ; F5. Glisser (bouton gauche tenu, plus de 4 px) : le choix va dans le dossier visé (cadre
   noir d'un pixel sur sa ligne) ou dans « ^ » (second cadre) ; Ctrl tenue au lâcher : copie. L'état dit « Déplacer 2 éléments
   dans NOM », « Copier 1 élément vers le dossier parent », « Déplacer 1 élément... » (rien sous le pointeur) ; le mot suit Ctrl
   à l'image suivante. Appui sur une ligne déjà choisie : le choix reste entier (pour le glisser), et se réduit à elle au
   lâcher sans mouvement. Échap pendant le geste : rien.
   Nom sur la ligne (F2, ou +Doss. : une ligne de plus en tête, icône de dossier) : champ blanc à bord noir x 25-132, majuscules,
   12 caractères, curseur à la fin au départ (← → Début Fin le bougent) ; Retour arrière efface le caractère d'avant, Suppr celui d'après, ou tout si le curseur est à la fin ; Entrée valide, Échap ou un clic
   n'importe où abandonne. Un nom refusé laisse le champ ouvert. Un caractère interdit s'écrit dans
   le champ et l'état le dit tout de suite (« pas d'espace dans un nom », « caractère refusé dans un nom : * » : " * + , / : ; <
   = > ? [ \ ] | et hors de l'ASCII) ; Entrée dit alors « nom invalide ». Au 13e caractère, rien : « 12 caractères au plus ».
   Pendant un travail : seuls Échap, « Arrêter » et la molette. Pendant une question : ses réponses seulement.

   ---- Les questions : texte en (6, 334) sur fond GRIS de y 328 au bas ; boutons de y 355 à 376, le premier en x = 6, 8 px entre
   eux, largeur 8 x lettres + 16 ; la dernière réponse a un second cadre : c'est celle d'Entrée et d'Échap. ----
     « Supprimer NOM ? »  « Supprimer le dossier vide NOM ? »  « Supprimer NOM : 2 fichiers, 1 dossier ? » (le contenu ; « , 1
       dossier » absent s'il n'y en a pas)  « Supprimer 2 fichiers et 1 dossier ? » (plusieurs choix : tout est compté, les
       dossiers choisis compris) [Supprimer (s)] [Annuler (a)]. Après « Supprimer » on recompte : si le compte a changé, la
       question revient.
     « 1 fichier existe déjà » / « 3 fichiers existent déjà » [Remplacer (r)] [Passer (p)] [Annuler (a)]
     « IRCHYS.IMX est le noyau d'Irchystem. Continuer ? » et « /BIN contient les commandes du Terminal. Continuer ? »
       [Continuer (c)] [Annuler (a)] : avant de supprimer, renommer, couper-coller ou glisser /IRCHYS.IMX ou /BIN (pas avant une
       copie) ; les deux à la suite s'ils sont choisis ensemble.
     « Un travail est en cours. L'arrêter et fermer ? » [Arrêter (a)] [Continuer (c)] : sur FERMER (menu de la fenêtre, arrêt du
       système) pendant un travail ; le travail attend la réponse. « Continuer » annule l'arrêt du système demandé.

   ---- L'avancement : « Copie : NOM », « Déplacement : NOM », « Suppression : NOM » (ou « Copie : examen... ») en (6, 334) ;
   barre de x 6 à 345, y 358-373, remplie en BLEU ; bouton « Arrêter » x 358-433, y 355-376. ----

   ---- Messages ----
     « 400 premiers sur N » ; « la carte ne se lit pas » ; « NOM : dossier introuvable » ; « NOM : introuvable » ; « pas de
     programme pour NOM » ; « NOM : se lance depuis le Terminal » (un .IRX dans /BIN) ; « PROG.IRX introuvable » ; « plus de
     place pour PROG.IRX » ; « chemin trop long » ; « nom invalide » ; « NOM : existe déjà » ; « 3 éléments à copier » / « à
     déplacer » (Copier, Couper ; « 1 élément ») ; « déjà dans ce dossier » ; « annulé » (toute question annulée).
     Refus avant tout changement : « impossible : un dossier dans lui-même » ; « impossible : le dossier d'arrivée contient la
     source » ; « impossible : plus de 8 niveaux de dossiers » ; « NOM : un fichier porte ce nom » ; « NOM : un dossier porte ce
     nom » ; « NOM : fichier caché » (ou système : on ne sait ni le lire ni le supprimer, sauf le déplacer).
     Fin : « 3 fichiers copiés » (« 1 fichier copié », « 2 fichiers et 1 dossier copiés » quand des dossiers ont été créés) ;
     « 2 éléments déplacés » (un dossier déplacé d'un coup compte 1) ; « 5 fichiers et 2 dossiers supprimés » (« 1 dossier
     supprimé ») ; avec « , 2 passés » (« , 1 passé ») après « Passer ».
     Arrêt demandé : « Arrêté : 2 fichiers copiés » ou « Arrêté : rien de fait ».
     Erreur : « NOM : carte pleine (1 fichier copié) » (sans la parenthèse si rien n'est fait), de même « erreur de la carte
     SD », « occupé » (un autre programme écrit, ou le dossier est le sien), « existe déjà », « dossier pas vide »,
     « introuvable ».

   ---- Ne rien perdre ----
   Tout est examiné avant de commencer. Une copie écrit dans le flux du moniteur et ne prend le nom qu'à la fermeture ; arrêtée,
   elle est abandonnée. Déplacer est un renommer ; pour remplacer, l'ancien fichier est d'abord renommé ~R0.TMP, puis supprimé
   quand le nouveau est en place (s'il reste un ~Rn.TMP, c'est l'ancien). Si l'ancien n'a pu être ni remis ni supprimé, le
   message est « carte illisible ; ancien NOM : dans ~R0.TMP » (ou une autre erreur à la place des deux premiers mots). Un
   ~Rn.TMP déjà là n'est jamais effacé ni repris.
   Coller après « Copier » dans le même dossier : NOM~1.EXT, NOM~2.EXT... */
#include "irx.h"
#include "im1.h"
#include "banques.h"
#include "arret.h"
#include "saisie.h"
#define G
#include "vars.h"
#include "appels.h"
#include "commun.c"

unsigned clic_t;                   /* le dernier appui, pour le double clic */
int clic_i;
char vieux[16];                    /* le nom d'avant, pendant qu'on le récrit */
int prot, pol, confirme, fermeture;
int idx[NIV], lgs[NIV], lgd[NIV], dex[NIV];   /* par niveau : la place dans le dossier, les longueurs d'avant, le dossier d'arrivée existait */
char jsrc[PMAX], jdst[PMAX];       /* le dossier d'où partent les noms, celui où ils vont */
char srcp[PMAX], dstp[PMAX];       /* les mêmes, au niveau où l'on est */
char es[PMAX], ed[PMAX];           /* l'entrée en cours : son chemin, et celui de sa copie */
char nmd[16];                      /* son nom à l'arrivée */
int at;                            /* ses attributs et sa taille */
unsigned th, tl;
unsigned vu_f, vu_d;               /* ce que disait la question de la suppression */
unsigned rh, rl;                   /* octets du fichier pas encore copiés */
char csrc[PMAX];                   /* le dossier des noms retenus */
int ccoupe, colle_coupe;           /* « Couper » ; 1 : le travail en cours est le « Coller » d'un « Couper » */

/* glisser : 0 rien, 1 le bouton est tenu sur une ligne, 2 on glisse (après 4 px) */
int gl, gl_x, gl_y, gl_i, gl_seul; /* gl_seul : au lâcher sans bouger, cette ligne reste seule choisie */
int gl_ctrl;                       /* ce que dit l'état : 1 « Copier » */

int mon_flux(void);
void relit(void);
void redessine(void);
void arrete(int r);
void repond(int k);
void retient(int coupe);
void colle(void);
void renomme(void);
void supprime(void);
void nouveau(void);
void saisit(int c, int mods);
void applique_nom(void);
void ferme(void);

void message(char *s) {
    int i;
    for (i = 0; i < 78 && s[i]; i++) msg[i] = s[i];
    msg[i] = 0;
}

void message2(char *nom, char *s) {   /* « NOM : s » */
    char t[160];
    cat(cat(cat(t, nom), " : "), s);
    message(t);
}

void message3(char *a, char *b) {
    char t[160];
    cat(cat(t, a), b);
    message(t);
}

void message_erreur(char *nom, int r) {
    char t[160];
    cat(cat(t, nom), " : ");
    ajoute_erreur(t, r);
    message(t);
}

/* ---- chemins ----
   Un chemin passé au noyau tient en 63 caractères : au-delà, on se place dans un des dossiers du début et on donne la suite.
   Le programme reste sinon à la racine : il ne retient aucun dossier (un dossier courant ne s'enlève pas). */
int deplace_cd;                    /* 1 : court() a changé de dossier */
char ct[PMAX];

char *court(char *p) {
    int n, k, i;
    n = strlen(p);
    if (n <= COURT) return p;
    for (k = 0, i = 1; i <= COURT && i < n; i++) if (p[i] == '/') k = i;
    for (i = 0; i < k; i++) ct[i] = p[i];
    ct[k] = 0;
    changer_dossier(ct);
    deplace_cd = 1;
    return p + k + 1;
}

void revient(void) {
    if (deplace_cd) changer_dossier("/");
    deplace_cd = 0;
}

int op(int o, char *p, int *t) {
    int r;
    r = fichier_op(o, court(p), t);
    revient();
    return r;
}

int liste(char *p, int n, char *nom, int *t) {
    int r;
    r = lister(court(p), n, nom, t);
    revient();
    return r;
}

int renomme_long(char *de, char *vers) {   /* les deux depuis le même dossier si un chemin est long */
    int n, m, k, i, r;
    char d[PMAX], v[PMAX];
    n = strlen(de);
    m = strlen(vers);
    if (n <= COURT && m <= COURT) return renommer(de, vers);
    for (k = 0, i = 1; i <= COURT && i < n && i < m && de[i] == vers[i]; i++) if (de[i] == '/') k = i;
    for (i = 0; i < k; i++) d[i] = de[i];
    d[k] = 0;
    if (k) changer_dossier(d);
    r = renommer(k ? de + k + 1 : de, k ? vers + k + 1 : vers);
    if (k) changer_dossier("/");
    return r;
}

int cree_long(char *p) {
    int r;
    r = creer_dossier(court(p));
    revient();
    return r;
}

int enleve_long(char *p) {
    int r;
    r = enlever_dossier(court(p));
    revient();
    return r;
}

/* d <- dir/nom ; 0 si c'est trop long */
int joint(char *d, char *dir, char *nom) {
    int n;
    n = strlen(dir);
    if (n + strlen(nom) + 2 > PMAX) return 0;
    if (d != dir) strcpy(d, dir);
    if (n > 1) d[n++] = '/';
    strcpy(d + n, nom);
    return 1;
}

char *dernier(char *p) {           /* le dernier nom d'un chemin */
    char *q;
    for (q = p; *p; p++) if (*p == '/') q = p + 1;
    return q;
}

void parent(char *p) {             /* coupe le dernier nom ; « / » reste « / » */
    char *q;
    q = dernier(p);
    if (q > p + 1) q--;
    *q = 0;
}

int egal_ext(char *n, char *e) {   /* l'extension de n est e (sans le point) */
    int i;
    for (i = 0; n[i] && n[i] != '.'; i++) ;
    return n[i] && !strcmp(n + i + 1, e);
}

int genre_de(char *n, int attr) {
    if (attr & 0x10) return G_DOSSIER;
    if (egal_ext(n, "IRX") || egal_ext(n, "IMX")) return G_PROG;
    if (egal_ext(n, "TXT") || egal_ext(n, "C") || egal_ext(n, "H") || egal_ext(n, "S") || egal_ext(n, "SH") || egal_ext(n, "ASM")) return G_TEXTE;
    if (egal_ext(n, "IMA") || egal_ext(n, "IMV") || egal_ext(n, "BMP") || egal_ext(n, "WAV")) return G_IMAGE;
    if (egal_ext(n, "OBJ") || egal_ext(n, "V3D")) return G_OBJET;
    return G_AUTRE;
}

/* ---- la liste ---- */
int avant(int *a, int *b) {        /* a se range avant b : les dossiers, puis par nom */
    int x, y;
    x = ent_genre(a) != G_DOSSIER;
    y = ent_genre(b) != G_DOSSIER;
    if (x != y) return x < y;
    return strcmp(a, b) < 0;
}

int cherche_nom(char *nom) {       /* sa place, ou -1 */
    int i;
    for (i = 0; i < ne; i++) {
        ent_lit(i, ent2);
        if (!strcmp(ent2, nom)) return i;
    }
    return -1;
}

/* Relit le dossier ; ne garde rien de choisi. */
void lit_dossier(void) {
    int t[3], n, r, a, b, m, i;
    char nom[16];
    ne = 0;
    haut = 0;
    cur = ancre = clic_i = -1;
    for (n = 0; (r = liste(ici, n, nom, t)) > 0; n++) {
        if (ne == MAXE) continue;
        for (i = 0; i < NNOM; i++) ent[i] = 0;
        strcpy(ent, nom);
        ent[13] = genre_de(nom, t[2]) << 8 | (t[2] & 255);
        ent[14] = t[0];
        ent[15] = t[1];
        ecrire_banque(bk_e, ne * TE, ent, TE);
        for (a = 0, b = ne; a < b; ) {      /* sa place, par moitiés */
            m = (a + b) >> 1;
            ent_lit(m, ent2);
            if (avant(ent, ent2)) b = m;
            else a = m + 1;
        }
        for (i = ne; i > a; i--) ord[i] = ord[i - 1];
        ord[a] = ne;
        sel[ne] = 0;
        ne++;
    }
    if (r < 0) message("la carte ne se lit pas");
    else if (n > MAXE) {
        char s[40];
        nb(cat(s, "400 premiers sur "), n);
        message(s);
    }
}

int premier_sel(void) {
    int i;
    for (i = 0; i < ne; i++) if (sel[i]) return i;
    return -1;
}

void vide_sel(void) {
    int i;
    for (i = 0; i < ne; i++) sel[i] = 0;
}

/* ---- la place libre, par tranches ---- */
int n_rep(void) { return qui == Q_REMPL ? 3 : 2; }

void compte_libre(void) {
    libre_et = 1;
}

void avance_libre(void) {
    int r;
    r = place_carte(libre_t);
    if (r == 1) return;
    libre_et = r;
    if (mode != M_QUEST) dessine_etat();
    montrer(f);
}

/* ---- défiler, choisir ---- */
void cale(void) {
    if (haut > ne - NR) haut = ne - NR;
    if (haut < 0) haut = 0;
}

void montre_ligne(int i) {         /* la ligne i reste visible */
    if (i < haut) haut = i;
    if (i >= haut + NR) haut = i - NR + 1;
    cale();
}

void choisit_seul(int i) {
    vide_sel();
    cur = ancre = i;
    if (i >= 0) {
        sel[i] = 1;
        montre_ligne(i);
    }
}

void jusque(int i) {               /* de l'ancre à i */
    int a, b;
    if (ancre < 0) ancre = cur < 0 ? i : cur;
    a = ancre < i ? ancre : i;
    b = ancre < i ? i : ancre;
    vide_sel();
    for (; a <= b; a++) sel[a] = 1;
    cur = i;
    montre_ligne(i);
}

/* ---- aller dans un dossier, ouvrir ---- */
void entre(char *chemin) {
    int t[3];
    if (op(4, chemin, t) || !(t[2] & 0x10)) { message2(dernier(chemin), "dossier introuvable"); return; }
    strcpy(ici, chemin);
    msg[0] = 0;
    lit_dossier();
}

void remonte(void) {
    char quitte[16], p[PMAX];
    int i;
    if (!ici[1]) return;
    strcpy(quitte, dernier(ici));
    strcpy(p, ici);
    parent(p);
    entre(p);
    i = cherche_nom(quitte);
    if (i >= 0) choisit_seul(i);
}

/* Relit ; si le dossier n'existe plus, le premier parent qui reste. Ce qui était choisi le reste. */
void relit(void) {
    int i, k, n, h, t[3];
    h = haut;
    for (i = n = 0; i < ne; i++) if (sel[i]) {
        ent_lit(i, ent);
        ecrire_banque(bk_x, n++ * TE, ent, NNOM);
    }
    while (ici[1] && (op(4, ici, t) || !(t[2] & 0x10))) {
        parent(ici);
        n = h = 0;
    }
    lit_dossier();
    for (k = 0; k < n; k++) {
        lire_banque(bk_x, k * TE, ent, NNOM);
        i = cherche_nom(ent);
        if (i >= 0) {
            sel[i] = 1;
            cur = ancre = i;
        }
    }
    haut = h;
    cale();
}

/* ---- la fin du travail ---- */
void finit(char *s) {              /* s : le message */
    job = ph = 0;
    mode = M_NORM;
    if (version() >= 0x0B01) arret(fermeture == 2 ? ARRET_ANNULE : ARRET_LAISSE);
    if (fermeture == 1) quitter(0);
    fermeture = 0;
    relit();
    message(s);                    /* après : relit() a son propre message si la carte ne se lit plus */
    compte_libre();
    redessine();
}

/* Arrête le travail ; r = 0 : on l'a demandé, sinon l'erreur r sur « quoi ». Le fichier en cours de copie est abandonné. */
char *quoi_err;
void arrete(int r) {
    char s[160], t[80];
    if (ph == PH_FICHIER && mon_flux()) fichier_op(5, 0, 0);
    ph = PH_FAIT;
    if (fait + faitd) bilan(t); else strcpy(t, "rien de fait");
    if (!r) cat(cat(s, "Arr\xEAt\xE9 : "), t);
    else {
        cat(cat(s, quoi_err), " : ");
        ajoute_erreur(s, r);
        if (fait + faitd) cat(cat(cat(s + strlen(s), " ("), t), ")");
    }
    if (r && orph) texte_orphelin(s, dernier(ed), r);
    finit(s);
}

void rate(int r, char *chemin) {
    quoi_err = dernier(chemin);
    arrete(r);
}

void refuse(char *s) {             /* avant d'avoir rien fait */
    finit(s);
}

/* ---- parcourir ce que le travail prend ----
   Sans récursion : srcp et dstp grandissent d'un nom à chaque niveau, idx[] retient la place dans chaque dossier. */
int niveaux(char *p) {
    int n;
    if (!p[1]) return 0;
    for (n = 0; *p; p++) n += *p == '/';
    return n;
}

int dedans(char *a, char *b) {     /* b est a, ou est dans a */
    int i;
    if (!a[1]) return 1;
    for (i = 0; a[i] && a[i] == b[i]; i++) ;
    return !a[i] && (!b[i] || b[i] == '/');
}

/* NOM~1.EXT, NOM~2.EXT... : le premier qui manque dans le dossier d */
int autre_nom(char *d, char *nom) {
    char base[10], ext[6], p[PMAX], *s;
    int i, k, n, t[3];
    for (i = 0; nom[i] && nom[i] != '.' && i < 8; i++) base[i] = nom[i];
    base[i] = 0;
    strcpy(ext, nom + i);
    for (n = 1; n < 100; n++) {
        k = 8 - (n > 9 ? 3 : 2);
        for (i = 0; base[i] && i < k; i++) nom[i] = base[i];
        nom[i++] = '~';
        s = nb(nom + i, n);
        strcpy(s, ext);
        if (joint(p, d, nom) && op(4, p, t) == -1) return 1;
    }
    return 0;
}

/* L'entrée suivante : 1 (nm, nmd, es, ed, at, th:tl), 2 à la fin d'un dossier, 0 à la fin de tout, -1 (le travail est arrêté). */
int prochain(void) {
    int t[3], r;
    if (!niv) {
        if (it >= nit) return 0;
        lire_banque(bk_j, it * TE, ent, NNOM);
        strcpy(nm, ent);
    } else {
        r = liste(srcp, idx[niv], nm, t);
        if (r < 0) { rate(r, srcp); return -1; }
        if (!r) return 2;
    }
    strcpy(nmd, nm);
    if (!joint(es, srcp, nm)) { refuse("chemin trop long"); return -1; }
    if (!niv) {
        r = op(4, es, t);
        if (r) { rate(r, es); return -1; }
        if (job == J_COPIE && !strcmp(jsrc, jdst) && !autre_nom(jdst, nmd)) { rate(-4, es); return -1; }
    }
    at = t[2];
    th = t[0];
    tl = t[1];
    if (job != J_SUPPR && !joint(ed, dstp, nmd)) { refuse("chemin trop long"); return -1; }
    return 1;
}

void descend(int existait) {
    niv++;
    lgs[niv] = strlen(srcp);
    lgd[niv] = strlen(dstp);
    strcpy(srcp, es);
    strcpy(dstp, ed);
    idx[niv] = 0;
    dex[niv] = existait;
}

void remonte_niveau(void) {
    srcp[lgs[niv]] = 0;
    dstp[lgd[niv]] = 0;
    niv--;
}

void suivante(void) {
    if (niv) idx[niv]++; else it++;
}

void au_debut(void) {
    it = niv = 0;
    strcpy(srcp, jsrc);
    strcpy(dstp, jdst);
    dex[0] = 1;
}

/* ---- l'examen : avant de toucher à quoi que ce soit ---- */
void examine(void) {
    nf = nd = nconf = tot = 0;
    ph = PH_EXAMEN;
    au_debut();
}

void lance_travail(void) {
    ph = PH_FAIT;
    fait = faitd = passe = avc = 0;
    au_debut();
}

void question(int q) {             /* le texte est déjà dans qtexte */
    mode = M_QUEST;
    qui = q;
}

void fin_examen(void) {
    if (job == J_SUPPR) {
        if (confirme && nf == vu_f && nd == vu_d) lance_travail();
        else {
            confirme = 0;
            vu_f = nf;
            vu_d = nd;
            texte_suppr();
            question(Q_SUPPR);
        }
    } else if (nconf && !pol) {
        texte_conflit();
        question(Q_REMPL);
    } else lance_travail();
}

void pas_examen(void) {
    int r, t[3], deja, dos;
    r = prochain();
    if (r < 0) return;
    if (!r) { fin_examen(); return; }
    if (r == 2) {
        remonte_niveau();
        suivante();
        return;
    }
    dos = at & 0x10;
    if (!dos && at & 6 && job != J_DEPL) { message2(nm, "fichier cach\xE9"); refuse(msg); return; }
    deja = 0;
    if (job != J_SUPPR) {
        if (!niv) {
            if (dos && dedans(es, ed)) { refuse("impossible : un dossier dans lui-m\xEAme"); return; }
            if (dedans(ed, jsrc)) { refuse("impossible : le dossier d'arriv\xE9" "e contient la source"); return; }
        }
        if (dex[niv] && !op(4, ed, t)) {
            deja = 1;
            if ((t[2] ^ at) & 0x10) { message2(nmd, dos ? "un fichier porte ce nom" : "un dossier porte ce nom"); refuse(msg); return; }
            if (!dos) {
                if (t[2] & 6) { message2(nmd, "fichier cach\xE9"); refuse(msg); return; }
                nconf++;
            }
        }
        if (dos && niveaux(ed) > 8) { refuse("impossible : plus de 8 niveaux de dossiers"); return; }
    }
    if (dos) {
        if (niv >= NIV - 2) { refuse("impossible : plus de 8 niveaux de dossiers"); return; }
        nd++;
        descend(deja);
    } else {
        nf++;
        tot += (th << 7 | tl >> 9) + ((tl & 511) != 0) + 1;
        suivante();
    }
}

/* ---- la copie d'un fichier ----
   Choix après mesure (rapport 34 §4) : le flux d'écriture du moniteur reste ouvert d'une image à l'autre, et la source est lue
   secteur par secteur, ici, comme dans medias.c : aucun flux de lecture ne reste ouvert. Tant qu'il y a un flux d'écriture, le
   noyau refuse à tous les autres d'écrire (-9), de supprimer, de renommer, et outil() : ni la source ni le dossier d'arrivée
   ne changent. À chaque reprise, mon_flux() vérifie pourtant que le flux est bien le mien, tel que je l'ai laissé. */
#define FS_CL  ((unsigned *)0x7EC8)
#define X_WON  (*(unsigned *)0x7E87)
#define W_FC   ((unsigned *)0x7ED6)
#define FS_LEN ((unsigned *)0x7ED8)

int mon_flux(void) {
    return X_WON == 1 && FS_LEN[0] == el && FS_LEN[1] == eh && (!(eh | el) || W_FC[0] == wfl && W_FC[1] == wfh);
}

void commence_copie(void) {
    int r;
    r = op(1, es, 0);
    if (r) { rate(r, es); return; }
    cll = FS_CL[0];
    clh = FS_CL[1];
    r = op(2, ed, 0);              /* rien d'écrit sous ce nom avant la fermeture : l'ancien reste entier */
    if (r) { rate(r, ed); return; }
    cls = fok = 0;
    rh = th;
    rl = tl;
    eh = el = 0;
    ph = PH_FICHIER;
}

void copie_secteur(void) {
    unsigned n;
    int r;
    if (!(rh | rl)) {
        r = apific(10, 0, 0, 0);   /* fermé juste : le nouveau fichier prend sa place */
        ph = PH_FAIT;
        if (r) { rate(r == 0x1004 || r == 0x1005 ? -7 : -8, ed); return; }
        fait++;
        avc++;
        suivante();
        return;
    }
    n = rh || rl > 512 ? 512 : rl;
    if (!secteur()) { rate(-8, es); return; }
    r = ecrire_carte(sec, 0, n);
    if (r) { rate(r == 0x1004 || r == 0x1005 ? -7 : -8, ed); return; }
    if (rl < n) rh--;
    rl -= n;
    el += n;
    if (el < n) eh++;
    wfl = W_FC[0];
    wfh = W_FC[1];
    avc++;
}

/* ---- le travail lui-même ---- */
int remplace_par(void) {           /* es prend la place du fichier ed : l'ancien n'est supprimé qu'une fois le nouveau en place */
    char tmp[PMAX], n[10];
    int i, r, t[3];
    strcpy(n, "~R0.TMP");
    for (i = 0; ; i++) {          /* un nom qui n'est pas pris : un ~Rn.TMP resté là n'est jamais touché */
        if (i == 10) return -4;
        n[2] = '0' + i;
        if (!joint(tmp, dstp, n)) return -6;
        if (op(4, tmp, t) == -1) break;
    }
    r = renomme_long(ed, tmp);
    if (r) return r;
    r = renomme_long(es, ed);
    if (r) {
        if (renomme_long(tmp, ed)) orph = n[2];   /* pas remis comme avant : le dire */
        return r;
    }
    r = op(3, tmp, 0);
    if (r) orph = n[2];
    return r;
}

void pas_travail(void) {
    int r, t[3], dos;
    if (ph == PH_FICHIER) { copie_secteur(); return; }
    r = prochain();
    if (r < 0) return;
    if (!r) {
        char s[80];
        bilan(s);
        if (colle_coupe) cnb = 0;       /* ce qui était coupé est parti */
        finit(s);
        return;
    }
    if (r == 2) {                  /* la fin d'un dossier */
        strcpy(es, srcp);
        remonte_niveau();
        if (job == J_COPIE) suivante();
        else {
            r = enleve_long(es);
            if (!r) {
                if (job == J_SUPPR) faitd++;
                if (!niv) it++;
            } else if (r == -5 && job == J_DEPL) suivante();   /* des fichiers passés y restent */
            else rate(r, es);
        }
        return;
    }
    dos = at & 0x10;
    if (job == J_SUPPR) {
        if (dos) descend(0);
        else {
            r = op(3, es, 0);
            if (r) { rate(r, es); return; }
            fait++;
            if (!niv) it++;        /* dans un dossier, les suivants ont avancé d'une place */
        }
        return;
    }
    r = op(4, ed, t);
    if (r && r != -1) { rate(r, ed); return; }
    if (!r && (t[2] ^ at) & 0x10) { rate(-4, ed); return; }
    if (dos && (job == J_COPIE || !r)) {
        if (r) {
            if ((r = cree_long(ed))) { rate(r, ed); return; }
            if (job == J_COPIE) faitd++;
        }
        descend(1);
    } else if (!r && pol != P_REMPLACER) {
        passe++;                   /* déjà là, et « Passer » */
        suivante();
    } else if (job == J_COPIE) commence_copie();
    else {
        r = r ? renomme_long(es, ed) : remplace_par();
        if (r) { rate(r, es); return; }
        fait++;
        if (!niv) it++;
    }
}

/* Un peu du travail : PART ms. */
void travaille(void) {
    int t;
    if (ph == PH_FICHIER && !mon_flux()) {
        ph = PH_FAIT;              /* ce flux n'est plus à moi : je n'y touche plus, sauf s'il porte encore ma chaîne */
        if (X_WON == 1 && W_FC[0] == wfl && W_FC[1] == wfh) fichier_op(5, 0, 0);
        rate(-9, ed);
        return;
    }
    t = ms();
    do {
        if (ph == PH_EXAMEN) pas_examen();
        else pas_travail();
    } while (job && mode != M_QUEST && (unsigned)(ms() - t) < PART);
    if (!job) return;
    dessine_bas();
    montrer(f);
}

/* Démarre le travail j sur les nit noms de bk_j, de jsrc vers jdst. */
void demande_protege(void) {
    strcpy(qtexte, prot & 1 ? "IRCHYS.IMX est le noyau d'Irchystem. Continuer ?"
                            : "/BIN contient les commandes du Terminal. Continuer ?");
    question(Q_PROT);
}

int protege(char *nom) {
    if (!strcmp(nom, "IRCHYS.IMX")) return 1;
    return !strcmp(nom, "BIN") ? 2 : 0;
}

void demarre_travail(int j) {
    int i;
    job = j;
    ph = 0;
    pol = confirme = fermeture = prot = orph = 0;
    if (j == J_SUPPR) colle_coupe = 0;
    fait = faitd = passe = 0;
    if (version() >= 0x0B01) arret(ARRET_RETIENS);
    if (libre_et == 1) libre_et = -1;
    if (j != J_COPIE && !jsrc[1])
        for (i = 0; i < nit; i++) {
            lire_banque(bk_j, i * TE, ent, NNOM);
            prot |= protege(ent);
        }
    if (prot) demande_protege();
    else examine();
}

/* ---- les réponses ---- */
void repond(int k) {
    mode = M_NORM;
    if (qui == Q_ARRET) {
        if (!k) {
            fermeture = 1;
            arrete(0);
        } else {
            fermeture = 0;
            if (version() >= 0x0B01) arret(ARRET_ANNULE);
            if (version() >= 0x0B01) arret(ARRET_RETIENS);
        }
    } else if (k == n_rep() - 1) {
        job = ph = 0;
        finit("annul\xE9");
    } else if (qui == Q_PROT) {
        prot &= prot - 1;
        if (prot) demande_protege();
        else if (job == J_RENOMME) applique_nom();
        else examine();
    } else if (qui == Q_SUPPR) {
        confirme = 1;
        examine();                 /* on recompte : ce qui est supprimé est ce qui a été dit */
    } else {
        pol = k ? P_PASSER : P_REMPLACER;
        lance_travail();
    }
}

void ferme(void) {
    if (job && ph && ph != PH_EXAMEN) {
        fermeture = 2;
        strcpy(qtexte, "Un travail est en cours. L'arr\xEAter et fermer ?");
        question(Q_ARRET);
        redessine();
    } else quitter(0);
}

/* ---- Copier, Couper, Coller, Supprimer ---- */

void retient(int coupe) {
    int i;
    char s[60];
    for (i = cnb = 0; i < ne; i++) if (sel[i]) {
        ent_lit(i, ent);
        ecrire_banque(bk_p, cnb++ * TE, ent, NNOM);
    }
    strcpy(csrc, ici);
    ccoupe = coupe;
    cat(compte(s, cnb, "\xE9l\xE9ment"), coupe ? " \xE0 d\xE9placer" : " \xE0 copier");
    message(s);
}

void colle(void) {
    int i;
    if (ccoupe && !strcmp(csrc, ici)) { message("d\xE9j\xE0 dans ce dossier"); return; }
    for (i = 0; i < cnb; i++) {
        lire_banque(bk_p, i * TE, ent, NNOM);
        ecrire_banque(bk_j, i * TE, ent, NNOM);
    }
    nit = cnb;
    strcpy(jsrc, csrc);
    strcpy(jdst, ici);
    colle_coupe = ccoupe;
    demarre_travail(ccoupe ? J_DEPL : J_COPIE);
}

void prend_choix(void) {           /* les noms choisis deviennent ceux du travail */
    int i;
    for (i = nit = 0; i < ne; i++) if (sel[i]) {
        ent_lit(i, ent);
        ecrire_banque(bk_j, nit++ * TE, ent, NNOM);
    }
    strcpy(jsrc, ici);
}

void supprime(void) {
    prend_choix();
    strcpy(jdst, ici);
    demarre_travail(J_SUPPR);
}

/* ---- Renommer et nouveau dossier : le nom s'écrit sur la ligne ---- */
void renomme(void) {
    ren = premier_sel();
    ent_lit(ren, ent);
    strcpy(vieux, ent);
    strcpy(saisie, ent);
    pos = strlen(saisie);
    montre_ligne(ren);
    cur = ancre = ren;
    mode = M_NOM;
}

void nouveau(void) {
    ren = -1;
    saisie[0] = pos = 0;
    haut = 0;
    mode = M_NOM;
}

int nom_bon(char *s) {             /* un nom 8.3 permis (comme fa_nom83 du noyau) */
    int i, j, p;
    j = p = 0;
    for (i = 0; s[i]; i++) {
        if (s[i] == '.') {
            if (p || !j) return 0;
            p = 1;
            j = 0;
            continue;
        }
        if (interdit(s[i]) || j == (p ? 3 : 8)) return 0;
        j++;
    }
    return j;
}

void applique_nom(void) {          /* « saisie » devient le nom de « vieux » */
    char de[PMAX], vers[PMAX];
    int r, i;
    job = 0;
    if (version() >= 0x0B01) arret(ARRET_LAISSE);
    if (!joint(de, ici, vieux) || !joint(vers, ici, saisie)) { message("chemin trop long"); return; }
    r = renomme_long(de, vers);
    if (r) message_erreur(vieux, r);
    relit();
    i = cherche_nom(r ? vieux : saisie);
    if (i >= 0) choisit_seul(i);
    compte_libre();
}

void valide_nom(void) {
    char p[PMAX];
    int r, t[3], i;
    if (!nom_bon(saisie)) {        /* 8.3 : dire la règle, sauf si l'état dit déjà quel caractère est refusé */
        for (i = 0; saisie[i] && !interdit(saisie[i]); i++) ;
        message(saisie[i] || !i ? "nom invalide" : "nom invalide : 8 lettres, puis .ABC (3 au plus)");
        return;
    }
    if (!joint(p, ici, saisie)) { message("chemin trop long"); return; }
    if (ren >= 0 && !strcmp(saisie, vieux)) { mode = M_NORM; return; }
    if (op(4, p, t) != -1) { message2(saisie, "existe d\xE9j\xE0"); return; }
    mode = M_NORM;
    if (ren < 0) {
        r = cree_long(p);
        if (r) message_erreur(saisie, r);
        relit();
        i = cherche_nom(saisie);
        if (i >= 0) choisit_seul(i);
        compte_libre();
    } else {
        prot = !ici[1] ? protege(vieux) : 0;
        if (prot) {
            job = J_RENOMME;
            ph = 0;
            demande_protege();
        } else applique_nom();
    }
}

void saisit(int c, int mods) {
    int n;
    n = strlen(saisie);
    if (c == T_ECHAP) mode = M_NORM;
    else if (c == T_ENTREE) valide_nom();
    else if (!saisie_touche(saisie, &pos, c) && !(mods & 0x11) && c >= 32 && c < 256) {
        if (interdit(c) || n >= 12) texte_refus(c);   /* écrit quand même : on le voit, et Entrée dira « nom invalide » */
        if (n >= 12) return;
        if (c >= 'a' && c <= 'z') c -= 32;
        saisie_met(saisie, &pos, c);
    }
    if (mode == M_NOM && c != T_ENTREE)        /* tant que le champ garde un caractère interdit, l'état le dit */
        for (n = 0; saisie[n]; n++) if (interdit(saisie[n])) { texte_refus(saisie[n]); break; }
}

void lance(char *prog, char *nom) {
    int t[3], r;
    if (op(4, prog, t)) { message3(prog + 1, " introuvable"); return; }
    if (changer_dossier(ici)) { message("chemin trop long"); return; }
    r = lancer_avec(prog, nom, 0);
    changer_dossier("/");
    if (r < 0) message3("plus de place pour ", prog + 1);
}

void ouvre(int i) {
    char p[PMAX], nom[16];
    int g, t[3];
    if (i < 0 || i >= ne) return;
    ent_lit(i, ent);
    g = ent_genre(ent);
    strcpy(nom, ent);
    if (!joint(p, ici, nom)) { message("chemin trop long"); return; }
    if (op(4, p, t) || (t[2] & 0x10) != (ent[13] & 0x10)) { message2(nom, "introuvable"); relit(); return; }
    if (g == G_DOSSIER) entre(p);
    else if (egal_ext(nom, "IRX")) {
        if (!strcmp(ici, "/BIN")) message2(nom, "se lance depuis le Terminal");
        else if (strlen(p) > COURT) message("chemin trop long");
        else lance(p, "");
    } else if (g == G_TEXTE) lance("/EDIT.IRX", nom);
    else if (g == G_IMAGE) lance(egal_ext(nom, "BMP") ? "/IMAGES.IRX" : egal_ext(nom, "WAV") ? "/MUSIQUE.IRX" : "/MEDIAS.IRX", nom);
    else if (g == G_OBJET) lance(egal_ext(nom, "OBJ") && op(4, "/VOIR.IRX", t) ? "/MODELE.IRX" : "/VOIR.IRX", nom);
    else message3("pas de programme pour ", nom);
}

/* ---- souris et clavier ---- */
int ligne_a(int x, int y) {        /* l'entrée sous (x, y), ou -1 */
    int k;
    if (x < 0 || x >= L - 12 || y < YL || y >= YL + RH * NR) return -1;
    k = haut + (y - YL) / RH;
    return k < ne ? k : -1;
}

int ctrl_tenu(void) { return tenue(0x170) || tenue(0x174); }
int maj_tenue(void) { return tenue(0x171) || tenue(0x175); }

void action(int b) {
    if (!peut(b)) return;
    if (b == B_OUVRIR) ouvre(premier_sel());
    else if (b == B_COPIER || b == B_COUPER) retient(b == B_COUPER);
    else if (b == B_COLLER) colle();
    else if (b == B_RENOMMER) renomme();
    else if (b == B_SUPPR) supprime();
    else nouveau();
}

void clic_liste(int i, int x, int y) {
    int d;
    d = i >= 0 && i == clic_i && (unsigned)(ms() - clic_t) < 400;
    clic_i = i;
    clic_t = ms();
    if (ctrl_tenu()) {
        clic_i = -1;
        if (i >= 0) {
            sel[i] = !sel[i];
            cur = ancre = i;
        }
    } else if (maj_tenue()) {
        clic_i = -1;
        if (i >= 0) jusque(i);
    } else if (i < 0) {
        vide_sel();
        cur = ancre = -1;
    } else if (d) {
        clic_i = -1;
        ouvre(i);
    } else {
        gl = 1;
        gl_x = x;
        gl_y = y;
        gl_i = i;
        gl_seul = sel[i];          /* déjà choisie : le choix reste, pour pouvoir le glisser entier */
        if (!gl_seul) choisit_seul(i);
    }
}

/* Ce que vise le pointeur : la ligne d'un dossier, -2 « ^ », -1 rien. */
int vise(int x, int y) {
    int i;
    if (x >= 0 && x < 22 && y >= 0 && y < YL) return ici[1] ? -2 : -1;
    i = ligne_a(x, y);
    if (i < 0) return -1;
    ent_lit(i, ent);
    if (ent_genre(ent) != G_DOSSIER || sel[i] && nsel() == 1) return -1;
    return i;
}

void dit_glisser(void) {
    gl_ctrl = ctrl_tenu();
    texte_glisser(cible_g, gl_ctrl);
    redessine();
}

void fin_glisser(void) {
    gl = 0;
    cible_g = -1;
    msg[0] = 0;
}

void glisse(int x, int y) {
    int c;
    if (gl == 1) {
        if (abs(x - gl_x) <= 4 && abs(y - gl_y) <= 4) return;
        gl = 2;
        clic_i = -1;
    }
    c = vise(x, y);
    if (c == cible_g && msg[0] && gl_ctrl == ctrl_tenu()) return;
    cible_g = c;
    dit_glisser();
}

void lache(void) {
    int c, copie_la;
    char p[PMAX];
    if (!gl) return;
    c = cible_g;
    if (gl == 1) {
        if (gl_seul) choisit_seul(gl_i);
        gl = 0;
        redessine();
        return;
    }
    copie_la = ctrl_tenu();
    fin_glisser();
    if (c == -1) { redessine(); return; }
    strcpy(p, ici);
    if (c == -2) parent(p);
    else {
        ent_lit(c, ent);
        if (!joint(p, ici, ent)) { message("chemin trop long"); redessine(); return; }
    }
    prend_choix();
    strcpy(jdst, p);
    colle_coupe = 0;
    demarre_travail(copie_la ? J_COPIE : J_DEPL);
    redessine();
}

void appui(int x, int y) {
    int a, h;
    gl = 0;
    cible_g = -1;
    msg[0] = 0;
    if (mode == M_QUEST) {
        a = reponse_a(x, y);
        if (a >= 0) repond(a);
    } else if (job) {
        if (y >= H - 25 && y < H - 3 && x >= L - 82 && x < L - 6) arrete(0);
    } else if (mode == M_NOM) {
        mode = M_NORM;             /* un clic ailleurs : on abandonne le nom */
    } else if (y < YL) {
        if (x >= 2 && x < 22 && y >= 2 && y < 19) remonte();
    } else if (y < H - BAS) {
        if (x >= L - 12) {         /* l'ascenseur : une page */
            h = ascenseur(&a);
            if (y < a) haut -= NR;
            else if (y >= a + h) haut += NR;
            cale();
        } else clic_liste(ligne_a(x, y), x, y);
    } else {
        a = bouton_a(x, y);
        if (a >= 0) action(a);
    }
    redessine();
}

void va(int i, int mods) {         /* au clavier */
    if (!ne) return;
    if (i >= ne) i = ne - 1;
    if (i < 0) i = 0;
    if (mods & 0x22) jusque(i);
    else choisit_seul(i);
}

void touche(int c, int mods) {
    int i;
    if (gl == 2) {                 /* pendant qu'on glisse : Échap seulement */
        if (c == T_ECHAP) {
            fin_glisser();
            redessine();
        }
        return;
    }
    gl = 0;
    msg[0] = 0;
    if (mode == M_QUEST) {
        if (c >= 'A' && c <= 'Z') c += 32;
        if (c == T_ECHAP || c == T_ENTREE) repond(n_rep() - 1);
        else if (qui == Q_SUPPR) { if (c == 's') repond(0); else if (c == 'a') repond(1); }
        else if (qui == Q_REMPL) { if (c == 'r') repond(0); else if (c == 'p') repond(1); else if (c == 'a') repond(2); }
        else if (qui == Q_PROT) { if (c == 'c') repond(0); else if (c == 'a') repond(1); }
        else { if (c == 'a') repond(0); else if (c == 'c') repond(1); }
    } else if (job) {
        if (c == T_ECHAP) arrete(0);
    } else if (mode == M_NOM) saisit(c, mods);
    else if (mods & 0x11) {
        if (c >= 'A' && c <= 'Z') c += 32;
        if (c == 'a') {
            for (i = 0; i < ne; i++) sel[i] = 1;
        } else if (c == 'c' && peut(B_COPIER)) retient(0);
        else if (c == 'x' && peut(B_COUPER)) retient(1);
        else if (c == 'v' && peut(B_COLLER)) colle();
    } else if (c == K_F2) { if (peut(B_RENOMMER)) renomme(); }
    else if (c == T_SUPPR) { if (peut(B_SUPPR)) supprime(); }
    else if (c == K_F7) nouveau();
    else if (c == T_HAUT) va(cur - 1, mods);
    else if (c == T_BAS) va(cur + 1, mods);
    else if (c == T_PGHAUT) va(cur - NR, mods);
    else if (c == T_PGBAS) va(cur + NR, mods);
    else if (c == T_DEBUT) va(0, mods);
    else if (c == T_FIN) va(ne - 1, mods);
    else if (c == T_ENTREE) { if (nsel() == 1) ouvre(premier_sel()); }
    else if (c == T_ARRIERE) remonte();
    else if (c == K_F5) { relit(); compte_libre(); }
    redessine();
}

void redessine(void) {
    dessine();
    montrer(f);
}

void molette(int n) {
    int h;
    if (mode == M_NOM || gl) return;
    h = haut;
    haut -= 3 * n;
    cale();
    if (h == haut) return;
    dessine_liste();
    montrer(f);
}

void depart(void) {                /* le dossier de l'argument, sinon le courant */
    char a[PMAX];
    int i;
    a[0] = 0;
    lire_arguments(a, 64);
    for (i = 0; a[i]; i++) if (a[i] >= 'a' && a[i] <= 'z') a[i] -= 32;
    while (i && a[i - 1] == ' ') a[--i] = 0;
    if (a[0] && changer_dossier(a)) message2(a, "dossier introuvable");
    dossier_courant(ici, PMAX);
    changer_dossier("/");
}

/* FICHIERS.BK2 -> banque(0) (rapport 16 §2) ; 0 : bon, 1 : absent, 2 : fabriqué pour un autre FICHIERS.IRX */
extern int _ldata[];               /* __ldata : la fin de mon code et de mes constantes */
int charge(void) {
    int k, n, *p;
    if (fichier_op(1, "/FICHIERS.BK2", 0) && fichier_op(1, "FICHIERS.BK2", 0)) return 1;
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

/* L'étirement (rapport 30 §2, version 0x0F01) : les fonctions 63 et 64 de la table, qu'irx.h ne connaît pas encore.
   Essayé avec le noyau qui les a : agrandir, puis réduire au minimum (440 x 200). */
enum { TAILLE_ = 10 };
void etirable_(int fen, int lmin, int hmin) {
    void (*p)(int, int, int);
    p = *(int *)(0x1040 + 63);
    p(fen, lmin, hmin);
}

void repetition_(int fen, int oui) {   /* la fonction 69 : une touche tenue se répète (rapport 05 §6), même raison */
    int (*p)(int, int);
    p = *(int *)(0x1040 + 69);
    p(fen, oui);
}

int redimensionner_(int fen, int large, int haut_) {
    int (*p)(int, int, int);
    p = *(int *)(0x1040 + 64);
    return p(fen, large, haut_);
}

void taille(int large, int h) {
    if (!redimensionner_(f, large, h)) return;
    L = large;
    H = h;
    NR = (H - YL - BAS) / RH;
    if (gl) fin_glisser();
    cale();
    redessine();
}

int main(void) {
    struct evt e;
    int t;
    if (version() < 0x0D01) return 1;
    bk_e = banque(1);
    bk_p = banque(2);
    bk_j = banque(3);
    bk_x = banque(4);
    if (bk_x < 0) return 1;
    L = L0; H = H0; NR = 17;
    cur = ancre = clic_i = cible_g = -1;
    t = charge();
    if (t) {
        f = fenetre("Fichiers", L, H);
        if (f < 0) return 1;
        effacer(f, BLANC);
        texte(f, 8, 8, t == 1 ? "FICHIERS.BK2 introuvable." : "FICHIERS.BK2 ne va pas : copier les deux.", NOIR, TRANSPARENT);
        montrer(f);
        while (evenement(f, &e) != FERMER) ;
        return 2;
    }
    depart();
    f = fenetre("Fichiers", L, H);
    if (f < 0) return 1;
    if (version() >= 0x0F01) etirable_(f, L0, 200);
    if (version() >= 0x0F04) repetition_(f, 1);
    lit_dossier();
    compte_libre();
    redessine();
    for (;;) {
        /* Les IMAGE font avancer le travail, le compte de la place et le mot du glisser : on les demande d'après l'état, ici
           seulement, pour qu'aucun geste (étirer pendant une copie, par exemple) ne puisse les couper et figer un travail. */
        images(f, job || gl == 2 || libre_et == 1);
        t = evenement(f, &e);
        if (t == FERMER) ferme();
        else if (t == APPUI) { if (e.boutons == B_GAUCHE) appui(e.x, e.y); }
        else if (t == BOUGE) { if (gl && e.boutons & B_GAUCHE) glisse(e.x, e.y); }
        else if (t == LACHE) { if (e.boutons == B_GAUCHE) lache(); }
        else if (t == TOUCHE) touche(e.touche, e.mods);
        else if (t == TAILLE_) taille(e.x, e.y);
        else if (t == MOLETTE) molette(e.touche);
        else if (t == IMAGE) {
            if (job) { if (mode != M_QUEST) travaille(); }
            else {
                if (gl == 2 && gl_ctrl != ctrl_tenu()) dit_glisser();
                if (libre_et == 1) avance_libre();
            }
        }
    }
    return 0;
}
