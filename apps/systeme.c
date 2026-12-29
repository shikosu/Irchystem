/* systeme.c : SYSTEME.IRX, le moniteur du système (rapport 36 §5). Il faut version() >= 0x0F02 (sinon un message, et la fenêtre se
   ferme à la première touche ou au premier clic).

   ---- La fenêtre : « Système », zone utile 560 x 440, fond BLANC, police 8 x 16, pas étirable ----
   y 0-19     en-tête, fond GRIS, trait NOIR en y = 20 : « N » (x 8), « Programme » (x 40), « Processeur » (x 148), « Fen. » (x 420),
              « Code » (x 484).
   y 22-327   une ligne de 18 px par place prise, dans l'ordre des places (la k-ième : y = 22 + 18 k) : la place à droite sur x 8-23, le nom en
              x = 40, la barre (cadre SOMBRE x 148-351, 10 px de haut ; dedans le BLEU, 2 px par %), le pourcentage « 12 % » fini en x = 408,
              le nombre de fenêtres fini en x = 450, les mots de code finis en x = 540. Après les programmes : une ligne « noyau et
              attente » (texte SOMBRE), 100 % moins la somme des programmes. Ligne choisie : fond BLEU, texte BLANC.
   y 334      trait SOMBRE. Puis quatre lignes (y = 340, 358, 376, 394) :
              « Programmes 3 sur 16, fenêtres 4 sur 20 » ;
              « Mémoire graphique : 1920 K mots libres, plus grand morceau 1800 K » ;
              « Pile du noyau : 146 mots jamais touchés » ;
              « Depuis 0 j 00:01:23   version 0x0F01   carte v2 » (carte v1 ou v2, « , LINE_V » si elle le sait).
   y 412-435  boutons « Fermer » (12, 412, 96 x 24) et « Arrêter » (120, 412, 96 x 24), BLANC à bord noir, texte SOMBRE s'ils ne peuvent
              pas servir (rien de choisi ; « Arrêter » : aussi soi-même). À droite, en x = 232, le message.

   Un clic sur une ligne la choisit (flèches haut et bas aussi). « Fermer » (ou F) envoie FERMER (terminer(p, 0) : un programme sans
   fenêtre est arrêté tout de suite, c'est le noyau). « Arrêter » (ou A, Suppr) demande, à la place des boutons : « Arrêter NOM de force ? »
   avec « Oui » (312, 412, 56 x 24) et « Non » (376, 412) ; o ou n au clavier, Échap = non. Échap sans question : quitter.
   Messages : « FERMER envoyé à NOM. », « NOM arrêté. », « NOM n'est plus là. ».

   ---- La mesure du processeur ----
   temps_place() (fonction 66, noyau 0x0F02) donne les millisecondes de processeur de chaque place depuis son lancement. Le
   pourcentage est leur avance depuis la mesure d'avant, rapportée au temps écoulé (ms()), environ une seconde. Rien n'est lu dans
   la mémoire du noyau. Coût : une IMAGE par image pour compter le temps, un dessin par seconde. */
#include "irx.h"
#include "im1.h"
#include "plus.h"

enum { L = 560, H = 440, NP = 16 };

int f, moi;
int pris[NP], fen[NP], code[NP], pct[NP];
char noms[NP][13];
int ligne_place[NP + 1], nlignes;
int choisi = -1;                   /* la place choisie */
char choisi_nom[13];
int question;                      /* la place qu'on demande d'arrêter, ou -1 (voir main) */
char mes[48];
unsigned t_mesure;
unsigned ms_avant[NP];             /* le temps de chaque place à la mesure d'avant : le mot faible suffit, il avance de 1 000 au plus */
int connu[NP];                     /* ms_avant[p] est bon */

char *cat(char *d, char *s) { while (*s) *d++ = *s++; *d = 0; return d; }

char *nombre(char *d, unsigned n) {
    if (n >= 10) d = nombre(d, n / 10);
    *d++ = '0' + n % 10;
    *d = 0;
    return d;
}

void droite(int x, int y, unsigned n, char *suite, int encre) {  /* le nombre et sa suite, finis en x */
    char b[16];
    cat(nombre(b, n), suite);
    texte(f, x - 8 * strlen(b), y, b, encre, TRANSPARENT);
}

void cadre(int x, int y, int l, int h, int c, int bord) {
    rect(f, x, y, l, h, bord);
    rect(f, x + 1, y + 1, l - 2, h - 2, c);
}

/* ---- les mesures ---- */
void releve(void) {                /* les places : ce que dit le noyau, et le pourcentage depuis la mesure d'avant */
    char n[13];
    int p, t[5], v, ancien;
    unsigned maintenant, dt, d, tp[2];
    maintenant = ms();
    dt = maintenant - t_mesure;
    t_mesure = maintenant;
    for (p = 0; p < NP; p++) {
        ancien = pris[p];
        pris[p] = info_place(p, n, t) == 1;
        pct[p] = 0;
        if (!pris[p]) { connu[p] = 0; continue; }
        if (!ancien || strcmp(n, noms[p])) connu[p] = 0;
        strcpy(noms[p], n);
        fen[p] = t[0];
        code[p] = t[2];
        temps_place(p, tp);
        if (connu[p] && dt) {
            d = tp[1] - ms_avant[p];
            if (d > dt) d = dt;    /* un autre programme de même nom a pris la place entre deux mesures */
            v = dt / 100;
            if (v) pct[p] = (d + (v >> 1)) / v;
        }
        ms_avant[p] = tp[1];
        connu[p] = 1;
        if (pct[p] > 100) pct[p] = 100;
    }
    if (choisi >= 0 && (!pris[choisi] || strcmp(noms[choisi], choisi_nom))) choisi = -1;
    if (question >= 0 && choisi != question) question = -1;
}

/* ---- le dessin ---- */
void barre(int y, int v, int encre) {
    cadre(148, y + 3, 204, 12, BLANC, SOMBRE);
    rect(f, 150, y + 5, 2 * v, 8, BLEU);
    droite(408, y + 1, v, " %", encre);
}

void table(void) {
    int p, k, y, encre, somme;
    rect(f, 0, 21, L, 312, BLANC);
    k = somme = 0;
    for (p = 0; p < NP; p++) {
        if (!pris[p]) continue;
        ligne_place[k] = p;
        y = 22 + 18 * k;
        encre = NOIR;
        if (p == choisi) { rect(f, 2, y, L - 4, 18, BLEU); encre = BLANC; }
        droite(24, y + 1, p, "", encre);
        texte(f, 40, y + 1, noms[p], encre, TRANSPARENT);
        barre(y, pct[p], encre);
        droite(450, y + 1, fen[p], "", encre);
        droite(540, y + 1, code[p], "", encre);
        somme += pct[p];
        k++;
    }
    nlignes = k;
    if (k < 17) {
        y = 22 + 18 * k;
        texte(f, 8, y + 1, "noyau et attente", SOMBRE, TRANSPARENT);
        barre(y, somme < 100 ? 100 - somme : 0, SOMBRE);
    }
}

void infos(void) {
    int v[5], d[4], n, g, y;
    char b[80], *s;
    rect(f, 0, 338, L, 72, BLANC);
    memoire_libre(v, 5);
    s = nombre(cat(b, "Programmes "), NP - v[0]);
    s = cat(nombre(cat(s, " sur 16, fen\xEAtres "), 20 - v[1]), " sur 20");
    texte(f, 8, 340, b, NOIR, TRANSPARENT);
    s = nombre(cat(b, "M\xE9moire graphique : "), (unsigned)v[2] >> 4);
    s = nombre(cat(s, " K mots libres, plus grand morceau "), (unsigned)v[3] >> 4);
    cat(s, " K");
    texte(f, 8, 358, b, NOIR, TRANSPARENT);
    cat(nombre(cat(b, "Pile du noyau : "), v[4]), " mots jamais touch\xE9s");
    texte(f, 8, 376, b, NOIR, TRANSPARENT);
    depuis_depart(d);
    s = nombre(cat(b, "Depuis "), d[0]);
    s = cat(s, " j ");
    for (n = 1; n < 4; n++) {
        *s++ = '0' + d[n] / 10;
        *s++ = '0' + d[n] % 10;
        if (n < 3) *s++ = ':';
    }
    s = cat(s, "   version 0x");
    g = version();
    for (y = 12; y >= 0; y -= 4) *s++ = "0123456789ABCDEF"[g >> y & 15];
    g = carte();
    s = cat(s, g & 2 ? "   carte v2" : "   carte v1");
    if (g & 1) cat(s, ", LINE_V"); else *s = 0;
    texte(f, 8, 394, b, NOIR, TRANSPARENT);
}

void bouton(int x, int l, char *s, int oui) {
    cadre(x, 412, l, 24, BLANC, NOIR);
    texte(f, x + (l - 8 * strlen(s)) / 2, 416, s, oui ? NOIR : SOMBRE, TRANSPARENT);
}

void bas(void) {
    char b[64];
    rect(f, 0, 410, L, H - 410, GRIS);
    bouton(12, 96, "Fermer", choisi >= 0 && choisi != moi);
    bouton(120, 96, "Arr\xEAter", choisi >= 0 && choisi != moi);
    if (question >= 0) {
        cat(cat(cat(b, "Arr\xEAter "), noms[question]), " ?");
        texte(f, 224, 416, b, NOIR, TRANSPARENT);
        bouton(440, 48, "Oui", 1);
        bouton(496, 48, "Non", 1);
    } else texte(f, 232, 416, mes, NOIR, TRANSPARENT);
}

void entete(void) {
    rect(f, 0, 0, L, 20, GRIS);
    rect(f, 0, 20, L, 1, NOIR);
    rect(f, 0, 334, L, 1, SOMBRE);
    texte(f, 8, 2, "N", NOIR, TRANSPARENT);
    texte(f, 40, 2, "Programme", NOIR, TRANSPARENT);
    texte(f, 148, 2, "Processeur", NOIR, TRANSPARENT);
    texte(f, 420, 2, "Fen.", NOIR, TRANSPARENT);
    texte(f, 508, 2, "Code", NOIR, TRANSPARENT);
}

void tout(void) {
    table();
    infos();
    bas();
    montrer(f);
}

/* ---- les gestes ---- */
void choisit(int p) {
    choisi = p;
    if (p >= 0) strcpy(choisi_nom, noms[p]);
    question = -1;
    mes[0] = 0;
}

void message(int p, char *s) { cat(cat(mes, noms[p]), s); }

int encore_la(int p) {             /* la place porte toujours le même nom */
    char n[13];
    int t[5];
    if (info_place(p, n, t) == 1 && !strcmp(n, noms[p])) return 1;
    message(p, " n'est plus l\xE0.");
    return 0;
}

void ferme_choisi(void) {
    int p;
    p = choisi;
    if (p < 0 || p == moi || !encore_la(p)) return;
    if (!terminer(p, 0)) { cat(cat(mes, "FERMER envoy\xE9 \xE0 "), noms[p]); cat(mes + strlen(mes), "."); }
}

void demande(void) {
    if (choisi >= 0 && choisi != moi) { question = choisi; mes[0] = 0; }
}

void reponse(int oui) {
    int p;
    p = question;
    question = -1;
    if (oui && encore_la(p) && !terminer(p, 1)) message(p, " arr\xEAt\xE9.");
}

void deplace(int d) {              /* la ligne d'avant ou d'après */
    int k;
    if (!nlignes) return;
    for (k = 0; k < nlignes && ligne_place[k] != choisi; k++) ;
    if (k == nlignes) k = d > 0 ? 0 : nlignes - 1;
    else k = (k + d + nlignes) % nlignes;
    choisit(ligne_place[k]);
}

void clic(int x, int y) {
    if (y >= 22 && y < 22 + 18 * nlignes) { choisit(ligne_place[(y - 22) / 18]); return; }
    if (y < 412 || y >= 436) return;
    if (question >= 0) {
        if (x >= 440 && x < 488) reponse(1);
        else if (x >= 496 && x < 544) reponse(0);
    } else if (x >= 12 && x < 108) ferme_choisi();
    else if (x >= 120 && x < 216) demande();
}

int touche(int c) {                /* 0 : quitter */
    if (c >= 'A' && c <= 'Z') c += 32;
    if (question >= 0) {
        if (c == 'o') reponse(1);
        else if (c == 'n' || c == T_ECHAP) reponse(0);
        return 1;
    }
    if (c == T_ECHAP) return 0;
    if (c == T_HAUT) deplace(-1);
    else if (c == T_BAS) deplace(1);
    else if (c == 'f') ferme_choisi();
    else if (c == 'a' || c == T_SUPPR) demande();
    return 1;
}

int trop_vieux(void) {
    struct evt e;
    f = fenetre("Syst\xE8me", 360, 48);
    if (f < 0) return 1;
    effacer(f, GRIS);
    texte(f, 8, 8, "Il faut un noyau 0x0F02 ou plus r\xE9" "cent.", NOIR, TRANSPARENT);
    montrer(f);
    for (;;) {
        evenement(f, &e);
        if (e.type == FERMER || e.type == TOUCHE || e.type == APPUI) return 1;
    }
}

int main(void) {
    struct evt e;
    if (version() < 0x0F02) return trop_vieux();
    f = fenetre("Syst\xE8me", L, H);
    if (f < 0) return 1;
    moi = ma_place();
    question = -1;
    effacer(f, BLANC);
    t_mesure = ms();
    releve();
    entete();
    tout();
    images(f, 1);
    for (;;) {
        evenement(f, &e);
        if (e.type == FERMER) break;
        if (e.type == IMAGE) {
            if (ms() - t_mesure < 1000) continue;
            releve();
            tout();
            continue;
        }
        if (e.type == APPUI && e.boutons == B_GAUCHE) clic(e.x, e.y);
        else if (e.type == TOUCHE) { if (!touche(e.touche)) break; }
        else continue;
        table();
        bas();
        montrer(f);
    }
    fermer_fenetre(f);
    return 0;
}
