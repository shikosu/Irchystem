#!/usr/bin/env python3
"""scenarios.py : les scénarios du banc du noyau d'Irchystem (rapport 05 §12), écrits d'après le CONTRAT seul.

    python3 scenarios.py --noyau /chemin/IRCHYS.IMX [--liste] [S01 S02 ...]

Chaque scénario démarre une carte SD neuve (IRCHYS.IMX, DEMARRE.TXT, des .IRX de progs.py), lance le noyau par le vrai moniteur, joue des gestes de souris et
de clavier, et compare l'écran au pixel près à ecran.image() d'après la liste de fenêtres que le scénario connaît (modele.py). Les points que le contrat
ne tranche pas sont marqués « NOTE » (observé, pas jugé) et recopiés dans sortie/notes.txt ; une vraie anomalie est un « ECHEC »."""
import argparse
import re
import os
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import numpy as np      # noqa: E402
import banc as BA       # noqa: E402
import ecran as E       # noqa: E402
import modele as M      # noqa: E402
import progs as P       # noqa: E402

SORTIE = os.path.join(ICI, 'sortie')
HID_ENTREE, HID_ECHAP, HID_RETOUR, HID_ESPACE = 0x28, 0x29, 0x2A, 0x2C
HID_DROITE, HID_GAUCHE, HID_BAS, HID_HAUT, HID_F1 = 0x4F, 0x50, 0x51, 0x52, 0x3A
MAJ_G, ALT_G, CTRL_G = 0xE1, 0xE2, 0xE0


def png(path, img24):
    try:
        from PIL import Image
        a = np.zeros(img24.shape + (3,), dtype=np.uint8)
        a[..., 0], a[..., 1], a[..., 2] = img24 >> 16 & 255, img24 >> 8 & 255, img24 & 255
        Image.fromarray(a).save(path)
    except Exception as e:      # noqa: BLE001
        print('   (PNG impossible :', e, ')')


class Essai:
    """Un scénario : une carte SD neuve, un noyau qui tourne, un modèle de bureau, des vérifications."""

    def __init__(self, nom, noyau, demarre, programmes=('PAPIER', 'ECHO', 'ECHO2', 'ECHO3', 'ANIM', 'ANIM2', 'CARRE', 'DEUX', 'LANCE', 'HOG', 'INFO', 'BANQ', 'BANQ2', 'IMPAIR', 'DEUXI', 'SOURD'),
                 extra=None):
        self.nom = nom
        self.res, self.notes = [], []
        fich = {p + '.IRX': os.path.join(P.GEN, p + '.IRX') for p in programmes}
        fich.update(extra or {})                  # v0.7 : d'autres fichiers (d'autres noms de .IRX) sur la carte, après les programmes
        self.banc = BA.Banc(noyau, fich, demarre, nom=nom)
        self.bur = M.Bureau()
        self.vu = 0                       # messages UART déjà exploités
        self.p = None                     # position attendue du pointeur (suivie par les gestes)
        self.t0 = time.time()
        self.fnum = {}

    # ---- résultats ----
    def ok(self, texte, cond, detail=''):
        self.res.append((bool(cond), texte, detail))
        print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> ' + str(detail)))
        return bool(cond)

    def note(self, texte):
        self.notes.append(texte)
        print('   NOTE  ' + texte)

    def saute(self, texte):
        """Une vérification qui ne s'applique pas à la carte émulée (ex. : propre à la v2 sur l'étape 10) : notée « SAUTÉ », ni OK ni ECHEC."""
        self.notes.append('SAUTÉ : ' + texte)
        print('   SAUTÉ ' + texte)

    # ---- l'UART ----
    def msgs(self, prog=None, depuis=0):
        m = self.banc.messages()[depuis:]
        return [x for x in m if prog is None or x[0] == prog]

    def marque(self):
        return len(self.banc.messages())

    def evts(self, prog, depuis=0, types=None):
        """Les événements écrits par `prog` depuis `depuis` : liste de tuples (type, f, x, y, boutons, touche, mods)."""
        out = []
        for x in self.msgs(prog, depuis):
            if len(x) == 9 and x[1] == 'E':
                t = tuple(int(v) for v in x[2:])
                if types is None or t[0] in types:
                    out.append(t)
        return out

    def ouvert(self, prog):
        return [int(x[2]) for x in self.msgs(prog) if x[1] == 'OUVERT']

    # ---- démarrage ----
    def demarrer(self, ouvertures, max_images=900):
        """Branche la souris, tape RUN IRCHYS.IMX, attend l'image F16 puis `ouvertures` messages OUVERT."""
        b = self.banc
        b.souris(0, 0, 0)
        b.images(1)
        try:
            b.demarrer(max_images=max_images)
        except TimeoutError as e:
            self.ok('le noyau démarre (image F16 dans les %d images)' % max_images, False, str(e)[:300])
            raise
        k = 0
        while sum(1 for x in b.messages() if x[1] == 'OUVERT') < ouvertures and k < 400:
            b.images(2)
            k += 2
        n = sum(1 for x in b.messages() if x[1] == 'OUVERT')
        self.ok('le noyau démarre et %d fenêtre(s) s\'ouvrent' % ouvertures, n >= ouvertures,
                'seulement %d ; UART : %r' % (n, b.uart()[-300:]))
        b.images(8)
        self.p = self.pointeur_mesure()
        return n >= ouvertures

    # ---- l'écran ----
    def pointeur_mesure(self, attendu=None):
        img = self.banc.ecran565()
        t = E.chercher_pointeur(img)
        if len(t) > 1 and attendu is not None and tuple(attendu) in t:
            return tuple(attendu)
        return t[0] if len(t) >= 1 else None

    def comparer(self, texte, modele=None, max_images=14, pointeur=True):
        """Attend (jusqu'à max_images images) que l'écran soit celui du modèle, au pixel près ; PNG de l'écart sinon. Le pointeur est cherché sur l'écran
        (sa place est vérifiée à part par les gestes)."""
        mod = modele or self.bur
        base = mod.image(pointeur=False)
        k, dernier = 0, None
        while True:
            act = self.banc.ecran()
            a565 = BA.vers565(act)
            pos = None
            exp = E.pose_pointeur(base, *self.p) if (pointeur and self.p) else base
            if pointeur:
                pos = E.chercher_pointeur(a565)
                if self.p and tuple(self.p) in pos:
                    pos = tuple(self.p)
                elif pos:
                    pos = pos[0]
                else:
                    pos = None
                if pos is not None:
                    exp = E.pose_pointeur(base, *pos)
            diff = (a565 != exp)
            n = int(diff.sum())
            dernier = (act, exp, n, pos)
            if n == 0:
                break
            if k >= max_images:
                break
            self.banc.images(2)
            k += 2
        act, exp, n, pos = dernier
        if n == 0:
            self.ok(texte + ' : écran = modèle (pixel pour pixel)', True)
            return True
        d = np.argwhere(act != E.rgb(exp))
        y0, x0 = d.min(0)
        y1, x1 = d.max(0)
        det = '%d pixels différents, boîte x %d-%d y %d-%d, pointeur vu en %s' % (n, x0, x1, y0, y1, pos)
        os.makedirs(SORTIE, exist_ok=True)
        base_png = os.path.join(SORTIE, '%s_%s' % (self.nom, ''.join(c if c.isalnum() else '_' for c in texte)[:40]))
        png(base_png + '_reel.png', act)
        png(base_png + '_modele.png', E.rgb(exp))
        self.ok(texte + ' : écran = modèle (pixel pour pixel)', False, det + ' ; images : ' + base_png + '_*.png')
        return False

    def variantes(self, texte, modeles):
        """Comme comparer, mais plusieurs modèles possibles quand le contrat ne tranche pas : le premier est le principal ; si c'est un autre qui colle,
        NOTE. Rend l'indice qui colle, ou -1."""
        for i, m in enumerate(modeles):
            base = m.image(pointeur=False)
            for _ in range(7):
                a565 = BA.vers565(self.banc.ecran())
                pos = E.chercher_pointeur(a565)
                pos = (tuple(self.p) if self.p and tuple(self.p) in pos else (pos[0] if pos else None))
                exp = E.pose_pointeur(base, *pos) if pos else base
                if (a565 == exp).all():
                    if i == 0:
                        self.ok(texte + ' : écran = modèle', True)
                    else:
                        self.note('%s : le contrat ne tranche pas ; l\'écran correspond à la variante %d (%s)' % (texte, i, getattr(m, 'etiquette', '?')))
                    return i
                if i > 0:
                    break
                self.banc.images(2)
        self.comparer(texte, modeles[0], max_images=0)
        return -1

    def chercher_texte(self, texte):
        """Cherche `texte` (police 8 x 16) dans la partie de l'écran qui diffère du modèle SANS menu (la boîte de l'écart, un peu élargie), en ignorant le
        pointeur ; rend la liste des (x, y) sur l'écran entier."""
        img = BA.vers565(self.banc.ecran())
        base = self.bur.image(pointeur=False)
        d = np.argwhere(img != E.pose_pointeur(base, *self.p) if self.p else img != base)
        if not len(d):
            return []
        y0, x0 = d.min(0)
        y1, x1 = d.max(0)
        x0, y0, x1, y1 = max(x0 - 2, 0), max(y0 - 2, 0), min(x1 + 3, 1280), min(y1 + 3, 720)
        ig = np.zeros(img.shape, dtype=bool)
        for (px, py) in E.chercher_pointeur(img):
            ig[max(py, 0):py + 17, max(px, 0):px + 12] = True
        pos = E.trouver_texte(img[y0:y1, x0:x1], texte, ignore=ig[y0:y1, x0:x1])
        return [(x + x0, y + y0) for x, y in pos]

    # ---- gestes ----
    def vers(self, x, y, b=0, pas=1):
        """Déplace le pointeur vers (x, y) (suivi par dead-reckoning), boutons b tenus."""
        dx, dy = x - self.p[0], y - self.p[1]
        self.banc.bouger(dx, dy, b, pas)
        self.p = (x, y)

    def clic(self, x, y, b=1):
        self.vers(x, y)
        self.banc.images(2)
        self.banc.clic(b)

    def glisser(self, x0, y0, dx, dy, b=1, pas_max=60):
        """Appuie en (x0, y0), tire de (dx, dy) en pas de pas_max pixels au plus, relâche.
        Contrat 05 v0.9 : un cadre ne part qu'à 3 px de l'appui. Pour un glisser plus court (S24c, S24d : un titre placé au pixel près), on tire
        d'abord 8 px plus loin, vers le milieu de l'écran, puis on revient sans lâcher : une fois parti, le cadre suit le pointeur au pixel près."""
        self.vers(x0, y0)
        self.banc.images(2)
        self.banc.souris(0, 0, b)
        self.banc.images(3)
        rx, ry = dx, dy
        if (dx or dy) and abs(dx) < 3 and abs(dy) < 3:
            o = 8 if x0 < 640 else -8
            self.banc.souris(o, 0, b)
            self.banc.images(1)
            rx -= o
        while rx or ry:
            sx = max(-pas_max, min(pas_max, rx))
            sy = max(-pas_max, min(pas_max, ry))
            self.banc.souris(sx, sy, b)
            self.banc.images(1)
            rx -= sx
            ry -= sy
        self.banc.images(3)
        self.p = (min(max(self.p[0] + dx, 0), 1279), min(max(self.p[1] + dy, 0), 719))     # le pointeur s'arrête aux bords de l'écran (S02)

    def relacher(self):
        self.banc.souris(0, 0, 0)
        self.banc.images(4)

    # ---- fenêtres d'un programme du modèle ----
    def ajouter(self, prog, titre=None, ops=None, l=None, h=None, activer=True):
        sp = P.PROGS[prog]
        f = self.ouvert(prog)
        self.fnum[prog] = f[0] if f else None
        return self.bur.creer(prog, self.fnum[prog], titre or sp['titre'], l or sp['l'], h or sp['h'],
                              ops if ops is not None else (sp.get('ops') or P.ops_fixes(sp.get('motif', 0))), activer)

    def fin(self):
        try:
            os.remove(self.banc.img)               # l'image de la carte SD (40 Mo) ne sert plus
        except OSError:
            pass
        ok = sum(1 for r in self.res if r[0])
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, ok, len(self.res), time.time() - self.t0))
        return ok == len(self.res)


# ======================================================================================================
#  Les scénarios
# ======================================================================================================
def S01_demarrage(noyau):
    """DEMARRE.TXT : trois programmes lancés dans l'ordre ; cascade (40,40), (64,64), (88,88) ; la dernière créée devant et active."""
    e = Essai('S01_demarrage', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a = e.ajouter('ECHO')
    b = e.ajouter('ECHO2')
    c = e.ajouter('ECHO3')
    ok = e.ok('ordre de lancement : OUVERT de ECHO, ECHO2, ECHO3 dans cet ordre',
              [x[0] for x in e.msgs() if x[1] == 'OUVERT'] == ['ECHO', 'ECHO2', 'ECHO3'], str(e.msgs()[:6]))
    ok = e.ok('numéros de fenêtre distincts', len({e.fnum['ECHO'], e.fnum['ECHO2'], e.fnum['ECHO3']}) == 3, str(e.fnum))
    # variantes : (principal) dernière créée active ; (autres) première active, aucune active
    v0 = e.bur
    v1 = M.Bureau()
    for fe in v0.fen:
        v1.fen.append(M.Fen(fe.prog, fe.f, fe.x, fe.y, fe.l, fe.h, fe.titre, fe.ops))
    v1.activer(v1.fen[0])
    v1.fen = list(v0.fen)           # même ordre, mais la première est active et reste au fond
    v1.fen = [M.Fen(g.prog, g.f, g.x, g.y, g.l, g.h, g.titre, g.ops) for g in v0.fen]
    v1.fen[0].actif = True
    v1.etiquette = 'même ordre, la plus ancienne active'
    v2 = M.Bureau()
    v2.fen = [M.Fen(g.prog, g.f, g.x, g.y, g.l, g.h, g.titre, g.ops) for g in v0.fen]
    v2.etiquette = 'aucune active'
    e.variantes('trois fenêtres en cascade', [v0, v1, v2])
    # événements ACTIVE / INACTIVE à la création ?
    for prog, att in (('ECHO', [7, 8]), ('ECHO2', [7, 8]), ('ECHO3', [7])):
        ev = [x[0] for x in e.evts(prog)]
        e.ok('§7 bis : %s reçoit ACTIVE à sa création, puis INACTIVE quand la suivante prend le clavier : %s' % (prog, att), ev == att, str(ev))
    # le pointeur est visible (le contrat montre un pointeur)
    e.ok('le pointeur est à l\'écran (un seul sprite)', e.pointeur_mesure() is not None and len(E.chercher_pointeur(e.banc.ecran565())) == 1,
         str(E.chercher_pointeur(e.banc.ecran565())))
    return e


def S02_pointeur(noyau):
    """Le pointeur suit la souris 1:1 (compteurs SOU_X/SOU_Y)."""
    e = Essai('S02_pointeur', noyau, [])
    if not e.demarrer(0):
        return e
    p0 = e.p
    e.ok('le pointeur est visible au départ', p0 is not None, str(p0))
    if p0 is None:
        return e
    e.ok('§7 bis : pointeur au centre (640, 360) au départ', p0 == (640, 360), str(p0))
    e.banc.bouger(100, 50)
    e.banc.images(4)
    p1 = e.pointeur_mesure((p0[0] + 100, p0[1] + 50))
    e.ok('+100,+50 : le pointeur avance de 100, 50 pixels (1 pixel par compteur)', p1 == (p0[0] + 100, p0[1] + 50), 'avant %s après %s' % (p0, p1))
    e.banc.bouger(-300, 20)
    e.banc.images(4)
    p2 = e.pointeur_mesure()
    e.ok('-300,+20 en trois rapports : -300 pixels', p2 is not None and p1 is not None and p2[0] - p1[0] in (-300, -p1[0]) and p2[1] == p1[1] + 20,
         'avant %s après %s' % (p1, p2))
    # butées : très loin à gauche/haut, puis très loin à droite/bas
    e.banc.bouger(-3000, -3000)
    e.banc.images(4)
    p3 = e.pointeur_mesure()
    e.ok('butée haut-gauche : le pointeur reste à l\'écran en (0, 0)', p3 == (0, 0), str(p3))
    e.banc.bouger(3000, 3000)
    e.banc.images(4)
    p4 = e.pointeur_mesure()
    e.ok('butée bas-droite : le pointeur reste à l\'écran (la pointe en (1279, 719) au plus)',
         p4 is not None and 0 < p4[0] <= 1279 and 0 < p4[1] <= 719, str(p4))
    e.ok('§7 bis : pointeur borné à 0-1279 × 0-719 (la pointe s\'arrête en (1279, 719))', p4 == (1279, 719), str(p4))
    e.p = p4
    e.comparer('fond seul avec pointeur à la butée bas-droite')
    return e


def S03_clic_active(noyau):
    """Clic dans une fenêtre : elle passe devant et devient active ; ACTIVE / INACTIVE ; APPUI/LACHE dans la zone utile."""
    e = Essai('S03_clic_active', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a, b, c = e.ajouter('ECHO'), e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(5)
    m = e.marque()
    # point visible de ECHO (la plus au fond) : sa bande gauche, dans la zone utile
    px, py = a.x + M.BORD + 8, a.y + M.BARRE + 40
    assert e.bur.dessus(px, py) is a
    e.clic(px, py)
    e.bur.activer(a)
    e.comparer('clic dans ECHO (au fond) : elle passe devant et devient active')
    ev_a = e.evts('ECHO', m)
    ev_c = e.evts('ECHO3', m)
    e.ok('ECHO reçoit ACTIVE (7)', any(t[0] == 7 for t in ev_a), str(ev_a))
    e.ok('ECHO3 (jusque-là active) reçoit INACTIVE (8)', any(t[0] == 8 for t in ev_c), str(ev_c))
    ap = [t for t in ev_a if t[0] == 4]
    lc = [t for t in ev_a if t[0] == 5]
    e.ok('§7 bis : le clic qui active, tombé dans la zone utile, est AUSSI livré en APPUI (x, y = 8, 40, bouton 1)', len(ap) == 1 and ap[0][2:5] == (8, 40, 1), str(ap))
    e.ok('LACHE suit l\'APPUI (même bouton)', len(lc) == 1 and lc[0][4] == 1, str(lc))
    # clic sur ECHO2 (bande visible : sa partie sous ECHO3 ?) -> ECHO2 devant
    px, py = point_visible(e.bur, b)
    top = e.bur.dessus(px, py)
    e.ok('(préparation) le point visé est bien dans ECHO2', top is b, '%s' % (top and top.prog))
    e.clic(px, py)
    e.bur.activer(b)
    e.comparer('clic dans ECHO2 : devant et active, ECHO redevient inactive')
    # clic sur le cadre (barre de titre, pas le bouton) active aussi
    px, py = point_visible(e.bur, c)
    e.clic(px, py)
    e.bur.activer(c)
    e.comparer('clic sur la barre de titre de ECHO3 : devant et active')
    # clic droit dans une fenêtre : active aussi ? APPUI avec boutons = 2
    m = e.marque()
    px, py = a.x + M.BORD + 8, a.y + M.BARRE + 40
    e.vers(px, py)
    e.banc.images(2)
    e.banc.clic(2)
    ev = e.evts('ECHO', m)
    e.ok('§7 bis : clic DROIT dans une fenêtre : elle devient active (ACTIVE) et reçoit APPUI puis LACHE avec boutons = 2',
         any(t[0] == 7 for t in ev) and [t[0] for t in ev if t[0] in (4, 5)] == [4, 5] and all(t[4] == 2 for t in ev if t[0] in (4, 5)), str(ev))
    e.bur.activer(a)
    e.banc.images(4)
    e.comparer('après le clic droit : ECHO devant et active')
    return e


def S04_deplacer(noyau):
    """Bouton gauche tenu sur la barre de titre : la fenêtre suit ; limite de 32 pixels de barre."""
    e = Essai('S04_deplacer', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)
    m = e.marque()
    px, py = a.point_barre()
    e.glisser(px, py, 200, 150, pas_max=40)
    a.x += 200
    a.y += 150
    e.comparer('déplacement de +200,+150 par la barre de titre (fenêtre au bouton tenu)')
    e.ok('un déplacement par la barre n\'est pas livré au programme comme APPUI', not e.evts('ECHO', m, (4,)), str(e.evts('ECHO', m)))
    e.relacher()
    e.comparer('bouton relâché : la fenêtre reste là')
    # en cours de glissement
    px, py = a.point_barre()
    e.vers(px, py)
    e.banc.images(2)
    e.banc.souris(0, 0, 1)
    e.banc.images(3)
    e.banc.souris(-50, 30, 1)
    e.banc.images(4)
    a.x -= 50
    a.y += 30
    e.p = (e.p[0] - 50, e.p[1] + 30)
    e.comparer('en cours de déplacement (bouton encore tenu) : la fenêtre suit déjà')
    e.relacher()
    # la limite : tirer très loin. On saisit la barre près du bord de la fenêtre qui sera tiré hors de l'écran, sinon le pointeur (qui s'arrête au bord
    # de l'écran) ne peut pas emmener assez loin la fenêtre.
    for nom, dx, dy in (('à droite', 2500, 0), ('à gauche', -3500, 0), ('en haut', 0, -2500), ('en bas', 0, 2500)):
        mes = mesurer_fenetre(e, a)
        if mes is None:
            e.ok('fenêtre retrouvée à l\'écran avant « %s »' % nom, False, 'introuvable')
            continue
        a.x, a.y = mes
        w, h = a.cadre
        if nom != 'à droite':                       # on la ramène au milieu de l'écran pour pouvoir la saisir où l'on veut
            e.glisser(min(max(a.x + 60, 0), 1279), a.y + 11, 500 - a.x - (0 if 0 <= a.x + 60 <= 1279 else 0), 300 - a.y, pas_max=60)
            e.relacher()
            mes = mesurer_fenetre(e, a)
            if mes is None:
                e.ok('fenêtre retrouvée au milieu avant « %s »' % nom, False, 'introuvable')
                continue
            a.x, a.y = mes
        if nom == 'à droite':
            px, py = a.x + 26, a.y + 11
        elif nom == 'à gauche':
            px, py = a.x + w - 20, a.y + 11
        else:
            px, py = a.x + 60, a.y + 11
        px, py = min(max(px, 0), 1279), min(max(py, 0), 719)
        e.glisser(px, py, dx, dy, pas_max=60)
        e.relacher()
        mes = mesurer_fenetre(e, a)
        if mes is None:
            e.ok('tirée %s à fond : la fenêtre est encore visible à l\'écran' % nom, False, 'introuvable (hors écran ?)')
            continue
        a.x, a.y = mes
        vis_x = min(a.x + w, 1280) - max(a.x, 0)
        vis_y = min(a.y + 22, 720) - max(a.y, 0)
        e.note('tirée %s à fond : cadre en (%d, %d) ; largeur visible %d px, hauteur de barre visible %d px' % (nom, a.x, a.y, vis_x, vis_y))
        if nom in ('à droite', 'à gauche'):
            e.ok('tirée %s à fond : au moins 32 pixels de barre restent visibles (largeur visible %d)' % (nom, vis_x), vis_x >= 32, 'x=%d' % a.x)
        else:
            e.ok('§7 bis : tirée %s à fond : la barre reste ENTIÈRE à l\'écran (y de 0 à 698, hauteur visible 22 : %d)' % (nom, vis_y), vis_y == 22 and 0 <= a.y <= 698, 'y=%d' % a.y)
        e.comparer('tirée %s : écran = fenêtre à la place mesurée' % nom)
    return e


def mesurer_fenetre(e, fen):
    """Retrouve la place du cadre de `fen` sur l'écran quand c'est la SEULE fenêtre : la boîte de ce qui n'est pas du fond donne le coin (ou le bord
    opposé si la fenêtre sort de l'écran) ; chaque candidat est vérifié pixel pour pixel sur sa partie visible. Rend (x, y) ou None."""
    img = BA.vers565(e.banc.ecran())
    cad = E.cadre_array(fen.l, fen.h, fen.titre, fen.ops, fen.actif)
    H, W = cad.shape
    msk = np.ones(img.shape, dtype=bool)
    for (px, py) in E.chercher_pointeur(img):
        msk[max(py, 0):py + 17, max(px, 0):px + 12] = False
    nf = np.argwhere((img != E.FOND) & msk)
    if not len(nf):
        return None
    by0, bx0 = nf.min(0)
    by1, bx1 = nf.max(0)
    for xs in {int(bx0), int(bx1) + 1 - W}:
        for ys in {int(by0), int(by1) + 1 - H}:
            x0, x1, y0, y1 = max(xs, 0), min(xs + W, 1280), max(ys, 0), min(ys + H, 720)
            if x1 <= x0 or y1 <= y0:
                continue
            sub, ref, mk = img[y0:y1, x0:x1], cad[y0 - ys:y1 - ys, x0 - xs:x1 - xs], msk[y0:y1, x0:x1]
            if ((sub == ref) | ~mk).all():
                return (xs, ys)
    return None


def S05_empiler(noyau):
    """Trois fenêtres qui se recouvrent : l'ordre change à chaque clic ; fermer la plus haute."""
    e = Essai('S05_empiler', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a, b, c = e.ajouter('ECHO'), e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(4)
    # on écarte ECHO de 300 pixels vers le bas droite pour voir les recouvrements
    px, py = a.x + 60, a.y + 11
    e.glisser(px, py, 400, 300, pas_max=50)
    e.relacher()
    a.x += 400
    a.y += 300
    e.bur.activer(a)
    e.comparer('ECHO déplacée (devant et active)')
    # ECHO3 : clic dans la zone (point libre de ECHO2 et de ECHO)
    for cible in (b, c, a, c, b):
        # un point de la zone utile de cible qui ne soit recouvert par aucune fenêtre au-dessus
        pt = point_visible(e.bur, cible)
        if pt is None:
            e.ok('(préparation) un point libre de %s' % cible.prog, False)
            continue
        e.clic(*pt)
        e.bur.activer(cible)
        e.comparer('clic dans %s : ordre %s' % (cible.prog, ' > '.join(g.prog for g in reversed(e.bur.fen))))
    return e


def point_visible(bur, fen):
    """Un point du cadre de `fen` (hors bouton du menu et hors coins de redimensionnement) qu'aucune fenêtre au-dessus ne recouvre ; None sinon."""
    p = point_libre(bur, fen)
    if p:
        return p
    w, h = fen.cadre
    dessus = bur.fen[bur.fen.index(fen) + 1:]
    for dy, dx0 in [(d, 26) for d in range(11, 3, -3)] + [(d, 14) for d in range(h - 3, 20, -3)]:      # barre (hors bouton du menu), puis bord bas
        for dx in range(dx0, w - 14, 3):
            x, y = fen.x + dx, fen.y + dy
            if 0 <= x < 1280 and 0 <= y < 720 and not any(g.contient(x, y) for g in dessus):
                return (x, y)
    return None


def fermer_comparer(e, fen, texte):
    """Retire `fen` du modèle et compare ; le contrat ne dit pas qui devient active : variantes « la plus haute » (principale) et « aucune »."""
    e.bur.fermer(fen)
    v0 = e.bur
    v1 = M.Bureau()
    v1.fen = [M.Fen(g.prog, g.f, g.x, g.y, g.l, g.h, g.titre, g.ops) for g in v0.fen]
    for g in v1.fen:
        g.actif = False
    v1.etiquette = 'aucune fenêtre active'
    i = e.variantes(texte, [v0, v1])
    if i == 1:
        for g in e.bur.fen:
            g.actif = False
    return i


def point_libre(bur, fen):
    """Un point de la zone utile de `fen`, visible (aucune fenêtre au-dessus de lui), loin des bords."""
    ordre = bur.fen
    k = ordre.index(fen)
    dessus = ordre[k + 1:]
    for dy in range(8, fen.h, 6):
        for dx in range(8, fen.l, 6):
            x, y = fen.x + M.BORD + dx, fen.y + M.BARRE + dy
            if not any(g.contient(x, y) for g in dessus):
                return (x, y)
    return None


def S06_fermer_menu(noyau):
    """Bouton du menu puis « Fermer » (v0.7) : le programme reçoit FERMER, il quitte, la fenêtre disparaît."""
    e = Essai('S06_fermer_menu', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a, b, c = e.ajouter('ECHO'), e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(4)
    m = e.marque()
    if not fermer_par_menu(e, c):                  # v0.7 : le bouton du menu ouvre le menu de la fenêtre ; « Fermer » envoie FERMER
        return e
    e.banc.images(6)
    ev = e.evts('ECHO3', m, (1,))
    e.ok('bouton du menu de ECHO3 puis « Fermer » : le programme reçoit FERMER (1) pour sa fenêtre %s' % e.fnum['ECHO3'], len(ev) == 1 and ev[0][1] == e.fnum['ECHO3'], str(e.evts('ECHO3', m)))
    fin = [x for x in e.msgs('ECHO3', m) if x[1] == 'FIN']
    e.ok('le programme répond FERMER en quittant (return 3 : FIN 3)', fin and fin[0][2] == '3', str(e.msgs('ECHO3', m)))
    e.ok('les autres programmes ne reçoivent pas FERMER', not e.evts('ECHO', m, (1,)) and not e.evts('ECHO2', m, (1,)), '')
    fermer_comparer(e, c, 'ECHO3 fermée : ECHO2 (la plus haute) devient active')
    # la fenêtre du dessous : fermeture par ECHO2
    fermer_par_menu(e, b)
    e.banc.images(6)
    fermer_comparer(e, b, 'ECHO2 fermée à son tour')
    # la dernière
    fermer_par_menu(e, a)
    e.banc.images(6)
    e.bur.fermer(a)
    e.comparer('toutes les fenêtres fermées : il ne reste que le fond et le pointeur')
    return e


def S07_menu_fond(noyau):
    """Clic droit sur le fond : menu avec les lignes de DEMARRE.TXT et « Quitter Irchystem » ; lancer depuis le menu."""
    e = Essai('S07_menu_fond', noyau, ['Echo deux=ECHO2.IRX', 'ECHO3.IRX', 'Carre=CARRE.IRX'], programmes=('ECHO2', 'ECHO3', 'CARRE'))      # v0.7 : sans autre .IRX sur la carte, le menu n'a que ces lignes
    if not e.demarrer(3):
        return e
    a = e.ajouter('ECHO2')
    b = e.ajouter('ECHO3')
    c = e.ajouter('CARRE', ops=[('effacer', 0x39E7)])
    e.banc.images(6)
    e.comparer('départ : 3 fenêtres (Echo deux, ECHO3, Carre)')
    e.vers(900, 500)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    img = BA.vers565(e.banc.ecran())
    base = e.bur.image(pointeur=False)
    exp = E.pose_pointeur(base, *e.p)
    d = np.argwhere(img != exp)
    e.ok('clic droit sur le fond : quelque chose apparaît (le menu)', len(d) > 0, '')
    if len(d) == 0:
        return e
    y0, x0 = d.min(0)
    y1, x1 = d.max(0)
    e.note('le menu occupe la boîte x %d-%d, y %d-%d (%d x %d)' % (x0, x1, y0, y1, x1 - x0 + 1, y1 - y0 + 1))
    e.ok('§7 bis : le menu s\'ouvre à l\'endroit du clic (900, 500) : coin haut gauche de sa boîte', abs(x0 - 900) <= 2 and abs(y0 - 500) <= 2, 'boîte %s' % ((x0, y0, x1, y1),))
    # hors de la boîte du menu, l'écran est celui du modèle
    mk = np.ones(img.shape, dtype=bool)
    mk[y0:y1 + 1, x0:x1 + 1] = False
    e.ok('hors de la boîte du menu, l\'écran est inchangé (modèle sans menu)', bool((img[mk] == exp[mk]).all()))
    trouves = {}
    for lib in ('Quitter Irchystem', 'Echo deux', 'ECHO3.IRX', 'ECHO3', 'Carre', 'CARRE.IRX', 'Programmes'):
        trouves[lib] = e.chercher_texte(lib)
    e.note('textes trouvés dans le menu (police 8x16, deux couleurs) : %s' % {k: v for k, v in trouves.items() if v})
    e.ok('le menu porte « Quitter Irchystem »', bool(trouves['Quitter Irchystem']))
    e.ok('le menu porte le nom choisi « Echo deux » (Nom=FICHIER)', bool(trouves['Echo deux']))
    e.ok('le menu porte « Carre » (nom choisi)', bool(trouves['Carre']))
    e.ok('§7 bis : sans « Nom= », la ligne porte le nom du fichier SANS .IRX (« ECHO3 », pas « ECHO3.IRX »)', bool(trouves['ECHO3']) and not trouves['ECHO3.IRX'])
    e.ok('§7 bis : le menu n\'a pas de titre « Programmes »', not trouves['Programmes'])
    ordre = sorted([(trouves[k][0][1], k) for k in ('Echo deux', 'ECHO3', 'Carre', 'Quitter Irchystem') if trouves[k]])
    e.ok('les lignes sont dans l\'ordre de DEMARRE.TXT, « Quitter Irchystem » en dernier', [k for _, k in ordre] == ['Echo deux', 'ECHO3', 'Carre', 'Quitter Irchystem'], str(ordre))
    if not trouves['Quitter Irchystem']:
        return e
    # Échap ferme le menu sans rien faire
    m0 = e.marque()
    e.banc.touche(0x29)
    e.banc.images(6)
    e.comparer('§7 bis : Échap ferme le menu sans rien lancer')
    e.ok('Échap n\'a lancé aucun programme et n\'est pas livrée à une fenêtre', not [x for x in e.msgs(None, m0) if x[1] in ('OUVERT',)] and not e.evts('CARRE', m0, (6,)) and not e.evts('ECHO3', m0, (6,)), str(e.msgs(None, m0)[:4]))
    # menu rouvert près du bord bas droit : décalé pour rester à l'écran
    e.vers(1270, 710)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    img2 = BA.vers565(e.banc.ecran())
    exp2 = E.pose_pointeur(e.bur.image(pointeur=False), *e.p)
    d2 = np.argwhere(img2 != exp2)
    if len(d2):
        ya, xa = d2.min(0)
        yb, xb = d2.max(0)
        e.ok('§7 bis : clic droit en (1270, 710) : le menu est décalé et reste entier à l\'écran (boîte %d-%d × %d-%d)' % (xa, xb, ya, yb), xb <= 1279 and yb <= 719 and (xb - xa) >= 140, '')
    else:
        e.ok('clic droit près du bord : un menu apparaît', False, '')
    e.banc.touche(0x29)
    e.banc.images(6)
    e.vers(900, 500)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    # un clic gauche ailleurs ferme le menu
    e.vers(100, 600)
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(6)
    e.comparer('clic gauche sur le fond, hors du menu : le menu disparaît')
    # rouvrir et choisir « Carre » : une nouvelle fenêtre CARRE apparaît
    e.vers(900, 500)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    pos = e.chercher_texte('Carre')
    e.ok('menu rouvert : « Carre » trouvé', bool(pos), '')
    if pos:
        m = e.marque()
        e.clic(pos[0][0] + 20, pos[0][1] + 8)
        e.banc.images(30)
        n = [x for x in e.msgs('CARRE', m) if x[1] == 'OUVERT']
        e.ok('clic sur « Carre » : le programme CARRE est lancé (une nouvelle fenêtre)', len(n) == 1, str(e.msgs('CARRE', m)))
        if n:
            e.fnum['CARRE'] = int(n[0][2])
            fe = e.bur.creer('CARRE', e.fnum['CARRE'], 'Carre', 320, 200, [('effacer', 0x39E7)])
            e.comparer('la fenêtre lancée par le menu est en cascade (%d, %d), devant et active ; le menu a disparu' % (fe.x, fe.y))
    return e


def S07b_menu_25_lignes(noyau):
    """DEMARRE.TXT de 30 lignes : le menu n'en prend que les 16 premières (plus « Quitter Irchystem ») : comme les 16 places."""
    lignes = ['L%02d=ABSENT.IRX' % k for k in range(1, 31)]
    e = Essai('S07b_menu_25', noyau, lignes, programmes=())      # aucun autre .IRX : 16 lignes tout juste, sans « Suite... » (rapport 33)
    try:
        e.banc.souris(0, 0, 0)
        e.banc.images(1)
        e.banc.demarrer(max_images=900)
    except TimeoutError as ex:
        e.ok('le noyau démarre avec un DEMARRE.TXT de 30 lignes dont les fichiers manquent', False, str(ex)[:300])
        return e
    e.ok('le noyau démarre avec un DEMARRE.TXT de 30 lignes dont les fichiers manquent', True)
    e.banc.images(30)
    e.p = e.pointeur_mesure()
    e.vers(100, 40)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    trouves = {}
    for lib in ('L01', 'L12', 'L16', 'L17', 'L30', 'Quitter Irchystem'):
        trouves[lib] = e.chercher_texte(lib)
    e.ok('§7 bis : le menu montre L01, L12 et L16', all(trouves[k] for k in ('L01', 'L12', 'L16')), str({k: bool(v) for k, v in trouves.items()}))
    e.ok('§7 bis : il ne montre ni L17 ni L30 (16 lignes au plus, comme les 16 places)', not trouves['L17'] and not trouves['L30'], str({k: bool(v) for k, v in trouves.items()}))
    e.ok('… puis « Quitter Irchystem » en dernier', bool(trouves['Quitter Irchystem']) and trouves['L16'] and trouves['Quitter Irchystem'][0][1] > trouves['L16'][0][1], str(trouves))
    return e


def S08_deux_animes(noyau):
    """Deux programmes animés par IMAGE en même temps dans leurs fenêtres."""
    e = Essai('S08_deux_animes', noyau, ['ANIM.IRX', 'ANIM2.IRX'])
    if not e.demarrer(2):
        return e
    a = e.ajouter('ANIM', ops=P.ops_anim(0))
    b = e.ajouter('ANIM2', ops=P.ops_anim(0))
    e.banc.images(2)
    n0 = {p: dernier_n(e, p) for p in ('ANIM', 'ANIM2')}
    t = e.banc.cpu.cycles
    e.banc.images(60)
    n1 = {p: dernier_n(e, p) for p in ('ANIM', 'ANIM2')}
    sec = (e.banc.cpu.cycles - t) / 25.2e6
    for p in ('ANIM', 'ANIM2'):
        e.note('%s : %d images dessinées en %.2f s simulée (%.1f par seconde)' % (p, n1[p] - n0[p], sec, (n1[p] - n0[p]) / sec))
        e.ok('%s avance : au moins 30 images dessinées en 60 images de la carte' % p, n1[p] - n0[p] >= 30, '%d -> %d' % (n0[p], n1[p]))
    e.ok('les deux programmes avancent au même rythme (écart de numéro ≤ 3)', abs(n1['ANIM'] - n1['ANIM2']) <= 3, str(n1))
    # comparaison avec le modèle : plusieurs captures
    for k in range(5):
        e.banc.images(7 + k)
        ok = False
        img = BA.vers565(e.banc.ecran())
        na, nb = dernier_n(e, 'ANIM'), dernier_n(e, 'ANIM2')
        pos = E.chercher_pointeur(img)
        pos = tuple(e.p) if e.p and tuple(e.p) in pos else (pos[0] if pos else None)
        trouve = None
        for da in range(1, -4, -1):
            for db in range(1, -4, -1):
                a.ops, b.ops = P.ops_anim(max(na + da, 0)), P.ops_anim(max(nb + db, 0))
                exp = e.bur.image(pointeur=False)
                if pos:
                    exp = E.pose_pointeur(exp, *pos)
                if (img == exp).all():
                    trouve = (da, db)
                    break
            if trouve:
                break
        e.ok('capture %d : écran = modèle avec ANIM n=%s, ANIM2 n=%s (dernier numéro écrit %d et %d)' % (k, '?' if not trouve else na + trouve[0], '?' if not trouve else nb + trouve[1], na, nb),
             trouve is not None, 'aucune combinaison de n proche des numéros écrits ne donne l\'écran')
        if trouve is None:
            png(os.path.join(SORTIE, 'S08_capture%d.png' % k), e.banc.ecran())
    # déplacer une fenêtre animée : elle continue
    px, py = a.point_barre()
    e.glisser(px, py, 300, 200, pas_max=40)
    e.relacher()
    a.x += 300
    a.y += 200
    e.bur.activer(a)
    n2 = dernier_n(e, 'ANIM')
    e.banc.images(10)
    e.ok('ANIM continue d\'avancer pendant et après le déplacement', dernier_n(e, 'ANIM') > n2, '%d -> %d' % (n2, dernier_n(e, 'ANIM')))
    return e


def dernier_n(e, prog):
    n = 0
    for x in e.msgs(prog):
        if len(x) == 3 and x[1] == 'I':
            n = int(x[2])
    return n


def S09_souris_evenements(noyau):
    """BOUGE / APPUI / LACHE dans la zone utile : coordonnées, boutons."""
    e = Essai('S09_souris', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)
    zx, zy = a.zone0()
    m = e.marque()
    e.vers(zx + 20, zy + 30)
    e.banc.images(4)
    ev = e.evts('ECHO', m, (3,))
    e.ok('le pointeur entre dans la zone utile : BOUGE (3) livré', len(ev) >= 1, str(e.evts('ECHO', m)))
    if ev:
        e.ok('dernier BOUGE : x, y dans la zone utile = (20, 30), boutons 0', ev[-1][2:5] == (20, 30, 0), str(ev[-1]))
        e.ok('le champ f du BOUGE est le numéro de la fenêtre', ev[-1][1] == e.fnum['ECHO'], str(ev[-1]))
    m = e.marque()
    e.banc.bouger(7, -3)
    e.p = (e.p[0] + 7, e.p[1] - 3)
    e.banc.images(3)
    ev = e.evts('ECHO', m, (3,))
    e.ok('BOUGE après un déplacement de (+7, -3) : x, y = (27, 27)', ev and ev[-1][2:4] == (27, 27), str(ev))
    # APPUI gauche
    m = e.marque()
    e.banc.souris(0, 0, 1)
    e.banc.images(3)
    ev = e.evts('ECHO', m)
    ap = [t for t in ev if t[0] == 4]
    e.ok('bouton gauche appuyé : un APPUI (4) avec boutons = 1 à (27, 27)', len(ap) == 1 and ap[0][2:5] == (27, 27, 1), str(ev))
    # déplacement bouton tenu : BOUGE avec boutons=1
    m = e.marque()
    e.banc.souris(10, 5, 1)
    e.p = (e.p[0] + 10, e.p[1] + 5)
    e.banc.images(3)
    ev = [t for t in e.evts('ECHO', m, (3,))]
    e.ok('bouton tenu + déplacement : BOUGE avec boutons = 1 à (37, 32)', ev and ev[-1][2:5] == (37, 32, 1), str(ev))
    # bouton tenu puis sortie de la fenêtre : BOUGE continue (« bouton tenu après un appui dedans »)
    m = e.marque()
    e.banc.souris(0, 0, 1)
    e.banc.bouger(-50, 0, 1)
    e.p = (e.p[0] - 50, e.p[1])
    e.banc.images(3)
    ev = e.evts('ECHO', m, (3,))
    e.ok('bouton tenu, pointeur sorti de la zone utile : les BOUGE continuent', len(ev) >= 1, str(e.evts('ECHO', m)))
    if ev:
        e.ok('… avec x = -13 (hors de la zone utile, à gauche), y = 32', ev[-1][2:4] == (37 - 50, 32), str(ev[-1]))
    # LACHE
    m = e.marque()
    e.banc.souris(0, 0, 0)
    e.banc.images(3)
    ev = e.evts('ECHO', m)
    lc = [t for t in ev if t[0] == 5]
    e.ok('bouton relâché hors de la zone, après un appui dedans : LACHE (5) boutons = 1', len(lc) == 1 and lc[0][4] == 1, str(ev))
    # boutons droit et milieu
    for b, nom in ((2, 'droit'), (4, 'milieu')):
        e.vers(zx + 50, zy + 50)
        e.banc.images(3)
        m = e.marque()
        e.banc.souris(0, 0, b)
        e.banc.images(3)
        e.banc.souris(0, 0, 0)
        e.banc.images(3)
        ev = e.evts('ECHO', m)
        ap = [t for t in ev if t[0] == 4]
        lc = [t for t in ev if t[0] == 5]
        e.ok('bouton %s : APPUI puis LACHE avec boutons = %d à (50, 50)' % (nom, b), len(ap) == 1 and ap[0][2:5] == (50, 50, b) and len(lc) == 1 and lc[0][4] == b, str(ev))
    # clic bref plus rapide que l'image (SOU_ETAT[6:4])
    m = e.marque()
    e.banc.souris(0, 0, 1)
    e.banc.souris(0, 0, 0)
    e.banc.images(4)
    ev = e.evts('ECHO', m)
    e.ok('appui + relâchement dans la même image : APPUI et LACHE livrés tous les deux', [t[0] for t in ev if t[0] in (4, 5)] == [4, 5], str(ev))
    # deux clics rapides, chacun dans son image
    m = e.marque()
    for k in range(3):
        e.banc.souris(0, 0, 1)
        e.banc.images(1)
        e.banc.souris(0, 0, 0)
        e.banc.images(1)
    e.banc.images(3)
    ev = e.evts('ECHO', m)
    e.ok('trois clics, chacun sur une image : 3 APPUI et 3 LACHE dans l\'ordre', [t[0] for t in ev if t[0] in (4, 5)] == [4, 5] * 3, str(ev))
    # deux clics du MÊME bouton dans la même image : un seul (§8)
    m = e.marque()
    e.banc.souris(0, 0, 1)
    e.banc.souris(0, 0, 0)
    e.banc.souris(0, 0, 1)
    e.banc.souris(0, 0, 0)
    e.banc.images(4)
    ev = e.evts('ECHO', m)
    e.ok('§8 : deux clics du même bouton dans la même image n\'en font qu\'un : 1 APPUI, 1 LACHE', [t[0] for t in ev if t[0] in (4, 5)] == [4, 5], str(ev))
    # un clic gauche et un clic droit dans la même image : chacun son APPUI
    m = e.marque()
    e.banc.souris(0, 0, 1)
    e.banc.souris(0, 0, 3)
    e.banc.souris(0, 0, 0)
    e.banc.images(4)
    ev = e.evts('ECHO', m)
    e.ok('§8 (v0.3) : gauche puis droit dans la même image : APPUI gauche, APPUI droit, puis LACHE gauche, LACHE droit',
         [(t[0], t[4]) for t in ev if t[0] in (4, 5)] == [(4, 1), (4, 2), (5, 1), (5, 2)], str([(t[0], t[4]) for t in ev]))
    m = e.marque()
    e.banc.souris(0, 0, 4)
    e.banc.souris(0, 0, 6)
    e.banc.souris(0, 0, 7)
    e.banc.souris(0, 0, 0)
    e.banc.images(4)
    ev = e.evts('ECHO', m)
    e.ok('§8 (v0.3) : trois boutons dans la même image : APPUI gauche, droit, milieu, puis LACHE dans le même ordre',
         [(t[0], t[4]) for t in ev if t[0] in (4, 5)] == [(4, 1), (4, 2), (4, 4), (5, 1), (5, 2), (5, 4)], str([(t[0], t[4]) for t in ev]))
    # sur le cadre (hors zone utile) pas de BOUGE
    m = e.marque()
    e.vers(a.x + 2, a.y + 3)
    e.banc.images(3)
    e.vers(a.x + 60, a.y + 11)
    e.banc.images(3)
    ev = e.evts('ECHO', m, (3,))
    e.ok('pointeur sur le cadre / la barre de titre : pas de BOUGE', not ev, str(ev))
    # par-dessus une autre fenêtre : ECHO derrière, pas de BOUGE (pas testé : le contrat ne le dit pas)
    return e


def S10_clavier(noyau):
    """TOUCHE : Latin-1, modificateurs, touches spéciales ; seulement la fenêtre active."""
    e = Essai('S10_clavier', noyau, ['ECHO.IRX', 'ECHO2.IRX'])
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('ECHO2')
    e.banc.images(4)
    m = e.marque()

    def tape(hid, mods=()):
        mm = e.marque()
        e.banc.touche(hid, mods)
        e.banc.images(2)
        return e.evts('ECHO2', mm, (6,)), e.evts('ECHO', mm, (6,))

    ev, autre = tape(BA.hid_lettre('a'))
    e.ok('touche a : TOUCHE 97 (\'a\'), mods 0, reçue par la fenêtre active (ECHO2) seulement', [t[5:] for t in ev] == [(97, 0)] and not autre, '%s / %s' % (ev, autre))
    e.ok('l\'événement TOUCHE porte f = numéro de fenêtre de ECHO2', ev and ev[0][1] == e.fnum['ECHO2'], str(ev))
    ev, _ = tape(BA.hid_lettre('a'), (MAJ_G,))
    e.ok('Maj + a : TOUCHE 65 (\'A\'), mods = 2 (Maj gauche = bit 1 de TOUCHES[7])', [t[5:] for t in ev] == [(65, 2)], str(ev))
    ev, _ = tape(0x1E)
    e.ok('touche HID 0x1E sans Maj : TOUCHE 38 (« & », AZERTY du moniteur)', [t[5:] for t in ev] == [(38, 0)], str(ev))
    ev, _ = tape(0x1E, (MAJ_G,))
    e.ok('Maj + HID 0x1E : TOUCHE 49 (« 1 »), mods 2', [t[5:] for t in ev] == [(49, 2)], str(ev))
    ev, _ = tape(HID_ENTREE)
    e.ok('Entrée : TOUCHE 13', [t[5] for t in ev] == [13], str(ev))
    ev, _ = tape(HID_ECHAP)
    e.ok('Échap : TOUCHE 27', [t[5] for t in ev] == [27], str(ev))
    ev, _ = tape(HID_RETOUR)
    e.ok('← (retour arrière) : TOUCHE 8', [t[5] for t in ev] == [8], str(ev))
    ev, _ = tape(0x2B)
    e.ok('§8 : Tab : TOUCHE 9', [t[5] for t in ev] == [9], str(ev))
    ev, _ = tape(HID_ESPACE)
    e.ok('Espace : TOUCHE 32', [t[5] for t in ev] == [32], str(ev))
    fl = []
    for nom, hid in (('→', HID_DROITE), ('←', HID_GAUCHE), ('↓', HID_BAS), ('↑', HID_HAUT), ('F1', HID_F1)):
        ev, _ = tape(hid)
        fl.append((nom, ev[0][5] if ev else None))
    e.ok('§8 : touches spéciales = 0x100 + HID : → 0x14F, ← 0x150, ↓ 0x151, ↑ 0x152, F1 0x13A', [c for _, c in fl] == [0x14F, 0x150, 0x151, 0x152, 0x13A], str([(n, hex(c or 0)) for n, c in fl]))
    ev, _ = tape(BA.hid_lettre('a'), (ALT_G,))
    e.ok('§8 : Alt + a : touche 97, mods 4', [t[5:] for t in ev] == [(97, 4)], str(ev))
    ev, _ = tape(BA.hid_lettre('a'), (CTRL_G,))
    e.ok('§8 : Ctrl + a : touche 97 (pas de caractère de contrôle), mods 1', [t[5:] for t in ev] == [(97, 1)], str(ev))
    ev, _ = tape(BA.hid_lettre('a'), (0xE5,))
    e.ok('§8 : Maj droite + a : touche 65, mods 0x20', [t[5:] for t in ev] == [(65, 0x20)], str(ev))
    ev, _ = tape(BA.hid_lettre('e'), (0xE6,))
    e.ok('§8 (v0.3) : AltGr + e (sans caractère AltGr) : touche 101, mods 64', [t[5:] for t in ev] == [(101, 64)], str(ev))
    recu = []
    for c in BA.ALTGR:                                  # 0x0F01 : ~ # { [ | ` \\ ^ @ ] } par AltGr et la rangée des chiffres
        ev, _ = tape(BA.ALTGR[c], (0xE6,))
        recu.append([t[5:] for t in ev] == [(ord(c), 64)])
    e.ok('§8 (0x0F01) : AltGr et la rangée des chiffres : %s, mods 64' % ' '.join(BA.ALTGR), all(recu), str(recu))
    ev, _ = tape(0x1E, (0xE6,))
    e.ok('§8 : AltGr + 1 (sans caractère AltGr) : « & », mods 64', [t[5:] for t in ev] == [(38, 64)], str(ev))
    ev, _ = tape(0x1F)
    e.ok('§8 : la même touche sans AltGr : « é »', [t[5:] for t in ev] == [(0xE9, 0)], str(ev))
    # ordre de frappe
    mm = e.marque()
    for c in 'bonjour':
        e.banc.touche(BA.hid_lettre(c), duree=1)
    e.banc.images(3)
    ev = e.evts('ECHO2', mm, (6,))
    e.ok('« bonjour » tapé : 7 TOUCHE dans l\'ordre', ''.join(chr(t[5]) for t in ev) == 'bonjour', str(ev))
    # clic sur ECHO : les touches vont à ECHO
    px, py = point_libre(e.bur, a)
    e.clic(px, py)
    e.bur.activer(a)
    e.banc.images(3)
    mm = e.marque()
    e.banc.touche(BA.hid_lettre('z'))
    e.banc.images(2)
    e.ok('après un clic dans ECHO : la touche z va à ECHO, plus à ECHO2', [t[5] for t in e.evts('ECHO', mm, (6,))] == [122] and not e.evts('ECHO2', mm, (6,)),
         '%s / %s' % (e.evts('ECHO', mm), e.evts('ECHO2', mm)))
    # touche tenue : une seule TOUCHE (pas de répétition promise)
    mm = e.marque()
    e.banc.cpu.touche(BA.hid_lettre('k'), True)
    e.banc.images(30)
    e.banc.cpu.touche(BA.hid_lettre('k'), False)
    e.banc.images(3)
    e.ok('§8 : une touche tenue 30 images donne UN seul TOUCHE (pas de répétition)', len(e.evts('ECHO', mm, (6,))) == 1, str(e.evts('ECHO', mm, (6,))))
    return e


def S11_effets_programme(noyau):
    """Ce que les programmes demandent : dessiner sans montrer, montrer, titre, placer, fermer_fenetre."""
    e = Essai('S11_effets', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)
    e.comparer('fenêtre ECHO : cadre, zone utile (rect, ligne, texte, copie) comme le modèle')
    # u : le programme dessine un autre motif SANS montrer
    e.banc.touche(BA.hid_lettre('u'))
    e.banc.images(8)
    e.comparer('dessiné sans montrer() : l\'écran ne change pas')
    e.banc.touche(BA.hid_lettre('d'))
    e.banc.images(4)
    a.ops = P.ops_fixes(1)
    e.comparer('après montrer() : la zone utile montre le nouveau dessin')
    # titre
    e.banc.touche(BA.hid_lettre('t'))
    e.banc.images(6)
    a.titre = 'Autre titre'
    e.comparer('titre(f, "Autre titre") : titre centré en gras (fenêtre active)')
    # placer
    e.banc.touche(BA.hid_lettre('p'))
    e.banc.images(6)
    a.x, a.y = 300, 200
    e.comparer('placer(f, 300, 200) : le cadre est en (300, 200)')
    # fermer_fenetre puis return
    m = e.marque()
    e.banc.touche(BA.hid_lettre('c'))
    e.banc.images(6)
    e.bur.fermer(a)
    e.comparer('fermer_fenetre(f) : la fenêtre disparaît')
    return e


def S12_quitter_programme(noyau):
    """Un programme qui finit (return, quitter()) : sa fenêtre disparaît, sa place est rendue (on peut le relancer)."""
    e = Essai('S12_quitter', noyau, ['ECHO.IRX', 'LANCE.IRX'])
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('LANCE', ops=[('effacer', 0xD69A), ('texte', 8, 8, 'Lance ECHO2', 0, P.TRANSP)])
    e.banc.images(4)
    # lancer("ECHO2.IRX") par le programme LANCE (active : dernière créée)
    m = e.marque()
    e.banc.touche(BA.hid_lettre('l'))
    e.banc.images(30)
    r = [x for x in e.msgs('LANCE', m) if x[1] == 'LANCE']
    e.ok('lancer("ECHO2.IRX") rend une place (≥ 0)', r and int(r[0][2]) >= 0 and int(r[0][2]) < 0x8000, str(r))
    n = [x for x in e.msgs('ECHO2', m) if x[1] == 'OUVERT']
    e.ok('le programme lancé ouvre sa fenêtre', len(n) == 1, str(e.msgs('ECHO2', m)))
    if n:
        e.fnum['ECHO2'] = int(n[0][2])
        e.bur.creer('ECHO2', e.fnum['ECHO2'], 'Deux', 240, 140, P.ops_fixes(1))
        e.comparer('fenêtre du programme lancé : en cascade, devant, active')
    # touche q : return 5 ; touche x : quitter(7)
    m = e.marque()
    e.banc.touche(BA.hid_lettre('q'))
    e.banc.images(8)
    fin = [x for x in e.msgs('ECHO2', m) if x[1] == 'FIN']
    e.ok('touche q dans ECHO2 : le programme finit (return 5)', fin and fin[0][2] == '5', str(e.msgs('ECHO2', m)))
    g = e.bur.par_prog('ECHO2')
    if g:
        fermer_comparer(e, g[0], 'la fenêtre de ECHO2 a disparu avec son programme (sortie de main = quitter)')
    # relancer le même : place rendue
    m = e.marque()
    e.banc.touche(BA.hid_lettre('l'))
    e.banc.images(30)
    r = [x for x in e.msgs('LANCE', m) if x[1] == 'LANCE']
    e.ok('on peut relancer ECHO2.IRX après sa fin (la place est rendue)', r and 0 <= int(r[0][2]) < 0x8000, str(r))
    # quitter(7) par x : cette fois dans ECHO2 qui est active
    m = e.marque()
    e.banc.touche(BA.hid_lettre('x'))
    e.banc.images(8)
    fin = [x for x in e.msgs('ECHO2', m) if x[1] == 'FIN']
    e.ok('touche x : quitter(7) : le programme finit', fin and fin[0][2] == '7', str(e.msgs('ECHO2', m)))
    return e


def _file(noyau, nom, touches, bouge_avant=False, bouge_apres=False, prog='DEUX'):
    """Le programme DEUX n'écoute que sa fenêtre B ; on charge la file de A (active) avec : 40 rapports de souris (bouge_avant), `touches` touches,
    40 rapports de souris (bouge_apres) ; puis un clic dans B lui fait tout lire (-1). Rend (essai, événements de A dans l'ordre, lettres tapées)."""
    e = Essai(nom, noyau, [prog + '.IRX'])
    if not e.demarrer(2):
        return e, None, None
    a = e.ajouter(prog, ops=[('effacer', 0xD69A), ('rect', 10, 10, 60, 40, P.ROUGE), ('texte', 8, 56, 'A', 0, P.TRANSP)])
    b = e.bur.creer(prog, e.ouvert(prog)[1], 'Fen B', 300, 200, [('effacer', 0xFFFF), ('rect', 5, 5, 40, 40, P.VERT)])
    e.banc.images(4)
    px, py = point_libre(e.bur, a)
    e.clic(px, py)
    e.bur.activer(a)
    e.banc.images(3)
    m = e.marque()
    zx, zy = a.zone0()

    def frotter():
        for k in range(40):
            d = 1 if k % 2 == 0 else -1
            e.banc.souris(d, 0, 0)
            e.p = (e.p[0] + d, e.p[1])
            e.banc.images(1)

    if bouge_avant:
        frotter()
    lettres = 'abcdefghijklmnoprstuvwxyz'                 # sans « q » (qui ferait quitter le programme)
    tap = [lettres[k % len(lettres)] for k in range(touches)]
    for c in tap:
        e.banc.touche(BA.hid_lettre(c), duree=1)
    if bouge_apres:
        frotter()
    e.banc.images(4)
    e.fin_xy = (e.p[0] - zx, e.p[1] - zy)
    e.ok('le programme n\'a rien lu de A pendant ce temps', not e.evts(prog, m, (3, 6)), str(e.evts(prog, m)[:5]))
    px, py = point_libre(e.bur, b)
    e.clic(px, py)
    e.bur.activer(b)
    e.banc.images(30)
    fa = e.ouvert(prog)[0]
    ea = [t for t in e.evts(prog, m) if t[1] == fa]
    return e, ea, tap


def S13a_file_12(noyau):
    """File de 32 : 40 rapports de souris = 1 seul BOUGE (remplacé) ; 12 TOUCHE tous livrés, dans l'ordre."""
    e, ea, tap = _file(noyau, 'S13a_file_12', 12, bouge_avant=True)
    if ea is None:
        return e
    tk = [t for t in ea if t[0] == 6]
    bg = [t for t in ea if t[0] == 3]
    apres_lache = []
    lc = [i for i, t in enumerate(ea) if t[0] == 5]
    i0 = (lc[-1] + 1) if lc else 0
    entre = [t for t in ea[i0:] if t[0] == 3]
    e.ok('§8 : 40 rapports de souris sans bouton : UN seul BOUGE en file (le dernier de la file est un BOUGE : il est remplacé)', len(entre) == 1, str([t for t in ea[i0:]][:6]))
    if entre:
        e.ok('… il porte la dernière position (x, y) = %s' % (e.fin_xy,), entre[0][2:4] == e.fin_xy and entre[0][4] == 0, str(entre[0]))
    e.ok('les 12 TOUCHE tapées sont toutes arrivées à A, dans l\'ordre', [chr(t[5]) for t in tk] == tap, str([chr(t[5]) for t in tk]))
    e.note('file de A : %d événements : %s' % (len(ea), [t[0] for t in ea]))
    e.ok('pas de message « file pleine » (moins de 32 événements)', 'file pleine' not in e.banc.uart(), '')
    return e


def S13b_file_pleine(noyau):
    """File de 32 pleine : 40 touches : les premières sont gardées, le reste est perdu, avec UN message sur l'UART."""
    e, ea, tap = _file(noyau, 'S13b_file_pleine', 40, bouge_avant=True)
    if ea is None:
        return e
    tk = [t for t in ea if t[0] == 6]
    avant = [t for t in ea if ea.index(t) < ea.index(tk[0])] if tk else ea
    n0 = ea.index(tk[0]) if tk else len(ea)
    e.note('file de A : %d événements avant les touches, %d TOUCHE livrées sur 40, types %s' % (n0, len(tk), [t[0] for t in ea]))
    e.ok('§8 : la file tient 32 événements tous types confondus : %d avant les touches + %d TOUCHE = 32' % (n0, 32 - n0), len(tk) == 32 - n0, 'TOUCHE livrées : %d' % len(tk))
    e.ok('les TOUCHE gardées sont les PREMIÈRES tapées (le nouveau est perdu)', [chr(t[5]) for t in tk] == tap[:len(tk)], str([chr(t[5]) for t in tk]))
    u = e.banc.uart()
    nb = u.count('Irchystem : file pleine (DEUX.IRX)')
    e.ok('§8 : « Irchystem : file pleine (DEUX.IRX) » écrit UNE fois sur l\'UART', nb == 1, 'écrit %d fois ; UART : %r' % (nb, u[-200:]))
    return e


def S13c_bouge_17(noyau):
    """BOUGE ajouté seulement s'il reste au moins 17 places : 20 touches (12 places libres) puis de la souris : aucun BOUGE."""
    e, ea, tap = _file(noyau, 'S13c_bouge_17', 20, bouge_apres=True)
    if ea is None:
        return e
    tk = [i for i, t in enumerate(ea) if t[0] == 6]
    e.ok('les 20 TOUCHE sont là', len(tk) == 20, str(len(tk)))
    if tk:
        apres = [t for t in ea[tk[0]:] if t[0] == 3]
        e.ok('§8 : file à 12 places libres (< 17) : les BOUGE qui suivent sont jetés (aucun BOUGE après la première touche)', not apres, str(apres[:3]))
    return e


def S13d_bouge_limite(noyau):
    """La limite exacte : file à 15 événements (17 libres) : le BOUGE est ajouté ; à 16 (16 libres) : jeté."""
    n = {}
    e0, ea0, _ = _file(noyau, 'S13d0_etalon', 0)
    if ea0 is None:
        return e0
    p = len(ea0) - (1 if ea0 and ea0[-1][0] == 8 else 0)      # événements en file avant les touches (sans l'INACTIVE final du clic sur B)
    e0.note('étalon : %d événements en file avant les touches (types %s)' % (p, [t[0] for t in ea0]))
    for nom, k, attendu in (('S13d1_17_libres', 15 - p, True), ('S13d2_16_libres', 16 - p, False)):
        if k < 0:
            e0.ok('(préparation) l\'étalon a trop d\'événements pour la limite', False, str(p))
            continue
        e, ea, tap = _file(noyau, nom, k, bouge_apres=True)
        if ea is None:
            continue
        tk = [i for i, t in enumerate(ea) if t[0] == 6]
        apres = [t for t in (ea[tk[0]:] if tk else ea) if t[0] == 3]
        try:
            os.remove(e.banc.img)
        except OSError:
            pass
        e0.ok('§8 : %d événements en file (%d libres) puis de la souris : BOUGE %s' % (p + k, 32 - p - k, 'ajouté (un seul)' if attendu else 'jeté'),
              (len(apres) == 1) if attendu else (len(apres) == 0), str([t[0] for t in ea]))
    return e0


def S13e_image_unique(noyau):
    """Un seul IMAGE en attente : A est animée mais son programme n'écoute que B."""
    e, ea, tap = _file(noyau, 'S13e_image', 12, prog='DEUXI')
    if ea is None:
        return e
    tk = [i for i, t in enumerate(ea) if t[0] == 6]
    im = [t for t in (ea[:tk[-1]] if tk else ea) if t[0] == 2]
    e.ok('§8 : A animée, programme occupé ailleurs 40 images : UN seul IMAGE en attente (pas une rafale)', len(im) == 1, 'IMAGE : %d ; types %s' % (len(im), [t[0] for t in ea][:30]))
    e.ok('les 12 TOUCHE sont intactes', [chr(ea[i][5]) for i in tk] == tap, '')
    return e


def S14_banques(noyau):
    """banque(n) : 14 banques en plus par programme, disjointes entre deux programmes qui tournent en même temps."""
    e = Essai('S14_banques', noyau, ['BANQ.IRX', 'BANQ2.IRX', 'INFO.IRX'])
    if not e.demarrer(3):
        return e
    e.banc.images(80)
    for p in ('BANQ', 'BANQ2'):
        ms = e.msgs(p)
        bs = [int(x[2]) for x in ms if x[1] == 'B']
        bs = [v - 65536 if v >= 32768 else v for v in bs]
        nb = [int(x[2]) for x in ms if x[1] == 'NB']
        mal = [int(x[2]) for x in ms if x[1] == 'MAL']
        e.ok('%s : banque(0) à banque(13) donnent 14 numéros ≥ 0, distincts, et banque(14) = -1' % p,
             len(bs) == 15 and all(v >= 0 for v in bs[:14]) and len(set(bs[:14])) == 14 and bs[14] == -1, str(bs))
        e.ok('%s : après 40 images (l\'autre programme a tourné), ses repères sont intacts' % p, mal == [0], str(ms[-3:]))
        e.p_bs = getattr(e, 'p_bs', {})
        e.p_bs[p] = set(bs[:14])
    if hasattr(e, 'p_bs') and len(e.p_bs) == 2:
        e.ok('les banques de BANQ et de BANQ2 sont disjointes', not (e.p_bs['BANQ'] & e.p_bs['BANQ2']), str(e.p_bs))
        tout = e.p_bs['BANQ'] | e.p_bs['BANQ2']
        e.note('numéros de banques rendus : BANQ %s ; BANQ2 %s' % (sorted(e.p_bs['BANQ']), sorted(e.p_bs['BANQ2'])))
        e.ok('ces banques ne sont pas celles du code et des données des places (64 + 16 k, 65 + 16 k)', all(v not in {64 + 16 * k for k in range(16)} | {65 + 16 * k for k in range(16)} for v in tout), str(sorted(tout)))
    ms = e.msgs('INFO')
    v = {x[1]: int(x[2]) for x in ms if len(x) == 3 and x[1] in ('V', 'L', 'H', 'C')}
    e.ok('version() >= 0x0501 (0x0501 au contrat 05, 0x0601 au 06, 0x0701 au 07, 0x0801 et 0x0802 au 08, 0x0901 et 0x0902 au 09, 0x0B01 au 11, 0x0C02 au 13, 0x0D01 au 18, 0x0E01 au 26, 0x0F01 au 30, 0x0F02 au 36), ecran_large() = 1280, ecran_haut() = 720', (v.get('V') or 0) in (0x0501, 0x0601, 0x0701, 0x0801, 0x0802, 0x0901, 0x0902, 0x0B01, 0x0C02, 0x0D01, 0x0E01, 0x0F01, 0x0F02, 0x0F03) and v.get('L') == 1280 and v.get('H') == 720, str(v))
    e.ok('carte() : bit 0 (LINE_V) et bit 1 (v2) comme la carte émulée (%s)' % e.banc.carte, v.get('C') == e.banc.carte.code, str(v))
    return e


def S15_lenteur(noyau):
    """Un programme qui garde la main plus de 100 ms : le noyau écrit son nom sur l'UART ; l'écran se fige le temps de sa boucle."""
    e = Essai('S15_lenteur', noyau, ['ECHO.IRX', 'HOG.IRX'])
    if not e.demarrer(2):
        return e
    e.banc.images(30)
    u = e.banc.uart()
    ligne = [l for l in u.split('\n') if 'HOG' in l.upper() and not l.startswith('@')]
    e.ok('§9 : le noyau nomme sur l\'UART, par son NOM DE FICHIER, le programme qui dépasse 100 ms : « Irchystem : HOG.IRX a garde la main N ms »',
         any(re.fullmatch(r'Irchystem : HOG\.IRX a garde la main \d+ ms', l.strip()) for l in ligne), repr(u[-300:]))
    hog = [x for x in e.msgs('HOG') if x[1] == 'HOG']
    e.note('HOG a mesuré %s ms de boucle ; le noyau a écrit : %s' % (hog[0][2] if hog else '?', ligne[:2]))
    return e


def S16_places(noyau):
    """16 places au plus : lancer() rend -1 quand elles sont toutes prises."""
    e = Essai('S16_places', noyau, ['LANCE.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('LANCE', ops=[('effacer', 0xD69A), ('texte', 8, 8, 'Lance ECHO2', 0, P.TRANSP)])
    e.banc.images(4)
    m = e.marque()
    e.banc.touche(BA.hid_lettre('m'))
    e.banc.images(300)
    r = [int(x[2]) for x in e.msgs('LANCE', m) if x[1] == 'LANCE']
    r = [v - 65536 if v >= 32768 else v for v in r]
    ok_n = [v for v in r if v >= 0]
    e.note('20 appels à lancer("ECHO3.IRX") : %s' % r)
    e.ok('on a eu 20 réponses', len(r) == 20, str(r))
    e.ok('15 lancements réussis (16 places, une est celle de LANCE), puis -1', len(ok_n) == 15 and r[15:] == [-1] * 5, str(r))
    e.ok('les places rendues sont distinctes', len(set(ok_n)) == len(ok_n), str(ok_n))
    e.banc.images(60)
    fen = e.ouvert('ECHO3')
    e.ok('15 fenêtres ECHO3 ouvertes', len(fen) == 15, str(len(fen)))
    for f in fen:
        e.bur.creer('ECHO3', f, 'Trois', 200, 120, P.ops_fixes(2))
    e.banc.images(20)
    e.comparer('16 fenêtres en cascade (40, 40) + 24 k, la dernière créée devant et active')
    return e


def S17_quitter_irchystem(noyau):
    """« Quitter Irchystem » : tout se ferme, retour au moniteur (GFX_DISP = 0, DISP_W/H = 640 x 360, banques, pile), relance possible."""
    e = Essai('S17_quitter_irchystem', noyau, ['ECHO.IRX', 'ANIM.IRX'])
    cpu0 = None
    if not e.banc.cpu:
        return e
    # état du moniteur avant RUN
    cpu = e.banc.cpu
    e.banc.images(2)
    avant = dict(bank0=cpu.bank[0] if hasattr(cpu, 'bank') else None, bank1=cpu.bank[1] if hasattr(cpu, 'bank') else None, r6=cpu.r[6], r4=cpu.r[4], r5=cpu.r[5])
    if not e.demarrer(2):
        return e
    e.ajouter('ECHO')
    e.ajouter('ANIM', ops=P.ops_anim(0))
    e.banc.images(10)
    e.vers(900, 500)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    pos = e.chercher_texte('Quitter Irchystem')
    e.ok('le menu du fond montre « Quitter Irchystem »', bool(pos), '')
    if not pos:
        return e
    m = e.marque()
    e.clic(pos[0][0] + 30, pos[0][1] + 8)
    e.banc.images(60)
    for p in ('ECHO', 'ANIM'):
        ev = e.evts(p, m, (1,)) if p == 'ECHO' else [x for x in e.msgs(p, m) if x[1] == 'E' and x[2] == '1']
        e.ok('%s a reçu FERMER' % p, len(ev) >= 1, str(e.msgs(p, m)[-3:]))
    fins = [x[0] for x in e.msgs(None, m) if x[1] == 'FIN']
    e.ok('les deux programmes ont fini', set(fins) == {'ECHO', 'ANIM'}, str(fins))
    st = e.banc.etat_affichage()
    e.ok('retour au moniteur : GFX_DISP = 0', st['disp'] & 3 == 0 and e.banc.gfx.disp == 0, str(st))
    e.ok('retour au moniteur : DISP_W = 640, DISP_H = 360', (e.banc.gfx.disp_w, e.banc.gfx.disp_h) == (640, 360), str((e.banc.gfx.disp_w, e.banc.gfx.disp_h)))
    u = e.banc.uart()
    e.ok('le moniteur redonne son invite (« > » en fin d\'UART)', u.rstrip().endswith('>'), repr(u[-60:]))
    ap = dict(bank0=cpu.bank[0] if hasattr(cpu, 'bank') else None, bank1=cpu.bank[1] if hasattr(cpu, 'bank') else None, r6=cpu.r[6])
    e.note('avant RUN : %s ; après « Quitter » : %s (le moniteur peut avoir changé la pile entre-temps)' % (avant, ap))
    if hasattr(cpu, 'bank'):
        e.ok('banques BANK0/BANK1 rendues comme avant le RUN', (ap['bank0'], ap['bank1']) == (avant['bank0'], avant['bank1']), '%s / %s' % (avant, ap))
    # relance
    mm = e.marque()
    e.banc.cpu.uart_rx.extend(b'RUN IRCHYS.IMX\r')
    e.banc.images(300)
    d2 = e.banc.etat_affichage()
    e.ok('le noyau se relance (image F16 de nouveau) et lance DEMARRE.TXT', d2['disp'] & 3 == 1 and len([x for x in e.msgs(None, mm) if x[1] == 'OUVERT']) == 2,
         '%s %s' % (d2, e.msgs(None, mm)[:4]))
    return e


def _ouvrir_menu_quitter(e):
    e.vers(900, 500)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    return e.chercher_texte('Quitter Irchystem')


def _images_jusqu_au_moniteur(e, depuis_msg=None, max_images=200):
    """Avance image par image jusqu'à ce que la carte ne montre plus l'image F16 ; rend (images écoulées, images depuis le 1er FERMER vu de `depuis_msg`)."""
    k, kf = 0, None
    while k < max_images:
        e.banc.images(1)
        k += 1
        if kf is None and depuis_msg and any(x[1] == 'E' and x[2] == '1' and x[0] == depuis_msg for x in e.banc.messages()):
            kf = k
        if e.banc.etat_affichage()['disp'] & 3 == 0:
            return k, (None if kf is None else k - kf)
    return None, None


def S17b_quitter_sourd(noyau):
    """« Quitter Irchystem » avec un programme qui ignore FERMER : arrêté de force après 60 images ; sans lui, retour rapide."""
    e = Essai('S17b_quitter_sourd', noyau, ['ECHO.IRX', 'SOURD.IRX'])
    if not e.demarrer(2):
        return e
    e.ajouter('ECHO')
    e.ajouter('SOURD')
    e.banc.images(10)
    pos = _ouvrir_menu_quitter(e)
    e.ok('le menu du fond montre « Quitter Irchystem »', bool(pos), '')
    if not pos:
        return e
    m = e.marque()
    e.vers(pos[0][0] + 30, pos[0][1] + 8)
    e.banc.images(2)
    e.banc.souris(0, 0, 1)
    e.banc.images(1)
    e.banc.souris(0, 0, 0)
    k, kf = _images_jusqu_au_moniteur(e, 'SOURD')
    e.ok('le noyau rend la main au moniteur (GFX_DISP = 0)', k is not None, 'jamais en 200 images ; UART %r' % e.banc.uart()[-200:])
    if k is None:
        return e
    e.note('retour au moniteur %d images après le clic, %s images après le FERMER vu par SOURD' % (k, kf))
    e.ok('§9 : SOURD a reçu FERMER et l\'a ignoré', any(x[0] == 'SOURD' and x[1] == 'IGNORE' for x in e.msgs(None, m)), str(e.msgs('SOURD', m)[-3:]))
    e.ok('§9 : ECHO a reçu FERMER et a fini (FIN 3)', any(x[0] == 'ECHO' and x[1] == 'FIN' and x[2] == '3' for x in e.msgs(None, m)), str(e.msgs('ECHO', m)[-3:]))
    e.ok('§9 : SOURD n\'a pas fini de lui-même (arrêté de force : pas de FIN)', not any(x[0] == 'SOURD' and x[1] == 'FIN' for x in e.msgs(None, m)), '')
    e.ok('§9 (v0.3) : un programme qui ignore FERMER est arrêté 60 images (± 1) après l\'image du FERMER', kf is not None and 59 <= kf <= 61, 'images entre le FERMER et le retour : %s' % kf)
    st = e.banc.etat_affichage()
    e.ok('retour : GFX_DISP = 0, DISP_W/H = 640 x 360', st['disp'] & 3 == 0 and (e.banc.gfx.disp_w, e.banc.gfx.disp_h) == (640, 360), str(st))
    e.banc.images(30)
    e.ok('le moniteur redonne son invite', e.banc.uart().rstrip().endswith('>'), repr(e.banc.uart()[-60:]))
    return e


def S18_cascade_apres_fermeture(noyau):
    """La cascade compte TOUTES les fenêtres créées depuis le départ : fermer ECHO2 ne ramène pas la suivante en (64, 64)."""
    e = Essai('S18_cascade', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'LANCE.IRX'])
    if not e.demarrer(3):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('ECHO2')
    c = e.ajouter('LANCE', ops=[('effacer', 0xD69A), ('texte', 8, 8, 'Lance ECHO2', 0, P.TRANSP)])
    e.banc.images(5)
    fermer_par_menu(e, b)                          # v0.7 : bouton du menu, puis « Fermer »
    e.banc.images(8)
    fermer_comparer(e, b, 'ECHO2 fermée')
    m = e.marque()
    e.banc.touche(BA.hid_lettre('l'))
    e.banc.images(30)
    n = [x for x in e.msgs('ECHO2', m) if x[1] == 'OUVERT']
    e.ok('LANCE relance ECHO2', len(n) == 1, str(e.msgs(None, m)[:4]))
    if n:
        f = e.bur.creer('ECHO2', int(n[0][2]), 'Deux', 240, 140, P.ops_fixes(1))
        e.ok('§7 : la quatrième fenêtre créée est en (112, 112) (la cascade ne recule pas)', (f.x, f.y) == (112, 112), str((f.x, f.y)))
        e.comparer('la fenêtre relancée est en (112, 112), devant et active')
    return e


def S19_titre_et_bourrage(noyau):
    """Titre trop long coupé ; largeur impaire : la colonne de bourrage se voit ; Tab = 9 est vu en S10."""
    e = Essai('S19_titre_bourrage', noyau, ['IMPAIR.IRX', 'ECHO.IRX'])
    if not e.demarrer(2):
        return e
    a = e.ajouter('IMPAIR')
    b = e.ajouter('ECHO')
    # IMPAIR est inactive (ECHO créée après) : son titre est en simple ; on l'écarte de ECHO pour la voir en entier
    px, py = b.point_barre()
    e.glisser(px, py, 500, 250, pas_max=50)
    e.relacher()
    b.x += 500
    b.y += 250
    e.bur.activer(b)
    e.banc.images(6)
    # titre coupé : on cherche le plus long préfixe du titre dans la barre de IMPAIR
    tit = a.titre
    w, _ = a.cadre
    img = BA.vers565(e.banc.ecran())
    band = img[a.y:a.y + 22, a.x:a.x + w]
    ig = np.zeros(band.shape, dtype=bool)
    ig[:, :23] = True
    trouve = None
    for n in range(len(tit), 0, -1):
        pos = E.trouver_texte(band[2:20, :], tit[:n], hauteur=16, ignore=ig[2:20, :])
        if pos:
            trouve = (n, pos[0][0])
            break
    e.ok('§7 bis : le titre trop long est coupé, un préfixe du titre se lit dans la barre', trouve is not None and 0 < trouve[0] < len(tit), 'trouvé : %s' % (trouve,))
    if trouve:
        n, x0 = trouve
        e.note('titre « %s » (%d car.) dans un cadre de %d px : %d caractères affichés, en x = %d (le contrat dit : entre le bouton du menu et le coin droit)' % (tit, len(tit), w, n, x0))
        e.ok('§7 bis (v0.3) : le titre coupé est écrit à partir de x = 23', x0 == 23, 'x0=%d' % x0)
        e.ok('§7 bis (v0.3) : il garde le dernier caractère entier qui tient avant x = largeur - 13 : n = (largeur - 13 - 23) // 8 = %d' % ((w - 36) // 8), n == (w - 36) // 8, 'n=%d w=%d' % (n, w))
        a.titre = tit[:n]                       # le modèle de la barre de IMPAIR : on teste ensuite le reste de l'écran avec ce titre
        a.titre_pos = x0
    # le reste de la fenêtre IMPAIR (hors barre de titre) : pixel pour pixel, y compris la colonne de bourrage
    mod = e.bur.image(pointeur=False)
    exp = E.pose_pointeur(mod, *e.p)
    img = BA.vers565(e.banc.ecran())
    dif = np.argwhere(img != exp)
    hors_barre = [d for d in dif if not (a.y <= d[0] < a.y + 22 and a.x <= d[1] < a.x + w)]
    e.ok('§7 bis : largeur impaire (131) : colonne de bourrage visible, tout le reste de IMPAIR = modèle (hors barre de titre)', not hors_barre, '%d pixels différents hors barre, p. ex. %s' % (len(hors_barre), [tuple(x) for x in hors_barre[:3]]))
    # la colonne de bourrage elle-même : couleur de effacer() (ops_fixes(2) : 0xFE60) à x = BORD + 131
    col = img[a.y + 22 + 5:a.y + 22 + 60, a.x + 5 + 131]
    e.ok('§7 bis : la colonne de bourrage (x = zone + 131) a la couleur de effacer() et non celle du trait noir', (col == 0xFE60).all(), str(np.unique(col)))
    return e


def S20_papier(noyau):
    """Contrat 05 v0.4 : texte() à papier BLANC (−1) est opaque ; papier TRANSPARENT (0xF81F) laisse voir le fond."""
    e = Essai('S20_papier', noyau, ['PAPIER.IRX'])
    if not e.demarrer(1):
        return e
    e.ajouter('PAPIER')
    e.banc.images(6)
    e.comparer('papier BLANC opaque, TRANSPARENT transparent, noir, gris clair', max_images=14)
    return e


def S21_releve_unique(noyau):
    """Contrat 05 v0.5 §8 : un appui lu dans le même relevé qu'un déplacement est placé à la position d'AVANT le déplacement : un seul rapport de souris
    (appui gauche + grand déplacement) sur la barre de titre glisse la fenêtre ; dans la zone utile, l'APPUI part de la position d'avant ; hors fenêtre, rien."""
    e = Essai('S21_releve_unique', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)

    def recaler():
        """Si un essai a échoué, la fenêtre et le pointeur ne sont plus là où le modèle croit : on les retrouve à l'écran pour que les essais suivants restent justes."""
        mes = mesurer_fenetre(e, a)
        if mes:
            a.x, a.y = mes
        pp = E.chercher_pointeur(BA.vers565(e.banc.ecran()))
        if pp:
            e.p = tuple(pp[0])
        e.bur.activer(a)
    # A. barre de titre : un seul rapport « bouton gauche + déplacement »
    for (dx, dy) in ((100, 60), (127, 0), (-120, 40), (0, 90), (-60, -100)):
        recaler()
        px, py = a.point_barre()
        e.vers(px, py)
        e.banc.images(3)
        m = e.marque()
        e.banc.souris(dx, dy, 1)                       # UN rapport : appui et déplacement ensemble
        e.banc.images(4)
        a.x += dx
        a.y += dy
        e.p = (min(max(e.p[0] + dx, 0), 1279), min(max(e.p[1] + dy, 0), 719))
        e.comparer('un seul rapport (appui gauche + déplacement de %+d, %+d) sur la barre de titre : la fenêtre est glissée de la même quantité' % (dx, dy))
        e.ok('… et le programme ne reçoit pas d\'APPUI dans sa zone utile', not e.evts('ECHO', m, (4,)), str(e.evts('ECHO', m)))
        e.relacher()
        e.comparer('… bouton relâché : la fenêtre reste là')
    # B. zone utile : l'APPUI est placé à la position d'avant
    recaler()
    zx, zy = a.zone0()
    e.vers(zx + 20, zy + 30)
    e.banc.images(4)
    m = e.marque()
    e.banc.souris(12, 7, 1)
    e.banc.images(4)
    e.p = (e.p[0] + 12, e.p[1] + 7)
    ev = e.evts('ECHO', m)
    ap = [t for t in ev if t[0] == 4]
    e.ok('zone utile : un seul rapport (appui + déplacement de +12, +7) : l\'APPUI est à la position d\'AVANT (20, 30), boutons 1', len(ap) == 1 and ap[0][2:5] == (20, 30, 1), str(ev))
    bg = [t for t in ev if t[0] == 3]
    e.ok('… puis un BOUGE à la position d\'après (32, 37), boutons 1 (l\'appui vient avant le déplacement)', bool(bg) and bg[-1][2:5] == (32, 37, 1) and ev.index(ap[0]) < ev.index(bg[-1]) if ap and bg else False, str(ev))
    e.relacher()
    # C. appui avant, sur le fond, déplacement jusque sur la barre de titre : rien n'est saisi (d'abord la fenêtre au milieu, par un glisser ordinaire)
    recaler()
    px, py = a.point_barre()
    e.glisser(px, py, 400 - a.x, 250 - a.y, pas_max=60)
    e.relacher()
    recaler()
    e.vers(max(a.x - 30, 0), a.y + 11)
    e.banc.images(3)
    m = e.marque()
    dx = a.x + 40 - e.p[0]
    e.banc.souris(min(dx, 127), 0, 1)
    e.banc.images(4)
    e.p = (e.p[0] + min(dx, 127), e.p[1])
    e.banc.souris(30, 20, 1)                          # on continue à tirer, bouton tenu : si la fenêtre avait été saisie elle suivrait
    e.banc.images(4)
    e.p = (e.p[0] + 30, e.p[1] + 20)
    e.comparer('appui sur le fond et déplacement jusque sur la barre de titre dans le même rapport, puis on tire encore : la fenêtre ne bouge pas')
    e.ok('… et le programme ne reçoit pas d\'APPUI', not e.evts('ECHO', m, (4,)), str(e.evts('ECHO', m)))
    e.relacher()
    e.comparer('… bouton relâché : toujours rien')
    return e



def S21c_entre_deux_lectures(noyau):
    """§8 (29/12) : un rapport de souris (appui gauche + déplacement) qui arrive ENTRE deux lectures des registres de la souris : l'appui compte quand même
    à la position d'avant, et la fenêtre est glissée de la même quantité, quel que soit l'instant."""
    e = Essai('S21c_entre_deux_lectures', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)
    cpu = e.banc.cpu
    vraie = cpu.io_read
    for k in range(1, 9):                              # après la k-ième lecture : deux tours de relevé au moins
        dx, dy = (90, 50) if k & 1 else (-90, -50)
        px, py = a.point_barre()
        e.vers(px, py)
        e.banc.images(3)
        m = e.marque()
        vues = []

        def lit(r):
            v = vraie(r)
            if 0x03 <= r <= 0x06:                      # SOU_ETAT, SOU_X, SOU_Y, SOU_Z
                vues.append(r)
                if len(vues) == k:
                    cpu.souris(dx, dy, 1)
            return v
        cpu.io_read = lit
        try:
            e.banc.images(4)
        finally:
            cpu.io_read = vraie
        a.x += dx
        a.y += dy
        e.p = (e.p[0] + dx, e.p[1] + dy)
        e.comparer('rapport arrivé juste après la lecture n° %d de la souris (registre 0x%X) : la fenêtre est glissée de (%+d, %+d)' % (k, 0xF000 + (vues[k - 1] if len(vues) >= k else 0), dx, dy))
        e.ok('… sans APPUI dans la zone utile', not e.evts('ECHO', m, (4,)), str(e.evts('ECHO', m)))
        e.relacher()
    return e


def S21b_seuil_glisser(noyau):
    """Contrat 05 v0.9 §8 (choix de Téo du 23/12) : un cadre ne suit le pointeur qu'après 3 px de glissement depuis l'appui (en x ou en y), bouton tenu ;
    un déplacement lu dans le même rapport que le lâcher ne le fait pas partir ; une fois parti, le point saisi reste sous le pointeur."""
    e = Essai('S21b_seuil_glisser', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)

    def recaler():
        """Comme dans S21 : après un essai raté, on retrouve la fenêtre et le pointeur à l'écran."""
        mes = mesurer_fenetre(e, a)
        if mes:
            a.x, a.y = mes
        pp = E.chercher_pointeur(BA.vers565(e.banc.ecran()))
        if pp:
            e.p = tuple(pp[0])
        e.bur.activer(a)

    def pas(dx, dy, b):
        """Un rapport de souris (dx, dy, boutons b), puis 3 images ; le pointeur du test suit."""
        e.banc.souris(dx, dy, b)
        e.banc.images(3)
        e.p = (min(max(e.p[0] + dx, 0), 1279), min(max(e.p[1] + dy, 0), 719))

    # d'abord la fenêtre au milieu de l'écran, par un glisser ordinaire (grands pas)
    px, py = a.point_barre()
    e.glisser(px, py, 400 - a.x, 250 - a.y, pas_max=60)
    e.relacher()
    a.x, a.y = 400, 250
    e.comparer('glisser ordinaire jusqu\'en (400, 250)')
    # A. 2 px en x et 2 px en y, bouton tenu : rien ; 1 px de plus en x (3 depuis l'appui) : la fenêtre part et rattrape le pointeur
    recaler()
    px, py = a.point_barre()
    e.vers(px, py)
    e.banc.images(3)
    m = e.marque()
    pas(0, 0, 1)
    for (dx, dy) in ((1, 0), (1, -1), (0, -1)):
        pas(dx, dy, 1)
    e.comparer('appui sur la barre de titre, puis 2 px à droite et 2 px vers le haut, bouton tenu : la fenêtre ne bouge pas')
    pas(1, 0, 1)
    a.x += 3
    a.y -= 2
    e.comparer('… 1 px de plus à droite (3 px depuis l\'appui) : la fenêtre part et rattrape le pointeur (+3, -2)')
    pas(1, 1, 1)
    a.x += 1
    a.y += 1
    e.comparer('… une fois partie, elle suit le pointeur au pixel près (+1, +1)')
    e.ok('… et le programme ne reçoit pas d\'APPUI', not e.evts('ECHO', m, (4,)), str(e.evts('ECHO', m)))
    e.relacher()
    e.comparer('… bouton relâché : la fenêtre reste là')
    # B. appui, puis UN rapport « lâcher + déplacement » : rien (le cas vu sur la v2lv, rapport 08 §12, phase 3)
    recaler()
    px, py = a.point_barre()
    e.vers(px, py)
    e.banc.images(3)
    pas(0, 0, 1)
    pas(12, 7, 0)
    e.comparer('appui sur la barre de titre, puis UN rapport « lâcher + déplacement de +12, +7 » : la fenêtre ne bouge pas')
    pas(20, 10, 0)
    e.comparer('… puis le pointeur bouge sans bouton : la fenêtre ne bouge toujours pas')
    # C. UN rapport « appui + 2 px », puis on lâche : rien ; D. UN rapport « appui + 3 px » : la fenêtre part (le glisser rapide de S21 reste un glisser)
    recaler()
    px, py = a.point_barre()
    e.vers(px, py)
    e.banc.images(3)
    pas(2, 0, 1)
    e.comparer('UN rapport « appui + 2 px à droite » sur la barre de titre : la fenêtre ne bouge pas')
    e.relacher()
    e.comparer('… bouton relâché : toujours rien')
    recaler()
    px, py = a.point_barre()
    e.vers(px, py)
    e.banc.images(3)
    pas(0, 3, 1)
    a.y += 3
    e.comparer('UN rapport « appui + 3 px vers le bas » sur la barre de titre : la fenêtre part (+0, +3)')
    e.relacher()
    e.comparer('… bouton relâché : la fenêtre reste là')
    return e

# ======================================================================================================
#  Contrat 05 v0.7 : le menu de la fenêtre (§1, §7 bis) et les .IRX de la carte dans le menu du fond
#  Écrits d'après le CONTRAT seul. Les lignes se retrouvent par leur texte (police 8 x 16) ; l'aspect exact du menu n'est pas jugé, sauf sa place et sa taille
#  (152 x 44 en (x du cadre + 8, y du cadre + 18), lignes de 18 px) que le coordinateur a données avec le contrat.
# ======================================================================================================
TXT_ARRIERE = 'Mettre en arri\xe8re'
TXT_FERMER = 'Fermer'
TROIS = ('ECHO', 'ECHO2', 'ECHO3')


def boite_ecart(e):
    """La boîte (x0, y0, x1, y1) de ce qui diffère du modèle SANS menu (pointeur exclu) ; None si l'écran est celui du modèle."""
    img = BA.vers565(e.banc.ecran())
    exp = E.pose_pointeur(e.bur.image(pointeur=False), *e.p)
    d = np.argwhere(img != exp)
    if not len(d):
        return None
    y0, x0 = d.min(0)
    y1, x1 = d.max(0)
    return int(x0), int(y0), int(x1), int(y1)


def lignes_menu_fen(e):
    """Les positions (x, y) des deux lignes du menu de la fenêtre : (« Mettre en arrière », « Fermer »), None si une ligne manque."""
    a = e.chercher_texte(TXT_ARRIERE)
    f = e.chercher_texte(TXT_FERMER)
    return (a[0] if a else None), (f[0] if f else None)


def menu_fenetre_ouvert(e):
    a, f = lignes_menu_fen(e)
    return a is not None and f is not None


def ouvrir_menu_fen(e, fen, b=1, attente=8):
    """Un clic (bouton b) sur le bouton du menu de `fen` ; le modèle la met devant et active. Rend les positions des deux lignes."""
    e.clic(*fen.bouton_menu(), b=b)
    e.banc.images(attente)
    e.bur.activer(fen)
    return lignes_menu_fen(e)


def cliquer_ligne(e, pos, b=1):
    e.clic(pos[0] + 24, pos[1] + 8, b=b)
    e.banc.images(8)


def glisser_ligne(e, fen, ligne, b=1):
    """Appuie sur le bouton du menu de `fen`, tire jusqu'à la ligne `ligne` (0 : Mettre en arrière, 1 : Fermer) bouton tenu, lâche. Rend les positions des lignes vues
    pendant que le bouton est tenu (None, None si le menu ne s'est pas ouvert à l'appui)."""
    e.vers(*fen.bouton_menu())
    e.banc.images(2)
    e.banc.souris(0, 0, b)
    e.banc.images(5)
    e.bur.activer(fen)
    pos = lignes_menu_fen(e)
    if pos[ligne] is not None:
        e.vers(pos[ligne][0] + 24, pos[ligne][1] + 8, b=b)
        e.banc.images(4)
    e.banc.souris(0, 0, 0)
    e.banc.images(8)
    return pos


def fermer_par_menu(e, fen):
    """Ferme `fen` comme le fait un joueur depuis la v0.7 : bouton du menu, puis « Fermer ». Rend True si les deux lignes étaient là."""
    a, f = ouvrir_menu_fen(e, fen)
    if f is None:
        e.ok('le menu de la fenêtre %s s\'ouvre avec une ligne « Fermer »' % fen.prog, False, 'ligne introuvable')
        return False
    cliquer_ligne(e, f)
    return True


def evts_types(e, progs, m, types):
    return {p: e.evts(p, m, types) for p in progs if e.evts(p, m, types)}


def S22a_menu_ouvre(noyau):
    """v0.7 : un appui sur le bouton du menu ouvre le menu de la fenêtre : elle passe devant et devient active, aucun FERMER ; deux lignes, « Mettre en arrière » puis « Fermer »."""
    e = Essai('S22a_menu_ouvre', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a, b, c = e.ajouter('ECHO'), e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(4)
    e.comparer('départ : trois fenêtres, ECHO3 devant et active')
    m = e.marque()
    arr, fer = ouvrir_menu_fen(e, a)
    fe = evts_types(e, TROIS, m, (1,))
    e.ok('§7 bis : l\'appui sur le bouton du menu n\'envoie FERMER à personne : le menu s\'ouvre d\'abord', not fe, str(fe))
    e.ok('§7 bis : la fenêtre du bouton (ECHO, derrière) devient active : elle reçoit ACTIVE (7)', len(e.evts('ECHO', m, (7,))) == 1, str(e.evts('ECHO', m)))
    e.ok('§7 bis : l\'ancienne active (ECHO3) reçoit INACTIVE (8)', len(e.evts('ECHO3', m, (8,))) == 1, str(e.evts('ECHO3', m)))
    e.ok('§7 bis : le menu a la ligne « Mettre en arrière »', arr is not None, 'texte introuvable dans la boîte de l\'écart')
    e.ok('§7 bis : le menu a la ligne « Fermer »', fer is not None, 'texte introuvable dans la boîte de l\'écart')
    bx = boite_ecart(e)
    e.ok('§7 bis : quelque chose s\'est ouvert (l\'écran diffère du modèle sans menu)', bx is not None, '')
    if arr is None or fer is None or bx is None:
        return e
    x0, y0, x1, y1 = bx
    dy = fer[1] - arr[1]
    e.ok('§7 bis : « Mettre en arrière » est AU-DESSUS de « Fermer » (y %d puis %d), dans la même colonne (x %d, %d)' % (arr[1], fer[1], arr[0], fer[0]), dy >= 16 and abs(arr[0] - fer[0]) <= 1, '')
    e.note('menu de la fenêtre : boîte x %d-%d, y %d-%d (%d x %d) ; cadre de ECHO en (%d, %d) ; texte en (%d, %d) et (%d, %d)' % (x0, x1, y0, y1, x1 - x0 + 1, y1 - y0 + 1, a.x, a.y, arr[0], arr[1], fer[0], fer[1]))
    e.ok('§7 bis : deux lignes de 18 px (interligne %d)' % dy, dy == 18, str((arr, fer)))
    e.ok('§7 bis : le menu est en (x du cadre + 8, y du cadre + 18) = (%d, %d) : boîte en (%d, %d) (à 1 px près)' % (a.x + 8, a.y + 18, x0, y0), abs(x0 - (a.x + 8)) <= 1 and abs(y0 - (a.y + 18)) <= 1, str(bx))
    e.ok('§7 bis : il fait 152 x 44 (obtenu %d x %d, à 1 px près)' % (x1 - x0 + 1, y1 - y0 + 1), abs((x1 - x0 + 1) - 152) <= 1 and abs((y1 - y0 + 1) - 44) <= 1, str(bx))
    e.ok('§7 bis : texte à 8 px du bord gauche du menu (x = %d, boîte en %d)' % (arr[0], x0), abs(arr[0] - (x0 + 8)) <= 1, str((arr, bx)))
    # Échap le ferme : l'écran est celui du modèle avec ECHO devant et active
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    e.comparer('§7 bis : Échap ferme le menu ; ECHO est restée devant et active (titre en gras)')
    # n'importe quel bouton : le bouton droit ouvre aussi le menu
    m = e.marque()
    arr2, fer2 = ouvrir_menu_fen(e, a, b=2)
    e.ok('§7 bis : « avec n\'importe quel bouton » : le bouton droit sur le bouton du menu de ECHO ouvre le menu (deux lignes)', arr2 is not None and fer2 is not None, str((arr2, fer2)))
    e.ok('§7 bis : … sans FERMER', not evts_types(e, TROIS, m, (1,)), str(evts_types(e, TROIS, m, (1,))))
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    e.comparer('Échap : le menu se ferme ; ECHO devant et active')
    return e


def S22b_fermer_clic(noyau):
    """v0.7 : bouton du menu puis un clic sur « Fermer » : le programme reçoit FERMER, il quitte, la fenêtre disparaît, la plus en avant devient active."""
    e = Essai('S22b_fermer_clic', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a, b, c = e.ajouter('ECHO'), e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(4)
    m = e.marque()
    arr, fer = ouvrir_menu_fen(e, b)
    e.ok('le menu de ECHO2 (fenêtre du milieu) s\'ouvre', fer is not None, '')
    if fer is None:
        return e
    m2 = e.marque()
    cliquer_ligne(e, fer)
    ev = e.evts('ECHO2', m2, (1,))
    e.ok('§7 bis : clic sur « Fermer » : ECHO2 reçoit FERMER (1) pour sa fenêtre %s' % e.fnum['ECHO2'], len(ev) == 1 and ev[0][1] == e.fnum['ECHO2'], str(e.evts('ECHO2', m)))
    fin = [x for x in e.msgs('ECHO2', m2) if x[1] == 'FIN']
    e.ok('le programme répond FERMER en quittant (return 3 : FIN 3)', bool(fin) and fin[0][2] == '3', str(e.msgs('ECHO2', m2)))
    e.ok('les autres programmes ne reçoivent pas FERMER', not e.evts('ECHO', m, (1,)) and not e.evts('ECHO3', m, (1,)), '')
    e.bur.fermer(b)
    e.comparer('§7 bis : ECHO2 a disparu, le menu aussi ; la fenêtre la plus en avant (ECHO3) est active')
    e.ok('§7 bis : ECHO3 reçoit ACTIVE (elle redevient la plus en avant)', len(e.evts('ECHO3', m2, (7,))) >= 1, str(e.evts('ECHO3', m)))
    return e


def S22c_fermer_glisse(noyau):
    """v0.7 : appuyer sur le bouton du menu, glisser sur « Fermer », lâcher : FERMER, comme le clic."""
    e = Essai('S22c_fermer_glisse', noyau, ['ECHO.IRX', 'ECHO2.IRX'])
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('ECHO2')
    e.banc.images(4)
    m = e.marque()
    pos = glisser_ligne(e, a, 1)
    e.ok('§7 bis : le menu s\'ouvre dès l\'appui sur le bouton (les deux lignes sont là, bouton tenu)', pos[0] is not None and pos[1] is not None, str(pos))
    ev = e.evts('ECHO', m, (1,))
    e.ok('§7 bis : appuyer, glisser sur « Fermer » et lâcher : ECHO reçoit FERMER (1)', len(ev) == 1 and ev[0][1] == e.fnum['ECHO'], str(e.evts('ECHO', m)))
    fin = [x for x in e.msgs('ECHO', m) if x[1] == 'FIN']
    e.ok('ECHO répond en quittant (FIN 3)', bool(fin) and fin[0][2] == '3', str(e.msgs('ECHO', m)))
    e.ok('ECHO2 ne reçoit pas FERMER', not e.evts('ECHO2', m, (1,)), '')
    e.bur.fermer(a)
    e.comparer('§7 bis : ECHO a disparu, le menu aussi ; ECHO2 est active')
    return e


def S22d_arriere_clic(noyau):
    """v0.7 : « Mettre en arrière » (clic) : la fenêtre passe derrière toutes les autres, la plus en avant devient active (ACTIVE / INACTIVE) ; aucun FERMER."""
    e = Essai('S22d_arriere_clic', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a, b, c = e.ajouter('ECHO'), e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(4)
    m = e.marque()
    arr, fer = ouvrir_menu_fen(e, c)
    e.ok('le menu de ECHO3 (la plus en avant) s\'ouvre', arr is not None and fer is not None, str((arr, fer)))
    if arr is None:
        return e
    m2 = e.marque()
    cliquer_ligne(e, arr)
    e.bur.arriere(c)
    e.comparer('§7 bis : ECHO3 est passée derrière les deux autres (ordre du fond à l\'avant : %s) ; ECHO2 est active' % ' < '.join(g.prog for g in e.bur.fen))
    e.ok('§7 bis : la fenêtre devenue la plus en avant (ECHO2) reçoit ACTIVE (7)', len(e.evts('ECHO2', m2, (7,))) == 1, str(e.evts('ECHO2', m)))
    e.ok('§7 bis : ECHO3 (envoyée derrière) reçoit INACTIVE (8)', len(e.evts('ECHO3', m2, (8,))) == 1, str(e.evts('ECHO3', m)))
    e.ok('§7 bis : « Mettre en arrière » n\'envoie FERMER à personne', not evts_types(e, TROIS, m, (1,)), str(evts_types(e, TROIS, m, (1,))))
    e.ok('ECHO3 est toujours en vie (aucun FIN)', not [x for x in e.msgs('ECHO3', m) if x[1] == 'FIN'], '')
    # deuxième fois : ECHO (la plus basse parmi les deux visibles) devient devant par le bouton, puis part derrière
    m3 = e.marque()
    arr, fer = ouvrir_menu_fen(e, a)
    e.ok('le menu de ECHO s\'ouvre (son bouton est visible)', arr is not None, str((arr, fer)))
    if arr is None:
        return e
    cliquer_ligne(e, arr)
    e.bur.arriere(a)
    e.comparer('§7 bis : ECHO (passée devant par l\'appui) est renvoyée derrière : ordre %s ; ECHO2 est active' % ' < '.join(g.prog for g in e.bur.fen))
    ev = [x[0] for x in e.evts('ECHO', m3, (7, 8))]
    e.ok('§7 bis : ECHO reçoit ACTIVE puis INACTIVE (devant par l\'appui, derrière par la ligne) : %s' % ev, ev == [7, 8], str(e.evts('ECHO', m3)))
    ev = [x[0] for x in e.evts('ECHO2', m3, (7, 8))]
    e.ok('§7 bis : ECHO2 reçoit INACTIVE puis ACTIVE : %s' % ev, ev == [8, 7], str(e.evts('ECHO2', m3)))
    return e


def S22e_arriere_glisse(noyau):
    """v0.7 : appuyer sur le bouton du menu, glisser sur « Mettre en arrière », lâcher."""
    e = Essai('S22e_arriere_glisse', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a, b, c = e.ajouter('ECHO'), e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(4)
    m = e.marque()
    pos = glisser_ligne(e, b, 0)
    e.ok('§7 bis : le menu de ECHO2 s\'ouvre dès l\'appui (deux lignes, bouton tenu)', pos[0] is not None and pos[1] is not None, str(pos))
    e.bur.arriere(b)
    e.comparer('§7 bis : appuyer, glisser sur « Mettre en arrière », lâcher : ECHO2 derrière toutes (ordre %s), ECHO3 devant et active' % ' < '.join(g.prog for g in e.bur.fen))
    e.ok('§7 bis : aucun FERMER, personne n\'a quitté', not evts_types(e, TROIS, m, (1,)) and not [x for x in e.msgs(None, m) if x[1] == 'FIN'], str(e.msgs(None, m)[-4:]))
    ev = [x[0] for x in e.evts('ECHO3', m, (7, 8))]
    e.ok('§7 bis : ECHO3 : INACTIVE (ECHO2 passe devant par l\'appui) puis ACTIVE (elle reprend le devant) : %s' % ev, ev == [8, 7], str(e.evts('ECHO3', m)))
    return e


def S22f_arriere_seule(noyau):
    """v0.7 : « Mettre en arrière » avec une seule fenêtre : rien ne change (ni ordre, ni active, ni événement)."""
    e = Essai('S22f_arriere_seule', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)
    arr, fer = ouvrir_menu_fen(e, a)
    e.ok('le menu de ECHO (seule fenêtre) s\'ouvre', arr is not None, '')
    if arr is None:
        return e
    m = e.marque()
    cliquer_ligne(e, arr)
    e.comparer('§7 bis : fenêtre seule, « Mettre en arrière » : l\'écran est inchangé (ECHO active, menu fermé)')
    e.ok('§7 bis : ni ACTIVE ni INACTIVE ni FERMER après la ligne (rien ne change)', not e.evts('ECHO', m, (1, 7, 8)), str(e.evts('ECHO', m)))
    return e


def S22g_sans_rien(noyau):
    """v0.7 : lâcher sans bouger laisse le menu ouvert ; un clic ailleurs (fond, autre fenêtre) et Échap le ferment sans rien faire (aucun événement, aucun FERMER, rien ne passe devant)."""
    e = Essai('S22g_sans_rien', noyau, ['ECHO.IRX', 'ECHO2.IRX'])
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('ECHO2')
    e.banc.images(4)
    # appuyer et lâcher sur place : le menu reste ouvert
    e.vers(*a.bouton_menu())
    e.banc.images(2)
    e.banc.souris(0, 0, 1)
    e.banc.images(4)
    e.banc.souris(0, 0, 0)
    e.banc.images(8)
    e.bur.activer(a)
    e.ok('§7 bis : appuyer puis lâcher sans bouger laisse le menu ouvert (les deux lignes sont là)', menu_fenetre_ouvert(e), '')
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    e.comparer('Échap referme le menu : ECHO devant et active')
    # lâcher à 3 px (« 4 px au plus ») : le menu reste ouvert
    e.vers(*a.bouton_menu())
    e.banc.images(2)
    e.banc.souris(0, 0, 1)
    e.banc.images(4)
    e.banc.souris(3, 0, 1)
    e.banc.images(2)
    e.banc.souris(0, 0, 0)
    e.p = (e.p[0] + 3, e.p[1])
    e.banc.images(8)
    e.ok('§7 bis : appuyer, bouger de 3 px (4 au plus), lâcher : le menu reste ouvert', menu_fenetre_ouvert(e), '')
    # un clic gauche sur le fond, loin : il se ferme sans rien faire
    m = e.marque()
    e.clic(1100, 650)
    e.banc.images(8)
    e.comparer('§7 bis : un clic sur le fond ferme le menu sans rien faire (ECHO toujours là, active)')
    e.ok('§7 bis : le clic hors du menu n\'a produit aucun FERMER ni aucun appui livré aux programmes', not e.evts('ECHO', m, (1, 4, 5)) and not e.evts('ECHO2', m, (1, 4, 5)), str(e.evts('ECHO', m)))
    # Échap
    ouvrir_menu_fen(e, a)
    e.ok('le menu se rouvre', menu_fenetre_ouvert(e), '')
    m = e.marque()
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    e.comparer('§7 bis : Échap ferme le menu sans rien faire')
    e.ok('§7 bis : Échap n\'est livrée à aucune fenêtre (pas de TOUCHE) et ne ferme rien', not e.evts('ECHO', m, (1, 6)) and not e.evts('ECHO2', m, (1, 6)), str(e.evts('ECHO', m)))
    return e


def S22l_clic_autre_fenetre(noyau):
    """v0.7 : un clic sur la zone d'UNE AUTRE fenêtre pendant que le menu est ouvert : le menu se ferme et rien d'autre ne se passe (l'autre ne passe pas devant, ne reçoit rien)."""
    e = Essai('S22l_clic_autre_fenetre', noyau, ['ECHO.IRX', 'ECHO2.IRX'])
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('ECHO2')
    e.banc.images(4)
    ouvrir_menu_fen(e, b)
    e.ok('le menu de ECHO2 (devant) s\'ouvre', menu_fenetre_ouvert(e), '')
    m = e.marque()
    pt = (335, 150)
    e.ok('(préparation) le point (335, 150) est dans la zone de ECHO et visible (hors du cadre de ECHO2)', a.dans_zone(*pt) and e.bur.dessus(*pt) is a, '')
    e.clic(*pt)
    e.banc.images(8)
    e.comparer('§7 bis : un clic sur la zone de ECHO pendant que le menu de ECHO2 est ouvert : le menu se ferme, ECHO NE passe PAS devant (rien d\'autre ne se passe)')
    e.ok('§7 bis : ECHO ne reçoit ni APPUI, ni LACHE, ni ACTIVE ; ECHO2 ne reçoit pas INACTIVE', not e.evts('ECHO', m, (4, 5, 7)) and not e.evts('ECHO2', m, (8,)), str({p: e.evts(p, m) for p in ('ECHO', 'ECHO2')}))
    return e


def S22h_evenements(noyau):
    """v0.7 : pendant que le menu est ouvert, aucun événement de souris ne va aux programmes, et les touches (sauf Échap) vont à la fenêtre active."""
    e = Essai('S22h_evenements', noyau, ['ECHO.IRX', 'ECHO2.IRX', 'ECHO3.IRX'])
    if not e.demarrer(3):
        return e
    a, b, c = e.ajouter('ECHO'), e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(4)
    pts = {'ECHO': (335, 150), 'ECHO2': (305, 100), 'ECHO3': (150, 160)}      # un point de la zone de chacune, visible, hors du menu de ECHO3
    for p, (x, y) in pts.items():
        g = {'ECHO': a, 'ECHO2': b, 'ECHO3': c}[p]
        e.ok('(préparation) le point (%d, %d) est dans la zone utile de %s et visible' % (x, y, p), g.dans_zone(x, y) and e.bur.dessus(x, y) is g, '')
    m = e.marque()
    for p in ('ECHO3', 'ECHO2', 'ECHO'):
        e.vers(*pts[p])
        e.banc.images(3)
        e.vers(pts[p][0] + 5, pts[p][1] + 4)
        e.banc.images(3)
    e.ok('(témoin) sans menu, le pointeur qui bouge sur les zones donne des BOUGE (3) aux programmes', all(e.evts(p, m, (3,)) for p in TROIS), str({p: len(e.evts(p, m, (3,))) for p in TROIS}))
    arr, fer = ouvrir_menu_fen(e, c)
    e.ok('le menu de ECHO3 s\'ouvre', arr is not None and fer is not None, '')
    if arr is None:
        return e
    m = e.marque()
    for p in ('ECHO3', 'ECHO2', 'ECHO', 'ECHO3'):
        e.vers(*pts[p])
        e.banc.images(3)
        e.vers(pts[p][0] + 5, pts[p][1] + 4)
        e.banc.images(3)
    sou = {p: len(e.evts(p, m, (3, 4, 5))) for p in TROIS}
    e.ok('§7 bis : menu ouvert, le pointeur parcourt les zones des trois fenêtres : aucun BOUGE, APPUI ni LACHE n\'est livré (%s)' % sou, not any(sou.values()), str(sou))
    # les touches : à la fenêtre active (ECHO, passée devant par l'appui)
    m = e.marque()
    e.banc.touche(BA.hid_lettre('z'))
    e.banc.images(4)
    tz = {p: [x for x in e.evts(p, m, (6,)) if x[5] == 122] for p in TROIS}
    e.ok('§7 bis : une touche (z) pendant l\'ouverture va à la fenêtre active (ECHO3), une seule fois, et à personne d\'autre : %s' % {p: len(v) for p, v in tz.items()},
         len(tz['ECHO3']) == 1 and not tz['ECHO2'] and not tz['ECHO'], str(tz))
    e.ok('le menu est resté ouvert après la touche', menu_fenetre_ouvert(e), '')
    m = e.marque()
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    e.ok('§7 bis : Échap n\'est livrée à personne', not any(e.evts(p, m, (6,)) for p in TROIS), str({p: e.evts(p, m, (6,)) for p in TROIS}))
    e.comparer('Échap : le menu est fermé, ECHO3 est devant et active')
    m = e.marque()
    e.banc.touche(BA.hid_lettre('z'))
    e.banc.images(4)
    e.ok('(témoin) menu fermé, la touche z va encore à ECHO3', len([x for x in e.evts('ECHO3', m, (6,)) if x[5] == 122]) == 1, str(e.evts('ECHO3', m)))
    m = e.marque()
    for p in ('ECHO3', 'ECHO'):
        e.vers(*pts[p])
        e.banc.images(3)
        e.vers(pts[p][0] + 5, pts[p][1] + 4)
        e.banc.images(3)
    e.ok('(témoin) menu fermé, les BOUGE reviennent aux programmes', e.evts('ECHO', m, (3,)) and e.evts('ECHO3', m, (3,)), str({p: len(e.evts(p, m, (3,))) for p in TROIS}))
    return e


def S22i_exclusifs(noyau):
    """v0.7 : un seul menu à la fois, et tout appui est pris par le menu ouvert : un clic droit sur le fond ferme seulement le menu de la fenêtre, un appui sur un bouton de menu ferme seulement le menu du fond ; il faut un second appui pour ouvrir l'autre."""
    e = Essai('S22i_exclusifs', noyau, ['ECHO.IRX', 'ECHO2.IRX'], programmes=('ECHO', 'ECHO2'))
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('ECHO2')
    e.banc.images(4)

    def deux(e):
        return menu_fenetre_ouvert(e), bool(e.chercher_texte('Quitter Irchystem'))

    arr, fer = ouvrir_menu_fen(e, a)
    e.ok('le menu de la fenêtre ECHO est ouvert', arr is not None and fer is not None, '')
    m = e.marque()
    # 1er clic droit sur le fond : il est pris par le menu de la fenêtre, qui se ferme ; le menu du fond ne s'ouvre pas
    e.vers(900, 450)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    fen_ouv, fond_ouv = deux(e)
    e.ok('§7 bis : le 1er clic droit sur le fond ferme le menu de la fenêtre', not fen_ouv, 'le menu de la fenêtre est resté ouvert')
    e.ok('§7 bis : … et « rien d\'autre ne se passe » : le menu du fond ne s\'ouvre pas à ce premier appui', not fond_ouv, 'le menu du fond s\'est ouvert tout de suite')
    e.comparer('§7 bis : après ce 1er clic droit, plus aucun menu : écran = modèle (ECHO devant, active)')
    e.ok('§7 bis : aucun événement livré aux programmes par ce clic (ni FERMER, ni appui, ni changement d\'active)', not any(e.evts(p, m, (1, 4, 5, 7, 8)) for p in ('ECHO', 'ECHO2')), str({p: e.evts(p, m) for p in ('ECHO', 'ECHO2')}))
    # 2e clic droit : le menu du fond s'ouvre
    e.banc.clic(2)
    e.banc.images(8)
    fen_ouv, fond_ouv = deux(e)
    e.ok('§7 bis : le 2e clic droit ouvre le menu du fond (« Quitter Irchystem »)', fond_ouv and not fen_ouv, str((fen_ouv, fond_ouv)))
    if not fond_ouv:
        return e
    # le menu du fond est ouvert : un appui sur le bouton du menu de ECHO ne fait que fermer le menu du fond
    m = e.marque()
    e.clic(*a.bouton_menu())
    e.banc.images(8)
    fen_ouv, fond_ouv = deux(e)
    e.ok('§7 bis : l\'appui sur le bouton du menu de ECHO ferme le menu du fond', not fond_ouv, 'le menu du fond est resté ouvert')
    e.ok('§7 bis : … et n\'ouvre pas celui de la fenêtre à ce premier appui', not fen_ouv, 'le menu de la fenêtre s\'est ouvert tout de suite')
    e.ok('§7 bis : aucun FERMER n\'est parti (le bouton du menu n\'a pas fermé la fenêtre)', not e.evts('ECHO', m, (1,)) and not e.evts('ECHO2', m, (1,)), str(e.evts('ECHO', m)))
    e.comparer('§7 bis : plus aucun menu, ECHO toujours devant et active')
    # le second appui ouvre celui de la fenêtre
    e.clic(*a.bouton_menu())
    e.banc.images(8)
    fen_ouv, fond_ouv = deux(e)
    e.ok('§7 bis : le second appui sur le bouton du menu ouvre le menu de la fenêtre (les deux lignes), sans celui du fond', fen_ouv and not fond_ouv, str((fen_ouv, fond_ouv)))
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    fen_ouv, fond_ouv = deux(e)
    e.ok('Échap ferme le menu qui reste ouvert : plus aucun menu', not fen_ouv and not fond_ouv, str((fen_ouv, fond_ouv)))
    return e


def S22j_bord(noyau):
    """v0.7 : le menu de la fenêtre, ouvert près du bord droit et du bord bas de l'écran, est décalé et reste entier à l'écran."""
    e = Essai('S22j_bord', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)
    px, py = a.point_barre()
    e.glisser(px, py, 1500, 900, pas_max=60)
    e.relacher()
    mes = mesurer_fenetre(e, a)
    e.ok('(préparation) ECHO est retrouvée près du coin bas droit de l\'écran', mes is not None, '')
    if mes is None:
        return e
    a.x, a.y = mes
    e.note('fenêtre au coin bas droit : cadre en (%d, %d) ; bouton du menu en (%d, %d)' % (a.x, a.y, a.x + 8, a.y + 5))
    e.ok('(préparation) le bouton du menu est visible à l\'écran', a.x + 21 < 1280 and a.y + 17 < 720, '')
    arr, fer = ouvrir_menu_fen(e, a)
    e.ok('§7 bis : près du coin, les deux lignes du menu sont à l\'écran', arr is not None and fer is not None, str((arr, fer)))
    bx = boite_ecart(e)
    if bx is not None and arr is not None:
        x0, y0, x1, y1 = bx
        e.ok('§7 bis : le menu est décalé pour rester à l\'écran (boîte x %d-%d, y %d-%d dans 0-1279 × 0-719)' % (x0, x1, y0, y1), 0 <= x0 and x1 <= 1279 and 0 <= y0 and y1 <= 719 and x1 - x0 >= 100, str(bx))
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    e.comparer('Échap : le menu est fermé, la fenêtre est restée en place')
    # même chose près du bord droit seulement, bouton près du haut
    mes = mesurer_fenetre(e, a)
    if mes is not None:
        a.x, a.y = mes
        e.glisser(a.x + 60, a.y + 11, 0, -400, pas_max=60)
        e.relacher()
        mes = mesurer_fenetre(e, a)
    e.ok('(préparation) ECHO est retrouvée contre le bord droit, plus haut', mes is not None, '')
    if mes is not None:
        a.x, a.y = mes
        arr, fer = ouvrir_menu_fen(e, a)
        bx = boite_ecart(e)
        e.ok('§7 bis : contre le bord droit, les deux lignes sont à l\'écran et la boîte aussi (%s)' % (bx,), arr is not None and fer is not None and bx is not None and bx[2] <= 1279 and bx[3] <= 719, str((arr, fer, bx)))
    return e


def S22k_fermee_par_son_programme(noyau):
    """v0.7 : le menu d'une fenêtre se ferme, sans rien choisir, quand son programme la ferme lui-même (touche c : fermer_fenetre) pendant qu'il est ouvert."""
    e = Essai('S22k_fermee_par_son_programme', noyau, ['ECHO.IRX', 'ECHO2.IRX'])
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('ECHO2')
    e.banc.images(4)
    arr, fer = ouvrir_menu_fen(e, a)
    e.ok('le menu de ECHO est ouvert', arr is not None and fer is not None, '')
    if arr is None:
        return e
    m = e.marque()
    e.banc.touche(BA.hid_lettre('c'))                    # la touche va à la fenêtre active (ECHO) : elle ferme sa fenêtre et sort
    e.banc.images(10)
    e.ok('(préparation) ECHO a reçu la touche c et a fermé sa fenêtre (FERME)', any(x[1] == 'FERME' for x in e.msgs('ECHO', m)), str(e.msgs('ECHO', m)))
    e.bur.fermer(a)
    e.ok('§7 bis : la fenêtre fermée par son programme : son menu se ferme aussi (plus de ligne « Fermer » à l\'écran)', not menu_fenetre_ouvert(e), '')
    e.comparer('§7 bis : écran = modèle sans ECHO et sans menu ; ECHO2 devant et active')
    return e


# ---- le menu du fond avec les autres .IRX de la carte ----
def ordre_repertoire(e):
    """Les noms des fichiers de la carte dans l'ordre du répertoire (lus avec fat_img sur l'image fabriquée par le banc)."""
    fs = BA.fat_img.load(e.banc.img)
    return [n for n, cl, sz, o in fs.root_entries() if not fs.d[o + 11] & 0x10]


def ouvrir_menu_fond(e, x=700, y=60):
    e.vers(x, y)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)


def lignes_fond(e, noms):
    """Les positions (x, y) de chacun des textes de `noms` dans la boîte du menu du fond : {nom : [(x, y), ...]}."""
    return {n: e.chercher_texte(n) for n in noms}


def S23a_fond_irx(noyau):
    """v0.7 : le menu du fond montre les lignes de DEMARRE.TXT, puis les autres .IRX de la carte dans l'ordre de dossier(), sans doublon, sans .IRX ; un clic sur l'une la lance."""
    prog = ('LANCE', 'ECHO2', 'ANIM', 'ECHO3', 'SOURD', 'CARRE', 'HOG', 'INFO')           # l'ordre d'écriture sur la carte : ni l'ordre alphabétique, ni celui de DEMARRE.TXT
    e = Essai('S23a_fond_irx', noyau, ['Echo deux=ECHO2.IRX', 'ECHO3.IRX'], programmes=prog)
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO2'), e.ajouter('ECHO3')
    e.banc.images(4)
    dem = {'ECHO2.IRX', 'ECHO3.IRX'}
    rep = ordre_repertoire(e)
    autres = [n[:-4] for n in rep if n.endswith('.IRX') and n not in dem]
    e.note('répertoire de la carte : %s' % rep)
    e.ok('(préparation) la carte porte %d autres .IRX que ceux de DEMARRE.TXT, dans l\'ordre %s' % (len(autres), autres), len(autres) == 6, str(rep))
    attendu = ['Echo deux', 'ECHO3'] + autres
    ouvrir_menu_fond(e)
    tr = lignes_fond(e, attendu + ['ECHO2', 'Quitter Irchystem', 'Programmes'])
    manque = [n for n in attendu + ['Quitter Irchystem'] if not tr[n]]
    e.ok('§7 bis (v0.7) : le menu montre toutes les lignes attendues : %s' % ', '.join(attendu), not manque, 'manque : %s' % manque)
    e.ok('§7 bis : « ECHO2 » n\'est pas répétée : son fichier est déjà dans DEMARRE.TXT sous le nom « Echo deux »', not tr['ECHO2'], str(tr['ECHO2']))
    for n in ('Echo deux', 'ECHO3'):
        e.ok('§7 bis : la ligne « %s » (DEMARRE.TXT) apparaît une seule fois' % n, len(tr[n]) == 1, str(tr[n]))
    e.ok('§7 bis : pas de titre « Programmes »', not tr['Programmes'], '')
    if not manque:
        ordre = [n for _, n in sorted((tr[n][0][1], n) for n in attendu + ['Quitter Irchystem'])]
        e.ok('§7 bis : les lignes de DEMARRE.TXT d\'abord, puis les autres .IRX dans l\'ordre du répertoire, « Quitter Irchystem » en dernier', ordre == attendu + ['Quitter Irchystem'], 'vu : %s' % ordre)
    e.ok('§7 bis : le nom est celui du fichier SANS « .IRX » (aucune ligne « INFO.IRX »)', not e.chercher_texte('INFO.IRX'), '')
    # les lignes des autres .IRX lancent leur programme
    pos = tr.get('INFO')
    if pos:
        m = e.marque()
        e.clic(pos[0][0] + 20, pos[0][1] + 8)
        e.banc.images(30)
        n = [x for x in e.msgs('INFO', m) if x[1] == 'OUVERT']
        e.ok('§7 bis : un clic sur la ligne « INFO » (un .IRX qui n\'est pas dans DEMARRE.TXT) lance INFO.IRX : une fenêtre s\'ouvre', len(n) == 1, str(e.msgs(None, m)[:5]))
        e.ok('… et le menu s\'est refermé', not e.chercher_texte('Quitter Irchystem'), '')
    return e


def S23b_fond_16(noyau):
    """Rapport 33 : plus de 16 programmes : les 15 premiers, puis « Suite... » en 16e ligne ; la 17e est « Quitter Irchystem ». (v0.7 : 16 programmes.)"""
    ex = {'X%02d.IRX' % k: os.path.join(P.GEN, 'ECHO.IRX') for k in range(1, 21)}
    e = Essai('S23b_fond_16', noyau, ['Echo deux=ECHO2.IRX', 'ECHO3.IRX'], programmes=('ECHO2', 'ECHO3'), extra=ex)
    if not e.demarrer(2):
        return e
    e.ajouter('ECHO2')
    e.ajouter('ECHO3')
    e.banc.images(4)
    rep = ordre_repertoire(e)
    autres = [n[:-4] for n in rep if n.endswith('.IRX') and n not in ('ECHO2.IRX', 'ECHO3.IRX')]
    attendu = (['Echo deux', 'ECHO3'] + autres)[:15] + ['Suite...']
    pas = (['Echo deux', 'ECHO3'] + autres)[15:]
    e.ok('(préparation) 20 autres .IRX sur la carte : %d lignes possibles, 15 sur la première page' % (len(autres) + 2), len(autres) == 20, str(rep))
    ouvrir_menu_fond(e)
    tr = lignes_fond(e, attendu + pas + ['Quitter Irchystem'])
    manque = [n for n in attendu if not tr[n]]
    e.ok('§7 bis (v0.7) : les 15 premiers programmes et la ligne de suite sont là (de « Echo deux » à « %s »)' % attendu[-1], not manque, 'manque : %s' % manque)
    e.ok('§7 bis : les programmes suivants sont sur l\'autre page (%s…%s absents)' % (pas[0], pas[-1]), not any(tr[n] for n in pas), str({n: tr[n] for n in pas if tr[n]}))
    e.ok('§7 bis : puis « Quitter Irchystem » en dernier', bool(tr['Quitter Irchystem']) and not manque and tr['Quitter Irchystem'][0][1] > tr[attendu[-1]][0][1], str(tr['Quitter Irchystem']))
    return e


# ======================================================================================================
#  v0.8 : la carte (carte()) et le texte de la v2 (contrat 05 §10.1, §10.2, §12 point 5)
# ======================================================================================================
CA = BA.CA


def journal_texte(e, depuis=0):
    """Les chaînes de texte écrites dans GFX_CMD depuis le mot `depuis` du journal (CA.runs_texte)."""
    return CA.runs_texte(CA.decoder(list(e.banc.gfx.cmd_log)[depuis:]))


def mots_attendus(e, n):
    """Coût en mots d'une chaîne de n caractères entiers : 5 + n sur la v2, 7 n avec l'ancien chemin (§10.2)."""
    return 5 + n if e.banc.carte.v2 else 7 * n


def verifier_chaines(e, texte, runs, motif, n_att, titre_x=None, y=None):
    """Parmi `runs`, toutes les chaînes qui valent `motif` (à la position y si donnée) : au moins une, toutes écrites comme la carte le veut et au bon prix."""
    r = [x for x in runs if x['texte'] == motif and (y is None or x['y'] == y)]
    v2 = e.banc.carte.v2
    e.ok('%s : « %s » est écrit dans GFX_CMD (%d fois)' % (texte, motif, len(r)), len(r) >= 1, str([(x['x'], x['y'], x['n']) for x in runs][:12]))
    e.ok('%s : chaque écriture de « %s » (%d caractères entiers) coûte %d mots (%s)' % (texte, motif, n_att, mots_attendus(e, n_att), 'SET_TEXT + GLYPH : 5 + n' if v2 else 'un BLIT de 7 mots par caractère'),
         bool(r) and all(x['v2'] == v2 and x['n'] == n_att and x['mots'] == mots_attendus(e, n_att) for x in r), str([(x['v2'], x['n'], x['mots']) for x in r]))
    return r


def S24a_carte_registre(noyau):
    """§10.1 : carte() vaut 0 (étape 9), 1 (étape 10), 2 (v2), 3 (v2 avec LINE_V) selon la carte émulée ; bit 0 = LINE_V, bit 1 = v2."""
    e = Essai('S24a_carte', noyau, ['INFO.IRX'])
    if not e.demarrer(1):
        return e
    e.banc.images(10)
    c = e.banc.carte
    v = {x[1]: int(x[2]) for x in e.msgs('INFO') if len(x) == 3 and x[1] in ('V', 'L', 'H', 'C')}
    e.note('carte émulée : %s' % c)
    e.ok('§10.1 : carte() = %d avec la carte « %s »' % (c.code, c.nom), v.get('C') == c.code, str(v))
    e.ok('§10.1 : bit 0 de carte() (LINE_V) = %d' % c.ligne_v, (v.get('C', -1) & 1) == int(c.ligne_v), str(v))
    e.ok('§10.1 : bit 1 de carte() (v2) = %d' % c.v2, (v.get('C', -1) >> 1 & 1) == int(c.v2), str(v))
    e.ok('l\'écran est de 1280 x 720 sur toutes les cartes', v.get('L') == 1280 and v.get('H') == 720, str(v))
    return e


def S24b_titre_mots(noyau):
    """§10.2 : un titre de n caractères entiers coûte 5 + n mots (SET_TEXT + n GLYPH) sur la v2, 7 n avant (un BLIT par caractère) ; même chose pour le texte des programmes ;
    papier TRANSPARENT = p0 de SET_TEXT à 1."""
    e = Essai('S24b_titre_mots', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)
    W, _ = a.cadre
    v2 = e.banc.carte.v2
    runs = journal_texte(e)
    ty = a.y + 3                                                 # le titre est écrit à 3 pixels sous le haut du cadre
    r = verifier_chaines(e, '§10.2 titre « Echo » (fenêtre active)', runs, 'Echo', 4, y=ty)
    x0 = a.x + (W - 8 * 4) // 2
    e.ok('le titre est centré : première écriture en x = %d (cadre de %d)' % (x0, W), bool(r) and min(x['x'] for x in r) == x0, str([x['x'] for x in r]))
    e.ok('titre en gras (fenêtre active) : deux écritures décalées d\'un pixel (x et x + 1)', {x['x'] for x in r} >= {x0, x0 + 1}, str(sorted({x['x'] for x in r})))
    # le contenu : « Fenetre 0 » papier TRANSPARENT (9 caractères), « AaBb 123 » BLANC sur NOIR0 (8 caractères)
    r1 = verifier_chaines(e, '§10.2 texte() d\'un programme, papier TRANSPARENT', runs, 'Fenetre 0', 9, y=70)
    r2 = verifier_chaines(e, '§10.2 texte() d\'un programme, papier opaque', runs, 'AaBb 123', 8, y=90)
    if v2:
        e.ok('§10.2 SET_TEXT : p0 = 1 quand le papier est TRANSPARENT, encre NOIR0', bool(r1) and all(x['papier_transparent'] and x['encre'] == P.NOIR0 for x in r1), str(r1[:1]))
        e.ok('§10.2 SET_TEXT : p0 = 0, encre BLANC, papier NOIR0 quand le papier est opaque', bool(r2) and all(not x['papier_transparent'] and x['encre'] == P.BLANC and x['papier'] == P.NOIR0 for x in r2), str(r2[:1]))
        e.ok('§10.2 SET_TEXT du titre : encre NOIR, papier transparent', bool(r) and all(x['papier_transparent'] for x in r), str(r[:1]))
    else:
        e.saute('SET_TEXT (p0, encre, papier) : propre à la v2 (carte émulée : %s)' % e.banc.carte)
    # un titre plus long : « Autre titre » (11 caractères)
    m = len(e.banc.gfx.cmd_log)
    e.banc.touche(BA.hid_lettre('t'))
    e.banc.images(6)
    a.titre = 'Autre titre'
    e.comparer('titre(f, "Autre titre")')
    runs = journal_texte(e, m)
    verifier_chaines(e, '§10.2 titre « Autre titre »', runs, 'Autre titre', 11, y=ty)
    return e


def aller_bord_droit(e, a, v, car=1):
    """Tire la fenêtre `a` (seule, ou devant) pour que le bord droit de l'écran (x = 1280) coupe le caractère n° `car` du titre : v pixels de ce caractère restent visibles."""
    W, _ = a.cadre
    s = (W - 8 * len(a.titre)) // 2
    cible = 1280 - v - s - 8 * car
    if a.x + 56 < 20:                                        # le point de saisie habituel serait hors de l'écran : on ramène d'abord la fenêtre vers le milieu
        e.glisser(a.x + W - 58, a.y + 11, 300 - a.x, 0, pas_max=60)
        e.relacher()
        a.x = 300
    px, py = a.point_barre()
    e.glisser(px, py, cible - a.x, 0, pas_max=60)
    e.relacher()
    a.x = cible


def aller_bord_gauche(e, a, v, car=1):
    """Tire `a` pour que le bord gauche (x = 0) coupe le caractère n° `car` du titre : v pixels de ce caractère sont cachés à gauche."""
    W, _ = a.cadre
    s = (W - 8 * len(a.titre)) // 2
    cible = -v - s - 8 * car
    px, py = a.x + W - 58, a.y + 11                          # on saisit la barre loin à droite : le pointeur ne peut pas aller sous 0
    e.glisser(px, py, cible - a.x, 0, pas_max=60)
    e.relacher()
    a.x = cible


def S24c_coupe_bord(noyau):
    """§10.2 : un caractère du titre coupé par un bord de l'écran est coupé au même pixel qu'avant (écran = modèle, pixel pour pixel)."""
    e = Essai('S24c_coupe_bord', noyau, ['ECHO.IRX'])
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(4)
    for v in (1, 4, 7, 3):
        aller_bord_gauche(e, a, v)
        e.comparer('titre « Echo » : le bord gauche de l\'écran cache %d pixel(s) du « c »' % v)
    for v in (1, 4, 7, 5):
        aller_bord_droit(e, a, v)
        e.comparer('titre « Echo » : le bord droit de l\'écran ne laisse voir que %d pixel(s) du « c »' % v)
    m = len(e.banc.gfx.cmd_log)
    aller_bord_droit(e, a, 3)
    e.banc.images(4)
    e.comparer('titre « Echo » : 3 pixels du « c » visibles (journal relevé)')
    runs = journal_texte(e, m)
    if e.banc.carte.v2:
        ty = a.y + 3
        cm = CA.decoder(list(e.banc.gfx.cmd_log)[m:])
        coupes = [c for c in cm if c[1] == 0x05 and len(c[3]) == 6 and c[3][5] == ty and c[3][3] == 16 and 1270 < c[3][4] < 1280]       # BLIT du « c » (largeur réduite par le bord), à x = 1277
        e.ok('§10.2 (v2) : le « E » entier part en SET_TEXT + GLYPH, le « c » coupé par le bord part par l\'ancien chemin (BLIT depuis une police coloriée)',
             any(x['v2'] and x['texte'] == 'E' for x in runs) and bool(coupes), 'runs %s ; BLIT vers x 1271-1279 : %s' % (runs[:4], coupes[:3]))
    else:
        e.saute('« c » coupé par BLIT, « E » par GLYPH : propre à la v2 (carte émulée : %s)' % e.banc.carte)
    aller_bord_droit(e, a, 0, 2)                              # le « h » commence juste au bord : le « c » est entier, rien du « h » ni du « o »
    e.comparer('titre « Echo » : le « c » est entier, le « h » commence au bord droit de l\'écran')
    aller_bord_droit(e, a, 11, 1)                            # le « c » est entier (de 1269 à 1276), 3 pixels du « h » restent visibles
    e.comparer('titre « Echo » : le « c » est entier, 3 pixels du « h » visibles')
    return e


def S24d_coupe_fenetre(noyau):
    """§10.2 : un caractère du titre d'une fenêtre coupé par une fenêtre qui passe devant (rectangle de dessin du noyau) est coupé au même pixel qu'avant."""
    e = Essai('S24d_coupe_fenetre', noyau, ['ECHO.IRX', 'ECHO2.IRX'])
    if not e.demarrer(2):
        return e
    a, b = e.ajouter('ECHO'), e.ajouter('ECHO2')
    e.banc.images(4)
    Wa, _ = a.cadre
    Wb, _ = b.cadre
    cx = a.x + (Wa - 8 * len(a.titre)) // 2 + 8                 # début du « c » du titre de ECHO
    e.comparer('départ : ECHO derrière ECHO2')
    for v in (1, 4, 7, 6):                                       # le bord GAUCHE de ECHO2 coupe le « c » : v pixels du « c » restent visibles à gauche
        cible = cx + v
        px, py = b.x + 120, b.y + 11
        e.glisser(px, py, cible - b.x, 30 - b.y, pas_max=60)
        e.relacher()
        b.x, b.y = cible, 30
        e.comparer('titre de ECHO coupé par le bord gauche de ECHO2 : %d pixel(s) du « c » visibles' % v)
    for v in (1, 4, 7, 2):                                       # le bord DROIT de ECHO2 coupe le « c » : v pixels du « c » cachés à gauche
        cible = cx + v - Wb
        px, py = b.x + 120, b.y + 11
        e.glisser(px, py, cible - b.x, 0, pas_max=60)
        e.relacher()
        b.x = cible
        e.comparer('titre de ECHO coupé par le bord droit de ECHO2 : %d pixel(s) du « c » cachés' % v)
    # le bord HAUT ou BAS d'une fenêtre devant coupe le titre dans sa hauteur : ECHO2 en dessous du haut du titre (y = 43 + 5)
    for yb in (46, 50, 54):
        px, py = b.x + 120, b.y + 11
        e.glisser(px, py, 0, yb - b.y, pas_max=60)
        e.relacher()
        b.y = yb
        e.comparer('titre de ECHO coupé en hauteur par le haut de ECHO2 (y = %d, titre de 43 à 58)' % yb)
    return e


def photo_polices(e):
    """Une photo de la zone des 8 polices coloriées de la SDRAM de la carte (0x1C2000, 8 x 0x8000 mots). La SDRAM d'une carte émulée n'est pas à zéro au départ
    (auto-test de la SDRAM, moniteur) : on compare donc avec une photo prise avant RUN IRCHYS.IMX, pas avec zéro."""
    return np.array(e.banc.gfx.sdram_read(0x1C2000, 8 * 0x8000), dtype=np.uint16)


def zone_polices(e, avant):
    """(mots de la zone des polices coloriées qui ont changé depuis la photo `avant` ; SET_TARGET du journal vers cette zone)."""
    cm = CA.decoder(list(e.banc.gfx.cmd_log))
    st = [c for c in cm if c[1] == 0x01 and len(c[3]) >= 2 and 0x1C2000 <= (c[3][0] << 16 | c[3][1]) < 0x1C2000 + 8 * 0x8000]
    return int(np.count_nonzero(photo_polices(e) != avant)), st


def S24e_polices_depart(noyau):
    """§10.2 : sur la v2 les polices coloriées (0x1C2000...) ne sont pas faites au départ ; chacune l'est au premier caractère coupé qui en a besoin. Sur l'ancienne carte : faites au départ.
    Comparaison avec une photo de la zone prise avant RUN IRCHYS.IMX (la SDRAM émulée n'est pas à zéro après l'auto-test)."""
    e = Essai('S24e_polices', noyau, ['ECHO.IRX'])
    e.banc.souris(0, 0, 0)
    e.banc.images(40)                                          # le moniteur est au repos, l'auto-test de la SDRAM est fini
    avant = photo_polices(e)
    if not e.demarrer(1):
        return e
    a = e.ajouter('ECHO')
    e.banc.images(6)
    nz, st = zone_polices(e, avant)
    v2 = e.banc.carte.v2
    e.note('au départ : %d mots changés dans la zone des polices coloriées (0x1C2000, 8 x 0x8000 mots) depuis la photo d\'avant RUN ; %d SET_TARGET vers cette zone' % (nz, len(st)))
    if v2:
        e.ok('§10.2 (v2) : la SDRAM de la carte n\'est pas modifiée à partir de 0x1C2000 avant le premier caractère coupé (comparée à la photo d\'avant RUN)', nz == 0, '%d mots changés' % nz)
        e.ok('§10.2 (v2) : aucun SET_TARGET vers la zone des polices coloriées avant le premier caractère coupé', not st, str(st[:3]))
        e.comparer('fenêtre ECHO sans police coloriée : le titre et le texte du programme sont entiers et corrects')
        aller_bord_droit(e, a, 3)                                  # un « c » coupé
        e.banc.images(4)
        e.comparer('un caractère du titre coupé par le bord de l\'écran')
        nz2, st2 = zone_polices(e, avant)
        e.ok('§10.2 (v2) : une police coloriée est faite au premier caractère coupé (SDRAM écrite à partir de 0x1C2000)', nz2 > 0, '%d mots changés' % nz2)
        e.ok('§10.2 (v2) : et le journal montre un SET_TARGET vers cette zone', len(st2) > 0, str(st2[:3]))
    else:
        e.ok('§10.2 (ancienne carte) : les polices coloriées sont faites au départ (SDRAM écrite à partir de 0x1C2000)', nz > 0, '%d mots changés' % nz)
        e.ok('§10.2 (ancienne carte) : le journal montre un SET_TARGET vers cette zone (police source des BLIT de texte)', len(st) > 0, '')
        e.saute('« aucune police coloriée au départ » : propre à la v2 (carte émulée : %s)' % e.banc.carte)
    return e


def S24f_encre_transparente(noyau):
    """§10.2 : encre TRANSPARENT = ancien chemin pour toute la chaîne (7 mots par caractère, aucun SET_TEXT d'encre TRANSPARENT) ; l'image est celle de l'ancien chemin, y compris les
    caractères coupés par le bord de la zone utile (à droite, en bas) et les papiers opaque / transparent."""
    e = Essai('S24f_encre', noyau, ['ENCRE.IRX'], programmes=('ENCRE',))
    if not e.demarrer(1):
        return e
    a = e.ajouter('ENCRE')
    e.banc.images(6)
    e.comparer('encre TRANSPARENT (papier blanc, papier transparent), caractères coupés par la zone utile : écran = modèle')
    runs = journal_texte(e)
    r = [x for x in runs if x['texte'] == 'Encre transp']
    e.ok('encre TRANSPARENT : la chaîne « Encre transp » est écrite dans GFX_CMD', len(r) >= 1, str(runs[:6]))
    e.ok('encre TRANSPARENT : ancien chemin pour toute la chaîne, 12 BLIT de 7 mots = 84 mots (pas de SET_TEXT)', bool(r) and all(not x['v2'] and x['mots'] == 84 for x in r), str(r[:2]))
    e.ok('aucun SET_TEXT d\'encre TRANSPARENT (0xF81F) : GLYPH peindrait le magenta', not [x for x in runs if x['v2'] and x['encre'] == P.TRANSP], str([x for x in runs if x['v2'] and x['encre'] == P.TRANSP][:2]))
    r = [x for x in runs if x['texte'] == 'Noir/blanc']
    verifier_chaines(e, 'papier BLANC opaque, encre NOIR0', runs, 'Noir/blanc', 10, y=52)
    verifier_chaines(e, 'papier TRANSPARENT, encre NOIR0', runs, 'Papier transp', 13, y=96)
    verifier_chaines(e, 'encre BLANC, papier NOIR0', runs, 'Blanc/noir', 10, y=74)
    if e.banc.carte.v2:
        # la chaîne « COUPE » dont le dernier caractère entier est le 3e : « COU » (x = 90) est entière, « COUPE » (x = 180) est coupée : mélange GLYPH et ancien chemin
        e.ok('§10.2 : « COU » (entière) passe par SET_TEXT + 3 GLYPH = 8 mots', any(x['v2'] and x['texte'] == 'COU' and x['mots'] == 8 for x in runs), str([x for x in runs if 'COU' in x['texte']][:4]))
    else:
        e.saute('« COU » en SET_TEXT + GLYPH : propre à la v2 (carte émulée : %s)' % e.banc.carte)
    return e


SCENARIOS = [S01_demarrage, S02_pointeur, S03_clic_active, S04_deplacer, S05_empiler, S06_fermer_menu, S07_menu_fond, S07b_menu_25_lignes, S08_deux_animes,
             S09_souris_evenements, S10_clavier, S11_effets_programme, S12_quitter_programme, S13a_file_12, S13b_file_pleine, S13c_bouge_17,
             S13d_bouge_limite, S13e_image_unique, S14_banques, S15_lenteur, S16_places, S17_quitter_irchystem, S17b_quitter_sourd, S18_cascade_apres_fermeture,
             S19_titre_et_bourrage, S20_papier, S21_releve_unique, S21b_seuil_glisser, S21c_entre_deux_lectures,
             S22a_menu_ouvre, S22b_fermer_clic, S22c_fermer_glisse, S22d_arriere_clic, S22e_arriere_glisse, S22f_arriere_seule, S22g_sans_rien, S22l_clic_autre_fenetre, S22h_evenements,
             S22i_exclusifs, S22j_bord, S22k_fermee_par_son_programme, S23a_fond_irx, S23b_fond_16,
             S24a_carte_registre, S24b_titre_mots, S24c_coupe_bord, S24d_coupe_fenetre, S24e_polices_depart, S24f_encre_transparente]
NOMS = ['S01_demarrage', 'S02_pointeur', 'S03_clic_active', 'S04_deplacer', 'S05_empiler', 'S06_fermer_menu', 'S07_menu_fond', 'S07b_menu_25', 'S08_deux_animes',
        'S09_souris_evenements', 'S10_clavier', 'S11_effets_programme', 'S12_quitter_programme', 'S13a_file_12', 'S13b_file_pleine', 'S13c_bouge_17', 'S13d_bouge_limite', 'S13e_image_unique', 'S14_banques',
        'S15_lenteur', 'S16_places', 'S17_quitter_irchystem', 'S17b_quitter_sourd', 'S18_cascade', 'S19_titre_bourrage', 'S20_papier', 'S21_releve_unique', 'S21b_seuil_glisser', 'S21c_entre_deux_lectures',
        'S22a_menu_ouvre', 'S22b_fermer_clic', 'S22c_fermer_glisse', 'S22d_arriere_clic', 'S22e_arriere_glisse', 'S22f_arriere_seule', 'S22g_sans_rien', 'S22l_clic_autre_fenetre', 'S22h_evenements',
        'S22i_exclusifs', 'S22j_bord', 'S22k_fermee_par_son_programme', 'S23a_fond_irx', 'S23b_fond_16',
        'S24a_carte_registre', 'S24b_titre_mots', 'S24c_coupe_bord', 'S24d_coupe_fenetre', 'S24e_polices_depart', 'S24f_encre_transparente']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', required=False, help='IRCHYS.IMX (sortie de os/faire.sh)')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join(NOMS))
        return 0
    if not a.noyau or not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX (os/faire.sh le fabrique)')
        return 2
    if not BA.CA.principal_verifie():                       # IM1_CARTE=v2 / v2lv : outils v2 absents -> on le dit et on s'arrête
        return 2
    os.makedirs(SORTIE, exist_ok=True)
    P.tout_compiler()
    choix = [(n, f) for n, f in zip(NOMS, SCENARIOS) if not a.noms or any(n.startswith(x) for x in a.noms)]
    tot_ok, tot, notes, echecs = 0, 0, [], []
    for n, f in choix:
        print('== %s : %s' % (n, (f.__doc__ or '').strip().split('\n')[0] if hasattr(f, '__doc__') and f.__doc__ else ''))
        try:
            e = f(os.path.abspath(a.noyau))
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            echecs.append((n, 'exception : %s' % ex))
            tot += 1
            continue
        e.fin()
        tot += len(e.res)
        tot_ok += sum(1 for r in e.res if r[0])
        notes += ['[%s] %s' % (n, t) for t in e.notes]
        echecs += [(n, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
    with open(os.path.join(SORTIE, 'notes.txt'), 'w') as fh:
        fh.write('\n'.join(notes) + '\n')
    with open(os.path.join(SORTIE, 'echecs.txt'), 'w') as fh:
        fh.write('\n'.join('[%s] %s' % x for x in echecs) + '\n')
    print('\n== bilan : %d / %d vérifications OK ; %d échecs ; %d notes (sortie/notes.txt)' % (tot_ok, tot, len(echecs), len(notes)))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs else 1


if __name__ == '__main__':
    sys.exit(main())
