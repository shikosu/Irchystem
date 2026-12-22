#!/usr/bin/env python3
"""Tests de cc (contrat 02 §8, points 1 et 3).

  test_cc.py            tout
  test_cc.py -r         sans im1emu (rapide : build/emu seulement)
  test_cc.py nom…       ces programmes seulement

Chaque tests/c/nom.c est compilé par cc et as, puis lancé dans build/emu (mémoire remplie de déchets,
registres rendus vérifiés) ; une deuxième fois avec cc -a (ancien cœur, sans LWX, SWX, SLLI…) dans
emu -a, et cette version-là dans im1emu.py avec le vrai moniteur et une carte SD (« run nom.imx »).
À côté : nom.attendu (sortie), nom.args (arguments), nom.gfx (mots envoyés à la carte graphique),
nom.code (code rendu, 0 par défaut)."""
import glob, os, re, subprocess, sys
from commun_test import *

C = os.path.join(RACINE, 'tests', 'c')
T = os.path.join(BUILD, 'tests')
LIB = os.path.join(RACINE, 'lib')
nb = ko = 0

def verif(nom, ok, detail=''):
    global nb, ko
    nb += 1
    if not ok:
        ko += 1
        print('ECHEC', nom, detail)
    return ok

def lit(nom, defaut=''):
    f = os.path.join(C, nom)
    return open(f, encoding='utf-8').read() if os.path.exists(f) else defaut

def compile(src, b, *options):
    for f in (b + '.s', b + '.imx'):
        if os.path.exists(f): os.unlink(f)
    r = subprocess.run([CC, *options, '-I', LIB, '-I', C, '-o', b + '.s', src], capture_output=True, text=True)
    if r.returncode or r.stdout or r.stderr: return r.stdout + r.stderr
    r = subprocess.run([AS, '-I', LIB, b + '.s', b + '.imx'], capture_output=True, text=True)
    if r.returncode: return r.stdout + r.stderr
    return ''

def programmes(noms, *a):
    """a = ('-a',) : ancien cœur, pour cc et pour emu ; le résultat va dans build/tests/a/."""
    faits, d, x = [], os.path.join(T, 'a') if a else T, ' (-a)' if a else ''
    os.makedirs(d, exist_ok=True)
    for n in noms:
        b = os.path.join(d, n)
        m = compile(os.path.join(C, n + '.c'), b, *a)
        if not verif(n + x + ' (compilation)', not m, m): continue
        faits.append(n)
        r = subprocess.run([EMU, *a, '-n', '50000000', '-g', b + '.gfx', b + '.imx', *lit(n + '.args').split()],
                           capture_output=True, text=True, cwd=T)
        c, n = n, n + x
        att = lit(c + '.attendu')
        verif(n, r.stdout == att, f'\n--- attendu\n{att}--- obtenu\n{r.stdout}{r.stderr}')
        verif(n + ' (code)', r.returncode == int(lit(c + '.code', '0')), f'{r.returncode} {r.stderr}')
        g = lit(c + '.gfx')
        if g: verif(n + ' (carte graphique)', open(b + '.gfx').read().split() == g.split(), open(b + '.gfx').read().replace('\n', ' '))
    return faits

def moniteur(noms):
    """Les mêmes (version -a : im1emu.py est l'ancien cœur), lancés par le vrai moniteur depuis une carte SD,
    dans im1emu.py (12 par carte)."""
    os.chdir(IM1); os.makedirs('build', exist_ok=True)
    from fs_test_util import make_image, load_card
    import fat_img, gfx_card
    img = os.path.join(T, 'carte.img')
    while noms:
        lot, noms = noms[:12], noms[12:]
        make_image(img, size_mb=40)
        f = fat_img.load(img)
        for i, n in enumerate(lot): f.put(f'T{i}.IMX', open(os.path.join(T, 'a', n + '.imx'), 'rb').read())
        fat_img.save(f, img)
        s = im1emu.Session('monitor_uart.hex', im1emu.SDCard(load_card(img)), gfx=gfx_card.GfxCard())
        for i, n in enumerate(lot):
            try: o = s.line(f'run t{i}.imx {" ".join(lit(n + ".args").split())}'.strip(), 200_000_000)
            except TimeoutError as e:
                verif(n + ' (im1emu)', False, str(e)[:300])
                break
            o = o[o.index('\n') + 1:o.rindex('> ')]        # sans la commande ni l'invite
            att = lit(n + '.attendu')
            verif(n + ' (im1emu)', o.strip('\n') == att.strip('\n'), f'\n--- attendu\n{att}--- obtenu\n{o}')

ERREURS = [      # source, ligne, message
    ('int main(void) {\n int a\n a = 1;\n}', 2, "';' attendu"),
    ('int main(void) {\n int a;\n a = b;\n}', 3, 'nom inconnu : b'),
    ('int main(void) {\n f(1);\n}', 2, 'nom inconnu : f'),
    ('int f(int a) { return a; }\nint main(void) {\n return f(1, 2);\n}', 3, "nombre d'arguments"),
    ('int main(void) {\n return 1 +;\n}', 2, 'expression attendue'),
    ('int main(void) {\n 3 = 4;\n}', 2, 'affectation impossible'),
    ('int main(void) {\n int a;\n int a;\n}', 3, 'deja declare : a'),
    ('int a;\nchar *a;\nint main(void) { }', 2, 'deja declare : a'),
    ('int f(void) { return 1; }\nint f(void) { return 2; }', 2, 'deja declare : f'),
    ('int main(void) {\n break;\n}', 2, 'break'),
    ('int main(void) {\n case 1: ;\n}', 2, 'case'),
    ('int main(void) {\n switch (1) {\n case 1: ;\n case 1: ;\n }\n}', 4, 'case en double'),
    ('int main(void) {\n switch (1) {\n default: ;\n default: ;\n }\n}', 4, 'default en double'),
    ('int main(void) {\n int a[2];\n a = 0;\n}', 3, 'affectation impossible'),
    ('struct s { int x; };\nint main(void) {\n struct s a;\n return a.y;\n}', 4, 'champ inconnu : y'),
    ('int main(void) {\n int a;\n return a.y;\n}', 3, 'struct attendue'),
    ('int main(void) {\n int a;\n return *a;\n}', 3, 'pointeur attendu'),
    ('int main(void) {\n int a;\n return a[1];\n}', 3, 'tableau attendu'),
    ('int main(void) {\n int a;\n return a(1);\n}', 3, "ce n'est pas une fonction"),
    ('struct s;\nstruct s g;\nint main(void) { }', 2, 'taille inconnue'),
    ('struct s { int a; };\nstruct s { int b; };', 2, 'struct deja definie'),
    ('int t[0];', 1, 'taille invalide'),
    ('int a = 1;\nint t[a];', 2, 'constante attendue'),
    ('int t[2] = { 1, 2, 3 };', 1, 'trop de valeurs'),
    ('int a;\nint b = a;', 2, 'constante attendue'),
    ('int main(void) {\n return "abc;\n}', 2, 'guillemet'),
    ("int main(void) {\n return 'ab';\n}", 2, 'apostrophe'),
    ('int main(void) {\n /* jamais fini\n\n}\n', 2, 'commentaire'),
    ('int main(void) {\n return 0x12G;\n}', 2, 'nombre invalide'),
    ('int main(void) {\n return 70000;\n}', 2, 'nombre trop grand'),
    ('int main(void) {\n return 1 @ 2;\n}', 2, 'caractere invalide'),
    ('\n#ifdef X\nint a;\n', 3, '#endif attendu'),
    ('#define F(x) x\n', 1, 'macro a parametres'),
    ('\n#pragma x\n', 2, 'directive'),
    ('\n\n#include "rien.h"\n', 3, 'fichier introuvable : rien.h'),
    ('int x;\n', 1, 'main manquante'),
    ('void f(void) {\n return 1;\n}', 2, 'void'),
    ('int f(void) {\n return;\n}', 2, 'valeur attendue'),
    ('void f(void) { }\nint main(void) {\n return f();\n}', 3, 'void'),
    ('int main(void) {\n if (1) {\n  int a;\n', 3, "'}' attendu"),
    ('int main(void) {\n int a;\n if a) a = 1;\n}', 3, "'(' attendu"),
    ('int main(void) {\n do ; until (1);\n}', 2, "'while' attendu"),
    ('int main(void) {\n int a; return &3;\n}', 2, 'adresse impossible'),
    ('int main(void) {\n\n unsigned long a;\n}', 3, "';' attendu"),
    ('float x;', 1, 'type attendu'),
    ('int f(int) {\n return 1; }', 1, 'nom de parametre attendu'),
    ('struct s { int a; };\nstruct s f(void);\n', 2, 'struct interdite'),
    ('int main(void) {\n goto fin;\n}', 2, 'nom inconnu : goto'),
]

def erreurs():
    b = os.path.join(T, 'erreur')
    for src, l, msg in ERREURS:
        open(b + '.c', 'w').write(src)
        m = compile(b + '.c', b)
        ok = re.search(rf'erreur\.c:{l}: ', m) and msg in m and m.count('\n') == 1 and not os.path.exists(b + '.s')
        verif(f'erreur « {src[:50]!r} »', ok, f': attendu ligne {l} « {msg} », obtenu {m!r}')
    # une erreur dans un fichier inclus porte le nom et la ligne de ce fichier, puis on revient au bon endroit
    open(os.path.join(T, 'inc.h'), 'w').write('int a;\nint b;\n')
    open(b + '.c', 'w').write('\n#include "inc.h"\n\nint c = z;\n')
    verif('ligne juste après un #include', 'erreur.c:4: ' in compile(b + '.c', b, '-I', T))
    open(os.path.join(T, 'inc.h'), 'w').write('int a;\n\nint b = z;\n')
    verif('erreur dans un #include', 'inc.h:3: ' in compile(b + '.c', b, '-I', T))

def sorties():
    """Le fichier produit : programme.s ou -o ; jamais un fichier d'entrée (un second argument n'est plus la sortie :
    « cc prog.c autre.s » écrasait autre.s)."""
    b = os.path.join(T, 'sortie')
    open(b + '.c', 'w').write('int main(void) { return 0; }\n')
    autre = os.path.join(T, 'autre.s')
    open(autre, 'w').write('; a garder\n')
    for f in (b + '.s', os.path.join(T, 'x.s')):
        if os.path.exists(f): os.unlink(f)
    lance = lambda *a: subprocess.run([CC, '-I', LIB, *a], capture_output=True, text=True)
    r = lance(b + '.c', autre)
    verif('cc prog.c autre.s : refusé, autre.s intact', r.returncode != 0 and open(autre).read() == '; a garder\n'
          and not os.path.exists(b + '.s'), r.stdout + r.stderr)
    r = lance(b + '.c')
    verif('cc prog.c : prog.s', r.returncode == 0 and os.path.exists(b + '.s'), r.stdout + r.stderr)
    r = lance('-o', os.path.join(T, 'x.s'), b + '.c')
    verif('cc -o x.s prog.c : x.s', r.returncode == 0 and os.path.exists(os.path.join(T, 'x.s')), r.stdout + r.stderr)
    r = lance('-o', b + '.c', b + '.c')
    verif('cc -o prog.c prog.c : refusé, prog.c intact', r.returncode != 0 and 'return 0' in open(b + '.c').read(), r.stdout + r.stderr)
    r = lance('-o', b.upper()[:-6] + 'SORTIE.C', b + '.c')
    verif('cc -o PROG.C prog.c (majuscules, FAT32) : refusé', r.returncode != 0 and 'return 0' in open(b + '.c').read(), r.stdout + r.stderr)
    r = lance('-s', autre, '-o', autre, b + '.c')
    verif('cc -s autre.s -o autre.s : refusé', r.returncode != 0 and open(autre).read() == '; a garder\n', r.stdout + r.stderr)

if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if x[0] != '-']
    os.makedirs(T, exist_ok=True)
    noms = a or sorted(os.path.basename(f)[:-2] for f in glob.glob(os.path.join(C, '*.c')))
    faits = programmes(noms)
    print(f'{len(faits)} programmes compilés sur {len(noms)}')
    faits = programmes(noms, '-a')
    print(f'{len(faits)} programmes compilés avec -a (ancien cœur) sur {len(noms)}')
    if not a: erreurs(); print(f'{len(ERREURS) + 2} erreurs essayées'); sorties()
    if '-r' not in sys.argv: moniteur(faits)
    print(f'{nb - ko}/{nb} vérifications de cc')
    sys.exit(ko != 0)
