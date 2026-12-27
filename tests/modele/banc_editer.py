#!/usr/bin/env python3
"""banc_editer.py : banc INDÉPENDANT de l'étape 2 de MODELE.IRX (choisir, déplacer, annuler), écrit d'après les rapports 14 et 15 seuls.

    python banc_editer.py [MODELE.IRX] [groupe ...]     groupes : partie choisir marques fleches tirer valeurs annuler tordue hasard
Le groupe « partie » essaie le modèle Python seul (sans émulateur). Les positions sont tenues en dixièmes de mm (entiers)."""
import math
import os
import random
import re
import sys
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                       # noqa: E402
import banc_modele as B                  # noqa: E402
from banc_modele import BA, CUBE, EL, CARRE, ECHAP, ENTREE, MAJ, NOIR, FOND, DROITE, GAUCHE, BAS, HAUT, Session, obj, prisme, aretes, masque, dil, boite, lire, ok  # noqa: E402

ORANGE, PLEIN, COUL = 0xFA00, 0xFDEC, (0xF800, 0x0560, 0x001F)
CTRL, RETOUR, AXES = 0xE0, 0x2A, 'XYZ'
PAS = ['1', '5', '10', '0,1', '0,5']                                     # l'ordre de G à partir de la grille de départ
U = prisme([(0, 0), (40, 0), (40, 30), (30, 30), (30, 10), (10, 10), (10, 30), (0, 30)], 0, 20)


def dix(o):
    """Les sommets d'un objet en dixièmes de mm."""
    return [[round(10 * c) for c in v] for v in o[0]]


def texte(o):
    return ''.join('v %.1f %.1f %.1f\n' % tuple(v) for v in o[0]) + ''.join('f %s\n' % ' '.join(str(i + 1) for i in f) for f in o[1])


def centre(verts, sel):
    """Le milieu de la boîte de la sélection, en dixièmes, arrondi vers le bas."""
    q = [verts[i] for i in sel]
    return tuple((min(v[k] for v in q) + max(v[k] for v in q)) // 2 for k in range(3))


# ======================================================================== la vue de référence
class Vue:
    """X = 320 + dx + x1·k, Y = 222 + dy − y2·k, depuis le centre c de la boîte (k = P/R, en pixels par mm)."""
    def __init__(self, verts, a=236, b=12):
        s = np.array(verts, float) / 10
        self.a, self.b, self.dx, self.dy = a, b, 0.0, 0.0
        self.c = (s.min(0) + s.max(0)) / 2
        self.k = 200 / np.linalg.norm(s - self.c, axis=1).max()

    def rot(self, v):
        a, b = self.a * math.pi / 128, self.b * math.pi / 128
        x, y, z = np.asarray(v, float).T
        x1, z1 = x * math.cos(a) + z * math.sin(a), z * math.cos(a) - x * math.sin(a)
        return np.stack([x1, y * math.cos(b) - z1 * math.sin(b), y * math.sin(b) + z1 * math.cos(b)], -1)

    def ecran(self, verts):
        """Sommets en dixièmes -> (N, 3) : X, Y, profondeur."""
        r = self.rot(np.array(verts, float) / 10 - self.c) * self.k
        return r * (1, -1, 1) + (320 + self.dx, 222 + self.dy, 0)

    def recentrer(self, verts):
        """Après un déplacement : le centre suit la boîte, l'image des points immobiles ne change pas. Rend R."""
        s = np.array(verts, float) / 10
        c = (s.min(0) + s.max(0)) / 2
        r = self.rot(c - self.c) * self.k
        self.dx, self.dy, self.c = self.dx + r[0], self.dy - r[1], c
        return np.linalg.norm(s - c, axis=1).max()

    def axe(self, i):
        """Le vecteur écran (pixels par mm / k) de l'axe i : sa norme est la part de l'axe dans le plan de l'écran."""
        r = self.rot(np.eye(3)[i])
        return np.array([r[0], -r[1]])


# ======================================================================== le choix de référence (§2)
def dedans(q, pt):
    x, y = pt
    n = 0
    for (x0, y0), (x1, y1) in zip(q, np.roll(q, -1, 0)):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            n += 1
    return n % 2 == 1


def seg(a, b, p):
    """(distance du point p au segment ab, paramètre du point le plus proche)."""
    d = b - a
    t = min(max(float(np.dot(p - a, d) / (np.dot(d, d) or 1)), 0), 1)
    return float(np.linalg.norm(a + t * d - p)), t


def choisi(verts, faces, vue, pt, opaque=True):
    """Les sommets pris par un clic en pt, et de quoi savoir si le cas est net (loin des bornes de 6 et 5 px)."""
    p = vue.ecran(verts)
    q, pt = p[:, :2], np.array(pt, float)
    front = [f for f in faces if B.normale_z(p, f) > 0.02]
    sous = []                                                   # (profondeur sous le pointeur, face)
    for f in front:
        if dedans(q[f], pt):
            c = np.linalg.lstsq(np.c_[q[f], np.ones(len(f))], p[f, 2], rcond=None)[0]
            sous.append((float(c @ (pt[0], pt[1], 1)), f))

    def vu(ids, z):
        return not opaque or (any(set(ids) <= set(f) for f in front) and not any(d > z + 0.5 and not set(ids) <= set(f) for d, f in sous))
    som = sorted((float(np.linalg.norm(q[i] - pt)), i) for i in range(len(verts)) if vu([i], p[i, 2]))
    ar = []
    for i, j in aretes(faces):
        d, t = seg(q[i], q[j], pt)
        if vu([i, j], p[i, 2] * (1 - t) + p[j, 2] * t):
            ar.append((d, i, j))
    ar.sort()
    bords = [seg(q[i], q[j], pt)[0] for i, j in aretes(faces)]
    net = not any(5 < d < 7 for d, _ in som) and not (len(som) > 1 and som[0][0] <= 7 and som[1][0] - som[0][0] < 3)
    if som and som[0][0] <= 6:
        return {som[0][1]}, net
    net = net and not any(4 < d[0] < 6 for d in ar) and not (len(ar) > 1 and ar[0][0] <= 6 and ar[1][0] - ar[0][0] < 3)
    if ar and ar[0][0] <= 5:
        return {ar[0][1], ar[0][2]}, net
    return (set(max(sous)[1]) if sous else set()), net and min(bords) > 2


def points_nets(verts, faces, vue, opaque=True, pas=4):
    """Des points de la vue où le choix est net."""
    for y in range(20, 424, pas):
        for x in range(20, 620, pas):
            r, net = choisi(verts, faces, vue, (x, y), opaque)
            if net:
                yield (x, y), r


# ======================================================================== la session d'édition
class Editeur:
    def __init__(self, nom, objets, ouvrir):
        self.objets = objets
        self.s = Session(nom, {n: texte(o) for n, o in objets.items()})
        self.place = None
        self.charger(ouvrir)

    def charger(self, nom):
        o = self.objets[nom]
        self.nom, self.verts, self.faces = nom, dix(o), o[1]
        self.vue = Vue(self.verts)
        self.sel, self.fait, self.refait = set(), [], []
        self.P0 = 200.0
        ok('%s s\'ouvre' % nom, self.s.ouvrir(nom))

    # ---- le bandeau ----
    def ligne(self):
        z = self.s.zone()
        if self.place:
            l = lire(z, self.place[0], self.place[1], (640 - self.place[0]) // 8)
            if 'sommet' in l:
                return l.strip()
        for y in range(444, 453):
            for x in range(8):
                l = lire(z, x, y, (640 - x) // 8)
                if 'sommet' in l:
                    self.place = (x, y)
                    return l.strip()
        return ''

    def lu(self):
        """(nombre, centre en dixièmes) d'après le bandeau ; None sans sélection ; 'illisible' sinon."""
        l = self.ligne()
        m = re.search(r'(\d+) sommets? choisis?\s+centre\s+(-?\d+,\d)\s+(-?\d+,\d)\s+(-?\d+,\d)\s*mm', l)
        if m:
            return int(m[1]), tuple(int(m[i].replace(',', '')) for i in (2, 3, 4))
        return None if re.search(r'\d+ sommets\s+\d+ arêtes', l) else 'illisible'

    def attendu(self):
        return (len(self.sel), centre(self.verts, self.sel)) if self.sel else None

    def verif(self, titre):
        att = self.attendu()
        self.s.attendre(lambda: self.lu() == att, 60)
        return self.s.juger(titre, self.lu() == att, 'attendu %s ; vu %s « %s »' % (att, self.lu(), self.ligne()))

    def contient(self, titre, motif):
        self.s.attendre(lambda: re.search(motif, self.ligne()), 60)
        return self.s.juger(titre, bool(re.search(motif, self.ligne())), 'attendu /%s/ ; vu « %s »' % (motif, self.ligne()))

    # ---- les gestes ----
    def clic(self, pt, maj=False):
        if maj:
            self.s.b.cpu.touche(MAJ, True)
            self.s.b.images(3)
        self.s.clic(int(round(pt[0])), int(round(pt[1])))
        if maj:
            self.s.b.cpu.touche(MAJ, False)
        self.s.garer()

    def choisir(self, ids, maj=False, pt=None):
        """Suit le modèle : le résultat d'un clic (ensemble ids)."""
        if not maj:
            self.sel = set(ids)
        elif ids:
            self.sel = self.sel - ids if ids <= self.sel else self.sel | ids

    def pos(self, i):
        return self.vue.ecran(self.verts)[i, :2]

    def clic_sommet(self, i, maj=False):
        self.clic(self.pos(i), maj)
        self.choisir({i}, maj)

    def clic_face(self, k, maj=False, opaque=True):
        """Un point net où le clic prend la face k."""
        f = set(self.faces[k])
        for pt, r in points_nets(self.verts, self.faces, self.vue, opaque):
            if r == f and self.loin_des_fleches(pt):
                self.clic(pt, maj)
                self.choisir(f, maj)
                return True
        return False

    def vider(self):
        for _ in range(3):
            self.s.touche(ECHAP)
        self.sel = set()

    def tout(self):
        self.s.car('a')
        self.sel = set() if len(self.sel) == len(self.verts) else set(range(len(self.verts)))

    def mode(self, m):
        self.s.car(str(m))

    def depart(self):
        self.s.car('d')
        self.vue = Vue(self.verts)
        self.P0 = 200.0

    # ---- les flèches (§3) ----
    def fleches(self):
        """{axe : (origine, bout)} des flèches présentes."""
        if not self.sel:
            return {}
        c = self.vue.ecran([centre(self.verts, self.sel)])[0, :2]
        if not (0 <= c[0] < 640 and 0 <= c[1] < 444):
            return {}
        return {i: (c, c + 60 * self.vue.axe(i)) for i in range(3) if 60 * np.linalg.norm(self.vue.axe(i)) >= 15}

    def loin_des_fleches(self, pt, marge=10):
        return all(seg(a, b, np.array(pt, float))[0] > marge for a, b in self.fleches().values())

    def prise(self, i):
        """Un point de la flèche i, à 10 px au moins du départ et loin des autres."""
        f = self.fleches()
        if i not in f:
            return None
        a, b = f[i]
        lg = np.linalg.norm(b - a)
        for t in (0.8, 0.95, 1.05, 0.65, 0.5):
            p = a + t * (b - a)
            if t * lg >= 12 and all(seg(c, d, p)[0] > 7 for j, (c, d) in f.items() if j != i):
                return p
        return None

    def deplacer(self, i, d, ids=None):
        """Le modèle : d dixièmes sur l'axe i."""
        ids = set(self.sel if ids is None else ids)
        for v in ids:
            self.verts[v][i] += d
        self.vue.recentrer(self.verts)

    def noter(self, i, d):
        if d:
            self.fait.append((set(self.sel), i, d))
            self.refait = []

    def annuler(self, refaire=False):
        de, vers = (self.refait, self.fait) if refaire else (self.fait, self.refait)
        self.s.b.touche(BA.hid_lettre('y' if refaire else 'z'), (CTRL,))
        self.s.b.images(3)
        if de:
            ids, i, d = de.pop()
            self.deplacer(i, d if refaire else -d, ids)
            vers.append((ids, i, d))

    def appuyer(self, i, mm, prise=None, ecart=0):
        """Appuie sur la flèche i et tire de mm (bouton tenu). `ecart` : appui à côté du trait."""
        p = self.prise(i) if prise is None else prise
        u = self.vue.axe(i)
        if ecart:
            p = p + ecart * np.array([-u[1], u[0]]) / np.linalg.norm(u)
        p = np.round(p)
        self.s.vers(int(p[0]), int(p[1]))
        self.s.b.images(3)
        self.s.b.bouton(1)
        self.s.b.images(3)
        fin = np.round(p + mm * self.vue.k * u)
        self.s.vers(int(fin[0]), int(fin[1]), 1)
        self.s.b.images(8)

    def lacher(self):
        self.s.b.bouton(0)
        self.s.b.images(4)
        self.s.garer()

    def tirer(self, i, mm, attendu=None):
        """Tire la flèche i de mm ; le modèle avance de `attendu` mm (défaut : mm)."""
        self.appuyer(i, mm)
        self.lacher()
        d = round(10 * (mm if attendu is None else attendu))
        self.noter(i, d)
        self.deplacer(i, d)

    def activer(self, i):
        self.clic(self.prise(i))

    def frapper(self, t):
        for c in t:
            self.s.car(c)

    def valeur(self, i, t, mm=None):
        """Active l'axe i s'il le faut, tape t puis Entrée ; le modèle avance de mm."""
        if not re.search(AXES[i] + r' : ', self.ligne()):
            self.activer(i)
        self.frapper(t)
        self.s.touche(ENTREE)
        d = round(10 * (float(t.replace(',', '.')) if mm is None else mm))
        self.noter(i, d)
        self.deplacer(i, d)

    # ---- l'image ----
    def image(self):
        """(juste ?, détail) : la vue en fil de fer contre les arêtes du modèle ; les marques et les flèches sont admises."""
        z = self.s.vue()
        ref = masque(self.vue.ecran(self.verts), aretes(self.faces))
        fleches = np.isin(z, COUL)
        trop = ((z == NOIR) & ~dil(ref)) | ((z == ORANGE) & ~dil(ref, 4))
        manque = ref & ~dil((z == NOIR) | (z == ORANGE) | fleches)
        px, py = max(self.s.p[0] - 45, 0), max(self.s.p[1] - 62, 0)         # le pointeur, noir et blanc, pendant un tirage
        for m in (trop, manque):
            m[:3] = m[-3:] = m[:, :3] = m[:, -3:] = False
            if self.s.p[0] >= 45 and self.s.p[1] >= 62:
                m[py:py + 20, px:px + 13] = False
        n, k = int(trop.sum()), int(manque.sum())
        return n <= 3 and k <= 3, 'attendu %s ; vu %s ; %d px hors référence, %d absents' % (boite(ref), boite((z == NOIR) | (z == ORANGE)), n, k)

    def voir(self, titre):
        self.s.attendre(lambda: self.image()[0], 40)
        r, d = self.image()
        return self.s.juger(titre, r, d)

    def voir_depart(self, titre):
        """Sans sélection, fil de fer, D : la référence du rapport 14 avec les sommets déplacés."""
        self.vider()
        self.mode(3)
        self.depart()
        return self.voir(titre)


def bloc(z, pt, coul, n, tol=2):
    """Y a-t-il un carré plein n x n de cette couleur, centré à tol pixels près sur pt ?"""
    x, y, h = int(round(pt[0])), int(round(pt[1])), n // 2
    for j in range(y - tol, y + tol + 1):
        for i in range(x - tol, x + tol + 1):
            q = z[max(j - h, 0):j + h + 1, max(i - h, 0):i + h + 1]
            if q.shape == (n, n) and (q == coul).all():
                return True
    return False


# ======================================================================== les groupes
def g_partie():
    """Le modèle Python seul."""
    v, fa = dix(CUBE), CUBE[1]
    vue = Vue(v)
    ok('vue : égale à la projection du rapport 14', np.abs(vue.ecran(v)[:, :2] - B.projeter(CUBE[0], B.etat())[:, :2]).max() < 1e-6)
    ok('centre : milieu de boîte arrondi vers le bas', centre([[0, -3, 0], [5, 0, 1]], {0, 1}) == (2, -2, 0))
    p = vue.ecran(v)
    caches = [i for i in range(8) if not any(i in f and B.normale_z(p, f) > 0 for f in fa)]
    ok('cube : un sommet caché à la vue de départ', len(caches) == 1, caches)
    op, fil = choisi(v, fa, vue, p[caches[0], :2])[0], choisi(v, fa, vue, p[caches[0], :2], False)[0]
    ok('cube : le sommet caché n\'est pris qu\'en fil de fer', caches[0] not in op and fil == {caches[0]}, (op, fil))
    ok('cube : dans le vide, rien', choisi(v, fa, vue, (30, 30))[0] == set())
    c = cas_caches(dix(U), U[1])
    ok('U : un cas de face cachée et un cas de sommet caché existent', c[0] is not None and c[1] is not None, c)
    a = Vue(v)
    av = a.ecran(v)[0, :2].copy()
    w = [list(q) for q in v]
    w[6][0] += 300
    a.recentrer(w)
    ok('vue : après un déplacement, les points immobiles restent', np.abs(a.ecran(w)[0, :2] - av).max() < 1e-6)


def cas_caches(verts, faces):
    """Cherche, pour un objet concave, une vue (flèches) avec une face cachée par une autre et un sommet de face vue caché."""
    face = som = None
    for na, nb in [(i, j) for j in (0, 1, -1, 2, 3, -2) for i in (0, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 1, -1, 8)]:
        vue = Vue(verts, 236 + 8 * na, 12 + 8 * nb)
        p = vue.ecran(verts)
        front = [f for f in faces if B.normale_z(p, f) > 0.02]
        if face is None:
            for pt, r in points_nets(verts, faces, vue, True, 6):
                sous = [f for f in front if dedans(p[f, :2], np.array(pt))]
                if len(sous) > 1 and len(r) >= 4:
                    face = (na, nb, pt, r)
                    break
        if som is None:
            for i in range(len(verts)):
                if any(i in f for f in front):
                    pt = tuple(np.round(p[i, :2]))
                    op, n1 = choisi(verts, faces, vue, pt)
                    fil, n2 = choisi(verts, faces, vue, pt, False)
                    if n1 and n2 and fil == {i} and i not in op:
                        som = (na, nb, pt, op, i)
                        break
        if face and som:
            break
    return face, som


def tourner(e, na, nb):
    for i in range(abs(na)):
        e.s.touche(DROITE if na > 0 else GAUCHE)
    for i in range(abs(nb)):
        e.s.touche(BAS if nb > 0 else HAUT)
    e.vue.a, e.vue.b = (e.vue.a + 8 * na) % 256, e.vue.b + 8 * nb


def g_choisir():
    e = Editeur('choisir', {'CUBE.OBJ': CUBE, 'U.OBJ': U}, 'CUBE.OBJ')
    v = e.vue.ecran(e.verts)[:, :2]
    p = e.vue.ecran(e.verts)
    f = next(f for f in e.faces if B.normale_z(p, f) > 0.5)       # la face la plus de face
    i, j = f[0], f[1]
    cf, mil = v[f].mean(0), (v[i] + v[j]) / 2
    vers = (cf - v[i]) / np.linalg.norm(cf - v[i])
    n = (cf - mil) / np.linalg.norm(cf - mil)
    le = (v[j] - v[i]) / np.linalg.norm(v[j] - v[i])
    for t, pt, att in (('sur un sommet', v[i], {i}), ('à 4 px du sommet, dans la face', v[i] + 4 * vers, {i}), ('à 4 px hors de l\'objet', v[i] - 4 * vers, {i}),
                       ('sur l\'arête à 4 px du sommet : le sommet', v[i] + 4 * le, {i}), ('à 14 px du sommet, au coin de la face', v[i] + 20 * vers, set(f)),
                       ('au milieu d\'une arête', mil, {i, j}), ('à 3 px de l\'arête, dans la face', mil + 3 * n, {i, j}), ('à 3 px de l\'arête, dehors', mil - 3 * n, {i, j}),
                       ('à 8 px de l\'arête, dans la face', mil + 8 * n, set(f)), ('à 9 px de l\'arête, dehors', mil - 9 * n, set()), ('au milieu de la face', cf, set(f))):
        ref = choisi(e.verts, e.faces, e.vue, pt)[0]
        if ref != att:                                                 # hors de la face voisine : la référence décide
            att = ref
        e.clic(pt)
        e.choisir(att)
        e.verif('clic %s : %d sommet(s)' % (t, len(att)))
    e.contient('bandeau : « grille 1 mm »', r'grille\s+1 mm')
    # dans le prolongement d'une arête, 7 à 8 px après son bout : elle n'est pas prise (les 8 px après le bout sont pour les flèches)
    apres = []
    for a, b in list(aretes(e.faces)) + [(b, a) for a, b in aretes(e.faces)]:
        u = v[b] - v[a]
        if np.linalg.norm(u) < 20:
            continue
        u = u / np.linalg.norm(u)
        pt = np.round(v[b] + 7.5 * u)
        d = pt - v[b]
        r, net = choisi(e.verts, e.faces, e.vue, pt)
        if net and not r and 7 < d @ u < 7.9 and abs(d[0] * u[1] - d[1] * u[0]) < 2:
            apres.append(pt)
    e.s.juger('il y a des points après le bout d\'une arête', len(apres) >= 2, len(apres))
    for pt in apres:
        e.clic(pt)
        e.sel = set()
        e.verif('clic %d ; %d, après le bout d\'une arête : rien' % tuple(pt))
    e.clic((30, 30))
    e.sel = set()
    e.verif('clic dans le vide : plus de sélection')
    g = f[2]
    for t, action in (('clic sur un sommet', lambda: e.clic_sommet(i)), ('Maj + clic ajoute un sommet', lambda: e.clic_sommet(g, True)),
                      ('Maj + clic sur un sommet choisi l\'enlève', lambda: e.clic_sommet(g, True)), ('Maj + clic sur une face ajoute', lambda: e.clic_face(e.faces.index(f), True)),
                      ('Maj + clic sur une face toute choisie l\'enlève', lambda: e.clic_face(e.faces.index(f), True)), ('clic', lambda: e.clic_sommet(i)),
                      ('Maj + clic dans le vide : rien', lambda: e.clic((30, 30), True)), ('A : tout choisir', e.tout), ('A : ne plus rien choisir', e.tout)):
        action()
        e.verif(t)
    e.clic_sommet(i)
    e.tout()
    e.verif('A avec un sommet choisi : tout')
    e.s.touche(ECHAP)
    e.sel = set()
    e.verif('Échap : la sélection se vide')
    cache = next(k for k in range(8) if not any(k in q and B.normale_z(p, q) > 0 for q in e.faces))
    for m, t in ((1, 'opaque'), (3, 'fil de fer'), (2, 'transparent')):
        e.vider()
        e.mode(m)
        att = choisi(e.verts, e.faces, e.vue, v[cache], m == 1)[0]
        e.clic(v[cache])
        e.choisir(att)
        e.verif('%s : clic sur le sommet caché : %s' % (t, 'lui' if m != 1 else 'ce qui est devant'))
    e.vider()
    e.mode(1)
    e.charger('U.OBJ')
    face, som = cas_caches(e.verts, e.faces)
    for quoi, cas in (('face cachée par une autre (U)', face), ('sommet caché par un bras du U', som)):
        e.depart()
        tourner(e, cas[0], cas[1])
        for m, op in ((1, True), (3, False)):
            e.vider()
            e.mode(m)
            att, net = choisi(e.verts, e.faces, e.vue, cas[2], op)
            e.clic(cas[2])
            e.choisir(att)
            e.verif('%s, %s' % (quoi, 'opaque' if op else 'fil de fer'))
        e.vider()
        e.mode(1)


def g_marques():
    e = Editeur('marques', {'CUBE.OBJ': CUBE}, 'CUBE.OBJ')
    e.tout()
    e.s.b.images(10)
    z = e.s.vue()
    manquent = [i for i in range(8) if not bloc(z, e.pos(i), ORANGE, 5)]
    e.s.juger('A en opaque : un carré orange 5 x 5 sur les 8 sommets, même le caché', not manquent, 'absents sur les sommets %s' % manquent)
    p = e.vue.ecran(e.verts)
    vues = [f for f in e.faces if B.normale_z(p, f) > 0]

    def milieu(f):
        return p[f, :2].mean(0) * 0.5 + p[f[0], :2] * 0.25 + p[f[1], :2] * 0.25
    vus = [int(z[int(round(milieu(f)[1])), int(round(milieu(f)[0]))]) for f in vues]
    e.s.juger('faces choisies remplies en 0xFDEC, sans ombrage', all(c == PLEIN for c in vus), 'vu %s' % [hex(c) for c in vus])
    ar = [(i, j) for f in vues for i, j in zip(f, f[1:] + f[:1])]
    sans = [(i, j) for i, j in ar if not dil(z == ORANGE)[tuple(np.round((p[i, :2] + p[j, :2]) / 2).astype(int)[::-1])]]
    e.s.juger('arêtes choisies en orange', not sans, 'sans orange : %s' % sans)
    e.tout()
    e.s.b.images(10)
    e.s.juger('plus de sélection : plus d\'orange ni de flèche', not np.isin(e.s.vue(), (ORANGE, PLEIN) + COUL).any(), boite(np.isin(e.s.vue(), (ORANGE, PLEIN) + COUL)))
    i, j = vues[0][0], vues[0][1]
    e.mode(3)
    e.clic_sommet(i)
    e.s.b.images(10)
    z = e.s.vue()
    # les flèches partent de ce sommet et cachent une partie de son carré : on demande seulement de l'orange autour
    e.s.juger('un sommet choisi : son carré, pas sur les autres', dil(z == ORANGE)[tuple(np.round(e.pos(i)).astype(int)[::-1])]
              and not any(bloc(z, e.pos(k), ORANGE, 5) for k in range(8) if k != i))
    e.clic_sommet(j, True)
    e.s.b.images(10)
    mil = np.round((e.pos(i) * 0.88 + e.pos(j) * 0.12)).astype(int)     # hors de portée des flèches
    e.s.juger('deux bouts choisis : l\'arête est orange', dil(e.s.vue() == ORANGE)[mil[1], mil[0]], 'au point %s' % mil)


def controle_fleches(e, titre, actif=None):
    z = e.s.vue()
    att = e.fleches()
    faux = []
    for i in range(3):
        m = z == COUL[i]
        if i not in att:
            if m.any():
                faux.append('%s présente (%s) alors qu\'elle ne doit pas' % (AXES[i], boite(m)))
            continue
        a, b = att[i]
        n = 11 if actif == i else 7
        y, x = np.nonzero(m)
        if not len(x):
            faux.append('%s absente (attendue de %s à %s)' % (AXES[i], a.round(), b.round()))
            continue
        d = [seg(a, b, np.array(q, float))[0] for q in zip(x, y)]
        if max(d) > n * 0.71 + 2:
            faux.append('%s : des pixels à %.0f px du trait attendu %s-%s (%s)' % (AXES[i], max(d), a.round(), b.round(), boite(m)))
        if not bloc(z, b, COUL[i], n) or (actif != i and bloc(z, b, COUL[i], 11)):
            faux.append('%s : carré %d x %d attendu en %s' % (AXES[i], n, n, b.round()))
        q = a + (b - a) * 0.5
        if np.linalg.norm(b - a) > 30 and all(seg(c, f, q)[0] > 7 for j, (c, f) in att.items() if j != i) and not dil(m)[int(round(q[1])), int(round(q[0]))]:
            faux.append('%s : pas de trait à mi-longueur %s' % (AXES[i], q.round()))
    e.s.juger(titre, not faux, ' ; '.join(faux))


def g_fleches():
    e = Editeur('fleches', {'CUBE.OBJ': CUBE}, 'CUBE.OBJ')
    e.tout()
    e.s.b.images(10)
    controle_fleches(e, 'vue de départ : trois flèches, place, couleur, longueur, carré')
    for t, na, nb in (('a + 24', 3, 0), ('a - 16, b + 32', -2, 4)):
        e.depart()
        tourner(e, na, nb)
        e.s.b.images(10)
        controle_fleches(e, t)
    for c in '++':
        e.s.car(c)
    e.vue.k *= 2 ** 0.5
    e.s.b.images(10)
    controle_fleches(e, 'zoom 141 % : mêmes longueurs')
    e.s.face()
    e.vue = Vue(e.verts, 0, 0)
    e.s.b.images(10)
    controle_fleches(e, 'de face : Z vue de bout, ni dessinée')
    e.s.glisser(4, 400, 0, depart=(100, 222))
    e.vue.dx = 400
    e.s.b.images(10)
    controle_fleches(e, 'centre hors de la vue : pas de flèche')
    e.depart()
    e.s.b.images(10)
    e.activer(0)
    e.contient('clic sur la flèche X : « X : _ mm »', r'X : _ mm')
    controle_fleches(e, 'axe actif : carré 11 x 11', 0)
    e.s.touche(ECHAP)
    e.verif('Échap : l\'axe n\'est plus actif, la sélection reste')
    e.s.b.images(10)
    controle_fleches(e, 'après Échap : carré 7 x 7')
    e.activer(1)
    e.clic_sommet(6)
    e.verif('un nouveau choix après un axe actif')
    e.s.juger('un nouveau choix : l\'axe n\'est plus actif', ' : ' not in e.ligne(), e.ligne())
    e.tout()
    a, b = e.fleches()[0]
    for ec, t, pris in ((3.5, 'à 3,5 px du trait', True), (9, 'à 9 px du trait', False)):
        e.vider()
        e.depart()
        e.tout()
        e.appuyer(0, 3, ecart=ec if e.vue.axe(0)[0] > 0 else -ec)
        e.lacher()
        if pris:
            e.noter(0, 30)
            e.deplacer(0, 30)
            e.verif('appui %s : la flèche est prise' % t)
        else:
            l = e.lu()
            e.s.juger('appui %s : la flèche n\'est pas prise' % t, l is None or l != (8, (e.attendu() or (0, (0, 0, 0)))[1]) or l[1] == centre(e.verts, range(8)), 'vu %s' % (l,))


def immobiles(e, titre, i, d):
    """Pendant le tirage (bouton tenu) : l'image en fil de fer montre les sommets déplacés et le reste à sa place."""
    avant, vue = [list(q) for q in e.verts], (e.vue.dx, e.vue.dy, e.vue.c)
    e.deplacer(i, d)
    e.voir(titre + ' : pendant le tirage, le reste immobile, le choix à sa nouvelle place')
    e.contient(titre + ' : bandeau pendant le tirage', AXES[i] + r' : \+?' + ('%.1f' % (d / 10)).replace('.', ',').replace('+', '') + ' mm')
    e.verts, (e.vue.dx, e.vue.dy, e.vue.c) = avant, vue


def g_tirer():
    decale = ([(x + 0.3, y - 0.2, z + 0.4) for x, y, z in CUBE[0]], CUBE[1])
    e = Editeur('tirer', {'CUBE.OBJ': decale, 'AUTRE.OBJ': CUBE}, 'CUBE.OBJ')
    dessus = e.faces.index(next(f for f in e.faces if all(decale[0][i][1] > 0 for i in f)))
    e.mode(3)
    e.clic_sommet(next(iter(e.faces[0])))
    e.vider()
    ok('choix de la face du dessus', e.clic_face(dessus, opaque=False))
    e.verif('face du dessus choisie')
    for axe, mm, vuea, zoom in ((1, 5, (0, 0), ''), (1, -3, (0, 0), ''), (0, 4, (0, 0), ''), (0, -6, (3, 1), ''), (2, 5, (0, 0), ''), (2, -4, (-4, 0), ''),
                                (0, 3, (1, 2), '+'), (2, 3, (-2, -1), '-')):
        e.vider()
        e.depart()
        tourner(e, *vuea)
        for c in zoom:
            e.s.car(c)
            f = 2 ** (0.25 if c == '+' else -0.25)
            e.vue.k *= f
        e.clic_face(dessus, opaque=False) or e.tout()
        t = '%s %+d mm, a %d b %d %s' % (AXES[axe], mm, e.vue.a, e.vue.b, zoom)
        if e.prise(axe) is None:
            print('NON ESSAYÉ : %s (pas de prise)' % t)
            continue
        e.appuyer(axe, mm)
        immobiles(e, t, axe, mm * 10)
        e.lacher()
        e.noter(axe, mm * 10)
        e.deplacer(axe, mm * 10)
        e.verif(t + ' : centre après le tirage (déplacement multiple de 1 mm)')
        e.voir(t + ' : image après le tirage')
    e.voir_depart('D après les tirages : vue de départ cadrée sur l\'objet déformé')
    droite = e.faces.index(next(f for f in e.faces if all(decale[0][i][0] > 0 for i in f)))
    for t, mm in (('boîte agrandie', 25), ('boîte rétrécie', -14)):
        e.charger('AUTRE.OBJ')
        e.charger('CUBE.OBJ')
        e.mode(3)
        ok(t + ' : choix de la face de droite', e.clic_face(droite, opaque=False))
        e.appuyer(0, mm)
        immobiles(e, t, 0, mm * 10)
        e.lacher()
        e.noter(0, mm * 10)
        e.deplacer(0, mm * 10)
        e.voir(t + ' : après le tirage, rien d\'autre n\'a bougé')
        e.vider()
        R = e.vue.recentrer(e.verts)
        pct = 100 * e.vue.k * R / 200
        m = re.search(r'(\d+) ?%', e.ligne())
        e.s.juger('%s : le pourcentage suit la taille (≈ %.0f %%)' % (t, pct), m and abs(int(m[1]) - pct) <= 1.5, e.ligne())
        n = math.floor(4 * math.log2(e.vue.k * R / 200) + 1e-6) + 1        # le niveau voisin au-dessus
        e.s.car('+')
        f = 200 * 2 ** (n / 4) / (e.vue.k * R)
        e.vue.k, e.vue.dx, e.vue.dy = e.vue.k * f, e.vue.dx * f, e.vue.dy * f
        e.voir('%s : + va au niveau voisin de la table (%.0f %%)' % (t, 100 * 2 ** (n / 4)))
    # les pas de grille
    e.charger('AUTRE.OBJ')
    e.charger('CUBE.OBJ')
    e.mode(3)
    e.depart()
    e.tout()
    for pas, tire, att in (('5', 11.3, 10), ('10', 12, 10), ('0,1', 2.3, 2.3), ('0,5', 3.6, 3.5), ('1', 2.2, 2)):
        e.s.car('g')
        e.contient('G : grille %s mm' % pas, r'grille\s+%s mm' % pas)
        e.depart()
        avant = e.lu()
        e.appuyer(0, tire)
        e.lacher()
        l = e.lu()
        d = (l[1][0] - avant[1][0]) / 10 if isinstance(l, tuple) else None
        e.s.juger('grille %s : tirer de %g mm déplace de %g mm' % (pas, tire, att), d is not None and abs(d - att) <= (0.101 if pas == '0,1' else 0.001), 'déplacé de %s' % d)
        if d is not None:
            e.noter(0, round(10 * d))
            e.deplacer(0, round(10 * d))
    # Échap, touches et molette pendant un tirage
    e.vider()
    e.charger('AUTRE.OBJ')
    e.charger('CUBE.OBJ')
    e.mode(3)
    e.tout()
    e.appuyer(0, 6)
    e.s.touche(ECHAP)
    e.s.b.images(8)
    e.verif('Échap pendant un tirage : tout revient')
    e.lacher()
    e.verif('Échap puis bouton lâché : toujours comme avant')
    e.voir('Échap pendant un tirage : image comme avant')
    e.appuyer(0, 4)
    for c in '1d+g-a':
        e.s.car(c)
    e.s.touche(DROITE)
    e.s.touche(ENTREE)
    e.s.b.cpu.souris(0, 0, 1, 3)
    e.s.b.images(8)
    immobiles(e, 'touches et molette pendant un tirage : ignorées', 0, 40)
    e.lacher()
    e.noter(0, 40)
    e.deplacer(0, 40)
    e.verif('après ces touches : seul le tirage compte')
    e.voir('après ces touches : ni rendu, ni angle, ni zoom changés')
    e.contient('grille inchangée par G pendant le tirage', r'grille\s+1 mm')
    e.vider()
    e.charger('AUTRE.OBJ')
    e.charger('CUBE.OBJ')
    e.voir_depart('rouvrir l\'objet : les changements sont perdus')


def g_valeurs():
    e = Editeur('valeurs', {'CUBE.OBJ': CUBE, 'BORD.OBJ': ([(x / 2 + 985, y / 2, z / 2 - 985) for x, y, z in CUBE[0]], CUBE[1])}, 'CUBE.OBJ')
    e.mode(3)
    e.clic_sommet(0)
    e.activer(0)
    e.contient('axe actif sans frappe : « X : _ mm »', r'X : _ mm')
    for t, motif in (('12,5', r'X : 12,5_ mm'),):
        e.frapper(t)
        e.contient('frappe « %s » : « X : %s_ mm »' % (t, t), motif)
    e.s.touche(ENTREE)
    e.noter(0, 125)
    e.deplacer(0, 125)
    e.verif('Entrée : + 12,5 mm exactement, sans grille')
    e.contient('après Entrée, l\'axe reste actif', r'X : _ mm')
    for t, affiche, mm in (('-3.2', '-3[,.]2', -3.2), ('0,7', '0,7', 0.7)):
        e.frapper(t)
        e.contient('frappe « %s »' % t, 'X : %s_ mm' % affiche)
        e.s.touche(ENTREE)
        e.noter(0, round(10 * mm))
        e.deplacer(0, round(10 * mm))
        e.verif('Entrée : %g mm' % mm)
    for t, ret, affiche, mm in (('47', 1, '4', 4), ('12345', 0, '123', 123), ('-1,25', 0, '-1,2', -1.2), ('5-', 0, '5', 5)):
        e.frapper(t)
        for i in range(ret):
            e.s.touche(RETOUR)
        e.contient('frappe « %s »%s : « %s »' % (t, ' et Retour arrière' * ret, affiche), 'X : %s_ mm' % affiche)
        e.s.touche(ENTREE)
        e.noter(0, round(10 * mm))
        e.deplacer(0, round(10 * mm))
        e.verif('Entrée : %g mm' % mm)
    e.s.b.images(10)
    avant = e.s.vue()
    for c in '1-23':                                          # axe actif : ils tapent, ni rendu ni zoom
        e.s.car(c)
        if c in '1-':
            e.s.touche(RETOUR)
    e.s.b.images(10)
    e.s.juger('axe actif : 1 2 3 - ne changent ni le rendu ni le zoom', (e.s.vue() == avant).all(), boite(e.s.vue() != avant))
    e.s.touche(ECHAP)
    e.contient('Échap : abandonne la valeur, l\'axe reste actif', r'X : _ mm')
    e.verif('la valeur abandonnée n\'a rien déplacé')
    e.s.touche(ECHAP)
    e.s.juger('2e Échap : l\'axe n\'est plus actif', ' : ' not in e.ligne(), e.ligne())
    e.verif('2e Échap : la sélection reste')
    e.s.touche(ECHAP)
    e.sel = set()
    e.verif('3e Échap : la sélection se vide')
    for axe, t in ((1, '-7'), (2, '8,3')):
        e.depart()
        e.clic_sommet(0) if not e.sel else None
        e.valeur(axe, t)
        e.verif('valeur %s sur %s' % (t, AXES[axe]))
    e.voir_depart('image après les valeurs')
    e.charger('BORD.OBJ')
    e.tout()
    for axe, loin, juste, mm in ((0, '20', '9,9', 9.9), (2, '-20', '-9,9', -9.9)):
        e.depart()
        e.activer(axe)
        e.frapper(loin)
        e.s.touche(ENTREE)
        e.s.b.images(20)
        l1, l2 = e.ligne(), lire(e.s.zone(), e.place[0], e.place[1] + 17, 78).strip()
        e.s.juger('%s %s : refusé avec « au-delà de 999,9 mm » au bandeau' % (AXES[axe], loin), 'au-delà de 999,9 mm' in l1 + l2, 'ligne 1 « %s », ligne 2 « %s »' % (l1, l2))
        e.s.juger('%s %s : le message remplace l\'aide de la ligne 2' % (AXES[axe], loin), l2.strip() == 'au-delà de 999,9 mm', 'ligne 1 « %s », ligne 2 « %s »' % (l1, l2))
        e.s.touche(ECHAP)
        e.verif('valeur refusée : rien ne bouge')
        e.tout() if not e.sel else None
        e.depart()
        e.valeur(axe, juste, mm)
        e.verif('%s %s : accepté jusqu\'à 999,9 exactement' % (AXES[axe], juste))
        e.annuler()
        e.s.touche(ECHAP)
        e.depart()
        avant = e.lu()
        e.appuyer(axe, 15 if mm > 0 else -15)
        e.lacher()
        l = e.lu()
        d = (l[1][axe] - avant[1][axe]) / 10 if isinstance(l, tuple) else None
        e.s.juger('%s : un tirage trop loin s\'arrête au bord' % AXES[axe], d is not None and round(d * (1 if mm > 0 else -1), 1) in (9.0, 9.9), 'déplacé de %s (±9,9 ou ±9 attendus)' % d)
        if d:
            e.noter(axe, round(10 * d))
            e.deplacer(axe, round(10 * d))
            e.annuler()
        e.vider()
        e.tout()


def g_annuler():
    e = Editeur('annuler', {'CUBE.OBJ': CUBE}, 'CUBE.OBJ')

    def etoile(t, oui):
        sel = set(e.sel)
        e.vider()
        r = e.s.attendre(lambda: bool(re.match(r'CUBE\.OBJ\s*\*' if oui else r'CUBE\.OBJ\s+\d', e.ligne())), 40)
        e.s.juger('%s : %s étoile' % (t, 'une' if oui else 'pas d\''), r, e.ligne())
        return sel
    e.mode(3)
    etoile('à l\'ouverture', False)
    e.clic_sommet(0)
    e.valeur(0, '-3')
    e.verif('un déplacement')
    e.annuler()
    e.verif('Ctrl+Z l\'annule, la sélection reste')
    etoile('après annulation', False)
    e.annuler(True)
    etoile('après Ctrl+Y', True)
    e.clic_sommet(0)
    e.verif('Ctrl+Y l\'a refait')
    # tirage nul
    e.appuyer(0, 3)
    p = e.prise(0)
    e.s.vers(int(round(p[0])), int(round(p[1])), 1)
    e.s.b.images(8)
    e.lacher()
    e.verif('tirage revenu à zéro : rien n\'a bougé')
    e.annuler()
    e.verif('un tirage nul ne compte pas : Ctrl+Z annule le déplacement d\'avant')
    e.annuler()
    e.verif('plus rien à annuler : Ctrl+Z sans effet')
    e.annuler(True)
    e.verif('Ctrl+Y')
    # un autre choix, un autre angle, puis annuler
    e.vider()
    e.depart()
    e.clic_sommet(6)
    tourner(e, 2, 0)
    e.annuler()
    e.verif('Ctrl+Z ne change pas la sélection (un autre sommet)')
    e.mode(3)
    e.voir('Ctrl+Z ne change pas l\'angle de la vue')
    e.annuler(True)
    e.voir('Ctrl+Y ne change pas l\'angle de la vue')
    # un nouveau déplacement coupe la suite
    e.vider()
    e.depart()
    e.clic_sommet(0)
    e.valeur(1, '-2')
    e.annuler()
    e.s.touche(ECHAP)
    e.valeur(2, '-4')
    e.annuler(True)
    e.verif('nouveau déplacement : Ctrl+Y n\'a plus rien à refaire')
    # 35 niveaux (rapport 19 §7) : 41 déplacements de 0,1
    e.vider()
    e.depart()
    e.clic_sommet(0)
    e.activer(0)
    for n in range(41):
        e.frapper('-0,1')
        e.s.touche(ENTREE)
        e.noter(0, -1)
        e.deplacer(0, -1)
    e.verif('41 déplacements de -0,1 mm')
    for n in range(35):
        e.annuler()
    e.verif('35 Ctrl+Z : 35 niveaux au moins')
    for n in range(35):
        e.annuler(True)
    e.verif('38 Ctrl+Y')
    e.voir_depart('image après les annulations')


def teintes(e, titre):
    """Opaque sans sélection : une seule teinte à l'intérieur de chaque face vue, noir seulement sur les contours."""
    e.s.b.images(15)
    z = e.s.vue()
    p = e.vue.ecran(e.verts)
    vues = [f for f in e.faces if B.normale_z(p, f) > 0.1]
    ms = [masque(p, polygones=[f]) for f in vues]
    bords = masque(p, aretes(e.faces))
    faux = []
    for k, m in enumerate(ms):
        autres = np.zeros_like(m)
        for j, o in enumerate(ms):
            if j != k:
                autres |= o
        coeur = ~dil(~m, 3) & ~dil(autres, 2) & ~dil(bords, 3)
        v = np.unique(z[coeur])
        if len(v) > 1 or (len(v) and v[0] in (FOND, NOIR)):
            faux.append('face %s : couleurs %s' % (vues[k], [hex(c) for c in v]))
    e.s.juger(titre + ' : une teinte par face', not faux, ' ; '.join(faux))
    trop = (z == NOIR) & ~dil(masque(p, aretes(vues)))
    e.s.juger(titre + ' : noir seulement sur les contours', trop.sum() <= 3, '%d px noirs ailleurs (%s)' % (trop.sum(), boite(trop)))
    r, d = B.ecart(z != FOND, masque(p, polygones=vues))
    e.s.juger(titre + ' : silhouette', r, d)


def g_tordue():
    dards = ([(x + dx, dy, 0) for x in range(0, 160, 10) for dx, dy in ((0, 0), (8, 2), (2, 2), (2, 8))],
             [[4 * i + k for k in range(4)] for i in range(16)] * 10)          # 64 sommets, 160 faces concaves (320 triangles)
    e = Editeur('tordue', {'CUBE.OBJ': CUBE, 'CARRE.OBJ': CARRE, 'EL.OBJ': EL}, 'CUBE.OBJ')
    coin = next(i for i, v in enumerate(e.verts) if min(v) > 0)
    e.clic_sommet(coin)
    e.valeur(0, '6')
    e.valeur(1, '4') if e.prise(1) is not None else None
    e.verif('un coin du cube tiré (3 faces gauchies)')
    e.vider()
    e.depart()
    teintes(e, 'cube au coin tiré, vue de départ')
    e.charger('CARRE.OBJ')
    coin = next(i for i, v in enumerate(e.verts) if v[0] > 0 and v[1] > 0)
    e.s.face()
    e.vue = Vue(e.verts, 0, 0)
    e.clic_sommet(coin)
    e.valeur(0, '-15')
    e.s.touche(ECHAP)
    e.s.face()
    e.vue = Vue(e.verts, 0, 0)
    e.valeur(1, '-15')
    e.verif('carré rendu concave')
    e.vider()
    e.s.face()
    e.vue = Vue(e.verts, 0, 0)
    teintes(e, 'quadrilatère concave (creux non rempli)')
    e.charger('EL.OBJ')
    coin = next(i for i, v in enumerate(EL[0]) if v == (12, 10, 14))
    for axe, t in ((2, '5'), (0, '6')):
        e.depart()
        e.clic_sommet(coin) if not e.sel else None
        e.valeur(axe, t)
        e.vider()
        e.depart()
        p = e.vue.ecran(e.verts)
        r = lambda: B.ecart(e.s.vue() != FOND, masque(p, polygones=[f for f in e.faces if B.normale_z(p, f) > 0]))
        e.s.attendre(lambda: r()[0], 40)
        e.s.juger('face concave de 6 coins, sommet déplacé sur %s : silhouette' % AXES[axe], *r())
        trop = (e.s.vue() == NOIR) & ~dil(masque(p, aretes(e.faces)))
        e.s.juger('face concave modifiée (%s) : pas de diagonale noire' % AXES[axe], trop.sum() <= 3, boite(trop))
    s = Session('dards', {'DARDS.OBJ': texte(dards)})
    s.juger('160 quadrilatères concaves (320 triangles) s\'ouvrent : ils ne comptent plus', s.ouvrir('DARDS.OBJ'), s.bandeau())


def g_hasard():
    rnd = random.Random(2612)
    e = Editeur('hasard', {'CUBE.OBJ': ([(x + 0.3, y, z - 0.4) for x, y, z in CUBE[0]], CUBE[1])}, 'CUBE.OBJ')
    e.mode(3)
    faits = []
    for n in range(50):
        quoi = rnd.choice(['clic'] * 5 + ['maj'] * 2 + ['valeur'] * 4 + ['tirer'] * 3 + ['annuler'] * 2 + ['refaire', 'tout'])
        if quoi in ('valeur', 'tirer'):
            if not e.sel:
                quoi = 'tout'
            else:
                axes = [i for i in range(3) if e.prise(i) is not None]
                if not axes:
                    quoi = 'tout'
        if quoi in ('clic', 'maj'):
            pts = [(pt, r) for pt, r in points_nets(e.verts, e.faces, e.vue, False, 14) if e.loin_des_fleches(pt)]
            genre = rnd.choice([0, 1, 2, 4])
            pt, r = rnd.choice([c for c in pts if len(c[1]) == genre] or pts)
            e.clic(pt, quoi == 'maj')
            e.choisir(r, quoi == 'maj')
            info = '%s en %s -> %s' % (quoi, pt, sorted(r))
        elif quoi == 'tout':
            e.tout()
            info = 'A'
        elif quoi == 'annuler' or quoi == 'refaire':
            e.annuler(quoi == 'refaire')
            info = 'Ctrl+' + ('Y' if quoi == 'refaire' else 'Z')
        else:
            i = rnd.choice(axes)
            mm = rnd.choice([-5, -4, -3, -2, 2, 3, 4, 5])
            c = centre(e.verts, e.sel)[i]
            if abs(c + 10 * mm) > 200:
                mm = -mm
            info = '%s %s %d' % (quoi, AXES[i], mm)
            if quoi == 'valeur':
                e.valeur(i, str(mm))
                e.s.touche(ECHAP)
            else:
                e.tirer(i, mm)
                e.s.touche(ECHAP)
        faits.append('%d:%s' % (n, info))
        att = e.attendu()
        e.s.attendre(lambda: e.lu() == att, 60)
        if not e.s.juger('hasard %s' % faits[-1], e.lu() == att, 'attendu %s ; vu %s ; suite : %s' % (att, e.lu(), ' | '.join(faits[-6:]))):
            break
        if n % 10 == 9:
            e.voir_depart('hasard : image après %d opérations (D)' % (n + 1))
            e.tout()
            e.verif('hasard : centre de tout après %d opérations' % (n + 1))
            e.vider()
            for i in rnd.sample(range(8), 3):
                e.clic_sommet(i) if choisi(e.verts, e.faces, e.vue, e.pos(i), False) == ({i}, True) else None
                e.verif('hasard : position du sommet %d' % i)
                e.vider()


GROUPES = dict(partie=g_partie, choisir=g_choisir, marques=g_marques, fleches=g_fleches, tirer=g_tirer, valeurs=g_valeurs, annuler=g_annuler,
               tordue=g_tordue, hasard=g_hasard)

if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] not in GROUPES:
        B.PROG = os.path.abspath(args.pop(0))
    for g in args or list(GROUPES):
        print('---- ' + g, flush=True)
        try:
            GROUPES[g]()
        except Exception as ex:          # noqa: BLE001  (un groupe qui casse n'arrête pas les autres)
            traceback.print_exc()
            ok('groupe %s interrompu' % g, False, ex)
    print('%d cas, ECHECS : %d' % (B.total, B.faux))
    sys.exit(1 if B.faux else 0)
