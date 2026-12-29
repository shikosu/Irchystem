#!/usr/bin/env python3
"""relie.py : assemble les deux banques de code du débogueur (rapport 16 ; comme apps/term/relie.py). Lancé par faire.sh :
     relie.py tete1 B      B/debug.s et B/debug2.s (sortis de cc) -> B/debug1.tete.s : passage, table, relais, variables gardées
     relie.py tete2 B      B/debug.sym -> B/debug2.tete.s : passage, table, relais, adresses des variables de la banque 1
     relie.py verifie B    contrôle les deux banques et signe DEBUG.BK2 : son premier mot = la somme du code de DEBUG.IRX"""
import re
import sys
A = 'apps/debug/'
quoi, B = sys.argv[1], sys.argv[2] + '/'


def lit(n):
    return open(n, encoding='latin-1').read()


def symboles(n):
    return {p[1]: int(p[0], 16) for p in (x.split() for x in open(B + n)) if len(p) == 2 and re.fullmatch('[0-9A-F]{4}', p[0])}


def mots(n):
    o = open(B + n, 'rb').read()
    return [o[i] << 8 | o[i + 1] for i in range(2, len(o), 2)]


def donnees(n):                     # les étiquettes des sections .data et .bss d'une sortie de cc
    d, dedans = set(), False
    for x in lit(B + n).splitlines():
        if x in ('.data', '.bss'):
            dedans = True
        elif x in ('.code', '.const'):
            dedans = False
        elif dedans:
            m = re.match(r'(?:\.func )?(_\w+)(?::|$)', x)
            if m:
                d.add(m.group(1))
    return d


def partagees():                    # les variables de la banque 1 que la banque 2 cite
    return sorted(donnees('debug.s') & set(re.findall(r'\b_\w+', re.sub(r'(?m)^;.*|^\.chars .*', '', lit(B + 'debug2.s')))))


t = lit(A + 'appels.h').split('/* vers la banque ')
vers = {int(x[0]): re.findall(r'(\w+)\([^()]*\);', x) for x in t[1:]}


def relais(noms, saut):
    return ''.join('_%s:\n        ADDI R6,R6,-3\n        SW   R7,0(R6)\n        LI   R7,tab+%d\n        B    %s\n' % (n, i, saut) for i, n in enumerate(noms))


if quoi == 'tete1':
    s = '; fait par relie.py\n        B    izdep\n        .include "pont.s"\n        .include "passage.s"\n.equ n_retour,0\n'
    s += ''.join('        .word _%s\n' % n for n in vers[1]) + relais(vers[2], 'va') + 'fintete:\n'
    s += ''.join('        .word %s\n' % n for n in partagees())      # as enlèverait celles que la banque 1 ne cite pas
    open(B + 'debug1.tete.s', 'w').write(s + 'izdep:\n        .include "irx0.s"\n')
elif quoi == 'tete2':
    sym = symboles('debug.sym')
    s = '; fait par relie.py\n        HALT\n        .include "pont.s"\n        .include "passage.s"\n'
    s += ''.join('        .word _%s\n' % n for n in vers[2]) + relais(vers[1], 'rev') + 'fintete:\n'
    s += ''.join('.equ %s,0x%04X\n' % (n, sym[n]) for n in partagees())
    # l'interpréteur ; son état « et », 32 mots après son début, est aligné sur une ligne du cache (8 mots)
    s += '        .org 0x%04X\n        .include "interp.s"\n        .include "noyau.s"\n' % (sym['tab'] + 5 * len(vers[1]) + len(vers[2]) + 7 & ~7)
    open(B + 'debug2.tete.s', 'w').write(s)
else:
    s1, s2 = symboles('debug.sym'), symboles('debug2.sym')
    m1, m2 = mots('DEBUG.IRX'), mots('DEBUG.BK2')
    n = s1['tab'] - 0xC000            # (le pont saute à n_retour, qui n'existe qu'en banque 2)
    jdeb = 0x1E00                   # au-dessus : la pile des appels de l'interpréteur (interp.s)
    for nom, bon in [
            ('passages différents', s2['tab'] == s1['tab'] and m2[19:n] == m1[19:n]),
            ('un relais a été allongé (banque 1)', s1['fintete'] - s1['tab'] == len(vers[1]) + 5 * len(vers[2])),
            ('un relais a été allongé (banque 2)', s2['fintete'] - s2['tab'] == len(vers[2]) + 5 * len(vers[1])),
            ('la banque 2 a une variable à elle (la déclarer dans vars.h)', s2['__end'] == s2['__data'] == s2['__bss']),
            ('plus de 8 192 mots de code en banque 1', len(m1) <= 8192),
            ('la banque 2 recouvrirait la pile des appels (%d mots, %d au plus)' % (len(m2), jdeb), len(m2) <= jdeb),
            ("l'état de l'interpréteur n'est pas aligné", s2['et'] % 8 == 0),
            ('le pont dépasse le départ irx0.s', s2['pontfin'] <= 0xC018)]:
        if not bon:
            sys.exit('DEBUG : ' + nom)
    somme = sum(m1[:s1['__ldata'] - 0xC000]) & 0xFFFF
    o = bytearray(open(B + 'DEBUG.BK2', 'rb').read())
    o[2:4] = bytes([somme >> 8, somme & 255])
    open(B + 'DEBUG.BK2', 'wb').write(o)
    print('DEBUG.IRX : %d mots, %d de variables ; DEBUG.BK2 : %d mots (%d et %d libres)'
          % (len(m1), s1['__end'] - s1['__bss'], len(m2), 8192 - len(m1), jdeb - len(m2)))
