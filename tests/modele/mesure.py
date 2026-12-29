#!/usr/bin/env python3
"""mesure.py : images par seconde de MODELE.IRX dans l'émulateur (rapport 40 §2), modeleur seul à l'écran. Ce n'est pas un banc : il ne juge rien.

    python mesure.py [MODELE.IRX]
Tourner : Espace, le nombre du bandeau après trois secondes. Tirer : la flèche verticale tenue, le pointeur sautant à chaque image entre deux
hauteurs ; on compte les images que le modeleur a vraiment calculées (un SET_VIEW chacune) pendant deux secondes.
Objets : PIECE.OBJ (50 faces), un personnage de 172 faces et 272 sommets, une sphère de 240 faces et 226 sommets, faits ici."""
import math
import os
import re
import sys

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import numpy as np                       # noqa: E402
import banc_modele as B                  # noqa: E402
from banc_modele import ENTREE, ESPACE, lire, obj, prisme      # noqa: E402

if len(sys.argv) > 1:
    B.PROG = os.path.abspath(sys.argv[1])
SYM = {p[1]: int(p[0], 16) for p in (x.split() for x in open(B.PROG[:-10] + 'modele.sym')) if len(p) == 2 and len(p[0]) == 4}
S16 = lambda x: x - 65536 if x > 32767 else x


def sphere(n, m, r=50):
    v = [(0, r, 0)] + [(round(r * math.sin(math.pi * j / m) * math.sin(2 * math.pi * i / n), 1), round(r * math.cos(math.pi * j / m), 1),
                        round(r * math.sin(math.pi * j / m) * math.cos(2 * math.pi * i / n), 1)) for j in range(1, m) for i in range(n)] + [(0, -r, 0)]
    a = lambda j, i: 1 + (j - 1) * n + i % n
    f = [[0, a(1, i), a(1, i + 1)] for i in range(n)] + [[a(j, i), a(j + 1, i), a(j + 1, i + 1), a(j, i + 1)] for j in range(1, m - 1) for i in range(n)]
    return v, f + [[a(m - 1, i), len(v) - 1, a(m - 1, i + 1)] for i in range(n)]


def personnage():
    """16 prismes à 8 côtés et 2 boîtes : 172 faces, 272 sommets"""
    v, f = [], []

    def piece(x, y, z, rx, rz, h, n):
        p = [(round(x + rx * math.sin(2 * math.pi * (i + .5) / n), 1), round(z + rz * math.cos(2 * math.pi * (i + .5) / n), 1)) for i in range(n)]
        w, g = prisme(p, y, y + h)
        f.extend([[i + len(v) for i in q] for q in g])
        v.extend([(a, c - 55, b) for a, b, c in w])        # y en haut ; le prisme d'origine est le long de z

    for p in [(-10, 0, 0, 6, 7, 22), (10, 0, 0, 6, 7, 22), (-10, 23, 0, 7, 8, 22), (10, 23, 0, 7, 8, 22), (0, 46, 0, 18, 11, 10),
              (0, 57, 0, 16, 10, 12), (0, 70, 0, 19, 12, 14), (0, 85, 0, 5, 5, 4), (0, 90, 0, 11, 11, 8), (0, 99, 0, 12, 12, 8),
              (-25, 66, 0, 5, 5, 17), (25, 66, 0, 5, 5, 17), (-27, 48, 0, 4, 4, 17), (27, 48, 0, 4, 4, 17), (-28, 40, 0, 4, 3, 7),
              (28, 40, 0, 4, 3, 7)]:
        piece(*p, 8)
    for x in (-10, 10):
        piece(x, -5, 3, 8, 12, 4, 4)
    return v, [q[::-1] for q in f]                          # l'échange de y et z retourne les faces


class M(B.Session):
    def var(self, n, i=0):
        return self.b.cpu.sdram[65 * 8192 + SYM['_' + n] - 0xA000 + i]

    def calculees(self, images):
        """les images calculées par le modeleur pendant ce nombre d'images de l'écran"""
        n = len(self.b.gfx.cmd_log)
        for i in range(images):
            yield i
        self.n_calc = sum(1 for x in self.b.gfx.cmd_log[n:] if x == 0x1200)

    def tourne(self):
        self.b.touche(ESPACE)
        self.b.images(200)
        t = lire(self.zone(), 8, B.VH + 2, 78)
        m = re.search(r'(\d+) images/s', t)
        for _ in self.calculees(120):
            self.b.images(1)
        self.b.touche(ESPACE)
        self.b.images(10)
        return '%s (bandeau), %d (comptées)' % (m.group(1) if m else '?', (self.n_calc + 1) // 2)

    def tire(self):
        x, y, h = S16(self.var('gx')), S16(self.var('gy')), S16(self.var('fy', 1))
        self.vers(x, y + h * 2 // 3)
        self.b.images(4)
        self.b.bouton(1)
        self.b.images(4)
        assert self.var('geste') == 3, 'la flèche n\'est pas prise'
        px, py = self.p
        for i in self.calculees(120):
            self.aller(px, py + (-30 if i & 1 else -8), 1)
            self.b.images(1)
        n = self.n_calc
        self.touche(B.ECHAP)
        self.b.bouton(0)
        self.b.images(10)
        self.garer()
        return (n + 1) // 2


def main():
    piece = open(B.R + '/build/modele/PIECE.OBJ', encoding='latin-1').read()
    for nom, t in (('PIECE.OBJ', piece), ('personnage', obj(*personnage())), ('sphère', obj(*sphere(16, 15)))):
        s = M('mesure', {'A.OBJ': t})
        s.touche(ENTREE)
        s.b.images(60)
        r = s.tourne()
        print('%-12s %3d faces %3d sommets : tourner %s' % (nom, s.var('nf'), s.var('ns'), r), flush=True)
        s.clic(320, 222)
        s.garer()
        if not s.var('nsel'):
            s.clic(300, 200)
            s.garer()
        print('%-12s tirer un choix (%d sommets) : %d' % (nom, s.var('nsel'), s.tire()), flush=True)
        s.touche(B.ECHAP)
        s.car('a')
        s.b.images(20)
        print('%-12s tirer tout : %d' % (nom, s.tire()), flush=True)


if __name__ == '__main__':
    main()
