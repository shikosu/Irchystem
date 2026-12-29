#!/usr/bin/env python3
"""scenarios_images.py : Dessin, Images, Réglages et Système (lots A2, A3, A4), écrits d'après le CONTRAT (rapport 36, et rapports 30 §3, 34 §4, 05, 08, 11)
et les dispositions de fenêtres données par l'auteur, sans lire les programmes.

    python3 scenarios_images.py --noyau /chemin/IRCHYS.IMX --apps /chemin/build/os [--liste] [--graine N] [D01 I02 T03 Y01 ...]

D : Dessin, I : Images, T : Réglages (G est pris par les bancs du gestionnaire de fichiers), Y : Système.
Le banc ne lit que l'ÉCRAN, la CARTE, et ce que rend SONDE.IRX (un petit programme d'essai qui appelle le noyau : lancer, info_place, memoire_libre,
temps_place, heure, reglage). CHARGE.IRX occupe 3 ms à chaque image (18 % du processeur).
Un « gel » est une ligne « a garde la main » de l'UART (plus de 100 ms) ou un pointeur qui ne bouge plus pendant plus de 6 images."""
import argparse
import io
import os
import random
import re
import struct
import subprocess
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, os.path.join(ICI, '..', 'terminal'))
import numpy as np              # noqa: E402
from PIL import Image           # noqa: E402
import banc as BA               # noqa: E402
import ecran as E               # noqa: E402
import progs as P               # noqa: E402
import sdcard8 as SD            # noqa: E402
import scenarios_fichiers as SF  # noqa: E402  (Banc sur une image de carte, retrait, lire_carte, menus, lecture de texte)

NOYAU = APPS = None
GRAINE = None
CREES = []
SORTIE = os.path.join(ICI, 'sortie')

K_ENTREE, K_ECHAP, K_RETOUR, K_TAB = 0x28, 0x29, 0x2A, 0x2B
K_SUPPR, K_PGHAUT, K_PGBAS = 0x4C, 0x4B, 0x4E
K_DROITE, K_GAUCHE, K_BAS, K_HAUT = 0x4F, 0x50, 0x51, 0x52
CTRL, MAJ = 0xE0, 0xE1
NOIR, BLANC, GRIS, SOMBRE, BLEU, FOND = E.NOIR, E.BLANC, E.GRIS, E.SOMBRE, 0x29FB, E.FOND


def c565(r, v, b):
    """rvb() : la troncature du contrat."""
    return (r >> 3) << 11 | (v >> 2) << 5 | b >> 3


class Abandon(Exception):
    pass


def chercher(img, texte, x0=0, y0=0, x1=None, y1=None):
    """(x, y) de `texte` (police 8 x 16, deux couleurs : encre quelconque) dans le rectangle, ou None."""
    g = {c: np.frombuffer(m, dtype=bool).reshape(16, 8) for m, c in SF.glyphes().items()}
    motif = np.concatenate([g[c] for c in texte], axis=1)
    H, W = img.shape
    x1, y1 = min(W, x1 or W), min(H, y1 or H)
    h, l = motif.shape
    if y1 - y0 < h or x1 - x0 < l:
        return None
    r, c = np.argwhere(motif)[0]
    for encre in (NOIR, BLANC, SOMBRE):
        m = img[y0:y1, x0:x1] == encre
        bon = m[r:m.shape[0] - h + r + 1, c:m.shape[1] - l + c + 1].copy()
        pts = np.argwhere(motif)
        vides = np.argwhere(~motif)
        for liste, val in ((pts, True), (vides, False)):
            for yy, xx in liste:
                if not bon.any():
                    break
                bon &= m[yy:yy + bon.shape[0], xx:xx + bon.shape[1]] == val
        if bon.any():
            y, x = np.argwhere(bon)[0]
            return int(x0 + x), int(y0 + y)
    return None


# ======================================================================================================
#  Les programmes d'essai
# ======================================================================================================
SONDE = r"""#include "irx.h"
#include "plus.h"
#include "im1.h"
char l[96], nom[16];
int t[8];
unsigned u[2];
void uc(int c) { while (!(UART_STATUS & 2)) ; UART_DATA = c; }
void us(char *s) { while (*s) uc(*s++); }
void un(unsigned n) { if (n >= 10) un(n / 10); uc('0' + n % 10); }
void sn(int n) { uc(' '); if (n < 0) { uc('-'); n = 0 - n; } un(n); }
int lu(char *s, int *i) { int n; n = 0; while (s[*i] == ' ') *i = *i + 1; while (s[*i] >= '0' && s[*i] <= '9') { n = n * 10 + s[*i] - '0'; *i = *i + 1; } return n; }
int main() {
    struct evt e; int f, g, n, c, i, j, a, b, r, h, m, s;
    n = 0; g = -1;
    f = fenetre("Sonde", 60, 20);
    placer(f, 1200, 680);
    effacer(f, GRIS); montrer(f);
    images(f, 1);
    us("@S PRET\n");
    while (1) {
        evenement(f, &e);
        if (e.type != IMAGE) continue;
        while (UART_STATUS & 1) {
            c = UART_DATA & 255;
            if (c != 13) { if (n < 90) l[n++] = c; continue; }
            l[n] = 0; n = 0; c = l[0]; i = 1;
            if (c == 'L') {
                for (i = 2; l[i] && l[i] != ' '; i++) ;
                if (l[i]) l[i++] = 0;
                r = lancer_avec(l + 2, l + i, 0);
                us("@S L"); sn(r);
            }
            if (c == 'M') { memoire_libre(t, 5); us("@S M"); for (j = 0; j < 5; j++) { uc(' '); un(t[j]); } }
            if (c == 'I') {
                a = lu(l, &i); nom[0] = 0;
                r = info_place(a, nom, t);
                us("@S I"); sn(r);
                if (r == 1) { uc(' '); us(nom); sn(t[0]); sn(t[1]); sn(t[2]); }
            }
            if (c == 'T') { a = lu(l, &i); if (l[1] == 'N') a = 0 - 1; u[0] = 0; u[1] = 0; r = temps_place(a, u); us("@S T"); sn(r); uc(' '); un(u[0]); uc(' '); un(u[1]); uc(' '); un(ms()); }
            if (c == 'H') { heure(&h, &m, &s); us("@S H"); sn(h); sn(m); sn(s); }
            if (c == 'G') { us("@S G "); un(reglage(0, 0)); sn(reglage(1, 0)); }
            if (c == 'W') { a = lu(l, &i); b = lu(l, &i); g = fenetre("Essai", a, b); us("@S W"); sn(g); }
            if (c == 'X') { fermer_fenetre(g); us("@S X 0"); }
            if (c == 'V') { us("@S V "); un(version()); }
            uc(10);
        }
    }
}
"""

CHARGE = r"""#include "irx.h"
unsigned par;
unsigned attendre(unsigned duree, unsigned maxi) {
    unsigned t, n;
    t = ms();
    for (n = 0; n < maxi; n++) if ((unsigned)(ms() - t) >= duree) break;
    return n;
}
int main() {
    struct evt e; int f; unsigned t;
    f = fenetre("Charge", 80, 20);
    placer(f, 1100, 680);
    effacer(f, GRIS); montrer(f);
    t = ms(); while ((unsigned)ms() == t) ;
    par = attendre(64, 65000) / 64 * 3;
    images(f, 1);
    while (evenement(f, &e) != FERMER) if (e.type == IMAGE) attendre(1000, par);
    return 0;
}
"""


def compiler(nom, source):
    os.makedirs(P.GEN, exist_ok=True)
    c, s, irx = (os.path.join(P.GEN, nom + x) for x in ('.c', '.s', '.IRX'))
    if not os.path.exists(irx) or not os.path.exists(c) or open(c).read() != source:
        open(c, 'w').write(source)
        for cmd in ([P.CC, '-t', '0xC000', '-d', '0xA000', '-s', 'irx0.s', '-I', 'lib', '-o', s, c], [P.AS, '-s', '-I', 'lib', s, irx]):
            r = subprocess.run(cmd, cwd=P.IRCH, capture_output=True, text=True)
            if r.returncode:
                os.remove(c)
                raise RuntimeError('%s : %s%s' % (nom, r.stdout, r.stderr))
    with open(irx, 'rb') as fh:
        return fh.read()


# ======================================================================================================
#  Le poste : une carte, un démarrage, la souris, le clavier, l'écran
# ======================================================================================================
class Fen:
    def __init__(self, x, y, l, h, place=None):
        self.x, self.y, self.l, self.h, self.place = x, y, l, h, place

    @property
    def zx(self):
        return self.x + 5

    @property
    def zy(self):
        return self.y + 22


TAILLES = {'DESSIN.IRX': (592, 450), 'IMAGES.IRX': (520, 400), 'REGLAGES.IRX': (400, 384), 'SYSTEME.IRX': (560, 440)}
BANQUES2 = {'DESSIN.IRX': 'DESSIN.BK2'}


class Poste:
    def __init__(self, nom, apps=(), fichiers=None, libre=None, size_mb=40):
        CREES.append(self)
        self.nom, self.res, self.t0 = nom, [], time.time()
        self.b, self.imgs = None, []
        self.apps, self.libre, self.size_mb = list(apps), libre, size_mb
        self.fichiers = dict(fichiers or {})
        self.lances = 1                         # la sonde a pris la première place de la cascade
        self.vitesse = 16
        self.gels_vus = 0
        self.faire_carte()
        self.demarrer()

    # ---- résultats ----
    def ok(self, texte, cond, detail=''):
        self.res.append(bool(cond))
        print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> ' + str(detail)[:700]), flush=True)
        if not cond:
            self.photo()
        return bool(cond)

    def exiger(self, texte, cond, detail=''):
        if not self.ok(texte, cond, detail):
            raise Abandon(texte)

    def egal(self, texte, vu, attendu):
        return self.ok('%s : %r' % (texte, attendu), vu == attendu, 'lu %r' % (vu,))

    def note(self, t):
        print('   NOTE  ' + t, flush=True)

    def photo(self):
        if not self.b:
            return
        os.makedirs(SORTIE, exist_ok=True)
        a = self.b.ecran()
        Image.fromarray(np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], axis=2).astype(np.uint8)).save(
            os.path.join(SORTIE, '%s_%d.png' % (self.nom, sum(1 for r in self.res if not r))))

    def fin(self):
        if self.b:
            u = self.b.uart()
            autres = [x for x in u.split('\n') if x.strip() and not x.startswith('@') and 'a garde la main' not in x
                      and not x.startswith('RUN ') and not x.startswith('>')]
            self.ok('aucun message imprévu sur l\'UART', not autres, autres[:4])
        for i in self.imgs:
            for p in (i, i + '.fin'):
                if os.path.exists(p):
                    os.remove(p)
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, sum(self.res), len(self.res), time.time() - self.t0), flush=True)

    # ---- carte ----
    def faire_carte(self):
        os.makedirs(BA.BUILD, exist_ok=True)
        img = os.path.join(BA.BUILD, '%s_%d.img' % (self.nom, len(self.imgs)))
        self.imgs.append(img)

        def app(n):
            with open(os.path.join(APPS, n), 'rb') as fh:
                return fh.read()
        with open(NOYAU, 'rb') as fh:
            racine = {'IRCHYS.IMX': fh.read(), 'DEMARRE.TXT': b'SONDE.IRX\r\n', 'SONDE.IRX': compiler('SONDE', SONDE),
                      'CHARGE.IRX': compiler('CHARGE', CHARGE)}
        for a in self.apps:
            racine[a] = app(a)
            if a in BANQUES2:
                racine[BANQUES2[a]] = app(BANQUES2[a])
        racine.update(self.fichiers)
        lot = list(racine.items())
        SD.creer(img, [('lot', lot[i:i + 100]) for i in range(0, len(lot), 100)], size_mb=self.size_mb)
        if self.libre is not None:
            n = SD.libre_mdir(img) // 4096 - self.libre
            p = img + '.bourre'
            with open(p, 'wb') as fh:
                fh.write(bytes(n * 4096))
            subprocess.run(['mcopy', '-i', img, p, '::BOURRE.BIN'], check=True, capture_output=True)
            os.remove(p)

    def demarrer(self, img=None):
        self.b = SF.Banc(img or self.imgs[-1])
        self.p, self.vitesse, self.lances, self.gels_vus = (640, 360), 16, 1, 0
        self.b.souris(0, 0, 0)
        self.b.images(1)
        self.b.demarrer(max_images=900)
        for _ in range(400):
            if '@S PRET' in self.b.uart():
                break
            self.b.images(2)
        self.b.images(20)
        self.flat = np.ctypeslib.as_array(self.b.gfx._flat)
        self.garer()

    def redemarrer(self):
        """Éteint et rallume avec la carte telle qu'elle est."""
        img = self.b.instantane()
        neuf = os.path.join(BA.BUILD, '%s_%d.img' % (self.nom, len(self.imgs)))
        os.replace(img, neuf)
        self.imgs.append(neuf)
        self.demarrer(neuf)

    def relire(self):
        img = self.b.instantane()
        code, txt = SD.fsck(img)
        return SF.lire_carte(img), code, txt

    # ---- la sonde ----
    def sonde(self, cmd, attendre=600):
        lettre = cmd[0]
        n = len(re.findall(r'@S %s[ \n-].*\n' % lettre, self.b.uart()))
        self.b.cpu.uart_rx.extend(cmd.encode('latin-1') + b'\r')
        for _ in range(attendre):
            self.b.images(1)
            r = re.findall(r'@S %s([ -].*)\n' % lettre, self.b.uart())
            if len(r) > n:
                return r[-1].split()
        raise Abandon('la sonde ne répond pas à %r ; UART : %r' % (cmd, self.b.uart()[-300:]))

    def fenetre_essai(self, l, h):
        r = int(self.sonde('W %d %d' % (l, h))[0])
        if r >= 0:
            self.lances += 1
        return r

    def lancer(self, ligne, attendre=40):
        nom = ligne.split()[0]
        r = int(self.sonde('L ' + ligne)[0])
        self.exiger('lancement de %s' % ligne, r >= 0, r)
        self.b.images(attendre)
        l, h = TAILLES.get(nom, (80, 20))
        x = y = 40 + 24 * self.lances
        if x + ((l + 11) & ~1) > 1280 or y + h + 27 > 720:
            x = y = 40
        self.lances += 1                                    # chaque programme lancé ici crée une fenêtre : elle prend une place de la cascade
        return Fen(x, y, l, h, r)

    def info(self, p):
        r = self.sonde('I %d' % p)
        if int(r[0]) != 1:
            return None
        return dict(nom=r[1], fen=int(r[2]), sec=int(r[3]), code=int(r[4]))

    def libre_gfx(self):
        """Mots libres dans la mémoire de la carte graphique (memoire_libre)."""
        return int(self.sonde('M')[2]) * 64

    # ---- UART : les gels ----
    def gels(self):
        """Les gels nouveaux depuis le dernier appel : [(programme, ms)]."""
        t = re.findall(r'Irchystem : (\S+) a garde la main (\d+) ms', self.b.uart())
        n = t[self.gels_vus:]
        self.gels_vus = len(t)
        return [(a, int(m)) for a, m in n if a not in ('SONDE.IRX', 'CHARGE.IRX')]

    def pas_de_gel(self, texte, tolere=0):
        g = [x for x in self.gels() if x[1] > tolere]
        return self.ok('%s : aucun gel de plus de %d ms' % (texte, max(100, tolere)), not g, g)

    # ---- souris et clavier ----
    def vers(self, x, y, btn=0):
        if self.vitesse == 16:
            self.b.bouger(x - self.p[0], y - self.p[1], btn)
        else:
            # à une autre vitesse : on part du coin (0, 0), que le noyau borne, puis on vise ; l'erreur est de moins de vitesse / 16 px
            assert not btn
            self.b.bouger(-8000, -8000)
            self.b.bouger(-(-x * 16 // self.vitesse), -(-y * 16 // self.vitesse))
        self.p = (x, y)

    def resync(self, v):
        """La vitesse de la souris a changé."""
        if self.vitesse != 16 or v != 16:
            self.b.bouger(8000, 8000)
            self.p = (1279, 719)
        self.vitesse = v
        self.garer()

    def garer(self):
        self.vers(1180, 620)
        self.b.images(3)

    def clic(self, x, y, btn=1, mods=(), apres=3):
        self.vers(x, y)
        for m in mods:
            self.b.cpu.touche(m, True)
        self.b.images(2)                       # le pointeur arrêté avant d'appuyer (05 §8)
        self.b.souris(0, 0, btn)
        self.b.images(2)
        self.b.souris(0, 0, 0)
        self.b.images(2)
        for m in mods:
            self.b.cpu.touche(m, False)
        self.b.images(apres)

    def dans(self, f, x, y, btn=1, mods=(), apres=3):
        self.clic(f.zx + x, f.zy + y, btn, mods, apres)

    def tirer(self, pts, btn=1, mods=(), mods_fin=(), attendre=3, lacher=True):
        """Appuie au premier point, passe par les autres (un rapport à la fois), lâche au dernier. mods : tenus tout du long ; mods_fin : au lâcher."""
        self.vers(*pts[0])
        for m in mods:
            self.b.cpu.touche(m, True)
        self.b.images(3)
        self.b.souris(0, 0, btn)
        self.b.images(3)
        for q in pts[1:]:
            self.vers(q[0], q[1], btn)
            self.b.images(attendre)
        if not lacher:
            return
        for m in mods_fin:
            self.b.cpu.touche(m, True)
        self.b.images(2)
        self.b.souris(0, 0, 0)
        self.b.images(4)
        for m in tuple(mods) + tuple(mods_fin):
            self.b.cpu.touche(m, False)
        self.b.images(2)

    def touche(self, hid, mods=(), apres=2):
        self.b.touche(hid, mods, duree=2)
        self.b.images(apres)

    def car(self, c, mods=(), apres=2):
        h, maj = BA.hid_caractere(c)
        self.touche(h, tuple(mods) + ((MAJ,) if maj else ()), apres)

    def ctrl(self, lettre, mods=(), apres=2):
        self.touche(BA.hid_lettre(lettre), (CTRL,) + tuple(mods), apres)

    def taper(self, s):
        for c in s:
            if c == ' ':
                self.touche(0x2C, apres=1)
            else:
                self.car(c, apres=1)
        self.b.images(3)

    def molette(self, x, y, dz, mods=()):
        self.vers(x, y)
        self.b.images(2)
        for m in mods:
            self.b.cpu.touche(m, True)
        self.b.images(2)
        self.b.cpu.souris(0, 0, 0, dz)
        self.b.images(5)
        for m in mods:
            self.b.cpu.touche(m, False)
        self.b.images(2)

    # ---- écran ----
    def ecran(self):
        g = self.b.gfx
        g._engine(self.b.cpu.cycles)
        base, w, h, _ = g.f16_surface(self.b.cpu.cycles)
        return self.flat[base:base + w * h].reshape(h, w)

    def zone(self, f):
        return self.ecran()[f.zy:f.zy + f.h, f.zx:f.zx + f.l].copy()

    def texte_zone(self, f, texte, y0=0, y1=None, x0=0, x1=None):
        return chercher(self.zone(f), texte, x0, y0, x1, y1)

    def attendre_texte(self, f, texte, maxi=900, pas=3, y0=0, y1=None):
        for _ in range(maxi // pas + 1):
            if self.texte_zone(f, texte, y0, y1):
                return True
            self.b.images(pas)
        return False

    def titre_est(self, f, titre):
        """Le titre (actif : en gras) centré dans la barre."""
        m = E.cadre_array(f.l, 1, titre, [], True)[3:19, :]
        z = self.ecran()[f.y + 3:f.y + 19, f.x:f.x + m.shape[1]]
        return bool(((z == NOIR)[:, 30:-30] == (m == NOIR)[:, 30:-30]).all())

    def pointeur(self):
        """La place du pointeur, sur le fond à droite."""
        e = self.ecran()[:660, 700:]
        t = E.chercher_pointeur(np.where(e == BLANC, BLANC, e))
        return [(x + 700, y) for x, y in t]

    def vivant(self, fini, maxi=3000):
        """Pousse le pointeur de 3 px à chaque image (va-et-vient de 90 px sur le fond) jusqu'à fini() :
        (images, plus longue suite d'images où le pointeur dessiné n'a pas bougé)."""
        self.vers(1000, 600)
        self.b.images(4)
        prec, trou, pire, k, x, sens = None, 0, 0, 0, 1000, 1
        while k < maxi:
            if not 1000 <= x + 3 * sens <= 1090:
                sens = -sens
            x += 3 * sens
            self.b.souris(3 * sens, 0, 0)
            self.b.images(1)
            ici = int(np.argmax(self.ecran()[600, 980:1150] == BLANC))
            if ici == prec:
                trou += 1
                pire = max(pire, trou)
            else:
                trou = 0
            prec = ici
            k += 1
            if k % 4 == 0 and fini():
                break
        self.p = (x, 600)
        self.b.images(2)
        return k, pire


# ======================================================================================================
#  Les fichiers .BMP : mon propre écrivain
# ======================================================================================================
M565, M555 = (0xF800, 0x07E0, 0x001F), (0x7C00, 0x03E0, 0x001F)


def bmp(px, bpp, hdr=40, haut_en_bas=False, masques=None, palette=None, clr_used=None, comp=None):
    """px : tableau (h, w) d'indices (1, 4, 8), de mots (16) ; (h, w, 3) r v b (24) ; (h, w, 4) r v b a (32)."""
    h, w = px.shape[:2]
    lignes = []
    for y in range(h):
        li = px[y]
        if bpp == 1:
            r = np.packbits(li.astype(np.uint8)).tobytes()
        elif bpp == 4:
            r = bytes((int(li[i]) << 4 | (int(li[i + 1]) if i + 1 < w else 0)) for i in range(0, w, 2))
        elif bpp == 8:
            r = li.astype(np.uint8).tobytes()
        elif bpp == 16:
            r = li.astype('<u2').tobytes()
        elif bpp == 24:
            r = li[:, ::-1].astype(np.uint8).tobytes()
        else:
            r = li[:, [2, 1, 0, 3]].astype(np.uint8).tobytes()
        lignes.append(r + bytes(-len(r) % 4))
    if not haut_en_bas:
        lignes.reverse()
    data = b''.join(lignes)
    if comp is None:
        comp = 3 if masques else 0
    pal = b''
    if palette is not None:
        pal = b''.join(bytes((c[2], c[1], c[0], 0)) for c in palette)
    nu = clr_used if clr_used is not None else 0
    dib = struct.pack('<IiiHHIIiiII', hdr, w, -h if haut_en_bas else h, 1, bpp, comp, len(data), 2835, 2835, nu, 0)
    apres = b''
    if hdr == 40:
        if comp == 3:
            apres = struct.pack('<III', *masques)
    else:
        mq = struct.pack('<IIII', *(masques or (0, 0, 0)), 0)
        dib += mq + bytes(hdr - 56)
        assert len(dib) == hdr
    off = 14 + len(dib) + len(apres) + len(pal)
    return struct.pack('<2sIHHI', b'BM', off + len(data), 0, 0, off) + dib + apres + pal + data


def cv(rgb):
    """(h, w, 3) r v b -> mots 565 par troncature."""
    a = rgb.astype(np.uint16)
    return ((a[..., 0] >> 3) << 11 | (a[..., 1] >> 2) << 5 | a[..., 2] >> 3).astype(np.uint16)


def rgb_de(mots):
    """Des mots 565 -> r v b 8 bits que la troncature redonne exactement."""
    m = mots.astype(np.uint32)
    return np.stack([(m >> 11) << 3, (m >> 5 & 63) << 2, (m & 31) << 3], axis=-1).astype(np.uint8)


def pillow_bmp(img):
    b = io.BytesIO()
    img.save(b, 'BMP')
    return b.getvalue()


def fabrique(rng, forme, w, h, hdr=40, haut=False):
    """(octets, liste des images 565 acceptables)."""
    if forme in (1, 4, 8):
        n = 1 << forme
        pal = [tuple(rng.randrange(256) for _ in range(3)) for _ in range(n)]
        idx = np.array([[rng.randrange(n) for _ in range(w)] for _ in range(h)], dtype=np.uint8)
        att = cv(np.array(pal, dtype=np.uint8)[idx])
        return bmp(idx, forme, hdr, haut, palette=pal), [att]
    if forme in ('555', '565', '555b'):
        haut_bit = 16 if forme == '565' else 15
        px = np.array([[rng.randrange(1 << haut_bit) for _ in range(w)] for _ in range(h)], dtype=np.uint16)
        if forme == '565':
            return bmp(px, 16, hdr, haut, masques=M565), [px]
        r, g, b = px >> 10 & 31, px >> 5 & 31, px & 31
        atts = [(r << 11 | (g << 1) << 5 | b).astype(np.uint16), (r << 11 | (g << 1 | g >> 4) << 5 | b).astype(np.uint16)]
        return bmp(px, 16, hdr, haut, masques=M555 if forme == '555b' else None), atts
    n = 3 if forme == 24 else 4
    px = np.array([[[rng.randrange(256) for _ in range(n)] for _ in range(w)] for _ in range(h)], dtype=np.uint8)
    return bmp(px, forme, hdr, haut), [cv(px)]


# ======================================================================================================
#  Images : le modèle de l'écran
# ======================================================================================================
FOND_IM = c565(40, 40, 40)


def ajustee(iw, ih, W, H):
    if iw <= W and ih <= H:
        return iw, ih
    if iw * H > ih * W:
        return W, max(1, ih * W // iw)
    return max(1, iw * H // ih), H


def rendu(img, W, H, l, h, ox=None, oy=None):
    """La zone utile : l'image montrée en l x h, coin (ox, oy) (par défaut centrée)."""
    ih, iw = img.shape
    ox = (W - l) // 2 if ox is None else ox
    oy = (H - h) // 2 if oy is None else oy
    z = np.full((H, W), FOND_IM, np.uint16)
    x0, y0, x1, y1 = max(0, ox), max(0, oy), min(W, ox + l), min(H, oy + h)
    xs = (np.arange(x0, x1) - ox) * iw // l
    ys = (np.arange(y0, y1) - oy) * ih // h
    z[y0:y1, x0:x1] = img[np.ix_(ys, xs)]
    return z


def rendu_aj(img, W, H):
    return rendu(img, W, H, *ajustee(img.shape[1], img.shape[0], W, H))


def unique(w, h):
    """Une image dont chaque pixel dit où il est : mot = y * w + x (w * h <= 65536)."""
    return (np.arange(w * h) % 65536).reshape(h, w).astype(np.uint16)


def diff_dit(vu, att):
    d = np.argwhere(vu != att)
    if not len(d):
        return 'égal'
    y, x = d[0]
    return '%d pixels différents, de (%d, %d) à (%d, %d) ; en (%d, %d) lu %04X au lieu de %04X' % (
        len(d), d[:, 1].min(), d[:, 0].min(), d[:, 1].max(), d[:, 0].max(), x, y, vu[y, x], att[y, x])


class Vis:
    """Une visionneuse ouverte sur des fichiers connus."""

    def __init__(self, e, ligne, fichiers, images):
        self.e, self.images = e, images                     # images : {nom: [565 acceptables]}
        self.noms = sorted(n for n in fichiers if n.endswith('.BMP'))
        e.gels()
        self.f = e.lancer(ligne, attendre=5)
        for _ in range(100):                                # l'ouverture : la lecture finie avant de juger les gels
            z = e.zone(self.f)
            e.b.images(4)
            if (z == e.zone(self.f)).all() and not chercher(z, '%'):
                break
        self.gels_lancement = e.gels()

    def titre(self, nom, W=None):
        iw, ih = self.images[nom][0].shape[1], self.images[nom][0].shape[0]
        return '%s  %d\xd7%d  (%d/%d)' % (nom, iw, ih, self.noms.index(nom) + 1, len(self.noms))

    def attendre(self, att, maxi=900):
        """Attend que la zone utile soit l'une des images attendues ; rend (vrai ?, dernière zone)."""
        e = self.e
        k = 0
        while True:
            z = e.zone(self.f)
            if any((z == a).all() for a in att):
                return True, z
            if k >= maxi:
                return False, z
            e.b.images(3)
            k += 3

    def montre(self, texte, nom, maxi=900, titre=True):
        att = [rendu_aj(i, self.f.l, self.f.h) for i in self.images[nom]]
        ok, z = self.attendre(att, maxi)
        self.e.ok('%s : %s au pixel près' % (texte, nom), ok, diff_dit(z, att[0]))
        if titre:
            self.e.ok('%s : titre « %s »' % (texte, self.titre(nom)), self.e.titre_est(self.f, self.titre(nom)), 'titre différent')
        return ok


def lot_images(e_nom, specs, graine):
    rng = random.Random(graine)
    fich, imgs = {}, {}
    for nom, spec in specs:
        data, att = fabrique(rng, *spec)
        fich[nom] = data
        imgs[nom] = att
    return fich, imgs


def parcourir(nom_e, fich, imgs, texte):
    e = Poste(nom_e, ['IMAGES.IRX'], fich)
    noms = sorted(fich)
    v = Vis(e, 'IMAGES.IRX', fich, imgs)
    rates = []
    for k, n in enumerate(noms):
        if k:
            e.touche(K_DROITE, apres=1)
        att = [rendu_aj(i, v.f.l, v.f.h) for i in imgs[n]]
        ok, z = v.attendre(att, 240)
        if not (ok and e.titre_est(v.f, v.titre(n))):
            rates.append((n, diff_dit(z, att[0]) if not ok else 'titre'))
    e.ok('%s : %d images au pixel près, avec leur titre (%d fausses)' % (texte, len(noms), len(rates)), not rates, rates[:6])
    return e, v


def I01_largeurs():
    """§1, §6 : largeurs 1 à 9, hauteurs impaires, 1, 4, 8 bits à palette, 555, 565, 24, 32 bits."""
    specs = []
    for i, forme in enumerate((1, 4, 8, '555', '565', 24, 32)):
        for w in range(1, 10):
            specs.append(('%c%d.BMP' % ('ABCDEFG'[i], w), (forme, w, (w * 3) % 7 + 1)))
    fich, imgs = lot_images('I01', specs, 1)
    e, v = parcourir('I01', fich, imgs, 'largeurs 1 à 9, sept formats')
    e.ok('ouverture d\'un dossier de 63 images : aucun gel de plus de 200 ms (§8)', all(m <= 200 for _, m in v.gels_lancement), v.gels_lancement)
    e.pas_de_gel('parcours')


def I02_entetes():
    """§1 : en-têtes de 40, 56, 108 et 124 octets, hauteur négative, tailles impaires, 555 à masques."""
    specs, k = [], 0
    for forme in (1, 4, 8, '555', '555b', '565', 24, 32):
        for hdr, haut in ((40, True), (56, False), (56, True), (108, False), (108, True), (124, False), (124, True)):
            if forme == '555' and hdr != 40:
                continue
            specs.append(('H%02d.BMP' % k, (forme, 33 + 2 * (k % 5), 17 + 2 * (k % 4), hdr, haut)))
            k += 1
    fich, imgs = lot_images('I02', specs, 2)
    e, v = parcourir('I02', fich, imgs, 'en-têtes 40/56/108/124 et hauteur négative')


def I03_pillow():
    """§1, §6 : les fichiers de Pillow (1 bit, gris, palette, 24, 32) et palettes courtes."""
    rng = np.random.RandomState(3)
    fich, imgs = {}, {}

    def ajoute(nom, data, ref):
        fich[nom] = data
        rgb = np.array(Image.open(io.BytesIO(data)).convert('RGB')) if ref is None else ref
        imgs[nom] = [cv(rgb)]
    for i, (w, h) in enumerate(((1, 1), (3, 5), (7, 9), (9, 3), (131, 77), (255, 101), (520, 400))):
        a = rng.randint(0, 256, (h, w, 3), dtype=np.uint8)
        src = Image.fromarray(a)
        ajoute('P24_%d.BMP' % i, pillow_bmp(src), a)
        ajoute('P8_%d.BMP' % i, pillow_bmp(src.quantize(colors=min(200, w * h))), None)
        ajoute('P1_%d.BMP' % i, pillow_bmp(src.convert('1')), None)
        ajoute('PL_%d.BMP' % i, pillow_bmp(src.convert('L')), None)
        al = np.dstack([a, rng.randint(0, 256, (h, w), dtype=np.uint8)])
        ajoute('P32_%d.BMP' % i, pillow_bmp(Image.fromarray(al, 'RGBA')), a)
    pal = [(250, 3, 9), (7, 251, 130), (90, 90, 200), (1, 2, 3), (255, 255, 255)]
    idx = np.array([[(x + y) % 5 for x in range(21)] for y in range(11)], dtype=np.uint8)
    for bpp in (4, 8):
        ajoute('Q%d.BMP' % bpp, bmp(idx, bpp, palette=pal, clr_used=5), np.array(pal, np.uint8)[idx])
    e, v = parcourir('I03', fich, imgs, 'Pillow et palettes courtes')
    e.pas_de_gel('parcours')


def abimes(rng):
    """100 fichiers faux. Rend [(nom, octets, message attendu ou None)]."""
    base = [fabrique(rng, f, 37, 23)[0] for f in (1, 4, 8, '565', 24, 32)]
    b24 = base[4]

    def patch(d, off, fmt, v):
        return d[:off] + struct.pack(fmt, v) + d[off + struct.calcsize(fmt):]
    out = [(b'', None), (b'B', None), (b'BM', 'coup\xe9 ou faux'), (b'PAS UN BMP\r\n' * 9, 'format non reconnu'),
           (b24[:14], 'coup\xe9 ou faux'), (b24[:40], 'coup\xe9 ou faux'), (b24[:54], 'coup\xe9 ou faux'), (b24[:len(b24) // 2], 'coup\xe9 ou faux'),
           (b24[:-5], 'coup\xe9 ou faux'), (base[2][:600], 'coup\xe9 ou faux'), (patch(base[2], 30, '<I', 1), 'format non reconnu'),
           (patch(base[1], 30, '<I', 2), 'format non reconnu'), (patch(b24, 18, '<i', 1281), 'image trop grande'),
           (patch(b24, 22, '<i', 1281), 'image trop grande'), (patch(b24, 18, '<i', 0x7FFFFFFF), None), (patch(b24, 22, '<i', -0x80000000), None),
           (patch(b24, 18, '<i', 0), None), (patch(b24, 22, '<i', 0), None), (patch(b24, 18, '<i', -37), None), (patch(b24, 28, '<H', 7), None),
           (patch(b24, 28, '<H', 0), None), (patch(b24, 10, '<I', 0xFFFFFFF0), None), (patch(b24, 10, '<I', len(b24) + 100), None),
           (patch(b24, 10, '<I', 0), None), (patch(b24, 14, '<I', 12), None), (patch(b24, 14, '<I', 0xFFFFFFFF), None),
           (patch(base[2], 46, '<I', 100000), None), (patch(base[2], 46, '<I', 0xFFFFFFFF), None), (patch(b24, 18, '<i', 65537), None),
           (patch(b24, 22, '<i', 65536), None)]
    while len(out) < 100:
        d = bytearray(rng.choice(base))
        k = rng.randrange(4)
        if k == 0:
            d = d[:rng.randrange(1, len(d))]
        elif k == 1:
            for _ in range(rng.randrange(1, 9)):
                d[rng.randrange(min(len(d), 60))] = rng.randrange(256)
        elif k == 2:
            o = rng.choice((10, 14, 18, 22, 28, 30, 46))
            d[o:o + 4] = struct.pack('<I', rng.choice((0, 1, 2, 0xFFFF, 0x10000, 0x7FFFFFFF, 0xFFFFFFFF, rng.getrandbits(32))))
        else:
            d = bytearray(b'BM') + bytearray(rng.getrandbits(8) for _ in range(rng.choice((10, 52, 80, 700))))
        out.append((bytes(d), None))
    return [('X%02d.BMP' % i, d, m) for i, (d, m) in enumerate(out)]


def I04_abimes():
    """§1, §6 : 100 fichiers abîmés : un message, jamais de plantage, l'image d'avant reste."""
    rng = random.Random(GRAINE if GRAINE is not None else 4)
    lot = abimes(rng)
    bon = unique(160, 100)
    der = unique(90, 70)
    fich = {n: d for n, d, _ in lot}
    fich['A.BMP'] = bmp(bon, 16, masques=M565)
    fich['Z.BMP'] = bmp(der, 16, masques=M565)
    e = Poste('I04', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, {'A.BMP': [bon], 'Z.BMP': [der]})
    v.montre('départ', 'A.BMP')
    faux, avant = [], e.zone(v.f)
    for n, d, msg in lot:
        e.touche(K_DROITE, apres=12)
        for _ in range(100):
            z = e.zone(v.f)
            e.b.images(4)
            if (z == e.zone(v.f)).all() and not chercher(z, '%'):
                break
        z = e.zone(v.f)
        if msg:
            if not chercher(z, '%s : ' % n, 0, v.f.h - 22) or not chercher(z, msg, 0, v.f.h - 22):
                faux.append((n, msg, 'message absent'))
            elif not (z[:v.f.h - 20] == avant[:v.f.h - 20]).all():
                faux.append((n, 'l\'image d\'avant a changé'))
        avant = z
        if not e.info(v.f.place):
            e.ok('le programme vit après %s' % n, False, 'disparu')
            raise Abandon('plantage sur %s : %r' % (n, d[:60]))
    e.ok('les fichiers au verdict certain : le message du contrat, l\'image d\'avant reste', not faux, faux[:8])
    e.ok('le programme vit après les 100 fichiers', e.info(v.f.place) is not None)
    e.touche(K_DROITE, apres=10)
    v.montre('après les 100 fichiers abîmés', 'Z.BMP')


def I05_messages():
    """§2, dispositions : chaque message, et l'image d'avant gardée ; dossier sans image."""
    e = Poste('I05a', ['IMAGES.IRX'], {})
    f = e.lancer('IMAGES.IRX')
    e.ok('« aucune image .BMP dans ce dossier »', e.attendre_texte(f, 'aucune image .BMP dans ce dossier', 120))
    e.ok('titre « Images » sans image', e.titre_est(f, 'Images'))
    e.ok('fond rvb(40, 40, 40)', (e.zone(f)[:150] == FOND_IM).all(), hex(int(e.zone(f)[5, 5])))
    e.car('+')
    e.car('1')
    e.touche(K_DROITE, apres=10)
    e.ok('touches sans image : rien ne casse', e.info(f.place) is not None)
    e.touche(K_ECHAP, apres=20)
    e.ok('Échap sans image : le programme quitte', e.info(f.place) is None)
    img = unique(100, 60)
    fich = {'B.BMP': bmp(img, 16, masques=M565), 'C.BMP': b'BM' + bytes(20), 'D.BMP': bmp(img, 16, masques=M565)[:-9]}
    e = Poste('I05b', ['IMAGES.IRX'], fich)
    f = e.lancer('IMAGES.IRX NOPE.BMP')
    e.ok('« NOPE.BMP : fichier introuvable »', e.attendre_texte(f, 'NOPE.BMP : fichier introuvable', 200))
    e.touche(K_ECHAP, apres=20)
    v = Vis(e, 'IMAGES.IRX B.BMP', fich, {'B.BMP': [img]})
    v.montre('ligne de commande', 'B.BMP')
    ref = e.zone(v.f)
    e.touche(K_DROITE, apres=30)
    e.ok('« C.BMP : … » : un refus', chercher(e.zone(v.f), 'C.BMP : ', 0, v.f.h - 22))
    e.ok('l\'image d\'avant reste sous la bande', (e.zone(v.f)[:-20] == ref[:-20]).all(), diff_dit(e.zone(v.f)[:-20], ref[:-20]))
    bande = e.zone(v.f)[-20:]
    e.ok('bande SOMBRE de 20 px, texte blanc', set(np.unique(bande)) == {SOMBRE, BLANC}, [hex(int(x)) for x in np.unique(bande)])
    e.touche(K_DROITE, apres=30)
    e.ok('« D.BMP : fichier coupé ou faux »', chercher(e.zone(v.f), 'D.BMP : fichier coup\xe9 ou faux', 0, v.f.h - 22))


def I06_ajustee():
    """§2 : ajustée (jamais agrandie), proportions, centrage ; 1 et & : taille réelle ; 0 et à : ajustée."""
    cas = {'A.BMP': (640, 480), 'B.BMP': (600, 100), 'C.BMP': (101, 640), 'D.BMP': (521, 401), 'E.BMP': (520, 400), 'F.BMP': (1280, 3),
           'G.BMP': (2, 1280), 'H.BMP': (33, 21), 'I.BMP': (777, 599)}
    imgs, fich = {}, {}
    rng = np.random.RandomState(6)
    for n, (w, h) in cas.items():
        a = (np.add.outer(np.arange(h) * 131, np.arange(w) * 7) + rng.randint(0, 3, (h, w))).astype(np.uint16)
        imgs[n] = [a]
        fich[n] = bmp(a, 16, masques=M565)
    e = Poste('I06', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, imgs)
    for k, n in enumerate(sorted(cas)):
        if k:
            e.touche(K_DROITE, apres=2)
        v.montre('ajustée %dx%d' % cas[n], n, titre=False)
    for n, t1, t0 in (('A.BMP', '1', '0'), ('A.BMP', '&', '\xe0')):
        while not e.titre_est(v.f, v.titre(n)):
            e.touche(K_DROITE, apres=20)
        v.montre('revenu', n, titre=False)
        img = imgs[n][0]
        e.car(t1, apres=60)
        trouve = trouver_vue(e.zone(v.f), img, 640, 480)
        e.ok('touche %s : taille réelle (640x480 dans 520x400), sans vide' % t1, trouve and trouve[0] <= 0 and trouve[0] >= 520 - 640
             and -80 <= trouve[1] <= 0, trouve)
        e.car(t0, apres=40)
        v.montre('touche %s : ajustée' % t0, n, titre=False)
    while not e.titre_est(v.f, v.titre('H.BMP')):
        e.touche(K_DROITE, apres=20)
    e.car('1', apres=30)
    v.montre('1 sur une petite image : taille réelle, centrée', 'H.BMP', titre=False)
    e.pas_de_gel('images ajustées et taille réelle')


def trouver_vue(z, img, l, h):
    """(ox, oy) tels que la zone est l'image montrée en l x h ; None sinon."""
    H, W = z.shape
    ih, iw = img.shape
    for cx, cy in ((W // 2, H // 2), (W // 3, H // 3), (W // 2 + 37, H // 2 + 11)):
        v = z[cy, cx]
        ou = np.argwhere(img == v)
        if len(ou) == 0 or len(ou) > 50:
            continue
        zx, zy = l // iw, h // ih
        for sy, sx in ou:
            for ox in range(cx - int(sx) * l // iw - max(2, zx + 1), cx - int(sx) * l // iw + 3):
                if not 0 <= (cx - ox) * iw // l < iw or (cx - ox) * iw // l != sx:
                    continue
                for oy in range(cy - int(sy) * h // ih - max(2, zy + 1), cy - int(sy) * h // ih + 3):
                    if (cy - oy) * ih // h != sy:
                        continue
                    if l <= W and ox != (W - l) // 2:
                        continue
                    if h <= H and oy != (H - h) // 2:
                        continue
                    if (rendu(img, W, H, l, h, ox, oy) == z).all():
                        return ox, oy
    return None


class Zoom:
    def __init__(self, e, v, img):
        self.e, self.v, self.img = e, v, img
        self.iw, self.ih = img.shape[1], img.shape[0]

    def taille(self, z):
        return max(1, int(self.iw * z)), max(1, int(self.ih * z))

    def vue(self, z, texte, maxi=400):
        l, h = self.taille(z)
        e = self.e
        e.garer()
        r = None
        for _ in range(maxi // 6):
            r = trouver_vue(e.zone(self.v.f), self.img, l, h)
            if r is not None:
                break
            e.b.images(6)
        e.ok('%s : zoom %s, l\'image %dx%d au pixel près' % (texte, z, l, h), r is not None, 'aucune place de l\'image ne donne cet écran')
        if r is None:
            raise Abandon(texte)
        return r

    def sous(self, z, o, p):
        """Le pixel de l'image sous le point p de la zone."""
        l, h = self.taille(z)
        return ((p[0] - o[0]) * self.iw // l, (p[1] - o[1]) * self.ih // h)

    def borne(self, z, o):
        l, h = self.taille(z)
        W, H = self.v.f.l, self.v.f.h
        ox = (W - l) // 2 if l <= W else min(0, max(W - l, o[0]))
        oy = (H - h) // 2 if h <= H else min(0, max(H - h, o[1]))
        return ox, oy

    def autour(self, z0, o0, z1, p, texte):
        """Vérifie que le pixel sous p est resté (sauf butée sur un bord)."""
        o1 = self.vue(z1, texte)
        l, h = self.taille(z1)
        W, H = self.v.f.l, self.v.f.h
        s0, s1 = self.sous(z0, o0, p), self.sous(z1, o1, p)
        jeu = 2 if z1 < 1 or z0 < 1 else 1
        for axe, (nom, lon, fen) in enumerate((('x', l, W), ('y', h, H))):
            if lon <= fen:
                continue
            butee = o1[axe] in (0, fen - lon)
            self.e.ok('%s : autour du pointeur, en %s le pixel %d reste dessous (±%d)' % (texte, nom, s0[axe], jeu),
                      abs(s0[axe] - s1[axe]) <= jeu or butee, 'avant %d, après %d, coin %s' % (s0[axe], s1[axe], o1))
        return o1


def I07_zoom():
    """§2 : ½, 1, 2, 4 ; + = - ) et la molette, autour du pointeur ; depuis « ajustée », le zoom d'à côté de ce que l'on voit ; bouts."""
    img = unique(320, 200)
    grande = unique(256, 256)
    big = np.repeat(np.repeat(unique(256, 256), 3, 0), 3, 1)          # 768 x 768, ajustée à 400 x 400 (0,52 fois)
    fich = {'A.BMP': bmp(img, 16, masques=M565), 'B.BMP': bmp(big, 16, masques=M565)}
    e = Poste('I07', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, {'A.BMP': [img], 'B.BMP': [big]})
    f = v.f
    v.montre('départ (320x200 : déjà à 1)', 'A.BMP')
    z = Zoom(e, v, img)
    o1 = (100, 100)
    p = (300, 230)
    e.vers(f.zx + p[0], f.zy + p[1])
    e.car('+', apres=20)
    o2 = z.autour(1, o1, 2, p, '« + » depuis ajustée')
    e.vers(f.zx + p[0], f.zy + p[1])
    e.car('=', apres=20)
    o4 = z.autour(2, o2, 4, p, '« = »')
    e.vers(f.zx + p[0], f.zy + p[1])
    e.car('+', apres=20)
    e.egal('« + » à 4 fois : ne change rien', z.vue(4, 'bout haut'), o4)
    e.vers(f.zx + p[0], f.zy + p[1])
    e.car('-', apres=20)
    o2 = z.autour(4, o4, 2, p, '« - »')
    e.vers(f.zx + p[0], f.zy + p[1])
    e.car(')', apres=20)
    o1b = z.autour(2, o2, 1, p, '« ) »')
    e.vers(f.zx + p[0], f.zy + p[1])
    e.car('-', apres=20)
    z.vue(0.5, '« - » jusqu\'à ½')
    e.car('-', apres=20)
    z.vue(0.5, '« - » à ½ : ne change rien')
    e.car('0', apres=20)
    v.montre('« 0 » après les zooms', 'A.BMP', titre=False)
    e.car('-', apres=20)
    z.vue(0.5, '« - » depuis ajustée (vue à 1) : le plus petit')
    e.car('0', apres=20)
    # molette
    for dz, avant, apres, q in ((1, 1, 2, (150, 130)), (1, 2, 4, (400, 300)), (-1, 4, 2, (260, 120)), (-1, 2, 1, (260, 200))):
        if avant == 1:
            oa = (100, 100)
        else:
            oa = z.vue(avant, 'avant la molette')
        e.molette(f.zx + q[0], f.zy + q[1], dz)
        e.b.images(15)
        z.autour(avant, oa, apres, q, 'molette %+d' % dz)
    # ajustée plus petite que ½ fois ? Non : 768 x 768 est vue à 400/768 = 0,52 : « + » donne 1, « - » donne ½
    e.car('0', apres=20)
    e.touche(K_DROITE, apres=10)
    v.montre('image réduite à 400x400', 'B.BMP')
    zb = Zoom(e, v, big)
    for signe, zz, t in (('+', 1, '« + » depuis 0,52 : 1 fois'), ('-', 0.5, '« - » depuis 0,52 : ½')):
        e.car('0', apres=40)
        v.montre('ajustée', 'B.BMP', titre=False)
        e.vers(f.zx + 260, f.zy + 200)
        e.car(signe, apres=60)
        l, h = zb.taille(zz)
        e.garer()
        att_ok = attendre_vue(e, f, big, l, h)
        e.ok(t, att_ok is not None)
    e.pas_de_gel('zooms')


def attendre_vue(e, f, img, l, h, maxi=300):
    for _ in range(maxi // 6):
        r = trouver_vue(e.zone(f), img, l, h)
        if r is not None:
            return r
        e.b.images(6)
    return None


def I08_glisser():
    """§2 : glisser avec le bouton gauche déplace l'image zoomée, du déplacement exact, sans jamais laisser de vide."""
    img = unique(320, 200)
    fich = {'A.BMP': bmp(img, 16, masques=M565)}
    e = Poste('I08', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, {'A.BMP': [img]})
    f = v.f
    v.montre('départ', 'A.BMP')
    z = Zoom(e, v, img)
    e.vers(f.zx + 260, f.zy + 200)
    e.car('+', apres=20)
    e.car('+', apres=20)
    o = z.vue(4, 'départ à 4 fois')
    for dx, dy in ((40, 30), (-113, -57), (7, -1), (-300, -250), (500, 400), (-90, 60)):
        c = (f.zx + 260, f.zy + 200)
        q = (max(2, c[0] + dx), max(2, c[1] + dy))
        e.tirer([c, q], attendre=8)
        att = z.borne(4, (o[0] + q[0] - c[0], o[1] + q[1] - c[1]))
        o = z.vue(4, 'glisser de (%d, %d)' % (dx, dy))
        e.egal('coin après glisser (%d, %d)' % (q[0] - c[0], q[1] - c[1]), o, att)
    e.car('-', apres=20)
    o = z.vue(2, 'à 2 fois : seul l\'axe x déborde')
    e.tirer([(f.zx + 260, f.zy + 200), (f.zx + 320, f.zy + 260)], attendre=8)
    e.egal('glisser à 2 fois : x bouge, y reste', z.vue(2, 'glisser à 2 fois'), z.borne(2, (o[0] + 60, o[1] + 60)))
    o = z.vue(2, 'avant le bouton droit')
    e.tirer([(f.zx + 260, f.zy + 200), (f.zx + 200, f.zy + 200)], btn=2, attendre=8)
    e.egal('glisser au bouton droit : rien', z.vue(2, 'après'), o)
    e.car('0', apres=20)
    e.tirer([(f.zx + 260, f.zy + 200), (f.zx + 100, f.zy + 100)], attendre=8)
    e.garer()
    v.montre('glisser une image qui tient : rien', 'A.BMP', titre=False)
    e.pas_de_gel('glisser')


def I09_dossier():
    """§2 : ← → Page haut Page bas en boucle ; rang ; ordre des codes des caractères ; les autres fichiers ignorés ; première image."""
    noms = ['ZZ.BMP', 'A_1.BMP', 'A1.BMP', 'A10.BMP', 'A2.BMP', 'AA.BMP', 'B~1.BMP', '9.BMP', 'M.BMP']
    fich, imgs = {}, {}
    for i, n in enumerate(noms):
        a = unique(40 + i, 30 + i) + np.uint16(1000 * i)
        fich[n] = bmp(a, 16, masques=M565)
        imgs[n] = [a]
    fich.update({'BMP.TXT': b'x', 'A.BMX': b'x', 'NOTE.BM': b'x'})
    e = Poste('I09', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, imgs)
    tri = v.noms
    v.montre('sans argument : la première', tri[0])
    for k in range(1, len(tri) + 1):
        e.touche(K_DROITE, apres=3)
        v.montre('→', tri[k % len(tri)])
    e.touche(K_GAUCHE, apres=3)
    v.montre('← depuis la première : la dernière', tri[-1])
    e.touche(K_PGBAS, apres=3)
    v.montre('Page bas', tri[0])
    e.touche(K_PGHAUT, apres=3)
    v.montre('Page haut', tri[-1])
    e.touche(K_GAUCHE, apres=3)
    v.montre('←', tri[-2])


def I10_presentation():
    """§2 : F : l'image suivante 5 s après la fin de chaque lecture, en boucle, jusqu'à une touche ou un clic ; Échap arrête sans quitter."""
    fich, imgs = {}, {}
    for i in range(3):
        a = unique(120, 90) + np.uint16(3000 * i + 11)
        fich['S%d.BMP' % i] = bmp(a, 16, masques=M565)
        imgs['S%d.BMP' % i] = [a]
    e = Poste('I10', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, imgs)
    v.montre('départ', 'S0.BMP')
    vues = [rendu_aj(imgs['S%d.BMP' % i][0], 520, 400) for i in range(3)]

    def laquelle():
        z = e.zone(v.f)
        for i, a in enumerate(vues):
            if (z == a).all():
                return i
        return None

    def jusqu_au_changement(maxi):
        a = laquelle()
        for k in range(maxi):
            e.b.images(1)
            b = laquelle()
            if b is not None and b != a:
                return k + 1, b
        return None, a
    e.car('f', apres=1)
    d, i = jusqu_au_changement(420)
    e.ok('F : l\'image suivante après 5 s environ (%s images)' % d, d is not None and i == 1 and 270 <= d <= 345, (d, i))
    for att in (2, 0, 1):
        d, i = jusqu_au_changement(420)
        e.ok('présentation : puis S%d, 5 s plus tard (%s images)' % (att, d), d is not None and i == att and 290 <= d <= 345, (d, i))
    e.car('z', apres=2)
    e.egal('une touche arrête la présentation', jusqu_au_changement(450)[0], None)
    e.car('f', apres=1)
    e.b.images(100)
    e.dans(v.f, 200, 200)
    e.garer()
    e.egal('un clic arrête la présentation', jusqu_au_changement(450)[0], None)
    e.car('f', apres=1)
    e.b.images(100)
    e.touche(K_ECHAP, apres=10)
    e.ok('Échap arrête la présentation sans quitter', e.info(v.f.place) is not None)
    e.egal('plus de changement', jusqu_au_changement(450)[0], None)
    e.touche(K_ECHAP, apres=20)
    e.ok('Échap ensuite : quitte', e.info(v.f.place) is None)


def etirer(e, f, l, h, lh=None):
    """Tire le coin bas droit : la zone utile devient l x h (ou `lh`, le minimum)."""
    w, H = (f.l + 11) & ~1, f.h + 27
    c = (f.x + w - 7, f.y + H - 7)
    e.tirer([c, (c[0] + l - f.l, c[1] + h - f.h)], attendre=5)
    e.b.images(30)
    e.garer()
    f.l, f.h = lh or (l, h)


def cadre_juste(e, f):
    img = e.ecran()
    return bool((img[f.zy + f.h, f.zx:f.zx + f.l] == NOIR).all() and (img[f.zy:f.zy + f.h, f.zx + f.l] == NOIR).all())


def I11_etirer():
    """§2 : la fenêtre s'étire (200 x 150 au moins) ; l'image est recalculée ; le zoom aussi."""
    a = np.repeat(np.repeat(unique(200, 150), 3, 0), 3, 1)        # 600 x 450
    fich = {'A.BMP': bmp(a, 16, masques=M565)}
    e = Poste('I11', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, {'A.BMP': [a]})
    f = v.f
    v.montre('départ', 'A.BMP')
    for l, h in ((700, 500), (300, 420), (640, 200), (202, 151)):
        etirer(e, f, l, h)
        e.ok('la fenêtre a pris %d x %d' % (l, h), cadre_juste(e, f), 'bord absent')
        v.montre('étirée %d x %d' % (l, h), 'A.BMP', titre=False)
    etirer(e, f, 120, 90, lh=(200, 150))
    e.ok('jamais sous 200 x 150', cadre_juste(e, f), 'bord absent')
    v.montre('au plus petit', 'A.BMP', titre=False)
    etirer(e, f, 500, 350)
    v.montre('relue après étirement', 'A.BMP', titre=False)     # une touche pendant la relecture l'arrêterait (contrat)
    e.car('1', apres=60)
    e.ok('1 après étirement : taille réelle', attendre_vue(e, f, a, 600, 450) is not None)
    etirer(e, f, 660, 480)
    e.ok('étirée plus grande que l\'image à 1 : centrée', attendre_vue(e, f, a, 600, 450) is not None,
         diff_dit(e.zone(f), rendu(a, f.l, f.h, 600, 450)))
    e.pas_de_gel('étirements')


def I12_lecture_arretee():
    """§2 : pendant une lecture, l'avancement en % ; Échap arrête (l'image d'avant reste, rien de plus) ; une autre touche arrête puis agit."""
    petit = unique(100, 80)
    g = np.repeat(np.repeat(unique(160, 120), 8, 0), 8, 1)        # 1280 x 960
    autre = unique(90, 60) + np.uint16(7777)
    fich = {'A.BMP': bmp(petit, 16, masques=M565), 'B.BMP': bmp(rgb_de(g), 24), 'C.BMP': bmp(autre, 16, masques=M565)}
    e = Poste('I12', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, {'A.BMP': [petit], 'B.BMP': [g], 'C.BMP': [autre]})
    f = v.f
    v.montre('départ', 'A.BMP')
    ref = e.zone(f)

    def lancer_lecture():
        e.touche(K_DROITE, apres=1)
        ok = e.attendre_texte(f, 'B.BMP : ', 120, pas=2)
        e.ok('pendant la lecture : « B.BMP : … % » au milieu', ok and chercher(e.zone(f), '%', 0, 150, 520, 250), 'absent')
        return ok
    lancer_lecture()
    e.b.images(20)
    z = e.zone(f)
    p = chercher(z, 'B.BMP : ', 0, 150, 520, 250)
    e.ok('le texte est blanc sur SOMBRE', p and set(np.unique(z[p[1]:p[1] + 16, p[0]:p[0] + 64])) == {BLANC, SOMBRE}, p)
    e.touche(K_ECHAP, apres=20)
    e.ok('Échap : « lecture arrêtée »', chercher(e.zone(f), 'lecture arr\xeat\xe9e', 0, f.h - 22))
    apres = e.zone(f)
    e.ok('Échap : la barre et le « % » partent', not chercher(apres, '%') and not chercher(apres, 'B.BMP : '))
    e.note('après l\'arrêt : %s (le contrat ne dit pas que l\'image d\'avant reste)' % ('image d\'avant' if (apres[:-20] == ref[:-20]).all()
           else 'fond seul, plus d\'image' if (apres[:-20] == FOND_IM).all() else 'autre chose'))
    e.ok('Échap pendant une lecture : ne quitte pas', e.info(f.place) is not None)
    e.b.images(200)
    e.ok('la lecture ne reprend pas', (e.zone(f)[:-20] == apres[:-20]).all())
    # une autre touche : arrête puis fait son effet
    e.touche(K_GAUCHE, apres=30)
    v.montre('← : retour', 'A.BMP', titre=False)
    lancer_lecture()
    e.b.images(15)
    e.touche(K_DROITE, apres=5)
    v.montre('→ pendant la lecture de B : arrêt puis image suivante', 'C.BMP')
    e.touche(K_ECHAP, apres=20)
    e.ok('Échap sans lecture : quitte', e.info(f.place) is None)


def I13_vivant():
    """§2 : lire une grosse image et la redessiner : le bureau vivant (jamais plus de 0,1 s), l'image paraît du haut vers le bas."""
    petit = unique(100, 80)
    g = np.repeat(np.repeat(unique(160, 120), 4, 0), 4, 1)        # 640 x 480
    fich = {'A.BMP': bmp(petit, 16, masques=M565), 'B.BMP': bmp(rgb_de(g), 24), 'C.BMP': bmp(np.dstack([rgb_de(g), g % 251]).astype(np.uint8), 32)}
    e = Poste('I13', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, {'A.BMP': [petit], 'B.BMP': [g], 'C.BMP': [g]})
    f = v.f
    v.montre('départ', 'A.BMP')
    k, pire = e.vivant(lambda: False, 60)
    e.note('pointeur au repos : arrêt le plus long %d images' % pire)
    e.gels()
    att = rendu_aj(g, 520, 400)
    for nom in ('B.BMP', 'C.BMP'):
        e.touche(K_DROITE, apres=1)
        k, pire = e.vivant(lambda: (e.zone(f) == att).all(), 1500)
        e.ok('%s (640x480) lue et peinte en %.1f s' % (nom, k / 60), (e.zone(f) == att).all(), diff_dit(e.zone(f), att))
        e.ok('lecture et peinture de %s : le pointeur ne s\'arrête jamais plus de 6 images (%d)' % (nom, pire), pire <= 6, pire)
        e.pas_de_gel('lecture et peinture de ' + nom)
    for t in ('1', '+', '0'):
        e.car(t, apres=1)
        k, pire = e.vivant(lambda: False, 90)
        e.ok('touche %s : pointeur vivant (%d images au plus)' % (t, pire), pire <= 6, pire)
        e.pas_de_gel('touche ' + t)
    e.b.images(30)
    e.b.gfx._engine(e.b.cpu.cycles)
    a = e.b.gfx.model.compteurs['pix']
    e.b.images(120)
    e.b.gfx._engine(e.b.cpu.cycles)
    d = e.b.gfx.model.compteurs['pix'] - a
    e.ok('au repos, rien ne se redessine', d == 0, '%d mots' % d)


def I14_memoire():
    """Dispositions : 1 280 x 1 280 acceptée ; si la mémoire graphique manque : « mémoire : image chargée en plus petit », sans plantage."""
    g = np.repeat(np.repeat(unique(160, 160), 8, 0), 8, 1)        # 1280 x 1280
    petit = unique(100, 80)
    fich = {'A.BMP': bmp(petit, 16, masques=M565), 'B.BMP': bmp(g, 16, masques=M565)}
    e = Poste('I14', ['IMAGES.IRX'], fich)
    v = Vis(e, 'IMAGES.IRX', fich, {'A.BMP': [petit], 'B.BMP': [g]})
    v.montre('départ', 'A.BMP')
    pris = []
    while e.libre_gfx() > 500000 and len(pris) < 10:
        r = e.fenetre_essai(1000, 300)
        if r < 0:
            break
        pris.append(r)
    e.note('mémoire graphique libre : %d mots' % e.libre_gfx())
    e.clic(v.f.x + 200, v.f.y + 11, apres=10)                   # la visionneuse repasse devant
    e.garer()
    e.touche(K_DROITE, apres=5)
    atts = [rendu_aj(i, 520, 400)[:380] for i in (g, g[::2, ::2], g[::4, ::4], g[::8, ::8])]
    for _ in range(600):
        e.b.images(5)
        z = e.zone(v.f)
        if any((z[:380] == a).all() for a in atts) and not chercher(z, '%'):
            break
    z = e.zone(v.f)
    e.ok('mémoire courte : l\'image est montrée quand même', any((z[:380] == a).all() for a in atts), diff_dit(z[:380], atts[0]))
    e.ok('« mémoire : image chargée en plus petit »', chercher(z, 'm\xe9moire : image charg\xe9e en plus petit', 0, 378), 'absent')
    e.ok('le programme vit', e.info(v.f.place) is not None)


# ======================================================================================================
#  Dessin : le modèle
# ======================================================================================================
PALETTE = [c565(*c) for c in ((0, 0, 0), (255, 255, 255), (128, 128, 128), (192, 192, 192), (160, 0, 0), (240, 40, 40), (255, 140, 0), (255, 230, 0),
                              (0, 120, 0), (100, 220, 60), (0, 190, 190), (0, 50, 200), (90, 170, 255), (140, 50, 180), (255, 120, 180), (140, 80, 30))]
RANGEES = {1: (1,), 2: (2, 2), 4: (2, 4, 4, 2), 8: (4, 6, 8, 8, 8, 8, 6, 4)}
OUTILS = {'crayon': (0, 0), 'gomme': (0, 1), 'ligne': (1, 0), 'remplir': (1, 1), 'rect': (2, 0), 'plein': (2, 1), 'ellipse': (3, 0),
          'ellipse_pleine': (3, 1), 'pipette': (4, 0), 'texte': (4, 1), 'choisir': (5, 0), 'annuler': (6, 0), 'refaire': (6, 1)}
TRAITS = {1: (2, 226), 2: (34, 226), 4: (2, 258), 8: (34, 258)}


def tampon(a, x, y, t, c):
    H, W = a.shape
    x0, y0 = x - t // 2, y - t // 2
    for j, n in enumerate(RANGEES[t]):
        yy = y0 + j
        if 0 <= yy < H:
            xa = x0 + (t - n) // 2
            a[yy, max(0, xa):max(0, min(W, xa + n))] = c


def points(x0, y0, x1, y1):
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x1 > x0 else -1), (1 if y1 > y0 else -1)
    err = dx + dy
    while True:
        yield x0, y0
        if x0 == x1 and y0 == y1:
            return
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def m_ligne(a, x0, y0, x1, y1, t, c):
    for x, y in points(x0, y0, x1, y1):
        tampon(a, x, y, t, c)


def m_rect(a, x0, y0, x1, y1, t, c, plein):
    if plein:
        a[min(y0, y1):max(y0, y1) + 1, min(x0, x1):max(x0, x1) + 1] = c
        return
    for q in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        m_ligne(a, *q, t, c)


def isqrt(n):
    import math
    return math.isqrt(n)


def bornes_ellipse(x0, y0, x1, y1):
    A, B = x1 - x0 + 1, y1 - y0 + 1
    r = []
    for y in range(y0, y1 + 1):
        dy = abs(2 * y - y0 - y1)
        s = isqrt((B * B - dy * dy) * 1024)
        d = A * s // (32 * B)
        xa = -((-(x0 + x1 - d)) // 2)
        xb = (x0 + x1 + d) // 2
        if xb < xa:
            xb = xa
        r.append((xa, xb))
    return r


def m_ellipse(a, x0, y0, x1, y1, t, c, plein):
    x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    H, W = a.shape
    r = bornes_ellipse(x0, y0, x1, y1)
    n = len(r)
    for i, (xa, xb) in enumerate(r):
        y = y0 + i
        if plein:
            a[y, xa:xb + 1] = c
        elif i == 0 or i == n - 1:
            for x in range(xa, xb + 1):
                tampon(a, x, y, t, c)
        else:
            g = max(xa, max(r[i - 1][0], r[i + 1][0]) - 1)
            d = min(xb, min(r[i - 1][1], r[i + 1][1]) + 1)
            for x in list(range(xa, g + 1)) + list(range(d, xb + 1)):
                tampon(a, x, y, t, c)


def m_remplir(a, x, y, c):
    """Les pixels de même couleur qui se touchent par un côté."""
    H, W = a.shape
    v = a[y, x]
    if v == c:
        return
    pile = [(x, y)]
    while pile:
        x, y = pile.pop()
        if a[y, x] != v:
            continue
        li = a[y]
        g = x
        while g > 0 and li[g - 1] == v:
            g -= 1
        d = x
        while d < W - 1 and li[d + 1] == v:
            d += 1
        li[g:d + 1] = c
        for yy in (y - 1, y + 1):
            if 0 <= yy < H:
                ou = np.nonzero(a[yy, g:d + 1] == v)[0]
                if len(ou):
                    debuts = ou[np.insert(np.diff(ou) > 1, 0, True)]
                    pile.extend((g + int(k), yy) for k in debuts)


_police = None


def m_texte(a, x, y, s, c):
    global _police
    if _police is None:
        _police = E.gm.load_font(os.path.join(E.B.IM1, 'font_ref.hex'))
    H, W = a.shape
    for k, ch in enumerate(s.encode('latin-1')):
        for j in range(16):
            o = _police[ch * 16 + j]
            for b in range(8):
                xx, yy = x + 8 * k + b, y + j
                if o >> (7 - b) & 1 and 0 <= xx < W and 0 <= yy < H:
                    a[yy, xx] = c


class Dessin:
    def __init__(self, e, ligne='DESSIN.IRX', w=400, h=300, a=None):
        self.e = e
        self.f = e.lancer(ligne, attendre=80)
        self.gels_lancement = e.gels()
        self.a = np.full((h, w), BLANC, np.uint16) if a is None else a.copy()
        self.c1, self.c2, self.t, self.outil = PALETTE[0], PALETTE[1], None, 'crayon'
        self.sx = self.sy = 0

    # ---- la fenêtre ----
    def pt(self, x, y):
        """Point de l'écran du pixel (x, y) de la feuille."""
        return self.f.zx + 68 + x - self.sx, self.f.zy + y - self.sy

    def choisir_outil(self, nom):
        r, c = OUTILS[nom]
        self.e.dans(self.f, 2 + 32 * c + 16, 2 + 32 * r + 16)
        if nom not in ('annuler', 'refaire'):
            self.outil = nom
        self.e.garer()

    def trait(self, t):
        x, y = TRAITS[t]
        self.e.dans(self.f, x + 16, y + 16)
        self.t = t
        self.e.garer()

    def couleur(self, k, deux=False):
        self.e.dans(self.f, 68 + 24 * k + 11, 402 + 12, btn=2 if deux else 1)
        if deux:
            self.c2 = PALETTE[k]
        else:
            self.c1 = PALETTE[k]
        self.e.garer()

    def vue(self):
        H, W = self.a.shape
        z = self.e.zone(self.f)
        return z[0:min(384, H), 68:68 + min(512, W)]

    def modele_vu(self):
        H, W = self.a.shape
        return self.a[self.sy:self.sy + min(384, H), self.sx:self.sx + min(512, W)]

    def juge(self, texte, maxi=240, masque=None):
        e = self.e
        k = 0
        while True:
            z, a = self.vue(), self.modele_vu()
            if masque is not None:
                z = np.where(masque, a, z)
            if z.shape == a.shape and (z == a).all():
                return e.ok('%s : la feuille au pixel près' % texte, True)
            if k >= maxi:
                e.ok('%s : la feuille au pixel près' % texte, False, diff_dit(z, a) if z.shape == a.shape else (z.shape, a.shape))
                self.a = self.recaler()
                return False
            e.b.images(5)
            k += 5

    def recaler(self):
        a = self.a.copy()
        z = self.vue()
        a[self.sy:self.sy + z.shape[0], self.sx:self.sx + z.shape[1]] = z
        return a

    # ---- les outils ----
    def coul(self, btn):
        if self.outil == 'gomme':
            return self.c1 if btn == 2 else self.c2
        return self.c2 if btn == 2 else self.c1

    def crayon(self, pts, btn=1, attendre=3):
        t = self.t or 1
        c = self.coul(btn)
        q = releves(pts)
        self.e.tirer([self.pt(*p) for p in q], btn=btn, attendre=attendre)
        tampon(self.a, q[0][0], q[0][1], t, c)
        for p0, p1 in zip(q, q[1:]):
            m_ligne(self.a, p0[0], p0[1], p1[0], p1[1], t, c)
        self.e.garer()

    def borne(self, p):
        H, W = self.a.shape
        return min(W - 1, max(0, p[0])), min(H - 1, max(0, p[1]))

    def maj(self, p0, p1):
        """Le bout corrigé par Maj."""
        H, W = self.a.shape
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        if self.outil == 'ligne':
            if abs(dy) * 12 < abs(dx) * 5:
                return p1[0], p0[1]
            if abs(dx) * 12 < abs(dy) * 5:
                return p0[0], p1[1]
        c = max(abs(dx), abs(dy))
        sx, sy = (1 if dx >= 0 else -1), (1 if dy >= 0 else -1)
        c = min(c, (W - 1 - p0[0]) if sx > 0 else p0[0], (H - 1 - p0[1]) if sy > 0 else p0[1])
        return p0[0] + sx * c, p0[1] + sy * c

    def poser_forme(self, a, p0, p1, c):
        t = self.t or 1
        o = self.outil
        if o == 'ligne':
            m_ligne(a, p0[0], p0[1], p1[0], p1[1], t, c)
        elif o in ('rect', 'plein'):
            m_rect(a, p0[0], p0[1], p1[0], p1[1], t, c, o == 'plein')
        else:
            m_ellipse(a, p0[0], p0[1], p1[0], p1[1], t, c, o == 'ellipse_pleine')

    def forme(self, p0, p1, btn=1, maj=False, apercu=None, via=()):
        c = self.coul(btn)
        q = self.borne(p1)
        if maj:
            q = self.maj(p0, q)
        self.e.tirer([self.pt(*p0)] + [self.pt(*p) for p in via] + [self.pt(*p1)], btn=btn, mods=(MAJ,) if maj else (), lacher=apercu is None)
        if apercu is not None:
            essai = self.a.copy()
            self.poser_forme(essai, p0, q, c)
            H, W = self.modele_vu().shape
            m = np.zeros((H, W), bool)
            px, py = self.pt(*p1)
            zx, zy = px - self.f.zx - 68, py - self.f.zy
            m[max(0, zy):max(0, zy + 20), max(0, zx):max(0, zx + 12)] = True
            garde, self.a = self.a, essai
            self.juge(apercu + ' : on la voit pendant qu\'on tire', masque=m, maxi=30)
            self.a = garde
            self.e.b.souris(0, 0, 0)
            self.e.b.images(4)
            if maj:
                self.e.b.cpu.touche(MAJ, False)
            self.e.b.images(2)
        self.poser_forme(self.a, p0, q, c)
        self.e.garer()

    def remplir(self, p, btn=1):
        c = self.coul(btn)
        self.e.dans(self.f, 68 + p[0] - self.sx, p[1] - self.sy, btn=btn, apres=10)
        m_remplir(self.a, p[0], p[1], c)
        self.e.garer()

    def message(self, texte, maxi=600):
        return self.e.attendre_texte(self.f, texte, maxi, y0=430, y1=450)

    def enregistre(self, nom, maxi=600):
        """« NOM enregistré. » (dispositions) ou « NOM : enregistré. » (ce que le programme écrit) : le contrat ne fixe pas le texte."""
        for k in range(maxi // 3 + 1):
            if self.e.texte_zone(self.f, '%s : enregistr\xe9.' % nom, 430, 450) or self.e.texte_zone(self.f, '%s enregistr\xe9.' % nom, 430, 450):
                return True
            if maxi:
                self.e.b.images(3)
        return False

    # ---- fichiers et dialogues ----
    def dialogue_nom(self, nom):
        e = self.e
        e.b.images(10)
        e.dans(self.f, 300, 184)
        for _ in range(16):
            e.touche(K_RETOUR, apres=0)
        e.b.images(4)
        e.taper(nom.lower())
        e.touche(K_ENTREE, apres=5)
        e.garer()

    def ouvrir(self, nom):
        self.e.ctrl('o', apres=10)
        self.dialogue_nom(nom)

    def enregistrer_sous(self, nom):
        self.e.ctrl('s', mods=(MAJ,), apres=10)
        self.dialogue_nom(nom)

    def nouveau(self, w, h):
        e = self.e
        e.ctrl('n', apres=15)
        if self.question():                                  # travail pas enregistré : on l'abandonne
            e.car('n', apres=15)
        for y, v in ((156, w), (192, h)):
            e.dans(self.f, 404, y)
            for _ in range(5):
                e.touche(K_RETOUR, apres=0)
            e.b.images(3)
            e.taper(str(v))
        e.touche(K_ENTREE, apres=30)
        e.garer()
        self.a = np.full((h, w), BLANC, np.uint16)
        self.sx = self.sy = 0

    def etat(self, texte):
        """La ligne d'état quand le pointeur est sur la feuille."""
        self.e.vers(*self.pt(self.sx + 9, self.sy + 40))
        self.e.b.images(3)
        self.e.vers(*self.pt(self.sx + 20, self.sy + 40))
        self.e.b.images(20)
        ok = self.e.texte_zone(self.f, texte, 430, 450) is not None
        self.e.garer()
        return ok

    def question(self):
        return chercher(self.e.zone(self.f), 'Enregistrer ? o / n / \xc9chap') is not None

    def annuler(self):
        self.e.ctrl('z', apres=8)

    def refaire(self):
        self.e.ctrl('y', apres=8)


def releves(pts):
    """Les places par où passe le pointeur : un rapport de souris porte au plus 127 sur chaque axe."""
    out = [tuple(pts[0])]
    for q in pts[1:]:
        x, y = out[-1]
        while (x, y) != tuple(q):
            x += max(-127, min(127, q[0] - x))
            y += max(-127, min(127, q[1] - y))
            out.append((x, y))
    return out


def bmp_dessin(a):
    return bmp(a, 16, masques=M565)


def verifie_bmp(e, data, a, texte):
    """Le fichier écrit : 14 + 40 + 12 octets, 565, de bas en haut, lignes à 4 octets ; relu par Pillow."""
    H, W = a.shape
    if data is None:
        return e.ok('%s : le fichier existe' % texte, False, 'absent')
    taille = 66 + ((W * 2 + 3) & ~3) * H
    try:
        sig, fs, _, _, off = struct.unpack_from('<2sIHHI', data, 0)
        hdr, w, h, pl, bpp, comp = struct.unpack_from('<IiiHHI', data, 14)
        mq = struct.unpack_from('<III', data, 54)
    except struct.error:
        return e.ok('%s : en-tête' % texte, False, len(data))
    e.ok('%s : en-tête 14 + 40 + 12, 16 bits, masques 565, hauteur positive, %d octets' % (texte, taille),
         (sig, off, hdr, w, h, pl, bpp, comp, mq, len(data), fs) == (b'BM', 66, 40, W, H, 1, 16, 3, M565, taille, taille),
         (sig, off, hdr, w, h, pl, bpp, comp, mq, len(data), fs))
    try:
        im = Image.open(io.BytesIO(data))
        vu = cv(np.array(im.convert('RGB')))
    except Exception as ex:      # noqa: BLE001
        return e.ok('%s : Pillow l\'ouvre' % texte, False, ex)
    return e.ok('%s : relu par Pillow, au pixel près' % texte, vu.shape == a.shape and (vu == a).all(), diff_dit(vu, a) if vu.shape == a.shape else vu.shape)


def D01_fenetre():
    """§3, dispositions : la fenêtre, la feuille de 400 x 300, les cases, la palette, l'état ; le lancement ne fige pas."""
    e = Poste('D01', ['DESSIN.IRX'])
    d = Dessin(e)
    z = e.zone(d.f)
    e.ok('lancement : aucun gel de plus de 200 ms (§8)', all(m <= 200 for _, m in d.gels_lancement), d.gels_lancement)
    d.juge('feuille neuve blanche 400 x 300')
    e.ok('gris SOMBRE autour', (z[0:384, 470:579] == SOMBRE).all() and (z[302:383, 68:468] == SOMBRE).all(), hex(int(z[340, 200])))
    e.ok('crayon : case BLEUE, gomme non', z[4, 4] == BLEU and z[4, 36] != BLEU, (hex(int(z[4, 4])), hex(int(z[4, 36]))))
    for k, c in enumerate(PALETTE):
        if z[402 + 12, 68 + 24 * k + 11] != c:
            e.ok('couleur %d de la palette' % k, False, hex(int(z[414, 68 + 24 * k + 11])))
            break
    else:
        e.ok('les 16 couleurs de la palette', True)
    e.ok('première couleur noire, deuxième blanche', z[404, 24] == PALETTE[0] and z[427, 58] == PALETTE[1], (hex(int(z[404, 24])), hex(int(z[427, 58]))))
    e.ok('état : « Crayon » et « 400 × 300 »', d.message('Crayon', 30) and e.texte_zone(d.f, '400 \xd7 300', 430, 450))
    d.couleur(5)
    d.couleur(11, deux=True)
    z = e.zone(d.f)
    e.ok('clic gauche : première couleur ; droit : deuxième', z[404, 24] == PALETTE[5] and z[427, 58] == PALETTE[11], (hex(int(z[404, 24])), hex(int(z[427, 58]))))
    for t, (x, y) in TRAITS.items():
        d.trait(t)
        z = e.zone(d.f)
        sel = [tt for tt, (xx, yy) in TRAITS.items() if z[yy + 2, xx + 2] == BLEU]
        e.egal('case du trait %d px BLEUE, elle seule' % t, sel, [t])
    for nom in ('gomme', 'ligne', 'remplir', 'rect', 'plein', 'ellipse', 'ellipse_pleine', 'pipette', 'texte', 'choisir', 'crayon'):
        d.choisir_outil(nom)
        z = e.zone(d.f)
        sel = [n for n, (r, c) in OUTILS.items() if z[2 + 32 * r + 2, 2 + 32 * c + 2] == BLEU]
        e.egal('outil %s choisi' % nom, sel, [nom])
    for touche, nom in (('g', 'gomme'), ('l', 'ligne'), ('f', 'remplir'), ('r', 'rect'), ('R', 'plein'), ('e', 'ellipse'), ('E', 'ellipse_pleine'),
                        ('p', 'pipette'), ('t', 'texte'), ('s', 'choisir'), ('c', 'crayon')):
        if nom == 'choisir':
            d.choisir_outil('crayon')
        e.car(touche, apres=5)
        z = e.zone(d.f)
        r, c = OUTILS[nom]
        e.ok('touche %s : %s' % (touche, nom), z[2 + 32 * r + 2, 2 + 32 * c + 2] == BLEU)
    for touche, t in (('1', 1), ('2', 2), ('3', 4), ('4', 8), ('&', 1), ('\xe9', 2), ('"', 4), ("'", 8)):
        e.car(touche, apres=5)
        x, y = TRAITS[t]
        e.ok('touche %s : trait %d px' % (touche, t), e.zone(d.f)[y + 2, x + 2] == BLEU)
    d.juge('après les choix, la feuille n\'a pas changé')


def D02_crayon():
    """§3 : crayon et gomme, traits 1, 2, 4, 8 ; deuxième couleur au bouton droit ; aucun trou à la souris rapide ; bords."""
    e = Poste('D02', ['DESSIN.IRX'])
    d = Dessin(e)
    for i, t in enumerate((1, 2, 4, 8)):
        d.trait(t)
        y = 20 + 60 * i
        d.crayon([(10, y)])
        d.crayon([(30, y), (70, y + 30), (71, y), (130, y + 7), (90, y + 40), (90, y + 5)])
        d.juge('crayon %d px : un point et une ligne brisée' % t)
    d.couleur(5, deux=True)
    d.trait(4)
    d.crayon([(160, 20), (240, 60)], btn=2)
    d.juge('bouton droit : la deuxième couleur')
    d.choisir_outil('gomme')
    d.trait(8)
    d.crayon([(0, 50), (399, 90)])
    d.juge('gomme : la deuxième couleur, 8 px')
    d.crayon([(399, 110), (0, 150)], btn=2)
    d.juge('gomme au bouton droit : la première couleur')
    d.choisir_outil('crayon')
    d.couleur(0)
    d.trait(8)
    d.crayon([(0, 0), (399, 0), (399, 299), (0, 299), (0, 250)])
    d.juge('traits de 8 px sur les quatre bords')
    d.trait(1)
    d.crayon([(200, 200), (500, 200), (500, 250)])
    d.juge('un tracé qui sort de la feuille est coupé au bord', maxi=60)
    d.trait(1)
    d.couleur(11)
    pts = [(150, 100), (270, 220), (390, 100), (270, 130), (160, 280), (170, 100), (290, 101)]
    avant = d.a.copy()
    d.crayon(pts, attendre=0)
    e.b.images(60)
    z = d.vue()
    neuf = (z == PALETTE[11]) & (avant != PALETTE[11])
    vus = set(map(tuple, np.argwhere(neuf)))
    pile, comp = [(100, 150)], set()
    while pile:
        y, x = pile.pop()
        if (y, x) in comp or z[y, x] != PALETTE[11]:
            continue
        comp.add((y, x))
        pile += [(y + a, x + b) for a in (-1, 0, 1) for b in (-1, 0, 1) if 0 <= y + a < 300 and 0 <= x + b < 400]
    e.ok('souris rapide (120 px par relevé) : un seul trait sans trou, du début à la fin', (101, 290) in comp and not (vus - comp),
         '%d pixels hors du trait' % len(vus - comp))
    d.juge('souris rapide : chaque relevé relié au précédent', maxi=20)


def D03_formes():
    """§3 : ligne, rectangle, ellipse, vides et pleins, 4 traits ; vus pendant qu'on tire ; bouts ramenés dans la feuille ; bouton droit."""
    e = Poste('D03', ['DESSIN.IRX'])
    d = Dessin(e)
    d.couleur(5, deux=True)
    d.choisir_outil('ligne')
    for i, t in enumerate((1, 2, 4, 8)):
        d.trait(t)
        d.forme((20 + i * 90, 20), (80 + i * 90, 47 + i * 5), apercu='ligne' if t == 4 else None)
        d.forme((80 + i * 90, 100), (25 + i * 90, 62), via=[(10, 10)])
    d.juge('lignes, 4 traits, dans les deux sens')
    d.forme((200, 150), (460, 330), btn=2)
    d.juge('ligne au bouton droit, bout ramené dans la feuille', maxi=60)
    d.nouveau(400, 300)
    d.choisir_outil('rect')
    for i, t in enumerate((1, 2, 4, 8)):
        d.trait(t)
        d.forme((20 + i * 95, 20), (90 + i * 95, 70), apercu='rectangle' if t == 2 else None)
        d.forme((95 + i * 95, 130), (25 + i * 95, 85))
    d.juge('rectangles vides, 4 traits')
    d.choisir_outil('plein')
    d.forme((20, 150), (120, 200), apercu='rectangle plein')
    d.forme((230, 200), (130, 150), btn=2)
    d.forme((250, 150), (250, 150))
    d.juge('rectangles pleins, bords compris, et d\'un seul pixel')
    d.choisir_outil('ellipse')
    for i, t in enumerate((1, 2, 4, 8)):
        d.trait(t)
        d.forme((12 + i * 98, 210), (92 + i * 98, 255), apercu='ellipse' if t == 1 else None)
    d.juge('ellipses vides, 4 traits')
    d.choisir_outil('ellipse_pleine')
    d.forme((20, 260), (100, 295), apercu='ellipse pleine')
    d.forme((110, 260), (110, 295))
    d.forme((120, 270), (200, 270))
    d.forme((260, 295), (210, 260), btn=2)
    d.forme((300, 258), (331, 296))
    d.juge('ellipses pleines, et plates')
    d.choisir_outil('ellipse')
    d.trait(1)
    d.forme((330, 140), (470, 340))
    d.juge('ellipse dont le bout sort de la feuille', maxi=60)


def D04_maj():
    """§3 : Maj : ligne à 0, 45 ou 90 degrés ; carré et cercle (le plus grand des deux écarts, limité par la feuille)."""
    e = Poste('D04', ['DESSIN.IRX'])
    d = Dessin(e)
    d.choisir_outil('ligne')
    d.trait(1)
    d.forme((20, 20), (120, 55), maj=True, apercu='ligne avec Maj')
    d.forme((20, 80), (55, 180), maj=True)
    d.juge('Maj : ligne à plat et droite')
    d.forme((100, 100), (180, 178), maj=True)
    d.forme((300, 100), (219, 180), maj=True)
    z = d.vue()
    for p0, p1, sx, sy in (((100, 100), (180, 178), 1, 1), ((300, 100), (219, 180), -1, 1)):
        mini, maxi = 70, 82
        juste = [n for n in range(mini, maxi) if all(z[p0[1] + sy * k, p0[0] + sx * k] == PALETTE[0] for k in range(n + 1))]
        e.ok('Maj : ligne à 45° exacte depuis %s' % (p0,), juste, 'pas de diagonale')
    d.a = d.recaler()
    d.choisir_outil('rect')
    d.forme((150, 20), (230, 60), maj=True, apercu='carré avec Maj')
    d.forme((300, 70), (280, 10), maj=True)
    d.choisir_outil('ellipse_pleine')
    d.forme((20, 200), (50, 280), maj=True)
    d.choisir_outil('plein')
    d.forme((200, 250), (380, 260), maj=True)
    d.choisir_outil('ellipse')
    d.forme((390, 190), (330, 200), maj=True)
    d.juge('Maj : carrés et cercles, limités par la feuille')


def labyrinthe(w, h, pas, graine):
    """Murs d'un pixel noir, couloirs de pas - 1 pixels blancs."""
    rng = random.Random(graine)
    nx, ny = (w - 1) // pas, (h - 1) // pas
    a = np.full((h, w), BLANC, np.uint16)
    for i in range(nx + 1):
        a[0:ny * pas + 1, i * pas] = 0
    for j in range(ny + 1):
        a[j * pas, 0:nx * pas + 1] = 0
    vu, pile = {(0, 0)}, [(0, 0)]
    while pile:
        x, y = pile[-1]
        v = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + dx < nx and 0 <= y + dy < ny and (x + dx, y + dy) not in vu]
        if not v:
            pile.pop()
            continue
        q = rng.choice(v)
        if q[0] != x:
            a[y * pas + 1:(y + 1) * pas, max(x, q[0]) * pas] = BLANC
        else:
            a[max(y, q[1]) * pas, x * pas + 1:(x + 1) * pas] = BLANC
        vu.add(q)
        pile.append(q)
    return a


def D05_remplir():
    """§3, §6 : remplir : par les côtés seulement ; un labyrinthe de 400 x 300 ; le bureau vivant ; annuler."""
    lab = labyrinthe(400, 300, 4, 5)
    lab[8:13, 390:399] = BLANC
    fich = {'LAB.BMP': bmp_dessin(lab)}
    e = Poste('D05', ['DESSIN.IRX'], fich)
    d = Dessin(e, 'DESSIN.IRX LAB.BMP', a=lab)
    d.juge('le labyrinthe ouvert par la ligne de commande')
    e.gels()
    d.choisir_outil('remplir')
    d.couleur(5)
    attendu = lab.copy()
    m_remplir(attendu, 2, 2, PALETTE[5])
    e.note('labyrinthe : %d pixels à remplir' % int((attendu != lab).sum()))
    e.vers(*d.pt(2, 2))
    e.b.images(3)
    e.b.souris(0, 0, 1)
    e.b.images(2)
    e.b.souris(0, 0, 0)
    e.b.images(1)
    k, pire = e.vivant(lambda: (d.vue() == attendu).all(), 3000)
    d.a = attendu
    d.juge('labyrinthe rempli (%.1f s)' % (k / 60), maxi=60)
    e.ok('remplir : le pointeur ne s\'arrête jamais plus de 0,3 s (%d images)' % pire, pire <= 18, pire)
    e.pas_de_gel('remplir le labyrinthe', tolere=300)
    e.ok('pas de « remplissage incomplet »', not e.texte_zone(d.f, 'incomplet', 430, 450))
    d.annuler()
    d.a = lab.copy()
    d.juge('annuler le remplissage', maxi=60)
    d.refaire()
    d.a = attendu.copy()
    d.juge('refaire le remplissage', maxi=60)
    d.annuler()
    d.a = lab.copy()
    d.juge('de nouveau le labyrinthe vide', maxi=60)
    d.couleur(8)
    e.vers(*d.pt(2, 2))
    e.b.images(3)
    e.b.souris(0, 0, 1)
    e.b.images(2)
    e.b.souris(0, 0, 0)
    e.b.images(6)
    part = int((d.vue() != lab).sum())
    e.touche(K_ECHAP, apres=60)
    e.garer()
    if part < int((attendu != lab).sum()):
        d.juge('Échap pendant le remplissage (%d pixels déjà vus) : annulé' % part, maxi=120)
    else:
        e.ok('remplissage encore en cours au moment d\'Échap', False, part)
    d.a = d.recaler()
    d.couleur(5)
    d.remplir((2, 2))
    d.juge('remplir de nouveau après Échap', maxi=1200)
    d.couleur(11, deux=True)
    d.remplir((0, 0), btn=2)
    d.juge('remplir les murs au bouton droit', maxi=300)
    # deux cases qui ne se touchent que par un coin
    d.nouveau(400, 300)
    d.choisir_outil('plein')
    d.couleur(0)
    d.forme((10, 10), (20, 20))
    d.forme((21, 21), (31, 31))
    d.choisir_outil('remplir')
    d.couleur(8)
    d.remplir((15, 15))
    d.juge('deux carrés joints par un coin : un seul est rempli')
    d.remplir((15, 15))
    d.juge('remplir avec la même couleur : rien', maxi=30)
    d.couleur(6)
    d.remplir((399, 299))
    d.juge('remplir le fond entier', maxi=600)


def D06_pipette_texte():
    """§3 : pipette (gauche, droit) ; texte : pose à (x, y - 8), transparent, Retour arrière, Échap, Entrée, clic ailleurs, autre outil, 60 au plus."""
    e = Poste('D06', ['DESSIN.IRX'])
    d = Dessin(e)
    d.choisir_outil('plein')
    d.couleur(7)
    d.forme((10, 10), (60, 60))
    d.couleur(13)
    d.forme((70, 10), (120, 60))
    d.couleur(0)
    d.choisir_outil('pipette')
    e.dans(d.f, 68 + 30, 30)
    d.c1 = PALETTE[7]
    e.dans(d.f, 68 + 90, 30, btn=2)
    d.c2 = PALETTE[13]
    e.garer()
    z = e.zone(d.f)
    e.ok('pipette : gauche la première, droit la deuxième', z[404, 24] == PALETTE[7] and z[427, 58] == PALETTE[13], (hex(int(z[404, 24])), hex(int(z[427, 58]))))
    d.juge('la pipette ne dessine pas')
    d.couleur(0)
    d.choisir_outil('texte')

    def taper(x, y, s):
        e.dans(d.f, 68 + x, y, apres=5)
        e.garer()
        e.taper(s)
    taper(30, 100, 'Bonjour, 123')
    e.touche(K_ENTREE, apres=10)
    m_texte(d.a, 30, 92, 'Bonjour, 123', d.c1)
    d.juge('Entrée pose le texte à (x, y - 8), fond transparent')
    taper(10, 30, 'abx')
    e.touche(K_RETOUR, apres=2)
    e.taper('c')
    e.dans(d.f, 68 + 200, 250, apres=10)
    e.garer()
    m_texte(d.a, 10, 22, 'abc', d.c1)
    e.touche(K_ECHAP, apres=10)
    d.juge('Retour arrière efface ; un clic ailleurs pose ; Échap abandonne le texte suivant')
    taper(30, 150, 'perdu')
    e.touche(K_ECHAP, apres=10)
    d.juge('Échap : abandonné')
    taper(30, 180, 'outil')
    d.choisir_outil('crayon')
    m_texte(d.a, 30, 172, 'outil', d.c1)
    d.juge('un autre outil pose le texte')
    d.choisir_outil('texte')
    d.couleur(5)
    taper(2, 220, 'x' * 65)
    e.touche(K_ENTREE, apres=10)
    m_texte(d.a, 2, 212, 'x' * 60, d.c1)
    d.juge('60 caractères au plus, coupés au bord', maxi=120)
    taper(380, 296, 'WWWW')
    e.touche(K_ENTREE, apres=10)
    m_texte(d.a, 380, 288, 'WWWW', d.c1)
    d.juge('texte coupé au coin de la feuille')
    taper(30, 250, 'abd')                                 # le curseur (rapport 34 §9) : ← insère, Début, Suppr, Fin
    e.touche(0x50, apres=2)
    e.taper('c')
    e.touche(0x4A, apres=2)
    e.touche(0x4C, apres=2)
    e.touche(0x4D, apres=2)
    e.taper('e')
    e.touche(K_ENTREE, apres=10)
    m_texte(d.a, 30, 242, 'bcde', d.c1)
    d.juge('curseur dans le texte : « abd », ← c, Début, Suppr, Fin e')
    e.dans(d.f, 468, 414, apres=15)
    e.ok('« + » : le dialogue de la couleur (bandeau BLEU)', (e.zone(d.f)[114:118, 200:400] == BLEU).any())
    for y, v in ((142, 200), (170, 100), (198, 40)):
        e.dans(d.f, 172 + v, y + 6, apres=5)
    e.dans(d.f, 324, 244, apres=15)
    e.garer()
    d.c1 = c565(200, 100, 40)
    z = e.zone(d.f)
    e.ok('couleur au choix (200, 100, 40) : première couleur', z[404, 24] == d.c1, (hex(int(z[404, 24])), hex(d.c1)))
    d.choisir_outil('plein')
    d.forme((200, 20), (260, 60))
    d.juge('on dessine avec la couleur choisie')


def D07_choisir():
    """§3 : choisir : tirer trace un pointillé ; déplacer (la place quittée prend la deuxième couleur) ; Ctrl au lâcher : copier ; Suppr ; Échap."""
    motif = np.full((300, 400), BLANC, np.uint16)
    rng = np.random.RandomState(7)
    motif[20:100, 20:120] = np.array(PALETTE, np.uint16)[rng.randint(0, 16, (80, 100))]
    e = Poste('D07', ['DESSIN.IRX'], {'M.BMP': bmp_dessin(motif)})
    d = Dessin(e, 'DESSIN.IRX M.BMP', a=motif)
    d.juge('motif ouvert')
    d.couleur(9, deux=True)
    d.choisir_outil('choisir')

    def selection(x0, y0, x1, y1):
        e.tirer([d.pt(x0, y0), d.pt(x1, y1)])
        e.garer()

    def deplacer(p, q, copie=False):
        e.tirer([d.pt(*p), d.pt(*q)], mods_fin=(CTRL,) if copie else ())
        e.garer()

    def laisser(texte):
        e.touche(K_ECHAP, apres=10)
        d.juge(texte)

    def bouge(x0, y0, x1, y1, dx, dy, copie):
        bloc = d.a[y0:y1 + 1, x0:x1 + 1].copy()
        if not copie:
            d.a[y0:y1 + 1, x0:x1 + 1] = d.c2
        H, W = d.a.shape
        ax, ay = x0 + dx, y0 + dy
        xa, ya = max(0, ax), max(0, ay)
        xb, yb = min(W, ax + bloc.shape[1]), min(H, ay + bloc.shape[0])
        d.a[ya:yb, xa:xb] = bloc[ya - ay:yb - ay, xa - ax:xb - ax]
    selection(30, 30, 69, 59)
    z = d.vue()
    e.ok('un pointillé entoure le rectangle choisi', (z != d.a).any(), 'rien')
    laisser('Échap : plus rien de choisi, la feuille intacte')
    selection(30, 30, 69, 59)
    deplacer((50, 45), (200, 145))
    bouge(30, 30, 69, 59, 150, 100, False)
    laisser('déplacer : la place quittée prend la deuxième couleur')
    selection(20, 20, 79, 79)
    deplacer((40, 40), (60, 55))
    bouge(20, 20, 79, 79, 20, 15, False)
    laisser('déplacer sur soi-même')
    selection(60, 60, 109, 99)
    deplacer((80, 80), (280, 230), copie=True)
    bouge(60, 60, 109, 99, 200, 150, True)
    laisser('Ctrl au lâcher : copier')
    selection(61, 40, 118, 95)
    e.touche(K_SUPPR, apres=10)
    d.a[40:96, 61:119] = d.c2
    laisser('Suppr : efface avec la deuxième couleur')
    avant_deux = d.a.copy()
    selection(230, 180, 270, 210)
    deplacer((250, 190), (100, 250))
    bouge(230, 180, 270, 210, -150, 60, False)
    deplacer((100, 250), (385, 285))
    bouge(80, 240, 120, 270, 285, 35, False)
    laisser('deux déplacements de suite, le second sort de la feuille')
    fin = d.a.copy()
    d.annuler()
    d.annuler()
    d.a = avant_deux
    d.juge('annuler les deux derniers déplacements', maxi=60)
    d.refaire()
    d.refaire()
    d.a = fin
    d.juge('les refaire', maxi=60)


def niveaux(e, d, etats, texte, mini):
    """Annule tant que la feuille revient à l'état d'avant ; puis refait tout."""
    e.gels()
    n = 0
    for att in reversed(etats[:-1]):
        d.annuler()
        d.a = att
        ok = False
        for _ in range(20):
            if (d.vue() == d.modele_vu()).all():
                ok = True
                break
            e.b.images(4)
        if not ok:
            break
        n += 1
    e.ok('%s : %d niveaux à annuler (le contrat : %d au moins)' % (texte, n, mini), n >= mini, n)
    e.pas_de_gel('%s : annuler' % texte, tolere=300)
    for att in etats[len(etats) - n:]:
        d.refaire()
    d.a = etats[-1]
    d.juge('%s : refaire les %d niveaux' % (texte, n), maxi=120)
    e.pas_de_gel('%s : refaire' % texte, tolere=300)
    return n


def D08_niveaux():
    """§3 : annuler : 3 niveaux au moins en toute feuille de 400 x 300, 10 au quart ; Ctrl+Maj+Z, boutons ; une nouvelle action oublie « refaire »."""
    e = Poste('D08', ['DESSIN.IRX'])
    d = Dessin(e)
    d.choisir_outil('remplir')
    etats = [d.a.copy()]
    for k in (5, 8, 11, 6, 13, 4):
        d.couleur(k)
        d.remplir((200, 150))
        d.juge('remplir toute la feuille', maxi=300)
        etats.append(d.a.copy())
    e.pas_de_gel('remplir toute la feuille', tolere=300)
    niveaux(e, d, etats, 'toute la feuille', 3)
    d.choisir_outil('plein')
    etats = [d.a.copy()]
    for k in range(12):
        d.couleur(k % 16 if PALETTE[k % 16] != d.a[0, 0] else 15)
        x, y = (k * 37) % 200, (k * 29) % 150
        d.forme((x, y), (x + 199, y + 149))
        etats.append(d.a.copy())
    d.juge('douze quarts de feuille', maxi=60)
    e.pas_de_gel('douze rectangles pleins d\'un quart de feuille', tolere=300)
    niveaux(e, d, etats, 'quarts de feuille', 10)
    e.ctrl('z', apres=10)
    d.a = etats[-2].copy()
    d.juge('Ctrl+Z')
    e.ctrl('z', mods=(MAJ,), apres=10)
    d.a = etats[-1].copy()
    d.juge('Ctrl+Maj+Z refait')
    d.choisir_outil('annuler')
    d.a = etats[-2].copy()
    d.juge('bouton annuler')
    d.choisir_outil('refaire')
    d.a = etats[-1].copy()
    d.juge('bouton refaire')
    d.annuler()
    d.annuler()
    d.a = etats[-3].copy()
    d.couleur(3)
    d.forme((5, 5), (25, 25))
    apres = d.a.copy()
    d.refaire()
    d.juge('une nouvelle action : plus rien à refaire', maxi=30)
    d.annuler()
    d.a = etats[-3].copy()
    d.juge('mais on peut l\'annuler')
    d.refaire()
    d.a = apres
    d.juge('et la refaire')


def op_hasard(d, rng):
    """Une action au hasard qui touche au plus un quart de feuille et change quelque chose ; rend son nom ou None."""
    op = rng.choice(('crayon', 'gomme', 'ligne', 'rect', 'plein', 'ellipse', 'ellipse_pleine', 'remplir'))
    x, y = rng.randrange(0, 220), rng.randrange(0, 150)
    q = (x + rng.randrange(10, 170), y + rng.randrange(10, 135))
    k = rng.randrange(16)
    t = rng.choice((1, 2, 4, 8))
    c = PALETTE[k]
    essai = d.a.copy()
    if op == 'gomme':
        c = d.c2
    if op in ('crayon', 'gomme'):
        pts = [(x, y), ((x + q[0]) // 2, q[1]), q]
        m_ligne(essai, *pts[0], *pts[1], t, c)
        m_ligne(essai, *pts[1], *pts[2], t, c)
    elif op == 'remplir':
        m_remplir(essai, x, y, c)
    elif op == 'ligne':
        m_ligne(essai, x, y, *q, t, c)
    elif op in ('rect', 'plein'):
        m_rect(essai, x, y, *q, t, c, op == 'plein')
    else:
        m_ellipse(essai, x, y, *q, t, c, op == 'ellipse_pleine')
    ch = np.argwhere(essai != d.a)
    if not len(ch):
        return None
    if (ch[:, 0].max() - ch[:, 0].min() + 3) * (ch[:, 1].max() - ch[:, 1].min() + 3) > 30000:
        return None
    if op != d.outil:
        d.choisir_outil(op)
    if op != 'gomme':
        d.couleur(k)
    if op != 'remplir' and t != d.t:
        d.trait(t)
    if op in ('crayon', 'gomme'):
        d.crayon(pts)
    elif op == 'remplir':
        d.remplir((x, y))
    else:
        d.forme((x, y), q)
    return '%s %s-%s %dpx couleur %d' % (op, (x, y), q, t, k)


def D09_hasard():
    """§6 : actions, annuler et refaire au hasard contre le modèle (10 niveaux garantis pour des actions d'un quart de feuille)."""
    graine = GRAINE if GRAINE is not None else 36
    rng = random.Random(graine)
    e = Poste('D09', ['DESSIN.IRX'])
    d = Dessin(e)
    passe, i, n = [d.a.copy()], 0, {'action': 0, 'annuler': 0, 'refaire': 0}
    journal = []
    for k in range(60):
        r = rng.random()
        if r < 0.55 or len(passe) < 3:
            nom = op_hasard(d, rng)
            if nom is None:
                continue
            del passe[i + 1:]
            passe.append(d.a.copy())
            i += 1
            n['action'] += 1
        elif r < 0.82:
            if i == 0 or len(passe) - 1 - i >= 10:
                continue
            d.annuler()
            i -= 1
            d.a = passe[i].copy()
            nom = 'annuler'
            n['annuler'] += 1
        else:
            if i == len(passe) - 1:
                continue
            d.refaire()
            i += 1
            d.a = passe[i].copy()
            nom = 'refaire'
            n['refaire'] += 1
        journal.append(nom)
        ok = False
        for _ in range(30):
            if (d.vue() == d.a).all():
                ok = True
                break
            e.b.images(4)
        if not ok:
            e.ok('action %d : %s (graine %d)' % (k, nom, graine), False, '%s ; dernières : %s' % (diff_dit(d.vue(), d.a), journal[-6:]))
            break
    else:
        e.ok('au hasard, graine %d : la feuille toujours égale au modèle (%s)' % (graine, n), True)
    e.ok('assez d\'actions jouées', n['action'] >= 15 and n['annuler'] >= 5, n)


def D10_defilement():
    """§3 : une feuille de 640 x 480 défile : molette 32 px (Maj : de côté), flèches 32 px, barres ; on dessine défilé ; 1 niveau au moins."""
    e = Poste('D10', ['DESSIN.IRX'])
    d = Dessin(e)
    d.nouveau(640, 480)
    d.juge('feuille neuve de 640 x 480 (vue 512 x 384)')
    d.trait(4)
    d.crayon([(0, 0), (500, 370)], attendre=10)
    d.juge('trait en haut à gauche')
    e.ok('état « 640 × 480 »', d.etat('640 \xd7 480'))
    c = d.pt(250, 180)
    for i, (dz, mods, ds) in enumerate(((-1, (), (0, 32)), (-1, (), (0, 32)), (1, (), (0, -32)), (-1, (MAJ,), (32, 0)))):
        e.molette(c[0], c[1], dz, mods)
        d.sx += ds[0]
        d.sy += ds[1]
        e.garer()
        d.juge('molette %+d%s : défile de 32 px' % (dz, ' avec Maj' if mods else ''), maxi=40)
    for hid, ds in ((K_BAS, (0, 32)), (K_DROITE, (32, 0)), (K_HAUT, (0, -32)), (K_GAUCHE, (-32, 0))):
        e.touche(hid, apres=8)
        d.sx += ds[0]
        d.sy += ds[1]
        d.juge('flèche : défile de 32 px', maxi=40)
    for _ in range(6):
        e.touche(K_BAS, apres=2)
        e.touche(K_DROITE, apres=2)
    d.sx, d.sy = 128, 96
    d.juge('au bout : (128, 96), sans dépasser', maxi=40)
    z = e.zone(d.f)
    e.ok('barres : piste GRIS et curseur SOMBRE, au bout', z[383 - 2, 585] == SOMBRE and z[2, 585] == GRIS and z[390, 576] == SOMBRE and z[390, 72] == GRIS,
         [hex(int(x)) for x in (z[381, 585], z[2, 585], z[390, 576], z[390, 72])])
    d.crayon([(639, 479), (300, 200), (639, 100)], attendre=10)
    d.juge('on dessine défilé, au bon endroit')
    d.choisir_outil('plein')
    d.couleur(5)
    d.forme((400, 300), (600, 450))
    d.juge('forme sur la partie défilée')
    avant = d.a.copy()
    d.choisir_outil('remplir')
    d.couleur(8)
    d.remplir((630, 300))
    d.juge('remplir en 640 x 480', maxi=600)
    d.annuler()
    d.a = avant
    d.juge('640 x 480 : au moins 1 niveau à annuler', maxi=120)
    for _ in range(6):
        e.touche(K_HAUT, apres=2)
        e.touche(K_GAUCHE, apres=2)
    d.sx = d.sy = 0
    d.juge('retour en haut à gauche', maxi=40)


def D11_fichiers():
    """§1, §3 : enregistrer (en-tête, Pillow), « .BMP » ajouté, rouvrir par la ligne de commande et Ctrl+O, ouvrir les fichiers d'ailleurs, refus."""
    rng = np.random.RandomState(11)
    a24 = rng.randint(0, 256, (77, 131, 3), dtype=np.uint8)
    gros = np.zeros((10, 641), np.uint16)
    fich = {'P24.BMP': pillow_bmp(Image.fromarray(a24)), 'P8.BMP': pillow_bmp(Image.fromarray(a24).quantize(64)),
            'P1.BMP': pillow_bmp(Image.fromarray(a24).convert('1')), 'GROS.BMP': bmp_dessin(gros), 'CASSE.BMP': pillow_bmp(Image.fromarray(a24))[:-20]}
    e = Poste('D11', ['DESSIN.IRX'], fich)
    d = Dessin(e)
    d.nouveau(101, 37)
    d.juge('nouveau 101 x 37')
    d.choisir_outil('ellipse_pleine')
    d.couleur(5)
    d.forme((3, 3), (90, 30))
    e.ctrl('s', apres=10)
    d.dialogue_nom('essai')
    e.ok('« ESSAI.BMP enregistré. »', d.enregistre('ESSAI.BMP'))
    e.ok('titre « Dessin - ESSAI.BMP » sans étoile', e.titre_est(d.f, 'Dessin - ESSAI.BMP'))
    vrai, code, txt = e.relire()
    verifie_bmp(e, vrai.get('ESSAI.BMP'), d.a, 'ESSAI.BMP (101 x 37)')
    e.ok('fsck.fat propre', code == 0, txt[-300:])
    d.choisir_outil('plein')
    d.couleur(11)
    d.forme((50, 1), (99, 9))
    e.b.images(5)
    e.ok('titre « Dessin - ESSAI.BMP * » après une modification', e.titre_est(d.f, 'Dessin - ESSAI.BMP *'))
    e.ctrl('s', apres=20)
    e.ok('Ctrl+S sans redemander le nom', d.enregistre('ESSAI.BMP'))
    e.b.images(30)
    verifie_bmp(e, e.relire()[0].get('ESSAI.BMP'), d.a, 'ESSAI.BMP réenregistré')
    premier = d.a.copy()
    d.couleur(8)
    d.forme((2, 30), (9, 35))
    d.enregistrer_sous('autre.bmp')
    e.ok('Ctrl+Maj+S : « AUTRE.BMP enregistré. »', d.enregistre('AUTRE.BMP'))
    e.b.images(30)
    vrai = e.relire()[0]
    verifie_bmp(e, vrai.get('AUTRE.BMP'), d.a, 'AUTRE.BMP')
    verifie_bmp(e, vrai.get('ESSAI.BMP'), premier, 'ESSAI.BMP resté comme avant')
    for nom, att in (('P24.BMP', cv(a24)), ('P8.BMP', None), ('P1.BMP', None), ('ESSAI.BMP', premier)):
        if att is None:
            att = cv(np.array(Image.open(io.BytesIO(fich[nom])).convert('RGB')))
        d.ouvrir(nom)
        d.a = att
        d.juge('Ctrl+O %s' % nom, maxi=900)
    avant = d.a.copy()
    for nom, msg in (('GROS.BMP', 'image trop grande'), ('CASSE.BMP', 'CASSE.BMP : fichier coup\xe9 ou faux'),
                     ('NON.BMP', 'NON.BMP : fichier introuvable')):
        d.ouvrir(nom)
        e.ok('Ctrl+O %s : « %s »' % (nom, msg), d.message(msg), 'absent')
        e.b.images(10)
        d.a = avant
        d.juge('%s refusé : ce qui était ouvert reste' % nom, maxi=60)
    e.touche(K_ECHAP, apres=5)
    f2 = Dessin(e, 'DESSIN.IRX AUTRE.BMP', a=cv(np.array(Image.open(io.BytesIO(vrai['AUTRE.BMP'])).convert('RGB'))))
    f2.juge('rouvert par « dessin AUTRE.BMP »', maxi=900)
    e.ok('titre « Dessin - AUTRE.BMP »', e.titre_est(f2.f, 'Dessin - AUTRE.BMP'))


def D12_nouveau_nom():
    """Dispositions : « dessin NOM.BMP » qui n'existe pas : feuille neuve qui prendra ce nom ; tailles 1 x 1 et 640 x 1 ; Échap dans un dialogue."""
    e = Poste('D12', ['DESSIN.IRX'])
    d = Dessin(e, 'DESSIN.IRX NEUF.BMP')
    d.juge('feuille neuve 400 x 300')
    d.choisir_outil('plein')
    d.forme((0, 0), (10, 10))
    e.ctrl('s', apres=20)
    e.ok('Ctrl+S : le nom est déjà là', d.enregistre('NEUF.BMP'))
    e.b.images(30)
    verifie_bmp(e, e.relire()[0].get('NEUF.BMP'), d.a, 'NEUF.BMP')
    e.ctrl('n', apres=15)
    z = e.zone(d.f)
    e.ok('dialogue : cadre en (148, 112), bandeau BLEU', (z[114:118, 200:400] == BLEU).any(), hex(int(z[115, 300])))
    e.touche(K_ECHAP, apres=15)
    d.juge('Échap abandonne « Nouveau »')
    for w, h in ((1, 1), (640, 1), (1, 480)):
        d.nouveau(w, h)
        d.juge('nouveau %d x %d' % (w, h), maxi=60)
        d.choisir_outil('crayon')
        d.crayon([(0, 0)])
        d.juge('un point sur %d x %d' % (w, h))
        d.enregistrer_sous('t%d' % (w + h))
        e.ok('« T%d.BMP enregistré. »' % (w + h), d.enregistre('T%d.BMP' % (w + h)))
        e.b.images(20)
        verifie_bmp(e, e.relire()[0].get('T%d.BMP' % (w + h)), d.a, '%d x %d' % (w, h))
    e.ctrl('n', apres=15)
    for y, v in ((156, 700), (192, 500)):
        e.dans(d.f, 404, y)
        for _ in range(5):
            e.touche(K_RETOUR, apres=0)
        e.taper(str(v))
    e.touche(K_ENTREE, apres=30)
    e.ok('700 x 500 refusé (640 x 480 au plus)', e.info(d.f.place) is not None and not d.etat('700 \xd7 500'))
    e.touche(K_ECHAP, apres=15)
    for nom, y in (('Nouveau', 302), ('Ouvrir', 324), ('Sauver', 346)):
        d.choisir_outil('plein')
        e.dans(d.f, 34, y, apres=20)
        e.garer()
        z = e.zone(d.f)
        ouvert = d.question() or bool((z[114:118, 200:400] == BLEU).any())
        if nom == 'Sauver':                                  # le dessin a un nom ou non : un dialogue, ou « … enregistré. »
            ouvert = ouvert or d.message('enregistr\xe9.', 90)
        e.ok('bouton « %s » : il agit' % nom, ouvert)
        e.touche(K_ECHAP, apres=15)


def travail(d, k=5):
    d.choisir_outil('plein')
    d.couleur(k)
    d.forme((5, 5), (60, 40))


def D13_questions():
    """§3 : travail non enregistré : Ctrl+N, Ctrl+O, « Fermer » demandent : o / n / Échap et les boutons Oui, Non, Annuler."""
    autre = np.full((50, 60), PALETTE[9], np.uint16)
    e = Poste('D13', ['DESSIN.IRX'], {'AUTRE.BMP': bmp_dessin(autre)})
    d = Dessin(e, 'DESSIN.IRX Q.BMP')
    e.ctrl('n', apres=15)
    e.ok('rien à perdre : Ctrl+N ne demande rien', not d.question())
    e.touche(K_ECHAP, apres=10)
    travail(d)
    for nom, action in (('Ctrl+N', lambda: e.ctrl('n', apres=15)), ('Ctrl+O', lambda: e.ctrl('o', apres=15)), ('Fermer', lambda: SF.menu_fermer(e, d.f))):
        action()
        e.b.images(10)
        e.ok('%s : « Enregistrer ? o / n / Échap »' % nom, d.question(), 'pas de question')
        e.touche(K_ECHAP, apres=15)
        e.ok('%s puis Échap : la question part, le programme reste' % nom, not d.question() and e.info(d.f.place) is not None)
        d.juge('%s puis Échap : le travail est là' % nom, maxi=30)
        action()
        e.b.images(10)
        e.dans(d.f, 436, 244)
        e.garer()
        e.ok('%s puis bouton Annuler' % nom, not d.question() and e.info(d.f.place) is not None)
        d.juge('%s puis Annuler : le travail est là' % nom, maxi=30)
    e.ok('rien n\'est écrit sur la carte', 'Q.BMP' not in e.relire()[0])
    e.ctrl('n', apres=15)
    e.car('n', apres=15)
    e.ok('n : la question part, « Nouveau » continue', not d.question())
    e.touche(K_ENTREE, apres=30)
    d.a = np.full((300, 400), BLANC, np.uint16)
    d.juge('n puis Entrée : feuille neuve, le travail abandonné', maxi=60)
    travail(d, 8)
    e.ctrl('o', apres=15)
    e.dans(d.f, 164 + 48 + 112, 244)
    d.dialogue_nom('autre')
    d.a = autre.copy()
    d.juge('bouton Non puis le nom : AUTRE.BMP ouvert', maxi=300)
    e.ok('toujours pas de Q.BMP', 'Q.BMP' not in e.relire()[0])
    travail(d, 4)
    e.ctrl('n', apres=15)
    e.car('o', apres=15)
    e.b.images(90)
    verifie_bmp(e, e.relire()[0].get('AUTRE.BMP'), d.a, 'o : AUTRE.BMP enregistré avant de continuer')
    e.touche(K_ECHAP, apres=15)
    travail(d, 11)
    e.b.images(10)
    SF.menu_fermer(e, d.f)
    e.b.images(10)
    e.exiger('« Fermer » : la question', d.question())
    e.dans(d.f, 212, 244)
    e.b.images(150)
    e.ok('bouton Oui : enregistre et ferme', e.info(d.f.place) is None, 'encore là')
    verifie_bmp(e, e.relire()[0].get('AUTRE.BMP'), d.a, 'Oui')
    d = Dessin(e, 'DESSIN.IRX R.BMP')
    travail(d)
    SF.menu_fermer(e, d.f)
    e.b.images(10)
    e.car('n', apres=40)
    e.ok('« Fermer » puis n : ferme sans écrire', e.info(d.f.place) is None and 'R.BMP' not in e.relire()[0])


def D14_eteindre():
    """§3, rapport 11 : « Éteindre » avec un travail pas enregistré : la question ; Échap annule l'arrêt ; o enregistre puis éteint ; n éteint."""
    e = Poste('D14a', ['DESSIN.IRX'])
    d = Dessin(e, 'DESSIN.IRX E.BMP')
    travail(d)
    SF.menu_fond(e, '\xc9teindre')
    e.b.images(90)
    e.ok('« Éteindre » attend : la question', d.question() and not SF.eteint(e))
    e.touche(K_ECHAP, apres=30)
    e.b.images(90)
    e.ok('Échap annule l\'arrêt', not SF.eteint(e) and e.info(d.f.place) is not None)
    d.juge('le travail est là', maxi=30)
    SF.menu_fond(e, '\xc9teindre')
    e.b.images(60)
    e.car('o', apres=10)
    for _ in range(100):
        e.b.images(10)
        if SF.eteint(e):
            break
    e.ok('o : enregistre puis éteint', SF.eteint(e))
    vrai, code, txt = e.relire()
    verifie_bmp(e, vrai.get('E.BMP'), d.a, 'enregistré à l\'arrêt')
    e.ok('fsck.fat propre', code == 0, txt[-300:])
    e = Poste('D14b', ['DESSIN.IRX'])
    d = Dessin(e, 'DESSIN.IRX E.BMP')
    travail(d)
    SF.menu_fond(e, '\xc9teindre')
    e.b.images(60)
    e.car('n', apres=10)
    for _ in range(60):
        e.b.images(10)
        if SF.eteint(e):
            break
    e.ok('n : éteint sans écrire', SF.eteint(e) and 'E.BMP' not in e.relire()[0])


def ancien():
    rng = np.random.RandomState(15)
    a = np.array(PALETTE, np.uint16)[rng.randint(0, 16, (300, 400))]
    return a, bmp_dessin(a)


def D15_carte_pleine():
    """§3, §6 : carte pleine à l'enregistrement : « NOM : carte pleine. », l'ancien fichier reste entier, rien de partiel ; o à la question ne perd rien."""
    a, data = ancien()
    e = Poste('D15', ['DESSIN.IRX'], {'OLD.BMP': data}, libre=20, size_mb=16)
    d = Dessin(e, 'DESSIN.IRX OLD.BMP', a=a)
    d.juge('OLD.BMP ouvert', maxi=900)
    travail(d, 5)
    e.ctrl('s', apres=10)
    e.ok('« OLD.BMP : carte pleine. »', d.message('OLD.BMP : carte pleine.', 2400))
    vrai, code, txt = e.relire()
    e.ok('l\'ancien fichier est intact', vrai.get('OLD.BMP') == data, len(vrai.get('OLD.BMP', b'')))
    e.ok('fsck.fat propre', code == 0, txt[-300:])
    d.juge('le travail est toujours à l\'écran', maxi=30)
    d.enregistrer_sous('neuf')
    e.ok('sous un autre nom : « NEUF.BMP : carte pleine. »', d.message('NEUF.BMP : carte pleine.', 2400))
    vrai, code, txt = e.relire()
    e.ok('pas de NEUF.BMP, même partiel', 'NEUF.BMP' not in vrai, len(vrai.get('NEUF.BMP', b'')))
    e.ctrl('n', apres=15)
    e.ok('le travail n\'est pas tenu pour enregistré : la question', d.question())
    e.car('o', apres=10)
    e.b.images(400)
    e.ok('o sur une carte pleine : le programme et le travail restent', e.info(d.f.place) is not None)
    d.juge('après le refus, le travail est là', maxi=60)
    e.ok('l\'ancien toujours intact', e.relire()[0].get('OLD.BMP') == data)
    SF.menu_fermer(e, d.f)
    e.b.images(10)
    e.car('o', apres=10)
    e.b.images(400)
    e.ok('« Fermer » puis o, carte pleine : reste ouvert', e.info(d.f.place) is not None)


def D16_carte_retiree():
    """§3 : carte retirée pendant l'enregistrement : un message, l'ancien fichier reste entier (trois moments)."""
    a, data = ancien()
    for k, apres in enumerate((1, 40, 300)):
        e = Poste('D16_%d' % k, ['DESSIN.IRX'], {'OLD.BMP': data})
        d = Dessin(e, 'DESSIN.IRX OLD.BMP', a=a)
        d.juge('OLD.BMP ouvert', maxi=900)
        travail(d, 5)
        r = SF.retrait(e, apres)
        e.ctrl('s', apres=10)
        msg = d.message('OLD.BMP : la carte ne s\'\xe9crit pas', 3000)
        e.b.card.exchange = r['origine']
        e.ok('retirée après %d secteurs : « la carte ne s\'écrit pas. »' % apres, r['mort'] and msg, (r['mort'], msg))
        vrai, code, txt = e.relire()
        e.ok('l\'ancien fichier est intact', vrai.get('OLD.BMP') == data, len(vrai.get('OLD.BMP', b'')))
        e.ok('le programme et le travail restent', e.info(d.f.place) is not None and (d.vue() == d.a).all())
        if code:
            e.note('fsck après retrait : %s' % SF.fsck_dit(txt))


def D17_tranches():
    """§3, §6 : enregistrer et lire par tranches : avancement en %, pointeur vivant ; Échap annule (l'ancien reste) ; « Fermer » attend la fin."""
    a = np.array(PALETTE, np.uint16)[np.random.RandomState(17).randint(0, 16, (480, 640))]
    data = bmp(rgb_de(a), 24)
    e = Poste('D17', ['DESSIN.IRX'], {'BIG.BMP': data})
    d = Dessin(e)
    e.ctrl('o', apres=10)
    d.a = a
    e.dans(d.f, 300, 184)
    for _ in range(16):
        e.touche(K_RETOUR, apres=0)
    e.taper('big')
    e.gels()
    e.touche(K_ENTREE, apres=0)
    e.ok('« Lecture... n % (Échap : annuler) »', d.message('(\xc9chap : annuler)', 120) and e.texte_zone(d.f, 'Lecture... ', 430, 450))
    k, pire = e.vivant(lambda: (d.vue() == d.modele_vu()).all(), 2000)
    d.juge('640 x 480 en 24 bits lue (%.1f s après le début)' % (k / 60), maxi=120)
    e.ok('lecture : pointeur jamais arrêté plus de 6 images (%d)' % pire, pire <= 6, pire)
    e.pas_de_gel('lecture')
    # Échap pendant une lecture
    d.nouveau(100, 80)
    d.juge('nouvelle feuille', maxi=60)
    d.ouvrir('big')
    e.b.images(20)
    e.touche(K_ECHAP, apres=20)
    e.ok('Échap : « lecture annulée »', d.message('lecture annul\xe9e', 120))
    e.b.images(30)
    d.juge('lecture annulée : la feuille d\'avant reste', maxi=60)
    d.ouvrir('big')
    d.a = a
    d.juge('rouverte en entier', maxi=2400)
    # enregistrer sous un nom neuf, puis Échap sur un remplacement
    e.gels()
    d.enregistrer_sous('copie')
    e.ok('« Enregistrement... n % (Échap : annuler) »', d.message('(\xc9chap : annuler)', 120) and e.texte_zone(d.f, 'Enregistrement... ', 430, 450))
    k, pire = e.vivant(lambda: d.enregistre('COPIE.BMP', 0), 3000)
    e.ok('enregistrement fini (%.1f s)' % (k / 60), d.enregistre('COPIE.BMP', 30))
    e.ok('enregistrement (fichier neuf) : pointeur jamais arrêté plus de 6 images (%d)' % pire, pire <= 6, pire)
    e.pas_de_gel('enregistrement d\'un fichier neuf')
    ref = e.relire()[0].get('COPIE.BMP')
    verifie_bmp(e, ref, a, 'COPIE.BMP')
    travail(d, 5)
    e.ctrl('s', apres=0)
    e.exiger('enregistrement en cours', d.message('Enregistrement... ', 120))
    e.b.images(30)
    e.touche(K_ECHAP, apres=10)
    e.ok('« COPIE.BMP : enregistrement annulé. »', d.message('COPIE.BMP : enregistrement annul\xe9.', 200))
    e.b.images(60)
    vrai, code, txt = e.relire()
    e.ok('annulé : l\'ancien fichier intact', vrai.get('COPIE.BMP') == ref, len(vrai.get('COPIE.BMP', b'')))
    e.ok('fsck.fat propre', code == 0, txt[-300:])
    e.gels()
    e.ctrl('s', apres=0)
    e.exiger('enregistrement en cours', d.message('Enregistrement... ', 120))
    k, pire = e.vivant(lambda: False, 30)
    SF.menu_fermer(e, d.f)
    for _ in range(300):
        e.b.images(10)
        if e.info(d.f.place) is None:
            break
    e.ok('« Fermer » pendant l\'enregistrement : attend la fin, puis ferme', e.info(d.f.place) is None, 'encore là, l\'état dit enregistré')
    if e.info(d.f.place) is not None:
        e.b.images(60)
        SF.menu_fermer(e, d.f)
        e.b.images(40)
        e.note('un second « Fermer », après la fin : %s' % ('le programme part' if e.info(d.f.place) is None else 'toujours là'))
    e.b.images(60)
    verifie_bmp(e, e.relire()[0].get('COPIE.BMP'), d.a, 'après « Fermer » pendant l\'enregistrement')
    g = e.gels()
    e.ok('remplacement d\'un fichier de 640 x 480 : gel de la fermeture accepté au §7 (0,6 s) : %s' % (g,), all(m <= 700 for _, m in g), g)


def D18_memoire():
    """§3 : jamais plus de 800 000 mots de mémoire graphique, feuille comprise ; une grande fenêtre s'ouvre à côté ; la fermeture rend tout."""
    e = Poste('D18', ['DESSIN.IRX'])
    m0 = e.libre_gfx()
    e.fenetre_essai(592, 450)
    e.b.images(10)
    cadre = m0 - e.libre_gfx() - 592 * 450
    e.sonde('X')
    e.b.images(10)
    e.egal('la fenêtre d\'essai rend sa mémoire', e.libre_gfx(), m0)
    d = Dessin(e)

    def pris(texte):
        n = m0 - e.libre_gfx() - cadre
        e.ok('%s : %d mots pris par Dessin (800 000 au plus)' % (texte, n), 0 < n <= 800000, n)
    pris('feuille de 400 x 300')
    d.choisir_outil('remplir')
    for k in (5, 8, 11, 6):
        d.couleur(k)
        d.remplir((10, 10))
    pris('après quatre remplissages')
    d.nouveau(640, 480)
    e.b.images(20)
    pris('feuille de 640 x 480')
    r = e.fenetre_essai(1200, 600)
    e.ok('une fenêtre de 1200 x 600 s\'ouvre encore à côté', r >= 0, r)
    e.b.images(20)
    e.sonde('X')
    e.b.images(20)
    SF.menu_fermer(e, d.f)
    e.b.images(20)
    if e.info(d.f.place) is not None:
        e.car('n', apres=40)
    e.ok('Dessin fermé', e.info(d.f.place) is None)
    e.egal('toute la mémoire graphique est rendue', e.libre_gfx(), m0)


# ======================================================================================================
#  Réglages
# ======================================================================================================
FONDS = [(69, 163, 197), (0, 128, 128), (40, 110, 70), (100, 80, 150), (128, 40, 50), (190, 110, 40),
         (70, 80, 100), (128, 128, 128), (16, 16, 16), (110, 170, 220), (180, 100, 140), (180, 160, 110)]


class Reg:
    def __init__(self, e):
        self.e = e
        self.f = e.lancer('REGLAGES.IRX')

    def clic(self, x, y, apres=5, vitesse=None):
        """vitesse : celle qu'a la souris après ce clic, s'il la change."""
        self.e.dans(self.f, x, y, apres=apres)
        if vitesse is None:
            self.e.garer()
        else:
            self.e.resync(vitesse)

    def fond(self, k):
        self.clic(12 + 50 * (k % 6) + 22, 28 + 30 * (k // 6) + 12)

    def curseur(self, i, v):
        self.clic(72 + v, 92 + 24 * i + 8)

    def souris(self, v):
        self.clic(72 + 4 * (v - 4) - (4 if v == 4 else 0), 198 + 8, apres=8, vitesse=v)

    def chiffres(self, i):
        z = self.e.zone(self.f)
        return SF.lire_texte(z, 340, (92 + 24 * i, 93 + 24 * i, 91 + 24 * i), 5).strip()

    def bureau(self):
        return int(self.e.ecran()[300, 1000])

    def apercu(self):
        return int(self.e.zone(self.f)[28 + 27, 326 + 30])

    def message(self, texte, maxi=600):
        return self.e.attendre_texte(self.f, texte, maxi, y0=358, y1=384)

    def enregistrer(self):
        self.clic(72, 343, apres=20)

    def annuler(self, vitesse=None):
        self.clic(192, 343, apres=10, vitesse=vitesse)

    def vitesse_reelle(self):
        """Envoie 64 px à la souris sur le fond et mesure le déplacement du pointeur : la vitesse en seizièmes."""
        e = self.e
        e.vers(800, 300)
        e.b.images(5)
        a = e.pointeur()
        e.b.souris(64, 0, 0)
        e.b.images(5)
        b = e.pointeur()
        if len(a) != 1 or len(b) != 1:
            return None
        v = (b[0][0] - a[0][0]) * 16 // 64
        e.b.souris(-64, 0, 0)
        e.b.images(3)
        return v

    def heure_systeme(self):
        r = self.e.sonde('H')
        return int(r[0]), int(r[1])


def lire_reglages(data):
    """Les lignes, fins comprises."""
    return re.findall(rb'[^\n]*\n|[^\n]+$', data or b'')


def valeurs(data):
    """Ce que lit le noyau (rapport 30 §3) : les 1 024 premiers caractères sans les \\r."""
    t = (data or b'').replace(b'\r', b'')
    v = {}
    lignes = t.split(b'\n')
    pos = 0
    for li in lignes:
        fin = pos + len(li)
        if fin > 1024:
            break
        pos = fin + 1
        s = li.decode('latin-1')
        m = re.fullmatch(r'(?i)fond=([0-9a-f]{6})', s)
        if m:
            h = m.group(1)
            v['fond'] = c565(int(h[0:2], 16), int(h[2:4], 16), int(h[4:], 16))
        m = re.fullmatch(r'(?i)souris=(\d+)', s)
        if m and 4 <= int(m.group(1)) <= 64:
            v['souris'] = int(m.group(1))
        m = re.fullmatch(r'(?i)heure=(\d\d):(\d\d)', s)
        if m:
            v['heure'] = (int(m.group(1)), int(m.group(2)))
    return v


def cle(li):
    m = re.match(rb'(?i)(fond|souris|heure)=', li)
    return m.group(1).lower() if m else None


def juge_fichier(e, avant, apres, fond, souris, heure, texte):
    """avant : le fichier d'avant (ou None) ; heure : None = enlevée, 'garde' = la ligne d'avant telle quelle, (h, m)."""
    if apres is None:
        return e.ok('%s : REGLAGES.TXT écrit' % texte, False, 'absent')
    v = valeurs(apres)
    e.ok('%s : le noyau lira fond %04X et souris %d' % (texte, fond, souris), v.get('fond') == fond and v.get('souris') == souris, (v, apres[:300]))
    A, B = lire_reglages(avant), lire_reglages(apres)
    autres_a = [x.rstrip(b'\r\n') for x in A if cle(x) is None]
    autres_b = [x.rstrip(b'\r\n') for x in B if cle(x) is None]
    e.ok('%s : lignes inconnues et commentaires gardés, dans l\'ordre' % texte, autres_a == autres_b, (autres_a, autres_b))
    fins_a = [x[len(x.rstrip(b'\r\n')):] for x in A if cle(x) is None and x.endswith(b'\n')]
    fins_b = [x[len(x.rstrip(b'\r\n')):] for x in B if cle(x) is None and x.endswith(b'\n')]
    e.ok('%s : leurs fins de ligne gardées' % texte, fins_a == fins_b[:len(fins_a)], (fins_a, fins_b))
    for c in (b'fond', b'souris'):
        e.ok('%s : une seule ligne %s=' % (texte, c.decode()), sum(cle(x) == c for x in B) == 1, B)
    hb = [x for x in B if cle(x) == b'heure']
    if heure is None:
        e.ok('%s : aucune ligne heure=' % texte, not hb, hb)
    elif heure == 'garde':
        ha = [x for x in A if cle(x) == b'heure']
        e.ok('%s : la ligne heure= reste telle quelle' % texte, hb[:1] == ha[:1], (ha, hb))
    else:
        e.ok('%s : heure=%02d:%02d' % ((texte,) + heure), v.get('heure') == heure, (v, hb))
    return True


def T01_fond():
    """§4 : les 12 couleurs et leur double cadre, l'aperçu, les trois curseurs (clic, glisser, molette) : vu tout de suite sur le bureau."""
    e = Poste('T01', ['REGLAGES.IRX'])
    r = Reg(e)
    z = e.zone(r.f)
    e.ok('fond GRIS, « Fond du bureau » en (12, 8)', z[2, 2] == GRIS and e.texte_zone(r.f, 'Fond du bureau', 4, 30), hex(int(z[2, 2])))
    e.ok('titre « Réglages »', e.titre_est(r.f, 'R\xe9glages'))
    faux = [k for k, c in enumerate(FONDS) if z[28 + 30 * (k // 6) + 12, 12 + 50 * (k % 6) + 22] != c565(*c)]
    e.ok('les 12 couleurs aux places dites', not faux, faux)
    for k in list(range(11, -1, -1)):
        r.fond(k)
        att = c565(*FONDS[k])
        z = e.zone(r.f)
        sel = []
        for j in range(12):
            x, y = 12 + 50 * (j % 6), 28 + 30 * (j // 6)
            bord = set(int(v) for v in z[y + 12, x - 3:x])
            if BLANC in bord:
                sel.append(j)
        e.ok('couleur %d : bureau, aperçu, double cadre' % k, r.bureau() == att and r.apercu() == att and sel == [k],
             (hex(r.bureau()), hex(r.apercu()), hex(att), sel))
    for i, v in ((0, 0), (1, 0), (2, 0), (0, 255), (1, 128), (2, 77)):
        r.curseur(i, v)
        e.egal('curseur %d : clic sur %d' % (i, v), r.chiffres(i), str(v))
    e.ok('le bureau suit les curseurs (255, 128, 77)', r.bureau() == c565(255, 128, 77), (hex(r.bureau()), hex(c565(255, 128, 77))))
    for dz, att in ((1, 129), (1, 130), (-1, 129)):
        e.molette(r.f.zx + 200, r.f.zy + 124, dz)
        e.garer()
        e.egal('molette sur Vert : un par cran', r.chiffres(1), str(att))
    e.molette(r.f.zx + 200, r.f.zy + 100, 5)
    e.egal('molette au-delà de 255', r.chiffres(0), '255')
    e.tirer([(r.f.zx + 200, r.f.zy + 148), (r.f.zx + 72 + 40, r.f.zy + 148)])
    e.garer()
    e.egal('glisser le curseur Bleu', r.chiffres(2), '40')
    e.tirer([(r.f.zx + 200, r.f.zy + 148), (r.f.zx + 20, r.f.zy + 148)])
    e.egal('glisser au-delà du rail : 0', r.chiffres(2), '0')
    e.tirer([(r.f.zx + 200, r.f.zy + 148), (r.f.zx + 395, r.f.zy + 148)])
    e.egal('glisser au-delà du rail : 255', r.chiffres(2), '255')
    e.ok('bureau (255, 129, 255)', r.bureau() == c565(255, 129, 255), hex(r.bureau()))
    e.ok('le noyau a ce fond (reglage 0)', int(e.sonde('G')[0]) == c565(255, 129, 255))
    e.ok('pas de REGLAGES.TXT écrit sans « Enregistrer »', 'REGLAGES.TXT' not in e.relire()[0])


def T02_souris():
    """§4 : la souris : curseur de 4 à 64, « Souris : ×n,nn », effet tout de suite ; la zone d'essai compte les carrés cliqués."""
    e = Poste('T02', ['REGLAGES.IRX'])
    r = Reg(e)
    e.ok('au départ « Souris : ×1,00 »', e.texte_zone(r.f, 'Souris : \xd71,00', 172, 196))
    e.egal('vitesse réelle au départ', r.vitesse_reelle(), 16)
    for v, txt in ((4, '0,25'), (8, '0,50'), (32, '2,00'), (24, '1,50'), (16, '1,00'), (64, '4,00')):
        r.souris(v)
        e.ok('« Souris : ×%s »' % txt, e.texte_zone(r.f, 'Souris : \xd7' + txt, 172, 196), 'absent')
        e.egal('le noyau a la vitesse %d' % v, int(e.sonde('G')[1]), v)
        e.egal('le pointeur la suit', r.vitesse_reelle(), v)
    for n in range(4):
        z = e.zone(r.f)[223:277, 13:387]
        rouge = np.argwhere(((z >> 11) >= 20) & ((z >> 5 & 63) < 20) & ((z & 31) < 12))
        cote = 1 + int(np.ptp(rouge[:, 0])) if len(rouge) else 0       # avec ou sans bord noir d'un pixel
        entier = len(rouge) == cote * cote and cote in (12, 14) and 1 + int(np.ptp(rouge[:, 1])) == cote
        if entier and cote == 12:
            y0, x0 = rouge.min(0)
            entier = bool((z[y0 - 1, x0 - 1:x0 + 13] == NOIR).all() and (z[y0 - 1:y0 + 13, x0 - 1] == NOIR).all())
        if not e.ok('essai %d : un carré rouge de 14 x 14' % n, entier, len(rouge)):
            break
        y, x = rouge.min(0)
        e.ok('« Essai : clique le carré (%d) »' % n, e.texte_zone(r.f, 'Essai : clique le carr\xe9 (%d)' % n, 222, 250), 'absent')
        r.clic(13 + x + 7, 223 + y + 7, apres=8)
        z2 = e.zone(r.f)[223:277, 13:387]
        r2 = np.argwhere(((z2 >> 11) >= 20) & ((z2 >> 5 & 63) < 20) & ((z2 & 31) < 12))
        e.ok('le carré saute ailleurs', len(r2) and tuple(r2.min(0)) != (y, x), (tuple(r2.min(0)) if len(r2) else None, (y, x)))


def T03_heure():
    """§4 : heure au clic, à deux chiffres, flèches, Tab, molette en boucle ; l'heure du système change."""
    e = Poste('T03', ['REGLAGES.IRX'])
    r = Reg(e)
    r.clic(84, 308)
    z = e.zone(r.f)
    e.ok('champ choisi : fond BLEU', z[298, 70] == BLEU and z[298, 118] != BLEU, (hex(int(z[298, 70])), hex(int(z[298, 118]))))
    e.taper('14')
    r.clic(132, 308)
    e.taper('37')
    e.egal('deux chiffres dans chaque champ', r.heure_systeme(), (14, 37))
    e.ok('affiché 14 : 37', SF.lire_texte(e.zone(r.f), 76, (300, 299, 301), 2) == '14' and SF.lire_texte(e.zone(r.f), 124, (300, 299, 301), 2) == '37')
    e.touche(K_HAUT, apres=5)
    e.egal('flèche haut sur les minutes', r.heure_systeme(), (14, 38))
    e.touche(K_BAS, apres=5)
    e.touche(K_BAS, apres=5)
    e.egal('flèche bas', r.heure_systeme(), (14, 36))
    e.touche(K_TAB, apres=5)
    e.touche(K_HAUT, apres=5)
    e.egal('Tab passe aux heures', r.heure_systeme(), (15, 36))
    r.clic(84, 308)
    e.taper('23')
    e.molette(r.f.zx + 84, r.f.zy + 308, 1)
    e.garer()
    e.egal('molette : 23 + 1 = 00', r.heure_systeme(), (0, 36))
    e.molette(r.f.zx + 84, r.f.zy + 308, -1)
    e.egal('molette : 00 - 1 = 23', r.heure_systeme(), (23, 36))
    r.clic(132, 308)
    e.taper('59')
    e.molette(r.f.zx + 132, r.f.zy + 308, 1)
    e.ok('minutes : 59 + 1 = 00', r.heure_systeme()[1] == 0, r.heure_systeme())
    r.annuler()
    e.ok('« Annuler » ne remet pas l\'heure', r.heure_systeme()[1] == 0, r.heure_systeme())
    e.touche(K_ECHAP, apres=20)
    e.ok('Échap ne remet pas l\'heure', r.heure_systeme()[1] == 0, r.heure_systeme())


def T04_annuler():
    """§4 : « Annuler », « Fermer » et Échap remettent fond et souris comme à l'ouverture ou au dernier « Enregistrer » ; Annuler ne ferme pas."""
    ini = b'fond=646464\r\nsouris=20\r\n'
    e = Poste('T04', ['REGLAGES.IRX'], {'REGLAGES.TXT': ini})
    f0 = c565(100, 100, 100)

    def etat():
        g = e.sonde('G')
        return int(g[0]), int(g[1])
    e.egal('relu au démarrage', etat(), (f0, 20))
    e.resync(20)
    for moyen in ('annuler', 'echap', 'fermer'):
        e.garer()
        r = Reg(e)
        r.fond(4)
        r.souris(32)
        e.egal('changé (%s)' % moyen, etat(), (c565(*FONDS[4]), 32))
        if moyen == 'annuler':
            r.annuler(vitesse=20)
            e.ok('« Annulé. » et la fenêtre reste', r.message('Annul\xe9.', 60) and e.info(r.f.place) is not None)
            e.ok('le bureau revient', r.bureau() == f0, hex(r.bureau()))
            e.touche(K_ECHAP, apres=20)
        elif moyen == 'echap':
            e.touche(K_ECHAP, apres=30)
            e.resync(20)
        else:
            SF.menu_fermer(e, r.f)
            e.b.images(30)
            e.resync(20)
        e.egal('%s : fond et souris comme à l\'ouverture' % moyen, etat(), (f0, 20))
        e.ok('%s : le programme est fermé' % moyen, e.info(r.f.place) is None)
    e.ok('le fichier n\'a pas changé', e.relire()[0].get('REGLAGES.TXT') == ini)
    e.garer()
    r = Reg(e)
    r.fond(2)
    r.souris(16)
    e.ctrl('s', apres=30)
    e.ok('Ctrl+S : « Enregistré dans REGLAGES.TXT. »', r.message('Enregistr\xe9 dans REGLAGES.TXT.'))
    r.fond(8)
    r.souris(48)
    r.annuler(vitesse=16)
    e.egal('Annuler après Enregistrer : comme à l\'enregistrement', etat(), (c565(*FONDS[2]), 16))
    r.fond(9)
    e.touche(K_ECHAP, apres=30)
    e.garer()
    e.egal('Échap après Enregistrer', etat(), (c565(*FONDS[2]), 16))


INI = (b'# mes reglages\r\nvolume=7\r\nFOND=102030\r\n  souris=1\r\nsouris=24\r\nheure=08:15\r\n# fin \xe9t\xe9\r\nfond=405060\r\nsouris=12\r\n'
       b'nimporte quoi\r\n\r\nfond=zz\r\n')


def T05_fichier():
    """§4, rapport 30 §3 : REGLAGES.TXT : inconnues et commentaires gardés octet pour octet, remplacement sur place, heure= seulement si cochée ;
    relu par le noyau au démarrage suivant."""
    e = Poste('T05', ['REGLAGES.IRX'], {'REGLAGES.TXT': INI})
    g = e.sonde('G')
    e.egal('le noyau lit les dernières bonnes', (int(g[0]), int(g[1])), (c565(0x40, 0x50, 0x60), 12))
    e.resync(12)
    r = Reg(e)
    z = e.zone(r.f)
    e.ok('case « heure de départ » cochée (le fichier en a une)', not (z[303:313, 178:188] == z[303, 178]).all())
    r.fond(1)
    r.souris(16)
    r.enregistrer()
    e.ok('message', r.message('Enregistr\xe9 dans REGLAGES.TXT.'))
    e.b.images(30)
    vrai, code, txt = e.relire()
    f1 = vrai.get('REGLAGES.TXT')
    juge_fichier(e, INI, f1, c565(*FONDS[1]), 16, 'garde', 'heure non touchée')
    B = lire_reglages(f1)
    k = [cle(x) for x in B]
    e.ok('fond= et souris= remplacées sur place (à la 1re place)', k[2] == b'fond' and b'souris' in k[3:5] and len(B) == len(lire_reglages(INI)) - 3,
         B)
    e.ok('fsck.fat propre', code == 0, txt[-300:])
    r.clic(84, 308)
    e.taper('21')
    r.clic(132, 308)
    e.taper('05')
    r.enregistrer()
    e.b.images(30)
    f2 = e.relire()[0].get('REGLAGES.TXT')
    juge_fichier(e, f1, f2, c565(*FONDS[1]), 16, (21, 5), 'heure changée')
    r.clic(183, 308)
    r.enregistrer()
    e.b.images(30)
    f3 = e.relire()[0].get('REGLAGES.TXT')
    juge_fichier(e, f2, f3, c565(*FONDS[1]), 16, None, 'case décochée')
    r.clic(183, 308)
    r.clic(84, 308)
    e.taper('06')
    r.clic(132, 308)
    e.taper('45')
    r.enregistrer()
    e.b.images(30)
    f4 = e.relire()[0].get('REGLAGES.TXT')
    juge_fichier(e, f3, f4, c565(*FONDS[1]), 16, (6, 45), 'case recochée')
    r.fond(3)
    r.souris(8)
    r.enregistrer()
    e.b.images(30)
    e.redemarrer()
    e.resync(8)
    g = e.sonde('G')
    e.egal('redémarrage : le noyau relit fond et souris', (int(g[0]), int(g[1])), (c565(*FONDS[3]), 8))
    e.ok('redémarrage : le bureau a ce fond', int(e.ecran()[300, 1000]) == c565(*FONDS[3]))
    h = tuple(int(x) for x in e.sonde('H')[:2])
    e.ok('redémarrage : l\'heure de départ (%s)' % (h,), h in ((6, 45), (6, 46)), h)


def T06_absent():
    """§4 : sans REGLAGES.TXT : créé avec fond= et souris=, pas d'heure= sans la case ; redémarrage."""
    e = Poste('T06', ['REGLAGES.IRX'])
    r = Reg(e)
    z = e.zone(r.f)
    e.ok('case « heure de départ » vide', (z[304:312, 179:187] == z[304, 179]).all())
    r.clic(84, 308)
    e.taper('11')
    r.curseur(0, 10)
    r.curseur(1, 200)
    r.curseur(2, 30)
    r.enregistrer()
    e.ok('message', r.message('Enregistr\xe9 dans REGLAGES.TXT.'))
    e.b.images(30)
    d = e.relire()[0].get('REGLAGES.TXT')
    juge_fichier(e, None, d, c565(10, 200, 30), 16, None, 'fichier neuf')
    e.redemarrer()
    e.egal('redémarrage', int(e.sonde('G')[0]), c565(10, 200, 30))
    e = Poste('T06b', ['REGLAGES.IRX'], {'REGLAGES.TXT': b'# seul\nautre=1\n'})
    r = Reg(e)
    r.fond(5)
    r.enregistrer()
    e.b.images(40)
    d = e.relire()[0].get('REGLAGES.TXT')
    e.ok('lignes absentes : ajoutées à la fin', d is not None and d.startswith(b'# seul\nautre=1\n'), d)
    juge_fichier(e, b'# seul\nautre=1\n', d, c565(*FONDS[5]), 16, None, 'ajout')


def T07_long():
    """§4 : au-delà des 1 024 caractères nos lignes passent en tête ; plus de 2 500 octets : pas touché."""
    com = b''.join(b'# commentaire numero %03d ...............\r\n' % i for i in range(30))     # 1 230 octets
    e = Poste('T07a', ['REGLAGES.IRX'], {'REGLAGES.TXT': com + b'fond=010203\r\n'})
    r = Reg(e)
    r.fond(1)
    r.enregistrer()
    e.ok('message', r.message('Enregistr\xe9 dans REGLAGES.TXT.'))
    e.b.images(30)
    d = e.relire()[0].get('REGLAGES.TXT')
    juge_fichier(e, com + b'fond=010203\r\n', d, c565(*FONDS[1]), 16, None, 'fichier de plus de 1 024')
    e.redemarrer()
    e.egal('le noyau les relit', int(e.sonde('G')[0]), c565(*FONDS[1]))
    gros = com * 2 + b'fond=112233\r\n' + com[:200]
    e = Poste('T07b', ['REGLAGES.IRX'], {'REGLAGES.TXT': gros})
    r = Reg(e)
    r.fond(1)
    r.enregistrer()
    e.ok('%d octets : « REGLAGES.TXT trop long : pas touché. »' % len(gros), r.message('REGLAGES.TXT trop long : pas touch\xe9.'), 'absent')
    e.ok('le fichier n\'est pas touché', e.relire()[0].get('REGLAGES.TXT') == gros)


def T08_carte():
    """§4 : carte pleine ou retirée : un message, l'ancien fichier intact."""
    ini = b'fond=646464\r\n# garde\r\n'
    e = Poste('T08a', ['REGLAGES.IRX'], {'REGLAGES.TXT': ini}, libre=0, size_mb=16)
    r = Reg(e)
    r.fond(1)
    r.enregistrer()
    e.ok('« Carte pleine : rien n\'est changé. »', r.message('Carte pleine : rien n\'est chang\xe9.'), 'absent')
    vrai, code, txt = e.relire()
    e.ok('l\'ancien REGLAGES.TXT intact', vrai.get('REGLAGES.TXT') == ini, vrai.get('REGLAGES.TXT'))
    e.ok('fsck.fat propre', code == 0, txt[-300:])
    e = Poste('T08b', ['REGLAGES.IRX'], {'REGLAGES.TXT': ini})
    r = Reg(e)
    r.fond(1)
    ret = SF.retrait(e, 1)
    r.enregistrer()
    msg = r.message('La carte ne s\'\xe9crit pas.', 300) or r.message('REGLAGES.TXT ne se lit pas.', 0)
    e.b.card.exchange = ret['origine']
    e.ok('carte retirée : un message', ret['mort'] and msg, (ret['mort'], msg))
    e.ok('l\'ancien REGLAGES.TXT intact', e.relire()[0].get('REGLAGES.TXT') == ini)


# ======================================================================================================
#  Système
# ======================================================================================================
class Sys:
    def __init__(self, e):
        self.e = e
        self.f = e.lancer('SYSTEME.IRX', attendre=150)

    def rangee(self, k, z=None):
        z = self.e.zone(self.f) if z is None else z
        ys = (23 + 18 * k, 22 + 18 * k, 24 + 18 * k)
        t = lambda x, n: SF.lire_texte(z, x, ys, n).strip()
        nom = SF.lire_texte(z, 40, ys, 12).rstrip()
        return dict(place=t(8, 2), nom=nom, pct=t(408 - 40, 5), fen=t(450 - 16, 2), code=t(540 - 48, 6),
                    barre=int((z[22 + 18 * k + 9, 149:351] == (BLEU if z[22 + 18 * k + 1, 2] != BLEU else BLEU)).sum()),
                    choisie=z[22 + 18 * k + 1, 2] == BLEU)

    def rangees(self):
        z = self.e.zone(self.f)
        out = []
        for k in range(16):
            r = self.rangee(k, z)
            gauche = SF.lire_texte(z, 8, (23 + 18 * k, 22 + 18 * k, 24 + 18 * k), 17).strip()
            if gauche.startswith('noyau') or not r['nom']:
                return out, gauche, r
            out.append(r)
        return out, '', None

    def pct(self, nom):
        for r in self.rangees()[0]:
            if r['nom'] == nom:
                m = re.fullmatch(r'(\d+) %', r['pct'])
                return int(m.group(1)) if m else None
        return None

    def ligne(self, y):
        return SF.lire_texte(self.e.zone(self.f), 8, (y, y + 1, y - 1), 68).rstrip()

    def choisir(self, nom):
        r = self.rangees()[0]
        k = [x['nom'] for x in r].index(nom)
        self.e.dans(self.f, 100, 22 + 18 * k + 9, apres=8)
        self.e.garer()

    def message(self, texte, maxi=180):
        return self.e.attendre_texte(self.f, texte, maxi, y0=406, y1=440)

    def question(self, nom=''):
        """« Arrêter NOM de force ? » (dispositions) ou « Arrêter NOM ? » (ce que le programme écrit) : le contrat dit seulement qu'il demande."""
        t = self.e.texte_zone
        return bool(t(self.f, 'Arr\xeater ' + nom, 406, 440) and t(self.f, '?', 406, 440) and t(self.f, 'Oui', 406, 440)
                    and t(self.f, 'Non', 406, 440))

    def repondre(self, mot):
        p = self.e.texte_zone(self.f, mot, 406, 440)
        if p:
            self.e.dans(self.f, p[0] + 8, p[1] + 8, apres=15)
            self.e.garer()
        return p

    def ecarter(self):
        """Glisse la fenêtre à droite, pour qu'aucune autre ne la cache."""
        self.e.tirer([(self.f.x + 200, self.f.y + 11), (self.f.x + 760, self.f.y + 11)], attendre=6)
        self.e.garer()
        self.f.x += 560


def Y01_liste():
    """§5, §6 : la liste et le bas comparés à ce que donnent info_place (ps) et memoire_libre (mem) ; durée, version, carte."""
    e = Poste('Y01', ['SYSTEME.IRX', 'IMAGES.IRX', 'REGLAGES.IRX'])
    e.lancer('CHARGE.IRX')
    e.lancer('IMAGES.IRX')
    reg = e.lancer('REGLAGES.IRX')
    s = Sys(e)
    z = e.zone(s.f)
    e.ok('en-tête GRIS : N, Programme, Processeur, Fen., Code', z[2, 2] == GRIS and all(chercher(z, t, 0, 0, 560, 20) for t in
         ('Programme', 'Processeur', 'Fen.', 'Code')), hex(int(z[2, 2])))
    e.ok('fond BLANC, titre « Système »', z[300, 500] == BLANC and e.titre_est(s.f, 'Syst\xe8me'))

    def comparer(texte):
        infos = {}
        for p in range(16):
            i = e.info(p)
            if i:
                infos[p] = i
        e.b.images(90)
        rg, reste_nom, reste = s.rangees()
        att = [(str(p), i['nom'], str(i['fen']), i['code']) for p, i in sorted(infos.items())]
        vu = [(r['place'], r['nom'], r['fen'], int(r['code'].replace(' ', '') or -1)) for r in rg]
        e.ok('%s : places, noms, fenêtres, mots de code = info_place' % texte, vu == att, (vu, att))
        e.egal('%s : dernière ligne' % texte, reste_nom, 'noyau et attente')
        pcs = [re.fullmatch(r'(\d+) %', r['pct']) for r in rg]
        m = re.fullmatch(r'(\d+) %', reste['pct']) if reste else None
        somme = sum(int(p.group(1)) for p in pcs if p)
        e.ok('%s : « noyau et attente » = 100 %% moins la somme (%d)' % (texte, somme), m and abs(int(m.group(1)) - (100 - somme)) <= 1,
             (reste and reste['pct'], somme))
        mauvaises = [(r['nom'], r['pct'], r['barre']) for r, p in zip(rg, pcs) if not p or abs(r['barre'] - 2 * int(p.group(1))) > 2]
        e.ok('%s : la barre fait 2 px par %%' % texte, not mauvaises, mauvaises)
        v = e.sonde('M')
        libres, plus = int(v[2]), int(v[3])
        li = s.ligne(340)
        e.egal('%s : première ligne' % texte, li, 'Programmes %d sur 16, fen\xeatres %d sur 20' % (16 - int(v[0]), 20 - int(v[1])))
        li = s.ligne(358)
        m = re.fullmatch(r'M\xe9moire graphique : (\d+) K mots libres, plus grand morceau (\d+) K', li)
        e.ok('%s : mémoire « %s » = memoire_libre (%d et %d blocs)' % (texte, li, libres, plus),
             m and abs(int(m.group(1)) - libres / 16) < 1.01 and abs(int(m.group(2)) - plus / 16) < 1.01, (libres / 16, plus / 16))
        li = s.ligne(376)
        m = re.fullmatch(r'Pile du noyau : (\d+) mots jamais touch\xe9s', li)
        e.ok('%s : pile « %s » (mem : %s)' % (texte, li, v[4]), m and abs(int(m.group(1)) - int(v[4])) <= 64, (li, v[4]))
    comparer('cinq programmes')
    li = s.ligne(394)
    m = re.fullmatch(r'Depuis (\d+) j (\d\d):(\d\d):(\d\d)\s+version 0x0F04\s+carte v2, LINE_V', li)
    e.ok('« Depuis … version 0x0F04 carte v2, LINE_V » (lu « %s »)' % li, m, li)
    e.egal('version() rend bien 0x0F04', int(e.sonde('V')[0]), 0x0F04)
    if m:
        a = int(m.group(3)) * 60 + int(m.group(4))
        e.b.images(600)
        m2 = re.search(r'Depuis \d+ j \d\d:(\d\d):(\d\d)', s.ligne(394))
        d = m2 and int(m2.group(1)) * 60 + int(m2.group(2)) - a
        e.ok('la durée avance avec le temps (10 s : %s)' % d, m2 and 9 <= d <= 12, d)
    SF.menu_fermer(e, reg)
    e.b.images(60)
    e.clic(s.f.x + 200, s.f.y + 11, apres=10)
    e.garer()
    comparer('après la fermeture de Réglages')


def Y02_processeur():
    """§5, §6 : le pourcentage : 3 ms par image = 18 % ; deux fois : 36 % ; une mise à jour par seconde ; lui-même moins de 2 %."""
    e = Poste('Y02', ['SYSTEME.IRX'])
    c = e.lancer('CHARGE.IRX')
    s = Sys(e)
    e.b.images(180)
    a = int(e.sonde('T %d' % c.place)[2]) + 65536 * int(e.sonde('T %d' % c.place)[1])
    e.b.images(600)
    b = int(e.sonde('T %d' % c.place)[2]) + 65536 * int(e.sonde('T %d' % c.place)[1])
    vrai = (b - a) / 100.0
    e.note('CHARGE.IRX mesuré par temps_place : %.1f %% (%d ms sur 10 s)' % (vrai, b - a))
    vus = []
    for k in range(6):
        e.b.images(60)
        vus.append(s.pct('CHARGE.IRX'))
    e.ok('CHARGE.IRX affiché à 18 %% (16 à 21) : %s' % vus, all(v is not None and 16 <= v <= 21 for v in vus), vus)
    moi = []
    for k in range(5):
        e.b.images(60)
        moi.append(s.pct('SYSTEME.IRX'))
    e.ok('Système : moins de 2 %% pour lui-même : %s' % moi, all(v is not None and v < 2 for v in moi), moi)
    ta = e.sonde('T %d' % s.f.place)
    e.b.images(600)
    tb = e.sonde('T %d' % s.f.place)
    d = (int(tb[2]) - int(ta[2])) % 65536
    e.ok('temps_place de Système : %d ms en 10 s (moins de 200)' % d, d < 200, d)
    # une mise à jour par seconde
    prec, chg = e.zone(s.f), []
    for k in range(300):
        e.b.images(1)
        z = e.zone(s.f)
        if (z != prec).any():
            if not chg or k - chg[-1] > 10:
                chg.append(k)
        prec = z
    ecarts = [b - a for a, b in zip(chg, chg[1:])]
    e.ok('la fenêtre change environ une fois par seconde : écarts %s images' % ecarts, 3 <= len(chg) <= 6 and all(50 <= x <= 75 for x in ecarts), chg)
    c2 = e.lancer('CHARGE.IRX')
    e.b.images(240)
    rg = s.rangees()[0]
    p = [int(r['pct'].split()[0]) for r in rg if r['nom'] == 'CHARGE.IRX' and r['pct'][:1].isdigit()]
    e.ok('deux charges : 18 %% chacune : %s' % p, len(p) == 2 and all(15 <= v <= 21 for v in p), p)
    e.pas_de_gel('Système avec deux charges')


def Y03_temps_place():
    """§5, rapport 05 n° 66 : temps_place() : 1, 0 (place libre), -1 (hors de 0 à 15) ; des millisecondes qui n'avancent que pour qui travaille."""
    e = Poste('Y03', [])
    c = e.lancer('CHARGE.IRX')
    e.b.images(120)

    def t(p):
        r = e.sonde('T %d' % p)
        return int(r[0]), int(r[1]) * 65536 + int(r[2]), int(r[3])
    e.egal('place libre : 0', t(9)[0], 0)
    e.egal('place 16 : -1', t(16)[0], -1)
    e.egal('place -1 : -1', int(e.sonde('TN')[0]), -1)
    r1, a, m1 = t(c.place)
    e.b.images(600)
    r2, b, m2 = t(c.place)
    e.ok('CHARGE : 1, et %d ms de plus en 10 s (1 700 à 2 050 pour 3 ms par image)' % (b - a), r1 == r2 == 1 and 1600 <= b - a <= 2100, (r1, a, b))
    _, s1, _ = t(0)
    e.b.images(600)
    _, s2, _ = t(0)
    e.ok('la sonde (au repos ou presque) : %d ms en 10 s' % (s2 - s1), 0 <= s2 - s1 < 300, s2 - s1)
    i = e.info(c.place)
    e.ok('info_place en secondes d\'accord (%d s pour %d ms)' % (i['sec'], t(c.place)[1]), abs(i['sec'] - t(c.place)[1] / 1000) <= 1.5, i)


def Y04_fermer_arreter():
    """§5 : clic et flèches ; « Fermer » (F) envoie FERMER ; « Arrêter » (A, Suppr) demande (Oui/Non, o/n/Échap) ; pas soi-même ; Échap quitte."""
    e = Poste('Y04', ['SYSTEME.IRX', 'DESSIN.IRX'])
    d = Dessin(e, 'DESSIN.IRX Q.BMP')
    travail(d)
    c1 = e.lancer('CHARGE.IRX')
    s = Sys(e)
    s.ecarter()
    z = e.zone(s.f)
    gris = lambda z, x: set(int(v) for v in z[416:432, x:x + 90].ravel())
    e.ok('rien de choisi : « Fermer » et « Arrêter » en SOMBRE', NOIR not in gris(z, 15) and NOIR not in gris(z, 123) and SOMBRE in gris(z, 15),
         (gris(z, 15), gris(z, 123)))
    e.ok('pas de ligne choisie', not any(r['choisie'] for r in s.rangees()[0]))
    e.touche(K_BAS, apres=8)
    ch = [r['nom'] for r in s.rangees()[0] if r['choisie']]
    e.ok('flèche bas : une ligne choisie', len(ch) == 1, ch)
    e.touche(K_BAS, apres=8)
    ch2 = [r['nom'] for r in s.rangees()[0] if r['choisie']]
    noms = [r['nom'] for r in s.rangees()[0]]
    e.ok('flèche bas : la suivante', len(ch2) == 1 and ch and noms.index(ch2[0]) == noms.index(ch[0]) + 1, (ch, ch2))
    e.touche(K_HAUT, apres=8)
    e.egal('flèche haut', [r['nom'] for r in s.rangees()[0] if r['choisie']], ch)
    s.choisir('SYSTEME.IRX')
    z = e.zone(s.f)
    e.egal('clic : la ligne choisie', [r['nom'] for r in s.rangees()[0] if r['choisie']], ['SYSTEME.IRX'])
    e.ok('soi-même : « Arrêter » ne peut pas servir', NOIR not in gris(z, 123), gris(z, 123))
    e.car('a', apres=10)
    e.ok('A sur soi-même : pas de question', not s.question())
    s.choisir('CHARGE.IRX')
    for moyen, oui in (('A puis n', False), ('Suppr puis Échap', False), ('bouton puis Non', False)):
        if moyen.startswith('A'):
            e.car('a', apres=10)
        elif moyen.startswith('Suppr'):
            e.touche(K_SUPPR, apres=10)
        else:
            e.dans(s.f, 168, 424, apres=10)
            e.garer()
        e.ok('%s : « Arrêter CHARGE.IRX … ? » avec Oui et Non' % moyen, s.question('CHARGE'), 'absente')
        if moyen.startswith('A'):
            e.car('n', apres=15)
        elif moyen.startswith('Suppr'):
            e.touche(K_ECHAP, apres=15)
        else:
            s.repondre('Non')
        e.ok('%s : la question part, rien n\'est arrêté, Système reste' % moyen,
             not s.question() and e.info(c1.place) is not None and e.info(s.f.place) is not None)
    e.car('a', apres=10)
    e.car('o', apres=30)
    e.ok('o : « CHARGE.IRX arrêté. »', s.message('arr\xeat\xe9.'), 'absent')
    e.ok('o : le programme est arrêté', e.info(c1.place) is None)
    e.b.images(90)
    e.ok('sa ligne a disparu', 'CHARGE.IRX' not in [r['nom'] for r in s.rangees()[0]])
    c2 = e.lancer('CHARGE.IRX')
    e.b.images(90)
    e.clic(s.f.x + 200, s.f.y + 11, apres=10)
    e.garer()
    s.choisir('CHARGE.IRX')
    e.car('f', apres=30)
    e.ok('F : « FERMER envoyé à CHARGE… »', s.message('FERMER envoy\xe9 \xe0 CHARGE'), 'absent')
    e.ok('F : le programme s\'est fermé', e.info(c2.place) is None)
    e.b.images(90)
    s.choisir('DESSIN.IRX')
    e.dans(s.f, 60, 424, apres=30)
    e.garer()
    e.ok('bouton « Fermer » sur Dessin : il reçoit FERMER, pas de force', e.info(d.f.place) is not None)
    e.clic(d.f.x + 200, d.f.y + 11, apres=20)
    e.garer()
    e.ok('Dessin pose sa question (FERMER reçu)', d.question())
    e.touche(K_ECHAP, apres=10)
    e.clic(s.f.x + 200, s.f.y + 11, apres=10)
    e.garer()
    s.choisir('DESSIN.IRX')
    e.car('a', apres=10)
    s.repondre('Oui')
    e.ok('bouton Oui : « DESSIN.IRX arrêté. » de force', s.message('arr\xeat\xe9.') and e.info(d.f.place) is None)
    e.b.images(90)
    # le programme choisi qui finit avant la réponse
    c3 = e.lancer('CHARGE.IRX')
    e.b.images(90)
    e.clic(s.f.x + 200, s.f.y + 11, apres=10)
    e.garer()
    s.choisir('CHARGE.IRX')
    e.car('a', apres=10)
    e.touche(K_ECHAP, apres=10)
    e.ok('Échap (question) ne quitte pas', e.info(s.f.place) is not None)
    e.touche(K_ECHAP, apres=30)
    e.ok('Échap sans question : quitter', e.info(s.f.place) is None)


SCENARIOS = [D01_fenetre, D02_crayon, D03_formes, D04_maj, D05_remplir, D06_pipette_texte, D07_choisir, D08_niveaux, D09_hasard, D10_defilement,
             D11_fichiers, D12_nouveau_nom, D13_questions, D14_eteindre, D15_carte_pleine, D16_carte_retiree, D17_tranches, D18_memoire,
             I01_largeurs, I02_entetes, I03_pillow, I04_abimes, I05_messages, I06_ajustee, I07_zoom, I08_glisser, I09_dossier, I10_presentation,
             I11_etirer, I12_lecture_arretee, I13_vivant, I14_memoire,
             T01_fond, T02_souris, T03_heure, T04_annuler, T05_fichier, T06_absent, T07_long, T08_carte,
             Y01_liste, Y02_processeur, Y03_temps_place, Y04_fermer_arreter]


def main():
    global NOYAU, APPS, GRAINE
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau')
    ap.add_argument('--apps')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--graine', type=int)
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        for s in SCENARIOS:
            print('%-28s %s' % (s.__name__, (s.__doc__ or '').split('\n')[0]))
        return 0
    if not a.noyau or not a.apps:
        ap.error('--noyau et --apps sont nécessaires')
    NOYAU, APPS, GRAINE = os.path.abspath(a.noyau), os.path.abspath(a.apps), a.graine
    manque = [n for n in ('DESSIN.IRX', 'DESSIN.BK2', 'IMAGES.IRX', 'REGLAGES.IRX', 'SYSTEME.IRX') if not os.path.exists(os.path.join(APPS, n))]
    if manque or not os.path.exists(NOYAU):
        print('ECHEC %s absent de %s (sh os/faire.sh) ; aucun scénario n\'est lancé.' % (', '.join(manque) or os.path.basename(NOYAU), APPS))
        return 1
    choisis = [s for s in SCENARIOS if not a.noms or any(s.__name__.startswith(n) for n in a.noms)]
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
