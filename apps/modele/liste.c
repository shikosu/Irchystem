/* liste.c : la liste des objets, ouvrir, et le départ (banque 2). */

int ne, rang;                      /* noms dans tampon ; celui qui est choisi */

void montre_liste(void) {          /* les 60 premiers .OBJ du dossier courant, triés */
    char n[14], *p;
    int t[3], i, k, r;
    p = tampon;
    ne = rang = tourne = 0;
    liste = 1;
    for (k = 0; (r = lister(".", k, n, t)) > 0; k++) {
        i = strlen(n) - 4;
        if (t[2] & 0x10 || i < 1 || strcmp(n + i, ".OBJ")) continue;
        i = ne;
        if (ne == MAXE) {
            if (strcmp(n, p + 13 * (MAXE - 1)) > 0) continue;
            i--;
        } else ne++;
        for (; i > 0 && strcmp(n, p + 13 * (i - 1)) < 0; i--) strcpy(p + 13 * i, p + 13 * (i - 1));
        strcpy(p + 13 * i, n);
    }
    if (!mes[0]) {
        if (r < 0) strcpy(mes, "la carte ne se lit pas");
        else if (!ne) strcpy(mes, "aucun .OBJ ici");
    }
    redessine();
}
void plainte(char *n) {            /* le refus de lire n, puis la liste */
    char *d;
    d = cat(mes, n);
    if (nolig) d = nombre(cat(d, " ligne "), nolig);
    cat(cat(d, " : "), erreur);
    montre_liste();
}
void ouvre(void) {                 /* nom -> l'objet ; un refus montre la liste */
    int i;
    mes[0] = 0;
    objet = pos = bas = haut = enreg = 0;
    etat = -1;
    if (lit_objet(nom, 0)) {
        objet = 1;
        for (i = 0; i < nf; i++) ordre[i] = i;
        liste = tourne = nsel = refus = 0;
        axe = -1;
        for (i = 0; i < 256; i++) sel[i] = 0;
        depart();
        redessine();
        return;
    }
    plainte(nom);
}
void choisit(int i) {
    if (i < 0 || i >= ne) return;
    strcpy(voulu, (char *)tampon + i * 13);
    if (liste == INSERER) { insere(); return; }
    apres = OUVRIR;
    if (libre(OUVRIR)) poursuit();
}
void touche_liste(int t) {
    int s;
    if (t == T_ENTREE) { choisit(rang); return; }
    if (t == T_ECHAP || liste == 1 && (t == 'o' || t == 'O')) {
        if (objet) { liste = 0; redessine(); }
        return;
    }
    if (liste == 1 && touche_outil_ou_question(t)) return;
    s = rang + (t == T_BAS ? 1 : t == T_HAUT ? -1 : t == T_DROITE ? 20 : t == T_GAUCHE ? -20 : 0);
    if (s >= 0 && s < ne && s != rang) { rang = s; redessine(); }
}
void dessine_liste(void) {
    int i;
    char *s;
    s = cat(lig, "Objets de ");
    dossier_courant(s, 64);
    texte(f, 8, 8, lig, NOIR, TRANSPARENT);
    for (i = 0; i < ne; i++) {
        if (i == rang) rect(f, 208 * (i / 20), 30 + 20 * (i % 20), 208, 20, SOMBRE);
        texte(f, 8 + 208 * (i / 20), 32 + 20 * (i % 20), (char *)tampon + i * 13, i == rang ? BLANC : NOIR, TRANSPARENT);
    }
    if (liste == INSERER) bandeau(mes[0] ? mes : "Ins\xE9rer un objet", "clic, ou fl\xE8ches puis Entr\xE9e : ins\xE9rer     \xC9chap : retour");
    else bandeau(mes, "clic, ou fl\xE8ches puis Entr\xE9e : ouvrir     \xC9chap : retour");
}

void debut(void) {                 /* l'objet donné au Terminal, ou la liste */
    char *p;
    int i, pt;
    /* le nom, en majuscules ; .OBJ s'il n'a pas de point */
    lig[0] = 0;
    lire_arguments(lig, 64);
    for (p = lig; *p == ' '; p++) ;
    for (i = pt = 0; *p && *p != ' '; p++) {
        if (*p == '.') pt = 1;
        if (*p == '/') pt = 0;
        nom[i++] = *p >= 'a' && *p <= 'z' ? *p - 32 : *p;
    }
    nom[i] = 0;
    if (i) { if (!pt) strcpy(nom + i, ".OBJ"); ouvre(); }
    else montre_liste();
}
