#!/usr/bin/env python3
"""progs.py : les programmes d'essai du banc du noyau (rapport 05), écrits d'après le contrat seul : MA table (tnoyau.h), MON départ (irx_depart.s).

Chaque programme est décrit par un dictionnaire ; le même dictionnaire sert à fabriquer le source C et à refaire le contenu attendu de sa
fenêtre (ecran.py). Sortie de chaque programme sur l'UART, une ligne par message, préfixée de « @NOM » :
  @NOM OUVERT f           la fenêtre est créée (f = numéro rendu par fenetre())
  @NOM E t f x y b k m    un événement reçu (type, f, x, y, boutons, touche, mods) ; les IMAGE ne sont pas écrits, sauf pour 'anim'
  @NOM I n                (anim) l'image numéro n a été dessinée
  @NOM FIN code           le programme va quitter avec ce code
Compilation : cc -t 0xC000 -d 0xA000 -s irx_depart.s, as, puis le fichier s'appelle NOM.IRX.
"""
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
GEN = os.path.join(ICI, 'gen')
CC = os.path.join(IRCH, 'build', 'cc.mac')
AS = os.path.join(IRCH, 'build', 'as.mac')

# couleurs RGB565 utilisées par les programmes (arbitraires, bien distinctes du cadre)
BLEU, ROUGE, VERT, JAUNE, BLANC, NOIR0, VIOLET = 0x001F, 0xF800, 0x07E0, 0xFFE0, 0xFFFF, 0x0000, 0x780F
TRANSP = 0xF81F          # contrat 05 v0.4 : papier transparent (−1 est BLANC, opaque)

# ---- contenu dessiné : les mêmes opérations pour le C et pour le modèle d'écran ----
def ops_fixes(motif):
    """Le dessin de départ d'une fenêtre : motif = 0, 1, 2 (couleurs différentes pour reconnaître chaque fenêtre)."""
    fonds = (0xD69A, 0xAFE5, 0xFE60)
    bar = (ROUGE, BLEU, VIOLET)[motif]
    return [('effacer', fonds[motif]),
            ('rect', 10, 10, 60, 40, bar),
            ('ligne', 0, 0, 79, 59, NOIR0),
            ('ligne', 79, 0, 0, 59, NOIR0),
            ('texte', 12, 70, 'Fenetre %d' % motif, NOIR0, TRANSP),
            ('texte', 12, 90, 'AaBb 123', BLANC, NOIR0),
            ('copie', 10, 10, 30, 20, 100, 10)]

def ops_anim(n):
    return [('effacer', NOIR0), ('rect', 10, 10, (n % 50) * 4 + 4, 30, JAUNE), ('texte', 10, 60, 'n=%d' % n, BLANC, NOIR0)]

def ops_carre(x, y):
    return [('effacer', 0x39E7), ('rect', x - 8, y - 8, 16, 16, ROUGE)]

# ---- les programmes ----
PROGS = {
    # fenêtre fixe qui écrit tous ses événements ; FERMER -> code 3, touche 'q' -> return 5, 'x' -> quitter(7)
    'ECHO':  dict(mode='echo',  titre='Echo',   l=300, h=160, motif=0),
    'ECHO2': dict(mode='echo',  titre='Deux',   l=240, h=140, motif=1),
    'ECHO3': dict(mode='echo',  titre='Trois',  l=200, h=120, motif=2),
    # animée par IMAGE : un dessin qui dépend du numéro d'image
    'ANIM':  dict(mode='anim',  titre='Anim A', l=260, h=110),
    'ANIM2': dict(mode='anim',  titre='Anim B', l=200, h=110),
    # le carré suit le pointeur (BOUGE)
    'CARRE': dict(mode='carre', titre='Carre',  l=320, h=200),
    # deux fenêtres A et B ; n'écoute que B jusqu'au premier APPUI dans B, puis lit tout (-1) : file d'événements de A
    'DEUX':  dict(mode='deux',  titre='Fen A',  l=120, h=80, titre_b='Fen B', lb=300, hb=200),
    # lance ECHO2.IRX sur la touche 'l'
    'LANCE': dict(mode='lance', titre='Lance',  l=220, h=100, cible='ECHO2.IRX'),
    # largeur impaire et titre long
    # occupe le processeur 150 ms sans rendre la main (le noyau doit écrire son nom sur l'UART)
    'HOG':   dict(mode='hog',   titre='Hog',    l=200, h=100, ms=150),
    # affiche version(), ecran_large(), ecran_haut(), carte()
    'INFO':  dict(mode='info',  titre='Info',   l=200, h=60),
    # écrit un repère dans ses 14 banques en plus, attend 40 images, relit
    'BANQ':  dict(mode='banq',  titre='Banq A', l=180, h=60, marque=1000),
    'BANQ2': dict(mode='banq',  titre='Banq B', l=180, h=60, marque=2000),
    # écrit puis relit le mot 0xA000 de banques données (n banques à partir de `banque`) : diagnostic
    'POKE':  dict(mode='poke',  titre='Poke',   l=100, h=40, banque=82, n=14),
    'POKE1': dict(mode='poke',  titre='Poke1',  l=100, h=40, banque=100, n=2),
    # même chose, mais A est animée : ses IMAGE s'accumulent pendant que le programme n'écoute que B
    'DEUXI': dict(mode='deux',  titre='Fen A',  l=120, h=80, titre_b='Fen B', lb=300, hb=200, images=True),
    # ignore FERMER (le noyau doit l'arrêter de force après 60 images quand on quitte Irchystem)
    'SOURD': dict(mode='echo',  titre='Sourd',  l=200, h=100, motif=1, sourd=True),
    # v0.4 : papier BLANC (−1) opaque, papier TRANSPARENT (0xF81F) transparent, papier noir
    'PAPIER': dict(mode='echo', titre='Papier', l=200, h=130, motif=0, ops=[('effacer', 0x39E7), ('texte', 8, 8, 'Opaque blanc', NOIR0, 0xFFFF), ('texte', 8, 30, 'Transparent', NOIR0, TRANSP),
                   ('texte', 8, 52, 'Noir', BLANC, NOIR0), ('texte', 120, 8, 'AB', NOIR0, 0xFFDF),
                   # réécrire : sur BLANC l'ancien texte est effacé (seul « ZZZZZZ » reste), sur TRANSPARENT les deux se superposent
                   ('texte', 8, 74, 'MMMMMM', NOIR0, 0xFFFF), ('texte', 8, 74, 'iiiiii', NOIR0, 0xFFFF),
                   ('texte', 8, 98, 'MMMMMM', NOIR0, TRANSP), ('texte', 8, 98, 'iiiiii', NOIR0, TRANSP)]),
    # v0.8 : encre TRANSPARENT (ancien chemin pour toute la chaîne sur la v2), papier opaque / transparent, caractères coupés par le bord de la zone utile (à droite, en bas)
    'ENCRE': dict(mode='echo', titre='Encre', l=200, h=150, motif=0, ops=[('effacer', 0x39E7), ('texte', 8, 8, 'Encre transp', TRANSP, 0xFFFF), ('texte', 8, 30, 'Rien du tout', TRANSP, TRANSP),
                  ('texte', 8, 52, 'Noir/blanc', NOIR0, 0xFFFF), ('texte', 8, 74, 'Blanc/noir', BLANC, NOIR0), ('texte', 8, 96, 'Papier transp', NOIR0, TRANSP),
                  ('texte', 180, 30, 'ENCRE', TRANSP, 0xFFE0), ('texte', 180, 118, 'COUPE', BLANC, NOIR0), ('texte', 90, 118, 'COU', NOIR0, TRANSP), ('texte', 8, 140, 'Bas coupe', NOIR0, TRANSP)]),
    'IMPAIR': dict(mode='echo', titre='Un titre assez long pour depasser', l=131, h=130, motif=2),
}

def c_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

def c_ops(ops, fvar='f', ind='    '):
    out = []
    for op in ops:
        k = op[0]
        if k == 'texte':
            _, x, y, s, e, p = op
            out.append('%sNK->texte(%s, %d, %d, %s, %d, %d);' % (ind, fvar, x, y, c_str(s), e, p))
        else:
            out.append('%sNK->%s(%s, %s);' % (ind, k, fvar, ', '.join(str(a) for a in op[1:])))
    return '\n'.join(out)

def source(nom, p):
    mode = p['mode']
    motif = p.get('motif', 0)
    s = ['#include "tnoyau.h"',
         'void ev(struct evt *e) { pc(\'@\'); ps("%s"); ps(" E "); pn(e->type); pc(\' \'); pn(e->f); pc(\' \'); pn(e->x); pc(\' \'); pn(e->y);'
         ' pc(\' \'); pn(e->boutons); pc(\' \'); pn(e->touche); pc(\' \'); pn(e->mods); pc(\'\\n\'); }' % nom,
         'void pf(char *s, int n) { pc(\'@\'); ps("%s"); pc(\' \'); ps(s); pc(\' \'); pn(n); pc(\'\\n\'); }' % nom,
         'int bk_ecrire();', 'int bk_lire();', 'int main() {', '    struct evt e; int f, g, n, t, k, i, r;', '    n = 0;']
    A = s.append

    def corps_ouverture():
        A('    f = NK->fenetre(%s, %d, %d);' % (c_str(p['titre']), p['l'], p['h']))
        A('    pf("OUVERT", f);')

    if mode == 'info':
        A('    pf("V", NK->version()); pf("L", NK->ecran_large()); pf("H", NK->ecran_haut()); pf("C", NK->carte());')
    corps_ouverture()
    if mode in ('echo', 'lance', 'deux', 'hog'):
        if mode == 'lance':
            ops = [('effacer', 0xD69A), ('texte', 8, 8, 'Lance ECHO2', NOIR0, TRANSP)]
        elif mode == 'deux':
            ops = [('effacer', 0xD69A), ('rect', 10, 10, 60, 40, ROUGE), ('texte', 8, 56, 'A', NOIR0, TRANSP)]
        else:
            ops = p.get('ops') or ops_fixes(motif)
        A(c_ops(ops))
    if mode == 'deux' and p.get('images'):
        A('    NK->images(f, 1);')
    if mode == 'deux':
        A('    g = NK->fenetre(%s, %d, %d);' % (c_str(p['titre_b']), p['lb'], p['hb']))
        A('    pf("OUVERT", g);')
        A(c_ops([('effacer', 0xFFFF), ('rect', 5, 5, 40, 40, VERT)], 'g'))
        A('    NK->montrer(g);')
    if mode == 'anim':
        A(c_ops(ops_anim(0)))
        A('    NK->images(f, 1);')
    if mode == 'carre':
        A(c_ops([('effacer', 0x39E7)]))
    if mode == 'hog':
        A('    NK->montrer(f);')
        A('    t = NK->ms(); while (NK->ms() - t < %d) ;' % p['ms'])
        A('    pf("HOG", NK->ms() - t);')
    if mode == 'poke':
        A('    NK->montrer(f);')
        A('    for (i = 0; i < %d; i++) { bk_ecrire(%d + i, 700 + i); }' % (p['n'], p['banque']))
        A('    for (i = 0; i < %d; i++) { pf("R", bk_lire(%d + i)); }' % (p['n'], p['banque']))
    if mode == 'banq':
        A('    NK->effacer(f, 0xFFFF);')
    A('    NK->montrer(f);')
    if mode == 'deux':
        A('    while (1) { NK->evenement(g, &e); ev(&e); if (e.type == E_APPUI) break; if (e.type == E_FERMER) { pf("FIN", 3); return 3; } }')
        A('    pf("LIT", 0);')
        A('    while (1) { NK->evenement(-1, &e); ev(&e); if (e.type == E_FERMER) { pf("FIN", 3); return 3; } if (e.type == E_TOUCHE && e.touche == 113) { pf("FIN", 5); return 5; } }')
        A('}')
        return '\n'.join(s) + '\n'
    if mode == 'banq':
        # écrit un repère dans chacune des 14 banques en plus, attend 40 images, relit ; les banques sont à moi seul
        m = p['marque']
        A('    NK->images(f, 1);')
        A('    { int mal = 0, nb = 0;')
        A('      for (i = 0; i < 15; i++) { r = NK->banque(i); pf("B", r); if (r >= 0) nb++; }')
        A('      pf("NB", nb);')
        A('      for (i = 0; i < 14; i++) { r = NK->banque(i); if (r >= 0) bk_ecrire(r, %d + i); }' % m)
        A('      k = 0; while (k < 40) { NK->evenement(f, &e); if (e.type == E_IMAGE) k++; if (e.type == E_FERMER) { pf("FIN", 3); return 3; } }')
        A('      for (i = 0; i < 14; i++) { r = NK->banque(i); if (r >= 0 && bk_lire(r) != %d + i) mal++; }' % m)
        A('      pf("MAL", mal); }')
    A('    while (1) {')
    A('        NK->evenement(%s, &e);' % ('f'))
    if mode == 'anim':
        A('        if (e.type == E_IMAGE) {')
        A('            n = n + 1;')
        A('            NK->effacer(f, 0);')
        A('            NK->rect(f, 10, 10, (n %% 50) * 4 + 4, 30, %d);' % JAUNE)
        A('            { char b[16]; int i = 0, m = n; char c[16]; int j = 0; b[0] = 110; b[1] = 61; j = 2;')
        A('              if (m == 0) { b[j++] = 48; } else { while (m) { c[i++] = 48 + m % 10; m = m / 10; } while (i) b[j++] = c[--i]; }')
        A('              b[j] = 0; NK->texte(f, 10, 60, b, %d, %d); }' % (BLANC, NOIR0))
        A('            NK->montrer(f);')
        A('            pf("I", n);')
        A('            continue;')
        A('        }')
    else:
        A('        if (e.type == E_IMAGE) continue;')
    A('        ev(&e);')
    if p.get('sourd'):                               # ignore FERMER : seul « q » le fait finir
        A('        if (e.type == E_FERMER) { pf("IGNORE", 1); continue; }')
    else:
        A('        if (e.type == E_FERMER) { pf("FIN", 3); return 3; }')
    if mode == 'carre':
        A('        if (e.type == E_BOUGE) {')
        A(c_ops([('effacer', 0x39E7)], ind='            '))
        A('            NK->rect(f, e.x - 8, e.y - 8, 16, 16, %d);' % ROUGE)
        A('            NK->montrer(f);')
        A('        }')
    if mode == 'lance':
        A('        if (e.type == E_TOUCHE && e.touche == 108) { k = NK->lancer(%s); pf("LANCE", k); }' % c_str(p['cible']))
        A('        if (e.type == E_TOUCHE && e.touche == 109) { for (i = 0; i < 20; i++) { k = NK->lancer("ECHO3.IRX"); pf("LANCE", k); } }')
    if mode in ('echo', 'lance', 'hog'):
        alt = ops_fixes((motif + 1) % 3)
        A('        if (e.type == E_TOUCHE && e.touche == 117) {')       # u : dessine autre chose SANS montrer
        A(c_ops(alt, ind='            '))
        A('        }')
        A('        if (e.type == E_TOUCHE && e.touche == 100) NK->montrer(f);')            # d : montre
        A('        if (e.type == E_TOUCHE && e.touche == 112) NK->placer(f, 300, 200);')   # p : placer
        A('        if (e.type == E_TOUCHE && e.touche == 116) NK->titre(f, "Autre titre");')   # t : titre
        A('        if (e.type == E_TOUCHE && e.touche == 99) { NK->fermer_fenetre(f); pf("FERME", 0); return 0; }')   # c
    A('        if (e.type == E_TOUCHE && e.touche == 113) { pf("FIN", 5); return 5; }')
    A('        if (e.type == E_TOUCHE && e.touche == 120) { pf("FIN", 7); NK->quitter(7); }')
    A('    }')
    A('}')
    return '\n'.join(s) + '\n'

def compiler(nom, p=None, force=False):
    """Fabrique gen/NOM.IRX ; rend (chemin, nombre de mots)."""
    os.makedirs(GEN, exist_ok=True)
    c = os.path.join(GEN, nom + '.c')
    with open(c, 'w') as fh:
        fh.write(source(nom, p or PROGS[nom]))
    env = dict(os.environ)
    r = subprocess.run([CC, '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(ICI, 'irx_depart.s'), '-I', ICI, '-I', os.path.join(IRCH, 'lib'), c],
                       capture_output=True, text=True, cwd=IRCH)
    if r.returncode or 'rreur' in r.stdout + r.stderr:
        raise RuntimeError('cc %s : %s%s' % (nom, r.stdout, r.stderr))
    s = os.path.join(GEN, nom + '.s')
    txt = open(s).read()
    i = txt.index('\n', txt.index('.include'))                         # après le .include du départ : bk.s (lecture/écriture d'autres banques)
    open(s, 'w').write(txt[:i + 1] + '.include "%s"\n' % os.path.join(ICI, 'bk.s') + txt[i + 1:])
    imx = os.path.join(GEN, nom + '.IRX')
    r = subprocess.run([AS, '-I', ICI, s, imx], capture_output=True, text=True, cwd=IRCH)
    if r.returncode or 'rreur' in r.stdout + r.stderr:
        raise RuntimeError('as %s : %s%s' % (nom, r.stdout, r.stderr))
    return imx, (os.path.getsize(imx) // 2)

def tout_compiler():
    out = {}
    for nom in PROGS:
        out[nom] = compiler(nom)
    return out

if __name__ == '__main__':
    for nom, (ch, n) in tout_compiler().items():
        print('%-7s %5d mots  %s' % (nom, n, ch))
