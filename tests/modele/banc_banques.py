#!/usr/bin/env python3
"""banc_banques.py : MODELE.BK2 absent, d'une autre fabrication, coupé ou vide (rapport 16 §2) : un message, jamais un blocage."""
import os
import sys
import banc_modele as B
import numpy as np
BA = B.BA
bon = open(B.PROG[:-3] + 'BK2', 'rb').read()
autre = bytearray(bon)
autre[3] ^= 1
CAS = [('bon', bon, None), ('absent', None, 'MODELE.BK2 introuvable.'), ('vide', b'', 'MODELE.BK2 introuvable.'),
       ('autre', bytes(autre), 'MODELE.BK2 ne va pas avec'), ('trop_long', bon + bytes(16384), 'MODELE.BK2 ne va pas avec')]
os.makedirs(B.SORTIE, exist_ok=True)
for nom, o, attendu in CAS:
    fic = {'MODELE.IRX': B.PROG, 'CUBE.OBJ': B.R + '/build/modele/CUBE.OBJ', 'VAGUE.IRX': B.R + '/build/carte_sd/VAGUE.IRX'}
    if o is not None:
        fic['MODELE.BK2'] = B.SORTIE + '/%s.BK2' % nom
        open(fic['MODELE.BK2'], 'wb').write(o)
    b = BA.Banc(B.R + '/build/carte_sd/IRCHYS.IMX', fic, ['MODELE.IRX'], 'bq_' + nom)
    b.demarrer()
    b.images(90)
    t = B.lire(np.asarray(b.ecran())[62:542, 45:685], 8, 8, 70).strip()
    B.ok('%s : « %s »' % (nom, t), t.startswith(attendu or 'Objets de /'), t)
print('%d cas, ECHECS : %d' % (B.total, B.faux))
sys.exit(B.faux != 0)
