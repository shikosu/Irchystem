#!/usr/bin/env python3
"""banc6.py : le banc des applications (rapport 06) : comme tests/os/banc.py mais la carte SD est fabriquée avec sdcard.py (fichiers en plus, 300 fichiers,
fichiers effacés, CC.IMX/AS.IMX…) et le démarrage peut se faire SANS taper RUN (démarrage automatique §7)."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
import banc as BA                                   # noqa: E402
import sdcard as SD                                 # noqa: E402
import fat_img                                      # noqa: E402
from im1emu import SDCard                           # noqa: E402
from im1rapide import SessionRapide, GfxCardRapide, IM1Rapide   # noqa: E402

BUILD = SD.BUILD


class Banc6(BA.Banc):
    def __init__(self, noyau_imx, apps, demarre, nom='banc6', extra=None, supprimes=(), sans_invite=False, monitor=None, avant_extra=None, etape=None):
        """apps : {nom 8.3 : chemin} (fichiers ajoutés dans l'ordre) ; extra : [(nom, octets)] ajoutés APRÈS les apps (ordre = ordre dans le répertoire) ;
        supprimes : noms créés puis effacés ; sans_invite : ne pas attendre l'invite du moniteur (démarrage automatique) ; demarre : lignes de DEMARRE.TXT
        (None : pas de fichier)."""
        os.makedirs(BUILD, exist_ok=True)
        img = self.img = os.path.join(BUILD, nom + '.img')
        BA.make_image(img, size_mb=40, spc=8)
        fs = fat_img.load(img)
        if noyau_imx:
            SD.put(fs, 'IRCHYS.IMX', open(noyau_imx, 'rb').read())
        if demarre is not None:
            SD.put(fs, 'DEMARRE.TXT', ('\r\n'.join(demarre) + '\r\n').encode('latin-1'))
        for n, p in apps.items():
            SD.put(fs, n, open(p, 'rb').read())
        for x in (extra or []):
            if callable(x):
                x(fs)                       # p. ex. sdcard.speciales : entrées spéciales du répertoire
            else:
                SD.put(fs, x[0], x[1])
        for n in supprimes:
            SD.supprimer(fs, n)
        fat_img.save(fs, img)
        self.attendu_dossier = SD.attendu(img)
        self.card = SDCard.from_image(img)
        self.carte = BA.CA.spec(etape)               # None : IM1_CARTE (défaut : étape 10)
        self.gfx = BA.CA.fabriquer(GfxCardRapide, etape)
        hexp = monitor or os.path.join(BA.IM1, 'monitor_uart.hex')
        if sans_invite:
            s = SessionRapide.__new__(SessionRapide)           # SessionRapide.__init__ attend l'invite : ici on veut voir ce que fait le moniteur seul
            s.cpu = IM1Rapide(self.card, timing='nouveau')
            s.cpu.gfx = self.gfx
            s.card = self.card
            s.cpu.load_hex(hexp)
            cand = os.path.join(os.path.dirname(hexp), 'monitor_ext.hex')
            if os.path.exists(cand):
                s.cpu.load_ext_hex(cand)
            s.symbols = {}
            self.s = s
        else:
            self.s = SessionRapide(hexp, self.card, gfx=self.gfx, timing='nouveau')
        self.cpu = self.s.cpu
        self.cpu.sd_timing = True
        self.pos_uart = 0 if sans_invite else len(self.cpu.uart_tx)
        self.texte_uart = ''
        self.lignes_vues = 0

    def carte_finale(self, chemin=None):
        """L'état de la carte maintenant (l'image d'origine + les secteurs écrits depuis) : chemin d'un fichier image que fat_img sait lire."""
        chemin = chemin or self.img + '.fin'
        d = bytearray(open(self.img, 'rb').read())
        for lba, sec in self.card.sectors.items():
            o = (lba - getattr(self.card, 'image_off', 0)) * 512
            if 0 <= o <= len(d) - 512:
                d[o:o + 512] = sec
        open(chemin, 'wb').write(d)
        return chemin

    def api(self, prefixe, ligne, max_images=300):
        """Envoie une ligne de commande au pilote `prefixe` (API6 ou API7) et rend les messages @<prefixe> écrits jusqu'à « OK » (None si pas de réponse).
        API7 ne lit pas l'UART : « B » attend son prochain rapport spontané (toutes les 20 images) ; toute autre commande est exécutée par API6."""
        if prefixe == 'API7':
            if ligne != 'B':
                return self.api('API6', ligne, max_images)
            debut = len(self.messages())
            for _ in range(max_images):
                self.images(1)
                m = [x for x in self.messages()[debut:] if x[0] == 'API7']
                if m and m[-1][1:] == ['OK']:
                    return m[:-1]
            return None
        debut = len(self.messages())
        self.cpu.uart_rx.extend(ligne.encode('latin-1') + b'\r')
        for _ in range(max_images):
            self.images(1)
            m = [x for x in self.messages()[debut:] if x[0] == prefixe]
            if m and m[-1][1:] == ['OK']:
                return m[:-1]
        return None
