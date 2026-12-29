#!/usr/bin/env python3
"""relie.py : assemble les deux banques de code du gestionnaire de fichiers (rapport 16). Lancé par faire.sh :
     relie.py tetes B        appels.h -> B/banque1.s et banque2.s : passage, table des fonctions, relais
     relie.py adresses B     vars.h, B/fichiers.sym, B/fichiers2.s -> B/adresses.s
     relie.py verifie B      contrôle les banques et signe FICHIERS.BK2 : son premier mot = la somme du code de FICHIERS.IRX"""
import re
import sys
A = 'apps/fichiers/'
quoi, B = sys.argv[1], sys.argv[2] + '/'


def symboles(n):
    return {p[1]: int(p[0], 16) for p in (x.split() for x in open(B + n)) if len(p) == 2 and re.fullmatch('[0-9A-F]{4}', p[0])}


def mots(n):
    o = open(B + n, 'rb').read()
    return [o[i] << 8 | o[i + 1] for i in range(2, len(o), 2)]


def communes():
    v = re.sub(r'/\*.*?\*/', '', open(A + 'vars.h').read(), flags=re.S)
    return [n for d in re.findall(r'^G \w+ (.*?);', v, re.M) for n in re.findall(r'(\w+)(?:\[\w+\])?(?:,|$)', d)]


vers = re.findall(r'(\w+)\([^)]*\);', open(A + 'appels.h').read().split('/* vers la banque 2 */')[1])

if quoi == 'tetes':
    for b in (1, 2):
        s = '; fait par relie.py\n' + ('        B    izdep\n' if b == 1 else '        HALT\n') + '        .include "passage.s"\n'
        if b == 2:
            s += ''.join('        .word _%s\n' % n for n in vers) + 'fintete:\n'
        else:
            for i, n in enumerate(vers):
                s += '_%s:\n        ADDI R6,R6,-3\n        SW   R7,0(R6)\n        LI   R7,tab+%d\n        B    va\n' % (n, i)
            s += 'fintete:\n'
            s += ''.join('        .word _%s\n' % n for n in communes())     # sinon as enlève celles que la banque 1 ne cite pas
            s += 'izdep:\n        .include "irx0.s"\n'
        open(B + 'banque%d.s' % b, 'w').write(s)
elif quoi == 'adresses':
    sym = symboles('fichiers.sym')
    cites = set(re.findall(r'\b_\w+', open(B + 'fichiers2.s').read()))
    s = ''
    for n in communes():
        if '_' + n in cites:
            if '_' + n not in sym:
                sys.exit('vars.h : %s sert à la banque 2 et n\'est pas dans la banque 1' % n)
            s += '.equ _%s,0x%04X\n' % (n, sym['_' + n])
    open(B + 'adresses.s', 'w').write(s)
else:
    s1, s2 = symboles('fichiers.sym'), symboles('fichiers2.sym')
    m1, m2 = mots('FICHIERS.IRX'), mots('FICHIERS.BK2')
    n = s1['tab'] - 0xC000
    somme = sum(m1[:s1['__ldata'] - 0xC000]) & 0xFFFF
    for nom, bon in [('passages différents', s2['tab'] == s1['tab'] and m2[1:n] == m1[1:n]),
                     ('un relais a été allongé', s1['fintete'] - s1['tab'] == 5 * len(vers)),
                     ('la banque 2 a une variable à elle', s2['__end'] == s2['__data']),
                     ('banque 1 : plus de 8 192 mots de code (%d)' % len(m1), len(m1) <= 8192),
                     ('banque 2 : plus de 8 192 mots de code (%d)' % len(m2), len(m2) <= 8192)]:
        if not bon:
            sys.exit('fichiers : ' + nom)
    o = bytearray(open(B + 'FICHIERS.BK2', 'rb').read())
    o[2:4] = bytes([somme >> 8, somme & 255])
    open(B + 'FICHIERS.BK2', 'wb').write(o)
    print('FICHIERS.IRX : %d mots, %d de variables ; FICHIERS.BK2 : %d mots' % (len(m1), s1['__end'] - 0xA000, len(m2)))
