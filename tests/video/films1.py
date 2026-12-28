#!/usr/bin/env python3
"""films1.py : fabrique de petits films IMV1 (16 couleurs) déterministes, sans ffmpeg, pour les bancs du lot A2 (rapport 26 §4.6).

Le format est celui d'IM-1-irchystem/outils/mkimv.py ; son read_imv() est le décodeur de référence : verifier() relit chaque film avec lui et compare les
images, les attributs, le son et le rendu en couleurs à ce que films1.py attend.

Cas : mono (1 bit, couleurs du mot 10), case (1 bit + 2 couleurs par case), cga (4 bits), pal (4 bits + palette), double (4 bits + palette + double
tampon), double_cga (4 bits + double tampon sans palette).
Jetons : SAUTE, COPIE, REMPLIT de 1 à toute la page, à cheval sur les lignes ; en couleur par case, des images sans attributs et des attributs sans image ;
des enregistrements vides. Chaque image qui change porte son numéro. Son : comme mkimv (l'enregistrement 0 porte les images 0 et 1, le k l'image k + 1,
le dernier rien), mots tous différents.

    python3 films1.py [DOSSIER]
"""
import os
import sys

sys.dont_write_bytecode = True

import numpy as np

import films as FI

FS, W = 15750, 256
MOTS = 3072                               # mots d'une page d'image
ATTR = 384
MARQUE = (0x494D, 0x5631)
FIN = 0xC000
CAS = ('mono', 'case', 'cga', 'pal', 'double', 'double_cga')
DRAPEAUX = dict(mono=0, case=2, cga=4, pal=4 | 8, double=4 | 8 | 16, double_cga=4 | 16)
CGA = (0x000, 0x00A, 0x0A0, 0x0AA, 0xA00, 0xA0A, 0xA50, 0xAAA, 0x555, 0x55F, 0x5F5, 0x5FF, 0xF55, 0xF5F, 0xFF5, 0xFFF)


def mkimv():
    if FI.OUTILS_IRCH not in sys.path:
        sys.path.append(FI.OUTILS_IRCH)
    import mkimv as M
    return M


def rgb565(c12):
    """Couleur de 12 bits {R, V, B} : chaque quartet × 17, puis RGB565 par troncature (contrat §4.6)."""
    r, v, b = (c12 >> 8 & 15) * 17, (c12 >> 4 & 15) * 17, (c12 & 15) * 17
    return (r >> 3) << 11 | (v >> 2) << 5 | b >> 3


def rendre(drapeaux, mot10, palette, image, attr):
    """(mots de l'image, mots d'attributs ou None) -> tableau (H, 256) en RGB565."""
    a = np.array(image, '>u2')
    if drapeaux & 4:
        w = a.astype(np.int64).reshape(144, 64)
        idx = np.stack([w >> 12 & 15, w >> 8 & 15, w >> 4 & 15, w & 15], -1).reshape(144, 256)
        pal = palette if drapeaux & 8 else CGA
        return np.array([rgb565(c) for c in pal], np.uint16)[idx]
    bits = np.unpackbits(a.view(np.uint8)).reshape(192, 256).astype(bool)
    lut = np.array([rgb565(c) for c in CGA], np.uint16)
    if drapeaux & 2:
        t = np.array(attr, np.int64)
        cases = np.empty(768, np.int64)
        cases[0::2], cases[1::2] = t >> 8, t & 255
        cases = cases.reshape(24, 32).repeat(8, 0).repeat(8, 1)
        return lut[np.where(bits, cases & 15, cases >> 4)]
    return lut[np.where(bits, mot10 & 15, mot10 >> 4 & 15)]


class Film1(FI.Film):
    """Comme films.Film ; en plus : h (192 ou 144), drapeaux, palette, mot10, ecrans et attrs (les mots attendus après chaque enregistrement),
    positions (début de chaque enregistrement, en mots), debuts = l'échantillon auquel l'image k est due (§4.6)."""
    v1 = True

    def __init__(self, nom, fps, octets, drapeaux, mot10, palette, ecrans, attrs, mots, positions):
        refs = [rendre(drapeaux, mot10, palette, e, a) for e, a in zip(ecrans, attrs)]
        super().__init__(nom, fps, octets, refs, mots, positions)
        self.drapeaux, self.mot10, self.palette, self.ecrans, self.attrs = drapeaux, mot10, palette, ecrans, attrs
        self.h = refs[0].shape[0]
        d, t = [], 0
        for k in range(self.n):
            d.append(max(0, t - FS // fps) if k else 0)
            t += 2 * len(mots[k])
        self.debuts = d


def _jetons(r, page, n, debut=0, forme=None):
    """Jetons au hasard qui écrivent dans `page` (liste de n mots) à partir du mot `debut` ; les rend avec leur 0x0000. Ne déborde jamais."""
    out, i = [], 0

    def saute(c):
        nonlocal i
        out.append(c)
        i += c

    def copie(c, mots=None):
        nonlocal i
        mots = [int(x) for x in r.integers(0, 65536, c)] if mots is None else mots
        out.extend([0x4000 | c, *mots])
        page[i:i + c] = mots
        i += c

    def remplit(c, m=None):
        nonlocal i
        m = int(r.integers(0, 65536)) if m is None else m
        out.extend([0x8000 | c, m])
        page[i:i + c] = [m] * c
        i += c

    if forme:
        forme(saute, copie, remplit)
    else:
        if debut:
            saute(debut)
        k = 0
        while i < n and k < 24:
            c = int((1, 2, 3, 5, 17, 40, 70, 130, 300)[int(r.integers(0, 9))])
            c = min(c, n - i)
            (saute, copie, remplit)[k % 3 if k < 3 else int(r.integers(0, 3))](c)
            k += 1
    out.append(0)
    return out


def fabriquer(nom, cas, n=90, fps=30, son=True, graine=1, mot10=0x000F):
    """Un film de n images du cas demandé."""
    drapeaux = DRAPEAUX[cas] | (1 if son else 0)
    r = np.random.default_rng([graine, CAS.index(cas)])
    quatre, case, double = bool(drapeaux & 4), bool(drapeaux & 2), bool(drapeaux & 16)
    plans = 3 if quatre else 1
    palette = None
    if drapeaux & 8:                          # 16 couleurs distinctes, même après la réduction en RGB565
        palette, vues = [], set()
        while len(palette) < 16:
            c = int(r.integers(0, 4096))
            if rgb565(c) not in vues:
                vues.add(rgb565(c))
                palette.append(c)
    images = [[0] * (MOTS * plans) for _ in range(2 if double else 1)]
    attr = [0] * ATTR if case else None
    recs, ecrans, attrs, mots = [], [], [], []
    par_ligne = 64 if quatre else 16
    un, zero = 0xFFFF, (0x1111 if quatre else 0x0000)

    def wb(k):
        return k * FS // fps // 2
    w = 0
    for k in range(n):
        if son and (k == 0 or k < n - 1):
            a, z = (0, 2) if k == 0 else (k + 1, k + 2)
            nm = wb(z) - wb(a)
        else:
            nm = 0
        son_k = [FI.mot_son(w + i) for i in range(nm)]
        w += nm
        vide = k > 4 and k % 17 == 9                     # enregistrement vide
        image = images[k & 1] if double else images[0]
        flux_attr, flux = [], []
        numero = [un if k >> b & 1 else zero for b in range(12)]
        if case:
            quoi = 'rien' if vide else ('attr' if k % 5 == 2 else 'image' if k % 5 == 3 else 'les deux')
            if k == 0:                                   # fond des attributs : toute la page d'un coup ; rangées 0 et 1 en noir et blanc
                flux_attr = _jetons(r, attr, ATTR, forme=lambda s, c, f: (f(32, 0x0F0F), c(ATTR - 32, [_paire(r) for _ in range(ATTR - 32)])))
                flux = _jetons(r, image, MOTS, forme=lambda s, c, f: c(MOTS))
            else:
                if quoi in ('attr', 'les deux'):
                    # le numéro dans les attributs de la rangée 0 (noir sur noir ou blanc sur blanc), puis des paires au hasard plus bas
                    def f_attr(s, c, f, k=k):
                        c(6, [(0xFF if k >> (2 * j) & 1 else 0x00) << 8 | (0xFF if k >> (2 * j + 1) & 1 else 0x00) for j in range(6)])
                        s(26)
                        x = int(r.integers(1, 200))
                        s(x)
                        c(5, [_paire(r) for _ in range(5)])
                        f(int(r.integers(1, 100)), _paire(r))
                        if k % 29 == 7:
                            f(1, _paire(r))
                    flux_attr = _jetons(r, attr, ATTR, forme=f_attr)
                else:
                    flux_attr = [0]
                if quoi in ('image', 'les deux'):
                    # le numéro dans les bits de la rangée de cases 1 (ligne 8), à 0 / 1 sous des attributs noir / blanc
                    def f_image(s, c, f):
                        s(8 * 16)
                        c(12, numero)
                        s(16 * 16)
                        _suite(r, s, c, f, MOTS - (8 * 16 + 12 + 16 * 16))
                    flux = _jetons(r, image, MOTS, forme=f_image)
                else:
                    flux = [0]
        else:
            for p in range(plans):
                page = image[p * MOTS:(p + 1) * MOTS]
                if vide:
                    t = [0]
                elif k == 0 or (double and k == 1):      # fond : une copie de toute la page
                    t = _jetons(r, page, MOTS, forme=lambda s, c, f: c(MOTS))
                elif k == 3 and p == plans - 1:          # un seul remplissage de toute la page
                    t = _jetons(r, page, MOTS, forme=lambda s, c, f: f(MOTS))
                elif k == 5 and p == 0:                  # saute toute la page : rien ne change
                    t = _jetons(r, page, MOTS, forme=lambda s, c, f: s(MOTS))
                elif k == 6 and p == 0:                  # tout sauter sauf le dernier mot
                    t = _jetons(r, page, MOTS, forme=lambda s, c, f: (s(MOTS - 1), c(1)))
                elif p == 0:
                    def f0(s, c, f):
                        c(12, numero)
                        s(par_ligne - 12)
                        _suite(r, s, c, f, MOTS - par_ligne)
                    t = _jetons(r, page, MOTS, forme=f0)
                else:
                    t = _jetons(r, page, MOTS, debut=int(r.integers(1, 500)))
                flux += t
                image[p * MOTS:(p + 1) * MOTS] = page
            # les images dont la page 0 n'a pas reçu le numéro (fond, 5, 6) restent uniques par leur contenu ou égales à la précédente
        recs.append([nm, *son_k, *flux_attr, *flux])
        ecrans.append(list(image))
        attrs.append(list(attr) if case else None)
        mots.append(np.array(son_k, np.uint16))
    return assembler(nom, fps, drapeaux, mot10, palette, recs, ecrans, attrs, mots)


def _paire(r):
    """Un mot d'attributs : deux cases, fond et encre différents."""
    a, b = (int(r.integers(0, 16)), int(r.integers(1, 16))), (int(r.integers(0, 16)), int(r.integers(1, 16)))
    return (a[0] << 4 | (a[0] + a[1]) % 16) << 8 | (b[0] << 4 | (b[0] + b[1]) % 16)


def _suite(r, saute, copie, remplit, reste):
    """Des jetons au hasard sur les `reste` mots qui suivent."""
    k = 0
    while reste > 0 and k < 24:
        c = min(int((1, 2, 3, 5, 17, 40, 70, 130, 300)[int(r.integers(0, 9))]), reste)
        (saute, copie, remplit)[k % 3 if k < 3 else int(r.integers(0, 3))](c)
        reste -= c
        k += 1


def entete(drapeaux, mot10, palette, n, fps, h=None):
    t = [0] * 256
    t[:12] = [*MARQUE, 1, W, h or (144 if drapeaux & 4 else 192), fps, FS, n & 0xFFFF, n >> 16, drapeaux, mot10, FS // 2]
    if palette is not None:
        t[16:32] = palette
    return t


def octets_de(mots):
    return np.array(mots, np.uint16).astype('>u2').tobytes()


def assembler(nom, fps, drapeaux, mot10, palette, recs, ecrans, attrs, mots):
    positions, p = [], 256
    for x in recs:
        positions.append(p)
        p += len(x)
    o = octets_de(entete(drapeaux, mot10, palette, len(recs), fps)) + b''.join(octets_de(x) for x in recs) + octets_de([FIN])
    return Film1(nom, fps, o, drapeaux, mot10, palette, ecrans, attrs, mots, positions)


def reel(nom, secondes=10.0):
    """Les premières secondes d'un vrai film de la sauvegarde : les enregistrements sont repris tels quels, l'en-tête annonce leur nombre."""
    M = mkimv()
    chemin = os.path.join(FI.SAUVEGARDE, nom)
    with open(chemin, 'rb') as fh:
        donnees = fh.read()
    m = np.frombuffer(donnees[:len(donnees) // 2 * 2], '>u2').astype(int).tolist()
    h = m[:256]
    drapeaux, fps = h[9], h[5]
    n = min(h[7] | h[8] << 16, int(secondes * fps))
    images = [[0] * (MOTS * (3 if drapeaux & 4 else 1)) for _ in range(2 if drapeaux & 16 else 1)]
    attr = [0] * ATTR if drapeaux & 2 else None
    pos, ecrans, attrs, mots, positions = 256, [], [], [], []
    for k in range(n):
        positions.append(pos)
        image = images[k & 1] if drapeaux & 16 else images[0]
        pos, son = M.decode_record_words(m, pos, image, attr)
        ecrans.append(list(image))
        attrs.append(list(attr) if attr is not None else None)
        mots.append(np.array(son, np.uint16))
    tete = list(h)
    tete[7], tete[8] = n & 0xFFFF, n >> 16
    o = octets_de(tete) + donnees[512:2 * pos] + octets_de([FIN])
    return Film1(nom.upper(), fps, o, drapeaux, h[10], h[16:32] if drapeaux & 8 else None, ecrans, attrs, mots, positions)


def verifier(f, dossier):
    """Relit le fichier avec mkimv.read_imv : en-tête, images, attributs, son, et le rendu en couleurs. -> liste des erreurs."""
    M = mkimv()
    p = f.ecrire(dossier)
    err = []
    hdr, g = M.read_imv(p, with_attr=True)
    if (hdr[5], hdr[7] | hdr[8] << 16, hdr[9], hdr[4]) != (f.fps, f.n, f.drapeaux, f.h):
        err.append('%s : en-tête relu %s' % (f.nom, hdr[:12]))
    k = -1
    pal = M.header_palette(hdr)
    for k, (e, a, at) in enumerate(g):
        if list(e) != f.ecrans[k] or (at is not None and list(at) != f.attrs[k]) or list(a) != f.mots[k].tolist():
            err.append('%s : image %d, attributs ou son différents' % (f.nom, k))
            break
        if f.drapeaux & 4:
            rgb = M.render_rgb4(e, pal)
        else:
            t = at if at is not None else [(f.mot10 & 255) * 0x0101] * ATTR
            rgb = M.render_rgb(e, t)
        r = rgb.astype(np.uint16)
        r = (r[..., 0] >> 3) << 11 | (r[..., 1] >> 2) << 5 | r[..., 2] >> 3
        if not np.array_equal(r, f.refs[k]):
            err.append('%s : image %d, rendu en couleurs différent (%d pixels)' % (f.nom, k, int((r != f.refs[k]).sum())))
            break
    if not err and k != f.n - 1:
        err.append('%s : %d images relues au lieu de %d' % (f.nom, k + 1, f.n))
    return err


def jetons_presents(f):
    """(longueurs de SAUTE, de COPIE, de REMPLIT ; enregistrements vides ; images seules ; attributs seuls), en relisant les mots d'un film fabriqué."""
    m = np.frombuffer(f.octets, '>u2').astype(int).tolist()
    longueurs = [set(), set(), set()]
    vides = seules = attr_seuls = 0
    for p in f.positions:
        p += 1 + m[p]
        nb = []
        for _ in range((1 if f.drapeaux & 2 else 0) + (3 if f.drapeaux & 4 else 1)):
            c = 0
            while m[p]:
                t, n = m[p] >> 14, m[p] & 0x3FFF
                longueurs[t].add(n)
                p += 1 + (n if t == 1 else 1 if t == 2 else 0)
                c += 1
            p += 1
            nb.append(c)
        vides += not any(nb)
        if f.drapeaux & 2:
            seules += not nb[0] and bool(nb[1])
            attr_seuls += bool(nb[0]) and not nb[1]
    return longueurs, vides, seules, attr_seuls


# ------------------------------------------------------------------------------------------------ films faux ou abîmés
def abimes(f, k=20):
    """{nom : (octets, dernière image juste, ce que c'est)} à partir d'un film fabriqué."""
    o, pos = f.octets, f.positions
    nm = len(f.mots[k])
    q = pos[k] + 1 + nm                                        # le premier jeton de l'enregistrement k
    plans = 3 if f.drapeaux & 4 else 1

    def remplace(flux):
        return o[:2 * q] + octets_de(flux) + o[2 * pos[k + 1]:]
    vides = [0] * ((1 if f.drapeaux & 2 else 0) + plans - 1)     # les suites avant la dernière (attributs, pages 0 et 1)
    milieu = 2 * (pos[k] + (pos[k + 1] - pos[k]) // 2)
    d = {
        'DEBS.IMV': (remplace(vides + [MOTS - 4, 5, 0]), k - 1, 'un « saute » qui déborde de l\'image %d' % k),
        'DEBC.IMV': (remplace(vides + [MOTS - 4, 0x4000 | 8, *range(8), 0]), k - 1, 'une « copie » qui déborde de l\'image %d' % k),
        'DEBR.IMV': (remplace(vides + [0x8000 | 0x3FFF, 0x1234, 0]), k - 1, 'un « remplit » qui déborde de l\'image %d' % k),
        'TYPE3.IMV': (remplace(vides + [0x4001, 0xAAAA, 0xC005, 0]), k - 1, 'un jeton de type 3 à l\'image %d' % k),
        'FINTOT.IMV': (o[:2 * pos[k]] + octets_de([0xC000]), k - 1, 'la marque de fin à la place de l\'image %d' % k),
        'COUPE.IMV': (o[:milieu], k - 1, 'coupé au milieu de l\'enregistrement %d' % k),
        'COUPNET.IMV': (o[:2 * pos[k]], k - 1, 'coupé juste avant l\'enregistrement %d' % k),
    }
    if f.drapeaux & 2:
        d['ATTDEB.IMV'] = (remplace([ATTR - 2, 0x8000 | 8, 0x0F0F, 0, 0]), k - 1, 'un jeton d\'attributs qui déborde à l\'image %d' % k)
    return d


def faux(mono, quatre):
    """{nom : (octets, ce que c'est)} : « pas une vidéo » (§4.6), à partir d'un bon film 1 bit et d'un bon film 4 bits."""
    def mot(f, i, v):
        o = f.octets
        return o[:2 * i] + bytes([v >> 8 & 255, v & 255]) + o[2 * i + 2:]
    return {
        'F06.IMV': (mot(quatre, 9, 4 | 2 | 1), '4 bits et couleur par case à la fois'),
        'F08.IMV': (mot(mono, 9, 8 | 1), 'palette sans image 4 bits'),
        'F10.IMV': (mot(mono, 9, 16 | 1), 'double tampon sans image 4 bits'),
        'F20.IMV': (mot(mono, 9, 0x20 | 1), 'drapeau inconnu (bit 5)'),
        'L320.IMV': (mot(mono, 3, 320), 'largeur 320'),
        'H200.IMV': (mot(mono, 4, 200), 'hauteur 200'),
        'H144M.IMV': (mot(mono, 4, 144), '1 bit en 144 lignes'),
        'H192Q.IMV': (mot(quatre, 4, 192), '4 bits en 192 lignes'),
        'TETE.IMV': (mono.octets[:100], 'en-tête coupé à 100 octets'),
    }


def principal(dossier):
    err = []
    bons = [fabriquer('%s.IMV' % c.upper()[:8], c, 60, graine=2) for c in CAS]
    bons += [fabriquer('C10.IMV', 'case', 30, fps=10, graine=3), fabriquer('Q15.IMV', 'double', 45, fps=15, graine=4),
             fabriquer('MUET1.IMV', 'mono', 60, son=False, graine=5)]
    for f in bons:
        err += verifier(f, dossier)
        longueurs, vides, seules, attr_seuls = jetons_presents(f)
        print('%-12s %3d images à %2d/s, %7d octets, son %6d, son de l\'enregistrement 0 : %4d mots, %d images différentes, %d vides'
              % (f.nom, f.n, f.fps, len(f.octets), len(f.echantillons), len(f.mots[0]), len({r.tobytes() for r in f.refs}), vides))
        for nom, s in zip(('saute', 'copie', 'remplit'), longueurs):
            if not s or 1 not in s and f.n >= 60 and not f.drapeaux & 2:
                err.append('%s : %s de longueur 1 absent (%s)' % (f.nom, nom, sorted(s)[:8]))
        if not f.drapeaux & 2 and f.n >= 60 and not all(MOTS in s or MOTS - 1 in s for s in longueurs):
            err.append('%s : pas de jeton d\'une page entière' % f.nom)
        if f.drapeaux & 2 and f.n >= 30 and not (seules and attr_seuls and vides):
            err.append('%s : images seules %d, attributs seuls %d, vides %d' % (f.nom, seules, attr_seuls, vides))
        if f.fps <= 15 and f.son and len(f.mots[0]) <= 1024:
            err.append('%s : l\'enregistrement 0 n\'a que %d mots de son' % (f.nom, len(f.mots[0])))
    M = mkimv()
    for base in (bons[0], bons[1], bons[4]):
        for nom, (o, dernier, quoi) in abimes(base).items():
            p = os.path.join(dossier, nom)
            with open(p, 'wb') as fh:
                fh.write(o)
            n, bon = 0, True
            try:
                _, g = M.read_imv(p)
                for e, a in g:
                    bon = bon and list(e) == base.ecrans[n]
                    n += 1
                fini = 'fini sans erreur'
            except Exception as ex:          # noqa: BLE001
                fini = type(ex).__name__
            # read_imv doit donner les images d'avant le défaut puis une erreur
            if n != dernier + 1 or not bon or fini == 'fini sans erreur':
                err.append('%s / %s : read_imv donne %d images (%s), attendu %d puis une erreur' % (base.nom, nom, n, fini, dernier + 1))
    for nom in ('TETO4.IMV', 'TETO5.IMV', 'TETOC.IMV', 'BADAPPLE.IMV', 'jami.IMV', 'PYRA-FLI.IMV'):
        f = reel(nom)
        e = verifier(f, dossier)
        err += e
        print('%-12s %3d images, %dx%d, drapeaux 0x%02X, %d échantillons, %d images différentes, %d octets'
              % (nom, f.n, W, f.h, f.drapeaux, len(f.echantillons), len({r.tobytes() for r in f.refs}), len(f.octets)))
    print('films1 : %d erreur(s)' % len(err))
    for e in err:
        print('  ERREUR %s' % e)
    return 1 if err else 0


if __name__ == '__main__':
    sys.exit(principal(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get('TMPDIR', '/tmp'), 'irchystem_video', 'films1')))
