/* debug.c : DEBUG.IRX et DEBUG.BK2, le débogueur d'Irchystem (rapport 38). « debug NOM [arguments] »

   NOM : un programme .IRX d'une seule banque de code, avec ou sans extension (.IRX, .C et .SYM sont enlevés), depuis le dossier courant ou
   par son chemin. NOM.SYM et les sources sont lus à côté de lui ; ils viennent de « ccd NOM.C ». Le débogueur interprète le programme
   (debug/interp.s) ; ses appels au noyau sont vraiment faits, avec sa mémoire et sa pile en place (debug/pont.s, debug/servir.c).

   ---- La fenêtre ---- (tout en pixels de la zone utile ; police 8 x 16)
   Titre « Débogueur : NOM ». 816 x 544 à l'ouverture, étirable, 640 x 384 au moins. L, H = largeur, hauteur ; HL = (H - 168) / 16 lignes de
   source (23) ; YB = 22 + 16 HL.
     y = 0 à 21           la barre : sept boutons de 17 px de haut à partir de (4, 2), 4 px entre deux, larges de 8 px par caractère + 8 :
                          « F5 Continuer », « F6 Arrêter », « F10 Ligne », « F11 Entrer », « Maj+F11 Sortir », « F9 Point », « Maj+F5 Refaire ».
                          Noir : il sert maintenant ; SOMBRE : non. Un clic vaut la touche.
     y = 22 à YB - 1      à gauche, le source, rangées de 16 px, x < L - 280 : marge grise de 56 px (un carré plein de 10 x 10 en x = 4, y + 3,
                          s'il y a un point d'arrêt : ROUGE, ou ORANGE s'il a une condition ou un compte ; le numéro de ligne, cadré à
                          droite sur 4 caractères, en x = 16 : blanc sur BLEU pour la ligne choisie), puis le texte en x = 60, noir sur
                          blanc. La ligne où le programme est arrêté est sur fond JAUNE ; si on a choisi une fonction appelante, la
                          ligne de son appel est sur fond PALE.
                          À droite (x = L - 276, 34 caractères) : « Registres » (titre blanc sur SOMBRE en y = 22), quatre rangées en
                          y = 38, deux par rangée (l'autre en x + 136) : « R1 0005 5 » (hexadécimal, puis décimal signé), « PC C12F » ;
                          « Variables » (titre en y = 102), puis une par rangée à partir de y = 118 : « NOM = valeur », d'abord les choisies,
                          dans l'ordre où on les a ajoutées, puis les locales que voit la fonction choisie.
     y = YB               à gauche (x = 4, 34 caractères), « Appels », sept rangées à partir de YB + 16 : « fac, ligne 8 », la fonction en
                          cours d'abord ; « fac » sans source, « 0xC123 » sans symboles. La choisie est en blanc sur BLEU.
                          À droite (x = 285, (L - 289) / 8 caractères), « Messages », les sept derniers de 40 : BLEU ce que dit le
                          débogueur, ROUGE une faute, noir ce que le programme écrit par putchar(), puts() et printf(). Un message trop
                          long prend plusieurs rangées, coupé au dernier blanc.
     y = H - 17           la ligne d'état, noir sur gris : « arrêté ligne 12 de NOM.C », « arrêté dans strcmp » (pas de source ici),
                          « le programme tourne (F6 : l'arrêter) », « le programme attend son entrée (F6 : l'arrêter) », « programme fini : Maj+F5 pour recommencer », « rien à déboguer » ; pendant le
                          chargement, « chargement : NOM.SYM 45 % ». Pendant une
                          saisie, sur fond blanc : la question, ce qu'on a tapé, et « _ ».
   Couleurs (RGB565) : GRIS, SOMBRE, CLAIR, BLEU d'irx.h ; ROUGE 0xD000, ORANGE 0xFC00, JAUNE 0xFFEC, PALE 0xE73C.
   Une valeur (variable ou registre) est en ROUGE quand elle n'est pas celle de l'arrêt d'avant ; la variable choisie est en blanc sur BLEU,
   ou en ROUGE sur JAUNE si elle vient de changer.

   ---- Les touches ---- (celles d'une fenêtre qui a le clavier ; F6 marche aussi quand c'est la fenêtre du programme)
   F5 continuer ; F6 arrêter tout de suite ; F10 ligne suivante ; F11 entrer dans la fonction ; Maj+F11 en sortir ; Maj+F5 recommencer
   (les points d'arrêt et les variables choisies restent). Au départ, le programme est arrêté sur la première ligne de main.
   F9 met ou enlève un point d'arrêt sur la ligne choisie, ou sur la première qui a du code après elle ; un clic dans la marge aussi.
   Maj+F9, ou un clic droit sur la ligne : sa condition, « condition (i == 5), ou nombre de passages : » ; « EXPR == nombre », != < > <= >=, ou un
   nombre N : s'arrêter à partir du N-ième passage ; vide : aucune. 16 points d'arrêt au plus.
   Haut, Bas : choisir une ligne ; Page haut, Page bas, molette : défiler ; Gauche, Droite : colonnes ; F7 : le fichier suivant.
   Un caractère : commence « variable à suivre : », Entrée l'ajoute (12 au plus, 27 caractères) : i, t[3], t[i], *p, p->x, a.b[2], (*p).x.
   Une variable choisie (clic) : Entrée, = ou un second clic, « NOM = » : changer sa valeur (12, -3, 0x1F, 'A', une autre variable) ; F2 :
   décimal, hexadécimal, caractère (une locale devient d'abord une variable suivie) ; Suppr : ne plus la suivre. Échap : abandonner.
   Un clic dans « Appels » choisit la fonction : son source, ses variables.
   Valeurs : int 12, unsigned 12, char 65 'A', char * 0xA010 "texte", autre pointeur 0xA010, tableau de char "texte", tableau {1, 2}, struct {1, "a"},
   pointeur de fonction 0xC0EE fac. Une locale jamais écrite vaut -23131 (0xA5A5). « NOM ? » : pas de variable de ce nom ici ;
   « ? pas un pointeur », « ? champ inconnu », « ? mal écrit », « ? hors de la mémoire ».

   ---- Les messages ---- (OU = « , ligne N de FIC.C, dans FONCTION » ; dans une bibliothèque, « , dans strcmp » d'abord ; sans symboles, « , en 0xC123 »)
   « point d'arrêt » OU ; « arrêté » OU (F6) ; « programme fini, code N ».
   Fautes, en ROUGE : « division par zéro » OU ; « accès à 0xXXXX » OU ; « pile pleine » OU ; « saut à 0xXXXX » OU ;
   « BANK0 = N : pas une banque du programme » OU ; « deuxième banque de code : pas sous le débogueur » OU ;
   « outil() ou plein() : pas sous le débogueur » OU ; « banque(N) : sous le débogueur, banque(0) à banque(3) seulement » OU ;
   « condition impossible à calculer » OU.
   Au départ : « NOM : introuvable (NOM.IRX) », « NOM : ce n'est pas un programme .IRX ordinaire », « NOM a une deuxième banque de code : pas sous
   le débogueur », « NOM.SYM : absent ; ccd NOM.C le fabrique », « NOM.SYM n'est pas celui de ce programme : ccd NOM.C le refait »,
   « NOM.SYM est illisible ou sans lignes : ccd NOM.C le refait » (dans ces trois cas, on débogue sans symboles), « FIC.C :
   introuvable », « trop de symboles ou de lignes : la suite manque ». NOM est chaque fois
   le nom donné. Un noyau trop ancien : « Il faut Irchystem 0x0F03 ou plus. », sur fond blanc, et une touche ferme.

   Le code est dans deux banques (rapport 16). Ici, la banque 1 : la fenêtre, les touches, les appels au noyau à la place du programme. */
#include "irx.h"
#include "plus.h"
#include "arret.h"
#include "banques.h"
#include "saisie.h"
#define G
#include "debug/vars.h"
#include "debug/appels.h"
#include "debug/commun.c"

enum { K_F2 = 0x13B, K_F5 = 0x13E, K_F6, K_F7, K_F8, K_F9, K_F10, K_F11, MAJ = 0x22 };
int f;                             /* ma fenêtre */
int img;                           /* 1 : images(f, 1) est demandé */
int change_msg;                    /* le programme a écrit : les messages sont à redessiner */
struct evt gar[NGARDE];            /* les événements de ses fenêtres qu'il n'attendait pas */
int ngar;
char dos[64];                      /* le dossier courant du départ : le programme a pu en changer */
extern int _ldata[];               /* __ldata : la fin de mon code et de mes constantes */

void arrete(int r, int d);
void defile(int n);
#include "debug/ecran.c"
#include "debug/servir.c"

/* ---- s'arrêter, repartir ---- */
void titre_fen(void) {
    char t[80];
    cat(cat(t, "D\xE9" "bogueur : "), nom);
    titre(f, t);
}
char *raisons[] = { "", "point d'arr\xEAt", "", "", "", "division par z\xE9ro", "acc\xE8s \xE0 0x", "pile pleine", "saut \xE0 0x", "BANK0 = ",
                    "deuxi\xE8me banque de code : pas sous le d\xE9" "bogueur", "programme fini, code ", "arr\xEAt\xE9",
                    "outil() ou plein() : pas sous le d\xE9" "bogueur", "banque(", "", "condition impossible \xE0 calculer" };

void ou_ca(char *p) {              /* « , ligne 12 de CALC.C, dans calcule » : la première fonction qui a une ligne, en partant du bas */
    int k, l;
    for (k = 0; k < napp && !ligne_de(apc[k]); k++) ;
    if (k == napp) { cath(cat(p, ", en 0x"), pc); return; }
    if (k) { nom_fonction(apc[0]); p = cat(cat(p, ", dans "), txt); }
    l = nom_fonction(apc[k]);
    p = catn(cat(p, ", ligne "), l & 0x1FFF);
    cat(cat(cat(cat(p, " de "), fnom[(l >> 13 & 7) - 1]), ", dans "), txt);
}

void arrete(int r, int d) {        /* le programme s'arrête : r = X_..., d = le détail (adresse, code de fin...) */
    char t[160], *p;
    int k;
    raison = r;
    info = d;
    etat = r == X_FIN ? FINI : ARRETE;
    releve();
    p = cat(t, raisons[r]);
    if (r == X_ACCES || r == X_SAUT) p = cath(p, d);
    if (r == X_FIN) { if (d < 0) p = cat(p, "-"); catn(p, d < 0 ? -d : d); }
    if (r == X_BANQUE) p = cat(catn(p, d), " : pas une banque du programme");
    if (r == X_BANQUES) p = cat(catn(p, d), ") : sous le d\xE9" "bogueur, banque(0) \xE0 banque(3) seulement");
    if (r != X_FIN) ou_ca(p);
    if (r != X_LIGNE) dit(t, r == X_FIN || r == X_POINT || r == X_ARRET ? BLEU : ROUGE);
    if (r == X_FIN) fin_prog();
    for (k = rrouge = 0; k < 8; k++) { rrouge |= (reg[k] != vreg[k]) << k; vreg[k] = reg[k]; }
    nouveau = 1;
    adeb = 0;
    montre_ent = 0;
    if (r != X_FIN) {
        for (k = 0; k < napp - 1 && !ligne_de(apc[k]); k++) ;      /* on montre la première fonction qui a un source */
        if (!ligne_de(apc[k])) k = 0;
        choisi = k;
        if ((curl = ligne_de(apc[k]))) va_voir(curl);
    }
    passer_devant(f);              /* ma fenêtre devant, avec le clavier (rien si l'on regarde un autre bureau) */
}

void repart(int quoi) {            /* F5 : 0 ; un pas : 1 ligne, 2 entrer, 3 sortir, 4 jusqu'à main */
    if (etat != ARRETE) return;
    if (quoi) debut_pas(quoi); else saute = 1;
    etat = MARCHE;
}
void recommence(void) {
    if (etat == RIEN) return;
    if (etat != FINI) { etat = ARRETE; fin_prog(); }
    changer_dossier(dos);
    depart();
    etat = ARRETE;
    if (avecsym) repart(4); else arrete(X_LIGNE, 0);
}

/* ---- commandes ---- */
void bascule_en(int l) {
    int r;
    if (!l || !avecsym) return;
    r = bascule(l);
    if (!r) dit("pas de code \xE0 partir de cette ligne", BLEU);
    if (r == -1) dit("d\xE9j\xE0 16 points d'arr\xEAt", BLEU);
    if (r > 0 || r < -2) { curl = r; va_voir(r); }
}

void demande(int quoi, char *titre_, char *debut) {
    saisie = quoi;
    curs = 99;
    cat(cat(invite, titre_), quoi == S_VAL ? " = " : " : ");
    cat(sais, debut);
}

void nom_choisi(void) {            /* l'expression de la rangée choisie, dans ex ; "" : aucune */
    ex[0] = 0;
    if (vsel < 0) return;
    if (vsel < nvoir) strcpy(ex, voir[vsel]);
    else { locales(); if (vsel - nvoir < nvl) { val_loc(vsel - nvoir, 0); strcpy(ex, txt); } }
}

void ajoute_var(char *s) {
    if (nvoir == NVOIR) { dit("d\xE9j\xE0 12 variables choisies", BLEU); return; }
    strcpy(voir[nvoir], s);
    vmode[nvoir++] = 0;
    vsel = vdeb = nvoir - 1;
}

/* ---- départ ---- */
void etire(struct evt *e) { if (redimensionner(f, e->x, e->y)) { large = e->x; haut = e->y; mesure(); } }

unsigned tsouffle;                 /* le début de ce tour */
/* Pendant le chargement (banque 2) : au bout de 60 ms de travail, l'avancement est montré et la main rendue une image. Mon fichier est peut-être
   encore ouvert, contre la règle d'irx.h : si un autre programme lit la carte pendant ce temps, il prend le flux de lecture du moniteur. Son
   état (0x7E80 à 0x7E86, rapport 05 §14) est donc gardé, puis remis : l'op 7 relit son secteur à chaque appel, la lecture reprend où elle en
   était. Un programme qui suit la règle n'a, lui, aucun fichier ouvert à ce moment ; le Terminal, qui ne la suit pas, contrôle une somme. */
void souffle(int pct) {
    struct evt e;
    int i, m[7], *flux;
    if ((unsigned)(ms() - tsouffle) < 60) return;
    flux = (int *)0x7E80;
    for (i = 0; i < 7; i++) m[i] = flux[i];
    avance_c = pct;
    etat_bas();
    montrer(f);
    images(f, 1);
    do {
        i = evenement(f, &e);
        if (i == FERMER) quitter(0);
        if (i == TAILLE) { etire(&e); affiche(1); }
    } while (i != IMAGE);
    images(f, img = 0);
    tsouffle = ms();
    for (i = 0; i < 7; i++) flux[i] = m[i];
}

int charge_bk2(void) {             /* DEBUG.BK2 : 0, 1 absent, 2 fait pour un autre DEBUG.IRX */
    int k, n, *p;
    if (fichier_op(1, "/DEBUG.BK2", 0) && fichier_op(1, "DEBUG.BK2", 0)) return 1;
    if (apific(7, &n, 0, 1) || !nbfic) return 1;
    for (k = 0; !apific(7, tamp, 0, 256) && nbfic; k += n) {
        n = nbfic;
        if (n > 8192 - k) return 2;
        ecrire_banque(bk[B_CODE2], k, tamp, n);
    }
    lire_banque(bk[B_CODE2], 0, &n, 1);
    for (p = (int *)0xC000; p != _ldata; p++) n -= *p;
    return k && !n ? 0 : 2;
}

char *refus[] = { "", " : introuvable (", " : ce n'est pas un programme .IRX ordinaire",
                  " a une deuxi\xE8me banque de code : pas sous le d\xE9" "bogueur" };

void prepare(void) {               /* charge tout ce qui porte ce nom */
    char t[200], *p;
    int r;
    if (!nom[0]) { demande(S_PROG, "programme \xE0 d\xE9" "boguer (NOM arguments)", ""); return; }
    dossier_courant(dos, 64);
    avance_c = 0;
    cat(chemin, nom);
    affiche(1);
    if ((r = charge_prog())) {
        avance_c = -1;
        p = cat(cat(t, nom), refus[r]);
        if (r == 1) cat(cat(p, nom), ".IRX)");
        dit(t, ROUGE);
        return;
    }
    r = charge_sym();
    p = cat(t, nom);
    if (r) {
        p = cat(p, r == 1 ? ".SYM : absent ; ccd " : r == 2 ? ".SYM n'est pas celui de ce programme : ccd " : ".SYM est illisible ou sans lignes : ccd ");
        cat(cat(p, nom), r == 1 ? ".C le fabrique" : ".C le refait");
        dit(t, r == 1 ? BLEU : ROUGE);
    }
    if (!r && (r = charge_src()) >= 0) { cat(cat(t, fnom[r]), " : introuvable"); dit(t, ROUGE); }
    if (trop) dit("trop de symboles ou de lignes : la suite manque", ROUGE);
    tsouffle = ms() - 60;          /* la suite dans un nouveau tour */
    souffle(100);
    avance_c = -1;
    etat = FINI;
    recommence();
}

void lit_args(char *p) {           /* « NOM[.IRX|.C] arguments » */
    int i, k;
    for (; *p == ' '; p++) ;
    for (i = k = 0; *p && *p != ' '; p++) {
        nom[i++] = *p >= 'a' && *p <= 'z' ? *p - 32 : *p;
        if (*p == '/') k = 0;
        if (*p == '.' && !k) k = i;
    }
    nom[k ? k - 1 : i] = 0;
    while (*p == ' ') p++;
    strcpy(args, p);
}

void valide(void) {                /* Entrée dans la ligne de saisie */
    int q, k, r;
    char *p;
    q = saisie;
    saisie = 0;
    for (p = sais; *p == ' '; p++) ;
    if (q == S_VAR) { if (*p) ajoute_var(p); }
    else if (q == S_PROG) {
        lit_args(p);
        prepare();
        titre_fen();
    }
    else if (q == S_VAL) {
        if (!*p) return;
        nom_choisi();              /* (ex a servi au dessin depuis) */
        strcpy(txt, p);
        r = change();
        if (r) dit(r == 4 ? "valeur mal \xE9" "crite" : r == 1 ? "nom inconnu" : errval[r] + 3, BLEU);
    } else if ((k = point_en(curl)) >= 0) {
        ptn[k] = ptc[k] = pte[k][0] = 0;
        r = 1;
        for (q = 0; p[q]; q++) if (p[q] < '0' || p[q] > '9') r = 0;
        if (*p && r) ptn[k] = atoi(p);
        else if (*p) strcpy(pte[k], p);
    }
}

void touche(int t, int mods) {
    int maj, n, k;
    char s[2];
    maj = mods & MAJ;
    if (saisie) {
        n = strlen(sais);
        if (t == T_ENTREE) valide();
        else if (t == T_ECHAP) saisie = 0;
        else {
            if (curs > n) curs = n;
            if (!saisie_touche(sais, &curs, t) && t >= 32 && t < 256 && n < (saisie == S_COND ? NCOND - 1 : NEXP - 1)) saisie_met(sais, &curs, t);
        }
        return;
    }
    if (t == K_F5 && maj) recommence();
    else if (t == K_F5) repart(0);
    else if (t == K_F6) { f6_vu = 0; if (etat == MARCHE) arrete(X_ARRET, 0); }
    else if (t == K_F10) repart(1);
    else if (t == K_F11) repart(maj ? 3 : 2);
    else if (t == K_F9 && maj) {
        if (point_en(curl) < 0) bascule_en(curl);
        if ((k = point_en(curl)) >= 0) {
            if (ptn[k]) catn(txt, ptn[k]); else strcpy(txt, pte[k]);
            demande(S_COND, "condition (i == 5), ou nombre de passages", txt);
        }
    } else if (t == K_F9) bascule_en(curl);
    else if (t == K_F7) { if (nfic) { if (++vfic == nfic) vfic = 0; vy = 1; vx = 0; } }
    else if (t == K_F2 && vsel >= 0) {
        nom_choisi();
        if (vsel >= nvoir) ajoute_var(ex);
        if (vsel < nvoir && ++vmode[vsel] == 3) vmode[vsel] = 0;
    } else if (t == T_SUPPR && vsel >= 0 && vsel < nvoir) {
        for (k = vsel; k < nvoir - 1; k++) { strcpy(voir[k], voir[k + 1]); vmode[k] = vmode[k + 1]; }
        nvoir--;
        vsel = -1;
    } else if (t == T_ENTREE || t == '=') {
        nom_choisi();
        if (ex[0] && etat == ARRETE) demande(S_VAL, ex, "");
    } else if (t == T_HAUT || t == T_BAS) {
        if (!curl) curl = vfic + 1 << 13 | vy;
        n = (curl & 0x1FFF) + (t == T_BAS ? 1 : -1);
        if ((curl >> 13 & 7) - 1 == vfic && n >= 1 && n <= flig[vfic]) curl = curl & 0xE000 | n;
        if (n < vy && n > 0) vy = n;
        if (n >= vy + HL) vy = n - HL + 1;
    } else if (t == T_PGHAUT) defile(-HL);
    else if (t == T_PGBAS) defile(HL);
    else if (t == T_GAUCHE) vx = vx > 8 ? vx - 8 : 0;
    else if (t == T_DROITE) { if (vx < 120) vx += 8; }
    else if (t > 32 && t < 256 && !(mods & 0x11)) {
        s[0] = t;
        s[1] = 0;
        demande(S_VAR, "variable \xE0 suivre", s);
    }
}

void defile(int n) {
    int m;
    if (!nfic) return;
    m = flig[vfic] - HL + 1;
    vy += n;
    if (vy > m) vy = m;
    if (vy < 1) vy = 1;
}

void clic(struct evt *e) {
    int l, k;
    char t[NEXP + NVAL + 4];
    if (e->y < HB) {
        k = bouton(e->x);
        if (k) touche(k & 0x3FFF, k & 0x4000 ? MAJ : 0);
        return;
    }
    if (e->x < large - CD && e->y < ybas) {        /* le source : la marge pose un point d'arrêt, le texte choisit la ligne */
        l = vy + (e->y - HB >> 4);
        if (!nfic || l > flig[vfic]) return;
        curl = vfic + 1 << 13 | l;
        if (e->boutons == B_DROIT) touche(K_F9, MAJ);
        else if (e->x < MARGE) bascule_en(curl);
        return;
    }
    if (e->y < ybas) {
        k = vdeb + (e->y - HB - 96 >> 4);
        if (e->y < HB + 96) return;
        if (k == vsel) { touche(T_ENTREE, 0); return; }            /* un second clic sur la même : changer sa valeur */
        vsel = k < nvoir + (etat == ARRETE ? locales() : 0) ? k : -1;
        nom_choisi();
        if (!ex[0] || etat != ARRETE || val_expr(k < nvoir ? vmode[k] : 0) || strlen(ex) + strlen(val) + 3 <= ND) return;
        cat(cat(cat(t, ex), " = "), val);          /* trop long pour la colonne : en entier dans les messages */
        dit(t, BLEU);
        return;
    }
    k = adeb + (e->y - ybas - 16 >> 4);
    if (e->x < CD && e->y >= ybas + 16 && e->y < ybas + 16 + 16 * NB && k < napp && etat == ARRETE) {
        choisi = k;
        if ((l = ligne_de(apc[k]))) { curl = l; va_voir(l); }
    }
}

void molette(struct evt *e) {
    int n;
    n = e->touche;
    if (e->y >= ybas) {
        if (e->x < CD) { adeb -= n; return; }
        mvue += n;
        if (mvue > mnb - NB) mvue = mnb - NB;
        if (mvue < 0) mvue = 0;
    } else if (e->x < large - CD) defile(-3 * n);
    else vdeb -= n;
}

int main(void) {
    struct evt e;
    int i, t, r;
    for (i = 0; i < 14; i++) bk[i] = banque(i);
    lire_arguments(sais, 64);
    lit_args(sais);
    large = LARGE;
    haut = HAUT;
    vsel = sx = -1;
    vy = 1;
    mesure();
    f = fenetre("", large, haut);
    if (f < 0) return 1;
    titre_fen();
    r = version() < 0x0F03 ? 3 : charge_bk2();
    if (r) {
        texte(f, 8, 8, r == 1 ? "DEBUG.BK2 absent de la carte." : r == 2 ? "DEBUG.BK2 est fait pour un autre DEBUG.IRX."
              : "Il faut Irchystem 0x0F03 ou plus.", NOIR, BLANC);
        texte(f, 8, 24, r == 3 ? "Copie le IRCHYS.IMX qui va avec DEBUG.IRX \xE0 la racine de la carte."
              : "Copie DEBUG.IRX et DEBUG.BK2 ensemble \xE0 la racine de la carte.", NOIR, BLANC);
        montrer(f);
        do t = evenement(f, &e); while (t != FERMER && t != TOUCHE);
        return 1;
    }
    etirable(f, LMIN, HMIN);
    repetition(f, 1);
    tsouffle = ms() - 60;          /* le code est lu : la suite dans un nouveau tour */
    prepare();
    affiche(1);
    for (;;) {
        if (etat == MARCHE && !attend_e) {
            tranche();
            if (etat != MARCHE) affiche(1);
            else if (change_msg) affiche(0);
        }
        i = etat == MARCHE && attend_e != 1;       /* le programme calcule, ou attend son entrée : une image nous rend la main */
        if (i != img) images(f, img = i);
        t = evenement(etat == MARCHE && attend_e == 1 ? -1 : f, &e);
        if (e.f != f) {
            pour_lui(&e);
            if (etat != MARCHE) affiche(1);
            continue;
        }
        if (t == IMAGE && etat == MARCHE && attend_e == 2) {       /* son entrée est-elle arrivée ? */
            i = !sert_entree();
            if (etat == MARCHE && i != montre_ent) { montre_ent = i; etat_bas(); montrer(f); }
            voit_f6();
            if (etat != MARCHE) affiche(1);
        }
        if (t == IMAGE || t == BOUGE || t == LACHE || t == ACTIVE || t == INACTIVE) continue;
        if (t == FERMER) { fin_prog(); return 0; }
        if (t == TOUCHE) touche(e.touche, e.mods);
        else if (t == APPUI) clic(&e);
        else if (t == MOLETTE) molette(&e);
        else if (t == TAILLE) etire(&e);
        affiche(1);
    }
}
