#!/usr/bin/env python3
"""carte_sd.py image fichier... : une image de carte SD FAT32 (40 Mo) qui contient ces fichiers, sous leur nom
en majuscules. Outils d'IM-1 (fs_test_util.make_image : mkfs.fat ; fat_img), pris dans IM1_DIR (défaut build/im1k)."""
import os, sys
sys.dont_write_bytecode = True
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IM1 = os.environ.get('IM1_DIR', os.path.join(RACINE, 'build', 'im1k'))
sys.path.insert(0, os.path.join(IM1, 'outils'))
from fs_test_util import make_image
import fat_img


def fabrique(img, fichiers):
    make_image(img, size_mb=40)
    f = fat_img.load(img)
    for chemin in fichiers:
        f.put(os.path.basename(chemin).upper(), open(chemin, 'rb').read())
    fat_img.save(f, img)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    fabrique(sys.argv[1], sys.argv[2:])
    print(sys.argv[1] + ' : ' + ', '.join(os.path.basename(c).upper() for c in sys.argv[2:]))
