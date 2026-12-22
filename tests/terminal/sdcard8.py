#!/usr/bin/env python3
"""sdcard8.py : les cartes SD du banc du Terminal (contrat 08 §8), faites et relues avec les outils du Mac, jamais avec le code d'Irchystem :
  - fabrication : mkfs.fat, puis mcopy (fichiers), mmd (dossiers), mattrib (attributs), mdel (effacés) ;
  - relecture : mdir (liste, taille libre), mtype (octets), minfo (géométrie) ; la FAT elle-même est relue en Python (FAT 1 = FAT 2, clusters libres, FSInfo) ;
  - fsck.fat -n : la carte finale doit être propre (§8 : « aucune erreur, les deux FAT égales, pas de cluster perdu »).
Les noms sont 8.3 en majuscules : mtools ne crée alors aucun morceau de nom long."""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ICI, 'sortie')
os.environ['PATH'] = '/opt/homebrew/sbin:/opt/homebrew/bin:' + os.environ.get('PATH', '')
os.environ['MTOOLS_SKIP_CHECK'] = '1'
os.environ['TZ'] = 'UTC'


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, **kw)


def _mt(*args):
    r = _run(list(args))
    if r.returncode:
        raise RuntimeError('%s : %s' % (' '.join(args), (r.stderr or r.stdout).decode('latin-1')[:300]))
    return r.stdout


def donnees_motif(n, graine=1):
    """n octets reproductibles, SANS octet 13 (lire() retire les CR : un CR dans un fichier fausserait les comparaisons de flux)."""
    out = bytearray(n)
    x = graine * 2654435761 & 0xFFFFFFFF
    for i in range(n):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        b = (x >> 16) & 255
        out[i] = 10 if b == 13 else b
    return bytes(out)


def creer(chemin, entrees, spc=8, size_mb=40):
    """Fabrique l'image `chemin` : mkfs.fat -F 32 -s spc -R 32 -n IM1, puis `entrees` dans l'ordre :
         ('f', 'A.TXT', octets)         mcopy              ('d', 'SOUS')            mmd
         ('lot', [(nom, octets), ...])  un seul mcopy      ('h', 'A.TXT')           mattrib +h   (caché)
         ('r', 'A.TXT')                 mattrib +r         ('del', 'A.TXT')         mdel
       Les noms sont 8.3 en majuscules, avec un éventuel « SOUS/ » devant ; un nom plus long que 8.3 fait faire un nom long par mtools (« ('f', 'Long name file.txt', ...) »)."""
    os.makedirs(os.path.dirname(chemin) or '.', exist_ok=True)
    with open(chemin, 'wb') as fh:
        fh.truncate(size_mb * 1024 * 1024)
    r = _run(['mkfs.fat', '-F', '32', '-s', str(spc), '-R', '32', '-n', 'IM1', chemin])
    if r.returncode:
        raise RuntimeError('mkfs.fat : %s' % r.stderr.decode()[:300])
    tmp = tempfile.mkdtemp(prefix='sd8_')
    try:
        for e in entrees:
            k = e[0]
            if k == 'f':
                p = os.path.join(tmp, 'x.bin')
                with open(p, 'wb') as fh:
                    fh.write(e[2])
                _mt('mcopy', '-i', chemin, p, '::' + e[1])
            elif k == 'lot':
                d = tempfile.mkdtemp(dir=tmp)
                args = []
                for nom, data in e[1]:
                    p = os.path.join(d, nom)
                    with open(p, 'wb') as fh:
                        fh.write(data)
                    args.append(p)
                _mt('mcopy', '-i', chemin, *args, '::' + (e[2] if len(e) > 2 else ''))
            elif k == 'd':
                _mt('mmd', '-i', chemin, '::' + e[1])
            elif k == 'h':
                _mt('mattrib', '-i', chemin, '+h', '::' + e[1])
            elif k == 'r':
                _mt('mattrib', '-i', chemin, '+r', '::' + e[1])
            elif k == 'del':
                _mt('mdel', '-i', chemin, '::' + e[1])
            else:
                raise ValueError(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return chemin


# ---------------------------------------------------------------- relecture avec mtools
def mdir(img, dossier=''):
    """La liste des entrées de `dossier` (mdir -a), dans l'ordre du répertoire, sans « . » ni « .. » : [(nom 'NOM.EXT', est_dossier, taille)]. Le nom est le nom 8.3."""
    t = _mt('mdir', '-a', '-i', img, '::' + dossier).decode('latin-1')
    out = []
    for l in t.split('\n'):
        if not re.match(r'^[^\s ][^ ]{0,7} +[^ ]{0,3} +(<DIR>|\d+) ', l + ' ') and not re.match(r'^\.', l):
            continue
        base, ext = l[0:8].strip(), l[9:12].strip()
        rest = l[12:].split()
        if not rest or base in ('.', '..'):
            continue
        if rest[0] == '<DIR>':
            out.append((base + ('.' + ext if ext else ''), True, 0))
        elif rest[0].isdigit():
            out.append((base + ('.' + ext if ext else ''), False, int(rest[0])))
    return out


def libre_mdir(img):
    """Les octets libres que dit mdir."""
    t = _mt('mdir', '-i', img, '::').decode('latin-1')
    m = re.search(r'([\d  ,.]+) bytes free', t)
    return int(re.sub(r'\D', '', m.group(1)))


def mtype(img, chemin):
    """Les octets du fichier (mtype sans -t : tels quels) ; None si le fichier n'existe pas."""
    r = _run(['mtype', '-i', img, '::' + chemin])
    return None if r.returncode else r.stdout


def geometrie(img):
    """minfo : secteurs par cluster, réservés, nombre de FAT, secteurs par FAT, secteurs en tout, cluster de la racine, secteur FSInfo ; et les calculs qui en viennent."""
    t = _mt('minfo', '-i', img, '::').decode('latin-1')

    def v(motif):
        m = re.search(motif, t)
        return int(m.group(1)) if m else 0
    g = dict(spc=v(r'cluster size: (\d+) sectors'), reserves=v(r'reserved \(boot\) sectors: (\d+)'), nfat=v(r'fats: (\d+)'), fatlen=v(r'Big fatlen=(\d+)'),
             total=v(r'big size: (\d+) sectors') or v(r'small size: (\d+) sectors'), racine=v(r'rootCluster=(\d+)'), fsinfo=v(r'infoSector location=(\d+)'))
    donnees = g['total'] - g['reserves'] - g['nfat'] * g['fatlen']
    g['clusters'] = donnees // g['spc']
    g['ko_total'] = g['clusters'] * g['spc'] // 2          # la zone de données, en Ko
    return g


def _fat(d, g, n):
    o = (g['reserves'] + n * g['fatlen']) * 512
    return d[o:o + g['fatlen'] * 512]


def fat_info(img):
    """Relu en Python : (nombre de clusters libres d'après la FAT 1, les deux FAT sont égales, (free_count, next_free) de FSInfo)."""
    g = geometrie(img)
    d = open(img, 'rb').read()
    f1, f2 = _fat(d, g, 0), _fat(d, g, 1)
    libres = sum(1 for i in range(2, g['clusters'] + 2) if struct.unpack_from('<I', f1, 4 * i)[0] & 0x0FFFFFFF == 0)
    o = g['fsinfo'] * 512
    sig = struct.unpack_from('<III', d, o + 0)[0:1] + struct.unpack_from('<I', d, o + 484)[0:1]
    fsi = struct.unpack_from('<II', d, o + 488)
    return libres, f1 == f2, fsi, sig


def fsck(img):
    """fsck.fat -n : (code, texte). Code 0 = rien à dire."""
    r = _run(['fsck.fat', '-n', img])
    return r.returncode, (r.stdout + r.stderr).decode('latin-1')


def fsinfo_juste(img):
    """FSInfo : 0xFFFFFFFF (inconnu, permis) ou le vrai nombre de clusters libres. Rend (ok, texte)."""
    libres, egales, (fc, nf), sig = fat_info(img)
    if fc == 0xFFFFFFFF or fc == libres:
        return True, 'free count = %s (vrai : %d)' % ('0xFFFFFFFF' if fc == 0xFFFFFFFF else fc, libres)
    return False, 'free count = %d, vrai nombre de clusters libres = %d' % (fc, libres)


def equ(asm_path):
    """Les .equ d'un fichier d'assembleur d'IM-1 : {nom: valeur}."""
    out = {}
    for l in open(asm_path, encoding='latin-1'):
        m = re.match(r'\s*\.equ\s+(\w+)\s*,\s*(0x[0-9A-Fa-f]+|\d+)', l)
        if m:
            out[m.group(1)] = int(m.group(2), 0)
    return out


if __name__ == '__main__':
    os.makedirs(BUILD, exist_ok=True)
    ch = creer(os.path.join(BUILD, 'essai8.img'), [('f', 'A.TXT', b'abc\n'), ('d', 'SOUS'), ('f', 'BIG.BIN', donnees_motif(70000)), ('f', 'Long name file.txt', b'x'), ('h', 'A.TXT')])
    print(mdir(ch))
    print('libre', libre_mdir(ch), geometrie(ch), fat_info(ch), fsck(ch)[0])
    os.remove(ch)
