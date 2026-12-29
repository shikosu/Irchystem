#!/usr/bin/env python3
"""bancs_imv3.py : les bancs d'IMV3, la vidéo en 640 x 360 (rapports/39_imv3.md §1 à §7 ; fenêtre : rapport 26 §4), écrits d'après le CONTRAT seul :
ni apps/video.c, ni apps/medias.c, ni outils/lireimv3.py, ni outils/mkimv3.py, ni os/*.c n'ont été lus. Les deux outils sont LANCÉS (mkimv3.py en
ligne de commande ; lireimv3.lire(), dont seule l'aide est consultée, comme second avis). Les images attendues viennent d'imv3_ref.py.

    python3 bancs_imv3.py [--apps DIR] [--noyau IRCHYS.IMX] [--medias DIR] [--sortie DIR] [--videos DIR] [--graine N] [--faute NOM] [--liste] [W01 W4 ...]

--videos : des vidéos .mp4 en plus, converties par W20 à W30 (défaut : IMV3_VIDEOS ; absentes, ces scénarios le disent et ne vérifient rien)
--graine : la graine des 200 fichiers faux (W40 à W49), affichée
--faute  : fausse exprès les ATTENTES, pour prouver que le banc voit les écarts : pixel, son, vecteur, degrade, titre, dernier, memoire, vitesse, budget
Un nom donné en argument garde les scénarios dont le nom commence par lui, ou qui le contiennent. Code 1 si un « ECHEC »."""
import argparse
import glob
import os
import random
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True

ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(IRCH, 'outils'))

import numpy as np                       # noqa: E402
import bancs_video as BV                 # noqa: E402  (le pilotage de VIDEO.IRX : carte, Terminal, écran, son, titres)
import films as FI                       # noqa: E402
import films1 as F1                      # noqa: E402
import imv3_ref as R                     # noqa: E402

S8, S9, T, BA = BV.S8, BV.S9, BV.T, BV.BA
VL, VH, ECH, SEC = BV.VL, BV.VH, BV.ECH, BV.SEC
ESPACE, ECHAP, ENTREE = BV.ESPACE, BV.ECHAP, BV.ENTREE
zone, localiser, diff_octets = BV.zone, BV.localiser, BV.diff_octets
SORTIE = os.path.join(IRCH, 'build', 'imv3')
VIDEOS = os.environ.get('IMV3_VIDEOS', '')
GRAINE = 20261229
FAUTE = None


# ------------------------------------------------------------------------------------------------ films, résultats
class Film3(FI.Film):
    """Un film IMV3 et ce que le §7 en attend (lu par imv3_ref)."""

    def __init__(self, nom, octets, lu=None):
        lu = lu or R.lire(octets)
        refs, mots = list(lu.images), list(lu.sons)
        if FAUTE == 'pixel' and len(refs) > 5:
            for k in range(5, len(refs)):
                refs[k] = refs[k].copy()
                refs[k][200, 300] ^= 1
        if FAUTE == 'son' and mots:
            k = next((i for i, m in enumerate(mots) if len(m) and i >= len(mots) // 2), None)
            if k is not None:
                mots[k] = mots[k].copy()
                mots[k][0] ^= 0x0100
        super().__init__(nom, lu.fps or 30, octets, refs, mots)
        self.lu = lu


class Res:
    """Les résultats d'un scénario sans émulateur."""
    dernier = None

    def __init__(self):
        self.res = []
        Res.dernier = self

    def ok(self, texte, cond, detail=''):
        self.res.append((bool(cond), texte, '' if cond else detail))
        print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else ' -> %s' % (detail,)), flush=True)
        return bool(cond)

    def egal(self, texte, vu, attendu):
        return self.ok(texte, vu == attendu, 'attendu %r, vu %r' % (attendu, vu))

    def note(self, t):
        print('   NOTE  %s' % t, flush=True)


class E3(BV.EV):
    """L'essai de bancs_video, avec toutes les banques de code (.BK2, .BK3, .BK4) à la racine."""

    def __init__(self, nom, noyau, films=(), fichiers=(), cc=False):
        apps = T.CFG['apps']
        bk = [('f', n, BV.octets(os.path.join(apps, n))) for n in sorted(os.listdir(apps))
              if n.endswith(('.BK2', '.BK3', '.BK4')) and n != 'TERMINAL.BK2']
        super().__init__(nom, noyau, films, bk + list(fichiers), cc)
        self.police = Police3()

    def mem4(self):
        m = self.mem()[:4]
        return m

    def rendue(self, quoi, m0):
        m1 = self.mem4()
        att = list(m0)
        if FAUTE == 'memoire' and att:
            att[-1] += 1
        return self.egal('%s : places, fenêtres et mémoire graphique rendues (« mem »)' % quoi, m1, att)

    def titre_attendu(self, quoi, attendu, sous_terminal=False):
        if FAUTE == 'titre':
            attendu = attendu.replace(' (', ' [') if ' (' in attendu else attendu + '?'
        return self.titre_est(quoi, attendu, sous_terminal)

    def taper_vite(self, texte):
        for c in texte:
            h, maj = BA.hid_caractere(c)
            self.banc.touche(h, (0xE1,) if maj else (), duree=1)

    def brider(self, ko_s):
        """La microSD donne au plus ko_s Ko/s (le jeton de chaque secteur d'une lecture multiple se fait attendre)."""
        card, cpu = self.banc.card, self.banc.cpu
        origine, par_secteur, etat = card.exchange, 512 * SEC // (ko_s * 1000), [0, 0]

        def echange(b):
            if b == 0xFF and card.cs and card.stream is not None and not card.out and not card.cmdbuf:
                if cpu.cycles < etat[0]:
                    return 0xFF
                etat[0] = max(etat[0], cpu.cycles - par_secteur // 4) + par_secteur
                etat[1] += 1
            return origine(b)
        card.exchange = echange
        self.secteurs_brides = etat


class Police3(BV.Police):
    """La police de bancs_video avec les lettres accentuées des titres."""
    CARS = list(range(32, 127)) + [0xE9, 0xE8, 0xEA, 0xE0, 0xE7]

    def lire(self, a, vx, vy, l=VL, xmax=None):
        large = (l + 11) & ~1
        cx, cy = vx - 5, vy - 22
        if cy < 0 or cx + 23 < 0 or cx + large - 13 > a.shape[1]:
            return None
        fin = cx + large - 13 if xmax is None else min(cx + large - 13, xmax)
        bande = a[cy + 3:cy + 19, cx + 23:fin] == 0
        for gras in (True, False):
            g = {c: self.glyphe(c, gras) for c in self.CARS}
            for n in range(1, 41):
                x0 = (large - 8 * n) // 2 - 23
                if x0 < 0 or x0 + 8 * n + 1 > bande.shape[1]:
                    continue
                s, reste = '', np.zeros(16, bool)
                for i in range(n):
                    vu = bande[:, x0 + 8 * i:x0 + 8 * i + 8]
                    c = next((c for c, m in g.items() if np.array_equal(vu[:, 0], m[:, 0] | reste) and np.array_equal(vu[:, 1:], m[:, 1:8])), None)
                    if c is None:
                        break
                    s, reste = s + chr(c), g[c][:, 8]
                else:
                    tout = np.zeros_like(bande)
                    tout[:, x0:x0 + 8 * n + 1] = self.masque(s, gras)
                    if np.array_equal(tout, bande) and s.strip() == s:
                        return s
        return None


class Images3(BV.Images):
    """Quelle image du film est montrée : un pixel du film = un pixel de la fenêtre."""
    comment = 'à l\'échelle 1'

    def __init__(self, f):
        self.f = f
        self.ids = BV._contenus(f.refs)
        self.table = {}
        for k, r in enumerate(f.refs):
            self.table.setdefault(r.tobytes(), []).append(k)
        self.pile = np.stack(f.refs) if f.refs else np.zeros((0, VH, VL), np.uint16)

    def candidats(self, z, m):
        if m.all():
            return self.table.get(z.tobytes(), [])
        idx = np.flatnonzero(m)
        if len(idx) < 64:
            return []
        s = idx[::max(1, len(idx) // 500)]
        ys, xs, v = s // VL, s % VL, z.ravel()[s]
        c = np.flatnonzero((self.pile[:, ys, xs] == v).all(1))
        out, vus = [], {}
        for k in c.tolist():
            i = self.ids[k]
            if i not in vus:
                vus[i] = np.array_equal(self.pile[k][m], z[m])
            if vus[i]:
                out.append(k)
        return out

    def ecart(self, z, m):
        d = [(int((r[m] != z[m]).sum()), k) for k, r in enumerate(self.f.refs)]
        if not d:
            return 'le film n\'a aucune image juste'
        n, k = min(d)
        yx = np.argwhere((self.f.refs[k] != z) & m)
        ou = ' ; premier en x=%d y=%d : attendu %04X, vu %04X' % (yx[0][1], yx[0][0], self.f.refs[k][tuple(yx[0])], z[tuple(yx[0])]) if len(yx) else ''
        return 'image la plus proche : %d, %d pixels différents sur %d%s' % (k, n, int(m.sum()), ou)


def accord(e, quoi, f):
    """lireimv3.py (second avis) donne les mêmes images et le même son qu'imv3_ref."""
    import lireimv3 as L
    chemin = f.ecrire(os.path.join(SORTIE, 'films'))
    lu = f.lu
    n, diff, err = 0, [], None
    g = L.lire(chemin)
    try:
        next(g)
        for img, son, _ in g:
            if n >= len(lu.images) or not np.array_equal(img, lu.images[n]) or not np.array_equal(np.asarray(son), lu.sons[n]):
                diff.append(n)
            n += 1
    except L.Faux as ex:
        err = str(ex)
    ok = not diff and n == len(lu.images) and (err is None) == (lu.erreur is None)
    return e.ok('%s : lireimv3.py et le décodeur du banc d\'accord (%d images)' % (quoi, len(lu.images)), ok,
                'banc %d images, erreur %r ; lireimv3 %d images, erreur %r ; images différentes %s ; fichier %s' % (len(lu.images), lu.erreur, n, err, diff[:5], chemin))


def budget(e, quoi, f):
    """§7.2 et §7.5 : ce que doit tenir un film du convertisseur."""
    lu = f.lu
    e.ok('%s : le fichier est juste et sans rien que le §7 laisse dans le flou' % quoi, lu.erreur is None and not lu.flou, 'erreur %r, %s' % (lu.erreur, lu.flou))
    mm = max(lu.longueurs or [0])
    lim = 2000 if FAUTE == 'budget' else 5500
    e.ok('%s : son + image + 2 <= %d mots par image' % (quoi, lim), mm <= lim, 'au plus %d' % mm)
    c = max(map(R.cout, lu.comptes), default=0)
    e.ok('%s : coût (borne basse du §8.1) <= 520 000 cycles' % quoi, c <= 520000, 'au plus %d' % c)
    w = np.frombuffer(f.octets[:len(f.octets) & ~1], '>u2')
    fin = 256 + sum(lu.longueurs)
    e.ok('%s : après le dernier enregistrement, des zéros jusqu\'à la fin du secteur' % quoi,
         len(f.octets) == -(-2 * fin // 512) * 512 and not w[fin:].any(), 'longueur %d, attendu %d' % (len(f.octets), -(-2 * fin // 512) * 512))


# ------------------------------------------------------------------------------------------------ la lecture à l'écran
def toutes(e, quoi, images, rec, manquees=0.0):
    """Chaque image différente du film a été vue (au plus une fraction `manquees` ne l'est pas)."""
    vus = {images.ids[r[0]] for r in rec if r[0] >= 0}
    tout = set(images.ids)
    if FAUTE == 'vitesse':
        manquees, tout = -0.01, tout
    rate = [k for k, i in enumerate(images.ids) if i not in vus]
    limite = int(manquees * len(tout))
    e.note('%s : %d images différentes sur %d jamais vues%s' % (quoi, len(tout - vus), len(tout), ' : %s' % rate[:8] if rate else ''))
    return e.ok('%s : %s' % (quoi, 'chaque image est montrée' if not manquees > 0 else 'au plus %d %% d\'images manquées' % round(100 * manquees)),
                len(tout - vus) <= limite and FAUTE != 'vitesse', '%d manquées (%s...), admis %d' % (len(tout - vus), rate[:8], limite))


def jouer(e, f, manquees=0.0, trous=64, titre=True, cmd=None):
    """Lance le film, le suit jusqu'au bout ; images au pixel près, son au mot près, titres."""
    images = Images3(f)
    e.taper_cmd(cmd or 'video %s &' % f.nom.lower())
    e.ouvrir_video(quoi=f.nom)
    rec = e.suivre(images, 12)
    if titre and f.n > 1:
        e.titre_attendu('%s pendant la lecture' % f.nom, f.nom)
    e.suivre_fin(images, rec=rec)
    e.verifier_images(f.nom, images, rec, part=0, retard=f.son and f.n > 40)
    toutes(e, f.nom, images, rec, manquees)
    if f.son:
        e.verifier_son(f.nom, f.echantillons, trous_max=trous)
    else:
        e.ok('%s : pas un échantillon de son' % f.nom, e.son.lire() == 0, '%d échantillons' % e.son.lire())
    if titre:
        e.titre_attendu('%s à la fin' % f.nom, '%s (fini)' % f.nom)
    z, m = zone(e.montre(), e.vx, e.vy)
    e.ok('%s : la dernière image reste, juste' % f.nom, images.numero(z, m, f.n - 1) >= 0 and images.ids[images.numero(z, m, f.n - 1)] == images.ids[-1],
         images.ecart(z, m))
    return rec


def fermer(e):
    e.banc.touche(ECHAP)
    e.attendre(20)


def scenario_films(nom, noyau, films, manquees=0.0, trous=64):
    e = E3(nom, noyau, films)
    e.demarrer_v()
    for f in films:
        accord(e, f.nom, f)
    m0 = e.mem4()
    for f in films:
        jouer(e, f, manquees=manquees, trous=trous)
        fermer(e)
    e.rendue(nom, m0)
    return e


# ------------------------------------------------------------------------------------------------ les films écrits à la main (§7)
def alea(g):
    return random.Random(g)


def marque(im, k):
    """Le numéro de l'image en binaire : 12 blocs unis, rangée 20, colonnes 34 à 45."""
    for i in range(12):
        im.uni(20, 34 + i, 0xFFFF if k >> i & 1 else 0x0841)


def fond(r):
    """Toute l'image en blocs 4 x 2 couleurs unies et unis : des couleurs partout, pour que les copies et les décalages se voient."""
    im = R.Image()
    for y in range(45):
        if y == 20:
            for x in range(80):
                if not 34 <= x < 46:
                    im.uni(y, x, r.getrandbits(16))
            continue
        x = 0
        while x < 80:
            n = min(80 - x, r.randint(1, 3))
            im.uni(y, x, r.getrandbits(16), n)
            x += n
    marque(im, 0)
    return im


def grain(r, im, cases):
    """Des blocs bruts (du détail) en `cases` (rangée, colonne)."""
    for y, x in cases:
        im.brut(y, x, [r.getrandbits(16) for _ in range(64)])


def film_main(nom, liste, **kw):
    f = Film3(nom, R.fabriquer(liste, **kw))
    assert f.lu.erreur is None or FAUTE, (nom, f.lu.erreur)
    assert not f.lu.flou, (nom, f.lu.flou)
    return f


COINS = [(0, 0, 0, 0), (0xFFFF,) * 4, (0, 0xFFFF, 0xFFFF, 0), (0xFFFF, 0, 0, 0xFFFF), (0xF800, 0x07E0, 0x001F, 0xFFFF),
         (0x001F, 0xF800, 0x07E0, 0), (0x0000, 0x0001, 0x0020, 0x0800), (0x8410, 0x7BEF, 0x39E7, 0xC618), (0xFFFF, 0xFFFF, 0, 0), (0, 0xFFFF, 0, 0xFFFF)]


def _serie(n, r, gestes, depart=None):
    """L'image 0 (un fond et du détail) puis une image par geste, chacune marquée de son numéro."""
    im0 = fond(r)
    bords = [(0, 0), (0, 1), (1, 0), (0, 79), (44, 0), (44, 79), (43, 78), (22, 40), (10, 5), (30, 70), (5, 60), (38, 20)]
    out = [depart or im0]
    if depart is None:
        for y, x in bords:                                   # le détail remplace l'uni : on retire les unis recouverts
            im0.s[1] = _sans(im0.s[1], y, x)
        grain(r, im0, bords)
    for k, g in enumerate(gestes[:n], 1):
        im = g if isinstance(g, R.Image) else R.Image()
        if not isinstance(g, R.Image):
            g(im)
        marque(im, k)
        out.append(im)
    return out


def _sans(unis, y, x):
    """Les suites unies, sans le bloc (y, x)."""
    out, n0 = [], y * 80 + x
    for w, c in unis:
        d, n = w & 0x0FFF, (w >> 12) + 1
        if d <= n0 < d + n:
            if n0 > d:
                out.append([(n0 - d - 1) << 12 | d, c])
            if n0 + 1 < d + n:
                out.append([(d + n - n0 - 2) << 12 | (n0 + 1), c])
        else:
            out.append([w, c])
    return out


def W01_copie_uni(noyau):
    """§7.3 sections 1 et 2 : premier et dernier bloc, suites de 1 et de 16, vecteurs aux bornes du signé, copies lues dans l'image d'avant."""
    r = alea(1)

    def uni_bords(im):
        im.uni(0, 0, 0xF800)
        im.uni(44, 79, 0x07E0)
        im.uni(0, 64, 0x001F, 16)
        im.uni(44, 0, 0xFFE0, 16)
        im.uni(21, 63, 0xF81F, 16)

    def c_loin(im):                                          # dy, dx extrêmes dans les deux sens, source dans l'image
        im.copie(0, 0, 127, 127)
        im.copie(44, 79, -128, -128)
        im.copie(0, 64, 127, -128, 16)
        im.copie(44, 0, -128, 127, 16)

    def c_bords(im):                                         # sources exactement contre les quatre bords
        im.copie(10, 0, -80, 0, 16)                          # y source = 0
        im.copie(12, 64, 0, 0, 16)                           # copie nulle, x + l = 640
        im.copie(43, 10, 8, -80, 16)                         # source à x = 0, dernière rangée
        im.copie(30, 3, 3, 613 - 8, 1)                       # impair, contre la droite

    def c_avant(im):                                         # la source est aussi récrite dans CETTE image : on doit lire l'image d'avant
        im.copie(1, 0, -8, 0, 16)                            # rangée 1 <- rangée 0
        im.uni(0, 0, 0x1234, 16)                             # ... que l'uni récrit (section 2, après la copie)
        im.copie(2, 16, 0, -3, 4)                            # recouvrement horizontal
        im.copie(3, 16, 5, 0, 4)

    def c_chaine(im):                                        # deux copies qui s'échangent
        im.copie(5, 5, 0, 8)
        im.copie(5, 6, 0, -8)
        im.copie(7, 5, 8, 0)
        im.copie(8, 5, -8, 0)

    def u_plein(im):
        for y in range(45):
            if y != 20:
                for x in range(0, 80, 16):
                    im.uni(y, x, r.getrandbits(16), 16)

    def u_longueurs(im):                                     # toutes les longueurs de 1 à 16, en fin de rangée
        for n in range(1, 17):
            im.uni(n, 80 - n, r.getrandbits(16), n)
            im.uni(n + 22, 0, r.getrandbits(16), n)

    def c_longueurs(im):
        for n in range(1, 17):
            im.copie(n, 80 - n - 20, 1, 3, n)
            im.copie(n + 22, 40, -1, -3, n)

    g = [uni_bords, c_loin, c_bords, c_avant, c_chaine, u_longueurs, c_longueurs, c_loin, c_avant, u_plein, uni_bords, c_chaine]
    f = film_main('UNI.IMV', _serie(99, r, g))
    return scenario_films('W01', noyau, [f])


def W02_degrades(noyau):
    """§7.3 point 5 : dégradés 8 x 8 et 16 x 16 aux quatre coins de l'image, rangée 22 des macroblocs (8 lignes), couleurs extrêmes."""
    r = alea(2)

    def d8(c):
        def g(im):
            for i, (y, x) in enumerate(((0, 0), (0, 79), (44, 0), (44, 79), (22, 40), (10, 10), (10, 11), (11, 10))):
                im.deg8(y, x, COINS[(c + i) % len(COINS)])
        return g

    def d16(c):
        def g(im):
            for i, (y, x) in enumerate(((0, 0), (0, 39), (22, 0), (22, 39), (21, 20), (22, 20), (5, 5), (5, 6), (6, 5))):
                im.deg16(y, x, COINS[(c + i) % len(COINS)])
        return g

    def hasard(im):
        for i in range(30):
            im.deg8(i % 18, 2 * i + 1, [r.getrandbits(16) for _ in range(4)])
        for i in range(19):
            im.deg16(12 + i % 3 * 2, 2 * i, [r.getrandbits(16) for _ in range(4)])
    g = [d8(0), d16(0), d8(3), d16(3), d8(6), d16(6), hasard, hasard, hasard, d8(9), d16(9), hasard]
    f = film_main('DEG.IMV', _serie(99, r, g))
    return scenario_films('W02', noyau, [f])


def _q(r, masques=None):
    return [(r.getrandbits(16), r.getrandbits(16), masques[i] if masques else r.getrandbits(16)) for i in range(4)]


PIX = [(0, 0), (0, 79), (44, 0), (44, 79), (22, 33), (1, 1), (13, 70), (31, 2)]


def W03_niveaux_quarts_bruts(noyau):
    """§7.3 sections 5, 6 et 7 : premier et dernier bloc, ordre des bits des indices et des masques, moyennes, 70 blocs bruts dans une image."""
    r = alea(3)

    def niv(c):
        def g(im):
            motifs = [[0x8000] + [0] * 7, [0] * 7 + [0x0001], [0x1B1B] * 8, [0xE4E4, 0x5555, 0xAAAA, 0xFFFF, 0, 0x4000, 0x0002, 0x3000]]
            cols = [(0, 0xFFFF), (0xF800, 0x001F), (0x0821, 0x0000), (0xFFFF, 0xFFDF), (0x07E0, 0xF81F), (0x1234, 0xEDCB), (1, 0x20), (0xAAAA, 0x5555)]
            for i, (y, x) in enumerate(PIX):
                im.niv4(y, x, *cols[(c + i) % 8], motifs[(c + i) % 4])
        return g

    def qua(c):
        def g(im):
            motifs = [[0x8000, 0x0001, 0x0008, 0x1000], [0xF000, 0x000F, 0x8888, 0x1111], [0x5A5A, 0x0F0F, 0xFFFF, 0], None]
            for i, (y, x) in enumerate(PIX):
                im.q2(y, x, _q(r, motifs[(c + i) % 4]))
        return g

    def bru(c):
        def g(im):
            for i, (y, x) in enumerate(PIX):
                im.brut(y, x, [(j * 1031 + c * 257 + i) & 0xFFFF for j in range(64)])
        return g

    def beaucoup(im):
        grain(r, im, [(y, x) for y in (3, 7, 41) for x in range(5, 28)] + [(44, 79)])

    g = [niv(0), qua(0), bru(0), niv(1), qua(1), bru(1), beaucoup, niv(2), qua(2), bru(2), beaucoup, niv(3), qua(3)]
    f = film_main('BRU.IMV', _serie(99, r, g))
    return scenario_films('W03', noyau, [f])


def W04_demi_definition(noyau):
    """§7.3 sections 8 à 10 : macroblocs 0, 39, 880 et 919 (rangée 22 coupée à 8 lignes), un pixel = un carré de 2 x 2."""
    r = alea(4)
    ou = [(0, 0), (0, 39), (22, 0), (22, 39), (11, 11), (22, 17), (21, 39), (3, 30)]

    def d2(im):
        for y, x in ou:
            im.d2(y, x, r.getrandbits(16), r.getrandbits(16), [0x8001, r.getrandbits(16), r.getrandbits(16), 0x0180])

    def dq(im):
        for y, x in ou:
            im.dq2(y, x, _q(r))

    def db(im):
        for y, x in ou:
            im.dbrut(y, x, [r.getrandbits(16) for _ in range(64)])

    def tout(im):
        for i in range(40):
            (im.d2(2, i, r.getrandbits(16), r.getrandbits(16), [r.getrandbits(16) for _ in range(4)]), im.dq2(4, i, _q(r)))
        for i in range(20):
            im.dbrut(6, i, [r.getrandbits(16) for _ in range(64)])
            im.d2(22, i, 0, 0xFFFF, [0xAAAA, 0x5555, 0xFF00, 0x00FF])
    f = film_main('DEMI.IMV', _serie(99, r, [d2, dq, db, tout, d2, dq, db, tout, d2, dq, db]))
    return scenario_films('W04', noyau, [f])


def W05_decalage(noyau):
    """§7.3 point 1 : le décalage global V aux bornes (-128, 127), pixels sans source gardés, sections appliquées après, V dès la première image."""
    r = alea(5)
    vs = [(0, 127), (0, -128), (127, 0), (-128, 0), (127, 127), (-128, -128), (127, -128), (-128, 127), (1, 1), (-1, -1), (0, 1), (-3, 5), (7, 0), (0, -9)]
    out = []
    im0 = fond(r)
    im0.V = R.vec(5, -5)                                     # sur l'image noire d'avant la première
    out.append(im0)
    for k, (dy, dx) in enumerate(vs, 1):
        im = R.Image(dy, dx)
        if k % 2:
            grain(r, im, [(0, 0), (0, 79), (44, 0), (44, 79), (k, 2 * k), (k + 12, 3 * k)])
            im.uni(30, 2 * k, r.getrandbits(16), 16)
        if k % 3 == 0:
            im.copie(33, k, -16, 24, 8)                      # la source est lue dans P, pas dans l'image décalée
        marque(im, k)
        out.append(im)
    f = film_main('VEC.IMV', out)
    return scenario_films('W05', noyau, [f])


def W06_bornes(noyau):
    """sections toutes vides (L = 11), L = 5 500, n = 0 avec le bit du son, n = 1 024 mots de son, film muet d'une image, son au mot près."""
    r = alea(6)
    vide = R.Image()
    out = [fond(r)]
    for k in range(1, 24):
        if k % 2:
            out.append(vide.mots())
        else:
            im = R.Image()
            grain(r, im, [(k, k)])
            marque(im, k)
            out.append(im)
    nm = R.decoupe_son(len(out), 30)
    nm[5] = 0
    nm[9], nm[10] = 0, 1024                                  # 2 048 échantillons pour une seule image
    a = film_main('VIDE.IMV', out, longueurs_son=nm)
    e_l11 = sum(1 for n, m in zip(a.lu.longueurs, a.lu.sons) if n - len(m) - 2 == 11)

    def lourd(k):                                            # L = 5 500 exactement : 83 bruts, 12 bits de marque, des unis
        im = R.Image()
        grain(r, im, [(y, x) for y in (1, 2) for x in range(0, 41)] + [(3, 0)])
        marque(im, k)
        reste = 5500 - len(im.mots())
        for i in range(reste // 2):
            im.uni(30 + i // 80, i % 80, r.getrandbits(16))
        assert len(im.mots()) == 5500
        return im
    b = film_main('LOURD.IMV', [fond(r), lourd(1), lourd(2), lourd(3)] + _serie(99, r, [lambda im: None] * 6, depart=vide.mots())[1:])
    b2 = film_main('UNE.IMV', [fond(r)], son=False)
    e = E3('W06', noyau, [a, b, b2])
    e.demarrer_v()
    for f in (a, b, b2):
        accord(e, f.nom, f)
    e.ok('(banc : des images de L = 11 et une de L = 5 500)', e_l11 >= 10 and 5500 in [n - len(m) - 2 for n, m in zip(b.lu.longueurs, b.lu.sons)], str(e_l11))
    m0 = e.mem4()
    jouer(e, a, trous=4096)
    fermer(e)
    jouer(e, b, manquees=0.5, trous=4096)                    # trois images hors budget : elles peuvent être en retard, pas fausses
    fermer(e)
    jouer(e, b2)
    fermer(e)
    e.rendue('W06', m0)
    return e


def W07_place_partout(noyau):
    """chacune des 3 600 places de bloc et des 920 de macrobloc, rangée par rangée (suites de 16), et une image entière de copies."""
    r = alea(7)

    def unis(im):
        for y in range(45):
            if y != 20:
                for x in range(0, 80, 16):
                    im.uni(y, x, r.getrandbits(16), 16)

    def copies(im):
        for y in range(1, 45):
            if y != 20:
                for x in range(0, 80, 16):
                    im.copie(y, x, -8, 0, 16)

    def macro(dep):
        def g(im):
            for k in range(dep, 920, 3):
                y, x = divmod(k, 40)
                if not (y == 10 and 17 <= x < 23):
                    im.d2(y, x, r.getrandbits(16), r.getrandbits(16), [r.getrandbits(16) for _ in range(4)])
        return g

    def blocs(dep):
        def g(im):
            for k in range(dep, 3600, 9):
                y, x = divmod(k, 80)
                if not (y == 20 and 34 <= x < 46):
                    im.niv4(y, x, r.getrandbits(16), r.getrandbits(16), [r.getrandbits(16) for _ in range(8)])
        return g
    f = film_main('PLEIN.IMV', _serie(99, r, [unis, copies, macro(0), copies, macro(1), macro(2), blocs(0), blocs(4), blocs(8), unis, copies]))
    return scenario_films('W07', noyau, [f], manquees=0.2)


# ------------------------------------------------------------------------------------------------ le convertisseur
def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + list(a), check=True)


def lavfi(nom, video, duree=2, son='sine=frequency=440:sample_rate=44100', filtre=None, codec=('-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p')):
    p = os.path.join(SORTIE, 'sources', nom)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p):
        a = ['-f', 'lavfi', '-i', video]
        if son:
            a += ['-f', 'lavfi', '-i', son]
        if filtre:
            a += ['-vf', filtre]
        ff(*a, '-t', str(duree), *codec, *(['-c:a', 'aac', '-shortest'] if son else []), p)
    return p


def convertir(src, nom, *opts):
    """-> (Film3 ou None, code, texte). Le film est refait à chaque fois : le convertisseur est ce qu'on essaie."""
    d = os.path.join(SORTIE, 'films')
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, nom)
    if os.path.exists(dst):
        os.remove(dst)
    t = time.time()
    p = subprocess.run([sys.executable, os.path.join(IRCH, 'outils', 'mkimv3.py'), src, dst] + list(opts), capture_output=True, text=True)
    t = time.time() - t
    if p.returncode or not os.path.exists(dst):
        return None, p.returncode, (p.stdout + p.stderr)[-600:]
    f = Film3(nom, BV.octets(dst))
    f.chemin, f.source, f.secondes = dst, src, t
    return f, 0, p.stdout + p.stderr


def verifier_outil(e, f):
    p = subprocess.run([sys.executable, os.path.join(IRCH, 'outils', 'mkimv3.py'), '--verifier', f.chemin], capture_output=True, text=True)
    e.ok('%s : mkimv3.py --verifier l\'accepte' % f.nom, p.returncode == 0, 'code %d : %s' % (p.returncode, (p.stdout + p.stderr)[-500:]))


def film_converti(e, src, nom, images, *opts):
    f, code, texte = convertir(src, nom, *opts)
    if not e.ok('%s : mkimv3.py le convertit' % nom, f is not None, 'code %s : %s' % (code, texte)):
        return None
    e.note('%s : %d images en %.0f s de conversion' % (nom, f.n, f.secondes))
    if images is not None:
        e.ok('%s : %d images (à 1 près)' % (nom, images), abs(f.lu.n - images) <= 1, 'vu %d' % f.lu.n)
    e.egal('%s : le bit du son et les mots de son vont ensemble' % nom, f.lu.son, any(len(s) for s in f.lu.sons))
    if f.son:
        att = f.n / f.fps * ECH
        e.ok('%s : autant de son que d\'images' % nom, abs(len(f.echantillons) - att) <= 0.05 * ECH + 512, 'attendu environ %d échantillons, vu %d' % (att, len(f.echantillons)))
    budget(e, nom, f)
    accord(e, nom, f)
    verifier_outil(e, f)
    return f


def _sur_ecran(nom, noyau, f, res, **kw):
    e = E3(nom, noyau, [f])
    e.res[:0] = res.res
    e.demarrer_v()
    m0 = e.mem4()
    jouer(e, f, **kw)
    fermer(e)
    e.rendue(nom, m0)
    return e


T30 = 'size=640x360:rate=30'
SOURCES = [
    ('W10', 'MIRE', lambda: lavfi('mire.mp4', 'testsrc2=' + T30)),
    ('W11', 'MANDEL', lambda: lavfi('mandel.mp4', 'mandelbrot=' + T30)),
    ('W12', 'VIE', lambda: lavfi('vie.mp4', 'life=size=160x90:rate=30:ratio=0.3:seed=5:mold=10', filtre='scale=640:360:flags=neighbor')),
    ('W13', 'DEGRADE', lambda: lavfi('degrade.mp4', 'gradients=size=640x360:rate=30:speed=0.05:seed=4')),
    ('W14', 'BRUIT', lambda: lavfi('bruit.mp4', 'color=c=gray:' + T30, filtre='noise=alls=80:allf=t+u')),
    ('W15', 'TEXTE', lambda: lavfi('texte.mp4', 'rgbtestsrc=size=640x1080:rate=30', filtre=_texte())),
    ('W16', 'PANO', lambda: lavfi('pano.mp4', 'testsrc2=size=1280x720:rate=30', filtre="crop=640:360:x='n*7':y='n*3'")),
    ('W17', 'FONDU', lambda: lavfi('fondu.mp4', 'testsrc=' + T30, filtre='fade=t=in:st=0:d=0.8,fade=t=out:st=1.2:d=0.8')),
    ('W18', 'COUPES', lambda: lavfi('coupes.mp4', 'testsrc2=' + T30, filtre="hue=H='floor(t*4)*1.9':s='1+mod(floor(t*4),2)',negate=enable='mod(floor(t*5),2)'")),
    ('W19', 'BARRES', lambda: lavfi('barres.mp4', 'smptebars=' + T30, filtre="scroll=horizontal=0.01:vertical=0.006")),
]


def _texte():
    """Du texte qui défile : avec drawtext s'il est là, sinon des bandes fines qui défilent."""
    p = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=64x64:d=0.1', '-vf', 'drawtext=text=a', '-f', 'null', '-'], capture_output=True)
    lignes = 'drawgrid=w=10:h=18:t=2:c=black'
    if p.returncode == 0:
        lignes += ',' + ','.join("drawtext=text='Irchystem IM-1 ligne %d abcdefgh 0123456789':fontsize=28:x=20:y=%d:fontcolor=white" % (i, 40 * i) for i in range(26))
    return lignes + ',crop=640:360:0:n*4'


def _scen_source(sc, base, fab):
    def s(noyau):
        res = Res()
        f = film_converti(res, fab(), base + '.IMV', 60)
        if f is None:
            return res
        return _sur_ecran(sc, noyau, f, res)
    s.__name__ = '%s_%s' % (sc, base.lower())
    s.__doc__ = 'ffmpeg -> mkimv3.py -> décodeur du banc = lireimv3.py = écran, budgets du §7.5 : %s, 2 s à 30 images/s.' % base.lower()
    return s


REELLES = ('bbb_a', 'bruit', 'degrades', 'fondus', 'life', 'mandelbrot', 'meduses_a', 'pano', 'sintel_a', 'testsrc2', 'texte')


def _scen_video(sc, base):
    def s(noyau):
        res = Res()
        src = os.path.join(VIDEOS, base + '.mp4')
        if not VIDEOS or not os.path.exists(src):
            res.note('%s : pas de vidéo (--videos), rien à vérifier' % base)
            res.ok('%s : sauté faute de vidéo' % base, True)
            return res
        f = film_converti(res, src, base[:8].upper().replace('_', '') + '.IMV', 90, '--duree', '3', '--fps', '30')
        if f is None:
            return res
        return _sur_ecran(sc, noyau, f, res)
    s.__name__ = '%s_video_%s' % (sc, base)
    s.__doc__ = '--videos : %s.mp4, 3 s à 30 images/s : convertisseur, décodeurs, écran.' % base
    return s


def _mediane(img):
    a = img.astype(int)
    return np.stack([(a >> 11) * 255 // 31, (a >> 5 & 63) * 255 // 63, (a & 31) * 255 // 31], -1)


def W31_options(noyau):
    """--debut, --duree, --fps (24 et 30 ; 23 et 31 refusés), 4:3 et verticale (bandes noires), sans son, une seconde, taille impaire."""
    res = Res()
    couleurs = [(230, 30, 30), (30, 230, 30), (30, 30, 230), (230, 230, 30), (30, 230, 230)]
    freqs = [300, 700, 1100, 1500, 1900]
    src = os.path.join(SORTIE, 'sources', 'secondes.mp4')
    os.makedirs(os.path.dirname(src), exist_ok=True)
    a = []
    for c, fr in zip(couleurs, freqs):
        a += ['-f', 'lavfi', '-i', 'color=c=0x%02x%02x%02x:size=640x360:rate=30:d=1' % c, '-f', 'lavfi', '-i', 'sine=frequency=%d:sample_rate=44100:d=1' % fr]
    ff(*a, '-filter_complex', ''.join('[%d:v][%d:a]' % (2 * i, 2 * i + 1) for i in range(5)) + 'concat=n=5:v=1:a=1[v][a]', '-map', '[v]', '-map', '[a]',
       '-c:v', 'libx264', '-crf', '10', '-c:a', 'aac', src)
    for nom, opts, n, fps, secondes in (('DEBUT.IMV', ('--debut', '2', '--duree', '2'), 60, 30, (2, 3)), ('F24.IMV', ('--fps', '24', '--duree', '2'), 48, 24, (0, 1))):
        f = film_converti(res, src, nom, n, *opts)
        if f is None:
            continue
        res.egal('%s : images par seconde' % nom, f.lu.fps, fps)
        for i, s in enumerate(secondes):
            vu = _mediane(f.refs[min(f.n - 1, fps * i + fps // 2)])[180, 320]
            res.ok('%s : la seconde %d du film est la seconde %d de la source' % (nom, i, s), np.abs(vu - couleurs[s]).max() < 40, 'vu %s, attendu %s' % (vu, couleurs[s]))
            ech = np.frombuffer(f.echantillons, np.uint8).astype(float)[ECH * i + ECH // 4:ECH * i + 3 * ECH // 4]
            sp = np.abs(np.fft.rfft(ech - ech.mean()))
            fr = sp.argmax() * ECH / len(ech)
            res.ok('%s : et son son aussi (%d Hz)' % (nom, freqs[s]), abs(fr - freqs[s]) < 40, 'vu %.0f Hz' % fr)
    for fps in ('23', '31'):
        f, code, texte = convertir(src, 'FPS%s.IMV' % fps, '--fps', fps, '--duree', '1')
        res.ok('--fps %s : refusé avec un message, pas de film' % fps, f is None and code != 0 and texte.strip() != '' and 'Traceback' not in texte,
               'code %s, film %s : %s' % (code, f is not None, texte[-200:]))
    formes = (('QUATRE3.IMV', lavfi('quatre3.mp4', 'testsrc2=size=320x240:rate=30', 1), 480, 360, 30),
              ('VERTICAL.IMV', lavfi('vertical.mp4', 'testsrc2=size=360x640:rate=30', 1), 202, 360, 30),
              ('IMPAIR.IMV', lavfi('impair.mkv', 'testsrc2=size=333x187:rate=30', 1, codec=('-c:v', 'ffv1', '-pix_fmt', 'bgr0')), 640, 359, 30),
              ('MUET.IMV', lavfi('muet.mp4', 'testsrc2=' + T30, 1, son=None), 640, 360, 30))
    faits = []
    for nom, src, l, h, n in formes:
        f = film_converti(res, src, nom, n)
        if f is None:
            continue
        faits.append(f)
        img = f.refs[f.n // 2]
        g = (VL - l) // 2
        if l < 600:
            res.ok('%s : bandes noires à gauche et à droite' % nom, not img[:, :max(g - 8, 0)].any() and not img[:, VL - max(g - 8, 0):].any(),
                   '%d pixels non noirs dans les bandes de %d' % (int((img[:, :g - 8] != 0).sum() + (img[:, VL - g + 8:] != 0).sum()), g))
        dedans = img[(VH - h) // 2 + 8:(VH + h) // 2 - 8, g + 8:VL - g - 8]
        res.ok('%s : l\'image occupe le reste' % nom, (dedans != 0).mean() > 0.7, '%.0f %% de pixels non noirs' % (100 * (dedans != 0).mean()))
        ref = os.path.join(SORTIE, 'sources', nom + '.raw')
        lr = 2 * round(l / 2)
        ff('-i', src, '-vf', 'scale=%d:%d,pad=640:360:(ow-iw)/2:(oh-ih)/2' % (lr, 2 * round(h / 2)), '-f', 'rawvideo', '-pix_fmt', 'rgb24', ref)
        v = np.frombuffer(open(ref, 'rb').read(), np.uint8).reshape(-1, VH, VL, 3).astype(int)
        ecart = np.abs(_mediane(img) - v[min(f.n // 2, len(v) - 1)]).mean()
        res.ok('%s : la forme est gardée (écart moyen à la source mise au cadre < 20)' % nom, ecart < 20, 'écart moyen %.1f' % ecart)
    if len(faits) < 2:
        return res
    e = E3('W31', noyau, faits)
    e.res[:0] = res.res
    e.demarrer_v()
    m0 = e.mem4()
    for f in faits:
        if f.nom in ('VERTICAL.IMV', 'MUET.IMV'):
            jouer(e, f)
            fermer(e)
    e.rendue('W31', m0)
    return e


def W32_image_complete(noyau):
    """§1 : une image complète toutes les 10 secondes au plus : sur 12 s immobiles, chaque bloc est recodé au moins une fois par 300 images."""
    res = Res()
    src = lavfi('fixe.mp4', 'smptebars=' + T30, 12)
    f = film_converti(res, src, 'FIXE.IMV', 360)
    if f is None:
        return res
    age = np.zeros((45, 80), int)
    pire = 0
    w = np.frombuffer(f.octets, '>u2').astype(int)
    for k, p in enumerate(f.lu.positions):
        p += 1 + w[p] + 2                                    # le mot n, le son, L, puis V
        age += 1
        for s, t in enumerate(R.TAILLES):
            n, p = w[p], p + 1
            for q in range(p, p + n * t, t):
                v = w[q]
                if s == 1:
                    y, x = divmod(v & 0xFFF, 80)
                    age[y, x:x + (v >> 12) + 1] = 0
                elif s in (2, 4, 5, 6):
                    y, x = divmod(v & 0xFFF, 80)
                    age[y, x] = 0
                elif s in (3, 7, 8, 9):
                    y, x = divmod(v, 40)
                    age[2 * y:2 * y + 2, 2 * x:2 * x + 2] = 0
            p += n * t
        pire = max(pire, int(age.max()))
    res.ok('FIXE : aucun bloc n\'attend plus de 300 images un nouveau codage (copies non comptées)', pire <= (100 if FAUTE == 'budget' else 300), 'au pire %d images' % pire)
    return res


# ------------------------------------------------------------------------------------------------ les fichiers faux
def base_fausse():
    """Le bon film de départ : 30 images, tous les types de blocs, peu de mots."""
    r = alea(40)
    out = [fond(r)]
    for k in range(1, 30):
        im = R.Image(*((0, 0) if k % 4 else (1, -2)))
        im.copie(1, 2 * k, 8, 4, 3)
        im.uni(3, 2 * k, r.getrandbits(16), 4)
        im.deg8(5, 2 * k, [r.getrandbits(16) for _ in range(4)])
        im.deg16(4, k, [r.getrandbits(16) for _ in range(4)])
        im.niv4(11, 2 * k, r.getrandbits(16), r.getrandbits(16), [r.getrandbits(16) for _ in range(8)])
        im.q2(13, 2 * k, _q(r))
        im.brut(15, 2 * k, [r.getrandbits(16) for _ in range(64)])
        im.d2(9, k, r.getrandbits(16), r.getrandbits(16), [r.getrandbits(16) for _ in range(4)])
        im.dq2(12, k, _q(r))
        im.dbrut(14, k, [r.getrandbits(16) for _ in range(64)])
        marque(im, k)
        out.append(im)
    return film_main('BASE.IMV', out)


def _mots(o):
    return np.frombuffer(o, '>u2').astype(np.uint16).copy()


def _o(w):
    return w.astype('>u2').tobytes()


def entrees(f, k):
    """{section : position (en mots) de son compte dans le fichier} pour l'image k du film de base, et la position de L."""
    w = _mots(f.octets)
    p = f.lu.positions[k]
    p += 1 + int(w[p])
    pl, p, out = p, p + 2, {}
    for s, t in enumerate(R.TAILLES):
        out[s] = p
        p += 1 + int(w[p]) * t
    return out, pl


REGLES = ('marque', 'version', 'n_trop', 'son_sans_bit', 'L_court', 'L_long', 'somme_plus', 'somme_moins', 'bloc_hors', 'macro_hors', 'suite_uni',
          'suite_copie', 'copie_hors', 'coupe')


def casser(f, regle, k, r):
    """Le film de base avec UNE faute de la règle donnée (§7.4) à l'image k."""
    w = _mots(f.octets)
    s, pl = entrees(f, k)
    if regle == 'marque':
        w[r.randrange(2)] ^= 1 << r.randrange(16)
    elif regle == 'version':
        w[2] = r.choice((0, 2, 3, 0x0100, 0xFFFF))
    elif regle == 'n_trop':
        w[f.lu.positions[k]] = r.choice((1025, 2000, 0x8000, 0xFFFF))
    elif regle == 'son_sans_bit':
        w[9] = 0
    elif regle == 'L_court':
        w[pl] = r.randrange(11)
    elif regle == 'L_long':
        w[pl] = r.choice((5501, 6000, 0x8000, 0xFFFF))
    elif regle == 'somme_plus':
        w[pl] += r.choice((1, 2, 7))
    elif regle == 'somme_moins':
        w[pl] -= r.choice((1, 2))
    elif regle == 'bloc_hors':
        w[s[r.choice((1, 2, 4, 5, 6))] + 1] = r.choice((3600, 4000, 4095))
    elif regle == 'macro_hors':
        w[s[r.choice((3, 7, 8, 9))] + 1] = r.choice((920, 959, 1000, 0x7FFF, 0xFFFF))
    elif regle == 'suite_uni':
        w[s[1] + 1] = R.b(3, r.choice((65, 70, 79)), 16)
    elif regle == 'suite_copie':
        w[s[0] + 1] = R.b(1, r.choice((78, 79)), r.choice((3, 16)))
    elif regle == 'copie_hors':
        v = r.choice(((R.b(0, 5), R.vec(-1, 0)), (R.b(44, 5), R.vec(1, 0)), (R.b(5, 0), R.vec(0, -1)), (R.b(5, 79), R.vec(0, 1)),
                      (R.b(5, 70, 8), R.vec(0, 17)), (R.b(0, 0), R.vec(-128, -128)), (R.b(44, 79), R.vec(127, 127))))
        w[s[0] + 1], w[s[0] + 2] = v
    o = _o(w)
    if regle == 'coupe':
        a, z = 2 * f.lu.positions[k], 2 * (f.lu.positions[k] + f.lu.longueurs[k])
        o = o[:r.randrange(a, z)]
    return o


def fautes_au_hasard(f, graine, combien=200):
    """[(octets, ce que c'est)] : d'après la seule graine."""
    r = random.Random(graine)
    fin = 2 * (256 + sum(f.lu.longueurs))
    out = []
    for i in range(combien):
        genre = i % 5
        if genre == 0:
            n = r.randrange(fin) if i % 25 else r.choice((0, 1, 2, 100, 511, 512, 513))
            out.append((f.octets[:n], 'coupé à %d octets' % n))
        elif genre == 1:
            o = bytearray(f.octets)
            ou = sorted(r.randrange(512, fin) for _ in range(r.choice((1, 1, 2, 8))))
            for p in ou:
                o[p] ^= r.randrange(1, 256)
            out.append((bytes(o), 'octets changés en %s' % ou))
        elif genre == 2:
            w = _mots(f.octets)
            p = r.choice((0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 7, 7, r.randrange(10, 256)))
            v = r.choice((0, 1, 2, 7, 23, 31, 100, 640, 30000, 0xFFFF, r.getrandbits(16)))
            w[p] = v
            out.append((_o(w), 'en-tête : mot %d = %d' % (p, v)))
        else:
            regle, k = REGLES[r.randrange(len(REGLES))], r.randrange(f.n)
            if regle == 'copie_hors' and k == 0:             # l'image 0 n'a pas de copie
                k = 1 + r.randrange(f.n - 1)
            if k == 0 and regle in ('suite_copie', 'macro_hors', 'bloc_hors'):
                k = 1
            out.append((casser(f, regle, k, r), '%s à l\'image %d' % (regle, k)))
    return out


def essai_faux(e, nom, o, quoi, bon):
    """Lance NOM, attend la fin ; juge d'après le décodeur du banc."""
    lu = R.lire(o)
    quoi = '%s (%s)' % (nom, quoi)
    n_images = len(lu.images)
    if FAUTE == 'dernier' and lu.erreur and n_images > 1:
        lu.images, lu.sons = lu.images[:-1], lu.sons[:-1]
        n_images -= 1
    entete_faux = lu.erreur in ('en-tête coupé', 'marque ou version fausse')
    flou = bool(lu.flou - {'pixel écrit deux fois', 'nombre d\'images nul', 'images par seconde hors de 24 à 30'})
    e.son.remise()
    e.taper_vite('video %s &' % nom.lower())
    e.son.remise()
    e.banc.touche(ENTREE, duree=1)
    hors = not entete_faux and bool(lu.tete) and (not 24 <= lu.fps <= 30 or lu.n == 0)      # le §7 ne dit pas qu'un lecteur doit les lire
    vu = None
    for k in range(240 if not entete_faux else 120):
        e.banc.images(1)
        e.son.lire()
        if k % 4 == 3:
            a = e.montre()
            vu = None if a is None else localiser(a)
            if vu:
                break
            if k >= 39 and (entete_faux or flou or hors or k >= 119) and e.attendre_invite(1).ok:
                break
    if not vu:
        muet = e.son.lire() == 0
        if entete_faux or flou or hors:
            r = e.attendre_invite(60, 'video %s &' % nom.lower())
            e.note('%s : pas de fenêtre ; le Terminal écrit %s%s' % (quoi, r.sortie[:2], ' (images/s = %d, %d images)' % (lu.fps, lu.n) if hors else ''))
            return e.ok('%s : pas de fenêtre ni de son' % quoi, muet and e.attendre_invite(60).ok, '%d échantillons' % len(e.son.ech))
        e.activer_terminal()
        return e.ok('%s : une fenêtre paraît (%d images justes, erreur %r)' % (quoi, n_images, lu.erreur), False, 'aucune fenêtre ; capture %s' % e.capture(nom[:4]))
    e.vx, e.vy = vu
    f = Film3(nom, o, lu) if lu.images and not flou else None
    images = Images3(f) if f else None
    rec, titre = [], None
    for k in range(int((max(n_images, 1) + 4) * 60 / min(max(lu.fps or 30, 10), 30)) + 180):
        e.banc.images(1)
        e.son.lire()
        a = e.montre()
        if a is None:
            continue
        if images:
            rec.append(images.numero(zone(a, e.vx, e.vy)[0], e.masque(), rec[-1] if rec and rec[-1] >= 0 else 0))
        if k % 6 == 5:
            titre = e.titre_lu()
            if titre and titre.endswith((' (erreur)', ' (fini)')):
                break
    e.attendre(12)                                           # ce qui attendait dans la file de son
    avant = e.son.lire()
    e.attendre(20)
    titre = e.titre_lu()
    ok = True
    if flou:
        e.note('%s : le §7 ne tranche pas (%s) ; vu « %s »' % (quoi, ', '.join(sorted(lu.flou)), titre))
        ok = e.ok('%s : une fenêtre qui finit ou dit l\'erreur, sans plantage' % quoi, bool(titre), 'titre %r' % titre)
    elif hors:
        e.note('%s : images/s = %d, %d images ; vu « %s »' % (quoi, lu.fps, lu.n, titre))
        ok = e.ok('%s : une fenêtre vivante, sans plantage' % quoi, bool(titre), 'titre %r' % titre)
    else:
        att = nom + (' (erreur)' if lu.erreur else ' (fini)')
        if FAUTE == 'titre':
            att += '?'
        sans_zeros = not lu.erreur and len(o) % 512          # toutes les images là, mais pas les zéros du §7.2 : « (erreur) » se défend aussi
        if sans_zeros and titre == nom + ' (erreur)':
            e.note('%s : le lecteur dit « (erreur) » pour un film complet sans ses zéros de fin' % quoi)
            att = titre
        ok = e.ok('%s : titre « %s »' % (quoi, att), titre == att, 'vu %r, %d images justes, erreur %r ; capture %s' % (titre, n_images, lu.erreur, '' if titre == att else e.capture(nom[:4])))
        if images:
            z, _ = zone(e.montre(), e.vx, e.vy)
            m = e.masque()
            juste = bool((f.refs[-1][m] == z[m]).all())
            ok &= e.ok('%s : la dernière image juste reste (la %d)' % (quoi, n_images - 1), juste, images.ecart(z, m) + ' ; capture %s' % ('' if juste else e.capture(nom[:4])))
            debut = next((i for i, k in enumerate(rec) if k >= 0), len(rec))
            faux = sum(k < 0 for k in rec[debut:])
            ok &= e.ok('%s : jamais d\'image fausse' % quoi, not faux, '%d captures fausses sur %d' % (faux, len(rec) - debut))
            son = b''.join(np.asarray(m).astype('>u2').tobytes() for m in f.mots)
            joue = bytes(e.son.ech)
            plus = 2 * 1024
            ok &= e.ok('%s : le son joué est celui du fichier, au plus jusqu\'à l\'image fautive' % quoi,
                       joue[:len(son)] == son[:len(joue)] and len(joue) <= len(son) + plus and (lu.erreur is not None or joue == son),
                       diff_octets(joue, son[:len(joue)] if lu.erreur else son))
        ok &= e.ok('%s : le son s\'est arrêté' % quoi, e.son.lire() == avant, 'encore %d échantillons' % (e.son.lire() - avant))
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    e.banc.touche(ECHAP)
    e.attendre(12)
    a = e.montre()
    if a is None or localiser(a) is not None:
        ok &= e.ok('%s : Échap ferme la fenêtre' % quoi, False, 'capture %s' % e.capture(nom[:4]))
    return ok


def _faux(sc, noyau, cas, base):
    """cas : [(nom, octets, ce que c'est)]."""
    d = os.path.join(SORTIE, 'films')                        # gardés, pour rejouer un échec à la main
    os.makedirs(d, exist_ok=True)
    for n, o, _ in cas:
        open(os.path.join(d, n), 'wb').write(o)
    e = E3(sc, noyau, [base], fichiers=[('f', n, o) for n, o, _ in cas])
    e.demarrer_v()
    m0 = e.mem4()
    e.efface()
    for n, o, quoi in cas:
        try:
            essai_faux(e, n, o, quoi, base)
        except S8.Bloque as ex:
            e.ok('%s (%s) : le bureau vit' % (n, quoi), False, str(ex)[:300])
            break
    e.son.remise()
    e.rendue('après %d fichiers faux' % len(cas), m0)
    e.essai('le bureau vit : le Terminal répond', 'echo fini', ['fini'], 0)
    jouer(e, base, manquees=0.05)
    fermer(e)
    return e


def _scen_hasard(i):
    def s(noyau):
        base = base_fausse()
        print('   graine %d (--graine %d pour rejouer), fichiers %d à %d sur 200' % (GRAINE, GRAINE, 20 * i, 20 * i + 19), flush=True)
        cas = fautes_au_hasard(base, GRAINE)[20 * i:20 * i + 20]
        tout = [('F%03d.IMV' % (20 * i + j), o, q) for j, (o, q) in enumerate(cas)]
        return _faux('W4%d' % i, noyau, tout, base)
    s.__name__ = 'W4%d_hasard_%d' % (i, i)
    s.__doc__ = 'fichiers faux au hasard %d à %d (graine --graine) : dernière image juste, titre, son, mémoire, bureau vivant.' % (20 * i, 20 * i + 19)
    return s


def W50_regles(noyau):
    """chaque règle du §7.4, une par une, à l'image 6 (et ce que lireimv3.py en dit)."""
    base = base_fausse()
    r = random.Random(50)
    cas = []
    for i, regle in enumerate(REGLES):
        cas.append(('R%02d.IMV' % i, casser(base, regle, 6, r), regle))
    res = Res()
    for n, o, q in cas:
        f = Film3(n, o)
        des_le_debut = q in ('marque', 'version', 'son_sans_bit')          # fautes d'en-tête
        res.ok('(banc) %s : le décodeur du banc refuse après %d images' % (q, len(f.lu.images)), f.lu.erreur is not None and len(f.lu.images) == (0 if des_le_debut else 6),
               'erreur %r, %d images' % (f.lu.erreur, len(f.lu.images)))
        accord(res, q, f)
    e = _faux('W50', noyau, cas, base)
    for n, _, q in cas[:2]:                                  # en-tête faux, au premier plan : un message et le code 1 (rapport 26 §4.1)
        BV._refus_video(e, q, 'video %s' % n.lower())
    e.res[:0] = res.res
    return e


def W51_coupures(noyau):
    """fichier coupé juste après une image, près de sa fin de secteur, ou juste avant la fin de la suivante : la dernière image COMPLÈTE reste."""
    base = base_fausse()
    fins = [2 * (p + n) for p, n in zip(base.lu.positions, base.lu.longueurs)]
    cas = []
    for k in (2, 11, 23):                                    # images 0 à k complètes
        f = fins[k]
        for nom, t in (('au ras', f), ('+ 2 octets', f + 2), ('au secteur suivant', (f // 512 + 1) * 512), ('avant la fin de la suivante', fins[k + 1] - 2)):
            cas.append(('C%02d.IMV' % len(cas), base.octets[:t], 'images 0 à %d, puis %s : %d octets' % (k, nom, t)))
    cas.append(('C%02d.IMV' % len(cas), base.octets[:fins[-1]], 'les 30 images, sans les zéros de fin : %d octets' % fins[-1]))
    return _faux('W51', noyau, cas, base)


# ------------------------------------------------------------------------------------------------ la fenêtre
def film_long(nom, n, graine=1):
    """Un film léger et long : images toutes différentes, du mouvement."""
    r = alea(graine)
    out = [fond(r)]
    for k in range(1, n):
        im = R.Image(*((0, 2) if k % 20 < 10 else (0, -2)))
        grain(r, im, [(k % 19 + 1, (3 * k) % 80), ((k * 7) % 4 + 41, (5 * k) % 80)])
        im.deg16(k % 8 + 12, k % 40, [r.getrandbits(16) for _ in range(4)])
        marque(im, k)
        out.append(im)
    return film_main(nom, out)


def _ouvre(e, f):
    images = Images3(f)
    e.taper_cmd('video %s &' % f.nom.lower())
    e.ouvrir_video(quoi=f.nom)
    return images


def W60_touches(noyau):
    """pause et reprise ; F (rien, le titre le dit environ une seconde) ; fin, Espace repart ; Échap, mémoire rendue, on relance."""
    f = film_long('T.IMV', 210, 60)
    e = E3('W60', noyau, [f])
    e.demarrer_v()
    m0 = e.mem4()
    images = _ouvre(e, f)
    rec = e.suivre(images, 60)
    e.banc.touche(ESPACE)
    e.son_arrete('pause', delai=20, duree=10)
    p = e.suivre(images, 60)
    e.ok('pause : image immobile et juste', len({r[0] for r in p}) == 1 and p[0][0] >= 0, str(sorted({r[0] for r in p})))
    e.titre_attendu('pause', 'T.IMV (pause)')
    e.banc.touche(ESPACE)
    r = e.suivre(images, 45)
    e.ok('reprise à la même image', bool(r) and all(x[0] >= p[0][0] for x in r if x[0] >= 0) and r[0][0] <= p[0][0] + 3, 'pause %d, après %s' % (p[0][0], [x[0] for x in r[:8]]))
    rec += r
    # F pendant la lecture
    e.banc.touche(BA.hid_lettre('f'))
    titres, larg = [], set()
    for i in range(150):
        rec = e.suivre(images, 1, rec=rec)
        larg.add(e.banc.etat_affichage()['w'])
        if i % 3 == 0:
            titres.append((i, e.titre_lu()))
    autres = [(i, t) for i, t in titres if t != 'T.IMV']
    e.ok('F : pas de plein écran', larg == {1280}, 'largeurs %s' % larg)
    e.note('F : titre pendant %d à %d balayages : %s' % (autres[0][0] if autres else -1, autres[-1][0] if autres else -1, sorted({t for _, t in autres}, key=str)))
    duree = (autres[-1][0] - autres[0][0] + 3) / 60 if autres else 0
    e.ok('F : le titre le dit environ une seconde puis redevient « T.IMV »',
         bool(autres) and 0.5 <= duree <= 1.7 and all(t and t.startswith('T.IMV') for _, t in autres) and titres[-1][1] == 'T.IMV',
         'durée %.2f s, titres %s' % (duree, [t for _, t in titres][::5]))
    e.suivre_fin(images, rec=rec)
    e.verifier_images('pause et F', images, rec, part=0.9, retard=False)
    e.verifier_son('pause et F', f.echantillons)
    e.titre_attendu('à la fin', 'T.IMV (fini)')
    e.banc.touche(ESPACE)
    e.son.remise()
    rec2 = e.suivre(images, 60)
    vus = [x[0] for x in rec2 if x[0] >= 0]
    e.ok('Espace à la fin : on repart du début', any(k < 15 for k in vus), str(vus[:12]))
    e.suivre(images, 40)
    e.banc.touche(ECHAP)
    e.attendre(20)
    a = e.montre()
    e.ok('Échap : la fenêtre se ferme', localiser(a) is None, e.capture('echap'))
    e.son_arrete('après Échap', delai=10, duree=60)
    e.sans_video('après Échap')
    e.rendue('après Échap', m0)
    images = _ouvre(e, f)
    e.suivre_fin(images)
    e.verifier_son('relancée', f.echantillons)
    return e


def W61_fenetre(noyau):
    """fenêtre déplacée, à moitié hors de l'écran, recouverte en partie, cachée puis découverte."""
    f = film_long('D.IMV', 420, 61)
    e = E3('W61', noyau, [f])
    e.demarrer_v()
    images = _ouvre(e, f)
    a = e.suivre(images, 40)
    e.glisser_video(-60, 250)
    b = e.suivre(images, 60)
    e.verifier_images('avant le glissement', images, a, part=0, fin=False, retard=False)
    e.verifier_images('déplacée', images, b, part=0, fin=False, retard=False)
    e.ok('déplacée : la lecture avance', b[-1][0] > b[0][0] + 15, '%d à %d' % (b[0][0], b[-1][0]))
    e.glisser_video(900, 100)
    c = e.suivre(images, 60)
    e.verifier_images('à moitié hors de l\'écran', images, c, part=0, fin=False, retard=False)
    e.ok('à moitié hors de l\'écran : la lecture avance', c[-1][0] > c[0][0] + 15, '%d à %d' % (c[0][0], c[-1][0]))
    e.glisser_video(-900, -350)
    BV._couvrir(e, e.vx + 100, e.vy + 40, 200, 150)
    e.cliquer_titre(e.vx + 20, e.vy - 11)                    # la vidéo repasse devant, puis le Terminal
    e.activer_terminal()
    d = e.suivre(images, 60, [e.terminal_rect()])
    e.verifier_images('recouverte en partie', images, d, part=0, fin=False, retard=False)
    e.cliquer_titre(e.vx + 20, e.vy - 11)
    BV._couvrir(e, e.vx - 5, e.vy, VL, 333)
    e.son_arrete('cachée en entier', delai=30)
    n = e.son.lire()
    e.ok('(banc : il restait du son)', n < len(f.echantillons), str(n))
    BV._decouvrir(e)
    e.son_reprend('découverte')
    g = e.suivre(images, 30, [e.terminal_rect()])
    e.verifier_images('découverte', images, g, part=0, fin=False, retard=False)
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('déplacée, recouverte, cachée', f.echantillons)
    return e


def W62_bureau_menu(noyau):
    """vue d'un autre bureau et retour ; menu de la fenêtre puis menu du fond ouverts dessus."""
    f = film_long('B.IMV', 450, 62)
    e = E3('W62', noyau, [f])
    e.demarrer_v()
    e.taper_cmd('bur &')
    e.attendre(60)
    images = _ouvre(e, f)
    e.suivre(images, 30)
    e.cliquer_titre(1150, 611)
    e.banc.taper('1')
    e.attendre(10)
    e.ok('(banc : on est sur le bureau 1)', ['BUR', 'B', '1'] in e.banc.messages(), str(e.sorties_uart('BUR')))
    e.son_arrete('vue d\'un autre bureau', delai=30, duree=90)
    e.banc.taper('0')
    e.attendre(10)
    e.son_reprend('de retour')
    r = e.suivre(images, 30, [(1095, 578, 110, 70)])
    e.verifier_images('de retour', images, r, part=0, fin=False, retard=False)
    # le menu de la fenêtre (la case à gauche de sa barre), ouvert par-dessus l'image
    cx, cy = e.vx - 5, e.vy - 22
    couvre = [(cx, cy, 220, 200), (1095, 578, 110, 70)]
    e.vers(cx + 14, cy + 11)
    e.banc.clic(1)
    e.vers(1270, 712)
    e.attendre(10)
    z, m = zone(e.montre(), e.vx, e.vy)
    k = images.numero(z, e.masque(couvre), r[-1][0])
    e.ok('menu de la fenêtre ouvert : hors du menu, l\'image est juste', k >= 0, images.ecart(z, e.masque(couvre)))
    e.ok('(banc : le menu recouvre bien une partie de l\'image)', k < 0 or int((f.refs[k][:150, :120] != z[:150, :120]).sum()) > 2000, e.capture('menu'))
    s = e.suivre(images, 45, couvre)
    e.verifier_images('sous le menu', images, s, part=0, fin=False, retard=False)
    e.ok('sous le menu : la lecture avance', s[-1][0] > s[0][0] + 10, '%d à %d' % (s[0][0], s[-1][0]))
    e.cliquer_titre(e.vx + 300, e.vy - 11)                   # un clic ailleurs ferme le menu
    s = e.suivre(images, 30, couvre[1:])
    e.verifier_images('menu fermé', images, s, part=0, fin=False, retard=False)
    # le menu du fond, ouvert à gauche de la fenêtre déplacée
    e.glisser_video(300, 150)
    px, py = e.vx - 90, e.vy + 40
    e.vers(px, py)
    e.banc.clic(2)
    e.attendre(10)
    ici = [(px - 4, py - 4, 220, 420), (1095, 578, 110, 70)]
    z, m = zone(e.montre(), e.vx, e.vy)
    k = images.numero(z, e.masque(ici), 0)
    e.ok('menu du fond ouvert : hors du menu, l\'image est juste', k >= 0, images.ecart(z, e.masque(ici)) + ' ' + e.capture('menu_fond'))
    s = e.suivre(images, 45, ici)
    e.verifier_images('sous le menu du fond', images, s, part=0, fin=False, retard=False)
    e.cliquer_titre(e.vx + 300, e.vy - 11)
    e.suivre_fin(images, [(1095, 578, 110, 70)])
    e.verifier_son('autre bureau et menus', f.echantillons)
    return e


def W66_envoyer(noyau):
    """la fenêtre vidéo envoyée sur le bureau 1 (glissée dans « Bureaux »), suivie là-bas, puis ramenée."""
    f = film_long('E.IMV', 600, 67)
    e = E3('W66', noyau, [f])
    e.demarrer_v()
    e.taper_cmd('bureaux &')
    e.attendre(60)
    images = _ouvre(e, f)
    e.suivre(images, 20)
    e.glisser_video(400, 200)                                # « Bureaux » est découvert
    a = e.suivre(images, 30)
    e.verifier_images('avant l\'envoi', images, a, part=0, fin=False, retard=False)

    def rect(bureau):                                        # le petit rectangle de la vidéo dans le carré du bureau (carrés de 101 x 60 dès (69, 86))
        return 69 + 101 * bureau + (e.vx + 320) * 100 // 1280, 86 + (e.vy + 171) * 60 // 720

    def glisser_rect(de, vers):
        x, y = rect(de)
        e.glisser(x, y, 101 * (vers - de), 0)
        e.relacher()
        e.vers(1270, 712)
        e.attendre(8)

    def aller(bureau):
        e.vers(69 + 101 * bureau + 10, 86 + 8)               # un coin vide du carré
        e.banc.clic(1)
        e.vers(1270, 712)
        e.attendre(8)
    glisser_rect(0, 1)
    e.ok('envoyée : la fenêtre n\'est plus sur le bureau 0', localiser(e.montre()) is None, e.capture('envoyee'))
    e.son_arrete('envoyée sur le bureau 1', delai=30, duree=90)
    e.ok('(banc : il restait du son)', e.son.lire() < len(f.echantillons), 'film fini avant')
    aller(1)
    e.ok('bureau 1 : la fenêtre y est', localiser(e.montre()) == (e.vx, e.vy), '%s ; %s' % (localiser(e.montre()), e.capture('bureau1')))
    e.son_reprend('sur le bureau 1')
    b = e.suivre(images, 40)
    e.verifier_images('sur le bureau 1', images, b, part=0, fin=False, retard=False)
    glisser_rect(1, 0)
    e.son_arrete('renvoyée sur le bureau 0, vue du bureau 1', delai=30, duree=60)
    aller(0)
    e.son_reprend('de retour sur le bureau 0')
    c = e.suivre(images, 40)
    e.verifier_images('ramenée', images, c, part=0, fin=False, retard=False)
    e.titre_attendu('ramenée', 'E.IMV')
    e.suivre_fin(images, rec=c)
    e.verifier_son('envoyée et ramenée', f.echantillons)
    return e


def W63_commandes(noyau):
    """cp, cat et cc pendant la lecture : images justes, un silence possible, puis la suite exacte du son."""
    f = film_long('C.IMV', 660, 63)
    gros = BV.SD8.donnees_motif(150000)
    texte = b''.join(b'ligne %04d abcdefghijklmnopqrstuvwxyz\n' % i for i in range(400))
    e = E3('W63', noyau, [f], fichiers=[('f', 'BIG.BIN', gros), ('f', 'BIG.TXT', texte)], cc=True)
    e.demarrer_v()
    images = _ouvre(e, f)
    e.suivre(images, 30)
    for cmd, attente in (('cp big.bin x.bin', 1200), ('cat big.txt', 2400), ('cc bonjour.c', 3600)):
        e.activer_terminal()
        e.efface()
        s0, t0 = e.son.lire(), e.son.trous
        r = e.cmd(cmd, max_images=attente, lignes=18)
        e.ok('%s : le Terminal rend son invite' % cmd, r.ok, str(r.lignes[-3:]))
        e.note('%s : %.0f ms de silence' % (cmd, 1000 * (e.son.trous - t0) / ECH))
        b = e.suivre(images, 30, [e.terminal_rect()])
        e.verifier_images('après %s' % cmd, images, b, part=0, fin=False, retard=True)
        if b[-1][0] < f.n - 1:
            e.ok('%s : ensuite le son et les images continuent' % cmd, e.son.lire() > s0 and b[-1][0] > b[0][0] + 5, '%d à %d' % (b[0][0], b[-1][0]))
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('avec cp, cat et cc', f.echantillons)
    e.egal('cp : la copie est juste', e.fichier('X.BIN'), gros)
    return e


def W64_une_seule(noyau):
    """une deuxième vidéo (IMV3 puis IMV2) est refusée ; rm et le remplacement du fichier en cours sont refusés."""
    f, g = film_long('N.IMV', 510, 64), film_long('M.IMV', 30, 65)
    v2 = FI.fabriquer('V2.IMV', 30)
    e = E3('W64', noyau, [f, g, v2])
    e.demarrer_v()
    images = _ouvre(e, f)
    e.suivre(images, 30)
    for nom in ('m.imv', 'v2.imv'):
        e.activer_terminal()
        e.efface()
        r = e.cmd('video %s' % nom, max_images=600)
        e.ok('deuxième vidéo %s : un message' % nom, len(r.sortie) >= 1, str(r.sortie))
        e.note('deuxième vidéo : « %s »' % ' / '.join(r.sortie[:2]))
        e.egal('deuxième vidéo %s : code 1' % nom, e.code(), 1)
        e.egal('un seul programme VIDEO', len(e.ps().get('VIDEO', [])), 1)
    for cmd in ('rm n.imv', 'cp m.imv n.imv'):
        e.activer_terminal()
        e.efface()
        r = e.cmd(cmd, max_images=900)
        e.ok('« %s » pendant la lecture : refusé avec un message' % cmd, len(r.sortie) >= 1 and e.code() not in (0, None), str(r.sortie))
        e.egal('après « %s » : le fichier est intact' % cmd, e.fichier('N.IMV'), f.octets)
    b = e.suivre(images, 30, [e.terminal_rect()])
    e.verifier_images('après les refus', images, b, part=0, fin=False, retard=False)
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('la première', f.echantillons)
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    fermer(e)
    e.activer_terminal()
    e.cmd('rm n.imv')
    e.ok('après la fermeture, « rm » marche', e.fichier('N.IMV') is None, 'N.IMV est encore là')
    e.fsck_propre()
    return e


def W65_kill(noyau):
    """kill et kill -9 pendant la lecture : fenêtre fermée, son coupé, mémoire rendue, on relance."""
    f = film_long('K.IMV', 450, 66)
    e = E3('W65', noyau, [f])
    e.demarrer_v()
    m0 = e.mem4()
    for comment in ('kill', 'kill -9'):
        images = _ouvre(e, f)
        a = e.suivre(images, 90)
        e.ok('%s : la lecture est en cours' % comment, a[-1][0] > 3 and e.son.lire() > ECH // 4, str(a[-1]))
        p = e.ps().get('VIDEO', [])
        if not e.ok('%s : VIDEO dans ps' % comment, len(p) == 1, str(p)):
            continue
        e.activer_terminal()
        e.cmd('%s %d' % (comment, p[0]), max_images=600)
        e.attendre(20)
        e.son_arrete(comment, delai=10, duree=60)
        e.ok('%s : le son est coupé avant la fin' % comment, e.son.lire() < len(f.echantillons), 'tout le son a été joué')
        e.ok('%s : la fenêtre n\'est plus là' % comment, localiser(e.montre()) is None, e.capture('kill'))
        e.sans_video(comment)
        e.rendue(comment, m0)
    images = _ouvre(e, f)
    b = e.suivre(images, 60)
    e.verifier_images('relancée après kill', images, b, part=0, fin=False, retard=False)
    e.son.lire()
    e.ok('relancée : le son est celui du début du fichier', f.echantillons.startswith(bytes(e.son.ech)) and len(e.son.ech) > ECH // 2,
         diff_octets(bytes(e.son.ech), f.echantillons[:len(e.son.ech)]))
    return e


# ------------------------------------------------------------------------------------------------ les vitesses (§4)
def _vitesse(sc, noyau, base, fab, progs=(), ko_s=None, manquees=0.0, trous=64):
    res = Res()
    f = film_converti(res, fab(), base + '.IMV', None, '--fps', '30')
    if f is None:
        return res
    e = E3(sc, noyau, [f])
    e.res[:0] = res.res
    e.demarrer_v()
    if progs:
        e.ouvrir(progs)
    if ko_s:
        e.brider(ko_s)
    images = Images3(f)
    e.taper_cmd('video %s &' % f.nom.lower())
    e.ouvrir_video(quoi=f.nom)
    rec = e.suivre_fin(images, marge=2.0)
    e.verifier_images(f.nom, images, rec, part=0, retard=False)
    if manquees is None:
        vus = {r[0] for r in rec if r[0] >= 0}
        e.note('%s : %d images sur %d jamais vues (aucune exigence dans ce cas)' % (f.nom, f.n - len(vus), f.n))
    else:
        toutes(e, f.nom, images, rec, manquees)
    e.verifier_son(f.nom, f.echantillons, trous_max=trous)
    if ko_s:
        e.ok('(banc : la bride a servi)', e.secteurs_brides[1] > 500, '%d secteurs' % e.secteurs_brides[1])
    return e


def _dur(nom, video, filtre=None):
    return lambda: lavfi(nom, video, 6, filtre=filtre)


DURES = {'MIRE6': _dur('mire6.mp4', 'testsrc2=' + T30), 'PANO6': _dur('pano6.mp4', 'testsrc2=size=1920x1080:rate=30', "crop=640:360:x='n*7':y='n*3'"),
         'MANDEL6': _dur('mandel6.mp4', 'mandelbrot=' + T30)}


def W70_seul(noyau):
    """§4 : seul à 663 Ko/s, film lourd de 6 s : 0 image manquée, son sans trou."""
    return _vitesse('W70', noyau, 'PANO6', DURES['PANO6'])


def W71_seul_mandel(noyau):
    """§4 : seul à 663 Ko/s, mandelbrot 6 s : 0 image manquée, son sans trou."""
    return _vitesse('W71', noyau, 'MANDEL6', DURES['MANDEL6'])


def W72_charge(noyau):
    """§4 : avec Lune, Vague et Horloge : au plus 5 % d'images manquées, son sans trou."""
    return _vitesse('W72', noyau, 'PANO6', DURES['PANO6'], progs=('lune', 'vague', 'horloge'), manquees=0.05)


def W73_lente(noyau):
    """§4 : seul, microSD à 494 Ko/s : son sans trou."""
    return _vitesse('W73', noyau, 'MIRE6', DURES['MIRE6'], ko_s=494, manquees=None)


# ------------------------------------------------------------------------------------------------ les formats d'avant et les autres portes
def W80_anciens(noyau):
    """IMV1 et IMV2 se lisent toujours, au pixel et au mot près, avant et après un IMV3."""
    v2 = FI.fabriquer('A.IMV', 90)
    v1 = F1.fabriquer('M.IMV', 'cga', 60)
    f3 = film_long('T.IMV', 45, 80)
    e = E3('W80', noyau, [v2, f3, v1])
    e.demarrer_v()
    m0 = e.mem4()
    jouer(e, f3, manquees=0.05)
    fermer(e)
    for f in (v2, v1):
        images = e.video(f)
        BV.lire_film(e, f, images)
        fermer(e)
    jouer(e, f3, manquees=0.05)
    fermer(e)
    e.rendue('W80', m0)
    return e


def chercher(e, texte, gras=False):
    """(x, y) de `texte` (police 8 x 16, encre noire ou blanche) sur l'écran, ou None."""
    a = e.montre()
    motif = e.police.masque(texte, gras)[:, :8 * len(texte)]
    ys, xs = np.nonzero(motif)
    for encre in (0x0000, 0xFFFF):
        m = a == encre
        h, l = motif.shape
        cand = m[ys[0]:a.shape[0] - h + ys[0] + 1, xs[0]:a.shape[1] - l + xs[0] + 1].copy()
        for yy, xx in zip(ys, xs):
            cand &= m[yy:yy + cand.shape[0], xx:xx + cand.shape[1]]
        for yy, xx in np.argwhere(cand):
            if np.array_equal(m[yy:yy + h, xx:xx + l], motif):
                return int(xx), int(yy)
    return None


def W81_portes(noyau):
    """Médias (clic et « medias NOM &») et le gestionnaire de fichiers (double clic) ouvrent un IMV3 ; « play » d'un IMV3 cite medias, code 1."""
    f = film_long('AA.IMV', 150, 81)
    e = E3('W81', noyau, [f])
    e.demarrer_v()
    e.activer_terminal()
    e.efface()
    e.son.remise()
    r = e.cmd('play aa.imv', max_images=600)
    e.ok('play AA.IMV : un message qui cite « medias »', any('medias' in l.lower() for l in r.sortie), str(r.sortie))
    e.note('play : « %s »' % ' / '.join(r.sortie[:3]))
    e.egal('play AA.IMV : code 1', e.code(), 1)
    e.ok('play : pas de fenêtre, pas de son, bureau affiché', localiser(e.montre()) is None and e.son.lire() == 0 and e.banc.etat_affichage()['w'] == 1280, e.capture('play'))
    m0 = e.mem4()
    for porte, cmd, texte in (('medias NOM &', 'medias aa.imv &', None), ('Médias', 'medias &', 'AA.IMV'), ('Fichiers', 'fichiers &', 'AA.IMV')):
        e.efface()
        e.taper_cmd(cmd)
        if texte:
            e.attendre(90)
            p = chercher(e, texte) or chercher(e, texte, True)
            if not e.ok('%s : %s est dans la liste' % (porte, texte), p is not None, e.capture('liste')):
                continue
            e.son.remise()
            e.vers(p[0] + 20, p[1] + 8)
            e.banc.clic(1)
            if porte == 'Fichiers':
                e.banc.clic(1)
            e.vers(1270, 712)
        try:
            e.ouvrir_video(quoi=porte)
        except S8.Bloque:
            continue
        images = Images3(f)
        rec = e.suivre(images, 20)
        e.titre_attendu(porte, 'AA.IMV')
        e.suivre_fin(images, rec=rec)
        e.verifier_images(porte, images, rec, part=0.8, retard=False)
        e.verifier_son(porte, f.echantillons, trous_max=64)
        e.cliquer_titre(e.vx + 100, e.vy - 11)
        fermer(e)
        for prog, places in e.ps().items():
            if prog in ('MEDIAS', 'FICHIERS', 'VIDEO'):
                for q in places:
                    e.activer_terminal()
                    e.cmd('kill %d' % q)
        e.attendre(20)
    e.rendue('après les trois portes', m0)
    return e


SCENARIOS = [W01_copie_uni, W02_degrades, W03_niveaux_quarts_bruts, W04_demi_definition, W05_decalage, W06_bornes, W07_place_partout]
SCENARIOS += [_scen_source(*s) for s in SOURCES]
SCENARIOS += [_scen_video('W%d' % (20 + i), b) for i, b in enumerate(REELLES)]
SCENARIOS += [W31_options, W32_image_complete]
SCENARIOS += [_scen_hasard(i) for i in range(10)]
SCENARIOS += [W50_regles, W51_coupures, W60_touches, W61_fenetre, W62_bureau_menu, W63_commandes, W64_une_seule, W65_kill, W66_envoyer,
              W70_seul, W71_seul_mandel, W72_charge, W73_lente, W80_anciens, W81_portes]


def main():
    global SORTIE, VIDEOS, GRAINE, FAUTE
    ap = argparse.ArgumentParser()
    ap.add_argument('--apps', default=os.path.join(IRCH, 'build', 'os'))
    ap.add_argument('--noyau', default=None)
    ap.add_argument('--medias', default=None)
    ap.add_argument('--sortie', default=SORTIE)
    ap.add_argument('--videos', default=VIDEOS)
    ap.add_argument('--graine', type=int, default=GRAINE)
    ap.add_argument('--faute', choices=('pixel', 'son', 'vecteur', 'degrade', 'titre', 'dernier', 'memoire', 'vitesse', 'budget'))
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        for f in SCENARIOS:
            print('%-32s %s' % (f.__name__, f.__doc__.split('\n')[0]))
        return 0
    choisis = [f for f in SCENARIOS if not a.noms or any(f.__name__.startswith(x) or x in f.__name__ for x in a.noms)]
    if not choisis:
        print('aucun scénario ne correspond à %s' % a.noms)
        return 2
    SORTIE, VIDEOS, GRAINE, FAUTE = os.path.abspath(a.sortie), a.videos, a.graine, a.faute
    if FAUTE == 'vecteur':
        R.vec_vrai = R.decoder_image
        R.decoder_image = lambda prec, mots, flou=None: R.vec_vrai(prec, [(-(mots[0] >> 8) & 255) << 8 | (-mots[0] & 255)] + list(mots[1:]), flou)
    if FAUTE == 'degrade':
        vrai = R.degrade
        R.degrade = lambda coins, s: vrai((coins[0], coins[2], coins[1], coins[3]), s)
    BV.regler_sorties(SORTIE)
    T.CFG['apps'] = os.path.abspath(a.apps)
    medias = a.medias or os.environ.get('IM1_MEDIAS') or next(
        (d for d in (os.path.expanduser('~/Documents/IM-1-irchystem/exemples'), os.path.join(os.environ.get('IM1_DIR', ''), 'exemples'))
         if os.path.exists(os.path.join(d, 'FILM.IMX'))), S9.MEDIAS[0])
    S9.MEDIAS[0] = os.path.abspath(medias)
    noyau = os.path.abspath(a.noyau or os.path.join(a.apps, 'IRCHYS.IMX'))
    if not BA.CA.principal_verifie():
        return 2
    print('noyau %s\nprogrammes %s\nsortie %s%s' % (noyau, T.CFG['apps'], SORTIE, '\nFAUTE VOLONTAIRE : %s' % FAUTE if FAUTE else ''), flush=True)
    BV.compiler_programmes()
    ok = tot = 0
    echecs = []
    for f in choisis:
        print('== %s : %s' % (f.__name__, f.__doc__.split('\n')[0]), flush=True)
        t = time.time()
        BV.EV.dernier = Res.dernier = None
        try:
            res = f(noyau).res
        except Exception as ex:          # noqa: BLE001  (Bloque compris : on garde les cas déjà joués)
            if not isinstance(ex, S8.Bloque):
                traceback.print_exc()
            vu = BV.EV.dernier or Res.dernier
            res = list(vu.res) if vu else []
            res.append((False, 'scénario interrompu', '%s : %s' % (type(ex).__name__, str(ex)[:300])))
            print('   ECHEC scénario interrompu -> %s' % str(ex)[:300])
        if BV.EV.dernier:
            BV.EV.dernier.jeter()
            BV.EV.dernier = None
        n = sum(1 for r in res if r[0])
        print('   -> %s : %d/%d en %.0f s' % (f.__name__, n, len(res), time.time() - t), flush=True)
        tot += len(res)
        ok += n
        echecs += ['[%s] %s : %s' % (f.__name__[:3], r[1], str(r[2])[:400]) for r in res if not r[0]]
    for t in echecs:
        print('   ECHEC %s' % t)
    print('%d/%d, ECHECS : %d' % (ok, tot, len(echecs)))
    return 1 if echecs else 0


if __name__ == '__main__':
    sys.exit(main())
