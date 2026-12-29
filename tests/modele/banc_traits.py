#!/usr/bin/env python3
"""banc_traits.py : banc des traits choisis de MODELE.IRX (rapport 24). Le modèle de ce banc est écrit d'après le contrat ; il compare, un par un,
les traits envoyés à la carte graphique (relus dans le journal des commandes) à ceux que le contrat demande.

    python banc_traits.py [groupe ...]       groupes : conditions contour touche selection outils hasard
« table » : la table des voisines (les marques, banque(3)) est comparée aussi ; elle se lit dans la mémoire de l'émulateur."""
import collections
import math
import os
import random
import re
import sys
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                       # noqa: E402
import perso                             # noqa: E402
import banc_modele as B                  # noqa: E402
from banc_modele import ECHAP, ENTREE, obj, prisme, ok, lire      # noqa: E402

SYM = {p[1]: int(p[0], 16) for p in (l.split() for l in open(B.PROG[:-10] + 'modele.sym')) if len(p) == 2 and len(p[0]) == 4}
VOISINE, BORD, LIMITE, PLI = 0x3FF, 0x400, 0x800, 0x1000
NFMAX = int(re.search(r'NFMAX = (\d+)', open(B.R + '/apps/modele/vars.h').read()).group(1))
ORANGE = 0xFA00
CTRL = 0xE0
S16 = lambda x: x - 65536 if x > 32767 else x


# ======================================================================== le modèle
def normales(v, f):
    r = []
    for q in f:
        p = np.array([v[i] for i in q], float)
        n = sum(np.cross(p[i] - p[0], p[(i + 1) % len(q)] - p[0]) for i in range(len(q)))
        l = np.linalg.norm(n)
        r.append(n / l if l else n)
    return r


def raisons(v, f, c):
    """pour chaque face et chaque coin : (voisine ou None, toujours tracé ?) ; None à la place du booléen : trop près de 40° pour juger"""
    ou, N, r = collections.defaultdict(list), normales(v, f), []
    for k, q in enumerate(f):
        for i in range(len(q)):
            ou[q[i], q[(i + 1) % len(q)]].append(k)
    for k, q in enumerate(f):
        l = []
        for i in range(len(q)):
            a, b = q[i], q[(i + 1) % len(q)]
            if len(ou[a, b]) != 1 or len(ou[b, a]) != 1:
                l.append((None, True, 'bord'))
                continue
            w = ou[b, a][0]
            g = math.degrees(math.acos(max(-1, min(1, N[k] @ N[w]))))
            nul = not N[k].any() or not N[w].any()
            l.append((w, True if c[k] != c[w] or nul else None if 39.6 < g < 41.4 and abs(g - 41) > .05 and abs(g - 39.95) > .06 else g > 40.5, 'couleur' if c[k] != c[w] else 'pli %.1f' % g))
        r.append(l)
    return r, N


class E(B.Session):
    def __init__(self, nom, fichiers, premier=True):
        super().__init__(nom, fichiers)
        if premier:
            self.touche(ENTREE)
            self.attendre(lambda: self.var('objet') and not self.var('liste'), 300)
            self.b.images(20)

    def var(self, n, i=0): return self.b.cpu.sdram[65 * 8192 + SYM['_' + n] - 0xA000 + i]
    def suite(self, n, k): return [int(self.var(n, i)) for i in range(k)]

    def objet(self):
        ns, nf, nc = self.var('ns'), self.var('nf'), self.var('nc')
        s = [S16(x) for x in self.suite('S', ns * 3)]
        fd, c = self.suite('FD', nf + 1), self.suite('C', nc)
        return [tuple(s[i:i + 3]) for i in range(0, ns * 3, 3)], [c[fd[k]:fd[k + 1]] for k in range(nf)], [int(x) for x in self.b.cpu.sdram[69 * 8192 - 4 * NFMAX:][:nf]], self.suite('sel', ns)

    def image(self):
        """redessine (G, la grille, cinq fois : elle revient) et rend la matrice et les traits : [((x, y, z), (x, y, z), couleur)]"""
        for _ in range(4):
            self.car('g')
        self.b.images(12)
        n = len(self.b.gfx.cmd_log)
        self.car('g')
        self.b.images(12)
        l = [int(x) for x in self.b.gfx.cmd_log[n:]]
        i = l.index(0x1200) + 6
        assert l[i] == 0x1100
        m = [S16(x) / 16384 for x in l[i + 1:i + 7]]
        i += 13
        cache, traits = {}, []
        while l[i:i + 2] != [0x0900, 3]:
            o, a = l[i] >> 8, l[i] & 255
            if o == 0x13:
                cache[a] = (tuple(S16(x) for x in l[i + 1:i + 4]), l[i + 4])
                i += 5
            elif o == 0x1F:
                for x, y in ((a, l[i + 1] >> 8), (l[i + 1] >> 8, l[i + 1] & 255)):
                    if x != y:
                        traits.append((cache[x][0], cache[y][0], cache[x][1]))
                i += 2
            else:
                assert o in (0x14, 9), hex(l[i])
                i += 2
        return np.array([m[:3], m[3:], np.cross(m[:3], m[3:])]), traits

    def controle(self, titre, tous=False):
        """les traits de l'écran contre le contrat, et la table contre le modèle"""
        v, f, c, sel = self.objet()
        R, N = raisons(v, f, c)
        i, faute = 0, []
        bas = 69 * 8192
        for k, l in enumerate(R):
            for w, t, pq in l:
                x = self.b.cpu.sdram[bas + i]
                if (w is None) != bool(x & BORD) or w is not None and (x & VOISINE != w or bool(x & LIMITE) != (c[k] != c[w]) or t is not None and pq[0] == 'p' and t != bool(x & PLI)):
                    faute.append((k, w, pq, hex(x)))
                i += 1
        m, traits = self.image()
        bm, dec = [S16(x) for x in self.suite('bm', 3)], self.var('dec')
        P = [tuple(((q[j] * 2 - bm[j]) * (1, 1, -1)[j] << dec) >> 1 for j in range(3)) for q in v]
        # la troisième ligne de la matrice : le regard, vers le fond ; N a z vers nous
        reg = [n @ (m[2] * [1, 1, -1]) for n in N]
        clos = self.var('ferme')
        veut, flou = collections.Counter(), set()
        for k, q in enumerate(f):
            for i, (w, t, _) in enumerate(R[k]):
                a, b = q[i], q[(i + 1) % len(q)]
                cle = tuple(sorted((P[a], P[b])))
                orange = bool(sel[a] and sel[b])
                if P[a] == P[b]:
                    continue
                if abs(reg[k]) < .003 or w is not None and abs(reg[w]) < .003 and not t and not orange and not tous or t is None and not orange and not tous:
                    flou.add(cle)
                    continue
                if clos and reg[k] >= 0:
                    continue
                if tous or t or orange or (reg[k] >= 0) != (reg[w] >= 0):
                    veut[cle, orange] += 1
        vu = collections.Counter((tuple(sorted((a, b))), x == ORANGE) for a, b, x in traits)
        if tous:                             # sans sélection, les faces impaires envoient un trait deux fois
            veut, vu = (collections.Counter(set(x)) for x in (veut, vu))
        ecart = [x for x in (veut - vu) + (vu - veut) if x[0] not in flou]
        return self.juger('%s : %d traits%s' % (titre, sum(vu.values()), '' if len(flou) < 1 else ' (%d non jugés)' % len(flou)), not faute and not ecart,
                          'table : %s ; écran : %s' % (faute[:3], [(x, veut[x], vu[x]) for x in ecart[:3]]))

    def ligne(self, y): return lire(self.zone(), 8, y, 78).strip()
    def ctrl(self, c): self.touche(B.BA.hid_lettre(c), (CTRL,)); self.b.images(12)

    def tout(self):
        self.touche(ECHAP)
        self.car('a')

    def outil(self, *t):
        """ouvre un outil, puis tape la suite s'il s'est bien ouvert (sinon « 3 » voudrait dire « fil de fer »)"""
        for i, x in enumerate(t):
            if i == 1:
                self.b.images(6)
                if t[0] not in 'xf' and not self.var('mode'):
                    break
            self.touche(x) if isinstance(x, int) else self.car(x)
        self.b.images(20)


# ======================================================================== les objets
def toit(angle):
    """deux rectangles qui font ce pli, vers nous ; ouvert"""
    a = math.radians(angle)
    x, z = round(90 * math.cos(a), 1), round(-90 * math.sin(a), 1)
    return [(-90, -50, 0), (0, -50, 0), (0, 50, 0), (-90, 50, 0), (x, -50, z), (x, 50, z)], [[0, 1, 2, 3], [1, 4, 5, 2]]


def cylindre(n, r=40):
    return prisme([(round(r * math.cos(2 * math.pi * (i + .5) / n), 1), round(r * math.sin(2 * math.pi * (i + .5) / n), 1)) for i in range(n)], -30, 30)


def sphere(n, m, r=50):
    v = [(0, r, 0)] + [(round(r * math.sin(math.pi * j / m) * math.sin(2 * math.pi * i / n), 1), round(r * math.cos(math.pi * j / m), 1), round(r * math.sin(math.pi * j / m) * math.cos(2 * math.pi * i / n), 1))
                       for j in range(1, m) for i in range(n)] + [(0, -r, 0)]
    a = lambda j, i: 1 + (j - 1) * n + i % n
    f = [[0, a(1, i), a(1, i + 1)] for i in range(n)] + [[a(j, i), a(j + 1, i), a(j + 1, i + 1), a(j, i + 1)] for j in range(1, m - 1) for i in range(n)]
    return v, f + [[a(m - 1, i), len(v) - 1, a(m - 1, i + 1)] for i in range(n)]


def quatre():
    """quatre cylindres de 33 côtés : 264 sommets, plus que la carte n'en garde"""
    v, f = [], []
    for x, y in ((-50, -50), (50, -50), (50, 50), (-50, 50)):
        w, g = cylindre(33)
        f += [[i + len(v) for i in q] for q in g]
        v += [(round(a + x, 1), round(b + y, 1), c) for a, b, c in w]
    return v, f


def colorie(v, f, c):
    return obj(v, []) + ''.join('usemtl %s\nf %s\n' % (x, ' '.join(str(i + 1) for i in q)) for q, x in zip(f, c))


CUBE = B.CUBE
PERSO = perso.perso()                    # PERSO_D6.OBJ, ou un remplaçant s'il manque (hors du dépôt)
PIECE = open(B.R + '/build/modele/PIECE.OBJ', encoding='latin-1').read()


def seule(nom, texte): return E(nom, {'A.OBJ': texte})
def noirs(e): return len(e.image()[1])


# ======================================================================== les groupes
def g_conditions():
    for a, n in ((0, 6), (39, 6), (41, 8), (90, 8), (-39, 6), (-41, 8)):
        e = seule('pli', obj(*toit(a)))
        e.controle('pli de %d°' % a)
        ok('pli de %d° : %d traits' % (a, n), noirs(e) == n, noirs(e))
    v, f = toit(10)
    e = seule('couleurs', colorie(v, f, ('rouge', 'bleu')))
    ok('deux couleurs, presque à plat : le trait reste', noirs(e) == 8, noirs(e))
    e.controle('deux couleurs')
    # trois faces sur une arête : la troisième part dans l'autre sens
    v, f = toit(10)
    e = seule('trois', obj(v + [(0, -50, 60), (0, 50, 60)], f + [[1, 6, 7, 2]]))
    e.controle('trois faces sur une arête')
    ok('trois faces sur une arête : elle reste', noirs(e) == 12, noirs(e))
    v, f = toit(10)
    e = seule('envers', obj(v, [f[0], f[1][::-1]]))
    ok('deux faces en sens contraire : bord, le trait reste', noirs(e) == 8, noirs(e))
    e.controle('deux faces en sens contraire')
    for n in (8, 9, 12, 64):
        e = seule('cylindre%d' % n, obj(*cylindre(n)))
        e.controle('cylindre de %d côtés' % n)
        # de profil, on voit une paire de traits au contour
        e.car('f')
        a = noirs(e)
        e.car('f')
        ok('cylindre de %d côtés : %s' % (n, 'tous ses traits' if n == 8 else 'des traits en moins'), (noirs(e) == a) == (n == 8), (noirs(e), a))
    seule('cube', obj(*CUBE)).controle('cube')
    seule('vide', obj(*B.OUVERT)).controle('cube ouvert')
    e = E('sans', {}, False)
    e.car('b')
    e.car('f')
    ok('F pendant un outil : la boîte n\'est pas perdue', e.var('mode') == 1, e.var('mode'))


def g_contour():
    for nom, t in (('CYL', obj(*cylindre(64))), ('SPH', obj(*sphere(16, 14))), ('PIECE', PIECE), ('PERSO', PERSO), ('EL', obj(*B.EL)), ('GROS', obj(*quatre()))):
        e = seule('contour_' + nom, t)
        for i in range(32 if nom != 'GROS' else 8):
            e.controle('%s vue %d' % (nom, i))
            for h in (B.DROITE, B.HAUT if i % 8 < 4 else B.BAS):
                e.touche(h)


def g_touche():
    e = E('touche', {'A.OBJ': obj(*cylindre(64)), 'C.OBJ': obj(*CUBE)})
    ok('au départ : pas de message', 'traits' not in e.ligne(463), e.ligne(463))
    e.car('f')
    ok('F : « traits : tous »', e.ligne(463) == 'traits : tous', e.ligne(463))
    e.controle('F : tous les traits', True)
    e.touche(B.DROITE)
    e.b.images(6)
    e.car('f')
    ok('F encore : « traits : les utiles »', e.ligne(463) == 'traits : les utiles', e.ligne(463))
    e.controle('F encore : les utiles')
    ok('le message part au geste suivant', 'traits' not in e.ligne(463), e.ligne(463))
    for m, nom in (('2', 'transparent'), ('3', 'fil de fer')):
        e.car(m)
        a = noirs(e)
        e.car('F')
        ok('%s : tous les traits, F n\'y change rien' % nom, a == noirs(e) == 64 * 6, (a, noirs(e)))
        e.car('F')
    e.car('1')
    e.controle('opaque de nouveau')
    e.car('f')
    e.ouvrir('C.OBJ')
    e.ouvrir('A.OBJ')
    e.controle('le choix reste quand on ouvre un autre objet', True)
    e.car('o')
    e.b.images(20)
    e.car('f')
    e.touche(ECHAP)
    e.b.images(10)
    e.controle('F dans la liste : rien', True)


def g_selection():
    e = seule('selection', obj(*cylindre(64)))
    v, f, c, _ = e.objet()
    # l'arête verticale la plus en face, cachée ; son milieu à l'écran
    e.face()
    m, _ = e.image()
    e.outil('d')
    p = B.projeter([(x / 10, y / 10, z / 10) for x, y, z in v], B.etat())
    R, N = raisons(v, f, c)
    libres = [(k, i) for k, l in enumerate(R) for i, (w, t, _) in enumerate(l) if t is False]
    k, i = max(libres, key=lambda x: (p[f[x[0]][x[1]]][2] + p[f[x[0]][(x[1] + 1) % len(f[x[0]])]][2]))
    a, b = f[k][i], f[k][(i + 1) % len(f[k])]
    n = noirs(e)
    e.clic(int(round((p[a][0] + p[b][0]) / 2)), int(round((p[a][1] + p[b][1]) / 2)))
    e.garer()
    s = e.objet()[3]
    ok('clic sur un trait caché : l\'arête est choisie', [j for j, x in enumerate(s) if x] == sorted((a, b)), [j for j, x in enumerate(s) if x])
    ok('elle apparaît, en orange, une fois par face', noirs(e) == n + 2 and sum(x[2] == ORANGE for x in e.image()[1]) == 2, (n, noirs(e)))
    e.controle('une arête choisie')
    e.touche(ECHAP)
    ok('Échap : le trait disparaît', noirs(e) == n, noirs(e))
    e.car('a')
    e.controle('tout choisi')
    ok('tout choisi : toutes les arêtes visibles, en orange', all(x[2] == ORANGE for x in e.image()[1]) and noirs(e) > n)


def tirer(e, dy):
    """tire la flèche verticale de dy pixels ; contrôle pendant et après"""
    x, y, h = S16(e.var('gx')), S16(e.var('gy')), S16(e.var('fy', 1))
    e.vers(x, y + h * 2 // 3)
    e.b.images(3)
    e.b.bouton(1)
    e.b.images(3)
    ok('  la flèche est prise', e.var('geste') == 3, e.var('geste'))
    e.vers(x, y + h * 2 // 3 + dy, 1)
    e.b.images(12)


def g_outils():
    e = seule('outils', obj(*cylindre(16)))
    e.car('a')
    tirer(e, -20)
    e.b.bouton(0)
    e.b.images(10)
    e.controle('tout tiré')
    e.touche(ECHAP)
    e.clic(320, 222)
    tirer(e, -40)
    e.b.bouton(0)
    e.garer()
    e.controle('une face tirée')
    e.ctrl('z')
    e.controle('annulé')
    e.ctrl('y')
    e.controle('refait')
    e.ctrl('z')
    for t, l in (('couleur', ('t', '3')), ('extruder', ('e', '8', ENTREE)), ('chanfrein', ('k', '2', ENTREE)), ('supprimer', ('x',))):
        e.touche(ECHAP)
        e.clic(320, 222)
        e.garer()
        p = e.var('pos')
        e.outil(*l)
        e.controle('%s (%s)' % (t, 'fait' if e.var('pos') != p else 'refusé : ' + e.ligne(463)))
        ok('  %s a changé l\'objet' % t, e.var('pos') != p, e.ligne(463))
        e.ctrl('z')
        e.controle('  annulé')
        e.ctrl('y')
        e.controle('  refait')
        e.ctrl('z')
    for t, l in (('miroir', ('m', 'z')), ('tourner', ('r', 'y', '3', '0', ENTREE)), ('agrandir', ('s', 'x', '4', '0', ENTREE)), ('copie', (None,)), ('boîte ajoutée', ('b', ENTREE)), ('cylindre ajouté', ('c', ENTREE))):
        e.touche(ECHAP)
        p = e.var('pos')
        if t == 'miroir':
            e.clic(320, 222)
            e.garer()
        elif l[0] not in ('b', 'c'):
            e.tout()
        p = e.var('pos')
        if None in l:
            e.ctrl('d')
        else:
            e.outil(*l)
        e.controle(t)
        ok('  %s a changé l\'objet' % t, e.var('pos') != p, e.ligne(463))
        while e.var('pos') != p and e.var('pos'):
            e.ctrl('z')
        e.controle('  annulé')
    # pendant une extrusion à la souris : les places de départ sont dans tampon
    e.touche(ECHAP)
    e.clic(320, 222)
    e.garer()
    e.car('e')
    for x in ('5', '\b', '9'):
        e.car(x) if x != '\b' else e.touche(0x2A)
    e.b.images(20)
    e.touche(ENTREE)
    e.b.images(20)
    e.controle('extrusion corrigée en route')
    # un contour en cours : ses points sont dans tampon ; un objet est affiché derrière
    e.touche(ECHAP)
    e.outil('p')
    P = [(200, 150), (330, 150), (330, 260), (200, 260)]
    for x, y in P:
        e.clic(x, y)
    n = e.var('ns')
    e.touche(ENTREE)
    e.b.images(20)
    e.controle('contour de 4 points')
    ok('  le contour a donné une face', e.var('ns') == n + 4, (n, e.var('ns')))


def g_hasard():
    for g in range(4):
        a = random.Random(2400 + g)
        e = seule('hasard%d' % g, (obj(*cylindre(12)), PIECE, obj(*sphere(10, 8)), PERSO)[g])
        for n in range(30):
            x = a.choice('clic clic clic a couleur extrude chanfrein supprime annule refait miroir tourne taille copie boite vue ouvert'.split())
            if x == 'clic':
                e.clic(a.randrange(200, 440), a.randrange(80, 380))
                e.garer()
            elif x == 'a': e.car('a')
            elif x == 'couleur': e.outil('t', a.choice('1234567'))
            elif x == 'extrude': e.outil('e', a.choice('259'), ENTREE)
            elif x == 'chanfrein': e.outil('k', '1', ENTREE)
            elif x == 'supprime': e.outil('x')
            elif x == 'annule': e.ctrl('z')
            elif x == 'refait': e.ctrl('y')
            elif x == 'miroir': e.outil('m', a.choice('xyz'))
            elif x == 'tourne': e.outil('r', a.choice('xyz'), a.choice('379'), '0', ENTREE)
            elif x == 'taille': e.outil('s', a.choice('xyz'), a.choice('69'), '0', ENTREE)
            elif x == 'copie': e.ctrl('d')
            elif x == 'boite': e.outil('b', ENTREE)
            elif x == 'vue': [e.touche(a.choice((B.DROITE, B.GAUCHE, B.HAUT, B.BAS))) for _ in range(5)]
            else: e.car(a.choice('ff'))
            while e.var('mode'):               # un outil refusé reste ouvert
                e.touche(ECHAP)
                e.b.images(4)
            if e.var('objet') and not e.var('liste') and e.var('nf'):
                e.controle('hasard %d.%d %s (%d faces)' % (g, n, x, e.var('nf')), bool(e.var('tous')))


GROUPES = dict(conditions=g_conditions, contour=g_contour, touche=g_touche, selection=g_selection, outils=g_outils, hasard=g_hasard)
if __name__ == '__main__':
    for g in sys.argv[1:] or GROUPES:
        print('--', g, flush=True)
        try:
            GROUPES[g]()
        except Exception:
            traceback.print_exc()
            ok('le groupe %s va au bout' % g, False)
    print('%d cas, %d échec%s' % (B.total, B.faux, 's' if B.faux > 1 else ''))
    sys.exit(B.faux > 0)
