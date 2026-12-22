#!/usr/bin/env python3
"""lune.py : de quoi LIRE et juger l'écran de Lune (rapport 07 §2), d'après le contrat et lune() de maquettes/bureau.py seuls : recherche rapide d'un texte 8 x 16,
lecture des nombres du tableau de bord (altitude, vitesse, score), largeur de la barre de carburant, modèle du tableau de bord (72 px en bas) et du
départ (« Un bouton de la souris pour commencer »)."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'apps'))
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
import numpy as np      # noqa: E402
import modeles6 as MO   # noqa: E402
import ecran as E       # noqa: E402

B = E.B
W, H, BAS = 700, 356, 72
HV = H - BAS
TEXTE_DEPART = 'Un bouton de la souris pour commencer'
GRIS, CLAIR, NOIR, BLANC = B.GRIS, B.CLAIR, B.NOIR, B.BLANC

_G = None


def glyphes():
    global _G
    if _G is None:
        _G = MO.glyphes()
    return _G


def masque_texte(s):
    g = glyphes()
    m = np.zeros((16, 8 * len(s)), dtype=bool)
    for k, ch in enumerate(s.encode('latin-1', 'replace')):
        m[:, 8 * k:8 * k + 8] = g[ch]
    return m


def chercher(img, s, tolerance=4, couleurs=None):
    """Positions (x, y) où `s` (police 8 x 16) est dessiné dans `img` (RGB565) : les pixels d'une couleur d'encre forment les glyphes de `s`, à `tolerance`
    pixels près. Rapide : une somme de décalages par pixel d'encre du texte, au lieu d'une boucle sur chaque position."""
    T = masque_texte(s)
    h, w = img.shape
    th, tw = T.shape
    if w < tw or h < th:
        return []
    ys, xs = np.nonzero(T)
    nT = len(ys)
    res = []
    cols = couleurs
    if cols is None:
        u, c = np.unique(img, return_counts=True)
        cols = [int(v) for v, n in sorted(zip(u, c), key=lambda t: -t[1]) if n >= nT // 3][:8]
    H2, W2 = h - th + 1, w - tw + 1
    for col in cols:
        Bm = (img == col).astype(np.int32)
        corr = np.zeros((H2, W2), dtype=np.int32)
        for (j, i) in zip(ys, xs):
            corr += Bm[j:j + H2, i:i + W2]
        ii = np.zeros((h + 1, w + 1), dtype=np.int32)
        ii[1:, 1:] = Bm.cumsum(0).cumsum(1)
        somme = ii[th:th + H2, tw:tw + W2] - ii[0:H2, tw:tw + W2] - ii[th:th + H2, 0:W2] + ii[0:H2, 0:W2]
        mism = somme + nT - 2 * corr
        for (y, x) in zip(*np.nonzero(mism <= tolerance)):
            res.append((int(x), int(y)))
    return sorted(set(res))


def lire_apres(img, x, y, n_label, maxc=12, alphabet='0123456789-+ '):
    """Lit les caractères qui suivent, sur la même grille de 8 pixels, un label de `n_label` caractères dessiné en (x, y) : rend la chaîne lue."""
    g = glyphes()
    ref = {c: g[ord(c)] for c in alphabet}
    zone = img[y:y + 16, x:x + 8 * (n_label + maxc)]
    if zone.shape[1] < 8 * (n_label + maxc):
        maxc = zone.shape[1] // 8 - n_label
    u, c = np.unique(zone, return_counts=True)
    fond = u[np.argmax(c)]
    out = ''
    for k in range(n_label, n_label + maxc):
        cell = img[y:y + 16, x + 8 * k:x + 8 * k + 8] != fond
        t = '?'
        for ch, mk in ref.items():
            if (cell == mk).all():
                t = ch
                break
        out += t
    return out


def nombre(chaine):
    """Le nombre (entier signé) écrit dans `chaine` (espaces autour, zéros de tête permis), ou None."""
    s = chaine.strip()
    if not s or '?' in s:
        return None
    try:
        return int(s)
    except ValueError:
        return None


def tableau(img, w=W, h=H):
    """Lit le tableau de bord d'une zone Lune (RGB565 h x w) : {'altitude': n, 'vitesse': n, 'score': n, 'pos': {label: (x, y)}} (None si introuvable)."""
    out = {'pos': {}}
    bas = img[h - BAS:, :]
    for cle, label in (('altitude', 'Altitude'), ('vitesse', 'Vitesse'), ('score', 'Score'), ('carburant', 'Carburant')):
        p = chercher(bas, label)
        out['pos'][cle] = (p[0][0], p[0][1] + h - BAS) if p else None
        if cle != 'carburant':
            if p:
                x, y = p[0][0], p[0][1] + h - BAS
                out[cle] = nombre(lire_apres(img, x, y, len(label), 8 if cle == 'score' else 10))
            else:
                out[cle] = None
    return out


def barre_carburant(img, w=W, h=H):
    """(fraction pleine, largeur) de la barre de carburant, cherchée à sa place de la maquette (cadre noir de 160 x 16 en (14, h − 72 + 30)) ; None si absente."""
    y0 = h - BAS + 30
    cadre = img[y0:y0 + 16, 14:14 + 160]
    if cadre.shape != (16, 160) or not (cadre[0] == NOIR).all() or not (cadre[15] == NOIR).all():
        return None
    interieur = img[y0 + 8, 15:14 + 159]
    pleins = int((interieur != NOIR).sum())
    return pleins / 158.0, pleins


def tableau_modele(altitude=412, vitesse=-18, score=0, carburant=118, w=W, h=H):
    """Le tableau de bord de la maquette (72 px en bas d'une zone w x h), tel que lune() de bureau.py le dessine ; rend la zone (RGB565, h x w) : le haut est noir."""
    def dessin(g, ww, hh):
        hv = hh - BAS
        g.rect(0, 0, ww, hh, NOIR)
        g.rect(0, hv, ww, BAS, GRIS), g.rect(0, hv, ww, 1, CLAIR)
        g.texte(14, hv + 8, 'Carburant', NOIR, GRIS)
        g.rect(14, hv + 30, 160, 16, NOIR), g.rect(15, hv + 31, carburant, 14, BLANC)
        g.texte(ww // 2 - 30, hv + 8, 'Altitude  %04d' % altitude, NOIR, GRIS)
        g.texte(ww // 2 - 30, hv + 30, 'Vitesse  %s%04d' % ('-' if vitesse < 0 else '+', abs(vitesse)), NOIR, GRIS)
        g.texte(ww - 110, hv + 8, 'Score  %d' % score, NOIR, GRIS)
    return MO._zone(w, h, dessin)[:, :w]


def depart_modele(w=W, h=H):
    """Le départ de la maquette : le tableau de bord, plus « Un bouton de la souris pour commencer » à (cx − 4·n, 46) sur noir. (Sol et module : voir stats_haut.)"""
    z = tableau_modele(w=w, h=h).copy()
    return z


def stats_haut(img, w=W, h=H):
    """Ce qui se compare à la maquette sans exiger le même tracé : pixels allumés (non noirs) dans la partie haute (hors tableau de bord), dans la région
    du module (centre de la vue, 120 x 120), dans la moitié basse de la vue (le sol)."""
    hv = h - BAS
    haut = img[:hv, :]
    lit = haut != NOIR
    cx, cy, r = w // 2, int(0.45 * hv), int(0.075 * w)
    mod = lit[max(cy - 60, 0):cy + 70, cx - 60:cx + 60]
    return dict(total=int(lit.sum()), module=int(mod.sum()), sol=int(lit[hv // 2:, :].sum()), cx=cx, cy=cy)


G_LUNE = 0.89            # unités/s² (rapport 07 v0.2 §3 : chute libre de 400 en 30 s)
A_NET = 1.5 * G_LUNE     # poussée de 2,5 g contre la pesanteur : 1,5 g vers le haut


class Pilote:
    """Le pilote de l'essai « descente pilotée » : il ne voit que ce que le joueur voit (altitude en unités et vitesse en unités/s écrites au tableau de bord) et
    connaît les chiffres du contrat (g = 0,89 ; poussée = 2,5 g). Il pousse tant que la vitesse de chute dépasse vd(altitude) = 0,3 + 1,1·√altitude : une descente qui
    freine moins fort que la poussée (1,5 g = 1,3 unité/s²) et arrive à 1 unité/s environ (se poser : moins de 2)."""

    def __init__(self):
        self.pousse = False
        self.dernier = None

    def pousser(self, alt, vit):
        """alt : altitude affichée (unités, entier) ; vit : vitesse affichée (signe : − en descente). Rend True s'il faut pousser."""
        if alt is None or vit is None:
            return self.pousse
        chute = -vit
        vd = 0.3 + 1.1 * max(alt, 0) ** 0.5
        self.pousse = chute > vd
        return self.pousse
