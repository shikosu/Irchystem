#!/usr/bin/env python3
"""imv3_ref.py : décodeur et codeur minimal d'IMV3, écrits d'après le SEUL rapport 39 §7 (bancs_imv3.py). Aucun programme testé n'a été lu.

    lire(octets)  -> Lecture : en-tête, images justes (360 x 640 RGB565), son de chacune (mots), erreur (None ou un texte), « flou » (ce que §7 ne tranche pas)
    Image()       -> une image à écrire, section par section ; fabriquer(...) -> les octets d'un film

Choix faits là où le §7 ne dit rien (notés dans « flou ») :
  - dimensions, fréquence, mots 10 à 255, drapeaux autres que le bit 0 faux : pas dans la liste du §7.4 ; le décodeur continue ;
  - bits 15-12 non nuls dans place8 des sections 3 à 7 : le numéro lu est le mot entier moins ces bits ;
  - un pixel écrit deux fois : la dernière écriture gagne (§7.3 le dit « faux » sans le mettre au §7.4)."""
import numpy as np

W, H = 640, 360
MARQUE = (0x494D, 0x5633)
FS = 15750
RETRAIT = 256
SECTIONS = ('copie', 'uni', 'deg8', 'deg16', 'niv4', 'q2', 'brut', 'd2', 'dq2', 'dbrut')
TAILLES = (2, 2, 5, 5, 11, 13, 65, 7, 13, 65)
# coût minimal (cycles) de chaque entrée : les valeurs les plus basses du §8.1 (le §7.5 y renvoie)
COUTS = (345, 325, 1800, 1850, 1950, 2150, 6200, 2100, 2700, 6600)


class Faux(Exception):
    pass


def signe(o):
    return o - 256 if o > 127 else o


def huit(c):
    """RGB565 -> (r, v, b) sur 8 bits (§7.3 point 5)."""
    r, v, b = c >> 11, c >> 5 & 63, c & 31
    return r << 3 | r >> 2, v << 2 | v >> 4, b << 3 | b >> 2


def degrade(coins, s):
    hg, hd, bg, bd = [huit(c) for c in coins]
    j, i = np.mgrid[0:s, 0:s]
    haut = i + j < s
    plans = []
    for k in range(3):
        a = (2 * s * hg[k] + (hd[k] - hg[k]) * (2 * i + 1) + (bg[k] - hg[k]) * (2 * j + 1)) // (2 * s)
        b = (2 * s * bd[k] + (bg[k] - bd[k]) * (2 * s - 2 * i - 1) + (hd[k] - bd[k]) * (2 * s - 2 * j - 1)) // (2 * s)
        plans.append(np.where(haut, a, b))
    r, v, b = plans
    return ((r >> 3) << 11 | (v >> 2) << 5 | b >> 3).astype(np.uint16)


def moy(a, b):
    return (a & b) + (((a ^ b) & 0xF7DE) >> 1)


def niveaux(g):
    c0, c1 = g[0], g[1]
    m = moy(c0, c1)
    pal = np.array([c0, moy(c0, m), moy(m, c1), c1], np.uint16)
    idx = np.array([[g[2 + l] >> (14 - 2 * x) & 3 for x in range(8)] for l in range(8)])
    return pal[idx]


def quatre_carres(g):
    out = np.zeros((8, 8), np.uint16)
    for q in range(4):
        c0, c1, m = g[3 * q:3 * q + 3]
        for y in range(4):
            for x in range(4):
                out[4 * (q >> 1) + y, 4 * (q & 1) + x] = c1 if m >> (15 - 4 * y - x) & 1 else c0
    return out


def deux(g):
    c0, c1 = g[0], g[1]
    out = np.zeros((8, 8), np.uint16)
    for k in range(4):
        for y in range(2):
            for x in range(8):
                out[2 * k + y, x] = c1 if g[2 + k] >> (15 - 8 * y - x) & 1 else c0
    return out


def doubler(a):
    return a.repeat(2, 0).repeat(2, 1)


def decoder_image(prec, mots, flou=None):
    """prec : l'image d'avant ; mots : les L mots de l'image -> (l'image, nombre d'entrées par section). Lève Faux."""
    L = len(mots)
    if not 11 <= L <= 5500:
        raise Faux('L = %d hors de 11 à 5500' % L)
    sections, p = [], 1
    for s, t in enumerate(TAILLES):
        if p >= L:
            raise Faux('somme des sections : la section %d n\'a plus de place dans L' % (s + 1))
        n = mots[p]
        p += 1
        if p + n * t > L:
            raise Faux('somme des sections : la section %d dépasse L' % (s + 1))
        sections.append([mots[p + k * t:p + (k + 1) * t] for k in range(n)])
        p += n * t
    if p != L:
        raise Faux('somme des sections %d différente de L = %d' % (p, L))
    img = prec.copy()
    ecrit = np.zeros((H, W), bool)
    dy, dx = signe(mots[0] >> 8), signe(mots[0] & 255)
    if dx or dy:
        x0, x1 = max(0, -dx), min(W, W - dx)
        y0, y1 = max(0, -dy), min(H, H - dy)
        if x1 > x0 and y1 > y0:
            img[y0:y1, x0:x1] = prec[y0 + dy:y1 + dy, x0 + dx:x1 + dx]

    def poser(y, x, a):
        h, l = a.shape
        h = min(h, H - y)
        if ecrit[y:y + h, x:x + l].any() and flou is not None:
            flou.add('pixel écrit deux fois')
        ecrit[y:y + h, x:x + l] = True
        img[y:y + h, x:x + l] = a[:h]

    def place8(w, suite=False):
        n = (w >> 12) + 1 if suite else 1
        num = w & 0x0FFF
        if not suite and w >> 12:
            if flou is not None:
                flou.add('bits 15-12 non nuls dans place8 (sections 3 à 7)')
        if num > 3599:
            raise Faux('bloc %d hors de l\'image' % num)
        r, c = divmod(num, 80)
        if c + n > 80:
            raise Faux('suite de %d blocs qui sort de la rangée (colonne %d)' % (n, c))
        return 8 * r, 8 * c, 8 * n

    def place16(w):
        if w > 919:
            raise Faux('macrobloc %d hors de l\'image' % w)
        r, c = divmod(w, 40)
        return 16 * r, 16 * c

    for s, entrees in enumerate(sections):
        for g in entrees:
            if s == 0:
                y, x, l = place8(g[0], True)
                vy, vx = signe(g[1] >> 8), signe(g[1] & 255)
                if not (0 <= y + vy and y + vy + 8 <= H and 0 <= x + vx and x + vx + l <= W):
                    raise Faux('copie dont la source sort de l\'image')
                poser(y, x, prec[y + vy:y + vy + 8, x + vx:x + vx + l])
            elif s == 1:
                y, x, l = place8(g[0], True)
                poser(y, x, np.full((8, l), g[1], np.uint16))
            elif s == 2:
                y, x, _ = place8(g[0])
                poser(y, x, degrade(g[1:5], 8))
            elif s == 3:
                y, x = place16(g[0])
                poser(y, x, degrade(g[1:5], 16))
            elif s == 4:
                y, x, _ = place8(g[0])
                poser(y, x, niveaux(g[1:]))
            elif s == 5:
                y, x, _ = place8(g[0])
                poser(y, x, quatre_carres(g[1:]))
            elif s == 6:
                y, x, _ = place8(g[0])
                poser(y, x, np.array(g[1:], np.uint16).reshape(8, 8))
            else:
                y, x = place16(g[0])
                if s == 7:
                    bloc = deux(g[1:])
                elif s == 8:
                    bloc = quatre_carres(g[1:])
                else:
                    bloc = np.array(g[1:], np.uint16).reshape(8, 8)
                poser(y, x, doubler(bloc))
    return img, [len(e) for e in sections]


class Lecture:
    def __init__(self):
        self.erreur = None          # None, ou pourquoi le §7.4 refuse la suite
        self.tete = None            # les 256 mots
        self.images, self.sons, self.comptes, self.longueurs, self.positions = [], [], [], [], []
        self.flou = set()
        self.fps = self.n = 0
        self.son = False


def lire(octets, garder=True):
    r = Lecture()
    w = np.frombuffer(octets[:len(octets) & ~1], '>u2').astype(int).tolist()
    if len(w) < 256:
        r.erreur = 'en-tête coupé'
        return r
    t = r.tete = w[:256]
    if tuple(t[:2]) != MARQUE or t[2] != 1:
        r.erreur = 'marque ou version fausse'
        return r
    if (t[3], t[4]) != (W, H):
        r.flou.add('dimensions autres que 640 x 360')
    if t[6] != FS:
        r.flou.add('fréquence autre que 15750')
    if any(t[10:]) or t[9] & ~1:
        r.flou.add('mots réservés non nuls')
    r.fps, r.n, r.son = t[5], t[7] | t[8] << 16, bool(t[9] & 1)
    if not r.n:
        r.flou.add('nombre d\'images nul')
    if not 24 <= r.fps <= 30:
        r.flou.add('images par seconde hors de 24 à 30')
    prec, p = np.zeros((H, W), np.uint16), 256
    try:
        for _ in range(r.n):
            def prendre(n):
                nonlocal p
                if p + n > len(w):
                    raise Faux('fichier coupé')
                a = w[p:p + n]
                p += n
                return a
            debut = p
            n = prendre(1)[0]
            if n > 1024:
                raise Faux('n = %d > 1024' % n)
            if n and not r.son:
                raise Faux('du son sans le bit 0')
            son = prendre(n)
            L = prendre(1)[0]
            if not 11 <= L <= 5500:
                raise Faux('L = %d hors de 11 à 5500' % L)
            prec, compte = decoder_image(prec, prendre(L), r.flou)
            r.positions.append(debut)
            r.images.append(prec if garder else None)
            r.sons.append(np.array(son, np.uint16))
            r.comptes.append(compte)
            r.longueurs.append(n + L + 2)
    except Faux as ex:
        r.erreur = str(ex)
    return r


def cout(compte):
    """Borne basse du coût d'une image (§7.5 : 45 000 cycles fixes plus chaque entrée)."""
    return 45000 + sum(c * n for c, n in zip(COUTS, compte))


# ------------------------------------------------------------------------------------------------ le codeur
def b(y, x, n=1):
    """place8 (avec la longueur d'une suite) du bloc (rangée, colonne)."""
    return (n - 1) << 12 | (y * 80 + x)


def mb(y, x):
    return y * 40 + x


def vec(dy, dx):
    return (dy & 255) << 8 | dx & 255


class Image:
    def __init__(self, dy=0, dx=0):
        self.V = vec(dy, dx)
        self.s = [[] for _ in SECTIONS]

    def copie(self, y, x, dy, dx, n=1):
        self.s[0].append([b(y, x, n), vec(dy, dx)])

    def uni(self, y, x, c, n=1):
        self.s[1].append([b(y, x, n), c])

    def deg8(self, y, x, coins):
        self.s[2].append([b(y, x), *coins])

    def deg16(self, y, x, coins):
        self.s[3].append([mb(y, x), *coins])

    def niv4(self, y, x, c0, c1, lignes):
        self.s[4].append([b(y, x), c0, c1, *lignes])

    def q2(self, y, x, carres):
        self.s[5].append([b(y, x), *[v for t in carres for v in t]])

    def brut(self, y, x, pixels):
        self.s[6].append([b(y, x), *pixels])

    def d2(self, y, x, c0, c1, masques):
        self.s[7].append([mb(y, x), c0, c1, *masques])

    def dq2(self, y, x, carres):
        self.s[8].append([mb(y, x), *[v for t in carres for v in t]])

    def dbrut(self, y, x, pixels):
        self.s[9].append([mb(y, x), *pixels])

    def mots(self):
        out = [self.V]
        for entrees, t in zip(self.s, TAILLES):
            out.append(len(entrees))
            for e in entrees:
                assert len(e) == t
                out.extend(int(v) & 0xFFFF for v in e)
        return out


def mot_son(i):
    """Des mots de son tous différents."""
    return (i * 40503 + 7) & 0xFFFF


def decoupe_son(n, fps):
    """Mots de son de chaque image (comme IMV2, mkfilm.ecrire : retrait de 256 échantillons sous 30 images/s)."""
    out = []
    for k in range(n):
        a, z = (max(0, i * FS // fps // 2 * 2 - (RETRAIT if fps < 30 else 0)) for i in (k, k + 1))
        out.append((z - a) // 2)
    return out


def entete(n, fps, son):
    t = [0] * 256
    t[:10] = [*MARQUE, 1, W, H, fps, FS, n & 0xFFFF, n >> 16, 1 if son else 0]
    return t


def assembler(tete, enregistrements):
    """enregistrements : liste de (mots de son, mots de l'image) -> les octets du fichier, remplis au secteur."""
    m = list(tete)
    for son, image in enregistrements:
        m += [len(son), *son, len(image), *image]
    o = np.array(m, np.uint16).astype('>u2').tobytes()
    return o + bytes(-len(o) % 512)


def fabriquer(images, fps=30, son=True, longueurs_son=None):
    """images : liste d'Image ou de listes de mots. -> les octets."""
    nm = longueurs_son if longueurs_son is not None else (decoupe_son(len(images), fps) if son else [0] * len(images))
    enr, w = [], 0
    for im, k in zip(images, nm):
        enr.append(([mot_son(w + i) for i in range(k)], im.mots() if isinstance(im, Image) else im))
        w += k
    return assembler(entete(len(images), fps, son), enr)
