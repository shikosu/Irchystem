#!/usr/bin/env python3
"""carte_sd.py image fichier... : une image de carte SD FAT32 (40 Mo) qui contient ces fichiers, sous leur nom
en majuscules (« NOM=chemin » : sous le nom NOM). Outils d'IM-1 (fs_test_util.make_image : mkfs.fat ; fat_img), pris dans IM1_DIR (défaut build/im1k).

Un nom avec « / » va dans un dossier : « BIN/WC.IRX=build/os/BIN/WC.IRX » met WC.IRX dans le dossier /BIN (rapport 08, choix T21), qui est créé
au premier fichier. fat_img ne sait écrire qu'à la racine : les fichiers de la racine sont écrits d'abord, puis mtools (mmd, mcopy) fait les
dossiers et ce qu'ils contiennent. Il faut donc mtools dès qu'un nom a un « / »."""
import os, shutil, subprocess, sys
sys.dont_write_bytecode = True
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IM1 = os.environ.get('IM1_DIR', os.path.join(RACINE, 'build', 'im1k'))
sys.path.insert(0, os.path.join(IM1, 'outils'))
from fs_test_util import make_image
import fat_img


def met(f, nom, data):
    """f.put, en agrandissant le répertoire racine d'un cluster quand il est plein (fat_img ne le fait pas)."""
    try:
        f.put(nom, data)
    except RuntimeError as e:
        if 'racine' not in str(e):
            raise
        libre, fin = f.free_clusters()[0], f.chain(f.root)[-1]
        f.set(fin, libre)
        f.set(libre, 0x0FFFFFFF)
        o = f.clu_off(libre)
        f.d[o:o + f.spc * 512] = bytes(f.spc * 512)
        f.put(nom, data)


def mtools(*args):
    env = dict(os.environ, MTOOLS_SKIP_CHECK='1', TZ='UTC')
    env['PATH'] = '/opt/homebrew/bin:/usr/local/bin:' + env.get('PATH', '')
    if not shutil.which(args[0], path=env['PATH']):
        sys.exit('carte_sd.py : %s (mtools) est introuvable : il faut mtools pour faire un dossier sur la carte' % args[0])
    r = subprocess.run(args, capture_output=True, env=env)
    if r.returncode:
        sys.exit('carte_sd.py : %s : %s' % (' '.join(args), (r.stderr or r.stdout).decode('latin-1')[:300]))


def fabrique(img, fichiers):
    make_image(img, size_mb=40)
    f = fat_img.load(img)
    dedans = []
    for chemin in fichiers:
        nom, _, c = chemin.rpartition('=')
        nom = (nom or os.path.basename(c)).upper()
        if '/' in nom:
            dedans.append((nom, c))
        else:
            met(f, nom, open(c, 'rb').read())
    fat_img.save(f, img)
    faits = set()
    for nom, c in dedans:
        morceaux = nom.split('/')
        for k in range(1, len(morceaux)):
            d = '/'.join(morceaux[:k])
            if d not in faits:
                mtools('mmd', '-i', img, '::' + d)
                faits.add(d)
        mtools('mcopy', '-i', img, c, '::' + nom)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    fabrique(sys.argv[1], sys.argv[2:])
    print(sys.argv[1] + ' : ' + ', '.join((c.rpartition('=')[0] or os.path.basename(c)).upper() for c in sys.argv[2:]))
