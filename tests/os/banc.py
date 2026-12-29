#!/usr/bin/env python3
"""banc.py : le banc d'essai d'Irchystem dans l'émulateur rapide d'IM-1 (rapport 05 §12) : carte SD en image FAT32 (IRCHYS.IMX, DEMARRE.TXT, les .IRX),
vrai moniteur (« RUN IRCHYS.IMX »), nouveau cœur avec caches et exécution depuis la SDRAM, carte graphique émulée choisie par IM1_CARTE (défaut : l'étape 10, GfxCardRapide).
Le banc tourne image par image (420 000 cycles) et sait : bouger la souris, appuyer, taper une touche, prendre l'écran, lire l'UART.
Il ne lit RIEN du noyau : seulement ce que le contrat promet (UART, écran, SD)."""
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import carte as CA                                   # noqa: E402  (IM1_CARTE : la carte émulée ; IM1_DIR : les outils)
OUTILS = CA.dossier_outils()
IM1 = CA.dossier_im1()
sys.path.insert(0, OUTILS)
os.environ['PATH'] = '/opt/homebrew/sbin:/opt/homebrew/bin:' + os.environ.get('PATH', '')
import numpy as np                                   # noqa: E402
import fat_img                                       # noqa: E402
from fs_test_util import make_image                  # noqa: E402
from im1emu import SDCard, FRAME_CYCLES              # noqa: E402
from im1rapide import SessionRapide, GfxCardRapide, Halt   # noqa: E402

BUILD = os.path.join(ICI, 'sortie')
F = FRAME_CYCLES


def vers565(img24):
    """RGB 24 bits de la carte -> RGB565 (l'inverse exact de ecran.rgb)."""
    i = img24.astype(np.uint32)
    return (((i >> 16 & 255) >> 3) << 11 | ((i >> 8 & 255) >> 2) << 5 | ((i & 255) >> 3)).astype(np.uint16)


# La disposition du clavier est celle du MONITEUR (contrat 05 §8) : AZERTY, table de outils/gen_tables.py (HID -> Latin-1, sans et avec Maj).
from gen_tables import N as TAB_N, S as TAB_S        # noqa: E402


def hid_caractere(c):
    """(code HID, Maj ?) qui donne le caractère `c` (Latin-1) avec le clavier AZERTY du moniteur."""
    o = ord(c)
    for h in sorted(TAB_N):
        if TAB_N[h] == o and h < 0x54:                        # le bloc principal d'abord (le pavé numérique a aussi des chiffres sans Maj)
            return h, False
    for h in sorted(TAB_S):
        if TAB_S[h] == o and h < 0x54:
            return h, True
    for h in sorted(TAB_N):
        if TAB_N[h] == o:
            return h, False
    raise ValueError('pas de touche pour %r' % c)


# AltGr (contrat 05 §8, version 0x0F01) : la rangée des chiffres d'un clavier AZERTY de PC
ALTGR = {'~': 0x1F, '#': 0x20, '{': 0x21, '[': 0x22, '|': 0x23, '`': 0x24, '\\': 0x25, '^': 0x26, '@': 0x27, ']': 0x2D, '}': 0x2E}


def hid_lettre(c):
    """Le code HID de la touche qui donne la lettre `c` (minuscule, sans Maj) : sur AZERTY la touche « a » est le HID 0x14, pas 0x04."""
    h, maj = hid_caractere(c.lower())
    assert not maj
    return h


class Banc:
    def __init__(self, noyau_imx, fichiers, demarre=None, nom='banc', etape=None):
        """noyau_imx : chemin de IRCHYS.IMX ; fichiers : {nom 8.3 : chemin} (les .IRX) ; demarre : liste de lignes de DEMARRE.TXT (None : pas de fichier)."""
        os.makedirs(BUILD, exist_ok=True)
        img = self.img = os.path.join(BUILD, nom + '.img')
        make_image(img, size_mb=40, spc=8)
        fs = fat_img.load(img)
        fs.put('IRCHYS.IMX', open(noyau_imx, 'rb').read())
        if demarre is not None:
            fs.put('DEMARRE.TXT', ('\r\n'.join(demarre) + '\r\n').encode('latin-1'))
        for n, p in fichiers.items():
            fs.put(n, open(p, 'rb').read())
        fat_img.save(fs, img)
        self.card = SDCard.from_image(img)
        self.carte = CA.spec(etape)                  # None : celle de IM1_CARTE (défaut : l'étape 10) ; 9 ou 10 : ce que le banc exige
        self.gfx = CA.fabriquer(GfxCardRapide, etape)
        self.s = SessionRapide(os.path.join(IM1, 'monitor_uart.hex'), self.card, gfx=self.gfx, timing='nouveau')
        self.cpu = self.s.cpu
        self.cpu.sd_timing = True
        self.pos_uart = len(self.cpu.uart_tx)
        self.texte_uart = ''
        self.lignes_vues = 0

    # ---- le temps ----
    def avancer(self, cycles):
        cpu = self.cpu
        cible = cpu.cycles + int(cycles)
        try:
            cpu.run(1 << 60, cible)
        except Halt as e:
            raise RuntimeError('le processeur s\'est arrêté : %s | UART : %r' % (e, self.uart()[-300:]))

    def images(self, n=1):
        self.avancer(n * F)

    def demarrer(self, commande='RUN IRCHYS.IMX', max_images=600, pret=None):
        """Tape la commande au moniteur ; attend que la carte affiche une image F16 (GFX_DISP[1:0] = 1) puis `pret()` ; rend le nombre d'images."""
        self.cpu.uart_rx.extend(commande.encode() + b'\r')
        for k in range(max_images):
            self.images(1)
            disp = self.gfx.display_state(self.cpu.cycles)[0]
            if disp & 3 == 1 and (pret is None or pret()):
                return k + 1
        raise TimeoutError('le noyau n\'a pas mis d\'image F16 en %d images ; UART : %r' % (max_images, self.uart()[-400:]))

    # ---- l'UART ----
    def uart(self):
        self.texte_uart = bytes(self.cpu.uart_tx[self.pos_uart:]).decode('latin-1').replace('\r\n', '\n')
        return self.texte_uart

    def messages(self):
        """Les lignes « @NOM ... » de l'UART, toutes depuis le départ : liste de listes de mots."""
        t = self.uart()
        t = t[:t.rfind('\n') + 1]                 # sans la dernière ligne si elle n'est pas finie (pas de \n) : l'image peut couper l'UART au milieu d'un « @ »
        return [l[1:].split() for l in t.split('\n') if l.startswith('@')]

    def nouveaux(self):
        """Les messages « @ » arrivés depuis le dernier appel."""
        m = self.messages()
        res = m[self.lignes_vues:]
        self.lignes_vues = len(m)
        return res

    # ---- les entrées ----
    def souris(self, dx, dy, b=0):
        self.cpu.souris(dx, dy, b)

    def bouger(self, dx, dy, b=0, images_par_pas=1):
        """Déplace de (dx, dy) en rapports de ±127 au plus, un par image, boutons b tenus."""
        while dx or dy:
            sx = max(-127, min(127, dx))
            sy = max(-127, min(127, dy))
            self.souris(sx, sy, b)
            dx -= sx
            dy -= sy
            self.images(images_par_pas)

    def bouton(self, b):
        """Change l'état des boutons sans bouger ; une image."""
        self.souris(0, 0, b)
        self.images(2)

    def clic(self, b=1, duree=3):
        self.souris(0, 0, b)
        self.images(duree)
        self.souris(0, 0, 0)
        self.images(duree)

    def touche(self, hid, mods=(), duree=2):
        """Une touche HID avec des modificateurs (codes 0xE0-0xE7) tenus."""
        for m in mods:
            self.cpu.touche(m, True)
        self.images(1)
        self.cpu.touche(hid, True)
        self.images(duree)
        self.cpu.touche(hid, False)
        self.images(1)
        for m in mods:
            self.cpu.touche(m, False)
        self.images(1)

    def taper(self, texte):
        for c in texte:
            if c in ALTGR and c != '^':
                self.touche(ALTGR[c], (0xE6,))
                continue
            h, maj = hid_caractere('\r' if c == '\n' else c)
            self.touche(h, (0xE1,) if maj else ())

    # ---- l'écran ----
    def ecran(self):
        """L'écran de la carte maintenant : tableau (720, 1280) d'entiers RGB 24 bits."""
        return np.array(self.gfx.screen(self.cpu.cycles), dtype=np.uint32)

    def ecran565(self):
        return vers565(self.ecran())

    def etat_affichage(self):
        disp, bh, bl, w, h = self.gfx.display_state(self.cpu.cycles)[:5]
        return dict(disp=disp, base=(bh << 16) | bl, w=w, h=h)


if __name__ == '__main__':
    print('banc.py : bibliothèque ; voir scenarios.py')
