#!/usr/bin/env python3
"""sdcard.py : les cartes SD du banc des applications (rapport 06) : image FAT32 avec les fichiers voulus, suppressions, répertoire racine sur plusieurs
clusters ; et la liste attendue de dossier() (noms 8.3, tailles plafonnées à 65 535), lue avec fat_img.py (l'oracle du §9)."""
import os
import struct
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
import banc as BA                          # noqa: E402,F401  (met outils d'IM-1 dans sys.path et mkfs.fat dans PATH)
import fat_img                             # noqa: E402
from fs_test_util import make_image        # noqa: E402

BUILD = os.path.join(ICI, 'sortie')


def put(fs, nom, data):
    """fs.put qui agrandit le répertoire racine d'un cluster quand il est plein."""
    try:
        fs.put(nom, data)
    except RuntimeError as e:
        if 'racine' not in str(e):
            raise
        libre = fs.free_clusters()[0]
        fin = fs.chain(fs.root)[-1]
        fs.set(fin, libre)
        fs.set(libre, 0x0FFFFFFF)
        o = fs.clu_off(libre)
        fs.d[o:o + fs.spc * 512] = bytes(fs.spc * 512)
        fs.put(nom, data)


def supprimer(fs, nom):
    """Efface une entrée du répertoire (premier octet 0xE5) et libère ses clusters, comme le fait le moniteur."""
    for n, cl, size, o in fs.root_entries():
        if n == nom.upper():
            for c in fs.chain(cl) if size else []:
                fs.set(c, 0)
            fs.d[o] = 0xE5
            return
    raise FileNotFoundError(nom)


def carte(nom, fichiers, supprimes=(), spc=8, size_mb=40):
    """Fabrique sortie/NOM.img ; `fichiers` : liste ordonnée de (nom 8.3, octets) ; `supprimes` : noms créés puis effacés (leur place dans le répertoire
    est réutilisée par la création suivante : on les crée donc au milieu). Rend (chemin, liste attendue de dossier() [(nom, taille plafonnée)])."""
    os.makedirs(BUILD, exist_ok=True)
    chem = os.path.join(BUILD, nom + '.img')
    make_image(chem, size_mb=size_mb, spc=spc)
    fs = fat_img.load(chem)
    for n, d in fichiers:
        put(fs, n, d)
    for n in supprimes:
        supprimer(fs, n)
    fat_img.save(fs, chem)
    return chem, attendu(chem)


def attendu(chem):
    fs = fat_img.load(chem)
    return [(n, min(size, 65535)) for n, cl, size, o in fs.root_entries()]


def carte_maquette(nom, irx_dir, fichiers_extra=()):
    """La carte des scénarios : IRCHYS.IMX, DEMARRE.TXT de la maquette, les quatre .IRX, CC.IMX, AS.IMX et leurs fichiers (crt0.s, im1.h…), des textes."""
    raise NotImplementedError


if __name__ == '__main__':
    for nb in (0, 1, 300):
        ch, att = carte('essai_%d' % nb, [('F%03d.TXT' % k, b'x' * (k * 7)) for k in range(nb)])
        print(nb, 'fichiers :', len(att), att[:2], att[-1:])
        os.remove(ch)
