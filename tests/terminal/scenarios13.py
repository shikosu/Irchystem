#!/usr/bin/env python3
"""scenarios13.py : les bancs S112 à S126 du rapport 18 (rapports/18_carte_pleine.md : la carte pleine sans gel, version 0x0D01), écrits d'après le CONTRAT seul.
    S112 version(), la fonction 60 : mêmes résultats que l'op 9
    S113 les temps du §6 sur une carte comme celle de Téo (7,9 Go, clusters de 4 Ko) : refus
    S114 les temps du §6 : la 1re écriture qui tient, la place libre au bout ; 1 ms par secteur au plus
    S115 clusters libres éparpillés ; un seul au tout début, un seul à la toute fin
    S116 les clusters rendus sont trouvés tout de suite ; compte nul : refus sans lire la FAT
    S117 carte pleine puis rm, remplacement par plus petit, mkdir, dossier plein (petits et gros clusters)
    S118 le noyau ne refuse JAMAIS une écriture qui tient : au cluster près, dans la fin d'un cluster, fichiers vides
    S119 le compte gardé en mémoire trompé par ce que le noyau ne voit pas : ops 5 et 10, programme d'avant, outil(), plein()
    S120 cc et as au milieu
    S121 programme tué, ou fini, au milieu d'une écriture
    S122 microSD changée : éteindre puis S1 ; retirée puis remise
    S123 suites tirées au hasard, comparées à un modèle
    S124 la montre
    S125 carte presque vide : cp d'un fichier de 256 Ko pas plus lent (5 % au plus) ; FSInfo menteur ; coupure au milieu
    S126 le Terminal sur la carte de Téo pleine : cp, > , >>, df

    python3 scenarios13.py [--noyau IRCHYS.IMX] [--apps DIR] [--reference DIR] [S112 | S119a ...]

Le pilote c/PLEINE.c reçoit ses ordres par l'UART et écrit lui-même par l'op 9 (programme d'avant), par la fonction 60 ou par la libc. La carte est relue en Python
directement dans les secteurs de l'émulateur (FAT, dossiers, chaînes, contenu), puis par fsck.fat -n sur un clone. Les temps sont des cycles / 25,2 MHz.
--reference : le dossier build/os du noyau d'avant (0x0C02) pour S125 ; sinon les temps de référence écrits ici."""
import argparse
import inspect
import math
import os
import random
import struct
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
sys.path.insert(0, ICI)
sys.path.append(os.path.join(ICI, '..', 'os'))

import numpy as np

import scenarios8t as T
import scenarios8e as E8
import scenarios8 as S8
import sdcard8 as SD8
import progs8 as P8
import banc as BA
import ecran as EC

B8 = S8.B8
SEC = B8.SEC                                       # 25 200 000
SORTIE = os.path.join(ICI, 'sortie', 's13')
OPTS = dict(apps=None, noyau=None, ref=None)
E_FULLD, E_FULLC = 0x1004, 0x1005
VERSION = 0x0F01
FAITS = []

# nom : (secteurs par cluster, Mo)
CARTES = dict(petit=(1, 40), gros=(64, 2200), teo=(8, 7600))


def motif(taille, graine):
    """Les octets qu'écrit PLEINE.c (W ... taille graine)."""
    k = np.arange(taille, dtype=np.int64)
    bas, haut = k & 0xFFFF, k >> 16
    return ((graine * 31 + bas * 7 + (bas >> 8) * 13 + haut * 5) & 255).astype(np.uint8).tobytes()


# ====================================================================================================== la carte, relue dans les secteurs
class Fat:
    """FAT32 lue par `secteur(lba)` (l'image seule, ou la carte de l'émulateur avec ce qui y a été écrit)."""

    def __init__(s, secteur):
        s.sec = secteur
        b = secteur(0)
        s.spc = b[13]
        s.res, = struct.unpack_from('<H', b, 14)
        s.nfat = b[16]
        s.total, = struct.unpack_from('<I', b, 32)
        s.fl, = struct.unpack_from('<I', b, 36)
        s.root, = struct.unpack_from('<I', b, 44)
        s.fsi, = struct.unpack_from('<H', b, 48)
        s.data = s.res + s.nfat * s.fl
        s.n = (s.total - s.data) // s.spc
        s.cl = s.spc * 512
        s.fats = [np.frombuffer(b''.join(secteur(s.res + k * s.fl + i) for i in range(s.fl)), '<u4') & 0x0FFFFFFF for k in range(s.nfat)]
        s.fat = s.fats[0]

    def libres(s):
        return int((s.fat[2:s.n + 2] == 0).sum())

    def chaine(s, c):
        out = []
        while 2 <= c < 0x0FFFFFF8:
            out.append(c)
            c = int(s.fat[c])
            if len(out) > s.n:
                raise ValueError('boucle')
        return out

    def cluster(s, c):
        return b''.join(s.sec(s.data + (c - 2) * s.spc + i) for i in range(s.spc))

    def entrees(s, c):
        """[(nom, attribut, premier cluster, taille)] du dossier qui commence au cluster c (sans . ni .., ni l'étiquette, ni les noms longs)."""
        out = []
        for k in s.chaine(c):
            b = s.cluster(k)
            for i in range(0, len(b), 32):
                e = b[i:i + 32]
                if e[0] == 0:
                    return out
                if e[0] == 0xE5 or e[11] & 0x08 or e[0] == 0x2E:
                    continue
                base, ext = e[0:8].decode('latin-1').rstrip(), e[8:11].decode('latin-1').rstrip()
                c0 = struct.unpack_from('<H', e, 26)[0] | struct.unpack_from('<H', e, 20)[0] << 16
                out.append((base + ('.' + ext if ext else ''), e[11], c0, struct.unpack_from('<I', e, 28)[0]))
        return out

    def arbre(s):
        """{chemin: ('d', chaîne) | ('f', chaîne, taille)} et les chemins en double."""
        res, doubles = {'': ('d', s.chaine(s.root))}, []

        def dossier(c, pre):
            for nom, att, c0, taille in s.entrees(c):
                p = pre + nom
                if p in res:
                    doubles.append(p)
                if att & 0x10:
                    res[p] = ('d', s.chaine(c0))
                    dossier(c0, p + '/')
                else:
                    res[p] = ('f', s.chaine(c0) if c0 else [], taille)
        dossier(s.root, '')
        return res, doubles

    def contenu(s, ent):
        _, ch, taille = ent
        return b''.join(s.cluster(c) for c in ch)[:taille]


def remplir(img, libres, garder=()):
    """Écrit dans la FAT de `img` des fichiers PLEINn.BIN (données laissées creuses) qui prennent tous les clusters libres sauf ceux de `libres` (des numéros).
    Rend les clusters de chaque fichier. `garder` : sans effet."""
    f = open(img, 'r+b')

    def sec(lba):
        f.seek(lba * 512)
        return f.read(512)
    g = Fat(sec)
    fat = np.array(g.fat)
    pris = np.setdiff1d(np.nonzero(fat[2:g.n + 2] == 0)[0] + 2, np.array(sorted(libres), dtype=np.int64))
    racine = g.chaine(g.root)
    f.seek((g.data + (racine[-1] - 2) * g.spc) * 512)
    b = f.read(g.cl)
    if sum(1 for i in range(0, g.cl, 32) if b[i] == 0) < 2:       # la racine est (presque) pleine : un cluster de plus
        c, pris = int(pris[0]), pris[1:]
        fat[racine[-1]] = c
        fat[c] = 0x0FFFFFFF
        f.seek((g.data + (c - 2) * g.spc) * 512)
        f.write(bytes(g.cl))
        racine.append(c)
    maxi = 0xFFFFFFFF // g.cl
    entrees, chaines = [], {}
    for k in range(0, len(pris), maxi):
        bloc = pris[k:k + maxi]
        fat[bloc[:-1]] = bloc[1:]
        fat[bloc[-1]] = 0x0FFFFFFF
        nom = 'PLEIN%d.BIN' % len(entrees)
        chaines[nom] = bloc
        entrees.append((nom, int(bloc[0]), len(bloc) * g.cl))
    for k in range(g.nfat):
        f.seek((g.res + k * g.fl) * 512)
        f.write(fat.astype('<u4').tobytes())
    places = []
    for c in racine:
        o = (g.data + (c - 2) * g.spc) * 512
        f.seek(o)
        b = f.read(g.cl)
        places += [o + i for i in range(0, g.cl, 32) if b[i] == 0]
    if len(entrees) > len(places):
        raise RuntimeError('racine trop petite pour les fichiers de remplissage')
    for (nom, c0, taille), o in zip(entrees, places):
        e = bytearray(32)
        base, ext = nom.split('.')
        e[0:11] = (base.ljust(8) + ext).encode()
        e[11] = 0x20
        struct.pack_into('<H', e, 20, c0 >> 16)
        struct.pack_into('<H', e, 26, c0 & 0xFFFF)
        struct.pack_into('<I', e, 28, taille)
        f.seek(o)
        f.write(e)
    fsinfo(f, g, 0xFFFFFFFF, 0xFFFFFFFF)
    f.close()
    return chaines


def fsinfo(f, g, libres, suivant):
    for s in (g.fsi, g.fsi + 6):
        f.seek(s * 512 + 488)
        f.write(struct.pack('<II', libres, suivant))


def fabriquer(nom, sorte='petit', libres=None, fichiers=(), terminal=False):
    """Une carte : le noyau, PLEINE.IRX en Api=, OTE.IMX, /BIN/CP.IRX, `fichiers` ([(nom, octets)] ou [(nom, None)] : un dossier).
    `libres` : None (carte presque vide) ; un entier n : les n derniers clusters libres ; une fonction(premiers libres triés) -> ensemble des clusters à laisser libres.
    Rend (chemin, chaînes de remplissage)."""
    spc, mo = CARTES[sorte]
    apps = OPTS['apps']
    lire = lambda p: open(p, 'rb').read()
    ent = [('f', 'IRCHYS.IMX', lire(OPTS['noyau']))]
    if terminal:
        ent += [('f', 'DEMARRE.TXT', b'Terminal=TERMINAL.IRX\r\n'), ('f', 'TERMINAL.IRX', lire(os.path.join(apps, 'TERMINAL.IRX')))]
        if os.path.exists(os.path.join(apps, 'TERMINAL.BK2')):
            ent.append(('f', 'TERMINAL.BK2', lire(os.path.join(apps, 'TERMINAL.BK2'))))
    else:
        ent += [('f', 'DEMARRE.TXT', b'Api=PLEINE.IRX\r\n'), ('f', 'PLEINE.IRX', lire(os.path.join(P8.GEN, 'PLEINE.IRX'))), ('f', 'OTE.IMX', lire(os.path.join(P8.GEN, 'OTE.IMX'))),
                ('f', 'RIEN.IMX', lire(os.path.join(P8.GEN, 'RIEN.IMX'))), ('f', 'OUVERT.IMX', lire(os.path.join(P8.GEN, 'OUVERT.IMX')))]
    ent += [('d', 'BIN'), ('f', 'BIN/CP.IRX', lire(os.path.join(apps, 'BIN', 'CP.IRX')))]
    if terminal:
        ent += [('f', 'BIN/' + n, lire(os.path.join(apps, 'BIN', n))) for n in ('DF.IRX', 'RM.IRX', 'MKDIR.IRX', 'WC.IRX')]
    for n, d in fichiers:
        ent.append(('d', n) if d is None else ('f', n, d))
    os.makedirs(SORTIE, exist_ok=True)
    img = os.path.join(SORTIE, nom + '.img')
    SD8.creer(img, ent, spc=spc, size_mb=mo)
    chaines = {}
    if libres is not None:
        with open(img, 'rb') as f:
            def sec(lba):
                f.seek(lba * 512)
                return f.read(512)
            g = Fat(sec)
            tous = (np.nonzero(g.fat[2:g.n + 2] == 0)[0] + 2)
        if callable(libres):
            lib = set(int(c) for c in libres(tous))
        else:
            lib = set(int(c) for c in tous[len(tous) - libres:]) if libres else set()
        chaines = remplir(img, lib)
    return img, chaines


def cc_systeme():
    """Les fichiers dont CC.IMX et AS.IMX ont besoin à la racine."""
    out = [('CC.IMX', open(os.path.join(IRCH, 'build', 'cc_im1.imx'), 'rb').read()), ('AS.IMX', open(os.path.join(IRCH, 'build', 'as_im1.imx'), 'rb').read())]
    for f in sorted(os.listdir(os.path.join(IRCH, 'lib'))):
        p = os.path.join(IRCH, 'lib', f)
        if os.path.isfile(p):
            out.append((f.upper(), open(p, 'rb').read()))
    return out


# ====================================================================================================== le banc
class R:
    """La réponse à un ordre : mots, secondes, secteurs de FAT lus/écrits."""

    def __init__(s, mots, t, rf, wf, x):
        s.mots, s.t, s.rf, s.wf = mots, t, rf, wf
        s.__dict__.update(x)

    def __repr__(s):
        return '%s en %.3f s, %d secteurs de FAT lus' % (' '.join(s.mots) if s.mots else None, s.t, s.rf)


class E13:
    def __init__(s, nom, sorte='petit', libres=None, fichiers=(), img=None, chaines=None):
        s.nom, s.res, s.notes, s.t0 = nom, [], [], time.time()
        if img is None:
            img, chaines = fabriquer(nom, sorte, libres, fichiers)
        s.img, s.chaines = img, chaines or {}
        s.banc = B8.Banc8(img)
        s.clones = []
        FAITS.append(s)
        g = s.fat()
        s.cl, s.spc = g.cl, g.spc
        a, _ = g.arbre()
        s.systeme = dict(a)                        # ce que la carte avait au départ
        s.contenus = {p: g.contenu(v) for p, v in a.items() if v[0] == 'f' and not p.startswith('PLEIN')}
        s.m = {}                                   # le modèle : {chemin: octets | None (dossier)} de ce que les essais ont changé
        s.otes = set()                             # ce qu'ils ont supprimé

    # ---------------------------------------------------------------- notes
    def ok(s, titre, cond, detail=''):
        s.res.append((bool(cond), titre, detail))
        print('   %s %s%s' % ('OK   ' if cond else 'ÉCHEC', titre, '' if cond else ' : %s' % detail), flush=True)
        return bool(cond)

    def egal(s, titre, a, b):
        return s.ok(titre, a == b, 'obtenu %r, attendu %r' % (a if len(repr(a)) < 200 else repr(a)[:200], b if len(repr(b)) < 200 else repr(b)[:200]))

    def note(s, t):
        s.notes.append(t)
        print('   note : %s' % t, flush=True)

    def jeter(s):
        for p in [s.img, s.img + '.fin'] + s.clones:
            try:
                os.remove(p)
            except OSError:
                pass

    # ---------------------------------------------------------------- la carte
    def fat(s):
        card = getattr(s, 'banc', None) and s.banc.card
        if card:
            return Fat(card.sector)
        with open(s.img, 'rb') as f:
            def sec(lba):
                f.seek(lba * 512)
                return f.read(512)
            return Fat(sec)

    def libres(s):
        return s.fat().libres()

    # ---------------------------------------------------------------- démarrage, ordres
    def boot(s):
        b = s.banc
        b.souris(0, 0, 0)
        b.images(1)
        b.demarrer(max_images=900)
        for _ in range(400):
            if ['P', 'OUVERT'] in b.messages():
                break
            b.images(2)
        if ['P', 'OUVERT'] not in b.messages():
            s.ok('le noyau démarre et PLEINE.IRX ouvre sa fenêtre', False, b.uart()[-300:])
            raise S8.Bloque('PLEINE ne s\'ouvre pas')
        b.images(20)
        return s

    def c(s, ligne, max_s=400, chaque=None):
        """Envoie un ordre ; rend R. chaque(k, t) : appelé après chaque image (k = rang, t = secondes depuis l'envoi)."""
        b = s.banc
        g_res, g_data = getattr(s, '_zone', None) or s.zone_fat()
        nm = len(b.messages())
        nl = len(b.card.log)
        c0 = b.cpu.cycles
        b.cpu.uart_rx.extend(ligne.encode('latin-1') + b'\r')
        k = 0
        while True:
            b.images(1)
            k += 1
            t = (b.cpu.cycles - c0) / SEC
            if chaque:
                chaque(k, t)
            m = b.messages()[nm:]
            if ['P', 'OK'] in m:
                break
            if t > max_s:
                s.ok('réponse à « %s » en moins de %d s' % (ligne, max_s), False, 'UART %r' % b.uart()[-300:])
                raise S8.Bloque('pas de réponse à %s' % ligne)
        log = b.card.log[nl:]
        rf = sum(1 for sens, lba in log if sens == 'r' and g_res <= lba < g_data)
        wf = sum(1 for sens, lba in log if sens == 'w' and g_res <= lba < g_data)
        mots = next((x[1:] for x in m if x[0] == 'P' and x[1] != 'OK'), None)
        return R(mots, t, rf, wf, dict(log=log, messages=m))

    def zone_fat(s):
        with open(s.img, 'rb') as f:
            b = f.read(512)
        res, = struct.unpack_from('<H', b, 14)
        fl, = struct.unpack_from('<I', b, 36)
        s._zone = (res, res + b[16] * fl)
        return s._zone

    # ---------------------------------------------------------------- les opérations, avec le modèle
    def w(s, nom, taille, mode=1, cr=1, graine=None, morceau=1024, max_s=400, chaque=None, ordre='W'):
        """Écrit un fichier. r.reussi ; r.code (0, E_FULLC, E_FULLD ou autre) ; le modèle n'est changé que si tout a réussi."""
        graine = random.randrange(250) if graine is None else graine
        tete = 'W %d %d' % (mode, cr) if ordre == 'W' else 'Q %d' % mode
        r = s.c('%s %s %d %d %d %d' % (tete, nom, taille >> 16, taille & 0xFFFF, graine, morceau), max_s=max_s, chaque=chaque)
        rc, rw, _, _, rf, u60 = (int(x) for x in r.mots[1:7])
        r.rc, r.rw, r.rfer, r.par60 = rc, rw, rf, u60
        r.code = rc or rw or rf
        if mode == 2 and not rc and r.code:            # la libc ne dit que « raté » (ecrire() ou fermer() rend 0) : pas de code
            r.code = E_FULLC
        r.reussi = r.code == 0
        if r.reussi:
            s.m[nom] = motif(taille, graine)
            s.otes.discard(nom)
        return r

    def rm(s, nom, noyau=1):
        r = s.c('D %d %s' % (noyau, nom))
        r.code = int(r.mots[1])
        if r.code == 0:
            s.m.pop(nom, None)
            s.otes.add(nom)
        return r

    def mkdir(s, nom):
        r = s.c('M %s' % nom)
        r.code = int(r.mots[1])
        if r.code == 0:
            s.m[nom] = None
            s.otes.discard(nom)
        return r

    def rmdir(s, nom):
        r = s.c('R %s' % nom)
        r.code = int(r.mots[1])
        if r.code == 0:
            s.m.pop(nom, None)
            s.otes.add(nom)
        return r

    def renommer(s, a, b):
        r = s.c('N %s %s' % (a, b))
        r.code = int(r.mots[1])
        if r.code == 0:
            s.m[b] = s.m.pop(a, s.contenus.get(a))
            s.otes.add(a)
            s.otes.discard(b)
        return r

    def ote(s, nom='OTE.BIN', ordre='O'):
        """outil()/plein() d'OTE.IMX : supprime OTE.BIN par le moniteur, sans passer par le noyau."""
        r = s.c('%s OTE.IMX' % ordre, max_s=120)
        s.banc.images(30)
        r.code = int(r.mots[1])
        s.m.pop(nom, None)
        s.otes.add(nom)
        return r

    def clusters(s, taille):
        return -(-taille // s.cl)

    def passe(s, titre, r):
        return s.ok('%s : réussit' % titre, r.reussi, 'code 0x%X (%r) ; %d clusters libres ensuite' % (r.code, r, s.libres()))

    def refus(s, titre, r, codes=(E_FULLC, -7)):
        return s.ok('%s : « carte pleine »' % titre, r.code in codes, 'code 0x%X (%r)' % (r.code, r))

    # ---------------------------------------------------------------- la vérification
    def sain(s, titre, fsck=True, fsinfo_vrai=True):
        """Le modèle = la carte (contenus, dossiers), les fichiers non touchés intacts, FAT égales, aucun cluster perdu ni partagé, rien écrit dans un cluster de remplissage, fsck."""
        b = s.banc
        b.images(3)
        g = s.fat()
        pb = []
        try:
            a, doubles = g.arbre()
        except ValueError as ex:
            return s.ok('%s : carte saine' % titre, False, 'chaîne en boucle (%s)' % ex)
        if doubles:
            pb.append('noms en double %s' % doubles[:4])
        if any((f != g.fat).any() for f in g.fats[1:]):
            d = np.nonzero(g.fats[1] != g.fat)[0]
            pb.append('les copies de la FAT diffèrent (%d entrées, à partir de %d)' % (len(d), d[0]))
        vus = np.zeros(g.n + 2, dtype=np.uint8)
        for p, v in a.items():
            ch = v[1]
            if p.startswith('PLEIN') and p in s.chaines:
                if not np.array_equal(np.array(ch), s.chaines[p]):
                    pb.append('la chaîne de %s a changé' % p)
            np.add.at(vus, np.array(ch, dtype=np.int64), 1)
            if v[0] == 'f' and not p.startswith('PLEIN') and len(ch) != -(-v[2] // g.cl) and not (v[2] == 0 and len(ch) <= 1):
                pb.append('%s : %d octets mais %d clusters' % (p, v[2], len(ch)))
        if (vus > 1).any():
            pb.append('clusters partagés %s' % np.nonzero(vus > 1)[0][:6].tolist())
        alloue = g.fat[:g.n + 2] != 0
        alloue[:2] = False
        perdus = np.nonzero(alloue & (vus == 0))[0]
        if len(perdus):
            pb.append('%d clusters perdus %s' % (len(perdus), perdus[:6].tolist()))
        libres_pris = np.nonzero(~alloue & (vus > 0))[0]
        if len(libres_pris):
            pb.append('clusters d\'un fichier marqués libres %s' % libres_pris[:6].tolist())
        attendu = {p: (None if v[0] == 'd' else s.contenus.get(p, 'plein')) for p, v in s.systeme.items() if p}
        for p in s.otes:
            attendu.pop(p, None)
        attendu.update(s.m)
        if set(a) - {''} != set(attendu):
            pb.append('en trop %s, manque %s' % (sorted(set(a) - {''} - set(attendu))[:6], sorted(set(attendu) - set(a))[:6]))
        for p, d in attendu.items():
            if p not in a or isinstance(d, str):
                continue
            if d is None:
                if a[p][0] != 'd':
                    pb.append('%s n\'est pas un dossier' % p)
            elif a[p][0] != 'f' or a[p][2] != len(d) or g.contenu(a[p]) != d:
                pb.append('%s : contenu faux (%s octets au lieu de %d)' % (p, a[p][2] if a[p][0] == 'f' else 'dossier', len(d)))
        if s.chaines:
            tout = np.concatenate(list(s.chaines.values()))
            prise = np.zeros(g.n + 2, dtype=bool)
            prise[tout] = True
            ecrit = {(lba - g.data) // g.spc + 2 for lba in b.card.sectors if g.data <= lba < g.data + g.n * g.spc}
            mal = [c for c in ecrit if prise[c]]
            if mal:
                pb.append('écrit dans des clusters pris par PLEINn.BIN : %s' % mal[:6])
        o = b.card.sector(g.fsi)
        fc, = struct.unpack_from('<I', o, 488)
        if fsinfo_vrai and fc != 0xFFFFFFFF and fc != g.libres():
            pb.append('FSInfo : %d libres annoncés, %d vrais' % (fc, g.libres()))
        ok = s.ok('%s : contenu = modèle, FAT égales, aucun cluster perdu ni partagé, rien écrit dans un cluster pris' % titre, not pb, ' ; '.join(pb)[:600])
        if fsck:
            ch = s.clone()
            rc, txt = SD8.fsck(ch)
            txt = ' | '.join(l for l in txt.split('\n') if l.strip())
            bon = rc == 0 and 'Orphan' not in txt and 'Reclaim' not in txt and 'differ' not in txt
            s.ok('%s : fsck.fat -n propre' % titre, bon, 'code %d : %s' % (rc, txt[:400]))
            os.remove(ch)
        return ok

    def clone(s):
        """Un fichier image de la carte maintenant : clone creux (cp -c) + les secteurs écrits."""
        ch = s.img + '.%d.fin' % len(s.clones)
        s.clones.append(ch)
        if os.path.exists(ch):
            os.remove(ch)
        subprocess.run(['cp', '-c', s.img, ch], check=True)
        with open(ch, 'r+b') as f:
            for lba, sec in s.banc.card.sectors.items():
                f.seek(lba * 512)
                f.write(sec)
        return ch

    # ---------------------------------------------------------------- le pointeur
    def vers(s, x, y):
        b = s.banc
        b.bouger(-1400, -800)
        b.bouger(x, y)
        b.images(6)


def eparpilles(n):
    """n clusters libres répartis du début à la fin."""
    return lambda t: [t[int(k * (len(t) - 1) / max(1, n - 1))] for k in range(n)]


# ====================================================================================================== S112
def S112(noyau):
    """S112 : version() = 0x0F01, entrée 60 ; la fonction 60 écrit comme l'op 9 (petits et gros clusters)."""
    for sorte in ('petit', 'gros'):
        e = E13('S112' + sorte, sorte).boot()
        r = e.c('V')
        e.egal('%s : version() = 0x0F01' % sorte, int(r.mots[1], 16), VERSION)
        e.ok('%s : l\'entrée 60 de la table n\'est pas vide' % sorte, int(r.mots[2], 16) != 0, r.mots[2])
        for k, (taille, morceau) in enumerate([(1, 1), (511, 100), (512, 512), (513, 256), (e.cl, 1024), (e.cl + 1, 333), (3 * e.cl + 700, 1024), (0, 1024), (70000, 1024)]):
            for mode in (0, 1, 2):
                if taille > 40000 and mode == 2:
                    continue
                r = e.w('F%d%d.BIN' % (mode, k), taille, mode=mode, morceau=morceau)
                e.ok('%s : %d octets par morceaux de %d, mode %d : réussit' % (sorte, taille, morceau, mode), r.reussi, repr(r))
        e.passe('%s : remplacement par la fonction 60' % sorte, e.w('F16.BIN', 100, mode=1))
        e.sain('S112 %s' % sorte)
        e.jeter()


def S112b(noyau):
    """S112 (§3) : la libc et cp d'APRÈS sur un noyau d'AVANT (--reference) gardent l'op 9 : tout marche comme avant."""
    if not OPTS['ref']:
        print('   note : sans --reference (un build/os d\'avant 0x0D01) : rien à faire')
        return
    avant = OPTS['noyau']
    OPTS['noyau'] = os.path.join(OPTS['ref'], 'IRCHYS.IMX')
    try:
        e = E13('S112b', 'petit', libres=12, fichiers=[('SRC.BIN', motif(5 * 512, 3))]).boot()
    finally:
        OPTS['noyau'] = avant
    r = e.c('V')
    e.ok('le noyau de référence est d\'avant 0x0D01', int(r.mots[1], 16) < VERSION, r.mots[1])
    e.passe('libc sur l\'ancien noyau', e.w('A.BIN', 4 * e.cl, mode=2))
    r = e.c('CP SRC.BIN COPIE.BIN')
    e.egal('cp sur l\'ancien noyau : code 0', r.mots[3], '0')
    e.m['COPIE.BIN'] = e.contenus['SRC.BIN']
    e.refus('...puis carte pleine', e.w('B.BIN', 4 * e.cl, mode=2))
    e.sain('S112b')
    e.jeter()


# ====================================================================================================== S113, S114, S115 : les temps
def une_fois(e, titre, r, maxi, secteurs=None):
    e.note('%s : %.2f s, %d secteurs de FAT lus%s' % (titre, r.t, r.rf, (' (%.2f ms par secteur)' % (1000 * r.t / r.rf)) if r.rf > 500 else ''))
    e.ok('%s : %g s au plus' % (titre, maxi), r.t <= maxi, '%.2f s' % r.t)
    if r.rf > 2000:
        e.ok('%s : 1 ms par secteur de FAT au plus' % titre, 1000 * (r.t - 0.3) / r.rf <= 1.0, '%.2f ms par secteur (%.2f s, %d secteurs)' % (1000 * r.t / r.rf, r.t, r.rf))


def S113a(noyau):
    """S113 (§6) : carte comme celle de Téo, 4 clusters libres au bout : 1er refus après le démarrage, puis les suivants (fonction 60 ; le programme cp)."""
    e = E13('S113a', 'teo', libres=4, fichiers=[('SRC.BIN', motif(10 * 4096, 7)), ('OLD.BIN', motif(2 * 4096, 8))])
    g = e.fat()
    e.note('carte : %d clusters de %d octets, %d secteurs par FAT, %d libres' % (g.n, g.cl, g.fl, g.libres()))
    e.ok('(préparation) une FAT aussi longue que celle de Téo (≥ 15 000 secteurs), clusters de 4 Ko', g.fl >= 15000 and g.cl == 4096, (g.fl, g.cl))
    e.boot()
    r = e.w('OLD.BIN', 10 * 4096, mode=1)
    e.refus('1er refus après le démarrage (10 clusters, 4 libres)', r)
    une_fois(e, '1er refus après le démarrage', r, 15)
    for k in range(2, 4):
        r = e.w('OLD.BIN', 10 * 4096, mode=1)
        e.refus('refus n° %d' % k, r)
        une_fois(e, 'refus n° %d (1 s au plus, plus l\'écriture des 4 clusters)' % k, r, 1.6)
    r = e.c('CP SRC.BIN OLD.BIN')
    e.egal('cp SRC.BIN OLD.BIN : code 1', r.mots[1:4][2], '1')
    une_fois(e, 'refus par cp (BIN/CP.IRX recompilé)', r, 1.8)
    r = e.w('NEUF.BIN', 10 * 4096, mode=1, morceau=256)
    e.refus('refus d\'un nouveau fichier, morceaux de 256', r)
    une_fois(e, 'refus d\'un nouveau fichier', r, 1.8)
    e.passe('4 clusters : ça tient', e.w('QUATRE.BIN', 4 * 4096))
    r = e.w('UN.BIN', 1)
    e.refus('plus rien : 1 octet', r)
    e.ok('compte nul : refus en 1 s au plus', r.t <= 1.0, '%.2f s' % r.t)
    e.ok('compte nul : refus sans chercher dans la FAT (§3.2 ; 4 secteurs au plus : suivre la chaîne de la racine en lit un)', r.rf <= 4, repr(r))
    r = e.mkdir('DOS')
    e.egal('compte nul : mkdir rend −7', r.code, -7)
    e.ok('...en 1 s au plus', r.t <= 1.0, '%.2f s' % r.t)
    e.sain('S113a')
    e.jeter()


def S113b(noyau):
    """S113 (§6) : 0 cluster libre dès le démarrage : 1er refus par mkdir, puis par la fonction 60, par la libc."""
    e = E13('S113b', 'teo', libres=0).boot()
    r = e.mkdir('DOS')
    e.egal('mkdir sur la carte à 0 libre : −7', r.code, -7)
    une_fois(e, '1er refus (mkdir) après le démarrage', r, 15)
    r = e.w('A.BIN', 5000, mode=1)
    e.refus('fonction 60', r)
    e.ok('refus suivant : 1 s au plus, sans chercher dans la FAT', r.t <= 1.0 and r.rf <= 4, repr(r))
    r = e.w('B.BIN', 5000, mode=2)
    e.refus('libc (recompilée)', r)
    e.ok('refus suivant par la libc : 1 s au plus', r.t <= 1.0, repr(r))
    e.sain('S113b')
    e.jeter()


def S114a(noyau):
    """S114 (§6) : la place libre au bout de la carte de Téo : 1re écriture qui tient après le démarrage (15 s au plus), puis les suivantes."""
    e = E13('S114a', 'teo', libres=2000).boot()
    r = e.w('A.BIN', 3 * 4096, mode=1)
    e.passe('1re écriture', r)
    une_fois(e, '1re écriture qui tient après le démarrage', r, 15)
    for k in range(3):
        r = e.w('B%d.BIN' % k, 5 * 4096, mode=1, morceau=512)
        e.passe('écriture suivante %d' % k, r)
        e.ok('écriture suivante : 1,5 s au plus (la recherche ne recommence pas)', r.t <= 1.5, repr(r))
    r = e.w('GROS.BIN', 300 * 4096, mode=1)
    e.passe('300 clusters', r)
    e.ok('300 clusters (1,2 Mo), la place trouvée : la FAT n\'est pas reparcourue', r.rf < 2500, repr(r))
    e.sain('S114a')
    e.jeter()


def S114b(noyau):
    """S114 (§3) : un programme d'AVANT (op 9) profite du noyau pour son premier cluster : FS_HINT est placé à la création du fichier."""
    e = E13('S114b', 'teo', libres=2000).boot()
    r = e.w('A.BIN', 4096, mode=0)
    e.passe('op 9, 1 cluster', r)
    une_fois(e, '1re écriture d\'un programme d\'avant', r, 15)
    r = e.w('B.BIN', 8 * 4096, mode=0)
    e.passe('op 9, 8 clusters', r)
    e.ok('puis 1,5 s au plus', r.t <= 1.5, repr(r))
    e.sain('S114b')
    e.jeter()


def S115a(noyau):
    """S115 : 8 clusters libres éparpillés du début à la fin de la carte de Téo, écrits par petits morceaux : réussit, 1 ms par secteur au plus, puis refus."""
    e = E13('S115a', 'teo', libres=eparpilles(8)).boot()
    r = e.w('EPARS.BIN', 8 * 4096, mode=1, morceau=300)
    e.passe('8 clusters éparpillés', r)
    une_fois(e, '8 clusters éparpillés (un parcours)', r, 17)
    r = e.w('X.BIN', 4096)
    e.refus('plus rien', r)
    e.ok('...en 15 s au plus', r.t <= 15, repr(r))
    r = e.w('X.BIN', 4096)
    e.ok('...puis en 1 s au plus, sans chercher dans la FAT', r.t <= 1.0 and r.rf <= 4, repr(r))
    e.rm('EPARS.BIN')
    r = e.w('BIS.BIN', 8 * 4096, mode=1, morceau=300)
    e.passe('après rm, les 8 reviennent', r)
    e.ok('...trouvés tout de suite (2 s au plus)', r.t <= 2.0, repr(r))
    e.sain('S115a')
    e.jeter()


def S115b(noyau):
    """S115 : un seul cluster libre au tout début, puis un seul à la toute fin."""
    for quoi, choix in (('au tout début', lambda t: [t[0]]), ('à la toute fin', lambda t: [t[-1]])):
        fich = [('TROU.BIN', b'x'), ('GARDE.BIN', b'garde\n' * 100)]
        nom = 'S115b' + quoi[-3:]
        if quoi == 'au tout début':
            img, ch = fabriquer(nom, 'teo', None, fich)
            SD8._mt('mdel', '-i', img, '::TROU.BIN')                     # le cluster de TROU.BIN, avant tous les fichiers suivants, redevient libre
            with open(img, 'rb') as f:
                def sec(lba):
                    f.seek(lba * 512)
                    return f.read(512)
                g = Fat(sec)
                premier = int(np.nonzero(g.fat[2:g.n + 2] == 0)[0][0]) + 2
            ch = remplir(img, {premier})
            e = E13(nom, img=img, chaines=ch)
            e.note('le seul cluster libre : %d sur %d' % (premier, g.n))
        else:
            e = E13(nom, 'teo', libres=choix, fichiers=fich)
        e.egal('(préparation) %s : 1 cluster libre' % quoi, e.libres(), 1)
        e.boot()
        r = e.w('A.BIN', 4096, mode=1)
        e.passe('le seul cluster libre %s' % quoi, r)
        une_fois(e, 'le seul cluster libre %s' % quoi, r, 15)
        r = e.w('B.BIN', 1)
        e.refus('%s : ensuite, plus rien' % quoi, r)
        e.ok('...15 s au plus', r.t <= 15, repr(r))
        e.rm('A.BIN')
        r = e.w('B.BIN', 4096)
        e.passe('%s : rm puis une écriture qui tient' % quoi, r)
        e.ok('...1 s au plus', r.t <= 1.0, repr(r))
        e.sain('S115b %s' % quoi)
        e.jeter()


def S116(noyau):
    """S116 (§3.2) : les clusters rendus (effacé, remplacé, abandonné, dossier enlevé) sont trouvés tout de suite, avant comme après un parcours complet."""
    fich = [('MILIEU.BIN', motif(6 * 4096, 1)), ('OLD.BIN', motif(9 * 4096, 2))]
    e = E13('S116', 'teo', libres=20, fichiers=fich).boot()
    e.passe('la place du bout est trouvée', e.w('A.BIN', 4096))
    for quoi, faire, k in (('rm d\'un fichier du début', lambda: e.rm('MILIEU.BIN'), 6),):
        r = e.w('PLEIN.DAT', 19 * 4096)
        e.passe('le reste est pris', r)
        r = e.w('X.BIN', 4096)
        e.refus('carte pleine', r)
        e.egal(quoi + ' : 0', faire().code, 0)
        r = e.w('R1.BIN', k * 4096, morceau=512)
        e.passe(quoi + ' puis %d clusters' % k, r)
        e.ok('...trouvés tout de suite (1,5 s au plus, moins de 200 secteurs de FAT lus)', r.t <= 1.5 and r.rf < 200, repr(r))
    # remplacement par plus petit
    e.rm('R1.BIN')
    e.passe('remplacement de OLD.BIN (9 clusters) par 2 clusters', e.w('OLD.BIN', 2 * 4096))
    r = e.w('R2.BIN', (6 + 7) * 4096)
    e.passe('puis les 13 clusters rendus', r)
    e.ok('...trouvés tout de suite (2 s au plus, moins de 300 secteurs de FAT lus)', r.t <= 2.0 and r.rf < 300, repr(r))
    # écriture abandonnée
    e.rm('R2.BIN')
    r = e.w('TROP.BIN', 30 * 4096)
    e.refus('écriture trop grande : abandonnée', r)
    e.ok('...1,6 s au plus', r.t <= 1.6, repr(r))
    r = e.w('R3.BIN', 13 * 4096)
    e.passe('après l\'abandon, les 13 clusters', r)
    e.ok('...trouvés tout de suite', r.t <= 2.0 and r.rf < 300, repr(r))
    # dossier enlevé
    e.rm('R3.BIN')
    e.egal('mkdir', e.mkdir('D').code, 0)
    e.passe('les 12 restants', e.w('R4.BIN', 12 * 4096))
    r = e.w('X.BIN', 4096)
    e.refus('carte pleine', r)
    e.egal('rmdir D', e.rmdir('D').code, 0)
    r = e.w('X.BIN', 4096)
    e.passe('après rmdir, 1 cluster', r)
    e.ok('...trouvé tout de suite', r.t <= 1.0 and r.rf < 100, repr(r))
    e.sain('S116')
    e.jeter()


# ====================================================================================================== S117
def S117(noyau):
    """S117 (§7) : pleine puis rm ; pleine puis remplacement par plus petit ; pleine puis mkdir ; dossier plein sur carte pleine (petits et gros clusters)."""
    for sorte in ('petit', 'gros'):
        CL = CARTES[sorte][0] * 512
        e = E13('S117' + sorte, sorte, libres=8, fichiers=[('OLD.BIN', motif(3 * CL, 3)), ('AUTRE.BIN', motif(2 * CL + 5, 4)), ('SOUS', None)]).boot()
        e.refus('%s : 9 clusters, 8 libres' % sorte, e.w('OLD.BIN', 9 * CL))
        e.sain('%s après le refus (ancien intact)' % sorte, fsck=False)
        e.passe('%s : 8 clusters' % sorte, e.w('HUIT.BIN', 8 * CL))
        for m in (0, 1, 2):
            e.refus('%s : pleine, mode %d' % (sorte, m), e.w('N%d.BIN' % m, 10, mode=m))
        e.refus('%s : pleine, remplacement d\'OLD.BIN par plus petit (le nouveau s\'écrit avant : T22)' % sorte, e.w('OLD.BIN', 100))
        e.egal('%s : pleine puis mkdir : −7' % sorte, e.mkdir('D').code, -7)
        e.egal('%s : rm AUTRE.BIN (3 clusters)' % sorte, e.rm('AUTRE.BIN').code, 0)
        e.passe('%s : puis une écriture qui tient' % sorte, e.w('TROIS.BIN', 3 * CL))
        e.refus('%s : de nouveau pleine' % sorte, e.w('X.BIN', 1))
        e.egal('%s : rm TROIS.BIN' % sorte, e.rm('TROIS.BIN').code, 0)
        e.passe('%s : pleine à 2 près, remplacement d\'OLD.BIN (3) par 1 cluster' % sorte, e.w('OLD.BIN', CL))
        e.passe('%s : puis exactement les 5 libres' % sorte, e.w('CINQ.BIN', 5 * CL))
        e.refus('%s : pas un de plus' % sorte, e.w('X.BIN', 1))
        e.egal('%s : rm CINQ.BIN' % sorte, e.rm('CINQ.BIN').code, 0)
        e.egal('%s : mkdir D' % sorte, e.mkdir('D').code, 0)
        e.passe('%s : les 4 restants' % sorte, e.w('D/QUATRE.BIN', 4 * CL))
        e.egal('%s : pleine, mkdir : −7' % sorte, e.mkdir('D/E').code, -7)
        e.egal('%s : pleine, renommer marche (rien à allouer)' % sorte, e.renommer('OLD.BIN', 'NOUV.BIN').code, 0)
        e.sain('S117 %s' % sorte)
        e.jeter()
    # la racine doit grandir : 16 entrées par cluster
    e = E13('S117dos', 'petit', libres=30).boot()
    e.egal('mkdir D', e.mkdir('D').code, 0)
    for k in range(14):                                     # D a 16 places, dont « . » et « .. »
        e.passe('fichier vide %d dans D' % k, e.w('D/V%d' % k, 0))
    e.passe('tout le reste', e.w('TOUT.BIN', e.libres() * e.cl))
    r = e.w('D/TROP', 0)
    e.refus('dossier plein sur carte pleine : créer un fichier', r, (E_FULLD, E_FULLC, -7))
    e.egal('rm D/V3', e.rm('D/V3').code, 0)
    e.passe('la place libérée dans le dossier sert sans cluster de plus', e.w('D/NEUF', 0))
    e.egal('rm TOUT.BIN', e.rm('TOUT.BIN').code, 0)
    for k in range(20):
        e.passe('le dossier grandit (%d)' % k, e.w('D/W%d' % k, 10 if k % 3 == 0 else 0))
    e.sain('S117 dossier')
    e.jeter()


# ====================================================================================================== S118 : jamais un refus à tort
def S118a(noyau):
    """S118 : au cluster près, par morceaux de toutes les tailles : les morceaux qui tiennent dans la fin d'un cluster passent même quand il ne reste aucun cluster libre."""
    for sorte, plan in (('petit', [(1, 100), (1, 1), (3, 77), (5, 512), (6, 1000), (4, 1024)]), ('gros', [(1, 100), (1, 1024), (3, 1000), (2, 511)])):
        e = E13('S118a' + sorte, sorte, libres=6).boot()
        e.refus('%s : d\'abord un refus (le noyau sait alors)' % sorte, e.w('TROP.BIN', 7 * e.cl))
        for k, morceau in plan:
            k = min(k, 6)
            taille = k * e.cl - (0 if morceau % 2 == 0 else 3)
            for mode in (1, 2) if sorte == 'petit' else (1,):
                if sorte == 'gros' and morceau < 500 and k > 1:
                    continue
                e.passe('%s : %d clusters prêts, %d libres après %d au début, morceaux de %d, mode %d' % (sorte, k, 6 - k, 6, morceau, mode), e.w('A.BIN', taille, mode=mode, morceau=morceau))
                e.egal('rm A.BIN', e.rm('A.BIN').code, 0)
        e.passe('%s : les 6 d\'un coup, au dernier octet' % sorte, e.w('SIX.BIN', 6 * e.cl, morceau=1000))
        e.refus('%s : 1 octet de plus' % sorte, e.w('X.BIN', 1))
        e.egal('rm SIX.BIN', e.rm('SIX.BIN').code, 0)
        e.refus('%s : 6 clusters + 1 octet' % sorte, e.w('SIX.BIN', 6 * e.cl + 1, morceau=1024))
        e.passe('%s : puis 6 clusters' % sorte, e.w('SIX.BIN', 6 * e.cl))
        e.sain('S118a %s' % sorte)
        e.jeter()


def S118b(noyau):
    """S118 : des fichiers d'un cluster jusqu'au dernier : exactement le nombre de clusters libres réussit ; fichiers vides sur carte pleine ; rm un, en écrire un."""
    e = E13('S118b', 'gros', libres=eparpilles(8)).boot()
    n = 0
    for k in range(12):
        r = e.w('F%d' % k, 500, mode=(0, 1, 2)[k % 3])
        if r.reussi:
            n += 1
        e.ok('fichier %d d\'un cluster, mode %d (8 libres au départ)' % (k, (0, 1, 2)[k % 3]), r.reussi == (k < 8), repr(r))
        if k == 7:
            e.note('après 8 : %d libres' % e.libres())
    for m in (0, 1, 2):
        e.passe('carte pleine : un fichier VIDE se crée, mode %d' % m, e.w('VIDE%d' % m, 0, mode=m))
    for k in (0, 5, 7):
        e.egal('rm F%d' % k, e.rm('F%d' % k).code, 0)
        e.passe('...puis un autre d\'un cluster', e.w('G%d' % k, e.cl))
        e.refus('...pas deux', e.w('H%d' % k, 1))
    e.sain('S118b')
    e.jeter()


# ====================================================================================================== S119 : ce que le noyau ne voit pas
def liberer(e, comment):
    """Libère des clusters SANS passer par les fonctions du noyau qu'on peut suivre ; rend leur nombre."""
    avant = e.libres()
    if comment == 'op5':
        e.egal('supprimer par les ops 1 et 5 du moniteur', e.rm('GROS.BIN', noyau=0).code, 0)
    elif comment == 'op10 vide':
        e.passe('remplacer par un vide, ops 8 et 10 du moniteur', e.w('GROS.BIN', 0, mode=0, cr=0))
    elif comment == 'op10 petit, programme d\'avant':
        e.passe('remplacer par 1 cluster (fichier_op(2), op 9, op 10 : un .IRX d\'avant)', e.w('GROS.BIN', 100, mode=0))
    elif comment == 'libc':
        e.passe('remplacer par 1 cluster par ecrire()/fermer()', e.w('GROS.BIN', 100, mode=2))
    elif comment == 'fn60':
        e.passe('remplacer par 1 cluster par la fonction 60 puis l\'op 10', e.w('GROS.BIN', 100, mode=1))
    elif comment == 'outil':
        e.egal('outil("OTE.IMX") supprime OTE.BIN', e.ote().code, 0)
    elif comment == 'plein':
        e.egal('plein("OTE.IMX") supprime OTE.BIN', e.ote(ordre='P').code, 0)
    return e.libres() - avant


def S119a(noyau):
    """S119 : le noyau sait « plus rien » (ou « 2 ») ; des clusters sont libérés sans qu'il le voie ; l'écriture qui les prend tous DOIT réussir (fonction 60, libc, mkdir)."""
    for comment in ('op5', 'op10 vide', 'op10 petit, programme d\'avant', 'libc', 'fn60', 'outil', 'plein'):
        for reste in (0, 2):
            if reste == 0 and comment not in ('op5', 'op10 vide', 'outil', 'plein'):
                continue                                       # remplacer demande un cluster libre
            c = 'S119a_%d%d' % (len(FAITS), reste)
            nom = 'OTE.BIN' if comment in ('outil', 'plein') else 'GROS.BIN'
            e = E13(c, 'petit', libres=40, fichiers=[(nom, motif(30 * 512, 5))]).boot()
            print('  -- %s, %d libres connus du noyau' % (comment, reste))
            e.passe('remplir : %d clusters' % (40 - reste), e.w('REMPL.BIN', (40 - reste) * e.cl))
            e.refus('le noyau constate la carte pleine', e.w('TROP.BIN', (reste + 1) * e.cl))
            e.refus('...deux fois', e.w('TROP.BIN', (reste + 1) * e.cl))
            gagne = liberer(e, comment)
            total = e.libres()
            e.note('%s : %d clusters rendus, %d libres' % (comment, gagne, total))
            r = e.w('APRES.BIN', total * e.cl, mode=1, morceau=700)
            e.passe('%s : écrire les %d clusters libres (fonction 60)' % (comment, total), r)
            e.refus('...et pas un de plus', e.w('X.BIN', 1))
            e.egal('rm APRES.BIN', e.rm('APRES.BIN').code, 0)
            e.sain('S119a %s %d' % (comment, reste), fsck=reste == 0)
            e.jeter()


def S119b(noyau):
    """S119 : la même chose, mais la première demande d'après est mkdir, ou la libc, ou cp ; et le 1er parcours n'a pas eu lieu (le noyau retient seulement où il en est)."""
    for suite_ in ('mkdir', 'libc', 'cp'):
        e = E13('S119b' + suite_, 'petit', libres=40, fichiers=[('GROS.BIN', motif(30 * 512, 5)), ('UN.BIN', motif(500, 1))]).boot()
        e.passe('remplir', e.w('REMPL.BIN', 40 * e.cl))
        e.refus('carte pleine', e.w('TROP.BIN', e.cl))
        e.egal('op 5', e.rm('GROS.BIN', noyau=0).code, 0)
        if suite_ == 'mkdir':
            e.egal('mkdir après un op 5 inconnu du noyau : 0', e.mkdir('D').code, 0)
        elif suite_ == 'libc':
            e.passe('libc après un op 5 inconnu du noyau', e.w('L.BIN', 20 * e.cl, mode=2))
        else:
            r = e.c('CP UN.BIN COPIE.BIN')
            e.egal('cp après un op 5 inconnu du noyau : code 0', r.mots[3], '0')
            e.m['COPIE.BIN'] = e.contenus['UN.BIN']
        e.sain('S119b %s' % suite_, fsck=False)
        e.jeter()
    # parcours jamais complet : libérer DERRIÈRE l'endroit où la recherche en est
    e = E13('S119bd', 'petit', libres=eparpilles(4), fichiers=[('GROS.BIN', motif(30 * 512, 5))]).boot()
    e.passe('2 des 4 clusters (la recherche est au milieu)', e.w('A.BIN', 2 * e.cl))
    e.egal('op 5 : des clusters derrière la recherche', e.rm('GROS.BIN', noyau=0).code, 0)
    e.passe('les 32 libres, devant et derrière', e.w('B.BIN', e.libres() * e.cl))
    e.refus('pas un de plus', e.w('X.BIN', 1))
    e.sain('S119bd', fsck=False)
    e.jeter()


def S119d(noyau):
    """S119 : les seuls clusters libres sont dans le même secteur de FAT, DERRIÈRE l'endroit où la recherche en est : au début de la FAT, puis au milieu."""
    for quoi, choix in (('au début de la FAT', lambda t: t[:10]), ('au milieu de la FAT', lambda t: [c for c in t if 40 * 128 + 3 <= c < 40 * 128 + 13])):
        for noyau_ in (0, 1):
            e = E13('S119d%d' % len(FAITS), 'petit', libres=choix).boot()
            e.egal('(préparation) %s : 10 libres' % quoi, e.libres(), 10)
            e.passe('3 clusters', e.w('A.BIN', 3 * e.cl))
            e.passe('6 clusters', e.w('B.BIN', 6 * e.cl))
            e.egal('A.BIN rendu', e.rm('A.BIN', noyau=noyau_).code, 0)
            e.passe('%s, %s : les 4 libres, dont 3 derrière' % (quoi, 'rm du noyau' if noyau_ else 'op 5'), e.w('C.BIN', 4 * e.cl, morceau=512))
            e.refus('pas un de plus', e.w('X.BIN', 1))
            e.egal('rm B.BIN', e.rm('B.BIN', noyau=noyau_).code, 0)
            e.passe('de nouveau tout', e.w('D.BIN', 6 * e.cl))
            e.sain('S119d %s %d' % (quoi, noyau_), fsck=False)
            e.jeter()


def S119c(noyau):
    """S119 : un programme d'avant PREND les clusters que le noyau croit libres : rien n'est écrit dans un cluster pris (fonction 60, mkdir, libc), les refus sont justes."""
    for sorte in ('petit', 'gros'):
        e = E13('S119c' + sorte, sorte, libres=eparpilles(10) if sorte == 'petit' else 10).boot()
        e.passe('fn60 : 2 clusters', e.w('A.BIN', 2 * e.cl))
        e.egal('rm A.BIN (le noyau revient dessus)', e.rm('A.BIN').code, 0)
        e.passe('programme d\'avant : 3 clusters', e.w('AV.BIN', 3 * e.cl, mode=0, cr=0))
        e.passe('fn60 : 3 clusters', e.w('B.BIN', 3 * e.cl))
        e.passe('programme d\'avant : 2 clusters', e.w('AV2.BIN', 2 * e.cl, mode=0))
        e.egal('mkdir', e.mkdir('D').code, 0)
        e.passe('fn60 : le dernier', e.w('D/C.BIN', e.cl))
        e.refus('plus rien', e.w('X.BIN', 1))
        e.egal('mkdir : −7', e.mkdir('E').code, -7)
        e.refus('programme d\'avant : plus rien', e.w('Y.BIN', 1, mode=0))
        e.sain('S119c %s' % sorte)
        # après des refus d'un programme d'avant, le compte reste juste
        e.egal('rm B.BIN', e.rm('B.BIN').code, 0)
        e.passe('fn60 : les 3 rendus', e.w('Z.BIN', 3 * e.cl))
        e.sain('S119c %s, fin' % sorte, fsck=False)
        e.jeter()


def ecrire_fat_en_douce(e, nom):
    """Libère `nom` en écrivant DIRECTEMENT les deux FAT et la racine sur la carte, sans que ni le moniteur ni le noyau n'y soient : ce qu'un programme du moniteur
    qui écrit ses secteurs lui-même (outil de disque) peut faire pendant outil() ou plein()."""
    g = e.fat()
    a, _ = g.arbre()
    ch = a[nom][1]
    card = e.banc.card
    for k in range(g.nfat):
        for c in ch:
            lba = g.res + k * g.fl + c // 128
            b = bytearray(card.sector(lba))
            struct.pack_into('<I', b, 4 * (c % 128), 0)
            card.sectors[lba] = bytes(b)
    cherche = nom.split('.')[0].ljust(8).encode() + nom.split('.')[1].ljust(3).encode()
    for r in g.chaine(g.root):
        for i in range(g.spc):
            lba = g.data + (r - 2) * g.spc + i
            b = bytearray(card.sector(lba))
            for o in range(0, 512, 32):
                if bytes(b[o:o + 11]) == cherche:
                    b[o] = 0xE5
                    card.sectors[lba] = bytes(b)
    e.m.pop(nom, None)
    e.otes.add(nom)


def S119e(noyau):
    """S119 (§3.3) : pendant outil() ou plein(), la carte est changée dans le dos de tous (FAT écrite directement) : au retour le noyau oublie et relit."""
    for ordre, quoi in (('O', 'outil'), ('P', 'plein')):
        e = E13('S119e' + ordre, 'petit', libres=40, fichiers=[('GROS.BIN', motif(30 * 512, 5))]).boot()
        e.passe('remplir', e.w('REMPL.BIN', 40 * e.cl))
        e.refus('le noyau constate la carte pleine', e.w('TROP.BIN', e.cl))
        e.refus('...deux fois', e.w('TROP.BIN', e.cl))
        ecrire_fat_en_douce(e, 'GROS.BIN')
        r = e.c('%s RIEN.IMX' % ordre, max_s=120)
        e.egal('%s("RIEN.IMX") rend 0' % quoi, r.mots[1], '0')
        e.banc.images(30)
        e.passe('après %s() : les 30 clusters rendus pendant' % quoi, e.w('APRES.BIN', 30 * e.cl))
        e.refus('...pas un de plus', e.w('X.BIN', 1))
        e.sain('S119e ' + quoi, fsck=False)
        e.jeter()


def S121b(noyau):
    """S121 : un programme du moniteur (outil, plein) qui rend la main au milieu d'une écriture : abandonnée, ses clusters reviennent et une écriture qui tient réussit."""
    for ordre in ('O', 'P'):
        e = E13('S121b' + ordre, 'petit', libres=10).boot()
        e.passe('10 clusters', e.w('A.BIN', 10 * e.cl))
        e.refus('carte pleine, connue', e.w('X.BIN', 1))
        e.egal('rm A.BIN', e.rm('A.BIN').code, 0)
        r = e.c('%s OUVERT.IMX' % ordre, max_s=120)
        e.egal('OUVERT.IMX rend 0', r.mots[1], '0')
        e.banc.images(30)
        e.egal('les 10 clusters sont de nouveau libres', e.libres(), 10)
        e.passe('puis écrire les 10', e.w('B.BIN', 10 * e.cl))
        e.refus('...pas un de plus', e.w('Y.BIN', 1))
        e.sain('S121b ' + ordre)
        e.jeter()


# ====================================================================================================== S120 : cc
def S120(noyau):
    """S120 : cc et as au milieu (outil) : ils écrasent de gros BONJOUR.S et BONJOUR.IRX sur une carte presque pleine ; ensuite la place rendue est utilisable."""
    src = open(os.path.join(IRCH, 'lib', 'bonjour.c'), 'rb').read() if os.path.exists(os.path.join(IRCH, 'lib', 'bonjour.c')) else b'#include "irx.h"\nint main() { puts("bonjour"); return 0; }\n'
    CL = 512
    fich = cc_systeme() + [('BON.C', src), ('BON.S', motif(150 * CL, 6)), ('BON.IRX', motif(150 * CL, 7))]
    e = E13('S120', 'petit', libres=100, fichiers=fich).boot()
    e.passe('remplir : il reste 100 − 40 clusters', e.w('REMPL.BIN', 40 * CL))
    e.refus('le noyau constate qu\'il n\'y a pas 70 clusters', e.w('TROP.BIN', 70 * CL))
    r = e.c('O cc.imx -t 0xC000 -d 0xA000 -s IRX0.S BON.C', max_s=900)
    e.egal('cc.imx rend 0', r.mots[1], '0')
    r = e.c('O as.imx BON.S BON.IRX', max_s=900)
    e.egal('as.imx rend 0', r.mots[1], '0')
    g = e.fat()
    a, _ = g.arbre()
    for n in ('BON.S', 'BON.IRX'):
        e.m[n] = g.contenu(a[n])
        e.ok('%s a été récrit' % n, len(e.m[n]) != 150 * CL, len(e.m[n]))
    total = e.libres()
    e.note('après cc et as : %d clusters libres' % total)
    e.passe('écrire les %d clusters libres après cc' % total, e.w('APRES.BIN', total * CL))
    e.refus('pas un de plus', e.w('X.BIN', 1))
    r = e.c('O cc.imx -t 0xC000 -d 0xA000 -s IRX0.S -o NEUF.S BON.C', max_s=900)
    e.ok('cc sur la carte pleine échoue sans geler', r.mots[1] != '0', r.mots)
    g = e.fat()
    a, _ = g.arbre()
    for n in ('NEUF.S',):
        if n in a:
            e.note('cc sur carte pleine a laissé %s (%d octets)' % (n, a[n][2]))
            e.m[n] = g.contenu(a[n])
    e.sain('S120 après cc sur carte pleine')
    e.egal('rm APRES.BIN', e.rm('APRES.BIN').code, 0)
    e.passe('puis une écriture', e.w('FIN.BIN', 10 * CL))
    e.sain('S120', fsck=False)
    e.jeter()


# ====================================================================================================== S121 : programme tué
def enfant(e, nom, taille, comment):
    nm = len(e.banc.messages())
    r = e.c('L t %s %d 9 %s' % (nom, taille, comment))
    place = int(r.mots[1])
    for _ in range(1200):
        m = [x for x in e.banc.messages()[nm:] if x[:2] == ['P', 'TENU']]
        if m:
            break
        e.banc.images(2)
    e.ok('(préparation) l\'enfant tient son flux', bool(m), e.banc.uart()[-200:])
    e.banc.images(10)
    return place, m


def S121(noyau):
    """S121 : un programme tué (terminer) ou fini au milieu d'une écriture : ses clusters reviennent ; l'écriture qui les prend tous DOIT réussir."""
    for comment, quoi, taille_k in (('w', 'tué', 12), ('f', 'fini sans fermer', 12), ('w', 'tué après avoir pris TOUT', 20), ('w', 'tué après un refus au milieu', 30)):
        e = E13('S121%d' % len(FAITS), 'petit', libres=20, fichiers=[('OLD.BIN', motif(3 * 512, 2))]).boot()
        print('  -- programme %s' % quoi)
        place, m = enfant(e, 'OLD.BIN', min(taille_k * e.cl, 60000), comment)
        if m:
            e.note('enfant : créer %s, écrire %s ; %d libres pendant qu\'il tient le flux' % (m[0][2], m[0][3], e.libres()))
        if comment == 'w':
            r = e.c('T %d' % place)
            e.egal('terminer()', r.mots[1], '0')
        e.banc.images(60)
        e.egal('programme %s : les 20 clusters sont de nouveau libres' % quoi, e.libres(), 20)
        e.passe('programme %s : écrire 20 clusters' % quoi, e.w('APRES.BIN', 20 * e.cl))
        e.refus('...pas un de plus', e.w('X.BIN', 1))
        e.sain('S121 %s' % quoi)
        e.jeter()
    # le noyau savait « 0 » avant le meurtre d'un programme d'avant
    e = E13('S121z', 'gros', libres=10).boot()
    place, m = enfant(e, 'T.BIN', 60000, 'w')
    e.refus('pendant qu\'il tient le flux, rien d\'autre ne s\'écrit', e.w('X.BIN', 100), (E_FULLC, -7, -9, 0x1001, 0x1006, 0x1007, 0x1009, 0x100A, -8, -10))
    e.c('T %d' % place)
    e.banc.images(60)
    e.passe('après : les 10 clusters', e.w('APRES.BIN', 10 * e.cl))
    e.sain('S121 gros')
    e.jeter()


# ====================================================================================================== S122 : la microSD changée
def changer(e, img, chaines):
    """Met une autre carte dans le support : autre image, mêmes connexions."""
    card = e.banc.card
    autre = E13.__new__(E13)
    card.image = open(img, 'rb')
    card.image_off, card.image_n = 0, os.path.getsize(img) // 512
    card.sectors = {}
    autre.__dict__.update(banc=e.banc, img=img, chaines=chaines, res=e.res, notes=e.notes, nom=e.nom, t0=e.t0, clones=e.clones, m={}, otes=set())
    g = Fat(card.sector)
    autre.cl, autre.spc = g.cl, g.spc
    a, _ = g.arbre()
    autre.systeme = dict(a)
    autre.contenus = {p: g.contenu(v) for p, v in a.items() if v[0] == 'f' and not p.startswith('PLEIN')}
    autre.zone_fat()
    return autre


def redemarrer(e):
    """S1 : le processeur repart, les mémoires gardent leur contenu ; la carte graphique repart de zéro ; le moniteur relance IRCHYS.IMX tout seul (comme scenarios11)."""
    import ctypes
    b = e.banc
    card = b.card
    card.stream, card.out, card.wmode, card.cmdbuf, card.cs = None, [], 0, [], False
    b.gfx = BA.CA.fabriquer(B8.GfxCardRapide, None)
    ancien = b.cpu

    class Reset(B8.SessionRapide):
        def wait_prompt(self, *a, **kw):
            if not getattr(self, 'memoires', False):
                self.memoires = True
                self.cpu.mem[:] = ancien.mem[:]
                self.cpu.vram[:] = ancien.vram[:]
                ctypes.memmove(self.cpu._sdram, ancien._sdram, ctypes.sizeof(ancien._sdram))
            super().wait_prompt(*a, **kw)
    b.s = Reset(os.path.join(BA.IM1, 'monitor_uart.hex'), card, gfx=b.gfx, timing='nouveau')
    b.cpu = b.s.cpu
    b.cpu.sd_timing = True
    b.pos_uart = 0
    b.lignes_vues = 0
    b.souris(0, 0, 0)
    for _ in range(900):
        b.images(1)
        if ['P', 'OUVERT'] in b.messages():
            break
    e.ok('S1 : Irchystem repart, PLEINE s\'ouvre', ['P', 'OUVERT'] in b.messages(), b.uart()[-200:])
    b.images(20)


def S122a(noyau):
    """S122 : éteindre, changer la microSD, S1 : le noyau ne garde rien de l'ancienne carte (pleine → libre, puis libre → pleine)."""
    for sorte2 in ('petit', 'gros'):
        e = E13('S122a1' + sorte2, 'petit', libres=0).boot()
        e.refus('1re carte : pleine', e.w('A.BIN', 100))
        e.refus('...deux fois', e.w('A.BIN', 100))
        img2, ch2 = fabriquer('S122a2' + sorte2, sorte2, 12)
        e.clones.append(img2)
        e.c('A', max_s=60)
        e.banc.images(240)
        f = changer(e, img2, ch2)
        redemarrer(f)
        f.passe('2e carte (%s), 12 libres, après S1' % sorte2, f.w('B.BIN', 12 * f.cl))
        f.refus('...pleine', f.w('C.BIN', 1))
        f.sain('S122a ' + sorte2)
        f.jeter()
        e.jeter()


def oublier_montage(b):
    """La carte « montée de nouveau » : SD_OK (0x0F04) et FS_OK (0x7EA0) du moniteur à 0 ; la prochaine demande l'initialise et la remonte.
    (Sur la machine, rien dans Irchystem ne le fait après un retrait à chaud : sans ceci, tout rend « erreur de la carte SD » jusqu'à S1, avec le noyau d'avant aussi.)"""
    b.cpu.mem[0x0F04] = 0
    b.cpu.mem[0x7EA0] = 0


def S122b(noyau):
    """S122 : la carte montée de nouveau sans redémarrer (autre carte) : après un retrait (un ordre en erreur), ou sans aucune erreur : le noyau oublie, ne refuse pas, n'écrit dans aucun cluster pris."""
    import scenarios11 as S11
    for cas, l1, sorte2, l2, erreur in (('pleine puis libre', 0, 'petit', 12, True), ('libre au bout puis libre au début', 12, 'petit', lambda t: t[:6], True),
                                        ('pleine puis gros clusters', 0, 'gros', 5, True), ('pleine puis libre, sans erreur', 0, 'petit', 12, False),
                                        ('libre au bout puis libre au début, sans erreur', 12, 'petit', lambda t: t[:6], False)):
        n = len(FAITS)
        e = E13('S122b%d' % n, 'petit', libres=l1).boot()
        print('  -- %s' % cas)
        if l1 == 0:
            e.refus('1re carte pleine', e.w('A.BIN', 100))
        else:
            e.passe('1re carte : 2 clusters', e.w('A.BIN', 2 * e.cl))
        img2, ch2 = fabriquer('S122b2_%d' % n, sorte2, l2)
        e.clones.append(img2)
        if erreur:
            S11.retirer(e.banc.card)
            e.banc.images(30)
            r = e.w('P.BIN', 100)
            e.ok('carte retirée : « erreur », pas « carte pleine »', not r.reussi and r.code != E_FULLC and r.code != -7, '0x%X' % r.code)
        f = changer(e, img2, ch2)
        if erreur:
            S11.remettre(e.banc.card)
            r = f.w('P.BIN', 100)
            if not r.reussi:
                f.note('%s : 1er ordre après la remise : code 0x%X' % (cas, r.code))
                f.ok('...ce n\'est pas « carte pleine »', r.code != E_FULLC and r.code != -7, '0x%X' % r.code)
            else:
                f.rm('P.BIN')
        oublier_montage(e.banc)
        nl = f.libres()
        f.passe('%s : écrire sur la nouvelle carte' % cas, f.w('P.BIN', 100))
        f.passe('...le reste (%d clusters)' % (nl - 1), f.w('Q.BIN', (nl - 1) * f.cl))
        f.refus('...pas plus', f.w('R.BIN', 1))
        f.sain('S122b %s' % cas)
        f.jeter()
        e.jeter()


def erreur_de_lecture(e, k):
    """À partir de la k-ième commande de lecture (CMD17 ou CMD18) qui commence dans la FAT, la carte répond « erreur » à toutes les lectures de la FAT (une nouvelle
    tentative échoue aussi), jusqu'à reparer(). Rend (liste qui dira si c'est arrivé, reparer)."""
    card = e.banc.card
    debut, fin = e.zone_fat()
    vrai = card.execute
    vu, fait = [0], []

    def execute(c):
        if c[0] & 0x3F in (17, 18):
            lba = (c[1] << 24) | (c[2] << 16) | (c[3] << 8) | c[4]
            if debut <= lba < fin:
                vu[0] += 1
                if vu[0] >= k:
                    fait.append(lba)
                    card.app = False
                    card.out = [0xFF, 0x04]
                    return
        vrai(c)

    def reparer():
        card.execute = vrai
    card.execute = execute
    return fait, reparer


def S122d(noyau):
    """S122 : la carte échangée (même géométrie) pendant que rien ne se passe, puis réinitialisée SANS remontage (FS_OK reste à 1, comme après la commande « i » du moniteur)."""
    import scenarios11 as S11
    # L'autre sens (libre au bout, puis une carte libre au début) n'est pas essayé ici : sans remontage, le moniteur garde en mémoire un secteur de FAT de
    # l'ancienne carte (FATBUF, FC_LBA) et écrit dans des clusters pris, avec le noyau 0x0C02 aussi ; rien dans Irchystem ne mène à cet état.
    for cas, l1, l2 in (('pleine puis libre', 0, 12),):
        n = len(FAITS)
        e = E13('S122d%d' % n, 'petit', libres=l1).boot()
        print('  -- %s' % cas)
        if l1 == 0:
            e.refus('1re carte pleine', e.w('A.BIN', 100))
            e.refus('...deux fois', e.w('A.BIN', 100))
        else:
            e.passe('1re carte : 2 clusters', e.w('A.BIN', 2 * e.cl))
        img2, ch2 = fabriquer('S122d2_%d' % n, 'petit', l2)
        e.clones.append(img2)
        S11.retirer(e.banc.card)
        e.banc.images(30)
        f = changer(e, img2, ch2)
        S11.remettre(e.banc.card)
        for k in (1, 2, 3):
            r = f.w('P.BIN', 100)
            f.ok('ordre %d avec la carte pas encore réinitialisée : une erreur, ni « carte pleine » ni succès' % k, not r.reussi and r.code not in (E_FULLC, -7), '0x%X' % r.code)
        e.banc.card.spi, e.banc.card.idle = True, False   # la carte a reçu sa nouvelle initialisation ; FS_OK et SD_OK n'ont pas bougé
        nl = f.libres()
        r = f.w('P.BIN', 100)
        f.passe('%s : après réinitialisation, écrire sur la nouvelle carte' % cas, r)
        f.passe('...le reste (%d clusters)' % (nl - 1), f.w('Q.BIN', (nl - 1) * f.cl))
        f.refus('...pas plus', f.w('R.BIN', 1))
        f.sain('S122d %s' % cas)
        f.jeter()
        e.jeter()


def S122c(noyau):
    """S122 (§3.3) : une erreur de lecture pendant la recherche : pas « carte pleine » à tort, ni maintenant ni ensuite."""
    for k in (1, 2, 5, 100, 400):
        e = E13('S122c%d' % k, 'petit', libres=12).boot()
        fait, reparer = erreur_de_lecture(e, k)
        r = e.w('A.BIN', 3 * e.cl)
        reparer()
        if not fait:
            e.note('lecture n° %d de la FAT jamais demandée : rien d\'injecté' % k)
        else:
            e.note('erreur à la lecture n° %d (secteur %d) : code 0x%X' % (k, fait[0], r.code))
            e.ok('erreur à la lecture n° %d : ce n\'est pas « carte pleine »' % k, r.code not in (E_FULLC, E_FULLD, -7), '0x%X' % r.code)
        if not r.reussi:
            r = e.w('A.BIN', 3 * e.cl)
            if not r.reussi:
                e.ok('2e essai : toujours pas « carte pleine »', r.code not in (E_FULLC, -7), '0x%X' % r.code)
                oublier_montage(e.banc)
        e.passe('lecture n° %d : puis les clusters libres, tous' % k, e.w('B.BIN', e.libres() * e.cl))
        e.refus('...pas plus', e.w('X.BIN', 1))
        e.egal('rm B.BIN', e.rm('B.BIN').code, 0)
        e.passe('...et de nouveau', e.w('C.BIN', e.libres() * e.cl))
        e.sain('S122c %d' % k, fsck=False, fsinfo_vrai=False)
        e.jeter()


# ====================================================================================================== S123 : au hasard
def dossier_plein(g, ent):
    """1 si le dossier `ent` (('d', chaîne)) n'a plus aucune case libre (nom effacé ou fin) : un nouveau nom lui coûte un cluster."""
    brut = b''.join(g.cluster(k) for k in ent[1])
    return int(not any(brut[o] in (0, 0xE5) for o in range(0, len(brut), 32)))


def suite_au_hasard(e, graine, n_ops, verif=10):
    r = random.Random(graine)
    CL = e.cl
    noms = ['A.BIN', 'B.BIN', 'C.BIN', 'D.BIN', 'E.BIN', 'F.BIN', 'DA/G.BIN', 'DA/H.BIN', 'DB/I.BIN']
    fautes, faits = [], 0
    stats = dict(ecrit=0, refus=0, rm=0, mk=0)
    for i in range(n_ops):
        g = e.fat()
        libres = g.libres()
        a, _ = g.arbre()
        op = r.choices(['w', 'rm', 'mk', 'rmd', 'mv', 'juste', 'pc'], [50, 20, 8, 5, 5, 10, 2])[0]
        dossiers = {p for p, v in e.m.items() if v is None}

        def parent_ok(p):
            return '/' not in p or p.split('/')[0] in dossiers
        if op in ('w', 'juste'):
            nom = r.choice([x for x in noms if parent_ok(x)])
            if op == 'juste':                       # exactement ce qui est libre, ou un octet de plus
                taille = libres * CL + r.choice([0, 0, 1])
            else:
                taille = r.choice([0, 1, CL - 1, CL, CL + 1, r.randrange(1, 4 * CL), r.randrange(1, 8 * CL), libres * CL // 2 + r.randrange(CL)])
            taille = min(taille, 50 * CL if CL == 512 else 6 * CL)
            mode, cr = r.choice([(0, 1), (1, 1), (1, 1), (2, 1), (0, 0)])
            if cr == 0 and '/' in nom:
                cr = 1
            morceau = r.choice([1024, 512, 700, 333]) if taille > 3000 else r.choice([1024, 100, 1])
            besoin = e.clusters(taille)
            # un dossier sans case libre (la racine aussi) demande un cluster de plus pour un nouveau nom
            if nom not in e.m:
                besoin += dossier_plein(g, a[nom.split('/')[0] if '/' in nom else ''])
            res = e.w(nom, taille, mode=mode, cr=cr, morceau=morceau, graine=r.randrange(250))
            tient = besoin <= libres
            quoi = 'w %s %d o (%d clusters, %d libres) mode %d/%d par %d' % (nom, taille, besoin, libres, mode, cr, morceau)
            stats['ecrit' if res.reussi else 'refus'] += 1
            if res.reussi != tient:
                fautes.append('op %d : %s : %s' % (i, quoi, 'REFUSÉE alors qu\'elle tient' if tient else 'acceptée alors qu\'elle ne tient pas') + ' (0x%X)' % res.code)
                if tient:
                    break
            elif not res.reussi and res.code not in (E_FULLC, E_FULLD, -7):
                fautes.append('op %d : %s : code 0x%X' % (i, quoi, res.code))
        elif op == 'rm':
            f = [p for p, v in e.m.items() if v is not None]
            if not f:
                continue
            nom = r.choice(f)
            res = e.rm(nom, noyau=r.choice([0, 1]) if '/' not in nom else 1)
            stats['rm'] += 1
            if res.code:
                fautes.append('op %d : rm %s : code %d' % (i, nom, res.code))
        elif op == 'mk':
            nom = r.choice(['DA', 'DB'])
            if nom in e.m:
                continue
            besoin = 1 + dossier_plein(g, a[''])
            res = e.mkdir(nom)
            stats['mk'] += 1
            if (res.code == 0) != (libres >= besoin):
                fautes.append('op %d : mkdir %s avec %d libres : code %d' % (i, nom, libres, res.code))
        elif op == 'rmd':
            vides = [d for d in dossiers if not any(p.startswith(d + '/') for p in e.m)]
            if vides:
                res = e.rmdir(r.choice(vides))
                if res.code:
                    fautes.append('op %d : rmdir : code %d' % (i, res.code))
        elif op == 'mv':
            f = [p for p, v in e.m.items() if v is not None and '/' not in p]
            cibles = [x for x in noms if x not in e.m and '/' not in x]
            if f and cibles:
                res = e.renommer(r.choice(f), r.choice(cibles))
                if res.code:
                    fautes.append('op %d : renommer : code %d' % (i, res.code))
        else:
            res = e.c('PC')
            ko = int(res.mots[3], 16) * 65536 + int(res.mots[4], 16)
            if ko != libres * CL // 1024:
                fautes.append('op %d : place_carte dit %d Ko, la FAT %d' % (i, ko, libres * CL // 1024))
        faits += 1
        if verif and i % verif == verif - 1:
            if not e.sain('suite %d, après %d ordres' % (graine, i + 1), fsck=False):
                break
    e.note('suite %d : %d ordres (%s)' % (graine, faits, stats))
    e.ok('suite %d : aucun refus à tort, aucune écriture acceptée qui ne tient pas, codes justes' % graine, not fautes, ' ; '.join(fautes[:4]))


def S123a(noyau):
    """S123 : 3 suites au hasard sur petits clusters, 30 clusters libres éparpillés."""
    for graine in (1, 2, 3):
        e = E13('S123a%d' % graine, 'petit', libres=eparpilles(30)).boot()
        suite_au_hasard(e, graine, 90)
        e.sain('S123a suite %d, à la fin' % graine)
        e.jeter()


def S123b(noyau):
    """S123 : 2 suites au hasard sur petits clusters (5 et 12 libres : très souvent pleine)."""
    for graine, n in ((11, 5), (12, 12)):
        e = E13('S123b%d' % graine, 'petit', libres=n).boot()
        suite_au_hasard(e, graine, 90)
        e.sain('S123b suite %d, à la fin' % graine)
        e.jeter()


def S123c(noyau):
    """S123 : une suite au hasard sur gros clusters (32 Ko), 14 libres."""
    e = E13('S123c', 'gros', libres=eparpilles(14)).boot()
    suite_au_hasard(e, 21, 50)
    e.sain('S123c, à la fin')
    e.jeter()


# ====================================================================================================== S124 : la montre
PTR = (900, 500)


def pointeur(img, pres):
    """Le coin haut gauche de la flèche (le plus près de `pres`), ou None."""
    t = EC.chercher_pointeur(img)
    return min(t, key=lambda p: abs(p[0] - pres[0]) + abs(p[1] - pres[1])) if t else None


class Guet:
    """Regarde l'écran pendant un ordre : quand le pointeur change, où, et si autre chose bouge."""

    def __init__(s, e, bouger=False):
        s.e, s.bouger = e, bouger
        b = e.banc
        e.vers(*PTR)
        b.images(10)
        s.avec = b.ecran565().copy()
        pos = pointeur(s.avec, PTR)
        s.x, s.y = pos if pos else PTR
        s.trouve = bool(pos)
        e.vers(300, 650)
        b.images(6)
        s.fond = b.ecran565().copy()
        e.vers(s.x, s.y)
        b.images(10)
        s.avec = b.ecran565().copy()
        s.suite = []                # (t, état : 'flèche' | 'autre' | 'rien', pixels changés hors de la boîte, image de la boîte)

    def __call__(s, k, t):
        if k > 90 and k % 4:
            return
        if s.bouger and k == 70:
            s.e.banc.souris(100, -80, 0)
        img = s.e.banc.ecran565()
        bx = (slice(s.y, s.y + 17), slice(s.x, s.x + 12))
        boite = img[bx]
        if np.array_equal(boite, s.avec[bx]):
            etat = 'flèche'
        elif np.array_equal(boite, s.fond[bx]):
            etat = 'rien'
        else:
            etat = 'autre'
        diff = img != s.avec
        diff[bx] = False
        s.suite.append((t, etat, int(diff.sum()), boite.copy() if etat == 'autre' else None))

    def juger(s, titre, r, longue=True, bouge_apres=None):
        e = s.e
        b = e.banc
        e.ok('%s : (préparation) le pointeur est trouvé à l\'écran' % titre, s.trouve)
        montre = [x for x in s.suite if x[1] == 'autre']
        if not longue:
            e.ok('%s : recherche courte : jamais de montre, la flèche ne bouge pas' % titre, not montre and all(x[2] == 0 for x in s.suite),
                 '%d images avec autre chose' % len(montre))
            return
        e.note('%s : %.2f s ; montre de %s à %s' % (titre, r.t, ('%.2f s' % montre[0][0]) if montre else '—', ('%.2f s' % montre[-1][0]) if montre else '—'))
        e.ok('%s : une montre paraît à la place de la flèche' % titre, bool(montre), 'états : %s' % sorted({x[1] for x in s.suite}))
        if not montre:
            return
        debut = montre[0][0]
        e.ok('%s : elle paraît après 0,2 s et avant 1 s (« plus de 300 ms »)' % titre, 0.2 <= debut <= 1.0, '%.2f s' % debut)
        pendant = [x for x in s.suite if debut <= x[0] <= r.t - 0.15]
        e.ok('%s : elle reste jusqu\'à la fin (9 images sur 10 au moins)' % titre, pendant and sum(x[1] == 'autre' for x in pendant) >= 0.9 * len(pendant),
             '%d images sur %d ; %s' % (sum(x[1] == 'autre' for x in pendant), len(pendant), [x[1] for x in pendant][-8:]))
        img = montre[0][3]
        px = int((img != s.fond[s.y:s.y + 17, s.x:s.x + 12]).sum())
        formes = {}
        for x in montre:
            formes.setdefault(x[3].tobytes(), []).append(x[3])
        forme = max(formes.values(), key=len)
        img, n_f = forme[0], len(forme)
        px = int((img != s.fond[s.y:s.y + 17, s.x:s.x + 12]).sum())
        # une image prise pendant que la montre se dessine est à moitié faite : on en tolère 1 sur 20
        e.ok('%s : c\'est un dessin (au moins 30 pixels sur le fond), toujours le même' % titre, px >= 30 and n_f >= 0.95 * len(montre) - 1, '%d pixels ; la forme principale sur %d images de %d' % (px, n_f, len(montre)))
        hors = max(x[2] for x in pendant) if pendant else 0
        e.ok('%s : rien d\'autre ne change à l\'écran (tout tient dans les 12 × 17 de la flèche), même souris déplacée' % titre, hors == 0, '%d pixels hors de la boîte' % hors)
        b.images(10)
        apres = b.ecran565()
        att = bouge_apres or (s.x, s.y)
        pos = pointeur(apres, att)
        e.ok('%s : la flèche revient à la fin%s' % (titre, ', là où la souris l\'a menée' if bouge_apres else ', au même endroit'), pos == att, '%r au lieu de %r' % (pos, att))


def S124a(noyau):
    """S124 (§4) : la montre pendant un long refus, puis pendant une longue écriture qui réussit ; souris déplacée pendant l'attente."""
    e = E13('S124a', 'teo', libres=4).boot()
    g = Guet(e, bouger=True)
    r = e.w('A.BIN', 10 * 4096, chaque=g)
    e.refus('refus', r)
    g.juger('long refus', r, bouge_apres=(g.x + 100, g.y - 80))
    g = Guet(e)
    r = e.w('A.BIN', 10 * 4096, chaque=g)
    e.refus('refus suivant', r)
    if r.t <= 0.28:
        g.juger('refus court', r, longue=False)
    e.jeter()
    e = E13('S124a2', 'teo', libres=100).boot()
    g = Guet(e)
    r = e.w('A.BIN', 4096, chaque=g)
    e.passe('écriture', r)
    g.juger('longue recherche qui réussit', r)
    g = Guet(e)
    r = e.w('B.BIN', 4096, chaque=g)
    g.juger('écriture suivante', r, longue=False)
    e.jeter()


def S124b(noyau):
    """S124 : la montre ne révèle pas ce que le programme dessinait (surface pas encore montrée) ; mkdir aussi est une recherche."""
    e = E13('S124b', 'teo', libres=100).boot()
    g = Guet(e)
    r = e.w('A.BIN', 4096, chaque=g, ordre='Q')
    g.juger('programme en train de dessiner', r)
    e.jeter()
    e = E13('S124b2', 'teo', libres=100).boot()
    g = Guet(e)
    r = e.c('M DOS', chaque=g)
    e.egal('mkdir', r.mots[1], '0')
    e.ok('mkdir : 15 s au plus', r.t <= 15, repr(r))
    if r.t > 0.6:
        g.juger('mkdir', r)
    e.jeter()


def S124c(noyau):
    """S124 : df la montre aussi (appels d'affilée comme DF.IRX, un par image comme le Terminal) ; un df abandonné ne laisse pas la montre."""
    e = E13('S124c', 'teo', libres=100).boot()
    for ordre in ('PC', 'PCI'):
        g = Guet(e)
        r = e.c(ordre, chaque=g)
        e.ok('%s : place_carte finit' % ordre, r.mots[2] == '0', r.mots)
        g.juger('df (%s)' % ordre, r)
    for ordre, quoi in (('PC1', 'un seul appel'), ('PCA', 'huit appels, environ 2 s')):
        g = Guet(e)
        r = e.c(ordre, chaque=g)
        e.banc.images(120)
        pos = pointeur(e.banc.ecran565(), (g.x, g.y))
        e.ok('place_carte abandonné après %s (df arrêté par Échap) : la flèche est là ensuite' % quoi, pos == (g.x, g.y), '%r au lieu de %r' % (pos, (g.x, g.y)))
    e.jeter()


def S124d(noyau):
    """S124 : petite carte : aucune recherche ne dépasse 300 ms, jamais de montre."""
    e = E13('S124d', 'petit', libres=20).boot()
    for quoi, f in (('refus', lambda g: e.w('A.BIN', 30 * e.cl, chaque=g)), ('écriture', lambda g: e.w('B.BIN', 100, chaque=g)), ('df', lambda g: e.c('PC', chaque=g))):
        g = Guet(e)
        r = f(g)
        if r.t < 0.9:
            x = [s for s in g.suite if s[1] == 'autre']
            e.ok('petite carte, %s (%.2f s) : pas de montre' % (quoi, r.t), r.t > 0.35 or not x, '%d images avec autre chose à la place de la flèche' % len(x))
    e.sain('S124d', fsck=False)
    e.jeter()


def reste_ecran(e):
    """L'écran sans la souris au milieu, après un dessin neuf dans les deux images (deux ordres « montrer »)."""
    e.vers(40, 690)
    e.banc.images(20)
    return e.banc.ecran565().copy()


def S124e(noyau):
    """S124 (§4) : la montre pendant que le programme dessine (commandes après cible(), pixels par GWIN_BANK dans une image de cacher(), juste après montrer()) :
    le dessin sort comme sur une carte où la recherche est instantanée, rien ne reste à l'écran."""
    for ordre, quoi in (('G', 'cible()'), ('K', 'cacher()'), ('NN', 'juste après montrer()')):
        images = []
        for sorte, libres in (('petit', None), ('teo', 100)):
            e = E13('S124e%s%s' % (ordre, sorte), sorte, libres=libres).boot()
            e.vers(*PTR)
            e.banc.images(10)
            if sorte == 'teo':
                g = Guet(e)
                r = e.c('%s A.BIN' % ordre, chaque=g)
                e.ok('%s : la recherche est longue et la montre paraît' % quoi, r.t > 5 and any(x[1] == 'autre' for x in g.suite), '%.2f s' % r.t)
            else:
                r = e.c('%s A.BIN' % ordre)
            e.egal('%s, %s : l\'écriture au milieu du dessin réussit' % (quoi, sorte), r.mots[1], '0')
            if ordre == 'K':
                e.egal('%s, %s : GWIN_BANK est rendu tel quel' % (quoi, sorte), r.mots[2], r.mots[3])
            e.banc.images(20)
            images.append(reste_ecran(e))
            e.jeter()
        couleurs = len(np.unique(images[0][40:200, 40:300]))
        e.ok('%s : (préparation) le dessin se voit sur la petite carte' % quoi, couleurs >= (20 if ordre == 'K' else 3), '%d couleurs près de la fenêtre' % couleurs)
        d = np.argwhere(images[0] != images[1])
        e.ok('%s : l\'écran final est le même que sur la petite carte (dessin complet, aucun reste de montre)' % quoi, len(d) == 0,
             '%d pixels diffèrent, de %s à %s' % (len(d), d.min(0).tolist() if len(d) else '', d.max(0).tolist() if len(d) else ''))


def S124f(noyau):
    """S124 (§4) : pas de montre en plein écran : un programme lancé par plein() qui supprime, puis un qui laisse son écriture ouverte, sur la carte de Téo."""
    e = E13('S124f', 'teo', libres=100, fichiers=[('OTE.BIN', motif(3 * 4096, 4))]).boot()
    e.passe('le noyau connaît sa carte', e.w('A.BIN', 4096))
    for quoi, ordre in (('OTE.IMX (supprime)', 'P OTE.IMX'), ('OUVERT.IMX (écriture laissée ouverte)', 'P OUVERT.IMX')):
        g = Guet(e)
        ecrans = []

        def voir(k, t):
            if k % 2 == 0 and e.banc.etat_affichage()['disp'] & 3 != 1:
                ecrans.append(t)
        r = e.c(ordre, chaque=lambda k, t: (voir(k, t), g(k, t)), max_s=120)
        e.egal('plein %s : rend 0' % quoi, r.mots[1], '0')
        e.ok('plein %s : en 5 s au plus (aucune recherche en plein écran)' % quoi, r.t <= 5, '%.2f s' % r.t)
        e.banc.images(60)
        e.ok('plein %s : la flèche est là après' % quoi, pointeur(e.banc.ecran565(), (g.x, g.y)) == (g.x, g.y))
    e.m.pop('OTE.BIN', None)
    e.otes.add('OTE.BIN')
    r = e.w('B.BIN', 4096)
    e.passe('après plein(), une écriture', r)
    e.sain('S124f')
    e.jeter()


# ====================================================================================================== S125 : ne pas faire pire
def mesure_cp(noyau, apps, sorte, nom):
    avant = OPTS['noyau'], OPTS['apps']
    OPTS['noyau'], OPTS['apps'] = noyau, apps
    try:
        e = E13(nom, sorte, fichiers=[('BIG.BIN', motif(262144, 3))])
        e.boot()
        r = e.c('CP BIG.BIN C.BIN')
        e.m['C.BIN'] = e.contenus['BIG.BIN']
        return e, r
    finally:
        OPTS['noyau'], OPTS['apps'] = avant


REFERENCE = {('10', 'petit'): 6.950, ('10', 'gros'): 3.050, ('10', 'teo'): 3.383}           # {(IM1_CARTE, sorte): secondes} mesurées sur le noyau 0x0C02


def S125a(noyau):
    """S125 (§5) : carte presque vide : cp d'un fichier de 256 Ko, 5 % de plus au maximum qu'avec le noyau d'avant."""
    for sorte in ('petit', 'gros', 'teo'):
        e, r = mesure_cp(noyau, OPTS['apps'], sorte, 'S125a' + sorte)
        e.egal('%s : cp rend 0' % sorte, r.mots[3], '0')
        e.sain('S125a ' + sorte, fsck=False)
        if OPTS['ref']:
            f, q = mesure_cp(os.path.join(OPTS['ref'], 'IRCHYS.IMX'), OPTS['ref'], sorte, 'S125r' + sorte)
            f.jeter()
            ref = q.t
        else:
            ref = REFERENCE.get((os.environ.get('IM1_CARTE', '10'), sorte))
        if ref is None:
            e.note('%s : cp 256 Ko en %.3f s ; pas de référence' % (sorte, r.t))
        else:
            e.note('%s : cp 256 Ko en %.3f s, avant %.3f s (%+.1f %%), %d secteurs de FAT lus' % (sorte, r.t, ref, 100 * (r.t / ref - 1), r.rf))
            e.ok('%s : 5 %% de plus au maximum (et une image de mesure)' % sorte, r.t <= ref * 1.05 + 0.0167, '%.3f s contre %.3f s' % (r.t, ref))
        e.jeter()


def S125b(noyau):
    """S125 : FSInfo menteur (« 0 libre » sur une carte qui a de la place, « des millions » sur une carte pleine) : sans effet."""
    for quoi, libres, annonce in (('dit 0, il y en a 10', 10, 0), ('dit beaucoup, il y en a 0', 0, 70000), ('dit 2, il y en a 10', 10, 2)):
        nom = 'S125b%d' % len(FAITS)
        img, ch = fabriquer(nom, 'petit', libres)
        with open(img, 'r+b') as f:
            def sec(lba):
                f.seek(lba * 512)
                return f.read(512)
            fsinfo(f, Fat(sec), annonce, 3)
        e = E13(nom, img=img, chaines=ch).boot()
        if libres:
            e.passe('FSInfo %s : écrire %d clusters' % (quoi, libres), e.w('A.BIN', libres * e.cl))
        e.refus('FSInfo %s : pas plus' % quoi, e.w('B.BIN', 1))
        e.sain('S125b ' + quoi)
        e.jeter()


def S125c(noyau):
    """S125 (§5) : coupure au milieu (la carte photographiée à des instants tirés dans un remplacement, un refus, un mkdir) : ancien fichier entier ou nouveau complet, aucun cluster partagé."""
    CL = 512
    e = E13('S125c', 'petit', libres=eparpilles(40), fichiers=[('OLD.BIN', motif(10 * CL, 2))]).boot()
    b = e.banc
    vieux = e.contenus['OLD.BIN']
    mauvais, n, permis = [], [0], [vieux]

    def photo(k, t):
        if k % 3:
            return
        n[0] += 1
        g = e.fat()
        try:
            a, doubles = g.arbre()
            tous = [c for v in a.values() for c in v[1]]
            if len(tous) != len(set(tous)):
                mauvais.append('clusters partagés')
            if any(g.fat[c] == 0 for c in tous):
                mauvais.append('cluster d\'un fichier marqué libre')
            x = g.contenu(a['OLD.BIN']) if 'OLD.BIN' in a else None
            if x not in permis:
                mauvais.append('OLD.BIN ni ancien ni nouveau (%s octets)' % (x and len(x)))
        except (ValueError, KeyError) as ex:
            mauvais.append('illisible : %s' % ex)
    for taille, graine in ((20 * CL, 9), (60 * CL, 10), (5 * CL, 11)):
        nouveau = motif(taille, graine)
        permis[:] = [e.m.get('OLD.BIN', vieux), nouveau] if taille <= e.libres() * CL else [e.m.get('OLD.BIN', vieux)]
        e.w('OLD.BIN', taille, graine=graine, morceau=600, chaque=photo)
    e.ok('%d photos pendant les écritures : ancien entier ou nouveau complet, rien de partagé' % n[0], not mauvais and n[0] > 20, '%s' % sorted(set(mauvais))[:5])
    e.sain('S125c')
    e.jeter()


# ====================================================================================================== S126 : le Terminal
class ETerm(E8.EssaiE):
    def __init__(s, nom, img):
        s.nom = nom
        s.res, s.notes = [], []
        s.vu, s.p, s.fnum = 0, None, {}
        s.raison, s.table, s.t0 = '', {}, time.time()
        s.img = img
        s.banc = B8.Banc8(img)
        s.api8 = s.api6 = False
        s.pilotes = 0
        s.x0, s.y0 = 45, 62
        s.sorties_vues = 0
        s.m = s.zone = s.base = s.casse_nom = s.dernier = None
        s.vus = set()


def S126(noyau):
    """S126 : le Terminal sur la carte de Téo pleine (4 clusters libres) : cp, « > », « >> » : 15 s au plus la première fois, 2 s ensuite ; messages inchangés."""
    old = b''.join(b'ligne %04d de OLD\n' % i for i in range(455))
    src = b''.join(b'ligne %04d de SRC\n' % i for i in range(2000))
    img, ch = fabriquer('S126', 'teo', 4, [('OLD.TXT', old), ('SRC.TXT', src)], terminal=True)
    e = ETerm('S126', img)
    FAITS.append(e)
    e.boot_t()
    b = e.banc

    def commande(texte, maxi):
        e.efface()
        e.taper_t(texte)
        c0 = b.cpu.cycles
        e.entree_t()
        for _ in range(int(400 * 60 / 3)):
            l, c, a = e.lt()
            if e._invite(l, c) and c[0] > 0:
                break
            b.images(3)
        t = (b.cpu.cycles - c0) / SEC
        sortie = l[1:c[0]] if c else l
        e.note('%s : %.2f s ; %s' % (texte, t, sortie))
        e.ok('%s : %g s au plus' % (texte, maxi), t <= maxi, '%.2f s' % t)
        return sortie
    e.egal('cp src.txt old.txt', commande('cp src.txt old.txt', 15), ['OLD.TXT : carte pleine'])
    e.egal('cat src.txt > old.txt', commande('cat src.txt > old.txt', 2), ['OLD.TXT : carte pleine'])
    e.egal('echo x >> src.txt', commande('echo x >> src.txt', 2), ['SRC.TXT : carte pleine'])
    e.egal('cp src.txt neuf.txt', commande('cp src.txt neuf.txt', 2), ['NEUF.TXT : carte pleine'])
    b.images(3)
    ck = img + '.fin'
    subprocess.run(['cp', '-c', img, ck], check=True)
    with open(ck, 'r+b') as f:
        for lba, sec in b.card.sectors.items():
            f.seek(lba * 512)
            f.write(sec)
    e.ok('OLD.TXT et SRC.TXT intacts, NEUF.TXT absent', SD8.mtype(ck, 'OLD.TXT') == old and SD8.mtype(ck, 'SRC.TXT') == src and SD8.mtype(ck, 'NEUF.TXT') is None)
    rc, txt = SD8.fsck(ck)
    e.ok('fsck.fat -n propre', rc == 0 and 'Reclaim' not in txt, txt[:300])
    os.remove(ck)
    os.remove(img)


SCENARIOS = [S112, S112b, S113a, S113b, S114a, S114b, S115a, S115b, S116, S117, S118a, S118b, S119a, S119b, S119c, S119d, S119e, S120, S121, S121b, S122a, S122b, S122c, S122d, S123a, S123b, S123c,
             S124a, S124b, S124c, S124d, S124e, S124f, S125a, S125b, S125c, S126]


def imx(nom, source):
    c = os.path.join(P8.GEN, nom + '.c')
    with open(c, 'w') as f:
        f.write(source)
    s = os.path.join(P8.GEN, nom + '.s')
    P8._lancer([P8.CC, '-I', os.path.join(IRCH, 'lib'), '-o', s, c], nom, 'cc')
    P8._lancer([P8.AS, '-I', os.path.join(IRCH, 'lib'), s, os.path.join(P8.GEN, nom + '.IMX')], nom, 'as')


def outils():
    """PLEINE.IRX, OTE.IMX, RIEN.IMX et OUVERT.IMX dans gen/."""
    P8.compiler('PLEINE', open(os.path.join(P8.SRC, 'PLEINE.c')).read(), depart=os.path.join(IRCH, 'lib', 'irx0.s'), avec_lib=True)
    imx('OTE', '#include "libc.h"\nint main() { supprimer("OTE.BIN"); return 0; }\n')
    imx('RIEN', 'int main() { return 0; }\n')
    # crée un fichier, y écrit 3 000 octets et rend la main SANS fermer
    imx('OUVERT', '#include "libc.h"\nint main() { int i; if (!creer("RESTE.BIN")) return 1; for (i = 0; i < 3000; i++) ecrire(65); return 0; }\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=None)
    ap.add_argument('--reference', default=os.environ.get('IRCH_REF'))
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join('%s : %s' % (f.__name__, (f.__doc__ or '').strip().split('\n')[0]) for f in SCENARIOS))
        return 0
    OPTS.update(noyau=os.path.abspath(a.noyau), apps=os.path.abspath(a.apps or os.path.dirname(os.path.abspath(a.noyau))), ref=a.reference and os.path.abspath(a.reference))
    T.CFG['apps'] = OPTS['apps']
    BA.CA.principal_verifie()
    outils()
    choisis = [f for f in SCENARIOS if not a.noms or any(f.__name__ == n or f.__name__.rstrip('abcdef') == n for n in a.noms)]
    total = []
    for f in choisis:
        print('== %s' % inspect.getdoc(f).split('\n')[0], flush=True)
        t0 = time.time()
        del FAITS[:]
        vus = []
        try:
            f(OPTS['noyau'])
        except Exception as ex:
            if not isinstance(ex, S8.Bloque):
                traceback.print_exc()
            total.append((False, f.__name__ + ' : interrompu', repr(ex)[:300]))
            print('   ÉCHEC %s interrompu : %r' % (f.__name__, ex), flush=True)
        for e in FAITS:
            if not any(e.res is v for v in vus):
                vus.append(e.res)
                total += [(c, '%s %s' % (f.__name__, t_), d) for c, t_, d in e.res]
            if isinstance(e, E13):
                e.jeter()
        print('   (%.0f s)' % (time.time() - t0), flush=True)
    bons = sum(1 for r in total if r[0])
    print('== échecs :')
    for c, t_, d in total:
        if not c:
            print('   %s : %s' % (t_, d[:300]))
    print('== bilan : %d / %d cas OK' % (bons, len(total)))
    return 0 if bons == len(total) and total else 1


if __name__ == '__main__':
    sys.exit(main())
