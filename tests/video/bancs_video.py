#!/usr/bin/env python3
"""bancs_video.py : les bancs de la « vidéo en fenêtre » (rapports/26_video_en_fenetre.md §4 et §7), écrits d'après le CONTRAT seul : ni apps/video.c,
ni os/noyau.c, ni os/fat.c, ni apps/medias.c n'ont été lus.

    python3 bancs_video.py [--apps DIR] [--noyau IRCHYS.IMX] [--medias DIR] [--sortie DIR] [--liste] [V01 V1 image ...]

--apps   : le dossier des programmes essayés (TERMINAL.IRX, VIDEO.IRX, MEDIAS.IRX, LUNE.IRX..., BIN/) ; défaut : build/os
--noyau  : défaut : IRCHYS.IMX du dossier --apps
--medias : GIF.IMX, PLAY.IMX, FILM.IMX (défaut : IM1_MEDIAS ou ~/Documents/IM-1-irchystem/exemples)
--sortie : images de carte, programmes compilés, captures d'écran des échecs
Un nom donné en argument garde les scénarios dont le nom commence par lui, ou qui le contiennent. Dernière ligne : « n/m, ECHECS : k ».

Carte graphique : IM1_CARTE (défaut v2lv). Outils de l'émulateur : IM1_DIR (défaut : build/v2_lignev/im1k_v2 d'IM-1-irchystem, comme lancer8r.sh).
L'émulateur sous-estime les BLIT pendant que le bureau s'affiche (contrat §2) : « aucune image en retard » ici ne prouve rien pour la vraie carte.
"""
import argparse
import os
import struct
import sys
import traceback

sys.dont_write_bytecode = True

ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
SORTIE = os.environ.get('VIDEO_SORTIE', os.path.join(os.environ.get('TMPDIR', '/tmp'), 'irchystem_video', 'sortie'))
os.environ.setdefault('IM1_CARTE', 'v2lv')
_IM1 = os.path.expanduser('~/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2')
if 'IM1_DIR' not in os.environ and os.path.isdir(_IM1):
    os.environ['IM1_DIR'] = _IM1
for d in ('terminal', 'os', 'apps'):
    sys.path.insert(0, os.path.join(IRCH, 'tests', d))
sys.path.insert(0, ICI)

import numpy as np                       # noqa: E402
import scenarios9 as S9                  # noqa: E402  (l'essai « Terminal + Médias » ; il charge aussi le banc, la carte SD et les compilateurs)
import films as FI                       # noqa: E402
import films1 as F1                      # noqa: E402

T, S8, SD8, BA, P8 = S9.T, S9.S8, S9.SD8, S9.BA, S9.T.P8
import banc6 as B6                       # noqa: E402
import banc8 as B8                       # noqa: E402
import scenarios as S5                   # noqa: E402

SEC = 25_200_000
ECH = 15750
ESPACE, ECHAP, ENTREE = 0x2C, 0x29, 0x28
VL, VH = 640, 360                        # la zone utile de la fenêtre (§4.1)
TL, TH = 610, 367                        # le cadre de la fenêtre du Terminal
RETARD_MAX = 3                           # images de retard admises entre le son et ce que l'écran montre (le contrat ne donne pas de chiffre)


def regler_sorties(d):
    """Aucun banc importé n'écrit dans le dépôt."""
    global SORTIE
    SORTIE = os.path.abspath(d)
    SD8.BUILD = S8.SORTIE = T.SORTIE = BA.BUILD = B8.BUILD = B6.BUILD = S5.SORTIE = os.path.join(SORTIE, 'cartes')
    P8.GEN = os.path.join(SORTIE, 'gen')
    T.P6.GEN = os.path.join(SORTIE, 'gen6')
    for p in (SORTIE, SD8.BUILD, P8.GEN, T.P6.GEN):
        os.makedirs(p, exist_ok=True)


MES_PROGS = ('PRIO', 'TICK', 'COUVRE', 'BUR', 'OPS')


def compiler_programmes():
    T.P6.tout_compiler()                  # BONJOUR.IRX et BONJOUR.C
    P8.compiler('API8', P8.source_api8(False))      # la carte du banc du Terminal l'exige ; il n'est pas lancé
    P8.compiler('FENETR2', open(os.path.join(P8.SRC, 'FENETR2.c')).read())
    commun = open(os.path.join(ICI, 'c', 'commun.h')).read()
    out = {}
    for n in MES_PROGS:
        src = open(os.path.join(ICI, 'c', n + '.c')).read().replace('#include "commun.h"\n', commun)
        out[n] = P8.compiler(n, src)
    return out


def octets(p):
    with open(p, 'rb') as fh:
        return fh.read()


_FILMS = {}


def film(nom, n=90, **kw):
    cle = (nom, n, tuple(sorted(kw.items())))
    if cle not in _FILMS:
        _FILMS[cle] = FI.fabriquer(nom, n, **kw)
    return _FILMS[cle]


def reel(nom):
    if nom not in _FILMS:
        _FILMS[nom] = FI.reel(nom)
    return _FILMS[nom]


def premier_cluster(img, chemin):
    """(haut, bas) du premier cluster d'un fichier, lu dans l'image FAT32 (noms 8.3)."""
    with open(img, 'rb') as f:
        d = f.read()
    spc, res, nf = d[13], struct.unpack_from('<H', d, 14)[0], d[16]
    fatlen, racine = struct.unpack_from('<I', d, 36)[0], struct.unpack_from('<I', d, 44)[0]
    fat = res * 512
    data = (res + nf * fatlen) * 512

    def chaine(c):
        while 2 <= c < 0x0FFFFFF8:
            yield d[data + (c - 2) * spc * 512:data + (c - 1) * spc * 512]
            c = struct.unpack_from('<I', d, fat + 4 * c)[0] & 0x0FFFFFFF
    c = racine
    for partie in chemin.upper().split('/'):
        base, _, ext = partie.partition('.')
        cle = (base.ljust(8) + ext.ljust(3)).encode('latin-1')
        rep = b''.join(chaine(c))
        for o in range(0, len(rep), 32):
            if rep[o:o + 11] == cle and rep[o + 11] != 0x0F:
                c = struct.unpack_from('<H', rep, o + 20)[0] << 16 | struct.unpack_from('<H', rep, o + 26)[0]
                break
        else:
            raise KeyError(chemin)
    return c >> 16, c & 0xFFFF


def png(nom, a565):
    from PIL import Image
    a = a565.astype(np.uint32)
    r, v, b = a >> 11, a >> 5 & 63, a & 31
    p = os.path.join(SORTIE, nom + '.png')
    Image.fromarray(np.stack([r << 3 | r >> 2, v << 2 | v >> 4, b << 3 | b >> 2], -1).astype(np.uint8)).save(p)
    return p


# ------------------------------------------------------------------------------------------------ l'écran, le son
def ecran_vite(banc):
    """L'image F16 montrée (RGB565), lue dans la mémoire de la carte : la même que vers565(banc.ecran()), en bien plus rapide."""
    g = banc.gfx
    t = banc.cpu.cycles
    g._engine(t)
    st = g.display_state(t)
    disp, bh, bl, w, h = st[:5]
    if disp & 3 != 1:
        return None
    return np.frombuffer(g._flat, np.uint16, count=w * h, offset=2 * ((bh & 0x3F) << 16 | bl)).reshape(h, w)


def localiser(a):
    """Le trait noir de 642 x 362 qui entoure la zone utile d'une fenêtre de 640 x 360 (cadre de maquettes/bureau.py) -> (x, y) de la zone utile, ou None.
    Seulement pour une fenêtre entièrement visible."""
    noir = a == 0
    c = np.zeros((a.shape[0], a.shape[1] + 1), np.int32)
    np.cumsum(noir, axis=1, out=c[:, 1:], dtype=np.int32)
    plein = (c[:, 642:] - c[:, :-642]) == 642
    for y, x in np.argwhere(plein):
        if y + 361 < a.shape[0] and plein[y + 361, x] and noir[y:y + 362, x].all() and noir[y:y + 362, x + 641].all():
            return int(x) + 1, int(y) + 1
    return None


def zone(a, vx, vy):
    """(la zone utile 360 x 640, ce qui en est sur l'écran)."""
    z = np.zeros((VH, VL), np.uint16)
    m = np.zeros((VH, VL), bool)
    if a is None:                        # la carte n'affiche pas le bureau (un plein écran en cours) : rien n'est visible
        return z, m
    x0, y0, x1, y1 = max(vx, 0), max(vy, 0), min(vx + VL, a.shape[1]), min(vy + VH, a.shape[0])
    if x1 > x0 and y1 > y0:
        z[y0 - vy:y1 - vy, x0 - vx:x1 - vx] = a[y0:y1, x0:x1]
        m[y0 - vy:y1 - vy, x0 - vx:x1 - vx] = True
    return z, m


def cacher_rect(m, vx, vy, x, y, l, h):
    """Retire du masque de la zone utile le rectangle (x, y, l, h) de l'écran."""
    x0, y0 = max(x - vx, 0), max(y - vy, 0)
    x1, y1 = max(min(x + l - vx, VL), 0), max(min(y + h - vy, VH), 0)
    m[y0:y1, x0:x1] = False


def double(ref):
    return ref[:180].repeat(2, 0).repeat(2, 1)


def _contenus(refs):
    """Un numéro par contenu : deux images identiques ne se distinguent pas à l'écran."""
    d = {}
    return [d.setdefault(r.tobytes(), len(d)) for r in refs]


class Images:
    """Retrouve quelle image du film est montrée, au pixel près."""
    comment = 'agrandie 2 x 2'

    def __init__(self, f):
        self.f = f
        self.ids = _contenus(f.refs)
        self.table = {}
        for k, r in enumerate(f.refs):
            self.table.setdefault(r[:180].tobytes(), []).append(k)

    def candidats(self, z, m):
        if m.all():
            p = z[::2, ::2]
            if not np.array_equal(p.repeat(2, 0).repeat(2, 1), z):
                return []
            return self.table.get(p.tobytes(), [])
        idx = np.flatnonzero(m)
        if len(idx) < 64:
            return []
        s = idx[::max(1, len(idx) // 400)]
        ys, xs, v = s // VL, s % VL, z.ravel()[s]
        return [k for k, r in enumerate(self.f.refs) if np.array_equal(r[ys // 2, xs // 2], v) and np.array_equal(double(r)[m], z[m])]

    def numero(self, z, m, apres=0):
        """Le premier numéro >= apres qui colle, sinon le premier ; -1 si aucune image du film."""
        c = self.candidats(z, m)
        return -1 if not c else next((k for k in c if k >= apres), c[0])

    def ecart(self, z, m):
        """Pour un message : l'image la plus proche et le nombre de pixels différents."""
        n, k = min((int((double(r)[m] != z[m]).sum()), k) for k, r in enumerate(self.f.refs))
        return 'image la plus proche : %d, %d pixels différents sur %d' % (k, n, int(m.sum()))


class Images1(Images):
    """IMV1 (§4.6) : 256 x 144 sur 640 x 360 (x 2,5) ou 256 x 192 sur 480 x 360 au milieu (x 1,875), bandes noires, plus proche voisin :
    le pixel d'écran x montre le pixel (x + 0,5) / échelle du fichier ; à la frontière exacte, l'un ou l'autre."""
    comment = 'agrandie au plus proche voisin, bandes noires comprises'

    def __init__(self, f):
        self.f = f
        self.ids = _contenus(f.refs)
        self.pile = np.stack(f.refs)
        num, den = (5, 2) if f.h == 144 else (15, 8)
        self.larg = 256 * num // den
        self.gauche = (VL - self.larg) // 2

        def axe(n, haut):
            t = (2 * np.arange(n) + 1) * den
            i1 = t // (2 * num)
            return np.maximum(i1 - (t % (2 * num) == 0), 0), np.minimum(i1, haut - 1), t % (2 * num) != 0
        self.x0, self.x1, ex = axe(self.larg, 256)
        self.y0, self.y1, ey = axe(VH, f.h)
        self.exacte = np.zeros((VH, VL), bool)
        self.exacte[:, self.gauche:self.gauche + self.larg] = ey[:, None] & ex[None, :]

    def _faux(self, k, z):
        """Les pixels de la zone utile qui ne sont pas ceux de l'image k."""
        r, g, d = self.f.refs[k], self.gauche, self.gauche + self.larg
        juste = z == 0
        c = z[:, g:d]
        ok = np.zeros(c.shape, bool)
        for y in (self.y0, self.y1):
            for x in (self.x0, self.x1):
                ok |= c == r[y[:, None], x[None, :]]
        juste[:, g:d] = ok
        return ~juste

    def candidats(self, z, m):
        idx = np.flatnonzero(m & self.exacte)
        if len(idx) < 64:
            return []
        s = idx[::max(1, len(idx) // 700)]
        ys, xs, v = s // VL, s % VL - self.gauche, z.ravel()[s]
        c = np.flatnonzero((self.pile[:, self.y1[ys], self.x1[xs]] == v).all(1))
        out, vus = [], {}
        for k in c.tolist():
            i = self.ids[k]
            if i not in vus:
                vus[i] = not (self._faux(k, z) & m).any()
            if vus[i]:
                out.append(k)
        return out

    def ecart(self, z, m):
        n, k = min((int((self._faux(k, z) & m).sum()), k) for k in range(self.f.n))
        bandes = m.copy()
        bandes[:, self.gauche:self.gauche + self.larg] = False
        return 'image la plus proche : %d, %d pixels différents sur %d (dont %d dans les bandes noires)' % (k, n, int(m.sum()), int((z[bandes] != 0).sum()))


def images_de(f):
    return Images1(f) if getattr(f, 'v1', False) else Images(f)


class Son:
    """Les échantillons joués (cpu.audio_out sans les None) et les trous (None entre deux échantillons)."""

    def __init__(self, cpu):
        self.cpu = cpu
        self.remise()

    def remise(self):
        self.cpu.audio_update()
        self.cpu.audio_out.clear()
        self.i = 0
        self.ech = bytearray()
        self.premier = self.dernier = None
        self.trous = self.attente = 0

    def lire(self):
        self.cpu.audio_update()
        a = self.cpu.audio_out
        for j in range(self.i, len(a)):
            t, s = a[j]
            if s is None:
                if self.premier is not None:
                    self.attente += 1
            else:
                if self.premier is None:
                    self.premier = t
                self.dernier = t
                self.trous += self.attente
                self.attente = 0
                self.ech.append(s)
        self.i = len(a)
        return len(self.ech)


def diff_octets(vu, att):
    """'' si vu == att, sinon ce qui était attendu et ce qui a été vu."""
    if bytes(vu) == bytes(att):
        return ''
    a, b = np.frombuffer(bytes(vu), np.uint8), np.frombuffer(bytes(att), np.uint8)
    n = min(len(a), len(b))
    d = np.flatnonzero(a[:n] != b[:n])
    i = int(d[0]) if len(d) else n
    ou = bytes(att).find(bytes(vu[i:i + 16])) if len(vu) >= i + 16 else -1
    return ('attendu %d échantillons, vu %d ; premier écart à l\'échantillon %d (mot %d) : attendu %s, vu %s%s'
            % (len(att), len(vu), i, i // 2, bytes(att[i:i + 8]).hex(), bytes(vu[i:i + 8]).hex(),
               ' (ce qui est vu là est à la position %d du fichier)' % ou if ou >= 0 else ''))


# ------------------------------------------------------------------------------------------------ les titres
class Police:
    def __init__(self):
        self.p = S9.GM.load_font(os.path.join(BA.IM1, 'font_ref.hex'))

    def glyphe(self, c, gras):
        g = np.array([[self.p[16 * c + y] >> (7 - x) & 1 for x in range(8)] + [0] for y in range(16)], bool)
        if gras:
            g[:, 1:] |= g[:, :-1].copy()
        return g

    def masque(self, s, gras):
        m = np.zeros((16, 8 * len(s) + 1), bool)
        for i, c in enumerate(s.encode('latin-1')):
            m[:, 8 * i:8 * i + 9] |= self.glyphe(c, gras)
        return m

    def lire(self, a, vx, vy, l=VL, xmax=None):
        """Le titre écrit dans la barre d'une fenêtre de zone utile l (centré, police 8 x 16, gras si active) ; None s'il ne se lit pas.
        xmax : à partir de cette colonne de l'écran une autre fenêtre recouvre la barre ; on ne la regarde pas (le titre doit tenir avant)."""
        large = (l + 11) & ~1
        cx, cy = vx - 5, vy - 22
        if cy < 0 or cx + 23 < 0 or cx + large - 13 > a.shape[1]:
            return None
        fin = cx + large - 13 if xmax is None else min(cx + large - 13, xmax)
        bande = a[cy + 3:cy + 19, cx + 23:fin] == 0
        for gras in (True, False):
            g = {c: self.glyphe(c, gras) for c in range(32, 127)}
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


# ------------------------------------------------------------------------------------------------ l'essai
class EV(S9.EssaiM):
    """Une carte SD neuve avec le Terminal (à droite de l'écran), les films, les programmes des bancs, et les programmes essayés."""

    def __init__(self, nom, noyau, films=(), fichiers=(), cc=False):
        mes = [('f', n + '.IRX', octets(os.path.join(P8.GEN, n + '.IRX'))) for n in MES_PROGS]
        plus = [('f', f.nom, f.octets) for f in films] + list(fichiers)
        if cc:
            plus += [('f', 'CC.IMX', octets(os.path.join(IRCH, 'build', 'cc_im1.imx'))), ('f', 'AS.IMX', octets(os.path.join(IRCH, 'build', 'as_im1.imx'))),
                     ('f', 'BONJOUR.C', octets(os.path.join(T.P6.GEN, 'BONJOUR.C')))]
            plus += [('f', f.upper(), octets(os.path.join(IRCH, 'lib', f))) for f in sorted(os.listdir(os.path.join(IRCH, 'lib')))
                     if os.path.isfile(os.path.join(IRCH, 'lib', f))]
        super().__init__(nom, noyau, mes + plus)
        self.police = Police()
        self.son = Son(self.banc.cpu)
        self.vx = self.vy = None

    def demarrer_v(self):
        self.boot_t()
        self.deplacer_terminal(628, 0)                 # à droite : son titre reste cliquable quand la vidéo est à sa place de cascade
        self.son.remise()

    # ---- le temps et l'écran ----
    def montre(self):
        return ecran_vite(self.banc)

    def attendre(self, n):
        for _ in range(n):
            self.banc.images(1)
            self.son.lire()

    def capture(self, nom):
        a = self.montre()
        return png('%s_%s' % (self.nom, nom), a) if a is not None else '(pas d\'image F16)'

    def titre_lu(self, sous_terminal=False):
        a = self.montre()
        xmax = self.x0 - 5 if sous_terminal else None
        return None if a is None or self.vx is None else self.police.lire(a, self.vx, self.vy, xmax=xmax)

    def titre_est(self, quoi, attendu, sous_terminal=False):
        """sous_terminal : le Terminal, passé devant, recouvre la droite de la barre de titre."""
        t = self.titre_lu(sous_terminal)
        return self.ok('%s : titre « %s »' % (quoi, attendu), t == attendu, 'attendu « %s », vu %r (capture %s)' % (attendu, t, '' if t == attendu else self.capture('titre')))

    def masque(self, couvrants=()):
        """Le masque de la zone utile : ce qui est sur l'écran, sans le pointeur ni les rectangles `couvrants` (x, y, l, h)."""
        _, m = zone(self.montre(), self.vx, self.vy)
        if self.p:
            cacher_rect(m, self.vx, self.vy, self.p[0], self.p[1], 12, 18)
        for r in couvrants:
            cacher_rect(m, self.vx, self.vy, *r)
        return m

    def terminal_rect(self):
        return (self.x0 - 5, self.y0 - 22, TL, TH)

    # ---- lancer ----
    def taper_cmd(self, cmd, remise_son=True):
        self.activer_terminal()
        self.efface()
        self.taper_t(cmd)
        if remise_son:
            self.son.remise()
        self.entree_t()

    def ouvrir_video(self, max_images=600, quoi='la vidéo'):
        """Attend qu'une fenêtre de 640 x 360 paraisse ; note sa place."""
        for k in range(max_images):
            a = self.montre()
            p = localiser(a) if a is not None and k % 3 == 0 else None
            if p:
                self.vx, self.vy = p
                return self.ok('%s : une fenêtre de 640 x 360 paraît' % quoi, True)
            self.banc.images(1)
            self.son.lire()
        self.ok('%s : une fenêtre de 640 x 360 paraît' % quoi, False, 'aucun contour de 642 x 362 en %d images ; UART %r ; capture %s'
                % (max_images, self.banc.uart()[-200:], self.capture('sans_fenetre')))
        raise S8.Bloque('pas de fenêtre vidéo')

    def video(self, f, cmd=None):
        self.taper_cmd(cmd or 'video %s &' % f.nom.lower())
        self.ouvrir_video(quoi=f.nom)
        return images_de(f)

    # ---- enregistrer ----
    def suivre(self, images, n, couvrants=(), stop=None, rec=None):
        """n balayages : à chaque fois (numéro d'image ou -1, échantillons joués, cycle). stop(rec) -> True arrête."""
        rec = [] if rec is None else rec
        m = self.masque(couvrants)
        for i in range(n):
            self.banc.images(1)
            ns = self.son.lire()
            a = self.montre()                                 # None : la carte n'affiche pas le bureau
            av = max([r[0] for r in rec[-4:]] + [0])
            k = -1 if a is None else images.numero(zone(a, self.vx, self.vy)[0], m, av)
            rec.append((k, ns, self.banc.cpu.cycles))
            if stop and stop(rec):
                break
        return rec

    def suivre_fin(self, images, couvrants=(), rec=None, apres=30, marge=1.6):
        """Jusqu'à la dernière image et tout le son, puis `apres` balayages de plus."""
        f = images.f
        total = len(f.echantillons)
        fini = [0]

        def stop(r):
            if r[-1][0] >= 0 and images.ids[r[-1][0]] == images.ids[f.n - 1] and self.son.lire() >= total:
                fini[0] += 1
            return fini[0] >= apres
        return self.suivre(images, int(f.duree * 60 * marge) + 420, couvrants, stop, rec)

    # ---- vérifier ----
    def verifier_images(self, quoi, images, rec, part=0.95, retard=True, fin=True):
        f = images.f
        debut = next((i for i, r in enumerate(rec) if r[0] >= 0), None)
        if debut is None:
            z, _ = zone(self.montre(), self.vx, self.vy)
            self.ok('%s : la fenêtre montre des images du film' % quoi, False, '%d captures, aucune égale à une image agrandie 2 x 2 ; %s ; capture %s'
                    % (len(rec), images.ecart(z, self.masque()), self.capture('images')))
            return
        v = [r[0] for r in rec[debut:]]
        faux = [i for i, k in enumerate(v) if k < 0]
        self.ok('%s : après la première image, chaque capture est au pixel près une image du film %s' % (quoi, images.comment), not faux,
                '%d captures fausses sur %d (les premières : %s) ; capture %s' % (len(faux), len(v), faux[:5], self.capture('images') if faux else ''))
        bons = [k for k in v if k >= 0]
        recul = [(a, b) for a, b in zip(bons, bons[1:]) if b < a]
        self.ok('%s : les images avancent dans l\'ordre' % quoi, not recul, 'retours en arrière (avant, après) : %s' % recul[:5])
        if fin:
            self.ok('%s : à la fin, la dernière image' % quoi, v[-1] >= 0 and images.ids[v[-1]] == images.ids[f.n - 1], 'attendu %d, vu %d' % (f.n - 1, v[-1]))
        if part:
            d, t = len({images.ids[k] for k in bons}), len(set(images.ids))
            self.ok('%s : au moins %d %% des images montrées' % (quoi, part * 100), d >= part * t - 1, 'attendu >= %d sur %d (différentes), vu %d' % (int(part * t), t, d))
        if retard and f.son:
            memes = {}
            for k, i in enumerate(images.ids):
                memes.setdefault(i, []).append(k)
            ecarts = [min((f.due(ns) - j for j in memes[images.ids[k]]), key=abs) for k, ns, _ in rec[debut:] if 0 <= k < f.n - 1 and 0 < ns < len(f.echantillons)]
            if ecarts:
                hist = {e: ecarts.count(e) for e in sorted(set(ecarts))}
                hors = sum(n for e, n in hist.items() if not -1 <= e <= RETARD_MAX)
                self.ok('%s : décalage image / son entre -1 et %d images' % (quoi, RETARD_MAX), hors <= len(ecarts) * 0.02,
                        'image due - image vue, {écart: captures} = %s' % hist)
                self.note('%s : image due - image vue = %s' % (quoi, hist))
            else:
                self.ok('%s : du son joue pendant les images' % quoi, False, 'aucune capture avec du son en cours')

    def verifier_son(self, quoi, attendu, trous_max=None, entier=True):
        self.son.lire()
        vu = bytes(self.son.ech)
        att = bytes(attendu) if entier else bytes(attendu[:len(vu)])
        d = diff_octets(vu, att)
        self.ok('%s : les mots de son sont ceux du fichier, tous, dans l\'ordre, une fois' % quoi, not d, d)
        if trous_max is not None:
            self.ok('%s : pas de coupure du son (au plus %d échantillons de silence)' % (quoi, trous_max), self.son.trous <= trous_max,
                    '%d échantillons de silence (%.0f ms) au milieu du son' % (self.son.trous, 1000 * self.son.trous / ECH))
        elif self.son.trous:
            self.note('%s : %.0f ms de silence au total au milieu du son' % (quoi, 1000 * self.son.trous / ECH))

    def son_arrete(self, quoi, delai=30, duree=90):
        """Après `delai` balayages, plus un échantillon ne sort pendant `duree`."""
        self.attendre(delai)
        n = self.son.lire()
        self.attendre(duree)
        return self.ok('%s : le son s\'arrête' % quoi, self.son.lire() == n, 'attendu 0 échantillon de plus en %.1f s, vu %d' % (duree / 60, self.son.lire() - n))

    def son_reprend(self, quoi, delai=90):
        n = self.son.lire()
        self.attendre(delai)
        return self.ok('%s : le son repart' % quoi, self.son.lire() > n + ECH // 4, 'attendu des échantillons de plus en %.1f s, vu %d' % (delai / 60, self.son.lire() - n))

    # ---- les programmes, la mémoire ----
    def ps(self):
        """{NOM: [places]} d'après « ps »."""
        self.activer_terminal()
        self.efface()
        out = {}
        for l in self.cmd('ps', lignes=10).sortie:
            m = l.replace('*', ' ').split()          # « * » marque le programme de la fenêtre active
            if len(m) > 1 and m[0].isdigit():
                nom = next((x for x in m[1:] if '.IRX' in x), m[1])
                out.setdefault(nom.replace('.IRX', ''), []).append(int(m[0]))
        return out

    def sans_video(self, quoi):
        p = self.ps()
        self.ok('%s : plus de programme VIDEO' % quoi, bool(p) and 'VIDEO' not in p, 'ps : %s' % p)

    def fermer_au_menu(self):
        cx, cy = self.vx - 5, self.vy - 22
        self.vers(cx + 14, cy + 11)
        self.banc.clic(1)
        self.banc.images(6)
        self.vers(cx + 45, cy + 44)
        self.banc.clic(1)
        self.vers(1270, 712)
        self.attendre(20)

    def glisser_video(self, dx, dy):
        self.glisser(self.vx + 100, self.vy - 11, dx, dy)
        self.relacher()
        self.son.lire()
        self.vers(1270, 712)
        self.vx, self.vy = self.vx + dx, self.vy + dy
        self.attendre(8)

    def cliquer_titre(self, x, y):
        self.vers(x, y)
        self.banc.clic(1)
        self.vers(1270, 712)
        self.attendre(4)

    def fsck_propre(self):
        code, txt = SD8.fsck(self.banc.carte_finale())
        self.ok('fsck.fat -n : carte propre', code == 0, 'code %d : %s' % (code, txt[-400:]))


def lire_film(e, f, images, retard=True, part=0.95, trous=64, titre=True):
    """La lecture complète, bureau calme : titre, images, son, durée."""
    rec = e.suivre(images, 40)
    if titre:
        e.titre_est('%s pendant la lecture' % f.nom, f.nom)
    e.suivre_fin(images, rec=rec)
    e.verifier_images(f.nom, images, rec, part=part, retard=retard)
    if f.son:
        e.verifier_son(f.nom, f.echantillons, trous_max=trous)
        if e.son.premier is not None:
            d, att = (e.son.dernier - e.son.premier) / SEC, len(f.echantillons) / ECH
            e.ok('%s : durée juste' % f.nom, abs(d - att) <= 0.02 * att + 0.02, 'attendu %.2f s, vu %.2f s du premier au dernier échantillon' % (att, d))
    if titre:
        e.titre_est('%s à la fin' % f.nom, '%s (fini)' % f.nom)
    return rec


# ================================================================================================ les scénarios
def V01_image_titre_fin(noyau):
    """image exacte (2 x 2), ordre, dernière image qui reste, titre, rien sous la zone utile."""
    f = film('A.IMV', 90)
    e = EV('V01', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    lire_film(e, f, images)
    a = e.montre()
    bas = a[e.vy + VH, e.vx - 1:e.vx + VL + 1]
    e.ok('la zone utile fait 360 lignes : le trait noir du cadre est juste dessous (les lignes 180 à 183 ne se voient pas)', bool((bas == 0).all()),
         'attendu 642 pixels noirs en y = %d, vu %d' % (e.vy + VH, int((bas == 0).sum())))
    n = e.son.lire()
    e.attendre(120)
    z, m = zone(e.montre(), e.vx, e.vy)
    e.ok('2 s après la fin : la dernière image reste, plus de son', images.numero(z, m, f.n - 1) == f.n - 1 and e.son.lire() == n,
         'image vue %d (attendu %d), %d échantillons de plus' % (images.numero(z, m), f.n - 1, e.son.lire() - n))
    e.ok('file de son jamais débordée', e.banc.cpu.aud_ovf == 0, 'aud_ovf = 1')
    return e


def V02_vitesse_30(noyau):
    """8 s à 30 images/s, bureau calme : durée, images montrées, son sans coupure, décalage."""
    f = film('D.IMV', 240, graine=2)
    e = EV('V02', noyau, [f])
    e.demarrer_v()
    lire_film(e, f, e.video(f))
    return e


def V03_vitesse_24(noyau):
    """8 s à 24 images/s."""
    f = film('C24.IMV', 192, fps=24, graine=3)
    e = EV('V03', noyau, [f])
    e.demarrer_v()
    lire_film(e, f, e.video(f))
    return e


def V04_sans_son(noyau):
    """un film sans son : images et durée (le contrat dit « horloge : le son » et rien pour ce cas)."""
    f = film('MUET.IMV', 150, son=False, graine=4)
    e = EV('V04', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    rec = e.suivre_fin(images, apres=30, marge=2.0)
    e.verifier_images(f.nom, images, rec, part=0.9, retard=False)
    vus = [(k, c) for k, _, c in rec if k >= 0]
    fin = next((c for k, c in vus if k == f.n - 1), None)
    if fin and vus:
        k0, c0 = vus[0]
        d, att = (fin - c0) / SEC, (f.n - 1 - k0) / f.fps
        e.ok('%s : durée juste (à 15 %% près)' % f.nom, abs(d - att) <= 0.15 * att, 'attendu %.2f s de l\'image %d à la dernière, vu %.2f s' % (att, k0, d))
    e.son.lire()
    autres = set(e.son.ech) - {0x80}
    e.ok('aucun son (au plus du silence 0x80)', not autres, '%d échantillons, valeurs %s' % (len(e.son.ech), sorted(autres)[:8]))
    e.titre_est('à la fin', 'MUET.IMV (fini)')
    return e


def V05_vrais_films(noyau):
    """JAMI44.IMV puis TETO10.IMV (10 s chacun) : images, son, durée."""
    a, b = reel('JAMI44.IMV'), reel('TETO10.IMV')
    e = EV('V05', noyau, [a, b])
    e.demarrer_v()
    for i, f in enumerate((a, b)):
        images = e.video(f)
        lire_film(e, f, images, part=0.9)
        if not i:
            e.banc.touche(ECHAP)
            e.attendre(30)
    return e


def V06_espace(noyau):
    """Espace : pause (son et image arrêtés, titre), reprise au même mot de son et à la même image."""
    f = film('E.IMV', 210, graine=6)
    e = EV('V06', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    rec = e.suivre(images, 90)
    for tour in (1, 2):
        e.banc.touche(ESPACE)
        e.son_arrete('pause %d' % tour, delai=20, duree=10)
        p = e.suivre(images, 60)
        n0 = e.son.lire()
        e.ok('pause %d : image immobile et juste' % tour, len({r[0] for r in p}) == 1 and p[0][0] >= 0, 'images vues : %s' % sorted({r[0] for r in p}))
        e.ok('pause %d : pas un échantillon de plus' % tour, e.son.lire() == n0 and p[0][1] == n0, 'de %d à %d' % (p[0][1], e.son.lire()))
        e.titre_est('pause %d' % tour, 'E.IMV (pause)')
        e.banc.touche(ESPACE)
        r = e.suivre(images, 45)
        e.ok('pause %d : reprise à la même image' % tour, bool(r) and all(x[0] < 0 or x[0] >= p[0][0] for x in r) and r[0][0] <= p[0][0] + 3,
             'en pause %d ; après : %s' % (p[0][0], [x[0] for x in r[:8]]))
        e.titre_est('reprise %d' % tour, 'E.IMV')
        rec += r
    e.suivre_fin(images, rec=rec)
    e.verifier_images('avec deux pauses', images, rec, part=0.9, retard=False)
    e.verifier_son('avec deux pauses', f.echantillons)
    return e


def V07_reprise_du_debut(noyau):
    """à la fin, Espace repart du début : le son du fichier deux fois de suite."""
    f = film('A.IMV', 90)
    e = EV('V07', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    e.suivre_fin(images)
    e.verifier_son('premier passage', f.echantillons)
    e.banc.touche(ESPACE)
    rec = e.suivre(images, 30)
    vus = [r[0] for r in rec if r[0] >= 0]
    e.ok('Espace à la fin : on repart des premières images', any(k < 20 for k in vus), 'images vues : %s' % vus[:12])
    e.titre_est('pendant le second passage', 'A.IMV')
    rec2 = e.suivre(images, int(f.duree * 96) + 300, stop=lambda r: r[-1][0] == f.n - 1 and e.son.lire() >= 2 * len(f.echantillons))
    e.attendre(30)
    e.ok('second passage : jusqu\'à la dernière image', bool(rec2) and rec2[-1][0] == f.n - 1, 'vu %s' % (rec2[-1][0] if rec2 else None))
    e.verifier_son('les deux passages', f.echantillons * 2)
    e.titre_est('à la seconde fin', 'A.IMV (fini)')
    return e


def _fermeture(nom, noyau, fermer):
    f = film('E.IMV', 210, graine=6)
    e = EV(nom, noyau, [f])
    e.demarrer_v()
    e.activer_terminal()
    m0 = e.mem()
    images = e.video(f)
    e.suivre(images, 60)
    fermer(e)
    a = e.montre()
    z, m = zone(a, e.vx, e.vy)
    e.ok('la fenêtre n\'est plus à l\'écran', images.numero(z, m) < 0 and localiser(a) is None, 'capture %s' % e.capture('ferme'))
    n = e.son.lire()
    e.ok('le son s\'arrête tout de suite', n < len(f.echantillons) // 2, '%d échantillons joués sur %d' % (n, len(f.echantillons)))
    e.son_arrete('après la fermeture', delai=20)
    e.sans_video('après la fermeture')
    m1 = e.mem()
    e.egal('places, fenêtres et mémoire graphique rendues (« mem »)', m1[:4], m0[:4])
    images = e.video(f)
    e.suivre_fin(images)
    d = diff_octets(e.son.ech, f.echantillons)
    e.ok('relancée après fermeture : le son du fichier, depuis le début, entier', not d, d)
    e.titre_est('relancée', 'E.IMV (fini)')
    return e


def V08_echap(noyau):
    """Échap : la fenêtre se ferme, le son s'arrête, la mémoire est rendue, on peut relancer."""
    def fermer(e):
        e.banc.touche(ECHAP)
        e.attendre(20)
    return _fermeture('V08', noyau, fermer)


def V09_fermer(noyau):
    """« Fermer » du menu de la fenêtre : comme Échap."""
    return _fermeture('V09', noyau, EV.fermer_au_menu)


def V10_plein_ecran(noyau):
    """F : plein écran depuis le début ; au retour, pause là où elle en était ; Espace reprend sans rien perdre."""
    f = film('F.IMV', 300, graine=8)
    e = EV('V10', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    e.suivre(images, 120)
    e.banc.touche(BA.hid_lettre('f'))
    plein = False
    for _ in range(300):
        e.attendre(1)
        if e.banc.etat_affichage()['w'] == 640:
            plein = True
            break
    if not e.ok('F : plein écran (640 x 360 doublé)', plein, str(e.banc.etat_affichage())):
        return e
    e.attendre(120)
    e.banc.touche(ESPACE)                                   # une touche arrête FILM.IMX
    retour = False
    for _ in range(300):
        e.attendre(1)
        if e.banc.etat_affichage()['w'] == 1280:
            retour = True
            break
    if not e.ok('une touche : le bureau revient', retour, str(e.banc.etat_affichage())):
        return e
    e.attendre(30)
    tout = bytes(e.son.ech)
    i = tout.find(f.echantillons[:64], 64)                  # où FILM.IMX a commencé
    e.ok('le plein écran joue depuis le début du fichier', i > 0 and diff_octets(tout[i:i + ECH], f.echantillons[:ECH]) == '',
         'le début du fichier n\'est pas rejoué après F (%d échantillons en tout)' % len(tout))
    if i < 0:
        return e
    e.ok('avant F : le son du fichier', tout[:i] == f.echantillons[:i], diff_octets(tout[:i], f.echantillons[:i]))
    p = e.suivre(images, 60)
    due = f.due(i)
    e.ok('au retour : image immobile, là où elle en était', len({r[0] for r in p}) == 1 and abs(p[0][0] - due) <= 8,
         'images vues %s, attendu environ %d' % (sorted({r[0] for r in p}), due))
    e.titre_est('au retour', 'F.IMV (pause)')
    e.son_arrete('au retour', delai=1, duree=60)
    q = e.son.lire()
    e.banc.touche(ESPACE)
    e.suivre_fin(images)
    e.son.lire()
    reste = bytes(e.son.ech[q:])
    s = f.echantillons.find(reste[:64]) if len(reste) >= 64 else -1
    e.ok('Espace : la suite du son jusqu\'à la fin', s >= 0 and reste == f.echantillons[s:], 'repris à %d : %s' % (s, diff_octets(reste, f.echantillons[s:] if s >= 0 else f.echantillons)))
    e.ok('aucun mot perdu au passage en plein écran', 0 <= s <= i, 'joués dans la fenêtre avant F : %d échantillons ; reprise à l\'échantillon %d' % (i, s))
    if 0 <= s < i:
        e.note('%d échantillons rejoués après le plein écran (le contrat dit « une seule fois »)' % (i - s))
    return e


def V11_fenetre_glissee(noyau):
    """la fenêtre glissée pendant la lecture, puis à moitié hors de l'écran : images exactes à la nouvelle place, son complet."""
    f = film('G.IMV', 420, graine=9)
    e = EV('V11', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    a = e.suivre(images, 60)
    e.glisser_video(-60, 250)
    b = e.suivre(images, 90)
    e.verifier_images('avant le glissement', images, a, part=0, fin=False)
    e.verifier_images('déplacée de (-60, +250)', images, b, part=0, fin=False, retard=False)
    e.ok('après le glissement, la lecture avance', b[-1][0] > b[0][0] + 20, 'de %d à %d' % (b[0][0], b[-1][0]))
    e.glisser_video(900, 100)                               # à droite et en bas : seul un coin reste à l'écran
    m = e.masque()
    e.ok('le banc voit la fenêtre à moitié hors de l\'écran', 0 < m.sum() < m.size // 2, '%d pixels visibles' % m.sum())
    c = e.suivre(images, 90)
    e.verifier_images('à moitié hors de l\'écran', images, c, part=0, fin=False, retard=False)
    e.ok('hors de l\'écran en partie : la lecture continue', c[-1][0] > c[0][0] + 20, 'de %d à %d' % (c[0][0], c[-1][0]))
    e.suivre_fin(images, rec=c)
    e.verifier_son('fenêtre glissée', f.echantillons)
    return e


def V12_recouverte_en_partie(noyau):
    """le Terminal passe devant une partie de la vidéo : ce qui reste visible est juste, la lecture continue, titre inchangé."""
    f = film('H.IMV', 240, graine=10)
    e = EV('V12', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    a = e.suivre(images, 45)
    e.activer_terminal()
    m = e.masque([e.terminal_rect()])
    e.ok('le banc voit la fenêtre recouverte en partie', 0 < m.sum() < m.size, '%d pixels visibles' % m.sum())
    b = e.suivre(images, 90, [e.terminal_rect()])
    e.verifier_images('recouverte en partie', images, b, part=0, fin=False, retard=False)
    e.ok('la lecture continue', b[-1][0] > b[0][0] + 30, 'de %d à %d' % (b[0][0], b[-1][0]))
    e.titre_est('recouverte en partie (le titre dépasse)', 'H.IMV', sous_terminal=True)
    e.suivre_fin(images, [e.terminal_rect()], rec=b)
    e.verifier_son('recouverte en partie', f.echantillons, trous_max=64)
    return e


def _couvrir(e, x, y, l, h):
    """Lance COUVRE (il passe devant tout) ; la lecture doit ensuite être vue par le banc."""
    n = e.n_uart('COUVRE', 'OUVERT')
    e.taper_cmd('couvre %d %d %d %d &' % (x, y, l, h), remise_son=False)
    for _ in range(200):
        e.attendre(1)
        if e.n_uart('COUVRE', 'OUVERT') > n:
            break
    e.attendre(10)
    e.ok('(banc : COUVRE est ouvert)', e.n_uart('COUVRE', 'OUVERT') > n, e.banc.uart()[-200:])


def _decouvrir(e, dx=100):
    """Ferme la fenêtre COUVRE dont la barre de titre est en (vx + dx, vy + 11)."""
    n = e.n_uart('COUVRE', 'FIN')
    e.cliquer_titre(e.vx + dx, e.vy + 11)
    e.banc.touche(BA.hid_lettre('q'))
    for _ in range(100):
        e.attendre(1)
        if e.n_uart('COUVRE', 'FIN') > n:
            break
    e.attendre(10)
    e.ok('(banc : COUVRE est fermé)', e.n_uart('COUVRE', 'FIN') > n, e.banc.uart()[-200:])


def V13_cachee_en_entier(noyau):
    """recouverte en entier : pause de la lecture, titre inchangé, reprise seule ; une pause demandée reste une pause."""
    f = film('I.IMV', 360, graine=11)
    e = EV('V13', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    e.suivre(images, 30)
    _couvrir(e, e.vx - 5, e.vy, VL, 333)                    # le cadre recouvre exactement les lignes de la zone utile ; le titre dépasse
    e.son_arrete('cachée en entier', delai=30)
    e.ok('(banc : le son restait à jouer)', e.son.lire() < len(f.echantillons), 'fini avant d\'être caché')
    e.titre_est('cachée : le titre ne change pas', 'I.IMV', sous_terminal=True)
    _decouvrir(e)
    e.son_reprend('découverte')
    r = e.suivre(images, 30, [e.terminal_rect()])
    e.verifier_images('découverte', images, r, part=0, fin=False, retard=False)
    # une pause par Espace, puis cachée et découverte
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    e.banc.touche(ESPACE)
    e.son_arrete('pause demandée', delai=20, duree=10)
    _couvrir(e, e.vx - 5, e.vy, VL, 333)
    _decouvrir(e)
    e.son_arrete('pause demandée, puis cachée, puis découverte', delai=10)
    e.titre_est('toujours en pause', 'I.IMV (pause)', sous_terminal=True)
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    e.banc.touche(ESPACE)
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('cachée deux fois', f.echantillons)
    return e


def V14_presque_cachee(noyau):
    """un reste visible suffit à jouer ; deux fenêtres qui cachent à elles deux mettent en pause."""
    f = film('J.IMV', 420, graine=12)
    e = EV('V14', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    e.suivre(images, 20)
    _couvrir(e, e.vx - 5, e.vy, 624, 333)                   # une bande de quelques pixels reste à droite
    n = e.son.lire()
    r = e.suivre(images, 90, [(e.vx - 5, e.vy, 634, 360), e.terminal_rect()])
    e.ok('une bande de la zone utile reste visible : la lecture continue', e.son.lire() > n + ECH, '%d échantillons de plus en 1,5 s' % (e.son.lire() - n))
    del r
    _decouvrir(e)
    _couvrir(e, e.vx - 5, e.vy, 320, 333)                   # la moitié gauche
    e.son_reprend('la moitié gauche cachée')
    _couvrir(e, e.vx + 320, e.vy, 320, 333)                 # et la droite : à elles deux, tout
    e.son_arrete('cachée par deux fenêtres', delai=30)
    _decouvrir(e, 420)
    e.son_reprend('la moitié découverte')
    _decouvrir(e)
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('presque cachée', f.echantillons)
    return e


def V15_autre_bureau(noyau):
    """sur un autre bureau : pause ; au retour, reprise seule."""
    f = film('K.IMV', 300, graine=13)
    e = EV('V15', noyau, [f])
    e.demarrer_v()
    e.taper_cmd('bur &')
    e.attendre(60)
    images = e.video(f)
    e.suivre(images, 30)
    e.cliquer_titre(1150, 611)                              # BUR, présent sur tous les bureaux
    e.banc.taper('1')
    e.attendre(10)
    e.ok('(banc : on est sur le bureau 1)', ['BUR', 'B', '1'] in e.banc.messages(), str(e.sorties_uart('BUR')))
    e.son_arrete('sur un autre bureau', delai=30, duree=120)
    e.ok('(banc : il restait du son)', e.son.lire() < len(f.echantillons), 'film fini avant')
    e.banc.taper('0')
    e.attendre(10)
    e.son_reprend('de retour sur son bureau')
    e.titre_est('de retour', 'K.IMV')
    r = e.suivre(images, 30, [(1095, 578, 110, 70)])
    e.verifier_images('de retour', images, r, part=0, fin=False, retard=False)
    e.suivre_fin(images)
    e.verifier_son('autre bureau', f.echantillons)
    return e


def V16_lune_vague_horloge(noyau):
    """avec Lune, Vague et Horloge ouvertes : images exactes, son complet sans coupure."""
    f = film('L.IMV', 300, graine=14)
    e = EV('V16', noyau, [f])
    e.demarrer_v()
    e.ouvrir(('lune', 'vague', 'horloge'))
    images = e.video(f)
    rec = e.suivre_fin(images, marge=2.5)
    e.verifier_images('avec Lune, Vague et Horloge', images, rec, part=0.8, retard=False)
    e.verifier_son('avec Lune, Vague et Horloge', f.echantillons, trous_max=ECH // 5)
    p = e.ps()
    e.ok('Lune, Vague, Horloge et la vidéo vivent encore', all(n in p for n in ('LUNE', 'VAGUE', 'HORLOGE', 'VIDEO')), str(p))
    return e


def V17_commandes_longues(noyau):
    """cc, cp et cat pendant la lecture : un silence, puis la suite exacte ; les images restent justes."""
    f = film('M.IMV', 660, graine=15)
    gros = SD8.donnees_motif(150000)
    texte = b''.join(b'ligne %04d abcdefghijklmnopqrstuvwxyz\n' % i for i in range(400))
    e = EV('V17', noyau, [f], fichiers=[('f', 'BIG.BIN', gros), ('f', 'BIG.TXT', texte)], cc=True)
    e.demarrer_v()
    images = e.video(f)
    e.suivre(images, 30)
    for cmd, attente in (('cp big.bin x.bin', 1200), ('cat big.txt', 2400), ('cc bonjour.c', 3600)):
        e.activer_terminal()
        e.efface()
        s0, t0 = e.son.lire(), e.son.trous
        r = e.cmd(cmd, max_images=attente, lignes=18)
        e.son.lire()
        e.ok('%s : le Terminal rend son invite' % cmd, r.ok, str(r.lignes[-3:]))
        e.note('%s : %.0f ms de silence' % (cmd, 1000 * (e.son.trous - t0) / ECH))
        b = e.suivre(images, 40, [e.terminal_rect()])
        e.ok('%s : ensuite le son et les images continuent' % cmd, e.son.lire() > s0 and b[-1][0] > b[0][0] + 5, 'images de %d à %d' % (b[0][0], b[-1][0]))
        e.verifier_images('après %s' % cmd, images, b, part=0, fin=False, retard=True)
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('avec cp, cat et cc', f.echantillons)
    e.egal('cp : la copie est juste', e.fichier('X.BIN'), gros)
    return e


# ---- la fonction 61 : priorite() ----
def _prio_essai(noyau, nom, cibles=('CIBLE.BIN',), fichiers=()):
    cible = b''.join(b'cible %04d\n' % i for i in range(30))
    e = EV(nom, noyau, fichiers=[('f', c, cible) for c in cibles] + list(fichiers))
    e.demarrer_v()
    e.cl = [premier_cluster(e.img, c) for c in cibles]
    e.cible = cible
    return e


def _lancer_prog(e, cmd, tag, n=None):
    n = e.n_uart(tag, 'OUVERT') + 1 if n is None else n
    e.taper_cmd(cmd, remise_son=False)
    ok = e.attendre_uart(tag, 'OUVERT', n, 200)
    e.attendre(10)
    e.ok('(banc : « %s » est lancé)' % cmd, ok, e.banc.uart()[-200:])


def _prio(e, touche, x=1150, y=451):
    """Active la fenêtre de PRIO, tape la touche, rend la valeur rendue par priorite()."""
    e.cliquer_titre(x, y)
    n = len(e.sorties_uart('PRIO'))
    e.banc.taper(touche)
    for _ in range(60):
        e.attendre(1)
        r = [m for m in e.sorties_uart('PRIO')[n:] if m[1] == 'R']
        if r:
            return int(r[0][3])
    return None


def V18_priorite_valeurs(noyau):
    """priorite() : version 0x0F03, 0 pour m de 0 à 3 et -1, -10 hors de -1 à 3, -9 quand un autre est le lecteur, fin du lecteur."""
    e = _prio_essai(noyau, 'V18')
    (ch, cl), = e.cl
    _lancer_prog(e, 'prio %d %d &' % (ch, cl), 'PRIO')
    v = [m[2] for m in e.sorties_uart('PRIO') if m[1] == 'V']
    e.egal('version() = 0x0F03', v[:1], [str(0x0F03)])
    for t, m, att in (('0', 0, 0), ('1', 1, 0), ('2', 2, 0), ('3', 3, 0), ('0', 0, 0), ('a', -2, -10), ('b', 4, -10), ('z', 100, -10), ('m', -1, 0)):
        e.egal('priorite(%d)' % m, _prio(e, t), att)
    e.egal('de nouveau lecteur : priorite(0)', _prio(e, '0'), 0)
    e.taper_cmd('prio %d %d &' % (ch, cl), remise_son=False)         # un deuxième (sa fenêtre est au même endroit, devant)
    e.attendre_uart('PRIO', 'OUVERT', 2, 200)
    e.attendre(10)
    e.egal('un autre est le lecteur : priorite(0) rend -9', _prio(e, '0'), -9)
    e.egal('...et priorite(3) aussi', _prio(e, '3'), -9)
    r = _prio(e, 'm')
    e.note('priorite(-1) par un programme qui n\'est pas le lecteur : %s (le contrat ne le dit pas)' % r)
    r = _prio(e, '1')
    e.ok('après le priorite(-1) d\'un autre, le premier est toujours le lecteur', r == -9, 'attendu -9, vu %s' % r)
    e.banc.taper('q')                                                 # le deuxième finit ; le premier reste
    e.attendre(30)
    e.egal('le lecteur rend sa place par priorite(-1)', _prio(e, 'm'), 0)
    e.taper_cmd('prio %d %d &' % (ch, cl), remise_son=False)
    e.attendre_uart('PRIO', 'OUVERT', 3, 200)
    e.attendre(10)
    e.egal('après priorite(-1), un autre peut être le lecteur', _prio(e, '1'), 0)
    e.banc.taper('q')                                                 # fin NORMALE du lecteur
    e.attendre(30)
    e.egal('après la fin normale du lecteur, un autre peut l\'être', _prio(e, '1'), 0)
    p = e.ps().get('PRIO', [])
    e.ok('(banc : un seul PRIO reste)', len(p) == 1, str(p))
    if p:
        e.cmd('kill -9 %d' % p[0])
        _lancer_prog(e, 'prio %d %d &' % (ch, cl), 'PRIO')
        e.egal('après la fin FORCÉE du lecteur, un autre peut l\'être', _prio(e, '0'), 0)
    return e


def _tours(e, tag, n=120):
    a = e.n_uart(tag, 'K')
    e.attendre(n)
    return e.n_uart(tag, 'K') - a


def _taux(e, quoi, tag, attendu):
    bornes = {1: (100, 121), 4: (22, 40), 8: (10, 22), 0: (0, 1)}[attendu]
    t = _tours(e, tag)
    return e.ok('%s : %s' % (quoi, {1: 'à chaque image', 4: 'un tour sur 4', 8: 'un tour sur 8', 0: 'aucun tour'}[attendu]),
                bornes[0] <= t <= bornes[1], 'attendu %d à %d tours en 120 images, vu %d' % (bornes + (t,)))


def V19_priorite_effets(noyau):
    """priorite() : effet de m sur un programme d'arrière-plan, fenêtre active et enfant attaché épargnés, fin forcée, rien n'est perdu."""
    e = _prio_essai(noyau, 'V19')
    (ch, cl), = e.cl
    _lancer_prog(e, 'tick TICK 900 440 p &', 'TICK')
    e.attendre_uart('FILS', 'OUVERT', 1, 120)
    _lancer_prog(e, 'prio %d %d &' % (ch, cl), 'PRIO')
    e.activer_terminal()
    _taux(e, 'sans priorite(), arrière-plan', 'TICK', 1)
    for m, r in (('0', 1), ('1', 4), ('2', 8), ('3', 0)):
        _prio(e, m)
        _taux(e, 'm = %s, arrière-plan' % m, 'TICK', r)
        _taux(e, 'm = %s, son enfant (parent non actif)' % m, 'FILS', r)
    for m, r in (('1', 1), ('2', 1), ('3', 0)):
        _prio(e, m)
        e.cliquer_titre(950, 451)                                     # TICK devient la fenêtre active
        _taux(e, 'm = %s, programme de la fenêtre active' % m, 'TICK', r)
        _taux(e, 'm = %s, enfant attaché du programme actif' % m, 'FILS', r)
    # rien n'est perdu : des touches tapées à un programme qui n'a aucun tour
    _prio(e, '3')
    e.cliquer_titre(950, 451)
    n = len([m for m in e.sorties_uart('TICK') if m[1] == 'T'])
    e.banc.taper('abc')
    e.attendre(30)
    e.egal('m = 3 : la fenêtre active n\'a aucun tour', [m for m in e.sorties_uart('TICK') if m[1] == 'T'][n:], [])
    _prio(e, '0')
    e.attendre(30)
    e.egal('ensuite les trois touches arrivent, dans l\'ordre', [m[2] for m in e.sorties_uart('TICK') if m[1] == 'T'][n:], ['97', '98', '99'])
    # La fin forcée du lecteur vaut -1. A m = 3 le Terminal n'a aucun tour, même actif (contrat §4.3) : « kill » se tape à m = 2, où la fenêtre active
    # et ses commandes (enfants attachés) sont épargnées ; TICK, à l'arrière-plan, est alors à 1 tour sur 8 et doit revenir à chaque image.
    _prio(e, '2')
    p = e.ps().get('PRIO', [])
    if e.ok('(banc : PRIO dans ps)', len(p) == 1, str(p)):
        _taux(e, 'm = 2, Terminal actif, avant la fin forcée', 'TICK', 8)
        e.cmd('kill -9 %d' % p[0])
        e.attendre(10)
        _taux(e, 'après la fin forcée du lecteur', 'TICK', 1)
    return e


def V20_priorite_fermer(noyau):
    """priorite(3) : un FERMER en attente et un arrêt demandé (« Quitter Irchystem » du menu du fond) ne sont jamais ralentis."""
    e = _prio_essai(noyau, 'V20')
    (ch, cl), = e.cl
    _lancer_prog(e, 'tick TICK 900 440 &', 'TICK')
    _lancer_prog(e, 'tick AUTRE 900 520 s &', 'AUTRE')              # sourd : FERMER reçu, il reste (on compte ses tours pendant l'arrêt)
    _lancer_prog(e, 'prio %d %d s &' % (ch, cl), 'PRIO')
    _prio(e, '3')
    e.activer_terminal()
    _taux(e, 'm = 3 (avant)', 'TICK', 0)
    e.vers(900 + 14, 440 + 11)                                        # « Fermer » du menu de TICK
    e.banc.clic(1)
    e.banc.images(6)
    e.vers(900 + 45, 440 + 44)
    e.banc.clic(1)
    e.vers(1270, 712)
    ok = e.attendre_uart('TICK', 'FERMER', 1, 60)
    e.ok('m = 3 : un programme qui a un FERMER en attente a son tour', ok, 'attendu @TICK FERMER en 1 s, rien vu')
    _taux(e, 'm = 3 : les autres restent arrêtés', 'AUTRE', 0)
    e.vers(500, 600)                                                  # le fond : clic droit, le menu « Programmes » (le Terminal, à m = 3, ne peut rien lancer)
    e.banc.clic(2)
    e.banc.images(8)
    t = S5.E.trouver_texte(e.montre(), 'Quitter Irchystem')
    if not e.ok('(banc : « Quitter Irchystem » est dans le menu du fond)', len(t) == 1, 'trouvé %s ; capture %s' % (t, e.capture('menu'))):
        return e
    e.vers(t[0][0] + 20, t[0][1] + 8)
    e.banc.clic(1)
    ok = e.attendre_uart('AUTRE', 'FERMER', 1, 60)
    e.ok('m = 3, arrêt demandé : l\'autre programme reçoit FERMER', ok, 'attendu @AUTRE FERMER, rien vu ; UART %r' % e.banc.uart()[-200:])
    n = e.n_uart('AUTRE', 'K')                                        # son FERMER est lu : seul l'arrêt demandé l'épargne encore
    for _ in range(150):
        e.attendre(1)
        if e.banc.etat_affichage()['disp'] & 3 != 1:
            break
    t_ = e.n_uart('AUTRE', 'K') - n
    e.ok('m = 3, arrêt demandé : après avoir lu son FERMER il a encore ses tours (1 s de délai)', t_ >= 40, 'attendu au moins 40 tours, vu %d' % t_)
    return e


def V21_priorite_fichier(noyau):
    """pendant qu'il y a un lecteur, fichier_op(2) et (3) sur CE fichier rendent -9 ; lire, copier, renommer restent permis."""
    e = _prio_essai(noyau, 'V21', cibles=('CIBLE.BIN', 'LIBRE.BIN'), fichiers=[('f', 'AUTRE.BIN', b'autre\n' * 100)])
    (ch, cl), _ = e.cl
    _lancer_prog(e, 'prio %d %d &' % (ch, cl), 'PRIO')
    e.egal('PRIO est le lecteur de CIBLE.BIN', _prio(e, '0'), 0)

    def ops(op, nom):
        n = len(e.sorties_uart('OPS'))
        e.taper_cmd('ops %d %s' % (op, nom), remise_son=False)
        e.attendre(60)
        r = e.sorties_uart('OPS')[n:]
        return int(r[0][2]) if r else None

    def refus(cmd):
        e.activer_terminal()
        r = e.cmd(cmd, max_images=900)
        e.ok('« %s » : refusé avec un message' % cmd, len(r.sortie) >= 1 and e.code() not in (0, None), 'sortie %s' % r.sortie)
        e.note('« %s » écrit %s' % (cmd, r.sortie[:3]))
    e.egal('fichier_op(2) sur le fichier lu', ops(2, 'CIBLE.BIN'), -9)
    e.egal('fichier_op(3) sur le fichier lu', ops(3, 'CIBLE.BIN'), -9)
    e.egal('fichier_op(2) par un chemin avec « / »', ops(2, '/CIBLE.BIN'), -9)
    refus('rm cible.bin')
    refus('cp autre.bin cible.bin')
    e.egal('le fichier est intact', e.fichier('CIBLE.BIN'), e.cible)
    e.egal('fichier_op(2) sur un autre fichier', ops(2, 'AUTRE.BIN'), 0)
    e.activer_terminal()
    e.cmd('cp cible.bin copie.bin', max_images=900)
    e.egal('copier le fichier lu : permis', e.fichier('COPIE.BIN'), e.cible)
    e.cmd('cat cible.bin > lu.txt', max_images=900)                  # 30 lignes à l'écran feraient sortir la commande de la vue
    e.egal('lire le fichier lu : permis (« cat » en entier)', e.fichier('LU.TXT'), e.cible)
    e.cmd('mv cible.bin neuf.bin', max_images=900)
    e.egal('renommer le fichier lu : permis', e.fichier('NEUF.BIN'), e.cible)
    refus('rm neuf.bin')
    e.egal('après le renommage il reste protégé', e.fichier('NEUF.BIN'), e.cible)
    e.cmd('rm libre.bin')
    e.ok('effacer un autre fichier : permis', e.fichier('LIBRE.BIN') is None, 'LIBRE.BIN est encore là')
    e.egal('fin du lecteur par priorite(-1)', _prio(e, 'm'), 0)
    e.activer_terminal()
    e.cmd('rm neuf.bin')
    e.ok('ensuite on peut l\'effacer', e.fichier('NEUF.BIN') is None, 'NEUF.BIN est encore là')
    e.fsck_propre()
    return e


def V22_video_protegee(noyau):
    """pendant que VIDEO joue : rm et remplacement refusés, fichier intact ; possible après la fermeture."""
    f, g = film('N.IMV', 600, graine=16), film('B.IMV', 90, graine=7)
    e = EV('V22', noyau, [f, g])
    e.demarrer_v()
    images = e.video(f)
    e.suivre(images, 30)
    for cmd in ('rm n.imv', 'cp b.imv n.imv'):
        e.activer_terminal()
        e.efface()
        r = e.cmd(cmd, max_images=900)
        e.ok('« %s » pendant la lecture : refusé avec un message' % cmd, len(r.sortie) >= 1 and e.code() not in (0, None), 'sortie %s' % r.sortie)
        e.egal('après « %s » : le fichier est intact' % cmd, e.fichier('N.IMV'), f.octets)
    b = e.suivre(images, 40, [e.terminal_rect()])
    e.verifier_images('après les refus', images, b, part=0, fin=False, retard=False)
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('avec rm et cp', f.echantillons)
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    e.banc.touche(ECHAP)
    e.attendre(20)
    e.activer_terminal()
    e.cmd('rm n.imv')
    e.ok('après la fermeture, « rm » marche', e.fichier('N.IMV') is None, 'N.IMV est encore là')
    e.fsck_propre()
    return e


# ---- fichiers absents, faux, abîmés ----
def _refus_video(e, quoi, cmd):
    e.activer_terminal()
    e.efface()
    m0 = e.mem()[:4]
    e.efface()
    e.son.remise()
    e.taper_t(cmd)
    e.entree_t()
    r = e.attendre_invite(400, cmd)
    if not r.ok:
        e.ok('%s : pas de fenêtre, le Terminal rend son invite' % quoi, False, 'pas d\'invite ; fenêtre de 640 x 360 à %s ; capture %s'
             % (localiser(e.montre()), e.capture('refus')))
        e.banc.touche(ECHAP)
        e.attendre(30)
        e.activer_terminal()
        return
    e.ok('%s : un message' % quoi, len(r.sortie) >= 1, 'rien d\'écrit')
    e.note('%s : « %s »' % (quoi, ' / '.join(r.sortie[:2])))
    e.egal('%s : code 1' % quoi, e.code(), 1)
    e.ok('%s : pas de fenêtre vidéo, pas de son' % quoi, localiser(e.montre()) is None and e.son.lire() == 0, 'fenêtre %s, %d échantillons'
         % (localiser(e.montre()), e.son.lire()))
    e.egal('%s : places, fenêtres, mémoire graphique inchangées' % quoi, e.mem()[:4], m0)


def V23_fichiers_faux(noyau):
    """absent, vide, texte, en-tête coupé, marque fausse, IMV1, dossier, sans argument : message, code 1, pas de fenêtre."""
    a = film('A.IMV', 90)
    faux = FI.faux(a)
    faux['V1.IMV'] = (faux['V1.IMV'][0], 'marque IMV1 sur un en-tête IMV2 (dimensions impossibles)')
    e = EV('V23', noyau, [a], fichiers=[('f', n, o) for n, (o, _) in faux.items()] + [('d', 'SOUS')])
    e.demarrer_v()
    _refus_video(e, 'fichier absent', 'video rien.imv')
    for n, (_, quoi) in faux.items():
        _refus_video(e, quoi, 'video %s' % n.lower())
    _refus_video(e, 'un dossier', 'video sous')
    e.activer_terminal()
    e.efface()
    r = e.cmd('video', max_images=300)
    e.ok('« video » sans nom : un message, pas de fenêtre', len(r.sortie) >= 1 and localiser(e.montre()) is None and e.code() not in (0, None), str(r.sortie))
    images = e.video(a)
    e.suivre_fin(images)
    e.verifier_son('ensuite, un bon film joue', a.echantillons)
    return e


def V24_fichiers_abimes(noyau):
    """films coupés ou faux à l'image 20 : la dernière image juste reste, titre « (erreur) », le son s'arrête, l'OS n'est pas touché."""
    a = film('A.IMV', 90)
    cas = FI.abimes(a, 20)
    e = EV('V24', noyau, fichiers=[('f', n, o) for n, (o, _, _) in cas.items()])
    e.demarrer_v()
    images = Images(a)
    for nom, (_, dernier, quoi) in cas.items():
        e.taper_cmd('video %s &' % nom.lower())
        try:
            e.ouvrir_video(quoi=quoi)
        except S8.Bloque:
            continue
        rec = e.suivre(images, 200)
        k = rec[-1][0]
        e.ok('%s : une image juste reste (au plus la %d)' % (quoi, dernier), 0 <= k <= dernier, 'attendu %d, vu %d (-1 : aucune image du film) ; capture %s'
             % (dernier, k, '' if 0 <= k <= dernier else e.capture('abime')))
        if 0 <= k < dernier:
            e.note('%s : reste sur l\'image %d, la dernière juste est %d' % (quoi, k, dernier))
        e.ok('%s : jamais d\'image fausse' % quoi, all(r[0] >= 0 for r in rec[60:]), '%d captures fausses' % sum(r[0] < 0 for r in rec[60:]))
        e.titre_est(quoi, '%s (erreur)' % nom)
        e.son_arrete(quoi, delai=10, duree=60)
        vu = bytes(e.son.ech)
        limite = a.debuts[dernier + 1] + 2 * len(a.mots[dernier + 1])
        e.ok('%s : le son joué est un début du son du fichier' % quoi, vu == a.echantillons[:len(vu)] and len(vu) <= limite,
             diff_octets(vu, a.echantillons[:min(len(vu), limite)]))
        e.cliquer_titre(e.vx + 100, e.vy - 11)
        e.banc.touche(ECHAP)
        e.attendre(30)
        e.ok('%s : Échap ferme la fenêtre' % quoi, localiser(e.montre()) is None, 'capture %s' % e.capture('echap'))
    e.sans_video('après les films abîmés')
    e.essai('l\'OS répond toujours', 'echo fini', ['fini'], 0)
    e.fsck_propre()
    return e


def V25_deuxieme_video(noyau):
    """une deuxième vidéo : message, code 1, pas de fenêtre ; la première n'est pas touchée."""
    f, g = film('N.IMV', 600, graine=16), film('B.IMV', 90, graine=7)
    e = EV('V25', noyau, [f, g])
    e.demarrer_v()
    images = e.video(f)
    e.suivre(images, 30)
    e.activer_terminal()
    e.efface()
    r = e.cmd('video b.imv', max_images=600)
    e.ok('deuxième vidéo : un message', len(r.sortie) >= 1, str(r.sortie))
    e.note('deuxième vidéo : « %s »' % ' / '.join(r.sortie[:2]))
    e.egal('deuxième vidéo : code 1', e.code(), 1)
    p = e.ps()
    e.ok('un seul programme VIDEO', len(p.get('VIDEO', [])) == 1, str(p))
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('la première', f.echantillons)
    z, m = zone(e.montre(), e.vx, e.vy)
    e.ok('la première va jusqu\'à sa dernière image', images.numero(z, e.masque([e.terminal_rect()]), f.n - 1) == f.n - 1, images.ecart(z, m))
    return e


def V26_memoire_intacte(noyau):
    """les banques, la mémoire graphique et les fenêtres des autres programmes sont intactes."""
    f = film('A.IMV', 90)
    e = EV('V26', noyau, [f])
    e.demarrer_v()
    e.ouvrir(('carre', 'carre', 'echo.irx'))

    def banques(a, b):
        return np.array(np.frombuffer(e.banc.cpu._sdram, dtype=np.uint16)[a << 13:b << 13])

    def ecran_sans_terminal():
        a = e.montre().copy()
        x, y, l, h = e.terminal_rect()
        a[y:y + h, x:x + l] = 0
        return a
    e.activer_terminal()
    e.efface()
    m0 = e.mem()
    e.efface()
    e.attendre(30)
    s0, libres0, a0 = banques(80, 128), banques(144, 320), ecran_sans_terminal()
    images = e.video(f)
    e.suivre_fin(images)
    libres1 = banques(144, 320)                                      # avant « ps » : lui-même prend la place 5 (banques 144 à 159)
    e.ok('pendant la vidéo : les banques des places libres (5 à 15) n\'ont pas changé', np.array_equal(libres0, libres1),
         '%d mots changés' % np.count_nonzero(libres0 != libres1))
    p = e.ps()
    e.note('places pendant la vidéo : %s' % p)
    libres2 = banques(144, 320)
    e.ok('(banc : VIDEO est à la place 4)', p.get('VIDEO') == [4], str(p))
    e.verifier_son('avec trois programmes', f.echantillons)
    e.ok('pendant la vidéo : les banques des places 1 à 3 n\'ont pas changé', np.array_equal(s0, banques(80, 128)), '%d mots changés' % np.count_nonzero(s0 != banques(80, 128)))
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    e.banc.touche(ECHAP)
    e.attendre(30)
    e.activer_terminal()
    e.efface()
    e.attendre(30)
    a1 = ecran_sans_terminal()
    e.ok('à la fermeture : les banques des places libres n\'ont pas changé', np.array_equal(libres2, banques(144, 320)),
         '%d mots changés' % np.count_nonzero(libres2 != banques(144, 320)))
    e.ok('écran hors du Terminal : le même qu\'avant, au pixel près', np.array_equal(a0, a1), '%d pixels différents' % np.count_nonzero(a0 != a1))
    e.egal('places, fenêtres et mémoire graphique rendues', e.mem()[:4], m0[:4])
    return e


# ---- Médias et les dossiers ----
def _cliquer_nom(e, nom):
    """Dans la fenêtre « Médias » (la deuxième ouverte), clique la ligne du fichier."""
    lignes = e.lignes()
    i = next((i for i, l in enumerate(lignes) if l.split()[:1] == [nom]), None)
    if not e.ok('(banc : %s est dans la liste de Médias)' % nom, i is not None, str(lignes)):
        raise S8.Bloque('liste')
    e.son.remise()
    e.clic_ligne(i, True)
    e.vers(1270, 712)


def _medias(e):
    """« medias & » : sa fenêtre est la deuxième (64, 64) ; le Terminal reste à droite."""
    e.taper_cmd('medias &')
    e.attendre(60)


def V27_medias(noyau):
    """par « Médias » : un clic sur un IMV2 lance VIDEO en fenêtre ; « medias NOM.IMV & » aussi ; la liste reste."""
    f = film('D.IMV', 240, graine=2)
    e = EV('V27', noyau, [f])
    e.demarrer_v()
    _medias(e)
    _cliquer_nom(e, 'D.IMV')
    e.ouvrir_video(quoi='clic dans Médias')
    images = Images(f)
    lire_film(e, f, images, retard=False, part=0.8)
    p = e.ps()
    e.ok('VIDEO et MEDIAS tournent tous les deux', 'VIDEO' in p and 'MEDIAS' in p, str(p))
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    e.banc.touche(ECHAP)
    e.attendre(30)
    L = [l.split()[0] for l in e.lignes() if l.split()]
    e.ok('la liste de Médias est toujours là', 'D.IMV' in L, str(L))
    for q in p.get('MEDIAS', []):
        e.activer_terminal()
        e.cmd('kill %d' % q)
    e.taper_cmd('medias d.imv &')
    e.ouvrir_video(quoi='medias d.imv &')
    images = Images(f)
    e.suivre_fin(images)
    e.verifier_son('par « medias NOM »', f.echantillons)
    e.titre_est('par « medias NOM »', 'D.IMV (fini)')
    return e


def _sans_video_irx(apps):
    """Une copie du dossier des programmes, sans VIDEO.IRX."""
    d = os.path.join(SORTIE, 'sans_video')
    os.makedirs(d, exist_ok=True)
    for n in os.listdir(d):
        if n.endswith(('.IRX', '.BK2')):
            os.remove(os.path.join(d, n))
    for n in os.listdir(apps):
        if n.endswith(('.IRX', '.BK2')) and n != 'VIDEO.IRX':
            with open(os.path.join(d, n), 'wb') as fh:
                fh.write(octets(os.path.join(apps, n)))
    return d


def V28_medias_sans_video_et_imv1(noyau):
    """sans VIDEO.IRX sur la carte : « Médias » joue un IMV1 (PLAY.IMX) et un IMV2 (FILM.IMX) en plein écran comme avant."""
    f = film('D.IMV', 240, graine=2)
    v1 = os.path.join(FI.SAUVEGARDE, 'PYRA-FLI.IMV')
    for tour, nom, imv2 in ((1, 'PYRA-FLI.IMV', False), (2, 'D.IMV', True)):
        apps = T.CFG['apps']
        T.CFG['apps'] = _sans_video_irx(apps)
        try:
            x = EV('V28_%d' % tour, noyau, [f], fichiers=[('f', 'PYRA-FLI.IMV', octets(v1))])
        finally:
            T.CFG['apps'] = apps
        x.demarrer_v()
        _medias(x)
        _cliquer_nom(x, nom)
        quoi = 'sans VIDEO.IRX, IMV2' if imv2 else 'sans VIDEO.IRX, IMV1'
        ok = False
        for _ in range(400):
            x.attendre(1)
            st = x.banc.etat_affichage()
            if (st['w'] == 640) if imv2 else (st['disp'] & 3 == 0):
                ok = True
                break
        x.ok('%s : plein écran comme avant' % quoi, ok, str(x.banc.etat_affichage()))
        x.attendre(90)
        x.son.lire()
        if imv2:
            d_ = diff_octets(x.son.ech, f.echantillons[:len(x.son.ech)])
            x.ok('%s : avec le son du fichier' % quoi, len(x.son.ech) > ECH // 2 and not d_, d_ or 'presque pas de son')
        x.banc.touche(ESPACE)
        for _ in range(300):
            x.attendre(1)
            if x.banc.etat_affichage()['w'] == 1280:
                break
        x.ok('%s : une touche, le bureau revient' % quoi, x.banc.etat_affichage()['w'] == 1280, str(x.banc.etat_affichage()))
        if tour == 1:
            premier = x
            premier.jeter()
    x.res = premier.res + x.res
    return x


def V29_dossiers(noyau):
    """un film dans un dossier, par un chemin puis après « cd » : titre sans dossier, en majuscules."""
    f = film('A.IMV', 90)
    e = EV('V29', noyau, fichiers=[('d', 'FILMS'), ('f', 'FILMS/CLIP.IMV', f.octets)])
    e.demarrer_v()
    images = Images(f)
    for cmd, avant in (('video films/clip.imv &', None), ('video clip.imv &', 'cd films')):
        if avant:                                  # l'invite change après « cd » : on ne l'attend plus
            e.activer_terminal()
            e.efface()
            for ligne in (avant, cmd):
                e.taper_t(ligne)
                if ligne == cmd:
                    e.son.remise()
                e.entree_t()
                e.attendre(20)
        else:
            e.taper_cmd(cmd)
        e.ouvrir_video(quoi=cmd)
        rec = e.suivre(images, 30)
        e.titre_est(cmd, 'CLIP.IMV')
        e.suivre_fin(images, rec=rec)
        e.verifier_images(cmd, images, rec, part=0.9, retard=False)
        e.verifier_son(cmd, f.echantillons)
        e.cliquer_titre(e.vx + 100, e.vy - 11)
        e.banc.touche(ECHAP)
        e.attendre(30)
    return e


# ================================================================================================ les films IMV1 en fenêtre (§4.6, lot A2)
_FILMS1 = {}


def film1(nom, cas, n=90, **kw):
    cle = (nom, cas, n, tuple(sorted(kw.items())))
    if cle not in _FILMS1:
        _FILMS1[cle] = F1.fabriquer(nom, cas, n, **kw)
    return _FILMS1[cle]


def reel1(nom):
    if nom not in _FILMS1:
        _FILMS1[nom] = F1.reel(nom)
    return _FILMS1[nom]


def _bandes(e, f, images):
    if f.h != 192:
        return
    z, _ = zone(e.montre(), e.vx, e.vy)
    m = e.masque()
    m[:, images.gauche:images.gauche + images.larg] = False
    e.ok('%s : 80 colonnes noires de chaque côté' % f.nom, m.sum() > 0 and bool((z[m] == 0).all()), '%d pixels non noirs sur %d (capture %s)'
         % (int((z[m] != 0).sum()), int(m.sum()), '' if (z[m] == 0).all() else e.capture('bandes')))


def _lire1(e, f, part=0.95, retard=True, fermer=True, images=None):
    """Lance (si images est None), joue jusqu'au bout et vérifie tout ; puis ferme."""
    if images is None:
        images = e.video(f)
    if f.son:
        rec = e.suivre(images, 40)
        _bandes(e, f, images)
        e.titre_est('%s pendant la lecture' % f.nom, f.nom)
        e.suivre_fin(images, rec=rec)
        e.verifier_images(f.nom, images, rec, part=part, retard=retard)
        e.verifier_son(f.nom, f.echantillons, trous_max=64)
        if e.son.premier is not None:
            d, att = (e.son.dernier - e.son.premier) / SEC, len(f.echantillons) / ECH
            e.ok('%s : durée juste' % f.nom, abs(d - att) <= 0.02 * att + 0.02, 'attendu %.2f s, vu %.2f s du premier au dernier échantillon' % (att, d))
    else:
        rec = e.suivre_fin(images, apres=30, marge=2.0)
        _bandes(e, f, images)
        e.verifier_images(f.nom, images, rec, part=part, retard=False)
        vus = [(k, c) for k, _, c in rec if k >= 0]
        fin = next((c for k, c in vus if images.ids[k] == images.ids[f.n - 1]), None)
        if fin and vus:
            k0, c0 = vus[0]
            d, att = (fin - c0) / SEC, (f.n - 1 - k0) / f.fps
            e.ok('%s : cadence de %d images/s (durée à 15 %% près)' % (f.nom, f.fps), abs(d - att) <= 0.15 * att + 0.05,
                 'attendu %.2f s de l\'image %d à la dernière, vu %.2f s' % (att, k0, d))
        e.son.lire()
        autres = set(e.son.ech) - {0x80}
        e.ok('%s : aucun son (au plus du silence 0x80)' % f.nom, not autres, 'valeurs %s' % sorted(autres)[:8])
    e.titre_est('%s à la fin' % f.nom, '%s (fini)' % f.nom)
    z, _ = zone(e.montre(), e.vx, e.vy)
    m = e.masque()
    e.ok('%s : la dernière image reste' % f.nom, images.numero(z, m, f.n - 1) >= 0 and images.ids[images.numero(z, m, f.n - 1)] == images.ids[f.n - 1],
         images.ecart(z, m))
    if fermer:
        _fermer_video(e)


def _fermer_video(e):
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    e.banc.touche(ECHAP)
    e.attendre(30)
    e.ok('Échap ferme la fenêtre', localiser(e.montre()) is None, 'capture %s' % e.capture('echap'))


def _scenario1(nom, noyau, films, **kw):
    e = EV(nom, noyau, films)
    e.demarrer_v()
    for f in films:
        _lire1(e, f, **kw)
    e.ok('file de son jamais débordée', e.banc.cpu.aud_ovf == 0, 'aud_ovf = 1')
    return e


def V30_v1_mono(noyau):
    """IMV1 1 bit (mot 10 = 0x000F), x 1,875, bandes noires : image, ordre, son, titre, fin."""
    return _scenario1('V30', noyau, [film1('MONO.IMV', 'mono', 150, graine=30)])


def V31_v1_couleurs_mot10(noyau):
    """IMV1 1 bit : fond et encre pris dans le mot 10 (deux autres paires)."""
    return _scenario1('V31', noyau, [film1('M1E.IMV', 'mono', 60, graine=31, mot10=0x001E), film1('MC2.IMV', 'mono', 60, graine=32, mot10=0x00C2)])


def V32_v1_cases(noyau):
    """IMV1 1 bit + deux couleurs par case : attributs sans image, image sans attributs."""
    return _scenario1('V32', noyau, [film1('CASE.IMV', 'case', 150, graine=33)])


def V33_v1_cga(noyau):
    """IMV1 4 bits, 16 couleurs CGA, x 2,5 : toute la fenêtre."""
    return _scenario1('V33', noyau, [film1('CGA.IMV', 'cga', 120, graine=34)])


def V34_v1_palette(noyau):
    """IMV1 4 bits avec la palette du fichier (n x 17 puis RGB565)."""
    return _scenario1('V34', noyau, [film1('PAL.IMV', 'pal', 120, graine=35)])


def V35_v1_double_tampon(noyau):
    """IMV1 4 bits à double tampon, avec et sans palette."""
    return _scenario1('V35', noyau, [film1('DOUBLE.IMV', 'double', 120, graine=36), film1('DCGA.IMV', 'double_cga', 90, graine=37)])


def V36_v1_cadences_lentes(noyau):
    """10 et 15 images/s : le son de l'enregistrement 0 dépasse 1 024 mots."""
    return _scenario1('V36', noyau, [film1('C10.IMV', 'case', 60, fps=10, graine=38), film1('Q15.IMV', 'double', 90, fps=15, graine=39)])


def V37_v1_sans_son(noyau):
    """IMV1 sans son (horloge du système), 30 et 15 images/s."""
    return _scenario1('V37', noyau, [film1('MUET1.IMV', 'mono', 150, son=False, graine=40), film1('MUET4.IMV', 'double', 90, fps=15, son=False, graine=41)],
                      part=0.9)


def V38_v1_vrais_teto(noyau):
    """10 s de TETO4, TETO5 et TETOC."""
    return _scenario1('V38', noyau, [reel1(n) for n in ('TETO4.IMV', 'TETO5.IMV', 'TETOC.IMV')], part=0.9)


def V39_v1_vrais_autres(noyau):
    """10 s de BADAPPLE, jami et PYRA-FLI (sans son)."""
    return _scenario1('V39', noyau, [reel1(n) for n in ('BADAPPLE.IMV', 'jami.IMV', 'PYRA-FLI.IMV')], part=0.9)


def V40_v1_espace_reprise_fermeture(noyau):
    """double tampon : Espace (pause, reprise), Espace à la fin (reprise du début), Échap pendant la lecture, relance."""
    f = film1('DOUBLE.IMV', 'double', 120, graine=36)
    e = EV('V40', noyau, [f])
    e.demarrer_v()
    e.activer_terminal()
    m0 = e.mem()
    images = e.video(f)
    rec = e.suivre(images, 60)
    e.banc.touche(ESPACE)
    e.son_arrete('pause', delai=20, duree=10)
    p = e.suivre(images, 60)
    n0 = e.son.lire()
    e.ok('pause : image immobile et juste', len({r[0] for r in p}) == 1 and p[0][0] >= 0, 'images vues : %s' % sorted({r[0] for r in p}))
    e.titre_est('pause', 'DOUBLE.IMV (pause)')
    e.ok('pause : pas un échantillon de plus', e.son.lire() == n0 == p[0][1], 'de %d à %d' % (p[0][1], e.son.lire()))
    e.banc.touche(ESPACE)
    rec += e.suivre(images, 30)
    e.titre_est('reprise', 'DOUBLE.IMV')
    e.suivre_fin(images, rec=rec)
    e.verifier_images('avec une pause', images, rec, part=0.9, retard=False)
    e.verifier_son('avec une pause', f.echantillons)
    e.banc.touche(ESPACE)                                        # du début : les deux tampons repartent de zéro
    r2 = e.suivre(images, int(f.duree * 96) + 300, stop=lambda r: r[-1][0] == f.n - 1 and e.son.lire() >= 2 * len(f.echantillons))
    e.attendre(30)
    k = [x[0] for x in r2 if x[0] >= 0]
    e.ok('Espace à la fin : on repart des premières images', any(x < 20 for x in k), 'images vues : %s' % k[:12])
    e.ok('second passage : jamais d\'image fausse', all(x[0] >= 0 for x in r2[20:]), '%d captures fausses' % sum(x[0] < 0 for x in r2[20:]))
    e.verifier_son('les deux passages', f.echantillons * 2)
    _fermer_video(e)
    e.egal('places, fenêtres et mémoire graphique rendues', e.mem()[:4], m0[:4])
    images = e.video(f)
    e.suivre(images, 60)
    e.cliquer_titre(e.vx + 100, e.vy - 11)
    e.banc.touche(ECHAP)
    e.son_arrete('Échap pendant la lecture')
    e.ok('Échap pendant la lecture : plus de fenêtre', localiser(e.montre()) is None, 'capture %s' % e.capture('echap'))
    e.sans_video('après la fermeture')
    images = e.video(f)
    e.suivre_fin(images)
    e.verifier_son('relancée', f.echantillons)
    _fermer_video(e)
    images = e.video(f)
    e.suivre(images, 45)
    e.fermer_au_menu()
    e.son_arrete('« Fermer » du menu')
    e.sans_video('après « Fermer »')
    return e


def V41_v1_plein_ecran(noyau):
    """F : PLAY.IMX depuis le début ; au retour, pause là où elle en était ; Espace reprend sans mot perdu."""
    f = film1('PAL.IMV', 'pal', 300, graine=42)
    e = EV('V41', noyau, [f])
    e.demarrer_v()
    images = e.video(f)
    e.suivre(images, 120)
    e.banc.touche(BA.hid_lettre('f'))

    def attendre_mode(m):
        for _ in range(400):
            e.attendre(1)
            if e.banc.etat_affichage()['disp'] & 3 == m:
                return True
        return False
    if not e.ok('F : plein écran de PLAY.IMX (mode 16 couleurs)', attendre_mode(0), str(e.banc.etat_affichage())):
        return e
    e.attendre(120)
    e.banc.touche(ESPACE)
    if not e.ok('une touche : le bureau revient', attendre_mode(1), str(e.banc.etat_affichage())):
        return e
    e.attendre(30)
    tout = bytes(e.son.ech)
    i = tout.find(f.echantillons[:64], 64)
    e.ok('le plein écran joue depuis le début du fichier', i > 0 and diff_octets(tout[i:i + ECH], f.echantillons[:ECH]) == '',
         'le début du fichier n\'est pas rejoué après F (%d échantillons en tout)' % len(tout))
    if i < 0:
        return e
    e.ok('avant F : le son du fichier', tout[:i] == f.echantillons[:i], diff_octets(tout[:i], f.echantillons[:i]))
    p = e.suivre(images, 60)
    due = f.due(i)
    e.ok('au retour : image juste et immobile, là où elle en était', len({r[0] for r in p}) == 1 and abs(p[0][0] - due) <= 8,
         'images vues %s, attendu environ %d' % (sorted({r[0] for r in p}), due))
    e.titre_est('au retour', 'PAL.IMV (pause)')
    e.son_arrete('au retour', delai=1, duree=60)
    q = e.son.lire()
    e.banc.touche(ESPACE)
    r = e.suivre_fin(images)
    e.ok('après la reprise : jamais d\'image fausse', all(x[0] >= 0 for x in r[10:]), '%d captures fausses' % sum(x[0] < 0 for x in r[10:]))
    e.son.lire()
    reste = bytes(e.son.ech[q:])
    s = f.echantillons.find(reste[:64]) if len(reste) >= 64 else -1
    e.ok('Espace : la suite du son jusqu\'à la fin', s >= 0 and reste == f.echantillons[s:], 'repris à %d : %s' % (s, diff_octets(reste, f.echantillons[s:] if s >= 0 else f.echantillons)))
    e.egal('aucun mot perdu ni rejoué au passage en plein écran (échantillon de reprise)', s, i)
    return e


def V42_v1_cachee(noyau):
    """cachée en entier puis visible (double tampon, puis couleurs par case) : pause, reprise seule, images justes."""
    films = [film1('DOUBLE.IMV', 'double', 240, graine=43), film1('CASE.IMV', 'case', 240, graine=44)]
    e = EV('V42', noyau, films)
    e.demarrer_v()
    for f in films:
        e.activer_terminal()
        images = e.video(f)
        e.suivre(images, 30)
        _couvrir(e, e.vx - 5, e.vy, VL, 333)
        e.son_arrete('%s cachée en entier' % f.nom, delai=30)
        e.titre_est('cachée : le titre ne change pas', f.nom, sous_terminal=True)
        _decouvrir(e)
        e.son_reprend('%s découverte' % f.nom)
        r = e.suivre(images, 30, [e.terminal_rect()])
        e.verifier_images('%s découverte' % f.nom, images, r, part=0, fin=False, retard=False)
        e.suivre_fin(images, [e.terminal_rect()])
        e.verifier_son('%s cachée puis visible' % f.nom, f.echantillons)
        z, _ = zone(e.montre(), e.vx, e.vy)
        m = e.masque([e.terminal_rect()])
        e.ok('%s : jusqu\'à la dernière image' % f.nom, images.numero(z, m, f.n - 1) == f.n - 1, images.ecart(z, m))
        _fermer_video(e)
    return e


def V43_v1_lune_vague(noyau):
    """avec Lune et Vague : images exactes, son complet."""
    f = film1('DOUBLE.IMV', 'double', 300, graine=45)
    e = EV('V43', noyau, [f])
    e.demarrer_v()
    e.ouvrir(('lune', 'vague'))
    images = e.video(f)
    rec = e.suivre_fin(images, marge=2.5)
    e.verifier_images('avec Lune et Vague', images, rec, part=0.8, retard=False)
    e.verifier_son('avec Lune et Vague', f.echantillons, trous_max=ECH // 5)
    p = e.ps()
    e.ok('Lune, Vague et la vidéo vivent encore', all(n in p for n in ('LUNE', 'VAGUE', 'VIDEO')), str(p))
    return e


def V44_v1_commandes_longues(noyau):
    """cp, cat et cc pendant la lecture d'un film à couleurs par case."""
    f = film1('CASE.IMV', 'case', 660, graine=46)
    gros = SD8.donnees_motif(150000)
    texte = b''.join(b'ligne %04d abcdefghijklmnopqrstuvwxyz\n' % i for i in range(400))
    e = EV('V44', noyau, [f], fichiers=[('f', 'BIG.BIN', gros), ('f', 'BIG.TXT', texte)], cc=True)
    e.demarrer_v()
    images = e.video(f)
    e.suivre(images, 30)
    for cmd, attente in (('cp big.bin x.bin', 1200), ('cat big.txt', 2400), ('cc bonjour.c', 3600)):
        e.activer_terminal()
        e.efface()
        s0, t0 = e.son.lire(), e.son.trous
        r = e.cmd(cmd, max_images=attente, lignes=18)
        e.son.lire()
        e.ok('%s : le Terminal rend son invite' % cmd, r.ok, str(r.lignes[-3:]))
        e.note('%s : %.0f ms de silence' % (cmd, 1000 * (e.son.trous - t0) / ECH))
        b = e.suivre(images, 40, [e.terminal_rect()])
        e.ok('%s : ensuite le son et les images continuent' % cmd, e.son.lire() > s0 and b[-1][0] > b[0][0] + 5, 'images de %d à %d' % (b[0][0], b[-1][0]))
        e.verifier_images('après %s' % cmd, images, b, part=0, fin=False, retard=True)
    e.suivre_fin(images, [e.terminal_rect()])
    e.verifier_son('avec cp, cat et cc', f.echantillons)
    e.egal('cp : la copie est juste', e.fichier('X.BIN'), gros)
    return e


def V45_v1_faux(noyau):
    """drapeaux ou dimensions impossibles, en-tête coupé : « pas une vidéo », code 1, pas de fenêtre."""
    a, b = film1('MONO.IMV', 'mono', 60, graine=2), film1('CGA.IMV', 'cga', 60, graine=2)
    faux = F1.faux(a, b)
    e = EV('V45', noyau, [a], fichiers=[('f', n, o) for n, (o, _) in faux.items()])
    e.demarrer_v()
    for n, (_, quoi) in faux.items():
        _refus_video(e, quoi, 'video %s' % n.lower())
    images = e.video(a)
    e.suivre_fin(images)
    e.verifier_son('ensuite, un bon film joue', a.echantillons)
    return e


def _abimes1(nom, noyau, base, cas):
    e = EV(nom, noyau, fichiers=[('f', n, o) for n, (o, _, _) in cas.items()])
    e.demarrer_v()
    images = images_de(base)
    for fich, (_, dernier, quoi) in cas.items():
        e.activer_terminal()
        e.taper_cmd('video %s &' % fich.lower())
        try:
            e.ouvrir_video(quoi=quoi)
        except S8.Bloque:
            continue
        rec = e.suivre(images, 200)
        k = rec[-1][0]
        juste = k >= 0 and any(images.ids[j] == images.ids[k] for j in range(dernier + 1))
        e.ok('%s : une image juste reste (au plus la %d)' % (quoi, dernier), juste, 'attendu %d, vu %d (-1 : aucune image du film) ; capture %s'
             % (dernier, k, '' if juste else e.capture('abime')))
        if 0 <= k < dernier:
            e.note('%s : reste sur l\'image %d, la dernière juste est %d' % (quoi, k, dernier))
        e.ok('%s : jamais d\'image fausse' % quoi, all(r[0] >= 0 for r in rec[60:]), '%d captures fausses' % sum(r[0] < 0 for r in rec[60:]))
        e.titre_est(quoi, '%s (erreur)' % fich)
        e.son_arrete(quoi, delai=10, duree=60)
        vu = bytes(e.son.ech)
        limite = 2 * sum(len(m) for m in base.mots[:dernier + 2])       # au plus le son des enregistrements jusqu'au fautif
        e.ok('%s : le son joué est un début du son du fichier' % quoi, len(vu) <= limite and vu == base.echantillons[:len(vu)],
             diff_octets(vu, base.echantillons[:min(len(vu), limite)]))
        _fermer_video(e)
    e.sans_video('après les films abîmés')
    e.essai('l\'OS répond toujours', 'echo fini', ['fini'], 0)
    e.fsck_propre()
    return e


def V46_v1_abimes_mono(noyau):
    """1 bit : jeton qui déborde, type 3, fin trop tôt, coupé : dernière image juste, « (erreur) »."""
    base = film1('MONO.IMV', 'mono', 60, graine=2)
    return _abimes1('V46', noyau, base, F1.abimes(base, 20))


def V47_v1_abimes_couleur(noyau):
    """les mêmes défauts en 4 bits à double tampon et en couleurs par case (attributs qui débordent)."""
    d, c = film1('DOUBLE.IMV', 'double', 60, graine=2), film1('CASE.IMV', 'case', 60, graine=2)
    a = F1.abimes(d, 20)
    e = _abimes1('V47a', noyau, d, {n: a[n] for n in ('DEBS.IMV', 'DEBR.IMV', 'TYPE3.IMV', 'COUPE.IMV')})
    premier = e
    premier.jeter()
    a = F1.abimes(c, 20)
    e = _abimes1('V47b', noyau, c, {n: a[n] for n in ('ATTDEB.IMV', 'DEBC.IMV', 'TYPE3.IMV')})
    e.res = premier.res + e.res
    return e


def V48_v1_medias(noyau):
    """par « Médias » : un clic sur un IMV1 le joue en fenêtre ; « medias NOM.IMV & » aussi."""
    f = film1('PAL.IMV', 'pal', 150, graine=47)
    e = EV('V48', noyau, [f])
    e.demarrer_v()
    _medias(e)
    _cliquer_nom(e, 'PAL.IMV')
    e.ouvrir_video(quoi='clic dans Médias')
    _lire1(e, f, part=0.8, retard=False, images=images_de(f))
    for q in e.ps().get('MEDIAS', []):
        e.activer_terminal()
        e.cmd('kill %d' % q)
    e.taper_cmd('medias pal.imv &')
    e.ouvrir_video(quoi='medias pal.imv &')
    images = images_de(f)
    e.suivre_fin(images)
    e.verifier_son('par « medias NOM »', f.echantillons)
    e.titre_est('par « medias NOM »', 'PAL.IMV (fini)')
    return e


SCENARIOS = [V01_image_titre_fin, V02_vitesse_30, V03_vitesse_24, V04_sans_son, V05_vrais_films, V06_espace, V07_reprise_du_debut, V08_echap, V09_fermer,
             V10_plein_ecran, V11_fenetre_glissee, V12_recouverte_en_partie, V13_cachee_en_entier, V14_presque_cachee, V15_autre_bureau,
             V16_lune_vague_horloge, V17_commandes_longues, V18_priorite_valeurs, V19_priorite_effets, V20_priorite_fermer, V21_priorite_fichier,
             V22_video_protegee, V23_fichiers_faux, V24_fichiers_abimes, V25_deuxieme_video, V26_memoire_intacte, V27_medias,
             V28_medias_sans_video_et_imv1, V29_dossiers,
             V30_v1_mono, V31_v1_couleurs_mot10, V32_v1_cases, V33_v1_cga, V34_v1_palette, V35_v1_double_tampon, V36_v1_cadences_lentes,
             V37_v1_sans_son, V38_v1_vrais_teto, V39_v1_vrais_autres, V40_v1_espace_reprise_fermeture, V41_v1_plein_ecran, V42_v1_cachee,
             V43_v1_lune_vague, V44_v1_commandes_longues, V45_v1_faux, V46_v1_abimes_mono, V47_v1_abimes_couleur, V48_v1_medias]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apps', default=os.path.join(IRCH, 'build', 'os'))
    ap.add_argument('--noyau', default=None)
    ap.add_argument('--medias', default=S9.MEDIAS[0])
    ap.add_argument('--sortie', default=SORTIE)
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
    regler_sorties(a.sortie)
    T.CFG['apps'] = os.path.abspath(a.apps)
    S9.MEDIAS[0] = os.path.abspath(a.medias)
    noyau = os.path.abspath(a.noyau or os.path.join(a.apps, 'IRCHYS.IMX'))
    if not BA.CA.principal_verifie():
        return 2
    print('noyau %s\nprogrammes %s\nsortie %s' % (noyau, T.CFG['apps'], SORTIE), flush=True)
    compiler_programmes()
    ok = tot = 0
    echecs = []
    for f in choisis:
        print('== %s : %s' % (f.__name__, f.__doc__.split('\n')[0]), flush=True)
        e = None
        try:
            e = f(noyau)
            res = e.res
        except Exception as ex:          # noqa: BLE001  (Bloque compris : on garde les cas déjà joués)
            if not isinstance(ex, S8.Bloque):
                traceback.print_exc()
            res = list(EV.dernier.res) if EV.dernier else []
            res.append((False, 'scénario interrompu', '%s : %s' % (type(ex).__name__, str(ex)[:300])))
            print('   ECHEC scénario interrompu -> %s' % str(ex)[:300])
        if EV.dernier:
            EV.dernier.jeter()
            EV.dernier = None
        n = sum(1 for r in res if r[0])
        print('   -> %s : %d/%d' % (f.__name__, n, len(res)), flush=True)
        tot += len(res)
        ok += n
        echecs += ['[%s] %s : %s' % (f.__name__[:3], r[1], str(r[2])[:400]) for r in res if not r[0]]
    for t in echecs:
        print('   ECHEC %s' % t)
    print('%d/%d, ECHECS : %d' % (ok, tot, len(echecs)))
    return 1 if echecs else 0


_init = EV.__init__


def _init_note(self, *a, **kw):
    EV.dernier = self                    # pour garder les résultats d'un scénario interrompu
    _init(self, *a, **kw)


EV.dernier = None
EV.__init__ = _init_note


if __name__ == '__main__':
    sys.exit(main())
