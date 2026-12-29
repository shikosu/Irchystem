#!/usr/bin/env python3
"""scenarios_jeux.py : la calculatrice, le casse-briques, le serpent et le démineur (rapport 32), dans l'émulateur avec le vrai noyau.

    python3 scenarios_jeux.py --noyau /chemin/IRCHYS.IMX [--apps DIR] [--liste] [--graine N] [J01 J02 ...]

Le banc est écrit d'après le rapport 32, le rapport 05 §6 à §8 et le seul commentaire de tête de chaque programme, sans lire le code. Il n'agit que par la
souris et le clavier, et ne juge que ce qu'il lit à l'écran (l'image de la carte, pixel à pixel) et sur l'UART. Un programme d'essai, LANCEUR.IRX, lance les
autres avec des arguments (lancer_avec) sur ordre reçu par l'UART : c'est ainsi que la graine est fixée."""
import argparse
import math
import os
import random
import subprocess
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
import banc as BA       # noqa: E402
import numpy as np      # noqa: E402

GEN = os.path.join(IRCH, 'build', 'jeux')
APPS = os.path.join(IRCH, 'build', 'os')
GRAINE = None


def c565(r, v, b):
    return (r >> 3) << 11 | (v >> 2) << 5 | b >> 3


NOIR, BLANC, GRIS, SOMBRE, BLEU = 0, 0xFFFF, 0xCE79, 0x6B6D, 0x29FB
HID = dict(entree=0x28, echap=0x29, retour=0x2A, espace=0x2C, suppr=0x4C, droite=0x4F, gauche=0x50, bas=0x51, haut=0x52,
           f2=0x3B, f3=0x3C, f4=0x3D, f6=0x3F, f7=0x40, f8=0x41, f9=0x42)
POLICE = None
GLYPHES = {}


def police():
    global POLICE
    if POLICE is None:
        POLICE = {}
        octets = []
        for l in open(os.path.join(BA.IM1, 'font_ref.hex')):
            l = l.split(';')[0].split('//')[0].strip()
            octets += [int(x, 16) & 255 for x in l.split() if not x.startswith('@')]
        assert len(octets) >= 4096, 'font_ref.hex : %d octets' % len(octets)
        for code in range(256):
            m = np.array([[bool(octets[code * 16 + y] >> (7 - x) & 1) for x in range(8)] for y in range(16)])
            POLICE[chr(code)] = m
            if 32 <= code < 127 or code >= 160:
                GLYPHES.setdefault(np.packbits(m).tobytes(), chr(code))
    return POLICE


def glyphe(z, x, y, encre=None):
    """Le caractère de la case 8 x 16 en (x, y) de z ; l'encre est `encre`, ou tout ce qui n'est pas la couleur du coin (0, 0)."""
    police()
    r = z[y:y + 16, x:x + 8]
    if r.shape != (16, 8):
        return None
    m = (r == encre) if encre is not None else (r != r[0, 0])
    return GLYPHES.get(np.packbits(m).tobytes(), '?')


def lire_droite(z, fin, y, encre=None, maxi=48):
    """Le texte dont le dernier caractère finit à la colonne `fin` (exclue)."""
    s, x = '', fin - 8
    while x >= 0 and len(s) < maxi:
        c = glyphe(z, x, y, encre)
        if c == ' ':
            break
        s, x = c + s, x - 8
    return s


def lire_gauche(z, x, y, encre=None, maxi=48):
    s = ''
    while x + 8 <= z.shape[1] and len(s) < maxi:
        c = glyphe(z, x, y, encre)
        if c == ' ' and (x + 16 > z.shape[1] or glyphe(z, x + 8, y, encre) == ' '):
            break
        s, x = s + c, x + 8
    return s.rstrip()


def masque_texte(s):
    p = police()
    return np.concatenate([p[c] for c in s], axis=1)


def message(z, texte, y, encre=BLANC):
    """Vrai si `texte` est écrit, centré, en y : l'encre aux pixels des glyphes, et nulle part ailleurs dans sa boîte."""
    m = masque_texte(texte)
    x = (z.shape[1] - m.shape[1]) // 2
    return bool(((z[y:y + 16, x:x + m.shape[1]] == encre) == m).all())


# ======================================================================================================
#  Le lanceur et la session
# ======================================================================================================
LANCEUR = r"""#include "irx.h"
#include "im1.h"
char l[96];
void uc(int c) { while (!(UART_STATUS & 2)) ; UART_DATA = c; }
void us(char *s) { while (*s) uc(*s++); }
void un(int n) { if (n < 0) { uc('-'); n = 0 - n; } if (n >= 10) un(n / 10); uc('0' + n % 10); }
int main() {
    struct evt e; int f, n, c, i, r;
    n = 0;
    f = fenetre("Lanceur", 60, 20);
    placer(f, 1200, 680);
    effacer(f, GRIS); montrer(f);
    images(f, 1);
    us("@L PRET\n");
    while (1) {
        evenement(f, &e);
        if (e.type != IMAGE) continue;
        while (UART_STATUS & 1) {
            c = UART_DATA & 255;
            if (c != 13) { if (n < 90) l[n++] = c; continue; }
            l[n] = 0; n = 0;
            for (i = 0; l[i] && l[i] != ' '; i++) ;
            if (l[i]) l[i++] = 0;
            r = lancer_avec(l, l + i, 0);
            us("@L OK "); un(r); uc(10);
        }
    }
}
"""


def lanceur():
    os.makedirs(GEN, exist_ok=True)
    c, s, irx = (os.path.join(GEN, 'lanceur' + x) for x in ('.c', '.s', '.IRX'))
    if not os.path.exists(c) or open(c).read() != LANCEUR or not os.path.exists(irx):
        open(c, 'w').write(LANCEUR)
        for cmd in ([os.path.join(IRCH, 'build', 'cc.mac'), '-t', '0xC000', '-d', '0xA000', '-s', 'irx0.s', '-I', 'lib', '-o', s, c],
                    [os.path.join(IRCH, 'build', 'as.mac'), '-s', '-I', 'lib', s, irx]):
            r = subprocess.run(cmd, cwd=IRCH, capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError('lanceur : ' + r.stdout + r.stderr)
    return irx


class Fen:
    def __init__(self, x, y, l, h):
        self.x, self.y, self.l, self.h = x, y, l, h       # coin du CADRE ; zone utile l x h

    @property
    def zx(self):
        return self.x + 5

    @property
    def zy(self):
        return self.y + 22


TAILLES = dict(calc=(396, 248), briques=(480, 400), serpent=(480, 344), m1=(216, 248), m2=(384, 416), m3=(720, 416))


class Session:
    calme = 2                                             # images entre l'arrivée du pointeur et l'appui : lus dans le même relevé, l'appui serait placé à la position
                                                          # d'avant (rapport 05 §8) ; une main s'arrête aussi avant de cliquer

    def __init__(self, nom, noyau, extra=()):
        self.nom, self.res, self.notes, self.t0 = nom, [], [], time.time()
        fich = {'LANCEUR.IRX': lanceur()}
        for a in ('CALC', 'BRIQUES', 'SERPENT', 'MINES') + tuple(extra):
            fich[a + '.IRX'] = os.path.join(APPS, a + '.IRX')
        if 'TERMINAL' in extra:
            fich['TERMINAL.BK2'] = os.path.join(APPS, 'TERMINAL.BK2')      # sa deuxième banque de code (rapport 16)
        self.b = BA.Banc(noyau, fich, ['LANCEUR.IRX'], nom=nom)
        self.b.souris(0, 0, 0)
        self.b.images(1)
        self.b.demarrer(max_images=900)
        for _ in range(300):
            if '@L PRET' in self.b.uart():
                break
            self.b.images(2)
        self.b.images(20)
        self.px, self.py, self.bt = 640, 360, 0
        self.cascade = (64, 64)                           # le lanceur a pris la première place (40, 40)
        self.flat = np.ctypeslib.as_array(self.b.gfx._flat)
        self.uart_depart = self.b.uart()
        self.ok('le noyau démarre et le lanceur ouvre sa fenêtre', '@L PRET' in self.uart_depart, self.uart_depart[-300:])

    # ---- jugements ----
    def ok(self, texte, cond, detail=''):
        self.res.append((bool(cond), texte, detail))
        if not cond or not getattr(self, 'muet', False):
            print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> ' + str(detail)[:900]), flush=True)
        return bool(cond)

    def note(self, t):
        self.notes.append(t)
        print('   NOTE  ' + t)

    def fin(self):
        u = self.b.uart()[len(self.uart_depart):]
        autres = [x for x in u.split('\n') if x.strip() and not x.startswith('@L ') and 'LANCEUR.IRX' not in x]
        self.ok('aucun message sur l\'UART (hors ceux du lanceur)', not autres, autres[:5])
        try:
            os.remove(self.b.img)
        except OSError:
            pass
        ok = sum(1 for r in self.res if r[0])
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, ok, len(self.res), time.time() - self.t0))

    # ---- temps et écran ----
    def images(self, n=1):
        self.b.images(n)

    def ecran(self):
        """L'image affichée, RGB565 (720 x 1280), lue dans la mémoire de la carte (une vue, sans copie)."""
        g = self.b.gfx
        g._engine(self.b.cpu.cycles)
        base, w, h, x2 = g.f16_surface(self.b.cpu.cycles)
        assert (w, h, x2) == (1280, 720, 0), (w, h, x2)
        return self.flat[base:base + w * h].reshape(h, w)

    def zone(self, f):
        return self.ecran()[f.zy:f.zy + f.h, f.zx:f.zx + f.l].copy()

    def pixels_dessines(self):
        self.b.gfx._engine(self.b.cpu.cycles)
        return self.b.gfx.model.compteurs['pix']

    def repos(self, texte, n=120):
        """Rien ne se redessine pendant n images."""
        self.images(10)
        a = self.pixels_dessines()
        self.images(n)
        d = self.pixels_dessines() - a
        return self.ok('au repos, rien ne se redessine pendant %d images : %s' % (n, texte), d == 0, '%d mots de pixels écrits' % d)

    # ---- clavier ----
    def tape(self, hid, maj=False, altgr=False):
        """Une touche : enfoncée une image, relâchée une image."""
        cpu = self.b.cpu
        mods = ([0xE1] if maj else []) + ([0xE6] if altgr else [])
        for m in mods:
            cpu.touche(m, True)
        cpu.touche(hid, True)
        self.images(1)
        cpu.touche(hid, False)
        for m in mods:
            cpu.touche(m, False)
        self.images(1)

    def car(self, c):
        h, maj = BA.hid_caractere(c)
        self.tape(h, maj)

    def t(self, nom, attendre=2):
        self.tape(HID[nom])
        self.images(attendre)

    # ---- souris ----
    def vers(self, x, y):
        while (x, y) != (self.px, self.py):
            dx, dy = max(-127, min(127, x - self.px)), max(-127, min(127, y - self.py))
            self.b.souris(dx, dy, self.bt)
            self.px, self.py = self.px + dx, self.py + dy
            self.images(1)

    def bouton(self, b):
        self.bt = b
        self.b.souris(0, 0, b)
        self.images(1)

    def clic(self, x, y, b=1, attendre=2):
        self.vers(x, y)
        self.images(self.calme)                           # programmes lourds ouverts : laisser le noyau relever le geste (§8)
        self.bouton(b)
        self.bouton(0)
        self.images(attendre)

    def dans(self, f, x, y, b=1, attendre=2):
        self.clic(f.zx + x, f.zy + y, b, attendre)

    # ---- fenêtres ----
    def place_neuve(self, l, h):
        """La cascade du §7 : la place de la prochaine fenêtre créée."""
        lc, hc = (l + 11) & ~1, h + 27
        x, y = self.cascade
        if x + lc > 1280 or y + hc > 720:
            x, y = 40, 40
        self.cascade = (x + 24, y + 24)
        return Fen(x, y, l, h)

    def lancer(self, ligne, taille=None, attendre=30):
        n = self.b.uart().count('@L OK')
        self.b.cpu.uart_rx.extend(ligne.encode('latin-1') + b'\r')
        for _ in range(300):
            self.images(2)
            if self.b.uart().count('@L OK') > n and self.b.uart().endswith('\n'):
                break
        rep = [x for x in self.b.uart().split('\n') if x.startswith('@L OK')]
        assert len(rep) > n and int(rep[-1].split()[2]) >= 0, 'lancement de %r : %r' % (ligne, rep[-1:])
        self.images(attendre)
        return self.place_neuve(*TAILLES[taille]) if taille else None

    def poser(self, f, x, y):
        """Glisse la fenêtre par sa barre jusqu'en (x, y) (elle passe devant et devient active)."""
        self.vers(f.x + 60, f.y + 11)
        self.images(self.calme)
        self.bouton(1)
        self.images(self.calme)
        self.vers(x + 60, y + 11)
        self.images(2)
        self.bouton(0)
        self.images(6)
        f.x, f.y = x, y
        self.ranger()

    def ranger(self):
        """Le pointeur hors des fenêtres, pour qu'il ne cache rien à la lecture de l'écran."""
        self.vers(1270, 500)
        self.images(2)

    def activer(self, f):
        self.clic(f.x + 60, f.y + 11, attendre=6)
        self.ranger()

    def ailleurs(self):
        """Le clavier va au lanceur."""
        self.clic(1200 + 45, 680 + 11, attendre=8)

    def presente(self, f, titre_attendu=True):
        """La zone utile de f est entourée de son trait noir."""
        e = self.ecran()
        return bool((e[f.zy - 1, f.zx:f.zx + f.l] == NOIR).all() and (e[f.zy:f.zy + f.h, f.zx - 1] == NOIR).all())

    def fermer_menu(self, f):
        """Le menu de la fenêtre (bouton en (8, 5) du cadre), puis sa seconde ligne, « Fermer » (menu en (8, 18), lignes de 18 px)."""
        self.clic(f.x + 14, f.y + 11, attendre=8)
        self.clic(f.x + 8 + 40, f.y + 18 + 31, attendre=20)


# ======================================================================================================
#  La calculatrice : le modèle
# ======================================================================================================
MINI, MAXI = -(1 << 31), (1 << 31) - 1
BINAIRES = ('+', '-', '*', '/', '%', '&', '|', '^', '<<', '>>')
NOM_BASE = {10: 'DEC', 16: 'HEX', 2: 'BIN'}


def s32(u):
    u &= 0xFFFFFFFF
    return u - (1 << 32) if u > MAXI else u


def quotient(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def operation(a, op, b):
    """Le résultat, ou None pour « Erreur »."""
    if op in ('+', '-', '*'):
        r = a + b if op == '+' else a - b if op == '-' else a * b
    elif op == '/':
        if b == 0:
            return None
        r = quotient(a, b)
    elif op == '%':
        if b == 0:
            return None
        r = a - b * quotient(a, b)
    elif op == '&':
        r = a & b
    elif op == '|':
        r = a | b
    elif op == '^':
        r = a ^ b
    else:
        if b < 0:
            return None
        if op == '<<':
            return 0 if b >= 32 else s32(a << b)
        return a >> min(b, 31)
    return r if MINI <= r <= MAXI else None


class Calculette:
    """Le modèle. `interdit` : les gestes dont le contrat et l'en-tête ne fixent pas l'effet dans l'état présent (le banc ne les tire pas)."""

    def __init__(self):
        self.base, self.mem, self.err = 10, 0, False
        self.efface()

    def efface(self):
        self.val, self.acc, self.op, self.der = 0, 0, None, None
        self.saisie, self.operande, self.err = False, False, False
        self.interdit, self.prec = set(), None

    def affiche(self):
        if self.err:
            return 'Erreur'
        if self.base == 10:
            return str(self.val)
        u = self.val & 0xFFFFFFFF
        return '%X' % u if self.base == 16 else format(u, 'b')

    def etat(self):
        return (self.affiche(), NOM_BASE[self.base], bool(self.mem), {None: '', '*': '\xd7', '/': '\xf7'}.get(self.op, self.op))

    def permis(self, g):
        if g in self.interdit or ('chiffre' in self.interdit and (len(g) == 1 and g in '0123456789abcdef' or g == 'back')):
            return False
        if g == '=' and self.op is None and self.der is not None and self.prec != '=':
            return False
        return True

    def presse(self, g):
        interdit, self.interdit = self.interdit, set()
        self._presse(g)
        if g in ('DEC', 'HEX', 'BIN') or g in ('MC',):
            self.interdit |= interdit
        self.prec = g

    def _presse(self, g):
        if g in ('DEC', 'HEX', 'BIN'):
            self.base = dict(DEC=10, HEX=16, BIN=2)[g]
            self.saisie = False
            return
        if g == 'MC':
            self.mem = 0
            return
        if g == 'AC' or (g == 'C' and self.err):
            self.efface()
            return
        if self.err:
            return
        if len(g) == 1 and g in '0123456789abcdef':
            d = int(g, 16)
            if d >= self.base:
                return
            if not self.saisie:
                self.val, self.saisie = d, True
            elif self.base == 10:
                n = self.val * 10 + (-d if self.val < 0 else d)
                if MINI <= n <= MAXI:
                    self.val = n
            else:
                u = (self.val & 0xFFFFFFFF) * self.base + d
                if u <= 0xFFFFFFFF:
                    self.val = s32(u)
            self.operande = True
        elif g == 'back':
            if self.saisie:
                neg = self.val < 0
                self.val = quotient(self.val, 10) if self.base == 10 else s32((self.val & 0xFFFFFFFF) // self.base)
                if neg and self.val == 0:
                    self.interdit = {'chiffre'}
        elif g == 'C':
            self.val, self.saisie = 0, False
            self.interdit = set(BINAIRES) | ({'='} if self.op is None else set())
        elif g in BINAIRES:
            if self.op is not None and self.operande:
                r = operation(self.acc, self.op, self.val)
                if r is None:
                    self.err = True
                    return
                self.val = self.acc = r
            elif self.op is None:
                self.acc = self.val
            self.op, self.operande, self.saisie, self.der = g, False, False, None
        elif g == '=':
            if self.op is not None:
                b = self.val
                r = operation(self.acc, self.op, b)
                self.der, self.op = (self.op, b), None
            elif self.der is not None:
                r = operation(self.val, *self.der)
            else:
                return
            self.saisie = False
            if r is None:
                self.err = True
            else:
                self.val = r
        elif g == '~':
            self.val = ~self.val
            self.operande, self.saisie = True, False
            self.interdit = {'chiffre'}
        elif g == 'neg':
            if self.val == MINI:
                self.err = True
                return
            zero = self.val == 0
            self.val = -self.val
            self.operande = True
            if not self.saisie or zero:
                self.interdit = {'chiffre'}
        elif g == 'M+':
            r = self.mem + self.val
            if not MINI <= r <= MAXI:
                self.err = True
                return
            self.mem, self.operande, self.saisie = r, True, False
            self.interdit = {'chiffre'}
        elif g == 'MR':
            self.val, self.operande, self.saisie = self.mem, True, False


BORDS = [0, 1, 2, 3, 7, 8, 10, 15, 16, 31, 32, 33, 100, 255, 46340, 46341, 65535, 65536, MAXI, MAXI - 1, MINI, MINI + 1, -1, -2, -10, -46341, 0x55555555, -0x55555556,
         1073741824, -1073741824, 1000000000]


def saisir(m, v):
    """Les gestes qui saisissent le nombre v dans la base courante."""
    if m.base != 10:
        u = v & 0xFFFFFFFF
        return list(('%x' % u) if m.base == 16 else format(u, 'b'))
    if v >= 0:
        return list(str(v))
    s = str(-v)
    if v == MINI:
        return list(s[:-1]) + ['neg', s[-1]]
    return list(s) + ['neg']


def calcul_au_hasard(rng, m):
    """Les gestes d'un calcul, tirés contre une copie du modèle (les gestes sans effet défini sont écartés)."""
    c = Calculette()
    c.__dict__.update(m.__dict__)
    c.interdit = set(m.interdit)
    out = []

    def p(g):
        if c.permis(g):
            c.presse(g)
            out.append(g)

    def nombre():
        r = rng.random()
        v = rng.choice(BORDS) if r < 0.45 else rng.randrange(0, 40) if r < 0.65 else rng.randrange(MINI, MAXI + 1) if r < 0.82 else rng.randrange(-70000, 70000)
        if c.base == 2 and rng.random() < 0.7:
            v = rng.randrange(0, 512)
        for g in saisir(c, v):
            p(g)

    if c.err:
        p(rng.choice(('C', 'AC')))
    elif rng.random() < 0.7:
        p('AC')
    if rng.random() < 0.25:
        p(rng.choice(('DEC', 'HEX', 'BIN', 'DEC', 'HEX')))
    nombre()
    for _ in range(rng.choice((1, 1, 1, 2, 3))):
        if rng.random() < 0.12:
            p(rng.choice(('~', 'neg', 'back', 'back', 'M+', 'MR', 'MC', 'HEX', 'DEC', 'BIN', 'C')))
        op = rng.choice(BINAIRES)
        p(op)
        if rng.random() < 0.08:
            p(rng.choice(BINAIRES))
        r = rng.random()
        if r < 0.05:
            pass                                          # « 2 + = »
        elif r < 0.12:
            p(rng.choice(('MR', '~', 'neg')))
        elif op in ('<<', '>>'):
            for g in saisir(c, rng.choice((0, 1, 2, 4, 15, 30, 31, 32, 33, 64, -1, 7))):
                p(g)
        else:
            nombre()
        if rng.random() < 0.15:
            p(rng.choice(('back', 'C', 'DEC', 'HEX', 'BIN', 'M+', 'MC')))
            if rng.random() < 0.5:
                nombre()
        if rng.random() < 0.08:
            p(rng.choice('abcdef' if c.base == 10 else '23456789abcdef' if c.base == 2 else '0'))
    p('=')
    for _ in range(rng.choice((0, 0, 0, 1, 2, 4))):
        p('=')
    return out


GRILLE = [['DEC', 'HEX', 'BIN', 'MC', 'MR', 'M+', 'C', 'AC'], ['a', 'b', '&', '7', '8', '9', '/', '%'], ['c', 'd', '|', '4', '5', '6', '*', '<<'],
          ['e', 'f', '^', '1', '2', '3', '-', '>>'], ['~', 'neg', 'back', '0', '=', '=', '+', '+']]


def centre(g):
    for r, ligne in enumerate(GRILLE):
        if g in ligne:
            c = ligne.index(g)
            larg = 92 if ligne.count(g) == 2 else 44
            return 8 + 48 * c + larg // 2, 64 + 36 * r + 16
    raise KeyError(g)


class Calc:
    def __init__(self, s, f):
        self.s, self.f, self.m, self.hist = s, f, Calculette(), []

    def lu(self):
        z = self.s.zone(self.f)
        nombre = lire_droite(z, 380, 34)
        base = lire_gauche(z, 16, 12, maxi=3)
        mem = glyphe(z, 56, 12) == 'M'
        op = ''.join(glyphe(z, 80 + 8 * i, 12) for i in range(3)).strip()
        return (nombre, base, mem, op)

    def clic(self, g):
        x, y = centre(g)
        self.s.dans(self.f, x, y, attendre=0)

    def clavier(self, g, rng=None):
        s = self.s
        noms = {'back': 'retour', 'C': 'suppr', 'DEC': 'f2', 'HEX': 'f3', 'BIN': 'f4', 'M+': 'f6', 'MR': 'f7', 'MC': 'f8', 'neg': 'f9'}
        if g in noms:
            s.tape(HID[noms[g]])
        elif g == 'AC':
            s.tape(HID['suppr'], maj=True)
        elif g == '|':
            s.tape(0x23, altgr=True)                      # AltGr + 6 : « | » sur un clavier AZERTY
        elif g == '~':
            s.tape(0x1F, altgr=True)                      # AltGr + 2 : « ~ »
        elif g == '=' and rng and rng.random() < 0.4:
            s.tape(HID['entree'])
        elif g == '>>':
            s.tape(0x64, maj=True)                        # Maj + la touche « < > »
        elif g == '*' and rng and rng.random() < 0.4:
            s.car('x')
        else:
            s.car('<' if g == '<<' else g)

    def fais(self, gestes, clavier, rng=None):
        for g in gestes:
            if clavier and g not in ('|', '~'):
                self.clavier(g, rng)
            else:
                self.clic(g)
            self.m.presse(g)
            self.hist.append(g)
        self.s.images(4)

    def juge(self, texte):
        a, o = self.m.etat(), self.lu()
        if self.m.err:                                    # sur « Erreur », rien ne dit si l'opération en attente reste écrite
            a, o = a[:3], o[:3]
        ok = a == o
        self.s.ok(texte, ok, 'attendu (nombre, base, M, op) %s, lu %s ; derniers gestes : %s' % (a, o, ' '.join(self.hist[-40:])))
        if not ok:                                        # repartir d'un état connu
            for g in ('AC', 'MC', 'DEC'):
                self.clic(g)
                self.m.presse(g)
            self.s.images(6)
            self.hist = []
        return ok


def calculs(noyau, nom, n, clavier, graine):
    s = Session(nom, noyau)
    f = s.lancer('calc.irx', 'calc')
    c = Calc(s, f)
    c.juge('au départ : 0 en décimal')
    rng = random.Random(GRAINE if GRAINE is not None else graine)
    s.muet = True
    faux, erreurs, bases = 0, 0, {10: 0, 16: 0, 2: 0}
    for i in range(n):
        g = calcul_au_hasard(rng, c.m)
        c.fais(g, clavier, rng)
        erreurs += c.m.err
        bases[c.m.base] += 1
        if not c.juge('calcul %d (%s) : %s' % (i + 1, NOM_BASE[c.m.base], ' '.join(g))):
            faux += 1
            if faux >= 5:
                break
    s.muet = False
    s.ok('%d calculs %s joués (DEC %d, HEX %d, BIN %d ; %d finis sur « Erreur »)' % (i + 1, 'au clavier' if clavier else 'à la souris', bases[10], bases[16], bases[2], erreurs),
         i + 1 == n, 'arrêté après 5 écarts')
    return s


def J01_calc_clavier(noyau):
    """Calculatrice : des centaines de calculs au clavier dans les trois bases, contre le modèle."""
    return calculs(noyau, 'J01', 450, True, 3201)


def J02_calc_souris(noyau):
    """Calculatrice : des centaines de calculs à la souris dans les trois bases, contre le modèle."""
    return calculs(noyau, 'J02', 300, False, 3202)


def visage(z, g):
    """(couleur de face, couleur du texte) de la touche g."""
    x, y = centre(g)
    larg = 92 if g in ('=', '+') else 44
    r = z[y - 15:y + 15, x - larg // 2 + 2:x + larg // 2 - 2]
    cols, nb = np.unique(r, return_counts=True)
    face = int(cols[nb.argmax()])
    autres = [int(k) for k in cols if k != face]
    return face, autres[0] if len(autres) == 1 else tuple(autres)


def J03_calc_cas(noyau):
    """Calculatrice : bords de 32 bits, erreurs, = répété, mémoire, saisie refusée, touches grisées, aspect, repos, Fermer."""
    s = Session('J03', noyau)
    f = s.lancer('calc.irx', 'calc')
    c = Calc(s, f)
    s.repos('calculatrice qui attend')
    chiffres = '0123456789abcdef'
    for base in (10, 16, 2):
        c.fais([NOM_BASE[base]], False)
        s.vers(1270, 20)                                  # le pointeur hors de la fenêtre
        s.images(4)
        z = s.zone(f)
        faux = []
        for r, ligne in enumerate(GRILLE):
            for g in dict.fromkeys(ligne):
                face, encre = visage(z, g)
                gris = g in chiffres and int(g, 16) >= base
                if gris:
                    voulu = (GRIS, SOMBRE)
                elif g == NOM_BASE[base]:
                    voulu = (BLEU, BLANC)
                elif g in ('C', 'AC'):
                    voulu = (GRIS, c565(200, 0, 0))
                elif g in chiffres:
                    voulu = (BLANC, NOIR)
                else:
                    voulu = (GRIS, NOIR)
                if (face, encre) != voulu:
                    faux.append((g, (face, encre), voulu))
        s.ok('aspect des 38 touches en %s : faces et textes (grisées comprises)' % NOM_BASE[base], not faux, faux[:6])
    # touches grisées : sans effet, à la souris et au clavier, hors saisie et pendant une saisie
    for base, prem in ((10, '42'), (2, '101')):
        for clavier in (False, True):
            c.fais(['AC', NOM_BASE[base]] + list(prem), clavier)
            c.fais([g for g in chiffres if int(g, 16) >= base], clavier)
            c.juge('touches grisées sans effet en %s (%s)' % (NOM_BASE[base], 'clavier' if clavier else 'souris'))
    for clavier in (False, True):
        h = 'clavier' if clavier else 'souris'

        def cas(texte, gestes):
            c.fais(['AC', 'MC', 'DEC'] + gestes, clavier)
            c.juge('%s (%s) : %s' % (texte, h, ' '.join(gestes)))

        d = lambda t: list(t)
        cas('ordre des touches : 2 + 3 x 4 = 20', d('2') + ['+'] + d('3') + ['*'] + d('4') + ['='])
        cas('= répété', d('2') + ['+'] + d('3') + ['=', '=', '=', '='])
        cas('« 2 + = » donne 4, puis 6', d('2') + ['+', '=', '='])
        cas('opération remplacée', d('9') + ['+', '-'] + d('4') + ['='])
        cas('dépassement +', d('2147483647') + ['+'] + d('1') + ['='])
        cas('après « Erreur », les touches n\'agissent plus', ['+'] + d('5') + ['=', '~', 'neg', 'M+', 'MR', 'back'])
        c.fais(['C'], clavier)
        c.juge('C efface l\'erreur (%s)' % h)
        cas('dépassement x', d('65536') + ['*'] + d('32768') + ['='])
        cas('juste sous le bord x', d('65536') + ['*'] + d('32767') + ['='])
        cas('-2147483648 saisi', d('214748364') + ['neg', '8'])
        cas('neuvième chiffre refusé', d('2147483648'))
        cas('onze chiffres refusés', d('99999999999'))
        cas('-2147483648 / -1 = Erreur', d('214748364') + ['neg', '8', '/'] + d('1') + ['neg', '='])
        cas('-2147483648 % -1 = 0', d('214748364') + ['neg', '8', '%'] + d('1') + ['neg', '='])
        cas('± de -2147483648', d('214748364') + ['neg', '8', 'neg'])
        cas('division par zéro', d('5') + ['/'] + d('0') + ['='])
        cas('reste par zéro', d('5') + ['%'] + d('0') + ['='])
        cas('quotient vers zéro', d('7') + ['neg', '/'] + d('2') + ['='])
        cas('reste : signe du dividende', d('7') + ['neg', '%'] + d('2') + ['='])
        cas('reste : diviseur négatif', d('7') + ['%'] + d('2') + ['neg', '='])
        cas('>> arithmétique', d('8') + ['neg', '>>'] + d('1') + ['='])
        cas('<< 31', d('1') + ['<<'] + d('31') + ['='])
        cas('<< 32', d('5') + ['<<'] + d('32') + ['='])
        cas('>> 40 d\'un négatif', d('5') + ['neg', '>>'] + d('40') + ['='])
        cas('décalage négatif', d('5') + ['<<'] + d('1') + ['neg', '='])
        cas('~ 0', ['~'])
        cas('et, ou, ou exclusif', d('12') + ['&'] + d('10') + ['|'] + d('1') + ['^'] + d('255') + ['='])
        cas('effacer le dernier chiffre', d('1234') + ['back', 'back'])
        cas('<- après un résultat : sans effet', d('12') + ['+'] + d('3') + ['=', 'back'])
        cas('C garde l\'opération', d('9') + ['+'] + d('5') + ['C'] + d('2') + ['='])
        cas('mémoire', d('40') + ['M+', 'AC'] + d('2') + ['M+', 'AC', 'MR'])
        cas('AC garde la mémoire', d('7') + ['M+', 'AC'])
        cas('M+ qui dépasse : mémoire intacte', d('2147483647') + ['M+', 'AC'] + d('1') + ['M+'])
        c.fais(['AC', 'MR'], clavier)
        c.juge('la mémoire n\'a pas changé (%s)' % h)
        cas('MC pendant « Erreur »', d('5') + ['M+', '/'] + d('0') + ['=', 'MC'])
        cas('base pendant « Erreur »', d('5') + ['/'] + d('0') + ['=', 'HEX'])
        cas('hexadécimal : FFFFFFFF vaut -1', ['HEX'] + list('ffffffff') + ['DEC'])
        cas('hexadécimal : neuvième chiffre refusé', ['HEX'] + list('123456789'))
        cas('binaire : 33e chiffre refusé', ['BIN'] + ['1'] * 33)
        cas('complément à deux en binaire', d('5') + ['neg', 'BIN'])
        cas('<- en hexadécimal sur un motif négatif', ['HEX'] + list('f0000001') + ['back'])
        cas('changer de base finit la saisie', d('12') + ['HEX'] + d('3') + ['DEC'])
        cas('changer de base garde l\'opération', d('10') + ['+', 'HEX', 'a', '=', 'DEC'])
    # le clavier pour « | » et « ~ » (documentés dans l'en-tête de calc.c)
    for g, gestes, attendu, touche in (('|', ['5'], '7', 'AltGr+6'), ('~', ['5'], '-6', 'AltGr+2')):
        c.fais(['AC', 'DEC'] + gestes, False)
        c.clavier(g)
        if g == '|':
            c.clavier('2')
            c.clavier('=')
        s.images(8)
        lu = c.lu()[0]
        s.ok('le clavier fait « %s » (%s, clavier AZERTY) : affiche %s' % (g, touche, attendu), lu == attendu,
             'affiche %s après AC DEC 5 %s%s ; aucune touche du clavier ne donne ce caractère (le moniteur et le noyau ignorent AltGr, rapport 05 §8)' % (lu, touche, ' 2 =' if g == '|' else ''))
    c.fais(['AC'], False)
    s.repos('après des calculs')
    s.ailleurs()
    s.repos('fenêtre sans le clavier')
    s.activer(f)
    s.t('echap', 10)
    s.ok('Échap quitte la calculatrice', not s.presente(f))
    f = s.lancer('calc.irx', 'calc')
    s.ok('la calculatrice se relance', s.presente(f))
    s.fermer_menu(f)
    s.ok('« Fermer » la quitte', not s.presente(f))
    return s


# ======================================================================================================
#  Le serpent
# ======================================================================================================
CORPS, TETE, FRUIT = c565(60, 190, 70), c565(190, 250, 90), c565(230, 50, 50)
DIRS = dict(haut=(0, -1), bas=(0, 1), gauche=(-1, 0), droite=(1, 0))
INV = dict(haut='bas', bas='haut', gauche='droite', droite='gauche')
M_DEBUT, M_PAUSE, M_PERDU = 'Fl\xe8ches ou Espace : commencer', 'Pause : P pour reprendre', 'Perdu ! N : nouvelle partie'


def alea(g):
    return (25173 * g + 13849) & 0xFFFF


class Serpent:
    """Le modèle : les cases (de la queue à la tête), la direction, le fruit prévu d'après la graine."""

    def __init__(self, s, f, graine):
        self.s, self.f, self.g = s, f, graine
        self.corps = [(13, 10), (14, 10), (15, 10)]
        self.dir, self.fruit, self.score = 'droite', None, 0
        self.instants = []                                # (image, score) de chaque pas
        self.image = 0

    def tirer(self):
        libres = [(c, r) for r in range(20) for c in range(30) if (c, r) not in self.corps]
        self.g = alea(self.g)
        return libres[self.g * len(libres) >> 16]

    def grille(self, z=None):
        z = self.s.zone(self.f) if z is None else z
        a = z[32:32 + 16 * 20:16, 8:480:16]
        corps = {(int(c), int(r)) for r, c in np.argwhere(a == CORPS)}
        tete = [(int(c), int(r)) for r, c in np.argwhere(a == TETE)]
        fruit = [(int(c), int(r)) for r, c in np.argwhere(a == FRUIT)]
        return corps, tete, fruit

    def attendu_image(self):
        a = np.zeros((320, 480), dtype=np.uint16)
        for i, (c, r) in enumerate(self.corps):
            a[16 * r + 1:16 * r + 15, 16 * c + 1:16 * c + 15] = TETE if i == len(self.corps) - 1 else CORPS
        if self.fruit:
            c, r = self.fruit
            a[16 * r + 3:16 * r + 13, 16 * c + 3:16 * c + 13] = FRUIT
        return a

    def pixels(self, texte):
        """La grille entière au pixel (les yeux : au plus 8 pixels noirs dans la tête), et le bandeau."""
        z = self.s.zone(self.f)
        d = np.argwhere(z[24:344] != self.attendu_image())
        c, r = self.corps[-1]
        yeux = [(y, x) for y, x in d if 16 * r + 1 <= y < 16 * r + 15 and 16 * c + 1 <= x < 16 * c + 15 and z[24 + y, x] == NOIR]
        autres = len(d) - len(yeux)
        ok = self.s.ok('%s : la grille au pixel près (tête, yeux, corps, fruit, fond)' % texte, autres == 0 and len(yeux) == 8,
                       '%d pixels faux hors des yeux (premiers %s), %d pixels d\'yeux' % (autres, d[:4].tolist(), len(yeux)))
        dx, dy = DIRS[self.dir]
        if len(yeux) == 8:
            my = sum(y for y, _ in yeux) / 8 - (16 * r + 7.5)
            mx = sum(x for _, x in yeux) / 8 - (16 * c + 7.5)
            self.s.ok('%s : les yeux sont du côté où il va (%s)' % (texte, self.dir), mx * dx + my * dy > 1, (mx, my))
        v = min(11, 1 + self.score // 5)
        lu = (lire_gauche(z, 8, 4, encre=NOIR, maxi=12), lire_gauche(z, 384, 4, encre=NOIR, maxi=12))
        self.s.ok('%s : « Score %d » et « Vitesse %d »' % (texte, self.score, v), lu == ('Score %d' % self.score, 'Vitesse %d' % v) and (z[23] == NOIR).all(), lu)
        return ok

    def pas(self, maxi=40):
        """Attend le pas suivant (la tête change de case ou un message paraît) ; rend 'pas', 'perdu' ou 'rien'."""
        ancienne = self.corps[-1]
        for _ in range(maxi):
            z = self.s.zone(self.f)
            _, tete, _ = self.grille(z)
            if tete and tete[0] != ancienne:
                self.s.images(1)
                self.image += 1
                return self.avancer(self.s.zone(self.f))
            if message(z, M_PERDU, 104):
                return 'perdu'
            self.s.images(1)
            self.image += 1
        return 'rien'

    def avancer(self, z):
        corps, tete, fruit = self.grille(z)
        c, r = self.corps[-1]
        h = tete[0]
        d = [n for n, (dx, dy) in DIRS.items() if (c + dx, r + dy) == h]
        if not d:
            self.ecart = 'tête passée de %s à %s' % (self.corps[-1], h)
            return 'faux'
        self.dir = d[0]
        mange = h == self.fruit
        if not mange:
            self.corps.pop(0)
        if h in self.corps:
            self.ecart = 'la tête est entrée dans le corps en %s sans « Perdu »' % (h,)
            return 'faux'
        self.corps.append(h)
        if mange:
            self.score += 1
            self.fruit = self.tirer()
        self.instants.append((self.image, self.score))
        attendu = (set(self.corps[:-1]), [h], [self.fruit])
        if (corps, tete, fruit) != attendu:
            self.ecart = 'après le pas vers %s : écran corps %s tête %s fruit %s ; modèle corps %s fruit %s' % (h, sorted(corps), tete, fruit, sorted(self.corps[:-1]), self.fruit)
            return 'faux'
        return 'pas'

    def commencer(self, touche):
        self.s.tape(HID[touche])
        self.image = 0
        self.fruit = self.tirer()
        self.s.images(3)
        self.image = 3
        return self.grille()

    def chemin(self):
        """La flèche à envoyer : plus court chemin vers le fruit (le corps bloque), sinon une case libre ; None : continuer."""
        tete = self.corps[-1]
        mur = set(self.corps[1:])
        vus, file = {tete: None}, [tete]
        for p in file:
            if p == self.fruit:
                break
            for n, (dx, dy) in DIRS.items():
                q = (p[0] + dx, p[1] + dy)
                if p == tete and n == INV[self.dir]:
                    continue
                if 0 <= q[0] < 30 and 0 <= q[1] < 20 and q not in mur and q not in vus:
                    vus[q] = (p, n)
                    file.append(q)
        if self.fruit in vus:
            p = self.fruit
            while vus[p][0] != tete:
                p = vus[p][0]
            n = vus[p][1]
        else:
            libres = [n for n, (dx, dy) in DIRS.items() if n != INV[self.dir] and 0 <= tete[0] + dx < 30 and 0 <= tete[1] + dy < 20 and (tete[0] + dx, tete[1] + dy) not in mur]
            n = libres[0] if libres else self.dir
        return None if n == self.dir else n

    def jouer(self, score_vise):
        """Le banc lit l'écran et joue jusqu'au score voulu. Rend '' ou le premier écart."""
        while self.score < score_vise:
            t = self.chemin()
            if t:
                self.s.tape(HID[t])
                self.image += 2
            r = self.pas()
            if r != 'pas':
                return getattr(self, 'ecart', '') or r
        return ''


def nouveau_serpent(s, graine, ligne=True):
    f = s.lancer('serpent.irx %d' % graine if ligne else 'serpent.irx', 'serpent')
    return f, Serpent(s, f, graine)


def J04_serpent_regles(noyau):
    """Serpent : attente, demi-tour, deux flèches gardées, mur, soi-même, case de la queue, N et record."""
    s = Session('J04', noyau)
    f, m = nouveau_serpent(s, 7)
    z = s.zone(f)
    s.ok('au départ : 3 cases en (13..15, 10), tête à droite, pas de fruit', m.grille(z) == ({(13, 10), (14, 10)}, [(15, 10)], []), m.grille(z))
    s.ok('le message « %s »' % M_DEBUT, message(z, M_DEBUT, 104))
    s.ok('« Record 0 »', lire_gauche(z, 160, 4, encre=NOIR) == 'Record 0', lire_gauche(z, 160, 4, encre=NOIR))
    s.repos('serpent qui attend le premier geste')
    s.t('gauche', 30)
    s.ok('← au départ (demi-tour) : la partie ne commence pas', (s.zone(f) == z).all())
    corps, tete, fruit = m.commencer('espace')
    s.ok('Espace : le fruit paraît, à la case prévue d\'après la graine 7 : %s' % (m.fruit,), fruit == [m.fruit], fruit)
    s.ok('Espace : le message s\'en va', not message(s.zone(f), M_DEBUT, 104))
    r = m.pas()
    s.ok('premier pas vers la droite', r == 'pas' and m.dir == 'droite', (r, getattr(m, 'ecart', '')))
    m.pixels('après le premier pas')
    # demi-tour
    s.tape(HID['gauche'])
    r = [m.pas(), m.pas()]
    s.ok('← en allant à droite : ignoré', r == ['pas', 'pas'] and m.dir == 'droite', (r, m.dir))
    # deux flèches entre deux pas : toutes deux gardées, dans l'ordre
    s.tape(HID['haut'])
    s.tape(HID['gauche'])
    d = []
    for _ in range(3):
        r = m.pas()
        d.append((r, m.dir))
    s.ok('↑ puis ← entre deux pas : un pas en haut, puis à gauche', d == [('pas', 'haut'), ('pas', 'gauche'), ('pas', 'gauche')], d)
    # le demi-caché : ↑ puis ↓ (contraire de la dernière gardée)
    s.tape(HID['haut'])
    s.tape(HID['bas'])
    d = []
    for _ in range(3):
        r = m.pas()
        d.append((r, m.dir))
    s.ok('↑ puis ↓ entre deux pas : ↓ ignoré', d == [('pas', 'haut')] * 3, (d, getattr(m, 'ecart', '')))
    # trois flèches : la troisième n'est pas gardée
    s.tape(HID['droite'])
    s.tape(HID['bas'])
    s.tape(HID['gauche'])
    d = []
    for _ in range(3):
        r = m.pas()
        d.append((r, m.dir))
    s.ok('trois flèches entre deux pas : deux gardées seulement', d == [('pas', 'droite'), ('pas', 'bas'), ('pas', 'bas')], (d, getattr(m, 'ecart', '')))
    # la case que la queue quitte : longueur 4 dans un carré de 2 x 2
    f_ecart = m.jouer(1)
    s.ok('un premier fruit mangé : 4 cases, score 1', f_ecart == '' and len(m.corps) == 4, f_ecart)
    suite = ['droite', 'bas', 'gauche', 'haut']
    i = suite.index(m.dir)
    # s'éloigner du bord avant de tourner
    for _ in range(8):
        c, r_ = m.corps[-1]
        dx, dy = DIRS[m.dir]
        if 3 <= c + 2 * dx <= 26 and 3 <= r_ + 2 * dy <= 16:
            break
        t = ('gauche' if c > 15 else 'droite') if m.dir in ('haut', 'bas') else ('haut' if r_ > 10 else 'bas')
        s.tape(HID[t])
        m.pas()
    i = suite.index(m.dir)
    d, sens = [], None
    for k in range(10):
        s.tape(HID[suite[(i + k + 1) % 4]])
        r = m.pas()
        d.append(r)
        if r != 'pas':
            break
    s.ok('dix pas en carré de 2 x 2 à 4 cases : la tête entre dans la case que la queue quitte, permis', d == ['pas'] * 10, (d, getattr(m, 'ecart', ''), m.corps))
    # soi-même : à 5 cases, le même carré tue
    e = m.jouer(2)
    s.ok('second fruit : 5 cases', e == '' and len(m.corps) == 5, e)
    for _ in range(8):
        c, r_ = m.corps[-1]
        dx, dy = DIRS[m.dir]
        if 3 <= c + 2 * dx <= 26 and 3 <= r_ + 2 * dy <= 16:
            break
        t = ('gauche' if c > 15 else 'droite') if m.dir in ('haut', 'bas') else ('haut' if r_ > 10 else 'bas')
        s.tape(HID[t])
        m.pas()
    for _ in range(3):                                    # tout droit : le corps est derrière la tête
        t = m.dir
        m.pas()
    i = suite.index(m.dir)
    d = []
    for k in range(4):
        s.tape(HID[suite[(i + k + 1) % 4]])
        r = m.pas()
        d.append(r)
        if r != 'pas':
            break
    s.ok('à 5 cases, tourner trois fois de suite : la tête touche le corps au troisième pas, perdu', d == ['pas', 'pas', 'perdu'], (d, getattr(m, 'ecart', '')))
    s.ok('le message « %s »' % M_PERDU, message(s.zone(f), M_PERDU, 104))
    s.repos('serpent perdu')
    z = s.zone(f)
    s.t('haut', 30)
    s.ok('perdu : les flèches ne font plus rien', (s.zone(f) == z).all())
    s.car('n')
    s.images(8)
    z = s.zone(f)
    s.ok('N : nouvelle partie (3 cases, pas de fruit, message de départ)', m.grille(z) == ({(13, 10), (14, 10)}, [(15, 10)], []) and message(z, M_DEBUT, 104), m.grille(z))
    s.ok('N : « Score 0 », « Record 2 » gardé', (lire_gauche(z, 8, 4, encre=NOIR, maxi=8), lire_gauche(z, 160, 4, encre=NOIR)) == ('Score 0', 'Record 2'),
         (lire_gauche(z, 8, 4, encre=NOIR, maxi=8), lire_gauche(z, 160, 4, encre=NOIR)))
    # le mur
    s.tape(HID['haut'])
    s.images(2)
    corps = None
    for _ in range(300):
        _, tete, _ = Serpent.grille(m, s.zone(f))
        if tete:
            corps = tete[0]
        if message(s.zone(f), M_PERDU, 104):
            break
        s.images(2)
    s.ok('tout droit vers le haut : perdu au mur, la tête arrêtée en (15, 0)', corps == (15, 0) and message(s.zone(f), M_PERDU, 104), corps)
    s.t('echap', 10)
    s.ok('Échap quitte le serpent', not s.presente(f))
    return s


def J05_serpent_partie(noyau):
    """Serpent : une longue partie à graine fixe, jouée d'après l'écran ; vitesse en temps réel ; même numéro, même partie ; « serpent 7 » au Terminal."""
    s = Session('J05', noyau, extra=('TERMINAL',))
    graine = GRAINE if GRAINE is not None else 7
    f, m = nouveau_serpent(s, graine)
    m.commencer('espace')
    s.ok('graine %d : premier fruit prévu %s' % (graine, m.fruit), m.grille()[2] == [m.fruit], m.grille()[2])
    m.pas()
    fruits = [m.fruit]
    s.muet = False
    for palier in range(5, 61, 5):
        e = m.jouer(palier)
        fruits.append(m.fruit)
        if not s.ok('score %d atteint : chaque pas conforme (corps, fruit prévu jamais sur le serpent)' % palier, e == '', e):
            break
        m.pixels('score %d' % palier)
    par_vitesse = {}
    for (i0, sc0), (i1, sc1) in zip(m.instants, m.instants[1:]):
        if sc0 // 5 == sc1 // 5:
            par_vitesse.setdefault(sc1 // 5, []).append(i1 - i0)
    for v, l in sorted(par_vitesse.items()):
        if len(l) >= 8:
            attendu = max(60, 160 - 10 * v)
            mesure = sum(l) / len(l) * 1000 / 60
            s.ok('vitesse %d : un pas toutes les %d ms (mesuré %.1f ms sur %d pas)' % (min(11, v + 1), attendu, mesure, len(l)), abs(mesure - attendu) <= 0.05 * attendu + 2, mesure)
    score = m.score
    s.activer(f)
    s.t('echap', 10)
    # le même numéro redonne la même partie : seconde fois, lancée par le Terminal
    s.lancer('terminal.irx', None, attendre=200)
    s.cascade = (s.cascade[0] + 24, s.cascade[1] + 24)    # la fenêtre du Terminal
    s.b.taper('serpent %d\n' % graine)
    s.images(60)
    f2 = s.place_neuve(*TAILLES['serpent'])
    s.ok('« serpent %d » tapé au Terminal ouvre le serpent' % graine, s.presente(f2) and message(s.zone(f2), M_DEBUT, 104))
    m2 = Serpent(s, f2, graine)
    m2.commencer('espace')
    s.ok('même numéro, lancé par le Terminal : même premier fruit %s' % (fruits[0],), m2.grille()[2] == [fruits[0]], (m2.grille()[2], fruits[0]))
    m2.pas()
    e = m2.jouer(10)
    s.ok('même numéro : les dix fruits suivants aux mêmes cases', e == '' and m2.fruit == fruits[2], (e, m2.fruit, fruits[2]))
    s.ok('(préparation) score %d à la première partie' % score, score >= 60, score)
    return s


def pause_commune(s, f, lire, texte_pause, y_message, nom, bouge, seul=True):
    """En pleine partie, la fenêtre perd le clavier : pause, rien ne bouge ni ne se redessine ; la reprise du clavier ne relance pas ; P relance."""
    s.ailleurs()
    z = s.zone(f)
    s.ok('%s : la perte du clavier met en pause, « %s »' % (nom, texte_pause), message(z, texte_pause, y_message))
    a = lire()
    if seul:
        s.repos('%s en pause, sans le clavier' % nom, 240)
    else:
        s.images(120)                                     # les autres programmes dessinent : on ne juge que la fenêtre du jeu
    s.ok('%s : rien n\'a bougé pendant la pause' % nom, lire() == a, (a, lire()))
    s.activer(f)
    s.images(60)
    s.ok('%s : le clavier revenu, toujours en pause' % nom, message(s.zone(f), texte_pause, y_message) and lire() == a, (a, lire()))
    s.car('p')
    s.images(1 + 2 * s.calme)
    s.ok('%s : P relance' % nom, not message(s.zone(f), texte_pause, y_message))
    s.images(bouge)
    s.ok('%s : la partie avance de nouveau' % nom, lire() != a, a)


def J06_serpent_pause(noyau):
    """Serpent : pause (perte du clavier, P), pas de rattrapage, Fermer."""
    s = Session('J06', noyau)
    f, m = nouveau_serpent(s, 11)
    m.commencer('espace')
    m.pas()
    pause_commune(s, f, lambda: Serpent.grille(m, s.zone(f)), M_PAUSE, 104, 'serpent', 20)
    s.car('p')
    s.images(6)
    z = s.zone(f)
    s.ok('P met en pause', message(z, M_PAUSE, 104))
    s.repos('serpent en pause par P', 240)
    _, t0, _ = Serpent.grille(m, s.zone(f))
    s.car('p')
    s.images(2)
    _, t1, _ = Serpent.grille(m, s.zone(f))
    d = abs(t1[0][0] - t0[0][0]) + abs(t1[0][1] - t0[0][1])
    s.ok('à la reprise, pas de rafale : au plus 1 pas dans les premières images', d <= 1, (t0, t1))
    s.car('n')
    s.images(8)
    s.ok('N en cours de partie : nouvelle partie', message(s.zone(f), M_DEBUT, 104))
    s.fermer_menu(f)
    s.ok('« Fermer » quitte le serpent', not s.presente(f))
    return s


# ======================================================================================================
#  Le démineur
# ======================================================================================================
GRILLES = {1: (9, 9, 10), 2: (16, 16, 40), 3: (30, 16, 99)}
OUVERT, ROUGE, DRAPEAU = c565(230, 230, 230), c565(230, 40, 40), c565(220, 0, 0)
COUL = {1: c565(0, 0, 220), 2: c565(0, 120, 0), 3: c565(210, 0, 0), 4: c565(0, 0, 120), 5: c565(130, 40, 0), 6: c565(0, 120, 120), 7: NOIR, 8: SOMBRE}
CHRONO = c565(255, 60, 60)


class Champ:
    """Le modèle du démineur."""

    def __init__(self, t, g):
        self.t = t
        self.C, self.R, self.M = GRILLES[t]
        self.g, self.mines = g, None
        self.ouv, self.dra = set(), set()
        self.fini, self.saute = None, None

    def voisines(self, p):
        c, r = p
        return [(x, y) for x in range(c - 1, c + 2) for y in range(r - 1, r + 2) if (x, y) != p and 0 <= x < self.C and 0 <= y < self.R]

    def poser_mines(self, p):
        interdites = set(self.voisines(p)) | {p}
        a = [(c, r) for r in range(self.R) for c in range(self.C) if (c, r) not in interdites]
        for i in range(self.M):
            self.g = alea(self.g)
            k = self.g * (len(a) - i) >> 16
            a[i], a[i + k] = a[i + k], a[i]
        self.mines = set(a[:self.M])

    def n(self, p):
        return sum(q in self.mines for q in self.voisines(p))

    def _ouvrir(self, p):
        pile = [p]
        while pile:
            q = pile.pop()
            if q in self.ouv or q in self.dra:
                continue
            self.ouv.add(q)
            if q in self.mines:
                self.fini, self.saute = 'perdu', q
                continue
            if self.n(q) == 0:
                pile.extend(self.voisines(q))

    def _gagne(self):
        if self.fini is None and self.mines is not None and len(self.ouv) == self.C * self.R - self.M:
            self.fini = 'gagne'
            self.dra = set(self.mines)

    def clic(self, p, b):
        if self.fini:
            return
        if b == 2:
            if p not in self.ouv:
                self.dra ^= {p}
            return
        if p in self.ouv:
            if self.n(p) and sum(q in self.dra for q in self.voisines(p)) == self.n(p):
                for q in self.voisines(p):
                    self._ouvrir(q)
        elif b == 1 and p not in self.dra:
            if self.mines is None:
                self.poser_mines(p)
            self._ouvrir(p)
        self._gagne()

    def case(self, p):
        if self.fini == 'perdu':
            if p == self.saute:
                return 'sautée'
            if p in self.dra:
                return 'drapeau' if p in self.mines else 'faux'
            if p in self.mines:
                return 'mine'
        if p in self.ouv:
            return str(self.n(p))
        return 'drapeau' if p in self.dra else 'fermée'

    def compteur(self):
        return str(self.M - len(self.dra))


def lire_case(z, c, r):
    a = z[32 + 24 * r:56 + 24 * r, 24 * c:24 * c + 24]
    fond = int(a[2, 2]) if a[0, 0] == SOMBRE else int(a[3, 3])
    if a[0, 0] == SOMBRE:                                 # ouverte
        fond = int(a[2, 2])
        if a[12, 8] == NOIR and a[8, 12] == NOIR and a[15, 15] == NOIR:
            if not (a[9:11, 9:11] == BLANC).all() or a[12, 4] != NOIR or a[4, 12] != NOIR:
                return '?mine'
            return 'sautée' if fond == ROUGE else 'mine' if fond == OUVERT else '?mine'
        if fond != OUVERT:
            return '?fond %x' % fond
        boite = a[4:20, 8:16]
        encres = [int(v) for v in np.unique(boite) if v != OUVERT]
        ailleurs = a[1:, 1:].copy()
        ailleurs[3:19, 7:15] = OUVERT
        if not (ailleurs == OUVERT).all() or not (a[0] == SOMBRE).all() or not (a[:, 0] == SOMBRE).all():
            return '?bord'
        if not encres:
            return '0'
        ch = glyphe(z, 24 * c + 8, 36 + 24 * r, encre=encres[0])
        if len(encres) != 1 or ch not in '12345678' or COUL[int(ch)] != encres[0]:
            return '?chiffre %r %r' % (ch, encres)
        return ch
    if not (a[0, :22] == BLANC).all() or not (a[1, :21] == BLANC).all() or not (a[:22, 0] == BLANC).all() or \
            not (a[23, 2:] == SOMBRE).all() or not (a[2:, 23] == SOMBRE).all():
        return '?relief'
    croix = a[4, 4] == NOIR and a[19, 19] == NOIR and a[4, 19] == NOIR and a[19, 4] == NOIR
    rouge = np.argwhere(a == DRAPEAU)
    if len(rouge):
        mat = (a[5:18, 12:14] == NOIR).all() and (a[18:20, 7:19] == NOIR).all()
        dedans = rouge[:, 0].min() >= 5 and rouge[:, 0].max() <= 13 and rouge[:, 1].min() >= 4 and rouge[:, 1].max() <= 11
        if not mat or not dedans:
            return '?drapeau'
        return 'faux' if croix else 'drapeau'
    return 'fermée' if (a[2:22, 2:22] == GRIS).all() else '?fermée'


class Demineur:
    def __init__(self, s, f, champ):
        self.s, self.f, self.m = s, f, champ

    def lu(self):
        z = self.s.zone(self.f)
        cases = {(c, r): lire_case(z, c, r) for c in range(self.m.C) for r in range(self.m.R)}
        L = z.shape[1]
        compte = lire_droite(z, 44, 8, encre=CHRONO, maxi=4)
        temps = lire_droite(z, L - 12, 8, encre=CHRONO, maxi=4)
        milieu = next((t for t in ('Gagn\xe9 !', 'Perdu', 'Pause') if message(z, t, 8, encre=NOIR)), '')
        return cases, compte, int(temps) if temps.isdigit() else temps, milieu

    def juge(self, texte, silencieux=False):
        cases, compte, temps, milieu = self.lu()
        attendu = {p: self.m.case(p) for p in cases}
        d = [(p, attendu[p], cases[p]) for p in cases if attendu[p] != cases[p]]
        am = {'gagne': 'Gagn\xe9 !', 'perdu': 'Perdu', None: ''}[self.m.fini]
        ok = not d and compte == self.m.compteur() and milieu == am
        if not ok or not silencieux:
            self.s.ok(texte, ok, '%d cases (case, attendu, lu) %s ; compteur %r (%s) ; milieu %r (%r)' % (len(d), d[:6], compte, self.m.compteur(), milieu, am))
        return ok

    def clic(self, p, b=1):
        self.s.dans(self.f, 24 * p[0] + 12, 32 + 24 * p[1] + 12, b, attendre=0)
        self.s.vers(self.f.x + self.f.l + 24, self.s.py)  # le pointeur à droite de la fenêtre, sinon il cache des cases
        self.s.images(3)
        self.m.clic(p, b)

    def jouer(self, rng):
        """Une partie gagnée en lisant l'écran : déductions sur les chiffres lus ; sinon (le hasard), le modèle désigne une case sûre."""
        coups, faux, devines, deduits = 0, 0, 0, 0
        while not self.m.fini and faux == 0:
            cases = self.lu()[0]
            sures, minees = set(), set()
            for p, v in cases.items():
                if v.isdigit() and v != '0':
                    vo = self.m.voisines(p)
                    fe = [q for q in vo if cases[q] == 'fermée']
                    dr = sum(cases[q] == 'drapeau' for q in vo)
                    if fe and dr == int(v):
                        sures.add(p)                      # à ouvrir par le chiffre
                    elif fe and dr + len(fe) == int(v):
                        minees.update(fe)
            if minees:
                for q in sorted(minees)[:6]:
                    self.clic(q, 2)
            elif sures:
                p = sorted(sures)[rng.randrange(len(sures))]
                self.clic(p, rng.choice((1, 4)))
                deduits += 1
            else:
                reste = sorted(set(cases) - self.m.ouv - self.m.mines - self.m.dra)
                bord = [q for q in reste if any(v in self.m.ouv for v in self.m.voisines(q))]
                self.clic(rng.choice(bord or reste), 1)
                devines += 1
            coups += 1
            if not self.juge('coup %d : la grille, le compteur et le bandeau comme le modèle' % coups, silencieux=True):
                faux += 1
        return coups, faux, deduits, devines


def nouveau_champ(s, t, graine):
    f = s.lancer('mines.irx %d' % graine, 'm1')
    d = Demineur(s, f, Champ(1, graine))
    if t != 1:
        d = changer(s, d, t, graine)
    return d


def changer(s, d, t, graine):
    """Touche 1, 2 ou 3 : la fenêtre se recrée à la bonne taille."""
    s.car(str(t))
    s.images(20)
    f = s.place_neuve(*TAILLES['m%d' % t])
    return Demineur(s, f, Champ(t, graine))


def J07_mines_premier_clic(noyau):
    """Démineur : les trois grilles, le premier clic et ses voisines jamais minés, la zone ouverte, les mines prévues d'après la graine."""
    s = Session('J07', noyau)
    graine = GRAINE if GRAINE is not None else 7
    for t in (1, 2, 3):
        C, R, M = GRILLES[t]
        pts = [(0, 0), (C - 1, R - 1), (C // 2, R // 2), (C - 1, 0)]
        for i, p in enumerate(pts if t == 1 else pts[:3]):
            g = graine + 17 * i + t
            d = nouveau_champ(s, t, g)
            if i == 0:
                s.ok('grille %d : fenêtre %d x %d' % (t, 24 * C, 32 + 24 * R), s.presente(d.f))
                d.juge('grille %d : toute fermée, compteur %d' % (t, M))
                s.ok('grille %d : chronomètre à 0 avant le premier clic' % t, d.lu()[2] == 0, d.lu()[2])
                s.repos('démineur avant le premier clic', 150)
            d.clic(p)
            cases = d.lu()[0]
            s.ok('grille %d, premier clic %s : la case est un 0 (ni elle ni ses voisines minées)' % (t, p), cases[p] == '0' and all(cases[q].isdigit() for q in d.m.voisines(p)),
                 (cases[p], [cases[q] for q in d.m.voisines(p)]))
            d.juge('grille %d, graine %d : toute la zone ouverte et ses chiffres, comme prévu' % (t, g))
            perdre(s, d, 'grille %d graine %d' % (t, g))
            s.activer(d.f)
            s.t('echap', 10)
            s.ok('Échap quitte le démineur', not s.presente(d.f))
    return s


def perdre(s, d, texte, drapeaux=True):
    """Deux drapeaux justes, deux faux, puis une mine : toutes les mines se montrent et les drapeaux faux sont barrés."""
    fermees = sorted(set((c, r) for c in range(d.m.C) for r in range(d.m.R)) - d.m.ouv)
    justes = [p for p in fermees if p in d.m.mines]
    faux = [p for p in fermees if p not in d.m.mines]
    if drapeaux:
        for p in justes[:2] + faux[:2]:
            d.clic(p, 2)
        d.juge('%s : drapeaux posés, compteur' % texte)
    d.clic(justes[-1])
    d.juge('%s : perdu, toutes les mines montrées, la sautée en rouge, drapeaux faux barrés' % texte)


def J08_mines_parties(noyau):
    """Démineur : parties entières jouées d'après l'écran (les trois grilles gagnées), drapeaux, ouverture par un chiffre, chronomètre, perte."""
    s = Session('J08', noyau)
    rng = random.Random(GRAINE if GRAINE is not None else 8)
    for t, g in ((1, 101), (2, 202), (3, 303)):
        d = nouveau_champ(s, t, g)
        C, R, M = GRILLES[t]
        d.clic((1, 1), 2)
        d.juge('grille %d : un drapeau avant le premier clic est permis, compteur %d' % (t, M - 1))
        d.clic((1, 1), 1)
        d.juge('grille %d : clic gauche sur un drapeau : rien' % t)
        d.clic((1, 1), 2)
        d.juge('grille %d : drapeau ôté' % t)
        d.clic((C // 2, R // 2))
        t0 = s.b.cpu.cycles
        d.juge('grille %d graine %d : premier clic' % (t, g))
        # le chiffre : mauvais compte, rien ; bon compte, les voisines
        chiffres = [p for p in sorted(d.m.ouv) if d.m.n(p) and any(q not in d.m.ouv and q not in d.m.mines for q in d.m.voisines(p))]
        p = chiffres[0]
        d.clic(p, 1)
        d.juge('grille %d : clic sur un chiffre sans drapeau : rien' % t)
        d.clic(p, 4)
        d.juge('grille %d : milieu sur un chiffre sans drapeau : rien' % t)
        for q in d.m.voisines(p):
            if q in d.m.mines:
                d.clic(q, 2)
        d.clic(p, 4)
        d.juge('grille %d : milieu avec le bon compte : les voisines s\'ouvrent' % t)
        s.images(200)
        sec = (s.b.cpu.cycles - t0) / 25.2e6
        lu = d.lu()[2]
        s.ok('grille %d : le chronomètre compte les secondes (%.1f s après le premier clic, affiche %s)' % (t, sec, lu), isinstance(lu, int) and abs(lu - sec) <= 1, lu)
        coups, faux, deduits, devines = d.jouer(rng)
        s.ok('grille %d : partie jouée d\'après l\'écran jusqu\'au bout, %d coups (%d ouvertures par chiffre, %d au hasard), chaque coup conforme' % (t, coups, deduits, devines),
             faux == 0 and d.m.fini == 'gagne', (faux, d.m.fini))
        d.juge('grille %d : « Gagné ! », les drapeaux sur les mines, compteur 0' % t)
        a = d.lu()[2]
        s.repos('partie gagnée', 180)
        s.ok('grille %d : le chronomètre est arrêté' % t, d.lu()[2] == a, (a, d.lu()[2]))
        for b in (1, 2, 4):
            d.clic((0, 0), b)
        d.juge('grille %d : partie finie, les clics ne font plus rien' % t)
        s.car('n')
        s.images(20)
        d.m = Champ(t, g)
        d.juge('grille %d : N, tout refermé, compteur %d' % (t, M))
        s.ok('grille %d : N remet le chronomètre à 0' % t, d.lu()[2] == 0, d.lu()[2])
        s.t('echap', 10)
    # ouverture par un chiffre avec un drapeau faux : perdu
    d = nouveau_champ(s, 1, 55)
    d.clic((4, 4))
    cand = None
    for p in sorted(d.m.ouv):
        vo = [q for q in d.m.voisines(p) if q not in d.m.ouv]
        if d.m.n(p) == 1 and any(q in d.m.mines for q in vo) and any(q not in d.m.mines for q in vo):
            cand = p, [q for q in vo if q not in d.m.mines][0]
            break
    assert cand, 'graine à changer'
    d.clic(cand[1], 2)
    d.clic(cand[0], 1)
    d.juge('ouverture par un chiffre avec un drapeau faux : perdu, le faux drapeau barré')
    a = d.lu()[2]
    s.repos('partie perdue', 180)
    s.ok('perdu : le chronomètre est arrêté', d.lu()[2] == a, (a, d.lu()[2]))
    return s


def J09_mines_pause(noyau):
    """Démineur : pause par P et par la perte du clavier en pleine partie, reprise par P ou par un clic (qui joue), Fermer, même numéro même grille."""
    s = Session('J09', noyau)
    d = nouveau_champ(s, 1, 42)
    d.clic((4, 4))
    d.juge('partie commencée')
    premier = dict(d.lu()[0])
    s.images(90)

    def en_pause(texte):
        a = d.lu()
        s.ok('%s : « Pause » au milieu' % texte, a[3] == 'Pause', a[3])
        s.repos(texte, 240)
        b = d.lu()
        s.ok('%s : le chronomètre est arrêté' % texte, b[2] == a[2], (a[2], b[2]))
        return b

    s.ailleurs()
    a = en_pause('démineur sans le clavier')
    s.activer(d.f)                                        # un clic sur la BARRE (pas dans la zone utile)
    s.images(30)
    lu = d.lu()
    s.note('clic sur la barre du démineur en pause : milieu %r, temps %s (le contrat dit : « P ou un clic dans la fenêtre le relance »)' % (lu[3], lu[2]))
    if lu[3] == 'Pause':
        s.car('p')
    s.images(130)
    b = d.lu()
    s.ok('relance : « Pause » disparaît et le chronomètre repart sans compter la pause (%s -> %s en ~2 s)' % (a[2], b[2]), b[3] == '' and 1 <= b[2] - a[2] <= 3, (a[2], b[2], b[3]))
    s.car('p')
    s.images(8)
    en_pause('démineur en pause par P')
    s.car('p')
    s.images(8)
    s.ok('P relance', d.lu()[3] == '', d.lu()[3])
    s.car('p')
    s.images(8)
    p = sorted(x for x in ((c, r) for c in range(9) for r in range(9)) if x not in d.m.ouv and x not in d.m.mines)[0]
    d.clic(p)
    s.ok('en pause, un clic dans la fenêtre relance et joue', d.lu()[3] == '', d.lu()[3])
    d.juge('le clic de reprise a joué')
    s.car('n')
    s.images(20)
    d.m = Champ(1, 42)
    d.juge('N en cours de partie : grille neuve')
    s.fermer_menu(d.f)
    s.ok('« Fermer » quitte le démineur', not s.presente(d.f))
    d2 = nouveau_champ(s, 1, 42)
    d2.clic((4, 4))
    s.ok('même numéro, même grille au même premier clic', d2.lu()[0] == premier, [(p, premier[p], v) for p, v in d2.lu()[0].items() if v != premier[p]][:5])
    return s


# ======================================================================================================
#  Le casse-briques
# ======================================================================================================
RANGS = [c565(220, 50, 50), c565(240, 140, 30), c565(240, 220, 40), c565(60, 190, 70), c565(50, 120, 230)]
B_DEPART, B_PERDU = 'Clic ou Espace : lancer la balle', 'Perdu ! N : nouvelle partie'
ANGLES = (8, 17, 26, 35, 44, 53, 61, 70)


class Briques:
    def __init__(self, s, f):
        self.s, self.f = s, f

    def lire(self):
        """(balle (x, y) ou None, bord gauche de la raquette, briques présentes)."""
        e, f = self.s.ecran(), self.f
        z = e[f.zy:f.zy + f.h, f.zx:f.zx + f.l]
        t = z[24:] == BLANC
        c = t[:-7, :-7] & t[7:, :-7] & t[:-7, 7:] & t[7:, 7:]
        balle = None
        for y, x in np.argwhere(c):
            if t[y:y + 8, x:x + 8].all():
                balle = (int(x), int(y) + 24)
                break
        r = np.flatnonzero(z[380] == GRIS)
        v = z[56:136:16, 24:480:48]                       # le milieu des 5 x 10 cases
        briques = frozenset((int(c), int(k)) for k, c in np.argwhere(v == np.array(RANGS)[:, None]))
        return balle, int(r[0]) if len(r) else None, briques

    def bandeau(self):
        z = self.s.zone(self.f)
        out = []
        for x, mot in ((8, 'Score'), (128, 'Record'), (272, 'Niveau'), (416, 'Vies')):
            t = lire_gauche(z, x, 4, encre=NOIR, maxi=13 if x != 416 else 8).split()
            out.append(int(t[1]) if len(t) == 2 and t[0] == mot and t[1].isdigit() else ' '.join(t))
        return tuple(out)

    def pointer(self, milieu):
        """Met le milieu de la raquette à `milieu` (le pointeur dans la zone utile) : un rapport de souris, sans attendre."""
        s = self.s
        x, y = self.f.zx + int(max(0, min(479, milieu))), self.f.zy + 392
        if (x, y) != (s.px, s.py):
            dx, dy = max(-127, min(127, x - s.px)), max(-127, min(127, y - s.py))
            s.b.souris(dx, dy, 0)
            s.px, s.py = s.px + dx, s.py + dy

    def pixels(self, texte, briques, raquette, balle, score, niveau, vies):
        """Le terrain au pixel près (hors message), et le bandeau."""
        z = self.s.zone(self.f)
        a = np.zeros((400, 480), dtype=np.uint16)
        for c, r in briques:
            a[49 + 16 * r:63 + 16 * r, 48 * c + 1:48 * c + 47] = RANGS[r]
        a[376:384, raquette:raquette + 64] = GRIS
        a[376, raquette:raquette + 64] = BLANC
        if balle:
            a[balle[1]:balle[1] + 8, balle[0]:balle[0] + 8] = BLANC
        d = np.argwhere(z[24:] != a[24:])
        px, py = self.s.px - self.f.zx, self.s.py - self.f.zy    # le pointeur cache ce qui est sous lui
        d = [(int(y) + 24, int(x)) for y, x in d if not 240 <= y + 24 < 256 and not (px <= x < px + 12 and py <= y + 24 < py + 20)]
        self.s.ok('%s : briques, raquette, balle et fond au pixel près' % texte, not d, (len(d), d[:5]))
        lu = self.bandeau()
        self.s.ok('%s : bandeau Score %d, Niveau %d, Vies %d' % (texte, score, niveau, vies),
                  (lu[0], lu[2], lu[3]) == (score, niveau, vies) and (z[23] == NOIR).all(), lu)

    def lancer(self, clic=False):
        if clic:
            self.s.bouton(1)
            self.s.bouton(0)
        else:
            self.s.tape(HID['espace'])


def reflet(x):
    """La balle (bord gauche de 0 à 472) repliée par les murs."""
    x %= 944
    return 944 - x if x > 472 else x


def viser_brique(x, briques, rng):
    """L'écart au milieu de la raquette dont la trajectoire droite (murs et plafond compris) rencontre au plus tôt une brique."""
    essais = []
    for e in (2, 7, 11, 16, 20, 25, 29, 34):
        for sens in (-1, 1):
            a = math.radians(ANGLES[min(7, e * 8 // 36)])
            px, py, vx, vy = x + 4, 372.0, sens * math.sin(a), -math.cos(a)
            for n in range(1500):
                px, py = px + 2 * vx, py + 2 * vy
                if px < 4 or px > 476:
                    vx = -vx
                if py < 28:
                    vy = -vy
                if py > 372:
                    break
                c, r = int(px // 48), int((py + (-4 if vy < 0 else 4) - 48) // 16)
                if (c, r) in briques:
                    essais.append((n + rng.random() * 40, sens * e))
                    break
    if not essais or rng.random() < 0.15:
        return rng.choice((-1, 1)) * rng.choice((2, 11, 20, 29))
    return min(essais)[1]


class Suivi:
    """Le suivi d'une partie capture par capture : toutes les vérifications de physique, et le pilotage de la raquette."""

    def __init__(self, b, rng):
        self.b, self.rng = b, rng
        self.score, self.niveau, self.vies = 0, 1, 3
        self.fautes, self.segments, self.angles, self.images = [], [], [], 0
        self.vitesses = {}
        self.rebonds_vus = 0

    def faute(self, t):
        if len(self.fautes) < 8:
            self.fautes.append('image %d, niveau %d : %s' % (self.images, self.niveau, t))

    def mesurer(self, vol, depart):
        """La pente des positions lues pendant un vol droit (moindres carrés : l'image peut avoir 0, 1 ou 2 pas d'avance)."""
        if len(vol) < 30:
            return
        a = np.array(vol, dtype=float)
        pente, origine = np.polyfit(a[:, 0], a[:, 1:], 1)
        if np.abs(a[:, 1:] - (np.outer(a[:, 0], pente) + origine)).max() > 8:
            return                                        # pas un vol droit
        vx, vy = pente
        v = math.hypot(vx, vy) * 60
        self.vitesses.setdefault(self.niveau, []).append(v)
        if depart is not None:
            self.angles.append((depart, math.degrees(math.atan2(abs(vx), abs(vy))), 1 if vx > 0 else -1))

    def balle_en_jeu(self, viser=None, perdre=False, maxi=20000, jusqu_a_niveau=None):
        """Suit la balle depuis le lancement jusqu'à sa perte, au niveau suivant ou `maxi` images. Rend 'perdue', 'niveau' ou 'temps'."""
        b, s = self.b, self.b.s
        hist, seg = [], []
        e = self.rng.choice((2, 7, 11, 16, 20, 25, 29, 34)) * self.rng.choice((-1, 1))
        avant = None                                      # (balle, raquette, briques)
        vol, depart, choisi = [], None, False
        rebonds = 0
        cible = None
        for _ in range(maxi):
            s.images(1)
            self.images += 1
            balle, raq, briques = b.lire()
            if balle is None:
                return 'perdue'
            x, y = balle
            otees = frozenset()
            if avant:
                (x0, y0), _, br0 = avant
                otees = br0 - briques
                if len(briques - br0):
                    if len(briques) == 50 and len(br0) <= 4:
                        self.score += 10 * len(br0)
                        self.niveau += 1
                        return 'niveau'
                    self.faute('des briques reviennent : %s' % sorted(briques - br0))
                self.score += 10 * len(otees)
                dx, dy = x - x0, y - y0
                if abs(dx) > 25 or abs(dy) > 25:
                    self.faute('la balle saute de %s à %s' % ((x0, y0), balle))
                for c, r in otees:
                    bx, by = 48 * c, 48 + 16 * r
                    if not (bx - 34 <= min(x, x0) and max(x, x0) <= bx + 74 and by - 34 <= max(y, y0) and min(y, y0) <= by + 42):
                        self.faute('brique %s cassée loin de la balle %s -> %s' % ((c, r), (x0, y0), balle))
                if x < 0 or x > 472 or y < 24:
                    self.faute('balle hors du terrain en %s' % (balle,))
            for c, r in briques:
                if 48 * c - 7 <= x <= 48 * c + 47 and 48 + 16 * r - 7 <= y <= 48 + 16 * r + 15:
                    self.faute('la balle %s est DANS la brique intacte %s' % (balle, (c, r)))
            frais = not hist or hist[-1] != balle        # l'image n'a pas forcément avancé depuis la précédente
            seg.append(otees)
            if frais:
                hist.append(balle)
                vol.append((self.images, x, y))
            if otees:                                     # la fin d'un vol droit
                self.mesurer(vol[:-1], depart)
                vol, depart = vol[-1:], None
            # changements de sens
            if frais and len(hist) >= 3:
                (ax, ay), (bx_, by_), (cx_, cy_) = hist[-3], hist[-2], hist[-1]
                vx0, vy0, vx1, vy1 = bx_ - ax, by_ - ay, cx_ - bx_, cy_ - by_
                mur_x = min(ax, bx_, cx_) <= 14 or max(ax, bx_, cx_) >= 458
                plafond = min(ay, by_, cy_) <= 38
                raquette = max(ay, by_, cy_) >= 354
                recentes = any(seg[-5:])
                rebond = vx0 * vx1 < 0 or vy0 * vy1 < 0
                if vy0 * vy1 < 0 and not (plafond or raquette or recentes):
                    self.faute('rebond vertical en %s sans mur, raquette ni brique cassée' % (hist[-2],))
                if vx0 * vx1 < 0 and not (mur_x or raquette or recentes):
                    self.faute('rebond horizontal en %s sans mur ni brique cassée' % (hist[-2],))
                if rebond:                                # la fin d'un vol droit : on en tire la vitesse (et l'angle, parti de la raquette)
                    self.mesurer(vol[:-2], depart)
                    vol, depart = vol[-1:], None
                if raquette and vy0 >= 0 and vy1 < 0 and len(vol) <= 3:
                    depart = (bx_ + 4) - (raq + 32)
                    vol = vol[-1:]
                    rebonds += 1
                    e = self.rng.choice((2, 7, 11, 16, 20, 25, 29, 34)) * self.rng.choice((-1, 1)) if viser is None else viser(rebonds)
                    choisi = False
            # pilotage
            if avant:
                dx, dy = x - avant[0][0], y - avant[0][1]
                if len(hist) >= 6 and dy > 0:
                    px_, py_ = hist[-6]
                    vy = (y - py_) / 5
                    vx = dx
                    if (x - px_) and abs(x - px_) >= abs(dx) * 3:
                        vx = (x - px_) / 5
                    if vy > 0.3:
                        x_fin = reflet(x + vx * (368 - y) / vy)
                        if viser is None and not choisi and y > 200:
                            e, choisi = viser_brique(x_fin, briques, self.rng), True
                        cible = x_fin + 4 - e
                        if perdre:
                            cible = 40 if x_fin > 236 else 440
                        elif not 32 <= cible <= 448:
                            cible = x_fin + 4 + e
                # la balle ne traverse pas la raquette
                if avant[0][1] <= 368 < y and raq is not None and avant[1] == raq and raq - 6 <= x <= raq + 62 and dy > 0:
                    self.faute('la balle traverse la raquette (%s -> %s, raquette %d)' % (avant[0], balle, raq))
            if cible is not None:
                b.pointer(cible)
            avant = (balle, raq, briques)
        return 'temps'


def nouvelles_briques(s, graine=7):
    f = s.lancer('briques.irx %d' % graine, 'briques')
    return Briques(s, f)


def J10_briques_regles(noyau):
    """Casse-briques : disposition au pixel, raquette (souris, flèches), lancement, angles de la raquette, vies, « Perdu », N."""
    s = Session('J10', noyau)
    b = nouvelles_briques(s)
    tout = frozenset((c, r) for c in range(10) for r in range(5))
    s.ok('message « %s »' % B_DEPART, message(s.zone(b.f), B_DEPART, 240))
    b.pixels('au départ', tout, 208, (236, 368), 0, 1, 3)
    s.repos('briques avant le lancement')
    for milieu, bord in ((100, 68), (479, 416), (0, 0), (240, 208), (33, 1)):
        for _ in range(8):
            b.pointer(milieu)
            s.images(1)
        s.images(4)
        balle, raq, _ = b.lire()
        s.ok('pointeur en x = %d : raquette à %d, balle posée dessus' % (milieu, bord), (raq, balle) == (bord, (bord + 28, 368)), (raq, balle))
    for t, sens in (('gauche', -1), ('droite', 1)):
        for _ in range(8):
            b.pointer(240)
            s.images(1)
        s.images(4)
        a = b.lire()[1]
        s.b.cpu.touche(HID[t], True)
        s.images(30)
        s.b.cpu.touche(HID[t], False)
        s.images(3)
        d = (b.lire()[1] - a) * sens
        s.ok('flèche %s tenue 30 images : la raquette avance de ~180 px (6 px par pas) : %d' % (t, d), 165 <= d <= 192, d)
    rng = random.Random(GRAINE if GRAINE is not None else 10)
    su = Suivi(b, rng)
    for _ in range(8):
        b.pointer(240)
        s.images(1)
    b.lancer()
    suite = [2, -7, 11, -16, 20, -25, 29, -34, 2, -34, 34, -11, 16, -20, 25, -29]
    viser = lambda n: suite[(su.rebonds_vus + n) % len(suite)]        # noqa: E731
    while True:
        r = su.balle_en_jeu(viser=viser, maxi=1800)
        su.rebonds_vus += 3
        if r != 'temps' or (su.images >= 3600 and len(su.angles) >= 12) or su.images >= 12000:
            break
    s.ok('%d secondes de jeu : la balle n\'est pas perdue' % (su.images // 60), r == 'temps', r)
    s.ok('suivi image par image : ni traversée, ni rebond sans cause, ni brique cassée de loin', not su.fautes, su.fautes)
    faux = []
    for ecart, ang, sens in su.angles:
        i = min(7, int(abs(ecart) * 8 // 36))
        bas, haut = min(7, int(max(0, abs(ecart) - 3) * 8 // 36)), min(7, int((abs(ecart) + 3) * 8 // 36))
        if not ANGLES[bas] - 3 <= ang <= ANGLES[haut] + 3 or (abs(ecart) > 3 and sens != (1 if ecart > 0 else -1)):
            faux.append((ecart, round(ang, 1), sens, ANGLES[i]))
    s.ok('angles au rebond sur la raquette selon l\'écart au milieu (%d mesures, angles %s)' % (len(su.angles), sorted({round(a) for _, a, _ in su.angles})),
         len(su.angles) >= 8 and not faux, faux[:6] or len(su.angles))
    s.ok('jamais plus plat que 20° sur l\'horizontale', all(a <= 72 for _, a, _ in su.angles), su.angles)
    v = su.vitesses.get(1, [])
    m = sorted(v)[len(v) // 2] if v else 0
    s.ok('niveau 1 : 180 px/s (médiane de %d mesures : %.1f)' % (len(v), m), abs(m - 180) <= 6, v[:8])
    br = b.lire()[2]
    s.ok('score 10 par brique cassée : %d' % su.score, b.bandeau()[0] == su.score == 10 * (50 - len(br)), (b.bandeau(), su.score, len(br)))
    # perdre les trois vies
    for vie in (2, 1, 0):
        su.balle_en_jeu(perdre=True, maxi=3000)
        s.images(20)
        lu = b.bandeau()
        s.ok('balle perdue : il reste %d vie(s)' % vie, lu[3] == vie and lu[0] == su.score, lu)
        if vie:
            balle, raq, br2 = b.lire()
            s.ok('la balle est de nouveau posée sur la raquette, les briques gardées', balle == (raq + 28, 368) and len(br2) == 50 - su.score // 10, (balle, raq, len(br2)))
            b.lancer(clic=True)
    s.ok('plus de vie : « %s »' % B_PERDU, message(s.zone(b.f), B_PERDU, 240))
    s.repos('briques perdu')
    final = su.score
    b.lancer()
    s.images(30)
    s.ok('perdu : Espace ne relance rien', message(s.zone(b.f), B_PERDU, 240) and b.bandeau()[3] == 0, b.bandeau())
    s.car('n')
    for _ in range(8):
        b.pointer(240)
        s.images(1)
    s.images(6)
    b.pixels('après N', tout, 208, (236, 368), 0, 1, 3)
    s.ok('N : le record (%d) est gardé' % final, b.bandeau()[1] == final, b.bandeau())
    s.t('echap', 10)
    s.ok('Échap quitte le casse-briques', not s.presente(b.f))
    return s


def J11_briques_niveaux(noyau):
    """Casse-briques : niveaux enchaînés jusqu'à la vitesse maximale ; la balle ne traverse rien."""
    s = Session('J11', noyau)
    b = nouvelles_briques(s, 3)
    rng = random.Random(GRAINE if GRAINE is not None else 11)
    su = Suivi(b, rng)
    for _ in range(8):
        b.pointer(240)
        s.images(1)
    b.lancer()
    while (su.niveau < 11 or len(su.vitesses.get(11, [])) < 8) and su.images < 250000:
        r = su.balle_en_jeu(maxi=30000 if su.niveau < 11 else 1200)
        if r == 'temps' and su.niveau >= 11:
            continue
        if r == 'niveau':
            s.images(10)
            lu = b.bandeau()
            balle, raq, br = b.lire()
            s.ok('niveau %d : 50 briques neuves, balle posée, vies gardées, score %d' % (su.niveau, su.score),
                 len(br) == 50 and balle == (raq + 28, 368) and lu[2] == su.niveau and lu[0] == su.score and lu[3] == su.vies, (lu, len(br), balle, raq))
            b.lancer()
        elif r == 'perdue':
            su.vies -= 1
            s.note('balle perdue au niveau %d (le banc a manqué la balle ou autre) : vies %d ; dernière raquette %s' % (su.niveau, su.vies, b.lire()[1]))
            if su.vies == 0:
                break
            s.images(10)
            b.lancer()
        else:
            break
    s.ok('niveaux atteints : %d (%d images suivies)' % (su.niveau, su.images), su.niveau >= 11, 'arrêt au niveau %d, fautes %s' % (su.niveau, su.fautes))
    s.ok('suivi image par image jusqu\'à la vitesse maximale : ni traversée, ni rebond sans cause', not su.fautes, su.fautes)
    for n, v in sorted(su.vitesses.items()):
        q = 48 + 48 * (min(n, 11) - 1) // 10
        m = sorted(v)[len(v) // 2]
        if len(v) >= 3:
            s.ok('niveau %d : %.0f px/s (médiane de %d mesures : %.1f)' % (n, q * 3.75, len(v), m), abs(m - q * 3.75) <= 0.035 * q * 3.75, v[:8])
    return s


def vitesse_reelle(su, b, s):
    su.vitesses.clear()
    for _ in range(8):
        r = su.balle_en_jeu(maxi=200)
        v = [x for l in su.vitesses.values() for x in l]
        if r != 'temps' or len(v) >= 4:
            break
    return r, sorted(v)[len(v) // 2] if v else 0, len(v)


def J12_briques_temps_reel(noyau):
    """Casse-briques : même vitesse avec Lune et Vague ouvertes ; pause, reprise, Fermer."""
    s = Session('J12', noyau, extra=('LUNE', 'VAGUE'))
    b = nouvelles_briques(s, 5)
    s.poser(b.f, 760, 180)
    su = Suivi(b, random.Random(12))
    for _ in range(8):
        b.pointer(240)
        s.images(1)
    b.lancer()
    r, seule, n = vitesse_reelle(su, b, s)
    s.ok('seul : %.1f px/s (%d mesures)' % (seule, n), r == 'temps' and abs(seule - 180) <= 6, (r, seule))
    s.activer(b.f)
    s.calme = 12
    s.lancer('lune.irx', None, attendre=60)
    s.lancer('vague.irx', None, attendre=60)
    s.ok('ouvrir d\'autres programmes met le casse-briques en pause', message(s.zone(b.f), M_PAUSE, 240))
    s.activer(b.f)
    a = s.pixels_dessines()
    s.images(60)
    fond = s.pixels_dessines() - a
    s.ok('(préparation) Lune et Vague dessinent pendant la pause : %d mots par seconde' % fond, fond > 100000, fond)
    s.car('p')
    r, avec, n = vitesse_reelle(su, b, s)
    s.ok('avec Lune et Vague : %.1f px/s (%d mesures), la même à 4 %% près' % (avec, n), r in ('temps', 'niveau') and abs(avec - seule) <= 0.04 * seule, (r, seule, avec))
    pause_commune(s, b.f, lambda: b.lire(), M_PAUSE, 240, 'casse-briques', 8, seul=False)
    s.car('p')
    s.images(30)
    p0 = b.lire()[0]
    s.images(120)
    s.ok('P met en pause et la balle ne bouge plus', message(s.zone(b.f), M_PAUSE, 240) and b.lire()[0] == p0, (p0, b.lire()[0]))
    s.car('p')
    for _ in range(90):                                    # la première image où elle a bougé
        s.images(1)
        p1 = b.lire()[0]
        if p1 != p0:
            break
    s.ok('à la reprise, pas de rattrapage de la pause : la balle a fait %s -> %s' % (p0, p1), p0 and p1 and p0 != p1 and math.dist(p0, p1) <= 26, (p0, p1))
    s.car('n')
    s.images(10)
    s.ok('N en cours de partie : nouvelle partie', message(s.zone(b.f), B_DEPART, 240) and b.bandeau()[0] == 0, b.bandeau())
    s.fermer_menu(b.f)
    s.ok('« Fermer » quitte le casse-briques', not s.presente(b.f))
    return s


def J13_quatre(noyau):
    """Les quatre ouverts ensemble : pauses, chacun marche, au repos rien ne se redessine, fermetures."""
    s = Session('J13', noyau)
    b = nouvelles_briques(s, 9)
    s.poser(b.f, 500, 0)
    b.lancer()
    s.images(20)
    fs, m = nouveau_serpent(s, 9)
    s.ok('lancer le serpent met le casse-briques en pause', message(s.zone(b.f), M_PAUSE, 240))
    s.poser(fs, 0, 300)
    m.commencer('espace')
    m.pas()
    d = nouveau_champ(s, 1, 9)
    s.ok('lancer le démineur met le serpent en pause', message(s.zone(fs), M_PAUSE, 104))
    s.poser(d.f, 1000, 0)
    d.clic((4, 4))
    fc = s.lancer('calc.irx', 'calc')
    s.ok('lancer la calculatrice met le démineur en pause', d.lu()[3] == 'Pause', d.lu()[3])
    s.poser(fc, 0, 0)
    c = Calc(s, fc)
    c.fais(list('12') + ['*'] + list('12') + ['='], True)
    c.juge('les quatre ouverts : la calculatrice calcule au clavier')
    s.ok('les quatre ouverts : la grille du démineur intacte', all(d.m.case(p) == v for p, v in d.lu()[0].items()))
    s.repos('les quatre ouverts, aucun en jeu', 300)
    s.activer(fs)
    avant = Serpent.grille(m, s.zone(fs))
    s.car('p')
    s.images(40)
    s.ok('les quatre ouverts : le serpent reprend', Serpent.grille(m, s.zone(fs)) != avant)
    s.activer(b.f)
    s.ok('quitter le serpent des yeux le remet en pause', message(s.zone(fs), M_PAUSE, 104))
    p0 = b.lire()[0]
    s.car('p')
    s.images(30)
    p1 = b.lire()[0]
    s.ok('les quatre ouverts : la balle reprend', p0 != p1, (p0, p1))
    s.activer(d.f)
    s.ok('... et le casse-briques en pause', message(s.zone(b.f), M_PAUSE, 240))
    d.clic((4, 4))
    d.juge('les quatre ouverts : le démineur reprend au clic')
    for nom, f in (('briques', b.f), ('serpent', fs), ('démineur', d.f), ('calculatrice', fc)):
        s.activer(f)
        s.t('echap', 12)
        s.ok('Échap ferme %s, sans toucher aux autres' % nom, not s.presente(f))
    s.repos('tout fermé')
    return s


SCENARIOS = [J01_calc_clavier, J02_calc_souris, J03_calc_cas, J04_serpent_regles, J05_serpent_partie, J06_serpent_pause, J07_mines_premier_clic,
             J08_mines_parties, J09_mines_pause, J10_briques_regles, J11_briques_niveaux, J12_briques_temps_reel, J13_quatre]
NOMS = [f.__name__ for f in SCENARIOS]


def main():
    global GRAINE, APPS
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', required=False, help='IRCHYS.IMX (sortie de os/faire.sh)')
    ap.add_argument('--apps', default=None, help='dossier des .IRX (défaut : build/os)')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--graine', type=int, default=None, help='autre graine pour les tirages du banc et les parties longues')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join(NOMS))
        return 0
    if not a.noyau or not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX (os/faire.sh le fabrique)')
        return 2
    if not BA.CA.principal_verifie():
        return 2
    GRAINE = a.graine
    if a.apps:
        APPS = os.path.abspath(a.apps)
    choix = [(n, f) for n, f in zip(NOMS, SCENARIOS) if not a.noms or any(n.startswith(x) for x in a.noms)]
    tot_ok, tot, echecs = 0, 0, []
    for n, f in choix:
        print('== %s : %s' % (n, (f.__doc__ or '').strip().split('\n')[0]), flush=True)
        try:
            e = f(os.path.abspath(a.noyau))
            e.fin()
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            print('   ECHEC exception : %s' % ex)
            echecs.append((n, 'exception : %s' % ex))
            tot += 1
            continue
        tot += len(e.res)
        tot_ok += sum(1 for r in e.res if r[0])
        echecs += [(n, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
        sys.stdout.flush()
    print('\n== bilan : %d / %d vérifications OK ; %d échecs' % (tot_ok, tot, len(echecs)))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs else 1


if __name__ == '__main__':
    sys.exit(main())
