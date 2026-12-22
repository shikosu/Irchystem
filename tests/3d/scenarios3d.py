#!/usr/bin/env python3
"""scenarios3d.py : les scénarios du banc 3D (rapport 07 §4), écrits d'après le CONTRAT seul (07 + 05 §6 + 04 + 16 §11), sans lire lib/trois_d.* ni os/.

    python3 scenarios3d.py --noyau IRCHYS.IMX [--faux] [--liste] [S70 S71 ...]

--faux-lune : ma fausse Lune (fauxlune.py) pour essayer les scénarios S75-S78 ; --apps DIR : où chercher LUNE.IRX.
--faux : ma propre bibliothèque tests/3d/faux/trois_d.h (pour essayer le banc) ; sinon lib/trois_d.h (la vraie).
Le programme d'essai M3D.IRX (progs3d.py) appelle sinus, cosinus, tourner, composer, voir, dessiner sur ordre reçu par l'UART. Les commandes que la
bibliothèque envoie à la carte (SET_VIEW, SET_MATRIX, VERTEX, LINE_V) sont relues dans le journal de la carte de l'émulateur."""
import argparse
import os
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'apps'))
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
import numpy as np      # noqa: E402
import ref3d as R       # noqa: E402
import progs3d as P3    # noqa: E402
import scenarios6 as S6 # noqa: E402
import banc as BA       # noqa: E402
import gfx_model as G   # noqa: E402
import lune as LU       # noqa: E402
import fauxlune         # noqa: E402

SORTIE = os.path.join(ICI, 'sortie')
CFG = dict(faux=False)
ZX, ZY = 45, 62                # zone utile de M3D (fenêtre seule en (40, 40))
L = P3.LARGE


class Saute(Exception):
    pass


def decoder(mots, lv=True):
    """Le journal des mots écrits dans GFX_CMD -> [(offset, code, p, args)] avec les longueurs du modèle de la carte (étape 10 : 0x1F = 2 mots)."""
    lon = dict(G.LONGUEURS_LV if lv else G.LONGUEURS_TEX)
    out, i, n = [], 0, len(mots)
    while i < n:
        h = mots[i]
        code, p = h >> 8, h & 255
        k = lon.get(code)
        if k is None:
            i += 1
            continue
        if i + k > n:
            break
        out.append((i, code, p, [int(x) for x in mots[i + 1:i + k]]))
        i += k
    return out


def s16(v):
    v &= 0xFFFF
    return v - 65536 if v & 0x8000 else v


class Essai3(S6.Essai6):
    def __init__(self, nom, noyau, etape=10, plus=()):
        S6.EXTRA_DIRS[:] = [P3.GEN]
        super().__init__(nom, noyau, ['M3D=M3D.IRX'] + ['%s=%s.IRX' % (p.capitalize(), p) for p in plus], ['M3D.IRX'] + ['%s.IRX' % p for p in plus], etape=etape)
        self.lv = etape >= 10

    def demarrer3(self):
        ok = self.boot(1, 20)
        self.p = self.pointeur_mesure()
        self.parker()
        self.banc.images(4)
        return ok

    def cmd(self, ligne, max_images=300):
        return self.api('M3D', ligne, max_images)

    def zone3(self):
        return self.zone(ZX, ZY, L, L)

    def journal(self):
        return self.banc.gfx.cmd_log

    def dessiner_vue(self, ligne):
        """Envoie une commande de dessin (D k, E k, G) ; rend (messages, commandes décodées de cette commande, zone 300 x 300 à l'écran)."""
        self.banc.images(2)
        deb = len(self.journal())
        m = self.cmd(ligne)
        self.banc.images(8)
        mots = list(self.journal())
        cmds = [c for c in decoder(mots, self.lv) if c[0] >= deb]
        return m, cmds, self.zone3()


# ---------------------------------------------------------------- géométrie attendue
def pts_cube(k):
    """Les 8 sommets du cube vus par la caméra immobile en (0, 0, −600) sous l'angle k : (xs, ys) en pixels FLOTTANTS dans la zone 300 x 300, et ze."""
    Rm = R.rot(*P3.VUES[k])
    out = []
    for i in range(8):
        v = R.CUBE_S[3 * i:3 * i + 3]
        xe, ye, ze = [sum(Rm[r][c] * v[c] for c in range(3)) + (600 if r == 2 else 0) for r in range(3)]
        out.append((L / 2 + P3.FOCALE * xe / ze, L / 2 - P3.FOCALE * ye / ze, ze))
    return out


def masque_segments(segs, w=L, h=L):
    """Pixels sur des segments (x0, y0, x1, y1 flottants) : échantillonnage tous les 0,25 px, arrondi au pixel qui contient le point."""
    m = np.zeros((h, w), dtype=bool)
    for (x0, y0, x1, y1) in segs:
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * 4) + 2
        for t in np.linspace(0, 1, n):
            x, y = int(np.floor(x0 + (x1 - x0) * t)), int(np.floor(y0 + (y1 - y0) * t))
            if 0 <= x < w and 0 <= y < h:
                m[y, x] = True
    return m


def dilater(m, r):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def comparer_traces(e, texte, zone, segs, png=None):
    """Les pixels allumés de l'écran sont à 1 px d'un segment attendu (99 %) et à 2 px (tous) ; chaque segment attendu a des pixels allumés près de lui."""
    reel = zone != 0
    att = masque_segments(segs)
    a1, a2 = dilater(att, 1), dilater(att, 2)
    hors1 = int((reel & ~a1).sum())
    hors2 = int((reel & ~a2).sum())
    r1 = dilater(reel, 1)
    manque = int((att & ~dilater(reel, 2)).sum())
    n = int(reel.sum())
    ok = n > 0 and hors2 == 0 and hors1 <= max(1, n // 100) and manque <= max(2, int(att.sum()) // 100)
    if not ok and png:
        os.makedirs(SORTIE, exist_ok=True)
        S6.S5.png(png + '_reel.png', np.where(reel, 0xFFFFFF, 0).astype(np.uint32))
        S6.S5.png(png + '_modele.png', np.where(att, 0xFFFFFF, 0).astype(np.uint32))
    e.ok('%s : écart au tracé en flottants ≤ 1 pixel (%d pixels allumés, %d à plus de 1 px, %d à plus de 2 px, %d manquants)' % (texte, n, hors1, hors2, manque), ok,
         'voir %s_*.png' % png if png else '')
    return ok


# ======================================================================================================
def S70_math_im1(noyau):
    """trois_d compilé par cc et exécuté sur l'IM-1 (16 bits) : sinus, cosinus, tourner, composer contre les flottants (rapport 07 §1, §4)."""
    e = Essai3('S70', noyau)
    if not e.demarrer3():
        return e
    m = e.cmd('S', max_images=900)
    if m is None:
        return e
    S = {int(x[2]): (int(x[3]), int(x[4])) for x in m if x[1] == 'S'}
    e.ok('sinus et cosinus répondent pour les 256 angles', len(S) == 256, str(len(S)))
    mauv = [a for a in S if S[a] != (R.sin_q14(a), R.cos_q14(a))] if len(S) == 256 else [-1]
    e.ok('sinus et cosinus de 0 à 255 sur l\'IM-1 : exacts (table arrondie au plus proche ; produits sur 16 bits) : %d écarts' % len(mauv), not mauv, mauv[:5])
    mauv_t, mauv_c = [], []
    for (a, b, c) in ((0, 0, 0), (64, 0, 0), (0, 64, 0), (0, 0, 64), (10, 20, 30), (37, 200, 91), (255, 1, 128), (128, 128, 128), (100, 200, 30), (1, 2, 3), (-20, 15, 7)):
        mm = e.cmd('T %d %d %d' % (a, b, c))
        if not mm:
            continue
        v = [int(x) for x in [x for x in mm if x[1] == 'T'][0][5:14]]
        if v != R.tourner_q(a, b, c):
            mauv_t.append(((a, b, c), v, R.tourner_q(a, b, c)))
    e.ok('tourner sur l\'IM-1 : m9 = Rz·(Ry·Rx) EXACTEMENT, produits (Σ + 8192) >> 14 sur 32 bits (%d écarts)' % len(mauv_t), not mauv_t, str(mauv_t[:1]))
    for (a1, a2) in (((10, 20, 30), (37, 200, 91)), ((64, 0, 0), (0, 64, 0)), ((255, 1, 128), (100, 200, 30))):
        mm = e.cmd('C %d %d %d %d %d %d' % (a1 + a2))
        if not mm:
            continue
        v = [int(x) for x in [x for x in mm if x[1] == 'C'][0][2:11]]
        if v != R.i3(R.tourner_q(*a1), R.tourner_q(*a2)):
            mauv_c.append((a1, a2, v))
    e.ok('composer sur l\'IM-1 : m9 = a9·b9 EXACTEMENT (%d écarts)' % len(mauv_c), not mauv_c, str(mauv_c[:1]))
    return e


def S71_cube_8_angles(noyau, etape=10):
    """Un cube vu sous 8 angles, caméra immobile : commandes envoyées à la carte (SET_VIEW, SET_MATRIX, VERTEX, LINE_V) et image à l'écran (rapport 07 §1, §4)."""
    e = Essai3('S71', noyau, etape)
    if not e.demarrer3():
        return e
    attendu_lv = R.lineV_attendus(R.CUBE_A)
    aretes = {frozenset((R.CUBE_A[2 * i], R.CUBE_A[2 * i + 1])) for i in range(12)}
    images = []
    for k in range(8):
        m, cmds, zone = e.dessiner_vue('D %d' % k)
        if m is None:
            return e
        images.append(zone)
        tag = 'vue %d (angles %s)' % (k, P3.VUES[k])
        vw = [c for c in cmds if c[1] == 0x12]
        mx = [c for c in cmds if c[1] == 0x11]
        vt = [c for c in cmds if c[1] == 0x13]
        lv = [c for c in cmds if c[1] == 0x1F]
        ln = [c for c in cmds if c[1] == 0x04]
        if e.lv:
            e.ok('%s : voir() envoie SET_VIEW : centre (cx, cy) = (150, 150) en S12.4 = 2400, focale %d, K = 256, NEAR = 1' % (tag, P3.FOCALE),
                 bool(vw) and s16(vw[-1][3][0]) == 2400 and s16(vw[-1][3][1]) == 2400 and vw[-1][3][2] & 0x3FF == P3.FOCALE and vw[-1][3][3] == 256 and vw[-1][3][4] == 1,
                 str(vw[-1][3] if vw else 'aucun'))
            e.ok('%s : un SET_MATRIX' % tag, len(mx) == 1, str(len(mx)))
            if mx:
                a = [s16(w) for w in mx[-1][3]]
                mt, tt = R.dessiner_q(R.tourner_q(*P3.VUES[k]), (0, 0, 0), (0, 0, -600, 0, 0))
                e.ok('%s : SET_MATRIX = V·m9 EXACTEMENT (caméra de cap 0, site 0 : V = identité, donc la matrice de tourner()) et t = V·(objet − caméra) = (0, 0, 600)' % tag,
                     a[:9] == mt and a[9:12] == tt, '%s contre %s' % (a, mt + tt))
            sommets = [(s16(c[3][0]), s16(c[3][1]), s16(c[3][2])) for c in vt]
            e.ok('%s : 8 VERTEX numérotés 0 à 7, dans l\'ordre, aux coordonnées du cube' % tag, [(c[2],) + s for c, s in zip(vt, sommets)] == [(i,) + tuple(R.CUBE_S[3 * i:3 * i + 3]) for i in range(8)],
                 '%d VERTEX' % len(vt))
            e.ok('%s : les VERTEX ont la couleur de l\'objet (BLANC)' % tag, all(c[3][3] == 0xFFFF for c in vt))
            cache = {c[2]: tuple(s16(x) for x in c[3][:3]) for c in vt}
            vid = {tuple(R.CUBE_S[3 * i:3 * i + 3]): i for i in range(8)}
            vus = []
            for c in lv:
                i0, i1, i2 = c[2], c[3][0] >> 8, c[3][0] & 255
                for (a, b) in ((i0, i1),) + (((i1, i2),) if i2 != i1 else ()):
                    if a in cache and b in cache:
                        vus.append(frozenset((vid.get(cache[a], -1), vid.get(cache[b], -1))))
                    else:
                        vus.append(frozenset((-1, -1)))
            suite = [(c[2], c[3][0] >> 8, c[3][0] & 255) for c in lv]
            e.ok('%s : les LINE_V relient exactement les 12 arêtes du cube, chacune une fois (%d arêtes vues)' % (tag, len(vus)), len(vus) == 12 and set(vus) == aretes, str(sorted(map(sorted, vus)))[:200])
            e.ok('%s : les %d LINE_V partent dans l\'ordre de la liste : deux arêtes qui se suivent (a→b, b→c) = LINE_V(a, b, c), une seule = LINE_V(a, b, b) (§1.3)' % (tag, len(attendu_lv)),
                 suite == attendu_lv, '%s contre %s' % (suite, attendu_lv))
            e.ok('%s : pas de LINE (la carte connaît LINE_V)' % tag, not ln, str(len(ln)))
        else:
            e.ok('%s : carte sans LINE_V : aucun mot 0x1F, 12 lignes tracées par LINE (repli du noyau) ou par la carte' % tag, not lv and len(ln) + len(vt) > 0, '%d LINE %d LINE_V' % (len(ln), len(lv)))
        pc = pts_cube(k)
        segs = [(pc[a][0], pc[a][1], pc[b][0], pc[b][1]) for a, b in (tuple(sorted(x)) for x in aretes)]
        comparer_traces(e, tag + ' : écran', zone, segs, os.path.join(SORTIE, 'S71_%d_%d' % (etape, k)))
    e.images_cube = images
    return e


def S72_sans_lineV(noyau):
    """Sans LINE_V (carte de l'étape 9) : « même dessin » (rapport 07 §1) : les 8 vues de S71 sont identiques à celles de la carte de l'étape 10, pixel pour pixel."""
    e10 = S71_cube_8_angles(noyau, 10)
    e10.fin()
    e9 = S71_cube_8_angles(noyau, 9)
    for k in range(8):
        a, b = e10.images_cube[k], e9.images_cube[k]
        e9.ok('vue %d : image identique avec et sans LINE_V (pixel pour pixel)' % k, (a == b).all(), '%d pixels différents' % int((a != b).sum()))
    for r in e10.res:
        e9.res.append(r)
    e9.nom = 'S72'
    return e9


def S73_variantes_camera(noyau):
    """Caméra déplacée et tournée : la matrice est une rotation, la translation a pour norme la distance caméra-objet, les arêtes sont les mêmes."""
    e = Essai3('S73', noyau)
    if not e.demarrer3():
        return e
    for k, (cx, cy, cz, cap, site) in enumerate(P3.CAMS):
        m, cmds, zone = e.dessiner_vue('E %d' % k)
        if m is None:
            return e
        tag = 'caméra %d en (%d, %d, %d), cap %d, site %d' % (k, cx, cy, cz, cap, site)
        mx = [c for c in cmds if c[1] == 0x11]
        vt = [c for c in cmds if c[1] == 0x13]
        e.ok('%s : un SET_MATRIX, 8 VERTEX' % tag, len(mx) == 1 and len(vt) == 8, '%d %d' % (len(mx), len(vt)))
        if not mx:
            continue
        a = [s16(w) for w in mx[-1][3]]
        mt, tt = R.dessiner_q(R.tourner_q(0, 0, 0), (0, 0, 0), (cx, cy, cz, cap, site))
        e.ok('%s : SET_MATRIX = V·m9 et t = V·(objet − caméra) EXACTEMENT, V = Rx(site)·Ry(−cap) (§1.2)' % tag, a[:9] == mt and a[9:12] == tt, '%s contre %s' % (a, mt + tt))
        # l'écran : projection en flottants des sommets par cette matrice (les caméras regardent le cube : tout est devant, ze > 0)
        pts = []
        for i in range(8):
            v = R.CUBE_S[3 * i:3 * i + 3]
            xe, ye, ze = [sum(mt[3 * r + c] * v[c] for c in range(3)) / 16384.0 + tt[r] for r in range(3)]
            pts.append((L / 2 + P3.FOCALE * xe / ze, L / 2 - P3.FOCALE * ye / ze, ze))
        e.ok('%s : le cube est devant la caméra (profondeurs de %d à %d)' % (tag, min(p[2] for p in pts), max(p[2] for p in pts)), min(p[2] for p in pts) > 0, str(pts[:2]))
        aretes = [(R.CUBE_A[2 * i], R.CUBE_A[2 * i + 1]) for i in range(12)]
        if min(p[2] for p in pts) > 0 and all(0 <= p[0] < L and 0 <= p[1] < L for p in pts):
            comparer_traces(e, tag + ' : écran', zone, [(pts[a][0], pts[a][1], pts[b][0], pts[b][1]) for a, b in aretes], os.path.join(SORTIE, 'S73_%d' % k))
        else:
            e.note('%s : des sommets sortent de la zone de 300 x 300 : tracé non comparé' % tag)
    return e


def S74_grand_objet(noyau):
    """256 sommets (le maximum) dessinés en entier ; 320 sommets : dessiner() rend −1 (rapport 07 §1 v0.2)."""
    e = Essai3('S74', noyau)
    if not e.demarrer3():
        return e
    m, cmds, zone = e.dessiner_vue('G')
    if m is None:
        return e
    g = [x for x in m if x[1] == 'G'][0]
    na, ret = int(g[2]), int(g[3])
    gs = {}
    for j in range(16):
        for i in range(16):
            gs[(j * 16 + i)] = ((i - 8) * 15, 0, (j - 8) * 15)
    vid = {v: k for k, v in gs.items()}
    ar = []
    for j in range(16):
        for i in range(15):
            ar.append((j * 16 + i, j * 16 + i + 1))
    for i in range(16):
        for j in range(15):
            ar.append((j * 16 + i, (j + 1) * 16 + i))
    e.ok('l\'objet de l\'essai a 256 sommets et %d arêtes' % na, len(gs) == 256 and len(ar) == na, '%d %d' % (len(ar), na))
    e.ok('dessiner() rend 0 pour 256 sommets', ret == 0, str(ret))
    if e.lv:
        vt = [c for c in cmds if c[1] == 0x13]
        e.ok('256 VERTEX numérotés 0 à 255 dans l\'ordre', [c[2] for c in vt] == list(range(256)), '%d VERTEX' % len(vt))
        suite = [(c[2], c[3][0] >> 8, c[3][0] & 255) for c in cmds if c[1] == 0x1F]
        att = R.lineV_attendus([x for a in ar for x in a])
        e.ok('les %d arêtes partent en %d LINE_V dans l\'ordre de la liste (§1.3)' % (na, len(att)), suite == att, '%d LINE_V vus contre %d' % (len(suite), len(att)))
        Rm = R.rot(20, 10, 0)
        pts = {}
        for k, (x, y, z) in gs.items():
            xe, ye, ze = [sum(Rm[r][c] * (x, y, z)[c] for c in range(3)) + (500 if r == 2 else 0) for r in range(3)]
            pts[k] = (L / 2 + P3.FOCALE * xe / ze, L / 2 - P3.FOCALE * ye / ze)
        comparer_traces(e, 'grille de 256 sommets : écran', zone, [(pts[a][0], pts[a][1], pts[b][0], pts[b][1]) for a, b in ar], os.path.join(SORTIE, 'S74'))
    e.banc.uart()
    deb = len(e.journal())
    m = e.cmd('H')
    e.banc.images(8)
    if m is None:
        return e
    g = [x for x in m if x[1] == 'G'][0]
    e.ok('dessiner() rend −1 pour un objet de 320 sommets (plus de 256)', int(g[3]) == -1, str(g))
    autres = [c for c in decoder(list(e.journal()), e.lv) if c[0] >= deb and c[1] in (0x11, 0x13, 0x1F, 0x04)]
    e.note('dessiner(n = 320) a envoyé %d commandes de tracé (le contrat dit seulement qu\'il rend −1 ; attendu : aucune)' % len(autres))
    return e


# ======================================================================================================
#  Lune (rapport 07 §2) : jouée par script. Zone 700 x 356 ; fenêtre seule en (40, 40) : zone en (45, 62).
# ======================================================================================================
LX, LY = 45, 62


class EssaiLune(S6.Essai6):
    def __init__(self, nom, noyau):
        S6.EXTRA_DIRS[:] = [P3.GEN]
        super().__init__(nom, noyau, ['Lune=LUNE.IRX'], ['LUNE.IRX'])

    def zoneL(self):
        return self.zone(LX, LY, LU.W, LU.H)

    def demarrer_lune(self):
        self.boot(0, 150)
        self.p = self.pointeur_mesure()
        self.vers(LX + 350, LY + 150)             # le pointeur au milieu de la zone de jeu (au-dessus du module)
        self.banc.images(6)
        return True

    def lire(self, img=None):
        """Le tableau de bord lu à l'écran : dict(alt, vit, score, carb (en unités sur 1000, d'après la barre de 158 px), pos)."""
        z = self.zoneL() if img is None else img
        t = LU.tableau(z)
        b = LU.barre_carburant(z)
        return dict(alt=t.get('altitude'), vit=t.get('vitesse'), score=t.get('score'), carb=(b[1] * 1000.0 / 158 if b else None), pos=t['pos'])

    def etat(self):
        r = self.lire()
        return r['alt'], r['vit'], r['score'], (r['carb'] / 1000.0 if r['carb'] is not None else None)

    def ecrase(self, img=None):
        return bool(LU.chercher(self.zoneL() if img is None else img, '\xc9cras\xe9'))

    def commencer(self):
        self.banc.souris(0, 0, 1)
        self.banc.images(3)
        self.banc.souris(0, 0, 0)
        self.banc.images(3)

    def temps(self):
        return self.banc.cpu.cycles / 25.2e6


def centre_attendu(n):
    """x d'un texte de n caractères centré dans 700 px (maquette : 202 pour le texte de départ de 37 caractères)."""
    return (LU.W - 8 * n) // 2


def S75_lune_depart(noyau):
    """Lune au départ : « Un bouton de la souris pour commencer », module à 400, immobile, 1 000 de carburant, tableau de bord de la maquette (§3)."""
    e = EssaiLune('S75', noyau)
    e.demarrer_lune()
    z = e.zoneL()
    p = LU.chercher(z, LU.TEXTE_DEPART)
    e.ok('§3 Départ : « Un bouton de la souris pour commencer » est écrit dans la zone', bool(p), 'texte introuvable')
    if p:
        e.ok('§3 le texte de départ est centré, à y = 46 : en (%d, 46) (obtenu %s)' % (centre_attendu(len(LU.TEXTE_DEPART)), p[0]), abs(p[0][0] - centre_attendu(len(LU.TEXTE_DEPART))) <= 2 and p[0][1] == 46, str(p))
    t = LU.tableau(z)
    for cle in ('carburant', 'altitude', 'vitesse', 'score'):
        e.ok('§3 tableau de bord : le mot « %s » est écrit dans les 72 px du bas' % cle.capitalize(), t['pos'][cle] is not None, 'introuvable')
    brut = {}
    for cle, nl in (('altitude', 8), ('vitesse', 7), ('score', 5)):
        if t['pos'][cle]:
            brut[cle] = LU.lire_apres(z, t['pos'][cle][0], t['pos'][cle][1], nl, 10).strip()
    import re
    e.ok('§3 « Altitude  0400 » : 4 chiffres (obtenu %r)' % brut.get('altitude'), bool(re.fullmatch(r'\d{4}', brut.get('altitude', ''))), str(brut))
    e.ok('§3 « Vitesse  -0018 » : un signe puis 4 chiffres (obtenu %r)' % brut.get('vitesse'), bool(re.fullmatch(r'[+-]\d{4}', brut.get('vitesse', ''))), str(brut))
    e.ok('§3 « Score  0 » (obtenu %r)' % brut.get('score'), brut.get('score') == '0', str(brut))
    e.ok('§3 départ : altitude 400, immobile (obtenu %s, %s)' % (t.get('altitude'), t.get('vitesse')), t.get('altitude') is not None and 360 <= t['altitude'] <= 420 and t.get('vitesse') == 0, str(t))
    e.note('altitude de départ affichée : %s (le contrat : « module à l\'altitude 400 », le tableau donne « l\'altitude des pieds »)' % t.get('altitude'))
    bar = LU.barre_carburant(z)
    e.ok('§3 tableau de bord : barre de carburant de 160 x 16 bordée de noir, intérieur blanc de 158 px au départ (obtenu %s)' % (bar,), bar is not None and bar[1] >= 157, str(bar))
    if None not in (t.get('altitude'), t.get('vitesse'), t.get('score')) and bar:
        mod = LU.tableau_modele(t['altitude'], t['vitesse'], t['score'], bar[1])
        masque = np.ones(mod.shape, dtype=bool)
        for cle, nl in (('altitude', 8), ('vitesse', 7), ('score', 5)):
            x, y = t['pos'][cle]
            masque[y:y + 16, x + 8 * nl:x + 8 * (nl + 12)] = False
        dif = (mod != z) & masque
        dif[:LU.HV, :] = False
        e.ok('§3 le tableau de bord (72 px) est celui de la maquette au pixel près, hors des nombres (%d pixels différents)' % int(dif.sum()), int(dif.sum()) == 0,
             'boîte %s' % (np.argwhere(dif).min(0).tolist() + np.argwhere(dif).max(0).tolist() if dif.any() else ''))
    st = LU.stats_haut(z)
    zm = LU.stats_haut(S6.MO._zone(LU.W, LU.H, LU.B.lune(18))[:, :LU.W])
    e.ok('§3 le sol : fil de fer de 18 x 18 cases (pixels allumés : %d, maquette %d ; entre 0,4 et 2,5 fois)' % (st['sol'], zm['sol']), 0.4 * zm['sol'] <= st['sol'] <= 2.5 * zm['sol'], str(st))
    e.ok('§3 le module est dessiné au centre de la vue (pixels allumés autour du centre : %d, maquette %d ; au moins le tiers)' % (st['module'], zm['module']), st['module'] >= zm['module'] // 3, str(st))
    return e


def S76_lune_chute_libre(noyau):
    """Lune : un bouton pour commencer, chute libre de 30 s ± 1 s sans moteur (g ≈ 0,89), « Écrasé » centré à y = 46, un bouton pour recommencer."""
    e = EssaiLune('S76', noyau)
    e.demarrer_lune()
    r0 = e.lire()
    e.commencer()
    t0 = e.temps() - 6 / 60.0                     # le bouton est enfoncé 6 images avant la fin de commencer()
    p = LU.chercher(e.zoneL(), LU.TEXTE_DEPART)
    e.ok('§3 un bouton de la souris fait commencer : le texte de départ disparaît', not p, str(p))
    ech, ecrase = [], False
    for k in range(int(40 * 60 / 6)):
        e.banc.images(6)
        if k % 20 == 0:
            r = e.lire()
            ech.append((e.temps() - t0, r['alt'], r['vit'], r['carb'], r['score']))
        if k >= 120 and e.ecrase():                # pas avant 12 s
            ecrase = True
            break
        if k < 120 and k % 50 == 0 and e.ecrase():
            break
    duree = e.temps() - t0
    e.ok('§3 sans moteur le module s\'écrase : « Écrasé » apparaît (après %.2f s)' % duree, ecrase, 'pas de « Écrasé » en 40 s ; dernières lectures %s' % (ech[-3:],))
    if ecrase:
        e.ok('§3 la chute libre de 400 à l\'aire dure 30 s ± 1 s (obtenu %.2f s)' % duree, 28.9 <= duree <= 31.2, '%.2f s' % duree)
        e.note('durée de la chute libre : %.2f s' % duree)
        g = 2.0 * (r0['alt'] or 400) / (duree * duree)
        pire_a, pire_v = 0, 0
        for (t, a, v, c, sc) in ech:
            if a is None or v is None or t < 1 or t > duree - 1:
                continue
            pire_a = max(pire_a, abs(a - ((r0['alt'] or 400) - 0.5 * g * t * t)))
            pire_v = max(pire_v, abs(v + g * t))
        e.ok('§3 la chute est uniformément accélérée (g = %.2f unité/s²) : altitude à %.1f près de a0 − g·t²/2, vitesse à %.1f près de −g·t (≤ 12 et ≤ 2)' % (g, pire_a, pire_v), pire_a <= 12 and pire_v <= 2.01, '%.1f %.1f' % (pire_a, pire_v))
        e.ok('§3 g ≈ 0,89 unité/s² (obtenu %.3f ; admis de 0,80 à 0,98)' % g, 0.80 <= g <= 0.98, '%.3f' % g)
        p = LU.chercher(e.zoneL(), '\xc9cras\xe9')
        if p:
            e.ok('§3 « Écrasé » est centré à y = 46 : en (%d, 46) (obtenu %s)' % (centre_attendu(6), p[0]), abs(p[0][0] - centre_attendu(6)) <= 2 and p[0][1] == 46, str(p))
    fs = [c for (t, a, v, c, sc) in ech if c is not None]
    e.ok('§3 le carburant ne change pas sans moteur et reste près de 1 000 (le bouton du départ peut pousser 3 pas) : %s' % (fs[:3],), bool(fs) and max(fs) - min(fs) < 7 and min(fs) > 950, str(fs[:4]))
    e.ok('§3 le score reste 0', all(sc in (0, None) for (t, a, v, c, sc) in ech), str([x[4] for x in ech]))
    if ecrase:
        e.banc.images(30)
        e.ok('§3 « Écrasé » reste affiché jusqu\'à ce qu\'on appuie sur un bouton (30 images plus tard)', e.ecrase())
        e.commencer()
        e.banc.images(12)
        e.ok('§3 un bouton lance la partie suivante : « Écrasé » disparaît', not e.ecrase(), '')
        r1 = e.lire()
        e.ok('§3 la partie suivante repart de l\'altitude de départ (%s, avant : %s), au carburant plein (%.0f) et au score 0 (%s)' % (r1['alt'], r0['alt'], r1['carb'] or -1, r1['score']),
             r1['alt'] is not None and r0['alt'] is not None and abs(r1['alt'] - r0['alt']) <= 20 and (r1['carb'] or 0) >= 950 and r1['score'] == 0, str(r1))
    return e


def tenir_touche(e, hid, images):
    e.banc.cpu.touche(hid, True)
    e.banc.images(images)
    e.banc.cpu.touche(hid, False)
    e.banc.images(2)


def S77_lune_commandes(noyau):
    """Lune : la poussée (bouton gauche, ↑ ou Espace TENUS) consomme 1 unité de carburant par pas de jeu (30 par seconde) ; Entrée lance la partie ; sans poussée, rien."""
    e = EssaiLune('S77', noyau)
    e.demarrer_lune()
    e.banc.touche(0x28)                             # Entrée : lance la partie (§3 : « aussi Espace ou Entrée »)
    e.banc.images(8)
    e.ok('§3 Entrée lance la partie : le texte de départ disparaît', not LU.chercher(e.zoneL(), LU.TEXTE_DEPART), '')
    e.banc.images(10)
    c0 = e.lire()['carb']
    e.banc.images(60)
    c1 = e.lire()['carb']
    e.ok('§3 sans poussée le carburant ne baisse pas (60 images : %s → %s)' % (c0, c1), c0 is not None and c1 is not None and abs(c0 - c1) < 7, '')
    if None in (c0, c1):
        return e

    def consommation(texte, action, images, attendu):
        a = e.lire()['carb']
        action(images)
        b = e.lire()['carb']
        e.banc.images(30)
        c = e.lire()['carb']
        if None in (a, b, c):
            e.ok(texte, False, 'barre illisible')
            return
        d = a - b
        e.ok('%s : %.0f unités consommées en %d images (attendu %d à ±15 près : 1 par pas, 30 pas par seconde)' % (texte, d, images, attendu), abs(d - attendu) <= 15, '%.1f' % d)
        e.ok('%s relâché : le carburant ne baisse plus (30 images plus tard : %.0f → %.0f)' % (texte.split(' tenu')[0], b, c), abs(b - c) < 7, '')

    def bouton(b):
        def f(images):
            e.banc.souris(0, 0, b)
            e.banc.images(images)
            e.banc.souris(0, 0, 0)
            e.banc.images(2)
        return f
    consommation('§3 bouton gauche tenu', bouton(1), 120, 60)
    consommation('§3 bouton gauche tenu', bouton(1), 60, 30)
    consommation('§3 ↑ tenue', lambda n: tenir_touche(e, 0x52, n), 60, 30)
    consommation('§3 Espace tenue', lambda n: tenir_touche(e, 0x2C, n), 60, 30)
    a = e.lire()['carb']
    bouton(2)(60)
    b = e.lire()['carb']
    e.ok('§3 le bouton droit ne pousse pas (60 images : %s → %s)' % (a, b), a is not None and b is not None and abs(a - b) < 7, '')
    a = e.lire()['carb']
    tenir_touche(e, 0x52, 2)
    b = e.lire()['carb']
    e.ok('§3 un appui bref sur ↑ (2 images) ne consomme que 2 pas au plus (%.0f → %.0f)' % (a or 0, b or 0), a is not None and b is not None and a - b <= 14, '')
    e.note('rotation (← → et souris à plus de 16 px à gauche ou à droite du module) et choix « le dernier qui a servi » : l\'angle n\'est pas affiché ; non jugés par le banc')
    return e


def S78_lune_posee(noyau):
    """Lune pilotée par script (pilote de lune.py, qui ne lit que le tableau de bord) : « Posé ! +N », N = 100 + carburant/10 ; la partie suivante, ailleurs, s'écrase ; le score revient à 0."""
    e = EssaiLune('S78', noyau)
    e.demarrer_lune()
    z = e.zoneL()
    t = LU.tableau(z)
    if None in (t.get('altitude'), t.get('vitesse')):
        e.ok('§3 le tableau de bord se lit (altitude et vitesse)', False, str(t))
        return e
    e.commencer()
    ps = t['pos']

    def jouer(titre):
        pil = LU.Pilote()
        resultat, en_poussee, dernier, trace = None, False, None, []
        for k in range(1800):
            e.banc.images(2)
            img = e.zoneL()
            a = LU.nombre(LU.lire_apres(img, *ps['altitude'], 8, 10))
            v = LU.nombre(LU.lire_apres(img, *ps['vitesse'], 7, 10))
            s = LU.nombre(LU.lire_apres(img, *ps['score'], 5, 8))
            bb = LU.barre_carburant(img)
            if bb:
                dernier = bb[1] * 1000.0 / 158
            if (a is not None and a <= 1) or k % 30 == 0:
                if e.ecrase(img):
                    resultat = 'ecrase'
                    break
                if LU.chercher(img, 'Pos\xe9 ! +'):
                    resultat = 'pose'
                    break
            want = pil.pousser(a, v)
            if want != en_poussee:
                e.banc.souris(0, 0, 1 if want else 0)
                en_poussee = want
            if k % 15 == 0:
                trace.append((a, v))
        e.banc.souris(0, 0, 0)
        e.banc.images(4)
        return resultat, dernier, trace
    res, fuel, trace = jouer('première partie')
    e.ok('§3 la première partie part au-dessus de l\'aire : la descente pilotée se pose (« Posé ! +N »), elle ne s\'écrase pas', res == 'pose', 'issue %s ; (altitude, vitesse) toutes les 30 images : %s' % (res, trace[-12:]))
    if res != 'pose':
        return e
    img = e.zoneL()
    r = e.lire(img)
    txt = [m for m in range(60, 400) if LU.chercher(img, 'Pos\xe9 ! +%d' % m)]
    e.ok('§3 « Posé ! +N » est affiché, N = score = %s (texte trouvé pour N = %s)' % (r['score'], txt[:3]), bool(txt) and r['score'] == txt[0], str(txt))
    if txt:
        n = txt[0]
        e.ok('§3 N = 100 + carburant restant / 10 : N = %d, carburant lu avant la pose %.0f → %.1f (à 3 près)' % (n, fuel or -1, 100 + (fuel or 0) / 10), fuel is not None and abs(n - (100 + fuel / 10.0)) <= 3, '')
        p = LU.chercher(img, 'Pos\xe9 ! +%d' % n)
        e.ok('§3 « Posé ! +%d » est centré, à y = 46 (obtenu %s)' % (n, p[:1]), bool(p) and p[0][1] == 46 and abs(p[0][0] - centre_attendu(len('Posé ! +%d' % n))) <= 2, str(p))
    e.note('score après la première pose : %s (carburant restant lu %.0f)' % (r['score'], fuel or -1))
    s1 = r['score']
    e.banc.images(30)
    e.ok('§3 le texte de fin reste affiché jusqu\'à ce qu\'on appuie sur un bouton', bool(LU.chercher(e.zoneL(), 'Pos\xe9 ! +')), '')
    e.commencer()
    e.banc.images(12)
    r2 = e.lire()
    e.ok('§3 un bouton lance la partie suivante : altitude de départ (%s), carburant plein (%.0f), score conservé (%s = %s)' % (r2['alt'], r2['carb'] or -1, r2['score'], s1),
         (r2['alt'] or 0) >= 360 and (r2['carb'] or 0) >= 950 and r2['score'] == s1, str(r2))
    res2, fuel2, trace2 = jouer('deuxième partie')
    e.ok('§3 la partie suivante ne part plus au-dessus de l\'aire (x = −320, −160, +160 ou +320) : le même pilote vertical s\'écrase (« Écrasé »)', res2 == 'ecrase', 'issue %s ; %s' % (res2, trace2[-6:]))
    if res2 == 'ecrase':
        e.commencer()
        e.banc.images(12)
        r3 = e.lire()
        e.ok('§3 après « Écrasé », le score revient à 0 à la partie suivante (obtenu %s)' % r3['score'], r3['score'] == 0, str(r3))
    return e


def S80_lune_cadence(noyau):
    """Lune seule fait ses 30 pas par seconde sans en sauter, mesuré sur 10 s (§4 : « seuil ») : 30 images affichées par seconde au moins, altitude de a0 − g·t²/2 après 10 s."""
    e = EssaiLune('S80', noyau)
    e.demarrer_lune()
    r0 = e.lire()
    e.commencer()
    gfx = e.banc.gfx
    sw0, t0 = len(gfx.swap_log), e.temps()
    ins0 = e.banc.cpu.instr
    e.banc.images(600)
    sw, t, ins = len(gfx.swap_log) - sw0, e.temps() - t0, e.banc.cpu.instr - ins0
    r1 = e.lire()
    e.ok('§4 Lune seule affiche au moins 30 images par seconde sur 10 s (obtenu %.1f : %d images affichées en %.2f s)' % (sw / t, sw, t), sw / t >= 29.5, '%.1f' % (sw / t))
    attendu = (r0['alt'] or 400) - 0.5 * 0.89 * (t - 0.1) ** 2
    e.ok('§4 aucun pas n\'est sauté : après %.1f s de chute libre l\'altitude est %s (attendu %.0f ± 8 pour g = 0,89)' % (t, r1['alt'], attendu), r1['alt'] is not None and abs(r1['alt'] - attendu) <= 8, str(r1))
    e.note('Lune seule : %.0f instructions CPU par image (une image = 420 000 cycles) ; %.1f images affichées par seconde' % (ins / 600.0, sw / t))
    return e


def S79_tenue_souris(noyau):
    """Noyau 07 §2 : version() = 0x0701 ; tenue(code) (34) lit TOUCHES pour la fenêtre active ; souris(f, &x, &y) (35) donne le pointeur dans la zone et les boutons tenus."""
    e = Essai3('S79', noyau, plus=('ECHO',))
    ok = e.boot(1, 20)
    e.p = e.pointeur_mesure()
    e.parker()
    e.banc.images(4)
    m = e.cmd('V')
    if m is None:
        return e
    v = int([x for x in m if x[1] == 'V'][0][2])
    e.ok('§2 version() rend 0x0701 avec tenue et souris (obtenu 0x%04X)' % v, v == 0x0701, hex(v))
    if v != 0x0701:
        e.note('noyau de l\'étape 6 : tenue() et souris() n\'existent pas encore, les autres vérifications de S79 sont sautées')
        return e
    # M3D est la première fenêtre ; ECHO, la deuxième, est active. On clique le titre de M3D pour l'activer.
    e.vers(40 + 120, 40 + 8)
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(4)

    def tenue(code):
        mm = e.cmd('U %d' % code)
        return int([x for x in mm if x[1] == 'U'][0][3]) if mm else None
    for nom, hid, code in (('↑', 0x52, 0x152), ('←', 0x50, 0x150), ('→', 0x4F, 0x14F), ('Espace', 0x2C, 0x12C)):
        a = tenue(code)
        e.banc.cpu.touche(hid, True)
        e.banc.images(4)
        b = tenue(code)
        autre = tenue(0x153 if code != 0x153 else 0x154)
        e.banc.cpu.touche(hid, False)
        e.banc.images(4)
        c = tenue(code)
        e.ok('§2 tenue(0x%X) (%s) : 0 au repos, 1 touche enfoncée (fenêtre active), 0 relâchée (obtenu %s %s %s) ; une autre touche : %s' % (code, nom, a, b, c, autre), (a, b, c, autre) == (0, 1, 0, 0), str((a, b, c, autre)))
    # fenêtre non active : on tient ↑ et on active ECHO (clic sur sa zone) : tenue() rend 0 pour M3D
    e.banc.cpu.touche(0x52, True)
    e.banc.images(4)
    e.vers(40 + 320, 64 + 120)                      # la partie d'ECHO qui dépasse de M3D, à droite
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(4)
    d = tenue(0x152)
    e.banc.cpu.touche(0x52, False)
    e.banc.images(4)
    e.ok('§2 tenue() rend 0 si la fenêtre active n\'est pas celle de l\'appelant (↑ tenue, ECHO active : obtenu %s)' % d, d == 0, str(d))
    e.vers(40 + 120, 40 + 8)
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(4)
    # souris
    def souris():
        mm = e.cmd('P')
        r = [x for x in mm if x[1] == 'P'][0] if mm else None
        return tuple(int(t) for t in r[2:5]) if r else None
    for (dx, dy, texte) in ((8, 100, 'dans la zone'), (8, 3, 'au coin haut gauche'), (-20, 10, 'à gauche de la zone (dehors)'), (-15, 40, 'dehors encore')):
        e.vers(ZX + dx, ZY + dy)
        e.banc.images(3)
        r = souris()
        e.ok('§2 souris(f, &x, &y) : le pointeur %s : (%d, %d) (obtenu %s)' % (texte, dx, dy, r), r is not None and abs(r[1] - dx) <= 1 and abs(r[2] - dy) <= 1 and r[0] == 0, str(r))
    e.vers(ZX + 8, ZY + 100)
    e.banc.images(3)
    for b, nom in ((1, 'gauche'), (2, 'droit'), (3, 'gauche + droit')):
        e.banc.souris(0, 0, b)
        e.banc.images(4)
        r = souris()
        e.banc.souris(0, 0, 0)
        e.banc.images(4)
        e.ok('§2 souris() rend les boutons tenus : bouton %s = %d (obtenu %s)' % (nom, b, r), r is not None and r[0] == b, str(r))
    r = souris()
    e.ok('§2 souris() rend 0 quand rien n\'est tenu (obtenu %s)' % (r,), r is not None and r[0] == 0, str(r))
    return e


SCENARIOS = [S70_math_im1, S71_cube_8_angles, S72_sans_lineV, S73_variantes_camera, S74_grand_objet, S79_tenue_souris, S75_lune_depart, S76_lune_chute_libre, S77_lune_commandes, S78_lune_posee, S80_lune_cadence]
NOMS = ['S70_math_im1', 'S71_cube_8_angles', 'S72_sans_lineV', 'S73_variantes_camera', 'S74_grand_objet', 'S79_tenue_souris', 'S75_lune_depart', 'S76_lune_chute', 'S77_lune_commandes', 'S78_lune_posee', 'S80_lune_cadence']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau')
    ap.add_argument('--faux', action='store_true')
    ap.add_argument('--faux-lune', action='store_true')
    ap.add_argument('--apps', default=S6.CFG['apps'])
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join(NOMS))
        return 0
    if not a.noyau or not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX')
        return 2
    os.makedirs(SORTIE, exist_ok=True)
    S6.CFG.update(apps=a.apps, faux_lune=a.faux_lune)
    try:
        P3.compiler(a.faux)
    except RuntimeError as ex:
        print('compilation de M3D.IRX impossible :', ex)
        return 2
    tot_ok, tot, notes, echecs = 0, 0, [], []
    for n, f in zip(NOMS, SCENARIOS):
        if a.noms and not any(n.startswith(x) for x in a.noms):
            continue
        print('== %s : %s' % (n, (f.__doc__ or '').strip().split('\n')[0]))
        try:
            e = f(os.path.abspath(a.noyau))
        except S6.Saute:
            print('   SAUTÉ : application absente')
            continue
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            echecs.append((n, 'exception : %s' % ex))
            tot += 1
            continue
        e.fin()
        tot += len(e.res)
        tot_ok += sum(1 for r in e.res if r[0])
        notes += ['[%s] %s' % (n, t) for t in e.notes]
        echecs += [(n, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
    with open(os.path.join(SORTIE, 'notes3d.txt'), 'w') as fh:
        fh.write('\n'.join(notes) + '\n')
    print('\n== bilan : %d / %d vérifications OK ; %d échecs ; %d notes' % (tot_ok, tot, len(echecs), len(notes)))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs else 1


if __name__ == '__main__':
    sys.exit(main())
