#!/usr/bin/env python3
"""scenarios_musique.py : le lecteur de musique MUSIQUE.IRX (lot J1), écrit d'après le CONTRAT (rapport 37) et la disposition donnée par l'auteur, sans lire
le programme.

    python3 scenarios_musique.py --noyau /chemin/IRCHYS.IMX --apps /chemin/build/os [--liste] [--faute NOM] [Z01 Z02 ...]

Le banc ne regarde que le SON (les mots écrits dans AUD_DATA, les écritures de AUD_CTRL, les échantillons joués par la file de l'émulateur), l'ÉCRAN, l'UART et
la CARTE. Il fabrique lui-même les .WAV et calcule chaque mot attendu (`joues`, `tramer`, `mots`).

--faute NOM fausse exprès le MODÈLE, pour prouver que le banc voit les écarts : « stereo » ((L+R)/2 arrondi vers zéro), « tramage » (pas de report
d'erreur), « silence » (échantillon seul suivi de 0x00), « interp » (m(N) = 0 au lieu de m(N-1)), « saut » (un saut garde l'erreur du tramage),
« volume » (AUD_CTRL[6:4] = 7 - volume), « repli » (gain de repliement attendu décalé de 2 dB)."""
import argparse
import os
import random
import struct
import sys
import time
import traceback

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
for _d in (ICI, os.path.join(ICI, '..', 'os'), os.path.join(ICI, '..', 'terminal'), os.path.join(ICI, '..', 'video')):
    sys.path.insert(0, _d)
import numpy as np                # noqa: E402
import scenarios_fichiers as SF   # noqa: E402  (la machine, la lecture de l'écran, les menus, les cartes fragmentées)
import sdcard8 as SD              # noqa: E402
import films as FI                # noqa: E402

BA = SF.BA
NOIR, BLANC = SF.NOIR, SF.BLANC
SF.SORTIE = os.path.join(ICI, 'sortie')
NOYAU = APPS = None
FAUTE = None

FE = 15750
HZ = 25_200_000
PERIODE = 1600                    # cycles par échantillon joué
VERT = 0x07E0
ESPACE, ECHAP, ENTREE = 0x2C, 0x29, 0x28
PGHAUT, PGBAS, DROITE, GAUCHE, BAS, HAUT = 0x4B, 0x4E, 0x4F, 0x50, 0x51, 0x52
L0, H0 = 400, 260


# ======================================================================================================
#  Le modèle : les .WAV et ce qu'ils doivent donner
# ======================================================================================================
def morceau(nom, corps, taille=None):
    n = len(corps) if taille is None else taille
    return nom + struct.pack('<I', n) + corps + (b'\0' if len(corps) & 1 else b'')


def entete_fmt(F, voies, bits, forme=1, long=16, sous=1):
    al = voies * ((bits + 7) // 8)
    f = struct.pack('<HHIIHH', forme, voies, F, F * al & 0xFFFFFFFF, al, bits)
    if long == 18:
        f += struct.pack('<H', 0)
    elif long == 40:
        f += struct.pack('<HHIH', 22, bits, 3 if voies == 2 else 4, sous) + bytes.fromhex('000000001000800000aa00389b71')
    return f[:long]


def riff(*morceaux, forme=b'WAVE'):
    c = b''.join(morceaux)
    return b'RIFF' + struct.pack('<I', len(c) + 4) + forme + c


def wav(F, voies, bits, data, long=16, avant=b'', entre=b'', apres=b'', taille=None, data_d_abord=False):
    forme = 0xFFFE if long == 40 else 1
    f = morceau(b'fmt ', entete_fmt(F, voies, bits, forme, long))
    d = morceau(b'data', data, taille)
    if data_d_abord:
        return riff(avant, d, entre, f, apres)
    return riff(avant, f, entre, d, apres)


def alea(trames, voies, bits, graine):
    """Du bruit sur toute l'échelle : chaque position est reconnaissable et les arrondis négatifs sont exercés."""
    return np.random.RandomState(graine).randint(0, 256, trames * voies * bits // 8, np.uint8).tobytes()


def sinus(F, secondes, freq, ampl=12000, voies=2):
    t = np.arange(int(F * secondes))
    x = np.round(ampl * np.sin(2 * np.pi * freq * t / F)).astype('<i2')
    return np.repeat(x[:, None], voies, 1).tobytes()


def mono16(data, voies, bits):
    """m(i) pour les trames entières présentes."""
    al = voies * bits // 8
    n = len(data) // al
    if bits == 16:
        x = np.frombuffer(data[:n * al], '<i2').astype(np.int64)
    else:
        x = (np.frombuffer(data[:n * al], np.uint8).astype(np.int64) - 128) * 256
    if voies == 2:
        s = x[0::2] + x[1::2]
        return np.sign(s) * (np.abs(s) // 2) if FAUTE == 'stereo' else s >> 1
    return x


def joues(m, F):
    """y(n), n < floor(N x 15750 / F)."""
    N = len(m)
    n = N * FE // F
    if not n:
        return np.zeros(0, np.int64)
    if F >= FE:
        cumul = np.concatenate([[0], np.cumsum(m)]) * FE
        md = np.append(m, 0)

        def integrale(t):                                      # de 0 à t, en 1/15750 de trame
            i, r = t // FE, t % FE
            return cumul[i] + md[i] * r
        a = np.arange(n, dtype=np.int64) * F
        return (integrale(a + F) - integrale(a)) // F
    p = np.arange(n, dtype=np.int64) * F
    i, r = p // FE, p % FE
    md = np.append(m, 0 if FAUTE == 'interp' else m[-1])
    return (md[i] * (FE - r) + md[i + 1] * r) // FE


def tramer(y, e=0):
    out = bytearray(len(y))
    for k, v in enumerate(y.tolist()):
        v = min(v + e, 32767)
        out[k] = (v >> 8) + 128
        e = 0 if FAUTE == 'tramage' else v & 255
    return bytes(out)


def mots(octets):
    """Les octets envoyés à AUD_DATA, octet haut d'abord : un dernier échantillon seul est suivi de 0x80."""
    return octets + (b'\x00' if FAUTE == 'silence' else b'\x80') if len(octets) & 1 else octets


class Piste:
    """Un .WAV fabriqué et ce qu'il doit donner."""

    def __init__(self, F, voies, bits, data, octets=None, presents=None, **kw):
        self.F = F
        self.octets = wav(F, voies, bits, data, **kw) if octets is None else octets
        self.y = joues(mono16(data if presents is None else presents, voies, bits), F)
        self.n = len(self.y)
        self.son = tramer(self.y)
        self.total = self.n // FE

    def depuis(self, s):
        """Les octets attendus après un saut à la seconde s."""
        d = FE * s
        if FAUTE == 'saut' and s:
            return tramer(self.y[d:], 255)
        return tramer(self.y[d:])


def bruit(secondes, graine, F=FE, voies=1, bits=8):
    n = int(F * secondes)
    return Piste(F, voies, bits, alea(n, voies, bits, graine))


def mss(s):
    return '%d:%02d' % (s // 60, s % 60)


# ======================================================================================================
#  La machine et l'essai
# ======================================================================================================
class Machine(SF.Banc):
    def __init__(self, img):
        super().__init__(img)
        self.aud = bytearray()        # tout ce qui a été écrit dans AUD_DATA
        self.ctrl = []                # (cycle, longueur de aud, valeur) : les écritures de AUD_CTRL
        self.sous_debits = 0          # AUD_STAT lu avec le bit 15
        ecrire, lire = self.cpu.io_write, self.cpu.io_read

        def io_write(r, v):
            if r == 0x71:
                self.aud += bytes((v >> 8 & 255, v & 255))
            elif r == 0x70:
                self.ctrl.append((self.cpu.cycles, len(self.aud), v))
            ecrire(r, v)

        def io_read(r):
            v = lire(r)
            if r == 0x72 and v & 0x8000:
                self.sous_debits += 1
            return v
        self.cpu.io_write = io_write
        self.cpu.io_read = io_read

    def brider(self, ko_s):
        """Carte microSD qui donne au plus ko_s Ko/s : le jeton de chaque secteur d'une lecture multiple se fait attendre."""
        card, origine, cpu = self.card, self.card.exchange, self.cpu
        par_secteur = 512 * HZ // (ko_s * 1000)
        etat = [0]

        def echange(b):
            if b == 0xFF and card.cs and card.stream is not None and not card.out and not card.cmdbuf:
                if cpu.cycles < etat[0]:
                    return 0xFF
                etat[0] = max(etat[0], cpu.cycles - par_secteur // 4) + par_secteur
            return origine(b)
        card.exchange = echange


class Essai(SF.Essai):
    def __init__(self, nom):
        super().__init__(nom)
        self.i = 0                    # échantillons de audio_out déjà lus
        self.ech = bytearray()        # échantillons joués
        self.cyc = []                 # leur cycle
        self.trous = 0                # échantillons manquants entre deux joués
        self.attente = 0
        self.L, self.H = L0, H0

    # ---- la carte ----
    def carte(self, fichiers=None, demarre=('MUSIQUE.IRX',), apps=(), dossiers=None, apres=None, size_mb=40):
        os.makedirs(BA.BUILD, exist_ok=True)
        img = os.path.join(BA.BUILD, '%s_%d.img' % (self.nom, len(self.imgs)))
        self.imgs.append(img)

        def app(n):
            with open(os.path.join(APPS, n), 'rb') as fh:
                return fh.read()
        with open(NOYAU, 'rb') as fh:
            racine = {'IRCHYS.IMX': fh.read(), 'DEMARRE.TXT': ('\r\n'.join(demarre) + '\r\n').encode('latin-1'), 'MUSIQUE.IRX': app('MUSIQUE.IRX')}
        if os.path.exists(os.path.join(APPS, 'MUSIQUE.BK2')):
            racine['MUSIQUE.BK2'] = app('MUSIQUE.BK2')
        for n in apps:
            if n == 'BIN':
                continue
            racine[n] = app(n)
        racine.update(fichiers or {})
        ent = [('lot', list(racine.items()), '')]
        if 'BIN' in apps:
            ent += [('d', 'BIN'), ('lot', [(f, app(os.path.join('BIN', f))) for f in sorted(os.listdir(os.path.join(APPS, 'BIN')))], 'BIN')]
        for d, contenu in (dossiers or {}).items():
            ent += [('d', d)] + ([('lot', list(contenu.items()), d)] if contenu else [])
        SD.creer(img, ent, size_mb=size_mb)
        if apres:
            apres(img)
        return img

    def demarrer(self, fichiers=None, attente=60, debit=None, **kw):
        img = self.carte(fichiers, **kw)
        self.b = Machine(img)
        if debit:
            self.b.brider(debit)
        self.p = (640, 360)
        self.i, self.ech, self.cyc, self.trous, self.attente = 0, bytearray(), [], 0, 0
        self.L, self.H = L0, H0
        self.b.souris(0, 0, 0)
        self.b.images(1)
        self.b.demarrer(max_images=900)
        self.b.images(attente)
        self.f = SF.Fen(40, 40, L0, H0)
        self.garer()
        return self.f

    # ---- le son ----
    def lire_son(self):
        cpu = self.b.cpu
        cpu.audio_update()
        a = cpu.audio_out
        for j in range(self.i, len(a)):
            t, s = a[j]
            if s is None:
                if self.ech:
                    self.attente += 1
            else:
                self.trous += self.attente
                self.attente = 0
                self.ech.append(s)
                self.cyc.append(t)
        self.i = len(a)
        return len(self.ech)

    def marque(self):
        """(échantillons joués, octets envoyés)"""
        return self.lire_son(), len(self.b.aud)

    def att(self, n):
        self.b.images(n)
        self.lire_son()

    def fin_du_son(self, calme=45, maxi=20000, pas=5):
        """Attend que plus rien ne soit joué pendant `calme` images."""
        n, k, total = self.lire_son(), 0, 0
        while k < calme and total < maxi:
            self.att(pas)
            total += pas
            m = self.lire_son()
            k = k + pas if m == n else 0
            n = m
        return n

    def joue_depuis(self, m):
        self.lire_son()
        return bytes(self.ech[m[0]:])

    def envoye_depuis(self, m):
        return bytes(self.b.aud[m[1]:])

    def son_egal(self, texte, vu, attendu):
        return self.ok('%s : %d échantillons au mot près' % (texte, len(attendu)), vu == attendu, diff(vu, attendu))

    def silence(self, texte, images=30, delai=6):
        self.att(delai)
        n, k = self.lire_son(), len(self.b.aud)
        self.att(images)
        return self.ok('%s : plus aucun échantillon joué ni mot envoyé' % texte, self.lire_son() == n and len(self.b.aud) == k,
                       '%d échantillons, %d mots en %d images' % (self.lire_son() - n, (len(self.b.aud) - k) // 2, images))

    def sonne(self, texte, images=20, delai=10):
        self.att(delai)
        n = self.lire_son()
        self.att(images)
        vu = self.lire_son() - n
        return self.ok('%s : le son joue' % texte, vu > images * 262 * 0.8, '%d échantillons en %d images' % (vu, images))

    def eteinte(self, texte):
        """Ampli éteint et file vidée."""
        self.lire_son()
        c = self.b.cpu
        return self.ok('%s : ampli éteint et file vidée' % texte, c.aud_amp == 0 and len(c.aud_fifo) == 0,
                       'AMP = %d, PLAY = %d, %d mots dans la file' % (c.aud_amp, c.aud_play, len(c.aud_fifo)))

    # ---- l'écran ----
    def zm(self):
        img = self.b.ecran565()
        return img[self.f.zy:self.f.zy + self.H, self.f.zx:self.f.zx + self.L]

    def nom_lu(self, z=None):
        z = self.zm() if z is None else z
        return SF.lire_texte(z, 8, (2, 3, 1, 0, 4), 28).rstrip()

    def temps_lu(self, z=None):
        z = self.zm() if z is None else z
        return SF.lire_texte(z, self.L - 8 - 8 * 15, (2, 3, 1, 0, 4), 15).strip()

    def message_lu(self, z=None):
        z = self.zm() if z is None else z
        return SF.lire_texte(z, 8, (60, 61, 59), (self.L - 16) // 8).rstrip()

    def nlignes(self):
        return (self.H - 130) // 16

    def lignes(self, z=None):
        """[(nom, chargé, choisie)] des lignes visibles."""
        z = self.zm() if z is None else z
        out = []
        for k in range(self.nlignes()):
            y = 102 + 16 * k
            t = SF.lire_texte(z, 8, (y, y + 1, y + 2, y - 1), 20)
            nom = t[2:].rstrip()
            if nom:
                out.append((nom, t.startswith('\xbb'), int(z[y + 8, 3]) != BLANC))
        return out

    def bouton_lu(self, x, largeur, z=None):
        z = self.zm() if z is None else z
        return SF.lire_texte(z[:, x:x + largeur], 4, (self.H - 22, self.H - 23, self.H - 21), (largeur - 8) // 8).strip() or \
            SF.lire_texte(z[:, x:x + largeur], (largeur % 8) // 2, (self.H - 22, self.H - 23, self.H - 21), largeur // 8).strip()

    def texte_dans_fenetre(self, texte):
        return SF.chercher(self.zm(), texte, 0, 0, self.L, self.H, (NOIR, BLANC)) is not None

    def volume_lu(self):
        return SF.lire_texte(self.zm(), 324, (self.H - 22, self.H - 23, self.H - 21), 6).strip()

    def barre(self):
        """Colonnes remplies en bleu de la barre."""
        li = self.zm()[27, 9:self.L - 9]
        r, v, bl = li >> 11, li >> 5 & 63, li & 31
        return int(((bl > 18) & (r < 14) & (v < 32)).sum())

    def forme(self, z=None):
        z = self.zm() if z is None else z
        return z[36:100, 8:self.L - 8] == VERT

    # ---- les gestes ----
    def clic_f(self, x, y):
        self.clic(self.f.zx + x, self.f.zy + y)
        self.garer()

    def clic_ligne(self, k):
        self.clic_f(100, 102 + 16 * k + 8)

    def bouton(self, nom):
        x = {'prec': 32, 'jouer': 92, 'suiv': 152, 'moins': 192, 'plus': 220, 'rep': 276}[nom]
        self.clic_f(x, self.H - 14)

    def clic_barre(self, x):
        self.clic_f(x, 27)

    def k(self, hid):
        self.touche(hid)

    def car(self, c):
        self.b.taper(c)
        self.b.images(2)

    def choisir(self, k):
        """Au clavier : choisit la ligne k (rang dans toute la liste)."""
        for _ in range(k // 4 + 45):
            self.b.touche(PGHAUT, duree=1)
            if k // 4 + 45 and self.lignes() and self.lignes()[0][2] and _ >= 1:
                break
        for _ in range(k):
            self.b.touche(BAS, duree=1)
        self.b.images(3)

    def jouer_ligne(self, k):
        """Ferme la boucle : choisit au clavier puis Entrée."""
        self.choisir(k)
        self.k(ENTREE)


def diff(vu, attendu):
    if vu == attendu:
        return ''
    n = min(len(vu), len(attendu))
    a, b = np.frombuffer(vu[:n], np.uint8), np.frombuffer(attendu[:n], np.uint8)
    d = np.flatnonzero(a != b)
    i = int(d[0]) if len(d) else n
    ou = attendu.find(vu[i:i + 24]) if len(vu) >= i + 24 else -1
    return 'attendu %d, vu %d ; premier écart à l\'échantillon %d : attendu %s, vu %s ; %d différents%s' % (
        len(attendu), len(vu), i, attendu[i:i + 8].hex(), vu[i:i + 8].hex(), len(d),
        ' ; ce qui est vu là est à la position %d de l\'attendu' % ou if ou >= 0 else '')


def rep(e, mode):
    """Au départ « tout » ; R : un, rien."""
    for _ in range({'tout': 0, 'un': 1, 'rien': 2}[mode]):
        e.car('r')


# ======================================================================================================
#  Les scénarios
# ======================================================================================================
def enchainer(e, pistes, texte):
    """pistes : {nom: (description, Piste)} dans l'ordre des codes ; la première est jouée, « rien » arrête après la dernière : tout s'enchaîne."""
    e.demarrer({n: p.octets for n, (_, p) in pistes.items()})
    rep(e, 'rien')
    m = e.marque()
    e.clic_ligne(0)
    e.fin_du_son()
    envoye, joue = e.envoye_depuis(m), e.joue_depuis(m)
    i = j = 0
    for n, (d, p) in pistes.items():
        att = mots(p.son)
        if not e.ok('%s (%s) : %d mots envoyés à AUD_DATA, au mot près' % (n, d, len(att) // 2), envoye[i:i + len(att)] == att,
                    diff(envoye[i:i + len(att)], att)):
            k = envoye.find(att[:16], i)
            if k < 0:
                break
            i = k
        i += len(att)
        if e.ok('%s : joué en entier, %d échantillons (durée %.4f s)' % (n, p.n, p.n / FE), joue[j:j + len(att)] == att, diff(joue[j:j + len(att)], att)):
            pass
        else:
            k = joue.find(att[:32], j)
            j = k if k >= 0 else j
        j += len(att)
    e.egal('%s : rien de plus envoyé' % texte, len(envoye) - i, 0)
    e.egal('%s : rien de plus joué' % texte, len(joue) - j, 0)
    e.ok('%s : titre « (fini) » sur le dernier' % texte, e.nom_lu().endswith('%s (fini)' % list(pistes)[-1]), e.nom_lu())


FREQS = (8000, 11025, 15749, 15750, 15751, 16000, 22050, 32000, 44100, 48000)


def _formats(nom, bits):
    e = Essai(nom)
    pistes = {}
    for i, F in enumerate(FREQS):
        for v in (1, 2):
            n = F // 5 + 1 + i          # des longueurs qui ne tombent pas juste
            if F < FE:                  # le dernier échantillon joué interpole au-delà de la dernière trame : m(N) = m(N - 1) se voit
                n = max(range(n, n + 64), key=lambda k: (k * FE // F - 1) * F - (k - 1) * FE)
            data = alea(n - 1, v, bits, 100 * i + v + bits) + (struct.pack('<h', 30000) if bits == 16 else b'\xfa') * v
            pistes['%c%c.WAV' % (65 + i, 48 + v)] = ('%d Hz, %d bits, %d voie(s)' % (F, bits, v), Piste(F, v, bits, data))
    enchainer(e, pistes, '%d bits' % bits)


def Z01_formats_16():
    """§1 : PCM 16 bits mono et stéréo, 10 fréquences de 8 000 à 48 000 Hz : chaque mot d'AUD_DATA, la durée."""
    _formats('Z01_formats_16', 16)


def Z02_formats_8():
    """§1 : PCM 8 bits, pareil."""
    _formats('Z02_formats_8', 8)


def Z03_entetes():
    """§1 : en-têtes fmt de 16, 18, 40 ; morceaux LIST, fact, inconnus, impairs, dans tous les ordres ; data impaire, coupée, taille menteuse."""
    e = Essai('Z03_entetes')
    n = 4001
    d16, d8 = alea(n, 2, 16, 7), alea(n, 1, 8, 8)
    lst = morceau(b'LIST', b'INFOISFT\x05\0\0\0Lavf\0')                 # 17 octets : impair, avec son octet de bourrage
    fact = morceau(b'fact', struct.pack('<I', n))
    junk = morceau(b'JUNK', bytes(1001))
    gros = morceau(b'JUNK', bytes(70001))                               # data à plus de 64 Ko du début
    queue = morceau(b'LIST', b'INFO' + bytes(range(200)) * 4)
    p = {}

    def aj(nom, desc, data, F=22050, v=2, bits=16, presents=None, octets=None, **kw):
        p[nom] = (desc, Piste(F, v, bits, data, presents=presents, octets=octets, **kw))
    aj('A.WAV', 'fmt 16', d16)
    aj('B.WAV', 'fmt 18', d16, long=18)
    aj('C.WAV', 'fmt 40 extensible PCM', d16, long=40)
    aj('D.WAV', 'LIST impair et fact avant fmt', d16, avant=lst + fact)
    aj('E.WAV', 'JUNK, LIST, fact entre fmt et data', d16, entre=junk + lst + fact)
    aj('F.WAV', 'LIST après data : ne se joue pas', d16, apres=queue)
    aj('G.WAV', 'data avant fmt', d16, data_d_abord=True, entre=lst)
    aj('H.WAV', 'data à 70 Ko du début', d16, avant=gros)
    aj('I.WAV', 'data 8 bits mono impaire + LIST', d8, F=11025, v=1, bits=8, apres=lst)
    aj('J.WAV', 'data avec 3 octets en trop (trame incomplète)', d16[:8000] + b'\x7f\x7f\x7f', apres=queue)
    coupe = wav(22050, 2, 16, d16)
    aj('K.WAV', 'fichier coupé au milieu de data', d16, presents=d16[:9999], octets=coupe[:44 + 9999])
    aj('L.WAV', 'data annonce 0xFFFFFFF0 octets', d16[:6000], taille=0xFFFFFFF0)
    aj('M.WAV', 'data annonce plus que le fichier : l\'octet de bourrage en fait partie', d8, F=44100, v=1, bits=8, taille=900000, presents=d8 + b'\0')
    aj('N.WAV', '8 bits stéréo, fmt 18, 48 kHz', alea(9601, 2, 8, 9), F=48000, bits=8, long=18)
    enchainer(e, p, 'en-têtes')


def _refus():
    d = alea(2000, 1, 16, 5)
    bon = wav(22050, 1, 16, d)

    def f(forme=1, voies=1, F=22050, bits=16, long=16, sous=1):
        return riff(morceau(b'fmt ', entete_fmt(F, voies, bits, forme, long, sous)), morceau(b'data', d))
    return [('B00.WAV', 'fichier vide', b''), ('B01.WAV', '« RIFF » seul', b'RIFF'), ('B02.WAV', 'du texte', b'ceci n\'est pas un son\r\n' * 40),
            ('B03.WAV', 'RIFF AVI', riff(morceau(b'fmt ', entete_fmt(22050, 1, 16)), morceau(b'data', d), forme=b'AVI ')),
            ('B04.WAV', 'virgule flottante (3)', f(forme=3, bits=32)), ('B05.WAV', 'loi A (6)', f(forme=6, bits=8)),
            ('B06.WAV', '24 bits', f(bits=24)), ('B07.WAV', '32 bits entiers', f(bits=32)), ('B08.WAV', '3 voies', f(voies=3)),
            ('B09.WAV', '0 voie', f(voies=0)), ('B10.WAV', '7 999 Hz', f(F=7999)), ('B11.WAV', '48 001 Hz', f(F=48001)),
            ('B12.WAV', '96 000 Hz', f(F=96000)), ('B13.WAV', 'extensible à sous-format flottant', f(forme=0xFFFE, long=40, sous=3)),
            ('B14.WAV', 'sans data', riff(morceau(b'fmt ', entete_fmt(22050, 1, 16)))), ('B15.WAV', 'sans fmt', riff(morceau(b'data', d))),
            ('B16.WAV', 'fmt de 14 octets', riff(morceau(b'fmt ', entete_fmt(22050, 1, 16)[:14]), morceau(b'data', d))),
            ('B17.WAV', 'coupé dans l\'en-tête', bon[:30]), ('B18.WAV', '4 bits', f(bits=4)),
            ('B19.WAV', 'morceau de taille folle avant data', riff(morceau(b'fmt ', entete_fmt(22050, 1, 16)), b'JUNK\xf0\xff\xff\xff', morceau(b'data', d)))]


def _refus_lot(nom, lot, final):
    e = Essai(nom)
    bon = bruit(0.3, 11)
    fichiers = {n: o for n, _, o in lot}
    fichiers['Z.WAV'] = bon.octets
    e.demarrer(fichiers)
    rep(e, 'rien')
    for k, (n, d, _) in enumerate(lot):
        m = e.marque()
        if k < e.nlignes():
            e.clic_ligne(k)
        else:
            e.jouer_ligne(k)
        e.att(20)
        msg = e.message_lu()
        e.ok('%s (%s) : « format non reconnu », pas un mot de son' % (n, d), msg == 'format non reconnu' and not e.envoye_depuis(m),
             'message « %s », titre « %s », %d mots envoyés' % (msg, e.nom_lu(), len(e.envoye_depuis(m)) // 2))
    if final:
        m = e.marque()
        e.jouer_ligne(len(lot))
        e.fin_du_son()
        e.son_egal('un bon fichier joue après tous les refus', e.joue_depuis(m), mots(bon.son))


def Z04a_refus():
    """§1 : les fichiers faux ou vides (première moitié) : « format non reconnu »."""
    _refus_lot('Z04a_refus', _refus()[:10], False)


def Z04b_refus():
    """§1 : les fichiers faux (seconde moitié), puis un bon."""
    _refus_lot('Z04b_refus', _refus()[10:], True)


def Z04c_illisible():
    """§5 : un fichier illisible arrête l'enchaînement ; un fichier sans aucune trame ne fait pas planter ; fichier effacé entre-temps."""
    e = Essai('Z04c_illisible')
    a, c = bruit(0.4, 1), bruit(0.4, 2)
    e.demarrer({'A.WAV': a.octets, 'B.WAV': b'pas un son', 'C.WAV': c.octets, 'D.WAV': wav(22050, 1, 16, b'')})
    m = e.marque()
    e.clic_ligne(0)
    e.fin_du_son(calme=90)
    e.son_egal('« Rép. tout » : A seul, l\'enchaînement s\'arrête sur B illisible (C n\'est pas joué)', e.joue_depuis(m), mots(a.son))
    e.egal('message', e.message_lu(), 'format non reconnu')
    m = e.marque()
    rep(e, 'rien')
    e.clic_ligne(3)
    e.att(60)
    e.ok('WAV sans aucune trame : rien n\'est joué (titre « %s », message « %s »)' % (e.nom_lu(), e.message_lu()), not e.joue_depuis(m),
         '%d échantillons' % len(e.joue_depuis(m)))
    m = e.marque()
    e.clic_ligne(2)
    e.fin_du_son()
    e.son_egal('puis C joue', e.joue_depuis(m), mots(c.son))


# ---- le spectre ----
def spectre(x):
    x = x - x.mean()
    w = np.blackman(len(x))
    N = 8 * len(x)                     # complété par des zéros : la hauteur d'un pic ne dépend plus de sa place entre deux raies
    return np.abs(np.fft.rfft(x * w, N)) * 2 / w.sum(), np.fft.rfftfreq(N, 1 / FE)


TONS = (100, 200, 400, 700, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 4500, 5000, 5500, 6000, 6500, 7000)


def _jouer_une(e, p, texte, mode='rien'):
    e.demarrer({'S.WAV': p.octets})
    rep(e, mode)
    m = e.marque()
    e.clic_ligne(0)
    e.fin_du_son()
    vu = e.joue_depuis(m)
    e.son_egal(texte, vu, mots(p.son))
    return vu


def Z05_balayage():
    """§4 : 44,1 kHz, sons de 100 Hz à 7 kHz : tout ce qui n'est pas le son d'origine sous -33 dB jusqu'à 5 kHz, sous -28 dB jusqu'à 7 kHz."""
    e = Essai('Z05_balayage')
    d = 0.4
    data = b''.join(sinus(44100, d, f, 28000) for f in TONS)
    p = Piste(44100, 2, 16, data)
    vu = np.frombuffer(_jouer_une(e, p, 'le balayage'), np.uint8).astype(float) - 128
    n = int(FE * d)
    for k, f in enumerate(TONS):
        S, fr = spectre(vu[k * n + 200:(k + 1) * n - 200])
        fond = S[np.abs(fr - f) < 15].max()
        reste = np.where((np.abs(fr - f) > 15) & (fr > 20), S, 0)
        j = int(np.argmax(reste))
        db = 20 * np.log10(reste[j] / fond)
        seuil = -33 if f <= 5000 else -28
        e.ok('%d Hz : le plus fort parasite est sous %d dB (%.1f dB à %d Hz)' % (f, seuil, db, fr[j]), db < seuil, '%.1f dB à %.0f Hz' % (db, fr[j]))


def Z06_repliement():
    """§5 : gains annoncés de la moyenne : -0,6 dB à 3 kHz, -5,9 dB à 9 kHz (revenu à 6,75 kHz), -15,2 dB à 13 kHz (revenu à 2,75 kHz)."""
    e = Essai('Z06_repliement')
    cas = ((3000, 3000, -0.6), (9000, 6750, -5.9), (13000, 2750, -15.2))
    d, A = 0.5, 28000
    p = Piste(44100, 1, 16, b''.join(sinus(44100, d, f, A, 1) for f, _, _ in cas))
    vu = np.frombuffer(_jouer_une(e, p, 'les trois sons'), np.uint8).astype(float) - 128
    n = int(FE * d)
    for k, (f, g, gain) in enumerate(cas):
        S, fr = spectre(vu[k * n + 200:(k + 1) * n - 200])
        db = 20 * np.log10(S[np.abs(fr - g) < 8].max() / (A / 256))
        gain_att = gain + (2 if FAUTE == 'repli' else 0)
        e.ok('%d Hz : entendu à %d Hz à %.1f dB (annoncé %.1f)' % (f, g, db, gain_att), abs(db - gain_att) < 0.8, '%.2f dB' % db)


def Z07_duree_affichage():
    """§1, §2 : 10 s à 44,1 kHz stéréo : durée juste au cycle près, aucun trou, temps et total, barre, forme du son 15 fois par seconde au moins."""
    e = Essai('Z07_duree')
    n = 441000 + 777
    p = Piste(44100, 2, 16, alea(n, 2, 16, 21))
    e.demarrer({'BRUIT.WAV': p.octets, 'APLAT.WAV': wav(15750, 1, 16, bytes(2 * FE * 2))})
    e.egal('à l\'ouverture, titre', e.nom_lu(), 'Musique')
    e.egal('à l\'ouverture, pas de temps', e.temps_lu(), '')
    rep(e, 'rien')
    m = e.marque()
    e.trous, e.b.sous_debits = 0, 0
    e.clic_ligne(1)
    e.att(20)
    e.egal('nom du morceau', e.nom_lu(), 'BRUIT.WAV')
    e.egal('bouton pendant la lecture', e.bouton_lu(60, 64), 'Pause')
    for _ in range(3):
        e.att(110)
        z = e.zm()
        ecoule = len(e.joue_depuis(m)) // FE
        t = e.temps_lu(z)
        e.ok('temps « écoulé / total » (%s à %.2f s)' % (t, len(e.joue_depuis(m)) / FE),
             t in ('%s / %s' % (mss(s), mss(p.total)) for s in (ecoule - 1, ecoule)), t)
        dit = ecoule - 1 if t.startswith(mss(ecoule - 1) + ' ') else ecoule
        att = (e.L - 16) * dit // p.total
        bleu = int(e.barre())
        e.ok('barre : %d colonnes bleues pour %d attendues (temps affiché)' % (bleu, att), abs(bleu - att) <= 2, bleu)
    change, prec = 0, e.forme()
    for _ in range(120):
        e.att(1)
        v = e.forme()
        change += bool((v != prec).any())
        prec = v
    e.ok('la forme du son change %d fois en 2 s (15 par seconde au moins)' % change, change >= 30, change)
    lignes_occupees = int(e.forme().any(1).sum())
    e.ok('bruit : la forme occupe de la hauteur (%d lignes)' % lignes_occupees, lignes_occupees > 30, lignes_occupees)
    sd = e.b.sous_debits
    e.fin_du_son()
    vu = e.joue_depuis(m)
    e.son_egal('10 s', vu, mots(p.son))
    c = e.cyc[m[0]:]
    d = (c[-1] - c[0]) / HZ
    att = (len(mots(p.son)) - 1) / FE
    e.ok('durée juste : %.6f s du premier au dernier échantillon (attendu %.6f, à 0,01 %% près)' % (d, att), abs(d - att) <= 1e-4 * att, d - att)
    e.egal('aucun trou dans le son', e.trous, 0)
    e.ok('AUD_STAT[15] lu levé %d fois pendant les 8 premières secondes (1 admis : le départ)' % sd, sd <= 1, sd)
    e.egal('à la fin', e.nom_lu(), 'BRUIT.WAV (fini)')
    e.clic_ligne(0)
    e.att(40)
    plat = int(e.forme().any(1).sum())
    e.ok('silence : la forme est un trait (%d lignes)' % plat, 1 <= plat <= 3, plat)


def apres_saut(e, m, p, secondes, texte, images=25):
    """Après un saut : les mots envoyés reprennent le fichier à une des `secondes` attendues, puis la suite exacte, et cela s'entend vite."""
    e.att(images)
    env, joue = e.envoye_depuis(m), e.joue_depuis(m)
    for s in secondes:
        att = mots(p.depuis(s))
        cle = att[:96]
        i = env.find(cle)
        if i >= 0 and len(cle) == 96:
            bon = env[i:] == att[:len(env) - i]
            j = joue.find(cle[:64])
            return e.ok('%s : reprend à la seconde %d au mot près (%d mots), entendu après %.2f s' % (texte, s, (len(env) - i) // 2, max(j, 0) / FE),
                        bon and 0 <= j < FE // 3, diff(env[i:], att[:len(env) - i]) + ' ; entendu à %d' % j), s
    cherche = [s for s in range(p.total + 1) if len(p.depuis(s)) >= 96 and p.depuis(s)[:96] in env]
    e.ok('%s : reprend à la seconde %s au mot près' % (texte, ' ou '.join(map(str, secondes))), False,
         'vu : seconde(s) %s ; %d mots envoyés ; temps « %s »' % (cherche, len(env) // 2, e.temps_lu()))
    return False, secondes[0]


def seconde_jouee(e, m, base):
    return base + len(e.joue_depuis(m)) // FE


def Z08_barre_fleches():
    """§2, disposition : clic dans la barre (seconde (x-8) x total div (L-16)), flèches -5 s / +5 s, bornes, saut pendant la pause."""
    e = Essai('Z08_sauts')
    p = bruit(40.5, 33, F=22050, voies=2, bits=16)
    e.demarrer({'S.WAV': p.octets})
    rep(e, 'rien')
    m = e.marque()
    e.clic_ligne(0)
    e.att(60)
    base, depuis = 0, m
    for x in (200, 8, 391, 100, 300):
        s = (x - 8) * p.total // (e.L - 16)
        mm = e.marque()
        e.clic_barre(x)
        apres_saut(e, mm, p, [s], 'clic dans la barre en x = %d' % x)
        if x == 391:
            e.egal('temps affiché après ce saut', e.temps_lu().split(' / ')[0] in (mss(s), mss(min(s + 1, p.total))), True)
    for touche, nom, d in ((DROITE, '→', 5), (DROITE, '→', 5), (GAUCHE, '←', -5)):
        t = int(e.temps_lu().split(' / ')[0].split(':')[1])
        mm = e.marque()
        e.k(touche)
        apres_saut(e, mm, p, [max(0, t + d), max(0, t + d + 1)], 'flèche %s à %d s' % (nom, t))
    mm = e.marque()
    e.clic_barre(8)
    apres_saut(e, mm, p, [0], 'retour au début')
    mm = e.marque()
    e.k(GAUCHE)
    apres_saut(e, mm, p, [0], '← avant 5 s : au début')
    e.k(ESPACE)
    e.silence('pause')
    mm = e.marque()
    e.clic_barre(200)
    s = (200 - 8) * p.total // (e.L - 16)
    e.silence('saut pendant la pause')
    e.ok('saut pendant la pause : toujours « (pause) », temps %s' % mss(s), e.nom_lu() == 'S.WAV (pause)' and e.temps_lu().startswith(mss(s) + ' /'),
         (e.nom_lu(), e.temps_lu()))
    mm = e.marque()
    e.k(ESPACE)
    e.att(40)
    vu = e.joue_depuis(mm)
    e.ok('reprise après ce saut : le son est celui de la seconde %d, dès le premier échantillon' % s, vu and vu == p.depuis(s)[:len(vu)],
         diff(vu, p.depuis(s)[:len(vu)]))
    e.clic_barre(391)
    e.att(30)
    t = int(e.temps_lu().split(' / ')[0].split(':')[1])
    e.k(DROITE)
    e.fin_du_son(calme=60)
    e.ok('→ au-delà de la fin (à %d s sur %d) : le morceau finit (« %s »)' % (t, p.total, e.nom_lu()), e.nom_lu() == 'S.WAV (fini)', e.temps_lu())


def _hasard(nom, graine):
    e = Essai(nom)
    p = bruit(120.2, 44, F=44100, voies=2, bits=16)
    e.demarrer({'S.WAV': p.octets})
    m = e.marque()
    e.clic_ligne(0)
    e.att(40)
    r = random.Random(graine)
    rates, s = [], 0
    for k in range(100):
        x = r.randrange(8, 380)
        mm = e.marque()
        e.vers(e.f.zx + x, e.f.zy + 27)
        e.b.images(2)
        e.b.clic(1, 1)
        e.att(9)
        s = (x - 8) * p.total // (e.L - 16)
        if r.random() < 0.3:
            mm = e.marque()
            d = r.choice((5, -5))
            e.b.touche(DROITE if d > 0 else GAUCHE, duree=1)
            e.att(8)
            cand = [max(0, s + d), max(0, s + d + 1)]
        else:
            cand = [s]
        env = e.envoye_depuis(mm)
        for c in cand:
            att = p.son if c == 0 else tramer(p.y[FE * c:FE * c + len(env) + 2], 255 if FAUTE == 'saut' else 0)
            i = env.find(att[:64])
            if i >= 0 and env[i:] == att[:len(env) - i]:
                break
        else:
            rates.append((k, x, cand, len(env)))
            if len(rates) > 4:
                break
    e.ok('100 sauts au hasard : chacun reprend à la bonne seconde, au mot près', not rates, '(saut, x, secondes attendues, octets) %s' % rates)
    e.sonne('après 100 sauts')
    e.ok('toujours en lecture (« %s »)' % e.nom_lu(), e.nom_lu() == 'S.WAV' and not e.message_lu().startswith('erreur'), e.message_lu())


def Z09a_sauts_hasard():
    """§4 : aller ailleurs au hasard (barre et flèches), 100 premières fois des 200, sur 2 minutes à 44,1 kHz stéréo."""
    _hasard('Z09a_hasard', 9)


def Z09b_sauts_hasard():
    """§4 : les 100 autres."""
    _hasard('Z09b_hasard', 10)


# ---- la liste ----
def noms_lignes(e):
    return [l[0] for l in e.lignes()]


def Z10a_liste_0_1():
    """§2 : dossier sans .WAV (« aucun .WAV ici »), puis avec un seul : « tout » le rejoue, N et P le relancent."""
    e = Essai('Z10a_liste')
    e.demarrer({'A.TXT': b'x', 'WAV': b'x', 'B.WA': b'x', 'C.MP3': b'x'})
    e.egal('0 fichier : message', e.message_lu(), 'aucun .WAV ici')
    e.egal('0 fichier : pas de ligne', noms_lignes(e), [])
    m = e.marque()
    for g in (ESPACE, ENTREE, DROITE, BAS, PGBAS):
        e.k(g)
    for c in 'npr':
        e.car(c)
    e.clic_ligne(0)
    e.bouton('jouer')
    e.clic_barre(100)
    e.att(20)
    e.ok('0 fichier : aucun geste ne fait de son', not e.envoye_depuis(m))
    e.k(ECHAP)
    e.att(20)
    p = bruit(0.5, 3)
    e.demarrer({'SEUL.WAV': p.octets, 'A.TXT': b'x'})
    e.egal('1 fichier : la liste', noms_lignes(e), ['SEUL.WAV'])
    m = e.marque()
    e.k(ESPACE)
    e.att(100)
    vu = e.joue_depuis(m)
    un = mots(p.son)
    e.ok('Espace joue le choisi ; « tout » avec un seul fichier : il recommence (%d fois)' % (len(vu) // len(un)),
         len(vu) > 2 * len(un) and vu == (un * (len(vu) // len(un) + 1))[:len(vu)], diff(vu, (un * 9)[:len(vu)]))
    for c, nom in (('n', 'N'), ('p', 'P')):
        mm = e.marque()
        e.car(c)
        e.att(15)
        env = e.envoye_depuis(mm)
        e.ok('%s avec un seul fichier : il repart du début' % nom, un[:96] in env, len(env))


def _nom(i):
    return 'M%03d.WAV' % i


def _liste(nom, n):
    e = Essai(nom)
    pistes = {_nom(i): bruit(0.25, 500 + i) for i in range(n)}
    ordre = list(pistes)
    random.Random(n).shuffle(ordre)                      # le répertoire n'est pas dans l'ordre
    e.demarrer({k: pistes[k].octets for k in ordre}, attente=200)
    montres = sorted(pistes)[:160]
    e.egal('%d fichiers : les premières lignes, par ordre des codes' % n, noms_lignes(e), montres[:e.nlignes()])
    for _ in range(30):
        e.b.touche(PGBAS, duree=1)
    e.att(10)
    fin = noms_lignes(e)
    vus_160 = fin and fin[-1] in sorted(pistes)[-2:] and fin == [_nom(i) for i in range(int(fin[0][1:4]), int(fin[-1][1:4]) + 1)]
    dernier = fin[-1] if fin else ''
    e.ok('%d fichiers : 160 au plus ; en bas de la liste : %s' % (n, dernier), bool(vus_160) and (n <= 160 and dernier == _nom(n - 1) or
         n > 160 and dernier in (_nom(159), _nom(160))), fin)
    rep(e, 'rien')
    m = e.marque()
    e.k(ENTREE)
    e.att(45)
    d = pistes.get(dernier)
    e.son_egal('Entrée joue le dernier de la liste ; « rien » : arrêt après', e.joue_depuis(m), mots(d.son) if d else b'')
    e.egal('titre', e.nom_lu(), '%s (fini)' % dernier)
    m = e.marque()
    e.car('n')
    e.att(4)
    e.ok('N sur le dernier : le premier (en boucle)', e.nom_lu().startswith(_nom(0)), e.nom_lu())
    e.car('p')
    e.att(4)
    e.ok('P sur le premier : le dernier (en boucle)', e.nom_lu().startswith(dernier), e.nom_lu())


def Z10b_liste_160():
    """§5 : 160 .WAV : tous là, triés ; Page bas, Entrée, boucle."""
    _liste('Z10b_160', 160)


def Z10c_liste_161():
    """§5 : 161 .WAV : 160 montrés."""
    _liste('Z10c_161', 161)


def Z10d_tri_ascenseur():
    """Disposition : ordre des codes (chiffres, lettres, _, ~) ; flèches Haut Bas, Page ; ascenseur à la souris ; clic sur une ligne après défilement."""
    e = Essai('Z10d_tri')
    noms = ['0.WAV', '1A.WAV', '9.WAV', 'A.WAV', 'A0.WAV', 'AA.WAV', 'B_1.WAV', 'BA.WAV', 'C~1.WAV', 'Z.WAV', '_X.WAV', 'D-1.WAV'] + ['E%02d.WAV' % i for i in range(20)]
    pistes = {n: bruit(0.2, 700 + i) for i, n in enumerate(noms)}
    e.demarrer({n: p.octets for n, p in pistes.items()})
    tri = sorted(noms)
    n = e.nlignes()
    e.egal('tri par les codes', noms_lignes(e), tri[:n])
    e.egal('8 lignes à l\'ouverture', n, 8)
    e.clic_f(e.L - 4, 102 + 16 * n - 6)
    e.egal('ascenseur, clic en bas : une page plus loin', noms_lignes(e), tri[n:2 * n])
    e.clic_f(e.L - 4, 105)
    e.egal('ascenseur, clic en haut : une page en arrière', noms_lignes(e), tri[:n])
    for _ in range(n + 2):
        e.k(BAS)
    ch = [l[0] for l in e.lignes() if l[2]]
    e.egal('Bas %d fois : la ligne choisie suit' % (n + 2), ch, [tri[n + 2]])
    e.k(HAUT)
    e.egal('Haut', [l[0] for l in e.lignes() if l[2]], [tri[n + 1]])
    k = noms_lignes(e)
    rep(e, 'rien')
    m = e.marque()
    e.clic_ligne(3)
    e.att(30)
    voulu = k[3]
    att = b''.join(mots(pistes[x].son) for x in tri[tri.index(voulu):])
    vu = e.joue_depuis(m)
    e.ok('clic sur une ligne après défilement : %s joue' % voulu, len(vu) > 1000 and vu == att[:len(vu)], diff(vu, att[:len(vu)]))
    e.ok('« » » devant le morceau chargé', any(l[1] for l in e.lignes()), e.lignes())


def Z11_suivant_precedent():
    """§2 : N, P, « Suiv. », « Préc. » en boucle ; Entrée ; R et le bouton : tout, un, rien."""
    e = Essai('Z11_nprm')
    pistes = [bruit(3, 40 + i) for i in range(3)]
    noms = ['A.WAV', 'B.WAV', 'C.WAV']
    e.demarrer({n: p.octets for n, p in zip(noms, pistes)})
    e.clic_ligne(1)
    e.att(20)

    def va(texte, geste, i):
        m = e.marque()
        geste()
        e.att(15)
        att = mots(pistes[i].son)
        env = e.envoye_depuis(m)
        j = env.find(att[:96])
        e.ok('%s : %s depuis le début, au mot près' % (texte, noms[i]), j >= 0 and env[j:] == att[:len(env) - j] and e.nom_lu() == noms[i],
             (e.nom_lu(), j, len(env)))
        charge = [l[0] for l in e.lignes() if l[1]]
        e.egal('%s : « » » sur' % texte, charge, [noms[i]])
    va('N', lambda: e.car('n'), 2)
    va('N après le dernier', lambda: e.car('n'), 0)
    va('P avant le premier', lambda: e.car('p'), 2)
    va('P', lambda: e.car('p'), 1)
    va('bouton « Suiv. »', lambda: e.bouton('suiv'), 2)
    va('bouton « Préc. »', lambda: e.bouton('prec'), 1)

    def entree():
        e.k(HAUT)
        for _ in range(3):
            e.k(HAUT)
        e.k(ENTREE)
    va('Entrée sur la ligne choisie', entree, 0)
    for k, att in enumerate(('R\xe9p. un', 'R\xe9p. rien', 'R\xe9p. tout')):
        e.car('r')
        e.egal('R (%d)' % (k + 1), e.bouton_lu(236, 80), att)
    for k, att in enumerate(('R\xe9p. un', 'R\xe9p. rien', 'R\xe9p. tout')):
        e.bouton('rep')
        e.egal('bouton Rép. (%d)' % (k + 1), e.bouton_lu(236, 80), att)
    e.bouton('jouer')
    e.silence('bouton « Pause »')
    e.egal('le bouton dit', e.bouton_lu(60, 64), 'Jouer')
    e.bouton('jouer')
    e.sonne('bouton « Jouer »')
    e.k(ESPACE)
    e.att(10)
    va('N pendant la pause : joue', lambda: e.car('n'), 1)


def Z12_fin_de_fichier():
    """§2 : à la fin : « tout » le suivant puis le premier ; « un » le même ; « rien » le suivant, arrêt après le dernier ; Espace ensuite."""
    e = Essai('Z12_fin')
    pistes = [bruit(0.7, 60), bruit(0.6, 61, F=22050), bruit(0.8, 62, F=8000)]
    noms = ['A.WAV', 'B.WAV', 'C.WAV']
    a, b, c = (mots(p.son) for p in pistes)
    e.demarrer({n: p.octets for n, p in zip(noms, pistes)})
    m = e.marque()
    e.clic_ligne(1)
    e.att(170)
    vu = e.joue_depuis(m)
    att = (b + c + a + b + c + a + b)[:len(vu)]
    e.ok('« tout » : B, C, puis A (retour au premier), B... (%.1f s)' % (len(vu) / FE), len(vu) > 2 * FE and vu == att, diff(vu, att))
    rep(e, 'un')
    m = e.marque()
    e.clic_ligne(0)
    e.att(150)
    env = e.envoye_depuis(m)
    j = env.find(a[:96])
    att = (a * 6)[:len(env) - j]
    e.ok('« un » : A recommence sans fin', j >= 0 and len(env) - j > 2 * len(a) and env[j:] == att, diff(env[j:], att))
    e.car('r')
    m = e.marque()
    e.clic_ligne(1)
    e.fin_du_son(calme=90)
    vu = e.joue_depuis(m)
    i = vu.rfind(b[:64])
    e.ok('« rien » : B, puis C, puis arrêt (%d échantillons au mot près)' % len(b + c), i >= 0 and vu[i:] == b + c,
         'B commence aux positions %s ; %s' % ([k for k in range(len(vu)) if vu.startswith(b[:64], k)][:5], diff(vu[max(i, 0):], b + c)))
    e.egal('titre', e.nom_lu(), 'C.WAV (fini)')
    e.egal('bouton', e.bouton_lu(60, 64), 'Jouer')
    m = e.marque()
    e.k(ESPACE)
    e.fin_du_son(calme=60)
    e.son_egal('Espace après « (fini) » : le choisi est rejoué', e.joue_depuis(m), c)


def Z13_volume():
    """§2 : + = - et molette, boutons, 8 pas, AUD_CTRL[6:4] = 8 - volume ; les mots ne changent pas."""
    e = Essai('Z13_volume')
    p = bruit(12, 70)
    e.demarrer({'A.WAV': p.octets})
    m = e.marque()
    e.clic_ligne(0)
    e.att(20)

    def vol(texte, v):
        att = 7 - v if FAUTE == 'volume' else 8 - v
        e.att(3)
        lu = e.b.cpu.aud_vol
        e.ok('%s : volume %d (AUD_CTRL[6:4] = %d, « vol %d »)' % (texte, v, att, v), lu == att and e.volume_lu() == 'vol %d' % v,
             (lu, e.volume_lu()))
    vol('au départ', 8)
    e.car('+')
    vol('+ au maximum', 8)
    for k in range(3):
        e.car('-')
    vol('- trois fois', 5)
    e.car('+')
    vol('+', 6)
    e.car('=')
    vol('=', 7)
    for k in range(10):
        e.car('-')
    vol('- jusqu\'en bas', 1)
    e.bouton('plus')
    vol('bouton « + »', 2)
    e.bouton('moins')
    e.bouton('moins')
    vol('bouton « - » (borné)', 1)

    def molette(dz):
        e.molette(e.f, dz)
    molette(3)
    vol('molette +3', 4)
    molette(-1)
    vol('molette -1', 3)
    molette(20)
    vol('molette +20 (borné)', 8)
    molette(-2)
    vol('molette -2', 6)
    e.k(ESPACE)
    e.car('-')
    e.k(ESPACE)
    vol('changé pendant la pause', 5)
    e.att(120)
    vu = e.joue_depuis(m)
    att = mots(p.son)
    att = (att * (len(vu) // len(att) + 1))[:len(vu)]
    e.ok('tout ce temps (%.0f s), les mots sont ceux du fichier (« tout » : en boucle)' % (len(vu) / FE), vu == att, diff(vu, att))


def Z14_pause():
    """§2, §3 : pause et reprise au mot près, 30 fois à des instants variés ; ampli coupé ; titre ; longue pause."""
    e = Essai('Z14_pause')
    p = bruit(9, 80, F=44100, voies=2, bits=16)
    e.demarrer({'A.WAV': p.octets})
    rep(e, 'rien')
    m = e.marque()
    e.clic_ligne(0)
    r = random.Random(14)
    amp, fautes = [], []
    for k in range(30):
        e.att(r.randrange(3, 20))
        e.b.touche(ESPACE, duree=1)
        e.att(r.randrange(2, 8))
        if e.b.cpu.aud_amp:
            amp.append(k)
        n = e.lire_son()
        e.att(4)
        if e.lire_son() != n:
            fautes.append(k)
        e.b.touche(ESPACE, duree=1)
    e.ok('30 pauses : ampli coupé à chaque fois', not amp, amp)
    e.ok('30 pauses : rien n\'est joué en pause', not fautes, fautes)
    e.att(30)
    e.ok('ampli rallumé à la reprise', e.b.cpu.aud_amp == 1)
    e.k(ESPACE)
    e.silence('longue pause', images=600)
    e.egal('titre', e.nom_lu(), 'A.WAV (pause)')
    e.egal('temps figé sur', e.temps_lu().split(' / ')[0] in (mss(len(e.joue_depuis(m)) // FE),), True)
    e.k(ESPACE)
    e.fin_du_son()
    e.son_egal('après 31 pauses, chaque échantillon une seule fois', e.joue_depuis(m), mots(p.son))


def Z15_fragmentee():
    """§4 : fichier fragmenté (morceaux d'un cluster, 4 Ko) à 44,1 kHz stéréo : lecture sans trou et sauts justes."""
    e = Essai('Z15_fragmente')
    p = bruit(9.5, 90, F=44100, voies=2, bits=16)

    def frag(img):
        SF.fragmenter(img, 500)        # 500 trous d'un cluster : le fichier ne peut aller que là
        tmp = img + '.wav'
        with open(tmp, 'wb') as fh:
            fh.write(p.octets)
        import subprocess
        subprocess.run(['mcopy', '-i', img, tmp, '::FRAG.WAV'], check=True, capture_output=True)
        out = subprocess.run(['mshowfat', '-i', img, '::FRAG.WAV'], capture_output=True, text=True).stdout
        e.note('FRAG.WAV en %d morceaux' % out.count('<'))
        e.morceaux = out.count('<')
        os.remove(tmp)
    e.demarrer({}, apres=frag)
    e.ok('(banc : le fichier est bien fragmenté)', e.morceaux > 200, e.morceaux)
    m = e.marque()
    e.clic_ligne(0)
    e.att(int(9.5 * 60) - 60)
    vu = e.joue_depuis(m)
    e.ok('%.1f s au mot près' % (len(vu) / FE), len(vu) > 7 * FE and vu == mots(p.son)[:len(vu)], diff(vu, mots(p.son)[:len(vu)]))
    e.egal('aucun trou', e.trous, 0)
    for x in (300, 20, 200, 370, 8, 150, 250):
        s = (x - 8) * p.total // (e.L - 16)
        mm = e.marque()
        e.clic_barre(x)
        apres_saut(e, mm, p, [s], 'fragmenté, saut en x = %d' % x, images=40)


# ---- charge ----
def _charge(nom, debit):
    """30 s à 44,1 kHz stéréo avec Lune, Vague et Horloge, carte à `debit` Ko/s : 0 coupure."""
    e = Essai(nom)
    p = bruit(30, 95, F=44100, voies=2, bits=16)
    e.demarrer({'A.WAV': p.octets}, demarre=['MUSIQUE.IRX', 'LUNE.IRX', 'VAGUE.IRX', 'HORLOGE.IRX'], apps=['LUNE.IRX', 'VAGUE.IRX', 'HORLOGE.IRX'],
               attente=150, debit=debit)

    def activer():
        e.clic(e.f.x + 60, e.f.y + 10)
        e.garer()
    # la musique, devant au départ, est rangée en bas à gauche, pour que Lune soit visible
    e.tirer(112 + 250, 112 + 10, 0, 0)
    e.f = SF.Fen(40, 40, L0, H0)
    img = e.b.ecran565()
    pos = SF.chercher(img, 'Musique', 0, 0, 1280, 720)
    e.exiger('la fenêtre « Musique » est visible ou retrouvée', pos is not None)
    e.tirer(pos[0] + 20, pos[1] + 6, 20 - 40, 420 - 40)
    e.f = SF.Fen(20, 420, L0, H0)
    e.garer()
    e.exiger('« Musique » déplacée', e.nom_lu() == 'Musique', e.nom_lu())
    rep(e, 'rien')
    m = e.marque()
    e.trous, e.b.sous_debits = 0, 0
    e.clic_ligne(0)
    e.att(10)
    # Lune tourne : un clic dedans la fait commencer (elle devient active), puis on tient la flèche
    p_lune = SF.chercher(e.b.ecran565(), 'Lune', 0, 0, 1280, 420)
    e.exiger('(banc : « Lune » est là)', p_lune is not None)
    e.tirer(p_lune[0] + 8, p_lune[1] + 8, 870 - p_lune[0], 0)
    e.clic(900, 250)
    e.garer()
    e.b.cpu.touche(GAUCHE, True)
    change, prec = 0, e.b.ecran565()[90:390, 540:1250]
    for k in range(40):
        e.att(3)
        v = e.b.ecran565()[90:390, 540:1250]
        change += bool((v != prec).any())
        prec = v
    e.note('MESURE : Lune change %d fois en 2 s' % change)
    e.ok('Lune tourne pendant la lecture (%d dessins en 2 s)' % change, change >= 6, change)
    for _ in range(80):                                      # jusqu'à une seconde de la fin : après, la file se vide et le bit 15 monte, c'est normal
        if len(e.joue_depuis(m)) >= 29 * FE:
            break
        e.att(30)
    sd, joues_alors = e.b.sous_debits, len(e.joue_depuis(m)) / FE
    e.b.cpu.touche(GAUCHE, False)
    e.fin_du_son()
    vu = e.joue_depuis(m)
    e.son_egal('%d Ko/s : 30 s' % debit, vu, mots(p.son))
    e.egal('%d Ko/s : 0 trou dans le relevé' % debit, e.trous, 0)
    e.ok('%d Ko/s : AUD_STAT[15] jamais levé pendant les %.1f premières secondes (1 admis : le départ)' % (debit, joues_alors), sd <= 1, sd)


def Z16a_charge_494():
    """§4 : 30 s avec Lune, Vague, Horloge, microSD à 494 Ko/s : 0 coupure."""
    _charge('Z16a_494', 494)


def Z16b_charge_663():
    """§4 : pareil à 663 Ko/s."""
    _charge('Z16b_663', 663)


# ---- le son est à un seul programme ----
PRIS = 'le son est pris par un autre programme'


def deux(e, pa, pb, **kw):
    """Deux lecteurs côte à côte ; rend (fenêtre 1, fenêtre 2)."""
    e.demarrer({'A.WAV': pa.octets, 'B.WAV': pb.octets}, demarre=['MUSIQUE.IRX', 'MUSIQUE.IRX'], attente=120, **kw)
    g = SF.Fen(64, 64, L0, H0)
    e.tirer(g.x + 150, g.y + 10, 540 - 64, 0)
    g = SF.Fen(540, 64, L0, H0)
    e.garer()
    return SF.Fen(40, 40, L0, H0), g


def devant(e, f):
    e.f = f
    e.clic(f.x + 150, f.y + 10)
    e.garer()


def Z17_deux_lecteurs():
    """§3 : un seul lecteur : « le son est pris » ; en pause il rend sa place ; l'autre joue ; à la fermeture aussi."""
    e = Essai('Z17_deux')
    pa, pb = bruit(14, 101), bruit(3, 102, F=22050)
    f, g = deux(e, pa, pb)
    devant(e, f)
    rep(e, 'rien')
    ma = e.marque()
    e.clic_ligne(0)
    e.att(30)
    devant(e, g)
    rep(e, 'rien')
    mm = e.marque()
    e.clic_ligne(1)
    e.att(30)
    e.egal('second lecteur : message', e.message_lu(), PRIS)
    vu = e.joue_depuis(mm)
    e.ok('le premier continue, sans un mot du second', vu and vu in mots(pa.son), diff(vu, mots(pa.son)[:len(vu)]))
    e.k(ESPACE)
    e.att(10)
    e.sonne('Espace sur le second : toujours refusé, le premier continue')
    devant(e, f)
    e.k(ESPACE)
    e.silence('premier en pause')
    joue_a = e.joue_depuis(ma)
    devant(e, g)
    mb = e.marque()
    e.clic_ligne(1)
    e.att(60)
    vu = e.joue_depuis(mb)
    e.ok('premier en pause : le second joue B depuis le début', len(vu) > FE // 2 and vu == mots(pb.son)[:len(vu)], diff(vu, mots(pb.son)[:len(vu)]))
    devant(e, f)
    mm = e.marque()
    e.k(ESPACE)
    e.att(20)
    e.egal('premier reprend pendant que le second joue : message', e.message_lu(), PRIS)
    devant(e, g)
    e.fin_du_son(calme=40)
    e.son_egal('B en entier malgré la reprise refusée', e.joue_depuis(mb), mots(pb.son))
    devant(e, f)
    mm = e.marque()
    e.k(ESPACE)
    e.fin_du_son(calme=60)
    e.son_egal('B fini : A reprend où il était, au mot près (puis « rien » : B suit)', joue_a + e.joue_depuis(mm), mots(pa.son) + mots(pb.son))
    # à la fermeture
    devant(e, f)
    e.clic_ligne(0)
    e.att(20)
    e.k(ECHAP)
    e.att(20)
    e.eteinte('premier fermé')
    devant(e, g)
    mb = e.marque()
    e.clic_ligne(1)
    e.fin_du_son(calme=40)
    e.son_egal('premier fermé en pleine lecture : la place est rendue', e.joue_depuis(mb), mots(pb.son))


def fenetre_video(e):
    """Le coin de la zone utile (640 x 360) d'une fenêtre de vidéo entièrement visible, ou None."""
    noir = e.b.ecran565() == 0
    c = np.zeros((noir.shape[0], noir.shape[1] + 1), np.int32)
    np.cumsum(noir, axis=1, out=c[:, 1:], dtype=np.int32)
    for y, x in np.argwhere((c[:, 642:] - c[:, :-642]) == 642):
        if y + 361 < noir.shape[0] and noir[y:y + 362, x].all() and noir[y:y + 362, x + 641].all() and noir[y + 361, x:x + 642].all():
            return int(x) + 1, int(y) + 1
    return None


def ranger_video(e, quoi):
    """La fenêtre de vidéo (devant) est poussée à droite, hors de la musique et du Terminal."""
    v = fenetre_video(e)
    e.exiger('(banc : %s, la fenêtre de la vidéo est là)' % quoi, v is not None)
    e.tirer(v[0] + 320, v[1] - 11, 1000 - v[0], 420 - v[1])
    e.garer()


def poser_terminal(e):
    """MUSIQUE est à (40, 40) ; le Terminal (64, 64) est poussé à droite ; rend la fonction qui tape une ligne et revient à la musique."""
    mus = e.f
    e.tirer(64 + 300, 64 + 10, 560 - 64, 330 - 64)
    e.garer()

    def terminal(ligne, attente=90, revenir=True):
        e.clic(560 + 200, 330 + 10)
        e.garer()
        e.att(4)
        e.b.taper(ligne + '\n')
        e.att(attente)
        if revenir:
            devant(e, mus)
    devant(e, mus)
    return terminal


TERM = ['TERMINAL.IRX', 'TERMINAL.BK2', 'BIN']


def titre_gras(img, texte):
    """Le titre d'une fenêtre ACTIVE est écrit en gras (chaque colonne doublée vers la droite) : (x, y) ou None."""
    g = {c: np.frombuffer(m, dtype=bool).reshape(16, 8) for m, c in SF.glyphes().items()}
    motif = np.zeros((16, 8 * len(texte) + 1), bool)
    for i, c in enumerate(texte):
        motif[:, 8 * i:8 * i + 8] |= g[c]
        motif[:, 8 * i + 1:8 * i + 9] |= g[c]
    encre = img == NOIR
    r, c = np.argwhere(motif)[0]
    for y, x in np.argwhere(encre):
        yy, xx = int(y - r), int(x - c)
        if yy >= 0 and xx >= 0:
            z = encre[yy:yy + 16, xx:xx + motif.shape[1]]
            if z.shape == motif.shape and np.array_equal(z, motif):
                return xx, yy
    return None


def ecran_dit(e, texte):
    """`texte` se lit quelque part (maigre, ou gras comme le titre actif)."""
    img = e.b.ecran565()
    return SF.chercher(img, texte, 0, 0, 1280, 720, (NOIR, BLANC)) is not None or titre_gras(img, texte) is not None


def Z18_video_puis_musique():
    """§3, §5 : une vidéo (en lecture, en pause, finie mais ouverte) garde le son : le lecteur le dit ; fermée, il joue."""
    e = Essai('Z18_video')
    film = FI.fabriquer('F.IMV', 90, graine=3)
    p = bruit(2, 110)
    e.demarrer({'A.WAV': p.octets, 'F.IMV': film.octets}, demarre=['MUSIQUE.IRX', 'TERMINAL.IRX'], apps=TERM + ['VIDEO.IRX'], attente=200)
    mus = e.f
    terminal = poser_terminal(e)
    rep(e, 'rien')

    def refus(quand):
        devant(e, mus)
        m = e.marque()
        e.clic_ligne(0)
        e.att(12)
        e.egal('%s : message' % quand, e.message_lu(), PRIS)
        return m
    e.tirer(560 + 300, 330 + 10, 40 - 560, 330 - 330)          # le Terminal en bas à gauche : la vidéo naîtra à droite de la musique

    def cmd(ligne, attente):
        e.clic(40 + 200, 330 + 10)
        e.garer()
        e.b.taper(ligne + '\n')
        e.att(attente)
    cmd('video f.imv &', 40)
    ranger_video(e, 'vidéo lancée')
    refus('vidéo en lecture')
    e.att(200)
    e.silence('(banc : la vidéo est finie)', delai=0)
    m = refus('vidéo finie mais ouverte')
    e.ok('pas un mot de son envoyé', not e.envoye_depuis(m), len(e.envoye_depuis(m)))
    cmd('kill video', 40)
    devant(e, mus)
    m = e.marque()
    e.clic_ligne(0)
    e.fin_du_son()
    e.son_egal('vidéo fermée : la musique joue', e.joue_depuis(m), mots(p.son))


def Z19_musique_puis_video():
    """§3 : pendant la musique, la vidéo est refusée ; en pause, elle joue ; ensuite la musique reprend au mot près."""
    e = Essai('Z19_musique_video')
    film = FI.fabriquer('F.IMV', 60, graine=4)
    p = bruit(16, 111, F=32000, voies=2, bits=16)
    e.demarrer({'A.WAV': p.octets, 'F.IMV': film.octets}, demarre=['MUSIQUE.IRX', 'TERMINAL.IRX'], apps=TERM + ['VIDEO.IRX'], attente=200)
    mus = e.f
    poser_terminal(e)
    rep(e, 'rien')
    e.tirer(560 + 300, 330 + 10, 40 - 560, 0)

    def cmd(ligne, attente):
        e.clic(40 + 200, 330 + 10)
        e.garer()
        e.b.taper(ligne + '\n')
        e.att(attente)
        devant(e, mus)
    devant(e, mus)
    m = e.marque()
    e.clic_ligne(0)
    e.att(30)
    cmd('video f.imv &', 60)
    vu = e.joue_depuis(m)
    e.ok('vidéo lancée pendant la musique : la musique continue sans un mot d\'autre', vu == mots(p.son)[:len(vu)], diff(vu, mots(p.son)[:len(vu)]))
    e.ok('aucune fenêtre de vidéo', SF.chercher(e.b.ecran565(), 'F.IMV (', 0, 0, 1280, 720) is None and not ecran_dit(e, 'F.IMV (pause)'))
    e.k(ESPACE)
    e.silence('musique en pause')
    avant = e.joue_depuis(m)
    mv = e.marque()
    e.clic(40 + 200, 330 + 10)
    e.garer()
    e.b.taper('video f.imv &\n')
    e.att(30)
    ranger_video(e, 'musique en pause')
    e.att(60)
    vu = e.joue_depuis(mv)
    e.ok('musique en pause : la vidéo démarre et joue son son', len(vu) > FE and vu[:4000] == film_son(film)[:4000], (len(vu), diff(vu[:4000], film_son(film)[:4000])))
    e.clic(40 + 200, 330 + 10)
    e.garer()
    e.b.taper('kill video\n')
    e.att(60)
    devant(e, mus)
    mm = e.marque()
    e.k(ESPACE)
    e.fin_du_son()
    e.son_egal('après la vidéo, la musique reprend : chaque échantillon une seule fois', avant + e.joue_depuis(mm), mots(p.son))


def film_son(film):
    return bytes(film.echantillons)


# ---- fermetures ----
def Z20a_fermer():
    """§3 : Échap, « Fermer » du menu, en lecture et en pause : ampli éteint, file vidée."""
    e = Essai('Z20a_fermer')
    p = bruit(20, 120, F=44100, voies=2, bits=16)
    for nom, geste in (('Échap', lambda: e.k(ECHAP)), ('« Fermer »', lambda: SF.menu_fermer(e, e.f))):
        for pause in (False, True):
            e.demarrer({'A.WAV': p.octets})
            e.clic_ligne(0)
            e.att(40)
            if pause:
                e.k(ESPACE)
                e.att(10)
            geste()
            e.att(10)
            t = '%s %s' % (nom, 'en pause' if pause else 'en lecture')
            e.eteinte(t)
            e.ok('%s : la fenêtre est fermée' % t, not ecran_dit(e, 'Musique') and not ecran_dit(e, 'A.WAV'))
            e.silence(t, delai=0)


def Z20b_quitter_eteindre():
    """§3 : « Quitter Irchystem » et « Éteindre » pendant la lecture : ampli éteint, file vidée."""
    e = Essai('Z20b_eteindre')
    p = bruit(20, 121, F=44100, voies=2, bits=16)
    for ligne in ('\xc9teindre', 'Quitter Irchystem'):
        e.demarrer({'A.WAV': p.octets})
        e.clic_ligne(0)
        e.att(40)
        SF.menu_fond(e, ligne)
        for _ in range(60):
            e.att(15)
            if SF.eteint(e) if ligne[0] == '\xc9' else not e.b.etat_affichage()['disp'] & 3:
                break
        e.ok('%s : l\'arrêt va au bout' % ligne, SF.eteint(e) if ligne[0] == '\xc9' else not e.b.etat_affichage()['disp'] & 3)
        e.eteinte(ligne)
        e.silence(ligne, delai=0)


def Z20c_kill():
    """§3 : arrêté par kill et de force par kill -9 : ampli éteint et file vidée, et la place est rendue."""
    e = Essai('Z20c_kill')
    p = bruit(25, 122, F=44100, voies=2, bits=16)
    for cmd in ('kill musique', 'kill -9 musique'):
        e.demarrer({'A.WAV': p.octets}, demarre=['MUSIQUE.IRX', 'TERMINAL.IRX'], apps=TERM, attente=200)
        terminal = poser_terminal(e)
        e.clic_ligne(0)
        e.att(40)
        terminal(cmd, revenir=False)
        e.ok('%s : la fenêtre est fermée' % cmd, not ecran_dit(e, 'A.WAV'))
        e.silence(cmd, delai=0)
        e.eteinte(cmd)
        m = e.marque()
        terminal('musique a.wav &', 90, revenir=False)
        vu = e.joue_depuis(m)
        e.ok('%s : un nouveau lecteur joue (la place est rendue)' % cmd, len(vu) > FE // 2 and vu == mots(p.son)[:len(vu)],
             diff(vu, mots(p.son)[:len(vu)]))


# ---- cachée, étirée, cc ----
def Z21_cachee():
    """§3 : fenêtre recouverte en entier, ou sur un autre bureau : la musique continue, et la suite à la fin du fichier."""
    e = Essai('Z21_cachee')
    pa, pb = bruit(9, 130, F=22050), bruit(6, 131)
    e.demarrer({'A.WAV': pa.octets, 'B.WAV': pb.octets}, demarre=['MUSIQUE.IRX', 'TERMINAL.IRX', 'BUREAUX.IRX'], apps=TERM + ['BUREAUX.IRX'], attente=200)
    mus = e.f
    # « Bureaux » (devant au départ) va en bas à droite, puis le Terminal de côté
    e.tirer(88 + 100, 88 + 10, 950 - 88, 560 - 88)             # « Bureaux », troisième de la cascade, devant
    e.tirer(64 + 500, 64 + 10, 560 - 64, 0)                    # le Terminal de côté
    un, deux_ = (1005, 612), (1105, 612)                       # les cases 1 et 2 de « Bureaux »
    devant(e, mus)
    rep(e, 'rien')
    m = e.marque()
    e.trous = 0
    e.clic_ligne(0)
    e.att(30)
    e.clic(560 + 300, 64 + 10)
    e.tirer(560 + 150, 64 + 10, 24 - 560, 34 - 64)             # le Terminal (610 x 367) recouvre toute la musique
    e.garer()
    e.ok('(banc : la musique est recouverte)', not ecran_dit(e, 'Pause'))
    e.att(200)
    e.tirer(24 + 150, 34 + 10, 560 - 24, 64 - 34)
    devant(e, mus)
    e.egal('redécouverte : titre', e.nom_lu(), 'A.WAV')
    # autre bureau
    e.clic(*deux_)
    e.garer()
    e.att(20)
    e.ok('(banc : on est sur un autre bureau)', not ecran_dit(e, 'A.WAV') and not ecran_dit(e, 'Terminal'))
    e.att(360)
    e.clic(*un)
    e.garer()
    e.att(20)
    e.ok('de retour : le morceau suivant s\'est enchaîné caché (« %s »)' % e.nom_lu(), e.nom_lu().startswith('B.WAV'), e.nom_lu())
    e.fin_du_son()
    e.son_egal('A puis B en entier, recouverte puis sur un autre bureau', e.joue_depuis(m), mots(pa.son) + mots(pb.son))
    e.ok('trous : seulement au passage d\'un morceau à l\'autre (%d échantillons)' % e.trous, e.trous < FE // 4, e.trous)


def Z22_etirer():
    """§2 : étirable, 400 x 220 au moins ; (H-130) div 16 lignes ; boutons et barre suivent ; la lecture continue sans trou."""
    e = Essai('Z22_etirer')
    pistes = {'A.WAV': bruit(25, 140, F=22050)}
    for i in range(20):
        pistes['B%02d.WAV' % i] = bruit(0.2, 141 + i)
    e.demarrer({n: p.octets for n, p in pistes.items()})
    p = pistes['A.WAV']
    rep(e, 'rien')
    m = e.marque()
    e.trous = 0
    e.clic_ligne(0)
    e.att(30)

    def etirer(l, h, attl, atth):
        w, hh = (e.L + 11) & ~1, e.H + 27
        e.tirer(e.f.x + w - 7, e.f.y + hh - 7, l - e.L, h - e.H)
        e.att(30)
        e.garer()
        e.L, e.H = attl, atth
        e.f.l, e.f.h = attl, atth
        img = e.b.ecran565()
        ok = (img[e.f.zy + atth, e.f.zx:e.f.zx + attl] == NOIR).all() and (img[e.f.zy:e.f.zy + atth, e.f.zx + attl] == NOIR).all()
        e.ok('tiré vers %d x %d : la zone utile fait %d x %d' % (l, h, attl, atth), bool(ok))
        n = e.nlignes()
        vus = [x[0] for x in e.lignes()]
        e.egal('%d lignes de liste' % n, vus, sorted(pistes)[:n])
        e.egal('boutons en bas : Pause', e.bouton_lu(60, 64), 'Pause')
        e.egal('volume en bas', e.volume_lu(), 'vol 8')
        e.ok('temps calé à droite (« %s »)' % e.temps_lu(), e.temps_lu().endswith('/ %s' % mss(p.total)), e.temps_lu())
        vert = np.flatnonzero(e.forme().any(0))
        e.ok('forme du son sur la largeur (%d px sur %d)' % (vert.max() + 1 if len(vert) else 0, attl - 16),
             len(vert) and attl - 24 <= vert.max() + 1 <= attl - 16, vert[-3:] if len(vert) else None)
    etirer(560, 420, 560, 420)
    s = (400 - 8) * p.total // (e.L - 16)
    mm = e.marque()
    e.clic_barre(400)
    apres_saut(e, mm, p, [s], 'barre étirée, x = 400')
    base = e.marque()
    e.trous = 0
    etirer(200, 100, 400, 220)
    etirer(700, 240, 700, 240)
    etirer(400, 260, 400, 260)
    e.lire_son()
    e.egal('aucun trou pendant les trois étirements', e.trous, 0)
    e.fin_du_son(calme=60)
    vu = e.joue_depuis(base)
    att = mots(p.depuis(s))
    j = att.find(vu[:64])
    reste = len(att) - j
    e.ok('quatre étirements : la suite exacte jusqu\'au bout du morceau', j >= 0 and vu[:reste] == att[j:],
         (j, len(vu), len(att), diff(vu[:reste], att[j:])))


def Z23_cc():
    """§3 : « cc » pendant la lecture : un silence, puis la suite exacte."""
    e = Essai('Z23_cc')
    p = bruit(50, 150, F=22050)
    cc = {}
    for n, src in (('CC.IMX', 'build/cc_im1.imx'), ('AS.IMX', 'build/as_im1.imx')):
        with open(os.path.join(ICI, '..', '..', src), 'rb') as fh:
            cc[n] = fh.read()
    lib = os.path.join(ICI, '..', '..', 'lib')
    for n in os.listdir(lib):
        with open(os.path.join(lib, n), 'rb') as fh:
            cc[n.upper()] = fh.read()
    cc['H.C'] = b'int main() { return 0; }\n'
    fich = dict(cc, **{'A.WAV': p.octets})
    e.demarrer(fich, demarre=['MUSIQUE.IRX', 'TERMINAL.IRX'], apps=TERM, attente=200)
    mus = e.f
    terminal = poser_terminal(e)
    rep(e, 'rien')
    m = e.marque()
    e.trous = 0
    e.clic_ligne(0)
    e.att(60)
    terminal('cc h.c', 400, revenir=False)
    e.lire_son()
    e.ok('cc a fait un silence (%.2f s : le programme ne tournait plus)' % (e.trous / FE), e.trous > FE // 10, e.trous)
    e.sonne('après cc')
    e.att(1800)
    devant(e, mus)
    e.fin_du_son(calme=90)
    e.son_egal('avant, pendant et après cc : la suite exacte', e.joue_depuis(m), mots(p.son))


# ---- ouvrir ----
def Z24_fichiers():
    """§2 : un double clic sur un .WAV dans « Fichiers » l'ouvre avec le lecteur, qui montre les .WAV du dossier."""
    e = Essai('Z24_fichiers')
    a, b = bruit(2, 160), bruit(2, 161)
    e.demarrer({}, demarre=['FICHIERS.IRX'], apps=['FICHIERS.IRX', 'FICHIERS.BK2'], dossiers={'SONS': {'A.WAV': a.octets, 'B.WAV': b.octets,
                                                                                                        'C.TXT': b'c'}}, attente=90)
    fen = SF.Fen(40, 40)
    z = lambda: e.b.ecran565()[fen.zy:fen.zy + fen.h, fen.zx:fen.zx + fen.l]

    def ligne(nom):
        for k in range(16):
            if SF.lire_texte(z(), 28, (24 + 18 * k, 23 + 18 * k, 22 + 18 * k), 14).split()[:1] == [nom]:
                return k
        return None

    def double(nom):
        k = ligne(nom)
        e.exiger('« Fichiers » montre %s' % nom, k is not None)
        e.vers(fen.zx + 100, fen.zy + 31 + 18 * k)
        e.b.images(4)
        e.b.clic(1, 2)
        e.b.clic(1, 2)
        e.b.images(10)
    double('SONS')
    e.b.images(40)
    m = e.marque()
    double('B.WAV')
    e.garer()
    e.att(60)
    e.f = SF.Fen(64, 64, L0, H0)
    vu = e.joue_depuis(m)
    e.ok('double clic sur SONS/B.WAV : B joue depuis le début', len(vu) > FE // 2 and vu == mots(b.son)[:len(vu)], diff(vu, mots(b.son)[:len(vu)]))
    e.egal('titre', e.nom_lu(), 'B.WAV')
    e.egal('la liste est celle du dossier', [x[0] for x in e.lignes()], ['A.WAV', 'B.WAV'])
    e.egal('« » » sur B', [x[0] for x in e.lignes() if x[1]], ['B.WAV'])


def Z25_medias():
    """§2 : un clic sur un .WAV dans « Médias » l'ouvre avec le lecteur."""
    e = Essai('Z25_medias')
    a, b = bruit(2, 170), bruit(3, 171)
    e.demarrer({'A.WAV': a.octets, 'B.WAV': b.octets}, demarre=['MEDIAS.IRX'], apps=['MEDIAS.IRX'], attente=90)
    img = e.b.ecran565()
    pos = SF.chercher(img, 'B.WAV', 0, 0, 1280, 720)
    e.exiger('« Médias » montre B.WAV', pos is not None)
    m = e.marque()
    e.clic(pos[0] + 16, pos[1] + 8)
    e.garer()
    e.att(60)
    vu = e.joue_depuis(m)
    e.ok('clic sur B.WAV dans « Médias » : B joue depuis le début', len(vu) > FE // 2 and vu == mots(b.son)[:len(vu)], diff(vu, mots(b.son)[:len(vu)]))
    e.f = SF.Fen(64, 64, L0, H0)
    e.egal('titre', e.nom_lu(), 'B.WAV')


def Z26_ligne_de_commande():
    """§2 : « musique CHEMIN/NOM.WAV » au Terminal ; dossier courant ; « fichier introuvable »."""
    e = Essai('Z26_terminal')
    a, b = bruit(2, 180), bruit(2, 181)
    e.demarrer({}, demarre=['TERMINAL.IRX'], apps=TERM, dossiers={'SONS': {'A.WAV': a.octets, 'B.WAV': b.octets}}, attente=200)

    def cmd(ligne, attente=90):
        e.clic(40 + 200, 40 + 10)
        e.garer()
        e.b.taper(ligne + '\n')
        e.att(attente)
    e.tirer(40 + 300, 40 + 10, 560, 300)

    def t(ligne, attente=90):
        e.clic(600 + 200, 340 + 10)
        e.garer()
        e.b.taper(ligne + '\n')
        e.att(attente)
    m = e.marque()
    t('musique sons/b.wav &')
    e.f = SF.Fen(64, 64, L0, H0)
    vu = e.joue_depuis(m)
    e.ok('« musique sons/b.wav » : B joue', len(vu) > FE // 2 and vu == mots(b.son)[:len(vu)], diff(vu, mots(b.son)[:len(vu)]))
    e.egal('liste de SONS', [x[0] for x in e.lignes()], ['A.WAV', 'B.WAV'])
    t('kill musique', 40)
    t('cd sons', 20)
    m = e.marque()
    t('musique a.wav &')
    e.f = SF.Fen(88, 88, L0, H0)
    vu = e.joue_depuis(m)
    e.ok('après « cd sons », « musique a.wav » : A joue', len(vu) > FE // 2 and vu == mots(a.son)[:len(vu)], diff(vu, mots(a.son)[:len(vu)]))
    t('kill musique', 40)
    m = e.marque()
    t('musique absent.wav &')
    img = e.b.ecran565()
    e.ok('« musique absent.wav » : « fichier introuvable », pas de son', SF.chercher(img, 'fichier introuvable', 0, 0, 1280, 720) is not None
         and not e.envoye_depuis(m), len(e.envoye_depuis(m)))


def Z27_retrait():
    """§4 et messages : la carte retirée pendant la lecture : « erreur de lecture », le son s'arrête, l'OS vit, la fenêtre se ferme."""
    e = Essai('Z27_retrait')
    p = bruit(20, 190, F=44100, voies=2, bits=16)
    e.demarrer({'A.WAV': p.octets, 'B.WAV': bruit(1, 191).octets}, demarre=['MUSIQUE.IRX', 'HORLOGE.IRX'], apps=['HORLOGE.IRX'], attente=90)
    e.tirer(64 + 100, 64 + 10, 600, 0)
    e.clic(40 + 150, 40 + 10)
    e.garer()
    m = e.marque()
    e.clic_ligne(0)
    e.att(90)
    origine = e.b.card.exchange
    e.b.card.exchange = lambda b: 0xFF
    e.fin_du_son(calme=90, maxi=1500)
    vu = e.joue_depuis(m)
    e.ok('ce qui a été joué avant est juste (%.2f s)' % (len(vu) / FE), vu == mots(p.son)[:len(vu)], diff(vu, mots(p.son)[:len(vu)]))
    e.egal('message', e.message_lu(), 'erreur de lecture')
    e.silence('après l\'erreur', images=120)
    e.egal('la file est vide', len(e.b.cpu.aud_fifo), 0)
    e.note('après « erreur de lecture » : AMP = %d, PLAY = %d' % (e.b.cpu.aud_amp, e.b.cpu.aud_play))
    e.b.card.exchange = origine
    e.k(ECHAP)
    e.att(20)
    a = e.b.ecran565()
    e.b.images(90)
    e.ok('Échap ferme la fenêtre ; l\'OS vit (l\'horloge avance)', not ecran_dit(e, 'erreur de lecture') and (a != e.b.ecran565()).any())
    e.eteinte('fermée après l\'erreur')


SCENARIOS = [Z01_formats_16, Z02_formats_8, Z03_entetes, Z04a_refus, Z04b_refus, Z04c_illisible, Z05_balayage, Z06_repliement, Z07_duree_affichage,
             Z08_barre_fleches, Z09a_sauts_hasard, Z09b_sauts_hasard, Z10a_liste_0_1, Z10b_liste_160, Z10c_liste_161, Z10d_tri_ascenseur, Z11_suivant_precedent,
             Z12_fin_de_fichier, Z13_volume, Z14_pause, Z15_fragmentee, Z16a_charge_494, Z16b_charge_663, Z17_deux_lecteurs, Z18_video_puis_musique,
             Z19_musique_puis_video, Z20a_fermer, Z20b_quitter_eteindre, Z20c_kill, Z21_cachee, Z22_etirer, Z23_cc, Z24_fichiers, Z25_medias,
             Z26_ligne_de_commande, Z27_retrait]


def main():
    global NOYAU, APPS, FAUTE
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau')
    ap.add_argument('--apps')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--faute', choices=('stereo', 'tramage', 'silence', 'interp', 'saut', 'volume', 'repli'))
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        for s in SCENARIOS:
            print('%-28s %s' % (s.__name__, (s.__doc__ or '').split('\n')[0]))
        return 0
    if not a.noyau or not a.apps:
        ap.error('--noyau et --apps sont nécessaires')
    NOYAU, APPS, FAUTE = os.path.abspath(a.noyau), os.path.abspath(a.apps), a.faute
    if not os.path.exists(os.path.join(APPS, 'MUSIQUE.IRX')) or not os.path.exists(NOYAU):
        print('ECHEC MUSIQUE.IRX ou le noyau absent (sh os/faire.sh) ; aucun scénario n\'est lancé.')
        return 1
    choisis = [s for s in SCENARIOS if not a.noms or any(s.__name__.startswith(n) for n in a.noms)]
    if not choisis:
        print('aucun scénario ne correspond')
        return 1
    rates = 0
    for s in choisis:
        print('== %s' % s.__name__, flush=True)
        t0 = time.time()
        del SF.CREES[:]
        try:
            s()
        except SF.Abandon as ex:
            SF.CREES[-1].ok('scénario abandonné', False, ex)
        except Exception:      # noqa: BLE001
            print('   ECHEC exception : %s' % traceback.format_exc()[-1500:], flush=True)
            if SF.CREES:
                SF.CREES[-1].photo()
            rates += 1
        for e in SF.CREES:
            e.fin()
            rates += not all(e.res) or not e.res
        print('== %s : %.0f s' % (s.__name__, time.time() - t0), flush=True)
    return 1 if rates else 0


if __name__ == '__main__':
    sys.exit(main())
