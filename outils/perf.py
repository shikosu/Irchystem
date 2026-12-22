#!/usr/bin/env python3
"""Compare, en cycles, le code de cc et des versions assembleur écrites à la main (tests/c/perf/).

  perf.py [programme…]

Deux cœurs. L'ancien (im1emu.py) : C compilé par cc -a, assembleur nom.s, emu -a. Le nouveau (rapport 03
§1, §1 bis et §3 : ISA v1.2 et caches) : C compilé par cc, assembleur nom_v12.s s'il existe (sinon nom.s),
emu. Seul noyau() est mesuré. EMU_COUTS=alu,saut,sautpris,sw,lw,div,div0,ligne,ecriture change les coûts
du nouveau cœur. La dernière colonne est le gain du nouveau cœur sur le C (cycles anciens / nouveaux)."""
import glob, math, os, re, subprocess, sys
from commun_test import *

P = os.path.join(RACINE, 'tests', 'c', 'perf')
T = os.path.join(BUILD, 'perf')

def mesure(nom, asm, ancien):
    b = os.path.join(T, nom + ('_asm' if asm else '') + ('_a' if ancien else ''))
    src = open(os.path.join(P, nom + '.c'), encoding='utf-8').read()
    if asm and not ancien and os.path.exists(os.path.join(P, nom + '_v12.s')):
        src = src.replace(f'{nom}.s\\"', f'{nom}_v12.s\\"')
    open(b + '.c', 'w', encoding='utf-8').write(('#define ASM 1\n' if asm else '') + src)
    inc = ['-I', os.path.join(RACINE, 'lib'), '-I', P]
    a = ['-a'] if ancien else []
    for c in ([CC, *a, *inc, '-o', b + '.s', b + '.c'], [AS, *inc, b + '.s', b + '.imx']):
        r = subprocess.run(c, capture_output=True, text=True)
        if r.returncode: sys.exit(f'{nom} : {r.stdout}{r.stderr}')
    k = ['-c', os.environ['EMU_COUTS']] if 'EMU_COUTS' in os.environ else []
    r = subprocess.run([EMU, '-v', *a, *k, '-g', b + '.gfx', b + '.imx'], capture_output=True, text=True)
    m = re.search(r'chrono (\d+) nouveau (\d+)', r.stderr)
    if r.returncode or not m: sys.exit(f'{nom} : {r.stdout}{r.stderr}')
    return r.stdout + open(b + '.gfx').read(), int(m[1 if ancien else 2])

if __name__ == '__main__':
    os.makedirs(T, exist_ok=True)
    noms = sys.argv[1:] or sorted(os.path.basename(f)[:-2] for f in glob.glob(os.path.join(P, '*.c')))
    print(f'{"":12}{"ancien cœur (-a)":>31}  {"nouveau cœur v1.2 et caches":>31}\n'
          f'{"programme":12}{"C":>10}{"assembleur":>12}{"rapport":>9}  {"C":>10}{"assembleur":>12}{"rapport":>9}{"gain C":>8}')
    ta, tn, tg, faux = [], [], [], 0
    for n in noms:
        r = [mesure(n, asm, anc) for anc in (1, 0) for asm in (0, 1)]
        if len({x[0] for x in r}) > 1: faux += 1; print(f'{n} : RÉSULTATS DIFFÉRENTS', *(repr(x[0][:40]) for x in r))
        (_, ac), (_, aa), (_, nc), (_, na) = r
        ta.append(ac / aa); tn.append(nc / na); tg.append(ac / nc)
        print(f'{n:12}{ac:10}{aa:12}{ac / aa:9.2f}  {nc:10}{na:12}{nc / na:9.2f}{ac / nc:8.2f}')
    print(f'{"moyenne":12}{"":22}{sum(ta) / len(ta):9.2f}  {"":22}{sum(tn) / len(tn):9.2f}{sum(tg) / len(tg):8.2f}')
    sys.exit(faux != 0)
