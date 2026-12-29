#!/usr/bin/env python3
"""Essais du débogueur dans l'émulateur (rapport 38), avec le noyau : essai_debug.py [nom...] (sans nom : tous).
export IM1_CARTE=v2lv IM1_DIR=... comme pour les autres bancs ; il faut sh os/faire.sh avant."""
import random
import sys
import time
from bancd import *
nb = ko = 0


def verif(nom, ok, detail=''):
    global nb, ko
    nb += 1
    ko += not ok
    if not ok:
        print('ECHEC', nom, str(detail)[:600], flush=True)
    return ok


# ---- étape 2 : les appels au noyau ----
ENFANT = '''#include "irx.h"
int main(void) { char a[20]; int c, n; lire_arguments(a, 20); printf("enfant %s:", a); n = 0;
  while ((c = getchar()) >= 0) { putchar(c + 1); n++; } return n; }
'''


def essai_noyau():
    """epreuve.c, avec Vague à côté : il voit la même chose avec et sans le débogueur."""
    src = open(ICI + '/epreuve.c', encoding='utf-8').read()
    enf = compile('ENFANT', ENFANT, False)
    r = []
    for sous in (False, True):
        c = compile('EPREUVE', src, sous)
        a = symboles_de('EPREUVE', sous)['_res'] - 0xA000
        e = Essai('EPREUVE un deux', {**c, 'ENFANT.IRX': enf['ENFANT.IRX'], 'VAGUE.IRX': OS + '/VAGUE.IRX'}, ['VAGUE.IRX'], natif=not sous)
        e.place = 2
        if sous: e.touche(F5)
        b = (64 + 16 * 2 + (5 if sous else 1)) << 13
        for _ in range(80):
            e.images(20)
            m = list(e.cpu.sdram[b + a:b + a + 64])
            if 12345 in m: break
        r.append(m[:m.index(12345)] if 12345 in m else m)
        if sous:
            verif('noyau : la sortie va dans les messages', e.messages_d() == ['sortie 12'], e.messages_d())
            f = [w for w in e.fenetres() if w[1] == 2 and w[4] == 200]
            verif('noyau : sa fenêtre reste', len(f) == 1, e.fenetres())
            e.touche(F6); e.images(5)
            verif('noyau : F6 pendant evenement()', e.var('etat') == 1 and e.messages_d()[-1].startswith('arrêté, dans evenement, ligne '), e.messages_d())
            e.touche(F5, (0xE1,)); e.images(30)
            verif('noyau : recommencer ferme ses fenêtres', len([w for w in e.fenetres() if w[1] == 2]) == 1, e.fenetres())
            verif('noyau : recommencer revient à main', e.var('etat') == 1 and e.var('napp') == 1, e.var('pc'))
    n = r[1][0]
    verif('noyau : arguments', n == 7 and bytes(r[1][1:8]) == b'un deux', r[1][:8])
    verif('noyau : tout ce que voit le programme', r[0] == r[1], r)


def rejoue(nom, src, sous, gestes, args=''):
    """Les gestes joués sur la fenêtre du programme ; rend sa zone utile après chacun."""
    e = Essai((nom + ' ' + args).strip(), compile(nom, appli(src), sous), natif=not sous)
    if sous: e.touche(F5)
    e.images(60)
    w = e.fenetres()[-1]
    r = [e.zone(w)]
    for g in gestes:
        g(e, w)
        e.images(20)
        w2 = [x for x in e.fenetres() if x[0] == w[0]]
        w = w2[0] if w2 else e.fenetres()[-1]
        r.append(e.zone(w))
    return e, r


def essai_applis():
    """Calculatrice, Démineur et Bureaux : même image avec et sans le débogueur."""
    t = lambda c: lambda e, w: e.taper(c)
    k = lambda h: lambda e, w: e.touche(h)
    c = lambda x, y, b=1: lambda e, w: e.clic_en(w[2] + x, w[3] + y, b)
    for nom, src, gestes in (
            ('CALC', 'calc', [t('12'), t('*'), t('34'), t('='), k(0x3C), t('ab+1='), k(0x3A), c(30, 100), c(120, 200), c(200, 180), t('/0=')]),
            ('MINES', 'mines', [c(60, 80), c(100, 120, 2), c(140, 90), c(20, 150), t('p'), t('2'), t('n')]),
            ('BUREAUX', 'bureaux', [c(20, 20), c(60, 20), c(20, 20)])):
        a = rejoue(nom, src, False, gestes, '7' if nom == 'MINES' else '')
        b = rejoue(nom, src, True, gestes, '7' if nom == 'MINES' else '')
        d = [x.shape != y.shape or int((x != y).sum()) for x, y in zip(a[1], b[1])]
        if nom == 'MINES': d = [0 if x < 60 else x for x in d]     # le chronomètre du jeu a pu passer une seconde
        if nom == 'BUREAUX': d = d[:0]                             # il montre les fenêtres de l'écran : pas les mêmes
        verif(f'{nom} : même image', not any(d), d)
        verif(f'{nom} : tourne toujours', b[0].var('etat') == 2, b[0].messages_d())


def symboles_de(nom, g):
    r = subprocess.run([f'{RACINE}/build/{"asg" if g else "as"}.mac', '-s', '-I', f'{RACINE}/lib', f'{T}/{nom}.s', f'{T}/x.irx'], capture_output=True, text=True).stdout
    return {p[1]: int(p[0], 16) for p in (x.split() for x in r.split('\n')) if len(p) == 2 and re.fullmatch('[0-9A-F]{4}', p[0])}


# ---- étape 3 : lignes, points d'arrêt, pas ----
class Modele:
    """La suite des instructions du programme, d'après emu -t, et ce que le débogueur doit en montrer."""
    def __init__(self, nom, maxi=60000):
        self.lig, self.fon = {}, []
        fic = None
        for l in open(f'{T}/{nom}.SYM', encoding='latin-1').read().split('\n')[:-1]:
            a, t, r = int(l[:4], 16), l[4], l[5:]
            if t == ' ': self.fon.append((a, r[1:])); self.lig.pop(a, None)
            elif t == ':': self.lig[a] = int(r)
            elif t == '!': self.fin = a
        self.fon.append((self.fin, '?'))
        self.lig.pop(self.fin, None)                               # l'accolade d'une dernière fonction qui finit par return : aucun code
        p = subprocess.Popen([f'{RACINE}/build/emu', '-t', '-n', '3000000', f'{T}/{nom}.IRX'], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.t, pile, main = [], [], dict((n, a) for a, n in self.fon)['main']
        prec, self.div0 = None, False
        for l in p.stderr:
            x = l.split()
            if len(x) != 9: break
            x = [int(v, 16) for v in x]
            pc, ir, r = x[0], x[1], [0] + x[2:]
            if not self.t and pc != main: continue
            if prec and prec[1] >> 12 in (7, 8) and (prec[1] >> 12 == 7 or prec[1] >> 9 & 7 == 7) and any(a == pc for a, _ in self.fon): pile.append(prec[0] + 1)
            elif pile and prec and pc in pile and (prec[1] == 0x81C0 or prec[1] >> 9 == 0x40):      # RET, ou JALR R0 vers le moniteur
                while pile.pop() != pc: pass
            if ir >> 12 == 10 and ir & 4 and not r[ir >> 3 & 7]: self.div0 = True
            self.t.append((pc, len(pile), pile[-1] if pile else 0, r[6]))
            prec = (pc, ir)
            if len(self.t) >= maxi: break
        p.kill(); p.wait(); p.stderr.close()

    def fonction(self, a):
        k = [i for i, (x, _) in enumerate(self.fon) if x <= a]
        return k[-1] if k else -1

    def ligne(self, a):
        k = self.fonction(a)
        d, f = self.fon[k][0], self.fon[k + 1][0]
        for i in list(range(a, d - 1, -1)) + list(range(a, f)):
            if i in self.lig: return self.lig[i]
        return 0

    def pas(self, i, quoi):
        """L'indice où s'arrête un pas parti de i : 1 F10, 2 F11, 3 Maj+F11 ; None : le programme finit avant."""
        pc, d, ret, sp = self.t[i]
        c, f = self.ligne(pc), self.fonction(pc)
        for j in range(i + 1, len(self.t)):
            q, dj, _, _ = self.t[j]
            if ret and q == ret and dj < d: return j
            if quoi == 3 or q not in self.lig or (self.lig[q] == c and self.fonction(q) == f): continue
            if quoi == 2 or (dj <= d and self.fonction(q) == f): return j
        return None

    def jusqu_a(self, i, adresses):
        return next((j for j in range(i + 1, len(self.t)) if self.t[j][0] in adresses), None)


def essai_formes():
    """formes.c, ligne par ligne (F11) : la suite des lignes écrite à la main d'après le C."""
    compile('FORMES', open(ICI + '/formes.c', encoding='utf-8').read())
    m = Modele('FORMES')
    i = next(j for j, x in enumerate(m.t) if x[0] in m.lig)
    l = [m.ligne(m.t[i][0])]
    while (i := m.pas(i, 2)) is not None: l.append(m.ligne(m.t[i][0]))
    boucles = [12, 13, 14, 13, 14, 13, 15, 16, 15, 16, 15, 18, 19, 18, 19, 20, 21, 22, 23, 20, 21, 22, 23, 24, 20, 21, 26]
    choix1 = [30, 32, 33, 39, 40, 46, 47, 49]
    choix2 = [30, 35, 37, 39, 41, 42, 46, 4, 46, 47, 49]
    att = [55, 57, *boucles, 57, 58, *choix1, 58, *choix2, 58, 60, 52, 53, 61, 7, 61, 4, 61, 4, 61, 62]
    verif('formes : la suite des lignes', l == att, (l, att))


def alea_c(g):
    sys.path.insert(0, RACINE + '/outils')
    import alea
    return alea.Prog(g).programme()[0]


def essai_pas(graines=(3, 4, 11, 17, 23), n=60):
    """Des pas et des points d'arrêt au hasard dans des programmes au hasard : on s'arrête là où dit la suite des instructions."""
    pas = arrets = 0
    for g in graines:
        nom = 'P%d' % g
        c = compile(nom, alea_c(g))
        m = Modele(nom)
        if m.div0: continue
        r = random.Random(g)
        e = Essai(nom, c)
        i = next(j for j, x in enumerate(m.t) if x[0] in m.lig)
        verif(f'{nom} : départ à la première ligne', e.var('pc') == m.t[i][0], (hex(e.var('pc')), hex(m.t[i][0])))
        points = {}
        for k in range(n):
            q = r.choice((1, 1, 2, 2, 2, 3, 5, 5, 9))
            if q == 9 or q == 5 and not points:                    # un point d'arrêt sur une ligne au hasard (enlevé s'il y est)
                l = r.randrange(1, max(m.lig.values()) + 1)
                e.cpu.sdram[(81 << 13) + e.s1['_curl'] - 0xA000] = 1 << 13 | l
                e.touche(F9); e.images(2)
                suiv = [x for x in m.lig.values() if x >= l]
                if suiv:
                    l = min(suiv)
                    a = min(x for x, v in m.lig.items() if v == l)
                    if l in points: del points[l]
                    elif len(points) < 16: points[l] = a
                verif(f'{nom} : {len(points)} points', e.var('npt') == len(points) and (not points or sorted(x & 0x1FFF for x in e.var('ptl', 17)[:len(points)]) == sorted(points)),
                      (l, points, e.var('ptl', 16)))
                continue
            if q == 5: j = m.jusqu_a(i, set(points.values())); arrets += 1
            else:
                j = m.pas(i, q)
                b = m.jusqu_a(i, set(points.values()))             # un point d'arrêt sur le chemin arrête aussi un pas
                if b is not None and (j is None or b < j): j = b
                pas += 1
            if q == 3: e.touche(F11, (0xE1,))
            else: e.touche({1: F10, 2: F11, 5: F5}[q])
            for _ in range(40):
                e.images(2)
                if e.var('etat') != 2: break
            if j is None:
                verif(f'{nom} : pas {k} ({q}) : fini', e.var('etat') == 3, (e.var('etat'), hex(e.var('pc'))))
                e.touche(F5, (0xE1,)); e.images(12)
                i = next(j for j, x in enumerate(m.t) if x[0] in m.lig)
                continue
            if not verif(f'{nom} : pas {k} ({q}) de {m.t[i][0]:04X}', e.var('etat') == 1 and e.var('pc') == m.t[j][0] and e.var('reg', 8)[6] == m.t[j][3],
                         (e.var('etat'), hex(e.var('pc')), hex(m.t[j][0]), e.messages_d()[-2:])): break
            # la pile des appels : autant de fonctions que dans la suite des instructions
            if not verif(f'{nom} : profondeur', e.var('napp') == min(24, m.t[j][1] + 1), (e.var('napp'), m.t[j][1] + 1)): break
            i = j
    print(f'  {pas} pas, {arrets} reprises jusqu\'à un point d\'arrêt')


# ---- étape 5 : les fautes du §4 ----
FAUTES = [       # nom, corps de « int fautive(int n) », message attendu (la ligne fautive porte ICI)
    ('div', 'return 10 / (n - n); /* ICI */', 'division par zéro'),
    ('reste', 'unsigned u; u = 7;\n    return u % (n - n); /* ICI */', 'division par zéro'),
    ('nul', 'int *p; p = 0;\n    return *p + n; /* ICI */', 'accès à 0x0000'),
    ('nul_ecrit', 'int *p; p = 0;\n    *p = n; /* ICI */\n    return 0;', 'accès à 0x0000'),
    ('noyau_lu', 'int *p; p = (int *)0x1234;\n    return p[n]; /* ICI */', 'accès à 0x123B'),
    ('noyau_ecrit', 'int *p; p = (int *)0x2000;\n    p[n] = 1; /* ICI */\n    return 0;', 'accès à 0x2007'),
    ('code_ecrit', 'char *p; p = "abc";\n    p[0] = n; /* ICI */\n    return 0;', 'accès à 0xC'),
    ('carte_sd', '*(int *)0xF050 = n; /* ICI */\n    return 0;', 'accès à 0xF050'),
    ('saut', 'int (*f)(int); f = (int (*)(int))0x0004;\n    return f(n); /* ICI */', 'saut à 0x0004'),
    ('saut_donnees', 'int (*f)(int); f = (int (*)(int))t;\n    return f(n); /* ICI */', 'saut à 0xA'),
    ('saut_loin', 'int (*f)(int); f = (int (*)(int))0xDF00;\n    return f(n); /* ICI */', 'saut à 0xDF00'),
    ('saut_noyau', 'int (*f)(int); f = (int (*)(int))0x2345;\n    return f(n); /* ICI */', 'saut à 0x2345'),
    ('pile', 'int g[40]; g[n] = n; /* ICI */\n    return fautive(n + 1) + g[n];', 'pile pleine'),
    ('nul_noyau', 'rect(0, 0, 0, 1, 1, 0); heure(0, &n, &n); /* ICI */\n    return 0;', 'accès à 0x0000'),
    ('texte_nul', 'texte(0, 0, 0, (char *)0x0100, 0, 0); /* ICI */\n    return 0;', 'accès à 0x0100'),
    ('evt_nul', 'return evenement(-1, 0); /* ICI */', 'accès à 0x0000'),
    ('outil', 'char s[4]; n = outil("cc.imx x.c", s, 4); /* ICI */\n    return n;', 'outil() ou plein() : pas sous le débogueur'),
    ('banque', 'n = banque(4); /* ICI */\n    return n;', 'banque(4) : sous le débogueur, banque(0) à banque(3) seulement'),
    ('bank0', '*(int *)0xF060 = 3; /* ICI */\n    return 0;', 'BANK0 = 3 : pas une banque du programme'),
    ('bank1', '*(int *)0xF061 = 3; /* ICI */\n    return 0;', 'deuxième banque de code : pas sous le débogueur'),
]
CADRES = [       # où est appelée fautive() : corps de main, fonctions entre les deux, noms dans la pile des appels
    ('dans une fonction', '', 'return fautive(7);', ['main']),
    ('dans une boucle', 'int boucle(int n) { int i, s; s = 0; for (i = 0; i < 9; i++) if (i == 5) s += fautive(7); return s; }', 'return boucle(1);', ['boucle', 'main']),
    ('appel imbriqué', 'int a1(int n) { return n + fautive(7); }\nint a2(int n) { return a1(n) + 1; }\nint a3(int n) { return a2(a2(0) + n); }', 'return a3(2);',
     ['a1', 'a2', 'a3', 'main']),
]


def essai_fautes():
    """Chaque faute du §4, dans une fonction, une boucle, un appel imbriqué : message, ligne, fonction, pile des appels ; et le bureau vit."""
    for ici, avant, corps, noms in CADRES:
        for nom, code, msg in FAUTES:
            src = f'#include "irx.h"\nint t[60];\nint fautive(int n) {{\n    {code}\n}}\n{avant}\nint main(void) {{\n    {corps}\n}}\n'
            n = next(i for i, l in enumerate(src.split('\n'), 1) if 'ICI' in l)
            e = Essai('FAUTE', compile('FAUTE', src))
            e.touche(F5)
            for _ in range(40):
                e.images(4)
                if e.var('etat') != 2: break
            m = ' '.join(x.strip() for x in e.messages_d())      # (un long message prend plusieurs lignes)
            attendu = msg if nom != 'pile' else msg + ', ligne '
            ok = m.startswith(attendu) and e.var('etat') == 1 and m.endswith(', dans fautive')
            if nom != 'pile': ok = ok and f', ligne {n} de FAUTE.C, dans ' in m
            verif(f'{nom} {ici} : message', ok, (m, n, e.uart()[-100:]))
            if nom == 'pile': continue
            pcs = e.var('apc', 24)[:e.var('napp')]
            f = Modele.__new__(Modele)
            f.fon = [(int(l[:4], 16), l[6:]) for l in open(T + '/FAUTE.SYM', encoding='latin-1').read().split('\n') if l[4:5] == ' ']
            f.fon.append((0xE000, '?'))
            vus = [f.fon[f.fonction(a)][1] for a in pcs]
            vus = vus[vus.index('fautive') + 1:] if 'fautive' in vus else vus
            verif(f'{nom} {ici} : pile', vus == noms, vus)


# ---- étape 4 : la fenêtre, les variables ----
class Ui:
    """Lire la fenêtre du débogueur comme un humain : le texte de chaque rangée, par comparaison avec la police."""
    def __init__(self, e):
        self.e = e
        p, bits = {}, []
        for l in open(RACINE + '/lib/police.s', encoding='utf-8'):
            if '.word' in l: bits += [int(x, 0) & 65535 for x in l.split(';')[0].split('.word')[1].split(',')]
        for c in range(256):
            if len(bits) == 2048:  # deux lignes par mot
                k = b''.join(bytes([w >> 8, w & 255]) for w in bits[8 * c:8 * c + 8])
            else: k = bytes(w & 255 for w in bits[16 * c:16 * c + 16])
            p.setdefault(k, chr(c))
        self.p = p
        e.vers(1270, 700)          # le pointeur ne cache rien

    def w(self):
        return [x for x in self.e.fenetres() if x[1] == self.e.place and x[4] >= 640][-1]

    def lis(self, x, y, n):
        """n caractères à partir de (x, y) de la zone utile."""
        w = self.w()
        z = self.e.ecran()[w[3] + y:w[3] + y + 16, w[2] + x:w[2] + x + 8 * n]
        o = ''
        for i in range(n):
            g = z[:, 8 * i:8 * i + 8]
            v, k = np.unique(g, return_counts=True)
            if len(v) == 1: o += ' '; continue
            fond = v[np.argmax(k)]
            o += self.p.get(bytes(int(''.join('1' if t != fond else '0' for t in l), 2) for l in g), '¿')
        return o.rstrip()

    def variables(self):
        self.e.vers(1270, 700)
        w = self.w(); hl = self.e.var('HL')
        return [t for t in (self.lis(w[4] - 276, 118 + 16 * i, 34) for i in range(hl - 6)) if t]

    def rouge(self, i):
        w = self.w()
        return bool((self.e.ecran()[w[3] + 118 + 16 * i:w[3] + 134 + 16 * i, w[2] + w[4] - 276:w[2] + w[4] - 4] == 0xD60000).any())

    def source(self, i): return self.lis(16, 22 + 16 * i, 4) + ' ' + self.lis(60, 22 + 16 * i, 58)
    def etat(self): w = self.w(); return self.lis(4, w[5] - 17, min(80, w[4] - 8 >> 3))
    def appels(self): return [t for t in (self.lis(4, self.e.var('ybas') + 16 + 16 * i, 34) for i in range(7)) if t]
    def messages(self): return [t for t in (self.lis(285, self.e.var('ybas') + 16 + 16 * i, 65) for i in range(7)) if t]


def essai_fenetre():
    src = open(ICI + '/fiches.c', encoding='utf-8').read()
    L = src.split('\n')
    li = lambda t, k=0: [i for i, l in enumerate(L, 1) if t in l][k]
    e = Essai('FICHES', compile('FICHES', src))
    u = Ui(e)
    n = li('    remplit();')
    verif('fenêtre : état au départ', u.etat() == f'arrêté ligne {n} de FICHES.C', u.etat())
    verif('fenêtre : source', all(u.source(i).split() == [str(e.var('vy') + i), *L[e.var('vy') + i - 1].split()] for i in range(18) if len(L[e.var('vy') + i - 1]) < 50), [u.source(i) for i in range(23)])
    verif('fenêtre : appels', u.appels() == [f'main, ligne {n}'], u.appels())
    verif('fenêtre : locales jamais écrites', u.variables() == ['m = -23131', 'i = -23131'], u.variables())
    e.touche(F11); e.images(4)
    verif('F11 entre dans remplit', u.appels() == [f'remplit, ligne {li("for (i = 0; i < 4; i++)")}', f'main, ligne {n}'], u.appels())
    # un point d'arrêt à la souris, dans la marge
    w = u.w()
    lig = li('e->n[k].valeur =')
    e.clic_en(w[2] + 8, w[3] + 22 + 16 * (lig - e.var('vy')) + 8)
    verif('point d\'arrêt à la souris', e.var('npt') == 1 and e.var('ptl') & 0x1FFF == lig, e.var('npt'))
    e.touche(F5); e.images(4)
    verif('point d\'arrêt : message', e.messages_d()[-1] == f"point d'arrêt, ligne {lig} de FICHES.C, dans remplit", e.messages_d())
    for t in ('classe[i].nom', 'e->n[1]', 'premier', 'noms', 'total', '*e', 'inconnue', 'i->x', 'premier->age', 'e->n[k].matiere', '(*e).age'):
        e.taper(t + '\n'); e.images(1)
    v = u.variables()
    att = ['classe[i].nom = "Ada"', 'e->n[1] = {0, 0}', 'premier = 0x0000', 'total = 0', '*e = {"Ada", 18, {{0, 0}, {0, 0}, ', 'inconnue ?', 'i->x ? pas un pointeur',
           'premier->age ? hors de la mémoire', 'e->n[k].matiere = 0', '(*e).age = 18', 'i = 0', 'k = 0']
    verif('valeurs', [x for x in v if not x.startswith('noms')][:12] == [x.rstrip() for x in att], v)
    verif('tableau de chaînes', any(re.match(r'noms = \{0xA\w+ "Ada", 0xA', x) or re.match(r'noms = \{0xC\w+ "Ada", 0xC', x) for x in v), v)
    e.touche(F5); e.images(4)
    k = u.variables().index('k = 1')
    verif('k vient de changer : rouge', u.rouge(k), k)
    verif('i n\'a pas changé : noir', not u.rouge(k - 1), k)
    # condition : dans la boucle, i == 2 && k == 0 d'abord
    e.touche(F9, (0xE1,)); e.taper('i == 2\n'); e.images(1)
    e.touche(F5); e.images(6)
    verif('condition i == 2', {'i = 2', 'k = 0'} <= set(u.variables()), u.variables())
    for c, i, k in (('k > 1', 2, 2), ('i != 2', 3, 0), ('k >= 2', 3, 2)):
        e.touche(F9, (0xE1,))
        for _ in range(12): e.touche(0x2A)
        e.taper(c + '\n'); e.images(1)
        e.touche(F5); e.images(6)
        verif(f'condition {c}', {f'i = {i}', f'k = {k}'} <= set(u.variables()), u.variables())
    e.touche(F5, (0xE1,)); e.images(12)
    e.clic_en(w[2] + 300, w[3] + 22 + 16 * (lig - e.var('vy')) + 8) if e.var('vy') <= lig < e.var('vy') + 20 else None
    e.cpu.sdram[(81 << 13) + e.s1['_curl'] - 0xA000] = 1 << 13 | lig
    e.touche(F9, (0xE1,))
    for _ in range(12): e.touche(0x2A)
    e.taper('8\n'); e.touche(F5); e.images(6)
    verif('au bout de 8 passages', {'i = 2', 'k = 1'} <= set(u.variables()), u.variables())
    # changer une valeur : k = 2 fait finir la boucle
    v = u.variables(); w = u.w()
    r = v.index('k = 1')
    x, y = w[2] + w[4] - 200, w[3] + 118 + 16 * r + 8
    e.clic_en(x, y); e.touche(0x28); e.taper('0x2'); e.images(2)
    verif('la saisie se voit', u.etat() == 'k = 0x2_', u.etat())
    e.touche(0x28); e.images(2)
    verif('k = 2 écrit', 'k = 2' in u.variables(), u.variables())
    e.touche(F10); e.images(3); e.touche(F10); e.images(3)
    verif('la boucle finit', u.etat() == f'arrêté ligne {li("e->suivant = premier")} de FICHES.C', u.etat())
    # F2 : hexadécimal, caractère ; Suppr
    e.clic_en(w[2] + w[4] - 200, w[3] + 118 + 16 * 4 + 8)          # total
    e.touche(F2); e.images(1)
    verif('F2 : hexadécimal', 'total = 0x0000' in u.variables(), u.variables())
    e.touche(F2); e.images(1)
    verif('F2 : caractère', "total = '.'" in u.variables(), u.variables())
    e.touche(0x4C); e.images(1)
    verif('Suppr enlève la variable', not any(x.startswith('total') for x in u.variables()), u.variables())
    # le point d'arrêt s'enlève ; la faute ; choisir une fonction dans la pile
    e.cpu.sdram[(81 << 13) + e.s1['_curl'] - 0xA000] = 1 << 13 | lig
    e.touche(F9); e.images(1)
    verif('F9 enlève le point d\'arrêt', e.var('npt') == 0, e.var('npt'))
    e.touche(F5); e.images(20)
    lf = li('for (e = premier')
    verif('la faute', e.messages_d()[-1] == f'accès à 0x0000, dans strcmp, ligne {lf} de FICHES.C, dans cherche', e.messages_d()[-1])
    verif('les locales de cherche', u.variables()[-4:] == ['nom = 0xC200 "Zoe"', 'e = 0x0000', 'appels = 2', "c = 90 'Z'"] or u.variables()[-3:] == ['e = 0x0000', 'appels = 2', "c = 90 'Z'"], u.variables())
    e.clic_en(w[2] + 60, w[3] + e.var('ybas') + 16 + 32 + 8)
    verif('main choisie dans la pile', u.variables()[-2:] == ['m = 5', 'i = 4'], u.variables())
    # étirer : au plus petit, puis grand
    for l, h in ((640, 384), (1000, 640)):
        w = u.w()
        e.vers(w[2] + w[4] + 1, w[3] + w[5] + 1)
        e.souris(0, 0, 1); e.images(2)
        e.bouger(w[2] + l - w[2] - w[4], h - w[5], 1)
        e.souris(0, 0, 0); e.images(6)
        verif(f'étirée à {l} x {h}', u.w()[4:] == (l, h) and u.etat() == 'arrêté dans strcmp' and u.appels()[0] == 'strcmp', (u.w(), u.etat(), u.appels()))
    e.capture(T + '/fenetre.png')
    e.taper('zz'); e.touche(0x29); e.images(1)
    verif('Échap abandonne la saisie', u.etat() == 'arrêté dans strcmp', u.etat())
    # une boucle sans fin : le bureau vit, F6 arrête
    e = Essai('SANSFIN', {**compile('SANSFIN', '#include "irx.h"\nint main(void) {\n    int i;\n    i = 0;\n    while (1) i++;\n}\n'), 'VAGUE.IRX': OS + '/VAGUE.IRX'}, ['VAGUE.IRX'])
    e.place = 2; u = Ui(e)
    e.touche(F5); e.images(60)
    c = lambda: e.cpu.mem[e.sn['_cpum'] + 1]                       # le temps de processeur de Vague
    e.fenetres(); a = c(); e.images(10); b = c(); e.images(10)
    verif('boucle sans fin : Vague tourne toujours', a != b and b != c(), (a, b, c()))
    verif('boucle sans fin : état', u.etat() == "le programme tourne (F6 : l'arrêter)", u.etat())
    e.touche(F6); e.images(4)
    verif('F6 l\'arrête', e.messages_d()[-1] == 'arrêté, ligne 5 de SANSFIN.C, dans main', e.messages_d())
    # sans .SYM ; à deux banques ; introuvable
    c = compile('SANS', src, False); del c['SANS.C']
    e = Essai('SANS', c)
    verif('sans .SYM', e.messages_d() == ['SANS.SYM : absent ; ccd SANS.C le fabrique'] and e.var('etat') == 1, e.messages_d())
    e.touche(F10); e.images(3)
    verif('sans .SYM : une instruction', e.var('etat') == 1 and e.var('napp') == 1, e.var('napp'))
    e.touche(F5); e.images(20)
    verif('sans .SYM : la faute', re.match('accès à 0x0000, en 0xC...$', e.messages_d()[-1]), e.messages_d())
    e = Essai('DEUX', {**c, 'DEUX.IRX': OS + '/EDIT.IRX', 'DEUX.BK2': OS + '/EDIT.BK2'})
    verif('deux banques', e.messages_d() == ['DEUX a une deuxième banque de code : pas sous le débogueur'], e.messages_d())
    e = Essai('RIEN', c)
    verif('introuvable', e.messages_d() == ['RIEN : introuvable (RIEN.IRX)'], e.messages_d())


I = '#include "irx.h"\n'
PETITS = [       # source ; expressions à suivre dès le départ, et leurs valeurs à la dernière ligne montrée
    (I + 'int g = 3;\nint v(int x){return x;}\nint main(){int a; a=v(1); return a+g;}\n', {'g': '3'}),
    ('int g = 3;\nint v(int x) {\n return x;\n}\nint main() {\n int a;\n a = v(1);\n return a + g;\n}\n', {'g': '3', 'a': '1'}),
    ('int g;\nint main() {\n g = 3;\n g++;\n return g;\n}\n', {'g': '4'}),
    (I + 'int main(){ return 3; }\n', {}),
    ('int main(){return 3;}', {}),
    ('int main(void) {}\n', {}),
    ('int main(void) {\n}\n', {}),
    ('int main() {\n return 0;\n}\n', {}),
    ('int f(int x) { return x + 1; } int main() { return f(f(2)); }\n', {}),
    ('int f(int x);\nint main() {\n return f(4);\n}\nint f(int x) {\n return x ? f(x - 1) : 9;\n}\n', {}),
    ('int f(int n) { return n ? f(n - 1) + 1 : 0; }\nint main() {\n return f(3);\n}\n', {}),
    ('char *m = "abc";\nint main() {\n m++;\n return m[0];\n}\n', {'m': '0xC0.. "bc"', '*m': "98 'b'"}),
    ('int t[3] = { 1, 2, 3 };\nstruct { int a; char b; } s;\nint main() {\n s.b = 65;\n t[1] = 7;\n return 0;\n}\n', {'t': '{1, 7, 3}', 's': "{0, 65 'A'}", 's.b': "65 'A'"}),
    ('const int k[2] = { 5, 6 };\nint x;\nint main() {\n x = k[1];\n return x;\n}\n', {'k': '{5, 6}', 'x': '6'}),
    ('int main() {\n static int s = 4;\n s++;\n return s;\n}\n', {'s': '5'}),
    ('unsigned u = 65535;\nvoid rien(void) {}\nint main() {\n rien();\n u = u - 1;\n return 0;\n}\n', {'u': '65534'}),
    ('int main(int argc, char **argv) {\n int n;\n n = argc;\n return 0;\n}\n', None),
    ('int g;\nint main() {\n for (g = 0; g < 3; g++) ;\n while (g) g--;\n return g;\n}\n', {'g': '0'}),
    ('int big[300];\nint main() {\n big[299] = 1;\n return big[299];\n}\n', {'big[299]': '1'}),
    ('int a, b;\nvoid x(void) { a = 1; } void y(void) { b = 2; }\nint main() {\n x(); y();\n return 0;\n}\n', {'a': '1', 'b': '2'}),
]


def essai_petits():
    """De très petits sources : arrêt sur la première ligne, F11 comme la suite des instructions, puis F10, les variables, la fin."""
    for i, (src, vus) in enumerate(PETITS):
        nom = 'T%d' % i
        try: c = compile(nom, src)
        except RuntimeError as x:                                  # argc : sans libc.h, pas de __argmain
            if vus is not None: raise
            c = compile(nom, '#include "libc.h"\n' + src)
        m = Modele(nom)
        e = Essai(nom, c); u = Ui(e)
        for q in (2, 1):
            j = next(k for k, x in enumerate(m.t) if x[0] in m.lig)
            ok = verif(f'{nom} : premier arrêt', e.var('etat') == 1 and e.var('pc') == m.t[j][0], (src, e.var('etat'), hex(e.var('pc')), hex(m.t[j][0]), e.messages_d()))
            for k in vus or {} if q == 2 else (): e.taper(k + '\n')
            for _ in range(40):
                if not ok: break
                j2 = m.pas(j, q)
                if j2 is None and vus and q == 1:
                    v = dict(x.split(' = ', 1) for x in u.variables() if ' = ' in x)
                    verif(f'{nom} : variables', all(re.fullmatch(re.escape(b).replace(r'\.\.', '..'), v.get(a, '?')) for a, b in vus.items()), (src, v, vus))
                e.touche({2: F11, 1: F10}[q]); e.images(3)
                if j2 is None: break
                ok = verif(f'{nom} : pas ({q})', e.var('etat') == 1 and e.var('pc') == m.t[j2][0], (src, e.var('etat'), hex(e.var('pc')), hex(m.t[j2][0])))
                j = j2
            if ok: verif(f'{nom} : fini', e.var('etat') == 3 and e.messages_d()[-1].startswith('programme fini, code '), (src, e.var('etat'), e.messages_d()))
            e.touche(F5, (0xE1,)); e.images(12)
    # un .SYM abîmé : refusé, et le programme reste arrêté au départ
    c = compile('ABIME', PETITS[1][0])
    bon = open(T + '/ABIME.SYM').read()
    for k, (mauvais, msg) in enumerate(((bon.replace(':', ';'), 'est illisible'), (bon.replace('@', '?'), 'est illisible'), (re.sub('(?m)^....:.*\n', '', bon), 'est illisible'),
                                        ('', 'est illisible'), (bon[:-3], 'est illisible'), ('\x01\xff' * 300, 'est illisible'), ('bonjour\n', 'est illisible'),
                                        (bon.replace(' _main', ' _maim').replace(bon[bon.index(' _main') - 4:][:4] + ' ', 'DFF0 '), "n'est pas celui"))):
        open(T + '/ABIME.SYM', 'w', encoding='latin-1').write(mauvais)
        e = Essai('ABIME', c); u = Ui(e)
        t = ' '.join(e.messages_d())
        verif(f'.SYM abîmé {k}', msg in t and t.startswith('ABIME.SYM ') and t.endswith('ccd ABIME.C le refait') and e.var('etat') == 1 and e.var('avecsym') == 0 and u.etat().startswith('arrêté dans 0x'),
              (t, e.var('etat'), u.etat()))


def essai_fichiers():
    """Un programme en deux .C, l'un venu du Mac en UTF-8 ; ses arguments ; un nom tapé dans la fenêtre."""
    os.makedirs(T, exist_ok=True)
    b = 'int plus(int a) {\n    int été;\n'.replace('été', 'e') + '    /* déjà vu */\n    e = a + 1;\n    return e;\n}\n'
    open(T + '/B.C', 'w', encoding='utf-8').write(b)
    IRX.extend(['-I', T])
    c = compile('A', '#include "irx.h"\n#include "B.C"\nchar q[30];\nint main(void) {\n    lire_arguments(q, 30);\n    puts(q);\n    return plus(41);\n}\n')
    e = Essai('a.irx  un  deux', {**c, 'B.C': T + '/B.C'})
    u = Ui(e)
    verif('deux fichiers : au départ', u.etat() == 'arrêté ligne 5 de A.C', (u.etat(), e.messages_d()))
    for _ in range(3): e.touche(F11); e.images(3)
    verif('deux fichiers : dans B.C', u.etat() == 'arrêté ligne 4 de B.C' and u.appels() == ['plus, ligne 4', 'main, ligne 7'], (u.etat(), u.appels()))
    verif('arguments, sans le nom', e.messages_d() == ['un  deux'], e.messages_d())
    verif('un source en UTF-8', u.source(2) == '   3     /* déjà vu */', u.source(2))
    e.touche(F7); e.images(2)
    verif('F7 : l\'autre fichier', u.source(0) == '   1 #include "irx.h"', u.source(0))
    e.touche(F5); e.images(10)
    verif('code de fin', e.messages_d()[-1] == 'programme fini, code 42', e.messages_d())
    e = Essai('', {**c, 'B.C': T + '/B.C'})
    u = Ui(e)
    verif('sans nom : il le demande', u.etat() == 'programme à déboguer (NOM arguments) : _', u.etat())
    e.taper('a x y\n'); e.images(20)
    e.touche(F5); e.images(10)
    verif('le nom tapé, avec ses arguments', e.messages_d() == ['x y', 'programme fini, code 42'], e.messages_d())


def essai_chargement():
    """Réglages, au source rempli jusqu'à 32 Ko : jamais 200 ms d'affilée, l'avancement se voit ; juste aussi quand un
    autre programme lit la carte à chaque image ; Fermer pendant le chargement ; un noyau plus ancien."""
    gros = appli('reglages')
    gros += '/*' + 'remplissage\n' * ((32000 - len(gros)) // 12) + '*/\n'
    c = compile('GROS', gros)
    gene = compile('GENE', '#include "irx.h"\nint main(void) { struct evt e; int f, n; f = fenetre("g", 60, 40); images(f, 1);\n'
                   'while (evenement(f, &e) != FERMER) if (e.type == IMAGE && ouvrir("LANCE.C")) for (n = 0; n < 40 && lire() >= 0; n++) ; return 0; }\n', False)
    lus = []                       # (sans les 32 premiers mots : le pont porte le numéro de sa banque)
    for avec in ((), ('GENE.IRX',)):
        e = Essai.__new__(Essai)
        e.sans_attendre = True
        e.__init__('GROS', {**c, 'GENE.IRX': gene['GENE.IRX'], 'LANCE.C': T + '/GROS.C'}, avec)
        e.place = 1 + len(avec)
        etats, u = [], None
        for _ in range(400):
            e.images(1)
            if u is None:
                if [w for w in e.fenetres() if w[1] == e.place]: e.images(1); u = Ui(e)
                continue
            t = u.etat()
            if not etats or etats[-1] != t: etats.append(t)
            if e.var('etat') == 1: break
        d = [int(x) for x in re.findall(r'DEBUG.IRX a garde la main (\d+) ms', e.uart())]
        print('  ', len(etats), 'états :', etats[:3], '... ; tours de plus de 100 ms :', d)
        verif('chargement : chargé', e.var('etat') == 1 and e.messages_d() == [], (e.var('etat'), e.messages_d()))
        verif('chargement : jamais 200 ms', not any(x >= 200 for x in d), d)
        verif('chargement : avancement', sum(bool(re.fullmatch(r'chargement : GROS\.(IRX|SYM|C) \d+ %', t)) for t in etats) >= 3, etats)
        lus.append([e.var(v) for v in ('nfon', 'nglo', 'nloc', 'nnoms', 'nmots', 'flig')] + [bytes(np.array(e.cpu.sdram[(66 + 16 * e.place + k << 13):(67 + 16 * e.place + k << 13)], dtype=np.uint16)[32:]) for k in (1, 4, 5, 6)])
    verif('chargement : même chose si la carte est lue par un autre', lus[0] == lus[1], (lus[0][:6], lus[1][:6]))
    verif('chargement : toutes les lignes', lus[0][5] == gros.count('\n') + 1, lus[0][5])
    # Fermer au milieu
    e = Essai.__new__(Essai); e.sans_attendre = True
    e.__init__('GROS', c)
    for _ in range(400):
        e.images(1)
        if [w for w in e.fenetres() if w[1] == 1]: break
    e.images(2)
    w = [x for x in e.fenetres() if x[1] == 1][0]
    e.clic_en(w[2] + 8, w[3] - 11, 1, 2); e.clic_en(w[2] + 20, w[3] + 32, 1, 2)
    en_cours = e.var('etat') == 0
    e.images(60)
    verif('Fermer pendant le chargement', en_cours and not e.fenetres(), (en_cours, e.fenetres()))
    # un noyau 0x0F02
    a = symboles(OS + '/noyau.sym')['_n_version']
    o = bytearray(open(OS + '/IRCHYS.IMX', 'rb').read())
    k = 2 + 2 * (a - 0x1000)
    assert o[k:k + 2] == b'\x42\x03'
    o[k + 1] = 2
    open(T + '/VIEUX.IMX', 'wb').write(o)
    e = Essai('GROS', c, noyau=T + '/VIEUX.IMX')
    u = Ui(e)
    verif('noyau 0x0F02 : le message', u.lis(8, 8, 60) == 'Il faut Irchystem 0x0F03 ou plus.', u.lis(8, 8, 60))
    e.touche(0x28); e.images(5)
    verif('noyau 0x0F02 : une touche ferme', not e.fenetres(), e.fenetres())


ENTREE = '#include "irx.h"\nint main(void) {\n    int c, n;\n    n = 0;\n    while ((c = getchar()) >= 0) { n++; putchar(c + 1); }\n    printf("fin %d\\n", n);\n    return n;\n}\n'


def essai_entree():
    """Un programme qui attend getchar(), débogué par un parent qui lui donne son entrée peu à peu : la fenêtre du débogueur vit, F6 l'arrête."""
    donne = compile('LANCE', '#include "irx.h"\nchar s[40];\nint main(void) {\n struct evt e; int f, p, n, code;\n p = lancer_avec("DEBUG.IRX", "LECT", 1); f = fenetre("parent", 100, 40); images(f, 1);\n'
                    ' for (;;) { evenement(f, &e); while (lire_enfant(p, s, 40) > 0) ;\n  if (e.type == TOUCHE && e.touche < 256) { if (e.touche == 27) vers_enfant(p, "", -1); else { s[0] = e.touche; vers_enfant(p, s, 1); } }\n'
                    '  if (e.type == FERMER) return 0; } }\n', False)
    c = compile('LECT', ENTREE)
    os.replace(donne['LANCE.IRX'], T + '/PARENT.IRX')
    e = Essai.__new__(Essai); e.demarre_autre = 'PARENT.IRX'
    e.__init__('', {**c, 'PARENT.IRX': T + '/PARENT.IRX'})
    e.images(30)
    u = Ui(e)
    att = "le programme attend son entrée (F6 : l'arrêter)"
    verif('entrée : prêt', e.var('etat') == 1, (e.fenetres(), e.messages_d()))
    d = u.w(); p = [x for x in e.fenetres() if x[1] == 0][0]
    e.clic_en(d[2] + 300, d[3] + 200); u.w()
    e.touche(F5); e.images(10)
    verif('entrée : état', u.etat() == att, u.etat())
    e.clic_en(d[2] + 300, d[3] + 22 + 16 * 2 + 8); e.images(4)
    verif('entrée : la fenêtre répond', e.var('curl') & 0x1FFF == e.var('vy') + 2, e.var('curl') & 0x1FFF)
    e.touche(F6); e.images(4)
    verif('entrée : F6 arrête', e.var('etat') == 1 and re.match(r'arrêté, dans getchar_irx, ligne 5 de LECT\.C, dans main', ' '.join(e.messages_d())), e.messages_d())
    e.touche(F5); e.images(6)
    verif('entrée : F5 attend de nouveau', u.etat() == att, u.etat())
    # le parent au clavier : son cadre dépasse-t-il ? on le met devant par sa barre
    e.vers(d[2] + 400, d[3] - 11); e.souris(0, 0, 1); e.images(2); e.bouger(300, 120, 1); e.souris(0, 0, 0); e.images(3)
    p = [x for x in e.fenetres() if x[1] == 0][0]
    e.clic_en(p[2] + 20, p[3] + 20)
    e.taper('ab'); e.images(10)
    verif('entrée : lue et rendue', e.messages_d()[-1] == 'bc', e.messages_d())
    e.touche(F6); e.images(6)
    verif('entrée : F6 depuis la fenêtre du parent', e.var('etat') == 1 and e.fenetres()[-1][1] == 1, (e.var('etat'), e.fenetres()))
    e.touche(F5); e.images(6)
    e.clic_en(p[2] + 20, p[3] + 20)
    e.touche(0x29); e.images(15)
    verif('entrée : la fin', e.messages_d()[-2:] == ['fin 2', 'programme fini, code 2'], e.messages_d())


# ---- étape 6 : ccd, le Terminal, l'éditeur, sur la carte entière ----
def essai_chaine():
    """« ccd JEU/F.C » puis « debug » dans le Terminal ; Maj+F6 dans l'éditeur, avec une erreur puis sans ; les outils de l'IM-1, pas ceux du Mac."""
    import shutil
    sys.path.insert(0, RACINE + '/tests/terminal')
    import banc8
    img = T + '/tout.img'
    shutil.copy(OS + '/irchys.img', img)

    def met(n, d):
        open(T + '/mm', 'wb').write(d)
        subprocess.run(['mcopy', '-o', '-i', img, T + '/mm', '::' + n], check=True, env=dict(os.environ, MTOOLS_SKIP_CHECK='1'))
    src = open(ICI + '/fiches.c', encoding='utf-8').read().encode('latin-1')
    met('DEMARRE.TXT', b'TERMINAL.IRX\r\n')
    met('FICHES.C', src)
    met('CASSE.C', b'#include "irx.h"\nint main(void) {\n    int i\n    i = 1;\n    return 7 / (i - 1);\n}\n')

    class Carte(Essai):
        __init__ = banc8.Banc8.__init__
    e = Carte(img)
    e.s1 = symboles(OS + '/debug.sym')
    e.demarrer(); e.images(60)
    e.taper('ccd fiches.c && debug fiches\n')
    for _ in range(80):
        e.images(20)
        if len(e.fenetres()) > 1 and e.var('etat') == 1: break
    verif('ccd puis debug', e.var('etat') == 1 and e.messages_d() == [], (e.fenetres(), e.messages_d()))
    c = compile('FICHES', src.decode('latin-1'))
    fin = e.carte_finale(T + '/fin.img')
    for n in ('FICHES.IRX', 'FICHES.SYM'):
        r = subprocess.run(['mtype', '-i', fin, '::' + n], capture_output=True, env=dict(os.environ, MTOOLS_SKIP_CHECK='1')).stdout
        verif(f'{n} : comme sur le Mac', r == open(f'{T}/{n}', 'rb').read(), (len(r), os.path.getsize(f'{T}/{n}')))
    e.touche(F5); e.images(40)
    verif('la faute', e.messages_d() and e.messages_d()[-1].startswith('accès à 0x0000, dans strcmp'), e.messages_d())
    # Fermer : le Terminal reprend
    w = [x for x in e.fenetres() if x[1] == 1][0]
    e.clic_en(w[2] + 8, w[3] - 11); e.images(4); e.clic_en(w[2] + 20, w[3] + 32); e.images(20)
    verif('fermé', len(e.fenetres()) == 1, e.fenetres())
    # l'éditeur
    e.clic_en(e.fenetres()[0][2] + 300, e.fenetres()[0][3] + 200)
    e.taper('edit casse.c &\n'); e.images(60)
    ed = [x for x in e.fenetres() if x[1] == 1]
    verif("l'éditeur est ouvert", len(ed) == 1, e.fenetres())
    e.touche(F6, (0xE1,)); e.images(400)
    verif('Maj+F6, une erreur : pas de débogueur', len(e.fenetres()) == 2, e.fenetres())
    e.capture(T + '/editeur.png')
    e.touche(0x52) if 0 else None
    e.touche(0x4A, (0xE0,)); e.touche(0x51); e.touche(0x51); e.touche(0x4D); e.taper(';'); e.images(4)
    e.touche(F6, (0xE1,))
    for _ in range(60):
        e.images(20)
        if len(e.fenetres()) > 2: break
    e.images(40)
    e.place = 2
    verif('Maj+F6 : le débogueur', len(e.fenetres()) == 3 and e.var('etat') == 1, (e.fenetres(), e.uart()[-200:]))
    e.touche(F5); e.images(20)
    verif('Maj+F6 : la division par zéro', e.messages_d() == ['division par zéro, ligne 5 de CASSE.C, dans main'], e.messages_d())
    e.capture(T + '/editeur2.png')


if __name__ == '__main__':
    tous = [n[6:] for n in list(globals()) if n.startswith('essai_')]
    for n in sys.argv[1:] or tous:
        t = time.time()
        globals()['essai_' + n]()
        print(f'{n} : {time.time() - t:.0f} s', flush=True)
    print(f'{nb - ko}/{nb} vérifications du débogueur')
    sys.exit(ko != 0)
