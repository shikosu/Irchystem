#!/usr/bin/env python3
"""bancs_par.py : lance les bancs du noyau, des applications et de la 3D en parallèle, un scénario par travail.

    python3 outils/bancs_par.py [-j 4] [--suites os,files,plus,apps,3d,term,shell,jeux,menus,fichiers,musique,edit,images,debug,imv3] [--journal DOSSIER] [DEBUT_DE_NOM ...]

Les bancs écrivent dans des dossiers gen/ : chaque travailleur a donc sa propre copie de l'arbre, avec son build/. Il faut avoir fait
« sh outils/faire.sh » et « sh os/faire.sh » avant. IM1_CARTE et IM1_DIR passent aux bancs tels quels.
Un scénario réussit si son programme rend 0, s'il écrit au moins une ligne OK, et aucune ligne ECHEC. Rend 0 si tous réussissent."""
import argparse
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = ['--noyau', 'build/os/IRCHYS.IMX']
A = ['--apps', 'build/os']
SUITES = {'os': ['tests/os/scenarios.py'] + N, 'files': ['tests/os/scenarios_files.py'] + N,
          'plus': ['tests/os/scenarios_plus.py'] + N, 'apps': ['tests/apps/scenarios6.py'] + N + A, '3d': ['tests/3d/scenarios3d.py'] + N + A,
          'term': ['tests/terminal/scenarios8.py'] + N, 'shell': ['tests/terminal/scenarios_shell.py'] + N + A,
          'jeux': ['tests/apps/scenarios_jeux.py'] + N + A, 'menus': ['tests/os/scenarios_menus.py'] + N,
          'fichiers': ['tests/apps/scenarios_fichiers.py'] + N + A,
          'musique': ['tests/apps/scenarios_musique.py'] + N + A,
          'edit': ['tests/apps/scenarios_edit.py'] + N + A,
          'debug': ['tests/apps/scenarios_debug.py'] + N + A,
          'images': ['tests/apps/scenarios_images.py'] + N + A,
          'imv3': ['tests/video/bancs_imv3.py'] + N + A}


def noms(s):
    if s == 'term':                                  # (cette suite n'a pas --liste : un travail par groupe)
        return ['S80', 'S81']
    r = subprocess.run([sys.executable] + SUITES[s] + ['--liste'], cwd=ICI, capture_output=True, text=True)
    if r.returncode:
        sys.exit('--liste de %s :\n%s' % (s, r.stdout + r.stderr))
    return [l.split()[0] for l in r.stdout.splitlines() if l[:1] in ('S', 'F', 'P', 'E', 'R', 'H', 'J', 'M', 'G', 'Z', 'K', 'D', 'I', 'T', 'Y', 'B', 'W')]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('-j', type=int, default=os.cpu_count() or 2)
    ap.add_argument('--suites', default='os,files,plus,apps,3d,term,shell,jeux,menus,fichiers,musique,edit,images,debug,imv3')
    ap.add_argument('--journal', default=None)
    ap.add_argument('--delai', type=int, default=1500, help='secondes au plus par scénario')
    ap.add_argument('debuts', nargs='*')
    a = ap.parse_args()
    q, res, verrou = queue.Queue(), [], threading.Lock()
    for s in a.suites.split(','):
        for n in noms(s):
            if not a.debuts or n.startswith(tuple(a.debuts)):
                q.put((s, n))
    if q.empty():
        sys.exit('aucun scénario ne correspond')
    base = tempfile.mkdtemp(prefix='bancs_')
    jour = os.path.abspath(a.journal or os.path.join(ICI, 'build', 'bancs'))
    os.makedirs(jour, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    for v in ('IM-1',):                              # la maquette lit ../IM-1/font_ref.hex à côté du dépôt
        src = os.path.join(os.path.dirname(ICI), v)
        if os.path.exists(src):
            os.symlink(os.path.realpath(src), os.path.join(base, v))

    def travail(k):
        d = os.path.join(base, 'w%d' % k)
        shutil.copytree(ICI, d, symlinks=True, ignore=shutil.ignore_patterns('.git', 'bancs'))
        while True:
            try:
                s, n = q.get_nowait()
            except queue.Empty:
                return
            t = time.time()
            try:
                r = subprocess.run([sys.executable] + SUITES[s] + [n], cwd=d, env=env, capture_output=True, text=True, timeout=a.delai)
                code, txt = r.returncode, r.stdout + r.stderr
            except subprocess.TimeoutExpired:
                code, txt = 'délai', ''
            open(os.path.join(jour, '%s_%s.txt' % (s, n)), 'w').write(txt)
            l = [x.strip() for x in txt.splitlines()]
            ok, ko = sum(x.startswith('OK') for x in l), sum(x.startswith('ECHEC') for x in l)
            bon = code == 0 and ko == 0 and ok > 0
            with verrou:
                res.append((s, n, ok, ko, bon))
                print('%-5s %-32s %4d OK %3d ECHEC  code %s  %.0f s%s' % (s, n, ok, ko, code, time.time() - t, '' if bon else '   <<<'), flush=True)

    ts = [threading.Thread(target=travail, args=(k,)) for k in range(a.j)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    shutil.rmtree(base)
    mal = [r[1] for r in res if not r[4]]
    for s in a.suites.split(','):
        print('%s : %d vérifications justes, %d échecs' % (s, sum(r[2] for r in res if r[0] == s), sum(r[3] for r in res if r[0] == s)))
    print('%d scénarios, ratés : %s' % (len(res), ', '.join(mal) or 'aucun'))
    return 1 if mal or not res else 0


if __name__ == '__main__':
    sys.exit(main())
