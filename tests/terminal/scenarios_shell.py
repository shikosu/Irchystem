#!/usr/bin/env python3
"""scenarios_shell.py : les bancs du shell du Terminal (rapport 31 : enchaîner, décider, répéter, tubes), écrits d'après les CONTRATS seuls
(rapports/31_shell.md, 08 §3 et §4, 10), sans lire apps/terminal.c, apps/term/ ni os/*.c. L'oracle : modele_shell.py (lui-même comparé à « dash -e »).

    python3 scenarios_shell.py --noyau /chemin/IRCHYS.IMX [--apps DIR] [--liste] [--graine N] [--enregistre] [H00 H01 ...]

H00 est la « règle d'or » : des lignes et des scripts sans aucune nouveauté, comparés à reference_shell.json, enregistré (--enregistre) sur le Terminal d'AVANT le shell.
Les autres scénarios demandent le shell : si « true » est une commande inconnue, la suite s'arrête tout de suite, avec un message, et rend 1.

Le clavier du moniteur n'a ni « | », ni « [ », ni « ] », ni « # » : les tubes, « || », les crochets et les commentaires passent par des scripts mis sur la carte."""
import argparse
import json
import os
import random
import re
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, os.path.join(ICI, '..', 'apps'))
import banc as BA            # noqa: E402
import scenarios8t as ST     # noqa: E402
import progs8 as P8          # noqa: E402
import sdcard8 as SD8        # noqa: E402
import modeles8t as MT       # noqa: E402
import modele_shell as M     # noqa: E402

IRCH = ST.IRCH
INVITE = ST.INVITE
REFERENCE = os.path.join(ICI, 'reference_shell.json')
Q = M.QUELCONQUE
HID_ENTREE, HID_ESPACE, HID_TAB = 0x28, 0x2C, 0x2B
GRAINE = 1
RE_INVITE = re.compile(r'irchystem( /\S*)?>')
RE_COMMANDE = re.compile(r'irchystem(?: /\S*)?> (.*)')
ENREGISTRE = False
PROGS = ['ECHO8', 'COMPTE', 'LIT', 'CODE', 'BOUCLE', 'PRINTF8']


class PasDeShell(Exception):
    pass


def f(nom, contenu):
    return ('f', nom, contenu.encode('latin-1') if isinstance(contenu, str) else contenu)


def s(*lignes):
    return ''.join(x + '\n' for x in lignes)


def arret(nom, n, code=1):
    return 'sh : %s ligne %d : arrêt (code %d)' % (nom, n, code)


def pareil(obtenu, attendu):
    """Comme ==, mais « § » attend une ligne non vide quelconque (le contrat ne fixe pas ce message)."""
    return len(obtenu) == len(attendu) and all(o == a or (a == Q and o) for o, a in zip(obtenu, attendu))


def compiler():
    ST.compiler_essais()
    P8.compiler('GETC8', open(os.path.join(P8.SRC, 'GETC8.c')).read(), depart=os.path.join(IRCH, 'lib', 'irx0.s'), avec_lib=True)
    P8.compiler('TIC', open(os.path.join(P8.SRC, 'TIC.c')).read())


def irx(nom):
    return ('f', nom + '.IRX', open(os.path.join(P8.GEN, nom + '.IRX'), 'rb').read())


class H(ST.EssaiT):
    marge = 0                 # « efface » avant une commande si le curseur est plus bas que cette ligne

    def __init__(self, nom, noyau, fichiers=(), aide=True, shell=True, demarrer=True):
        super().__init__(nom, noyau, fichiers=[irx('GETC8'), irx('TIC')] + list(fichiers), progs=PROGS, aide=aide)
        if demarrer:
            self.boot_t()
            if shell:
                self.exiger_shell()

    def exiger_shell(self):
        r = self.cmd('true')
        if any('commande inconnue' in x for x in r.sortie):
            self.jeter()
            raise PasDeShell(r.sortie[0])

    def boot_p(self):
        """Le démarrage quand PROFIL.SH écrit avant la première invite ; rend les lignes au-dessus d'elle."""
        b = self.banc
        b.souris(0, 0, 0)
        b.images(1)
        b.demarrer(max_images=900)
        b.images(60)
        self.p = self.pointeur_mesure()
        if self.p:
            self.vers(1270, 712)
        b.images(4)
        r = self.attendre_invite(400)
        self.ok('le Terminal démarre et montre son invite', r.ok, r.lignes[:6])
        return r.lignes[:r.cur[0]] if r.ok else r.lignes

    # ---------------------------------------------------------------- taper et attendre
    def _invite(self, lignes, cur):
        """L'invite seule avec le curseur derrière, à la racine (« irchystem> ») ou dans un dossier (« irchystem /SOUS> »)."""
        return bool(cur) and bool(RE_INVITE.fullmatch(lignes[cur[0]])) and cur[1] == len(lignes[cur[0]]) + 1

    def au_dessus(self):
        """(finie ?, lignes au-dessus de l'invite, lignes) ; finie : l'invite est là, stable deux images de suite."""
        l, c, a = self.lt()
        if not self._invite(l, c):
            return False, [], l
        self.banc.images(1)
        l2, c2, a2 = self.lt()
        if (l2, c2) != (l, c):
            return False, [], l2
        return True, l[:c[0]], l

    def attendre_fin(self, images, pas=4):
        """Attend l'invite au plus `images` images ; rend (finie, lignes au-dessus, lignes)."""
        k = 0
        while True:
            fini, haut, l = self.au_dessus()
            if fini or k >= images:
                return fini, haut, l
            self.banc.images(pas)
            k += pas

    def partir(self, texte, images=6):
        """efface, puis tape `texte` et Entrée, sans attendre l'invite."""
        assert len(texte) <= 60, 'ligne trop longue pour l\'invite : %r' % texte
        l, c, _ = self.lt()
        if not c or c[0] > self.marge or not self._invite(l, c):
            r = self.efface()
            if not r.ok:
                self.echap(30)
                if not self.efface().ok:
                    raise ST.Bloque('pas d\'invite avant « %s » : %s' % (texte, r.lignes[-5:]))
        self.taper_t(texte)
        self.entree_t()
        self.banc.images(images)

    def finir(self, texte, images=1200):
        """Attend l'invite ; rend les lignes écrites sous la ligne de commande `texte`."""
        fini, haut, l = self.attendre_fin(images)
        if not fini:
            self.echap(40)
            fini2, haut2, l2 = self.attendre_fin(300)
            self.ok('« %s » rend l\'invite' % texte, False, 'écran : %s' % [x for x in l if x][-8:])
            if not fini2:
                raise ST.Bloque('le Terminal ne rend plus son invite après « %s »' % texte)
            return ['<pas fini>']
        for i in range(len(haut) - 1, -1, -1):
            if RE_COMMANDE.fullmatch(haut[i]) and RE_COMMANDE.fullmatch(haut[i]).group(1) == texte:
                return haut[i + 1:]
        return haut

    def run(self, texte, images=1200):
        self.partir(texte, images=2)
        return self.finir(texte, images)

    def code(self):
        """Le code de la dernière commande (« echo $? »), dans un dossier aussi ; None si illisible."""
        self.taper_t('echo $?')
        self.entree_t()
        self.banc.images(2)
        o = self.finir('echo $?', 300)
        return int(o[0]) if len(o) == 1 and re.fullmatch(r'-?\d+', o[0]) else None

    def etat(self):
        return self.code()

    def attendu(self, titre, texte, lignes, code=None, images=1200):
        o = self.run(texte, images)
        self.ok(titre, pareil(o, lignes), 'attendu %s ; obtenu %s' % (lignes, o))
        if code is not None:
            c = self.etat()
            codes = code if isinstance(code, (tuple, list)) else (code,)
            self.ok('%s : $? = %s' % (titre, ' ou '.join(map(str, codes))), c in codes, 'obtenu %s' % c)
        return o


def ligne_h(e, texte, lignes, code=None, titre=None):
    return e.attendu(titre or '« %s »' % texte, texte, lignes, code)


def cas_scripts(e, cas):
    """cas : (nom du script, titre, lignes écrites, code)."""
    for nom, titre, _, lignes, code in cas:
        e.attendu('%s (%s)' % (titre, nom), 'sh ' + nom, lignes, code)


def les_fichiers(cas):
    return [f(nom, texte) for nom, _, texte, _, _ in cas]


# ======================================================================================================
#  H00 : la règle d'or
# ======================================================================================================
OR_FICHIERS = [
    f('A.TXT', s('alpha', 'beta', 'Gamma', 'delta a b', 'epsilon', 'zeta')),
    f('SANSLF.TXT', 'un\ndeux'),
    ('d', 'SOUS'), f('SOUS/U.TXT', s('un')), f('SOUS/V.TXT', s('deux', 'trois')),
    f('G1', s('# commentaire ; | && || then fi', 'echo "a;b" "c|d" "e&&f" "g||h" # ; echo non', 'X="p;q|r&&s"', 'echo $X', 'echo "$X"', 'echo $X > G1.OUT',
              'echo suite >> G1.OUT', 'cat G1.OUT', 'cat SOUS/*.TXT', 'echo a#b', 'Y="#c"', 'echo $Y', '', 'ECHO   fini   $0')),
    f('G2', s('echo $0 $1 $2 $3', 'echo "$1|$2" $?', 'wc A.TXT > W.OUT', 'cat W.OUT')),
    f('G3', s('echo un', 'cat NEANT', 'echo non')),
    f('G4', s('echo un', 'exit 7', 'echo non')),
    f('G5', s('echo "a', 'echo non')),
    f('G6', s('grep zz A.TXT', 'echo non')),
    f('G7', s('sh G1')),
    f('G8', s('echo a > X.OUT > Y.OUT')),
    f('TROP', 'echo abcdefghij\n' * 140),
]
OR_LIGNES = [
    'echo a  b', 'echo "a;b" "e&&f" "g;h"', 'X="a;b"', 'echo $X', 'echo "$X" $X$X', 'Y="c&&d"', 'echo $Y', 'Z="> F.OUT"', 'echo x $Z', 'echo $?',
    'echo un > A.OUT', 'echo deux >> A.OUT', 'cat A.OUT', 'set', 'unset X', 'set', 'echo ($0)($1)', 'wc A.TXT SANSLF.TXT', 'head -n 2 A.TXT', 'tail -n 2 A.TXT',
    'grep -n a A.TXT', 'grep -c zz A.TXT', 'hexdump -n 20 A.TXT', 'cat SANSLF.TXT > S.OUT', 'cat', 'grep a', 'head', 'tail', 'wc', 'hexdump', 'grep', 'foo',
    'ls SOUS', 'ls -l SOUS', 'cat SOUS/*.TXT', 'cp A.TXT B.TXT', 'mv B.TXT C.TXT', 'rm -f C.TXT', 'rm NEANT', 'cd SOUS', 'pwd', 'cat U.TXT', 'cd',
    'echo "pas ferme', 'echo a > F.OUT > G.OUT', '1X=2', 'echo "a  b" > D.OUT', 'echo > SOUS', 'compte 3', 'compte 3 > C.OUT', 'echo8 "a;b" > E.OUT',
    'code 3', 'sh G1', 'sh G2 p "q r" s', 'sh G3', 'sh G4', 'sh G5', 'sh G6', 'sh G7', 'sh G8', 'sh TROP', 'sh NEANT', 'sh', 'unset',
]
OR_SORTIES = ['A.OUT', 'G1.OUT', 'W.OUT', 'S.OUT', 'D.OUT', 'C.OUT', 'E.OUT', 'F.OUT', 'G.OUT', 'X.OUT', 'Y.OUT', 'B.TXT', 'C.TXT']


def H00_regle_dor(noyau):
    """règle d'or : lignes et scripts sans aucune nouveauté, même résultat qu'avant (reference_shell.json)"""
    ref = None
    if not ENREGISTRE:
        if not os.path.exists(REFERENCE):
            raise ST.Bloque('pas de reference_shell.json (--enregistre sur le Terminal d\'avant le shell)')
        ref = json.load(open(REFERENCE, encoding='utf-8'))
    e = H('H00', noyau, fichiers=OR_FICHIERS, shell=False)
    e.marge = 5
    res = []
    for k, ligne in enumerate(OR_LIGNES):
        sortie = e.run(ligne)
        code = e.etat()
        res.append([ligne, sortie, code])
        if ref is not None:
            att = ref['lignes'][k] if k < len(ref['lignes']) else None
            e.ok('comme avant : « %s »' % ligne, att == [ligne, sortie, code], 'avant %s ; maintenant %s' % (att and att[1:], [sortie, code]))
    fich = {}
    for n in OR_SORTIES:
        d = e.fichier(n)
        fich[n] = None if d is None else d.decode('latin-1')
        if ref is not None:
            e.ok('comme avant : le fichier %s' % n, ref['fichiers'].get(n) == fich[n], 'avant %r ; maintenant %r' % (ref['fichiers'].get(n), fich[n]))
    if ENREGISTRE:
        with open(REFERENCE, 'w', encoding='utf-8') as fh:
            fh.write('{"lignes": [\n%s\n],\n"fichiers": %s}\n' % (',\n'.join(json.dumps(x, ensure_ascii=False) for x in res), json.dumps(fich, ensure_ascii=False)))
        e.ok('référence enregistrée : %d lignes' % len(res), all(c is not None for _, _, c in res) and not any('<pas fini>' in x for _, x, _ in res),
             [x for x in res if x[2] is None])
    return e


# ======================================================================================================
#  §1 : enchaîner
# ======================================================================================================
def H01_enchainer_invite(noyau):
    """§1 à l'invite : ; && sans espaces, guillemets, $?, variables au départ de chaque commande, &, redirections"""
    e = H('H01', noyau, fichiers=[f('A.TXT', s('alpha', 'beta')), ('d', 'SOUS')])
    for texte, lignes, code in [
            ('echo a ; echo b', ['a', 'b'], 0), ('echo a;echo b', ['a', 'b'], 0), ('echo a&&echo b', ['a', 'b'], 0),
            ('false && echo non', [], 1), ('true && echo oui', ['oui'], 0), ('false ; echo $?', ['1'], 0), ('true;false', [], 1),
            ('N=3 ; echo $N', ['3'], 0), ('N=4;echo $N$N;N=5&&echo $N', ['44', '5'], 0), ('echo "a;b && c" ; echo d', ['a;b && c', 'd'], 0),
            ('X="q;echo non"', [], 0), ('echo $X', ['q;echo non'], 0), ('echo $X ; echo z', ['q;echo non', 'z'], 0),
            ('X="&&" ; echo a $X echo b', ['a && echo b'], 0),
            ('false && echo a ; echo b', ['b'], 0), ('echo a && false && echo c ; echo $?', ['a', '1'], 0),
            ('echo u > F ; echo v >> F ; cat F', ['u', 'v'], 0), ('echo w > F && cat F', ['w'], 0),
            ('echo a > F > G', ['une seule redirection'], 2), ('echo a ;', ['a'], 0), ('cd SOUS ; pwd', ['/SOUS'], 0), ('cd', [], 0),
            ('zz ; echo $?', ['zz : commande inconnue', '127'], 0), ('zz && echo non', ['zz : commande inconnue'], 127),
            ('grep zz A.TXT && echo non ; echo $?', ['1'], 0), ('compte 3 & echo x', ['x'], 0), ('cat NEANT ; echo $?', ['NEANT : fichier introuvable', '1'], 0),
            ('echo a && echo b > H && echo c', ['a', 'c'], 0), ('cat H', ['b'], 0)]:
        ligne_h(e, texte, lignes, code)
    return e


def H02_enchainer_script(noyau):
    """§1 en script : || et &&, même priorité de gauche à droite, ; ensuite ; opérateurs dans les guillemets, les variables, les commentaires"""
    cas = [
        ('C1', '|| et && de gauche à droite', s('false || echo a', 'true || echo non', 'false && echo non || echo b', 'true || echo non && echo c',
                                              'true && false || echo d', 'false || false || echo e', 'echo f||echo non', 'false||echo $?', 'true&&echo g||echo non'),
         ['a', 'b', 'c', 'd', 'e', 'f', '1', 'g'], 0),
        ('C2', 'opérateurs entre guillemets, variables, commentaires', s('echo "x||y" ; echo "a|b" "c;d" "e&&f" "g&h"', 'Z="u|v||w;x" ; echo $Z', 'echo h # ; echo non || echo non',
                                                                        'echo i ; # rien | wc', 'Z=";" ; echo j $Z echo k', 'echo "$Z|$Z"'),
         ['x||y', 'a|b c;d e&&f g&h', 'u|v||w;x', 'h', 'i', 'j ; echo k', ';|;'], 0),
        ('C3', 'redirection par commande ; $? entre deux', s('echo a > R.TXT || echo non', 'false || echo b >> R.TXT', 'cat R.TXT', 'false ; echo non'),
         ['a', 'b', arret('C3', 4)], 1),
        ('C4', 'une ligne vide de commandes et un ; final', s('', '   ', 'echo a ;', 'echo b;', '# seul'), ['a', 'b'], 0),
    ]
    e = H('H02', noyau, fichiers=les_fichiers(cas))
    cas_scripts(e, cas)
    return e


# ======================================================================================================
#  §2 : décider et répéter
# ======================================================================================================
def H03_si_invite(noyau):
    """§2 à l'invite : if / elif / else sur une ligne ; bloc pas fermé : rien n'est fait"""
    e = H('H03', noyau)
    for texte, lignes, code in [
            ('if true; then echo a; fi', ['a'], 0), ('if false; then echo a; else echo b; fi', ['b'], 0), ('if false; then echo a; fi', [], 0),
            ('if false;then echo a;elif true;then echo c;fi', ['c'], 0), ('if false; true; then echo last; fi', ['last'], 0),
            ('if true; false; then echo non; fi; echo $?', ['0'], 0), ('N=1; if test $N = 1; then echo y; fi', ['y'], 0),
            ('if true && false; then echo non; else echo oui; fi', ['oui'], 0), ('if true; then false; fi', [], 1), ('if false; then true; else false; fi', [], 1),
            ('if true; then if false; then echo n; else echo i; fi; fi', ['i'], 0), ('if true; then echo a; fi ; echo b', ['a', 'b'], 0),
            ('echo if then fi done else do', ['if then fi done else do'], 0),
            ('if true; then echo a', ['il manque fi'], 2), ('echo non ; if true; then echo a; fi; if true', ['il manque fi'], 2),
            ('if false; then echo a; else echo b', ['il manque fi'], 2)]:
        ligne_h(e, texte, lignes, code)
    o = e.run('if true; echo x; fi')
    c = e.etat()
    e.ok('sur une seule ligne sans then : une erreur (code 2), rien n\'est fait [ambigu : quel message]', len(o) == 1 and o[0] != 'x' and c == 2, '%s code %s' % (o, c))
    return e


def H04_si_script(noyau):
    """§2 en script : then facultatif (à la suite après ;, seul sur la ligne, absent), elif, else, imbrication, codes"""
    cas = [
        ('I1', 'les trois façons d\'écrire then', s('if true; then', ' echo a', 'fi', 'if true', 'then', ' echo b', 'fi', 'if true', ' echo c', 'fi', 'if true', 'then echo d', 'fi'),
         ['a', 'b', 'c', 'd'], 0),
        ('I2', 'chaîne de elif, else', s('for N in 1 2 3 4', ' if test $N = 1', '  echo un', ' elif test $N = 2; then', '  echo deux', ' elif test $N = 3', ' then',
                                         '  echo trois', ' else', '  echo autre', ' fi', 'done'), ['un', 'deux', 'trois', 'autre'], 0),
        ('I3', 'aucune branche prise : code 0 ; la LISTE à plusieurs commandes', s('if false', ' echo non', 'elif false', ' echo non', 'fi', 'echo $?',
                                                                                'if false ; true', ' echo a', 'fi', 'if true && false || true ; false', ' echo non',
                                                                                'else echo b', 'fi'), ['0', 'a', 'b'], 0),
        ('I4', 'blocs sur une ligne et commentaires', s('if true; then echo a; else echo non; fi', 'if false # ; then non', '', '  # rien', ' echo non', 'else', ' # x',
                                                        ' echo b', 'fi # fin'), ['a', 'b'], 0),
        ('I5', 'if sur les crochets, $? de la condition dans la branche', s('if [ a = a ]', ' echo $?', 'fi', 'if [ a = b ]; then', ' echo non', 'else', ' echo $?', 'fi'), ['0', '1'], 0),
    ]
    e = H('H04', noyau, fichiers=les_fichiers(cas))
    cas_scripts(e, cas)
    return e


def H05_boucles_invite(noyau):
    """§2 à l'invite : while, for, break, continue sur une ligne ; done qui manque"""
    e = H('H05', noyau)
    for texte, lignes, code in [
            ('N=0;while test $N -lt 3;do let N=N+1;echo $N;done', ['1', '2', '3'], 0), ('for A in x y z; do echo $A; done', ['x', 'y', 'z'], 0),
            ('for A in; do echo non; done; echo $?', ['0'], 0), ('for A in 1 2 3; do echo $A; break; done; echo $?', ['1', '0'], 0),
            ('for A in 1 2; do continue; echo non; done', [], 0), ('while false; do echo non; done; echo $?', ['0'], 0),
            ('for A in 1 2; do for B in 3 4; do echo $A$B; done; done', ['13', '14', '23', '24'], 0), ('for A in 1 2; do false; done', [], 1),
            ('for A in "a b" c; do echo "($A)"; done', ['(a b)', '(c)'], 0), ('echo $A', ['c'], 0),
            ('for A in 1; do echo a', ['il manque done'], 2), ('while true; do echo a', ['il manque done'], 2),
            ('echo non; for A in 1; do echo b', ['il manque done'], 2), ('if true;then while false;do echo;done', ['il manque fi'], 2)]:
        ligne_h(e, texte, lignes, code)
    return e


def H06_boucles_script(noyau):
    """§2 en script : do facultatif, break / continue (boucle la plus proche), mots du for remplacés une fois, variables qui changent, codes"""
    cas = [
        ('B1', 'les façons d\'écrire do', s('for A in 1; do', ' echo a', 'done', 'for A in 2', 'do', ' echo b', 'done', 'for A in 3', ' echo c', 'done', 'N=0',
                                          'while test $N -lt 1', ' let N=N+1', ' echo d', 'done', 'N=0', 'while test $N -lt 1', 'do echo e', ' let N=N+1', 'done'),
         ['a', 'b', 'c', 'd', 'e'], 0),
        ('B2', 'break et continue dans la boucle la plus proche', s('for A in 1 2 3', ' for B in x y z', '  if test $B = y', '   continue', '  fi', '  if test $A = 2',
                                                                   '   break', '  fi', '  echo $A$B', ' done', ' echo f$A', 'done'),
         ['1x', '1z', 'f1', 'f2', '3x', '3z', 'f3'], 0),
        ('B3', 'break et continue après && et ||', s('N=0', 'while true', ' let N=N+1', ' test $N = 2 && continue', ' test $N -lt 4 || break', ' echo $N', 'done', 'echo fin $N $?'),
         ['1', '3', 'fin 4 0'], 0),
        ('B4', 'les mots du for sont remplacés une fois, au départ', s('L="a b c"', 'for X in $L "$L"', ' L=z', ' echo "($X)"', 'done', 'echo $L $X'),
         ['(a)', '(b)', '(c)', '(a b c)', 'z a b c'], 0),
        ('B5', 'changer la variable de boucle ne change pas la suite', s('for X in 1 2 3', ' echo $X', ' X=9', 'done', 'echo $X'), ['1', '2', '3', '9'], 0),
        ('B6', 'zéro tour : code 0 ; dernier code du corps', s('for X in', ' false', 'done', 'echo $?', 'while false', ' false', 'done', 'echo $?',
                                                             'for X in 1', ' false || false && true', 'done || echo c=$?', 'echo $?'), ['0', '0', 'c=1', '0'], 0),
        ('B7', 'break dans un while imbriqué, compteurs', s('I=0', 'while test $I -lt 3', ' let I=I+1', ' J=0', ' while true', '  let J=J+1', '  if test $J -ge $I', '   break',
                                                           '  fi', ' done', ' echo $I$J', 'done'), ['11', '22', '33'], 0),
        ('B8', '30 tours : rien n\'est perdu', s('N=0', 'M=0', 'while test $N -lt 30', ' let N=N+1', ' let M=M+N', 'done', 'echo $N $M'), ['30 465'], 0),
    ]
    e = H('H06', noyau, fichiers=les_fichiers(cas))
    cas_scripts(e, cas)
    return e


def H07_for_jokers(noyau):
    """§2 : jokers dans les mots d'un for (une fois, au départ ; sans réponse : zéro tour), et dans les variables"""
    cas = [
        ('J1', '*.C', s('for F in *.C', ' echo $F', 'done'), None, 0),
        ('J2', 'joker sans réponse : zéro tour', s('for F in *.ZZ', ' echo non', 'done', 'echo $?'), ['0'], 0),
        ('J3', 'joker venu d\'une variable, en minuscules', s('P=??.c', 'for F in $P', ' echo $F', 'done'), None, 0),
        ('J4', 'les fichiers créés pendant la boucle n\'ajoutent pas de tour', s('for F in ??.C', ' echo x > N$F', ' echo t', 'done'), ['t', 't'], 0),
        ('J5', '20 réponses, plus que 16 mots', s('N=0', 'for F in M*.D', ' let N=N+1', 'done', 'echo $N $F'), ['20 M20.D'], 0),
        ('J6', 'un joker après un chemin', s('for F in SOUS/*.C', ' echo $F', 'done'), None, 0),
        ('J7', 'des mots autour d\'un joker sans réponse', s('for F in a *.ZZ b', ' echo $F', 'done'), None, 0),
        ('J8', 'entre guillemets', s('for F in "*.C"', ' echo $F', 'done'), ['*.C'], 0),
    ]
    fich = [f('BB.C', 'b\n'), f('AA.C', 'a\n'), f('D.TXT', 'd\n'), ('d', 'SOUS'), f('SOUS/X.C', 'x\n'), ('d', 'DOSS.C')] + [f('M%02d.D' % k, 'm') for k in range(1, 21)]
    e = H('H07', noyau, fichiers=fich + [f(n, t) for n, _, t, _, _ in cas])
    for nom, titre, _, lignes, code in cas:
        if lignes is not None and nom != 'J8':
            e.attendu('%s (%s)' % (titre, nom), 'sh ' + nom, lignes, code)
            continue
        o = e.run('sh ' + nom)
        if nom in ('J1', 'J3'):
            if 'DOSS.C' in o:
                e.note('for F in *.C prend aussi le dossier DOSS.C (rapport 10 N6 : les jokers ne prennent pas les dossiers, sauf ls) [ambigu]')
            e.ok('%s (%s) : les fichiers dans l\'ordre de la carte [ambigu : le dossier DOSS.C]' % (titre, nom), [x for x in o if x != 'DOSS.C'] == ['BB.C', 'AA.C'], o)
        elif nom == 'J6':
            e.ok('%s (%s) [ambigu : avec ou sans le chemin]' % (titre, nom), o in (['SOUS/X.C'], ['X.C']), o)
            e.note('for F in SOUS/*.C donne %s' % o)
        elif nom == 'J7':
            e.ok('%s (%s) : a et b [ambigu : le joker reste-t-il écrit ?]' % (titre, nom), o in (['a', 'b'], ['a', '*.ZZ', 'b']), o)
        else:
            e.ok('%s (%s) : le mot tel quel, comme sh [ambigu]' % (titre, nom), o == lignes, o)
    return e


# ======================================================================================================
#  §3 : test, true, false, let, read
# ======================================================================================================
TESTS_VRAIS = ['test -f A.TXT', 'test -d SOUS', 'test -e A.TXT', 'test -e SOUS', 'test -f SOUS/B.TXT', 'test -f a.txt', 'test -n x', 'test -z ""', 'test abc = abc',
               'test abc != ABC', 'test "a b" = "a b"', 'test $V = 12', 'test -z "$W"', 'test -n "$V"', 'test 3 -eq 3', 'test 03 -eq 3', 'test -5 -lt 3', 'test 3 -le 3', 'test 4 -gt -4',
               'test -32768 -lt 32767', 'test 32767 -ge 32767', 'test 2 -ne 3', 'test ! -f NEANT', 'test ! a = b', 'test ! -n ""', 'true', '[ -f A.TXT ]', '[ 1 -eq 1 ]',
               '[ ! a = b ]', '[ "x y" != "x" ]']
TESTS_FAUX = ['test -f SOUS', 'test -f NEANT', 'test -d A.TXT', 'test -d NEANT', 'test -e NEANT', 'test -n ""', 'test -z x', 'test abc = ABC', 'test abc != abc', 'test $V = 13',
              'test 3 -eq 4', 'test 3 -ne 3', 'test -3 -gt 3', 'test 3 -lt 3', 'test 4 -le 3', 'test -32768 -ge 32767', 'test ! -f A.TXT', 'test ! 1 -eq 1', 'false',
              '[ -d NEANT ]', '[ a = b ]', '[ ! -d SOUS ]']


def H08_test(noyau):
    """§3 : test et [ ] : chaque opérateur, vrai et faux, ! ; true et false"""
    tout = [(t, 'v') for t in TESTS_VRAIS] + [(t, '1') for t in TESTS_FAUX]
    cas = []
    for k in range(0, len(tout), 13):
        lot = tout[k:k + 13]
        cas.append(('T%d' % (k // 13 + 1), lot, s('V=12', *['%s && echo v || echo $?' % t for t, _ in lot])))
    e = H('H08', noyau, fichiers=[f('A.TXT', 'a\n'), ('d', 'SOUS'), f('SOUS/B.TXT', 'b\n')] + [f(n, t) for n, _, t in cas])
    for nom, lot, _ in cas:
        o = e.run('sh ' + nom)
        att = [r for _, r in lot]
        mal = [(t, a, b) for (t, a), b in zip(lot, o) if a != b]
        e.ok('%s : %d tests (%s ... %s)' % (nom, len(lot), lot[0][0], lot[-1][0]), o == att, 'différences (test, attendu, obtenu) : %s ; écran %s' % (mal[:5], o if not mal else ''))
    for texte, lignes, code in [('true', [], 0), ('false', [], 1), ('test 1 -eq 1', [], 0), ('test 1 -eq 2', [], 1), ('test -f A.TXT && echo y', ['y'], 0)]:
        ligne_h(e, texte, lignes, code)
    return e


MAUVAIS = ['test 1 -eq z', 'test a -lt 1', 'test 40000 -gt 1', 'test -32769 -lt 0', 'test 1 -eq 32768', 'test 1 -zz 2', 'test -q x', 'test a b', '[ a = a', 'test 1 -eq']


def H09_test_fautes(noyau):
    """§3 : test mal écrit ou nombre invalide : un message, code 2 ; dans un if le script continue"""
    cas = [('E%d' % (k // 5 + 1), MAUVAIS[k:k + 5], s(*['%s || echo c=$?' % t for t in MAUVAIS[k:k + 5]])) for k in range(0, len(MAUVAIS), 5)]
    cas.append(('E3', None, s('if test 1 -eq z', ' echo non', 'else', ' echo c=$?', 'fi', 'echo ok', 'test z -eq 1', 'echo non')))
    e = H('H09', noyau, fichiers=[f(n, t) for n, _, t in cas])
    for nom, lot, _ in cas[:-1]:
        o = e.run('sh ' + nom)
        att = [x for _ in lot for x in (Q, 'c=2')]
        e.ok('%s : un message puis c=2 pour chacun de %s' % (nom, lot), pareil(o, att), o)
        e.note('messages de test : %s' % [x for x in o if x != 'c=2'])
    e.attendu('nombre invalide dans un if : le script continue ; hors d\'un if : arrêt avec le code 2', 'sh E3', [Q, 'c=2', 'ok', Q, arret('E3', 7, 2)], 2)
    o = e.run('test 1 -eq z')
    e.ok('à l\'invite : un message et $? = 2', len(o) == 1 and e.etat() == 2, o)
    o = e.run('test 1 -eq 1 && echo y')
    e.ok('...et le Terminal continue', o == ['y'], o)
    return e


LET_CAS = [('1+2*3', 7), ('(1+2)*3', 9), ('7/2', 3), ('-7/2', -3), ('7/-2', -3), ('-7%2', -1), ('7%-2', 1), ('32767+1', -32768), ('0-32767-2', 32767), ('200*200', -25536),
           ('256*256', 0), ('0x7FFF+1', -32768), ('0xFFFF', -1), ('0x10', 16), ('0xff+0X0A', 265), ('-(-5)', 5), ('-32768', -32768), ('(0-32767-1)/-1', -32768),
           ('(0-32767-1)%-1', 0), ('P+Q', 2), ('$P+$Q', 2), ('10-$Q', 13), ('-$Q', 3), ('p*q', -15), ('Z+1', 1), ('3+$Z', 3), ('$Z*7', 0), ('100/3*3', 99), ('2-3-4', -5),
           ('100/10/5', 2), ('2+3*4-6/2%2', 13), ('1 + 2 * 3', 7), ('( 4 + 1 ) * P', 25), ('((((1))))', 1), ('-P*-Q', -15), ('30000+30000', -5536)]
LET_FAUTES = [('1/0', 'division par zéro', 1), ('5%0', 'division par zéro', 1), ('P/(Q+3)', 'division par zéro', 1), ('1+', 'expression invalide', 2), ('(1', 'expression invalide', 2),
              ('1)', 'expression invalide', 2), ('1 2', 'expression invalide', 2), ('*3', 'expression invalide', 2), ('', 'expression invalide', 2), ('2^3', 'expression invalide', 2),
              ('()', 'expression invalide', 2)]


def H10_let(noyau):
    """§3 : let, cas choisis : priorités, signes, débordements, variables avec ou sans $, vides, et chaque faute"""
    cas = []
    for k in range(0, len(LET_CAS), 12):
        lot = LET_CAS[k:k + 12]
        cas.append(('V%d' % (k // 12 + 1), lot, s('P=5', 'Q=-3', *['let R=%s\necho $R' % x for x, _ in lot])))
    fautes = [('W%d' % (k // 6 + 1), LET_FAUTES[k:k + 6], s('Q=-3', *['let R=%s || echo c=$?' % x for x, _, _ in LET_FAUTES[k:k + 6]])) for k in range(0, len(LET_FAUTES), 6)]
    divers = s('let R="1 + 1"', 'echo $R', 'let R=0 && echo z$R', 'let r=4', 'echo $R', 'let _a9=R*R', 'echo $_A9', 'let R=R+R+R', 'echo $R', 'let ABCDEFGH=1', 'echo $ABCDEFGH')
    e = H('H10', noyau, fichiers=[f(n, t) for n, _, t in cas + fautes] + [f('X1', divers)])
    for nom, lot, _ in cas:
        for x, v in lot:
            assert M.calcule(x, lambda n: {'P': '5', 'Q': '-3'}.get(n.upper(), '')) == v, (x, v)
        o = e.run('sh ' + nom)
        att = [str(v) for _, v in lot]
        e.ok('%s : %s' % (nom, ' '.join(x for x, _ in lot)), o == att, 'différences (expression, attendu, obtenu) : %s' % [(x, v, g) for (x, v), g in zip(lot, o) if str(v) != g][:6])
    for nom, lot, _ in fautes:
        e.attendu('%s : chaque faute, son message et son code : %s' % (nom, [x for x, _, _ in lot]), 'sh ' + nom, [y for _, m, c in lot for y in (m, 'c=%d' % c)], 0)
    e.attendu('guillemets, résultat 0 (code 0), casse du nom, « _ », 8 caractères', 'sh X1', ['2', 'z0', '4', '16', '12', '1'], 0)
    return e


def let_hasard(nom_banc, noyau, graine, combien):
    r = random.Random(graine)
    scripts = []
    fait = 0
    while fait < combien:
        vals = {n: str(r.choice([0, 1, -1, 2, 7, 181, -182, 256, 32767, -32768, r.randint(-32768, 32767), r.randint(-300, 300)])) for n in 'PQRS'}
        tete = ['let %s=%s' % (n, v) for n, v in vals.items()]
        lignes, exprs, attendus, groupe = list(tete), [], [], []
        nom = 'L%02d' % (len(scripts) + 1)
        while fait < combien:
            x = M.expression(r, ['P', 'Q', 'R', 'S', 'P', 'Q', 'Z'])
            try:
                v = str(M.calcule(x, lambda n: vals.get(n.upper(), '')))
            except M.DivZero:
                v = 'E'
            var = 'ABCDEFGH'[len(groupe)]
            ajout = ['let %s=%s||%s=E' % (var, x, var)]
            if len(groupe) == 7 or fait == combien - 1:
                ajout.append('echo %s >>%s.O' % (' '.join('$' + c for c in 'ABCDEFGH'[:len(groupe) + 1]), nom))
            if not groupe and len(s(*lignes)) > 1500:
                break
            lignes += ajout
            exprs.append(x)
            groupe.append(v)
            fait += 1
            if len(groupe) == 8 or fait == combien:
                attendus.append(' '.join(groupe))
                groupe = []
        assert not groupe and len(s(*lignes)) <= 2048, len(s(*lignes))
        scripts.append((nom, s(*lignes), vals, exprs, attendus))
    e = H(nom_banc, noyau, fichiers=[f(n, t) for n, t, _, _, _ in scripts])
    for nom, _, vals, exprs, attendus in scripts:
        o = e.run('sh ' + nom, images=2400)
        d = e.fichier(nom + '.O')
        got = [] if d is None else d.decode('latin-1').split('\n')[:-1]
        g = ' '.join(got).split(' ') if got else []
        a = ' '.join(attendus).split(' ')
        mal = [(exprs[i], a[i], g[i] if i < len(g) else None) for i in range(len(a)) if i >= len(g) or g[i] != a[i]]
        e.ok('%s : %d expressions (graine %d), avec P Q R S = %s' % (nom, len(exprs), graine, ' '.join(vals[n] for n in 'PQRS')), got == attendus,
             '%d fausses ; (expression, attendu, obtenu) : %s ; écran : %s' % (len(mal), mal[:4], [x for x in o if x != 'division par zéro'][:4]))
        e.ok('%s : à l\'écran, seulement « division par zéro », une fois par faute' % nom, o == ['division par zéro'] * a.count('E')
             or (a.count('E') > 19 and set(o) == {'division par zéro'}), 'attendu %d fois ; obtenu %s' % (a.count('E'), o[:5]))
    return e


def H11_let_hasard_1(noyau):
    """§3 : let au hasard, 1 000 premières expressions (16 bits signés, débordements, divisions par zéro)"""
    return let_hasard('H11', noyau, 1000 + GRAINE, 1000)


def H12_let_hasard_2(noyau):
    """§3 : let au hasard, 1 000 autres expressions"""
    return let_hasard('H12', noyau, 2000 + GRAINE, 1000)


def H13_read(noyau):
    """§3 : read au clavier : à l'invite et en script, 40 caractères, Ctrl+D, noms invalides"""
    e = H('H13', noyau, fichiers=[
        f('R1', s('echo nom ?', 'read N', 'echo "<$N>" $?')),
        f('R2', s('N=0', 'while read L', ' let N=N+1', ' echo "[$L]"', 'done', 'echo $N')),
        f('R3', s('read X || echo c=$?', 'echo suite'))])

    def lire(texte, saisies, images=600):
        e.partir(texte, images=12)
        for x in saisies:
            if x is None:
                e.ctrl_d()
            else:
                e.taper_t(x)
                e.entree_t()
            e.banc.images(8)
        return e.finir(texte, images)

    fini_avant = None
    e.partir('read X', images=30)
    fini_avant, _, l = e.attendre_fin(0)
    e.ok('read X attend : pas d\'invite avant Entrée', not fini_avant, l[:6])
    e.taper_t('bonjour  le monde')
    e.entree_t()
    o = e.finir('read X', 300)
    e.ok('read X : ce qu\'on tape se voit, rien d\'autre n\'est écrit', o == ['bonjour  le monde'], o)
    e.ok('read X : code 0', e.etat() == 0, '')
    ligne_h(e, 'echo "($X)"', ['(bonjour  le monde)'])
    long = 'abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHI'
    lire('read x', [long])
    ligne_h(e, 'echo $X', [long[:40]], titre='45 caractères tapés : la variable en garde 40 au plus (le nom en minuscule est le même)')
    lire('read X', [None])
    c = e.etat()
    e.ok('Ctrl+D : fin de l\'entrée, code 1', c == 1, c)
    o = lire('read Y ; echo "($Y)"', ['un deux'])
    e.ok('read Y ; echo : la suite de la ligne voit la variable', o == ['un deux', '(un deux)'], o)
    lire('read V', [''])
    c = e.etat()
    e.ok('une ligne vide : code 0, variable vide', c == 0 and e.run('echo "($V)"') == ['()'], c)
    ligne_h(e, 'read', ['read : il manque un argument'], 2)
    ligne_h(e, 'read 1X', ['1X : variable invalide'], 2)
    ligne_h(e, 'read ABCDEFGHI', ['ABCDEFGHI : variable invalide'], 2)
    o = lire('sh R1', ['Jean'])
    e.ok('read dans un script : la saisie, puis « <Jean> 0 »', o == ['nom ?', 'Jean', '<Jean> 0'], o)
    o = lire('sh R2', ['aa', 'b c', None], 900)
    e.ok('while read L ... done : un tour par ligne, fin à Ctrl+D (2 lignes)', o == ['aa', '[aa]', 'b c', '[b c]', '2'], o)
    o = lire('sh R3', [None])
    e.ok('Ctrl+D dans un script : read rend 1, « || » le rattrape', [x for x in o if x] == ['c=1', 'suite'], o)
    return e


def H14_blocs(noyau):
    """§2 : 8 blocs l'un dans l'autre passent, 9 donnent « trop de blocs (8 au plus) »"""
    def colonne(genres, coeur):
        L = coeur
        for d in range(len(genres), 0, -1):
            g = genres[d - 1]
            if g == 'i':
                L = ['if true'] + L + ['fi']
            elif g == 'f':
                L = ['for K%d in a' % d] + L + ['done']
            else:
                L = ['K%d=0' % d, 'while test $K%d -lt 1' % d, 'let K%d=K%d+1' % (d, d)] + L + ['done']
        return L
    cas = [
        ('N1', 'if, huit niveaux', s('echo avant', *colonne('iiiiiiii', ['echo huit'])), ['avant', 'huit'], 0),
        ('N2', 'mélange de if, for et while, huit niveaux', s(*colonne('ifwifwif', ['echo huit $K2 $K3'])), ['huit a 1'], 0),
        ('N3', 'continue puis break au 8e niveau', s('N=0', *colonne('iiiiiiif', ['let N=N+1', 'test $N = 1 && continue', 'break']), 'echo n=$N'), ['n=1'], 0),
        ('N4', 'douze blocs à la suite, non imbriqués', s(*['if true; then echo b%d; fi' % k for k in range(12)]), ['b%d' % k for k in range(12)], 0),
        ('N5', 'huit, puis encore huit', s(*(colonne('ffffffff', ['echo a']) + colonne('iiiiiiii', ['echo b']))), ['a', 'b'], 0),
    ]
    neuf = [('M1', colonne('iiiiiiiii', ['echo non'])), ('M2', colonne('fffffffff', ['echo non'])), ('M3', colonne('ififififw', ['echo non']))]
    fich = les_fichiers(cas)
    for nom, col in neuf:
        fich.append(f(nom, s('echo avant', *col, 'echo apres')))
    e = H('H14', noyau, fichiers=fich)
    cas_scripts(e, cas)
    for nom, col in neuf:
        # la ligne du 9e bloc : la 9e ligne qui ouvre un bloc
        n, vus = 1, 0
        for x in col:
            n += 1
            if x.split()[0] in ('if', 'for', 'while'):
                vus += 1
                if vus == 9:
                    break
        e.attendu('neuf blocs (%s) : le message, à la ligne du 9e ; le début a été fait, pas la suite' % nom, 'sh ' + nom,
                  ['avant', 'trop de blocs (8 au plus)', arret(nom, n, 2)], 2)
    ligne_h(e, 'if true;then if true;then echo x;fi;fi', ['x'], 0)
    return e


def H15_messages(noyau):
    """§6 : chaque message au caractère près, à l'invite et dans un script (forme du §3.7)"""
    invite = [(m, '%s : pas à sa place' % m) for m in ('fi', 'else', 'then', 'do', 'done', 'elif', 'break', 'continue')]
    invite += [('&& echo a', '&& : pas à sa place'), ('echo a &&', '&& : pas à sa place'), ('if true; then echo a', 'il manque fi'), ('while true; do echo a', 'il manque done'),
               ('for A in b; do echo $A', 'il manque done'), ('let 1A=2', '1A : variable invalide'), ('let ABCDEFGHI=1', 'ABCDEFGHI : variable invalide'),
               ('for 1A in x; do echo; done', '1A : variable invalide'), ('read 1A', '1A : variable invalide'), ('let A=1+', 'expression invalide')]
    scr = [
        ('S1', s('echo a', 'fi', 'echo non'), ['a', 'fi : pas à sa place', arret('S1', 2, 2)], 2),
        ('S2', s('echo a', '', 'done'), ['a', 'done : pas à sa place', arret('S2', 3, 2)], 2),
        ('S3', s('break'), ['break : pas à sa place', arret('S3', 1, 2)], 2),
        ('S4', s('if true', ' continue', 'fi'), ['continue : pas à sa place', arret('S4', 2, 2)], 2),
        ('S5', s('echo a', '&& echo non'), ['a', '&& : pas à sa place', arret('S5', 2, 2)], 2),
        ('S6', s('echo a', 'else'), ['a', 'else : pas à sa place', arret('S6', 2, 2)], 2),
        ('S7', s('echo a', 'let 9=1'), ['a', '9 : variable invalide', arret('S7', 2, 2)], 2),
        ('S8', s('for A in 1 2', ' echo $A', ' let B=A/0', 'done'), ['1', 'division par zéro', arret('S8', 3, 1)], 1),
        ('S9', s('echo a', 'let B=)', 'echo non'), ['a', 'expression invalide', arret('S9', 2, 2)], 2),
        ('SA', s('for 9 in x', ' echo non', 'done'), ['9 : variable invalide', arret('SA', 1, 2)], 2),
        ('SB', s('echo a', 'then'), ['a', 'then : pas à sa place', arret('SB', 2, 2)], 2),
        ('SC', s('echo a', 'do'), ['a', 'do : pas à sa place', arret('SC', 2, 2)], 2),
    ]
    manque = [('F1', s('echo avant', 'if true', ' echo dedans'), 'il manque fi'), ('F2', s('echo avant', 'while false', ' echo dedans'), 'il manque done'),
              ('F3', s('echo avant', 'for A in dedans', ' echo $A'), 'il manque done')]
    e = H('H15', noyau, fichiers=[f(n, t) for n, t, _, _ in scr] + [f(n, t) for n, t, _ in manque])
    for texte, msg in invite:
        ligne_h(e, texte, [msg], 2)
    ligne_h(e, 'let A=1/0', ['division par zéro'], 1)
    ligne_h(e, 'echo break continue fi ; echo "fi"', ['break continue fi', 'fi'], 0, titre='un mot réservé en argument ou entre guillemets est un mot ordinaire [ambigu : comme sh]')
    for nom, _, lignes, code in scr:
        e.attendu('%s : %s' % (nom, lignes[-2]), 'sh ' + nom, lignes, code)
    for nom, _, msg in manque:
        o = e.run('sh ' + nom)
        m = re.fullmatch('sh : %s ligne ([1-4]) : arrêt \\(code 2\\)' % nom, o[-1] if o else '')
        e.ok('%s : « %s » puis l\'arrêt, code 2 ; ce qui précède est fait [ambigu : le dedans, et le numéro de ligne]' % (nom, msg),
             bool(m) and o[:-1] in (['avant', msg], ['avant', 'dedans', msg]) and e.etat() == 2, o)
        e.note('%s : %s' % (nom, o))
    return e


def H16_errexit(noyau):
    """§5 : la règle de « sh -e » et le numéro de ligne, dans les boucles aussi ; exit"""
    cas = [
        ('A1', '&& qui échoue avant la fin : pas une erreur', s('false && echo x', 'echo ok'), ['ok'], 0),
        ('A2', 'la dernière d\'un && échoue', s('echo 1', 'true && false', 'echo non'), ['1', arret('A2', 2)], 1),
        ('A3', 'la dernière d\'un || échoue', s('false || false', 'echo non'), [arret('A3', 1)], 1),
        ('A4', 'au milieu d\'une ligne', s('echo a ; false ; echo non'), ['a', arret('A4', 1)], 1),
        ('A5', 'condition d\'un if, d\'un elif, d\'un while', s('if false', ' echo non', 'elif zzz', ' echo non', 'fi', 'while cat NEANT', ' echo non', 'done', 'echo ok $?'),
         ['zzz : commande inconnue', 'NEANT : fichier introuvable', 'ok 0'], 0),
        ('A6', 'une LISTE à plusieurs commandes : aucune ne compte', s('if false ; cat NEANT ; true', ' echo a', 'fi'), ['NEANT : fichier introuvable', 'a'], 0),
        ('A7', 'dans un for : la ligne fautive', s('for A in 1 2 3', ' echo $A', ' test $A != 2', 'done', 'echo non'), ['1', '2', arret('A7', 3)], 1),
        ('A8', 'dans un if dans un while', s('N=0', 'while test $N -lt 3', ' let N=N+1', ' if test $N = 2', '  cat NEANT', ' fi', ' echo $N', 'done', 'echo non'),
         ['1', 'NEANT : fichier introuvable', arret('A8', 5)], 1),
        ('A9', 'un bloc qui finit sur un && faux n\'arrête pas', s('if true', ' false && true', 'fi', 'echo ok $?'), ['ok 1'], 0),
        ('AA', 'commande inconnue', s('echo 1', 'zzz', 'echo non'), ['1', 'zzz : commande inconnue', arret('AA', 2, 127)], 127),
        ('AB', 'exit dans une boucle : pas de message', s('for A in 1 2', ' echo $A', ' exit 4', 'done', 'echo non'), ['1'], 4),
        ('AC', 'exit seul : 0', s('false || exit', 'echo non'), [], 0),
        ('AD', 'un tube : le code de la dernière commande', s('false | true', 'echo ok', 'true | false', 'echo non'), ['ok', arret('AD', 3)], 1),
        ('AE', 'redirection puis || : rattrapé', s('echo x > F.O && false || echo r'), ['r'], 0),
        ('AF', 'un script qui finit sur un && faux rend son code', s('echo a', 'false && echo non'), ['a'], 1),
        ('AG', 'faute dans la condition d\'un bloc imbriqué puis dans le corps', s('if true', ' if false && true', '  echo non', ' fi', ' cat NEANT', 'fi'),
         ['NEANT : fichier introuvable', arret('AG', 5)], 1),
        ('AH', 'la condition vaut pour les blocs qu\'elle contient', s('for A in 1', ' if false || false', '  echo non', ' else', '  false', ' fi', 'done'), [arret('AH', 5)], 1),
    ]
    e = H('H16', noyau, fichiers=les_fichiers(cas))
    cas_scripts(e, cas)
    ligne_h(e, 'false ; echo suite', ['suite'], 0, titre='à l\'invite, une erreur n\'arrête rien')
    return e


# ======================================================================================================
#  §5 : PROFIL.SH
# ======================================================================================================
def H17_profil(noyau):
    """§5 : PROFIL.SH absent puis juste : fait à l'ouverture de chaque Terminal, avant l'invite ; rien pour un Terminal lancé avec un argument"""
    e = H('H17a', noyau)
    r = e.cmd('set')
    e.ok('sans PROFIL.SH : l\'invite tout de suite (colonne 11, première ligne), aucune variable, aucun message', r.sortie == [], r.sortie)
    e.fin()
    profil = s('echo bonjour', 'P=oui', 'echo $P >> LOG.TXT', 'for A in 1 2', ' echo tour $A', 'done')
    e2 = H('H17b', noyau, fichiers=[f('PROFIL.SH', profil), f('A.TXT', 'a\n')], demarrer=False)
    e2.res = e.res + e2.res
    haut = e2.boot_p()
    e2.ok('PROFIL.SH juste : ce qu\'il écrit vient avant la première invite', haut == ['bonjour', 'tour 1', 'tour 2'], haut)
    e2.exiger_shell()
    ligne_h(e2, 'echo $P$A', ['oui2'], 0, titre='les variables de PROFIL.SH sont celles du Terminal')
    e2.egal('LOG.TXT : PROFIL.SH fait une fois', e2.fichier('LOG.TXT'), b'oui\n')

    def autre(cmd):
        e2.run('cd')
        e2.taper_t(cmd)
        e2.entree_t()
        e2.banc.images(150)
        e2.activer_terminal()
        e2.banc.images(20)

    autre('terminal &')
    e2.egal('un second Terminal refait PROFIL.SH', e2.fichier('LOG.TXT'), b'oui\noui\n')
    autre('terminal A.TXT &')
    e2.egal('un Terminal lancé avec un argument ne le fait pas', e2.fichier('LOG.TXT'), b'oui\noui\n')
    return e2


def H18_profil_faux(noyau):
    """§5 : une erreur arrête PROFIL.SH avec son message, puis l'invite vient ; bloc pas fermé aussi"""
    def nom_ok(x, n, c):
        return bool(re.fullmatch(r'sh : /?PROFIL\.SH ligne %s : arrêt \(code %d\)' % (n, c), x, re.I))
    e = H('H18a', noyau, fichiers=[f('PROFIL.SH', s('echo avant', 'P=1', 'cat NEANT', 'echo non', 'P=2'))], demarrer=False)
    haut = e.boot_p()
    e.ok('erreur ligne 3 : le message, l\'arrêt, puis l\'invite [ambigu : PROFIL.SH ou /PROFIL.SH]',
         haut[:2] == ['avant', 'NEANT : fichier introuvable'] and len(haut) == 3 and nom_ok(haut[2], 3, 1), haut)
    e.exiger_shell()
    ligne_h(e, 'echo $P', ['1'], 0, titre='ce qui précède la faute est fait, pas la suite ; le Terminal répond')
    e.fin()
    e2 = H('H18b', noyau, fichiers=[f('PROFIL.SH', s('echo x', 'fi', 'echo non'))], demarrer=False)
    e2.res = e.res + e2.res
    haut = e2.boot_p()
    e2.ok('« fi » seul dans PROFIL.SH : le message et l\'arrêt', haut[:2] == ['x', 'fi : pas à sa place'] and len(haut) == 3 and nom_ok(haut[2], 2, 2), haut)
    e2.exiger_shell()
    return e2


# ======================================================================================================
#  §4 : les tubes
# ======================================================================================================
def gros(n):
    """n caractères : des lignes de 40 (39 + LF), la suite dépend de la place ; le dernier est un LF."""
    t = ''.join(('%04d ' % k) + 'abcdefghijklmnopqrstuvwxyzABCDEFGH'[:34] + '\n' for k in range(n // 40 + 2))
    return t[:n - 1] + '\n' if n else ''          # finit par LF : « cat » d'aujourd'hui en ajoute un à un fichier qui n'en a pas


COUPE = M.MSG_COUPE


def wc0(d):
    return ('%7u %7u %7u' % (d.count(b'\n'), MT.compte_mots(d), len(d)))


def H19_tubes_tailles(noyau):
    """§4 : 0, 1, 15 999, 16 000 et 16 001 caractères dans un tube ; un programme qui écrit plus de 16 000"""
    tailles = [0, 1, 15999, 16000, 16001]
    fich = [f('F%d' % k, gros(n)) for k, n in enumerate(tailles)]
    fich += [f('T%d' % k, s('cat F%d > H%d' % (k, k), 'cat F%d | cat > O%d' % (k, k), 'cat F%d | wc' % k, 'echo $?')) for k in range(len(tailles))]
    fich += [f('P1', s('compte 4000 | wc', 'compte 4000 | cat > C.O', 'echo $?')), f('P2', s('compte 4000 > L.O | cat', 'echo $?'))]
    e = H('H19', noyau, fichiers=fich)
    for k, n in enumerate(tailles):
        o = e.run('sh T%d' % k, images=3000)
        h = e.fichier('H%d' % k)
        g = e.fichier('O%d' % k)
        if h is None:
            e.ok('%d caractères : cat > fichier' % n, False, o)
            continue
        if len(h) != n:
            e.note('cat F%d > H%d : %d octets pour un fichier de %d' % (k, k, len(h), n))
        coupe = len(h) > M.TUBE_MAX
        att = ([COUPE, COUPE] if coupe else []) + [wc0(h[:M.TUBE_MAX]), '0']
        e.ok('%d caractères : wc par le tube%s' % (n, ', « sortie coupée » à chaque tube' if coupe else ', sans message'), o == att, 'attendu %s ; obtenu %s' % (att, o))
        e.ok('%d caractères : ce qui sort du tube = les %d premiers de « cat F > H », octet pour octet' % (n, min(len(h), M.TUBE_MAX)), g == h[:M.TUBE_MAX],
             'longueur %s au lieu de %d ; premier écart %s' % (None if g is None else len(g), min(len(h), M.TUBE_MAX),
                                                             next((i for i, (a, b) in enumerate(zip(g or b'', h)) if a != b), None)))
    plein = ST.S8.compte(4000)
    o = e.run('sh P1', images=6000)
    att = [COUPE, wc0(plein[:M.TUBE_MAX]), COUPE, '0']
    e.ok('un programme qui écrit %d caractères dans un tube : coupé à 16 000 (pas à 8 000)' % len(plein), o == att, 'attendu %s ; obtenu %s' % (att, o))
    c = e.fichier('C.O')
    e.ok('...les 16 000 premiers (« cat » peut ajouter le LF qui manque à la fin)', c in (plein[:M.TUBE_MAX], plein[:M.TUBE_MAX] + b'\n'),
         'longueur %s ; fin %r' % (None if c is None else len(c), c and c[-20:]))
    o = e.run('sh P2', images=6000)
    e.ok('« compte 4000 > L.O | cat » : la redirection vaut pour sa commande (coupe des programmes à 8 000), rien ne passe [ambigu]',
         o == ['compte : sortie coupée à 8000 caractères', '0'] or (len(o) == 2 and o[0].endswith(' : sortie coupée à 8000 caractères') and o[1] == '0'), o)
    return e


F_TXT = s(*['%s %d %s' % (['alpha', 'Beta', 'gamma', 'DELTA', 'al pha'][k % 5], k, 'x' * (k % 7)) for k in range(30)]).encode('latin-1')
FILTRES = [('cat', lambda d: d), ('grep al', lambda d: MT.grep_modele([('F', d)], b'al')[0]), ('grep -n a', lambda d: MT.grep_modele([('F', d)], b'a', n=True)[0]),
           ('grep -i -c ALPHA', lambda d: MT.grep_modele([('F', d)], b'ALPHA', i=True, c=True)[0]), ('grep -v a', lambda d: MT.grep_modele([('F', d)], b'a', v=True)[0]),
           ('grep "al pha"', lambda d: MT.grep_modele([('F', d)], b'al pha')[0]), ('head -n 3', lambda d: MT.head_modele(d, 3)), ('tail -n 3', lambda d: MT.tail_modele(d, 3)),
           ('head', MT.head_modele), ('tail', MT.tail_modele), ('hexdump -n 40', lambda d: MT.hexdump_modele(d, 40)), ('wc', None)]


def H20_tubes_filtres(noyau):
    """§4 : chaque filtre avec et sans nom de fichier : même résultat ; un nom de fichier passe avant le tube"""
    a = ['%s F.TXT > D%d' % (c, k) for k, (c, _) in enumerate(FILTRES)]
    b = ['cat F.TXT | %s > P%d' % (c, k) for k, (c, _) in enumerate(FILTRES)]
    c = s('echo zz | cat F.TXT > Q1', 'cat F.TXT | grep al F.TXT > Q2', 'echo zz | wc F.TXT > Q3', 'cat F.TXT | echo yy', 'cat F.TXT | echo8 x y',
          'echo "a|b" | cat', 'echo a|cat', 'echo zz | head -n 1 F.TXT')
    e = H('H20', noyau, fichiers=[f('F.TXT', F_TXT), f('A1', s(*a)), f('A2', s(*b)), f('A3', c)])
    e.attendu('les filtres avec le fichier : rien à l\'écran', 'sh A1', [], 0, images=3000)
    e.attendu('les mêmes par un tube : rien à l\'écran', 'sh A2', [], 0, images=3000)
    for k, (cmd, mod) in enumerate(FILTRES):
        d, p = e.fichier('D%d' % k), e.fichier('P%d' % k)
        if mod is None:
            att_d = (MT.wc_ligne('F.TXT', F_TXT) + '\n').encode()
            att_p = [wc0(F_TXT)]
            e.ok('wc F.TXT', d is not None and d.rstrip() == att_d.rstrip(), d)
            e.ok('... | wc : les mêmes trois nombres, sans nom', p is not None and MT.ecran(p) == att_p, p)
        else:
            e.ok('%s F.TXT' % cmd, d == mod(F_TXT), 'attendu %r ; obtenu %r' % (mod(F_TXT)[:120], d and d[:120]))
            e.ok('... | %s : le même résultat, octet pour octet' % cmd, p == mod(F_TXT), 'attendu %r ; obtenu %r' % (mod(F_TXT)[:120], p and p[:120]))
    e.attendu('le nom de fichier passe avant le tube ; une commande qui ne lit pas l\'ignore ; « | » entre guillemets ; sans espaces', 'sh A3',
              ['yy', 'x y', 'a|b', 'a', F_TXT.decode().split('\n')[0].rstrip()], 0)
    e.egal('cat F.TXT sous un tube', e.fichier('Q1'), F_TXT)
    e.egal('grep al F.TXT sous un tube : sans « NOM: »', e.fichier('Q2'), MT.grep_modele([('F', F_TXT)], b'al')[0])
    q3 = e.fichier('Q3')
    e.ok('wc F.TXT sous un tube', q3 is not None and q3.rstrip() == MT.wc_ligne('F.TXT', F_TXT).encode(), q3)
    return e


def H21_tubes_programmes(noyau):
    """§4 : trois tubes, programmes attachés qui lisent getchar() (et qui ne lisent pas tout), codes de retour"""
    d = F_TXT
    ga = MT.grep_modele([('F', d)], b'a')[0]

    def getc(x):
        return 'car=%d lig=%d som=%d' % (len(x), x.count(b'\n'), sum(x) & 0xFFFF)
    big = gros(12000)
    cas = [
        ('P1', 'trois tubes', s('cat F.TXT | grep a | head -n 5 | wc', 'cat F.TXT|grep a|tail -n 4|grep -c a', 'cat F.TXT | grep a | grep -v al | head -n 2'),
         [wc0(MT.head_modele(ga, 5)), '4'] + MT.ecran(MT.head_modele(MT.grep_modele([('F', ga)], b'al', v=True)[0], 2)), 0),
        ('P2', 'getchar() et la fin de l\'entrée', s('cat F.TXT | getc8', 'echo abc | getc8', 'cat VIDE | getc8', 'echo abc def | lit', 'cat F.TXT | grep a | getc8'),
         [getc(d), getc(b'abc\n'), getc(b''), 'ABC DEF', getc(ga)], 0),
        ('P3', 'des programmes qui ne lisent pas tout', s('cat BIG | getc8 p', 'cat BIG | compte 2', 'cat BIG | echo ok', 'cat BIG | code 0', 'cat BIG | head -n 1', 'echo fin'),
         ['p=000', '1', '2', 'ok', big.split('\n')[0], 'fin'], 0),
        ('P4', 'le code est celui de la dernière commande', s('echo a | code 5 || echo c=$?', 'echo a | grep z || echo c=$?', 'cat NEANT | wc', 'echo $?',
                                                            'false | echo b', 'echo $?', 'echo a | zzz || echo c=$?'),
         ['c=5', 'c=1', 'NEANT : fichier introuvable', wc0(b''), '0', 'b', '0', 'zzz : commande inconnue', 'c=127'], 0),
        ('P5', 'un programme au milieu : sa sortie passe dans le tube', s('cat F.TXT | getc8 | grep car', 'echo abc | lit | cat', 'compte 30 | tail -n 2', 'echo | printf8 | head -n 2'),
         [getc(d), 'ABC', '29', '30', 'n=42 ok', 'abc'], 0),
        ('P6', 'a finit avant que b commence', s('compte 200 > C.O ; cat C.O | tail -n 1', 'echo un > U.O ; cat U.O | cat', 'compte 500 | tail -n 1'), ['200', 'un', '500'], 0),
    ]
    e = H('H21', noyau, fichiers=[f('F.TXT', d), f('VIDE', ''), f('BIG', big), f('P7', s('cat F16001 | getc8')), f('F16001', gros(16001)),
                                  f('P8', s('ls SOUS | grep TXT > Q.O', 'ls SOUS > L.O', 'grep TXT L.O > R.O')), ('d', 'SOUS'), f('SOUS/A.TXT', 'a'), f('SOUS/B.C', 'b')] + les_fichiers(cas))
    for nom, titre, _, lignes, code in cas:
        e.attendu('%s (%s)' % (titre, nom), 'sh ' + nom, lignes, code, images=3000)
    e.attendu('16 001 caractères vers getchar() : coupé, puis 16 000 lus', 'sh P7', [COUPE, getc(gros(16001).encode()[:16000])], 0, images=6000)
    e.run('sh P8')
    q, r = e.fichier('Q.O'), e.fichier('R.O')
    e.ok('ls | grep : les mêmes lignes que grep sur « ls > fichier »', q is not None and q == r and b'A.TXT' in q, '%r contre %r' % (q, r))
    return e


def H22_tubes_refus(noyau):
    """§4 : « CMD : pas dans un tube », code 2, rien n'est fait"""
    a = ['cc X.C | wc', 'echo a | cc X.C', 'as X.S | wc', 'cd SOUS | wc']
    b = ['sh Z | wc', 'exit | wc', 'echo a | exit 3', 'echo zz > T.O | cd SOUS']
    blocs = [('if', s('echo a | if true', ' echo non', 'fi')), ('while', s('echo a | while false', ' echo non', 'done')), ('for', s('for A in 1', ' echo non', 'done | wc')),
             ('if', s('if true', ' echo non', 'fi | wc')), ('lit', s('echo a | lit &')), ('X', s('X=1 | wc')), ('X', s('echo a | X=1'))]
    fich = [f('Z', 'echo non\n'), f('X.C', 'int main(){return 0;}\n'), f('X.S', '\n'), ('d', 'SOUS'),
            f('R1', s(*['%s || echo e=$?' % x for x in a], 'pwd')), f('R2', s(*['%s || echo e=$?' % x for x in b], 'pwd', 'echo encore'))]
    fich += [f('K%d' % k, t) for k, (_, t) in enumerate(blocs)]
    e = H('H22', noyau, fichiers=fich)
    e.attendu('cc, cc, as, cd dans un tube', 'sh R1', ['cc : pas dans un tube', 'e=2', 'cc : pas dans un tube', 'e=2', 'as : pas dans un tube', 'e=2', 'cd : pas dans un tube', 'e=2', '/'], 0)
    e.attendu('sh, exit, cd dans un tube : le script continue', 'sh R2',
              ['sh : pas dans un tube', 'e=2', 'exit : pas dans un tube', 'e=2', 'exit : pas dans un tube', 'e=2', 'cd : pas dans un tube', 'e=2', '/', 'encore'], 0)
    e.ok('rien n\'est fait : ni T.O, ni X.IRX, ni X.S changé', e.fichier('T.O') is None and e.fichier('X.IRX') is None and e.fichier('X.S') == b'\n', e.noms())
    for k, (cmd, texte) in enumerate(blocs):
        o = e.run('sh K%d' % k)
        nom = r'(?i:x|x=1)' if cmd == 'X' else {'if': 'if|fi', 'for': 'for|done', 'while': 'while|done'}.get(cmd, cmd)      # le mot qui ouvre ou celui qui ferme
        nom = '(?:%s)' % nom
        e.ok('« %s » : « %s : pas dans un tube », puis l\'arrêt (code 2)%s' % (texte.strip().replace('\n', ' / '), cmd, ' [ambigu : X ou X=1]' if cmd == 'X' else ''),
             len(o) == 2 and re.fullmatch(nom + ' : pas dans un tube', o[0]) and re.fullmatch(r'sh : K%d ligne \d : arrêt \(code 2\)' % k, o[1]) and e.etat() == 2, o)
    ligne_h(e, 'echo "($X)"', ['()'], 0, titre='l\'affectation dans un tube n\'a pas été faite')
    return e


def H23_tube_au_clavier(noyau):
    """§1 et §4 à l'invite : « | » et « || » (le clavier du moniteur n'a pas « | » : essai d'AltGr+6, noté sans juger)"""
    e = H('H23', noyau)
    h6, _ = ST.hid_car('-')                       # la touche 6 d'un clavier AZERTY
    e.efface()
    e.taper_t('echo a ')
    e.banc.touche(h6, (0xE6,))
    e.banc.images(4)
    l, c, _ = e.lt()
    ecrit = l[c[0]] if c else ''
    a_la_barre = ecrit == INVITE + ' echo a |'
    e.note('AltGr+6 à l\'invite écrit %r : %s' % (ecrit, 'les tubes se tapent' if a_la_barre else 'AUCUNE TOUCHE ne donne « | » : les tubes et « || » ne se tapent pas à l\'invite'))
    for _ in range(12):
        e.banc.touche(ST.HID_RETOUR)
    if a_la_barre:
        def barre(texte, lignes):
            e.efface()
            morceaux = texte.split('|')
            for i, m in enumerate(morceaux):
                if i:
                    e.banc.touche(h6, (0xE6,))
                e.taper_t(m)
            e.entree_t()
            o = e.finir(texte)
            e.ok('à l\'invite : « %s »' % texte, o == lignes, o)
        barre('echo abc | wc', [wc0(b'abc\n')])
        barre('false || echo b', ['b'])
        barre('echo a|cat|wc', [wc0(b'a\n')])
        barre('cc X.C | wc', ['cc : pas dans un tube'])
    else:
        e.ok('(les tubes à l\'invite ne sont pas essayés : pas de touche pour « | » ; le reste du Terminal répond)', e.run('echo ok') == ['ok'])
    return e


def H24_more(noyau):
    """§4 : more : page, Espace, Entrée, q, Échap ; fichier court ; dans un tube"""
    long_ = s(*['L%03d' % k for k in range(1, 61)])
    e = H('H24', noyau, fichiers=[f('F60', long_), f('F3', s('un', 'deux', 'trois')), f('M1', s('cat F60 | more', 'echo fin $?'))])

    def vus():
        l, c, a = e.lt()
        return [int(x[1:]) for x in l if re.fullmatch(r'L\d{3}', x)], e._invite(l, c), l

    def touche(h, images=12):
        e.banc.touche(h)
        e.banc.images(images)

    def q():
        e.taper_t('q')
        e.banc.images(12)

    def premiere(cmd):
        e.partir(cmd, images=40)
        n, inv, l = vus()
        e.ok('%s : la première page, L001 et la suite (18 à 21 lignes), puis attente' % cmd, n[:1] == [1] and n == list(range(1, len(n) + 1)) and 18 <= len(n) <= 21 and not inv, l)
        return max(n or [0])

    k = premiere('more F60')
    touche(HID_ESPACE, 30)
    n, inv, l = vus()
    k2 = max(n or [0])
    e.ok('Espace : la page suivante, à la suite', 18 <= k2 - k <= 21 and n == list(range(n[0], k2 + 1)) and n[0] <= k + 1 and not inv, 'de %d à %d : %s' % (k, k2, l))
    touche(HID_ENTREE)
    n, inv, l = vus()
    e.ok('Entrée : une ligne de plus', max(n or [0]) == k2 + 1 and not inv, l)
    q()
    fini, haut, l = e.attendre_fin(120)
    e.ok('q : fin, rien de plus n\'est écrit', fini and 'L%03d' % (k2 + 2) not in haut, l)
    e.ok('...code 0', e.etat() == 0)
    premiere('more F60')
    e.echap(20)
    fini, haut, l = e.attendre_fin(120)
    e.ok('Échap : fin', fini and 'L040' not in haut, l)
    c = e.etat()
    e.ok('...code 0 (§4 : « q ou Échap : fin (code 0) »)', c == 0, c)
    premiere('more F60')
    tous = 0
    for _ in range(8):
        n, inv, l = vus()
        tous = max([tous] + n)
        if inv:
            break
        touche(HID_ESPACE, 30)
    n, inv, l = vus()
    e.ok('Espace jusqu\'au bout : L060 puis l\'invite', inv and max(n or [0]) == 60, l)
    e.ok('...code 0', e.etat() == 0)
    e.partir('more F3', images=40)
    fini, haut, l = e.attendre_fin(60)
    if not fini:
        e.note('more sur 3 lignes attend une touche')
        q()
        fini, haut, l = e.attendre_fin(60)
    e.ok('un fichier court : tout est montré, et l\'invite [ambigu : attend-il une touche ?]', fini and [x for x in haut if x in ('un', 'deux', 'trois')] == ['un', 'deux', 'trois'], l)
    ligne_h(e, 'more NEANT', ['NEANT : fichier introuvable'], 1)
    o = e.run('more')
    e.ok('more sans fichier ni tube : un message, code non nul [ambigu : lequel]', len(o) == 1 and e.etat() not in (0, None), o)
    e.partir('sh M1', images=60)
    n, inv, l = vus()
    e.ok('dans un tube : la première page, puis attente', n[:1] == [1] and not inv and 18 <= len(n) <= 21, l)
    q()
    fini, haut, l = e.attendre_fin(200)
    e.ok('...q : fin, le script continue', fini and haut[-1:] == ['fin 0'], l)
    return e


# ======================================================================================================
#  §1, §2 : Échap ; le bureau vit
# ======================================================================================================
def H25_echap(noyau):
    """§1 et §2 : Échap arrête toute la ligne (130) : boucle, boucle vide, tube, programme attaché, read"""
    e = H('H25', noyau, fichiers=[f('W1', s('echo debut', 'while true', 'do', 'done', 'echo non')), f('W2', s('boucle | wc', 'echo non')),
                                  f('W3', s('read X', 'echo non')), f('W4', s('for A in 1 2 3', ' while true', '  true', ' done', ' echo non', 'done', 'echo non'))])

    def arreter(texte, images=120, maintien=40):
        e.partir(texte, images=images)
        fini, haut, l = e.attendre_fin(0)
        e.ok('« %s » tourne encore après %d images' % (texte, images), not fini, l[:8])
        e.echap(maintien)
        fini, haut, l = e.attendre_fin(600)
        e.ok('« %s » : Échap tenue rend l\'invite' % texte, fini, [x for x in l if x][-6:])
        if not fini:
            raise ST.Bloque('Échap n\'arrête pas « %s »' % texte)
        avant = e.lt()[0]
        e.banc.images(30)
        e.ok('...et plus rien ne s\'écrit ensuite', e.lt()[0] == avant, e.lt()[0][-6:])
        return haut

    def sain():
        o = e.run('echo ok')
        e.ok('...le Terminal répond encore', o == ['ok'], o)

    for texte in ('while true; do true; done; echo non', 'while true; do done', 'for A in 1 2; do while true; do true; done; done'):
        o = arreter(texte)
        e.ok('%s : rien après la boucle' % texte, 'non' not in o, o)
        c = e.etat()
        e.ok('%s : $? = 130%s' % (texte, ' [ambigu : boucle vide]' if texte.endswith('do done') else ''), c == 130, c)
        sain()
    o = arreter('compte 3 ; boucle ; echo non', images=200)
    c = e.etat()
    e.ok('un programme attaché : toute la ligne s\'arrête (pas de « non »), $? = 130', 'non' not in o and c == 130, '%s code %s' % (o[-4:], c))
    sain()
    o = arreter('sh W1')
    c = e.etat()
    e.ok('script, boucle vide : « sh : arrêté (ligne N) » (rapport 08 §3.7), $? = 130',
         c == 130 and 'non' not in o and any(re.fullmatch(r'sh : arrêté \(ligne [2-4]\)', x) for x in o), '%s code %s' % (o, c))
    sain()
    o = arreter('sh W4')
    c = e.etat()
    e.ok('script, deux boucles : tout le script s\'arrête, $? = 130', c == 130 and 'non' not in o, '%s code %s' % (o, c))
    sain()
    o = arreter('sh W2', images=400)
    c = e.etat()
    e.ok('pendant un tube (boucle | wc) : la ligne s\'arrête, wc n\'écrit rien, $? = 130', c == 130 and 'non' not in o and not any(re.fullmatch(r'\s+\d+\s+\d+\s+\d+', x) for x in o),
         '%s code %s' % (o, c))
    sain()
    o = arreter('read X', images=40)
    c = e.etat()
    e.ok('Échap pendant read : code 1 (§3) ou 130 (§1) [ambigu]', c in (1, 130), c)
    e.note('Échap pendant read à l\'invite : code %s, écran %s' % (c, o))
    sain()
    o = arreter('sh W3', images=40)
    c = e.etat()
    e.ok('Échap pendant read dans un script : la suite n\'est pas faite, code 1 ou 130 [ambigu]', c in (1, 130) and 'non' not in o, '%s code %s' % (o, c))
    e.note('Échap pendant read en script : code %s, écran %s' % (c, o))
    sain()
    return e


def H26_bureau_vivant(noyau):
    """§2 : une boucle rend la main au bureau : un autre programme et le pointeur vivent pendant while true"""
    e = H('H26', noyau)
    e.lancer_fond('tic &', prog='TIC')
    a = e.n_uart('TIC', '1')

    def tics():
        v = [int(x[1]) for x in e.banc.messages() if len(x) == 2 and x[0] == 'TIC' and x[1].isdigit()]
        return max(v or [0])
    t0 = tics()
    e.banc.images(200)
    repos = tics() - t0
    e.ok('TIC avance quand le Terminal attend (%d fois en 200 images)' % repos, repos >= 5, a)
    for texte in ('while true; do true; done', 'while true; do echo y; done'):
        e.partir(texte, images=30)
        fini, haut, l = e.attendre_fin(0)
        e.ok('« %s » tourne' % texte, not fini, l[:5])
        t0 = tics()
        e.banc.images(200)
        d = tics() - t0
        e.ok('pendant « %s » : TIC avance (%d fois en 200 images, %d au repos)' % (texte, d, repos), d >= max(2, repos // 3), d)
        avant = BA.vers565(e.banc.ecran())[600:720, 1000:1280].copy()
        e.vers(1100, 650)
        e.banc.images(6)
        apres = BA.vers565(e.banc.ecran())[600:720, 1000:1280]
        e.ok('...le pointeur bouge', (avant != apres).any())
        e.vers(1270, 712)
        e.echap(40)
        fini, haut, l = e.attendre_fin(600)
        e.ok('...Échap l\'arrête', fini, l[-5:])
        if not fini:
            raise ST.Bloque('Échap n\'arrête pas la boucle')
    ligne_h(e, 'N=0;while test $N -lt 99;do let N=N+1;done;echo $N', ['99'], 0, titre='99 tours à l\'invite')
    return e


# ======================================================================================================
#  Scripts au hasard
# ======================================================================================================
def hasard(nom_banc, noyau, combien, base, **quoi):
    fich = [f(n, d) for n, d in M.FICHIERS_JOKERS.items()]
    scripts = []
    for k in range(combien):
        im, sh, _, g = M.hasard(base + k, M.FICHIERS_JOKERS, **quoi)
        nom = 'R%02d' % (k + 1)
        m = M.Shell(M.FICHIERS_JOKERS)
        m.script(im, args=(nom,))
        scripts.append((nom, g, im, m.lignes(), m.etat))
        fich.append(f(nom, im))
    e = H(nom_banc, noyau, fichiers=fich)
    rates = 0
    for nom, g, im, lignes, code in scripts:
        o = e.run('sh ' + nom, images=2400)
        c = e.etat()
        bon = pareil(o, lignes) and c == code
        e.ok('%s (graine %d, %d lignes) : sortie et $?' % (nom, g, im.count('\n')), bon, 'attendu %s $?=%s ; obtenu %s $?=%s' % (lignes, code, o, c))
        if not bon and rates < 3:
            rates += 1
            print('------ %s\n%s------' % (nom, im), flush=True)
    return e


def H27_hasard_1(noyau):
    """scripts au hasard : blocs imbriqués, break, continue, && ||, variables, jokers, guillemets (30)"""
    return hasard('H27', noyau, 30, 100 + GRAINE * 1000, max_prof=3)


def H28_hasard_2(noyau):
    """scripts au hasard : 30 autres"""
    return hasard('H28', noyau, 30, 200 + GRAINE * 1000, max_prof=4)


def H29_hasard_profonds(noyau):
    """scripts au hasard avec une colonne de 8 ou 9 blocs"""
    fich = []
    scripts = []
    for k in range(24):
        prof = 9 if k % 3 == 2 else 8
        im, sh, _, g = M.hasard(300 + GRAINE * 1000 + k, M.FICHIERS_JOKERS, max_prof=2, profond=prof)
        nom = 'R%02d' % (k + 1)
        m = M.Shell(M.FICHIERS_JOKERS)
        m.script(im, args=(nom,))
        scripts.append((nom, g, prof, im, m.lignes(), m.etat))
        fich.append(f(nom, im))
    e = H('H29', noyau, fichiers=[f(n, d) for n, d in M.FICHIERS_JOKERS.items()] + fich)
    for nom, g, prof, im, lignes, code in scripts:
        o = e.run('sh ' + nom, images=2400)
        c = e.etat()
        e.ok('%s (graine %d, %d blocs) : sortie et $?' % (nom, g, prof), pareil(o, lignes) and c == code, 'attendu %s $?=%s ; obtenu %s $?=%s' % (lignes, code, o, c))
    return e


def H30_hasard_fautes(noyau):
    """scripts au hasard avec une faute (mot mal placé, && seul, commande qui échoue) au milieu"""
    return hasard('H30', noyau, 30, 400 + GRAINE * 1000, max_prof=3, faute=True)


# ======================================================================================================
#  §7 : aide, Tab, EXEMPLE.SH
# ======================================================================================================
def H31_aide_tab_exemple(noyau):
    """§7 : AIDE.TXT (une section par nouveauté), aide CMD, Tab, apps/exemples/EXEMPLE.SH"""
    aide = os.path.join(ST.CFG['apps'], 'AIDE.TXT')
    texte = open(aide, 'rb').read() if os.path.exists(aide) else b''
    ex = os.path.join(IRCH, 'apps', 'exemples', 'EXEMPLE.SH')
    fich = [f('AIDE.TXT', texte)] + ([f('EXEMPLE.SH', open(ex, 'rb').read())] if os.path.exists(ex) else [])
    e = H('H31', noyau, fichiers=fich, aide=False)
    sections = [x.split()[0] for x in texte.decode('latin-1').replace('\r', '').split('\n') if x.startswith('@') and x.split()]
    for n in ('if', 'while', 'for', 'test', 'let', 'read', 'true', 'false', 'more'):
        e.ok('AIDE.TXT a une section @%s' % n, '@' + n in sections, sections)
    for n in ('if', 'let', 'more'):
        o = e.run('aide ' + n)
        e.ok('aide %s écrit sa section' % n, len(o) >= 1 and not any('pas d\'aide' in x or 'introuvable' in x for x in o), o[:4])
    o = e.run('aide')
    e.note('aide seul : %s' % o)
    for debut, mot in (('tru', 'true'), ('fals', 'false'), ('mor', 'more')):
        e.efface()
        e.taper_t(debut)
        e.banc.touche(HID_TAB)
        e.banc.images(20)
        l, c, _ = e.lt()
        e.ok('Tab : « %s » devient « %s »' % (debut, mot), bool(c) and l[c[0]] == INVITE + ' ' + mot, l[c[0]] if c else l[:4])
        for _ in range(8):
            e.banc.touche(ST.HID_RETOUR)
    e.ok('apps/exemples/EXEMPLE.SH existe', os.path.exists(ex))
    if os.path.exists(ex):
        e.partir('sh EXEMPLE.SH', images=30)
        ecrans = []
        for _ in range(30):
            fini, haut, l = e.attendre_fin(100)
            ecrans.append(l)
            if fini:
                break
            e.entree_t()                       # un read, ou une page de more
        e.ok('sh EXEMPLE.SH finit', fini, ecrans[-1])
        mal = [x for l in ecrans for x in l if re.search(r'commande inconnue|pas à sa place|il manque (fi|done)|: arrêt|invalide|trop de blocs|pas dans un tube', x)]
        e.ok('...sans message de faute', not mal, mal[:5])
        e.ok('...code 0', e.etat() == 0)
    return e


SCENARIOS = [H00_regle_dor, H01_enchainer_invite, H02_enchainer_script, H03_si_invite, H04_si_script, H05_boucles_invite, H06_boucles_script, H07_for_jokers, H08_test,
             H09_test_fautes, H10_let, H11_let_hasard_1, H12_let_hasard_2, H13_read, H14_blocs, H15_messages, H16_errexit, H17_profil, H18_profil_faux, H19_tubes_tailles,
             H20_tubes_filtres, H21_tubes_programmes, H22_tubes_refus, H23_tube_au_clavier, H24_more, H25_echap, H26_bureau_vivant, H27_hasard_1, H28_hasard_2,
             H29_hasard_profonds, H30_hasard_fautes, H31_aide_tab_exemple]


def main():
    global GRAINE, ENREGISTRE
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', help='IRCHYS.IMX (sortie de os/faire.sh)')
    ap.add_argument('--apps', default=os.path.join(IRCH, 'build', 'os'), help='le dossier de TERMINAL.IRX et TERMINAL.BK2')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--graine', type=int, default=None, help='autre graine pour les suites au hasard (H11, H12, H27-H30)')
    ap.add_argument('--enregistre', action='store_true', help='H00 : refaire reference_shell.json (sur le Terminal d\'AVANT le shell)')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join('%s : %s' % (x.__name__, (x.__doc__ or '').strip().split('\n')[0]) for x in SCENARIOS))
        return 0
    if not a.noyau or not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX (os/faire.sh le fabrique)')
        return 2
    if not BA.CA.principal_verifie():
        return 2
    GRAINE = 1 if a.graine is None else a.graine
    ENREGISTRE = a.enregistre
    ST.CFG['apps'] = os.path.abspath(a.apps)
    os.makedirs(ST.SORTIE, exist_ok=True)
    compiler()
    choix = [x for x in SCENARIOS if not a.noms or any(x.__name__.startswith(n) for n in a.noms)]
    if ENREGISTRE:
        choix = [H00_regle_dor]
    tot_ok, tot, echecs, notes = 0, 0, [], []
    for fn in choix:
        n = fn.__name__
        t0 = time.time()
        print('== %s : %s' % (n, (fn.__doc__ or '').strip().split('\n')[0]), flush=True)
        try:
            e = fn(os.path.abspath(a.noyau))
            e.fin()
        except PasDeShell as ex:
            print('   ECHEC ce Terminal n\'a pas le shell du rapport 31 : « true » répond « %s ». Suite arrêtée (seule H00, la règle d\'or, vaut pour lui).' % ex)
            return 1
        except Exception as ex:      # noqa: BLE001
            if not isinstance(ex, ST.Bloque):
                traceback.print_exc()
            print('   ECHEC %s : %s' % ('scénario bloqué' if isinstance(ex, ST.Bloque) else 'exception', str(ex)[:600]))
            echecs.append((n, str(ex)[:300]))
            tot += 1
            continue
        tot += len(e.res)
        tot_ok += sum(1 for r in e.res if r[0])
        echecs += [(n, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
        notes += ['[%s] %s' % (n, t) for t in e.notes]
        print('   (%s : %.0f s)' % (n, time.time() - t0), flush=True)
    for t in notes:
        print('   NOTE %s' % t[:400])
    print('\n== bilan : %d / %d vérifications OK ; %d échecs' % (tot_ok, tot, len(echecs)))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs and tot else 1


if __name__ == '__main__':
    sys.exit(main())
