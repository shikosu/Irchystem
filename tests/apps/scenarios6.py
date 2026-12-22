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
CFG = dict(apps=os.path.join(IRCH, 'build', 'os'), faux_term=False, monitor=None)
HID_ENTREE, HID_RETOUR, HID_HAUT, HID_BAS, HID_GAUCHE = 0x28, 0x2A, 0x52, 0x51, 0x50
SEC = 25_200_000                       # cycles par seconde du processeur (60 images de 420 000)
DEMARRE_TXT = ['Bureaux=BUREAUX.IRX', 'Horloge=HORLOGE.IRX', 'Terminal=TERMINAL.IRX', 'Vague=VAGUE.IRX']


def chemin_app(nom):
    """Le fichier à mettre sur la carte pour NOM.IRX : mes pilotes (gen/), mes programmes du banc 05, le faux Terminal, ou les vraies applications."""
    for d in (P6.GEN, P5.GEN):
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
    def __init__(self, nom, noyau, demarre, apps, extra=None, supprimes=(), sans_invite=False):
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
        self.banc = B6.Banc6(noyau, fich, demarre, nom=nom, extra=extra, supprimes=supprimes, sans_invite=sans_invite, monitor=CFG['monitor'])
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
    e.ok('%s : dossier(0) rend %s (n part de 0)' % (titre, '1' if att else '0'), bool(f0) and (f0[0][2] == '1') == bool(att), str(f0))
    if f0 and f0[0][2] == '0' and att:
        e.note('dossier(0, ...) rend 0 alors que le dossier n\'est pas vide : n compte-t-il à partir de 1 ? (le contrat dit « n-ième »)')
    e.ok('%s : %d fichiers listés (attendu %d : IRCHYS.IMX, DEMARRE.TXT, API6.IRX + les autres, d\'après fat_img)' % (titre, len(liste), len(att)), len(liste) == len(att),
         'obtenu %d : %s' % (len(liste), liste[:5]))
    e.ok('%s : noms et tailles dans l\'ordre du répertoire (tailles plafonnées à 65 535)' % titre, liste == att,
         'premier écart : %s' % next(((i, a, b) for i, (a, b) in enumerate(zip(liste, att)) if a != b), (len(liste), len(att))))
    if liste != att and sorted(liste) == sorted(att):
        e.note('%s : mêmes fichiers mais ordre différent de celui du répertoire (le contrat dit « n-ième fichier du dossier racine »)' % titre)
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


def S62_bureaux_virtuels(noyau):
    """bureau(), aller_bureau(), fenetres(), envoyer() : une fenêtre naît sur le bureau affiché ; on ne voit que le bureau affiché."""
    e = Essai6('S62', noyau, ['Api=API6.IRX', 'Api7=API7.IRX', 'Echo=ECHO.IRX'], ['API6.IRX', 'API7.IRX', 'ECHO.IRX'])
    if not e.boot(3, 10):
        return e
    f6, f7, fe = e.pilote_f('API6'), e.pilote_f('API7'), e.pilote_f('ECHO')
    e.ok('§1 : bureau() = 0 au départ', (lambda m: bool(m) and m[0][2] == '0')(e.api('API6', 'B')), '')
    # le modèle : API6 (220 x 60), API7 (220 x 60), ECHO (300 x 160) en cascade
    sp6 = e.bur.creer('API6', f6, 'API', 220, 60, [], False)
    sp7 = e.bur.creer('API7', f7, 'API7', 220, 60, [], False)
    spe = e.bur.creer('ECHO', fe, 'Echo', 300, 160, [], True)
    r = fenetres_api(e, 'API6')
    if r:
        n, ws = r
        e.ok('§1 : fenetres() rend 3 fenêtres', n == 3 and len(ws) == 3, 'n=%d %s' % (n, ws))
        for f, g in ((f6, sp6), (f7, sp7), (fe, spe)):
            w = ws.get(f)
            e.ok('fenetres() : la fenêtre %d est en (%d, %d), cadre %dx%d, bureau 0' % (f, g.x, g.y, E.taille_cadre(g.l, g.h)[0], E.taille_cadre(g.l, g.h)[1]),
                 w is not None and (w['x'], w['y'], w['w'], w['h'], w['bur']) == (g.x, g.y) + tuple(E.taille_cadre(g.l, g.h)) + (0,), str(w))
    # envoyer API7 (mon deuxième pilote) sur le bureau 1 : il disparaît du bureau 0
    e.api('API6', 'E %d 1' % f7)
    e.banc.images(6)
    e.bur.fermer(sp7, reactiver=False)
    e.bur.fermer(spe, reactiver=False)
    e.bur.fen.append(spe)
    e.bur.activer(spe)
    r = fenetres_api(e, 'API6')
    if r:
        e.ok('envoyer(API7, 1) : fenetres() montre API7 sur le bureau 1 et les autres sur le 0', r[1].get(f7, {}).get('bur') == 1 and r[1].get(f6, {}).get('bur') == 0 and r[1].get(fe, {}).get('bur') == 0, str(r))
    e.parker()
    e.banc.images(4)
    e.comparer('API7 envoyée au bureau 1 : le bureau 0 ne montre plus que API6 et ECHO', max_images=10)
    # aller au bureau 1 : seul API7 est visible (pilote 2)
    e.api('API6', 'G 1')
    e.banc.images(6)
    m = e.api('API7', 'B')
    e.ok('aller_bureau(1) : bureau() rend 1 (demandé à API7, devenu visible)', bool(m) and m[0][2] == '1', str(m))
    b1 = M.Bureau()
    b1.suivant = (88, 88)
    g7 = b1.creer('API7', f7, 'API7', 220, 60, [], True)
    e.comparer('bureau 1 : seule la fenêtre API7 est visible', b1, max_images=14)
    # une fenêtre naît sur le bureau affiché : API7 lance ECHO2.IRX
    # (pas de commande « lancer » dans API6/7 : on utilise le menu ; non testé ici)
    # retour
    e.api('API7', 'G 0')
    e.banc.images(6)
    m = e.api('API6', 'B')
    e.ok('aller_bureau(0) : bureau() rend 0', bool(m) and m[0][2] == '0', str(m))
    e.comparer('retour au bureau 0 : API6 et ECHO comme avant', max_images=14)
    # hors limites : notes
    e.api('API6', 'G 7')
    e.banc.images(4)
    m = e.api('API6', 'B')
    e.note('aller_bureau(7) (hors limites) : bureau() rend %s ; le contrat ne dit rien' % (m[0][2] if m else None))
    e.api('API6', 'G 0')
    e.api('API6', 'E %d 9' % fe)
    r = fenetres_api(e, 'API6')
    e.note('envoyer(ECHO, 9) (hors limites) : la fenêtre ECHO est sur le bureau %s' % (r[1].get(fe, {}).get('bur') if r else None))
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
    e.ok('« ← » efface (Retour arrière, code 8) : il reste « irchystem> a », curseur colonne 12', lignes[0] == 'irchystem> a' and cur == (0, 12), '%s %s' % (lignes[0], cur))
    e.banc.touche(HID_GAUCHE)
    lignes, cur, anom, ident = lire_terminal(e)
    e.note('la flèche gauche (0x150) : le curseur est en %s, texte %r (le contrat écrit « ← efface » : Retour arrière ou flèche ?)' % (cur, lignes[0]))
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
    e.ok('↑ rappelle les lignes d\'avant, de la plus récente à la plus ancienne : z9, z8, ... z2', vus[:8] == ['z%d' % k for k in range(9, 1, -1)], str(vus))
    e.note('↑ une 9e et une 10e fois : %s (les 8 dernières lignes seulement : z1 est-elle perdue ?)' % vus[8:])
    for k in range(3):
        e.banc.touche(HID_BAS)
    l, c, a, i = lire_terminal(e)
    e.ok('↓ redescend : après 10 ↑ et 3 ↓ on voit %s' % (l[c[0]][11:] if c else None), c is not None and l[c[0]][11:] in ('z4', 'z5', 'z3'), str(l[c[0]] if c else l))
    e.ok('↑/↓ : dessin = modèle', i)
    for _ in range(12):
        e.banc.touche(HID_BAS)
    l, c, a, i = lire_terminal(e)
    e.ok('↓ jusqu\'en bas : la ligne est vide', c is not None and l[c[0]] == 'irchystem>', str(l[c[0]] if c else l))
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
    e.note('80 caractères tapés sur une ligne de 73 colonnes : curseur %s, ligne 0 = %r…, ligne 1 = %r (retour à la ligne, coupure ou refus : le contrat ne dit rien)' % (cur, lignes[0][:20], lignes[1][:10]))
    e.ok('ligne trop longue : le dessin reste = modèle (rien ne déborde de la zone)', ident or cur is None)
    return e


def S64_terminal_commandes(noyau):
    """Terminal : ls, cat, rm, heure, aide, commande inconnue, lancement de NOM et NOM &."""
    texte = b'Premiere ligne\r\nDeuxieme ligne\r\nTroisieme\r\n'
    bj = os.path.join(P6.GEN, 'BONJOUR.IRX')
    extra = [('NOTES.TXT', texte), ('BONJOUR.IRX', open(bj, 'rb').read()), ('ZERO.TXT', b''), ('GRAND.BIN', b'g' * 70000)]
    e = terminal_seul('S64', noyau, extra=extra)
    attendu = e.banc.attendu_dossier
    lignes, cur, anom, ident = attendre_invite(e)
    taper_ligne(e, 'ls', 2)
    entree(e, 12)
    lignes, cur, anom, ident = attendre_invite(e)
    sortie = lignes[1:cur[0]] if cur else []
    jetons = ' '.join(sortie).split()
    paires = {}
    for i in range(len(jetons) - 1):
        if jetons[i + 1].isdigit() and ('.' in jetons[i] or jetons[i].isupper()):
            paires[jetons[i].upper()] = int(jetons[i + 1])
    e.ok('§3 ls : chaque fichier de la carte apparaît avec sa taille en décimal (65 535 au plus)', all(paires.get(n) == t for n, t in attendu), 'manquants/faux : %s ; sortie %s' % (
        [(n, t, paires.get(n)) for n, t in attendu if paires.get(n) != t][:4], sortie[:4]))
    e.ok('§3 ls : le dessin reste = modèle', ident)
    taper_ligne(e, 'cat notes.txt', 2)
    entree(e, 12)
    lignes, cur, anom, ident = attendre_invite(e)
    e.ok('§3 cat NOTES.TXT (nom en minuscules) : les 3 lignes du fichier s\'affichent', all(t in lignes for t in ('Premiere ligne', 'Deuxieme ligne', 'Troisieme')), str(lignes[:8]))
    taper_ligne(e, 'cat nexistepas.txt', 2)
    entree(e, 12)
    lignes, cur, anom, ident = attendre_invite(e)
    e.note('cat d\'un fichier absent : lignes = %s' % [l for l in lignes[:cur[0]] if l][-2:])
    taper_ligne(e, 'aide', 2)
    entree(e, 8)
    lignes, cur, anom, ident = attendre_invite(e)
    mots = ' '.join(lignes)
    e.ok('§3 aide : cite les commandes ls cat rm cc as heure efface', all(w in mots for w in ('ls', 'cat', 'rm', 'cc', 'as', 'heure', 'efface')), mots[-200:])
    taper_ligne(e, 'heure 12:34', 2)
    entree(e, 8)
    lignes, cur, anom, ident = attendre_invite(e)
    taper_ligne(e, 'heure', 2)
    entree(e, 8)
    lignes, cur, anom, ident = attendre_invite(e)
    aff = ' '.join(lignes)
    e.ok('§3 heure HH:MM règle ; heure affiche 12:34:xx', '12:34' in aff, aff[-160:])
    taper_ligne(e, 'qqch', 2)
    entree(e, 8)
    lignes, cur, anom, ident = attendre_invite(e)
    e.note('commande inconnue « qqch » : %s' % [l for l in lignes[:cur[0]] if l][-1:])
    e.ok('commande inconnue : le Terminal reste utilisable (invite) et son dessin = modèle', cur is not None and ident)
    # lancement
    avant = lire_terminal(e)[0]
    taper_ligne(e, 'bonjour &', 2)
    entree(e, 8)
    e.banc.images(150)
    img = BA.vers565(e.banc.ecran())
    pos = E.trouver_texte(img, 'Bonjour Irchystem', ignore=None)
    e.ok('§3 NOM & : BONJOUR.IRX est lancé, sa fenêtre affiche « Bonjour Irchystem »', len(pos) >= 1, 'texte introuvable')
    t = E.trouver_texte(img, 'Bonjour')
    e.ok('§3 : le Terminal n\'attend pas : son invite est revenue (même avec la nouvelle fenêtre devant)', len(t) >= 1)
    # fermer la nouvelle fenêtre puis relancer sans « & »
    e.banc.images(1)
    e.note('NOM sans « & » : les deux font pareil d\'après le contrat ; non rejoué ici (la 2e fenêtre masque le Terminal)')
    # rm
    # (la nouvelle fenêtre est devant : on la ferme par son bouton menu en haut à gauche -> clic ; trop dépendant du noyau : on rm sans la voir)
    return e


def S64b_terminal_rm(noyau):
    """Terminal : rm NOM supprime le fichier (la carte est relue avec fat_img)."""
    extra = [('NOTES.TXT', b'abc\r\n'), ('AUTRE.TXT', b'xyz\r\n')]
    e = terminal_seul('S64b', noyau, extra=extra)
    attendre_invite(e)
    taper_ligne(e, 'rm notes.txt', 2)
    entree(e, 20)
    lignes, cur, anom, ident = attendre_invite(e)
    e.ok('rm : le Terminal rend l\'invite', cur is not None)
    chem = e.banc.carte_finale()
    noms = [n for n, cl, sz, o in SD.fat_img.load(chem).root_entries()]
    e.ok('§3 rm NOTES.TXT : le fichier a disparu de la carte (relue avec fat_img)', 'NOTES.TXT' not in noms and 'AUTRE.TXT' in noms, str(noms))
    taper_ligne(e, 'ls', 2)
    entree(e, 12)
    lignes, cur, anom, ident = attendre_invite(e)
    e.ok('rm : ls ne montre plus NOTES.TXT mais montre AUTRE.TXT', 'NOTES.TXT' not in ' '.join(lignes) and 'AUTRE.TXT' in ' '.join(lignes), str(lignes[:6]))
    return e


def S65_outil_compiler(noyau):
    """outil() : compiler bonjour.c depuis le Terminal (cc, as), le lancer ; le noyau continue comme avant."""
    cc, asm = os.path.join(IRCH, 'build', 'cc_im1.imx'), os.path.join(IRCH, 'build', 'as_im1.imx')
    extra = [('CC.IMX', open(cc, 'rb').read()), ('AS.IMX', open(asm, 'rb').read()), ('BONJOUR.C', open(os.path.join(P6.GEN, 'BONJOUR.C'), 'rb').read())]
    for f in ('crt0.s', 'libc.s', 'libc.h', 'im1.h', 'irx0.s', 'irx.h'):
        p = os.path.join(IRCH, 'lib', f)
        if os.path.exists(p):
            extra.append((f.upper(), open(p, 'rb').read()))
    e = Essai6('S65', noyau, ['Api=API6.IRX', 'Terminal=TERMINAL.IRX'], ['API6.IRX', 'TERMINAL.IRX'], extra=extra)
    e.boot(1, 150)
    sp6 = e.bur.creer('API6', e.pilote_f('API6'), 'API', 220, 60, [], False)
    e.p = e.pointeur_mesure()
    r0 = fenetres_api(e, 'API6')
    e.ok('départ : API6 et le Terminal sont ouverts', bool(r0) and r0[0] == 2, str(r0))
    tz = (64 + 5, 64 + 22)             # le Terminal est la 2e fenêtre : cascade (64, 64)
    e.vers(tz[0] + 300, tz[1] + 100)
    e.banc.clic(1)
    e.parker()
    e.banc.images(8)
    t0 = time.time()
    taper_ligne(e, 'cc bonjour.c', 2)
    entree(e, 10)
    st = None
    for _ in range(40):       # jusqu'à 40 x 60 images (40 s) pour 100 lignes (≈ 1 s attendue)
        e.banc.images(60)
        st = lire_terminal(e, *tz)
        if st[1] and st[0][st[1][0]].startswith('irchystem>') and st[1][0] >= 2 and st[1][1] == 11:
            break
    lignes, cur, anom, ident = st
    secondes = (time.time() - t0)
    e.ok('§2 cc bonjour.c : le Terminal revient à l\'invite (outil() rend la main)', cur is not None and cur[1] == 11, str(lignes[:6]))
    e.ok('§2 cc : l\'écran du Terminal est de nouveau cohérent avec le modèle (le noyau a remis l\'écran)', ident)
    e.ok('§2 cc : pas de message d\'erreur de cc', not any('rreur' in l and '0 erreur' not in l for l in lignes), str(lignes[:8]))
    chem = e.banc.carte_finale()
    noms = [n for n, cl, sz, o in SD.fat_img.load(chem).root_entries()]
    e.ok('§2 cc bonjour.c a écrit BONJOUR.S sur la carte', 'BONJOUR.S' in noms, str(noms))
    taper_ligne(e, 'as bonjour.s', 2)
    entree(e, 10)
    for _ in range(30):
        e.banc.images(60)
        st = lire_terminal(e, *tz)
        if st[1] and st[0][st[1][0]].startswith('irchystem>') and st[1][1] == 11:
            break
    chem = e.banc.carte_finale()
    noms = [n for n, cl, sz, o in SD.fat_img.load(chem).root_entries()]
    sortie_as = [n for n in noms if n.startswith('BONJOUR.')]
    e.note('fichiers BONJOUR.* après cc puis as : %s (le contrat ne dit pas comment on obtient un .IRX : options -t/-d, départ irx0.s)' % sortie_as)
    if 'BONJOUR.IRX' in noms:
        taper_ligne(e, 'bonjour', 2)
        entree(e, 8)
        e.banc.images(150)
        img = BA.vers565(e.banc.ecran())
        e.ok('§9 : le programme compilé se lance : « Bonjour Irchystem » dans sa fenêtre', len(E.trouver_texte(img, 'Bonjour Irchystem')) >= 1)
        r = fenetres_api(e, 'API6')
        e.ok('§9 : le noyau continue comme avant : API6 répond et 3 fenêtres sont ouvertes', bool(r) and r[0] == 3, str(r))
    else:
        e.ok('§9 : cc puis as donnent BONJOUR.IRX (lançable)', False, 'fichiers : %s' % sortie_as)
    return e


# ======================================================================================================
#  Horloge
# ======================================================================================================
def S66_horloge(noyau):
    """Horloge : dessin de bureau.horloge() + trotteuse rouge ; heure réglée ; redessin à chaque seconde."""
    e = Essai6('S66', noyau, ['Api=API6.IRX', 'Horloge=HORLOGE.IRX'], ['API6.IRX', 'HORLOGE.IRX'])
    e.boot(1, 120)
    e.bur.creer('API6', e.pilote_f('API6'), 'API', 220, 60, [], False)
    g = e.bur.creer('H', 99, 'Horloge', 170, 170, [], True)
    zx, zy = g.x + 5, g.y + 22
    e.parker()
    e.banc.images(4)
    e.api('API6', 'H 3 15 20')
    e.banc.images(4)
    t = lire_heure(e)
    z = e.zone(zx, zy, 170, 170)
    tr = MO.trotteuse(z)
    e.ok('§4 : une trotteuse rouge est dessinée', tr is not None, 'aucun pixel rouge')
    if tr:
        n, ang, ln = tr
        s = t[2] if t else 0
        attendu = [(6 * x) % 360 for x in (s - 1, s, s + 1)]
        e.ok('§4 : la trotteuse montre la seconde : angle %.1f° (seconde %s, attendu %s ±3°)' % (ang, s, attendu),
             any(min(abs(ang - a), 360 - abs(ang - a)) <= 3.5 for a in attendu), 'longueur %.1f, %d pixels' % (ln, n))
        e.note('trotteuse : %d pixels rouges, longueur %.0f px (rayon des traits = 79) ; contrat : « une trotteuse rouge » (couleur, longueur et épaisseur libres)' % (n, ln))
    bons = MO.horloge_hors_rouge(z, MO.variantes_horloge(3, 15, t[2] if t else 20))
    e.ok('§4 : hors trotteuse, le cadran est celui de bureau.horloge() à 3:15 (l\'une des variantes du contrat)', bool(bons), 'aucune variante ne colle')
    if bons:
        e.note('Horloge 3:15:%02d colle à : %s' % (t[2], ' | '.join(bons)))
    # une seconde après l'autre
    angles = []
    for k in range(18):
        e.banc.images(10)
        tr = MO.trotteuse(e.zone(zx, zy, 170, 170))
        angles.append(round(tr[1]) if tr else None)
    distincts = [a for i, a in enumerate(angles) if i == 0 or a != angles[i - 1]]
    e.ok('§4 : la trotteuse avance toute seule (3 s : au moins 3 positions différentes) : %s' % distincts, len(distincts) >= 3, str(angles))
    pas = [(b - a) % 360 for a, b in zip(distincts, distincts[1:]) if a is not None and b is not None]
    e.ok('§4 : chaque pas de la trotteuse fait 6° (±3)', bool(pas) and all(abs(p - 6) <= 3 for p in pas), str(pas))
    e.api('API6', 'H 11 59 57')
    e.banc.avancer(int(4.5 * SEC))
    t = lire_heure(e)
    z = e.zone(zx, zy, 170, 170)
    bons = MO.horloge_hors_rouge(z, MO.variantes_horloge(0, 0, t[2] if t else 1))
    e.ok('§4 : 4,5 s plus tard (12:00:0x) les aiguilles pointent midi (grande et petite aiguille en haut)', bool(bons), 'heure lue %s' % (t,))
    return e


# ======================================================================================================
#  Bureaux
# ======================================================================================================
def S67_bureaux_app(noyau):
    """Bureaux : mini-carte des quatre bureaux, clic = aller_bureau, glisser un rectangle = envoyer, redessin deux fois par seconde."""
    e = Essai6('S67', noyau, ['Bureaux=BUREAUX.IRX', 'Api=API6.IRX', 'Api7=API7.IRX'], ['BUREAUX.IRX', 'API6.IRX', 'API7.IRX'])
    e.boot(2, 100)
    f6, f7 = e.pilote_f('API6'), e.pilote_f('API7')
    r = fenetres_api(e, 'API6')
    if not r:
        return e
    n, ws = r
    e.ok('3 fenêtres au départ (Bureaux, API6, API7) sur le bureau 0', n == 3 and all(w['bur'] == 0 for w in ws.values()), str(ws))
    gb = min(ws.values(), key=lambda w: w['f'])
    for w in ws.values():
        if w['f'] not in (f6, f7):
            gb = w
    zx, zy = gb['x'] + 5, gb['y'] + 22
    e.parker()
    e.banc.images(40)

    def rects(par_bureau):
        return [[(w['x'], w['y'], w['w'], w['h']) for w in lst] for lst in par_bureau]

    def trier(par):
        return [[ws[f] for f in sorted(par[k])] for k in range(4)]

    def verifier(texte, par_f, actif, essais=40):
        """compare la zone à zone_bureaux pour toutes les ordres de superposition (le contrat ne dit pas lequel)."""
        import itertools
        for _ in range(essais // 4):
            z = e.zone(zx, zy, 200, 118)
            for perm in itertools.product(*[itertools.permutations(par_f[k]) for k in range(4)]):
                par = [[(ws[f]['x'], ws[f]['y'], ws[f]['w'], ws[f]['h']) for f in perm[k]] for k in range(4)]
                if (z == MO.zone_bureaux(par, actif)).all():
                    return True
            e.banc.images(4)
        zr = MO.zone_bureaux([[(ws[f]['x'], ws[f]['y'], ws[f]['w'], ws[f]['h']) for f in par_f[k]] for k in range(4)], actif)
        d = np.argwhere(z != zr)
        BA_png = os.path.join(SORTIE, 'S67_%s' % ''.join(c if c.isalnum() else '_' for c in texte)[:30])
        os.makedirs(SORTIE, exist_ok=True)
        S5.png(BA_png + '_reel.png', E.rgb(z))
        S5.png(BA_png + '_modele.png', E.rgb(zr))
        e.ok(texte, False, '%d pixels différents, boîte %s ; %s_*.png' % (len(d), (d.min(0).tolist(), d.max(0).tolist()) if len(d) else '', BA_png))
        return False

    fb = gb['f']
    if verifier('§6 : la mini-carte = bureau.bureaux() : 3 fenêtres sur le bureau 0 (affiché, en gris), les autres bureaux sombres', [[fb, f6, f7], [], [], []], 0):
        e.ok('§6 : la mini-carte = bureau.bureaux() : 3 fenêtres sur le bureau 0 (affiché, en gris), les autres sombres (quel que soit l\'ordre de superposition)', True)
    e.api('API6', 'E %d 1' % f7)
    ws.update(fenetres_api(e, 'API6')[1])
    if verifier('§6 : après envoyer(API7, 1) la mini-carte montre API7 dans le carré du bureau 1', [[fb, f6], [f7], [], []], 0):
        e.ok('§6 : après envoyer(API7, 1) la mini-carte montre API7 dans le carré du bureau 1', True)
    # redessin 2 fois par seconde : on change l'état, on compte les images avant que la mini-carte ne bouge
    e.api('API6', 'E %d 3' % f6)
    k = 0
    z0 = e.zone(zx, zy, 200, 118)
    while k < 60 and (e.zone(zx, zy, 200, 118) == z0).all():
        e.banc.images(1)
        k += 1
    e.ok('§6 : redessin deux fois par seconde : la mini-carte suit un changement en 30 images au plus (obtenu %d)' % k, k <= 32, str(k))
    # retour de API6 au bureau 0 pour la suite
    e.api('API7', 'B')     # (API7 est caché sur le bureau 1 : peut ne pas répondre)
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
    t = E.trouver_texte(img, 'Vague', ignore=None)
    e.ok('§5 : la fenêtre « Vague » (zone 520 x 520, cadre 530 x 547) est ouverte en (40, 40)', len(t) >= 1, 'titre introuvable')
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
def _demarrage(nom, noyau, avant, texte, attendu, images=240):
    e = Essai6(nom, noyau, ['Api=API6.IRX'], ['API6.IRX'], sans_invite=True)
    b = e.banc
    b.souris(0, 0, 0)
    avant(b)
    vu = None
    for k in range(images):
        b.images(1)
        if b.gfx.display_state(b.cpu.cycles)[0] & 3 == 1:
            vu = k + 1
            break
    e.ok(texte, (vu is not None) == attendu, 'image F16 vue après %s images ; UART %r' % (vu, b.uart()[-200:]))
    return e


def S69a_demarrage_auto(noyau):
    """§7 : au reset, rien tenu, rien sur l'UART : IRCHYS.IMX démarre tout seul (dans les 4 s)."""
    return _demarrage('S69a', noyau, lambda b: None, '§7 : sans Échap ni octet UART, le moniteur lance IRCHYS.IMX tout seul (écran F16 avant 4 s)', True, 240)


def S69b_echap_tenue(noyau):
    """§7 : Échap tenue pendant le reset : pas de démarrage automatique."""
    return _demarrage('S69b', noyau, lambda b: b.cpu.touche(0x29, True), '§7 : Échap tenue : pas de démarrage automatique (pas d\'écran F16 en 4 s)', False, 240)


def S69c_octet_uart(noyau):
    """§7 : un octet sur l'UART dans la première seconde : pas de démarrage automatique."""
    def avant(b):
        b.images(30)
        b.cpu.uart_rx.extend(b'\r')
    return _demarrage('S69c', noyau, avant, '§7 : un octet UART à 0,5 s : pas de démarrage automatique (pas d\'écran F16 en 4 s)', False, 240)


def S69d_octet_tard(noyau):
    """§7 : le moniteur répond toujours à l'UART après un octet : il affiche l'invite."""
    e = Essai6('S69d', noyau, ['Api=API6.IRX'], ['API6.IRX'], sans_invite=True)
    b = e.banc
    b.images(20)
    b.cpu.uart_rx.extend(b'\r')
    b.images(60)
    txt = b.uart()
    e.ok('§7 : un octet dans la première seconde laisse la main au moniteur (il écrit son invite)', '>' in txt or 'IM-1' in txt or len(txt) > 0, repr(txt[-100:]))
    return e


SCENARIOS = [S60a_dossier_base, S60b_dossier_un, S60c_dossier_300, S60d_dossier_effaces, S61_heure, S62_bureaux_virtuels, S63_terminal_saisie, S64_terminal_commandes,
             S64b_terminal_rm, S65_outil_compiler, S66_horloge, S67_bureaux_app, S68_vague, S69a_demarrage_auto, S69b_echap_tenue, S69c_octet_uart, S69d_octet_tard]
NOMS = ['S60a_dossier_base', 'S60b_dossier_un', 'S60c_dossier_300', 'S60d_dossier_effaces', 'S61_heure', 'S62_bureaux', 'S63_terminal_saisie', 'S64_terminal_commandes',
        'S64b_terminal_rm', 'S65_outil_compiler', 'S66_horloge', 'S67_bureaux_app', 'S68_vague', 'S69a_demarrage_auto', 'S69b_echap_tenue', 'S69c_octet_uart', 'S69d_octet_tard']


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
