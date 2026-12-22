#!/usr/bin/env python3
"""test_mac.py : trois_d sur le Mac (clang) contre un calcul en flottants (rapport 07 v0.2) : sinus et cosinus, tourner, composer (exacts), voir et dessiner (commandes envoyées au noyau, stubs du Mac).

    python3 test_mac.py [--faux]        (--faux : ma propre bibliothèque tests/3d/faux, pour essayer le banc ; sinon lib/trois_d.h)

La projection d'un cube sur l'écran est testée dans l'émulateur (scenarios3d.py)."""
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import ref3d as R   # noqa: E402

IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else '  -> ' + str(det))
    if not ok:
        bad.append(nom)


def note(t):
    print('NOTE ', t)


def main():
    faux = '--faux' in sys.argv
    inc = os.path.join(ICI, 'faux') if faux else os.path.join(IRCH, 'lib')
    if not os.path.exists(os.path.join(inc, 'trois_d.h')):
        print('lib/trois_d.h n\'existe pas encore : rien à tester (essayer --faux)')
        return 2
    exe = os.path.join(ICI, 'sortie', 'mac_test' + ('_faux' if faux else ''))
    os.makedirs(os.path.dirname(exe), exist_ok=True)
    cmd = ['clang', '-std=gnu99', '-w', '-I', inc, '-I', os.path.join(IRCH, 'lib'), '-o', exe, os.path.join(ICI, 'mac_test.c')]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        check('clang compile mac_test.c avec ' + inc, False, r.stderr[:600])
        return 1
    check('clang compile mac_test.c avec ' + inc, True)
    sortie = subprocess.run([exe], capture_output=True, text=True, timeout=60).stdout.split('\n')
    S, T, C, CA, CB = [], [], [], [], []
    D = []                                   # chaque dessin : dict(angles, pos, cam, cmds, ret)
    for l in sortie:
        w = l.split()
        if not w:
            continue
        v = [int(x) for x in w[1:]]
        if w[0] in ('S', 'T', 'C', 'CA', 'CB'):
            {'S': S, 'T': T, 'C': C, 'CA': CA, 'CB': CB}[w[0]].append(v)
        elif w[0] == 'D':
            D.append(dict(id=v[0], args=v[1:], cmds=[], ret=None))
        elif w[0] == 'R':
            D[-1]['ret'] = v[0]
        elif w[0] in ('V', 'M', 'P', 'L'):
            D[-1]['cmds'].append((w[0], v))
    # ---- sinus / cosinus : EXACTS (table de 256 valeurs arrondies au plus proche, §1)
    mauvais = [(a, s, c) for a, s, c in S if s != R.sin_q14(a) or c != R.cos_q14(a)]
    check('sinus et cosinus de −300 à 599 : exacts (table de 256 valeurs arrondies au plus proche) (écarts : %d)' % len(mauvais), not mauvais, mauvais[:3])
    d = {a: (s, c) for a, s, c in S}
    check('sinus(0) = 0, sinus(64) = 16384, sinus(128) = 0, sinus(192) = −16384 ; cosinus(0) = 16384, cosinus(64) = 0', d[0] == (0, 16384) and d[64] == (16384, 0) and d[128] == (0, -16384) and d[192] == (-16384, 0), str([d[0], d[64], d[128], d[192]]))
    check('sinus et cosinus sont périodiques sur 256 (a, a+256, a−256 donnent la même valeur)', all(d[a] == d[a + 256] for a in range(-300, 344)))
    # ---- tourner : EXACT = Rz·(Ry·Rx) avec la règle de produit
    mauvais = [t for t in T if t[3:] != R.tourner_q(*t[:3])]
    check('tourner : m9 = Rz·(Ry·Rx) exactement (Q14, produits (Σ + 8192) >> 14) sur %d jeux d\'angles (écarts : %d)' % (len(T), len(mauvais)), not mauvais, mauvais[:2])
    res = max(R.ecart(t[3:], R.rot(*t[:3])) for t in T)
    check('tourner : écart au calcul en flottants ≤ 8 en Q14 (rapport 07 §5) : pire %.1f' % res, res <= 8, res)
    check('tourner(0, 0, 0) = identité exacte', T[0][3:] == [16384, 0, 0, 0, 16384, 0, 0, 0, 16384], T[0])
    # ---- composer : EXACT, et m9 peut être a9 ou b9
    rot_q = {tuple(t[:3]): t[3:] for t in T}
    mauvais = [c for c in C if c[2:] != R.i3(rot_q[tuple(TRI[c[0]])], rot_q[tuple(TRI[c[1]])])]
    check('composer : m9 = a9·b9 exactement (règle de produit du contrat) sur %d paires (écarts : %d)' % (len(C), len(mauvais)), not mauvais, mauvais[:1])
    check('composer(m, m, b) : m9 = a9, même résultat que composer(r, a, b)', all(ca[2:] == c[2:] for ca, c in zip(CA, C)), '')
    check('composer(m, a, m) : m9 = b9, même résultat que composer(r, a, b)', all(cb[2:] == c[2:] for cb, c in zip(CB, C)), '')
    # ---- voir et dessiner : les commandes envoyées au noyau
    cams = [[0, 0, -600, 0, 0], [200, 100, -700, 10, 5], [-300, 50, -500, 250, 3], [0, -200, -900, 0, 8], [100, 0, -600, 20, 250], [-50, 40, 300, 128, -20]]
    mauvais_v, mauvais_m, mauvais_p, mauvais_l, mauvais_r = [], [], [], [], []
    for dd in D:
        k = dd['id']
        if k > 5:
            continue
        ax, ay, az, px, py, pz, cap, site, foc = dd['args']
        cm = cams[k] if k < len(cams) else None
        cmds = dd['cmds']
        kinds = ''.join(c[0] for c in cmds)
        v = [c for c in cmds if c[0] == 'V']
        if v != [('V', [3 + k, 150 + k, 140 + k, 400])]:
            mauvais_v.append((k, v))
        mt, tt = R.dessiner_q(R.tourner_q(ax, ay, az), (px, py, pz), cm)
        mm = [c for c in cmds if c[0] == 'M']
        if mm != [('M', mt + tt)]:
            mauvais_m.append((k, mm[:1], mt + tt))
        pp = [c[1] for c in cmds if c[0] == 'P']
        if pp != [[i, R.CUBE_S[3 * i], R.CUBE_S[3 * i + 1], R.CUBE_S[3 * i + 2], 65535] for i in range(8)]:
            mauvais_p.append((k, pp[:2]))
        ll = [tuple(c[1]) for c in cmds if c[0] == 'L']
        if ll != R.lineV_attendus(R.CUBE_A):
            mauvais_l.append((k, ll))
        if dd['ret'] != 0:
            mauvais_r.append((k, dd['ret']))
        if not (kinds.startswith('M') or kinds.startswith('VM')):
            mauvais_m.append((k, 'ordre', kinds))
        if kinds.replace('V', '', 1) != 'M' + 'P' * 8 + 'L' * 8:
            mauvais_l.append((k, 'ordre', kinds))
    check('voir(f, &cam) envoie sommets(f, cx, cy, focale) (la caméra a un centre : cx, cy)', not mauvais_v, mauvais_v[:2])
    check('dessiner : SET_MATRIX = V·m9 et t = V·(objet − caméra), exacts, pour 6 caméras (V = Rx(site)·Ry(−cap)) (écarts : %d)' % len(mauvais_m), not mauvais_m, mauvais_m[:2])
    check('dessiner : 8 sommets du cube (indices 0 à 7, coordonnées, couleur) dans l\'ordre', not mauvais_p, mauvais_p[:2])
    check('dessiner : les 12 arêtes du cube partent en 8 LINE_V exactement comme le contrat §1.3 (a,b,c pour deux de suite, a,b,b pour une seule)', not mauvais_l, mauvais_l[:2])
    check('dessiner rend 0 (objet de 8 sommets)', not mauvais_r, mauvais_r)
    d10 = [dd for dd in D if dd['id'] == 10]
    if d10:
        ll = [tuple(c[1]) for c in d10[0]['cmds'] if c[0] == 'L']
        att = R.lineV_attendus(R.CHAINE_A)
        check('arêtes qui ne se suivent pas toutes : (0,1)(1,2)(2,3)(0,2)(3,1) → %s' % att, ll == att, ll)
    d11 = [dd for dd in D if dd['id'] == 11]
    if d11:
        check('dessiner rend −1 pour un objet de plus de 256 sommets (300), sans rien envoyer de faux', d11[0]['ret'] == -1, d11[0]['ret'])
        note('dessiner(n = 300) a envoyé %d commandes au noyau (le contrat dit seulement qu\'il rend −1)' % len(d11[0]['cmds']))
    print('\n== bilan : %d échec(s)' % len(bad))
    return 1 if bad else 0


TRI = [[0, 0, 0], [64, 0, 0], [0, 64, 0], [0, 0, 64], [32, 0, 0], [0, 32, 0], [0, 0, 32], [10, 20, 30], [37, 200, 91], [255, 1, 128], [128, 128, 128], [-20, 15, 7], [300, -77, 513], [1, 2, 3], [200, 100, 50]]

if __name__ == '__main__':
    sys.exit(main())
