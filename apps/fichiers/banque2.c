/* banque2.c : la deuxième banque de code du gestionnaire de fichiers (rapports 34 et 16) : ce que l'on voit, les textes composés,
   et la lecture de la carte secteur par secteur. Elle n'a pas de variable à elle ; aucune valeur de départ. */
#include "irx.h"
#include "im1.h"
#include "banques.h"
#define G extern
#include "vars.h"
#include "appels.h"
#include "commun.c"

/* ---- le dessin ---- */
void cadre(int x, int y, int l, int h, int c) {
    rect(f, x, y, l, 1, c);
    rect(f, x, y + h - 1, l, 1, c);
    rect(f, x, y, 1, h, c);
    rect(f, x + l - 1, y, 1, h, c);
}

void icone(int x, int y, int g) {
    int k;
    if (g == G_DOSSIER) {
        rect(f, x, y + 2, 7, 3, NOIR);
        rect(f, x + 1, y + 3, 5, 2, 0xFE60);
        rect(f, x, y + 4, 16, 11, NOIR);
        rect(f, x + 1, y + 5, 14, 9, 0xFE60);
    } else if (g == G_PROG) {
        rect(f, x + 1, y + 2, 14, 12, BLANC);
        rect(f, x + 1, y + 2, 14, 4, BLEU);
        cadre(x, y + 1, 16, 14, NOIR);
        rect(f, x + 3, y + 8, 6, 1, SOMBRE);
        rect(f, x + 3, y + 11, 9, 1, SOMBRE);
    } else if (g == G_IMAGE) {
        rect(f, x + 1, y + 2, 14, 12, 0x9E1F);
        cadre(x, y + 1, 16, 14, NOIR);
        rect(f, x + 3, y + 4, 3, 3, 0xFE60);
        for (k = 0; k < 6; k++) rect(f, x + 9 - k, y + 8 + k, 2 * k + 1, 1, 0x2444);
    } else if (g == G_OBJET) {
        rect(f, x, y, 16, 16, BLANC);
        cadre(x + 1, y + 5, 10, 10, 0xB000);
        cadre(x + 5, y + 1, 10, 10, 0xB000);
        ligne(f, x + 1, y + 5, x + 5, y + 1, 0xB000);
        ligne(f, x + 10, y + 5, x + 14, y + 1, 0xB000);
        ligne(f, x + 1, y + 14, x + 5, y + 10, 0xB000);
        ligne(f, x + 10, y + 14, x + 14, y + 10, 0xB000);
    } else {
        rect(f, x + 2, y, 12, 16, BLANC);
        cadre(x + 2, y, 12, 16, NOIR);
        if (g == G_TEXTE) for (k = 4; k < 14; k += 3) rect(f, x + 4, y + k, 8, 1, SOMBRE);
        else {
            rect(f, x + 9, y, 5, 5, GRIS);
            cadre(x + 9, y, 5, 5, NOIR);
        }
    }
}

void champ(int y) {                /* le nom qu'on écrit, sur la ligne */
    rect(f, 25, y, 108, RH, BLANC);
    cadre(25, y, 108, RH, NOIR);
    texte(f, 28, y + 1, saisie, NOIR, BLANC);
    rect(f, 28 + 8 * pos, y + 2, saisie[pos] ? 1 : 2, 14, NOIR);      /* mince devant une lettre, pour ne pas la cacher */
}

void dessine_ligne(int k) {        /* la k-ième ligne montrée */
    int i, y, fond, enc;
    char s[20];
    i = haut + k;
    y = YL + RH * k;
    if (mode == M_NOM && ren < 0) {      /* un nouveau dossier : sa ligne en tête */
        if (!k) {
            rect(f, 0, y, L - 12, RH, BLANC);
            icone(6, y + 1, G_DOSSIER);
            champ(y);
            return;
        }
        i--;
    }
    fond = i < ne && sel[i] ? BLEU : BLANC;
    enc = i < ne && sel[i] ? BLANC : NOIR;
    rect(f, 0, y, L - 12, RH, fond);
    if (i >= ne) return;
    ent_lit(i, ent);
    icone(6, y + 1, ent_genre(ent));
    texte(f, 28, y + 1, ent, enc, fond);
    if (ent_genre(ent) == G_DOSSIER) strcpy(s, "dossier");
    else nombre(s, ent[14], ent[15]);
    texte(f, L - 20 - 8 * strlen(s), y + 1, s, enc, fond);
    if (mode == M_NOM && i == ren) champ(y);
    if (cible_g == i) cadre(1, y, L - 14, RH, NOIR);
}

int ascenseur(int *y) {
    int t, h;
    t = RH * NR - 4;
    if (ne <= NR) { *y = YL + 2; return t; }
    h = t / (ne / NR + 1);
    if (h < 12) h = 12;
    *y = YL + 2 + mulhu(haut * (65535u / (ne - NR)), t - h + 1);
    return h;
}

void dessine_liste(void) {
    int k, y, h;
    for (k = 0; k < NR; k++) dessine_ligne(k);
    rect(f, 0, YL + RH * NR, L - 12, H - BAS - YL - RH * NR, BLANC);
    rect(f, L - 12, YL, 12, H - BAS - YL, GRIS);
    if (ne <= NR) return;
    h = ascenseur(&y);
    rect(f, L - 10, y, 8, h, SOMBRE);
}

void dessine_chemin(void) {
    char s[80];
    int n, m;
    rect(f, 0, 0, L, YL - 1, GRIS);
    rect(f, 0, YL - 1, L, 1, NOIR);
    rect(f, 2, 2, 20, 17, BLANC);
    cadre(2, 2, 20, 17, NOIR);
    if (cible_g == -2) cadre(3, 3, 18, 15, NOIR);
    texte(f, 8, 3, "^", ici[1] ? NOIR : SOMBRE, TRANSPARENT);
    n = strlen(ici);
    m = (L - 34) >> 3;
    if (m > 70) m = 70;
    if (n <= m) strcpy(s, ici);
    else cat(cat(s, "..."), ici + n - m + 3);
    texte(f, 28, 3, s, NOIR, TRANSPARENT);
}

/* ---- les boutons ---- */
char *nom_bouton(int b) {
    if (b == B_OUVRIR) return "Ouvrir";
    if (b == B_COPIER) return "Copier";
    if (b == B_COUPER) return "Couper";
    if (b == B_COLLER) return "Coller";
    if (b == B_RENOMMER) return "Renommer";
    return b == B_SUPPR ? "Suppr." : "+Doss.";
}

int x_bouton(int b) { return b <= B_RENOMMER ? 3 + 60 * b : 319 + 60 * (b - B_SUPPR); }
int l_bouton(int b) { return b == B_RENOMMER ? 74 : 58; }

void bouton(int x, int y, int l, char *s, int encre) {
    rect(f, x, y, l, 22, BLANC);
    cadre(x, y, l, 22, NOIR);
    texte(f, x + ((l - 8 * strlen(s)) >> 1), y + 3, s, encre, TRANSPARENT);
}

int bouton_a(int x, int y) {
    int b;
    if (y < H - BAS + 2 || y >= H - BAS + 24) return -1;
    for (b = 0; b < NBT; b++) if (x >= x_bouton(b) && x < x_bouton(b) + l_bouton(b)) return b;
    return -1;
}

void fond_bas(void) {
    rect(f, 0, H - BAS, L, BAS, GRIS);
    rect(f, 0, H - BAS, L, 1, NOIR);
}

void dessine_boutons(void) {
    int b;
    fond_bas();
    for (b = 0; b < NBT; b++) bouton(x_bouton(b), H - BAS + 2, l_bouton(b), nom_bouton(b), peut(b) ? NOIR : SOMBRE);
}

void dessine_etat(void) {
    char s[80], *p;
    int i, n;
    unsigned h, l;
    rect(f, 0, H - 26, L, 26, GRIS);
    rect(f, 0, H - 26, L, 1, NOIR);
    if (msg[0]) {
        for (i = 0; msg[i] && i < (L - 8) >> 3 && i < 78; i++) s[i] = msg[i];
        s[i] = 0;
        texte(f, 6, H - 21, s, NOIR, TRANSPARENT);
        return;
    }
    n = nsel();
    if (n) {
        h = l = 0;
        for (i = 0; i < ne; i++) if (sel[i]) {
            ent_lit(i, ent);
            if (ent_genre(ent) != G_DOSSIER) {
                l += ent[15];
                if (l < (unsigned)ent[15]) h++;
                h += ent[14];
            }
        }
        p = nb(s, n);
        p = cat(p, n > 1 ? " choisis, " : " choisi, ");
        p = nombre(p, h, l);
        cat(p, " octets");
    } else if (!ne) strcpy(s, "dossier vide");
    else cat(nb(s, ne), ne > 1 ? " \xE9l\xE9ments" : " \xE9l\xE9ment");
    texte(f, 6, H - 21, s, NOIR, TRANSPARENT);
    if (libre_et == 1) strcpy(s, "place : calcul...");
    else if (libre_et) strcpy(s, "place : ?");
    else {
        h = libre_t[0];
        l = libre_t[1];
        if (h || l >= 10240) cat(nb(s, h << 6 | l >> 10), " Mo libres");
        else cat(nb(s, l), " Ko libres");
    }
    texte(f, L - 6 - 8 * strlen(s), H - 21, s, NOIR, TRANSPARENT);
}

/* ---- les questions ---- */
char *reponse(int k) {
    if (qui == Q_SUPPR) return k ? "Annuler" : "Supprimer";
    if (qui == Q_REMPL) return k == 0 ? "Remplacer" : k == 1 ? "Passer" : "Annuler";
    if (qui == Q_PROT) return k ? "Annuler" : "Continuer";
    return k ? "Continuer" : "Arr\xEAter";
}

int n_rep(void) { return qui == Q_REMPL ? 3 : 2; }

int x_rep(int k) {
    int i, x;
    for (i = 0, x = 6; i < k; i++) x += 8 * strlen(reponse(i)) + 24;
    return x;
}

int reponse_a(int x, int y) {
    int k;
    if (y >= H - 25 && y < H - 3)
        for (k = 0; k < n_rep(); k++)
            if (x >= x_rep(k) && x < x_rep(k) + 8 * strlen(reponse(k)) + 16) return k;
    return -1;
}

void dessine_question(void) {
    int k, x, l;
    fond_bas();
    texte(f, 6, H - BAS + 6, qtexte, NOIR, TRANSPARENT);
    for (k = 0; k < n_rep(); k++) {
        x = x_rep(k);
        l = 8 * strlen(reponse(k)) + 16;
        bouton(x, H - 25, l, reponse(k), NOIR);
        if (k == n_rep() - 1) cadre(x + 1, H - 24, l - 2, 20, NOIR);     /* la réponse d'Entrée et d'Échap */
    }
}

/* ---- l'avancement ---- */
void dessine_travail(void) {
    char s[64], *p;
    unsigned d, t;
    int l;
    fond_bas();
    p = cat(s, job == J_COPIE ? "Copie" : job == J_DEPL ? "D\xE9placement" : "Suppression");
    if (ph == PH_EXAMEN) cat(p, " : examen...");
    else cat(cat(p, " : "), nm);
    texte(f, 6, H - BAS + 6, s, NOIR, TRANSPARENT);
    l = L - 100;
    rect(f, 6, H - 22, l, 16, BLANC);
    cadre(6, H - 22, l, 16, NOIR);
    if (ph != PH_EXAMEN) {
        d = job == J_COPIE ? avc : fait + faitd;
        t = job == J_COPIE ? tot : nf + nd;
        while (t > 100) { t >>= 1; d >>= 1; }
        if (d > t) d = t;
        if (t) rect(f, 7, H - 21, d * (l - 2) / t, 14, BLEU);
    }
    bouton(L - 82, H - 25, 76, "Arr\xEAter", NOIR);
}

void dessine_bas(void) {
    if (mode == M_QUEST) dessine_question();
    else if (job && ph) dessine_travail();
    else {
        dessine_boutons();
        dessine_etat();
    }
}

void dessine(void) {
    dessine_chemin();
    dessine_liste();
    dessine_bas();
}

/* ---- les textes composés ---- */
void ajoute_erreur(char *d, int r) {
    char *s;
    if (r == -1) s = "introuvable";
    else if (r == -2) s = "c'est un dossier";
    else if (r == -3) s = "ce n'est pas un dossier";
    else if (r == -4) s = "existe d\xE9j\xE0";
    else if (r == -5) s = "dossier pas vide";
    else if (r == -6) s = "nom invalide";
    else if (r == -7) s = "carte pleine";
    else if (r == -8) s = "erreur de la carte SD";
    else if (r == -9) s = "occup\xE9";
    else s = "impossible";
    strcpy(d + strlen(d), s);
}

void bilan(char *d) {
    char *p;
    if (job == J_DEPL) {
        p = compte(d, fait, "\xE9l\xE9ment");
        p = cat(p, fait > 1 ? " d\xE9plac\xE9s" : " d\xE9plac\xE9");
    } else {
        p = d;
        if (fait || !faitd) p = compte(p, fait, "fichier");
        if (fait && faitd) p = cat(p, " et ");
        if (faitd) p = compte(p, faitd, "dossier");
        p = cat(p, job == J_COPIE ? " copi\xE9" : " supprim\xE9");
        if (fait + faitd > 1) p = cat(p, "s");
    }
    if (passe) cat(nb(cat(p, ", "), passe), passe > 1 ? " pass\xE9s" : " pass\xE9");
}

void texte_suppr(void) {
    char s[120], *p;
    p = cat(s, "Supprimer ");
    lire_banque(bk_j, 0, ent, NNOM);
    if (nit == 1 && !nd) p = cat(p, ent);
    else if (nit == 1 && nd == 1 && !nf) p = cat(cat(p, "le dossier vide "), ent);
    else if (nit == 1) {
        p = cat(cat(p, ent), " : ");
        p = compte(p, nf, "fichier");
        if (nd > 1) p = compte(cat(p, ", "), nd - 1, "dossier");
    } else {
        if (nf) p = compte(p, nf, "fichier");
        if (nf && nd) p = cat(p, " et ");
        if (nd) p = compte(p, nd, "dossier");
    }
    cat(p, " ?");
    s[53] = 0;
    strcpy(qtexte, s);
}

void texte_glisser(int c, int copie_la) {
    char *p;
    p = cat(msg, copie_la ? "Copier " : "D\xE9placer ");
    p = compte(p, nsel(), "\xE9l\xE9ment");
    if (c == -2) cat(p, " vers le dossier parent");
    else if (c >= 0) {
        ent_lit(c, ent);
        cat(cat(p, " dans "), ent);
    } else cat(p, "...");
}

void texte_orphelin(char *d, char *nom, int r) {
    char *p;
    d[0] = 0;
    if (r == -8) strcpy(d, "carte illisible");
    else ajoute_erreur(d, r);
    p = cat(cat(cat(d + strlen(d), " ; ancien "), nom), " : dans ~R0.TMP");
    p[-5] = orph;
}

int interdit(int c) {
    char *q;
    for (q = "\"*+,/:;<=>?[\\]|"; *q; q++) if (*q == c) return 1;
    return c <= ' ' || c >= 127;
}

void texte_refus(int c) {
    char *p;
    if (c == ' ') strcpy(msg, "pas d'espace dans un nom");
    else if (!interdit(c)) strcpy(msg, "12 caract\xE8res au plus");
    else {
        p = cat(msg, "caract\xE8re refus\xE9 dans un nom : ");
        p[0] = c;
        p[1] = 0;
    }
}

void texte_conflit(void) {
    char *p;
    p = compte(qtexte, nconf, "fichier");
    cat(p, nconf > 1 ? " existent d\xE9j\xE0" : " existe d\xE9j\xE0");
}

/* ---- la source d'une copie, secteur par secteur (comme medias.c) ---- */
int sd_x(int b) {
    SD_DATA = b;
    while (SD_STATUS & 1) ;
    return SD_DATA;
}

int sd_lit(unsigned h, unsigned l, unsigned *d) {  /* le secteur (h, l) dans d ; 1 si tout va bien */
    unsigned i;
    int r;
    SD_CTRL = 2;
    sd_x(0xFF);
    SD_CTRL = 3;
    sd_x(0x51);                    /* CMD17 */
    sd_x(h >> 8); sd_x(h & 255); sd_x(l >> 8); sd_x(l & 255);
    sd_x(0xFF);
    for (i = 0; i < 10 && (r = sd_x(0xFF)) & 0x80; i++) ;
    if (r == 0) {
        for (i = 0; i < 40000 && (r = sd_x(0xFF)) != 0xFE; i++) ;
        if (r == 0xFE) {
            SD_WORD = 0;
            for (i = 0; i < 256; i++) {
                while (SD_STATUS & 1) ;
                *d++ = SD_WORD;
            }
            while (SD_STATUS & 1) ;
        }
    } else r = 0;
    SD_CTRL = 2;
    sd_x(0xFF);
    return r == 0xFE;
}

/* La géométrie de la carte, chez le moniteur (os/moniteur.h). */
#define FS_SH  (*(unsigned *)0x7EA1)
#define FS_FAT ((unsigned *)0x7EA3)
#define FS_DAT ((unsigned *)0x7EA7)

unsigned retourne(unsigned v) { return v << 8 | v >> 8; }

int secteur(void) {
    unsigned h, l, a;
    if (cls == 1 << FS_SH) {       /* cluster suivant : son numéro est dans la FAT, 128 par secteur */
        cls = 0;
        l = FS_FAT[0] + (clh << 9 | cll >> 7);
        h = FS_FAT[1] + (clh >> 7) + (l < FS_FAT[0]);
        if (!fok || h != fah || l != fal) {
            fok = sd_lit(h, l, fat);
            fah = h; fal = l;
            if (!fok) return 0;
        }
        a = (cll & 127) << 1;
        cll = retourne(fat[a]);
        clh = retourne(fat[a + 1]) & 0x0FFF;
        if (clh == 0x0FFF && cll >= 0xFFF7) return 0;
    }
    if (!clh && cll < 2) return 0;
    h = clh - (cll < 2);
    l = cll - 2;
    if (FS_SH) { h = h << FS_SH | l >> 16 - FS_SH; l <<= FS_SH; }
    a = l + FS_DAT[0];
    h += FS_DAT[1] + (a < l);
    l = a + cls;
    h += l < a;
    cls++;
    return sd_lit(h, l, sec);
}

asm(".include \"adresses.s\"");   /* fait par relie.py */
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
