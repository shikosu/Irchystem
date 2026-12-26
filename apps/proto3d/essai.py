#!/usr/bin/env python3
"""essai.py [refaire] : MODELE.IRX dans l'émulateur (carte v2 avec LINE_V) : modes, glisser, clic, zoom, contrôle ; captures dans build/proto3d/.
« refaire » : écrit d'abord attendu.h avec les sommes lues dans l'émulateur, puis recompile. À lancer avec le python du venv d'IM-1."""
import os, subprocess, sys
sys.dont_write_bytecode = True
os.environ.setdefault('IM1_CARTE', 'v2lv')
os.environ.setdefault('IM1_DIR', '/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2')
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, R + '/tests/os')
import banc as BA
import numpy as np
from PIL import Image
B = R + '/build/proto3d'
BA.BUILD = B + '/sortie'
faux = 0


def ok(nom, c, info=''):
    global faux
    faux += not c
    print('OK   ' if c else 'ECHEC', nom, info, flush=True)


def faire():
    subprocess.run(['sh', R + '/apps/proto3d/faire.sh'], check=True)
    return {l.split()[1]: int(l.split()[0], 16) for l in open(B + '/modele.sym') if len(l.split()) == 2 and len(l.split()[0]) == 4}


def lancer(plus={}, dem=()):
    b = BA.Banc(R + '/build/os/IRCHYS.IMX', dict({'MODELE.IRX': B + '/MODELE.IRX'}, **plus), ['Modele=MODELE.IRX'] + list(dem), 'proto3d')
    b.demarrer()
    b.images(40)
    return b


def var(b, nom, i=0):                                 # une variable du programme (place 0 : banque de données 65)
    v = b.cpu.sdram[65 * 8192 + sym[nom] - 0xA000 + i]
    return v - 65536 if v > 32767 else v


def capture(b, nom):
    a = np.asarray(b.ecran())
    Image.fromarray(np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], -1).astype(np.uint8)).save('%s/%s.png' % (B, nom))


def controle(b):
    b.taper('c')
    for _ in range(40):
        b.images(10)
        if var(b, '_ctl') == 4:
            break
    b.images(4)
    return [var(b, '_som', i) & 0xFFFF for i in range(3)]


sym = faire()
if sys.argv[1:] == ['refaire']:
    s = controle(lancer())
    open(R + '/apps/proto3d/attendu.h', 'w').write('int ATT[3] = { 0x%04X, 0x%04X, 0x%04X };   /* essai.py refaire */\n' % tuple(s))
    sym = faire()
b = lancer()
a0 = var(b, '_ay'); b.images(20)
ok('tourne seule', var(b, '_ay') > a0)
for c, m in (('3', 3), ('2', 2), ('1', 1)):
    b.taper(c); b.images(4)
    ok('touche %s : mode %d' % (c, m), var(b, '_mode') == m); capture(b, 'mode%d' % m)
b.taper(' '); b.images(3); a0 = var(b, '_ay'); b.images(10)
ok('Espace arrête la rotation', var(b, '_ay') == a0)
z = var(b, '_focale'); b.taper('-'); b.images(3)
ok('- : zoom arrière', var(b, '_focale') == z - 30); b.taper('+'); b.images(3)
ok('+ : zoom avant', var(b, '_focale') == z)
b.bouger(-275, -60); b.images(3); x0, y0 = var(b, '_ax'), var(b, '_ay')
b.souris(0, 0, 1); b.images(2); b.bouger(60, 20, 1); b.images(2); b.souris(0, 0, 0); b.images(3)
ok('glisser tourne', (var(b, '_ax') - x0, var(b, '_ay') - y0) == (10, 30) and var(b, '_sel') == -1, str((var(b, '_ax') - x0, var(b, '_ay') - y0)))
b.bouger(-60, -20); b.images(2); b.clic(); b.images(8)
ok('clic : une face choisie', var(b, '_sel') >= 0, 'face %d en %d ms' % (var(b, '_sel'), var(b, '_dms')))
capture(b, 'clic')
s = controle(b); capture(b, 'controle')
ok('contrôle : sommes attendues', s == [int(x, 16) for x in open(R + '/apps/proto3d/attendu.h').read().split('{')[1].split('}')[0].replace(',', ' ').split()], ' '.join('%04X' % x for x in s))
ok('contrôle : la vue est rendue', var(b, '_mode') == 1 and var(b, '_np') == 1)
ok('aucun mot perdu ni inconnu', var(b, '_perdus') == 0 and var(b, '_inconnus') == 0)
for n in (4, 8, 16):
    b.taper('n'); b.images(5)
    ok('N : %d pièces' % n, var(b, '_np') == n)
b.clic(); b.images(20)
capture(b, 'pieces16'); print('     16 pièces : face %d, pièce %d, %d ms' % (var(b, '_sel'), var(b, '_selk') + 1, var(b, '_dms')))
ok('aucun mot perdu', var(b, '_perdus') == 0)
print('UART :', b.uart()[-300:].replace('\n', ' / '))
print('ECHECS : %d' % faux)
