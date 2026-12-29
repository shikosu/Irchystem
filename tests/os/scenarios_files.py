#!/usr/bin/env python3
"""scenarios_files.py : les files d'événements du noyau (lot S0, rapport 29 ; règles du rapport 05 §8 et du rapport 13 §2), écrit d'après les CONTRATS seuls.

    python3 scenarios_files.py --noyau /chemin/IRCHYS.IMX [--liste] [--graine N] [F01 F02 ...]

Le banc tient un modèle Python de chaque file et le compare à ce que les programmes reçoivent. Rien du lot ne doit se voir : ce banc passe avant comme après.

Les programmes d'essai (FILE1.IRX...) ouvrent un « guichet » G, animé (IMAGE à chaque image), puis des fenêtres d'essai. Ils n'attendent QUE sur G : les files
des fenêtres d'essai se remplissent donc. Le banc pose un ordre dans une « boîte aux lettres » (le mot 0 de banque(0) du programme, écrit directement dans la
SDRAM émulée) ; le programme le lit à l'IMAGE de G suivante : lire au plus K événements par evenement(-1), fermer ou rouvrir une fenêtre, quitter.
L'IMAGE de G reçue pendant une lecture sert de sentinelle : tout ce qui est arrivé avant elle a été lu.

Ce que le contrat ne fixe pas, le banc l'accepte dans tous les ordres : les événements nés du même relevé (ACTIVE, INACTIVE, APPUI d'un clic qui active ;
les IMAGE de plusieurs fenêtres à la même image). Seuls les champs que le contrat définit pour un type sont comparés."""
import argparse
import os
import random
import subprocess
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import banc as BA       # noqa: E402
import progs as P       # noqa: E402

IRCH = P.IRCH
FERMER, IMAGE, BOUGE, APPUI, LACHE, TOUCHE, ACTIVE, INACTIVE, MOLETTE = range(1, 10)
NOMT = {1: 'FERMER', 2: 'IMAGE', 3: 'BOUGE', 4: 'APPUI', 5: 'LACHE', 6: 'TOUCHE', 7: 'ACTIVE', 8: 'INACTIVE', 9: 'MOLETTE'}
PLACES, SEUIL = 32, 17                 # 32 places ; un BOUGE ou un MOLETTE qui ne remplace rien n'entre que s'il reste SEUIL places
BARRE, BORD = 22, 5
LARGE, HAUT = 150, 80                  # zone utile des fenêtres d'essai
TOUT = 255                             # ordre « lire tout » (jusqu'à la sentinelle)
LETTRES = 'abcdefghijklmnoprstuvwxyz'
GRAINE = None                          # --graine


# ======================================================================================================
#  Le modèle des files, d'après le contrat
# ======================================================================================================
class Fen:
    def __init__(self, prog, i, x, y, anime, l=LARGE, h=HAUT):
        self.prog, self.i, self.x, self.y, self.l, self.h, self.anime = prog, i, x, y, l, h, anime
        self.f = None                  # numéro rendu par fenetre()
        self.file = []
        self.signale = False           # un événement a été perdu depuis que la file a été vide pour la dernière fois

    def zone(self):
        return (self.x + BORD, self.y + BARRE)

    def dans_zone(self, px, py):
        zx, zy = self.zone()
        return zx <= px < zx + self.l and zy <= py < zy + self.h


class Modele:
    def __init__(self):
        self.fen = []                  # du fond vers l'avant
        self.active = None
        self.px, self.py, self.b = 640, 360, 0
        self.capture = None
        self.seq = self.groupe = 0
        self.perdus = {}               # programme -> nombre d'événements perdus, file pleine
        self.episodes = {}             # programme -> nombre de saturations (une file perd, après avoir été vide)

    def nouveau_groupe(self):
        self.groupe += 1
        return self.groupe

    def pousser(self, w, t, x=0, y=0, b=0, k=0, m=0, g=None):
        if w is None:
            return
        self.seq += 1
        ev = dict(t=t, w=w, x=x, y=y, b=b, k=k, m=m, seq=self.seq, g=g if g is not None else self.nouveau_groupe())
        q = w.file
        if t in (BOUGE, MOLETTE):
            if q and q[-1]['t'] == t and q[-1]['b'] == b:
                if t == MOLETTE:
                    ev['k'] += q[-1]['k']
                    if ev['k'] == 0:
                        q.pop()
                        return
                q[-1] = ev
            elif PLACES - len(q) >= SEUIL:
                q.append(ev)
            return
        if t == IMAGE:
            if not any(e['t'] == IMAGE for e in q) and len(q) < PLACES:
                q.append(ev)
            return
        if len(q) < PLACES:
            q.append(ev)
        else:
            self.perdus[w.prog] = self.perdus.get(w.prog, 0) + 1
            if not w.signale:
                w.signale = True
                self.episodes[w.prog] = self.episodes.get(w.prog, 0) + 1

    def image(self):
        """Une image passe : un IMAGE aux fenêtres animées qui n'en ont pas en attente (leur ordre entre elles n'est pas fixé)."""
        g = self.nouveau_groupe()
        for w in self.fen:
            if w.anime:
                self.pousser(w, IMAGE, g=g)

    def sous(self, px, py):
        for w in reversed(self.fen):
            if w.dans_zone(px, py):
                return w
        return None

    def activer(self, w, g):
        if self.active is w:
            return
        if self.active is not None:
            self.pousser(self.active, INACTIVE, g=g)
        self.fen.remove(w)
        self.fen.append(w)
        self.active = w
        self.pousser(w, ACTIVE, g=g)

    def rapport(self, dx, dy, b, dz=0):
        """Un rapport de souris, lu seul par le noyau (jamais un appui avec un déplacement)."""
        bouge = (dx, dy) != (0, 0)
        assert not (bouge and b != self.b), 'le banc ne mélange pas appui et déplacement'
        self.px, self.py = min(max(self.px + dx, 0), 1279), min(max(self.py + dy, 0), 719)

        def local(w):
            return self.px - w.zone()[0], self.py - w.zone()[1]

        if bouge:
            w = self.capture or self.sous(self.px, self.py)
            if w:
                self.pousser(w, BOUGE, *local(w), b=b)
        appui, lache = b & ~self.b, self.b & ~b
        self.b = b
        if appui:
            w = self.sous(self.px, self.py)
            if w:
                g = self.nouveau_groupe()
                self.activer(w, g)
                self.pousser(w, APPUI, *local(w), b=appui, g=g)
                self.capture = w
        if lache and self.capture:
            self.pousser(self.capture, LACHE, *local(self.capture), b=lache)
            self.capture = None
        if dz:
            w = self.sous(self.px, self.py)
            if w:
                self.pousser(w, MOLETTE, *local(w), b=b, k=dz)

    def touche(self, c):
        self.pousser(self.active, TOUCHE, k=ord(c))

    def file_de(self, prog):
        """La file d'un programme vue par evenement(-1) : toutes ses fenêtres, dans l'ordre d'arrivée."""
        return sorted((e for w in self.fen if w.prog == prog for e in w.file), key=lambda e: e['seq'])

    def fermer(self, w):
        self.fen.remove(w)
        w.file = []
        w.anime = False
        if self.capture is w:
            self.capture = None
        if self.active is w:
            self.active = None
            if self.fen:
                devant = self.fen[-1]
                self.active = devant
                self.pousser(devant, ACTIVE)

    def ouvrir(self, w):
        """fenetre() : la nouvelle passe devant et devient active."""
        g = self.nouveau_groupe()
        w.file = []
        if self.active is not None:
            self.pousser(self.active, INACTIVE, g=g)
        self.fen.append(w)
        self.active = w
        self.pousser(w, ACTIVE, g=g)


def cle(t, f, x, y, b, k, m):
    """Les champs que le contrat définit pour ce type."""
    if t in (BOUGE, APPUI, LACHE):
        return (t, f, x, y, b)
    if t == TOUCHE:
        return (t, f, k, m)
    if t == MOLETTE:
        return (t, f, x, y, b, k, m)
    return (t, f)


def cle_modele(e):
    return cle(e['t'], e['w'].f, e['x'], e['y'], e['b'], e['k'], e['m'])


def lisible(c):
    return '%s%s' % (NOMT.get(c[0], c[0]), c[1:])


# ======================================================================================================
#  Le programme d'essai
# ======================================================================================================
def source(tag, fens, guichet):
    s = ['#include "tnoyau.h"', 'int bk_ecrire();', 'int bk_lire();',
         'int j[1400]; int w[8]; int g; int boite;',
         'void dit(char *s, int n) { pc(\'@\'); ps("%s"); pc(\' \'); ps(s); pc(\' \'); pn(n); pc(\'\\n\'); }' % tag]
    for k, fe in enumerate(fens):
        s += ['void ouvrir%d(int anime) { w[%d] = NK->fenetre("%s f%d", %d, %d); NK->placer(w[%d], %d, %d); NK->effacer(w[%d], %d); NK->montrer(w[%d]);'
              ' if (anime) NK->images(w[%d], 1); dit("OUVERT%d", w[%d]); }' % (k, k, tag, k, fe.l, fe.h, k, fe.x, fe.y, k, 0x39E7 + k * 97, k, k, k, k)]
    s += ['int main() {', '    struct evt e; int c, n, i, s; int *p;',
          '    boite = NK->banque(0); bk_ecrire(boite, 0);',
          '    g = NK->fenetre("%s G", 40, 20); NK->placer(g, %d, %d); NK->images(g, 1);' % (tag, guichet[0], guichet[1])]
    s += ['    ouvrir%d(%d);' % (k, 1 if fe.anime else 0) for k, fe in enumerate(fens)]
    s += ['    dit("PRET", boite);',
          '    while (1) {',
          '        NK->evenement(g, &e);',
          '        if (e.type != E_IMAGE) continue;',
          '        c = bk_lire(boite);',
          '        if (c == 0) continue;',
          '        n = 0; s = 0;',
          '        if (c <= %d) {' % TOUT,
          '            while (n < c && n < 200) {',
          '                NK->evenement(-1, &e);',
          '                if (e.f == g) { if (e.type == E_IMAGE) { s = 1; break; } continue; }',
          '                p = j + n * 7; p[0] = e.type; p[1] = e.f; p[2] = e.x; p[3] = e.y; p[4] = e.boutons; p[5] = e.touche; p[6] = e.mods;',
          '                n++;',
          '            }',
          '            for (i = 0; i < n; i++) { p = j + i * 7; pc(\'@\'); ps("%s"); ps(" E");' % tag,
          '                for (c = 0; c < 7; c++) { pc(\' \'); pn(p[c]); } pc(\'\\n\'); }',
          '        }']
    for k in range(len(fens)):
        s += ['        if (c == %d) NK->fermer_fenetre(w[%d]);' % (1000 + k, k),
              '        if (c == %d) ouvrir%d(0);' % (2000 + k, k),
              '        if (c == %d) ouvrir%d(1);' % (2100 + k, k)]
    s += ['        bk_ecrire(boite, 0);',
          '        dit("SENT", s);',
          '        dit("FINI", n);',
          '    }', '}']
    return '\n'.join(s) + '\n'


def compiler(nom, src):
    """gen/NOM.IRX, avec le même départ (irx_depart.s) et la même table (tnoyau.h) que les programmes de progs.py."""
    os.makedirs(P.GEN, exist_ok=True)
    c = os.path.join(P.GEN, nom + '.c')
    with open(c, 'w') as fh:
        fh.write(src)

    def lancer(cmd):
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=IRCH)
        if r.returncode or 'rreur' in r.stdout + r.stderr:
            raise RuntimeError('%s : %s%s' % (nom, r.stdout, r.stderr))

    lancer([P.CC, '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(ICI, 'irx_depart.s'), '-I', ICI, '-I', os.path.join(IRCH, 'lib'), c])
    s = os.path.join(P.GEN, nom + '.s')
    txt = open(s).read()
    i = txt.index('\n', txt.index('.include'))
    open(s, 'w').write(txt[:i + 1] + '.include "%s"\n' % os.path.join(ICI, 'bk.s') + txt[i + 1:])
    imx = os.path.join(P.GEN, nom + '.IRX')
    lancer([P.AS, '-I', ICI, s, imx])
    return imx


# ======================================================================================================
#  Un essai
# ======================================================================================================
class Essai:
    def __init__(self, nom, noyau, progs, avant=(), extra=None):
        """progs : liste de listes de Fen (une liste par programme) ; avant : lignes de DEMARRE.TXT lancées avant eux ; extra : {nom : chemin} en plus."""
        self.nom, self.res, self.t0 = nom, [], time.time()
        self.progs = progs
        self.tags = ['P%d' % (n + 1) for n in range(len(progs))]
        self.irx = ['FILE%d.IRX' % (n + 1) for n in range(len(progs))]
        fich = dict(extra or {})
        for n, fens in enumerate(progs):
            unique = 'FILE_%s_%d' % (nom.split('_')[0], n + 1)
            fich[self.irx[n]] = compiler(unique, source(self.tags[n], fens, (1150, 120 + 100 * n)))
        self.banc = BA.Banc(noyau, fich, list(avant) + self.irx, nom=nom)
        self.m = Modele()
        self.boites = []
        self.lu = 0                    # événements lus et comparés

    def ok(self, texte, cond, detail=''):
        self.res.append((bool(cond), texte, detail))
        print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> ' + str(detail)[:900]))
        return bool(cond)

    def msgs(self, tag, depuis=0):
        return [x for x in self.banc.messages()[depuis:] if x and x[0] == tag]

    def attendre(self, cond, max_images=400, pas=2):
        for _ in range(0, max_images, pas):
            if cond():
                return True
            self.banc.images(pas)
        return bool(cond())

    # ---- démarrage ----
    def demarrer(self):
        b = self.banc
        b.souris(0, 0, 0)
        b.images(1)
        b.demarrer(max_images=900)
        pret = self.attendre(lambda: all([x for x in self.msgs(t) if x[1] == 'PRET'] for t in self.tags), 900)
        if not self.ok('les %d programmes d\'essai ouvrent leurs fenêtres' % len(self.progs), pret, b.uart()[-400:]):
            raise RuntimeError('les programmes d\'essai ne démarrent pas')
        nums = []
        for n, fens in enumerate(self.progs):
            t = self.tags[n]
            self.boites.append(int([x for x in self.msgs(t) if x[1] == 'PRET'][0][2]))
            for k, fe in enumerate(fens):
                fe.f = int([x for x in self.msgs(t) if x[1] == 'OUVERT%d' % k][0][2])
                nums.append(fe.f)
                fe.prog = n
                self.m.fen.append(fe)
        self.m.active = self.m.fen[-1]
        self.ok('numéros de fenêtre tous différents et positifs (%d fenêtres d\'essai)' % len(nums), len(set(nums)) == len(nums) and all(v >= 0 for v in nums), nums)
        b.images(12)

    def vider_depart(self, clic=None):
        """Un clic sur une fenêtre d'essai (la fenêtre active est alors connue), puis chaque programme lit tout ; rien n'est jugé : le modèle repart de vide."""
        self.viser(clic or self.m.fen[-1])
        self.clic()
        for n in range(len(self.progs)):
            self.ordre(n, TOUT)
        for w in self.m.fen:
            w.file = []
        self.m.perdus, self.m.episodes = {}, {}
        self.passer(4)

    # ---- les gestes : matériel et modèle ensemble ----
    def passer(self, n=2):
        self.banc.images(n)
        self.m.image()

    def rapport(self, dx, dy, b=None, dz=0):
        b = self.m.b if b is None else b
        self.banc.cpu.souris(dx, dy, b, dz or None)
        self.m.rapport(dx, dy, b, dz)
        self.passer(2)

    def vers(self, x, y):
        while (x, y) != (self.m.px, self.m.py):
            self.rapport(max(-127, min(127, x - self.m.px)), max(-127, min(127, y - self.m.py)))

    def viser(self, w, x=20, y=20):
        self.vers(w.zone()[0] + x, w.zone()[1] + y)

    def appui(self, b=1):
        self.rapport(0, 0, b)

    def lacher(self):
        self.rapport(0, 0, 0)

    def clic(self, b=1):
        self.appui(b)
        self.lacher()

    def molette(self, k):
        self.rapport(0, 0, dz=k)

    def touches(self, texte):
        for c in texte:
            self.banc.touche(BA.hid_lettre(c), duree=1)
            self.m.touche(c)
            self.m.image()

    def frotter(self, n):
        """n petits rapports de souris sur place (aller et retour d'un pixel)."""
        for i in range(n):
            self.rapport(1 if i % 2 == 0 else -1, 0)

    # ---- les ordres aux programmes ----
    def ordre(self, n, code, max_images=900):
        """Pose l'ordre `code` au programme n, attend FINI ; rend (lignes E, sentinelle, marque)."""
        tag = self.tags[n]
        marque = len(self.banc.messages())
        self.banc.cpu.sdram_set(self.boites[n] << 13, code)
        fini = lambda: [x for x in self.msgs(tag, marque) if x[1] == 'FINI']     # noqa: E731
        if not self.attendre(fini, max_images, pas=1):
            raise RuntimeError('%s ne répond pas à l\'ordre %d ; UART : %r' % (tag, code, self.banc.uart()[-400:]))
        m = self.msgs(tag, marque)
        evs = [tuple(int(v) for v in x[2:9]) for x in m if x[1] == 'E' and len(x) == 9]
        sent = [int(x[2]) for x in m if x[1] == 'SENT']
        self.banc.images(3)
        return evs, bool(sent and sent[0]), marque

    def lire(self, n, k=TOUT, texte='', juger=True):
        """Le programme n lit au plus k événements par evenement(-1) ; comparés au modèle."""
        self.banc.images(2)
        self.m.image()
        file = self.m.file_de(n)
        if k < len(file):                      # ne pas couper un groupe d'ordre libre
            while k < len(file) and file[k]['g'] == file[k - 1]['g']:
                k += 1
        attendu = file[:k]
        evs, sentinelle, _ = self.ordre(n, k)
        obtenu = [cle(*e) for e in evs]
        faux = None
        i = 0
        while i < len(attendu) and faux is None:
            j = i
            while j < len(attendu) and attendu[j]['g'] == attendu[i]['g']:
                j += 1
            a = sorted(cle_modele(e) for e in attendu[i:j])
            if sorted(obtenu[i:j]) != a:
                faux = 'au rang %d : attendu %s, reçu %s' % (i, ' '.join(map(lisible, a)), ' '.join(map(lisible, obtenu[i:j])) or 'rien')
            i = j
        veut_sentinelle = k > len(file)
        if faux is None:
            reste = obtenu[len(attendu):]
            permis = {(IMAGE, w.f) for w in self.m.fen if w.prog == n and w.anime}
            # après tout ce qui attendait, seul un IMAGE refait pendant la lecture peut précéder la sentinelle
            if reste and not (veut_sentinelle and len(set(reste)) == len(reste) and set(reste) <= permis):
                faux = 'en trop après %d événements : %s' % (len(attendu), ' '.join(map(lisible, reste[:8])))
            elif sentinelle != veut_sentinelle:
                faux = 'sentinelle %s, attendue %s (%d reçus, %d en file)' % (sentinelle, veut_sentinelle, len(obtenu), len(file))
        lus = {id(e) for e in attendu}
        for w in self.m.fen:
            w.file = [e for e in w.file if id(e) not in lus]
            if not w.file:
                w.signale = False
        self.lu += len(attendu)
        if juger:
            t = '%s lit %s : %d événement(s) comme le modèle%s' % (self.tags[n], 'tout' if k == TOUT else 'au plus %d' % k, len(attendu), ' (%s)' % texte if texte else '')
            if faux:
                faux += ' ; modèle : %s ; reçu : %s' % ([lisible(cle_modele(e)) for e in attendu], [lisible(c) for c in obtenu])
            self.ok(t, faux is None, faux)
        self.passer(2)
        return attendu, evs

    def messages_pleine(self, texte=''):
        """« écrit une fois » : jamais un message par événement perdu. Le contrat ne dit pas si la file vidée puis de nouveau pleine le réécrit : le nombre est
        jugé entre 1 et le nombre de saturations (une file perd, après avoir été vide), et noté."""
        u = self.banc.uart()
        for n in range(len(self.progs)):
            vus = u.count('Irchystem : file pleine (%s)' % self.irx[n])
            perdus, sat = self.m.perdus.get(n, 0), self.m.episodes.get(n, 0)
            self.ok('§8 : « file pleine (%s) » : %d message(s) pour %d événement(s) perdu(s) en %d saturation(s)%s' % (self.irx[n], vus, perdus, sat, texte),
                    min(1, sat) <= vus <= sat, 'attendu de %d à %d' % (min(1, sat), sat))
            if sat > 1:
                print('   NOTE  le contrat ne dit pas quand « file pleine » se réarme : %d message(s) observé(s) pour %d saturation(s)' % (vus, sat))

    def une_seule_fois(self, texte):
        vus = self.banc.uart().count('Irchystem : file pleine (%s)' % self.irx[0])
        self.ok('§8 : « file pleine » écrit une seule fois %s' % texte, vus == 1, 'écrit %d fois' % vus)

    def fin(self):
        self.ok('le processeur tourne toujours, %d événements comparés' % self.lu, True)
        try:
            os.remove(self.banc.img)
        except OSError:
            pass
        ok = sum(1 for r in self.res if r[0])
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, ok, len(self.res), time.time() - self.t0))


def grille(n, colonne=0, x0=20, y0=10, dx=220, dy=140, colonnes=4, anime=lambda i: False):
    """n fenêtres d'essai sans recouvrement."""
    return [Fen(None, i, x0 + ((colonne + i) % colonnes) * dx, y0 + ((colonne + i) // colonnes) * dy, anime(i)) for i in range(n)]


# ======================================================================================================
#  Les suites au hasard
# ======================================================================================================
def hasard(e, rng, actions, p_lire=0.06):
    """`actions` gestes au hasard ; de temps en temps un programme au hasard lit une partie ou tout (il tarde : les files se remplissent)."""
    m = e.m
    stats = dict(bouge=0, clic=0, glisse=0, touche=0, molette=0, annule=0, fond=0, lire=0)
    for _ in range(actions):
        w = rng.choice(m.fen)
        dedans = m.sous(m.px, m.py)
        r = rng.random()
        if r < p_lire:
            n = rng.randrange(len(e.progs))
            e.lire(n, rng.choice((1, 2, 3, 5, 8, 13, TOUT, TOUT)))
            stats['lire'] += 1
            continue
        r = rng.random()
        if r < 0.14 or dedans is None and r < 0.55:
            e.viser(w, rng.randrange(2, w.l - 2), rng.randrange(2, w.h - 2))
            stats['bouge'] += 1
        elif r < 0.30 and dedans:
            for _ in range(rng.randrange(1, 4)):
                e.viser(dedans, rng.randrange(2, dedans.l - 2), rng.randrange(2, dedans.h - 2))
            stats['bouge'] += 1
        elif r < 0.33:
            e.vers(rng.randrange(150, 1000), 650)                       # le fond
            stats['fond'] += 1
        elif r < 0.47:
            b = rng.choice((1, 1, 2, 4))
            if dedans is None or (dedans is not m.active and (len(dedans.file) > 29 or m.active and len(m.active.file) > 29)):
                continue                                               # file presque pleine : l'ordre ACTIVE/APPUI compterait
            if rng.random() < 0.4:
                e.appui(b)
                for _ in range(rng.randrange(1, 4)):
                    e.viser(dedans, rng.randrange(2, dedans.l - 2), rng.randrange(2, dedans.h - 2))
                if rng.random() < 0.3:
                    e.molette(rng.choice((-2, -1, 1, 2)))
                e.lacher()
                stats['glisse'] += 1
            else:
                e.clic(b)
                stats['clic'] += 1
        elif r < 0.68:
            e.touches(''.join(rng.choice(LETTRES) for _ in range(rng.randrange(1, 5))))
            stats['touche'] += 1
        else:
            k = rng.choice((-3, -2, -1, 1, 2, 3, 127, -128))
            e.molette(k)
            stats['molette'] += 1
            if rng.random() < 0.3 and abs(k) < 100:
                if rng.random() < 0.5:
                    e.molette(rng.choice((-1, 1)))
                    k2 = sum(ev['k'] for ev in (dedans.file[-1:] if dedans else []) if ev['t'] == MOLETTE)
                    k = k2 or k
                if -128 <= -k <= 127:
                    e.molette(-k)                                       # somme nulle : l'événement est retiré
                    stats['annule'] += 1
    for n in range(len(e.progs)):
        e.lire(n, TOUT, 'fin de la suite')
    print('   gestes : %s' % ', '.join('%s %d' % x for x in stats.items()))
    e.messages_pleine()


def _hasard(noyau, nom, graine, progs, actions, p_lire):
    g = GRAINE if GRAINE is not None else graine
    print('   graine %d' % g)
    e = Essai(nom, noyau, progs)
    e.demarrer()
    e.vider_depart()
    hasard(e, random.Random(g), actions, p_lire)
    return e


def F01_hasard_une(noyau):
    """Une fenêtre animée, programme qui tarde : BOUGE, APPUI, LACHE, TOUCHE, MOLETTE, IMAGE au hasard."""
    return _hasard(noyau, 'F01_hasard_une', 2901, [grille(1, colonne=1, anime=lambda i: True)], 130, 0.08)


def F02_hasard_deux(noyau):
    """Deux fenêtres d'un programme (une animée), lues par evenement(-1), suite au hasard."""
    return _hasard(noyau, 'F02_hasard_deux', 2902, [grille(2, colonne=1, anime=lambda i: i == 0)], 150, 0.06)


def F03_ordre_fenetres(noyau):
    """Deux fenêtres, evenement(-1) : ordre d'arrivée entre fenêtres ; un BOUGE remplacé, un MOLETTE cumulé prennent un nouveau numéro d'ordre."""
    e = Essai('F03_ordre', noyau, [grille(2, colonne=1)])
    e.demarrer()
    a, b = e.progs[0]
    e.vider_depart(a)
    e.clic()                                        # a est active : APPUI, LACHE
    e.touches('abc')
    e.viser(b, 30, 30)                              # BOUGE dans b (et dans a au passage)
    e.clic()                                        # INACTIVE a, ACTIVE b, APPUI, LACHE
    e.touches('de')
    e.viser(a, 40, 40)
    e.clic()
    e.touches('f')
    e.viser(b, 50, 20)
    e.clic()
    e.lire(0, TOUT, 'alternance de clics et de touches')
    # BOUGE de a remplacé après une touche de b : il passe après elle
    e.viser(a, 10, 10)
    e.lire(0, TOUT, 'préparation')
    e.frotter(1)                                    # BOUGE a
    e.touches('g')                                  # b (active)
    e.frotter(1)                                    # BOUGE a remplacé : nouveau numéro, après « g »
    e.lire(0, TOUT, 'BOUGE remplacé après la touche de l\'autre fenêtre')
    e.molette(2)                                    # MOLETTE a
    e.touches('h')
    e.molette(3)                                    # cumul : 5, après « h »
    e.lire(0, TOUT, 'MOLETTE cumulé après la touche de l\'autre fenêtre')
    e.molette(2)
    e.touches('i')
    e.molette(-2)                                   # somme nulle : retiré
    e.lire(0, TOUT, 'MOLETTE de somme nulle retiré')
    e.molette(1)
    e.molette(-4)
    e.molette(127)
    e.frotter(1)
    e.molette(-128)                                 # pas cumulé : le dernier de la file est un BOUGE
    e.lire(0, TOUT, 'BOUGE entre deux MOLETTE')
    e.appui(1)
    e.frotter(1)                                    # BOUGE bouton 1
    e.molette(1)                                    # MOLETTE bouton 1
    e.lacher()
    e.molette(1)                                    # autres boutons : un second MOLETTE
    e.frotter(1)
    e.appui(2)
    e.frotter(1)                                    # BOUGE bouton 2
    e.lacher()
    e.lire(0, TOUT, 'BOUGE et MOLETTE de boutons différents ne se remplacent pas')
    # lecture morceau par morceau, en alternance
    for i in range(6):
        e.viser(a if i % 2 else b, 20 + 9 * i, 20)
        e.clic()
        e.touches('jk')
    for k in (1, 4, 7, 2, TOUT):
        e.lire(0, k, 'morceau par morceau')
    e.messages_pleine()
    return e


def F04_pleine_tours(noyau):
    """File de 32 pleine, message une seule fois, vidée et remplie plusieurs fois (tour de la file) ; seuil de 17 places pour BOUGE et MOLETTE."""
    e = Essai('F04_pleine', noyau, [grille(1, colonne=1)])
    e.demarrer()
    a = e.progs[0][0]
    e.vider_depart()
    suite = iter(LETTRES * 40)

    def remplir(n):
        e.touches(''.join(next(suite) for _ in range(n)))

    remplir(36)
    e.ok('(préparation) la file du modèle est pleine : 32, et 4 perdus', len(a.file) == 32 and e.m.perdus.get(0) == 4, (len(a.file), e.m.perdus))
    e.frotter(2)
    e.molette(1)
    e.une_seule_fois('(plusieurs événements perdus d\'affilée)')
    e.lire(0, 1, 'un seul événement retiré d\'une file pleine')
    remplir(3)
    e.une_seule_fois('(de nouveau pleine sans avoir été vidée)')
    e.lire(0, TOUT, 'file pleine : les 32 PREMIERS, ni BOUGE ni MOLETTE')
    e.messages_pleine()
    for tour, (n, k) in enumerate(((20, 13), (25, 7), (10, 30), (31, 5), (6, TOUT), (32, 16), (16, 16), (16, 31), (1, TOUT))):
        remplir(n)
        e.lire(0, k, 'tour %d' % (tour + 1))
    e.lire(0, TOUT, 'file vide')
    # le seuil : 15 en file (17 libres) -> ajouté ; 16 en file (16 libres) -> jeté ; à des places différentes de la file
    for decalage in (0, 11, 29):
        if decalage:
            remplir(decalage)
            e.lire(0, TOUT, 'décalage')
        for n, geste, nom in ((15, 'frotter', 'BOUGE'), (16, 'frotter', 'BOUGE'), (15, 'molette', 'MOLETTE'), (16, 'molette', 'MOLETTE')):
            remplir(n)
            e.frotter(1) if geste == 'frotter' else e.molette(1)
            remplir(1)
            e.lire(0, TOUT, '%s avec %d places libres : %s' % (nom, 32 - n, 'ajouté' if n <= 15 else 'jeté'))
    # un BOUGE ou un MOLETTE en dernier est encore remplacé quand la file est au-delà du seuil
    remplir(15)
    e.frotter(1)
    e.frotter(3)
    e.lire(0, TOUT, 'BOUGE remplacé à 16 en file')
    remplir(15)
    e.molette(3)
    e.molette(4)
    e.lire(0, TOUT, 'MOLETTE cumulé à 16 en file')
    remplir(15)
    e.molette(3)
    e.molette(-3)                                   # retiré : la file redescend à 15
    e.frotter(1)                                    # … et un BOUGE rentre
    remplir(16)
    e.lire(0, TOUT, 'MOLETTE retiré puis file remplie jusqu\'à 32')
    remplir(31)
    e.clic()                                        # APPUI prend la dernière place, LACHE est perdu
    e.lire(0, TOUT, 'APPUI à la 32e place, LACHE perdu')
    e.messages_pleine(' après plusieurs remplissages')
    return e


def F05_fermee_reprise(noyau):
    """Fenêtre fermée avec des événements en attente, puis son numéro repris : aucun ancien événement ne ressort."""
    e = Essai('F05_reprise', noyau, [grille(2, colonne=1, anime=lambda i: i == 1)])
    e.demarrer()
    a, b = e.progs[0]
    e.vider_depart(b)
    nums = []
    for tour, (n, anime) in enumerate(((6, False), (36, True), (36, False), (3, True), (20, False))):
        e.viser(b, 20 + tour * 7, 30)
        e.clic()                                    # b active
        e.touches((LETTRES * 2)[:n])
        e.frotter(1)
        e.molette(2)
        e.viser(a, 20 + tour, 20)
        e.clic()
        e.touches('xy')
        if tour % 2:
            e.viser(b, 30, 30)
            e.clic()                                # la fenêtre fermée est l'active
        e.banc.images(2)
        e.m.image()
        restait = len(b.file)
        # fermeture, b garde ses événements non lus
        evs, _, _ = e.ordre(0, 1001)
        ancien = b.f
        e.m.fermer(b)
        e.passer(4)
        e.lire(0, TOUT, 'tour %d : fenêtre fermée avec %d événements : rien d\'elle' % (tour + 1, restait))
        if tour == 2:                               # un numéro repris sans rien demander : ni IMAGE ni ancien événement
            e.touches('qz'.replace('q', 'w'))
        _, _, marque = e.ordre(0, 2101 if anime else 2001)
        o = [x for x in e.msgs('P1', marque) if x[1] == 'OUVERT1']
        b = Fen(0, 1, b.x, b.y, anime)
        b.f = int(o[0][2])
        e.progs[0][1] = b
        nums.append((ancien, b.f))
        e.m.ouvrir(b)
        e.passer(4)
        e.lire(0, TOUT, 'tour %d : numéro %d repris (%s) : seulement du neuf' % (tour + 1, b.f, 'animée' if anime else 'non animée'))
        e.viser(b, 40, 40)
        e.clic()
        e.touches(''.join(LETTRES[-1 - i] for i in range(4)))
        e.lire(0, TOUT, 'tour %d : la fenêtre neuve reçoit ses événements' % (tour + 1))
        e.viser(b, 25, 25)
        e.clic()
        e.touches((LETTRES * 2)[:31])
        e.lire(0, TOUT, 'tour %d : la fenêtre neuve a bien ses 32 places' % (tour + 1))
    e.ok('(préparation) le numéro de la fenêtre fermée est bien repris à chaque fois', all(x == y for x, y in nums), nums)
    e.messages_pleine(' (fenêtres fermées et rouvertes entre les remplissages)')
    return e


def F06_beaucoup(noyau):
    """4 programmes, 20 fenêtres (4 guichets et 16 d'essai) : aucun mélange entre les files."""
    progs = [grille(4, colonne=4 * n, anime=lambda i, n=n: i == n) for n in range(4)]
    g = GRAINE if GRAINE is not None else 2906
    print('   graine %d' % g)
    e = Essai('F06_beaucoup', noyau, progs)
    e.demarrer()
    e.vider_depart()
    rng = random.Random(g)
    # une touche et un BOUGE différents dans chacune des 16 fenêtres avant toute lecture
    for i, w in enumerate([w for p in e.progs for w in p]):
        e.viser(w, 10 + 7 * i, 20 + i)
        e.clic()
        e.touches(LETTRES[i] * (1 + i % 3))
        e.molette(1 + i)
    for n in (2, 0, 3, 1):
        e.lire(n, TOUT, '16 fenêtres servies avant toute lecture')
    hasard(e, rng, 110, 0.08)
    return e


M_C = """int uc(int c) { while (!(*(unsigned *)0xF040 & 2)) ; *(unsigned *)0xF041 = c; return 0; }
int main() { uc(10); uc('@'); uc('M'); uc(' '); uc('O'); uc('K'); uc(10); return 0; }
"""


def F07_pendant_cc(noyau):
    """Événements en attente avant un « cc » lancé du Terminal, retrouvés après."""
    d = os.path.dirname(noyau)
    os.makedirs(P.GEN, exist_ok=True)
    mc = os.path.join(P.GEN, 'M.C')
    with open(mc, 'w') as fh:
        fh.write(M_C)
    extra = {'TERMINAL.IRX': os.path.join(d, 'TERMINAL.IRX'), 'TERMINAL.BK2': os.path.join(d, 'TERMINAL.BK2'),
             'CC.IMX': os.path.join(IRCH, 'build', 'cc_im1.imx'), 'AS.IMX': os.path.join(IRCH, 'build', 'as_im1.imx'), 'M.C': mc}
    for n in os.listdir(os.path.join(IRCH, 'lib')):
        extra[n.upper()] = os.path.join(IRCH, 'lib', n)
    # deux fenêtres à droite du Terminal ; le Terminal, lancé le premier, est en (40, 40)
    fens = [Fen(None, 0, 800, 120, False), Fen(None, 1, 990, 120, True)]
    e = Essai('F07_cc', noyau, [fens], avant=['TERMINAL.IRX'], extra=extra)
    e.demarrer()
    e.banc.images(30)
    a, b = e.progs[0]
    e.vider_depart(a)
    e.touches('abcdefghij')
    e.viser(b, 30, 30)
    e.clic()
    e.touches('klmnop')
    e.viser(a, 50, 20)
    e.molette(3)
    e.viser(b, 60, 40)
    e.molette(-2)
    e.frotter(2)
    # clic sur la barre du Terminal : il devient actif ; b reçoit INACTIVE, et les BOUGE du trajet
    e.vers(700, 250)
    e.vers(120, 51)
    e.appui(1)
    if e.m.active is not None:
        e.m.pousser(e.m.active, INACTIVE)
        e.m.active = None
    e.lacher()
    e.banc.images(4)
    e.ok('(préparation) des événements attendent avant le cc', len(a.file) >= 10 and len(b.file) >= 8, (len(a.file), len(b.file)))
    marque = len(e.banc.messages())
    e.banc.taper('cc m.c\n')
    # cc puis as mettent le noyau de côté : M.IRX doit être là et se lancer ; on retape la commande tant qu'il n'a pas répondu
    fini = False
    e.banc.images(600)
    for _ in range(8):
        e.banc.taper('m\n')
        if e.attendre(lambda: [x for x in e.banc.messages()[marque:] if x == ['M', 'OK']], 200, 5):
            fini = True
            break
    e.ok('cc m.c a compilé M.IRX depuis le Terminal, et « m » le lance', fini, e.banc.uart()[-400:])
    e.banc.images(30)
    e.m.image()
    e.lire(0, 5, 'après le cc, début')
    e.lire(0, TOUT, 'après le cc, le reste')
    e.viser(a, 20, 20)
    e.clic()
    e.touches('rst')
    e.lire(0, TOUT, 'après le cc, du neuf')
    e.messages_pleine()
    return e


SCENARIOS = [F01_hasard_une, F02_hasard_deux, F03_ordre_fenetres, F04_pleine_tours, F05_fermee_reprise, F06_beaucoup, F07_pendant_cc]
NOMS = ['F01_hasard_une', 'F02_hasard_deux', 'F03_ordre_fenetres', 'F04_pleine_tours', 'F05_fermee_reprise', 'F06_beaucoup', 'F07_pendant_cc']


def main():
    global GRAINE
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', required=False, help='IRCHYS.IMX (sortie de os/faire.sh)')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--graine', type=int, default=None, help='autre graine pour les suites au hasard (F01, F02, F06)')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join(NOMS))
        return 0
    if not a.noyau or not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX (os/faire.sh le fabrique)')
        return 2
    if not BA.CA.principal_verifie():
        return 2
    GRAINE = a.graine
    choix = [(n, f) for n, f in zip(NOMS, SCENARIOS) if not a.noms or any(n.startswith(x) for x in a.noms)]
    tot_ok, tot, echecs = 0, 0, []
    for n, f in choix:
        print('== %s : %s' % (n, (f.__doc__ or '').strip().split('\n')[0]), flush=True)
        try:
            e = f(os.path.abspath(a.noyau))
            e.fin()
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            print('   ECHEC exception : %s' % ex)
            echecs.append((n, 'exception : %s' % ex))
            tot += 1
            continue
        tot += len(e.res)
        tot_ok += sum(1 for r in e.res if r[0])
        echecs += [(n, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
        sys.stdout.flush()
    print('\n== bilan : %d / %d vérifications OK ; %d échecs' % (tot_ok, tot, len(echecs)))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs else 1


if __name__ == '__main__':
    sys.exit(main())
