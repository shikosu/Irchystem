#!/usr/bin/env python3
"""scenarios8d.py : le banc S88 (les sous-dossiers) du contrat 08 §8, plus T21 (/BIN) et T22 (carte pleine : l'ancien fichier reste intact), écrit d'après le CONTRAT seul
(rapports/08_terminal.md : §2.1 (49 à 56), §2.4, §3.5, §3.9, §4.4, §5.3, §6, §8, §11 T2 T3 T21 T22, §12), sans lire os/*.c, os/*.h, lib/libc.c, lib/libirx.c, apps/terminal.c,
apps/term/*, ni les programmes texte de apps/.

    python3 scenarios8d.py [--noyau IRCHYS.IMX] [--apps DIR] [--liste] [--images] [S88 | S88a | S88h ...]
      --images : SANS émulateur : fabrique la carte de chaque scénario (mtools), la relit avec mes oracles (« . » et « .. », chaînes, fsck) et s'arrête avant le démarrage ;
      --liste  : les scénarios.

Les scénarios :
  S88a   cd, pwd, mkdir, l'invite (T3), les erreurs du Terminal, « . » et « .. » justes             S88b   rmdir, mv, cp, rm avec des chemins ; « occupé » ; même fichier
  S88c   cc dans un dossier (cd /P puis cc x.c ; cc /P/Y.C ; p/x depuis la racine)                  S88d   /BIN (T21) : l'ordre de recherche, le menu du fond
  S88e   les commandes avec des chemins (ls, cat, wc, head, grep, hexdump, > et >>)                 S88f   dossier courant hérité, DEMARRE.TXT avec un chemin, API8 lancé depuis /P
  S88g   « Quitter Irchystem » : FS_ROOT, LS du moniteur                                              S88h   un dossier qui grandit (200 fichiers, 8 secteurs par cluster ; puis 1 secteur)
  S88i   les fonctions 53 à 56 par API8 : tous les codes du §2.4, les chemins (64 caractères, 9 niveaux), FS_ROOT après CHAQUE appel, version 0x0F01
  S88j   lancer et lancer_avec avec des chemins ; l'ordre de recherche par l'API                      S88k   des centaines d'opérations au hasard contre le modèle (modeles8d.ModeleFS)
  S88m   T22 : cp sur une carte presque pleine : l'ancien fichier intact, aucun cluster perdu          S88n   T22 : > et >> et un programme redirigé sur une carte presque pleine
  S88o   T22 : l'éditeur (Ctrl+S) sur une carte presque pleine : « erreur : carte pleine »            S88p   T22 : l'écriture ratée par l'API (creer, ecrire, fermer) : rien n'est remplacé

Oracles, tous indépendants du code : le contrat ; mtools (mdir, mtype, minfo) pour FAIRE les cartes ; ma lecture directe de l'image FAT32 (modeles8d.Image : « . » et « .. »,
chaînes, tailles, CLUSTERS PERDUS) ; fsck.fat -n après chaque scénario qui écrit ; FS_ROOT (0x7EA9, 2 mots) lu par API8 ; l'écran du Terminal lu par OCR.
Un point que le contrat ne tranche pas est accepté sous toutes ses formes et NOTÉ (sortie/notes8d.txt)."""
import argparse
import ast
import os
import re
import sys
import tempfile
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, os.path.join(ICI, '..', 'apps'))
import numpy as np           # noqa: E402
import banc as BA            # noqa: E402
import ecran as E            # noqa: E402
import scenarios8 as S8      # noqa: E402
import scenarios8t as T      # noqa: E402
import sdcard8 as SD8        # noqa: E402
import progs8 as P8          # noqa: E402
import progs6 as P6          # noqa: E402
import progs8d as PD         # noqa: E402
import modeles8t as MT       # noqa: E402
import modeles8d as MD       # noqa: E402

IRCH = S8.IRCH
CARTE_ID = os.environ.get('IM1_CARTE', '10')
SORTIE = SD8.BUILD
S8.SORTIE = os.path.join(SD8.BUILD, 'd_' + CARTE_ID)        # les images des cartes d'essai : un dossier par carte émulée, pour que deux lancements en parallèle (cartes 10 et v2lv) ne se marchent pas dessus
os.makedirs(S8.SORTIE, exist_ok=True)
Bloque = S8.Bloque
CFG = T.CFG
VERSION_D = int(os.environ.get('IRCH_VERSION_ATTENDUE', '0x0F01'), 0)          # 0x0F01 : rapport 30
MODE = {'images': False}
S8.CMD_FONCTION.update({'CD': 53, 'DC': 54, 'MK': 55, 'RD': 56, 'FL': 49, 'RL': 51})
S8.NOM_FONCTION.update({53: 'changer_dossier', 54: 'dossier_courant', 55: 'creer_dossier', 56: 'enlever_dossier'})
HID_ECHAP = T.HID_ECHAP

# les programmes texte sortis du Terminal en phase 2 : ils vont dans /BIN (T21) ; ceux que le contrat nomme « peut-être » viennent ensuite (s'ils existent, ils sont aussi dans /BIN)
BIN_NOMS = ['WC', 'HEAD', 'TAIL', 'GREP', 'HEXDUMP', 'DF', 'CP', 'MV', 'HEURE', 'AIDE']
BIN_OPT = ['MKDIR', 'RMDIR', 'PS', 'KILL', 'MEM', 'UPTIME', 'VERSION', 'CARTE', 'BUREAU', 'LS', 'CAT', 'RM']
PROGS_D = ['ECHO8', 'COMPTE', 'LIT', 'CODE', 'BOUCLE', 'FENETRE', 'CALCUL', 'PRINTF8', 'CWD8', 'FENETR2', 'LIBC8D']
RE_INVITE = r'irchystem( (?:/[^ >/]+)+)?>'
P63 = '/' + '/'.join(['AAAAAAAA'] * 6 + ['BBBBBBBB'])        # 63 caractères, 7 niveaux de noms 8.3 valides
P64 = P63 + '/'                                            # 64 caractères
HELLO_C = '#include "irx.h"\nint main() { printf("salut %d\\n", 6 * 7); return 0; }\n'


def lire(chemin):
    with open(chemin, 'rb') as fh:
        return fh.read()


def texte_base(n, graine=3):
    return MD.remplir_octets(n, graine)


class ImageSeule(Exception):
    """--images : la carte est faite et relue, on s'arrête avant de démarrer l'émulateur."""
    def __init__(self, essai):
        Exception.__init__(self, 'carte faite')
        self.essai = essai


def programmes_bin():
    """{NOM: chemin du .IRX} des programmes de /BIN : les dix de la phase 2 (T21), les « peut-être », et tout ce que build/os/BIN/ contient."""
    apps = CFG['apps']
    out = {}
    for n in BIN_NOMS + BIN_OPT:
        for d in (os.path.join(apps, 'BIN'), apps):
            p = os.path.join(d, n + '.IRX')
            if os.path.exists(p):
                out[n] = p
                break
    d = os.path.join(apps, 'BIN')
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith('.IRX'):
                out.setdefault(f[:-4], os.path.join(d, f))
    return out


def modele_ls(img, chemin, long=False, dossier_barre=True):
    """Ce que `ls [-l] CHEMIN` doit écrire pour le dossier `chemin` de l'Image `img` : dans l'ORDRE DU RÉPERTOIRE (lu en Python), §4.1."""
    c = img.arbre()[chemin][1]
    ent = [(n, d, t) for n, d, cl, t in img.vraies(c)]
    return MT.ls_long(ent, barre=False) if long else MT.ls_court(ent)


class EssaiD(T.EssaiT):
    """Une carte neuve avec le Terminal, API8 étendu (CD DC MK RD ...), les programmes d'essai, les programmes de /BIN (T21), éventuellement CC.IMX, AS.IMX et EDIT.IRX ;
    de quoi taper une commande (l'invite change avec le dossier, T3), lire l'écran, relire la carte avec mes oracles."""

    def __init__(self, nom, noyau, fichiers=(), api8=True, bin=True, edit=False, cc=False, spc=8, size_mb=40, progs=None, demarre_plus=(), aide=True, racine_irx=()):
        term = os.path.join(CFG['apps'], 'TERMINAL.IRX')
        if not os.path.exists(term) and not MODE['images']:
            raise Bloque('TERMINAL.IRX absent de %s (sh os/faire.sh ?)' % CFG['apps'])
        entrees = [('f', 'TERMINAL.IRX', lire(term) if os.path.exists(term) else b'terminal')]
        bk2 = os.path.join(CFG['apps'], 'TERMINAL.BK2')          # sa 2e banque de code (rapport 16)
        if os.path.exists(bk2):
            entrees.append(('f', 'TERMINAL.BK2', lire(bk2)))
        pb = programmes_bin()
        self.bin_noms = sorted(pb) if bin else []
        if bin:
            entrees.append(('d', 'BIN'))
            for n in sorted(pb):
                entrees.append(('f', 'BIN/%s.IRX' % n, lire(pb[n])))
        else:
            for n in sorted(pb):
                entrees.append(('f', '%s.IRX' % n, lire(pb[n])))
        if edit:
            ed = os.path.join(CFG['apps'], 'EDIT.IRX')
            if not os.path.exists(ed) and not MODE['images']:
                raise Bloque('EDIT.IRX absent de %s' % CFG['apps'])
            entrees.append(('f', 'EDIT.IRX', lire(ed) if os.path.exists(ed) else b'edit'))
        for n, d in (('BONJOUR.IRX', P6.GEN),):
            if os.path.exists(os.path.join(d, n)):
                entrees.append(('f', n, lire(os.path.join(d, n))))
        if aide:
            entrees.append(('f', 'AIDE.TXT', T.AIDE_TXT))
        if cc:
            for n, p in (('CC.IMX', os.path.join(IRCH, 'build', 'cc_im1.imx')), ('AS.IMX', os.path.join(IRCH, 'build', 'as_im1.imx'))):
                entrees.append(('f', n, lire(p)))
            for f in sorted(os.listdir(os.path.join(IRCH, 'lib'))):               # IRX.H, LIBC.H, IRX0.S... restent à la RACINE (§6.5)
                p = os.path.join(IRCH, 'lib', f)
                if os.path.isfile(p):
                    entrees.append(('f', f.upper(), lire(p)))
        for n in racine_irx:
            entrees.append(('f', n, lire(os.path.join(P8.GEN, n))))
        entrees += list(fichiers)
        demarre = (['Api=API8.IRX'] if api8 else []) + list(demarre_plus) + ['Terminal=TERMINAL.IRX']
        S8.Essai8.__init__(self, nom, noyau, extra=entrees, spc=spc, size_mb=size_mb, demarre=tuple(demarre), progs=list(PROGS_D if progs is None else progs))
        self.api8, self.api6 = api8, False
        self.pilotes = int(api8)
        self.x0, self.y0 = 40 + 24 * self.pilotes + 5, 40 + 24 * self.pilotes + 22
        self.sorties_uart_vues = 0
        self.p4 = []
        self.racine = None
        self.fsr_ko = []
        self.fsr_n = 0
        self.vus = set()

    # ---------------------------------------------------------------- démarrage et notes
    def note1(self, cle, texte):
        if cle not in self.vus:
            self.vus.add(cle)
            self.note(texte)

    def boot_t(self, attente=60):
        if MODE['images']:
            raise ImageSeule(self)
        T.EssaiT.boot_t(self, attente)
        if self.api8:
            for n in range(53, 57):
                t = self.q('RM %d' % (0x1040 + n))
                self.table[n] = int(t[1], 16) if t else 0
            absentes = [n for n in range(53, 57) if not self.table.get(n)]
            if absentes:
                self.note('fonctions absentes de la table (entrée = 0, jamais appelées) : %s' % absentes)
            self.racine = self.lire_fs_root()
            g = SD8.geometrie(self.img)
            attendu = sorted([g['racine'] & 0xFFFF, g['racine'] >> 16])
            self.ok('FS_ROOT au départ = la racine de la carte (minfo : cluster %d), lu par API8 (0x7EA9, 2 mots)' % g['racine'], self.racine is not None and sorted(self.racine) == attendu,
                    'lu %s, attendu %s (dans un ordre ou l\'autre)' % (self.racine, attendu))
        return True

    # ---------------------------------------------------------------- l'écran : l'invite change avec le dossier (T3)
    def _invite(self, lignes, cur):
        if not cur:
            return False
        l = lignes[cur[0]]
        return bool(re.fullmatch(RE_INVITE, l)) and cur[1] == len(l) + 1

    @staticmethod
    def sortie_de(lignes, cur, cmd):
        if not cur or cmd is None:
            return []
        fin = cur[0] if re.fullmatch(RE_INVITE, lignes[cur[0]]) else cur[0] + 1
        motif = re.compile(RE_INVITE + ' ' + re.escape(cmd))
        deb = max((i for i, l in enumerate(lignes[:fin]) if motif.fullmatch(l)), default=None)
        return lignes[deb + 1:fin] if deb is not None else []

    def invite_ecran(self):
        l, c, a = self.lt()
        return l[c[0]] if c else None

    def pwd(self):
        r = self.cmd('pwd')
        return r.sortie

    def liste(self, dossier=''):
        """mdir du dossier ; [] si le dossier n'existe pas (le banc juge, il ne plante pas)."""
        try:
            return SD8.mdir(self.banc.carte_finale(), dossier)
        except RuntimeError:
            return []

    def fichier(self, nom):
        try:
            return SD8.mtype(self.banc.carte_finale(), nom)
        except RuntimeError:
            return None

    # ---------------------------------------------------------------- la carte relue avec MES oracles
    def image(self):
        """(chemin de l'image finale, Image lue en Python)."""
        ch = self.banc.carte_finale()
        return ch, MD.Image(ch)

    def sain(self, titre):
        """Le §8 : fsck.fat -n propre ; « . » et « .. » justes ; deux FAT égales ; aucun cluster perdu ; FSInfo juste ou 0xFFFFFFFF. Rend l'Image."""
        ch = self.banc.carte_finale()
        img = MD.Image(ch)
        rc, txt = SD8.fsck(ch)
        self.ok('%s : fsck.fat -n propre' % titre, rc == 0, 'code %d : %s' % (rc, ' | '.join(l for l in txt.split('\n') if l.strip())[:400]))
        f = MD.verifier_points(img)
        self.ok('%s : « . » et « .. » justes dans chaque dossier (lecture directe de l\'image)' % titre, not f, ' ; '.join(f)[:400])
        f = MD.verifier_chaines(img)
        self.ok('%s : deux FAT égales, chaînes sans croisement ni boucle, tailles justes, aucun cluster perdu' % titre, not f, ' ; '.join(f)[:400])
        bon, d = SD8.fsinfo_juste(ch)
        self.ok('%s : FSInfo vaut 0xFFFFFFFF ou le vrai nombre de clusters libres' % titre, bon, d)
        return img

    def base_plat(self):
        """Ce que la carte contenait au départ (TERMINAL, /BIN, programmes d'essai...), lu avec MES oracles sur l'image d'origine."""
        if getattr(self, '_base', None) is None:
            self._base = MD.plat_image(MD.Image(self.img))
        return self._base

    def arbre_egal(self, titre, attendu, retirer=()):
        """L'arbre de la carte (MD.plat_image) = le contenu de départ + `attendu` {chemin: 'd' | taille} - `retirer` : rien d'autre, rien de manquant."""
        ch, img = self.image()
        got = MD.plat_image(img)
        att = dict(self.base_plat())
        for k in retirer:
            att.pop(k, None)
        att.update(attendu)
        attendu = att
        d = ''
        if got != attendu:
            m = sorted(set(attendu) - set(got))
            p = sorted(set(got) - set(attendu))
            c = sorted(k for k in set(got) & set(attendu) if got[k] != attendu[k])
            d = 'manque %s ; en trop %s ; différent %s' % (m[:6], p[:6], [(k, got[k], attendu[k]) for k in c[:4]])
        self.ok(titre, got == attendu, d)
        return img

    def contenu(self, chemin):
        """Les octets du fichier `chemin` lus par MA lecture de l'image (chaîne de clusters), pas par mtools ; None s'il n'existe pas."""
        return self.image()[1].contenu(chemin)

    # ---------------------------------------------------------------- API8 : les fonctions 53 à 56 et les chemins
    def rc(self, ligne, tag=None, idx=0, max_images=300):
        t = self.q(ligne, tag=tag, max_images=max_images)
        return int(t[idx]) if t else None

    def cd(self, p):
        return self.rc('CD ' + (p if p else '-'), 'CD')

    def mk(self, p):
        return self.rc('MK ' + (p if p else '-'), 'MK')

    def rd(self, p):
        return self.rc('RD ' + (p if p else '-'), 'RD')

    def rl(self, a, b):
        return self.rc('RL %s %s' % (a, b), 'RL')

    def dc(self, mx=98):
        """(rendu, chaîne, octet à mx-1, octet à mx) de dossier_courant(d, mx) ; None sans réponse."""
        t = self.q('DC %d' % mx)
        if not t:
            return None
        return int(t[0]), (bytes.fromhex(t[1]).decode('latin-1') if t[1] != '-' else ''), int(t[2]), int(t[3])

    def cwd_api(self):
        r = self.dc()
        return r[1] if r else None

    def ls(self, chemin=''):
        """[(nom, taille 32 bits, attributs)] jusqu'à la fin, et le code de fin : (liste, code) ; None sans réponse."""
        m = self.qm('LS ' + (chemin or '-'), max_images=3000)
        if m is None:
            return None
        out, fin = [], None
        for x in m:
            if x[1] == 'LS':
                out.append((x[3], (int(x[4], 16) << 16) | int(x[5], 16), int(x[6], 16)))
            elif x[1] == 'LSFIN':
                fin = int(x[3])
        return out, fin

    def fl(self, op, chemin):
        t = self.q('FL %d %s' % (op, chemin if chemin else '-'), tag='FL')
        return (int(t[0]), [int(x, 16) for x in t[1:4]]) if t else None

    def lire_fs_root(self):
        a, b = self.q('RM 32425'), self.q('RM 32426')
        return (int(a[1], 16), int(b[1], 16)) if a and b else None

    def racine_ok(self, apres):
        """FS_ROOT = la racine, après l'appel `apres` (§8) : un échec est gardé, un seul cas par scénario le dit (cloture_racine)."""
        v = self.lire_fs_root()
        self.fsr_n += 1
        if v is None or self.racine is None or v != self.racine:
            self.fsr_ko.append('%s : FS_ROOT = %s (racine : %s)' % (apres, v, self.racine))
        return v == self.racine

    def lq(self, ligne, tag=None, max_images=3000):
        """Une opération de la libc DES .IRX (ouvrir, creer, ecrire, fermer, supprimer) : le pilote LIBC8D (compilé avec lib/irx.h) est lancé par API8 (lancer_avec, sans lien) et hérite de SON dossier
        courant ; il lit sa commande dans ses arguments, écrit « @LIBC8D TAG valeurs » puis « @LIBC8D FIN ». Rend les valeurs après TAG (liste de mots), ou None (self.raison dit pourquoi)."""
        tag = tag or ligne.split()[0]
        debut = len(self.banc.messages())
        if len(ligne) > 63:
            self.raison = 'ligne de plus de 63 caractères : %r' % ligne
            return None
        p = self.q('LB 0 LIBC8D.IRX ' + ligne, 'LB')
        if p is None or int(p[0]) < 0:
            self.raison = 'LIBC8D.IRX non lancé : lancer_avec a rendu %r (%s)' % (p, self.raison)
            return None
        for _ in range(max_images):
            m = [x for x in self.banc.messages()[debut:] if x and x[0] == 'LIBC8D']
            if m and m[-1][1:2] == ['FIN']:
                for x in m:
                    if x[1] == tag:
                        self.raison = ''
                        return x[2:]
                self.raison = 'pas de ligne « %s » : %s' % (tag, m[:3])
                return None
            self.banc.images(1)
        self.raison = 'LIBC8D n\'a pas fini en %d images : %s' % (max_images, [x for x in self.banc.messages()[debut:] if x and x[0] == 'LIBC8D'][-3:])
        return None

    def lrc(self, ligne, tag=None, idx=0, max_images=3000):
        t = self.lq(ligne, tag, max_images)
        return int(t[idx]) if t else None

    def lappel(self, ligne, tag=None, idx=0, max_images=3000):
        """Comme appel(), par la libc des .IRX (LIBC8D)."""
        r = self.lrc(ligne, tag, idx, max_images)
        self.racine_ok(ligne[:40])
        return r

    def appel(self, ligne, tag=None, idx=0, max_images=300):
        """Un appel du noyau par API8, puis FS_ROOT relu : rend le code."""
        r = self.rc(ligne, tag, idx, max_images)
        self.racine_ok(ligne[:40])
        return r

    def cloture_racine(self, titre):
        self.ok('%s : FS_ROOT = la racine après chacun des %d appels du noyau' % (titre, self.fsr_n), not self.fsr_ko and self.fsr_n > 0, ' ; '.join(self.fsr_ko[:4]))
        self.fsr_ko, self.fsr_n = [], 0

    # ---------------------------------------------------------------- le menu du fond (T21)
    def menu_fond(self, noms, x=1000, y=250):
        """Clic droit sur le fond en (x, y) : rend {nom: ligne trouvée ?} pour chaque nom de `noms` plus « Quitter Irchystem » (clé 'Quitter Irchystem'), puis Échap ferme le menu.
        None si le menu ne s'ouvre pas."""
        self.vers(x, y)
        self.banc.images(2)
        self.banc.clic(2)
        self.banc.images(10)
        img = self.banc.ecran565()
        reg = img[y:min(y + 400, img.shape[0]), x:min(x + 220, img.shape[1])]
        q = E.trouver_texte(reg, 'Quitter Irchystem')
        res = None
        if q:
            qx, qy = q[0]
            res = {'Quitter Irchystem': True}
            haut = max(qy - 18 * 24, 0)
            menu = reg[haut:qy + 16, :]                     # tout le menu, au-dessus de « Quitter » compris (lignes de 18 points, vues sur la capture)
            for nom in noms:
                trouve = bool(E.trouver_texte(menu, nom))
                res[nom] = trouve
        self.banc.touche(HID_ECHAP)
        self.banc.images(6)
        return res

    def clic_quitter(self, x=1000, y=250):
        """Ouvre le menu du fond et clique « Quitter Irchystem » ; rend True si la ligne a été trouvée et cliquée."""
        self.vers(x, y)
        self.banc.images(2)
        self.banc.clic(2)
        self.banc.images(10)
        img = self.banc.ecran565()
        reg = img[y:min(y + 400, img.shape[0]), x:min(x + 220, img.shape[1])]
        q = E.trouver_texte(reg, 'Quitter Irchystem')
        if not q:
            return False
        self.clic(x + q[0][0] + 30, y + q[0][1] + 8)
        return True

    def uart_depuis(self, k):
        return self.banc.uart()[k:]


def fait(e):
    """Fin d'un scénario : rend e."""
    return e


def arbre_de(plat_ajouts, base=None):
    d = dict(base or {})
    d.update(plat_ajouts)
    return d


# ======================================================================================================
#  S88a : cd, pwd, mkdir, l'invite, les erreurs
# ======================================================================================================
def S88a_cd_pwd_mkdir(noyau):
    """S88a : mkdir A, cd A, pwd, mkdir B, cd B, cd .., cd /, cd A/B/../B/. ; cd FICHIER (−3), cd ABSENT (−1) ; l'invite (T3) ; erreurs de mkdir ; « . » et « .. » justes ; fsck."""
    e = EssaiD('S88a', noyau, fichiers=[('f', 'FICHIER.TXT', b'un fichier\n')], api8=False)
    e.boot_t()
    e.egal('pwd à la racine : « / », code 0', (e.pwd(), e.code()), (['/'], 0))
    e.egal('l\'invite à la racine : « irchystem> »', e.invite_ecran(), 'irchystem>')
    e.essai('mkdir A : rien n\'est écrit', 'mkdir A', [], code=0)
    e.egal('...mdir : le dossier A existe', ('A', True, 0) in e.liste(), True)
    e.essai('cd A : rien n\'est écrit', 'cd A', [], code=0)
    e.egal('l\'invite dans /A : « irchystem /A> » (T3)', e.invite_ecran(), 'irchystem /A>')
    e.egal('pwd : « /A »', e.pwd(), ['/A'])
    e.essai('mkdir B (dans /A) : rien n\'est écrit', 'mkdir B', [], code=0)
    e.egal('...mdir : B est dans A, pas à la racine', (('B', True, 0) in e.liste('A'), ('B', True, 0) in e.liste()), (True, False))
    e.cmd('cd B')
    e.egal('cd B : pwd = « /A/B », invite « irchystem /A/B> »', (e.pwd(), e.invite_ecran()), (['/A/B'], 'irchystem /A/B>'))
    e.cmd('cd ..')
    e.egal('cd .. : pwd = « /A »', e.pwd(), ['/A'])
    e.cmd('cd /')
    e.egal('cd / : pwd = « / », invite « irchystem> »', (e.pwd(), e.invite_ecran()), (['/'], 'irchystem>'))
    e.cmd('cd A/B/../B/.')
    e.egal('cd A/B/../B/. (§8) : pwd = « /A/B » (la forme propre, sans « . » ni « .. », §6.2)', e.pwd(), ['/A/B'])
    e.cmd('cd')
    e.egal('cd sans argument : la racine (§4.4)', (e.pwd(), e.invite_ecran()), (['/'], 'irchystem>'))
    e.cmd('cd a/b')
    e.egal('cd a/b (minuscules) : majuscules et minuscules confondues, pwd = « /A/B » en majuscules', e.pwd(), ['/A/B'])
    e.cmd('cd ../..')
    e.egal('cd ../.. depuis /A/B : la racine', e.pwd(), ['/'])
    e.cmd('cd ..')
    e.egal('cd .. à la racine : on reste à la racine (§6.2)', (e.pwd(), e.code()), (['/'], 0))
    e.cmd('cd /A/')
    e.egal('cd /A/ (« / » à la fin permis pour un dossier) : /A', e.pwd(), ['/A'])
    e.cmd('cd //A///B')
    e.egal('cd //A///B (plusieurs « / » de suite comptent pour un) : /A/B', e.pwd(), ['/A/B'])
    e.cmd('cd /')
    # erreurs
    r = e.cmd('cd FICHIER.TXT')
    e.egal('cd FICHIER.TXT : « FICHIER.TXT : ce n\'est pas un dossier » (−3), code 1', (r.sortie, e.code()), (['FICHIER.TXT : ce n\'est pas un dossier'], 1))
    e.egal('...on est resté à la racine', e.pwd(), ['/'])
    r = e.cmd('cd ABSENT')
    e.egal('cd ABSENT : « ABSENT : dossier introuvable » (−1), code 1', (r.sortie, e.code()), (['ABSENT : dossier introuvable'], 1))
    r = e.cmd('cd A/ABSENT/B')
    e.ok('cd A/ABSENT/B : un message « … : dossier introuvable » (le NOM est le chemin ou son morceau : ambigu), code 1',
         len(r.sortie) == 1 and re.fullmatch(r'(A/ABSENT/B|ABSENT|A/ABSENT) : (dossier|fichier) introuvable', r.sortie[0]) is not None and e.code() == 1, 'obtenu %s' % r.sortie)
    r = e.cmd('cd TROPLONGNOM')
    e.egal('cd TROPLONGNOM : « TROPLONGNOM : nom invalide » (−6)', r.sortie, ['TROPLONGNOM : nom invalide'])
    r = e.cmd('cd A B')
    e.egal('cd A B : « cd : trop d\'arguments », code 2 (§3.9)', (r.sortie, e.code()), (['cd : trop d\'arguments'], 2))
    r = e.cmd('mkdir A')
    e.egal('mkdir A (existe) : « A : existe déjà » (−4), code 1', (r.sortie, e.code()), (['A : existe déjà'], 1))
    r = e.cmd('mkdir FICHIER.TXT')
    e.egal('mkdir FICHIER.TXT (un fichier de ce nom) : « FICHIER.TXT : existe déjà », code 1', (r.sortie, e.code()), (['FICHIER.TXT : existe déjà'], 1))
    r = e.cmd('mkdir TROPLONGNOM')
    e.egal('mkdir TROPLONGNOM : « TROPLONGNOM : nom invalide » (−6), code 1', (r.sortie, e.code()), (['TROPLONGNOM : nom invalide'], 1))
    r = e.cmd('mkdir X/Y')
    e.ok('mkdir X/Y (le parent X n\'existe pas, §4.4 : « le dossier parent doit exister ») : « … : dossier introuvable », code 1 [le NOM est X/Y ou X : ambigu]',
         len(r.sortie) == 1 and re.fullmatch(r'(X/Y|X) : (dossier|fichier) introuvable', r.sortie[0]) is not None and e.code() == 1, 'obtenu %s' % r.sortie)
    e.ok('...X n\'a pas été créé', ('X', True, 0) not in e.liste(), '%s' % e.liste())
    r = e.cmd('mkdir')
    e.ok('mkdir sans argument : « mkdir : il manque un argument » ou « … le nom du fichier » [ambigu], code 2',
         r.sortie in (['mkdir : il manque un argument'], ['mkdir : il manque le nom du fichier']) and e.code() == 2, 'obtenu %s' % r.sortie)
    r = e.cmd('mkdir C D')
    e.egal('mkdir C D (« un seul dossier à la fois ») : « mkdir : trop d\'arguments », code 2', (r.sortie, e.code()), (['mkdir : trop d\'arguments'], 2))
    e.ok('...ni C ni D n\'existent', not {'C', 'D'} & set(e.noms()), '%s' % e.noms())
    e.cmd('mkdir proj')
    e.cmd('cd proj')
    e.egal('mkdir proj (minuscules) : le dossier s\'appelle PROJ, l\'invite « irchystem /PROJ> »', (('PROJ', True, 0) in e.liste(), e.invite_ecran()), (True, 'irchystem /PROJ>'))
    e.cmd('cd /')
    e.cmd('rmdir proj')
    # T3 : la place pour taper : /A/B/C/D → 52 caractères
    for d in ('C', 'D'):
        e.cmd('cd /A/B' if d == 'C' else 'cd C')
        e.cmd('mkdir ' + d)
    e.cmd('cd /A/B/C')
    e.cmd('cd D')
    e.egal('cd /A/B/C/D : l\'invite « irchystem /A/B/C/D> » (T3)', e.invite_ecran(), 'irchystem /A/B/C/D>')
    mx = MD.longueur_ligne_permise('/A/B/C/D')
    e.egal('(calcul §3.1 : 72 − 20 = 52 caractères dans /A/B/C/D)', mx, 52)
    ligne = 'echo ' + 'x' * (60 - 5)
    e.taper_t(ligne)
    e.entree_t()
    r = e.attendre_invite(300, ligne[:mx])                 # l'écran montre la ligne COUPÉE à 52 caractères
    e.egal('une ligne de 60 caractères tapée dans /A/B/C/D : on n\'en tape que 52 au plus (T3), echo écrit donc 47 « x »', r.sortie, ['x' * (mx - 5)])
    # tout est sain
    e.cmd('cd /')
    e.arbre_egal('la carte : FICHIER.TXT, A, A/B, A/B/C, A/B/C/D, rien d\'autre (mdir -/)', {'/FICHIER.TXT': 11, '/A': 'd', '/A/B': 'd', '/A/B/C': 'd', '/A/B/C/D': 'd'})
    e.sain('S88a')
    return e


# ======================================================================================================
#  S88b : rmdir, mv, cp, rm avec des chemins
# ======================================================================================================
def S88b_rmdir_mv_cp(noyau):
    """S88b : rmdir (pas vide, fichier, /, occupé), mv d'un dossier dans un autre et dans lui-même (−10), cp /A/X.C /B/, cp sur le même fichier par un autre chemin, rm d'un dossier ; « . » et « .. » après chaque déplacement."""
    grand = T.donnees(70001, 5)
    texte = texte_base(1000, 8)
    fich = [('d', 'A'), ('f', 'A/X.C', grand), ('d', 'B'), ('d', 'J'), ('f', 'J/Y.TXT', b'y\n'), ('d', 'E'), ('d', 'E2'), ('d', 'E2/F'), ('d', 'B3'), ('f', 'F.TXT', texte), ('f', 'B/Y.C', b'ancien Y.C\n')]
    e = EssaiD('S88b', noyau, fichiers=fich, api8=False)
    e.boot_t()
    r = e.cmd('rmdir J')
    e.egal('rmdir J (il y a un fichier dedans) : « J : dossier pas vide », code 1', (r.sortie, e.code()), (['J : dossier pas vide'], 1))
    r = e.cmd('rmdir ABSENT')
    e.ok('rmdir ABSENT : « ABSENT : dossier introuvable » (ou « fichier introuvable »), code 1', r.sortie in (['ABSENT : dossier introuvable'], ['ABSENT : fichier introuvable']) and e.code() == 1, 'obtenu %s' % r.sortie)
    r = e.cmd('rmdir F.TXT')
    e.egal('rmdir F.TXT (un fichier) : « F.TXT : ce n\'est pas un dossier », code 1', (r.sortie, e.code()), (['F.TXT : ce n\'est pas un dossier'], 1))
    r = e.cmd('rmdir /')
    e.ok('rmdir / : un message qui contient « impossible » (−10), code 1', len(r.sortie) == 1 and 'impossible' in r.sortie[0] and e.code() == 1, 'obtenu %s' % r.sortie)
    e.essai('rmdir E : un dossier vide, rien n\'est écrit', 'rmdir E', [], code=0)
    e.egal('...E n\'existe plus (mdir)', ('E', True, 0) in e.liste(), False)
    # occupé : le Terminal est un programme dont le dossier courant est E2/F
    e.cmd('cd E2/F')
    r = e.cmd('rmdir /E2/F')
    e.egal('dans /E2/F : rmdir /E2/F (le dossier courant du Terminal) : « /E2/F : occupé » (−9), code 1', (r.sortie, e.code()), (['/E2/F : occupé'], 1))
    r = e.cmd('rmdir .')
    e.ok('rmdir . (le dossier courant) : refusé aussi (« occupé » ou « impossible »), code 1', len(r.sortie) == 1 and re.search(r'occupé|impossible|invalide', r.sortie[0]) is not None and e.code() == 1, 'obtenu %s' % r.sortie)
    r = e.cmd('rmdir /E2')
    e.ok('rmdir /E2 (il contient F, le dossier courant) : « dossier pas vide » ou « occupé » [ambigu : −5 ou −9], code 1',
         len(r.sortie) == 1 and re.fullmatch(r'/E2 : (dossier pas vide|occupé)', r.sortie[0]) is not None and e.code() == 1, 'obtenu %s' % r.sortie)
    e.cmd('cd /')
    e.essai('...hors de F : rmdir E2/F réussit', 'rmdir E2/F', [], code=0)
    e.essai('...puis rmdir E2', 'rmdir E2', [], code=0)
    # mv de dossiers
    e.essai('mv A B3 : un dossier dans un autre (B3 existe : A va dedans), rien n\'est écrit', 'mv A B3', [], code=0)
    ch, img = e.image()
    e.ok('...mdir : /B3/A/X.C existe, /A n\'existe plus', '/B3/A/X.C' in img.arbre() and '/A' not in img.arbre(), '%s' % sorted(img.arbre()))
    e.egal('...X.C est intact (70 001 octets avec CR et octets nuls, lus par ma lecture des clusters)', img.contenu('/B3/A/X.C'), grand)
    f = MD.verifier_points(img)
    e.ok('...« .. » de /B3/A est le cluster de B3 et « . » de A est A (A a changé de parent)', not f, ' ; '.join(f))
    e.essai('mv /B3/A / : le dossier revient à la racine (le dossier de destination existe : /)', 'mv /B3/A /', [], code=0)
    ch, img = e.image()
    e.ok('...mdir : /A/X.C existe de nouveau, B3 est vide', '/A/X.C' in img.arbre() and '/B3/A' not in img.arbre(), '%s' % sorted(img.arbre()))
    e.ok('...« .. » de /A vaut 0 (le parent est la racine, §6.4)', not MD.verifier_points(img), ' ; '.join(MD.verifier_points(img)))
    e.essai('mv A A2 : renommer un dossier, rien n\'est écrit', 'mv A A2', [], code=0)
    r = e.cmd('mv A2 A2/SOUS')
    e.ok('mv A2 A2/SOUS (un dossier dans lui-même) : « … impossible » (−10), code 1', len(r.sortie) == 1 and 'impossible' in r.sortie[0] and e.code() == 1, 'obtenu %s' % r.sortie)
    r = e.cmd('mv A2 A2')
    e.ok('mv A2 A2 (le dossier sur lui-même) : « … impossible » ou « existe déjà » (le contrat : renommer(dossier, lui-même) = −10), code 1 ou 0 selon le Terminal [ambigu]',
         e.code() in (0, 1) and (not r.sortie or re.search(r'impossible|existe déjà|même', r.sortie[0]) is not None), 'obtenu %s' % r.sortie)
    e.cmd('mv A2 /B3/')
    e.arbre_egal('mv A2 /B3/ : le dossier A2 (avec son X.C) est dans B3', {'/B3': 'd', '/B3/A2': 'd', '/B3/A2/X.C': 70001, '/B': 'd', '/B/Y.C': 11, '/J': 'd', '/J/Y.TXT': 2, '/F.TXT': 1000}, retirer=('/A', '/A/X.C', '/E', '/E2', '/E2/F'))
    e.sain('S88b, après les déplacements de dossiers')
    # cp
    e.essai('cp /B3/A2/X.C /B/ : un fichier de 70 001 octets vers un dossier (/B/X.C), rien n\'est écrit', 'cp /B3/A2/X.C /B/', [], code=0, max_images=3000)
    e.egal('...B/X.C = X.C octet pour octet (CR et octets nuls compris), lu par ma lecture des clusters', e.contenu('/B/X.C'), grand)
    e.cmd('cp B3/A2/X.C B/COPIE.C', max_images=3000)
    e.egal('cp B3/A2/X.C B/COPIE.C (nouveau nom, chemin relatif) : mêmes octets', e.contenu('/B/COPIE.C'), grand)
    e.cmd('cp F.TXT /B/Y.C')
    e.egal('cp F.TXT /B/Y.C : le fichier qui existe est REMPLACÉ (T13) : 1 000 octets', e.contenu('/B/Y.C'), texte)
    r = e.cmd('cp /B3/A2/X.C ./B3/A2/X.C')
    e.ok('cp /B3/A2/X.C ./B3/A2/X.C (le même fichier par deux chemins) : « … sont le même fichier », code 1 ; la source n\'est PAS effacée (cp ne coupe pas le fichier avant de le lire)',
         len(r.sortie) == 1 and 'même fichier' in r.sortie[0] and e.code() == 1 and e.contenu('/B3/A2/X.C') == grand, 'obtenu %s ; X.C : %s octets' % (r.sortie, len(e.contenu('/B3/A2/X.C') or b'')))
    r = e.cmd('cp B3 B/Z')
    e.egal('cp B3 B/Z (la source est un dossier) : « B3 : c\'est un dossier », code 1', (r.sortie, e.code()), (['B3 : c\'est un dossier'], 1))
    r = e.cmd('cp F.TXT ABSENT/Z.TXT')
    e.ok('cp F.TXT ABSENT/Z.TXT (le dossier de destination n\'existe pas) : un message « introuvable », code 1', len(r.sortie) == 1 and 'introuvable' in r.sortie[0] and e.code() == 1, 'obtenu %s' % r.sortie)
    # mv de fichiers
    e.cmd('mv /B/COPIE.C /J/')
    e.egal('mv /B/COPIE.C /J/ : le fichier change de dossier, rien n\'est recopié', (e.contenu('/J/COPIE.C'), e.contenu('/B/COPIE.C')), (grand, None))
    e.cmd('mv /J/COPIE.C /B/Y.C')
    e.egal('mv /J/COPIE.C /B/Y.C : remplace Y.C (T13)', (e.contenu('/B/Y.C'), e.contenu('/J/COPIE.C')), (grand, None))
    e.cmd('rm /B/Y.C /J/Y.TXT')
    e.egal('rm /B/Y.C /J/Y.TXT : les deux fichiers de dossiers différents sont effacés', (e.contenu('/B/Y.C'), e.contenu('/J/Y.TXT')), (None, None))
    r = e.cmd('rm B3')
    e.egal('rm B3 (un dossier) : « B3 : c\'est un dossier », code 1 (il faut rmdir)', (r.sortie, e.code()), (['B3 : c\'est un dossier'], 1))
    r = e.cmd('rmdir B3')
    e.egal('rmdir B3 (il contient A2) : « B3 : dossier pas vide »', r.sortie, ['B3 : dossier pas vide'])
    e.sain('S88b')
    return e


# ======================================================================================================
#  S88c : cc dans un dossier
# ======================================================================================================
def S88c_cc_dossier(noyau):
    """S88c : cd /P puis cc x.c : X.S et X.IRX dans /P, IRX.H pris à la racine ; cc /P/Y.C depuis la racine ; lancer x depuis /P, p/x et /P/Y depuis la racine ; cc > LOG.TXT dans /P."""
    e = EssaiD('S88c', noyau, cc=True, api8=False, fichiers=[('d', 'P'), ('f', 'P/X.C', HELLO_C.encode()), ('f', 'P/Y.C', HELLO_C.replace('salut', 'coucou').encode()), ('f', 'Z.C', HELLO_C.replace('salut', 'racine').encode())])
    e.boot_t()
    e.cmd('cd /P')
    r = e.cmd('cc x.c', max_images=9000, lignes=18)
    e.egal('cd /P puis cc x.c : code 0', e.code(), 0)
    e.note('sortie de « cc x.c » dans /P : %s' % r.sortie[:6])
    ch, img = e.image()
    a = img.arbre()
    e.ok('...X.S et X.IRX sont dans /P (mdir)', '/P/X.S' in a and '/P/X.IRX' in a, '%s' % sorted(a))
    e.ok('...rien n\'est écrit à la racine : ni X.S, ni X.IRX (IRX.H, IRX0.S sont pris à la racine, mais NOM.S et NOM.IRX sont rangés à côté de NOM.C)', '/X.S' not in a and '/X.IRX' not in a, '%s' % sorted(k for k in a if k.count('/') == 1))
    e.egal('...pwd est toujours /P (cc ne change pas le dossier du Terminal)', e.pwd(), ['/P'])
    e.egal('...l\'invite est toujours « irchystem /P> »', e.invite_ecran(), 'irchystem /P>')
    oracle = oracle_irx('X.C', HELLO_C)
    if oracle:
        e.egal('...X.IRX = le résultat de cc.mac et as.mac du Mac (octet pour octet)', img.contenu('/P/X.IRX'), oracle)
    r = e.cmd('x', max_images=900)
    e.egal('x (lancé depuis /P : le X.IRX du dossier courant, §2.2) : « salut 42 »', r.sortie, ['salut 42'])
    e.egal('...code 0', e.code(), 0)
    e.cmd('cc y.c > LOG.TXT', max_images=9000)
    e.egal('cc y.c > LOG.TXT dans /P : LOG.TXT est dans /P (pas à la racine)', (('LOG.TXT', False) in [(n, d) for n, d, t in e.liste('P')], 'LOG.TXT' in e.noms()), (True, False))
    e.egal('...et /P/Y.IRX est fait', 'Y.IRX' in e.noms('P'), True)
    # depuis la racine
    e.cmd('cd /')
    e.cmd('rm /P/Y.S')
    e.cmd('rm /P/Y.IRX')
    r = e.cmd('cc /P/Y.C', max_images=9000, lignes=18)
    e.egal('cd / puis cc /P/Y.C : code 0', e.code(), 0)
    ch, img = e.image()
    a = img.arbre()
    e.ok('...Y.S et Y.IRX sont dans /P (à côté de Y.C), pas à la racine', '/P/Y.S' in a and '/P/Y.IRX' in a and '/Y.S' not in a and '/Y.IRX' not in a, '%s' % sorted(a))
    e.egal('...le Terminal est revenu à la racine : pwd = « / » (§6.5 : « il va dans CHEMIN, lance l\'outil, puis revient »)', e.pwd(), ['/'])
    r = e.cmd('p/y', max_images=900)
    e.egal('p/y depuis la racine : lance /P/Y.IRX (« Lancer p/x depuis la racine », §8) : « coucou 42 »', r.sortie, ['coucou 42'])
    r = e.cmd('/p/y', max_images=900)
    e.egal('/p/y (chemin absolu) : « coucou 42 »', r.sortie, ['coucou 42'])
    r = e.cmd('p/y.irx', max_images=900)
    e.egal('p/y.irx (avec l\'extension) : « coucou 42 »', r.sortie, ['coucou 42'])
    r = e.cmd('y', max_images=300)
    e.egal('y depuis la racine (Y.IRX est dans /P, pas à la racine ni dans /BIN) : « y : commande inconnue », code 127', (r.sortie, e.code()), (['y : commande inconnue'], 127))
    r = e.cmd('cc z.c', max_images=9000, lignes=18)
    e.egal('cc z.c à la racine (rien n\'a changé pour un fichier de la racine) : code 0', e.code(), 0)
    e.ok('...Z.S et Z.IRX sont à la racine', {'Z.S', 'Z.IRX'} <= set(e.noms()), '%s' % e.noms())
    r = e.cmd('cc P/ABSENT.C', max_images=3000)
    e.ok('cc P/ABSENT.C : un message, code différent de 0', len(r.sortie) >= 1 and e.code() not in (0, None), 'obtenu %s' % r.sortie)
    e.egal('...le Terminal est resté à la racine', e.pwd(), ['/'])
    r = e.cmd('cc A/B/C/D/E/F.C', max_images=600)
    e.ok('cc d\'un chemin dont les dossiers n\'existent pas : un message, code différent de 0, pas de plantage', len(r.sortie) >= 1 and e.code() not in (0, None), 'obtenu %s' % r.sortie)
    e.egal('...pwd = « / »', e.pwd(), ['/'])
    e.sain('S88c')
    return e


def oracle_irx(nom, texte):
    """Les octets de NOM.IRX faits par cc.mac et as.mac du Mac, dans un dossier à part (les mêmes lignes que le Terminal : -t 0xC000 -d 0xA000 -s IRX0.S) ; None si indisponible."""
    import shutil
    import subprocess
    d = tempfile.mkdtemp(prefix='o8d_')
    try:
        for f in os.listdir(os.path.join(IRCH, 'lib')):
            p = os.path.join(IRCH, 'lib', f)
            if os.path.isfile(p):
                shutil.copy(p, os.path.join(d, f.upper()))
        base = nom.rsplit('.', 1)[0]
        with open(os.path.join(d, nom), 'w', encoding='latin-1', newline='') as fh:
            fh.write(texte)
        r = subprocess.run([os.path.join(IRCH, 'build', 'cc.mac'), '-t', '0xC000', '-d', '0xA000', '-s', 'IRX0.S', nom], capture_output=True, text=True, cwd=d)
        if r.returncode:
            return None
        s = base + '.S' if os.path.exists(os.path.join(d, base + '.S')) else base + '.s'
        r = subprocess.run([os.path.join(IRCH, 'build', 'as.mac'), s, base + '.IRX'], capture_output=True, text=True, cwd=d)
        return lire(os.path.join(d, base + '.IRX')) if r.returncode == 0 else None
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ======================================================================================================
#  S88d : /BIN (T21)
# ======================================================================================================
def S88d_bin_t21(noyau):
    """S88d : T21 : les programmes texte sont dans /BIN ; recherche d'un nom sans « / » : le dossier courant, puis /BIN, puis la racine ; un programme de la racine se lance depuis /P ;
    un X.IRX du dossier courant passe avant /BIN ; le menu du fond ne montre plus les programmes de /BIN."""
    A = b'alpha beta\ngamma\ndelta epsilon zeta\n'
    B = b'un\ndeux\ntrois\nquatre\n'
    e = EssaiD('S88d', noyau, api8=False, bin=True, fichiers=[('d', 'P'), ('d', 'Q'), ('f', 'P/ECHO8.IRX', lire(os.path.join(P8.GEN, 'CODE.IRX'))), ('f', 'P/WC.IRX', lire(os.path.join(P8.GEN, 'ECHO8.IRX'))),
                                                           ('f', 'A.TXT', A), ('f', 'Q/B.TXT', B), ('f', 'SMALL.TXT', b'petit\n')])
    # /BIN/ECHO8.IRX = COMPTE : on l'ajoute APRÈS la création de la carte, avec mtools (EssaiD range les programmes de BIN_NOMS)
    SD8._mt('mcopy', '-i', e.img, os.path.join(P8.GEN, 'COMPTE.IRX'), '::BIN/ECHO8.IRX')
    e.banc = S8.B8.Banc8(e.img)
    e.boot_t()
    manque = [n for n in BIN_NOMS if n not in e.bin_noms]
    e.ok('(préparation) les dix programmes texte de la phase 2 sont dans build/os : %s' % ' '.join(BIN_NOMS), not manque, 'absents de %s : %s' % (CFG['apps'], manque))
    e.ok('(préparation) la carte du banc : ces programmes sont dans /BIN et PAS à la racine', not [n for n in BIN_NOMS if n + '.IRX' in e.noms()] and 'BIN' in e.noms(), '%s' % e.noms())
    # 1. depuis la racine
    r = e.cmd('wc A.TXT')
    e.egal('depuis la racine : wc A.TXT (WC.IRX est dans /BIN) : le format de wc', r.sortie, [MT.wc_ligne('A.TXT', A)])
    e.egal('...code 0', e.code(), 0)
    e.essai('head -n 1 A.TXT (/BIN)', 'head -n 1 A.TXT', ['alpha beta'])
    e.essai('tail -n 1 A.TXT (/BIN)', 'tail -n 1 A.TXT', ['delta epsilon zeta'])
    e.essai('grep gamma A.TXT (/BIN)', 'grep gamma A.TXT', ['gamma'], code=0)
    e.essai('hexdump -n 5 A.TXT (/BIN)', 'hexdump -n 5 A.TXT', MT.ecran(MT.hexdump_modele(A, 5)), code=0)
    r = e.cmd('df', max_images=900)
    e.ok('df (/BIN) : « carte SD : N Ko libres sur M Ko »', len(r.sortie) == 1 and re.fullmatch(r'carte SD : \d+ Ko libres sur \d+ Ko', r.sortie[0]) is not None, 'obtenu %s' % r.sortie)
    r = e.cmd('heure')
    e.ok('heure (/BIN) : une ligne avec l\'heure (HH:MM)', len(r.sortie) >= 1 and re.search(r'\d\d:\d\d', r.sortie[0]) is not None, 'obtenu %s' % r.sortie)
    r = e.cmd('aide ls')
    e.ok('aide ls (/BIN, AIDE.IRX lit /AIDE.TXT) : la section de ls', 'ls [-l] [CHEMIN]' in r.sortie, 'obtenu %s' % r.sortie)
    e.cmd('cp SMALL.TXT COPIE.TXT')
    e.egal('cp SMALL.TXT COPIE.TXT (/BIN) : la copie existe', e.fichier('COPIE.TXT'), b'petit\n')
    e.cmd('mv COPIE.TXT DEPLACE.TXT')
    e.egal('mv COPIE.TXT DEPLACE.TXT (/BIN) : renommé', (e.fichier('COPIE.TXT'), e.fichier('DEPLACE.TXT')), (None, b'petit\n'))
    # 2. depuis /Q (pas de WC dans /Q) : /BIN, puis la racine
    e.cmd('cd /Q')
    r = e.cmd('wc B.TXT')
    e.egal('depuis /Q : wc B.TXT (rien dans /Q, WC.IRX est dans /BIN) : le format de wc', r.sortie, [MT.wc_ligne('B.TXT', B)])
    r = e.cmd('grep trois B.TXT')
    e.egal('depuis /Q : grep trois B.TXT (GREP.IRX est dans /BIN)', r.sortie, ['trois'])
    r = e.cmd('head -n 2 /A.TXT')
    e.egal('depuis /Q : head -n 2 /A.TXT : un chemin absolu', r.sortie, ['alpha beta', 'gamma'])
    # 3. l'ordre : cwd, puis /BIN, puis racine
    r = e.cmd('echo8 3')
    e.egal('depuis /Q (rien dans /Q) : echo8 3 : /BIN/ECHO8.IRX (qui est COMPTE) passe avant celui de la racine (qui est ECHO8) : « 1 2 3 »', r.sortie, ['1', '2', '3'])
    r = e.cmd('code 5')
    e.egal('depuis /Q : code 5 : CODE.IRX n\'est qu\'à la racine : il se lance (le dernier recours est la racine, T21)', (r.sortie, e.code()), ([], 5))
    e.cmd('cd /')
    r = e.cmd('echo8 3')
    e.egal('depuis la racine : echo8 3 : le dossier courant (la racine) passe avant /BIN : le vrai ECHO8 écrit « 3 »', r.sortie, ['3'])
    # 4. un X.IRX du dossier courant passe avant /BIN et la racine
    e.cmd('cd /P')
    r = e.cmd('wc bonjour')
    e.egal('depuis /P : wc bonjour : /P/WC.IRX (qui est ECHO8) passe avant /BIN/WC.IRX : « bonjour »', r.sortie, ['bonjour'])
    r = e.cmd('echo8 7')
    e.egal('depuis /P : echo8 7 : /P/ECHO8.IRX (qui est CODE) passe avant /BIN et la racine : rien d\'écrit, code 7', (r.sortie, e.code()), ([], 7))
    r = e.cmd('/bin/wc /A.TXT')
    e.egal('depuis /P : /bin/wc /A.TXT (un chemin : /BIN/WC.IRX) : le format de wc', r.sortie, [MT.wc_ligne('/A.TXT', A)])
    r = e.cmd('../bin/wc /A.TXT')
    e.egal('depuis /P : ../bin/wc /A.TXT (chemin relatif) : le format de wc', r.sortie, [MT.wc_ligne('/A.TXT', A)])
    r = e.cmd('code 4')
    e.egal('depuis /P : code 4 (un programme de la racine se lance depuis /P) : code 4', (r.sortie, e.code()), ([], 4))
    # 5. les commandes du Terminal passent d'abord
    r = e.cmd('pwd')
    e.egal('depuis /P : pwd (une commande du Terminal)', r.sortie, ['/P'])
    e.cmd('cd /')
    # 6. le menu du fond
    noms_menu = ['ECHO8', 'COMPTE', 'CODE', 'LIT', 'API8'] + BIN_NOMS
    m = e.menu_fond(noms_menu)
    e.ok('clic droit sur le fond : le menu s\'ouvre (« Quitter Irchystem »)', m is not None, 'menu introuvable')
    if m:
        e.ok('...le menu montre les programmes de la racine : ECHO8, COMPTE, CODE, LIT (positif : le banc sait lire le menu)', all(m[n] for n in ('ECHO8', 'COMPTE', 'CODE', 'LIT')), '%s' % {n: m[n] for n in ('ECHO8', 'COMPTE', 'CODE', 'LIT')})
        vus = [n for n in BIN_NOMS if m.get(n)]
        e.ok('...et ne montre PAS les programmes de /BIN (T21) : %s' % ' '.join(BIN_NOMS), not vus, 'dans le menu : %s' % vus)
    e.sain('S88d')
    return e


# ======================================================================================================
#  S88e : les commandes avec des chemins
# ======================================================================================================
def S88e_commandes_chemins(noyau):
    """S88e : ls, ls -l, cat, wc, head, tail, grep, hexdump, rm, echo > et >> avec des chemins (absolus, relatifs, « .. ») ; les formats comparés aux modèles Python refaits des octets."""
    X = b'int main() {\n    return 0;\n}\n'
    Y = b''.join(b'ligne %d : mot%d autre\n' % (k, k % 3) for k in range(1, 31))
    g = T.donnees(5000, 9, False, False)
    fich = [('d', 'A'), ('d', 'A/B'), ('f', 'A/X.C', X), ('f', 'A/B/Y.TXT', Y), ('f', 'A/B/G.BIN', g), ('f', 'R.TXT', b'racine\n'), ('d', 'A/B/VIDE')]
    e = EssaiD('S88e', noyau, fichiers=fich, api8=False)
    e.boot_t()
    ch, img = e.image()
    e.egal('ls /A : le contenu de /A, dans l\'ordre du répertoire, B avec « / » et « <DOS> » (T10)', e.cmd('ls /A').sortie, modele_ls(img, '/A'))
    e.egal('ls A/B (relatif) : les trois fichiers et VIDE/', e.cmd('ls A/B').sortie, modele_ls(img, '/A/B'))
    e.egal('ls -l /A/B : tailles exactes, <dossier> pour VIDE', e.cmd('ls -l /A/B').sortie, modele_ls(img, '/A/B', long=True))
    e.cmd('cd A/B')
    e.egal('dans /A/B : ls (sans argument) = le dossier courant', e.cmd('ls').sortie, modele_ls(img, '/A/B'))
    e.egal('...ls .. = /A', e.cmd('ls ..').sortie, modele_ls(img, '/A'))
    e.egal('...ls ../.. = la racine', e.cmd('ls ../..', lignes=12).sortie, modele_ls(img, '/'))
    e.egal('...ls VIDE : rien (un dossier vide)', e.cmd('ls VIDE').sortie, [])
    r = e.cmd('ls Y.TXT')
    e.egal('...ls Y.TXT (un fichier) : sa seule ligne', r.sortie, MT.ls_court([('Y.TXT', False, len(Y))]))
    r = e.cmd('ls ABSENT')
    e.egal('...ls ABSENT : « ABSENT : dossier introuvable », code 1', (r.sortie, e.code()), (['ABSENT : dossier introuvable'], 1))
    e.egal('...cat ../X.C : le fichier du dossier du dessus', e.cmd('cat ../X.C').sortie, MT.ecran(X))
    e.egal('...cat /R.TXT : un chemin absolu', e.cmd('cat /R.TXT').sortie, MT.ecran(b'racine\n'))
    r = e.cmd('cat ..')
    e.egal('...cat .. (un dossier) : « .. : c\'est un dossier » (ou « /A : … »), code 1', (len(r.sortie), 'c\'est un dossier' in ' '.join(r.sortie), e.code()), (1, True, 1))
    e.egal('...wc Y.TXT : le format de wc (modèle Python)', e.cmd('wc Y.TXT').sortie, [MT.wc_ligne('Y.TXT', Y)])
    e.egal('...wc Y.TXT ../X.C : deux lignes et « total »', e.cmd('wc Y.TXT ../X.C').sortie, MT.wc_sortie([('Y.TXT', Y), ('../X.C', X)]))
    e.egal('...head -n 3 Y.TXT', e.cmd('head -n 3 Y.TXT').sortie, MT.ecran(MT.head_modele(Y, 3)))
    e.egal('...tail -n 2 /A/B/Y.TXT', e.cmd('tail -n 2 /A/B/Y.TXT').sortie, MT.ecran(MT.tail_modele(Y, 2)))
    sortie, code_grep = MT.grep_modele([('Y.TXT', Y), ('../X.C', X)], b'mot2', n=True)
    r = e.cmd('grep -n mot2 Y.TXT ../X.C', lignes=12)
    e.egal('...grep -n mot2 Y.TXT ../X.C : « NOM:N:ligne » pour les lignes de Y.TXT (modèle Python du §4.1), code %d' % code_grep, (r.sortie, e.code()), (MT.ecran(sortie), code_grep))
    hx = e.cmd('hexdump -n 20 G.BIN', lignes=4)
    e.egal('...hexdump -n 20 G.BIN : 2 lignes de 16 octets (modèle Python du §4.1)', hx.sortie, MT.ecran(MT.hexdump_modele(g, 20)))
    e.cmd('echo salut > /A/F.TXT')
    e.egal('echo salut > /A/F.TXT (depuis /A/B) : le fichier est dans /A', (e.contenu('/A/F.TXT'), e.contenu('/A/B/F.TXT')), (b'salut\n', None))
    e.cmd('echo deux >> ../F.TXT')
    e.egal('echo deux >> ../F.TXT : ajoute à la fin de /A/F.TXT', e.contenu('/A/F.TXT'), b'salut\ndeux\n')
    e.cmd('cat Y.TXT > /B2.TXT')
    e.egal('cat Y.TXT > /B2.TXT : crée /B2.TXT (à la racine) avec le contenu de Y.TXT, sans limite', e.contenu('/B2.TXT'), Y)
    r = e.cmd('echo a > VIDE')
    e.egal('echo a > VIDE (un dossier) : « VIDE : c\'est un dossier », code 1', (r.sortie, e.code()), (['VIDE : c\'est un dossier'], 1))
    r = e.cmd('echo a > ABSENT/Z.TXT')
    e.ok('echo a > ABSENT/Z.TXT (le dossier n\'existe pas) : un message « introuvable », code 1', len(r.sortie) == 1 and 'introuvable' in r.sortie[0] and e.code() == 1, 'obtenu %s' % r.sortie)
    e.cmd('rm ../F.TXT')
    e.ok('rm ../F.TXT : /A/F.TXT n\'existe plus', e.contenu('/A/F.TXT') is None, '%r' % (e.contenu('/A/F.TXT'),))
    r = e.cmd('rm VIDE')
    e.egal('rm VIDE (un dossier) : « VIDE : c\'est un dossier »', r.sortie, ['VIDE : c\'est un dossier'])
    r = e.cmd('df', max_images=900)
    e.ok('df depuis /A/B : « carte SD : N Ko libres sur M Ko » (la place de la carte entière)', len(r.sortie) == 1 and re.fullmatch(r'carte SD : \d+ Ko libres sur \d+ Ko', r.sortie[0]) is not None, 'obtenu %s' % r.sortie)
    e.sain('S88e')
    return e


# ======================================================================================================
#  S88f : dossier courant hérité, DEMARRE.TXT, API8 lancé depuis /P
# ======================================================================================================
def S88f_heritage(noyau):
    """S88f : DEMARRE.TXT avec un chemin (« Pong=JEUX/PONG.IRX », et 24 caractères) ; le dossier courant d'un programme du menu est la racine ; CWD8 lancé depuis /JEUX écrit « /JEUX » ;
    API8 lancé depuis /P : dossier_courant = /P ; son enfant hérite de SON dossier courant ; rmdir refuse le dossier courant d'un enfant qui tourne (−9) ; FS_ROOT toujours la racine."""
    cw = lire(os.path.join(P8.GEN, 'CWD8.IRX'))
    long24 = 'AAAAAAAA/BBBBBBBB/CC.IRX'
    fich = [('d', 'JEUX'), ('f', 'JEUX/ICI8.IRX', cw), ('d', 'P'), ('d', 'Q'), ('d', 'AAAAAAAA'), ('d', 'AAAAAAAA/BBBBBBBB'), ('f', 'AAAAAAAA/BBBBBBBB/CC.IRX', cw)]
    e = EssaiD('S88f', noyau, api8=False, fichiers=fich, demarre_plus=('Pong=JEUX/ICI8.IRX', 'Loin=' + long24))
    e.boot_t(attente=100)
    m = [x for x in e.banc.messages() if x and x[0] == 'CWD8' and len(x) > 1 and x[1] == 'DIR']
    e.egal('DEMARRE.TXT « Pong=JEUX/ICI8.IRX » (un chemin depuis la racine) : le programme est lancé et son dossier courant est la racine (« @CWD8 DIR / »)', [x[2:] for x in m][:1], [['/']])
    e.ok('DEMARRE.TXT « Loin=%s » (%d caractères : la limite de 24 du §6.6) : lancé aussi, dossier courant « / » [ambigu : les 24 caractères sont ceux du chemin]' % (long24, len(long24)),
         len(m) == 2 and m[1][2:] == ['/'], 'messages CWD8 : %s' % m)
    e.cmd('cd /JEUX')
    r = e.cmd('ici8')
    e.egal('cd /JEUX puis ici8 (ICI8.IRX est dans /JEUX : le dossier courant) : il écrit son dossier courant « /JEUX » : celui du lanceur', r.sortie, ['/JEUX'])
    e.cmd('cd /')
    r = e.cmd('ici8')
    e.egal('cd / puis ici8 (ICI8.IRX n\'est que dans /JEUX : ni la racine, ni /BIN) : « ici8 : commande inconnue », code 127', (r.sortie, e.code()), (['ici8 : commande inconnue'], 127))
    r = e.cmd('jeux/ici8')
    e.egal('jeux/ici8 depuis la racine (un chemin) : le programme est lancé depuis la racine : son dossier courant est celui du LANCEUR, la racine : « / »', r.sortie, ['/'])
    # API8 lancé depuis /P : il est dans le menu (Terminal) donc on le lance du Terminal
    e.cmd('cd /P')
    e.taper_t('api8')
    e.entree_t()
    e.attendre_uart('API8', 'OUVERT', 1, 400)
    e.banc.images(10)
    e.activer_terminal()
    e.attendre_invite(300)
    e.api8 = True
    e.pilotes = 0
    for n in range(36, 57):
        t = e.q('RM %d' % (0x1040 + n))
        e.table[n] = int(t[1], 16) if t else 0
    e.racine = e.lire_fs_root()
    e.ok('API8 lancé par « api8 » depuis /P : la fenêtre s\'ouvre et répond', e.racine is not None, 'pas de réponse : %s' % e.raison)
    d = e.dc()
    e.egal('API8 lancé depuis /P : dossier_courant = « /P » (hérité du Terminal, T2)', d and d[1], '/P')
    e.egal('...dossier_courant rend la longueur de la chaîne : 2', d and d[0], 2)
    p = e.lancer('CWD8.IRX', None, 1)
    e.ok('API8 lance CWD8.IRX (attaché) : hérite de SON dossier courant ; CWD8.IRX est à la racine : trouvé après le dossier courant et /BIN', p is not None and p >= 0, 'obtenu %r (%s)' % (p, e.raison))
    e.banc.images(12)
    r = e.lire(p) if p is not None and p >= 0 else None
    e.egal('...CWD8 écrit « /P » (le dossier courant de son lanceur API8)', r and r[1], b'/P\n')
    if p is not None and p >= 0:
        e.fin_enfant(p)
    e.egal('API8 : CD /Q', e.appel('CD /Q'), 0)
    e.egal('...dossier_courant d\'API8 : /Q', e.cwd_api(), '/Q')
    e.egal('...et celui du Terminal est resté /P (un dossier courant PAR programme, T2)', e.pwd(), ['/P'])
    p = e.lancer('CWD8.IRX', None, 1)
    e.banc.images(12)
    r = e.lire(p) if p is not None and p >= 0 else None
    e.egal('...CWD8 lancé par API8 depuis /Q écrit « /Q »', r and r[1], b'/Q\n')
    if p is not None and p >= 0:
        e.fin_enfant(p)
    # rmdir du dossier courant d'un enfant qui tourne
    pl = e.lancer('LIT.IRX', None, 1)
    e.ok('API8 lance LIT.IRX depuis /Q (il attend son entrée : il garde /Q comme dossier courant)', pl is not None and pl >= 0, 'obtenu %r' % pl)
    e.banc.images(8)
    e.egal('API8 : CD / puis RD /Q : refusé (−9) : /Q est le dossier courant de LIT, qui tourne', (e.appel('CD /'), e.appel('RD /Q')), (0, -9))
    e.egal('...mdir : /Q existe encore', ('Q', True, 0) in e.liste(), True)
    e.vers_enfant(pl, None)
    e.banc.images(10)
    e.egal('LIT a fini (fin de l\'entrée) : fin_enfant = 1, code 0', e.fin_enfant(pl), (1, 0))
    e.egal('...RD /Q réussit (rien ne l\'occupe plus)', e.appel('RD /Q'), 0)
    e.cloture_racine('S88f')
    e.sain('S88f')
    return e


# ======================================================================================================
#  S88g : « Quitter Irchystem »
# ======================================================================================================
def S88g_quitter(noyau):
    """S88g : le Terminal et API8 sont dans des sous-dossiers ; « Quitter Irchystem » : retour au moniteur, FS_ROOT = la racine, le LS du moniteur montre la racine ; RUN IRCHYS.IMX repart."""
    e = EssaiD('S88g', noyau, fichiers=[('d', 'A'), ('d', 'A/B'), ('f', 'A/B/X.TXT', b'x\n'), ('f', 'R.TXT', b'racine\n')])
    e.boot_t()
    e.cmd('cd /A/B')
    e.egal('API8 : CD /A/B', e.appel('CD /A/B'), 0)
    e.egal('...API8 et le Terminal sont dans /A/B', (e.cwd_api(), e.pwd()), ('/A/B', ['/A/B']))
    e.cloture_racine('avant Quitter')
    u0 = len(e.banc.uart())
    ok = e.clic_quitter()
    e.ok('le menu du fond montre « Quitter Irchystem » et on clique dessus', ok, 'ligne introuvable')
    e.banc.images(200)
    u = e.uart_depuis(u0)
    e.ok('retour au moniteur : l\'invite « > » est de nouveau là', u.rstrip().endswith('>'), repr(u[-80:]))
    d = e.banc.etat_affichage()
    e.ok('...GFX_DISP = 0 (l\'écran du moniteur)', d['disp'] & 3 == 0, str(d))
    u1 = len(e.banc.uart())
    e.banc.cpu.uart_rx.extend(b'LS\r')
    e.banc.images(120)
    ls = e.uart_depuis(u1)
    noms = re.findall(r'^\s*([A-Z0-9_~]+(?:\.[A-Z0-9_~]*)?)\s', ls.replace('\r', ''), re.M)
    e.ok('le LS du moniteur montre la RACINE : IRCHYS.IMX, DEMARRE.TXT, R.TXT et le dossier A (le dossier courant était /A/B)', all(x in ls for x in ('IRCHYS.IMX', 'DEMARRE.TXT', 'R.TXT')) and re.search(r'\bA\b', ls) is not None,
         repr(ls[-300:]))
    e.ok('...et ne montre pas X.TXT (qui est dans /A/B)', 'X.TXT' not in ls, repr(ls[-300:]))
    e.note('LS du moniteur après « Quitter » : %s' % ls.replace('\r', '').replace('\n', ' | ')[:200])
    u2 = len(e.banc.uart())
    e.banc.cpu.uart_rx.extend(b'RUN IRCHYS.IMX\r')
    e.banc.images(500)
    d2 = e.banc.etat_affichage()
    e.ok('RUN IRCHYS.IMX : le noyau repart (après un Quitter fait depuis un sous-dossier : « le démarrage trouve IRCHYS.IMX »)', d2['disp'] & 3 == 1, '%s ; UART : %r' % (d2, e.uart_depuis(u2)[-100:]))
    st = e.attendre_invite(600)
    e.ok('...et le Terminal montre son invite de la RACINE « irchystem> » (le dossier courant d\'un nouveau programme est la racine)', st.ok, 'écran : %s' % st.lignes[:3])
    e.sain('S88g')
    return e


# ======================================================================================================
#  S88h : un dossier qui grandit
# ======================================================================================================
def liste_noms_f(debut, n):
    return ['F%03d.TXT' % k for k in range(debut, debut + n)]


def S88h_dossier_grandit(noyau):
    """S88h : 200 fichiers créés dans /P (8 secteurs par cluster : 128 entrées par cluster) : le dossier grandit, les 200 sont listés, fsck propre ; plein au cluster près puis mkdir et création ; les supprimer, rmdir, aucun cluster perdu."""
    e = EssaiD('S88h', noyau, fichiers=[('d', 'P'), ('f', 'P/GARDE.TXT', b'garde\n')])
    e.boot_t()
    e.egal('API8 : mkdir /P/SOUS (pour que le dossier ait une entrée de plus)', e.appel('MK /P/SOUS'), 0)
    t = e.lq('MF /P 0 199 3', max_images=12000)
    e.egal('MF /P 0 199 3 : 199 fichiers de 3 octets créés (creer, ecrire, fermer) dans /P', t and int(t[0]), 199)
    e.racine_ok('MF 199')
    img = e.sain('S88h : après 199 créations')
    c = img.arbre()['/P'][1]
    ent = img.vraies(c)
    e.egal('le dossier /P : 199 + GARDE.TXT + SOUS = 201 entrées (lues dans l\'image), tous les noms', sorted(n for n, d, cl, t in ent), sorted(liste_noms_f(0, 199) + ['GARDE.TXT', 'SOUS']))
    e.egal('.../P tient sur au moins 2 clusters (« agrandir un dossier plein d\'un cluster mis à zéro, chaîné au dernier » : 128 entrées par cluster de 8 secteurs)', len(img.chaine_sure(c)) >= 2, True)
    e.egal('...chaque fichier fait 3 octets (lu par ma lecture des clusters) : un exemple, F198', img.contenu('/P/F198.TXT'), b'xxx')
    l = e.ls('/P')
    e.egal('lister("/P", n) : les 201 entrées, une par une, dans l\'ordre du répertoire, avec leurs tailles exactes', l and [(n, t) for n, t, a in l[0]],
           [(n, t if not d else 0) for n, d, cl, t in ent])
    e.egal('...et la fin : lister rend 0 après la dernière', l and l[1], 0)
    e.egal('API8 : CD /P puis LS sans chemin : la même liste (le dossier courant)', (e.appel('CD /P'), (e.ls('') or [None])[0] == (l and l[0])), (0, True))
    e.egal('...le dossier P n\'est pas vide : RD /P rend −5 ... (ou −9 : c\'est mon dossier courant)', e.appel('RD /P') in (-5, -9), True)
    e.appel('CD /')
    e.egal('API8 : RD /P (200 entrées) : −5, dossier pas vide', e.appel('RD /P'), -5)
    # dossier exactement plein : 2 + 126 entrées = 128 par cluster
    e.egal('API8 : mkdir /Q', e.appel('MK /Q'), 0)
    t = e.lq('MF /Q 0 126 1', max_images=9000)
    e.egal('/Q : 126 fichiers + « . » + « .. » = 128 entrées : le premier cluster est exactement plein', t and int(t[0]), 126)
    img = e.sain('S88h : /Q plein au cluster près')
    e.egal('...une seule cluster dans la chaîne de /Q', len(img.chaine_sure(img.arbre()['/Q'][1])) if '/Q' in img.arbre() else None, 1)
    e.egal('mkdir /Q/NEW dans un dossier plein : le dossier grandit (« le noyau s\'assure qu\'il reste au moins une entrée libre ») : 0', e.appel('MK /Q/NEW'), 0)
    t = e.lq('MF /Q 126 3 1', max_images=3000)
    e.egal('...trois créations de fichier de plus dans /Q (par le moniteur) : 3', t and int(t[0]), 3)
    img = e.sain('S88h : /Q après la croissance')
    e.egal('...128 + 4 entrées dans /Q (126 + 1 + 3 = 130 + « . » et « .. ») sur 2 clusters', (len(img.vraies(img.arbre()['/Q'][1])), len(img.chaine_sure(img.arbre()['/Q'][1]))), (130, 2))
    e.ok('...NEW est un vrai dossier : « . » = NEW et « .. » = /Q', not MD.verifier_points(img), ' ; '.join(MD.verifier_points(img)))
    # tout supprimer, rmdir
    t = e.lq('MZ /P 0 199', max_images=9000)
    e.egal('MZ /P : 199 fichiers supprimés', t and int(t[0]), 199)
    t = e.lq('MZ /Q 0 129', max_images=9000)
    e.egal('MZ /Q : 129 fichiers supprimés (F000 à F128 : 126 + 3)', t and int(t[0]), 129)
    e.egal('API8 : RD /Q (il reste NEW) : −5', e.appel('RD /Q'), -5)
    e.egal('API8 : RD /Q/NEW', e.appel('RD /Q/NEW'), 0)
    e.egal('API8 : RD /Q (vide, mais sur 2 clusters) : 0', e.appel('RD /Q'), 0)
    e.egal('API8 : RD /P/SOUS, puis supprimer GARDE (SL), puis RD /P (vide, sur 2 clusters) : 0', (e.appel('RD /P/SOUS'), e.lrc('SL /P/GARDE.TXT', 'SL')), (0, 1))
    e.egal('...RD /P', e.appel('RD /P'), 0)
    e.arbre_egal('la carte à la fin : plus de /P ni de /Q (les chaînes de 2 clusters sont rendues : aucun cluster perdu, vérifié par sain)', {}, retirer=('/P', '/P/GARDE.TXT'))
    e.cloture_racine('S88h')
    e.sain('S88h')
    return e


def S88h2_petits_clusters(noyau):
    """S88h2 : 1 secteur par cluster (16 entrées par cluster) : 40 fichiers dans /P (le dossier prend 3 clusters), fsck propre, tout supprimer, rmdir."""
    e = EssaiD('S88h2', noyau, spc=1, size_mb=8, fichiers=[('d', 'P')])
    e.boot_t()
    t = e.lq('MF /P 0 40 600', max_images=9000)
    e.egal('MF /P 0 40 600 : 40 fichiers de 600 octets (2 clusters chacun)', t and int(t[0]), 40)
    img = e.sain('S88h2 : après 40 créations')
    c = img.arbre()['/P'][1]
    e.egal('...40 entrées + « . » et « .. » sur 3 clusters de 16 entrées', (len(img.vraies(c)), len(img.chaine_sure(c))), (40, 3))
    e.egal('...le dernier fichier : 600 octets, lu par ma lecture des clusters', img.contenu('/P/F039.TXT'), b'x' * 600)
    l = e.ls('/P')
    e.egal('lister("/P") : les 40 noms dans l\'ordre du répertoire', l and [n for n, t, a in l[0]], [n for n, d, cl, t in img.vraies(c)])
    t = e.lq('MZ /P 0 40', max_images=9000)
    e.egal('MZ /P : 40 supprimés', t and int(t[0]), 40)
    e.egal('API8 : RD /P (vide, 3 clusters)', e.appel('RD /P'), 0)
    e.cloture_racine('S88h2')
    e.sain('S88h2')
    return e


# ======================================================================================================
#  S88i : les fonctions 53 à 56 par API8
# ======================================================================================================
def S88i_fonctions(noyau):
    """S88i : changer_dossier, dossier_courant, creer_dossier, enlever_dossier, renommer et fichier_op avec des chemins : tous les codes du §2.4, les chemins (64 caractères, 9 niveaux), FS_ROOT après CHAQUE appel, version() = 0x0B01."""
    X = b'int main() { return 0; }\n'
    fich = [('d', 'A'), ('f', 'A/X.C', X), ('d', 'A/B'), ('f', 'A/B/Y.TXT', b'yyy\n'), ('d', 'E'), ('f', 'FICHIER.TXT', b'f\n'), ('d', 'D')]
    e = EssaiD('S88i', noyau, fichiers=fich)
    e.boot_t()
    t = e.q('VR')
    e.egal('version() = 0x%04X (fin du lot 4, §2.7)' % VERSION_D, t and int(t[0], 16), VERSION_D)
    e.egal('dossier_courant au départ : « / » (API8 est lancé par DEMARRE.TXT : la racine), rend 1', (e.dc() or (None,))[0:2], (1, '/'))
    # changer_dossier
    for titre, p, code, apres in (('CD /A', '/A', 0, '/A'), ('CD B (relatif)', 'B', 0, '/A/B'), ('CD ..', '..', 0, '/A'), ('CD ../..', '../..', 0, '/'), ('CD /A/B/ (« / » à la fin)', '/A/B/', 0, '/A/B'),
                                  ('CD /', '/', 0, '/'), ('CD A/B/../B/. (§8)', 'A/B/../B/.', 0, '/A/B'), ('CD /..', '/..', 0, '/'), ('CD ..  à la racine', '..', 0, '/'),
                                  ('CD //A///B', '//A///B', 0, '/A/B'), ('CD /a/b (minuscules, chemin absolu : on est dans /A/B, « a/b » viserait /A/B/A/B)', '/a/b', 0, '/A/B'), ('CD . (le dossier courant)', '.', 0, '/A/B'),
                                  ('CD FICHIER.TXT (−3 : pas un dossier)', '/FICHIER.TXT', -3, '/A/B'), ('CD ABSENT (−1)', 'ABSENT', -1, '/A/B'), ('CD /A/ABSENT/B (−1)', '/A/ABSENT/B', -1, '/A/B'),
                                  ('CD TROPLONGNOM (−6 : nom invalide)', 'TROPLONGNOM', -6, '/A/B'), ('CD A*B (−6)', 'A*B', -6, '/A/B'), ('CD A.B.C (−6)', 'A.B.C', -6, '/A/B'),
                                  ('CD "A B" avec une espace n\'est pas possible par API8 : CD A:B (−6, « : » interdit)', 'A:B', -6, '/A/B'),
                                  ('CD /A/B/C/D/E/F/G/H (8 niveaux : syntaxe permise, −1 : n\'existe pas)', '/A/B/C/D/E/F/G/H', -1, '/A/B'),
                                  ('CD /A/B/C/D/E/F/G/H/I (9 niveaux : −6)', '/A/B/C/D/E/F/G/H/I', -6, '/A/B'),
                                  ('CD de 63 caractères, 7 niveaux de noms valides (permis, −1 : n\'existe pas)', P63, -1, '/A/B'),
                                  ('CD de 64 caractères, 7 niveaux de noms valides, « / » à la fin (−6)', P64, -6, '/A/B')):
        c = e.appel('CD ' + p)
        d = e.cwd_api()
        e.ok('%s : code %d, dossier courant « %s »' % (titre, code, apres), c == code and d == apres, 'code %r, dossier courant %r' % (c, d))
    e.egal('(les chemins du banc font bien 63 et 64 caractères)', (len(P63), len(P64)), (63, 64))
    c = e.appel('CD FICHIER.TXT/X')
    e.ok('CD FICHIER.TXT/X (un fichier barre la route) : −3 ou −1 [ambigu]', c in (-3, -1), 'obtenu %r' % c)
    t = e.q('CD -', tag='CD')
    e.note('MESURE : changer_dossier("") rend %s ; dossier courant ensuite : %r (le contrat ne dit pas)' % (t, e.cwd_api()))
    e.appel('CD /')
    # dossier_courant : max
    e.appel('CD /A/B')
    d = e.dc(98)
    e.egal('dossier_courant(d, 98) dans /A/B : « /A/B », rend 4', d and d[:2], (4, '/A/B'))
    d = e.dc(4)
    e.ok('dossier_courant(d, 4) : au plus 3 caractères puis 0 (« max − 1 caractères au plus, puis 0 » : l\'esprit de lire_arguments) [ambigu : le contrat de 54 ne le dit pas] : octet 3 = 0, octet 4 intact',
         d is not None and d[2] == 0 and d[3] == 1, 'obtenu %r' % (d,))
    e.note('dossier_courant(d, 4) dans /A/B : rend %s, chaîne %r (§2.1 : « rend sa longueur »)' % (d and d[0], d and d[1]))
    d = e.dc(1)
    e.ok('dossier_courant(d, 1) : seulement le 0 final (octet 0 = 0, octet 1 intact)', d is not None and d[2] == 0 and d[3] == 1 and d[1] == '', 'obtenu %r' % (d,))
    e.appel('CD /')
    # creer_dossier
    for titre, p, code in (('MK /A/N1', '/A/N1', 0), ('MK /A/N1 (existe : −4)', '/A/N1', -4), ('MK /A/X.C (un fichier : −4)', '/A/X.C', -4), ('MK /FICHIER.TXT (−4)', '/FICHIER.TXT', -4),
                           ('MK /ABSENT/Z (le parent manque : −1)', '/ABSENT/Z', -1), ('MK TROPLONGNOM (−6)', 'TROPLONGNOM', -6), ('MK A*B (−6)', 'A*B', -6), ('MK A.B.C (−6)', 'A.B.C', -6),
                           ('MK de 64 caractères (−6)', P64, -6), ('MK de 63 caractères (−1 : le parent n\'existe pas)', P63, -1), ('MK de 9 niveaux (−6)', '/L1/L2/L3/L4/L5/L6/L7/L8/L9', -6),
                           ('MK N2 (relatif à la racine)', 'N2', 0), ('MK /a/n3 (minuscules)', '/a/n3', 0), ('MK /A/B/../N4 (avec « .. »)', '/A/B/../N4', 0)):
        c = e.appel('MK ' + p)
        e.ok('%s : code %d' % (titre, code), c == code, 'obtenu %r' % c)
    c = e.appel('MK FICHIER.TXT/Z')
    e.ok('MK FICHIER.TXT/Z (un fichier barre la route) : −3 ou −1 [ambigu]', c in (-3, -1), 'obtenu %r' % c)
    c = e.appel('MK /')
    e.ok('MK / : −4 (existe déjà), −10 ou −6 [ambigu : le contrat ne dit pas]', c in (-4, -10, -6), 'obtenu %r' % c)
    # 8 niveaux : se créent
    chemin, ok8 = '', True
    for k in range(1, 9):
        chemin += '/N%d' % k
        c = e.appel('MK ' + chemin)
        ok8 = ok8 and c == 0
    e.ok('on peut créer 8 niveaux : /N1/N2/.../N8', ok8, 'dernier code %r' % c)
    c = e.appel('MK ' + chemin + '/N9')
    e.ok('le 9e niveau : −6', c == -6, 'obtenu %r' % c)
    e.egal('CD /N1/N2/N3/N4/N5/N6/N7/N8 : 0 ; dossier_courant = ce chemin (31 caractères)', (e.appel('CD ' + chemin), e.cwd_api()), (0, chemin))
    e.appel('CD /')
    # enlever_dossier
    for titre, p, code in (('RD /A/N1', '/A/N1', 0), ('RD /A/N1 (−1 : plus là)', '/A/N1', -1), ('RD /A (−5 : pas vide)', '/A', -5), ('RD /A/X.C (−3 : un fichier)', '/A/X.C', -3),
                           ('RD / (−10)', '/', -10), ('RD TROPLONGNOM (−6)', 'TROPLONGNOM', -6), ('RD /ABSENT (−1)', '/ABSENT', -1), ('RD /E', '/E', 0)):
        c = e.appel('RD ' + p)
        e.ok('%s : code %d' % (titre, code), c == code, 'obtenu %r' % c)
    # dossier courant de l'appelant : −9
    e.egal('CD /D puis RD /D : −9 (le dossier courant de l\'appelant lui-même : « occupé »)', (e.appel('CD /D'), e.appel('RD /D')), (0, -9))
    e.egal('RD /D/.. (le parent, qui contient mon dossier courant) : −5 ou −9 [le dossier n\'est pas vide : /A... en fait « / » : −10]', e.appel('RD /D/..') in (-10, -5, -9), True)
    e.egal('...CD / puis RD /D : 0', (e.appel('CD /'), e.appel('RD /D')), (0, 0))
    # renommer avec des dossiers
    for titre, a, b, code in (('RL /N1 /Z (renommer un dossier)', '/N1', '/Z', 0), ('RL /Z /A (un dossier qui existe : /Z va dans /A)', '/Z', '/A', 0), ('RL /A /A/B (un dossier dans un dossier à lui : −10)', '/A', '/A/B', -10),
                              ('RL /A /A (un dossier sur lui-même : −10)', '/A', '/A', -10), ('RL / /X (renommer la racine : −10)', '/', '/X', -10), ('RL /ABSENT /Y (−1)', '/ABSENT', '/Y', -1),
                              ('RL /FICHIER.TXT /A/X.C (un fichier existe : −4)', '/FICHIER.TXT', '/A/X.C', -4), ('RL /FICHIER.TXT /ABSENT/F (le dossier de vers manque : −1)', '/FICHIER.TXT', '/ABSENT/F', -1),
                              ('RL /FICHIER.TXT /A (un fichier dans un dossier)', '/FICHIER.TXT', '/A', 0), ('RL /A/FICHIER.TXT /FICHIER.TXT (il revient)', '/A/FICHIER.TXT', '/FICHIER.TXT', 0),
                              ('RL /A/Z /N2 (un dossier qui existe : /A/Z devient /N2/Z)', '/A/Z', '/N2', 0), ('RL /N2/Z /A/B/ZZ (un dossier d\'un niveau à un autre)', '/N2/Z', '/A/B/ZZ', 0),
                              ('RL /A/B /A/B/ZZ/DEDANS (dans son propre fils : −10)', '/A/B', '/A/B/ZZ/DEDANS', -10), ('RL TROPLONGNOM /Q (−6)', 'TROPLONGNOM', '/Q', -6)):
        c = e.appel('RL %s %s' % (a, b))
        e.ok('%s : code %d' % (titre, code), c == code, 'obtenu %r' % c)
    # fichier_op avec des chemins
    t = e.fl(4, '/A')
    e.ok('fichier_op(4, "/A") : un dossier : t[2] & 0x10, taille 0', t is not None and t[0] == 0 and t[1][2] & 0x10 and t[1][0] == 0 and t[1][1] == 0, 'obtenu %r' % (t,))
    e.racine_ok('FL 4 /A')
    t = e.fl(4, '/')
    e.ok('fichier_op(4, "/") : « un dossier de taille 0 » (§2.4)', t is not None and t[0] == 0 and t[1][0] == 0 and t[1][1] == 0 and t[1][2] & 0x10, 'obtenu %r' % (t,))
    e.racine_ok('FL 4 /')
    t = e.fl(4, '/A/X.C')
    e.ok('fichier_op(4, "/A/X.C") : taille %d, pas un dossier' % len(X), t is not None and t[0] == 0 and t[1][1] == len(X) and t[1][0] == 0 and not t[1][2] & 0x10, 'obtenu %r' % (t,))
    e.racine_ok('FL 4 /A/X.C')
    t = e.fl(4, '/A/ABSENT')
    e.ok('fichier_op(4, "/A/ABSENT") : −1', t is not None and t[0] == -1, 'obtenu %r' % (t,))
    t = e.fl(4, '/A/X.C/Z')
    e.ok('fichier_op(4, "/A/X.C/Z") : −3 ou −1 [ambigu]', t is not None and t[0] in (-3, -1), 'obtenu %r' % (t,))
    t = e.fl(1, '/A')
    e.ok('fichier_op(1, "/A") (ouvrir un dossier) : −2 (c\'est un dossier)', t is not None and t[0] == -2, 'obtenu %r' % (t,))
    e.racine_ok('FL 1 /A')
    t = e.fl(3, '/A')
    e.ok('fichier_op(3, "/A") (supprimer un dossier) : −2', t is not None and t[0] == -2, 'obtenu %r' % (t,))
    t = e.lq('OL /A/X.C')
    e.ok('ouvrir("/A/X.C") (la libc des .IRX prend des chemins, §6.3) : lit les %d octets, somme de contrôle juste' % len(X),
         t is not None and int(t[0]) == 1 and int(t[1]) == len(X) and (int(t[2], 16), int(t[3], 16)) == fletch(X), 'obtenu %r' % (t,))
    e.racine_ok('OL /A/X.C')
    t = e.lq('OL /A/ABSENT')
    e.ok('ouvrir("/A/ABSENT") : 0 (échec)', t is not None and int(t[0]) != 1, 'obtenu %r' % (t,))
    t = e.lq('WF /A/B/NEW.TXT 48454C4C4F')
    e.ok('creer("/A/B/NEW.TXT"), ecrire(HELLO), fermer() (la libc) : 0 ou 1 / ... / 1', t is not None and int(t[0]) == 1 and int(t[2]) == 1, 'obtenu %r' % (t,))
    e.racine_ok('WF /A/B/NEW.TXT')
    e.egal('...mdir : /A/B/NEW.TXT = « HELLO » (lu par ma lecture des clusters)', e.contenu('/A/B/NEW.TXT'), b'HELLO')
    t = e.lq('WF /ABSENT/F.TXT 41')
    e.ok('creer("/ABSENT/F.TXT") : négatif', t is not None and int(t[0]) != 1, 'obtenu %r' % (t,))
    t = e.lq('WF /A 41')
    e.ok('creer("/A") (un dossier) : négatif, et /A est toujours un dossier', t is not None and int(t[0]) != 1 and e.image()[1].arbre().get('/A', ('?',))[0] == 'd', 'obtenu %r' % (t,))
    e.egal('supprimer("/A/B/NEW.TXT") (la libc) : 1', e.lrc('SL /A/B/NEW.TXT', 'SL'), 1)
    e.racine_ok('SL')
    e.ok('...le fichier a disparu', e.contenu('/A/B/NEW.TXT') is None, '%r' % (e.contenu('/A/B/NEW.TXT'),))
    # lister
    e.appel('CD /A')
    l = e.ls('')
    img = e.image()[1]
    e.egal('lister("") : le dossier courant /A : les entrées de /A dans l\'ordre du répertoire (fichiers et dossiers, sans « . » ni « .. »)', l and [n for n, t, a in l[0]],
           [n for n, d, cl, t in img.vraies(img.arbre()['/A'][1])])
    e.egal('...les attributs : 0x10 pour les dossiers, tailles exactes pour les fichiers', l and sorted((n, t, bool(a & 0x10)) for n, t, a in l[0]),
           sorted((n, 0 if d else t, d) for n, d, cl, t in img.vraies(img.arbre()['/A'][1])))
    e.egal('...et lister rend 0 après la dernière', l and l[1], 0)
    e.racine_ok('LS')
    l = e.ls('/A/B')
    e.egal('lister("/A/B") : relu de /A : les entrées de /A/B', l and [n for n, t, a in l[0]], [n for n, d, cl, t in img.vraies(img.arbre()['/A/B'][1])])
    l = e.ls('/ABSENT')
    e.ok('lister("/ABSENT") : un code négatif (−1)', l is not None and l[0] == [] and l[1] == -1, 'obtenu %r' % (l,))
    l = e.ls('/A/X.C')
    e.ok('lister("/A/X.C") (un fichier) : −3 (pas un dossier)', l is not None and l[0] == [] and l[1] == -3, 'obtenu %r' % (l,))
    e.racine_ok('LS ABSENT')
    e.appel('CD /')
    e.cloture_racine('S88i')
    e.sain('S88i')
    return e


def fletch(octets):
    a = b = 0
    for x in octets:
        a = (a + x) & 0xFFFF
        b = (b + a) & 0xFFFF
    return a, b


# ======================================================================================================
#  S88j : lancer avec des chemins
# ======================================================================================================
def S88j_lancer_chemins(noyau):
    """S88j : lancer_avec et lancer avec des chemins ; la recherche (le dossier courant, puis /BIN, puis la racine) par l'API ; un programme introuvable ; l'enfant hérite du dossier courant."""
    g = P8.GEN
    fich = [('d', 'P'), ('d', 'Q'), ('f', 'P/ECHO8.IRX', lire(os.path.join(g, 'CODE.IRX'))), ('f', 'P/CWD8.IRX', lire(os.path.join(g, 'CWD8.IRX'))), ('f', 'Q/W.IRX', lire(os.path.join(g, 'ECHO8.IRX')))]
    e = EssaiD('S88j', noyau, fichiers=fich)
    e.boot_t()
    p = e.rc('LB 1 /P/CWD8.IRX', 'LB')
    e.ok('lancer_avec("/P/CWD8.IRX", "", 1) depuis la racine : une place', p is not None and p >= 0, 'obtenu %r' % p)
    e.racine_ok('LB')
    e.banc.images(12)
    r = e.lire(p) if p is not None and p >= 0 else None
    e.egal('...son dossier courant est celui de son LANCEUR (la racine), pas celui du dossier du fichier : « / » [ambigu : §2.2 dit « le dossier courant de celui-ci »]', r and r[1], b'/\n')
    if p is not None and p >= 0:
        e.fin_enfant(p)
    p = e.rc('LB 1 Q/W.IRX hello monde', 'LB')
    e.banc.images(12)
    r = e.lire(p) if p is not None and p >= 0 else None
    e.egal('lancer_avec("Q/W.IRX", "hello monde", 1) (chemin relatif) : l\'enfant écrit ses arguments', r and r[1], b'hello monde\n')
    if p is not None and p >= 0:
        e.fin_enfant(p)
    e.egal('lancer_avec("/Q/ABSENT.IRX") : −1', e.rc('LB 1 /Q/ABSENT.IRX', 'LB'), -1)
    e.egal('lancer_avec("/ABSENT/W.IRX") : −1', e.rc('LB 1 /ABSENT/W.IRX', 'LB'), -1)
    e.egal('lancer_avec("W.IRX") depuis la racine (W.IRX est dans /Q) : −1', e.rc('LB 1 W.IRX', 'LB'), -1)
    e.racine_ok('LB x3')
    e.egal('API8 : CD /Q', e.appel('CD /Q'), 0)
    p = e.rc('LB 1 W.IRX salut', 'LB')
    e.banc.images(12)
    r = e.lire(p) if p is not None and p >= 0 else None
    e.egal('depuis /Q : lancer_avec("W.IRX", "salut", 1) : trouvé dans le dossier courant', r and r[1], b'salut\n')
    if p is not None and p >= 0:
        e.fin_enfant(p)
    p = e.lancer('CWD8.IRX', None, 1)
    e.banc.images(12)
    r = e.lire(p) if p is not None and p >= 0 else None
    e.egal('depuis /Q : lancer_avec("CWD8.IRX") (qui n\'est qu\'à la racine, §2.2) : trouvé, « /Q »', r and r[1], b'/Q\n')
    if p is not None and p >= 0:
        e.fin_enfant(p)
    e.egal('API8 : CD /P', e.appel('CD /P'), 0)
    p = e.lancer('ECHO8.IRX', '5', 1)
    e.banc.images(12)
    e.egal('depuis /P : lancer_avec("ECHO8.IRX", "5", 1) : /P/ECHO8.IRX (qui est CODE 5) passe avant celui de la racine : code 5', e.fin_enfant(p) if p is not None and p >= 0 else None, (1, 5))
    e.egal('...lancer("ECHO8.IRX") (n° 16 : « comme lancer_avec(nom, "", 0) ») depuis /P : une place (le dossier courant d\'abord)', (e.rc('LX ECHO8.IRX', 'LX') or -1) >= 0, True)
    e.banc.images(12)
    e.egal('lancer("/ECHO8.IRX") (chemin absolu) : trouvé', (e.rc('LX /ECHO8.IRX', 'LX') or -1) >= 0, True)
    e.banc.images(12)
    e.egal('...API8 : CD /', e.appel('CD /'), 0)
    e.cloture_racine('S88j')
    return e


# ======================================================================================================
#  S88k : au hasard
# ======================================================================================================
def S88k_aleatoire(noyau):
    """S88k : des centaines d'opérations au hasard (mkdir, rmdir, mv, cd, créer, effacer) sur de petits noms, contre le modèle (modeles8d.ModeleFS) : les codes sont ceux du §2.4, l'arbre de la carte
    est celui du modèle (relu en Python toutes les 25 opérations), « . » et « .. » justes, fsck propre à la fin, FS_ROOT = la racine après chaque appel."""
    e = EssaiD('S88k', noyau, spc=1, size_mb=8)
    e.boot_t()
    graines = [int(x) for x in os.environ.get('IRCH_ALEA', '11,12').split(',')]
    n_ops = int(os.environ.get('IRCH_ALEA_N', '120'))
    m = MD.ModeleFS()
    base = e.base_plat()                          # TERMINAL, /BIN, les programmes d'essai : les opérations au hasard n'y touchent pas (A à E, X.TXT, Y.TXT, Z.C)
    cwd = '/'
    ecarts, faits, k, ambigus = [], 0, 0, 0
    for g in graines:
        for op, args in MD.suite_alea(g, n_ops):
            if any(m.ambigu(a, cwd) for a in args if isinstance(a, str)):
                ambigus += 1                      # un chemin qui passe par un fichier puis « .. » : le contrat ne tranche pas, on ne l'envoie pas
                continue
            k += 1
            m.occupes = {cwd}
            if op == 'cd':
                codes, nouveau = m.cd(args[0], cwd)
                r = e.appel('CD ' + args[0])
                if r == 0 and 0 in codes:
                    cwd = nouveau
            elif op == 'mkdir':
                codes, r = m.mkdir(args[0], cwd), e.appel('MK ' + args[0])
            elif op == 'rmdir':
                codes, r = m.rmdir(args[0], cwd), e.appel('RD ' + args[0])
            elif op == 'mv':
                codes, r = m.renommer(args[0], args[1], cwd), e.appel('RL %s %s' % args)
            elif op == 'rm':
                codes = m.supprimer(args[0], cwd)
                r = e.lappel('SL ' + args[0], 'SL')
                r = 0 if r == 1 else (-1 if r is not None else None)
            else:
                codes = m.creer(args[0], args[1], cwd)
                t = e.lq('WN %s %d' % (args[0], args[1]), max_images=3000)
                e.racine_ok('WN')
                r = 0 if t and int(t[0]) == 1 and int(t[2]) == 1 and int(t[3]) == 1 and int(t[1]) == args[1] else (-1 if t else None)
            bon = r is not None and ((r == 0 and codes == {0}) or (r != 0 and 0 not in codes and (r in codes or op in ('rm', 'creer'))))
            if op == 'cd' and codes != {0} and r == 0:
                bon = False
            if r is not None and r != 0 and 0 not in codes and op in ('rm', 'creer'):
                bon = True
            if bon and r == 0:
                faits += 1
            if not bon:
                ecarts.append('op %d (graine %d) : %s %r dans %s : le noyau rend %r, le modèle admet %s' % (k, g, op, args, cwd, r, sorted(codes) if isinstance(codes, set) else codes))
                break
            if k % 25 == 0:
                ch, img = e.image()
                got = {c: v for c, v in MD.plat_image(img).items() if c not in base}
                if got != m.plat():
                    ecarts.append('op %d (graine %d) : l\'arbre de la carte diffère du modèle : %s' % (k, g, sorted(set(got.items()) ^ set(m.plat().items()))[:6]))
                    break
        if ecarts:
            break
    if ambigus:
        e.note('S88k : %d opérations au hasard n\'ont pas été envoyées : leur chemin passe par un fichier ou un dossier inexistant avant un « .. » qui l\'annule (« X.TXT/.. », « ABSENT/../A ») ; le contrat §6.2 ne dit pas si « .. » annule le fichier ou si on résout morceau par morceau (−3/−1)' % ambigus)
    e.ok('%d opérations au hasard (graines %s) : chaque code rendu par le noyau est un code permis par le modèle du §2.4, et un succès du modèle est un succès du noyau' % (k, graines), not ecarts, ' ; '.join(ecarts[:3]))
    e.ok('...au moins 40 opérations ont réussi (le scénario a de la matière)', faits >= 40, '%d réussies' % faits)
    ch, img = e.image()
    plat = {c: v for c, v in MD.plat_image(img).items() if c not in base}
    e.ok('l\'arbre de la carte à la fin = celui du modèle (dossiers, fichiers, tailles)', plat == m.plat(), 'différences : %s' % sorted(set(plat.items()) ^ set(m.plat().items()))[:6])
    mauvais = []
    for chm, v in plat.items():
        if v != 'd' and img.contenu(chm) != bytes(97 + i % 26 for i in range(v)):
            mauvais.append(chm)
    e.ok('le contenu des fichiers créés (a b c ... z a b ...) est celui qu\'on a écrit', not mauvais, 'faux : %s' % mauvais[:5])
    e.egal('dossier_courant d\'API8 = celui du modèle', e.cwd_api(), cwd)
    e.cloture_racine('S88k')
    e.sain('S88k')
    return e


# ======================================================================================================
#  S88m, S88n, S88o, S88p : T22
# ======================================================================================================
OLD = texte_base(3000, 21)
SRC = texte_base(8000, 22)
PETIT = texte_base(1000, 23)


def carte_t22(nom, noyau, libres, fichiers=(), spc=1, size_mb=8, **kw):
    """Un EssaiD dont la carte (clusters de 512 octets) n'a plus que `libres` clusters libres (PLEIN.BIN la remplit) ; rend (e, clusters libres mesurés)."""
    e = EssaiD(nom, noyau, spc=spc, size_mb=size_mb, fichiers=[('f', 'OLD.TXT', OLD), ('f', 'SRC.TXT', SRC), ('f', 'PETIT.TXT', PETIT)] + list(fichiers), **kw)
    n = MD.remplir_jusqu_a(e.img, libres)
    e.banc = S8.B8.Banc8(e.img)
    return e, n


def etat_t22(e):
    """(Image, entrée brute de OLD.TXT, chaîne de OLD.TXT) de la carte maintenant."""
    ch, img = e.image()
    brut = img.entree_brute('/OLD.TXT')
    a = img.arbre().get('/OLD.TXT')
    return img, brut, (img.chaine_sure(a[2]) if a and a[0] == 'f' and a[1] else None)


def intact(e, titre, avant, libres_attendus=None, nom_nouveau=None):
    """T22 : OLD.TXT est INTACT octet pour octet (lu par mtype ET par ma lecture des clusters), son entrée de dossier (taille, premier cluster) et sa chaîne n'ont pas bougé,
    aucun cluster perdu, `libres_attendus` clusters libres (rien n'a fui), fsck propre ; `nom_nouveau` : ce fichier n'existe pas."""
    img, brut, chaine = etat_t22(e)
    ch = e.banc.carte_finale()
    e.ok('%s : OLD.TXT est intact octet pour octet (mtype)' % titre, SD8.mtype(ch, 'OLD.TXT') == OLD, 'mtype : %s octets au lieu de %d' % (len(SD8.mtype(ch, 'OLD.TXT') or b''), len(OLD)))
    e.ok('%s : ...et par ma lecture directe des clusters' % titre, img.contenu('/OLD.TXT') == OLD, '')
    e.ok('%s : ...l\'entrée de dossier de OLD.TXT (premier cluster, taille) et sa chaîne de clusters n\'ont pas bougé' % titre,
         brut is not None and avant[1] is not None and brut[26:32] == avant[1][26:32] and brut[20:22] == avant[1][20:22] and brut[28:32] == avant[1][28:32] and chaine == avant[2],
         'avant : %r %r ; après : %r %r' % (avant[1] and avant[1][26:32], avant[2], brut and brut[26:32], chaine))
    if libres_attendus is not None:
        e.ok('%s : %d clusters libres (rien n\'a fui : « libère dans la FAT les clusters déjà écrits »)' % (titre, libres_attendus), img.libres() == libres_attendus, '%d clusters libres' % img.libres())
    if nom_nouveau:
        e.ok('%s : %s n\'existe pas (une écriture ratée ne crée rien)' % (titre, nom_nouveau), ('/' + nom_nouveau) not in img.arbre(), '%s' % sorted(img.arbre()))
    e.sain(titre)
    return img


def carte_pleine_msg(r):
    """Un message d'erreur de carte apparaît à l'écran : « NOM : carte pleine » (−7) ou « NOM : erreur de la carte SD » (−8), §2.4. Les deux sont acceptés : une écriture par le flux de la libc
    (ecrire() rend 0, fermer() 0) ne dit pas POURQUOI elle a échoué, le Terminal ne peut donc pas toujours distinguer −7 de −8 ; l'essentiel de T22 est l'ancien fichier intact."""
    return any('carte pleine' in l or 'erreur de la carte SD' in l for l in r.sortie)


def S88m_t22_cp(noyau):
    """S88m (T22) : cp sur une carte presque pleine : le message « carte pleine », l'ancien fichier INTACT octet pour octet, fsck propre sans cluster perdu ; un cp qui tient réussit encore."""
    e, n = carte_t22('S88m', noyau, 5, api8=False)
    e.note('carte T22 : %d clusters libres de 512 octets ; OLD.TXT %d octets (%d clusters), SRC.TXT %d octets (%d clusters)' % (n, len(OLD), -(-len(OLD) // 512), len(SRC), -(-len(SRC) // 512)))
    e.boot_t()
    avant = etat_t22(e)
    e.ok('(préparation) il reste 5 clusters libres, moins que les %d de SRC.TXT' % -(-len(SRC) // 512), avant[0].libres() == 5, '%d' % avant[0].libres())
    r = e.cmd('cp SRC.TXT OLD.TXT', max_images=3000)
    e.ok('cp SRC.TXT OLD.TXT sur la carte pleine : le message d\'erreur apparaît (« … carte pleine »)', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    e.egal('...code 1', e.code(), 1)
    intact(e, 'S88m, cp qui échoue sur un fichier qui existe', avant, 5)
    r = e.cmd('cp SRC.TXT NEUF.TXT', max_images=3000)
    e.ok('cp SRC.TXT NEUF.TXT (un fichier qui n\'existe pas) sur la carte pleine : « carte pleine »', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    intact(e, 'S88m, cp qui échoue sur un nouveau fichier', avant, 5, 'NEUF.TXT')
    e.cmd('cp PETIT.TXT OK.TXT', max_images=3000)
    e.egal('cp PETIT.TXT OK.TXT (2 clusters : ça tient) réussit : OK.TXT = PETIT.TXT', e.contenu('/OK.TXT'), PETIT)
    img = e.image()[1]
    e.egal('...3 clusters libres', img.libres(), 3)
    e.cmd('cp PETIT.TXT OLD.TXT', max_images=3000)
    img = e.image()[1]
    e.egal('cp PETIT.TXT OLD.TXT (remplace un fichier de 6 clusters par un de 2, T13) : OLD.TXT = PETIT.TXT', img.contenu('/OLD.TXT'), PETIT)
    e.egal('...les 6 clusters de l\'ancien sont rendus : 3 + 6 − 2 = 7 libres', img.libres(), 7)
    e.sain('S88m, à la fin')
    return e


def S88m2_t22_cp_zero(noyau):
    """S88m2 (T22) : cp quand il ne reste AUCUN cluster libre : « carte pleine », l'ancien fichier intact, rien perdu."""
    e, n = carte_t22('S88m2', noyau, 0, api8=False)
    e.boot_t()
    avant = etat_t22(e)
    e.egal('(préparation) 0 cluster libre', avant[0].libres(), 0)
    r = e.cmd('cp SRC.TXT OLD.TXT', max_images=3000)
    e.ok('cp SRC.TXT OLD.TXT sans aucun cluster libre : « … carte pleine »', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    intact(e, 'S88m2, cp sur une carte à 0 cluster libre', avant, 0)
    r = e.cmd('cp SRC.TXT NEUF.TXT', max_images=3000)
    e.ok('cp SRC.TXT NEUF.TXT sans aucun cluster libre : « carte pleine »', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    intact(e, 'S88m2, cp d\'un nouveau fichier à 0 cluster libre', avant, 0, 'NEUF.TXT')
    return e


def S88n_t22_redirections(noyau):
    """S88n (T22) : la redirection « > » (cat ordinaire : au fil de l'eau ; programme : en mémoire puis écrite) et « >> » sur un fichier qui existe, carte presque pleine : message, ancien fichier intact, rien de perdu."""
    e, n = carte_t22('S88n', noyau, 5, api8=False)
    e.boot_t()
    avant = etat_t22(e)
    r = e.cmd('cat SRC.TXT > OLD.TXT', max_images=3000)
    e.ok('cat SRC.TXT > OLD.TXT sur la carte pleine : le message « carte pleine » apparaît', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    e.egal('...code 1', e.code(), 1)
    intact(e, 'S88n, cat > OLD.TXT', avant, 5)
    r = e.cmd('echo xxx >> OLD.TXT', max_images=3000)
    e.ok('echo xxx >> OLD.TXT (l\'ancien contenu, 6 clusters, est recopié dans le nouveau flux : il n\'y a que 5 clusters libres) : « carte pleine »', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    intact(e, 'S88n, echo >> OLD.TXT', avant, 5)
    r = e.cmd('compte 1200 > OLD.TXT', max_images=3000)
    e.ok('compte 1200 > OLD.TXT (un programme lancé : sa sortie est gardée en mémoire (4 893 caractères), puis écrite à la fin : 10 clusters, il y en a 5) : « carte pleine »', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    intact(e, 'S88n, compte 1200 > OLD.TXT', avant, 5)
    r = e.cmd('cat SRC.TXT > NEUF.TXT', max_images=3000)
    e.ok('cat SRC.TXT > NEUF.TXT (un nouveau fichier) : « carte pleine »', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    e.note('cat SRC.TXT > NEUF.TXT sur la carte pleine : NEUF.TXT %s' % ('existe' if '/NEUF.TXT' in e.image()[1].arbre() else 'n\'existe pas'))
    intact(e, 'S88n, cat > NEUF.TXT', avant, 5, 'NEUF.TXT')
    e.cmd('echo a > OLD.TXT')
    img = e.image()[1]
    e.egal('echo a > OLD.TXT (1 cluster : ça tient) : OLD.TXT = « a\\n »', img.contenu('/OLD.TXT'), b'a\n')
    e.egal('...les 6 clusters de l\'ancien sont rendus : 5 + 6 − 1 = 10 libres', img.libres(), 10)
    e.sain('S88n, à la fin')
    return e


def S88n2_t22_zero(noyau):
    """S88n2 (T22) : « > » sur un fichier qui existe quand il ne reste AUCUN cluster libre : message, ancien fichier intact."""
    e, n = carte_t22('S88n2', noyau, 0, api8=False)
    e.boot_t()
    avant = etat_t22(e)
    r = e.cmd('cat SRC.TXT > OLD.TXT', max_images=3000)
    e.ok('cat SRC.TXT > OLD.TXT à 0 cluster libre : « carte pleine »', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    intact(e, 'S88n2, cat > OLD.TXT à 0 cluster', avant, 0)
    r = e.cmd('echo x >> OLD.TXT', max_images=3000)
    e.ok('echo x >> OLD.TXT à 0 cluster libre : « carte pleine »', carte_pleine_msg(r), 'écran : %s' % r.sortie)
    intact(e, 'S88n2, echo >> OLD.TXT à 0 cluster', avant, 0)
    return e


def S88o_t22_editeur(noyau):
    """S88o (T22) : l'éditeur (Ctrl+S dans EDIT.IRX, §5.3) sur une carte presque pleine : « erreur : carte pleine » dans la ligne d'état, le texte reste marqué modifié, le fichier est INTACT octet pour octet,
    aucun cluster perdu ; une fois le texte assez court, Ctrl+S réussit."""
    import scenarios8e as E8
    L = ['ligne %03d : de quoi remplir quelques secteurs de la carte' % i for i in range(1, 201)]
    octs = E8.octets_de(L)
    clusters_old = -(-len(octs) // 512)
    libres = 14
    class EssaiED(E8.EssaiE):                  # l'éditeur du lot 3A + mes lectures de la carte
        image, sain, contenu, base_plat, arbre_egal, liste, fichier = (EssaiD.image, EssaiD.sain, EssaiD.contenu, EssaiD.base_plat, EssaiD.arbre_egal, EssaiD.liste, EssaiD.fichier)
    e = EssaiED('S88o', noyau, spc=1, size_mb=8, fichiers=[('f', 'PL.TXT', octs)])
    MD.remplir_jusqu_a(e.img, libres)
    e.banc = S8.B8.Banc8(e.img)
    if MODE['images']:
        raise ImageSeule(e)
    e.boot_t()
    ch0, img0 = e.image()
    brut0, chaine0 = img0.entree_brute('/PL.TXT'), img0.chaine_sure(img0.arbre()['/PL.TXT'][2])
    e.note('carte pleine : %d clusters libres ; PL.TXT %d octets (%d clusters)' % (img0.libres(), len(octs), clusters_old))
    m = E8.ouvre(e, 'PL.TXT', octs)
    e.op('ctrl_k', 32)
    e.op('ctrl_v', 3)
    e.verif('Ctrl+K ×32 puis Ctrl+V ×3 : le texte grossit de 64 lignes (264 lignes)', permis=[(m.l, 0), (m.l - 32, 0), (m.l - 32, m.c)])
    grand = len(m.octets())
    e.ok('(préparation) le texte (%d octets, %d clusters) ne tient pas dans les %d clusters libres' % (grand, -(-grand // 512), libres), -(-grand // 512) > libres, '')
    e.cle('s', True)
    msg = e.attendre_message(re.compile('erreur|enregistr'), 4000)
    e.ok('Ctrl+S sur la carte presque pleine : la ligne d\'état dit « erreur : carte pleine » (§5.3)', msg == 'erreur : carte pleine', 'message lu : %r' % (msg or getattr(e, 'dernier_msg', None)))
    e.verif('...le texte reste marqué modifié (« * » dans le titre) et l\'écran est celui du modèle', msg='erreur : carte pleine')
    img = e.image()[1]
    ch = e.banc.carte_finale()
    e.ok('...PL.TXT est INTACT octet pour octet (mtype), son entrée de dossier et sa chaîne n\'ont pas bougé (T22 : « l\'éditeur seul » n\'a pas besoin de EDIT.TMP)',
         SD8.mtype(ch, 'PL.TXT') == octs and img.entree_brute('/PL.TXT')[26:32] == brut0[26:32] and img.entree_brute('/PL.TXT')[28:32] == brut0[28:32] and img.chaine_sure(img.arbre()['/PL.TXT'][2]) == chaine0,
         'mtype : %s octets au lieu de %d' % (len(SD8.mtype(ch, 'PL.TXT') or b''), len(octs)))
    e.ok('...%d clusters libres (rien n\'a fui)' % libres, img.libres() == libres, '%d' % img.libres())
    e.ok('...aucun autre fichier (pas de EDIT.TMP ni de reste) : la carte n\'a que PL.TXT et PLEIN.BIN en plus des programmes', not [k for k in img.arbre() if k.upper().endswith('.TMP')], '%s' % sorted(img.arbre()))
    e.sain('S88o : après l\'échec de l\'enregistrement')
    # un texte plus court : l'enregistrement réussit
    e.op('ctrl_debut')
    for k in range(5):
        e.op('ctrl_k', 32)
        e.op('debut')
    e.verif('on coupe 160 lignes : le texte est plus court que l\'original (104 lignes, 12 clusters : il tient dans les 14 libres)', permis=[(0, 0)])
    petit = len(e.m.octets())
    e.ok('(préparation) le texte plus court (%d octets, %d clusters) tient dans les %d clusters libres' % (petit, -(-petit // 512), libres), -(-petit // 512) <= libres, '')
    e.cle('s', True)
    e.m.modif = False
    msg = e.attendre_message(re.compile('enregistr|erreur'), 4000)
    e.ok('Ctrl+S : cette fois l\'enregistrement réussit : « %s »' % E8.message_fichier(e.m.n), msg == E8.message_fichier(e.m.n), 'message lu : %r' % (msg or getattr(e, 'dernier_msg', None)))
    e.verif('...le titre n\'a plus de « * »')
    e.sauvegarde_ok('...PL.TXT = le texte du modèle', 'PL.TXT', e.m.octets())
    img = e.image()[1]
    e.ok('...clusters libres = %d + %d − %d (l\'ancien est rendu)' % (libres, clusters_old, -(-petit // 512)), img.libres() == libres + clusters_old - (-(-petit // 512)), '%d' % img.libres())
    e.sain('S88o : à la fin')
    return e


def S88p_t22_api(noyau):
    """S88p (T22) : l'écriture ratée par l'API (creer, ecrire jusqu'à l'échec, fermer) : l'ancien fichier n'est pas remplacé, les clusters déjà écrits sont rendus, X_WON = 0 (on peut écrire ensuite) ;
    et pour un nouveau fichier : rien n'est créé."""
    e, n = carte_t22('S88p', noyau, 5)
    e.boot_t()
    avant = etat_t22(e)
    t = e.lq('WN OLD.TXT 8000', max_images=6000)
    e.ok('creer("OLD.TXT") puis ecrire 8000 octets (il reste 5 clusters : l\'écriture ne peut pas aboutir) : un échec est rapporté, par ecrire (0) ou par fermer (0) [la libc peut garder les octets en mémoire jusqu\'à fermer : les deux lectures sont acceptées]', t is not None and (int(t[2]) != 1 or int(t[3]) != 1), 'obtenu %r' % (t,))
    e.note('WN OLD.TXT 8000 sur la carte pleine : creer %s, %s octets écrits, ecrire a rendu %s, fermer %s' % tuple(t[:4]) if t else 'pas de réponse')
    e.racine_ok('WN OLD.TXT')
    intact(e, 'S88p, creer/ecrire/fermer raté sur un fichier qui existe', avant, 5)
    t = e.lq('WN NEUF.TXT 8000', max_images=6000)
    e.ok('creer("NEUF.TXT") puis ecrire 8000 octets : un échec est rapporté (par ecrire ou par fermer)', t is not None and (int(t[2]) != 1 or int(t[3]) != 1), 'obtenu %r' % (t,))
    intact(e, 'S88p, creer/ecrire/fermer raté sur un nouveau fichier', avant, 5, 'NEUF.TXT')
    t = e.lq('WF PETIT2.TXT 6F6B')
    e.ok('X_WON est revenu à 0 : creer + ecrire « ok » + fermer réussit ensuite (fermer rend 1)', t is not None and int(t[0]) == 1 and int(t[2]) == 1, 'obtenu %r' % (t,))
    e.egal('...PETIT2.TXT = « ok »', e.contenu('/PETIT2.TXT'), b'ok')
    e.egal('renommer("PETIT2.TXT", "P3.TXT") rend 0 (pas de −9 : le flux d\'écriture est fermé)', e.rc('RN PETIT2.TXT P3.TXT', 'RN'), 0)
    e.cloture_racine('S88p')
    e.sain('S88p, à la fin')
    return e


# ======================================================================================================
SCENARIOS = [S88a_cd_pwd_mkdir, S88b_rmdir_mv_cp, S88c_cc_dossier, S88d_bin_t21, S88e_commandes_chemins, S88f_heritage, S88g_quitter, S88h_dossier_grandit, S88h2_petits_clusters,
             S88i_fonctions, S88j_lancer_chemins, S88k_aleatoire, S88m_t22_cp, S88m2_t22_cp_zero, S88n_t22_redirections, S88n2_t22_zero, S88o_t22_editeur, S88p_t22_api]
ECRITURES = {f.__name__ for f in SCENARIOS}


def compiler_essais_d():
    PD.tout_compiler()
    P6.tout_compiler()
    for n in ('FENETR2',):
        pass


def commandes_tapees():
    """Les chaînes tapées au Terminal par ce fichier (arguments constants de cmd, essai, taper_t) : pour vérifier qu'elles ont toutes une touche sur le clavier du moniteur (essais à vide)."""
    arbre = ast.parse(open(os.path.abspath(__file__), encoding='utf-8').read())
    out = []
    for n in ast.walk(arbre):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ('cmd', 'essai', 'taper_t', 'lancer_fond'):
            args = n.args[1:2] if n.func.attr == 'essai' else n.args[0:1]
            for a in args:
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    out.append(a.value)
    return out


def verifier_touches():
    """Chaque caractère tapé a une touche (clavier AZERTY du moniteur) : [(commande, caractère)] qui n'en ont pas."""
    mauvais = []
    for c in commandes_tapees():
        for ch in c:
            try:
                T.hid_car(ch)
            except ValueError:
                mauvais.append((c, ch))
    return mauvais


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=CFG['apps'])
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('--images', action='store_true', help='sans émulateur : fabrique et relit la carte de chaque scénario')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join('%s : %s' % (f.__name__, (f.__doc__ or '').strip().split('\n')[0]) for f in SCENARIOS))
        return 0
    CFG['apps'] = os.path.abspath(a.apps)
    choix = [f for f in SCENARIOS if not a.noms or any(f.__name__.startswith(x) for x in a.noms)]
    os.makedirs(SORTIE, exist_ok=True)
    if a.images:
        return boucle_images(choix, a)
    if not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX (sh os/faire.sh) : %s absent' % a.noyau)
        return 2
    if not BA.CA.principal_verifie():
        return 2
    try:
        compiler_essais_d()
    except Exception as ex:      # noqa: BLE001
        print('COMPILATION DES PROGRAMMES D\'ESSAI IMPOSSIBLE : %s' % ex)
        return 2
    return boucle(choix, a)


def boucle_images(choix, a):
    """--images : la carte de chaque scénario est faite (mtools) puis relue avec mes oracles ; on s'arrête avant le démarrage."""
    MODE['images'] = True
    try:
        compiler_essais_d()
    except Exception as ex:      # noqa: BLE001
        print('COMPILATION DES PROGRAMMES D\'ESSAI IMPOSSIBLE : %s' % ex)
        return 2
    noyau = os.path.join(SORTIE, 'noyau_factice.imx')
    with open(noyau, 'wb') as fh:
        fh.write(b'\x00\x00')
    S8.B8.Banc8 = lambda img, *x, **k: None
    ko = []
    for f in choix:
        try:
            f(noyau)
            ko.append((f.__name__, 'le scénario ne s\'est pas arrêté au démarrage'))
            continue
        except ImageSeule as s:
            e = s.essai
        except Bloque as ex:
            ko.append((f.__name__, 'bloqué : %s' % ex))
            continue
        img = MD.Image(e.img)
        fautes = MD.verifier_points(img) + MD.verifier_chaines(img)
        rc, txt = SD8.fsck(e.img)
        libres = img.libres()
        etat = 'OK' if not fautes and rc == 0 else 'ECHEC'
        print('%-26s carte : %5d clusters libres, %3d entrées, fsck %d, mes oracles : %s %s' % (f.__name__, libres, len(img.arbre()), rc, etat, ' ; '.join(fautes)[:200]))
        if etat != 'OK':
            ko.append((f.__name__, 'carte de départ : %s %s' % (fautes, txt[:200])))
        e.jeter()
    mauvais = verifier_touches()
    print('touches : %d commandes tapées, %d caractères sans touche %s' % (len(commandes_tapees()), len(mauvais), mauvais[:5]))
    if mauvais:
        ko.append(('touches', 'caractères sans touche : %s' % mauvais[:5]))
    for n, t in ko:
        print('   ECHEC [%s] %s' % (n, t))
    print('\n== --images : %d scénarios, %d échec(s)' % (len(choix), len(ko)))
    return 1 if ko else 0


def boucle(choix, a):
    tot_ok, tot, notes, echecs, par_banc, bloques = 0, 0, [], [], {}, []
    for f in choix:
        print('== %s : %s' % (f.__name__, (f.__doc__ or '').strip().split('\n')[0]))
        try:
            e = f(os.path.abspath(a.noyau))
        except Bloque as ex:
            bloques.append((f.__name__, str(ex)))
            print('   BLOQUÉ : %s' % ex)
            continue
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            echecs.append((f.__name__, 'exception : %r' % ex))
            tot += 1
            continue
        e.fin()
        tot += len(e.res)
        k = sum(1 for r in e.res if r[0])
        tot_ok += k
        b = par_banc.setdefault(f.__name__[:4], [0, 0])
        b[0] += k
        b[1] += len(e.res)
        par_banc[f.__name__] = [k, len(e.res)]
        notes += ['[%s] %s' % (f.__name__, t) for t in e.notes]
        echecs += [(f.__name__, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
    for suffixe in ('', '_' + CARTE_ID):                         # notes8d.txt (le dernier lancement) et notes8d_<carte>.txt
        with open(os.path.join(SORTIE, 'notes8d%s.txt' % suffixe), 'w') as fh:
            fh.write('\n'.join(notes) + '\n')
        with open(os.path.join(SORTIE, 'echecs8d%s.txt' % suffixe), 'w') as fh:
            fh.write('\n'.join('[%s] %s' % x for x in echecs) + '\n')
    print('\n== bilan : %d / %d cas OK ; %d échecs ; %d scénarios bloqués ; %d notes (sortie/notes8d.txt, sortie/echecs8d.txt)' % (tot_ok, tot, len(echecs), len(bloques), len(notes)))
    for n, t in bloques:
        print('   BLOQUÉ [%s] %s' % (n, t[:300]))
    for banc, (k, n) in sorted(par_banc.items()):
        if banc != banc.split('_')[0] or len(banc) > 5:
            print('   %s : %d / %d' % (banc, k, n))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:400]))
    return 0 if not echecs and not bloques else 1


if __name__ == '__main__':
    sys.exit(main())
