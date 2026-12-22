#!/usr/bin/env python3
"""banc8.py : le banc du Terminal (contrat 08 §8) : comme tests/apps/banc6.py (même carte graphique émulée, même moniteur, même émulateur im1rapide en timing « nouveau »),
mais la carte SD est faite avec mtools (sdcard8.py) et le pilote est API8 (fonctions 36 à 56). Les méthodes api() et carte_finale() sont celles de Banc6."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
APPS = os.path.join(ICI, '..', 'apps')
sys.path.insert(0, ICI)
sys.path.insert(0, APPS)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
import banc as BA                                   # noqa: E402
import banc6 as B6                                  # noqa: E402
import sdcard8 as SD8                               # noqa: E402
from im1emu import SDCard                           # noqa: E402
from im1rapide import SessionRapide, GfxCardRapide  # noqa: E402

BUILD = SD8.BUILD
SEC = 25_200_000                                    # cycles par seconde du processeur (60 images de 420 000)


class Banc8(B6.Banc6):
    def __init__(self, img, etape=None, monitor=None):
        """img : une image FAT32 déjà faite (sdcard8.creer) qui contient IRCHYS.IMX ; le moniteur est celui de IM1_DIR (comme tous les bancs)."""
        self.img = img
        self.attendu_dossier = None
        self.card = SDCard.from_image(img)
        self.carte = BA.CA.spec(etape)               # None : IM1_CARTE (défaut : étape 10)
        self.gfx = BA.CA.fabriquer(GfxCardRapide, etape)
        hexp = monitor or os.path.join(BA.IM1, 'monitor_uart.hex')
        self.s = SessionRapide(hexp, self.card, gfx=self.gfx, timing='nouveau')
        self.cpu = self.s.cpu
        self.cpu.sd_timing = True
        self.pos_uart = len(self.cpu.uart_tx)
        self.texte_uart = ''
        self.lignes_vues = 0

    def secondes(self):
        return self.cpu.cycles / SEC
