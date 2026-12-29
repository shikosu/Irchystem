/* copier.c : copier, couper, coller par le presse-papiers du système (rapport 35 §4). Banque 1, inclus par edit.c. */
/* ---- le presse-papiers du système ---- */
int pp_taille(void) { return presse(PRESSE_NB, 0, tamp, 0); }

int pp_calcul(void) {              /* une somme du presse-papiers : a-t-il changé ? */
    int i, k, n, s, pos;
    n = pp_taille();
    s = 0;
    for (pos = 0; pos < n; pos += k) {
        k = presse(PRESSE_LIT, pos, tamp, 128);
        if (k <= 0) break;
        for (i = 0; i < k; i++) s = s * 31 + tamp[i];
    }
    return s;
}

void pp_note(int ligne) {
    pp_ligne = ligne;
    pp_n = pp_taille();
    pp_somme = pp_calcul();
}

/* ajoute au presse-papiers le passage (y1, x1) - (y2, x2) et, si fin, une fin de ligne ; 0 s'il n'y tient pas (rien n'est fait) */
int pp_ajoute(int y1, int x1, int y2, int x2, int fin, int vide) {
    int y, i, n, k;
    if (compte(y1, x1, y2, x2) + fin > PRESSE_MAX - (vide ? 0 : pp_taille())) { msg("trop long pour le presse-papiers"); return 0; }
    if (vide) presse(PRESSE_VIDE, 0, tamp, 0);
    k = 0;
    for (y = y1; y <= y2; y++) {
        charge(y);
        n = y == y2 ? x2 : lg[0];
        for (i = y == y1 ? x1 : 0; i < n + (y < y2 || fin); i++) {
            tp[k++] = i < n ? lg[i + 1] : 10;
            if (k == 256) { presse(PRESSE_AJOUTE, 0, tp, k); k = 0; }
        }
    }
    if (k) presse(PRESSE_AJOUTE, 0, tp, k);
    return 1;
}

void copier(void) {                /* Ctrl+C : la sélection, sinon la ligne du curseur avec sa fin */
    if (bornes()) {
        if (pp_ajoute(sy1, sx1, sy2, sx2, 0, 1)) { pp_note(0); msg("copi\xE9"); }
    } else if (pp_ajoute(cy, 0, cy, longueur(cy), 1, 1)) { pp_note(1); msg("ligne copi\xE9e"); }
}

void enleve_ligne(void) {          /* la ligne du curseur, avec sa fin */
    if (cy < nl - 1) efface_un(cy, 0, cy + 1, 0, G_AUTRE);
    else if (cy) efface_un(cy - 1, longueur(cy - 1), cy, longueur(cy), G_AUTRE);
    else efface_un(0, 0, 0, longueur(0), G_AUTRE);
    cx = 0;
}

void coupe(int encore) {           /* Ctrl+K ; encore : la touche d'avant était Ctrl+K aussi, la ligne s'ajoute */
    sel = 0;
    if (encore && (!pp_ligne || pp_taille() != pp_n)) encore = 0;
    if (pp_ajoute(cy, 0, cy, longueur(cy), 1, !encore)) { pp_note(1); enleve_ligne(); }
}

void coupe_choix(void) {           /* Ctrl+X */
    if (!bornes()) { coupe(0); return; }
    if (pp_ajoute(sy1, sx1, sy2, sx2, 0, 1)) { pp_note(0); efface_choix(); }
}

/* Ctrl+V : au curseur, à la place de la sélection. Des lignes entières copiées ici sans sélection, et le presse-papiers inchangé
   depuis : au-dessus de la ligne du curseur, qui descend avec lui. */
void colle_pp(void) {
    int n, x, y, k;
    n = pp_taille();
    if (!n) { msg("presse-papiers vide"); return; }
    if (bornes() || !pp_ligne || n != pp_n || pp_calcul() != pp_somme) {
        passage_choisi();
        src_presse(n);
        modifie(G_AUTRE);
        return;
    }
    x = cx;
    y = cy;
    passage(y, 0, y, 0);
    src_presse(n);
    if (modifie(G_AUTRE)) {        /* le curseur reste sur sa ligne, descendue */
        k = longueur(cy);
        cx = x < k ? x : k;
    }
}
