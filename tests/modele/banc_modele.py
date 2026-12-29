#!/usr/bin/env python3
"""banc_modele.py : banc INDÉPENDANT de MODELE.IRX, écrit d'après le contrat (rapports/14_modeleur_voir.md) seul. Il ne juge que l'écran et l'UART.

    python banc_modele.py [MODELE.IRX] [groupe ...]        groupes : modele fichiers rendu gestes molette liste erreurs terminal
Le groupe « modele » essaie le modèle de référence tout seul (sans émulateur). Les captures des échecs vont dans build/modele/sortie."""
import math
import os
import re
import sys
import traceback
from decimal import Decimal, ROUND_HALF_UP

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('IM1_CARTE', 'v2lv')
os.environ.setdefault('IM1_DIR', '/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2')
sys.dont_write_bytecode = True
sys.path.insert(0, R + '/tests/os')
import numpy as np                       # noqa: E402
from PIL import Image, ImageDraw         # noqa: E402
import banc as BA                        # noqa: E402
import gfx_model as GM                   # noqa: E402

SORTIE = BA.BUILD = R + '/build/modele/sortie'
PROG = R + '/build/modele/MODELE.IRX'
FOND, NOIR, VH = 0xE73C, 0, 444
ECHAP, ENTREE, ESPACE, ORIGINE, DROITE, GAUCHE, BAS, HAUT, MAJ = 0x29, 0x28, 0x2C, 0x4A, 0x4F, 0x50, 0x51, 0x52, 0xE1
POLICE = GM.load_font(BA.IM1 + '/font_ref.hex')
GLYPHES = {}
for c in list(range(32, 127)) + list(range(160, 256)):
    g = np.array([[POLICE[c * 16 + l] >> (7 - i) & 1 for i in range(8)] for l in range(16)], dtype=bool)
    GLYPHES.setdefault(g.tobytes(), chr(c))
faux, total = 0, 0


def ok(nom, c, info=''):
    global faux, total
    total += 1
    faux += not c
    print('%s %s%s' % ('OK   ' if c else 'ECHEC', nom, '' if c or not info else '  -> ' + str(info)), flush=True)
    return bool(c)


# ======================================================================== les objets
def obj(sommets, faces, avant=''):
    return avant + ''.join('v %g %g %g\n' % s for s in sommets) + ''.join('f %s\n' % ' '.join(str(i + 1) for i in f) for f in faces)


def cercle(k, r=900, etoile=False):
    return [(round(r * (0.6 if etoile and i % 2 else 1) * math.cos(2 * math.pi * i / k), 1),
             round(r * (0.6 if etoile and i % 2 else 1) * math.sin(2 * math.pi * i / k), 1), 0) for i in range(k)]


def prisme(poly, z0, z1):
    """Prisme fermé sur un polygone donné dans le sens direct (vu de +z)."""
    n = len(poly)
    s = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    f = [list(range(n, 2 * n)), list(range(n - 1, -1, -1))]
    return s, f + [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)]


CUBE = prisme([(-10, -10), (10, -10), (10, 10), (-10, 10)], -10, 10)
EL = prisme([(0, 0), (40, 0), (40, 10), (12, 10), (12, 30), (0, 30)], 0, 14)
CROIX = prisme([(10, 0), (20, 0), (20, 10), (30, 10), (30, 20), (20, 20), (20, 30), (10, 30), (10, 20), (0, 20), (0, 10), (10, 10)], 0, 8)
OUVERT = (CUBE[0], CUBE[1][1:])                       # cube sans sa face avant
CARRE = ([(-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0)], [[0, 1, 2, 3]])


def lire_obj(texte):
    """Le modèle de référence du §2 (fichiers valides seulement) : sommets arrondis au 1/10, faces en indices à partir de 0, couleur de chaque face."""
    s, f, coul, c = [], [], [], 'vert'
    for l in texte.split('\n'):
        m = l.split()
        if not m:
            continue
        if m[0] == 'v':
            s.append(tuple(float(Decimal(v).quantize(Decimal('0.1'), ROUND_HALF_UP)) for v in m[1:4]))
        elif m[0] == 'f':
            i = [int(v.split('/')[0]) for v in m[1:]]
            f.append([k - 1 if k > 0 else len(s) + k for k in i])
            coul.append(c)
        elif m[0] == 'usemtl':
            c = m[1].lower().split('.')[0]
            c = c if c in ('vert', 'gris', 'rouge', 'bleu', 'jaune', 'orange', 'peau') else 'gris'
    return s, f, coul


def aretes(faces):
    return sorted({tuple(sorted((f[i], f[(i + 1) % len(f)]))) for f in faces for i in range(len(f))})


def ferme(faces):
    d = [(f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f))]
    return len(set(d)) == len(d) and all((b, a) in set(d) for a, b in d)


# ======================================================================== la projection de référence (§3)
def etat(a=236, b=12, dx=0, dy=0, n=0):
    return dict(a=a, b=b, dx=dx, dy=dy, n=n)


def projeter(sommets, e):
    """(N, 3) : X, Y à l'écran (dans la zone utile) et z2, la profondeur vers nous."""
    s = np.array(sommets, float)
    s -= (s.min(0) + s.max(0)) / 2
    r = np.linalg.norm(s, axis=1).max()
    k = 200 * 2 ** (e['n'] / 4) / r
    a, b = e['a'] * math.pi / 128, e['b'] * math.pi / 128
    x, y, z = s.T
    x1, z1 = x * math.cos(a) + z * math.sin(a), z * math.cos(a) - x * math.sin(a)
    y2, z2 = y * math.cos(b) - z1 * math.sin(b), y * math.sin(b) + z1 * math.cos(b)
    return np.stack([320 + e['dx'] + x1 * k, 222 + e['dy'] - y2 * k, z2 * k], 1)


def normale_z(p, f):
    """Composante z (vers nous) de la normale unitaire de la face (Newell)."""
    q = p[f]
    n = sum(np.cross(q[i] * (1, -1, 1), q[(i + 1) % len(f)] * (1, -1, 1)) for i in range(len(f)))
    return n[2] / (np.linalg.norm(n) or 1)


def masque(p, segments=(), polygones=()):
    im = Image.new('1', (640, VH))
    d = ImageDraw.Draw(im)
    for f in polygones:
        d.polygon([(p[i][0], p[i][1]) for i in f], fill=1)
    for i, j in segments:
        d.line([(round(p[i][0]), round(p[i][1])), (round(p[j][0]), round(p[j][1]))], fill=1)
    return np.array(im, dtype=bool)


def dil(m, r=2):
    o = np.pad(m, r)
    res = np.zeros_like(o)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            res |= np.roll(np.roll(o, dy, 0), dx, 1)
    return res[r:-r, r:-r]


def boite(m):
    y, x = np.nonzero(m)
    return 'rien' if not len(x) else 'x %d..%d y %d..%d (%d px)' % (x.min(), x.max(), y.min(), y.max(), len(x))


def ecart(vu, ref):
    """(juste ?, détail) entre deux masques de la vue, à 2 pixels près ; les 3 pixels du bord de la vue ne comptent pas."""
    en_trop, manque = vu & ~dil(ref), ref & ~dil(vu)
    for m in (en_trop, manque):
        m[:3] = m[-3:] = m[:, :3] = m[:, -3:] = False
    n, k = int(en_trop.sum()), int(manque.sum())
    return n <= 3 and k <= 3, 'attendu %s ; vu %s ; %d px hors référence, %d px de référence absents' % (boite(ref), boite(vu), n, k)


def rvb(v):
    return np.array([(v >> 11) << 3, (v >> 5 & 63) << 2, (v & 31) << 3], float)


# ======================================================================== une session dans l'émulateur
class Session:
    def __init__(self, nom, fichiers, terminal=False):
        os.makedirs(SORTIE, exist_ok=True)
        chemins = {'MODELE.IRX': PROG, 'MODELE.BK2': PROG[:-3] + 'BK2', 'MODELE.BK3': PROG[:-3] + 'BK3', 'MODELE.BK4': PROG[:-3] + 'BK4'}
        for n, t in fichiers.items():
            chemins[n] = '%s/%s_%s' % (SORTIE, nom, n)
            open(chemins[n], 'wb').write(t.encode('latin-1'))
        if terminal:
            chemins['TERMINAL.IRX'] = R + '/build/carte_sd/TERMINAL.IRX'
            chemins['TERMINAL.BK2'] = R + '/build/carte_sd/TERMINAL.BK2'
        self.noms = sorted(n for n in fichiers if n.endswith('.OBJ'))
        self.nom, self.k, self.p = nom, int(terminal), (640, 360)
        self.b = BA.Banc(R + '/build/carte_sd/IRCHYS.IMX', chemins, ['TERMINAL.IRX' if terminal else 'MODELE.IRX'], nom)
        self.b.souris(0, 0, 0)
        self.b.demarrer()
        self.b.images(60)
        if not terminal:
            self.garer()

    # ---- pointeur et gestes (coordonnées de la zone utile) ----
    def aller(self, x, y, btn=0):
        x, y = min(max(x, 0), 1279), min(max(y, 0), 719)
        self.b.bouger(x - self.p[0], y - self.p[1], btn)
        self.p = (x, y)

    def vers(self, x, y, btn=0):
        self.aller(x + 45 + 24 * self.k, y + 62 + 24 * self.k, btn)

    def garer(self):
        self.aller(1200, 700)
        self.b.images(4)

    def clic(self, x, y, btn=1):
        self.vers(x, y)
        self.b.images(3)
        self.b.clic(btn)
        self.b.images(6)

    def glisser(self, btn, dx, dy, depart=(320, 222), maj=None):
        """maj : None ; 'appui' (tenue à l'appui puis lâchée) ; 'apres' (enfoncée après l'appui)."""
        self.vers(*depart)
        self.b.images(3)
        if maj == 'appui':
            self.b.cpu.touche(MAJ, True)
            self.b.images(3)
        self.b.bouton(btn)
        self.b.images(3)
        if maj:
            self.b.cpu.touche(MAJ, maj == 'apres')
            self.b.images(3)
        x, y = self.p
        self.aller(x + dx, y + dy, btn)
        self.b.images(4)
        self.b.bouton(0)
        if maj == 'apres':
            self.b.cpu.touche(MAJ, False)
        self.garer()

    def molette(self, dz):
        self.vers(320, 222)
        self.b.images(3)
        self.b.cpu.souris(0, 0, 0, dz)
        self.b.images(6)
        self.garer()

    def touche(self, hid, mods=()):
        self.b.touche(hid, mods)
        self.b.images(3)

    def car(self, c):
        self.b.taper(c)
        self.b.images(3)

    # ---- l'écran ----
    def zone(self):
        o = 24 * self.k
        return self.b.ecran565()[62 + o:542 + o, 45 + o:685 + o]

    def vue(self):
        return self.zone()[:VH]

    def attendre(self, cond, images=200, pas=5):
        for _ in range(images // pas):
            if cond():
                return True
            self.b.images(pas)
        return cond()

    def photo(self, nom):
        a = self.b.ecran()
        Image.fromarray(np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], -1).astype(np.uint8)).save('%s/%s_%s.png' % (SORTIE, self.nom, re.sub(r'\W+', '_', nom)))

    def juger(self, titre, c, info=''):
        if not c:
            self.photo(titre)
        return ok(titre, c, info)

    def titre_est(self, nom):
        t = 'Modele - ' + nom if nom else 'Modele'
        m = np.zeros((16, 8 * len(t) + 1), dtype=bool)
        for i, c in enumerate(t):
            g = np.array([[POLICE[ord(c) * 16 + l] >> (7 - j) & 1 for j in range(8)] for l in range(16)], dtype=bool)
            m[:, 8 * i:8 * i + 8] |= g
            m[:, 8 * i + 1:8 * i + 9] |= g
        o = 40 + 24 * self.k
        x = o + (650 - 8 * len(t)) // 2
        return bool(((self.b.ecran565()[o + 3:o + 19, x:x + m.shape[1]] == NOIR) == m).all())

    def bandeau(self):
        z = self.zone()
        for y in range(444, 465):
            for x in range(16):
                l = lire(z, x, y, (640 - x) // 8)
                if 'sommets' in l:
                    return l.strip()
        return ''

    def liste_affichee(self):
        return bool(chercher(self.zone(), 'Objets de /') or chercher(self.zone(), 'aucun .OBJ ici'))

    def cases(self):
        z = self.zone()
        return [lire(z, 8 + 208 * (i // 20), 32 + 20 * (i % 20), 24 if i < 40 else 27).strip() for i in range(60)]

    def choix(self):
        """Les noms dont le fond diffère de celui des autres (vidéo inverse)."""
        z, fonds = self.zone(), []
        for i, n in enumerate(self.cases()):
            if n:
                x, y = 8 + 208 * (i // 20), 32 + 20 * (i % 20)
                v, c = np.unique(z[y:y + 16, x:x + 8 * len(n)], return_counts=True)
                fonds.append((i, v[c.argmax()]))
        commun = [f for _, f in fonds]
        return [i for i, f in fonds if commun.count(f) * 2 < len(commun)]

    def liste(self):
        if not self.liste_affichee():
            self.car('o')
            self.attendre(self.liste_affichee, 60)
        return self.liste_affichee()

    def sans_garder(self):
        """« ... a changé. Enregistrer ? » (rapport 19 §6), si la question est posée : n."""
        if self.attendre(lambda: 'Enregistrer ?' in lire(self.zone(), 8, 446, 60), 30):
            self.car('n')
            self.b.images(6)

    def ouvrir(self, nom):
        """Par la liste ; rend True quand le titre nomme l'objet."""
        self.liste()
        i = self.noms.index(nom)
        self.clic(8 + 208 * (i // 20) + 30, 32 + 20 * (i % 20) + 8)
        self.sans_garder()
        self.garer()
        r = self.attendre(lambda: self.titre_est(nom), 250)
        self.b.images(10)
        return r

    # ---- comparaisons ----
    def fil(self, sommets, faces, e, attente=60):
        """Fil de fer : les pixels noirs de la vue contre les arêtes de référence dans l'état e."""
        ref = masque(projeter(sommets, e), aretes(faces))
        self.attendre(lambda: ecart(self.vue() == NOIR, ref)[0], attente)
        return ecart(self.vue() == NOIR, ref)

    def voir(self, titre, sommets, faces, e):
        r, d = self.fil(sommets, faces, e)
        return self.juger(titre, r, d)

    def face(self):
        """Depuis la vue de départ : a = 0, b = 0 (40 pixels à droite, 24 vers le haut)."""
        self.car('d')
        self.glisser(2, 40, -24)
        self.b.images(10)

    def immobile(self, titre):
        self.b.images(30)
        a, n = self.zone(), len(self.b.gfx.cmd_log)
        self.b.images(90)
        m = len(self.b.gfx.cmd_log) - n
        self.juger(titre, m == 0 and (a == self.zone()).all(), '%d mots envoyés à la carte graphique en 90 images sans rien faire' % m)


def lire(z, x, y, n):
    s = ''
    for k in range(n):
        c = z[y:y + 16, x + 8 * k:x + 8 * k + 8]
        if c.shape != (16, 8):
            break
        v, nb = np.unique(c, return_counts=True)
        if len(v) == 1:
            s += ' '
        elif len(v) == 2:
            m = c == v[nb.argmin()]
            s += GLYPHES.get(m.tobytes()) or GLYPHES.get((~m).tobytes()) or '?'
        else:
            s += '?'
    return s


def chercher(z, texte):
    """Positions de `texte` n'importe où dans la zone (police 8 x 16, une couleur d'encre)."""
    g = np.array([[POLICE[ord(texte[0]) * 16 + l] >> (7 - j) & 1 for j in range(8)] for l in range(16)], dtype=bool)
    v, n = np.unique(z, return_counts=True)
    res = []
    for c in v[np.argsort(-n)][:8]:
        w = np.lib.stride_tricks.sliding_window_view(z == c, (16, 8))
        cand = np.ones(w.shape[:2], dtype=bool)
        for l in range(16):
            cand &= (w[:, :, l, :] == g[l]).all(-1)
        res += [(x, y) for y, x in np.argwhere(cand) if lire(z, x, y, len(texte)) == texte]
    return res


def controle_bandeau(s, nom, texte, pct=100, titre=None):
    so, fa, _ = lire_obj(texte)
    att = (nom, len(so), len(aretes(fa)), len(fa), 'fermé' if ferme(fa) else 'ouvert')
    vu = s.bandeau()
    m = re.match(r'(\S+)\s+(\d+) sommets?\s+(\d+) arêtes?\s+(\d+) faces?\s+(fermé|ouvert)\s+(\d+) ?%', vu)
    g = m and (m[1], int(m[2]), int(m[3]), int(m[4]), m[5])
    pcts = pct if isinstance(pct, tuple) else (pct,)
    return s.juger(titre or 'bandeau de ' + nom, g == att and int(m[6]) in pcts, 'attendu %s %s %% ; vu « %s »' % (att, pct, vu))


# ======================================================================== les groupes
def g_modele():
    """Le modèle de référence seul."""
    s, f, c = lire_obj('v 0.05 -0.05 0.04\nv 1 2 3\nv 4 5 6\nusemtl BLEU.001\nf -3/1/2 -2//3 -1\n')
    ok('référence : arrondi, indices négatifs, a/t/n, usemtl', s[0] == (0.1, -0.1, 0.0) and f == [[0, 1, 2]] and c == ['bleu'], (s, f, c))
    for nom, o, att in (('cube', CUBE, (8, 12, 6)), ('prisme en L', EL, (12, 18, 8)), ('croix', CROIX, (24, 36, 14))):
        ok('référence : %s fermé %s' % (nom, att), (len(o[0]), len(aretes(o[1])), len(o[1])) == att and ferme(o[1]))
    ok('référence : cube sans une face = ouvert', not ferme(OUVERT[1]))
    p = projeter(CUBE[0], etat())
    vues = [i for i, q in enumerate(CUBE[1]) if normale_z(p, q) > 0]
    ok('référence : vue de départ du cube : 3 faces vues, dont l\'avant et le dessus', len(vues) == 3 and 0 in vues and 4 in vues, vues)
    p = projeter(CUBE[0], etat(0, 0))
    ok('référence : cube de face : coin à X = 320 + 200/√3', abs(p[:, 0].max() - 320 - 200 / math.sqrt(3)) < 1e-6 and abs(normale_z(p, CUBE[1][0]) - 1) < 1e-6)


def g_fichiers():
    """§2 : les variantes d'écriture, l'arrondi, les bornes qui passent."""
    lv = ''.join('v %g %g %g\n' % v for v in EL[0])
    n = len(EL[0])
    divers = ('# L\r\nmtllib x.mtl\r\no piece\r\ng a\r\ns off\r\n\r\n' + lv.replace(' ', ' \t ').replace('\n', ' 1.0\r\n')
              + 'vn 0 0 1\r\nvt 0 0\r\nusemtl Rouge.002\r\nl 1 2\r\n'
              + ''.join('f\t%s\r\n' % '\t'.join('%d/%d/1' % (i - n, 1) if k % 2 else '%d//1' % (i + 1) for i in q) for k, q in enumerate(EL[1])))
    arrondi = 'v -0.25 -0.15 0.04\nv 0.25 -0.149 -0.04\nv 0.15 0.249 0\nv -0.05 0.05 0.0499\nf 1 2 3 4\n'
    grand = 'v -999.9 -999.9 0\nv 999.94 -999.9 0\nv 999.9 999.9 0\nv -999.9 999.9 -999.9\nf 1 2 3 4\n'

    f = {'DIVERS.OBJ': divers, 'ARRONDI.OBJ': arrondi, 'GRAND.OBJ': grand,
         'S256.OBJ': obj([(i % 16, i // 16, 0) for i in range(256)], [[0, 15, 255, 240]]),
         'S512.OBJ': obj([(i % 16, i // 16, 0) for i in range(512)], [[0, 15, 511, 496], [16, 17, 300]]),
         'F512.OBJ': obj([(i % 17, i // 17, 0) for i in range(289)], [t for j in range(16) for i in range(16) for a in [i + 17 * j] for t in ([a, a + 1, a + 17], [a + 1, a + 18, a + 17])]),
         'C2048.OBJ': obj(cercle(64), [list(range(64))] * 32),
         'CC256.OBJ': obj(cercle(64, etoile=True) + cercle(10, 500, True), [list(range(64))] * 4 + [list(range(64, 74))]),
         'OUVERT.OBJ': obj(*OUVERT), 'CUBE.OBJ': obj(*CUBE), 'INVERSE.OBJ': obj(CUBE[0], [CUBE[1][0][::-1]] + CUBE[1][1:]),
         'TRIPLE.OBJ': obj(CUBE[0], CUBE[1] + CUBE[1][:1])}
    s = Session('fichiers', f)
    for nom in ('DIVERS.OBJ', 'CUBE.OBJ', 'OUVERT.OBJ', 'INVERSE.OBJ', 'TRIPLE.OBJ', 'ARRONDI.OBJ', 'GRAND.OBJ', 'S256.OBJ', 'S512.OBJ', 'F512.OBJ', 'C2048.OBJ', 'CC256.OBJ'):
        if not s.juger('%s s\'ouvre (titre « Modele - %s »)' % (nom, nom), s.ouvrir(nom), 'écran : bandeau « %s »' % s.bandeau()):
            continue
        controle_bandeau(s, nom, f[nom])
        if nom in ('DIVERS.OBJ', 'ARRONDI.OBJ', 'GRAND.OBJ', 'S256.OBJ', 'S512.OBJ', 'C2048.OBJ', 'CC256.OBJ'):
            so, fa, _ = lire_obj(f[nom])
            s.car('3')
            s.voir(nom + ' : sommets et arêtes à 2 px près', so, fa, etat())
            s.car('1')


def g_rendu():
    """§3 : les trois rendus, les couleurs."""
    teintes = ['', 'gris', 'rouge', 'bleu', 'jaune', 'orange', 'ROUGE', 'bleu.001', 'inconnu', 'peau']
    pal = ''.join('v %d %d 0\nv %d %d 0\nv %d %d 0\nv %d %d 0\n%sf -4 -3 -2 -1\n' % (x, y, x + 8, y, x + 8, y + 8, x, y + 8, 'usemtl %s\n' % t if t else '')
                  for i, t in enumerate(teintes) for x, y in [(10 * (i % 3), -10 * (i // 3))])
    deux = ('usemtl rouge\n' + obj([(-6, -6, 5), (6, -6, 5), (6, 6, 5), (-6, 6, 5)], [[0, 1, 2, 3]])
            + 'usemtl bleu\n' + ''.join('v %d %d -5\n' % q for q in ((-10, -10), (10, -10), (10, 10), (-10, 10))) + 'f -4 -3 -2 -1\n')
    f = {'CUBE.OBJ': obj(*CUBE), 'EL.OBJ': obj(*EL), 'CROIX.OBJ': obj(*CROIX), 'OUVERT.OBJ': obj(*OUVERT), 'CARRE.OBJ': obj(*CARRE),
         'PAL.OBJ': pal, 'DEUX.OBJ': deux}
    s = Session('rendu', f)

    def vues(so, fa, e):
        p = projeter(so, e)
        dirs = {(a, b) for q in fa for a, b in zip(q, q[1:] + q[:1])}
        ouvert = any((b, a) not in dirs for a, b in dirs)               # son intérieur se voit aussi (rapport 17 §12)
        return p, [q for q in fa if ouvert and abs(normale_z(p, q)) > 1e-6 or normale_z(p, q) > 1e-6]

    def silhouette(titre, so, fa, e):
        p, v = vues(so, fa, e)
        ref = masque(p, polygones=v)
        r, d = ecart(s.vue() != FOND, ref)
        s.juger(titre + ' : silhouette des faces vues', r, d)
        bords = masque(p, aretes(v))
        hors = (s.vue() == NOIR) & ~dil(bords)
        s.juger(titre + ' : arêtes noires seulement sur les faces vues', not hors.any() and (s.vue() == NOIR).any(), '%d px noirs ailleurs ; noirs vus : %s' % (hors.sum(), boite(s.vue() == NOIR)))

    def point(p, q):
        x, y = p[q].mean(0)[:2]
        return s.vue()[int(round(y)), int(round(x))]

    for nom, o in (('CUBE.OBJ', CUBE), ('EL.OBJ', EL), ('CROIX.OBJ', CROIX), ('OUVERT.OBJ', OUVERT)):
        if not s.juger('%s s\'ouvre' % nom, s.ouvrir(nom)):
            continue
        s.car('d')
        silhouette(nom + ' opaque, vue de départ', *o, etat())
        s.car('3')
        s.voir(nom + ' fil de fer, vue de départ : toutes les arêtes', *o, etat())
        s.juger(nom + ' fil de fer : aucune face', np.isin(s.vue(), (FOND, NOIR)).all(), 'couleurs %s' % [hex(v) for v in np.unique(s.vue())][:6])
        s.car('2')
        s.b.images(10)
        p = projeter(o[0], etat())
        r, d = ecart(s.vue() != FOND, masque(p, aretes(o[1]), o[1]))
        s.juger(nom + ' transparent : toutes les faces', r, d)
        manque = masque(p, aretes(o[1])) & ~dil(s.vue() == NOIR)
        s.juger(nom + ' transparent : toutes les arêtes en noir', not manque.any(), '%d px d\'arêtes absents' % manque.sum())
        s.car('1')
        if nom in ('EL.OBJ', 'CROIX.OBJ'):
            s.face()
            silhouette(nom + ' de face (concavité non remplie)', *o, etat(0, 0))
            s.car('d')
    if s.juger('CUBE.OBJ rouvert', s.ouvrir('CUBE.OBJ')):
        s.car('d')
        s.car('1')
        p, v = vues(*CUBE, etat())
        l = sorted((normale_z(p, q), float(rvb(point(p, q)).sum()), hex(point(p, q))) for q in v)
        s.juger('plus une face regarde vers nous, plus elle est claire', len(l) == 3 and all(a[1] < b[1] for a, b in zip(l, l[1:]) if b[0] - a[0] > 0.15), '(normale z, clarté, couleur) : %s' % l)
    for c, mods, mode in ((0x1E, (), 1), (0x20, (), 3), (0x1F, (), 2), (0x20, (MAJ,), 3), (0x1E, (MAJ,), 1), (0x1F, (MAJ,), 2)):
        s.car('1' if mode != 1 else '3')
        avant = s.vue()
        s.touche(c, mods)
        s.b.images(12)
        z = s.vue()
        centre = projeter(CUBE[0], etat())
        fa = point(centre, CUBE[1][0])
        vu = 3 if np.isin(z, (FOND, NOIR)).all() else 2 if (masque(centre, aretes(CUBE[1])) & ~dil(z == NOIR)).sum() == 0 else 1
        s.juger('touche %d %s Maj' % (mode, 'avec' if mods else 'sans'), vu == mode and (avant != z).any(), 'rendu vu : %d (pixel de la face avant %04X)' % (vu, fa))
    if s.juger('CARRE.OBJ s\'ouvre', s.ouvrir('CARRE.OBJ')):
        s.face()
        s.car('1')
        op = int(s.vue()[200, 300])
        s.car('2')
        s.b.images(10)
        tr = int(s.vue()[200, 300])
        att = (rvb(op) + rvb(FOND)) / 2
        s.juger('transparent : mélange à 50 % avec le fond', op != FOND and np.abs(rvb(tr) - att).max() <= 16, 'opaque %04X, attendu ≈ %s, vu %s' % (op, att.astype(int), rvb(tr).astype(int)))
        s.car('1')
        s.glisser(2, 256, 0)                       # 128 pas : le carré vu de dos
        s.b.images(10)
        z = int(s.vue()[200, 300])                 # objet ouvert : le dos se voit, plus sombre (rapport 17 §12)
        s.juger('opaque, carré vu de dos : montré, plus sombre', z != FOND and rvb(z).sum() < rvb(op).sum(), 'de face %04X, de dos %04X' % (op, z))
        s.car('2')
        s.b.images(10)
        s.juger('transparent, carré vu de dos : montré', (s.vue() != FOND).any())
        s.car('1')
    if s.juger('PAL.OBJ s\'ouvre', s.ouvrir('PAL.OBJ')):
        so, fa, _ = lire_obj(pal)
        s.face()
        s.car('1')
        s.b.images(10)
        p = projeter(so, etat(0, 0))
        v = [point(p, q) for q in fa]
        c = [rvb(x) for x in v]
        vu = 'couleurs vues : ' + ' '.join('%s=%04X' % (t or '(rien)', x) for t, x in zip(teintes, v))
        (r, g, b) = zip(*c)
        s.juger('usemtl : avant tout usemtl = vert', g[0] > r[0] and g[0] > b[0], vu)
        s.juger('usemtl : gris', max(c[1]) - min(c[1]) <= 24, vu)
        s.juger('usemtl : rouge et ROUGE', r[2] > 1.5 * g[2] and r[2] > 1.5 * b[2] and v[6] == v[2], vu)
        s.juger('usemtl : bleu et bleu.001', b[3] > r[3] and b[3] > g[3] and v[7] == v[3], vu)
        s.juger('usemtl : jaune', r[4] > 1.5 * b[4] and g[4] > 0.8 * r[4], vu)
        s.juger('usemtl : orange', r[5] > g[5] > b[5] and g[5] < 0.8 * r[5], vu)
        s.juger('usemtl : peau', r[9] > g[9] > b[9] > 0.6 * r[9] and max(c[9]) - min(c[9]) > 24, vu)
        s.juger('usemtl : nom inconnu = gris', v[8] == v[1], vu)
    if s.juger('DEUX.OBJ s\'ouvre', s.ouvrir('DEUX.OBJ')):
        s.face()
        c = rvb(s.vue()[222, 320])
        s.juger('peintre : la face proche (rouge, écrite d\'abord) cache la lointaine (bleue)', c[0] > c[2], 'vu %s' % c.astype(int))
    s.immobile('opaque : rien n\'est redessiné quand rien ne change')


def ouvre_el(nom, fichiers=None):
    s = Session(nom, dict({'EL.OBJ': obj(*EL)}, **(fichiers or {})))
    if not s.juger('%s : EL.OBJ s\'ouvre' % nom, s.ouvrir('EL.OBJ')):
        return None
    s.car('3')
    return s


def g_gestes():
    """§4."""
    s = ouvre_el('gestes')
    if not s:
        return

    def v(t, **e):
        s.voir(t, *EL, etat(**e))

    def d():
        s.car('d')
    v('vue de départ (a 236, b 12, 100 %)')
    s.immobile('fil de fer : rien n\'est redessiné quand rien ne change')
    s.glisser(2, 30, 0)
    v('droit vers la droite, 30 px : a + 15', a=251)
    s.glisser(2, -10, 40)
    v('droit, -10 et +40 px : a - 5, b + 20', a=246, b=32)
    s.glisser(2, 0, 200)
    v('b borné à 64', a=246, b=64)
    s.glisser(2, 0, -20)
    v('après la borne haute, -20 px : b = 54', a=246, b=54)
    s.glisser(2, 0, -200)
    s.glisser(2, 0, -200, depart=(320, 400))
    v('b borné à -64', a=246, b=-64)
    d()
    v('D : vue de départ')
    s.glisser(4, 70, -45)
    v('bouton du milieu : déplace au pixel près', dx=70, dy=-45)
    s.touche(ORIGINE)
    v('Origine : vue de départ')
    s.glisser(2, 60, 30, maj='appui')
    v('Maj + droit (Maj à l\'appui, lâchée ensuite) : déplace', dx=60, dy=30)
    s.b.taper('D')
    s.b.images(4)
    v('D avec Maj : vue de départ')
    s.glisser(2, 40, 20, maj='apres')
    v('Maj enfoncée après l\'appui du droit : tourne', a=0, b=22)
    d()
    s.glisser(1, 80, 50)                       # rapport 15 : le gauche choisit ; il ne tourne ni ne déplace la vue
    s.clic(5, 5)                               # dans le vide : plus de sélection
    s.garer()
    for i in range(3):
        s.touche(ECHAP)
    v('glisser et clic gauches : la vue ne bouge pas')
    for hid, t, e in ((DROITE, '→ : a + 8', dict(a=244)), (BAS, '↓ : b + 8', dict(a=244, b=20)), (GAUCHE, '← : a - 8', dict(b=20)), (HAUT, '↑ : b - 8', {})):
        s.touche(hid)
        v('flèche ' + t, **e)
    for i in range(8):
        s.touche(BAS)
    v('flèche ↓ : b borné à 64', b=64)
    for i in range(18):
        s.touche(HAUT)
    v('flèche ↑ : b borné à -64', b=-64)
    d()
    for c, t, n in (('+', '+', 1), ('=', '=', 2), ('-', '-', 1), ('-', '-', 0), ('-', '-', -1)):
        s.car(c)
        v('touche %s : niveau de zoom %d' % (t, n), n=n)
    d()
    s.glisser(4, 100, 60)
    s.car('+')
    v('zoom avec déplacement : dx, dy suivent (× 2^1/4)', dx=119, dy=71, n=1)
    for i in range(3):
        s.car('+')
    v('niveau 4 : dx, dy doublés', dx=200, dy=120, n=4)
    for i in range(4):
        s.car('-')
    v('retour au niveau 0 : dx, dy retrouvés', dx=100, dy=60)
    d()
    for i in range(10):
        s.car('+')
    v('zoom borné à 400 % (n = 8)', n=8)
    controle_bandeau(s, 'EL.OBJ', obj(*EL), 400, 'bandeau : 400 %')
    s.car('-')
    v('après la borne haute, - : n = 7', n=7)
    for i in range(18):
        s.car('-')
    v('zoom borné à 25 % (n = -8)', n=-8)
    controle_bandeau(s, 'EL.OBJ', obj(*EL), 25, 'bandeau : 25 %')
    s.car('+')
    v('après la borne basse, + : n = -7', n=-7)
    controle_bandeau(s, 'EL.OBJ', obj(*EL), (29, 30), 'bandeau : 30 % (29,7)')
    d()
    v('D rend aussi le zoom de départ')
    # bornes de dx et dy : on pousse au-delà de 900 (le pointeur s'arrête aux bords de l'écran : deux glissers) puis on revient de 650
    for i in range(2):
        s.glisser(4, 1000, 0, depart=(5, 222))
    s.glisser(4, -650, 0, depart=(630, 222))
    v('dx borné à 900 (puis -650 : dx = 250)', dx=250)
    d()
    for i in range(2):
        s.glisser(4, -640, 0, depart=(639, 222))
    s.glisser(4, 650, 0, depart=(10, 222))
    v('dx borné à -900 (puis +650 : dx = -250)', dx=-250)
    d()
    for i in range(2):
        s.glisser(4, 0, 640, depart=(320, 2))
    s.glisser(4, 0, -400, depart=(320, 440))
    s.glisser(4, 0, -300, depart=(320, 440))
    v('dy borné à 900 (puis -700 : dy = 200)', dy=200)
    d()

    # rotation seule
    def quel_a():
        z = s.vue() == NOIR
        notes = [(int((masque(projeter(EL[0], etat(a)), aretes(EL[1])) & ~dil(z)).sum()), a) for a in range(256)]
        return min(notes)[1]
    s.touche(ESPACE)
    s.b.images(10)
    a1 = quel_a()
    s.b.images(15)
    a2 = quel_a()
    s.juger('Espace : rotation seule, a augmente', 0 < (a2 - a1) % 256 < 128, 'a = %d puis %d' % (a1, a2))
    vu = s.bandeau()
    s.b.images(90)
    vu = s.bandeau()
    s.juger('pendant la rotation, les images par seconde s\'ajoutent au bandeau', bool(re.search(r'100 ?%\s*\S*\d', vu)), 'vu « %s »' % vu)
    s.touche(ESPACE)
    s.b.images(10)
    avant = s.vue()
    s.b.images(20)
    s.juger('Espace arrête la rotation', (avant == s.vue()).all())
    s.voir('après la rotation, b, dx, dy, zoom inchangés', *EL, etat(quel_a()))
    s.immobile('rotation arrêtée : rien n\'est redessiné')
    for t, geste in (('glisser droit', lambda: s.glisser(2, 10, 0)), ('flèche', lambda: s.touche(DROITE))):
        d()
        s.touche(ESPACE)
        s.b.images(8)
        geste()
        s.b.images(10)
        avant = s.vue()
        s.b.images(20)
        s.juger('%s arrête la rotation' % t, (avant == s.vue()).all())


def g_molette():
    s = ouvre_el('molette')
    if not s:
        return
    if 'dz' not in s.b.cpu.souris.__code__.co_varnames:
        print('NON ESSAYÉ : molette (l\'émulateur ne sait pas la faire tourner)')
        return
    for dz, t, n in ((1, 'un cran vers l\'avant', 1), (1, 'un autre', 2), (-3, 'trois crans vers soi', -1), (20, 'vingt crans : borne 8', 8), (-30, 'borne -8', -8)):
        s.molette(dz)
        s.voir('molette, %s : n = %d' % (t, n), *EL, etat(n=n))
    s.car('d')
    s.glisser(4, 100, 60)
    s.molette(4)
    s.voir('molette : dx, dy suivent le zoom', *EL, etat(dx=200, dy=120, n=4))
    s.immobile('après la molette : rien n\'est redessiné')


def g_liste():
    """§5. Les clics restent dans la partie commune aux deux lectures de « zone de 208 x 20 » (à partir du nom, ou case entourant le nom)."""
    autres = ['ZED.OBJ', 'M.OBJ', 'A2.OBJ', 'A10.OBJ', 'B.OBJ', 'AB.OBJ'] + ['N%02d.OBJ' % i for i in range(30, 10, -1)]
    f = {n: obj(*CUBE) for n in autres}
    f.update({'EL.OBJ': obj(*EL), 'NOTES.TXT': 'x\n', 'OBJ.TXT': 'x\n'})
    s = Session('liste', f)
    att = s.noms + [''] * (60 - len(s.noms))
    s.juger('lancé sans nom : la liste, titre « Modele »', s.liste_affichee() and s.titre_est(None))
    s.juger('en-tête « Objets de / » en haut', any(y < 30 for x, y in chercher(s.zone(), 'Objets de /')))
    vu = s.cases()
    s.juger('noms par ordre alphabétique, 3 colonnes de 20, aux positions du contrat, sans les autres fichiers', vu == att,
            'écarts (i, attendu, vu) : %s' % [(i, a, b) for i, (a, b) in enumerate(zip(att, vu)) if a != b][:6])
    c = s.choix()
    s.juger('un seul nom en vidéo inverse', len(c) == 1, c)
    s.immobile('liste : rien n\'est redessiné')
    i = c[0] if len(c) == 1 else 0
    for hid, t, dlt in ((BAS, '↓', 1), (BAS, '↓', 1), (HAUT, '↑', -1), (DROITE, '→', 20), (GAUCHE, '←', -20)):
        s.touche(hid)
        s.b.images(6)
        i += dlt
        s.juger('flèche %s : choix %d' % (t, i), s.choix() == [i], 'choix vu %s' % s.choix())
    cible = (s.choix() or [0])[0]
    s.touche(ENTREE)
    s.juger('Entrée ouvre le choix (%s)' % s.noms[cible], s.attendre(lambda: s.titre_est(s.noms[cible])))
    for k, (ix, iy, i) in enumerate(((1, 1, 3), (190, 16, 22))):
        s.liste()
        s.clic(8 + 208 * (i // 20) + ix, 32 + 20 * (i % 20) + iy)
        s.garer()
        s.juger('clic à (+%d, +%d) du nom %d : ouvre %s' % (ix, iy, i, s.noms[i]), s.attendre(lambda: s.titre_est(s.noms[i])))
    nom = s.noms[22]
    s.juger('%s rouvert' % nom, s.ouvrir(nom))
    s.car('3')
    s.car('+')
    s.glisser(2, 20, 0)
    s.b.images(20)
    avant = s.zone()
    for t, ouvre, ferme_ in (('O puis Échap', 'o', ECHAP), ('O (Maj) puis O', 'O', 'o')):
        s.b.taper(ouvre)
        s.b.images(12)
        s.juger('touche %s : la liste' % ouvre, s.liste_affichee())
        s.touche(ferme_) if isinstance(ferme_, int) else s.car(ferme_)
        s.b.images(20)
        s.juger('%s : retour à l\'objet, vue inchangée' % t, not s.liste_affichee() and s.titre_est(nom) and (s.zone() == avant).all())

    s = Session('vide', {'NOTES.TXT': 'x\n'})
    s.juger('aucun .OBJ : « aucun .OBJ ici »', bool(chercher(s.zone(), 'aucun .OBJ ici')))
    s.touche(ECHAP)
    s.juger('aucun .OBJ : Échap ne quitte pas la liste', bool(chercher(s.zone(), 'aucun .OBJ ici')))

    noms = ['F%02d.OBJ' % i for i in range(65)]
    s = Session('plein', {n: obj(*CUBE) for n in reversed(noms)})
    vu = s.cases()
    s.juger('65 fichiers : 60 noms, les premiers dans l\'ordre alphabétique', vu == noms[:60], 'vu %s ... %s (%d noms)' % (vu[:3], vu[-3:], sum(map(bool, vu))))
    s.juger('65 fichiers : rien hors des trois colonnes', not any(chercher(s.zone(), n) for n in noms[60:]))
    s.clic(8 + 416 + 30, 32 + 380 + 8)
    s.garer()
    s.juger('clic sur le 60e nom', bool(vu[59]) and s.attendre(lambda: s.titre_est(vu[59])), vu[59])


def g_erreurs():
    """§2 : chaque message, aux bornes exactes."""
    tri = 'v 0 0 0\nv 1 0 0\nv 0 1 0\n'
    pts = lambda n: ''.join('v %d %d 0\n' % (i % 20, i // 20) for i in range(n))
    face = lambda k, a=1: 'f %s\n' % ' '.join(str(a + i) for i in range(k))

    def etoile(k):
        return ''.join('v %.1f %.1f 0\n' % ((900 if i % 2 == 0 else 500) * math.cos(2 * math.pi * i / k), (900 if i % 2 == 0 else 500) * math.sin(2 * math.pi * i / k)) for i in range(k))
    conc = etoile(64) + etoile(11) + face(64) * 4 + face(11, 65)
    cas = [('S513', pts(513) + face(3), 513, 'trop de sommets'),
           ('F513', tri + face(3) * 513, 516, 'trop de faces'),
           ('C2049', obj(cercle(64), []) + face(64) * 31 + face(62) + face(3), 97, 'trop de coins'),
           ('COINS65', pts(65) + face(65), 66, 'une face a de 3 à 64 coins'),
           ('COINS2', tri + 'f 1 2\n', 4, 'une face a de 3 à 64 coins'),
           ('CONC257', conc, 80, 'trop de faces concaves'),
           ('X1000', tri + 'v 1000 0 0\n' + face(3), 4, 'au-delà de 999,9 mm'),
           ('YARR', 'v 0 999.95 0\n' + tri + face(3), 1, 'au-delà de 999,9 mm'),
           ('ZNEG', tri + 'v 0 0 -1000\n' + face(3), 4, 'au-delà de 999,9 mm'),
           ('IDX4', tri + 'f 1 2 4\n', 4, 'sommet inconnu'),
           ('IDX0', tri + 'f 0 1 2\n', 4, 'sommet inconnu'),
           ('IDXNEG', tri + 'f -4 -2 -1\n', 4, 'sommet inconnu'),
           ('LETTRE', 'v 0 0 0\nv 1 abc 0\n' + tri + face(3), 2, 'nombre attendu'),
           ('EXPOSANT', '# x\r\nv 1e-5 0 0\r\n' + tri + face(3), 2, 'nombre attendu'),
           ('SANSZ', tri + 'v 1 2\n' + face(3), 4, 'nombre attendu'),
           ('POINTS', tri, None, 'aucune face'),
           ('VIDE', '', None, 'aucune face')]
    f = {n + '.OBJ': t for n, t, _, _ in cas}
    f['BON.OBJ'] = obj(*CUBE)
    s = Session('erreurs', f)
    for n, _, ligne, msg in cas:
        nom = n + '.OBJ'
        att = '%s ligne %d : %s' % (nom, ligne, msg) if ligne else '%s : %s' % (nom, msg)
        s.ouvrir('BON.OBJ')                                   # un objet ouvert avant : le refus doit le fermer
        s.liste()
        i = s.noms.index(nom)
        s.clic(8 + 208 * (i // 20) + 30, 32 + 20 * (i % 20) + 8)
        s.garer()
        r = s.attendre(lambda: bool(chercher(s.zone(), att)), 150, 15)
        vu = ''
        if not r:
            z = s.zone()
            for x, y in chercher(z, nom[:-4] + '.OBJ '):
                vu += ' « %s »' % lire(z, x, y, (640 - x) // 8).strip()
        s.juger('« %s »' % att, r, 'vu :%s ; titre « Modele » : %s' % (vu or ' aucun message', s.titre_est(None)))
        liste = s.liste_affichee()
        s.touche(ECHAP)
        s.b.images(8)
        s.juger('%s : après le refus, la liste, et plus aucun objet (Échap sans effet)' % nom, liste and s.liste_affichee() and s.titre_est(None),
                'liste %s, après Échap %s, titre Modele %s' % (liste, s.liste_affichee(), s.titre_est(None)))


def g_terminal():
    """§5 : « modele piece » dans le Terminal."""
    for ligne, nom, msg in (('modele el', 'EL.OBJ', None), ('modele CUBE.OBJ', 'CUBE.OBJ', None), ('modele absent', None, 'ABSENT.OBJ : introuvable')):
        s = Session('terminal', {'EL.OBJ': obj(*EL), 'CUBE.OBJ': obj(*CUBE)}, terminal=True)
        s.b.taper(ligne + '\n')
        if nom:
            r = s.attendre(lambda: s.titre_est(nom), 400)
            s.juger('Terminal « %s » : ouvre %s' % (ligne, nom), r, 'UART : %r' % s.b.uart()[-200:])
            s.garer()
            s.b.images(20)
            if r:
                s.car('3')
                s.voir('Terminal « %s » : la bonne pièce' % ligne, *(EL if nom == 'EL.OBJ' else CUBE), etat())
        else:
            r = s.attendre(lambda: bool(chercher(s.zone(), msg)), 400, 20)
            s.juger('Terminal « %s » : « %s »' % (ligne, msg), r)
            s.juger('après introuvable : la liste', s.liste_affichee())


GROUPES = dict(modele=g_modele, fichiers=g_fichiers, rendu=g_rendu, gestes=g_gestes, molette=g_molette, liste=g_liste, erreurs=g_erreurs, terminal=g_terminal)

if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] not in GROUPES:
        PROG = os.path.abspath(args.pop(0))
    inconnus = [a for a in args if a not in GROUPES]
    if inconnus:
        sys.exit('groupes inconnus : %s ; groupes : %s' % (inconnus, ' '.join(GROUPES)))
    for g in args or list(GROUPES):
        print('---- ' + g, flush=True)
        if g != 'modele' and not os.path.isfile(PROG):
            ok('%s : %s existe' % (g, PROG), False)
            continue
        try:
            GROUPES[g]()
        except Exception as e:          # noqa: BLE001  (un groupe qui casse n'arrête pas les autres)
            traceback.print_exc()
            ok('groupe %s interrompu' % g, False, e)
    print('%d cas, ECHECS : %d' % (total, faux))
    sys.exit(1 if faux else 0)
