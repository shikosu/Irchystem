/* outil.c : outil() (rapport 06 §2) : un programme du moniteur (CC.IMX, AS.IMX…) lancé depuis Irchystem,
   comme « RUN » le ferait. Il occupe toute la RAM 0x1000-0x7BFF : le noyau se met de côté.

   1. Le noyau lit l'outil (API fichiers du moniteur, en flux) dans les banques 37-40, pendant qu'il peut
      encore dire « introuvable » ; il efface l'écran texte, écrit « run » + la ligne en 0x0F10, recopie
      le relais (relais.s) dans la banque 36 et sa propre RAM 0x1000-0x7BFF dans les banques 32-35.
   2. Il saute au relais (BANK1 = 36, en 0xC000) : le relais recopie l'outil en 0x1000, l'appelle sur la
      pile qu'avait le moniteur, remet la RAM du noyau et revient ici.
   3. Le noyau relit l'écran texte (ce que l'outil a écrit) dans `sortie`.
   Pendant ce temps l'écran garde sa dernière image ; touches et clics sont perdus (on relit la souris
   au retour). Le temps passé ne compte pas pour « a garde la main ». */

enum { B_SAUVE = 32, B_RELAIS = 36, B_OUTIL = 37, LIGNE_MAX = 75 };
int pause_ms;                      /* temps passé dans outil() pendant ce tour (tours() le retire) */
int temps(void);

#ifdef IM1
extern unsigned relais_debut[], relais_fin[];
int relais_saut(void);
asm(".include \"relais.s\"");

#define VARS_M  ((unsigned *)0x0F00)   /* +0 curseur, +2 ligne, +3 colonne (putc du moniteur) */
#define LIGNE_M ((unsigned *)0x0F10)   /* la ligne tapée : « run cc.imx … », un caractère par mot */
#define ECRAN_T ((unsigned *)0x8000)   /* 80 x 30 ; octet bas = caractère */

int n_outil(char *ligne, char *sortie, int max) {
    char l[LIGNE_MAX + 1], nom[NOMFIC + 1];
    int i, k, n, t, b1, code, lig, col, x, t0;
    unsigned *p;
    t0 = temps();
    for (i = 0; i < LIGNE_MAX && ligne[i]; i++) l[i] = ligne[i] & 255;   /* ligne peut être dans la banque de code */
    l[i] = 0;
    for (i = 0; l[i] == ' '; i++) ;
    for (k = 0; k < NOMFIC && l[i] && l[i] != ' '; k++, i++) {
        nom[k] = l[i];
        if (nom[k] >= 'a' && nom[k] <= 'z') nom[k] -= 32;
    }
    nom[k] = 0;
    for (i = 0; nom[i] && nom[i] != '.'; i++) ;
    if (!nom[i] && k + 4 <= NOMFIC) strcpy(nom + k, ".IMX");
    if (max > 0) sortie[0] = 0;
    if (!k || !ouvre_lecture(nom) || lit_mots(&x, 1) != 1 || x != 0x1000) return -1;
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
    code = relais_saut();          /* ... et l'on revient ici, la RAM du noyau remise */
    BANK1 = b1;
    sdok = 0;                      /* la carte a pu changer (dossier()) */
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
