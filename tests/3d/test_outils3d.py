#!/usr/bin/env python3
"""test_outils3d.py : vérifie les outils du banc 3D sur des données fabriquées (décodeur du journal de la carte, comparaison de tracés, règle des LINE_V)."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import numpy as np     # noqa: E402
import ref3d as R      # noqa: E402
import scenarios3d as S   # noqa: E402

bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


class Fx:
    def __init__(self):
        self.res = []

    def ok(self, t, c, d=''):
        self.res.append((bool(c), t, d))


# décodeur : SET_MATRIX (13), VERTEX (5), LINE_V (2), un mot inconnu (1), LINE (6)
mots = [0x1100] + list(range(1, 13)) + [0x1300 | 7, 1, 2, 3, 0xFFFF] + [0x1F00 | 1, (2 << 8) | 3] + [0x2000] + [0x0400, 1, 2, 3, 4, 5]
d = S.decoder(mots)
check('décodeur : SET_MATRIX, VERTEX n°7, LINE_V 1 2 3, mot inconnu sauté, LINE', [(c[1], c[2]) for c in d] == [(0x11, 0), (0x13, 7), (0x1F, 1), (4, 0)] and d[2][3] == [(2 << 8) | 3] and d[1][3] == [1, 2, 3, 0xFFFF], str(d))
check('décodeur : une commande incomplète à la fin est ignorée', len(S.decoder(mots[:-2])) == 3)
check('décodeur sans LINE_V (étape 9) : 0x1F est un code inconnu, son 2e mot aussi', all(c[1] != 0x1F for c in S.decoder(mots, lv=False)))
check('s16 : 0xFFFF → −1, 0x8000 → −32768, 0x7FFF → 32767', (S.s16(0xFFFF), S.s16(0x8000), S.s16(0x7FFF)) == (-1, -32768, 32767))
check('règle des LINE_V : 12 arêtes du cube = 8 commandes ; 1 arête = 1 ; (0,1)(1,2)(2,3) = 2', R.paquets_lineV(R.CUBE_A) == 8 and R.paquets_lineV([0, 1]) == 1 and R.paquets_lineV([0, 1, 1, 2, 2, 3]) == 2)
# comparer_traces : un tracé juste passe, décalé de 3 px échoue, vide échoue
segs = [(20, 30, 200, 90), (200, 90, 150, 250), (150, 250, 20, 30)]
juste = S.masque_segments(segs)
zone = np.where(juste, 0xFFFF, 0).astype(np.uint16)
fx = Fx()
S.comparer_traces(fx, 'tracé juste', zone, segs)
check('comparer_traces : le tracé attendu passe', fx.res[-1][0], fx.res[-1][2])
fx = Fx()
S.comparer_traces(fx, 'décalé', np.roll(zone, 3, 1), segs)
check('comparer_traces : le même tracé décalé de 3 px échoue', not fx.res[-1][0])
fx = Fx()
S.comparer_traces(fx, 'décalé 1 px', np.roll(zone, 1, 0), segs)
check('comparer_traces : décalé de 1 px passe (tolérance d\'un pixel)', fx.res[-1][0], fx.res[-1][2])
fx = Fx()
S.comparer_traces(fx, 'vide', np.zeros_like(zone), segs)
check('comparer_traces : un écran vide échoue', not fx.res[-1][0])
fx = Fx()
S.comparer_traces(fx, 'segment en trop', zone | S.masque_segments([(10, 280, 290, 280)]).astype(np.uint16) * 0xFFFF, segs)
check('comparer_traces : un segment en trop échoue', not fx.res[-1][0])
# géométrie attendue : cube de face, vue 0 : sommets symétriques autour du centre
pc = S.pts_cube(0)
check('pts_cube(0) : le cube de face est centré en (150, 150), ze = 500 pour l\'avant', abs(sum(p[0] for p in pc) / 8 - 150) < 1e-6 and abs(pc[0][2] - 500) < 1e-9 and abs(pc[4][2] - 700) < 1e-9)
check('pts_cube(0) : l\'arête avant a 400·200/500 = 160 px de large', abs((pc[1][0] - pc[0][0]) - 160) < 1e-6)
sys.exit(1 if bad else 0)
