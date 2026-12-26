#!/usr/bin/env python3
"""relie.py : assemble les deux banques de code du modeleur (rapport 16). Lancé par faire.sh, trois fois :
     relie.py tetes B       appels.h -> B/banque1.s et B/banque2.s : passages, table des fonctions, relais
     relie.py adresses B    vars.h, B/modele.sym, B/modele2.s -> B/adresses.s ; écrit aussi l'adresse des variables propres à la banque 2
     relie.py verifie B     contrôle les deux banques et signe MODELE.BK2 : son premier mot = la somme du code de MODELE.IRX"""
import glob
import re
import sys
A = 'apps/modele/'
quoi, B = sys.argv[1], sys.argv[2] + '/'


def symboles(n):
    return {p[1]: int(p[0], 16) for p in (x.split() for x in open(B + n)) if len(p) == 2 and re.fullmatch('[0-9A-F]{4}', p[0])}


def mots(n):
    o = open(B + n, 'rb').read()
    return [o[i] << 8 | o[i + 1] for i in range(2, len(o), 2)]


t = open(A + 'appels.h').read().split('/* vers la banque ')
vers = {int(x[0]): re.findall(r'(\w+)\([^)]*\);', x) for x in t[1:]}

if quoi == 'tetes':
    place = int(re.search(r'erreur\[(\d+)\]', open(A + 'vars.h').read()).group(1))
    for n in glob.glob(A + '*.c'):       # refuse() ne vérifie pas la longueur
        for x in re.findall(r'(?:dit|refuse)\([^;]*;', open(n).read()):
            for m in re.findall(r'"([^"]*)"', x):
                if len(re.sub(r'\\x..', '.', m)) >= place:
                    sys.exit('%s : message trop long pour erreur : %s' % (n, m))
    for b in (1, 2):
        s = '; fait par relie.py\n' + ('        B    izdep\n' if b == 1 else '        HALT\n') + '        .include "passage.s"\n'
        s += ''.join('        .word _%s\n' % n for n in vers[b])
        for i, n in enumerate(vers[3 - b]):
            s += '_%s:\n        ADDI R6,R6,-3\n        SW   R7,0(R6)\n        LI   R7,tab+%d\n        B    %s\n' % (n, i, 'va' if b == 1 else 'rev')
        s += 'fintete:\n'
        if b == 1:
            s += '        .word _zone2\nizdep:\n        .include "irx0.s"\n'
        open(B + 'banque%d.s' % b, 'w').write(s)
elif quoi == 'adresses':
    sym = symboles('modele.sym')
    v = re.sub(r'/\*.*?\*/', '', open(A + 'vars.h').read(), flags=re.S)
    noms = [n for d in re.findall(r'^G \w+ (.*?);', v, re.M) for n in re.findall(r'(\w+)(?:\[\w+\])?(?:,|$)', d)]
    cites = set(re.findall(r'\b_\w+', open(B + 'modele2.s').read()))
    s = ''
    for n in noms:
        if '_' + n in cites:
            if '_' + n not in sym:
                sys.exit('vars.h : %s sert à la banque 2, mais as l\'a enlevée de la banque 1, qui ne la cite pas' % n)
            s += '.equ _%s,0x%04X\n' % (n, sym['_' + n])
    open(B + 'adresses.s', 'w').write(s)
    print('0x%04X' % sym['_zone2'])
else:
    s1, s2, m1, m2 = symboles('modele.sym'), symboles('modele2.sym'), mots('MODELE.IRX'), mots('MODELE.BK2')
    zone = int(re.search(r'ZONE2 = (\d+)', open(A + 'vars.h').read()).group(1))
    n = s1['tab'] - 0xC000
    for nom, bon in [
            ('passages différents', s1['tab'] == s2['tab'] and m1[1:n] == m2[1:n]),
            ('un relais a été allongé', all(s['fintete'] - s['tab'] == len(vers[b]) + 5 * len(vers[3 - b]) for b, s in ((1, s1), (2, s2)))),
            ('la banque 2 a une variable avec une valeur de départ (mettre const)', s2['__bss'] == s2['__data']),
            ('ZONE2 est trop petit : %d mots' % (s2['__end'] - s2['__bss']), s2['__end'] - s2['__bss'] <= zone),
            ('plus de 8 192 mots de code', max(len(m1), len(m2)) <= 8192)]:
        if not bon:
            sys.exit('banques de code : ' + nom)
    somme = sum(m1[:s1['__ldata'] - 0xC000]) & 0xFFFF
    o = bytearray(open(B + 'MODELE.BK2', 'rb').read())
    o[2:4] = bytes([somme >> 8, somme & 255])
    open(B + 'MODELE.BK2', 'wb').write(o)
    print('banque 1 : %d mots de code, %d de variables ; banque 2 : %d mots, %d de variables dans zone2 (%d)' % (
        len(m1), s1['__end'] - 0xA000, len(m2), s2['__end'] - s2['__bss'], zone))
