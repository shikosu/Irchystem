#!/usr/bin/env python3
"""scenarios_plus.py : presse-papiers, fenêtres que l'on étire, réglages (lots S4, S5 et S6, version 0x0F01), écrit d'après les CONTRATS seuls (rapport 30, v1.1).

    python3 scenarios_plus.py --noyau /chemin/IRCHYS.IMX [--liste] [--graine N] [P01 E03 R ...]

Les programmes d'essai (PLUS1.IRX...) déclarent eux-mêmes les entrées 62 à 65 de la table (lib/plus.h n'est pas utilisé). Chacun ouvre un « guichet » G,
animé, lit TOUS ses événements (evenement(-1)) et les écrit sur l'UART (sauf IMAGE et BOUGE). Le banc lui donne des ordres par une boîte aux lettres écrite
dans la SDRAM émulée (banque(0) : numéro d'ordre, code, arguments ; banque(1) : texte à donner au presse-papiers ; banque(2) : texte copié), lue à l'IMAGE
de G suivante. L'écran est comparé au pixel près à tests/os/ecran.py, plusieurs images de suite (la carte a deux écrans).

Choix faits là où le contrat ne dit rien (détail dans les messages des vérifications) :
- « pos ignoré » pour op 2, mais « pos < 0 : -10 » : les deux réponses sont admises (op 0 et 1 avec pos ou n négatifs : pareil) ;
- contour d'un pixel : le pointeur peut être dessus ou dessous ; avant 3 px, aucun contour visible ;
- largeur demandée = largeur d'avant + déplacement du pointeur (fenêtres de largeur paire : cadre = l + 10) ;
- une ligne de REGLAGES.TXT coupée à 1 024 n'est essayée que là où son début seul n'est pas une ligne juste."""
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
import numpy as np      # noqa: E402
import ecran as E       # noqa: E402  (après banc : gfx_model vient d'IM1_DIR)

IRCH = P.IRCH
VERSION = 0x0F01
FERMER, IMAGE, BOUGE, APPUI, LACHE, TOUCHE, ACTIVE, INACTIVE, MOLETTE, TAILLE = range(1, 11)
BUF = 4100                             # tampon des programmes d'essai (mots)
MAXP = 8192                            # presse-papiers
FOND0 = 0x4518
COULS = (0xD69A, 0xAFE5, 0xFE60, 0x39E7, 0x9CDF, 0xFBB0)
ANIM = (0x001F, 0xF800, 0x07E0)
GRAINE = None
# codes d'ordre
(O_PRESSE, O_REDIM, O_ETIRABLE, O_DESSINER, O_FERMER, O_CACHER, O_LIBRE, O_BUREAU, O_PLACER, O_REGLAGE, O_PAUSE, O_ACCEPTE,
 O_FENETRES, O_QUITTER, O_ESSAI, O_LITERAL, O_ENVOYER, O_PEINDRE, O_COPIE) = range(1, 20)
CODE_PRESSE = ['Bonjour', 'Ligne 1\nLigne 2\n', 'é à ç ÿ ² µ £ ° §\n', 'x', 'abcdefghijklmnopqrstuvwxyz0123456789 ABCDEFGHIJKLMNOPQRSTUVWXYZ']


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


# ======================================================================================================
#  Le programme d'essai
# ======================================================================================================
ASM = """; lire et écrire un mot d'une autre banque sans toucher la pile pendant que BANK0 est ailleurs
.func _bk_mot
        ADDI R6,R6,-2
        SW   R4,0(R6)
        SW   R5,1(R6)
        LI   R3,0xF060
        LW   R4,0(R3)
        SW   R1,0(R3)
        LI   R5,0xA000
        ADD  R5,R5,R2
        LW   R1,0(R5)
        SW   R4,0(R3)
        LW   R4,0(R6)
        LW   R5,1(R6)
        ADDI R6,R6,2
        RET
.func _bk_pose
        ADDI R6,R6,-2
        SW   R4,0(R6)
        SW   R5,1(R6)
        LI   R5,0xF060
        LW   R4,0(R5)
        SW   R1,0(R5)
        LI   R1,0xA000
        ADD  R2,R2,R1
        SW   R3,0(R2)
        SW   R4,0(R5)
        LW   R4,0(R6)
        LW   R5,1(R6)
        ADDI R6,R6,2
        RET
.func
"""


def c_lit(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def source(tag, fens, guichet):
    n = max(1, len(fens))
    s = ['#include "tnoyau.h"', 'int bk_mot(); int bk_pose();',
         'struct pl { int v0[28]; int (*heure)(); int v1[2]; int (*aller_bureau)(); int (*fenetres)();',
         '  int (*envoyer)(); int v2[7]; int (*memoire_libre)(); int v3[16]; int (*cacher)(); int v4[3];',
         '  int (*presse)(); int (*etirable)(); int (*redimensionner)(); int (*reglage)(); };',
         '#define PL ((struct pl *)0x1040)',
         'int buf[%d]; int tf[130]; int w[%d]; int acc[%d]; int anim[%d]; int tour[%d]; int g; int bm; int bd; int bs; unsigned adr[2];' % (BUF, n, n, n, n),
         '/* remplit d\'une couleur la k-ième image cachée : GWIN_BANK = fort << 4 | faible >> 12, vue en 0xE000 */',
         'void peint(int k, unsigned l, int h, int c) { unsigned hi; unsigned lo; unsigned j; unsigned *p; int i;',
         '  hi = adr[0]; lo = adr[1]; p = (unsigned *)0xE000;',
         '  for (i = 0; i < h * (k + 1); i++) { lo = lo + l; if (lo < l) hi++; }',
         '  for (i = 0; i < h; i++) for (j = 0; j < l; j++) {',
         '    *(unsigned *)0xF0A8 = hi << 4 | lo >> 12; p[lo & 0xFFF] = c; lo++; if (lo == 0) hi++; } }',
         'void pu(unsigned v) { char b[8]; int i; i = 0; if (v == 0) { pc(\'0\'); return; }',
         '  while (v) { b[i++] = \'0\' + v % 10; v = v / 10; } while (i) pc(b[--i]); }',
         'void mot(int v) { pc(\' \'); pu(v); }',
         'void tete(char *s) { pc(\'@\'); ps("%s"); pc(\' \'); ps(s); }' % tag,
         'void peindre(int k, int c) { NK->effacer(w[k], c); NK->rect(w[k], 4, 4, 20, 12, 0xF800); NK->montrer(w[k]); }']
    for k, fe in enumerate(fens):
        s += ['void ouvrir%d() {' % k,
              '  w[%d] = NK->fenetre(%s, %d, %d);' % (k, c_lit(fe.titre), fe.l, fe.h),
              '  NK->placer(w[%d], %d, %d); peindre(%d, %d);' % (k, fe.x, fe.y, k, fe.coul),
              '  if (%d) NK->images(w[%d], 1);' % (1 if fe.anime else 0, k),
              '  anim[%d] = %d; acc[%d] = 0;' % (k, 1 if fe.anime else 0, k)]
        if fe.etir:
            s += ['  PL->etirable(w[%d], %d, %d);' % (k, fe.etir[0], fe.etir[1])]
        s += ['  tete("OUV"); mot(%d); mot(w[%d]); pc(\'\\n\'); }' % (k, k)]
    s += ['int index(int f) { int k; for (k = 0; k < %d; k++) if (w[k] == f) return k; return -1; }' % n]
    # littéraux dans la banque de code
    s += ['int litteral(int i, int n) {']
    for i, t in enumerate(CODE_PRESSE):
        s += ['  if (i == %d) return PL->presse(2, 0,' % i, '    %s, n);' % c_lit(t)]
    s += ['  return -999; }']
    s += ['void ordre(int code) {',
          '  int a; int b; int c; int d; int e; int f; int i; int r; int q;',
          '  a = bk_mot(bm, 2); b = bk_mot(bm, 3); c = bk_mot(bm, 4); d = bk_mot(bm, 5); e = bk_mot(bm, 6); f = bk_mot(bm, 7); r = 0;',
          '  if (code == %d) {' % O_PRESSE,                      # op, pos, n
          '    if (a == 2) { for (i = 0; i < c && i < %d; i++) buf[i] = bk_mot(bd, i); }' % BUF,
          '    if (a != 2) { for (i = 0; i < %d; i++) buf[i] = 0x7777; }' % BUF,
          '    r = PL->presse(a, b, buf, c);',
          '    if (a == 3) { for (i = 0; i < %d; i++) bk_pose(bs, i, buf[i]); }' % BUF,
          '  }',
          '  if (code == %d) r = PL->redimensionner(a == 99 ? d : w[a], b, c);' % O_REDIM,
          '  if (code == %d) PL->etirable(w[a], b, c);' % O_ETIRABLE,
          '  if (code == %d) peindre(a, b);' % O_DESSINER,
          '  if (code == %d) { NK->fermer_fenetre(w[a]); w[a] = -2; anim[a] = 0; }' % O_FERMER,
          '  if (code == %d) r = PL->cacher(w[a], b, adr);' % O_CACHER,
          '  if (code == %d) { PL->memoire_libre(tf, 5); r = tf[2]; }' % O_LIBRE,
          '  if (code == %d) PL->aller_bureau(a);' % O_BUREAU,
          '  if (code == %d) PL->envoyer(w[a], b);' % O_ENVOYER,
          '  if (code == %d) peint(a, b, c, d);' % O_PEINDRE,
          '  if (code == %d) { NK->copie(w[a], 0, c * (b + 1), d, c, 0, 0); NK->montrer(w[a]); }' % O_COPIE,
          '  if (code == %d) NK->placer(w[a], b, c);' % O_PLACER,
          '  if (code == %d) r = PL->reglage(a, b);' % O_REGLAGE,
          '  if (code == %d) acc[a] = b;' % O_ACCEPTE,
          '  if (code == %d) { r = PL->fenetres(tf, 20);' % O_FENETRES,
          '    for (i = 0; i < r; i++) { tete("F"); for (q = 0; q < 6; q++) mot(tf[6 * i + q]); pc(\'\\n\'); } }',
          '  if (code == %d) { r = NK->fenetre("essai", a, b); if (r >= 0) { NK->fermer_fenetre(r); r = 1; } else r = 0; }' % O_ESSAI,
          '  if (code == %d) r = litteral(a, b);' % O_LITERAL]
    s += ['  tete("R"); mot(bk_mot(bm, 0)); mot(r); pc(\'\\n\');',
          '  if (code == %d) NK->quitter(0);' % O_QUITTER,
          '}',
          'int main() {',
          '  struct evt ev; int k; int s; int q; int pause; int code;',
          '  bm = NK->banque(0); bd = NK->banque(1); bs = NK->banque(2); bk_pose(bm, 0, 0); s = 0; pause = 0;',
          '  if (NK->version() >= %d) {' % VERSION,
          '    PL->heure(tf, tf + 1, tf + 2);',
          '    tete("DEPART"); mot(PL->reglage(0, 0)); mot(PL->reglage(1, 0)); mot(PL->reglage(2, 0)); mot(tf[0]); mot(tf[1]); mot(tf[2]); mot(PL->presse(0, 0, buf, 0)); pc(\'\\n\'); }',
          '  g = NK->fenetre(%s, 100, 20); NK->placer(g, %d, %d); NK->effacer(g, %d); NK->montrer(g); NK->images(g, 1);' % (c_lit(tag + ' G'), guichet[0], guichet[1], COULS[5])]
    s += ['  ouvrir%d();' % k for k in range(len(fens))]
    s += ['  tete("PRET"); mot(bm); mot(bd); mot(bs); mot(g); mot(NK->version()); pc(\'\\n\');']
    s += ['  while (1) {',
          '    NK->evenement(pause ? g : -1, &ev);',
          '    if (ev.f == g) {',
          '      if (ev.type != E_IMAGE) continue;',
          '      if (pause) pause--;',
          '      q = bk_mot(bm, 0);',
          '      if (q == s) continue;',
          '      s = q; code = bk_mot(bm, 1);',
          '      if (code == %d) { pause = bk_mot(bm, 2); tete("R"); mot(q); mot(0); pc(\'\\n\'); } else ordre(code);' % O_PAUSE,
          '      continue; }',
          '    k = index(ev.f);',
          '    if (ev.type == E_IMAGE) {',
          '      if (k >= 0 && anim[k]) { tour[k] = (tour[k] + 1) % 3;',
          '        if (tour[k] == 0) q = %d; if (tour[k] == 1) q = %d; if (tour[k] == 2) q = %d;' % ANIM,
          '        NK->effacer(w[k], q); NK->montrer(w[k]); }',
          '      continue; }',
          '    if (ev.type == E_BOUGE) continue;',
          '    tete("E"); mot(ev.type); mot(ev.f); mot(ev.x); mot(ev.y); mot(ev.boutons); mot(ev.touche); mot(ev.mods); pc(\'\\n\');',
          '    if (ev.type == %d && k >= 0 && acc[k]) { q = PL->redimensionner(w[k], ev.x, ev.y); tete("A"); mot(k); mot(q); pc(\'\\n\'); }' % TAILLE,
          '  }', '}']
    return '\n'.join(s) + '\n'


def compiler(nom, src):
    """gen/NOM.IRX (source en Latin-1), avec le départ irx_depart.s et les deux fonctions de banque."""
    os.makedirs(P.GEN, exist_ok=True)
    c = os.path.join(P.GEN, nom + '.c')
    with open(c, 'w', encoding='latin-1') as fh:
        fh.write(src)
    bk = os.path.join(P.GEN, 'plus_bk.s')
    with open(bk, 'w', encoding='latin-1') as fh:
        fh.write(ASM.replace('é', 'e').replace('à', 'a').replace('ê', 'e'))

    def lancer(cmd):
        r = subprocess.run(cmd, capture_output=True, text=True, errors='replace', cwd=IRCH)
        if r.returncode or 'rreur' in r.stdout + r.stderr:
            raise RuntimeError('%s : %s%s' % (nom, r.stdout, r.stderr))

    lancer([P.CC, '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(ICI, 'irx_depart.s'), '-I', ICI, '-I', os.path.join(IRCH, 'lib'), c])
    s = os.path.join(P.GEN, nom + '.s')
    txt = open(s, encoding='latin-1').read()
    i = txt.index('\n', txt.index('.include'))
    open(s, 'w', encoding='latin-1').write(txt[:i + 1] + '.include "%s"\n' % bk + txt[i + 1:])
    imx = os.path.join(P.GEN, nom + '.IRX')
    lancer([P.AS, '-I', ICI, s, imx])
    return imx


# ======================================================================================================
#  Le modèle
# ======================================================================================================
def cadre(l, h):
    return (l + 11) & ~1, h + 27


class Fen:
    def __init__(self, x, y, l=200, h=120, etir=None, anime=False, coul=None, titre=None):
        self.x, self.y, self.l, self.h, self.etir, self.anime = x, y, l, h, etir, anime
        self.coul, self.titre = coul, titre
        self.blanche = False
        self.unie = None                  # zone d'une seule couleur (image cachée recopiée)
        self.bureau = 0
        self.f = None
        self.prog = 0

    def ops(self):
        if self.unie is not None:
            return [('effacer', self.unie)]
        if self.blanche:
            return [('effacer', 0xFFFF)]
        if self.anime:
            return [('effacer', ANIM[0])]
        return [('effacer', self.coul), ('rect', 4, 4, 20, 12, 0xF800)]


def contour(img, x, y, w, h):
    H, L = img.shape
    for yy in (y, y + h - 1):
        if 0 <= yy < H:
            img[yy, max(x, 0):max(min(x + w, L), 0)] = 0
    for xx in (x, x + w - 1):
        if 0 <= xx < L:
            img[max(y, 0):max(min(y + h, H), 0), xx] = 0
    return img


class Essai:
    def __init__(self, nom, noyau, progs=((),), fichiers=None, hasard_sdram=None, max_images=900):
        """progs : une liste de Fen par programme ; fichiers : {nom 8.3 : octets} ajoutés à la carte ; hasard_sdram : graine qui remplit la SDRAM."""
        self.nom, self.res, self.t0 = nom, [], time.time()
        self.progs = [list(p) for p in progs]
        self.tags = ['P%d' % (n + 1) for n in range(len(progs))]
        self.irx = ['PLUS%d.IRX' % (n + 1) for n in range(len(progs))]
        fich = {}
        for n, fens in enumerate(self.progs):
            for k, fe in enumerate(fens):
                fe.prog = n
                fe.titre = fe.titre or ''                # pas de titre : les règles de coupe des fenêtres étroites (05 §7 bis) n'interviennent pas
                fe.coul = fe.coul if fe.coul is not None else COULS[(2 * n + k) % 5]
            fich[self.irx[n]] = compiler('PLUS_%s_%d' % (nom.split('_')[0], n + 1), source(self.tags[n], fens, (1150, 2 + 56 * n)))
        os.makedirs(BA.BUILD, exist_ok=True)
        for k, (nf, data) in enumerate((fichiers or {}).items()):
            p = os.path.join(BA.BUILD, '%s_%d.dat' % (nom, k))
            open(p, 'wb').write(data)
            fich[nf] = p
        self.banc = BA.Banc(noyau, fich, list(self.irx), nom=nom)
        if hasard_sdram is not None:
            rng = np.random.default_rng(hasard_sdram)
            self.banc.cpu.sdram = rng.integers(0, 65536, len(self.banc.cpu._sdram), dtype=np.uint16)
        self.max_images = max_images
        self.pile = []                                   # fenêtres du fond vers l'avant
        self.guichets = [Fen(1150, 2 + 56 * n, 100, 20, coul=COULS[5], titre=t + ' G') for n, t in enumerate(self.tags)]
        for g in self.guichets:
            g.ops = lambda: [('effacer', COULS[5])]
        self.active = None
        self.bureau = 0
        self.fond = FOND0
        self.px, self.py = 640, 360
        self.boites = []
        self.seq = 0
        self.depart = []
        self._bases = {}

    # ---- résultats ----
    def ok(self, texte, cond, detail=''):
        self.res.append((bool(cond), texte))
        if not cond or not getattr(self, 'muet', False):
            print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> ' + str(detail)[:700]))
        return bool(cond)

    def egal(self, texte, obtenu, attendu):
        return self.ok(texte, obtenu == attendu, 'attendu %r, obtenu %r' % (attendu, obtenu))

    def fin(self):
        try:
            os.remove(self.banc.img)
        except OSError:
            pass
        ok = sum(1 for r in self.res if r[0])
        print('   -> %s : %d/%d vérifications OK (%.0f s)' % (self.nom, ok, len(self.res), time.time() - self.t0))

    # ---- UART ----
    def msgs(self, tag=None, genre=None, depuis=0):
        return [x for x in self.banc.messages()[depuis:] if len(x) > 1 and (tag is None or x[0] == tag) and (genre is None or x[1] == genre)]

    def marque(self):
        return len(self.banc.messages())

    def attendre(self, cond, max_images=300, pas=1):
        for _ in range(0, max_images, pas):
            if cond():
                return True
            self.banc.images(pas)
        return bool(cond())

    def evts(self, depuis, types=None, n=0):
        """(type, f, x, y, boutons, touche, mods) reçus par le programme n."""
        out = [tuple(s16(int(v)) for v in x[2:9]) for x in self.msgs(self.tags[n], 'E', depuis) if len(x) == 9]
        return [e for e in out if types is None or e[0] in types]

    # ---- démarrage ----
    def demarrer(self):
        b = self.banc
        b.souris(0, 0, 0)
        b.images(1)
        b.demarrer(max_images=self.max_images)
        if not self.attendre(lambda: all(self.msgs(t, 'PRET') for t in self.tags), 600, 2):
            raise RuntimeError('les programmes d\'essai ne démarrent pas : %r' % b.uart()[-400:])
        for n, t in enumerate(self.tags):
            p = self.msgs(t, 'PRET')[0]
            self.boites.append([int(v) for v in p[2:5]])
            self.guichets[n].f = int(p[5])
            d = self.msgs(t, 'DEPART')
            self.depart.append([int(v) for v in d[0][2:]] if d else None)
            self.pile.append(self.guichets[n])
            for x in self.msgs(t, 'OUV'):
                self.progs[n][int(x[2])].f = int(x[3])
            self.pile += self.progs[n]
        self.active = self.pile[-1]
        b.images(8)

    # ---- ordres ----
    def ordre(self, n, code, *args, donnees=None, attendre=True):
        bm, bd, bs = self.boites[n]
        cpu = self.banc.cpu
        if donnees is not None:
            cpu.sdram_load(bd << 13, donnees)
        self.seq += 1
        for i, a in enumerate(list(args) + [0] * (6 - len(args))):
            cpu.sdram_set((bm << 13) + 2 + i, a)
        cpu.sdram_set((bm << 13) + 1, code)
        cpu.sdram_set(bm << 13, self.seq)
        self.dernier = self.marque()
        if not attendre:
            return None
        return self.reponse(n)

    def reponse(self, n):
        def vu():
            return [x for x in self.msgs(self.tags[n], 'R', self.dernier) if int(x[2]) == self.seq]
        if not self.attendre(vu, 600):
            raise RuntimeError('%s ne répond pas à l\'ordre %d ; UART : %r' % (self.tags[n], self.seq, self.banc.uart()[-400:]))
        return s16(int(vu()[0][3]))

    # ---- presse-papiers ----
    def presse(self, n, op, pos=0, nb=0, donnees=None):
        return self.ordre(n, O_PRESSE, op, pos & 0xFFFF, nb & 0xFFFF, donnees=donnees)

    def lu(self, n):
        """Le tampon du programme après presse(3, ...)."""
        bs = self.boites[n][2]
        return self.banc.cpu.sdram_dump(bs << 13, BUF)

    # ---- fenêtres ----
    def fenetres(self, n=0):
        self.ordre(n, O_FENETRES)
        return {s16(int(x[2])): [s16(int(v)) for v in x[3:8]] for x in self.msgs(self.tags[n], 'F', self.dernier)}

    def geometrie(self, texte, *fens, n=0):
        t = self.fenetres(n)
        for w in fens:
            W, H = cadre(w.l, w.h)
            self.egal('%s : fenetres() donne le cadre de « %s »' % (texte, w.titre), t.get(w.f, [])[:4], [w.x, w.y, W, H])

    def devant(self, w):
        self.pile.remove(w)
        self.pile.append(w)
        self.active = w

    def libre(self, n=0):
        return self.ordre(n, O_LIBRE) & 0xFFFF

    # ---- écran ----
    def base(self):
        cle = (self.fond, tuple((w.x, w.y, w.l, w.h, w.titre, tuple(w.ops()), w is self.active) for w in self.pile if w.bureau == self.bureau))
        if cle not in self._bases:
            E.FOND = self.fond
            fs = [dict(x=w.x, y=w.y, l=w.l, h=w.h, titre=w.titre, ops=w.ops(), actif=w is self.active) for w in self.pile if w.bureau == self.bureau]
            self._bases[cle] = E.image(fs, (0, 0), pointeur=False)
            E.FOND = FOND0
            while len(self._bases) > 24:
                self._bases.pop(next(iter(self._bases)))
        return self._bases[cle]

    def masque_anime(self):
        """Les pixels visibles des zones utiles animées (leur couleur change d'une image à l'autre)."""
        m = np.zeros((720, 1280), dtype=bool)
        for w in self.pile:
            if w.bureau != self.bureau:
                continue
            W, H = cadre(w.l, w.h)
            m[max(w.y, 0):max(w.y + H, 0), max(w.x, 0):max(w.x + W, 0)] = False
            if w.anime and not w.blanche:
                m[max(w.y + 22, 0):max(w.y + 22 + w.h, 0), max(w.x + 5, 0):max(w.x + 5 + w.l, 0)] = True
        return m

    def ecran_juste(self, texte, fant=None, images=4, repos=5, pointeur=True):
        """`images` images de suite égales au modèle ; fant = (x, y, W, H) du contour (None : aucun)."""
        base = self.base()
        exp = base.copy()
        anim = self.masque_anime()
        noir = np.zeros_like(anim)
        if fant:
            contour(exp, *fant)
            noir = contour(np.ones((720, 1280), dtype=np.uint8), *fant) == 0
        if pointeur:
            dessus = E.pose_pointeur(exp, self.px, self.py)
            dessous = contour(E.pose_pointeur(base, self.px, self.py), *fant) if fant else dessus
        else:
            dessus = dessous = exp
        sprite = E.pose_pointeur(np.full((720, 1280), 1, dtype=base.dtype), self.px, self.py) != 1 if pointeur else np.zeros_like(anim)
        masque = anim & ~noir & ~sprite
        self.banc.images(repos)
        vus, pire = set(), None
        for _ in range(images):
            a = self.banc.ecran565()
            d = None
            for ex in (dessus, dessous):
                dd = (a != ex) & ~masque
                if d is None or dd.sum() < d.sum():
                    d = dd
            d |= masque & ~np.isin(a, ANIM)
            if anim.any():
                vus |= set(np.unique(a[masque]).tolist())
            if d.any():
                ys, xs = np.nonzero(d)
                pire = '%d pixels différents, boîte x %d-%d y %d-%d ; en (%d, %d) vu %04X, attendu %04X ; pointeur (%d, %d)' % (
                    len(ys), xs.min(), xs.max(), ys.min(), ys.max(), xs[0], ys[0], a[ys[0], xs[0]], dessus[ys[0], xs[0]], self.px, self.py)
                break
            self.banc.images(1)
        self.ok('%s : écran = modèle au pixel près, %d images de suite' % (texte, images), pire is None, pire)
        return pire is None, vus

    # ---- souris ----
    def rapport(self, dx, dy, b, n=2):
        self.banc.souris(dx, dy, b)
        self.px, self.py = min(max(self.px + dx, 0), 1279), min(max(self.py + dy, 0), 719)
        self.banc.images(n)

    def vers(self, x, y, b=0):
        while (x, y) != (self.px, self.py):
            self.rapport(max(-127, min(127, x - self.px)), max(-127, min(127, y - self.py)), b)


# ======================================================================================================
#  Le geste d'étirer (ou de déplacer), d'après le §2
# ======================================================================================================
_limites = {}


def limites(e, n=0):
    """Les plus grandes dimensions que fenetre() accepte (demandées au noyau lui-même)."""
    if not _limites:
        for cle, essai in (('l', lambda v: (v, 16)), ('h', lambda v: (16, v))):
            bas, haut = 16, 2000
            while haut - bas > 1:
                m = (bas + haut) // 2
                if e.ordre(n, O_ESSAI, *essai(m)) == 1:
                    bas = m
                else:
                    haut = m
            _limites[cle] = bas
        print('   limites de fenetre() : %(l)d x %(h)d' % _limites)
    return _limites['l'], _limites['h']


class Geste:
    """Appui en (W - ox, H - oy) du cadre de w, avec le bouton b ; etire : True = contour, False = déplacement."""

    def __init__(self, e, w, ox=2, oy=2, b=1, etire=None, devant=True):
        self.e, self.w, self.b = e, w, b
        W, H = cadre(w.l, w.h)
        sx, sy = w.x + W - ox, w.y + H - oy
        e.vers(sx, sy)
        sx, sy = e.px, e.py
        self.s, self.x0, self.y0 = (sx, sy), w.x, w.y
        self.parti = self.mort = False
        self.etire = (w.etir is not None and b == 1) if etire is None else etire
        e.rapport(0, 0, b)
        if devant:
            e.devant(w)

    def taille(self):
        e, w = self.e, self.w
        lmax, hmax = limites(e, w.prog)
        dx, dy = e.px - self.s[0], e.py - self.s[1]
        hil = max(w.l, min(lmax, ((1280 - w.x) & ~1) - 10))
        hih = max(w.h, min(hmax, 720 - w.y - 27))
        return max(min(w.etir[0], w.l), min(w.l + dx, hil)), max(min(w.etir[1], w.h), min(w.h + dy, hih))

    def vers(self, dx, dy):
        """Amène le pointeur au point d'appui + (dx, dy), bouton tenu."""
        e = self.e
        x, y = self.s[0] + dx, self.s[1] + dy
        while True:
            e.rapport(max(-127, min(127, x - e.px)), max(-127, min(127, y - e.py)), self.b)
            if abs(e.px - self.s[0]) >= 3 or abs(e.py - self.s[1]) >= 3:
                self.parti = True
            if (e.px, e.py) == (min(max(x, 0), 1279), min(max(y, 0), 719)):
                break
        if self.parti and not self.etire and not self.mort:
            self.w.x = self.x0 + e.px - self.s[0]
            self.w.y = self.y0 + e.py - self.s[1]

    def fantome(self):
        if not (self.parti and self.etire) or self.mort:
            return None
        return (self.w.x, self.w.y) + cadre(*self.taille())

    def voir(self, texte, **kw):
        return self.e.ecran_juste(texte, fant=self.fantome(), **kw)

    def lacher(self, texte, accepte=False, autres=(), juger=True):
        """Lâche ; juge les événements : le TAILLE attendu (ou aucun), ni APPUI ni LACHE."""
        e, w = self.e, self.w
        veut = None
        if self.parti and self.etire and not self.mort:
            t = self.taille()
            if t != (w.l, w.h):
                veut = t
        m = self.depuis = e.marque()
        e.rapport(0, 0, 0)
        e.banc.images(6)
        if juger:
            att = [(TAILLE, w.f, veut[0], veut[1], 0, 0, 0)] if veut else []
            e.egal('%s : au lâcher, %s' % (texte, 'TAILLE %dx%d, autres champs à 0' % veut if veut else 'aucun TAILLE'), e.evts(m, (TAILLE,), w.prog), att)
            e.egal('%s : ni APPUI ni LACHE (le geste est sur le cadre)' % texte, e.evts(m, (APPUI, LACHE), w.prog), [])
        if veut and accepte:
            w.l, w.h = veut
            w.blanche = True
            w.anime = False
        return veut


def accepter(e, w, oui=1):
    k = e.progs[w.prog].index(w)
    e.ordre(w.prog, O_ACCEPTE, k, oui)


def K(e, w):
    return e.progs[w.prog].index(w)


# ======================================================================================================
#  Presse-papiers
# ======================================================================================================
class Presse:
    """Le modèle : un seul texte, 8 192 mots au plus."""

    def __init__(self, e):
        self.e, self.t = e, []

    def vider(self, n):
        r = self.e.presse(n, 1)
        self.t = []
        self.e.egal('op 1 : vide et rend 0', r, 0)

    def ajouter(self, n, d, pos=0):
        r = self.e.presse(n, 2, pos, len(d), d)
        att = min(len(d), MAXP - len(self.t))
        self.t += d[:att]
        self.e.egal('op 2 : %d caractères ajoutés à %d, rend %d' % (len(d), len(self.t) - att, att), r, att)

    def compter(self, n):
        self.e.egal('op 0 : %d caractères gardés' % len(self.t), self.e.presse(n, 0), len(self.t))

    def copier(self, n, pos, nb):
        r = self.e.presse(n, 3, pos, nb)
        att = self.t[pos:pos + nb]
        assert len(att) <= BUF
        v = self.e.lu(n)
        ecrit = att + [0x7777] * (BUF - len(att))
        faux = [i for i in range(BUF) if v[i] != ecrit[i]]
        self.e.ok('op 3 pos=%d n=%d : rend %d, texte exact, rien d\'écrit au-delà' % (pos, nb, len(att)), r == len(att) and not faux,
                  'rendu %d ; %d mots faux, premier à %s : %s' % (r, len(faux), faux[:1], faux and (v[faux[0]], ecrit[faux[0]])))

    def banque47(self):
        v = self.e.banc.cpu.sdram_dump(47 << 13, len(self.t))
        faux = [i for i, (a, b) in enumerate(zip(v, self.t)) if a != b]
        self.e.ok('§1 : le texte est dans la banque 47, un caractère par mot (%d)' % len(self.t), not faux, '%d mots différents, premier %s' % (len(faux), faux[:1]))


def texte_hasard(rng, n):
    return [10 if rng.random() < 0.08 else rng.randrange(0, 256) if rng.random() < 0.1 else rng.randrange(32, 256) for _ in range(n)]


def P01_depart_vide(noyau):
    """SDRAM remplie de hasard avant le départ : le presse-papiers est vide ; premiers ajouts et copies ; banque 47."""
    e = Essai('P01_vide', noyau, hasard_sdram=3001)
    e.demarrer()
    p = Presse(e)
    e.egal('au départ, avant tout : presse(0) = 0 malgré la SDRAM au hasard', e.depart[0] and e.depart[0][6], 0)
    p.compter(0)
    p.copier(0, 0, BUF)
    p.copier(0, 5, 10)
    p.ajouter(0, [ord(c) for c in 'Salut\nle monde'])
    p.compter(0)
    p.copier(0, 0, 100)
    p.copier(0, 6, 2)
    p.copier(0, 13, 5)
    p.copier(0, 14, 5)
    p.copier(0, 3000, 5)
    p.copier(0, 0, 0)
    p.ajouter(0, [])
    p.ajouter(0, [0, 255, 10, 0, 65])
    p.copier(0, 0, 100)
    p.banque47()
    p.vider(0)
    p.copier(0, 0, 100)
    return e


def P02_hasard_deux(noyau):
    """Suites au hasard entre deux programmes, contre le modèle."""
    g = GRAINE if GRAINE is not None else 3002
    print('   graine %d' % g)
    rng = random.Random(g)
    e = Essai('P02_hasard', noyau, ((), ()), hasard_sdram=g)
    e.demarrer()
    p = Presse(e)
    e.muet = True
    for i in range(220):
        n, r = rng.randrange(2), rng.random()
        if r < 0.07:
            p.vider(n)
        elif r < 0.45:
            p.ajouter(n, texte_hasard(rng, rng.choice((0, 1, 2, 7, 30, 200, 900, 2500))), pos=rng.choice((0, 0, 5, 9000)))
        elif r < 0.55:
            p.compter(n)
        else:
            pos = rng.choice((0, rng.randrange(len(p.t) + 1), len(p.t), max(len(p.t) - 1, 0), len(p.t) + 7))
            p.copier(n, pos, rng.choice((0, 1, 2, 16, 500, BUF)))
    e.muet = False
    p.compter(0)
    p.banque47()
    e.ok('suite de 220 opérations finie (%d caractères à la fin)' % len(p.t), True)
    return e


def P03_limites(noyau):
    """8 192 caractères et un de plus ; ajout qui dépasse ; les événements du programme restent intacts."""
    e = Essai('P03_limites', noyau, ([Fen(100, 100)], ()), hasard_sdram=3003)
    e.demarrer()
    p = Presse(e)
    rng = random.Random(3003)
    p.ajouter(0, texte_hasard(rng, 4096))
    p.ajouter(1, texte_hasard(rng, 4096))
    p.compter(0)
    p.ajouter(0, [65])                                   # le 8 193e
    p.ajouter(1, texte_hasard(rng, 300))
    p.compter(1)
    p.copier(1, 0, BUF)
    p.copier(0, 4100, BUF)
    p.copier(0, 8191, 10)
    p.copier(0, 8192, 10)
    p.copier(1, 8190, 32767)
    p.copier(1, 32767, 32767)
    p.banque47()
    p.vider(1)
    p.ajouter(0, texte_hasard(rng, 4000))
    p.ajouter(0, texte_hasard(rng, 4000))
    p.ajouter(0, texte_hasard(rng, 500))                 # 192 seulement
    p.compter(1)
    p.ajouter(0, texte_hasard(rng, 1))
    p.copier(1, 7990, 500)
    f = e.progs[0][0]
    e.vers(f.x + 50, f.y + 60)
    e.rapport(0, 0, 1)
    e.rapport(0, 0, 0)
    e.banc.images(4)
    m = e.marque()
    e.banc.touche(BA.hid_lettre('k'), duree=1)
    e.banc.images(4)
    e.egal('presse-papiers plein : une touche arrive encore à la fenêtre active (autres banques intactes)', [(t[0], t[5]) for t in e.evts(m, (TOUCHE,))], [(TOUCHE, 107)])
    return e


def P04_constantes(noyau):
    """op 2 avec une chaîne constante, dans la banque de code."""
    e = Essai('P04_constantes', noyau)
    e.demarrer()
    p = Presse(e)
    for i, t in enumerate(CODE_PRESSE):
        d = [ord(c) for c in t]
        r = e.ordre(0, O_LITERAL, i, len(d))
        e.egal('chaîne constante %d (%d car.) : rend sa longueur' % (i, len(d)), r, len(d))
        p.t += d
    p.compter(0)
    p.copier(0, 0, BUF)
    r = e.ordre(0, O_LITERAL, 4, 5)
    e.egal('chaîne constante, n = 5 : 5 ajoutés', r, 5)
    p.t += [ord(c) for c in CODE_PRESSE[4][:5]]
    p.copier(0, 0, BUF)
    return e


def P05_arguments(noyau):
    """Autre op, n < 0, pos < 0 : -10 et rien n'est fait."""
    e = Essai('P05_arguments', noyau)
    e.demarrer()
    p = Presse(e)
    p.ajouter(0, [ord(c) for c in 'intact 123'])

    def inchange():
        p.compter(0)
        p.copier(0, 0, 50)

    for op, pos, nb in ((4, 0, 0), (5, 0, 3), (-1, 0, 0), (100, 0, 0), (32767, 0, 0), (-32768, 0, 0), (2, 0, -1), (2, 0, -32768), (3, -1, 5), (3, 0, -1),
                        (3, -32768, 5), (3, 2, -5), (4, -1, -1)):
        r = e.presse(0, op, pos, nb)
        e.egal('op=%d pos=%d n=%d : -10' % (op, pos, nb), r, -10)
        if op == 3:
            e.ok('op=3 pos=%d n=%d : d n\'est pas écrit' % (pos, nb), e.lu(0) == [0x7777] * BUF)
        inchange()
    for op, pos, nb, permis in ((2, -1, 0, (-10, 0)), (0, -1, 0, (-10, 10)), (0, 0, -1, (-10, 10))):
        r = e.presse(0, op, pos, nb)
        e.ok('ambigu : op=%d pos=%d n=%d rend %s (rendu %d)' % (op, pos, nb, ' ou '.join(map(str, permis)), r), r in permis)
        inchange()
    r = e.presse(0, 1, -1, -1)
    e.ok('ambigu : op=1 pos=-1 n=-1 rend -10 (rien) ou 0 (vidé) : %d' % r, r in (-10, 0))
    if r == 0:
        p.t = []
    inchange()
    return e


def P06_survie(noyau):
    """Le texte survit à la fin du programme qui l'a copié."""
    e = Essai('P06_survie', noyau, ((), (), ()))
    e.demarrer()
    p = Presse(e)
    p.ajouter(0, [ord(c) for c in 'copié par P1\n' * 40])
    e.ordre(0, O_QUITTER)
    e.banc.images(30)
    p.compter(1)
    p.copier(1, 0, BUF)
    p.ajouter(1, [ord(c) for c in 'et P2'])
    e.ordre(1, O_QUITTER)
    e.banc.images(30)
    p.compter(2)
    p.copier(2, 0, BUF)
    p.banque47()
    return e


# ======================================================================================================
#  Étirer
# ======================================================================================================
COUL_CACHEES = (0x8410, 0x07FF)


def cacher_et_peindre(e, w):
    """Deux images cachées, chacune d'une couleur."""
    k = K(e, w)
    e.egal('cacher(f, 2) réussit', e.ordre(w.prog, O_CACHER, k, 2), 1)
    for i, c in enumerate(COUL_CACHEES):
        e.ordre(w.prog, O_PEINDRE, i, w.l, w.h, c)
    w.blanche = True                                   # rapport 09 : cacher() rend la zone utile blanche


def voir_cachees(e, w, texte):
    for i, c in enumerate(COUL_CACHEES):
        e.ordre(w.prog, O_COPIE, K(e, w), i, w.h, w.l)
        w.unie = c
        e.ecran_juste('%s : l\'image cachée %d est toujours là' % (texte, i), images=3)


def E01_contour_autre_animee(noyau):
    """Contour au pixel près en grandissant et rétrécissant, sur une autre fenêtre qui s'anime ; aucune trace ; la fenêtre ne change pas."""
    a = Fen(420, 240, 260, 160, coul=COULS[1], anime=True, titre='B')
    w = Fen(120, 90, 240, 140, etir=(80, 60), titre='A')
    e = Essai('E01_contour', noyau, ([a, w],))
    e.demarrer()
    e.ecran_juste('avant le geste')
    g = Geste(e, w)
    g.voir('appui sans bouger : aucun contour, la fenêtre est devant et active')
    vus = set()
    for dx, dy in ((10, 8), (131, 77), (350, 200), (500, 260), (-40, -30), (-120, 90), (90, -60), (0, 0), (301, 151)):
        g.vers(dx, dy)
        vus |= g.voir('contour en %+d,%+d (cadre %s)' % (dx, dy, g.fantome()), images=4)[1]
    e.ok('l\'autre fenêtre continue de s\'animer pendant le geste (couleurs vues : %s)' % sorted(vus), len(vus & set(ANIM)) >= 2)
    g.lacher('lâcher')
    e.ecran_juste('après le lâcher : aucune trace du contour, la fenêtre n\'a pas changé', images=6)
    e.geometrie('sans redimensionner()', w, a)
    accepter(e, w)
    g = Geste(e, w)
    g.vers(300, 180)
    g.voir('second geste, par-dessus l\'animée')
    g.lacher('accepté', accepte=True)
    e.egal('redimensionner() depuis TAILLE rend 1', [int(x[3]) for x in e.msgs('P1', 'A', g.depuis)], [1])
    e.ecran_juste('nouvelle taille : zone blanche, coin haut gauche fixe, sans trace', images=6)
    e.geometrie('après redimensionner()', w)
    g = Geste(e, w)
    g.vers(-250, -150)
    g.voir('rétrécir ensuite')
    g.lacher('rétrécir accepté', accepte=True)
    e.ecran_juste('l\'ancienne place est rendue au fond et à l\'animée', images=6)
    return e


def E02_contour_fenetre_animee(noyau):
    """La fenêtre étirée s'anime elle-même : le contour reste par-dessus ses dessins."""
    w = Fen(200, 150, 300, 200, etir=(40, 30), anime=True)
    v = Fen(420, 300, 200, 120, coul=COULS[2])
    e = Essai('E02_animee', noyau, ([v, w],))          # w devant : v couvrirait le coin que l'on tire
    e.demarrer()
    g = Geste(e, w, devant=True)
    vus = set()
    for dx, dy in ((-60, -40), (-150, -100), (-259, -169), (-30, -5), (60, 40), (-100, 80)):
        g.vers(dx, dy)
        vus |= g.voir('contour en %+d,%+d sur la fenêtre animée' % (dx, dy), images=5)[1]
    e.ok('la fenêtre continue de vivre pendant qu\'on l\'étire', len(vus & set(ANIM)) >= 2, vus)
    g.lacher('lâcher')
    e.ecran_juste('après le lâcher : aucune trace', images=6)
    e.geometrie('sans redimensionner()', w)
    return e


def E03_minimum_et_bords(noyau):
    """Minimum lmin x hmin ; bords droit et bas de l'écran ; limites de fenetre() ; coin à gauche hors écran ; fenêtre qui dépasse déjà."""
    w = Fen(300, 200, 240, 140, etir=(110, 70))
    e = Essai('E03_bords', noyau, ([w],))
    e.demarrer()
    k = K(e, w)
    lmax, hmax = limites(e)

    def essai(texte, x, y, l, h, dx, dy, ox=2, oy=2, etir=(110, 70)):
        e.ordre(0, O_REDIM, k, l, h)
        e.ordre(0, O_PLACER, k, x, y)
        e.ordre(0, O_DESSINER, k, w.coul)
        w.x, w.y, w.l, w.h, w.blanche = x, y, l, h, False
        if w.etir != etir:
            e.ordre(0, O_ETIRABLE, k, *etir)
            w.etir = etir
        e.banc.images(4)
        g = Geste(e, w, ox, oy)
        g.vers(dx, dy)
        g.voir('%s : contour' % texte)
        g.lacher(texte)
        e.ecran_juste('%s : sans trace' % texte, images=3)

    essai('tiré très en haut à gauche : minimum', 300, 200, 240, 140, -600, -500)
    essai('largeur au minimum, hauteur libre', 300, 200, 240, 140, -400, 33)
    essai('hauteur au minimum, largeur libre', 300, 200, 240, 140, 41, -300)
    essai('minimum de 1 x 1', 300, 200, 240, 140, -600, -500, etir=(1, 1))
    essai('bord droit et bas de l\'écran', 900, 450, 240, 140, 900, 900)
    essai('bord droit, x impair', 901, 451, 240, 140, 900, 900, ox=13)
    essai('limites de fenetre() depuis le coin (0, 0) : %d x %d' % (lmax, hmax), 0, 0, 240, 140, 1400, 900)
    essai('coin gauche hors écran : la limite est celle de fenetre()', -200, 0, 240, 140, 1400, 100)
    essai('dépasse déjà à droite : largeur gardée, hauteur libre', 1041, 200, 240, 140, 60, 50, ox=13, oy=2)
    essai('dépasse déjà en bas : hauteur gardée, largeur libre', 300, 565, 240, 140, 50, 3, ox=2, oy=13)
    essai('dépasse déjà en bas : on peut rétrécir', 300, 565, 240, 140, -50, -60, ox=2, oy=13)
    essai('dépasse déjà à droite : on peut rétrécir', 1041, 200, 240, 140, -100, -10, ox=13, oy=2)
    e.geometrie('jamais changée sans redimensionner()', w)
    return e


def E04_seuil_et_clic(noyau):
    """Un clic sans bouger (ou de moins de 3 px) n'envoie rien mais passe la fenêtre devant ; à 3 px le geste part ; revenir à la taille d'avant n'envoie rien."""
    w = Fen(200, 150, 240, 140, etir=(50, 40), titre='A')
    v = Fen(330, 180, 240, 160, coul=COULS[1], titre='B')
    e = Essai('E04_seuil', noyau, ([w, v],))
    e.demarrer()
    e.ordre(0, O_DESSINER, K(e, v), v.coul)

    def cacher():
        """v repasse devant par un clic dans sa zone."""
        e.vers(v.x + 200, v.y + 150)
        e.rapport(0, 0, 1)
        e.rapport(0, 0, 0)
        e.devant(v)

    # le coin de w doit être visible sous v : v commence à x=330, w finit à 450 ; on écarte v vers le bas
    e.ordre(0, O_PLACER, K(e, v), 330, 100)
    v.y = 100
    e.ordre(0, O_PLACER, K(e, w), 200, 250)
    w.y = 250
    e.banc.images(4)
    e.ecran_juste('départ : v devant')
    m = e.marque()
    g = Geste(e, w)
    g.voir('appui sur le coin : devant et active, aucun contour')
    g.lacher('clic sans bouger')
    e.egal('clic sur le coin : ACTIVE à w, INACTIVE à v', sorted((t[0], t[1]) for t in e.evts(m, (ACTIVE, INACTIVE))), sorted([(ACTIVE, w.f), (INACTIVE, v.f)]))
    e.ecran_juste('après le clic simple')
    for dx, dy in ((2, 2), (-2, 0), (0, -2), (2, -2)):
        cacher()
        g = Geste(e, w)
        g.vers(dx, dy)
        g.voir('déplacé de %+d,%+d (moins de 3 px) : aucun contour' % (dx, dy), images=2)
        g.lacher('moins de 3 px (%+d,%+d)' % (dx, dy))
    for dx, dy in ((3, 0), (0, 3), (-3, 0), (0, -3)):
        g = Geste(e, w)
        g.vers(dx, dy)
        g.voir('déplacé de %+d,%+d : contour' % (dx, dy), images=2)
        g.lacher('3 px (%+d,%+d)' % (dx, dy))
    g = Geste(e, w)
    g.vers(3, 0)
    g.vers(1, 1)
    g.voir('revenu à 1 px : le point saisi reste sous le pointeur, cadre +1,+1', images=2)
    g.lacher('parti puis revenu à +1,+1')
    g = Geste(e, w)
    g.vers(80, 60)
    g.vers(0, 0)
    g.voir('revenu à la taille d\'avant : contour sur le cadre', images=2)
    g.lacher('même taille au lâcher')
    e.ecran_juste('à la fin : la fenêtre n\'a jamais changé')
    e.geometrie('sans redimensionner()', w, v)
    return e


def E05_carre_et_boutons(noyau):
    """Le carré de 12 x 12 ; ailleurs sur le cadre, boutons droit et milieu, fenêtre fixe ou etirable(0) : la fenêtre se déplace."""
    w = Fen(200, 150, 240, 140, etir=(50, 40))
    fixe = Fen(600, 150, 200, 120, coul=COULS[2])
    e = Essai('E05_carre', noyau, ([fixe, w],))
    e.demarrer()
    # points du carré hors de la zone utile (x >= W - 5 ou y >= H - 5) : ils étirent
    for ox, oy in ((2, 2), (13, 2), (2, 13), (13, 5), (5, 13), (5, 5), (7, 2), (2, 7)):
        g = Geste(e, w, ox, oy)
        g.vers(17, 11)
        g.voir('appui en (W-%d, H-%d) : contour' % (ox, oy), images=2)
        g.lacher('carré (W-%d, H-%d)' % (ox, oy))
    e.ecran_juste('après les gestes dans le carré : rien n\'a bougé')

    def deplacer(win, texte, ox, oy, b=1, dx=-23, dy=-17):
        g = Geste(e, win, ox, oy, b=b, etire=False)
        g.vers(dx, dy)
        g.voir('%s : la fenêtre suit, sans contour' % texte, images=2)
        g.lacher(texte)
        e.ecran_juste('%s : posée' % texte, images=2)
        e.geometrie(texte, win)

    for ox, oy, dx, dy in ((14, 3, -23, -17), (3, 14, 21, 13), (1, 3, -11, 9), (3, 1, 13, -7), (14, 1, 5, 5), (1, 14, -5, -5)):
        deplacer(w, 'hors du carré (W-%d, H-%d)' % (ox, oy), ox, oy, dx=dx, dy=dy)
    deplacer(w, 'bouton droit dans le coin', 2, 2, b=2)
    deplacer(w, 'bouton du milieu dans le coin', 2, 2, b=4, dx=19, dy=23)
    deplacer(fixe, 'fenêtre fixe (jamais etirable) par le coin', 2, 2)
    deplacer(fixe, 'fenêtre fixe, autre point du coin', 13, 2, dx=30, dy=12)
    e.ordre(0, O_ETIRABLE, K(e, w), 0, 0)
    w.etir = None
    deplacer(w, 'après etirable(f, 0, 0) : se déplace par le coin', 2, 2, dx=15, dy=15)
    e.ordre(0, O_ETIRABLE, K(e, fixe), 60, 40)
    fixe.etir = (60, 40)
    g = Geste(e, fixe)
    g.vers(30, 30)
    g.voir('devenue étirable : contour')
    g.lacher('devenue étirable')
    e.ordre(0, O_ETIRABLE, K(e, fixe), 0, 99)
    fixe.etir = None
    deplacer(fixe, 'lmin = 0 (hmin quelconque) : ne s\'étire plus', 2, 2)
    return e


def E06_taille_acceptee(noyau):
    """Le programme accepte : gestes en chaîne, largeurs impaires, coin fixe, zone blanche ; puis il refuse : rien ne change."""
    fond = Fen(500, 300, 200, 120, coul=COULS[2])
    w = Fen(100, 80, 200, 120, etir=(31, 21))
    e = Essai('E06_taille', noyau, ([fond, w],))
    e.demarrer()
    accepter(e, w)
    for dx, dy in ((57, 33), (200, 100), (-101, -57), (-500, -500), (333, 7)):
        if w.l % 2:                                       # on repart d'une largeur paire
            e.ordre(0, O_REDIM, K(e, w), w.l + 1, w.h)
            w.l += 1
            w.blanche = True
            e.banc.images(4)
        g = Geste(e, w)
        g.vers(dx, dy)
        g.voir('geste %+d,%+d' % (dx, dy), images=2)
        veut = g.lacher('geste %+d,%+d' % (dx, dy), accepte=True)
        e.egal('TAILLE accepté : redimensionner() rend 1', [int(x[3]) for x in e.msgs('P1', 'A', g.depuis)], [1] if veut else [])
        e.ecran_juste('après %+d,%+d' % (dx, dy), images=4)
        e.geometrie('après %+d,%+d' % (dx, dy), w)
    accepter(e, w, 0)
    if w.l % 2:
        e.ordre(0, O_REDIM, K(e, w), w.l + 1, w.h)
        w.l += 1
        w.blanche = True
    e.ordre(0, O_DESSINER, K(e, w), COULS[4])
    w.coul, w.blanche = COULS[4], False
    e.banc.images(4)
    for dx, dy in ((40, 40), (-40, -10)):
        g = Geste(e, w)
        g.vers(dx, dy)
        g.lacher('programme qui ignore TAILLE %+d,%+d' % (dx, dy))
        e.ecran_juste('TAILLE ignoré : la fenêtre ne change jamais seule', images=6)
    e.geometrie('TAILLE ignoré', w)
    return e


def E07_redimensionner(noyau):
    """redimensionner() : zone blanche, coin fixe, fenêtre non étirable, même taille, largeur impaire ; refus : taille ET image gardées."""
    dessous = Fen(330, 260, 260, 160, coul=COULS[1])
    w = Fen(100, 80, 240, 140)
    autre = Fen(700, 100, 150, 100, coul=COULS[2])
    e = Essai('E07_redim', noyau, ([dessous, w], [autre]))
    e.demarrer()
    k = K(e, w)
    lmax, hmax = limites(e)
    e.devant(w)
    e.vers(w.x + 50, w.y + 60)
    e.rapport(0, 0, 1)
    e.rapport(0, 0, 0)
    e.vers(20, 700)
    e.ecran_juste('départ')

    def redim(l, h, texte):
        m = e.marque()
        r = e.ordre(0, O_REDIM, k, l, h)
        e.egal('%s : redimensionner(%d, %d) rend 1' % (texte, l, h), r, 1)
        w.l, w.h, w.blanche = l, h, True
        e.ecran_juste('%s : zone blanche, coin haut gauche fixe' % texte, images=4)
        e.geometrie(texte, w)
        e.egal('%s : aucun TAILLE' % texte, e.evts(m, (TAILLE,)), [])

    redim(400, 300, 'fenêtre non étirable, plus grande')
    e.ordre(0, O_DESSINER, k, COULS[3])
    w.coul, w.blanche = COULS[3], False
    e.ecran_juste('on dessine à la nouvelle taille')
    redim(400, 300, 'même taille : image effacée')
    redim(131, 97, 'plus petite, largeur impaire')
    redim(1, 1, '1 x 1')
    redim(240, 140, 'retour')
    e.ordre(0, O_DESSINER, k, COULS[3])
    w.blanche = False
    e.ecran_juste('image de référence avant les refus')
    avant = e.libre()
    refus = [(0, 100), (100, 0), (-1, 100), (100, -1), (lmax + 1, 100), (100, hmax + 1), (32767, 32767), (-32768, 10), (2000, 100), (100, 2000)]
    for l, h in refus:
        e.egal('redimensionner(%d, %d) : refusé comme fenetre(), rend 0' % (l, h), e.ordre(0, O_REDIM, k, l & 0xFFFF, h & 0xFFFF), 0)
    for f, nom in ((autre.f, 'la fenêtre d\'un autre programme'), (19, 'un numéro libre'), (99, 'f = 99'), (0xFFFF, 'f = -1'), (0x8000, 'f = -32768')):
        if f in (w.f, dessous.f):
            continue
        e.egal('redimensionner sur %s : 0' % nom, e.ordre(0, O_REDIM, 99, 100, 100, f), 0)
    e.ecran_juste('après tous les refus : taille et image gardées, rien d\'autre ne change', images=6)
    e.geometrie('refus', w, dessous)
    e.geometrie('refus (autre programme)', autre, n=1)
    e.egal('les refus ne prennent aucun bloc graphique', e.libre(), avant)
    redim(200, 100, 'avant les images cachées')
    cacher_et_peindre(e, w)
    voir_cachees(e, w, 'avant les refus')
    avant = e.libre()
    for l, h in refus:
        e.ordre(0, O_REDIM, k, l & 0xFFFF, h & 0xFFFF)
    e.egal('après les refus, images cachées : aucun bloc rendu', e.libre(), avant)
    voir_cachees(e, w, 'après les refus')
    w.unie = None
    redim(lmax, 100, 'largeur maximale de fenetre()')
    redim(100, hmax, 'hauteur maximale de fenetre()')
    return e


def E08_memoire(noyau):
    """Mémoire graphique pleine : refus qui garde taille et image ; images cachées rendues ; pas de fuite."""
    w = Fen(60, 60, 200, 100, etir=(10, 10))
    gros = Fen(500, 300, 512, 128, coul=COULS[1])
    e = Essai('E08_memoire', noyau, ([gros, w],))
    e.demarrer()
    k, kg = K(e, w), K(e, gros)
    e.devant(w)
    e.ordre(0, O_PLACER, k, 60, 60)
    e.vers(20, 700)

    def blocs(l, h):
        """Blocs de 64 mots d'une surface de fenêtre de l x h (largeur paire), comme fenetre() en prend (memoire_libre, rapport 08)."""
        return (((l + 1) & ~1) * h + 63) // 64

    m0 = e.libre()
    e.egal('cacher(w, 3) réussit', e.ordre(0, O_CACHER, k, 3), 1)
    m1 = e.libre()
    e.ok('les images cachées prennent de la mémoire (%d -> %d)' % (m0, m1), m1 < m0)
    e.egal('redimensionner à la même taille', e.ordre(0, O_REDIM, k, 200, 100), 1)
    w.blanche = True
    e.egal('images cachées rendues : mémoire revenue', e.libre(), m0)
    e.egal('cacher(w, 3) de nouveau', e.ordre(0, O_CACHER, k, 3), 1)
    e.egal('redimensionner plus grand', e.ordre(0, O_REDIM, k, 300, 150), 1)
    w.l, w.h = 300, 150
    e.egal('mémoire : images cachées rendues, seule la nouvelle surface (%d blocs) est prise' % blocs(300, 150), e.libre(), m0 + blocs(200, 100) - blocs(300, 150))
    e.egal('retour à 200 x 100', e.ordre(0, O_REDIM, k, 200, 100), 1)
    w.l, w.h = 200, 100
    e.egal('même mémoire qu\'au départ', e.libre(), m0)
    # remplir avec des images cachées de la grosse fenêtre (1 024 blocs chacune)
    bas, haut = 0, 40
    while haut - bas > 1:
        mil = (bas + haut) // 2
        if e.ordre(0, O_CACHER, kg, mil) == 1:
            bas = mil
        else:
            haut = mil
    e.egal('remplissage : cacher(gros, %d)' % bas, e.ordre(0, O_CACHER, kg, bas), 1)
    reste = e.libre()
    e.ok('mémoire presque pleine : %d blocs libres' % reste, reste < 4000, reste)
    e.ordre(0, O_DESSINER, k, COULS[3])
    w.coul, w.blanche = COULS[3], False
    e.ordre(0, O_DESSINER, kg, gros.coul)
    e.ecran_juste('avant le refus')
    e.egal('redimensionner(1000, 600), 9 375 blocs : refusé, rend 0', e.ordre(0, O_REDIM, k, 1000, 600), 0)
    e.ecran_juste('mémoire pleine : la fenêtre garde sa taille et son image', images=6)
    e.geometrie('mémoire pleine', w, gros)
    e.egal('le refus ne prend ni ne rend de bloc', e.libre(), reste)
    # des images cachées dans w, puis le refus faute de mémoire : elles restent
    cacher_et_peindre(e, w)
    r1 = e.libre()
    e.egal('mémoire pleine et images cachées : redimensionner(1000, 600) rend 0', e.ordre(0, O_REDIM, k, 1000, 600), 0)
    e.egal('après ce refus : aucun bloc rendu', e.libre(), r1)
    voir_cachees(e, w, 'après le refus faute de mémoire')
    e.ordre(0, O_CACHER, k, 0)
    w.unie = None
    e.ordre(0, O_DESSINER, k, COULS[3])
    w.coul, w.blanche = COULS[3], False
    accepter(e, w)
    g = Geste(e, w)
    g.vers(800, 500)
    g.lacher('geste trop grand pour la mémoire')
    e.egal('le programme reçoit TAILLE, redimensionner rend 0', [int(x[3]) for x in e.msgs('P1', 'A', g.depuis)], [0])
    e.ecran_juste('rien n\'a changé', images=4)
    accepter(e, w, 0)
    e.ordre(0, O_CACHER, kg, 0)
    e.egal('mémoire rendue : redimensionner(1000, 600) réussit', e.ordre(0, O_REDIM, k, 1000, 600), 1)
    w.l, w.h, w.blanche = 1000, 600, True
    e.ecran_juste('grande fenêtre blanche')
    # boucle : ni fuite ni morceaux perdus
    rng = random.Random(3008)
    refuses = 0
    for i in range(150):
        quoi = rng.choice((k, kg))
        f = w if quoi == k else gros
        l, h = rng.choice((rng.randrange(1, 400), rng.randrange(400, 900))), rng.randrange(1, 500)
        if e.ordre(0, O_REDIM, quoi, l, h) == 1:
            f.l, f.h, f.blanche = l, h, True
        else:
            refuses += 1
    e.egal('150 redimensionner() au hasard, mémoire large : aucun refus', refuses, 0)
    e.ordre(0, O_REDIM, k, 200, 100)
    e.ordre(0, O_REDIM, kg, 512, 128)
    w.l, w.h, gros.l, gros.h, w.blanche, gros.blanche = 200, 100, 512, 128, True, True
    e.egal('après la boucle : mémoire comme au départ (pas de fuite)', e.libre(), m0)
    e.ecran_juste('après la boucle')
    return e


def E09_interruptions(noyau):
    """Fermeture, bureau changé, redimensionner(), etirable(), fin du programme PENDANT le geste : contour effacé aussitôt, pas de TAILLE."""
    temoin = Fen(600, 320, 260, 160, coul=COULS[1])
    w = Fen(120, 90, 240, 140, etir=(60, 40))
    e = Essai('E09_interruptions', noyau, ([temoin, w], [Fen(900, 500, 150, 100, etir=(20, 20))]))
    e.demarrer()
    k = K(e, w)
    q = e.progs[1][0]

    def interrompre(texte, ordre, maj, win=w, n=0):
        g = Geste(e, win)
        g.vers(90, 60)
        g.voir('%s : contour avant' % texte, images=2)
        m = e.marque()
        ordre()
        maj()
        g.mort = True
        e.ecran_juste('%s, bouton encore tenu : contour effacé, sans trace' % texte, images=4)
        g.vers(130, 100)
        e.ecran_juste('%s : le pointeur bouge encore, ni contour ni fenêtre qui suit' % texte, images=4)
        g.lacher(texte, juger=False)
        e.egal('%s : aucun TAILLE' % texte, e.evts(m, (TAILLE,), n), [])
        e.ecran_juste('%s : après le lâcher' % texte, images=4)

    def essai_normal(texte):
        g = Geste(e, w)
        g.vers(25, 15)
        g.voir('%s : un nouveau geste marche' % texte, images=2)
        g.lacher('%s, geste suivant' % texte)

    def blanche():
        w.blanche = True

    def rien():
        pass

    interrompre('redimensionner() à la même taille', lambda: e.ordre(0, O_REDIM, k, 240, 140), blanche)
    essai_normal('après redimensionner')

    def autre_taille():
        w.l, w.h, w.blanche = 300, 180, True
    interrompre('redimensionner() à une autre taille', lambda: e.ordre(0, O_REDIM, k, 300, 180), autre_taille)
    essai_normal('après une autre taille')
    interrompre('redimensionner() refusé (l = 0)', lambda: e.ordre(0, O_REDIM, k, 0, 10), rien)
    interrompre('etirable() de nouveau', lambda: e.ordre(0, O_ETIRABLE, k, 60, 40), rien)
    essai_normal('après etirable')

    def fixer():
        w.etir = None
    interrompre('etirable(f, 0, 0)', lambda: e.ordre(0, O_ETIRABLE, k, 0, 0), fixer)
    e.ordre(0, O_ETIRABLE, k, 60, 40)
    w.etir = (60, 40)

    def bureau1():
        e.bureau = 1
    interrompre('changement de bureau', lambda: e.ordre(0, O_BUREAU, 1), bureau1)
    e.ordre(0, O_BUREAU, 0)
    e.bureau = 0
    e.ecran_juste('retour au bureau 0 : la fenêtre n\'a pas changé', images=4)
    e.geometrie('après le changement de bureau', w)
    essai_normal('après le bureau')

    def visibles():
        return [x for x in e.pile if x.bureau == e.bureau]

    def envoyee():
        w.bureau = 1
        e.active = visibles()[-1]
    interrompre('envoyer() sur le bureau 1', lambda: e.ordre(0, O_ENVOYER, k, 1), envoyee)
    e.ordre(0, O_ENVOYER, k, 0)
    w.bureau = 0
    e.vers(w.x + 60, w.y + 11)                          # un clic sur sa barre : de nouveau devant et active
    e.rapport(0, 0, 1)
    e.rapport(0, 0, 0)
    e.devant(w)
    e.ecran_juste('revenue : la fenêtre n\'a pas changé', images=4)
    e.geometrie('après envoyer()', w)
    essai_normal('après envoyer()')

    # une action sur une AUTRE fenêtre ne l'arrête pas
    def continue_(texte, ordre, maj):
        g = Geste(e, w)
        g.vers(90, 60)
        ordre()
        maj()
        g.voir('%s pendant le geste : le contour reste' % texte, images=4)
        g.vers(520, 300)
        g.voir('%s : le contour suit encore' % texte, images=4)
        g.lacher('%s : le geste a continué' % texte)
        e.ecran_juste('%s : après le lâcher' % texte, images=4)

    def autre_redim():
        temoin.l, temoin.h, temoin.blanche = 200, 120, True

    def rien_():
        pass
    continue_('redimensionner() d\'une autre fenêtre du programme', lambda: e.ordre(0, O_REDIM, K(e, temoin), 200, 120), autre_redim)
    continue_('redimensionner() refusé d\'une autre fenêtre', lambda: e.ordre(0, O_REDIM, K(e, temoin), 0, 0), rien_)
    continue_('etirable() d\'une autre fenêtre du programme', lambda: e.ordre(0, O_ETIRABLE, K(e, temoin), 30, 30), rien_)
    continue_('etirable(autre, 0, 0)', lambda: e.ordre(0, O_ETIRABLE, K(e, temoin), 0, 0), rien_)

    def autre_partie():
        temoin.bureau = 1
    continue_('envoyer() d\'une autre fenêtre', lambda: e.ordre(0, O_ENVOYER, K(e, temoin), 1), autre_partie)
    e.ordre(0, O_ENVOYER, K(e, temoin), 0)
    temoin.bureau = 0
    e.vers(temoin.x + 60, temoin.y + 11)
    e.rapport(0, 0, 1)
    e.rapport(0, 0, 0)
    e.devant(temoin)

    def autre_programme():
        q.l, q.h, q.blanche = 180, 90, True
    continue_('redimensionner() par un AUTRE programme', lambda: e.ordre(1, O_REDIM, K(e, q), 180, 90), autre_programme)
    continue_('etirable() par un AUTRE programme', lambda: e.ordre(1, O_ETIRABLE, K(e, q), 20, 20), rien_)

    def fermee():
        e.pile.remove(w)
        e.active = e.pile[-1]
    interrompre('fermeture de la fenêtre', lambda: e.ordre(0, O_FERMER, k), fermee)

    def parti():
        for x in [q, e.guichets[1]]:
            e.pile.remove(x)
        e.active = e.pile[-1]
    interrompre('fin du programme (quitter)', lambda: e.ordre(1, O_QUITTER), parti, win=q, n=1)
    e.ok('le premier programme répond toujours', e.libre() > 0)
    return e


def E12_coin_sur_la_zone(noyau):
    """Les 8 x 8 pixels communs au carré et à la zone utile : appui gauche pris en entier (étirable) ; autres boutons et fenêtres fixes : clics au programme."""
    w = Fen(120, 100, 240, 140, etir=(50, 40), titre='A')
    fixe = Fen(600, 320, 200, 120, coul=COULS[2], titre='B')
    e = Essai('E12_coin_zone', noyau, ([w, fixe],))
    e.demarrer()
    communs = ((13, 13), (6, 6), (13, 6), (6, 13), (9, 9))

    def clic_programme(win, ox, oy, b, texte):
        """Un clic ordinaire dans la zone utile, pointeur bougé bouton tenu : APPUI, LACHE, rien ne bouge."""
        W, H = cadre(win.l, win.h)
        e.vers(win.x + W - ox, win.y + H - oy)
        x, y = e.px - win.x - 5, e.py - win.y - 22
        m = e.marque()
        e.rapport(0, 0, b)
        e.devant(win)
        e.rapport(-30, -20, b)
        e.ecran_juste('%s : ni contour ni déplacement' % texte, images=2)
        e.rapport(0, 0, 0)
        e.banc.images(4)
        e.egal('%s : APPUI puis LACHE au programme' % texte, [t[:5] for t in e.evts(m, (APPUI, LACHE))],
               [(APPUI, win.f, x, y, b), (LACHE, win.f, x - 30, y - 20, b)])
        e.egal('%s : aucun TAILLE' % texte, e.evts(m, (TAILLE,)), [])
        e.geometrie(texte, win)

    def devant(win):
        e.vers(win.x + 60, win.y + 11)
        e.rapport(0, 0, 1)
        e.rapport(0, 0, 0)
        e.devant(win)

    for ox, oy in communs:
        texte = 'étirable, gauche en (W-%d, H-%d)' % (ox, oy)
        devant(fixe)
        g = Geste(e, w, ox, oy)
        g.voir('%s : appui seul, w devant' % texte, images=2)
        g.lacher('%s, clic sans bouger' % texte)
        g = Geste(e, w, ox, oy)
        g.vers(2, -2)
        g.lacher('%s, moins de 3 px' % texte)
        g = Geste(e, w, ox, oy)
        g.vers(23, 17)
        g.voir('%s : contour' % texte, images=2)
        g.lacher(texte)
        e.ecran_juste('%s : après' % texte, images=2)
    e.geometrie('sans redimensionner()', w, fixe)
    for b, nom in ((2, 'droit'), (4, 'milieu')):
        for ox, oy in ((13, 13), (6, 6), (9, 9)):
            devant(fixe)
            clic_programme(w, ox, oy, b, 'étirable, bouton %s en (W-%d, H-%d)' % (nom, ox, oy))
    for ox, oy in ((14, 9), (9, 14), (14, 14)):
        clic_programme(w, ox, oy, 1, 'étirable, gauche HORS du carré (W-%d, H-%d)' % (ox, oy))
    for b, nom in ((1, 'gauche'), (2, 'droit'), (4, 'milieu')):
        for ox, oy in ((13, 13), (6, 6), (9, 9)):
            devant(w)
            clic_programme(fixe, ox, oy, b, 'fixe, bouton %s en (W-%d, H-%d)' % (nom, ox, oy))
    e.ordre(0, O_ETIRABLE, K(e, w), 0, 0)
    w.etir = None
    for ox, oy in ((13, 13), (9, 9)):
        clic_programme(w, ox, oy, 1, 'après etirable(f, 0, 0), gauche en (W-%d, H-%d)' % (ox, oy))
    e.ordre(0, O_ETIRABLE, K(e, fixe), 60, 40)
    fixe.etir = (60, 40)
    g = Geste(e, fixe, 9, 9)
    g.vers(20, 15)
    g.voir('devenue étirable : le coin sur la zone étire', images=2)
    g.lacher('devenue étirable')
    return e


def E10_file(noyau):
    """TAILLE se range comme TOUCHE : deux gestes en attente donnent deux TAILLE dans l'ordre ; file pleine : perdu."""
    w = Fen(200, 150, 240, 140, etir=(50, 40))
    e = Essai('E10_file', noyau, ([w],))
    e.demarrer()
    e.vers(w.x + 20, w.y + 40)
    e.rapport(0, 0, 1)
    e.rapport(0, 0, 0)
    e.banc.images(6)

    def touche(c):
        e.banc.touche(BA.hid_lettre(c), duree=1)

    m = e.marque()
    e.ordre(0, O_PAUSE, 250)
    touche('a')
    g = Geste(e, w)
    g.vers(30, 20)
    g.lacher('(programme en pause)', juger=False)
    touche('b')
    g = Geste(e, w)
    g.vers(60, 50)
    g.lacher('(programme en pause)', juger=False)
    touche('c')
    e.egal('pendant la pause rien n\'est lu', e.evts(m), [])
    e.banc.images(280)
    lus = [(t[0], t[2], t[3]) if t[0] == TAILLE else (t[0], t[5]) for t in e.evts(m, (TAILLE, TOUCHE))]
    e.egal('deux TAILLE jamais remplacés, à leur place parmi les touches', lus, [(TOUCHE, 97), (TAILLE, 270, 160), (TOUCHE, 98), (TAILLE, 300, 190), (TOUCHE, 99)])
    for nb, attendu in ((31, 1), (32, 0)):
        e.ordre(0, O_PAUSE, 600)
        m = e.marque()
        for i in range(nb):
            touche('abcdefgh'[i % 8])
        g = Geste(e, w)
        g.vers(10, 10)
        g.lacher('(file de %d)' % nb, juger=False)
        e.banc.images(600)
        e.egal('%d touches en file : les touches sont toutes là' % nb, len(e.evts(m, (TOUCHE,))), nb)
        e.egal('%d touches en file : %d TAILLE' % (nb, attendu), len(e.evts(m, (TAILLE,))), attendu)
    e.ecran_juste('la fenêtre n\'a pas changé', images=3)
    return e


def sous(e, px, py):
    for w in reversed(e.pile):
        W, H = cadre(w.l, w.h)
        if w.bureau == e.bureau and w.x <= px < w.x + W and w.y <= py < w.y + H:
            return w
    return None


def E11_hasard(noyau):
    """Gestes au hasard (places, boutons, points d'appui, programme qui accepte ou non), sur trois fenêtres dont une animée."""
    g0 = GRAINE if GRAINE is not None else 3011
    print('   graine %d' % g0)
    rng = random.Random(g0)
    a = Fen(700, 80, 180, 120, anime=True)
    u = Fen(60, 60, 200, 120, etir=(40, 30))
    v = Fen(350, 300, 220, 130, etir=(90, 50), coul=COULS[2])
    e = Essai('E11_hasard', noyau, ([a, u, v],))
    e.demarrer()
    k_acc = {u: 0, v: 0}
    e.muet = True
    for i in range(30):
        w = rng.choice((u, v))
        k = K(e, w)
        # place au hasard, largeur paire, coin visible
        x, y = rng.randrange(-60, 1000), rng.randrange(0, 560)
        if w.l % 2 or w.l > 500 or w.h > 300 or rng.random() < 0.2:
            l, h = 2 * rng.randrange(50, 150), rng.randrange(60, 200)
            e.ordre(0, O_REDIM, k, l, h)
            w.l, w.h, w.blanche = l, h, True
        W, H = cadre(w.l, w.h)
        x, y = min(x, 1279 - W), min(y, 719 - H)
        e.ordre(0, O_PLACER, k, x & 0xFFFF, y)
        w.x, w.y = x, y
        acc = rng.random() < 0.5
        if acc != bool(k_acc[w]):
            accepter(e, w, int(acc))
            k_acc[w] = int(acc)
        e.banc.images(3)
        # le point d'appui ne doit pas être sous une autre fenêtre : on fait passer w devant par un clic sur sa barre
        # un point de SA barre que rien ne recouvre (hors du bouton du menu)
        libres = [px for px in range(max(w.x + 30, 0), min(w.x + W - 14, 1280)) if sous(e, px, w.y + 10) is w]
        if not libres:
            continue
        e.vers(libres[0], w.y + 10)
        e.rapport(0, 0, 1)
        e.rapport(0, 0, 0)
        e.devant(w)
        b = 1 if rng.random() < 0.85 else 2
        ox, oy = rng.choice(((2, 2), (13, 3), (3, 13), (6, 4), (14, 3)) + (((13, 13), (9, 9), (6, 6)) if b == 1 else ()))
        g = Geste(e, w, ox, oy, b=b, etire=(b == 1 and ox <= 13 and oy <= 13))
        for j in range(rng.randrange(1, 4)):
            dx, dy = rng.randrange(-300, 500), rng.randrange(-200, 300)
            if not g.etire:                               # un déplacement : loin des butées de la barre de titre (rapport 05 §7)
                dx, dy = max(-g.x0, min(dx, 1100 - g.x0)), max(-g.y0, min(dy, 600 - g.y0))
            g.vers(dx, dy)
            if j == 0 or rng.random() < 0.3:
                g.voir('hasard %d.%d' % (i, j), images=2)
        g.lacher('hasard %d (fenêtre %d, appui W-%d H-%d, bouton %d)' % (i, k, ox, oy, b), accepte=acc)
        e.ecran_juste('hasard %d, après le lâcher' % i, images=2)
        if sum(1 for r in e.res if not r[0]) > 3:
            break
    e.muet = False
    e.geometrie('fin de la suite', u, v, a)
    e.ok('suite au hasard finie', True)
    return e


# ======================================================================================================
#  Réglages
# ======================================================================================================
def rvb(r, v, b):
    return (r >> 3) << 11 | (v >> 2) << 5 | b >> 3


def lire_reglages(data):
    """Le modèle de REGLAGES.TXT : {fond, souris, heure}."""
    r = dict(fond=FOND0, souris=16, heure=(0, 0))
    data = data.replace(b'\r', b'')          # v1.2 : les CR ne comptent pas, et une ligne qui dépasse les 1 024 non plus
    if len(data) > 1024 and data[1024:1025] != b'\n':
        data = data[:data.rfind(b'\n', 0, 1024) + 1]
    for ligne in data[:1024].split(b'\n'):
        if ligne.endswith(b'\r'):
            ligne = ligne[:-1]
        if ligne.startswith(b'#') or b'=' not in ligne:
            continue
        nom, val = ligne.split(b'=', 1)
        nom = nom.lower()
        chiffres = b'0123456789'
        if nom == b'fond' and len(val) == 6 and all(c in b'0123456789abcdefABCDEF' for c in val):
            r['fond'] = rvb(int(val[0:2], 16), int(val[2:4], 16), int(val[4:], 16))
        elif nom == b'souris' and val and all(c in chiffres for c in val) and 4 <= int(val) <= 64:
            r['souris'] = int(val)
        elif (nom == b'heure' and len(val) == 5 and val[2:3] == b':' and all(c in chiffres for c in val[:2] + val[3:])
              and int(val[:2]) <= 23 and int(val[3:]) <= 59):
            r['heure'] = (int(val[:2]), int(val[3:]))
    return r


def position(e):
    """Les places possibles du coin du pointeur à l'écran : les pixels blancs et noirs du sprite (ceux qui sortent de l'écran sont admis)."""
    img = e.banc.ecran565()
    pts = [(i, j, 0xFFFF if ch == 'X' else 0) for j, lg in enumerate(E.CURSEUR) for i, ch in enumerate(lg) if ch in 'X.']
    H, L = img.shape
    ys, xs = np.nonzero(img == 0xFFFF)                    # le premier pixel du sprite est blanc
    for i, j, c in pts[1:]:
        dehors = (ys + j >= H) | (xs + i >= L)
        bon = dehors | (img[np.minimum(ys + j, H - 1), np.minimum(xs + i, L - 1)] == c)
        ys, xs = ys[bon], xs[bon]
    return [(int(x), int(y)) for x, y in zip(xs, ys)]


def bouge(e, dx, dy):
    """Un rapport de souris ; rend la position vue à l'écran."""
    e.banc.souris(dx, dy, 0)
    e.banc.images(4)
    p = position(e)
    return p[0] if p and len(p) == 1 else None


def reglages_au_depart(e, nom, data):
    att = lire_reglages(data) if data is not None else lire_reglages(b'')
    d = e.depart[0]
    if d is None:
        e.ok('%s : le programme a lu les réglages' % nom, False)
        return att
    fond, souris, res, h, m, s = d[:6]
    e.egal('%s : reglage(0) au départ du premier programme' % nom, fond, att['fond'])
    e.egal('%s : reglage(1)' % nom, s16(souris), att['souris'])
    e.egal('%s : reglage(2) réservé' % nom, s16(res), -10)
    e.ok('%s : heure de départ %02d:%02d (lue %02d:%02d:%02d)' % (nom, att['heure'][0], att['heure'][1], h, m, s), (h, m) == att['heure'] and s <= 15)
    e.fond = att['fond']
    e.ecran_juste('%s : fond à l\'écran' % nom, images=3)
    if att['souris'] != 16:
        # vingt relevés de 1 px depuis le départ (reste nul)
        for i in range(20):
            e.banc.souris(1, 0, 0)
            e.banc.images(2)
        e.px += 20 * att['souris'] // 16
        e.ecran_juste('%s : 20 relevés de 1 px à souris=%d font %d px' % (nom, att['souris'], 20 * att['souris'] // 16), images=2)
    return att


def _departs(noyau, nom, cas):
    """Un départ du noyau par cas ; rend le dernier essai, avec toutes les vérifications."""
    res, dernier = [], None
    for i, (titre, data) in enumerate(cas):
        e = Essai('%s_%02d' % (nom, i), noyau, fichiers={} if data is None else {'REGLAGES.TXT': data})
        e.demarrer()
        reglages_au_depart(e, titre, data)
        try:
            os.remove(e.banc.img)
        except OSError:
            pass
        res += e.res
        dernier = e
    dernier.res, dernier.nom = res, nom
    return dernier


def R01_fichier_juste(noyau):
    """Sans fichier, fichier vide, chaque ligne juste."""
    return _departs(noyau, 'R01_juste', [
        ('sans fichier', None), ('fichier vide', b''), ('fond=FF8000', b'fond=FF8000\n'), ('fond en minuscules, nom en majuscules', b'FOND=3a5f9c\n'),
        ('fond noir sans fin de ligne', b'Fond=000000'), ('souris=8', b'souris=8\n'), ('souris=4', b'SOURIS=4\r\n'), ('souris=64', b'Souris=64\n'),
        ('heure=23:59', b'heure=23:59\n'), ('heure=07:05', b'HEURE=07:05\r\n'),
        ('les trois, CR LF et commentaires', b'# mes reglages\r\nfond=c0FFc0\r\n#fond=000000\r\nsouris=32\r\nheure=12:34\r\n# fin\r\n')])


def R02_lignes_fausses(noyau):
    """Une ligne inconnue ou fausse est sautée, les autres comptent."""
    faux_f = b''.join(b'fond=' + v + b'\n' for v in (b'12345', b'1234567', b'GG0000', b'0x1234', b'#FF0000', b'', b'FF00 0', b'FF0000 ', b'-10000'))
    faux_s = b''.join(b'souris=' + v + b'\n' for v in (b'3', b'65', b'0', b'-8', b'', b'huit', b'8x', b'+8', b'1000', b'65540', b'65544', b' 8', b'8 '))
    faux_h = b''.join(b'heure=' + v + b'\n' for v in (b'24:00', b'12:60', b'12', b'12-30', b'ab:cd', b'', b'99:99', b'12:30 ', b'-1:00'))
    autres = b'son=10\nfon=FF0000\nfondu=FF0000\n fond=FF0000\nfond =FF0000\nfond\n=5\n\n\n#souris=8\n # fond=00FF00\n'
    bon = b'fond=204060\nsouris=24\nheure=08:15\n'
    return _departs(noyau, 'R02_faux', [
        ('que des fonds faux', faux_f), ('que des vitesses fausses', faux_s), ('que des heures fausses', faux_h), ('lignes inconnues seules', autres),
        ('bonnes après toutes les fausses', autres + faux_f + faux_s + faux_h + bon), ('bonnes avant toutes les fausses', bon + autres + faux_f + faux_s + faux_h),
        ('ligne très longue puis bonne', b'x' * 700 + b'\nfond=FF00FF\nsouris=40\n')])


def R03_repetee_et_1024(noyau):
    """Répétée, la dernière bonne gagne ; au plus 1 024 caractères sont lus."""
    rep = b'fond=111111\nsouris=10\nheure=01:01\nfond=808000\nsouris=40\nheure=02:02\nfond=zz\nsouris=99\nheure=30:00\n'

    def remplir(n, fin):
        assert n >= 2
        return b'#' + b'-' * (n - 2) + b'\n' + fin

    debut = b'fond=402000\nsouris=20\n'

    def jusqu_a(off, fin):
        return debut + remplir(off - len(debut), fin)

    cas = [('répétée : la dernière bonne gagne', rep),
           ('ligne finissant juste à 1 024 : lue', jusqu_a(1024 - 9, b'souris=48')),
           ('ligne qui commence au 1 025e : ignorée', jusqu_a(1024, b'souris=48\nfond=FFFFFF\nheure=10:10\n')),
           ('fond coupé après 5 chiffres : sauté', jusqu_a(1024 - 10, b'fond=123456\n')),
           ('heure coupée : sautée', jusqu_a(1024 - 9, b'heure=10:10\n')),
           ('les CR ne comptent pas dans les 1 024', b'\r\n' * 990 + b'souris=33\r\n' + b'fond=00FF00\r\n' + b'souris=20\r\n' + b'fond=0000FF\r\n'),
           ('nombre coupé à 1 024 : la ligne ne compte pas', jusqu_a(1024 - 8, b'souris=40\n')),
           ('fichier de 3 000 octets', b'souris=12\n' + b'# zzzzzzz\n' * 300 + b'souris=48\n')]
    return _departs(noyau, 'R03_1024', cas)


def R04_fonction(noyau):
    """La fonction 65 : lire, écrire, valeurs et op hors limites ; le fond change tout de suite ; la carte SD n'est pas écrite."""
    f = Fen(300, 200)
    e = Essai('R04_fonction', noyau, ([f],), fichiers={'REGLAGES.TXT': b'fond=808080\n'})
    e.demarrer()
    reglages_au_depart(e, 'au départ', b'fond=808080\n')
    ecrits = len([x for x in e.banc.card.log if x[0] == 'w'])
    contenu = dict(e.banc.card.sectors)

    def reg(op, v=0):
        return e.ordre(0, O_REGLAGE, op & 0xFFFF, v & 0xFFFF)

    for c in (0, 0xFFFF, 0xF81F, 0xFFF6, 0x1234, 0x8000, FOND0):
        e.egal('reglage(16, 0x%04X) rend 0' % c, reg(16, c), 0)
        e.fond = c
        e.egal('reglage(0) relit 0x%04X (ignore v)' % c, reg(0, 12345) & 0xFFFF, c)
        e.ecran_juste('fond 0x%04X à l\'écran tout de suite, sans rien bouger' % c, images=3)
    for v in (4, 64, 17, 16):
        e.egal('reglage(17, %d) rend 0' % v, reg(17, v), 0)
        e.egal('reglage(1) = %d' % v, reg(1, -1), v)
    for v in (3, 65, 0, -1, -16, 1000, 32767, -32768, 0x0110):
        e.egal('reglage(17, %d) : -10' % v, reg(17, v), -10)
        e.egal('vitesse inchangée', reg(1), 16)
    for op in (2, 18, 3, 4, 15, 19, 20, 32, 48, -1, -16, 100, 32767, -32768, 256, 272):
        e.egal('reglage(%d, 8) : -10' % op, reg(op, 8), -10)
        e.egal('après op %d : fond et vitesse inchangés' % op, (reg(0) & 0xFFFF, reg(1)), (FOND0, 16))
    e.ecran_juste('à la fin', images=3)
    e.egal('la fonction ne touche pas à la carte SD (aucun secteur écrit)', (len([x for x in e.banc.card.log if x[0] == 'w']), dict(e.banc.card.sectors) == contenu), (ecrits, True))
    return e


def R05_souris_seize(noyau):
    """À 16 le pointeur bouge exactement comme avant : sans fichier, puis après être passé par d'autres vitesses (le reste gardé ne décale rien)."""
    e = Essai('R05_seize', noyau)
    e.demarrer()
    rng = random.Random(3105)
    x, y = 640, 360

    def suite(texte, n):
        nonlocal x, y
        for i in range(n):
            dx, dy = rng.choice((-127, -37, -3, -1, 0, 1, 2, 5, 64, 127)), rng.choice((-127, -9, -1, 0, 1, 3, 50, 127))
            x, y = min(max(x + dx, 0), 1279), min(max(y + dy, 0), 719)
            e.banc.souris(dx, dy, 0)
            e.banc.images(3)
            e.px, e.py = x, y
            p = position(e) or []
            if (x, y) not in p and x < 1276 and y < 716:
                e.ok('%s : rapport %d (%+d, %+d)' % (texte, i, dx, dy), False, 'attendu (%d, %d), vu %s' % (x, y, p))
                return
        e.ok('%s : %d rapports exacts' % (texte, n), True)
        e.ecran_juste('%s : écran' % texte, images=2)

    def revenir():
        nonlocal x, y
        e.vers(640, 360)
        x, y = 640, 360

    suite('16 par défaut', 60)
    for v in (8, 5, 7, 63, 13):
        revenir()
        e.ordre(0, O_REGLAGE, 17, v)
        for dx, dy in ((1, 1), (1, -1), (3, -3), (-1, 1)):
            e.banc.souris(dx, dy, 0)
            e.banc.images(3)
        e.ordre(0, O_REGLAGE, 17, 16)
        p = position(e)
        x, y = p[0] if p else (x, y)
        e.px, e.py = x, y
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (-1, -1), (1, 1), (-3, 3)):
            x, y = x + dx, y + dy
            e.banc.souris(dx, dy, 0)
            e.banc.images(3)
            p = position(e) or []
            if (x, y) not in p:
                e.ok('16 après %d : (%+d, %+d) exact' % (v, dx, dy), False, 'attendu (%d, %d), vu %s' % (x, y, p))
                break
        else:
            e.ok('16 après %d : déplacements de 1 px exacts' % v, True)
        e.px, e.py = x, y
        suite('16 après %d' % v, 8)
    return e


def _vitesses(noyau, nom, vitesses):
    e = Essai(nom, noyau)
    e.demarrer()
    rng = random.Random(GRAINE if GRAINE is not None else 3106)
    # à 8, reste nul : vingt relevés de 1 px font 10 px
    e.ordre(0, O_REGLAGE, 17, 8)
    pos = (640, 360)
    for i in range(20):
        pos = bouge(e, 1, 0)
    e.egal('à 8, vingt relevés de 1 px font 10 px', pos, (650, 360))
    for i in range(20):
        pos = bouge(e, -1, 0)
    e.egal('et le retour ramène au même endroit', pos, (640, 360))
    for i in range(20):
        pos = bouge(e, 0, 1)
    e.egal('axe y seul : 10 px', pos, (640, 370))
    for i in range(20):
        pos = bouge(e, 0, -1)
    faux = []
    total = 0
    for v in vitesses:
        e.ordre(0, O_REGLAGE, 17, v)
        p0 = position(e)
        if not p0 or len(p0) != 1:
            faux.append((v, 'pointeur introuvable', p0))
            break
        p0 = p0[0]
        cx = cy = 0
        pas = [(rng.choice((-1, 1)) * rng.choice((1, 1, 2, 3, 7, 19)), rng.choice((-1, 0, 1)) * rng.choice((1, 2, 5, 11))) for _ in range(4)]
        pas += [(1, 1)] * 3
        retour = [(-sum(a for a, b in pas), -sum(b for a, b in pas))]
        rx, ry = retour[0]
        retour = [(rx // 3, ry // 3), (rx - rx // 3 - 1, ry - ry // 3 + 1), (1, -1)]
        for dx, dy in pas + retour:
            cx, cy = cx + dx, cy + dy
            p = bouge(e, dx, dy)
            total += 1
            if p is None:
                faux.append((v, 'pointeur introuvable'))
                break
            ex, ey = (p[0] - p0[0]) * 16 - cx * v, (p[1] - p0[1]) * 16 - cy * v
            if abs(ex) >= 32 or abs(ey) >= 32:
                faux.append((v, 'après %+d,%+d (cumul %d, %d) : déplacé de %d, %d' % (dx, dy, cx, cy, p[0] - p0[0], p[1] - p0[1])))
                break
        else:
            if p != p0:
                faux.append((v, 'aller-retour : parti de %s, revenu en %s' % (p0, p)))
        if len(faux) > 3:
            break
        if v % 10 == 4:
            # de grands pas : 16 px de souris font v px
            a = position(e)[0]
            b = bouge(e, 80, -48)
            c = bouge(e, -80, 48)
            if b is None or abs(b[0] - a[0] - 5 * v) > 1 or abs(b[1] - a[1] + 3 * v) > 1 or c != a:
                faux.append((v, 'grand pas', a, b, c))
    e.ok('vitesses %d à %d : distance, reste gardé et aller-retour exact (%d rapports)' % (vitesses[0], vitesses[-1], total), not faux, faux[:4])
    # les bords : le pointeur reste dans 0-1279 x 0-719
    e.ordre(0, O_REGLAGE, 17, 64)
    for i in range(3):
        e.banc.souris(127, 127, 0)
        e.banc.images(3)
    e.px, e.py = 1279, 719
    e.ecran_juste('vitesse 64, butée en bas à droite en (1279, 719)', images=2)
    for i in range(3):
        e.banc.souris(-128, -128, 0)
        e.banc.images(3)
    e.px, e.py = 0, 0
    e.ecran_juste('butée en haut à gauche en (0, 0)', images=2)
    e.banc.souris(10, 5, 0)
    e.banc.images(3)
    e.px, e.py = 40, 20
    e.ecran_juste('de la butée, 10 et 5 à 64 font 40 et 20', images=2)
    return e


def R06_souris_vitesses(noyau):
    """Vitesses de 4 à 33 : distance, reste gardé par axe, aller-retour au même endroit ; bords."""
    return _vitesses(noyau, 'R06_vitesses', range(4, 34))


def R07_souris_rapides(noyau):
    """Vitesses de 34 à 64 : pareil."""
    return _vitesses(noyau, 'R07_rapides', range(34, 65))


SCENARIOS = [P01_depart_vide, P02_hasard_deux, P03_limites, P04_constantes, P05_arguments, P06_survie,
             E01_contour_autre_animee, E02_contour_fenetre_animee, E03_minimum_et_bords, E04_seuil_et_clic, E05_carre_et_boutons, E06_taille_acceptee,
             E07_redimensionner, E08_memoire, E09_interruptions, E10_file, E11_hasard, E12_coin_sur_la_zone,
             R01_fichier_juste, R02_lignes_fausses, R03_repetee_et_1024, R04_fonction, R05_souris_seize, R06_souris_vitesses,
             R07_souris_rapides]


# ======================================================================================================
def version_noyau(noyau):
    src = ('#include "tnoyau.h"\nint main() { struct evt e; ps("@V "); pn(NK->version()); pc(\'\\n\');\n'
           '  NK->fenetre("v", 40, 20); while (1) NK->evenement(-1, &e); }\n')
    b = BA.Banc(noyau, {'VERS.IRX': compiler('VERS', src)}, ['VERS.IRX'], nom='version_plus')
    b.demarrer(max_images=900)
    for _ in range(100):
        v = [x for x in b.messages() if x and x[0] == 'V']
        if v:
            break
        b.images(2)
    try:
        os.remove(b.img)
    except OSError:
        pass
    return int(v[0][1]) if v else None


def main():
    global GRAINE
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--noyau', help='chemin de IRCHYS.IMX')
    ap.add_argument('--liste', action='store_true', help='les scénarios et ce qu\'ils vérifient')
    ap.add_argument('--graine', type=int, help='graine des suites au hasard')
    ap.add_argument('noms', nargs='*', help='scénarios à lancer (P01, E, R05...) ; aucun : tous')
    a = ap.parse_args()
    if a.liste:
        for f in SCENARIOS:
            print('%-28s %s' % (f.__name__, f.__doc__.split('\n')[0]))
        return 0
    if not a.noyau:
        ap.error('--noyau est nécessaire')
    GRAINE = a.graine
    choisis = [f for f in SCENARIOS if not a.noms or any(f.__name__.startswith(n) for n in a.noms)]
    if not choisis:
        print('aucun scénario ne correspond à %s' % a.noms)
        return 1
    v = version_noyau(os.path.abspath(a.noyau))
    if v is None or v < VERSION:
        print('ECHEC noyau trop ancien : version() = %s, il faut 0x%04X (fonctions 62 à 65, rapport 30). Aucun scénario lancé.'
              % ('?' if v is None else '0x%04X' % v, VERSION))
        return 1
    total = faux = 0
    for f in choisis:
        print('== %s : %s' % (f.__name__, f.__doc__.split('\n')[0]))
        fait = []
        vrai = globals()['Essai']

        class Garde(vrai):                              # pour compter les vérifications même après une exception
            def __init__(s, *x, **k):
                vrai.__init__(s, *x, **k)
                fait.append(s)
        globals()['Essai'] = Garde
        try:
            e = f(os.path.abspath(a.noyau))
            e.fin()
            res = e.res
        except Exception as ex:                          # noqa: BLE001
            res = [r for s in fait for r in s.res] + [(False, f.__name__)]
            print('   ECHEC %s interrompu : %s: %s' % (f.__name__, type(ex).__name__, str(ex)[:600]))
            traceback.print_exc(limit=3)
        finally:
            globals()['Essai'] = vrai
        total += len(res)
        faux += sum(1 for r in res if not r[0])
    print('\n== bilan : %d / %d vérifications OK ; %d échecs' % (total - faux, total, faux))
    return 1 if faux else 0


if __name__ == '__main__':
    sys.exit(main())
