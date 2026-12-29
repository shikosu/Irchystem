#!/usr/bin/env python3
"""banc_512.py : banc du modeleur à 512 faces (rapport 28). L'objet est relu dans la mémoire de l'émulateur ; les traits sont jugés par banc_traits.py.

    python banc_512.py [groupe ...]       groupes : traits annuler outils extruder miroir pile"""
import math
import random
import sys
import traceback

sys.dont_write_bytecode = True
import banc_traits as T                  # noqa: E402
from banc_traits import E, ok, obj, sphere, seule, ECHAP, ENTREE, B, CTRL, S16      # noqa: E402

SPH = sphere(32, 16)                     # 482 sommets, 512 faces, 1 984 coins, fermée
KCTRL = lambda c: (B.BA.hid_lettre(c), (CTRL,))


def nappe(n=20, m=22, pas=6):
    """une nappe ondulée, ouverte : (n + 1)(m + 1) sommets, n x m faces à quatre coins"""
    v = [((i - n / 2) * pas, (j - m / 2) * pas, round(5 * ((i * 7 + j * 3) % 5) / 5, 1)) for j in range(m + 1) for i in range(n + 1)]
    return v, [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(m) for i in range(n)]


def miettes(n=128):
    """n carrés séparés : toutes les arêtes au bord"""
    v, f = [], []
    for k in range(n):
        x, y = (k % 16) * 8 - 64, (k // 16) * 8 - 32
        f.append([len(v) + i for i in range(4)])
        v += [(x, y, 0), (x + 5, y, 0), (x + 5, y + 5, 0), (x, y + 5, 0)]
    return v, f


def feuillets(n=170):
    """n faces sur la même arête : le cas lent d'extruder (chaque arête commune fait relire les faces) ; jusqu'à 3 s admises"""
    v, f = [(0, -50, 0), (0, 50, 0)], []
    for k in range(n):
        v += [(50, 50, round(k * .3, 1)), (50, -50, round(k * .3, 1))]
        f.append([0, len(v) - 1, len(v) - 2, 1])
    return v, f


def ombrelle(n=500):
    """n triangles autour d'un même sommet : dans la carte, sa place est reprise par un autre en cours d'image"""
    return [(0, 0, 25)] + [(round(80 * math.cos(2 * math.pi * i / n), 1), round(80 * math.sin(2 * math.pi * i / n), 1), 0) for i in range(n)], [[0, 1 + i, 1 + (i + 1) % n] for i in range(n)]


def ctrl(e, c, n=40):
    e.touche(*KCTRL(c))
    e.b.images(n)


def fini(e, quoi, borne=1200):
    """attend que quoi() soit vrai ; rend le temps en secondes"""
    n = 0
    while not quoi() and n < borne:
        e.b.images(1)
        n += 1
    return n / 60


def g_traits():
    for nom, o, vues in (('sphère pleine', obj(*SPH), 6), ('nappe ouverte', obj(*nappe()), 4), ('ombrelle', obj(*ombrelle()), 4), ('personnage à 500 triangles', open(B.R + '/build/modele/PERSO500.OBJ').read(), 4)):
        e = seule('t512', o)
        ok('%s : %d sommets, %d faces, %d coins' % (nom, e.var('ns'), e.var('nf'), e.var('nc')), e.var('nf') > 430, e.ligne(463))
        for i in range(vues):
            e.controle('%s, vue %d' % (nom, i))
            for _ in range(3 + i):
                e.touche(B.DROITE)
            e.touche(B.HAUT if i % 2 else B.BAS)
            e.b.images(10)
        e.car('f')
        e.controle(nom + ', tous les traits', True)
        e.car('f')
        e.clic(320, 222)
        e.garer()
        e.controle(nom + ', un clic')


def g_annuler():
    """tout redescendre puis tout remonter : chaque état est relu mot pour mot"""
    # un objet plein : les niveaux promis
    e = seule('a512', obj(*SPH))
    etats = [e.objet()[:3]]
    e.car('a')
    for n in range(26):
        e.car('t') if n % 5 == 4 else None
        if n % 5 == 4:
            e.b.images(6)
            e.car('234567'[n // 5])
            e.b.images(30)
            e.car('a')
        else:
            e.outil('s', 'xyz'[n % 3], '9', '9', ENTREE)
        e.b.images(30)
        etats.append(e.objet()[:3])
    ok('26 changements sur l\'objet plein', e.var('pos') == 26, e.var('pos'))
    va_et_vient(e, etats, 'plein', 18)
    # des tailles mêlées, et des suites abandonnées
    for g in range(3):
        a = random.Random(512 + g)
        e = seule('m512', (obj(*sphere(10, 8)), T.PIECE, obj(*miettes(100)))[g])
        etats, n = [e.objet()[:3]], 0
        while n < 60:
            p = e.var('pos')
            x = a.choice('copie copie boite cylindre taille supprime supprime annule couleur'.split())
            e.touche(ECHAP)
            if x == 'annule':
                for _ in range(a.randrange(1, 5)):
                    if e.var('pos') > e.var('bas'):
                        ctrl(e, 'z')
            elif x in ('boite', 'cylindre'):
                e.outil(x[0], ENTREE)
            else:
                if x == 'supprime' or x == 'copie' and a.random() < .5:
                    e.clic(a.randrange(230, 410), a.randrange(120, 330))
                    e.garer()
                    if x == 'copie' or a.random() < .7:
                        e.car('l')
                else:
                    e.car('a')
                e.b.images(10)
                if x == 'copie': ctrl(e, 'd')
                elif x == 'supprime': e.outil('x')
                elif x == 'couleur': e.outil('t', a.choice('1234567'))
                else: e.outil('s', a.choice('xyz'), '9', '0', ENTREE)
            e.b.images(40)
            while e.var('mode'):
                e.touche(ECHAP)
                e.b.images(6)
            n += 1
            q = e.var('pos')
            etats = etats[:q + 1] if q <= p else etats[:p + 1] + [e.objet()[:3]]
            if e.objet()[:3] != etats[q]:
                ok('mêlé %d, %d %s : l\'état %d' % (g, n, x, q), False)
                break
        print('      mêlé %d : tailles' % g, [len(s[0]) * 3 + sum(map(len, s[1])) + len(s[1]) for s in etats][-12:])
        va_et_vient(e, etats, 'mêlé %d' % g, 1)


def va_et_vient(e, etats, nom, mini):
    haut, bas = e.var('pos'), None
    faux = []
    while True:
        p = e.var('pos')
        ctrl(e, 'z')
        q = e.var('pos')
        if q == p:
            break
        if q != p - 1 or e.objet()[:3] != etats[q]:
            faux.append(q)
    bas = e.var('pos')
    ok('%s : %d niveaux annulés, chacun juste mot pour mot' % (nom, haut - bas), not faux and haut - bas >= mini and haut - bas <= 35, (faux, haut, bas))
    ok('%s : le dernier est bien le plus ancien gardé' % nom, bas == e.var('bas'), (bas, e.var('bas')))
    e.controle(nom + ' : les traits, tout annulé') if etats[bas][1] else None
    faux = []
    while e.var('pos') < haut:
        p = e.var('pos')
        ctrl(e, 'y')
        if e.var('pos') != p + 1 or e.objet()[:3] != etats[p + 1]:
            faux.append(p + 1)
            if e.var('pos') == p:
                break
    ok('%s : tout refait, juste mot pour mot' % nom, not faux, faux)
    e.controle(nom + ' : les traits, tout refait') if etats[haut][1] else None


def g_outils():
    """chaque outil sur une nappe de 440 faces, voisines au-delà de 255"""
    e = seule('o512', obj(*nappe(18, 20)))
    for t, l in (('couleur', ('t', '3')), ('extruder', ('e', '8', ENTREE)), ('chanfrein', ('k', '1', ENTREE)), ('supprimer', ('x',)), ('miroir', ('m', 'z')), ('tourner', ('r', 'y', '3', '0', ENTREE)),
                 ('taille', ('s', 'x', '4', '0', ENTREE)), ('boîte', ('b', ENTREE))):
        for y in (150, 300):
            e.touche(ECHAP)
            avant = e.objet()[:3]
            e.clic(330, y)
            e.garer()
            p = e.var('pos')
            e.outil(*l)
            e.b.images(30)
            while e.var('mode'):
                e.touche(ECHAP)
                e.b.images(6)
            fait = e.var('pos') != p
            e.controle('%s en y = %d (%s)' % (t, y, 'fait' if fait else e.ligne(463)))
            if fait:
                ctrl(e, 'z')
                ok('  %s annulé : l\'objet d\'avant' % t, e.objet()[:3] == avant)
                e.controle('  annulé')


def g_extruder():
    for nom, o, att in (('nappe de 180 faces, toute', nappe(12, 15), True), ('60 carrés séparés', miettes(60), True), ('sphère pleine sauf une face', SPH, None), ('feuillets', feuillets(80), None)):
        e = seule('e512', obj(*o))
        e.car('a')
        e.b.images(10)
        if att is None and o is SPH:
            e.car('e')                       # tout l'objet : refusé
            e.b.images(20)
            ok(nom + ' : tout choisi, refusé', 'tout l\'objet est choisi' in e.ligne(463), e.ligne(463))
            continue
        e.car('e')
        t = fini(e, lambda: e.var('mode') or 'bandeau' in e.ligne(463) or e.var('refus'))
        e.car('8')
        p, k = e.var('pos'), e.var('nf')
        e.touche(ENTREE)
        t = fini(e, lambda: e.var('pos') != p and not e.var('mode') or e.var('refus'))
        e.b.images(60)
        ok('%s : extrudée en %.2f s (%d faces)' % (nom, t, e.var('nf')), t < (1 if att else 3) and e.var('mode') == 0 and e.var('nf') > k, (t, e.ligne(463)))
        e.controle(nom)


def g_miroir():
    """une demi-boîte au miroir : mêmes nombres, autres faces ; Ctrl+Z doit refaire la table des voisines"""
    v = [(x, y, z) for x in (0, 40) for y in (-20, 20) for z in (-20, 20)]
    f = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    e = seule('mi512', T.colorie(v, f, ('rouge', 'bleu', 'vert', 'jaune', 'gris', 'orange')))
    nombres = [e.var(x) for x in ('ns', 'nf', 'nc')]
    avant = e.objet()[:3]
    e.car('a')
    e.outil('m', 'x')
    e.b.images(20)
    ok('les nombres n\'ont pas changé, l\'objet si', [e.var(x) for x in ('ns', 'nf', 'nc')] == nombres and e.objet()[:3] != avant, [e.var(x) for x in ('ns', 'nf', 'nc')])
    e.controle('au miroir')
    ctrl(e, 'z')
    ok('annulé', e.objet()[:3] == avant)
    e.controle('annulé : les traits')
    ctrl(e, 'y')
    e.controle('refait : les traits')


def g_pile():
    e = seule('p512', obj(*nappe(18, 20)))
    m, base, fin = e.b.cpu.sdram, 65 * 8192, T.SYM['__end'] - 0xA000
    for a in range(fin, 8192 - 110):
        m[base + a] = 0x5A5A

    def reste():
        a = fin
        while m[base + a] == 0x5A5A:
            a += 1
        return a - fin
    for t, l in (('clic', None), ('extruder', ('e', '8', ENTREE)), ('chanfrein', ('k', '1', ENTREE)), ('miroir', ('m', 'z')), ('tourner', ('r', 'y', '3', '0', ENTREE)), ('couleur', ('t', '3')), ('cylindre', ('c', ENTREE)),
                 ('supprimer', ('x',)), ('contour', ('p', '1', '0', ENTREE, '1', '0', ENTREE)), ('nom', None), ('liste', ('o',))):
        e.clic(330, 150)
        e.garer()
        if t == 'nom':
            ctrl(e, 's')
        if l:
            e.outil(*l)
        e.b.images(60)
        e.touche(ECHAP) if t != 'liste' else None
        e.b.images(10)
        print('      %-10s il reste %d mots jamais touchés' % (t, reste()), flush=True)
    ok('pile : au moins 100 mots jamais touchés', reste() >= 100, reste())


GROUPES = dict(traits=g_traits, annuler=g_annuler, outils=g_outils, extruder=g_extruder, miroir=g_miroir, pile=g_pile)
if __name__ == '__main__':
    for g in sys.argv[1:] or GROUPES:
        print('--', g, flush=True)
        try:
            GROUPES[g]()
        except Exception:
            traceback.print_exc()
            ok('le groupe %s va au bout' % g, False)
    print('%d cas, %d échec' % (B.total, B.faux))
    sys.exit(B.faux != 0)
