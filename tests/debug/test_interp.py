#!/usr/bin/env python3
"""L'interpréteur du débogueur (apps/debug/interp.s) contre build/emu, le modèle de référence (rapport 38 §6).

  test_interp.py [n [graine]]     tests/c et n programmes d'alea.py (défaut 300)
  test_interp.py vitesse          instructions par seconde

Chaque programme est un .IRX (code en 0xC000), lancé tel quel dans build/emu, puis sous l'interpréteur (tests/debug/hote.c) :
    (une division par zéro arrête l'interpréteur : hote.c la fait comme le processeur, puis continue)
  - d'une traite : même sortie, mêmes registres, même mémoire (8 192 mots de données et de pile) ;
  - pas à pas, 3 000 instructions : même suite d'instructions, mêmes registres avant chacune ;
  - avec un point d'arrêt toutes les sept instructions : même résultat.
Les drapeaux se voient dans les branchements qui les suivent. Un programme sur deux est compilé par ccg."""
import glob, os, re, subprocess, sys
RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RACINE, 'outils'))
from commun_test import *
import alea
T = os.path.join(BUILD, 'interp'); LIB = os.path.join(RACINE, 'lib'); D = os.path.join(RACINE, 'apps', 'debug'); C = os.path.join(RACINE, 'tests', 'c')
nb = ko = 0

def verif(nom, ok, detail=''):
    global nb, ko
    nb += 1; ko += not ok
    if not ok: print('ECHEC', nom, detail)
    return ok

def lance(*a, **k): return subprocess.run([str(x) for x in a], capture_output=True, cwd=T, **k)
def symboles(t): return {p[1]: int(p[0], 16) for p in (x.split() for x in t.split('\n')) if len(p) == 2 and re.fullmatch('[0-9A-F]{4}', p[0])}
def mots(f):
    o = open(f, 'rb').read()
    return [o[i] << 8 | o[i + 1] for i in range(2, len(o) - 1, 2)]

def interpreteur():
    """L'image de la banque de l'interpréteur, comme DEBUG.BK2 mais seule."""
    open(f'{T}/i.s', 'w').write('.org 0xC000\nHALT\n.include "pont.s"\n.org 0xC018\n.include "interp.s"\n.include "noyau.s"\n')
    r = lance(AS, '-s', '-I', D, 'i.s', 'i.bin')
    s = symboles(r.stdout.decode())
    if 'et' not in s: sys.exit(r.stdout.decode()[:500])
    assert s['et'] % 8 == 0, hex(s['et'])
    return mots(f'{T}/i.bin'), s

def compile(src, b, g):
    cc, as_ = (os.path.join(BUILD, x) for x in (('ccg.mac', 'asg.mac') if g else ('cc.mac', 'as.mac')))
    r = lance(cc, '-t', '0xC000', '-d', '0xA000', '-s', 'irx0.s', '-I', LIB, '-I', C, '-o', b + '.s', src)
    if r.returncode: return None
    r = lance(as_, '-s', '-I', LIB, b + '.s', b + '.IRX')
    if r.returncode: return None
    s = symboles(r.stdout.decode('latin-1'))
    # la fin du code : la première étiquette des constantes (as ne la donne pas) ; asg l'écrit
    s['fin'] = int(open(f'{T}/{b}.SYM').read(4), 16) if g else s['__ldata']
    return s

def hote(mode, irx, s, trace):
    i, si = INTERP
    h = dict(A_ET=si['et'], A_INTERP=si['_interp'], A_PA0=0xDE00, A_PONTFIN=si['pontfin'], A_PICI=si['p_ici'], MODE=mode, TRACE=trace,
             FINCODE=s['fin'], LDATA=s['__ldata'], BSS=s['__bss'], END=s['__end'], MAIN=s['__start'],
             **{f'REG{k + 1}': v for k, v in enumerate(s['regs'])})
    c = open(os.path.join(RACINE, 'tests', 'debug', 'hote.c'), encoding='utf-8').read()
    for k, v in h.items(): c = re.sub(r'\b%s\b' % k, str(v), c)
    c = c.replace('#include "hote.h"', '')
    open(f'{T}/h.c', 'w', encoding='utf-8').write(c)
    r = lance(CC, '-t', '0x1200', '-s', 'crt0.s', '-I', LIB, '-o', 'h.s', 'h.c')
    r = lance(AS, '-I', LIB, 'h.s', 'h.imx')
    if b'mots' not in r.stdout: sys.exit(r.stdout.decode())
    m = [0xA5A5] * 0xD000
    m[0:3] = [0x4600, 0x5612, 0x80C0]                                 # LI R3,0x1200 ; JR R3
    for k in range(67): m[0x40 + k] = 0x1100 + k
    x = mots(f'{T}/h.imx'); m[0x200:0x200 + len(x)] = x
    m[0x9000:0x9000 + len(irx)] = irx
    m[0xB000:0xB000 + len(i)] = i
    f = f'{T}/hote.imx'
    open(f, 'wb').write(b''.join(bytes([w >> 8, w & 255]) for w in [0x1000] + m))
    if os.path.exists(f'{T}/hote.mem'): os.unlink(f'{T}/hote.mem')
    return lance(EMU, '-v', '-n', '3000000000', '-m', 'hote.mem', 'hote.imx')

def ligne_args(src):
    f = src[:-2] + '.args'
    return open(f).read().split() if os.path.exists(f) else []

def reference(b, s, trace):
    """La suite des instructions à partir de main, dans build/emu : adresse, R1 à R7."""
    p = subprocess.Popen([EMU, '-t', '-n', '100000000', b + '.IRX'], cwd=T, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    ref = []
    for l in p.stderr:
        x = l.split()
        if len(x) != 9: break
        if ref or int(x[0], 16) == s['__start']: ref.append([x[0]] + x[2:])
        if len(ref) == trace: break
    p.kill(); p.wait(); p.stderr.close()
    s['regs'] = [int(x, 16) for x in ref[0][1:]]
    return ref

def vitesse():
    """Cycles par instruction de l'interpréteur (nouveau cœur, caches compris), sur tests/c/perf."""
    ti = tc = 0
    for f in sorted(glob.glob(C + '/perf/*.c')) + [C + '/reines.c', C + '/trirapide.c']:
        n = os.path.basename(f)[:-2]
        h = open(C + '/perf/perf.h', encoding='utf-8').read().replace('#define CHRONO (*(int *)0xF0F8)', 'int chrono;\n#define CHRONO chrono')
        t = open(f, encoding='utf-8').read().replace('#include "perf.h"', h)
        f = f'{T}/v.c'             # le chronomètre d'emu n'est pas un registre permis
        open(f, 'w', encoding='utf-8').write(t)
        s = compile(f, 'v', 0)
        if not s: continue
        reference('v', s, 1)
        o = lance(EMU, '-n', '300000000', 'v.IRX').stderr
        m = re.search(rb'(\d+) instructions', o)
        h = hote(3, mots(f'{T}/v.IRX'), s, 0).stderr
        c = re.search(rb'chrono \d+ nouveau (\d+)', h)
        if b'hors de la m' not in o or not c: print(n, 'pas mesuré'); continue
        i, c = int(m.group(1)), int(c.group(1))
        ti += i; tc += c
        print(f'{n:12} {i:9} instructions, {c / i:5.1f} cycles chacune, {25200000 * i / c:8.0f} par seconde')
    print(f'ensemble     {ti:9} instructions, {tc / ti:5.1f} cycles chacune, {25200000 * ti / tc:8.0f} par seconde')

def essai(nom, src, g, trace=3000):
    b = 'p'
    s = compile(src, b, g)
    if not s: return None
    irx = mots(f'{T}/{b}.IRX')
    if os.path.exists(f'{T}/ref.mem'): os.unlink(f'{T}/ref.mem')
    r = lance(EMU, '-n', '30000000', '-m', 'ref.mem', b + '.IRX')
    if b'hors de la m' not in r.stderr: return None                   # trop long
    regs = re.findall(rb'R\d=([0-9A-F]{4})', r.stderr)
    mem = open(f'{T}/ref.mem', 'rb').read()
    ref = reference(b, s, trace)
    for mode in (0, 2):
        h = hote(mode, irx, s, 0)
        o, _, fin = h.stdout.rpartition(b'\n@\n')
        f = fin.split()
        if not verif(f'{nom} (mode {mode}) sortie', o == r.stdout, (o[-200:], r.stdout[-200:], fin, h.stderr[-300:])): continue
        verif(f'{nom} (mode {mode}) fin', f[0] == b'0003' and f[2] == b'0011' and f[3] == b'0000', fin)
        verif(f'{nom} (mode {mode}) registres', [f[5], *f[7:12]] == [regs[0], *regs[2:7]], (f[5:], regs))      # R2 : l'adresse de quitter()
        verif(f'{nom} (mode {mode}) mémoire', open(f'{T}/hote.mem', 'rb').read() == mem)
    h = hote(1, irx, s, trace)
    vu = [l[l.index(b'=') + 1:].split() for l in h.stdout.split(b'\n') if re.search(rb'=[0-9A-F]{4}( [0-9A-F]{4}){7}$', l)]
    k = next((k for k, (a, z) in enumerate(zip(vu, ref)) if a != z), min(len(vu), len(ref)))
    verif(f'{nom} pas à pas', k >= len(ref) - 1, f'{k} instructions sur {len(ref)} : {vu[k - 1:k + 2]} {ref[k - 1:k + 2]}')
    return len(ref)

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 300
    g0 = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    os.makedirs(T, exist_ok=True)
    INTERP = interpreteur()
    print('interpréteur :', len(INTERP[0]), 'mots')
    if sys.argv[1:] == ['vitesse']: vitesse(); sys.exit()
    faits = pas = 0
    # fichiers, nu et volatils touchent la mémoire du moniteur ou l'écran texte ; ligne lit le nom du programme, qui n'est pas le même
    for f in [f for f in sorted(glob.glob(C + '/*.c')) if os.path.basename(f)[:-2] not in ('fichiers', 'ligne', 'nu', 'volatils')] if g0 == 1 else []:
        for g in (0, 1):
            r = essai(os.path.basename(f) + ' ccg' * g, f, g)
            if r: faits += 1; pas += r
    print(faits, 'programmes de tests/c,', pas, 'instructions suivies une par une')
    faits = 0
    for g in range(g0, g0 + n):
        c, p = alea.Prog(g).programme()
        open(f'{T}/a.c', 'w').write(c)
        r = essai(f'graine {g}', 'a.c', g & 1)
        if r: faits += 1; pas += r
    print(faits, 'programmes au hasard ;', pas, 'instructions suivies une par une en tout')
    print(f'{nb - ko}/{nb} vérifications')
    sys.exit(ko != 0)
