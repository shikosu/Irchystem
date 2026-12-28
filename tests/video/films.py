#!/usr/bin/env python3
"""films.py : fabrique de petits films IMV2 déterministes pour bancs_video.py, et de films faux ou coupés.

Le format est celui d'IM-1-irchystem/outils/mkfilm.py (lire() est le décodeur de référence). Les images attendues sont calculées ICI, à part, puis
relues par lire() (verifier()) : deux écritures indépendantes du même format.

  - tous les types de blocs (brut, 2 couleurs, 4 x 2 couleurs, suites unies, suites déplacées), suites de 1 à 32 blocs et rangées entières en deux suites ;
  - déplacements positifs, négatifs, impairs, jusqu'aux bords ; rangée 22 (lignes 176 à 183, dont 180 à 183 ne se voient pas) ;
  - chaque image est unique : son numéro est écrit en binaire (12 pavés unis, rangée 11) ;
  - son : des mots de 16 bits tous différents (mot i = i × 40503 + 7 modulo 65 536), découpés comme mkfilm.ecrire (retrait de 256 échantillons sous 30 images/s).

    python3 films.py [DOSSIER]        fabrique les films, les relit avec lire(), écrit un bilan
"""
import os
import sys

sys.dont_write_bytecode = True

import numpy as np

OUTILS_IRCH = os.path.expanduser('~/Documents/IM-1-irchystem/outils')
W, H, HP = 320, 180, 184
BX, BY = 40, 23
FS = 15750
RETRAIT = 256
MAGIC = (0x494D, 0x5632)
SAUVEGARDE = os.path.expanduser('~/Documents/IM1_sauvegarde_2026-12-26_18h38')


def mkfilm():
    if OUTILS_IRCH not in sys.path:
        sys.path.append(OUTILS_IRCH)
    import mkfilm as M
    return M


def mot_son(i):
    return (i * 40503 + 7) & 0xFFFF


class Film:
    """nom : nom 8.3 sur la carte ; octets : le fichier ; refs : les images (HP x W, RGB565) ; mots : les mots de son de chaque image (tableaux) ;
    debuts : pour chaque image, le numéro de son premier échantillon ; echantillons : tout le son ; positions : où commence l'enregistrement de
    chaque image dans le fichier (en mots)."""

    def __init__(self, nom, fps, octets, refs, mots, positions=None):
        self.nom, self.fps, self.octets, self.refs, self.mots, self.positions = nom, fps, octets, refs, mots, positions
        self.n = len(refs)
        d, t = [], 0
        for m in mots:
            d.append(t)
            t += 2 * len(m)
        self.debuts = d
        self.echantillons = b''.join(np.asarray(m).astype('>u2').tobytes() for m in mots)
        self.son = bool(self.echantillons)

    @property
    def duree(self):
        return len(self.echantillons) / FS if self.son else self.n / self.fps

    def ecrire(self, dossier):
        os.makedirs(dossier, exist_ok=True)
        p = os.path.join(dossier, self.nom)
        with open(p, 'wb') as f:
            f.write(self.octets)
        return p

    def due(self, n_echantillons):
        """La dernière image dont le premier mot de son a été joué, quand n_echantillons ont été joués."""
        return max(0, int(np.searchsorted(self.debuts, n_echantillons - 1, side='right')) - 1) if n_echantillons else 0


def _alea(*cle):
    return np.random.default_rng([int(c) & 0x7FFFFFFF for c in cle])


def _bloc_deux(c0, c1, masques):
    """masques : 4 mots de 16 bits (2 lignes par mot, bit 15 = 1er pixel)."""
    bits = np.unpackbits(np.asarray(masques, '>u2').view(np.uint8)).reshape(8, 8)
    return np.where(bits, c1, c0)


def _bloc_quatre(carres):
    b = np.zeros((8, 8), np.uint16)
    for i, (c0, c1, f) in enumerate(carres):
        for a in range(4):
            for c in range(4):
                b[4 * (i >> 1) + a, 4 * (i & 1) + c] = c1 if f >> (15 - 4 * a - c) & 1 else c0
    return b


def _image(k, prev, graine, charge):
    """-> (mots de l'image sans le son, image obtenue)."""
    r = _alea(graine, k)
    ecran = prev.copy()
    brut, deux, quatre, uni, depl = [], [], [], [], []
    libres = np.ones((BY, BX), bool)

    def couleur():
        return int(r.integers(0, 65536))

    def prendre(y, x, n=1):
        if x + n > BX or not libres[y, x:x + n].all():
            return False
        libres[y, x:x + n] = False
        return True

    def poser_uni(y, x, n, c):
        uni.append([y << 11 | x << 5 | (n - 1), c])
        ecran[8 * y:8 * y + 8, 8 * x:8 * (x + n)] = c

    # le numéro de l'image, en binaire (rangée 11, colonnes 2 à 13) : jamais touché par autre chose
    libres[11, 0:16] = False
    for b in range(12):
        poser_uni(11, 2 + b, 1, 0xFFFF if k >> b & 1 else 0x0841)

    if k == 0:                                   # le fond : des suites unies, dont des rangées entières (40 blocs = 32 + 8)
        for y in range(BY):
            if y == 11:
                poser_uni(11, 0, 2, 0x39C7)
                poser_uni(11, 14, 2, 0x39C7)
                x = 16
                while x < BX:
                    n = min(BX - x, 24)
                    poser_uni(11, x, n, couleur())
                    x += n
                continue
            x = 0
            while x < BX:
                n = min(BX - x, 32)
                poser_uni(y, x, n, couleur())
                x += n
    else:
        # suites déplacées : d'abord, car elles lisent l'image PRÉCÉDENTE
        essais = ((1, 0), (0, 1), (-1, 0), (0, -1), (3, -5), (-7, 9), (16, 16), (-16, -16), (5, 0), (0, -2))
        for j, (dy, dx) in enumerate(essais[: 6 + charge]):
            n = (1, 2, 5, 17, 32, 3)[(j + k) % 6]
            for _ in range(30):
                y, x = int(r.integers(0, BY)), int(r.integers(0, BX - n + 1))
                if 0 <= 8 * y + dy <= HP - 8 and 0 <= 8 * x + dx <= W - 8 * n and prendre(y, x, n):
                    depl.append([y << 11 | x << 5 | (n - 1), (dy & 255) << 8 | dx & 255])
                    ecran[8 * y:8 * y + 8, 8 * x:8 * (x + n)] = prev[8 * y + dy:8 * y + 8 + dy, 8 * x + dx:8 * (x + n) + dx]
                    break
        # les bords : la dernière rangée et la dernière colonne
        if prendre(22, k % 37, 3):
            poser_uni(22, k % 37, 3, couleur())
        if prendre((k * 5) % 11, 39):
            poser_uni((k * 5) % 11, 39, 1, couleur())

    def places(nb):
        out = []
        for _ in range(nb * 4 if k else 0):           # l'image 0 n'est que le fond (un bloc ne s'écrit qu'une fois par image)
            if len(out) >= nb:
                break
            y, x = int(r.integers(0, BY)), int(r.integers(0, BX))
            if prendre(y, x):
                out.append((y, x))
        return out

    for y, x in places(6 * charge):
        px = r.integers(0, 65536, 64).astype(np.uint16)
        brut.append([y << 11 | x << 5, *px])
        ecran[8 * y:8 * y + 8, 8 * x:8 * x + 8] = px.reshape(8, 8)
    for y, x in places(12 * charge):
        c0, c1 = couleur(), couleur()
        m = [couleur() for _ in range(4)]
        deux.append([y << 11 | x << 5, c0, c1, *m])
        ecran[8 * y:8 * y + 8, 8 * x:8 * x + 8] = _bloc_deux(c0, c1, m)
    for y, x in places(6 * charge):
        q = [(couleur(), couleur(), couleur()) for _ in range(4)]
        quatre.append([y << 11 | x << 5, *[v for t in q for v in t]])
        ecran[8 * y:8 * y + 8, 8 * x:8 * x + 8] = _bloc_quatre(q)

    mots = []
    for groupe in (brut, deux, quatre, uni, depl):
        mots.append(len(groupe))
        for g in groupe:
            mots.extend(int(v) for v in g)
    return mots, ecran


def fabriquer(nom, n, fps=30, son=True, graine=1, charge=2):
    """Un film de n images. charge : 1 (léger) à 4 (environ 2 500 mots par image)."""
    enr, refs, mots = [], [], []
    ecran = np.zeros((HP, W), np.uint16)
    w = 0
    for k in range(n):
        v, ecran = _image(k, ecran, graine, charge)
        a, z = (max(0, i * FS // fps // 2 * 2 - (RETRAIT if fps < 30 else 0)) for i in (k, k + 1))
        nm = (z - a) // 2 if son else 0
        m = np.array([mot_son(w + i) for i in range(nm)], np.uint16)
        w += nm
        enr.append([nm, *m.tolist(), *v])
        refs.append(ecran)
        mots.append(m)
    positions, p = [], 256
    for e in enr:
        positions.append(p)
        p += len(e)
    tete = [0] * 256
    tete[:10] = [*MAGIC, 1, W, H, fps, FS, n & 0xFFFF, n >> 16, 1 if son else 0]
    corps = np.concatenate([np.array(tete, np.uint16)] + [np.array(e, np.uint16) for e in enr]).astype('>u2').tobytes()
    corps += bytes(-len(corps) % 512)
    return Film(nom, fps, corps, refs, mots, positions)


def reel(nom):
    """Un vrai film de la sauvegarde, relu par le décodeur de référence."""
    p = os.path.join(SAUVEGARDE, nom)
    g = mkfilm().lire(p)
    h = next(g)
    refs, mots = [], []
    for e, a in g:
        refs.append(e.copy())
        mots.append(np.array(a, np.uint16))
    with open(p, 'rb') as f:
        return Film(nom, int(h[5]), f.read(), refs, mots)


def verifier(film, dossier):
    """Relit le fichier avec mkfilm.lire : en-tête, images et son égaux à ce que films.py attend. -> liste des erreurs."""
    p = film.ecrire(dossier)
    err = []
    g = mkfilm().lire(p)
    h = next(g)
    if (int(h[5]), int(h[7]) | int(h[8]) << 16) != (film.fps, film.n):
        err.append('%s : en-tête relu (%d images/s, %d images)' % (film.nom, h[5], h[7]))
    k = -1
    for k, (e, a) in enumerate(g):
        if not np.array_equal(e, film.refs[k]):
            err.append('%s : image %d, %d pixels différents' % (film.nom, k, int((e != film.refs[k]).sum())))
            break
        if not np.array_equal(a, film.mots[k]):
            err.append('%s : son de l\'image %d différent' % (film.nom, k))
            break
    if not err and k != film.n - 1:
        err.append('%s : %d images relues au lieu de %d' % (film.nom, k + 1, film.n))
    if len({e[:H].tobytes() for e in film.refs}) != film.n:
        err.append('%s : des images visibles sont identiques entre elles' % film.nom)
    return err


def types_presents(film):
    """Compte les blocs de chaque type et les longueurs de suite d'un film fabriqué (en relisant ses mots)."""
    m = np.frombuffer(film.octets, '>u2').astype(int)
    c, longueurs, vecteurs = [0] * 5, set(), set()
    for p in film.positions:
        p += 1 + m[p]
        for t, taille in enumerate((65, 7, 13, 2, 2)):
            n = m[p]
            p += 1
            c[t] += n
            for g in m[p:p + n * taille].reshape(n, taille):
                if t >= 3:
                    longueurs.add((int(g[0]) & 31) + 1)
                if t == 4:
                    vecteurs.add(tuple((int(g[1]) >> s & 255 ^ 128) - 128 for s in (8, 0)))
            p += n * taille
    return dict(brut=c[0], deux=c[1], quatre=c[2], uni=c[3], deplace=c[4], longueurs=sorted(longueurs), vecteurs=sorted(vecteurs))


# ------------------------------------------------------------------------------------------------ films faux ou coupés
def _mot(o, i, v):
    return o[:2 * i] + bytes([v >> 8 & 255, v & 255]) + o[2 * i + 2:]


def abimes(film, k=20):
    """{nom : (octets, dernière image juste attendue, ce que c'est)} à partir d'un bon film fabriqué. -1 : aucune image juste."""
    o, pos = film.octets, film.positions
    nm = len(film.mots[k])
    q = pos[k] + 1 + nm                                        # le nombre de blocs bruts de l'image k
    milieu = 2 * (pos[k] + (pos[k + 1] - pos[k]) // 2)
    # une image k dont le seul bloc est hors de l'écran (rangée 31), ou un vecteur qui sort
    hors = [nm, *film.mots[k].tolist(), 0, 0, 0, 1, 31 << 11, 0x1234, 0]
    vect = [nm, *film.mots[k].tolist(), 0, 0, 0, 0, 1, 0, (0x80 << 8) | 0x80]

    def remplace(enr):
        c = o[:2 * pos[k]] + np.array(enr, '>u2').tobytes()
        return c + bytes(-len(c) % 512)
    return {
        'COUPE.IMV': (o[:milieu], k - 1, 'coupé au milieu de l\'enregistrement de l\'image %d' % k),
        'IMPAIR.IMV': (o[:milieu + 1], k - 1, 'coupé à un octet impair dans l\'image %d' % k),
        'COUPSON.IMV': (o[:2 * pos[k] + 40], k - 1, 'coupé dans le son de l\'image %d' % k),
        'HORS.IMV': (remplace(hors), k - 1, 'bloc hors de l\'écran à l\'image %d' % k),
        'VECT.IMV': (remplace(vect), k - 1, 'déplacement qui sort de l\'image, image %d' % k),
        'NBLOC.IMV': (_mot(o, q, 60000), k - 1, '60 000 blocs bruts annoncés à l\'image %d' % k),
        'NSON.IMV': (_mot(o, pos[k], 60000), k - 1, '60 000 mots de son annoncés à l\'image %d' % k),
    }


def faux(film):
    """{nom : (octets, ce que c'est)} : des fichiers qui ne sont pas des films IMV2."""
    o = film.octets
    v1 = o[:2] + b'V1' + o[4:]
    return {
        'VIDE.IMV': (b'', 'fichier vide'),
        'TEXTE.IMV': (b'ceci n\'est pas un film\n' * 60, 'du texte'),
        'TETE.IMV': (o[:100], 'en-tête coupé à 100 octets'),
        'MARQUE.IMV': (_mot(o, 0, 0x4142), 'marque fausse'),
        'V1.IMV': (v1, 'marque IMV1 (autre format)'),
    }


def principal(dossier):
    err = []
    bons = [fabriquer('A.IMV', 90), fabriquer('B.IMV', 90, graine=7), fabriquer('C24.IMV', 96, fps=24, graine=3),
            fabriquer('MUET.IMV', 90, son=False, graine=4), fabriquer('LOURD.IMV', 60, graine=5, charge=4)]
    for f in bons:
        err += verifier(f, dossier)
        print('%-10s %3d images à %d/s, %7d octets, %6d échantillons, %s' % (f.nom, f.n, f.fps, len(f.octets), len(f.echantillons), types_presents(f)))
    t = types_presents(bons[0])
    for cle in ('brut', 'deux', 'quatre', 'uni', 'deplace'):
        if not t[cle]:
            err.append('A.IMV : aucun bloc %s' % cle)
    if 32 not in t['longueurs'] or 1 not in t['longueurs']:
        err.append('A.IMV : suites de 1 et de 32 blocs attendues, vu %s' % t['longueurs'])
    # les films coupés : le décodeur de référence doit donner exactement les images 0 à k - 1 puis échouer
    for nom, (o, dernier, quoi) in abimes(bons[0]).items():
        p = os.path.join(dossier, nom)
        open(p, 'wb').write(o[:len(o) & ~1])          # lire() ne lit qu'un nombre pair d'octets
        n, bon = 0, True
        try:
            g = mkfilm().lire(p)
            next(g)
            for e, a in g:
                bon = bon and np.array_equal(e, bons[0].refs[n])
                n += 1
            fini = 'fini sans erreur'
        except Exception as ex:          # noqa: BLE001
            fini = type(ex).__name__
        print('%-12s %-55s lire() : %d images puis %s' % (nom, quoi, n, fini))
        if n != dernier + 1 or not bon or fini == 'fini sans erreur':
            err.append('%s : lire() donne %d images (%s), attendu %d puis une erreur' % (nom, n, fini, dernier + 1))
    for nom in ('JAMI44.IMV', 'TETO10.IMV'):
        f = reel(nom)
        print('%-10s %3d images à %d/s, %d échantillons, %d images visibles différentes'
              % (nom, f.n, f.fps, len(f.echantillons), len({e[:H].tobytes() for e in f.refs})))
    print('films : %d erreur(s)' % len(err))
    for e in err:
        print('  ERREUR %s' % e)
    return 1 if err else 0


if __name__ == '__main__':
    sys.exit(principal(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get('TMPDIR', '/tmp'), 'irchystem_video', 'films')))
