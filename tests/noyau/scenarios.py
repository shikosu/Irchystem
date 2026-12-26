#!/usr/bin/env python3
"""scenarios.py : Irchystem dans l'émulateur (tests/noyau/emu.py), scénarios souris et clavier du rapport 05 §12, avec
l'écran comparé au pixel près à une image refaite à part : fenetre() de maquettes/bureau.py (modèle de la carte d'IM-1),
d'après la liste des fenêtres que le TEST tient lui-même (cascade, glisser, ordre, fenêtre active). Le contenu des zones
utiles est pris dans les surfaces de la carte émulée (c'est le programme qui le dessine, pas le noyau).

Mesures (§12.3) : temps du moteur de la carte par image (pointeur seul, grande fenêtre redessinée, grande fenêtre glissée,
deux programmes animés), mots par image, taille du noyau.

Repli 3D sans LINE_V (os/repli3d.s) : tests/noyau/repli3d.py, sommets tirés au hasard et cas limites contre gfx_model.

Lancer (après sh os/faire.sh) :  PYTHONDONTWRITEBYTECODE=1 ../IM-1/.venv/bin/python tests/noyau/scenarios.py
Captures : build/os/sc_*.png ; dernière ligne : « ECHECS : 0 »."""
import os, sys
sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from emu import Machine, symboles, lit, RACINE, IMAGE_CYCLES
sys.path.insert(0, os.path.join(RACINE, 'maquettes'))
sys.path.insert(0, os.path.join(RACINE, 'os'))
import numpy as np
import bureau
import carte_sd

B = os.path.join(RACINE, 'build', 'os')
echecs = 0


def verifie(nom, ok, info=''):
    global echecs
    echecs += not ok
    print(('OK    ' if ok else 'ECHEC ') + nom + ('' if ok else '  ' + info), flush=True)


# ---- ce que le test sait des fenêtres ----
BARRE, BORD = 22, 5


class Fen:
    def __init__(self, titre, w, h, x, y):
        self.titre, self.w, self.h, self.x, self.y = titre, w, h, x, y
        self.W, self.H = (w + 2 * BORD + 1) & ~1, h + BARRE + BORD


class Bureau:
    """Le modèle du test : ordre (du fond vers l'avant), fenêtre active, cascade, pointeur."""

    def __init__(self):
        self.fen = []
        self.active = None
        self.cas = [40, 40]
        self.px, self.py = 640, 360

    def cree(self, titre, w, h):
        W, H = (w + 2 * BORD + 1) & ~1, h + BARRE + BORD
        if self.cas[0] + W > 1280 or self.cas[1] + H > 720:
            self.cas = [40, 40]
        f = Fen(titre, w, h, *self.cas)
        self.cas = [self.cas[0] + 24, self.cas[1] + 24]
        self.fen.append(f)
        self.active = f
        return f

    def sous(self, x, y):
        for f in reversed(self.fen):
            if f.x <= x < f.x + f.W and f.y <= y < f.y + f.H:
                return f
        return None

    def clic(self, x, y):
        f = self.sous(x, y)
        if f:
            self.fen.remove(f)
            self.fen.append(f)
            self.active = f
        return f

    def ferme(self, f):
        self.fen.remove(f)
        if self.active is f:
            self.active = self.fen[-1] if self.fen else None


class Carte(bureau.Carte):
    gras = True

    def texte(self, x, y, t, encre=bureau.NOIR, papier=None, gras=False):
        if y == 3 and gras:                        # le titre, posé par fenetre() en x = (W - 8 n) // 2
            W = 2 * x + 8 * len(t)
            if 8 * len(t) > W - 36:                # v0.3 §7 bis : trop long, coupé, écrit à partir de x = 23 (après le bouton) et x < W - 13
                n = max(W - 36, 0) // 8
                t, x = t[:n], 23
        super().texte(x, y, t, encre, papier, gras and self.gras)


def reference(bu, zones):
    """L'écran attendu (1280 x 720, RGB565) : FOND, les fenêtres de bu du fond vers l'avant (fenetre() de bureau.py, titre
    gras si active), le pointeur. zones[titre] : le contenu de la zone utile (tableau h x largeur paire)."""
    g = Carte()
    ecran = g.surface(1280, 720)
    curs = g.surface(12, len(bureau.CURSEUR))
    for j, l in enumerate(bureau.CURSEUR):
        for i, ch in enumerate(l):
            g.mem[curs[0] + 12 * j + i] = {'X': bureau.BLANC, '.': bureau.NOIR, ' ': bureau.CLE}[ch]
    g.cmd(0x06, 0, bureau.CLE)
    surf = []
    for f in bu.fen:
        def contenu(g, cw, h, z=zones[f.titre]):
            n = cw * h
            a = g.libre - ((n + 1) & ~1)
            g.mem[a:a + n] = z.reshape(-1)
        g.gras = f is bu.active
        s, _ = bureau.fenetre(g, f.w, f.h, f.titre, contenu)
        surf.append((f, s))
    g.cible(ecran)
    g.rect(0, 0, 1280, 720, bureau.FOND)
    for f, s in surf:
        g.copie(s, 0, 0, s[1], s[2], f.x, f.y)
    g.copie(curs, 0, 0, 12, len(bureau.CURSEUR), bu.px, bu.py, cle=1)
    return g.mem[:1280 * 720].reshape(720, 1280).copy()


def png565(chemin, img):
    from PIL import Image
    i = img.astype(np.uint32)
    r, v, b = i >> 11, i >> 5 & 63, i & 31
    Image.fromarray(np.stack([r << 3 | r >> 2, v << 2 | v >> 4, b << 3 | b >> 2], -1).astype(np.uint8)).save(chemin)


# ---- l'émulateur ----
TAILLE_FEN = 313                   # mots d'une struct fen (os/fenetres.c)


class Essai:
    def __init__(self, img, etape=None):
        self.m = Machine(img, etape=etape)
        self.S = symboles(os.path.join(B, 'noyau.sym'))
        self.bu = Bureau()

    def noyau(self, nom, n=None):
        return lit(self.m, self.S, nom, n)

    def fens(self):
        """{titre: (x, y, surface A16, largeur, hauteur)} d'après la mémoire du noyau."""
        a = self.S['_fens']
        mem = self.m.cpu.mem
        r = {}
        self.toutes = []                           # (titre, x, y) de toutes, même de deux fenêtres de même titre
        for i in range(20):
            b = a + TAILLE_FEN * i
            if mem[b]:
                t = ''
                for k in range(41):
                    c = mem[b + 12 + k]
                    if not c:
                        break
                    t += chr(c)
                s = lambda v: (v ^ 0x8000) - 0x8000
                r[t] = (s(mem[b + 2]), s(mem[b + 3]), mem[b + 8] << 16 | mem[b + 9], mem[b + 10], mem[b + 11])
                self.toutes.append((t, s(mem[b + 2]), s(mem[b + 3])))
        return r

    def images(self, n):
        self.m.images(n)

    def va(self, x, y, b=0):
        self.m.souris(x - self.bu.px, y - self.bu.py, b)
        self.bu.px, self.bu.py = x, y
        self.images(4)

    def clic(self, x, y, b=1):
        self.va(x, y)
        self.m.souris(0, 0, b)
        self.images(2)
        self.m.souris(0, 0, 0)
        self.images(4)

    def glisse(self, x, y, dx, dy, pas=8):
        self.va(x, y)
        self.m.souris(0, 0, 1)
        self.images(1)
        for i in range(pas):
            self.m.souris(dx // pas, dy // pas, 1)
            self.images(1)
        self.m.souris(0, 0, 0)
        self.bu.px += dx // pas * pas
        self.bu.py += dy // pas * pas
        self.images(4)

    def compare(self, nom, sans=()):
        """L'écran affiché contre la référence ; sans : titres des fenêtres animées dont la zone est masquée."""
        self.images(4)
        g = self.m.gfx
        base, w, h, _ = g.f16_surface(self.m.cpu.cycles)
        vu = np.array(g.sdram_read(base, 1280 * 720), dtype=np.uint16).reshape(720, 1280)
        fk = self.fens()
        zones = {}
        for t, (x, y, a, lw, lh) in fk.items():
            zones[t] = np.array(g.sdram_read(a, lw * lh), dtype=np.uint16).reshape(lh, lw)
        att = reference(self.bu, zones)
        masque = np.zeros(att.shape, bool)
        for f in self.bu.fen:
            if f.titre in sans:
                masque[f.y + BARRE:f.y + BARRE + f.h, f.x + BORD:f.x + BORD + ((f.w + 1) & ~1)] = True
        diff = (vu != att) & ~masque
        n = int(diff.sum())
        png565(os.path.join(B, 'sc_' + nom + '.png'), vu)
        if n:
            png565(os.path.join(B, 'sc_' + nom + '_attendu.png'), att)
            ys, xs = np.nonzero(diff)
            info = f'{n} pixels differents, de ({xs.min()}, {ys.min()}) a ({xs.max()}, {ys.max()})'
        else:
            info = ''
        pos = sorted(self.toutes)
        attpos = sorted((f.titre, f.x, f.y) for f in self.bu.fen)
        verifie(nom + ' : fenetres du noyau = celles du test', pos == attpos, f'{pos} au lieu de {attpos}')
        verifie(nom + ' : ecran = reference au pixel pres', n == 0, info)

    def mesure(self, n):
        """Moyenne et maximum du temps de la carte (ms) et des mots, sur les n dernières images."""
        im = self.m.mesure.images[-n:]
        t = [a / 25200 for a, b in im]
        return sum(t) / len(t), max(t), sum(b for a, b in im) / len(im)


DEMARRE_ESSAI = 'Carré=CARRE.IRX\nÉcho=ECHO.IRX\nCompteur=COMPTEUR.IRX\n'.encode('latin-1')   # (celui d'avant le rapport 06)


def principal():
    E = Essai(carte_de('essai', ['CARRE.IRX', 'ECHO.IRX', 'COMPTEUR.IRX', 'GRAND.IRX', 'FIL.IRX'], DEMARRE_ESSAI))
    bu = E.bu
    E.images(30)
    carre = bu.cree('Carré', 320, 240)
    echo = bu.cree('Écho', 400, 208)
    cpt = bu.cree('Compteur', 240, 96)
    verifie('demarrage : 3 programmes', E.noyau('etat', 4) == [2, 2, 2, 0], str(E.noyau('etat', 4)))
    E.compare('1_depart', sans=('Compteur',))
    # pause du Compteur (APPUI dans sa zone) : plus rien ne bouge
    E.clic(cpt.x + 50, cpt.y + 60)
    bu.clic(cpt.x + 50, cpt.y + 60)
    E.compare('2_pause')
    # pointeur seul qui bouge sur le fond, puis au-dessus d'une fenêtre
    for i in range(20):
        E.m.souris(7, 3)
        E.images(1)
    bu.px += 140; bu.py += 60
    moy, mx, mots = E.mesure(18)
    verifie(f'pointeur seul sur le fond : carte {moy:.3f} ms par image (max {mx:.3f}), {mots:.0f} mots ; <= 2 ms', mx <= 2)
    E.va(200, 200)
    for i in range(20):
        E.m.souris(3, 2)
        E.images(1)
    bu.px += 60; bu.py += 40
    moy, mx, mots = E.mesure(18)
    verifie(f'pointeur seul sur une fenetre : carte {moy:.3f} ms (max {mx:.3f}), {mots:.0f} mots ; <= 2 ms', mx <= 2)
    E.compare('3_pointeur')
    # activer Carré par sa barre ; le carré suit le pointeur
    E.clic(carre.x + 260, carre.y + 5)
    bu.clic(carre.x + 260, carre.y + 5)
    E.compare('4_activer')
    E.va(carre.x + 120, carre.y + 100)
    E.compare('5_carre')
    # glisser Carré par sa barre
    E.glisse(carre.x + 260, carre.y + 5, 400, 296)
    carre.x += 400; carre.y += 296
    E.compare('6_glisse')
    # Écho : activer, taper
    E.clic(echo.x + 330, echo.y + 180)
    bu.clic(echo.x + 330, echo.y + 180)
    for c in [0x0B, 0x08, 0x0F, 0x0F, 0x12, 0x2C]:          # h e l l o espace
        E.m.touche(c); E.images(1)
    E.m.touche(0x14, mods=(0xE1,)); E.images(1)            # Maj + a (AZERTY : touche Q) = A
    E.m.touche(0x1F); E.images(1)                           # é
    E.m.touche(0x27, mods=(0xE6,)); E.images(1)            # AltGr + à = @
    E.m.touche(0x28); E.images(1)                           # Entrée
    E.m.touche(0x52); E.images(1)                           # flèche haute : <152>
    E.compare('7_echo')
    # Écho glissé à droite : le premier Compteur redevient visible
    E.glisse(echo.x + 300, echo.y + 5, 640, -24)
    echo.x += 640; echo.y -= 24
    E.compare('8_echo_glisse')
    # menu du fond : un clic l'ouvre (il reste ouvert), un clic sur « Compteur » en lance un second
    E.clic(1000, 400, b=2)
    E.m.gfx.save_png(os.path.join(B, 'sc_9_menu.png'), E.m.cpu.cycles)
    verifie('menu ouvert', E.noyau('menu_ouvert') == 1)
    mnom = E.noyau('mnom', 17 * 25)
    lignes = [''.join(chr(c & 255) for c in mnom[25 * i:25 * i + 25]).split('\0')[0] for i in range(E.noyau('mnb') - 2)]
    verifie('menu du fond (v0.7) : DEMARRE.TXT, puis les autres .IRX de la carte', lignes == ['Carr\xe9', '\xc9cho', 'Compteur', 'GRAND', 'FIL'], str(lignes))
    E.clic(1000 + 20, 400 + 4 + 18 * 2 + 9)                # 3e ligne : Compteur
    E.images(10)
    cpt2 = bu.cree('Compteur', 240, 96)
    verifie('menu : second Compteur lancé', E.noyau('etat', 4) == [2, 2, 2, 2], str(E.noyau('etat', 4)))
    # deux programmes animés : le premier Compteur repart (clic dans la partie de sa zone que le second ne cache pas)
    E.clic(cpt.x + 12, cpt.y + 90)
    bu.clic(cpt.x + 12, cpt.y + 90)
    E.images(30)
    moy, mx, mots = E.mesure(20)
    verifie(f'deux Compteur animes : carte {moy:.2f} ms par image (max {mx:.2f}), {mots:.0f} mots', mx <= 16 and mots > 120)
    E.m.gfx.save_png(os.path.join(B, 'sc_10_deux.png'), E.m.cpu.cycles)
    # le second repasse devant (clic sur son bord) ; son bouton du menu ouvre le menu de la fenêtre (v0.7), sous le bouton
    E.clic(cpt2.x + 233, cpt2.y + cpt2.H - 3)
    bu.clic(cpt2.x + 233, cpt2.y + cpt2.H - 3)
    f2 = E.noyau('active')
    E.clic(cpt2.x + 12, cpt2.y + 10)
    mx, my = E.noyau('mx'), E.noyau('my')
    verifie('bouton du menu : menu de la fenetre ouvert, sous le bouton', (E.noyau('menu_ouvert'), E.noyau('mfen'), mx, my) == (1, f2, cpt2.x + 8, cpt2.y + 18),
            str((E.noyau('menu_ouvert'), E.noyau('mfen'), mx, my)))
    # « Mettre en arrière » : derrière les autres, la plus en avant devient active
    E.clic(mx + 20, my + 4 + 9)
    bu.fen.remove(cpt2)
    bu.fen.insert(0, cpt2)
    bu.active = bu.fen[-1]
    verifie('Mettre en arriere : menu ferme, fenetre au fond', E.noyau('menu_ouvert') == 0 and E.noyau('ordre', 1)[0] == f2, str(E.noyau('ordre', 4)))
    E.compare('10b_arriere', sans=('Compteur',))
    # de nouveau devant (par un point de son cadre qu'on voit), son menu, « Fermer » : il sort de main, sa fenêtre se ferme
    x, y = next((x, y) for y in range(cpt2.y + 2, cpt2.y + cpt2.H) for x in range(cpt2.x + 1, cpt2.x + cpt2.W)
                if bu.sous(x, y) is cpt2 and not (cpt2.x + 5 <= x < cpt2.x + 5 + cpt2.w and cpt2.y + 22 <= y < cpt2.y + 22 + cpt2.h)
                and not (cpt2.x + 8 <= x < cpt2.x + 22 and cpt2.y + 5 <= y < cpt2.y + 18))
    E.clic(x, y)
    bu.clic(x, y)
    E.clic(cpt2.x + 12, cpt2.y + 10)
    E.clic(E.noyau('mx') + 20, E.noyau('my') + 4 + 18 + 9)
    E.images(10)
    bu.ferme(cpt2)
    verifie('menu de la fenetre, Fermer : le programme a quitte', E.noyau('etat', 4) == [2, 2, 2, 0], str(E.noyau('etat', 4)))
    E.clic(cpt.x + 12, cpt.y + 90)                          # pause
    bu.clic(cpt.x + 12, cpt.y + 90)
    E.compare('11_ferme')
    # Quitter Irchystem : l'avant-dernière ligne du menu (la dernière : « Éteindre », rapport 11 §4)
    E.clic(1000, 600, b=2)
    my = E.noyau('my')
    mnb = E.noyau('mnb')
    E.clic(1020, my + 4 + 18 * (mnb - 2) + 9)
    E.images(60)
    t = E.m.uart()
    verifie('Quitter Irchystem : retour au moniteur', t.rstrip().endswith('>'), repr(t[-80:]))
    verifie('Quitter Irchystem : GFX_DISP = 0, 640 x 360', E.m.gfx.disp == 0, str(E.m.gfx.disp))
    print(f'noyau : {open(os.path.join(B, "noyau.sym")).readline().strip()}')


def grand():
    """Mesures avec une zone utile de 520 x 520 redessinée à chaque image."""
    img = os.path.join(B, 'grand.img')
    dem = os.path.join(B, 'GRAND.TXT')
    open(dem, 'w').write('GRAND.IRX\n')
    d2 = os.path.join(B, 'tmp_demarre')
    os.makedirs(d2, exist_ok=True)
    os.replace(dem, os.path.join(d2, 'DEMARRE.TXT'))
    carte_sd.fabrique(img, [os.path.join(B, 'IRCHYS.IMX'), os.path.join(d2, 'DEMARRE.TXT'), os.path.join(B, 'GRAND.IRX')])
    E = Essai(img)
    E.images(40)
    g = E.bu.cree('Grand', 520, 520)
    moy, mx, mots = E.mesure(20)
    verifie(f'Grand 520 x 520 redessine a chaque image : carte {moy:.2f} ms (max {mx:.2f}), {mots:.0f} mots ; <= 16 ms', mx <= 16)
    E.glisse(g.x + 300, g.y + 5, 320, 80, pas=16)
    moy, mx, mots = E.mesure(16)
    verifie(f'Grand glisse (et redessine) : carte {moy:.2f} ms (max {mx:.2f}), {mots:.0f} mots', True)
    E.m.gfx.save_png(os.path.join(B, 'sc_grand.png'), E.m.cpu.cycles)
    verifie('Grand : pas de tour de plus de 100 ms', E.noyau('lents') == 0, str(E.noyau('lents')))


def carte_de(nom, fichiers, demarre):
    """Une image de carte SD : IRCHYS.IMX, ces fichiers de build/os, et DEMARRE.TXT."""
    d = os.path.join(B, 'tmp_' + nom)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'DEMARRE.TXT'), 'wb').write(demarre if isinstance(demarre, bytes) else demarre.encode())
    img = os.path.join(B, nom + '.img')
    carte_sd.fabrique(img, [os.path.join(B, 'IRCHYS.IMX'), os.path.join(d, 'DEMARRE.TXT')] + [os.path.join(B, f) for f in fichiers])
    return img


def fil():
    """Les fonctions 3D (n° 22 à 25) : avec LINE_V (carte de l'étape 10) et sans (étape 9 : le noyau projette lui-même et
    trace par LINE), la zone utile de tests/noyau/progs/fil.c doit être la même au pixel près."""
    img = carte_de('fil', ['FIL.IRX'], 'FIL.IRX\n')
    zones = {}
    for etape in (10, 9):
        E = Essai(img, etape)
        E.images(40)
        verifie(f'fil, carte de l\'etape {etape} : carte() = {E.noyau("gcarte")}', E.noyau('gcarte') == (etape >= 10))
        x, y, a, lw, lh = E.fens()['Fil']
        zones[etape] = np.array(E.m.gfx.sdram_read(a, lw * lh), dtype=np.uint16).reshape(lh, lw)
        png565(os.path.join(B, f'sc_fil_{etape}.png'), zones[etape])
    n = int((zones[10] != 0xFFFF).sum())
    d = int((zones[10] != zones[9]).sum())
    verifie(f'fil : {n} pixels dessines avec LINE_V ; sans LINE_V (repli du noyau) : {d} pixels differents', n > 1000 and d == 0)


def repli():
    """Le repli 3D sans LINE_V (os/repli3d.s) contre le calcul de la carte, sommet par sommet : tests/noyau/repli3d.py."""
    import repli3d
    e = repli3d.essai()
    verifie(f'repli 3D sans LINE_V : sommets, traits et file de la carte comme gfx_model ({e} ecarts)', e == 0)


if __name__ == '__main__':
    import emu as _emu
    if not _emu.CA.principal_verifie(_emu.IM1):                 # IM1_CARTE=v2 / v2lv : outils v2 absents -> on le dit et on s'arrête
        sys.exit(2)
    principal()
    grand()
    fil()
    repli()
    print('ECHECS :', echecs)
    sys.exit(echecs != 0)
