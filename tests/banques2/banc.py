#!/usr/bin/env python3
"""banc.py : l'essai à deux banques de code (rapport 16) sous le noyau de build/carte_sd, seul puis trois à la fois avec Vague ; et sans DEUXB.BK2."""
import os
import sys
sys.dont_write_bytecode = True
os.environ.setdefault('IM1_CARTE', 'v2lv')
os.environ.setdefault('IM1_DIR', os.path.expanduser('~/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2'))
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, R + '/tests/os')
import banc as BA                                    # noqa: E402
import numpy as np                                   # noqa: E402
from PIL import Image                                # noqa: E402
B = R + '/build/banques2/'
BA.BUILD = B + 'sortie'
sym = {p[1]: int(p[0], 16) for p in (l.split() for l in open(B + 'b1.sym')) if len(p) == 2}
echecs = 0


def essai(nom, n, avec=True):
    global echecs
    fic = {'DEUXB.IRX': B + 'DEUXB.IRX', 'VAGUE.IRX': R + '/build/carte_sd/VAGUE.IRX'}
    if avec:
        fic['DEUXB.BK2'] = B + 'DEUXB.BK2'
    b = BA.Banc(R + '/build/carte_sd/IRCHYS.IMX', fic, ['Deux=DEUXB.IRX'] * n + (['Vague=VAGUE.IRX'] if n > 1 else []), 'deuxb')
    b.demarrer()
    b.images(1100 if avec else 60)
    for p in range(n):
        v = lambda s, i=0: b.cpu.sdram[(65 + 16 * p) * 8192 + sym[s] - 0xA000 + i]     # noqa: E731
        r = [v('_res', i) for i in range(6)] + [v('_tours'), v('_faux')]
        att = [os.path.getsize(B + 'DEUXB.BK2') // 2 - 1, 2, 4361, 37, 2000, 1234, 500, 0] if avec else [0] * 8
        bon = r == att
        echecs += not bon
        print('OK   ' if bon else 'ECHEC', nom, 'place', p, r, '' if bon else 'attendu %s' % att)
    a = np.asarray(b.ecran())
    Image.fromarray(np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], -1).astype(np.uint8)).save(B + nom + '.png')
    return b


essai('seul', 1)
essai('trois', 3)
essai('absent', 1, False)
print('ECHECS :', echecs)
sys.exit(echecs != 0)
