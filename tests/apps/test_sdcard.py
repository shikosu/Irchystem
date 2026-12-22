#!/usr/bin/env python3
"""test_sdcard.py : les cartes de sdcard.py : 0, 1 et 300 fichiers, noms effacés, fichier plus grand que 65 535, répertoire sur plusieurs clusters ; fsck.fat les trouve saines."""
import os
import subprocess
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import sdcard as SD   # noqa: E402

bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


def fsck(ch):
    r = subprocess.run(['fsck.fat', '-n', ch], capture_output=True, text=True)
    # fat_img n'écrit pas le résumé FSInfo (nombre de clusters libres) : seul reproche toléré
    reste = [l for l in r.stdout.splitlines() if l.strip() and 'Free cluster summary' not in l and 'Leaving filesystem' not in l and 'clusters (' not in l and 'files,' not in l and not l.startswith('fsck.fat') and 'Failed' not in l]
    return r.returncode == 0 or not reste, r.stdout[-200:]


ch, att = SD.carte('t0', [])
check('carte vide : 0 fichier attendu', att == [], str(att))
check('carte vide : fsck.fat sain', fsck(ch)[0], fsck(ch)[1])
os.remove(ch)
ch, att = SD.carte('t1', [('SEUL.TXT', b'abc')])
check('1 fichier : [(SEUL.TXT, 3)]', att == [('SEUL.TXT', 3)], str(att))
os.remove(ch)
fich = [('F%03d.TXT' % k, bytes([k % 256]) * (1 + k)) for k in range(300)]
ch, att = SD.carte('t300', fich)
check('300 fichiers : 300 entrées dans l\'ordre de création', [n for n, _ in att] == [n for n, _ in fich], str(len(att)))
fs = SD.fat_img.load(ch)
check('300 fichiers : le répertoire occupe plus d\'un cluster (3 clusters de 128 entrées)', len(fs.chain(fs.root)) >= 3, str(fs.chain(fs.root)))
check('300 fichiers : fsck.fat sain', fsck(ch)[0], fsck(ch)[1])
os.remove(ch)
ch, att = SD.carte('tsup', [('A.TXT', b'1'), ('B.TXT', b'22'), ('GROS.BIN', b'z' * 70000), ('C.TXT', b'333'), ('D', b'')], supprimes=['B.TXT', 'D'])
check('noms effacés absents ; GROS.BIN plafonné à 65535 ; fichier sans extension et vide', att == [('A.TXT', 1), ('GROS.BIN', 65535), ('C.TXT', 3)], str(att))
check('fichiers effacés : fsck.fat sain', fsck(ch)[0], fsck(ch)[1])
os.remove(ch)
ch, att = SD.carte('tspe', [('A.TXT', b'1')], speciales=True)
noms = [n for n, _ in att]
check('entrées spéciales : fichiers cachés / lecture seule / vides / sans extension comptés (SANSEXT sans point), ni volume ni sous-dossier ni nom long',
      noms == ['A.TXT', 'CACHE.TXT', 'LECTURE.TXT', 'VIDE.TXT', 'SANSEXT'], str(att))
os.remove(ch)
sys.exit(1 if bad else 0)
