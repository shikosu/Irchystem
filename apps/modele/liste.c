/* liste.c : la liste des objets, ouvrir, et le départ (banque 2). */

int ne, rang;                      /* noms dans tampon ; celui qui est choisi */

const int teintes[36] = {          /* rouge, vert, bleu de la face la plus sombre, puis ce qu'ajoute chacun des 31 pas */
    30, 70, 40, 4, 5, 4,    60, 60, 64, 5, 5, 5,    80, 25, 25, 5, 3, 3,
    30, 50, 90, 3, 4, 5,    90, 80, 20, 5, 5, 3,    90, 50, 20, 5, 4, 2
};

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
void ouvre(void) {                 /* nom -> l'objet ; un refus montre la liste */
    char *d;
    int i;
    mes[0] = 0;
    if (lit_objet(nom)) {
        for (i = 0; i < nf; i++) ordre[i] = i;
        cat(cat(lig, "Modele - "), nom);
        titre(f, lig);
        liste = tourne = nsel = pos = bas = haut = refus = 0;
        axe = -1;
        for (i = 0; i < 256; i++) sel[i] = 0;
        depart();
        redessine();
        return;
    }
    d = cat(mes, nom);
    if (nolig) d = nombre(cat(d, " ligne "), nolig);
    cat(cat(d, " : "), erreur);
    titre(f, "Modele");
    montre_liste();
}
void choisit(int i) {
    if (i < 0 || i >= ne) return;
    strcpy(nom, (char *)tampon + i * 13);
    ouvre();
}
void touche_liste(int t) {
    int s;
    if (t == T_ENTREE) { choisit(rang); return; }
    if (t == T_ECHAP || t == 'o' || t == 'O') {
        if (nf) { liste = 0; redessine(); }
        return;
    }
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
    bandeau(mes, "clic, ou fl\xE8ches puis Entr\xE9e : ouvrir     \xC9chap : retour");
}

void debut(void) {                 /* les couleurs, puis l'objet donné au Terminal, ou la liste */
    char *p;
    int i, j, *q, pt;
    q = teintes;
    for (i = 0; i < 6; i++, q += 6)
        for (j = 0; j < 32; j++) ramp[i * 32 + j] = rvb(q[0] + j * q[3], q[1] + j * q[4], q[2] + j * q[5]);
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
