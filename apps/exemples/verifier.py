#!/usr/bin/env python3
"""verifier.py : relit les captures de essai.txt (build/exemples/e*.png) et vérifie ce que font SUIVRE.IRX et CUBE3D.IRX.
    python3 apps/exemples/verifier.py          (il faut numpy et Pillow : le python d'IM-1/.venv les a)"""
import os
import sys
import numpy as np
from PIL import Image

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'build', 'exemples')
ko = 0


def ouvre(nom):
    return np.array(Image.open(os.path.join(D, nom)).convert('RGB')).astype(int)


def verif(texte, ok, det=''):
    global ko
    print(('OK    ' if ok else 'ECHEC ') + texte + ('' if ok else '  -> ' + str(det)))
    ko += (not ok)


def rouge(img):
    """Boîte (x0, y0, x1, y1) et nombre des pixels du carré rouge (220, 30, 30) de Suivre."""
    m = (img[:, :, 0] > 200) & (img[:, :, 1] < 60) & (img[:, :, 2] < 60)
    ys, xs = np.nonzero(m)
    return (xs.min(), ys.min(), xs.max(), ys.max(), int(m.sum())) if len(xs) else None


FOND = ouvre('e0_depart.png')[700, 1200]                       # le bleu du bureau
e1, e2, e3, e4, e5, e6, e7 = (ouvre(n) for n in ('e1_glisse.png', 'e2_suivre_a.png', 'e3_suivre_b.png', 'e4_cube_a.png', 'e5_cube_b.png', 'e6_menu.png', 'e7_ferme.png'))
# Suivre : le carré rouge de 24 x 24 est centré sur le pointeur
for nom, img, (px, py) in (('e2', e2, (700, 150)), ('e3', e3, (760, 110))):
    r = rouge(img)
    verif('%s : un carré rouge de 24 x 24 (576 pixels, moins ceux du pointeur) : %s' % (nom, r), r is not None and r[2] - r[0] == 23 and r[3] - r[1] == 23 and r[4] >= 500, r)
    if r:
        cx, cy = (r[0] + r[2] + 1) // 2, (r[1] + r[3] + 1) // 2
        verif('%s : il est centré sur le pointeur (%d, %d) à 1 pixel près (obtenu %d, %d)' % (nom, px, py, cx, cy), abs(cx - px) <= 1 and abs(cy - py) <= 1, (cx, cy))
verif('le texte « Bouge la souris » est écrit en haut à gauche de la zone utile de Suivre (pixels sombres)', (e2[64:80, 556:680].sum(axis=2) < 200).sum() > 40)
# Cube : des lignes blanches sur noir, qui changent d'une image à l'autre
zone = lambda img: img[88:384, 70:370]                          # la zone utile de Cube (300 x 300 en (69, 86)), sans le bord
a, b = zone(e4), zone(e5)
blanc = (a.sum(axis=2) > 600).sum()
verif('Cube : des lignes blanches (%d pixels) sur fond noir, rien d\'autre que du noir et du blanc' % blanc, 200 < blanc < 6000 and ((a.sum(axis=2) == 0) | (a.sum(axis=2) == 765)).all(), blanc)
verif('Cube tourne : %d pixels changent entre deux captures à 0,4 s' % (a != b).any(axis=2).sum(), (a != b).any(axis=2).sum() > 400)
# le menu de la fenêtre (rapport 05 v0.7) : 152 x 44 en (556, 58), bord noir ; le pointeur (562, 51) cache le haut à gauche
noir = lambda px: (px.sum(axis=-1) == 0).all()
verif('menu de Suivre ouvert par son bouton : bord noir du rectangle de 152 x 44 en (556, 58)', noir(e6[101, 556:708]) and noir(e6[58:102, 707]) and noir(e6[70:102, 556]), '')
verif('… avec ses deux lignes écrites (pixels sombres dans chacune)', all((e6[63 + 18 * i:79 + 18 * i, 564:700].sum(axis=2) < 200).sum() > 30 for i in (0, 1)), '')
# la fermeture par la ligne « Fermer »
sv = e7[40:270, 548:860].copy()
sv[49:67, 52:65] = FOND                                          # sauf le pointeur, resté sur la ligne « Fermer » (600, 89)
verif('FERMER (menu de la fenêtre) : Suivre et son menu ont disparu, il ne reste que le fond bleu à leur place (hors pointeur)', (sv == FOND).all(), (sv != FOND).any(axis=2).sum())
verif('… et Cube tourne toujours (sa zone a encore des lignes blanches et diffère de e5)', (zone(e7).sum(axis=2) > 600).sum() > 200 and (zone(e7) != b).any(), '')
print('ECHECS : %d' % ko)
sys.exit(1 if ko else 0)
