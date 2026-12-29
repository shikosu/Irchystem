#!/usr/bin/env python3
"""scenarios8.py : les bancs S80 (programmes) et S81 (fichiers à la racine) du contrat 08 §8, écrits d'après le CONTRAT seul (rapports/08_terminal.md, surtout §2 et §8),
sans lire os/noyau.c, os/lancer.c, os/gpu.c, os/irx_table.s, os/sd.c, os/fat.c, lib/irx.h, lib/libirx.c, lib/libc.c.

    python3 scenarios8.py --noyau IRCHYS.IMX [--liste] [S80 | S81 | S80c S81b ...]

Variables d'environnement : IM1_CARTE (10, 9, v2, v2lv) et IM1_DIR comme tous les bancs (tests/os/carte.py) ; IRCH_VERSION_ATTENDUE (défaut 0x0F03 depuis le rapport 30, 0x0E01 au rapport 26, 0x0D01 au rapport 18, 0x0C02 au rapport 13, 0x0B01 au rapport 11, 0x0902 avant ; 0x0801 pour un noyau de la fin du lot 1).
Pilote : API8.IRX (progs8.py, c/API8.c). Il appelle les fonctions 36 à 56 sur ordre reçu par l'UART. Une fonction dont l'entrée de la table vaut 0 n'est PAS appelée
(appeler l'adresse 0 relancerait le moniteur) : chaque cas qui en dépend échoue avec « fonction N absente ». Les oracles : le contrat, mtools (mdir, mtype, minfo), fsck.fat -n,
des calculs en Python. Un point que le contrat ne tranche pas est une NOTE (observé, pas jugé) ; une vraie anomalie est un ECHEC."""
import argparse
import os
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
import banc as BA            # noqa: E402
import scenarios as S5       # noqa: E402
import banc8 as B8           # noqa: E402
import sdcard8 as SD8        # noqa: E402
import progs8 as P8          # noqa: E402

IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
SORTIE = SD8.BUILD
SEC = B8.SEC
IM1 = BA.IM1
VERSION_ATTENDUE = int(os.environ.get('IRCH_VERSION_ATTENDUE', '0x0F03'), 0)
PROGRAMMES = ['ECHO8', 'COMPTE', 'LIT', 'CODE', 'BOUCLE', 'FENETRE', 'CALCUL', 'PERE8', 'ARGS8', 'PRINTF8']
BLOCS_FENETRE_600x340 = 3188                 # §8 : une fenêtre de 600 × 340 prend 3 188 blocs de 64 mots
BLOCS_DEPART = (0x3F0000 - 0x202100) // 64    # §8 (v0.2) : 31 612 blocs libres au départ ; les 65 536 derniers mots (0x3F0000-0x3FFFFF) sont réservés (contrat 05 §4)
CMD_FONCTION = {'LA': 36, 'AR': 37, 'MP': 38, 'IP': 39, 'TE': 40, 'ML': 41, 'MN': 41, 'DD': 42, 'VP': 43, 'LE': 44, 'VE': 45, 'VF': 45, 'LP': 46, 'FE': 47, 'DE': 48,
                'FO': 49, 'LS': 50, 'LN': 50, 'RN': 51, 'PC': 52}
NOM_FONCTION = {36: 'lancer_avec', 37: 'lire_arguments', 38: 'ma_place', 39: 'info_place', 40: 'terminer', 41: 'memoire_libre', 42: 'depuis_depart', 43: 'vers_parent',
                44: 'lire_enfant', 45: 'vers_enfant', 46: 'lire_parent', 47: 'fin_enfant', 48: 'detacher', 49: 'fichier_op', 50: 'lister', 51: 'renommer', 52: 'place_carte'}


class Bloque(Exception):
    """Le scénario ne peut pas continuer (le noyau ne démarre pas, le pilote ne s'ouvre pas)."""


def resume(v, n=160):
    r = repr(v)
    return r if len(r) <= n else r[:n] + '...(%d)' % len(r)


def blocs(l, h):
    return (l * h + 63) // 64


def mots_irx(nom):
    """Mots de code lus au lancement attendus (§8) : la taille du fichier en mots − 1."""
    return os.path.getsize(os.path.join(P8.GEN, nom + '.IRX')) // 2 - 1


def pattern(n, debut=0):
    """Ce que BOUCLE écrit : a, b, c... z, a, b..."""
    return bytes(97 + (debut + i) % 26 for i in range(n))


def compte(n):
    return ''.join('%d\n' % i for i in range(1, n + 1)).encode()


class Essai8(S5.Essai):
    def __init__(self, nom, noyau, extra=(), spc=8, size_mb=40, demarre=('Api=API8.IRX',), progs=None):
        self.nom = nom
        self.res, self.notes = [], []
        self.t0 = time.time()
        self.vu, self.p, self.fnum = 0, None, {}
        self.raison = ''
        self.table = {}
        self.noyau = noyau
        entrees = [('f', 'IRCHYS.IMX', open(noyau, 'rb').read()),
                   ('f', 'DEMARRE.TXT', ('\r\n'.join(demarre) + '\r\n').encode('latin-1')),
                   ('f', 'API8.IRX', open(os.path.join(P8.GEN, 'API8.IRX'), 'rb').read())]
        for n in (PROGRAMMES if progs is None else progs):
            p = os.path.join(P8.GEN, n + '.IRX')
            if os.path.exists(p):
                entrees.append(('f', n + '.IRX', open(p, 'rb').read()))
        entrees += list(extra)
        os.makedirs(SORTIE, exist_ok=True)
        self.img = SD8.creer(os.path.join(SORTIE, nom + '.img'), entrees, spc=spc, size_mb=size_mb)
        self.banc = B8.Banc8(self.img)

    def jeter(self):
        """Supprime les images de la carte (sans rien écrire)."""
        for suffixe in ('', '.fin'):
            try:
                os.remove(self.img + suffixe)
            except OSError:
                pass

    def fin(self):
        self.jeter()
        ok = sum(1 for r in self.res if r[0])
        print('   -> %s : %d/%d cas OK (%.0f s)' % (self.nom, ok, len(self.res), time.time() - self.t0))
        return ok == len(self.res)

    # ---------------------------------------------------------------- démarrage
    def boot(self, attente=10):
        b = self.banc
        b.souris(0, 0, 0)
        b.images(1)
        try:
            b.demarrer(max_images=900)
        except TimeoutError as ex:
            self.ok('le noyau démarre (image F16)', False, str(ex)[:300])
            raise Bloque(str(ex)[:200])
        self.cycles_depart = b.cpu.cycles
        k = 0
        while not [x for x in b.messages() if x[0] == 'API8' and x[1] == 'OUVERT'] and k < 400:
            b.images(2)
            k += 2
        ouvert = [x for x in b.messages() if x[0] == 'API8' and x[1] == 'OUVERT']
        self.ok('le noyau démarre et le pilote API8 ouvre sa fenêtre', bool(ouvert), 'rien en %d images ; UART : %r' % (k, b.uart()[-300:]))
        if not ouvert:
            raise Bloque('API8 ne s\'ouvre pas')
        b.images(attente)
        for n in range(36, 53):
            t = self.q('RM %d' % (0x1040 + n))
            self.table[n] = int(t[1], 16) if t else 0
        absentes = [n for n in range(36, 53) if not self.table.get(n)]
        if absentes:
            self.note('fonctions absentes de la table (entrée = 0, jamais appelées) : %s' % ', '.join('%d %s' % (n, NOM_FONCTION[n]) for n in absentes))
        return True

    # ---------------------------------------------------------------- le pilote
    def q(self, ligne, tag=None, max_images=300):
        """Envoie `ligne` à API8 ; rend les mots (chaînes) qui suivent `tag` (défaut : la commande) dans la réponse, ou None (et self.raison dit pourquoi)."""
        m = self.qm(ligne, max_images)
        if m is None:
            return None
        tag = tag or ligne.split()[0]
        for x in m:
            if x[1] == tag:
                return x[2:]
        self.raison = 'pas de ligne « %s » dans la réponse : %s' % (tag, m[:3])
        return None

    def qm(self, ligne, max_images=300):
        """Toutes les lignes @API8 (listes de mots) de la réponse à `ligne` ; None si absente, sans réponse, ou commande inconnue du pilote."""
        code = ligne.split()[0]
        n = CMD_FONCTION.get(code)
        if n and self.table and not self.table.get(n):
            self.raison = 'fonction %d (%s) absente de la table du noyau (entrée = 0)' % (n, NOM_FONCTION[n])
            return None
        m = self.banc.api('API8', ligne, max_images)
        if m is None:
            self.raison = 'pas de « @API8 OK » à « %s » en %d images ; UART : %r' % (ligne[:40], max_images, self.banc.uart()[-200:])
            return None
        for x in m:
            if x[1] == 'INCONNU':
                self.raison = 'commande « %s » inconnue du pilote (API8 compilé sans la libc ? %s)' % (code, P8.FLUX['raison'][:120])
                return None
            if x[1] == 'ABSENT':
                self.raison = 'fonction %s absente de la table du noyau' % x[2]
                return None
        self.raison = ''
        return m

    def attendre(self, cond, max_images=300, pas=1):
        for _ in range(max_images):
            v = cond()
            if v:
                return v
            self.banc.images(pas)
        return cond()

    def ok(self, texte, cond, detail=''):
        detail = str(detail)
        return super().ok(texte, cond, detail if len(detail) <= 500 else detail[:500] + ' [...]')

    def egal(self, titre, obtenu, attendu, detail=''):
        """Un cas : `obtenu` doit être égal à `attendu` (None = pas de réponse : échec, avec la raison)."""
        bon = obtenu is not None and obtenu == attendu
        d = 'attendu %s, obtenu %s' % (resume(attendu), resume(obtenu))
        if not bon and isinstance(obtenu, list) and isinstance(attendu, list):
            d += ' ; %d entrées contre %d, premier écart : %s' % (len(obtenu), len(attendu), next(((i, a, b) for i, (a, b) in enumerate(zip(obtenu, attendu)) if a != b), 'aucun (longueurs)'))
        if obtenu is None:
            d += ' (%s)' % self.raison
        return self.ok(titre, bon, d + (' ; ' + detail if detail else ''))

    # ---- les fonctions, une par une ----
    def lancer(self, nom, ligne='', lien=1):
        t = self.q('LA %d %s%s' % (lien, nom, '' if ligne is None else ' ' + ligne))
        return int(t[0]) if t else None

    def info(self, p):
        t = self.q('IP %d' % p)
        return dict(r=int(t[0]), nom=t[1], t=[int(x) for x in t[2:7]]) if t else None

    def etat(self, p):
        i = self.info(p)
        return None if i is None else (i['r'], i['t'][4])

    def mem(self, n=None):
        t = self.q('ML') if n is None else self.q('MN %d' % n, tag='ML')
        return dict(n=int(t[0]), t=[int(x) for x in t[1:9]]) if t else None

    def lire(self, p, mx=520):
        t = self.q('LE %d %d' % (p, mx))
        if not t:
            return None
        n = int(t[0])
        return n, (b'' if t[1] == '-' else bytes.fromhex(t[1]))

    def fin_enfant(self, p):
        t = self.q('FE %d' % p)
        return (int(t[0]), int(t[1])) if t else None

    def terminer(self, p, force):
        t = self.q('TE %d %d' % (p, force))
        return int(t[0]) if t else None

    def vers_enfant(self, p, octets):
        t = self.q('VE %d %s' % (p, '-1' if octets is None else octets.hex()))
        return int(t[0]) if t else None

    def vider(self, p, max_tours=60, pas=2):
        """Lit la sortie de l'enfant p jusqu'à ce qu'un appel rende 0 deux fois de suite ; rend les octets."""
        out, vides = b'', 0
        for _ in range(max_tours):
            r = self.lire(p)
            if r is None:
                return None
            out += r[1]
            vides = vides + 1 if r[0] == 0 else 0
            if vides >= 2:
                break
            self.banc.images(pas)
        return out

    def fenetres(self):
        m = self.qm('W')
        return None if m is None else {int(x[3]) for x in m if x[1] == 'WF'}

    def msgs8(self, prog, depuis=0):
        return self.msgs(prog, depuis)

    def pile(self, apres):
        """Une NOTE : mots de la pile du noyau jamais touchés (memoire_libre t[4]) à ce moment (§8 : « mesures à rapporter »)."""
        m = self.mem()
        if m:
            self.note('mesure : pile du noyau jamais touchée : %d mots (%s)' % (m['t'][4], apres))
        return m

    def fs_root(self):
        """FS_ROOT (0x7EA9, 2 mots) tel que le pilote le lit dans la RAM du moniteur."""
        a, b = self.q('RM 32425'), self.q('RM 32426')
        return (a[1], b[1]) if a and b else None

    def place_api(self):
        t = self.q('MP')
        return int(t[0]) if t else None

    # ---------------------------------------------------------------- la carte à la fin
    def carte_finale_ok(self, titre):
        """Le §8 : fsck.fat -n sur la carte finale, les deux FAT égales, pas de cluster perdu, FSInfo juste ou 0xFFFFFFFF. Rend le chemin de l'image finale."""
        ch = self.banc.carte_finale()
        rc, txt = SD8.fsck(ch)
        self.ok('%s : fsck.fat -n propre' % titre, rc == 0, 'code %d : %s' % (rc, ' | '.join(l for l in txt.split('\n') if l.strip())[:400]))
        libres, egales, fsi, sig = SD8.fat_info(ch)
        self.ok('%s : les deux FAT sont égales' % titre, egales, 'FAT 1 et FAT 2 diffèrent')
        bon, d = SD8.fsinfo_juste(ch)
        self.ok('%s : FSInfo vaut 0xFFFFFFFF ou le vrai nombre de clusters libres' % titre, bon, d)
        return ch


# ======================================================================================================
#  S80 : programmes (fonctions 36 à 48)
# ======================================================================================================
def S80a_lancer_attache(noyau):
    """S80 : lancer_avec("ECHO8.IRX", "a b  c", 1) : sortie exacte, état 4 tant que la sortie n'est pas lue, fin_enfant, la place se libère."""
    e = Essai8('S80a', noyau)
    e.boot()
    moi = e.place_api()
    e.ok('ma_place() : de 0 à 15', moi is not None and 0 <= moi <= 15, 'obtenu %r (%s)' % (moi, e.raison))
    m0 = e.mem()
    e.egal('memoire_libre au départ : 15 places libres (je suis seul)', m0 and m0['t'][0], 15)
    p = e.lancer('ECHO8.IRX', 'a b  c', 1)
    e.ok('lancer_avec(ECHO8.IRX, "a b  c", 1) rend une place de 0 à 15, pas la mienne', p is not None and 0 <= p <= 15 and p != moi, 'obtenu %r (%s)' % (p, e.raison))
    if p is None:
        p = 99
    e.banc.images(12)
    i = e.info(p)
    e.ok('programme fini, sortie pas lue : la place reste prise (info_place rend 1, état 4)', i is not None and i['r'] == 1 and i['t'][4] == 4,
         'obtenu %r (%s)' % (i, e.raison))
    e.ok('info_place : nom ECHO8.IRX', i is not None and i['nom'] == 'ECHO8.IRX', 'obtenu %r' % (i and i['nom']))
    m1 = e.mem()
    e.egal('memoire_libre : une place de moins (14) tant que la place est prise', m1 and m1['t'][0], 14)
    e.egal('fin_enfant rend 0 tant que sa sortie n\'est pas lue (§2.1 : « fini ET sortie lue jusqu\'au bout »)', (e.fin_enfant(p) or [None])[0], 0)
    r = e.lire(p)
    e.egal('lire_enfant rend exactement « a b  c\\n » (7 caractères)', r and (r[0], r[1]), (7, b'a b  c\n'))
    r = e.lire(p)
    e.egal('lire_enfant : 0 quand il n\'y a plus rien (l\'enfant est fini mais pas encore libéré)', r and r[0], 0)
    e.egal('fin_enfant rend 1 et le code 0', e.fin_enfant(p), (1, 0))
    i = e.info(p)
    e.egal('la place est libre ensuite (info_place rend 0)', i and i['r'], 0)
    m2 = e.mem()
    e.egal('memoire_libre : 15 places libres de nouveau', m2 and m2['t'][0], 15)
    e.egal('lire_enfant sur une place qui n\'est plus un enfant : −1', (e.lire(p) or [None])[0], -1)
    e.egal('fin_enfant sur une place libre : −1', (e.fin_enfant(p) or [None])[0], -1)
    e.egal('vers_enfant sur une place libre : −1', e.vers_enfant(p, b'x'), -1)
    # sans argument : ECHO8 écrit seulement \n
    p = e.lancer('ECHO8.IRX', None, 1)
    e.banc.images(10)
    r = e.lire(p) if p is not None else None
    e.egal('sans argument : ECHO8 écrit « \\n » seulement', r and r[1], b'\n')
    e.egal('et fin_enfant = 1, code 0', e.fin_enfant(p) if p is not None else None, (1, 0))
    return e


def S80b_arguments(noyau):
    """S80 : arguments : 63 caractères passent, 64 : −1 sans rien lancer ; nom absent : −1 ; minuscules ; lire_arguments (max, fin à 0, vide)."""
    e = Essai8('S80b', noyau)
    e.boot()
    m0 = e.mem()
    l63 = ''.join(chr(97 + i % 26) for i in range(63))
    p = e.lancer('ECHO8.IRX', l63, 1)
    e.ok('ligne de 63 caractères : lancée', p is not None and p >= 0, 'obtenu %r (%s)' % (p, e.raison))
    e.banc.images(12)
    r = e.lire(p) if p is not None else None
    e.egal('ligne de 63 caractères : ECHO8 la recopie exactement', r and r[1], l63.encode() + b'\n')
    e.egal('...et la place se libère après fin_enfant', e.fin_enfant(p) if p is not None else None, (1, 0))
    m1 = e.mem()
    p = e.lancer('ECHO8.IRX', l63 + 'x', 1)
    e.egal('ligne de 64 caractères : lancer_avec rend −1', p, -1)
    m2 = e.mem()
    e.egal('...et ne lance rien (places libres inchangées)', m2 and m2['t'][0], m1 and m1['t'][0])
    e.egal('programme absent : −1', e.lancer('ABSENT.IRX', 'x', 1), -1)
    p = e.lancer('echo8.irx', 'min', 1)
    e.ok('nom en minuscules « echo8.irx » : trouvé (le noyau met tout en majuscules, §6.2)', p is not None and p >= 0, 'obtenu %r (%s)' % (p, e.raison))
    e.banc.images(12)
    r = e.lire(p) if p is not None and p >= 0 else None
    e.egal('...et ses arguments sont gardés tels quels (casse comprise)', r and r[1], b'min\n')
    if p is not None and p >= 0:
        e.fin_enfant(p)
    e.egal('nom sans .IRX (« ECHO8 ») : pas trouvé, −1 (§2.2 : « tel quel, .IRX compris »)', e.lancer('ECHO8', 'x', 1), -1)
    # lire_arguments : ARGS8 écrit sur l'UART
    debut = e.marque()
    p = e.lancer('ARGS8.IRX', 'abcdefgh ij', 1)
    e.banc.images(15)
    a = [x for x in e.msgs('ARGS8', debut) if len(x) > 1 and x[1] in ('A', 'B')]
    A = [x for x in a if x[1] == 'A']
    B = [x for x in a if x[1] == 'B']
    e.egal('lire_arguments(d, 100) : r = 11 (« abcdefgh ij »)', A and int(A[0][2]), 11)
    e.egal('...et d = « abcdefgh ij » (un 0 à la fin)', A and A[0][3], 'abcdefgh ij'.encode().hex().upper())
    e.egal('lire_arguments(d, 5) : d = 4 caractères au plus (« abcd »), puis 0', B and B[0][3], 'abcd'.encode().hex().upper())
    e.egal('...et rien n\'est écrit après la fin de la fenêtre de 5 cases (la case 5 reste intacte)', B and B[0][4], '1')
    if B:
        r5 = int(B[0][2])
        if r5 in (4, 11):
            e.note('lire_arguments(d, 5) avec 11 caractères : rend %d (%s) ; le contrat dit « rend leur longueur » : %s' % (
                r5, 'la longueur entière' if r5 == 11 else 'les caractères copiés', 'ambigu (longueur des arguments ou des caractères copiés ?) ; lecture stricte non tranchée'))
        else:
            e.ok('lire_arguments(d, 5) rend 11 (longueur) ou 4 (copiés)', False, 'obtenu %d' % r5)
    e.vider(p) if p is not None and p >= 0 else None
    if p is not None and p >= 0:
        e.fin_enfant(p)
    debut = e.marque()
    p = e.lancer('ARGS8.IRX', None, 1)
    e.banc.images(15)
    a = [x for x in e.msgs('ARGS8', debut) if len(x) > 1 and x[1] == 'A']
    e.egal('sans argument : lire_arguments rend 0 et d est vide', a and (int(a[0][2]), a[0][3]), (0, '-'))
    if p is not None and p >= 0:
        e.fin_enfant(p)
    t = e.q('AR 10')
    e.ok('lire_arguments chez API8 (lancé par DEMARRE.TXT, sans argument) : rend 0', t is not None and int(t[0]) == 0, 'obtenu %r (%s)' % (t, e.raison))
    return e


def S80c_compte_2000(noyau):
    """S80 : COMPTE 2000 lu toutes les 10 images : 2 000 lignes dans l'ordre, aucune perdue ; la sortie est limitée à 512 caractères par lecture ; état 2 quand elle est pleine."""
    e = Essai8('S80c', noyau)
    e.boot()
    p = e.lancer('COMPTE.IRX', '2000', 1)
    e.ok('COMPTE 2000 lancé', p is not None and p >= 0, 'obtenu %r (%s)' % (p, e.raison))
    if p is None:
        p = 99
    e.banc.images(8)
    i = e.info(p)
    e.ok('sortie pleine (512 caractères non lus) : le programme attend, état 2', i is not None and i['r'] == 1 and i['t'][4] == 2, 'obtenu %r (%s)' % (i, e.raison))
    attendu = compte(2000)
    got, tailles, tours = b'', [], 0
    while len(got) < len(attendu) and tours < 400:
        r = e.lire(p)
        if r is None:
            break
        tailles.append(r[0])
        got += r[1]
        e.banc.images(9)
        tours += 1
    e.egal('2 000 lignes lues dans l\'ordre, aucune perdue (%d octets)' % len(attendu), got == attendu, True,
           'lu %d octets sur %d, premier écart à l\'octet %s' % (len(got), len(attendu), next((k for k, (a, b) in enumerate(zip(got, attendu)) if a != b), None)))
    e.ok('chaque lecture rend au plus 512 caractères (taille de la sortie, §2.3)', tailles and max(tailles) <= 512, 'plus grosse lecture : %s' % (max(tailles) if tailles else None))
    e.ok('au moins une lecture rend 512 caractères (la sortie était pleine)', 512 in tailles, 'tailles : %s' % tailles[:8])
    e.banc.images(10)
    e.egal('fin_enfant : 1, code 0', e.fin_enfant(p), (1, 0))
    i = e.info(p)
    e.egal('la place est libre', i and i['r'], 0)
    e.pile('après S80c')
    return e


def S80d_lit_entree(noyau):
    """S80 : LIT : vers_enfant("abc\\n") donne ABC\\n ; fin de l'entrée (n = −1) : LIT finit avec le code 0 ; état 3 quand il attend ; entrée par morceaux."""
    e = Essai8('S80d', noyau)
    e.boot()
    debut = e.marque()
    p = e.lancer('LIT.IRX', None, 1)
    e.ok('LIT lancé', p is not None and p >= 0, 'obtenu %r (%s)' % (p, e.raison))
    if p is None:
        p = 99
    e.banc.images(8)
    e.egal('LIT attend son entrée : info_place rend 1, état 3', e.etat(p), (1, 3))
    e.egal('vers_enfant(« abc\\n ») accepte 4 caractères', e.vers_enfant(p, b'abc\n'), 4)
    e.banc.images(6)
    r = e.lire(p)
    e.egal('lire_enfant rend « ABC\\n »', r and r[1], b'ABC\n')
    e.egal('LIT attend de nouveau (état 3)', e.etat(p), (1, 3))
    e.egal('fin_enfant : 0 (pas fini)', (e.fin_enfant(p) or [None])[0], 0)
    # des morceaux : « ab » puis « c, ÿ\n » ; minuscules, majuscules, chiffres, ponctuation
    e.vers_enfant(p, b'Hello, wOrld 12')
    e.banc.images(4)
    e.vers_enfant(p, b'3 xyz{|}~\n')
    e.banc.images(6)
    r = e.vider(p)
    e.egal('entrée par morceaux : sortie « HELLO, WORLD 123 XYZ{|}~\\n » (a-z seulement en majuscules)', r, b'HELLO, WORLD 123 XYZ{|}~\n')
    e.vers_enfant(p, b'x' * 30 + b'\n')
    e.vers_enfant(p, b'y' * 30 + b'\n')
    e.banc.images(6)
    r = e.vider(p)
    e.egal('62 caractères en deux envois', r, b'X' * 30 + b'\n' + b'Y' * 30 + b'\n')
    fini = e.vers_enfant(p, None)
    e.ok('vers_enfant(n = −1) : fin de l\'entrée acceptée (rend 0 ou le nombre de caractères, pas −1)', fini is not None and fini >= 0, 'obtenu %r (%s)' % (fini, e.raison))
    e.banc.images(8)
    r = e.vider(p)
    e.egal('...rien de plus dans la sortie', r, b'')
    e.egal('...LIT finit : fin_enfant 1, code 0', e.fin_enfant(p), (1, 0))
    fin = [x for x in e.msgs('LIT', debut) if len(x) > 1 and x[1] == 'FIN']
    e.egal('...et LIT a lu 4 + 15 + 10 + 62 = 91 caractères en tout', fin and int(fin[0][2]), 91)
    return e


def S80e_non_attache(noyau):
    """S80 : non attaché : rien n'est gardé, getchar() rend −1 (lire_parent rend 0), vers_parent jette ; la place se libère à la fin ; vers_enfant et lire_enfant : −1."""
    e = Essai8('S80e', noyau)
    e.boot()
    m0 = e.mem()
    debut = e.marque()
    p = e.lancer('LIT.IRX', None, 0)
    e.ok('LIT lancé non attaché (lien = 0)', p is not None and p >= 0, 'obtenu %r (%s)' % (p, e.raison))
    e.banc.images(15)
    r = [x for x in e.msgs('LIT', debut) if len(x) > 1 and x[1] == 'R']
    e.egal('LIT non attaché : lire_parent rend 0 tout de suite (« 0 si je ne suis pas attaché »)', r and int(r[0][2]), 0)
    e.egal('...la place est libre à sa fin (info_place 0)', (e.info(p) or {}).get('r') if p is not None and p >= 0 else None, 0)
    p = e.lancer('ECHO8.IRX', 'perdu', 0)
    e.banc.images(12)
    e.egal('ECHO8 non attaché : sa sortie est jetée ; lire_enfant(p) : −1 (pas un enfant attaché)', (e.lire(p) or [None])[0] if p is not None else None, -1)
    e.egal('...sa place est libre à sa fin', (e.info(p) or {}).get('r') if p is not None and p >= 0 else None, 0)
    p = e.lancer('COMPTE.IRX', '3000', 0)
    e.banc.images(30)
    e.egal('COMPTE 3000 non attaché : il ne bloque pas (sortie jetée), sa place est libre', (e.info(p) or {}).get('r') if p is not None and p >= 0 else None, 0)
    debut = e.marque()
    p = e.lancer('PRINTF8.IRX', None, 0)
    e.banc.images(20)
    g = [x for x in e.msgs('PRINTF8', debut) if len(x) > 3 and x[1] == 'GC']
    e.egal('PRINTF8 non attaché (libc des .IRX) : getchar() rend −1, deux fois', g and (g[0][2], g[0][3]), ('-1', '-1'))
    e.egal('...et sa place est libre', (e.info(p) or {}).get('r') if p is not None and p >= 0 else None, 0)
    m1 = e.mem()
    e.egal('memoire_libre : 15 places libres, rien n\'est resté', m1 and m1['t'][0], 15)
    # API8 lui-même n'est pas attaché
    t = e.q('VP 4142')
    e.egal('vers_parent chez un programme non attaché : rend n (2), les caractères sont jetés', t and int(t[0]), 2)
    t = e.q('LP 10')
    e.egal('lire_parent chez un programme non attaché : rend 0 sans attendre', t and int(t[0]), 0)
    # un programme vivant non attaché
    p = e.lancer('FENETRE.IRX', None, 0)
    e.banc.images(10)
    e.egal('lire_enfant sur un programme lancé non attaché : −1', (e.lire(p) or [None])[0] if p is not None else None, -1)
    e.egal('vers_enfant sur un programme lancé non attaché : −1', e.vers_enfant(p, b'x') if p is not None else None, -1)
    e.egal('fin_enfant sur un programme lancé non attaché : −1', (e.fin_enfant(p) or [None])[0] if p is not None else None, -1)
    e.egal('lire_enfant sur ma propre place : −1', (e.lire(e.place_api()) or [None])[0], -1)
    for q in (16, 17, -1, 99):
        e.egal('lire_enfant(%d) hors des 16 places : −1' % q, (e.lire(q) or [None])[0], -1)
    if p is not None and p >= 0:
        e.terminer(p, 1)
    return e


def S80f_printf(noyau):
    """S80 : la libc des .IRX (§2.3) : printf, puts, putchar écrivent dans la sortie ; getchar lit l'entrée ; \\n reste \\n."""
    e = Essai8('S80f', noyau)
    e.boot()
    if not os.path.exists(os.path.join(P8.GEN, 'PRINTF8.IRX')):
        e.ok('PRINTF8.IRX (prend lib/irx.h) se compile', False, P8.FLUX.get('printf8', '')[:400])
        return e
    debut = e.marque()
    p = e.lancer('PRINTF8.IRX', None, 1)
    e.ok('PRINTF8 lancé attaché', p is not None and p >= 0, 'obtenu %r (%s)' % (p, e.raison))
    if p is None:
        p = 99
    e.banc.images(10)
    r = e.vider(p)
    e.egal('printf("n=%d %s\\n", 42, "ok"), puts("abc"), putchar(\'x\'), putchar(\'\\n\') : sortie exacte, \\n reste \\n', r, b'n=42 ok\nabc\nx\n')
    e.egal('getchar() attend l\'entrée : état 3', e.etat(p), (1, 3))
    e.egal('vers_enfant(« z ») accepte 1 caractère', e.vers_enfant(p, b'z'), 1)
    e.banc.images(6)
    e.egal('le second getchar attend : toujours état 3', e.etat(p), (1, 3))
    e.vers_enfant(p, None)
    e.banc.images(8)
    g = [x for x in e.msgs('PRINTF8', debut) if len(x) > 3 and x[1] == 'GC']
    e.egal('getchar() rend « z » (122) puis −1 à la fin de l\'entrée', g and (g[0][2], g[0][3]), ('122', '-1'))
    e.egal('PRINTF8 finit avec le code 3', e.fin_enfant(p), (1, 3))
    return e


def S80g_parent_quitte(noyau):
    """S80 : parent qui quitte : l'enfant continue, t[3] = −1, sa place se libère à sa fin ; un enfant déjà fini libère sa place tout de suite."""
    e = Essai8('S80g', noyau)
    e.boot()
    m0 = e.mem()
    # 1. l'enfant a une fenêtre : il survit à son père
    debut = e.marque()
    pp = e.lancer('PERE8.IRX', 'w', 0)
    e.ok('PERE8 lancé (non attaché)', pp is not None and pp >= 0, 'obtenu %r (%s)' % (pp, e.raison))
    ench = e.attendre(lambda: [x for x in e.msgs('PERE8', debut) if len(x) > 3 and x[1] == 'ENFANT'], 120)
    c = int(ench[0][2]) if ench else None
    e.ok('PERE8 écrit la place de son enfant FENETRE', c is not None and c >= 0, 'rien (%r)' % (e.msgs('PERE8', debut),))
    if c is None:
        c = 99
    e.banc.images(5)
    i = e.info(c)
    e.ok('pendant que le père vit : t[3] = la place du père', i is not None and i['r'] == 1 and i['t'][3] == pp, 'obtenu %r (père %r)' % (i, pp))
    e.attendre(lambda: [x for x in e.msgs('PERE8', debut) if len(x) > 1 and x[1] == 'FIN'], 120)
    e.banc.images(10)
    e.egal('le père a fini : sa place est libre', (e.info(pp) or {}).get('r'), 0)
    i = e.info(c)
    e.ok('l\'enfant continue seul : place prise, t[3] = −1 (pas de parent), une fenêtre', i is not None and i['r'] == 1 and i['t'][3] == -1 and i['t'][0] == 1,
         'obtenu %r (%s)' % (i, e.raison))
    e.egal('lire_enfant sur lui : −1 (il n\'est plus attaché à moi, ni à personne)', (e.lire(c) or [None])[0], -1)
    d2 = e.marque()
    e.egal('terminer(c, 0) : 0', e.terminer(c, 0), 0)
    e.attendre(lambda: (e.info(c) or {}).get('r') == 0, 60)
    e.egal('...FERMER reçu, il finit, et sa place se libère toute seule (pas de parent)', (e.info(c) or {}).get('r'), 0)
    e.ok('...FENETRE a bien reçu FERMER', bool([x for x in e.msgs('FENETRE', d2) if len(x) > 1 and x[1] == 'FERMER']), 'UART : %r' % e.msgs('FENETRE', d2))
    # 2. l'enfant est déjà fini quand le père part : sa place se libère tout de suite
    debut = e.marque()
    pp = e.lancer('PERE8.IRX', 'f', 0)
    ench = e.attendre(lambda: [x for x in e.msgs('PERE8', debut) if len(x) > 3 and x[1] == 'ENFANT'], 120)
    c = int(ench[0][2]) if ench else None
    e.attendre(lambda: [x for x in e.msgs('PERE8', debut) if len(x) > 1 and x[1] == 'FIN'], 120)
    e.banc.images(6)
    e.egal('enfant déjà fini, sortie non lue : à la sortie du père sa place est libérée', (e.info(c) or {}).get('r') if c is not None else None, 0)
    # 3. l'enfant est bloqué sortie pleine quand le père part : détaché, sa sortie est jetée, il finit, sa place se libère
    debut = e.marque()
    pp = e.lancer('PERE8.IRX', None, 0)
    ench = e.attendre(lambda: [x for x in e.msgs('PERE8', debut) if len(x) > 3 and x[1] == 'ENFANT'], 120)
    c = int(ench[0][2]) if ench else None
    e.banc.images(4)
    i = e.info(c) if c is not None else None
    e.ok('COMPTE 3000 attaché à PERE8 : sortie pleine, état 2', i is not None and i['r'] == 1 and i['t'][4] == 2 and i['t'][3] == pp, 'obtenu %r (père %r, %s)' % (i, pp, e.raison))
    e.attendre(lambda: [x for x in e.msgs('PERE8', debut) if len(x) > 1 and x[1] == 'FIN'], 120)
    e.banc.images(4)
    i = e.info(c) if c is not None else None
    e.ok('le père a fini : l\'enfant n\'a plus de parent (t[3] = −1) ou a déjà fini', i is not None and (i['r'] == 0 or i['t'][3] == -1), 'obtenu %r' % (i,))
    e.attendre(lambda: (e.info(c) or {}).get('r') == 0, 60)
    e.egal('...sa sortie jetée, il finit et sa place se libère', (e.info(c) or {}).get('r') if c is not None else None, 0)
    m1 = e.mem()
    e.egal('memoire_libre : toutes les places et fenêtres rendues', m1 and (m1['t'][0], m1['t'][1], m1['t'][2]), m0 and (m0['t'][0], m0['t'][1], m0['t'][2]))
    return e


def S80h_terminer(noyau):
    """S80 : terminer : forcé sur un programme qui attend (états 2 et 3), fenêtres disparues, code −1 au parent ; doux : FERMER à la fenêtre ; −2 pour moi ; −1 place libre ou hors limites."""
    e = Essai8('S80h', noyau)
    e.boot()
    moi = e.place_api()
    m0 = e.mem()
    # forcé : BOUCLE bloqué sortie pleine (état 2)
    p = e.lancer('BOUCLE.IRX', None, 1)
    e.banc.images(8)
    e.egal('BOUCLE attaché attend que je lise (état 2)', e.etat(p) if p is not None else None, (1, 2))
    e.egal('terminer(p, 1) : 0', e.terminer(p, 1) if p is not None else None, 0)
    e.banc.images(4)
    e.egal('...arrêté tout de suite : état 4 (fini, code pas encore lu)', e.etat(p) if p is not None else None, (1, 4))
    r = e.vider(p) if p is not None else None
    e.egal('...sa sortie (512 caractères déjà écrits) reste lisible', r, pattern(512))
    e.egal('...fin_enfant : 1, code −1 (arrêté par terminer)', e.fin_enfant(p) if p is not None else None, (1, -1))
    # forcé : LIT qui attend son entrée (état 3)
    p = e.lancer('LIT.IRX', None, 1)
    e.banc.images(8)
    e.egal('LIT attend son entrée (état 3)', e.etat(p) if p is not None else None, (1, 3))
    e.egal('terminer(p, 0) sur un programme sans fenêtre : arrêté tout de suite (0)', e.terminer(p, 0) if p is not None else None, 0)
    e.banc.images(4)
    e.egal('...état 4', e.etat(p) if p is not None else None, (1, 4))
    e.egal('...fin_enfant : 1, code −1', e.fin_enfant(p) if p is not None else None, (1, -1))
    # forcé : FENETRE : ses fenêtres disparaissent
    f0 = e.fenetres()
    debut = e.marque()
    p = e.lancer('FENETRE.IRX', None, 1)
    e.banc.images(10)
    ouv = [x for x in e.msgs('FENETRE', debut) if len(x) > 2 and x[1] == 'OUVERT']
    fnum = int(ouv[0][2]) if ouv else None
    f1 = e.fenetres()
    e.ok('FENETRE ouvre une fenêtre : elle est dans fenetres()', fnum is not None and f1 is not None and fnum in f1, 'f = %r ; fenetres() = %r' % (fnum, f1))
    i = e.info(p) if p is not None else None
    e.egal('...info_place : une fenêtre', i and i['t'][0], 1)
    e.egal('...état 1 (attend un événement)', i and i['t'][4], 1)
    e.egal('terminer(p, 1) : 0', e.terminer(p, 1) if p is not None else None, 0)
    e.banc.images(6)
    f2 = e.fenetres()
    e.ok('...ses fenêtres disparaissent de fenetres()', fnum is not None and f2 is not None and fnum not in f2 and f0 is not None and f2 == f0, 'avant %r, avec %r, après %r' % (f0, f1, f2))
    r = e.vider(p) if p is not None else None
    e.egal('...sa sortie « fenetre ouverte\\n » est lisible', r, b'fenetre ouverte\n')
    e.egal('...fin_enfant : 1, code −1', e.fin_enfant(p) if p is not None else None, (1, -1))
    m1 = e.mem()
    e.egal('...la mémoire de la carte graphique est rendue (blocs libres comme au départ)', m1 and m1['t'][2], m0 and m0['t'][2])
    # doux : FENETRE reçoit FERMER
    debut = e.marque()
    p = e.lancer('FENETRE.IRX', None, 1)
    e.banc.images(10)
    e.egal('terminer(p, 0) sur un programme à fenêtre : 0', e.terminer(p, 0) if p is not None else None, 0)
    e.banc.images(10)
    e.ok('...il a reçu FERMER (le programme l\'écrit sur l\'UART)', bool([x for x in e.msgs('FENETRE', debut) if len(x) > 1 and x[1] == 'FERMER']), 'UART : %r' % e.msgs('FENETRE', debut))
    e.egal('...il a fini mais sa sortie n\'est pas lue : sa place reste prise, état 4 (§2.2)', e.etat(p) if p is not None else None, (1, 4))
    e.egal('...ses fenêtres sont fermées dès qu\'il a fini (fenetres() comme avant son lancement)', e.fenetres(), f0)
    r = e.vider(p) if p is not None else None
    e.egal('...il finit de lui-même : sortie lue, puis fin_enfant 1 et code 7 (celui de son main)', e.fin_enfant(p) if p is not None else None, (1, 7))
    # un programme à fenêtre qui ignore FERMER : terminer(p, 0) ne l'arrête pas ; terminer(p, 1) si
    debut = e.marque()
    p = e.lancer('FENETRE.IRX', 's', 1)
    e.banc.images(10)
    e.egal('FENETRE « sourd » : terminer(p, 0) rend 0', e.terminer(p, 0) if p is not None else None, 0)
    e.banc.images(12)
    e.ok('...il a reçu FERMER (@FENETRE SOURD) et l\'ignore : la place reste prise, il attend toujours (état 1)', bool([x for x in e.msgs('FENETRE', debut) if len(x) > 1 and x[1] == 'SOURD'])
         and (e.etat(p) if p is not None else None) == (1, 1), 'UART %r ; état %r' % (e.msgs('FENETRE', debut), e.etat(p) if p is not None else None))
    e.egal('...terminer(p, 1) l\'arrête : 0', e.terminer(p, 1) if p is not None else None, 0)
    e.banc.images(6)
    e.egal('...fenêtres disparues', e.fenetres(), f0)
    e.vider(p) if p is not None else None
    e.egal('...code −1', e.fin_enfant(p) if p is not None else None, (1, -1))
    # cas d'erreur
    e.egal('terminer(ma_place(), 0) : −2 (c\'est l\'appelant)', e.terminer(moi, 0), -2)
    e.egal('terminer(ma_place(), 1) : −2', e.terminer(moi, 1), -2)
    libre = next((k for k in range(16) if k != moi and (e.info(k) or {}).get('r') == 0), None)
    e.egal('terminer(place libre, 0) : −1', e.terminer(libre, 0) if libre is not None else None, -1)
    e.egal('terminer(place libre, 1) : −1', e.terminer(libre, 1) if libre is not None else None, -1)
    for q in (16, 17, 100, -1):
        e.egal('terminer(%d, 1) hors de 0-15 : −1' % q, e.terminer(q, 1), -1)
    return e


def S80i_info_place(noyau):
    """S80 : info_place : nom, fenêtres, mots de code = taille du fichier en mots − 1, secondes de processeur d'un programme qui calcule, parent, état ; −1 hors limites."""
    e = Essai8('S80i', noyau)
    e.boot()
    moi = e.place_api()
    i = e.info(moi)
    e.ok('info_place(ma place) : 1, nom API8.IRX', i is not None and i['r'] == 1 and i['nom'] == 'API8.IRX', 'obtenu %r (%s)' % (i, e.raison))
    e.egal('...une fenêtre', i and i['t'][0], 1)
    e.egal('...mots de code = taille de API8.IRX en mots − 1 (%d)' % mots_irx('API8'), i and i['t'][2], mots_irx('API8'))
    e.egal('...pas de parent (t[3] = −1)', i and i['t'][3], -1)
    e.egal('...état 0 (je tourne : prêt)', i and i['t'][4], 0)
    libre = next((k for k in range(16) if k != moi and (e.info(k) or {}).get('r') == 0), None)
    i = e.info(libre) if libre is not None else None
    e.egal('place libre : info_place rend 0', i and i['r'], 0)
    for q in (16, 17, 100, -1, -5):
        i = e.info(q)
        e.egal('info_place(%d) hors de 0-15 : −1' % q, i and i['r'], -1)
    # un programme à fenêtre, attaché à moi
    p = e.lancer('FENETRE.IRX', None, 1)
    e.banc.images(12)
    i = e.info(p) if p is not None else None
    e.egal('FENETRE : nom FENETRE.IRX', i and i['nom'], 'FENETRE.IRX')
    e.egal('...une fenêtre', i and i['t'][0], 1)
    e.egal('...mots de code = taille de FENETRE.IRX en mots − 1 (%d)' % mots_irx('FENETRE'), i and i['t'][2], mots_irx('FENETRE'))
    e.egal('...parent = ma place', i and i['t'][3], moi)
    e.egal('...état 1 (attend un événement)', i and i['t'][4], 1)
    e.egal('...temps de processeur : 0 seconde (il n\'a presque rien fait)', i and i['t'][1], 0)
    if p is not None:
        e.terminer(p, 1)
        e.vider(p)
        e.fin_enfant(p)
    # un programme qui calcule : 3 s d'émulation, ≥ 1 s de processeur
    c0 = e.banc.cpu.cycles
    p = e.lancer('CALCUL.IRX', None, 0)
    e.banc.images(int(3 * 60) - 1)
    i = e.info(p) if p is not None else None
    ecoule = (e.banc.cpu.cycles - c0) / SEC
    e.ok('CALCUL (12 ms de calcul à chaque image) après %.1f s : t[1] ≥ 1 seconde de processeur' % ecoule, i is not None and i['t'][1] >= 1, 'obtenu %r' % (i,))
    if i is not None and i['t'][1] > ecoule + 1:
        e.note('CALCUL : t[1] = %d s de processeur après %.1f s d\'émulation (plus que le temps écoulé)' % (i['t'][1], ecoule))
    elif i is not None:
        e.note('CALCUL : t[1] = %d s de processeur après %.1f s d\'émulation (12 ms de calcul par image de 16,7 ms : environ 70 %%)' % (i['t'][1], ecoule))
    j = e.info(moi)
    e.ok('API8, qui ne fait presque rien : moins de processeur que CALCUL', i is not None and j is not None and j['t'][1] <= i['t'][1], 'API8 %r, CALCUL %r' % (j and j['t'][1], i and i['t'][1]))
    if p is not None:
        e.terminer(p, 1)
    return e


def S80j_memoire(noyau):
    """S80 : memoire_libre : places, fenêtres, blocs de la carte graphique (3 188 pour 600 × 340 ; 32 636 au départ moins les fenêtres de DEMARRE.TXT), pile du noyau ; rend le nombre de mots écrits."""
    e = Essai8('S80j', noyau)
    e.boot()
    m0 = e.mem()
    e.egal('memoire_libre(t, 8) rend 5 (le nombre de mots écrits)', m0 and m0['n'], 5)
    e.ok('...les 3 cases suivantes ne sont pas touchées', m0 is not None and m0['t'][5:8] == [30583] * 3, 'cases : %r' % (m0 and m0['t'],))
    if m0 is None:
        m0 = dict(n=-9, t=[None] * 8)
    t0 = m0['t']
    e.egal('t[0] : 15 places libres sur 16 (seul API8 tourne)', t0[0], 15)
    e.egal('t[1] : 19 fenêtres libres sur 20 (API8 en a une)', t0[1], 19)
    attendu = BLOCS_DEPART - blocs(220, 60)
    e.egal('t[2] : blocs de 64 mots libres = %d (calcul §8) − la fenêtre de API8 (220 × 60 = %d blocs) = %d' % (BLOCS_DEPART, blocs(220, 60), attendu), t0[2], attendu)
    if t0[2] is not None and t0[2] != attendu:
        e.note('t[2] au départ : %d blocs libres ; le contrat en promet %d (écart %d blocs = %d mots)' % (t0[2], attendu, attendu - t0[2], 64 * (attendu - t0[2])))
    e.egal('t[3] : le plus grand morceau libre = tous les blocs libres (une seule fenêtre, rien de fragmenté)', t0[3], t0[2])
    e.ok('t[4] : mots de la pile du noyau jamais touchés : entre 1 et 27 648 (zone 0x1000-0x7BFF)', t0[4] is not None and 1 <= t0[4] <= 27648, 'obtenu %r' % t0[4])
    e.note('pile du noyau jamais touchée au départ : %s mots' % t0[4])
    m = e.mem(3)
    e.egal('memoire_libre(t, 3) rend 3 et n\'écrit que 3 mots (t[3] et suivants intacts)', m and (m['n'], m['t'][3:8]), (3, [30583] * 5))
    m = e.mem(0)
    e.egal('memoire_libre(t, 0) rend 0, rien écrit', m and (m['n'], m['t'][0:2]), (0, [30583] * 2))
    # une fenêtre de 600 × 340
    p = e.lancer('FENETRE.IRX', None, 1)
    e.banc.images(10)
    m1 = e.mem()
    t1 = m1['t'] if m1 else [None] * 8
    e.egal('après un lancement : une place de moins (14)', t1[0], 14)
    e.egal('...une fenêtre de moins (18)', t1[1], 18)
    e.egal('...une fenêtre de 600 × 340 prend %d blocs' % BLOCS_FENETRE_600x340, None if t1[2] is None else t0[2] - t1[2], BLOCS_FENETRE_600x340)
    e.egal('...blocs de 64 mots : %d × 340 / 64 arrondi vers le haut = %d' % (600, blocs(600, 340)), blocs(600, 340), BLOCS_FENETRE_600x340)
    e.ok('...le plus grand morceau libre est au plus le total libre', t1[3] is not None and t1[2] is not None and 0 < t1[3] <= t1[2], 'obtenu %r' % (t1,))
    e.ok('...la pile du noyau jamais touchée ne grandit pas (mots jamais touchés : %s puis %s)' % (t0[4], t1[4]), t1[4] is not None and t0[4] is not None and t1[4] <= t0[4], 'obtenu %r' % (t1[4],))
    # deux fenêtres
    p2 = e.lancer('FENETRE.IRX', None, 1)
    e.banc.images(10)
    m2 = e.mem()
    t2 = m2['t'] if m2 else [None] * 8
    e.egal('deux FENETRE : 13 places, 17 fenêtres, 2 × %d blocs pris' % BLOCS_FENETRE_600x340, (t2[0], t2[1], None if t2[2] is None else t0[2] - t2[2]), (13, 17, 2 * BLOCS_FENETRE_600x340))
    e.ok('...pile : toujours pas plus de mots touchés qu\'avant', t2[4] is not None and t1[4] is not None and t2[4] <= t1[4], 'obtenu %r puis %r' % (t1[4], t2[4]))
    for q in (p, p2):
        if q is not None:
            e.terminer(q, 1)
            e.vider(q)
            e.fin_enfant(q)
    e.banc.images(4)
    m3 = e.mem()
    t3 = m3['t'] if m3 else [None] * 8
    e.egal('tout fini : places, fenêtres et blocs comme au départ', t3[0:4], t0[0:4])
    return e


def S80k_temps_version(noyau):
    """S80 : depuis_depart (3 s d'émulation : 3 s à 1 près ; insensible à regler_heure) ; version() = 0x0D01 (0x0801 à la fin du lot 1)."""
    e = Essai8('S80k', noyau)
    e.boot()
    t = e.q('VR')
    v = int(t[0], 16) if t else None
    e.egal('version() = 0x%04X (fonctions 36 à 56)' % VERSION_ATTENDUE, v, VERSION_ATTENDUE)

    def total():
        r = e.q('DD')
        if not r:
            return None
        j, h, m, s = [int(x) for x in r]
        return (j, h, m, s)
    d0, c0 = total(), e.banc.cpu.cycles
    e.ok('depuis_depart : j ≥ 0, 0 ≤ h ≤ 23, 0 ≤ m, s ≤ 59 (et des valeurs écrites)', d0 is not None and d0[0] >= 0 and 0 <= d0[1] <= 23 and 0 <= d0[2] <= 59 and 0 <= d0[3] <= 59, 'obtenu %r (%s)' % (d0, e.raison))
    e.ok('depuis_depart : l\'écart avec le démarrage du banc ≤ quelques secondes (le noyau vient de démarrer)', d0 is not None and d0[0] == 0 and d0[1] == 0 and d0[2] == 0 and d0[3] <= 15, 'obtenu %r' % (d0,))
    e.banc.images(3 * 60)
    d1, c1 = total(), e.banc.cpu.cycles
    s = lambda d: d[0] * 86400 + d[1] * 3600 + d[2] * 60 + d[3]       # noqa: E731
    ecoule = (c1 - c0) / SEC
    e.ok('après %.1f s d\'émulation : depuis_depart a avancé de 3 s à 1 près' % ecoule, d0 is not None and d1 is not None and abs((s(d1) - s(d0)) - ecoule) <= 1, 'avant %r, après %r' % (d0, d1))
    # regler_heure ne touche pas depuis_depart
    e.q('H 23 59 50', tag='OK')
    h = e.q('T')
    e.ok('regler_heure(23, 59, 50) a été fait (heure() le montre)', h is not None and int(h[0]) == 23 and int(h[1]) == 59, 'obtenu %r' % (h,))
    d2, c2 = total(), e.banc.cpu.cycles
    ecoule = (c2 - c1) / SEC
    e.ok('regler_heure n\'y touche pas : depuis_depart a avancé de %.1f s (à 1 près), pas de 23 h' % ecoule, d1 is not None and d2 is not None and abs((s(d2) - s(d1)) - ecoule) <= 1, 'avant %r, après %r' % (d1, d2))
    e.banc.images(60 * 12)
    d3, c3 = total(), e.banc.cpu.cycles
    e.ok('12 s plus tard (l\'heure a passé minuit) : depuis_depart a avancé de %.1f s à 1 près, jamais en arrière' % ((c3 - c2) / SEC),
         d2 is not None and d3 is not None and s(d3) >= s(d2) and abs((s(d3) - s(d2)) - (c3 - c2) / SEC) <= 1, 'avant %r, après %r' % (d2, d3))
    return e


def S80l_places_pleines(noyau):
    """S80 : 16 places : 15 programmes attachés + API8 ; le 16e lancement rend −1 ; tout se libère."""
    e = Essai8('S80l', noyau)
    e.boot()
    moi = e.place_api()
    places = []
    for k in range(15):
        places.append(e.lancer('BOUCLE.IRX', None, 1))
    e.egal('15 lancements de BOUCLE : 15 places différentes, de 0 à 15, sauf la mienne', sorted(p for p in places if p is not None), sorted(set(range(16)) - {moi}))
    e.banc.images(10)
    m = e.mem()
    e.egal('memoire_libre : 0 place libre', m and m['t'][0], 0)
    e.egal('le 16e lancement : −1 (plus de place)', e.lancer('BOUCLE.IRX', None, 1), -1)
    e.egal('...aussi non attaché', e.lancer('ECHO8.IRX', None, 0), -1)
    ok_etat = [e.etat(p) for p in places if p is not None]
    e.ok('les 15 BOUCLE attendent (état 2, sortie pleine) : le noyau tourne toujours', all(x == (1, 2) for x in ok_etat), 'états : %r' % ok_etat[:15])
    for p in places:
        if p is not None:
            e.terminer(p, 1)
    e.banc.images(4)
    bons = 0
    for p in places:
        if p is not None:
            e.vider(p, max_tours=6, pas=1)
            if e.fin_enfant(p) == (1, -1):
                bons += 1
    e.egal('terminer(p, 1) sur les 15 : tous finissent avec le code −1 et se libèrent', bons, len([p for p in places if p is not None]))
    m = e.mem()
    e.egal('memoire_libre : 15 places libres de nouveau', m and m['t'][0], 15)
    p = e.lancer('ECHO8.IRX', 'ok', 1)
    e.ok('on peut de nouveau lancer', p is not None and p >= 0, 'obtenu %r (%s)' % (p, e.raison))
    return e


def S80m_detacher(noyau):
    """S80 : detacher : l'enfant continue seul, sa sortie est jetée, son entrée est finie, sa place se libère à sa fin ; l'appelant n'a plus de lien."""
    e = Essai8('S80m', noyau)
    e.boot()
    p = e.lancer('COMPTE.IRX', '2000', 1)
    e.banc.images(8)
    r = e.lire(p) if p is not None else None
    e.egal('COMPTE 2000 attaché : première lecture de 512 caractères', r and r[0], 512)
    e.q('DE %d' % (p if p is not None else 99), tag='OK')
    e.attendre(lambda: (e.info(p) or {}).get('r') == 0, 120, 2)
    e.egal('detacher : COMPTE finit tout seul (sortie jetée) et sa place se libère', (e.info(p) or {}).get('r') if p is not None else None, 0)
    e.egal('...lire_enfant(p) : −1 (plus mon enfant)', (e.lire(p) or [None])[0] if p is not None else None, -1)
    e.egal('...fin_enfant(p) : −1', (e.fin_enfant(p) or [None])[0] if p is not None else None, -1)
    debut = e.marque()
    p = e.lancer('LIT.IRX', None, 1)
    e.banc.images(8)
    e.egal('LIT attend (état 3)', e.etat(p) if p is not None else None, (1, 3))
    e.q('DE %d' % (p if p is not None else 99), tag='OK')
    e.banc.images(10)
    e.egal('detacher : son entrée est finie, LIT sort (lire_parent rend 0) et sa place se libère', (e.info(p) or {}).get('r') if p is not None else None, 0)
    fin = [x for x in e.msgs('LIT', debut) if len(x) > 1 and x[1] == 'FIN']
    e.egal('...LIT a vu la fin de l\'entrée avec 0 caractère lu', fin and fin[0][2], '0')
    e.egal('detacher sur une place qui n\'est pas mon enfant : sans effet, rien ne casse', (e.info(e.place_api()) or {}).get('r'), 1)
    e.q('DE 7', tag='OK')
    e.q('DE 99', tag='OK')
    e.egal('...le pilote répond encore', e.place_api() is not None, True)
    return e


def S80n_tampons(noyau):
    """S80 : tampons : sortie de 512 caractères (lecture partielle en ordre), entrée de 256 caractères (vers_enfant rend le nombre accepté)."""
    e = Essai8('S80n', noyau)
    e.boot()
    p = e.lancer('BOUCLE.IRX', None, 1)
    e.banc.images(10)
    r = e.lire(p) if p is not None else None
    e.egal('BOUCLE : première lecture = exactement 512 caractères (sa sortie pleine), dans l\'ordre a, b, c...', r and (r[0], r[1]), (512, pattern(512)))
    e.banc.images(6)
    pos = 512
    ok = True
    morceaux = []
    for n in (10, 3, 1, 25, 100):
        r = e.lire(p, n) if p is not None else None
        morceaux.append(r and r[0])
        if r is None or r[1] != pattern(n, pos) or r[0] != n:
            ok = False
        pos += n
        e.banc.images(4)
    e.ok('lectures partielles (10, 3, 1, 25, 100) : exactement ce nombre, dans l\'ordre, sans trou ni doublon', ok, 'tailles %r' % morceaux)
    vf = e.q('VF %d 300' % p) if p is not None else None
    e.egal('vers_enfant de 300 caractères à un programme qui ne lit pas : accepte 256 (taille de l\'entrée, §2.3)', vf and vf[0], '256')
    e.egal('...entrée pleine : vers_enfant rend 0', e.vers_enfant(p, b'abc') if p is not None else None, 0)
    e.egal('...encore 10 caractères de BOUCLE à lire : l\'ordre n\'a pas été touché', (e.lire(p, 10) or [None, b''])[1] if p is not None else None, pattern(10, pos))
    if p is not None:
        e.terminer(p, 1)
        e.vider(p, 80, 1)
        e.fin_enfant(p)
    return e


def S80o_codes(noyau):
    """S80 : codes de fin : return n, quitter(n), pas de code → 0 ; lancer() (n° 16) comme lancer_avec(nom, "", 0)."""
    e = Essai8('S80o', noyau)
    e.boot()
    for ligne, attendu in (('5', 5), ('0', 0), (None, 0), ('200', 200), ('q9', 9), ('q0', 0), ('q123', 123)):
        p = e.lancer('CODE.IRX', ligne, 1)
        e.banc.images(8)
        e.egal('CODE %s : fin_enfant 1 et code %d' % (ligne if ligne is not None else '(sans argument)', attendu), e.fin_enfant(p) if p is not None else None, (1, attendu))
    t = e.q('LL ECHO8.IRX')
    e.ok('lancer("ECHO8.IRX") (n° 16) lance le programme (non attaché)', t is not None and int(t[0]) >= 0, 'obtenu %r (%s)' % (t, e.raison))
    e.banc.images(12)
    p = int(t[0]) if t else None
    e.egal('...il n\'est pas attaché : sa place est libre à sa fin', (e.info(p) or {}).get('r') if p is not None else None, 0)
    return e


def S80p_deux_enfants(noyau):
    """S80 : deux enfants attachés à la fois : leurs sorties et leurs entrées ne se mélangent pas."""
    e = Essai8('S80p', noyau)
    e.boot()
    p1 = e.lancer('ECHO8.IRX', 'un', 1)
    p2 = e.lancer('ECHO8.IRX', 'deux', 1)
    e.ok('deux places différentes', p1 is not None and p2 is not None and p1 != p2 and p1 >= 0 and p2 >= 0, 'obtenu %r %r' % (p1, p2))
    e.banc.images(12)
    r2 = e.lire(p2) if p2 is not None else None
    r1 = e.lire(p1) if p1 is not None else None
    e.egal('la sortie du premier : « un\\n »', r1 and r1[1], b'un\n')
    e.egal('la sortie du second : « deux\\n »', r2 and r2[1], b'deux\n')
    e.egal('fin_enfant des deux : (1, 0)', (e.fin_enfant(p1) if p1 is not None else None, e.fin_enfant(p2) if p2 is not None else None), ((1, 0), (1, 0)))
    l1 = e.lancer('LIT.IRX', None, 1)
    l2 = e.lancer('LIT.IRX', None, 1)
    e.banc.images(8)
    e.vers_enfant(l1, b'abc\n')
    e.vers_enfant(l2, b'xyz\n')
    e.vers_enfant(l1, b'def\n')
    e.banc.images(8)
    s1 = e.vider(l1) if l1 is not None else None
    s2 = e.vider(l2) if l2 is not None else None
    e.egal('deux LIT : le premier rend « ABC\\nDEF\\n »', s1, b'ABC\nDEF\n')
    e.egal('...le second rend « XYZ\\n »', s2, b'XYZ\n')
    for q in (l1, l2):
        if q is not None:
            e.vers_enfant(q, None)
    e.banc.images(8)
    e.egal('...les deux finissent avec le code 0', (e.fin_enfant(l1) if l1 is not None else None, e.fin_enfant(l2) if l2 is not None else None), ((1, 0), (1, 0)))
    m = e.mem()
    e.egal('toutes les places sont rendues (15 libres)', m and m['t'][0], 15)
    return e


# ======================================================================================================
#  S81 : fichiers à la racine (fonctions 49 à 52)
# ======================================================================================================
A_TXT = b'contenu de A\nligne 2\n'
BASE_81 = [('f', 'A.TXT', A_TXT), ('f', 'C.TXT', b'C\n'), ('f', 'BIG.BIN', SD8.donnees_motif(70000, 7)), ('d', 'SOUS'), ('f', 'SOUS/DEDANS.TXT', b'dedans\n'),
           ('f', 'VIDE.TXT', b''), ('f', 'SANSEXT', b'abc'), ('f', 'ZZ.TXT', b'zz\n')]


def fletcher(octets):
    a = b = 0
    for c in octets:
        a = (a + c) & 0xFFFF
        b = (b + a) & 0xFFFF
    return a, b


def liste_modele(img):
    return SD8.mdir(img)


def S81a_renommer(noyau):
    """S81 : renommer("A.TXT", "B.TXT") : mdir montre B.TXT, mtype le même contenu ; −4 (existe), −1 (absent), −6 (TROPLONGNOM.TXT) ; un dossier ; « / » : −10 ; fsck propre."""
    e = Essai8('S81a', noyau, extra=BASE_81)
    e.boot()
    avant = SD8.mdir(e.img)
    racine0 = e.fs_root()
    n0 = [x[0] for x in avant]
    e.ok('(carte de départ faite avec mtools : A.TXT est dans la liste)', 'A.TXT' in n0, 'liste : %r' % n0)
    e.egal('renommer("A.TXT", "B.TXT") : 0', (e.q('RN A.TXT B.TXT') or [None])[0], '0')
    ch = e.banc.carte_finale()
    apres = SD8.mdir(ch)
    attendu = [('B.TXT' if x[0] == 'A.TXT' else x[0], x[1], x[2]) for x in avant]
    e.egal('mdir : B.TXT remplace A.TXT, tout le reste identique (même place dans le répertoire : « change les 11 octets du nom », §6.4)', apres, attendu)
    e.egal('mtype B.TXT : le contenu de A.TXT, octet pour octet', SD8.mtype(ch, 'B.TXT'), A_TXT)
    e.egal('le moniteur ouvre B.TXT juste après le renommage (fichier_op(1) : 0)', (e.q('FO 1 B.TXT') or [None])[0], '0')
    r = e.q('FR 100')
    e.egal('...et lit le contenu de A.TXT', r and (int(r[0]), bytes.fromhex(r[1]) if r[1] != '-' else b''), (len(A_TXT), A_TXT))
    e.egal('...et ne trouve plus A.TXT (fichier_op(1) : −1)', (e.q('FO 1 A.TXT') or [None])[0], '-1')
    e.egal('renommer vers un nom qui existe (C.TXT) : −4', (e.q('RN B.TXT C.TXT') or [None])[0], '-4')
    e.egal('renommer un fichier absent : −1', (e.q('RN ABSENT.TXT X.TXT') or [None])[0], '-1')
    e.egal('renommer vers TROPLONGNOM.TXT : −6 (nom invalide)', (e.q('RN B.TXT TROPLONGNOM.TXT') or [None])[0], '-6')
    e.egal('renommer vers A*B.TXT : −6 (caractère interdit)', (e.q('RN B.TXT A*B.TXT') or [None])[0], '-6')
    e.egal('renommer vers NOM.LONG (extension de 4) : −6', (e.q('RN B.TXT NOM.LONG') or [None])[0], '-6')
    e.egal('renommer depuis un nom invalide (TROPLONGNOM.TXT) : −6', (e.q('RN TROPLONGNOM.TXT X.TXT') or [None])[0], '-6')
    ch = e.banc.carte_finale()
    e.egal('les cinq erreurs n\'ont rien changé à la carte', SD8.mdir(ch), attendu)
    e.egal('renommer("b.txt", "d.txt") en minuscules : 0', (e.q('RN b.txt d.txt') or [None])[0], '0')
    e.egal('renommer("D.TXT", "D.TXT") : même nom : existe déjà (−4) ou 0 sans rien changer', (e.q('RN D.TXT D.TXT') or ['?'])[0] in ('-4', '0'), True)
    ch = e.banc.carte_finale()
    apres = SD8.mdir(ch)
    attendu2 = [('D.TXT' if x[0] == 'B.TXT' else x[0], x[1], x[2]) for x in attendu]
    e.egal('mdir : D.TXT (nom donné en minuscules, rangé en majuscules)', apres, attendu2)
    # un dossier de la racine
    e.egal('renommer un dossier de la racine (SOUS → AUTRE) : 0', (e.q('RN SOUS AUTRE') or [None])[0], '0')
    ch = e.banc.carte_finale()
    apres = SD8.mdir(ch)
    attendu3 = [('AUTRE' if x[0] == 'SOUS' else x[0], x[1], x[2]) for x in attendu2]
    e.egal('mdir : AUTRE est un dossier, à la place de SOUS', apres, attendu3)
    e.egal('mdir ::AUTRE : son contenu est intact (DEDANS.TXT)', SD8.mdir(ch, 'AUTRE'), [('DEDANS.TXT', False, 7)])
    e.egal('mtype AUTRE/DEDANS.TXT intact', SD8.mtype(ch, 'AUTRE/DEDANS.TXT'), b'dedans\n')
    e.egal('renommer « / » : −10 (impossible)', (e.q('RN / X.TXT') or [None])[0], '-10')
    t = e.q('RN ZZ.TXT /')
    e.note('renommer("ZZ.TXT", "/") : %r. « / » est un dossier qui existe : ZZ.TXT irait dedans sous son nom, donc nulle part ou −4 : le contrat ne tranche pas (pas jugé)' % (t,))
    ch = e.banc.carte_finale()
    e.egal('...la carte n\'a pas changé de contenu (mêmes noms, mêmes tailles)', sorted(SD8.mdir(ch)), sorted(attendu3))
    ap = e.fs_root()
    e.ok('FS_ROOT (0x7EA9, 2 mots) inchangé par tous ces appels', racine0 is not None and ap is not None and racine0 == ap, '%r puis %r' % (racine0, ap))
    e.carte_finale_ok('après les renommages')
    return e


def S81b_fichier_op(noyau):
    """S81 : fichier_op : 4 = décrire (70 000 octets : (1, 4464) ; dossier : attribut 0x10 ; « / » : dossier de taille 0), 1 = lire, 2 = créer, 3 = supprimer, et les codes d'erreur."""
    e = Essai8('S81b', noyau, extra=BASE_81)
    e.boot()
    ch0 = e.img                      # la carte d'avant (le fichier image n'est jamais modifié : les écritures restent dans l'émulateur)
    gros = SD8.donnees_motif(70000, 7)
    t = e.q('FO 4 BIG.BIN')
    e.egal('fichier_op(4, "BIG.BIN") : 0, taille haute 1, taille basse 4464 (70 000 = 65 536 + 4 464)', t and (t[0], int(t[1], 16), int(t[2], 16)), ('0', 1, 4464))
    e.ok('...attributs : pas un dossier (bit 0x10 à 0), t[2] = ' + (t[3] if t and len(t) > 3 else '?'), t is not None and int(t[3], 16) & 0x10 == 0, 'obtenu %r' % (t,))
    t = e.q('FO 4 A.TXT')
    e.egal('fichier_op(4, "A.TXT") : 0, taille (0, %d)' % len(A_TXT), t and (t[0], int(t[1], 16), int(t[2], 16)), ('0', 0, len(A_TXT)))
    t = e.q('FO 4 SOUS')
    e.ok('fichier_op(4, "SOUS") (dossier fait par mmd) : 0 et attribut 0x10', t is not None and t[0] == '0' and int(t[3], 16) & 0x10 == 0x10, 'obtenu %r' % (t,))
    e.egal('...taille 0', t and (int(t[1], 16), int(t[2], 16)), (0, 0))
    t = e.q('FO 4 /')
    e.ok('fichier_op(4, "/") : 0, un dossier (0x10) de taille 0', t is not None and t[0] == '0' and int(t[3], 16) & 0x10 == 0x10 and (int(t[1], 16), int(t[2], 16)) == (0, 0), 'obtenu %r' % (t,))
    t = e.q('FO 4 VIDE.TXT')
    e.egal('fichier_op(4, "VIDE.TXT") : taille 0', t and (t[0], int(t[1], 16), int(t[2], 16)), ('0', 0, 0))
    e.egal('fichier_op(4, absent) : −1', (e.q('FO 4 ABSENT.TXT') or [None])[0], '-1')
    e.egal('fichier_op(4, "TROPLONGNOM.TXT") : −6', (e.q('FO 4 TROPLONGNOM.TXT') or [None])[0], '-6')
    e.egal('fichier_op(4, "A*B") : −6', (e.q('FO 4 A*B') or [None])[0], '-6')
    # lire
    e.egal('fichier_op(1, absent) : −1', (e.q('FO 1 ABSENT.TXT') or [None])[0], '-1')
    e.egal('fichier_op(1, "SOUS") : −2 (c\'est un dossier)', (e.q('FO 1 SOUS') or [None])[0], '-2')
    e.egal('fichier_op(1, "TROPLONGNOM.TXT") : −6', (e.q('FO 1 TROPLONGNOM.TXT') or [None])[0], '-6')
    e.egal('fichier_op(1, "A.TXT") : 0', (e.q('FO 1 A.TXT') or [None])[0], '0')
    r = e.q('FR 100')
    e.egal('...le flux du moniteur rend le contenu de A.TXT (lire())', r and (int(r[0]), bytes.fromhex(r[1])) if r and r[1] != '-' else r, (len(A_TXT), A_TXT))
    e.egal('fichier_op(1, "BIG.BIN") : 0', (e.q('FO 1 BIG.BIN') or [None])[0], '0')
    r = e.q('FS', max_images=600)
    a, b = fletcher(gros)
    e.egal('...lu jusqu\'au bout : 70 000 octets, somme de contrôle comme en Python', r and (int(r[0]) * 65536 + int(r[1], 16), r[2], r[3]), (70000, '%04X' % a, '%04X' % b))
    # supprimer
    e.egal('fichier_op(3, absent) : −1', (e.q('FO 3 ABSENT.TXT') or [None])[0], '-1')
    e.egal('fichier_op(3, "SOUS") : −2 (un dossier : il faut rmdir)', (e.q('FO 3 SOUS') or [None])[0], '-2')
    e.egal('fichier_op(3, "TROPLONGNOM.TXT") : −6', (e.q('FO 3 TROPLONGNOM.TXT') or [None])[0], '-6')
    e.egal('fichier_op(3, "VIDE.TXT") : 0 (fichier vide)', (e.q('FO 3 VIDE.TXT') or [None])[0], '0')
    e.egal('fichier_op(3, "BIG.BIN") : 0 (70 000 octets, 18 clusters)', (e.q('FO 3 BIG.BIN') or [None])[0], '0')
    ch = e.banc.carte_finale()
    attendu = [x for x in SD8.mdir(ch0) if x[0] not in ('VIDE.TXT', 'BIG.BIN')]
    e.egal('mdir : VIDE.TXT et BIG.BIN ont disparu, le reste est intact', SD8.mdir(ch), attendu)
    libres, egales, fsi, sig = SD8.fat_info(ch)
    libres0 = SD8.fat_info(ch0)[0]
    e.egal('la FAT a libéré les 18 clusters de BIG.BIN', libres - libres0, 18)
    # créer
    e.egal('fichier_op(2, "SOUS") : −2', (e.q('FO 2 SOUS') or [None])[0], '-2')
    e.egal('fichier_op(2, "TROPLONGNOM.TXT") : −6', (e.q('FO 2 TROPLONGNOM.TXT') or [None])[0], '-6')
    e.egal('fichier_op(2, "NEUF.TXT") : 0 (flux d\'écriture ouvert)', (e.q('FO 2 NEUF.TXT') or [None])[0], '0')
    e.egal('...écrire « bonjour\\n » par le flux', (e.q('FW 626F6E6A6F75720A') or [None, None])[0:2], ['8', '1'])
    e.egal('...fermer()', (e.q('FX') or [None])[0], '1')
    e.egal('fichier_op(2, "C.TXT") sur un fichier qui existe : 0 (il est remplacé)', (e.q('FO 2 C.TXT') or [None])[0], '0')
    e.q('FW 4E4F5556454155')
    e.q('FX')
    ch = e.banc.carte_finale()
    e.egal('mtype NEUF.TXT = « bonjour\\n »', SD8.mtype(ch, 'NEUF.TXT'), b'bonjour\n')
    e.egal('mtype C.TXT = « NOUVEAU » (remplacé)', SD8.mtype(ch, 'C.TXT'), b'NOUVEAU')
    noms = [x[0] for x in SD8.mdir(ch)]
    e.egal('C.TXT n\'est qu\'une fois dans le répertoire', noms.count('C.TXT'), 1)
    e.carte_finale_ok('après fichier_op')
    e.pile('après S81b')
    return e


def S81c_lister(noyau):
    """S81 : lister(chemin, n, nom, t) = la liste de mdir : ordre du répertoire, dossiers compris, sans « . » ni « .. », taille exacte sur 32 bits, cachés, lecture seule, noms longs par leur nom 8.3, effacés absents."""
    extra = [('f', 'ALPHA.TXT', b'a'), ('f', 'TMP1.TXT', b'x'), ('f', 'TMP2.TXT', b'y'), ('del', 'TMP1.TXT')] + BASE_81 + \
            [('f', 'CACHE.TXT', b'secret'), ('h', 'CACHE.TXT'), ('f', 'RO.TXT', b'ro'), ('r', 'RO.TXT'), ('f', 'Long name file.txt', b'nom long\n'), ('d', 'DOS2'),
             ('f', 'GROS65.BIN', b'g' * 65535), ('f', 'GROS66.BIN', b'g' * 65536), ('f', 'FIN.TXT', b'f')]
    e = Essai8('S81c', noyau, extra=extra)
    e.boot()
    att = SD8.mdir(e.img)
    e.ok('(oracle mdir : %d entrées, dossiers, caché, lecture seule, nom long, effacé)' % len(att), len(att) >= 15, 'liste %r' % att)

    def lister(chemin):
        m = e.qm('LS %s' % chemin, max_images=900)
        if m is None:
            return None, None
        res = [(x[3], (int(x[4], 16) << 16) | int(x[5], 16), int(x[6], 16)) for x in m if x[1] == 'LS']
        fin = [x for x in m if x[1] == 'LSFIN']
        return res, (int(fin[0][2]), int(fin[0][3])) if fin else None
    res, fin = lister('-')
    if res is not None:
        got = [(n, bool(a & 0x10), 0 if a & 0x10 else tail) for n, tail, a in res]
    else:
        got = None
    e.egal('lister("") : mêmes entrées, même ordre, mêmes tailles que mdir (dossiers compris, taille 0 pour un dossier)', got, att)
    e.egal('...la liste s\'arrête : 0 après la dernière entrée (fin_lister n = %d, rendu 0)' % len(att), fin, (len(att), 0))
    e.ok('...les noms sont en majuscules et sans « . » ni « .. »', res is not None and all(n == n.upper() and n not in ('.', '..') for n, _, _ in res), 'noms %r' % [n for n, _, _ in (res or [])][:20])
    if res is not None:
        big = [(n, t) for n, t, a in res if n.startswith('GROS')]
        e.egal('...tailles exactes sur 32 bits (65 535 et 65 536 : dossier() plafonnerait)', big, [('GROS65.BIN', 65535), ('GROS66.BIN', 65536)])
        e.ok('...LONGNA~1.TXT (nom long vu par son nom 8.3, sans morceaux de nom long)', 'LONGNA~1.TXT' in [n for n, _, _ in res] and len(res) == len(att), 'noms %r' % [n for n, _, _ in res])
        e.ok('...CACHE.TXT (caché) et RO.TXT (lecture seule) sont listés', 'CACHE.TXT' in [n for n, _, _ in res] and 'RO.TXT' in [n for n, _, _ in res], 'noms %r' % [n for n, _, _ in res])
        e.ok('...TMP1.TXT (effacé) est absent, TMP2.TXT présent', 'TMP1.TXT' not in [n for n, _, _ in res] and 'TMP2.TXT' in [n for n, _, _ in res], 'noms %r' % [n for n, _, _ in res])
        e.ok('...les dossiers portent l\'attribut 0x10, les fichiers non', all((a & 0x10 != 0) == est for (n, a2, a), (nn, est, tt) in zip(res, att)), 'attributs %r' % [(n, hex(a)) for n, t, a in res])
    res2, fin2 = lister('/')
    e.egal('lister("/") : la même liste que lister("")', res2, res)
    # accès à la manière de dossier() : chaque appel reprend où le précédent s'est arrêté
    for n in (0, 1, 2, 3, 0, 5, 6, len(att) - 1, len(att), 0):
        t = e.q('LN - %d' % n)
        if n < len(att):
            attendu = ('1', att[n][0])
            got = (t[0], t[1]) if t else None
        else:
            attendu = ('0',)
            got = (t[0],) if t else None
        e.egal('lister("", %d) : %s' % (n, 'l\'entrée %d (%s)' % (n, att[n][0]) if n < len(att) else 'après la dernière : 0'), got, attendu)
    t = e.q('LN - 4')
    e.egal('lister("", 4) après un 0 : repart au bon rang (n = 4 : %s)' % att[4][0], t and t[1], att[4][0])
    # erreurs
    r, f = lister('ABSENT')
    e.egal('lister("ABSENT", 0) : −1 (dossier introuvable)', f and f[1], -1)
    r, f = lister('A.TXT')
    e.egal('lister("A.TXT", 0) : −3 (ce n\'est pas un dossier)', f and f[1], -3)
    # un sous-dossier (chemins : lot 4 d'après §2.2 ; noté seulement)
    r, f = lister('SOUS')
    if r == [('DEDANS.TXT', 7, r[0][2] if r else 0)] and f == (1, 0):
        e.ok('lister("SOUS") : DEDANS.TXT seul, sans « . » ni « .. »', True)
    else:
        e.note('lister("SOUS") (un sous-dossier de la racine) : %r %r. §2.2 : « au lot 1, il n\'y a que la racine » : pas jugé' % (r, f))
    r, f = lister('DOS2')
    if f == (0, 0):
        e.ok('lister("DOS2") (dossier vide) : rien (ni « . » ni « .. »)', True)
    else:
        e.note('lister("DOS2") (dossier vide) : %r %r (chemins : lot 4, pas jugé)' % (r, f))
    return e


def S81c2_lister_300(noyau):
    """S81 : lister sur un répertoire racine de plus d'un cluster (300 fichiers, 8 secteurs par cluster : 128 entrées par cluster)."""
    lot = [('F%03d.TXT' % k, bytes([65 + k % 26]) * (k + 1)) for k in range(300)]
    e = Essai8('S81c2', noyau, extra=[('lot', lot)])
    e.boot()
    att = SD8.mdir(e.img)
    m = e.qm('LS -', max_images=2400)
    got = [(x[3], bool(int(x[6], 16) & 0x10), int(x[5], 16) | (int(x[4], 16) << 16)) for x in m if x[1] == 'LS'] if m else None
    e.ok('(oracle mdir : %d entrées sur plusieurs clusters)' % len(att), len(att) >= 300, 'liste de %d' % len(att))
    e.egal('lister : les %d entrées, dans l\'ordre du répertoire, tailles exactes' % len(att), got, att)
    e.pile('après S81c2')
    return e


def S81d_place_carte(noyau):
    """S81 : place_carte = la place libre de mdir/minfo, au Ko près ; plusieurs appels (rend 1) quand la FAT a plus de 256 secteurs."""
    e = Essai8('S81d', noyau, extra=BASE_81)
    e.boot()

    def pc():
        t = e.q('PC', max_images=1200)
        if not t:
            return None
        n, r = int(t[0]), int(t[1])
        libre = (int(t[2], 16) << 16) | int(t[3], 16)
        total = (int(t[4], 16) << 16) | int(t[5], 16)
        return dict(appels=n, r=r, libre=libre, total=total, spc=int(t[6]))
    g = SD8.geometrie(e.img)
    libre0 = SD8.libre_mdir(e.img)
    c0 = e.banc.cpu.cycles
    x = pc()
    e.note('mesure : place_carte sur une FAT de %d secteurs : %.2f s d\'émulation' % (g['fatlen'], (e.banc.cpu.cycles - c0) / SEC))
    e.egal('place_carte : rend 0 avec le résultat (1 appel : la FAT de 40 Mo n\'a que %d secteurs, moins de 256)' % g['fatlen'], x and (x['appels'], x['r']), (1, 0))
    e.egal('Ko libres = ceux de mdir (%d octets libres = %d Ko)' % (libre0, libre0 // 1024), x and x['libre'], libre0 // 1024)
    e.egal('...et ceux comptés dans la FAT en Python', x and x['libre'], SD8.fat_info(e.img)[0] * g['spc'] // 2)
    e.egal('Ko en tout = la zone de données (%d clusters × %d Ko)' % (g['clusters'], g['spc'] // 2), x and x['total'], g['ko_total'])
    e.egal('t[4] : secteurs par cluster = %d' % g['spc'], x and x['spc'], g['spc'])
    y = pc()
    e.egal('un second calcul de suite : le même résultat', y and (y['libre'], y['total']), x and (x['libre'], x['total']))
    e.egal('fichier_op(3, "BIG.BIN") libère 18 clusters', (e.q('FO 3 BIG.BIN') or [None])[0], '0')
    ch = e.banc.carte_finale()
    libre1 = SD8.libre_mdir(ch)
    z = pc()
    e.egal('après suppression de BIG.BIN : libre = mdir (%d Ko), 72 Ko de plus qu\'avant' % (libre1 // 1024), z and (z['libre'], z['libre'] - (x['libre'] if x else 0)), (libre1 // 1024, 72))
    e.carte_finale_ok('après place_carte et suppression')
    return e


def S81d2_place_carte_fat_longue(noyau):
    """S81 : place_carte : une FAT de plus de 256 secteurs (clusters de 512 octets) : plusieurs appels, rend 1 tant que ce n'est pas fini."""
    e = Essai8('S81d2', noyau, extra=[('f', 'A.TXT', A_TXT), ('f', 'BIG.BIN', SD8.donnees_motif(70000, 7))], spc=1)
    e.boot()
    g = SD8.geometrie(e.img)
    libre = SD8.libre_mdir(e.img)
    attendu_appels = (g['fatlen'] + 255) // 256
    c0 = e.banc.cpu.cycles
    t = e.q('PC', max_images=2400)
    e.note('mesure : place_carte sur une FAT de %d secteurs : %.2f s d\'émulation en tout (%s appels)' % (g['fatlen'], (e.banc.cpu.cycles - c0) / SEC, t and t[0]))
    n, r = (int(t[0]), int(t[1])) if t else (None, None)
    e.egal('FAT de %d secteurs : %d appels de 256 secteurs au plus, le dernier rend 0' % (g['fatlen'], attendu_appels), (n, r), (attendu_appels, 0))
    if t:
        lib = (int(t[2], 16) << 16) | int(t[3], 16)
        tot = (int(t[4], 16) << 16) | int(t[5], 16)
        e.egal('Ko libres = mdir (%d)' % (libre // 1024), lib, libre // 1024)
        e.egal('Ko en tout = %d' % g['ko_total'], tot, g['ko_total'])
        e.egal('secteurs par cluster = 1', int(t[6]), 1)
    else:
        e.egal('Ko libres', None, libre // 1024)
    return e


def S81e_flux_ouvert(noyau):
    """S81 : écrire avec un flux d'écriture ouvert (X_WON = 1) : renommer, fichier_op 2 et 3 rendent −9 ; rien n'est changé ; après fermer(), tout remarche."""
    e = Essai8('S81e', noyau, extra=BASE_81)
    e.boot()
    ch0 = e.img                      # la carte d'avant (le fichier image n'est jamais modifié : les écritures restent dans l'émulateur)
    for titre, ouvrir in (('flux ouvert par fichier_op(2)', 'FO 2 W1.TXT'), ('flux ouvert par creer() (la libc)', 'CR W2.TXT')):
        t = e.q(ouvrir)
        e.ok('%s : 0 ou 1 (ouvert)' % titre, t is not None and t[0] in ('0', '1'), 'obtenu %r (%s)' % (t, e.raison))
        e.egal('%s : renommer("A.TXT", "B.TXT") rend −9' % titre, (e.q('RN A.TXT B.TXT') or [None])[0], '-9')
        e.egal('%s : fichier_op(3, "A.TXT") rend −9' % titre, (e.q('FO 3 A.TXT') or [None])[0], '-9')
        e.egal('%s : fichier_op(2, "Z.TXT") rend −9' % titre, (e.q('FO 2 Z.TXT') or [None])[0], '-9')
        e.q('FW 4F4B')
        e.egal('%s : fermer() rend 1' % titre, (e.q('FX') or [None])[0], '1')
    ch = e.banc.carte_finale()
    noms0 = [x[0] for x in SD8.mdir(ch0)]
    e.egal('les −9 n\'ont rien changé : seuls W1.TXT et W2.TXT sont nouveaux, tout le reste identique', [x for x in SD8.mdir(ch) if x[0] not in ('W1.TXT', 'W2.TXT')], SD8.mdir(ch0))
    e.egal('...W1.TXT et W2.TXT contiennent « OK »', (SD8.mtype(ch, 'W1.TXT'), SD8.mtype(ch, 'W2.TXT')), (b'OK', b'OK'))
    e.egal('...pas de Z.TXT', 'Z.TXT' in [x[0] for x in SD8.mdir(ch)], False)
    e.egal('flux fermé : renommer("A.TXT", "B.TXT") rend 0', (e.q('RN A.TXT B.TXT') or [None])[0], '0')
    e.egal('...et fichier_op(3, "B.TXT") rend 0', (e.q('FO 3 B.TXT') or [None])[0], '0')
    # un flux de LECTURE ouvert ne bloque pas les écritures du noyau
    e.egal('fichier_op(1, "C.TXT") : 0', (e.q('FO 1 C.TXT') or [None])[0], '0')
    e.egal('...flux de lecture ouvert : renommer("C.TXT", "D.TXT") rend 0 (seul X_WON compte)', (e.q('RN C.TXT D.TXT') or [None])[0], '0')
    ch = e.banc.carte_finale()
    e.ok('...mdir : D.TXT existe, C.TXT, A.TXT, B.TXT non', [x[0] for x in SD8.mdir(ch) if x[0] in ('A.TXT', 'B.TXT', 'C.TXT', 'D.TXT')] == ['D.TXT'], 'liste %r' % [x[0] for x in SD8.mdir(ch)])
    e.carte_finale_ok('après les −9')
    return e


def S81f_moniteur_et_noyau(noyau):
    """S81 : le moniteur crée des fichiers juste après des renommages du noyau, et le noyau renomme juste après les créations du moniteur : mdir = le modèle, fsck propre, FSInfo juste."""
    e = Essai8('S81f', noyau, extra=BASE_81)
    e.boot()
    ch0 = e.img                      # la carte d'avant (le fichier image n'est jamais modifié : les écritures restent dans l'émulateur)
    modele = [x[0] for x in SD8.mdir(ch0)]
    contenus = {}
    ok_gen = True
    for i in range(6):
        m, k, n, pn = 'M%d.TXT' % i, 'K%d.TXT' % i, 'N%d.TXT' % i, 'P%d.TXT' % i
        a = e.q('CR %s' % m)                            # créé par le moniteur (libc : creer)
        e.q('FW %s' % ('%d' % i).encode().hex() + '4D')
        e.q('FX')
        r1 = e.q('RN %s %s' % (m, k))                   # renommé par le noyau, juste après
        b = e.q('FO 2 %s' % n)                          # créé par le noyau
        e.q('FW %s' % ('%d' % i).encode().hex() + '4E')
        e.q('FX')
        r2 = e.q('RN %s %s' % (n, pn))
        ok_gen = ok_gen and a is not None and r1 is not None and r1[0] == '0' and b is not None and r2 is not None and r2[0] == '0'
        modele += [k, pn]
        contenus[k] = ('%d' % i).encode() + b'M'
        contenus[pn] = ('%d' % i).encode() + b'N'
    e.ok('6 tours (moniteur crée, noyau renomme, noyau crée, noyau renomme) : tous les appels réussissent', ok_gen, 'dernier : %r' % e.raison)
    ch = e.banc.carte_finale()
    liste = SD8.mdir(ch)
    e.egal('mdir : exactement les noms du modèle, dans l\'ordre de création', [x[0] for x in liste], modele)
    e.egal('mtype : chaque fichier a son contenu', {k: SD8.mtype(ch, k) for k in contenus}, contenus)
    e.egal('...les fichiers de départ sont intacts', [x for x in liste if x[0] in [y[0] for y in SD8.mdir(ch0)]], SD8.mdir(ch0))
    # suppressions des deux côtés, puis nouvelle création
    e.egal('supprimer() de la libc (moniteur) sur K1.TXT : 1', (e.q('SU K1.TXT') or [None, None])[0], '1')
    e.egal('fichier_op(3) (noyau) sur P0.TXT : 0', (e.q('FO 3 P0.TXT') or [None])[0], '0')
    e.q('CR APRES.TXT')
    e.q('FW 4150')
    e.q('FX')
    e.egal('renommer (noyau) APRES.TXT → ZAPRES.TXT : 0', (e.q('RN APRES.TXT ZAPRES.TXT') or [None])[0], '0')
    ch = e.banc.carte_finale()
    noms = sorted(x[0] for x in SD8.mdir(ch))
    attendu = sorted(set(modele) - {'K1.TXT', 'P0.TXT'} | {'ZAPRES.TXT'})
    e.egal('mdir (en ensemble : les places libérées sont réutilisées) : le modèle moins K1 et P0, plus ZAPRES.TXT', noms, attendu)
    e.egal('mtype ZAPRES.TXT = « AP »', SD8.mtype(ch, 'ZAPRES.TXT'), b'AP')
    e.carte_finale_ok('après les alternances moniteur / noyau')
    e.pile('après S81f')
    return e


def S81g_adresses_moniteur(noyau):
    """S81 : les adresses de os/moniteur.h = les .equ de monitor_uart.asm et de monitor_ext.asm d'IM-1 (§6.4). Seul le fichier de constantes est lu, pour la comparaison."""
    e = Essai8('S81g', noyau, progs=[])
    asm = {}
    for chem in (os.path.join(IM1, 'monitor_uart.asm'), os.path.join(IM1, 'outils', 'monitor_ext.asm')):
        asm.update(SD8.equ(chem))
    noms = ['FS_OK', 'FS_ROOT', 'FS_FSI', 'FS_DIRTY', 'FS_HINT', 'FC_LBA', 'X_RON', 'X_WON']
    e.ok('(oracle : monitor_uart.asm et monitor_ext.asm donnent les huit adresses du §6.4)', all(n in asm for n in noms), 'manquent %r' % [n for n in noms if n not in asm])
    h = os.path.join(IRCH, 'os', 'moniteur.h')
    if not os.path.exists(h):
        e.ok('os/moniteur.h existe', False, 'absent (lot 1B)')
        return e
    import re
    txt = open(h, encoding='latin-1').read()
    trouve = {}
    for l in txt.split('\n'):
        mm = re.search(r'\b([A-Z][A-Z0-9_]+)\b[^\n]*?(0[xX][0-9A-Fa-f]+|\b\d+\b)', re.sub(r'/\*.*?\*/|//.*', '', l))
        if mm and mm.group(1) in noms:
            trouve[mm.group(1)] = int(mm.group(2), 0)
    for n in noms:
        e.egal('os/moniteur.h : %s = 0x%04X (monitor_uart.asm / monitor_ext.asm)' % (n, asm.get(n, -1)), trouve.get(n), asm.get(n))
    return e


def S81h_carte_pleine(noyau):
    """S81 : carte pleine : place_carte rend 0 Ko libres ; renommer en place marche encore ; créer : −7 si le moniteur n'a plus de cluster (noté) ; supprimer libère."""
    taille = 0
    for essai in range(3):                       # 1. mesurer la place libre de la carte avec ses fichiers ; 2. la remplir exactement
        extra = [('f', 'RENOM.TXT', b'r')] + ([('f', 'REMPLI.BIN', bytes(taille))] if taille else [])
        e = Essai8('S81h', noyau, extra=extra, spc=1, size_mb=4)
        libre = SD8.libre_mdir(e.img)
        if libre == 0:
            break
        taille += libre
        e.jeter()    # on la refait remplie
    e.boot()
    ch = e.banc.carte_finale()
    e.egal('(carte remplie à ras : mdir dit 0 octet libre)', SD8.libre_mdir(ch), 0)
    t = e.q('PC', max_images=1200)
    e.egal('place_carte : 0 Ko libres', t and ((int(t[2], 16) << 16) | int(t[3], 16)), 0)
    e.egal('renommer("RENOM.TXT", "NOUVEAU.TXT") sur une carte pleine : 0 (rien à allouer)', (e.q('RN RENOM.TXT NOUVEAU.TXT') or [None])[0], '0')
    t = e.q('FO 2 NEUF.TXT')
    if t and t[0] == '-7':
        e.ok('fichier_op(2) sur une carte pleine : −7 (carte pleine)', True)
    else:
        e.note('fichier_op(2, "NEUF.TXT") sur une carte pleine : %r (−7 attendu si le moniteur alloue un cluster à la création ; sinon l\'erreur vient de l\'écriture : le contrat ne tranche pas)' % (t,))
        e.q('FW 41424344')
        e.q('FX')
    c0 = e.banc.cpu.cycles
    e.egal('fichier_op(3, "REMPLI.BIN") : 0 (supprimer libère de la place)', (e.q('FO 3 REMPLI.BIN', max_images=6000) or [None])[0], '0')
    e.note('mesure : fichier_op(3) d\'un fichier de %d clusters de 512 octets : %.1f s d\'émulation (carte SD émulée avec ses délais)' % (taille // 512, (e.banc.cpu.cycles - c0) / SEC))
    ch = e.banc.carte_finale()
    t = e.q('PC', max_images=3000)
    e.egal('place_carte : de nouveau la place de mdir (%d Ko)' % (SD8.libre_mdir(ch) // 1024), t and ((int(t[2], 16) << 16) | int(t[3], 16)), SD8.libre_mdir(ch) // 1024)
    e.carte_finale_ok('après la carte pleine')
    return e


SCENARIOS = [S80a_lancer_attache, S80b_arguments, S80c_compte_2000, S80d_lit_entree, S80e_non_attache, S80f_printf, S80g_parent_quitte, S80h_terminer, S80i_info_place,
             S80j_memoire, S80k_temps_version, S80l_places_pleines, S80m_detacher, S80n_tampons, S80o_codes, S80p_deux_enfants,
             S81a_renommer, S81b_fichier_op, S81c_lister, S81c2_lister_300, S81d_place_carte, S81d2_place_carte_fat_longue, S81e_flux_ouvert, S81f_moniteur_et_noyau,
             S81g_adresses_moniteur, S81h_carte_pleine]
NOMS = [f.__name__ for f in SCENARIOS]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join('%s : %s' % (f.__name__, (f.__doc__ or '').strip().split('\n')[0]) for f in SCENARIOS))
        return 0
    if not a.noyau or not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX')
        return 2
    if not BA.CA.principal_verifie():
        return 2
    os.makedirs(SORTIE, exist_ok=True)
    try:
        P8.tout_compiler()
    except P8.ErreurCompilation as ex:
        print('COMPILATION DES PROGRAMMES D\'ESSAI IMPOSSIBLE : %s' % ex)
        return 2
    if not P8.FLUX['ok']:
        print('NOTE : API8 compilé SANS la libc (lib/libc.c ne compile pas pour le moment) : les cas de flux (FR FW FX FS CR OU SU) échoueront. Raison : %s' % P8.FLUX['raison'][:300])
    choix = [f for f in SCENARIOS if not a.noms or any(f.__name__.startswith(x) for x in a.noms)]
    tot_ok, tot, notes, echecs = 0, 0, [], []
    par_banc = {}
    for f in choix:
        print('== %s : %s' % (f.__name__, (f.__doc__ or '').strip().split('\n')[0]))
        e = None
        try:
            e = f(os.path.abspath(a.noyau))
        except Bloque as ex:
            echecs.append((f.__name__, 'scénario bloqué : %s' % ex))
            tot += 1
            continue
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            echecs.append((f.__name__, 'exception : %s' % ex))
            tot += 1
            continue
        finally:
            pass
        e.fin()
        tot += len(e.res)
        k = sum(1 for r in e.res if r[0])
        tot_ok += k
        b = par_banc.setdefault(f.__name__[:3], [0, 0])
        b[0] += k
        b[1] += len(e.res)
        notes += ['[%s] %s' % (f.__name__, t) for t in e.notes]
        echecs += [(f.__name__, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
    with open(os.path.join(SORTIE, 'notes8.txt'), 'w') as fh:
        fh.write('\n'.join(notes) + '\n')
    with open(os.path.join(SORTIE, 'echecs8.txt'), 'w') as fh:
        fh.write('\n'.join('[%s] %s' % x for x in echecs) + '\n')
    print('\n== bilan : %d / %d cas OK ; %d échecs ; %d notes (sortie/notes8.txt, sortie/echecs8.txt)' % (tot_ok, tot, len(echecs), len(notes)))
    for banc, (k, n) in sorted(par_banc.items()):
        print('   %s : %d / %d' % (banc, k, n))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs else 1


if __name__ == '__main__':
    sys.exit(main())
