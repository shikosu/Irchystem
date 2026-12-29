#!/usr/bin/env python3
"""banc_banques.py : MODELE.BK2, .BK3 ou .BK4 absent, vide, d'une autre fabrication ou trop long (rapport 16 §2) : un message, jamais un blocage."""
import os
import sys
import banc_modele as B
import numpy as np
BA = B.BA
CAS = [('bon', None, None, '')]
for n in '234':
    fic = 'MODELE.BK' + n
    bon = open(B.PROG[:-3] + 'BK' + n, 'rb').read()
    autre = bytearray(bon)
    autre[3] ^= 1
    CAS += [('absent', fic, None, ' introuvable.'), ('vide', fic, b'', ' introuvable.'), ('autre', fic, bytes(autre), ' ne va pas avec'),
            ('trop_long', fic, bon + bytes(16384), ' ne va pas avec')]
os.makedirs(B.SORTIE, exist_ok=True)
for nom, change, o, attendu in CAS:
    fic = {'MODELE.IRX': B.PROG, 'CUBE.OBJ': B.R + '/build/modele/CUBE.OBJ', 'VAGUE.IRX': B.R + '/build/carte_sd/VAGUE.IRX'}
    for n in '234':
        fic['MODELE.BK' + n] = B.PROG[:-3] + 'BK' + n
    if change:
        attendu = change + attendu
        nom += change[-1]
        del fic[change]
        if o is not None:
            fic[change] = B.SORTIE + '/%s.BK' % nom
            open(fic[change], 'wb').write(o)
    b = BA.Banc(B.R + '/build/carte_sd/IRCHYS.IMX', fic, ['MODELE.IRX'], 'bq_' + nom)
    b.demarrer()
    b.images(90)
    t = B.lire(np.asarray(b.ecran())[62:542, 45:685], 8, 8, 70).strip()
    B.ok('%s : « %s »' % (nom, t), t.startswith(attendu or 'Objets de /'), t)
print('%d cas, ECHECS : %d' % (B.total, B.faux))
sys.exit(B.faux != 0)
