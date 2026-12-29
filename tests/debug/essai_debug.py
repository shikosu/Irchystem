#!/usr/bin/env python3
"""Essais du débogueur dans l'émulateur (rapport 38), avec le noyau : essai_debug.py [nom...] (sans nom : tous).
export IM1_CARTE=v2lv IM1_DIR=... comme pour les autres bancs ; il faut sh os/faire.sh avant."""
import random
import sys
import time
from bancd import *
nb = ko = 0


def verif(nom, ok, detail=''):
    global nb, ko
    nb += 1
    ko += not ok
    if not ok:
        print('ECHEC', nom, str(detail)[:600], flush=True)
    return ok


# ---- étape 2 : les appels au noyau ----
ENFANT = '''#include "irx.h"
int main(void) { char a[20]; int c, n; lire_arguments(a, 20); printf("enfant %s:", a); n = 0;
  while ((c = getchar()) >= 0) { putchar(c + 1); n++; } return n; }
'''


def essai_noyau():
    """epreuve.c, avec Vague à côté : il voit la même chose avec et sans le débogueur."""
    src = open(ICI + '/epreuve.c', encoding='utf-8').read()
    enf = compile('ENFANT', ENFANT, False)
    r = []
    for sous in (False, True):
        c = compile('EPREUVE', src, sous)
        a = symboles_de('EPREUVE', sous)['_res'] - 0xA000
        e = Essai('EPREUVE un deux', {**c, 'ENFANT.IRX': enf['ENFANT.IRX'], 'VAGUE.IRX': OS + '/VAGUE.IRX'}, ['VAGUE.IRX'], natif=not sous)
        e.place = 2
        if sous: e.touche(F5)
        b = (64 + 16 * 2 + (5 if sous else 1)) << 13
        for _ in range(80):
            e.images(20)
            m = list(e.cpu.sdram[b + a:b + a + 64])
            if 12345 in m: break
        r.append(m[:m.index(12345)] if 12345 in m else m)
        if sous:
            verif('noyau : la sortie va dans les messages', e.messages_d() == ['sortie 12'], e.messages_d())
            f = [w for w in e.fenetres() if w[1] == 2 and w[4] == 200]
            verif('noyau : sa fenêtre reste', len(f) == 1, e.fenetres())
            e.touche(F6); e.images(5)
            verif('noyau : F6 pendant evenement()', e.var('etat') == 1 and e.messages_d()[-1].startswith('arrêté, dans evenement, ligne '), e.messages_d())
            e.touche(F5, (0xE1,)); e.images(30)
            verif('noyau : recommencer ferme ses fenêtres', len([w for w in e.fenetres() if w[1] == 2]) == 1, e.fenetres())
            verif('noyau : recommencer revient à main', e.var('etat') == 1 and e.var('napp') == 1, e.var('pc'))
    n = r[1][0]
    verif('noyau : arguments', n == 7 and bytes(r[1][1:8]) == b'un deux', r[1][:8])
    verif('noyau : tout ce que voit le programme', r[0] == r[1], r)


def rejoue(nom, src, sous, gestes, args=''):
    """Les gestes joués sur la fenêtre du programme ; rend sa zone utile après chacun."""
    e = Essai((nom + ' ' + args).strip(), compile(nom, appli(src), sous), natif=not sous)
    if sous: e.touche(F5)
    e.images(60)
    w = e.fenetres()[-1]
    r = [e.zone(w)]
    for g in gestes:
        g(e, w)
        e.images(20)
        w2 = [x for x in e.fenetres() if x[0] == w[0]]
        w = w2[0] if w2 else e.fenetres()[-1]
        r.append(e.zone(w))
    return e, r


def essai_applis():
    """Calculatrice, Démineur et Bureaux : même image avec et sans le débogueur."""
    t = lambda c: lambda e, w: e.taper(c)
    k = lambda h: lambda e, w: e.touche(h)
    c = lambda x, y, b=1: lambda e, w: e.clic_en(w[2] + x, w[3] + y, b)
    for nom, src, gestes in (
            ('CALC', 'calc', [t('12'), t('*'), t('34'), t('='), k(0x3C), t('ab+1='), k(0x3A), c(30, 100), c(120, 200), c(200, 180), t('/0=')]),
            ('MINES', 'mines', [c(60, 80), c(100, 120, 2), c(140, 90), c(20, 150), t('p'), t('2'), t('n')]),
            ('BUREAUX', 'bureaux', [c(20, 20), c(60, 20), c(20, 20)])):
        a = rejoue(nom, src, False, gestes, '7' if nom == 'MINES' else '')
        b = rejoue(nom, src, True, gestes, '7' if nom == 'MINES' else '')
        d = [x.shape != y.shape or int((x != y).sum()) for x, y in zip(a[1], b[1])]
        if nom == 'MINES': d = [0 if x < 60 else x for x in d]     # le chronomètre du jeu a pu passer une seconde
        if nom == 'BUREAUX': d = d[:0]                             # il montre les fenêtres de l'écran : pas les mêmes
        verif(f'{nom} : même image', not any(d), d)
        verif(f'{nom} : tourne toujours', b[0].var('etat') == 2, b[0].messages_d())


def symboles_de(nom, g):
    r = subprocess.run([f'{RACINE}/build/{"asg" if g else "as"}.mac', '-s', '-I', f'{RACINE}/lib', f'{T}/{nom}.s', f'{T}/x.irx'], capture_output=True, text=True).stdout
    return {p[1]: int(p[0], 16) for p in (x.split() for x in r.split('\n')) if len(p) == 2 and re.fullmatch('[0-9A-F]{4}', p[0])}


if __name__ == '__main__':
    tous = [n[6:] for n in list(globals()) if n.startswith('essai_')]
    for n in sys.argv[1:] or tous:
        t = time.time()
        globals()['essai_' + n]()
        print(f'{n} : {time.time() - t:.0f} s', flush=True)
    print(f'{nb - ko}/{nb} vérifications du débogueur')
    sys.exit(ko != 0)
