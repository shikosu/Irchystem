#!/usr/bin/env python3
"""ISA v1.2 dans build/emu : LWX, SWX, SLLI, SRLI, SRAI comparés à un petit modèle Python, sur des
valeurs tirées au hasard ; avec -a (ancien cœur), 0xD et 0xE doivent arrêter le programme."""
import random, subprocess
from commun_test import *

r = random.Random(12)
T = os.path.join(BUILD, 'isa12')
lignes, att = ['.include "crt0.s"', '.equ __start,_main', '.func', '_main:', ' ADDI R6,R6,-1', ' SW R7,0(R6)'], []
def sortie(reg):                   # affiche le registre en hexadécimal par _ecrit (4 chiffres et un espace)
    lignes.extend([f' MOV R1,{reg}', ' CALL _ecrit'])
mem = {}
for k in range(300):
    a, b, x = r.choice([0x6000, 0xB000]) + r.randrange(0x100), r.randrange(-40, 40) & 0xFFFF, r.randrange(65536)  # RAM et SDRAM
    op = r.choice(['LWX', 'SWX', 'SLLI', 'SRLI', 'SRAI'])
    lignes += [f' LI R2,{a}', f' LI R3,{b}', f' LI R4,{x}']
    if op == 'SWX':
        lignes += [' SWX R4,R2,R3', ' ADD R5,R2,R3', ' LW R5,0(R5)']
        mem[(a + b) & 0xFFFF] = x; v = x
    elif op == 'LWX':
        ad = (a + b) & 0xFFFF
        lignes += [' ADD R5,R2,R3', ' SW R4,0(R5)', ' LLI R5,0', ' LWX R5,R2,R3']
        mem[ad] = x; v = x
    else:
        n = r.randrange(16)
        lignes += [f' {op} R5,R4,{n}']
        v = (x << n) & 0xFFFF if op == 'SLLI' else x >> n if op == 'SRLI' else ((x - (x >> 15 << 16)) >> n) & 0xFFFF
        z = 'Z' if v == 0 else 'N' if v >> 15 else 'P'
        lignes += [' LLI R1,90', ' BEQ f%d' % k, ' LLI R1,78', ' BLT f%d' % k, ' LLI R1,80', f'f{k}: CALL _putchar']
        att.append(z)
    sortie('R5'); att.append(f'{v:04X} ')
lignes += [' LW R7,0(R6)', ' ADDI R6,R6,1', ' LLI R1,0', ' RET',
           '_ecrit: ADDI R6,R6,-3', ' SW R7,0(R6)', ' SW R4,1(R6)', ' SW R5,2(R6)', ' MOV R4,R1', ' LLI R5,12',
           'e1: SRL R1,R4,R5', ' LLI R2,15', ' AND R1,R1,R2', ' ADDI R0,R1,-10', ' BLT e2', ' ADDI R1,R1,7', 'e2: LLI R2,48', ' ADD R1,R1,R2', ' CALL _putchar',
           ' ADDI R5,R5,-4', ' BGE e1', ' LLI R1,32', ' CALL _putchar', ' LW R7,0(R6)', ' LW R4,1(R6)', ' LW R5,2(R6)', ' ADDI R6,R6,3', ' RET',
           '.func', '.include "libc.s"']
open(T + '.s', 'w').write('\n'.join(lignes) + '\n')
lib = os.path.join(RACINE, 'lib')
subprocess.run([AS, '-I', lib, T + '.s', T + '.imx'], check=True, capture_output=True)
o = subprocess.run([EMU, T + '.imx'], capture_output=True, text=True)
ok = o.stdout == ''.join(att)
a = subprocess.run([EMU, '-a', T + '.imx'], capture_output=True, text=True)
ok2 = 'HALT' in a.stderr
print(f'ISA v1.2 dans build/emu : {len(att) - att.count("Z") - att.count("N") - att.count("P")} essais, {"justes" if ok else "FAUX"} ; avec -a : {"HALT" if ok2 else "PAS DE HALT"}')
if not ok: print(o.stdout[:200], o.stderr[:200], ''.join(att)[:200])
sys.exit(not (ok and ok2))
