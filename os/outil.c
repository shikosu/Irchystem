/* outil.c : outil() (rapport 06 §2) : un programme du moniteur (CC.IMX, AS.IMX…) lancé depuis Irchystem,
   comme « RUN » le ferait. Il occupe toute la RAM 0x1000-0x7BFF : le noyau se met de côté.

   1. Le noyau lit l'outil (API fichiers du moniteur, en flux) dans les banques 37-40, pendant qu'il peut
      encore dire « introuvable » ; il efface l'écran texte, écrit « run » + la ligne en 0x0F10, recopie
      le relais (relais.s) dans la banque 36 et sa propre RAM 0x1000-0x7BFF dans les banques 32-35.
   2. Il saute au relais (BANK1 = 36, en 0xC000) : le relais recopie l'outil en 0x1000, l'appelle sur la
      pile qu'avait le moniteur, remet la RAM du noyau et revient ici.
   3. Le noyau relit l'écran texte (ce que l'outil a écrit) dans `sortie`.
   Rapport 08 §6.5 (lot 4A) : l'outil travaille dans le dossier courant de l'appelant : le noyau s'assure qu'il y reste
   au moins 4 entrées libres (le moniteur n'agrandit pas un dossier), met FS_ROOT sur ce dossier juste avant le relais
   et le remet à la racine juste après. Un outil qui n'a pas fermé son fichier (X_WON = 1 au retour : il s'est arrêté
   au milieu, ou l'écriture a raté) : l'écriture est abandonnée (fichier_op(5), T22) ; sinon le noyau ne pourrait plus
   rien écrire (−9). Si l'appelant a lui-même un fichier en cours d'écriture (X_WON = 1 avant), outil() rend −1 sans
   rien lancer : l'op 8 de l'outil lui prendrait son flux. L'outil lui-même est cherché comme un programme (fa_ouvre) :
   dans le dossier courant, puis à la racine.
   plein() (rapport 09 §4) : pareil, mais le programme prend l'écran (GIF.IMX, PLAY.IMX, FILM.IMX…) : le noyau rend
   l'affichage au moniteur (GFX_DISP = 0) le temps qu'il tourne, puis remet son écran et le recompose en entier. Les surfaces
   des fenêtres, dans la mémoire de la carte graphique, restent : ces programmes n'y touchent pas.
   Pendant outil() l'écran garde sa dernière image ; touches et clics sont perdus (on relit la souris
   au retour). Le temps passé ne compte pas pour « a garde la main ». */

enum { B_SAUVE = 32, B_RELAIS = 36, B_OUTIL = 37, LIGNE_MAX = 75 };
int pause_ms;                      /* temps passé dans outil() pendant ce tour (tours() le retire) */
int temps(void);
int o_plein;                       /* 1 : plein() */

#ifdef IM1
extern unsigned relais_debut[], relais_fin[];
int relais_saut(void);
asm(".include \"relais.s\"");

#define VARS_M  ((unsigned *)0x0F00)   /* +0 curseur, +2 ligne, +3 colonne (putc du moniteur) */
#define LIGNE_M ((unsigned *)0x0F10)   /* la ligne tapée : « run cc.imx … », un caractère par mot */
#define ECRAN_T ((unsigned *)0x8000)   /* 80 x 30 ; octet bas = caractère */

/* GIF.IMX range ses images à partir de la banque écrite après le nom du fichier, ou de la banque 32 : là où le noyau se met
   de côté, qui n'aurait plus rien à remettre (l'IM-1 redémarrait, vu le 26/12). l : la ligne ; i : juste après « gif.imx ».
   Banque absente, ou trop basse pour les programmes ouverts : la première après la dernière place prise (rapport 09 §4).
   Rend 0 si la ligne devient trop longue. */
int banque_gif(char *l, int i) {
    int a, n, m;
    while (l[i] == ' ') i++;
    if (!l[i]) return 1;           /* pas de fichier : GIF.IMX le dira */
    while (l[i] && l[i] != ' ') i++;
    a = i;
    while (l[i] == ' ') i++;
    for (n = 0; l[i] >= '0' && l[i] <= '9' && n < 1000; i++) n = 10 * n + l[i] - '0';
    for (m = NPLACE - 1; m > 0 && etat[m] == LIBRE; m--) ;
    m = 80 + 16 * m;
    if (n >= m) return 1;
    if (a + 4 > LIGNE_MAX) return 0;
    l[a++] = ' ';
    l[a++] = '0' + m / 100;
    l[a++] = '0' + m / 10 % 10;
    l[a++] = '0' + m % 10;
    l[a] = 0;
    return 1;
}

int n_outil(char *ligne, char *sortie, int max) {
    char l[LIGNE_MAX + 1], nom[NOMFIC + 1];
    int i, k, n, t, b1, code, lig, col, x, t0;
    unsigned *p, dh, dl;
    t0 = temps();
    for (i = 0; i < LIGNE_MAX && ligne[i]; i++) l[i] = ligne[i] & 255;   /* ligne peut être dans la banque de code */
    l[i] = 0;
    for (i = 0; l[i] == ' '; i++) ;
    for (k = 0; k < NOMFIC && l[i] && l[i] != ' '; k++, i++) {
        nom[k] = l[i];
        if (nom[k] >= 'a' && nom[k] <= 'z') nom[k] -= 32;
    }
    nom[k] = 0;
    x = i;                         /* dans l, juste après le nom */
    for (i = 0; nom[i] && nom[i] != '.'; i++) ;
    if (!nom[i] && k + 4 <= NOMFIC) strcpy(nom + k, ".IMX");
    if (max > 0) sortie[0] = 0;
    for (i = strlen(nom); i > 0 && nom[i - 1] != '/'; i--) ;
    if (!strcmp(nom + i, "GIF.IMX") && !banque_gif(l, x)) return -1;
    if (!k || MRAM[X_WON] || fa_dossier("", 1)) return -1;   /* un fichier en cours d'écriture : l'outil l'écraserait */
    dh = rs_h; dl = rs_l;          /* le dossier courant : 4 entrées libres (§6.4) */
    if (!fa_cherche(dh, dl, 0) && nlibres < 4) fa_agrandit();
    if (!fa_ouvre(nom, nom) || lit_mots(&x, 1) != 1 || x != 0x1000) return -1;
    b1 = BANK1;
    n = 0;
    for (k = 0; k < 4; k++) {      /* l'outil : 0x6C00 mots au plus (0x1000-0x7BFF) */
        BANK1 = B_OUTIL + k;
        i = k < 3 ? 8192 : 0x6C00 - 3 * 8192;
        t = lit_mots(FENETRE1, i);
        if (t < 0) { n = -1; break; }
        n += t;
        if (t < i) break;
    }
    if (k == 4 && lit_mots(&x, 1) != 0) n = -1;      /* trop grand */
    if (n <= 0) {
        BANK1 = b1;
        return -1;
    }
    for (p = ECRAN_T; p < ECRAN_T + 2400; p++) *p = 0x0F20;      /* comme cls du moniteur */
    VARS_M[0] = VARS_M[2] = VARS_M[3] = 0;
    CURSOR_POS = 0;
    LIGNE_M[0] = 'r'; LIGNE_M[1] = 'u'; LIGNE_M[2] = 'n'; LIGNE_M[3] = ' ';
    for (i = 0; l[i]; i++) LIGNE_M[4 + i] = l[i];
    LIGNE_M[4 + i] = 0;
    BANK1 = B_RELAIS;
    p = FENETRE1;
    for (i = 0; relais_debut + i < relais_fin; i++) p[i] = relais_debut[i];
    p = FENETRE1 + 0x1FF0;
    p[0] = n;
    p[1] = B_OUTIL;
    p[2] = *(unsigned *)0x7BFF;    /* la pile du moniteur, gardée là par crt0_noyau.s */
    for (k = 0; k < 4; k++) {      /* la RAM du noyau : 0x1000-0x7BFF -> banques 32-35 */
        BANK1 = B_SAUVE + k;
        p = (unsigned *)0x1000 + k * 8192;
        n = k < 3 ? 8192 : 0x6C00 - 3 * 8192;
        for (i = 0; i < n; i++) FENETRE1[i] = p[i];
    }
    BANK1 = B_RELAIS;
    MRAM[FS_ROOT] = dl;            /* l'outil travaille dans le dossier courant (§6.5) */
    MRAM[FS_ROOT + 1] = dh;
    if (o_plein) { gattend(); GFX_DISP = 0; }
    code = relais_saut();          /* ... et l'on revient ici, la RAM du noyau remise */
    MRAM[FS_ROOT] = racl;          /* FS_ROOT revient à la racine (relue par fa_dossier avant l'outil) */
    MRAM[FS_ROOT + 1] = rach;
    BANK1 = b1;
    if (o_plein) {                 /* l'écran d'Irchystem ; la carte a oublié sa cible et sa source */
        gattend();
        DISP_BASE_H = gecran[gvisible].h;
        DISP_BASE_L = gecran[gvisible].l;
        DISP_W = ECRAN_L;
        DISP_H = ECRAN_H;
        GFX_DISP = 1;
        glibre = 0;
        ginvalide();
        abime(0, 0, ECRAN_L, ECRAN_H);
    }
    sdok = 0;                      /* la carte a pu changer (dossier()) */
    if (MRAM[X_WON]) fa_abandonne();   /* un fichier laissé ouvert par l'outil : son écriture est abandonnée (T22) */
    entrees_debut();               /* touches et clics de ce moment : perdus */
    lig = VARS_M[2];
    col = VARS_M[3];
    if (lig > 29) lig = 29;
    k = 0;
    for (i = 0; i <= lig && k < max - 1; i++) {   /* l'écran texte, lignes sans leurs espaces de fin */
        n = i < lig ? 80 : col;
        while (n > 0 && (ECRAN_T[80 * i + n - 1] & 255) == ' ') n--;
        for (x = 0; x < n && k < max - 1; x++) sortie[k++] = ECRAN_T[80 * i + x] & 255;
        if (i < lig && k < max - 1) sortie[k++] = '\n';
    }
    if (max > 0) sortie[k] = 0;
    pause_ms += temps() - t0;
    return code;
}
#else
int n_outil(char *ligne, char *sortie, int max) { (void)ligne; (void)max; sortie[0] = 0; return -1; }
#endif

int n_plein(char *ligne, char *sortie, int max) {
    int r;
    o_plein = 1;
    r = n_outil(ligne, sortie, max);
    o_plein = 0;
    return r;
}
