#!/usr/bin/env python3
"""reduit.py programme.c [passes] : enlève des lignes tant que cc donne deux résultats différents avec
et sans ces passes (option -x de cc, 63 par défaut). Le petit programme va dans build/reduit.c."""
import re, subprocess, sys
from commun_test import *
x = sys.argv[2] if len(sys.argv) > 2 else '63'
GARDE = r'^ return|^ *\w+(\+\+|--);|break;'       # sans ces lignes le résultat ne serait plus défini
R = os.path.join(BUILD, 'reduit')

def sortie(o):
    for c in ([CC, '-x', o, '-I', os.path.join(RACINE, 'lib'), '-o', R + '.s', R + '.c'], [AS, '-I', os.path.join(RACINE, 'lib'), R + '.s', R + '.imx']):
        if subprocess.run(c, capture_output=True).returncode: return None
    r = subprocess.run([EMU, '-n', '3000000', R + '.imx'], capture_output=True, text=True, errors='replace')
    return None if r.returncode and 'instructions' in r.stderr else r.stdout

def differe(l):
    open(R + '.c', 'w').write('\n'.join(l) + '\n')
    a = sortie('0')
    return a is not None and a != sortie(x) is not None

l = open(sys.argv[1]).read().rstrip('\n').split('\n')
assert differe(l), 'mêmes résultats'
n = len(l) // 2
while n:
    i, fait = 0, 0
    while i < len(l):
        m = l[:i] + [y for y in l[i:i + n] if re.search(GARDE, y)] + l[i + n:]
        if len(m) < len(l) and differe(m): l = m; fait = 1
        else: i += n
    if not fait or n > 1: n //= 2
differe(l)
print('\n'.join(l))
