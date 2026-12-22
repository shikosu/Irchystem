#!/usr/bin/env python3
"""test_progs.py : les programmes d'essai (progs.py) tournent sur le FAUX noyau (faux.py) et font ce qu'ils disent ; leur dessin = les ops du modèle."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import progs   # noqa: E402
import faux    # noqa: E402

bad = []

def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)

def norm(o):
    return tuple(v if isinstance(v, str) else v & 0xFFFF for v in o)

def ops_du_journal(j, f=0):
    """Les appels de dessin du journal vers f, remis sous la forme des ops du modèle."""
    out = []
    for nom, a in j:
        if nom in ('effacer', 'rect', 'ligne', 'texte', 'copie') and a[0] == f:
            out.append(norm((nom,) + tuple(a[1:])))
    return out

progs.tout_compiler()
P = lambda n: os.path.join(progs.GEN, n + '.IRX')

j, u = faux.lancer(P('ECHO'), [(4, 0, 10, 20, 1, 0, 0), (5, 0, 11, 21, 1, 0, 0), (6, 0, 0, 0, 0, 0x61, 2), (2, 0, 0, 0, 0, 0, 0), (1, 0, 0, 0, 0, 0, 0)])
check('ECHO : dessin de départ = ops_fixes(0), puis montrer', ops_du_journal(j) == [norm(o) for o in progs.ops_fixes(0)] and ('montrer', [0]) in j, str(j[:12]))
check('ECHO : les événements écrits (IMAGE ignoré) et FIN 3 sur FERMER',
      u == '@ECHO OUVERT 0\n@ECHO E 4 0 10 20 1 0 0\n@ECHO E 5 0 11 21 1 0 0\n@ECHO E 6 0 0 0 0 97 2\n@ECHO E 1 0 0 0 0 0 0\n@ECHO FIN 3\n', repr(u))
check('ECHO : FERMER -> quitter(3) (valeur de retour de main)', j[-1] == ('quitter', [3]), str(j[-1]))

j, u = faux.lancer(P('ECHO'), [(6, 0, 0, 0, 0, 0x78, 0)])
check('ECHO : touche x -> quitter(7)', j[-1] == ('quitter', [7]) and u.endswith('@ECHO FIN 7\n'), str(j[-1:]) + repr(u))

j, u = faux.lancer(P('ANIM'), [(2, 0, 0, 0, 0, 0, 0)] * 61)
ops = ops_du_journal(j)
dern = ops[-3:]
check('ANIM : après 61 IMAGE le dessin est ops_anim(61) ; images(f,1) appelé ; "@ANIM I 61" écrit',
      ('images', [0, 1]) in j and [norm(o) for o in progs.ops_anim(61)] == dern and u.endswith('@ANIM I 61\n'), str(dern) + repr(u[-30:]))

j, u = faux.lancer(P('CARRE'), [(3, 0, 100, 50, 0, 0, 0), (3, 0, 7, 9, 0, 0, 0)])
ops = ops_du_journal(j)
check('CARRE : suit le pointeur (dernier dessin = ops_carre(7, 9))', [norm(o) for o in progs.ops_carre(7, 9)] == ops[-2:], str(ops[-3:]))

j, u = faux.lancer(P('DEUX'), [(3, 1, 4, 4, 0, 0, 0), (4, 1, 5, 5, 1, 0, 0), (6, 0, 0, 0, 0, 0x61, 0), (6, 0, 0, 0, 0, 0x71, 0)])
check('DEUX : deux fenêtres, écoute B puis tout (-1)', u == '@DEUX OUVERT 0\n@DEUX OUVERT 1\n@DEUX E 3 1 4 4 0 0 0\n@DEUX E 4 1 5 5 1 0 0\n@DEUX LIT 0\n@DEUX E 6 0 0 0 0 97 0\n@DEUX E 6 0 0 0 0 113 0\n@DEUX FIN 5\n'
      and ('evenement', [1, 49141 - 0]) is not None, repr(u))
ev = [a for n, a in j if n == 'evenement']
check('DEUX : evenement(1, ..) deux fois, puis evenement(-1, ..)', [a[0] for a in ev] == [1, 1, 65535, 65535], str(ev))

j, u = faux.lancer(P('LANCE'), [(6, 0, 0, 0, 0, 0x6C, 0)])
check('LANCE : lancer("ECHO2.IRX") sur la touche l', ('lancer', ['ECHO2.IRX']) in j, str(j[-3:]))

j, u = faux.lancer(P('IMPAIR'), [])
check('IMPAIR : fenêtre 131 x 90 et titre long', j[0] == ('fenetre', ['Un titre assez long pour depasser', 131, 130]), str(j[0]))
sys.exit(1 if bad else 0)
