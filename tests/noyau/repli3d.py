#!/usr/bin/env python3
"""repli3d.py : le repli 3D du noyau sans LINE_V (os/repli3d.s, rapport 05 §6 n° 24 et 25) comparé au calcul de la carte
(gfx_model : geo_transformer et geo_projeter, rapport 16 §11.1, R24 et R25), sommet par sommet.

Le noyau tourne dans l'émulateur (carte de l'étape 9 : carte() = 0). Puis le test appelle lui-même ses fonctions, comme le
ferait un programme : gmatrice, gvue, gsommet et glignes (et gs_proj, la division, directement). Il lit ce que le noyau a
retenu de chaque sommet et les mots envoyés à la carte (VERTEX, LINE) :
  - sommets tirés au hasard : matrices de rotation, quelconques, extrêmes ; translations, centres et focales quelconques ;
    x, y, z petits, grands, extrêmes (sommes de plus de 2^31, saturation) ;
  - cas limites visés : ze autour de NEAR (ze <= 0, 1, 2, 3), xs et ys juste dedans et juste dehors des 16 bits
    (−2 048 px exactement, 2 048 px), quotient autour de 65 535 ;
  - traits : lignes(i0, i1, i2) au hasard, i2 = i1 compris, sommets utilisables ou non ;
  - la file de la carte : places comptées (glibre) après chaque appel, file pleine, programme qui envoie ses commandes ;
    aucun mot perdu.
Lancer (après sh os/faire.sh) : PYTHONDONTWRITEBYTECODE=1 ../IM-1/.venv/bin/python tests/noyau/repli3d.py [graine] [--noyau IMX --sym SYM]
Dernière ligne : « ECHECS : 0 ». scenarios.py le lance aussi (graine 1)."""
import os, sys, random, argparse
sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from emu import Machine, symboles, RACINE
sys.path.insert(0, os.path.join(RACINE, 'os'))
import carte_sd
import gfx_model as GM

B = os.path.join(RACINE, 'build', 'os')
PILE = 0x7C00                       # le haut de la RAM, comme le vrai noyau : une adresse fixe plus basse finit dans ses variables quand il grossit (vu le 23/12)


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


class Noyau:
    """Le noyau arrêté dans sa boucle ; appel(nom, args) exécute une de ses fonctions et rend R1."""

    def __init__(self, imx, sym):
        d = os.path.join(B, 'tmp_repli3d')
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'DEMARRE.TXT'), 'w').write('\n')
        img = os.path.join(B, 'repli3d.img')
        carte_sd.fabrique(img, ['IRCHYS.IMX=' + imx, os.path.join(d, 'DEMARRE.TXT')])
        self.m = Machine(img, etape=9)
        self.m.images(90)
        self.S = symboles(sym)
        self.cpu = self.m.cpu
        self.magic = self.S['__end'] + 8
        self.zone = self.S['__end'] + 16
        self.cpu.mem[self.magic] = 0x61FF            # B . : on s'arrête là au retour
        self.neuf = '_vsom' in self.S                 # repli3d.s (sinon : le repli en C d'avant)
        self.r = random.Random(0)
        self.compte_faux = 0                          # appels après lesquels glibre (places libres) est faux

    def lit(self, nom, k=0):
        return self.cpu.mem[self.S[nom] + k]

    def appel(self, nom, *args, pas=6000):
        cpu = self.cpu
        sp = PILE - 16
        for k, v in enumerate(args[:3]):
            cpu.r[k + 1] = v & 0xFFFF
        for k, v in enumerate(args[3:]):
            cpu.mem[sp + k] = v & 0xFFFF
        cpu.r[6] = sp
        cpu.r[7] = self.magic
        cpu.pc = self.S[nom]
        n = 0
        while cpu.pc != self.magic:
            self.m.cycles(pas)
            n += 1
            if n > 2000:
                raise RuntimeError(f'{nom} ne revient pas (PC {cpu.pc:04X})')
        return cpu.r[1]

    def matrice(self, m, t):
        for k, v in enumerate(list(m) + list(t)):
            self.cpu.mem[self.zone + k] = v & 0xFFFF
        self.appel('_gmatrice', self.zone, self.zone + 9)

    def vue(self, cx, cy, f):
        self.appel('_gvue', cx, cy, f)

    def place(self):
        """Avant un appel : la place dans la file selon l'un des trois cas de gplace (place connue, file pleine, un programme
        envoie ses commandes) ; rend la vérification du compte, à faire après l'appel avec les mots envoyés."""
        a, b = self.S['_glibre'], self.S['_glibrecmd']
        k = self.r.random()
        self.cpu.mem[a] = 0 if 0.7 <= k < 0.9 else 300
        self.cpu.mem[b] = 1 if k >= 0.9 else 0

        def verifie(mots):
            g = s16(self.cpu.mem[a])
            self.cpu.mem[b] = 0
            return g == 300 - len(mots) if k < 0.7 else 0 <= g <= 1024
        return verifie

    def sommet(self, i, x, y, z, c):
        """gsommet ; rend (utilisable, x en pixels, y en pixels, couleur) et les mots envoyés."""
        g = self.m.gfx
        n0 = len(g.cmd_log)
        v = self.place()
        self.appel('_gsommet', i, x, y, z, c)
        mots = g.cmd_log[n0:]
        self.compte_faux += not v(mots)
        i &= 255
        if self.neuf:
            a = self.S['_vsom'] + 4 * i
            r = (self.cpu.mem[a + 3], s16(self.cpu.mem[a]), s16(self.cpu.mem[a + 1]), self.cpu.mem[a + 2])
        else:
            r = (self.lit('_vok', i), s16(self.lit('_vxs', i)) >> 4, s16(self.lit('_vys', i)) >> 4, self.lit('_vcoul', i))
        return r, mots

    def lignes(self, i0, i1, i2):
        g = self.m.gfx
        n0 = len(g.cmd_log)
        v = self.place()
        self.appel('_glignes', i0, i1, i2)
        mots = g.cmd_log[n0:]
        self.compte_faux += not v(mots)
        return mots


def attendu(m, t, cx, cy, f, x, y, z):
    """(drapeau, x en pixels, y en pixels) d'après gfx_model (K = 256, NEAR = 1)."""
    xe, ye, ze = GM.geo_transformer([s16(v) for v in m], [s16(v) for v in t], s16(x), s16(y), s16(z))
    xs, ys, zs, fl = GM.geo_projeter(xe, ye, ze, s16(cx << 4), s16(cy << 4), f & 0x3FF, 256, 1)
    return fl, (xs >> 4 if fl == GM.FLAG_OK else None), (ys >> 4 if fl == GM.FLAG_OK else None)


EXT = [-32768, -32767, -16385, -16384, -16383, -1, 0, 1, 16383, 16384, 32766, 32767]


def tire_m(r):
    k = r.random()
    if k < 0.4:                                       # rotation (Q2.14)
        import math
        a, b, c = (r.uniform(-math.pi, math.pi) for _ in range(3))
        ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
        R = [[cb * cc, -cb * sc, sb], [sa * sb * cc + ca * sc, -sa * sb * sc + ca * cc, -sa * cb],
             [-ca * sb * cc + sa * sc, ca * sb * sc + sa * cc, ca * cb]]
        e = r.choice([1.0, 1.0, 0.5, 1.9])
        return [max(-32768, min(32767, round(16384 * e * R[i][j]))) for i in range(3) for j in range(3)]
    if k < 0.7:
        return [r.randint(-32768, 32767) for _ in range(9)]
    return [r.choice(EXT) for _ in range(9)]


def tire_v(r):
    k = r.random()
    if k < 0.35:
        return r.randint(-1000, 1000)
    if k < 0.6:
        return r.randint(-16384, 16383)
    if k < 0.85:
        return r.randint(-32768, 32767)
    return r.choice(EXT)


def tire_t(r):
    k = r.random()
    if k < 0.5:
        return r.randint(-2000, 2000)
    if k < 0.8:
        return r.randint(-32768, 32767)
    return r.choice(EXT)


def tire_vue(r):
    k = r.random()
    cx = r.randint(0, 1279) if k < 0.6 else r.randint(-32768, 32767)
    cy = r.randint(0, 719) if k < 0.6 else r.randint(-32768, 32767)
    f = r.choice([0, 1, 1023, 1024, 65535, r.randint(1, 1023), r.randint(1, 1023), r.randint(0, 65535)])
    return cx, cy, f


def essai(graine=1, n=4000, noyau=os.path.join(B, 'IRCHYS.IMX'), sym=os.path.join(B, 'noyau.sym')):
    """Le test entier ; rend le nombre d'échecs (scenarios.py l'appelle aussi)."""
    a = argparse.Namespace(graine=graine, n=n, noyau=noyau, sym=sym)
    r = random.Random(a.graine)
    N = Noyau(a.noyau, a.sym)
    echecs = 0
    vus = {'ok': 0, 'derriere': 0, 'hors': 0}
    print(f'noyau {a.noyau} ; carte() = {N.lit("_gcarte")} ; {"repli3d.s" if N.neuf else "repli en C"}', flush=True)
    if N.lit('_gcarte') & 1:
        print('ECHEC : la carte a LINE_V, le repli ne sert pas')
        print('ECHECS : 1')
        return 1

    def un_sommet(cas, m, t, cx, cy, f, i, x, y, z, c):
        nonlocal echecs
        (ok, px, py, coul), mots = N.sommet(i, x, y, z, c)
        fl, ex, ey = attendu(m, t, cx, cy, f, x, y, z)
        vus['ok' if fl == GM.FLAG_OK else 'derriere' if fl == GM.FLAG_DERRIERE else 'hors'] += 1
        bon = mots == [0x1300 | (i & 255), x & 0xFFFF, y & 0xFFFF, z & 0xFFFF, c & 0xFFFF]
        if fl == GM.FLAG_OK:
            bon = bon and ok == 1 and px == ex and py == ey and coul == c & 0xFFFF
        else:
            bon = bon and ok == 0
        if not bon:
            echecs += 1
            if echecs <= 12:
                print(f'ECHEC {cas} : m={m} t={t} vue=({cx},{cy},{f}) sommet {i}=({x},{y},{z}) : noyau ({ok},{px},{py},{coul:04X}), '
                      f'carte ({fl},{ex},{ey}) ; mots {[hex(w) for w in mots]}', flush=True)
        return fl, ex, ey

    # 1) sommets au hasard, par lots : une matrice et une vue par lot, puis des traits entre les sommets du lot
    lot = 32
    n_traits = 0
    for b in range(a.n // lot):
        m = tire_m(r)
        t = [tire_t(r) for _ in range(3)]
        cx, cy, f = tire_vue(r)
        N.matrice(m, t)
        N.vue(cx, cy, f)
        base = r.randint(0, 255 - lot)
        res = {}
        for k in range(lot):
            i = base + k
            x, y, z = tire_v(r), tire_v(r), tire_v(r)
            if r.random() < 0.5:                      # des sommets devant la caméra : z vers +, x et y modérés
                x, y, z = r.randint(-3000, 3000), r.randint(-3000, 3000), r.randint(1, 32767)
            c = r.randint(0, 65535)
            ii = i | (r.randint(1, 255) << 8) if r.random() < 0.1 else i      # l'octet haut de i est ignoré
            fl, ex, ey = un_sommet('hasard', m, t, cx, cy, f, ii, x, y, z, c)
            res[i] = (fl == GM.FLAG_OK, ex, ey, c & 0xFFFF)
        for k in range(24):
            i0, i1 = r.randint(base, base + lot - 1), r.randint(base, base + lot - 1)
            i2 = i1 if r.random() < 0.3 else r.randint(base, base + lot - 1)
            mots = N.lignes(i0, i1, i2)
            att = []
            for p, q in ((i0, i1),) + (((i1, i2),) if i2 != i1 else ()):
                if res[p][0] and res[q][0]:
                    att += [0x0400, res[p][1] & 0xFFFF, res[p][2] & 0xFFFF, res[q][1] & 0xFFFF, res[q][2] & 0xFFFF, res[p][3]]
            n_traits += len(att) // 6
            if mots != att:
                echecs += 1
                if echecs <= 12:
                    print(f'ECHEC lignes({i0},{i1},{i2}) : {[hex(w) for w in mots]} au lieu de {[hex(w) for w in att]}', flush=True)

    # 2) cas limites, avec la matrice identité (xe = x, ye = y, ze = z) : NEAR, bords des 16 bits, quotient autour de 65 535
    ident = [16384, 0, 0, 0, 16384, 0, 0, 0, 16384]
    N.matrice(ident, [0, 0, 0])
    n_lim = 0
    for b in range(400):
        cx, cy, f = r.choice([(640, 360), (0, 0), (2047, -2048), (-2048, 2047), (r.randint(-2048, 2047), r.randint(-2048, 2047))]) + \
            (r.choice([1, 7, 310, 1023, r.randint(1, 1023)]),)
        N.vue(cx, cy, f)
        ze = r.choice([-32768, -1, 0, 1, 2, 3, 4, 5, r.randint(2, 50), r.randint(2, 32767), 32767])
        vcx, vcy = s16(cx << 4), s16(cy << 4)
        # cible : xs = vcx + q autour de 32 767 (q = 32 767 − vcx), xs autour de −32 768, et q autour de 65 535
        for cible in (32767 - vcx, 32768 + vcx, 65535, 65536, r.randint(0, 70000)):
            if cible < 0:
                continue
            e0 = cible * ze // (16 * f) if f else 0
            for de in (-2, -1, 0, 1, 2):
                for sg in (1, -1):
                    e = max(-32768, min(32767, sg * (e0 + de)))
                    i = n_lim & 255
                    n_lim += 1
                    if r.random() < 0.5:
                        un_sommet('limite x', ident, [0, 0, 0], cx, cy, f, i, e, r.randint(-100, 100), ze, 0x1234)
                    else:
                        un_sommet('limite y', ident, [0, 0, 0], cx, cy, f, i, r.randint(-100, 100), e, ze, 0x4321)

    # 3) la division seule (repli3d.s : gs_proj), sur ses entrées extrêmes
    n_div = 0
    if N.neuf:
        for k in range(6000):
            f = r.choice([0, 1, 1023, r.randint(1, 1023)])
            N.cpu.mem[N.S['_vf']] = f
            e = r.choice([-32768, 32767, -1, 0, 1, r.randint(-32768, 32767), r.randint(-200, 200)])
            ze = r.choice([2, 3, 32767, 32766, r.randint(2, 32767), r.randint(2, 100)])
            N.appel('gs_proj', e, ze, pas=400)
            q, sg = N.cpu.r[1], N.cpu.r[3]
            n = abs(e * f) * 16 + (ze >> 1)
            qa = n // ze
            bon = (sg == 2) if qa > 65535 else (q == qa and sg == (1 if e < 0 else 0))
            n_div += 1
            if not bon:
                echecs += 1
                if echecs <= 12:
                    print(f'ECHEC gs_proj(e={e}, ze={ze}, f={f}) : q={q} signe={sg}, attendu q={qa}', flush=True)

    print(f'{a.n // lot * lot} sommets au hasard et {n_lim} cas limites ({vus["ok"]} utilisables, {vus["derriere"]} derrière, '
          f'{vus["hors"]} hors format) ; {n_traits} traits ; {n_div} divisions seules', flush=True)
    perdus = N.m.gfx.lost
    if N.compte_faux or perdus:
        echecs += 1
        print(f'ECHEC file de la carte : {N.compte_faux} appels avec un compte de places faux ; {perdus} mots perdus', flush=True)
    return echecs


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('graine', nargs='?', type=int, default=1)
    ap.add_argument('--noyau', default=os.path.join(B, 'IRCHYS.IMX'))
    ap.add_argument('--sym', default=os.path.join(B, 'noyau.sym'))
    ap.add_argument('-n', type=int, default=4000, help='sommets tirés au hasard')
    a = ap.parse_args()
    e = essai(a.graine, a.n, a.noyau, a.sym)
    print('ECHECS :', e)
    sys.exit(e != 0)
