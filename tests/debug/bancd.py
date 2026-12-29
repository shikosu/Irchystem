"""bancd.py : le débogueur dans l'émulateur (rapport 38), pour essai_debug.py. Une carte avec DEBUG.IRX, DEBUG.BK2 et les programmes donnés,
compilés ici par ccg et asg ; LANCE.IRX lance « debug LIGNE »."""
import os
import re
import subprocess
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(ICI))
sys.path.insert(0, os.path.join(RACINE, 'tests', 'apps'))
import banc6 as B6                                   # noqa: E402
import numpy as np                                   # noqa: E402
T = os.path.join(RACINE, 'build', 'debogueur')
OS = os.path.join(RACINE, 'build', 'os')
IRX = ['-t', '0xC000', '-d', '0xA000', '-s', 'irx0.s', '-I', os.path.join(RACINE, 'lib'), '-I', os.path.join(RACINE, 'apps')]
F2, F5, F6, F7, F9, F10, F11 = 0x3B, 0x3E, 0x3F, 0x40, 0x42, 0x43, 0x44


def symboles(f):
    return {p[1]: int(p[0], 16) for p in (x.split() for x in open(f, encoding='latin-1')) if len(p) == 2 and re.fullmatch('[0-9A-F]{4}', p[0])}


def appli(nom):
    """Le source d'une application du dépôt."""
    return open(f'{RACINE}/apps/{nom}.c', encoding='utf-8').read()


def compile(nom, source, g=True):
    """NOM.C -> NOM.IRX (et NOM.SYM si g), dans build/debogueur ; rend {nom sur la carte : chemin}."""
    os.makedirs(T, exist_ok=True)
    b = os.path.join(T, nom)
    open(b + '.C', 'w', encoding='latin-1', errors='replace').write(source)
    cc, as_ = ('ccg.mac', 'asg.mac') if g else ('cc.mac', 'as.mac')
    r = subprocess.run([f'{RACINE}/build/{cc}', *IRX, '-o', b + '.s', b + '.C'], capture_output=True, text=True)
    r = r if r.returncode else subprocess.run([f'{RACINE}/build/{as_}', '-s', '-I', f'{RACINE}/lib', b + '.s', b + '.IRX'], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    return {f'{nom}.{e}': f'{b}.{e}' for e in (('IRX', 'SYM', 'C') if g else ('IRX', 'C'))}


class Essai(B6.Banc6):
    def __init__(self, ligne, fichiers, avec=(), natif=False, noyau=OS + '/IRCHYS.IMX'):
        """ligne : « NOM arguments » ; fichiers : ceux de compile() ; avec : lignes de DEMARRE.TXT en plus ; natif : sans le débogueur."""
        if natif:
            n, _, a = ligne.partition(' ')
            lance = f'"{n}.IRX", "{a}"'
        else:
            lance = f'"DEBUG.IRX", "{ligne}"'
        lance = compile('LANCE', '#include "irx.h"\nint main(void) { lancer_avec(%s, 0); return 0; }\n' % lance, False)
        apps = {'LANCE.IRX': lance['LANCE.IRX'], 'DEBUG.IRX': OS + '/DEBUG.IRX', 'DEBUG.BK2': OS + '/DEBUG.BK2', **fichiers}
        super().__init__(noyau, apps, [self.demarre_autre or 'LANCE.IRX', *avec], nom='debogueur')
        self.s1 = symboles(OS + '/debug.sym')
        self.s2 = symboles(OS + '/debug2.sym')
        self.demarrer()
        if not self.sans_attendre: self.images(60)

    # ---- la mémoire du débogueur (place 1 : LANCE a pris la 0) ----
    place = 1
    sans_attendre, demarre_autre = False, None
    def var(self, nom, n=1, i=0):
        a = self.s1['_' + nom] - 0xA000 + i
        m = [self.cpu.sdram[((65 + 16 * self.place) << 13) + a + k] for k in range(n)]
        return m if n > 1 else m[0]

    def texte(self, nom, i=0):
        a = self.s1['_' + nom] - 0xA000 + i
        o = ''
        while (c := self.cpu.sdram[((65 + 16 * self.place) << 13) + a]) and len(o) < 200:
            o += chr(c & 255)
            a += 1
        return o

    def messages_d(self):
        return [self.texte('msgs', 88 * k) for k in range(self.var('mnb'))]

    def capture(self, chemin):
        from PIL import Image
        e = self.ecran()
        im = np.dstack([e >> 16 & 255, e >> 8 & 255, e & 255]).astype(np.uint8)
        Image.fromarray(im).save(chemin)

    def taper(self, texte):
        for c in texte:                              # « < » et « > » : la touche à droite de Maj gauche, que banc.py ne cherche pas
            if c in '<>': self.touche(0x64, (0xE1,) if c == '>' else ())
            else: super().taper(c)

    # ---- les fenêtres, telles que le noyau les tient ----
    def fenetres(self):
        """[(numéro, place, x, y, large, haut)], du fond vers l'avant ; x, y : la zone utile."""
        n = self.sn = getattr(self, 'sn', None) or symboles(OS + '/noyau.sym')
        a = sorted(n.values())
        t = (a[a.index(n['_fens']) + 1] - n['_fens']) // 20
        m = self.cpu.mem
        r = []
        for k in range(m[n['_nordre']]):
            f = m[n['_ordre'] + k]
            w = [m[n['_fens'] + t * f + i] for i in range(8)]
            r.append((f, w[1], w[2] + 5, w[3] + 22, w[4], w[5]))
        return r

    def zone(self, w):
        return self.ecran()[w[3]:w[3] + w[5], w[2]:w[2] + w[4]]

    def vers(self, x, y):
        n = self.sn = getattr(self, 'sn', None) or symboles(OS + '/noyau.sym')
        s = lambda v: v - 65536 if v & 0x8000 else v
        for _ in range(3):
            self.bouger(x - s(self.cpu.mem[n['_px']]), y - s(self.cpu.mem[n['_py']]))
            self.images(2)

    def clic_en(self, x, y, b=1, duree=3):
        self.vers(x, y)
        self.clic(b, duree)
