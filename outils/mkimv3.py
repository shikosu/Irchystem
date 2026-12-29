#!/usr/bin/env python3
"""mkimv3.py : vidéo → film IMV3, 640 × 360 en 65 536 couleurs, pour VIDEO.IRX (rapport 39 ; le format exact est au §7).

    python3 outils/mkimv3.py FILM.mp4 FILM.IMV [--debut s] [--duree s] [--fps 24 à 30] [--verifier]
    python3 outils/mkimv3.py --verifier FILM.IMV            (relit le fichier : tailles, places, budget)
    python3 outils/mkimv3.py FILM.mp4 --verifier FILM.IMV   (la même chose, avec le PSNR contre la vidéo)

numpy et ffmpeg seulement. ffmpeg, le son et la durée viennent de mkimv.py d'IM-1 (dossier IM1_DIR, défaut ~/Documents/IM-1-irchystem),
qui n'est pas modifié. La relecture passe par outils/lireimv3.py, un décodeur séparé, écrit d'après le §7 seul.

La méthode, comme mkfilm.py d'IM-1 : chaque image est codée d'après la précédente telle que l'IM-1 l'a. Pour chaque bloc de 8 × 8 (ou
macrobloc de 16 × 16), on calcule l'erreur de chaque type, et on prend celui qui donne le plus petit « erreur + lambda × cycles » ;
lambda monte jusqu'à ce que l'image tienne dans le budget de cycles et de mots."""
import argparse
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
for d in (os.environ.get('IM1_DIR'), os.path.expanduser('~/Documents/IM-1-irchystem')):
    if d and os.path.isfile(os.path.join(d, 'outils', 'mkimv.py')):
        sys.path.append(os.path.join(d, 'outils'))
        break
sys.dont_write_bytecode = True

import numpy as np

import mkimv

W, H, BX, BY = 640, 360, 80, 45
N = BX * BY                                   # 3 600 blocs de 8 x 8
MX, MY = 40, 23                               # macroblocs de 16 x 16 ; la dernière rangée n'a que 8 lignes visibles
M = MX * MY
FS = 15750
FPS_MIN, FPS_MAX = 24, 30
RETRAIT = 256                                 # comme mkfilm.py : sous 30 images/s, le son est livré un peu moins en avance
SKIP, COPIE, UNI, DEG8, NIV, QUART, BRUT = range(7)
DEG16, D2, D8, DBRUT = range(4)
MOTS8 = np.array([0, 2, 2, 5, 11, 13, 65])
MOTS16 = np.array([5, 7, 13, 65])
# cycles du CPU par entrée (par suite pour copie et uni), mesurés dans l'émulateur avec VIDEO.IRX (rapport 39 §8), lecture de la microSD comprise
COUT8 = np.array([0, 345, 325, 1800, 1950, 2150, 6200], np.float32)
COUT16 = np.array([1850, 2400, 3000, 6600], np.float32)
COUT_FIXE = 45_000                            # par image : son, en-tête, copie de l'image, boucle
BUDGET, BUDGET_MAX, MOTS_MAX = 495_000, 520_000, 5500      # par image ; mesuré : environ 55 % du processeur à 30 images/s
PLAFOND_LAMBDA = 0.05                         # prix d'un cycle, en erreur, quand la place ne manque pas
REPOS = 270                                   # un bloc pas recodé depuis tant d'images est recodé (à 30 images/s : 9 s)
KCAND, KCAND16 = 1800, 450                    # blocs et macroblocs dont on essaie tous les types, les plus faux d'abord
WC = np.array([.9, 1.4, .7], np.float32)
GRIS = np.array([.3, .59, .11], np.float32)
LIG, COL = np.mgrid[0:BY, 0:BX].reshape(2, -1)
OY, OX = np.mgrid[0:8, 0:8].reshape(2, -1)
# les 4 blocs de 8 x 8 de chaque macrobloc (-1 : sous l'image)
QI = np.array([[((2 * (m // MX) + q // 2) * BX + 2 * (m % MX) + q % 2) if 2 * (m // MX) + q // 2 < BY else -1 for q in range(4)] for m in range(M)])
MVAL = np.ones((M, 256), np.float32)
MVAL[-MX:, 128:] = 0
# table RGB565 -> RGB sur 8 bits (recopie des bits de tête, comme la carte)
_v = np.arange(65536)
RVB = np.stack([(_v >> 11) << 3 | _v >> 13, (_v >> 5 & 63) << 2 | (_v >> 9 & 3), (_v & 31) << 3 | (_v >> 2 & 7)], -1).astype(np.float32)
RACINE = np.sqrt(WC)
RVBW = RVB * RACINE                            # pour l'erreur : les couleurs déjà pondérées


# ------------------------------------------------------------------------------------------------ les couleurs et les blocs
def vers565(a):
    a = np.clip(a, 0, 255)
    r = np.rint(a[..., 0] * (31 / 255)).astype(np.uint16)
    v = np.rint(a[..., 1] * (63 / 255)).astype(np.uint16)
    b = np.rint(a[..., 2] * (31 / 255)).astype(np.uint16)
    return r << 11 | v << 5 | b


def moy(a, b):
    """La moyenne de deux couleurs RGB565, comme le lecteur la calcule (§7)."""
    return (a & b) + (((a ^ b) & 0xF7DE) >> 1)


def blocs(a):
    return a.reshape((BY, 8, BX, 8) + a.shape[2:]).swapaxes(1, 2).reshape((N, 64) + a.shape[2:])


def image(b):
    return b.reshape((BY, BX, 8, 8) + b.shape[2:]).swapaxes(1, 2).reshape((H, W) + b.shape[2:])


def mblocs(a):
    a = np.pad(a, ((0, 8), (0, 0)) + ((0, 0),) * (a.ndim - 2), 'edge')
    return a.reshape((MY, 16, MX, 16) + a.shape[2:]).swapaxes(1, 2).reshape((M, 256) + a.shape[2:])


def mimage(b):
    return b.reshape((MY, MX, 16, 16) + b.shape[2:]).swapaxes(1, 2).reshape((MY * 16, W) + b.shape[2:])[:H]


def erreur(b, mots, poids=None):
    """Erreur (somme des carrés pondérés par couleur) de chaque ligne de b (n, k, 3) contre les mots RGB565 (n, k)."""
    d = b * RACINE
    d -= RVBW.take(mots, axis=0)
    if poids is not None and poids.ndim == 2:
        return np.einsum('nki,nki,nk->n', d, d, poids)
    d = d.reshape(len(d), -1)
    s = np.einsum('ij,ij->i', d, d)
    return s * poids if poids is not None else s


# ------------------------------------------------------------------------------------------------ les types de blocs
def deux_couleurs(b):
    """(n, k, 3) -> (c0, c1, masque (n, k)) : deux couleurs et, pour chaque pixel, laquelle."""
    l = b @ GRIS
    m = l > l.mean(1, keepdims=True)
    tout = b.sum(1)
    for tour in range(3):
        n = m.sum(1)[:, None]
        s1 = (m[:, None].astype(np.float32) @ b)[:, 0]
        c1 = vers565(s1 / np.maximum(n, 1))
        c0 = vers565((tout - s1) / np.maximum(b.shape[1] - n, 1))
        a, z = RVB[c0], RVB[c1]
        m = (b @ (2 * WC * (z - a))[..., None])[..., 0] > ((z * z - a * a) @ WC)[:, None]
    return c0, c1, m


def quarts(b):
    """(n, 64, 3) -> (mots (n, 12), pixels (n, 64)) : 4 carrés de 4 x 4 à deux couleurs chacun."""
    n = len(b)
    q = b.reshape(n, 2, 4, 2, 4, 3).swapaxes(2, 3).reshape(n * 4, 16, 3)
    c0, c1, m = deux_couleurs(q)
    pix = np.where(m, c1[:, None], c0[:, None]).reshape(n, 2, 2, 4, 4).swapaxes(2, 3).reshape(n, 64)
    bits = (m @ (1 << np.arange(15, -1, -1))).astype(np.uint16)
    return np.stack([c0, c1, bits], 1).reshape(n, 12), pix


NIVEAUX = np.array([0, .25, .75, 1], np.float32)


def quatre_niveaux(b):
    """(n, 64, 3) -> (mots (n, 10) : c0, c1, 8 lignes de 2 bits par pixel ; pixels (n, 64))."""
    l = b @ GRIS
    haut = l > l.mean(1, keepdims=True)
    nh = np.maximum(haut.sum(1), 1)[:, None]
    z = (haut[:, None].astype(np.float32) @ b)[:, 0] / nh
    a = (b.sum(1) - z * haut.sum(1)[:, None]) / np.maximum(64 - haut.sum(1), 1)[:, None]
    # les deux moyennes sont à peu près aux niveaux 1/6 et 5/6 : on écarte, puis on ajuste par moindres carrés
    c0, c1 = a - .25 * (z - a), z + .25 * (z - a)
    for tour in range(2):
        ax = c1 - c0
        u = ((b - c0[:, None]) @ ax[..., None])[..., 0] / np.maximum((ax * ax).sum(1), 1e-3)[:, None]
        k = (u > .125).view(np.int8) + (u > .5) + (u > .875)
        t = NIVEAUX[k]
        s11 = (t * t).sum(1)
        s01 = t.sum(1) - s11
        s00 = 64 - 2 * t.sum(1) + s11
        r1 = (t[:, None] @ b)[:, 0]
        r0 = b.sum(1) - r1
        det = s00 * s11 - s01 * s01
        ok = (det > 1e-2)[:, None]
        det = np.maximum(det, 1e-2)[:, None]
        c0 = np.where(ok, (s11[:, None] * r0 - s01[:, None] * r1) / det, c0)
        c1 = np.where(ok, (s00[:, None] * r1 - s01[:, None] * r0) / det, c1)
    a, z = vers565(c0), vers565(c1)
    h = moy(a, z)
    pal = np.stack([a, moy(a, h), moy(h, z), z], 1)                       # (n, 4)
    p = RVB[pal] * np.sqrt(WC)
    q = b * np.sqrt(WC)
    d = (p * p).sum(-1)[:, None] - 2 * (q @ p.swapaxes(1, 2))             # distance² sans le terme en b²
    k = d.argmin(2)
    pix = np.take_along_axis(pal, k, 1)
    bits = (k.reshape(len(b), 8, 8) @ (1 << np.arange(14, -1, -2))).astype(np.uint16)
    return np.concatenate([a[:, None], z[:, None], bits], 1), pix


def _poids_degrade(s):
    """Poids des 4 coins (hg, hd, bg, bd) sur chaque pixel : deux plans, de part et d'autre de la diagonale i + j = s - 1."""
    j, i = np.mgrid[0:s, 0:s].reshape(2, -1)
    a, b = (i + .5) / s, (j + .5) / s
    o = np.zeros_like(a)
    return np.where((i + j < s)[:, None], np.stack([1 - a - b, a, b, o], 1), np.stack([o, 1 - b, 1 - a, a + b - 1], 1)).astype(np.float32)


DEG = {s: (_poids_degrade(s), np.linalg.pinv(_poids_degrade(s).astype(np.float64)).astype(np.float32)) for s in (8, 16)}


def _entiers(s):
    """Les mêmes plans en entiers : valeur = (poids @ coins) // (2 s)."""
    return np.rint(_poids_degrade(s) * (2 * s)).astype(np.float32)


DEGI = {s: _entiers(s) for s in (8, 16)}


def degrade_pixels(coins, s):
    """coins (n, 4) en RGB565 -> (n, s*s) : la formule entière du §7, celle de la carte."""
    v = (DEGI[s] @ RVB.take(coins, axis=0) * (1 / (2 * s))).astype(np.uint16)      # entiers exacts en flottant (< 2^24)
    return (v[..., 0] >> 3) << 11 | (v[..., 1] >> 2) << 5 | v[..., 2] >> 3


def degrade(b, s):
    coins = vers565(np.einsum('ck,nki->nci', DEG[s][1], b))
    return coins, degrade_pixels(coins, s)


def demi16(b):
    """(n, 256, 3) -> (n, 64, 3) : moyennes 2 x 2."""
    return b.reshape(len(b), 8, 2, 8, 2, 3).mean((2, 4)).reshape(len(b), 64, 3)


def double16(p):
    """(n, 64) -> (n, 256) : chaque pixel 2 x 2."""
    return p.reshape(-1, 8, 1, 8, 1).repeat(2, 2).repeat(2, 4).reshape(len(p), 256)


# ------------------------------------------------------------------------------------------------ le mouvement
def quart(a):
    return (a @ GRIS).reshape(H // 4, 4, W // 4, 4).mean((1, 3))


def chercher(t4, r4):
    """Vecteurs (2, N) multiples de 4, à ± 32 pixels : où chaque bloc de t se retrouve le mieux dans r (images au quart)."""
    best, mv = np.full(N, 1e18, np.float32), np.zeros((2, N), int)
    pad = np.pad(r4, 8, constant_values=1e4)
    ordre = sorted(((dy, dx) for dy in range(-8, 9) for dx in range(-8, 9)), key=lambda v: abs(v[0]) + abs(v[1]))
    for dy, dx in ordre:
        d = t4 - pad[8 + dy:8 + dy + H // 4, 8 + dx:8 + dx + W // 4]
        d *= d
        d = d[:, ::2] + d[:, 1::2]
        s = (d[::2] + d[1::2]).reshape(-1) + (abs(dx) + abs(dy)) * 2
        m = s < best
        best[m] = s[m]
        mv[0, m], mv[1, m] = 4 * dy, 4 * dx
    return mv


def affiner(cible, plat, i, essais):
    """Pour les blocs i : le meilleur vecteur parmi essais, puis ses voisins à 2 puis 1 pixel. cible : la luminance des blocs i ;
    plat : la luminance de l'image de référence, à la suite."""
    n = len(i)
    lg, cl = LIG[i] * 8, COL[i] * 8
    bd = np.full(n, 1e18, np.float32)
    bm = np.zeros((2, n), int)

    def essaie(c):
        y0, x0 = lg + c[0], cl + c[1]
        ok = (y0 >= 0) & (x0 >= 0) & (y0 <= H - 8) & (x0 <= W - 8) & (np.abs(c[0]) < 128) & (np.abs(c[1]) < 128)
        r = plat.take((np.clip(y0, 0, H - 8) * W + np.clip(x0, 0, W - 8))[:, None] + OY * W + OX)
        d = cible - r
        d *= d
        s = np.where(ok, d.sum(1), 1e18)
        m = s < bd * .98 - 1                  # à peine mieux ne suffit pas : des vecteurs stables font de longues suites
        bd[m] = s[m]
        bm[0, m], bm[1, m] = c[0][m], c[1][m]

    for c in essais:
        essaie(np.broadcast_to(np.asarray(c).reshape(2, -1), (2, n)))
    for pas in (2, 1):
        base = bm.copy()
        for a in (-pas, 0, pas):
            for c in (-pas, 0, pas):
                if a or c:
                    essaie(base + np.array([[a], [c]]))
    return bm


def decaler(prec, dy, dx):
    """Le décalage global du §7 : I(x, y) = P(x + dx, y + dy) quand ce point est dans l'image."""
    out = prec.copy()
    y0, y1, x0, x1 = max(0, -dy), min(H, H - dy), max(0, -dx), min(W, W - dx)
    if y1 > y0 and x1 > x0:
        out[y0:y1, x0:x1] = prec[y0 + dy:y1 + dy, x0 + dx:x1 + dx]
    return out


# ------------------------------------------------------------------------------------------------ une image
def preparer(t, avant, apres):
    """Ce qui ne dépend que de la vidéo d'origine : se calcule d'avance, sur un autre fil."""
    b = blocs(t)
    fixe = erreur_rgb(b, blocs(apres))
    ecart = b.std(1).mean(1)
    # ce qui reste à l'écran compte double ou triple ; dans le fouillis, l'œil voit moins les fautes
    poids = ((1 + 2 * np.exp(-fixe / 3000)) / (1 + ecart / 96)).astype(np.float32)
    return b, mblocs(t), chercher(quart(t), quart(avant)), poids


def erreur_rgb(a, b):
    d = a - b
    d *= d
    return (d @ WC).sum(1)


class Codeur:
    def __init__(self, budget=BUDGET, mots_max=MOTS_MAX, types=None):
        self.prec = np.zeros((H, W), np.uint16)
        self.budget, self.mots_max = budget, mots_max
        self.types = types                    # pour l'étude : ensemble de noms permis (None : tous)
        self.age = np.arange(N) % REPOS       # étalés : les blocs ne vieillissent pas tous ensemble
        self.lam = 1.0

    def image(self, prep):
        """-> (mots de l'image, statistiques) ; self.prec devient l'image telle que le lecteur l'aura."""
        b, mb, mv, poids = prep
        budget, mots_max = self.budget - COUT_FIXE, self.mots_max
        prec = self.prec
        d0 = erreur(b, blocs(prec)) * poids
        # -- le décalage global (panoramiques) --
        glob = (0, 0)
        base = prec
        v, nb = np.unique(mv, axis=1, return_counts=True)
        lum_prec = RVB[prec] @ GRIS
        lum = b @ GRIS
        # le décalage le plus fréquent, au pixel près, parmi des blocs qui ont du détail et qui bougent
        sub = np.flatnonzero(mv.any(0) & (lum.std(1) > 6))
        if len(sub) > N // 8:
            sub = sub[::max(1, len(sub) // 300)]
            bm = affiner(lum[sub], lum_prec.reshape(-1), sub, [(0, 0), mv[:, sub]])
            v2, nb2 = np.unique(bm, axis=1, return_counts=True)
            dy, dx = (int(x) for x in v2[:, nb2.argmax()])
            if (dy, dx) != (0, 0):
                essai = decaler(prec, dy, dx)
                de = erreur(b, blocs(essai)) * poids
                if de.sum() < d0.sum() * .85:
                    glob, base, d0 = (dy, dx), essai, de
        ancien = blocs(base)
        force = self.age >= REPOS
        # -- le mouvement, pour les blocs qui ne sont pas déjà justes (la source est l'image d'avant, pas l'image décalée) --
        dm = np.full(N, np.inf, np.float32)
        vec = np.zeros((2, N), int)
        copie = np.zeros((N, 64), np.uint16)
        i = np.flatnonzero((d0 > PLAFOND_LAMBDA * COUT8[COPIE] * 4) & ~force)
        if len(i):
            essais = [(0, 0), mv[:, i]] + [v[:, j] for j in nb.argsort()[::-1][:3]]
            if glob != (0, 0):
                essais.append(glob)
            bm = affiner(lum[i], lum_prec.reshape(-1), i, essais)
            vec[:, i] = bm
            adr = ((LIG[i] * 8 + bm[0]) * W + COL[i] * 8 + bm[1])[:, None] + OY * W + OX
            copie[i] = prec.reshape(-1).take(adr)
            dm[i] = erreur(b[i], copie[i]) * poids[i]
        # -- les types qui dessinent : seulement pour les blocs les plus faux --
        gain = np.where(force, np.inf, np.minimum(d0, dm))
        ordre = np.argsort(-gain, kind='stable')[:KCAND]
        idx = np.sort(ordre[gain[ordre] > PLAFOND_LAMBDA * 300])
        pix = np.zeros((7, N, 64), np.uint16)
        D = np.full((7, N), np.inf, np.float32)
        D[SKIP], D[COPIE], pix[COPIE] = d0, dm, copie
        uni = vers565(b.mean(1))
        pix[UNI] = uni[:, None]
        D[UNI] = erreur(b, pix[UNI]) * poids
        champs = {}
        if len(idx):
            bi, p = b[idx], poids[idx]
            coins, pix[DEG8, idx] = degrade(bi, 8)
            champs[DEG8] = np.zeros((N, 4), np.uint16)
            champs[DEG8][idx] = coins
            m, pix[NIV, idx] = quatre_niveaux(bi)
            champs[NIV] = np.zeros((N, 10), np.uint16)
            champs[NIV][idx] = m
            m, pix[QUART, idx] = quarts(bi)
            champs[QUART] = np.zeros((N, 12), np.uint16)
            champs[QUART][idx] = m
            pix[BRUT, idx] = vers565(bi)
            champs[BRUT] = pix[BRUT]
            for t in (DEG8, NIV, QUART, BRUT):
                D[t, idx] = erreur(bi, pix[t, idx]) * p
        D[SKIP, force] = D[COPIE, force] = np.inf
        D[:, force] *= 10                     # recodés pour de bon : la qualité d'abord
        # -- les macroblocs --
        pm = mimage_poids(poids)
        D16 = np.full((4, M), np.inf, np.float32)
        pix16 = np.zeros((4, M, 256), np.uint16)
        champs16 = {}
        g16 = np.where(QI >= 0, np.where(force, 1e12, gain)[QI], 0).sum(1)
        ordre = np.argsort(-g16, kind='stable')[:KCAND16]
        im = np.sort(ordre[g16[ordre] > PLAFOND_LAMBDA * 1000])
        if len(im):
            bm16 = mb[im]
            pv = pm[im] * MVAL[im]
            demi = demi16(bm16)
            coins, pix16[DEG16, im] = degrade(bm16, 16)
            champs16[DEG16] = np.zeros((M, 4), np.uint16)
            champs16[DEG16][im] = coins
            c0, c1, m = deux_couleurs(demi)
            champs16[D2] = np.zeros((M, 6), np.uint16)
            champs16[D2][im] = np.concatenate([c0[:, None], c1[:, None], (m.reshape(-1, 4, 16) @ (1 << np.arange(15, -1, -1))).astype(np.uint16)], 1)
            pix16[D2, im] = double16(np.where(m, c1[:, None], c0[:, None]))
            mots, pp = quarts(demi)
            champs16[D8] = np.zeros((M, 12), np.uint16)
            champs16[D8][im] = mots
            pix16[D8, im] = double16(pp)
            champs16[DBRUT] = np.zeros((M, 64), np.uint16)
            champs16[DBRUT][im] = vers565(demi)
            pix16[DBRUT, im] = double16(champs16[DBRUT][im])
            forces16 = np.where((QI >= 0) & force[QI], 1, 0).any(1)[im]
            for t in range(4):
                D16[t, im] = erreur(bm16, pix16[t, im], pv) * np.where(forces16, 10, 1)
        C8, C16 = COUT8.copy(), COUT16.copy()
        if self.types is not None:
            for t, nom in enumerate(('saute', 'copie', 'uni', 'degrade8', 'niveaux', 'quarts', 'brut')):
                if nom not in self.types:
                    D[t] = np.inf
            for t, nom in enumerate(('degrade16', 'demi2', 'demi8', 'demibrut')):
                if nom not in self.types:
                    D16[t] = np.inf
        # -- le choix : le plus petit « erreur + lambda x cycles » --
        gauche = np.arange(N) - 1
        meme_v = (COL > 0) & (vec == vec[:, gauche]).all(0) & np.isfinite(D[COPIE]) & np.isfinite(D[COPIE][gauche])
        meme_c = (COL > 0) & (uni == uni[gauche])
        Cb = np.repeat(C8[:, None], N, 1)     # prolonger une suite ne coûte presque rien
        Cb[COPIE][meme_v] *= .25
        Cb[UNI][meme_c] *= .25
        val = QI >= 0
        arange = np.arange(N)

        def essai(lam):
            J = D + lam * Cb
            k = J.argmin(0)
            meme = (COL > 0) & (k == k[gauche]) & (((k == COPIE) & meme_v) | ((k == UNI) & meme_c))
            jm = np.where(meme, D[k, arange], J[k, arange])
            J16 = D16 + lam * C16[:, None]
            k16 = J16.argmin(0)
            grand = J16[k16, np.arange(M)] < np.where(val, jm[QI], 0).sum(1)
            pris = np.zeros(N, bool)
            x = QI[grand]
            pris[x[x >= 0]] = True
            meme &= ~pris & ~pris[gauche]
            suite = longueurs(meme)
            tete = suite > 0
            garde = tete & ~pris & (k != SKIP)
            cyc = C8[k][garde].sum() + C16[k16][grand].sum() + (4000 if glob != (0, 0) else 0)
            mots = MOTS8[k][garde].sum() + MOTS16[k16][grand].sum()
            return (k, k16, grand, pris, suite), cyc, mots

        def tient(r):
            return r[1] <= budget and r[2] <= mots_max - 1100

        # on part du lambda de l'image d'avant : on l'encadre d'un facteur 2, puis quatre coupes en deux
        hi = max(self.lam, PLAFOND_LAMBDA)
        e = essai(hi)
        if tient(e):
            lo = None
            while hi > PLAFOND_LAMBDA:
                bas = max(hi / 2, PLAFOND_LAMBDA)
                r = essai(bas)
                if not tient(r):
                    lo = bas
                    break
                hi, e = bas, r
        else:
            while not tient(e):
                lo, hi = hi, hi * 2 if hi < self.lam * 4 else hi * 8
                e = essai(hi)
        if lo is not None:
            for _ in range(4):
                mid = (lo * hi) ** .5
                r = essai(mid)
                if tient(r):
                    hi, e = mid, r
                else:
                    lo = mid
        self.lam = hi
        (k, k16, grand, pris, suite), cyc, mots = e
        # -- l'image obtenue --
        out = ancien.copy()
        for t in range(1, 7):
            m = (k == t) & ~pris
            out[m] = pix[t, m]
        img = image(out)
        if grand.any():
            mm = mblocs(img)
            for t in range(4):
                m = grand & (k16 == t)
                mm[m] = pix16[t, m]
            img = mimage(mm)
        self.prec = img.copy()
        intra = ((k >= UNI) & ~pris) | pris
        self.age = np.where(intra, 0, self.age + 1)
        # -- les mots (§7) --
        sortie = [np.array([(glob[0] & 255) << 8 | glob[1] & 255], np.uint16)]

        def section(lignes):
            sortie.append(np.array([len(lignes)], np.uint16))
            sortie.append(np.ascontiguousarray(lignes, dtype=np.uint16).reshape(-1))

        place = np.arange(N)
        for t, val_ in ((COPIE, ((vec[0] & 255) << 8 | vec[1] & 255)), (UNI, uni)):
            j = np.flatnonzero((k == t) & ~pris & (suite > 0))
            section(np.stack([j | (suite[j] - 1) << 12, val_[j]], 1))
        for t in (DEG8,):
            j = np.flatnonzero((k == t) & ~pris)
            section(np.column_stack([j, champs[t][j]]) if len(j) else np.zeros((0, 5)))
        j = np.flatnonzero(grand & (k16 == DEG16))
        section(np.column_stack([j, champs16[DEG16][j]]) if len(j) else np.zeros((0, 5)))
        for t, taille in ((NIV, 11), (QUART, 13), (BRUT, 65)):
            j = np.flatnonzero((k == t) & ~pris)
            section(np.column_stack([j, champs[t][j]]) if len(j) else np.zeros((0, taille)))
        for t, taille in ((D2, 7), (D8, 13), (DBRUT, 65)):
            j = np.flatnonzero(grand & (k16 == t))
            section(np.column_stack([j, champs16[t][j]]) if len(j) else np.zeros((0, taille)))
        sortie = np.concatenate(sortie)
        stats = dict(mots=len(sortie), cycles=int(cyc) + COUT_FIXE, glob=glob,
                     types=np.concatenate([np.bincount(k[~pris & ((suite > 0))], minlength=7), np.bincount(k16[grand], minlength=4)]))
        return sortie, stats


def longueurs(meme):
    """meme[i] : le bloc i prolonge la suite du bloc i - 1. -> à la tête de chaque suite (16 blocs au plus), sa longueur ; 0 ailleurs."""
    i = np.arange(N)
    tete = np.maximum.accumulate(np.where(~meme, i, 0))      # la tête naturelle
    rang = i - tete
    debut = rang % 16 == 0                                    # coupée tous les 16
    d = np.flatnonzero(debut)
    out = np.zeros(N, int)
    out[d] = np.diff(np.append(d, N))
    return out


def mimage_poids(poids):
    """Le poids de chaque pixel de chaque macrobloc, d'après celui des blocs de 8 x 8."""
    p = np.repeat(np.repeat(poids.reshape(BY, BX), 8, 0), 8, 1)
    return mblocs(p)


# ------------------------------------------------------------------------------------------------ le film
def images_video(src, debut=None, duree=None, fps=30):
    """Chaque image : (H, W, 3) en flottants de 0 à 255, entière, avec des bandes noires si la vidéo n'est pas en 16:9."""
    vf = (f'fps={fps},scale={W}:{H}:force_original_aspect_ratio=decrease:flags=area,'
          f'pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,format=rgb24')
    cmd = [mkimv.ffmpeg_path(), '-v', 'error'] + (['-ss', str(debut)] if debut else []) + (['-t', str(duree)] if duree else [])
    for x in mkimv.images_brutes(cmd + ['-i', src, '-an', '-vf', vf, '-f', 'rawvideo', '-'], W * H * 3):
        yield np.frombuffer(x, np.uint8).reshape(H, W, 3).astype(np.float32)


def son_image(pcm, k, fps):
    a, z = (max(0, i * FS // fps // 2 * 2 - (RETRAIT if fps < 30 else 0)) for i in (k, k + 1))
    return np.frombuffer(pcm[a:z].ljust(z - a, b'\x80'), '>u2').astype(np.uint16) if pcm else np.zeros(0, np.uint16)


def psnr(a, b):
    m = float(((a.astype(np.float64) - b) ** 2).mean())
    return 99.0 if m == 0 else min(99.0, 10 * np.log10(255 ** 2 / m))


def ecrire(dst, images, pcm=b'', fps=30, progres=None, budget=BUDGET, types=None):
    """images : itérable de (H, W, 3). Le fichier ne prend son nom qu'une fois complet. -> liste des statistiques, avec 'psnr'."""
    if not FPS_MIN <= fps <= FPS_MAX:
        raise SystemExit(f'ce format demande {FPS_MIN} à {FPS_MAX} images par seconde')
    codeur = Codeur(budget, types=types)
    part = dst + '.part'
    st = []
    images = iter(images)
    pool = ThreadPoolExecutor(1)
    try:
        with open(part, 'wb') as f:
            f.write(bytes(512))
            t = next(images, None)
            avant = np.zeros((H, W, 3), np.float32)
            file = []
            while t is not None or file:
                while t is not None and len(file) < 4:
                    apres = next(images, None)
                    file.append((t, pool.submit(preparer, t, avant, t if apres is None else apres)))
                    avant, t = t, apres
                src, prep = file.pop(0)
                mots, s = codeur.image(prep.result())
                a = son_image(pcm, len(st), fps)
                f.write(np.concatenate([[len(a)], a, [len(mots)], mots]).astype('>u2').tobytes())
                st.append(dict(s, son=len(a), psnr=psnr(RVB[codeur.prec], src), crc=hash(codeur.prec.tobytes())))
                if progres:
                    progres(len(st))
            if not st:
                raise SystemExit('aucune image lue')
            f.write(bytes(-f.tell() % 512))
            h = np.zeros(256, '>u2')
            h[:10] = [0x494D, 0x5633, 1, W, H, fps, FS, len(st) & 0xFFFF, len(st) >> 16, 1 if pcm else 0]
            f.seek(0)
            f.write(h.tobytes())
        os.replace(part, dst)
    finally:
        getattr(images, 'close', int)()
        pool.shutdown(cancel_futures=True)
        if os.path.exists(part):
            os.unlink(part)
    return st


def verifier(chemin, video=None, debut=None, duree=None, attendu=None):
    """Relit le fichier avec le décodeur séparé. Contrôle tailles, places, budget ; donne le PSNR si la vidéo est là.
    attendu : les empreintes des images du convertisseur, pour les comparer."""
    import lireimv3
    try:
        it = lireimv3.lire(chemin)
        h = next(it)
        fps = int(h[5])
        src = images_video(video, debut, duree, fps) if video else None
        ps, mots, cyc = [], [], []
        for k, (img, son, c) in enumerate(it):
            total = c['mots']
            if total > MOTS_MAX:
                raise lireimv3.Faux(f'image {k} : {total} mots, plus que le budget de {MOTS_MAX}')
            estime = COUT_FIXE + sum(float(COUT8[t] if t < 7 else COUT16[t - 7]) * c[n] for t, n in
                                     zip((1, 2, 3, 7, 4, 5, 6, 8, 9, 10), lireimv3.NOMS))
            if estime > BUDGET_MAX:
                raise lireimv3.Faux(f'image {k} : {estime:.0f} cycles estimés, plus que le budget de {BUDGET_MAX}')
            if attendu is not None and hash(img.tobytes()) != attendu[k]:
                raise lireimv3.Faux(f'image {k} : le décodeur ne retrouve pas l\'image du convertisseur')
            if src is not None:
                t = next(src, None)
                if t is not None:
                    ps.append(psnr(RVB[img], t))
            mots.append(total)
            cyc.append(estime)
        if src is not None:
            src.close()
    except lireimv3.Faux as e:
        raise SystemExit(f'{chemin} : {e}')
    texte = (f'{chemin} : juste, {len(mots)} images à {fps} images/s, {np.mean(mots):.0f} mots par image (au plus {max(mots)}), '
             f'{np.mean(cyc) / 1000:.0f} 000 cycles estimés (au plus {max(cyc) / 1000:.0f} 000)')
    if ps:
        texte += f', PSNR {np.mean(ps):.2f} dB (au moins {min(ps):.2f})'
    print(texte)
    return dict(images=len(mots), mots=mots, cycles=cyc, psnr=ps)


def main():
    p = argparse.ArgumentParser(description='vidéo → film IMV3, 640 × 360 (rapport 39)')
    p.add_argument('source', nargs='?'); p.add_argument('sortie', nargs='?')
    p.add_argument('--debut', type=float); p.add_argument('--duree', type=float)
    p.add_argument('--fps', type=int, default=30)
    p.add_argument('--verifier', nargs='?', const=True, metavar='FILM.IMV')
    a = p.parse_args()
    if isinstance(a.verifier, str) and not a.sortie:
        verifier(a.verifier, a.source, a.debut, a.duree)
        return
    if not a.source or not a.sortie:
        p.error('il faut la vidéo et le fichier de sortie')
    total = int((a.duree or max((mkimv.probe_duree(a.source) or 0) - (a.debut or 0), 0)) * a.fps)
    t0 = time.monotonic()

    def montrer(n):
        if sys.stderr.isatty() and n % 15 == 0:
            print(f'\r  {n} / {total} images, {n / (time.monotonic() - t0):.1f} par seconde ', end='', file=sys.stderr, flush=True)
    st = ecrire(a.sortie, images_video(a.source, a.debut, a.duree, a.fps), mkimv.audio_samples(a.source, a.debut, a.duree), a.fps, montrer)
    dt = time.monotonic() - t0
    print(f'{a.sortie} : {len(st)} images, {os.path.getsize(a.sortie)} octets, {np.mean([s["mots"] + s["son"] + 2 for s in st]):.0f} mots '
          f'par image en moyenne, PSNR {np.mean([s["psnr"] for s in st]):.2f} dB, {dt:.0f} s ({len(st) / dt:.1f} images/s)')
    if a.verifier:
        verifier(a.sortie, a.source, a.debut, a.duree, [s['crc'] for s in st])


if __name__ == '__main__':
    main()
