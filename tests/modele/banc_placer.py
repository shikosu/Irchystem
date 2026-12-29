#!/usr/bin/env python3
"""banc_placer.py : banc INDÉPENDANT de l'étape 5b de MODELE.IRX (I insérer, R tourner, S agrandir), écrit d'après les rapports 21, 20, 19, 17, 15 et 14.

    python banc_placer.py [MODELE.IRX] [groupe ...]
    groupes : interne tourner quarts angles taille refus inserer liste limites annuler assemblage hasard
Positions en dixièmes de mm. Quand le contrat laisse le choix (arrondi, centre entre deux dixièmes), le modèle donne toutes les positions admises ;
le banc enregistre alors (Ctrl+S), relit le fichier et adopte la position vue si elle est admise. « (choix du banc) » : le contrat ne le fixe pas."""
import collections
import itertools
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
import banc_creer as C                   # noqa: E402
import banc_garder as G                  # noqa: E402
import banc_assembler as A               # noqa: E402
from banc_modele import CUBE, ECHAP, ENTREE, NOIR, aretes, ferme, chercher, ok  # noqa: E402
from banc_editer import RETOUR, texte  # noqa: E402
from banc_creer import choisies, copie, forme_boite, limites, mm, supprimer  # noqa: E402
from banc_garder import SIX, lu_dix, attendu_texte, texte_de, analyser, PIECE, PERTE  # noqa: E402
from banc_assembler import couleurs_justes, volume, rempli, QUAD, ROND  # noqa: E402

QUELQUE = 'choisis d\'abord quelque chose'
HORS, CONFONDUS = 'au-delà de 999,9 mm', 'trop petit : des coins se confondent'
D_ANGLE, D_TAILLE = 'de -360 à 360 degrés', 'de 0,1 à 999,9 %'
AIDE_SANS = 'N nouveau  B boîte  C cylindre  P contour  O ouvrir  I insérer  Ctrl+S  Espace'
AIDE_AVEC = 'E extruder  K chanfrein  M miroir  R tourner  S taille  T couleur  Ctrl+D X L'
R2 = 'X, Y, Z : l\'axe   angle en degrés, puis Entrée   Échap : abandonner'
S2 = 'X, Y, Z : cet axe seulement   pourcentage, puis Entrée   Échap : abandonner'
I1, I2 = 'Insérer un objet', 'clic, ou flèches puis Entrée : insérer     Échap : retour'
ENTREE_HID, BAS_HID, HAUT_HID = ENTREE, 0x51, 0x52


# ======================================================================== le modèle (rapport 21)
def boite_centre(v, sel):
    return [(min(v[i][j] for i in sel) + max(v[i][j] for i in sel)) / 2 for j in range(3)]


def tourne(p, c, axe, angle, sens=1):
    """Rotation exacte (réels) de p autour de c ; axe 0, 1, 2 ; angle en degrés, sens direct."""
    a, b = (axe + 1) % 3, (axe + 2) % 3
    k = round(angle / 90)
    if abs(angle - 90 * k) < 1e-9:
        co, si = [(1, 0), (0, 1), (-1, 0), (0, -1)][k % 4]
    else:
        co, si = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    si *= sens
    u, w = p[a] - c[a], p[b] - c[b]
    q = [float(x) for x in p]
    q[a], q[b] = c[a] + u * co - w * si, c[b] + u * si + w * co
    return q


def proches(x):
    """Le ou les entiers les plus proches (les deux si x tombe pile au milieu)."""
    bas = math.floor(x)
    f = x - bas
    return {bas} if f < 0.5 - 1e-7 else {bas + 1} if f > 0.5 + 1e-7 else {bas, bas + 1}


def variantes_tourner(v, sel, axe, angle):
    """La liste des variantes admises ; chacune donne, par sommet, l'ensemble des valeurs admises sur chaque axe."""
    c = boite_centre(v, sel)
    ex = {i: tourne(v[i], c, axe, angle) for i in sel}

    def var(f):
        return [[f(i, j) if i in sel else {v[i][j]} for j in range(3)] for i in range(len(v))]
    if abs(angle % 360) < 1e-9:
        return [var(lambda i, j: {v[i][j]})]
    if abs(angle % 90) < 1e-9:
        if all(x == int(x) for x in c):                       # centre sur un dixième : exact, sans choix
            return [var(lambda i, j: {int(round(ex[i][j]))})]
        choix = []                                            # même décalage pour tous les sommets (longueurs gardées), 0,1 mm au plus
        for j in range(3):
            f = ex[min(sel)][j] % 1
            choix.append([-0.5, 0.5] if abs(f - 0.5) < 1e-6 else [-1.0, 0.0, 1.0])
        return [var(lambda i, j, t=t: {int(round(ex[i][j] + t[j]))}) for t in itertools.product(*choix)]

    def large(i, j):
        tol = 2 if math.dist(v[i], c) > 2000 else 1
        return set(range(math.ceil(ex[i][j] - tol - 1e-7), math.floor(ex[i][j] + tol + 1e-7) + 1)) if j != axe else {v[i][j]}
    return [var(large)]


def variantes_taille(v, sel, pc, axe=None):
    """pc : pourcentage ; axe None : les trois. Le centre : le vrai, ou arrondi vers le bas (celui des flèches, rapport 15)."""
    c = boite_centre(v, sel)
    res = []
    for cc in itertools.product(*[sorted({x, math.floor(x)}) for x in c]):
        res.append([[proches(cc[j] + (v[i][j] - cc[j]) * pc / 100) if i in sel and (axe is None or j == axe) else {v[i][j]} for j in range(3)] for i in range(len(v))])
    return res


def apparier(w, admis):
    """w : sommets vus ; admis : par sommet du modèle, trois ensembles. Rend les sommets vus dans l'ordre du modèle, ou None."""
    if len(w) != len(admis):
        return None
    cand = [[k for k, q in enumerate(w) if all(q[j] in a[j] for j in range(3))] for a in admis]
    pris = {}

    def cherche(i, vus):
        for k in cand[i]:
            if k not in vus:
                vus.add(k)
                if k not in pris or cherche(pris[k], vus):
                    pris[k] = i
                    return True
        return False
    for i in range(len(admis)):
        if not cherche(i, set()):
            return None
    res = [None] * len(admis)
    for k, i in pris.items():
        res[i] = list(w[k])
    return res


def une_seule(var):
    return len(var) == 1 and all(len(s) == 1 for q in var[0] for s in q)


def premiere(var, n=0):
    return [[sorted(s)[0] for s in q] for q in var[n]]


def refus_positions(v2, faces):
    if any(abs(c) > 9999 for q in v2 for c in q):
        return HORS
    if any(v2[a] == v2[b] for a, b in aretes(faces)):
        return CONFONDUS
    return None


def inserer(v, f, coul, t):
    """I. Rend (sommets, faces, couleurs, sélection) ou le message des limites."""
    w, g, c = lu_dix(t)
    n = len(v)
    v2, f2 = [list(q) for q in v] + w, [list(q) for q in f] + [[i + n for i in q] for q in g]
    return limites(v2, f2) or (v2, f2, list(coul) + c, set(range(n, len(v2))))


# ======================================================================== les fichiers d'essai
def boite_t(lo, hi, coul=None):
    v, f = forme_boite(2, 2, 2)
    v = [[lo[j] if q[j] < 0 else hi[j] for j in range(3)] for q in v]
    return texte_de(v, f, coul)


DEMI1 = boite_t((0, 0, 0), (105, 200, 40))               # centre entre deux dixièmes sur X
DEMI2 = boite_t((-33, 1, 0), (100, 124, 40))             # sur X et Y
DEMI3 = boite_t((-33, 1, -2), (100, 124, 41))            # sur les trois
ENTIER = boite_t((-100, -60, -40), (100, 60, 40), SIX)
IRREG = texte_de([[0, 0, 0], [371, 13, 0], [395, 207, 0], [142, 263, 0], [8, 121, 0], [5, 3, 77], [368, 9, 91], [392, 209, 63], [139, 260, 55], [11, 118, 82]],
                 [[4, 3, 2, 1, 0], [5, 6, 7, 8, 9], [0, 1, 6, 5], [1, 2, 7, 6], [2, 3, 8, 7], [3, 4, 9, 8], [4, 0, 5, 9]])
LOIN = boite_t((-4000, -150, -50), (4000, 150, 50))
PETIT = boite_t((-200, -200, -50), (-100, -100, 50), ['rouge', 'bleu', 'jaune', 'orange', 'vert', 'gris'])
NEGATIF = ('v 30 0 0\nv 40 0 0\nv 40 10 0\nv 30 10 0\nusemtl rouge\nf -4 -3 -2 -1\nv 30 0 10\nv 40 0 10\nusemtl bleu\nf -6 -5 -1 -2\n')
PERDANT = PETIT + 'o Truc\nvn 0 0 1\nvt 0 0\n'
MAUVAIS = {
    # nom : (texte, morceau du message)
    'NOMBRE.OBJ': ('v 0 0 0\nv 1e-5 0 0\nv 0 10 0\nf 1 2 3\n', 'nombre attendu'),
    'INCONNU.OBJ': ('v 0 0 0\nv 10 0 0\nv 0 10 0\nf 1 2 9\n', 'sommet inconnu'),          # 9 existe dans l'objet ouvert, pas dans ce fichier
    'RECUL.OBJ': ('v 0 0 0\nv 10 0 0\nv 0 10 0\nf -1 -2 -4\n', 'sommet inconnu'),
    'VIDE.OBJ': ('v 0 0 0\nv 10 0 0\nv 0 10 0\n', 'aucune face'),
    'DEUXC.OBJ': ('v 0 0 0\nv 10 0 0\nf 1 2\n', 'de 3 à 64 coins'),
    'LOIN.OBJ': ('v 0 0 0\nv 1000 0 0\nv 0 10 0\nf 1 2 3\n', HORS),
    'TARD.OBJ': (PETIT + 'f 1 2 99\n', 'sommet inconnu'),                                    # l'erreur vient après des faces déjà lues
}


# ======================================================================== la session
class Placeur(A.Assembleur):

    def fichier_ouvert(self, nom):
        """Le modèle est ce qui est sur la carte : le banc a pu récrire ce fichier depuis le départ."""
        self.ouvrir(nom, self.s.fichier(nom))
        self.fil()

    def bandeau_dit(self, motif):
        return any(motif in l for l in self.lignes())

    def dit(self, titre, motif, images=300):
        self.s.attendre(lambda: self.bandeau_dit(motif), images)
        return self.s.juger(titre + ' : « %s »' % motif, self.bandeau_dit(motif), self.lignes())

    def ligne_1(self, titre, motif):
        self.s.attendre(lambda: re.search(motif, self.lignes()[0]), 60)
        return self.s.juger(titre, bool(re.search(motif, self.lignes()[0])), 'attendu /%s/ ; vu %s' % (motif, self.lignes()))

    def taper(self, t):
        for c in t:
            self.s.car(c)

    def ouvrir_outil(self, o, axe=None, val=''):
        """o : 'r' ou 's' ; axe : 0, 1, 2 ou None ; val : le texte tapé. Sans Entrée."""
        self.s.car(o)
        self.s.b.images(8)
        if axe is not None:
            self.s.car('xyz'[axe])
        self.taper(val)

    def valider(self):
        self.s.touche(ENTREE)
        self.s.b.images(20)

    # ---- la sélection gardée ou vidée ----
    def selection_apres(self, titre):
        """Le contrat ne dit pas si R et S gardent la sélection : les deux sont admis, le banc suit ce qu'il voit."""
        att = self.attendu()
        self.s.attendre(lambda: self.lu() in (att, None), 60)
        l = self.lu()
        r = self.s.juger(titre + ' : sélection gardée ou vidée', l in (att, None) or (att and isinstance(l, tuple) and l[0] == att[0]), 'attendu %s ; vu %s' % (att, l))
        if l is None:
            self.sel = set()
        return r

    # ---- relever la position quand plusieurs sont admises ----
    def relever(self, titre, var, faces, coul):
        """Ctrl+S, relit, apparie avec une des variantes. Rend les sommets (ordre du modèle) ou None."""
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
        self.objet = nom
        r = analyser(self.s.fichier(nom))
        if isinstance(r, str):
            ok(titre + ' : fichier lisible', False, r)
            return None
        w, g, cg = r
        for n in range(len(var)):
            v2 = apparier(w, var[n])
            if v2 is None:
                continue
            juste, _ = couleurs_justes(self.s.fichier(nom), v2, faces, coul)
            if juste:
                return v2
        ok(titre + ' : position admise', False, 'fichier %s ; une position admise : %s' % (w[:6], premiere(var)[:6]))
        return None

    def transformer(self, titre, var):
        """Après Entrée : le modèle prend la nouvelle position (relevée si le contrat en admet plusieurs)."""
        faces, coul, sel = [list(q) for q in self.faces], list(self.coul), set(self.sel)
        if une_seule(var):
            v2 = premiere(var)
            self.selection_apres(titre)
            garde = set(self.sel)
            self.poser(v2, faces, garde, coul=coul)
        else:
            self.selection_apres(titre)
            v2 = self.relever(titre, var, faces, coul)
            if v2 is None:
                v2 = premiere(var)
            self.poser(v2, faces, set(), coul=coul)
            self.sauve = self.ident
        if self.verts and self.vue:
            self.vue.recentrer(C.utiles(self.verts, self.faces))
        return ok(titre + ' : fait', True), sel

    def r(self, titre, axe, angle, val=None):
        """R sur la sélection : angle en degrés ; val : ce qu'on tape (défaut : angle)."""
        if val is None:
            val = ('%g' % angle).replace('.', ',')
        sel = set(self.sel)
        var = variantes_tourner(self.verts, sel, axe, angle)
        self.ouvrir_outil('r', None if axe == 2 else axe, val)
        self.valider()
        refus = refus_positions(premiere(var), self.faces)
        if refus:
            return refus
        self.transformer(titre, var)

    def taille(self, titre, pc, axe=None, val=None):
        if val is None:
            val = ('%g' % pc).replace('.', ',')
        sel = set(self.sel)
        var = variantes_taille(self.verts, sel, pc, axe)
        self.ouvrir_outil('s', axe, val)
        self.valider()
        refus = refus_positions(premiere(var), self.faces)
        if refus:
            return refus
        self.transformer(titre, var)

    # ---- choisir ----
    def morceau_(self, k):
        """Choisit le morceau de la face k : un clic puis L."""
        if not self.prendre([k]):
            return False
        self.l()
        self.depart()
        return True

    def tous(self):
        self.tout_choisir()

    # ---- insérer ----
    def liste_i(self):
        return bool(chercher(self.s.zone(), 'Entrée : insérer'))   # la ligne 2 : après un refus, le message remplace « Insérer un objet »

    def ouvrir_i(self, titre='I'):
        self.s.car('i')
        self.s.attendre(self.liste_i, 90)
        return self.s.juger(titre + ' : la liste « %s »' % I1, self.liste_i(), self.lignes())

    def cliquer_case(self, nom):
        cs = self.s.cases()
        if nom not in cs:
            ok('%s est dans la liste' % nom, False, [c for c in cs if c])
            return False
        i = cs.index(nom)
        self.s.clic(8 + 208 * (i // 20) + 30, 32 + 20 * (i % 20) + 8)
        self.s.garer()
        self.s.b.images(60)
        return True

    def texte_de_(self, nom):
        t = self.fichiers[nom]
        return t.decode('latin-1') if isinstance(t, bytes) else t

    def i_modele(self, nom):
        """Le modèle de I (réussi)."""
        vide = not self.faces
        r = inserer(self.verts, self.faces, self.coul, self.texte_de_(nom))
        if isinstance(r, str):
            return r
        v, f, c, sel = r
        self.poser(v, f, sel, coul=c)
        if vide:
            self.vue = self.vue_depart()
        else:
            self.vue.recentrer(C.utiles(self.verts, self.faces))

    def i(self, nom):
        """I puis clic sur nom. Rend None, ou le message attendu des limites."""
        self.ouvrir_i('I ' + nom)
        self.cliquer_case(nom)
        r = self.i_modele(nom)
        if r is None:
            self.s.attendre(lambda: not self.liste_i(), 600)        # 512 faces superposées : 2 s
            self.s.juger('%s inséré : la liste se ferme' % nom, not self.liste_i(), self.lignes())
        return r

    def fermer_i(self):
        self.s.touche(ECHAP)
        self.s.b.images(20)

    def image_de(self, titre):
        """Ce qui est à l'écran SANS changer la vue : ce qui n'a pas bougé est resté à sa place (à 2 px)."""
        self.vider()
        return self.voir(titre + ' : image sans toucher à la vue')

    def contenu(self):
        """Enregistre et rend les octets (pour comparer avant et après)."""
        self.sauver('contenu')
        return self.s.fichier(self.objet)


def depart_fichier(nom_session, nom, fichiers):
    e = Placeur(nom_session, fichiers)
    e.fichier_ouvert(nom)
    return e


# ======================================================================== les groupes
def g_interne():
    """Le modèle Python seul."""
    ok('sens : +90 autour de Z envoie X sur Y', tourne([10, 0, 0], [0, 0, 0], 2, 90) == [0, 10, 0])
    ok('sens : +90 autour de X envoie Y sur Z', tourne([0, 10, 0], [0, 0, 0], 0, 90) == [0, 0, 10])
    ok('sens : +90 autour de Y envoie Z sur X', tourne([0, 0, 10], [0, 0, 0], 1, 90) == [10, 0, 0])
    q = tourne([20, 10, 5], [10, 10, 0], 2, 30)
    ok('30° autour de (10, 10) : calcul direct', math.dist(q, [10 + 10 * math.sqrt(3) / 2, 15, 5]) < 1e-9, q)
    ok('proches', (proches(2.4), proches(2.5), proches(-2.5), proches(2.6)) == ({2}, {2, 3}, {-3, -2}, {3}))
    v, f, _ = lu_dix(IRREG)
    sel = set(range(len(v)))
    c = boite_centre(v, sel)
    for axe, angle in ((2, 90), (0, 37.5), (1, -120)):
        var = variantes_tourner(v, sel, axe, angle)
        juste = [[int(round(x)) for x in tourne(p, c, axe, angle)] for p in v]
        t = 'R %s %g' % ('XYZ'[axe], angle)
        melange = juste[::-1]
        ok(t + ' : le calcul direct arrondi est admis, même dans un autre ordre', any(apparier(melange, x) for x in var))
        for quoi, faux in (('sens inversé', [[int(round(x)) for x in tourne(p, c, axe, angle, -1)] for p in v]),
                           ('autour du zéro', [[int(round(x)) for x in tourne(p, [0, 0, 0], axe, angle)] for p in v])):
            ok('%s : témoin faux « %s » refusé' % (t, quoi), not any(apparier(faux, x) for x in var))
    for pc, axe in ((50, None), (200, 0), (137.5, None)):
        var = variantes_taille(v, sel, pc, axe)
        juste = [[sorted(proches(c[j] + (p[j] - c[j]) * pc / 100))[0] if axe in (None, j) else p[j] for j in range(3)] for p in v]
        zero = [[int(round(p[j] * pc / 100)) if axe in (None, j) else p[j] for j in range(3)] for p in v]
        ok('S %g %s : calcul direct admis' % (pc, axe), any(apparier(juste, x) for x in var))
        ok('S %g %s : témoin faux « autour du zéro » refusé' % (pc, axe), not any(apparier(zero, x) for x in var))
    for nom, t in (('DEMI1', DEMI1), ('DEMI2', DEMI2), ('DEMI3', DEMI3), ('ENTIER', ENTIER), ('IRREG', IRREG), ('LOIN', LOIN), ('PETIT', PETIT), ('NEGATIF', NEGATIF)):
        v, f, _ = lu_dix(t)
        ok('%s : volume fermé, tourné vers le dehors' % nom, nom == 'NEGATIF' or (ferme(f) and volume(v, f) > 0))
    for nom, t in (('DEMI1', DEMI1), ('DEMI2', DEMI2), ('DEMI3', DEMI3)):
        v, f, _ = lu_dix(t)
        for axe in range(3):
            w = v
            for _ in range(4):
                var = variantes_tourner(w, set(range(8)), axe, 90)
                assert var
                w = premiere(var)
            longueurs = sorted(math.dist(a, b) for a in w for b in w)
            ok('%s, axe %s : quatre quarts du modèle gardent les longueurs' % (nom, 'XYZ'[axe]), longueurs == sorted(math.dist(a, b) for a in v for b in v))
    v, f, c = lu_dix(NEGATIF)
    ok('NEGATIF : numéros négatifs', (len(v), f, c) == (6, [[0, 1, 2, 3], [0, 1, 5, 4]], ['rouge', 'bleu']), (len(v), f, c))
    r = inserer(*lu_dix(G.CUBE_T), NEGATIF)
    ok('insérer : indices décalés, couleurs, sélection', r[1][-2] == [8, 9, 10, 11] and r[2][-2:] == ['rouge', 'bleu'] and r[3] == set(range(8, 14)))
    p = open(PIECE, encoding='latin-1').read()
    v, f, c = [], [], []
    for n in range(4):
        v, f, c, _ = inserer(v, f, c, p)
    ok('quatre PIECE.OBJ : 256 sommets, 200 faces, 896 coins', (len(v), len(f), sum(map(len, f))) == (256, 200, 896))
    v, f, c, _ = inserer(v, f, c, p)
    ok('la cinquième : 320 sommets, 250 faces, 1 120 coins', (len(v), len(f), sum(map(len, f))) == (320, 250, 1120))
    for n in range(3):
        v, f, c, _ = inserer(v, f, c, p)
    ok('la huitième : 512 sommets, 400 faces', (len(v), len(f)) == (512, 400))
    ok('la neuvième : trop de sommets', inserer(v, f, c, p) == 'trop de sommets')
    v, f, c, _ = inserer([], [], [], p)
    v, f, c, sel = inserer(v, f, c, p)
    w = premiere(variantes_tourner(v, sel, 2, 90))
    w = premiere(variantes_taille(w, sel, 50))
    w = [[x + 600, y, z] if i in sel else [x, y, z] for i, (x, y, z) in enumerate(w)]
    ok('l\'assemblage du modèle : 128 / 224 / 100, fermé', (len(w), len(aretes(f)), len(f)) == (128, 224, 100) and ferme(f) and refus_positions(w, f) is None)
    v, f, _ = lu_dix(ENTIER)
    ok('refus : coins confondus à 0,1 %', refus_positions(premiere(variantes_taille(v, set(range(8)), 0.1)), f) == CONFONDUS)
    v2 = [[x + 9500, y, z] for x, y, z in v]
    ok('refus : au-delà de 999,9', refus_positions(premiere(variantes_taille(v2, set(range(8)), 999.9)), f) == HORS)


def g_tourner():
    e = Placeur('pl_tourner', {'ENTIER.OBJ': ENTIER, 'IRREG.OBJ': IRREG})
    e.neuf()
    e.s.car('r')
    e.dit('R sans sélection', QUELQUE)
    e.s.car('s')
    e.dit('S sans sélection', QUELQUE)
    e.s.juger('aide sans sélection', e.lignes()[1] in (AIDE_SANS, QUELQUE), e.lignes())
    e.vider()
    e.s.juger('aide sans sélection (§6)', e.lignes()[1] == AIDE_SANS, e.lignes())
    e.fichier_ouvert('ENTIER.OBJ')
    e.tous()
    e.s.juger('aide avec sélection (§6)', e.lignes()[1] == AIDE_AVEC, e.lignes())
    e.s.car('r')
    e.ligne_1('R : axe Z au départ', r'Tourner\s+axe Z\s+angle')
    l2 = e.lignes()[1]
    e.s.juger('R : ligne 2', l2.split() == R2.split(), l2)
    for axe in (0, 1, 2):
        e.s.car('xyz'[axe])
        e.ligne_1('touche %s : axe %s' % ('XYZ'[axe], 'XYZ'[axe]), r'axe %s' % 'XYZ'[axe])
    e.taper('45')
    e.ligne_1('l\'angle tapé', r'Tourner\s+axe Z\s+angle 45_\s*°')
    e.s.car('x')
    e.ligne_1('axe changé après l\'angle : l\'angle reste', r'axe X\s+angle 45_')
    e.taper('5')
    e.s.touche(RETOUR)
    e.ligne_1('Retour arrière', r'angle 45_')
    for hid in (0x1E, 0x1F, 0x20, 0x21, 0x22, 0x23):        # sans Maj : & é " ' ( -
        e.s.b.touche(hid)
        e.s.b.images(4)
    e.ligne_1('touches 1 à 6 sans Maj : pas des chiffres', r'angle 45_')
    e.s.touche(ECHAP)
    e.s.juger('Échap abandonne', 'Tourner' not in e.lignes()[0], e.lignes())
    e.verif('Échap : la sélection reste')
    e.ouvrir_outil('r')
    e.valider()
    e.ligne_1('Entrée sans angle : rien, la saisie reste', r'Tourner\s+axe Z')
    e.s.touche(ECHAP)
    e.verif_etoile('rien de fait : pas d\'étoile')
    # les trois axes, les deux sens : 90 et 30 degrés, chaque fois depuis le fichier
    for nom in ('ENTIER.OBJ', 'IRREG.OBJ'):
        for axe in range(3):
            for angle in (90, -90, 30, -30):
                e.fichier_ouvert(nom) if e.objet != nom else None
                e.tous()
                t = '%s R %s %g' % (nom, 'XYZ'[axe], angle)
                ok(t + ' accepté par le modèle', e.r(t, axe, angle) is None)
                e.vider()
                e.compte(t, nom)
                e.image_de(t)
                e.sauver(t)
                e.annuler()
                e.sauver(t + ' puis Ctrl+Z : le départ')
    # un morceau sur deux : le reste ne bouge ni en cotes ni à l'écran
    e.neuf()
    e.boite()
    e.placer(0, -250)
    e.boite(200, 80, 60)
    e.placer(0, 250)
    for axe, angle in ((2, 90), (0, 45), (1, -60)):
        k = max(range(len(e.faces)), key=lambda k: (sum(e.verts[i][0] for i in e.faces[k]), C.normale(e.verts, e.faces[k])[2]))
        if e.morceau_(k):
            t = 'un morceau, R %s %g' % ('XYZ'[axe], angle)
            avant = [list(q) for i, q in enumerate(e.verts) if i not in e.sel]
            ok(t, e.r(t, axe, angle) is None)
            ok(t + ' : le reste garde ses cotes (modèle relu)', all(q in e.verts for q in avant))
            e.vider()
            e.image_de(t)
            e.sauver(t)


def g_quarts():
    fichiers = {'DEMI1.OBJ': DEMI1, 'DEMI2.OBJ': DEMI2, 'DEMI3.OBJ': DEMI3, 'ENTIER.OBJ': ENTIER, 'IRREG.OBJ': IRREG}
    e = Placeur('pl_quarts', fichiers)
    for nom in fichiers:
        e.fichier_ouvert(nom)
        depart = e.contenu()
        for axe in range(3):
            # quatre de suite, sans rien entre : exactement le départ
            e.tous()
            for _ in range(4):
                e.ouvrir_outil('r', None if axe == 2 else axe, '90')
                e.valider()
                if e.lu() is None:
                    e.tout()
            e.vider()
            e.ctrl_s()
            e.msg('%s, quatre quarts %s' % (nom, 'XYZ'[axe]), 'enregistré : ' + nom)
            data = e.s.fichier(nom)
            ok('%s, quatre quarts autour de %s : exactement le départ' % (nom, 'XYZ'[axe]), data == depart, G.diff(data, depart))
            e.fichier_ouvert(nom)
        for angle in (90, 180, 270, -90):
            for axe in range(3):
                e.tous()
                t = '%s R %s %d' % (nom, 'XYZ'[axe], angle)
                avant = sorted(math.dist(e.verts[a], e.verts[b]) for a, b in aretes(e.faces))
                e.r(t, axe, angle)
                e.vider()
                apres = sorted(math.dist(e.verts[a], e.verts[b]) for a, b in aretes(e.faces))
                ok(t + ' : aucune longueur ne change (fichier relu ou image)', avant == apres)
                e.image_de(t)
                e.sauver(t)
                e.annuler()
        for angle in (360, -360, 0):
            e.fichier_ouvert(nom)
            e.tous()
            e.r('%s R %d' % (nom, angle), 2, angle)
            e.s.juger('%s R %d : la saisie se ferme' % (nom, angle), 'Tourner' not in e.lignes()[0], e.lignes())
            e.verif_etoile('%s R %d : aucun sommet ne bouge, pas d\'étoile' % (nom, angle))
    # sommets choisis seuls : une arête (centre entre deux dixièmes)
    e.fichier_ouvert('DEMI3.OBJ')
    e.tous()
    e.vider()
    a, b = next((a, b) for a, b in aretes(e.faces) if abs(e.verts[a][0] - e.verts[b][0]) % 2 == 1)
    e.clic_sommet(a)
    e.clic_sommet(b, True)
    e.r('une arête seule R Z 180', 2, 180)
    e.vider()
    e.image_de('une arête tournée')
    e.sauver('une arête tournée')


def g_angles():
    e = Placeur('pl_angles', {'IRREG.OBJ': IRREG, 'IRREG2.OBJ': IRREG, 'IRREG3.OBJ': IRREG, 'LOIN.OBJ': LOIN})
    rnd = random.Random(21)
    for nom in ('IRREG.OBJ', 'LOIN.OBJ'):
        e.fichier_ouvert(nom)
        vol = volume(e.verts, e.faces)
        for n, angle in enumerate([45, 0.1, -0.1, 359.9, -359.9, 12.5] + [round(rnd.uniform(-360, 360), 1) for _ in range(8)]):
            axe = 2 if nom == 'LOIN.OBJ' and n % 3 else n % 3
            e.tous()
            t = '%s R %s %g' % (nom, 'XYZ'[axe], angle)
            refus = e.r(t, axe, angle)
            if refus:
                e.dit(t, refus)
                e.s.touche(ECHAP)
                continue
            e.vider()
            ok(t + ' : volume gardé à 2 % près, fermé', abs(volume(e.verts, e.faces) - vol) <= 0.02 * vol and ferme(e.faces), (vol, volume(e.verts, e.faces)))
            e.sauver(t)
            e.annuler()
    # virgule et point
    res = []
    for val, nom in (('12,5', 'IRREG2.OBJ'), ('12.5', 'IRREG3.OBJ')):
        e.fichier_ouvert(nom)
        e.tous()
        e.r('angle tapé ' + val, 2, 12.5, val)
        res.append(e.contenu())
    ok('virgule et point : même résultat', res[0] == res[1], G.diff(res[0], res[1]))


def g_taille():
    e = Placeur('pl_taille', {'ENTIER.OBJ': ENTIER, 'IRREG.OBJ': IRREG, 'IRREG2.OBJ': IRREG, 'IRREG3.OBJ': IRREG, 'DEMI3.OBJ': DEMI3})
    e.fichier_ouvert('ENTIER.OBJ')
    e.tous()
    e.s.car('s')
    e.ligne_1('S : 100 au départ', r'Taille\s+100_\s*%')
    l2 = e.lignes()[1]
    e.s.juger('S : ligne 2', l2.split() == S2.split(), l2)
    for axe in range(3):
        e.s.car('xyz'[axe])
        e.ligne_1('S %s : cet axe' % 'XYZ'[axe], r'Taille\s+axe %s\s' % 'XYZ'[axe])
    e.s.car('z')
    e.ligne_1('la même touche : les trois', r'Taille\s+100')
    e.taper('150')
    e.s.car('x')
    e.ligne_1('axe après la saisie', r'Taille\s+axe X\s+150_\s*%')
    e.s.touche(RETOUR)
    e.ligne_1('Retour arrière', r'axe X\s+15_')
    for hid in (0x1E, 0x1F, 0x20, 0x21, 0x22):
        e.s.b.touche(hid)
        e.s.b.images(4)
    e.ligne_1('touches 1 à 5 sans Maj : pas des chiffres', r'axe X\s+15_')
    e.s.touche(ECHAP)
    e.verif_etoile('Échap : rien')
    e.tous()
    e.ouvrir_outil('s')
    e.valider()
    e.s.juger('S puis Entrée : 100, rien ne change, saisie fermée', 'Taille' not in e.lignes()[0], e.lignes())
    e.verif_etoile('100 % : pas d\'étoile')
    e.ctrl_s()
    e.msg('Ctrl+S enregistre (S seul agrandit)', 'enregistré : ENTIER.OBJ')
    e.s.juger('Ctrl+S n\'ouvre pas la saisie de taille', 'Taille' not in e.lignes()[0], e.lignes())
    for nom in ('ENTIER.OBJ', 'IRREG.OBJ', 'DEMI3.OBJ'):
        for pc, axe in ((200, None), (50, None), (33.3, None), (999.9, None), (100.1, None), (150, 0), (50, 1), (300, 2), (37.5, 2)):
            e.fichier_ouvert(nom)
            e.tous()
            t = '%s S %g %s' % (nom, pc, 'XYZ'[axe] if axe is not None else 'XYZ')
            refus = e.taille(t, pc, axe)
            if refus:
                e.dit(t, refus)
                e.s.touche(ECHAP)
                continue
            e.vider()
            e.compte(t, nom)
            e.image_de(t)
            e.sauver(t)
    # S X puis X revient aux trois
    e.fichier_ouvert('ENTIER.OBJ')
    e.tous()
    var = variantes_taille(e.verts, e.sel, 200)
    e.ouvrir_outil('s', 0)
    e.s.car('x')
    e.taper('200')
    e.valider()
    e.transformer('S X X 200 : les trois axes', var)
    e.sauver('S X X 200')
    # virgule et point
    res = []
    for val, nom in (('62,5', 'IRREG2.OBJ'), ('62.5', 'IRREG3.OBJ')):
        e.fichier_ouvert(nom)
        e.tous()
        e.taille('taille ' + val, 62.5, None, val)
        res.append(e.contenu())
    ok('virgule et point : même résultat', res[0] == res[1], G.diff(res[0], res[1]))
    # un morceau, le reste ne bouge pas
    e.neuf()
    e.boite()
    e.placer(0, -300)
    e.boite(100, 100, 100)
    e.placer(0, 200)
    e.tous()
    e.vider()
    k = max(range(len(e.faces)), key=lambda k: (sum(e.verts[i][0] for i in e.faces[k]), C.normale(e.verts, e.faces[k])[2]))
    if e.morceau_(k):
        ok('un morceau, S 200', e.taille('un morceau S 200', 200) is None)
        e.vider()
        e.image_de('un morceau agrandi')
        e.sauver('un morceau agrandi')


def g_refus():
    e = Placeur('pl_refus', {'ENTIER.OBJ': ENTIER})

    def essai(titre, o, axe, val, msg, prefixe):
        e.tous()
        e.ouvrir_outil(o, axe, val)
        e.valider()
        e.dit(titre, msg)
        e.s.juger(titre + ' : la saisie reste ouverte', e.lignes()[0].startswith(prefixe), e.lignes())
        e.s.touche(ECHAP)
        e.s.touche(ECHAP) if e.lignes()[0].startswith(prefixe) else None
        e.verif_etoile(titre + ' : pas d\'étoile')
        ok(titre + ' : objet identique', e.contenu() == ref)
    e.fichier_ouvert('ENTIER.OBJ')
    ref = e.contenu()
    for val in ('361', '-361', '999'):
        essai('angle ' + val, 'r', None, val, D_ANGLE, 'Tourner')
    for val in ('0', '0,0'):                             # « 1000 » ne se tape pas : trois chiffres au plus (rapport 15 §3)
        essai('taille ' + val, 's', None, val, D_TAILLE, 'Taille')
    essai('0,1 % : coins confondus', 's', None, '0,1', CONFONDUS, 'Taille')
    essai('0,1 % sur Z seul : coins confondus', 's', 2, '0,1', CONFONDUS, 'Taille')
    # bornes admises et « - » dans la taille
    for o, val, angle in (('r', '360', 360), ('r', '-360', -360)):
        e.tous()
        e.ouvrir_outil(o, None, val)
        e.valider()
        e.s.juger('angle %s admis' % val, 'Tourner' not in e.lignes()[0] and not e.bandeau_dit(D_ANGLE), e.lignes())
    e.tous()
    e.ouvrir_outil('s', None, '-50')
    l = e.lignes()[0]
    ignore = '-' not in l
    e.valider()
    if ignore:
        e.s.juger('« - » ignoré : la saisie se ferme', 'Taille' not in e.lignes()[0], e.lignes())
        e.annuler()
    else:
        e.dit('taille négative', D_TAILLE)
        e.s.touche(ECHAP)
    # au-delà de 999,9 : une boîte près du bord
    e.neuf()
    e.boite()
    e.placer(0, 9500)
    ref = e.contenu()
    essai('S 999,9 près du bord', 's', None, '999,9', HORS, 'Taille')
    e.neuf()
    e.boite(4000, 200, 200)
    e.placer(1, 9000)
    ref = e.contenu()
    essai('R 90 près du bord', 'r', None, '90', HORS, 'Tourner')
    # fermer la fenêtre pendant R et S
    for o, mot in (('r', 'Tourner'), ('s', 'Taille')):
        g = depart_fichier('pl_refus_f' + o, 'ENTIER.OBJ', {'ENTIER.OBJ': ENTIER})
        g.tous()
        g.ouvrir_outil(o, None, '45')
        g.s.fermer_fenetre()
        g.s.juger('fermer pendant %s, rien de changé : ferme sans question' % mot, g.s.fenetre_fermee(), g.lignes())
        g = depart_fichier('pl_refus_g' + o, 'ENTIER.OBJ', {'ENTIER.OBJ': ENTIER})
        g.tous()
        g.placer(0, 100)
        g.tous()
        g.ouvrir_outil(o, None, '45')
        g.s.fermer_fenetre()
        g.demande_change('fermer pendant %s, objet modifié : abandonné, question' % mot)


def verif_insertion(e, titre):
    e.verif(titre + ' : ce qui arrive est la sélection')
    e.vider()
    e.compte(titre, e.nom_())
    e.image_de(titre)


def g_inserer():
    fichiers = {'CUBE.OBJ': G.CUBE_T, 'PETIT.OBJ': PETIT, 'NEGATIF.OBJ': NEGATIF, 'PERDANT.OBJ': PERDANT}
    fichiers.update({n: t for n, (t, _) in MAUVAIS.items()})
    e = Placeur('pl_inserer', fichiers)
    # objet vide : la vue de départ se cadre sur le fichier
    e.neuf()
    ok('I PETIT dans un objet vide', e.i('PETIT.OBJ') is None)
    verif_insertion(e, 'objet vide, PETIT inséré : vue de départ')
    e.sauver('objet vide + PETIT')
    # objet ouvert : nom gardé, étoile, coordonnées écrites, couleurs, négatifs
    e.fichier_ouvert('CUBE.OBJ')
    ok('I NEGATIF', e.i('NEGATIF.OBJ') is None)
    e.titre_juste('nom gardé, étoile')
    verif_insertion(e, 'numéros négatifs : ceux du fichier inséré')
    e.sauver('CUBE + NEGATIF')
    ok('I PETIT ensuite', e.i('PETIT.OBJ') is None)
    verif_insertion(e, 'un second fichier')
    e.sauver('CUBE + NEGATIF + PETIT')
    for n in ('PETIT.OBJ', 'NEGATIF.OBJ'):
        ok('%s n\'est pas modifié' % n, e.s.fichier(n) == fichiers[n].encode())
    # le placer tout de suite
    e.fichier_ouvert('PETIT.OBJ')
    e.i('NEGATIF.OBJ')                                      # CUBE.OBJ a été réécrit plus haut : NEGATIF.OBJ, lui, est d'origine
    e.r('R sur ce qui vient d\'arriver', 2, 90)
    e.vider()
    e.sauver('inséré puis tourné')
    # fichier qui perd des choses : pas de question à l'objet ouvert
    e.fichier_ouvert('NEGATIF.OBJ')
    ok('I PERDANT', e.i('PERDANT.OBJ') is None)
    e.vider()
    e.ctrl_s()
    e.s.b.images(30)
    e.s.juger('élément perdu dans le fichier INSÉRÉ : Ctrl+S sans question', e.question() is None, e.lignes())
    e.msg('... enregistré', 'enregistré : ' + e.objet)
    ok('PERDANT.OBJ intact', e.s.fichier('PERDANT.OBJ') == PERDANT.encode())
    # l'inverse : l'objet ouvert qui l'avait la garde
    g = Placeur('pl_inserer_p', {'PERDANT.OBJ': PERDANT, 'CUBE.OBJ': G.CUBE_T})
    g.fichier_ouvert('PERDANT.OBJ')
    ok('I CUBE dans PERDANT', g.i('CUBE.OBJ') is None)
    g.vider()
    g.ctrl_s()
    g.attend('objet ouvert avec une perte : la question reste après I', 'perte', PERTE)
    g.repondre('echap')
    ok('... PERDANT.OBJ intact', g.s.fichier('PERDANT.OBJ') == PERDANT.encode())
    # chaque refus : objet identique, sans niveau, liste ouverte, Ctrl+Z et Ctrl+Y intacts
    g = depart_fichier('pl_inserer_r', 'CUBE.OBJ', fichiers)
    g.tous()
    g.placer(0, 50)
    g.tous()
    g.placer(1, 70)
    g.annuler()                                             # un Ctrl+Y reste à faire
    ref = g.contenu()
    for nom, (_, msg) in MAUVAIS.items():
        g.ouvrir_i(nom)
        g.cliquer_case(nom)
        g.dit(nom + ' refusé', msg)
        g.s.juger(nom + ' : la liste reste ouverte', g.liste_i(), g.lignes())
        g.fermer_i()
        g.compte(nom + ' : objet intact', 'CUBE.OBJ')
        ok(nom + ' : fichier enregistré identique', g.contenu() == ref)
    g.annuler(True)
    g.verif_etoile('après les refus, Ctrl+Y marche encore')
    g.sauver('Ctrl+Y après les refus')
    g.annuler()
    g.annuler()
    g.sauver('deux Ctrl+Z : aucun niveau pris par les refus')
    ok('... le cube de départ', g.verts == lu_dix(G.CUBE_T)[0])


def g_liste():
    fichiers = {'ARBRE.OBJ': PETIT, 'CUBE.OBJ': G.CUBE_T, 'ZEBU.OBJ': NEGATIF}
    e = depart_fichier('pl_liste', 'CUBE.OBJ', fichiers)
    ref = e.contenu()
    e.ouvrir_i()
    l = e.lignes()
    e.s.juger('I : « %s » et la ligne d\'aide (choix du banc : au bandeau ou dans la fenêtre)' % I1,
              e.liste_i() and bool(chercher(e.s.zone(), 'flèches puis Entrée')), l)
    cs = [c for c in e.s.cases() if c]
    ok('la liste est celle de O : les trois fichiers', cs == sorted(fichiers), cs)
    for c in 'nbcpolrstm':
        e.s.car(c)
    e.s.touche(0x2C)
    e.s.b.images(20)
    e.s.juger('N, B, C, P, O et autres lettres : sans effet, aucune question', e.liste_i() and e.question() is None, e.lignes())
    e.fermer_i()
    e.s.juger('Échap : retour à l\'objet', not e.liste_i() and not e.s.liste_affichee(), e.lignes())
    e.compte('rien n\'a changé', 'CUBE.OBJ')
    e.verif_etoile('pas d\'étoile')
    ok('fichier identique', e.contenu() == ref)
    # flèches puis Entrée
    for hids, nom in (((), 'ARBRE.OBJ'), ((BAS_HID, BAS_HID), 'ZEBU.OBJ'), ((BAS_HID, BAS_HID, HAUT_HID), 'CUBE.OBJ')):
        e.fichier_ouvert('CUBE.OBJ')
        e.ouvrir_i()
        for h in hids:
            e.s.touche(h)
        e.s.touche(ENTREE_HID)
        e.s.b.images(60)
        e.i_modele(nom)
        t = 'flèches + Entrée insère %s (la liste s\'ouvre sur le premier nom)' % nom
        e.verif(t)
        e.vider()
        e.compte(t, 'CUBE.OBJ')
    # une modification non enregistrée : I ne demande rien
    e.ouvrir_i('I avec un objet modifié')
    e.s.juger('aucune question : l\'objet n\'est pas perdu', e.question() is None, e.lignes())
    e.fermer_i()
    # fermer pendant la liste
    e.ouvrir_i()
    e.s.fermer_fenetre()
    e.demande_change('fermer pendant la liste de I, objet modifié')
    e.repondre('echap')
    g = depart_fichier('pl_liste_f', 'CUBE.OBJ', fichiers)
    g.ouvrir_i()
    g.s.fermer_fenetre()
    g.s.juger('fermer pendant la liste de I, rien de changé : ferme sans question', g.s.fenetre_fermee(), g.lignes())


def g_limites():
    piece = open(PIECE, encoding='latin-1').read()
    e = depart_fichier('pl_limites', 'PIECE.OBJ', {'PIECE.OBJ': piece})
    for n in range(2, 9):
        ok('PIECE numéro %d' % n, e.i('PIECE.OBJ') is None)
    verif_insertion(e, 'huit pièces : 512 sommets, 400 faces')
    ref = e.contenu()
    ok('le modèle refuse la neuvième', inserer(e.verts, e.faces, e.coul, e.texte_de_('PIECE.OBJ')) is not None)
    e.ouvrir_i()
    e.cliquer_case(e.objet)
    e.dit('PIECE.OBJ contient maintenant les huit (contenu() l\'a enregistré) : inséré', 'trop de sommets')
    e.fermer_i()
    ok('neuvième : objet identique', e.contenu() == ref)
    # sommets, faces, coins : juste à la limite, puis un de trop
    huit = boite_t((-10, -10, -10), (10, 10, 10))
    cas = [('V504', rempli(504, [QUAD]), huit, None), ('V505', rempli(505, [QUAD]), huit, 'trop de sommets'),
           ('F256', rempli(4, [QUAD] * 256), rempli(4, [QUAD] * 256), None), ('F257', rempli(4, [QUAD] * 257), rempli(4, [QUAD] * 256), 'trop de faces'),
           ('K1024', texte_de(ROND, [list(range(64))] * 16), texte_de(ROND, [list(range(64))] * 16), None),
           ('K1027', texte_de(ROND, [list(range(64))] * 16 + [[0, 1, 2]]), texte_de(ROND, [list(range(64))] * 16), 'trop de coins')]
    for nom, objet, ajout, msg in cas:
        g = depart_fichier('pl_lim_' + nom, nom + '.OBJ', {nom + '.OBJ': objet, 'AJOUT.OBJ': ajout})
        r = inserer(g.verts, g.faces, g.coul, ajout)
        ok('%s : le modèle donne %s' % (nom, msg), r == msg if msg else not isinstance(r, str), r if isinstance(r, str) else len(r[0]))
        if msg:
            ref = g.contenu()
            g.ouvrir_i()
            g.cliquer_case('AJOUT.OBJ')
            g.dit(nom, msg)
            g.s.juger(nom + ' : la liste reste', g.liste_i(), g.lignes())
            g.fermer_i()
            ok(nom + ' : objet identique', g.contenu() == ref)
        else:
            g.i('AJOUT.OBJ')
            g.vider()
            g.compte(nom + ' : accepté', nom + '.OBJ')
            g.sauver(nom)


def g_annuler():
    e = depart_fichier('pl_annuler', 'ENTIER.OBJ', {'ENTIER.OBJ': ENTIER, 'PETIT.OBJ': PETIT})

    def aller_retour(quoi):
        e.verif_etoile(quoi + ' : étoile')
        e.image_de(quoi)
        e.annuler()
        e.verif_etoile(quoi + ', un Ctrl+Z : le fichier')
        e.image_de(quoi + ', Ctrl+Z')
        e.annuler(True)
        e.verif_etoile(quoi + ', Ctrl+Y')
        e.image_de(quoi + ', Ctrl+Y')
        e.annuler()
    for quoi, f in (('R Z 90', lambda: e.r('R Z 90', 2, 90)), ('R X -90', lambda: e.r('R X -90', 0, -90)), ('S 200', lambda: e.taille('S 200', 200)),
                    ('S X 50', lambda: e.taille('S X 50', 50, 0))):
        e.tous()
        f()
        e.vider()
        aller_retour(quoi)
    e.i('PETIT.OBJ')
    e.vider()
    aller_retour('I')
    e.sauver('tout annulé')
    # ce qui ne bouge rien ne prend aucun niveau : après un seul vrai changement, un Ctrl+Z revient au fichier
    e.tous()
    e.r('R Z 90', 2, 90)
    for quoi, o, val in (('R 0', 'r', '0'), ('R 360', 'r', '360'), ('R -360', 'r', '-360'), ('S 100', 's', '100'), ('R sans angle', 'r', ''), ('S sans valeur', 's', '')):
        e.tous()
        e.ouvrir_outil(o, None, val)
        e.valider()
        e.s.touche(ECHAP) if ('Tourner' in e.lignes()[0] or 'Taille' in e.lignes()[0]) else None
    e.annuler()
    e.verif_etoile('R 0, 360, S 100... : aucun niveau, un Ctrl+Z revient au fichier')
    e.sauver('après ces riens')
    # un seul point choisi : ni R ni S ne le déplacent
    e.fichier_ouvert('ENTIER.OBJ') if e.s.fichier('ENTIER.OBJ') == ENTIER.encode() else None
    e.tous()
    e.vider()
    e.clic_sommet(0)
    e.ouvrir_outil('r', None, '90')
    e.valider()
    e.ouvrir_outil('s', None, '200')
    e.valider()
    e.vider()
    e.verif_etoile('un seul sommet : rien ne bouge, pas d\'étoile')
    # une opération après Ctrl+Z efface ce qui pouvait être refait
    e.tous()
    e.r('R Z 90', 2, 90)
    e.annuler()
    e.tous()
    e.taille('S 200', 200)
    e.annuler(True)
    e.vider()
    e.sauver('Ctrl+Y sans effet après une nouvelle branche')


def g_assemblage():
    piece = open(PIECE, encoding='latin-1').read()
    e = depart_fichier('pl_assemblage', 'PIECE.OBJ', {'PIECE.OBJ': piece, 'CUBE.OBJ': G.CUBE_T})
    ok('insérer PIECE.OBJ', e.i('PIECE.OBJ') is None)
    e.verif('la deuxième est choisie')
    e.placer(0, 800)                                        # écartée d'abord : R et S tournent autour de son centre, et on peut la rechoisir
    ok('R 90 autour de Z', e.r('assemblage : R', 2, 90) is None)
    if not e.sel:                                           # la saisie a pu vider la sélection : un sommet de la seconde, puis L
        ok('choisir la seconde pièce', e.morceau_(next(k for k in range(50, 100) if C.normale(e.verts, e.faces[k])[2] > 0.99)))
    ok('réduire à 50 %', e.taille('assemblage : S', 50) is None)
    if not e.sel:
        ok('rechoisir la seconde pièce', e.morceau_(next(k for k in range(50, 100) if C.normale(e.verts, e.faces[k])[2] > 0.99)))
    e.vider()
    e.compte('128 sommets, 224 arêtes, 100 faces, fermé', 'PIECE.OBJ')
    ok('modèle : 128 / 224 / 100, fermé', (len(e.verts), len(aretes(e.faces)), len(e.faces)) == (128, 224, 100) and ferme(e.faces))
    e.sauver('assemblage')
    data = e.s.fichier('PIECE.OBJ')
    e.fichier_ouvert('CUBE.OBJ')
    e.ouvrir('PIECE.OBJ', data)
    e.fil()
    e.compte('rouvert : 128 / 224 / 100, fermé', 'PIECE.OBJ')
    e.montre('rouvert')
    e.sauver('rouvert puis réécrit')
    ok('réécrit : octet pour octet', e.s.fichier('PIECE.OBJ') == data)
    e.propre('assemblage')


def traverses(verts, faces):
    b = []
    for f in faces:
        m = A.morceau(faces, set(f))
        if m not in [q for q, _, _ in b]:
            c = np.array([verts[i] for i in m])
            b.append((m, c.min(0), c.max(0)))
    return any((np.minimum(p[2], q[2]) > np.maximum(p[1], q[1])).all() for i, p in enumerate(b) for q in b[:i])


def g_hasard():
    rnd = random.Random(521)
    e = Placeur('pl_hasard', {'PETIT.OBJ': PETIT, 'NEGATIF.OBJ': NEGATIF})
    e.neuf()
    faits = []
    for n in range(36):
        quoi = rnd.choice(['inserer', 'quart', 'quart', 'angle', 'taille', 'taille', 'placer', 'annuler', 'annuler', 'refaire', 'garder'])
        if not e.faces:
            quoi = 'inserer'
        if quoi == 'inserer' and len(e.verts) > 60:
            quoi = 'annuler'
        faits.append('%d:%s' % (n, quoi))
        e.vider()
        if quoi == 'inserer':
            e.i(rnd.choice(['PETIT.OBJ', 'NEGATIF.OBJ']))
        elif quoi in ('annuler', 'refaire'):
            e.annuler(quoi == 'refaire')
        elif quoi == 'garder':
            e.sauver('hasard %d' % n)
        else:
            if rnd.random() < 0.5:
                e.tous()
            elif traverses(e.verts, e.faces):                    # deux formes qui se traversent : laquelle est devant n'est pas défini
                e.tous()
            elif not e.morceau_(rnd.randrange(len(e.faces))):
                continue
            if quoi == 'placer':
                e.placer(rnd.randrange(3), rnd.choice([-100, -50, 50, 100]))
                continue
            axe = rnd.randrange(3)
            if quoi == 'taille':
                pc, axe = rnd.choice([50, 75, 120, 150, 200]), rnd.choice([None, 0, 1, 2])
                faits[-1] += ' %s %s' % (pc, axe)
                r = e.taille('hasard %d' % n, pc, axe)
            else:
                angle = rnd.choice([90, 180, -90]) if quoi == 'quart' else round(rnd.uniform(-360, 360), 1)
                faits[-1] += ' %s %g' % ('XYZ'[axe], angle)
                r = e.r('hasard %d' % n, axe, angle)
            if r:
                e.dit('hasard %s' % faits[-1], r)
                e.s.touche(ECHAP)
        e.vider()
        if not e.compte('hasard %s' % faits[-1], e.nom_()):
            print('     suite : ' + ' | '.join(faits[-8:]))
            break
        if n % 7 == 6 and e.faces:
            e.sauver('hasard après %d opérations' % (n + 1))
            e.montre('hasard après %d opérations' % (n + 1))


GROUPES = dict(interne=g_interne, tourner=g_tourner, quarts=g_quarts, angles=g_angles, taille=g_taille, refus=g_refus, inserer=g_inserer,
               liste=g_liste, limites=g_limites, annuler=g_annuler, assemblage=g_assemblage, hasard=g_hasard)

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
