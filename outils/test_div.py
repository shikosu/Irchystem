#!/usr/bin/env python3
"""Divisions et restes par une constante (cc les remplace par des multiplications) : toutes les
valeurs de x sur 16 bits, avec et sans signe, pour une liste de diviseurs. Lancé dans build/emu."""
import subprocess
from commun_test import *

DIV = [2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 24, 25, 60, 100, 125, 255, 256, 320, 641, 1000,
       4096, 10000, 16383, 32767, -1, -2, -3, -7, -10, -16, -100, -32767]

def s16(v): v &= 0xFFFF; return v - 0x10000 if v & 0x8000 else v
def tdiv(a, b): q = abs(a) // abs(b); return q if (a < 0) == (b < 0) else -q

c = ['#include "libc.h"', 'unsigned h;', 'void mel(unsigned v) { h = h * 31 + v; }']
att = []
for k, d in enumerate(DIV):
    c += [f'void f{k}(void) {{', ' unsigned u = 0; int x;', ' h = 0;',
          ' do { x = u;' + (f' mel(u / {d}u); mel(u % {d}u);' if d > 0 else '') + f' mel(x / {d}); mel(x % {d}); u++; }} while (u);',
          f' printf("{d} %x\\n", h);', '}']
    h = 0
    for u in range(65536):
        x = s16(u)
        v = ([u // d, u % d] if d > 0 else []) + [tdiv(x, d), x - tdiv(x, d) * d]
        for w in v: h = (h * 31 + (w & 0xFFFF)) & 0xFFFF
    att.append(f'{d} {h:x}')
c += ['int main(void) {'] + [f' f{k}();' for k in range(len(DIV))] + [' return 0;', '}']
b = os.path.join(BUILD, 'divc')
open(b + '.c', 'w').write('\n'.join(c) + '\n')
lib = os.path.join(RACINE, 'lib')
subprocess.run([CC, '-I', lib, '-o', b + '.s', b + '.c'], check=True)
subprocess.run([AS, '-I', lib, b + '.s', b + '.imx'], check=True, capture_output=True)
r = subprocess.run([EMU, '-n', '4000000000', b + '.imx'], capture_output=True, text=True)
o = r.stdout.split('\n')[:-1]
faux = [(a, x) for a, x in zip(att, o) if a != x]
print(f'{len(DIV)} diviseurs, {len(o)} résultats, {len(faux)} faux {faux[:3]}')
sys.exit(bool(faux) or len(o) != len(DIV))
