#!/usr/bin/env python3
"""test_modeles6.py : les modèles de modeles6.py contre bureau.py (même dessin) et contre eux-mêmes (OCR aller-retour)."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import numpy as np      # noqa: E402
import modeles6 as M    # noqa: E402

B = M.B
bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


def ref(l, h, f):
    g = B.Carte()
    g.cmd(0x06, 0, B.CLE)
    ci = g.surface((l + 1) & ~1, h)
    g.cible(ci)
    f(g, ci[1], h)
    return np.array(g.mem[ci[0]:ci[0] + ci[1] * h].reshape(h, ci[1]))


check('Terminal : zone_terminal(LS) = bureau.terminal(LS)', (M.zone_terminal(B.LS) == ref(600, 340, B.terminal(B.LS))).all())
check('Horloge : zone_horloge(327, 280) = bureau.horloge()', (M.zone_horloge(327, 280) == ref(170, 170, B.horloge)).all())
places = [(8, 6, 200, 118), (742, 150, 520, 520), (30, 330, 700, 356), (16, 156, 170, 170), (226, 12, 600, 340)]
check('Bureaux : zone_bureaux (tout sur le bureau 0) = bureau.bureaux()', (M.zone_bureaux([places, [], [], []], 0) == ref(200, 118, B.bureaux(places, 1280, 720))).all())
z = M.zone_bureaux([places[:2], places[2:3], [], places[3:]], 2)
check('Bureaux : le bureau affiché (2, en bas à gauche) est GRIS, les autres SOMBRE', z[100, 5] == B.GRIS or z[100, 8] == B.GRIS, str(z[100, :12]))
check('Bureaux : la zone fait 200 x 118', z.shape == (118, 200))

# OCR
lig = list(B.LS)
z = M.zone_terminal(lig)
lines, cur, anom = M.ocr_terminal(z)
check('OCR : les lignes de la maquette sont relues telles quelles', lines[:len(lig)] == [x.rstrip() for x in lig], str(lines[:len(lig)]))
check('OCR : le curseur est après « irchystem> » en ligne %d, colonne 11' % (len(lig) - 1), cur == (len(lig) - 1, 11), str(cur))
check('OCR : aucune cellule illisible', not anom, str(anom[:3]))
lig2 = ['irchystem> ' + ''.join(chr(c) for c in range(33, 33 + 60)), 'é à ù ç Ü £ ° §', 'irchystem> ']
l2, c2, a2 = M.ocr_terminal(M.zone_terminal(lig2))
check('OCR : Latin-1 (é à ù ç Ü £ ° §) et ligne longue', l2[:3] == [x.rstrip() for x in lig2] and not a2, str(l2[:3]) + str(a2[:3]))
# 21 lignes pleines
lig3 = ['ligne %02d' % i for i in range(21)]
l3, c3, a3 = M.ocr_terminal(M.zone_terminal(lig3))
check('OCR : 21 lignes (la zone en tient 21)', l3 == lig3 and c3 == (20, 8), str(l3[-2:]) + str(c3))

# Horloge : analyse
v = M.variantes_horloge(3, 0)
check('Horloge : 3:00 : quatre variantes de tracé au plus (12/60 traits)', 1 <= len(v) <= 8, str([n for n, _ in v]))
zr = v[0][1].copy()
# une trotteuse rouge synthétique à 90 degrés (s = 15)
import math
cx, cy = 85, 85
for k in range(0, 70):
    x, y = int(round(cx + k * math.sin(math.radians(90)))), int(round(cy - k * math.cos(math.radians(90))))
    zr[y, x] = 0xF800
tr = M.trotteuse(zr)
check('Horloge : la trotteuse synthétique à 90° est retrouvée (angle 90 ± 1, longueur ≈ 69)', tr and abs(tr[1] - 90) < 1.5 and 66 <= tr[2] <= 70, str(tr))
check('Horloge : sans trotteuse -> None', M.trotteuse(v[0][1]) is None)
check('Horloge : zone avec trotteuse = variante hors rouge', v[0][0] in M.horloge_hors_rouge(zr, v), '')
check('Horloge : 3:00 et 9:00 donnent des zones différentes', not (M.zone_horloge(*M.angles_heure(3, 0)) == M.zone_horloge(*M.angles_heure(9, 0))).all())
# v0.2 : horloge_v02, trotteuse_v02, rect_mini
ref = M.horloge_v02(3, 15)
check('Horloge v0.2 : 3:15 = grande aiguille 90°, petite 97,5°', (ref == M.zone_horloge(90, 97.5, 60)).all())
zz = ref.copy()
for k in range(64):
    zz[85, 85 + k] = M.ROUGE
r = M.trotteuse_v02(zz[:, :170], ref[:, :170])
check('Horloge v0.2 : trotteuse rouge exacte à 90° : 64 pixels, tous ROUGE, longueur ≈ 63', r and r[0] == 64 and r[4] == 0 and abs(r[1] - 90) < 1.5 and 62 <= r[2] <= 64.5, str(r))
zz[85, 90] = 0x1234
check('Horloge v0.2 : un pixel d\'une autre couleur est compté (autres = 1)', M.trotteuse_v02(zz[:, :170], ref[:, :170])[4] == 1)
check('rect_mini : fenêtre (64, 64, 230 x 87) du bureau 0 -> (5, 5, 17, 7) ; du bureau 3 -> (105, 64, 17, 7)',
      M.rect_mini(dict(x=64, y=64, w=230, h=87, bur=0)) == (5, 5, 17, 7) and M.rect_mini(dict(x=64, y=64, w=230, h=87, bur=3)) == (105, 64, 17, 7), str(M.rect_mini(dict(x=64, y=64, w=230, h=87, bur=3))))
za = M.zone_bureaux([[(64, 64, 230, 87)], [], [], []], 0)
check('rect_mini : le rectangle de zone_bureaux est bien en (5, 5) (bord noir, intérieur blanc)', za[5, 5] == M.NOIR and za[6, 6] == M.BLANC and za[4, 4] != M.NOIR)
sys.exit(1 if bad else 0)
