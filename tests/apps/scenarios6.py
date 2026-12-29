#!/usr/bin/env python3
"""scenarios6.py : les scénarios du banc des applications (rapport 06), écrits d'après le CONTRAT seul (06 + 05), sans lire os/, apps/ ni lib/irx*.

    python3 scenarios6.py --noyau IRCHYS.IMX [--apps DIR] [--faux-terminal] [--monitor monitor.hex] [--liste] [S60 S61 ...]

Pilotes : API6 et API7 (progs6.py) exécutent les fonctions 26 à 33 sur ordre reçu par l'UART ; deux, sur deux bureaux, car une fenêtre d'un bureau
caché ne reçoit peut-être plus d'événements. Les applications (TERMINAL.IRX, HORLOGE.IRX, VAGUE.IRX, BUREAUX.IRX) viennent de --apps (par défaut build/os) ;
absentes, leurs scénarios sont SAUTÉS (note), jamais comptés en échec. --faux-terminal : le Terminal est mon faux (fauxterm.py), pour essayer le banc.
Un point que le contrat ne tranche pas est une NOTE (observé, pas jugé) ; une vraie anomalie est un ECHEC."""
import argparse
import math
import os
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
OS = os.path.join(ICI, '..', 'os')
sys.path.insert(0, ICI)
sys.path.insert(0, OS)
import numpy as np      # noqa: E402
import banc as BA       # noqa: E402
import ecran as E       # noqa: E402
import modele as M      # noqa: E402
import scenarios as S5  # noqa: E402
import progs as P5      # noqa: E402
import progs6 as P6     # noqa: E402
import modeles6 as MO   # noqa: E402
import banc6 as B6      # noqa: E402
import sdcard as SD     # noqa: E402
import fauxterm         # noqa: E402

IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
SORTIE = os.path.join(ICI, 'sortie')
CFG = dict(apps=os.path.join(IRCH, 'build', 'os'), faux_term=False, faux_lune=False, monitor=None)
HID_ENTREE, HID_RETOUR, HID_HAUT, HID_BAS, HID_GAUCHE = 0x28, 0x2A, 0x52, 0x51, 0x50
HID_ECHAP5 = 0x29
SEC = 25_200_000                       # cycles par seconde du processeur (60 images de 420 000)
DEMARRE_TXT = ['Bureaux=BUREAUX.IRX', 'Horloge=HORLOGE.IRX', 'Terminal=TERMINAL.IRX', 'Vague=VAGUE.IRX']


EXTRA_DIRS = []          # d'autres dossiers de programmes d'essai (tests/3d/gen)


def chemin_app(nom):
    """Le fichier à mettre sur la carte pour NOM.IRX : mes pilotes (gen/), mes programmes du banc 05, le faux Terminal, ou les vraies applications."""
    if nom == 'LUNE.IRX' and CFG.get('faux_lune'):
        return os.path.join(EXTRA_DIRS[0], 'FAUXLUNE.IRX') if EXTRA_DIRS else None
    for d in [P6.GEN, P5.GEN] + EXTRA_DIRS:
        p = os.path.join(d, nom)
        if os.path.exists(p) and not (nom == 'TERMINAL.IRX' and not CFG['faux_term']):
            return p
    if nom == 'TERMINAL.IRX' and CFG['faux_term']:
        return os.path.join(P6.GEN, 'FAUXTERM.IRX')
    p = os.path.join(CFG['apps'], nom)
    return p if os.path.exists(p) else None


class Saute(Exception):
    pass


class Essai6(S5.Essai):
    def __init__(self, nom, noyau, demarre, apps, extra=None, supprimes=(), sans_invite=False, etape=None):
        self.nom = nom
        self.res, self.notes = [], []
        fich, manque = {}, []
        for a in apps:
            p = chemin_app(a)
            if p is None:
                manque.append(a)
            else:
                fich[a] = p
        if manque:
            self.notes.append('SAUTÉ : application(s) absente(s) de %s : %s' % (CFG['apps'], ', '.join(manque)))
            print('   SAUTÉ : %s absente(s)' % ', '.join(manque))
            raise Saute(self)
        if fich.get('TERMINAL.IRX') == os.path.join(CFG['apps'], 'TERMINAL.IRX'):      # sa 2e banque de code (rapport 16)
            p = os.path.join(CFG['apps'], 'TERMINAL.BK2')
            if os.path.exists(p):
                fich['TERMINAL.BK2'] = p
        self.banc = B6.Banc6(noyau, fich, demarre, nom=nom, extra=extra, supprimes=supprimes, sans_invite=sans_invite, monitor=CFG['monitor'], etape=etape)
        self.bur = M.Bureau()
        self.vu = 0
        self.p = None
        self.t0 = time.time()
        self.fnum = {}

    def fin(self):
        for suffixe in ('', '.fin'):
            try:
                os.remove(self.banc.img + suffixe)
            except OSError:
                pass
        ok = sum(1 for r in self.res if r[0])
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, ok, len(self.res), time.time() - self.t0))
        return ok == len(self.res)

    # ---- démarrage : le noyau, puis les OUVERT des pilotes, puis un moment pour les applications ----
    def boot(self, pilotes=0, attente_apps=150):
        b = self.banc
        b.souris(0, 0, 0)
        b.images(1)
        try:
            n = b.demarrer(max_images=900)
        except TimeoutError as ex:
            self.ok('le noyau démarre (image F16)', False, str(ex)[:300])
            raise
        k = 0
        while sum(1 for x in b.messages() if x[1] == 'OUVERT') < pilotes and k < 400:
            b.images(2)
            k += 2
        got = sum(1 for x in b.messages() if x[1] == 'OUVERT')
        self.ok('le noyau démarre et %d pilote(s) ouvrent leur fenêtre' % pilotes, got >= pilotes, 'seulement %d ; UART %r' % (got, b.uart()[-300:]))
        b.images(attente_apps)
        self.p = self.pointeur_mesure()
        return got >= pilotes

    def pilote_f(self, pref):
        r = [x for x in self.banc.messages() if x[0] == pref and x[1] == 'OUVERT']
        return int(r[0][2]) if r else None

    def api(self, pref, ligne, max_images=300):
        m = self.banc.api(pref, ligne, max_images)
        if m is None:
            self.ok('%s répond à « %s »' % (pref, ligne), False, 'pas de @%s OK en %d images ; UART : %r' % (pref, max_images, self.banc.uart()[-300:]))
        return m

    def parker(self):
        """Le pointeur dans le coin bas droit (hors de toutes les fenêtres d'essai)."""
        if self.p:
            self.vers(1270, 712)

    def zone(self, x, y, l, h):
        return BA.vers565(self.banc.ecran())[y:y + h, x:x + l]


# ======================================================================================================
#  dossier() : cartes avec 0, 1, 300 fichiers, noms effacés, fichier plus grand que 65 535, répertoire sur plusieurs clusters (§9)
# ======================================================================================================
def _dossier(nom, noyau, extra, supprimes=(), titre=''):
    e = Essai6(nom, noyau, ['Api=API6.IRX'], ['API6.IRX'], extra=extra, supprimes=supprimes)
    if not e.boot(1, 20):
        return e
    m = e.api('API6', 'F', max_images=1500)
    if m is None:
        return e
    att = e.banc.attendu_dossier
    f0 = [x for x in m if x[1] == 'F0']
    liste = [(x[3], int(x[4], 16)) for x in m if x[1] == 'F']
    fin = [x for x in m if x[1] == 'FFIN']
    e.ok('%s : dossier(0, ...) rend 1 (n part de 0, §1 bis)' % titre, bool(f0) and f0[0][2] == '1', str(f0))
    e.ok('%s : %d fichiers listés (attendu %d : IRCHYS.IMX, DEMARRE.TXT, API6.IRX + les autres, d\'après fat_img)' % (titre, len(liste), len(att)), len(liste) == len(att),
         'obtenu %d : %s' % (len(liste), liste[:5]))
    e.ok('%s : noms et tailles dans l\'ordre du répertoire (tailles plafonnées à 65 535)' % titre, liste == att,
         'premier écart : %s' % (next(((i, a, b) for i, (a, b) in enumerate(zip(liste, att)) if a != b), (len(liste), len(att))),))
    if liste != att and sorted(liste) == sorted(att):
        e.note('%s : mêmes fichiers mais ordre différent de celui du répertoire (§1 bis : « Ordre : celui du répertoire »)' % titre)
    e.ok('%s : noms en majuscules, NOM.EXT ou NOM sans point (jamais « NOM. »)' % titre, all(n == n.upper() and not n.endswith('.') for n, _ in liste), str([n for n, _ in liste if n != n.upper() or n.endswith('.')]))
    e.ok('%s : la liste s\'arrête (dossier rend 0 après le dernier)' % titre, bool(fin) and int(fin[0][3]) == len(liste), str(fin))
    noms = [n for n, _ in liste]
    e.ok('%s : pas de doublon' % titre, len(set(noms)) == len(noms))
    return e


def S60a_dossier_base(noyau):
    """dossier() : carte de base (IRCHYS.IMX, DEMARRE.TXT, API6.IRX) : « 0 fichier » du banc."""
    return _dossier('S60a', noyau, [], titre='carte de base')


def S60b_dossier_un(noyau):
    """dossier() : un fichier de plus."""
    return _dossier('S60b', noyau, [('SEUL.TXT', b'abc')], titre='1 fichier')


def S60c_dossier_300(noyau):
    """dossier() : 300 fichiers : le répertoire racine tient sur plusieurs clusters."""
    return _dossier('S60c', noyau, [('F%03d.TXT' % k, bytes([65 + k % 26]) * (k + 1)) for k in range(300)], titre='300 fichiers')


def S60e_dossier_speciales(noyau):
    """dossier() §1 bis : fichiers cachés, en lecture seule, vides, sans extension COMPTÉS ; nom de volume, morceau de nom long, sous-dossier NON comptés."""
    return _dossier('S60e', noyau, [('AVANT.TXT', b'x'), SD.speciales], titre='entrées spéciales')


def S60d_dossier_effaces(noyau):
    """dossier() : des noms effacés (0xE5) n'apparaissent pas ; un fichier plus grand que 65 535 est plafonné."""
    ex = [('A.TXT', b'1'), ('B.TXT', b'22'), ('GROS.BIN', b'z' * 70000), ('C.TXT', b'333'), ('D.TXT', b'4444'), ('E.TXT', b'5' * 5), ('PILE.BIN', b'p' * 65535), ('SANS', b'')]
    e = _dossier('S60d', noyau, ex, supprimes=['B.TXT', 'D.TXT'], titre='noms effacés')
    return e


# ======================================================================================================
#  heure() / regler_heure()
# ======================================================================================================
def lire_heure(e, pref='API6'):
    m = e.api(pref, 'T')
    if not m:
        return None
    x = [y for y in m if y[1] == 'T']
    return tuple(int(v) for v in x[0][2:5]) if x else None


def sec(t):
    return t[0] * 3600 + t[1] * 60 + t[2]


def S61_heure(noyau):
    """heure() : 00:00:00 au départ ; regler_heure() ; la seconde avance de 1 par seconde ; passage de minuit."""
    e = Essai6('S61', noyau, ['Api=API6.IRX'], ['API6.IRX'])
    if not e.boot(1, 10):
        return e
    cyc0 = e.banc.cpu.cycles
    t = lire_heure(e)
    ecoule = (e.banc.cpu.cycles - cyc0) / SEC
    e.ok('§1 : 00:00:00 au départ (obtenu %s, quelques secondes après le départ)' % (t,), t is not None and t[0] == 0 and t[1] == 0 and t[2] <= 12, str(t))
    e.api('API6', 'H 12 34 56')
    t1 = lire_heure(e)
    e.ok('regler_heure(12, 34, 56) puis heure() : 12:34:56 (à 1 s près)', t1 is not None and 0 <= sec(t1) - sec((12, 34, 56)) <= 1, str(t1))
    e.banc.avancer(2 * SEC)
    t2 = lire_heure(e)
    e.ok('2 s plus tard : +2 s (à 1 s près)', t2 is not None and 1 <= sec(t2) - sec((12, 34, 56)) - 2 + 1 <= 3 and abs(sec(t2) - sec(t1) - 2) <= 1, '%s puis %s' % (t1, t2))
    e.banc.avancer(30 * SEC)
    t3 = lire_heure(e)
    e.ok('30 s de plus : +30 s (à 1 s près) : l\'heure ne dérive pas', t3 is not None and abs(sec(t3) - sec(t2) - 30) <= 1, '%s puis %s' % (t2, t3))
    e.api('API6', 'H 23 59 58')
    e.banc.avancer(int(3.2 * SEC))
    t4 = lire_heure(e)
    e.ok('23:59:58 + 3 s = 00:00:01 (passage de minuit, à 1 s près)', t4 is not None and t4[0] == 0 and t4[1] == 0 and 0 <= t4[2] <= 3, str(t4))
    e.api('API6', 'H 5 7 9')
    t5 = lire_heure(e)
    e.ok('regler_heure(5, 7, 9) : heure() rend (5, 7, 9..10)', t5 is not None and t5[0] == 5 and t5[1] == 7 and 9 <= t5[2] <= 10, str(t5))
    e.api('API6', 'H 24 0 0')
    t6 = lire_heure(e)
    e.note('regler_heure(24, 0, 0) (hors limites) : heure() rend %s (le contrat ne dit rien des valeurs hors limites)' % (t6,))
    e.api('API6', 'H 10 75 0')
    e.note('regler_heure(10, 75, 0) : heure() rend %s' % (lire_heure(e),))
    return e


# ======================================================================================================
#  quatre bureaux : bureau(), aller_bureau(), fenetres(), envoyer()
# ======================================================================================================
def fenetres_api(e, pref):
    m = e.api(pref, 'W')
    if not m:
        return None
    n = int([x for x in m if x[1] == 'W'][0][2])
    ws = {}
    for x in m:
        if x[1] == 'WF':
            v = [int(a) for a in x[3:9]]
            ws[v[0]] = dict(f=v[0], x=v[1], y=v[2], w=v[3], h=v[4], bur=v[5])
    return n, ws


OPS_API = [('effacer', 0xFFFF), ('texte', 8, 8, 'API 26-33', 0, 0xF81F)]       # ce que dessinent API6 et API7


def modele_desk(fens):
    """Un bureau modèle : fens = [(prog, titre, l, h, ops, x, y)] du fond vers l'avant ; la plus en avant est active (§1 bis)."""
    b = M.Bureau()
    for prog, titre, l, h, ops, x, y in fens:
        g = b.creer(prog, 0, titre, l, h, ops, False)
        g.x, g.y = x, y
    if b.fen:
        b.activer(b.fen[-1])
    return b


def S62_bureaux_virtuels(noyau):
    """bureau(), aller_bureau(), fenetres(), envoyer() (§1, §1 bis) : naissance sur le bureau affiché, bureaux cachés qui tournent, −1 = tous les bureaux."""
    e = Essai6('S62', noyau, ['Api=API6.IRX', 'Api7=API7.IRX', 'Echo=ECHO.IRX'], ['API6.IRX', 'API7.IRX', 'ECHO.IRX', 'ECHO2.IRX'])
    if not e.boot(3, 10):
        return e
    f6, f7, fe = e.pilote_f('API6'), e.pilote_f('API7'), e.pilote_f('ECHO')
    m = e.api('API6', 'B')
    e.ok('§1 : bureau() = 0 au départ', bool(m) and m[0][2] == '0', str(m))
    A6 = ('API6', 'API', 220, 60, OPS_API, 40, 40)
    A7 = ('API7', 'API7', 220, 60, OPS_API, 64, 64)
    EC = ('ECHO', 'Echo', 300, 160, P5.ops_fixes(0), 88, 88)
    r = fenetres_api(e, 'API6')
    if r:
        n, ws = r
        e.ok('§1 : fenetres() rend 3 fenêtres, du fond vers l\'avant (API6, API7, ECHO : §1 bis)', n == 3 and list(ws) == [f6, f7, fe], 'n=%d %s' % (n, list(ws)))
        for f, g in ((f6, A6), (f7, A7), (fe, EC)):
            w = ws.get(f)
            cw, ch = E.taille_cadre(g[2], g[3])
            e.ok('fenetres() : la fenêtre %d est en (%d, %d), cadre %dx%d, bureau 0' % (f, g[5], g[6], cw, ch), w is not None and (w['x'], w['y'], w['w'], w['h'], w['bur']) == (g[5], g[6], cw, ch, 0), str(w))
    e.parker()
    e.banc.images(4)
    e.comparer('départ : API6, API7 et ECHO en cascade (ECHO active)', modele_desk([A6, A7, EC]), max_images=10)
    # envoyer API7 sur le bureau 1 : elle disparaît du bureau 0 mais TOURNE toujours (§1 bis : elle reçoit ses IMAGE, donc répond)
    e.api('API6', 'E %d 1' % f7)
    e.banc.images(6)
    m = e.api('API7', 'B')
    e.ok('§1 bis : un programme dont la fenêtre est sur un bureau caché tourne toujours (API7 répond depuis le bureau 1, caché)', bool(m) and m[0][2] == '0', str(m))
    r = fenetres_api(e, 'API6')
    if r:
        e.ok('envoyer(API7, 1) : fenetres() montre API7 sur le bureau 1, les autres sur le 0', r[1].get(f7, {}).get('bur') == 1 and r[1].get(f6, {}).get('bur') == 0 and r[1].get(fe, {}).get('bur') == 0, str(r))
        e.ok('fenetres() donne toujours l\'ordre du fond vers l\'avant (tous bureaux) : API6, API7, ECHO', list(r[1]) == [f6, f7, fe], str(list(r[1])))
    e.comparer('API7 envoyée au bureau 1 : le bureau 0 ne montre plus que API6 et ECHO', modele_desk([A6, EC]), max_images=10)
    # aller au bureau 1 : API7 seule ; la fenêtre la plus en avant visible devient active
    e.api('API6', 'G 1')
    e.banc.images(6)
    m = e.api('API7', 'B')
    e.ok('aller_bureau(1) : bureau() rend 1', bool(m) and m[0][2] == '1', str(m))
    e.comparer('bureau 1 : seule la fenêtre API7 est visible (et active)', modele_desk([A7]), max_images=14)
    # une fenêtre naît sur le bureau AFFICHÉ, même si le programme qui la lance est sur un autre bureau (API6 est sur le bureau 0, caché)
    m = e.api('API6', 'L ECHO2.IRX', max_images=400)
    e.banc.images(40)
    r = fenetres_api(e, 'API7')
    e2 = None
    if r:
        nouv = [w for f, w in r[1].items() if f not in (f6, f7, fe)]
        e2 = nouv[0] if nouv else None
        e.ok('§1 bis : ECHO2 lancée depuis le bureau 0 pendant que le bureau 1 est affiché naît sur le bureau 1', len(nouv) == 1 and nouv[0]['bur'] == 1, str(nouv))
        if e2:
            e.ok('§1 bis : la cascade compte toutes les fenêtres, tous bureaux confondus (4e fenêtre : (112, 112))', (e2['x'], e2['y']) == (112, 112), str((e2['x'], e2['y'])))
            B2 = ('ECHO2', 'Deux', 240, 140, P5.ops_fixes(1), e2['x'], e2['y'])
            e.comparer('bureau 1 : API7 et ECHO2 (ECHO2 en avant et active)', modele_desk([A7, B2]), max_images=14)
    # retour : la fenêtre la plus en avant du bureau 0 redevient active
    e.api('API7', 'G 0')
    e.banc.images(6)
    m = e.api('API6', 'B')
    e.ok('aller_bureau(0) : bureau() rend 0', bool(m) and m[0][2] == '0', str(m))
    e.comparer('retour au bureau 0 : API6 et ECHO, ECHO active', modele_desk([A6, EC]), max_images=14)
    # hors limites : rien (§1 bis)
    e.api('API6', 'G 7')
    e.api('API6', 'G -1')
    e.banc.images(4)
    m = e.api('API6', 'B')
    e.ok('§1 bis : aller_bureau(7) et aller_bureau(−1) ne font rien (bureau() reste 0)', bool(m) and m[0][2] == '0', str(m))
    e.api('API6', 'E %d 9' % fe)
    e.api('API6', 'E %d -2' % fe)
    r = fenetres_api(e, 'API6')
    e.ok('§1 bis : envoyer(ECHO, 9) et envoyer(ECHO, −2) ne font rien (ECHO reste sur le bureau 0)', bool(r) and r[1][fe]['bur'] == 0, str(r))
    # −1 : sur tous les bureaux
    e.api('API6', 'E %d -1' % fe)
    r = fenetres_api(e, 'API6')
    e.ok('envoyer(ECHO, −1) : fenetres() donne −1 pour le bureau de ECHO (6e mot)', bool(r) and r[1][fe]['bur'] == -1, str(r and r[1][fe]))
    e.banc.images(4)
    e.api('API6', 'G 2')
    e.banc.images(6)
    e.comparer('bureau 2 (vide) : seule ECHO, qui est sur tous les bureaux, est visible', modele_desk([EC]), max_images=14)
    m = e.api('API6', 'B')
    e.ok('aller_bureau(2) : bureau() rend 2', bool(m) and m[0][2] == '2', str(m))
    e.api('API6', 'G 0')
    e.banc.images(6)
    e.comparer('retour au bureau 0 : API6 et ECHO comme avant', modele_desk([A6, EC]), max_images=14)
    return e


# ======================================================================================================
#  Terminal : lecture de l'écran par OCR et cohérence au pixel avec bureau.terminal()
# ======================================================================================================
TX, TY = 45, 62          # coin de la zone utile du Terminal quand il est seul à (40, 40)


def lire_terminal(e, x0=TX, y0=TY):
    """Lit le Terminal à l'écran : (lignes, (ligne, colonne) du curseur, anomalies OCR, identique au modèle ?). Le modèle est refait avec les lignes lues."""
    z = e.zone(x0, y0, 600, 340)
    lignes, cur, anom = MO.ocr_terminal(z)
    if cur is None:
        return lignes, None, anom, False
    r, c = cur
    util = list(lignes[:r + 1])
    util[r] = util[r].ljust(c)
    ident = bool((z == MO.zone_terminal(util)).all())
    return lignes, cur, anom, ident


def attendre_invite(e, max_images=120, apres=None):
    """Attend que la dernière ligne soit l'invite « irchystem> » avec le curseur juste derrière ; rend l'état lu."""
    for _ in range(max_images // 2 + 1):
        st = lire_terminal(e)
        lignes, cur, anom, ident = st
        if cur and lignes[cur[0]].startswith('irchystem>') and cur[1] == 11 and (apres is None or apres(lignes)):
            return st
        e.banc.images(2)
    return lire_terminal(e)


def terminal_seul(nom, noyau, extra=None, supprimes=(), attente=150):
    e = Essai6(nom, noyau, ['Terminal=TERMINAL.IRX'], ['TERMINAL.IRX'], extra=extra, supprimes=supprimes)
    e.boot(0, attente)
    e.banc.images(0)
    e.parker()
    e.banc.images(4)
    return e


def taper_ligne(e, texte, attente=6):
    e.banc.taper(texte)
    e.banc.images(attente)


def entree(e, attente=10):
    e.banc.touche(HID_ENTREE)
    e.banc.images(attente)


def S63_terminal_saisie(noyau):
    """Terminal : invite, saisie Latin-1, effacement, Entrée, ↑/↓ (8 lignes), défilement ; dessin = bureau.terminal() au pixel."""
    e = terminal_seul('S63', noyau)
    lignes, cur, anom, ident = attendre_invite(e)
    e.ok('§3 : au départ, 1re ligne « irchystem> » et le curseur (8x15) juste derrière (ligne 0, colonne 11)', cur == (0, 11) and lignes[0] == 'irchystem>', '%s %s' % (cur, lignes[:2]))
    e.ok('§3 : la zone utile est celle de bureau.terminal() au pixel près (fond blanc, marge grise, trait noir, texte 8x16 à x = 15)', ident, 'lignes lues %s' % lignes[:3])
    e.ok('§3 : aucun caractère illisible (tout est dans la police 8x16)', not anom, str(anom[:5]))
    taper_ligne(e, 'abc')
    lignes, cur, anom, ident = lire_terminal(e)
    e.ok('saisie : « irchystem> abc », curseur colonne 14', lignes[0] == 'irchystem> abc' and cur == (0, 14), '%s %s' % (lignes[0], cur))
    e.ok('saisie : dessin = modèle', ident)
    e.banc.touche(HID_RETOUR)
    e.banc.touche(HID_RETOUR)
    lignes, cur, anom, ident = lire_terminal(e)
    e.ok('Retour arrière (8) efface : il reste « irchystem> a », curseur colonne 12', lignes[0] == 'irchystem> a' and cur == (0, 12), '%s %s' % (lignes[0], cur))
    e.banc.touche(HID_GAUCHE)
    e.banc.touche(0x4F)
    lignes2, cur2, anom, ident = lire_terminal(e)
    e.ok('§3 : ← puis → : la ligne et le curseur sont comme avant', (lignes2[0], cur2) == (lignes[0], cur), '%s %s puis %s %s' % (lignes[0], cur, lignes2[0], cur2))
    for _ in range(3):
        e.banc.touche(HID_RETOUR)
    lignes, cur, anom, ident = lire_terminal(e)
    e.ok('effacer plus que ce qu\'on a tapé n\'efface pas l\'invite', lignes[0].startswith('irchystem>') and cur is not None and cur[1] >= 11, '%s %s' % (lignes[0], cur))
    # Latin-1
    for c in 'éà':
        e.banc.taper(c)
    lignes, cur, anom, ident = lire_terminal(e)
    e.ok('Latin-1 : « é » et « à » tapés s\'affichent (police 8x16 du moniteur)', 'éà' in lignes[0], str(lignes[0]))
    e.ok('Latin-1 : dessin = modèle', ident)
    for _ in range(4):
        e.banc.touche(HID_RETOUR)
    # historique : 9 lignes distinctes, les 8 dernières se rappellent
    for k in range(1, 10):
        taper_ligne(e, 'z%d' % k, 2)
        entree(e)
    lignes, cur, anom, ident = attendre_invite(e)
    e.ok('Entrée valide : l\'invite revient, curseur colonne 11', cur is not None and cur[1] == 11 and lignes[cur[0]] == 'irchystem>', '%s %s' % (cur, lignes[-3:]))
    e.ok('après 9 commandes : dessin = modèle', ident)
    vus = []
    for k in range(10):
        e.banc.touche(HID_HAUT)
        l, c, a, i = lire_terminal(e)
        vus.append(l[c[0]][11:] if c else None)
    e.ok('↑ rappelle les 8 commandes d\'avant, de la plus récente à la plus ancienne : z9, z8, ... z2', vus[:8] == ['z%d' % k for k in range(9, 1, -1)], str(vus))
    e.ok('§3 v0.2 : ↑ s\'arrête sur la plus ancienne (z2) : une 9e et une 10e fois', vus[8:] == ['z2', 'z2'], str(vus[8:]))
    for k in range(3):
        e.banc.touche(HID_BAS)
    l, c, a, i = lire_terminal(e)
    e.ok('↓ redescend : après 10 ↑ et 3 ↓ on voit %s' % (l[c[0]][11:] if c else None), c is not None and l[c[0]][11:] in ('z4', 'z5', 'z3'), str(l[c[0]] if c else l))
    e.ok('↑/↓ : dessin = modèle', i)
    for _ in range(12):
        e.banc.touche(HID_BAS)
    l, c, a, i = lire_terminal(e)
    e.ok('§3 v0.2 : ↓ après la plus récente donne une ligne vide', c is not None and l[c[0]] == 'irchystem>', str(l[c[0]] if c else l))
    # défilement : beaucoup de lignes
    for k in range(30):
        taper_ligne(e, 'aide', 1)
        entree(e, 6)
    lignes, cur, anom, ident = attendre_invite(e, 200)
    e.ok('§3 : écran plein, tout remonte : l\'invite est sur la dernière ligne (20), curseur colonne 11', cur == (20, 11), '%s' % (cur,))
    e.ok('§3 : après défilement (copie() puis dernière ligne effacée) : dessin = bureau.terminal(lignes lues) au pixel', ident)
    e.ok('§3 : la 1re invite a disparu en haut (les lignes lues ne commencent plus par « irchystem> z1 »)', 'irchystem> z1' not in lignes)
    # efface
    taper_ligne(e, 'efface', 2)
    entree(e, 8)
    lignes, cur, anom, ident = attendre_invite(e)
    e.ok('« efface » : l\'écran est vidé, l\'invite revient en haut (ligne 0)', cur == (0, 11) and all(l == '' for l in lignes[1:]), '%s %s' % (cur, lignes[:3]))
    e.ok('« efface » : dessin = modèle', ident)
    # ligne trop longue
    taper_ligne(e, 'x' * 80, 2)
    lignes, cur, anom, ident = lire_terminal(e)
    e.ok('§3 v0.2 : 60 caractères au plus par commande : 80 « x » tapés, il en reste 60 (curseur colonne 71)', lignes[0] == 'irchystem> ' + 'x' * 60 and cur == (0, 71), '%r %s' % (lignes[0], cur))
    e.ok('commande de 60 caractères : le dessin reste = modèle', ident)
    return e


def ls_attendu(att):
    """§3 v0.2 : `ls` en deux colonnes : nom sur 12 colonnes à gauche, taille sur 6 colonnes à droite, 3 espaces entre les deux couples."""
    return ['   '.join('%-12s%6d' % (n, t) for n, t in att[i:i + 2]).rstrip() for i in range(0, len(att), 2)]


def derniere_sortie(lignes, cur, cmd):
    """Les lignes écrites par la dernière commande `cmd` (entre sa ligne « irchystem> cmd » et l'invite finale)."""
    if not cur:
        return []
    deb = max((i for i, l in enumerate(lignes[:cur[0]]) if l == 'irchystem> ' + cmd), default=None)
    return lignes[deb + 1:cur[0]] if deb is not None else []


def commande(e, cmd, attente=12):
    taper_ligne(e, cmd, 2)
    entree(e, attente)
    lignes, cur, anom, ident = attendre_invite(e)
    return lignes, cur, ident, derniere_sortie(lignes, cur, cmd)


def programmes_bin(*noms):
    """Les commandes devenues des programmes (rapports 08 et 10), prises dans build/os/BIN et mises à la racine de la carte du banc (le Terminal y cherche aussi)."""
    return [(n, open(os.path.join(IRCH, 'build', 'os', 'BIN', n), 'rb').read()) for n in noms]


def S64_terminal_commandes(noyau):
    """Terminal §3 v0.2 : ls (deux colonnes 12 + 6), cat (ligne longue), aide, heure, erreurs, lancement de NOM et NOM &."""
    texte = b'Premiere ligne\r\nDeuxieme ligne\r\n' + b'L' * 100 + b'\r\nTroisieme\r\n'
    bj = os.path.join(P6.GEN, 'BONJOUR.IRX')
    extra = [('NOTES.TXT', texte), ('BONJOUR.IRX', open(bj, 'rb').read()), ('ZERO.TXT', b''), ('GRAND.BIN', b'g' * 70000)]
    heure = os.path.join(IRCH, 'build', 'os', 'HEURE.IRX')    # contrat 08 phase 2 : heure est un programme texte ; phase 4 : os/faire.sh le range dans build/os/BIN/
    if not os.path.exists(heure):
        heure = os.path.join(IRCH, 'build', 'os', 'BIN', 'HEURE.IRX')
    if os.path.exists(heure):
        extra.append(('HEURE.IRX', open(heure, 'rb').read()))
    extra += programmes_bin('RM.IRX', 'AIDE.IRX')
    e = terminal_seul('S64', noyau, extra=extra)
    attendu = e.banc.attendu_dossier
    attendre_invite(e)
    lignes, cur, ident, sortie = commande(e, 'ls')
    e.ok('§3 ls : exactement deux fichiers par ligne, nom sur 12 colonnes + taille sur 6, 3 espaces entre les couples, dans l\'ordre de dossier()', sortie == ls_attendu(attendu), 'obtenu %s ; attendu %s' % (sortie, ls_attendu(attendu)))
    jetons = ' '.join(sortie).split()
    paires = {jetons[i].upper(): int(jetons[i + 1]) for i in range(len(jetons) - 1) if jetons[i + 1].isdigit() and not jetons[i].isdigit()}
    e.ok('§3 ls : chaque fichier de la carte apparaît avec sa taille décimale (65 535 pour GRAND.BIN, 0 pour ZERO.TXT)', all(paires.get(n) == t for n, t in attendu), 'faux : %s' % [(n, t, paires.get(n)) for n, t in attendu if paires.get(n) != t][:4])
    e.ok('§3 ls : le dessin reste = modèle', ident)
    for nom_cmd in ('cat notes.txt', 'CAT NOTES.TXT'):
        lignes, cur, ident, sortie = commande(e, nom_cmd)
        e.ok('§3 %s (minuscules ou majuscules) : lignes du fichier, la ligne de 100 caractères continue sur la suivante (73 colonnes)' % nom_cmd,
             sortie[:2] == ['Premiere ligne', 'Deuxieme ligne'] and sortie[2:4] == ['L' * 73, 'L' * 27] and sortie[4:5] == ['Troisieme'], str(sortie))
        e.ok('%s : dessin = modèle' % nom_cmd, ident)
    lignes, cur, ident, sortie = commande(e, 'cat nexistepas.txt')
    e.ok('§3 cat d\'un fichier absent : « NEXISTEPAS.TXT : fichier introuvable » (casse du nom : celle de la carte ou celle tapée)', len(sortie) == 1 and sortie[0].upper() == 'NEXISTEPAS.TXT : FICHIER INTROUVABLE', str(sortie))
    if sortie:
        e.note('nom dans le message d\'erreur : %r' % sortie[0].split(' : ')[0])
    lignes, cur, ident, sortie = commande(e, 'rm nexistepas.txt')
    e.ok('§3 rm d\'un fichier absent : « NEXISTEPAS.TXT : fichier introuvable »', len(sortie) == 1 and sortie[0].upper() == 'NEXISTEPAS.TXT : FICHIER INTROUVABLE', str(sortie))
    lignes, cur, ident, sortie = commande(e, 'qqch')
    e.ok('§3 commande inconnue (ni commande ni QQCH.IRX) : « QQCH : commande inconnue »', len(sortie) == 1 and sortie[0].upper() == 'QQCH : COMMANDE INCONNUE', str(sortie))
    e.ok('commande inconnue : le Terminal reste utilisable et son dessin = modèle', ident)
    lignes, cur, ident, sortie = commande(e, 'aide')
    mots = ' '.join(sortie)
    e.ok('§3 aide : cite ls cat rm cc as heure efface', all(w in mots.split() or w in mots for w in ('ls', 'cat', 'rm', 'cc', 'as', 'heure', 'efface')), mots[-200:])
    # heure
    lignes, cur, ident, sortie = commande(e, 'heure 12:34')
    e.ok('§3 heure HH:MM : règle sans rien écrire', sortie == [], str(sortie))
    lignes, cur, ident, sortie = commande(e, 'heure')
    e.ok('§3 heure : affiche HH:MM:SS, ici 12:34:0x (secondes à 0 sans :SS)', len(sortie) == 1 and sortie[0][:6] == '12:34:' and sortie[0][6:].isdigit() and len(sortie[0]) == 8 and int(sortie[0][6:]) <= 20, str(sortie))
    lignes, cur, ident, sortie = commande(e, 'heure 08:15:42')
    lignes, cur, ident, sortie = commande(e, 'heure')
    e.ok('§3 heure HH:MM:SS : règle aussi les secondes (08:15:4x)', len(sortie) == 1 and sortie[0][:7] == '08:15:4', str(sortie))
    for bad in ('25:00', '12:60', '12:30:75'):
        lignes, cur, ident, sortie = commande(e, 'heure ' + bad)
        e.ok('§3 heure %s : « heure : de 00:00 à 23:59 », rien n\'est changé' % bad, sortie == ['heure : de 00:00 à 23:59'], str(sortie))
    lignes, cur, ident, sortie = commande(e, 'heure')
    e.ok('§3 après les valeurs refusées l\'heure est toujours 08:15:xx', len(sortie) == 1 and sortie[0][:5] == '08:15', str(sortie))
    # lancement
    for cmd in ('bonjour &', 'bonjour'):
        avant = BA.vers565(e.banc.ecran())
        lignes, cur, ident, sortie = commande(e, cmd, attente=10)
        e.ok('§3 %s : rien n\'est écrit si le lancement réussit, et le Terminal n\'attend pas (l\'invite est déjà là)' % cmd, sortie == [], str(sortie))
        e.banc.images(150)
        img = BA.vers565(e.banc.ecran())
        n = len(E.trouver_texte(img, 'Bonjour Irchystem'))
        e.ok('§3 %s : BONJOUR.IRX est lancé, une fenêtre affiche « Bonjour Irchystem » (%d vues)' % (cmd, n), n >= 1, 'texte introuvable')
        break
    return e


def S64b_terminal_rm(noyau):
    """Terminal : rm NOM supprime le fichier (la carte est relue avec fat_img), nom en minuscules."""
    extra = [('NOTES.TXT', b'abc\r\n'), ('AUTRE.TXT', b'xyz\r\n')] + programmes_bin('RM.IRX')
    e = terminal_seul('S64b', noyau, extra=extra)
    attendre_invite(e)
    lignes, cur, ident, sortie = commande(e, 'rm notes.txt', attente=20)
    e.ok('rm : le Terminal rend l\'invite sans rien écrire', cur is not None and sortie == [], str(sortie))
    chem = e.banc.carte_finale()
    noms = [n for n, cl, sz, o in SD.fat_img.load(chem).root_entries()]
    e.ok('§3 rm NOTES.TXT : le fichier a disparu de la carte (relue avec fat_img), AUTRE.TXT est resté', 'NOTES.TXT' not in noms and 'AUTRE.TXT' in noms, str(noms))
    lignes, cur, ident, sortie = commande(e, 'ls')
    e.ok('rm : ls ne montre plus NOTES.TXT mais montre AUTRE.TXT', 'NOTES.TXT' not in ' '.join(sortie) and 'AUTRE.TXT' in ' '.join(sortie), str(sortie))
    return e


def S65_outil_compiler(noyau):
    """outil() : cc bonjour.c depuis le Terminal (§3 v0.2 : cc puis as, donne BONJOUR.IRX), puis le lancer ; le noyau continue comme avant (§9)."""
    cc, asm = os.path.join(IRCH, 'build', 'cc_im1.imx'), os.path.join(IRCH, 'build', 'as_im1.imx')
    extra = [('CC.IMX', open(cc, 'rb').read()), ('AS.IMX', open(asm, 'rb').read()), ('BONJOUR.C', open(os.path.join(P6.GEN, 'BONJOUR.C'), 'rb').read())]
    for f in sorted(os.listdir(os.path.join(IRCH, 'lib'))):          # §3 « la carte contient … les fichiers de lib/ dont ils ont besoin », en majuscules
        p = os.path.join(IRCH, 'lib', f)
        if os.path.isfile(p) and f.upper() not in ('CC.IMX', 'AS.IMX'):
            extra.append((f.upper(), open(p, 'rb').read()))
    e = Essai6('S65', noyau, ['Api=API6.IRX', 'Terminal=TERMINAL.IRX'], ['API6.IRX', 'TERMINAL.IRX'], extra=extra)
    e.boot(1, 150)
    r0 = fenetres_api(e, 'API6')
    e.ok('départ : API6 et le Terminal sont ouverts', bool(r0) and r0[0] == 2, str(r0))
    tz = (64 + 5, 64 + 22)             # le Terminal est la 2e fenêtre : cascade (64, 64)
    e.p = e.pointeur_mesure()
    e.vers(tz[0] + 300, tz[1] + 100)
    e.banc.clic(1)
    e.parker()
    e.banc.images(8)
    avant = BA.vers565(e.banc.ecran())
    tcw, tch = E.taille_cadre(600, 340)
    st = attendre_invite(e)
    taper_ligne(e, 'cc bonjour.c', 2)
    entree(e, 10)
    st = None
    for _ in range(60):       # jusqu'à 60 s d'émulation : bonjour.c fait une dizaine de lignes (≈ 1 s attendue)
        e.banc.images(60)
        st = lire_terminal(e, *tz)
        if st[1] and st[0][st[1][0]].startswith('irchystem>') and st[1][1] == 11 and st[1][0] >= 1:
            break
    lignes, cur, anom, ident = st
    e.ok('§2 cc bonjour.c : le Terminal revient à l\'invite (cc puis as ont rendu la main)', cur is not None and cur[1] == 11 and cur[0] >= 1, str(lignes[:6]))
    e.ok('§2 cc : l\'écran du Terminal est de nouveau cohérent avec le modèle (le noyau a remis l\'écran)', ident)
    sortie = derniere_sortie(lignes, cur, 'cc bonjour.c')
    e.ok('§3 cc affiche ce que les outils ont écrit, sans message d\'erreur', not any('rreur' in l and '0 erreur' not in l for l in sortie), str(sortie))
    e.note('sortie de « cc bonjour.c » : %s' % sortie[:6])
    chem = e.banc.carte_finale()
    noms = [n for n, cl, sz, o in SD.fat_img.load(chem).root_entries()]
    e.ok('§3 cc bonjour.c a écrit BONJOUR.S et BONJOUR.IRX sur la carte', 'BONJOUR.S' in noms and 'BONJOUR.IRX' in noms, str(noms))
    apres = BA.vers565(e.banc.ecran())
    hors = np.ones(apres.shape, dtype=bool)
    hors[64:64 + tch, 64:64 + tcw] = False
    pt = E.chercher_pointeur(apres)
    for (px, py) in pt:
        hors[max(py, 0):py + 17, max(px, 0):px + 12] = False
    e.ok('§9 le noyau continue comme avant : tout ce qui est hors du Terminal (fenêtre API6, fond) est resté identique', (avant[hors] == apres[hors]).all(), '%d pixels changés' % int((avant[hors] != apres[hors]).sum()))
    if 'BONJOUR.IRX' in noms:
        lignes, cur, ident, sortie = commande_t(e, 'bonjour', tz)
        e.banc.images(150)
        img = BA.vers565(e.banc.ecran())
        e.ok('§9 le programme compilé se lance : « Bonjour Irchystem » dans sa fenêtre', len(E.trouver_texte(img, 'Bonjour Irchystem')) >= 1)
        r = fenetres_api(e, 'API6')
        e.ok('§9 le noyau continue : API6 répond et 3 fenêtres sont ouvertes', bool(r) and r[0] == 3, str(r))
    taper_ligne(e, 'as bonjour.s', 2)
    return e


def commande_t(e, cmd, tz, attente=10):
    taper_ligne(e, cmd, 2)
    entree(e, attente)
    st = lire_terminal(e, *tz)
    return st[0], st[1], st[3], derniere_sortie(st[0], st[1], cmd)


# ======================================================================================================
#  Horloge (§4 v0.2 : 60 traits, aiguilles de bureau.py, trotteuse rvb(220, 30, 30) de 1 px, 0,80 r, 6° par seconde)
# ======================================================================================================
def S66_horloge(noyau):
    """Horloge §4 v0.2 : dessin de bureau.horloge() à 60 traits + trotteuse rouge ; heure réglée ; redessin à chaque seconde."""
    e = Essai6('S66', noyau, ['Api=API6.IRX', 'Horloge=HORLOGE.IRX'], ['API6.IRX', 'HORLOGE.IRX'])
    e.boot(1, 120)
    zx, zy = 64 + 5, 64 + 22            # l'Horloge est la 2e fenêtre : cascade (64, 64)
    e.p = e.pointeur_mesure()
    e.parker()
    e.banc.images(4)
    for (h, m) in ((3, 15), (11, 59), (0, 0), (7, 30)):
        e.api('API6', 'H %d %d 20' % (h, m))
        e.banc.images(8)
        t = lire_heure(e)
        z = e.zone(zx, zy, 170, 170)
        ref = MO.horloge_v02(h, m)
        r = MO.trotteuse_v02(z, ref[:, :170])
        e.ok('§4 %02d:%02d : une trotteuse est dessinée sur un cadran à 60 traits et aiguilles de bureau.horloge() (grande : %d°, petite : %.1f°)' % (h, m, 6 * m, 30 * (h % 12) + m / 2),
             r is not None, 'aucune différence avec le modèle')
        if r is None:
            continue
        n, ang, ln, cols, autres = r
        e.ok('§4 %02d:%02d : tout ce qui diffère du modèle est de la couleur rvb(220, 30, 30) (0x%04X) : couleurs vues %s, pixels d\'une autre couleur %d' % (h, m, MO.ROUGE, ['%04X' % c for c in cols], autres),
             autres == 0, str(cols))
        s = t[2] if t else 20
        att = [(6 * x) % 360 for x in (s - 1, s, s + 1)]
        e.ok('§4 %02d:%02d : la trotteuse montre la seconde (angle %.1f°, secondes %s, attendu %s ±3°)' % (h, m, ang, s, att), any(min(abs(ang - a), 360 - abs(ang - a)) <= 3.5 for a in att), str(ang))
        e.ok('§4 la trotteuse mesure 0,80 × r = %.1f px du centre (obtenu %.1f, ±2) ; 1 px d\'épaisseur : %d pixels rouges (attendu 55 à 75)' % (0.8 * 79, ln, n),
             abs(ln - 0.8 * 79) <= 2.5 and 55 <= n <= 75, '%.1f %d' % (ln, n))
    # une seconde après l'autre
    e.api('API6', 'H 3 15 20')
    angles = []
    ref = MO.horloge_v02(3, 15)[:, :170]
    for k in range(20):
        e.banc.images(10)
        r = MO.trotteuse_v02(e.zone(zx, zy, 170, 170), ref)
        angles.append(round(r[1]) if r else None)
    distincts = [a for i, a in enumerate(angles) if i == 0 or a != angles[i - 1]]
    pas = [(b - a) % 360 for a, b in zip(distincts, distincts[1:]) if a is not None and b is not None]
    e.ok('§4 la trotteuse avance toute seule : au moins 3 positions en 3 s : %s' % distincts, len(distincts) >= 3, str(angles))
    e.ok('§4 chaque pas de la trotteuse fait 6° (±3)', bool(pas) and all(abs(p - 6) <= 3 for p in pas), str(pas))
    e.api('API6', 'H 11 59 57')
    e.banc.avancer(int(4.5 * SEC))
    t = lire_heure(e)
    e.banc.images(4)
    z = e.zone(zx, zy, 170, 170)
    r = MO.trotteuse_v02(z, MO.horloge_v02(0, 0)[:, :170])
    e.ok('§4 4,5 s plus tard, 12:00:0x : les aiguilles (heure, minute) sont à midi : seule la trotteuse diffère du modèle 0:00 (heure lue %s)' % (t,), r is not None and r[4] == 0, 'heure lue %s' % (t,))
    return e


# ======================================================================================================
#  Bureaux (§6 v0.2)
# ======================================================================================================
def S67_bureaux_app(noyau):
    """Bureaux §6 v0.2 : mini-carte (0 en haut à gauche, 1, 2, 3 en bas à droite), clic = aller_bureau, glisser = envoyer, redessin toutes les 30 images."""
    e = Essai6('S67', noyau, ['Bureaux=BUREAUX.IRX', 'Api=API6.IRX', 'Api7=API7.IRX'], ['BUREAUX.IRX', 'API6.IRX', 'API7.IRX'])
    e.boot(2, 100)
    f6, f7 = e.pilote_f('API6'), e.pilote_f('API7')
    r = fenetres_api(e, 'API6')
    if not r:
        return e
    n, ws = r
    fb = [f for f in ws if f not in (f6, f7)]
    e.ok('3 fenêtres au départ ; « Bureaux » s\'est mise elle-même sur tous les bureaux (6e mot −1), API6 et API7 sur le 0', n == 3 and len(fb) == 1 and ws[fb[0]]['bur'] == -1 and ws[f6]['bur'] == 0 and ws[f7]['bur'] == 0, str(ws))
    if len(fb) != 1:
        return e
    fb = fb[0]
    gb = ws[fb]
    zx, zy = gb['x'] + 5, gb['y'] + 22
    e.parker()
    e.banc.images(40)
    # « Bureaux » est en (40, 40) sous API6 et API7 : un clic sur son titre la met devant (sinon les clics tombent sur les autres fenêtres)
    e.vers(gb['x'] + 120, gb['y'] + 8)
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(3)
    e.parker()
    e.banc.images(6)

    def liste():
        return fenetres_api(e, 'API6')[1]

    def par_bureau(w):
        """les rectangles à dessiner (fenêtres de chaque bureau, du fond vers l'avant, sans celles qui sont sur tous les bureaux)."""
        return [[(x['x'], x['y'], x['w'], x['h']) for x in w.values() if x['bur'] == k] for k in range(4)]

    def verifier(texte, actif, essais=44):
        w = liste()
        zr = MO.zone_bureaux(par_bureau(w), actif)
        for _ in range(essais // 4):
            img = BA.vers565(e.banc.ecran())
            z = img[zy:zy + 118, zx:zx + 200].copy()
            pp = E.chercher_pointeur(img)
            pp = pp[0] if isinstance(pp, list) and pp else (None if isinstance(pp, list) else pp)
            ig = np.zeros(z.shape, dtype=bool)
            if pp is not None:                       # pas de comparaison sous le pointeur (sprite 20 x 28 au plus)
                ig[max(0, pp[1] - zy):max(0, pp[1] - zy + 28), max(0, pp[0] - zx):max(0, pp[0] - zx + 20)] = True
            if ((z == zr) | ig).all():
                e.ok(texte, True)
                return True
            e.banc.images(4)
        d = np.argwhere((z != zr) & ~ig)
        png = os.path.join(SORTIE, 'S67_%s' % ''.join(c if c.isalnum() else '_' for c in texte)[:30])
        os.makedirs(SORTIE, exist_ok=True)
        S5.png(png + '_reel.png', E.rgb(z))
        S5.png(png + '_modele.png', E.rgb(zr))
        e.ok(texte, False, '%d pixels différents, boîte %s ; %s_*.png' % (len(d), (d.min(0).tolist(), d.max(0).tolist()) if len(d) else '', png))
        return False

    verifier('§6 : mini-carte = bureau.bureaux() : API6 et API7 dans le carré 0 (affiché, en gris), « Bureaux » non dessinée, les autres carrés sombres', 0)
    e.api('API6', 'E %d 1' % f7)
    verifier('§6 : après envoyer(API7, 1), API7 est dans le carré 1 (en haut à droite)', 0)
    # redessin toutes les 30 images : changement fait par l'API (pas par la souris)
    z0 = e.zone(zx, zy, 200, 118)
    e.api('API6', 'E %d 3' % f6)
    k = 0
    while k < 70 and (e.zone(zx, zy, 200, 118) == z0).all():
        e.banc.images(1)
        k += 1
    e.ok('§6 : redessin toutes les 30 images : la mini-carte suit un changement fait par l\'API en 31 images au plus (obtenu %d)' % k, k <= 31, str(k))
    verifier('§6 : API6 est dans le carré 3 (en bas à droite)', 0)
    e.api('API6', 'E %d 0' % f6)
    verifier('§6 : API6 est revenue dans le carré 0', 0)
    # clic dans un carré : aller_bureau, et la mini-carte se redessine tout de suite
    w = liste()
    for k, (cx, cy) in enumerate(((50, 29), (150, 29), (50, 88), (150, 88))):
        e.vers(zx + cx, zy + cy)
        e.banc.images(2)
        e.banc.clic(1)
        e.banc.images(3)
        m = e.api('API6', 'B')
        e.ok('§6 clic dans le carré %d : aller_bureau(%d), bureau() rend %d' % (k, k, k), bool(m) and m[0][2] == str(k), str(m))
        verifier('§6 : « tout de suite après un clic » la mini-carte montre le carré %d en gris' % k, k, essais=12)
    e.vers(zx + 50, zy + 29)
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(4)
    # glisser le petit rectangle de API6 du carré 0 vers le carré 2
    w = liste()
    rects0 = [(f, ) + tuple(MO.rect_mini(w[f])) for f in w if w[f]['bur'] == 0]
    pt = None
    for i, (f, a, b, c, d) in enumerate(rects0):
        if f != f6:
            continue
        devant = [tuple(x[1:]) for x in rects0[i + 1:]]
        for yy in range(b, b + d):
            for xx in range(a, a + c):
                if not any(r[0] <= xx < r[0] + r[2] and r[1] <= yy < r[1] + r[3] for r in devant):
                    pt = (xx, yy)
                    break
            if pt:
                break
    e.ok('un point du petit rectangle d\'API6 qu\'aucune autre fenêtre ne recouvre existe (pour le glisser)', pt is not None, str(rects0))
    if pt:
        e.glisser(zx + pt[0], zy + pt[1], 0, 59, pas_max=10)
        e.relacher()
        e.banc.images(6)
        w = liste()
        e.ok('§6 glisser le petit rectangle d\'API6 du carré 0 au carré 2 : envoyer() met API6 sur le bureau 2', w[f6]['bur'] == 2, str(w[f6]))
        verifier('§6 : « tout de suite après un glisser » la mini-carte montre API6 dans le carré 2', 0, essais=12)
    return e



# ======================================================================================================
#  Vague
# ======================================================================================================
def S68_vague(noyau):
    """Vague : fenêtre 520x520 animée, au moins 30 images par seconde."""
    e = Essai6('S68', noyau, ['Vague=VAGUE.IRX'], ['VAGUE.IRX'])
    e.boot(0, 150)
    g = e.bur.creer('V', 0, 'Vague', 520, 520, [], True)
    zx, zy = g.x + 5, g.y + 22
    e.parker()
    e.banc.images(10)
    img = BA.vers565(e.banc.ecran())
    t = E.trouver_texte(img, 'Vague', ignore=None) or E.trouver_texte(img, 'Vague', ignore=None, gras=True)
    e.ok('§5 : la fenêtre « Vague » (zone 520 x 520, cadre 530 x 547) est ouverte en (40, 40) (titre simple ou gras, §1 de 05)', len(t) >= 1, 'titre introuvable')
    z = img[zy:zy + 520, zx:zx + 520]
    cols = np.unique(z)
    e.ok('§5 : la zone contient un dessin (plus d\'une couleur : %d)' % len(cols), len(cols) >= 2)
    fond = np.bincount(z.ravel()).argmax()
    e.ok('§5 : le fond occupe plus de la moitié de la zone et le dessin au moins 0,3 %% (lignes du filet)', (z == fond).mean() > 0.5 and (z != fond).mean() > 0.003, '%.4f' % (z != fond).mean())
    prev, chg, vus = z.copy(), 0, set()
    for k in range(60):
        e.banc.images(1)
        zz = BA.vers565(e.banc.ecran())[zy:zy + 520, zx:zx + 520]
        if (zz != prev).any():
            chg += 1
        vus.add(zz.tobytes())
        prev = zz
    e.ok('§5 : la vague ondule (l\'image change au moins 25 fois en 60 images ; But : 30 images/s) : %d changements, %d images différentes' % (chg, len(vus)), chg >= 25, '%d' % chg)
    e.note('Vague : %d images distinctes vues en 60 images d\'écran (%d changements)' % (len(vus), chg))
    return e


# ======================================================================================================
#  Démarrage automatique §7
# ======================================================================================================
def _accueil(b, max_images=120):
    """Avance jusqu'au message d'accueil du moniteur ; rend le nombre d'images (le moniteur attend 1 s APRÈS lui, §7 v0.2)."""
    for k in range(max_images):
        b.images(1)
        if 'Moniteur' in b.uart():
            return k + 1
    return None


def _demarrage(nom, noyau, pendant, texte, attendu, images=300, apres_images=0):
    """Réinitialise, attend l'accueil, joue `pendant(b)` (gestes pendant la seconde d'attente), puis regarde si l'écran F16 de IRCHYS.IMX arrive."""
    e = Essai6(nom, noyau, ['Api=API6.IRX'], ['API6.IRX'], sans_invite=True)
    b = e.banc
    b.souris(0, 0, 0)
    a0 = _accueil(b)
    e.ok('le moniteur écrit son message d\'accueil', a0 is not None, repr(b.uart()[-100:]))
    if pendant:
        pendant(b)
    vu = None
    for k in range(images):
        b.images(1)
        if b.gfx.display_state(b.cpu.cycles)[0] & 3 == 1:
            vu = k + 1
            break
    e.ok(texte, (vu is not None) == attendu, 'image F16 vue après %s images ; UART %r' % (vu, b.uart()[-200:]))
    return e, vu


def S69a_demarrage_auto(noyau):
    """§7 v0.2 : rien tenu, rien sur l'UART : 1 s après l'accueil, IRCHYS.IMX démarre tout seul."""
    e, vu = _demarrage('S69a', noyau, None, '§7 : sans Échap ni octet UART, le moniteur lance IRCHYS.IMX tout seul (écran F16 dans les 5 s)', True, 300)
    if vu is not None:
        e.ok('§7 v0.2 : il attend 1 s (60 images) après l\'accueil avant de lancer : écran F16 pas avant 55 images (vu après %d)' % vu, vu >= 55, str(vu))
    return e


def S69b_echap_tenue(noyau):
    """§7 : Échap déjà enfoncée au reset : pas de démarrage automatique."""
    e = Essai6('S69b', noyau, ['Api=API6.IRX'], ['API6.IRX'], sans_invite=True)
    b = e.banc
    b.cpu.touche(0x29, True)
    b.images(2)
    _accueil(b)
    vu = any(b.images(1) or (b.gfx.display_state(b.cpu.cycles)[0] & 3 == 1) for _ in range(300))
    e.ok('§7 : Échap enfoncée depuis le reset : pas de démarrage automatique (pas d\'écran F16 en 5 s)', not vu, repr(b.uart()[-100:]))
    return e


def S69b2_echap_pendant(noyau):
    """§7 v0.2 : Échap appuyée (puis relâchée) pendant la seconde d'attente : pas de démarrage automatique."""
    def pendant(b):
        b.images(20)
        b.cpu.touche(0x29, True)
        b.images(4)
        b.cpu.touche(0x29, False)
    return _demarrage('S69b2', noyau, pendant, '§7 : Échap appuyée à 0,3 s puis relâchée : pas de démarrage automatique (pas d\'écran F16 en 5 s)', False, 300)[0]


def S69c_octet_uart(noyau):
    """§7 : un octet sur l'UART pendant la seconde d'attente : pas de démarrage automatique."""
    def pendant(b):
        b.images(30)
        b.cpu.uart_rx.extend(b'\r')
    return _demarrage('S69c', noyau, pendant, '§7 : un octet UART à 0,5 s : pas de démarrage automatique (pas d\'écran F16 en 5 s)', False, 300)[0]


def S69d_octet_garde_la_main(noyau):
    """§7 : après un octet pendant la seconde, le moniteur reste utilisable (il répond à une commande)."""
    e = Essai6('S69d', noyau, ['Api=API6.IRX'], ['API6.IRX'], sans_invite=True)
    b = e.banc
    _accueil(b)
    b.images(20)
    b.cpu.uart_rx.extend(b'\r')
    b.images(30)
    n0 = len(b.uart())
    b.cpu.uart_rx.extend(b'LS\r')
    b.images(60)
    txt = b.uart()[n0:]
    e.ok('§7 : un octet dans la première seconde laisse la main au moniteur : « LS » liste les fichiers (IRCHYS.IMX)', 'IRCHYS' in txt.upper(), repr(txt[-150:]))
    return e


def S69f_sans_irchys(noyau):
    """§7 : sans IRCHYS.IMX sur la carte, le moniteur donne son invite comme aujourd'hui (pas d'écran F16)."""
    e = Essai6('S69f', None, [], ['API6.IRX'], sans_invite=True)
    b = e.banc
    _accueil(b)
    b.images(120)
    txt = b.uart()
    vu = (b.gfx.display_state(b.cpu.cycles)[0] & 3) == 1
    e.ok('§7 : sans IRCHYS.IMX le moniteur donne son invite (« > » en fin de sortie) et rien n\'est lancé', txt.rstrip().endswith('>') and not vu, repr(txt[-100:]))
    return e


def releve_charge(nom, noyau, etape):
    """Contrat 05 v0.5 §8 : un seul rapport de souris (appui gauche + grand déplacement) sur la barre de titre de la fenêtre de devant ; Lune et Vague tournent
    (carte `etape` : 9 = sans LINE_V, images longues) : la fenêtre doit être glissée de la même quantité, chaque fois."""
    e = Essai6(nom, noyau, ['Api=API6.IRX', 'Lune=LUNE.IRX', 'Vague=VAGUE.IRX'], ['API6.IRX', 'LUNE.IRX', 'VAGUE.IRX'], etape=etape)
    e.boot(1, 120)
    r = fenetres_api(e, 'API6')
    if not r or len(r[1]) < 3:
        e.ok('trois fenêtres au départ', False, str(r))
        return e
    fv = list(r[1])[-1]                                # la plus en avant (Vague)
    # témoin : appui d'abord, déplacement ensuite (deux rapports) : le glisser ordinaire marche sous cette charge
    w = fenetres_api(e, 'API6')[1][fv]
    e.vers(w['x'] + 56, w['y'] + 11)
    e.banc.images(3)
    e.banc.souris(0, 0, 1)
    e.banc.images(3)
    e.banc.souris(40, 30, 1)
    e.banc.images(3)
    e.banc.souris(0, 0, 0)
    e.banc.images(4)
    e.p = (e.p[0] + 40, e.p[1] + 30)
    w2 = fenetres_api(e, 'API6')[1][fv]
    e.ok('témoin : appui puis déplacement (deux rapports) : la fenêtre se déplace de (+40, +30) (obtenu (%+d, %+d))' % (w2['x'] - w['x'], w2['y'] - w['y']), (w2['x'] - w['x'], w2['y'] - w['y']) == (40, 30), '%s -> %s' % (w, w2))
    for (dx, dy) in ((100, 60), (-100, -60), (127, 0), (-127, 0), (0, 80), (0, -80), (90, -50), (-90, 50)):
        w = fenetres_api(e, 'API6')[1][fv]
        e.vers(w['x'] + 56, w['y'] + 11)
        e.banc.images(3)
        e.banc.souris(dx, dy, 1)                       # UN rapport : appui et déplacement ensemble
        e.banc.images(3)
        e.banc.souris(0, 0, 0)
        e.banc.images(4)
        e.p = (e.p[0] + dx, e.p[1] + dy)
        w2 = fenetres_api(e, 'API6')[1][fv]
        e.ok('un seul rapport (appui gauche + déplacement %+d, %+d) sur la barre de titre de la fenêtre de devant, carte étape %d, Lune + Vague : la fenêtre se déplace de (%+d, %+d) (obtenu (%+d, %+d))'
             % (dx, dy, etape, dx, dy, w2['x'] - w['x'], w2['y'] - w['y']), (w2['x'] - w['x'], w2['y'] - w['y']) == (dx, dy), '%s -> %s' % (w, w2))
    return e


def S6r_releve_charge9(noyau):
    """Contrat 05 v0.5 §8, carte de l'étape 9 (sans LINE_V : images longues), Lune + Vague."""
    return releve_charge('S6r9', noyau, 9)


def S6r_releve_charge10(noyau):
    """Contrat 05 v0.5 §8, carte de l'étape 10, Lune + Vague."""
    return releve_charge('S6r10', noyau, 10)


# ======================================================================================================
#  Contrat 05 v0.7 §7 bis : le menu du fond montre aussi les autres .IRX de la carte, relue à chaque ouverture (un programme compilé au Terminal y apparaît)
# ======================================================================================================
def lignes_menu_fond(e, noms, x0, y0, l=260, h=420):
    """Les lignes du menu du fond ouvert en (x0, y0) : {nom : [(x, y), ...]} (police 8 x 16, pointeur ignoré), cherchées dans la boîte x0-4 .. x0+l, y0-4 .. y0+h."""
    img = BA.vers565(e.banc.ecran())
    ig = np.zeros(img.shape, dtype=bool)
    for (px, py) in E.chercher_pointeur(img):
        ig[max(py, 0):py + 17, max(px, 0):px + 12] = True
    xa, ya = max(x0 - 4, 0), max(y0 - 4, 0)
    xb, yb = min(x0 + l, 1280), min(y0 + h, 720)
    sub, igs = img[ya:yb, xa:xb], ig[ya:yb, xa:xb]
    return {n: [(x + xa, y + ya) for x, y in E.trouver_texte(sub, n, ignore=igs)] for n in noms}


def ouvrir_menu_fond6(e, x, y):
    e.vers(x, y)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)


def S6m_menu_fond_irx(noyau):
    """Contrat 05 v0.7 §7 bis : le menu du fond = lignes de DEMARRE.TXT, puis les autres .IRX de la carte dans l'ordre du répertoire ; un .IRX compilé par cc au Terminal y apparaît à l'ouverture suivante, et se lance."""
    cc, asm = os.path.join(IRCH, 'build', 'cc_im1.imx'), os.path.join(IRCH, 'build', 'as_im1.imx')
    extra = [('CC.IMX', open(cc, 'rb').read()), ('AS.IMX', open(asm, 'rb').read()), ('BONJOUR.C', open(os.path.join(P6.GEN, 'BONJOUR.C'), 'rb').read()),
             ('ZED.IRX', open(os.path.join(P5.GEN, 'ECHO.IRX'), 'rb').read())]               # un .IRX en plus, qui n'est pas dans DEMARRE.TXT (c'est ECHO : « @ECHO OUVERT » à son lancement)
    for f in sorted(os.listdir(os.path.join(IRCH, 'lib'))):
        p = os.path.join(IRCH, 'lib', f)
        if os.path.isfile(p) and f.upper() not in ('CC.IMX', 'AS.IMX'):
            extra.append((f.upper(), open(p, 'rb').read()))
    e = Essai6('S6m', noyau, ['Api=API6.IRX', 'Terminal=TERMINAL.IRX'], ['API6.IRX', 'TERMINAL.IRX'], extra=extra)
    e.boot(1, 150)
    r0 = fenetres_api(e, 'API6')
    e.ok('départ : API6 et le Terminal sont ouverts', bool(r0) and r0[0] == 2, str(r0))
    e.p = e.pointeur_mesure()
    mx, my = 900, 100                                      # un endroit du fond, loin des deux fenêtres
    ouvrir_menu_fond6(e, mx, my)
    noms = ['Api', 'Terminal', 'ZED', 'BONJOUR', 'Quitter Irchystem', 'API6', 'TERMINAL']
    tr = lignes_menu_fond(e, noms, mx, my)
    e.ok('§7 bis : avant cc, le menu a « Api », « Terminal » (DEMARRE.TXT), « ZED » (le .IRX en plus) et « Quitter Irchystem »', all(tr[n] for n in ('Api', 'Terminal', 'ZED', 'Quitter Irchystem')), str({k: bool(v) for k, v in tr.items()}))
    e.ok('§7 bis : API6.IRX et TERMINAL.IRX ne sont pas répétées sous leur nom de fichier (déjà dans DEMARRE.TXT)', not tr['API6'] and not tr['TERMINAL'], str(tr))
    e.ok('§7 bis : pas encore de « BONJOUR » avant la compilation', not tr['BONJOUR'], str(tr['BONJOUR']))
    if all(tr[n] for n in ('Api', 'Terminal', 'ZED', 'Quitter Irchystem')):
        ordre = [n for _, n in sorted((tr[n][0][1], n) for n in ('Api', 'Terminal', 'ZED', 'Quitter Irchystem'))]
        e.ok('§7 bis : ordre : DEMARRE.TXT (Api, Terminal), puis ZED, puis « Quitter Irchystem »', ordre == ['Api', 'Terminal', 'ZED', 'Quitter Irchystem'], str(ordre))
    e.banc.touche(HID_ECHAP5)
    e.banc.images(8)
    # le Terminal compile bonjour.c (comme S65)
    tz = (64 + 5, 64 + 22)
    e.vers(tz[0] + 300, tz[1] + 100)
    e.banc.clic(1)
    e.parker()
    e.banc.images(8)
    attendre_invite(e)
    taper_ligne(e, 'cc bonjour.c', 2)
    entree(e, 10)
    st = None
    for _ in range(60):
        e.banc.images(60)
        st = lire_terminal(e, *tz)
        if st[1] and st[0][st[1][0]].startswith('irchystem>') and st[1][1] == 11 and st[1][0] >= 1:
            break
    noms_carte = [n for n, cl, sz, o in SD.fat_img.load(e.banc.carte_finale()).root_entries()]
    e.ok('(préparation) cc bonjour.c a écrit BONJOUR.IRX sur la carte', 'BONJOUR.IRX' in noms_carte, str(noms_carte))
    if 'BONJOUR.IRX' not in noms_carte:
        return e
    ordre_carte = [n[:-4] for n in noms_carte if n.endswith('.IRX') and n not in ('API6.IRX', 'TERMINAL.IRX')]
    ouvrir_menu_fond6(e, mx, my)
    attendu = ['Api', 'Terminal'] + ordre_carte
    tr = lignes_menu_fond(e, attendu + ['Quitter Irchystem'], mx, my)
    manque = [n for n in attendu + ['Quitter Irchystem'] if not tr[n]]
    e.ok('§7 bis : à l\'ouverture suivante, le menu a les lignes %s (BONJOUR est apparu sans relancer le noyau)' % ', '.join(attendu), not manque, 'manque : %s' % manque)
    if not manque:
        ordre = [n for _, n in sorted((tr[n][0][1], n) for n in attendu + ['Quitter Irchystem'])]
        e.ok('§7 bis : dans l\'ordre du répertoire (%s), « Quitter Irchystem » en dernier' % ordre_carte, ordre == attendu + ['Quitter Irchystem'], str(ordre))
        m = e.marque()
        x, y = tr['BONJOUR'][0]
        e.vers(x + 20, y + 8)
        e.banc.images(2)
        e.banc.clic(1)
        e.banc.images(150)
        img = BA.vers565(e.banc.ecran())
        e.ok('§7 bis : un clic sur « BONJOUR » lance BONJOUR.IRX : « Bonjour Irchystem » dans sa fenêtre', len(E.trouver_texte(img, 'Bonjour Irchystem')) >= 1, 'texte introuvable')
        ouvrir_menu_fond6(e, mx, my)
        tr = lignes_menu_fond(e, ['ZED'], mx, my)
        if tr['ZED']:
            x, y = tr['ZED'][0]
            e.vers(x + 20, y + 8)
            e.banc.images(2)
            e.banc.clic(1)
            e.banc.images(40)
            n = [z for z in e.msgs('ECHO', m) if z[1] == 'OUVERT']
            e.ok('§7 bis : un clic sur « ZED » lance ZED.IRX (le programme ECHO écrit OUVERT)', len(n) == 1, str(e.msgs(None, m)[-4:]))
    return e


SCENARIOS = [S60a_dossier_base, S60b_dossier_un, S60c_dossier_300, S60d_dossier_effaces, S60e_dossier_speciales, S61_heure, S62_bureaux_virtuels, S63_terminal_saisie, S64_terminal_commandes,
             S64b_terminal_rm, S65_outil_compiler, S66_horloge, S67_bureaux_app, S68_vague, S69a_demarrage_auto, S69b_echap_tenue, S69b2_echap_pendant, S69c_octet_uart, S69d_octet_garde_la_main, S69f_sans_irchys, S6r_releve_charge9, S6r_releve_charge10, S6m_menu_fond_irx]
NOMS = ['S60a_dossier_base', 'S60b_dossier_un', 'S60c_dossier_300', 'S60d_dossier_effaces', 'S60e_dossier_speciales', 'S61_heure', 'S62_bureaux', 'S63_terminal_saisie', 'S64_terminal_commandes',
        'S64b_terminal_rm', 'S65_outil_compiler', 'S66_horloge', 'S67_bureaux_app', 'S68_vague', 'S69a_demarrage_auto', 'S69b_echap_tenue', 'S69b2_echap_pendant', 'S69c_octet_uart', 'S69d_octet_garde_la_main', 'S69f_sans_irchys', 'S6r_releve_charge9', 'S6r_releve_charge10', 'S6m_menu_fond_irx']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau')
    ap.add_argument('--apps', default=CFG['apps'])
    ap.add_argument('--faux-terminal', action='store_true')
    ap.add_argument('--monitor')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join(NOMS))
        return 0
    if not a.noyau or not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX')
        return 2
    if not BA.CA.principal_verifie():                       # IM1_CARTE=v2 / v2lv : outils v2 absents -> on le dit et on s'arrête
        return 2
    CFG.update(apps=a.apps, faux_term=a.faux_terminal, monitor=a.monitor)
    os.makedirs(SORTIE, exist_ok=True)
    P6.tout_compiler()
    P5.tout_compiler()
    fauxterm.P6.compiler_c('FAUXTERM', fauxterm.FAUXTERM_C)
    choix = [(n, f) for n, f in zip(NOMS, SCENARIOS) if not a.noms or any(n.startswith(x) for x in a.noms)]
    tot_ok, tot, notes, echecs, sautes = 0, 0, [], [], []
    for n, f in choix:
        print('== %s : %s' % (n, (f.__doc__ or '').strip().split('\n')[0]))
        try:
            e = f(os.path.abspath(a.noyau))
        except Saute as s:
            sautes.append(n)
            notes += ['[%s] %s' % (n, t) for t in s.args[0].notes]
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
    with open(os.path.join(SORTIE, 'notes6.txt'), 'w') as fh:
        fh.write('\n'.join(notes) + '\n')
    with open(os.path.join(SORTIE, 'echecs6.txt'), 'w') as fh:
        fh.write('\n'.join('[%s] %s' % x for x in echecs) + '\n')
    print('\n== bilan : %d / %d vérifications OK ; %d échecs ; %d scénarios sautés %s ; %d notes (sortie/notes6.txt)' % (tot_ok, tot, len(echecs), len(sautes), sautes, len(notes)))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs else 1


if __name__ == '__main__':
    sys.exit(main())
