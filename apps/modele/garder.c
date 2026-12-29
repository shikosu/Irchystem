/* garder.c : enregistrer, donner un nom, les questions « o / n / Échap » (rapport 19), dans la banque 3. */

enum { PERTE = 1, REMPLACE, CHANGE };          /* la question posée */
int quelle, apres, apres_t;        /* elle ; ce qu'on voulait faire (FIN, TOUCHER, OUVRIR ; 0 : rien) ; la touche pour TOUCHER */
char voulu[14], neuf[14];          /* l'objet à ouvrir ensuite ; le nom tapé, puis avec .OBJ */
int nneuf, curs;                   /* ses caractères tapés, 8 au plus ; la place du curseur (saisie.h) */

char *court(void) {                /* le nom de l'objet sans son dossier */
    char *p, *q;
    for (p = q = nom; *p; p++) if (*p == '/') q = p + 1;
    return q;
}

/* ---- écrire le fichier ---- */
void ecris(char *s) { while (*s) ecrire(*s++); }
void ecris_nombre(char *avant, int n) { char t[6]; nombre(t, n); ecris(avant); ecris(t); }
int ecrit(char *n) {               /* 1 : fait. L'ancien fichier n'est remplacé qu'à fermer() (rapport 08, T22) */
    int i, k, r, *p;
    necrire = erfic = 0;
    r = fichier_op(2, n, 0);
    if (r) {
        dit(r == -7 ? "erreur : carte pleine" : r == -6 || r == -2 ? "erreur : nom invalide" : r == -9 ? "erreur : occup\xE9" : "erreur : carte SD");
        return 0;
    }
    ecris("# Irchystem\n");
    p = S;
    for (i = 0; i < ns; i++) {
        ecrire('v');
        for (k = 0; k < 3; k++, p++) {
            ecris_nombre(*p < 0 ? " -" : " ", abs(*p) / 10);
            ecris_nombre(".", abs(*p) % 10);
        }
        ecrire(10);
    }
    r = -1;                        /* la couleur de la face d'avant */
    for (i = 0; i < nf; i++) {
        k = lis(b4, ZFC + i);
        if (k != r) { ecris("usemtl "); ecris(couleurs[k]); ecrire(10); r = k; }
        ecrire('f');
        for (k = FD[i]; k < FD[i + 1]; k++) ecris_nombre(" ", C[k] + 1);
        ecrire(10);
    }
    if (fermer()) return 1;
    dit("erreur : carte pleine");
    return 0;
}

/* ---- la suite de ce qu'on voulait faire ---- */
void abandonne(void) {             /* Échap, ou un enregistrement raté : rien ne se ferme */
    mode = 0;
    if (apres == FIN) arret(ARRET_ANNULE);
    apres = 0;
}
void poursuit(void) {
    int a;
    a = apres;
    mode = apres = 0;
    if (a == FIN) quitte = 1;
    else if (a == TOUCHER) { liste = 1; ouvre_outil(apres_t); }          /* liste : B, C et P commencent un objet vide */
    else if (a == OUVRIR) { strcpy(nom, voulu); ouvre(); }
}
void demande(int q) { quelle = q; mode = QUESTION; }
int libre(int a) {                 /* 1 : rien à perdre ; 0 : la question est posée, la réponse fera a */
    if (pos == enreg || !nc) return 1;
    apres = a;
    liste = tourne = nsais = refus = 0;
    demande(CHANGE);
    redessine();
    return 0;
}

/* ---- enregistrer ---- */
void sauve(char *n) {
    if (!ecrit(n)) { abandonne(); return; }
    strcpy(nom, n);
    enreg = pos;
    perte = 0;
    etat = -1;
    cat(cat(erreur, "enregistr\xE9 : "), court());
    refus = 1;
    poursuit();
}
void enregistre(int sous) {
    if (sous || !strcmp(nom, "SANS NOM")) { mode = NOMMER; nneuf = curs = 0; }
    else if (perte) demande(PERTE);
    else sauve(nom);
}
void garde(int sous) {             /* Ctrl+S ; sous : Ctrl+Maj+S */
    apres = nsais = tourne = 0;
    axe = -1;
    redessine();
    if (nc) enregistre(sous);
    else dit("rien \xE0 enregistrer");
}
void nomme(void) {                 /* Entrée, après le nom */
    int t[3];
    strcpy(neuf + nneuf, ".OBJ");
    if (!strcmp(neuf, nom)) enregistre(0);
    else if (!fichier_op(4, neuf, t) && !(t[2] & 0x10)) demande(REMPLACE);
    else sauve(neuf);              /* un dossier : fichier_op(2) le refuse */
}
void touche_place(int t);          /* placer.c */
void dessine_place(void);
int ouvre_place(int t);
void touche_garde(int t) {
    redessine();
    if (mode >= TOURNER) { touche_place(t); return; }
    if (t >= 'a' && t <= 'z') t -= 32;
    if (mode == NOMMER) {
        if (t == T_ECHAP) abandonne();
        else if (t == T_ENTREE) { if (nneuf) nomme(); }
        else {
            neuf[nneuf] = 0;
            if (t == T_SUPPR && curs == nneuf) ;                /* ici, Suppr au bout ne vide pas le nom (rapport 19) */
            else if (!saisie_touche(neuf, &curs, t) && nneuf < 8 && (t >= 'A' && t <= 'Z' || t >= '0' && t <= '9' || t == '_' || t == '-')) saisie_met(neuf, &curs, t);
            nneuf = strlen(neuf);
        }
        return;
    }
    if (t == 'O') {
        if (quelle == CHANGE) enregistre(0);
        else sauve(quelle == PERTE ? nom : neuf);
    } else if (t == 'N' || t == T_ECHAP) {
        if (quelle == REMPLACE) mode = NOMMER;
        else if (quelle == CHANGE && t == 'N') poursuit();
        else abandonne();
    }
}
int touche_outil_ou_question(int t) {          /* comme ouvre_outil(), mais ce qui vide un objet modifié demande d'abord */
    int k;
    k = t | 32;
    if ((k == 'n' || liste && (k == 'b' || k == 'c' || k == 'p')) && !libre(TOUCHER)) { apres_t = t; return 1; }
    return ouvre_place(t) || ouvre_outil(t);
}

/* ---- ce qui se voit ---- */
void dessine_garde(void) {
    if (mode >= TOURNER) { dessine_place(); return; }
    if (mode == NOMMER) {
        neuf[nneuf] = 0;
        cat(cat(cat(lig, "Enregistrer sous   "), neuf), curs < nneuf ? ".OBJ" : "_.OBJ");
        bandeau(lig, "Entr\xE9e : enregistrer     \xC9chap : abandonner");
        if (curs < nneuf) rect(f, 8 + 8 * (19 + curs), YB + 2, 1, 16, NOIR);      /* dans le nom : un trait mince */
        return;
    }
    if (quelle == PERTE) cat(lig, "Une partie du fichier sera perdue. Remplacer ?");
    else if (quelle == REMPLACE) cat(cat(lig, neuf), " existe. Remplacer ?");
    else cat(cat(lig, court()), " a chang\xE9. Enregistrer ?");
    bandeau(lig, quelle == CHANGE ? "o : oui     n : non     \xC9chap : annuler" : "o : oui     n : non     \xC9chap : non");
}
void montre_etat(void) {           /* le titre et son étoile ; l'arrêt d'Irchystem attend un objet modifié (rapport 11) */
    char *d;
    d = cat(lig, "Modele");
    if (objet) d = cat(cat(d, " - "), nom);
    if (etat & 1) cat(d, " *");
    titre(f, lig);
    arret(etat & 2 ? ARRET_RETIENS : ARRET_LAISSE);
}
