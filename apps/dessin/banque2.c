/* banque2.c : la deuxième banque de code de Dessin (rapports 36 et 16) : les outils, la palette, l'état, les dialogues, les barres
   (la disposition est écrite en tête de apps/dessin.c), et les .BMP (images/bmp.c). Elle n'a pas de variable à elle. */
#include "irx.h"
#include "im1.h"
#include "banques.h"
#define G extern
#define BM_G extern
#include "vars.h"
#include "images/bmp.h"
#include "appels.h"
#include "commun.c"

void bm_rangee(int y, int *d) { gm_copie(0, sls, y, 0, d, sw, 0); }
#define BM_AVEC_ECRITURE
#include "images/bmp.c"

void bm_texte(int c, char *d) { strcpy(d, bm_erreur(c)); }

void blit(int cle, int x, int y, int l, int h, int a, int b) {
    if (l <= 0 || h <= 0) return;
    place(7);
    gfx(0x0500 | cle, x, y, l, h, a, b);
}

void attend_carte(void) { while (GFX_STAT & 2) ; }

#include "anneau.c"

void dessine_barres(void) {
    int l, m;
    rect(f, VX + VL, 0, 12, VH, GRIS);
    rect(f, VX, VH, VL + 12, 12, GRIS);
    rect(f, VX + VL, 0, 1, VH, NOIR);
    rect(f, VX, VH, VL + 12, 1, NOIR);
    if (sh > VH) {
        l = muldiv(VH, VH, sh);
        m = muldiv(scy, VH - l, sh - VH);
        rect(f, VX + VL + 3, m, 8, l, SOMBRE);
    }
    if (sw > VL) {
        l = muldiv(VL, VL, sw);
        m = muldiv(scx, VL - l, sw - VL);
        rect(f, VX + m, VH + 3, l, 8, SOMBRE);
    }
}

void icone(int k, int x, int y, int c) {   /* dans un carré de 32 */
    int i;
    if (k == CRAYON) {
        for (i = 0; i < 3; i++) ligne(f, x + 9 + i, y + 22 + i, x + 21 + i, y + 10 + i, c);
        rect(f, x + 7, y + 24, 3, 2, c);
    } else if (k == GOMME) {
        cadre(x + 8, y + 12, 17, 10, BLANC, NOIR);
        rect(f, x + 9, y + 13, 6, 8, rvb(240, 120, 140));
    } else if (k == LIGNE) {
        ligne(f, x + 7, y + 24, x + 24, y + 7, c);
        ligne(f, x + 8, y + 24, x + 24, y + 8, c);
    } else if (k == REMPLIR) {
        for (i = 0; i < 9; i++) rect(f, x + 14 - i, y + 8 + i, 2 * i + 2, 1, c);
        for (i = 0; i < 8; i++) rect(f, x + 8 + i, y + 17 + i, 16 - 2 * i, 1, c);
        rect(f, x + 24, y + 18, 3, 7, BLEU);
    } else if (k == RECT || k == RECTP) {
        rect(f, x + 7, y + 9, 19, 14, c);
        if (k == RECT) rect(f, x + 8, y + 10, 17, 12, outil_ == k ? BLEU : GRIS);
    } else if (k == ELL || k == ELLP) {
        rect(f, x + 12, y + 9, 9, 14, c);
        rect(f, x + 9, y + 11, 15, 10, c);
        rect(f, x + 7, y + 13, 19, 6, c);
        if (k == ELL) {
            i = outil_ == k ? BLEU : GRIS;
            rect(f, x + 12, y + 11, 9, 10, i);
            rect(f, x + 10, y + 13, 13, 6, i);
        }
    } else if (k == PIPETTE) {
        rect(f, x + 19, y + 7, 6, 6, c);
        for (i = 0; i < 3; i++) ligne(f, x + 9 + i, y + 22 + i, x + 19 + i, y + 12 + i, c);
        rect(f, x + 7, y + 24, 3, 3, c);
    } else if (k == TEXTE) texte(f, x + 12, y + 8, "A", c, TRANSPARENT);
    else if (k == CHOISIR) {
        for (i = 0; i < 20; i += 5) {
            rect(f, x + 6 + i, y + 8, 3, 1, c);
            rect(f, x + 6 + i, y + 23, 3, 1, c);
        }
        for (i = 0; i < 15; i += 5) {
            rect(f, x + 6, y + 8 + i, 1, 3, c);
            rect(f, x + 25, y + 8 + i, 1, 3, c);
        }
    } else {                        /* annuler (11) et refaire (12) : une flèche */
        rect(f, x + 9, y + 11, 14, 3, c);
        rect(f, x + (k == 11 ? 20 : 9), y + 11, 3, 12, c);
        for (i = 0; i < 6; i++) rect(f, x + (k == 11 ? 9 + i : 22 - i), y + 12 - i, 1, 2 * i + 1, c);
    }
}

void outils(void) {
    int k, x, y, oui;
    rect(f, 0, 0, VX - 1, VH + 12, GRIS);
    rect(f, VX - 1, 0, 1, VH + 12, NOIR);
    for (k = 0; k < 13; k++) {
        x = 2 + 32 * (k & 1);
        y = 2 + 32 * (k >> 1);
        if (k == 11) { x = 2; y = 194; }
        if (k == 12) { x = 34; y = 194; }
        oui = k == outil_;
        cadre(x, y, 32, 32, oui ? BLEU : GRIS, SOMBRE);
        icone(k, x, y, oui ? BLANC : NOIR);
    }
    for (k = 0; k < 4; k++) {
        x = 2 + 32 * (k & 1);
        y = 226 + 32 * (k >> 1);
        oui = ep == 1 << k;
        cadre(x, y, 32, 32, oui ? BLEU : GRIS, SOMBRE);
        rect(f, x + 7, y + 16 - (1 << k >> 1), 18, 1 << k, oui ? BLANC : NOIR);     /* un trait de cette épaisseur */
    }
    for (k = 0; k < 3; k++) {
        y = 292 + 22 * k;
        cadre(2, y, 64, 21, BLANC, NOIR);
        texte(f, k == 0 ? 6 : 10, y + 3, k == 0 ? "Nouveau" : k == 1 ? "Ouvrir" : "Sauver", NOIR, TRANSPARENT);
    }
}

void palette(void) {
    int k;
    rect(f, 0, YP, LARGE, 36, GRIS);
    rect(f, 0, YP, LARGE, 1, NOIR);
    cadre(28, YP + 14, 32, 20, c2, NOIR);
    cadre(8, YP + 4, 32, 22, c1, NOIR);
    for (k = 0; k < NCOUL; k++) cadre(VX + 24 * k, YP + 6, 22, 24, coul[k], NOIR);
    cadre(456, YP + 6, 24, 24, BLANC, NOIR);
    texte(f, 464, YP + 10, "+", NOIR, TRANSPARENT);
}

char *nom_outil(void) {
    char *t;
    if (outil_ == CRAYON) t = "Crayon";
    else if (outil_ == GOMME) t = "Gomme";
    else if (outil_ == LIGNE) t = "Ligne";
    else if (outil_ == REMPLIR) t = "Remplir";
    else if (outil_ == RECT) t = "Rectangle";
    else if (outil_ == RECTP) t = "Rectangle plein";
    else if (outil_ == ELL) t = "Ellipse";
    else if (outil_ == ELLP) t = "Ellipse pleine";
    else if (outil_ == PIPETTE) t = "Pipette";
    else if (outil_ == TEXTE) t = "Texte";
    else t = "Choisir";
    return t;
}

void etat(void) {
    char t[140], *s;
    rect(f, 0, YE, LARGE, 18, GRIS);
    if (mes[0]) { texte(f, 8, YE + 1, mes, NOIR, TRANSPARENT); return; }
    s = cat(cat(t, nom_outil()), "  ");
    s = cat(nombre(s, ep), " px  ");
    s = cat(nombre(s, px1), ", ");
    s = cat(nombre(s, py1), "   ");
    s = cat(nombre(s, sw), " \xD7 ");
    s = cat(nombre(s, sh), "  ");
    cat(s, nom);
    t[71] = 0;
    texte(f, 8, YE + 1, t, NOIR, TRANSPARENT);
}

void champ_texte(int x, int y, int l, char *s, int actif) {
    char *p;
    int n, k;
    cadre(x, y, l, 24, BLANC, actif ? BLEU : NOIR);
    if (actif) { rect(f, x + 1, y + 22, l - 2, 1, BLEU); }
    n = strlen(s);
    p = n > (l - 16) / 8 ? s + n - (l - 16) / 8 : s;
    k = curs < n ? curs : n;
    if (actif && s + k < p) p = s + k;             /* le curseur reste dans le champ */
    k = actif ? s + k - p : 0;
    if (strlen(p) > (l - 16) / 8) {                /* ... et le texte aussi */
        char t[44];
        strcpy(t, p);
        t[(l - 16) / 8] = 0;
        texte(f, x + 6, y + 4, t, NOIR, TRANSPARENT);
    } else texte(f, x + 6, y + 4, p, NOIR, TRANSPARENT);
    if (actif) rect(f, x + 6 + 8 * k, y + 4, 1, 16, NOIR);      /* mince, au bord de la lettre : elle reste lisible */
}

void bouton(int x, int y, int l, char *s) {
    cadre(x, y, l, 24, BLANC, NOIR);
    texte(f, x + (l - 8 * strlen(s)) / 2, y + 4, s, NOIR, TRANSPARENT);
}

void dialogue(void) {
    int k, y;
    char b[8];
    if (!mode) return;
    cadre(148, 112, 352, 160, GRIS, NOIR);
    rect(f, 149, 113, 350, 22, BLEU);
    texte(f, 156, 116, mode == M_QUEST ? "Dessin non enregistr\xE9" : mode == M_NOUV ? "Nouveau dessin" :
          mode == M_OUVRIR ? "Ouvrir" : mode == M_SAUVER ? "Enregistrer sous" : "Couleur au choix", BLANC, TRANSPARENT);
    if (mode == M_QUEST) {
        texte(f, 164, 160, "Enregistrer ? o / n / \xC9" "chap", NOIR, TRANSPARENT);
        bouton(164, 232, 96, "Oui");
        bouton(276, 232, 96, "Non");
        bouton(388, 232, 96, "Annuler");
        return;
    }
    if (mode == M_NOUV) {
        texte(f, 164, 148, "Largeur (1 \xE0 640)", NOIR, TRANSPARENT);
        champ_texte(372, 144, 64, sl, champ == 0);
        texte(f, 164, 184, "Hauteur (1 \xE0 480)", NOIR, TRANSPARENT);
        champ_texte(372, 180, 64, sh_, champ == 1);
    } else if (mode == M_COUL) {
        for (k = 0; k < 3; k++) {
            y = 142 + 28 * k;
            texte(f, 156, y, k == 0 ? "R" : k == 1 ? "V" : "B", NOIR, TRANSPARENT);
            rect(f, 172, y + 6, 256, 4, SOMBRE);
            cadre(172 + rv[k] - 3, y, 7, 16, BLANC, NOIR);
            nombre(b, rv[k]);
            texte(f, 436, y, b, NOIR, TRANSPARENT);
        }
        cadre(468, 142, 26, 72, rvb(rv[0], rv[1], rv[2]), NOIR);
    } else {
        texte(f, 164, 148, "Nom du fichier :", NOIR, TRANSPARENT);
        champ_texte(164, 172, 320, saisie, 1);
    }
    bouton(276, 232, 96, "OK");
    bouton(388, 232, 96, "Annuler");
}

asm(".include \"adresses.s\"");   /* fait par relie.py */
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
