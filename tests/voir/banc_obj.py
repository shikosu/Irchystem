#!/usr/bin/env python3
"""banc_obj.py : banc des .OBJ dans VOIR.IRX (rapport 27 §6). L'image attendue vient du .V3D que v3d.py fait du même .OBJ sur le Mac ; banc_voir.py
la dessine avec sa propre projection.

    python banc_obj.py [groupe ...]        groupes : image nombres faces textes refus limites abandon noms memoire temps"""
import math
import random
import sys
import traceback

import banc_voir as V
from banc_voir import BAS, ECHAP, ENTREE, DROITE, HAUT, R, SORTIE, Ecran, compare, ecris, ok

import numpy as np

LOW = R + '/build/exemples/modele_3D/lowpoly/'
NOMS = ['vert', 'gris', 'rouge', 'bleu', 'jaune', 'orange', 'peau']
TEINTES = np.array([(154, 225, 164), (215, 215, 219), (235, 118, 118), (123, 174, 245), (245, 235, 113), (245, 174, 82), (234, 199, 186)])
EL = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 3), (0, 3)]


def attend_fin(e, n=1500):
    """la lecture est finie : l'objet, ou un refus ; rend le bandeau et le temps en secondes"""
    for k in range(n):
        s = e.bandeau()
        if s and not s.startswith('Lecture de'):
            e.b.images(4)
            return s, k * 4 / 60
        e.b.images(4)
    return e.bandeau(), 999


def ouvre(e, i):
    if not e.noms():
        e.tape('o')
    e.touche(*[HAUT] * 12, *[BAS] * i)
    e.b.touche(ENTREE)
    return attend_fin(e)


def serie(nom, objets, vues=((236, 8),), attente=0):
    """chaque objet (nom, texte) : ouvert en .OBJ, comparé au .V3D du Mac"""
    objets = sorted(objets)
    for d in range(0, len(objets), 10):
        g = objets[d:d + 10]
        f = {}
        for n, t in g:
            open(SORTIE + '/' + n + '.obj', 'w', newline='').write(t)
            f[n + '.OBJ'] = SORTIE + '/' + n + '.obj'
        e = Ecran(nom + str(d), f)
        e.va(600, 470)
        for i, (n, t) in enumerate(g):
            r, s = V.v3d(SORTIE + '/' + n + '.obj', n + '.V3D')
            assert r == 0, s
            b, _ = ouvre(e, i)
            if not ok('%s s\'ouvre, %d triangles' % (n, len(V.decode(n + '.V3D')[1])), b.startswith('%s.OBJ   %d triangles' % (n, len(V.decode(n + '.V3D')[1]))), b):
                continue
            cap, site = 236, 8
            for c, s in vues:
                k, u = (c - cap) % 256 // 8, (s - site) // 8
                e.touche(*[DROITE] * k, *[BAS if u > 0 else HAUT] * abs(u))
                cap, site = c, s
                e.b.images(attente)
                compare(e, '%s cap %d site %d' % (n, c, s), n + '.V3D', c, s)


VUES = [((236 + 32 * k) % 256, (8, 24, 40, 24, 8, -8, -24, -40)[k]) for k in range(8)]


def vers_obj(v3d, melange=False):
    """un .V3D -> le texte d'un .OBJ aux couleurs du modeleur"""
    t, T, Q = V.decode(v3d)
    q = Q[:, 0]
    c = np.stack([(q >> 11) * 8, (q >> 5 & 63) * 4, (q & 31) * 8], -1)
    m = ((c[:, None] - TEINTES) ** 2).sum(-1).argmin(1)
    u, i = np.unique((T * [1, 1, -1]).reshape(-1, 3), axis=0, return_inverse=True)
    F = i.reshape(-1, 3) + 1
    o = np.argsort(m, kind='stable')
    if melange:
        o = np.random.default_rng(1).permutation(o)
    L, k = ['v %.6f %.6f %.6f' % tuple(p * .0001) for p in u], -1
    for j in o:
        if m[j] != k:
            k = m[j]
            L.append('usemtl ' + NOMS[k])
        L.append('f %d %d %d' % tuple(F[j]))
    return '\n'.join(L) + '\n'


def g_image():
    V.prepare()
    serie('i', [('CUBE', V.CUBE), ('PIECE', open(R + '/build/modele/PIECE.OBJ').read()), ('PERSOD', open(LOW + 'PERSO_D.OBJ').read()), ('PERSOD6', open(LOW + 'PERSO_D6.OBJ').read()),
                ('GROS', vers_obj('PERSO.V3D')), ('DESORDRE', vers_obj('PERSO.V3D', True))], VUES)


def g_nombres():
    """le même objet, écrit de toutes les façons"""
    F = V.CUBE[V.CUBE.index('usemtl'):] + 'usemtl jaune\nf 9 10 11\n'
    P = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1), (0, 1, 0), (1.37, 2.05, .25), (0, 2.5, .8)]
    f = lambda e, g='%g %g %g', d=(0, 0, 0): ''.join('v ' + g % tuple(x * e + y for x, y in zip(p, d)) + '\n' for p in P) + F
    cas = [('MM', f(12.5, '%.1f %.1f %.1f')), ('METRES', f(.0125, '%.6f %.6f %.6f')), ('MICRO', f(1.25e-6, '%.12f %.12f %.12f')), ('GEANT', f(123456, '%.2f %.2f %.2f')), ('EXPO', f(3.1e-7, '%.7e %.7e %.7e')),
           ('EXPOG', f(2.2e17, '%.9E %.9E %.9E')), ('MINI', f(1e-30, '%.8e %.8e %.8e')), ('MAXI', f(1e30, '%.8e %.8e %.8e')), ('LONGS', f(1.23456789, '%.25f %.25f %.25f')), ('ZEROS', f(2, '%020.6f %020.6f %020.6f')),
           ('PLUS', f(2, '%+.3f %+.3f %+.3f')), ('LOIN', f(1, '%.4f %.4f %.4f', (1000, -2000, 500))), ('POINT', f(1, '%.4f %.4f %.4f').replace(' 0.', ' .').replace('-0.', '-.').replace('1.0000', '1.')),
           ('DECALE', f(1, '%.4f %.4f %.4f', (30, 30, 30))), ('PLAT', ''.join('v %g %g 0\n' % p for p in EL) + 'f 1 2 3 4 5 6\n'), ('SEUL', 'v 100 100 100\nv 101 100 100\nv 100 101 100\nv 999 999 999\nf 1 2 3\n')]
    serie('n', cas)


def g_faces():
    e = lambda g: ''.join(g % p + '\n' for p in EL)
    h = lambda n, r=lambda i: 1: ''.join('v %.5f %.5f 0\n' % (r(i) * math.cos(2 * math.pi * i / n), r(i) * math.sin(2 * math.pi * i / n)) for i in range(n)) + 'f ' + ' '.join(str(i + 1) for i in range(n)) + '\n'
    cas = [('XY', e('v %g %g 0') + 'f 1 2 3 4 5 6\n'), ('XYINV', e('v %g %g 0') + 'f 6 5 4 3 2 1\n'), ('YZ', e('v 0 %g %g') + 'f 1 2 3 4 5 6\n'), ('YZINV', e('v 0 %g %g') + 'f 6 5 4 3 2 1\n'),
           ('ZX', ''.join('v %g 0 %g\n' % (b, a) for a, b in EL) + 'f 1 2 3 4 5 6\n'), ('BIAIS', ''.join('v %g %g %g\n' % (a, b, a * .5 + b * .3) for a, b in EL) + 'f 1 2 3 4 5 6\n'),
           ('ROND64', h(64)), ('ETOILE', h(64, lambda i: 1 if i % 2 else .55)), ('FLECHE', 'v 0 0 0\nv 2 -1 0\nv 0 3 0\nv -2 -1 0\nf 1 2 3 4\n'), ('ALIGNE', 'v 0 0 0\nv 1 0 0\nv 2 0 0\nv 3 0 0\nv 3 2 0\nv 0 2 0\nf 1 2 3 4 5 6\n')]
    serie('f', cas, ((236, 8), (12, 24)))
    # beaucoup de triangles autour d'un même sommet, de trois couleurs : un sommet prend plusieurs places dans un paquet
    n = 200
    s = 'v 0 0 2\n' + ''.join('v %.4f %.4f %.4f\n' % (3 * math.cos(2 * math.pi * i / n), 3 * math.sin(2 * math.pi * i / n), .3 * math.sin(i / 3)) for i in range(n))
    s += ''.join('usemtl %s\nf 1 %d %d\n' % (NOMS[i % 3], i + 2, (i + 1) % n + 2) for i in range(n))
    # 700 triangles sur 6 sommets : la liste des triangles d'un paquet se remplit avant celle des sommets
    k = 'v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nv 1 1 1\nv 2 1 0\n' + 'f 1 2 3\nf 2 5 3\nf 1 4 2\nf 4 5 2\nf 2 6 5\nf 6 3 5\nf 1 3 4\n' * 100
    serie('g', [('PARASOL', s), ('REPETE', k)], ((236, 8), (12, 40)), 240)          # 100 couches : la carte met plusieurs images à les remplir


def g_textes():
    C = V.CUBE
    v, f = [l for l in C.split('\n') if l.startswith('v ')], C[C.index('usemtl'):]
    neg = '\n'.join(v) + '\n' + ''.join(l if l[0] == 'u' else 'f ' + ' '.join(str(int(x) - 9) for x in l.split()[1:]) + '\n' for l in f.splitlines(True))
    coins = lambda g: '\n'.join(v) + '\nvt 0 0\nvt 1 0\nvn 0 0 1\n' + ''.join(l if l[0] == 'u' else 'f ' + ' '.join(g % int(x) for x in l.split()[1:]) + '\n' for l in f.splitlines(True))
    melange, vus = '', 0                                     # chaque sommet juste avant la première face qui s'en sert, faces en numéros négatifs
    ordre = {}
    for l in f.splitlines():
        if l[0] == 'u':
            melange += l + '\n'
            continue
        for x in l.split()[1:]:
            if x not in ordre:
                ordre[x] = vus = vus + 1
                melange += v[int(x) - 1] + '\n'
        melange += 'f ' + ' '.join(str(ordre[x] - vus - 1) for x in l.split()[1:]) + '\n'
    bourre = lambda n: C + '#' * (n - len(C) - 1) + '\n'
    cas = [('NEGATIF', neg), ('AT', coins('%d/1')), ('ATN', coins('%d/2/1')), ('AN', coins('%d//1')), ('MELANGE', melange), ('CRLF', C.replace('\n', '\r\n')), ('SANSFIN', C.rstrip('\n')),
           ('TABS', C.replace(' ', '\t  ')), ('ESPACES', '\n\n  ' + C.replace('\n', '  \n\n   ')), ('COMMENT', '# bonjour\n' + C.replace('\n', ' # f 1 2 3\n')),
           ('BLENDER', '# Blender\nmtllib rien.mtl\no Cube\ng tout\n' + C.replace('usemtl rouge', 's off\nusemtl Rouge.001').replace('usemtl bleu', 'usemtl BLEU') + 'l 1 2\n'),
           ('INCONNU', C.replace('rouge', 'Material.001').replace('bleu', 'bleuet').replace('vert', 'vertclair')), ('SANSMTL', '\n'.join(v) + '\n' + ''.join(l for l in f.splitlines(True) if l[0] == 'f')),
           ('RVB', ''.join(l + ' 1.0 0.5 0.2\n' for l in v) + f), ('T512', bourre(512)), ('T1023', bourre(1023)), ('T1024', bourre(1024)), ('T1025', bourre(1025)),
           ('LIGNE', '# ' + 'x' * 5000 + '\n' + C)]
    serie('t', cas)


def g_refus():
    V.prepare()
    T = 'v 0 0 0\nv 1 0 0\nv 0 1 0\n'
    cas = [('AZERO', T + 'f 0 1 2\n', 'ligne 4 : sommet inconnu'), ('BGRAND', T + '\n# x\nf 1 2 4\n', 'ligne 6 : sommet inconnu'), ('CNEG', T + 'f -1 -2 -4\n', 'ligne 4 : sommet inconnu'),
           ('DAVANT', 'v 0 0 0\nf 1 2 3\nv 1 0 0\nv 0 1 0\n', 'ligne 2 : sommet inconnu'), ('EDEUX', T + 'f 1 2\n', 'ligne 4 : une face a de 3 à 64 coins'), ('FLETTRE', T + 'f 1 2 a\n', 'ligne 4 : nombre attendu'),
           ('GMOT', 'v 0 0 zut\n', 'ligne 1 : nombre attendu'), ('HMANQUE', 'v 0 0 0\r\nv 0 0\r\n', 'ligne 2 : nombre attendu'), ('IDEUXPT', 'v 0 0 1.2.3\n', 'ligne 1 : nombre attendu'), ('JEXPO', 'v 0 0 1e\n', 'ligne 1 : nombre attendu'),
           ('KGROS', 'v 0 0 1e99\n', 'ligne 1 : nombre trop grand'), ('LVIDE', '', 'aucune face'), ('MSOMM', T, 'aucune face'), ('NPOINT', 'v 5 5 5\nv 5 5 5\nv 5 5 5\nf 1 2 3\n', 'objet sans taille'),
           ('OENORME', T + 'f 1 2 99999999999\n', 'ligne 4 : sommet inconnu'), ('PBINAIRE', bytes(range(256)).decode('latin-1') * 8, 'aucune face'), ('QVIRG', 'v 0,5 1 2\n', 'ligne 1 : nombre attendu'),
           ('RTIRET', 'v - 1 2\n', 'ligne 1 : nombre attendu')]
    for d in (0, 9):
        g = cas[d:d + 9]
        e = Ecran('refus%d' % d, {'A.V3D': SORTIE + '/CUBE.V3D', **{n + '.OBJ': t.encode('latin-1') for n, t, _ in g}})
        e.va(600, 470)
        n0 = e.noms()
        ouvre(e, n0.index('A.V3D'))
        for n, t, texte in g:
            s, _ = ouvre(e, n0.index(n + '.OBJ'))
            ok('%s : %s' % (n, texte), s == n + '.OBJ ' + texte and e.noms() == n0, s)
            e.touche(ECHAP)
            compare(e, n + ' : l\'objet d\'avant est resté', 'CUBE.V3D', 236, 8)


def grille(ns, nt):
    """ns sommets en grille de 100 de large, nt triangles"""
    a = np.arange(ns)
    L = ['v %d %d %d' % (i % 100, i // 100, (i * 7) % 5) for i in a]
    k = 0
    for i in range(ns - 101):
        if i % 100 == 99:
            continue
        for t in ((i + 1, i + 2, i + 102), (i + 1, i + 102, i + 101)):
            if k < nt:
                L.append('f %d %d %d' % t)
                k += 1
    while k < nt:
        L.append('f 1 2 101')
        k += 1
    return '\n'.join(L) + '\n'


def g_limites():
    V.prepare()
    T = 'v 0 0 0\nv 1 0 0\nv 0 1 0\n'
    rng = random.Random(3)
    e = Ecran('limites', {'A.V3D': SORTIE + '/CUBE.V3D', 'B65.OBJ': (T + 'f ' + '1 2 3 ' * 21 + '1 2\n').encode(), 'C64.OBJ': (T + 'f ' + '1 2 3 ' * 21 + '1\n').encode(),
                          'S0.OBJ': grille(16000, 500).encode(), 'S1.OBJ': grille(16001, 500).encode(), 'T0.OBJ': grille(15600, 30000).encode(), 'T1.OBJ': grille(15600, 30001).encode(),
                          'W.OBJ': (grille(15000, 1) + ''.join('f %d %d %d\n' % tuple(rng.randrange(15000) + 1 for _ in range(3)) for _ in range(20000))).encode()})
    e.va(600, 470)
    n0 = e.noms()

    def cas(nom, texte, garde=True):
        ouvre(e, n0.index('A.V3D'))
        s, t = ouvre(e, n0.index(nom))
        ok('%s : %s (%.1f s)' % (nom, texte, t), s.startswith(nom + ' ' + texte), s)
        if 'triangles   100' not in texte:
            e.touche(ECHAP)
            if garde:
                compare(e, nom + ' : l\'objet d\'avant est resté', 'CUBE.V3D', 236, 8)
            else:
                ok(nom + ' : plus d\'objet, la liste reste', e.noms() == n0)
    cas('C64.OBJ', '  62 triangles   100 %')
    cas('B65.OBJ', 'ligne 4 : une face a de 3 à 64 coins')
    cas('S0.OBJ', '  500 triangles   100 %')
    cas('S1.OBJ', 'ligne 16001 : plus de 16 000 sommets')
    cas('T0.OBJ', '  30000 triangles   100 %')
    ecris('t0.obj', grille(15600, 30000))
    r, s = V.v3d(SORTIE + '/t0.obj', 'T0.V3D')
    assert r == 0, s
    compare(e, 'T0 : 30 000 triangles', 'T0.V3D', 236, 8)
    cas('T1.OBJ', 'ligne 45601 : plus de 30 000 triangles')
    cas('W.OBJ', 'trop gros pour la carte graphique', False)


def g_abandon():
    V.prepare()
    e = Ecran('abandon', {'A.V3D': SORTIE + '/CUBE.V3D', 'G.OBJ': vers_obj('ORIGINE.V3D').encode()})
    e.va(600, 470)
    n0 = e.noms()
    for passe, attente in ((1, 60), (2, 460)):
        ouvre(e, 0)
        e.tape('o')
        e.touche(BAS)
        e.b.touche(ENTREE)
        e.b.images(attente)
        s = e.bandeau()
        p = int(s.split(' %')[0].split()[-1]) if '%' in s else -1
        ok('passe %d : avancement %d %%' % (passe, p), s.startswith('Lecture de G.OBJ : ') and (p < 50) == (passe == 1), s)
        x, y = e.p
        e.b.bouger(-300, -200)
        e.b.images(6)
        e.p = [x - 300, y - 200]
        z = np.asarray(e.b.ecran565()).astype(int)
        ok('passe %d : le pointeur suit la souris' % passe, len(np.unique(z[y - 200:y - 186, x - 300:x - 290])) > 1)
        e.b.touche(ECHAP)
        s, t = attend_fin(e, 30)
        ok('passe %d : Échap abandonne en %.1f s' % (passe, t), s == 'G.OBJ lecture abandonnée' and t < .5 and e.noms() == n0, s)
        e.touche(ECHAP)
        if passe == 1:
            e.va(600, 470)
            compare(e, 'passe 1 : l\'objet d\'avant est resté', 'CUBE.V3D', 236, 8)
        else:
            ok('passe 2 : plus d\'objet, la liste reste', e.noms() == n0)
    # le bureau ne se fige jamais plus de quelques images : le bandeau change, ou le pointeur suit
    e.touche(*[HAUT] * 3, BAS)
    e.b.touche(ENTREE)
    pire = n = 0
    x, VBAS = 0, 500
    while n < 1100 and (n < 60 or e.bandeau().startswith('Lecture')):
        x = 1 - x
        a = np.asarray(e.b.ecran565()).astype(int)[:VBAS]
        e.b.cpu.souris(100 if x else -100, 0, 0)
        k = 0
        while k < 60:
            e.b.images(1)
            k += 1
            if (np.asarray(e.b.ecran565()).astype(int)[:VBAS] != a).any():          # sans le bandeau, qui change tout seul
                break
        pire = max(pire, k)
        n += k + 2
    ok('pendant toute la lecture, l\'écran suit la souris en %d images au plus' % pire, pire <= 8, n)
    attend_fin(e)
    e.tape('o')
    s, _ = ouvre(e, 0)
    ok('un autre objet s\'ouvre ensuite', s.startswith('A.V3D   12'), s)


def g_noms():
    c = SORTIE + '/CUBE.V3D'
    V.prepare()
    o = ecris('tri.obj', 'v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n')
    for cmd, texte in (('voir deux', 'DEUX.V3D   12'), ('voir deux.obj', 'DEUX.OBJ   1 '), ('voir seul', 'SEUL.OBJ   1 '), ('voir /seul', '/SEUL.OBJ   1 '), ('voir rien', 'RIEN introuvable, ni en .V3D ni en .OBJ'),
                       ('voir rien.obj', 'RIEN.OBJ introuvable'), ('voir seul.v3d', 'SEUL.V3D introuvable')):
        e = V.terminal('noms', {'DEUX.V3D': c, 'DEUX.OBJ': o, 'SEUL.OBJ': o})
        e.tape(cmd + '\n', 40)
        s, _ = attend_fin(e, 60)
        ok(cmd, s.startswith(texte), s)
    e = Ecran('noms', {'B.OBJ': o, 'A.V3D': c, 'C.V3D': c, 'A.OBJ': o, 'LISEZ.TXT': b'x', 'D.OBJX'[:5]: o})
    ok('la liste mêle les deux, triée', e.noms() == ['A.OBJ', 'A.V3D', 'B.OBJ', 'C.V3D', 'D.OBJ'], e.noms())


def g_memoire():
    e = V.terminal('memoire_obj', {'G.OBJ': vers_obj('PERSO.V3D').encode()})
    a = V.libres(e)
    ok('mem se lit', a is not None)
    for i in range(4):
        e.tape('voir g.obj &\n', 30)
        if i % 2 == 0:
            attend_fin(e)
        e.b.bouger(-1400, -800)                              # le bout du titre du Terminal que les autres fenêtres ne couvrent pas
        e.b.bouger(75, 51)
        e.b.images(10)                                       # un appui lu avec un déplacement compte à la position d'avant
        e.b.clic()
        e.b.images(10)                                       # une fois sur deux, fermé pendant la lecture
        e.tape('kill voir\n', 60)
    b = V.libres(e)
    ok('ouvert, tué pendant et après la lecture : toute la mémoire est rendue', a == b, (a, b))
    e.tape('voir g.obj\n', 40)
    e.b.images(400)
    for _ in range(8):                                       # chaque nouvelle fenêtre est un peu plus bas à droite
        s = e.bandeau()
        if s.startswith('G.OBJ'):
            break
        e.x0, e.y0 = e.x0 + 24, e.y0 + 24
    ok('et il s\'ouvre encore', s.startswith('G.OBJ   3999'), s)


def g_temps():
    V.prepare()
    e = Ecran('temps', {'A.OBJ': LOW + 'PERSO_D6.OBJ', 'B.OBJ': vers_obj('PERSO.V3D').encode(), 'C.OBJ': vers_obj('ORIGINE.V3D').encode()})
    e.va(600, 470)
    for i, (n, sec, vit) in enumerate(((342, 1, 58), (3999, 10, 25), (20956, 35, 9))):
        s, t = ouvre(e, i)
        e.tape(' ', 260)
        b = e.bandeau()
        v = int(b.split(' images/s')[0].split()[-1]) if 'images/s' in b else 0
        e.tape(' ')
        ok('%d triangles : ouvert en %.1f s (moins de %d), %d images/s (au moins %d)' % (n, t, sec, v, vit), str(n) in s and t < sec and v >= vit, b)


GROUPES = dict(image=g_image, nombres=g_nombres, faces=g_faces, textes=g_textes, refus=g_refus, limites=g_limites, abandon=g_abandon, noms=g_noms, memoire=g_memoire, temps=g_temps)
if __name__ == '__main__':
    for g in sys.argv[1:] or GROUPES:
        print('--', g, flush=True)
        try:
            GROUPES[g]()
        except Exception:
            traceback.print_exc()
            ok('le groupe %s va au bout' % g, False)
    print('%d cas, %d échec%s' % (V.total, V.faux, 's' if V.faux > 1 else ''))
    sys.exit(V.faux > 0)
