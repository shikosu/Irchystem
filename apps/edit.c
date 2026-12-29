/* edit.c : EDIT.IRX et EDIT.BK2, l'éditeur de texte d'Irchystem (rapports 08 §5 et 35). Lancé par « edit FICHIER ».

   ---- Ce qu'on voit ----
   La fenêtre : zone utile de 648 x 500 à l'ouverture ; elle s'étire, jamais sous 328 x 132. Fond BLANC, caractères de 8 x 16.
   Le caractère (c, l) est en x = 4 + 8 c, y = 2 + 16 l. Colonnes : (large - 8) / 8, 160 au plus (80 à l'ouverture). Rangées :
   (haut - 18) / 16 (30 à l'ouverture). En bas, la ligne d'état : bande GRIS de y = haut - 16 à haut, texte NOIR en x = 4.
   Curseur : pavé NOIR de 8 x 15, le caractère dessous en BLANC. Ligne plus longue que la fenêtre : tout le texte se décale de
   40 colonnes quand le curseur sort à droite, et revient quand il sort à gauche. Une tabulation du fichier occupe une case.
   Sélection : BLANC sur BLEU (0x29FB), la case entière (8 x 16) ; une fin de ligne prise : une case de plus au bout de la ligne.

   Couleurs (RGB565), F8 les enlève ou les remet (« couleurs : non », « couleurs : oui ») :
     NOIR    0x0000   le reste, et tout dans les autres fichiers
     0x0014  bleu foncé    les 32 mots du C (auto break case char const continue default do double else enum extern float for
                           goto if int long register return short signed sizeof static struct switch typedef union unsigned void
                           volatile while)
     0xA000  rouge sombre  "chaînes" et 'caractères', guillemets compris ; \x y est sauté ; non fermée : jusqu'au bout de la ligne
     0x0320  vert sombre   commentaires : de la barre-étoile à l'étoile-barre (sur plusieurs lignes), et // jusqu'au bout
     0x8010  violet        « # » premier signe de sa ligne, les blancs qui suivent et le mot (la directive)
     0x8A20  brun          un nombre : un chiffre puis lettres, chiffres, _ et points
   Pour .C et .H tout cela ; pour .S et .ASM : commentaires depuis « ; » et chaînes ; hors d'eux, noir.

   La ligne d'état : « NOM  ligne L/N  col C », puis, avec une sélection, deux espaces et « K choisis » (fins de ligne comptées ;
   60000 au plus). Le message est calé à droite (colonne colonnes - longueur), au moins deux espaces après ; s'il n'y tient pas
   dans une fenêtre de moins de 80 colonnes, il est seul. Questions, à la place de tout, suivies de « _ » :
   « Chercher : », « Aller à la ligne : », « remplacer : », « par : » (chacune avec une espace après les deux points).

   Les messages : « nouveau fichier », « il manque le nom du fichier », « trop grand : ligne N », « c'est un dossier »,
   « nom invalide », « erreur de la carte SD », « pas assez de banques », « il faut Irchystem 0x0F01 ou plus »,
   « enregistré : N lignes », « erreur : carte pleine », « erreur : nom invalide », « erreur : occupé », « erreur : carte SD »,
   « Enregistrer ? o / n / Échap », « rien à annuler », « rien à refaire », « trop gros pour être annulé », « copié »,
   « ligne copiée », « trop long pour le presse-papiers », « presse-papiers vide », « ligne trop longue »,
   « ligne pleine (255 caractères) », « plein (832 lignes) », « rien à chercher », « pas trouvé », « remplacer ? o / n / t / Échap »,
   « N remplacés » (suivi de « ; ligne trop longue » ou « ; trop gros pour être annulé »), « F5 : seulement un fichier .C »,
   « NOM.IRX fait », « CC.IMX introuvable », « AS.IMX introuvable », « NOM.IRX lancé », « NOM.IRX : impossible », « pas d'erreur ».

   ---- Les choix (là où le rapport 35 ne tranche pas) ----
   Actions : la frappe d'affilée (40 caractères au plus, les 4 espaces de Tab comptés, « } » compris) ; Entrée est une action à
   elle seule ; les Retour arrière et Suppr d'affilée ; chaque Ctrl+K, coupe, collage, Tab sur des lignes choisies ; chaque « o »
   d'un remplacement, et tout le « t ». Toute autre touche, un clic, finit la suite ; la molette non. Refaire : le curseur va à la
   fin du dernier texte remis. Après Entrée : le retrait (limité à la colonne du curseur), plus 4 si le dernier signe avant le
   curseur est « { ». « } » quand il n'y a que des blancs avant lui : une tabulation ou jusqu'à 4 espaces de moins.
   Ctrl+K coupe la ligne du curseur même avec une sélection, et abandonne celle-ci. Ctrl+X et Ctrl+C sans sélection prennent la
   ligne et sa fin ; Ctrl+V la remet au-dessus de la ligne du curseur (sans sélection, et si le presse-papiers n'a pas changé).
   Tab sur des lignes choisies : la ligne où la sélection finit en colonne 0 n'est pas prise ; les lignes vides le sont.
   Double clic (400 ms, même case) : le mot (lettres, chiffres, _, lettres accentuées).
   Chercher : la sélection d'une ligne (40 au plus) est déjà écrite dans la question, on la corrige au Retour arrière ; Maj+F3 :
   vers le haut ; les deux font le tour. Ctrl+R remplace depuis le curseur (ou le début de la sélection), va au bout du fichier
   puis reprend au début jusqu'au point de départ ; l'occurrence proposée est choisie (en BLEU), le curseur à son début ;
   « par : » vide efface. F4 reprend à la première erreur après la dernière. F1 : la liste des touches, une touche la referme.

   ---- Où est le texte (rapport 35 §1) ----
   Dans les banques en plus du programme, banque(0) à banque(12) : une ligne par case de 128 mots, 64 cases par banque, donc 832
   lignes. Une case est la suite d'octets « longueur, caractères 1 à 255 », deux par mot, le premier dans l'octet bas.
   num[0 .. nl - 1] donne la case de chaque ligne, dans l'ordre, num[nl .. 831] les cases libres : insérer une ligne décale num[],
   aucune ligne n'est recopiée. La ligne en cours d'édition est dans lg[] (le cache de la ligne lgy), dépliée.
   banque(13) : le code de la banque 2 (rapport 16 : questions, fichier, compiler, couleurs), puis, à partir du mot JDEB, le
   journal des actions annulables (4 352 mots).

   Règle d'irx.h : pas d'evenement() avec un fichier ouvert. Le fichier est lu en entier avant la boucle et écrit en entier d'un coup. */
#include "irx.h"
#include "banques.h"
#include "arret.h"
#include "plus.h"

#define G
#include "edit/vars.h"
#include "edit/appels.h"
#include "edit/commun.c"

/* propres à la banque 1 */
int emb[128];                      /* une case, à deux caractères par mot */
char rb[LCMAX + 1];                /* les colonnes visibles d'une ligne */
int queue[256];                    /* la fin de la ligne coupée par une modification */
int fy, fx;                        /* où finit le texte mesuré par fin_source() */
/* le journal (rapport 35 §2), de jbas (la plus ancienne action) à jpos (la fin de ce qui est fait) puis jfin (la fin de ce qu'on peut
   refaire) : des places dans un anneau de JN mots, au mot JDEB de banque(13) (la place = le compteur modulo JN). Un enregistrement :
   genre (1 : premier de son action, 2 : ancien texte à l'envers), numéro d'action, ligne, colonne, caractères d'avant, d'après,
   curseur d'avant (ligne, colonne), l'ancien texte, le nouveau (deux caractères par mot), sa longueur totale. */
unsigned jact, dr, ja;
int dh[JH];                        /* l'en-tête du dernier enregistrement écrit (en dr) */
int jw[64], jwk, jwn;              /* écriture d'un texte dans le journal */
int nfr, perdu;
int vsel;                          /* 1 : l'écran montre une sélection */
/* « commence dans un commentaire » est le bit 15 de num[y]. Il est juste pour les lignes 0 à sale ; de sale_fin à la fin, les lignes
   n'ont pas changé et leurs bits se suivent encore : dès qu'un bit recalculé à partir de là est le même, tout le reste l'est aussi. */
int sale, sale_fin;
int recolore;                      /* 1 : une ligne visible a changé de couleur sans avoir changé de texte */
int differe;                       /* 1 : les autres rangées restent à redessiner (on attend l'IMAGE demandée) */
int coul[6] = { NOIR, 0x0014, 0xA000, 0x0320, 0x8010, 0x8A20 };   /* noir, bleu foncé, rouge sombre, vert sombre, violet, brun */
int glisse, gmx, gmy, gtic;        /* 1 : on sélectionne à la souris ; la dernière place du pointeur */
int dms, dly, dlx;                 /* le dernier clic, pour le double clic */
int pp_ligne;                      /* 1 : j'ai copié des lignes entières sans sélection ; pp_n, pp_somme : le presse-papiers d'alors */
int pp_n, pp_somme;

int bornes(void);
void changees(int y1, int y2);
void fin_glisse(void);

#include "edit/texte.c"

/* ---- le dessin ---- */
void rangee(int r) {               /* dessine la rangée r ; le curseur si c'est la sienne */
    int x, y, i, j, n, c, e, p, a, b, k, *s, l;
    char t[2];
    l = y0 + r;
    n = 0;
    s = lg;
    if (l < nl) {
        if (l != lgy) { lis(num[l] & CASE, tp); s = tp; }
        n = s[0];
    }
    k = typ && couleurs && n;
    if (k) colorie(s, num[l] >> 15 & 1, 1);
    for (i = 0; i < LC; i++) {
        c = x0 + i < n ? s[x0 + i + 1] : ' ';
        rb[i] = c < 32 ? ' ' : c;
    }
    rb[LC] = 0;
    a = b = 0;                     /* les colonnes choisies, en blanc sur BLEU ; une fin de ligne prise : une case de plus */
    if (vsel && l >= sy1 && l <= sy2) {
        a = (l == sy1 ? sx1 : 0) - x0;
        b = (l == sy2 ? sx2 : n + 1) - x0;
    }
    y = YT + 16 * r;
    for (i = 0; i < LC; i = j) {   /* un texte() par suite de même encre et de même papier (l'encre d'un blanc ne compte pas) */
        p = i >= a && i < b;
        e = p ? BLANC : k && x0 + i < n ? coul[teinte[x0 + i]] : NOIR;
        for (j = i + 1; j < LC; j++) {
            if ((j >= a && j < b) != p) break;
            if (!p && k && rb[j] != ' ' && (x0 + j < n ? coul[teinte[x0 + j]] : NOIR) != e) break;
        }
        c = rb[j];
        rb[j] = 0;
        texte(f, XT + 8 * i, y, rb + i, e, p ? BLEU : BLANC);
        rb[j] = c;
    }
    if (l == cy) {
        x = XT + 8 * (cx - x0);
        t[0] = rb[cx - x0];
        t[1] = 0;
        rect(f, x, y, 8, 15, NOIR);
        texte(f, x, y, t, BLANC, TRANSPARENT);
    }
}

void pose(char *b, int c, char *s) {
    while (*s && c < LC) b[c++] = *s++;
}

void barre(void) {                 /* la ligne d'état */
    char b[LCMAX + 1], ti[120], *p;
    int i, n, c, col;
    col = -1;
    for (i = 0; i < LC; i++) b[i] = ' ';
    b[LC] = 0;
    if (mode >= M_CHERCHE && mode <= M_PAR) {
        p = cat(ti, mode == M_CHERCHE ? "Chercher : " : mode == M_LIGNE ? "Aller \xE0 la ligne : " : mode == M_REMPL ? "remplacer : " : "par : ");
        cat(p, sais);
        pose(b, 0, ti);
        i = strlen(sais);
        if (curs >= i) b[strlen(ti)] = '_';
        else col = strlen(ti) - i + curs;          /* le curseur dans le texte : un trait mince, plus bas */
    } else {
        p = cat(ti, nom[0] ? nom : "-");
        p = cat(p, "  ligne ");
        p = catn(p, cy + 1);
        p = cat(p, "/");
        p = catn(p, nl);
        p = cat(p, "  col ");
        p = catn(p, cx + 1);
        if (bornes()) {
            p = cat(p, "  ");
            p = catn(p, compte(sy1, sx1, sy2, sx2));
            cat(p, " choisis");
        }
        pose(b, 0, ti);
        n = strlen(mes);
        c = LC - n;
        if (c < strlen(ti) + 2) {
            c = strlen(ti) + 2;
            if (c + n > LC && LC < 80) { for (i = 0; i < LC; i++) b[i] = ' '; c = 0; }   /* fenêtre étroite : le message seul */
        }
        pose(b, c, mes);
    }
    rect(f, 0, yetat, large, 16, GRIS);
    texte(f, XT, yetat, b, NOIR, GRIS);
    if (col >= 0) rect(f, XT + 8 * col, yetat, 1, 16, NOIR);
}

int defile(void) {                 /* la vue suit le curseur ; 1 si elle a bougé */
    int a, b;
    a = x0;
    b = y0;
    while (cx >= x0 + LC) x0 += DEC;
    while (cx < x0) x0 -= DEC;
    if (cy < y0) y0 = cy;
    if (cy >= y0 + HL) y0 = cy - HL + 1;
    return a != x0 || b != y0;
}

/* L'arrêt d'Irchystem attend un texte modifié (rapport 11 §5) : la marque suit modif, au même moment que l'étoile du titre, donc
   avant de rendre la main. Un noyau d'avant 0x0B01 n'a pas la fonction 59. */
/* ---- F1 : la liste des touches ---- */
void dit(int r, char *s) { if (r < HL) texte(f, XT, YT + 16 * r, s, NOIR, BLANC); }

void aide(void) {
    effacer(f, BLANC);
    dit(0, "Touches de l'\xE9" "diteur (une touche referme cette liste)");
    dit(2, "fl\xE8" "ches, D\xE9" "but, Fin, Page   se d\xE9placer ; Ctrl+D\xE9" "but, Ctrl+Fin : tout le texte");
    dit(3, "Maj + d\xE9placement, Ctrl+A    choisir (souris : glisser, double clic, Maj+clic)");
    dit(4, "Ctrl+C, Ctrl+X, Ctrl+V       copier, couper, coller (sans choix : la ligne)");
    dit(5, "Ctrl+K                       couper la ligne (plusieurs de suite s'ajoutent)");
    dit(6, "Ctrl+Z, Ctrl+Y               annuler, refaire (refaire : aussi Ctrl+Maj+Z)");
    dit(7, "Tab, Maj+Tab                 d\xE9" "caler les lignes choisies de 4 espaces");
    dit(8, "Ctrl+F, F3, Maj+F3           chercher, le suivant, le pr\xE9" "c\xE9" "dent");
    dit(9, "Ctrl+R                       remplacer (o oui, n non, t tout, \xC9" "chap)");
    dit(10, "Ctrl+G                       aller \xE0 la ligne");
    dit(11, "Ctrl+S ou F2                 enregistrer");
    dit(12, "Ctrl+Q ou F10                quitter");
    dit(13, "F5, F4, F6                   compiler un .C, erreur suivante, lancer ; Maj+F6 : d\xE9" "boguer");
    dit(14, "F8                           couleurs, oui ou non");
}

void etire(int l, int h) {         /* l'événement TAILLE (rapport 30 §2) : la fenêtre change si le noyau le peut */
    int m;
    if (!redimensionner(f, l, h)) return;
    large = l;
    haut = h;
    LC = (l - 2 * XT) / 8;
    if (LC > LCMAX) LC = LCMAX;
    HL = (h - 16 - YT) / 16;
    yetat = h - 16;
    m = nl > HL ? nl - HL : 0;
    if (y0 > m) y0 = m;
    x0 = 0;
    libre_vue = 0;
    tout = 1;
}

void marque(int quoi) { if (version() >= 0x0B01) arret(quoi); }

void titre_fenetre(void) {
    char t[72];
    cat(cat(t, nom[0] ? nom : "EDIT"), modif ? " *" : "");
    titre(f, t);
    tmod = modif;
    marque(modif ? ARRET_RETIENS : ARRET_LAISSE);
}

void affiche(void) {
    int r, a, b, choix;
    if (mode == M_AIDE) {
        aide();
        barre();
        montrer(f);
        tout = 1;
        return;
    }
    if (differe) {
        differe = 0;
        tout = 1;
        if (!glisse) images(f, 0);
    }
    if (!libre_vue && defile()) tout = 1;
    if (typ == 1 && couleurs) assure(y0 + HL - 1);
    if (recolore && !tout && cy >= y0 && cy < y0 + HL) {   /* la touche d'abord : sa rangée paraît, le reste à l'image d'après */
        recolore = 0;
        differe = 1;
        images(f, 1);
        rangee(cy - y0);
        barre();
        if (modif != tmod) titre_fenetre();
        montrer(f);
        return;
    }
    if (recolore) tout = 1;
    recolore = 0;
    choix = bornes();
    if (!choix && vsel) tout = 1;
    vsel = choix;
    if (tout) for (r = 0; r < HL; r++) rangee(r);
    else {
        a = ancien;
        b = cy - y0;
        if (a > b) { a = b; b = ancien; }
        for (r = 0; r < HL; r++)   /* avec une sélection, tout ce que le curseur a traversé */
            if (r == a || r == b || (choix && r > a && r < b)) rangee(r);
    }
    barre();
    if (modif != tmod) titre_fenetre();
    montrer(f);
    tout = 0;
}

/* ---- se déplacer ---- */
void vertical(int d) {             /* d lignes plus bas (ou plus haut) */
    int n;
    cy += d;
    if (cy < 0) cy = 0;
    if (cy >= nl) cy = nl - 1;
    n = longueur(cy);
    if (cx > n) cx = n;
}

void gauche(void) {
    if (cx) cx--;
    else if (cy) { cy--; cx = longueur(cy); }
}

void droite(void) {
    if (cx < longueur(cy)) cx++;
    else if (cy < nl - 1) { cy++; cx = 0; }
}

void page(int d) {                 /* PgHaut, PgBas : 30 lignes */
    int m;
    y0 += d * HL;
    m = nl > HL ? nl - HL : 0;
    if (y0 > m) y0 = m;
    if (y0 < 0) y0 = 0;
    vertical(d * HL);
    tout = 1;
}

int molette(int n) {               /* n crans : la vue bouge de 3 n lignes, pas le curseur (rapport 13 §3) ; 1 si elle a bougé */
    int v, m;
    if (mode) return 0;
    m = nl > HL ? nl - HL : 0;
    if (m < y0) m = y0;            /* après des lignes enlevées à la fin, la vue peut être plus bas que la dernière page */
    v = y0 - 3 * n;
    if (v > m) v = m;
    if (v < 0) v = 0;
    if (v == y0) return 0;
    y0 = v;
    libre_vue = tout = 1;
    return 1;
}

void va_ligne(int n) {             /* le début de la ligne n (à partir de 1) */
    if (n > nl) n = nl;
    if (n < 1) n = 1;
    cy = n - 1;
    cx = 0;
}

/* ---- la sélection ---- */
int bornes(void) {                 /* 1 s'il y a des caractères choisis : de (sy1, sx1) à (sy2, sx2) */
    if (!sel || (ay == cy && ax == cx)) return 0;
    if (ay < cy || (ay == cy && ax < cx)) { sy1 = ay; sx1 = ax; sy2 = cy; sx2 = cx; }
    else { sy1 = cy; sx1 = cx; sy2 = ay; sx2 = ax; }
    return 1;
}

void passage(int y1, int x1, int y2, int x2) { py1 = y1; px1 = x1; py2 = y2; px2 = x2; }

void passage_choisi(void) {        /* la sélection, sinon le curseur */
    if (bornes()) passage(sy1, sx1, sy2, sx2);
    else passage(cy, cx, cy, cx);
}

int efface_choix(void) {           /* la sélection effacée ; 0 s'il n'y en a pas */
    if (!bornes()) return 0;
    ferme();
    passage_choisi();
    src_mem(ajout, 0);
    modifie(G_AUTRE);
    return 1;
}

void etend(int maj) {              /* avant un déplacement : Maj étend la sélection, sinon elle est abandonnée */
    if (!maj) sel = 0;
    else if (!sel) { sel = 1; ay = cy; ax = cx; }
}

void tout_choisir(void) {
    sel = 1;
    ay = ax = 0;
    cy = nl - 1;
    cx = longueur(cy);
}

/* ---- les touches qui modifient ---- */
void retire_retrait(void) {        /* « } » premier sur sa ligne : le passage commence 4 espaces (ou une tabulation) plus tôt */
    int i, k;
    charge(py1);
    for (i = 1; i <= px1; i++) if (lg[i] != ' ' && lg[i] != 9) return;
    if (px1 && lg[px1] == 9) px1--;
    else for (k = 0; k < 4 && px1 && lg[px1] == ' '; k++) px1--;
}

void frappe(int *t, int n) {       /* des caractères tapés (à la place de la sélection) */
    passage_choisi();
    if (t[0] == '}') retire_retrait();
    src_mem(t, n);
    modifie(G_FRAPPE);
}

void insere(int c) { ajout[0] = c; frappe(ajout, 1); }

void efface_un(int y1, int x1, int y2, int x2, int genre) {
    passage(y1, x1, y2, x2);
    src_mem(ajout, 0);
    modifie(genre);
}

void arriere(void) {
    if (efface_choix()) return;
    if (cx) efface_un(cy, cx - 1, cy, cx, G_ARRIERE);
    else if (cy) efface_un(cy - 1, longueur(cy - 1), cy, 0, G_ARRIERE);
}

void suppr(void) {
    if (efface_choix()) return;
    if (cx < longueur(cy)) efface_un(cy, cx, cy, cx + 1, G_SUPPR);
    else if (cy < nl - 1) efface_un(cy, cx, cy + 1, 0, G_SUPPR);
}

void entree(void) {                /* coupe la ligne au curseur, avec le retrait de la ligne */
    int n, k;
    passage_choisi();
    charge(py1);
    ajout[0] = 10;
    for (n = 0; n < px1 && (lg[n + 1] == ' ' || lg[n + 1] == 9); n++) ajout[n + 1] = lg[n + 1];
    for (k = px1; k > 0 && (lg[k] == ' ' || lg[k] == 9); k--) ;
    if (k && lg[k] == '{') for (k = 0; k < 4; k++) ajout[++n] = ' ';    /* après « { » : 4 de plus */
    src_mem(ajout, n + 1);
    modifie(G_AUTRE);
}

#include "edit/copier.c"

/* ---- le clavier ---- */
void ctrl(int t, int encore, int maj) {   /* Ctrl + t */
    if (t >= 'A' && t <= 'Z') t += 32;
    tout = 1;
    if (t == T_DEBUT || t == T_FIN) etend(maj);
    else if (t == 'z' || t == 'y') sel = 0;
    if (t == 's') enregistre();
    else if (t == 'q') quitte();
    else if (t == 'f') ouvre_invite(M_CHERCHE);
    else if (t == 'r') ouvre_invite(M_REMPL);
    else if (t == 'g') ouvre_invite(M_LIGNE);
    else if (t == 'a') tout_choisir();
    else if (t == 'k') { coupe(encore); suite = 1; }
    else if (t == 'x') coupe_choix();
    else if (t == 'c') copier();
    else if (t == 'v') colle_pp();
    else if (t == 'z') { if (maj) refait(); else annule(); }
    else if (t == 'y') refait();
    else if (t == T_DEBUT) cy = cx = 0;
    else if (t == T_FIN) { cy = nl - 1; cx = longueur(cy); }
}

void simple(int t, int maj) {      /* une touche sans Ctrl */
    if (t == 0x12B) t = T_TAB;     /* Maj+Tab, Maj+Entrée, Maj+Retour arrière : le moniteur n'a pas de caractère pour eux */
    if (t == 0x128) t = T_ENTREE;
    if (t == 0x12A) t = T_ARRIERE;
    if (t >= T_DEBUT && t <= T_HAUT && t != T_SUPPR) {
        if (!maj && (t == T_GAUCHE || t == T_DROITE) && bornes()) {   /* la sélection : au début, ou à la fin */
            cy = t == T_GAUCHE ? sy1 : sy2;
            cx = t == T_GAUCHE ? sx1 : sx2;
            sel = 0;
            return;
        }
        etend(maj);
    }
    if (t == T_GAUCHE) gauche();
    else if (t == T_DROITE) droite();
    else if (t == T_HAUT) vertical(-1);
    else if (t == T_BAS) vertical(1);
    else if (t == T_DEBUT) cx = 0;
    else if (t == T_FIN) cx = longueur(cy);
    else if (t == T_PGHAUT) page(-1);
    else if (t == T_PGBAS) page(1);
    else if (t == T_ENTREE) entree();
    else if (t == T_ARRIERE) arriere();
    else if (t == T_SUPPR) suppr();
    else if (t == T_TAB && bornes()) decale(maj);
    else if (t == T_TAB) { ajout[0] = ajout[1] = ajout[2] = ajout[3] = ' '; frappe(ajout, 4); }
    else if (t == K_F1) mode = M_AIDE;
    else if (t == K_F2) enregistre();
    else if (t == K_F10) quitte();
    else if (t == K_F3) { suivant(maj ? -1 : 1); tout = 1; }
    else if (t == K_F4) { erreur_suivante(); tout = 1; }
    else if (t == K_F5) compile();
    else if (t == K_F6) lance(maj);
    else if (t == K_F8) { couleurs = !couleurs; msg(couleurs ? "couleurs : oui" : "couleurs : non"); tout = 1; }
    else if (t >= 32 && t < 256 && t != 127) insere(t);
}

void clavier(int t, int mods) {
    int k;
    if (mode == M_FIN) quitter(1);
    if (glisse) fin_glisse();      /* une touche pendant qu'on glisse : la sélection en reste là */
    if (libre_vue) {               /* après la molette : la vue revient d'abord sur le curseur */
        libre_vue = 0;
        if (defile()) tout = 1;
    }
    k = suite;
    suite = 0;
    if (mode == M_QUIT) { reponse(t); return; }
    if (mode == M_AIDE) { mode = M_NORM; effacer(f, BLANC); tout = 1; return; }   /* la liste déborde des colonnes du texte */
    if (mode) { mes[0] = 0; saisie(t); tout = 1; return; }
    mes[0] = 0;
    if (mods & 0x99 || !(t >= 32 && t < 256 && t != 127 || t == T_TAB || t == T_ARRIERE || t == T_SUPPR || t == 0x12A || t == 0x12B)) ferme();   /* d'affilée : seuls la frappe et l'effacement */
    if (mods & 0x11) ctrl(t, k, mods & 0x22);
    else if (!(mods & 0x88)) simple(t, mods & 0x22);
}

int lettre(int c) {                /* un caractère de mot, pour le double clic */
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || (c >= 192 && c != 215 && c != 247);
}

int choisit_mot(void) {            /* le mot sous le curseur ; 0 s'il n'y en a pas */
    int a, b;
    charge(cy);
    for (a = cx; a > 0 && lettre(lg[a]); a--) ;
    for (b = cx; b < lg[0] && lettre(lg[b + 1]); b++) ;
    if (a == b) return 0;
    sel = 1;
    ay = cy;
    ax = a;
    cx = b;
    return 1;
}

void vise(int x, int y) {          /* le curseur sous le point (x, y) de la fenêtre, dans la vue */
    int c, n;
    cy = y < YT ? y0 : y0 + (y - YT) / 16;
    if (cy >= y0 + HL) cy = y0 + HL - 1;
    if (cy >= nl) cy = nl - 1;
    if (cy < 0) cy = 0;
    c = x < XT ? x0 : x0 + (x - XT) / 8;
    n = longueur(cy);
    cx = c < n ? c : n;
}

void clic(int x, int y) {          /* bouton gauche enfoncé : place le curseur ; Maj : étend ; deux fois : le mot */
    int maj, t, l, c;
    if (mode || y >= yetat) return;
    libre_vue = 0;                 /* le curseur vient dans la vue affichée : pas de saut */
    suite = 0;
    mes[0] = 0;
    ferme();
    tout = 1;
    maj = tenue(MAJ_G) || tenue(MAJ_D);
    t = ms();
    l = (y - YT) / 16;             /* la case de l'écran : le premier clic a pu faire défiler la vue */
    c = (x - XT) / 8;
    if (!maj && dly == l && dlx == c && (unsigned)(t - dms) < DOUBLE) {
        dly = -1;
        choisit_mot();             /* le curseur est celui du premier clic ; hors d'un mot : rien de plus */
        return;
    }
    dly = l;
    dlx = c;
    dms = t;
    if (maj && !sel) { sel = 1; ay = cy; ax = cx; }
    vise(x, y);
    if (!maj) { sel = 1; ay = cy; ax = cx; }
    glisse = 1;
    gmx = x;
    gmy = y;
}

void fin_glisse(void) {
    glisse = 0;
    images(f, 0);
}

void tire(int x, int y) {          /* le pointeur bouge, bouton tenu ; au-dessus ou au-dessous du texte, IMAGE fait défiler */
    gmx = x;
    gmy = y;
    images(f, y < YT || y >= yetat);
    vise(x, y);
}

int defile_glisse(void) {          /* une image sur deux ; 1 si la vue a bougé */
    int n;
    if (++gtic & 1) return 0;
    if (gmy < YT) { if (!y0) return 0; y0--; }
    else if (gmy >= yetat) { if (y0 + HL >= nl) return 0; y0++; }
    else return 0;
    vise(gmx, gmy);
    tout = 1;
    return 1;
}

void init_vide(void) {             /* un texte d'une ligne vide */
    nl = 1;
    tp[0] = tp[1] = 0;
    ecris(num[0], tp);
    lgy = -1;
}

extern int _ldata[];               /* __ldata : la fin de mon code et de mes constantes */

/* EDIT.BK2, la deuxième banque de code (rapport 16 §2), au début de banque(13). 0 : bonne ; 1 : absente ; 2 : fabriquée pour un
   autre EDIT.IRX (son premier mot n'est pas la somme de mon code). À la racine, sinon dans le dossier courant. */
int charge_bk2(void) {
    int k, n, *p;
    if (fichier_op(1, "/EDIT.BK2", 0) && fichier_op(1, "EDIT.BK2", 0)) return 1;
    if (apific(7, &n, 0, 1) || !nbfic) return 1;                   /* son mot d'adresse */
    for (k = 0; !apific(7, sortie, 0, 800) && nbfic; k += n) {     /* sortie[] ne sert pas encore */
        n = nbfic;
        if (n > JDEB - k) return 2;
        ecrire_banque(bk[13], k, sortie, n);
    }
    lire_banque(bk[13], 0, &n, 1);
    for (p = (int *)0xC000; p != _ldata; p++) n -= *p;
    return k && !n ? 0 : 2;
}

int sans_bk2(int i) {              /* rien ne peut marcher : le dire, et attendre « Fermer » ou une touche */
    struct evt e;
    int t;
    effacer(f, BLANC);
    texte(f, XT, YT, i == 1 ? "EDIT.BK2 absent de la carte." : "EDIT.BK2 est fait pour un autre EDIT.IRX.", NOIR, BLANC);
    texte(f, XT, YT + 16, "Copie EDIT.IRX et EDIT.BK2 ensemble \xE0 la racine de la carte.", NOIR, BLANC);
    montrer(f);
    do t = evenement(f, &e); while (t != FERMER && t != TOUCHE);
    return 1;
}

void raz_fichier(void) { necrire = erfic = 0; }

int main(void) {
    struct evt e;
    char a[64], *p;
    int i, t, r;
    large = LARGE;
    haut = HAUT;
    LC = 80;
    HL = 30;
    yetat = HAUT - 16;
    lgy = errpos = -1;
    couleurs = 1;
    sale = 0;
    for (i = 0; i < 14; i++) bk[i] = banque(i);
    for (i = 0; i < NLMAX; i++) num[i] = i;
    a[0] = 0;
    lire_arguments(a, 64);
    for (p = a; *p == ' '; p++) ;
    for (i = 0; *p && *p != ' ' && i < 63; i++, p++) nom[i] = *p >= 'a' && *p <= 'z' ? *p - 32 : *p;
    nom[i] = 0;
    for (r = i; r > 0 && nom[r] != '.' && nom[r] != '/'; r--) ;
    if (!strcmp(nom + r, ".C") || !strcmp(nom + r, ".H")) typ = 1;
    else if (!strcmp(nom + r, ".S") || !strcmp(nom + r, ".ASM")) typ = 2;
    f = fenetre(nom[0] ? nom : "EDIT", LARGE, HAUT);
    if (f < 0) return 1;
    titre_fenetre();
    effacer(f, BLANC);
    if (version() >= 0x0F01) etirable(f, LMIN, HMIN);
    repetition(f, 1);
    if (version() < 0x0F01) { msg("il faut Irchystem 0x0F01 ou plus"); mode = M_FIN; }
    else if (bk[13] < 0) { msg("pas assez de banques"); mode = M_FIN; }
    else if ((r = charge_bk2())) return sans_bk2(r);
    else if (!nom[0]) { msg("il manque le nom du fichier"); mode = M_FIN; }
    else {
        init_vide();
        r = lit_fichier();
        sale_fin = nl;
        if (r < 0) mode = M_FIN;
        else if (r > 0) msg("nouveau fichier");
        if (r || !nl) init_vide();
    }
    if (mode) init_vide();
    tout = 1;
    affiche();
    for (;;) {
        t = evenement(f, &e);
        ancien = cy - y0;
        if (t == FERMER) quitte();
        else if (t == TOUCHE) clavier(e.touche, e.mods);
        else if (t == APPUI && e.boutons == B_GAUCHE) clic(e.x, e.y);
        else if (t == BOUGE && glisse) {
            if (e.boutons & B_GAUCHE) tire(e.x, e.y); else { fin_glisse(); continue; }
        } else if (t == LACHE && glisse && e.boutons == B_GAUCHE) { fin_glisse(); continue; }
        else if (t == IMAGE && glisse) { if (!defile_glisse()) continue; }
        else if (t == TAILLE) etire(e.x, e.y);
        else if (t == IMAGE && differe) ;   /* le reste du dessin */
        else if (t != MOLETTE || !molette(e.touche)) continue;
        affiche();
    }
}
