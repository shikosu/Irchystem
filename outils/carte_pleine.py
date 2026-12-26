#!/usr/bin/env python3
"""carte_pleine.py : l'essai « carte pleine » sur la vraie microSD (rapports/fiche_essai_phase4.md, §5), côté Mac.

  python3 outils/carte_pleine.py sauve    copie toute la carte dans ~/Documents/IM1_sauvegarde_DATE, puis compare chaque fichier
  python3 outils/carte_pleine.py remplit  écrit les fichiers d'essai, puis PLEIN1.BIN, PLEIN2.BIN... jusqu'à ne laisser que 5 clusters
  python3 outils/carte_pleine.py verifie  après l'essai : fichiers intacts ? système de fichiers propre ?
  python3 outils/carte_pleine.py nettoie  efface les fichiers de l'essai, et eux seuls

Un argument de plus donne le volume (défaut : /Volumes/IM1). Rien n'est formaté, rien n'est remplacé : « remplit » refuse de partir si l'un de ses
noms est déjà sur la carte. Un fichier FAT32 fait moins de 4 Go : d'où plusieurs PLEINn.BIN."""
import errno, filecmp, hashlib, json, os, plistlib, re, shutil, subprocess, sys, time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTE = os.path.join(RACINE, 'build', 'carte_pleine.json')      # ce que « remplit » a écrit : « verifie » et « nettoie » le relisent
LIBRES, N_OLD, N_SRC = 5, 2, 10                                # en clusters
PART = 4000 << 20                                              # la taille d'un PLEINn.BIN, au plus
A_NOUS = re.compile(r'(OLD|SRC|PETIT|MOT|NEUF|OK\d+)\.TXT|PLEIN\d+\.BIN', re.I)
CACHES = {'.Spotlight-V100', '.fseventsd', '.Trashes', '.TemporaryItems', '.DS_Store'}


def fin(m):
    sys.exit('ARRÊT : ' + m)


def volume(v):
    if not os.path.ismount(v):
        fin("%s n'est pas là. Mets la microSD dans le Mac, et regarde son nom avec « ls /Volumes »." % v)
    i = plistlib.loads(subprocess.run(['diskutil', 'info', '-plist', v], capture_output=True, check=True).stdout)
    if i.get('Internal') and not i.get('RemovableMedia'):
        fin("%s est un disque interne du Mac." % v)
    if 'FAT32' not in i.get('FilesystemName', '') + i.get('FilesystemUserVisibleName', ''):
        fin("%s n'est pas en FAT32." % v)


def place(v):
    """(taille d'un cluster, clusters libres, clusters en tout)"""
    s = os.statvfs(v)
    return s.f_frsize, s.f_bavail, s.f_blocks


def ouverts(v):
    return sorted(n for n in os.listdir(v) if A_NOUS.fullmatch(n))


def somme(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def lignes(t, n):
    b = (t + '\n').encode()
    return (b * (n // len(b) + 1))[:n - 1] + b'\n'


def sauve(v):
    but = os.path.expanduser('~/Documents/IM1_sauvegarde_' + time.strftime('%Y-%m-%d_%Hh%M'))
    if ouverts(v):
        fin("des fichiers de l'essai sont sur la carte (%s) : lance « nettoie » avant." % ', '.join(ouverts(v)))
    c, l, t = place(v)
    if (t - l) * c > shutil.disk_usage(os.path.expanduser('~')).free * 0.9:
        fin("pas assez de place sur le Mac.")
    print('Copie de %.0f Mo dans %s ...' % ((t - l) * c / 1e6, but), flush=True)
    shutil.copytree(v, but, ignore=lambda d, noms: [n for n in noms if n in CACHES or n.startswith('._')])
    n = 0
    for d, _, fs in os.walk(but):
        for f in fs:
            p = os.path.join(d, f)
            if not filecmp.cmp(p, os.path.join(v, os.path.relpath(p, but)), shallow=False):
                fin('%s est différent de la carte.' % p)
            n += 1
    print('OK : %d fichiers copiés et identiques.' % n)


def remplit(v):
    if ouverts(v):
        fin("déjà sur la carte : %s. Rien n'a été écrit." % ', '.join(ouverts(v)))
    c, l, t = place(v)
    if l < 40:
        fin("il ne reste que %d clusters libres : la carte est déjà presque pleine." % l)
    print('Cluster : %d octets ; %.1f Go libres sur %.1f Go.' % (c, l * c / 1e9, t * c / 1e9))
    faits = {'OLD.TXT': lignes('ligne de OLD.TXT', N_OLD * c), 'SRC.TXT': lignes('ligne de SRC.TXT', N_SRC * c),
             'PETIT.TXT': lignes('petit', c // 2), 'MOT.TXT': lignes('un mot', 35)}
    note = {'cluster': c, 'fichiers': {n: hashlib.sha256(b).hexdigest() for n, b in faits.items()}}
    os.makedirs(os.path.dirname(NOTE), exist_ok=True)
    with open(NOTE, 'w') as f:
        json.dump(note, f, indent=1)
    for n, b in faits.items():
        with open(os.path.join(v, n), 'wb') as f:
            f.write(b)
            os.fsync(f.fileno())
    total, debut, dit, k, ecrits = (place(v)[1] - LIBRES) * c, time.time(), 0, 0, 0
    bloc = bytes(max(c, 1 << 20) // c * c)
    while ecrits < total or place(v)[1] > LIBRES:          # le second test rattrape ce que macOS aurait rendu
        k += 1
        reste = min(PART // c, place(v)[1] - LIBRES) * c
        with open(os.path.join(v, 'PLEIN%d.BIN' % k), 'wb', buffering=0) as f:
            while reste > 0:
                try:
                    n = f.write(bloc[:min(len(bloc), reste)])
                except OSError as e:
                    if e.errno != errno.ENOSPC:
                        raise
                    break
                reste -= n
                ecrits += n
                if time.time() - dit > 5:
                    dit = time.time()
                    f.flush()
                    os.fsync(f.fileno())
                    d = ecrits / (time.time() - debut)
                    print('  %5.1f %%  %.1f Mo/s  encore %.0f min   ' % (100 * ecrits / total, d / 1e6, (total - ecrits) / d / 60), end='\r', flush=True)
            os.fsync(f.fileno())
        if place(v)[1] <= LIBRES:
            break
    print('\nFait en %.0f min : il reste %d clusters libres (%d Ko).' % ((time.time() - debut) / 60, place(v)[1], place(v)[1] * c // 1024))
    print('OLD.TXT : %d octets. SRC.TXT : %d octets. MOT.TXT : 35 octets.' % (N_OLD * c, N_SRC * c))
    print('Maintenant : diskutil eject %s' % v)


def lit_note():
    if not os.path.exists(NOTE):
        fin("« remplit » n'a pas été lancé depuis ce dossier.")
    with open(NOTE) as f:
        return json.load(f)


def verifie(v):
    note, bon = lit_note(), True
    s = note['fichiers']

    def dit(ok, m):
        nonlocal bon
        bon = bon and ok
        print(('OK     ' if ok else 'RATÉ   ') + m)
    for n in ('OLD.TXT', 'SRC.TXT', 'PETIT.TXT', 'MOT.TXT'):
        p = os.path.join(v, n)
        dit(os.path.exists(p) and somme(p) == s[n], n + ' est intact, octet pour octet')
    dit(not os.path.exists(os.path.join(v, 'NEUF.TXT')), "NEUF.TXT n'existe pas")
    for n in ouverts(v):
        if n.upper().startswith('OK'):
            dit(somme(os.path.join(v, n)) in (s['PETIT.TXT'], s['MOT.TXT']), n + ' est une copie complète')
    print('Clusters libres : %d' % place(v)[1])
    r = subprocess.run(['diskutil', 'verifyVolume', v], capture_output=True, text=True)
    t = r.stdout + r.stderr
    print(t)
    dit(r.returncode == 0 and 'exit code is 0' in t and not re.search(r'orphan(ed)? cluster|lost cluster|[1-9]\d* unreferenced', t.replace('Checking for Orphan Clusters', ''), re.I),
        'système de fichiers propre, aucun cluster perdu')
    print('\n' + ('TOUT EST BON.' if bon else "QUELQUE CHOSE NE VA PAS : n'écris plus rien sur la carte, et envoie tout ce texte à Claude."))
    return 0 if bon else 1


def nettoie(v):
    lit_note()
    for n in ouverts(v):
        os.remove(os.path.join(v, n))
        print('effacé :', n)
    c, l, t = place(v)
    print('%.1f Go libres sur %.1f Go.' % (l * c / 1e9, t * c / 1e9))


if __name__ == '__main__':
    quoi = {'sauve': sauve, 'remplit': remplit, 'verifie': verifie, 'nettoie': nettoie}
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in quoi:
        sys.exit(__doc__)
    ou = sys.argv[2] if len(sys.argv) == 3 else '/Volumes/IM1'
    volume(ou)
    sys.exit(quoi[sys.argv[1]](ou))
