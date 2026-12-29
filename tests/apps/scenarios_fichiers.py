#!/usr/bin/env python3
"""scenarios_fichiers.py : le gestionnaire de fichiers FICHIERS.IRX (lot A1), écrit d'après le CONTRAT (rapport 34) et la disposition de la fenêtre donnée par
l'auteur, sans lire le programme.

    python3 scenarios_fichiers.py --noyau /chemin/IRCHYS.IMX --apps /chemin/build/os [--liste] [--graine N] [--faute NOM] [G01 G02 ...]

Le banc ne lit que l'ÉCRAN et la CARTE. Il tient un modèle Python du disque (dictionnaires : nom -> octets ou sous-dossier) ; après chaque opération la
carte (image d'origine + secteurs écrits) est relue par mtools (mcopy -s) et vérifiée par fsck.fat -n, puis comparée au modèle. Quand une opération est
interrompue (Échap, carte pleine, carte retirée, arrêt), l'ordre des fichiers n'est pas fixé : on vérifie alors qu'aucun fichier n'est perdu ni à moitié
écrit (voir `surete_copie`).

--faute NOM fausse exprès le MODÈLE, pour prouver que le banc voit les écarts : « copie » (oublie un fichier copié), « tilde » (NOM~2 au lieu de NOM~1),
« passer » (« Passer » remplace), « message » (compte d'un de trop), « suppr » (le modèle garde un fichier supprimé)."""
import argparse
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, os.path.join(ICI, '..', 'terminal'))
import numpy as np      # noqa: E402
import banc as BA       # noqa: E402
import ecran as E       # noqa: E402
import progs as P       # noqa: E402
import sdcard8 as SD    # noqa: E402

SORTIE = os.path.join(ICI, 'sortie')
NOYAU = APPS = None
GRAINE = None
FAUTE = None
CREES = []              # les essais du scénario en cours

# touches HID
K_ENTREE, K_ECHAP, K_RETOUR = 0x28, 0x29, 0x2A
K_F2, K_F5, K_F7 = 0x3B, 0x3E, 0x40
K_DEBUT, K_PGHAUT, K_SUPPR, K_FIN, K_PGBAS = 0x4A, 0x4B, 0x4C, 0x4D, 0x4E
K_DROITE, K_GAUCHE, K_BAS, K_HAUT = 0x4F, 0x50, 0x51, 0x52
CTRL, MAJ = 0xE0, 0xE1

NOIR, BLANC = E.NOIR, E.BLANC
BOUTONS = {'Ouvrir': 31, 'Copier': 91, 'Couper': 151, 'Coller': 211, 'Renommer': 279, 'Suppr.': 347, '+Doss.': 407}
REPONSES = ('Supprimer', 'Annuler', 'Remplacer', 'Passer', 'Continuer', 'Arr\xeater')
FINS = ('copi\xe9', 'd\xe9plac\xe9', 'supprim\xe9', 'Arr\xeat\xe9', 'carte pleine', 'erreur de la carte', 'occup\xe9', 'existe d\xe9j\xe0', 'pas vide',
        'introuvable', 'impossible', 'invalide', 'annul\xe9', 'd\xe9j\xe0 dans', 'porte ce nom', 'cach\xe9', 'syst\xe8me', '\xe0 copier', '\xe0 d\xe9placer',
        'pas de programme', 'se lance', 'plus de place', 'trop long', 'ne se lit pas', 'pass\xe9', 'rien de fait')


class Abandon(Exception):
    """La suite du scénario n'a plus de sens."""


def pl(n, mot):
    return '%d %s%s' % (n, mot, 's' if n > 1 else '')


def mil(n):
    return '{:,}'.format(n).replace(',', ' ')


def octets(n, graine=1):
    return SD.donnees_motif(n, graine)


def gros(n, graine=1):
    """n octets reproductibles, fabriqués vite (2 Mo)."""
    return random.Random(graine).randbytes(n)


# ======================================================================================================
#  Le disque : modèle et relecture
# ======================================================================================================
def copie_arbre(t):
    return {k: (copie_arbre(v) if isinstance(v, dict) else v) for k, v in t.items()}


def noeud(t, chemin):
    for n in chemin:
        if not isinstance(t, dict) or n not in t:
            return None
        t = t[n]
    return t


def a_plat(t, pre=()):
    """{chemin: octets, ou None pour un dossier}"""
    out = {}
    for k, v in t.items():
        p = pre + (k,)
        if isinstance(v, dict):
            out[p] = None
            out.update(a_plat(v, p))
        else:
            out[p] = v
    return out


def contenu(v):
    """(fichiers, dossiers) contenus dans le dossier v, sans le compter."""
    f = d = 0
    for x in v.values():
        if isinstance(x, dict):
            a, b = contenu(x)
            f, d = f + a, d + b + 1
        else:
            f += 1
    return f, d


def profondeur(v):
    """Nombre de niveaux de dossiers d'une entrée (un fichier : 0 ; un dossier vide : 1)."""
    if not isinstance(v, dict):
        return 0
    return 1 + max([profondeur(x) for x in v.values()] + [0])


def tri(dossier):
    """L'ordre d'affichage : dossiers d'abord, puis fichiers, dans l'ordre des codes des caractères."""
    return sorted(n for n in dossier if isinstance(dossier[n], dict)) + sorted(n for n in dossier if not isinstance(dossier[n], dict))


def lire_carte(img):
    """La carte relue par mtools : arbre."""
    tmp = tempfile.mkdtemp(prefix='gf_')
    try:
        r = subprocess.run(['mcopy', '-i', img, '-s', '-n', '-Q', '::/', tmp], capture_output=True)
        if r.returncode:
            raise RuntimeError('mcopy : %s' % r.stderr.decode('latin-1')[:300])

        def lire(d):
            out = {}
            for n in os.listdir(d):
                p = os.path.join(d, n)
                if os.path.isdir(p):
                    out[n.upper()] = lire(p)
                else:
                    with open(p, 'rb') as fh:
                        out[n.upper()] = fh.read()
            return out
        return lire(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def resume(v):
    return '<dossier>' if v is None else '%d octets' % len(v)


def etat_de(v):
    return 'absent' if v is None else resume(v)


def fsck_dit(txt):
    return ' | '.join(l.strip() for l in txt.split('\n') if re.search('lost|[Rr]eclaim|unused|differ|size|chain|Free cluster|Orphan', l)
                      and 'sectors' not in l and 'minimum' not in l)[:300]


def differences(attendu, vrai):
    a, v = a_plat(attendu), a_plat(vrai)
    out = []
    for p in sorted(set(a) | set(v)):
        n = '/' + '/'.join(p)
        if p not in v:
            out.append('MANQUE %s (%s)' % (n, resume(a[p])))
        elif p not in a:
            out.append('EN TROP %s (%s)' % (n, resume(v[p])))
        elif a[p] != v[p]:
            out.append('CHANGÉ %s : %s au lieu de %s' % (n, resume(v[p]), resume(a[p])))
    return out


# ---- le modèle des opérations ----
def tilde(nom, occupes):
    base, point, ext = nom.partition('.')
    k = 2 if FAUTE == 'tilde' else 1
    while True:
        s = '~%d' % k
        n = base[:8 - len(s)] + s + point + ext
        if n not in occupes:
            return n
        k += 1


class Plan:
    """Ce que doit faire « Coller » d'après le contrat."""

    def __init__(self, disque, src, noms, dst, couper):
        self.disque, self.src, self.noms, self.dst, self.couper = disque, src, list(noms), dst, couper
        self.refus = None
        self.fichiers = []          # (source, arrivée, existe déjà)
        self.tops = []              # (nom, chemin source, chemin d'arrivée)
        if couper and src == dst:
            self.refus = 'd\xe9j\xe0 dans ce dossier'
            return
        occupes = set(noeud(disque, dst))
        for n in noms:
            s = src + (n,)
            v = noeud(disque, s)
            dn = n
            if not couper and src == dst:
                dn = tilde(n, occupes)
                occupes.add(dn)
            d = dst + (dn,)
            self.tops.append((n, s, d))
            cible = noeud(disque, d)
            if isinstance(v, dict) and dst[:len(s)] == s:
                self.refus = 'impossible : un dossier dans lui-m\xeame'
            elif cible is not None and s != d and s[:len(d)] == d:
                self.refus = 'impossible : le dossier d\'arriv\xe9e contient la source'
            elif len(dst) + profondeur(v) > 8:
                self.refus = 'impossible : plus de 8 niveaux de dossiers'
            if self.refus:
                return
            self._parcours(v, cible, s, d)
            if self.refus:
                return

    def _parcours(self, v, cible, s, d):
        if cible is not None and isinstance(v, dict) != isinstance(cible, dict):
            self.refus = '%s : un %s porte ce nom' % (d[-1], 'dossier' if isinstance(cible, dict) else 'fichier')
            return
        if isinstance(v, dict):
            for k, x in v.items():
                self._parcours(x, None if cible is None else cible.get(k), s + (k,), d + (k,))
        else:
            self.fichiers.append((s, d, cible is not None))

    @property
    def existants(self):
        return sum(1 for f in self.fichiers if f[2])

    def question(self):
        n = self.existants
        return None if not n else '%d fichier%s' % (n, ' existe d\xe9j\xe0' if n == 1 else 's existent d\xe9j\xe0')

    def appliquer(self, mode=None):
        """Fait l'opération sur le modèle ; rend le message attendu (str, ou motif compilé quand le contrat ne fixe pas le compte)."""
        if FAUTE == 'passer' and mode == 'Passer':
            mode = 'Remplacer'
        passes = sum(1 for f in self.fichiers if f[2] and mode == 'Passer')
        queue = ', %s' % pl(passes, 'pass\xe9') if passes else ''
        d = self.disque
        if not self.couper:
            faits, crees, data = 0, 0, {s: noeud(d, s) for s, _, _ in self.fichiers}

            def dossiers(v, a):
                nonlocal crees
                if not isinstance(v, dict):
                    return
                p = noeud(d, a[:-1])
                if a[-1] not in p:
                    p[a[-1]] = {}
                    crees += 1
                for k, x in list(v.items()):
                    dossiers(x, a + (k,))
            photos = [(copie_arbre(noeud(d, s)) if isinstance(noeud(d, s), dict) else None, a) for _, s, a in self.tops]
            for v, a in photos:
                if v is not None:
                    dossiers(v, a)
            for s, a, existe in self.fichiers:
                if existe and mode == 'Passer':
                    continue
                noeud(d, a[:-1])[a[-1]] = data[s]
                faits += 1
            if FAUTE == 'copie' and faits:
                s, a, _ = self.fichiers[-1]
                noeud(d, a[:-1]).pop(a[-1], None)
            if FAUTE == 'message':
                faits += 1
            if crees and faits:
                return '%s et %s copi\xe9s%s' % (pl(faits, 'fichier'), pl(crees, 'dossier'), queue)
            if crees:
                return '%s copi\xe9%s%s' % (pl(crees, 'dossier'), 's' if crees > 1 else '', queue)
            if faits:
                return '%s copi\xe9%s%s' % (pl(faits, 'fichier'), 's' if faits > 1 else '', queue)
            return re.compile('pass|copi|rien')
        faits, fusion = 0, False
        for n, s, a in self.tops:
            v, c = noeud(d, s), noeud(d, a)
            if c is None:
                noeud(d, a[:-1])[a[-1]] = noeud(d, s[:-1]).pop(s[-1])
                faits += 1
                continue
            if isinstance(v, dict):
                fusion = True
                self._fusionner(s, a, mode)
                if not noeud(d, s):
                    del noeud(d, s[:-1])[s[-1]]
                faits += 1
            elif mode != 'Passer':
                noeud(d, a[:-1])[a[-1]] = noeud(d, s[:-1]).pop(s[-1])
                faits += 1
        if FAUTE == 'copie' and faits and not fusion:
            n, s, a = self.tops[-1]
            noeud(d, a[:-1]).pop(a[-1], None)
        if fusion or not faits:
            return re.compile('d\xe9plac|pass|rien')
        if FAUTE == 'message':
            faits += 1
        return '%s d\xe9plac\xe9%s%s' % (pl(faits, '\xe9l\xe9ment'), 's' if faits > 1 else '', queue)

    def _fusionner(self, s, a, mode):
        d = self.disque
        for k in list(noeud(d, s)):
            v, c = noeud(d, s)[k], noeud(d, a).get(k)
            if c is None:
                noeud(d, a)[k] = noeud(d, s).pop(k)
            elif isinstance(v, dict):
                self._fusionner(s + (k,), a + (k,), mode)
                if not noeud(d, s + (k,)):
                    del noeud(d, s)[k]
            elif mode != 'Passer':
                noeud(d, a)[k] = noeud(d, s).pop(k)


def question_suppr(d, noms):
    """Le texte de la question, d'après la disposition."""
    vs = [d[n] for n in noms]
    if len(noms) == 1:
        n, v = noms[0], vs[0]
        if not isinstance(v, dict):
            return 'Supprimer %s ?' % n
        if not v:
            return 'Supprimer le dossier vide %s ?' % n
        f, dd = contenu(v)
        morceaux = ([pl(f, 'fichier')] if f else []) + ([pl(dd, 'dossier')] if dd else [])
        return 'Supprimer %s : %s ?' % (n, ', '.join(morceaux))
    f, dd = contenu({n: d[n] for n in noms})
    morceaux = ([pl(f, 'fichier')] if f else []) + ([pl(dd, 'dossier')] if dd else [])
    return 'Supprimer %s ?' % ' et '.join(morceaux)


def message_suppr(d, noms):
    f, dd = contenu({n: d[n] for n in noms})
    if FAUTE == 'message':
        f += 1
    if f and dd:
        return '%s et %s supprim\xe9s' % (pl(f, 'fichier'), pl(dd, 'dossier'))
    n, mot = (f, 'fichier') if f else (dd, 'dossier')
    return '%s supprim\xe9%s' % (pl(n, mot), 's' if n > 1 else '')


# ======================================================================================================
#  La lecture de l'écran
# ======================================================================================================
_glyphes = None


def glyphes():
    global _glyphes
    if _glyphes is None:
        police = E.gm.load_font(os.path.join(BA.IM1, 'font_ref.hex'))
        _glyphes = {}
        for c in list(range(32, 127)) + list(range(160, 256)):
            m = np.array([[police[c * 16 + l] >> (7 - b) & 1 for b in range(8)] for l in range(16)], dtype=bool)
            _glyphes.setdefault(m.tobytes(), ' ' if c == 160 else chr(c))
    return _glyphes


def decode(z, x, y, n):
    """n caractères 8 x 16 à partir de (x, y) : le fond est la couleur la plus fréquente ; « ? » pour une case inconnue."""
    g = glyphes()
    n = min(n, (z.shape[1] - x) // 8)
    if n <= 0:
        return ''
    s = z[y:y + 16, x:x + 8 * n]
    if s.shape[0] < 16:
        return ''
    cols, nb = np.unique(s, return_counts=True)
    encre = s != cols[np.argmax(nb)]
    return ''.join(g.get(encre[:, 8 * k:8 * k + 8].tobytes(), '?') for k in range(n))


def lire_texte(z, x, ys, n):
    """La meilleure lecture parmi les hauteurs `ys` (le moins de cases inconnues, puis le plus de texte)."""
    best = None
    for y in ys:
        if 0 <= y <= z.shape[0] - 16:
            t = decode(z, x, y, n)
            k = (t.count('?'), -len(t.replace(' ', '')))
            if best is None or k < best[0]:
                best = (k, t)
    return best[1] if best else ''


def chercher(img, texte, x0, y0, x1, y1, encres=(NOIR, BLANC)):
    """(x, y) de `texte` dans le rectangle, ou None."""
    g = {c: np.frombuffer(m, dtype=bool).reshape(16, 8) for m, c in glyphes().items()}
    motif = np.concatenate([g[c] for c in texte], axis=1)
    r, c = np.argwhere(motif)[0]
    for encre in encres:
        masque = img[y0:y1, x0:x1] == encre
        for y, x in np.argwhere(masque):
            yy, xx = y - r, x - c
            if yy < 0 or xx < 0:
                continue
            s = masque[yy:yy + 16, xx:xx + motif.shape[1]]
            if s.shape == motif.shape and (s == motif).all():
                return (int(x0 + xx), int(y0 + yy))
    return None


class Ligne:
    def __init__(self, k, nom, taille, choisie, icone):
        self.k, self.nom, self.taille, self.choisie, self.icone = k, nom, taille, choisie, icone

    def __repr__(self):
        return '%s%s %s' % ('*' if self.choisie else '', self.nom, self.taille)


class Fen:
    """Une fenêtre « Fichiers » : coin du cadre, zone utile, et ce que le banc sait d'elle."""

    def __init__(self, x, y, l=440, h=380):
        self.x, self.y, self.l, self.h = x, y, l, h
        self.dossier = ()

    @property
    def zx(self):
        return self.x + 5

    @property
    def zy(self):
        return self.y + 22

    @property
    def nlignes(self):
        return (self.h - 74) // 18


# ======================================================================================================
#  La machine
# ======================================================================================================
class Banc(BA.Banc):
    def __init__(self, img):
        self.img = img
        self.card = BA.SDCard.from_image(img)
        self.carte = BA.CA.spec(None)
        self.gfx = BA.CA.fabriquer(BA.GfxCardRapide, None)
        self.s = BA.SessionRapide(os.path.join(BA.IM1, 'monitor_uart.hex'), self.card, gfx=self.gfx, timing='nouveau')
        self.cpu = self.s.cpu
        self.cpu.sd_timing = True
        self.pos_uart = len(self.cpu.uart_tx)
        self.texte_uart = ''
        self.lignes_vues = 0
        self.n_images = 0

    def images(self, n=1):
        self.n_images += n
        BA.Banc.images(self, n)

    def ecrits(self):
        """Nombre de secteurs écrits depuis le départ."""
        return sum(1 for x in self.card.log if x[0] == 'w')

    def instantane(self):
        """La carte telle qu'elle est maintenant, dans un fichier."""
        fin = self.img + '.fin'
        shutil.copyfile(self.img, fin)
        with open(fin, 'r+b') as fh:
            for lba, sec in self.card.sectors.items():
                fh.seek((lba - self.card.image_off) * 512)
                fh.write(sec)
        return fin


class Essai:
    def __init__(self, nom):
        CREES.append(self)
        self.nom, self.res, self.t0 = nom, [], time.time()
        self.b = None
        self.imgs = []
        self.p = (640, 360)
        self.disque = {}
        self.dernier_clic = None

    # ---- résultats ----
    def ok(self, texte, cond, detail=''):
        self.res.append(bool(cond))
        print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> ' + str(detail)[:1200]), flush=True)
        if not cond:
            self.photo()
        return bool(cond)

    def exiger(self, texte, cond, detail=''):
        if not self.ok(texte, cond, detail):
            raise Abandon(texte)

    def egal(self, texte, vu, attendu):
        return self.ok('%s : %r' % (texte, attendu), vu == attendu, 'lu %r' % (vu,))

    def note(self, texte):
        print('   NOTE  ' + texte, flush=True)

    def photo(self):
        if not self.b:
            return
        try:
            from PIL import Image
            os.makedirs(SORTIE, exist_ok=True)
            a = self.b.ecran()
            Image.fromarray(np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], axis=2).astype(np.uint8)).save(
                os.path.join(SORTIE, '%s_%d.png' % (self.nom, sum(1 for r in self.res if not r))))
        except Exception:      # noqa: BLE001
            pass

    # ---- carte et démarrage ----
    def carte(self, arbre=None, fichiers_t=None, demarre=('FICHIERS.IRX',), apps=(), extra=None, libre=None, size_mb=40, apres=None):
        """arbre : {nom: octets | {…}} à la racine ; fichiers_t : le contenu du dossier T ; apps : noms pris dans --apps (BIN : tout /BIN) ;
        extra : {nom: octets} ; libre : nombre de clusters de 4 Ko laissés libres ; apres(img) : retouches faites avec mtools avant la relecture."""
        os.makedirs(BA.BUILD, exist_ok=True)
        img = os.path.join(BA.BUILD, '%s_%d.img' % (self.nom, len(self.imgs)))
        self.imgs.append(img)

        def app(n):
            with open(os.path.join(APPS, n), 'rb') as fh:
                return fh.read()
        with open(NOYAU, 'rb') as fh:
            racine = {'IRCHYS.IMX': fh.read(), 'DEMARRE.TXT': ('\r\n'.join(demarre) + '\r\n').encode('latin-1'),
                      'FICHIERS.IRX': app('FICHIERS.IRX'), 'FICHIERS.BK2': app('FICHIERS.BK2')}
        for n in apps:
            if n == 'BIN':
                racine['BIN'] = {f: app(os.path.join('BIN', f)) for f in os.listdir(os.path.join(APPS, 'BIN'))}
            else:
                racine[n] = app(n)
        racine.update(extra or {})
        racine.update(arbre or {})
        if fichiers_t is not None:
            racine['T'] = fichiers_t
        ent = []

        def poser(d, pre):
            lot = [(n, v) for n, v in d.items() if not isinstance(v, dict)]
            for i in range(0, len(lot), 200):
                ent.append(('lot', lot[i:i + 200], pre))
            for n, v in d.items():
                if isinstance(v, dict):
                    ch = (pre + '/' if pre else '') + n
                    ent.append(('d', ch))
                    poser(v, ch)
        poser(racine, '')
        SD.creer(img, ent, size_mb=size_mb)
        if apres:
            apres(img)
        if libre is not None:
            n = SD.libre_mdir(img) // 4096 - libre
            if n <= 0:
                raise RuntimeError('carte : impossible de laisser %d clusters libres' % libre)
            racine['BOURRE.BIN'] = bytes(n * 4096)
            p = img + '.bourre'
            with open(p, 'wb') as fh:
                fh.write(racine['BOURRE.BIN'])
            subprocess.run(['mcopy', '-i', img, p, '::BOURRE.BIN'], check=True, capture_output=True)
            os.remove(p)
        self.disque = lire_carte(img)
        if apres is None and a_plat(self.disque) != a_plat(racine):
            raise RuntimeError('carte mal faite : %s' % differences(racine, self.disque)[:5])
        return img

    def demarrer(self, fenetres=1, attente=60, **kw):
        img = self.carte(**kw) if kw else self.imgs[-1]
        self.b = Banc(img)
        self.p = (640, 360)
        self.b.souris(0, 0, 0)
        self.b.images(1)
        self.b.demarrer(max_images=900)
        self.b.images(attente)
        self.f = [Fen(40 + 24 * i, 40 + 24 * i) for i in range(fenetres)]
        self.dernier_clic = None
        self.garer()
        return self.f[0]

    def fin(self):
        for i in self.imgs:
            for p in (i, i + '.fin'):
                try:
                    os.remove(p)
                except OSError:
                    pass
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, sum(self.res), len(self.res), time.time() - self.t0), flush=True)

    # ---- souris et clavier ----
    def vers(self, x, y, btn=0):
        self.b.bouger(x - self.p[0], y - self.p[1], btn)
        self.p = (x, y)

    def garer(self):
        self.vers(1180, 660)
        self.b.images(2)

    def point(self, f, x, y):
        return f.zx + x, f.zy + y

    def clic(self, x, y, mods=(), duree=2, btn=1):
        """Survole quelques images, puis appuie."""
        self.vers(x, y)
        for m in mods:
            self.b.cpu.touche(m, True)
        self.b.images(4)
        self.b.clic(btn, duree)
        for m in mods:
            self.b.cpu.touche(m, False)
        self.b.images(2)

    def clic_zone(self, f, x, y, mods=()):
        self.clic(*self.point(f, x, y), mods=mods)

    def touche(self, hid, mods=()):
        self.b.touche(hid, mods, duree=2)
        self.b.images(2)

    def ctrl(self, lettre, mods=()):
        self.touche(BA.hid_lettre(lettre), (CTRL,) + tuple(mods))

    def lettre(self, c):
        self.touche(BA.hid_lettre(c))

    def taper(self, texte):
        for c in texte:
            if c == ' ':
                self.touche(0x2C)
            else:
                self.b.taper(c)
        self.b.images(3)

    def molette(self, f, dz, garer=True):
        self.vers(*self.point(f, 220, 150))
        self.b.images(2)
        self.b.cpu.souris(0, 0, 0, dz)
        self.b.images(5)
        if garer:
            self.garer()

    # ---- lecture ----
    def zone(self, f):
        img = self.b.ecran565()
        return img[f.zy:f.zy + f.h, f.zx:f.zx + f.l]

    def lignes(self, f, z=None):
        z = self.zone(f) if z is None else z
        out = []
        for k in range(f.nlignes):
            y = 22 + 18 * k
            nom = lire_texte(z, 28, (y + 1, y + 2, y), 14).rstrip()
            if not nom:
                continue
            taille = lire_texte(z, f.l - 20 - 96, (y + 1, y + 2, y), 12).strip()
            out.append(Ligne(k, nom, taille, int(z[y + 9, 2]) != BLANC, z[y + 1:y + 17, 6:22].copy()))
        return out

    def chemin(self, f, z=None):
        z = self.zone(f) if z is None else z
        return lire_texte(z, 28, (3, 2, 4), (f.l - 30) // 8).rstrip()

    def statut(self, f, z=None):
        z = self.zone(f) if z is None else z
        ys = (f.h - 21, f.h - 22, f.h - 20)
        t = lire_texte(z, 6, ys, (f.l - 10) // 8).rstrip()
        if '?' in t:            # la place libre est calée à droite, hors de la grille du texte de gauche
            gauche = re.split(r'\s{2,}|\s*\?', t)[0]
            droite = re.split(r'\s{2,}', lire_texte(z, f.l - 6 - 128, ys, 16).strip())[-1]
            t = '%s  %s' % (gauche, droite)
        return t

    def message(self, f):
        return self.statut(f)

    def etat(self, f):
        """('question', texte, [(réponse, x du centre)]) | ('travail', texte, None) | ('normal', état, None)."""
        z = self.zone(f)
        reps, x = [], 6
        while x < f.l - 24:
            lab = suffixe = None
            for y in (f.h - 22, f.h - 23, f.h - 21, f.h - 20):
                for r in REPONSES:
                    if decode(z, x + 8, y, len(r)) == r:
                        lab, suffixe = r, decode(z, x + 8 + 8 * len(r), y, 4)
                if lab:
                    break
            if not lab or (lab == 'Arr\xeater' and x > 300):      # le bouton « Arrêter » du travail est à droite
                break
            m = re.match(r'%s( \(.\))?' % lab, lab + suffixe)
            larg = 8 * len(m.group(0)) + 16
            reps.append((lab, x + larg // 2))
            x += larg + 8
        haut = (f.h - 46, f.h - 45, f.h - 47)
        if reps:
            return ('question', lire_texte(z, 6, haut, (f.l - 10) // 8).strip(), reps)
        for dx in range(f.l - 80, f.l - 62):
            if 'Arr\xeater' in (decode(z, dx, f.h - 22, 7), decode(z, dx, f.h - 23, 7)):
                return ('travail', lire_texte(z, 6, haut, (f.l - 10) // 8).strip(), None)
        return ('normal', self.statut(f, z), None)

    def finir(self, f, max_images=1500, pas=3):
        """Attend la fin : une question, ou un message de fin."""
        k = 0
        while True:
            p = max(pas, min(60, k // 10))          # long travail : on regarde moins souvent
            self.b.images(p)
            k += p
            e = self.etat(f)
            if e[0] == 'question':
                self.b.images(4)
                return self.etat(f)
            if e[0] == 'normal' and any(m in e[1] for m in FINS):
                return e
            if k >= max_images:
                return e

    # ---- vérification de la carte ----
    def relire(self):
        img = self.b.instantane()
        code, txt = SD.fsck(img)
        return lire_carte(img), code, txt

    def verifier(self, texte):
        vrai, code, txt = self.relire()
        diff = differences(self.disque, vrai)
        r = self.ok('%s : carte = modèle' % texte, not diff, diff[:8])
        r2 = self.ok('%s : fsck.fat propre' % texte, code == 0, txt[-600:])
        if diff:
            self.disque = vrai          # on repart de la réalité, pour ne pas répéter le même échec
        return r and r2

    # ---- choisir, naviguer ----
    def trouver(self, f, nom):
        """La Ligne `nom` de la fenêtre, en faisant défiler à la molette s'il le faut."""
        for essai in range(3):
            for l in self.lignes(f):
                if l.nom == nom:
                    return l
            d = noeud(self.disque, f.dossier)
            if d is None or nom not in d:
                break
            i = tri(d).index(nom)
            self.molette(f, 127, garer=False)
            self.molette(f, 127, garer=False)
            n = max(0, i - f.nlignes // 2) // 3
            while n > 0:
                self.molette(f, -min(n, 127), garer=False)
                n -= min(n, 127)
            self.garer()
            self.b.images(4 + 8 * essai)
        raise Abandon('pas de ligne « %s » dans %s : %s' % (nom, '/' + '/'.join(f.dossier), self.lignes(f)))

    def clic_ligne(self, f, nom, mods=()):
        l = self.trouver(f, nom)
        x, y = self.point(f, 200, 22 + 18 * l.k + 9)
        if self.dernier_clic == (x, y):
            self.b.images(28)               # plus de 400 ms : pas un double clic
        self.clic(x, y, mods=mods)
        self.dernier_clic = (x, y)
        self.garer()

    def choisir(self, f, noms):
        for i, n in enumerate(noms):
            self.clic_ligne(f, n, mods=(CTRL,) if i else ())

    def choisis(self, f):
        return [l.nom for l in self.lignes(f) if l.choisie]

    def entrer(self, f, nom):
        self.clic_ligne(f, nom)
        self.touche(K_ENTREE)
        f.dossier += (nom,)
        self.dernier_clic = None
        self.attendre_chemin(f)

    def attendre_chemin(self, f, n=600):
        """Attend que le chemin du haut soit celui de f.dossier et que la liste soit peinte (un gros dossier prend du temps à lire)."""
        t = '/' + '/'.join(f.dossier)
        self.b.images(6)
        for _ in range(n // 6):
            vu = self.chemin(f)
            d = noeud(self.disque, f.dossier)
            if (vu == t or vu.startswith('...') and t.endswith(vu[3:])) and (not d or self.lignes(f)):
                break
            self.b.images(6)
        self.b.images(4)

    def double(self, f, nom):
        l = self.trouver(f, nom)
        x, y = self.point(f, 200, 22 + 18 * l.k + 9)
        self.vers(x, y)
        self.b.images(30)
        self.b.clic(1, 2)
        self.b.clic(1, 2)
        self.b.images(4)
        self.dernier_clic = (x, y)
        self.garer()

    def remonter(self, f):
        self.touche(K_RETOUR)
        f.dossier = f.dossier[:-1]
        self.attendre_chemin(f)

    def aller(self, f, chemin):
        chemin = tuple(chemin)
        while f.dossier != chemin[:len(f.dossier)]:
            self.remonter(f)
        for n in chemin[len(f.dossier):]:
            self.entrer(f, n)
        t = '/' + '/'.join(chemin)
        vu = self.chemin(f)
        if vu != t:
            self.b.images(30)
            vu = self.chemin(f)
        if vu != t and not (vu.startswith('...') and t.endswith(vu[3:])):
            raise Abandon('chemin attendu %s, lu %s (état « %s »)' % (t, vu, self.statut(f)))

    def activer(self, f):
        """Un clic sur la barre de titre."""
        self.clic(f.x + 120, f.y + 10)
        self.garer()

    def tirer(self, x, y, dx, dy):
        """Appui en (x, y), glisser de (dx, dy), lâcher."""
        self.vers(x, y)
        self.b.images(4)
        self.b.bouton(1)
        self.b.bouger(dx, dy, 1)
        self.p = (x + dx, y + dy)
        self.b.images(4)
        self.b.bouton(0)
        self.b.images(8)
        self.dernier_clic = None

    def deplacer_fenetre(self, f, x, y):
        self.tirer(f.x + 120, f.y + 10, x - f.x, y - f.y)
        f.x, f.y = x, y
        self.garer()

    # ---- les actions ----
    def agir(self, f, action, par='souris'):
        if par == 'souris':
            self.clic_zone(f, BOUTONS[action], f.h - 40)
            self.garer()
        else:
            {'Ouvrir': lambda: self.touche(K_ENTREE), 'Copier': lambda: self.ctrl('c'), 'Couper': lambda: self.ctrl('x'), 'Coller': lambda: self.ctrl('v'),
             'Renommer': lambda: self.touche(K_F2), 'Suppr.': lambda: self.touche(K_SUPPR), '+Doss.': lambda: self.touche(K_F7)}[action]()
        self.dernier_clic = None

    def repondre(self, f, reponse, par='souris'):
        e = self.etat(f)
        self.exiger('une question est posée avant de répondre « %s »' % reponse, e[0] == 'question', e)
        noms = [r[0] for r in e[2]]
        self.exiger('la réponse « %s » est proposée' % reponse, reponse in noms, noms)
        if par == 'souris':
            self.clic_zone(f, dict(e[2])[reponse], f.h - 15)
            self.garer()
        elif par == 'clavier':
            self.lettre({'Supprimer': 's', 'Annuler': 'a', 'Remplacer': 'r', 'Passer': 'p', 'Continuer': 'c', 'Arr\xeater': 'a'}[reponse])
        else:
            self.exiger('« %s » est la dernière réponse (celle d\'Entrée et d\'Échap)' % reponse, noms[-1] == reponse, noms)
            self.touche(K_ENTREE if par == 'entree' else K_ECHAP)

    def retenir(self, f, noms, couper=False, par='souris'):
        self.choisir(f, noms)
        self.agir(f, 'Couper' if couper else 'Copier', par)
        att = '%s \xe0 %s' % (pl(len(noms), '\xe9l\xe9ment'), 'd\xe9placer' if couper else 'copier')
        self.egal('%s de %s' % ('Couper' if couper else 'Copier', ', '.join(noms)[:60]), self.message(f), att)
        self.presse = (f.dossier, list(noms), couper)

    def coller(self, f, mode=None, par='souris', texte='', max_images=1500, par_rep=None):
        """Coller dans le dossier montré ; `mode` : la réponse à « existe déjà »."""
        src, noms, couper = self.presse
        plan = Plan(self.disque, src, noms, f.dossier, couper)
        t = '%s %s dans /%s%s' % ('déplacer' if couper else 'copier', '+'.join(noms)[:40], '/'.join(f.dossier), ' (%s)' % texte if texte else '')
        self.agir(f, 'Coller', par)
        e = self.finir(f, max_images)
        if plan.refus:
            self.egal(t + ' : refusé', e[1], plan.refus)
            self.verifier(t + ' (refusé, rien n\'a changé)')
            return e
        q = plan.question()
        if q:
            self.exiger(t + ' : une question avant de commencer « %s »' % q, e[0] == 'question' and e[1].startswith(q), e)
            self.ok(t + ' : réponses Remplacer, Passer, Annuler', [r[0] for r in e[2]] == ['Remplacer', 'Passer', 'Annuler'], e[2])
            self.repondre(f, mode or 'Annuler', par_rep or ('clavier' if par == 'clavier' else 'souris'))
            e = self.finir(f, max_images)
            if (mode or 'Annuler') == 'Annuler':
                self.egal(t + ' : annulé', e[1], 'annul\xe9')
                self.verifier(t + ' (annulé)')
                return e
        else:
            self.exiger(t + ' : aucune question', e[0] != 'question', e)
        att = plan.appliquer(mode)
        if isinstance(att, str):
            self.egal(t + ' : message', e[1], att)
        else:
            self.ok(t + ' : message « %s »' % e[1], att.search(e[1]), e)
        if couper:
            self.presse = (src, noms, couper)
        self.verifier(t)
        return e

    def supprimer(self, f, noms, reponse='Supprimer', par='souris', par_rep=None, protege=(), max_images=3000):
        self.choisir(f, noms)
        d = noeud(self.disque, f.dossier)
        t = 'supprimer %s dans /%s' % ('+'.join(noms)[:40], '/'.join(f.dossier))
        self.agir(f, 'Suppr.', par)
        self.b.images(4)
        for p in protege:
            e = self.finir(f, 120)
            attendu = {'IRCHYS.IMX': 'IRCHYS.IMX est le noyau d\'Irchystem. Continuer ?', 'BIN': '/BIN contient les commandes du Terminal. Continuer ?'}[p]
            self.exiger(t + ' : d\'abord « %s »' % attendu[:40], e[0] == 'question' and attendu.startswith(e[1]) and len(e[1]) >= 40, e)
            self.repondre(f, 'Continuer', par_rep or ('clavier' if par == 'clavier' else 'souris'))
            self.b.images(6)
        e = self.finir(f, 200)
        q = question_suppr(d, noms)
        self.exiger(t + ' : question « %s »' % q, e[0] == 'question' and e[1] == q[:(f.l - 10) // 8].strip(), e)
        self.ok(t + ' : réponses Supprimer, Annuler', [r[0] for r in e[2]] == ['Supprimer', 'Annuler'], e[2])
        self.verifier(t + ' (question posée, rien d\'effacé)')
        self.repondre(f, reponse, par_rep or ('clavier' if par == 'clavier' else 'souris'))
        e = self.finir(f, max_images)
        if reponse == 'Annuler':
            self.egal(t + ' : annulé', e[1], 'annul\xe9')
        else:
            att = message_suppr(d, noms)
            for n in (noms[1:] if FAUTE == 'suppr' else noms):
                del d[n]
            self.egal(t + ' : message', e[1], att)
        self.verifier(t)
        return e

    def champ(self, f, k):
        """Le texte du champ de saisie de la ligne k (sans le curseur)."""
        z = self.zone(f)
        y = 22 + 18 * k
        t = lire_texte(z, 28, (y + 1, y + 2, y), 13)
        return t.rstrip().rstrip('?_|').rstrip()

    @staticmethod
    def refus(nom):
        """§9 : le message d'un nom refusé : la règle 8.3, sauf si un caractère interdit (l'état l'a déjà dit) ou rien n'est écrit."""
        return 'nom invalide' if not nom or re.search(r'[^!-~]|["*+,/:;<=>?\[\\\]|]', nom) else 'nom invalide : 8 lettres, puis .ABC (3 au plus)'

    def renommer(self, f, ancien, nouveau, par='souris', attendu=None):
        """attendu : None = réussi ; 'nom invalide' / 'NOM : existe déjà' = refusé, le champ reste ouvert."""
        self.choisir(f, [ancien])
        k = self.trouver(f, ancien).k
        self.agir(f, 'Renommer', par)
        t = 'renommer %s en « %s »' % (ancien, nouveau)
        self.egal(t + ' : le champ contient l\'ancien nom', self.champ(f, k), ancien)
        self.touche(K_SUPPR)
        self.taper(nouveau)
        self.touche(K_ENTREE)
        self.b.images(16)
        d = noeud(self.disque, f.dossier)
        cible = nouveau.upper()
        if attendu is None:
            d[cible] = d.pop(ancien)
            self.b.images(10)
            self.ok(t + ' : la ligne montre le nouveau nom', any(l.nom == cible for l in self.lignes(f)) or len(d) > f.nlignes, self.lignes(f))
        else:
            self.egal(t + ' : refusé', self.message(f), self.refus(nouveau) if attendu == 'nom invalide' else attendu)
            self.ok(t + ' : le champ reste ouvert', self.champ(f, k) == cible[:12], 'champ lu %r' % self.champ(f, k))
            self.touche(K_ECHAP)
            self.b.images(8)
            self.ok(t + ' : Échap rend la ligne', any(l.nom == ancien for l in self.lignes(f)), self.lignes(f))
        self.dernier_clic = None
        self.verifier(t)

    def nouveau_dossier(self, f, nom, par='souris', attendu=None):
        t = 'nouveau dossier « %s »' % nom
        self.agir(f, '+Doss.', par)
        self.b.images(4)
        self.touche(K_SUPPR)
        self.taper(nom)
        self.touche(K_ENTREE)
        self.b.images(20)
        d = noeud(self.disque, f.dossier)
        if attendu is None:
            d[nom.upper()] = {}
            self.ok(t + ' : la ligne est là', any(l.nom == nom.upper() and l.taille == 'dossier' for l in self.lignes(f)) or len(d) > f.nlignes, self.lignes(f))
        else:
            self.egal(t + ' : refusé', self.message(f), self.refus(nom) if attendu == 'nom invalide' else attendu)
            self.touche(K_ECHAP)
            self.b.images(8)
        self.verifier(t)

    def glisser(self, f, nom, vers_nom=None, vers=None, ctrl=False, echap=False, attendu_etat=None):
        """Glisse la ligne `nom` (et le choix) sur la ligne `vers_nom`, ou au point `vers` de la zone."""
        l = self.trouver(f, nom)
        x0, y0 = self.point(f, 200, 22 + 18 * l.k + 9)
        if vers_nom is not None:
            l2 = next((x for x in self.lignes(f) if x.nom == vers_nom), None)
            if l2 is None:
                raise Abandon('pas de ligne « %s » visible' % vers_nom)
            x1, y1 = self.point(f, 120, 22 + 18 * l2.k + 9)
        else:
            x1, y1 = self.point(f, *vers)
        self.vers(x0, y0)
        self.b.images(28)
        self.b.bouton(1)
        self.b.bouger(x1 - x0, y1 - y0, 1)
        self.p = (x1, y1)
        self.b.images(4)
        if ctrl:
            self.b.cpu.touche(CTRL, True)
            self.b.images(2)
            self.b.bouger(1, 0, 1)
            self.p = (x1 + 1, y1)
            self.b.images(4)
        if attendu_etat:
            self.egal('glisser %s : l\'état dit' % nom, self.statut(f), attendu_etat)
        if echap:
            self.touche(K_ECHAP)
        self.b.bouton(0)
        self.b.images(4)
        if ctrl:
            self.b.cpu.touche(CTRL, False)
        self.b.images(2)
        self.dernier_clic = None
        self.garer()

    def apres_glisser(self, f, noms, dst, ctrl=False, mode=None):
        """Attend et vérifie ce qu'un glissement de `noms` vers `dst` doit faire."""
        plan = Plan(self.disque, f.dossier, noms, tuple(dst), not ctrl)
        t = 'glisser %s vers /%s%s' % ('+'.join(noms), '/'.join(dst), ' avec Ctrl' if ctrl else '')
        e = self.finir(f)
        if plan.refus:
            self.egal(t + ' : refusé', e[1], plan.refus)
        else:
            if plan.question():
                self.exiger(t + ' : question « existe déjà »', e[0] == 'question' and e[1].startswith(plan.question()), e)
                self.repondre(f, mode or 'Annuler')
                e = self.finir(f)
            if plan.question() and (mode or 'Annuler') == 'Annuler':
                self.egal(t + ' : annulé', e[1], 'annul\xe9')
            else:
                att = plan.appliquer(mode)
                if isinstance(att, str):
                    self.egal(t + ' : message', e[1], att)
                else:
                    self.ok(t + ' : message « %s »' % e[1], att.search(e[1]), e)
        self.verifier(t)

    def liste(self, f, texte):
        """La page montrée = le modèle : ordre, noms, tailles."""
        d = noeud(self.disque, f.dossier)
        att = [(n, 'dossier' if isinstance(d[n], dict) else mil(len(d[n]))) for n in tri(d)]
        vus = [(l.nom, l.taille) for l in self.lignes(f)]
        n = f.nlignes
        debut = next((i for i, a in enumerate(att) if vus and a[0] == vus[0][0]), 0)
        return self.ok('%s : la liste montrée = le modèle (%d entrées)' % (texte, len(att)), vus == att[debut:debut + n],
                       'attendu %s ; lu %s' % (att[debut:debut + n], vus))


def arbre_simple():
    return {'SAUVE': {'UN.TXT': b'un\n', 'DEUX.TXT': b'deux deux\n'}, 'VIDE': {},
            'A.TXT': b'abc\n', 'B.C': octets(513, 2), 'CUBE.IRX': octets(1724, 3), 'Z0.BIN': b'', 'Z1.BIN': b'x',
            'Z511.BIN': octets(511, 4), 'Z512.BIN': octets(512, 5), 'Z513.BIN': octets(513, 6)}


def ouvrir_t(e, contenu_t, **kw):
    f = e.demarrer(fichiers_t=contenu_t, **kw)
    e.aller(f, ('T',))
    return f


# ======================================================================================================
#  Les scénarios
# ======================================================================================================
def G01_affichage():
    """§1 : chemin, ordre, tailles sur 32 bits avec milliers, icônes par genre, état, place libre, fenêtre 440 x 380."""
    e = Essai('G01_affichage')
    t = arbre_simple()
    t.update({'GRAND.BIN': gros(2 * 1024 * 1024, 7), 'N.OBJ': b'o\n', 'M.V3D': b'v', 'I.IMA': b'i', 'F.IMV': b'f', 'H.H': b'h', 'S.S': b's',
              'T.SH': b'sh', 'W.ASM': b'a', '1CHIFFRE.TXT': b'1', '_SOUL.TXT': b'2'})
    f = ouvrir_t(e, t)
    e.egal('chemin', e.chemin(f), '/T')
    e.liste(f, 'dossier T, haut')
    e.egal('état : nombre d\'éléments à gauche', re.split(r'\s{2,}', e.statut(f))[0], '%d \xe9l\xe9ments' % len(t))
    e.b.images(120)
    st = e.statut(f)
    m = re.search(r'([\d ]+) (Mo|Ko) libres$', st)
    libre = SD.libre_mdir(e.b.instantane())
    att = libre // (1 << 20) if libre >= 10 << 20 else libre // 1024
    e.ok('état : place libre à droite (mdir : %d octets)' % libre, m and abs(int(m.group(1).replace(' ', '')) - att) <= 1, st)
    img = e.zone(f)
    ecr = e.b.ecran565()
    e.ok('fenêtre 440 x 380 : bord noir autour de la zone', (ecr[f.zy - 1, f.zx:f.zx + 440] == NOIR).all()
         and (ecr[f.zy + 380, f.zx:f.zx + 440] == NOIR).all() and (ecr[f.zy:f.zy + 380, f.zx + 440] == NOIR).all(), 'taille')
    manquants = [b for b in BOUTONS if not chercher(img, b, 0, 328, 440, 354, (NOIR, E.SOMBRE))]
    e.ok('les 7 boutons sont écrits', not manquants, manquants)
    icones = {}
    for dz in (127, -3, -3, -3, -3):
        e.molette(f, dz)
        e.liste(f, 'après la molette %d' % dz)
        for l in e.lignes(f):
            if not l.choisie:
                icones[l.nom] = l.icone.tobytes()

    def genre(n):
        if isinstance(t[n], dict):
            return 'dossier'
        return {'IRX': 'prog', 'IMX': 'prog', 'TXT': 'texte', 'C': 'texte', 'H': 'texte', 'S': 'texte', 'SH': 'texte', 'ASM': 'texte', 'IMA': 'image',
                'IMV': 'image', 'OBJ': '3d', 'V3D': '3d'}.get(n.partition('.')[2], 'autre')
    par = {}
    for n, ic in icones.items():
        par.setdefault(genre(n), set()).add(ic)
    e.ok('icônes : tous les genres vus', len(par) == 6, sorted(par))
    e.ok('icônes : une seule par genre', all(len(v) == 1 for v in par.values()), {k: len(v) for k, v in par.items()})
    e.ok('icônes : six dessins différents', len({next(iter(v)) for v in par.values()}) == len(par), 'deux genres ont la même icône')
    e.molette(f, 127)
    e.aller(f, ('T', 'VIDE'))
    e.egal('dossier vide', re.split(r'\s{2,}', e.statut(f))[0], 'dossier vide')
    e.liste(f, 'VIDE')
    e.nouveau_dossier(f, 'SEUL', par='clavier')
    e.remonter(f)
    e.entrer(f, 'VIDE')
    e.egal('un élément', re.split(r'\s{2,}', e.statut(f))[0], '1 \xe9l\xe9ment')


def G02_selection():
    """§2 : clic, Ctrl+clic, Maj+clic, clic dans le vide, flèches, Page, Début, Fin, Maj+flèches, Ctrl+A ; comptes de l'état."""
    e = Essai('G02_selection')
    t = arbre_simple()
    t.update({'R%02d.TXT' % i: octets(i * 100, i) for i in range(30)})
    f = ouvrir_t(e, t)
    d = noeud(e.disque, ('T',))
    ordre = tri(d)

    def etat(noms, texte):
        o = sum(len(d[n]) for n in noms if not isinstance(d[n], dict))
        att = '%d choisi%s, %s octets' % (len(noms), 's' if len(noms) > 1 else '', mil(o))
        e.egal(texte + ' : état', re.split(r'\s{2,}', e.statut(f))[0], att)

    def deux(noms, texte):
        page = [l.nom for l in e.lignes(f)]
        e.ok(texte + ' : lignes surlignées', e.choisis(f) == [n for n in page if n in noms], 'choisies %s, attendues %s' % (e.choisis(f), sorted(noms)))
        etat(noms, texte)
    e.clic_ligne(f, 'A.TXT')
    deux(['A.TXT'], 'clic')
    e.clic_ligne(f, 'B.C', mods=(CTRL,))
    deux(['A.TXT', 'B.C'], 'Ctrl+clic ajoute')
    e.clic_ligne(f, 'A.TXT', mods=(CTRL,))
    deux(['B.C'], 'Ctrl+clic retire')
    e.clic_ligne(f, 'SAUVE')
    e.clic_ligne(f, 'CUBE.IRX', mods=(MAJ,))
    deux(ordre[ordre.index('SAUVE'):ordre.index('CUBE.IRX') + 1], 'Maj+clic depuis l\'ancre')
    e.clic_ligne(f, 'SAUVE', mods=(MAJ,))
    deux(['SAUVE'], 'Maj+clic sur l\'ancre')
    e.clic_ligne(f, 'B.C')
    e.touche(K_BAS)
    deux([ordre[ordre.index('B.C') + 1]], 'flèche bas')
    e.touche(K_HAUT)
    deux(['B.C'], 'flèche haut')
    e.touche(K_BAS, (MAJ,))
    e.touche(K_BAS, (MAJ,))
    deux(ordre[ordre.index('B.C'):ordre.index('B.C') + 3], 'Maj+flèches étend')
    e.touche(K_HAUT, (MAJ,))
    deux(ordre[ordre.index('B.C'):ordre.index('B.C') + 2], 'Maj+flèche haut réduit')
    e.touche(K_FIN)
    deux([ordre[-1]], 'Fin')
    e.egal('Fin : la dernière ligne est montrée', e.lignes(f)[-1].nom, ordre[-1])
    e.touche(K_DEBUT)
    deux([ordre[0]], 'Début')
    e.touche(K_HAUT)
    deux([ordre[0]], 'flèche haut au début')
    e.touche(K_PGBAS)
    ch = e.choisis(f)
    e.ok('Page bas avance d\'une page', len(ch) == 1 and 15 <= ordre.index(ch[0]) <= 17, ch)
    e.touche(K_PGHAUT)
    deux([ordre[0]], 'Page haut')
    e.touche(K_FIN, (MAJ,))
    etat(ordre, 'Maj+Fin')
    e.touche(K_DEBUT)
    e.ctrl('a')
    etat(ordre, 'Ctrl+A')
    e.ok('Ctrl+A : toutes les lignes montrées surlignées', len(e.choisis(f)) == len(e.lignes(f)), e.choisis(f))
    e.clic_ligne(f, 'SAUVE')
    e.touche(K_ENTREE)
    f.dossier += ('SAUVE',)
    e.b.images(10)
    e.clic_ligne(f, 'UN.TXT')
    e.clic_zone(f, 200, 22 + 18 * 10)
    e.garer()
    e.ok('clic dans le vide : rien de choisi', e.choisis(f) == [], e.choisis(f))
    e.egal('clic dans le vide : état', re.split(r'\s{2,}', e.statut(f))[0], '2 \xe9l\xe9ments')
    e.verifier('après toutes les sélections')


def G03_navigation():
    """§2 : double clic, Entrée, « Ouvrir », Retour arrière et « ^ » (le dossier quitté choisi), molette, ascenseur, F5."""
    e = Essai('G03_navigation')
    t = {'D%02d' % i: {} for i in range(25)}
    t['D20'] = {'X': {'Y.TXT': b'y'}}
    t.update({'F%02d.TXT' % i: b'f' * i for i in range(20)})
    f = ouvrir_t(e, t)
    e.double(f, 'D03')
    e.b.images(8)
    e.egal('double clic ouvre le dossier', e.chemin(f), '/T/D03')
    e.touche(K_RETOUR)
    e.b.images(10)
    e.egal('Retour arrière : parent', e.chemin(f), '/T')
    e.egal('Retour arrière : le dossier quitté est choisi', e.choisis(f), ['D03'])
    e.clic_ligne(f, 'D20')
    e.agir(f, 'Ouvrir')
    e.b.images(10)
    e.egal('bouton Ouvrir', e.chemin(f), '/T/D20')
    f.dossier = ('T', 'D20')
    e.entrer(f, 'X')
    e.egal('Entrée', e.chemin(f), '/T/D20/X')
    e.clic_zone(f, 11, 10)
    e.garer()
    e.b.images(10)
    e.egal('« ^ » remonte', e.chemin(f), '/T/D20')
    e.egal('« ^ » : le dossier quitté est choisi', e.choisis(f), ['X'])
    e.clic_zone(f, 11, 10)
    e.garer()
    e.b.images(10)
    f.dossier = ('T',)
    e.egal('« ^ » encore', e.chemin(f), '/T')
    e.egal('dossier quitté choisi et montré (au-delà de la première page)', e.choisis(f), ['D20'])
    e.clic_zone(f, 11, 10)
    e.garer()
    e.b.images(10)
    f.dossier = ()
    e.egal('remonte à la racine', e.chemin(f), '/')
    e.egal('racine : T choisi', e.choisis(f), ['T'])
    e.touche(K_RETOUR)
    e.b.images(10)
    e.egal('Retour arrière à la racine : rien', e.chemin(f), '/')
    e.aller(f, ('T',))
    e.molette(f, 127)
    noms = tri(noeud(e.disque, ('T',)))
    e.egal('molette en haut', [l.nom for l in e.lignes(f)][:1], noms[:1])
    e.molette(f, -1)
    e.egal('un cran = 3 lignes', [l.nom for l in e.lignes(f)][:1], noms[3:4])
    e.molette(f, 1)
    e.egal('un cran vers le haut', [l.nom for l in e.lignes(f)][:1], noms[:1])
    e.clic_zone(f, 434, 320)
    e.garer()
    e.egal('clic au bas de la piste : une page', [l.nom for l in e.lignes(f)][:1], noms[17:18])
    e.clic_zone(f, 434, 24)
    e.garer()
    e.egal('clic en haut de la piste : une page en arrière', [l.nom for l in e.lignes(f)][:1], noms[:1])
    e.verifier('après la navigation')


def G05_copier():
    """§3 et §4 : Copier/Coller à la souris et au clavier ; 0, 1, 511, 512, 513 octets ; un dossier et tout son contenu ; NOM~1, NOM~2."""
    e = Essai('G05_copier')
    t = arbre_simple()
    t.update({'DEST': {}, 'DEST2': {}, 'LONGNOM8.TXT': b'long'})
    t['SAUVE']['SOUS'] = {'TRES': {'C.BIN': octets(9000, 9)}, 'VIDE': {}}
    f = ouvrir_t(e, t)
    e.retenir(f, ['Z0.BIN', 'Z1.BIN', 'Z511.BIN', 'Z512.BIN', 'Z513.BIN', 'SAUVE'], par='souris')
    e.verifier('Copier seul ne change rien')
    e.aller(f, ('T', 'DEST'))
    e.coller(f, par='souris')
    e.liste(f, 'DEST après la copie')
    e.aller(f, ('T',))
    e.retenir(f, ['A.TXT', 'VIDE'], par='clavier')
    e.aller(f, ('T', 'DEST2'))
    e.coller(f, par='clavier')
    e.aller(f, ('T',))
    e.retenir(f, ['A.TXT'])
    e.coller(f, texte='même dossier : A~1')
    e.retenir(f, ['A.TXT'], par='clavier')
    e.coller(f, par='clavier', texte='encore : A~2')
    e.coller(f, texte='le même choix retenu, encore : A~3')
    e.retenir(f, ['SAUVE', 'LONGNOM8.TXT', 'Z0.BIN'])
    e.coller(f, texte='base coupée, dossier copié à côté de lui-même')
    e.liste(f, 'T à la fin')


def G06_deplacer():
    """§3 : Couper/Coller (renommer : rien n'est recopié), dossiers, « déjà dans ce dossier », le choix retenu oublié après."""
    e = Essai('G06_deplacer')
    t = arbre_simple()
    t.update({'DEST': {}, 'MOYEN.BIN': gros(600000, 3)})
    f = ouvrir_t(e, t)
    e.retenir(f, ['SAUVE', 'A.TXT', 'MOYEN.BIN', 'Z0.BIN'], couper=True, par='souris')
    e.coller(f, texte='dans le même dossier : refusé')
    e.aller(f, ('T', 'DEST'))
    n0 = e.b.ecrits()
    e.coller(f, par='souris')
    n = e.b.ecrits() - n0
    e.ok('déplacer 600 Ko sans recopier (%d secteurs écrits)' % n, n < 60, n)
    e.aller(f, ('T',))
    e.liste(f, 'T après le déplacement')
    e.retenir(f, ['B.C'], couper=True, par='clavier')
    e.aller(f, ('T', 'DEST'))
    e.coller(f, par='clavier')
    e.agir(f, 'Coller', 'clavier')
    e.b.images(40)
    e.verifier('second Coller après un Couper : rien de plus n\'est perdu ni créé')


def G07_renommer():
    """§3 : F2 et « Renommer » ; Entrée, Échap, clic ailleurs ; noms invalides ; existe déjà ; casse ; Retour arrière et Suppr dans le champ."""
    e = Essai('G07_renommer')
    t = {'A.TXT': b'abc', 'B.TXT': b'bbbb', 'DOS': {'X.TXT': b'x'}, 'E.TXT': b'e'}
    f = ouvrir_t(e, t)
    e.renommer(f, 'A.TXT', 'neuf.c', par='souris')
    e.renommer(f, 'NEUF.C', 'A.TXT', par='clavier')
    e.renommer(f, 'DOS', 'DOSSIER', par='clavier')
    for mauvais in ('ABCDEFGHI', 'A.TEXT', 'A.B.C', '.TXT', 'A+B', 'A*B'):
        e.renommer(f, 'E.TXT', mauvais, par='clavier', attendu='nom invalide')
    e.renommer(f, 'E.TXT', 'B.TXT', attendu='B.TXT : existe d\xe9j\xe0')
    e.renommer(f, 'E.TXT', 'b.txt', attendu='B.TXT : existe d\xe9j\xe0')
    e.renommer(f, 'E.TXT', 'DOSSIER', attendu='DOSSIER : existe d\xe9j\xe0')
    e.choisir(f, ['B.TXT'])
    e.touche(K_F2)
    e.touche(K_SUPPR)
    e.taper('b.txt')
    e.touche(K_ENTREE)
    e.b.images(20)
    e.touche(K_ECHAP)
    e.verifier('renommer B.TXT en « b.txt » (le même nom) : le fichier reste')
    e.choisir(f, ['A.TXT'])
    k = e.trouver(f, 'A.TXT').k
    e.touche(K_F2)
    e.touche(K_RETOUR)
    e.touche(K_RETOUR)
    e.egal('Retour arrière efface un caractère', e.champ(f, k), 'A.T')
    e.touche(K_ECHAP)
    e.b.images(10)
    e.verifier('Échap annule le champ')
    e.touche(K_F2)
    e.touche(K_SUPPR)
    e.taper('PASBON')
    e.clic_zone(f, 300, 250)
    e.garer()
    e.b.images(10)
    e.ok('clic ailleurs : champ abandonné', any(l.nom == 'A.TXT' for l in e.lignes(f)), e.lignes(f))
    e.verifier('clic ailleurs : rien n\'est renommé')
    e.choisir(f, ['A.TXT'])
    e.touche(K_F2)
    e.touche(K_SUPPR)
    e.touche(K_ENTREE)
    e.b.images(10)
    e.egal('nom vide refusé', e.message(f), 'nom invalide')
    e.touche(K_ECHAP)
    e.verifier('nom vide : rien')
    e.choisir(f, ['A.TXT', 'B.TXT'])
    e.agir(f, 'Renommer', 'clavier')
    e.taper('zz')
    e.touche(K_ENTREE)
    e.b.images(10)
    e.agir(f, 'Renommer', 'souris')
    e.taper('yy')
    e.touche(K_ENTREE)
    e.b.images(10)
    e.verifier('F2 et « Renommer » avec deux lignes choisies : rien')
    e.liste(f, 'à la fin')
    # l'espace : le contrat ne dit pas si le champ l'ignore ou si le nom est refusé
    e.choisir(f, ['E.TXT'])
    e.touche(K_F2)
    e.touche(K_SUPPR)
    e.taper('a b')
    e.touche(K_ENTREE)
    e.b.images(20)
    vrai = e.relire()[0]
    d = noeud(vrai, ('T',))
    e.ok('« a b » : refusé, ou renommé en AB ; le fichier est entier', d.get('E.TXT') == b'e' or d.get('AB') == b'e', sorted(d))
    e.note('« a b » tapé : %s' % ('refusé' if 'E.TXT' in d else 'l\'espace est ignoré, le fichier s\'appelle AB'))
    e.disque = vrai


def G07b_curseur():
    """§9 : ← → Début Fin bougent le curseur ; Retour arrière et Suppr agissent à sa place ; on insère au milieu ; Suppr au bout efface tout."""
    e = Essai('G07b_curseur')
    f = ouvrir_t(e, {'ESSAI1.TXT': b'abc', 'Z.TXT': b'z'})

    def geste(t, ancien, touches, nouveau):
        e.choisir(f, [ancien])
        e.touche(K_F2)
        for x in touches:
            e.taper(x) if isinstance(x, str) else e.touche(x)
        e.touche(K_FIN)
        e.b.images(4)
        e.egal(t + ' : le champ', e.champ(f, e_k(nouveau, ancien)), nouveau)
        e.touche(K_ENTREE)
        e.b.images(20)
        d = noeud(e.disque, f.dossier)
        d[nouveau] = d.pop(ancien)
        e.dernier_clic = None
        e.verifier(t)

    def e_k(nouveau, ancien):
        return sorted(noeud(e.disque, f.dossier)).index(ancien)
    G, D = K_GAUCHE, K_DROITE
    geste('4 fois ←, Retour arrière', 'ESSAI1.TXT', [G] * 4 + [K_RETOUR], 'ESSAI.TXT')
    geste('Début, une lettre', 'ESSAI.TXT', [K_DEBUT, 'm'], 'MESSAI.TXT')
    geste('Début, Suppr', 'MESSAI.TXT', [K_DEBUT, K_SUPPR], 'ESSAI.TXT')
    geste('Début, 2 fois →, insérer', 'ESSAI.TXT', [K_DEBUT, D, D, 'abc'], 'ESABCSAI.TXT')
    geste('20 fois ← : le curseur reste au début ; Retour arrière n\'y fait rien', 'ESABCSAI.TXT', [G] * 20 + [K_RETOUR, K_SUPPR, K_SUPPR], 'ABCSAI.TXT')
    geste('20 fois → : il reste à la fin', 'ABCSAI.TXT', [K_DEBUT] + [D] * 20 + [K_RETOUR], 'ABCSAI.TX')
    geste('Suppr à la fin : tout', 'ABCSAI.TX', [K_SUPPR, 'neuf'], 'NEUF')
    geste('au milieu, champ plein : rien de plus', 'NEUF', ['1234.abc', K_DEBUT, 'x'], 'NEUF1234.ABC')
    e.nouveau_dossier(f, 'ESSAI_TEST', attendu='nom invalide')
    e.nouveau_dossier(f, 'ESSAI_T')


def G08_nouveau():
    """§3 : F7 et « +Doss. » ; nom invalide, existe déjà, Échap."""
    e = Essai('G08_nouveau')
    f = ouvrir_t(e, {'A.TXT': b'a', 'DEJA': {'G.TXT': b'g'}})
    e.nouveau_dossier(f, 'UN', par='souris')
    e.nouveau_dossier(f, 'deux.x', par='clavier')
    e.nouveau_dossier(f, 'DEJA', attendu='DEJA : existe d\xe9j\xe0')
    e.nouveau_dossier(f, 'A.TXT', par='clavier', attendu='A.TXT : existe d\xe9j\xe0')
    e.nouveau_dossier(f, 'TROPLONGNOM', attendu='nom invalide')
    e.nouveau_dossier(f, 'A..B', par='clavier', attendu='nom invalide')
    e.agir(f, '+Doss.')
    e.taper('non')
    e.touche(K_ECHAP)
    e.b.images(10)
    e.verifier('Échap : pas de dossier')
    e.entrer(f, 'UN')
    e.nouveau_dossier(f, 'UN', par='clavier')
    e.liste(f, 'dans UN')


def G09_supprimer():
    """§3 : Suppr demande toujours ; les textes ; s, a, Entrée, Échap, clics ; dossier plein."""
    e = Essai('G09_supprimer')
    plein = {'F1.TXT': b'1', 'F2.TXT': b'22', 'S': {'F3.BIN': gros(20000, 2), 'SS': {}}}
    t = {'A.TXT': b'a', 'B.TXT': b'b', 'C.TXT': b'c', 'PLEIN': plein, 'VIDE': {}, 'UNSEUL': {'Q.TXT': b'q'}, 'P2': {'R.TXT': b'r'}, 'K.TXT': b'k'}
    f = ouvrir_t(e, t)
    e.supprimer(f, ['A.TXT'], 'Annuler', par='souris')
    e.supprimer(f, ['A.TXT'], 'Annuler', par='clavier')
    e.supprimer(f, ['A.TXT'], 'Annuler', par='clavier', par_rep='entree')
    e.supprimer(f, ['A.TXT'], 'Annuler', par='clavier', par_rep='echap')
    e.supprimer(f, ['A.TXT'], par='souris')
    e.supprimer(f, ['B.TXT'], par='clavier')
    e.supprimer(f, ['VIDE'], par='souris')
    e.supprimer(f, ['UNSEUL'], par='clavier')
    e.supprimer(f, ['PLEIN'], 'Annuler')
    e.supprimer(f, ['PLEIN'], par='souris')
    e.supprimer(f, ['P2', 'C.TXT', 'K.TXT'], par='clavier')
    e.liste(f, 'vide à la fin')
    e.agir(f, 'Suppr.', 'clavier')
    e.b.images(10)
    e.ok('Suppr sans choix : pas de question', e.etat(f)[0] == 'normal', e.etat(f))
    e.verifier('Suppr sans choix : rien')


def G10_remplacer():
    """§3 : « existe déjà » : Remplacer, Passer, Annuler ; copie et déplacement ; dossier du même nom complété, jamais effacé."""
    e = Essai('G10_remplacer')
    src = {'A.TXT': b'neuf A', 'B.TXT': b'neuf B', 'C.TXT': b'neuf C', 'D': {'X.TXT': b'neuf X', 'Y.TXT': b'neuf Y'}}
    dst = {'A.TXT': b'vieux A', 'B.TXT': b'vieux B', 'RESTE.TXT': b'reste', 'D': {'X.TXT': b'vieux X', 'Z.TXT': b'vieux Z'}}
    f = ouvrir_t(e, {'SRC': src, 'DST': dst, 'DST2': copie_arbre(dst), 'DST3': copie_arbre(dst)})
    e.aller(f, ('T', 'SRC'))
    e.retenir(f, ['D', 'A.TXT', 'B.TXT', 'C.TXT'])
    e.aller(f, ('T', 'DST'))
    e.coller(f, 'Annuler')
    e.coller(f, 'Annuler', par='clavier')
    e.coller(f, 'Annuler', par_rep='echap', par='clavier')
    e.coller(f, 'Annuler', par_rep='entree')
    e.coller(f, 'Passer')
    e.coller(f, 'Remplacer')
    e.aller(f, ('T', 'DST2'))
    e.coller(f, 'Passer', par='clavier')
    e.coller(f, 'Remplacer', par='clavier')
    e.aller(f, ('T', 'SRC'))
    e.retenir(f, ['D', 'A.TXT', 'C.TXT'], couper=True)
    e.aller(f, ('T', 'DST3'))
    e.coller(f, 'Annuler')
    e.coller(f, 'Passer')
    e.aller(f, ('T', 'SRC'))
    e.retenir(f, tri(noeud(e.disque, ('T', 'SRC'))), couper=True, par='clavier')
    e.aller(f, ('T', 'DST3'))
    e.coller(f, 'Remplacer', par='clavier')
    e.ok('aucun fichier temporaire ~Rn.TMP ne reste', not [p for p in a_plat(e.relire()[0]) if p[-1].endswith('.TMP')], 'reste')


def G11_glisser():
    """§3 : glisser sur un dossier ou sur « ^ » déplace ; Ctrl au lâcher copie ; 4 px ; Échap ; cible sans dossier."""
    e = Essai('G11_glisser')
    t = {'D1': {}, 'D2': {'A.TXT': b'vieux'}, 'A.TXT': b'a', 'B.TXT': b'bb', 'C.TXT': b'cc', 'E.TXT': b'e'}
    f = ouvrir_t(e, t)
    e.glisser(f, 'B.TXT', vers_nom='D1', attendu_etat='D\xe9placer 1 \xe9l\xe9ment dans D1')
    e.apres_glisser(f, ['B.TXT'], ('T', 'D1'))
    e.glisser(f, 'C.TXT', vers_nom='D1', ctrl=True, attendu_etat='Copier 1 \xe9l\xe9ment dans D1')
    e.apres_glisser(f, ['C.TXT'], ('T', 'D1'), ctrl=True)
    e.choisir(f, ['C.TXT', 'E.TXT'])
    e.glisser(f, 'E.TXT', vers_nom='D1', attendu_etat='D\xe9placer 2 \xe9l\xe9ments dans D1')
    e.apres_glisser(f, ['C.TXT', 'E.TXT'], ('T', 'D1'), mode='Passer')
    e.glisser(f, 'A.TXT', vers_nom='D2')
    e.apres_glisser(f, ['A.TXT'], ('T', 'D2'), mode='Annuler')
    e.glisser(f, 'A.TXT', vers=(11, 10), attendu_etat='D\xe9placer 1 \xe9l\xe9ment vers le dossier parent')
    e.apres_glisser(f, ['A.TXT'], ())
    e.aller(f, ())
    e.liste(f, 'A.TXT à la racine')
    e.glisser(f, 'A.TXT', vers_nom='T')
    e.apres_glisser(f, ['A.TXT'], ('T',))
    e.aller(f, ('T',))
    e.glisser(f, 'A.TXT', vers_nom='D1', echap=True)
    e.b.images(20)
    e.verifier('Échap pendant le glissement : rien')
    e.glisser(f, 'A.TXT', vers=(200, 300))
    e.b.images(20)
    e.verifier('lâcher dans le vide : rien')
    e.clic_ligne(f, 'A.TXT')
    l = e.trouver(f, 'A.TXT')
    e.vers(f.zx + 100, f.zy + 22 + 18 * l.k + 2)
    e.b.images(30)
    e.b.bouton(1)
    e.b.bouger(0, 3, 1)
    e.p = (e.p[0], e.p[1] + 3)
    e.b.bouton(0)
    e.garer()
    e.b.images(20)
    e.verifier('bouger de 3 px : pas de glissement')
    e.glisser(f, 'D1', vers_nom='D1')
    e.b.images(20)
    e.verifier('un dossier lâché sur lui-même : rien')
    e.choisir(f, ['D1', 'D2'])
    e.glisser(f, 'D1', vers_nom='D2')
    e.apres_glisser(f, ['D1', 'D2'], ('T', 'D2'))
    e.clic_ligne(f, 'D1')
    e.glisser(f, 'D1', vers_nom='D2', ctrl=True)
    e.apres_glisser(f, ['D1'], ('T', 'D2'), ctrl=True)
    e.glisser(f, 'A.TXT', vers_nom='A.TXT', ctrl=True)
    e.b.images(30)
    vrai = e.relire()[0]
    e.ok('Ctrl+lâcher un fichier sur sa propre ligne : A.TXT intact', noeud(vrai, ('T', 'A.TXT')) == noeud(e.disque, ('T', 'A.TXT')), resume(noeud(vrai, ('T', 'A.TXT'))))
    e.disque = vrai


def G12_refus():
    """§3 : un dossier dans lui-même ou un descendant, contient la source, plus de 8 niveaux, fichier/dossier du même nom : rien ne change."""
    e = Essai('G12_refus')
    t = {'P': {'Q': {'R': {'F.TXT': b'f'}, 'P': {'IN.TXT': b'in'}}, 'P': {'W.TXT': b'w'}},
         'MELE': {'N.TXT': b'fichier N', 'OK.TXT': b'ok'}, 'ARR': {'N.TXT': {}, 'SRC': b'un fichier'}, 'SRC': {'M.TXT': b'm'},
         'H1': {'H2': {'H3': {'H4': {'H5': {'H6': {'H.TXT': b'h'}}}}}}}
    f = ouvrir_t(e, t)
    e.retenir(f, ['P'])
    for dest in (('P',), ('P', 'Q'), ('P', 'Q', 'R')):
        e.aller(f, ('T',) + dest)
        e.coller(f)
    e.aller(f, ('T',))
    e.retenir(f, ['P'], couper=True)
    e.aller(f, ('T', 'P', 'Q'))
    e.coller(f, par='clavier')
    e.aller(f, ('T',))
    e.glisser(f, 'P', vers_nom='P')
    e.b.images(20)
    e.verifier('glisser P sur P : rien')
    e.aller(f, ('T', 'P'))
    e.retenir(f, ['P'])
    e.aller(f, ('T',))
    e.coller(f, 'Remplacer', texte='/T/P/P dans /T : /T/P contient la source')
    e.aller(f, ('T', 'P'))
    e.retenir(f, ['P'], couper=True)
    e.aller(f, ('T',))
    e.coller(f, 'Remplacer', texte='la même chose en déplaçant')
    e.aller(f, ('T', 'MELE'))
    e.retenir(f, ['OK.TXT', 'N.TXT'])
    e.aller(f, ('T', 'ARR'))
    e.coller(f, 'Remplacer')
    e.aller(f, ('T',))
    e.retenir(f, ['SRC'], couper=True)
    e.aller(f, ('T', 'ARR'))
    e.coller(f, 'Remplacer')
    e.aller(f, ('T',))
    e.retenir(f, ['H1'])
    e.aller(f, ('T', 'P', 'Q'))
    e.coller(f, texte='3 + 6 = 9 niveaux')
    e.aller(f, ('T',))
    e.liste(f, 'à la fin')


def G13_proteges():
    """§3 : /BIN et IRCHYS.IMX : une question de plus avant de supprimer, renommer, couper, glisser ; pas avant de copier."""
    e = Essai('G13_proteges')
    f = e.demarrer(extra={'BIN': {'WC.IRX': b'wc', 'PS.IRX': b'ps'}}, arbre={'D': {}})
    irch = 'IRCHYS.IMX est le noyau d\'Irchystem. Continuer ?'
    bin_ = '/BIN contient les commandes du Terminal. Continuer ?'

    def question(att, texte):
        x = e.finir(f, 200)
        e.exiger(texte + ' : « %s »' % att, x[0] == 'question' and att.startswith(x[1]) and len(x[1]) >= 40, x)
        e.ok(texte + ' : réponses Continuer, Annuler', [r[0] for r in x[2]] == ['Continuer', 'Annuler'], x[2])

    def annule(texte, par='souris'):
        e.repondre(f, 'Annuler', par)
        e.egal(texte + ' : annulé', e.finir(f, 200)[1], 'annul\xe9')
        e.verifier(texte + ' : rien n\'a changé')
    for nom, q in (('IRCHYS.IMX', irch), ('BIN', bin_)):
        for par, rep in (('souris', 'souris'), ('clavier', 'clavier'), ('clavier', 'echap'), ('clavier', 'entree')):
            e.choisir(f, [nom])
            e.agir(f, 'Suppr.', par)
            question(q, 'supprimer %s (%s)' % (nom, rep))
            annule('supprimer %s (%s)' % (nom, rep), rep)
        e.choisir(f, [nom])
        e.agir(f, 'Renommer')
        e.b.images(10)
        if e.etat(f)[0] != 'question':
            e.touche(K_SUPPR)
            e.taper('autre')
            e.touche(K_ENTREE)
        question(q, 'renommer %s' % nom)
        annule('renommer %s' % nom)
        e.touche(K_ECHAP)
        e.choisir(f, [nom])
        e.agir(f, 'Couper', 'clavier')
        e.b.images(10)
        if e.etat(f)[0] != 'question':
            e.note('la question sur %s vient au « Coller », pas au « Couper »' % nom)
            e.aller(f, ('D',))
            e.agir(f, 'Coller', 'clavier')
        question(q, 'couper-coller %s' % nom)
        annule('couper-coller %s' % nom)
        e.aller(f, ())
        e.glisser(f, nom, vers_nom='D')
        question(q, 'glisser %s' % nom)
        annule('glisser %s' % nom)
        e.liste(f, 'racine')
    e.choisir(f, ['BIN', 'IRCHYS.IMX'])
    e.agir(f, 'Suppr.')
    x = e.finir(f, 200)
    e.exiger('les deux choisis : une première question', x[0] == 'question' and x[1].startswith(('/BIN', 'IRCHYS')), x)
    autre = irch if x[1].startswith('/BIN') else bin_
    e.repondre(f, 'Continuer')
    question(autre, 'les deux : seconde question')
    annule('les deux : annulé à la seconde')
    e.retenir(f, ['BIN', 'IRCHYS.IMX'])
    e.aller(f, ('D',))
    e.coller(f, texte='copier /BIN et le noyau : pas de question')
    e.aller(f, ())
    e.supprimer(f, ['BIN'], protege=['BIN'])


def G14_huit_niveaux():
    """§3 : le parcours tient dans 8 niveaux : copier, déplacer et supprimer un arbre profond ; refus au 9e ; chemin long coupé."""
    e = Essai('G14_niveaux')
    prof = {'F8.TXT': b'huit'}
    for i in range(7, 0, -1):
        prof = {'NIVEAU%d' % i: prof, 'F%d.TXT' % i: octets(100 * i, i)}
    f = e.demarrer(arbre={'NIVEAU0': prof, 'DEST': {}, 'D2': {'E': {}}})
    e.retenir(f, ['NIVEAU0'])
    e.aller(f, ('DEST',))
    e.coller(f, texte='1 + 8 = 9 niveaux : refusé')
    e.aller(f, ('NIVEAU0',))
    e.retenir(f, ['NIVEAU1'])
    e.aller(f, ('DEST',))
    e.coller(f, texte='1 + 7 = 8 niveaux : accepté')
    e.aller(f, ('DEST',) + tuple('NIVEAU%d' % i for i in range(1, 8)))
    e.liste(f, 'le fond de la copie')
    e.aller(f, ())
    e.retenir(f, ['NIVEAU0'], couper=True)
    e.aller(f, ('D2', 'E'))
    e.coller(f, texte='déplacer à 10 niveaux : refusé')
    e.aller(f, ())
    e.supprimer(f, ['NIVEAU0'])
    e.supprimer(f, ['DEST'], par='clavier')


def G15_quatre_cents():
    """§1 : 400 entrées, puis 401 : « 400 premiers sur 401 » ; supprimer et copier sans perdre la 401e."""
    e = Essai('G15_400')
    gros400 = {'F%03d.TXT' % i: b'%d' % i for i in range(400)}
    plus = {'G%03d.TXT' % i: b'%d' % i for i in range(401)}
    f = e.demarrer(arbre={'QC': gros400, 'QCU': plus, 'DEST': {}})
    e.aller(f, ('QC',))
    e.egal('400 entrées : état', re.split(r'\s{2,}', e.statut(f))[0], '400 \xe9l\xe9ments')
    e.liste(f, '400, première page')
    e.touche(K_FIN)
    e.b.images(10)
    e.egal('Fin : la 400e', e.lignes(f)[-1].nom, 'F399.TXT')
    e.aller(f, ())
    e.entrer(f, 'QCU')
    e.ok('401 entrées : « 400 premiers sur 401 »', '400 premiers sur 401' in e.statut(f), e.statut(f))
    e.touche(K_FIN)
    e.b.images(10)
    e.ok('Fin : la 400e des montrées est une G', e.lignes(f)[-1].nom.startswith('G'), e.lignes(f)[-1:])
    e.verifier('après l\'affichage de 401 entrées')
    e.aller(f, ())
    e.retenir(f, ['QCU'])
    e.aller(f, ('DEST',))
    n0 = e.b.n_images
    e.coller(f, max_images=60000, texte='dossier de 401 fichiers')
    e.note('MESURE : 401 petits fichiers copiés en %.0f s d\'IM-1' % ((e.b.n_images - n0) / 60))
    e.aller(f, ())
    n0 = e.b.n_images
    e.supprimer(f, ['QCU'], max_images=60000)
    e.note('MESURE : 401 fichiers supprimés en %.0f s d\'IM-1' % ((e.b.n_images - n0) / 60))


def G16_deux_mo():
    """§4 et §6 : un fichier de 2 Mo copié, puis remplacé, octet pour octet ; la barre d'avancement."""
    e = Essai('G16_2mo')
    f = e.demarrer(arbre={'GROS.BIN': gros(2 * 1024 * 1024, 16), 'DEST': {}, 'DEST2': {'GROS.BIN': b'vieux'}})
    e.retenir(f, ['GROS.BIN'])
    e.aller(f, ('DEST',))
    n0 = e.b.n_images
    e.agir(f, 'Coller', 'clavier')
    e.b.images(20)
    x = e.etat(f)
    e.ok('pendant la copie : « Copie : GROS.BIN » et « Arrêter »', x[0] == 'travail' and x[1] == 'Copie : GROS.BIN', x)
    x = e.finir(f, 12000, pas=20)
    e.note('2 Mo copiés en %.1f s d\'IM-1' % ((e.b.n_images - n0) / 60))
    e.egal('message', x[1], '1 fichier copi\xe9')
    Plan(e.disque, (), ['GROS.BIN'], ('DEST',), False).appliquer()
    e.verifier('2 Mo copiés')
    e.aller(f, ())
    e.aller(f, ('DEST2',))
    e.coller(f, 'Remplacer', max_images=12000, texte='remplacer par 2 Mo')
    longs = [int(v) for v in re.findall(r'FICHIERS\.IRX a garde la main (\d+) ms', e.b.uart()) if int(v) >= 300]
    e.ok('le noyau ne dit pas que le programme a gardé la main 300 ms ou plus', not longs, longs)


def arbre_travail():
    return {'F1.BIN': gros(90000, 1), 'F2.BIN': gros(5, 2), 'F3.BIN': gros(150000, 3), 'F4.BIN': b'', 'F5.BIN': gros(40000, 5),
            'D': {'G1.BIN': gros(30000, 6), 'E': {'G2.BIN': gros(60000, 7)}, 'G3.BIN': gros(513, 8)}}


def surete_copie(e, avant, plan, texte, vrai=None, remplacer=False):
    """Après une copie interrompue : rien de l'ancien n'a changé (sauf une arrivée remplacée par la source ENTIÈRE) ; tout nouveau fichier est une copie
    entière d'une source. Rend le nombre de fichiers arrivés."""
    if vrai is None:
        vrai, code, txt = e.relire()
        e.ok(texte + ' : fsck.fat propre', code == 0, txt[-500:])
    a, v = a_plat(avant), a_plat(vrai)
    arrivee = {d: s for s, d, _ in plan.fichiers}
    dossiers = set()
    for d in arrivee:
        for i in range(1, len(d)):
            dossiers.add(d[:i])
    mal = []
    faits = 0
    for p, b in a.items():
        if p not in v:
            mal.append('PERDU %s (%s)' % ('/'.join(p), resume(b)))
        elif v[p] != b:
            if remplacer and p in arrivee and v[p] == a[arrivee[p]]:
                faits += 1
            else:
                mal.append('ABÎMÉ %s : %s au lieu de %s' % ('/'.join(p), resume(v[p]), resume(b)))
    for p, b in v.items():
        if p not in a:
            if p in arrivee and b == a[arrivee[p]]:
                faits += 1
            elif not (b is None and (p in dossiers or any(p == x[2] or p[:len(x[2])] == x[2] for x in plan.tops))):
                mal.append('EN TROP ou PARTIEL %s (%s)' % ('/'.join(p), resume(b)))
    e.ok(texte + ' : aucun fichier perdu, partiel ou de trop', not mal, mal[:6])
    e.disque = vrai
    return faits


def interrompre(e, f, moment, comment):
    """Attend `moment` images, puis Échap ou « Arrêter »."""
    e.b.images(moment)
    if comment == 'echap':
        e.b.cpu.touche(K_ECHAP, True)
        e.b.images(3)
        e.b.cpu.touche(K_ECHAP, False)
    elif e.etat(f)[0] == 'travail':
        e.clic(*e.point(f, f.l - 45, f.h - 15))
        e.garer()
    return e.finir(f, 600)


def arret_copie(nom, moments, comment):
    e = Essai(nom)
    t = {'SRC': arbre_travail()}
    for i in range(len(moments) + 1):
        t['X%d' % i] = {}
    f = e.demarrer(arbre=t)
    e.entrer(f, 'SRC')
    e.retenir(f, ['D', 'F1.BIN', 'F2.BIN', 'F3.BIN', 'F4.BIN', 'F5.BIN'])
    e.aller(f, ('X0',))
    n0 = e.b.n_images
    e.coller(f, par='clavier', max_images=4000)
    duree = e.b.n_images - n0
    e.note('copie entière : %d images' % duree)
    arretes = 0
    for i, q in enumerate(moments):
        e.aller(f, ('X%d' % (i + 1),))
        avant = copie_arbre(e.disque)
        plan = Plan(avant, ('SRC',), e.presse[1], f.dossier, False)
        e.agir(f, 'Coller', 'clavier')
        x = interrompre(e, f, int(duree * q), comment)
        t_ = '%s à %d %% de la copie' % (comment, q * 100)
        n = surete_copie(e, avant, plan, t_)
        if x[1].startswith('Arr\xeat\xe9'):
            arretes += 1
            m = re.match('Arr\xeat\xe9 : (\\d+) fichiers?', x[1])
            e.ok(t_ + ' : « %s » dit le bon compte (%d fichiers entiers sur la carte)' % (x[1], n),
                 (m and int(m.group(1)) == n) or (n == 0 and ('rien de fait' in x[1] or 'dossier' in x[1])), x[1])
        else:
            # la touche arrivée après la fin efface le message (« jusqu'au geste suivant ») : la copie doit alors être entière
            e.ok(t_ + ' : arrêté, ou déjà fini', n == len(plan.fichiers), '%s ; %d fichiers' % (x[1], n))
        e.touche(K_F5)
        e.b.images(30)
    e.ok('au moins la moitié des essais ont vraiment arrêté la copie (%d/%d)' % (arretes, len(moments)), arretes * 2 >= len(moments), arretes)


def G17a_echap_copie():
    """§4 : Échap à chaque moment d'une copie (début)."""
    arret_copie('G17a_echap', (0.0, 0.02, 0.05, 0.1, 0.18, 0.28), 'echap')


def G17b_echap_copie():
    """§4 : Échap à chaque moment d'une copie (fin)."""
    arret_copie('G17b_echap', (0.4, 0.52, 0.64, 0.76, 0.86, 0.94), 'echap')


def G17c_bouton_arreter():
    """§4 : « Arrêter » à plusieurs moments d'une copie."""
    arret_copie('G17c_arreter', (0.0, 0.08, 0.3, 0.55, 0.75, 0.88), 'arreter')


def G17d_echap_remplacer():
    """§4 : Échap pendant un « Remplacer » : chaque arrivée est l'ancien fichier entier ou le nouveau entier."""
    e = Essai('G17d_remplacer')
    src = {'R%d.BIN' % i: gros(60000, 20 + i) for i in range(4)}
    vieux = {'R%d.BIN' % i: gros(3000, 40 + i) for i in range(4)}
    moments = (0, 4, 12, 25, 45, 70, 100)
    t = {'SRC': src}
    for i in range(len(moments)):
        t['X%d' % i] = copie_arbre(vieux)
    f = e.demarrer(arbre=t)
    e.entrer(f, 'SRC')
    e.retenir(f, sorted(src))
    for i, q in enumerate(moments):
        e.aller(f, ('X%d' % i,))
        avant = copie_arbre(e.disque)
        plan = Plan(avant, ('SRC',), e.presse[1], f.dossier, False)
        e.agir(f, 'Coller', 'clavier')
        x = e.finir(f, 300)
        e.exiger('question avant de remplacer', x[0] == 'question', x)
        e.lettre('r')
        x = interrompre(e, f, q, 'echap')
        surete_copie(e, avant, plan, 'Remplacer, Échap après %d images (« %s »)' % (q, x[1]), remplacer=True)
        e.ok('pas de ~Rn.TMP laissé', not [p for p in a_plat(e.disque) if p[-1].endswith('.TMP')], 'reste')


def surete_suppr(e, avant, choisis, texte, vrai=None):
    """Après une suppression interrompue : ce qui reste est intact ; rien hors du choix n'a disparu. Rend (fichiers, dossiers) supprimés."""
    if vrai is None:
        vrai, code, txt = e.relire()
        e.ok(texte + ' : fsck.fat propre', code == 0, txt[-500:])
    a, v = a_plat(avant), a_plat(vrai)
    mal = ['EN TROP %s' % '/'.join(p) for p in v if p not in a] + ['ABÎMÉ %s' % '/'.join(p) for p in v if p in a and v[p] != a[p]]
    nf = nd = 0
    for p, b in a.items():
        if p not in v:
            if not any(p[:len(c)] == c for c in choisis):
                mal.append('PERDU hors du choix %s' % '/'.join(p))
            elif b is None:
                nd += 1
            else:
                nf += 1
    e.ok(texte + ' : ce qui n\'était pas choisi est là, le reste est intact ou supprimé', not mal, mal[:6])
    e.disque = vrai
    return nf, nd


def G18a_arret_suppression():
    """§4 : Échap / « Arrêter » pendant la suppression d'un gros dossier ; le message dit combien."""
    e = Essai('G18a_suppr')
    gd = {'S%d' % k: {'F%02d.BIN' % i: gros(9000 + i, i) for i in range(12)} for k in range(4)}
    t = {'G%d' % i: copie_arbre(gd) for i in range(6)}
    t['TEMOIN.TXT'] = b'temoin'
    f = e.demarrer(fichiers_t=t)
    e.aller(f, ('T',))
    arretes = 0
    for i, (q, comment) in enumerate(((0, 'echap'), (3, 'echap'), (9, 'arreter'), (18, 'echap'), (35, 'arreter'), (60, 'echap'))):
        nom = 'G%d' % i
        e.choisir(f, [nom])
        e.agir(f, 'Suppr.', 'clavier')
        e.exiger('question', e.finir(f, 300)[0] == 'question')
        avant = copie_arbre(e.disque)
        e.lettre('s')
        x = interrompre(e, f, q, comment)
        nf, nd = surete_suppr(e, avant, [('T', nom)], '%s %d images après « Supprimer » (« %s »)' % (comment, q, x[1]))
        if x[1].startswith('Arr\xeat\xe9'):
            arretes += 1
            m = re.search(r'(\d+) fichiers?', x[1])
            e.ok('le message dit combien (%d fichiers, %d dossiers effacés)' % (nf, nd), (int(m.group(1)) if m else 0) == nf, x[1])
        e.touche(K_F5)
        e.b.images(30)
    e.ok('au moins une suppression a vraiment été arrêtée', arretes >= 1, arretes)


def G18b_arret_deplacement():
    """§4 : Échap pendant le déplacement de nombreux fichiers : chacun est à un endroit ou à l'autre, entier."""
    e = Essai('G18b_deplacement')
    src = {'M%03d.BIN' % i: gros(700 + i, i) for i in range(60)}
    t = {'SRC%d' % k: copie_arbre(src) for k in range(4)}
    t.update({'D%d' % k: {} for k in range(4)})
    f = e.demarrer(arbre=t)
    for k, q in enumerate((0, 6, 20, 45)):
        e.aller(f, ('SRC%d' % k,))
        e.ctrl('a')
        e.agir(f, 'Couper', 'clavier')
        e.aller(f, ('D%d' % k,))
        avant = copie_arbre(e.disque)
        e.agir(f, 'Coller', 'clavier')
        x = interrompre(e, f, q, 'echap')
        vrai, code, txt = e.relire()
        s, d, a = noeud(vrai, ('SRC%d' % k,)), noeud(vrai, ('D%d' % k,)), noeud(avant, ('SRC%d' % k,))
        e.ok('Échap après %d images : chaque fichier est d\'un côté ou de l\'autre, entier' % q,
             s is not None and d is not None and not (set(s) & set(d)) and dict(s, **d) == a, '%s / %s' % (len(s or {}), len(d or {})))
        e.ok('Échap après %d images : fsck.fat propre' % q, code == 0, txt[-400:])
        if x[1].startswith('Arr\xeat\xe9'):
            m = re.search(r'(\d+) (\xe9l\xe9ment|fichier)', x[1])
            e.ok('« %s » : %d déplacés' % (x[1], len(d)), (int(m.group(1)) if m else 0) == len(d), x[1])
        e.disque = vrai


ERR_PLEINE = r'^(.+?) : carte pleine(?: \((\d+) .*\))?$'


def G19a_carte_pleine():
    """§4 : carte pleine au milieu d'une copie : arrêt, fichier et raison dits, rien de partiel."""
    e = Essai('G19a_pleine')
    src = {'P%d.BIN' % i: gros(40000, i) for i in range(5)}
    f = e.demarrer(arbre={'SRC': src, 'DEST': {}, 'DEST2': {}}, libre=26, size_mb=16)
    e.b.images(120)
    e.ok('moins de 10 Mo libres : en Ko (« %s »)' % e.statut(f), e.statut(f).endswith('104 Ko libres'), e.statut(f))
    e.entrer(f, 'SRC')
    e.retenir(f, sorted(src))
    e.aller(f, ('DEST',))
    avant = copie_arbre(e.disque)
    plan = Plan(avant, ('SRC',), sorted(src), ('DEST',), False)
    e.agir(f, 'Coller', 'clavier')
    x = e.finir(f, 3000)
    n = surete_copie(e, avant, plan, 'carte pleine')
    m = re.match(ERR_PLEINE, x[1])
    e.ok('« %s » : le fichier, « carte pleine » et le compte (%d)' % (x[1], n), m and m.group(1) in src and int(m.group(2) or 0) == n, x[1])
    e.ok('quelque chose a bien été copié avant', 0 < n < 5, n)
    e.aller(f, ('DEST2',))
    avant = copie_arbre(e.disque)
    e.agir(f, 'Coller', 'clavier')
    x = e.finir(f, 3000)
    surete_copie(e, avant, Plan(avant, ('SRC',), sorted(src), ('DEST2',), False), 'carte déjà pleine')
    e.ok('carte déjà pleine : « %s »' % x[1], 'carte pleine' in x[1], x[1])
    e.aller(f, ())
    e.supprimer(f, ['BOURRE.BIN'])
    e.aller(f, ('DEST2',))
    e.coller(f, 'Remplacer', texte='après avoir fait de la place', max_images=3000)


def G19b_remplacer_echoue():
    """§4 : remplacer par une copie qui échoue (carte pleine) : l'ancien fichier reste entier."""
    e = Essai('G19b_remplacer')
    f = e.demarrer(arbre={'SRC': {'GROS.BIN': gros(200000, 1), 'PETIT.TXT': b'neuf', 'D': {'GROS.BIN': gros(150000, 2)}},
                          'DEST': {'GROS.BIN': b'ancien gros', 'PETIT.TXT': b'ancien petit', 'D': {'GROS.BIN': gros(9000, 3)}}}, libre=8, size_mb=16)
    e.entrer(f, 'SRC')
    for noms in (['GROS.BIN'], ['D'], ['D', 'GROS.BIN', 'PETIT.TXT']):
        e.aller(f, ('SRC',))
        e.retenir(f, noms)
        e.aller(f, ('DEST',))
        avant = copie_arbre(e.disque)
        plan = Plan(avant, ('SRC',), noms, ('DEST',), False)
        e.agir(f, 'Coller')
        x = e.finir(f, 1000)
        e.exiger('question avant de remplacer %s' % noms, x[0] == 'question', x)
        e.repondre(f, 'Remplacer')
        x = e.finir(f, 3000)
        surete_copie(e, avant, plan, 'remplacement de %s qui échoue' % '+'.join(noms), remplacer=True)
        e.ok('« %s » dit carte pleine' % x[1], 'carte pleine' in x[1], x[1])
        e.ok('les anciens gros fichiers sont toujours là', noeud(e.disque, ('DEST', 'GROS.BIN')) == b'ancien gros'
             and noeud(e.disque, ('DEST', 'D', 'GROS.BIN')) == gros(9000, 3), 'changés')


def G19c_pleine_dossiers():
    """Carte sans un cluster libre : nouveau dossier, renommer, déplacer, copier."""
    e = Essai('G19c_pleine')
    f = e.demarrer(arbre={'A.TXT': gros(9000, 4), 'B.TXT': b'b', 'D': {'B.TXT': b'vieux'}}, libre=0, size_mb=16)
    e.agir(f, '+Doss.', 'clavier')
    e.touche(K_SUPPR)
    e.taper('neuf')
    e.touche(K_ENTREE)
    e.b.images(60)
    e.ok('nouveau dossier, carte pleine : « %s »' % e.message(f), 'carte pleine' in e.message(f), e.message(f))
    e.touche(K_ECHAP)
    e.b.images(8)
    e.verifier('carte pleine : pas de dossier à moitié')
    e.renommer(f, 'A.TXT', 'Z.TXT')
    e.retenir(f, ['B.TXT'], couper=True)
    e.aller(f, ('D',))
    e.coller(f, 'Remplacer', texte='déplacer en remplaçant, carte pleine')
    e.aller(f, ())
    e.retenir(f, ['Z.TXT'])
    e.aller(f, ('D',))
    e.agir(f, 'Coller')
    x = e.finir(f, 600)
    e.ok('copier sans place : « %s »' % x[1], 'carte pleine' in x[1], x[1])
    e.verifier('copier sans place : rien')


def fragmenter(img, paires):
    """Remplit la carte de fichiers d'un cluster puis en enlève un sur deux : `paires` trous isolés d'un cluster."""
    tmp = tempfile.mkdtemp(prefix='frag_')
    try:
        noms = []
        for i in range(2 * paires):
            n = os.path.join(tmp, 'R%05d.BIN' % i)
            with open(n, 'wb') as fh:
                fh.write(bytes(4096))
            noms.append(n)
        subprocess.run(['mmd', '-i', img, '::REMPLI'], check=True, capture_output=True)
        for i in range(0, len(noms), 500):
            subprocess.run(['mcopy', '-i', img] + noms[i:i + 500] + ['::REMPLI'], check=True, capture_output=True)
        # tout le reste est bouché : il ne reste que les trous
        n = SD.libre_mdir(img) // 4096 - 2
        p = os.path.join(tmp, 'FIN.BIN')
        with open(p, 'wb') as fh:
            fh.truncate(n * 4096)
        subprocess.run(['mcopy', '-i', img, p, '::FIN.BIN'], check=True, capture_output=True)
        for i in range(1, 2 * paires, 1000):
            subprocess.run(['mdel', '-i', img] + ['::REMPLI/R%05d.BIN' % k for k in range(i, min(i + 1000, 2 * paires), 2)], check=True,
                           capture_output=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def G19d_fragmentee():
    """Carte fragmentée : 3 000 trous d'un cluster ; copier, remplacer, arrêter, supprimer ; la chaîne de chaque fichier doit être juste."""
    e = Essai('G19d_fragmentee')
    arbre = {'SRC': {'GROS.BIN': gros(2 * 1024 * 1024, 31), 'M.BIN': gros(3 * 1024 * 1024, 32), 'P.TXT': b'p'},
             'D1': {}, 'D2': {'GROS.BIN': gros(100000, 33)}, 'D3': {}}
    f = e.demarrer(arbre=arbre, apres=lambda img: fragmenter(img, 3000), size_mb=64, attente=90)
    e.note('clusters libres au départ : %d (isolés)' % (SD.libre_mdir(e.imgs[-1]) // 4096))
    e.entrer(f, 'SRC')
    e.retenir(f, ['GROS.BIN', 'P.TXT'])
    e.aller(f, ('D1',))
    e.coller(f, max_images=15000, texte='2 Mo en 512 morceaux')
    e.aller(f, ('D2',))
    e.coller(f, 'Remplacer', max_images=15000, texte='remplacer, en morceaux')
    e.aller(f, ('SRC',))
    e.retenir(f, ['M.BIN'])
    e.aller(f, ('D3',))
    avant = copie_arbre(e.disque)
    e.agir(f, 'Coller', 'clavier')
    x = interrompre(e, f, 250, 'echap')
    surete_copie(e, avant, Plan(avant, ('SRC',), ['M.BIN'], ('D3',), False), 'Échap au milieu d\'une copie fragmentée (« %s »)' % x[1])
    e.aller(f, ())
    e.supprimer(f, ['D1'])


def retrait(e, apres):
    """La carte ne répond plus après `apres` secteurs écrits."""
    card = e.b.card
    origine = card.exchange
    etat = {'w': 0, 'n': len(card.log), 'mort': False, 'origine': origine}

    def echange(b):
        if etat['mort']:
            return 0xFF
        r = origine(b)
        for x in card.log[etat['n']:]:
            if x[0] == 'w':
                etat['w'] += 1
        etat['n'] = len(card.log)
        if etat['w'] >= apres:
            etat['mort'] = True
        return r
    card.exchange = echange
    return etat


def G20a_retrait_copie():
    """§4 : carte retirée au milieu d'une copie (à plusieurs moments) : message, aucun fichier partiel sous un bon nom, rien de perdu."""
    e = Essai('G20a_retrait')
    for apres in (1, 30, 200, 330):
        e.carte(arbre={'SRC': arbre_travail(), 'DEST': {}})
        f = e.demarrer()
        e.entrer(f, 'SRC')
        e.retenir(f, ['D', 'F1.BIN', 'F2.BIN', 'F3.BIN'])
        e.aller(f, ('DEST',))
        avant = copie_arbre(e.disque)
        plan = Plan(avant, ('SRC',), e.presse[1], ('DEST',), False)
        r = retrait(e, apres)
        e.agir(f, 'Coller', 'clavier')
        x = e.finir(f, 2500)
        e.ok('carte retirée après %d secteurs : le travail s\'arrête avec une erreur (« %s »)' % (apres, x[1]),
             r['mort'] and ('erreur' in x[1] or 'lit pas' in x[1] or 'introuvable' in x[1]), x)
        e.b.card.exchange = r['origine']
        vrai, code, txt = e.relire()
        surete_copie(e, avant, plan, 'retrait après %d secteurs' % apres, vrai=vrai)
        if code:
            e.note('fsck après retrait (%d) : %s' % (apres, fsck_dit(txt)))


def G20b_retrait_suppr_depl():
    """§4 : carte retirée pendant une suppression et un déplacement."""
    e = Essai('G20b_retrait')
    src = {'M%02d.BIN' % i: gros(5000, i) for i in range(20)}
    for apres in (1, 7):
        e.carte(arbre={'SRC': src, 'DEST': {}})
        f = e.demarrer()
        e.choisir(f, ['SRC'])
        e.agir(f, 'Suppr.', 'clavier')
        e.exiger('question', e.finir(f, 300)[0] == 'question')
        avant = copie_arbre(e.disque)
        r = retrait(e, apres)
        e.lettre('s')
        x = e.finir(f, 1500)
        e.b.card.exchange = r['origine']
        vrai, code, txt = e.relire()
        surete_suppr(e, avant, [('SRC',)], 'suppression, retrait après %d écritures (« %s »)' % (apres, x[1]), vrai=vrai)
        if code:
            e.note('fsck après retrait : %s' % fsck_dit(txt))
    for apres in (1, 3, 8):
        e.carte(arbre={'SRC': src, 'DEST': {}})
        f = e.demarrer()
        e.entrer(f, 'SRC')
        e.retenir(f, sorted(src)[:10], couper=True)
        e.aller(f, ('DEST',))
        avant = copie_arbre(e.disque)
        r = retrait(e, apres)
        e.agir(f, 'Coller', 'clavier')
        x = e.finir(f, 1500)
        e.b.card.exchange = r['origine']
        vrai = e.relire()[0]
        sa = noeud(avant, ('SRC',))
        vals = list(a_plat(vrai).values())
        perdus = [n for n in sa if sa[n] not in vals]
        e.ok('déplacement, retrait après %d écritures : chaque source est quelque part (« %s »)' % (apres, x[1]), not perdus, perdus)
        e.disque = vrai


def G20c_retrait_remplacer():
    """Choix de l'auteur : déplacer en remplaçant passe par ~R0.TMP. Carte retirée après CHAQUE secteur écrit : jamais les deux perdus, jamais un partiel."""
    e = Essai('G20c_retrait_tmp')
    n = 1
    while n <= 20:
        e.carte(arbre={'SRC': {'A.BIN': gros(9000, 1)}, 'DEST': {'A.BIN': gros(7000, 2)}})
        f = e.demarrer()
        e.entrer(f, 'SRC')
        e.retenir(f, ['A.BIN'], couper=True)
        e.aller(f, ('DEST',))
        r = retrait(e, n)
        e.agir(f, 'Coller', 'clavier')
        x = e.finir(f, 300)
        e.exiger('question', x[0] == 'question', x)
        e.lettre('r')
        x = e.finir(f, 900)
        e.b.card.exchange = r['origine']
        vrai, code, txt = e.relire()
        neuf, vieux = gros(9000, 1), gros(7000, 2)
        src, dst = noeud(vrai, ('SRC', 'A.BIN')), noeud(vrai, ('DEST', 'A.BIN'))
        tmp = [p for p, v in a_plat(vrai).items() if p[-1].endswith('.TMP')]
        e.ok('retrait après %d écritures : le nouveau A est à la source ou à l\'arrivée (« %s »)' % (n, x[1]), neuf in (src, dst), (etat_de(src), etat_de(dst)))
        e.ok('retrait après %d : l\'ancien A est à l\'arrivée ou en ~Rn.TMP, tant que le nouveau n\'y est pas' % n,
             dst == neuf or dst == vieux or vieux in [noeud(vrai, p) for p in tmp], (etat_de(dst), tmp))
        if tmp:
            e.note('après %d écritures : %s reste ; DEST/A.BIN = %s ; message « %s »' % (n, tmp, etat_de(dst), x[1]))
            if dst is None:
                e.note('  -> l\'ancien fichier n\'existe plus que sous son nom temporaire')
        if not r['mort']:
            e.ok('sans retrait (%d écritures en tout) : pas de ~Rn.TMP orphelin, arrivée neuve, source partie' % r['w'],
                 not tmp and dst == neuf and src is None, (tmp, etat_de(dst), etat_de(src)))
            break
        n += 1
    e.ok('toutes les écritures de l\'opération ont été essayées (%d)' % n, n <= 20, n)


def G20d_dossier_plein():
    """Remplacer quand la carte n'a plus un cluster et que le dossier d'arrivée remplit juste son cluster (128 entrées) : ni les deux perdus, ni ~Rn.TMP orphelin."""
    e = Essai('G20d_dossier_plein')
    neuf, vieux = gros(9000, 1), gros(3000, 2)
    for total in (125, 126):
        for couper, libre in ((True, 0), (False, 3)):
            dest = {'F%03d.BIN' % i: b'' for i in range(total - 1)}
            dest['A.BIN'] = vieux
            e.carte(arbre={'SRC': {'A.BIN': neuf}, 'DEST': dest}, libre=libre, size_mb=16)
            f = e.demarrer()
            e.entrer(f, 'SRC')
            e.retenir(f, ['A.BIN'], couper=couper)
            e.aller(f, ())
            e.aller(f, ('DEST',))
            e.agir(f, 'Coller', 'clavier')
            x = e.finir(f, 600)
            e.exiger('question', x[0] == 'question', x)
            e.lettre('r')
            x = e.finir(f, 1500)
            vrai, code, txt = e.relire()
            src, dst = noeud(vrai, ('SRC', 'A.BIN')), noeud(vrai, ('DEST', 'A.BIN'))
            tmp = [p for p, v in a_plat(vrai).items() if p[-1].endswith('.TMP')]
            t = '%s, %d entrées dans DEST, %d cluster(s) libre(s) (« %s »)' % ('déplacer' if couper else 'copier', total + 2, libre, x[1])
            reussi = dst == neuf and (src is None) == couper and not tmp
            intact = dst == vieux and src == neuf and not tmp
            e.ok('%s : ou bien fait, ou bien rien de changé ; pas de ~Rn.TMP' % t, reussi or intact,
                 'DEST/A.BIN %s ; SRC/A.BIN %s ; temporaires %s' % (etat_de(dst), etat_de(src), tmp))
            e.ok('%s : l\'ancien ou le nouveau sous son nom, fsck propre' % t, dst in (neuf, vieux) and neuf in (src, dst) and code == 0,
                 (etat_de(dst), etat_de(src), fsck_dit(txt)))
            e.disque = vrai


def menu_fond(e, ligne):
    e.vers(1100, 120)
    e.b.images(4)
    e.b.clic(2, 2)
    e.b.images(20)
    img = e.b.ecran565()
    p = chercher(img, ligne, 900, 100, 1280, 600)
    e.exiger('menu du fond : « %s »' % ligne, p is not None)
    e.clic(p[0] + 10, p[1] + 8)
    e.garer()


def menu_fermer(e, f):
    e.clic(f.x + 14, f.y + 11)
    e.b.images(12)
    p = chercher(e.b.ecran565(), 'Fermer', f.x, f.y + 15, f.x + 260, f.y + 120)
    e.exiger('menu de la fenêtre : « Fermer »', p is not None)
    e.clic(p[0] + 10, p[1] + 8)
    e.garer()


def eteint(e):
    return chercher(e.b.ecran565(), 'Irchystem est arr\xeat\xe9.', 300, 250, 1000, 470) is not None


def travail_en_cours(e, f, dest):
    e.aller(f, (dest,))
    avant = copie_arbre(e.disque)
    plan = Plan(avant, ('SRC',), e.presse[1], (dest,), False)
    e.agir(f, 'Coller', 'clavier')
    e.b.images(15)
    x = e.etat(f)
    e.exiger('la copie est en cours', x[0] == 'travail', x)
    return avant, plan


def question_travail(e, f, texte):
    x = e.finir(f, 300)
    e.exiger(texte + ' : « Un travail est en cours. L\'arrêter et fermer ? »', x[0] == 'question' and x[1].startswith('Un travail est en cours. L\'arr\xeater'), x)
    e.ok(texte + ' : réponses Arrêter, Continuer', [r[0] for r in x[2]] == ['Arr\xeater', 'Continuer'], x[2])


def G21a_eteindre():
    """§4 et rapport 11 : « Éteindre » pendant une copie : question ; Continuer annule l'arrêt ; Arrêter éteint sans rien perdre."""
    e = Essai('G21a_eteindre')
    src = {'E%d.BIN' % i: gros(300000, i) for i in range(4)}
    f = e.demarrer(arbre={'SRC': src, 'D1': {}, 'D2': {}})
    e.entrer(f, 'SRC')
    e.retenir(f, sorted(src))
    avant, plan = travail_en_cours(e, f, 'D1')
    menu_fond(e, '\xc9teindre')
    question_travail(e, f, 'Éteindre')
    n = e.b.ecrits()
    e.b.images(150)
    e.ok('le travail attend la réponse (rien d\'écrit pendant 150 images)', e.b.ecrits() == n, e.b.ecrits() - n)
    e.ok('pas d\'écran d\'arrêt pendant la question', not eteint(e))
    e.repondre(f, 'Continuer')
    x = e.finir(f, 6000)
    e.ok('Continuer : la copie va au bout (« %s »)' % x[1], x[1] == '4 fichiers copi\xe9s', x)
    Plan(e.disque, ('SRC',), e.presse[1], ('D1',), False).appliquer()
    e.verifier('après Continuer')
    e.b.images(150)
    e.ok('Continuer a annulé l\'arrêt demandé', not eteint(e))
    e.aller(f, ())
    avant, plan = travail_en_cours(e, f, 'D2')
    menu_fond(e, '\xc9teindre')
    question_travail(e, f, 'Éteindre (2)')
    e.repondre(f, 'Arr\xeater')
    k = 0
    while not eteint(e) and k < 900:
        e.b.images(15)
        k += 15
    e.ok('Arrêter : l\'écran d\'arrêt arrive', eteint(e))
    surete_copie(e, avant, plan, 'éteint pendant la copie')


def G21b_fermer():
    """« Fermer » du menu de la fenêtre pendant une copie, puis « Quitter Irchystem »."""
    e = Essai('G21b_fermer')
    src = {'E%d.BIN' % i: gros(300000, i) for i in range(3)}
    f = e.demarrer(arbre={'SRC': src, 'D1': {}, 'D2': {}})
    e.entrer(f, 'SRC')
    e.retenir(f, sorted(src))
    avant, plan = travail_en_cours(e, f, 'D1')
    menu_fermer(e, f)
    question_travail(e, f, 'Fermer')
    e.lettre('c')
    x = e.finir(f, 6000)
    e.ok('c (Continuer) : la copie va au bout (« %s »)' % x[1], x[1] == '3 fichiers copi\xe9s', x)
    Plan(e.disque, ('SRC',), e.presse[1], ('D1',), False).appliquer()
    e.verifier('après Continuer')
    e.aller(f, ())
    avant, plan = travail_en_cours(e, f, 'D2')
    menu_fond(e, 'Quitter Irchystem')
    question_travail(e, f, 'Quitter Irchystem')
    e.lettre('a')
    k = 0
    while e.b.etat_affichage()['disp'] & 3 and k < 900:
        e.b.images(15)
        k += 15
    e.ok('a (Arrêter) : retour au moniteur', e.b.etat_affichage()['disp'] & 3 == 0, e.b.uart()[-300:])
    surete_copie(e, avant, plan, 'quitté pendant la copie')


def G22_bureau_vivant():
    """§4 et §6 : Lune pendant une copie de 2 Mo : images par seconde ; délai de réponse à la molette et à Échap."""
    e = Essai('G22_bureau')
    liste = {'N%02d.TXT' % i: b'n' for i in range(30)}
    arbre = {'GROS.BIN': gros(2 * 1024 * 1024, 22), 'DEST': dict(liste)}
    f = e.demarrer(fenetres=2, demarre=['FICHIERS.IRX', 'LUNE.IRX'], apps=['LUNE.IRX'], arbre=arbre)
    lx, ly = 540, 120
    e.tirer(64 + 300, 64 + 10, lx - 64, ly - 64)
    e.garer()

    def lune():
        return e.b.ecran565()[ly + 22:ly + 22 + 284, lx + 5:lx + 705].copy()

    def jouer(n):
        """n images ; gauche et droite en alternance pour que le module tourne : compte les images où Lune a changé."""
        prec, chg, trou, pire = lune(), 0, 0, 0
        for k in range(n):
            touche = K_GAUCHE if (k // 16) % 2 else K_DROITE
            e.b.cpu.touche(touche, True)
            e.b.cpu.touche(K_DROITE if touche == K_GAUCHE else K_GAUCHE, False)
            e.b.images(1)
            v = lune()
            if (v != prec).any():
                chg, trou = chg + 1, 0
            else:
                trou += 1
                pire = max(pire, trou)
            prec = v
        e.b.cpu.touche(K_GAUCHE, False)
        e.b.cpu.touche(K_DROITE, False)
        return chg * 60 / n, pire

    def commencer():
        e.clic(lx + 355, ly + 200)
        e.garer()
        e.b.images(10)
    e.activer(f)
    e.retenir(f, ['GROS.BIN'])
    e.aller(f, ('DEST',))
    commencer()
    ref, trou_ref = jouer(120)
    e.note('MESURE : Lune sans copie : %.1f images/s, pire arrêt %d images' % (ref, trou_ref))
    e.activer(f)
    e.agir(f, 'Coller', 'clavier')
    e.b.images(10)
    e.exiger('la copie est en cours', e.etat(f)[0] == 'travail', e.etat(f))
    commencer()
    ips, trou = jouer(120)
    e.note('MESURE : Lune pendant la copie de 2 Mo : %.1f images/s, pire arrêt %d images' % (ips, trou))
    e.ok('Lune vit pendant la copie (%.1f images/s contre %.1f)' % (ips, ref), ips >= 8 and ips >= ref / 3, ips)
    e.ok('Lune ne s\'arrête jamais 0,3 s ou plus (%d images)' % trou, trou < 18, trou)
    e.activer(f)
    e.exiger('la copie est encore en cours', e.etat(f)[0] == 'travail', e.etat(f))
    avant_l = [l.nom for l in e.lignes(f)][:1]
    e.vers(*e.point(f, 220, 150))
    e.b.images(2)
    e.b.cpu.souris(0, 0, 0, -1)
    k = 0
    while [l.nom for l in e.lignes(f)][:1] == avant_l and k < 60:
        e.b.images(1)
        k += 1
    e.note('MESURE : molette pendant la copie : liste redessinée après %d images' % k)
    e.ok('la fenêtre répond à la molette en moins de 0,3 s (%d images)' % k, k <= 18, k)
    e.garer()
    avant = copie_arbre(e.disque)
    e.b.cpu.touche(K_ECHAP, True)
    k = 0
    while e.etat(f)[0] == 'travail' and k < 600:
        e.b.images(1)
        k += 1
        if k == 3:
            e.b.cpu.touche(K_ECHAP, False)
    e.note('MESURE : Échap pendant la copie de 2 Mo : arrêté après %d images' % k)
    e.ok('Échap répond en moins de 1 s (%d images)' % k, k <= 60, k)
    x = e.finir(f, 600)
    e.egal('message', x[1], 'Arr\xeat\xe9 : rien de fait')
    surete_copie(e, avant, Plan(avant, (), ['GROS.BIN'], ('DEST',), False), 'Échap au milieu d\'un gros fichier')


def deux_fenetres(e, contenu_t):
    f = e.demarrer(fenetres=2, demarre=['FICHIERS.IRX', 'FICHIERS.IRX'], fichiers_t=contenu_t)
    g = e.f[1]
    e.deplacer_fenetre(g, 540, 64)
    e.activer(f)
    e.aller(f, ('T',))
    e.activer(g)
    e.aller(g, ('T',))
    return f, g


def inchange_ou_message(e, f, texte, motif, max_images=900):
    x = e.finir(f, max_images)
    e.ok('%s : message « %s »' % (texte, x[1]), x[0] == 'normal' and re.search(motif, x[1]), x)
    e.verifier(texte)


def G23a_deux_fenetres():
    """§6 : deux fenêtres sur le même dossier ; l'une supprime ou renomme ce que l'autre montre."""
    e = Essai('G23a_fenetres')
    f, g = deux_fenetres(e, {'A.TXT': b'aaa', 'B.TXT': b'bbb', 'C.TXT': b'ccc', 'D': {'X.TXT': b'x'}, 'E': {}})
    e.activer(g)
    e.supprimer(g, ['A.TXT'])
    e.activer(f)
    perime = any(l.nom == 'A.TXT' for l in e.lignes(f))
    if perime:
        e.clic_ligne(f, 'A.TXT')
        e.agir(f, 'Copier')
        e.aller(f, ('T', 'E'))
        e.agir(f, 'Coller')
        inchange_ou_message(e, f, 'coller un fichier supprimé ailleurs', 'introuvable')
        e.aller(f, ('T',))
    else:
        e.note('la première fenêtre s\'est relue toute seule')
    e.activer(f)
    e.touche(K_F5)
    e.b.images(30)
    e.liste(f, 'F5 relit le dossier')
    e.activer(g)
    e.renommer(g, 'B.TXT', 'BB.TXT')
    e.activer(f)
    if any(l.nom == 'B.TXT' for l in e.lignes(f)):
        e.clic_ligne(f, 'B.TXT')
        e.agir(f, 'Suppr.')
        x = e.finir(f, 300)
        if x[0] == 'question':
            e.repondre(f, 'Supprimer')
        inchange_ou_message(e, f, 'supprimer un fichier renommé ailleurs', 'introuvable')
    e.activer(f)
    e.touche(K_F5)
    e.b.images(30)
    e.activer(g)
    e.supprimer(g, ['D'])
    e.activer(f)
    if any(l.nom == 'D' for l in e.lignes(f)):
        e.clic_ligne(f, 'D')
        e.touche(K_ENTREE)
        e.b.images(30)
        e.ok('ouvrir un dossier supprimé ailleurs : « %s »' % e.message(f), 'introuvable' in e.message(f) or e.chemin(f) == '/T', (e.chemin(f), e.message(f)))
    e.verifier('après ouvrir un dossier disparu')


def G23b_retenu_change():
    """§3 : fichier retenu par « Couper » puis supprimé ou renommé dans l'autre fenêtre : rien n'est perdu."""
    e = Essai('G23b_retenu')
    f, g = deux_fenetres(e, {'A.TXT': b'aaa', 'B.TXT': b'bbb', 'C.TXT': b'ccc', 'E': {'A.TXT': b'vieux A'}})
    e.activer(f)
    e.retenir(f, ['A.TXT'], couper=True)
    e.activer(g)
    e.supprimer(g, ['A.TXT'])
    e.activer(f)
    e.aller(f, ('T', 'E'))
    e.agir(f, 'Coller')
    x = e.finir(f, 600)
    if x[0] == 'question':
        e.repondre(f, 'Remplacer')
        x = e.finir(f, 600)
    e.ok('coller (Remplacer) une source supprimée : « %s »' % x[1], 'introuvable' in x[1], x)
    e.verifier('la source a disparu : l\'ancien /T/E/A.TXT reste')
    e.aller(f, ('T',))
    e.touche(K_F5)
    e.b.images(30)
    e.retenir(f, ['B.TXT', 'C.TXT'], couper=True)
    e.activer(g)
    e.touche(K_F5)
    e.b.images(30)
    e.renommer(g, 'B.TXT', 'B2.TXT')
    e.activer(f)
    e.aller(f, ('T', 'E'))
    e.agir(f, 'Coller')
    x = e.finir(f, 600)
    e.ok('coller une source renommée : « %s »' % x[1], 'introuvable' in x[1], x)
    vrai, code, txt = e.relire()
    a = a_plat(vrai)
    e.ok('B2 et C sont toujours quelque part, entiers', b'bbb' in a.values() and b'ccc' in a.values() and code == 0, sorted(a.items())[:12])
    e.disque = vrai
    e.aller(f, ('T',))
    e.touche(K_F5)
    e.b.images(30)
    e.nouveau_dossier(f, 'DD')
    e.retenir(f, ['B2.TXT'], couper=True)
    e.entrer(f, 'DD')
    e.activer(g)
    e.touche(K_F5)
    e.b.images(30)
    e.supprimer(g, ['DD'])
    e.activer(f)
    e.agir(f, 'Coller')
    x = e.finir(f, 600)
    e.ok('coller dans un dossier supprimé ailleurs : « %s »' % x[1], 'introuvable' in x[1], x)
    e.verifier('coller dans un dossier disparu : B2 reste')


def poser_terminal(e, f, demarre_apps=('TERMINAL.IRX', 'TERMINAL.BK2', 'EDIT.IRX', 'EDIT.BK2', 'BIN')):
    """Le Terminal (2e fenêtre, en cascade) est poussé à droite."""
    e.tirer(64 + 200, 64 + 10, 536, -4)
    e.garer()
    e.term = (600, 60)

    def terminal(ligne, attente=200):
        e.clic(e.term[0] + 200, e.term[1] + 10)
        e.garer()
        e.b.images(10)
        e.b.taper(ligne + '\n')
        e.b.images(attente)
        e.activer(f)
    return terminal


def ouvrir_editeur(e, f, nom, texte):
    """Double clic : l'éditeur s'ouvre (en cascade sur la fenêtre) ; on le range en bas à droite, sa barre hors du Terminal."""
    e.double(f, nom)
    e.b.images(150)
    p = chercher(e.b.ecran565(), texte, 80, 60, 760, 640, (NOIR,))
    e.exiger('double clic sur %s : l\'éditeur montre son texte' % nom, p is not None)
    e.tirer(88 + 200, 88 + 10, 540 - 88, 440 - 88)
    e.garer()

    def reprendre():
        e.clic(540 + 200, 440 + 10)
        e.garer()
        e.b.images(10)

    def montre(t):
        return chercher(e.b.ecran565(), t, 540, 440, 1200, 600, (NOIR,)) is not None
    e.exiger('l\'éditeur est rangé et montre toujours son texte', montre(texte))
    return reprendre, montre


def G24_terminal_editeur():
    """§6 : le Terminal et l'éditeur changent les fichiers pendant que la fenêtre les montre."""
    e = Essai('G24_terminal')
    f = e.demarrer(demarre=['FICHIERS.IRX', 'TERMINAL.IRX'], apps=['TERMINAL.IRX', 'TERMINAL.BK2', 'EDIT.IRX', 'EDIT.BK2', 'BIN'],
                   fichiers_t={'A.TXT': b'aaa\n', 'B.TXT': b'bbb\n', 'C.TXT': b'ccc\n', 'E': {}}, attente=200)
    terminal = poser_terminal(e, f)
    e.activer(f)
    e.aller(f, ('T',))
    e.retenir(f, ['A.TXT'], couper=True)
    terminal('rm /T/A.TXT')
    del e.disque['T']['A.TXT']
    e.verifier('rm au Terminal')
    e.aller(f, ('T', 'E'))
    e.agir(f, 'Coller')
    inchange_ou_message(e, f, 'coller ce que « rm » a supprimé', 'introuvable')
    e.aller(f, ('T',))
    e.touche(K_F5)
    e.b.images(30)
    e.liste(f, 'F5 après rm')
    e.choisir(f, ['B.TXT'])
    terminal('mv /T/B.TXT /T/BB.TXT')
    e.disque['T']['BB.TXT'] = e.disque['T'].pop('B.TXT')
    e.verifier('mv au Terminal')
    if any(l.nom == 'B.TXT' for l in e.lignes(f)):
        e.clic_ligne(f, 'B.TXT')
        e.agir(f, 'Suppr.')
        x = e.finir(f, 300)
        if x[0] == 'question':
            e.repondre(f, 'Supprimer')
        inchange_ou_message(e, f, 'supprimer la ligne périmée B.TXT', 'introuvable')
    e.touche(K_F5)
    e.b.images(30)
    terminal('cp /T/C.TXT /T/N.TXT')
    e.disque['T']['N.TXT'] = e.disque['T']['C.TXT']
    e.verifier('cp au Terminal')
    e.clic_ligne(f, 'C.TXT')
    e.touche(K_F2)
    e.touche(K_SUPPR)
    e.taper('n.txt')
    e.touche(K_ENTREE)
    e.b.images(20)
    e.egal('renommer vers un nom créé entre-temps au Terminal', e.message(f), 'N.TXT : existe d\xe9j\xe0')
    e.touche(K_ECHAP)
    e.verifier('N.TXT n\'est pas écrasé')
    e.touche(K_F5)
    e.b.images(30)
    reprendre, montre = ouvrir_editeur(e, f, 'C.TXT', 'cc')
    reprendre()
    e.taper('zz')
    e.activer(f)
    e.retenir(f, ['C.TXT'])
    e.aller(f, ('T', 'E'))
    e.coller(f, texte='copier un fichier en cours d\'édition (pas enregistré)')
    reprendre()
    e.touche(K_F2)
    e.b.images(150)
    e.disque['T']['C.TXT'] = b'zzccc\n'
    e.verifier('l\'éditeur enregistre (F2) pendant que la fenêtre est ouverte')
    e.activer(f)
    e.coller(f, 'Remplacer', texte='remplacer la copie par le texte enregistré')


def G24b_occupe():
    """§4 : l'éditeur puis le Terminal écrivent PENDANT une copie : le noyau répond « occupé », l'éditeur garde son texte, la copie finit juste."""
    e = Essai('G24b_occupe')
    src = {'G%d.BIN' % i: gros(700000, 50 + i) for i in range(3)}
    f = e.demarrer(demarre=['FICHIERS.IRX', 'TERMINAL.IRX'], apps=['TERMINAL.IRX', 'TERMINAL.BK2', 'EDIT.IRX', 'EDIT.BK2', 'BIN'],
                   arbre={'SRC': src, 'D1': {}, 'D2': {}, 'C.TXT': b'ccc\n'}, attente=200)
    terminal = poser_terminal(e, f)
    e.activer(f)
    reprendre, montre = ouvrir_editeur(e, f, 'C.TXT', 'cc')
    reprendre()
    e.taper('zz')
    e.activer(f)
    e.entrer(f, 'SRC')
    e.retenir(f, sorted(src))
    avant, plan = travail_en_cours(e, f, 'D1')
    # l'éditeur enregistre pendant la copie
    reprendre()
    e.touche(K_F2)
    e.b.images(60)
    e.activer(f)
    en_cours = e.etat(f)[0] == 'travail'
    e.exiger('la copie tourne encore au moment de l\'enregistrement', en_cours, e.etat(f))
    vrai = e.relire()[0]
    enreg = vrai.get('C.TXT')
    e.ok('éditeur pendant la copie : C.TXT est l\'ancien entier, ou le nouveau entier', enreg in (b'ccc\n', b'zzccc\n'), enreg)
    e.note('éditeur pendant la copie : C.TXT %s' % ('pas enregistré (occupé)' if enreg == b'ccc\n' else 'enregistré'))
    x = e.finir(f, 12000, pas=20)
    e.egal('la copie finit malgré l\'enregistrement', x[1], '3 fichiers copi\xe9s')
    Plan(e.disque, ('SRC',), e.presse[1], ('D1',), False).appliquer()
    e.disque['C.TXT'] = vrai['C.TXT'] if enreg == b'zzccc\n' else b'ccc\n'
    e.verifier('après la copie')
    reprendre()
    e.ok('l\'éditeur a gardé son texte', montre('zz'), 'texte « zz » absent de l\'écran')
    e.touche(K_F2)
    e.b.images(150)
    e.disque['C.TXT'] = b'zzccc\n'
    e.verifier('F2 après la copie : le texte est enregistré')
    # le Terminal écrit pendant une copie
    e.activer(f)
    e.aller(f, ())
    avant, plan = travail_en_cours(e, f, 'D2')
    terminal('cp /C.TXT /N.TXT', attente=60)
    dit = chercher(e.b.ecran565(), 'occup\xe9', 600, 80, 1210, 430, (NOIR,)) is not None
    e.note('le Terminal %s « occupé » pendant la copie' % ('dit' if dit else 'ne dit pas (encore)'))
    vrai, code, txt = e.relire()
    n = vrai.get('N.TXT')
    e.ok('Terminal pendant la copie : N.TXT absent, ou entier', n in (None, b'zzccc\n'), n)
    e.note('cp pendant la copie : %s' % ('refusé ou en attente' if n is None else 'fait'))
    x = e.finir(f, 12000, pas=20)
    e.egal('la copie finit malgré le Terminal', x[1], '3 fichiers copi\xe9s')
    Plan(e.disque, ('SRC',), e.presse[1], ('D2',), False).appliquer()
    e.b.images(200)
    vrai = e.relire()[0]
    if vrai.get('N.TXT') == b'zzccc\n':
        e.disque['N.TXT'] = b'zzccc\n'
    e.verifier('après la copie et le Terminal')
    e.aller(f, ())
    e.retenir(f, ['SRC'])
    avant = copie_arbre(e.disque)
    e.aller(f, ('D2',))
    e.agir(f, 'Coller', 'clavier')
    e.b.images(10)
    terminal('rm -r /SRC', attente=60)
    x = e.finir(f, 12000, pas=20)
    vrai, code, txt = e.relire()
    e.ok('rm -r de la source pendant sa copie : ce qui est arrivé est entier (« %s »)' % x[1],
         all(v == src[k] for k, v in (noeud(vrai, ('D2', 'SRC')) or {}).items() if k in src) and code == 0, (txt[-300:]))
    e.disque = vrai


def G24c_cache():
    """Choix de l'auteur : un dossier qui contient un fichier caché ou système est refusé EN ENTIER (copier, supprimer) ; déplacer reste permis."""
    e = Essai('G24c_cache')

    def cacher(img):
        for attr, nom in (('+h', 'T/D1/CACHE.TXT'), ('+s', 'T/D2/E/SYS.TXT'), ('+h', 'T/SEUL.TXT')):
            subprocess.run(['mattrib', '-i', img, attr, '::' + nom], check=True, capture_output=True)
    f = e.demarrer(fichiers_t={'D1': {'A.TXT': b'a', 'CACHE.TXT': b'secret'}, 'D2': {'B.TXT': b'b', 'E': {'SYS.TXT': b'sys'}}, 'N.TXT': b'n',
                               'SEUL.TXT': b'seul', 'DEST': {}}, apres=cacher)
    e.aller(f, ('T',))
    e.note('lignes de /T : %s' % e.lignes(f))
    for nom in ('D1', 'D2'):
        for noms in ([nom], [nom, 'N.TXT']):
            e.choisir(f, noms)
            e.agir(f, 'Suppr.', 'clavier')
            x = e.finir(f, 300)
            if x[0] == 'question':
                e.lettre('s')
                x = e.finir(f, 600)
            e.ok('supprimer %s : refusé, fichier caché ou système (« %s »)' % ('+'.join(noms), x[1]), 'cach' in x[1] or 'syst' in x[1], x)
            e.verifier('supprimer %s : rien n\'a changé, pas même les voisins' % '+'.join(noms))
            e.choisir(f, noms)
            e.agir(f, 'Copier', 'clavier')
            e.aller(f, ('T', 'DEST'))
            e.agir(f, 'Coller', 'clavier')
            x = e.finir(f, 600)
            e.ok('copier %s : refusé (« %s »)' % ('+'.join(noms), x[1]), 'cach' in x[1] or 'syst' in x[1], x)
            e.verifier('copier %s : rien n\'a changé' % '+'.join(noms))
            e.aller(f, ('T',))
    e.retenir(f, ['D1'], couper=True)
    e.aller(f, ('T', 'DEST'))
    e.coller(f, texte='déplacer un dossier qui a un fichier caché : permis')


def G25_ouvrir():
    """§2, le tableau : quel programme ouvre quel fichier, à la souris et au clavier, et les refus."""
    e = Essai('G25_ouvrir')
    faux = {n: programme(n[:-4]) for n in ('EDIT.IRX', 'MEDIAS.IRX', 'VOIR.IRX', 'MODELE.IRX')}
    noms = {'EDIT': ('A.TXT', 'B.C', 'C.H', 'D.S', 'E.SH', 'F.ASM'), 'MEDIAS': ('G.IMA', 'H.IMV'), 'VOIR': ('I.OBJ', 'J.V3D')}
    t = {n: b'x\n' for v in noms.values() for n in v}
    t.update({'K.ZIP': b'z', 'L': b'sans', 'PROG.IRX': programme('PROG')})
    f = e.demarrer(extra=dict(faux, BIN={'W.IRX': programme('W')}), fichiers_t=t)
    e.aller(f, ('T',))

    def lances(m):
        return [x[1:] for x in e.b.messages()[m:] if x and x[0] == 'OUV']

    def ouvrir(nom, prog, par):
        m = len(e.b.messages())
        if par == 'souris':
            e.double(f, nom)
        elif par == 'bouton':
            e.clic_ligne(f, nom)
            e.agir(f, 'Ouvrir')
        else:
            e.clic_ligne(f, nom)
            e.touche(K_ENTREE)
        e.b.images(60)
        v = lances(m)
        ok = len(v) == 1 and v[0][0] == prog
        if ok:
            d, a = v[0][1], (v[0][2] if len(v[0]) > 2 else '')
            if prog == 'PROG':
                ok = d == '/T'
            else:
                ok = (a if a.startswith('/') else d.rstrip('/') + '/' + a).upper() == '/T/' + nom
        e.ok('%s sur %s : %s part, avec le bon fichier' % (par, nom, prog), ok, '%s ; état « %s »' % (v, e.message(f)))
        e.activer(f)

    def refus(nom, msg, par='souris'):
        m = len(e.b.messages())
        if par == 'souris':
            e.double(f, nom)
        else:
            e.clic_ligne(f, nom)
            e.touche(K_ENTREE)
        e.b.images(40)
        e.egal('%s : message' % nom, e.message(f), msg)
        e.ok('%s : rien n\'est lancé' % nom, not lances(m), lances(m))
    i = 0
    for prog, v in noms.items():
        for n in v:
            ouvrir(n, prog, ('souris', 'clavier', 'bouton')[i % 3])
            i += 1
    ouvrir('PROG.IRX', 'PROG', 'souris')
    ouvrir('PROG.IRX', 'PROG', 'clavier')
    refus('K.ZIP', 'pas de programme pour K.ZIP')
    refus('L', 'pas de programme pour L', 'clavier')
    e.aller(f, ())
    e.aller(f, ('BIN',))
    refus('W.IRX', 'W.IRX : se lance depuis le Terminal')
    refus('W.IRX', 'W.IRX : se lance depuis le Terminal', 'clavier')
    e.verifier('après toutes les ouvertures')


def G26_ouvrir_absents():
    """§2 : sans VOIR.IRX, MODELE.IRX pour un .OBJ ; programme absent ; plus de place (16 programmes)."""
    e = Essai('G26_absents')
    f = e.demarrer(extra={'MODELE.IRX': programme('MODELE')}, fichiers_t={'I.OBJ': b'o', 'J.V3D': b'v', 'A.TXT': b'a', 'G.IMA': b'g'})
    e.aller(f, ('T',))
    m = len(e.b.messages())
    e.double(f, 'I.OBJ')
    e.b.images(60)
    v = [x for x in e.b.messages()[m:] if x and x[0] == 'OUV']
    e.ok('.OBJ sans VOIR.IRX : MODELE.IRX', len(v) == 1 and v[0][1] == 'MODELE', v)
    e.activer(f)
    for n, msg in (('J.V3D', 'VOIR.IRX introuvable'), ('A.TXT', 'EDIT.IRX introuvable'), ('G.IMA', 'MEDIAS.IRX introuvable')):
        e.double(f, n)
        e.b.images(40)
        e.egal('%s sans son programme' % n, e.message(f), msg)
    e.verifier('après les programmes absents')
    f = e.demarrer(demarre=['CARRE.IRX'] * 15 + ['FICHIERS.IRX'], apps=['CARRE.IRX', 'EDIT.IRX'], fichiers_t={'A.TXT': b'a'}, attente=240)
    f.x = f.y = 40         # la cascade est revenue en (40, 40) : la seizième fenêtre est devant
    e.exiger('la seizième fenêtre est « Fichiers », devant', e.chemin(f) == '/', e.chemin(f))
    e.aller(f, ('T',))
    e.double(f, 'A.TXT')
    e.b.images(60)
    e.egal('16 programmes déjà lancés', e.message(f), 'plus de place pour EDIT.IRX')
    e.verifier('plus de place : rien d\'autre')


def etirer(e, f, l, h):
    """Tire le coin bas droit : la zone utile devient l x h."""
    w, H = (f.l + 11) & ~1, f.h + 27
    e.tirer(f.x + w - 7, f.y + H - 7, l - f.l, h - f.h)
    e.b.images(40)
    e.garer()
    f.l, f.h = l, h


def cadre_juste(e, f):
    img = e.b.ecran565()
    return bool((img[f.zy + f.h, f.zx:f.zx + f.l] == NOIR).all() and (img[f.zy:f.zy + f.h, f.zx + f.l] == NOIR).all())


def G27_etirer():
    """Rapport 30 : la fenêtre s'étire ; plus de lignes ; les boutons et l'état suivent le bas."""
    e = Essai('G27_etirer')
    t = {'F%02d.TXT' % i: b'x' * i for i in range(30)}
    f = ouvrir_t(e, t)
    etirer(e, f, 560, 488)
    e.ok('la fenêtre a pris 560 x 488', cadre_juste(e, f), 'bord absent')
    e.egal('23 lignes', len(e.lignes(f)), 23)
    e.liste(f, 'étirée')
    e.choisir(f, ['F20.TXT', 'F22.TXT'])
    e.ok('l\'état suit le bas', e.statut(f).startswith('2 choisis, 42 octets'), e.statut(f))
    e.supprimer(f, ['F21.TXT'])
    etirer(e, f, 440, 380)
    e.ok('retour à 440 x 380', cadre_juste(e, f), 'bord absent')
    e.liste(f, 'revenue')


def G28_etirer_pendant():
    """Étirer la fenêtre PENDANT un travail et pendant une question : le travail va au bout, rien n'est perdu."""
    e = Essai('G28_etirer')
    src = {'E%d.BIN' % i: gros(350000, 60 + i) for i in range(3)}
    f = e.demarrer(arbre={'SRC': src, 'D1': {}, 'D2': {'E0.BIN': b'vieux'}})
    e.entrer(f, 'SRC')
    e.retenir(f, sorted(src))
    avant, plan = travail_en_cours(e, f, 'D1')
    etirer(e, f, 560, 488)
    x = e.etat(f)
    e.ok('étirée pendant la copie : le travail continue, avancement lisible', x[0] == 'travail' and x[1].startswith('Copie : E') or 'copi' in x[1], x)
    etirer(e, f, 450, 390)
    x = e.finir(f, 12000, pas=20)
    e.egal('la copie va au bout', x[1], '3 fichiers copi\xe9s')
    Plan(e.disque, ('SRC',), e.presse[1], ('D1',), False).appliquer()
    e.verifier('copie avec étirements')
    e.aller(f, ())
    e.aller(f, ('D2',))
    e.agir(f, 'Coller', 'clavier')
    x = e.finir(f, 600)
    e.exiger('question « existe déjà »', x[0] == 'question', x)
    etirer(e, f, 600, 500)
    x = e.etat(f)
    e.ok('étirée pendant une question : la question est toujours là', x[0] == 'question' and x[1].startswith('1 fichier existe'), x)
    e.verifier('pendant la question : rien n\'a changé')
    e.repondre(f, 'Passer')
    x = e.finir(f, 12000, pas=20)
    plan = Plan(e.disque, ('SRC',), sorted(src), ('D2',), False)
    att = plan.appliquer('Passer')
    e.egal('message', x[1], att)
    e.verifier('après Passer')
    e.aller(f, ())
    e.aller(f, ('D1',))
    e.ctrl('a')
    e.agir(f, 'Suppr.', 'clavier')
    x = e.finir(f, 300)
    e.exiger('question de suppression', x[0] == 'question', x)
    etirer(e, f, 440, 380)
    e.repondre(f, 'Annuler')
    e.finir(f, 300)
    e.verifier('annulé après étirement')


class Hasard:
    """Des opérations tirées au hasard, dans /T, contre le modèle."""
    NOMS = ['A.TXT', 'B.TXT', 'C.BIN', 'D', 'E', 'LONGNOM1.TXT', 'F']

    def __init__(self, e, f, rng):
        self.e, self.f, self.rng = e, f, rng
        self.compte = {}

    def dossiers(self):
        d = noeud(self.e.disque, ('T',))
        return [('T',)] + [('T',) + p for p, v in a_plat(d).items() if v is None and len(p) <= 3]

    def un_dossier(self, non_vide=True):
        c = [p for p in self.dossiers() if noeud(self.e.disque, p) or not non_vide]
        return self.rng.choice(c) if c else ('T',)

    def choix(self, d):
        noms = tri(noeud(self.e.disque, d))
        return self.rng.sample(noms, min(len(noms), self.rng.choice((1, 1, 1, 2, 3))))

    def une(self):
        e, f, rng = self.e, self.f, self.rng
        n_total = len(a_plat(noeud(e.disque, ('T',))))
        ops = ['copier', 'copier', 'deplacer', 'deplacer', 'supprimer', 'renommer', 'dossier', 'glisser']
        if n_total > 30:
            ops += ['supprimer'] * 8
        if n_total < 6:
            ops = ['copier', 'dossier', 'dossier']
        op = rng.choice(ops)
        par = rng.choice(('souris', 'clavier'))
        src = self.un_dossier(non_vide=op != 'dossier')
        e.aller(f, src)
        ici = noeud(e.disque, src)
        if not ici and op != 'dossier':
            op = 'dossier'
        self.compte[op] = self.compte.get(op, 0) + 1
        if op in ('copier', 'deplacer'):
            noms = self.choix(src)
            dst = src if rng.random() < 0.2 else self.un_dossier(non_vide=False)
            mode = rng.choice(('Remplacer', 'Passer', 'Annuler'))
            print('   . %s %s de /%s vers /%s (%s, %s)' % (op, noms, '/'.join(src), '/'.join(dst), mode, par), flush=True)
            e.retenir(f, noms, couper=op == 'deplacer', par=par)
            e.aller(f, dst)
            e.coller(f, mode, par=par)
        elif op == 'supprimer':
            noms = self.choix(src)
            rep = 'Supprimer' if rng.random() < 0.8 else 'Annuler'
            print('   . supprimer %s dans /%s (%s, %s)' % (noms, '/'.join(src), rep, par), flush=True)
            e.supprimer(f, noms, rep, par=par)
        elif op == 'renommer':
            ancien = rng.choice(tri(ici))
            neuf = rng.choice(self.NOMS + ['Z%d.TXT' % rng.randrange(5)])
            if neuf == ancien:
                return
            att = '%s : existe d\xe9j\xe0' % neuf if neuf in ici else None
            print('   . renommer %s en %s dans /%s' % (ancien, neuf, '/'.join(src)), flush=True)
            e.renommer(f, ancien, neuf, par=par, attendu=att)
        elif op == 'dossier':
            if len(src) > 3:
                return
            neuf = rng.choice(['D', 'E', 'G%d' % rng.randrange(20)])
            att = '%s : existe d\xe9j\xe0' % neuf if neuf in ici else None
            print('   . nouveau dossier %s dans /%s' % (neuf, '/'.join(src)), flush=True)
            e.nouveau_dossier(f, neuf, par=par, attendu=att)
        else:
            dirs = [n for n in tri(ici) if isinstance(ici[n], dict)]
            cibles = dirs + (['^'] if len(src) > 1 else [])
            if not cibles:
                return
            cible = rng.choice(cibles)
            autres = [n for n in tri(ici) if n != cible]
            if not autres:
                return
            nom = rng.choice(autres)
            ctrl = rng.random() < 0.4
            e.molette(f, 127)
            visibles = [l.nom for l in e.lignes(f)]
            if nom not in visibles or (cible != '^' and cible not in visibles):
                return
            dst = src[:-1] if cible == '^' else src + (cible,)
            mode = rng.choice(('Remplacer', 'Passer', 'Annuler'))
            print('   . glisser %s de /%s sur %s (%s)' % (nom, '/'.join(src), cible, 'copie' if ctrl else 'déplacement'), flush=True)
            e.clic_ligne(f, nom)
            if cible == '^':
                e.glisser(f, nom, vers=(11, 10), ctrl=ctrl)
            else:
                e.glisser(f, nom, vers_nom=cible, ctrl=ctrl)
            e.apres_glisser(f, [nom], dst, ctrl=ctrl, mode=mode)


def hasard(i, n=25):
    graine = (GRAINE if GRAINE is not None else 3400) + i
    e = Essai('G30_%02d' % i)
    print('   graine %d (%d opérations)' % (graine, n))
    rng = random.Random(graine)
    t = {}
    for nom in Hasard.NOMS:
        if '.' in nom:
            t[nom] = octets(rng.choice((0, 1, 511, 512, 513, 3000, 9000)), rng.randrange(1000))
        else:
            t[nom] = {m: octets(rng.randrange(1, 600), rng.randrange(1000)) for m in rng.sample(['A.TXT', 'B.TXT', 'C.BIN', 'G.DAT'], 2)}
    f = ouvrir_t(e, t)
    h = Hasard(e, f, rng)
    for k in range(n):
        h.une()
        if e.res.count(False) > 4:
            raise Abandon('trop d\'échecs : arrêt à l\'opération %d (graine %d, --graine %d)' % (k, graine, graine - i))
    print('   opérations : %s' % h.compte)


def _hasard(i):
    def f():
        hasard(i)
    f.__name__ = 'G30_%02d_hasard' % i
    f.__doc__ = '§6 : 25 opérations au hasard contre le modèle (lot %d sur 12, soit 300).' % i
    return f


_prog_src = None


def programme(marque):
    """Un faux programme : écrit « @OUV MARQUE dossier_courant arguments » et finit."""
    global _prog_src
    if _prog_src is None:
        os.makedirs(P.GEN, exist_ok=True)
        src = os.path.join(P.GEN, 'OUVF.c')
        with open(src, 'w') as fh:
            fh.write('#include "tnoyau.h"\nstruct n2 { int s1[37]; int (*arg)(); int s2[16]; int (*cwd)(); };\nchar d[72]; char a[72];\n'
                     'int main() { struct n2 *n; n = (struct n2 *)0x1040; d[0] = 0; a[0] = 0; n->cwd(d, 70); n->arg(a, 70); '
                     'pc(10); pc(\'@\'); ps("OUV "); ps("QZQZQZQZ"); pc(\' \'); ps(d); pc(\' \'); ps(a); pc(10); return 0; }\n')
        o = os.path.join(ICI, '..', 'os')
        for cmd in ([P.CC, '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(o, 'irx_depart.s'), '-I', o, '-I', os.path.join(P.IRCH, 'lib'), src],
                    [P.AS, '-I', o, src[:-2] + '.s', src[:-2] + '.IRX']):
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=P.IRCH)
            if r.returncode or 'rreur' in r.stdout + r.stderr:
                raise RuntimeError('%s : %s%s (sh outils/faire.sh a-t-il été fait ?)' % (cmd[0], r.stdout, r.stderr))
        with open(src[:-2] + '.IRX', 'rb') as fh:
            _prog_src = fh.read()
    motif = b''.join(bytes((0, ord(c))) for c in 'QZQZQZQZ')
    assert _prog_src.count(motif) == 1
    return _prog_src.replace(motif, b''.join(bytes((0, ord(c))) for c in marque.ljust(8, '\0')))


SCENARIOS = [G01_affichage, G02_selection, G03_navigation, G05_copier, G06_deplacer, G07_renommer, G07b_curseur, G08_nouveau, G09_supprimer, G10_remplacer,
             G11_glisser, G12_refus, G13_proteges, G14_huit_niveaux, G15_quatre_cents, G16_deux_mo, G17a_echap_copie, G17b_echap_copie,
             G17c_bouton_arreter, G17d_echap_remplacer, G18a_arret_suppression, G18b_arret_deplacement, G19a_carte_pleine, G19b_remplacer_echoue,
             G19c_pleine_dossiers, G19d_fragmentee, G20a_retrait_copie, G20b_retrait_suppr_depl, G20c_retrait_remplacer, G20d_dossier_plein, G21a_eteindre, G21b_fermer,
             G22_bureau_vivant, G23a_deux_fenetres, G23b_retenu_change, G24_terminal_editeur, G24b_occupe, G24c_cache, G25_ouvrir,
             G26_ouvrir_absents, G27_etirer, G28_etirer_pendant] + [_hasard(i) for i in range(1, 13)]


def main():
    global NOYAU, APPS, GRAINE, FAUTE
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau')
    ap.add_argument('--apps')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--graine', type=int)
    ap.add_argument('--faute', choices=('copie', 'tilde', 'passer', 'message', 'suppr'))
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        for s in SCENARIOS:
            print('%-28s %s' % (s.__name__, (s.__doc__ or '').split('\n')[0]))
        return 0
    if not a.noyau or not a.apps:
        ap.error('--noyau et --apps sont nécessaires')
    NOYAU, APPS, GRAINE, FAUTE = os.path.abspath(a.noyau), os.path.abspath(a.apps), a.graine, a.faute
    manque = [n for n in ('FICHIERS.IRX', 'FICHIERS.BK2') if not os.path.exists(os.path.join(APPS, n))]
    if manque or not os.path.exists(NOYAU):
        print('ECHEC %s absent de %s : le gestionnaire de fichiers n\'est pas fabriqué (sh os/faire.sh) ; aucun scénario n\'est lancé.'
              % (', '.join(manque) or os.path.basename(NOYAU), APPS if manque else os.path.dirname(NOYAU)))
        return 1
    choisis = [s for s in SCENARIOS if not a.noms or any(s.__name__.startswith(n) for n in a.noms)]
    if not choisis:
        print('aucun scénario ne correspond')
        return 1
    rates = 0
    for s in choisis:
        print('== %s' % s.__name__, flush=True)
        t0 = time.time()
        del CREES[:]
        try:
            s()
        except Abandon as ex:
            CREES[-1].ok('scénario abandonné', False, ex)
        except Exception:      # noqa: BLE001
            print('   ECHEC exception : %s' % traceback.format_exc()[-1500:], flush=True)
            if CREES:
                CREES[-1].photo()
            rates += 1
        for e in CREES:
            e.fin()
            rates += not all(e.res) or not e.res
        print('== %s : %.0f s' % (s.__name__, time.time() - t0), flush=True)
    return 1 if rates else 0


if __name__ == '__main__':
    sys.exit(main())
