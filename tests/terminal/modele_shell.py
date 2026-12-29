#!/usr/bin/env python3
"""modele_shell.py : l'interpréteur du shell d'après le CONTRAT seul (rapports/31_shell.md, rapport 08 §3 et §4, rapport 10), écrit sans lire apps/.

  lexe(ligne)            les jetons d'une ligne (mots, ; && || | & > >>), guillemets et commentaires
  Shell().script(texte)  fait un script comme « sh NOM » : écran, sortie standard, code ; règle de « sh -e » et numéros de ligne
  Shell().ligne(texte)   fait une ligne tapée à l'invite
  calcule(expr, lire)    « let » : 16 bits signés
  Generateur             des scripts au hasard, rendus à la fois pour le Terminal et pour un « sh -e » du PC
  vers_sh / juge_dash    le juge indépendant : dash sur la partie commune du langage

Lancé seul (python3 modele_shell.py [N] [--graine G]) : compare le modèle à dash sur N scripts au hasard et N expressions.

Les choix faits là où le contrat ne tranche pas :
  - les mots réservés (if, then, fi...) ne le sont qu'à la place d'une commande (comme sh) : « echo fi » écrit « fi » ;
  - le remplacement d'une variable hors guillemets est recoupé aux espaces, et un mot devenu vide disparaît (comme sh) ;
  - « let » lit lui-même les noms avec ou sans « $ » : une variable vide vaut 0, même après un « $ » ;
  - « cat » ajoute un LF à un contenu qui n'en finit pas par un (vu sur le Terminal d'avant le shell) ;
  - l'état d'une boucle est celui de la dernière commande de son corps (0 après break ou continue, ou zéro tour), comme sh ;
  - un joker de « for » ne prend que les fichiers (rapport 10, choix N6), sans tenir compte des majuscules."""
import fnmatch
import random
import re
import subprocess
import sys
import tempfile
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modeles8t as MT       # noqa: E402

TUBE_MAX = 16000
MSG_COUPE = 'tube : sortie coupée à %d caractères' % TUBE_MAX
RESERVES = ('if', 'then', 'elif', 'else', 'fi', 'while', 'do', 'done', 'for')
OPERATEURS = (';', '&&', '||', '|', '&')
QUELCONQUE = '§'              # une ligne d'écran dont le contrat ne fixe pas le texte (messages de « test ») : toute ligne non vide


class Faute(Exception):
    """Une faute de construction (§6) : le message, puis, dans un script, « arrêt » à la ligne n."""
    def __init__(self, msg, n, code=2):
        super().__init__(msg)
        self.msg, self.n, self.code = msg, n, code


class Arret(Exception):
    def __init__(self, n, code):
        self.n, self.code = n, code


class Sortir(Exception):
    def __init__(self, code):
        self.code = code


class Rompre(Exception):
    def __init__(self, mot):
        self.mot = mot


class Trop(Exception):
    """Le script fait trop de commandes (le générateur le jette)."""


# ---------------------------------------------------------------- les jetons
class Jeton:
    def __init__(self, sorte, val, n):
        self.sorte, self.val, self.n = sorte, val, n          # sorte : mot (val = [(texte, entre guillemets)]), op, red, nl, fin

    def nu(self):
        """Le texte d'un mot sans aucun guillemet (pour les mots réservés)."""
        if self.sorte == 'mot' and len(self.val) == 1 and not self.val[0][1]:
            return self.val[0][0]
        return None


def lexe(ligne, n=1):
    out, parts, mot = [], [], ''
    i, L = 0, len(ligne)

    def finir():
        nonlocal parts, mot
        if mot:
            parts.append((mot, False))
            mot = ''
        if parts:
            out.append(Jeton('mot', parts, n))
            parts = []
    while i < L:
        c = ligne[i]
        if c == '"':
            j = ligne.find('"', i + 1)
            if j < 0:
                raise Faute('guillemet non fermé', n)
            if mot:
                parts.append((mot, False))
                mot = ''
            parts.append((ligne[i + 1:j], True))
            i = j + 1
            continue
        if c == ' ':
            finir()
        elif c == '#' and not mot and not parts:
            break
        elif c in ';&|':
            finir()
            d = ligne[i:i + 2]
            if d in ('&&', '||'):
                out.append(Jeton('op', d, n))
                i += 2
                continue
            out.append(Jeton('op', c, n))
        elif c == '>':
            finir()
            d = '>>' if ligne[i:i + 2] == '>>' else '>'
            out.append(Jeton('red', d, n))
            i += len(d)
            continue
        else:
            mot += c
        i += 1
    finir()
    return out


# ---------------------------------------------------------------- l'analyse (une instruction à la fois : « contrôlé au moment où il tourne »)
class Simple:
    def __init__(self, mots, reds, n):
        self.mots, self.reds, self.n = mots, reds, n


class Si:
    def __init__(self, n):
        self.n, self.branches, self.sinon = n, [], None


class Tant:
    def __init__(self, n):
        self.n, self.cond, self.corps = n, None, None


class Pour:
    def __init__(self, n):
        self.n, self.var, self.mots, self.corps = n, None, [], None


class Analyse:
    def __init__(self, texte):
        self.lignes = texte.split('\n')
        if self.lignes and self.lignes[-1] == '':
            self.lignes.pop()
        self.no, self.tampon, self.prof = 0, [], 0

    def voir(self):
        while not self.tampon:
            if self.no >= len(self.lignes):
                return Jeton('fin', None, max(self.no, 1))
            self.no += 1
            self.tampon = lexe(self.lignes[self.no - 1].rstrip('\r'), self.no) + [Jeton('nl', None, self.no)]
        return self.tampon[0]

    def prendre(self):
        j = self.voir()
        if self.tampon:
            self.tampon.pop(0)
        return j

    def sauter(self, ops=()):
        while self.voir().sorte == 'nl' or (self.voir().sorte == 'op' and self.voir().val in ops):
            self.prendre()

    def instruction(self):
        """La prochaine suite « a && b || c », ou None à la fin. Rend (liste, finie par & ?)."""
        while self.voir().sorte == 'nl':
            self.prendre()
        if self.voir().sorte == 'fin':
            return None
        a = self.suite()
        j = self.voir()
        fond = False
        if j.sorte == 'op' and j.val in (';', '&'):
            fond = j.val == '&'
            self.prendre()
        elif j.sorte not in ('nl', 'fin'):
            raise Faute('%s : pas à sa place' % self.nom(j), j.n)
        return a, fond

    @staticmethod
    def nom(j):
        if j.sorte == 'mot':
            return ''.join(t for t, q in j.val)
        return str(j.val)

    def suite(self):
        """[(op d'avant, tube)] ; tube = liste de commandes."""
        out, op = [], None
        while True:
            tube = [self.commande(op)]
            while self.voir().sorte == 'op' and self.voir().val == '|':
                self.prendre()
                self.apres_op()
                tube.append(self.commande('|'))
            out.append((op, tube))
            j = self.voir()
            if j.sorte == 'op' and j.val in ('&&', '||'):
                op = j.val
                self.prendre()
                self.apres_op()
            else:
                return out

    def apres_op(self):
        """v1.2 : après « && », « || » ou « | » en fin de ligne, la commande est à la ligne suivante."""
        while self.voir().sorte == 'nl':
            self.prendre()

    def commande(self, avant):
        j = self.voir()
        if j.sorte in ('nl', 'fin', 'op'):
            mot = avant if avant else self.nom(j)
            if j.sorte == 'op' and not avant:
                mot = j.val
            raise Faute('%s : pas à sa place' % mot, j.n)
        nu = j.nu()
        if nu in ('if', 'while', 'for'):
            self.prendre()
            self.prof += 1
            if self.prof > 8:                 # v1.2 : un bloc est lu en entier avant de commencer
                raise Faute('trop de blocs (8 au plus)', j.n)
            try:
                c = {'if': self.si, 'while': self.tant, 'for': self.pour}[nu](j.n)
            finally:
                self.prof -= 1
            return c
        if nu in RESERVES:
            raise Faute('%s : pas à sa place' % nu, j.n)
        mots, reds = [], []
        while self.voir().sorte in ('mot', 'red'):
            j = self.prendre()
            if j.sorte == 'mot':
                mots.append(j.val)
            else:
                c = self.voir()
                if c.sorte != 'mot':
                    raise Faute('%s : pas à sa place' % j.val, j.n)
                reds.append((j.val, self.prendre().val))
        return Simple(mots, reds, mots and j.n or j.n)

    def condition(self, mot, manque):
        """La LISTE d'un if, elif ou while, jusqu'à « then » / « do » ou la fin de la ligne."""
        out = []
        while True:
            j = self.voir()
            if j.sorte in ('nl', 'fin'):
                break
            if j.nu() == mot and out:
                break
            if j.sorte == 'mot' and j.nu() in ('fi', 'done'):
                raise Faute(manque, j.n)          # sur une seule ligne sans then / do : le contrat ne fixe pas le message
            out.append(self.suite())
            j = self.voir()
            if j.sorte == 'op' and j.val == ';':
                self.prendre()
            elif j.sorte not in ('nl', 'fin'):
                raise Faute('%s : pas à sa place' % self.nom(j), j.n)
        if not out:
            raise Faute('%s : pas à sa place' % self.nom(self.voir()), self.voir().n)
        self.sauter()
        if self.voir().nu() == mot:
            self.prendre()
        return out

    def corps(self, fins, manque):
        out = []
        while True:
            self.sauter((';',) if out == [] else ())
            j = self.voir()
            if j.sorte == 'fin':
                raise Faute(manque, j.n)
            if j.nu() in fins:
                self.prendre()
                return out, j.nu()
            a = self.suite()
            out.append(a)
            j = self.voir()
            if j.sorte == 'op' and j.val in (';', '&'):
                self.prendre()
            elif j.sorte not in ('nl', 'fin'):
                raise Faute('%s : pas à sa place' % self.nom(j), j.n)

    def si(self, n):
        c = Si(n)
        while True:
            cond = self.condition('then', 'il manque fi')
            corps, fin = self.corps(('elif', 'else', 'fi'), 'il manque fi')
            c.branches.append((cond, corps))
            if fin != 'elif':
                break
        if fin == 'else':
            c.sinon, _ = self.corps(('fi',), 'il manque fi')
        return c

    def tant(self, n):
        c = Tant(n)
        c.cond = self.condition('do', 'il manque done')
        c.corps, _ = self.corps(('done',), 'il manque done')
        return c

    def pour(self, n):
        c = Pour(n)
        v = self.voir()
        if v.sorte != 'mot':
            raise Faute('for : pas à sa place', v.n)
        c.var = self.nom(self.prendre())
        if self.voir().nu() == 'in':
            self.prendre()
        while self.voir().sorte == 'mot':
            c.mots.append(self.prendre().val)
        if self.voir().sorte == 'op' and self.voir().val == ';':
            self.prendre()
        self.sauter()
        if self.voir().nu() == 'do':
            self.prendre()
        c.corps, _ = self.corps(('done',), 'il manque done')
        return c


# ---------------------------------------------------------------- « let »
def s16(v):
    return ((v + 32768) & 0xFFFF) - 32768


class Invalide(Exception):
    pass


class DivZero(Exception):
    pass


def calcule(expr, lire):
    """La valeur de `expr` en 16 bits signés ; lire(NOM) rend le texte d'une variable ('' : 0). Priorités du C, division vers zéro, % du signe du dividende."""
    jetons = re.findall(r'\s*(0[xX][0-9A-Fa-f]+|\d+[A-Za-z_]*|\$?[A-Za-z_][A-Za-z0-9_]*|[-+*/%()]|\S)', expr)
    p = [0]

    def voir():
        return jetons[p[0]] if p[0] < len(jetons) else None

    def prendre():
        t = voir()
        p[0] += 1
        return t

    def primaire():
        t = prendre()
        if t is None:
            raise Invalide()
        if t == '-':
            return ('neg', primaire())
        if t == '(':
            v = somme()
            if prendre() != ')':
                raise Invalide()
            return v
        if re.fullmatch(r'0[xX][0-9A-Fa-f]+', t):
            return ('n', s16(int(t, 16)))
        if re.fullmatch(r'\d+', t):
            return ('n', s16(int(t)))
        if re.fullmatch(r'\$?[A-Za-z_][A-Za-z0-9_]*', t):
            return ('v', t.lstrip('$'))
        raise Invalide()

    def terme():
        v = primaire()
        while voir() in ('*', '/', '%'):
            v = (prendre(), v, primaire())
        return v

    def somme():
        v = terme()
        while voir() in ('+', '-'):
            v = (prendre(), v, terme())
        return v

    arbre = somme()
    if voir() is not None:
        raise Invalide()

    def val(a):
        if a[0] == 'n':
            return a[1]
        if a[0] == 'v':
            t = lire(a[1])
            if t == '':
                return 0
            if re.fullmatch(r'-?\d+', t):
                return s16(int(t))
            raise Invalide()
        if a[0] == 'neg':
            return s16(-val(a[1]))
        x, y = val(a[1]), val(a[2])
        if a[0] == '+':
            return s16(x + y)
        if a[0] == '-':
            return s16(x - y)
        if a[0] == '*':
            return s16(x * y)
        if y == 0:
            raise DivZero()
        q = abs(x) // abs(y)
        q = q if (x < 0) == (y < 0) else -q
        return s16(q if a[0] == '/' else x - y * q)
    return val(arbre)


# ---------------------------------------------------------------- l'exécution
NOM_VALIDE = re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,7}')


class Shell:
    def __init__(self, fichiers=None, dossiers=(), entrees=(), budget=3000):
        self.f = {k.upper(): v for k, v in (fichiers or {}).items()}
        self.d = {x.upper() for x in dossiers}
        self.vars = {}                  # NOM majuscule -> valeur, dans l'ordre de création
        self.etat = 0
        self.ecran = bytearray()        # tout ce qui va à l'écran (sortie et messages)
        self.std = bytearray()          # la sortie standard seule (comparée à dash)
        self.cible = [None]             # la pile des destinations de la sortie : None = l'écran
        self.entree = [None]            # l'entrée de la commande en cours (tube)
        self.args = []
        self.lectures = list(entrees)   # les lignes que « read » recevra (None : fin de l'entrée)
        self.boucles = 0
        self.budget = budget

    # ---- écrire
    def ecrit(self, s):
        b = s if isinstance(s, (bytes, bytearray)) else s.encode('latin-1')
        if self.cible[-1] is None:
            self.ecran += b
            self.std += b
        else:
            self.cible[-1] += b

    def message(self, s):
        if self.ecran and not self.ecran.endswith(b'\n'):
            self.ecran += b'\n'
        self.ecran += s.encode('latin-1') + b'\n'

    def lignes(self):
        return MT.ecran(bytes(self.ecran))

    # ---- variables et mots
    def lire_var(self, nom):
        if nom == '?':
            return str(self.etat)
        if nom.isdigit():
            i = int(nom)
            return self.args[i] if i < len(self.args) else ''
        return self.vars.get(nom.upper(), '')

    def poser(self, nom, val, n):
        if not NOM_VALIDE.fullmatch(nom):
            self.message('%s : variable invalide' % nom)
            return 2
        if len(val) > 40:
            self.message('%s : valeur trop longue (40 au plus)' % nom)
            return 2
        if nom.upper() not in self.vars and len(self.vars) >= 16:
            self.message('trop de variables (16 au plus)')
            return 1
        self.vars[nom.upper()] = val
        return 0

    def subst(self, t):
        return re.sub(r'\$(\?|\d|[A-Za-z_][A-Za-z0-9_]*)', lambda m: self.lire_var(m.group(1)), t)

    def developper(self, mots):
        """[(mot, joker permis)] après remplacement des variables."""
        out = []
        for parts in mots:
            cur, joker, existe = '', False, False
            for t, q in parts:
                v = self.subst(t)
                if q:
                    cur += v
                    existe = True
                    continue
                if v == t:
                    cur += v
                    existe = True
                    joker = joker or '*' in v or '?' in v
                    continue
                morceaux = v.split(' ')
                for k, m in enumerate(morceaux):
                    if k and existe:
                        out.append((cur, joker))
                        cur, joker, existe = '', False, False
                    if m:
                        cur += m
                        existe = True
                        joker = joker or '*' in m or '?' in m
            if existe:
                out.append((cur, joker))
        return out

    def jokers(self, motif):
        """Les fichiers qui répondent à `motif` (dernier nom du chemin), dans l'ordre de la carte (celui du dictionnaire)."""
        dossier, _, base = motif.rpartition('/')
        pre = dossier + '/' if dossier else ''
        out = []
        for k in self.f:
            d, _, b = k.rpartition('/')
            if d == dossier.upper() and fnmatch.fnmatchcase(b, base.upper().replace('[', '[[]')):
                out.append(pre + b)
        return out

    # ---- faire
    def script(self, texte, args=('S',)):
        """« sh » : rend le code ; l'écran et la sortie sont dans self."""
        anciens, self.args = self.args, list(args)
        try:
            a = Analyse(texte)
            try:
                while True:
                    s = a.instruction()
                    if s is None:
                        return self.etat
                    self.faire(s[0], script=True, cond=False, fond=s[1])
            except Faute as e:
                self.message(e.msg)
                self.etat = e.code
                self.message('sh : %s ligne %d : arrêt (code %d)' % (args[0], e.n, e.code))
            except Arret as e:
                self.etat = e.code
                self.message('sh : %s ligne %d : arrêt (code %d)' % (args[0], e.n, e.code))
            except Sortir as e:
                self.etat = e.code
            return self.etat
        finally:
            self.args = anciens
            self.boucles = 0

    def ligne(self, texte):
        """Une ligne à l'invite : un bloc pas fermé donne l'erreur et rien n'est fait."""
        try:
            a = Analyse(texte)
            tout = []
            while True:
                s = a.instruction()
                if s is None:
                    break
                tout.append(s)
            for s, fond in tout:
                self.faire(s, script=False, cond=False, fond=fond)
        except Faute as e:
            self.message(e.msg)
            self.etat = e.code
        except Sortir as e:
            self.etat = e.code
        self.boucles = 0
        return self.etat

    def faire(self, suite, script, cond, fond=False):
        for i, (op, tube) in enumerate(suite):
            if (op == '&&' and self.etat != 0) or (op == '||' and self.etat == 0):
                continue
            dernier = i == len(suite) - 1
            self.etat = self.tube(tube, script, cond or not dernier, fond)
            compose = len(tube) == 1 and not isinstance(tube[0], Simple)
            if script and not cond and dernier and self.etat != 0 and not compose:
                raise Arret(tube[-1].n, self.etat)

    def liste(self, L, script, cond):
        for s in L:
            self.faire(s, script, cond)

    @staticmethod
    def premier(c):
        if isinstance(c, Simple):
            return ''.join(t for t, q in c.mots[0]) if c.mots else ''
        return {Si: 'if', Tant: 'while', Pour: 'for'}.get(type(c), 'if')

    def tube(self, tube, script, cond, fond):
        if len(tube) == 1:
            return self.commande(tube[0], script, cond, fond)
        for k, c in enumerate(tube):
            nom = self.premier(c)
            interdit = (not isinstance(c, Simple) or nom.lower() in ('cc', 'as', 'cd', 'sh', 'exit') or re.match(r'[^=]*=', nom)
                        or (fond and k == len(tube) - 1))
            if interdit:
                self.message('%s : pas dans un tube' % (nom.lower() if isinstance(c, Simple) else nom))
                return 2
        donnee, code = None, 0
        for k, c in enumerate(tube):
            self.entree.append(donnee)
            if k < len(tube) - 1:
                self.cible.append(bytearray())
            try:
                code = self.commande(c, script, cond, False)
            finally:
                self.entree.pop()
                if k < len(tube) - 1:
                    donnee = bytes(self.cible.pop())
                    if len(donnee) > TUBE_MAX:
                        donnee = donnee[:TUBE_MAX]
                        self.message(MSG_COUPE)
            self.etat = code
        return code

    def commande(self, c, script, cond, fond):
        self.budget -= 1
        if self.budget < 0:
            raise Trop()
        if isinstance(c, Si):
            for cnd, corps in c.branches:
                self.liste(cnd, script, True)
                if self.etat == 0:
                    self.etat = 0
                    self.liste(corps, script, cond)
                    return self.etat if corps else 0
            if c.sinon:
                self.liste(c.sinon, script, cond)
                return self.etat
            return 0
        if isinstance(c, Tant):
            code = 0
            while True:
                self.liste(c.cond, script, True)
                if self.etat != 0:
                    return code
                r = self.tour(c.corps, script, cond)
                code = 0 if r else self.etat
                if r == 'break':
                    return 0
                self.budget -= 1
                if self.budget < 0:
                    raise Trop()
        if isinstance(c, Pour):
            if not NOM_VALIDE.fullmatch(c.var):
                self.message('%s : variable invalide' % c.var)
                if script and not cond:
                    raise Arret(c.n, 2)
                return 2
            mots = []
            for m, joker in self.developper(c.mots):
                mots += self.jokers(m) if joker else [m]
            code = 0
            for m in mots:
                self.poser(c.var, m, c.n)
                r = self.tour(c.corps, script, cond)
                code = 0 if r else self.etat
                if r == 'break':
                    return 0
            return code
        return self.simple(c, fond)

    def tour(self, corps, script, cond):
        self.boucles += 1
        try:
            self.liste(corps, script, cond)
        except Rompre as e:
            self.etat = 0
            return e.mot
        finally:
            self.boucles -= 1
        return ''

    def simple(self, c, fond):
        if len(c.reds) > 1:
            self.message('une seule redirection')
            return 2
        # l'affectation : « NOM=valeur » seul sur la commande
        if len(c.mots) == 1 and not c.mots[0][0][1] and '=' in c.mots[0][0][0]:
            nom = c.mots[0][0][0].split('=')[0]
            val = self.subst(''.join(t for t, q in c.mots[0]).split('=', 1)[1])
            return self.poser(nom, val, c.n)
        mots = self.developper(c.mots)
        cible = None
        if c.reds:
            d = self.developper([c.reds[0][1]])
            cible = d[0][0].upper() if d else ''
            if cible in self.d:
                self.message("%s : c'est un dossier" % cible)
                return 1
            self.cible.append(bytearray(self.f.get(cible, b'') if c.reds[0][0] == '>>' else b''))
        try:
            return self.interne(mots, c, fond) if mots else 0
        finally:
            if cible is not None:
                self.f[cible] = bytes(self.cible.pop())

    def interne(self, mots, c, fond):
        cmd, a = mots[0][0].lower(), [m for m, j in mots[1:]]
        if fond:
            return 0
        if cmd == 'echo':
            self.ecrit(' '.join(a) + '\n')
            return 0
        if cmd == 'true':
            return 0
        if cmd == 'false':
            return 1
        if cmd in ('test', '['):
            return self.test(cmd, a)
        if cmd == 'efface':
            del self.ecran[:]
            return 0
        if cmd in ('break', 'continue'):
            if not self.boucles:
                raise Faute('%s : pas à sa place' % cmd, c.n)
            raise Rompre(cmd)
        if cmd == 'exit':
            raise Sortir(int(a[0]) if a else 0)
        if cmd == 'let':
            return self.let(c)
        if cmd == 'read':
            if not a:
                self.message('read : il manque un argument')
                return 2
            if not NOM_VALIDE.fullmatch(a[0]):
                self.message('%s : variable invalide' % a[0])
                return 2
            t = self.lectures.pop(0) if self.lectures else None
            if t is None:
                return 1
            self.ecran += t.encode('latin-1') + b'\n'          # ce qu'on tape se voit
            return self.poser(a[0], t[:40], c.n)
        if cmd == 'set':
            for k, v in self.vars.items():
                self.ecrit('%s=%s\n' % (k, v))
            return 0
        if cmd == 'unset':
            if not a:
                self.message('unset : il manque un argument')
                return 2
            self.vars.pop(a[0].upper(), None)
            return 0
        if cmd in ('cat', 'wc', 'grep', 'head', 'tail', 'hexdump'):
            return self.filtre(cmd, mots[1:])
        self.message('%s : commande inconnue' % cmd)
        return 127

    def let(self, c):
        # la suite de la ligne, telle qu'écrite (les « $ » sont lus par let)
        t = ' '.join(''.join(x for x, q in parts) for parts in c.mots[1:])
        if '=' not in t:
            self.message('expression invalide')
            return 2
        nom, expr = t.split('=', 1)
        if not NOM_VALIDE.fullmatch(nom):
            self.message('%s : variable invalide' % nom)
            return 2
        try:
            v = calcule(expr, self.lire_var)
        except Invalide:
            self.message('expression invalide')
            return 2
        except DivZero:
            self.message('division par zéro')
            return 1
        return self.poser(nom, str(v), c.n)

    def test(self, cmd, a):
        def faux_ecrit():
            self.message(QUELCONQUE)
            return 2
        if cmd == '[':
            if not a or a[-1] != ']':
                return faux_ecrit()
            a = a[:-1]
        non = False
        while len(a) > 1 and a[0] == '!':
            non, a = not non, a[1:]
        if len(a) == 2 and a[0] in ('-f', '-d', '-e', '-n', '-z'):
            k = a[1].upper()
            r = {'-f': k in self.f, '-d': k in self.d, '-e': k in self.f or k in self.d, '-n': a[1] != '', '-z': a[1] == ''}[a[0]]
        elif len(a) == 3 and a[1] in ('=', '!='):
            r = (a[0] == a[2]) == (a[1] == '=')
        elif len(a) == 3 and a[1] in ('-eq', '-ne', '-lt', '-le', '-gt', '-ge'):
            if not all(re.fullmatch(r'-?\d+', x) and -32768 <= int(x) <= 32767 for x in (a[0], a[2])):
                return faux_ecrit()
            x, y = int(a[0]), int(a[2])
            r = {'-eq': x == y, '-ne': x != y, '-lt': x < y, '-le': x <= y, '-gt': x > y, '-ge': x >= y}[a[1]]
        else:
            return faux_ecrit()
        return 0 if r != non else 1

    def filtre(self, cmd, mots):
        opts, n = set(), None
        a = list(mots)
        while a and a[0][0].startswith('-') and len(a[0][0]) > 1:
            o = a.pop(0)[0][1:]
            if o == 'n' and cmd in ('head', 'tail', 'hexdump'):
                n = int(a.pop(0)[0])
            else:
                opts |= set(o)
        motif = None
        if cmd == 'grep':
            if not a:
                self.message('grep : il manque un argument')
                return 2
            motif = a.pop(0)[0]
        noms, erreur = [], 0
        for m, joker in a:
            r = self.jokers(m) if joker else [m.upper()]
            if not r:
                self.message('%s : fichier introuvable' % m)
                erreur = 1
            noms += r
        donnees = []
        for nom in noms:
            if nom.upper() in self.f:
                donnees.append((nom, self.f[nom.upper()]))
            else:
                self.message('%s : fichier introuvable' % nom)
                erreur = 1
        if not a:
            if self.entree[-1] is None:
                self.message('%s : il manque le nom du fichier' % cmd)
                return 2
            donnees = [('', self.entree[-1])]
        if cmd == 'cat':
            for _, d in donnees:
                self.ecrit(d if not d or d.endswith(b'\n') else d + b'\n')          # comme le « cat » d'aujourd'hui (observé) : un LF à la fin s'il manque
            return erreur
        if cmd == 'wc':
            L = MT.wc_sortie(donnees)
            self.ecrit(''.join(x.rstrip() + '\n' for x in L))
            return erreur
        if cmd == 'grep':
            s, code = MT.grep_modele(donnees, motif.encode('latin-1'), 'i' in opts, 'n' in opts, 'v' in opts, 'c' in opts)
            self.ecrit(s)
            return 2 if erreur else code
        for _, d in donnees:
            if cmd == 'head':
                self.ecrit(MT.head_modele(d, 10 if n is None else n))
            elif cmd == 'tail':
                self.ecrit(MT.tail_modele(d, 10 if n is None else n))
            else:
                self.ecrit(MT.hexdump_modele(d, n))
        return erreur


# ---------------------------------------------------------------- les scripts au hasard
class N:
    """Un nœud du script au hasard : ('s', texte IM-1, texte sh), ('if', [(cond, corps)], sinon), ('while', k, n, corps), ('for', var, mots, corps)."""
    def __init__(self, *v):
        self.v = v


class Generateur:
    MOTS = ['un', 'deux', 'trois', 'a', 'bb', 'Z9', 'x.y', 'oui', 'non']
    CITES = ['"a;b"', '"x | y"', '"p && q"', '"m || n"', '"d  e"', '"#non"', '"a > b"', '"fi"', '"; done"', '"&"']

    def __init__(self, graine, jokers=('*.Q', 'B?.Q', '*.ZZ', 'a*.q')):
        self.r = random.Random(graine)
        self.jokers = jokers

    def valeur(self):
        r = self.r
        return r.choice([str(r.randint(0, 9)), r.choice(self.MOTS), r.choice(['A', 'B', 'C', 'D']).join(['$', ''])])

    def mot(self, prof):
        r = self.r
        k = r.random()
        if k < 0.3:
            return r.choice(self.MOTS)
        if k < 0.55:
            return '$' + r.choice('ABCD')
        if k < 0.6:
            return r.choice(['$N', '$M'])
        if k < 0.65:
            return '$?'
        if k < 0.8:
            return r.choice(self.CITES)
        if k < 0.9 and prof:
            return '$K%d' % r.randint(1, prof)
        return '"<$%s>"' % r.choice('ABCD')

    def elementaire(self, prof, boucle, test_seul=False):
        r = self.r
        k = r.random()
        if test_seul or k < 0.2:
            a, op = '$' + r.choice('ABCD'), r.choice(['=', '!='])
            forme = r.choice(['test', 'test', 'crochet', 'vide', 'num', 'non', 'vf'])
            if forme == 'vf':
                t = r.choice(['true', 'false'])
            elif forme == 'vide':
                t = 'test %s "%s"' % (r.choice(['-n', '-z']), r.choice(['$A', '$B', '', 'q']))
            elif forme == 'num':
                v = '$K%d' % r.randint(1, prof) if prof else str(r.randint(-5, 5))
                t = 'test "%s" %s %d' % (v, r.choice(['-eq', '-ne', '-lt', '-le', '-gt', '-ge']), r.randint(0, 3))
                if prof and r.random() < 0.5:
                    t = 'test $?  -ne 99'.replace('  ', ' ') if r.random() < 0.1 else t
            elif forme == 'crochet':
                t = '[ "%s" %s %s ]' % (a, op, r.choice(self.MOTS + ['1', '2']))
            elif forme == 'non':
                t = 'test ! "%s" %s %s' % (a, op, r.choice(self.MOTS + ['1', '2']))
            else:
                t = 'test "%s" %s "%s"' % (a, op, r.choice(self.MOTS + ['1', '2', '$B']))
            return (t, t)
        if k < 0.55:
            t = 'echo ' + ' '.join(self.mot(prof) for _ in range(r.randint(0, 3)))
            return (t.rstrip(), t.rstrip())
        if k < 0.68:
            v = r.choice('ABCD')
            val = r.choice([str(r.randint(0, 9)), r.choice(self.MOTS), r.choice(self.CITES), '$' + r.choice('ABCD'), ''])
            return ('%s=%s' % (v, val),) * 2
        if k < 0.76:                  # « let » sur des nombres seulement : N n'est changé que par let (dash arrête tout sur un texte)
            v = r.choice('NNM')
            e = '%s%s%d' % (r.choice(['N', 'N', str(r.randint(0, 9))]), r.choice('+-'), r.randint(0, 9))
            return ('let %s=%s' % (v, e), '%s=$((%s))' % (v, e))
        if k < 0.84 and boucle:
            t = r.choice(['break', 'continue'])
            return (t, t)
        if k < 0.93:
            return ('false', 'false')
        return ('true', 'true')

    def chaine(self, prof, boucle):
        """Une ligne « a && b || c »."""
        r = self.r
        n = r.choice([1, 1, 1, 2, 2, 3, 4])
        im, sh = [], []
        for i in range(n):
            e = self.elementaire(prof, boucle, test_seul=(n > 1 and i == 0 and r.random() < 0.7))
            if i:
                op = r.choice(['&&', '||'])
                sep = r.choice([' %s ', '%s']) % op if op != '|' else op
                im.append(sep)
                sh.append(' %s ' % op)
            im.append(e[0])
            sh.append(e[1])
        t_im, t_sh = ''.join(im), ''.join(sh)
        # un échec sans « || » arrête le script : on le protège le plus souvent
        if t_im == 'false' or (n == 1 and t_im.startswith(('test', '['))):
            if r.random() < 0.9:
                t_im += ' || echo f$?'
                t_sh += ' || echo f$?'
        return N('s', t_im, t_sh)

    def liste_cond(self, prof, boucle):
        r = self.r
        e = self.elementaire(prof, False, test_seul=True)
        if r.random() < 0.3:
            f = self.elementaire(prof, False, test_seul=r.random() < 0.5)
            sep = r.choice([' ; ', ' && ', ' || ', ';', '&&', '||'])
            return (e[0] + sep + f[0], e[1] + ' ' + sep.strip() + ' ' + f[1])
        return e

    def bloc(self, prof, boucle, max_prof):
        """Un bloc à la profondeur prof + 1."""
        r = self.r
        k = r.choice(['if', 'if', 'while', 'for'])
        d = prof + 1
        if k == 'if':
            br = [(self.liste_cond(prof, boucle), self.corps(d, boucle, max_prof))]
            while r.random() < 0.3 and len(br) < 3:
                br.append((self.liste_cond(prof, boucle), self.corps(d, boucle, max_prof)))
            return N('if', br, self.corps(d, boucle, max_prof) if r.random() < 0.4 else None)
        if k == 'while':
            return N('while', d, r.choice([0, 1, 2, 2, 3]), self.corps(d, True, max_prof))
        mots = []
        forme = r.random()
        if forme < 0.2:
            mots = [r.choice(self.jokers)]
        elif forme < 0.3:
            mots = ['$L']
        else:
            mots = [r.choice(self.MOTS + ['$A', '"s t"', '"a;b"', '1', '2']) for _ in range(r.choice([0, 1, 2, 2, 3]))]
        return N('for', d, mots, self.corps(d, True, max_prof))

    def corps(self, prof, boucle, max_prof):
        r = self.r
        out = []
        for _ in range(r.choice([1, 1, 2, 2, 3])):
            if prof < max_prof and r.random() < 0.3:
                out.append(self.bloc(prof, boucle, max_prof))
            else:
                out.append(self.chaine(prof, boucle))
        return out

    def arbre(self, max_prof=3, profond=0, faute=False):
        r = self.r
        tete = ['A=%s' % r.randint(0, 3), 'B=%s' % r.choice(self.MOTS), 'C=%s' % r.randint(0, 3), 'D=""', 'L="p q  r"', 'N=1', 'M=2'] + ['K%d=0' % d for d in range(1, 9)]       # les variables sont celles du Terminal : un script d'avant en a laissé
        out = [N('s', t, t) for t in tete]
        for _ in range(r.randint(2, 5)):
            if r.random() < 0.55:
                out.append(self.bloc(0, False, max_prof))
            else:
                out.append(self.chaine(0, False))
        if profond:                      # une colonne de `profond` blocs
            c = [N('s', 'echo fond $K1 $?', 'echo fond $K1 $?')]
            for d in range(profond, 0, -1):
                k = r.choice(['if', 'while', 'for'])
                avant = [N('s', 'echo n%d' % d, 'echo n%d' % d)] if r.random() < 0.3 else []
                if k == 'if':
                    n = N('if', [(('true', 'true'), avant + c)], None)
                elif k == 'while':
                    n = N('while', d, 1, avant + c)
                else:
                    n = N('for', d, ['w'], avant + c)
                c = [n]
            # les K des niveaux « if » doivent exister pour $K1
            out += [N('s', 'K1=0', 'K1=0')] + c
        if faute:
            t = r.choice(['fi', 'done', 'else', 'then', 'do', 'elif', 'break', 'continue', 'false', '&& echo z', 'echo z &&',
                          'cat NEANT', 'test 1 -eq z'])
            sh = {'fi': 'fi', 'done': 'done', 'break': 'false', 'continue': 'false'}.get(t, t)
            out.insert(r.randint(5, len(out)), N('s', t, sh if t in ('false', 'cat NEANT') else '__FAUTE__'))
        out.append(N('s', 'echo fin $?', 'echo fin $?'))
        return out

    # ---- rendre
    def im1(self, arbre):
        """Le texte pour le Terminal (avec then / do facultatifs, des « ; », des commentaires)."""
        r = self.r
        out = []

        def ouvre(tete, mot, ind):
            f = r.choice(['suite', 'nu', 'seul'])
            if f == 'suite':
                out.append('%s%s; %s' % (ind, tete, mot))
            elif f == 'nu':
                out.append(ind + tete)
            else:
                out.append(ind + tete)
                out.append(ind + mot)

        def liste(L, ind):
            for x in L:
                k = x.v[0]
                if k == 's':
                    out.append(ind + x.v[1] + (r.choice([' # c ; | && fin', ';']) if r.random() < 0.05 else ''))
                elif k == 'if':
                    for i, (cond, corps) in enumerate(x.v[1]):
                        ouvre(('if ' if i == 0 else 'elif ') + cond[0], 'then', ind)
                        liste(corps, ind + ' ')
                    if x.v[2] is not None:
                        out.append(ind + 'else')
                        liste(x.v[2], ind + ' ')
                    out.append(ind + 'fi')
                elif k == 'while':
                    d, n, corps = x.v[1:]
                    out.append(ind + 'K%d=0' % d)
                    ouvre('while test $K%d -lt %d' % (d, n), 'do', ind)
                    out.append(ind + ' let K%d=K%d+1' % (d, d))
                    liste(corps, ind + ' ')
                    out.append(ind + 'done')
                else:
                    d, mots, corps = x.v[1:]
                    ouvre(' '.join(['for K%d in' % d] + mots), 'do', ind)
                    liste(corps, ind + ' ')
                    out.append(ind + 'done')
        liste(arbre, '')
        return '\n'.join(out) + '\n'

    def sh(self, arbre):
        out = []

        def liste(L):
            for x in L:
                k = x.v[0]
                if k == 's':
                    out.append(x.v[2])
                elif k == 'if':
                    for i, (cond, corps) in enumerate(x.v[1]):
                        out.append('%s %s; then' % ('if' if i == 0 else 'elif', cond[1]))
                        liste(corps)
                    if x.v[2] is not None:
                        out.append('else')
                        liste(x.v[2])
                    out.append('fi')
                elif k == 'while':
                    d, n, corps = x.v[1:]
                    out.append('K%d=0' % d)
                    out.append('while test $K%d -lt %d; do' % (d, n))
                    out.append('K%d=$((K%d+1))' % (d, d))
                    liste(corps)
                    out.append('done')
                else:
                    d, mots, corps = x.v[1:]
                    out.append(' '.join(['for K%d in' % d] + [m for m in mots if m != '*.ZZ']) + '; do')       # sans réponse : zéro tour (dash garde « *.ZZ »)
                    liste(corps)
                    out.append('done')
        liste(arbre)
        return '\n'.join(out) + '\n'


def lignes_sh(texte):
    return texte


def hasard(graine, fichiers, max_prof=3, profond=0, faute=False, lignes_max=17, budget=120):
    """Un script au hasard qui tient dans un script (2 048 caractères) et dont l'écran tient sur la fenêtre. Rend (texte IM-1, texte sh, modèle après, graine prise)."""
    for essai in range(3000):
        g = Generateur(graine * 1000 + essai)
        a = g.arbre(max_prof=max_prof, profond=profond, faute=faute)
        im, sh = g.im1(a), g.sh(a)
        if len(im) > 2000 or any(len(l) > 100 or len(l.split()) > 14 for l in im.split('\n')):
            continue
        m = Shell(fichiers, budget=budget)
        try:
            m.script(im, args=('R',))
        except Trop:
            continue
        L = m.lignes()
        if len(L) > lignes_max or any(len(x) > 72 for x in L) or len(L) < 2:
            continue
        return im, sh, m, graine * 1000 + essai
    raise RuntimeError('aucun script acceptable pour la graine %d' % graine)


# ---------------------------------------------------------------- le juge : dash
def juge_dash(sh_texte, fichiers):
    """(lignes de la sortie standard, code) de « dash -e » ; une ligne « __FAUTE__ » y vaut une erreur de construction (arrêt, code 2)."""
    sh_texte = sh_texte.replace('__FAUTE__', 'exit 2')
    with tempfile.TemporaryDirectory() as d:
        for n, v in fichiers.items():
            open(os.path.join(d, n), 'wb').write(v)
        p = os.path.join(d, '.s')
        open(p, 'w').write(sh_texte)
        r = subprocess.run(['dash', '-e', p], cwd=d, capture_output=True, timeout=20, env=dict(os.environ, LC_ALL='C'))
    return MT.ecran(r.stdout), r.returncode


FICHIERS_JOKERS = {'AA.Q': b'a\n', 'AB.Q': b'b\n', 'B1.Q': b'c\n', 'B2.Q': b'd\n', 'C.Q': b'e\n'}          # dans l'ordre alphabétique : dash trie, le Terminal suit la carte


def compare_dash(n, graine=1):
    """Compare le modèle à dash sur n scripts au hasard ; rend la liste des différences."""
    mal = []
    for k in range(n):
        im, sh, m, g = hasard(graine * 100000 + k, FICHIERS_JOKERS, max_prof=3 if k % 3 else 6, profond=8 if k % 7 == 0 else 0,
                              faute=k % 4 == 0, lignes_max=60, budget=400)
        # dash ne connaît que les noms en majuscules de la carte : « a*.q » n'y répond pas
        if 'a*.q' in im:
            continue
        try:
            L, code = juge_dash(sh, FICHIERS_JOKERS)
        except subprocess.TimeoutExpired:
            continue
        if L != MT.ecran(bytes(m.std)) or code != m.etat:
            mal.append((g, im, sh, MT.ecran(bytes(m.std)), m.etat, L, code))
    return mal


def expression(r, noms, prof=0):
    """Une expression au hasard pour let (au plus une quarantaine de caractères)."""
    def feuille():
        k = r.random()
        if k < 0.3:
            return ('$' if r.random() < 0.5 else '') + r.choice(noms)
        if k < 0.45:
            return r.choice(['0x%X', '0x%x', '0X%04X']) % r.choice([0, 1, 0x7FFF, 0x8000, 0xFFFF, 0x100, r.randrange(65536)])
        return str(r.choice([0, 1, 2, 3, 7, 10, 100, 181, 182, 255, 256, 1000, 32767, r.randrange(32768), r.randrange(32768)]))

    def un(p):
        k = r.random()
        if p < 2 and k < 0.2:
            return '(%s)' % som(p + 1)
        if k < 0.3:
            return '-' + ('(%s)' % som(p + 1) if p < 2 and r.random() < 0.3 else feuille().replace('-', ''))
        return feuille()

    def som(p):
        t = un(p)
        for _ in range(r.choice([0, 1, 1, 2, 3] if p == 0 else [0, 1, 1])):
            t += r.choice(['%s', '%s', '%s', ' %s ']) % r.choice('+-*/%') + un(p)
        return t
    while True:
        t = som(0)
        if len(t) <= 32 and '--' not in t and '- -' not in t and len(t.split()) <= 5:
            return t


def compare_dash_let(n, graine=1):
    """Le calcul du modèle contre « $((...)) » de dash ramené à 16 bits après CHAQUE opération (dash calcule sur 64 bits : on lui fait faire une opération à la fois
    n'est pas possible ; on ne compare donc que les expressions sans débordement intermédiaire)."""
    r = random.Random(graine)
    mal, vus = [], 0
    while vus < n:
        e = expression(r, ['P', 'Q'])
        vals = {'P': str(r.randint(-50, 50)), 'Q': str(r.randint(-50, 50))}
        try:
            v = calcule(e, vals.get)
        except (DivZero, Invalide):
            continue
        large = calcule_large(e, vals)
        if large is None:
            continue
        vus += 1
        sh = 'P=%s\nQ=%s\necho $((%s))\n' % (vals['P'], vals['Q'], e.replace('$', ''))
        L, code = juge_dash(sh, {})
        if L != [str(v)]:
            mal.append((e, vals, v, L))
    return mal


def calcule_large(e, vals):
    """None si un nombre ou un résultat intermédiaire sort des 16 bits signés (dash ne ferait pas le même calcul)."""
    global s16
    vrai = s16
    deborde = []

    def temoin(v):
        if not -32768 <= v <= 32767:
            deborde.append(v)
        return vrai(v)
    s16 = temoin
    try:
        v = calcule(e, vals.get)
    finally:
        s16 = vrai
    return None if deborde else v


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('n', nargs='?', type=int, default=2000)
    ap.add_argument('--graine', type=int, default=1)
    a = ap.parse_args()
    mal = compare_dash(a.n, a.graine)
    print('scripts : %d différences avec dash sur %d' % (len(mal), a.n))
    for g, im, sh, l1, c1, l2, c2 in mal[:4]:
        print('--- graine %d\n%s--- sh\n%s--- modèle %s %s\n--- dash %s %s' % (g, im, sh, c1, l1, c2, l2))
    m2 = compare_dash_let(a.n, a.graine)
    print('let : %d différences avec dash sur %d' % (len(m2), a.n))
    for x in m2[:5]:
        print(x)
    sys.exit(1 if mal or m2 else 0)
