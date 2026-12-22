#!/usr/bin/env python3
"""ref3d.py : la référence en flottants du contrat 07 §1 (sinus Q14 sur 256 pas, matrices Rz·Ry·Rx, produit, projection d'une caméra immobile),
écrite d'après le CONTRAT seul (rapport 07 + rapport 16 §11 de la carte graphique pour le calcul des sommets) sans lire trois_d.c.
CONVENTIONS (contrat 07 v0.2 §1.1 et §1.2) : Rx(a) = [[1,0,0],[0,c,-s],[0,s,c]], Ry(a) = [[c,0,s],[0,1,0],[-s,0,c]], Rz(a) = [[c,-s,0],[s,c,0],[0,0,1]],
a = 2π·pas/256, matrices rangées par lignes ; produit : chaque terme (Σ a·b + 8192) >> 14 ; caméra V = Rx(site)·Ry(−cap) ; SET_MATRIX = V·m9, t = V·(objet − caméra).
Les fonctions *_q (entiers exacts) donnent la valeur EXACTE attendue ; les autres (flottants) servent aux comparaisons à quelques unités près."""
import math
import os
import sys

Q = 16384
IM1 = os.path.join(os.environ.get("IM1_DIR") or "/Users/shikosu/Documents/IM-1-irchystem", "outils")
if IM1 not in sys.path:
    sys.path.insert(0, IM1)


def sin_q14(a):
    return int(round(Q * math.sin(2 * math.pi * (a % 256) / 256)))


def cos_q14(a):
    return int(round(Q * math.cos(2 * math.pi * (a % 256) / 256)))


def rot(ax, ay, az, flottant=False):
    """Rz·Ry·Rx en flottants (3 x 3, liste de lignes) pour des angles en pas de 1/256 de tour."""
    def sc(a):
        t = 2 * math.pi * a / 256
        return math.sin(t), math.cos(t)
    sx, cx = sc(ax)
    sy, cy = sc(ay)
    sz, cz = sc(az)
    Rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    Ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    Rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return mul(Rz, mul(Ry, Rx))


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def transp(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def vers_q14(m):
    return [int(round(Q * m[i][j])) for i in range(3) for j in range(3)]


def plat(m):
    return [m[i][j] for i in range(3) for j in range(3)]


def mat(m9):
    return [list(m9[0:3]), list(m9[3:6]), list(m9[6:9])]


def ecart(m9, ref):
    """plus grand écart (en Q14) entre une matrice m9 (9 entiers) et une matrice flottante (en unités de 1) -> en Q14."""
    r = plat(ref)
    return max(abs(m9[i] - Q * r[i]) for i in range(9))


# ---- projection comme la carte (rapport 16 §11.1) : on réutilise le modèle de la carte, pas le code testé
def projeter(m9, t3, pts, cx16, cy16, f, K=256, near=1):
    """Les (xs, ys) en S12.4 et le drapeau de chaque point (x, y, z) par geo_transformer/geo_projeter de gfx_model (le modèle de la carte)."""
    import gfx_model as G
    out = []
    for (x, y, z) in pts:
        xe, ye, ze = G.geo_transformer(m9, t3, x, y, z)
        r = G.geo_projeter(xe, ye, ze, cx16, cy16, f, K, near)
        out.append(r)
    return out


CUBE_S = [-100, -100, -100, 100, -100, -100, 100, 100, -100, -100, 100, -100,
          -100, -100, 100, 100, -100, 100, 100, 100, 100, -100, 100, 100]
# 12 arêtes en deux anneaux, dans un ordre où elles se suivent par paires (a→b, b→c) : 0-1-2, 2-3-0, 4-5-6, 6-7-4, 0-4, 1-5, 2-6, 3-7
CUBE_A = [0, 1, 1, 2, 2, 3, 3, 0, 4, 5, 5, 6, 6, 7, 7, 4, 0, 4, 1, 5, 2, 6, 3, 7]


def paquets_lineV(aretes):
    """Le nombre de LINE_V attendu par la règle du contrat « deux par LINE_V quand elles se suivent (a→b, b→c) » : de gauche à droite, si l'arête k+1
    commence où finit l'arête k, elles partent ensemble."""
    ar = [(aretes[2 * i], aretes[2 * i + 1]) for i in range(len(aretes) // 2)]
    n, i = 0, 0
    while i < len(ar):
        if i + 1 < len(ar) and ar[i][1] == ar[i + 1][0]:
            i += 2
        else:
            i += 1
        n += 1
    return n


# ---------------- entiers exacts (contrat 07 v0.2 §1.1, §1.2)
def i3(a, b):
    """Produit de deux matrices 3x3 (listes de 9 entiers Q14) selon la règle du contrat : chaque terme (Σ a·b + 8192) >> 14."""
    return [(sum(a[3 * i + k] * b[3 * k + j] for k in range(3)) + 8192) >> 14 for i in range(3) for j in range(3)]


def mv(a, d):
    """matrice Q14 (9) x vecteur entier (3) -> (Σ + 8192) >> 14 pour chaque ligne."""
    return [(sum(a[3 * i + k] * d[k] for k in range(3)) + 8192) >> 14 for i in range(3)]


def rx_q(a):
    c, s = cos_q14(a), sin_q14(a)
    return [Q, 0, 0, 0, c, -s, 0, s, c]


def ry_q(a):
    c, s = cos_q14(a), sin_q14(a)
    return [c, 0, s, 0, Q, 0, -s, 0, c]


def rz_q(a):
    c, s = cos_q14(a), sin_q14(a)
    return [c, -s, 0, s, c, 0, 0, 0, Q]


def tourner_q(ax, ay, az):
    """tourner() exact : Rz·(Ry·Rx) avec la règle de produit."""
    return i3(rz_q(az), i3(ry_q(ay), rx_q(ax)))


def camera_V(cap, site):
    return i3(rx_q(site), ry_q(-cap))


def dessiner_q(m9, pos, cam):
    """(matrice de SET_MATRIX, translation) exacts : V·m9 et V·(pos − caméra). cam = (x, y, z, cap, site)."""
    V = camera_V(cam[3], cam[4])
    return i3(V, m9), mv(V, [pos[0] - cam[0], pos[1] - cam[1], pos[2] - cam[2]])


def lineV_attendus(aretes):
    """La suite exacte des LINE_V du contrat §1.3 : (a, b, c) pour deux arêtes (a,b),(b,c) de suite ; (a, b, b) pour une arête seule."""
    ar = [(aretes[2 * i], aretes[2 * i + 1]) for i in range(len(aretes) // 2)]
    out, i = [], 0
    while i < len(ar):
        if i + 1 < len(ar) and ar[i + 1][0] == ar[i][1]:
            out.append((ar[i][0], ar[i][1], ar[i + 1][1]))
            i += 2
        else:
            out.append((ar[i][0], ar[i][1], ar[i][1]))
            i += 1
    return out

CHAINE_A = [0, 1, 1, 2, 2, 3, 0, 2, 3, 1]     # 5 arêtes dont certaines ne se suivent pas (essai du Mac)
