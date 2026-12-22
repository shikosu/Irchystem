#!/usr/bin/env python3
"""sonde.py : lance le noyau avec un DEMARRE.TXT donné, joue N images et montre l'UART (outil de diagnostic du banc)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc as BA   # noqa: E402
import progs as P   # noqa: E402

def sonde(noyau, demarre, images=150, souris_prete=True):
    fich = {p + '.IRX': os.path.join(P.GEN, p + '.IRX') for p in P.PROGS}
    b = BA.Banc(noyau, fich, demarre, nom='sonde')
    if souris_prete:
        b.souris(0, 0, 0)
    b.images(1)
    b.cpu.uart_rx.extend(b'RUN IRCHYS.IMX\r')
    b.images(images)
    return b

if __name__ == '__main__':
    noyau = os.path.abspath(sys.argv[1])
    for lst in sys.argv[2:]:
        b = sonde(noyau, lst.split(','))
        u = b.uart()
        print('==', lst, '| banner:', 'Moniteur' in u, '| disp', b.etat_affichage())
        print('\n'.join(u.split('\n')[-12:]))
