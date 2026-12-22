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


def carte(nom, fichiers, supprimes=(), spc=8, size_mb=40, speciales=False):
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
    if speciales:
        globals()['speciales'](fs)
    fat_img.save(fs, chem)
    return chem, attendu(chem)


def attendu(chem):
    """La liste de dossier() d'après le contrat 06 v0.2 §1 bis : fichiers ordinaires du racine (cachés et vides compris), dans l'ordre du répertoire ;
    ni sous-dossiers, ni nom de volume, ni morceaux de noms longs, ni entrées effacées ; `NOM.EXT` ou `NOM` sans point."""
    fs = fat_img.load(chem)
    return [(n, min(size, 65535)) for n, cl, size, o in fs.root_entries() if not fs.d[o + 11] & 0x10]


def attribut(fs, nom, attr):
    """Change l'octet d'attributs d'une entrée (0x02 caché, 0x01 lecture seule, 0x10 sous-dossier…)."""
    for n, cl, size, o in fs.root_entries():
        if n == nom.upper():
            fs.d[o + 11] = attr
            return
    raise FileNotFoundError(nom)


def entree_brute(fs, octets32):
    """Écrit 32 octets tels quels dans la première place libre (fin du répertoire) de la racine."""
    for c in fs.chain(fs.root):
        base = fs.clu_off(c)
        for i in range(fs.spc * 16):
            o = base + 32 * i
            if fs.d[o] == 0:
                fs.d[o:o + 32] = octets32
                return
    raise RuntimeError('racine pleine')


def speciales(fs):
    """Ce que dossier() ne doit PAS montrer : un nom de volume, un morceau de nom long, un sous-dossier ; et ce qu'il doit montrer : un fichier caché, un fichier
    en lecture seule, un fichier vide, un fichier sans extension."""
    entree_brute(fs, b'MAVOLUME   ' + bytes([0x08]) + bytes(20))
    entree_brute(fs, bytes([0x41]) + 'a\0b\0c\0d\0e\0'.encode('latin-1') + bytes([0x0F, 0, 0]) + bytes(18))
    put(fs, 'SOUSDOSS', b'')
    attribut(fs, 'SOUSDOSS', 0x10)
    put(fs, 'CACHE.TXT', b'secret')
    attribut(fs, 'CACHE.TXT', 0x22)
    put(fs, 'LECTURE.TXT', b'ro')
    attribut(fs, 'LECTURE.TXT', 0x21)
    put(fs, 'VIDE.TXT', b'')
    put(fs, 'SANSEXT', b'abc')


def carte_maquette(nom, irx_dir, fichiers_extra=()):
    """La carte des scénarios : IRCHYS.IMX, DEMARRE.TXT de la maquette, les quatre .IRX, CC.IMX, AS.IMX et leurs fichiers (crt0.s, im1.h…), des textes."""
    raise NotImplementedError


if __name__ == '__main__':
    for nb in (0, 1, 300):
        ch, att = carte('essai_%d' % nb, [('F%03d.TXT' % k, b'x' * (k * 7)) for k in range(nb)])
        print(nb, 'fichiers :', len(att), att[:2], att[-1:])
        os.remove(ch)
