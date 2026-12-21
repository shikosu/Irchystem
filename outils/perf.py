#!/usr/bin/env python3
"""Compare, en cycles, le code de cc et des versions assembleur écrites à la main (tests/c/perf/).

  perf.py [programme…]

Deux comptes : le nouveau cœur (rapport 03 §1), pour lequel cc optimise, et l'ancien (im1emu.py).
Seul noyau() est mesuré. EMU_COUTS=alu,saut,sautpris,sw,lw,div,div0,sdramr,sdramw change les coûts."""
import glob, math, os, re, subprocess, sys
from commun_test import *

P = os.path.join(RACINE, 'tests', 'c', 'perf')
T = os.path.join(BUILD, 'perf')

def mesure(nom, asm):
    b = os.path.join(T, nom + ('_asm' if asm else ''))
    src = open(os.path.join(P, nom + '.c'), encoding='utf-8').read()
    open(b + '.c', 'w', encoding='utf-8').write(('#define ASM 1\n' if asm else '') + src)
    inc = ['-I', os.path.join(RACINE, 'lib'), '-I', P]
    for c in ([CC, *inc, b + '.c', b + '.s'], [AS, *inc, b + '.s', b + '.imx']):
        r = subprocess.run(c, capture_output=True, text=True)
        if r.returncode: sys.exit(f'{nom} : {r.stdout}{r.stderr}')
    k = ['-c', os.environ['EMU_COUTS']] if 'EMU_COUTS' in os.environ else []
    r = subprocess.run([EMU, '-v', *k, '-g', b + '.gfx', b + '.imx'], capture_output=True, text=True)
    m = re.search(r'chrono (\d+) nouveau (\d+)', r.stderr)
    if r.returncode or not m: sys.exit(f'{nom} : {r.stdout}{r.stderr}')
    return r.stdout + open(b + '.gfx').read(), int(m[1]), int(m[2])

if __name__ == '__main__':
    os.makedirs(T, exist_ok=True)
    noms = sys.argv[1:] or sorted(os.path.basename(f)[:-2] for f in glob.glob(os.path.join(P, '*.c')))
    print(f'{"":12}{"nouveau cœur":>24}{"":8}{"ancien cœur":>24}\n{"programme":12}{"C":>10}{"assembleur":>12}{"rapport":>9} {"C":>11}{"assembleur":>12}{"rapport":>9}')
    tn, ta, faux = [], [], 0
    for n in noms:
        sc, ac, nc = mesure(n, 0)
        sa, aa, na = mesure(n, 1)
        if sc != sa: faux += 1; print(f'{n} : RÉSULTATS DIFFÉRENTS {sc[:40]!r} {sa[:40]!r}')
        tn.append(nc / na); ta.append(ac / aa)
        print(f'{n:12}{nc:10}{na:12}{nc / na:9.2f} {ac:11}{aa:12}{ac / aa:9.2f}')
    print(f'{"moyenne":12}{"":22}{sum(tn) / len(tn):9.2f} {"":23}{sum(ta) / len(ta):9.2f}')
    sys.exit(faux != 0)
