#!/usr/bin/env python3
"""scenarios9.py : les bancs S90 (gif), S91 (play : PLAY.IMX et FILM.IMX), S92 (run, erreurs, la banque des images d'un GIF), S93 (le bureau revient tel qu'il était) et S94 (Médias, le GIF en fenêtre) du contrat 09 (rapports/09_medias.md §6 et §9).

    python3 scenarios9.py [--noyau IRCHYS.IMX] [--apps DIR] [--medias DIR] [S90 | S93 ...]

Chaque image vue à l'écran est comparée au CONTENU DU FICHIER, relu par les décodeurs de référence d'IM-1 (mkgif.lire_ima, mkimv.read_imv, mkfilm.lire), jamais par les
programmes essayés. Les médias sont ceux de Téo, dans IM1_FILMS (défaut : ~/Documents/IM-1), en lecture seule. IM1_CARTE et IM1_DIR comme tous les bancs.
--medias : le dossier de GIF.IMX, PLAY.IMX et FILM.IMX (défaut : exemples/ d'IM-1-irchystem) ; un vieux GIF.IMX, qui ne lit pas la banque, doit faire échouer S90 et S93."""
import argparse
import itertools
import os
import re
import struct
import sys
import traceback

import numpy as np

import scenarios8t as T
import scenarios8 as S8
import sdcard8 as SD8
import banc as BA

DOCS = os.path.expanduser('~/Documents')
MEDIAS = [os.environ.get('IM1_MEDIAS', os.path.join(DOCS, 'IM-1-irchystem', 'exemples'))]          # la même variable qu'os/faire.sh
FILMS = os.environ.get('IM1_FILMS', os.path.join(DOCS, 'IM-1'))
sys.path.append(os.path.join(DOCS, 'IM-1-irchystem', 'outils'))
import mkgif     # noqa: E402
import mkimv     # noqa: E402
import mkfilm    # noqa: E402
import gfx_model as GM    # noqa: E402

FEMME = os.path.join(FILMS, 'FEMME.IMA')
PYRA = os.path.join(FILMS, 'convertis', 'PYRA-FLI.IMV')
PYRAGIF = os.path.join(FILMS, 'convertis', 'PYRA-GIF.IMA')
JAMI1 = os.path.join(FILMS, 'jami.IMV')
JAMI = os.path.join(FILMS, 'convertis', 'JAMI44.IMV')
ESPACE = 0x2C


def octets(p):
    with open(p, 'rb') as fh:
        return fh.read()


def ima_trop_long():
    """Un .IMA correct de 224 images noires : 448 banques, plus que ce qu'Irchystem peut jamais donner."""
    h = [0x494D, 0x4131, 1, 256, 144, 224, 1, 0] + [0] * 24 + [2] * 224
    return struct.pack('>256H', *h) + bytes(224 * 18432)


class Essai9(T.EssaiT):
    def __init__(self, nom, noyau, fichiers=()):
        prog = [('f', n, octets(os.path.join(MEDIAS[0], n))) for n in ('GIF.IMX', 'PLAY.IMX', 'FILM.IMX')]
        super().__init__(nom, noyau, fichiers=prog + list(fichiers))

    def rgb(self):
        a = self.banc.ecran()
        return np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], -1).astype(np.uint8)

    def disp(self):
        return self.banc.etat_affichage()['disp'] & 3

    def lance(self, cmd, disp, max_images=300):
        """Tape cmd, attend que le programme montre une image (affichage `disp`, écran pas uni) ; rend le nombre d'images d'écran attendues, ou None."""
        self.taper_t(cmd)
        self.entree_t()
        vu = False
        for k in range(max_images):
            self.banc.images(1)
            if self.disp() == disp and (vu or disp == 0 or self.banc.etat_affichage()['w'] == 640):
                vu = True
                e = self.rgb()
                if len(np.unique(e[::16, ::16].reshape(-1, 3), axis=0)) > 3:
                    return k
        return None

    def ouvrir(self, progs):
        """Lance des programmes à fenêtre au 2e plan ; leur fenêtre peut couvrir le Terminal : on le remet devant avant d'attendre l'invite."""
        for p in progs:
            self.taper_t(p + ' &')
            self.entree_t()
            self.banc.images(60)
            self.activer_terminal()
            r = self.attendre_invite(200, p + ' &')
            if not r.ok:
                raise S8.Bloque('pas d\'invite après « %s & » : %s' % (p, r.lignes[:4]))
        self.efface()

    def arret(self, cmd, max_images=300):
        self.banc.touche(ESPACE)
        return self.attendre_invite(max_images, cmd)

    def suivre(self, refs, n, pas):
        """n captures espacées de `pas` balayages : le numéro de l'image du fichier montrée à chaque fois (-1 : aucune, à l'identique)."""
        out, d = [], 0                                         # des images du fichier peuvent être identiques : on prend la première à partir de la précédente
        for _ in range(n):
            e = self.rgb()
            net = bool((e.reshape(144, 5, 256, 5, 3) == e[::5, None, ::5, None]).all())     # × 5, plein écran, sans déchirure
            p = e[::5, ::5]
            m = len(refs)
            k = next((j % m for j in range(d, d + m) if np.array_equal(refs[j % m], p)), -1) if net else -1
            out.append(k)
            d = max(k, 0)
            self.banc.images(pas)
        return out

    def bureau_revenu(self, quoi, r, bilan):
        self.ok('%s : le bureau revient (image F16 1280 x 720) et le Terminal rend son invite' % quoi, r.ok and self.disp() == 1 and self.banc.etat_affichage()['w'] == 1280,
                '%s %s' % (r.lignes[:4], self.banc.etat_affichage()))
        self.ok('%s : le bilan du programme est écrit dans le Terminal : « %s »' % (quoi, bilan), any(bilan in l for l in r.sortie), str(r.sortie))


def S90a_gif_court(noyau):
    """S90 : gif femme.ima (24 images) : chaque image vue est une image du fichier, dans l'ordre ; une touche arrête ; deux fois de suite."""
    e = Essai9('S90a', noyau, [('f', 'FEMME.IMA', octets(FEMME))])
    e.boot_t()
    ima = mkgif.lire_ima(FEMME)
    refs = [mkgif.rendre_rgb(x, ima['palette']) for x in ima['frames']]
    for tour in (1, 2):
        k = e.lance('gif femme.ima', 0)
        e.ok('tour %d : le GIF paraît' % tour, k is not None, str(k))
        v = e.suivre(refs, 26, 3)
        d = [(b - a) % 24 for a, b in zip(v, v[1:])]             # une image dure 2 ou 3 balayages, un doublon retarde le numéro vu
        e.ok('tour %d : 26 captures, toutes égales au pixel près à une image du fichier, dans l\'ordre' % tour, -1 not in v and all(x <= 5 for x in d) and len(set(v)) >= 7, str(v))
        r = e.arret('gif femme.ima')
        e.bureau_revenu('tour %d' % tour, r, '0 en retard (arrete)')
        e.egal('tour %d : code 0' % tour, e.code(), 0)
    return e


def S90b_gif_long(noyau):
    """S90 : un GIF de 144 images (288 banques) avec trois autres programmes ouverts ; puis un GIF trop long, refusé."""
    e = Essai9('S90b', noyau, [('f', 'PYRA.IMA', octets(PYRAGIF)), ('f', 'LONG.IMA', ima_trop_long())])
    e.boot_t()
    ima = mkgif.lire_ima(PYRAGIF)
    refs = [mkgif.rendre_rgb(x, ima['palette']) for x in ima['frames']]
    e.ouvrir(('carre', 'grand', 'echo.irx'))
    k = e.lance('gif pyra.ima', 0, 600)
    e.ok('144 images : le GIF paraît', k is not None, str(k))
    v = e.suivre(refs, 12, 7)
    e.ok('144 images : 12 captures, toutes dans le fichier, en avançant', -1 not in v and all(0 <= (b - a) % 144 < 12 for a, b in zip(v, v[1:])), str(v))
    r = e.arret('gif pyra.ima')
    e.bureau_revenu('144 images', r, '0 en retard (arrete)')
    r = e.cmd('gif long.ima')
    e.ok('224 images : refusé, avec le message', r.ok and any("trop d'images" in l for l in r.sortie), str(r.sortie))
    e.egal('224 images : code 1', e.code(), 1)
    return e


def S91a_play(noyau):
    """S91 : play sur une vidéo IMV1 sans son (PLAY.IMX), dans un dossier, jusqu'à la fin."""
    e = Essai9('S91a', noyau, [('d', 'FILMS'), ('f', 'FILMS/PYRA.IMV', octets(PYRA))])
    e.boot_t()
    h, g = mkimv.read_imv(PYRA)
    pal = mkimv.header_palette(h)
    refs = [mkimv.render_rgb4(s, pal) for s, a in g]
    k = e.lance('play films/pyra.imv', 0)
    e.ok('la vidéo paraît', k is not None, str(k))
    v = e.suivre(refs, 20, 11)
    e.ok('20 captures, toutes égales au pixel près à une image du fichier, en avançant de 5 ou 6 (30 images/s)', -1 not in v and all(4 <= b - a <= 7 for a, b in zip(v, v[1:])), str(v))
    r = e.attendre_invite(400, 'play films/pyra.imv')
    e.bureau_revenu('fin de la vidéo', r, '144 images, 0 en retard, 0 coupure(s) du son')
    e.ok('le son est coupé, ampli éteint', e.banc.cpu.aud_play == 0 and e.banc.cpu.aud_amp == 0)
    e.egal('code 0', e.code(), 0)
    e.essai('le Terminal est revenu dans son dossier', 'pwd', ['/'])
    return e


def S91b_film(noyau):
    """S91 : play sur une vidéo IMV2 (FILM.IMX, 320 x 180 en 65 536 couleurs), arrêtée par une touche."""
    e = Essai9('S91b', noyau, [('f', 'JAMI44.IMV', octets(JAMI))])
    e.boot_t()
    g = mkfilm.lire(JAMI)
    next(g)
    refs = np.stack([mkfilm.rvb(im) for im, a in g]).astype(np.int16)
    k = e.lance('play jami44.imv', 1)
    e.ok('le film paraît (F16, 640 x 360 doublé)', k is not None and e.banc.etat_affichage()['w'] == 640, str(e.banc.etat_affichage()))
    e.ok('le son joue, ampli allumé', e.banc.cpu.aud_play == 1 and e.banc.cpu.aud_amp == 1)
    v, err = [], []
    for _ in range(10):
        p = e.rgb().reshape(180, 4, 320, 4, 3).mean((1, 3))
        d = np.abs(refs - p).mean((1, 2, 3))              # la carte lisse en agrandissant : l'image la plus proche, pas l'égalité
        v.append(int(d.argmin()))
        err.append(round(float(d.min()), 1))
        e.banc.images(11)
    e.ok('10 captures : l\'image du fichier la plus proche avance de 5 ou 6, écart moyen sous 6 sur 255', all(3 <= b - a <= 8 for a, b in zip(v, v[1:])) and max(err) < 6, '%s %s' % (v, err))
    r = e.arret('play jami44.imv')
    e.bureau_revenu('arrêt', r, '0 en retard, 0 coupure(s) du son (arrete)')
    e.ok('le son est coupé', e.banc.cpu.aud_play == 0 and e.banc.cpu.aud_amp == 0)
    return e


def S91c_play_son(noyau):
    """S91 : play sur jami.IMV (IMV1, 16 couleurs, son, 7 040 images) : 15 s de vidéo, le son sans coupure, puis une touche."""
    e = Essai9('S91c', noyau, [('f', 'JAMI.IMV', octets(JAMI1))])
    e.boot_t()
    h, g = mkimv.read_imv(JAMI1)
    pal = mkimv.header_palette(h)
    refs = [mkimv.render_rgb4(s, pal) for s, a in itertools.islice(g, 520)]
    k = e.lance('play jami.imv', 0, 600)
    e.ok('la vidéo paraît', k is not None, str(k))
    e.ok('le son joue, ampli allumé', e.banc.cpu.aud_play == 1 and e.banc.cpu.aud_amp == 1)
    e.banc.images(300)
    v = e.suivre(refs, 30, 20)
    d = [b - a for a, b in zip(v, v[1:])]
    e.ok('30 captures en 10 s, toutes égales au pixel près à une image du fichier, à 30 images/s', -1 not in v and all(5 <= x <= 15 for x in d) and 285 <= v[-1] - v[0] <= 295, str(v))
    r = e.arret('play jami.imv')
    e.bureau_revenu('arrêt', r, '0 en retard, 0 coupure(s) du son (arrete)')
    e.ok('le son est coupé, ampli éteint', e.banc.cpu.aud_play == 0 and e.banc.cpu.aud_amp == 0)
    return e


def S92_run_erreurs(noyau):
    """S92 : run, et les fautes de gif et play : rien ne prend l'écran, un message, un code."""
    e = Essai9('S92', noyau, [('f', 'FEMME.IMA', octets(FEMME)), ('f', 'PYRA.IMV', octets(PYRA)), ('d', 'SOUS')])
    e.boot_t()
    e.essai('gif sans fichier', 'gif', ['gif : il manque le nom du fichier'], 2)
    e.essai('gif absent', 'gif rien.ima', ['RIEN.IMA : fichier introuvable'], 1)
    e.essai('gif sur un dossier', 'gif sous', ["SOUS : c'est un dossier"], 1)
    e.essai('gif sur une vidéo', 'gif pyra.imv', ["PYRA.IMV : ce n'est pas un GIF (.IMA)"], 1)
    r = e.cmd('play femme.ima')
    e.ok('play sur un GIF : refusé', len(r.sortie) == 1 and r.sortie[0].startswith("FEMME.IMA : ce n'est pas une vid"), str(r.sortie))
    e.essai('run sans programme', 'run', ['run : il manque un argument'], 2)
    e.essai('run absent', 'run rien.imx', ['RIEN.IMX : fichier introuvable'], 127)
    e.ok('le bureau n\'a pas quitté l\'écran', e.disp() == 1)
    k = e.lance('run gif.imx femme.ima 32', 0)
    e.ok('run gif.imx femme.ima 32 : le GIF paraît', k is not None)
    r = e.arret('run gif.imx femme.ima 32')
    e.bureau_revenu('run gif.imx, avec une banque interdite (ignorée)', r, '0 en retard (arrete)')
    k = e.lance('run play pyra.imv', 0)
    e.ok('run play pyra.imv (sans .IMX) : la vidéo paraît', k is not None)
    r = e.arret('run play pyra.imv')
    e.bureau_revenu('run play', r, '(arrete)')
    return e


def S92b_banque_du_gif(noyau):
    """S92b : GIF.IMX lancé sans banque, ou avec une banque interdite, par le Terminal ou par un programme : le noyau donne la première banque permise ; il survit et les programmes ouverts ne changent pas."""
    T.P8.compiler('PLEIN8', open(os.path.join(T.P8.SRC, 'PLEIN8.c')).read())
    e = Essai9('S92b', noyau, [('f', 'FEMME.IMA', octets(FEMME)), ('f', 'PLEIN8.IRX', octets(os.path.join(T.P8.GEN, 'PLEIN8.IRX')))])
    e.boot_t()
    e.deplacer_terminal(300, 260)
    e.ouvrir(('carre', 'carre'))

    def photo():                                           # les programmes des places 1 et 2
        return np.array(np.frombuffer(e.banc.cpu._sdram, dtype=np.uint16)[(80 << 13):(112 << 13)])

    def images_en(b):                                      # combien de mots non nuls à partir de la banque b (2 banques par image)
        return np.count_nonzero(np.frombuffer(e.banc.cpu._sdram, dtype=np.uint16)[(b << 13):(b + 48 << 13)])
    e.banc.images(30)
    s0 = photo()
    e.ok('deux programmes ouverts, banque 320 vide au départ', np.count_nonzero(s0) > 100 and images_en(320) == 0)
    for cmd, titre in (('run /gif.imx femme.ima', 'un chemin, sans banque'), ('run /gif.imx femme.ima 32', 'un chemin, banque 32'), ('run gif femme.ima', 'sans .IMX ni banque'),
                       ('plein8 a', 'plein() sans banque'), ('plein8 b', 'plein() avec un chemin, des espaces et la banque 32'), ('plein8 c', 'plein() avec la banque 320'),
                       ('plein8 d', 'outil() sans banque'), ('plein8 e', 'plein() avec une ligne de 74 caractères')):       # e : refusé jusqu'à 0x0C02 ; le noyau n'allonge plus la ligne (rapport 09 §10.1)
        n = len(e.banc.uart())
        if cmd == 'plein8 d':                              # outil() garde l'écran d'Irchystem : on laisse le GIF charger et jouer
            e.taper_t(cmd)
            e.entree_t()
            e.banc.images(150)
            k = 0
        else:
            k = e.lance(cmd, 0)
        e.ok('%s : le GIF joue' % titre, k is not None and 'femme.ima : chargement' in e.banc.uart()[n:].lower(), e.banc.uart()[n:][-200:])
        r = e.arret(cmd)
        u = e.banc.uart()[n:]
        e.ok('%s : le bureau revient, sans redémarrage' % titre, r.ok and e.disp() == 1 and 'Moniteur' not in u, '%s %s' % (r.lignes[:4], u[-200:]))
        if cmd.startswith('plein8'):
            e.ok('%s : le programme reprend après l\'appel' % titre, '@PLEIN8 %s ' % cmd[-1] in u, u[-200:])
        e.ok('%s : les programmes ouverts n\'ont pas changé' % titre, np.array_equal(s0, photo()))
        if cmd == 'plein8 b':
            e.ok('jusqu\'ici, rien dans les banques 320 et suivantes', images_en(320) == 0)
        if cmd == 'plein8 c':
            e.ok('la banque 320, permise, est gardée : les images y sont', images_en(320) > 10000, str(images_en(320)))
        e.efface()
    e.essai('le Terminal répond encore', 'echo fini', ['fini'], 0)
    return e


def S93_bureau_intact(noyau):
    """S93 : trois programmes ouverts : leurs banques et leurs fenêtres sont les mêmes après gif, play et film ; souris et compilation marchent encore."""
    e = Essai9('S93', noyau, [('f', 'FEMME.IMA', octets(FEMME)), ('f', 'PYRA.IMV', octets(PYRA)), ('f', 'JAMI44.IMV', octets(JAMI))])
    e.boot_t()
    e.deplacer_terminal(300, 260)
    e.ouvrir(('carre', 'carre', 'echo.irx'))
    x, y = e.x0 - 5, e.y0 - 22                             # le cadre du Terminal, effacé de la comparaison

    def photo():
        s = np.array(np.frombuffer(e.banc.cpu._sdram, dtype=np.uint16)[(80 << 13):(128 << 13)])       # les places 1, 2 et 3 (le Terminal est en 0 ; les places libres, elles, peuvent servir au GIF)
        a = e.banc.ecran().copy()
        a[y:y + 370, x:x + 612] = 0
        return s, a
    ps = e.cmd('ps').sortie
    e.ok('ps : trois programmes ouverts en plus du Terminal, aux places 1, 2 et 3', [l.split()[0] for l in ps if '.IRX' in l][1:] == ['1', '2', '3'], str(ps))
    e.efface()
    e.banc.images(30)
    s0, a0 = photo()
    e.ok('trois fenêtres d\'essai à l\'écran, leurs programmes en SDRAM', len(np.unique(a0)) > 3 and np.count_nonzero(s0) > 500)
    for cmd, disp in (('gif femme.ima', 0), ('play pyra.imv', 0), ('play jami44.imv', 1)):
        k = e.lance(cmd, disp)
        e.banc.images(40)
        r = e.arret(cmd)
        e.banc.images(4)
        s1, a1 = photo()
        e.ok('%s : le programme a joué, l\'invite revient' % cmd, k is not None and r.ok, str(r.lignes[:5]))
        e.ok('%s : les banques des autres programmes n\'ont pas changé' % cmd, np.array_equal(s0, s1), '%d mots' % np.count_nonzero(s0 != s1))
        e.ok('%s : l\'écran hors du Terminal est le même au pixel près' % cmd, np.array_equal(a0, a1), '%d pixels' % np.count_nonzero(a0 != a1))
        e.efface()
    e.deplacer_terminal(-40, 10)
    e.essai('la souris déplace encore la fenêtre, le Terminal répond', 'echo fini', ['fini'], 0)
    e.efface()
    m = [int(x.group(1)) for x in (re.search(r'pile du noyau +(\d+)', l) for l in e.cmd('mem').sortie) if x]
    e.ok('mem : la pile du noyau garde au moins 100 mots jamais touchés (%s)' % m, bool(m) and m[0] >= 100)
    return e


# ---- partie B : Médias et le GIF en fenêtre (rapport 09 §9) ----
MX, MY = 64 + 5, 64 + 22                                   # la zone utile de « Médias » : 2e fenêtre ouverte, en cascade
GX, GY = 64 + 330 + 8 + 5, 64 + 22                         # celle du GIF, à droite


def f16(rgb):
    """Une image de quartets (0 à 15) vue par la carte : rvb(17 r, 17 v, 17 b) de libirx, puis RGB565 -> RGB 8 bits par répétition des bits."""
    r, v, b = [rgb[..., k].astype(np.int32) * 17 for k in range(3)]
    r, v, b = r >> 3, v >> 2, b >> 3
    return np.stack([r << 3 | r >> 2, v << 2 | v >> 4, b << 3 | b >> 2], -1).astype(np.uint8)


class EssaiM(Essai9):
    def ouvre_medias(self, cmd='medias &'):
        self.deplacer_terminal(560, 300)
        self.taper_t(cmd)
        self.entree_t()
        self.banc.images(40)

    def zone(self, x, y, l, h):
        return self.rgb()[y:y + h, x:x + l]

    def lignes(self):
        """Les lignes de la liste, lues à l'écran (la police du noyau), sans les espaces du bout."""
        g = (self.zone(MX + 15, MY + 21, 37 * 8, 256).astype(int).sum(2) < 200)
        s = (self.zone(MX + 15, MY + 21, 37 * 8, 256).astype(int).sum(2) > 700)
        out = []
        for i in range(16):
            m = g[16 * i:16 * i + 16]
            if not m.any():
                m = s[16 * i:16 * i + 16] if not s[16 * i:16 * i + 16].all() else m       # la ligne choisie : blanc sur sombre
            out.append(''.join(self.car(m[:, 8 * k:8 * k + 8]) for k in range(37)).rstrip())
        while out and not out[-1]:
            out.pop()
        return out

    def car(self, m):
        t = [int(''.join('1' if b else '0' for b in l), 2) for l in m]
        if not any(t):
            return ' '
        p = GM.load_font(os.path.join(FILMS, 'font_ref.hex'))
        return next((chr(c) for c in list(range(33, 127)) + [0xE9] if list(p[16 * c:16 * c + 16]) == t), '?')

    def clic_ligne(self, i, video=False):
        self.vers(MX + 130, MY + 21 + 16 * i + 8)
        self.banc.clic(1)
        if not video:                                      # en plein écran, les mouvements de la souris sont perdus (§4)
            self.vers(1270, 712)

    def gif(self):
        return self.zone(GX, GY, 256, 144)

    def suivre_g(self, refs, n, pas):
        """n captures de la fenêtre du GIF, espacées de `pas` balayages : le numéro de la première image du fichier égale au pixel près (-1 : aucune)."""
        out = []
        for _ in range(n):
            e = self.gif()
            out.append(next((k for k, r in enumerate(refs) if np.array_equal(r, e)), -1))
            self.banc.images(pas)
        return out

    def mem(self):
        self.activer_terminal()
        self.efface()
        return [int(x.group(0)) for x in (re.search(r'\d+', l) for l in self.cmd('mem').sortie) if x]


def refs16(chemin):
    ima = mkgif.lire_ima(chemin)
    q = np.asarray(ima['palette'], np.uint8)
    return ima, [f16(q[x]) for x in ima['frames']]


def S94a_medias_gif(noyau):
    """S94 : la fenêtre « Médias » : la liste, un clic sur un GIF, chaque image égale au fichier et à l'heure, le bureau vivant, la mémoire rendue."""
    e = EssaiM('S94a', noyau, [('f', 'FEMME.IMA', octets(FEMME)), ('f', 'JAMI44.IMV', octets(JAMI)), ('f', 'LISEZ.TXT', b'non'), ('d', 'FILMS')])
    e.boot_t()
    ima, refs = refs16(FEMME)
    m0 = e.mem()
    e.ouvre_medias()
    L = [' '.join(l.split()) for l in e.lignes()]
    e.egal('la liste : dossiers, puis médias, rien d\'autre', L, ['BIN dossier', 'FILMS dossier', 'FEMME.IMA GIF 432 Ko', 'JAMI44.IMV vid\xe9o 2651 Ko'])
    e.clic_ligne(2)
    vu, k = set(), 0
    for k in range(400):                                   # le chargement montre les images une à une
        e.banc.images(1)
        im = e.gif()
        vu.add(next((j for j, r in enumerate(refs) if np.array_equal(r, im)), -1))
        if np.array_equal(refs[23], im) and k > 24:
            break
    e.note('chargement de 24 images : %d balayages' % k)
    e.ok('le chargement finit en moins de 5 s (%d balayages)' % k, k < 300)
    e.banc.images(30)
    v = e.suivre_g(refs, 60, 1)
    n = sum(ima['scans'])
    e.ok('60 balayages de suite : toujours une image du fichier, au pixel près', -1 not in v, str(v))
    v = e.suivre_g(refs, 2 * n, 1)
    e.ok('deux tours : la même image revient après exactement %d balayages (la durée du GIF)' % n, v[:n] == v[n:], str(v))
    e.ok('un tour montre toutes les images différentes du fichier', len(set(v)) == len({r.tobytes() for r in refs}), str(sorted(set(v))))
    e.activer_terminal()
    r = e.cmd('echo vivant')
    e.ok('le Terminal répond pendant que le GIF joue', r.ok and r.sortie == ['vivant'], str(r.sortie))
    v = e.suivre_g(refs, 20, 2)
    e.ok('et le GIF joue toujours', -1 not in v and len(set(v)) > 3, str(v))
    lent = [l for l in e.banc.uart().split('\n') if 'garde la main' in l]
    e.ok('aucun programme n\'a gardé la main plus de 100 ms', not lent, str(lent))
    m1 = e.mem()
    p = next(int(l.split()[0]) for l in e.cmd('ps').sortie if 'MEDIAS' in l)
    e.cmd('kill %d' % p)
    e.banc.images(20)
    m2 = e.mem()
    e.ok('mem : la mémoire de la carte est rendue toute entière à la fin (%s, %s, %s)' % (m0, m1, m2), m0[:4] == m2[:4] and m1 != m0)
    return e


def S94b_gif_long_dossier(noyau):
    """S94 : un GIF de 144 images : trop long pour une fenêtre, le plein écran au clic ; dossiers, « .. », clavier, fichiers abîmés."""
    e = EssaiM('S94b', noyau, [('d', 'FILMS'), ('f', 'FILMS/PYRA.IMA', octets(PYRAGIF)), ('f', 'FILMS/FEMME.IMA', octets(FEMME)), ('f', 'FAUX.IMA', b'rien du tout' * 100),
                               ('f', 'COURT.IMA', octets(FEMME)[:512 + 18432 * 10])])
    e.boot_t()
    ima, refs = refs16(FEMME)
    refsp = [mkgif.rendre_rgb(x, mkgif.lire_ima(PYRAGIF)['palette']) for x in mkgif.lire_ima(PYRAGIF)['frames']]
    e.ouvre_medias()
    for i, nom in ((2, 'COURT'), (3, 'FAUX')):
        e.clic_ligne(i)
        e.banc.images(10)
        e.ok('%s.IMA : pas de fenêtre de GIF' % nom, bool((e.gif() == e.gif()[0, 0]).all()))
    e.clic_ligne(1)
    e.banc.images(10)
    e.egal('dans FILMS', [' '.join(l.split()) for l in e.lignes()], ['.. dossier', 'FEMME.IMA GIF 432 Ko', 'PYRA.IMA GIF 2592 Ko'])
    e.clic_ligne(2)
    e.banc.images(20)
    im = e.gif()
    e.ok('PYRA.IMA : la fenêtre s\'ouvre et explique (texte sur fond blanc)', bool((im == 255).all(2).mean() > 0.8) and not (im == 255).all())
    e.clic_ligne(0)                                        # on remonte : le GIF doit retrouver son dossier
    e.banc.images(10)
    e.vers(GX + 60, GY + 88)
    e.banc.clic(1)
    ok = False
    for k in range(600):
        e.banc.images(1)
        if e.disp() == 0 and len(np.unique(e.rgb()[::16, ::16].reshape(-1, 3), axis=0)) > 3:
            ok = True
            break
    v = e.suivre(refsp, 6, 7)
    e.ok('un clic dans la fenêtre : plein écran, images du fichier', ok and -1 not in v, str(v))
    e.banc.touche(ESPACE)
    for k in range(200):
        e.banc.images(1)
        if e.disp() == 1:
            break
    e.banc.images(10)
    e.egal('le bureau revient, la liste est toujours celle de la racine', [l.split()[0] for l in e.lignes()], ['BIN', 'FILMS', 'COURT.IMA', 'FAUX.IMA'])
    e.vers(MX + 200, MY - 10)
    e.banc.clic(1)
    e.vers(1270, 712)
    e.banc.touche(0x51)                                    # bas, Entrée : FILMS ; bas, Entrée : FEMME.IMA
    e.banc.images(4)
    e.banc.touche(0x28)
    e.banc.images(10)
    e.banc.touche(0x51)
    e.banc.images(4)
    e.banc.touche(0x28)
    e.banc.images(260)
    v = e.suivre_g(refs, 10, 3)
    e.ok('au clavier : FILMS/FEMME.IMA remplace l\'autre GIF dans la même fenêtre', -1 not in v and len(set(v)) > 2, str(v))
    m = e.mem()
    e.ok('la pile du noyau garde au moins 100 mots jamais touchés (%s)' % m, len(m) == 4 and m[-1] >= 100)
    return e


def S94c_video_terminal(noyau):
    """S94 : une vidéo lancée d'un clic pendant qu'un GIF joue ; « medias NOM » depuis le Terminal."""
    # rapport 26 : avec VIDEO.IRX, « Médias » joue en fenêtre (tests/video, V27) ; ce scénario garde le plein écran, donc une carte sans lui
    import shutil
    apps = T.CFG['apps']
    sans = os.path.join(T.SORTIE, 'sans_video')
    shutil.rmtree(sans, ignore_errors=True)
    shutil.copytree(apps, sans, ignore=shutil.ignore_patterns('VIDEO.IRX', '*.img', '*.s', '*.sym'))
    T.CFG['apps'] = sans
    try:
        e = EssaiM('S94c', noyau, [('f', 'FEMME.IMA', octets(FEMME)), ('f', 'JAMI44.IMV', octets(JAMI))])
    finally:
        T.CFG['apps'] = apps
    e.boot_t()
    ima, refs = refs16(FEMME)
    e.ouvre_medias()
    e.clic_ligne(1)
    e.banc.images(200)
    e.clic_ligne(2, True)
    ok = False
    for k in range(300):
        e.banc.images(1)
        if e.banc.etat_affichage()['w'] == 640:
            ok = True
            break
    e.banc.images(60)
    e.ok('le film joue en plein écran, avec le son', ok and e.banc.cpu.aud_play == 1)
    e.banc.touche(ESPACE)
    for k in range(200):
        e.banc.images(1)
        if e.banc.etat_affichage()['w'] == 1280:
            break
    e.banc.images(20)
    v = e.suivre_g(refs, 20, 2)
    e.ok('au retour, le GIF continue, images du fichier', -1 not in v and len(set(v)) > 4, str(v))
    e.ok('le son est coupé', e.banc.cpu.aud_play == 0)
    e.activer_terminal()
    e.efface()
    p = next(int(l.split()[0]) for l in e.cmd('ps').sortie if 'MEDIAS' in l)
    e.cmd('kill %d' % p)
    e.efface()
    e.essai('medias absent', 'medias rien.ima', ['RIEN.IMA : fichier introuvable'], 1)
    e.efface()
    e.taper_t('medias femme.ima &')
    e.entree_t()
    e.banc.images(260)
    a, h = e.rgb(), {r.tobytes() for r in refs}
    r0 = refs[0]
    trouve = [(x, y) for y in range(40, 400) for x in range(20, 700) if (a[y, x:x + 256:51] == a[y, x:x + 256:51]).all() and a[y:y + 144, x:x + 256].tobytes() in h]
    e.ok('medias femme.ima : le GIF seul dans sa fenêtre, sans la liste (%s)' % trouve[:2], len(trouve) == 1)
    return e


def S94d_longue_liste(noyau):
    """S94 : 40 GIF : défilement au clavier et par la marge ; Échap ferme le GIF, « Fermer » la liste, et le programme finit."""
    f = octets(FEMME)
    petit = f[:10] + b'\0\2' + f[12:512 + 2 * 18432]       # deux images
    e = EssaiM('S94d', noyau, [('f', 'G%02d.IMA' % k, petit) for k in range(40)])
    e.boot_t()
    ima, refs = refs16(FEMME)
    e.ouvre_medias()

    def noms():
        return [l.split()[0] for l in e.lignes()]
    tous = ['BIN'] + ['G%02d.IMA' % k for k in range(40)]
    e.egal('les 16 premières lignes', noms(), tous[:16])
    e.vers(MX + 5, MY + 21 + 250)
    e.banc.clic(1)
    e.banc.images(6)
    e.egal('un clic dans la marge, sous l\'ascenseur : une page plus bas', noms(), tous[16:32])
    e.banc.touche(0x4D)
    e.banc.images(6)
    e.egal('Fin : les 16 dernières', noms(), tous[-16:])
    e.banc.touche(0x4B)
    e.banc.touche(0x4A)
    e.banc.images(6)
    e.egal('Page haut puis Début : les premières', noms(), tous[:16])
    e.clic_ligne(5)
    e.banc.images(40)
    v = e.suivre_g(refs, 6, 2)
    e.ok('G04.IMA joue', -1 not in v, str(v))
    e.banc.touche(0x29)
    e.banc.images(10)
    im = e.gif()
    e.ok('Échap ferme la fenêtre du GIF, la liste reste', bool((im == im[0, 0]).all()) and noms() == tous[:16])
    e.banc.touche(0x29)
    e.vers(MX + 9, MY - 11)                                # le bouton du cadre, puis « Fermer »
    e.banc.clic(1)
    e.banc.images(6)
    e.vers(MX + 40, MY + 22)
    e.banc.clic(1)
    e.banc.images(20)
    e.activer_terminal()
    r = e.cmd('ps')
    e.ok('« Fermer » finit le programme', r.ok and any('TERMINAL' in l for l in r.sortie) and not any('MEDIAS' in l for l in r.sortie), str(r.sortie))
    return e


SCENARIOS = [S94a_medias_gif, S94b_gif_long_dossier, S94c_video_terminal, S94d_longue_liste, S90a_gif_court, S90b_gif_long, S91a_play, S91b_film, S91c_play_son, S92_run_erreurs, S92b_banque_du_gif, S93_bureau_intact]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(T.IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=T.CFG['apps'])
    ap.add_argument('--medias', default=MEDIAS[0])
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    MEDIAS[0] = a.medias
    T.CFG['apps'] = os.path.abspath(a.apps)
    if not BA.CA.principal_verifie():
        return 2
    for p in (FEMME, PYRA, PYRAGIF, JAMI, JAMI1):
        if not os.path.exists(p):
            print('média absent : %s (IM1_FILMS)' % p)
            return 2
    os.makedirs(T.SORTIE, exist_ok=True)
    T.compiler_essais()
    ok = tot = 0
    echecs = []
    for f in SCENARIOS:
        if a.noms and not any(f.__name__.startswith(x) for x in a.noms):
            continue
        print('== %s : %s' % (f.__name__, f.__doc__.split('\n')[0]), flush=True)
        try:
            e = f(os.path.abspath(a.noyau))
            e.fin()
            res = e.res
        except S8.Bloque as ex:
            res = [(False, 'scénario bloqué', str(ex))]
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            res = [(False, 'exception', str(ex))]
        tot += len(res)
        ok += sum(1 for r in res if r[0])
        echecs += ['[%s] %s : %s' % (f.__name__, r[1], str(r[2])[:300]) for r in res if not r[0]]
    for t in echecs:
        print('   ECHEC %s' % t)
    print('== bilan : %d / %d cas OK' % (ok, tot))
    return 1 if echecs else 0


if __name__ == '__main__':
    sys.exit(main())
