#!/usr/bin/env python3
"""test_sdcard8.py : les cartes de sdcard8.py (mtools) et leurs relectures : mdir, mtype, minfo, FAT, FSInfo, fsck.fat -n."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import sdcard8 as SD   # noqa: E402

bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


os.makedirs(SD.BUILD, exist_ok=True)
ch = os.path.join(SD.BUILD, 't8.img')
gros = SD.donnees_motif(70000, 7)
SD.creer(ch, [('f', 'A.TXT', b'abc\n'), ('d', 'SOUS'), ('f', 'SOUS/X.TXT', b'xx'), ('f', 'BIG.BIN', gros), ('f', 'VIDE.TXT', b''), ('f', 'Long name file.txt', b'n'), ('f', 'TMP.TXT', b't'),
          ('del', 'TMP.TXT'), ('f', 'CACHE.TXT', b'c'), ('h', 'CACHE.TXT'), ('f', 'RO.TXT', b'r'), ('r', 'RO.TXT')])
l = SD.mdir(ch)
check('mdir : ordre de création, dossier, taille 0 du dossier, nom long vu par son nom 8.3, effacé absent, caché et lecture seule présents',
      l == [('A.TXT', False, 4), ('SOUS', True, 0), ('BIG.BIN', False, 70000), ('VIDE.TXT', False, 0), ('LONGNA~1.TXT', False, 1), ('CACHE.TXT', False, 1), ('RO.TXT', False, 1)], str(l))
check('mdir ::SOUS : X.TXT seul, sans « . » ni « .. »', SD.mdir(ch, 'SOUS') == [('X.TXT', False, 2)], str(SD.mdir(ch, 'SOUS')))
check('mtype : les octets de BIG.BIN (sans octet 13)', SD.mtype(ch, 'BIG.BIN') == gros and 13 not in gros)
check('mtype d\'un fichier absent : None', SD.mtype(ch, 'ABSENT.TXT') is None)
g = SD.geometrie(ch)
check('minfo : 8 secteurs par cluster, 2 FAT, 32 secteurs réservés, racine en 2, FSInfo en 1', (g['spc'], g['nfat'], g['reserves'], g['racine'], g['fsinfo']) == (8, 2, 32, 2, 1), str(g))
libres, egales, fsi, sig = SD.fat_info(ch)
check('FAT : les deux sont égales ; clusters libres comptés en Python = octets libres de mdir / (8 × 512)', egales and libres * 4096 == SD.libre_mdir(ch), '%d clusters, mdir %d octets' % (libres, SD.libre_mdir(ch)))
check('fsck.fat -n : propre', SD.fsck(ch)[0] == 0, SD.fsck(ch)[1][-200:])
check('FSInfo : juste après mkfs.fat et mcopy', SD.fsinfo_juste(ch)[0], str(SD.fsinfo_juste(ch)))
# les oracles voient les fautes : une FAT 2 abîmée et un cluster perdu
d = bytearray(open(ch, 'rb').read())
g = SD.geometrie(ch)
d[(g['reserves'] + g['fatlen']) * 512 + 4 * 30:(g['reserves'] + g['fatlen']) * 512 + 4 * 30 + 4] = b'\xff\xff\xff\x0f'      # FAT 2 : le cluster 30 « pris », pas dans FAT 1
open(ch + '.mauvais', 'wb').write(d)
check('fsck.fat -n voit une FAT 2 qui diffère et un cluster perdu', SD.fsck(ch + '.mauvais')[0] != 0, SD.fsck(ch + '.mauvais')[1][-200:])
check('fat_info voit que les deux FAT diffèrent', SD.fat_info(ch + '.mauvais')[1] is False)
os.remove(ch + '.mauvais')
os.remove(ch)
SD.creer(ch, [('f', 'A.TXT', b'a')], spc=1)
g = SD.geometrie(ch)
check('spc = 1, 40 Mo : FAT32 valable (plus de 65 525 clusters) et une FAT de plus de 512 secteurs', g['spc'] == 1 and g['clusters'] > 65525 and g['fatlen'] > 512, str(g))
os.remove(ch)
lot = [('F%03d.TXT' % k, bytes([65 + k % 26]) * (k + 1)) for k in range(300)]
SD.creer(ch, [('lot', lot)])
l = SD.mdir(ch)
check('300 fichiers d\'un seul mcopy : 300 entrées dans l\'ordre donné', [x[0] for x in l] == [n for n, _ in lot] and [x[2] for x in l] == [len(d) for _, d in lot], str(l[:3]))
check('300 fichiers : fsck propre', SD.fsck(ch)[0] == 0, SD.fsck(ch)[1][-200:])
os.remove(ch)
a = SD.equ(os.path.join('/Users/shikosu/Documents/IM-1-irchystem', 'monitor_uart.asm'))
check('equ : FS_ROOT = 0x7EA9, FS_OK = 0x7EA0 (monitor_uart.asm)', a.get('FS_ROOT') == 0x7EA9 and a.get('FS_OK') == 0x7EA0, str({k: a.get(k) for k in ('FS_ROOT', 'FS_OK')}))
b = SD.equ('/Users/shikosu/Documents/IM-1-irchystem/outils/monitor_ext.asm')
check('equ : X_RON, X_WON (monitor_ext.asm)', 'X_RON' in {**a, **b} and 'X_WON' in {**a, **b}, str({k: {**a, **b}.get(k) for k in ('X_RON', 'X_WON')}))
sys.exit(1 if bad else 0)
