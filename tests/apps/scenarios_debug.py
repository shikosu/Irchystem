#!/usr/bin/env python3
"""scenarios_debug.py : le débogueur DEBUG.IRX (rapport 38), écrit d'après le CONTRAT (§3 à §6) et la disposition de la fenêtre donnée par l'auteur, sans lire
le programme.

    python3 scenarios_debug.py --noyau /chemin/IRCHYS.IMX --apps /chemin/build/os [--liste] [--graine N] [--faute NOM] [B01 B02 ...]

Le banc ne lit que l'ÉCRAN (les textes de la fenêtre sont relus glyphe par glyphe avec la police), la liste des fenêtres, la mémoire (par un programme pilote,
PILOTE.IRX) et la CARTE. Les programmes à déboguer sont ceux du banc, compilés par build/ccg.mac et build/asg.mac (B11 vérifie que « ccd » sur l'IM-1 donne les
mêmes octets). Les attentes viennent de traces écrites à la main et d'un petit interpréteur (classe Prog) des programmes tirés au hasard.

--faute NOM fausse exprès les ATTENTES, pour prouver que le banc voit les écarts : « ligne » (la trace du pas à pas attend une ligne de plus), « valeur » (le
petit interpréteur ajoute 1 de trop), « passage » (« au bout de N » décalé d'un passage), « faute » (un autre numéro de ligne pour les fautes du §4), « code »
(code de retour de 1 de trop), « ecran » (un pixel de la référence sans débogueur est changé), « octet » (le fichier de ccd attendu a un octet de plus)."""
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

IRCH = E.IRCH
SORTIE = os.path.join(ICI, 'sortie')
GEN = os.path.join(ICI, 'gen')
NOYAU = APPS = None
GRAINE = FAUTE = None
CREES = []

HID = dict(entree=0x28, echap=0x29, retour=0x2A, espace=0x2C, f2=0x3B, f5=0x3E, f6=0x3F, f7=0x40, f9=0x42, f10=0x43, f11=0x44,
           pghaut=0x4B, suppr=0x4C, pgbas=0x4E, droite=0x4F, gauche=0x50, bas=0x51, haut=0x52)
CTRL, MAJ, ALTGR = 0xE0, 0xE1, 0xE6
NOIR, BLANC, GRIS, SOMBRE, BLEU = 0, 0xFFFF, 0xCE79, 0x6B6D, 0x29FB
ROUGE, ORANGE, JAUNE, PALE = 0xD000, 0xFC00, 0xFFEC, 0xE73C


class Abandon(Exception):
    """La suite du scénario n'a plus de sens."""


# ======================================================================================================
#  La police : relire un texte à l'écran
# ======================================================================================================
_GLYPHES = None


def glyphes():
    global _GLYPHES
    if _GLYPHES is None:
        p = E.gm.load_font(os.path.join(E.B.IM1, 'font_ref.hex'))
        g = {}
        for c in list(range(32, 127)) + list(range(160, 256)):
            m = np.zeros((16, 8), bool)
            for l in range(16):
                for b in range(8):
                    m[l, b] = bool(p[c * 16 + l] >> (7 - b) & 1)
            g.setdefault(m.tobytes(), chr(c))
        _GLYPHES = g
    return _GLYPHES


def lire_bouton(z, x, n):
    """(texte, encre) d'un bouton de la barre : seuls les pixels noirs ou sombres comptent (le relief clair passe dans la case)."""
    g, out, encre = glyphes(), [], None
    for k in range(n):
        c = z[2:18, x + 8 * k:x + 8 * k + 8]
        m = (c == NOIR) | (c == SOMBRE)
        out.append(g.get(m.tobytes(), '\ufffd') if m.any() else ' ')
        if m.any() and encre is None:
            encre = int(c[m][0])
    return ''.join(out).rstrip(), encre


def lire_texte(z, x, y, n):
    """(texte, encre, fond) des n caractères en (x, y) de la zone z. Une case de deux couleurs : l'une est le fond."""
    g = glyphes()
    out, encre, fond = [], None, None
    for k in range(n):
        c = z[y:y + 16, x + 8 * k:x + 8 * k + 8]
        if c.shape != (16, 8):
            break
        v = [int(a) for a in np.unique(c)]
        if len(v) == 1:
            out.append(' ')
            if fond is None:
                fond = v[0]
            continue
        v.sort(key=lambda a: -int((c == a).sum()))
        for bg in v[:2]:
            ch = g.get((c != bg).tobytes())
            if ch is not None:
                out.append(ch)
                fg = v[1] if bg == v[0] else v[0]
                if encre is None:
                    encre, fond = fg, bg
                break
        else:
            out.append('�')
    return ''.join(out).rstrip(), encre, fond


# ======================================================================================================
#  Le programme pilote
# ======================================================================================================
PILOTE = r'''
#include "irx.h"
#include "plus.h"
int nom[64];
char cn[64], cl[64], tc[64];
int t[256];
int fen[128];
void pc(int c) { while (!(*(unsigned *)0xF040 & 2)) ; *(unsigned *)0xF041 = c; }
void pn(int n) { if (n >= 10) pn(n / 10); pc('0' + n % 10); }
void chaine(int b, int adr, char *s) {
    int i;
    lire_banque_(b, adr, nom, 64);
    for (i = 0; i < 63 && nom[i]; i++) s[i] = nom[i];
    s[i] = 0;
}
int main() {
    struct evt e; int f, b0, b1, o, n, i, k, r, p, enfant, nsortie, code, etat[6];
    b0 = banque(0); b1 = banque(1); enfant = -1; nsortie = 0;
    for (i = 0; i < 8; i++) t[i] = 0;
    ecrire_banque(b0, 0, t, 8);
    f = fenetre("P", 60, 16); placer(f, 1180, 670); images(f, 1);
    pc('@'); pn(b0); pc(' '); pn(b1); pc(10);
    while (1) {
        evenement(f, &e);
        if (e.type == FERMER) return 0;
        if (e.type != IMAGE) continue;
        if (enfant >= 0) {
            k = lire_enfant(enfant, tc, 64);
            if (k > 0) {
                for (i = 0; i < k; i++) t[i] = tc[i];
                if (nsortie < 6000) ecrire_banque(b1, 1000 + nsortie, t, k);
                nsortie += k;
                t[0] = nsortie; ecrire_banque(b0, 3, t, 1);
            } else if (fin_enfant(enfant, &code) == 1) {
                t[0] = 1; t[1] = code; ecrire_banque(b0, 4, t, 2); enfant = -1;
            }
        }
        lire_banque_(b0, 0, t, 3);
        o = t[0]; n = t[1]; k = t[2];
        if (o == 0) continue;
        r = 0;
        if (o == 1) {
            chaine(b0, 16, cn); chaine(b0, 80, cl);
            r = lancer_avec(cn, cl, k);
            if (k == 1 && r >= 0) { enfant = r; nsortie = 0; t[0] = 0; t[1] = 0; t[2] = 0; ecrire_banque(b0, 3, t, 3); }
        }
        if (o == 2) { r = fenetres(fen, 20); ecrire_banque(b1, 0, fen, 120); }
        if (o == 3) r = terminer(n, k);
        if (o == 4) { r = memoire_libre(fen, 5); ecrire_banque(b1, 200, fen, 5); }
        if (o == 5) {
            for (p = 0; p < 16; p++) {
                for (i = 0; i < 16; i++) tc[i] = 0;
                fen[0] = info_place(p, tc, etat);
                fen[1] = etat[4];
                for (i = 0; i < 14; i++) fen[2 + i] = tc[i];
                ecrire_banque(b1, 300 + p * 16, fen, 16);
            }
        }
        if (o == 6) { chaine(b0, 16, cn); r = vers_enfant(enfant, cn, n); }
        t[0] = 0; t[1] = n; t[2] = r;
        ecrire_banque(b0, 0, t, 3);
    }
}
'''


def compiler_pilote():
    os.makedirs(GEN, exist_ok=True)
    pre = os.path.join(GEN, 'PILDB_%d' % os.getpid())
    src = '#include "irx.h"\n#include "plus.h"\n#include "banques.h"\n' + PILOTE.replace('#include "irx.h"\n#include "plus.h"\n', '').replace('lire_banque_', 'lire_banque')
    with open(pre + '.c', 'w') as fh:
        fh.write(src)
    lib = os.path.join(IRCH, 'lib')
    for cmd in ([os.path.join(IRCH, 'build', 'cc.mac'), '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(lib, 'irx0.s'), '-I', lib, pre + '.c'],
                [os.path.join(IRCH, 'build', 'as.mac'), '-I', lib, pre + '.s', pre + '.IRX']):
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=IRCH)
        if r.returncode:
            raise RuntimeError('le pilote ne se compile pas : %s%s' % (r.stdout, r.stderr))
    data = open(pre + '.IRX', 'rb').read()
    for ext in ('.c', '.s', '.IRX', '.sym'):
        if os.path.exists(pre + ext):
            os.remove(pre + ext)
    return data


# ======================================================================================================
#  Compiler un programme à déboguer (comme ccd)
# ======================================================================================================
_CACHE = {}


def compiler(nom, source, fichiers=(), inclure=()):
    """{'NOM.IRX':…, 'NOM.SYM':…, 'NOM.C':…} ; fichiers : {nom: texte} d'autres sources. Rend aussi une erreur de compilation."""
    cle = (nom, source, tuple(sorted(dict(fichiers).items())), tuple(inclure))
    if cle in _CACHE:
        return dict(_CACHE[cle])
    d = tempfile.mkdtemp(prefix='dbg_')
    lib = os.path.join(IRCH, 'lib')
    tous = dict(fichiers)
    tous[nom + '.C'] = source
    for n, s in tous.items():
        with open(os.path.join(d, n), 'w', encoding='latin-1') as fh:
            fh.write(s)
    inc = []
    for x in (lib,) + tuple(inclure):
        inc += ['-I', x]
    for cmd in ([os.path.join(IRCH, 'build', 'ccg.mac'), '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(lib, 'irx0.s')] + inc + ['-o', nom + '.S', nom + '.C'],
                [os.path.join(IRCH, 'build', 'asg.mac'), '-I', lib, nom + '.S', nom + '.IRX']):
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=d)
        if r.returncode:
            raise RuntimeError('%s ne se compile pas : %s%s' % (nom, r.stdout, r.stderr))
    out = {}
    for ext in ('.IRX', '.SYM'):
        out[nom + ext] = open(os.path.join(d, nom + ext), 'rb').read()
    for n, s in tous.items():
        out[n] = s.encode('latin-1')
    subprocess.run(['rm', '-rf', d])
    _CACHE[cle] = out
    return dict(out)


def lignes_de(source):
    """{repère: numéro de ligne} : une ligne finie par « //@nom » porte le repère « nom »."""
    r = {}
    for k, l in enumerate(source.split('\n'), 1):
        for m in re.findall(r'@(\w+)', l.partition('//')[2]):
            r[m] = k
    return r


# ======================================================================================================
#  Un essai : une carte, un démarrage
# ======================================================================================================
class Essai:
    def __init__(self, nom):
        CREES.append(self)
        self.nom, self.res, self.t0 = nom, [], time.time()
        self.b = self.img = None
        self.p = (640, 360)
        self.zx = self.zy = 0
        self.w, self.h = 816, 544
        self.place = None
        self.notes = set()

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
        if texte not in self.notes:
            self.notes.add(texte)
            print('   NOTE  ' + texte, flush=True)

    def photo(self):
        if not self.b:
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
    def demarrer(self, fichiers=(), apps=(), dossiers=(), sdk=False):
        """fichiers : {chemin 8.3 : octets} ; apps : autres fichiers de --apps ; sdk : de quoi compiler sur l'IM-1."""
        def lire(p):
            with open(p, 'rb') as fh:
                return fh.read()
        ent = [('f', 'IRCHYS.IMX', lire(NOYAU)), ('f', 'DEMARRE.TXT', b'PILOTE.IRX\r\n'), ('f', 'PILOTE.IRX', compiler_pilote()),
               ('f', 'DEBUG.IRX', lire(os.path.join(APPS, 'DEBUG.IRX'))), ('f', 'DEBUG.BK2', lire(os.path.join(APPS, 'DEBUG.BK2')))]
        ent += [('d', 'BIN')] if any(a.startswith('BIN/') for a in apps) or sdk else []
        if sdk:
            lib = os.path.join(IRCH, 'lib')
            for n in sorted(os.listdir(lib)):
                if len(n.split('.')[0]) <= 8:
                    ent.append(('f', n.upper(), lire(os.path.join(lib, n))))
            for n, s in (('CC.IMX', 'cc_im1'), ('AS.IMX', 'as_im1'), ('CCG.IMX', 'ccg_im1'), ('ASG.IMX', 'asg_im1')):
                ent.append(('f', n, lire(os.path.join(IRCH, 'build', s + '.imx'))))
            apps = tuple(apps) + ('BIN/CCD.IRX',)
        for a in apps:
            ent.append(('f', a, lire(os.path.join(APPS, a))))
        ent += [('d', d) for d in dossiers]
        ent += [('f', n, v) for n, v in dict(fichiers).items()]
        os.makedirs(BA.BUILD, exist_ok=True)
        self.img = os.path.join(BA.BUILD, '%s_%d.img' % (self.nom, os.getpid()))
        SD.creer(self.img, ent, spc=8, size_mb=40)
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
        for _ in range(400):
            if b.messages():
                break
            b.images(2)
        self.exiger('le pilote démarre', bool(b.messages()), b.uart()[-300:])
        self.b0, self.b1 = int(b.messages()[0][0]), int(b.messages()[0][1])
        b.images(6)
        self.p = (640, 360)
        self.garer()

    def carte(self):
        """La carte relue : {chemin: octets} à la racine."""
        d = bytearray(open(self.img, 'rb').read())
        for lba, sec in self.b.card.sectors.items():
            o = (lba - getattr(self.b.card, 'image_off', 0)) * 512
            if 0 <= o <= len(d) - 512:
                d[o:o + 512] = sec
        p = self.img + '.fin'
        open(p, 'wb').write(d)
        t = tempfile.mkdtemp(prefix='dbgc_')
        subprocess.run(['mcopy', '-i', p, '-n', '-Q', '::/*.*', t], capture_output=True)
        r = {n.upper(): open(os.path.join(t, n), 'rb').read() for n in os.listdir(t) if os.path.isfile(os.path.join(t, n))}
        subprocess.run(['rm', '-rf', t])
        os.remove(p)
        return r

    # ---------------------------------------------------------------- écran et pilote
    def ecran(self):
        g = self.b.gfx
        g._engine(self.b.cpu.cycles)
        d = g.display_state(self.b.cpu.cycles)
        if d[0] & 3 == 1 and (d[3], d[4]) == (1280, 720):
            return g.pixels_f16((d[1] << 16) | d[2], 1280 * 720).reshape(720, 1280).copy()
        return self.b.ecran565()

    def images(self, n=1):
        self.b.images(n)

    def mot(self, b, a):
        return self.b.cpu.sdram_get((b << 13) + a)

    def poser(self, b, a, v):
        self.b.cpu.sdram_set((b << 13) + a, v)

    def ordre(self, o, n=0, k=0, chaines=(), max_images=900):
        for j, s in enumerate(chaines):
            for i, c in enumerate(s + '\0'):
                self.poser(self.b0, 16 + 64 * j + i, ord(c))
        self.poser(self.b0, 1, n)
        self.poser(self.b0, 2, k)
        self.poser(self.b0, 0, o)
        for _ in range(max_images):
            self.images(1)
            if self.mot(self.b0, 0) == 0:
                r = self.mot(self.b0, 2)
                return r - 0x10000 if r & 0x8000 else r
        raise Abandon('le pilote ne répond pas à l\'ordre %d ; UART : %r' % (o, self.b.uart()[-300:]))

    def lancer(self, prog, ligne='', lien=0):
        r = self.ordre(1, k=lien, chaines=(prog, ligne))
        self.exiger('lancer %s %s' % (prog, ligne), r >= 0, 'lancer_avec rend %d' % r)
        return r

    def fenetres(self):
        """[(x, y, l, h, bureau)] des cadres, sans la fenêtre du pilote."""
        n = self.ordre(2)
        r = []
        for i in range(n):
            v = [self.mot(self.b1, 6 * i + j) for j in range(6)]
            x, y = (a - 0x10000 if a & 0x8000 else a for a in v[1:3])
            if (x, y) != (1180, 670):
                r.append((x, y, v[3], v[4], v[5]))
        return r

    def memoire(self):
        self.ordre(4)
        return [self.mot(self.b1, 200 + i) for i in range(4)]

    def places(self):
        self.ordre(5)
        r = {}
        for p in range(16):
            if self.mot(self.b1, 300 + 16 * p) == 1:
                nom = ''
                for i in range(14):
                    c = self.mot(self.b1, 302 + 16 * p + i)
                    if not c:
                        break
                    nom += chr(c)
                r[p] = nom.upper()
        return r

    def sortie_enfant(self):
        n = min(self.mot(self.b0, 3), 6000)
        return ''.join(chr(self.mot(self.b1, 1000 + i) & 255) for i in range(n))

    def attendre_enfant(self, max_images=1500):
        for _ in range(0, max_images, 4):
            if self.mot(self.b0, 4) == 1:
                self.images(2)
                c = self.mot(self.b0, 5)
                return (c - 0x10000 if c & 0x8000 else c), self.sortie_enfant()
            self.images(4)
        return None, self.sortie_enfant()

    # ---------------------------------------------------------------- clavier et souris
    def touche(self, hid, mods=()):
        cpu = self.b.cpu
        for m in mods:
            cpu.touche(m, True)
        if mods:
            self.images(1)
        cpu.touche(hid, True)
        self.images(2)
        cpu.touche(hid, False)
        self.images(1)
        for m in mods:
            cpu.touche(m, False)
        if mods:
            self.images(1)

    def car(self, c):
        if c == ' ':
            self.touche(HID['espace'])
        elif c == '\n':
            self.touche(HID['entree'])
        elif c == '>':                      # la touche « < > » (HID 0x64), que hid_caractere() ne cherche pas avec Maj
            self.touche(0x64, (MAJ,))
        elif c in BA.ALTGR:
            self.touche(BA.ALTGR[c], (ALTGR,))
        else:
            h, maj = BA.hid_caractere(c)
            self.touche(h, (MAJ,) if maj else ())

    def taper(self, s):
        for c in s:
            self.car(c)

    def vers(self, x, y):
        self.b.bouger(x - self.p[0], y - self.p[1])
        self.p = (x, y)

    def garer(self):
        self.vers(1275, 600)
        self.images(2)

    def clic(self, x, y, b=1):
        """Clic au pixel (x, y) de l'écran."""
        self.vers(x, y)
        self.images(2)
        self.b.souris(0, 0, b)
        self.images(3)
        self.b.souris(0, 0, 0)
        self.images(3)
        self.garer()

    def clic_z(self, x, y, b=1):
        self.clic(self.zx + x, self.zy + y, b)

    # ---------------------------------------------------------------- la fenêtre du débogueur
    def ouvrir(self, args, attendre=True, max_images=1500):
        """debug `args` ; attend sa fenêtre et la fin du chargement."""
        avant = set(self.places())
        self.place = self.lancer('DEBUG.IRX', args)
        nom = args.split()[0].split('/')[-1].split('.')[0]
        z = None
        for _ in range(max_images // 4):
            self.images(4)
            fs = [f for f in self.fenetres() if f[2] >= 640]
            if fs:
                x, y, l, h, _b = fs[0]
                self.zx, self.zy, self.w, self.h = x + 5, y + 22, l - 10, h - 27
                z = fs[0]
                break
        self.exiger('debug %s ouvre sa fenêtre' % args, z, 'UART : %r ; places %s' % (self.b.uart()[-300:], self.places()))
        if attendre:
            self.stable(max_images=max_images)
        return nom

    def fermer_debug(self):
        self.ordre(3, self.place, 0)
        for _ in range(200):
            self.images(3)
            if self.place not in self.places():
                return True
        self.ordre(3, self.place, 1)
        self.images(10)
        return False

    def zone(self):
        return self.ecran()[self.zy:self.zy + self.h, self.zx:self.zx + self.w]

    @property
    def hl(self):
        return (self.h - 168) // 16

    @property
    def yb(self):
        return 22 + 16 * self.hl

    def etat(self, z=None):
        z = self.zone() if z is None else z
        return lire_texte(z, 4, self.h - 17, (self.w - 8) // 8)[0].strip()

    def stable(self, mini=6, max_images=900):
        """Attend que la ligne d'état ne dise plus « tourne » et que la fenêtre ne bouge plus."""
        self.images(mini)
        prec, egal, n = None, 0, mini
        while n < max_images:
            z = self.zone()
            if prec is not None and np.array_equal(z, prec) and 'tourne' not in self.etat(z) and ('arr' in self.etat(z) or 'fini' in self.etat(z) or 'rien' in self.etat(z)):
                egal += 1
                if egal >= 2:
                    return z
            else:
                egal = 0
            prec = z
            self.images(3)
            n += 3
        return self.zone()

    def cmd(self, nom, maj=False, attendre=True, max_images=900):
        self.touche(HID[nom], (MAJ,) if maj else ())
        if attendre:
            self.stable(mini=3, max_images=max_images)

    def arret(self, z=None):
        """La ligne où le programme est arrêté (rangée sur fond JAUNE), d'après le numéro dans la marge ; None."""
        z = self.zone() if z is None else z
        for k in range(self.hl):
            y = 22 + 16 * k
            if int(z[y + 8, 58]) == JAUNE:
                t = lire_texte(z, 16, y, 4)[0].strip()
                return int(t) if t.isdigit() else None
        return None

    def pale(self, z=None):
        z = self.zone() if z is None else z
        for k in range(self.hl):
            y = 22 + 16 * k
            if int(z[y + 8, 58]) == PALE:
                return int(lire_texte(z, 16, y, 4)[0])
        return None

    def source(self, z=None):
        """{numéro: (texte, couleur du repère de point d'arrêt ou None, choisie ?)} des lignes visibles."""
        z = self.zone() if z is None else z
        r = {}
        for k in range(self.hl):
            y = 22 + 16 * k
            num, _enc, fond = lire_texte(z, 16, y, 4)
            if not num.strip().isdigit():
                continue
            c = int(z[y + 8, 8])
            txt = lire_texte(z, 60, y, (self.w - 340) // 8)[0]
            r[int(num)] = (txt, c if c in (ROUGE, ORANGE) else None, fond == BLEU)
        return r

    def points(self, z=None):
        return {n: c for n, (_t, c, _s) in self.source(z).items() if c is not None}

    def appels(self, z=None):
        """[(texte, choisi ?)]"""
        z = self.zone() if z is None else z
        r = []
        for k in range(7):
            y = self.yb + 16 + 16 * k
            if y + 16 > self.h - 18:
                break
            t, _e, fond = lire_texte(z, 4, y, 34)
            if t.strip():
                r.append((t.strip(), fond == BLEU or int(z[y + 2, 270]) == BLEU))
        return r

    def messages(self, z=None):
        """[(texte, encre)] des rangées de « Messages »."""
        z = self.zone() if z is None else z
        r = []
        for k in range(7):
            y = self.yb + 16 + 16 * k
            if y + 16 > self.h - 18:
                break
            t, e, _f = lire_texte(z, 285, y, (self.w - 289) // 8)
            if t.strip():
                r.append((t, e))
        return r

    def texte_messages(self, z=None):
        return ' '.join(t.strip() for t, _e in self.messages(z))

    def variables(self, z=None):
        """[(nom, valeur, encre, fond)]"""
        z = self.zone() if z is None else z
        r = []
        y = 118
        while y + 16 <= self.yb:
            t, e, f = lire_texte(z, self.w - 276, y, 34)
            if f == BLEU or int(z[y + 1, self.w - 276 + 265]) in (BLEU, JAUNE):
                f = int(z[y + 1, self.w - 276 + 265])
            if ' = ' in t:
                n, v = t.strip().split(' = ', 1)
                r.append((n, v, e, f))
            elif t.strip():
                r.append((t.strip(), None, e, f))
            y += 16
        return r

    def vals(self, z=None):
        d = {}
        for n, v, _e, _f in self.variables(z):
            d.setdefault(n, v)
        return d

    def registres(self, z=None):
        z = self.zone() if z is None else z
        r = {}
        for k in range(4):
            for dx in (0, 136):
                t = lire_texte(z, self.w - 276 + dx, 38 + 16 * k, 17)[0].split()
                if len(t) >= 2:
                    r[t[0]] = t[1:]
        return r

    def choisir(self, ligne):
        """Choisit la ligne du source (clic sur le texte) ; défile au besoin."""
        for _ in range(60):
            s = self.source()
            if ligne in s:
                k = sorted(s).index(ligne)
                self.clic_z(200, 22 + 16 * k + 8)
                self.stable(mini=2)
                return
            self.cmd('pgbas' if s and ligne > max(s) else 'pghaut', attendre=False)
            self.images(4)
        raise Abandon('ligne %d introuvable dans le source affiché' % ligne)

    def point(self, ligne):
        self.choisir(ligne)
        self.cmd('f9', attendre=False)
        self.images(5)

    def condition(self, ligne, cond):
        self.choisir(ligne)
        self.cmd('f9', maj=True, attendre=False)
        self.images(5)
        self.effacer_saisie('condition (i == 5), ou nombre de passages : ')
        self.taper(cond)
        self.touche(HID['entree'])
        self.images(6)

    def effacer_saisie(self, question):
        deja = self.etat()
        n = len(deja) - len(question.rstrip()) - 1
        for _ in range(max(0, min(40, n + 1))):
            self.touche(HID['retour'])

    def suivre(self, expr):
        self.taper(expr)
        self.touche(HID['entree'])
        self.images(8)

    def rang_var(self, nom):
        for k, v in enumerate(self.variables()):
            if v[0] == nom:
                return k
        return None

    def cliquer_var(self, nom):
        k = self.rang_var(nom)
        self.exiger('la variable %s est affichée' % nom, k is not None, self.variables())
        if self.variables()[k][3] in (BLEU, JAUNE):      # déjà choisie : un second clic changerait sa valeur
            return
        self.clic_z(self.w - 276 + 8, 118 + 16 * k + 8)
        self.images(4)

    def ecrire_var(self, nom, valeur):
        self.cliquer_var(nom)
        self.touche(HID['entree'])
        self.images(3)
        self.effacer_saisie('%s = ' % nom)
        self.taper(valeur)
        self.touche(HID['entree'])
        self.images(8)


# ======================================================================================================
#  Le petit interpréteur : des programmes tirés au hasard et ce qu'on doit y voir
# ======================================================================================================
M16 = 0xFFFF


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


class Prog:
    """Un programme au hasard : globales g0..g3, un tableau tab[4], des fonctions f0..f2 (a, b, locales x y) et main. Une instruction par ligne.
    self.trace : [(ligne, sorte, profondeur, {nom: valeur signée visible})] ; sorte : 'i' (arrêt obligé), 'o' (arrêt permis : « } » ou retour dans l'appelant)."""

    OPS = ('+', '-', '*', '&', '^', '|')

    def __init__(self, graine, tours=4, taille=4):
        self.rng = random.Random(graine)
        self.lignes = []
        self.fonctions = {}
        self.tours = tours
        self.put('#include "irx.h"')
        self.glob = {'g%d' % i: self.rng.randrange(-9, 10) for i in range(4)}
        for n, v in self.glob.items():
            self.put('int %s = %d;' % (n, v))
        self.put('int tab[4];')
        noms = []
        for k in range(3):
            self.fonctions['f%d' % k] = self.fonction('f%d' % k, ['a', 'b'], list(noms), taille)
            noms.append('f%d' % k)
        self.fonctions['main'] = self.fonction('main', [], noms, taille + 2)
        self.source = '\n'.join(self.lignes) + '\n'
        self.executer()

    def put(self, s):
        self.lignes.append(s)
        return len(self.lignes)

    def expr(self, noms, d=0):
        r = self.rng
        if d > 1 or r.random() < 0.4:
            return ('v', r.choice(noms)) if r.random() < 0.65 else ('c', r.randrange(-7, 20))
        if r.random() < 0.1:
            return ('t', self.expr(noms, d + 1))
        return ('o', r.choice(self.OPS), self.expr(noms, d + 1), self.expr(noms, d + 1))

    def txt(self, e):
        if e[0] == 'v':
            return e[1]
        if e[0] == 'c':
            return str(e[1]) if e[1] >= 0 else '(%d)' % e[1]
        if e[0] == 't':
            return 'tab[(%s) & 3]' % self.txt(e[1])
        return '(%s %s %s)' % (self.txt(e[2]), e[1], self.txt(e[3]))

    def cond(self, noms):
        return (self.rng.choice(('<', '>', '==', '!=', '<=', '>=')), self.expr(noms, 1), self.expr(noms, 1))

    def fonction(self, nom, params, appelables, taille):
        r = self.rng
        locs = ['x', 'y']
        self.put('int %s(%s) {' % (nom, ', '.join('int ' + p for p in params)))
        self.put('    int x, y, i;')
        noms = params + locs + ['g0', 'g1', 'g2', 'g3']
        corps = []

        def instr(ind, d, dans_boucle):
            p = '    ' * ind
            c = r.random()
            if c < 0.14 and d < 2:
                cd = self.cond(noms)
                l = self.put('%sif (%s %s %s) {' % (p, self.txt(cd[1]), cd[0], self.txt(cd[2])))
                a = [instr(ind + 1, d + 1, dans_boucle) for _ in range(r.randrange(1, 3))]
                b = []
                if r.random() < 0.5:
                    self.put('%s} else {' % p)
                    b = [instr(ind + 1, d + 1, dans_boucle) for _ in range(r.randrange(1, 3))]
                self.put('%s}' % p)
                return ('if', l, cd, a, b)
            if c < 0.24 and not dans_boucle and d < 1:
                k = r.randrange(2, self.tours + 1)
                l = self.put('%sfor (i = 0; i < %d; i++) {' % (p, k))
                a = [instr(ind + 1, d + 1, True) for _ in range(r.randrange(1, 4))]
                self.put('%s}' % p)
                return ('for', l, k, a)
            if c < 0.40 and appelables:
                f = r.choice(appelables)
                cible = r.choice(locs + ['g0', 'g1', 'g2', 'g3'])
                a, b = self.expr(noms, 1), self.expr(noms, 1)
                l = self.put('%s%s = %s(%s, %s);' % (p, cible, f, self.txt(a), self.txt(b)))
                return ('call', l, cible, f, a, b)
            if c < 0.50:
                i, v = self.expr(noms, 1), self.expr(noms)
                l = self.put('%stab[(%s) & 3] = %s;' % (p, self.txt(i), self.txt(v)))
                return ('tab', l, i, v)
            cible = r.choice(locs + ['g0', 'g1', 'g2', 'g3'] + params)
            v = self.expr(noms)
            l = self.put('%s%s = %s;' % (p, cible, self.txt(v)))
            return ('set', l, cible, v)

        for x in locs:
            v = self.expr(params + ['g0', 'g1'], 1)
            corps.append(('set', self.put('    %s = %s;' % (x, self.txt(v))), x, v))
        noms_i = noms
        for _ in range(taille):
            corps.append(instr(1, 0, False))
        ret = self.expr(noms_i)
        lr = self.put('    return %s;' % self.txt(ret))
        lf = self.put('}')
        return (params, corps, ret, lr, lf)

    # ---- exécution ----
    def executer(self):
        self.mem = {n: v & M16 for n, v in self.glob.items()}
        self.tab = [0, 0, 0, 0]
        self.trace = []
        self.code = s16(self.appel('main', [], 0))

    def note(self, l, sorte, prof, env):
        vis = {n: s16(v) for n, v in self.mem.items()}
        for n, v in env.items():
            if v is None:                 # locale pas encore écrite : la pile garde ce qu'un appel d'avant y a mis
                vis.pop(n, None)
            else:
                vis[n] = s16(v)
        self.trace.append((l, sorte, prof, vis))
        if len(self.trace) > 4000:
            raise OverflowError

    def val(self, e, env):
        if e[0] == 'v':
            return env[e[1]] if e[1] in env else self.mem[e[1]]
        if e[0] == 'c':
            return e[1] & M16
        if e[0] == 't':
            return self.tab[self.val(e[1], env) & 3]
        a, b = self.val(e[2], env), self.val(e[3], env)
        o = e[1]
        r = a + b if o == '+' else a - b if o == '-' else a * b if o == '*' else a & b if o == '&' else a ^ b if o == '^' else a | b
        if FAUTE == 'valeur' and o == '+':
            r += 1
        return r & M16

    def test(self, c, env):
        a, b = s16(self.val(c[1], env)), s16(self.val(c[2], env))
        return dict(zip(('<', '>', '==', '!=', '<=', '>='), (a < b, a > b, a == b, a != b, a <= b, a >= b)))[c[0]]

    def ecrire(self, n, v, env):
        if n in env:
            env[n] = v
        else:
            self.mem[n] = v

    def appel(self, nom, args, prof):
        params, corps, ret, lr, lf = self.fonctions[nom]
        env = dict(zip(params, args))
        env.update(x=None, y=None, i=None)

        def bloc(a):
            for n in a:
                self.note(n[1], 'i', prof, env)
                k = n[0]
                if k == 'set':
                    self.ecrire(n[2], self.val(n[3], env), env)
                elif k == 'tab':
                    j = self.val(n[2], env) & 3
                    self.tab[j] = self.val(n[3], env)
                elif k == 'if':
                    bloc(n[3] if self.test(n[2], env) else n[4])
                elif k == 'for':
                    env['i'] = 0
                    while s16(env['i']) < n[2]:
                        bloc(n[3])
                        env['i'] = (env['i'] + 1) & M16
                        self.note(n[1], 'i', prof, env)
                elif k == 'call':
                    a1, a2 = self.val(n[4], env), self.val(n[5], env)
                    v = self.appel(n[3], [a1, a2], prof + 1)
                    self.note(n[1], 'o', prof, env)
                    self.ecrire(n[2], v, env)
        bloc(corps)
        self.note(lr, 'i', prof, env)
        v = self.val(ret, env)
        self.note(lf, 'o', prof, env)
        return v


def prog_au_hasard(graine, minimum=60, maximum=600, **kw):
    g = graine
    while True:
        try:
            p = Prog(g, **kw)
            if minimum <= len(p.trace) <= maximum:
                return p
        except (OverflowError, RecursionError):
            pass
        g += 1000


def suivre_trace(e, trace, commande, nb_max, titre):
    """Fait `commande` jusqu'à la fin de la trace [(ligne, 'i' | 'o')] : chaque arrêt doit être le prochain obligé, ou un des permis avant lui.
    Rend la liste des lignes vues ; une seule vérification."""
    j, vues = 0, []
    ligne = e.arret()
    for _ in range(nb_max + 1):
        # apparier la ligne montrée
        k = j
        while k < len(trace) and trace[k][0] != ligne and trace[k][1] == 'o':
            k += 1
        if ligne is not None and k < len(trace) and trace[k][0] == ligne:
            vues.append(ligne)
            j = k + 1
        else:
            return e.ok(titre, False, 'arrêt %d : ligne %s ; attendu %s ; vues : %s' % (len(vues) + 1, ligne, trace[j:j + 4], vues[-10:])), vues
        if all(s == 'o' for _l, s in trace[j:]):
            break
        e.cmd(commande[0], commande[1])
        ligne = e.arret()
    return e.ok('%s (%d arrêts)' % (titre, len(vues)), all(s == 'o' for _l, s in trace[j:]), 'reste %s' % trace[j:j + 6]), vues


# ======================================================================================================
#  B01 : la fenêtre, le départ, la fin, recommencer
# ======================================================================================================
BASE = r'''#include "irx.h"
int g = 3;
int somme(int a, int b) {
    int r;
    r = a + b;                  //@r
    return r;                   //@ret
}                               //@fsomme
int main() {
    int i, s;                   //@decl
    s = 0;                      //@prem
    for (i = 0; i < 4; i++)     //@for
        s = somme(s, i);        //@app
    printf("s=%d\n", s);        //@pr
    return s + g;               //@fin
}                               //@fmain
'''


def code_attendu(v):
    return v + (1 if FAUTE == 'code' else 0)


def B01():
    """la fenêtre du §3, le départ sur la première ligne de main, F5, le code de retour, printf, Maj+F5, les boutons, les noms acceptés"""
    e = Essai('B01')
    L = lignes_de(BASE)
    p = compiler('BASE', BASE)
    cartes = dict(p)
    cartes.update({'SOUS/' + k: v for k, v in p.items()})
    e.demarrer(cartes, dossiers=['SOUS'])
    e.ouvrir('BASE')
    z = e.zone()
    e.ok('fenêtre de 816 x 544', (e.w, e.h) == (816, 544), (e.w, e.h))
    titre = e.ecran()[e.zy - 19:e.zy - 3, e.zx - 5:e.zx + e.w + 5]
    e.ok('titre « Débogueur : BASE »', bool(E.trouver_texte(titre, 'Débogueur : BASE', gras=True) or E.trouver_texte(titre, 'Débogueur : BASE')), '')
    x, boutons = 4, []
    for t in ('F5 Continuer', 'F6 Arrêter', 'F10 Ligne', 'F11 Entrer', 'Maj+F11 Sortir', 'F9 Point', 'Maj+F5 Refaire'):
        lu, encre = lire_bouton(z, x + 4, len(t))
        boutons.append((lu, encre, x + 4 + 4 * len(t)))
        x += 8 * len(t) + 8 + 4
    e.ok('les sept boutons de la barre, à leur place', [b[0] for b in boutons] == ['F5 Continuer', 'F6 Arrêter', 'F10 Ligne', 'F11 Entrer', 'Maj+F11 Sortir', 'F9 Point', 'Maj+F5 Refaire'], boutons)
    e.ok('arrêté : « F6 Arrêter » gris, « F10 Ligne » noir', boutons[1][1] == SOMBRE and boutons[2][1] == NOIR, [b[1] for b in boutons])
    e.ok('au départ : arrêté sur la première ligne de main', e.arret(z) in (L['prem'], L['decl']), e.arret(z))
    e.ok('ligne d\'état « arrêté ligne N de BASE.C »', re.fullmatch(r'arrêté ligne %s de BASE\.C' % e.arret(z), e.etat(z), re.I), e.etat(z))
    s = e.source(z)
    att = BASE.split('\n')
    e.ok('le source affiché est celui du fichier, numéroté', all(s[n][0] == att[n - 1].rstrip() [:len(s[n][0])].rstrip() and s[n][0] for n in s if att[n - 1].strip()), {n: s[n][0] for n in list(s)[:5]})
    a = e.appels(z)
    e.ok('pile des appels : « main, ligne N »', [t for t, _c in a] == ['main, ligne %s' % e.arret(z)] and a[0][1], a)
    reg = e.registres(z)
    e.ok('registres R1 à R7 et PC', sorted(reg) == ['PC', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7'] and re.fullmatch('[0-9A-F]{4}', reg['PC'][0]) and reg['PC'][0][0] == 'C', reg)
    e.ok('registres : hexadécimal puis décimal signé', all(int(v[1]) == s16(int(v[0], 16)) for k, v in reg.items() if k != 'PC' and len(v) > 1), reg)
    v = e.vals(z)
    e.ok('locales de main, jamais écrites : -23131', v.get('i') == '-23131' and v.get('s') == '-23131', v)
    e.ok('le titre « Registres » et « Variables »', lire_texte(z, e.w - 275, 22, 12)[0] == 'Registres' and lire_texte(z, e.w - 275, 102, 12)[0] == 'Variables', (lire_texte(z, e.w - 275, 22, 12), lire_texte(z, e.w - 275, 102, 12)))
    # F10 jusqu'au for, puis F5 jusqu'à la fin
    e.cmd('f10')
    e.ok('F10 : ligne suivante (le for)', e.arret() == L['for'], e.arret())
    e.ok('s = 0, en rouge (vient de changer)', any(n == 's' and val == '0' and c == ROUGE for n, val, c, _f in e.variables()), e.variables())
    e.cmd('f5')
    z = e.zone()
    m = e.messages(z)
    e.ok('F5 : printf dans les messages, en noir', ('s=6', NOIR) in [(t.strip(), c) for t, c in m], m)
    e.ok('« programme fini, code %d », en bleu' % code_attendu(9), ('programme fini, code %d' % code_attendu(9), BLEU) in [(t.strip(), c) for t, c in m], m)
    e.ok('ligne d\'état : programme fini', e.etat(z) == 'programme fini : Maj+F5 pour recommencer', e.etat(z))
    e.ok('programme fini : plus de ligne jaune', e.arret(z) is None, e.arret(z))
    e.cmd('f10', attendre=False)
    e.images(20)
    e.ok('F10 après la fin : rien ne change, rien ne plante', e.etat() == 'programme fini : Maj+F5 pour recommencer' and e.place in e.places(), e.etat())
    e.cmd('f5', maj=True)
    e.ok('Maj+F5 : de nouveau sur la première ligne de main', e.arret() in (L['prem'], L['decl']) and 'arrêté' in e.etat(), (e.arret(), e.etat()))
    # les boutons à la souris
    e.clic_z(boutons[2][2], 10)
    e.stable()
    e.ok('clic sur « F10 Ligne » : comme la touche', e.arret() == L['for'], e.arret())
    e.clic_z(boutons[3][2], 10)
    e.stable()
    e.clic_z(boutons[3][2], 10)
    e.stable()
    e.ok('clic sur « F11 Entrer » : dans somme', [t for t, _c in e.appels()][0].startswith('somme, ligne'), e.appels())
    e.clic_z(boutons[4][2], 10)
    e.stable()
    e.ok('clic sur « Maj+F11 Sortir » : revenu dans main', [t for t, _c in e.appels()][0].startswith('main, ligne'), e.appels())
    e.clic_z(boutons[0][2], 10)
    e.stable()
    e.ok('clic sur « F5 Continuer » : jusqu\'à la fin', 'fini' in e.etat(), e.etat())
    e.clic_z(boutons[6][2], 10)
    e.stable()
    e.ok('clic sur « Maj+F5 Refaire »', e.arret() in (L['prem'], L['decl']), e.arret())
    e.ok('fermer la fenêtre du débogueur le termine', e.fermer_debug(), e.places())
    # les noms : avec extension, en minuscules, par un chemin
    for nom in ('base.irx', 'BASE.C', 'base.sym', 'SOUS/BASE', '/SOUS/base.c'):
        e.ouvrir(nom)
        ok = e.arret() in (L['prem'], L['decl'])
        e.ok('debug %s' % nom, ok, (e.arret(), e.etat(), e.messages()))
        e.fermer_debug()


def B01b():
    """le départ sur la première ligne de main, même quand main n'a pas de prologue ou tient en une ligne de code ; un très petit programme"""
    e = Essai('B01b')
    cas = {'PETIT1': ('#include "irx.h"\nint main() {\n    return 3;              //@a\n}\n', 3),
           'PETIT2': ('#include "irx.h"\nint g;\nint main() {\n    g = 3;                  //@a\n    g++;                    //@b\n    return g;\n}\n', 4),
           'PETIT3': ('#include "irx.h"\nint g = 7;\nint t[4];\nint main() {\n    return g;              //@a\n}\n', 7),
           'PETIT4': ('#include "irx.h"\nint g = 3;\nint main() {\n    g++;                    //@a\n    return g;               //@b\n}\n', 4)}
    fins = {'QUIT': ('#include "irx.h"\nvoid f() { quitter(5); }\nint main() {\n    printf("x");\n    f();\n    return 1;\n}\n', 5),
            'MOINS': ('#include "irx.h"\nint main() {\n    printf("x");\n    return 0 - 3;\n}\n', -3)}
    f = {}
    for n, (s, _c) in list(cas.items()) + list(fins.items()):
        f.update(compiler(n, s))
    e.demarrer(f)
    for n, (s, c) in fins.items():
        e.ouvrir(n)
        e.cmd('f5')
        e.ok('%s : « programme fini, code %d »' % (n, c), 'programme fini, code %d' % code_attendu(c) in e.texte_messages() and e.place in e.places(), e.messages())
        e.fermer_debug()
    for n, (s, c) in cas.items():
        L = lignes_de(s)
        e.lancer(n + '.IRX', '', lien=1)
        code, _o = e.attendre_enfant()
        e.ok('%s se lance sans débogueur : code %d' % (n, c), code == c, code)
        e.ouvrir(n)
        z = e.zone()
        e.ok('%s : au départ, arrêté sur la première ligne de main (ligne %d)' % (n, L['a']), e.arret(z) == L['a'], (e.arret(z), e.etat(z), e.texte_messages(z)))
        if 'b' in L and 'arrêté' in e.etat():
            e.cmd('f5', maj=True)
            e.point(L['a'])
            e.cmd('f5', maj=True)
            e.ok('%s : Maj+F5 avec un point sur la première ligne : arrêté là' % n, e.arret() == L['a'], (e.arret(), e.etat()))
        e.fermer_debug()


# ======================================================================================================
#  B02 : le pas à pas sur chaque forme d'instruction
# ======================================================================================================
FORMES = r'''#include "irx.h"
int g;
int t[4];
int v(int x) { return x; }              //@v
int main() {
    int i, a, b, c;
    a = 0;                              //@m1
    if (v(1)) {                         //@if1
        a = 1;                          //@a1
    } else {
        a = 2;
    }
    if (v(0)) {                         //@if2
        a = 3;
    } else {
        a = 4;                          //@a4
    }
    if (a > 100)                        //@if3
        a = 5;
    for (i = 0; i < 3; i++) {           //@for
        a = a + i;                      //@fc
    }
    b = 0;                              //@b0
    while (b < 3) {                     //@wh
        b++;                            //@whc
    }
    do {
        b--;                            //@do1
    } while (b > 1);                    //@dow
    for (i = 0; i < 4; i++) {           //@for2
        if (i == 1)                     //@fi1
            continue;                   //@cont
        if (i == 3)                     //@fi3
            break;                      //@brk
        g = g + 10;                     //@g10
    }
    for (i = 0; i < 3; i++) {           //@for3
        switch (v(i)) {                 //@sw
        case 0:
            c = 10;                     //@c0
            break;                      //@br0
        case 1:
            c = 11;                     //@c1
        default:
            c = c + 1;                  //@cd
            break;                      //@br1
        }
        g = g + c;                      //@gc
    }
    c = v(1) && v(0);                   //@et
    c = v(0) || v(1);                   //@ou
    c = v(1) ? v(7) : v(8);             //@tern
    a = 1; b = 2; c = 3;                //@trois
    c = v(a) +                          //@long
        v(b) +
        v(c);
    g = c;                              //@gfin
    return g;                           //@ret
}                                       //@fin
'''


def trace_formes(L):
    """La trace des F10, écrite à la main : (repère, 'i' obligé | 'o' permis)."""
    t = []

    def i(*n):
        t.extend((L[x], 'i') for x in n)

    def o(*n):
        t.extend((L[x], 'o') for x in n)
    i('m1', 'if1', 'a1', 'if2', 'a4', 'if3')
    i('for', 'fc', 'for', 'fc', 'for', 'fc', 'for')
    i('b0', 'wh', 'whc', 'wh', 'whc', 'wh', 'whc', 'wh')
    i('do1', 'dow', 'do1', 'dow')
    i('for2', 'fi1', 'fi3', 'g10', 'for2', 'fi1')
    o('cont')
    i('for2', 'fi1', 'fi3', 'g10', 'for2', 'fi1', 'fi3')
    o('brk')
    i('for3', 'sw', 'c0')
    o('br0')
    i('gc', 'for3', 'sw', 'c1', 'cd')
    o('br1')
    i('gc', 'for3', 'sw', 'cd')
    o('br1')
    i('gc', 'for3')
    i('et', 'ou', 'tern', 'trois', 'long', 'gfin', 'ret')
    o('fin')
    return t


def B02():
    """pas à pas (F10) sur if, else, for, while, do, switch, break, continue, &&, ||, ?:, ligne à trois instructions, instruction sur trois lignes"""
    e = Essai('B02')
    L = lignes_de(FORMES)
    e.demarrer(compiler('FORMES', FORMES))
    e.ouvrir('FORMES')
    t = trace_formes(L)
    if FAUTE == 'ligne':
        t.insert(3, (L['a4'], 'i'))
    # les appels de v() sur les lignes : F10 ne doit pas y entrer
    suivre_trace(e, t, ('f10', False), 130, 'F10 : la suite des lignes de toutes les formes')
    e.cmd('f5')
    m = e.texte_messages()
    attendu = 10 * 2 + 10 + 12 + 13
    a, b, c = 1, 2, 3
    attendu = a + b + c
    e.ok('fin : « programme fini, code %d »' % code_attendu(attendu), 'programme fini, code %d' % code_attendu(attendu) in m, m)
    # les valeurs en chemin : arrêt sur des lignes choisies
    e.cmd('f5', maj=True)
    for rep, att in (('b0', dict(a='7')), ('et', dict(g='55')), ('ou', dict(c='0')), ('tern', dict(c='1')), ('trois', dict(c='7')), ('gfin', dict(c='6'))):
        e.point(L[rep])
    e.suivre('g')
    for rep, att in (('b0', dict(a='7')), ('et', dict(g='55')), ('ou', dict(c='0')), ('tern', dict(c='1')), ('trois', dict(c='7')), ('gfin', dict(c='6'))):
        e.cmd('f5')
        v = e.vals()
        e.ok('arrêt ligne %d (%s) : %s' % (L[rep], rep, att), e.arret() == L[rep] and all(v.get(k) == x for k, x in att.items()), (e.arret(), v))


# ======================================================================================================
#  B03 : appels, récursion, F11, Maj+F11, et un programme au hasard suivi en entier
# ======================================================================================================
APPELS = r'''#include "irx.h"
int plus1(int x) {
    return x + 1;                       //@p
}                                       //@pf
int deux(int x) {
    int y;
    y = plus1(x);                       //@d1
    y = plus1(plus1(y));                //@d2
    return y;                           //@d3
}                                       //@df
int fac(int n) {
    if (n < 2)                          //@fi
        return 1;                       //@f1
    return n * fac(n - 1);              //@fr
}                                       //@ff
int main() {
    int a, b;
    a = deux(5);                        //@m1
    b = fac(4);                         //@m2
    a = deux(deux(1));                  //@m3
    b = plus1(a) + fac(3);              //@m4
    return a + b;                       //@m5
}                                       //@mf
'''


def B03():
    """F10, F11, Maj+F11 : appels imbriqués, récursion, pile des appels, choix d'une fonction appelante ; programme au hasard suivi en entier par F11"""
    e = Essai('B03')
    L = lignes_de(APPELS)
    p = compiler('APPELS', APPELS)
    h = prog_au_hasard(GRAINE or 11, minimum=40, maximum=90, taille=3, tours=3)
    p.update(compiler('HASARD', h.source))
    e.demarrer(p)
    e.ouvrir('APPELS')
    tr = [(L[x], 'i') for x in ('m1', 'm2', 'm3', 'm4', 'm5')] + [(L['mf'], 'o')]
    suivre_trace(e, tr, ('f10', False), 12, 'F10 ne descend dans aucun appel (récursion comprise)')
    e.cmd('f5', maj=True)
    # F11 : dedans ; la pile
    pas = [('d1', ['deux', 'main']), ('p', ['plus1', 'deux', 'main']), ('pf', ['plus1', 'deux', 'main'])]
    e.cmd('f11')
    for rep, pile in pas:
        if rep == 'pf' and e.arret() != L['pf']:           # (l'arrêt sur « } » est permis, pas exigé)
            break
        a = [t.split(',')[0] for t, _c in e.appels()]
        e.ok('F11 : ligne %d, pile %s' % (L[rep], pile), e.arret() == L[rep] and a == pile, (e.arret(), a))
        e.cmd('f11')
    lg = [t for t, _c in e.appels()]
    e.ok('de retour : la pile dit la ligne de l\'appel dans main', len(lg) == 2 and lg[1] == 'main, ligne %d' % L['m1'], lg)
    if e.arret() == L['d1']:
        e.cmd('f11')
    e.ok('puis la ligne suivante de deux', e.arret() == L['d2'], e.arret())
    e.cmd('f10')
    e.ok('F10 sur plus1(plus1(y)) : ligne suivante', e.arret() == L['d3'], e.arret())
    e.cmd('f11', maj=True)
    e.ok('Maj+F11 : sorti dans main', [t.split(',')[0] for t, _c in e.appels()] == ['main'] and e.arret() in (L['m1'], L['m2']), (e.arret(), e.appels()))
    if e.arret() == L['m1']:
        e.cmd('f10')
    e.ok('a = 8', e.vals().get('a') == '8', e.vals())
    e.cmd('f11')
    for k in range(4, 1, -1):
        e.ok('récursion : fac, n = %d, %d appels' % (k, 6 - k), e.arret() == L['fi'] and e.vals().get('n') == str(k) and len(e.appels()) == 6 - k, (e.arret(), e.vals(), e.appels()))
        e.cmd('f11')
        e.ok('ligne du return récursif', e.arret() == L['fr'], e.arret())
        e.cmd('f11')
    e.ok('fac, n = 1 : cinq rangées (4 fac et main)', e.vals().get('n') == '1' and len(e.appels()) == 5, (e.vals(), e.appels()))
    # choisir une fonction appelante : ses variables, sa ligne en PALE
    yb = e.yb
    e.clic_z(20, yb + 16 + 16 * 2 + 8)
    e.images(8)
    z = e.zone()
    e.ok('clic sur le 3e appel : choisi, n = 3, ligne de son appel sur fond pâle', e.vals(z).get('n') == '3' and e.pale(z) == L['fr'] and e.appels(z)[2][1], (e.vals(z), e.pale(z), e.appels(z)))
    e.clic_z(20, yb + 16 + 16 * 4 + 8)
    e.images(8)
    z = e.zone()
    e.ok('clic sur main : ses locales, ligne m2 pâle', e.vals(z).get('a') == '8' and e.pale(z) == L['m2'], (e.vals(z), e.pale(z)))
    e.clic_z(20, yb + 16 + 8)
    e.images(8)
    e.cmd('f11', maj=True)
    e.ok('Maj+F11 dans la récursion : un seul niveau de moins', len(e.appels()) == 4 and e.appels()[0][0].startswith('fac'), e.appels())
    e.cmd('f10')
    e.ok('F10 ensuite : ne descend pas (même niveau, ou retour d\'un seul)', len(e.appels()) in (3, 4), e.appels())
    e.cmd('f5')
    total = 0
    a = 1 + 3 + 3
    b = (a + 1) + 6
    total = a + b
    e.ok('fin : code %d' % code_attendu(total), 'programme fini, code %d' % code_attendu(total) in e.texte_messages(), e.texte_messages())
    e.fermer_debug()
    # au hasard : F11 sur toute la trace
    e.ouvrir('HASARD')
    suivre_trace(e, [(x[0], x[1]) for x in h.trace], ('f11', False), len(h.trace) + 5, 'programme au hasard : F11 sur toute la trace (%d événements)' % len(h.trace))
    e.cmd('f5')
    e.ok('programme au hasard : code de retour %d (celui du petit interpréteur)' % h.code, 'programme fini, code %d' % code_attendu(h.code) in e.texte_messages(), e.texte_messages())


# ======================================================================================================
#  B04 : points d'arrêt au hasard
# ======================================================================================================
def prevoir(trace, points, depuis, comptes):
    """Le prochain arrêt après l'événement `depuis` avec les points {ligne: cond} ; comptes : passages par ligne. Rend l'indice, ou None."""
    for j in range(depuis + 1, len(trace)):
        l, sorte, _p, vis = trace[j]
        if sorte != 'i' or l not in points:
            continue
        c = points[l]
        if c is None:
            return j
        if c[0] == 'n':
            comptes[l] = comptes.get(l, 0) + 1
            if comptes[l] >= c[1] + (1 if FAUTE == 'passage' else 0):
                return j
            continue
        _o, nom, op, val = c
        if nom not in vis:
            continue
        a = vis[nom]
        if {'==': a == val, '!=': a != val, '<': a < val, '>': a > val}[op]:
            return j
    return None


def B04(n='B04', graine=40, voulu=30):
    """points d'arrêt au hasard : bonne ligne, bon passage, bonnes valeurs ; conditions == != < > et « au bout de N passages » ; posés et ôtés en route"""
    e = Essai(n)
    rng = random.Random((GRAINE or 0) + graine)
    progs = [prog_au_hasard((GRAINE or 0) + graine + 7 * k, minimum=120, maximum=500, taille=4, tours=5) for k in range(4)]
    f = {}
    for k, h in enumerate(progs):
        f.update(compiler('H%d' % k, h.source))
    e.demarrer(f)
    total = 0
    for k, h in enumerate(progs):
        if total >= voulu:
            break
        e.ouvrir('H%d' % k)
        for g in ('g0', 'g1', 'g2', 'g3'):
            e.suivre(g)
        # les lignes où poser : des instructions simples exécutées (pas les for, dont le nombre d'arrêts n'est pas fixé par le contrat)
        src = h.source.split('\n')
        fois = {}
        for l, s, _p, _v in h.trace:
            if s == 'i' and not src[l - 1].strip().startswith('for'):
                fois[l] = fois.get(l, 0) + 1
        lignes = sorted(fois)
        points, comptes, pos, stops, erreurs = {}, {}, 0, 0, 0     # pos = 0 : au départ on est déjà sur la première ligne de main

        def poser(l):
            if len(points) >= 6:
                return
            sorte = rng.choice(['simple', 'simple', 'cond', 'cond', 'n'])
            if sorte == 'simple':
                e.point(l)
                points[l] = None
            elif sorte == 'n':
                c = rng.randrange(1, min(fois[l], 6) + 1)
                e.condition(l, str(c))
                points[l] = ('n', c)
            else:
                nom = rng.choice(['g0', 'g1', 'g2', 'g3', 'x', 'y'])
                if any(nom not in v for ll, s, _p, v in h.trace if ll == l and s == 'i'):
                    nom = rng.choice(['g0', 'g1', 'g2', 'g3'])
                vus = [v[nom] for ll, s, _p, v in h.trace if ll == l and nom in v]
                val = rng.choice(vus) if vus else 0
                op = rng.choice(['==', '!=', '<', '>'])
                if not -9999 < val < 9999:
                    val = 0
                e.condition(l, '%s %s %d' % (nom, op, val))
                points[l] = ('c', nom, op, val)
        for l in rng.sample(lignes, min(4, len(lignes))):
            poser(l)
        marques = e.points()
        attendu_m = {l: (ORANGE if c else ROUGE) for l, c in points.items() if l in e.source()}
        e.ok('H%d : repères en marge : rouge, ou orange avec condition' % k, all(marques.get(l) == c for l, c in attendu_m.items()), (marques, attendu_m))
        par_prog = 0
        while total < voulu and par_prog < voulu // 2 + 5:
            # poser et ôter en route
            r = rng.random()
            if r < 0.12 and points:
                l = rng.choice(sorted(points))
                e.point(l)
                del points[l]
                comptes.pop(l, None)
                e.ok('H%d : F9 sur la ligne %d ôte le point' % (k, l), l not in e.points(), e.points())
            if r < 0.25 or not points:
                libres = [l for l in lignes if l not in points]
                if libres:
                    l = rng.choice(libres)
                    comptes.pop(l, None)
                    poser(l)
            j = prevoir(h.trace, points, pos, comptes)
            e.cmd('f5')
            z = e.zone()
            if j is None:
                bon = 'fini' in e.etat(z) and 'programme fini, code %d' % h.code in e.texte_messages(z)
                e.ok('H%d : plus d\'arrêt, le programme finit (code %d)' % (k, h.code), bon, (e.etat(z), e.arret(z), e.messages(z)[-3:], points))
                break
            l, _s, prof, vis = h.trace[j]
            v = e.vals(z)
            faux = {nom: (v[nom], val) for nom, val in vis.items() if nom in v and v[nom] != str(val)}
            a = e.appels(z)
            bon = e.arret(z) == l and not faux and len(a) == min(prof + 1, 7) and 'point d\'arrêt, ligne %d' % l in e.texte_messages(z)
            total += 1
            par_prog += 1
            stops += 1
            pos = j
            if not e.ok('H%d arrêt %d : ligne %d, %d valeurs, pile de %d%s' % (k, stops, l, len([x for x in vis if x in v]), prof + 1, '' if points[l] is None else ' ' + str(points[l][1:])),
                        bon, 'ligne vue %s ; écarts %s ; appels %s ; points %s ; messages %s' % (e.arret(z), faux, a, points, e.messages(z)[-2:])):
                erreurs += 1
                if erreurs > 2:
                    break
        e.fermer_debug()
    e.ok('%d arrêts sur des points au hasard' % total, total >= voulu * 9 // 10, total)


def B05():
    """points d'arrêt au hasard, deuxième lot"""
    B04('B05', 500)


def B05b():
    """points d'arrêt au hasard, troisième lot"""
    B04('B05b', 900)


def B05c():
    """points d'arrêt au hasard, quatrième lot"""
    B04('B05c', 1300)


def B05d():
    """points d'arrêt au hasard, cinquième lot"""
    B04('B05d', 1700)


def B06():
    """points d'arrêt au hasard, sixième lot"""
    B04('B06', 2100)


def B06b():
    """points d'arrêt au hasard, septième lot (en tout : plus de 200 arrêts)"""
    B04('B06b', 2500)


# ======================================================================================================
#  B07 : les variables
# ======================================================================================================
VARS = r'''#include "irx.h"
struct p { int x; int y; char nom[4]; };
int gi = -5;
unsigned gu = 65000;
char gc = 'A';
char *gs = "bonjour";
char tc[6] = "salut";
int tab[5] = {1, 2, 3, 4, 5};
struct p st = {1, 2, "ab"};
struct p *ps;
int *pi;
int (*pf)(int);
int dbl(int v) {
    static int combien;
    combien++;                          //@st
    v = v + 0;                          //@st2
    return v * 2;                       //@dret
}
int main() {
    int a, *q, t[3], jamais;
    a = 7;                              //@m1
    q = &a;                             //@m2
    t[0] = 10; t[1] = 20; t[2] = 30;    //@m3
    gs = gs + 0;
    ps = &st;                           //@m4
    pi = &tab[2];                       //@m5
    pf = dbl;                           //@m6
    a = dbl(a);                         //@m7
    a = a + gi;                         //@m8
    printf("%d %d %d %d\n", a, gi, tab[1], st.y);   //@pr
    printf("%c %s %u %d\n", gc, tc, gu, *q);        //@pr2
    return a;                           //@fin
}
'''


GLOBALES = {    # des programmes ordinaires : une globale qui sert, rien d'autre de particulier
    'GLOB1': '#include "irx.h"\nint g = 3;\nint v(int x) { return x; }\nint main() {\n    int a;\n    a = v(1);\n    return a + g;          //@ici\n}\n',
    'GLOB2': '#include "irx.h"\nint g = 3;\nint t[4];\nint v(int x) { return x; }\nint main() {\n    int a;\n    a = v(1);\n    return a + g;          //@ici\n}\n',
    'GLOB3': '#include "irx.h"\nint g;\nint w = 1;\nint v(int x) { return x; }\n' 'int main() {\n    g = v(2) + w;\n    return g;          //@ici\n}\n',
}


def B07():
    """variables : globales, locales, paramètres, static, tableaux, struct, pointeurs, chaînes, caractères ; décimal, hexadécimal, caractère ; écriture ; rouge"""
    e = Essai('B07')
    L = lignes_de(VARS)
    p = compiler('VARS', VARS)
    for nom, src in GLOBALES.items():
        p.update(compiler(nom, src))
    e.demarrer(p)
    for nom in GLOBALES:
        e.ouvrir(nom)
        e.point(lignes_de(GLOBALES[nom])['ici'])
        e.cmd('f5')
        e.suivre('g')
        e.ok('%s : la globale g se lit (= 3)' % nom, e.vals().get('g') == '3', (e.variables(), GLOBALES[nom]))
        e.fermer_debug()
    e.ouvrir('VARS')
    e.point(L['m7'])
    e.cmd('f5')
    e.exiger('arrêt avant dbl(a)', e.arret() == L['m7'], (e.arret(), e.messages()))
    v = e.vals()
    e.ok('locales : a = 7', v.get('a') == '7', v)
    e.ok('locale tableau t = {10, 20, 30}', v.get('t') == '{10, 20, 30}', v)
    e.ok('locale jamais écrite : -23131', v.get('jamais') == '-23131', v)
    e.ok('locale pointeur q : 0x…', re.fullmatch('0x[0-9A-F]{4}', v.get('q', '')), v)
    attendus = [('gi', r'-5'), ('gu', r'65000'), ('gc', r"65 'A'"), ('gs', r'0x[0-9A-F]{4} "bonjour"'), ('tc', r'"salut"'), ('tab', r'\{1, 2, 3, 4, 5\}'),
                ('st', r'\{1, 2, "ab"\}'), ('st.y', r'2'), ('st.nom', r'"ab"'), ('ps->x', r'1'), ('(*ps).y', r'2'), ('*pi', r'3'), ('pi', r'0x[0-9A-F]{4}'),
                ('pf', r'0x[0-9A-F]{4} dbl'), ('tab[a]', r'.*'), ('tc[1]', r"97 'a'"), ('*q', r'7')]
    for k in range(0, len(attendus), 6):
        lot = attendus[k:k + 6]
        for n, _r in lot:
            e.suivre(n)
        v = e.vals()
        for n, r in lot:
            if n == 'tab[a]':
                e.ok('tab[a] avec a = 7 : hors du tableau, pas de plantage', n in v or any(x.startswith(n) for x in v), v)
                continue
            e.ok('%s = %s' % (n, r.replace('\\', '')), n in v and re.fullmatch(r, v[n]), (n, v.get(n)))
        for n, _r in lot:
            if n != 'gi':
                e.cliquer_var(n)
                e.touche(HID['suppr'])
                e.images(5)
    e.ok('Suppr : les variables suivies sont enlevées', [x[0] for x in e.variables() if x[0] in dict(attendus)] == ['gi'], e.variables())
    # erreurs
    for n, msg in (('zzz', '?'), ('*a', '? pas un pointeur'), ('st.z', '? champ inconnu'), ('t[', '? mal écrit')):
        e.suivre(n)
        txt = ' | '.join(t if val is None else '%s = %s' % (t, val) for t, val, _c, _f in e.variables())
        if n == 'zzz':
            e.ok('variable inconnue : « zzz ? »', any(t == 'zzz ?' or (t == 'zzz' and val == '?') for t, val, _c, _f in e.variables()), txt)
        else:
            e.ok('%s : « %s »' % (n, msg), any(msg in (val or t) for t, val, _c, _f in e.variables() if t.startswith(n)), txt)
        k = [t for t, _v, _c, _f in e.variables()]
        nom = next((x for x in k if x.startswith(n)), None)
        if nom:
            e.cliquer_var(nom)
            e.touche(HID['suppr'])
            e.images(5)
    # hexadécimal et caractère
    e.cliquer_var('gi')
    e.ok('variable choisie : blanc sur bleu', any(n == 'gi' and c == BLANC and f == BLEU for n, _v, c, f in e.variables()), e.variables())
    e.touche(HID['f2'])
    e.images(6)
    e.ok('F2 : gi en hexadécimal 0xFFFB', e.vals().get('gi', '').upper() == '0XFFFB', e.vals())
    e.touche(HID['f2'])
    e.images(6)
    e.ok('F2 encore : gi en caractère', e.vals().get('gi') not in (None, '-5', '0xFFFB'), e.vals())
    e.note('gi = -5 en caractère : « %s »' % e.vals().get('gi'))
    e.touche(HID['f2'])
    e.images(6)
    e.ok('F2 une troisième fois : décimal', e.vals().get('gi') == '-5', e.vals())
    e.cliquer_var('a')
    e.touche(HID['f2'])
    e.images(8)
    e.ok('F2 sur une locale : elle devient une variable suivie, en hexadécimal', e.variables()[0][0] in ('gi', 'a') and any(n == 'a' and val.upper() == '0X0007' for n, val, _c, _f in e.variables() if val), e.variables())
    e.cliquer_var('a')
    e.touche(HID['suppr'])
    e.images(5)
    # écriture
    e.ecrire_var('a', '100')
    e.ok('écrire a = 100', e.vals().get('a') == '100', e.vals())
    e.ecrire_var('gi', '-3')
    e.ok('écrire gi = -3', e.vals().get('gi') == '-3', e.vals())
    e.suivre('tab[1]')
    e.ecrire_var('tab[1]', '0x1F')
    e.ok('écrire tab[1] = 0x1F : 31', e.vals().get('tab[1]') == '31', e.vals())
    e.suivre('gc')
    e.ecrire_var('gc', "'Z'")
    e.ok("écrire gc = 'Z'", e.vals().get('gc') == "90 'Z'", e.vals())
    e.suivre('st.y')
    e.ecrire_var('st.y', 'a')
    e.ok('écrire st.y = a (une autre variable) : 100', e.vals().get('st.y') == '100', e.vals())
    # Échap abandonne
    e.cliquer_var('gi')
    e.touche(HID['entree'])
    e.images(4)
    e.ok('Entrée sur une variable : la question « gi = » dans la ligne d\'état, sur blanc', e.etat().startswith('gi =') and int(e.zone()[e.h - 16, e.w - 12]) == BLANC, e.etat())
    e.taper('999')
    e.touche(HID['echap'])
    e.images(8)
    e.ok('Échap : rien n\'est changé', e.vals().get('gi') == '-3' and 'arrêté' in e.etat(), (e.vals(), e.etat()))
    # le static, le paramètre, le rouge
    e.cmd('f11')
    e.ok('F11 : dans dbl, v = 100 (la valeur écrite a son effet)', e.arret() == L['st'] and e.vals().get('v') == '100', (e.arret(), e.vals()))
    e.ok('static : combien = 0', e.vals().get('combien') == '0', e.vals())
    e.cmd('f10')
    r = {n: c for n, _v, c, _f in e.variables()}
    e.ok('combien = 1, en rouge ; v ne change pas, en noir', e.vals().get('combien') == '1' and r.get('combien') == ROUGE and r.get('v') == NOIR, e.variables())
    e.cmd('f10')
    r = {n: c for n, _v, c, _f in e.variables()}
    e.ok('au pas d\'après, combien n\'est plus rouge', r.get('combien') == NOIR, e.variables())
    e.cmd('f11', maj=True)
    if e.arret() == L['m7']:
        e.cmd('f10')
    e.ok('a = 200 après dbl', e.vals().get('a') == '200', e.vals())
    e.cmd('f5')
    m = [t.strip() for t, _c in e.messages()]
    e.ok('les écritures ont leur effet : printf « 197 -3 31 100 »', '197 -3 31 100' in m, m)
    e.ok('printf « Z salut 65000 197 » (q pointe sur a)', 'Z salut 65000 197' in m, m)
    e.ok('fin : code %d' % code_attendu(197), 'programme fini, code %d' % code_attendu(197) in m, m)
    e.cmd('f5', maj=True)
    e.ok('Maj+F5 : valeurs de départ (gi = -5), point d\'arrêt et variables suivies gardés', e.vals().get('gi') == '-5' and e.points() == {L['m7']: ROUGE} and 'st.y' in e.vals(), (e.vals(), e.points()))


# ======================================================================================================
#  B08 : les fautes du §4
# ======================================================================================================
FAUTES = r'''#include "irx.h"
int g, zero;
int *nul;
void (*fn)(void);
int plonge(int n) {
    int t[32];
    t[0] = n;
    return plonge(n + 1) + t[0];        //@pile
}
void faute(int q) {
    int x;
    x = 0;
    if (q == 'a') g = 5 / zero;         //@a
    if (q == 'b') g = 5 % zero;         //@b
    if (q == 'c') g = *nul;             //@c
    if (q == 'd') *nul = 3;             //@d
    if (q == 'e') g = *(int *)0x2000;   //@e
    if (q == 'f') *(int *)0x9000 = 1;   //@f
    if (q == 'g') { fn = (void (*)(void))0x1234; fn(); }    //@g
    if (q == 'h') asm(".word 0xD002");  //@h
    if (q == 'i') g = plonge(0);        //@i
    if (q == 'j') *(int *)0xC005 = 1;   //@j
    if (q == 'k') dossier_courant((char *)0x2000, 16);      //@k
    g = x;
}
void boucle(int q) {
    int k, x;
    x = 0;
    for (k = 0; k < 6; k++) {
        if (k == 3) {
            if (q == 'a') g = 5 / zero;         //@A
            if (q == 'c') g = *nul;             //@C
            if (q == 'd') nul[1] = 3;           //@D
            if (q == 'e') g = *(int *)0x2000;   //@E
            if (q == 'g') { fn = (void (*)(void))0x1234; fn(); }    //@G
            if (q == 'i') g = plonge(0);        //@I
        }
        x = x + k;
    }
    g = x;
}
void n2(int m, int q) {
    int u;
    u = m;
    if (m == 0) faute(q);               //@n2
    else n2(m - 1, q);                  //@n2r
    g = u;
}
int main() {
    char a[8];
    int q, mode;
    lire_arguments(a, 8);
    mode = a[0]; q = a[1];
    if (mode == '1') faute(q);          //@m1
    if (mode == '2') boucle(q);         //@m2
    if (mode == '3') n2(2, q);          //@m3
    return 0;
}
'''
MESSAGES_FAUTE = {'a': 'division par zéro', 'b': 'division par zéro', 'c': 'accès à 0x0000', 'd': 'accès à 0x000[01]', 'e': 'accès à 0x2000',
                  'f': 'accès à 0x9000', 'g': 'saut à 0x1234', 'h': 'saut à 0x[0-9A-F]{4}', 'i': 'pile pleine', 'j': 'accès à 0xC005', 'k': 'accès à 0x2000'}


def essai_faute(e, L, mode, q, premier):
    e.ouvrir('FAUTES %s%s' % (mode, q))
    e.cmd('f5', max_images=1500)
    z = e.zone()
    rouges = ' '.join(t.strip() for t, c in e.messages(z) if c == ROUGE)
    ctx = {'1': 'faute', '2': 'boucle', '3': 'faute'}[mode]
    rep = q.upper() if mode == '2' else q
    ligne = L[rep] + (1 if FAUTE == 'faute' else 0)
    fonction = ctx
    pile = {'1': ['faute', 'main'], '2': ['boucle', 'main'], '3': ['faute', 'n2', 'n2', 'n2', 'main']}[mode]
    if q == 'i':
        ligne = L['pile'] + (1 if FAUTE == 'faute' else 0)
        fonction = 'plonge'
    att = r'%s(, dans \w+)?, ligne %d de FAUTES\.C, dans %s' % (MESSAGES_FAUTE[q], ligne, fonction)
    if q == 'i':                          # l'entrée de plonge (« { ») peut être la ligne de la faute
        att = r'pile pleine, ligne \d+ de FAUTES\.C, dans plonge'
    nom = {'1': 'dans une fonction', '2': 'dans une boucle', '3': 'dans des appels imbriqués'}[mode]
    e.ok('%s %s : « %s, ligne %d, dans %s » en rouge' % (MESSAGES_FAUTE[q], nom, q, ligne, fonction), re.search(att, rouges, re.I), rouges or e.messages(z))
    a = [t for t, _c in e.appels(z)]
    noms = [t.split(',')[0] for t in a]
    if q == 'i':
        e.ok('  pile des appels : plonge en tête, plusieurs niveaux', noms[:3] == ['plonge'] * 3, a)
    elif q == 'k':                        # la faute est dans la fonction de bibliothèque qui appelle le noyau : la pile peut la nommer
        e.ok('  pile des appels : faute puis main', [x for x in noms if x != 'dossier_courant'] == ['faute', 'main'], a)
    else:
        attendu_lignes = {'1': [ligne, L['m1']], '2': [ligne, L['m2']], '3': [ligne, L['n2'], L['n2r'], L['n2r'], L['m3']]}[mode]
        e.ok('  pile des appels et leurs lignes : %s' % list(zip(pile, attendu_lignes)), a == ['%s, ligne %d' % x for x in zip(pile, attendu_lignes)], a)
        e.ok('  la ligne fautive est montrée en jaune', e.arret(z) == ligne, e.arret(z))
        v = e.vals(z)
        if mode != '2':
            e.ok('  les variables restent lisibles (x = 0)', v.get('x') == '0', v)
        else:
            e.ok('  les variables restent lisibles (k = 3, x = 3)', v.get('k') == '3' and v.get('x') == '3', v)
    e.cmd('f10', attendre=False)
    e.images(15)
    vivant = e.place in e.places()
    e.ok('  après la faute, F10 ne tue rien', vivant, (e.places(), e.b.uart()[-200:]))
    e.cmd('f5', maj=True)
    z = e.zone()
    e.ok('  Maj+F5 : recommencé, au début de main', 'arrêté' in e.etat(z) and [t.split(',')[0] for t, _c in e.appels(z)] == ['main'], (e.etat(z), e.appels(z)))
    if premier:
        e.cmd('f5')
        rouges = ' '.join(t.strip() for t, c in e.messages() if c == ROUGE)
        e.ok('  F5 après Maj+F5 : la même faute', re.search(att, rouges, re.I), rouges)
    e.fermer_debug()


def B08():
    """les fautes du §4 dans une fonction : division, accès nul, hors mémoire, code, saut, instruction réservée, pile ; l'IM-1 vit après"""
    e = Essai('B08')
    L = lignes_de(FAUTES)
    e.demarrer(compiler('FAUTES', FAUTES))
    m0 = e.memoire()
    for k, q in enumerate('abcdefghijk'):
        essai_faute(e, L, '1', q, k == 0)
    m1 = e.memoire()
    e.ok('après onze fautes, toute la mémoire est rendue', m0[:3] == m1[:3], (m0, m1))


def B09():
    """les fautes du §4 dans une boucle et dans des appels imbriqués"""
    e = Essai('B09')
    L = lignes_de(FAUTES)
    e.demarrer(compiler('FAUTES', FAUTES))
    for q in 'acdegi':
        essai_faute(e, L, '2', q, False)
    for q in 'acdgi':
        essai_faute(e, L, '3', q, False)


# ======================================================================================================
#  B10 : boucle infinie, F6, getchar, sorties
# ======================================================================================================
INFINI = r'''#include "irx.h"
int n;
int main() {
    int i;
    i = 0;                      //@d
    while (1) {                 //@w
        i++;                    //@i
        n = i;                  //@n
    }
}
'''
GETC = r'''#include "irx.h"
int main() {
    int c, n;
    n = 0;
    puts("pret");
    while ((c = getchar()) != '.' && c != -1) {     //@g
        printf("lu %c\n", c);                       //@l
        n++;
    }
    printf("fini %d %x %5d|%04x\n", n, 255, 42, 26);
    return 42;                                      //@ret
}
'''
FEN = r'''#include "irx.h"
int main() {
    int f, n; struct evt e;
    f = fenetre("Essai F6", 200, 100);
    images(f, 1);
    n = 0;
    while (evenement(f, &e) != FERMER) {
        n++;                            //@n
        effacer(f, BLEU);
        montrer(f);
    }
    return n;                           //@ret
}
'''


def B10():
    """boucle infinie arrêtée par F6 ; F6 et point d'arrêt dans un programme à fenêtre ; getchar() ; sorties de printf ; code de retour ; F6 pendant getchar()"""
    e = Essai('B10')
    p = {}
    for n, s in (('INFINI', INFINI), ('GETC', GETC), ('FEN', FEN)):
        p.update(compiler(n, s))
    e.demarrer(p)
    L = lignes_de(INFINI)
    e.ouvrir('INFINI')
    e.cmd('f5', attendre=False)
    e.images(120)
    z = e.zone()
    e.ok('boucle infinie : « le programme tourne (F6 : l\'arrêter) »', e.etat(z) == "le programme tourne (F6 : l'arrêter)", e.etat(z))
    e.ok('en marche : « F6 Arrêter » noir, « F10 Ligne » gris', lire_bouton(z, 116, 10) == ('F6 Arrêter', NOIR) and lire_bouton(z, 208, 9) == ('F10 Ligne', SOMBRE),
         (lire_bouton(z, 116, 10), lire_bouton(z, 208, 9)))
    t0 = time.time()
    e.touche(HID['f6'])
    e.images(10)
    z = e.stable()
    m = e.texte_messages(z)
    e.ok('F6 arrête tout de suite : « arrêté, ligne N de INFINI.C, dans main »', re.search(r'arrêté, ligne (%d|%d|%d) de INFINI\.C, dans main' % (L['w'], L['i'], L['n']), m), m)
    v1 = e.vals(z).get('i')
    e.ok('les variables se lisent : i a tourné', v1 not in (None, '0', '-23131'), v1)
    e.cmd('f10')
    e.ok('F10 après F6 : avance dans la boucle', e.arret() in (L['w'], L['i'], L['n']), e.arret())
    e.cmd('f5', attendre=False)
    e.images(60)
    e.cmd('f5', maj=True, attendre=False)
    e.images(60)
    e.stable()
    e.ok('Maj+F5 pendant que ça tourne : recommencé', 'arrêté' in e.etat() and e.vals().get('i') == '-23131', (e.etat(), e.vals()))
    e.cmd('f5', attendre=False)
    e.images(60)
    avant = e.memoire()
    e.ok('boucle infinie : le noyau répond (le pilote vit)', avant[0] > 0, avant)
    e.ok('la fenêtre se ferme pendant que le programme tourne', e.fermer_debug(), e.places())
    # le programme à fenêtre : F6 quand c'est SA fenêtre qui a le clavier
    L = lignes_de(FEN)
    e.ouvrir('FEN')
    e.cmd('f5', attendre=False)
    for _ in range(100):
        e.images(5)
        if len(e.fenetres()) >= 2:
            break
    fs = [f for f in e.fenetres() if f[2] < 640]
    e.exiger('la fenêtre du programme s\'ouvre', len(fs) == 1, e.fenetres())
    x, y, l, h = fs[0][:4]
    e.clic(x + l // 2, y + 10)
    e.images(20)
    e.ok('elle est peinte en bleu par le programme', int(e.ecran()[y + 60, x + 100]) == BLEU, int(e.ecran()[y + 60, x + 100]))
    e.touche(HID['f6'])
    e.images(10)
    z = e.stable()
    e.ok('F6 dans la fenêtre du programme : arrêté', 'arrêté ligne' in e.etat(z) or 'arrêté dans' in e.etat(z), e.etat(z))
    e.note('F6 en attente d\'événement : « %s »' % e.etat(z))
    e.ok('à l\'arrêt, la fenêtre du débogueur repasse devant', int(e.ecran()[e.zy + 30, e.zx + 700]) != BLEU and e.arret(z) is not None or 'arrêté' in e.etat(z), e.etat(z))
    e.choisir(L['n'])
    e.cmd('f9', attendre=False)
    e.images(8)
    e.cmd('f5')
    n1 = e.vals().get('n')
    e.ok('point d\'arrêt dans la boucle d\'un programme à fenêtre : arrêt ligne %d' % L['n'], e.arret() == L['n'] and (n1 or '').isdigit(), (e.arret(), n1, e.etat()))
    e.cmd('f5')
    n2 = e.vals().get('n')
    e.ok('F5 : arrêt à l\'image suivante, n a avancé de 1', e.arret() == L['n'] and (n2 or '').isdigit() and int(n2) == int(n1 or 0) + 1, (n1, n2, e.etat()))
    e.fermer_debug()
    e.images(10)
    e.ok('fermer le débogueur ferme la fenêtre du programme', not e.fenetres(), e.fenetres())
    # getchar et sorties
    L = lignes_de(GETC)
    e.place = e.lancer('DEBUG.IRX', 'GETC', lien=1)
    for _ in range(100):
        e.images(5)
        fs = [f for f in e.fenetres() if f[2] >= 640]
        if fs:
            break
    e.zx, e.zy, e.w, e.h = fs[0][0] + 5, fs[0][1] + 22, fs[0][2] - 10, fs[0][3] - 27
    e.stable()
    e.cmd('f5', attendre=False)
    e.images(60)
    e.ok('puts() avant getchar() : dans les messages', 'pret' in [t.strip() for t, _c in e.messages()], e.messages())
    # F6 pendant que le programme attend une entrée
    e.touche(HID['f6'])
    e.images(30)
    st = e.etat()
    e.ok('F6 pendant getchar() : le programme est arrêté (rapport 38 §3 : « arrêter tout de suite »)', 'arrêté' in st, 'état : %r' % st)
    if 'arrêté' in st:
        e.cmd('f5', attendre=False)
        e.images(20)
    n = e.ordre(6, 3, chaines=('ab.',))
    e.ok('le pilote donne « ab. » à l\'entrée', n == 3, n)
    e.images(80)
    e.stable()
    if 'arrêté' in e.etat():                      # le F6 gardé pendant l'attente : on repart
        e.cmd('f5', attendre=False)
        e.images(80)
        e.stable()
    m = [t.strip() for t, _c in e.messages()]
    e.ok('getchar() lit ; printf %c : « lu b » dans les messages, « lu a » dans la sortie', 'lu b' in m and 'lu a\n' in e.sortie_enfant(), (m, e.sortie_enfant()))
    e.ok('printf %%d %%x %%5d %%04x', 'fini 2 ff    42|001a' in m, m)
    e.ok('« programme fini, code %d »' % code_attendu(42), 'programme fini, code %d' % code_attendu(42) in m, m)
    s = e.sortie_enfant()
    e.ok('ce qu\'il écrit va aussi à son parent (rapport 38 §7)', 'pret\nlu a\nlu b\nfini 2 ff    42|001a\n' in s, repr(s))


# ======================================================================================================
#  B11 et B12 : les programmes à fenêtres
# ======================================================================================================
def compiler_app(nom, source):
    src = open(os.path.join(IRCH, 'apps', source), encoding='latin-1').read()
    return compiler(nom, src, inclure=(os.path.join(IRCH, 'apps'),))


def fenetre_prog(e, max_images=900):
    for _ in range(max_images // 5):
        e.images(5)
        fs = [f for f in e.fenetres() if f[2] != 826]
        if fs:
            return fs[-1]
    raise Abandon('pas de fenêtre du programme : %s, UART %r' % (e.fenetres(), e.b.uart()[-200:]))


def zone_de(e, f):
    x, y, l, h = f[:4]
    img = e.ecran()
    return img[y + 22:y + h - 5, x + 5:x + l - 5].copy()


def calme(e, f, max_images=600):
    prec, n = None, 0
    egal = 0
    while n < max_images:
        e.images(8)
        n += 8
        z = zone_de(e, f)
        egal = egal + 1 if prec is not None and np.array_equal(z, prec) else 0
        if egal >= 2:
            return z
        prec = z
    return prec


def parcours(e, f, gestes):
    """Les gestes (x, y, bouton) ou un caractère, dans la zone utile de f ; rend l'image de la zone après chacun."""
    x0, y0 = f[0] + 5, f[1] + 22
    r = [calme(e, f)]
    for g in gestes:
        if isinstance(g, str):
            e.car(g)
        else:
            e.clic(x0 + g[0], y0 + g[1], g[2] if len(g) > 2 else 1)
        r.append(calme(e, f))
    return r


def comparer(e, nom, cmd_nom, cmd_ligne, gestes, fichiers):
    """Sans le débogueur, puis sous lui : mêmes images."""
    e.lancer(cmd_nom + '.IRX', cmd_ligne)
    f = fenetre_prog(e)
    ref = parcours(e, f, gestes)
    p = [k for k, v in e.places().items() if v.startswith(cmd_nom)][0]
    e.ordre(3, p, 1)
    e.images(20)
    e.ok('%s : sans débogueur, des images différentes au fil des gestes' % nom, len({a.tobytes() for a in ref}) >= 3, len({a.tobytes() for a in ref}))
    e.ouvrir(('%s %s' % (cmd_nom, cmd_ligne)).strip())
    e.cmd('f5', attendre=False)
    g = fenetre_prog(e)
    e.ok('%s sous le débogueur : fenêtre de la même taille' % nom, g[2:4] == f[2:4], (f, g))
    calme(e, g)
    vu = parcours(e, g, gestes)
    if FAUTE == 'ecran':
        ref[1][5, 5] ^= 0xFFFF
    for k, (a, b) in enumerate(zip(ref, vu)):
        d = int((a != b).sum()) if a.shape == b.shape else -1
        e.ok('%s : après %d geste(s), même image que sans débogueur' % (nom, k), d == 0, '%d pixels différents ; geste %s' % (d, gestes[k - 1] if k else None))
    return g


def B11():
    """Calculatrice : même écran sous le débogueur, à la même suite de gestes ; kill -9 rend tout"""
    e = Essai('B11')
    p = compiler_app('CALC', 'calc.c')
    e.demarrer(p)
    m0 = e.memoire()
    e.lancer('CALC.IRX', '')
    f = fenetre_prog(e)
    l, h = f[2] - 10, f[3] - 27
    calme(e, f)
    e.ordre(3, [k for k, v in e.places().items() if v.startswith('CALC')][0], 1)
    e.images(20)
    rng = random.Random(GRAINE or 5)
    gestes = [(rng.randrange(8, l - 8), rng.randrange(h // 4, h - 8)) for _ in range(12)] + ['1', '2', '+', '3', '4', '=']
    e.note('Calculatrice : zone %d x %d, gestes %s' % (l, h, gestes))
    comparer(e, 'Calculatrice', 'CALC', '', gestes, p)
    e.ok('le programme tourne toujours', 'tourne' in e.etat(), e.etat())
    e.ordre(3, e.place, 1)
    e.images(30)
    e.ok('kill -9 du débogueur : plus de place CALC ni DEBUG', not any(v.startswith(('DEBUG', 'CALC')) for v in e.places().values()), e.places())
    e.ok('kill -9 : les deux fenêtres sont fermées', not e.fenetres(), e.fenetres())
    m1 = e.memoire()
    e.ok('kill -9 : la mémoire est rendue (places, fenêtres, blocs)', m1[:3] == m0[:3], (m0, m1))


def B12():
    """Démineur sous le débogueur (graine 7), Vague ouverte à côté : mêmes images ; fermer par la fenêtre du programme ; mémoire rendue"""
    e = Essai('B12')
    p = compiler_app('MINES', 'mines.c')
    e.demarrer(p, apps=('VAGUE.IRX',))
    m0 = e.memoire()
    e.lancer('VAGUE.IRX', '')
    v = fenetre_prog(e)
    e.images(30)
    e.lancer('MINES.IRX', '7')
    for _ in range(100):
        e.images(5)
        fs = [f for f in e.fenetres() if f[:4] != v[:4]]
        if fs:
            break
    f = fs[0]
    l, h = f[2] - 10, f[3] - 27
    calme(e, f)
    e.ordre(3, [k for k, n in e.places().items() if n.startswith('MINES')][0], 1)
    e.images(20)
    gestes = [(l // 2, h // 2 + 10), (20, h - 20), (l - 20, h - 20, 2), (l // 2 + 40, h // 2 + 40), (20, 60), (l - 30, 70)]
    e.note('Démineur 7 : zone %d x %d, gestes %s' % (l, h, gestes))
    # sans débogueur
    e.lancer('MINES.IRX', '7')
    for _ in range(100):
        e.images(5)
        fs = [x for x in e.fenetres() if x[2:4] == f[2:4] and x[:4] != v[:4]]
        if fs:
            break
    ref = parcours(e, fs[0], gestes)
    e.ordre(3, [k for k, n in e.places().items() if n.startswith('MINES')][0], 1)
    e.images(20)
    e.ouvrir('MINES 7')
    e.cmd('f5', attendre=False)
    for _ in range(150):
        e.images(5)
        fs = [x for x in e.fenetres() if x[2:4] == f[2:4]]
        if fs:
            break
    e.exiger('MINES 7 ouvre sa fenêtre sous le débogueur, Vague à côté', fs, e.fenetres())
    g = fs[0]
    z0 = e.zone().copy()
    vg1 = zone_de(e, v)
    calme(e, g)
    vu = parcours(e, g, gestes)
    del z0
    if FAUTE == 'ecran':
        ref[1][5, 5] ^= 0xFFFF
    e.ok('Démineur : des images différentes au fil des gestes', len({a.tobytes() for a in ref}) >= 3, len({a.tobytes() for a in ref}))
    for k, (a, b) in enumerate(zip(ref, vu)):
        d = int((a != b).sum()) if a.shape == b.shape else -1
        e.ok('Démineur : après %d geste(s), même image (arguments « 7 » transmis)' % k, d == 0, '%d pixels différents ; geste %s' % (d, gestes[k - 1] if k else None))
    a = zone_de(e, v)
    e.images(20)
    b = zone_de(e, v)
    e.ok('Vague, ouverte à côté, continue de s\'animer', not np.array_equal(a, b) or not np.array_equal(vg1, b), 'image figée')
    e.clic(g[0] + 14, g[1] + 11)
    e.images(20)
    e.clic(g[0] + 38, g[1] + 49)          # « Fermer » du menu de la fenêtre
    e.images(60)
    e.stable()
    e.ok('case de fermeture du Démineur : « programme fini », sa fenêtre est fermée', 'fini' in e.etat() and not [x for x in e.fenetres() if x[2:4] == f[2:4]], (e.etat(), e.fenetres()))
    e.ok('fermer le débogueur', e.fermer_debug(), e.places())
    e.ordre(3, [k for k, n in e.places().items() if n.startswith('VAGUE')][0], 1)
    e.images(30)
    m1 = e.memoire()
    e.ok('fenêtres fermées et mémoire rendue', not e.fenetres() and m0[:3] == m1[:3], (e.fenetres(), m0, m1))


# ======================================================================================================
#  B13 : les limites du §5 et le .SYM
# ======================================================================================================
def prog(corps, avant=''):
    return '#include "irx.h"\n%sint main() {\n%s\n    return 0;\n}\n' % (avant, corps)


LIMITES = {
    'OUTIL': (prog('    char s[8];\n    outil("x.imx", s, 8);'), r'outil\(\) ou plein\(\) : pas sous le débogueur(, dans \w+)?, ligne 4 de OUTIL\.C, dans main'),
    'PLEIN': (prog('    char s[8];\n    plein("x.imx", s, 8);'), r'outil\(\) ou plein\(\) : pas sous le débogueur(, dans \w+)?, ligne 4 de PLEIN\.C, dans main'),
    'BQ4': (prog('    int b;\n    b = banque(4);'), r'banque\(4\) : sous le débogueur, banque\(0\) à banque\(3\) seulement(, dans \w+)?, ligne 4 de BQ4\.C, dans main'),
    'BQ13': (prog('    int b;\n    b = banque(13);'), r'banque\(13\) : sous le débogueur, banque\(0\) à banque\(3\) seulement(, dans \w+)?, ligne 4 de BQ13\.C'),
    'BANK0': (prog('    *(int *)0xF0B0 = 60;'), r'BANK0 = 60 : pas une banque du programme, ligne 3 de BANK0\.C'),
}


def registre_bank0():
    t = open(os.path.join(IRCH, 'lib', 'im1.h'), encoding='latin-1').read()
    m = re.search(r'\bBANK0\b\s*(?:\(\*\(volatile (?:unsigned|int) \*\))?\s*\(?\*?\(?(?:volatile )?(?:unsigned |int )?\*?\)?\s*(0x[0-9A-Fa-f]+)', t)
    return int(m.group(1), 16) if m else None


def message_depart(e, args, motif, titre):
    e.ouvrir(args, attendre=False)
    for _ in range(300):
        e.images(4)
        z = e.zone()
        if re.search(motif, e.texte_messages(z) + ' ' + e.etat(z), re.I):
            break
    z = e.zone()
    e.ok(titre, re.search(motif, e.texte_messages(z), re.I), (e.messages(z), e.etat(z)))
    return z


def B13():
    """les limites du §5 ont chacune un message clair ; .SYM absent, d'une autre fabrication, abîmé ; programme ou source absent"""
    e = Essai('B13')
    b0 = registre_bank0()
    f = {}
    lim = dict(LIMITES)
    if b0:
        lim['BANK0'] = (prog('    *(int *)0x%04X = 60;' % b0), lim['BANK0'][1])
    else:
        del lim['BANK0']
    for n, (s, _m) in lim.items():
        f.update(compiler(n, s))
    ok = compiler('BASE', BASE)
    autre = compiler('BASE', BASE.replace('int g = 3;', 'int g = 3;\nint h(int z) { return z * 3 + g; }').replace('s + g', 's + h(g)'))
    f.update(ok)
    base_sym = ok['BASE.SYM']
    for n, sym in (('SANS', None), ('AUTRE', autre['BASE.SYM']), ('VIDE', b''), ('BRUIT', bytes(random.Random(3).randbytes(700))),
                   ('COUPE', base_sym[:len(base_sym) // 2]), ('TORDU', base_sym.replace(b':', b';').replace(b'@', b'?'))):
        f[n + '.IRX'] = ok['BASE.IRX']
        f[n + '.C'] = ok['BASE.C']
        if sym is not None:
            f[n + '.SYM'] = sym
    f['DEUXB.IRX'] = ok['BASE.IRX']
    f['DEUXB.SYM'] = ok['BASE.SYM']
    f['DEUXB.BK2'] = b'\0' * 64
    f['PASIRX.IRX'] = b'ceci n\'est pas un programme\n'
    f['SANSC.IRX'] = ok['BASE.IRX']
    f['SANSC.SYM'] = ok['BASE.SYM'].replace(b'BASE.C', b'PAS.C')
    banques = ('#include "irx.h"\n#include "banques.h"\nint t[4], u[4];\nint main() {\n    int b;\n    for (b = 0; b < 4; b++) { t[0] = 100 + b; ecrire_banque(banque(b), 8, t, 1); }\n'
               '    for (b = 0; b < 4; b++) { lire_banque(banque(b), 8, u, 1); printf("%d ", u[0]); }\n    return 0;\n}\n')
    f.update(compiler('BANQUES', banques))
    f.update(compiler('GRAND', '#include "irx.h"\nint main() {\n' + ('// ' + 'x' * 96 + '\n') * 360 + '    printf("x");\n    return 4;\n}\n'))
    creux = '#include "irx.h"\nint creux(int n) {\n    if (n == 0) return 0;          //@fond\n    return creux(n - 1) + 1;\n}\nint main() {\n    return creux(200);\n}\n'
    f.update(compiler('CREUX', creux))
    e.demarrer(f)
    e.ouvrir('BANQUES')
    e.cmd('f5')
    e.ok('banque(0) à banque(3) par lib/banques.s : permis', '100 101 102 103' in e.texte_messages() and 'programme fini, code 0' in e.texte_messages(), e.messages())
    e.fermer_debug()
    e.ouvrir('GRAND', attendre=False)
    e.images(300)
    z = e.zone()
    e.ok('plus de 32 768 caractères de source : « trop de symboles ou de lignes : la suite manque »', 'trop de symboles ou de lignes' in e.texte_messages(z), (e.messages(z), e.etat(z)))
    e.fermer_debug()
    e.ouvrir('CREUX')
    e.condition(3, 'n == 0')
    e.cmd('f5', max_images=2000)
    a = e.appels()
    e.ok('récursion à 201 niveaux (128 gardés) : arrêt au fond, les appels les plus récents', e.vals().get('n') == '0' and len(a) == 7 and all(t.startswith('creux') for t, _c in a), (e.vals(), a))
    e.cmd('f5', max_images=2000)
    e.ok('puis le programme finit : code 200', 'programme fini, code %d' % code_attendu(200) in e.texte_messages(), e.texte_messages())
    e.fermer_debug()
    for n, (s, motif) in lim.items():
        e.ouvrir(n)
        e.cmd('f5')
        rouges = ' '.join(t.strip() for t, c in e.messages() if c == ROUGE)
        e.ok('%s : message clair' % n, re.search(motif, rouges, re.I), rouges or e.messages())
        e.cmd('f5', maj=True)
        e.ok('%s : Maj+F5 ensuite' % n, 'arrêté' in e.etat(), e.etat())
        e.fermer_debug()
    for args, motif, titre in (
            ('NEANT', r'NEANT : introuvable \(NEANT\.IRX\)', 'programme absent'),
            ('PASIRX', r'PASIRX : ce n\'est pas un programme \.IRX ordinaire', 'pas un .IRX'),
            ('DEUXB', r'DEUXB a une deuxième banque de code : pas sous le débogueur', 'NOM.BK2 sur la carte'),
            ('SANS', r'SANS\.SYM : absent ; ccd SANS\.C le fabrique', '.SYM absent'),
            ('AUTRE', r'AUTRE\.SYM n\'est pas celui de ce programme : ccd AUTRE\.C le refait', '.SYM d\'une autre fabrication')):
        message_depart(e, args, motif, '%s : « %s »' % (titre, motif.replace('\\', '')))
        e.cmd('f5', attendre=False)
        e.cmd('f10', attendre=False)
        e.images(30)
        e.ok('%s : F5 et F10 ne plantent rien' % titre, e.place in e.places(), e.places())
        e.fermer_debug()
    for args in ('VIDE', 'BRUIT', 'COUPE', 'TORDU'):
        e.ouvrir(args, attendre=False)
        e.images(150)
        z = e.zone()
        m = e.texte_messages(z)
        clair = re.search(r'\.SYM|symboles|lignes', m)
        e.cmd('f5', attendre=False)
        e.images(150)
        vivant = e.place in e.places()
        z2 = e.zone()
        e.ok('.SYM abîmé (%s) : un message qui le dit, et le débogueur vit' % args, vivant and (clair or re.search(r'\.SYM', e.texte_messages(z2))),
             'vivant %s ; messages %s ; puis %s ; état %r' % (vivant, e.messages(z), e.messages(z2), e.etat(z2)))
        e.fermer_debug()
    message_depart(e, 'SANSC', r'PAS\.C : introuvable', 'source absent : « PAS.C : introuvable »')
    e.fermer_debug()


def B14():
    """16 points d'arrêt au plus, 12 variables suivies au plus, F9 sur une ligne sans code, clic dans la marge, clic droit, Haut/Bas/Page, F7"""
    e = Essai('B14')
    n = 40
    src = ('#include "irx.h"\n#include "UTIL.C"\nint g;\n// rien ici\n\nint main() {\n' + '    g++;\n' * n + '    g = double_(g);\n    return g;\n}\n')
    util = 'int double_(int x) {\n    return x * 2;\n}\n'
    e.demarrer(compiler('LONG', src, fichiers={'UTIL.C': util}))
    e.ouvrir('LONG')
    s = e.source()
    e.ok('au départ sur la première instruction', e.arret() == 7, e.arret())
    deb = min(s)
    e.choisir(4)
    e.cmd('f9', attendre=False)
    e.images(8)
    e.ok('F9 sur une ligne sans code : le point va à la première qui en a (7)', list(e.points()) == [7], e.points())
    e.cmd('f9', attendre=False)
    e.images(8)
    # clic dans la marge
    k = sorted(e.source()).index(9)
    e.clic_z(8, 22 + 16 * k + 8)
    e.images(8)
    e.ok('clic dans la marge : point d\'arrêt', e.points() == {9: ROUGE}, e.points())
    e.clic_z(8, 22 + 16 * k + 8)
    e.images(8)
    e.ok('second clic : ôté', e.points() == {}, e.points())
    # clic droit : condition
    e.clic_z(200, 22 + 16 * k + 8, b=2)
    e.images(8)
    e.ok('clic droit sur la ligne : question de la condition', e.etat().startswith('condition (i == 5), ou nombre de passages :'), e.etat())
    e.taper('g == 2')
    e.touche(HID['entree'])
    e.images(10)
    e.ok('la condition est posée : repère orange', e.points() == {9: ORANGE}, e.points())
    e.cmd('f5')
    e.ok('g == 2 : arrêt ligne 9', e.arret() == 9 and 'point d\'arrêt' in e.texte_messages(), (e.arret(), e.messages()))
    e.condition(9, '')
    e.ok('condition vide : repère rouge (ou point ôté)', e.points().get(9) in (ROUGE, None), e.points())
    if e.points():
        e.point(9)
    # <= >=
    e.condition(12, 'g >= 5')
    e.condition(20, 'g <= 13')
    e.cmd('f5')
    e.ok('g >= 5 : arrêt ligne 12', e.arret() == 12, e.arret())
    e.cmd('f5')
    e.ok('g <= 13 : arrêt ligne 20', e.arret() == 20, e.arret())
    e.point(12)
    e.point(20)
    e.condition(25, 'zz == 1')
    e.cmd('f5')
    rouges = ' '.join(t.strip() for t, c in e.messages() if c == ROUGE)
    e.ok('condition sur une variable inconnue : « condition impossible à calculer », ligne 25', 'condition impossible à calculer' in rouges and e.arret() == 25, (rouges, e.arret()))
    e.point(25)
    # défilement
    e.choisir(7)
    e.cmd('bas', attendre=False)
    e.images(6)
    e.ok('Bas : la ligne choisie descend', [x for x, v in e.source().items() if v[2]] == [8], [x for x, v in e.source().items() if v[2]])
    e.cmd('haut', attendre=False)
    e.images(6)
    e.ok('Haut : elle remonte', [x for x, v in e.source().items() if v[2]] == [7], e.source())
    a = sorted(e.source())
    e.cmd('pgbas', attendre=False)
    e.images(8)
    b = sorted(e.source())
    e.ok('Page bas : le source défile', b and a and b[0] > a[0], (a[:2], b[:2]))
    e.cmd('pghaut', attendre=False)
    e.images(8)
    e.ok('Page haut : il revient', sorted(e.source())[0] == a[0], (a[:2], sorted(e.source())[:2]))
    e.cmd('droite', attendre=False)
    e.images(8)
    t = e.source()[7][0]
    d2 = e.source()[min(e.source())][0]
    e.ok('Droite : le source glisse d\'une colonne ou plus', t != '    g++;' and '    g++;'.endswith(t), (repr(t), d2))
    e.cmd('gauche', attendre=False)
    e.images(8)
    e.ok('Gauche : il revient', e.source()[7][0] == '    g++;', repr(e.source()[7][0]))
    e.cmd('f7', attendre=False)
    e.images(10)
    s = e.source()
    e.ok('F7 : le fichier suivant (UTIL.C)', s.get(2, ('',))[0] == '    return x * 2;', {k: v[0] for k, v in list(s.items())[:4]})
    e.point(2)
    e.cmd('f5')
    e.ok('point d\'arrêt dans un fichier inclus : « point d\'arrêt, ligne 2 de UTIL.C, dans double_ »', re.search(r'point d\'arrêt, ligne 2 de UTIL\.C, dans double_', e.texte_messages(), re.I) and e.arret() == 2, (e.messages(), e.arret()))
    e.ok('ligne d\'état : « arrêté ligne 2 de UTIL.C »', re.fullmatch(r'arrêté ligne 2 de UTIL\.C', e.etat(), re.I), e.etat())
    e.ok('x = 40', e.vals().get('x') == '40', e.vals())
    e.point(2)                              # (on l'ôte : les seize comptent tous les fichiers)
    e.cmd('f5')
    e.ok('fin : code 80', 'programme fini, code %d' % code_attendu(80) in e.texte_messages(), e.texte_messages())
    # seize points au plus
    e.cmd('f5', maj=True)
    for k in list(e.points()):
        e.point(k)
    for _ in range(3):
        if e.source().get(7, ('',))[0] == '    g++;':
            break
        e.cmd('f7', attendre=False)
        e.images(8)
    for l in range(7, 7 + 17):
        e.point(l)
    e.choisir(7)
    p = e.points()
    e.choisir(23)
    q = e.points()
    tout = set(p) | set(q)
    e.ok('seize points d\'arrêt au plus : le dix-septième est refusé', len(tout) == 16 and 23 not in tout, sorted(tout))
    e.ok('... et un message le dit', re.search(r'16|seize|trop|plus de', e.texte_messages() + e.etat()), (e.messages(), e.etat()))
    # douze variables suivies au plus
    for k in range(13):
        e.suivre('g%d' % k)
    noms = [x[0].rstrip(' ?') for x in e.variables() if x[0].startswith('g') and x[0] != 'g']
    e.ok('douze variables suivies au plus', len(noms) == 12 or (len(noms) < 12 and 'g12' not in noms), noms)
    e.ok('... et un message pour la treizième', re.search(r'12|douze|trop|plus de', e.texte_messages() + e.etat()), (e.messages(), e.etat()))


# ======================================================================================================
#  B15 : la fenêtre étirée
# ======================================================================================================
def B15():
    """la fenêtre s'étire (640 x 384 au moins) et la disposition suit les formules"""
    e = Essai('B15')
    L = lignes_de(BASE)
    e.demarrer(compiler('BASE', BASE))
    e.ouvrir('BASE')

    def etirer(dx, dy):
        x, y = e.zx - 5, e.zy - 22
        W, H = (e.w + 11) & ~1, e.h + 27
        e.vers(x + W - 7, y + H - 7)
        e.images(2)
        e.b.souris(0, 0, 1)
        e.images(3)
        e.b.bouger(dx, dy, 1)
        e.p = (e.p[0] + dx, e.p[1] + dy)
        e.images(3)
        e.b.souris(0, 0, 0)
        e.images(20)
        e.garer()
        e.images(20)
        f = [f for f in e.fenetres() if f[2] >= 600][0]
        e.zx, e.zy, e.w, e.h = f[0] + 5, f[1] + 22, f[2] - 10, f[3] - 27

    for dx, dy, nom in ((100, 80, 'plus grande'), (-500, -500, 'au minimum'), (150, 60, 'de nouveau')):
        etirer(dx, dy)
        z = e.zone()
        e.ok('%s (%d x %d) : jamais sous 640 x 384' % (nom, e.w, e.h), e.w >= 640 and e.h >= 384, (e.w, e.h))
        e.ok('%s : ligne d\'état en H - 17' % nom, re.match('arrêté ligne', e.etat(z)), e.etat(z))
        e.ok('%s : registres et variables à x = L - 276' % nom, lire_texte(z, e.w - 275, 22, 10)[0] == 'Registres' and lire_texte(z, e.w - 275, 102, 10)[0] == 'Variables', '')
        e.ok('%s : « Appels » et « Messages » en YB' % nom, lire_texte(z, 4, e.yb, 8)[0] == 'Appels' and lire_texte(z, 285, e.yb, 9)[0] == 'Messages',
             (lire_texte(z, 4, e.yb, 8), lire_texte(z, 285, e.yb, 9)))
        e.ok('%s : la ligne en cours est montrée' % nom, e.arret(z) in (L['prem'], L['decl']), e.arret(z))
    e.cmd('f10')
    e.ok('F10 après les étirements', e.arret() == L['for'], e.arret())


# ======================================================================================================
#  B16 : ccd
# ======================================================================================================
def B16():
    """ccd sur l'IM-1 : fichiers produits (mêmes octets que sur le Mac), erreurs de compilation, le .IRX se lance sans débogueur, puis se débogue"""
    e = Essai('B16')
    mac = compiler('BASE', BASE)
    err = '#include "irx.h"\nint main() {\n    int a;\n    a = 3\n    return a;\n}\n'
    gros = '#include "irx.h"\nint g;\nint main() {\n' + '    g = g + 1;\n' * 400 + '    return g;\n}\n'
    e.demarrer({'BASE.C': mac['BASE.C'], 'ERR.C': err.encode(), 'GROS.C': gros.encode()}, sdk=True)

    def ccd(a, images=20000):
        e.lancer('BIN/CCD.IRX', a, lien=1)
        return e.attendre_enfant(images)
    t = time.time()
    code, out = ccd('BASE.C')
    carte = e.carte()
    e.ok('ccd BASE.C : code 0', code == 0, (code, out))
    att = mac['BASE.IRX'] + (b'\0' if FAUTE == 'octet' else b'')
    e.ok('ccd écrit BASE.IRX, identique à celui de ccg.mac / asg.mac', carte.get('BASE.IRX') == att, (len(carte.get('BASE.IRX', b'')), len(att), out))
    e.ok('ccd écrit BASE.SYM, identique aussi', carte.get('BASE.SYM') == mac['BASE.SYM'], (carte.get('BASE.SYM', b'')[:200], mac['BASE.SYM'][:200]))
    e.note('ccd BASE.C : %.0f s de calcul ; fichiers : %s' % (time.time() - t, sorted(n for n in carte if n.startswith('BASE'))))
    e.lancer('BASE.IRX', '', lien=1)
    c, o = e.attendre_enfant()
    e.ok('le .IRX de ccd se lance sans débogueur : « s=6 », code %d' % code_attendu(9), c == code_attendu(9) and o == 's=6\n', (c, o))
    e.ouvrir('BASE')
    e.cmd('f5')
    e.ok('et se débogue : mêmes sorties, même code', 's=6' in e.texte_messages() and 'code 9' in e.texte_messages(), e.texte_messages())
    e.fermer_debug()
    code, out = ccd('ERR.C')
    e.ok('erreur de compilation : « ERR.C:N: … » à la ligne de la faute, code non nul', code not in (0, None) and re.search(r'ERR\.C:[45]:', out, re.I), (code, out))
    e.ok('erreur de compilation : pas de ERR.IRX', 'ERR.IRX' not in e.carte(), sorted(e.carte()))
    code, out = ccd('NEANT.C')
    e.ok('ccd d\'un fichier absent : un message, code non nul', code not in (0, None) and out.strip(), (code, out))
    code, out = ccd('GROS.C')
    e.ok('fonction trop longue : « fonction trop longue » (ou « trop grande »), code non nul', code not in (0, None) and re.search('trop (longue|grande)', out), (code, out[-300:]))


def B17():
    """des programmes de tests/c sous le débogueur : mêmes sorties et même code que sans lui"""
    e = Essai('B17')
    d = os.path.join(IRCH, 'tests', 'c')
    p, cas = {}, []
    for n in ('arith', 'boucles', 'structures', 'switch1', 'switch2', 'recursion', 'pointeurs', 'tableaux', 'chaines', 'logique', 'reines', 'trirapide',
              'comparaisons', 'variadique', 'portee'):
        s = open(os.path.join(d, n + '.c'), encoding='latin-1').read()
        attendu = open(os.path.join(d, n + '.attendu'), encoding='latin-1').read()
        if '#include "libc.h"' not in s:
            continue
        nom = n[:8].upper()
        try:
            p.update(compiler(nom, s.replace('#include "libc.h"', '#include "irx.h"')))
        except RuntimeError as ex:
            e.note('%s laissé de côté : %s' % (n, str(ex)[:100]))
            continue
        cas.append((nom, attendu))
    e.demarrer(p)
    for nom, attendu in cas:
        e.lancer(nom + '.IRX', '', lien=1)
        c0, o0 = e.attendre_enfant(3000)
        e.place = e.lancer('DEBUG.IRX', nom, lien=1)
        for _ in range(200):
            e.images(5)
            fs = [f for f in e.fenetres() if f[2] >= 640]
            if fs:
                break
        e.zx, e.zy, e.w, e.h = fs[0][0] + 5, fs[0][1] + 22, fs[0][2] - 10, fs[0][3] - 27
        e.stable()
        e.cmd('f5', attendre=False)
        for _ in range(600):
            e.images(10)
            if 'fini' in e.etat() or any(c == ROUGE for _t, c in e.messages()):
                break
        e.images(30)
        s = e.sortie_enfant()
        fin = 'programme fini, code %d' % c0 if c0 is not None else 'jamais'
        e.ok('tests/c/%s : mêmes sorties et même code qu\'hors du débogueur' % nom.lower(), c0 is not None and s == o0 and fin in e.texte_messages(),
             'sorties %s ; %r au lieu de %r ; %s' % ('égales' if s == o0 else 'différentes', s[-150:], o0[-150:], e.messages()[-3:]))
        e.fermer_debug()
        e.images(10)


# ======================================================================================================
#  B18 : Maj+F6 dans l'éditeur
# ======================================================================================================
def B18():
    """Maj+F6 dans l'éditeur lance le débogueur sur le fichier ouvert"""
    e = Essai('B18')
    L = lignes_de(BASE)
    e.demarrer({'BASE.C': BASE.encode('latin-1')}, apps=('EDIT.IRX', 'EDIT.BK2'), sdk=True)      # ni .IRX ni .SYM : à l'éditeur de les faire
    e.lancer('EDIT.IRX', 'BASE.C')
    f = None
    for _ in range(200):
        e.images(5)
        fs = e.fenetres()
        if fs:
            f = fs[0]
            break
    e.exiger('l\'éditeur ouvre BASE.C', f, e.places())
    e.images(60)
    e.touche(0x3F, (MAJ,))
    z = None
    for _ in range(2000):
        e.images(10)
        fs = [x for x in e.fenetres() if x[2] == 826]
        if fs:
            z = fs[0]
            break
    e.exiger('Maj+F6 : le débogueur s\'ouvre', z, (e.places(), e.fenetres()))
    e.zx, e.zy, e.w, e.h = z[0] + 5, z[1] + 22, z[2] - 10, z[3] - 27
    e.stable()
    e.ok('sur BASE, arrêté au début de main', e.arret() in (L['prem'], L['decl']) and 'BASE.C' in e.etat().upper(), (e.arret(), e.etat()))
    e.cmd('f5')
    e.ok('F5 : il s\'exécute', 'programme fini, code 9' in e.texte_messages(), e.texte_messages())


# ======================================================================================================
#  B19 : fonctions 67 et 68
# ======================================================================================================
P6768 = r'''#include "irx.h"
#include "plus.h"
int main() {
    int a, b, r; struct evt e; char c[8];
    a = fenetre("A", 200, 100); placer(a, 40, 40);
    b = fenetre("B", 200, 100); placer(b, 120, 80);
    effacer(a, 0xF800); montrer(a);
    effacer(b, 0x07E0); montrer(b);
    printf("v %x\n", version());
    printf("p0 %d\n", entree_prete());
    while (evenement(b, &e) != TOUCHE) ;
    r = passer_devant(a);
    printf("d %d %d %d\n", r, passer_devant(a + 7), passer_devant(99));
    while (evenement(-1, &e) != TOUCHE) ;
    printf("t %d\n", e.f == a);
    images(a, 1);
    while (entree_prete() == 0) evenement(a, &e);
    printf("p1 %d\n", entree_prete());
    lire_parent(c, 1);
    printf("p2 %d %c\n", entree_prete(), c[0]);
    lire_parent(c, 8);
    printf("p3 %d\n", entree_prete());
    while (entree_prete() == 0) evenement(a, &e);
    printf("p4 %d\n", entree_prete());
    envoyer(a, 1);
    printf("e %d\n", passer_devant(a));
    return 0;
}
'''


def B19():
    """fonctions 67 passer_devant() et 68 entree_prete()"""
    e = Essai('B19')
    e.demarrer(compiler('P6768', P6768))

    def sortie(motif, images=600):
        for _ in range(0, images, 4):
            s = e.sortie_enfant()
            if re.search(motif, s, re.M):
                return s
            e.images(4)
        return e.sortie_enfant()
    e.lancer('P6768.IRX', '', lien=1)
    s = sortie(r'^p0 .*\n')
    e.ok('version() ≥ 0x0F03', re.search(r'^v f0[3-9a-f]', s, re.M) is not None, s)
    e.ok('entree_prete() = 0 : rien à lire encore', re.search(r'^p0 0$', s, re.M), s)
    e.images(20)
    vert = lambda: int(e.ecran()[80 + 22 + 30, 120 + 5 + 30])
    e.ok('au départ, B (créée après) couvre A', vert() == 0x07E0, hex(vert()))
    e.touche(0x14)
    s = sortie(r'^d .*\n')
    e.images(10)
    e.ok('passer_devant(a) = 1 ; fenêtres qui ne sont pas à moi : 0', re.search(r'^d 1 0 0$', s, re.M), s)
    e.ok('A est passée devant', vert() == 0xF800, hex(vert()))
    e.touche(0x14)
    s = sortie(r'^t .*\n')
    e.ok('et elle a le clavier', re.search(r'^t 1$', s, re.M), s)
    e.images(20)
    e.ordre(6, 4, chaines=('xyzw',))
    s = sortie(r'^p3 .*\n')
    e.ok('entree_prete() = 4 après 4 caractères', re.search(r'^p1 4$', s, re.M), s)
    e.ok('puis 3 après en avoir lu un', re.search(r'^p2 3 x$', s, re.M), s)
    e.ok('puis 0', re.search(r'^p3 0$', s, re.M), s)
    e.ordre(6, 0xFFFF, chaines=('',))
    s = sortie(r'^e .*\n')
    e.ok('entree_prete() = -1 à la fin de l\'entrée', re.search(r'^p4 -1$', s, re.M), s)
    e.ok('passer_devant() d\'une fenêtre sur un autre bureau : 0', re.search(r'^e 0$', s, re.M), s)
    e.images(20)
    e.lancer('P6768.IRX', '')
    e.images(100)
    e.ok('sans parent : le programme attend sans planter', any(v.startswith('P6768') for v in e.places().values()), e.places())


def B20():
    """le curseur dans la ligne de saisie (rapport 34 §9) : ← Début Fin Suppr et insertion"""
    e = Essai('B20')
    e.demarrer(compiler('CURS', '#include "irx.h"\nint main() {\n    return 3;              //@a\n}\n'))
    e.ouvrir('CURS')
    e.taper('gx')                                # la première lettre ouvre « variable à suivre : »
    e.touche(HID['gauche'])
    e.taper('i')
    e.touche(0x4D)
    e.images(8)
    e.ok('« gx », ← i : gix', e.etat().startswith('variable à suivre : gix'), e.etat())
    e.touche(0x4A)
    e.touche(HID['suppr'])
    e.touche(0x4D)
    e.images(8)
    e.ok('Début, Suppr : ix', e.etat().startswith('variable à suivre : ix'), e.etat())
    e.touche(HID['echap'])


SCENARIOS = [B20, B01, B01b, B02, B03, B04, B05, B05b, B05c, B05d, B06, B06b, B07, B08, B09, B10, B11, B12, B13, B14, B15, B16, B17, B18, B19]


def main():
    global NOYAU, APPS, GRAINE, FAUTE
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau')
    ap.add_argument('--apps')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--graine', type=int)
    ap.add_argument('--faute', choices=('ligne', 'valeur', 'passage', 'faute', 'code', 'ecran', 'octet'))
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        for s in SCENARIOS:
            print('%-6s %s' % (s.__name__, (s.__doc__ or '').split('\n')[0]))
        return 0
    if not a.noyau or not a.apps:
        ap.error('--noyau et --apps sont nécessaires')
    NOYAU, APPS, GRAINE, FAUTE = os.path.abspath(a.noyau), os.path.abspath(a.apps), a.graine, a.faute
    if not os.path.exists(os.path.join(APPS, 'DEBUG.IRX')) or not os.path.exists(NOYAU):
        print('ECHEC DEBUG.IRX ou le noyau est absent (sh os/faire.sh) ; aucun scénario n\'est lancé.')
        return 1
    choisis = [s for s in SCENARIOS if not a.noms or any(s.__name__ == n or (len(n) == 2 and s.__name__.startswith(n)) for n in a.noms)]
    if not choisis:
        print('aucun scénario ne correspond')
        return 1
    rates = 0
    for s in choisis:
        print('== %s' % s.__name__, flush=True)
        t0 = time.time()
        del CREES[:]
        try:
            s()
        except Abandon as ex:
            if CREES and (not CREES[-1].res or CREES[-1].res[-1]):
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


if __name__ == '__main__':
    sys.exit(main())
