#!/usr/bin/env python3
"""test_outils.py : vérifie les OUTILS du banc (pas le noyau) sur de faux écrans fabriqués par le modèle : comparer(), variantes(), mesurer_fenetre(),
trouver_texte(), pose_pointeur(), cadre_array(). Sans émulateur."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import numpy as np      # noqa: E402
import ecran as E       # noqa: E402
import modele as M      # noqa: E402
import banc as BA       # noqa: E402
import scenarios as S   # noqa: E402
import progs as P       # noqa: E402

bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


class FauxBanc:
    """Un « écran » qui est celui du modèle (truth), avec un pointeur ; images() ne fait rien."""
    def __init__(self):
        self.truth = None
        self.pt = (0, 0)
        self.nimg = 0

    def ecran(self):
        return E.rgb(E.pose_pointeur(self.truth.image(pointeur=False), *self.pt))

    def ecran565(self):
        return BA.vers565(self.ecran())

    def images(self, n=1):
        self.nimg += n

    def messages(self):
        return []


class FauxEssai(S.Essai):
    def __init__(self):
        self.nom = 'faux'
        self.res, self.notes = [], []
        self.banc = FauxBanc()
        self.bur = M.Bureau()
        self.p = (100, 100)


e = FauxEssai()
a = e.bur.creer('ECHO', 0, 'Echo', 300, 160, P.ops_fixes(0))
b = e.bur.creer('ECHO2', 1, 'Deux', 240, 140, P.ops_fixes(1))
e.banc.truth = e.bur
e.banc.pt = (500, 300)
e.p = (500, 300)
check('comparer : l\'écran du modèle est reconnu', e.comparer('identique', pointeur=True))
e.banc.pt = (501, 300)
e.p = (500, 300)
check('comparer : pointeur à une autre place que celle attendue -> trouvé par le sprite, écran reconnu', e.comparer('pointeur voisin'))
e.res.clear()
vrai = M.Bureau()
vrai.fen = [M.Fen(g.prog, g.f, g.x, g.y, g.l, g.h, g.titre, g.ops) for g in e.bur.fen]
vrai.fen[0].ops = P.ops_fixes(2)
vrai.fen[-1].actif = True
e.banc.truth = vrai
r = e.comparer('différent', max_images=2)
check('comparer : une différence est détectée (ECHEC consigné)', r is False and e.res and not e.res[-1][0], str(e.res))
e.res.clear()
# variantes : vérité = aucune fenêtre active ; principal = b active
e.banc.truth = M.Bureau()
e.banc.truth.fen = [M.Fen(g.prog, g.f, g.x, g.y, g.l, g.h, g.titre, g.ops) for g in e.bur.fen]
e.banc.pt = (e.p[0], e.p[1])
e.notes.clear()
v1 = M.Bureau()
v1.fen = [M.Fen(g.prog, g.f, g.x, g.y, g.l, g.h, g.titre, g.ops) for g in e.bur.fen]
v1.etiquette = 'aucune active'
e.res.clear()
i = e.variantes('variante', [e.bur, v1])
check('variantes : le modèle principal ne colle pas (ECHO2 active) mais la variante « aucune active » oui', i == 1 and e.notes, str((i, e.notes, e.res)))

# mesurer_fenetre : une fenêtre seule, en plusieurs endroits, dont hors de l'écran
for (x, y) in ((100, 80), (1280 - 32, 300), (-250, 100), (40, -20), (600, 720 - 22), (1000, 100)):
    e2 = FauxEssai()
    f = e2.bur.creer('ECHO', 0, 'Echo', 300, 160, P.ops_fixes(0))
    f.x, f.y = x, y
    e2.banc.truth = e2.bur
    e2.banc.pt = (5, 700)
    mes = S.mesurer_fenetre(e2, f)
    check('mesurer_fenetre : cadre en (%d, %d)' % (x, y), mes == (x, y), str(mes))

# trouver_texte dans un faux menu
img = np.full((720, 1280), E.FOND, dtype=np.uint16)
g = E.B.Carte()
g.cible(g.surface(100, 100))
sfc = g.surface(200, 60)
g.cible(sfc)
g.rect(0, 0, 200, 60, E.GRIS)
g.texte(10, 8, 'Quitter Irchystem', E.NOIR, None)
g.texte(10, 28, 'Echo deux', E.NOIR, None)
bloc = np.array(g.mem[sfc[0]:sfc[0] + 200 * 60].reshape(60, 200))
img[500:560, 900:1100] = bloc
t = E.trouver_texte(img[480:600, 880:1120], 'Quitter Irchystem')
check('trouver_texte : « Quitter Irchystem » retrouvé en (910, 508)', [(x + 880, y + 480) for x, y in t] == [(910, 508)], str(t))
t = E.trouver_texte(img[480:600, 880:1120], 'Echo deux')
check('trouver_texte : « Echo deux » retrouvé', [(x + 880, y + 480) for x, y in t] == [(910, 528)], str(t))
check('trouver_texte : un texte absent n\'est pas trouvé', E.trouver_texte(img[480:600, 880:1120], 'Carre') == [])

# chercher_pointeur : bords
for (x, y) in ((0, 0), (1279, 719), (1268, 5), (640, 360)):
    im = E.pose_pointeur(np.full((720, 1280), E.FOND, dtype=np.uint16), x, y)
    check('chercher_pointeur en (%d, %d)' % (x, y), E.chercher_pointeur(im) == [(x, y)], str(E.chercher_pointeur(im)))

# hid
check('hid_lettre : AZERTY du moniteur (a = HID 0x14, q = 0x04, m = 0x33, z = 0x1A)', BA.hid_lettre('a') == 0x14 and BA.hid_lettre('q') == 4 and BA.hid_lettre('m') == 0x33 and BA.hid_lettre('z') == 0x1A)
check('hid_caractere : « 1 » = Maj + HID 0x1E, « & » = HID 0x1E', BA.hid_caractere('1') == (0x1E, True) and BA.hid_caractere('&') == (0x1E, False))
# vers565 ∘ rgb = identité sur tous les mots 565 possibles
allv = np.arange(65536, dtype=np.uint16).reshape(256, 256)
check('vers565(rgb(x)) = x pour les 65 536 couleurs', (BA.vers565(E.rgb(allv)) == allv).all())
sys.exit(1 if bad else 0)
