#!/usr/bin/env python3
"""scenarios14.py : les bancs S120 à S129 du contrat 09 §10 (rapports/09_medias.md : le GIF.IMX en 65 536 couleurs sous Irchystem), écrits d'après le CONTRAT seul.

    python3 scenarios14.py [--noyau IRCHYS.IMX] [--apps DIR] [--gif GIF.IMX] [--vieux GIF.IMX] [S120 | S123a ...]

    S120 les trois définitions, deux fois de suite : images, retards, image visible, mémoire, banques, bureau
    S121 les façons de lancer : gif, run, chemins, programme renommé, plein(), outil() ; les mots 0x1003 et 0x1004 ; la ligne ; version()
    S122 beaucoup de fenêtres, un GIF en fenêtre (IMA1) et des fenêtres 3D
    S123 mémoire graphique pleine : la dernière surface collée à la fin, à une limite de page, presque à la fin
    S124 arrêt par une touche dès la première image, mémoire graphique pleine
    S125 banques : le nombre après le nom, trop peu de banques (200A), trop d'images
    S126 fichiers coupés (en-tête, réserve, listes, chaîne FAT), panne de la carte SD, en-têtes faux, listes au hasard
    S127 GIF.IMX sans marque (dont celui de 660c63e) : refusé
    S128 « Médias » : IMA2 en plein écran, IMA1 en fenêtre
    S129 IMA1 sous Irchystem avec beaucoup de programmes

LIMITE ACCEPTÉE (S126c, H2 et H3) : un fichier COMPLET à l'en-tête juste mais dont les listes (ou la réserve et les listes) sont du hasard fait exécuter à la carte
des commandes quelconques : les polices, les fenêtres et le bureau peuvent être détruits jusqu'au redémarrage. Là, seules les banques des programmes ouverts sont
exigées ; le reste est noté (lignes NOTE) sans échec.

--gif : le GIF.IMX essayé (défaut : IM1_GIF, sinon GIF.IMX du dossier IM1_MEDIAS, sinon celui d'IM-1-irchystem/exemples, comme os/faire.sh). --vieux : celui sans marque (défaut : git show 660c63e:exemples/GIF.IMX d'IM-1).
CONTRÔLE NÉGATIF (noyau 0x0C02 et le vieux GIF.IMX) : --noyau IRCHYS_0C02.IMX --gif GIF_660c63e.IMX --par-run : tout doit échouer (redémarrage, mémoire abîmée).

Ce qui est mesuré : « à l'entrée » = la 1re écriture du relais en 0x1000 (GIF.IMX va être recopié), « à la sortie » = la 2e (la RAM du noyau va être remise) :
entre les deux, seul le programme lancé a pu écrire. Sont alors comparées : la mémoire de la carte graphique des pages 0x1C2 à la fin de la dernière surface
(calculée par le banc d'après le journal des SET_TARGET, et non lue dans 0x1004), et les banques du CPU de 32 à 80 + 16 x plus haute place (le noyau mis de côté,
le relais, le programme, les données du noyau, les programmes ouverts). Images : à chaque écriture de DISP_BASE_H, l'image montrée est comparée à mkanim.lire."""
import argparse
import os
import struct
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True

import numpy as np
from PIL import Image, ImageDraw

import scenarios8t as T
import scenarios8 as S8
import scenarios9 as S9
import banc as BA

IM1 = os.path.expanduser('~/Documents/IM-1')
sys.path.append(os.path.join(IM1, 'outils'))          # mkanim.py n'est que dans IM-1 ; en dernier : les autres outils restent ceux des bancs
import mkanim    # noqa: E402

MEDIAS_IM1 = os.environ.get('IM1_MEDIAS') or os.path.expanduser('~/Documents/IM-1-irchystem/exemples')
CFG = dict(gif=os.environ.get('IM1_GIF') or os.path.join(MEDIAS_IM1, 'GIF.IMX'), vieux=None, par_run=False)
ESPACE = 0x2C
PAGE = 4096
DEBUT_GARDE = 0x1C2 * PAGE                 # §10.1 : les polices, le pointeur, les surfaces des fenêtres
SURFACES = 0x202100
FIN_SURFACES = 0x3F0000                    # rapport 05 §4 : 0x202100 - 0x3EFFFF
REFUS = 'GIF.IMX : erreur, pas prevu pour Irchystem'


def octets(p):
    with open(p, 'rb') as fh:
        return fh.read()


# ------------------------------------------------------------------------------------------------ les animations
def _dessin(k, w, h):
    im = Image.new('RGB', (w, h), (250, 250, 250))
    d = ImageDraw.Draw(im)
    d.rectangle([w // 10 + k * 9, h // 5, w // 3 + k * 9, h // 2], fill=(200, 20 * k % 256, 90))
    d.ellipse([w // 2, h // 4 + 7 * k, w // 2 + h // 3, h // 4 + h // 3 + 7 * k], fill=(20, 90, 200))
    return np.asarray(im, np.uint8)


MEDIAS = {}


def fabriquer_medias():
    """Petites animations dessinées dans les trois définitions, et deux de bruit (grosse réserve, qui recouvre les surfaces des fenêtres)."""
    d = os.path.join(T.SORTIE, 's14_medias')
    os.makedirs(d, exist_ok=True)

    def une(nom, definition, n, duree, bruit=False):
        p = os.path.join(d, nom + '.IMA')
        if not os.path.exists(p):
            m = mkanim.MODES[definition]
            if bruit:
                rng = np.random.default_rng(14)
                im = [rng.integers(0, 256, (m['h'], m['w'], 3), np.uint8) for _ in range(n)]
                f = lambda k, w, h: im[k]
            else:
                f = lambda k, w, h: _dessin(k, w, h)
            mkanim.ecrire(p, mkanim.calculer(f, n, [duree] * n, m['w'], definition))
        MEDIAS[nom] = p
    une('P320', '320', 5, 3)
    une('P640', '640', 5, 4)
    une('P1280', '1280', 5, 6)
    une('G640', '640', 7, 8, True)                       # ~ 1,6 M mots de réserve : ne tient pas sous la page 0x1C2
    une('G1280', '1280', 2, 60, True)                    # ~ 1,8 M mots
    for nom, p in (('FEMME', os.path.join(IM1, 'convertis', 'FEMME.IMA')), ('FEMME640', os.path.join(IM1, 'convertis', 'FEMME640.IMA'))):
        if not os.path.exists(p):
            raise SystemExit('média absent : %s' % p)
        MEDIAS[nom] = p
    MEDIAS['F16C'] = os.path.join(IM1, 'FEMME.IMA')      # IMA1


def entete(data):
    return struct.unpack('>256H', data[:512])


def mots_patch(data, mot, v):
    return data[:2 * mot] + struct.pack('>H', v) + data[2 * mot + 2:]


def fichier(nom, court=None):
    return ('f', (court or nom) + '.IMA', octets(MEDIAS[nom]))


_REF = {}


def refs(nom):
    """(dictionnaire de mkanim.lire, images telles que montrées) d'une animation."""
    if nom not in _REF:
        d = mkanim.lire(MEDIAS[nom])
        z = 2 if d['mode'] == 2 else 1
        _REF[nom] = (d, [np.asarray(d['images'][k]).repeat(z, 0).repeat(z, 1) for k in range(d['n'])])
    return _REF[nom]


def banques_changees(a, b, debut, fin):
    """Les mots qui ont changé entre deux photos, de debut à fin ; sans les 16 derniers mots de la banque 36, où le relais range ses paramètres et le code de retour."""
    d = np.flatnonzero(a['cpu'][debut:fin] != b['cpu'][debut:fin]) + debut - (32 << 13)
    return d[(d < (37 << 13) - 16 - (32 << 13)) | (d >= (37 << 13) - (32 << 13))]


# ------------------------------------------------------------------------------------------------ la sonde
class Sonde:
    """Regarde une exécution d'un programme du moniteur sous Irchystem (voir l'en-tête)."""

    def __init__(self, e, images=False, visible=False):
        self.e, self.voir, self.visible = e, images, visible
        self.entree = self.sortie = None
        self.n = 0
        self.vues, self.heures = [], []
        self.nvues = 0
        self.dechire = 0
        self.premiere = None
        cpu = e.banc.cpu
        cpu.watch[0x1000] = self._w1000
        cpu.watch[0xF0AA] = self._base

    def ranger(self):
        cpu = self.e.banc.cpu
        cpu.watch.pop(0x1000, None)
        cpu.watch.pop(0xF0AA, None)
        self.e.banc.gfx.__dict__.pop('_run', None)

    def photo(self):
        cpu, g = self.e.banc.cpu, self.e.banc.gfx
        g._engine(cpu.cycles)
        return dict(gfx=np.frombuffer(g._flat, np.uint16).copy(), cpu=np.frombuffer(cpu._sdram, np.uint16).copy(),
                    m1003=int(cpu.mem[0x1003]), m1004=int(cpu.mem[0x1004]), file=len(g.cmds), journal=len(g.cmd_log), etat=g.model.etat,
                    ligne=''.join(chr(cpu.mem[0x0F10 + i] & 255) for i in range(80)).split('\0')[0])

    def _w1000(self, v):
        self.n += 1
        if self.n == 1:
            self.entree = self.photo()
            if self.visible:
                self._espionne()
        elif self.n == 2:
            self.sortie = self.photo()
            self.e.banc.gfx.__dict__.pop('_run', None)

    def _espionne(self):
        g = self.e.banc.gfx
        execute = g._run

        def run(start, words):
            execute(start, words)
            c = g.model.cible
            if words[0] >> 8 in (3, 5, 0x16):
                for t in (start, g.eng_t):
                    st = g.display_state(t)
                    self.dechire += st[0] & 3 == 1 and (st[1] << 16 | st[2]) == c[0]
        g._run = run

    def _base(self, v):
        if self.n != 1:
            return
        cpu, g = self.e.banc.cpu, self.e.banc.gfx
        if not g.disp & 3:
            return
        self.nvues += 1
        if self.voir and len(self.vues) < 60:
            g._engine(cpu.cycles)
            b, w, h = (v & 0x3F) << 16 | g.base_l, g.disp_w, g.disp_h
            self.vues.append(np.frombuffer(g._flat, np.uint16, count=w * h, offset=2 * b).reshape(h, w).copy())
            self.heures.append(cpu.vframe())


# ------------------------------------------------------------------------------------------------ l'essai
class Essai14(S9.EssaiM):
    def __init__(self, nom, noyau, fichiers=(), gif=None, casse=(), **kw):
        prog = [('f', 'GIF.IMX', octets(gif or CFG['gif']))] if gif is not False else []
        orig = S8.SD8.creer
        if casse:
            def creer(chemin, entrees, **k):
                r = orig(chemin, entrees, **k)
                couper_chaines(chemin, casse)
                return r
            S8.SD8.creer = creer
        try:
            T.EssaiT.__init__(self, nom, noyau, fichiers=prog + list(fichiers), **kw)
        finally:
            S8.SD8.creer = orig
        self.mort = False
        self.maxp = 0

    def pret(self):
        self.boot_t()
        self.deplacer_terminal(560, 300)

    # ---- les surfaces, d'après ce que la carte a reçu (aucune fenêtre ne doit avoir été fermée) ----
    def fin_surfaces(self):
        fin = 0
        for _, code, p, a in BA.CA.decoder(self.banc.gfx.cmd_log):
            if code == 1 and p == 0 and len(a) == 4:
                b = (a[0] & 0x3F) << 16 | a[1]
                if b >= SURFACES:
                    fin = max(fin, b + (a[2] * a[3] + 63) // 64 * 64)
        return fin

    def places(self):
        """La plus haute place prise (ps)."""
        r = self.cmd('ps', lignes=18)
        p = [int(l.split()[0]) for l in r.sortie if l.split() and l.split()[0].isdigit()]
        self.efface()
        return max(p) if p else 0

    def gros(self, reste=0):
        """Lance GROS8 (au 2e plan) puis remplit ses images cachées, jamais montrées, d'un motif au hasard. Rend (début, fin) de sa surface."""
        self.ouvrir(('gros8 %d' % reste,))
        m = [x for x in self.banc.messages() if x[0] == 'GROS8']
        if not m or int(m[-1][3]) < 0:
            self.ok('(préparation) GROS8 remplit la carte', False, str(m))
            raise S8.Bloque('GROS8 n\'a pas rempli la carte')
        b = int(m[-1][1], 16) << 16 | int(m[-1][2], 16)
        n = int(m[-1][3])
        g = self.banc.gfx
        g._engine(self.banc.cpu.cycles)
        z = np.frombuffer(g._flat, np.uint16)
        z[b + 64:b + 64 * (n + 1)] = np.random.default_rng(reste + 3).integers(0, 65536, 64 * n, np.uint16)
        return b, b + 64 * (n + 1)

    def redemarre(self, n0):
        return 'Moniteur' in self.banc.uart()[n0:]

    def mourir(self, titre, quoi, s=None, fin=0, nom=None):
        self.mort = True
        if s is not None and s.sortie is not None:          # le programme avait rendu la main : on juge quand même ce qu'il a laissé
            if nom:
                self.images_justes(titre, s, nom)
            self.memoire(titre, s, fin)
        self.ok('%s : PAS de redémarrage ni d\'arrêt du processeur' % titre, False, quoi)
        raise S8.Bloque('la machine est perdue (%s)' % titre)

    def jouer(self, titre, lancer, touche=3, max_images=2500, images=False, visible=False, terminal=True, nom=None):
        """lancer : texte tapé au Terminal (puis Entrée), ou fonction. touche : nombre d'images montrées avant la touche d'arrêt (None : on attend la fin seule).
        Rend la Sonde, avec .rep (Rep du Terminal ou None), .uart et .msg."""
        if CFG['par_run'] and not callable(lancer) and lancer.startswith('gif '):
            lancer = 'run gif.imx ' + lancer[4:]
        s = self.sonde = Sonde(self, images, visible)
        fin = self.fin_surfaces()
        n0 = len(self.banc.uart())
        try:
            if callable(lancer):
                lancer()
            else:
                self.taper_t(lancer)
                self.entree_t()
            appui = None
            for k in range(max_images):
                self.banc.images(1)
                if s.sortie is not None:
                    self.premiere_image(s)
                    break
                # la touche après `touche` images (ou au bout de 10 s), redonnée toutes les 100 images : le lecteur vide le clavier après le chargement
                if touche is not None and (s.nvues >= touche or (not s.nvues and k >= 600) or k >= min(1800, max_images - 300)) and (appui is None or k - appui >= 100):
                    self.banc.touche(ESPACE)
                    appui = k
                if self.redemarre(n0):
                    self.mourir(titre, 'le moniteur a redémarré ; images montrées avant : %d ; UART : %r' % (s.nvues, self.banc.uart()[n0:][-250:]), s, fin, nom)
                if s.entree is None and (callable(lancer) or not terminal) and k > 900:
                    break                                            # le programme n'a pas été lancé
                if s.entree is None and terminal and not callable(lancer) and k % 20 == 19:
                    lg, cur, _ = self.lt()
                    if self._invite(lg, cur):
                        break                                        # le programme n'a pas été lancé
            else:
                self.ok('%s : le programme rend la main' % titre, False, 'pas en %d images ; images montrées %d ; UART %r' % (max_images, s.nvues, self.banc.uart()[n0:][-250:]))
                raise S8.Bloque('%s : le programme ne rend pas la main' % titre)
            if terminal and not callable(lancer):
                s.rep = self.attendre_invite(400, lancer)
            else:
                s.rep = None
                for _ in range(120):
                    self.banc.images(1)
                    if self.disp() == 1 and self.banc.etat_affichage()['w'] == 1280:
                        break
                self.banc.images(10)
            if self.redemarre(n0):
                self.mourir(titre, 'le moniteur a redémarré au retour ; UART : %r' % self.banc.uart()[n0:][-250:], s, fin, nom)
            if s.rep is not None and not s.rep.ok:
                self.mourir(titre, 'le Terminal ne rend pas son invite : écran %s ; UART %r' % (s.rep.lignes[-3:], self.banc.uart()[n0:][-200:]), s, fin, nom)
            self.banc.images(4)
        except RuntimeError as ex:
            self.mourir(titre, str(ex)[:300], s, fin, nom)
        finally:
            s.ranger()
        s.uart = self.banc.uart()[n0:]
        s.msg = ' | '.join(s.rep.sortie) if s.rep else s.uart[-300:]
        return s

    def premiere_image(self, s):
        """Le programme vient de rendre la main : la première image que la carte montre ensuite en 1280 x 720 (une capture par image d'écran)."""
        for _ in range(300):
            if self.disp() == 1 and self.banc.etat_affichage()['w'] == 1280:
                s.premiere = self.ecran_hors_terminal()
                return
            self.banc.images(1)

    def premiere(self, titre, s, a0):
        """§10.3 : recomposé sans montrer d'image abîmée : la 1re image montrée est déjà le bureau complet (hors du Terminal)."""
        if s.sortie is None or a0 is None:
            return
        n = -1 if s.premiere is None else np.count_nonzero(s.premiere != a0)
        self.ok('%s : la première image montrée au retour est le bureau complet' % titre, n == 0, '%d pixels différents' % n)

    def memoire(self, titre, s, fin=None):
        """Les vérifications de mémoire entre l'entrée et la sortie du programme."""
        if s.entree is None or s.sortie is None:
            self.ok('%s : le programme a été lancé et a rendu la main' % titre, False, s.msg)
            return False
        a, b = s.entree, s.sortie
        fin = self.fin_surfaces() if fin is None else fin
        d = np.flatnonzero(a['gfx'][DEBUT_GARDE:fin] != b['gfx'][DEBUT_GARDE:fin]) + DEBUT_GARDE
        self.ok('%s : mémoire graphique identique de 0x1C2000 à %06X (fin de la dernière surface)' % (titre, fin), not d.size,
                '%d mots changés, de %06X à %06X' % (d.size, d[0], d[-1]) if d.size else '')
        haut = (80 + 16 * self.maxp) << 13
        d = banques_changees(a, b, 32 << 13, haut)
        self.ok('%s : banques 32 à %d identiques (noyau mis de côté, programmes ouverts)' % (titre, (haut >> 13) - 1), not d.size,
                '%d mots changés, banques %s' % (d.size, sorted({32 + int(x) // 8192 for x in d})[:12]) if d.size else '')
        self.ok('%s : la file de commandes de la carte est vide au retour' % titre, b['file'] == 0, str(b['file']))
        self.ok('%s : SET_STATE remis' % titre, self.banc.gfx.model.etat == a['etat'], '%#x -> %#x' % (a['etat'], self.banc.gfx.model.etat))
        return True

    def accord(self, titre, s):
        """§10.1 : ce que le noyau écrit dans le programme, et la ligne non modifiée."""
        if s.sortie is None:
            return
        page = (self.fin_surfaces() + PAGE - 1) // PAGE
        self.egal('%s : 0x1003 = 80 + 16 x %d' % (titre, self.maxp), s.sortie['m1003'], 80 + 16 * self.maxp)
        self.egal('%s : 0x1004 = première page après la dernière surface (0x%03X)' % (titre, page), s.sortie['m1004'], page)

    def bilan(self, titre, s):
        self.ok('%s : « 0 en retard (arrete) », sans erreur' % titre, '0 en retard (arrete)' in s.msg and 'erreur' not in s.msg, s.msg[-300:])

    def images_justes(self, titre, s, nom):
        d, att = refs(nom)
        n = d['n']
        faux = [i for i, im in enumerate(s.vues) if im.shape != att[i % n].shape or not np.array_equal(im, att[i % n])]
        self.ok('%s : %d images montrées, chacune égale à mkanim.lire, dans l\'ordre (%d x %d)' % (titre, len(s.vues), d['w'], d['h']), bool(s.vues) and not faux, str(faux[:8]))
        ec = np.diff(s.heures).tolist()
        voulu = [d['scans'][i % n] for i in range(len(ec))]
        self.ok('%s : aucune image en retard (chacune au balayage prévu)' % titre, (len(ec) > 1 or len(s.vues) <= 2) and ec[1:] == voulu[1:] and (not ec or abs(ec[0] - voulu[0]) <= 1), '%s au lieu de %s' % (ec[:12], voulu[:12]))

    def ecran_hors_terminal(self):
        a = self.banc.ecran().copy()
        x, y = self.x0 - 5, self.y0 - 22
        a[y:y + 370, x:x + 612] = 0
        return a

    def complet(self, titre, cmd, nom=None, touche=3, images=False, visible=False, bureau=True, accord=False, max_images=2500, **kw):
        """Un lancement avec toutes les vérifications."""
        self.efface()
        a0 = self.ecran_hors_terminal() if bureau else None
        fin = self.fin_surfaces()
        s = self.jouer(titre, cmd, touche=touche, images=images, visible=visible, max_images=max_images, nom=nom if images else None)
        self.ok('%s : le programme a été lancé et a montré au moins %d image(s)' % (titre, touche), s.sortie is not None and s.nvues >= touche, '%d ; %s' % (s.nvues, s.msg[-300:]))
        self.memoire(titre, s, fin)
        self.bilan(titre, s)
        if nom and images:
            self.images_justes(titre, s, nom)
        if visible:
            self.ok('%s : jamais dessiné dans l\'image visible' % titre, s.dechire == 0 and s.nvues > 0, '%d dessins, %d images montrées' % (s.dechire, s.nvues))
        if accord:
            self.accord(titre, s)
        if bureau:
            self.premiere(titre, s, a0)
        self.ok('%s : le bureau revient (F16 1280 x 720)' % titre, self.disp() == 1 and self.banc.etat_affichage()['w'] == 1280, str(self.banc.etat_affichage()))
        if bureau:
            a1 = self.ecran_hors_terminal()
            self.ok('%s : bureau identique au pixel près hors du Terminal' % titre, np.array_equal(a0, a1), '%d pixels' % np.count_nonzero(a0 != a1))
        return s


def couper_chaines(img, casse):
    """casse : [(nom 8.3 à la racine, fraction de clusters gardée)] : la chaîne FAT s'arrête avant la taille annoncée par le dossier."""
    import fat_img
    f = fat_img.load(img)
    for nom, part in casse:
        cl = next(c for n, c, t, o in f.root_entries() if n == nom)
        ch = f.chain(cl)
        garde = max(1, min(len(ch) - 1, int(len(ch) * part)))
        f.set(ch[garde - 1], 0x0FFFFFFF)
    fat_img.save(f, img)


def attendre_bureau(e, n=200):
    for _ in range(n):
        e.banc.images(1)
        if e.disp() == 1 and e.banc.etat_affichage()['w'] == 1280:
            break
    e.banc.images(10)


# ====================================================================================================== S120
def _definition(nom_banc, noyau, nom):
    e = Essai14(nom_banc, noyau, [fichier(nom, 'A')])
    e.pret()
    e.ouvrir(('carre', 'carre'))
    e.maxp = e.places()
    d = refs(nom)[0]
    for tour in (1, 2):
        e.complet('%s, tour %d' % (nom, tour), 'gif a.ima', nom, touche=max(8, d['n'] + 3), images=True, visible=True, accord=tour == 1)
    e.efface()
    e.essai('le Terminal répond encore', 'echo fini', ['fini'], 0)
    return e


def S120a_320(noyau):
    """S120 : IMA2 320 x 180, deux fois : images exactes, sans retard, rien de dessiné dans l'image visible, mémoire, banques, bureau."""
    return _definition('S120a', noyau, 'P320')


def S120b_640(noyau):
    """S120 : la même chose en 640 x 360."""
    return _definition('S120b', noyau, 'P640')


def S120c_1280(noyau):
    """S120 : la même chose en 1280 x 720 (la 2e image affichable recouvre les polices : elles doivent revenir)."""
    return _definition('S120c', noyau, 'P1280')


def S120d_femme(noyau):
    """S120 : FEMME en 1280 x 720 et 640 x 360 (24 images), avec le Terminal seul."""
    e = Essai14('S120d', noyau, [fichier('FEMME'), fichier('FEMME640')])
    e.pret()
    for nom in ('FEMME', 'FEMME640'):
        e.complet(nom, 'gif %s.ima' % nom.lower(), nom, touche=28, images=True, accord=True)
    return e


# ====================================================================================================== S121
def S121a_lancements(noyau):
    """S121 : gif, run, chemins, sans « .imx », programme renommé ; 0x1003 et 0x1004, la ligne non modifiée, version() = 0x0E01."""
    e = Essai14('S121a', noyau, [fichier('P640', 'A'), ('f', 'ANIM.IMX', octets(CFG['gif'])), ('d', 'SOUS'), ('f', 'SOUS/A.IMX', octets(CFG['gif'])),
                                 ('f', 'SOUS/GIF.IMX', octets(CFG['gif'])), ('f', 'SOUS/A.IMA', octets(MEDIAS['P640']))])
    e.pret()
    r = e.cmd('version')
    e.ok('version() = 0x0E01', any('0e01' in l.lower() for l in r.sortie), str(r.sortie))
    e.ouvrir(('carre', 'carre', 'carre'))
    e.maxp = e.places()
    for cmd in ('run gif.imx a.ima', 'run /gif.imx a.ima', 'run gif a.ima', 'run gif.imx a.ima 32', 'run anim.imx a.ima', 'run anim a.ima', 'run sous/a.imx a.ima',
                'run sous/gif.imx a.ima', 'gif sous/a.ima'):
        s = e.complet(cmd, cmd, 'P640', touche=8, images=True, accord=True)
        if s.sortie and cmd.startswith('run'):
            e.egal('%s : la ligne n\'est pas modifiée (aux majuscules que met le Terminal près)' % cmd, s.sortie['ligne'].lower(), cmd)
    return e


def S121b_plein_outil(noyau):
    """S121 : plein() et outil() appelés par un programme, deux programmes ouverts ; la banque 320 demandée est respectée."""
    T.P8.compiler('PLEIN8', open(os.path.join(T.P8.SRC, 'PLEIN8.c')).read())
    e = Essai14('S121b', noyau, [fichier('P640', 'FEMME'), ('f', 'PLEIN8.IRX', octets(os.path.join(T.P8.GEN, 'PLEIN8.IRX')))])
    e.pret()
    e.ouvrir(('carre', 'carre'))
    e.maxp = e.places() + 1                                    # PLEIN8 lui-même prend la place suivante
    for c, titre in (('a', 'plein() sans banque'), ('b', 'plein() par un chemin, banque 32'), ('c', 'plein() banque 320'), ('d', 'outil()')):
        e.efface()
        a0 = e.ecran_hors_terminal()
        s = e.jouer(titre, 'plein8 %s' % c, touche=6, images=True)
        e.ok('%s : lancé, images montrées' % titre, s.sortie is not None and s.nvues >= 6, '%d %s' % (s.nvues, s.uart[-200:]))
        if e.memoire(titre, s):
            e.accord(titre, s)
            e.ok('%s : le programme reprend après l\'appel' % titre, '@PLEIN8 %s ' % c in s.uart, s.uart[-200:])
            e.ok('%s : « 0 en retard (arrete) »' % titre, '0 en retard (arrete)' in s.uart, s.uart[-300:])
            if c == 'c':
                bk = lambda p, b0, b1: p['cpu'][b0 << 13:b1 << 13]
                e.ok('%s : rien n\'est écrit entre la 1re banque libre et 319' % titre, np.array_equal(bk(s.entree, 80 + 16 * e.maxp, 320), bk(s.sortie, 80 + 16 * e.maxp, 320)))
                e.ok('%s : les listes sont dans les banques 320 et suivantes' % titre, not np.array_equal(bk(s.entree, 320, 504), bk(s.sortie, 320, 504)))
            d = refs('P640')[1]
            e.ok('%s : images exactes' % titre, all(np.array_equal(im, d[i % len(d)]) for i, im in enumerate(s.vues)))
        e.premiere(titre, s, a0)
        attendre_bureau(e)
        e.ok('%s : bureau identique hors du Terminal' % titre, np.array_equal(a0, e.ecran_hors_terminal()), '%d pixels' % np.count_nonzero(a0 != e.ecran_hors_terminal()))
    return e


def S121c_outil_direct(noyau):
    """S121 : outil() appelé par un programme sur un IMA2 1280 x 720, mémoire graphique pleine : mêmes garanties que plein()."""
    T.P8.compiler('PLEIN8', open(os.path.join(T.P8.SRC, 'PLEIN8.c')).read())
    e = Essai14('S121c', noyau, [fichier('FEMME'), ('f', 'PLEIN8.IRX', octets(os.path.join(T.P8.GEN, 'PLEIN8.IRX'))),
                                 ('f', 'GROS8.IRX', octets(os.path.join(T.P8.GEN, 'GROS8.IRX')))])
    e.pret()
    e.ouvrir(('carre',))
    e.gros(32)                                             # 32 blocs libres : PLEIN8 n'ouvre pas de fenêtre
    e.maxp = e.places() + 1
    e.efface()
    a0 = e.ecran_hors_terminal()
    s = e.jouer('outil()', 'plein8 d', touche=6, images=True)
    e.ok('outil() : lancé, images montrées en plein écran', s.sortie is not None and s.nvues >= 6, '%d %s' % (s.nvues, s.uart[-200:]))
    if e.memoire('outil()', s):
        e.accord('outil()', s)
        e.images_justes('outil()', s, 'FEMME')
        e.ok('outil() : « 0 en retard (arrete) » et le programme reprend', '0 en retard (arrete)' in s.uart and '@PLEIN8 d ' in s.uart, s.uart[-300:])
    e.premiere('outil()', s, a0)
    attendre_bureau(e)
    e.ok('outil() : bureau identique hors du Terminal', e.disp() == 1 and np.array_equal(a0, e.ecran_hors_terminal()), '%d pixels' % np.count_nonzero(a0 != e.ecran_hors_terminal()))
    return e


# ====================================================================================================== S122
def S122_fenetres(noyau):
    """S122 : trois carrés, un GIF en fenêtre (IMA1) et deux fenêtres 3D : mémoire et banques identiques ; après, le GIF en fenêtre et la 3D continuent."""
    e = Essai14('S122', noyau, [fichier('F16C', 'F'), fichier('G640'), fichier('FEMME'), fichier('P320')])
    e.pret()
    e.ouvrir(('carre', 'carre', 'carre', 'vague', 'lune', 'medias f.ima'))
    e.banc.images(300)
    e.maxp = e.places()
    ima = S9.refs16(MEDIAS['F16C'])[1]
    h = {r.tobytes() for r in ima}

    gx, gy = 40 + 24 * 6 + 5, 40 + 24 * 6 + 22          # zone utile de la 7e fenêtre (cascade de 24) : le GIF de « medias f.ima »

    def en_fenetre(quoi):
        v = []
        for _ in range(12):
            v.append(e.rgb()[gy:gy + 144, gx:gx + 256].tobytes())
            e.banc.images(3)
        e.ok('%s : le GIF en fenêtre (IMA1) joue, chaque capture est une image du fichier' % quoi, all(x in h for x in v) and len(set(v)) > 3,
             '%d justes sur 12, %d différentes' % (sum(x in h for x in v), len(set(v))))

    def vivant(quoi):
        a = e.ecran_hors_terminal()
        e.banc.images(20)
        b = e.ecran_hors_terminal()
        e.ok('%s : les fenêtres animées bougent' % quoi, np.count_nonzero(a != b) > 100, '%d pixels' % np.count_nonzero(a != b))
    en_fenetre('avant')
    vivant('avant')
    for nom in ('G640', 'FEMME', 'P320'):
        e.complet(nom, 'gif %s.ima' % nom.lower(), nom, touche=8, images=True, bureau=False, accord=nom == 'G640')
        e.banc.images(30)
        en_fenetre('après %s' % nom)
        vivant('après %s' % nom)
    m = e.mem()
    e.ok('la pile du noyau garde au moins 100 mots jamais touchés (%s)' % m, len(m) == 4 and m[-1] >= 100)
    e.note('programmes ouverts : plus haute place %d ; fin des surfaces %06X' % (e.maxp, e.fin_surfaces()))
    return e


# ====================================================================================================== S123
def _plein(nom_banc, noyau, reste, noms, casser=None):
    e = Essai14(nom_banc, noyau, [fichier(n) for n in noms] + [('f', 'GROS8.IRX', octets(os.path.join(T.P8.GEN, 'GROS8.IRX')))])
    e.pret()
    e.ouvrir(('carre',))
    b, f = e.gros(reste)
    e.maxp = e.places()
    e.note('surface de GROS8 : %06X à %06X ; fin des surfaces calculée : %06X' % (b, f, e.fin_surfaces()))
    e.egal('(préparation) la dernière surface finit à %06X' % (FIN_SURFACES - 64 * reste), f, FIN_SURFACES - 64 * reste)
    for n in noms:
        e.complet(n, 'gif %s.ima' % n.lower(), n, touche=6, images=True, accord=True, max_images=4000)
    return e


def S123a_collee_a_la_fin(noyau):
    """S123 : mémoire graphique pleine, la dernière surface collée à la fin (0x3F0000) : les cinq réserves recouvrent des surfaces, sauvées et remises."""
    return _plein('S123a', noyau, 0, ('FEMME', 'FEMME640', 'P320', 'G640', 'G1280'))


def S123b_limite_de_page(noyau):
    """S123 : la dernière surface finit exactement sur une limite de page (64 blocs libres) : 0x1004 = cette page, pas la suivante."""
    return _plein('S123b', noyau, 64, ('FEMME', 'G640'))


def S123c_un_bloc_libre(noyau):
    """S123 : un seul bloc libre à la fin."""
    return _plein('S123c', noyau, 1, ('FEMME', 'P1280'))


# ====================================================================================================== S124
def S124_touche_premiere_image(noyau):
    """S124 : mémoire graphique pleine, touche dès la 1re image montrée, dans les trois définitions : tout est remis."""
    noms = ('P320', 'P640', 'P1280', 'FEMME', 'G640')
    e = Essai14('S124', noyau, [fichier(n) for n in noms] + [('f', 'GROS8.IRX', octets(os.path.join(T.P8.GEN, 'GROS8.IRX')))])
    e.pret()
    e.ouvrir(('carre',))
    e.gros(0)
    e.maxp = e.places()
    for n in noms:
        s = e.complet(n, 'gif %s.ima' % n.lower(), n, touche=1, images=True)
        e.ok('%s : arrêté tout de suite (%d images montrées)' % (n, s.nvues), 1 <= s.nvues <= 4)
    return e


# ====================================================================================================== S125
def _refus(e, titre, cmd, motifs=('200A',)):
    """Une erreur avant tout : message, rien d'écrit dans la carte graphique, banques et bureau gardés."""
    e.efface()
    a0 = e.ecran_hors_terminal()
    s = e.jouer(titre, cmd, touche=3, max_images=2500)       # la touche : seulement si, à tort, le GIF joue
    e.ok('%s : erreur %s' % (titre, motifs[0]), any(m.lower() in s.msg.lower() for m in motifs), s.msg[-300:])
    if e.memoire(titre, s):
        d = np.flatnonzero(s.entree['gfx'] != s.sortie['gfx'])
        e.ok('%s : la carte graphique n\'a pas été touchée (ni écriture, ni commande, ni image)' % titre,
             not d.size and s.sortie['journal'] == s.entree['journal'] and s.nvues == 0, '%d mots, %d mots de commandes, %d images' % (d.size, s.sortie['journal'] - s.entree['journal'], s.nvues))
    e.premiere(titre, s, a0)
    attendre_bureau(e)
    a1 = e.ecran_hors_terminal()
    e.ok('%s : bureau identique hors du Terminal' % titre, np.array_equal(a0, a1), '%d pixels' % np.count_nonzero(a0 != a1))
    return s


def S125a_banque_en_argument(noyau):
    """S125 : le nombre après le nom : respecté s'il dépasse 0x1003 ; trop haut : 200A ; énorme : ni redémarrage ni banques abîmées."""
    e = Essai14('S125a', noyau, [fichier('FEMME'), fichier('F16C', 'F')])
    e.pret()
    e.ouvrir(('carre', 'carre'))
    e.maxp = e.places()
    for cmd, b in (('run gif.imx femme.ima 400', 400), ('run gif.imx femme.ima 480', 480), ('run gif.imx f.ima 400', 400)):
        e.efface()
        s = e.jouer(cmd, cmd, touche=3)
        e.memoire(cmd, s)
        e.bilan(cmd, s) if 'femme' in cmd else e.ok('%s : arrêté sans erreur' % cmd, 'erreur' not in s.msg, s.msg)
        if s.sortie:
            h = (80 + 16 * e.maxp) << 13
            e.ok('%s : rien n\'est écrit sous la banque %d' % (cmd, b), np.array_equal(s.entree['cpu'][h:b << 13], s.sortie['cpu'][h:b << 13]))
            e.ok('%s : quelque chose est écrit à partir de la banque %d' % (cmd, b), not np.array_equal(s.entree['cpu'][b << 13:504 << 13], s.sortie['cpu'][b << 13:504 << 13]))
    _refus(e, 'IMA2, banque 502 (3 banques de listes)', 'run gif.imx femme.ima 502')
    _refus(e, 'IMA2, banque 500 (listes, mais pas la sauvegarde)', 'run gif.imx femme.ima 500')
    _refus(e, 'IMA1, banque 500 (48 banques)', 'run gif.imx f.ima 500', ('200A', "trop d'images"))
    for cmd in ('run gif.imx femme.ima 99999', 'run gif.imx femme.ima 65568'):
        e.efface()
        s = e.jouer(cmd, cmd, touche=3)
        e.memoire(cmd, s)
        e.note('%s : %s' % (cmd, s.msg[-200:]))
    return e


def _recouvert(nom):
    """Mots de la zone gardée qu'une réserve recouvre AU MOINS, où qu'on la mette, carte pleine (mode 1280 : les images vont jusqu'à la page 0x1D0, la réserve
    ne tient pas dessous ; en haut, seuls les 65 536 mots au-dessus de 0x3F0000 sont libres). La 2e image (0x0F0000 à 0x1D0FFF) recouvre en plus les 15
    pages 0x1C2 à 0x1D0."""
    d = entete(octets(MEDIAS[nom]))
    assert d[7] == 0
    return d[9] * 5120 - 65536 + (0x1D1 - 0x1C2) * PAGE, d[10] * 1024


def S125b_memoire_cpu_pleine(noyau):
    """S125 : carte graphique pleine et trop peu de banques libres pour sauver ce que la réserve recouvre : 200A avant d'avoir touché à la carte."""
    e = Essai14('S125b', noyau, [fichier('G1280'), ('f', 'GROS8.IRX', octets(os.path.join(T.P8.GEN, 'GROS8.IRX')))])
    e.pret()
    e.ouvrir(('carre',))
    e.gros(0)
    e.maxp = e.places()
    rec, listes = _recouvert('G1280')
    e.note('G1280 : au moins %d mots à sauver (%d banques), listes %d mots' % (rec, -(-rec // 8192), listes))
    e.ok('(préparation) à la banque 400, la sauvegarde ne tient pas', listes + rec > (504 - 400) * 8192)
    _refus(e, 'G1280 à la banque 400, carte pleine', 'run gif.imx g1280.ima 400')
    e.complet('G1280 ensuite, sans banque : il y a la place', 'gif g1280.ima', 'G1280', touche=3, images=True, max_images=4000)
    return e


def S125c_quinze_programmes(noyau):
    """S125 : quatorze carrés et GROS8 (les 16 places) : ni G1280 ni FEMME (1280 x 720) n'ont de quoi sauver ce que leur réserve recouvre (200A) ; P640 joue."""
    e = Essai14('S125c', noyau, [fichier('G1280'), fichier('FEMME'), fichier('P640'), ('f', 'GROS8.IRX', octets(os.path.join(T.P8.GEN, 'GROS8.IRX')))])
    e.pret()
    e.ouvrir(['carre'] * 14)
    e.gros(0)
    e.maxp = 15                                            # Terminal + 14 carrés + GROS8 = les 16 places (plus de place pour « ps »)
    rec, listes = _recouvert('G1280')
    e.ok('(préparation) la sauvegarde de G1280 ne tient pas dans les banques 320 à 503', listes + rec > (504 - 320) * 8192, '%d mots' % (listes + rec))
    _refus(e, 'G1280, 16 programmes', 'gif g1280.ima')
    rec, listes = _recouvert('FEMME')                      # 187 banques à sauver + 3 de listes à partir de 320 : au-delà de 503
    e.ok('(préparation) la sauvegarde de FEMME ne tient pas non plus', -(-listes // 8192) + -(-rec // 8192) > 504 - 320, '%d mots' % (listes + rec))
    _refus(e, 'FEMME, 16 programmes', 'gif femme.ima')
    e.complet('P640, 16 programmes', 'gif p640.ima', 'P640', touche=6, images=True, accord=True)
    return e


# ====================================================================================================== S126
def _fautif(e, titre, cmd, code, max_images=2500):
    """Un fichier coupé ou faux : erreur, pas d'image, mémoire et bureau gardés."""
    e.efface()
    a0 = e.ecran_hors_terminal()
    fin = e.fin_surfaces()
    s = e.jouer(titre, cmd, touche=3, max_images=max_images)
    e.ok('%s : une erreur%s' % (titre, ' ' + code if code else ''), 'erreur' in s.msg and (not code or code in s.msg), s.msg[-300:])
    e.memoire(titre, s, fin)
    e.premiere(titre, s, a0)
    attendre_bureau(e)
    a1 = e.ecran_hors_terminal()
    e.ok('%s : bureau identique hors du Terminal' % titre, e.disp() == 1 and np.array_equal(a0, a1), '%d pixels, disp %d' % (np.count_nonzero(a0 != a1), e.disp()))


def S126a_coupes(noyau):
    """S126 : carte pleine ; FEMME coupé dans l'en-tête, après l'en-tête, pendant la réserve, pendant les listes."""
    b = octets(MEDIAS['FEMME'])
    d = entete(b)
    res = 512 + d[9] * 10240
    coupes = (('C0', b''), ('C1', b[:100]), ('C2', b[:512]), ('C3', b[:res // 2]), ('C4', b[:res]), ('C5', b[:res + 2048]), ('C6', b[:-2048]))
    fich = [('f', n + '.IMA', x) for n, x in coupes] + [fichier('P640'), ('f', 'GROS8.IRX', octets(os.path.join(T.P8.GEN, 'GROS8.IRX')))]
    e = Essai14('S126a', noyau, fich)
    e.pret()
    e.ouvrir(('carre',))
    e.gros(0)
    e.maxp = e.places()
    for n, x in coupes:
        _fautif(e, '%s (%d octets)' % (n, len(x)), 'gif %s.ima' % n.lower() if len(x) >= 4 else 'run gif.imx %s.ima' % n.lower(), '' if len(x) < 512 else '2008')
    e.complet('P640 ensuite', 'gif p640.ima', 'P640', touche=6, images=True)
    return e


def _chaine(nom_banc, noyau, nom, part, titre):
    b = octets(MEDIAS['FEMME'])
    e = Essai14(nom_banc, noyau, [('f', nom + '.IMA', b), ('f', 'GROS8.IRX', octets(os.path.join(T.P8.GEN, 'GROS8.IRX')))], casse=((nom + '.IMA', part),))
    e.pret()
    e.ouvrir(('carre',))
    e.gros(0)
    e.maxp = e.places()
    _fautif(e, titre, 'gif %s.ima' % nom.lower(), '2005', max_images=8000)
    return e


def S126e_chaine_coupee_listes(noyau):
    """S126 : carte pleine ; la chaîne FAT de FEMME s'arrête à 99 % (dans les listes), la taille du dossier reste : erreur 2005, rien d'abîmé."""
    return _chaine('S126e', noyau, 'L99', 0.99, 'L99 : chaîne coupée dans les listes')


def S126f_chaine_coupee_reserve(noyau):
    """S126 : carte pleine ; la chaîne FAT de FEMME s'arrête à 40 % (dans la réserve) : erreur 2005, rien d'abîmé, pas de blocage."""
    return _chaine('S126f', noyau, 'R40', 0.4, 'R40 : chaîne coupée dans la réserve')


def S126b_entetes_faux(noyau):
    """S126 : en-têtes faux (mode, version, réserve, listes, durées, nombre d'images, marque)."""
    b = octets(MEDIAS['P640'])
    cas = (('mode 3', 7, 3, '2006'), ('version 2', 2, 2, '2006'), ('réserve 723 bandes', 9, 723, '2006'), ('réserve 65535 bandes', 9, 65535, '2006'), ('réserve 700 bandes, fichier court', 9, 700, '2008'),
           ('listes vides', 10, 0, '2006'), ('listes 3777', 10, 3777, '2006'), ('listes 65535', 10, 65535, '2006'), ('durée nulle', 33, 0, '2006'), ('durée 256', 32, 256, '2006'),
           ('225 images', 5, 225, '2006'), ('0 image', 5, 0, ''), ('marque IMA3', 1, 0x4133, ''))
    e = Essai14('S126b', noyau, [('f', 'F%02d.IMA' % i, mots_patch(b, m, v)) for i, (_, m, v, _) in enumerate(cas)])
    e.pret()
    e.ouvrir(('carre', 'carre'))
    e.maxp = e.places()
    for i, (nom, m, v, code) in enumerate(cas):
        _fautif(e, nom, ('gif f%02d.ima' if nom != 'marque IMA3' else 'run gif.imx f%02d.ima') % i, code)
    return e


def _au_hasard(e, titre, cmd):
    """Un fichier complet au contenu au hasard (limite acceptée, voir l'en-tête) : seules les banques des programmes ouverts sont jugées ; le reste est noté."""
    h = (80 + 16 * e.maxp) << 13
    s = e.sonde = Sonde(e)
    n0 = len(e.banc.uart())
    panne = ''
    try:
        e.taper_t(cmd)
        e.entree_t()
        for k in range(2500):
            e.banc.images(1)
            if s.sortie is not None:
                break
            if (s.nvues >= 3 or k >= 600) and k % 100 == 0:
                e.banc.touche(ESPACE)
        e.banc.images(20)
    except RuntimeError as ex:
        panne = str(ex)[:200]
    finally:
        s.ranger()
    e.ok('%s : le programme a été lancé' % titre, s.entree is not None, repr(e.banc.uart()[n0:][-200:]))
    if s.entree is None:
        return
    a, b = s.entree, s.sortie or s.photo()
    d = banques_changees(a, b, 64 << 13, h)
    e.ok('%s : banques des programmes ouverts (64 à %d) identiques' % (titre, (h >> 13) - 1), not d.size, '%d mots changés' % d.size)
    f = e.fin_surfaces()
    e.note('%s (limite acceptée, non jugé) : %s ; %d mots de la carte graphique changés entre 0x1C2000 et %06X ; %d mots des banques 32 à 63 ; moniteur redémarré : %s ; %s UART %r'
           % (titre, 'a rendu la main' if s.sortie else 'N\'A PAS rendu la main', np.count_nonzero(a['gfx'][DEBUT_GARDE:f] != b['gfx'][DEBUT_GARDE:f]), f,
              banques_changees(a, b, 32 << 13, 64 << 13).size, 'oui' if e.redemarre(n0) else 'non', panne, e.banc.uart()[n0:][-120:]))


def S126c_listes_au_hasard(noyau):
    """S126 : en-tête juste : listes à zéro et à 0xFFFF (tout est gardé) ; listes, puis réserve et listes, au hasard (seules les banques des programmes sont exigées)."""
    b = octets(MEDIAS['P640'])
    res = 512 + entete(b)[9] * 10240
    rng = np.random.default_rng(5)
    h1 = b[:res] + rng.integers(0, 256, len(b) - res, np.uint8).tobytes()
    h2 = b[:512] + rng.integers(0, 256, len(b) - 512, np.uint8).tobytes()
    h3 = b[:res] + bytes(len(b) - res)
    h4 = b[:res] + b'\xff' * (len(b) - res)

    def machine(nom, fichiers):
        e = Essai14(nom, noyau, fichiers)
        e.pret()
        e.ouvrir(('carre', 'carre'))
        e.maxp = e.places()
        return e

    e = machine('S126c', [('f', 'H0.IMA', h3), ('f', 'H1.IMA', h4)])
    for i, quoi in enumerate(('listes à zéro', 'listes à 0xFFFF')):
        e.efface()
        titre = 'H%d (%s)' % (i, quoi)
        s = e.jouer(titre, 'gif h%d.ima' % i, touche=3, max_images=1200)
        e.ok('%s : le programme a été lancé' % titre, s.entree is not None, s.msg[-200:])
        if s.entree is not None and s.sortie is not None:
            h = (80 + 16 * e.maxp) << 13
            d = banques_changees(s.entree, s.sortie, 32 << 13, h)
            e.ok('%s : banques 32 à %d identiques' % (titre, (h >> 13) - 1), not d.size, '%d mots changés' % d.size)
            f = e.fin_surfaces()
            n = np.count_nonzero(s.entree['gfx'][DEBUT_GARDE:f] != s.sortie['gfx'][DEBUT_GARDE:f])
            e.ok('%s : mémoire graphique identique de 0x1C2000 à %06X' % (titre, f), not n, '%d mots changés' % n)
    acquis = list(e.res)
    e.jeter()
    for nom, x, titre in (('H2', h2, 'H2 (réserve et listes au hasard)'), ('H3', h1, 'H3 (listes au hasard)')):
        e = machine('S126c_' + nom, [('f', nom + '.IMA', x)])            # une machine neuve : la précédente peut être abîmée
        _au_hasard(e, titre, 'gif %s.ima' % nom.lower())
        acquis += e.res
        e.jeter()
    e = machine('S126c_P640', [fichier('P640')])
    e.complet('P640 sur une machine neuve', 'gif p640.ima', 'P640', touche=6, images=True)
    e.res[:0] = acquis
    return e


def S126d_carte_sd_en_panne(noyau):
    """S126 : carte graphique pleine ; la carte SD renvoie un jeton d'erreur au 200e secteur lu par GIF.IMX (dans la réserve, pages déjà mises de côté) : erreur, tout est remis."""
    e = Essai14('S126d', noyau, [fichier('FEMME'), fichier('P640'), ('f', 'GROS8.IRX', octets(os.path.join(T.P8.GEN, 'GROS8.IRX')))])
    e.pret()
    e.ouvrir(('carre',))
    e.gros(0)
    e.maxp = e.places()
    carte, origine, lus = e.banc.card, e.banc.card.exchange, [0]

    def echange(b):
        s = getattr(e, 'sonde', None)
        if s is not None and s.entree is not None and s.sortie is None and carte.cs and not carte.out and carte.stream is not None:
            lus[0] += 1
            if lus[0] == 200:
                carte.out = [0xFF] * carte.gap + [0x08]       # jeton « erreur de données »
                carte.stream += 1
        return origine(b)
    carte.exchange = echange
    _fautif(e, 'panne SD dans la réserve', 'gif femme.ima', '')
    e.ok('panne SD dans la réserve : la panne a bien été injectée', lus[0] >= 200, '%d secteurs' % lus[0])
    carte.exchange = origine
    e.complet('P640 ensuite', 'gif p640.ima', 'P640', touche=6, images=True)
    return e


# ====================================================================================================== S127
def S127_sans_marque(noyau):
    """S127 : GIF.IMX sans marque (660c63e, puis raccourcis à 1 et 3 mots) : jamais lancé, message, -1 ; par gif, run, chemin, plein(), outil()."""
    T.P8.compiler('PLEIN8', open(os.path.join(T.P8.SRC, 'PLEIN8.c')).read())
    v = octets(CFG['vieux'])
    e = Essai14('S127', noyau, [fichier('P640', 'FEMME'), fichier('F16C', 'F'), ('d', 'SOUS'), ('f', 'SOUS/GIF.IMX', v), ('d', 'UN'), ('f', 'UN/GIF.IMX', v[:2]),
                                ('d', 'TROIS'), ('f', 'TROIS/GIF.IMX', v[:6]), ('f', 'PLEIN8.IRX', octets(os.path.join(T.P8.GEN, 'PLEIN8.IRX')))], gif=CFG['vieux'])
    e.pret()
    e.ouvrir(('carre', 'carre'))
    e.maxp = e.places()
    for cmd in ('gif femme.ima', 'gif f.ima', 'run gif.imx femme.ima', 'run gif femme.ima 400', 'run /gif.imx f.ima', 'run sous/gif.imx femme.ima', 'run un/gif.imx femme.ima',
                'run trois/gif.imx femme.ima'):
        e.efface()
        a0 = e.ecran_hors_terminal()
        s = e.jouer(cmd, cmd, touche=2, max_images=1500)
        e.ok('%s : pas lancé' % cmd, s.entree is None, 'le programme a été recopié en 0x1000 ; %s' % s.msg[-200:])
        if cmd.startswith(('run un/', 'run trois/')):
            e.ok('%s : un message' % cmd, bool(s.msg), s.msg)
            e.note('%s : %s' % (cmd, s.msg))
        else:
            e.ok('%s : « %s »' % (cmd, REFUS), REFUS in s.msg, s.msg[-300:])
        e.ok('%s : bureau identique hors du Terminal' % cmd, e.disp() == 1 and np.array_equal(a0, e.ecran_hors_terminal()))
    for c, titre in (('a', 'plein()'), ('d', 'outil()')):
        e.efface()
        s = e.jouer(titre, 'plein8 %s' % c, touche=2, max_images=1500)
        e.ok('%s : pas lancé, -1' % titre, s.entree is None and '@PLEIN8 %s -1' % c in s.uart, s.uart[-200:])
    e.essai('le Terminal répond encore', 'echo fini', ['fini'], 0)
    return e


# ====================================================================================================== S128
def S128_medias(noyau):
    """S128 : « Médias » : un IMA2 joue en plein écran (clic, et « medias NOM »), un IMA1 en fenêtre ; mémoire et banques gardées."""
    e = Essai14('S128', noyau, [fichier('P640', 'A'), fichier('F16C', 'B'), fichier('P1280', 'C')])
    e.boot_t()
    e.ouvre_medias()                                       # 2e fenêtre : les places MX, MY, GX, GY de scenarios9
    e.activer_terminal()
    e.maxp = e.places()

    def cliquer(ligne):
        e.clic_ligne(ligne, True)
        e.banc.images(90)
        if e.sonde.entree is None:                         # [ambigu] un 2e clic dans la fenêtre du GIF est permis
            e.vers(S9.GX + 60, S9.GY + 88)
            e.banc.clic(1)
    L = [' '.join(l.split()) for l in e.lignes()]
    e.ok('la liste montre les trois GIF', all(any(l.startswith(n + ' GIF') for l in L) for n in ('A.IMA', 'B.IMA', 'C.IMA')), str(L))
    for ligne, nom in ((next(i for i, l in enumerate(L) if l.startswith('A.IMA')), 'P640'), (next(i for i, l in enumerate(L) if l.startswith('C.IMA')), 'P1280')):
        titre = 'clic sur %s' % nom
        s = e.jouer(titre, lambda ligne=ligne: cliquer(ligne), touche=8, images=True, terminal=False)
        e.ok('%s : plein écran' % titre, s.sortie is not None and s.nvues >= 8, '%d %s' % (s.nvues, s.msg[-200:]))
        if e.memoire(titre, s):
            e.images_justes(titre, s, nom)
        e.vers(1270, 712)                                  # le pointeur ne doit pas rester sur la liste (pendant le plein écran la souris est perdue)
        e.banc.images(10)
        e.ok('%s : la liste revient' % titre, [l.split()[0] for l in e.lignes()] == [l.split()[0] for l in L], str(e.lignes()[:5]))
    e.clic_ligne(next(i for i, l in enumerate(L) if l.startswith('B.IMA')))
    e.banc.images(300)
    ref = S9.refs16(MEDIAS['F16C'])[1]
    v = e.suivre_g(ref, 20, 2)
    e.ok('B.IMA (IMA1) joue en fenêtre, au pixel près', -1 not in v and len(set(v)) > 4, str(v))
    e.activer_terminal()
    e.efface()
    s = e.jouer('medias a.ima', 'medias a.ima &', touche=8, images=True, terminal=False)
    e.ok('medias a.ima : plein écran', s.sortie is not None and s.nvues >= 8, '%d %s' % (s.nvues, s.msg[-200:]))
    if e.memoire('medias a.ima', s):
        e.images_justes('medias a.ima', s, 'P640')
    return e


def S128b_medias_sans_marque(noyau):
    """S128 : « Médias » avec le GIF.IMX sans marque : un clic sur un IMA2, puis sur un IMA1 trop long (plein écran) : jamais lancé, pas de redémarrage."""
    e = Essai14('S128b', noyau, [fichier('P640', 'A'), ('f', 'B.IMA', octets(S9.PYRAGIF)), fichier('F16C', 'C')], gif=CFG['vieux'])
    e.boot_t()
    e.ouvre_medias()
    e.activer_terminal()
    e.maxp = e.places()
    L = [l.split()[0] for l in e.lignes()]

    def cliquer(nom):
        e.clic_ligne(L.index(nom), True)
        e.banc.images(60)
        e.vers(S9.GX + 60, S9.GY + 88)                     # la fenêtre qui explique : un clic lance le plein écran
        e.banc.clic(1)
        e.vers(*(1270, 712))
    for nom in ('A.IMA', 'B.IMA'):
        e.banc.images(10)
        s = e.jouer('clic sur %s' % nom, lambda nom=nom: cliquer(nom), touche=2, terminal=False)
        e.ok('clic sur %s : GIF.IMX pas lancé' % nom, s.entree is None, 'recopié en 0x1000 ; %d images montrées' % s.nvues)
        e.ok('clic sur %s : le bureau reste, la liste aussi' % nom, e.disp() == 1 and [l.split()[0] for l in e.lignes()] == L, str(e.lignes()[:5]))
    e.banc.images(10)
    e.clic_ligne(L.index('C.IMA'))
    e.banc.images(300)
    v = e.suivre_g(S9.refs16(MEDIAS['F16C'])[1], 12, 2)
    e.ok('ensuite, un IMA1 court joue en fenêtre (« Médias » est vivant)', -1 not in v and len(set(v)) > 3, str(v))
    return e


# ====================================================================================================== S129
def S129_ima1(noyau):
    """S129 : IMA1 avec des programmes ouverts : banques et bureau gardés ; 224 images : 200A ; une banque haute permise."""
    e = Essai14('S129', noyau, [fichier('F16C', 'F'), ('f', 'LONG.IMA', S9.ima_trop_long())])
    e.pret()
    e.ouvrir(['carre'] * 5)
    e.maxp = e.places()
    for cmd in ('gif f.ima', 'run gif.imx f.ima', 'run gif.imx f.ima 450'):
        e.efface()
        a0 = e.ecran_hors_terminal()
        fin = e.fin_surfaces()

        s = e.jouer(cmd, cmd, touche=1)                    # IMA1 n'écrit pas DISP_BASE : la touche vient au bout de 10 s
        r = s.rep
        e.ok('%s : joué puis arrêté' % cmd, r.ok and any('0 en retard (arrete)' in l for l in r.sortie), str(r.sortie))
        e.memoire(cmd, s, fin)
        e.ok('%s : bureau identique hors du Terminal' % cmd, np.array_equal(a0, e.ecran_hors_terminal()))
    _refus(e, 'IMA1 de 224 images', 'gif long.ima', ('200A', "trop d'images"))
    return e


SCENARIOS = [S120a_320, S120b_640, S120c_1280, S120d_femme, S121a_lancements, S121b_plein_outil, S121c_outil_direct, S122_fenetres, S123a_collee_a_la_fin, S123b_limite_de_page,
             S123c_un_bloc_libre, S124_touche_premiere_image, S125a_banque_en_argument, S125b_memoire_cpu_pleine, S125c_quinze_programmes, S126a_coupes, S126b_entetes_faux,
             S126c_listes_au_hasard, S126d_carte_sd_en_panne, S126e_chaine_coupee_listes, S126f_chaine_coupee_reserve, S127_sans_marque, S128_medias, S128b_medias_sans_marque, S129_ima1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(T.IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=T.CFG['apps'])
    ap.add_argument('--gif', default=CFG['gif'])
    ap.add_argument('--vieux', default=None)
    ap.add_argument('--par-run', action='store_true', help='« run gif.imx X » au lieu de « gif X » (contrôle négatif : le Terminal 0x0C02 refuse les IMA2)')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join(f.__name__ for f in SCENARIOS))
        return 0
    T.CFG['apps'] = os.path.abspath(a.apps)
    CFG['gif'] = os.path.abspath(a.gif)
    CFG['par_run'] = a.par_run
    if not BA.CA.principal_verifie():
        return 2
    os.makedirs(T.SORTIE, exist_ok=True)
    CFG['vieux'] = a.vieux and os.path.abspath(a.vieux)
    if not CFG['vieux']:
        r = subprocess.run(['git', '-C', IM1, 'show', '660c63e:exemples/GIF.IMX'], capture_output=True)
        if r.returncode:
            print('GIF.IMX de 660c63e introuvable : --vieux')
            return 2
        CFG['vieux'] = os.path.join(T.SORTIE, 'GIF_660c63e.IMX')
        with open(CFG['vieux'], 'wb') as fh:
            fh.write(r.stdout)
    w = struct.unpack('>5H', octets(CFG['gif'])[:10])
    print('GIF.IMX essayé : %s (%s)' % (CFG['gif'], 'marqué « IR », version %d' % w[3] if w[2] == 0x4952 else 'SANS marque'))
    T.compiler_essais()
    T.P8.compiler('GROS8', open(os.path.join(T.P8.SRC, 'GROS8.c')).read())
    fabriquer_medias()
    ok = tot = 0
    echecs = []
    for f in SCENARIOS:
        if a.noms and not any(f.__name__.startswith(x) for x in a.noms):
            continue
        print('== %s : %s' % (f.__name__, f.__doc__.split('\n')[0]), flush=True)
        e = None
        avant = []
        _init = Essai14.__init__

        def init(self, *x, **k):
            _init(self, *x, **k)
            avant.append(self)
        Essai14.__init__ = init
        try:
            e = f(os.path.abspath(a.noyau))
            e.fin()
            res = e.res
        except Exception as ex:      # noqa: BLE001 : les cas déjà jugés sont gardés
            if not isinstance(ex, S8.Bloque):
                traceback.print_exc()
            res = list(avant[-1].res) if avant else []
            res.append((False, 'scénario arrêté', str(ex)[:200]))
            if avant:
                avant[-1].jeter()
        finally:
            Essai14.__init__ = _init
        n = sum(1 for r in res if r[0])
        print('   => %s : %d/%d' % (f.__name__, n, len(res)), flush=True)
        tot += len(res)
        ok += n
        echecs += ['[%s] %s : %s' % (f.__name__, r[1], str(r[2])[:300]) for r in res if not r[0]]
    for t in echecs:
        print('   ECHEC %s' % t)
    print('== bilan : %d / %d cas OK' % (ok, tot))
    return 1 if echecs else 0


if __name__ == '__main__':
    sys.exit(main())
