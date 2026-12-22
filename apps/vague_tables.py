#!/usr/bin/env python3
"""vague_tables.py : écrit apps/vague.h, les tables de la Vague (rapport 06 §5), calculées ici une fois pour toutes.

La surface est celle de vague() de maquettes/bureau.py : deux rides amorties,
    z = 0,55 exp(-9 d²) cos(13 d - wt) + 0,30 exp(-12 e²) cos(16 e - w't),  d, e : distances à deux centres,
sur une grille de 28 x 22 cases, x et y de -1 à 1 ; l'unité vaut 1 024. La Vague n'a ensuite que des entiers :
  SIN[256]     127 sin(2 pi k / 256)
  XS[29] YS[23] les x et les y des sommets
  RA[n] RB[n]  sommet n = 29 j + i : amplitude / 4 de chaque ride << 8 | sa phase (256 = un tour) ;
               z = (a SIN[(phase + 64 - t) & 255] + a' SIN[...]) >> 5
Lancer :  python3 apps/vague_tables.py      (depuis Irchystem)"""
import math
import os

ICI = os.path.dirname(os.path.abspath(__file__))
NX, NY = 28, 22


def main():
    sin = [round(127 * math.sin(2 * math.pi * k / 256)) for k in range(256)]
    xs = [round((2 * i / NX - 1) * 1024) for i in range(NX + 1)]
    ys = [round((2 * j / NY - 1) * 1024) for j in range(NY + 1)]
    ra, rb = [], []
    for j in range(NY + 1):
        for i in range(NX + 1):
            x, y = 2 * i / NX - 1, 2 * j / NY - 1
            d = math.hypot(x + 0.35, y - 0.25)
            e = math.hypot(x - 0.45, y + 0.45)
            a1 = round(0.55 * math.exp(-9 * d * d) * 1024 / 4)
            a2 = round(0.30 * math.exp(-12 * e * e) * 1024 / 4)
            p1 = round(13 * d * 256 / (2 * math.pi)) & 255
            p2 = round(16 * e * 256 / (2 * math.pi)) & 255
            assert a1 < 256 and a2 < 256
            ra.append(a1 << 8 | p1)
            rb.append(a2 << 8 | p2)

    def tab(nom, v):
        lignes = [', '.join(str(x) for x in v[i:i + 16]) for i in range(0, len(v), 16)]
        return 'int %s[%d] = {\n    %s\n};\n' % (nom, len(v), ',\n    '.join(lignes))

    with open(os.path.join(ICI, 'vague.h'), 'w') as f:
        f.write('/* vague.h : écrit par apps/vague_tables.py (ne pas modifier à la main). */\n')
        for nom, v in (('SIN', sin), ('XS', xs), ('YS', ys), ('RA', ra), ('RB', rb)):
            f.write(tab(nom, v))
    print('apps/vague.h : %d mots' % (256 + len(xs) + len(ys) + 2 * len(ra)))


if __name__ == '__main__':
    main()
