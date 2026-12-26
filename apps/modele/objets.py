#!/usr/bin/env python3
"""objets.py dossier : écrit PIECE.OBJ et CUBE.OBJ (rapport 14 §6). La pièce : proportions lues à l'oeil sur la capture de Téo, épaisseur inventée
(rapport 12) ; contour de 16 points, extrudé, chanfrein de 4 mm devant et derrière. Repère .OBJ : y vers le haut, z vers nous, cotes en mm."""
import math
import sys

C = [(-164, 588), (164, 588), (195, 560), (195, 325), (325, 258), (325, 192), (195, 129), (195, -560),
     (164, -588), (-164, -588), (-195, -560), (-195, 129), (-325, 192), (-325, 258), (-195, 325), (-195, 560)]     # 1/10 mm, sens des aiguilles
C = C[::-1]                                                  # sens inverse, vu de devant
N = len(C)


def rentre(P, d):                                            # le contour, d plus à l'intérieur (à gauche de chaque côté)
    R = []
    for i in range(N):
        a, b, c = P[i - 1], P[i], P[(i + 1) % N]

        def normale(p, q):
            dx, dy = q[0] - p[0], q[1] - p[1]
            l = math.hypot(dx, dy)
            return -dy / l, dx / l
        n1, n2 = normale(a, b), normale(b, c)
        k = 1 + n1[0] * n2[0] + n1[1] * n2[1]
        R.append((round(b[0] + d * (n1[0] + n2[0]) / k), round(b[1] + d * (n1[1] + n2[1]) / k)))
    return R


def ecrit(nom, titre, S, F):
    ar = {}
    for f in F:
        for a, b in zip(f, f[1:] + f[:1]):
            assert (a, b) not in ar, 'arête prise deux fois dans le même sens'
            ar[a, b] = 1
    assert all((b, a) in ar for a, b in ar) and len(S) - len(ar) // 2 + len(F) == 2, 'volume ouvert'
    with open(nom, 'w', newline='\n') as h:
        h.write('# %s : %d sommets, %d aretes, %d faces ; en mm\n' % (titre, len(S), len(ar) // 2, len(F)))
        h.writelines('v %.1f %.1f %.1f\n' % tuple(v / 10 for v in s) for s in S)
        h.write('usemtl vert\n')
        h.writelines('f %s\n' % ' '.join(str(i + 1) for i in f) for f in F)


def prisme(niveaux):                                         # niveaux : (contour, z), de l'arrière vers l'avant
    n = len(niveaux[0][0])
    S = [(x, y, z) for P, z in niveaux for x, y in P]
    F = [[r * n + k, r * n + (k + 1) % n, (r + 1) * n + (k + 1) % n, (r + 1) * n + k] for r in range(len(niveaux) - 1) for k in range(n)]
    return S, F + [list(range(n))[::-1], list(range(len(S) - n, len(S)))]


D = sys.argv[1]
I = rentre(C, 40)
ecrit(D + '/PIECE.OBJ', 'La piece de reference', *prisme([(I, -70), (C, -30), (C, 30), (I, 70)]))
Q = [(-100, -100), (100, -100), (100, 100), (-100, 100)]
ecrit(D + '/CUBE.OBJ', 'Un cube de 20 mm', *prisme([(Q, -100), (Q, 100)]))
