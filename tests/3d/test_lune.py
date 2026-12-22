#!/usr/bin/env python3
"""test_lune.py : valide lune.py sur l'écran de la maquette (bureau.lune(18)) : recherche de texte, lecture des nombres, barre de carburant, statistiques."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import numpy as np     # noqa: E402
import lune as LU      # noqa: E402
import modeles6 as MO  # noqa: E402

bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


z = MO._zone(LU.W, LU.H, LU.B.lune(18))[:, :LU.W]
p = LU.chercher(z, LU.TEXTE_DEPART)
check('chercher : « Un bouton de la souris pour commencer » trouvé à (202, 46) dans lune(18) de la maquette', p == [(202, 46)], str(p))
check('chercher : un texte absent n\'est pas trouvé', LU.chercher(z, 'Ecrase') == [])
t = LU.tableau(z)
check('tableau : altitude 412, vitesse −18, score 0 lus sur l\'écran de la maquette', (t['altitude'], t['vitesse'], t['score']) == (412, -18, 0), str(t))
check('tableau : labels aux places de la maquette (14, 292), (320, 292), (320, 314), (590, 292)',
      t['pos']['carburant'] == (14, 292) and t['pos']['altitude'] == (320, 292) and t['pos']['vitesse'] == (320, 314) and t['pos']['score'] == (590, 292), str(t['pos']))
check('barre de carburant : 118 / 158 pleins dans la maquette', LU.barre_carburant(z) is not None and LU.barre_carburant(z)[1] == 118, str(LU.barre_carburant(z)))
for (a, v, s, c) in ((0, 0, 0, 0), (9999, -5, 1250, 158), (37, 12, 8, 60), (5, -1, 100, 3)):
    zm = LU.tableau_modele(a, v, s, c)
    tt = LU.tableau(zm)
    check('modèle du tableau (altitude %d, vitesse %d, score %d, carburant %d) relu à l\'identique' % (a, v, s, c), (tt['altitude'], tt['vitesse'], tt['score']) == (a, v, s) and LU.barre_carburant(zm)[1] == c, str(tt))
m = LU.tableau_modele()
check('le modèle du tableau de bord = les 72 lignes du bas de lune(18) hors du texte de départ, des nombres et de la barre : bords gris, trait clair',
      (m[LU.HV + 2, 5:12] == z[LU.HV + 2, 5:12]).all() and (m[LU.HV, :] == z[LU.HV, :]).all())
st = LU.stats_haut(z)
check('stats_haut : la maquette a un sol (≥ 500 pixels allumés) et un module (≥ 40 pixels autour de lui)', st['sol'] >= 500 and st['module'] >= 40, str(st))
sys.exit(1 if bad else 0)
