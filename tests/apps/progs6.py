#!/usr/bin/env python3
"""progs6.py : les programmes d'essai du banc des applications (rapport 06) : API6 (appelle les fonctions 26 à 33 sur ordre reçu par l'UART) et BONJOUR.C
(le programme que l'on compile DEPUIS le Terminal). Compilés avec MON départ (tests/os/irx_depart.s) et MA table (tnoyau6.h), sans lire lib/irx*.

API6 : une fenêtre animée (images(f,1)) ; à chaque image il lit l'UART ; une commande par ligne :
  F          liste le dossier (dossier(n, ...) pour n = 0, 1, ...)       -> @API6 F n NOM taille(4 chiffres hexa) ... @API6 FFIN dernier_n code_n0
  H h m s    regler_heure(h, m, s)         T  -> @API6 T h m s            B -> @API6 B bureau        G n  aller_bureau(n)
  W          fenetres() -> @API6 W nombre puis @API6 WF i numero x y largeur hauteur bureau
  E f n      envoyer(f, n)                 M  -> @API6 M ms               N  -> @API6 N numéro de MA fenêtre
  O ligne    outil(ligne, tampon, 400) -> @API6 O code, puis @API6 OUT texte pour chaque ligne écrite
  L nom      lancer(nom) -> @API6 L résultat
  Q          quitter(0)
Chaque commande finie écrit @API6 OK."""
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
OS = os.path.join(ICI, '..', 'os')
GEN = os.path.join(ICI, 'gen')
CC = os.path.join(IRCH, 'build', 'cc.mac')
AS = os.path.join(IRCH, 'build', 'as.mac')

API6 = r'''#include "tnoyau6.h"
char ligne[120]; int nl;
char nom[20]; int taille; int tab[240]; char sortie[400];
void ph(int n) { int i, d; for (i = 12; i >= 0; i -= 4) { d = (n >> i) & 15; pc(d < 10 ? 48 + d : 55 + d); } }   /* 4 chiffres hexadécimaux */
void pf(char *s, int n) { ps("@API6 "); ps(s); pc(' '); pn(n); pc('\n'); }
int ent(char **p) {                       /* entier décimal (signé) à la position *p ; saute les espaces */
    int v = 0, neg = 0;
    while (**p == 32) (*p)++;
    if (**p == 45) { neg = 1; (*p)++; }
    while (**p >= 48 && **p <= 57) { v = v * 10 + (**p - 48); (*p)++; }
    return neg ? 0 - v : v;
}
void commande(int f) {
    char *p = ligne + 1; int a, b, c, i, n, r;
    int k = ligne[0];
    if (k == 70) {                        /* F : dossier */
        r = NK->dossier(0, nom, &taille);
        pf("F0", r);
        i = r ? 0 : 1;
        n = 0;
        while (n < 400) {
            r = NK->dossier(i, nom, &taille);
            if (!r) break;
            ps("@API6 F "); pn(i); pc(' '); ps(nom); pc(' '); ph(taille); pc('\n');
            i++; n++;
        }
        ps("@API6 FFIN "); pn(i); pc(' '); pn(n); pc('\n');
    } else if (k == 72) { a = ent(&p); b = ent(&p); c = ent(&p); NK->regler_heure(a, b, c); }
    else if (k == 84) { NK->heure(&a, &b, &c); ps("@API6 T "); pn(a); pc(' '); pn(b); pc(' '); pn(c); pc('\n'); }
    else if (k == 66) { pf("B", NK->bureau()); }
    else if (k == 71) { NK->aller_bureau(ent(&p)); }
    else if (k == 87) {
        n = NK->fenetres(tab, 40);
        pf("W", n);
        for (i = 0; i < n; i++) {
            ps("@API6 WF "); pn(i); for (r = 0; r < 6; r++) { pc(' '); pn(tab[6 * i + r]); } pc('\n');
        }
    }
    else if (k == 69) { a = ent(&p); b = ent(&p); NK->envoyer(a, b); }
    else if (k == 77) { pf("M", NK->ms()); }
    else if (k == 78) { pf("N", f); }
    else if (k == 79) {
        while (*p == 32) p++;
        sortie[0] = 0;
        r = NK->outil(p, sortie, 399);
        pf("O", r);
        ps("@API6 OUT "); i = 0;
        while (sortie[i]) { if (sortie[i] == 10) { pc('\n'); ps("@API6 OUT "); } else pc(sortie[i]); i++; }
        pc('\n');
    }
    else if (k == 76) { while (*p == 32) p++; pf("L", NK->lancer(p)); }
    else if (k == 81) { NK->quitter(0); }
    ps("@API6 OK\n");
}
int main() {
    struct evt e; int f, c;
    f = NK->fenetre("API", 220, 60);
    pf("OUVERT", f);
    NK->effacer(f, 0xFFFF);
    NK->texte(f, 8, 8, "API 26-33", 0, 0xF81F);
    NK->montrer(f);
    NK->images(f, 1);
    nl = 0;
    while (1) {
        NK->evenement(-1, &e);
        if (e.type == E_FERMER) { pf("FIN", 3); return 3; }
        while (UST & 1) {
            c = UDA;
            if (c == 10 || c == 13) { if (nl) { ligne[nl] = 0; commande(f); nl = 0; } }
            else if (nl < 118) ligne[nl++] = c;
        }
    }
}
'''

# le programme que l'on compile depuis le Terminal (pas de dépendance à nos en-têtes : tout est dedans)
BONJOUR_C = r'''struct evt { int type, f, x, y, boutons, touche, mods; };
struct noyau { int (*version)(); int (*fenetre)(); int (*fermer_fenetre)(); int (*titre)(); int (*placer)(); int (*evenement)(); int (*images)();
    int (*montrer)(); int (*effacer)(); int (*rect)(); int (*ligne)(); int (*texte)(); };
int main() {
    struct noyau *nk; struct evt e; int f;
    nk = (struct noyau *)0x1040;
    f = nk->fenetre("Bonjour", 200, 50);
    nk->effacer(f, 0xFFFF);
    nk->texte(f, 8, 8, "Bonjour Irchystem", 0, 0xF81F);
    nk->montrer(f);
    while (1) { nk->evenement(f, &e); if (e.type == 1) return 0; }
}
'''


def compiler_c(nom, src, *, force=False):
    os.makedirs(GEN, exist_ok=True)
    c = os.path.join(GEN, nom + '.c')
    with open(c, 'w') as fh:
        fh.write(src)
    r = subprocess.run([CC, '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(OS, 'irx_depart.s'), '-I', ICI, '-I', OS, '-I', os.path.join(IRCH, 'lib'), c],
                       capture_output=True, text=True, cwd=IRCH)
    if r.returncode or 'rreur' in r.stdout + r.stderr:
        raise RuntimeError('cc %s : %s%s' % (nom, r.stdout, r.stderr))
    s = os.path.join(GEN, nom + '.s')
    r = subprocess.run([AS, '-I', ICI, s, os.path.join(GEN, nom + '.IRX')], capture_output=True, text=True, cwd=IRCH)
    if r.returncode or 'rreur' in r.stdout + r.stderr:
        raise RuntimeError('as %s : %s%s' % (nom, r.stdout, r.stderr))
    return os.path.join(GEN, nom + '.IRX')


# le même programme sous un autre nom (API7) : deux pilotes sur deux bureaux, car une fenêtre d'un bureau caché ne reçoit peut-être plus d'événements (point flou)
# API7 ne lit PAS l'UART (deux lecteurs d'un même UART se volent les octets) : toutes les 20 images il écrit « @API7 B <bureau()> » puis « @API7 OK » ;
# les autres commandes (W, G, E, L…) passent par API6, qui les fait aussi bien (même depuis un bureau caché).
_BOUCLE = """        while (UST & 1) {
            c = UDA;"""
assert _BOUCLE in API6
API7 = API6.replace('@API6', '@API7').replace('"API"', '"API7"').replace(_BOUCLE,
    """        if (e.type == E_IMAGE) { nl++; if (nl >= 20) { nl = 0; pf("B", NK->bureau()); ps("@API7 OK\\n"); } }
        while (0) {
            c = UDA;""")


def tout_compiler():
    out = {'API6': compiler_c('API6', API6), 'API7': compiler_c('API7', API7)}
    out['BONJOUR'] = compiler_c('BONJOUR', BONJOUR_C)        # vérifie au moins que BONJOUR.C est du C valable pour cc (avec notre départ)
    with open(os.path.join(GEN, 'BONJOUR.C'), 'w') as fh:    # (compiler_c l'a écrit en minuscules : le fichier de la carte est BONJOUR.C)
        fh.write(BONJOUR_C)
    return out


if __name__ == '__main__':
    for n, p in tout_compiler().items():
        print(n, os.path.getsize(p) // 2, 'mots')
