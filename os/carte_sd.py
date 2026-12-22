#!/usr/bin/env python3
"""carte_sd.py image fichier... : une image de carte SD FAT32 (40 Mo) qui contient ces fichiers, sous leur nom
en majuscules (« NOM=chemin » : sous le nom NOM). Outils d'IM-1 (fs_test_util.make_image : mkfs.fat ; fat_img), pris dans IM1_DIR (défaut build/im1k)."""
import os, sys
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


def fabrique(img, fichiers):
    make_image(img, size_mb=40)
    f = fat_img.load(img)
    for chemin in fichiers:
        nom, _, c = chemin.rpartition('=')
        met(f, (nom or os.path.basename(c)).upper(), open(c, 'rb').read())
    fat_img.save(f, img)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    fabrique(sys.argv[1], sys.argv[2:])
    print(sys.argv[1] + ' : ' + ', '.join((c.rpartition('=')[0] or os.path.basename(c)).upper() for c in sys.argv[2:]))
