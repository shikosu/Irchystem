#!/usr/bin/env python3
"""scenarios9.py : les bancs S90 (gif), S91 (play : PLAY.IMX et FILM.IMX), S92 (run, erreurs) et S93 (le bureau revient tel qu'il était) du contrat 09 (rapports/09_medias.md §6).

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
MEDIAS = [os.path.join(DOCS, 'IM-1-irchystem', 'exemples')]
FILMS = os.environ.get('IM1_FILMS', os.path.join(DOCS, 'IM-1'))
sys.path.append(os.path.join(DOCS, 'IM-1-irchystem', 'outils'))
import mkgif     # noqa: E402
import mkimv     # noqa: E402
import mkfilm    # noqa: E402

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


SCENARIOS = [S90a_gif_court, S90b_gif_long, S91a_play, S91b_film, S91c_play_son, S92_run_erreurs, S93_bureau_intact]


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
