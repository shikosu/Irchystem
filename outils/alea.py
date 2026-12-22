#!/usr/bin/env python3
"""Test aléatoire de cc : fabrique des programmes C, calcule lui-même leur sortie sur 16 bits, les compile
avec cc et as, les exécute dans build/emu et compare.

  alea.py [-n programmes] [-g première graine] [-j processus] [-v]     (défaut : 2000 programmes)
  alea.py -m graine        montre le programme et ne le teste pas

Chaque morceau de programme est produit deux fois : en C et en Python. En Python une valeur est toujours
gardée entre 0 et 65535 ; le type (i int, u unsigned, c char) dit comment la lire.
Un programme fautif est gardé dans build/alea/."""
import argparse, os, random, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from commun_test import *

T = os.path.join(BUILD, 'alea')
S = lambda x: (x ^ 0x8000) - 0x8000

def divs(a, b):
    if not b: return 0xFFFF
    a, b = S(a), S(b); q = abs(a) // abs(b)
    return (-q if (a < 0) != (b < 0) else q) & 0xFFFF
def rems(a, b):
    if not b: return a
    a, b = S(a), S(b); r = abs(a) % abs(b)
    return (-r if a < 0 else r) & 0xFFFF
def divu(a, b): return a // b if b else 0xFFFF
def remu(a, b): return a % b if b else a

NOMT = {'i': 'int', 'u': 'unsigned', 'c': 'char'}
BORDS = [0, 1, 2, 3, 5, 7, 8, 9, 10, 15, 16, 30, 31, 32, 33, 48, 63, 64, 100, 127, 128, 255, 256, 257, 640, 1000, 0x1234,
         32766, 32767, 0x8000, 0x8001, 0xFFE0, 0xFFDF, 0xFFE1, 0xFF00, 0xFFF0, 0xFFFE, 0xFFFF]

class Prog:
    def __init__(s, graine):
        s.r = random.Random(graine)
        s.nb = 0
        s.fonctions = []           # (nom, type rendu, types des paramètres, pure)
        s.glob = []                # variables simples globales : (C, Python, type, écrivable)
        s.tabs = []                # tableaux : (C, Python, type, taille = 2^n)
        s.structs = []             # accès « g.a », « p->a »

    def neuf(s, p='v'):
        s.nb += 1
        return f'{p}{s.nb}'

    def cst(s):
        r = s.r
        v = r.choice(BORDS) if r.random() < .5 else r.randrange(20) if r.random() < .6 else r.randrange(65536)
        return s.lit(v)

    def lit(s, v):
        r = s.r
        if v < 0x8000:
            k = r.random()
            if k < .1 and 32 < v < 127 and v not in (39, 92): return f"'{chr(v)}'", str(v), 'i'
            if k < .3: return f'0x{v:X}', str(v), 'i'
            if k < .35: return f'{v}u', str(v), 'u'
            return str(v), str(v), 'i'
        if v != 0x8000 and r.random() < .7: return f'(-{0x10000 - v})', str(v), 'i'
        return (f'0x{v:X}' if r.random() < .5 else str(v)), str(v), 'u'

    # --- expressions : (texte C, texte Python, type)
    def conv(s, a, b): return 'i' if a[2] == b[2] == 'i' else 'u'

    def bin(s, o, a, b):
        t = s.conv(a, b)
        c = f'({a[0]} {o} {b[0]})'
        A, B = a[1], b[1]
        if o in '+-*&|^': return c, f'(({A}{o}{B})&65535)', t
        if o == '/': return c, f'{"divs" if t == "i" else "divu"}({A},{B})', t
        if o == '%': return c, f'{"rems" if t == "i" else "remu"}({A},{B})', t
        if o == '<<': return c, f'(({A}<<({B}&15))&65535)', 'i' if a[2] == 'i' else 'u'
        if o == '>>':
            if a[2] == 'i': return c, f'((S({A})>>({B}&15))&65535)', 'i'
            return c, f'({A}>>({B}&15))', 'u'
        if t == 'i' and o not in ('==', '!='): A, B = f'S({A})', f'S({B})'
        return c, f'(1 if {A}{o}{B} else 0)', 'i'

    def feuille(s, env):
        r = s.r
        k = r.random()
        v = env['vars'] + s.glob
        if k < .55 and v:
            x = r.choice(v)
            return x[0], x[1], x[2]
        if k < .7 and (env['tabs'] or s.tabs):
            return s.case(env, 0)[:3]
        if k < .76 and s.structs + env['structs']:
            x = r.choice(s.structs + env['structs'])
            return x[0], x[1], x[2]
        return s.cst()

    def case(s, env, prof):        # une case de tableau, indice toujours dedans
        r = s.r
        c, p, t, n = r.choice(env['tabs'] + s.tabs)
        if r.random() < .3:
            i = r.randrange(n)
            return (f'{c}[{i}]' if r.random() < .7 else f'*({c} + {i})'), f'{p}[{i}]', t
        i = s.expr(env, prof - 1) if prof > 0 else s.feuille2(env)
        d = r.choice((0, 0, 0, 1, 2)) if n > 4 else 0
        if d: return f'{c}[({i[0]} & {n // 2 - 1}) + {d}]', f'{p}[({i[1]}&{n // 2 - 1})+{d}]', t
        return f'{c}[{i[0]} & {n - 1}]', f'{p}[{i[1]}&{n - 1}]', t
    def feuille2(s, env):
        v = env['vars'] + s.glob
        if not v: return s.cst()
        x = s.r.choice(v)
        return x[0], x[1], x[2]

    def expr(s, env, prof):
        r = s.r
        if prof <= 0 or r.random() < .12: return s.feuille(env)
        k = r.random()
        if k < .50:
            o = r.choice(['+', '+', '+', '-', '-', '-', '*', '*', '&', '|', '^', '/', '%', '<<', '>>'])
            a = s.expr(env, prof - 1)
            b = s.cst() if r.random() < (.8 if o in '/%<<>>' else .35) else s.expr(env, prof - 1)
            if r.random() < .06: a, b = b, a
            return s.bin(o, a, b)
        if k < .62:
            return s.bin(r.choice(['<', '>', '<=', '>=', '==', '!=']), s.expr(env, prof - 1),
                         s.cst() if r.random() < .5 else s.expr(env, prof - 1))
        if k < .69:
            a, b = s.expr(env, prof - 1), s.expr(env, prof - 1)
            if r.random() < .5: return f'({a[0]} && {b[0]})', f'(1 if {a[1]} and {b[1]} else 0)', 'i'
            return f'({a[0]} || {b[0]})', f'(1 if {a[1]} or {b[1]} else 0)', 'i'
        if k < .75:
            a, b, c = s.expr(env, prof - 1), s.expr(env, prof - 1), s.expr(env, prof - 1)
            return f'({a[0]} ? {b[0]} : {c[0]})', f'({b[1]} if {a[1]} else {c[1]})', s.conv(b, c)
        if k < .82:
            a = s.expr(env, prof - 1)
            o = r.choice('-~!')
            if o == '!': return f'(!{a[0]})', f'(0 if {a[1]} else 1)', 'i'
            return f'({o}{a[0]})', f'(({o}{a[1]})&65535)', 'i' if a[2] == 'i' else 'u'
        if k < .86:
            a = s.expr(env, prof - 1); t = r.choice('iuc')
            return f'(({NOMT[t]}){a[0]})', a[1], t
        if k < .90:
            a, b = s.expr(env, prof - 1), s.expr(env, prof - 1)
            if r.random() < .5: return f'mulhu({a[0]}, {b[0]})', f'({a[1]}*{b[1]}>>16)', 'u'
            return f'mulh({a[0]}, {b[0]})', f'((S({a[1]})*S({b[1]})>>16)&65535)', 'i'
        if k < .95 and env['appels']:
            f = [f for f in s.fonctions if f[3]]
            if f: return s.appel(env, r.choice(f), prof - 1)
        if env['tabs'] or s.tabs: return s.case(env, prof - 1)
        return s.feuille(env)

    def appel(s, env, f, prof):
        a = [s.expr(env, prof if len(f[2]) < 4 else 0) for _ in f[2]]
        nom = f[0]
        if s.r.random() < .15 and len(f[2]) == 2 and f[2] == ['i', 'i'] and f[1] == 'i':
            nom = f'tabf[{s.r.choice((0, 1))}]' if 0 else nom
        return f'{nom}({", ".join(x[0] for x in a)})', f'{f[0]}({",".join(x[1] for x in a)})', f[1]

    # --- instructions : rendent (lignes C, lignes Python) déjà indentées
    def lval(s, env):
        r = s.r
        k = r.random()
        v = [x for x in env['vars'] + s.glob * (not env['pure']) if x[3]]
        if k < .7 and v:
            x = r.choice(v)
            return x[0], x[1], x[2]
        t = env['tabs'] + s.tabs * (not env['pure'])
        t = [x for x in t if len(x) == 4]
        if k < .9 and t:
            sv = s.tabs; s.tabs = [] if env['pure'] else sv
            c = s.case(env, 1)
            s.tabs = sv
            return c
        st = env['structs'] + s.structs * (not env['pure'])
        if st:
            x = r.choice(st)
            return x[0], x[1], x[2]
        if v:
            x = r.choice(v)
            return x[0], x[1], x[2]
        return None

    def bloc(s, env, n, prof, ind):
        env = dict(env, vars=list(env['vars']), tabs=list(env['tabs']), structs=list(env['structs']))
        c, p = [], []
        for _ in range(n):
            a, b = s.instr(env, prof, ind)
            c += a; p += b
        return c, p or [ind + 'pass']

    def instr(s, env, prof, ind):
        r = s.r
        k = r.random()
        I = ind + ' '
        if k < .14:                                 # déclaration
            t = r.choice('iiiuc'); v = s.neuf()
            e = s.expr(env, 2)
            env['vars'].append((v, v, t, 1))
            if r.random() < .12:                    # son adresse est prise
                q = s.neuf('p')
                env['vars'].append((f'*{q}', v, t, 1))
                return [f'{ind}{NOMT[t]} {v} = {e[0]};', f'{ind}{NOMT[t]} *{q} = &{v};'], [f'{ind}{v}={e[1]}']
            return [f'{ind}{NOMT[t]} {v} = {e[0]};'], [f'{ind}{v}={e[1]}']
        if k < .18:                                 # tableau local
            t = r.choice('iu'); v = s.neuf('t'); n = r.choice((2, 4, 8, 16, 32))
            e = [s.expr(env, 1) for _ in range(r.randrange(1, min(n, 6) + 1))]
            env['tabs'].append((v, v, t, n))
            return [f'{ind}{NOMT[t]} {v}[{n}] = {{ {", ".join(x[0] for x in e)} }};'], [f'{ind}{v}=[{",".join(x[1] for x in e)}]+[0]*{n - len(e)}']
        if k < .22 and s.tabs + env['tabs'] and not env['pure']:            # pointeur sur un tableau
            c, p, t, n = r.choice(env['tabs'] + s.tabs); v = s.neuf('p')
            if n >= 4:
                m = n // 2; d = r.randrange(n - m + 1)
                env['tabs'].append((v, f'V({p},{d})' if 0 else f'{v}', t, m))
                return [f'{ind}{NOMT[t]} *{v} = {r.choice((f"{c} + {d}", f"&{c}[{d}]"))};'], [f'{ind}{v}=Vue({p},{d})']
        if prof > 0:
            if k < .34:
                a = s.expr(env, 2)
                c1, p1 = s.bloc(env, r.randrange(1, 4), prof - 1, I)
                c, p = [f'{ind}if ({a[0]}) {{'] + c1 + [ind + '}'], [f'{ind}if {a[1]}:'] + p1
                if r.random() < .5:
                    c1, p1 = s.bloc(env, r.randrange(1, 4), prof - 1, I)
                    c = c[:-1] + [ind + '} else {'] + c1 + [ind + '}']; p += [ind + 'else:'] + p1
                return c, p
            if k < .38 and s.grilles and not env['pure'] and not env['boucles']:
                c, p = s.parcours(env, I)
                return [ind + '{'] + c + [ind + '}'], [ind + 'if 1:'] + p
            if k < .46 and env['boucles'] < 3: return s.boucle(env, prof, ind)
            if k < .51: return s.switch(env, prof, ind)
        if k < .56 and env['saut']:                 # break, continue, return sous condition
            a = s.expr(env, 1)
            j = r.choice(['break', 'continue', 'return'])
            b, cc = env['saut']
            if j == 'break' and b: return [f'{ind}if ({a[0]}) break;'], [f'{ind}if {a[1]}:'] + [I + x for x in b]
            if j == 'continue' and cc: return [f'{ind}if ({a[0]}) continue;'], [f'{ind}if {a[1]}:'] + [I + x for x in cc]
            if env['rend']:
                e = s.expr(env, 2)
                return [f'{ind}if ({a[0]}) return {e[0]};'], [f'{ind}if {a[1]}: return {e[1]}']
        if k < .64 and not env['pure'] and env['appels']:                   # appel à effet
            f = [f for f in s.fonctions]
            if f:
                f = r.choice(f); a = s.appel(env, f, 1); l = [x for x in env['vars'] if x[3]]
                if l and r.random() < .8:
                    x = r.choice(l)
                    return [f'{ind}{x[0]} = {a[0]};'], [f'{ind}{x[1]}={a[1]}']
                return [f'{ind}{a[0]};'], [f'{ind}{a[1]}']
        l = s.lval(env)
        if not l: return [], []
        if k < .74:                                 # ++ --
            o = r.choice(['++', '--'])
            x = f'{l[1]}=({l[1]}{o[0]}1)&65535'
            lc = f'({l[0]})' if l[0][0] == '*' else l[0]
            w = [v for v in env['vars'] if v[3] and v[1] not in l[1]]
            if w and r.random() < .5:
                w = r.choice(w)
                if r.random() < .5: return [f'{ind}{w[0]} = {lc}{o};'], [f'{ind}_t={l[1]};{x};{w[1]}=_t']
                return [f'{ind}{w[0]} = {o}{l[0]};'], [f'{ind}_t=({l[1]}{o[0]}1)&65535;{l[1]}=_t;{w[1]}=_t']
            return [f'{ind}{lc}{o};' if r.random() < .5 else f'{ind}{o}{l[0]};'], [ind + x]
        if k < .86:                                 # x op= e
            o = r.choice(['+', '-', '*', '&', '|', '^', '<<', '>>', '/', '%', '+', '-'])
            e = s.expr(env, 2) if r.random() < .6 else s.cst()
            return [f'{ind}{l[0]} {o}= {e[0]};'], [f'{ind}{l[1]}={s.bin(o, l, e)[1]}']
        e = s.expr(env, 3)
        w = [v for v in env['vars'] if v[3] and v[1] not in l[1]]
        if w and r.random() < .1:
            w = r.choice(w)
            return [f'{ind}{l[0]} = {w[0]} = {e[0]};'], [f'{ind}{w[1]}={e[1]};{l[1]}={w[1]}']
        return [f'{ind}{l[0]} = {e[0]};'], [f'{ind}{l[1]}={e[1]}']

    def boucle(s, env, prof, ind):
        r = s.r
        i = s.neuf('i'); n = r.choice((1, 2, 3, 4, 7)); I = ind + ' '
        t = r.choice('iiu')
        g = s.neuf('_b')
        e2 = dict(env, vars=env['vars'] + [(i, i, t, 0)], boucles=env['boucles'] + 1, saut=([f'{g}=1', 'break'], ['continue']))
        forme = r.randrange(8)
        def corps():
            c, p = s.bloc(e2, r.randrange(1, 4), prof - 1, I)
            return c, [f'{ind} {g}=0', f'{ind} for _ in (0,):'] + [' ' + x for x in p] + [f'{ind} if {g}: break']
        T = NOMT[t]
        if forme == 0:
            d = r.choice((0, 0, 1, 5, 40, 1000)); m = d + n; pas = r.choice((1, 1, 2, 3))
            c, p = corps()
            op = f'{i} < {m}' if r.random() < .6 else f'{i} <= {m - 1}' if r.random() < .5 else f'{m} > {i}'
            st = f'{i}++' if pas == 1 else f'{i} += {pas}'
            return [f'{ind}for ({T} {i} = {d}; {op}; {st}) {{'] + c + [ind + '}'], [f'{ind}{i}={d}', f'{ind}while {i}<{m}:'] + p + [f'{ind} {i}+={pas}']
        if forme == 1:                              # vers le bas, avec signe
            t = 'i'; e2['vars'][-1] = (i, i, t, 0)
            c, p = corps()
            return [f'{ind}for (int {i} = {n}; {i} >= 0; {i}--) {{'] + c + [ind + '}'], [f'{ind}{i}={n}', f'{ind}while S({i})>=0:'] + p + [f'{ind} {i}=({i}-1)&65535']
        if forme == 2:                              # while (n--)
            c, p = corps()
            return [f'{ind}{T} {i} = {n};', f'{ind}while ({i}--) {{'] + c + [ind + '}'], [f'{ind}{i}={n}', f'{ind}while 1:', f'{ind} _t={i};{i}=({i}-1)&65535', f'{ind} if not _t: break'] + p
        if forme == 3:                              # do … while
            c, p = corps()
            return ([f'{ind}{T} {i} = 0;', ind + 'do {'] + c + [f'{ind}}} while (++{i} < {n});'],
                    [f'{ind}{i}=0', f'{ind}while 1:'] + p + [f'{ind} {i}+=1', f'{ind} if not {i}<{n}: break'])
        if forme == 4:                              # borne calculée
            e = s.expr(env, 1); m = s.neuf()
            c, p = corps()
            return ([f'{ind}int {m} = {e[0]} & 7;', f'{ind}for ({T} {i} = 0; {i} != {m}; ++{i}) {{'] + c + [ind + '}'],
                    [f'{ind}{m}={e[1]}&7', f'{ind}{i}=0', f'{ind}while {i}!={m}:'] + p + [f'{ind} {i}+=1'])
        if forme == 6:                              # un test juste devant la boucle
            a = s.expr(env, 1); b = s.expr(env, 1); u = r.choice(('&&', '||'))
            c1, p1 = s.bloc(env, r.randrange(1, 3), prof - 1, I)
            c, p = corps()
            return ([f'{ind}{T} {i} = {n};', f'{ind}if ({a[0]} {u} {b[0]}) {{'] + c1 + [f'{ind}}}', f'{ind}while ({i}) {{', f'{ind} --{i};'] + c + [ind + '}'],
                    [f'{ind}{i}={n}', f'{ind}if {a[1]} {"and" if u == "&&" else "or"} {b[1]}:'] + p1 + [f'{ind}while {i}:', f'{ind} {i}-=1'] + p)
        if forme == 7:                              # un switch entre au milieu de la boucle
            a = s.expr(env, 1); f = s.neuf('_f')
            c, p = corps()
            e3 = dict(e2, saut=([f'{g}=1', 'break'], [f'{g}=2', 'break']))
            c1, p1 = s.bloc(e3, r.randrange(1, 3), prof - 1, I)
            return ([f'{ind}{T} {i} = 0;', f'{ind}switch (!({a[0]})) {{ case 1:', f'{ind}while ({i} < {n}) {{', f'{ind} {i}++;', ind + ' {'] + c1 + [ind + ' }', f'{ind} case 0:', ind + ' {'] + c + [ind + ' }', ind + '} }'],
                    [f'{ind}{i}=0', f'{ind}{f}=1 if {a[1]} else 0', f'{ind}while {f} or {i}<{n}:', f'{ind} if not {f}:', f'{ind}  {i}+=1', f'{ind}  {g}=0', f'{ind}  for _ in (0,):'] + ['  ' + x for x in p1]
                    + [f'{ind}  if {g}==1: break', f'{ind}  if {g}==2: continue', f'{ind} {f}=0'] + p)
        c, p = corps()                              # boucle sans fin, sortie au milieu
        return ([f'{ind}{T} {i} = 0;', ind + ('while (1) {' if r.random() < .5 else 'for (;;) {'), f'{ind} if ({i} == {n}) break;', f'{ind} {i} = {i} + 1;'] + c + [ind + '}'],
                [f'{ind}{i}=0', f'{ind}while 1:', f'{ind} if {i}=={n}: break', f'{ind} {i}+=1'] + p)

    def terme(s, idx, n):          # un indice de 0 à n - 1, tiré des compteurs (nom, plus petit, plus grand)
        r = s.r
        l = []
        for x, bas, haut in idx:
            for a, b in ((1, 0), (1, 0), (1, 1), (1, 2), (1, -1), (2, 0), (2, 1), (3, 0)):
                if 0 <= a * bas + b and a * haut + b < n: l.append((x, a, b))
        if not l or r.random() < .1: return str(r.randrange(n))
        x, a, b = r.choice(l)
        t = x if a == 1 else r.choice((f'{x} * {a}', f'({x} << 1)' if a == 2 else f'{a} * {x}'))
        return t if not b else f'{t} {"+" if b > 0 else "-"} {abs(b)}'
    def grille(s, idx, rang):      # une case des grands tableaux : (C, Python, type)
        r = s.r
        k = r.random()
        if rang and k < .2:
            w = s.terme(idx, rang[2])
            return f'{rang[0]}[{w}]', f'{rang[1]}[{w}]', 'i'
        if k < .55:
            n, h, l = r.choice(s.grilles)
            u, w = s.terme(idx, h), s.terme(idx, l)
            return f'{n}[{u}][{w}]', f'{n}[({u})*{l}+({w})]', 'i'
        if k < .85:
            u = s.terme(idx, 6)
            f = r.randrange(4)
            if f < 2: return f'EL[{u}].{"ab"[f]}', f'EL[({u})*7+{f}]', 'iu'[f]
            w = s.terme(idx, 5)
            return f'EL[{u}].t[{w}]', f'EL[({u})*7+2+({w})]', 'i'
        u, w = s.terme(idx, 7), s.terme(idx, 9)
        return f'LG[({u}) * 9 + {w}]', f'LG[({u})*9+({w})]', 'u'
    def parcours(s, env, ind, idx=(), rang=None):
        """Boucles emboîtées sur des tableaux à deux dimensions et des tableaux de struct."""
        r = s.r
        i = s.neuf('i'); g = s.neuf('_b'); I = ind + ' '
        d = r.choice((0, 0, 0, 0, 1, 2)); pas = r.choice((1, 1, 1, 1, 2, 3)); n = r.choice((1, 2, 3, 4, 5))
        idx = list(idx) + [(i, d, d + pas * (n - 1))]
        dehors = r.random() < .3
        T = r.choice(('int', 'int', 'unsigned'))
        env = dict(env, vars=env['vars'] + [(i, i, 'i' if dehors or T == 'int' else 'u', 0)])
        c, p = [], []
        def une():
            v = [x for x in env['vars'] if x[3]]
            a = s.grille(idx, rang)
            b = s.grille(idx, rang) if r.random() < .6 else s.expr(dict(env, appels=False), 1)
            k = r.random()
            if k < .4 and v:
                x = r.choice(v); o = r.choice('+-^')
                return [f'{I}{x[0]} {o}= {a[0]};'], [f'{I}{x[1]}=({x[1]}{o}{a[1]})&65535']
            if k < .55: return [f'{I}{a[0]}++;'], [f'{I}{a[1]}=({a[1]}+1)&65535']
            if k < .65: return [f'{I}if ({a[0]} {r.choice(("==", "!="))} {b[0]}) {a[0]} = {r.randrange(99)};'], None
            return [f'{I}{a[0]} = {b[0]};'], [f'{I}{a[1]}={b[1]}']
        def quelques(m):
            for _ in range(m):
                a, b = une()
                if b: c.extend(a); p.extend(b)
        if len(idx) < 3 and r.random() < .6:
            quelques(r.randrange(2))
            rg = rang
            if r.random() < .4:
                q = s.neuf('q'); n1, h, l = r.choice(s.grilles); u = s.terme(idx, h); rg = (q, q, l)
                c.append(f'{I}int *{q} = {n1}[{u}];'); p.append(f'{I}{q}=Vue({n1},({u})*{l})')
            a, b = s.parcours(env, I, idx, rg)
            c += a; p += b
            quelques(r.randrange(2))
        else: quelques(r.randrange(1, 5))
        if r.random() < .25:
            a = s.grille(idx, rang); k = r.randrange(len(c) + 1) if len(idx) == 3 else len(c)
            q = r.choice(('break', 'continue'))
            c.append(f'{I}if ({a[0]} == {r.randrange(3)}) {q};'); p += [f'{I}if {a[1]}=={c[-1].split("== ")[-1][0]}: {g}={1 if q == "break" else 0}']
            if q == 'break': p.append(f'{I}if {g}: break')
            else: c.pop(); p.pop()
        if not p: p = [I + 'pass']
        h = d + pas * n
        test = r.choice((f'{i} < {h}', f'{i} < {h}', f'{i} <= {h - 1}', f'{i} != {h}'))
        pp = f'{i}++' if pas == 1 else f'{i} += {pas}'
        tete = [f'{ind}for ({T if not dehors else ""} {i} = {d}; {test}; {pp}) {{']
        fin = []; pf = []
        if dehors:
            tete = [f'{ind}int {i};'] + tete
            v = [x for x in env['vars'] if x[3]]
            if v and r.random() < .6: x = r.choice(v); fin = [f'{ind}{x[0]} += {i};']; pf = [f'{ind}{x[1]}=({x[1]}+{i})&65535']
        return tete + c + [ind + '}'] + fin, [f'{ind}{g}=0', f'{ind}{i}={d}', f'{ind}while {i}<{h}:'] + p + [f'{ind} {i}+={pas}'] + pf

    def switch(s, env, prof, ind):
        r = s.r
        I = ind + ' '
        n = r.choice((1, 2, 3, 5, 9, 14))
        base = r.choice((0, 0, 1, -3, 100, 40000, 32760))
        ecart = r.choice((1, 1, 2, 3)) if r.random() < .7 else r.choice((50, 1000))
        vals = r.sample(range(base, base + max(n * ecart, n)), n)
        e = s.expr(env, 1)
        if r.random() < .8: e = s.bin('+', s.bin('&', e, s.lit(15)), s.lit(base & 0xFFFF))
        x, k, f = s.neuf('_s'), s.neuf('_k'), s.neuf('_c')
        cont = env['saut'][1] if env['saut'] else None
        e2 = dict(env, saut=(['break'], [f'{f}=1', 'break'] if cont else None))
        ordre = vals + (['d'] if r.random() < .7 else [])
        r.shuffle(ordre)
        c, p = [f'{ind}switch ({e[0]}) {{'], [f'{ind}{x}={e[1]}', f'{ind}{k}={{{",".join(f"{v & 0xFFFF}:{ordre.index(v)}" for v in vals)}}}.get({x},{ordre.index("d") if "d" in ordre else len(ordre)})',
                                            f'{ind}{f}=0', f'{ind}for _ in (0,):']
        for j, v in enumerate(ordre):
            c.append(f'{ind}default:' if v == 'd' else f'{ind}case {v if v < 32768 else hex(v)}:')
            if r.random() < .15: continue
            c1, p1 = s.bloc(e2, r.randrange(1, 3), prof - 1, I)
            c.append(ind + '{'); c += c1; c.append(ind + '}')
            p.append(f'{ind} if {k}<={j}:'); p += [' ' + y for y in p1]
            if r.random() < .8:
                c.append(I + 'break;'); p.append(f'{ind}  break')
        p.append(f'{ind} pass')
        if cont: p += [f'{ind}if {f}:'] + [I + y for y in cont]
        return c + [ind + '}'], p

    def programme(s):
        r = s.r
        c, p = ['#include "libc.h"'], []
        for _ in range(r.randrange(0, 5)):
            t = r.choice('iiuc'); v = s.neuf('g')
            i = s.cst() if r.random() < .5 else None
            if i: i = s.lit(int(i[1]))
            c.append(f'{NOMT[t]} {v}{" = " + i[0] if i else ""};'); p.append(f'{v}={i[1] if i else 0}')
            s.glob.append((v, v, t, 1))
        for _ in range(r.randrange(0, 4)):
            t = r.choice('iu'); v = s.neuf('T'); n = r.choice((2, 4, 8, 16, 64, 128))
            if r.random() < .5:
                l = [r.choice(BORDS) if r.random() < .3 else r.randrange(65536) for _ in range(r.randrange(1, min(n, 9) + 1))]
                c.append(f'{NOMT[t]} {v}[{n}] = {{ {", ".join(s.lit(x)[0] for x in l)} }};'); p.append(f'{v}={l}+[0]*{n - len(l)}')
            else: c.append(f'{NOMT[t]} {v}[{n}];'); p.append(f'{v}=[0]*{n}')
            s.tabs.append((v, v, t, n))
        if r.random() < .5:
            ch = [(s.neuf('f'), r.choice('iuc')) for _ in range(r.randrange(1, 6))]
            na = r.choice((0, 4, 8))
            c.append('struct st { ' + ' '.join(f'{NOMT[t]} {n};' for n, t in ch) + (f' int tb[{na}];' if na else '') + ' };')
            for v in ('sa', 'sb'):
                c.append(f'struct st {v};'); p.append(f'{v}={{{",".join(f"{chr(39)}{n}{chr(39)}:0" for n, t in ch)}}}')
                for n, t in ch: s.structs.append((f'{v}.{n}', f'{v}["{n}"]', t))
                if na: p.append(f'{v}_tb=[0]*{na}'); s.tabs.append((f'{v}.tb', f'{v}_tb', 'i', na))
            c.append('struct st *ps = &sa;'); p.append('ps=[sa]')
            for n, t in ch: s.structs.append((f'ps->{n}', f'ps[0]["{n}"]', t))
        s.grilles = []
        if r.random() < .5:
            s.grilles = [('MA', 6, 5), ('MB', 5, 8), ('MC', 7, 11)]
            c += ['struct el { int a; unsigned b; int t[5]; };', 'int MA[6][5], MB[5][8], MC[7][11];', 'struct el EL[6];', 'unsigned LG[63];']
            p += ['MA=[0]*30', 'MB=[0]*40', 'MC=[0]*77', 'EL=[0]*42', 'LG=[0]*63']
        for _ in range(r.randrange(1, 6)):
            nom = s.neuf('fn'); t = r.choice('iiu'); pa = [r.choice('iiuc') for _ in range(r.choice((0, 1, 1, 2, 2, 3, 3, 4, 6)))]
            pure = r.random() < .5
            args = [s.neuf('a') for _ in pa]
            env = dict(vars=[(a, a, q, 1) for a, q in zip(args, pa)], tabs=[], structs=[], pure=pure, appels=r.random() < .6, boucles=0,
                       saut=(None, None), rend=1)
            c1, p1 = s.bloc(env, r.randrange(1, 9), r.choice((0, 1, 2, 3)), ' ')
            for _ in range(r.choice((0, 0, 1, 1, 2))):      # tests de garde au début : sortie avant le cadre
                if not args: break
                a = r.choice(list(zip(args, pa))); b = r.choice(list(zip(args, pa)))
                k = s.cst()
                g = s.bin(r.choice(['<', '>=', '==', '!=', '<=']), (a[0], a[0], a[1]), k)
                e = r.choice([(b[0], b[0]), s.cst()[:2], (f'{b[0]} + 1', f'({b[0]}+1)&65535'), (f'{a[0]} - {b[0]}', f'({a[0]}-{b[0]})&65535')])
                c1 = [f' if ({g[0]}) return {e[0]};'] + c1; p1 = [f' if {g[1]}: return {e[1]}'] + p1
            e = s.expr(env, 3)
            c += [f'{NOMT[t]} {nom}({", ".join(f"{NOMT[q]} {a}" for a, q in zip(args, pa)) or "void"}) {{'] + c1 + [f' return {e[0]};', '}']
            g = [x[1] for x in s.glob]
            p += [f'def {nom}({",".join(args)}):'] + ([f' global {",".join(g)}'] if g else []) + p1 + [f' return {e[1]}']
            s.fonctions.append((nom, t, pa, pure))
        c += ['void sortie(unsigned v) {', ' int i;', ' for (i = 12; i >= 0; i -= 4) putchar("0123456789ABCDEF"[v >> i & 15]);', ' putchar(10);', '}', 'int main(void) {', ' int i;']
        for q, n in (('MA', 30), ('MB', 40), ('MC', 77), ('EL', 42), ('LG', 63)) if s.grilles else ():
            c.append(f' for (i = 0; i < {n}; i++) ((int *){q})[i] = i * {n * 263} ^ {n};'); p.append(f'for i in range({n}): {q}[i]=(i*{n * 263}^{n})&65535')
        for f in s.fonctions:
            for _ in range(2):
                a = [s.cst() for _ in f[2]]
                c.append(f' sortie({f[0]}({", ".join(x[0] for x in a)}));'); p.append(f'sortie({f[0]}({",".join(x[1] for x in a)}))')
        for g in s.glob: c.append(f' sortie({g[0]});'); p.append(f'sortie({g[1]})')
        for t in s.tabs: c.append(f' for (i = 0; i < {t[3]}; i++) sortie({t[0]}[i]);'); p.append(f'for i in range({t[3]}): sortie({t[1]}[i])')
        if s.grilles:
            c.insert(c.index('void sortie(unsigned v) {'), 'int resume(int *q, int n) { int h = 0; while (n--) h = h * 31 + *q++; return h; }')
            p.append('def resume(q):\n h=0\n for x in q: h=(h*31+x)&65535\n return h')
            for q, n in (('MA', 30), ('MB', 40), ('MC', 77), ('EL', 42), ('LG', 63)): c.append(f' sortie(resume((int *){q}, {n}));'); p.append(f'sortie(resume({q}))')
        for x in s.structs: c.append(f' sortie({x[0]});'); p.append(f'sortie({x[1]})')
        return '\n'.join(c + [' return 0;', '}', '']), '\n'.join(p)

class Vue:                         # un pointeur au milieu d'un tableau
    def __init__(s, t, d): s.t, s.d = (t.t, t.d + d) if isinstance(t, Vue) else (t, d)
    def __getitem__(s, i): return s.t[s.d + i]
    def __setitem__(s, i, v): s.t[s.d + i] = v

class Trop(Exception): pass

def modele(p, maxi=200000):
    out = []
    n = [0]
    def suivi(f, ev, arg):
        n[0] += 1
        if n[0] > maxi: raise Trop
        return suivi
    env = dict(S=S, divs=divs, rems=rems, divu=divu, remu=remu, Vue=Vue, sortie=lambda v: out.append(f'{v & 0xFFFF:04X}\n'))
    code = compile(p, 'modele', 'exec')
    sys.settrace(suivi)
    try: exec(code, env)
    finally: sys.settrace(None)
    return ''.join(out)

def essai(graine, options=()):
    c, p = Prog(graine).programme()
    try: ref = modele(p)
    except Trop: return graine, None, 'trop long'
    b = os.path.join(T, f'a{graine}')
    open(b + '.c', 'w').write(c)
    def lance(*a):
        try: return subprocess.run(a, capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired: return subprocess.CompletedProcess(a, 98, '', 'trop long')
    r = lance(CC, *options, '-I', os.path.join(RACINE, 'lib'), '-o', b + '.s', b + '.c')
    if r.returncode == 1 and ('trop longue' in r.stdout or 'trop grande' in r.stdout): return graine, None, r.stdout
    if r.returncode: return graine, False, 'cc : ' + (r.stdout + r.stderr)[:300]
    r = lance(AS, '-I', os.path.join(RACINE, 'lib'), b + '.s', b + '.imx')
    if r.returncode: return graine, False, 'as : ' + (r.stdout + r.stderr)[:300]
    r = lance(EMU, *options, '-n', '30000000', b + '.imx')
    if r.stdout != ref or r.returncode:
        a, z = ref.split('\n'), r.stdout.split('\n')
        i = next((i for i, (x, y) in enumerate(zip(a, z)) if x != y), min(len(a), len(z)))
        return graine, False, f'ligne {i + 1} : attendu {a[i:i + 1]}, obtenu {z[i:i + 1]} {r.stderr.strip()[:200]}'
    for e in ('.c', '.s', '.imx'): os.unlink(b + e)
    return graine, True, ''

if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('-n', type=int, default=2000); a.add_argument('-g', type=int, default=1); a.add_argument('-j', type=int, default=2)
    a.add_argument('-m', type=int); a.add_argument('-e', type=int, default=10, help='arrêt après e échecs')
    a.add_argument('-a', action='store_true', help='ancien cœur : cc -a, et emu -a refuse LWX, SWX, SLLI…')
    a = a.parse_args()
    os.makedirs(T, exist_ok=True)
    if a.m is not None:
        c, p = Prog(a.m).programme(); print(c); print('"""'); print(p); print('"""'); sys.exit()
    ok = ko = passe = 0
    with ProcessPoolExecutor(a.j) as ex:
        for g, r, m in ex.map(essai, range(a.g, a.g + a.n), [('-a',) if a.a else ()] * a.n, chunksize=8):
            if r is None: passe += 1
            elif r: ok += 1
            else:
                ko += 1; print(f'graine {g} : {m}', flush=True)
                if ko >= a.e: break
        ex.shutdown(cancel_futures=True)
    print(f'{ok} programmes justes, {ko} faux, {passe} trop longs, non testés (graines {a.g} à {a.g + a.n - 1})')
    sys.exit(ko != 0)
