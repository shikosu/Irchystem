#!/usr/bin/env python3
"""banc_piece.py : la vraie PIECE.OBJ sur l'écran de l'émulateur, contre un tampon Z calculé ici (rapport 14 §7). Dans chaque vue, l'intérieur
de chaque face visible doit être d'une seule couleur : une face mal triée ou une arête cachée qui dépasse le casse. Puis : un sous-dossier,
et une carte SD qui ne répond plus pendant la lecture. À lancer avec le python du venv d'IM-1."""
import math
import os
import sys
sys.dont_write_bytecode = True
os.environ.setdefault('IM1_CARTE', 'v2lv')
os.environ.setdefault('IM1_DIR', '/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2')
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, R + '/tests/os')
import banc as BA
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, R + '/tests/modele')
from banc_modele import lire
B = R + '/build/modele'
BA.BUILD = B + '/sortie'
FI = {'MODELE.IRX': B + '/MODELE.IRX', 'MODELE.BK2': B + '/MODELE.BK2', 'MODELE.BK3': B + '/MODELE.BK3', 'MODELE.BK4': B + '/MODELE.BK4', 'PIECE.OBJ': B + '/PIECE.OBJ', 'CUBE.OBJ': B + '/CUBE.OBJ'}
faux = 0


def ok(nom, c, info=''):
    global faux
    faux += not c
    print('OK   ' if c else 'ECHEC', nom, info, flush=True)


def lancer(dem, plus={}):
    b = BA.Banc(R + '/build/carte_sd/IRCHYS.IMX', dict(FI, **plus), dem, 'piece')
    b.demarrer()
    b.images(60)
    return b


def zones(V, F, cap, site):
    """La face visible en chaque pixel de la vue (0 : le fond), d'après la formule du contrat et un tampon Z."""
    a, s = cap * math.pi / 128, site * math.pi / 128
    P = 200 / np.linalg.norm(V, axis=1).max()
    x, z = V[:, 0] * math.cos(a) + V[:, 2] * math.sin(a), V[:, 2] * math.cos(a) - V[:, 0] * math.sin(a)
    y, z = V[:, 1] * math.cos(s) - z * math.sin(s), V[:, 1] * math.sin(s) + z * math.cos(s)
    S = np.stack([320 + x * P, 222 - y * P], 1)
    yy, xx = np.mgrid[0:444, 0:640]
    zb, zi = np.full((444, 640), -1e9), np.zeros((444, 640), int)
    for k, f in enumerate(F):
        q = S[f]
        if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(f))) > -30:
            continue                                         # de dos, ou presque de profil
        m = Image.new('1', (640, 444))
        ImageDraw.Draw(m).polygon([tuple(p) for p in q], fill=1)
        c = np.linalg.lstsq(np.c_[q, np.ones(len(f))], z[f], rcond=None)[0]
        zz = c[0] * xx + c[1] * yy + c[2]
        g = np.asarray(m) & (zz > zb + 1e-3)
        zb[g], zi[g] = zz[g], k + 1
    return zi


def interieur(z, r=3):
    g = np.ones(z.shape, bool)
    for u in range(-r, r + 1):
        for v in range(-r, r + 1):
            g &= np.roll(np.roll(z, u, 0), v, 1) == z
    return g


L = [l.split() for l in open(FI['PIECE.OBJ'])]
V = np.array([[float(t) for t in w[1:4]] for w in L if w[0] == 'v'])
F = [[int(t) - 1 for t in w[1:]] for w in L if w[0] == 'f']
V -= (V.max(0) + V.min(0)) / 2
b = lancer(['Modele=MODELE.IRX'])
b.touche(0x51)                                               # flèche bas : CUBE puis PIECE
b.touche(0x28)
b.images(20)
b.bouger(600, 340)
cap, site, n, mauvais = 236, 12, 0, []
for ligne in range(7):                                       # site 12, 28, 44, 60, puis -4, -20, -36
    for colonne in range(16):
        b.images(3)
        e = np.asarray(b.ecran())[62:506, 45:685]
        zi = zones(V, F, cap, site)
        g = interieur(zi)
        for k in np.unique(zi):
            c, m = np.unique(e[g & (zi == k)], return_counts=True)
            if len(m) and m.sum() - m.max() > 3:                        # 3 pixels : le bout d'une arête vue presque par la tranche
                mauvais.append((cap, site, int(k), m.tolist()))
        n += 1
        b.touche(0x4F), b.touche(0x4F)                       # flèche droite, 16 pas
        cap = cap + 16 & 255
    if ligne == 3:
        for _ in range(8):
            b.touche(0x52)
        site -= 64
    else:
        b.touche(0x51), b.touche(0x51)
        site += 16
ok('PIECE.OBJ : %d vues, chaque face visible d\'une seule couleur' % n, not mauvais, str(mauvais[:6]))


BIN = {n: R + '/build/carte_sd/BIN/' + n for n in ('MKDIR.IRX', 'CP.IRX')}
b = lancer(['Terminal=TERMINAL.IRX'], dict(BIN, **{'TERMINAL.IRX': R + '/build/carte_sd/TERMINAL.IRX', 'TERMINAL.BK2': R + '/build/carte_sd/TERMINAL.BK2'}))



def lu(b, y, n=70, d=0):
    """n caractères de la fenêtre du modeleur, à la ligne y de sa zone utile ; d : décalage de la fenêtre."""
    return lire(np.asarray(b.ecran())[62 + d:542 + d, 45 + d:685 + d], 8, y, n).strip()


for c in ('mkdir obj', 'cp cube.obj obj/petit.obj', 'cd obj', 'modele'):
    b.taper(c + '\n')
    b.images(120)
ok('sous-dossier : la liste', lu(b, 8, 40, 24) == 'Objets de /OBJ' and lu(b, 32, 20, 24) == 'PETIT.OBJ' and lu(b, 52, 20, 24) == '', lu(b, 8, 40, 24))
b.touche(0x28)
b.images(40)
ok('sous-dossier : PETIT.OBJ s\'ouvre', lu(b, 446, 70, 24).startswith('PETIT.OBJ   8 sommets  12 ar'), lu(b, 446, 70, 24))

b = lancer(['Modele=MODELE.IRX'])
milieu = open(FI['PIECE.OBJ'], 'rb').read()[1500:1530]
carte, vrai, vus = b.card, b.card.exchange, [0]


def echange(o):                                              # le secteur du milieu de PIECE.OBJ : jeton d'erreur (0x09) au lieu des données
    r = vrai(o)
    if len(carte.log) != vus[0]:
        vus[0] = len(carte.log)
        if carte.log[-1][0] == 'r' and milieu in bytes(carte.sector(carte.log[-1][1])):
            carte.out = [0x00, 0xFF, 0x09]
            vus.append(1)
    return r


carte.exchange = echange
b.touche(0x51)
b.touche(0x28)
b.images(400)
ok('secteur illisible au milieu du fichier (lu %d fois)' % (len(vus) - 1), len(vus) > 1 and lu(b, 446) == 'PIECE.OBJ : la carte ne se lit pas', lu(b, 446))
print('ECHECS : %d' % faux)
sys.exit(faux > 0)
