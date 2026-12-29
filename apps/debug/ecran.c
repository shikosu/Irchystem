/* ecran.c : la fenêtre du débogueur (rapport 38 §3), banque 1. La disposition exacte est décrite en tête de debug.c. */
enum {
    LARGE = 816, HAUT = 544, LMIN = 640, HMIN = 384,
    HB = 22,                                       /* la barre de boutons */
    CD = 280,                                      /* la colonne de droite : 34 caractères et 4 pixels de chaque côté */
    ND = 34,
    NB = 7,                                        /* lignes de la pile et des messages */
    MARGE = 60,                                    /* point d'arrêt (16 px), numéro (4 chiffres), 12 px */
    NMSG = 40, LMSG = 88,
    ROUGE = 0xD000, ORANGE = 0xFC00, JAUNE = 0xFFEC, PALE = 0xE73C
};
int large, haut;
int HL, LC, ybas;                  /* lignes de source ; ses colonnes ; le haut des deux cadres du bas */
int vfic, vy, vx;                  /* le source montré : fichier, première ligne (1...), première colonne */
int curl;                          /* la ligne choisie ((fichier + 1) << 13 | ligne), 0 : aucune */
int avance_c = -1;                 /* pendant le chargement : pour cent ; sinon -1 */
int montre_ent;                    /* 1 : la ligne d'état dit que le programme attend son entrée */
char lb[136];
char msgs[NMSG][LMSG];
int mcol[NMSG], mnb, mvue;         /* couleur de chaque message ; leur nombre ; lignes remontées à la molette */
int sx;                            /* place dans la dernière ligne de la sortie du programme ; -1 : elle est finie */

void tl(int x, int y, int n, char *s, int encre, int papier) {     /* s sur n caractères exactement */
    int i;
    if (n > 135) n = 135;
    for (i = 0; i < n && s[i]; i++) lb[i] = s[i];
    while (i < n) lb[i++] = ' ';
    lb[n < 0 ? 0 : n] = 0;
    texte(f, x, y, lb, encre, papier);
}

/* ---- les messages ---- */
int colonnes_msg(void) { int n; n = (large - CD - 9) >> 3; return n < LMSG ? n : LMSG - 1; }
void dit(char *s, int c) {         /* trop long : coupé au dernier blanc qui tient */
    int i, k, n;
    n = colonnes_msg();
    do {
        if (mnb == NMSG) {
            for (i = 0; i < NMSG - 1; i++) { memcpy(msgs[i], msgs[i + 1], LMSG); mcol[i] = mcol[i + 1]; }
            mnb--;
        }
        for (k = 0; s[k] && k < n; k++) msgs[mnb][k] = s[k];
        if (s[k] && s[k] != ' ') { for (i = k; i > 1 && s[i - 1] != ' '; i--) ; if (i > 1) k = i; }
        msgs[mnb][k] = 0;
        mcol[mnb++] = c;
        s += k;
        while (*s == ' ') s++;
    } while (*s);
    sx = -1;
    mvue = 0;
}
void sort_car(int c) {             /* un caractère écrit par le programme */
    if (sx < 0) { dit("", NOIR); sx = 0; }
    if (c == 10 || c == 13) { sx = -1; return; }
    if (sx >= colonnes_msg()) { dit("", NOIR); sx = 0; }
    msgs[mnb - 1][sx++] = c < 32 ? ' ' : c;
    msgs[mnb - 1][sx] = 0;
    change_msg = 1;
}

/* ---- la barre ---- */
char *boutons[] = { "F5 Continuer", "F6 Arr\xEAter", "F10 Ligne", "F11 Entrer", "Maj+F11 Sortir", "F9 Point", "Maj+F5 Refaire" };
int bout_t[] = { K_F5, K_F6, K_F10, K_F11, K_F11 | 0x4000, K_F9, K_F5 | 0x4000 };
enum { NBOUT = 7 };

int actif(int i) {                 /* le bouton i sert-il maintenant ? */
    if (i == 1) return etat == MARCHE;
    if (i == 5) return etat != RIEN && avecsym;
    if (i == 6) return etat != RIEN;
    return etat == ARRETE;
}
void barre(void) {
    int i, x, l;
    rect(f, 0, 0, large, HB, GRIS);
    rect(f, 0, HB - 1, large, 1, SOMBRE);
    x = 4;
    for (i = 0; i < NBOUT; i++) {
        l = 8 * strlen(boutons[i]) + 8;
        rect(f, x, 2, l, 17, SOMBRE);
        rect(f, x, 2, l - 1, 16, CLAIR);
        rect(f, x + 1, 3, l - 2, 15, GRIS);
        texte(f, x + 4, 2, boutons[i], actif(i) ? NOIR : SOMBRE, TRANSPARENT);
        x += l + 4;
    }
}
int bouton(int px) {               /* la touche du bouton sous x = px, 0 : aucun */
    int i, x, l;
    x = 4;
    for (i = 0; i < NBOUT; i++) {
        l = 8 * strlen(boutons[i]) + 8;
        if (px >= x && px < x + l) return bout_t[i];
        x += l + 4;
    }
    return 0;
}

/* ---- le source ---- */
int point_en(int l) { int i; for (i = 0; i < npt; i++) if (ptl[i] == l) return i; return -1; }

void source(void) {
    int i, y, n, l, ici, k, p, c;
    char t[6];
    ici = etat == ARRETE ? ligne_de(apc[choisi]) : 0;
    for (i = 0; i < HL; i++) {
        y = HB + 16 * i;
        n = vy + i;
        l = vfic + 1 << 13 | n;
        txt[0] = 0;
        p = BLANC;
        if (nfic && avance_c < 0 && n <= flig[vfic]) {
            lit_ligne(vfic, n, vx);
            if (l == ici) p = choisi ? PALE : JAUNE;
            catn(t, n);
            rect(f, 0, y, MARGE - 4, 16, GRIS);
            if ((k = point_en(l)) >= 0) rect(f, 4, y + 3, 10, 10, ptn[k] || pte[k][0] ? ORANGE : ROUGE);
            c = l == curl;
            tl(16, y, 4 - strlen(t), "", NOIR, GRIS);
            texte(f, 16 + 8 * (4 - strlen(t)), y, t, c ? BLANC : NOIR, c ? BLEU : GRIS);
        } else rect(f, 0, y, MARGE - 4, 16, GRIS);
        rect(f, MARGE - 4, y, 4, 16, p);
        if (!i && !nfic && etat != RIEN && avance_c < 0) cat(cat(cat(txt, "(pas de source : il vient avec ccd "), nom), ".C)");
        if (!i && nfic && avance_c < 0 && !flig[vfic]) cat(cat(cat(txt, "("), fnom[vfic]), " : introuvable)");
        tl(MARGE, y, LC, txt, NOIR, p);
    }
    if ((k = large - CD - MARGE - 8 * LC) > 0) rect(f, MARGE + 8 * LC, HB, k, 16 * HL, BLANC);
    rect(f, large - CD, HB, 1, ybas - HB, SOMBRE);
}

/* Montre la ligne l : défile seulement si elle n'est pas déjà visible */
void va_voir(int l) {
    int n;
    if (!l) return;
    n = l & 0x1FFF;
    if ((l >> 13 & 7) - 1 != vfic) { vfic = (l >> 13 & 7) - 1; vy = 1; vx = 0; }
    if (n < vy || n >= vy + HL) vy = n > HL >> 1 ? n - (HL >> 1) : 1;
}

/* ---- la colonne de droite ---- */
void titre_zone(int x, int y, int l, char *s) {
    rect(f, x, y, l, 16, SOMBRE);
    texte(f, x + 4, y, s, BLANC, SOMBRE);
}

int vreg[8], rrouge;               /* les registres de l'arrêt d'avant ; un bit par registre qui a changé */
void registres(void) {
    int i, x, y, n;
    char t[24], *p;
    titre_zone(large - CD + 1, HB, CD - 1, "Registres");
    for (i = 1; i <= 8; i++) {
        x = large - CD + 4 + (i & 1 ? 0 : 136);
        y = HB + 16 + 16 * (i - 1 >> 1);
        t[0] = 0;
        if (etat == ARRETE) {
            p = cat(t, i == 8 ? "PC" : "R");
            if (i < 8) p = catn(p, i);
            p = cath(cat(p, " "), n = i == 8 ? pc : reg[i]);
            p = cat(p, n < 0 ? " -" : " ");
            if (i < 8) catn(p, n < 0 ? -n : n);
            else p[-1] = 0;
        }
        tl(x, y, 17, t, i < 8 && rrouge >> i & 1 ? ROUGE : NOIR, BLANC);
    }
    rect(f, large - CD + 1, HB + 16, 3, 64, BLANC);
    rect(f, large - 4, HB + 16, 4, 64, BLANC);
}

/* Une valeur est en rouge quand elle n'est plus celle de l'arrêt d'avant. hv : la somme du texte montré au dernier arrêt, par variable */
struct { int a, b, somme, rouge; } hv[NVOIR + NLOC];
int hn;
int nouveau;                       /* 1 : premier dessin depuis que le programme s'est arrêté */
int change_t(int a, int b) {
    int i, s;
    s = 1;
    for (i = 0; val[i]; i++) s = s * 31 + val[i];
    for (i = 0; i < NVOIR + NLOC; i++) if (hv[i].a == a && hv[i].b == b) {
        if (nouveau || s != hv[i].somme) hv[i].rouge = s != hv[i].somme;
        hv[i].somme = s;
        return hv[i].rouge;
    }
    if (++hn >= NVOIR + NLOC) hn = 0;
    hv[hn].a = a;
    hv[hn].b = b;
    hv[hn].somme = s;
    return hv[hn].rouge = 0;
}

int nvoir;                         /* les variables choisies : texte, façon de les écrire */
char voir[NVOIR][NEXP];
int vmode[NVOIR];
int vsel, vdeb;                    /* la rangée choisie (les choisies, puis les locales ; -1 : aucune) ; la première montrée */

char *errval[] = { "", " ?", " ? pas un pointeur", " ? champ inconnu", " ? mal \xE9" "crit", " ? hors de la m\xE9moire" };

void variables(void) {
    int i, k, y, n, nl, c, r;
    char t[NEXP + 26], *p;
    y = HB + 80;
    titre_zone(large - CD + 1, y, CD - 1, "Variables");
    n = HL - 6;                    /* rangées */
    nl = etat == ARRETE ? locales() : 0;
    if (vdeb > nvoir + nl - n) vdeb = nvoir + nl - n;
    if (vdeb < 0) vdeb = 0;
    if (vsel >= nvoir + nl) vsel = -1;
    for (i = 0; i < n; i++) {
        y += 16;
        k = vdeb + i;
        t[0] = 0;
        c = NOIR;
        if (k < nvoir) {
            strcpy(ex, voir[k]);
            p = cat(t, ex);
            if (etat == ARRETE) {
                r = val_expr(vmode[k]);
                if (r) cat(p, errval[r]);
                else {
                    if (change_t(0x4000 + k, choisi)) c = ROUGE;
                    p = cat(p, " = ");
                    for (r = 0; val[r] && p < t + ND; r++) *p++ = val[r];
                    *p = 0;
                }
            }
        } else if (k < nvoir + nl) {
            val_loc(k - nvoir, 0);
            for (r = 0; txt[r] && r < 20; r++) t[r] = txt[r];
            t[r] = 0;
            if (change_t(vln[k - nvoir], vla[k - nvoir])) c = ROUGE;
            p = cat(t + r, " = ");
            for (r = 0; val[r] && p < t + ND; r++) *p++ = val[r];
            *p = 0;
        }
        r = k == vsel;
        tl(large - CD + 4, y, ND, t, r && c == NOIR ? BLANC : c, r ? c == NOIR ? BLEU : JAUNE : BLANC);
    }
    rect(f, large - CD + 1, HB + 96, 3, 16 * n, BLANC);
    rect(f, large - 4, HB + 96, 4, 16 * n, BLANC);
}

/* ---- le bas ---- */
int adeb;                          /* le premier appel montré */
void pile(void) {
    int i, k, l;
    char t[ND + 34], *p;
    titre_zone(0, ybas, CD, "Appels");
    if (adeb > napp - NB) adeb = napp - NB;
    if (adeb < 0) adeb = 0;
    for (i = 0; i < NB; i++) {
        k = adeb + i;
        t[0] = 0;
        if (etat == ARRETE && k < napp) {
            l = nom_fonction(apc[k]);
            for (p = t; txt[p - t] && p < t + 20; p++) *p = txt[p - t];
            *p = 0;
            if (l) { p = catn(cat(p, ", ligne "), l & 0x1FFF); }
        }
        l = etat == ARRETE && k == choisi;
        tl(4, ybas + 16 + 16 * i, ND, t, l ? BLANC : NOIR, l ? BLEU : BLANC);
    }
    rect(f, 0, ybas + 16, 4, 16 * NB, BLANC);
    rect(f, CD - 4, ybas + 16, 4, 16 * NB, BLANC);
}
void messages(void) {
    int i, k, n;
    titre_zone(CD + 1, ybas, large - CD - 1, "Messages");
    n = colonnes_msg();
    for (i = 0; i < NB; i++) {
        k = (mnb > NB ? mnb - NB : 0) - mvue + i;
        tl(CD + 5, ybas + 16 + 16 * i, n, k < mnb && k >= 0 ? msgs[k] : "", k < mnb && k >= 0 ? mcol[k] : NOIR, BLANC);
    }
    rect(f, CD, ybas, 1, 16 * NB + 16, SOMBRE);
    rect(f, CD + 1, ybas + 16, 4, 16 * NB, BLANC);
    rect(f, CD + 5 + 8 * n, ybas + 16, large - CD - 5 - 8 * n, 16 * NB, BLANC);
}

/* ---- la ligne du bas : ce qu'on tape, ou l'état ---- */
enum { S_RIEN, S_VAR, S_VAL, S_COND, S_PROG };
int saisie, curs;                      /* la place du curseur dans sais (saisie.h) ; 99 : au bout */
char sais[66], invite[60];             /* (sais reçoit aussi mes arguments, au départ) */
void etat_bas(void) {
    char t[140], *p;
    int l, y;
    y = haut - 18;
    t[0] = 0;
    if (saisie) cat(cat(cat(t, invite), sais), curs < strlen(sais) ? "" : "_");
    else if (avance_c >= 0) cat(catn(cat(cat(cat(t, "chargement : "), chemin), " "), avance_c), " %");
    else if (etat == RIEN) cat(t, "rien \xE0 d\xE9" "boguer");
    else if (etat == FINI) cat(t, "programme fini : Maj+F5 pour recommencer");
    else if (etat == MARCHE && montre_ent) cat(t, "le programme attend son entr\xE9" "e (F6 : l'arr\xEAter)");
    else if (etat == MARCHE) cat(t, "le programme tourne (F6 : l'arr\xEAter)");
    else {
        l = ligne_de(pc);
        p = cat(t, "arr\xEAt\xE9");
        if (l) cat(cat(catn(cat(p, " ligne "), l & 0x1FFF), " de "), fnom[(l >> 13 & 7) - 1]);
        else { nom_fonction(pc); cat(cat(p, " dans "), txt); }
    }
    rect(f, 0, y, large, 1, SOMBRE);
    rect(f, 0, y + 1, 4, 17, saisie ? BLANC : GRIS);
    tl(4, y + 1, (large - 4) >> 3, t, NOIR, saisie ? BLANC : GRIS);
    rect(f, 4 + ((large - 4) >> 3) * 8, y + 1, 8, 17, saisie ? BLANC : GRIS);
    rect(f, 0, y + 17, large, 1, saisie ? BLANC : GRIS);
    if (saisie && curs < strlen(sais)) rect(f, 4 + 8 * (strlen(invite) + curs), y + 2, 1, 15, NOIR);   /* dans le texte : un trait mince */
}

/* ---- tout ---- */
void mesure(void) {
    ybas = haut - 18 - 16 * NB - 16;
    HL = (ybas - HB) >> 4;
    ybas = HB + 16 * HL;           /* des lignes entières ; le reste va sous les messages */
    LC = (large - CD - MARGE) >> 3;
    if (LC > 126) LC = 126;
}
void affiche(int tout) {           /* tout = 0 : seulement les messages, le programme tourne */
    if (tout) {
        barre();
        source();
        registres();
        variables();
        pile();
        rect(f, 0, ybas + 16 + 16 * NB, large, haut - 18 - ybas - 16 - 16 * NB, BLANC);
        etat_bas();
    }
    messages();
    nouveau = change_msg = 0;
    montrer(f);
}
