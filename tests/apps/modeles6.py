#!/usr/bin/env python3
"""modeles6.py : les écrans attendus des applications du rapport 06, refaits à part avec bureau.py / gfx_model (comme tests/os/ecran.py) :
Terminal (zone 600 x 340), Horloge (170 x 170), Bureaux (200 x 118), plus de quoi LIRE un Terminal à l'écran (OCR par la police 8 x 16).
Écrit d'après le contrat 06 seul ; ce qui n'y est pas fixé est une VARIANTE (voir variantes_horloge)."""
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
OS = os.path.join(ICI, '..', 'os')
sys.path.insert(0, OS)
import numpy as np      # noqa: E402
import ecran as E       # noqa: E402

B = E.B
gm = E.gm
BLANC, NOIR, BLEU, GRIS, SOMBRE = B.BLANC, B.NOIR, B.BLEU, B.GRIS, B.SOMBRE


def _zone(l, h, dessin):
    """Dessine dessin(g, w, h) dans une zone utile l x h (largeur de surface paire) : rend le tableau RGB565 h x largeur paire."""
    g = B.Carte()
    g.cmd(0x06, 0, E.CLE)
    ci = g.surface((l + 1) & ~1, h)
    g.cible(ci)
    dessin(g, ci[1], h)
    return np.array(g.mem[ci[0]:ci[0] + ci[1] * h].reshape(h, ci[1]))


# ---------------------------------------------------------------- Terminal (§3)
def zone_terminal(lignes, l=600, h=340):
    """La zone utile du Terminal avec ces lignes de texte (la dernière porte le curseur) : celle de bureau.terminal()."""
    return _zone(l, h, B.terminal(list(lignes)))


def nb_lignes(h=340):
    return h // 16


def nb_colonnes(l=600):
    return (l - 16) // 8


_POLICE = None


def police():
    global _POLICE
    if _POLICE is None:
        _POLICE = gm.load_font(os.path.join(B.IM1, 'font_ref.hex'))
    return _POLICE


def glyphes():
    """masque booléen 16 x 8 de chacun des 256 caractères."""
    p = police()
    g = np.zeros((256, 16, 8), dtype=bool)
    for c in range(256):
        for l in range(16):
            o = p[c * 16 + l]
            for b in range(8):
                g[c, l, b] = bool(o >> (7 - b) & 1)
    return g


_G = None


def ocr_terminal(zone, l=600, h=340):
    """Lit la zone utile d'un Terminal : rend (lignes de texte, (ligne, colonne) du curseur ou None, anomalies).
    Une cellule = 8 x 16 en (15 + 8 c, 2 + 16 r) ; encre NOIR sur BLANC ; le curseur est un pavé NOIR de 8 x 15 (la 16e ligne reste blanche)."""
    global _G
    if _G is None:
        _G = glyphes()
        _G.setflags(write=False)
    lignes, curseur, anom = [], None, []
    cols = nb_colonnes(l)
    for r in range(nb_lignes(h)):
        txt = ''
        y = 2 + 16 * r
        for c in range(cols):
            x = 15 + 8 * c
            cell = zone[y:y + 16, x:x + 8] == NOIR
            if cell[:15].all() and not cell[15].any():
                curseur = (r, c)
                txt += '\x00'
                continue
            if not cell.any():
                txt += ' '
                continue
            ok = np.flatnonzero((_G == cell).reshape(256, -1).all(1))
            if len(ok):
                txt += chr(int(ok[0]))
            else:
                txt += '?'
                anom.append((r, c))
        lignes.append(txt.replace('\x00', '').rstrip())
    return lignes, curseur, anom


# ---------------------------------------------------------------- Horloge (§4)
def zone_horloge(angle_min, angle_h, ticks=60, w=170, h=170):
    """Comme bureau.horloge() mais avec les angles (degrés, 0 = midi, sens horaire) de la grande et de la petite aiguille : minute (0,72 r, épaisseur 3),
    heure (0,45 r, épaisseur 4). ticks = 60 (comme bureau.py : 12 grands et 48 petits) ou 12 (seulement les grands)."""
    def dessin(g, ww, hh):
        g.rect(0, 0, ww, hh, BLANC)
        cx, cy, r = ww / 2, hh / 2, min(ww, hh) / 2 - 6
        for i in range(60):
            if ticks == 12 and i % 5:
                continue
            a = i * math.pi / 30
            k = 0.88 if i % 5 == 0 else 0.95
            g.ligne(cx + r * math.sin(a), cy - r * math.cos(a), cx + k * r * math.sin(a), cy - k * r * math.cos(a), BLEU)
        for deg, l, e in ((angle_min, 0.72, 3), (angle_h, 0.45, 4)):
            a = math.radians(deg)
            for d in range(-e, e + 1):
                g.ligne(cx + d * math.cos(a), cy + d * math.sin(a), cx + l * r * math.sin(a), cy - l * r * math.cos(a), NOIR)
    return _zone(w, h, dessin)


def angles_heure(h, m, s=0, continu_h=True, continu_m=False):
    """(angle minute, angle heure) en degrés ; deux conventions possibles pour l'heure (continue ou par crans) et pour la minute."""
    am = 6 * m + (s / 10 if continu_m else 0)
    ah = 30 * (h % 12) + ((m / 2 + s / 120) if continu_h else 0)
    return am, ah


def variantes_horloge(h, m, s=0):
    """Les zones d'Horloge que le contrat laisse possibles pour l'heure h:m:s hors trotteuse : [(étiquette, zone)]. Le contrat ne dit pas comment l'aiguille
    des heures avance (cran ou continu), ni si la grande aiguille bouge avec les secondes, ni s'il y a 12 ou 60 traits."""
    out, vus = [], set()
    for t in (60, 12):
        for ch in (True, False):
            for cm in (False, True):
                am, ah = angles_heure(h, m, s, ch, cm)
                if (t, round(am, 3), round(ah, 3)) in vus:
                    continue
                vus.add((t, round(am, 3), round(ah, 3)))
                out.append(('%d traits, heure %s, minute %s' % (t, 'continue' if ch else 'par crans', 'continue' if cm else 'par crans'), zone_horloge(am, ah, t)))
    return out


def horloge_v02(h, m):
    """Contrat 06 v0.2 §4 : 60 traits, grande aiguille 6° par minute (sans les secondes), petite 30° par heure + 0,5° par minute ; sans trotteuse."""
    return zone_horloge(6 * m, 30 * (h % 12) + m / 2, 60)


ROUGE = B.rvb(220, 30, 30)       # la couleur de la trotteuse (§4 v0.2)


def trotteuse_v02(zone, ref):
    """Compare `zone` à `ref` (cadran sans trotteuse) : les pixels différents doivent être TOUS de la couleur ROUGE (un trait de 1 px) ;
    rend (nb de pixels, angle, longueur, couleurs trouvées, nb de pixels différents non rouges)."""
    w = zone.shape[1]
    d = zone != ref[:, :w]
    ys, xs = np.nonzero(d)
    if not len(xs):
        return None
    cols = sorted(set(int(v) for v in zone[d]))
    autres = int((zone[d] != ROUGE).sum())
    cx, cy = 170 / 2, 170 / 2
    dist = np.hypot(xs - cx, ys - cy)
    k = int(np.argmax(dist))
    ang = (math.degrees(math.atan2(xs[k] - cx, -(ys[k] - cy))) + 360) % 360
    return int(len(xs)), ang, float(dist[k]), cols, autres


def est_rouge(img565):
    """Pixels « rouge » d'une zone RGB565 : R fort, V et B faibles (la couleur de la trotteuse n'est pas fixée par le contrat)."""
    i = img565.astype(np.uint32)
    r, v, b = (i >> 11) << 3, ((i >> 5) & 63) << 2, (i & 31) << 3
    return (r >= 160) & (v <= 110) & (b <= 110)


def trotteuse(zone, w=170, h=170):
    """Analyse de la trotteuse rouge d'une zone d'Horloge : (nb de pixels rouges, angle en degrés (0 = midi, horaire) de la droite centre -> pixel le plus éloigné,
    longueur) ou None s'il n'y en a pas."""
    rg = est_rouge(zone)
    ys, xs = np.nonzero(rg)
    if not len(xs):
        return None
    cx, cy = w / 2, h / 2
    d = np.hypot(xs - cx, ys - cy)
    k = int(np.argmax(d))
    ang = (math.degrees(math.atan2(xs[k] - cx, -(ys[k] - cy))) + 360) % 360
    return int(len(xs)), ang, float(d[k])


def horloge_hors_rouge(zone, variantes):
    """Compare `zone` (vue à l'écran) à chaque variante en ignorant les pixels rouges de la zone vue ; rend la liste des étiquettes qui collent."""
    rg = est_rouge(zone)
    bons = []
    for nom, z in variantes:
        zz = z[:, :zone.shape[1]]
        if ((zone == zz) | rg).all():
            bons.append(nom)
    return bons


# ---------------------------------------------------------------- Bureaux (§6)
def zone_bureaux(places_par_bureau, actif, l=200, h=118, W=1280, H=720):
    """La mini-carte : 2 x 2 carrés (bureau 0 en haut à gauche, 1 en haut à droite, 2 en bas à gauche, 3 en bas à droite : l'ORDRE n'est pas dans le contrat),
    le bureau affiché en GRIS, les autres en SOMBRE, les fenêtres de chaque bureau en rectangles blancs bordés de noir (x, y, largeur, hauteur du cadre à l'écran,
    du fond vers l'avant), deux traits noirs de séparation."""
    def dessin(g, w, hh):
        g.rect(0, 0, w, hh, SOMBRE)
        qx, qy = w // 2, hh // 2
        ox, oy = (actif % 2) * qx, (actif // 2) * qy
        g.rect(ox, oy, qx, qy, GRIS)
        for k, places in enumerate(places_par_bureau):
            kx, ky = (k % 2) * qx, (k // 2) * qy
            for x, y, ww, hh2 in places:
                a, b, c, d = x * w // (2 * W) + kx, y * hh // (2 * H) + ky, max(ww * w // (2 * W), 3), max(hh2 * hh // (2 * H), 3)
                g.rect(a, b, c, d, NOIR), g.rect(a + 1, b + 1, c - 2, d - 2, BLANC)
        g.rect(w // 2, 0, 1, hh, NOIR), g.rect(0, hh // 2, w, 1, NOIR)
    return _zone(l, h, dessin)


def rect_mini(w, l=200, h=118, W=1280, H=720):
    """(x, y, largeur, hauteur) du petit rectangle d'une fenêtre (dict de fenetres_api) DANS son carré de la mini-carte, comme zone_bureaux le dessine
    (le carré du bureau a pour origine (0, 0), (100, 0), (0, 59) ou (100, 59) selon le bureau)."""
    k = max(w['bur'], 0)
    kx, ky = (k % 2) * (l // 2), (k // 2) * (h // 2)
    return (w['x'] * l // (2 * W) + kx, w['y'] * h // (2 * H) + ky, max(w['w'] * l // (2 * W), 3), max(w['h'] * h // (2 * H), 3))
