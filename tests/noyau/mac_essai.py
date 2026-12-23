#!/usr/bin/env python3
"""mac_essai.py : essai du noyau sur le Mac (rapport 05 §12.1), sans émulateur.

Le noyau est compilé par clang (tests/noyau/mac_essai.c inclut os/noyau.c sans IM1) avec les vérifications d'adresses
(-fsanitize) ; des suites d'ordres tirées au hasard (fenêtres créées, fermées, placées, glissées et activées à la souris,
dessins dans les zones, pointeur) le font travailler ; le journal des commandes de la carte est rejoué dans gfx_model
(le modèle exact de la carte d'IM-1), et après chaque image l'écran affiché est comparé au pixel près à l'image refaite
par fenetre() de maquettes/bureau.py, d'après la liste des fenêtres que CE script tient (scenarios.Bureau). Le menu d'une
fenêtre (v0.7 : « Mettre en arrière », « Fermer ») y est ouvert, choisi, fermé par Échap ou à côté ; le test le dessine
lui-même (classe Menu, d'après l'aspect du menu de fenetres.c que le contrat fixe : le banc ne vérifie que la logique).

Puis les files d'événements : des suites au hasard de poste/prendre (avec des rafales qui remplissent les files), contre
un modèle des règles du §8 (v0.2) écrit ici d'après le contrat : chaque événement rendu doit être celui du modèle.

Fenêtres et textes sont essayés deux fois : comme sur l'ancienne carte (un BLIT par caractère), puis comme sur la carte v2
(rapport 05 v0.8 §10.2 : SET_TEXT et GLYPH, BLIT pour les caractères coupés), rejouée dans le modèle v2 d'IM-1-gfx
(outils/gfx_model.py, Moteur(v2=True)) : l'image doit être la même, au pixel près, que celle de bureau.py.

Lancer :  PYTHONDONTWRITEBYTECODE=1 ../IM-1/.venv/bin/python tests/noyau/mac_essai.py [graine] [suites]"""
import importlib.util, os, random, subprocess, sys
sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import numpy as np
from scenarios import Bureau, reference, png565, BARRE, BORD, RACINE, B, bureau
import gfx_model as gm

PROG = os.path.join(B, 'mac_essai')
GFX_V2 = '/Users/shikosu/Documents/IM-1-gfx/outils/gfx_model.py'    # le modèle de la carte v2 (lu seulement)
_gm2 = None


def modele_v2():
    global _gm2
    if _gm2 is None:
        spec = importlib.util.spec_from_file_location('gfx_model_v2', GFX_V2)
        _gm2 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_gm2)
    return _gm2
POLICE = gm.load_font(os.path.join(RACINE, 'build', 'im1k', 'font_ref.hex'))
CURSEUR = ['X           ', 'XX          ', 'X.X         ', 'X..X        ', 'X...X       ', 'X....X      ', 'X.....X     ',
           'X......X    ', 'X.......X   ', 'X........X  ', 'X.....XXXXX ', 'X..X..X     ', 'X.X X..X    ', 'XX  X..X    ',
           'X    X..X   ', '     X..X   ', '      XX    ']
echecs = 0


def verifie(nom, ok, info=''):
    global echecs
    echecs += not ok
    if not ok or os.environ.get('BAVARD'):
        print(('OK    ' if ok else 'ECHEC ') + nom + ('' if ok else '  ' + info), flush=True)
    return ok


def construit():
    src = [os.path.join(ICI, 'mac_essai.c')] + [os.path.join(RACINE, 'os', n) for n in ('noyau.c', 'fenetres.c', 'entrees.c', 'gpu.c', 'lancer.c', 'sd.c', 'fat.c', 'moniteur.h', 'outil.c', 'mac.h')]
    if not os.path.exists(PROG) or max(os.path.getmtime(s) for s in src) > os.path.getmtime(PROG):
        subprocess.run(['clang', '-std=gnu99', '-O1', '-g', '-fsanitize=address,undefined', '-Wall', '-Wno-parentheses', '-Werror',
                        '-I', os.path.join(RACINE, 'os'), '-I', os.path.join(RACINE, 'lib'), '-o', PROG, src[0]], check=True)


class Rejoue:
    """Le journal du noyau dans gfx_model (v2 : celui d'IM-1-gfx) : l'écran affiché après chaque image ; mots[code] : les mots
    envoyés, par code de commande ; texte : les mots de chaque texte() (entre les lignes T et t du journal)."""

    def __init__(self, v2=False):
        self.mem = np.zeros(1 << 22, dtype=np.uint16)
        self.m = modele_v2().Moteur(self.mem, v2=True) if v2 else gm.Moteur(self.mem)
        self.vue = 0
        self.mots = {}
        self.texte = None

    def ligne(self, l):
        p = l.split()
        if p[0] == 'P':
            h, lo, encre, papier = (int(v, 16) for v in p[1:])
            a = h << 16 | lo
            img = np.full((256, 128), papier, dtype=np.uint16)
            for c in range(256):
                for y in range(16):
                    o = POLICE[c * 16 + y]
                    for x in range(8):
                        if o >> (7 - x) & 1:
                            img[(c >> 4) * 16 + y, (c & 15) * 8 + x] = encre
            self.mem[a:a + 128 * 256] = img.reshape(-1)
        elif p[0] == 'M':
            a = int(p[1], 16) << 16 | int(p[2], 16)
            for j, r in enumerate(CURSEUR):
                for i, ch in enumerate(r):
                    self.mem[a + 12 * j + i] = {'X': 0xFFFF, '.': 0, ' ': 0xF81F}[ch]
        elif p[0] == 'C':
            return True
        elif p[0] == 'T':
            self.texte = 0
        elif p[0] == 't':
            self.textes.append(self.texte)
            self.texte = None
        else:
            w = [int(v, 16) for v in p]
            self.mots[w[0] >> 8] = self.mots.get(w[0] >> 8, 0) + len(w)
            if self.texte is not None:
                self.texte += len(w)
            self.m.execute(w)
            if w[0] >> 8 == 0x07:
                self.vue = w[1] << 16 | w[2]
        return False

    def ecran(self):
        return self.mem[self.vue:self.vue + 1280 * 720].reshape(720, 1280).copy()


class Noyau:
    """Le programme mac_essai : on lui écrit des ordres, il répond ; le journal est relu au fur et à mesure."""

    def __init__(self, v2=False):
        self.j = os.path.join(B, 'mac_journal%s.txt' % ('_v2' if v2 else ''))
        self.p = subprocess.Popen([PROG, self.j] + (['v2'] if v2 else []), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.r = Rejoue(v2)
        self.r.textes = []
        self.lu = 0
        self.surf = {}                             # fenêtre -> (adresse de la surface, largeur paire)

    def ordre(self, o, reponse=False):
        self.p.stdin.write(o + '\n')
        self.p.stdin.flush()
        if reponse:
            return self.p.stdout.readline().split()

    def image(self):
        """Une composition ; rend l'écran affiché, d'après le journal."""
        self.ordre('C')
        r = self.ordre('Q', True)               # attend que l'ordre C soit fait
        with open(self.j) as f:
            f.seek(self.lu)
            while True:
                l = f.readline()
                if not l:
                    break
                if not l.endswith('\n'):
                    break
                self.lu = f.tell()
                self.r.ligne(l)
        return r

    def fin(self):
        self.p.stdin.close()
        self.p.wait()
        return self.p.returncode


# ---- le modèle du test pour la souris : ce qu'un appui fait (rapport 05 §7, §8 et les choix du noyau, voir Écarts) ----
def borne(f):
    f.x = min(max(f.x, 32 - f.W), 1280 - 32)
    f.y = min(max(f.y, 0), 720 - BARRE)


MENU_FEN = ['Mettre en arri\xe8re', 'Fermer']


class Menu:
    """Le menu d'une fenêtre (§7 bis, v0.7), ouvert par un appui sur son bouton : coin haut gauche en (x + 8, y + 18) du
    cadre, décalé pour rester à l'écran. Aspect du menu de fenetres.c : bord noir, fond GRIS, filets CLAIR en haut et à
    gauche, lignes de 18 px à partir de y + 4, texte en x + 8 ; la ligne sous le pointeur sur SOMBRE, texte blanc."""

    def __init__(self, f, px, py):
        self.f = f
        self.l = max(8 * len(t) + 16 for t in MENU_FEN)
        self.h = 4 + 18 * len(MENU_FEN) + 4
        self.x = max(min(f.x + 8, 1280 - self.l), 0)
        self.y = max(min(f.y + 18, 720 - self.h), 0)
        self.choix = self.ligne(px, py)

    def ligne(self, x, y):
        y -= self.y + 4
        if not self.x + 4 <= x < self.x + self.l - 4 or not 0 <= y < 18 * len(MENU_FEN):
            return -1
        return y // 18

    def point(self, rnd, i):
        return rnd.randint(self.x + 4, self.x + self.l - 5), rnd.randint(self.y + 4 + 18 * i, self.y + 21 + 18 * i)

    def dessine(self, att, bu):
        """Le menu sur l'écran attendu att, puis le pointeur par-dessus."""
        g = bureau.Carte()
        e = g.surface(1280, 720)
        g.mem[:1280 * 720] = att.reshape(-1)
        g.cmd(0x06, 0, bureau.CLE)                 # la clé des BLIT du texte
        g.cible(e)
        x, y, l, h = self.x, self.y, self.l, self.h
        g.rect(x, y, l, h, bureau.NOIR)
        g.rect(x + 1, y + 1, l - 2, h - 2, bureau.GRIS)
        g.rect(x + 1, y + 1, l - 2, 1, bureau.CLAIR)
        g.rect(x + 1, y + 1, 1, h - 2, bureau.CLAIR)
        for i, t in enumerate(MENU_FEN):
            if i == self.choix:
                g.rect(x + 4, y + 4 + 18 * i, l - 8, 18, bureau.SOMBRE)
            g.texte(x + 8, y + 5 + 18 * i, t, bureau.BLANC if i == self.choix else bureau.NOIR)
        img = g.mem[:1280 * 720].reshape(720, 1280).copy()
        for j, r in enumerate(bureau.CURSEUR):
            for i, ch in enumerate(r):
                if ch != ' ' and bu.px + i < 1280 and bu.py + j < 720:
                    img[bu.py + j, bu.px + i] = bureau.BLANC if ch == 'X' else bureau.NOIR
        return img


def choisit(bu, m, i):
    """Ligne i du menu m choisie (-1 : rien) : « Mettre en arrière » met la fenêtre derrière toutes les autres et la plus
    en avant devient active (rien si elle est seule) ; « Fermer » n'envoie que FERMER (rien à l'écran)."""
    if i == 0 and len(bu.fen) > 1:
        bu.fen.remove(m.f)
        bu.fen.insert(0, m.f)
        bu.active = bu.fen[-1]


def vers(no, bu, x, y, b=0):
    """Le pointeur en (x, y) (borné à l'écran), bouton b tenu."""
    x, y = min(max(x, 0), 1279), min(max(y, 0), 719)
    no.ordre(f'S {x - bu.px} {y - bu.py} {b} 0')
    bu.px, bu.py = x, y


def suite(graine, n=60, v2=False, mots=None):
    rnd = random.Random(graine)
    no = Noyau(v2)
    bu = Bureau()
    ids = {}                                       # numéro du noyau -> Fen du test
    no.ordre('Q', True)
    k = 0
    glisse = None
    menu = None                                    # le menu de fenêtre ouvert (Menu), ou None
    ok = True
    for pas in range(n):
        o = rnd.random()
        vivantes = list(ids)
        if menu and rnd.random() < 0.4:           # menu ouvert : Échap, le pointeur sur une ligne, un clic sur une ligne ou à côté
            r = rnd.random()
            if r < 0.2:
                no.ordre('K 29')
                menu = None
            elif r < 0.45:
                vers(no, bu, *menu.point(rnd, rnd.randrange(2)))
                menu.choix = menu.ligne(bu.px, bu.py)
            else:
                x, y = menu.point(rnd, rnd.randrange(2)) if r < 0.85 else (rnd.randint(0, 1279), rnd.randint(0, 719))
                vers(no, bu, x, y)
                no.ordre('S 0 0 1 1')
                no.ordre('S 0 0 0 0')
                choisit(bu, menu, menu.ligne(bu.px, bu.py))
                menu = None
        elif o < 0.2 and len(ids) < 8:
            w, h = rnd.choice([(rnd.randint(1, 600), rnd.randint(1, 400)), (rnd.randint(1, 40), rnd.randint(1, 30))])
            titre = f'F{k}' + 'x' * rnd.randint(0, 12)
            k += 1
            r = no.ordre(f'N 0 {w} {h} {titre}', True)
            f = int(r[1])
            if f < 0:
                ok &= verifie(f'{graine}/{pas} : fenetre refusee', False, ' '.join(r))
                break
            ids[f] = bu.cree(titre, w, h)
            no.surf[f] = (int(r[2]), int(r[3]))
        elif o < 0.3 and vivantes:
            f = rnd.choice(vivantes)
            no.ordre(f'X {f}')
            if glisse and glisse[0] is ids[f]:
                glisse = None
            if menu and menu.f is ids[f]:          # son menu se ferme avec elle
                menu = None
            bu.ferme(ids.pop(f))
        elif o < 0.4 and vivantes:
            f = rnd.choice(vivantes)
            x, y = rnd.randint(-700, 1400), rnd.randint(-300, 800)
            no.ordre(f'D {f} {x} {y}')
            ids[f].x, ids[f].y = x, y
            borne(ids[f])
        elif o < 0.55 and vivantes:
            f = rnd.choice(vivantes)
            no.ordre(f'R {f} {rnd.randint(-20, 300)} {rnd.randint(-20, 200)} {rnd.randint(1, 200)} {rnd.randint(1, 120)} {rnd.randint(0, 65535)}')
        elif o < 0.75:                             # le pointeur bouge (avec le bouton s'il est tenu)
            if rnd.random() < 0.3:                 # v0.9 : des petits pas, pour le seuil de 3 px du glisser
                dx, dy = rnd.randint(-3, 3), rnd.randint(-3, 3)
            else:
                dx, dy = rnd.randint(-127, 127), rnd.randint(-127, 127)
            b = 1 if glisse else 0
            no.ordre(f'S {dx} {dy} {b} 0')
            bu.px = min(max(bu.px + dx, 0), 1279)
            bu.py = min(max(bu.py + dy, 0), 719)
            if glisse:                             # v0.9 : le cadre ne part qu'à 3 px de l'appui (en x ou en y), puis suit le pointeur
                if not glisse[5] and (abs(bu.px - glisse[3]) >= 3 or abs(bu.py - glisse[4]) >= 3):
                    glisse[5] = True
                if glisse[5]:
                    glisse[0].x, glisse[0].y = bu.px - glisse[1], bu.py - glisse[2]
                    borne(glisse[0])
            if menu:
                menu.choix = menu.ligne(bu.px, bu.py)
        elif glisse:                               # on lâche
            no.ordre('S 0 0 0 0')
            glisse = None
        elif vivantes:                             # appui sur une fenêtre (jamais sur le fond : le menu n'est pas dans bureau.py)
            f = rnd.choice(vivantes)
            w = ids[f]
            x, y = rnd.randint(w.x, w.x + w.W - 1), rnd.randint(w.y, w.y + w.H - 1)
            if not (0 <= x < 1280 and 0 <= y < 720):
                continue
            no.ordre(f'S {x - bu.px} {y - bu.py} 0 0')
            bu.px, bu.py = x, y
            if menu:                               # un appui, menu ouvert : il choisit la ligne ou ferme le menu, rien d'autre
                no.ordre('S 0 0 1 1')
                no.ordre('S 0 0 0 0')
                choisit(bu, menu, menu.ligne(x, y))
                menu = None
            else:
                dessous = bu.sous(x, y)
                no.ordre('S 0 0 1 1')
                bu.clic(x, y)
                lx, ly = x - dessous.x, y - dessous.y
                dans_zone = BORD <= lx < BORD + dessous.w and BARRE <= ly < BARRE + dessous.h
                bouton = 8 <= lx < 22 and 5 <= ly < 18
                if not dans_zone and not bouton:
                    glisse = [dessous, lx, ly, x, y, False]   # fenêtre, point saisi, place de l'appui, parti
                elif bouton:                       # v0.7 : le menu de la fenêtre s'ouvre ; lâché sans bouger, il reste ouvert
                    menu = Menu(dessous, x, y)
                    if rnd.random() < 0.4:         # appuyer, glisser, lâcher (sur une ligne, ou presque sans bouger)
                        if rnd.random() < 0.75:
                            vers(no, bu, *menu.point(rnd, rnd.randrange(2)), b=1)
                        else:
                            vers(no, bu, x + rnd.randint(-4, 4), y + rnd.randint(-4, 4), b=1)
                        menu.choix = menu.ligne(bu.px, bu.py)
                    no.ordre('S 0 0 0 0')
                    if abs(bu.px - x) > 4 or abs(bu.py - y) > 4:
                        choisit(bu, menu, menu.ligne(bu.px, bu.py))
                        menu = None
                else:
                    no.ordre('S 0 0 0 0')
        q = no.image()
        vu = no.r.ecran()
        att_ordre = [int(v) for v in q[3:3 + int(q[2])]]
        inv = {id(w): f for f, w in ids.items()}
        ok &= verifie(f'{graine}/{pas} : ordre', att_ordre == [inv[id(w)] for w in bu.fen], f'{att_ordre} au lieu de {[inv[id(w)] for w in bu.fen]}')
        ok &= verifie(f'{graine}/{pas} : active', int(q[1]) == (inv[id(bu.active)] if bu.active else -1), f'{q[1]}')
        ok &= verifie(f'{graine}/{pas} : pointeur', (int(q[-2]), int(q[-1])) == (bu.px, bu.py), f'{q[-2:]} au lieu de {(bu.px, bu.py)}')
        if not ok:
            break
        zones = zones_de(no, ids)
        att = reference(bu, zones)
        if menu:
            att = menu.dessine(att, bu)
        d = vu != att
        if d.any():
            ys, xs = np.nonzero(d)
            png565(os.path.join(B, 'mac_vu.png'), vu)
            png565(os.path.join(B, 'mac_attendu.png'), att)
            ok &= verifie(f'{graine}/{pas} : ecran', False, f'{int(d.sum())} pixels de ({xs.min()}, {ys.min()}) a ({xs.max()}, {ys.max()}) ; '
                          f'fenetres {[(w.titre, w.x, w.y, w.W, w.H) for w in bu.fen]}')
            break
    verifie(f'{graine} : sortie du programme', no.fin() == 0)
    if mots is not None:
        for c, v in no.r.mots.items():
            mots[c] = mots.get(c, 0) + v
    return ok


def zones_de(no, ids):
    """Contenu des zones utiles : dans la mémoire rejouée, aux adresses que le noyau a données à la création."""
    z = {}
    for f, w in ids.items():
        a, lw = no.surf[f]
        z[w.titre] = no.r.mem[a:a + lw * w.h].reshape(w.h, lw)
    return z


# ---- files d'événements (§8) ----
FERMER, IMAGE, BOUGE, APPUI, LACHE, TOUCHE, ACTIVE, INACTIVE = range(1, 9)


class Files:
    """Les files du §8 (v0.2), écrites d'après le contrat : 32 places par fenêtre ; BOUGE remplace le BOUGE en dernier s'il a
    les mêmes boutons, sinon il n'entre que s'il reste 17 places ; un seul IMAGE ; les autres tant qu'il reste une place."""

    def __init__(self):
        self.q = {}
        self.n = 0

    def poste(self, f, t, k, b):
        q = self.q.setdefault(f, [])
        self.n += 1
        if t == BOUGE and q and q[-1][0] == BOUGE and q[-1][2] == b:
            q[-1] = (BOUGE, k, b, self.n)
        elif t == IMAGE:
            if not any(e[0] == IMAGE for e in q) and len(q) < 32:
                q.append((t, k, b, self.n))
        elif t == BOUGE:
            if 32 - len(q) >= 17:
                q.append((t, k, b, self.n))
        elif len(q) < 32:
            q.append((t, k, b, self.n))
        else:
            return 'perdu'

    def prend(self, fs):
        c = [f for f in fs if self.q.get(f)]
        if not c:
            return None
        f = min(c, key=lambda f: self.q[f][0][3])
        return (f,) + self.q[f].pop(0)[:3]


def files(graine, n=400):
    rnd = random.Random(graine)
    no = Noyau()
    fs = [int(no.ordre(f'N {p} 20 20 E{i}', True)[1]) for i, p in enumerate((0, 0, 1))]
    for p in (0, 1):                               # les ACTIVE / INACTIVE de la création, vidés
        while no.ordre(f'G {p} -1', True)[1] != '-1':
            pass
    mo = Files()
    k = 0
    ok = True
    rafale = 0
    for pas in range(n):
        if rafale:                                 # parfois beaucoup d'événements sans rien reprendre (file pleine)
            rafale -= 1
        elif rnd.random() < 0.03:
            rafale = rnd.randint(10, 45)
        f = rnd.choice(fs)
        if rafale or rnd.random() < 0.6:
            t = rnd.choice([BOUGE] * 5 + [IMAGE] * 3 + [TOUCHE, APPUI, LACHE, FERMER, ACTIVE, INACTIVE])
            b = rnd.choice([0, 0, 1])
            k += 1
            no.ordre(f'E {f} {t} {k} {pas} {b}')
            mo.poste(f, t, k, b)
        else:
            p = 0 if f != fs[2] else 1
            g = rnd.choice([-1, f])
            r = no.ordre(f'G {p} {g}', True)
            mine = fs[:2] if p == 0 else fs[2:]
            att = mo.prend([x for x in mine if g in (-1, x)])
            vu = None if r[1] == '-1' else (int(r[1]), int(r[2]), int(r[3]), int(r[5]))
            ok &= verifie(f'files {graine}/{pas} : evenement', vu == att, f'{vu} au lieu de {att}')
        if not ok:
            break
    verifie(f'files {graine} : sortie du programme', no.fin() == 0)
    return ok


def textes(graine, n=40, v2=False, mots=None):
    """texte() dans une zone utile (rapport 05 v0.4, §6 n° 11) : papier TRANSPARENT (0xF81F) = fond transparent, toute autre
    couleur (BLANC compris) opaque. Des rectangles et des textes au hasard ; après chaque image, la zone du noyau (dans la mémoire
    rejouée) est comparée à la même suite dessinée par bureau.Carte (papier None = transparent)."""
    rnd = random.Random(graine)
    no = Noyau(v2)
    no.ordre('Q', True)
    W, H = rnd.randint(40, 300), rnd.randint(20, 200)
    r = no.ordre(f'N 0 {W} {H} Textes', True)
    f, (a, lw) = int(r[1]), (int(r[2]), int(r[3]))
    g = bureau.Carte()
    g.cmd(0x06, 0, 0xF81F)
    z = g.surface(lw, H)
    g.cible(z)
    g.rect(0, 0, lw, H, 0xFFFF)
    ok = True
    for pas in range(n):
        if rnd.random() < 0.35:
            x, y, l, h, c = rnd.randint(-10, W), rnd.randint(-10, H), rnd.randint(1, 120), rnd.randint(1, 60), rnd.randint(0, 65535)
            no.ordre(f'R {f} {x} {y} {l} {h} {c}')
            g.cible(z)
            g.rect(x, y, l, h, c)
        else:
            x, y = rnd.randint(-20, W), rnd.randint(-10, H)
            t = ''.join(rnd.choice('ABCxyz019 #') for _ in range(rnd.randint(1, 12))).replace(' ', '_')
            encre = rnd.choice([0, 0xFFFF, rnd.randint(0, 65535)])
            papier = rnd.choice([0xF81F, 0xFFFF, 0, rnd.randint(0, 65535)])
            if papier == encre:
                papier = 0xF81F
            no.ordre(f'T {f} {x} {y} {encre:X} {papier:X} {t}')
            if mots is not None:
                mots.append((len(t), x, y, W, H))
            g.cible(z)
            g.texte(x, y, t.replace('_', ' '), encre, None if papier == 0xF81F else papier)
        no.image()
        vu = no.r.mem[a:a + lw * H].reshape(H, lw)
        att = g.mem[z[0]:z[0] + lw * H].reshape(H, lw)
        d = vu[:, :W] != att[:, :W]
        if d.any():
            ys, xs = np.nonzero(d)
            ok &= verifie(f'textes {graine}/{pas} : zone', False, f'{int(d.sum())} pixels de ({xs.min()}, {ys.min()}) a ({xs.max()}, {ys.max()})')
            break
    verifie(f'textes {graine} : sortie du programme', no.fin() == 0)
    if mots is not None:                           # (caractères, x, y, W, H) -> + mots envoyés pour ce texte
        k = [i for i, m in enumerate(mots) if len(m) == 5]
        for i, m in zip(k, no.r.textes):
            mots[i] = mots[i] + (m,)
    return ok


def principal():
    construit()
    graine = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    mots = [{}, {}]
    for v2 in (False, True):
        bons = sum(suite(g, v2=v2, mots=mots[v2]) for g in range(graine, graine + n))
        print(f'fenetres{" (carte v2)" if v2 else ""} : {bons} suites sur {n} au pixel pres')
    bons = 0
    for g in range(graine, graine + n):
        bons += files(g)
    print(f'files d\'evenements : {bons} suites sur {n}')
    tx = [[], []]
    for v2 in (False, True):
        bons = sum(textes(g, v2=v2, mots=tx[v2]) for g in range(graine, graine + n))
        print(f'textes (papier TRANSPARENT ou opaque){" (carte v2)" if v2 else ""} : {bons} suites sur {n} au pixel pres')
    tot = [sum(m.values()) for m in mots]
    txt = [mots[1].get(0x0A, 0) + mots[1].get(0x0B, 0), mots[0].get(0x05, 0) - mots[1].get(0x05, 0)]
    print(f'mots envoyes, fenetres : {tot[0]} (ancienne carte), {tot[1]} (v2) ; SET_TEXT + GLYPH {txt[0]} mots, {txt[1]} mots de BLIT en moins')
    for v2 in (False, True):
        t = [m for m in tx[v2] if len(m) == 6]
        dedans = [m for m in t if m[1] >= 0 and m[2] >= 0 and m[1] + 8 * m[0] <= m[3] and m[2] + 16 <= m[4]]
        if dedans:
            print(f'textes entiers dans la zone{" (v2)" if v2 else ""} : {len(dedans)} textes, {sum(m[0] for m in dedans)} caracteres, '
                  f'{sum(m[5] for m in dedans)} mots : {sum(m[5] for m in dedans) / sum(m[0] for m in dedans):.2f} mots par caractere')
        print(f'tous les textes{" (v2)" if v2 else ""} : {len(t)} textes, {sum(m[0] for m in t)} caracteres, {sum(m[5] for m in t)} mots')
    print('ECHECS :', echecs)
    return echecs


if __name__ == '__main__':
    sys.exit(principal() != 0)
