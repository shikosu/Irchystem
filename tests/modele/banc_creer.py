#!/usr/bin/env python3
"""banc_creer.py : banc INDÉPENDANT de l'étape 3 de MODELE.IRX (« créer »), écrit d'après les rapports 14, 15 et 17 seuls.

    python banc_creer.py [MODELE.IRX] [groupe ...]
    groupes : modele boite cylindre extruder chanfrein supprimer contour limites annuler piece hasard
Le groupe « modele » essaie le modèle Python seul (sans émulateur). Les positions sont tenues en dixièmes de mm (entiers). Le banc ne dépend
jamais de l'ordre des sommets du programme : il juge le bandeau (nombres, fermé, centre de la sélection, messages) et l'image."""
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
import banc_editer as E                  # noqa: E402
from banc_modele import CUBE, ECHAP, ENTREE, NOIR, FOND, Session, aretes, ferme, masque, dil, boite, lire, ok  # noqa: E402
from banc_editer import Editeur, Vue, choisi, centre, texte, dix, tourner, ORANGE, COUL, CTRL, RETOUR, AXES  # noqa: E402

TAB, SUPPR, JAUNE = 0x2B, 0x4C, 0xE600
PIECE_PY = B.R + '/apps/modele/objets.py'


# ======================================================================== le modèle des outils (rapport 17)
def copie(v, f):
    return [list(q) for q in v], [list(q) for q in f]


def normale(v, f):
    """Normale unitaire (Newell) d'une face, sens direct vu de dehors."""
    n = np.zeros(3)
    for i, j in zip(f, f[1:] + f[:1]):
        n += np.cross(v[i], v[j])
    return n / (np.linalg.norm(n) or 1)


def choisies(faces, sel):
    return [k for k, f in enumerate(faces) if set(f) <= sel]


def compacter(v, f, sel):
    """Enlève les sommets qui ne servent plus."""
    garde = sorted({i for q in f for i in q})
    n = {a: b for b, a in enumerate(garde)}
    return [v[i] for i in garde], [[n[i] for i in q] for q in f], {n[i] for i in sel if i in n}


def limites(v, f):
    """Le message du §7, ou None."""
    if len(v) > 512:
        return 'trop de sommets'
    if len(f) > 512:
        return 'trop de faces'
    if sum(map(len, f)) > 2048:
        return 'trop de coins'
    if any(abs(c) > 9999 for q in v for c in q):
        return 'au-delà de 999,9 mm'
    return None


def forme_boite(x, y, z):
    """Cotes en dixièmes ; le dixième en trop est du côté positif (§10)."""
    lo, hi = [-(c // 2) for c in (x, y, z)], [c - c // 2 for c in (x, y, z)]
    s, f = B.prisme([(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])], lo[2], hi[2])
    return [list(q) for q in s], f


def forme_cylindre(n, r, h):
    """n côtés, rayon et hauteur en dixièmes ; coins à 360°·i/n depuis +X."""
    poly = [(round(r * math.cos(2 * math.pi * i / n)), round(r * math.sin(2 * math.pi * i / n))) for i in range(n)]
    s, f = B.prisme(poly, -(h // 2), h - h // 2)
    return [list(q) for q in s], f


def ajouter(v, f, forme):
    """Une forme de plus, sans soudure. Rend (sommets, faces, sélection) ou le message du refus."""
    s, g = forme
    n = len(v)
    v2, f2 = [list(q) for q in v] + s, [list(q) for q in f] + [[i + n for i in q] for q in g]
    return limites(v2, f2) or (v2, f2, set(range(n, len(v2))))


def bord(faces, ks):
    """Les arêtes (a, b), dans le sens de leur face choisie, qui bordent la sélection, et « isolée » : aucune face non choisie ne les touche."""
    dedans = {(a, b) for k in ks for a, b in zip(faces[k], faces[k][1:] + faces[k][:1])}
    bd = [(a, b) for a, b in dedans if (b, a) not in dedans]
    autres = {frozenset((a, b)) for k, f in enumerate(faces) if k not in ks for a, b in zip(f, f[1:] + f[:1])}
    return sorted(bd), not any(frozenset(e) in autres for e in bd)


def direction(v, faces, ks):
    d = sum(normale(v, faces[k]) for k in ks)
    return d / np.linalg.norm(d)


def extruder(v, faces, ks, val):
    """val en dixièmes. Rend (sommets, faces, sélection) ou le message."""
    bd, isolee = bord(faces, ks)
    if not bd:
        return 'tout l\'objet est choisi'
    dep = [round(float(c)) for c in val * direction(v, faces, ks)]
    v2, f2 = copie(v, faces)
    au_bord = {i for e in bd for i in e}
    neuf = {}
    for i in sorted({i for k in ks for i in faces[k]}):
        if i in au_bord:
            neuf[i] = len(v2)
            v2.append([v[i][j] + dep[j] for j in range(3)])
        else:
            neuf[i] = i
            v2[i] = [v[i][j] + dep[j] for j in range(3)]
    for k in ks:
        f2[k] = [neuf[i] for i in faces[k]]
    cotes = [[a, b, neuf[b], neuf[a]] for a, b in bd]
    if isolee:                                           # le fond, tourné de l'autre côté ; négatif : tout est retourné
        fonds = [faces[k][::-1] for k in ks]
        if val < 0:
            for k in ks:
                f2[k] = f2[k][::-1]
            fonds, cotes = [q[::-1] for q in fonds], [q[::-1] for q in cotes]
        f2 += fonds
    f2 += cotes
    sel = {neuf[i] for k in ks for i in faces[k]}
    return limites(v2, f2) or compacter(v2, f2, sel)


def coupe(p, q, r, s):
    """Les segments pq et rs (2D, sans bout commun) se touchent-ils ?"""
    def o(a, b, c):
        return int(np.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])))

    def sur(a, b, c):
        return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])
    a, b, c, d = o(p, q, r), o(p, q, s), o(r, s, p), o(r, s, q)
    if a * b < 0 and c * d < 0:
        return True
    return (a == 0 and sur(p, q, r)) or (b == 0 and sur(p, q, s)) or (c == 0 and sur(r, s, p)) or (d == 0 and sur(r, s, q))


def simple(pts, ferme_=True):
    n = len(pts)
    cotes = [(i, (i + 1) % n) for i in range(n if ferme_ else n - 1)]
    return not any(coupe(pts[a], pts[b], pts[c], pts[d]) for x, (a, b) in enumerate(cotes) for c, d in cotes[x + 1:] if not {a, b} & {c, d})


def chanfrein(v, faces, k, d):
    """d en dixièmes. Rend (sommets, faces, sélection) ou le message."""
    f = faces[k]
    n, P = normale(v, f), np.array([v[i] for i in f], float)
    voisins = {i: set() for i in f}
    for q in faces:
        for a, b in zip(q, q[1:] + q[:1]):
            for x, y in ((a, b), (b, a)):
                if x in voisins:
                    voisins[x].add(y)
    autre = []
    for m, i in enumerate(f):
        o = voisins[i] - {f[m - 1], f[(m + 1) % len(f)]}
        if len(o) != 1:
            return 'ce chanfrein n\'est pas possible ici'
        e = np.array(v[o.pop()], float) - v[i]
        if -np.dot(e, n) / np.linalg.norm(e) < math.cos(math.radians(1)):
            return 'ce chanfrein n\'est pas possible ici'
        autre.append(e)
    if any(d >= np.linalg.norm(e) - 1e-9 for e in autre):
        return 'largeur trop grande'
    rentres = []
    for m in range(len(f)):
        e1, e2 = P[m] - P[m - 1], P[(m + 1) % len(f)] - P[m]
        n1, n2 = np.cross(n, e1 / np.linalg.norm(e1)), np.cross(n, e2 / np.linalg.norm(e2))
        rentres.append(P[m] + d * (n1 + n2) / (1 + np.dot(n1, n2)))
    u = P[1] - P[0]
    u /= np.linalg.norm(u)
    w = np.cross(n, u)
    plat = [(float(np.dot(q, u)), float(np.dot(q, w))) for q in rentres]
    if any(np.dot(rentres[(m + 1) % len(f)] - rentres[m], P[(m + 1) % len(f)] - P[m]) <= 1e-6 for m in range(len(f))) or not simple(plat):
        return 'largeur trop grande'
    v2, f2 = copie(v, faces)
    dedans = []
    for m, i in enumerate(f):
        v2[i] = [round(float(c)) for c in P[m] + d * autre[m] / np.linalg.norm(autre[m])]
        dedans.append(len(v2))
        v2.append([round(float(c)) for c in rentres[m]])
    f2[k] = dedans
    f2 += [[f[m], f[(m + 1) % len(f)], dedans[(m + 1) % len(f)], dedans[m]] for m in range(len(f))]
    return limites(v2, f2) or (v2, f2, set(dedans))


def supprimer(v, faces, sel):
    ks = set(choisies(faces, sel)) or {k for k, f in enumerate(faces) if set(f) & sel}
    v2, f2, _ = compacter(v, [f for k, f in enumerate(faces) if k not in ks], set())
    return v2, f2, set()


def face_contour(pts):
    """Le contour (dixièmes, plan z = 0) : une face tournée vers nous quel que soit le sens du dessin."""
    aire = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(pts, pts[1:] + pts[:1]))
    pts = pts if aire > 0 else pts[::-1]
    return [[x, y, 0] for x, y in pts], [list(range(len(pts)))]


def mm(d):
    """Un nombre de dixièmes comme on le tape."""
    return '%s%d,%d' % ('-' if d < 0 else '', abs(d) // 10, abs(d) % 10)


# ======================================================================== la session
class Createur(Editeur):
    def __init__(self, nom, fichiers=None):
        self.objets = fichiers or {}
        self.s = Session(nom, {n: texte(o) for n, o in self.objets.items()})
        self.place = None
        self.verts, self.faces, self.sel = [], [], set()
        self.vue = None
        self.fait, self.refait = [], []
        self.fil_de_fer = False

    # ---- le bandeau ----
    def lignes(self):
        z = self.s.zone()
        if self.place:
            x, y = self.place
            l = lire(z, x, y, (640 - x) // 8).strip()
            if l and l.count('?') < 3:
                return l, lire(z, x, y + 17, (640 - x) // 8).strip()
        meilleur = (0, 0, 0)
        for y in range(444, 453):
            for x in range(8):
                l = lire(z, x, y, (640 - x) // 8)
                note = sum(c not in ' ?' for c in l) - 3 * l.count('?')
                if note > meilleur[0]:
                    meilleur = (note, x, y)
        if not meilleur[0]:
            return '', ''
        self.place = x, y = meilleur[1], meilleur[2]
        return lire(z, x, y, (640 - x) // 8).strip(), lire(z, x, y + 17, (640 - x) // 8).strip()

    def ligne(self):
        return self.lignes()[0]

    def message(self, titre, msg):
        """Le refus est écrit sur la ligne 2."""
        self.s.attendre(lambda: msg in self.lignes()[1], 40)
        l = self.lignes()
        return self.s.juger(titre + ' : « %s »' % msg, msg in l[1], 'ligne 1 « %s » ; ligne 2 « %s »' % l)

    def verif(self, titre, tol=0):
        att = self.attendu()

        def juste():
            l = self.lu()
            if att is None or not isinstance(l, tuple):
                return l == att
            return l[0] == att[0] and max(abs(a - b) for a, b in zip(l[1], att[1])) <= tol
        self.s.attendre(juste, 60)
        return self.s.juger(titre, juste(), 'attendu %s ; vu %s « %s »' % (att, self.lu(), self.ligne()))

    def vider(self):
        for _ in range(3):
            self.s.touche(ECHAP)
        self.sel = set()

    def compte(self, titre, nom='SANS NOM'):
        """Sans sélection : sommets, arêtes, faces, fermé/ouvert."""
        self.vider()
        att = (len(self.verts), len(aretes(self.faces)), len(self.faces))
        etat = 'fermé' if self.faces and ferme(self.faces) else 'ouvert'
        rx = r'(.+?)\s+(\d+) sommets?\s+(\d+) arêtes?\s+(\d+) faces?\s+(fermé|ouvert|vide)\s+(\d+) ?%'

        def juste():
            m = re.match(rx, self.ligne())
            return bool(m) and m[1].rstrip(' *') == nom and (int(m[2]), int(m[3]), int(m[4])) == att and m[5] == (etat if self.faces else 'vide')
        self.s.attendre(juste, 60)
        return self.s.juger(titre + ' : %d sommets, %d arêtes, %d faces, %s' % (att + (etat if self.faces else 'vide',)), juste(), 'vu « %s »' % self.ligne())

    # ---- la vue ----
    def depart(self):
        self.s.car('d')
        self.vue = self.vue_depart()

    def vue_depart(self):
        if self.verts:
            return Vue(utiles(self.verts, self.faces))
        v = Vue([[-600, 0, 0], [600, 0, 0]])             # objet vide : 60 mm au rayon de 200 pixels
        return v

    def image(self):
        if not self.faces:
            z = self.s.vue()
            return int((z == NOIR).sum()) <= 3, 'vue vide attendue ; vu %s' % boite(z == NOIR)
        return super().image()

    def montre(self, titre):
        """Fil de fer, vue de départ : les arêtes du modèle."""
        self.vider()
        self.fil()
        self.depart()
        return self.voir(titre + ' : image (D)')

    def etat(self, titre, nom='SANS NOM'):
        self.compte(titre, nom)
        return self.montre(titre)

    def fil(self, oui=True):
        self.s.car('3' if oui else '1')
        self.fil_de_fer = oui

    # ---- les objets ----
    def neuf(self):
        self.vider()
        self.s.car('n')
        self.s.sans_garder()
        self.s.attendre(lambda: self.s.titre_est('SANS NOM'), 60)
        self.poser([], [], set())
        self.fil()
        self.vue = self.vue_depart()

    def poser(self, v, f, sel, niveau=True):
        if niveau and (v, f) != (self.verts, self.faces):
            self.fait.append(copie(self.verts, self.faces))
            self.refait = []
        self.verts, self.faces, self.sel = copie(v, f) + (set(sel),)

    def ouvrir(self, nom):
        o = self.objets[nom]
        self.poser(dix(o), o[1], set(), False)
        self.fait, self.refait = [], []
        self.vue = self.vue_depart()
        ok('%s s\'ouvre' % nom, self.s.ouvrir(nom))

    def annuler(self, refaire=False):
        de, vers = (self.refait, self.fait) if refaire else (self.fait, self.refait)
        self.s.b.touche(B.BA.hid_lettre('y' if refaire else 'z'), (CTRL,))
        self.s.b.images(6)
        if de:
            v, f = de.pop()
            vers.append(copie(self.verts, self.faces))
            if (len(v), len(f)) != (len(self.verts), len(self.faces)):
                self.sel = set()
            self.verts, self.faces = v, f
            if self.verts and self.vue:
                self.vue.recentrer(utiles(self.verts, self.faces))

    def deplacer(self, i, d, ids=None):
        self.fait.append(copie(self.verts, self.faces))
        self.refait = []
        super().deplacer(i, d, ids)

    def noter(self, i, d):
        pass

    # ---- la saisie des cotes ----
    def champ(self, t):
        self.frapper(t)

    def saisir(self, outil, valeurs, entree=True):
        """outil : 'b', 'c' ou 'k' ; valeurs : textes (None : garder la valeur de départ)."""
        self.s.car(outil)
        for i, t in enumerate(valeurs):
            if i:
                self.s.touche(TAB)
            if t is not None:
                self.champ(t)
        if entree:
            self.s.touche(ENTREE)
            self.s.b.images(12)

    def creer(self, forme, outil, valeurs):
        """Tape les cotes ; le modèle ajoute la forme. Rend None, ou le message attendu du refus."""
        vide = not self.faces
        self.saisir(outil, valeurs)
        r = ajouter(self.verts, self.faces, forme)
        if isinstance(r, str):
            return r
        self.poser(*r)
        if vide:
            self.vue = self.vue_depart()
        else:
            self.depart()                                # le contrat ne dit pas la vue : D la fixe
        return None

    def boite(self, x=200, y=200, z=200):
        t = [None if c == 200 else mm(c) for c in (x, y, z)]
        return self.creer(forme_boite(x, y, z), 'b', t)

    def cylindre(self, n=16, r=100, h=200):
        return self.creer(forme_cylindre(n, r, h), 'c', [None if n == 16 else str(n), None if r == 100 else mm(r), None if h == 200 else mm(h)])

    def bouger_forme(self, axe, d):
        """Déplace la sélection par les flèches de l'étape 2 (valeur tapée)."""
        self.valeur(axe, mm(d), d / 10)
        self.s.touche(ECHAP)

    # ---- choisir une face ----
    def face_vers(self, n, extreme=None):
        """L'indice de la face de normale n (la plus loin dans ce sens)."""
        ks = [k for k, f in enumerate(self.faces) if np.dot(normale(self.verts, f), n) > 0.99]
        return max(ks, key=lambda k: np.dot(np.mean([self.verts[i] for i in self.faces[k]], 0), extreme if extreme is not None else n))

    def point_de(self, k, deja=()):
        """(point, vue) où un clic prend la face k ; tourne la vue s'il le faut."""
        f = set(self.faces[k])
        n = normale(self.verts, self.faces[k])
        essais = [(0, 0), (4, 0), (-4, 0), (8, 0), (-8, 0), (16, 0), (12, 0), (-12, 0), (0, 6), (0, -6), (2, 2), (-2, 2), (4, -3), (16, 4)]
        for na, nb in essais:
            v = Vue(self.verts, (236 + 8 * na) % 256, 12 + 8 * nb)
            if v.rot(n)[2] < 0.3:
                continue
            p = v.ecran(self.verts)
            candidats = [tuple(np.round(p[self.faces[k], :2].mean(0)))] + [pt for pt, r in E.points_nets(self.verts, self.faces, v, not self.fil_de_fer, 12) if r == f]
            fleches = []                                 # les flèches de la sélection déjà là ont la priorité sur le clic
            if deja:
                c = v.ecran([centre(self.verts, self.sel)])[0, :2]
                fleches = [(c, c + 60 * v.axe(i)) for i in range(3)]
            for pt in candidats:
                if not (8 < pt[0] < 632 and 8 < pt[1] < 436) or any(E.seg(a, b, np.array(pt, float))[0] < 12 for a, b in fleches):
                    continue
                r, net = choisi(self.verts, self.faces, v, pt, not self.fil_de_fer)
                if net and r == f:
                    return pt, (na, nb)
        return None

    def prendre(self, ks):
        """Choisit les faces ks (clic puis Maj + clic), dans une seule vue si possible ; rend False si une face n'a pas de point."""
        self.vider()
        for m, k in enumerate(ks):
            ici = self.point_de(k, m > 0)
            if not ici:
                print('NON ESSAYÉ : pas de point net pour choisir la face %d' % k)
                return False
            self.depart()
            tourner(self, *ici[1])
            self.clic(ici[0], m > 0)
            self.choisir(set(self.faces[k]), m > 0)
        return True

    # ---- extruder ----
    def prise_e(self, u):
        c = self.vue.ecran([centre(self.verts, self.sel)])[0, :2]
        return c + 0.8 * 60 * u

    def axe_e(self):
        d = direction(self.verts, self.faces, choisies(self.faces, self.sel))
        r = self.vue.rot(d)
        return np.array([r[0], -r[1]])

    def extrusion(self, d, message=None):
        """E, valeur, Entrée. Rend le message attendu si le modèle refuse."""
        ks = choisies(self.faces, self.sel)
        self.s.car('e')
        self.frapper(mm(d))
        self.s.touche(ENTREE)
        self.s.b.images(12)
        if d == 0:
            return None
        r = extruder(self.verts, self.faces, ks, d)
        if isinstance(r, str):
            return r
        self.poser(*r)
        self.vue.recentrer(utiles(self.verts, self.faces))
        return None

    def tirer_e(self, d, lacher=True):
        """Tire la flèche jaune de d dixièmes (le bouton reste tenu si lacher est faux)."""
        u = self.axe_e()
        p = np.round(self.prise_e(u))
        self.s.vers(int(p[0]), int(p[1]))
        self.s.b.images(3)
        self.s.b.bouton(1)
        self.s.b.images(3)
        fin = np.round(p + d / 10 * self.vue.k * u)
        self.s.vers(int(fin[0]), int(fin[1]), 1)
        self.s.b.images(10)
        if lacher:
            self.lacher()

    # ---- chanfrein, suppression ----
    def chanfreiner(self, d):
        ks = choisies(self.faces, self.sel)
        self.saisir('k', [mm(d)])
        r = chanfrein(self.verts, self.faces, ks[0], d)
        if isinstance(r, str):
            return r
        self.poser(*r)
        self.vue.recentrer(utiles(self.verts, self.faces))
        return None

    def oter(self, hid=None):
        if hid:
            self.s.touche(hid)
        else:
            self.s.car('x')
        self.s.b.images(10)
        if self.sel:
            self.poser(*supprimer(self.verts, self.faces, self.sel))
            if self.verts:
                self.vue.recentrer(utiles(self.verts, self.faces))

    # ---- le contour ----
    def pointeur_mm(self, x, y):
        self.s.vers(x, y)
        self.s.b.images(8)
        m = re.search(r'X\s+(-?\d+,\d)\s+Y\s+(-?\d+,\d)\s*mm', self.ligne())
        return (float(m[1].replace(',', '.')), float(m[2].replace(',', '.'))) if m else None

    def calibrer(self):
        """Pendant P : échelle et origine de la vue à plat, lues au bandeau avec la grille de 0,1. Rend False si illisible."""
        for _ in range(3):
            self.s.car('g')
        a, b = self.pointeur_mm(100, 100), self.pointeur_mm(540, 344)
        for _ in range(2):
            self.s.car('g')
        if not a or not b or b[0] == a[0]:
            ok('contour : la position du pointeur se lit au bandeau', False, '« %s »' % self.ligne())
            return False
        self.k2 = 440 / (b[0] - a[0])
        self.o2 = (100 - a[0] * self.k2, 100 + a[1] * self.k2)
        return True

    def ecran_de(self, p):
        """Un point (dixièmes) du plan z = 0 pendant P."""
        return int(round(self.o2[0] + p[0] / 10 * self.k2)), int(round(self.o2[1] - p[1] / 10 * self.k2))

    def commencer(self):
        self.s.car('p')
        self.s.b.images(12)
        return self.calibrer()

    def cliquer(self, p):
        x, y = self.ecran_de(p)
        self.s.clic(x, y)

    def taper_point(self, p):
        self.frapper(mm(p[0]))
        self.s.touche(TAB)
        self.frapper(mm(p[1]))
        self.s.touche(ENTREE)

    def nb_points(self, titre, n):
        rx = r'Contour\s+%d points?' % n
        self.s.attendre(lambda: re.search(rx, self.ligne()), 40)
        return self.s.juger(titre + ' : %d point(s)' % n, bool(re.search(rx, self.ligne())), 'vu « %s »' % self.ligne())

    def resultat_contour(self, pts):
        """Après la fermeture : le modèle reçoit la face."""
        vide = not self.faces
        r = ajouter(self.verts, self.faces, face_contour([list(p) for p in pts]))
        self.s.b.images(20)
        self.s.garer()
        if isinstance(r, str):
            return r
        self.poser(*r)
        self.vue = self.vue_depart() if vide else self.vue
        if not vide:
            self.depart()
        return None

    def contour(self, pts, taper=False, finir='entree'):
        if not self.commencer():
            return 'illisible'
        for p in pts:
            self.taper_point(p) if taper else self.cliquer(p)
        if finir == 'entree':
            self.s.touche(ENTREE)
        else:
            self.cliquer(pts[0])
        return self.resultat_contour(pts)


L_PTS = [(-200, -200), (200, -200), (200, 0), (0, 0), (0, 200), (-200, 200)]
U_PTS = [(-200, -200), (200, -200), (200, 200), (100, 200), (100, -100), (-100, -100), (-100, 200), (-200, 200)]
CARRE_PTS = [(-150, -150), (150, -150), (150, 150), (-150, 150)]


def utiles(verts, faces):
    """Les sommets dont une face se sert : eux seuls cadrent la vue (rapport 14)."""
    return [verts[i] for i in sorted({i for q in faces for i in q})] or verts


def piece_attendue():
    """Le contour et le contour rentré de 4 mm, lus dans apps/modele/objets.py (dixièmes)."""
    ns = {}
    exec(open(PIECE_PY).read().split('def ecrit')[0], ns)
    return [list(p) for p in ns['C']], [list(p) for p in ns['rentre'](ns['C'], 40)]


# ======================================================================== les groupes
def g_modele():
    """Le modèle Python seul."""
    v, f = forme_boite(201, 200, 200)
    ok('boîte 20,1 : de -10,0 à 10,1', (min(q[0] for q in v), max(q[0] for q in v)) == (-100, 101))
    ok('boîte : 8 sommets, 6 faces vers le dehors, fermée', len(v) == 8 and len(f) == 6 and ferme(f) and all(np.dot(normale(v, q), np.mean([v[i] for i in q], 0)) > 0 for q in f))
    v, f = forme_cylindre(16, 100, 200)
    ok('cylindre 16 : 32 sommets, 18 faces, fermé', (len(v), len(f)) == (32, 18) and ferme(f) and [100, 0, -100] in v)

    def dehors(v, f):                                   # volume signé positif : faces vues de dehors dans le sens direct
        return sum(np.linalg.det(np.array([v[q[0]], v[q[m]], v[q[m + 1]]], float)) for q in f for m in range(1, len(q) - 1)) > 0
    vc, fc = face_contour([list(p) for p in L_PTS[::-1]])
    ok('contour dans le sens horaire : la face regarde vers nous', normale(vc, fc[0])[2] > 0.99)
    for d in (140, -140):
        v2, f2, sel = extruder(vc, fc, [0], d)
        ok('contour extrudé de %d : 12 sommets, 8 faces, fermé, volume positif' % d, (len(v2), len(f2), len(sel)) == (12, 8, 6) and ferme(f2) and dehors(v2, f2))
    v, f = forme_boite(200, 200, 200)
    r = extruder(v, f, [0, 4], 100)
    ok('deux faces voisines : 14 sommets, 12 faces, fermé, sans cloison', (len(r[0]), len(r[1])) == (14, 12) and ferme(r[1]))
    ok('deux faces voisines : moyenne des directions', sorted(map(tuple, r[0]))[-1] == (100, 171, 171), sorted(map(tuple, r[0]))[-1])
    ok('tout choisi : refus', extruder(v, f, list(range(6)), 10) == 'tout l\'objet est choisi')
    r = chanfrein(v, f, 0, 30)
    ok('chanfrein d\'une boîte : 12 sommets, 10 faces, fermé', (len(r[0]), len(r[1])) == (12, 10) and ferme(r[1]) and dehors(r[0], r[1]) and [-70, -70, 100] in r[0] and [-100, -100, 70] in r[0])
    ok('chanfrein trop large', chanfrein(v, f, 0, 110) == 'largeur trop grande')
    v2, f2, _ = extruder(v, f, [0], 50)
    top = next(k for k, q in enumerate(f2) if len(q) == 4 and normale(v2, q)[1] > 0.99 and max(v2[i][2] for i in q) == 100)
    ok('coin à deux arêtes de côté : refusé', chanfrein(v2, f2, top, 10) == 'ce chanfrein n\'est pas possible ici')
    ok('profondeur qui atteint le bout : refusée', chanfrein(v2, f2, 0, 50) == 'largeur trop grande' and not isinstance(chanfrein(v2, f2, 0, 49), str))
    ok('contour seul : pas de chanfrein', chanfrein(vc, fc, 0, 10) == 'ce chanfrein n\'est pas possible ici')
    s = supprimer(v, f, {0})
    ok('supprimer un sommet : 3 faces, 7 sommets', (len(s[0]), len(s[1])) == (7, 3))
    ok('supprimer une face : 8 sommets, 5 faces', tuple(map(len, supprimer(v, f, set(f[0]))[:2])) == (8, 5))
    ok('trait qui en coupe un autre', not simple([(0, 0), (10, 0), (0, 10), (10, 10)]) and simple(U_PTS) and simple(L_PTS))
    C, I = piece_attendue()
    v, f = face_contour(C)
    v, f, sel = extruder(v, f, [0], 140)
    v, f, sel = chanfrein(v, f, choisies(f, sel)[0], 40)
    v, f, sel = chanfrein(v, f, next(k for k, q in enumerate(f) if normale(v, q)[2] < -0.99), 40)
    att = sorted([x, y, z] for P, z in ((I, 0), (C, 40), (C, 100), (I, 140)) for x, y in P)
    ecart = max(max(abs(a - b) for a, b in zip(p, q)) for p, q in zip(sorted(v), att))
    ok('pièce : 64 sommets, 112 arêtes, 50 faces, fermé, cotes de PIECE.OBJ à 0,1 près', (len(v), len(aretes(f)), len(f)) == (64, 112, 50) and ferme(f) and ecart <= 1, 'écart %d' % ecart)


def g_boite():
    e = Createur('boite', {'CUBE.OBJ': CUBE})
    e.s.car('b')
    e.contient('B depuis la liste : la saisie remplie', r'Boîte\s+X 20,0_\s+Y 20,0\s+Z 20,0 mm')
    e.s.touche(TAB)
    e.contient('Tab : la valeur suivante est active', r'X 20,0\s+Y 20,0_\s+Z 20,0')
    e.champ('12,5')
    e.contient('taper remplace la valeur', r'Y 12,5_')
    e.s.car('1')
    e.s.touche(RETOUR)
    e.s.touche(ECHAP)
    e.s.juger('Échap abandonne la saisie', 'Boîte' not in e.ligne(), e.ligne())
    e.neuf()
    e.s.juger('N : titre « Modele - SANS NOM »', e.s.titre_est('SANS NOM'))
    e.etat('objet vide')
    ok('boîte de départ', e.boite() is None)
    e.verif('la boîte est choisie')
    e.voir('boîte dans un objet vide : vue de départ')
    e.etat('boîte 20 x 20 x 20')
    e.neuf()
    e.boite(201, 75, 999)
    e.verif('20,1 x 7,5 x 99,9 : le dixième en trop du côté positif')
    e.etat('boîte 20,1 x 7,5 x 99,9')
    e.s.car('b')
    e.contient('à chaque fois les valeurs de départ', r'X 20,0_\s+Y 20,0\s+Z 20,0')
    e.champ('0')
    e.s.touche(ENTREE)
    e.message('cote nulle', 'de 0,1 à 999,9 mm')
    e.contient('valeur hors limites : la saisie reste ouverte', r'Boîte')
    e.champ('0,1')
    e.contient('le message s\'efface à la touche suivante', r'X 0,1_')
    e.s.juger('message effacé', 'de 0,1' not in e.lignes()[1], e.lignes()[1])
    e.s.touche(ENTREE)
    e.s.b.images(12)
    e.poser(*ajouter(e.verts, e.faces, forme_boite(1, 200, 200)))
    e.depart()
    e.etat('deux boîtes, sans soudure (la seconde de 0,1 de large)')
    # la nouvelle forme s'ajoute, en gris ; le gauche est ignoré pendant la saisie
    e.neuf()
    e.boite()
    e.bouger_forme(0, 300)
    e.boite(100, 100, 100)
    e.verif('la seconde boîte, seule, est choisie')
    e.etat('boîte déplacée plus une boîte')
    e.fil(False)
    e.depart()
    p = e.vue.ecran(e.verts)
    c = [B.rvb(e.s.vue()[int(y), int(x)]) for x, y in (p[q, :2].mean(0) for q in e.faces[6:] if B.normale_z(p, q) > 0.5)]
    e.s.juger('forme neuve en gris', c and all(max(q) - min(q) <= 24 for q in c), c)
    e.s.car('b')
    avant = e.s.vue()
    e.s.clic(60, 60)
    e.s.garer()
    e.s.juger('clic gauche ignoré pendant la saisie', (e.s.vue() == avant).all() and 'Boîte' in e.ligne(), e.ligne())
    e.s.glisser(2, 60, 0)
    e.s.juger('le bouton droit bouge la vue pendant la saisie', (e.s.vue() != avant).any())
    e.s.touche(ECHAP)
    # boîte ouverte sur un fichier, et la plus grande cote
    e.ouvrir('CUBE.OBJ')
    e.boite(400, 50, 50)
    e.etat('une boîte ajoutée au fichier', 'CUBE.OBJ')
    e.neuf()
    e.boite(9999, 9999, 9999)
    e.verif('cote 999,9 acceptée')
    e.etat('boîte de 999,9')


def g_cylindre():
    e = Createur('cylindre')
    e.neuf()
    e.s.car('c')
    e.contient('C : la saisie remplie', r'Cylindre\s+côtés 16_\s+rayon 10,0\s+hauteur 20,0 mm')
    e.s.touche(TAB)
    e.contient('Tab : le rayon', r'côtés 16\s+rayon 10,0_')
    e.s.touche(ECHAP)
    e.compte('Échap : rien de créé')
    for n, r, h in ((16, 100, 200), (3, 150, 75), (64, 250, 50), (7, 125, 101)):
        e.neuf()
        ok('cylindre %d côtés' % n, e.cylindre(n, r, h) is None)
        e.verif('cylindre %d : choisi, centre à 0,1 près' % n, 1)
        e.etat('cylindre %d côtés, rayon %s, hauteur %s' % (n, mm(r), mm(h)))
    e.neuf()
    for n in ('2', '65'):
        e.s.car('c')
        e.champ(n)
        e.s.touche(ENTREE)
        e.message('%s côtés' % n, 'de 3 à 64 côtés')
        e.contient('%s côtés : la saisie reste' % n, r'Cylindre')
        e.s.touche(ECHAP)
        e.compte('%s côtés : rien de créé' % n)
    for champ, quoi in ((1, 'rayon'), (2, 'hauteur')):
        e.s.car('c')
        for _ in range(champ):
            e.s.touche(TAB)
        e.champ('0')
        e.s.touche(ENTREE)
        e.message('%s nul' % quoi, 'de 0,1 à 999,9 mm')
        e.s.touche(ECHAP)


def g_extruder():
    e = Createur('extruder')
    e.neuf()
    e.s.car('e')
    e.message('E sans rien', 'choisis d\'abord une face')
    e.boite()
    e.vider()
    e.s.car('e')
    e.message('E sans sélection', 'choisis d\'abord une face')
    e.tout()
    e.s.car('e')
    e.message('E sur tout l\'objet', 'tout l\'objet est choisi')
    e.etat('après les refus')
    # une face, valeur positive puis négative
    for d, quoi in ((50, 'sortie de 5 mm'), (-30, 'creusée de 3 mm')):
        e.neuf()
        e.boite()
        e.prendre([e.face_vers((0, 0, 1))])
        e.s.car('e')
        e.contient('E : la ligne d\'extrusion', r'Extruder\s+\+0,0 mm\s+grille 1 mm')
        u = e.axe_e()
        z = e.s.vue()
        fin = np.round(e.vue.ecran([centre(e.verts, e.sel)])[0, :2] + 60 * u).astype(int)
        e.s.juger('une flèche jaune de %.0f px, et elle seule' % (60 * np.linalg.norm(u)), dil(z == JAUNE, 3)[fin[1], fin[0]] and not np.isin(z, COUL).any(),
                  'jaune %s ; autres %s ; bout attendu %s' % (boite(z == JAUNE), boite(np.isin(z, COUL)), fin))
        e.frapper(mm(d))
        e.contient('la saisie', r'Extruder\s+%s(,0)?_' % ('-3' if d < 0 else '5'))
        e.s.touche(ENTREE)
        e.s.b.images(12)
        e.poser(*extruder(e.verts, e.faces, choisies(e.faces, e.sel), d))
        e.vue.recentrer(utiles(e.verts, e.faces))
        e.voir('face ' + quoi + ' : le reste ne bouge pas')
        e.verif('face ' + quoi + ' : la face avancée reste choisie')
        e.s.b.images(5)
        e.s.juger('après : les flèches X, Y, Z reviennent', np.isin(e.s.vue(), COUL).any() and not (e.s.vue() == JAUNE).any())
        e.etat('face ' + quoi)
    # deux faces voisines
    e.neuf()
    e.boite()
    if e.prendre([e.face_vers((0, 0, 1)), e.face_vers((0, 1, 0))]):
        e.verif('deux faces voisines choisies')
        e.extrusion(100)
        e.verif('deux faces ensemble, dans la direction moyenne', 1)
        e.etat('deux faces voisines extrudées de 10')
    # tirage : Échap, retour à zéro, tirage réel
    e.neuf()
    e.boite()
    e.prendre([e.face_vers((0, 0, 1))])
    e.s.car('e')
    e.tirer_e(60, lacher=False)
    e.contient('pendant le tirage', r'Extruder\s+\+6,0 mm')
    e.s.touche(ECHAP)
    e.s.b.images(8)
    e.lacher()
    e.s.juger('Échap pendant un tirage d\'extrusion', 'Extruder' not in e.ligne() or '+0,0' in e.ligne(), e.ligne())
    e.compte('extrusion annulée par Échap : rien de créé')
    e.prendre([e.face_vers((0, 0, 1))])
    e.s.car('e')
    e.tirer_e(60, lacher=False)
    p = np.round(e.prise_e(e.axe_e()))
    e.s.vers(int(p[0]), int(p[1]), 1)
    e.s.b.images(10)
    e.contient('retour à zéro pendant le tirage', r'Extruder\s+[+-]?0,0 mm')
    e.lacher()
    e.contient('lâché à zéro : on reste dans E', r'Extruder\s+[+-]?0,0 mm')
    e.tirer_e(40)
    e.poser(*extruder(e.verts, e.faces, choisies(e.faces, e.sel), 40))
    e.vue.recentrer(utiles(e.verts, e.faces))
    e.voir('tirage de 4 mm : le reste ne bouge pas')
    e.verif('tirage de 4 mm : face avancée choisie')
    e.etat('après un tirage d\'extrusion')
    e.neuf()
    e.boite()
    e.prendre([e.face_vers((0, 0, 1))])
    e.extrusion(0)
    e.compte('valeur 0 : rien n\'est créé')
    e.prendre([e.face_vers((0, 0, 1))])
    e.s.car('e')
    e.frapper('7')
    e.s.touche(ECHAP)
    e.s.touche(ECHAP)
    e.compte('valeur tapée abandonnée par Échap')
    e.prendre([e.face_vers((0, 0, 1))])
    e.s.car('e')
    for c in 'bcpkxna':
        e.s.car(c)
    e.contient('les autres touches d\'édition sont sans effet', r'Extruder')
    e.s.touche(ECHAP)
    e.compte('après ces touches')
    # contour extrudé vers l'arrière : les faces doivent rester tournées vers le dehors
    for d in (100, -100):
        e.neuf()
        e.contour(L_PTS)
        e.verif('contour choisi après la fermeture')
        e.extrusion(d)
        e.etat('contour extrudé de %s' % mm(d))
        e.fil(False)
        e.depart()
        p = e.vue.ecran(e.verts)
        vues = [f for f in e.faces if B.normale_z(p, f) > 0.02]
        e.s.b.images(10)
        z = e.s.vue()
        trop = (z == NOIR) & ~dil(masque(p, aretes(vues)))
        r, det = B.ecart(z != FOND, masque(p, polygones=vues))
        e.s.juger('contour extrudé de %s, opaque : faces vers le dehors' % mm(d), r and trop.sum() <= 3, '%s ; %d px noirs d\'arêtes cachées' % (det, trop.sum()))


def g_chanfrein():
    e = Createur('chanfrein')
    e.neuf()
    e.s.car('k')
    e.message('K sans rien', 'choisis une seule face')
    e.boite()
    e.tout() if not e.sel else None
    e.s.car('k')
    e.message('K sur six faces', 'choisis une seule face')
    e.prendre([e.face_vers((0, 0, 1))])
    e.s.car('k')
    e.contient('K : la saisie', r'Chanfrein\s+largeur 1,0_ mm')
    e.s.touche(ECHAP)
    e.compte('Échap : rien')
    e.prendre([e.face_vers((0, 0, 1))])
    e.saisir('k', [None])
    e.poser(*chanfrein(e.verts, e.faces, choisies(e.faces, e.sel)[0], 10))
    e.vue.recentrer(utiles(e.verts, e.faces))
    e.voir('chanfrein de 1 mm (valeur de départ) : le reste ne bouge pas')
    e.verif('la face rentrée est choisie')
    e.etat('chanfrein de 1 mm')
    for quoi, d in (('trop large', 110), ('plus profond que les côtés', 200), ('nul', 0)):
        e.neuf()
        e.boite()
        e.prendre([e.face_vers((0, 0, 1))])
        e.saisir('k', [mm(d)])
        e.message('chanfrein ' + quoi, 'de 0,1 à 999,9 mm' if d == 0 else 'largeur trop grande')
        e.s.touche(ECHAP)
        e.etat('chanfrein %s : objet inchangé' % quoi)
    # profondeur qui atteint le bout d'une arête de côté, et coin à deux arêtes de côté
    e.neuf()
    e.boite()
    e.prendre([e.face_vers((0, 0, 1))])
    e.extrusion(30)
    e.saisir('k', ['3'])
    e.message('profondeur égale à l\'arête de côté', 'largeur trop grande')
    e.s.touche(ECHAP)
    e.compte('objet inchangé')
    top = next(k for k, f in enumerate(e.faces) if normale(e.verts, f)[1] > 0.99 and max(e.verts[i][2] for i in f) == 100)
    if e.prendre([top]):
        e.saisir('k', ['1'])
        e.message('coin à deux arêtes de côté', 'ce chanfrein n\'est pas possible ici')
        e.s.touche(ECHAP)
        e.etat('objet inchangé')
    # côtés non perpendiculaires : chanfreiner deux fois la même face
    e.neuf()
    e.boite()
    e.prendre([e.face_vers((0, 0, 1))])
    e.chanfreiner(30)
    e.saisir('k', ['1'])
    e.message('côtés à 45°', 'ce chanfrein n\'est pas possible ici')
    e.s.touche(ECHAP)
    e.compte('objet inchangé')
    # un contour seul, puis un contour à coins rentrants
    for nom, pts in (('en L', L_PTS), ('en U', U_PTS)):
        e.neuf()
        e.contour(pts)
        e.saisir('k', ['1'])
        e.message('contour seul (aucune arête de côté)', 'ce chanfrein n\'est pas possible ici')
        e.s.touche(ECHAP)
        e.extrusion(140)
        ok('chanfrein du prisme ' + nom, e.chanfreiner(40) is None)
        e.verif('prisme %s : face rentrée choisie' % nom)
        e.etat('prisme %s (coins rentrants), chanfrein de 4' % nom)
    e.neuf()
    e.contour(U_PTS)
    e.extrusion(140)
    e.saisir('k', ['6'])
    e.message('U aux branches de 10 mm, chanfrein de 6 : le contour se coupe', 'largeur trop grande')
    e.s.touche(ECHAP)
    e.etat('objet inchangé')


def g_supprimer():
    e = Createur('supprimer')
    e.neuf()
    e.s.car('x')
    e.message('X sans sélection', 'choisis d\'abord quelque chose')
    for quoi, hid in (('une face (X)', None), ('une face (Suppr)', SUPPR)):
        e.neuf()
        e.boite()
        e.prendre([e.face_vers((0, 0, 1))])
        e.oter(hid)
        e.s.juger('supprimer %s : plus de sélection' % quoi, e.lu() is None, e.ligne())
        e.voir('supprimer %s : le reste ne bouge pas' % quoi)
        e.etat('supprimer ' + quoi)
    for quoi, n in (('un sommet', 1), ('une arête', 2)):
        e.neuf()
        e.boite()
        e.vider()
        f = e.faces[e.face_vers((0, 0, 1))]
        p = e.vue.ecran(e.verts)
        pt = p[f[:n], :2].mean(0)
        e.clic(pt)
        e.choisir(set(f[:n]))
        e.verif(quoi + ' choisi')
        e.oter()
        e.etat('supprimer %s : les faces qui le touchent' % quoi)
    e.neuf()
    e.boite()
    e.tout() if not e.sel else None
    e.oter()
    e.etat('supprimer tout : objet vide')
    e.boite()
    e.verif('une forme dans l\'objet vidé')
    e.voir('objet vidé puis boîte : vue de départ')


def g_contour():
    e = Createur('contour', {'CUBE.OBJ': CUBE})
    e.s.car('p')
    e.contient('P depuis la liste', r'Contour\s+0 points?\s+X\s+-?\d+,\d\s+Y\s+-?\d+,\d mm\s+grille 1 mm')
    e.s.touche(ECHAP)
    e.neuf()
    if not e.commencer():
        return
    for n, p in enumerate(CARRE_PTS[:3]):
        e.cliquer(p)
        e.nb_points('clic', n + 1)
    x, y = e.ecran_de((0, 0))
    e.s.vers(x, y)
    e.s.b.images(8)
    z = e.s.vue()

    def autour(p):
        x, y = e.ecran_de(p)
        return [B.rvb(c) for c in z[y - 1:y + 2, x - 1:x + 2].ravel()]
    e.s.juger('le premier point est un carré vert', all(c[1] > c[0] and c[1] > c[2] for c in autour(CARRE_PTS[0])), autour(CARRE_PTS[0])[4])
    e.s.juger('les autres sont des carrés oranges', all((z[y2 - 1:y2 + 2, x2 - 1:x2 + 2] == ORANGE).all() for x2, y2 in map(e.ecran_de, CARRE_PTS[1:3])))
    x1, y1 = e.ecran_de((0, -150))
    e.s.juger('trait noir entre les points', (z[y1 - 2:y1 + 3, x1] == NOIR).any())
    xa, ya = e.ecran_de((75, 75))
    c = z[ya - 2:ya + 3, xa - 2:xa + 3]
    gris = [v for v in np.unique(c) if v not in (FOND, NOIR) and max(B.rvb(v)) - min(B.rvb(v)) <= 24]
    e.s.juger('trait gris vers le pointeur', bool(gris), [hex(v) for v in np.unique(c)])
    m = e.pointeur_mm(*e.ecran_de((70, 40)))
    e.s.juger('le bandeau suit le pointeur, sur la grille', m == (7.0, 4.0), m)
    e.s.touche(RETOUR)
    e.nb_points('Retour arrière', 2)
    e.s.touche(ECHAP)
    e.compte('Échap abandonne tout')
    # les refus
    e.neuf()
    e.commencer()
    e.cliquer(CARRE_PTS[0])
    e.cliquer(CARRE_PTS[1])
    e.s.touche(ENTREE)
    e.message('Entrée à 2 points', 'il faut au moins 3 points')
    e.cliquer(CARRE_PTS[1])
    e.message('point déjà posé (clic)', 'point déjà posé')
    e.taper_point(CARRE_PTS[0])
    e.message('point déjà posé (tapé)', 'point déjà posé')
    e.s.touche(ECHAP)
    e.commencer()
    for p in ((-150, -150), (150, -150), (150, 150)):
        e.cliquer(p)
    e.cliquer((0, -250))
    e.message('trait qui coupe le premier', 'ce trait en coupe un autre')
    e.nb_points('le point refusé n\'est pas posé', 3)
    e.s.touche(ECHAP)
    e.commencer()                                        # le trait de fermeture coupe
    for p in ((0, 0), (200, 0), (200, 200), (300, 100)):
        e.cliquer(p)
    e.s.touche(ENTREE)
    e.message('la fermeture coupe un trait', 'ce trait en coupe un autre')
    e.nb_points('le contour reste ouvert', 4)
    e.s.touche(ECHAP)
    e.compte('après les refus : rien')
    # fermer par clic, sens horaire, points exacts
    for quoi, pts, taper, finir in (('fermé sur le premier point', CARRE_PTS, False, 'clic'), ('sens horaire', L_PTS[::-1], False, 'entree'),
                                    ('points exacts tapés', [(-164, -88), (164, -88), (22, 233)], True, 'entree'), ('en U', U_PTS, False, 'entree')):
        e.neuf()
        ok('contour ' + quoi, e.contour(pts, taper, finir) is None)
        e.verif('contour %s : la face est choisie' % quoi)
        e.etat('contour ' + quoi)
        e.fil(False)
        e.depart()
        p = e.vue.ecran(e.verts)
        r, d = B.ecart(e.s.vue() != FOND, masque(p, polygones=e.faces))
        e.s.juger('contour %s : la face regarde vers nous (visible en opaque)' % quoi, r, d)
    # 64 points, pas 65
    cercle = [(round(400 * math.cos(2 * math.pi * i / 64)), round(400 * math.sin(2 * math.pi * i / 64))) for i in range(64)]
    e.neuf()
    e.commencer()
    for p in cercle:
        e.taper_point(p)
    e.nb_points('64 points', 64)
    e.taper_point((0, 0))
    e.message('65e point', '64 points au plus')
    e.s.touche(ENTREE)
    ok('64 points acceptés', e.resultat_contour(cercle) is None)
    e.etat('contour de 64 points')
    # la vue : de face, puis celle d'avant ; molette et milieu marchent, pas la rotation
    e.ouvrir('CUBE.OBJ')
    e.fil()
    tourner(e, 2, 1)
    e.s.car('+')
    e.s.glisser(4, 30, 20)
    e.s.garer()                                      # le pointeur est dessiné dans l'image
    e.s.b.images(10)
    avant = e.s.vue()
    for quoi in ('sans rien faire', 'après molette, milieu et droit'):
        if not e.commencer():
            return
        if quoi != 'sans rien faire':
            a = e.pointeur_mm(320, 222)
            e.s.molette(2)
            b = e.pointeur_mm(500, 222)
            e.calibrer()
            k1 = e.k2
            e.s.molette(1)
            e.calibrer()
            e.s.juger('molette pendant le contour : un cran de zoom', abs(e.k2 / k1 - 2 ** 0.25) < 0.03, 'échelle %.3f puis %.3f (%s %s)' % (k1, e.k2, a, b))
            o = e.o2
            e.s.glisser(4, 50, -30, depart=(320, 222))
            e.calibrer()
            e.s.juger('milieu pendant le contour : déplace', abs(e.o2[0] - o[0] - 50) <= 3 and abs(e.o2[1] - o[1] + 30) <= 3, 'origine %s puis %s' % (o, e.o2))
            e.s.garer()
            z = e.s.vue()
            e.s.glisser(2, 60, 40)
            e.s.juger('bouton droit pendant le contour : pas de rotation', (e.s.vue() == z).mean() > 0.999, boite(e.s.vue() != z))
            e.nb_points('milieu, droit et molette ne posent pas de point', 0)
        e.s.touche(ECHAP)
        e.s.garer()
        e.s.b.images(10)
        e.s.juger('abandon %s : la vue d\'avant revient' % quoi, (e.s.vue() == avant).all(), boite(e.s.vue() != avant))
    e.compte('objet inchangé', 'CUBE.OBJ')
    ok('contour sur un objet ouvert', e.contour([(150, 150), (350, 150), (350, 350)], taper=True) is None)
    e.etat('un contour ajouté au cube', 'CUBE.OBJ')


def fichier_plein(nv, faces):
    """nv sommets (grille) et les faces données."""
    return ([((i % 16) * 2, (i // 16) * 2, 0) for i in range(nv)], faces)


def g_limites():
    cerc = [(round(30 * math.cos(2 * math.pi * i / 64), 1), round(30 * math.sin(2 * math.pi * i / 64), 1), 0) for i in range(64)]
    tri = [[0, 1, 16]]
    tris = [t for j in range(17) for i in range(15) for a in [i + 16 * j] for t in ([a, a + 1, a + 16], [a + 1, a + 17, a + 16])]
    haut = ([(-5, -5, 990), (5, -5, 990), (5, 5, 990), (-5, 5, 990), (0, 0, 985)], [[0, 1, 2, 3], [1, 0, 4], [2, 1, 4], [3, 2, 4], [0, 3, 4]])
    objets = {'S504.OBJ': fichier_plein(504, tri), 'S505.OBJ': fichier_plein(505, tri), 'F506.OBJ': fichier_plein(288, tris[:506]),
              'F507.OBJ': fichier_plein(288, tris[:507]), 'C2024.OBJ': (cerc, [list(range(64))] * 31 + [list(range(40))]),
              'C2025.OBJ': (cerc, [list(range(64))] * 31 + [list(range(41))]), 'CUBE.OBJ': CUBE, 'HAUT.OBJ': haut}
    e = Createur('limites', objets)
    for nom, msg in (('S504', None), ('S505', 'trop de sommets'), ('F506', None), ('F507', 'trop de faces'), ('C2024', None), ('C2025', 'trop de coins')):
        e.ouvrir(nom + '.OBJ')
        r = e.boite()
        ok('%s : le modèle donne %s' % (nom, msg), r == msg, r)
        if msg:
            e.message(nom + ' plus une boîte', msg)
            e.s.touche(ECHAP)
            e.compte(nom + ' : objet inchangé', nom + '.OBJ')
        else:
            e.etat(nom + ' plus une boîte : accepté', nom + '.OBJ')
            r = e.boite()
            e.message(nom + ' plus deux boîtes', r)
            e.s.touche(ECHAP)
            e.compte(nom + ' : la seconde refusée en entier', nom + '.OBJ')
    e.neuf()
    e.cylindre(64)
    e.bouger_forme(0, 300)
    e.cylindre(64)
    e.bouger_forme(0, -300)
    e.compte('deux cylindres de 64 côtés : 256 sommets')
    e.cylindre(64)
    e.bouger_forme(0, 600)
    e.cylindre(64)
    e.compte('quatre cylindres de 64 côtés : 512 sommets')
    for outil, quoi in (('b', 'boîte'), ('c', 'cylindre')):
        e.saisir(outil, [None])
        e.message('%s au-delà de 512 sommets' % quoi, 'trop de sommets')
        e.s.touche(ECHAP)
    e.commencer()
    for p in CARRE_PTS[:3]:
        e.cliquer(p)
    e.s.touche(ENTREE)
    e.message('contour au-delà de 512 sommets', 'trop de sommets')
    e.s.touche(ECHAP)
    e.etat('512 sommets : inchangé')
    if e.prendre([e.face_vers((0, 0, 1), (1, 0, 0))]):
        e.extrusion(10)
        e.message('extrusion au-delà de 512 sommets', 'trop de sommets')
        e.s.touche(ECHAP)
        e.compte('inchangé')
    e.ouvrir('HAUT.OBJ')
    base = e.face_vers((0, 0, 1))
    e.fil()
    if e.prendre([base]):
        e.extrusion(100)
        e.message('extrusion de 10 à z = 990', 'au-delà de 999,9 mm')
        e.s.touche(ECHAP)
        e.etat('inchangé', 'HAUT.OBJ')
    if e.prendre([base]):
        ok('extrusion de 9,9 : acceptée', e.extrusion(99) is None)
        e.etat('jusqu\'à 999,9 exactement', 'HAUT.OBJ')


def g_annuler():
    e = Createur('annuler', {'CUBE.OBJ': CUBE})

    def aller_retour(quoi, nom='SANS NOM'):
        e.etat(quoi, nom)
        e.annuler()
        e.etat('Ctrl+Z après ' + quoi, nom)
        e.annuler(True)
        e.etat('Ctrl+Y après ' + quoi, nom)
    e.neuf()
    e.boite()
    e.annuler()
    e.s.juger('Ctrl+Z qui change les nombres vide la sélection', e.lu() is None, e.ligne())
    e.annuler(True)
    e.s.juger('Ctrl+Y aussi', e.lu() is None, e.ligne())
    aller_retour('la boîte')
    e.tout()                                             # la sélection a été vidée
    e.bouger_forme(0, 300)
    e.cylindre(8)
    aller_retour('le cylindre')
    e.prendre([e.face_vers((0, 0, 1), (1, 0, 0))])
    e.extrusion(50)
    aller_retour('l\'extrusion')
    e.prendre([e.face_vers((0, 0, 1), (1, 0, 0))])
    e.chanfreiner(20)
    aller_retour('le chanfrein')
    e.prendre([e.face_vers((0, 0, 1), (1, 0, 0))])
    e.oter()
    aller_retour('la suppression')
    e.contour([(-100, 150), (100, 150), (0, 300)])
    aller_retour('le contour')
    # tout remonter : un niveau par opération
    while e.fait:
        e.annuler()
    e.etat('tout annulé : objet vide')
    e.annuler()
    e.etat('plus rien à annuler')
    while e.refait:
        e.annuler(True)
    e.etat('tout refait')
    e.vider()
    avant = copie(e.verts, e.faces)
    e.s.car('n')
    e.s.sans_garder()
    e.poser([], [], set())
    e.vue = e.vue_depart()
    e.etat('N')
    e.s.car('n')
    e.s.b.images(5)
    e.annuler()
    ok('N sur un objet vide n\'est pas un niveau (modèle)', (e.verts, e.faces) == avant)
    e.etat('Ctrl+Z après N (puis N sur vide) : l\'objet revient, nom SANS NOM')
    e.ouvrir('CUBE.OBJ')
    e.s.car('n')
    e.s.sans_garder()
    e.poser([], [], set())
    e.vue = e.vue_depart()
    e.annuler()
    e.etat('N sur un fichier puis Ctrl+Z : le nom reste SANS NOM')
    e.vider()
    e.s.car('o')
    e.s.juger('O garde son sens', e.s.attendre(e.s.liste_affichee, 60))


def g_piece():
    C, I = piece_attendue()
    e = Createur('piece')
    e.neuf()
    ok('contour de 16 points tapés', e.contour(C, taper=True) is None)
    e.verif('le contour', 1)
    e.etat('contour de la pièce')
    e.prendre([0])
    ok('extrusion de 14 mm', e.extrusion(140) is None)
    e.etat('pièce extrudée')
    e.prendre([e.face_vers((0, 0, 1))])
    ok('chanfrein de 4 mm devant', e.chanfreiner(40) is None)
    e.verif('devant : face rentrée choisie', 1)
    e.etat('chanfrein devant')
    ok('chanfrein derrière : une face à choisir', e.prendre([e.face_vers((0, 0, -1))]))
    ok('chanfrein de 4 mm derrière', e.chanfreiner(40) is None)
    e.verif('derrière : face rentrée choisie', 1)
    ok('modèle : 64 sommets, 112 arêtes, 50 faces', (len(e.verts), len(aretes(e.faces)), len(e.faces)) == (64, 112, 50) and ferme(e.faces))
    e.etat('la pièce de référence')
    e.tout()
    e.verif('pièce : centre de tout (z = 7)', 1)
    att = [list((x, y, z)) for P, z in ((I, 0), (C, 40), (C, 100), (I, 140)) for x, y in P]
    e.vider()
    e.depart()
    vus = 0
    for i, v in enumerate(e.verts):
        if vus < 8 and choisi(e.verts, e.faces, e.vue, e.pos(i), False) == ({i}, True) and i % 3 == 0:
            e.vider()
            e.clic_sommet(i)
            e.verif('pièce : cotes du sommet %s à 0,1 près' % min(att, key=lambda q: sum(abs(a - b) for a, b in zip(q, v))), 1)
            vus += 1
    for t, na, nb in (('de face', 3, -1), ('de dos', 16, 0), ('de côté', -5, 2)):
        e.vider()
        e.depart()
        tourner(e, na, nb)
        e.voir('pièce vue ' + t)


def g_hasard():
    rnd = random.Random(1726)
    e = Createur('hasard')
    e.neuf()
    faits, x = [], -600

    def note(t):
        faits.append('%d:%s' % (len(faits), t))
        return ' | '.join(faits[-7:])
    for n in range(36):
        quoi = rnd.choice(['boite', 'cylindre', 'extruder', 'extruder', 'extruder', 'chanfrein', 'chanfrein', 'supprimer', 'annuler', 'annuler', 'refaire', 'contour'])
        if quoi in ('extruder', 'chanfrein', 'supprimer') and not e.faces:
            quoi = 'boite'
        if quoi in ('boite', 'cylindre', 'contour') and (len(e.verts) > 120 or x > 600):
            quoi = 'supprimer' if e.faces else 'annuler'
        suite = ''
        if quoi == 'boite':
            c = [rnd.choice([80, 100, 151, 200]) for _ in range(3)]
            suite = note('boîte %s puis X %d' % (c, x))
            e.boite(*c)
            e.bouger_forme(0, x)
            x += 300
        elif quoi == 'cylindre':
            c = rnd.choice([3, 5, 6, 8]), rnd.choice([60, 90]), rnd.choice([80, 150])
            suite = note('cylindre %s puis X %d' % (c, x))
            e.cylindre(*c)
            e.bouger_forme(0, x)
            x += 300
        elif quoi == 'contour':
            y = rnd.choice([150, 250])
            pts = [(x - 80, y), (x + 80, y), (x + rnd.choice([-40, 0, 40]), y + 120)]
            suite = note('contour %s' % pts)
            e.contour(pts, taper=True)
            x += 300
        elif quoi in ('annuler', 'refaire'):
            suite = note('Ctrl+' + 'ZY'[quoi == 'refaire'])
            e.annuler(quoi == 'refaire')
        else:
            k = rnd.randrange(len(e.faces))
            if not e.prendre([k]):
                continue
            if quoi == 'extruder':
                d = rnd.choice([30, 50, -20, 70])
                suite = note('extruder face %d de %s' % (k, mm(d)))
                r = e.extrusion(d)
            elif quoi == 'chanfrein':
                d = rnd.choice([10, 20, 25, 90])
                suite = note('chanfrein face %d de %s' % (k, mm(d)))
                r = e.chanfreiner(d)
            else:
                suite = note('supprimer face %d' % k)
                r = e.oter()
            if r:
                e.message('hasard %s' % faits[-1], r)
            e.s.touche(ECHAP)
        if not e.compte('hasard %s' % faits[-1]):
            print('     suite : ' + suite)
            break
        if e.faces:
            e.tout()
            if not e.verif('hasard %d : centre de tout' % n, 2):
                print('     suite : ' + suite)
                break
        if n % 6 == 5:
            e.montre('hasard après %d opérations (%s)' % (n + 1, faits[-1]))


GROUPES = dict(modele=g_modele, boite=g_boite, cylindre=g_cylindre, extruder=g_extruder, chanfrein=g_chanfrein, supprimer=g_supprimer,
               contour=g_contour, limites=g_limites, annuler=g_annuler, piece=g_piece, hasard=g_hasard)

if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] not in GROUPES:
        B.PROG = os.path.abspath(args.pop(0))
    inconnus = [a for a in args if a not in GROUPES]
    if inconnus:
        sys.exit('groupes inconnus : %s ; groupes : %s' % (inconnus, ' '.join(GROUPES)))
    for g in args or list(GROUPES):
        print('---- ' + g, flush=True)
        try:
            GROUPES[g]()
        except Exception as ex:          # noqa: BLE001  (un groupe qui casse n'arrête pas les autres)
            traceback.print_exc()
            ok('groupe %s interrompu' % g, False, ex)
    print('%d cas, ECHECS : %d' % (B.total, B.faux))
    sys.exit(1 if B.faux else 0)
