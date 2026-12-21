#!/usr/bin/env python3
"""bureau.py : maquette du bureau d'Irchystem, dessinée par le modèle EXACT de la carte graphique (IM-1/outils/gfx_model.py).

Tout passe par de vraies commandes de la carte (SET_TARGET, FILL_RECT, LINE, BLIT) : l'image est donc réalisable telle quelle, et le
script compte les mots envoyés et les pixels dessinés. Ce n'est PAS le code de l'OS : les calculs 3D sont faits ici en flottants.

Lancer :  PYTHONDONTWRITEBYTECODE=1 ../IM-1/.venv/bin/python maquettes/bureau.py      (depuis Irchystem)
Sortie :  maquettes/bureau_1280x720.png et maquettes/bureau_640x360.png (doublée, comme sur l'écran)
"""
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
IM1 = os.path.join(ICI, '..', '..', 'IM-1')
sys.path.insert(0, os.path.join(IM1, 'outils'))
import numpy as np                      # noqa: E402
import gfx_model as gm                  # noqa: E402


def rvb(r, v, b):
    return (r >> 3) << 11 | (v >> 2) << 5 | b >> 3


FOND, GRIS, CLAIR, SOMBRE = rvb(64, 160, 192), rvb(204, 204, 204), rvb(255, 255, 255), rvb(110, 110, 110)
NOIR, BLANC, BLEU, CLE = 0, 0xFFFF, rvb(40, 60, 220), 0xF81F


class Carte:
    """Envoie des commandes au modèle et tient le compte par fenêtre."""

    def __init__(self):
        self.mem = np.zeros(1 << 22, dtype=np.uint16)
        self.m = gm.Moteur(self.mem)
        self.libre = 0
        self.mots = self.lignes = self.px_ligne = 0
        self.police = gm.load_font(os.path.join(IM1, 'font_ref.hex'))
        self.atlas = {}

    def cmd(self, code, p, *a):
        w = [code << 8 | p] + [v & 0xFFFF for v in a]
        self.mots += len(w)
        self.m.execute(w)

    def surface(self, w, h):
        s = (self.libre, w, h)
        self.libre += (w * h + 1) & ~1
        assert self.libre <= 1 << 22, 'SDRAM de la carte graphique pleine'
        return s

    def cible(self, s, sel=0):
        self.cmd(0x01, sel, s[0] >> 16, s[0], s[1], s[2])

    def rect(self, x, y, w, h, c):
        self.cmd(0x03, 0, x, y, w, h, c)

    def ligne(self, x0, y0, x1, y1, c):
        x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
        self.lignes += 1
        self.px_ligne += max(abs(x1 - x0), abs(y1 - y0)) + 1
        self.cmd(0x04, 0, x0, y0, x1, y1, c)

    def copie(self, s, sx, sy, w, h, dx, dy, cle=0):
        self.cible(s, 2)
        self.cmd(0x05, cle, sx, sy, w, h, dx, dy)

    def texte(self, x, y, t, encre=NOIR, papier=None, gras=False):
        """Un BLIT par caractère, depuis une police déjà coloriée en SDRAM (16 x 16 glyphes de 8 x 16)."""
        k = (encre, papier)
        if k not in self.atlas:
            s = self.surface(128, 256)
            a = np.full((256, 128), CLE if papier is None else papier, dtype=np.uint16)
            for c in range(256):
                for l in range(16):
                    o = self.police[c * 16 + l]
                    for b in range(8):
                        if o >> (7 - b) & 1:
                            a[(c >> 4) * 16 + l, (c & 15) * 8 + b] = encre
            self.mem[s[0]:s[0] + 128 * 256] = a.reshape(-1)
            self.atlas[k] = s
        self.cible(self.atlas[k], 2)
        for i, ch in enumerate(t.encode('latin-1', 'replace')):
            for g in range(2 if gras and papier is None else 1):
                self.cmd(0x05, 1 if papier is None else 0, (ch & 15) * 8, (ch >> 4) * 16, 8, 16, x + 8 * i + g, y)


BARRE, BORD = 22, 5


def fenetre(g, w, h, titre, contenu):
    """Fenêtre complète dans SA surface : cadre, titre, bouton, puis le contenu dessiné par l'application."""
    W, H = (w + 2 * BORD + 1) & ~1, h + BARRE + BORD
    s = g.surface(W, H)
    ci = g.surface((w + 1) & ~1, h)
    g.cible(ci)
    avant = (g.mots, g.lignes, g.px_ligne)
    contenu(g, ci[1], h)
    cout = (g.mots - avant[0], g.lignes - avant[1], g.px_ligne - avant[2])
    g.cible(s)
    g.rect(0, 0, W, H, NOIR)
    g.rect(1, 1, W - 2, H - 2, GRIS)
    g.rect(1, 1, W - 2, 1, CLAIR)
    g.rect(1, 1, 1, H - 2, CLAIR)
    for x, y in ((1, 1), (W - 13, 1), (1, H - 13), (W - 13, H - 13)):      # coins de redimensionnement
        g.rect(x, y, 12, 1, NOIR), g.rect(x, y + 11, 12, 1, NOIR)
        g.rect(x, y, 1, 12, NOIR), g.rect(x + 11, y, 1, 12, NOIR)
    g.rect(4, 4, W - 8, BARRE - 5, GRIS)
    g.rect(8, 5, 14, 13, SOMBRE), g.rect(8, 5, 13, 12, CLAIR), g.rect(9, 6, 12, 11, GRIS)    # bouton du menu
    for i in range(4):
        g.rect(11 + i, 9 + i, 8 - 2 * i, 1, SOMBRE)
    g.texte((W - 8 * len(titre)) // 2, 3, titre, NOIR, None, gras=True)
    g.rect(BORD - 1, BARRE - 1, w + 2, h + 2, NOIR)
    g.copie(ci, 0, 0, ci[1], h, BORD, BARRE)
    return s, (ci[1] * h,) + cout


def terminal(lignes):
    def f(g, w, h):
        g.rect(0, 0, w, h, BLANC)
        g.rect(0, 0, 10, h, GRIS), g.rect(10, 0, 1, h, NOIR), g.rect(2, 4, 6, h - 40, SOMBRE)
        for i, l in enumerate(lignes[:h // 16]):
            g.texte(15, 2 + 16 * i, l[:(w - 16) // 8], NOIR, BLANC)
        n = min(len(lignes), h // 16) - 1
        g.rect(15 + 8 * len(lignes[n]), 2 + 16 * n, 8, 15, NOIR)
    return f


def horloge(g, w, h):
    g.rect(0, 0, w, h, BLANC)
    cx, cy, r = w / 2, h / 2, min(w, h) / 2 - 6
    for i in range(60):
        a = i * math.pi / 30
        k = 0.88 if i % 5 == 0 else 0.95
        g.ligne(cx + r * math.sin(a), cy - r * math.cos(a), cx + k * r * math.sin(a), cy - k * r * math.cos(a), BLEU)
    for a, l, e in ((math.radians(327), 0.72, 3), (math.radians(280), 0.45, 4)):
        for d in range(-e, e + 1):
            g.ligne(cx + d * math.cos(a), cy + d * math.sin(a), cx + l * r * math.sin(a), cy - l * r * math.cos(a), NOIR)


def projeter(x, y, z, w, h, tilt, dist, foc):
    """Caméra inclinée : x à droite, y vers le fond, z vers le haut."""
    c, s = math.cos(tilt), math.sin(tilt)
    prof = dist + y * c - z * s
    haut = y * s + z * c
    return w / 2 + foc * x / prof, h / 2 - foc * haut / prof


def vague(nx, ny):
    def f(g, w, h):
        g.rect(0, 0, w, h, NOIR)
        p = []
        for j in range(ny + 1):
            for i in range(nx + 1):
                x, y = 2 * i / nx - 1, 2 * j / ny - 1
                d = math.hypot(x + 0.35, y - 0.25)
                e = math.hypot(x - 0.45, y + 0.45)
                z = 0.55 * math.exp(-9 * d * d) * math.cos(13 * d) + 0.30 * math.exp(-12 * e * e) * math.cos(16 * e)
                p.append(projeter(x, y, z, w, h, 0.75, 3.0, 1.12 * min(w, 1.2 * h)))
        for j in range(ny + 1):
            for i in range(nx + 1):
                a = p[j * (nx + 1) + i]
                if i < nx:
                    g.ligne(*a, *p[j * (nx + 1) + i + 1], BLANC)
                if j < ny:
                    g.ligne(*a, *p[(j + 1) * (nx + 1) + i], BLANC)
    return f


def lune(n):
    def f(g, w, h):
        g.rect(0, 0, w, h, NOIR)
        bas = 72 if h > 200 else 0
        hv = h - bas
        rng = np.random.default_rng(7)
        z = rng.random((n + 1, n + 1)) * 0.05
        for _ in range(n):
            i, j = rng.integers(1, n, 2)
            z[j, i] = 0.22 + 0.18 * rng.random()
        q = [[projeter(2.4 * i / n - 1.2, 1.9 * j / n - 1.0, z[j, i] - 0.62, w, hv, 0.24, 2.5, 0.92 * w) for i in range(n + 1)]
             for j in range(n + 1)]
        for j in range(n + 1):
            for i in range(n + 1):
                if i < n:
                    g.ligne(*q[j][i], *q[j][i + 1], BLANC)
                if j < n:
                    g.ligne(*q[j][i], *q[j + 1][i], BLANC)
        cx, cy, r = w / 2, (0.45 if bas else 0.36) * hv, 0.075 * w
        s = [(cx - r, cy), (cx, cy + r / 3), (cx + r, cy), (cx, cy - r / 3)]
        for i in range(4):
            g.ligne(*s[i], *s[(i + 1) % 4], BLANC)
            g.ligne(*s[i], cx, cy - r, BLANC)
            g.ligne(*s[i], cx, cy + r, BLANC)
            g.ligne(s[i][0], s[i][1], s[i][0], s[i][1] + 1.5 * r, BLANC)
        t = 'Un bouton de la souris pour commencer'
        if 8 * len(t) < w:
            g.texte(int(cx) - 4 * len(t), 46 if bas else 14, t, BLANC, NOIR)
        if bas:
            g.rect(0, hv, w, bas, GRIS), g.rect(0, hv, w, 1, CLAIR)
            g.texte(14, hv + 8, 'Carburant', NOIR, GRIS)
            g.rect(14, hv + 30, 160, 16, NOIR), g.rect(15, hv + 31, 118, 14, BLANC)
            g.texte(w // 2 - 30, hv + 8, 'Altitude  0412', NOIR, GRIS)
            g.texte(w // 2 - 30, hv + 30, 'Vitesse  -0018', NOIR, GRIS)
            g.texte(w - 110, hv + 8, 'Score  0', NOIR, GRIS)
    return f


def bureaux(places, W, H):
    """Mini-carte des bureaux virtuels : 2 x 2 bureaux, les fenêtres du premier en réduction."""
    def f(g, w, h):
        g.rect(0, 0, w, h, SOMBRE)
        g.rect(0, 0, w // 2, h // 2, GRIS)
        for x, y, ww, hh in places:
            a, b, c, d = x * w // (2 * W), y * h // (2 * H), max(ww * w // (2 * W), 3), max(hh * h // (2 * H), 3)
            g.rect(a, b, c, d, NOIR), g.rect(a + 1, b + 1, c - 2, d - 2, BLANC)
        g.rect(w // 2, 0, 1, h, NOIR), g.rect(0, h // 2, w, 1, NOIR)
    return f


CURSEUR = ['X           ', 'XX          ', 'X.X         ', 'X..X        ', 'X...X       ', 'X....X      ', 'X.....X     ',
           'X......X    ', 'X.......X   ', 'X........X  ', 'X.....XXXXX ', 'X..X..X     ', 'X.X X..X    ', 'XX  X..X    ',
           'X    X..X   ', '     X..X   ', '      XX    ']


def bureau(W, H, cfg):
    g = Carte()
    ecran = g.surface(W, H)
    curs = g.surface(12, len(CURSEUR))
    for j, l in enumerate(CURSEUR):
        for i, ch in enumerate(l):
            g.mem[curs[0] + 12 * j + i] = {'X': BLANC, '.': NOIR, ' ': CLE}[ch]
    g.cmd(0x06, 0, CLE)
    places = [(x, y, w, h) for x, y, w, h, *_ in cfg['fen']]
    fen, bilan = [], []
    for x, y, w, h, titre, contenu in cfg['fen']:
        s, cout = fenetre(g, w, h, titre, contenu or bureaux(places, W, H))
        fen.append((x, y, s))
        bilan.append((titre, w, h) + cout)
    g.cible(ecran)
    g.rect(0, 0, W, H, FOND)
    for x, y, s in fen:                                            # du fond vers l'avant
        g.copie(s, 0, 0, s[1], s[2], x, y)
    g.copie(curs, 0, 0, 12, len(CURSEUR), *cfg['souris'], cle=1)
    img = g.mem[:W * H].reshape(H, W)
    k = 1280 // W
    img = np.repeat(np.repeat(img, k, 0), k, 1).astype(np.uint32)
    r, v, b = img >> 11, img >> 5 & 63, img & 31
    rgb = np.stack([r << 3 | r >> 2, v << 2 | v >> 4, b << 3 | b >> 2], -1).astype(np.uint8)
    from PIL import Image
    nom = os.path.join(ICI, 'bureau_%dx%d.png' % (W, H))
    Image.fromarray(rgb).save(nom)
    print('%s : %.2f M mots de SDRAM graphique sur 4,19' % (os.path.basename(nom), g.libre / 1e6))
    for t, w, h, px, mots, nl, pl in bilan:
        print('  %-18s %4d x %-4d  contenu : %6d mots envoyes, %5d lignes, %6d px de ligne, %6d px a copier' % (t, w, h, mots, nl, pl, px))


LS = ['irchystem> ls', 'BUREAU.IMX    8412   CC.IMX      21944', 'HORLOGE.C     1630   HORLOGE.IMX   742',
      'LUNE.C        9021   LUNE.IMX     5210', 'VAGUE.C       3377   VAGUE.IMX    1904', 'NOTES.TXT      212',
      'irchystem> cc vague.c', 'vague.c : 118 lignes, 1904 mots, 0 erreur', 'irchystem> vague &', 'irchystem> ']

if __name__ == '__main__':
    bureau(1280, 720, {'souris': (1010, 60), 'fen': [
        (8, 6, 200, 118, 'Bureaux', None),
        (742, 150, 520, 520, 'Vague', vague(28, 22)),
        (30, 330, 700, 356, 'Lune', lune(18)),
        (16, 156, 170, 170, 'Horloge', horloge),
        (226, 12, 600, 340, 'Terminal', terminal(LS))]})
    bureau(640, 360, {'souris': (520, 24), 'fen': [
        (4, 4, 96, 54, 'Bureaux', None),
        (372, 78, 256, 250, 'Vague', vague(28, 22)),
        (10, 178, 350, 150, 'Lune', lune(18)),
        (6, 88, 84, 84, 'Horloge', horloge),
        (112, 6, 344, 168, 'Terminal', terminal(LS))]})
