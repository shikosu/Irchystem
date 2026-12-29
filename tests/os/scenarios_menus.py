#!/usr/bin/env python3
"""scenarios_menus.py : le menu du fond avec un sous-menu par dossier et des pages (lot S7), écrit d'après le CONTRAT seul (rapport 33, rapport 05 §7 bis).

    python3 scenarios_menus.py --noyau /chemin/IRCHYS.IMX [--liste] [--graine N] [M01 M02 ...]

Le menu est lu à l'ÉCRAN : la boîte est ce qui diffère du fond d'avant son ouverture, les lignes sont les textes (police 8 x 16) qu'on y décode, avec
leur place. Rien n'est lu dans la mémoire du noyau. Les cartes SD sont faites par mkfs.fat et mtools (sdcard8.py) ; l'ordre de la carte est celui que
dit mdir, et le modèle du menu (classe Modele) en tire les pages attendues. Les programmes d'essai écrivent « @CWD NOM DOSSIER » sur l'UART avec leur
marque et dossier_courant(), puis finissent : ils n'ouvrent pas de fenêtre.

Ce que le contrat ne fixe pas, le banc l'accepte (et le dit par une NOTE) :
 - « Quitter Irchystem » et « Éteindre » sur les pages 2 et suivantes du menu du fond (ils sont exigés sur la première, refusés dans un dossier) ;
 - après « < NOM », la première page du menu du fond ou celle d'où l'on venait ;
 - carte illisible au moment d'ouvrir une page d'un dossier : tout sauf des lignes de fichiers."""
import argparse
import os
import random
import subprocess
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'terminal'))
import numpy as np      # noqa: E402
import banc as BA       # noqa: E402
import ecran as E       # noqa: E402
import progs as P       # noqa: E402
import sdcard8 as SD    # noqa: E402

SORTIE = os.path.join(ICI, 'sortie')
ECHAP = 0x29
MAXL = 16
QUITTER, ETEINDRE, SUITE = 'Quitter Irchystem', '\xc9teindre', 'Suite...'
NOYAU = None
GRAINE = None


class Abandon(Exception):
    """La suite du scénario n'a plus de sens (une page attendue n'est pas là)."""


# ======================================================================================================
#  La police et la lecture d'une ligne de texte
# ======================================================================================================
_glyphes = None


def glyphes():
    global _glyphes
    if _glyphes is None:
        police = E.gm.load_font(os.path.join(BA.IM1, 'font_ref.hex'))
        _glyphes = {}
        for c in list(range(32, 127)) + list(range(192, 256)):
            m = np.array([[police[c * 16 + l] >> (7 - b) & 1 for b in range(8)] for l in range(16)], dtype=bool)
            _glyphes.setdefault(m.tobytes(), chr(c))
    return _glyphes


def lire_ligne(img, ig, x0, x1, y):
    """Le texte écrit à partir de x0 + 8 sur les 16 lignes de pixels y..y+15, ou None. Deux couleurs au plus ; les pixels `ig` (le pointeur) comptent pour le fond."""
    g = glyphes()
    a, b = x0 + 8, min(x1 - 3, 1280)
    z = img[y:y + 16, a:b]
    n = z.shape[1] // 8
    if n < 1 or z.shape[0] < 16:
        return None
    z = z[:, :8 * n]
    cols, nb = np.unique(z[~ig[y:y + 16, a:a + 8 * n]], return_counts=True)
    if len(cols) != 2:
        return None
    encre = (z != cols[np.argmax(nb)]) & ~ig[y:y + 16, a:a + 8 * n]
    cases = [g.get(encre[:, 8 * k:8 * k + 8].tobytes()) for k in range(n)]
    fleche = False
    if None in cases:                                    # « > » d'un dossier posé hors de la grille de 8 pixels
        chevron = next(np.frombuffer(m, dtype=bool).reshape(16, 8) for m, c in g.items() if c == '>')
        for x in range(8 * n - 8, 8 * cases.index(None) - 8, -1):
            if x >= 0 and (encre[:, x:x + 8] == chevron).all():
                encre = encre.copy()
                encre[:, x:x + 8] = False
                cases = [g.get(encre[:, 8 * k:8 * k + 8].tobytes()) for k in range(n)]
                fleche = True
                break
        if None in cases:
            return None
    t = ''.join(cases).rstrip()
    if t.endswith(' >'):
        t, fleche = t[:-1].rstrip(), True
    if not t.strip():
        return None
    return t + (' >' if fleche else '')


class Vue:
    """Un menu lu à l'écran : sa boîte et ses lignes (texte, y du haut du texte)."""

    def __init__(self, boite, lignes):
        self.x0, self.y0, self.x1, self.y1 = boite
        self.lignes = lignes

    @property
    def textes(self):
        return [t for t, _ in self.lignes]

    @property
    def l(self):
        return self.x1 - self.x0 + 1

    @property
    def h(self):
        return self.y1 - self.y0 + 1

    def point(self, texte):
        for t, y in self.lignes:
            if t == texte:
                return (self.x0 + min(60, self.l // 2), y + 8)     # (« < UN » seul fait un menu de 48 px)
        raise Abandon('pas de ligne « %s » dans le menu : %s' % (texte, self.textes))

    def __str__(self):
        return 'boîte (%d, %d) %dx%d : %s' % (self.x0, self.y0, self.l, self.h, self.textes)


# ======================================================================================================
#  La carte et le modèle du menu
# ======================================================================================================
def dossier_courant_de(dossier):
    return '/' + dossier if dossier else '/'


_prog = None
MARQUE = 'QZ' * 14


def programme(marque):
    """Le programme d'essai (un seul compilé), avec sa marque écrite à la place de MARQUE (un caractère par mot)."""
    global _prog
    if _prog is None:
        os.makedirs(P.GEN, exist_ok=True)
        src = os.path.join(P.GEN, 'CWDM.c')
        with open(src, 'w') as fh:
            fh.write('#include "tnoyau.h"\nstruct n2 { int saut[54]; int (*cwd)(); };\nchar d[72];\n'
                     'int main() { struct n2 *n; n = (struct n2 *)0x1040; d[0] = 0; n->cwd(d, 70); pc(10); pc(\'@\'); ps("CWD "); ps("%s"); pc(\' \'); ps(d); pc(10); return 0; }\n' % MARQUE)
        r = subprocess.run([P.CC, '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(ICI, 'irx_depart.s'), '-I', ICI, '-I', os.path.join(P.IRCH, 'lib'), src],
                           capture_output=True, text=True, cwd=P.IRCH)
        if r.returncode or 'rreur' in r.stdout + r.stderr:
            raise RuntimeError('cc : ' + r.stdout + r.stderr)
        s = src[:-2] + '.s'
        imx = os.path.join(P.GEN, 'CWDM.IRX')
        r = subprocess.run([P.AS, '-I', ICI, s, imx], capture_output=True, text=True, cwd=P.IRCH)
        if r.returncode or 'rreur' in r.stdout + r.stderr:
            raise RuntimeError('as : ' + r.stdout + r.stderr)
        _prog = open(imx, 'rb').read()
    motif = b''.join(bytes((0, ord(c))) for c in MARQUE)
    if _prog.count(motif) != 1:
        raise RuntimeError('marque introuvable dans le programme d\'essai')
    assert len(marque) <= len(MARQUE)
    return _prog.replace(motif, b''.join(bytes((0, ord(c))) for c in marque.ljust(len(MARQUE), '\0')))


def marque_de(dossier, nom):
    return (dossier + '/' if dossier else '') + nom


def entrees(arbre, dossier=''):
    """arbre : liste dans l'ordre de la carte de noms de fichiers (str) et de dossiers (nom, sous-arbre). Rend les entrées pour sdcard8.creer."""
    out, lot = [], []
    pre = dossier + '/' if dossier else ''

    def vider():
        if lot:
            out.append(('lot', list(lot), dossier))
            lot.clear()
    for x in arbre:
        if isinstance(x, tuple):
            vider()
            out.append(('d', pre + x[0]))
            out.extend(entrees(x[1], pre + x[0]))
        elif x.endswith('.IRX'):
            lot.append((x, programme(marque_de(dossier, x[:-4]))))
        else:
            lot.append((x, b'rien\n'))
    vider()
    return out


class Modele:
    """Le menu d'après le contrat : listes lues sur l'image par mdir, lignes de DEMARRE.TXT."""

    def __init__(self, img, demarre):
        self.img = img
        self.demarre = []                                  # (nom affiché, chemin)
        for l in (demarre or [])[:MAXL]:
            nom, _, ch = l.partition('=')
            if not ch:
                ch, nom = l, l[:-4]
            self.demarre.append((nom, ch))
        self.relire()

    def relire(self):
        deja = {ch for _, ch in self.demarre}
        self.racine = [('prog', n, ch) for n, ch in self.demarre]
        liste = SD.mdir(self.img)
        self.racine += [('prog', n[:-4], n) for n, d, _ in liste if not d and n.endswith('.IRX') and n not in deja]
        self.dossiers = {}
        for n, d, _ in liste:
            if d and n != 'BIN':
                f = [x for x, dd, _ in SD.mdir(self.img, n) if not dd and x.endswith('.IRX')]
                if f:
                    self.dossiers[n] = [('prog', x[:-4], n + '/' + x) for x in f]
                    self.racine.append(('dir', n + ' >', n))

    @staticmethod
    def decouper(lst):
        if len(lst) <= MAXL:
            return [list(lst)]
        return [lst[i:i + MAXL - 1] + [('suite', SUITE, None)] for i in range(0, len(lst), MAXL - 1)]

    def pages(self, dossier=None):
        if dossier is None:
            return self.decouper(self.racine)
        return [[('retour', '< ' + dossier, None)] + p for p in self.decouper(self.dossiers[dossier])]

    def attendu(self, dossier, k):
        """Les listes de textes permises pour la page k (la première est la préférée)."""
        t = [x[1] for x in self.pages(dossier)[k]]
        if dossier is not None:
            return [t]
        return [t + [QUITTER, ETEINDRE]] + ([t] if k else [])


# ======================================================================================================
#  Un essai : une carte, un noyau, un pointeur
# ======================================================================================================
class Banc(BA.Banc):
    """BA.Banc sur une image déjà faite (avec des dossiers)."""

    def __init__(self, img, etape=None):
        self.img = img
        self.card = BA.SDCard.from_image(img)
        self.carte = BA.CA.spec(etape)
        self.gfx = BA.CA.fabriquer(BA.GfxCardRapide, etape)
        self.s = BA.SessionRapide(os.path.join(BA.IM1, 'monitor_uart.hex'), self.card, gfx=self.gfx, timing='nouveau')
        self.cpu = self.s.cpu
        self.cpu.sd_timing = True
        self.pos_uart = len(self.cpu.uart_tx)
        self.texte_uart = ''
        self.lignes_vues = 0


class Essai:
    def __init__(self, nom):
        self.nom = nom
        self.res, self.notes = [], []
        self.t0 = time.time()
        self.imgs = []
        self.b = None
        self.n_carte = 0
        self.vues = {}                                     # nombre de lignes -> hauteur de la boîte
        self.dits = set()

    def ok(self, texte, cond, detail=''):
        self.res.append((bool(cond), texte, detail))
        print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> ' + str(detail)), flush=True)
        return bool(cond)

    def note(self, texte, une_fois=False):
        if une_fois and texte in self.dits:
            return
        self.dits.add(texte)
        self.notes.append(texte)
        print('   NOTE  ' + texte)

    def exiger(self, texte, cond, detail=''):
        if not self.ok(texte, cond, detail):
            if self.b:
                os.makedirs(SORTIE, exist_ok=True)
                try:
                    from PIL import Image
                    a = self.b.ecran()
                    im = np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], axis=2).astype(np.uint8)
                    Image.fromarray(im).save(os.path.join(SORTIE, self.nom + '.png'))
                except Exception:      # noqa: BLE001
                    pass
            raise Abandon(texte)

    # ---- carte et démarrage ----
    def carte(self, arbre, demarre=None, img=None):
        os.makedirs(BA.BUILD, exist_ok=True)
        self.n_carte += 1
        if img is None:
            img = os.path.join(BA.BUILD, '%s_%d.img' % (self.nom, self.n_carte))
            ent = [('f', 'IRCHYS.IMX', open(NOYAU, 'rb').read())]
            if demarre is not None:
                ent.append(('f', 'DEMARRE.TXT', ('\r\n'.join(demarre) + '\r\n').encode('latin-1')))
            SD.creer(img, ent + entrees(arbre))
        self.imgs.append(img)
        self.m = Modele(img, demarre)
        self.b = Banc(img)
        self.p = (640, 360)
        self.b.souris(0, 0, 0)
        self.b.images(1)
        self.b.demarrer(max_images=900)
        self.b.images(40)
        return self.m

    def fin(self):
        for i in self.imgs:
            try:
                os.remove(i)
            except OSError:
                pass
        ok = sum(1 for r in self.res if r[0])
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, ok, len(self.res), time.time() - self.t0))

    # ---- UART ----
    def lances(self, depuis=0):
        return [(m[1], m[2]) for m in self.b.messages()[depuis:] if len(m) == 3 and m[0] == 'CWD']

    def marque(self):
        return len(self.b.messages())

    # ---- gestes ----
    def vers(self, x, y, btn=0):
        x, y = max(0, min(1279, x)), max(0, min(719, y))
        self.b.bouger(x - self.p[0], y - self.p[1], btn)
        self.p = (x, y)

    def clic(self, x, y, btn=1):
        self.vers(x, y)
        self.b.images(1)
        self.b.clic(btn, 2)

    def echap(self):
        self.b.touche(ECHAP)
        self.b.images(4)

    def garer(self, boite):
        """Pointeur hors de la boîte, pour la lire."""
        x0, y0, x1, y1 = boite
        for x, y in ((640, 360), (60, 600), (1200, 60), (60, 60), (1200, 600)):
            if not (x0 - 20 <= x <= x1 + 4 and y0 - 24 <= y <= y1 + 4):
                self.vers(x, y)
                self.b.images(3)
                return

    # ---- l'écran ----
    def masque(self):
        ig = np.zeros((720, 1280), dtype=bool)
        x, y = self.p
        ig[y:y + 17, x:x + 12] = True
        return ig

    def fond_avant(self):
        img = self.b.ecran565()
        return img, self.masque()

    def diff(self, img=None):
        img = self.b.ecran565() if img is None else img
        ref, ig = self.fond
        return (img != ref) & ~ig & ~self.masque() & ~self.exclu

    def boite(self, img=None):
        d = np.argwhere(self.diff(img))
        if len(d) < 50:
            return None
        y0, x0 = d.min(0)
        y1, x1 = d.max(0)
        return int(x0), int(y0), int(x1), int(y1)

    def lire(self, boite=None):
        """La Vue du menu ouvert, ou None."""
        img = self.b.ecran565()
        bx = boite or self.boite(img)
        if bx is None:
            return None
        x0, y0, x1, y1 = bx
        ig = self.masque()
        lignes, y = [], y0
        while y <= y1 - 15:
            t = lire_ligne(img, ig, x0, x1, y)
            if t is None:
                y += 1
            else:
                lignes.append((t, y))
                y += 16
        return Vue(bx, lignes)

    def attendre(self, permis, n=40):
        """Attend (n images au plus) que le menu montre une des listes de textes `permis` ; rend la dernière Vue lue."""
        k = 0
        while True:
            v = self.lire()
            if (v is not None and v.textes in permis) or k >= n:
                return v
            self.b.images(2)
            k += 2

    def ouvrir(self, x=400, y=100):
        self.vers(x, y)
        self.b.images(3)
        self.exclu = np.zeros((720, 1280), dtype=bool)
        self.fond = self.fond_avant()
        self.b.clic(2, 2)
        self.b.images(8)
        self.clic_ouv = (self.p[0], self.p[1])
        bx = self.boite()
        if bx:
            self.garer(bx)

    def page(self, texte, dossier, k, coin=None, permis=None):
        """Vérifie que le menu ouvert est la page k de `dossier` (None : menu du fond). `coin` : le coin (x, y) du menu qu'il remplace (ou le point du clic)."""
        permis = permis or self.m.attendu(dossier, k)
        v = self.attendre(permis)
        self.exiger(texte + ' : ' + ' | '.join(permis[0]) if len(permis[0]) <= 6 else '%s : %d lignes, de « %s » à « %s »' % (texte, len(permis[0]), permis[0][0], permis[0][-1]),
                    v is not None and v.textes in permis, 'attendu %s ; lu %s' % (permis[0], v))
        if dossier is None and k:
            self.note('menu du fond, page 2 et suivantes : « Quitter Irchystem » et « Éteindre » %s' % ('présents' if QUITTER in v.textes else 'absents'), True)
        self.verifier_place(texte, v, coin)
        return v

    def verifier_place(self, texte, v, coin):
        pas = [b - a for (_, a), (_, b) in zip(v.lignes, v.lignes[1:])]
        mal = []
        if not (v.x0 >= 0 and v.y0 >= 0 and v.x1 <= 1279 and v.y1 <= 719):
            mal.append('hors écran')
        if any(p != 18 for p in pas):
            mal.append('lignes qui ne se suivent pas de 18 px : %s' % pas)
        if abs(v.h - (18 * len(v.lignes) + 8)) > 3:
            mal.append('hauteur %d pour %d lignes (reste d\'une autre page ?)' % (v.h, len(v.lignes)))
        if coin is not None:
            att = (min(coin[0], 1280 - v.l), min(coin[1], 720 - v.h))
            if abs(v.x0 - att[0]) > 2 or abs(v.y0 - att[1]) > 2:
                mal.append('coin (%d, %d) au lieu de %s' % (v.x0, v.y0, att))
        if mal:
            self.ok(texte + ' : place et forme du menu', False, '%s ; %s' % (mal, v))

    def choisir(self, v, texte):
        """Un clic sur la ligne `texte` du menu lu ; le pointeur est ensuite garé."""
        self.clic(*v.point(texte))
        self.b.images(8)
        bx = self.boite()
        if bx:
            self.garer(bx)

    def ferme(self, texte, n=30):
        k = 0
        while self.diff().sum() and k < n:
            self.b.images(2)
            k += 2
        return self.ok(texte + ' : plus de menu à l\'écran', not self.diff().sum(), 'boîte restante %s' % (self.boite(),))

    def lancement(self, texte, v, ligne, chemin, courant=None):
        """Clic sur `ligne` : un seul programme part, le bon, dans le bon dossier ; le menu se ferme."""
        dos, _, f = chemin.rpartition('/')
        att = (marque_de(dos, f[:-4]), courant or dossier_courant_de(dos))
        m = self.marque()
        self.clic(*v.point(ligne))
        self.attendre_lancement(texte, m, att)

    def attendre_lancement(self, texte, m, att):
        k = 0
        while not self.lances(m) and k < 90:
            self.b.images(3)
            k += 3
        self.b.images(20)
        self.ok('%s : %s part, dossier courant %s' % (texte, att[0], att[1]), self.lances(m) == [att], 'lancés : %s | UART %r' % (self.lances(m), self.b.uart()[-200:]))
        self.ferme(texte)

    # ---- parcours complet d'après le modèle ----
    def parcourir(self, texte, x=400, y=100):
        """Ouvre le menu, lit toutes les pages du fond (« Suite... » jusqu'au retour) et toutes celles de chaque dossier, « < NOM » compris. Laisse le menu fermé."""
        self.ouvrir(x, y)
        pages = self.m.pages()
        coin = self.clic_ouv
        for k in range(len(pages)):
            v = self.page('%s, fond page %d/%d' % (texte, k + 1, len(pages)), None, k, coin)
            coin = (v.x0, v.y0)
            for genre, lib, dos in pages[k]:
                if genre != 'dir':
                    continue
                self.choisir(v, lib)
                sous = self.m.pages(dos)
                for j in range(len(sous)):
                    w = self.page('%s, %s page %d/%d' % (texte, dos, j + 1, len(sous)), dos, j, coin)
                    coin = (w.x0, w.y0)
                    if len(sous) > 1:
                        self.choisir(w, SUITE)
                if len(sous) > 1:
                    w = self.page('%s, %s : « Suite... » de la dernière page revient à la première' % (texte, dos), dos, 0, coin)
                    coin = (w.x0, w.y0)
                self.choisir(w, '< ' + dos)
                v = self.retour('%s, « < %s »' % (texte, dos), k, coin)
                coin = (v.x0, v.y0)
            if len(pages) > 1:
                self.choisir(v, SUITE)
        if len(pages) > 1:
            self.page('%s, « Suite... » de la dernière page revient à la première' % texte, None, 0, coin)
        self.echap()
        self.ferme(texte + ', Échap')

    def retour(self, texte, origine, coin):
        """Après « < NOM » : la page 1 du menu du fond, ou celle d'origine ; si c'est la page 1 et qu'on venait d'ailleurs, on y retourne par « Suite... »."""
        permis = self.m.attendu(None, 0) + (self.m.attendu(None, origine) if origine else [])
        v = self.page(texte, None, 0 if not origine else origine, coin, permis)
        if origine and v.textes in self.m.attendu(None, 0):
            self.note('« < NOM » ramène à la première page du menu du fond (et non à celle d\'où l\'on venait)', True)
            for k in range(1, origine + 1):
                self.choisir(v, SUITE)
                v = self.page(texte + ', « Suite... »', None, k)
        return v


def irx(prefixe, n, debut=1):
    return ['%s%02d.IRX' % (prefixe, i) for i in range(debut, debut + n)]


# ======================================================================================================
#  Les scénarios
# ======================================================================================================
def M01_presence(e):
    """Le noyau a-t-il les pages et les sous-menus du rapport 33 ? (17 lignes à la racine et un dossier)"""
    e.carte(irx('R', 16) + [('JEUX', ['PONG.IRX'])])
    e.ouvrir()
    v = e.attendre(e.m.attendu(None, 0))
    e.exiger('le clic droit sur le fond ouvre un menu lisible', v is not None and v.lignes, str(v))
    e.ok('« Quitter Irchystem » puis « Éteindre » en bas de la première page', v.textes[-2:] == [QUITTER, ETEINDRE], str(v))
    a = e.ok('16e ligne « Suite... » (17 lignes à montrer)', len(v.lignes) == 18 and v.textes[15] == SUITE, str(v))
    if a:
        e.choisir(v, SUITE)
        w = e.attendre(e.m.attendu(None, 1))
        b = e.ok('la page suivante montre R16 et « JEUX > »', w is not None and w.textes in e.m.attendu(None, 1), str(w))
    else:
        b = False
    if not (a and b):
        e.ok('ce noyau a les sous-menus par dossier et les pages du rapport 33', False, 'NON : il s\'arrête à %d lignes, sans « Suite... » ni « JEUX > ». '
             'Les scénarios à dossiers ou à plus de 16 lignes échoueront.' % (len(v.lignes) - 2))


def M02_seize_au_plus(e):
    """0, 1, 15 et 16 lignes : comme avant ; ordre de DEMARRE.TXT puis de la carte, sans répétition."""
    cas = [('0 ligne', [], None, 0),
           ('1 ligne', ['SEUL.IRX'], None, 1),
           ('15 lignes', irx('R', 15), None, 15),
           ('16 lignes, DEMARRE.TXT d\'abord', ['A.TXT', 'ZZ.IRX', 'UN.IRX'] + irx('R', 14), ['Premier=UN.IRX', 'ZZ.IRX'], 16),
           ('16 lignes de DEMARRE.TXT, fichiers absents', ['X.TXT'], ['L%02d=ABSENT.IRX' % k for k in range(1, 17)], 16)]
    for nom, arbre, dem, n in cas:
        m = e.carte(arbre, dem)
        e.exiger('%s : le modèle en compte %d' % (nom, n), len(m.racine) == n, str(m.racine))
        e.ouvrir()
        v = e.page(nom, None, 0, e.clic_ouv)
        e.ok('%s : ni « Suite... » ni dossier' % nom, SUITE not in v.textes and not any(t.endswith('>') for t in v.textes), str(v))
        e.echap()
        e.ferme(nom + ', Échap')
    m = e.carte(['B.IRX', 'A.IRX'], ['Choisi=A.IRX'])
    e.ouvrir()
    v = e.page('nom choisi, puis le reste dans l\'ordre de la carte', None, 0, e.clic_ouv)
    e.lancement('ligne « Choisi »', v, 'Choisi', 'A.IRX')
    e.ouvrir()
    v = e.page('menu rouvert', None, 0, e.clic_ouv)
    e.lancement('ligne « B »', v, 'B', 'B.IRX')


def M03_pages_du_fond(e):
    """17, 31, 32, 33 et 47 lignes au menu du fond : pages de 15 + « Suite... », qui boucle."""
    for n in (17, 31, 32, 33, 47):
        m = e.carte(irx('R', n - 1), ['Un=R01.IRX', 'Deux=ABSENT.IRX'])          # 2 lignes de DEMARRE.TXT et n - 2 fichiers de plus
        e.exiger('%d lignes : le modèle en compte %d' % (n, n), len(m.racine) == n, len(m.racine))
        e.parcourir('%d lignes' % n)
    m = e.carte(['F1.IRX'], ['L%02d=ABSENT.IRX' % k for k in range(1, 17)])
    e.exiger('16 lignes de DEMARRE.TXT et un fichier : 17', len(m.racine) == 17)
    e.parcourir('16 de DEMARRE + 1')


def M04_quels_dossiers(e):
    """Dossiers montrés : ceux de la racine avec au moins un .IRX, dans l'ordre de la carte, après les fichiers ; jamais BIN, jamais un dossier dans un dossier."""
    arbre = [('ZOO', ['B.TXT', 'LION.IRX', 'ANE.IRX', ('CAGE', ['SINGE.IRX'])]), 'R1.IRX', ('VIDE', []), ('TEXTES', ['A.TXT', 'B.C']), ('BIN', ['CP.IRX', 'RM.IRX']),
             ('BOITE', [('DEDANS', ['X.IRX'])]), ('BINAIRE', ['B.IRX']), 'R2.IRX', ('ABRI', ['UN.IRX'])]
    m = e.carte(arbre)
    att = ['R1', 'R2', 'ZOO >', 'BINAIRE >', 'ABRI >']
    e.exiger('modèle : ' + ', '.join(att), [x[1] for x in m.racine] == att, [x[1] for x in m.racine])
    e.parcourir('dossiers')
    e.ouvrir()
    v = e.page('menu du fond', None, 0, e.clic_ouv)
    e.choisir(v, 'ZOO >')
    w = e.page('ZOO : ni B.TXT ni le dossier CAGE', 'ZOO', 0, (v.x0, v.y0), [['< ZOO', 'LION', 'ANE']])
    e.ok('pas de « Quitter Irchystem » ni d\'« Éteindre » dans un dossier', QUITTER not in w.textes and ETEINDRE not in w.textes, str(w))
    e.echap()
    m = e.carte([('BIN', ['CP.IRX']), ('VIDE', [])])
    e.ouvrir()
    e.page('BIN et un dossier vide seulement : aucune ligne', None, 0, e.clic_ouv)


def M05_pages_d_un_dossier(e):
    """1, 15, 16, 17, 32 et 33 programmes dans un dossier : pages, « Suite... » qui boucle, « < NOM » sur chacune."""
    for arbre in ([('UN', irx('A', 1)), ('QUINZE', irx('B', 15)), ('SEIZE', irx('C', 16)), ('DSEPT', irx('D', 17))],
                  [('TDEUX', irx('E', 32)), ('TTROIS', irx('F', 33))]):
        e.carte(arbre)
        e.parcourir('dossiers de %s' % ', '.join(str(len(a[1])) for a in arbre))
    # « < NOM » depuis une page 2 d'un dossier, dossier listé en page 2 du fond
    m = e.carte(irx('R', 17) + [('LOIN', irx('G', 20))])
    e.ouvrir()
    v = e.page('fond page 1', None, 0, e.clic_ouv)
    e.choisir(v, SUITE)
    v = e.page('fond page 2', None, 1)
    e.choisir(v, 'LOIN >')
    w = e.page('LOIN page 1', 'LOIN', 0)
    e.choisir(w, SUITE)
    w = e.page('LOIN page 2', 'LOIN', 1)
    e.choisir(w, '< LOIN')
    v = e.retour('« < LOIN » depuis la page 2 du dossier', 1, (w.x0, w.y0))
    e.choisir(v, 'LOIN >')
    e.page('retour dans LOIN : la première page', 'LOIN', 0)


def M06_lancer_de_chaque_page(e):
    """Lancement depuis chaque page : le bon programme (noms répétés d'un dossier à l'autre) et le bon dossier courant."""
    arbre = irx('R', 16) + ['MEME.IRX', ('JEUX', ['MEME.IRX'] + irx('J', 33)), ('OUTILS', ['MEME.IRX', 'SEUL.IRX'])]
    m = e.carte(arbre, ['Chemin=OUTILS/SEUL.IRX', 'Seize=R16.IRX'])
    e.b.images(30)
    cas = [(None, 0, 'Chemin', 'OUTILS/SEUL.IRX'), (None, 0, 'R01', 'R01.IRX'), (None, 1, 'MEME', 'MEME.IRX'),
           ('JEUX', 0, 'MEME', 'JEUX/MEME.IRX'), ('JEUX', 1, 'J15', 'JEUX/J15.IRX'), ('JEUX', 2, 'J33', 'JEUX/J33.IRX'), ('OUTILS', 0, 'MEME', 'OUTILS/MEME.IRX')]
    for dos, k, lib, chemin in cas:
        e.ouvrir()
        nom = '%s page %d, « %s »' % (dos or 'fond', k + 1, lib)
        v = e.page(nom + ' : page 1 à l\'ouverture', None, 0, e.clic_ouv)
        if dos is None:
            for i in range(1, k + 1):
                e.choisir(v, SUITE)
                v = e.page(nom + ' : page %d' % (i + 1), None, i)
        else:
            tous = m.pages()
            i = next(i for i, p in enumerate(tous) if any(x[2] == dos and x[0] == 'dir' for x in p))
            for j in range(1, i + 1):
                e.choisir(v, SUITE)
                v = e.page(nom + ' : fond page %d' % (j + 1), None, j)
            e.choisir(v, dos + ' >')
            v = e.page(nom + ' : %s page 1' % dos, dos, 0)
            for j in range(1, k + 1):
                e.choisir(v, SUITE)
                v = e.page(nom + ' : %s page %d' % (dos, j + 1), dos, j)
        e.lancement(nom, v, lib, chemin, '/' if lib == 'Chemin' else None)     # une ligne de DEMARRE.TXT part de la racine (rapport 33 §1)


def M07_glisser_lacher(e):
    """Appuyer sur le fond, glisser, lâcher : sur un programme il part ; sur « JEUX > » ou « Suite... », la page s'ouvre et reste ouverte, comme un clic."""
    # 14 fichiers, puis JEUX (15e ligne) et trois autres dossiers : la page 1 a « JEUX > » et « Suite... »
    m = e.carte(irx('R', 14) + [('JEUX', irx('J', 17))] + [('D%d' % i, ['X%d.IRX' % i]) for i in range(3)])
    e.ouvrir()
    v1 = e.page('fond page 1', None, 0, e.clic_ouv)
    pts = {t: v1.point(t) for t in v1.textes}                # le menu rouvert au même point a ses lignes aux mêmes places
    e.echap()
    e.ferme('Échap')

    def tirer(ou, arrivee=None):
        """Bouton droit appuyé sur le fond en (400, 100), tiré jusqu'à `arrivee` (ou `ou`), lâché."""
        e.vers(400, 100)
        e.b.images(3)
        e.exclu = np.zeros((720, 1280), dtype=bool)
        e.fond = e.fond_avant()
        mm = e.marque()
        e.b.bouton(2)
        e.vers(*(arrivee or pts[ou]), btn=2)
        e.b.images(3)
        e.b.bouton(0)
        e.b.images(8)
        return mm

    def garer():
        bx = e.boite()
        if bx:
            e.garer(bx)

    mm = tirer('R03')
    e.attendre_lancement('glisser et lâcher sur « R03 »', mm, ('R03', '/'))
    mm = tirer(None, (403, 103))
    garer()
    e.page('lâcher à 3 px de l\'appui : le menu reste ouvert', None, 0, (400, 100))
    e.ok('… sans rien lancer', not e.lances(mm), e.lances(mm))
    e.echap()
    mm = tirer(SUITE)
    garer()
    e.page('glisser-lâcher sur « Suite... » : page 2', None, 1, (400, 100))
    e.b.images(30)
    v = e.page('… et toujours ouverte 30 images plus tard', None, 1, (400, 100))
    e.choisir(v, SUITE)
    e.page('… d\'où un clic sur « Suite... » revient à la première', None, 0, (v.x0, v.y0))
    e.echap()
    mm2 = tirer('JEUX >')
    garer()
    e.page('glisser-lâcher sur « JEUX > » : sa page s\'ouvre', 'JEUX', 0, (400, 100))
    e.b.images(30)
    d = e.page('… et reste ouverte', 'JEUX', 0, (400, 100))
    e.ok('rien n\'a été lancé par ces glissers vers des pages', not e.lances(mm) and not e.lances(mm2), e.lances(mm))
    e.choisir(d, SUITE)
    d = e.page('clic sur « Suite... » après le glisser', 'JEUX', 1, (d.x0, d.y0))
    e.choisir(d, '< JEUX')
    e.retour('puis « < JEUX »', 0, (d.x0, d.y0))


def M08_echap_et_clic_ailleurs(e):
    """Sur chaque page : Échap, un clic gauche ailleurs et un clic droit ailleurs ferment tout ; rien n'est lancé ; on rouvre sur la première page."""
    m = e.carte(irx('R', 17) + [('JEUX', irx('J', 17))])
    chemins = [('fond page 1', []), ('fond page 2', [SUITE]), ('JEUX page 1', [SUITE, 'JEUX >']), ('JEUX page 2', [SUITE, 'JEUX >', SUITE])]
    pages = [(None, 0), (None, 1), ('JEUX', 0), ('JEUX', 1)]
    for facon in ('Échap', 'clic gauche ailleurs', 'clic droit ailleurs'):
        for i, (nom, pas) in enumerate(chemins):
            e.ouvrir()
            v = e.page('%s : ouverture' % facon, None, 0, e.clic_ouv)
            for j, lib in enumerate(pas):
                e.choisir(v, lib)
                v = e.page('%s : vers %s' % (facon, nom), *pages[j + 1])
            mm = e.marque()
            if facon == 'Échap':
                e.echap()
            else:
                e.clic(1000, 600, 1 if 'gauche' in facon else 2)
                e.b.images(8)
            e.ferme('%s sur %s' % (facon, nom))
            e.b.images(20)
            e.ok('%s sur %s : rien n\'est lancé et le menu ne revient pas' % (facon, nom), not e.lances(mm) and not e.diff().sum(), (e.lances(mm), e.boite()))


def M09_bords_de_l_ecran(e):
    """Aux bords et aux coins : chaque page prend le coin du menu qu'elle remplace, décalé s'il le faut pour rester à l'écran."""
    m = e.carte(['R.IRX', ('GROS', irx('G', 20)), ('PETIT', ['P.IRX'])])
    for x, y in ((0, 0), (1279, 0), (0, 719), (1279, 719), (640, 719), (1279, 360), (640, 0), (0, 360)):
        nom = 'clic en (%d, %d)' % (x, y)
        e.ouvrir(x, y)
        v = e.page(nom + ' : fond', None, 0, (x, y))
        c0 = (v.x0, v.y0)
        e.choisir(v, 'GROS >')
        w = e.page(nom + ' : GROS (plus haut), même coin ou remonté', 'GROS', 0, c0)
        c = (w.x0, w.y0)
        e.choisir(w, SUITE)
        w = e.page(nom + ' : GROS page 2 (plus courte), même coin', 'GROS', 1, c)
        c = (w.x0, w.y0)
        e.choisir(w, '< GROS')
        v = e.page(nom + ' : retour au fond, même coin', None, 0, c)
        c = (v.x0, v.y0)
        e.choisir(v, 'PETIT >')
        e.page(nom + ' : PETIT, même coin', 'PETIT', 0, c)
        e.echap()
        e.ferme(nom + ', Échap')


def muter(e, commandes):
    """Change la carte pendant que le noyau tourne : ses écritures sont d'abord reportées dans l'image, puis mtools, puis la carte est rouverte."""
    c = e.b.card
    with open(e.m.img, 'r+b') as fh:
        for lba, d in c.sectors.items():
            fh.seek(lba * 512)
            fh.write(d)
    c.sectors.clear()
    c.image.close()
    for quoi, nom in commandes:
        if quoi == 'plus':
            tmp = e.m.img + '.x'
            d, _, f = nom.rpartition('/')
            with open(tmp, 'wb') as fh:
                fh.write(programme(marque_de(d, f[:-4])) if f.endswith('.IRX') else b'x\n')
            SD._mt('mcopy', '-i', e.m.img, tmp, '::' + nom)
            os.remove(tmp)
        elif quoi == 'moins':
            SD._mt('mdel', '-i', e.m.img, '::' + nom)
        elif quoi == 'dossier':
            SD._mt('mmd', '-i', e.m.img, '::' + nom)
    c.image = open(e.m.img, 'rb')
    e.m.relire()


def M10_carte_relue(e):
    """La carte est relue à chaque page : un fichier ajouté ou enlevé entre deux pages se voit à la page suivante."""
    e.carte(['A.IRX', 'B.IRX', ('JEUX', ['UN.IRX', 'DEUX.IRX'])])
    e.ouvrir()
    v = e.page('avant', None, 0, e.clic_ouv)
    muter(e, [('plus', 'JEUX/TROIS.IRX'), ('moins', 'JEUX/UN.IRX')])
    e.choisir(v, 'JEUX >')
    w = e.page('JEUX après un ajout et un retrait', 'JEUX', 0)
    muter(e, [('plus', 'C.IRX'), ('moins', 'A.IRX'), ('dossier', 'NEUF'), ('plus', 'NEUF/N.IRX')])
    e.choisir(w, '< JEUX')
    v = e.page('menu du fond après : C et « NEUF > » apparus, A parti', None, 0)
    muter(e, [('moins', 'NEUF/N.IRX')])
    e.choisir(v, 'JEUX >')
    w = e.page('JEUX', 'JEUX', 0)
    e.choisir(w, '< JEUX')
    v = e.page('« NEUF > » parti : son dernier .IRX a été enlevé', None, 0)
    e.echap()
    # entre deux pages d'un même menu
    e.carte(irx('R', 20) + [('G', irx('J', 17))])
    e.ouvrir()
    v = e.page('page 1', None, 0, e.clic_ouv)
    muter(e, [('moins', 'R16.IRX'), ('moins', 'R17.IRX'), ('plus', 'G/J18.IRX')])
    e.choisir(v, SUITE)
    v = e.page('page 2 après le retrait de R16 et R17', None, 1)
    e.choisir(v, 'G >')
    w = e.page('G page 1', 'G', 0)
    muter(e, [('moins', 'G/J01.IRX'), ('plus', 'G/K.TXT')])
    e.choisir(w, SUITE)
    e.page('G page 2 après le retrait de J01 : découpée sur la carte relue', 'G', 1)


def retirer(e):
    e.b.card.exchange = lambda b: 0xFF


def remettre(e):
    del e.b.card.exchange


def M11_carte_retiree(e):
    """Carte illisible : les lignes de DEMARRE.TXT seulement (avec « Quitter » et « Éteindre »), même entre deux pages ; remise, tout revient."""
    dem = ['Un=ABSENT.IRX', 'Deux=ABSENT2.IRX']
    seules = [['Un', 'Deux', QUITTER, ETEINDRE]]
    m = e.carte(['A.IRX', ('JEUX', ['J.IRX'])], dem)
    retirer(e)
    e.ouvrir()
    v = e.attendre(seules, 600)
    e.ok('carte retirée avant l\'ouverture : DEMARRE.TXT, « Quitter », « Éteindre »', v is not None and v.textes == seules[0], str(v))
    e.echap()
    e.b.images(20)
    e.ferme('Échap, carte retirée')
    remettre(e)
    e.ouvrir()
    v = e.attendre(m.attendu(None, 0), 300)
    e.exiger('carte remise : tout le menu revient', v is not None and v.textes == m.attendu(None, 0)[0], str(v))
    # retirée entre deux pages : clic sur un dossier
    retirer(e)
    mm = e.marque()
    e.clic(*v.point('JEUX >'))
    e.b.images(600)
    bx = e.boite()
    if bx:
        e.garer(bx)
    w = e.lire()
    e.ok('carte retirée puis « JEUX > » : aucune ligne de fichier (ni J ni A)', w is None or not ({'J', 'A'} & set(w.textes)), str(w))
    e.note('carte retirée puis clic sur un dossier : %s' % ('menu fermé' if w is None else w.textes))
    e.ok('rien n\'est lancé', not e.lances(mm), e.lances(mm))
    e.echap()
    e.b.images(20)
    e.ferme('Échap')
    remettre(e)
    e.ouvrir()
    v = e.attendre(m.attendu(None, 0), 300)
    e.ok('remise : le noyau répond toujours et remontre tout', v is not None and v.textes == m.attendu(None, 0)[0], str(v))
    e.echap()
    # entre deux pages du fond
    m = e.carte(irx('R', 20), dem)
    e.ouvrir()
    v = e.page('page 1', None, 0, e.clic_ouv)
    retirer(e)
    e.clic(*v.point(SUITE))
    e.b.images(600)
    bx = e.boite()
    if bx:
        e.garer(bx)
    w = e.lire()
    e.ok('carte retirée puis « Suite... » : DEMARRE.TXT seulement, ou menu fermé', w is None or w.textes == seules[0], str(w))
    remettre(e)


def M12_animation(e):
    """Une autre fenêtre s'anime pendant que le menu et ses pages sont ouverts ; le menu reste entier, même par-dessus elle."""
    P.compiler('ANIM')
    img = os.path.join(BA.BUILD, e.nom + '.img')
    ent = [('f', 'IRCHYS.IMX', open(NOYAU, 'rb').read()), ('f', 'DEMARRE.TXT', b'ANIM.IRX\r\n'), ('f', 'ANIM.IRX', open(os.path.join(P.GEN, 'ANIM.IRX'), 'rb').read())]
    os.makedirs(BA.BUILD, exist_ok=True)
    SD.creer(img, ent + entrees([('JEUX', irx('J', 3))]))
    m = e.carte(None, ['ANIM.IRX'], img=img)
    sp = P.PROGS['ANIM']
    cadre = (40, 40) + E.taille_cadre(sp['l'], sp['h'])
    zone = (slice(cadre[1], cadre[1] + cadre[3]), slice(cadre[0], cadre[0] + cadre[2]))

    def numero():
        n = [int(x[2]) for x in e.b.messages() if x[0] == 'ANIM' and x[1] == 'I']
        return n[-1] if n else 0

    def avance(nom):
        n0, a = numero(), e.b.ecran565()[zone]
        e.b.images(31)
        n1, b = numero(), e.b.ecran565()[zone]
        e.ok('%s : la fenêtre ANIM continue (images %d -> %d) et change à l\'écran' % (nom, n0, n1), n1 - n0 >= 15 and (a != b).any(), int((a != b).sum()))

    def exclure():
        e.exclu = np.zeros((720, 1280), dtype=bool)
        e.exclu[zone] = True

    e.vers(700, 100)
    e.b.images(3)
    exclure()
    e.fond = e.fond_avant()
    e.b.clic(2, 2)
    e.b.images(8)
    e.garer(e.boite())
    exclure()
    v = e.page('menu à côté de la fenêtre', None, 0, (700, 100))
    avance('menu du fond ouvert')
    e.choisir(v, 'JEUX >')
    w = e.page('page JEUX', 'JEUX', 0, (v.x0, v.y0))
    avance('page d\'un dossier ouverte')
    e.page('la page est intacte après l\'animation', 'JEUX', 0, (v.x0, v.y0))
    e.echap()
    # par-dessus la fenêtre : le menu ouvert juste à gauche d'elle la recouvre
    e.vers(20, 60)
    e.b.images(3)
    e.b.clic(2, 2)
    e.b.images(8)
    e.vers(900, 600)
    for dos, lib in ((None, 'JEUX >'), ('JEUX', '< JEUX')):
        boite = (20, 60, 20 + (v if dos is None else w).l - 1, 60 + 18 * len(m.attendu(dos, 0)[0]) + 8 - 1)
        for k in range(6):
            e.b.images(3)
            u = e.lire(boite)
            if u.textes not in m.attendu(dos, 0):
                break
        e.ok('menu %s par-dessus la fenêtre animée : entier, 6 fois de suite' % (dos or 'du fond'), u.textes in m.attendu(dos, 0), str(u))
        e.clic(*u.point(lib))
        e.b.images(8)
        e.vers(900, 600)


def arbre_des_bancs():
    """Une carte rangée comme le §2 : ce qu'os/faire.sh met sur la carte."""
    return ['BUREAUX.IRX', 'CALC.IRX', 'EDIT.IRX', 'HORLOGE.IRX', 'LUNE.IRX', 'MEDIAS.IRX', 'TERMINAL.IRX', 'VAGUE.IRX', 'VIDEO.IRX',
            ('BIN', ['B%02d.IRX' % i for i in range(21)]), ('ESSAIS', ['CARRE.IRX', 'COMPTEUR.IRX', 'ECHO.IRX', 'FIL.IRX', 'GRAND.IRX']),
            ('JEUX', ['BRIQUES.IRX', 'SERPENT.IRX', 'MINES.IRX'])]


def chrono(e, texte, geste, permis, limite=0.3):
    """Le temps entre le geste et la page attendue à l'écran, à une image près."""
    t0 = e.b.cpu.cycles
    geste()
    v = None
    for _ in range(60):
        v = e.lire()
        if v is not None and v.textes in permis:
            break
        e.b.images(1)
    t = (e.b.cpu.cycles - t0) / 25.2e6
    bon = v is not None and v.textes in permis
    if bon:
        e.ok('%s : ouverte en %.3f s (moins de %.1f s)' % (texte, t, limite), t < limite, t)
    else:
        e.ok('%s : la page attendue paraît' % texte, False, 'attendu %s ; lu après %.2f s : %s' % (permis[0], t, v))
    if not bon:
        raise Abandon(texte)
    return v, t


def chrono_ouvrir(e, texte, x=400, y=100):
    e.vers(x, y)
    e.b.images(3)
    e.exclu = np.zeros((720, 1280), dtype=bool)
    e.fond = e.fond_avant()

    def geste():
        e.b.souris(0, 0, 2)
        e.b.images(1)
        e.b.souris(0, 0, 0)
        e.b.images(1)
        e.vers(900, 600)
    return chrono(e, texte, geste, e.m.attendu(None, 0))


def chrono_choisir(e, texte, v, lib, permis):
    e.vers(*v.point(lib))
    e.b.images(2)

    def geste():
        e.b.souris(0, 0, 1)
        e.b.images(1)
        e.b.souris(0, 0, 0)
        e.b.images(1)
        e.vers(900, 600)
    return chrono(e, texte, geste, permis)


def M13_temps(e):
    """Ouvrir une page prend moins de 0,3 s : sur une carte rangée comme au §2, puis avec 40 fichiers et 10 dossiers."""
    for nom, arbre in (('carte du §2', arbre_des_bancs()), ('40 fichiers et 10 dossiers', irx('R', 40) + [('D%d' % i, irx('X', 18 if i == 9 else 3)) for i in range(10)])):
        m = e.carte(arbre)
        v, _ = chrono_ouvrir(e, nom + ', menu du fond')
        dossiers = [x for x in m.racine if x[0] == 'dir']
        for k in range(1, len(m.pages())):
            v, _ = chrono_choisir(e, '%s, fond page %d' % (nom, k + 1), v, SUITE, m.attendu(None, k))
        dos = dossiers[-1][2]                              # le dernier : il est sur la dernière page
        w, _ = chrono_choisir(e, '%s, dossier %s' % (nom, dos), v, dos + ' >', m.attendu(dos, 0))
        if len(m.pages(dos)) > 1:
            w, _ = chrono_choisir(e, '%s, %s page 2' % (nom, dos), w, SUITE, m.attendu(dos, 1))
        chrono_choisir(e, '%s, « < %s »' % (nom, dos), w, '< ' + dos, m.attendu(None, 0) + m.attendu(None, len(m.pages()) - 1))
        e.ok(nom + ' : %d dossiers au menu' % len(dossiers), dossiers, m.racine)


def M14_deux_cents_fichiers(e):
    """Un dossier de 200 fichiers sans .IRX ne ralentit pas les suivants (mesure) ; un dossier de 200 .IRX se parcourt en 14 pages."""
    gros = ['F%03d.TXT' % i for i in range(200)]
    apres = [('D%d' % i, ['P%d.IRX' % i]) for i in range(5)]
    temps = {}
    for nom, arbre in (('sans', apres), ('avec', [('DOCS', gros)] + apres)):
        m = e.carte(arbre)
        e.exiger('%s le dossier de 200 fichiers : il n\'est pas au menu' % nom, [x[1] for x in m.racine] == ['D%d >' % i for i in range(5)])
        v, temps[nom] = chrono_ouvrir(e, '%s les 200 fichiers, menu du fond' % nom)
        chrono_choisir(e, '%s les 200 fichiers, dernier dossier' % nom, v, 'D4 >', m.attendu('D4', 0))
    e.note('MESURE : menu du fond %.3f s sans le dossier de 200 fichiers, %.3f s avec' % (temps['sans'], temps['avec']))
    e.ok('le dossier de 200 fichiers coûte moins de 0,1 s aux suivants', temps['avec'] - temps['sans'] < 0.1, temps)
    m = e.carte([('MASSE', irx('M', 99) + ['N%03d.IRX' % i for i in range(101)])])
    e.exiger('200 programmes : 14 pages', len(m.pages('MASSE')) == 14, len(m.pages('MASSE')))
    e.ouvrir()
    v = e.page('fond', None, 0, e.clic_ouv)
    v, _ = chrono_choisir(e, 'MASSE page 1', v, 'MASSE >', m.attendu('MASSE', 0))
    for k in range(1, 14):
        v, _ = chrono_choisir(e, 'MASSE page %d' % (k + 1), v, SUITE, m.attendu('MASSE', k))
    e.lancement('dernier programme de la 14e page', v, 'N100', 'MASSE/N100.IRX')


def M18_clic_pendant_la_lecture(e):
    """Un clic fini, et un pointeur déjà loin, avant que la carte ait été lue (cinq dossiers de 200 fichiers) : le menu s'ouvre et reste ouvert."""
    e.carte([('G%d' % i, ['F%03d.TXT' % k for k in range(200)]) for i in range(5)] + [('JEUX', ['J.IRX'])])
    e.exclu = np.zeros((720, 1280), dtype=bool)
    for n in (1, 2, 3):                                # images entre l'appui et le lâcher ; la lecture en prend quatre ou cinq
        e.vers(400, 100)
        e.b.images(3)
        e.fond = e.fond_avant()
        e.b.souris(0, 0, 2)
        e.b.images(n)
        e.b.souris(0, 0, 0)
        for _ in range(4):                             # quatre rapports dans la même image
            e.b.souris(120, 100, 0)
        e.p = (880, 500)
        e.b.images(30)
        e.page('lâché %d image(s) après l\'appui, pointeur parti aussitôt' % n, None, 0, (400, 100))
        e.echap()


def M15_quitter_eteindre(e):
    """« Quitter Irchystem » et « Éteindre » agissent encore après être passé par un dossier et des pages."""
    for lib in (QUITTER, ETEINDRE):
        e.carte(irx('R', 17) + [('JEUX', ['J.IRX'])])
        e.ouvrir()
        v = e.page('fond', None, 0, e.clic_ouv)
        e.choisir(v, SUITE)
        v = e.page('page 2', None, 1)
        e.choisir(v, 'JEUX >')
        v = e.page('JEUX', 'JEUX', 0)
        e.choisir(v, '< JEUX')
        v = e.retour('retour', 1, (v.x0, v.y0))
        if lib not in v.textes:
            e.choisir(v, SUITE)
            v = e.page('première page', None, 0)
        e.clic(*v.point(lib))
        if lib == QUITTER:
            k = 0
            while e.b.etat_affichage()['disp'] & 3 and k < 300:
                e.b.images(5)
                k += 5
            e.ok('« Quitter Irchystem » : retour au moniteur', e.b.etat_affichage()['disp'] & 3 == 0, e.b.uart()[-200:])
        else:
            e.b.images(150)
            img = e.b.ecran565()
            r = E.trouver_texte(img[300:420, 400:880], 'Irchystem est arr\xeat\xe9.')
            e.ok('« Éteindre » : écran d\'arrêt', r, 'texte introuvable')


def carte_au_hasard(rng):
    """(arbre, demarre) : fichiers et dossiers mêlés, avec des pièges."""
    noms = set()

    def nom(base):
        while True:
            n = base + ''.join(rng.choice('ABCDEFGHJKLMNPRSTUVWXYZ0123456789_-') for _ in range(rng.randint(1, 8 - len(base))))
            if n not in noms:
                noms.add(n)
                return n

    def fichiers(n, autres):
        r = [nom('P') + '.IRX' for _ in range(n)] + [nom('T') + rng.choice(['.TXT', '.C', '.BK2', '.IMX', '']) for _ in range(autres)]
        rng.shuffle(r)
        return r
    total = rng.choice([rng.randint(2, 15), rng.randint(16, 18), rng.randint(19, 50)])
    ndos = rng.randint(0, 4)
    arbre = fichiers(max(total - ndos, 0), rng.randint(0, 4))
    racine_irx = [x for x in arbre if x.endswith('.IRX')]
    chemins = []
    for _ in range(ndos):
        d = nom('D')
        n = rng.choice([1, 2, rng.randint(3, 14), 15, 16, 17, rng.randint(18, 34)])
        sous = fichiers(n, rng.randint(0, 3))
        if rng.random() < 0.4:
            sous.insert(rng.randrange(len(sous) + 1), (nom('S'), fichiers(2, 0)))
        chemins += [d + '/' + x for x in sous if isinstance(x, str) and x.endswith('.IRX')]
        arbre.insert(rng.randrange(len(arbre) + 1), (d, sous))
    for piege in ([('BIN', fichiers(3, 0))], [(nom('V'), [])], [(nom('V'), fichiers(0, 3))], [(nom('V'), [(nom('S'), fichiers(1, 0))])]):
        if rng.random() < 0.5:
            arbre.insert(rng.randrange(len(arbre) + 1), piege[0])
    demarre = []
    for k, x in enumerate(rng.sample(racine_irx, min(len(racine_irx), rng.randint(0, 3)))):
        demarre.append('L%d=%s' % (k, x))
    # un chemin dont le nom de fichier n'existe pas à la racine (aucune ambiguïté sur la répétition)
    for k, x in enumerate(rng.sample(chemins, min(len(chemins), rng.randint(0, 2)))):
        demarre.insert(rng.randrange(len(demarre) + 1), 'C%d=%s' % (k, x))
    return arbre, demarre or None


def M16_hasard(e):
    """Cartes au hasard : toutes les pages du menu contre le modèle, puis un lancement au hasard."""
    g = GRAINE if GRAINE is not None else 3329
    print('   graine %d' % g)
    rng = random.Random(g)
    for i in range(8):
        if i and time.time() - e.t0 > 35:
            break
        arbre, dem = carte_au_hasard(rng)
        m = e.carte(arbre, dem)
        nom = 'carte %d (%d lignes, %d dossiers)' % (i + 1, len(m.racine), len(m.dossiers))
        e.parcourir(nom, rng.randrange(1280), rng.randrange(720))
        choix = [(None, k, x) for k, p in enumerate(m.pages()) for x in p if x[0] == 'prog']
        choix += [(d, k, x) for d in m.dossiers for k, p in enumerate(m.pages(d)) for x in p if x[0] == 'prog']
        choix = [c for c in choix if c[2][2] and not (dem and c[2][2].startswith('ABSENT'))]
        if not choix:
            continue
        dos, k, (_, lib, chemin) = rng.choice(choix)
        e.ouvrir()
        v = e.page(nom + ' : ouverture', None, 0, e.clic_ouv)
        kf = k if dos is None else next(j for j, p in enumerate(m.pages()) if any(x[0] == 'dir' and x[2] == dos for x in p))
        for j in range(1, kf + 1):
            e.choisir(v, SUITE)
            v = e.page(nom + ' : page', None, j)
        if dos:
            e.choisir(v, dos + ' >')
            v = e.page(nom + ' : ' + dos, dos, 0)
            for j in range(1, k + 1):
                e.choisir(v, SUITE)
                v = e.page(nom + ' : ' + dos, dos, j)
        e.lancement(nom + ', « %s »' % lib, v, lib, chemin)


def M17_rangement(e):
    """§2 : l'image fabriquée par os/faire.sh range les essais dans /ESSAIS et les jeux dans /JEUX ; build/os ne change pas."""
    d = os.path.dirname(NOYAU)
    img = os.path.join(d, 'irchys.img')
    e.exiger('image %s présente' % img, os.path.exists(img))
    liste = SD.mdir(img)
    rac = [n for n, dd, _ in liste if not dd]
    dos = [n for n, dd, _ in liste if dd]
    for nom, attendus in (('ESSAIS', ['CARRE', 'COMPTEUR', 'ECHO', 'FIL', 'GRAND']), ('JEUX', ['BRIQUES', 'MINES', 'SERPENT'])):
        f = sorted(n for n, dd, _ in SD.mdir(img, nom) if n.endswith('.IRX')) if nom in dos else []
        e.ok('/%s contient %s' % (nom, ', '.join(attendus)), f == [a + '.IRX' for a in attendus], f)
        e.ok('… et ils ne sont plus à la racine', not [a for a in attendus if a + '.IRX' in rac], rac)
    e.ok('LUNE.IRX et CALC.IRX restent à la racine', 'LUNE.IRX' in rac and 'CALC.IRX' in rac, rac)
    manque = [a for a in ('CARRE', 'COMPTEUR', 'ECHO', 'FIL', 'GRAND', 'BRIQUES', 'MINES', 'SERPENT', 'LUNE', 'CALC') if not os.path.exists(os.path.join(d, a + '.IRX'))]
    e.ok('les fichiers fabriqués restent dans build/os/', not manque, manque)


SCENARIOS = [M01_presence, M02_seize_au_plus, M03_pages_du_fond, M04_quels_dossiers, M05_pages_d_un_dossier, M06_lancer_de_chaque_page, M07_glisser_lacher,
             M08_echap_et_clic_ailleurs, M09_bords_de_l_ecran, M10_carte_relue, M11_carte_retiree, M12_animation, M13_temps, M14_deux_cents_fichiers,
             M15_quitter_eteindre, M16_hasard, M17_rangement, M18_clic_pendant_la_lecture]
NOMS = [f.__name__ for f in SCENARIOS]


def main():
    global NOYAU, GRAINE
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', required=False, help='IRCHYS.IMX (sortie de os/faire.sh)')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--graine', type=int, default=None, help='autre graine pour les cartes au hasard (M16)')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join(NOMS))
        return 0
    if not a.noyau or not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX (os/faire.sh le fabrique)')
        return 2
    if not BA.CA.principal_verifie():
        return 2
    NOYAU, GRAINE = os.path.abspath(a.noyau), a.graine
    tot_ok, tot, echecs = 0, 0, []
    for f in [f for f in SCENARIOS if not a.noms or any(f.__name__.startswith(x) for x in a.noms)]:
        n = f.__name__
        print('== %s : %s' % (n, (f.__doc__ or '').strip().split('\n')[0]), flush=True)
        e = Essai(n)
        try:
            f(e)
        except Abandon:
            print('   (scénario abandonné)')
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            e.ok('exception', False, ex)
        e.fin()
        tot += len(e.res)
        tot_ok += sum(1 for r in e.res if r[0])
        echecs += [(n, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
    print('\n== bilan : %d / %d vérifications OK ; %d échecs' % (tot_ok, tot, len(echecs)))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs and tot else 1


if __name__ == '__main__':
    sys.exit(main())
