#!/usr/bin/env python3
"""Compare as.c à outils/im1asm.py d'IM-1, mot pour mot, sur tous les .asm d'exemples/.

Les macros d'asmpp.py (LDV, STV…) ne font pas partie du langage : elles sont développées avant.
Vérifie aussi les branchements allongés, le tri des fonctions, les sections et les messages."""
import glob, os, subprocess, sys
from commun_test import *
import asmpp
from im1asm import Asm, AsmError, expand_includes

T = os.path.join(BUILD, 'as')
os.makedirs(T, exist_ok=True)
nb = ko = 0

def assemble(txt, nom='t'):
    s = os.path.join(T, nom + '.s'); d = os.path.join(T, nom + '.imx')
    open(s, 'w', encoding='utf-8').write(txt)
    if os.path.exists(d): os.unlink(d)
    r = subprocess.run([AS, s, d], capture_output=True, text=True)
    if r.returncode: return None, r.stdout + r.stderr
    b = open(d, 'rb').read()
    return [b[i] << 8 | b[i + 1] for i in range(0, len(b), 2)], r.stdout

def verif(nom, ok, detail=''):
    global nb, ko
    nb += 1
    if not ok:
        ko += 1
        print('ECHEC', nom, detail)

sautes = []
for f in sorted(glob.glob(os.path.join(IM1, 'exemples', '*.asm'))):
    nom = os.path.basename(f)
    base = os.path.dirname(f)
    txt = asmpp.expand(expand_includes(open(f, encoding='utf-8').read(), base))
    try:
        mem = Asm(txt, base).assemble()
    except AsmError as e:
        sautes.append(f'{nom} (refusé par im1asm : {e})'); continue
    adr = sorted(mem)
    if adr[0] < 0x1000 or adr != list(range(adr[0], adr[-1] + 1)):
        sautes.append(f'{nom} (blocs séparés)'); continue
    mots, msg = assemble(txt, nom[:-4])
    ref = [adr[0]] + [mem[a] & 0xFFFF for a in adr]
    if mots != ref:
        i = next((i for i, (x, y) in enumerate(zip(mots or [], ref)) if x != y), None)
        verif(nom, False, f'{msg.strip()} mot {i} longueurs {len(mots or [])}/{len(ref)}')
    else:
        verif(nom, True)
print(f'{nb - ko}/{nb} programmes identiques à im1asm.py ; non comparés : {", ".join(sautes) or "aucun"}')

# --- branchements longs : on exécute et on regarde où l'on arrive
def lance(txt):
    mots, msg = assemble(txt)
    if mots is None: return msg
    c = im1emu.IM1()
    c.load_words(mots[0], mots[1:])
    c.pc = mots[0]; c.r[7] = 0x0FFF; c.r[6] = 0x7C00
    for _ in range(100000):
        if c.pc == 0x0FFF: return c.r[1]
        c.step()
    return 'boucle'

for n in (200, 254, 255, 256, 257, 300, 2040, 2044, 2045, 2046, 2047, 2048, 2049, 2050, 3000, 9000):
    for br, a, b in (('B', 0, 0), ('J', 0, 0), ('BEQ', 5, 5), ('BNE', 5, 6), ('BLT', 5, 6), ('BGE', 5, 5), ('BLTU', 5, 6),
                     ('BGEU', 6, 5), ('BGT', 6, 5), ('BEQ', 5, 6), ('BNE', 5, 5), ('BLT', 6, 5), ('BGE', 5, 6),
                     ('BLTU', 6, 5), ('BGEU', 5, 6), ('BGT', 5, 5), ('BGT', 4, 5)):
        for av in (0, 1):
            pris = {'B': 1, 'J': 1, 'BEQ': a == b, 'BNE': a != b, 'BLT': a < b, 'BGE': a >= b, 'BLTU': a < b,
                    'BGEU': a >= b, 'BGT': a > b}[br]
            t = f'.org 0x1000\nMOV R5, R7\nLLI R2, {a}\nLLI R3, {b}\n'
            fin = 'JR R5\n'
            if av: t += f'CMP R2, R3\n{br} cible\nLLI R1, 1\n{fin}.space {n}\ncible: LLI R1, 2\n{fin}'
            else: t += f'B dep\ncible: LLI R1, 2\n{fin}.space {n}\ndep: CMP R2, R3\n{br} cible\nLLI R1, 1\n{fin}'
            r = lance(t)
            verif(f'{br} {a},{b} à {n} mots {"avant" if av else "arrière"}', r == (2 if pris else 1), r)
    for av in (0, 1):
        f = f'f: LLI R1, 7\nRET\n'
        t = '.org 0x1000\nMOV R5, R7\n' + ('' if av else f'B dep\n{f}.space {n}\ndep: ') + 'CALL f\nINC R1\nJR R5\n' + (f'.space {n}\n{f}' if av else '')
        verif(f'CALL à {n}', lance(t) == 8, lance(t))

# --- sections, tri, symboles, valeurs
m, _ = assemble('.org 0x1000\n.code\nCALL _a\nRET\n.func _z\n.word 9,9\nCALL _y\n.const\n.word 8\n.code\n.func _y\n.word 7\n'
                '.func _a\nLI R1, L3\nLI R2, _v\n.const\nL3: .string "a\\x41\\n;"\n.data\n_d: .word 5, _v\n.bss\n_v: .space 3\n.code\nRET\n')
verif('sections et tri', m == [0x1000, 0x7001, 0x81C0, 0x4207, 0x5210, 0x440E, 0x5410, 0x81C0, 97, 0x41, 13, 59, 0, 5, 0x100E], m and [hex(x) for x in m])
m, _ = assemble('.org 0xC000\n.dorg 0xA000\n.code\nLI R1, __ldata\nLI R1, __data\nLI R1, __bss\nLI R1, __end\n.data\nx: .word x\n.bss\n.space 2')
verif('données ailleurs', m == [0xC000, 0x4208, 0x52C0, 0x4200, 0x52A0, 0x4201, 0x52A0, 0x4203, 0x52A0, 0xA000], m and [hex(x) for x in m])
m, _ = assemble('.word \'a\', 1+2-5, -3, 0b101, 65535, x-1\nx: lw r1, -32(R2)\n sw R3,(r4)\n addi R1,R2,31 ; fin')
verif('valeurs', m == [0x1000, 97, 0xFFFE, 0xFFFD, 5, 65535, 0x1005, 0x22A0, 0x3700, 0x129F], m and [hex(x) for x in m])
for t, l, msg in (('\nADDI R1, R2, 32', 2, 'valeur hors limites'), ('LLI R1, 256', 1, 'valeur hors limites'), ('LW R1, 0(R8)', 1, 'registre'),
                  ('\n\nFOO R1', 3, 'instruction inconnue'), ('B nulle', 1, 'etiquette inconnue'), ('a: a: NOP', 1, 'double'),
                  ('MOV R1 R2', 1, "','"), ('.string "abc', 1, 'chaine'), ('.org 0x1000\nNOP\n.org 0x0FFF', 3, 'arriere'),
                  ('NOP NOP', 1, 'fin de ligne'), ('.space 27648\nNOP', 2, 'trop grand'), ('.include "rien.s"', 1, 'introuvable')):
    m, out = assemble(t)
    verif(f'erreur « {t[:20]!r} »', m is None and f'.s:{l}: ' in out and msg in out, out)
# --- ISA v1.2 : mêmes codages qu'im1asm.py (celui d'IM-1-irchystem, recopié dans build/im1/outils/)
v12 = ''.join(f' {m} R{a},R{b},{"R%d" % c if m[-1] == "X" else c}\n' for m in ('LWX', 'SWX', 'SLLI', 'SRLI', 'SRAI')
              for a, b, c in ((0, 0, 0), (1, 2, 3), (7, 6, 5), (3, 7, 15 % 8 if m[-1] == "X" else 15), (5, 1, 4)))
m, out = assemble('.org 0x1000\n' + v12)
ref = Asm('.org 0x1000\n' + v12).assemble()
verif('ISA v1.2', m == [0x1000] + [ref[a] for a in sorted(ref)], f'{out} {m}')
for t, l, msg in (('SLLI R1,R2,16', 1, 'valeur hors limites'), ('SRAI R1,R2,-1', 1, 'valeur hors limites'), ('\nLWX R1,R2,4', 2, 'registre')):
    m, out = assemble(t)
    verif(f'erreur « {t[:20]!r} »', m is None and f'.s:{l}: ' in out and msg in out, out)
print(f'{nb - ko}/{nb} vérifications de as')
sys.exit(ko != 0)
