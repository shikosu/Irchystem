#!/usr/bin/env python3
"""Tests de ccg et asg, le cc et l'as du débogueur (rapport 38 §2).

  test_ccg.py [n]      n programmes au hasard (défaut 300)

1. tests/c/ et n programmes d'alea.py, compilés par ccg : même sortie que par cc.
2. ccg.imx et asg.imx dans build/emu : même .S, même programme et même .SYM que ccg.mac et asg.mac, sur tests/c/.
3. Le .SYM : chaque ligne a sa forme ; les blocs se referment ; les lignes existent dans le source."""
import glob, re, shutil, subprocess, sys
from commun_test import *
import alea, test_cc
T = os.path.join(BUILD, 'ccg'); LIB = os.path.join(RACINE, 'lib'); C = os.path.join(RACINE, 'tests', 'c')
IRX = ['-t', '0xC000', '-d', '0xA000', '-s', 'irx0.s']
nb = ko = 0

def verif(nom, ok, detail=''):
    global nb, ko
    nb += 1; ko += not ok
    if not ok: print('ECHEC', nom, detail)

def sym(f, src):
    lignes, prof, fichier = len(open(src, 'rb').read().split(b'\n')), 0, None
    for l in open(f, encoding='latin-1').read().split('\n')[:-1]:
        if not re.match(r'[0-9A-F]{4}(!$| _\w+$|"\S+$|:\d+$|@_\w+ \d+ \S+$|&_\w+ [0-9A-F]{4} \S+$|#_\w+ [0-9A-F]{4} \S+$|\._\w+ \d+ \d+ \S+$|}\d+$)', l): return l
        t = l[4]
        if t == '"': fichier = l[5:]; prof = 0
        elif t == ':' and fichier == os.path.basename(src) and int(l[5:]) > lignes: return l
        elif t in '@&': prof += 1
        elif t == '}':
            prof -= int(l[5:])
            if prof < 0: return l
    return ''

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    os.makedirs(T, exist_ok=True)
    test_cc.CC = alea.CC = os.path.join(BUILD, 'ccg.mac'); test_cc.AS = alea.AS = os.path.join(BUILD, 'asg.mac')
    test_cc.T = alea.T = T
    noms = sorted(os.path.basename(f)[:-2] for f in glob.glob(os.path.join(C, '*.c')))
    test_cc.programmes(noms)
    verif('tests/c par ccg', not test_cc.ko, test_cc.ko)
    r = [alea.essai(g)[1:] for g in range(1, n + 1)]
    for x in r: verif('programme au hasard', x[0] is not False, x[1])
    print(sum(x[0] is True for x in r), 'programmes au hasard justes')
    for p in ('ccg', 'asg'):
        subprocess.run([os.path.join(BUILD, 'cc.mac'), '-I', os.path.join(RACINE, 'cc'), '-I', LIB, '-o', f'{T}/{p}.s', f'{RACINE}/cc/{p}.c'], check=True)
        print(p, subprocess.run([os.path.join(BUILD, 'as.mac'), '-I', LIB, f'{T}/{p}.s', f'{T}/{p}.imx'], capture_output=True, text=True).stdout.strip())
    for f in glob.glob(LIB + '/*') + glob.glob(C + '/*.h'): shutil.copy(f, T)
    pile = 0
    for x in noms:
        shutil.copy(f'{C}/{x}.c', f'{T}/t.c')
        for f in ('m.s', 'i.s', 'M.IRX', 'I.IRX', 'M.SYM', 'I.SYM'):
            if os.path.exists(f'{T}/{f}'): os.unlink(f'{T}/{f}')
        l = lambda *a: subprocess.run(a, cwd=T, capture_output=True, text=True)
        l('../ccg.mac', *IRX, '-o', 'm.s', 't.c'); l('../asg.mac', 'm.s', 'M.IRX')
        o = l('../emu', '-v', 'ccg.imx', *IRX, '-o', 'i.s', 't.c').stderr
        pile = max(pile, int(re.search(r'pile (\d+)', o).group(1)))
        l('../emu', 'asg.imx', 'i.s', 'I.IRX')
        if x == 'codefin':        # exit() n'existe que dans crt0.s : asg refuse, comme as
            verif('codefin refusé', not os.path.exists(f'{T}/M.IRX') and not os.path.exists(f'{T}/I.IRX'))
            continue
        for a, b in (('m.s', 'i.s'), ('M.IRX', 'I.IRX'), ('M.SYM', 'I.SYM')):
            verif(f'{x} : {b}', os.path.exists(f'{T}/{b}') and open(f'{T}/{a}', 'rb').read() == open(f'{T}/{b}', 'rb').read())
        verif(f'{x} : forme du .SYM', not (d := sym(f'{T}/M.SYM', f'{T}/t.c')), d)
    print('pile de ccg.imx :', pile, 'mots')
    print(f'{nb - ko}/{nb} vérifications de ccg et asg')
    sys.exit(ko != 0)
