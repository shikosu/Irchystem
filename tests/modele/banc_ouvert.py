#!/usr/bin/env python3
"""banc_ouvert.py : un objet ouvert montre son intérieur (rapport 17 §12). Un cube et un cylindre sans une face, contre un tampon Z calculé ici :
en opaque, l'intérieur de chaque face visible, de face ou de dos, est d'une seule couleur, qui n'est pas celle du fond. Puis un clic sur une face
vue de dos la choisit. À lancer avec le python du venv d'IM-1."""
import math
import os
import sys
sys.dont_write_bytecode = True
os.environ.setdefault('IM1_CARTE', 'v2lv')
os.environ.setdefault('IM1_DIR', '/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2')
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [R + '/tests/os', R + '/tests/modele']
import banc as BA
import numpy as np
from PIL import Image, ImageDraw
from banc_modele import FOND, lire
B = R + '/build/modele'
BA.BUILD = B + '/sortie'
faux = 0


def ok(nom, c, info=''):
    global faux
    faux += not c
    print('OK   ' if c else 'ECHEC', nom, info, flush=True)


def prisme(n, r, h, a0=0.0):
    V = [(round(r * math.cos(a0 + 2 * math.pi * i / n), 1), round(r * math.sin(a0 + 2 * math.pi * i / n), 1), z) for z in (-h, h) for i in range(n)]
    return V, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [list(range(n))[::-1], list(range(n, 2 * n))]


def zones(V, F, cap, site):
    """La face visible en chaque pixel (0 : le fond), et celles qui sont vues de dos."""
    V = np.array(V, float)
    V = V - (V.max(0) + V.min(0)) / 2
    a, s = cap * math.pi / 128, site * math.pi / 128
    P = 200 / np.linalg.norm(V, axis=1).max()
    x, z = V[:, 0] * math.cos(a) + V[:, 2] * math.sin(a), V[:, 2] * math.cos(a) - V[:, 0] * math.sin(a)
    y, z = V[:, 1] * math.cos(s) - z * math.sin(s), V[:, 1] * math.sin(s) + z * math.cos(s)
    S = np.stack([320 + x * P, 222 - y * P], 1)
    yy, xx = np.mgrid[0:444, 0:640]
    zb, zi, dos = np.full((444, 640), -1e9), np.zeros((444, 640), int), set()
    for k, f in enumerate(F):
        q = S[f]
        aire = sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(f)))
        if abs(aire) < 30:
            continue
        if aire > 0:
            dos.add(k + 1)
        m = Image.new('1', (640, 444))
        ImageDraw.Draw(m).polygon([tuple(p) for p in q], fill=1)
        c = np.linalg.lstsq(np.c_[q, np.ones(len(f))], z[f], rcond=None)[0]
        zz = c[0] * xx + c[1] * yy + c[2]
        g = np.asarray(m) & (zz > zb + 1e-3)
        zb[g], zi[g] = zz[g], k + 1
    return zi, dos


def interieur(z, r=3):
    g = np.ones(z.shape, bool)
    for u in range(-r, r + 1):
        for v in range(-r, r + 1):
            g &= np.roll(np.roll(z, u, 0), v, 1) == z
    return g


def essai(nom, V, F):
    p = B + '/sortie/OUVERT.OBJ'
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as h:
        h.writelines('v %.1f %.1f %.1f\n' % s for s in V)
        h.writelines('f %s\n' % ' '.join(str(i + 1) for i in f) for f in F)
    b = BA.Banc(R + '/build/carte_sd/IRCHYS.IMX', {'MODELE.IRX': B + '/MODELE.IRX', 'MODELE.BK2': B + '/MODELE.BK2', 'MODELE.BK3': B + '/MODELE.BK3', 'MODELE.BK4': B + '/MODELE.BK4', 'OUVERT.OBJ': p},
                ['Modele=MODELE.IRX'], 'ouvert')
    b.demarrer()
    b.images(60)
    b.touche(0x28)
    b.images(20)
    b.bouger(600, 340)
    vue = lambda: np.asarray(b.ecran565())[62:506, 45:685]
    lu = lambda: lire(np.asarray(b.ecran())[62:542, 45:685], 8, 446, 70)
    ok(nom + ' : ouvert', 'ouvert' in lu(), lu())
    cap, site, n, nd, mauvais, clic = 236, 12, 0, 0, [], None
    for ligne in range(3):                                   # site 12, 36, puis -20
        for _ in range(16):
            b.images(3)
            e = vue()
            zi, dos = zones(V, F, cap, site)
            g = interieur(zi)
            for k in np.unique(zi):
                c, m = np.unique(e[g & (zi == k)], return_counts=True)
                nd += int(k) in dos and len(m) > 0
                if len(m) and (m.sum() - m.max() > 3 or (c[m.argmax()] == FOND) != (k == 0)):
                    mauvais.append((cap, site, int(k), m.tolist()))
            n += 1
            b.touche(0x4F), b.touche(0x4F)
            cap = cap + 16 & 255
        for _ in range((3, 7, 0)[ligne]):
            b.touche((0x51, 0x52, 0)[ligne])
        site += (24, -56, 0)[ligne]
    ok('%s : %d vues, chaque face visible d\'une seule couleur, %d fois l\'intérieur' % (nom, n, nd), not mauvais and nd > 9, str(mauvais[:6]))
    b.taper('d')
    b.images(10)
    zi, dos = zones(V, F, 236, 12)
    g = interieur(zi, 9)
    k = max(dos, key=lambda k: (g & (zi == k)).sum())
    ys, xs = np.nonzero(g & (zi == k))
    i = len(xs) // 2
    b.bouger(-2000, -2000)
    b.bouger(int(xs[i]) + 45, int(ys[i]) + 62)
    b.images(3)
    b.clic()
    b.images(8)
    c = [(min(V[j][a] for j in F[k - 1]) + max(V[j][a] for j in F[k - 1])) / 2 for a in range(3)]
    att = '%d sommets choisis' % len(F[k - 1])
    ok(nom + ' : un clic choisit la face vue de dos', lu().startswith(att), 'face %d, centre attendu %s ; vu « %s »' % (k, c, lu().strip()))


V, F = prisme(4, 10 * math.sqrt(2), 10, math.pi / 4)
essai('cube sans sa face avant', V, F[:5])
essai('cube sans un côté', V, F[1:])
V, F = prisme(12, 10, 10)
essai('cylindre sans sa face avant', V, F[:13])
print('ECHECS :', faux)
sys.exit(1 if faux else 0)
