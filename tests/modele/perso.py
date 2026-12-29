#!/usr/bin/env python3
"""perso.py : le personnage des bancs de tests/modele. PERSO_D6.OBJ et PERSO500.OBJ sont hors du dépôt (build/) ; quand ils manquent, un remplaçant fabriqué
ici : 16 prismes à 8 côtés et 2 boîtes, 172 faces, 272 sommets, six couleurs.

    python perso.py SORTIE.OBJ        écrit le remplaçant"""
import math
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VRAI = R + '/build/exemples/modele_3D/lowpoly/PERSO_D6.OBJ'
# x, y, z du bas, rayons en x et en z, hauteur, couleur
MEMBRES = [(-10, 0, 0, 6, 7, 22, 'bleu'), (10, 0, 0, 6, 7, 22, 'bleu'), (-10, 23, 0, 7, 8, 22, 'bleu'), (10, 23, 0, 7, 8, 22, 'bleu'),
           (0, 46, 0, 18, 11, 10, 'gris'), (0, 57, 0, 16, 10, 12, 'rouge'), (0, 70, 0, 19, 12, 14, 'rouge'), (0, 85, 0, 5, 5, 4, 'peau'),
           (0, 90, 0, 11, 11, 8, 'peau'), (0, 99, 0, 12, 12, 8, 'jaune'), (-25, 66, 0, 5, 5, 17, 'rouge'), (25, 66, 0, 5, 5, 17, 'rouge'),
           (-27, 48, 0, 4, 4, 17, 'peau'), (27, 48, 0, 4, 4, 17, 'peau'), (-28, 40, 0, 4, 3, 7, 'peau'), (28, 40, 0, 4, 3, 7, 'peau')]


def remplacant():
    v, f = [], []

    def prisme(x, y, z, rx, rz, h, couleur, n=8):
        b = len(v)
        for j in (y, y + h):
            for i in range(n):
                a = 2 * math.pi * (i + .5) / n
                v.append((round(x + rx * math.sin(a), 1), j - 55, round(z + rz * math.cos(a), 1)))
        q = [[b + i, b + (i + 1) % n, b + n + (i + 1) % n, b + n + i] for i in range(n)]
        f.extend((couleur, k) for k in q + [[b + i for i in range(n - 1, -1, -1)], [b + n + i for i in range(n)]])

    for m in MEMBRES:
        prisme(*m)
    for x in (-10, 10):
        prisme(x, -5, 3, 8, 12, 4, 'gris', 4)
    return ''.join('v %g %g %g\n' % s for s in v) + ''.join('usemtl %s\nf %s\n' % (c, ' '.join(str(i + 1) for i in k)) for c, k in f)


def perso():
    """le texte du vrai s'il est là, sinon du remplaçant"""
    return open(VRAI, encoding='latin-1').read() if os.path.exists(VRAI) else remplacant()


def perso500():
    """le texte de build/modele/PERSO500.OBJ s'il est là (499 triangles, ouvert) ; sinon le remplaçant découpé en triangles, un ôté pour l'ouvrir"""
    vrai = R + '/build/modele/PERSO500.OBJ'
    if os.path.exists(vrai):
        return open(vrai, encoding='latin-1').read()
    sortie = []
    for l in remplacant().splitlines():
        if l.startswith('f '):
            k = l.split()[1:]
            sortie += ['f %s %s %s' % (k[0], k[i], k[i + 1]) for i in range(1, len(k) - 1)]
        else:
            sortie.append(l)
    return '\n'.join(sortie[:-1]) + '\n'


if __name__ == '__main__':
    open(sys.argv[1], 'w').write(remplacant())
