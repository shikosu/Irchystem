#!/usr/bin/env python3
"""banc_voir.py : banc de VOIR.IRX et de v3d.py (rapport 25 §5). Il ne juge que les fichiers et l'écran : l'image attendue est refaite ici, avec
une projection et un tampon Z écrits à part.

    python banc_voir.py [groupe ...]       groupes : outil image gestes liste refus terminal memoire vitesse
Il faut build/voir/VOIR.IRX (apps/voir/faire.sh) et build/exemples/modele_3D/bl000201.glb. Les captures vont dans build/voir/sortie."""
import json
import math
import os
import struct
import subprocess
import sys
import traceback

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('IM1_CARTE', 'v2lv')
os.environ.setdefault('IM1_DIR', '/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2')
sys.dont_write_bytecode = True
sys.path.insert(0, R + '/tests/os')
import numpy as np                       # noqa: E402
from PIL import Image                    # noqa: E402
import banc as BA                        # noqa: E402
import gfx_model as GM                   # noqa: E402

SORTIE = BA.BUILD = R + '/build/voir/sortie'
PROG, GLB, SD = os.environ.get('VOIR', R + '/build/voir/VOIR.IRX'), R + '/build/exemples/modele_3D/bl000201.glb', R + '/build/carte_sd/'
L, H, VH, FOND = 640, 480, 444, 0xE73C
ECHAP, ENTREE, DEBUT, DROITE, GAUCHE, BAS, HAUT = 0x29, 0x28, 0x4A, 0x4F, 0x50, 0x51, 0x52
os.makedirs(SORTIE, exist_ok=True)
POLICE = GM.load_font(BA.IM1 + '/font_ref.hex')
GLYPHES = {}
for c in list(range(32, 127)) + list(range(160, 256)):
    g = np.array([[POLICE[c * 16 + l] >> (7 - i) & 1 for i in range(8)] for l in range(16)], dtype=bool)
    GLYPHES.setdefault(g.tobytes(), chr(c))
faux = total = 0


def ok(nom, c, info=''):
    global faux, total
    total += 1
    faux += not c
    print('%s %s%s' % ('OK   ' if c else 'ECHEC', nom, '' if c or info == '' else '  -> ' + str(info)), flush=True)
    return bool(c)


# ======================================================================== les fichiers
def v3d(source, nom, *options):
    r = subprocess.run([sys.executable, R + '/apps/voir/v3d.py', source, SORTIE + '/' + nom, *options], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def decode(nom):
    """un .V3D -> en-tête, S (n, 3, 3), Q (n, 3) les couleurs des coins ; vérifie tout ce que le format promet"""
    m = np.fromfile(nom if '/' in nom else SORTIE + '/' + nom, '>u2').astype(int)
    t, l = m[:16], m[16:]
    assert t[0] == 0x5633 and t[1] == 0x4401 and t[2] * 65536 + t[3] == len(l) and l.sum() % 65536 == t[14], 'en-tête'
    k = [x for x in t[6:14] if x]
    assert sum(k) == len(l) and max(k) <= 65535, 'morceaux'
    bouts, i, T, Q, cache = set(np.cumsum(k)), 0, [], [], {}
    while i < len(l):
        if l[i] >> 8 == 0x13:
            cache[l[i] & 255] = ([x - 65536 if x > 32767 else x for x in l[i + 1:i + 4]], l[i + 4])
            i += 5
        else:
            assert l[i] >> 8 == 0x14, 'commande %04X' % l[i]
            c = [cache[l[i] & 255], cache[l[i + 1] >> 8], cache[l[i + 1] & 255]]
            T.append([x[0] for x in c])
            Q.append([x[1] for x in c])
            i += 2
        bouts.discard(i)
    assert not bouts, 'un morceau finit au milieu d\'une commande'
    assert len(T) == t[4], 'nombre de triangles'
    return t, np.array(T), np.array(Q)


def quart(a): return round(16384 * math.sin(2 * math.pi * a / 256))


def attendu(nom, cap, site, zoom=100, dx=0, dy=0):
    """l'image de la zone utile (sans le bandeau), en RGB565, et le masque des pixels peints"""
    t, S, Q = decode(nom)
    c, s, d, u = quart(cap + 64), quart(cap), quart(site + 64), quart(site)
    r = lambda x: int(math.floor(x / 16384 + .5))
    M = np.array([[c, 0, -s], [r(u * s), d, r(u * c)], [r(d * s) >> 4, -u >> 4, r(d * c) >> 4]])
    P = (S @ M.T + 8192) >> 14
    ze = P[..., 2] + 14112
    foc = int(217 * zoom / 100 + .5)
    X, Y, Z = 320 + dx + foc * P[..., 0] / ze, 222 + dy - foc * P[..., 1] / ze, 13000 * 65536 // ze
    X, Y = np.floor(X * 16 + .5) / 16, np.floor(Y * 16 + .5) / 16       # la carte garde 1/16 de pixel (§11.1)
    I, B = np.full((VH, L), FOND), np.zeros((VH, L))
    comp = lambda q: np.stack([(q >> 11) * 255 / 31, (q >> 5 & 63) * 255 / 63, (q & 31) * 255 / 31], -1)
    for x, y, z, q in zip(X, Y, Z, Q):
        a = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        x0, x1, y0, y1 = max(0, int(x.min())), min(L - 1, int(x.max()) + 1), max(0, int(y.min())), min(VH - 1, int(y.max()) + 1)
        if abs(a) < 1e-9 or x1 < x0 or y1 < y0:
            continue
        b, g = np.mgrid[y0:y1 + 1, x0:x1 + 1] + .5          # la carte juge un pixel sur son centre (rapport 16 d'IM-1, §11.3)
        i = ((y[1] - y[2]) * (g - x[2]) + (x[2] - x[1]) * (b - y[2])) / a
        j = ((y[2] - y[0]) * (g - x[2]) + (x[0] - x[2]) * (b - y[2])) / a
        k = 1 - i - j
        zz, v = i * z[0] + j * z[1] + k * z[2], (slice(y0, y1 + 1), slice(x0, x1 + 1))
        m = (i >= 0) & (j >= 0) & (k >= 0) & (zz > B[v])
        B[v][m] = zz[m]
        if t[5] == 7:
            e = comp(q)
            e = np.round(i[..., None] * e[0] + j[..., None] * e[1] + k[..., None] * e[2]).astype(int).clip(0, 255)
            I[v][m] = (e[..., 0] >> 3 << 11 | e[..., 1] >> 2 << 5 | e[..., 2] >> 3)[m]
        else:
            I[v][m] = q[0]
    return I, B > 0


def ecart(I, A, seuil):
    """pixels qui ne ressemblent à aucun des 9 voisins de l'image attendue ; seuil : écart permis par composante de 0 à 31 (le vert compté pareil)"""
    dec = lambda q: np.stack([q >> 11, q >> 6 & 31, q & 31], -1).astype(int)
    a, b, m = dec(I), np.pad(dec(A), ((1, 1), (1, 1), (0, 0)), 'edge'), np.full(I.shape, 99)
    for i in range(3):
        for j in range(3):
            m = np.minimum(m, abs(a - b[i:i + VH, j:j + L]).max(-1))
    return int((m > seuil).sum())


# ======================================================================== l'émulateur
class Ecran:
    def __init__(self, nom, fichiers, demarre=('Voir=VOIR.IRX',), x0=45, y0=62):
        d = {'VOIR.IRX': PROG}
        for n, p in fichiers.items():
            if isinstance(p, bytes):
                q = SORTIE + '/_' + nom + '_' + n.replace('/', '_')
                open(q, 'wb').write(p)
                p = q
            d[n] = p
        self.b, self.nom, self.x0, self.y0, self.p = BA.Banc(SD + 'IRCHYS.IMX', d, list(demarre), nom), nom, x0, y0, [640, 360]
        self.b.demarrer()
        self.b.images(60)

    def zone(self):
        return np.asarray(self.b.ecran565())[self.y0:self.y0 + H, self.x0:self.x0 + L].astype(int)

    def vue(self):                                           # sans le pointeur
        return self.zone()[:VH]

    def ligne(self, y, x=8, n=78, z=None):
        z, s = self.zone() if z is None else z, ''
        for k in range(n):
            c = z[y:y + 16, x + 8 * k:x + 8 * k + 8]
            if c.shape != (16, 8):
                break
            v, nb = np.unique(c, return_counts=True)
            m = c == v[nb.argmin()]
            s += ' ' if len(v) == 1 else GLYPHES.get(m.tobytes()) or GLYPHES.get((~m).tobytes()) or '?' if len(v) == 2 else '?'
        return s.rstrip()

    def bandeau(self): return self.ligne(VH + 2)

    def noms(self):
        z = self.zone()
        r = []
        for i in range(60):
            s = self.ligne(32 + 20 * (i % 20), 8 + 208 * (i // 20), 13, z)
            if not s:
                break
            r.append(s)
        return r

    def choisi(self):
        z = self.zone()
        return [i for i in range(60) if z[31 + 20 * (i % 20), 3 + 208 * (i // 20)] not in (0xFFFF, FOND)]

    def tape(self, s, n=6): self.b.taper(s); self.b.images(n)

    def touche(self, *k):
        for h in k:
            self.b.touche(h)
            self.b.images(3)
        self.b.images(4)

    def va(self, x, y, bt=0):
        x += self.x0
        y += self.y0
        self.b.bouger(x - self.p[0], y - self.p[1], bt)
        self.p = [x, y]
        self.b.images(3)

    def clic(self, x, y): self.va(x, y); self.b.clic(); self.b.images(6)

    def attend(self, texte, n=300):
        for _ in range(n):
            if texte in self.bandeau() and not self.bandeau().startswith('Lecture de'):
                self.b.images(4)
                return True
            self.b.images(4)
        return False

    def capture(self, suite=''):
        e = np.asarray(self.b.ecran())
        Image.fromarray(np.stack([e >> 16 & 255, e >> 8 & 255, e & 255], -1).astype(np.uint8)).save('%s/%s%s.png' % (SORTIE, self.nom, suite))


def compare(e, titre, nom, cap, site, zoom=100, dx=0, dy=0, permis=.002):
    I, (A, m) = e.vue(), attendu(nom, cap, site, zoom, dx, dy)
    n, s = ecart(I, A, 2), max(1, int(m.sum()))
    if not ok('%s : %d pixels sur %d diffèrent' % (titre, n, s), n <= max(8, permis * s) and s > 500):
        e.capture('_' + titre.replace(' ', '_'))
        Image.fromarray(np.stack([A >> 8 & 248, A >> 3 & 252, A << 3 & 248], -1).astype(np.uint8)).save('%s/%s_attendu.png' % (SORTIE, e.nom))


CUBE = 'v -1 -1 -1\nv 1 -1 -1\nv 1 1 -1\nv -1 1 -1\nv -1 -1 1\nv 1 -1 1\nv 1 1 1\nv -1 1 1\nusemtl rouge\nf 5 6 7 8\nf 1 4 3 2\nusemtl bleu\nf 1 2 6 5\nf 4 8 7 3\nusemtl vert\nf 1 5 8 4\nf 2 3 7 6\n'


def ecris(nom, s): open(SORTIE + '/' + nom, 'w').write(s); return SORTIE + '/' + nom


def prepare():
    """les objets des autres groupes, faits une fois"""
    if not os.path.exists(SORTIE + '/_pret') or os.path.getmtime(SORTIE + '/_pret') < os.path.getmtime(R + '/apps/voir/v3d.py'):
        ecris('cube.obj', CUBE)
        for s, n, o in ((SORTIE + '/cube.obj', 'CUBE.V3D', ()), (SORTIE + '/cube.obj', 'CUBEL.V3D', ('--lisse',)), (GLB, 'PERSO.V3D', ('--sans', '_clean', '--triangles', '4000')),
                        (GLB, 'PERSOL.V3D', ('--sans', '_clean', '--triangles', '4000', '--lisse')), (GLB, 'ORIGINE.V3D', ('--sans', '_clean'))):
            r, t = v3d(s, n, *o)
            assert r == 0, t
        open(SORTIE + '/_pret', 'w').close()
    return {n: SORTIE + '/' + n for n in ('CUBE.V3D', 'CUBEL.V3D', 'PERSO.V3D', 'PERSOL.V3D', 'ORIGINE.V3D')}


# ======================================================================== les groupes
def aire(T): return np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2


def glb(nom, noeuds, scene, couleur, mode='OPAQUE'):
    """un .glb d'un seul triangle (0,0,0) (1,0,0) (0,1,0), avec les noeuds donnés"""
    b = struct.pack('<9f3H2x', 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 2)
    j = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=scene)], nodes=noeuds, meshes=[dict(primitives=[dict(attributes=dict(POSITION=0), indices=1, material=0)])],
             materials=[dict(name='m', alphaMode=mode, pbrMetallicRoughness=dict(baseColorFactor=couleur))], buffers=[dict(byteLength=len(b))],
             bufferViews=[dict(buffer=0, byteOffset=0, byteLength=36), dict(buffer=0, byteOffset=36, byteLength=6)],
             accessors=[dict(bufferView=0, componentType=5126, count=3, type='VEC3'), dict(bufferView=1, componentType=5123, count=3, type='SCALAR')])
    j = json.dumps(j).encode()
    j += b' ' * (-len(j) % 4)
    open(SORTIE + '/' + nom, 'wb').write(b'glTF' + struct.pack('<II', 2, 28 + len(j) + len(b)) + struct.pack('<I', len(j)) + b'JSON' + j + struct.pack('<I', len(b)) + b'BIN\0' + b)
    return SORTIE + '/' + nom


def g_outil():
    f = prepare()
    for n in f:
        try:
            decode(n)
            ok('format de ' + n, True)
        except (AssertionError, KeyError) as x:
            ok('format de ' + n, False, x)
    t, T, Q = decode('CUBE.V3D')
    k = 13000 / math.sqrt(3)
    ok('cube : 12 triangles, sommets à leur place', len(T) == 12 and set(abs(T).ravel()) == {round(k)} and abs(aire(T) / (24 * k * k) - 1) < .001)
    ok('cube : la face avant (z = +1) passe devant (z de la carte négatif)', (np.all(T[:, :, 2] < 0, 1)).sum() == 2)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]).astype(float)
    n = n / np.linalg.norm(n, axis=1)[:, None] * [1, 1, -1]
    base = {0: (123, 174, 245), 1: (123, 174, 245), 2: (235, 118, 118)}
    bon = True
    for i in range(12):
        a = int(abs(n[i]).argmax())
        c = {0: (154, 225, 164), 1: (123, 174, 245), 2: (235, 118, 118)}[a]
        l = .35 + .65 * abs(n[i] @ [.35, .5, .79])
        r, v, b = [x * l for x in c]
        q = Q[i][0]
        bon &= abs((q >> 11) * 8 - r) <= 8 and abs((q >> 5 & 63) * 4 - v) <= 4 and abs((q & 31) * 8 - b) <= 8
    ok('cube : couleur du matériau x lumière fixe', bon)
    el = 'v 0 0 0\nv 4 0 0\nv 4 1 0\nv 1 1 0\nv 1 3 0\nv 0 3 0\n'
    for nom, face in (('sens direct', 'f 1 2 3 4 5 6'), ('sens inverse', 'f 6 5 4 3 2 1'), ('indices négatifs', 'f -6/1/2 -5//1 -4 -3 -2 -1')):
        r, s = v3d(ecris('el.obj', el + face + '\n'), 'EL.V3D')
        T = decode('EL.V3D')[1] if r == 0 else np.zeros((1, 3, 3))
        ok('face creuse, %s : 4 triangles, bonne aire' % nom, len(T) == 4 and abs(aire(T) / (6 * (13000 / 2.5) ** 2) - 1) < .001, s)
    for plan, g in (('x', 'v 0 {0} {1}\n'), ('y', 'v {1} 0 {0}\n')):
        r, s = v3d(ecris('el.obj', ''.join(g.format(*l.split()[1:3]) for l in el.split('\n') if l) + 'f 1 2 3 4 5 6\n'), 'EL.V3D')
        T = decode('EL.V3D')[1] if r == 0 else np.zeros((1, 3, 3))
        ok('face creuse dans le plan %s = 0' % plan, len(T) == 4 and abs(aire(T) / (6 * (13000 / 2.5) ** 2) - 1) < .001, s)
    s2 = math.sqrt(.5)
    r, s = v3d(glb('n.glb', [dict(children=[1], translation=[5, 0, 0]), dict(mesh=0, rotation=[0, 0, s2, s2], scale=[2, 1, 1])], [0], [1, 1, 1, 1]), 'N.V3D')
    T = decode('N.V3D')[1][0] if r == 0 else np.zeros((3, 3))
    # tourné d'un quart autour de z : le côté de longueur 2 monte, celui de longueur 1 va vers x négatif
    a, b = T[1] - T[0], T[2] - T[0]
    ok('glb : place, rotation et échelle des noeuds', abs(a[0]) < 3 and a[1] > 0 and b[0] < 0 and abs(b[1]) < 3 and abs(a[1] / -b[0] - 2) < .01, (s, T))
    r, s = v3d(glb('c.glb', [dict(mesh=0)], [0], [.2140, .2140, 1, 1]), 'C.V3D')
    q = decode('C.V3D')[2][0][0] if r == 0 else 0
    l = .35 + .65 * .79
    ok('glb : couleur linéaire rendue en sRGB', abs((q >> 11) * 8 - 127.5 * l) <= 8 and abs((q & 31) * 8 - 255 * l) <= 8, hex(q))
    r, s = v3d(glb('v.glb', [dict(mesh=0)], [0], [1, 1, 1, .1], 'BLEND'), 'V.V3D')
    ok('glb : un voile presque invisible n\'est pas gardé', r != 0, s)
    for nom, src, sortie, opt in (('extension inconnue', ecris('a.stl', 'x'), 'A.V3D', ()), ('nom de sortie trop long', SORTIE + '/cube.obj', 'TROPLONGUE.V3D', ()),
                                  ('nom en minuscules', SORTIE + '/cube.obj', 'cube.V3D', ()), ('faux glb', ecris('a.glb', 'bonjour tout le monde'), 'A.V3D', ()),
                                  ('obj vide', ecris('a.obj', 'v 0 0 0\n'), 'A.V3D', ()), ('indice trop grand', ecris('b.obj', 'v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 4\n'), 'A.V3D', ()),
                                  ('nombre illisible', ecris('c.obj', 'v 0 0 z\n'), 'A.V3D', ()), ('--sans enlève tout', SORTIE + '/cube.obj', 'A.V3D', ('--sans', 'r', '--sans', 'b'))):
        r, s = v3d(src, sortie, *opt)
        ok('refus : ' + nom, r != 0 and 'Traceback' not in s and s.startswith('v3d : '), s)
    n = 124
    ecris('gros.obj', ''.join('v %d %d %g\n' % (i, j, math.sin(i * j)) for i in range(n) for j in range(n)) +
          ''.join('f %d %d %d %d\n' % (i * n + j + 1, i * n + n + j + 1, i * n + n + j + 2, i * n + j + 2) for i in range(n - 1) for j in range(n - 1)))
    r, s = v3d(SORTIE + '/gros.obj', 'GROS.V3D')
    ok('refus : plus de 30 000 triangles', r != 0 and 'trop pour la carte' in s, s)
    A = attendu('ORIGINE.V3D', 236, 8)[1]
    B = attendu('PERSO.V3D', 236, 8)[1]
    ok('réduction : %d triangles, silhouette commune %.1f %%' % (len(decode('PERSO.V3D')[1]), 100 * (A & B).sum() / (A | B).sum()),
       len(decode('PERSO.V3D')[1]) <= 4000 and (A & B).sum() / (A | B).sum() > .95)


def ouvre(e, i, nom):
    """choisit le i-ème nom de la liste"""
    for _ in range(i):
        e.touche(BAS)
    e.touche(ENTREE)
    return ok(nom + ' s\'ouvre', e.attend(nom), e.bandeau())


ORDRE = ['CUBE.V3D', 'CUBEL.V3D', 'ORIGINE.V3D', 'PERSO.V3D', 'PERSOL.V3D']


def g_image():
    f = prepare()
    for nom, vues in (('CUBE.V3D', 4), ('CUBEL.V3D', 4), ('PERSO.V3D', 16), ('PERSOL.V3D', 4), ('ORIGINE.V3D', 2)):
        e = Ecran('image_' + nom[:-4], f)
        e.va(600, 470)
        ouvre(e, ORDRE.index(nom), nom)
        cap, site = 236, 8
        for v in range(vues):
            compare(e, '%s cap %d site %d' % (nom, cap, site), nom, cap, site)
            e.touche(*[DROITE] * (256 // vues // 8), *([BAS] * 2 if v % 4 < 2 else [HAUT] * 2))
            cap, site = (cap + 256 // vues) % 256, site + (16 if v % 4 < 2 else -16)


def g_gestes():
    e = Ecran('gestes', prepare())
    ouvre(e, 3, 'PERSO.V3D')
    P = 'PERSO.V3D'

    def glisse(x, y, dx, dy, bt):
        e.va(x, y)
        e.b.bouton(bt)
        e.va(x + dx, y + dy, bt)
        e.b.bouton(0)
        e.b.images(6)
        e.va(600, 470)
    glisse(100, 100, 80, 20, 2)
    compare(e, 'bouton droit', P, 236 + 40, 18)
    glisse(100, 100, 60, -30, 4)
    compare(e, 'bouton du milieu', P, 276, 18, 100, 60, -30)
    glisse(100, 100, 50, 50, 1)
    compare(e, 'bouton gauche : rien', P, 276, 18, 100, 60, -30)
    e.tape('d')
    compare(e, 'D : vue de départ', P, 236, 8)
    e.b.cpu.souris(0, 0, 0)
    for z in (119, 141, 168, 200):
        e.tape('+')
    ok('+ quatre fois : 200 %', '200 %' in e.bandeau(), e.bandeau())
    compare(e, 'zoom 200', P, 236, 8, 200)
    glisse(100, 100, 0, 200, 4)
    compare(e, 'zoom 200 déplacé', P, 236, 8, 200, 0, 200)
    e.tape('-' * 4)
    compare(e, 'retour à 100 : le déplacement suit', P, 236, 8, 100, 0, 100)
    e.tape('+' * 15)
    ok('+ s\'arrête à 400 %', '400 %' in e.bandeau(), e.bandeau())
    compare(e, 'zoom 400', P, 236, 8, 400, 0, 400)
    for _ in range(3):
        glisse(20, 20, 550, 400, 4)
    ok('zoom 400, au bout du déplacement : l\'objet est dehors', attendu(P, 236, 8, 400, 800, 800)[1].sum() < 500 and (e.vue() != FOND).sum() < 500)
    glisse(560, 400, -400, -380, 4)
    compare(e, 'le déplacement s\'était arrêté à 800', P, 236, 8, 400, 400, 420)
    e.tape('d')
    e.tape('-' * 9)
    ok('- s\'arrête à 50 %', ' 50 %' in e.bandeau(), e.bandeau())
    compare(e, 'zoom 50', P, 236, 8, 50)
    e.touche(DEBUT)
    e.touche(*[BAS] * 12)
    compare(e, 'site arrêté à 64', P, 236, 64)
    e.touche(*[HAUT] * 20)
    compare(e, 'site arrêté à -64', P, 236, -64)
    e.tape('d')
    e.tape(' ', 90)
    a = e.vue()
    ok('Espace : tourne, avec les images/s', 'images/s' in e.bandeau(), e.bandeau())
    e.b.images(10)
    ok('Espace : l\'image change', (e.vue() != a).sum() > 1000)
    e.tape(' ', 10)
    a = e.vue()
    e.b.images(20)
    ok('Espace encore : arrêt', (e.vue() != a).sum() == 0 and 'images/s' not in e.bandeau(), e.bandeau())


def g_liste():
    f = prepare()
    c = open(f['CUBE.V3D'], 'rb').read()
    e = Ecran('liste', {**f, 'LISEZ.TXT': b'bonjour'})
    ok('sans nom : la liste, triée', e.noms() == ORDRE, e.noms())
    e.touche(BAS, BAS, HAUT)
    ok('flèches', e.choisi() == [1], e.choisi())
    e.touche(HAUT, HAUT, HAUT, DROITE, GAUCHE)
    ok('flèches aux bords : rien', e.choisi() == [0], e.choisi())
    e.touche(ECHAP)
    ok('Échap sans objet : la liste reste', e.noms() == ORDRE)
    e.clic(60, 30 + 20 * 3 + 5)
    ok('un clic ouvre', e.attend('PERSO.V3D'), e.bandeau())
    e.va(600, 470)
    e.touche(DROITE)
    e.tape('o')
    ok('O : la liste', e.noms() == ORDRE, e.noms())
    e.clic(60, 30 + 20 * 10)
    ok('clic hors des noms : rien', e.noms() == ORDRE)
    e.va(600, 470)
    e.touche(ECHAP)
    compare(e, 'Échap : l\'objet revient, même vue', 'PERSO.V3D', 244, 8)
    e.tape('O')
    e.touche(ENTREE)
    ok('un autre objet', e.attend('CUBE.V3D   12 triangles'), e.bandeau())
    compare(e, 'il a remplacé le premier', 'CUBE.V3D', 236, 8)
    noms = ['O%02d.V3D' % i for i in range(65)]
    e = Ecran('liste65', {n: c for n in reversed(noms)})
    ok('65 fichiers : les 60 premiers', e.noms() == noms[:60], e.noms())
    e.touche(DROITE, DROITE, BAS)
    ok('flèches de colonne', e.choisi() == [41], e.choisi())
    e.clic(420, 30 + 20 * 19 + 10)
    ok('clic sur le soixantième', e.attend('O59.V3D'), e.bandeau())
    e = Ecran('liste0', {})
    ok('aucun fichier : un message', 'aucun .V3D ni .OBJ ici' in e.bandeau(), e.bandeau())
    e.touche(ENTREE, BAS)
    ok('aucun fichier : Entrée ne fait rien', 'aucun .V3D ni .OBJ ici' in e.bandeau(), e.bandeau())


def g_refus():
    f = prepare()
    a = open(f['PERSO.V3D'], 'rb').read()
    m = lambda i, v: a[:2 * i] + struct.pack('>H', v) + a[2 * i + 2:]
    T = np.frombuffer(a, '>u2')
    cas = [('COURT', a[:-2], 'mauvaise longueur'), ('LONG', a + b'\0\0', 'mauvaise longueur'), ('IMPAIR', a + b'\0', 'mauvaise longueur'), ('SOMME', a[:9000] + bytes([a[9000] ^ 1]) + a[9001:], 'mauvaise somme'),
           ('TETE', a[:20], 'pas un .V3D'), ('VIDE', b'', 'pas un .V3D'), ('TEXTE', b'bonjour ' * 50, 'pas un .V3D'), ('VERSION', m(1, 0x4402), 'autre version'),
           ('MORCEAU', m(6, int(T[6]) + 1), 'mauvais en-t'), ('ETAT', m(5, 0x23), 'mauvais en-t'), ('ENORME', m(2, 60000), 'trop gros'), ('GROS', m(2, 5), 'trop gros')]
    cas.sort()
    e = Ecran('refus', {'A.V3D': f['CUBE.V3D'], **{n + '.V3D': d for n, d, _ in cas}})
    e.va(600, 470)
    ouvre(e, 0, 'A.V3D')
    for i, (n, _, texte) in enumerate(cas):
        e.tape('o')
        e.touche(*[BAS] * (i + 1), ENTREE)
        ok('%s : %s' % (n, texte), e.attend(texte, 60) and n in e.bandeau() and len(e.noms()) == len(cas) + 1, e.bandeau())
        if texte != 'mauvaise somme':
            e.touche(ECHAP)
            compare(e, n + ' : l\'objet d\'avant est resté', 'CUBE.V3D', 236, 8)
        else:
            e.touche(ECHAP)
            ok('mauvaise somme : plus d\'objet, la liste reste', len(e.noms()) == len(cas) + 1)
            e.touche(*[HAUT] * 15, ENTREE)
            ok('et on peut rouvrir', e.attend('A.V3D'), e.bandeau())


TERM = {'TERMINAL.IRX': SD + 'TERMINAL.IRX', 'TERMINAL.BK2': SD + 'TERMINAL.BK2', 'KILL.IRX': SD + 'BIN/KILL.IRX', 'MEM.IRX': SD + 'BIN/MEM.IRX', 'MKDIR.IRX': SD + 'BIN/MKDIR.IRX', 'MV.IRX': SD + 'BIN/MV.IRX'}


def terminal(nom, plus={}): return Ecran(nom, {**prepare(), **TERM, **plus}, ['Terminal=TERMINAL.IRX'], 69, 86)


def au_terminal(e):
    e.b.bouger(-1400, -800)
    e.b.bouger(120, 51)
    e.b.clic()
    e.p = [120, 51]
    e.b.images(10)


def g_terminal():
    for cmd, texte in (('voir perso', 'PERSO.V3D   '), ('voir CUBE.V3D', 'CUBE.V3D   12'), ('voir /cube', '/CUBE.V3D   12'), ('voir   cube  reste', 'CUBE.V3D   12'), ('voir absent', 'ABSENT introuvable'),
                       ('voir ' + 'a' * 40, 'introuvable')):
        e = terminal('terminal')
        e.tape(cmd + '\n', 30)
        ok(cmd, e.attend(texte, 60), e.bandeau())
        if 'introuvable' in texte:
            ok('  la liste est là', e.noms() == ORDRE, e.noms())
    e = terminal('dossier')
    e.tape('mkdir objets\n', 40)
    e.tape('mv cube.v3d objets/cube.v3d\n', 60)
    e.tape('voir objets/cube\n', 60)
    ok('un nom dans un dossier', e.attend('OBJETS/CUBE.V3D   12', 60), e.bandeau())


def libres(e):
    """les nombres que « mem » écrit pour la carte graphique, lus sur l'écran"""
    e.tape('mem\n', 60)
    z = np.asarray(e.b.ecran565()).astype(int)
    r = [e.ligne(y, 60, 72, z) for y in range(63, 400)]
    r = [s for s in r if s.startswith('carte graphique')]
    return r[-1] if r else None


def g_memoire():
    e = terminal('memoire')
    a = libres(e)
    ok('mem se lit', a is not None)
    for i in range(6):
        n = ('perso', 'origine')[i % 2]
        e.tape('voir %s &\n' % n, 30)
        e.attend(n.upper())
        au_terminal(e)
        if i == 0:
            b = libres(e)
            ok('une visionneuse prend de la place', b != a, b)
        e.tape('kill voir\n', 60)
    b = libres(e)
    ok('six ouvertures et fermetures : toute la mémoire est rendue', a == b, (a, b))
    e.tape('voir perso &\n', 30)
    e.attend('PERSO')
    au_terminal(e)
    e.tape('voir cube &\n', 150)
    z = np.asarray(e.b.ecran565()).astype(int)
    s = [t for t in (e.ligne(y, x, 78, z) for y in range(62, 200) for x in range(45, 130)) if 'plus de place' in t]
    ok('la deuxième dit qu\'il n\'y a plus de place', bool(s))
    e.b.bouger(-1400, -800)                                  # elle recouvre le Terminal : la tirer par son titre
    e.b.bouger(300, 51)
    e.b.bouton(1)
    e.b.bouger(400, 300, 1)
    e.b.bouton(0)
    e.b.images(20)
    au_terminal(e)
    e.capture()
    e.tape('kill voir\n', 60)
    e.tape('kill voir\n', 60)
    b = libres(e)
    ok('les deux fermées : toute la mémoire est rendue', a == b, (a, b))


def g_vitesse():
    f = prepare()
    for nom, mini in (('CUBE.V3D', 59), ('PERSO.V3D', 25), ('PERSOL.V3D', 24), ('ORIGINE.V3D', 10)):
        e = Ecran('vitesse', f)
        ouvre(e, ORDRE.index(nom), nom)
        e.tape(' ', 260)
        s = e.bandeau()
        n = int(s.split(' images/s')[0].split()[-1]) if 'images/s' in s else 0
        ok('%s : %d images/s (au moins %d)' % (nom, n, mini), n >= mini, s)


GROUPES = dict(outil=g_outil, image=g_image, gestes=g_gestes, liste=g_liste, refus=g_refus, terminal=g_terminal, memoire=g_memoire, vitesse=g_vitesse)
if __name__ == '__main__':
    for g in sys.argv[1:] or GROUPES:
        print('--', g, flush=True)
        try:
            GROUPES[g]()
        except Exception:
            traceback.print_exc()
            ok('le groupe %s va au bout' % g, False)
    print('%d cas, %d échec%s' % (total, faux, 's' if faux > 1 else ''))
    sys.exit(faux > 0)
