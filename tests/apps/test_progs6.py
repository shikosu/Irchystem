#!/usr/bin/env python3
"""test_progs6.py : API6 sur le faux noyau : chaque commande de l'UART appelle la bonne fonction (26 à 33) avec les bons arguments, et écrit ce qu'on attend."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import progs6   # noqa: E402
import faux6    # noqa: E402

bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


chem = progs6.tout_compiler()['API6']
I = (2, 0, 0, 0, 0, 0, 0)
fich = [('CC.IMX', 21944), ('VAGUE.IRX', 1904), ('GROS.BIN', 70000), ('SANSEXT', 5)]
pas = [(I, b'F\n'), (I, b'H 23 59 57\n'), (I, b'T\n'), (I, b'B\n'), (I, b'G 2\n'), (I, b'B\n'), (I, b'W\n'), (I, b'E 3 1\n'),
       (I, b'O cc bonjour.c\n'), (I, b'N\n'), (I, b'M\n'), (I, b''), (I, b'Q\n'), (I, b'')]
j, u = faux6.lancer(chem, pas, fich, fenetres=[(0, 40, 40, 310, 187, 0), (1, 64, 64, 250, 167, 1)], sortie_outil='bonjour.c : 12 lignes\nOK\n', code_outil=0)
lines = u.split('\n')
check('F : dossier(0), puis 0, 1, 2, 3 jusqu\'au 0 : 4 fichiers, tailles plafonnées à 65535',
      [l for l in lines if l.startswith('@API6 F ')] == ['@API6 F 0 CC.IMX %04X' % 21944, '@API6 F 1 VAGUE.IRX %04X' % 1904, '@API6 F 2 GROS.BIN FFFF', '@API6 F 3 SANSEXT 0005'], str(lines[:12]))
check('F : « F0 1 » (dossier(0) a répondu 1) et « FFIN 4 4 »', '@API6 F0 1' in lines and '@API6 FFIN 4 4' in lines, str(lines[:3]))
check('H puis T : regler_heure(23, 59, 57) puis heure()', ('regler_heure', [23, 59, 57]) in j and '@API6 T 23 59 57' in lines, str(lines))
check('B, G 2, B : 0 puis 2', '@API6 B 0' in lines and '@API6 B 2' in lines and ('aller_bureau', [2]) in j, str(lines))
check('W : fenetres() rend 2, 6 mots chacune', '@API6 W 2' in lines and '@API6 WF 0 0 40 40 310 187 0' in lines and '@API6 WF 1 1 64 64 250 167 1' in lines, str(lines))
check('E 3 1 : envoyer(3, 1)', ('envoyer', [3, 1]) in j, str(j[-6:]))
check('O ligne : outil("cc bonjour.c") puis code et sortie ligne par ligne',
      ('outil', ['cc bonjour.c']) in j and '@API6 O 0' in lines and '@API6 OUT bonjour.c : 12 lignes' in lines and '@API6 OUT OK' in lines, str(lines))
check('N rend le numéro de la fenêtre (0), M le temps', '@API6 N 0' in lines and any(l.startswith('@API6 M ') for l in lines))
check('Q : quitter(0)', j[-1] == ('quitter', [0]), str(j[-1]))
check('chaque commande se termine par OK (11 commandes)', lines.count('@API6 OK') == 11, str(lines.count('@API6 OK')))
# dossier vide, et 1-basé
j, u = faux6.lancer(chem, [(I, b'F\n'), (I, b'')], [])
check('dossier vide : F0 0, FFIN 1 0 (le programme essaie alors à partir de 1) et aucune ligne F', '@API6 F0 0' in u and '@API6 FFIN 1 0' in u and '@API6 F ' not in u, u[-200:])
sys.exit(1 if bad else 0)
