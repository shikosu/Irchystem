#!/usr/bin/env python3
"""relie.py : assemble les trois banques de code du modeleur (rapports 16 et 19). Lancé par faire.sh :
     relie.py tetes B        appels.h -> B/banque1.s à banque3.s : passages, table des fonctions, relais
     relie.py adresses B n   vars.h, B/modele.sym, B/modele<n>.s -> B/adresses.s ; écrit aussi l'adresse des variables propres à la banque n
     relie.py verifie B      contrôle les banques et signe MODELE.BK2 et .BK3 : leur premier mot = la somme du code de MODELE.IRX"""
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


def communes():
    v = re.sub(r'/\*.*?\*/', '', open(A + 'vars.h').read(), flags=re.S)
    return [n for d in re.findall(r'^G \w+ (.*?);', v, re.M) for n in re.findall(r'(\w+)(?:\[\w+\])?(?:,|$)', d)]


t = open(A + 'appels.h').read().split('/* vers la banque ')
vers = {int(x[0]): re.findall(r'(\w+)\([^)]*\);', x) for x in t[1:]}

if quoi == 'tetes':
    place = int(re.search(r'erreur\[(\d+)\]', open(A + 'vars.h').read()).group(1))
    for n in glob.glob(A + '*.c'):       # refuse() ne vérifie pas la longueur
        for x in re.findall(r'(?:dit|refuse)\([^;]*;', open(n).read()):
            for m in re.findall(r'"([^"]*)"', x):
                if len(re.sub(r'\\x..', '.', m)) >= place:
                    sys.exit('%s : message trop long pour erreur : %s' % (n, m))
    lu = re.sub(r'/\*.*?\*/|"[^"\n]*"', '', ''.join(open(A + n + '.c').read() for n in ('modele', 'edition', 'objet', 'calcul', 'commun')), flags=re.S)
    seules = [n for n in communes() if not re.search(r'\b%s\b' % n, lu)]         # as les enlèverait de la banque 1
    for b in (1, 2, 3):
        s = '; fait par relie.py\n' + ('        B    izdep\n' if b == 1 else '        HALT\n') + '        .include "passage.s"\n'
        s += ''.join('        .word _%s\n' % n for n in vers[b])
        for a, saut in ((2, 'va'), (3, 'va3')) if b == 1 else ((1, 'rev' if b == 2 else 'rev3'),):
            for i, n in enumerate(vers[a]):
                if b > 1 and n in vers[b]:         # la sienne ; la table de la banque 1 donne alors son relais vers la banque 2
                    continue
                s += '_%s:\n        ADDI R6,R6,-3\n        SW   R7,0(R6)\n        LI   R7,tab+%d\n        B    %s\n' % (n, i, saut)
        s += 'fintete:\n'
        if b == 1:
            s += ''.join('        .word _%s\n' % n for n in seules) + 'izdep:\n        .include "irx0.s"\n'
        open(B + 'banque%d.s' % b, 'w').write(s)
elif quoi == 'adresses':
    b = sys.argv[3]
    sym = symboles('modele.sym')
    cites = set(re.findall(r'\b_\w+', open(B + 'modele%s.s' % b).read()))
    s = ''
    for n in communes():
        if '_' + n in cites:
            if '_' + n not in sym:
                sys.exit('vars.h : %s sert à la banque %s, mais as l\'a enlevée de la banque 1, qui ne la cite pas' % (n, b))
            s += '.equ _%s,0x%04X\n' % (n, sym['_' + n])
    open(B + 'adresses.s', 'w').write(s)
    print('0x%04X' % (0xE000 - int(re.search(r'ZONE%s = (\d+)' % b, open(A + 'vars.h').read()).group(1))))
else:
    syms = {1: symboles('modele.sym'), 2: symboles('modele2.sym'), 3: symboles('modele3.sym')}
    m = {1: mots('MODELE.IRX'), 2: mots('MODELE.BK2'), 3: mots('MODELE.BK3')}
    s1 = syms[1]
    n = s1['tab'] - 0xC000
    relais = {b: sum(b == 1 or n not in vers[b] for a in ((2, 3) if b == 1 else (1,)) for n in vers[a]) for b in (1, 2, 3)}
    somme = sum(m[1][:s1['__ldata'] - 0xC000]) & 0xFFFF
    dit = 'banque 1 : %d mots de code, %d de variables' % (len(m[1]), s1['__end'] - 0xA000)
    for b, s in syms.items():
        zone = 0 if b == 1 else int(re.search(r'ZONE%d = (\d+)' % b, open(A + 'vars.h').read()).group(1))
        if b == 3:                          # le bout de la zone est à la table des traits
            zone_libre = zone - int(re.search(r'TRAITS = (\d+)', open(A + 'vars.h').read()).group(1))
        else:
            zone_libre = zone
        propres = s['__end'] - s['__bss']
        for nom, bon in [
                ('passages différents', s['tab'] == s1['tab'] and m[b][1:n] == m[1][1:n]),
                ('un relais a été allongé', s['fintete'] - s['tab'] == len(vers[b]) + 5 * relais[b]),
                ('une variable a une valeur de départ (mettre const)', b == 1 or s['__bss'] == s['__data']),
                ('ZONE%d est trop petit : %d mots' % (b, propres), b == 1 or propres <= zone_libre),
                ('plus de 8 192 mots de code : %d' % len(m[b]), len(m[b]) <= 8192 - zone)]:
            if not bon:
                sys.exit('banque de code %d : %s' % (b, nom))
        if b == 1:
            continue
        o = bytearray(open(B + 'MODELE.BK%d' % b, 'rb').read())
        o[2:4] = bytes([somme >> 8, somme & 255])
        open(B + 'MODELE.BK%d' % b, 'wb').write(o)
        dit += ' ; banque %d : %d mots, %d de variables dans zone%d (%d)' % (b, len(m[b]), propres, b, zone_libre)
    print(dit)
