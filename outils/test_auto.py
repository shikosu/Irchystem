#!/usr/bin/env python3
"""Auto-compilation (contrat 02 §8, point 4) : cc et as, lancés par le vrai moniteur de l'IM-1 dans
im1emu.py, se recompilent depuis une carte SD ; les fichiers obtenus doivent être identiques à ceux
que donnent les versions du Mac. Chaque étape a sa carte. Compter dix minutes.

  test_auto.py [as.c] [as.s] [cc.c] [cc.s]     ces étapes seulement"""
import subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from commun_test import *

D = os.path.join(BUILD, 'auto')
SRC = ['commun.c', 'cc.c', 'cclex.c', 'ccexp.c', 'ccgen.c', 'ccopt.c', 'ccreg.c', 'ccsor.c', 'ccdecl.c']
LIB = ['crt0.s', 'libc.s', 'libc.c', 'libc.h']
# im1emu.py est l'ancien cœur : cc et as y tournent compilés avec cc -a (cc_a.imx, as_a.imx), mais ce
# qu'ils écrivent doit être identique à ce qu'écrivent les versions du Mac (ISA v1.2 par défaut).
ETAPES = {'as.c': ('cc_a.imx', ['as.c', 'commun.c', 'libc.h', 'libc.c'], 'as.s'),
          'as.s': ('as_a.imx', ['as.s'] + LIB, 'as.imx'),
          'cc.c': ('cc_a.imx', SRC + ['libc.h', 'libc.c'], 'cc.s'),
          'cc.s': ('as_a.imx', ['cc.s'] + LIB, 'cc.imx')}

def etape(e):
    prog, fichiers, att = ETAPES[e]
    os.chdir(IM1); os.makedirs('build', exist_ok=True)
    from fs_test_util import make_image, load_card, dump_card
    import fat_img
    img = os.path.join(D, 'carte_' + e.replace('.', '_') + '.img')
    make_image(img, size_mb=40)
    f = fat_img.load(img)
    for n in [prog] + fichiers: f.put(n.upper(), open(os.path.join(D, n), 'rb').read())
    fat_img.save(f, img)
    carte = im1emu.SDCard(load_card(img))
    s = im1emu.Session('monitor_uart.hex', carte)
    sortie = 'x' + att[att.index('.'):]
    t = time.time()
    o = s.line(f'run {prog} -o {sortie} {e}' if prog.startswith('cc') else f'run {prog} {e} {sortie}', 2_000_000_000)
    dump_card(carte, img, 0, os.path.getsize(img) // 512)
    f = fat_img.load(img)
    r = f.read(sortie.upper()) if sortie.upper() in f.names() else b''
    os.unlink(img)
    ok = r == open(os.path.join(D, att), 'rb').read()
    return ok, f'{e:5} -> {att:7} {len(r):7} octets, {"identique" if ok else "DIFFERENT"} ({time.time() - t:.0f} s) {o.splitlines()[1:-1]}'

if __name__ == '__main__':
    r = subprocess.run(['sh', os.path.join(RACINE, 'outils', 'auto.sh')], capture_output=True, text=True)
    print(r.stdout + r.stderr)
    with ProcessPoolExecutor(2) as p:
        ok = True
        for a, m in p.map(etape, sys.argv[1:] or ['cc.c', 'cc.s', 'as.c', 'as.s']):
            print(m, flush=True)
            ok &= a
    sys.exit(not ok)
