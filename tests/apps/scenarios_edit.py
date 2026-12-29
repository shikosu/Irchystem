#!/usr/bin/env python3
"""scenarios_edit.py : le nouvel éditeur de texte EDIT.IRX (rapport 35, et rapport 08 §5 pour ce qui ne change pas), écrit d'après les CONTRATS et la
disposition donnée par l'auteur, sans lire le programme.

    python3 scenarios_edit.py --noyau /chemin/IRCHYS.IMX --apps /chemin/build/os [--liste] [--graine N] [--faute NOM] [K01 K02 ...]

Le banc ne lit que l'ÉCRAN (comparé au pixel près au modèle de modele_edit.py) et la CARTE (mtools, fsck.fat -n). Un petit programme d'essai, PILOTE.IRX,
est lancé par DEMARRE.TXT : sur ordre du banc (écrit dans sa banque) il lance l'éditeur, lit ou remplit le presse-papiers (fonction 62) et demande l'arrêt.

La table des couleurs et des messages à compléter est en tête de modele_edit.py (COULEURS, MESSAGES, CHOISIS).

--faute NOM fausse exprès le MODÈLE, pour prouver que le banc voit les écarts : « retrait » (pas de retrait après {), « annuler » (frontière dure après
Entrée et groupes de 39), « colle » (colle une ligne de trop), « etoile » (l'étoile reste après retour à l'état enregistré), « couleur » (un mot de moins),
« commentaire » (un commentaire ne passe pas la ligne), « remplacer » (« n » remplace), « presse » (8 193 acceptés), « octet » (le fichier attendu a un
octet de plus)."""
import argparse
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, os.path.join(ICI, '..', 'terminal'))
import numpy as np           # noqa: E402
import banc as BA            # noqa: E402
import ecran as E            # noqa: E402
import sdcard8 as SD         # noqa: E402
import modeles8e as M8       # noqa: E402
import modele_edit as ME     # noqa: E402

IRCH = E.IRCH
SORTIE = os.path.join(ICI, 'sortie')
GEN = os.path.join(ICI, 'gen')
NOYAU = APPS = None
GRAINE = FAUTE = None
CREES = []
GESTES = 250                 # gestes par scénario au hasard (K05a à K05h : 2 000)

HID = dict(entree=0x28, echap=0x29, retour=0x2A, tab=0x2B, espace=0x2C, f1=0x3A, f2=0x3B, f3=0x3C, f4=0x3D, f5=0x3E, f8=0x41, f10=0x43,
           debut=0x4A, pghaut=0x4B, suppr=0x4C, fin=0x4D, pgbas=0x4E, droite=0x4F, gauche=0x50, bas=0x51, haut=0x52)
CTRL, MAJ, ALTGR = 0xE0, 0xE1, 0xE6
NOIR = 0

# ======================================================================================================
#  Le programme d'essai
# ======================================================================================================
PILOTE = r'''
#include "irx.h"
#include "plus.h"
#include "arret.h"
#include "banques.h"
int t[256];
int nom[64];
char cn[64], cl[64];
void pc(int c) { while (!(*(unsigned *)0xF040 & 2)) ; *(unsigned *)0xF041 = c; }
void pn(int n) { if (n >= 10) pn(n / 10); pc('0' + n % 10); }
void chaine(int b, int adr, char *s) {
    int i;
    lire_banque(b, adr, nom, 64);
    for (i = 0; i < 63 && nom[i]; i++) s[i] = nom[i];
    s[i] = 0;
}
int main() {
    struct evt e; int f, b0, b1, o, n, i, k, r;
    b0 = banque(0); b1 = banque(1);
    t[0] = 0; ecrire_banque(b0, 0, t, 1);
    f = fenetre("P", 60, 16); placer(f, 1180, 670); images(f, 1);
    pc('@'); pn(b0); pc(' '); pn(b1); pc(10);
    while (1) {
        evenement(f, &e);
        if (e.type == FERMER) return 0;
        if (e.type != IMAGE) continue;
        lire_banque(b0, 0, t, 2);
        o = t[0]; n = t[1];
        if (o == 0) continue;
        r = 0;
        if (o == 1) { chaine(b0, 16, cn); chaine(b0, 80, cl); r = lancer_avec(cn, cl, 0); }
        if (o == 2) {
            r = presse(PRESSE_NB, 0, t, 0);
            for (i = 0; i < r; i = i + 256) { k = presse(PRESSE_LIT, i, t, 256); ecrire_banque(b1, i, t, k); }
        }
        if (o == 3) {
            presse(PRESSE_VIDE, 0, t, 0);
            for (i = 0; i < n; i = i + 256) {
                k = n - i; if (k > 256) k = 256;
                lire_banque(b1, i, t, k); r = r + presse(PRESSE_AJOUTE, 0, t, k);
            }
        }
        if (o == 4) r = arret(ARRET_ETEINT);
        t[0] = 0; t[1] = n; t[2] = r;
        ecrire_banque(b0, 0, t, 3);
    }
}
'''


def compiler_pilote():
    os.makedirs(GEN, exist_ok=True)
    pre = os.path.join(GEN, 'PILOTE_%d' % os.getpid())
    with open(pre + '.c', 'w') as fh:
        fh.write(PILOTE)
    lib = os.path.join(IRCH, 'lib')
    for cmd in ([os.path.join(IRCH, 'build', 'cc.mac'), '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(lib, 'irx0.s'), '-I', lib, pre + '.c'],
                [os.path.join(IRCH, 'build', 'as.mac'), '-I', lib, pre + '.s', pre + '.IRX']):
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=IRCH)
        if r.returncode:
            raise RuntimeError('le programme d\'essai ne se compile pas : %s%s' % (r.stdout, r.stderr))
    with open(pre + '.IRX', 'rb') as fh:
        data = fh.read()
    for ext in ('.c', '.s', '.IRX', '.sym'):
        if os.path.exists(pre + ext):
            os.remove(pre + ext)
    return data


class Abandon(Exception):
    """La suite du scénario n'a plus de sens."""


class Fen:
    def __init__(self, x, y, ed, w=648, h=500):
        self.x, self.y, self.w, self.h, self.ed = x, y, w, h, ed      # (x, y) : la zone utile
        self.top, self.hs = 0, 0
        self.couleurs = True
        self.vu = None                                                  # la dernière lecture qui collait
        self.noms = (ed.nom,)


def anneau(img, x, y, w, h):
    if x < 1 or y < 1 or y + h >= img.shape[0] or x + w >= img.shape[1]:
        return False
    return bool((img[y - 1, x - 1:x + w + 1] == NOIR).all() and (img[y + h, x - 1:x + w + 1] == NOIR).all()
                and (img[y - 1:y + h + 1, x - 1] == NOIR).all() and (img[y - 1:y + h + 1, x + w] == NOIR).all())


def anneaux(img, w=648, h=500):
    noir = img == NOIR
    cs = np.zeros((noir.shape[0], noir.shape[1] + 1), np.int32)
    cs[:, 1:] = noir.cumsum(1)
    run = cs[:, w + 2:] - cs[:, :-(w + 2)]
    return [(int(x) + 1, int(y) + 1) for y, x in zip(*np.where(run == w + 2)) if anneau(img, int(x) + 1, int(y) + 1, w, h)]


class Essai:
    def __init__(self, nom):
        CREES.append(self)
        self.nom, self.res, self.t0 = nom, [], time.time()
        self.b, self.img, self.secret = None, None, False
        self.p = (640, 360)
        self.presse = ME.Presse()
        self.fens = []
        self.trace = []
        self.vus = set()
        self.dernier_clic = -999
        self.n_images = 0

    # ---------------------------------------------------------------- résultats
    def ok(self, texte, cond, detail=''):
        self.res.append(bool(cond))
        print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> ' + str(detail)[:900]), flush=True)
        if not cond:
            self.photo()
        return bool(cond)

    def exiger(self, texte, cond, detail=''):
        if not self.ok(texte, cond, detail):
            raise Abandon(texte)

    def note(self, texte):
        if texte not in self.vus:
            self.vus.add(texte)
            print('   NOTE  ' + texte, flush=True)

    def photo(self):
        if not self.b or self.secret:
            return
        try:
            from PIL import Image
            os.makedirs(SORTIE, exist_ok=True)
            a = self.b.ecran()
            p = os.path.join(SORTIE, '%s_%d.png' % (self.nom, sum(1 for r in self.res if not r)))
            Image.fromarray(np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], axis=2).astype(np.uint8)).save(p)
            print('         image : %s' % p)
        except Exception:      # noqa: BLE001
            pass

    def fin(self):
        if self.img:
            for p in (self.img, self.img + '.fin'):
                if os.path.exists(p):
                    os.remove(p)
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, sum(self.res), len(self.res), time.time() - self.t0), flush=True)

    # ---------------------------------------------------------------- la carte et le démarrage
    def demarrer(self, fichiers=(), dossiers=(), apps=(), size_mb=40, spc=8, libre=None, sdk=False):
        """fichiers : {chemin 8.3 : octets} ; apps : autres programmes pris dans --apps ; sdk : de quoi compiler (cc, as, lib)."""
        def lire(p):
            with open(p, 'rb') as fh:
                return fh.read()
        ent = [('f', 'IRCHYS.IMX', lire(NOYAU)), ('f', 'DEMARRE.TXT', b'PILOTE.IRX\r\n'), ('f', 'PILOTE.IRX', compiler_pilote())]
        for n in sorted(os.listdir(APPS)):
            if n.startswith('EDIT.') or n in apps:
                ent.append(('f', n, lire(os.path.join(APPS, n))))
        if sdk:
            lib = os.path.join(IRCH, 'lib')
            for n in sorted(os.listdir(lib)):
                if len(n.split('.')[0]) <= 8:
                    ent.append(('f', n.upper(), lire(os.path.join(lib, n))))
            ent += [('f', 'CC.IMX', lire(os.path.join(IRCH, 'build', 'cc_im1.imx'))), ('f', 'AS.IMX', lire(os.path.join(IRCH, 'build', 'as_im1.imx')))]
        ent += [('d', d) for d in dossiers]
        ent += [('f', n, v) for n, v in dict(fichiers).items()]
        os.makedirs(BA.BUILD, exist_ok=True)
        self.img = os.path.join(BA.BUILD, '%s_%d.img' % (self.nom, os.getpid()))
        SD.creer(self.img, ent, spc=spc, size_mb=size_mb)
        if libre is not None:
            n = SD.libre_mdir(self.img) // (spc * 512) - libre
            with tempfile.NamedTemporaryFile(delete=False) as fh:
                fh.write(bytes(n * spc * 512))
            subprocess.run(['mcopy', '-i', self.img, fh.name, '::BOURRE.BIN'], check=True, capture_output=True)
            os.remove(fh.name)
        b = self.b = BA.Banc.__new__(BA.Banc)
        b.img = self.img
        b.card = BA.SDCard.from_image(self.img)
        b.carte = BA.CA.spec(None)
        b.gfx = BA.CA.fabriquer(BA.GfxCardRapide, None)
        b.s = BA.SessionRapide(os.path.join(BA.IM1, 'monitor_uart.hex'), b.card, gfx=b.gfx, timing='nouveau')
        b.cpu = b.s.cpu
        b.cpu.sd_timing = True
        b.pos_uart, b.texte_uart, b.lignes_vues = len(b.cpu.uart_tx), '', 0
        b.souris(0, 0, 0)
        b.images(1)
        b.demarrer(max_images=900)
        for _ in range(300):
            m = b.messages()
            if m:
                break
            b.images(2)
        self.exiger('le programme d\'essai démarre', bool(b.messages()), b.uart()[-300:])
        self.b0, self.b1 = int(b.messages()[0][0]), int(b.messages()[0][1])
        b.images(10)
        self.p = (640, 360)
        self.garer()

    def ecran(self):
        """L'écran RGB565 : lu directement dans la mémoire de la carte (sans copie) quand elle affiche une image, ce qui est bien plus rapide."""
        g = self.b.gfx
        g._engine(self.b.cpu.cycles)
        d = g.display_state(self.b.cpu.cycles)
        if d[0] & 3 == 1 and (d[3], d[4]) == (1280, 720):
            return g.pixels_f16((d[1] << 16) | d[2], 1280 * 720).reshape(720, 1280).copy()
        return self.b.ecran565()

    def images(self, n=1):
        self.n_images += n
        self.b.images(n)

    def mot(self, b, a):
        return self.b.cpu.sdram_get((b << 13) + a)

    def poser(self, b, a, v):
        self.b.cpu.sdram_set((b << 13) + a, v)

    def ordre(self, o, n=0, chaines=(), max_images=900):
        for k, s in enumerate(chaines):
            for i, c in enumerate(s + '\0'):
                self.poser(self.b0, 16 + 64 * k + i, ord(c))
        self.poser(self.b0, 1, n)
        self.poser(self.b0, 0, o)
        for _ in range(max_images):
            self.images(1)
            if self.mot(self.b0, 0) == 0:
                return self.mot(self.b0, 2)
        raise Abandon('le programme d\'essai ne répond pas à l\'ordre %d ; UART : %r' % (o, self.b.uart()[-300:]))

    def presse_lire(self):
        n = self.ordre(2, max_images=2000)
        return ''.join(chr(self.mot(self.b1, i) & 255) for i in range(n))

    def presse_ecrire(self, s):
        for i, c in enumerate(s):
            self.poser(self.b1, i, ord(c))
        n = self.ordre(3, len(s), max_images=2000)
        self.presse.poser(s[:n])
        return n

    def lancer(self, prog, ligne=''):
        r = self.ordre(1, chaines=(prog, ligne))
        self.exiger('lancer %s %s' % (prog, ligne), r < 0x8000, 'lancer_avec rend %d' % (r - 0x10000))
        return r

    def ouvrir(self, chemin, lignes=None, octets=None, titre='ouvre'):
        """Lance l'éditeur sur `chemin` ; le modèle part de `octets` (ce que contient le fichier). Rend la Fen ; vérifie l'écran."""
        if lignes is None:
            lignes = ME.lire_fichier(octets) if octets is not None else ['']
        self.lancer('EDIT.IRX', chemin)
        deja = {(f.x, f.y) for f in self.fens}
        z = None
        for _ in range(600):
            self.images(2)
            img = self.ecran()
            nv = [p for p in anneaux(img) if p not in deja]
            if nv:
                z = nv[0]
                break
        self.exiger('« edit %s » ouvre une fenêtre de 648 x 500' % chemin, z, 'aucune fenêtre ; UART : %r' % self.b.uart()[-300:])
        nom = chemin.split('/')[-1]
        f = Fen(z[0], z[1], ME.Ed(nom, lignes, self.presse))
        f.noms = (nom, chemin)                    # la ligne d'état et le titre : le nom, ou le chemin donné
        self.fens.append(f)
        self.images(4)
        if titre:
            self.verif(f, [f.ed.rien()], '%s %s : écran exact' % (titre, chemin), attente=600)
        return f

    def fermee(self, f, max_images=300):
        for _ in range(0, max_images, 2):
            self.images(2)
            if not anneau(self.ecran(), f.x, f.y, f.w, f.h):
                if f in self.fens:
                    self.fens.remove(f)
                return True
        return False

    # ---------------------------------------------------------------- clavier et souris
    def touche(self, hid, mods=(), attente=1):
        cpu = self.b.cpu
        for m in mods:
            cpu.touche(m, True)
        cpu.touche(hid, True)
        self.images(2)
        cpu.touche(hid, False)
        self.images(1)
        if mods:
            for m in mods:
                cpu.touche(m, False)
            self.images(attente)

    def k(self, nom, ctrl=False, maj=False, attente=1):
        mods = ((CTRL,) if ctrl else ()) + ((MAJ,) if maj else ())
        hid = HID[nom] if nom in HID else BA.hid_lettre(nom)
        self.touche(hid, mods, attente)

    def car_brut(self, c):
        """La touche qui donne le caractère c."""
        if c == ' ':
            self.touche(HID['espace'])
        elif c == '\n':
            self.touche(HID['entree'])
        elif c in BA.ALTGR and c != '^':
            self.touche(BA.ALTGR[c], (ALTGR,))
        elif c == '^':
            self.touche(BA.ALTGR[c], (ALTGR,))
        else:
            h, maj = BA.hid_caractere(c)
            self.touche(h, (MAJ,) if maj else ())

    def vers(self, x, y, b=0):
        self.b.bouger(x - self.p[0], y - self.p[1], b)
        self.p = (x, y)

    def point(self, f, p):
        """Le pixel du milieu du caractère (l, c) à l'écran. Ligne plus courte que le décalage : la première colonne visible (le curseur ira en fin de ligne)."""
        return f.x + 4 + 8 * max(0, p[1] - f.hs) + 2, f.y + 2 + 16 * (p[0] - f.top) + 8

    def garer(self):
        self.vers(1270, 600)
        self.images(2)

    def attendre_clic(self):
        d = self.n_images - self.dernier_clic
        if d < 40:
            self.images(40 - d)

    # ---------------------------------------------------------------- lire la fenêtre
    def lire(self, f):
        img = self.ecran()
        z = img[f.y:f.y + f.h, f.x:f.x + f.w]
        return img, z

    def etat(self, f, z):
        faux = np.full((500, f.w), 0xFFFF, z.dtype)
        faux[484:500] = z[f.h - 16:f.h]
        return M8.lire_etat(faux)

    def titre_ok(self, f, img, modif):
        nom = f.ed.nom
        fx, fy = f.x - 5, f.y - 22
        W = (f.w + 11) & ~1
        barre = img[fy + 3:fy + 19, fx:fx + W]
        for base in [y for x in f.noms for y in (x, x.upper(), x.lower())]:
            s = base + (' *' if modif else '')
            if ((W - 8 * len(s)) // 2, 0) in E.trouver_texte(barre, s, gras=True) or ((W - 8 * len(s)) // 2, 0) in E.trouver_texte(barre, s, gras=False):
                return True
        return False

    def curseurs(self, f, z):
        cols, rows = ME.colonnes_rangees(f.w, f.h)
        a = (z[2:2 + rows * 16, 4:4 + cols * 8] == NOIR).reshape(rows, 16, cols, 8)[:, :15].sum(axis=(1, 3))
        return [(int(r), int(c)) for r, c in zip(*np.where(a >= 60))]

    # ---------------------------------------------------------------- l'écran contre le modèle
    def _texte_de(self, ed, iss):
        if iss.pos is not None:
            return ed.hist[iss.pos][0]
        return iss.etapes[-1][1] if iss.etapes else ed.lignes

    def _essayer(self, f, img, z, issues, msg, titre_fen):
        ed = f.ed
        etat = self.etat(f, z)
        blocs = self.curseurs(f, z)
        cols, rows = ME.colonnes_rangees(f.w, f.h)
        meilleur = None
        for iss in issues:
            L = self._texte_de(ed, iss)
            if iss.cur is None:
                if etat['ligne'] is None:
                    meilleur = meilleur or (1 << 30, 'ligne d\'état illisible : %r' % etat['brut'][:60])
                    continue
                cur = (etat['ligne'] - 1, etat['col'] - 1)
                if not (0 <= cur[0] < len(L) and 0 <= cur[1] <= len(L[cur[0]])):
                    meilleur = meilleur or (1 << 30, 'ligne d\'état hors du texte : %r' % etat['brut'][:60])
                    continue
            else:
                cur = iss.cur
            sel = iss.anc is not None and iss.anc != cur
            vues = []
            for r, c in blocs:
                vues.append((cur[0] - r, cur[1] - c, True))
            if sel:                                          # avec une sélection, le contrat ne dit pas si le curseur reste dessiné
                vues.append((f.top, f.hs, False))
                vues += [(t, f.hs, False) for t in (cur[0], cur[0] - rows + 1)]
            if not vues:
                meilleur = meilleur or (1 << 29, 'aucun curseur à l\'écran (attendu en ligne %d, colonne %d)' % (cur[0] + 1, cur[1] + 1))
            for top, hs, avec in vues:
                if top < 0 or hs < 0 or (cols == 80 and hs % 40) or not (0 <= cur[0] - top < rows and 0 <= cur[1] - hs < cols):
                    meilleur = meilleur or (1 << 28, 'curseur à une place impossible (défilement : ligne %d, colonne %d)' % (top, hs))
                    continue
                # couleurs pas encore connues (ni table ni calibrage) : on ne juge que la forme des lettres, leur couleur est l'affaire de K16 à K20
                forme = f.couleurs and ME.genre(ed.nom) and None in ME.COULEURS.values()
                att, masque = ME.dessin(ed.nom, L, cur, iss.anc, top, hs, f.w, f.h, f.couleurs and not forme, avec)
                vu = z[:f.h - 16]
                if forme:
                    vu = np.where((vu == ME.BLANC) | (vu == ME.BLEU), vu, NOIR)
                dif = (att != vu) & masque
                n = int(dif.sum())
                if n:
                    if meilleur is None or n < meilleur[0]:
                        meilleur = (n, self._ecart(f, L, z, att, dif, top, hs, cur))
                    continue
                det = self._etat_faux(f, etat, L, cur, iss, msg, img, titre_fen)
                if det:
                    meilleur = (0, det)
                    continue
                if sel and not avec:
                    self.note('avec une sélection, le curseur n\'est pas dessiné')
                return (iss, cur, top, hs, etat), None
        return None, meilleur[1] if meilleur else 'rien à comparer'

    def _ecart(self, f, L, z, att, dif, top, hs, cur):
        y, x = (int(v) for v in np.argwhere(dif)[0])
        r, c = max(0, y - 2) // 16, max(0, x - 4) // 8
        y0, x0 = 2 + 16 * r, 4 + 8 * c
        vu, veut = z[y0:y0 + 16, x0:x0 + 8], att[y0:y0 + 16, x0:x0 + 8]
        coul = lambda a: '/'.join('%04X' % v for v in np.unique(a))        # noqa: E731
        txt = '%d pixels faux ; premier en rangée %d (ligne %d), colonne %d : couleurs attendues %s, vues %s' % (int(dif.sum()), r, top + r + 1, hs + c + 1, coul(veut), coul(vu))
        if not self.secret and top + r < len(L):
            lu = M8.ocr_texte(np.where(z[:484] == 0xFFFF, 0xFFFF, 0).astype(z.dtype))[0][r] if (f.w, f.h) == (648, 500) else '?'
            txt += ' ; ligne attendue %r, encre lue %r' % (L[top + r][hs:hs + 80], lu)
        return txt

    def _etat_faux(self, f, etat, L, cur, iss, msg, img, titre_fen):
        brut = etat['brut'] if not self.secret else '(tue)'
        if etat['nom'] is None:
            if f.w == 648:
                return 'la ligne d\'état ne commence pas par « NOM  ligne L/N  col C » : %r' % brut[:60]
        else:
            vide = list(L) == ['']
            if (etat['nom'].upper() not in [x.upper() for x in f.noms] or etat['ligne'] not in ((cur[0] + 1, 0) if vide else (cur[0] + 1,))
                    or etat['total'] not in ((len(L), 0) if vide else (len(L),)) or etat['col'] != cur[1] + 1):
                return 'ligne d\'état %r : attendu « %s  ligne %d/%d  col %d »' % (brut[:60], f.ed.nom, cur[0] + 1, len(L), cur[1] + 1)
        cle = msg or iss.msg
        if not cle and etat['nom'] is not None:
            # « la ligne d'état montre le nombre de caractères choisis » : le nombre, ou un autre message ; vide, c'est qu'il n'y a pas de sélection
            n = 0
            if iss.anc is not None and iss.anc != cur:
                n = len(ME.morceau(list(L), *ME.ordonner(iss.anc, cur)))
            m = re.search(ME.RE_CHOISIS, etat['msg'])
            if m and int(m.group(1)) != n:
                return 'la ligne d\'état dit %r, la sélection attendue a %d caractères' % (etat['msg'], n)
            if n and not etat['msg'].strip():
                return 'sélection de %d caractères attendue, la ligne d\'état n\'en dit rien' % n
        if cle:
            motif = ME.MESSAGES.get(cle, cle) if cle in ME.MESSAGES else cle
            txt = etat['msg'] if etat['nom'] else etat['brut']
            if motif is None:
                if not txt.strip():
                    return 'un message est attendu (%s), la ligne d\'état n\'en a pas' % cle
                self.note('message « %s » vu : %r' % (cle, txt.strip()))
            elif not re.search(motif, txt):
                return 'message attendu %r, lu %r' % (motif, txt)
        if titre_fen:
            modif = f.ed.modif_a(iss.pos) if iss.pos is not None else True if iss.etapes else f.ed.modif
            if not self.titre_ok(f, img, modif):
                return 'titre de la fenêtre : « %s%s » attendu' % (f.ed.nom, ' *' if modif else '')
        return None

    def verif(self, f, issues, titre, msg=None, attente=150, titre_fen=True, muet=False):
        """Attend que la fenêtre montre une des issues ; le modèle l'adopte. Sinon : ÉCHEC et abandon (le modèle ne suit plus)."""
        k = 0
        while True:
            img, z = self.lire(f)
            trouve, det = self._essayer(f, img, z, issues, msg, titre_fen)
            if trouve or k >= attente:
                break
            p = 1 if k < 6 else 3 if k < 40 else 15
            self.images(p)
            k += p
        if not trouve:
            self.ok(titre, False, det)
            if self.trace:
                print('         derniers gestes : %s' % ' | '.join(self.trace[-12:]))
            raise Abandon(titre)
        iss, cur, top, hs, etat = trouve
        f.ed.adopter(iss, cur)
        f.top, f.hs, f.vu = top, hs, etat
        if not muet:
            self.ok(titre, True)
        return iss

    # ---------------------------------------------------------------- les gestes : matériel, modèle, écran
    def g(self, f, nom, issues, muet=True, **kw):
        self.trace.append(nom)
        return self.verif(f, issues, nom, muet=muet, **kw)

    def taper(self, f, texte, voir_tout=False, **kw):
        """Tape `texte` ; l'écran est vérifié à la fin (et avant chaque « { », « } », Entrée)."""
        kw.setdefault('muet', True)
        for i, c in enumerate(texte):
            iss = f.ed.entree() if c == '\n' else f.ed.taper(c)
            self.car_brut(c)
            if voir_tout or i == len(texte) - 1 or c in '{}\n' or len(iss) > 1:
                self.g(f, 'taper %r' % (texte if not self.secret else '…'), iss, **kw)
            else:
                f.ed.adopter(iss[0], iss[0].cur)
                if iss[0].cur[1] - f.hs >= 80 or iss[0].cur[1] < f.hs:
                    f.hs = max(0, (iss[0].cur[1] - 79 + 39) // 40 * 40)

    def mv(self, f, quoi, maj=False, n=1, **kw):
        for _ in range(n):
            iss = f.ed.aller(quoi, maj, page=ME.colonnes_rangees(f.w, f.h)[1])
            nom = quoi.replace('ctrl_', '')
            self.k(nom, ctrl=quoi.startswith('ctrl_'), maj=maj)
            self.g(f, ('Maj+' if maj else '') + quoi, iss, **kw)

    def cmd(self, f, quoi, **kw):
        ed = f.ed
        table = dict(retour=(ed.retour, ('retour', 0, 0)), suppr=(ed.suppr, ('suppr', 0, 0)), tab=(ed.tab, ('tab', 0, 0)), maj_tab=(ed.maj_tab, ('tab', 0, 1)),
                     copier=(ed.copier, ('c', 1, 0)), couper=(ed.couper, ('x', 1, 0)), coller=(ed.coller, ('v', 1, 0)), ctrl_k=(ed.ctrl_k, ('k', 1, 0)),
                     annuler=(ed.annuler, ('z', 1, 0)), refaire=(ed.refaire, ('y', 1, 0)), refaire_maj=(ed.refaire, ('z', 1, 1)), tout=(ed.tout, ('a', 1, 0)))
        fonc, (t, ctrl, maj) = table[quoi]
        iss = fonc()
        self.k(t, ctrl=bool(ctrl), maj=bool(maj))
        return self.g(f, quoi, iss, **kw)

    def sauver(self, f, touche='s', **kw):
        L = f.ed.lignes
        self.k(touche, ctrl=(touche == 's'))
        iss = [f.ed.rien('enregistre')]
        f.ed.enregistre()
        self.g(f, 'enregistrer', iss, attente=900, **kw)
        m = re.search(ME.MESSAGES['enregistre'], f.vu['msg'])
        if not m or int(m.group(1)) != len(L):
            self.ok('enregistré : %d lignes' % len(L), False, f.vu['msg'])

    def invite(self, f, prefixe, texte):
        """Attend « prefixe » dans la ligne d'état, efface ce qui est proposé, tape `texte`, Entrée."""
        def lire():
            z = self.lire(f)[1]
            return self.etat(f, z)['brut']
        for _ in range(100):
            vu = lire()
            if vu.startswith(prefixe.rstrip()) or prefixe.rstrip() in vu:
                break
            self.images(2)
        else:
            self.exiger('invite « %s »' % prefixe, False, 'ligne d\'état : %r' % vu)
        deja = vu.split(prefixe.rstrip(), 1)[1].strip()
        if deja:
            self.note('une invite propose déjà un texte : effacé avant de taper')
            for _ in range(len(deja) + 2):
                self.k('retour')
        for c in texte:
            self.car_brut(c)
        self.images(3)
        vu = lire()
        self.exiger('invite « %s%s »' % (prefixe, texte), prefixe.rstrip() in vu and texte.rstrip() in vu, 'ligne d\'état : %r' % vu)
        self.k('entree')
        self.images(4)

    def remplacer(self, f, motif, par, reponses, titre=None, muet=True):
        self.mv(f, 'ctrl_debut')
        iss, nb, cause = f.ed.remplacer(motif, par, reponses)
        total = len(f.ed.occurrences(motif))
        self.k('r', ctrl=True)
        self.invite(f, ME.INVITE_REMPLACER, motif)
        self.invite(f, ME.INVITE_PAR, par)
        for r in reponses:
            if r == 'e':
                self.k('echap')
            else:
                self.k(r)
            self.images(4)
        msg = cause or ('remplaces' if (total or nb) else None)
        self.g(f, titre or 'remplacer %r par %r, réponses %s' % (motif, par, reponses), iss, msg=msg, attente=1500, muet=muet)
        if msg == 'remplaces' and total:
            m = re.search(ME.MESSAGES['remplaces'], f.vu['msg'])
            if not m or int(m.group(1)) != nb:
                self.ok('%d remplacés' % nb, False, f.vu['msg'])
        f.ed._rompre('mou')
        return nb

    def clic(self, f, p, maj=False):
        iss = f.ed.placer_en(p, maj)
        q = iss[0].cur
        self.attendre_clic()
        self.vers(*self.point(f, p))
        if maj:
            self.b.cpu.touche(MAJ, True)
        self.images(2)
        self.b.clic(1, 2)
        self.images(2)
        if maj:
            self.b.cpu.touche(MAJ, False)
        self.dernier_clic = self.n_images
        self.garer()
        self.g(f, '%sclic en %s' % ('Maj+' if maj else '', q), iss)

    def glisser(self, f, a, b):
        iss = f.ed.glisser(a, b)
        self.attendre_clic()
        self.vers(*self.point(f, a))
        self.images(2)
        self.b.bouton(1)
        x, y = self.point(f, b)
        self.vers(x, y, 1)
        self.images(3)
        self.b.bouton(0)
        self.images(2)
        self.dernier_clic = self.n_images
        self.garer()
        self.g(f, 'glisser de %s à %s' % (a, b), iss)

    def devant(self, f):
        """Un clic sur le cadre de la fenêtre f (un bord libre) : elle passe devant."""
        def cache(x, y):
            return any(o.x - 6 <= x <= o.x + o.w + 6 and o.y - 30 <= y <= o.y + o.h + 7 for o in self.fens if o is not f)
        essais = [(f.x - 3, f.y + 100), (f.x - 3, f.y + f.h - 30), (f.x + f.w + 2, f.y + f.h - 30), (f.x + 200, f.y + f.h + 2), (f.x + f.w - 60, f.y - 10),
                  (f.x + 40, f.y - 10)]
        x, y = next(((a, b) for a, b in essais if not cache(a, b)), essais[0])
        self.vers(x, y)
        self.images(3)
        self.b.clic(1)
        self.images(6)
        self.garer()

    # ---------------------------------------------------------------- la carte
    def fichier(self, chemin):
        """Le contenu du fichier sur la carte telle qu'elle est maintenant (None : absent), et le verdict de fsck."""
        img = self.img + '.fin'
        import shutil
        shutil.copyfile(self.img, img)
        with open(img, 'r+b') as fh:
            for lba, sec in self.b.card.sectors.items():
                fh.seek((lba - self.b.card.image_off) * 512)
                fh.write(sec)
        r = subprocess.run(['mtype', '-i', img, '::' + chemin], capture_output=True)
        code, txt = SD.fsck(img)
        return (r.stdout if r.returncode == 0 else None), code, txt

    def verifier_fichier(self, titre, chemin, attendu):
        if FAUTE == 'octet':
            attendu = attendu + b'x'
        for _ in range(60):
            vu, code, txt = self.fichier(chemin)
            if vu == attendu:
                break
            self.images(20)
        det = ''
        if vu != attendu:
            det = 'absent' if vu is None else '%d octets au lieu de %d, premier écart à l\'octet %d' % (
                len(vu), len(attendu), next((i for i, (a, b) in enumerate(zip(vu, attendu)) if a != b), min(len(vu), len(attendu))))
        a = self.ok('%s : %s sur la carte, %d octets exacts' % (titre, chemin, len(attendu)), vu == attendu, det)
        b = self.ok('%s : fsck.fat -n propre' % titre, code == 0, txt[-400:])
        return a and b


# ======================================================================================================
#  Les couleurs : apprises à l'écran si la table ne les donne pas
# ======================================================================================================
CAL = ['int x = 1234;', '"abcdef"', '/* mmmmmm */', '#include', 'zzzzzzzz']


def teinte(c):
    r, v, b = (c >> 11) / 31.0, ((c >> 5) & 63) / 63.0, (c & 31) / 31.0
    return r, v, b


BONNE = {'M': lambda r, v, b: b > r and b > v and b < 0.85, 'C': lambda r, v, b: r > v and r > b and r < 0.85,
         'K': lambda r, v, b: v > r and v > b and v < 0.85, 'D': lambda r, v, b: r > v and b > v,
         'B': lambda r, v, b: r >= v > b and r < 0.85}


def calibrer(e):
    """Ouvre CAL.C (déjà sur la carte) et lit la couleur de chaque classe."""
    e.lancer('EDIT.IRX', 'CAL.C')
    z = None
    for _ in range(400):
        e.images(2)
        nv = anneaux(e.ecran())
        if nv:
            z = nv[0]
            break
    e.exiger('CAL.C s\'ouvre', z)
    e.images(20)
    img = e.ecran()[z[1]:z[1] + 500, z[0]:z[0] + 648]

    def couleur(l, c0, n):
        a = img[2 + 16 * l:18 + 16 * l, 4 + 8 * c0:4 + 8 * (c0 + n)]
        v = [int(x) for x in np.unique(a) if x != 0xFFFF]
        return v[0] if len(v) == 1 else v
    vu = dict(M=couleur(0, 1, 2), B=couleur(0, 8, 4), C=couleur(1, 0, 8), K=couleur(2, 0, 12), D=couleur(3, 0, 8))
    noms = dict(M='mots du langage', B='nombres', C='chaînes', K='commentaires', D='directive')
    for k, c in vu.items():
        if ME.COULEURS[k] is None:
            e.exiger('couleur des %s : une seule, ni noire ni blanche' % noms[k], isinstance(c, int) and c not in (0, 0xFFFF), 'vu %s' % c)
            e.ok('couleur des %s (0x%04X) : la teinte du contrat' % (noms[k], c), BONNE[k](*teinte(c)), 'r v b = %.2f %.2f %.2f' % teinte(c))
            ME.COULEURS[k] = c
        else:
            e.ok('couleur des %s : 0x%04X' % (noms[k], ME.COULEURS[k]), c == ME.COULEURS[k], 'vu %s' % c)
    e.ok('les cinq couleurs sont différentes', len({ME.COULEURS[k] for k in vu}) == 5, ME.COULEURS)
    print('   NOTE  couleurs : %s' % ' '.join('%s=0x%04X' % (noms[k].split()[0], ME.COULEURS[k]) for k in vu))
    f = Fen(z[0], z[1], ME.Ed('CAL.C', CAL, e.presse))
    e.fens.append(f)
    e.k('q', ctrl=True)
    e.exiger('CAL.C se ferme', e.fermee(f))


def cal_fichiers():
    return {'CAL.C': ME.octets_de(CAL)}


# ======================================================================================================
#  Des textes au hasard
# ======================================================================================================
def mots_au_hasard(r, n):
    mots = ['int', 'x', 'y1', 'if', 'else', 'while', 'return', '0x1F', '42', '"a b"', "'c'", '{', '}', '(', ')', ';', '=', '+', 'ab', 'aa', 'val', '\xe9t\xe9', '#', '@', '[', ']', '|', '\\', '~', '`', '^']
    s = ''
    while len(s) < n:
        s += r.choice(mots) + r.choice(['', ' ', ' '])
    return s[:n]


def texte_au_hasard(r, nl, maxi=60):
    return [' ' * r.choice((0, 0, 4, 8)) + mots_au_hasard(r, r.randrange(0, maxi)) if r.random() > 0.08 else '' for _ in range(nl)]


# ======================================================================================================
#  Les scénarios
# ======================================================================================================
def K01():
    """limites : 832 lignes, 833 refusées, 255 caractères et 256, fichier neuf"""
    e = Essai('K01')
    l832 = ['L%03d' % i for i in range(832)]
    l255 = ['a' * 255, 'b' * 254, 'fin']
    e.demarrer({'L832.TXT': ME.octets_de(l832), 'L833.TXT': ME.octets_de(l832 + ['de trop']), 'C255.TXT': ME.octets_de(l255),
                'C256.TXT': ME.octets_de(['ok', 'c' * 256, 'ok'])})
    f = e.ouvrir('L832.TXT', l832)
    e.mv(f, 'ctrl_fin', titre_fen=True)
    e.ok('Ctrl+Fin : ligne 832/832', f.vu['ligne'] == 832 and f.vu['total'] == 832, f.vu['brut'])
    e.car_brut('\n')
    e.g(f, 'Entrée à 832 lignes : refusée', f.ed.entree(), muet=False)
    e.presse_ecrire('x\ny')
    e.cmd(f, 'coller', muet=False, msg='colle_832')
    e.presse_ecrire('z')
    e.cmd(f, 'coller', muet=False)
    e.mv(f, 'ctrl_debut')
    e.cmd(f, 'ctrl_k', muet=False)
    e.mv(f, 'fin')
    e.taper(f, '\n', muet=False)
    e.sauver(f, muet=False)
    e.verifier_fichier('832 lignes', 'L832.TXT', ME.octets_de(f.ed.lignes))
    e.k('q', ctrl=True)
    e.exiger('Ctrl+Q sur un texte enregistré : la fenêtre se ferme', e.fermee(f))
    f = e.ouvrir('C255.TXT', l255)
    e.mv(f, 'fin', muet=False)
    e.car_brut('z')
    e.g(f, 'un 256e caractère est refusé', f.ed.taper('z'), muet=False)
    e.mv(f, 'bas')
    e.mv(f, 'fin')
    e.taper(f, 'B', muet=False)
    e.mv(f, 'bas')
    e.mv(f, 'debut')
    e.cmd(f, 'retour', muet=False)                  # 255 + 3 : les lignes ne se joignent pas
    e.sauver(f, 'f2', muet=False)
    e.verifier_fichier('255 caractères', 'C255.TXT', ME.octets_de(f.ed.lignes))
    e.k('q', ctrl=True)
    e.exiger('fermeture', e.fermee(f))
    for nom, n in (('L833.TXT', 833), ('C256.TXT', 2)):
        e.lancer('EDIT.IRX', nom)
        z = None
        for _ in range(900):
            e.images(2)
            zs = anneaux(e.ecran())
            if zs:
                z = zs[0]
                break
        e.exiger('%s : la fenêtre s\'ouvre' % nom, z)
        f = Fen(z[0], z[1], ME.Ed(nom, [''], e.presse))
        e.fens.append(f)
        for _ in range(200):
            e.images(3)
            zz = e.lire(f)[1]
            lus = ' '.join(M8.ocr_texte(zz)[0]) + ' ' + e.etat(f, zz)['brut']
            m = re.search(ME.MESSAGES['trop_grand'], lus)
            if m:
                break
        e.ok('%s : « trop grand : ligne %d »' % (nom, n), m and int(m.group(1)) in (n, n - 1), 'lu : %r' % lus.strip()[:120])
        e.k('a')
        e.exiger('%s : la première touche ferme' % nom, e.fermee(f))
    vu = e.fichier('L833.TXT')[0]
    e.ok('le fichier refusé n\'est pas changé', vu == ME.octets_de(l832 + ['de trop']))
    f = e.ouvrir('NEUF.TXT', [''])
    e.ok('fichier absent : « nouveau fichier »', re.search(ME.MESSAGES['nouveau'], f.vu['msg']), f.vu['brut'])
    e.taper(f, 'bonjour', muet=False)
    e.sauver(f)
    e.verifier_fichier('nouveau', 'NEUF.TXT', b'bonjour\n')


def _source(e, chemin_depot, nom_carte, cible):
    """Ouvrir, modifier et enregistrer un fichier du dépôt ; rien n'en est affiché."""
    e.secret = True
    with open(os.path.join(IRCH, chemin_depot), 'rb') as fh:
        data = fh.read()
    lignes = ME.lire_fichier(data)
    if chemin_depot.endswith('noyau.c') and len(lignes) > 831:      # il a grandi (rapport 35 §10) : ses premières lignes, le bas du fichier recevra une ligne
        e.note('%s : %d lignes, coupé à 831' % (chemin_depot, len(lignes)))
        lignes = lignes[:831]
        data = ME.octets_de(lignes)
    if not e.ok('%s du dépôt : %d lignes, il doit tenir dans 832 lignes de 255' % (chemin_depot, len(lignes)), ME.trop(lignes) is None,
                'il ne s\'ouvre donc pas dans l\'éditeur ; la suite porte sur ses 832 premières lignes'):
        lignes = [x[:255] for x in lignes[:832]]
        data = ME.octets_de(lignes)
    d = nom_carte.rsplit('/', 1)[0]
    e.demarrer({nom_carte: data}, dossiers=(d,))
    f = e.ouvrir(nom_carte, lignes)
    base = ME.octets_de(lignes)
    e.sauver(f, muet=False)
    e.verifier_fichier('sans rien changer', nom_carte, base)
    e.mv(f, 'ctrl_fin')
    e.mv(f, 'pghaut', n=3)
    e.mv(f, 'ctrl_fin')
    e.taper(f, '\n// x {}', muet=False)
    e.mv(f, 'ctrl_debut')
    for _ in range(9):
        e.mv(f, 'pgbas')
    e.mv(f, 'debut')
    e.taper(f, 'zz', muet=False)
    e.cmd(f, 'ctrl_k', muet=False)
    e.cmd(f, 'coller', muet=False)
    e.mv(f, 'ctrl_debut')
    e.cmd(f, 'suppr', muet=False)
    e.sauver(f, muet=False)
    e.verifier_fichier('modifié (%d lignes visées)' % cible, nom_carte, ME.octets_de(f.ed.lignes))
    for _ in range(30):
        if not f.ed.modif and f.ed.pos == 0:
            break
        if f.ed.pos == 0:
            break
        e.cmd(f, 'annuler')
    e.ok('tout annulé : le texte est celui d\'origine', ME.octets_de(f.ed.lignes) == base)
    e.sauver(f, muet=False)
    e.verifier_fichier('après annulations', nom_carte, base)


def K02():
    """apps/edit.c du dépôt : ouvert, modifié, enregistré, octet pour octet"""
    e = Essai('K02')
    d = os.path.join(IRCH, 'apps', 'edit')
    if os.path.isdir(d):                                    # les morceaux de l'éditeur : eux aussi doivent tenir
        for n in sorted(os.listdir(d)):
            if n.endswith(('.c', '.h', '.s')):
                with open(os.path.join(d, n), 'rb') as fh:
                    L = ME.lire_fichier(fh.read())
                e.ok('apps/edit/%s : %d lignes, tient dans 832 lignes de 255' % (n, len(L)), ME.trop(L) is None)
    _source(e, os.path.join('apps', 'edit.c'), 'APPS/EDIT.C', 700)


def K03():
    """os/noyau.c du dépôt : ouvert, modifié, enregistré, octet pour octet"""
    _source(Essai('K03'), os.path.join('os', 'noyau.c'), 'OS/NOYAU.C', 760)


def K04():
    """saisie : AltGr, accents, retrait après { et }, Tab, joindre, CRLF"""
    e = Essai('K04')
    e.demarrer({'A.TXT': b'un\r\n    deux\r\nsans fin'})
    f = e.ouvrir('A.TXT', octets=b'un\r\n    deux\r\nsans fin')
    e.taper(f, '~#{[|`\\^@]}', voir_tout=True)
    e.ok('AltGr : ~#{[|`\\^@]}', f.ed.lignes[0].startswith('~#{[|`\\^@]}'))
    e.taper(f, '\xe9\xe8\xe7\xe0 123', muet=False)
    e.mv(f, 'ctrl_fin')
    e.taper(f, '\nif (a) {', muet=False)
    e.taper(f, '\n', muet=False)
    e.ok('après « { » : retrait de 4', f.ed.cur[1] == 4, f.ed.cur)
    e.taper(f, 'b;\n', muet=False)
    e.taper(f, '}', muet=False)
    e.ok('« } » en premier sur sa ligne : 4 espaces de moins', f.ed.lignes[f.ed.cur[0]] == '}', repr(f.ed.lignes[f.ed.cur[0]]))
    e.taper(f, '\n    x }', muet=False)
    e.cmd(f, 'tab', muet=False)
    e.cmd(f, 'retour', muet=False)
    e.mv(f, 'debut')
    e.cmd(f, 'retour', muet=False)
    e.cmd(f, 'suppr', muet=False)
    e.mv(f, 'ctrl_debut')
    e.mv(f, 'bas')
    e.mv(f, 'fin')
    e.taper(f, '\n', muet=False)
    e.ok('Entrée garde le retrait', f.ed.cur[1] == 4, f.ed.cur)
    e.taper(f, 'W' * 100, muet=False)
    e.ok('100 colonnes : l\'écran s\'est décalé', f.hs > 0, f.hs)
    e.mv(f, 'debut', muet=False)
    e.sauver(f, muet=False)
    e.verifier_fichier('saisie', 'A.TXT', ME.octets_de(f.ed.lignes))


# ---- au hasard ----
def un_geste(e, f, r, compteur):
    ed = f.ed
    rows = 30
    haut = f.top
    x = r.random()

    def pos_visible():
        l = min(ed.n - 1, haut + r.randrange(rows))
        return (l, min(len(ed.lignes[l]), f.hs + r.randrange(70)))
    if x < 0.20:
        s = mots_au_hasard(r, r.randrange(1, 8))
        if compteur['frappe'] + len(s) > 30 or len(ed.lignes[ed.cur[0]]) > 200:
            e.mv(f, r.choice(('gauche', 'droite')))
            compteur['frappe'] = 0
        if len(ed.lignes[ed.cur[0]]) > 200:
            e.mv(f, 'debut')
            e.taper(f, '\n')
        compteur['frappe'] += len(s)
        e.taper(f, s)
        return
    compteur['frappe'] = compteur['frappe'] if x < 0.24 else 0
    if x < 0.24:
        e.taper(f, '\n')
    elif x < 0.29:
        q = r.choice(('retour', 'suppr'))
        for _ in range(r.randrange(1, 5)):
            e.cmd(f, q)
    elif x < 0.42:
        q = r.choice(('gauche', 'droite', 'haut', 'bas', 'debut', 'fin', 'pghaut', 'pgbas', 'haut', 'bas'))
        if r.random() < 0.03:
            q = r.choice(('ctrl_debut', 'ctrl_fin'))
        e.mv(f, q)
    elif x < 0.54:
        for _ in range(r.randrange(1, 4)):
            e.mv(f, r.choice(('gauche', 'droite', 'haut', 'bas', 'debut', 'fin', 'droite', 'bas')), maj=True)
    elif x < 0.545:
        e.cmd(f, 'tout')
        e.cmd(f, 'copier') if r.random() < 0.6 else None
        e.mv(f, 'droite')
    elif x < 0.59:
        e.cmd(f, 'copier')
    elif x < 0.62:
        e.cmd(f, 'couper')
    elif x < 0.69:
        if len(e.presse.texte) > 600 or ed.n > 250:
            e.presse_ecrire('cc\nd' if r.random() < 0.5 else 'ef')
        e.cmd(f, 'coller')
    elif x < 0.72:
        if ed.sel():
            e.mv(f, 'gauche')
        for _ in range(r.randrange(1, 4)):
            e.cmd(f, 'ctrl_k')
    elif x < 0.76:
        if not ed.sel():
            e.mv(f, 'bas', maj=True, n=r.randrange(1, 3))
        if ed.sel() and max(len(ed.lignes[l]) for l in range(ed.sel()[0][0], ed.sel()[1][0] + 1)) < 200:
            e.cmd(f, r.choice(('tab', 'tab', 'maj_tab')))
    elif x < 0.775:
        if not ed.sel():
            e.cmd(f, 'tab')
    elif x < 0.875:
        for _ in range(r.choice((1, 1, 2, 3, 6))):
            e.cmd(f, 'annuler')
    elif x < 0.92:
        for _ in range(r.choice((1, 1, 2, 4))):
            e.cmd(f, r.choice(('refaire', 'refaire', 'refaire_maj')))
    elif x < 0.94:
        motif = r.choice(('aa', 'x', 'int', 'ab', '42'))
        par = r.choice((motif + motif, 'z', 'Q ' + motif, ''))
        nb = len(ed.occurrences(motif))
        if not par or nb > 60 or any(len(s) > 180 for s in ed.lignes):
            par = 'w'
        rep = ''
        for _ in range(min(nb, r.randrange(0, 5))):
            rep += r.choice('on')
        if len(rep) < nb:
            rep += r.choice('te')
        e.remplacer(f, motif, par, rep)
    elif x < 0.955:
        e.clic(f, pos_visible(), maj=r.random() < 0.3)
    elif x < 0.975:
        e.glisser(f, pos_visible(), pos_visible())
    elif x < 0.99:
        e.sauver(f, r.choice(('s', 'f2')))
        compteur['sauves'] += 1
    else:
        e.presse_ecrire(r.choice(('ailleurs\n', 'xy', 'a\n    b\n', '')) if r.random() < 0.9 else '')


def hasard(nom, k):
    graine = (GRAINE if GRAINE is not None else 3500) + k
    print('   NOTE  graine %d (--graine %d la rejoue)' % (graine, graine - k))
    r = random.Random(graine)
    e = Essai(nom)
    lignes = texte_au_hasard(r, r.choice((3, 40, 90)))
    e.demarrer({'H.TXT': ME.octets_de(lignes)})
    f = e.ouvrir('H.TXT', lignes)
    compteur = dict(frappe=0, sauves=0)
    fait, paliers = 0, 0
    while fait < GESTES:
        un_geste(e, f, r, compteur)
        fait += 1
        if fait % 100 == 0 or fait == GESTES:
            e.sauver(f)
            e.ok('gestes %d à %d : écran, curseur et « * » conformes au modèle (%d vérifications d\'écran, %d lignes)'
                 % (paliers + 1, fait, len(e.trace), f.ed.n), True)
            e.verifier_fichier('après %d gestes' % fait, 'H.TXT', ME.octets_de(f.ed.lignes))
            paliers = fait


def K05a():
    """2 000 gestes au hasard contre le modèle (1/8)"""
    hasard('K05a', 0)


def K05b():
    """2 000 gestes au hasard contre le modèle (2/8)"""
    hasard('K05b', 1)


def K05c():
    """2 000 gestes au hasard contre le modèle (3/8)"""
    hasard('K05c', 2)


def K05d():
    """2 000 gestes au hasard contre le modèle (4/8)"""
    hasard('K05d', 3)


def K05e():
    """2 000 gestes au hasard contre le modèle (5/8)"""
    hasard('K05e', 4)


def K05f():
    """2 000 gestes au hasard contre le modèle (6/8)"""
    hasard('K05f', 5)


def K05g():
    """2 000 gestes au hasard contre le modèle (7/8)"""
    hasard('K05g', 6)


def K05h():
    """2 000 gestes au hasard contre le modèle (8/8)"""
    hasard('K05h', 7)


def K09():
    """annuler : au moins 100 actions, curseur rendu, refaire"""
    e = Essai('K09')
    lignes = ['ligne %02d' % i for i in range(60)]
    e.demarrer({'U.TXT': ME.octets_de(lignes)})
    f = e.ouvrir('U.TXT', lignes)
    r = random.Random(9)
    for i in range(115):                  # 115 actions d'un caractère, chacune après un déplacement
        e.mv(f, 'bas' if i % 2 else r.choice(('droite', 'haut', 'bas')))
        e.mv(f, 'droite')
        e.taper(f, 'abcdefghij'[i % 10])
    e.ok('115 actions faites', f.ed.pos == 115, f.ed.pos)
    for i in range(105):
        e.cmd(f, 'annuler')
    e.ok('105 annulations : texte et curseur rendus à chaque fois (au moins 100 actions gardées)', True)
    for i in range(105):
        e.cmd(f, 'refaire' if i % 3 else 'refaire_maj')
    e.ok('105 « refaire » (Ctrl+Y et Ctrl+Maj+Z) : le texte revient', f.ed.pos == 115, f.ed.pos)
    for i in range(5):
        e.cmd(f, 'annuler')
    e.taper(f, 'N', muet=False)
    e.cmd(f, 'refaire', muet=False)                # plus rien à refaire après une frappe
    e.sauver(f)
    e.verifier_fichier('après tout cela', 'U.TXT', ME.octets_de(f.ed.lignes))


def K10():
    """annuler : groupes de 40, Entrée, effacements, coller, couper, remplacer, « * » ôtée au retour à l'état enregistré, action trop grosse"""
    e = Essai('K10')
    gros = ['%03d ' % i + 'y' * 60 for i in range(400)]
    e.demarrer({'G.TXT': b'debut\n', 'GROS.TXT': ME.octets_de(gros)})
    f = e.ouvrir('G.TXT', ['debut'])
    e.taper(f, 'abcdefghij' * 10, muet=False)
    for i, reste in enumerate((80, 40, 0)):
        e.cmd(f, 'annuler', muet=False)
        e.ok('100 caractères d\'affilée : annulation %d, il en reste %d (groupes de 40)' % (i + 1, reste), len(f.ed.lignes[0]) == 5 + reste, len(f.ed.lignes[0]))
    e.ok('revenu à l\'état du départ : pas de « * »', not f.ed.modif and e.titre_ok(f, e.ecran(), False))
    e.taper(f, 'abc\ndef', muet=False)
    e.cmd(f, 'annuler', muet=False)
    e.ok('« jusqu\'à Entrée » : une annulation n\'efface pas à la fois « def » et « abc »', f.ed.lignes[0].startswith('abc'), f.ed.lignes)
    for _ in range(3):
        if f.ed.pos:
            e.cmd(f, 'annuler')
    e.ok('trois annulations au plus suffisent pour « abc⏎def »', f.ed.pos == 0, f.ed.pos)
    e.mv(f, 'fin')
    e.taper(f, ' et la suite')
    for _ in range(4):
        e.cmd(f, 'retour')
    e.cmd(f, 'annuler', muet=False)
    e.ok('une suite d\'effacements : une seule action', f.ed.lignes[0] == 'debut et la suite', f.ed.lignes[0])
    e.sauver(f)
    e.mv(f, 'debut')
    e.mv(f, 'droite', maj=True, n=5)
    e.cmd(f, 'couper', muet=False)
    e.cmd(f, 'coller', muet=False)
    e.cmd(f, 'coller', muet=False)
    e.cmd(f, 'annuler', muet=False)
    e.cmd(f, 'annuler', muet=False)
    e.cmd(f, 'annuler', muet=False)
    e.ok('coupe et deux collages annulés un à un : état enregistré, sans « * »', not f.ed.modif, (f.ed.pos, f.ed.enreg))
    e.cmd(f, 'annuler', muet=False)
    e.ok('en deçà de l\'état enregistré : « * »', f.ed.modif)
    e.cmd(f, 'refaire', muet=False)
    e.ok('refait jusqu\'à l\'état enregistré : sans « * »', not f.ed.modif)
    e.presse_ecrire('aa aa aa\naa\n')
    e.cmd(f, 'coller')
    e.remplacer(f, 'aa', 'b', 't', muet=False)
    e.cmd(f, 'annuler', muet=False)
    e.ok('un remplacement de tout : une seule action', f.ed.lignes[0].count('aa') >= 3, f.ed.lignes[:2])
    e.k('q', ctrl=True)
    for _ in range(20):
        e.images(3)
    e.k('n')
    e.exiger('fermeture sans enregistrer', e.fermee(f))
    f = e.ouvrir('GROS.TXT', gros)
    e.taper(f, 'q', muet=False)
    e.cmd(f, 'tout')
    n = len('\n'.join(f.ed.lignes))
    e.k('suppr')
    iss = f.ed.suppr()
    e.g(f, 'effacer %d caractères d\'un coup : « trop gros pour être annulé »' % n, iss, msg='trop_annuler', muet=False, attente=1500)
    f.ed.hist, f.ed.bord, f.ed.pos, f.ed.enreg = [(tuple(f.ed.lignes), (f.ed.cur, None), (f.ed.cur, None))], [], 0, None
    e.k('z', ctrl=True)
    e.images(20)
    e.verif(f, [f.ed.rien()], 'le journal est vidé : Ctrl+Z ne rend rien', titre_fen=False)
    e.ok('le texte reste marqué modifié', e.titre_ok(f, e.ecran(), True))


def K11():
    """presse-papiers partagé : deux éditeurs et un autre programme (fonction 62)"""
    e = Essai('K11')
    a = ['alpha un', 'alpha deux', 'alpha trois']
    b = ['beta', 'gamma']
    e.demarrer({'A.TXT': ME.octets_de(a), 'B.TXT': ME.octets_de(b)})
    f = e.ouvrir('A.TXT', a)
    e.mv(f, 'droite', maj=True, n=5)
    e.cmd(f, 'copier', muet=False)
    e.ok('le programme d\'essai lit ce que l\'éditeur a copié', e.presse_lire() == 'alpha', repr(e.presse_lire()))
    e.mv(f, 'ctrl_debut')
    e.mv(f, 'bas', maj=True, n=2)
    e.cmd(f, 'copier')
    e.ok('plusieurs lignes : fins de ligne « \\n »', e.presse_lire() == 'alpha un\nalpha deux\n', repr(e.presse_lire()))
    g = e.ouvrir('B.TXT', b)
    e.cmd(g, 'coller', muet=False)
    e.mv(g, 'fin')
    e.cmd(g, 'copier', muet=False)                     # sans sélection : la ligne entière
    e.ok('Ctrl+C sans sélection : la ligne avec sa fin', e.presse_lire() == g.ed.lignes[g.ed.cur[0]] + '\n', repr(e.presse_lire()))
    e.devant(f)
    e.mv(f, 'ctrl_fin')
    e.cmd(f, 'coller', muet=False)
    e.presse_ecrire('du programme\n\td\'essai\n')
    e.cmd(f, 'coller', muet=False)
    e.devant(g)
    e.cmd(g, 'coller', muet=False)
    e.sauver(g)
    e.verifier_fichier('second éditeur', 'B.TXT', ME.octets_de(g.ed.lignes))
    e.devant(f)
    e.sauver(f)
    e.verifier_fichier('premier éditeur', 'A.TXT', ME.octets_de(f.ed.lignes))
    e.mv(f, 'ctrl_debut')
    e.mv(f, 'fin', maj=True)
    e.cmd(f, 'couper', muet=False)
    e.ok('après Ctrl+X, le texte est au presse-papiers', e.presse_lire() == 'alpha un', repr(e.presse_lire()))


def K12():
    """presse-papiers : 8 192 caractères et 8 193"""
    e = Essai('K12')
    g = ['%02d' % i + 'k' * 98 for i in range(80)]             # 80 lignes de 100 : 8 079 caractères joints
    g.append('f' * (8192 - len('\n'.join(g)) - 1))
    assert len('\n'.join(g)) == 8192
    h = g[:-1] + [g[-1] + 'f']
    e.demarrer({'P.TXT': ME.octets_de(g), 'Q.TXT': ME.octets_de(h), 'R.TXT': b'ici\n'})
    f = e.ouvrir('P.TXT', g)
    e.cmd(f, 'tout')
    e.ok('la ligne d\'état montre le nombre de caractères choisis (8192)', re.search(ME.CHOISIS.format(n=8192), f.vu['msg']), f.vu['brut'])
    e.cmd(f, 'copier', muet=False)
    vu = e.presse_lire()
    e.ok('8 192 caractères copiés, exacts', vu == '\n'.join(g), 'longueur %d' % len(vu))
    r = e.ouvrir('R.TXT', ['ici'])
    e.cmd(r, 'coller', muet=False, attente=900)
    e.sauver(r)
    e.verifier_fichier('coller 8 192 caractères', 'R.TXT', ME.octets_de(r.ed.lignes))
    q = e.ouvrir('Q.TXT', h)
    e.presse_ecrire('AVANT')
    e.cmd(q, 'tout')
    if FAUTE == 'presse':
        ME.PRESSE_MAX = 8193
    e.cmd(q, 'copier', muet=False)
    e.ok('8 193 : rien n\'est copié', e.presse_lire() == 'AVANT', repr(e.presse_lire()[:30]))
    e.cmd(q, 'couper', muet=False)
    e.ok('8 193 : rien n\'est coupé, le presse-papiers non plus', e.presse_lire() == 'AVANT', repr(e.presse_lire()[:30]))
    e.sauver(q)
    e.verifier_fichier('après la coupe refusée', 'Q.TXT', ME.octets_de(h))


def K13():
    """ligne entière copiée sans sélection, presse-papiers changé ailleurs ; collages refusés"""
    e = Essai('K13')
    a = ['premiere', 'deuxieme', 'troisieme', 'quatrieme']
    b = ['x' * 200, 'court']
    e.demarrer({'L.TXT': ME.octets_de(a), 'M.TXT': ME.octets_de(b)})
    f = e.ouvrir('L.TXT', a)
    e.mv(f, 'droite', n=3)
    e.cmd(f, 'copier', muet=False)
    e.mv(f, 'bas', n=2)
    e.cmd(f, 'coller', muet=False)
    e.ok('la ligne entière se colle au-dessus de la ligne du curseur', f.ed.lignes[2] == 'premiere' and f.ed.lignes[3] == 'troisieme', f.ed.lignes)
    e.cmd(f, 'coller', muet=False)
    e.presse_ecrire('NEUF\n')
    e.mv(f, 'ctrl_debut')
    e.mv(f, 'droite', n=2)
    e.cmd(f, 'coller', muet=False)
    e.ok('presse-papiers changé ailleurs : collé AU CURSEUR', f.ed.lignes[:2] == ['prNEUF', 'emiere'], f.ed.lignes[:3])
    e.mv(f, 'ctrl_fin')
    e.mv(f, 'debut')
    e.mv(f, 'droite', n=4)
    e.cmd(f, 'couper', muet=False)                       # ligne entière, la dernière
    e.mv(f, 'ctrl_debut')
    e.cmd(f, 'coller', muet=False)
    e.mv(f, 'ctrl_debut')
    e.mv(f, 'droite', maj=True, n=2)
    e.cmd(f, 'copier')                                   # une sélection : plus une « ligne entière »
    e.mv(f, 'fin')
    e.cmd(f, 'coller', muet=False)
    e.sauver(f)
    e.verifier_fichier('collages', 'L.TXT', ME.octets_de(f.ed.lignes))
    g = e.ouvrir('M.TXT', b)
    e.presse_ecrire('y' * 56)
    e.cmd(g, 'coller', muet=False, msg='colle_255')
    e.presse_ecrire('ok\n' + 'z' * 256 + '\n')
    e.cmd(g, 'coller', muet=False, msg='colle_255')
    e.presse_ecrire('l\n' * 831)
    e.cmd(g, 'coller', muet=False, msg='colle_832')
    e.ok('refusés en entier : rien n\'a changé', g.ed.lignes == b and not g.ed.modif)
    e.presse_ecrire('y' * 55)
    e.cmd(g, 'coller', muet=False)
    e.presse_ecrire('l\n' * 830)
    e.cmd(g, 'coller', muet=False, attente=900)
    e.ok('255 caractères et 832 lignes juste : acceptés', len(g.ed.lignes) == 832, len(g.ed.lignes))
    e.sauver(g)
    e.verifier_fichier('832 lignes collées', 'M.TXT', ME.octets_de(g.ed.lignes))


def K14():
    """remplacer : o, n, t, Échap, texte qui contient le cherché, dépassement de 255 ; F3 et Maj+F3"""
    e = Essai('K14')
    a = ['ab ab ab', 'rien', 'xxabxx ab', 'AB ab', '', 'aaaa', 'fin ab']
    b = ['q q', 'q' + 'z' * 250 + ' q', 'q']
    e.demarrer({'R.TXT': ME.octets_de(a), 'S.TXT': ME.octets_de(b)})
    f = e.ouvrir('R.TXT', a)
    e.remplacer(f, 'ab', 'CD', 'onone', titre='o n o n puis Échap', muet=False)
    e.ok('2 remplacés', re.search(r'(?<!\d)2 remplac', f.vu['msg']), f.vu['msg'])
    e.remplacer(f, 'ab', 'abab', 'nt', titre='n puis t, le remplacement contient le cherché : pas de boucle', muet=False)
    e.remplacer(f, 'aa', 'a', 't', titre='« aa » dans « aaaa » : deux', muet=False)
    e.remplacer(f, 'xx', '', 't', titre='remplacer par rien', muet=False)
    e.remplacer(f, 'CD', 'e f', 'oo', titre='o o jusqu\'au bout', muet=False)
    e.remplacer(f, 'absent', 'x', '', titre='texte absent', muet=False)
    e.sauver(f)
    e.verifier_fichier('remplacements', 'R.TXT', ME.octets_de(f.ed.lignes))
    g = e.ouvrir('S.TXT', b)
    e.remplacer(g, 'q', 'WWWWW', 't', titre='dépasserait 255 : s\'arrête sur la ligne et le dit', muet=False)
    e.sauver(g)
    e.verifier_fichier('arrêt à 255', 'S.TXT', ME.octets_de(g.ed.lignes))
    # chercher vers le bas et vers le haut
    e.devant(f)
    e.mv(f, 'ctrl_debut')
    e.mv(f, 'bas')
    e.mv(f, 'fin', maj=True)
    e.k('f', ctrl=True)
    e.images(10)
    vu = e.etat(f, e.lire(f)[1])['brut']
    e.ok('Ctrl+F : la sélection (une ligne) est proposée', f.ed.lignes[1] in vu, vu)
    e.k('echap')
    e.images(10)
    f.vu = e.etat(f, e.lire(f)[1])
    e.verif(f, [ME.Issue(f.ed.cur, f.ed.anc), ME.Issue(f.ed.cur, None)], 'Échap referme l\'invite sans rien changer')
    e.mv(f, 'ctrl_debut')
    occ = f.ed.occurrences('ab')
    if len(occ) >= 3:
        e.k('f', ctrl=True)
        for c in 'ab':
            e.car_brut(c)
        e.k('entree')
        e.images(10)

        def aux(p, titre):
            iss = [ME.Issue((p[0], p[1] + d), anc) for d, anc in ((0, None), (2, None), (2, p), (0, (p[0], p[1] + 2)))]
            e.verif(f, iss, titre)
        debut = occ[1] if occ[0] == (0, 0) else occ[0]
        aux(debut, 'Ctrl+F « ab » : après le curseur')
        i = occ.index(debut)
        e.k('f3')
        aux(occ[i + 1], 'F3 : la suivante')
        e.k('f3', maj=True)
        aux(occ[i], 'Maj+F3 : vers le haut')
        e.k('f3', maj=True)
        aux(occ[i - 1], 'Maj+F3 encore (on repart de la fin s\'il le faut)')


def K15():
    """souris : clic, glisser, Maj+clic, double clic, défilement en glissant hors du texte"""
    e = Essai('K15')
    a = ['ligne %02d alpha_2 beta gamma' % i for i in range(100)]
    e.demarrer({'S.TXT': ME.octets_de(a)})
    f = e.ouvrir('S.TXT', a)
    e.clic(f, (3, 5))
    e.clic(f, (10, 70))
    e.clic(f, (6, 2), maj=True)
    e.ok('Maj+clic : sélection de (10, fin) à (6, 2)', f.ed.sel() == ((6, 2), (10, len(a[10]))), f.ed.sel())
    e.glisser(f, (2, 4), (5, 9))
    n = len(ME.morceau(a, (2, 4), (5, 9)))
    e.ok('nombre de caractères choisis (%d) dans la ligne d\'état' % n, re.search(ME.CHOISIS.format(n=n), f.vu['msg']), f.vu['brut'])
    e.glisser(f, (12, 15), (8, 0))
    e.car_brut('Z')
    e.g(f, 'taper remplace la sélection', f.ed.taper('Z'), muet=False)
    for col, mot in ((12, 'alpha_2'), (19, 'beta')):
        s = f.ed.lignes[2]
        i = s.find(mot)
        e.attendre_clic()
        e.vers(*e.point(f, (2, i + 2)))
        e.images(3)
        e.b.clic(1, 2)
        e.b.clic(1, 2)
        e.images(4)
        e.dernier_clic = e.n_images
        e.garer()
        e.verif(f, [ME.Issue((2, i + len(mot)), (2, i)), ME.Issue((2, i), (2, i + len(mot)))], 'double clic : le mot « %s »' % mot)
    e.mv(f, 'ctrl_debut')
    e.attendre_clic()
    e.vers(*e.point(f, (1, 3)))
    e.images(3)
    e.b.bouton(1)
    e.vers(f.x + 100, f.y + f.h + 40, 1)
    for _ in range(60):
        e.b.bouger(1 if _ % 2 else -1, 0, 1)
        e.images(2)
    e.b.bouton(0)
    e.images(10)
    e.garer()
    vu = e.etat(f, e.lire(f)[1])
    e.exiger('glisser sous la fenêtre : le texte défile et la sélection suit', vu['ligne'] and vu['ligne'] > 30, vu['brut'])
    p = (vu['ligne'] - 1, vu['col'] - 1)
    e.verif(f, [ME.Issue(p, (1, 3))], 'après le défilement vers le bas : écran exact')
    bas = f.top
    e.clic(f, (f.top + 20, 4))
    e.attendre_clic()
    a0 = (f.top + 10, 6)
    e.vers(*e.point(f, a0))
    e.images(3)
    e.b.bouton(1)
    e.vers(f.x + 100, f.y - 40, 1)
    for _ in range(60):
        e.b.bouger(1 if _ % 2 else -1, 0, 1)
        e.images(2)
    e.b.bouton(0)
    e.images(10)
    e.garer()
    vu = e.etat(f, e.lire(f)[1])
    p = (vu['ligne'] - 1, vu['col'] - 1)
    e.exiger('glisser au-dessus : le texte défile vers le haut', p[0] < bas, vu['brut'])
    e.verif(f, [ME.Issue(p, a0)], 'après le défilement vers le haut : écran exact')


C_DENSE = ['/* titre : int 12 "x" */', '#include "irx.h"', '#define N 0x1F  /* seize */', 'int main() {', '    char *s = "a\\"b /* pas un commentaire */";', "    int c = '\\'';",
           '    // int 42 "y"', '    if (c /*/ encore /*/ > 10) return sizeof(int);', '    x2 = y_3 + 3;   z = "//";', '    /* sur', '       int 7 "trois" lignes', '    */ while (0) continue;',
           '#  ifdef X', '#endif', '    "non fermee /* ', '    int apres = 5;', '}']


def K16():
    """couleurs du C, au pixel près : chaînes, échappements, commentaires, directives, nombres ; .H ; sélection sur les couleurs"""
    e = Essai('K16')
    d = dict(cal_fichiers())
    d.update({'D.C': ME.octets_de(C_DENSE), 'D.H': ME.octets_de(C_DENSE), 'D.TXT': ME.octets_de(C_DENSE)})
    e.demarrer(d)
    calibrer(e)
    if FAUTE == 'couleur':
        ME.MOTS.discard('while')
    f = e.ouvrir('D.C', C_DENSE)
    e.mv(f, 'ctrl_fin')
    e.mv(f, 'ctrl_debut')
    e.mv(f, 'bas', maj=True, n=6)
    e.ok('sélection sur du texte coloré : blanc sur bleu', True)
    for nom in ('D.H', 'D.TXT'):
        g = e.ouvrir(nom, C_DENSE)
        e.k('q', ctrl=True)
        e.exiger('fermeture', e.fermee(g))
        e.devant(f)


def _commentaires(e, f, r, n):
    for i in range(n):
        x = r.random()
        l = r.randrange(f.ed.n)
        if x < 0.3:                      # sauter
            q = r.choice(('ctrl_debut', 'ctrl_fin', 'pghaut', 'pgbas', 'pgbas', 'pgbas'))
            e.mv(f, q)
        elif x < 0.62:                   # ouvrir ou fermer un commentaire sur une ligne visible
            e.clic(f, (min(f.ed.n - 1, f.top + r.randrange(30)), r.randrange(0, 30)))
            if len(f.ed.lignes[f.ed.cur[0]]) < 200:
                e.taper(f, r.choice(('/*', '*/', '"', '/', '*', '//', '/* a */')))
        elif x < 0.74:
            e.cmd(f, 'ctrl_k')
        elif x < 0.82:
            e.cmd(f, 'coller')
        elif x < 0.90:
            e.cmd(f, r.choice(('retour', 'suppr')))
        elif x < 0.96:
            e.cmd(f, 'annuler')
        else:
            e.cmd(f, 'refaire')


def _long_c(r, n=800):
    return [r.choice(['int a%d = %d;' % (i, i), 'x = "s%d";' % i, '    y += 0x%X;' % i, 'if (a) return 0;', '', 'z(); /* ligne %d */' % i,
                      '/* debut %d' % i if r.random() < 0.15 else 'w%d();' % i, 'fin */ int q;' if r.random() < 0.15 else 'char c%d;' % i]) for i in range(n)]


def K17():
    """commentaires ouverts et fermés au hasard dans 800 lignes : couleurs justes après sauts, insertions, suppressions, annulations"""
    graine = (GRAINE if GRAINE is not None else 3500) + 17
    print('   NOTE  graine %d' % graine)
    r = random.Random(graine)
    e = Essai('K17')
    a = _long_c(r)
    d = dict(cal_fichiers())
    d['B.C'] = ME.octets_de(a)
    e.demarrer(d)
    calibrer(e)
    if FAUTE == 'commentaire':
        orig = ME.analyser_ligne
        ME.analyser_ligne = lambda g, s, dans: (orig(g, s, dans)[0], False)
    f = e.ouvrir('B.C', a)
    e.taper(f, '/*', muet=False)
    e.mv(f, 'ctrl_fin')
    e.ok('commentaire ouvert en ligne 1 : juste à la fin du fichier', True)
    e.mv(f, 'ctrl_debut')
    e.cmd(f, 'annuler', muet=False)
    e.mv(f, 'ctrl_fin')
    e.cmd(f, 'refaire', muet=False)
    e.mv(f, 'ctrl_fin')
    e.cmd(f, 'annuler', muet=False)
    for k in range(4):
        _commentaires(e, f, r, 45)
        e.mv(f, 'ctrl_fin')
        e.mv(f, 'pghaut', n=2)
        e.ok('%d gestes : couleurs au pixel près (%d lignes)' % ((k + 1) * 45, f.ed.n), True)
    e.sauver(f)
    e.verifier_fichier('après les commentaires', 'B.C', ME.octets_de(f.ed.lignes))


ASM = ['; commentaire "avec" 12', 'debut:  LI R1,0x1F   ; fin', '.asciz "a;b \\" c"  ; d', '    int if /* pas du C */', '#define 3', '', '        ADD R1,R2']


def K18():
    """couleurs : .S et .ASM, F8 (oui ou non), dans une ligne décalée"""
    e = Essai('K18')
    d = dict(cal_fichiers())
    long = ['int ' * 30 + '/* ' + 'z' * 60, 'y */ return 5;', '"' + 'a ' * 60 + '" 7']
    d.update({'P.S': ME.octets_de(ASM), 'P.ASM': ME.octets_de(ASM), 'LONG.C': ME.octets_de(long), 'D.C': ME.octets_de(C_DENSE)})
    e.demarrer(d)
    calibrer(e)
    for nom in ('P.S', 'P.ASM'):
        f = e.ouvrir(nom, ASM)
        e.mv(f, 'bas')
        e.taper(f, ';', muet=False)
        e.cmd(f, 'annuler', muet=False)
        e.k('q', ctrl=True)
        e.exiger('fermeture', e.fermee(f))
    f = e.ouvrir('LONG.C', long)
    e.mv(f, 'fin', muet=False)
    e.mv(f, 'bas', muet=False)
    e.mv(f, 'bas')
    e.mv(f, 'fin', muet=False)
    e.k('f8')
    f.couleurs = False
    e.verif(f, [f.ed.rien()], 'F8 : tout en noir')
    e.mv(f, 'ctrl_debut', muet=False)
    e.taper(f, '/*', muet=False)
    e.k('f8')
    f.couleurs = True
    e.verif(f, [f.ed.rien()], 'F8 encore : les couleurs reviennent, justes')


def K19():
    """délai d'une touche sur 800 lignes, Lune ouverte : visible à l'image suivante ou à celle d'après"""
    r = random.Random(19)
    e = Essai('K19')
    a = _long_c(r)
    a[0] = 'int debut;'
    d = dict(cal_fichiers())
    d['B.C'] = ME.octets_de(a)
    e.demarrer(d, apps=('LUNE.IRX',))
    calibrer(e)
    e.lancer('LUNE.IRX')
    e.images(120)
    f = e.ouvrir('B.C', a)

    def delai(prep, mods, hid, titre):
        iss = prep()
        att = []
        for i in iss:
            L = e._texte_de(f.ed, i)
            att.append(ME.dessin(f.ed.nom, L, i.cur, i.anc, f.top, f.hs, f.w, f.h))
        cpu = e.b.cpu
        for m in mods:
            cpu.touche(m, True)
        e.images(2)
        cpu.touche(hid, True)
        n, ligne = 0, None
        rangees = [2 + 16 * (i.cur[0] - f.top) for i in iss]
        while n < 30:
            e.images(1)
            n += 1
            z = e.lire(f)[1][:f.h - 16]
            if ligne is None and any(not ((x != z) & m)[y:y + 16].any() for (x, m), y in zip(att, rangees)):
                ligne = n
            if any(not ((x != z) & m).any() for x, m in att):
                break
        entiers.append(n)
        cpu.touche(hid, False)
        for m in mods:
            cpu.touche(m, False)
        e.images(4)
        e.verif(f, iss, titre, muet=True)
        return ligne or n
    mesures, entiers = {}, []

    def serie(nom, n, faire, au_plus=2):
        del entiers[:]
        mesures[nom] = [faire(i) for i in range(n)]
        v = mesures[nom]
        e.ok('%s : %d essais, images avant que la ligne du curseur soit juste : %s (%d au plus)' % (nom, n, v, au_plus), max(v) <= au_plus, max(v))
        e.note('%s : images avant que TOUTE la fenêtre soit juste (dernière touche comprise) : %s' % (nom, entiers))
    serie('frappe au début', 8, lambda i: delai(lambda: f.ed.taper('a'), (), BA.hid_lettre('a'), 'a'))
    serie('ouvrir et fermer un commentaire', 3, lambda i: (e.mv(f, 'debut'), delai(lambda: f.ed.taper('/'), (MAJ,), BA.hid_caractere('/')[0], '/'),
                                                          delai(lambda: f.ed.taper('*'), (), BA.hid_caractere('*')[0], '*'),
                                                          delai(lambda: f.ed.retour(), (), HID['retour'], 'retour'))[2])
    e.mv(f, 'fin')
    serie('Entrée en ligne 1', 4, lambda i: delai(lambda: f.ed.entree(), (), HID['entree'], 'entrée'), au_plus=4)
    e.mv(f, 'ctrl_fin')
    serie('frappe à la fin du texte', 8, lambda i: delai(lambda: f.ed.taper('b'), (), BA.hid_lettre('b'), 'b'))


def _taille(e, f, w, h, titre):
    """Tire le coin bas droit : zone utile demandée w x h (w, h : ce que le contrat doit donner)."""
    W, H = (f.w + 11) & ~1, f.h + 27
    gx, gy = f.x - 5 + W - 7, f.y - 22 + H - 7
    e.attendre_clic()
    e.vers(gx, gy)
    e.images(4)
    e.b.bouton(1)
    e.vers(gx + w[0] - f.w, gy + w[1] - f.h, 1)
    e.images(4)
    e.b.bouton(0)
    e.garer()                                    # le pointeur est sur le coin : il cacherait le cadre
    f.w, f.h = h
    for _ in range(150):
        e.images(3)
        if anneau(e.ecran(), f.x, f.y, f.w, f.h):
            break
    e.exiger('%s : zone utile de %d x %d' % (titre, f.w, f.h), anneau(e.ecran(), f.x, f.y, f.w, f.h))
    e.images(6)


def K20():
    """la fenêtre s'étire : agrandir, réduire, au moins 328 x 132"""
    e = Essai('K20')
    a = ['%02d ' % i + 'abcdefghij' * (i % 9) for i in range(80)]
    d = dict(cal_fichiers())
    d['T.C'] = ME.octets_de(a)
    e.demarrer(d)
    calibrer(e)
    f = e.ouvrir('T.C', a)

    def voir(titre):
        cols = ME.colonnes_rangees(f.w, f.h)[0]
        for q in ('ctrl_debut', 'bas', 'bas', 'fin', 'ctrl_fin', 'pghaut', 'fin', 'debut'):
            if q.startswith('pg'):
                continue
            e.mv(f, q)
        e.taper(f, 'int %d' % cols)
        e.ok('%s : texte, curseur et ligne d\'état justes (%d colonnes x %d lignes)' % ((titre,) + ME.colonnes_rangees(f.w, f.h)), True)
    _taille(e, f, (808, 596), (808, 596), 'agrandie')
    voir('agrandie')
    _taille(e, f, (488, 308), (488, 308), 'réduite')
    voir('réduite')
    _taille(e, f, (100, 40), (328, 132), 'réduite au-delà du minimum')
    voir('minimum')
    e.ok('au minimum, la ligne d\'état montre la ligne du curseur', re.search(r'\d+', e.etat(f, e.lire(f)[1])['brut']), e.etat(f, e.lire(f)[1])['brut'])
    _taille(e, f, (648, 500), (648, 500), 'revenue')
    voir('revenue à 648 x 500')


def K21():
    """F1 : la liste des touches ; une touche la referme sans rien taper"""
    e = Essai('K21')
    e.demarrer({'F.TXT': b'texte\nsecond\n'})
    f = e.ouvrir('F.TXT', ['texte', 'second'])
    for t, nom in ((('a', False), 'a'), (('echap', False), 'Échap')):
        e.k('f1')
        e.images(30)
        z = e.lire(f)[1]
        lu = '\n'.join(M8.ocr_texte(np.where(z == 0xFFFF, 0xFFFF, 0).astype(z.dtype))[0])
        e.ok('F1 ouvre l\'aide dans la même fenêtre', len(anneaux(e.ecran())) == 1 and 'Ctrl' in lu, lu[:300])
        manque = [x for x in ('Ctrl+S', 'Ctrl+Q', 'Ctrl+Z', 'Ctrl+Y', 'Ctrl+X', 'Ctrl+C', 'Ctrl+V', 'Ctrl+A', 'Ctrl+F', 'Ctrl+R', 'Ctrl+G', 'Ctrl+K', 'F3', 'F5', 'F8', 'Tab')
                  if x.lower() not in lu.lower()]
        if manque:
            e.note('l\'aide ne nomme pas (sous cette forme) : %s' % ', '.join(manque))
        e.k(t[0])
        e.images(10)
        e.verif(f, [f.ed.rien()], 'la touche %s referme l\'aide, sans rien changer au texte' % nom)


def K22():
    """F5 puis F4 : la ligne de l'erreur, puis de l'erreur suivante s'il y en a plusieurs"""
    src = ['int f() {', '    return 0;', '}', 'int main() {', '    int a;', '    a = inconnu1;', '    f();', '    a = inconnu2;', '    return a;', '}']
    e = Essai('K22')
    tmp = tempfile.mkdtemp()
    p = os.path.join(tmp, 'E.C')
    with open(p, 'wb') as fh:
        fh.write(ME.octets_de(src))
    cc = subprocess.run([os.path.join(IRCH, 'build', 'cc.mac'), p, '-o', os.path.join(tmp, 'E.s')], capture_output=True, text=True, cwd=tmp)
    attendues = []
    for m in re.finditer(r'E\.C:(\d+)', cc.stdout + cc.stderr):
        if int(m.group(1)) not in attendues:
            attendues.append(int(m.group(1)))
    print('   NOTE  cc du Mac écrit des erreurs aux lignes %s' % attendues)
    e.demarrer({'E.C': ME.octets_de(src)}, sdk=True)
    f = e.ouvrir('E.C', src, titre=None)
    e.verif(f, [f.ed.rien()], 'E.C ouvert', attente=600)
    e.k('f5')
    e.exiger('cc trouve une erreur', attendues, cc.stdout + cc.stderr)

    def ligne(l, titre):
        e.verif(f, [ME.Issue((l - 1, c), None) for c in range(len(src[l - 1]) + 1)], titre, attente=3000)
    f.ed.enregistre()
    ligne(attendues[0], 'F5 : le curseur va à la ligne %d' % attendues[0])
    e.ok('la ligne d\'état montre l\'erreur', 'E.C:%d' % attendues[0] in f.vu['msg'].upper().replace('E.C', 'E.C'), f.vu['msg'])
    if len(attendues) > 1:
        e.k('f4')
        ligne(attendues[1], 'F4 : la ligne %d, erreur suivante' % attendues[1])
    else:
        e.note('cc n\'écrit qu\'une erreur par compilation : F4 vers une SECONDE erreur ne peut pas être essayé')
        e.mv(f, 'ctrl_debut')
        e.k('f4')
        e.images(10)
        e.verif(f, [f.ed.rien()] + [ME.Issue((attendues[0] - 1, c), None) for c in range(20)], 'F4 avec une seule erreur : y revient, ou ne fait rien')
    e.mv(f, 'ctrl_debut')
    e.taper(f, 'x', muet=False)
    e.cmd(f, 'annuler', muet=False)


def K23():
    """arrêt du système avec un texte modifié : question, Échap, o ; et après une annulation, rien à demander"""
    e = Essai('K23')
    e.demarrer({'A.TXT': b'un\n'})
    f = e.ouvrir('A.TXT', ['un'])

    def arreter():
        e.ordre(4)
        e.images(120)

    def question(titre):
        z = e.lire(f)[1]
        vu = e.etat(f, z)['brut']
        return e.ok(titre, 'Enregistrer ?' in vu, vu)

    def eteint():
        img = e.ecran()
        bande = img[300:420]
        return not anneaux(img) and bool(E.trouver_texte(bande, 'Irchystem est arr\xeat\xe9.', gras=False) or E.trouver_texte(bande, 'Irchystem est arr\xeat\xe9.', gras=True))
    e.taper(f, 'X', muet=False)
    arreter()
    question('texte modifié : l\'arrêt attend et l\'éditeur demande')
    e.k('echap')
    e.images(120)
    e.verif(f, [f.ed.rien()], 'Échap : l\'arrêt est annulé, on revient au texte')
    e.cmd(f, 'annuler', muet=False)
    e.cmd(f, 'refaire', muet=False)
    arreter()
    question('après annuler puis refaire, le texte est encore à enregistrer')
    e.k('echap')
    e.images(30)
    arreter()
    question('la question revient à l\'arrêt suivant')
    e.k('o')
    for _ in range(100):
        e.images(6)
        if eteint():
            break
    e.ok('« o » : écran « Irchystem est arrêté. »', eteint())
    e.verifier_fichier('arrêt avec « o »', 'A.TXT', b'Xun\n')
    e.fens = []
    e.demarrer({'A.TXT': b'un\n'})
    f = e.ouvrir('A.TXT', ['un'])
    e.taper(f, 'X', muet=False)
    e.cmd(f, 'annuler', muet=False)
    arreter()
    for _ in range(60):
        if eteint():
            break
        e.images(6)
    e.ok('revenu à l\'état enregistré par Ctrl+Z : l\'arrêt ne demande rien', eteint())


def K24():
    """carte pleine à l'enregistrement : erreur dite, texte gardé, l'ancien fichier reste entier"""
    a = ['%03d ' % i + 'v' * 100 for i in range(120)]             # environ 12 Ko
    e = Essai('K24')
    e.demarrer({'PL.TXT': ME.octets_de(a)}, size_mb=40, spc=1, libre=4)
    f = e.ouvrir('PL.TXT', a)
    e.taper(f, 'n', muet=False)
    f.ed._rompre('mou')
    e.k('s', ctrl=True)
    e.g(f, 'Ctrl+S : « erreur : carte pleine », « * » reste', [f.ed.rien('carte_pleine')], muet=False, attente=1500)
    e.verifier_fichier('carte pleine', 'PL.TXT', ME.octets_de(a))
    e.taper(f, 'm', muet=False)
    e.cmd(f, 'annuler', muet=False)
    e.k('q', ctrl=True)
    e.images(20)
    e.ok('Ctrl+Q : la question est posée', 'Enregistrer ?' in e.etat(f, e.lire(f)[1])['brut'], e.etat(f, e.lire(f)[1])['brut'])
    e.k('o')
    e.images(200)
    e.ok('« o » sur carte pleine : l\'éditeur reste ouvert', anneau(e.ecran(), f.x, f.y, f.w, f.h))
    e.verifier_fichier('après « o »', 'PL.TXT', ME.octets_de(a))


def K25():
    """une touche tenue se répète (rapport 05 §6, fonction 69) : au bout de 0,4 s, 30 fois par seconde, et s'arrête au lâcher"""
    e = Essai('K25')
    e.demarrer({'T.TXT': b'a' * 200 + b'\r\n' + b'b\r\n' * 60, 'U.TXT': b'0123456789\r\n'})
    f = e.ouvrir('T.TXT', octets=b'a' * 200 + b'\r\n' + b'b\r\n' * 60, titre=None)
    cpu = e.b.cpu

    def place():
        t = str(e.etat(f, e.lire(f)[1]))
        m = re.search(r'ligne (\d+)/(\d+)\s+col (\d+)', t)
        e.exiger('la ligne d\'état se lit', m, t)
        return int(m.group(1)), int(m.group(2)), int(m.group(3))

    def tenir(hid, n, mods=()):
        for m in mods:
            cpu.touche(m, True)
        cpu.touche(hid, True)
        e.images(n)
        cpu.touche(hid, False)
        for m in mods:
            cpu.touche(m, False)
        e.images(4)

    def debut():
        e.k('debut')
        e.images(4)
    for n, att in ((10, 1), (20, 1), (60, 19), (120, 49)):
        debut()
        tenir(HID['droite'], n)
        c = place()[2] - 1
        e.ok('→ tenue %d images : %d pas attendus, à 2 près (exactement 1 avant 0,4 s)' % (n, att), c == 1 if att == 1 else abs(c - att) <= 2, c)
        e.images(30)
        e.ok('lâchée : le curseur ne bouge plus', place()[2] - 1 == c, place())
    debut()
    tenir(HID['bas'], 60)
    l = place()[0] - 1
    e.ok('↓ tenue une seconde : 19 lignes, à 2 près', abs(l - 19) <= 2, l)
    tenir(HID['haut'], 120)
    e.ok('↑ tenue : la première ligne, et rien de plus', place()[0] == 1, place())
    debut()
    cpu.touche(HID['droite'], True)
    e.images(40)
    cpu.touche(HID['gauche'], True)                   # une autre touche par-dessus : c'est elle qui se répète
    e.images(120)
    e.ok('← appuyée pendant → : retour au début', place()[2] == 1, place())
    cpu.touche(HID['gauche'], False)
    e.images(60)
    e.ok('← lâchée, → encore tenue : plus rien (seule la dernière se répète)', place()[2] == 1, place())
    cpu.touche(HID['droite'], False)
    e.images(4)
    n0 = place()[1]
    tenir(HID['entree'], 60)
    e.ok('Entrée tenue : une seule ligne', place()[1] == n0 + 1, place())
    for _ in range(3):                                # trois actions séparées de plus : un Ctrl+Z répété en annulerait plusieurs
        e.k('bas')
        e.k('entree')
    e.images(6)
    tenir(BA.hid_lettre('z'), 60, (CTRL,))
    e.ok('Ctrl+Z tenu : une seule annulation', place()[1] == n0 + 3, place())
    for _ in range(3):
        e.k('z', ctrl=True)
    e.images(6)
    e.ok('les trois autres : le texte de départ', place()[1] == n0, place())
    debut()
    tenir(BA.hid_lettre('x'), 60)
    c = place()[2] - 1
    e.ok('une lettre tenue une seconde : 19 lettres, à 2 près', abs(c - 19) <= 2, c)
    tenir(HID['retour'], 120)
    e.ok('Retour arrière tenu : elles partent', place()[2] == 1, place())
    # une autre fenêtre prend le clavier pendant que la touche est tenue
    debut()
    g = None
    cpu.touche(HID['droite'], True)
    e.images(40)
    g = e.ouvrir('U.TXT', ['0123456789'], titre=None)
    e.images(60)
    e.ok('la nouvelle fenêtre ne reçoit rien de la touche tenue pour l\'autre', re.search(r'col 1\b', str(e.etat(g, e.lire(g)[1]))), e.etat(g, e.lire(g)[1]))
    cpu.touche(HID['droite'], False)


def K26():
    """le curseur dans une question (rapport 34 §9) : ← Début Fin Suppr et insertion, pour « Aller à la ligne » et « Chercher »"""
    a = ['ligne %02d' % i for i in range(1, 41)]
    e = Essai('K26')
    e.demarrer({'C.TXT': ME.octets_de(a)})
    f = e.ouvrir('C.TXT', a)
    brut = lambda: e.etat(f, e.lire(f)[1])['brut']
    e.k('g', ctrl=True)
    e.car_brut('3')
    e.k('debut')
    e.car_brut('1')
    e.k('fin')
    e.images(10)
    e.ok('« 3 », Début, « 1 » : la question montre 13', 'la ligne : 13' in brut(), brut())
    e.k('entree')
    e.images(10)
    e.ok('Entrée : ligne 13', 'ligne 13/' in brut(), brut())
    e.k('f', ctrl=True)
    for c in 'xac':
        e.car_brut(c)
    e.k('gauche')
    e.car_brut('b')
    e.k('debut')
    e.k('suppr')
    e.k('fin')
    e.images(10)
    e.ok('Chercher : « xac », ← b, Début, Suppr : abc', 'Chercher : abc' in brut(), brut())
    e.k('echap')


SCENARIOS = [K01, K02, K03, K04, K05a, K05b, K05c, K05d, K05e, K05f, K05g, K05h, K09, K10, K11, K12, K13, K14, K15, K16, K17, K18, K19, K20, K21, K22, K23, K24, K25, K26]


# ======================================================================================================
def ancien_editeur():
    """Un essai très court : l'éditeur sait-il annuler ? Rend la liste de ce qui manque (vide : c'est le nouvel éditeur)."""
    e = Essai('K00')
    manque = []
    try:
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            e.demarrer({'A.TXT': b'abc\n', 'B.TXT': b'x\n' * 500})
            f = e.ouvrir('A.TXT', ['abc'], titre=None)
            e.images(30)
            avant = e.lire(f)[1][:40].copy()
            e.car_brut('z')
            e.images(8)
            e.k('z', ctrl=True)
            e.images(15)
            if not np.array_equal(avant, e.lire(f)[1][:40]):
                manque.append('annuler (Ctrl+Z, rapport 35 §2)')
            e.k('a', ctrl=True)
            e.images(10)
            if not (e.lire(f)[1][2:18] == ME.BLEU).any():
                manque.append('la sélection (Ctrl+A, rapport 35 §3)')
    except Abandon as ex:
        manque.append('impossible de sonder l\'éditeur : %s' % ex)
    finally:
        if e.img and os.path.exists(e.img):
            os.remove(e.img)
        CREES.remove(e)
    return manque


def main():
    global NOYAU, APPS, GRAINE, FAUTE, GESTES
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau')
    ap.add_argument('--apps')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--graine', type=int)
    ap.add_argument('--gestes', type=int, default=GESTES, help='gestes par scénario au hasard')
    ap.add_argument('--faute', choices=('retrait', 'annuler', 'colle', 'etoile', 'couleur', 'commentaire', 'remplacer', 'presse', 'octet'))
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        for s in SCENARIOS:
            print('%-6s %s' % (s.__name__, (s.__doc__ or '').split('\n')[0]))
        return 0
    if not a.noyau or not a.apps:
        ap.error('--noyau et --apps sont nécessaires')
    NOYAU, APPS, GRAINE, FAUTE, GESTES = os.path.abspath(a.noyau), os.path.abspath(a.apps), a.graine, a.faute, a.gestes
    if not os.path.exists(os.path.join(APPS, 'EDIT.IRX')) or not os.path.exists(NOYAU):
        print('ECHEC EDIT.IRX ou le noyau est absent (sh os/faire.sh) ; aucun scénario n\'est lancé.')
        return 1
    fausser()
    choisis = [s for s in SCENARIOS if not a.noms or any(s.__name__.startswith(n) for n in a.noms)]
    if not choisis:
        print('aucun scénario ne correspond')
        return 1
    manque = ancien_editeur()
    if manque:
        print('ECHEC il manque des fonctions à cet EDIT.IRX (c\'est l\'ancien éditeur ?) : %s ; aucun scénario n\'est lancé.' % ' ; '.join(manque))
        return 1
    rates = 0
    for s in choisis:
        print('== %s' % s.__name__, flush=True)
        t0 = time.time()
        del CREES[:]
        try:
            s()
        except Abandon as ex:
            if not CREES[-1].res or CREES[-1].res[-1]:
                CREES[-1].ok('scénario abandonné', False, ex)
        except Exception:      # noqa: BLE001
            print('   ECHEC exception : %s' % traceback.format_exc()[-1500:], flush=True)
            if CREES:
                CREES[-1].photo()
            rates += 1
        for e in CREES:
            e.fin()
            rates += not all(e.res) or not e.res
        print('== %s : %.0f s' % (s.__name__, time.time() - t0), flush=True)
    return 1 if rates else 0


def fausser():
    """--faute : le modèle est faussé exprès."""
    if FAUTE == 'retrait':
        def entree(self):
            out = vraie_entree(self)
            for i in out:
                nature, L, q, a = i.etapes[-1]
                if L[q[0] - 1].endswith('{'):
                    L = L[:q[0]] + [L[q[0]][4:]] + L[q[0] + 1:]
                    q = (q[0], q[1] - 4)
                    i.etapes[-1], i.cur = (nature, L, q, a), q
            return out
        vraie_entree, ME.Ed.entree = ME.Ed.entree, entree
    elif FAUTE == 'annuler':
        ME.GROUPE = 39
    elif FAUTE == 'colle':
        def coller(self):
            t = self.presse.texte
            self.presse.texte = t + t
            try:
                return vrai_c(self)
            finally:
                self.presse.texte = t
        vrai_c, ME.Ed.coller = ME.Ed.coller, coller
    elif FAUTE == 'etoile':
        ME.Ed.modif_a = lambda self, pos: pos > 0
    elif FAUTE == 'remplacer':
        vrai_r = ME.Ed.remplacer
        ME.Ed.remplacer = lambda self, m, p, rep: vrai_r(self, m, p, rep.replace('n', 'o'))


if __name__ == '__main__':
    sys.exit(main())
