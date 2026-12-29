#!/usr/bin/env python3
"""banc_assembler.py : banc INDÉPENDANT de l'étape 5a de MODELE.IRX (L, Ctrl+D, T, M), écrit d'après les rapports 20, 19, 17, 15 et 14 seuls.

    python banc_assembler.py [MODELE.IRX] [groupe ...]
    groupes : interne morceau copie couleur miroir coutures limites annuler piece hasard
Le groupe « interne » essaie le modèle Python seul (sans émulateur). Positions en dixièmes de mm. Les points que le contrat ne fixe pas portent
« (choix du banc) » dans leur titre. Les couleurs sont relues dans le fichier enregistré ; None : couleur que le contrat ne dit pas."""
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
import banc_modele as B                  # noqa: E402
import banc_editer as E                  # noqa: E402
import banc_creer as C                   # noqa: E402
import banc_garder as G                  # noqa: E402
from banc_modele import BA, CUBE, ECHAP, ENTREE, MAJ, NOIR, aretes, ferme, chercher, ok  # noqa: E402
from banc_editer import CTRL  # noqa: E402
from banc_creer import normale, choisies, copie, forme_boite, ajouter, face_contour, extruder, chanfrein, limites, mm  # noqa: E402
from banc_garder import SIX, SEPT, lu_dix, attendu_texte, texte_de, meme_objet, analyser, canon, L2, PIECE  # noqa: E402

AIDE = 'E extruder  K chanfrein  M miroir  R tourner  S taille  T couleur  Ctrl+D X L'     # rapport 21 §6
T1, T2 = 'Couleur', '1 à 7, ou clic sur un nom     Échap : abandonner'
M1, M2 = 'Symétrie   miroir en X = 0, Y = 0 ou Z = 0', 'X, Y ou Z : l\'axe     Échap : abandonner'
UNE_FACE, QUELQUE = 'choisis d\'abord une face', 'choisis d\'abord quelque chose'
TRAVERSE, DANS = 'la sélection traverse le miroir', 'tout est dans le miroir'
DEMI = [(0, 588), (164, 588), (195, 560), (195, 325), (325, 258), (325, 192), (195, 129), (195, -560), (164, -588), (0, -588)]


# ======================================================================== le modèle des outils (rapport 20)
def morceau(faces, sel):
    """L : de face en face par les sommets communs (choix du banc)."""
    sel = set(sel)
    while True:
        plus = {i for f in faces if set(f) & sel for i in f} - sel
        if not plus:
            return sel
        sel |= plus


def copier(v, faces, coul, sel):
    """Ctrl+D. Rend (sommets, faces, couleurs, sélection) ou le message."""
    ks = choisies(faces, sel)
    if not ks:
        return UNE_FACE
    v2, f2 = copie(v, faces)
    neuf = {}
    for i in sorted({i for k in ks for i in faces[k]}):
        neuf[i] = len(v2)
        v2.append([v[i][0] + 100, v[i][1], v[i][2]])
    f2 += [[neuf[i] for i in faces[k]] for k in ks]
    return limites(v2, f2) or (v2, f2, list(coul) + [coul[k] for k in ks], set(neuf.values()))


def peindre(faces, coul, sel, c):
    """T. Rend les couleurs, ou le message."""
    ks = set(choisies(faces, sel))
    if not ks:
        return UNE_FACE
    return [c if k in ks else x for k, x in enumerate(coul)]


def aligne(v, q, i):
    """Le sommet i est-il au milieu d'une ligne droite dans la face q ?"""
    m = q.index(i)
    a, b = np.subtract(v[q[m - 1]], v[i]), np.subtract(v[q[(m + 1) % len(q)]], v[i])
    return not np.cross(a, b).any() and np.dot(a, b) < 0


def miroir(v, faces, coul, sel, axe):
    """M. Rend (sommets, faces, couleurs, sélection) ou le message. Choix du banc : « traverse » juge les sommets des faces choisies ;
    les cloisons sont déjà ôtées quand on compte ; seuls les sommets d'une arête fusionnée peuvent disparaître."""
    ks = choisies(faces, sel)
    if not ks:
        return UNE_FACE
    pts = {i for k in ks for i in faces[k]}
    if any(v[i][axe] > 0 for i in pts) and any(v[i][axe] < 0 for i in pts):
        return TRAVERSE
    if not any(v[i][axe] for i in pts):
        return DANS
    cloisons = {k for k in ks if not any(v[i][axe] for i in faces[k])}
    v2 = [list(q) for q in v]
    double = {}
    for i in sorted({i for k in ks if k not in cloisons for i in faces[k]}):
        if v[i][axe]:
            double[i] = len(v2)
            v2.append([-c if j == axe else c for j, c in enumerate(v[i])])
        else:
            double[i] = i
    reflets = {k: [double[i] for i in faces[k][::-1]] for k in ks if k not in cloisons}
    # le compte, avant la fusion (§6)
    avant = [q for k, q in enumerate(faces) if k not in cloisons] + list(reflets.values())
    refus = limites(v2, avant)
    if refus:
        return refus
    f2, c2, marquees, coutures = [], [], [], set()
    a_part = []
    for k, q in enumerate(faces):
        if k in cloisons:
            continue
        if k not in reflets:
            f2.append(list(q))
            c2.append(coul[k])
            continue
        sur = [i for i in q if not v[i][axe]]
        m = next((m for m in range(len(q)) if len(sur) == 2 and {q[m], q[(m + 1) % len(q)]} == set(sur)), None)
        if m is not None and len(q) <= 33 and abs(normale(v, q)[axe]) < math.sin(math.radians(1)):
            tour = q[m + 1:] + q[:m + 1]                     # commence en b, finit en a
            f2.append(tour + [double[i] for i in tour[1:-1]][::-1])
            coutures |= set(sur)
        else:
            f2.append(list(q))
            a_part.append((reflets[k], coul[k]))
        c2.append(coul[k])
        marquees.append(len(f2) - 1)
    for q, c in a_part:
        f2.append(q)
        c2.append(c)
        marquees.append(len(f2) - 1)
    for i in sorted(coutures):
        qs = [q for q in f2 if i in q]
        if qs and all(len(q) > 3 and aligne(v2, q, i) for q in qs):
            for q in qs:
                q.remove(i)
    avant_u = {i for q in faces for i in q}
    apres = {i for q in f2 for i in q}
    ote = avant_u - apres                                     # les sommets que l'outil a laissés sans face
    garde = [i for i in range(len(v2)) if i not in ote]
    n = {a: b for b, a in enumerate(garde)}
    f3 = [[n[i] for i in q] for q in f2]
    return [v2[i] for i in garde], f3, c2, {i for k in marquees for i in f3[k]}


def volume(v, f):
    return sum(np.linalg.det(np.array([v[q[0]], v[q[m]], v[q[m + 1]]], float)) for q in f for m in range(1, len(q) - 1)) / 6


def couleurs_justes(data, v, f, coul):
    """(juste ?, détail) : le fichier a les mêmes sommets et faces, et les couleurs connues du modèle."""
    r, d = meme_objet(data, v, f)
    if not r:
        return r, d
    w, g, cg = analyser(data)
    vu, att = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for q, c in zip(g, cg):
        vu[canon([tuple(w[i]) for i in q], '')][c] += 1
    for q, c in zip(f, coul):
        if c:
            att[canon([tuple(v[i]) for i in q], '')][c] += 1
    for k, x in att.items():
        if x - vu[k]:
            return False, 'face %s : attendu %s ; vu %s' % (k[0][:4], dict(x), dict(vu[k]))
    return True, ''


def cles(v, f):
    return [canon([tuple(v[i]) for i in q], '')[0] for q in f]


# ======================================================================== les fichiers d'essai
def plat(pts, axe=0):
    """Une face dans le plan z = 0, coins (x, y) en mm ; axe 1 : x et y échangés (la face est retournée pour regarder +z)."""
    v = [[int(round(10 * x)), int(round(10 * y)), 0] for x, y in pts]
    if axe == 1:
        v = [[y, x, z] for x, y, z in v][::-1]
    return texte_de(v, [list(range(len(v)))])


def demi_rond(n):
    """n coins, les deux bouts sur X = 0."""
    return [(0.0 if k in (0, n - 1) else round(30 * math.cos(-math.pi / 2 + math.pi * k / (n - 1)), 1),
             round(30 * math.sin(-math.pi / 2 + math.pi * k / (n - 1)), 1)) for k in range(n)]


COUTURES = {
    # nom : (fichier, sommets et faces après M X ; None : ce que dit le modèle)
    'PENCHE.OBJ': (texte_de([[0, 0, 0], [100, 0, 100], [100, 100, 100], [0, 100, 0]], [[0, 1, 2, 3]]), (6, 2)),
    'TRIANGLE.OBJ': (plat([(0, 0), (20, -10), (20, 10)]), (5, 2)),
    'ECART.OBJ': (plat([(0, 0), (20, 0), (20, 10), (0, 10), (5, 5)]), (8, 2)),
    'DEUX.OBJ': (plat([(0, 0), (10, 0), (10, 10), (0, 10)]), (4, 1)),
    'N33.OBJ': (plat(demi_rond(33)), (64, 1)),
    'N34.OBJ': (plat(demi_rond(34)), (66, 2)),
}
# A (z = 0) et B (y = 0) partagent l'arête du miroir
AB = texte_de([[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0], [100, 0, 100], [0, 0, 100]], [[0, 1, 2, 3], [1, 0, 5, 4]])
# A et un triangle B, dans y = 0, dont (0,0,0) est un coin : ce sommet reste
AT = texte_de([[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0], [100, 0, 100]], [[0, 1, 2, 3], [1, 0, 4]])
TROIS = plat([(0, 0), (10, 0), (10, 20), (0, 20), (0, 10)])


def rempli(nsom, faces, pts=None):
    """nsom sommets (x >= 0), dont ceux des faces ; les autres ne servent à rien."""
    v = [list(q) for q in (pts or [[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0]])]
    v += [[(i % 16) * 6 + 1, (i // 16) * 5, 0] for i in range(nsom - len(v))]
    return texte_de(v, faces)


QUAD = [0, 1, 2, 3]
ROND = [[int(round(300 * math.cos(2 * math.pi * i / 64))) + 400, int(round(300 * math.sin(2 * math.pi * i / 64))), 0] for i in range(64)]


# ======================================================================== la session
class Assembleur(G.Gardeur):
    """Gardeur, plus la couleur de chaque face (une liste par état, rangée par numéro d'état) et les quatre outils."""

    def __init__(self, nom, fichiers=None):
        self.couleurs = {0: []}
        self.no = 0
        super().__init__(nom, fichiers)

    @property
    def coul(self):
        return self.couleurs[self.ident]

    def poser(self, v, f, sel, niveau=True, coul=None):
        anciennes = dict(zip(cles(self.verts, self.faces), self.coul))
        avant = self.ident
        super().poser(v, f, sel, niveau)
        if coul is not None:
            self.couleurs[self.ident] = list(coul)
        elif self.ident != avant or not niveau:
            self.couleurs[self.ident] = [anciennes.get(k) for k in cles(v, f)]

    def deplacer(self, i, d, ids=None):
        c = list(self.coul)
        super().deplacer(i, d, ids)
        self.couleurs[self.ident] = c

    def charger_modele(self, nom, t):
        super().charger_modele(nom, t)
        self.couleurs[self.ident] = lu_dix(t)[2]

    def creer(self, forme, outil, valeurs):
        n = len(self.faces)
        r = super().creer(forme, outil, valeurs)
        if r is None:
            self.coul[n:] = ['gris'] * (len(self.faces) - n)
        return r

    def resultat_contour(self, pts):
        n = len(self.faces)
        r = super().resultat_contour(pts)
        if r is None:
            self.coul[n:] = ['gris'] * (len(self.faces) - n)
        return r

    # ---- petits gestes ----
    def neuf(self):
        """N ; à la question « a changé. Enregistrer ? », répond n (banc_garder, lui, la contrôle et n'y répond pas ici)."""
        self.vider()
        self.s.car('n')
        self.s.sans_garder()
        self.vide_neuf()
        self.fil()

    def ouvrir(self, nom, t=None):
        """Par la liste, en répondant n à la même question."""
        r = self.s.cliquer_nom(nom)
        self.s.sans_garder()
        r = r and self.s.attendre(lambda: self.s.titre_est(nom), 300)
        self.s.b.images(10)
        t = t if t is not None else self.fichiers[nom]
        self.charger_modele(nom, t.decode() if isinstance(t, bytes) else t)
        return self.s.juger('%s s\'ouvre, sans étoile' % nom, r, 'titre')

    def fichier_ouvert(self, nom):
        self.ouvrir(nom)
        self.fil()

    def placer(self, axe, d):
        """Déplace la sélection de d dixièmes puis désactive l'axe."""
        self.bouger_forme(axe, d)

    def tout_choisir(self):
        self.vider()
        self.tout()
        self.depart()

    def apres(self, titre):
        """La sélection (bandeau), puis les nombres et l'image."""
        self.verif(titre + ' : sélection après', 0)
        sel = set(self.sel)
        self.etat(titre, self.nom_())
        return sel

    # ---- les outils ----
    def l(self):
        self.s.car('l')
        self.s.b.images(10)
        if self.sel:
            self.sel = morceau(self.faces, self.sel)

    def _appliquer(self, r):
        v, f, c, sel = r
        self.poser(v, f, sel, coul=c)
        if self.verts and self.vue:
            self.vue.recentrer(C.utiles(self.verts, self.faces))

    def ctrl_d(self):
        self.s.b.touche(BA.hid_lettre('d'), (CTRL,))
        self.s.b.images(15)
        r = copier(self.verts, self.faces, self.coul, self.sel)
        if isinstance(r, str):
            return r
        self._appliquer(r)

    def m(self, axe):
        """M puis l'axe (0, 1, 2)."""
        self.s.car('m')
        self.s.b.images(10)
        if not choisies(self.faces, self.sel):
            return UNE_FACE
        self.s.car('xyz'[axe])
        self.s.b.images(30)
        r = miroir(self.verts, self.faces, self.coul, self.sel, axe)
        if isinstance(r, str):
            return r
        self._appliquer(r)

    def pastille(self, c):
        """(x, y) du nom et (x, y, couleur) du carré de la couleur c dans le bandeau ; None."""
        z = self.s.zone()
        p = chercher(z[444:480], c)
        if not p:
            return None
        x, y = int(p[0][0]), int(p[0][1]) + 444
        val, nb = np.unique(z[444:480], return_counts=True)
        fond = val[nb.argmax()]
        for xx in range(x - 1, max(x - 48, 0), -1):
            px = z[y + 8, xx]
            if px != fond and px != NOIR and z[y + 8, xx - 3] == px:
                return (x + 8, y + 8), (xx - 2, y + 8, int(px))
        return (x + 8, y + 8), None

    def t(self, c, moyen='chiffre'):
        """T puis la couleur c : 'chiffre' (sans Maj), 'maj', 'nom' ou 'carre'."""
        self.s.car('t')
        self.s.b.images(10)
        if not choisies(self.faces, self.sel):
            return UNE_FACE
        n = SEPT.index(c)
        if moyen in ('chiffre', 'maj'):
            self.s.b.touche(0x1E + n, (MAJ,) if moyen == 'maj' else ())
        else:
            p = self.pastille(c)
            if not p or (moyen == 'carre' and not p[1]):
                self.s.juger('%s : le %s se trouve dans le bandeau' % (c, moyen), False, self.lignes())
                self.s.touche(ECHAP)
                return 'introuvable'
            x, y = p[0] if moyen == 'nom' else p[1][:2]
            self.s.clic(x, y)
            self.s.garer()
        self.s.b.images(15)
        nouvelles = peindre(self.faces, self.coul, self.sel, c)
        if nouvelles != self.coul:                           # un niveau, sans changer la géométrie
            self.fait.append(copie(self.verts, self.faces))
            self.refait, self.ids_refait = [], []
            self.ids_fait.append(self.ident)
            self.ident = self._neuf_ident()
            self.couleurs[self.ident] = nouvelles
        self.sel = set()

    # ---- le fichier ----
    def sauver(self, titre, tol=0, couleurs=True):
        """Ctrl+S (un nom neuf pour SANS NOM) ; le fichier relu doit être le modèle."""
        self.vider()
        if self.objet is None:
            self.no += 1
            self.ctrl_s()
            self.s.b.images(15)
            self.nommer('s%d' % self.no)
            nom = 'S%d.OBJ' % self.no
        else:
            self.ctrl_s()
            nom = self.objet
        self.msg(titre, 'enregistré : ' + nom)
        self.sauve_modele(nom)
        data = self.s.fichier(nom)
        if couleurs and not tol:
            r, d = couleurs_justes(data, self.verts, self.faces, self.coul)
        else:
            r, d = meme_objet(data, self.verts, self.faces, None, tol)
        return ok(titre + ' : %s juste' % nom, r, d)


def dans_la_liste(e, gestes):
    e.s.car('o')
    r = e.s.attendre(e.s.liste_affichee, 60)
    for g in gestes:
        g()
    e.s.b.images(20)
    e.s.juger('dans la liste : L, Ctrl+D, T, M sans effet', r and e.s.liste_affichee() and e.lignes()[0] not in (M1,) and not e.lignes()[0].startswith(T1), e.lignes())
    e.s.touche(ECHAP)


def touches_outils(e):
    return [lambda: e.s.car('l'), lambda: e.s.b.touche(BA.hid_lettre('d'), (CTRL,)), lambda: e.s.car('t'), lambda: e.s.car('m')]


# ======================================================================== les groupes
def g_interne():
    """Le modèle Python seul."""
    # la demi-pièce
    v, f = face_contour([list(p) for p in DEMI])
    r = miroir(v, f, ['gris'], set(range(10)), 0)
    pc = set(G.contour_piece())
    ok('demi-pièce : 16 points, une face', (len(r[0]), len(r[1])) == (16, 1) and r[3] == set(range(16)))
    ok('demi-pièce : les 16 points de PIECE.OBJ', {(q[0], q[1]) for q in r[0]} == pc, sorted({(q[0], q[1]) for q in r[0]} ^ pc))
    ok('demi-pièce : la face regarde toujours vers nous', normale(r[0], r[1][0])[2] > 0.99)
    v, f, _ = extruder(r[0], r[1], [0], 140)
    v, f, sel = chanfrein(v, f, choisies(f, _)[0], 40)
    v, f, sel = chanfrein(v, f, next(k for k, q in enumerate(f) if normale(v, q)[2] < -0.99), 40)
    pv, pf, _ = lu_dix(open(PIECE, encoding='latin-1').read())
    d = attendu_texte(v, f, ['gris'] * len(f))
    a, det = meme_objet(d, [[x, y, z + 70] for x, y, z in pv], pf, None, 1)
    ok('demi-pièce extrudée et chanfreinée : 64/112/50, PIECE.OBJ à 0,1 près', (len(v), len(aretes(f)), len(f)) == (64, 112, 50) and ferme(f) and a, det)
    # volume double
    for axe in range(3):
        for sens in (1, -1):
            v, f = forme_boite(200, 200, 200)
            v = [[c + (sens * 100 if j == axe else 0) for j, c in enumerate(q)] for q in v]
            r = miroir(v, f, list(SIX), set(range(8)), axe)
            ok('boîte contre le miroir %s côté %+d : 8 sommets, 6 faces, fermé, volume double' % ('XYZ'[axe], sens),
               (len(r[0]), len(r[1]), len(r[3])) == (8, 6, 8) and ferme(r[1]) and abs(volume(r[0], r[1]) - 2 * volume(v, f)) < 1, (len(r[0]), len(r[1])))
            v2 = [[c + (sens * 100 if j == axe else 0) for j, c in enumerate(q)] for q in v]
            r = miroir(v2, f, list(SIX), set(range(8)), axe)
            ok('... à 10 mm du miroir : deux boîtes, volume double, couleurs', (len(r[0]), len(r[1])) == (16, 12) and ferme(r[1])
               and abs(volume(r[0], r[1]) - 2 * volume(v2, f)) < 1 and collections.Counter(r[2]) == collections.Counter(SIX * 2))
    s, g = C.forme_cylindre(16, 100, 200)
    s = [[x, y, z + 100] for x, y, z in s]
    r = miroir(s, g, ['gris'] * 18, set(range(32)), 2)
    ok('cylindre posé sur Z = 0 : 32 sommets, 18 faces, volume double', (len(r[0]), len(r[1])) == (32, 18) and ferme(r[1]) and abs(volume(r[0], r[1]) - 2 * volume(s, g)) < 1)
    # coutures
    for nom, (t, att) in COUTURES.items():
        v, f, c = lu_dix(t)
        r = miroir(v, f, c, set(range(len(v))), 0)
        ok('%s : %d sommets, %d faces' % ((nom,) + att), (len(r[0]), len(r[1])) == att, (len(r[0]), len(r[1])))
    ok('33 coins : une face de 64', len(miroir(*lu_dix(COUTURES['N33.OBJ'][0]), set(range(33)), 0)[1][0]) == 64)
    v, f, c = lu_dix(AB)
    r = miroir(v, f, c, set(range(6)), 0)
    ok('deux faces fusionnées : les sommets de la couture partent', (len(r[0]), [len(q) for q in r[1]]) == (6, [4, 4]), r[:2])
    v, f, c = lu_dix(AT)
    r = miroir(v, f, c, set(range(5)), 0)
    ok('sommet aligné mais coin d\'un triangle : il reste', (len(r[0]), sorted(len(q) for q in r[1])) == (7, [3, 3, 5]), r[:2])
    r = miroir(v, f, c, {0, 1, 2, 3}, 0)
    ok('... même si ce triangle n\'est pas choisi', (len(r[0]), sorted(len(q) for q in r[1])) == (6, [3, 5]), r[:2])
    # refus
    v, f = forme_boite(200, 200, 200)
    ok('refus : traverse', miroir(v, f, ['gris'] * 6, set(range(8)), 0) == TRAVERSE)
    ok('refus : tout dans le miroir', miroir(*lu_dix(COUTURES['DEUX.OBJ'][0]), set(range(4)), 2) == DANS)
    ok('refus : pas de face', miroir(v, f, ['gris'] * 6, {0}, 0) == UNE_FACE)
    # limites : le compte avant la disparition des sommets
    for n, att in ((510, None), (511, 'trop de sommets')):
        v, f, c = lu_dix(rempli(n, [QUAD]))
        r = miroir(v, f, c, set(range(n)), 0)
        ok('%d sommets puis M : %s' % (n, att or '510 à la fin'), r == att if att else (not isinstance(r, str) and len(r[0]) == 510), r if isinstance(r, str) else len(r[0]))
    for n, att in ((508, None), (509, 'trop de sommets')):
        v, f, c = lu_dix(rempli(n, [QUAD]))
        r = copier(v, f, c, set(range(n)))
        ok('copie avec %d sommets : %s' % (n, att or '512'), r == att if att else len(r[0]) == 512)
    # couleurs et morceaux
    v, f = forme_boite(200, 200, 200)
    ok('L : deux boîtes collées restent deux morceaux', morceau(ajouter(v, f, (v, f))[1], {0}) == set(range(8)))
    d = attendu_texte(v, f, list(SIX))
    ok('le juge des couleurs', couleurs_justes(d, v, f, list(SIX))[0] and couleurs_justes(d, v, f, [None] * 6)[0] and not couleurs_justes(d, v, f, SIX[1:] + SIX[:1])[0])


def g_morceau():
    e = Assembleur('as_morceau', {'CUBE.OBJ': G.CUBE_T})
    e.neuf()
    e.s.car('l')
    e.message('L sans rien', QUELQUE)
    e.boite()
    e.verif('la boîte neuve est choisie')
    e.s.juger('aide du bandeau avec une sélection', e.lignes()[1] == AIDE, e.lignes())
    e.boite(100, 100, 100)
    e.placer(0, 150)                                     # collée à la première (de 10 à 20 mm), sans soudure
    for quoi, v in (('la boîte de gauche', 0), ('la boîte collée', 1)):
        e.vider()
        e.depart()
        i = max(range(len(e.verts)), key=lambda i: (e.verts[i][0] * (1 if v else -1), e.verts[i][1], e.verts[i][2]))
        e.clic_sommet(i)
        e.verif('un sommet de ' + quoi)
        e.l()
        e.verif('L : %s seule' % quoi)
    e.vider()
    e.depart()
    i = min(range(len(e.verts)), key=lambda i: (e.verts[i][0], -e.verts[i][1], -e.verts[i][2]))
    j = max(range(len(e.verts)), key=lambda i: (e.verts[i][0], e.verts[i][1], e.verts[i][2]))
    e.clic_sommet(i)
    e.clic_sommet(j, True)
    e.l()
    e.verif('un sommet de chaque : les deux morceaux')
    e.l()
    e.verif('L de nouveau : rien de plus')
    # L ne prend pas de niveau
    e.annuler()
    e.etat('Ctrl+Z après L : annule le déplacement, pas L', 'SANS NOM')
    e.neuf()
    e.cylindre(8)
    e.prendre([e.face_vers((0, 0, 1))])
    e.l()
    e.verif('L depuis une face du cylindre : tout le cylindre', 1)
    e.oter()
    e.boite()
    e.prendre([e.face_vers((0, 0, 1))])
    e.oter()
    e.prendre([e.face_vers((1, 0, 0))])
    e.l()
    e.verif('L sur un objet ouvert')
    e.fichier_ouvert('CUBE.OBJ')
    e.tout_choisir()
    dans_la_liste(e, touches_outils(e))
    e.compte('après la liste : objet inchangé', 'CUBE.OBJ')


def g_copie():
    e = Assembleur('as_copie', {'CUBE.OBJ': G.CUBE_T})
    e.neuf()
    e.ctrl_d()
    e.message('Ctrl+D sans rien', UNE_FACE)
    e.boite()
    ok('Ctrl+D : copie', e.ctrl_d() is None)
    e.apres('copie de la boîte à +10 sur X, choisie')
    e.neuf()
    e.boite()
    for n in (2, 3):
        e.ctrl_d()
        e.verif('rangée de %d : la dernière copie est choisie' % n)
    e.sauver('rangée de 3 boîtes')
    # une face, deux faces voisines, avec leurs couleurs
    e.neuf()
    e.boite()
    k = e.face_vers((0, 0, 1))
    e.prendre([k])
    e.t('rouge')
    e.prendre([e.face_vers((0, 1, 0))])
    e.t('bleu')
    e.prendre([e.face_vers((0, 0, 1))])
    ok('copie d\'une face', e.ctrl_d() is None)
    e.apres('une face copiée')
    e.prendre([e.face_vers((0, 0, 1), (-1, 0, 0)), e.face_vers((0, 1, 0))])
    ok('copie de deux faces voisines', e.ctrl_d() is None)
    e.apres('deux faces copiées avec leurs 6 sommets')
    e.sauver('faces copiées, couleurs gardées')
    # un sommet seul
    e.vider()
    e.depart()
    e.clic_sommet(int(np.argmin([v[0] for v in e.verts])))
    e.ctrl_d()
    e.message('Ctrl+D avec un sommet seul', UNE_FACE)
    # la vue ne part pas au départ
    e.fichier_ouvert('CUBE.OBJ')
    e.tout_choisir()
    E.tourner(e, 2, 1)
    e.ctrl_d()
    e.voir('Ctrl+D garde l\'angle et ce qui ne bouge pas reste à sa place')
    e.verif('cube : la copie est choisie')
    # au-delà de 999,9
    e.neuf()
    e.boite()
    e.placer(0, 9850)
    ok('modèle : la copie dépasse 999,9', e.ctrl_d() == 'au-delà de 999,9 mm')
    e.message('copie au-delà de 999,9 mm', 'au-delà de 999,9 mm')
    e.etat('refus : rien n\'est changé')


def teinte(c):
    r, g, b = B.rvb(c)
    haut = max(r, g, b)
    if haut - min(r, g, b) <= 24:
        return 'gris'
    if b == haut:
        return 'bleu'
    if g == haut and g > r * 1.1:
        return 'vert'
    if b > r * 0.52:                 # peau : 0,54 à 0,8 ; les autres : 0,5 au plus
        return 'peau'
    if g < r * 0.53:                 # rouge : 0,31 à 0,5 ; orange : 0,56 à 0,71 (rapport 14)
        return 'rouge'
    return 'jaune' if g > r * 0.8 else 'orange'


def g_couleur():
    e = Assembleur('as_couleur', {'CUBE.OBJ': G.CUBE_T})
    e.neuf()
    e.s.car('t')
    e.message('T sans sélection', UNE_FACE)
    e.boite()
    e.s.car('t')
    e.s.b.images(10)
    l1, l2 = e.lignes()
    e.s.juger('T : « Couleur » et les sept noms numérotés', l1.startswith(T1) and all(str(i + 1) in l1 and e.pastille(c) for i, c in enumerate(SEPT)), (l1, l2))
    e.s.juger('T : ligne 2', l2 == T2, l2)
    for c in SEPT:
        p = e.pastille(c)
        e.s.juger('carré avant « %s », de sa couleur' % c, bool(p and p[1]) and teinte(p[1][2]) == c, p and p[1] and (hex(p[1][2]), teinte(p[1][2])))
    for ch in 'abz089e':
        e.s.car(ch) if ch.isalpha() else e.s.b.touche(0x1E + (int(ch) - 1) % 10)
    e.s.clic(60, 60)
    e.s.garer()
    e.s.juger('pendant T, autres touches (dont 8 à 0) et clic dans la vue : sans effet', e.lignes()[0].startswith(T1), e.lignes())
    avant = e.s.vue()
    e.s.glisser(2, 60, 10)
    e.s.b.images(20)
    e.s.juger('pendant T, le bouton droit bouge la vue', (e.s.vue() != avant).any() and e.lignes()[0].startswith(T1), e.lignes())
    e.s.touche(ECHAP)
    e.s.juger('Échap abandonne', not e.lignes()[0].startswith(T1), e.lignes())
    e.verif('Échap : la sélection reste')
    e.sauver('après Échap : toujours gris')
    # chiffres avec et sans Maj, clic sur le carré et sur le nom, sur une face
    moyens = [(c, m) for m in ('chiffre', 'maj', 'nom', 'carre') for c in SEPT]
    e.neuf()
    e.boite()
    for c, m in moyens:
        if not e.prendre([e.face_vers((0, 0, 1))]):
            continue
        if e.coul[e.face_vers((0, 0, 1))] == c:
            e.t(SEPT[(SEPT.index(c) + 1) % 7])
            e.prendre([e.face_vers((0, 0, 1))])
        e.t(c, m)
        e.s.juger('%s par %s : la sélection est vidée' % (c, m), e.lu() is None, e.ligne())
        e.sauver('%s par %s' % (c, m))
    # toutes les faces, à l'écran
    for c in SEPT:
        e.neuf()
        e.boite()
        e.t(c)
        e.fil(False)
        e.depart()
        e.s.b.images(30)
        z = e.s.vue()
        p = e.vue.ecran(e.verts)
        vus = [teinte(int(z[int(y), int(x)])) for x, y in (p[q, :2].mean(0) for q in e.faces if B.normale_z(p, q) > 0.5)]
        e.s.juger('toutes les faces en %s, à l\'écran' % c, bool(vus) and all(x == c for x in vus), vus)
        e.sauver('six faces en %s' % c)
    # même couleur : aucun niveau ; fichier ouvert, objet ouvert
    e.fichier_ouvert('CUBE.OBJ')
    e.tout_choisir()
    e.t('vert')
    e.verif_etoile('même couleur : pas d\'étoile')
    e.tout_choisir()
    e.t('bleu')
    e.verif_etoile('une couleur change : étoile')
    e.tout_choisir()
    e.t('bleu')
    e.annuler()
    e.verif_etoile('Ctrl+Z : un seul niveau (la couleur répétée n\'en a pas pris)')
    e.sauver('après Ctrl+Z : tout vert')
    e.prendre([e.face_vers((0, 0, 1))])
    e.oter()
    e.tout_choisir()
    e.t('jaune')
    e.sauver('objet ouvert en jaune')
    # fermer pendant T
    e.tout_choisir()
    e.s.car('t')
    e.s.fermer_fenetre()
    e.s.juger('fermer pendant T, rien de changé : ferme sans question', e.s.fenetre_fermee(), e.lignes())
    e = Assembleur('as_couleur_f', {'CUBE.OBJ': G.CUBE_T})
    e.fichier_ouvert('CUBE.OBJ')
    e.tout_choisir()
    e.t('rouge')
    e.tout_choisir()
    e.s.car('t')
    e.s.fermer_fenetre()
    e.demande_change('fermer pendant T, objet modifié : T abandonné, question')


def g_miroir():
    e = Assembleur('as_miroir')
    e.neuf()
    e.s.car('m')
    e.message('M sans sélection', UNE_FACE)
    e.boite()
    e.s.car('m')
    e.s.b.images(10)
    e.s.juger('M : les deux lignes', e.lignes() == (M1, M2), e.lignes())
    for ch in 'abeke17':
        e.s.car(ch) if ch.isalpha() else e.s.b.touche(0x1E + int(ch) - 1)
    e.s.clic(60, 60)
    e.s.garer()
    e.s.juger('pendant M, autres touches et clic : sans effet', e.lignes() == (M1, M2), e.lignes())
    avant = e.s.vue()
    e.s.glisser(2, 60, 10)
    e.s.b.images(20)
    e.s.juger('pendant M, le bouton droit bouge la vue', (e.s.vue() != avant).any() and e.lignes() == (M1, M2), e.lignes())
    e.s.touche(ECHAP)
    e.s.juger('Échap abandonne', e.lignes()[0] != M1, e.lignes())
    e.compte('Échap : rien de créé')
    # boîte centrée : traverse, sur les trois axes
    for axe in range(3):
        e.tout_choisir()
        ok('modèle : traverse', e.m(axe) == TRAVERSE)
        e.message('boîte centrée, M %s' % 'XYZ'[axe], TRAVERSE)
        e.s.touche(ECHAP)
        e.compte('refus %s : objet inchangé' % 'XYZ'[axe])
    # trois axes, deux côtés : à 10 mm (deux boîtes) et contre le miroir (cloison et fusion)
    for axe in range(3):
        for sens in (1, -1):
            for quoi, d in (('à 10 mm du miroir', 200), ('contre le miroir', 100)):
                t = 'boîte %s, %s %+d' % (quoi, 'XYZ'[axe], sens)
                e.neuf()
                e.boite()
                e.placer(axe, sens * d)
                e.prendre([e.face_vers((0, 0, 1))])
                e.t('rouge')
                e.tout_choisir()
                ok(t + ' : M', e.m(axe) is None)
                e.apres(t)
                e.sauver(t)
    # cylindre sur Z = 0 ; une seule face ; objet ouvert ; un morceau sur deux
    e.neuf()
    e.cylindre(16)
    e.placer(2, 100)
    e.tout_choisir()
    ok('cylindre posé sur Z = 0', e.m(2) is None)
    e.apres('cylindre miroir Z')
    e.sauver('cylindre double')
    e.neuf()
    e.boite()
    e.placer(0, 300)
    e.prendre([e.face_vers((0, 0, 1))])
    ok('une seule face', e.m(0) is None)
    e.apres('une face et son reflet')
    e.sauver('une face reflétée')
    e.neuf()
    e.boite()
    e.placer(0, 100)
    e.prendre([e.face_vers((0, 0, 1))])
    e.oter()
    e.tout_choisir()
    ok('boîte ouverte contre le miroir', e.m(0) is None)
    e.apres('objet ouvert miroir')
    e.sauver('objet ouvert')
    e.neuf()
    e.boite()
    e.placer(1, 300)
    e.boite(100, 100, 100)
    e.placer(0, 200)
    ok('le second morceau seul', e.m(0) is None)
    e.apres('un morceau sur deux')
    e.sauver('un morceau reflété')
    # fermer pendant M
    e.tout_choisir()
    e.s.car('m')
    e.s.fermer_fenetre()
    e.s.juger('fermer pendant M, objet enregistré : ferme sans question', e.s.fenetre_fermee(), e.lignes())


def g_coutures():
    fichiers = {n: t for n, (t, _) in COUTURES.items()}
    fichiers.update({'AB.OBJ': AB, 'AT.OBJ': AT, 'TROIS.OBJ': TROIS, 'YD.OBJ': plat([(0, 0), (10, 0), (10, 10), (0, 10)], 1)})
    e = Assembleur('as_coutures', fichiers)
    for nom in list(COUTURES) + ['AB.OBJ', 'AT.OBJ']:
        e.fichier_ouvert(nom)
        e.tout_choisir()
        ok(nom + ' : M X', e.m(0) is None)
        e.verif(nom + ' : sélection après', 0)
        e.compte(nom, nom)
        e.sauver(nom)
    e.fichier_ouvert('YD.OBJ')
    e.tout_choisir()
    ok('fusion sur Y', e.m(1) is None)
    e.sauver('YD.OBJ')
    # A choisie, le triangle non : le sommet de la couture reste, il en est un coin
    e2 = Assembleur('as_coutures2', {'AT.OBJ': AT, 'TROIS.OBJ': TROIS})
    e2.fichier_ouvert('AT.OBJ')
    if e2.prendre([0]):
        ok('A seule : M X', e2.m(0) is None)
        e2.sauver('A seule, le triangle garde son coin')
    # trois sommets sur le miroir : la couture reste ; le sommet du milieu peut partir ou rester
    e2.fichier_ouvert('TROIS.OBJ')
    e2.tout_choisir()
    e2.m(0)
    e2.vider()
    e2.ctrl_s()
    e2.msg('TROIS', 'enregistré : TROIS.OBJ')
    r = analyser(e2.s.fichier('TROIS.OBJ'))
    ok('trois sommets sur le miroir : deux faces, la couture reste (choix du banc : 7 ou 6 sommets)',
       not isinstance(r, str) and len(r[1]) == 2 and (len(r[0]), sorted(map(len, r[1]))) in ((7, [5, 5]), (6, [4, 4])), r)
    e3 = Assembleur('as_coutures3', {'DEUX.OBJ': COUTURES['DEUX.OBJ'][0]})
    e3.fichier_ouvert('DEUX.OBJ')
    e3.tout_choisir()
    ok('modèle : tout est dans le miroir', e3.m(2) == DANS)
    e3.message('face à plat, M Z', DANS)
    e3.s.touche(ECHAP)
    e3.verif_etoile('refus : pas d\'étoile')
    e3.compte('refus : inchangé', 'DEUX.OBJ')


def g_limites():
    fichiers = {'C508.OBJ': rempli(508, [QUAD]), 'C509.OBJ': rempli(509, [QUAD]), 'F256.OBJ': rempli(4, [QUAD] * 256), 'F257.OBJ': rempli(4, [QUAD] * 257),
                'K1024.OBJ': texte_de(ROND, [list(range(64))] * 16), 'K1027.OBJ': texte_de(ROND, [list(range(64))] * 16 + [[0, 1, 2]]),
                'M510.OBJ': rempli(510, [QUAD]), 'M511.OBJ': rempli(511, [QUAD]),
                'G256.OBJ': rempli(4, [QUAD] * 256, [[50, 0, 0], [100, 0, 0], [100, 100, 0], [50, 100, 0]]),
                'G257.OBJ': rempli(4, [QUAD] * 257, [[50, 0, 0], [100, 0, 0], [100, 100, 0], [50, 100, 0]])}
    e = Assembleur('as_limites', fichiers)
    for nom, outil, att in (('C508', 'd', None), ('C509', 'd', 'trop de sommets'), ('F256', 'd', None), ('F257', 'd', 'trop de faces'),
                            ('K1024', 'd', None), ('K1027', 'd', 'trop de coins'), ('M510', 'm', None), ('M511', 'm', 'trop de sommets'),
                            ('G256', 'm', None), ('G257', 'm', 'trop de faces')):
        nom += '.OBJ'
        e.fichier_ouvert(nom)
        e.tout_choisir()
        r = e.ctrl_d() if outil == 'd' else e.m(0)
        ok('%s : le modèle donne %s' % (nom, att), r == att, r)
        if att:
            e.message(nom, att)
            e.s.touche(ECHAP)
            e.verif_etoile(nom + ' : refus en entier, pas d\'étoile')
            e.compte(nom + ' : inchangé', nom)
        else:
            e.compte(nom + ' : accepté', nom)
            e.sauver(nom)


def g_annuler():
    e = Assembleur('as_annuler', {'CUBE.OBJ': G.CUBE_T})
    e.fichier_ouvert('CUBE.OBJ')

    def aller_retour(quoi):
        e.verif_etoile(quoi + ' : étoile')
        e.compte(quoi, 'CUBE.OBJ')
        e.annuler()
        e.verif_etoile(quoi + ', Ctrl+Z')
        e.compte(quoi + ', Ctrl+Z', 'CUBE.OBJ')
        e.annuler(True)
        e.verif_etoile(quoi + ', Ctrl+Y')
        e.compte(quoi + ', Ctrl+Y', 'CUBE.OBJ')
    e.tout_choisir()
    e.l()
    e.verif_etoile('L : pas d\'étoile')
    e.annuler()
    e.compte('L ne prend pas de niveau : Ctrl+Z sans effet', 'CUBE.OBJ')
    e.tout_choisir()
    e.t('vert')
    e.verif_etoile('couleur identique : pas d\'étoile, pas de niveau')
    e.tout_choisir()
    e.m(0)                                               # refus
    e.s.touche(ECHAP)
    e.verif_etoile('M refusé : pas d\'étoile')
    e.tout_choisir()
    e.ctrl_d()
    aller_retour('Ctrl+D')
    e.annuler()
    e.verif_etoile('un seul Ctrl+Z ramène au fichier')
    e.annuler(True)
    e.sauver('copie enregistrée')
    e.prendre([e.face_vers((0, 0, 1), (1, 0, 0))])
    e.t('rouge')
    aller_retour('T')
    e.annuler()
    e.sauver('Ctrl+Z après T : la couleur d\'avant')
    e.annuler(True)
    e.verif_etoile('Ctrl+Y après enregistrement : étoile')
    e.sauver('Ctrl+Y : la couleur revient')
    e.tout_choisir()
    e.placer(0, 300)
    e.sauver('déplacé')
    e.tout_choisir()
    ok('M', e.m(0) is None)
    aller_retour('M')
    e.sauver('M enregistré')
    e.annuler()
    e.verif_etoile('Ctrl+Z après enregistrement : étoile')
    e.sauver('avant M : couleurs et forme')
    while e.fait:
        e.annuler()
    e.compte('tout annulé : le cube', 'CUBE.OBJ')
    e.sauver('tout annulé : le cube vert')


def g_piece():
    e = Assembleur('as_piece')
    e.neuf()
    ok('demi-contour de 10 points tapés', e.contour(DEMI, taper=True) is None)
    e.compte('10 points')
    e.tout_choisir()
    e.verif('la face du demi-contour est choisie')
    ok('miroir X', e.m(0) is None)
    e.apres('16 points, une face')
    ok('16 points : ceux de PIECE.OBJ', {(q[0], q[1]) for q in e.verts} == set(G.contour_piece()))
    e.vider()
    e.tout_choisir()
    ok('extrusion de 14 mm', e.extrusion(140) is None)
    e.etat('pièce extrudée')
    ok('face avant', e.prendre([e.face_vers((0, 0, 1))]))
    ok('chanfrein de 4 mm devant', e.chanfreiner(40) is None)
    ok('face arrière', e.prendre([e.face_vers((0, 0, -1))]))
    ok('chanfrein de 4 mm derrière', e.chanfreiner(40) is None)
    ok('modèle : 64 sommets, 112 arêtes, 50 faces, fermé', (len(e.verts), len(aretes(e.faces)), len(e.faces)) == (64, 112, 50) and ferme(e.faces))
    e.etat('la pièce')
    e.sauver('la pièce', couleurs=False)
    pv, pf, _ = lu_dix(open(PIECE, encoding='latin-1').read())
    r, d = meme_objet(e.s.fichier(e.objet), [[x, y, z + 70] for x, y, z in pv], pf, None, 1)
    ok('le fichier enregistré : PIECE.OBJ à 0,1 près (z de 0 à 14)', r, d)


def g_hasard():
    rnd = random.Random(2027)
    e = Assembleur('as_hasard')
    e.neuf()
    faits = []
    for n in range(40):
        quoi = rnd.choice(['boite', 'placer', 'placer', 'copie', 'copie', 'couleur', 'couleur', 'miroir', 'miroir', 'miroir', 'morceau', 'annuler', 'annuler', 'refaire', 'garder'])
        if not e.faces:
            quoi = 'boite'
        if quoi in ('boite', 'copie', 'miroir') and len(e.verts) > 100:
            quoi = 'annuler'
        faits.append('%d:%s' % (n, quoi))
        e.vider()
        if quoi == 'boite':
            e.boite(*[rnd.choice([80, 100, 200]) for _ in range(3)])
            e.placer(rnd.randrange(3), rnd.choice([-300, -100, -50, 50, 100, 300]))
        elif quoi in ('annuler', 'refaire'):
            e.annuler(quoi == 'refaire')
        elif quoi == 'garder':
            e.sauver('hasard %d' % n)
        elif e.prendre([rnd.randrange(len(e.faces))]):
            if quoi != 'couleur' or rnd.random() < 0.5:
                e.l()
                faits[-1] += '+L'
                e.depart()
            r = None
            if quoi == 'placer':
                axe, d = rnd.randrange(3), rnd.choice([-100, -50, 50, 100, 200])
                faits[-1] += ' %s %s' % ('XYZ'[axe], mm(d))
                e.placer(axe, d)
            elif quoi == 'copie':
                r = e.ctrl_d()
            elif quoi == 'couleur':
                c, m = rnd.choice(SEPT), rnd.choice(['chiffre', 'maj', 'nom', 'carre'])
                faits[-1] += ' %s %s' % (c, m)
                r = e.t(c, m)
            elif quoi == 'miroir':
                axe = rnd.randrange(3)
                faits[-1] += ' ' + 'XYZ'[axe]
                r = e.m(axe)
            elif quoi == 'morceau':
                e.verif('hasard %s' % faits[-1])
            if r:
                e.message('hasard %s' % faits[-1], r)
                e.s.touche(ECHAP)
        e.vider()
        if not e.compte('hasard %s' % faits[-1], e.nom_()):
            print('     suite : ' + ' | '.join(faits[-8:]))
            break
        if n % 8 == 7:
            e.montre('hasard après %d opérations' % (n + 1))
            e.sauver('hasard après %d opérations' % (n + 1))


GROUPES = dict(interne=g_interne, morceau=g_morceau, copie=g_copie, couleur=g_couleur, miroir=g_miroir, coutures=g_coutures, limites=g_limites,
               annuler=g_annuler, piece=g_piece, hasard=g_hasard)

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
