"""lireimv3.py : le décodeur de référence d'IMV3, écrit d'après le seul rapport 39 §7. Il ne partage rien avec le convertisseur (mkimv3.py) :
ni tableau, ni formule, ni constante. numpy seulement ; lent mais simple.

    lire(chemin) -> générateur : d'abord l'en-tête (256 mots), puis pour chaque image (image 360 x 640 en RGB565, mots de son, dict)
    Un fichier faux lève Faux."""
import numpy as np

L, H = 640, 360


class Faux(Exception):
    pass


def _exige(cond, quoi):
    if not cond:
        raise Faux(quoi)


def _moy(a, b):
    return (a & b) + (((a ^ b) & 0xF7DE) >> 1)


def _huit(c):
    """RGB565 -> les trois composantes sur 8 bits, par recopie des bits de tête."""
    r, v, b = c >> 11 & 31, c >> 5 & 63, c & 31
    return [r << 3 | r >> 2, v << 2 | v >> 4, b << 3 | b >> 2]


def _degrade(coins, s):
    """§7 : le dégradé d'un carré de s x s pixels entre les couleurs de ses coins (haut gauche, haut droite, bas gauche, bas droite)."""
    hg, hd, bg, bd = (_huit(int(c)) for c in coins)
    j, i = np.mgrid[0:s, 0:s]
    out = np.zeros((s, s), np.int64)
    for k, decal in enumerate((11, 5, 0)):
        a = (2 * s * hg[k] + (hd[k] - hg[k]) * (2 * i + 1) + (bg[k] - hg[k]) * (2 * j + 1)) // (2 * s)
        z = (2 * s * bd[k] + (bg[k] - bd[k]) * (2 * s - 2 * i - 1) + (hd[k] - bd[k]) * (2 * s - 2 * j - 1)) // (2 * s)
        v = np.where(i + j < s, a, z)
        out |= (v >> (2 if k == 1 else 3)) << decal
    return out.astype(np.uint16)


def _masque(mots, larg):
    """Les bits de chaque mot, bit 15 d'abord, rangés en lignes de `larg` pixels."""
    bits = [int(m) >> (15 - b) & 1 for m in mots for b in range(16)]
    return np.array(bits, np.uint8).reshape(-1, larg)


def _deux_couleurs(g):
    """c0, c1, 4 masques de deux lignes de 8 pixels -> 8 x 8."""
    return np.where(_masque(g[2:6], 8), g[1], g[0]).astype(np.uint16)


def _quarts(g):
    """4 fois (c0, c1, masque de 4 x 4) : haut gauche, haut droite, bas gauche, bas droite -> 8 x 8."""
    bloc = np.zeros((8, 8), np.uint16)
    for q in range(4):
        c0, c1, m = g[3 * q:3 * q + 3]
        y, x = 4 * (q // 2), 4 * (q % 2)
        bloc[y:y + 4, x:x + 4] = np.where(_masque([m], 4), c1, c0)
    return bloc


def _quatre_niveaux(g):
    """c0, c1, puis un mot par ligne : 8 pixels de 2 bits, bits 15-14 à gauche."""
    c0, c1 = int(g[0]), int(g[1])
    milieu = _moy(c0, c1)
    pal = [c0, _moy(c0, milieu), _moy(milieu, c1), c1]
    return np.array([[pal[int(m) >> (14 - 2 * x) & 3] for x in range(8)] for m in g[2:10]], np.uint16)


TAILLES = (2, 2, 5, 5, 11, 13, 65, 7, 13, 65)
NOMS = ('copie', 'uni', 'degrade8', 'degrade16', 'niveaux', 'quarts', 'brut', 'demi2', 'demi8', 'demibrut')


def image_suivante(prec, mots):
    """prec : l'image d'avant (360 x 640) ; mots : les L mots de l'image -> (la nouvelle image, {section: nombre d'entrées})."""
    img = prec.copy()
    _exige(len(mots) >= 11, 'image trop courte')
    v = int(mots[0])
    dy, dx = ((v >> 8) ^ 128) - 128, ((v & 255) ^ 128) - 128
    if v:
        y0, y1 = max(0, -dy), min(H, H - dy)
        x0, x1 = max(0, -dx), min(L, L - dx)
        if y1 > y0 and x1 > x0:
            img[y0:y1, x0:x1] = prec[y0 + dy:y1 + dy, x0 + dx:x1 + dx]
    p = 1
    compte = {}

    def pose(y, x, bloc):
        h, l = min(bloc.shape[0], H - y), bloc.shape[1]                   # un pixel écrit deux fois : le dernier gagne
        img[y:y + h, x:x + l] = bloc[:h]

    for s, taille in enumerate(TAILLES):
        _exige(p < len(mots), 'section manquante')
        n = int(mots[p])
        p += 1
        _exige(p + n * taille <= len(mots), 'section trop longue')
        compte[NOMS[s]] = n
        for k in range(n):
            e = [int(a) for a in mots[p:p + taille]]
            p += taille
            place, g = e[0], e[1:]
            if s in (3, 7, 8, 9):                      # macrobloc de 16 x 16
                _exige(place < 40 * 23, 'macrobloc hors de l\'image')
                y, x = 16 * (place // 40), 16 * (place % 40)
                if s == 3:
                    pose(y, x, _degrade(g, 16))
                else:
                    d = _deux_couleurs(g) if s == 7 else _quarts(g) if s == 8 else np.array(g, np.uint16).reshape(8, 8)
                    pose(y, x, d.repeat(2, 0).repeat(2, 1))
                continue
            num, lon = place & 0x0FFF, (place >> 12) + 1 if s < 2 else 1
            _exige(s < 2 or place < 0x1000, 'place')
            _exige(num < 3600 and num % 80 + lon <= 80, 'bloc hors de l\'image')
            y, x = 8 * (num // 80), 8 * (num % 80)
            if s == 0:
                ey, ex = ((g[0] >> 8) ^ 128) - 128, ((g[0] & 255) ^ 128) - 128
                _exige(0 <= y + ey <= H - 8 and 0 <= x + ex <= L - 8 * lon, 'copie hors de l\'image')
                pose(y, x, prec[y + ey:y + ey + 8, x + ex:x + ex + 8 * lon].copy())
            elif s == 1:
                pose(y, x, np.full((8, 8 * lon), g[0], np.uint16))
            elif s == 2:
                pose(y, x, _degrade(g, 8))
            elif s == 4:
                pose(y, x, _quatre_niveaux(g))
            elif s == 5:
                pose(y, x, _quarts(g))
            else:
                pose(y, x, np.array(g, np.uint16).reshape(8, 8))
    _exige(p == len(mots), 'longueur de l\'image')
    return img, compte


def lire(chemin):
    d = open(chemin, 'rb').read()
    m = np.frombuffer(d[:len(d) & ~1], '>u2').astype(np.uint16)
    _exige(len(m) >= 256 and m[0] == 0x494D and m[1] == 0x5633 and m[2] == 1, 'pas un IMV3')
    _exige(m[3] == L and m[4] == H, 'dimensions')
    _exige(1 <= m[5] <= 30 and m[6] == 15750, 'cadence ou fréquence')      # les mots 10 à 255 et les autres bits du mot 9 : gardés pour plus tard
    _exige(m[7] or m[8], 'aucune image')
    yield m[:256]
    p = 256
    img = np.zeros((H, L), np.uint16)
    for _ in range(int(m[7]) | int(m[8]) << 16):
        _exige(p < len(m), 'fichier coupé')
        n = int(m[p])
        _exige(n <= 1024 and (n == 0 or m[9] & 1) and p + 2 + n <= len(m), 'son')
        son = m[p + 1:p + 1 + n]
        p += 1 + n
        lg = int(m[p])
        p += 1
        _exige(lg <= 5500 and p + lg <= len(m), 'longueur d\'image')
        img, compte = image_suivante(img, m[p:p + lg])
        p += lg
        yield img, son, dict(compte, mots=n + lg + 2)
    _exige(len(m) - 256 < p <= len(m), 'longueur du fichier')
