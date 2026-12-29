#!/usr/bin/env python3
"""banc_garder.py : banc INDÉPENDANT de l'étape 4 de MODELE.IRX (« garder »), écrit d'après les rapports 19, 17, 15, 14, 11 et 08 seuls.

    python banc_garder.py [MODELE.IRX] [groupe ...]
    groupes : interne format nom etoile questions fermer perte arret pleine limites piece hasard
Le groupe « interne » essaie le modèle Python seul (sans émulateur). La microSD est relue avec mtools et fsck.fat -n (tests/terminal/sdcard8.py).
Les positions sont tenues en dixièmes de mm (entiers). Les points que le contrat ne fixe pas portent « (choix du banc) » dans leur titre."""
import math
import os
import random
import re
import shutil
import sys
import traceback

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import numpy as np                       # noqa: E402
import banc_modele as B                  # noqa: E402
import banc_editer as E                  # noqa: E402
import banc_creer as C                   # noqa: E402
from banc_modele import BA, CUBE, ECHAP, ENTREE, MAJ, NOIR, FOND, Session, aretes, ferme, chercher, ok, lire_obj  # noqa: E402
from banc_editer import CTRL, RETOUR, dix, texte  # noqa: E402
from banc_creer import SUPPR, forme_boite, ajouter, mm, copie  # noqa: E402
from im1emu import SDCard                # noqa: E402
from im1rapide import SessionRapide, GfxCardRapide  # noqa: E402
sys.path.append(os.path.join(B.R, 'tests', 'terminal'))
import sdcard8 as SD8                    # noqa: E402
import modeles8d as M8                   # noqa: E402

NOYAU = B.R + '/build/carte_sd/IRCHYS.IMX'
PIECE = B.R + '/build/modele/PIECE.OBJ'
BOUTON_MENU = (54, 51)                   # la première fenêtre est en (40, 40) ; son bouton de menu en (+14, +11) (rapport 05)
FOND_MENU = (1100, 20)                   # un point libre du bureau
FOND_ARRET = 0x4518
ETEINDRE, QUITTER = '\xc9teindre', 'Quitter Irchystem'

A_CHANGE = 'a changé. Enregistrer ?'
L2 = {'change': 'o : oui     n : non     Échap : annuler', 'remplacer': 'o : oui     n : non     Échap : non',
      'perte': 'o : oui     n : non     Échap : non', 'nom': 'Entrée : enregistrer     Échap : abandonner'}
PERTE = 'Une partie du fichier sera perdue. Remplacer ?'


# ======================================================================== le modèle du fichier (rapport 19 §3 et §9)
def nombre(d):
    """Des dixièmes comme le modeleur les écrit : une décimale, un point, jamais « -0.0 » (la valeur est déjà arrondie)."""
    return '%s%d.%d' % ('-' if d < 0 else '', abs(d) // 10, abs(d) % 10)


def lu_dix(t):
    """(sommets en dixièmes, faces, couleurs) d'un texte OBJ valide."""
    s, f, c = lire_obj(t.replace('\r', ''))
    return [[int(round(10 * x)) for x in v] for v in s], f, c


def attendu_texte(v, f, coul):
    """Les octets exacts du fichier écrit."""
    l = ['# Irchystem'] + ['v ' + ' '.join(map(nombre, q)) for q in v]
    avant = None
    for q, c in zip(f, coul):
        if c != avant:
            l.append('usemtl ' + c)
            avant = c
        l.append('f ' + ' '.join(str(i + 1) for i in q))
    return ('\n'.join(l) + '\n').encode('ascii')


def perd(t):
    """La liste de ce que le fichier contient et que le modeleur ne sait pas garder (§3, §9)."""
    res = []
    for l in t.replace('\r', '').split('\n'):
        m = l.split()
        if not m or m[0].startswith('#'):
            continue
        if m[0] == 'v':
            if len(m) > 4:
                res.append('après les trois nombres')
            for x in m[1:4]:
                if '.' in x and x.split('.')[1][1:].strip('0'):
                    res.append('chiffre après le dixième')
        elif m[0] == 'f':
            if any('/' in x for x in m[1:]):
                res.append('coin a/b')
        elif m[0] == 'usemtl':
            if len(m) != 2 or m[1].lower() not in ('vert', 'gris', 'rouge', 'bleu', 'jaune', 'orange', 'peau'):
                res.append('couleur inconnue')
        else:
            res.append('ligne « %s »' % m[0])
    return res


def canon(coins, c):
    """Une face à une rotation près (le sens compte)."""
    return min(tuple(coins[i:] + coins[:i]) for i in range(len(coins))), c


def analyser(data):
    """Lecture STRICTE d'un fichier écrit. Rend (sommets, faces, couleurs) ou un texte qui dit ce qui ne va pas."""
    if data is None:
        return 'le fichier n\'existe pas'
    if b'\r' in data or not data.endswith(b'\n'):
        return 'fins de ligne : %r' % data[-30:]
    try:
        l = data.decode('ascii')[:-1].split('\n')
    except UnicodeDecodeError:
        return 'octets hors ASCII'
    if l[0] != '# Irchystem':
        return 'première ligne %r' % l[0]
    num = r'(-?(?:0|[1-9]\d*)\.\d)'
    v, f, coul, c, k = [], [], [], None, 1
    while k < len(l) and l[k].startswith('v '):
        m = re.fullmatch('v %s %s %s' % (num, num, num), l[k])
        if not m or '-0.0' in m.groups():
            return 'ligne %d : %r' % (k + 1, l[k])
        v.append([int(x.replace('.', '')) for x in m.groups()])
        k += 1
    neuve = False
    while k < len(l):
        m = re.fullmatch(r'usemtl (vert|gris|rouge|bleu|jaune|orange|peau)', l[k])
        if m:
            if neuve or m[1] == c:
                return 'ligne %d : usemtl sans changement de couleur' % (k + 1)
            c, neuve = m[1], True
        elif re.fullmatch(r'f( [1-9]\d*){3,64}', l[k]):
            q = [int(x) - 1 for x in l[k].split()[1:]]
            if c is None:
                return 'face avant tout usemtl'
            if max(q) >= len(v):
                return 'ligne %d : sommet inconnu' % (k + 1)
            f.append(q)
            coul.append(c)
            neuve = False
        else:
            return 'ligne %d : %r' % (k + 1, l[k])
        k += 1
    if neuve:
        return 'usemtl sans face à la fin'
    return v, f, coul


def meme_objet(data, v, f, coul=None, tol=0):
    """(juste ?, détail) : forme stricte du §3, et mêmes sommets et faces que le modèle, dans n'importe quel ordre. coul None : couleurs libres."""
    r = analyser(data)
    if isinstance(r, str):
        return False, r
    w, g, cg = r
    if (len(w), len(g)) != (len(v), len(f)):
        return False, 'fichier : %d sommets, %d faces ; attendu %d, %d' % (len(w), len(g), len(v), len(f))
    libres, image = list(range(len(v))), []
    for q in w:
        i = min(libres, key=lambda i: max(abs(a - b) for a, b in zip(q, v[i])), default=None)
        if max(abs(a - b) for a, b in zip(q, v[i])) > tol:
            return False, 'sommet %s absent du modèle' % q
        libres.remove(i)
        image.append(tuple(v[i]))
    vu = sorted(canon([image[i] for i in q], c if coul else '') for q, c in zip(g, cg))
    att = sorted(canon([tuple(v[i]) for i in q], coul[k] if coul else '') for k, q in enumerate(f))
    if vu != att:
        return False, 'faces différentes : %s' % [x for x in vu if x not in att][:2]
    return True, ''


def contour_piece():
    """Le contour extérieur (16 points, dixièmes) lu dans build/modele/PIECE.OBJ : les côtés droits, entre z = -3 et z = 3."""
    v, f, _ = lu_dix(open(PIECE, encoding='latin-1').read())
    aretes_ = {}
    for q in f:
        if sorted(v[i][2] for i in q) == [-30, -30, 30, 30]:
            a, b = [i for i in q if v[i][2] == -30]
            aretes_.setdefault(a, []).append(b)
            aretes_.setdefault(b, []).append(a)
    chaine = [min(aretes_)]
    while len(chaine) < len(aretes_):
        chaine.append(next(i for i in aretes_[chaine[-1]] if i not in chaine))
    return [(v[i][0], v[i][1]) for i in chaine]


# ======================================================================== les fichiers d'essai
def grille(n=256, pas=10):
    """n sommets en grille 16 x 16 (dixièmes), avec des valeurs négatives et entre -1 et 0."""
    return [[(i % 16) * pas - 84, (i // 16) * pas - 74, (i % 7) - 4] for i in range(n)]


def plate(n=256):
    return [[q[0], q[1], -4] for q in grille(n)]


def texte_de(v, f, coul=None):
    return attendu_texte(v, f, coul or ['vert'] * len(f)).decode()


def quads(n, rangs=15):
    cellules = [(x + 16 * y) for y in range(rangs) for x in range(15)]
    return [[c, c + 1, c + 17, c + 16] for c in (cellules * 2)[:n]]


SIX = ['vert', 'gris', 'rouge', 'bleu', 'jaune', 'orange']
SEPT = SIX + ['peau']
L256 = (plate(), quads(256), [SIX[i % 6] for i in range(256)])
L512 = (plate(512), quads(512, 31), [SIX[i % 6] for i in range(512)])
_ROND = [[int(round(800 * math.cos(2 * math.pi * i / 64))), int(round(800 * math.sin(2 * math.pi * i / 64))), -z * 10] for z in range(4) for i in range(64)]
L64 = (_ROND, [[64 * (k % 4) + i for i in range(64)] for k in range(32)], [SIX[k % 6] for k in range(32)])

# Un fichier qui ne perd rien, écrit autrement que le modeleur : commentaires, zéros en trop, entiers, faces avant usemtl, numéros négatifs,
# usemtl répété, majuscules, sommet qui ne sert à rien, valeurs entre -1 et 0, ± 999,9.
FORMAT = ('# un commentaire\nv -0.4 -10 -10.00\nv 10.0 -10.0 -10\nv 10 10.50 -10\nv -10 10 -10\n# un autre\nv -10 -10 10\nv 10 -10 10\nv 10 10 10\nv -10 10 10\n'
          'v -999.9 999.9 -0.1\nf 1 4 3 2\nusemtl vert\nf 5 6 7 8\nusemtl ROUGE\nf -9 -8 -4 -5\nf 2 3 7 6\nusemtl vert\nf 3 4 8 7\nusemtl gris\nusemtl bleu\nf 4 1 5 8\n')
CUBE_T = texte(CUBE)


# ======================================================================== la machine
class Sess(Session):
    """Comme banc_modele.Session, mais la carte est faite avec mtools : dossiers, petite carte, carte presque pleine, image reprise."""

    def __init__(self, nom, fichiers=None, dossiers=(), spc=8, size_mb=40, libres=None, terminal=False, image=None):
        os.makedirs(B.SORTIE, exist_ok=True)
        img = '%s/g_%s.img' % (B.SORTIE, nom)
        if image:
            shutil.copyfile(image, img)
        else:
            def octets(p):
                with open(p, 'rb') as fh:
                    return fh.read()
            entrees = [('f', 'IRCHYS.IMX', octets(NOYAU)), ('f', 'DEMARRE.TXT', b'TERMINAL.IRX\r\n' if terminal else b'MODELE.IRX\r\n')]
            entrees += [('f', 'MODELE.' + x, octets(B.PROG[:-3] + x)) for x in ('IRX', 'BK2', 'BK3', 'BK4')]
            if terminal:
                entrees += [('f', 'TERMINAL.' + x, octets(B.R + '/build/carte_sd/TERMINAL.' + x)) for x in ('IRX', 'BK2')]
            entrees += [('d', d) for d in dossiers]
            entrees += [('f', n, t if isinstance(t, bytes) else t.encode('latin-1')) for n, t in (fichiers or {}).items()]
            SD8.creer(img, entrees, spc=spc, size_mb=size_mb)
            if libres is not None:
                M8.remplir_jusqu_a(img, libres)
        self.nom, self.k, self.p = nom, int(terminal), (640, 360)
        b = self.b = BA.Banc.__new__(BA.Banc)
        b.img = img
        b.card = SDCard.from_image(img)
        b.carte = BA.CA.spec(None)
        b.gfx = BA.CA.fabriquer(GfxCardRapide, None)
        b.s = SessionRapide(os.path.join(BA.IM1, 'monitor_uart.hex'), b.card, gfx=b.gfx, timing='nouveau')
        b.cpu = b.s.cpu
        b.cpu.sd_timing = True
        b.pos_uart, b.texte_uart, b.lignes_vues = len(b.cpu.uart_tx), '', 0
        b.souris(0, 0, 0)
        b.demarrer()
        b.images(60)
        if not terminal:
            self.garer()

    # ---- la microSD ----
    def image_finale(self):
        d = bytearray(open(self.b.img, 'rb').read())
        for lba, sec in self.b.card.sectors.items():
            o = (lba - getattr(self.b.card, 'image_off', 0)) * 512
            if 0 <= o <= len(d) - 512:
                d[o:o + 512] = sec
        chemin = self.b.img + '.fin'
        with open(chemin, 'wb') as fh:
            fh.write(d)
        return chemin

    def fichier(self, nom):
        return SD8.mtype(self.image_finale(), nom)

    def racine(self, dossier=''):
        return sorted(n for n, _, _ in SD8.mdir(self.image_finale(), dossier))

    def ecritures(self):
        return sum(1 for t, _ in self.b.card.log if t == 'w')

    # ---- la liste, par le nom lu dans la case ----
    def cliquer_nom(self, nom):
        self.liste()
        cs = self.cases()
        if nom not in cs:
            ok('%s est dans la liste' % nom, False, [c for c in cs if c])
            return False
        i = cs.index(nom)
        self.clic(8 + 208 * (i // 20) + 30, 32 + 20 * (i % 20) + 8)
        self.garer()
        return True

    def ouvrir(self, nom):
        if not self.cliquer_nom(nom):
            return False
        r = self.attendre(lambda: self.titre_est(nom), 300)
        self.b.images(10)
        return r

    # ---- fenêtre et bureau ----
    def _cliquer_ecran(self, p, btn=1):
        self.aller(*p)
        self.b.images(3)
        self.b.clic(btn)
        self.b.images(8)

    def _ligne_menu(self, libelle, x0, y0, x1, y1):
        p = chercher(self.b.ecran565()[y0:y1, x0:x1], libelle)
        return (int(p[0][0]) + x0, int(p[0][1]) + y0) if p else None

    def fermer_fenetre(self):
        """Le bouton du menu de la fenêtre, puis « Fermer »."""
        self._cliquer_ecran(BOUTON_MENU)
        self.aller(700, 700)
        self.b.images(8)
        p = self._ligne_menu('Fermer', 30, 40, 340, 220)
        if not p:
            return self.juger('le menu de la fenêtre a une ligne « Fermer »', False)
        self._cliquer_ecran((p[0] + 20, p[1] + 8))
        self.garer()
        self.b.images(30)
        return True

    def menu_fond(self, libelle):
        self._cliquer_ecran(FOND_MENU, 2)
        self.aller(700, 700)
        self.b.images(8)
        p = self._ligne_menu(libelle, 1000, 0, 1280, 460)
        if not p:
            return self.juger('le menu du fond a « %s »' % libelle, False)
        self._cliquer_ecran((p[0] + 20, p[1] + 8))
        self.garer()
        self.b.images(20)
        return True

    def fenetre_fermee(self):
        a = self.b.ecran565()
        return bool((a[62:542, 45:685] == a[600, 1000]).mean() > 0.97)

    def arretee(self):
        """L'écran d'arrêt : 1280 x 720, rien que le fond et du noir."""
        if self.b.etat_affichage()['disp'] & 3 != 1:
            return False
        a = self.b.ecran565()
        noir = int((a == NOIR).sum())
        return a.shape == (720, 1280) and noir > 500 and int((a == FOND_ARRET).sum()) + noir == a.size

    def au_moniteur(self):
        return self.b.etat_affichage()['disp'] & 3 == 0


# ======================================================================== le modèle de la session
class Gardeur(C.Createur):
    """Createur, plus le nom de l'objet, ses couleurs connues et l'état enregistré (l'étoile)."""

    def __init__(self, nom, fichiers=None, **carte):
        self.fichiers = dict(fichiers or {})
        self.s = Sess(nom, self.fichiers, **carte)
        self.objets = {}
        self.place = None
        self.verts, self.faces, self.sel = [], [], set()
        self.vue = None
        self.fait, self.refait = [], []
        self.fil_de_fer = False
        self.objet = None                 # None : SANS NOM
        self.ident, self.sauve, self.compteur = 0, 0, 0
        self.ids_fait, self.ids_refait = [], []

    def nom_(self):
        return self.objet or 'SANS NOM'

    def etoile(self):
        return self.ident != self.sauve

    def titre(self):
        return self.nom_() + (' *' if self.etoile() else '')

    def _neuf_ident(self):
        self.compteur += 1
        return self.compteur

    # ---- l'annulation, suivie ----
    def poser(self, v, f, sel, niveau=True):
        if niveau and (v, f) != (self.verts, self.faces):
            self.ids_fait.append(self.ident)
            self.ids_refait = []
            self.ident = self._neuf_ident()
        super().poser(v, f, sel, niveau)

    def deplacer(self, i, d, ids=None):
        if not d:
            return
        self.ids_fait.append(self.ident)
        self.ids_refait = []
        self.ident = self._neuf_ident()
        super().deplacer(i, d, ids)

    def annuler(self, refaire=False):
        de, vers_ = (self.ids_refait, self.ids_fait) if refaire else (self.ids_fait, self.ids_refait)
        super().annuler(refaire)
        if de:
            vers_.append(self.ident)
            self.ident = de.pop()

    # ---- ouvrir, commencer ----
    def charger_modele(self, nom, t):
        """Le modèle devient le fichier `nom` de texte t, fraîchement ouvert."""
        v, f, _ = lu_dix(t)
        self.verts, self.faces, self.sel = v, f, set()
        self.objet = nom
        self.fait, self.refait, self.ids_fait, self.ids_refait = [], [], [], []
        self.ident = self.sauve = self._neuf_ident()
        self.vue = self.vue_depart()

    def ouvrir(self, nom, t=None):
        r = self.s.ouvrir(nom)
        t = t if t is not None else self.fichiers[nom]
        self.charger_modele(nom, t.decode() if isinstance(t, bytes) else t)
        return self.s.juger('%s s\'ouvre, sans étoile' % nom, r, 'titre')

    def vide_neuf(self, niveau=True):
        """Le modèle de N (ou B, C, P depuis la liste) : un objet vide, SANS NOM, sans étoile."""
        self.poser([], [], set(), niveau)
        self.objet = None
        self.sauve = self.ident
        self.vue = self.vue_depart()
        self.sel = set()

    def neuf(self):
        self.vider()
        self.s.car('n')
        self.s.b.images(10)
        self.vide_neuf()
        self.fil()

    def salir(self, x=100):
        """Un changement : une boîte de 10 mm de plus."""
        self.boite(x, x, x)
        self.vider()

    # ---- le bandeau et les questions ----
    def question(self):
        l1, l2 = self.lignes()
        if A_CHANGE in l1 and l2 == L2['change']:
            return 'change'
        if PERTE in l1 and l2 == L2['perte']:
            return 'perte'
        if 'existe. Remplacer ?' in l1 and l2 == L2['remplacer']:
            return 'remplacer'
        if l1.startswith('Enregistrer sous') and l2 == L2['nom']:
            return 'nom'
        return None

    def attend(self, titre, quoi, ligne1=None, images=400):
        """La question `quoi` est posée (None : aucune question) ; ligne1 : la ligne 1 exacte."""
        def juste():
            return self.question() == quoi and (ligne1 is None or self.lignes()[0] == ligne1)
        self.s.attendre(juste, images)
        return self.s.juger(titre, juste(), 'attendu %s « %s » ; vu « %s » / « %s »' % ((quoi, ligne1) + self.lignes()))

    def demande_change(self, titre):
        return self.attend(titre, 'change', '%s %s' % (self.nom_(), A_CHANGE))

    def repondre(self, c):
        if c == 'echap':
            self.s.touche(ECHAP)
        else:
            self.s.car(c)
        self.s.b.images(20)

    def titre_juste(self, titre):
        att = self.titre()
        self.s.attendre(lambda: self.s.titre_est(att), 100)
        return self.s.juger(titre + ' : titre « Modele - %s »' % att, self.s.titre_est(att), 'bandeau « %s »' % self.ligne())

    def verif_etoile(self, titre):
        """Titre et bandeau (sans sélection)."""
        r = self.titre_juste(titre)
        self.vider()
        att = self.titre()
        m = re.match(r'(.+?)\s{2,}\d+ sommets?', self.ligne())
        return self.s.juger(titre + ' : bandeau « %s »' % att, bool(m) and m[1] == att, 'vu « %s »' % self.ligne()) and r

    # ---- enregistrer ----
    def ctrl_s(self, sous=False):
        self.s.b.touche(BA.hid_lettre('s'), (CTRL, MAJ) if sous else (CTRL,))
        self.s.b.images(6)

    def msg(self, titre, m, images=1500):
        self.s.attendre(lambda: m in self.lignes()[1], images)
        return self.s.juger(titre + ' : « %s »' % m, self.lignes()[1] == m or m in self.lignes()[1], 'lignes « %s » / « %s »' % self.lignes())

    def nommer(self, t, entree=True):
        """Dans la saisie : efface (le contrat ne dit pas si elle part vide), tape t, Entrée."""
        for _ in range(9):
            self.s.touche(RETOUR)
        self.frapper(t)
        if entree:
            self.s.touche(ENTREE)
            self.s.b.images(20)

    def sauve_modele(self, nom):
        self.objet, self.sauve = nom, self.ident

    def enregistrer(self, titre, exact=None, coul=None, tol=0):
        """Ctrl+S sur un objet qui a un nom : message, pas d'étoile, fichier juste."""
        self.ctrl_s()
        self.msg(titre, 'enregistré : ' + self.objet)
        self.sauve_modele(self.objet)
        return self.verif_fichier(titre, exact, coul, tol)

    def verif_fichier(self, titre, exact=None, coul=None, tol=0):
        data = self.s.fichier(self.objet)
        if exact is not None:
            r = data == exact
            d = '' if r else 'vu %r ; attendu %r' % diff(data, exact)
        else:
            r, d = meme_objet(data, self.verts, self.faces, coul, tol)
        self.fichiers[self.objet] = data or b''
        return ok(titre + ' : %s juste' % self.objet, r, d)

    def propre(self, titre):
        code, t = SD8.fsck(self.s.image_finale())
        return ok(titre + ' : fsck.fat -n propre', code == 0, t[-300:])


def diff(a, b):
    """Les deux bouts à partir de la première différence."""
    if a is None:
        return None, b[:60]
    k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[max(k - 20, 0):k + 40], b[max(k - 20, 0):k + 40]


# ======================================================================== les groupes
def g_interne():
    """Le modèle Python seul."""
    ok('nombres', [nombre(d) for d in (-4, 0, 70, -164, 588, -9999)] == ['-0.4', '0.0', '7.0', '-16.4', '58.8', '-999.9'])
    ex = attendu_texte([[-164, 588, 70]] * 4, [[0, 1, 2, 3]], ['vert'])
    ok('l\'exemple du §3', ex.endswith(b'v -16.4 58.8 7.0\nusemtl vert\nf 1 2 3 4\n') and ex.startswith(b'# Irchystem\n'))
    for nom, t in (('CUBE', CUBE_T), ('FORMAT', FORMAT), ('256 faces', texte_de(*L256)), ('64 coins', texte_de(*L64))):
        v, f, c = lu_dix(t)
        d = attendu_texte(v, f, c)
        ok('%s : écrit puis relu, identique' % nom, analyser(d) == (v, f, c) and lu_dix(d.decode()) == (v, f, c) and meme_objet(d, v, f, c)[0], analyser(d) if isinstance(analyser(d), str) else '')
    ok('FORMAT ne perd rien, CUBE non plus', perd(FORMAT) == [] and perd(CUBE_T) == [], perd(FORMAT))
    ok('256 sommets, 256 faces, 1 024 coins ; 2 048 coins', (len(L256[0]), len(L256[1]), sum(map(len, L256[1]))) == (256, 256, 1024) and (len(L64[0]), sum(map(len, L64[1]))) == (256, 2048))
    for t in PERTES.values():
        ok('perte vue : %r' % t[1], perd(CUBE_T + t[1]) != [])
    for t in SANS_PERTE.values():
        ok('sans perte : %r' % t, perd(CUBE_T + t) == [], perd(CUBE_T + t))
    v, f, c = lu_dix(CUBE_T)
    d = attendu_texte(v, f, c)
    for quoi, mauvais in (('CRLF', d.replace(b'\n', b'\r\n')), ('usemtl répété', d.replace(b'f 2 3', b'usemtl vert\nf 2 3')), ('-0.0', d.replace(b'v -10.0', b'v -0.0', 1)),
                          ('deux décimales', d.replace(b'10.0', b'10.00', 1)), ('sans en-tête', d[12:]), ('face tournée à l\'envers', d.replace(b'f 1 2 6 5', b'f 5 6 2 1'))):
        ok('le juge refuse : ' + quoi, not meme_objet(mauvais, v, f, c)[0])
    pc = contour_piece()
    ok('contour de la pièce : 16 points, sans trait qui se coupe', len(set(pc)) == 16 and C.simple(pc), pc)
    ok('GROS dépasse les clusters laissés libres (10 x 512 octets)', len(texte_de(*L256)) > 20 * 512, len(texte_de(*L256)))
    brut = open(PIECE, 'rb').read()
    v, f, c = lu_dix(brut.decode('latin-1'))
    ok('PIECE.OBJ : déjà dans la forme du modeleur à la première ligne près', attendu_texte(v, f, c) == b'# Irchystem\n' + brut.split(b'\n', 1)[1])


def g_format():
    piece = open(PIECE, 'rb').read()
    e = Gardeur('format', {'FORMAT.OBJ': FORMAT, 'PIECE.OBJ': piece, 'CUBE.OBJ': CUBE_T})
    v, f, c = lu_dix(FORMAT)
    e.ouvrir('FORMAT.OBJ')
    e.fil(False)
    e.depart()
    e.s.b.images(20)
    avant = e.s.vue()
    e.enregistrer('FORMAT sans changement', attendu_texte(v, f, c))
    premier = e.s.fichier('FORMAT.OBJ')
    e.ouvrir('FORMAT.OBJ', premier)
    e.depart()
    e.s.b.images(30)
    e.s.juger('FORMAT rouvert : même image (opaque, couleurs)', (e.s.vue() == avant).all(), B.boite(e.s.vue() != avant))
    e.compte('FORMAT rouvert', 'FORMAT.OBJ')
    e.enregistrer('FORMAT rouvert puis réécrit : octet pour octet', premier)
    e.ouvrir('CUBE.OBJ')
    cv, cf, cc = lu_dix(CUBE_T)
    e.tout()
    e.depart()
    e.valeur(2, '9,6', 9.6)                                  # la face arrière passe à -0,4
    e.vider()
    e.enregistrer('cube déplacé : -0.4 écrit', attendu_texte([[x, y, z + 96] for x, y, z in cv], cf, cc))
    ok('« -0.4 » est bien dans le fichier', b' -0.4\n' in e.s.fichier('CUBE.OBJ'))
    # la pièce
    e.ouvrir('PIECE.OBJ')
    pv, pf, pc = lu_dix(piece.decode('latin-1'))
    e.enregistrer('PIECE.OBJ', attendu_texte(pv, pf, pc))
    garde = [l for l in e.s.fichier('PIECE.OBJ').split(b'\n') if l[:2] in (b'v ', b'f ') or l.startswith(b'usemtl')]
    ok('PIECE.OBJ : les mêmes lignes v, f et usemtl', garde == [l for l in piece.split(b'\n') if l[:2] in (b'v ', b'f ') or l.startswith(b'usemtl')])
    e.ouvrir('PIECE.OBJ', e.s.fichier('PIECE.OBJ'))
    e.compte('PIECE.OBJ rouvert', 'PIECE.OBJ')
    # fichier plus court que l'ancien : rien ne traîne
    e.tout() if not e.sel else None
    e.oter()
    e.boite()
    e.vider()
    e.enregistrer('tout supprimé puis une boîte : fichier plus court', None, ['gris'] * 6)
    ok('aucun fichier de plus ou de moins', e.s.racine() == sorted(['IRCHYS.IMX', 'DEMARRE.TXT', 'MODELE.IRX', 'MODELE.BK2', 'MODELE.BK3', 'MODELE.BK4', 'FORMAT.OBJ', 'PIECE.OBJ', 'CUBE.OBJ']), e.s.racine())
    # objets créés ici
    e.neuf()
    e.cylindre(7, 125, 101)
    e.bouger_forme(0, 300)
    e.boite(201, 75, 999)
    e.vider()
    e.ctrl_s()
    e.attend('SANS NOM : Ctrl+S demande un nom', 'nom')
    e.nommer('cree')
    e.msg('objets créés', 'enregistré : CREE.OBJ')
    e.sauve_modele('CREE.OBJ')
    e.verif_fichier('cylindre et boîte, en gris', None, ['gris'] * len(e.faces))
    premier = e.s.fichier('CREE.OBJ')
    e.ouvrir('CREE.OBJ', premier)
    e.etat('CREE rouvert', 'CREE.OBJ')
    e.enregistrer('CREE rouvert puis réécrit : octet pour octet', premier)
    e.propre('format')


def g_nom():
    e = Gardeur('nom', {'CUBE.OBJ': CUBE_T, 'AUTRE.OBJ': CUBE_T}, dossiers=['DOSSIER.OBJ'])
    base = e.s.racine()
    e.neuf()
    e.boite()
    e.vider()
    e.ctrl_s()
    e.attend('Ctrl+S, SANS NOM : la saisie', 'nom')
    e.s.juger('la saisie part vide (choix du banc)', e.lignes()[0] == 'Enregistrer sous   _.OBJ', e.lignes())
    e.nommer('piece2', False)
    e.attend('minuscules mises en majuscules', 'nom', 'Enregistrer sous   PIECE2_.OBJ')
    e.s.touche(RETOUR)
    e.attend('Retour arrière', 'nom', 'Enregistrer sous   PIECE_.OBJ')
    e.nommer('a.b c*/:+=?d', False)
    e.attend('caractères ignorés : . espace * / : + = ?', 'nom', 'Enregistrer sous   ABCD_.OBJ')
    e.nommer('Test-1_ax9z', False)
    e.attend('huit caractères au plus', 'nom', 'Enregistrer sous   TEST-1_A_.OBJ')
    e.nommer('abd', False)                             # le curseur (rapport 34 §9)
    e.s.touche(0x50)
    e.frapper('c')
    e.s.touche(0x4D)
    e.s.b.images(6)
    e.attend('curseur : « abd », ← c, Fin', 'nom', 'Enregistrer sous   ABCD_.OBJ')
    e.s.touche(0x4A)
    e.s.touche(SUPPR)
    e.s.touche(0x4D)
    e.s.b.images(6)
    e.attend('curseur : Début, Suppr, Fin', 'nom', 'Enregistrer sous   BCD_.OBJ')
    e.nommer('', False)
    e.attend('tout effacé', 'nom', 'Enregistrer sous   _.OBJ')
    e.s.touche(RETOUR)
    e.s.touche(ENTREE)
    e.s.b.images(20)
    e.attend('Entrée sans caractère : rien', 'nom', 'Enregistrer sous   _.OBJ')
    # pendant la saisie, le reste est sans effet ; la vue bouge au droit
    e.frapper('ab')
    e.s.b.touche(BA.hid_lettre('z'), (CTRL,))
    e.s.b.images(6)
    for h in (0x2B, SUPPR, 0x4F, 0x52):
        e.s.touche(h)
    e.s.clic(60, 60)
    e.s.garer()
    e.attend('Ctrl+Z, Tab, Suppr, flèches et clic : sans effet', 'nom', 'Enregistrer sous   AB_.OBJ')
    avant = e.s.vue()
    e.s.glisser(2, 60, 20)
    e.s.b.images(20)
    e.s.juger('bouton droit : la vue bouge pendant la saisie', (e.s.vue() != avant).any())
    e.attend('... et la saisie reste', 'nom', 'Enregistrer sous   AB_.OBJ')
    e.s.touche(ECHAP)
    e.attend('Échap abandonne', None)
    ok('Échap : aucun fichier écrit', e.s.racine() == base, e.s.racine())
    e.compte('... et rien n\'a changé (Ctrl+Z ignoré)', 'SANS NOM')
    e.titre_juste('toujours SANS NOM, étoile')
    # enregistrer
    e.ctrl_s()
    e.nommer('test-1_a')
    e.msg('Entrée', 'enregistré : TEST-1_A.OBJ')
    e.sauve_modele('TEST-1_A.OBJ')
    e.titre_juste('le nom tapé devient celui de l\'objet')
    e.verif_fichier('TEST-1_A', None, ['gris'] * 6)
    ok('un seul fichier de plus', e.s.racine() == sorted(base + ['TEST-1_A.OBJ']), e.s.racine())
    e.s.car('x')
    e.s.juger('le message s\'efface à la touche suivante', 'enregistré' not in e.lignes()[1], e.lignes())
    e.ctrl_s()
    e.msg('Ctrl+S ensuite : sans question', 'enregistré : TEST-1_A.OBJ')
    e.s.clic(60, 60)
    e.s.garer()
    e.s.juger('le message s\'efface au clic suivant', 'enregistré' not in e.lignes()[1], e.lignes())
    # remplacer
    e.salir()
    avant = e.s.fichier('CUBE.OBJ')
    e.ctrl_s(True)
    e.attend('Ctrl+Maj+S : la saisie', 'nom')
    for rep in ('n', 'echap'):
        e.nommer('cube')
        e.attend('nom qui existe : question', 'remplacer', 'CUBE.OBJ existe. Remplacer ?')
        e.s.car('z')
        e.s.clic(60, 60)
        e.s.garer()
        e.attend('autre touche et clic : la question reste', 'remplacer', 'CUBE.OBJ existe. Remplacer ?')
        e.repondre(rep)
        e.attend('%s : retour à la saisie' % rep, 'nom')
        ok('%s : CUBE.OBJ intact' % rep, e.s.fichier('CUBE.OBJ') == avant)
    e.nommer('cube')
    e.repondre('o')
    e.msg('o : remplacé', 'enregistré : CUBE.OBJ')
    e.sauve_modele('CUBE.OBJ')
    e.titre_juste('l\'objet prend le nom')
    e.verif_fichier('CUBE remplacé', None)
    # son propre nom : pas de question
    e.salir(50)
    e.ctrl_s(True)
    e.nommer('cube')
    e.msg('Ctrl+Maj+S avec son propre nom : sans question', 'enregistré : CUBE.OBJ')
    e.sauve_modele('CUBE.OBJ')
    e.verif_fichier('son propre nom', None)
    # Échap sur la saisie d'un « enregistrer sous » : le nom reste
    e.salir(60)
    e.ctrl_s(True)
    e.nommer('neuf', False)
    e.s.touche(ECHAP)
    e.titre_juste('Ctrl+Maj+S abandonné : ancien nom, étoile')
    ok('NEUF.OBJ n\'existe pas', e.s.fichier('NEUF.OBJ') is None)
    # un dossier qui porte le nom
    reste = e.s.racine()
    e.ctrl_s(True)
    e.nommer('dossier')
    if e.question() == 'remplacer':
        e.repondre('o')
    e.s.attendre(lambda: 'erreur : ' in e.lignes()[1], 600)
    e.s.juger('un dossier DOSSIER.OBJ : un message « erreur : … » (choix du banc : lequel est libre)', 'erreur : ' in e.lignes()[1], e.lignes())
    ok('le dossier est toujours un dossier, rien de plus sur la carte', ('DOSSIER.OBJ', True) in [(n, d) for n, d, _ in SD8.mdir(e.s.image_finale())] and e.s.racine() == reste, e.s.racine())
    if e.question():
        e.s.touche(ECHAP)
        e.s.touche(ECHAP)
    e.titre_juste('après l\'erreur : ancien nom, toujours modifié')
    e.enregistrer('Ctrl+S après l\'erreur : marche')
    # sans effet pendant un outil, dans la liste
    e.salir(70)
    n0 = e.s.ecritures()
    for outil, debut in (('b', 'Boîte'), ('c', 'Cylindre'), ('p', 'Contour'), ('e', 'Extruder'), ('k', 'Chanfrein')):
        if outil in 'ek' and not e.prendre([e.face_vers((0, 0, 1))]):
            continue
        e.s.car(outil)
        e.s.b.images(10)
        for sous in (False, True):
            e.ctrl_s(sous)
        e.s.b.images(30)
        e.s.juger('Ctrl+S et Ctrl+Maj+S pendant %s : sans effet' % outil.upper(), e.lignes()[0].startswith(debut) and e.s.ecritures() == n0, e.lignes())
        e.s.touche(ECHAP)
        e.vider()
    e.tout()
    e.depart()
    e.appuyer(0, 5)
    e.ctrl_s()
    e.s.b.images(30)
    e.s.juger('Ctrl+S pendant un tirage : sans effet', e.s.ecritures() == n0 and e.question() is None, e.lignes())
    e.s.touche(ECHAP)
    e.lacher()
    e.vider()
    e.s.car('o')
    e.s.attendre(e.s.liste_affichee, 60)
    e.ctrl_s()
    e.ctrl_s(True)
    e.s.b.images(30)
    e.s.juger('Ctrl+S dans la liste : sans effet', e.s.liste_affichee() and e.s.ecritures() == n0 and e.question() is None, e.lignes())
    e.s.touche(ECHAP)
    e.titre_juste('rien n\'a été enregistré')
    e.propre('nom')
    # le dossier courant du modeleur
    s = Sess('nom_sous', {'CUBE.OBJ': CUBE_T, 'SOUS/PETIT.OBJ': CUBE_T}, dossiers=['SOUS'], terminal=True)
    for ligne in ('cd sous', 'modele petit.obj'):
        s.b.taper(ligne + '\n')
        s.b.images(120)
    if s.juger('Terminal : PETIT.OBJ s\'ouvre dans SOUS', s.attendre(lambda: s.titre_est('PETIT.OBJ'), 400)):
        s.b.touche(BA.hid_lettre('s'), (CTRL, MAJ))
        s.b.images(10)
        s.b.taper('neuf\n')
        s.b.images(600)
        ok('le fichier va dans le dossier courant (SOUS)', s.fichier('SOUS/NEUF.OBJ') is not None and s.fichier('NEUF.OBJ') is None, (s.racine(), s.racine('SOUS')))


def _abandonner_pour(e, nom):
    """L'objet est modifié : choisir `nom`, répondre n."""
    data = e.s.fichier(nom)
    e.s.cliquer_nom(nom)
    e.demande_change('objet modifié : question avant d\'ouvrir %s' % nom)
    e.repondre('n')
    e.s.attendre(lambda: e.s.titre_est(nom), 300)
    e.charger_modele(nom, data.decode('latin-1'))


def g_etoile():
    e = Gardeur('etoile', {'CUBE.OBJ': CUBE_T, 'AUTRE.OBJ': CUBE_T})
    e.ouvrir('CUBE.OBJ')
    e.verif_etoile('à l\'ouverture')
    e.s.car('+')
    e.s.glisser(2, 40, 10)
    e.s.car('2')
    e.tout()
    e.verif_etoile('vue, rendu et sélection ne changent pas l\'objet')
    e.ctrl_s()
    e.msg('Ctrl+S sans changement', 'enregistré : CUBE.OBJ')
    n0 = e.s.ecritures()
    e.ctrl_s()
    e.s.b.images(200)
    ok('Ctrl+S sans changement réécrit quand même', e.s.ecritures() > n0, (n0, e.s.ecritures()))
    e.verif_etoile('après Ctrl+S sans changement')

    def bouger(d):
        e.vider()
        e.tout()
        e.depart()
        e.valeur(0, mm(d), d / 10)
        e.vider()
    bouger(30)
    e.verif_etoile('après un changement')
    e.annuler()
    e.verif_etoile('Ctrl+Z jusqu\'à l\'état du fichier')
    e.annuler(True)
    e.verif_etoile('Ctrl+Y')
    e.tout()
    e.ctrl_s()
    e.msg('Ctrl+S', 'enregistré : CUBE.OBJ')
    e.sauve_modele('CUBE.OBJ')
    e.verif_fichier('après le déplacement')
    e.verif('la sélection reste après Ctrl+S')
    e.verif_etoile('après Ctrl+S')
    e.annuler()
    e.compte('Ctrl+S garde les niveaux : Ctrl+Z', 'CUBE.OBJ')
    e.verif_etoile('Ctrl+Z après enregistrement')
    e.annuler(True)
    e.verif_etoile('Ctrl+Y revient à l\'état enregistré')
    # nouvelle branche
    e.annuler()
    bouger(-20)
    e.verif_etoile('changement après retour en arrière')
    e.annuler()
    e.verif_etoile('nouvelle branche, puis Ctrl+Z : l\'étoile reste')
    e.annuler(True)
    e.verif_etoile('puis Ctrl+Y')
    e.enregistrer('nouvelle branche enregistrée')
    e.verif_etoile('après')
    # tirage et saisie ramenés à zéro
    e.tout()
    e.depart()
    p = e.prise(0)
    u = e.vue.axe(0)
    e.appuyer(0, 6)
    q = np.round(p)
    e.s.vers(int(q[0]), int(q[1]), 1)
    e.s.b.images(10)
    e.lacher()
    e.verif_etoile('flèche tirée puis ramenée à zéro')
    e.tout()
    e.depart()
    e.appuyer(0, 6)
    e.s.touche(ECHAP)
    e.lacher()
    e.verif_etoile('tirage abandonné par Échap')
    e.tout()
    e.depart()
    e.valeur(0, '0', 0.0)
    e.verif_etoile('valeur 0 tapée')
    e.neuf()
    e.boite()
    e.vider()
    _abandonner_pour(e, 'AUTRE.OBJ')
    e.fil()
    e.prendre([e.face_vers((0, 0, 1))])
    e.s.car('e')
    e.tirer_e(40, lacher=False)
    p = np.round(e.prise_e(e.axe_e()))
    e.s.vers(int(p[0]), int(p[1]), 1)
    e.s.b.images(10)
    e.lacher()
    e.s.touche(ECHAP)
    e.verif_etoile('extrusion ramenée à zéro')
    # objet vide
    e.tout() if not e.sel else None
    e.oter()
    e.verif_etoile('fichier vidé : étoile')
    e.ctrl_s()
    e.msg('Ctrl+S sur un objet vide', 'rien à enregistrer')
    ok('le fichier n\'est pas vidé', e.s.fichier('AUTRE.OBJ') == CUBE_T.encode())
    e.ctrl_s(True)
    e.msg('Ctrl+Maj+S sur un objet vide (choix du banc)', 'rien à enregistrer')
    e.s.juger('... et aucun nom demandé', e.question() is None, e.lignes())
    e.s.car('n')
    e.s.b.images(30)
    e.s.juger('N sur un objet vide étoilé : aucune question', e.question() is None, e.lignes())
    e.vide_neuf()
    e.verif_etoile('après N')
    e.ctrl_s()
    e.msg('Ctrl+S, SANS NOM vide', 'rien à enregistrer')
    e.s.juger('... sans demander de nom', e.question() is None, e.lignes())
    e.boite()
    e.vider()
    e.verif_etoile('SANS NOM avec une boîte')
    e.annuler()
    e.verif_etoile('SANS NOM : Ctrl+Z jusqu\'au vide du départ')
    e.annuler(True)
    e.verif_etoile('Ctrl+Y')
    # 35 niveaux (§7), qu'un enregistrement ne coupe pas
    _abandonner_pour(e, 'CUBE.OBJ')
    e.tout()
    e.depart()
    for k in range(36):
        e.valeur(0, '0,1', 0.1)
        if k == 20:
            e.ctrl_s()
            e.s.b.images(300)
            e.sauve_modele('CUBE.OBJ')
    e.vider()
    e.verif_etoile('36 déplacements')
    for _ in range(35):
        e.annuler()
    e.fait, e.ids_fait = [], []
    e.tout() if not e.sel else None
    e.verif('35 Ctrl+Z')
    e.verif_etoile('35 Ctrl+Z : étoile')
    e.annuler()
    e.tout() if not e.sel else None
    e.verif('le 36e Ctrl+Z est sans effet (35 niveaux)')
    e.propre('etoile')


# ---------------------------------------------------------------- la question (§6)
def _ouvert_modifie(nom, sans_nom=False, fichiers=None):
    e = Gardeur(nom, fichiers or {'CUBE.OBJ': CUBE_T, 'AUTRE.OBJ': texte_de(*L64)})
    if sans_nom:
        e.neuf()
        e.boite()
        e.vider()
    else:
        e.ouvrir('CUBE.OBJ')
        e.fil()
        e.salir()
    return e


def _enregistre(e, titre):
    """Après « o » : CUBE.OBJ contient l'objet."""
    e.s.attendre(lambda: e.s.fichier('CUBE.OBJ') != CUBE_T.encode(), 900, 30)
    e.sauve_modele('CUBE.OBJ')
    e.verif_fichier(titre)


def _vers_liste(e):
    e.s.car('o')
    r = e.s.attendre(e.s.liste_affichee, 60)
    e.s.juger('O montre la liste sans rien demander', r and e.question() is None, e.lignes())


def g_questions():
    # N, et B / C / P depuis la liste
    for touche, debut in (('n', None), ('b', 'Boîte'), ('c', 'Cylindre'), ('p', 'Contour')):
        depuis = [False, True] if touche == 'n' else [True]
        for liste in depuis:
            t = touche.upper() + (' depuis la liste' if liste else '')
            e = _ouvert_modifie('q_%s%d' % (touche, liste))
            for rep in ('echap', 'n'):
                if liste:
                    _vers_liste(e)
                e.s.car(touche)
                e.demande_change(t + ' : question')
                if rep == 'echap':
                    avant = e.s.vue()
                    for c in 'abx1':
                        e.s.car(c)
                    e.s.clic(60, 60)
                    e.s.garer()
                    e.demande_change(t + ' : autres touches et clic sans effet')
                    e.s.glisser(2, 50, 10)
                    e.s.b.images(20)
                    if not liste:
                        e.s.juger(t + ' : le bouton droit bouge la vue', (e.s.vue() != avant).any())
                    e.demande_change(t + ' : la question reste après le droit')
                e.repondre(rep)
                ok(t + ' %s : CUBE.OBJ inchangé' % rep, e.s.fichier('CUBE.OBJ') == CUBE_T.encode())
                if rep == 'echap':
                    e.attend(t + ' Échap : plus de question', None)
                    if e.s.liste_affichee():
                        e.s.touche(ECHAP)
                    e.compte(t + ' Échap : l\'objet reste', 'CUBE.OBJ')
                    e.titre_juste(t + ' Échap')
                else:
                    ancien = (copie(e.verts, e.faces))
                    e.vide_neuf()
                    if debut:
                        e.s.juger(t + ' n : la saisie « %s » est ouverte' % debut, e.lignes()[0].startswith(debut), e.lignes())
                        e.s.touche(ECHAP)
                    e.titre_juste(t + ' n : SANS NOM sans étoile')
                    e.compte(t + ' n : objet vide')
                    if touche == 'n':
                        e.annuler()
                        e.sauve = -1
                        e.compte('%s n puis Ctrl+Z : l\'ancien objet, sans son nom' % t)
                        ok('... les mêmes nombres que l\'ancien', (len(e.verts), len(e.faces)) == (len(ancien[0]), len(ancien[1])))
                        e.titre_juste('... SANS NOM avec étoile (choix du banc)')
            e = _ouvert_modifie('q_%s%do' % (touche, liste))
            if liste:
                _vers_liste(e)
            e.s.car(touche)
            e.demande_change(t + ' : question')
            e.repondre('o')
            _enregistre(e, t + ' o : enregistré')
            e.vide_neuf()
            if debut:
                e.s.attendre(lambda: e.lignes()[0].startswith(debut), 100)
                e.s.juger(t + ' o : puis la touche fait son effet (%s)' % debut, e.lignes()[0].startswith(debut), e.lignes())
                e.s.touche(ECHAP)
            e.titre_juste(t + ' o')
            e.compte(t + ' o : objet vide')
    # sans changement : aucune question
    e = Gardeur('q_propre', {'CUBE.OBJ': CUBE_T, 'AUTRE.OBJ': CUBE_T})
    e.ouvrir('CUBE.OBJ')
    e.ouvrir('AUTRE.OBJ')
    e.s.juger('autre objet sans changement : pas de question', e.question() is None)
    for touche in 'nbcp':
        e.ouvrir('CUBE.OBJ')
        _vers_liste(e)
        e.s.car(touche)
        e.s.b.images(20)
        e.s.juger('%s depuis la liste sans changement : pas de question' % touche.upper(), e.question() is None, e.lignes())
        e.s.touche(ECHAP)
    e.ouvrir('CUBE.OBJ')
    e.salir()
    e.annuler()
    e.ouvrir('AUTRE.OBJ')
    e.s.juger('changement annulé par Ctrl+Z : pas de question', e.question() is None)
    e.s.car('b')
    e.s.touche(ECHAP)
    e.salir()
    e.s.car('b')
    e.s.juger('B hors de la liste : pas de question', e.question() is None and e.lignes()[0].startswith('Boîte'), e.lignes())
    e.s.touche(ECHAP)


def g_choisir():
    for quoi, cible in (('autre', 'AUTRE.OBJ'), ('meme', 'CUBE.OBJ')):
        t = 'choisir %s objet' % ('un autre' if quoi == 'autre' else 'le même')
        e = _ouvert_modifie('q_' + quoi)
        e.s.cliquer_nom(cible)
        e.demande_change(t + ' : question')
        e.repondre('echap')
        e.attend(t + ' Échap', None)
        e.s.juger(t + ' Échap : retour à l\'objet, plus de liste', not e.s.liste_affichee())
        e.compte(t + ' Échap', 'CUBE.OBJ')
        e.titre_juste(t + ' Échap')
        e.s.cliquer_nom(cible)
        e.demande_change(t + ' : la question revient')
        e.repondre('n')
        e.s.attendre(lambda: e.s.titre_est(cible), 300)
        ok(t + ' n : CUBE.OBJ inchangé', e.s.fichier('CUBE.OBJ') == CUBE_T.encode())
        e.charger_modele(cible, e.fichiers[cible])
        e.titre_juste(t + ' n : ouvert, sans étoile')
        e.etat(t + (' n : relu' if quoi == 'meme' else ' n'), cible)
        e = _ouvert_modifie('q_%s_o' % quoi)
        v, f = copie(e.verts, e.faces)
        e.s.cliquer_nom(cible)
        e.demande_change(t + ' : question')
        e.repondre('o')
        e.s.attendre(lambda: e.s.titre_est(cible), 900, 30)
        r, d = meme_objet(e.s.fichier('CUBE.OBJ'), v, f)
        ok(t + ' o : enregistré', r, d)
        e.charger_modele(cible, e.s.fichier(cible).decode())
        e.titre_juste(t + ' o : puis ouvert')
        e.etat(t + ' o', cible)
        e.propre(t)
    # SANS NOM : o demande le nom ; abandonner vaut Échap
    e = _ouvert_modifie('q_sansnom', sans_nom=True)
    base = e.s.racine()
    for geste in ('choisir', 'n'):
        if geste == 'choisir':
            e.s.cliquer_nom('CUBE.OBJ')
        else:
            e.s.car('n')
        e.demande_change('SANS NOM, %s : question (choix du banc : « SANS NOM a changé »)' % geste)
        e.repondre('o')
        e.attend('o demande d\'abord le nom', 'nom')
        e.s.touche(ECHAP)
        e.s.b.images(20)
        e.attend('abandon : vaut Échap', None)
        e.s.juger('... retour à l\'objet', not e.s.liste_affichee())
        e.compte('... l\'objet reste')
        ok('... rien d\'écrit', e.s.racine() == base, e.s.racine())
    v, f = copie(e.verts, e.faces)
    e.s.cliquer_nom('AUTRE.OBJ')
    e.repondre('o')
    e.nommer('cube')
    e.attend('nom qui existe : Remplacer', 'remplacer', 'CUBE.OBJ existe. Remplacer ?')
    e.repondre('echap')
    e.attend('Échap : retour à la saisie', 'nom')
    e.nommer('boite')
    e.s.attendre(lambda: e.s.titre_est('AUTRE.OBJ'), 900, 30)
    r, d = meme_objet(e.s.fichier('BOITE.OBJ'), v, f)
    ok('enregistré sous le nom tapé', r, d)
    ok('CUBE.OBJ intact', e.s.fichier('CUBE.OBJ') == CUBE_T.encode())
    e.charger_modele('AUTRE.OBJ', e.fichiers['AUTRE.OBJ'])
    e.titre_juste('puis le choix fait son effet')


# ---------------------------------------------------------------- fermer la fenêtre
def g_fermer():
    for rep in ('n', 'o'):
        e = _ouvert_modifie('f_' + rep)
        e.s.fermer_fenetre()
        e.s.juger('fermer : la fenêtre reste', not e.s.fenetre_fermee())
        e.demande_change('fermer : question')
        e.repondre('echap')
        e.s.b.images(60)
        e.s.juger('Échap : reste ouvert', not e.s.fenetre_fermee() and e.question() is None, e.lignes())
        e.compte('Échap : objet intact', 'CUBE.OBJ')
        v, f = copie(e.verts, e.faces)
        e.s.fermer_fenetre()
        e.demande_change('fermer de nouveau')
        e.repondre(rep)
        e.s.attendre(e.s.fenetre_fermee, 900, 30)
        e.s.juger('%s : la fenêtre se ferme' % rep, e.s.fenetre_fermee())
        if rep == 'n':
            ok('n : fichier inchangé', e.s.fichier('CUBE.OBJ') == CUBE_T.encode())
        else:
            r, d = meme_objet(e.s.fichier('CUBE.OBJ'), v, f)
            ok('o : enregistré', r, d)
        e.propre('fermer ' + rep)
    # sans rien à perdre
    for quoi in ('sans changement', 'après Ctrl+S', 'vide avec étoile', 'N'):
        e = Gardeur('f_%d' % len(quoi), {'CUBE.OBJ': CUBE_T})
        e.ouvrir('CUBE.OBJ')
        if quoi == 'après Ctrl+S':
            e.salir()
            e.enregistrer('avant de fermer')
        elif quoi == 'vide avec étoile':
            e.tout()
            e.oter()
        elif quoi == 'N':
            e.neuf()
        e.s.fermer_fenetre()
        e.s.attendre(e.s.fenetre_fermee, 120)
        e.s.juger('fermer, %s : aucune question' % quoi, e.s.fenetre_fermee())
    # pendant un outil, la liste
    for quoi in ('b', 'c', 'p', 'e', 'k', 'liste'):
        e = _ouvert_modifie('f_outil_' + quoi)
        if quoi == 'liste':
            _vers_liste(e)
        else:
            if quoi in 'ek':
                e.prendre([e.face_vers((0, 0, 1))])
            e.s.car(quoi)
            e.s.b.images(20)
            if quoi == 'p':
                e.taper_point((0, 0))
        e.s.fermer_fenetre()
        e.demande_change('fermer, %s ouvert : abandonné, question' % quoi.upper())
        e.repondre('echap')
        if e.s.liste_affichee():
            e.s.touche(ECHAP)
        e.compte('%s : rien de créé par l\'outil' % quoi.upper(), 'CUBE.OBJ')
    # pendant un tirage : bouton gauche tenu, menu de la fenêtre au bouton droit
    for genre in ('flèche', 'extrusion'):
        for sale in (True, False):
            e = Gardeur('f_tir_%s%d' % (genre[0], sale), {'CUBE.OBJ': CUBE_T})
            e.ouvrir('CUBE.OBJ')
            e.fil()
            if sale:
                e.salir()
            if genre == 'flèche':
                e.tout()
                e.depart()
                e.appuyer(0, 5)
            else:
                e.prendre([e.face_vers((0, 0, 1))])
                e.s.car('e')
                e.tirer_e(40, lacher=False)
            e.s.aller(*BOUTON_MENU, 1)
            e.s.b.images(4)
            e.s.b.bouton(3)
            e.s.b.bouton(1)
            e.s.b.images(8)
            p = e.s._ligne_menu('Fermer', 30, 40, 340, 220)
            if not p:
                print('NON ESSAYÉ : fermer pendant un tirage (%s) : le menu ne s\'ouvre pas bouton gauche tenu' % genre)
                e.s.b.bouton(0)
                continue
            e.s.aller(p[0] + 20, p[1] + 8, 1)
            e.s.b.images(4)
            e.s.b.bouton(3)
            e.s.b.bouton(1)
            e.s.b.images(10)
            e.s.b.bouton(0)
            e.s.garer()
            e.s.b.images(60)
            if sale:
                e.demande_change('fermer pendant un tirage (%s) : abandonné, question' % genre)
                e.repondre('echap')
                e.compte('tirage (%s) abandonné' % genre, 'CUBE.OBJ')
            else:
                e.s.juger('fermer pendant un tirage (%s), rien d\'autre changé : ferme sans question' % genre, e.s.fenetre_fermee(), e.lignes())
                ok('... fichier inchangé', e.s.fichier('CUBE.OBJ') == CUBE_T.encode())
    # pendant une question ou la saisie du nom : le contrat ne dit rien
    for quoi in ('question', 'saisie'):
        e = _ouvert_modifie('f_dans_' + quoi)
        if quoi == 'question':
            e.s.car('n')
        else:
            e.ctrl_s(True)
        e.s.b.images(20)
        e.s.fermer_fenetre()
        e.s.juger('fermer pendant la %s (choix du banc) : ouvert, une question ou la saisie, rien d\'écrit' % quoi,
                  not e.s.fenetre_fermee() and e.question() in ('change', 'nom') and e.s.fichier('CUBE.OBJ') == CUBE_T.encode(), e.lignes())
        for _ in range(3):
            e.s.touche(ECHAP)
        e.compte('... l\'objet est intact', 'CUBE.OBJ')
        e.s.fermer_fenetre()
        e.demande_change('... fermer ensuite : question')
        e.repondre('n')
        e.s.attendre(e.s.fenetre_fermee, 120)
        e.s.juger('... n : fermé', e.s.fenetre_fermee())
    # SANS NOM
    e = _ouvert_modifie('f_sansnom', sans_nom=True)
    v, f = copie(e.verts, e.faces)
    e.s.fermer_fenetre()
    e.demande_change('fermer SANS NOM : question (choix du banc : le nom dans la question)')
    e.repondre('o')
    e.attend('o : le nom d\'abord', 'nom')
    e.s.touche(ECHAP)
    e.s.b.images(60)
    e.s.juger('abandon : reste ouvert', not e.s.fenetre_fermee() and e.question() is None, e.lignes())
    e.s.fermer_fenetre()
    e.repondre('o')
    e.nommer('ferme')
    e.s.attendre(e.s.fenetre_fermee, 900, 30)
    e.s.juger('nom puis Entrée : enregistre et ferme', e.s.fenetre_fermee())
    r, d = meme_objet(e.s.fichier('FERME.OBJ'), v, f)
    ok('FERME.OBJ juste', r, d)


# ---------------------------------------------------------------- les pertes
PERTES = {
    'O': ('une ligne o', 'o Cube\n'), 'G': ('une ligne g', 'g groupe\n'), 'VN': ('des normales', 'vn 0 0 1\n'), 'VT': ('des textures', 'vt 0 0\n'),
    'MTL': ('mtllib', 'mtllib x.mtl\n'), 'S': ('une ligne s', 's off\n'), 'AB': ('un coin a/b', 'f 1/1 2/2 3/3\n'), 'AN': ('un coin a//n', 'f 1//1 2//1 3//1\n'),
    'COUL': ('une couleur inconnue', 'usemtl violet\nf 1 2 3\n'), 'DEC': ('un chiffre après le dixième', 'v 1.25 0 0\n'), 'W': ('un quatrième nombre', 'v 1 0 0 1.0\n'),
}
SANS_PERTE = {
    'commentaire': '# bonjour\n', 'zéros après le dixième': 'v 1.500 0 0\n', 'couleur en majuscules': 'usemtl BLEU\nf 1 2 3\n', 'numéros négatifs': 'f -8 -7 -6\n',
    'ligne vide (choix du banc)': '\n\n',
}


def g_perte():
    fichiers = {'P_%s.OBJ' % k: CUBE_T + t for k, (_, t) in PERTES.items()}
    propres = {'S%d.OBJ' % i: CUBE_T + t for i, t in enumerate(SANS_PERTE.values())}
    propres['CRLF.OBJ'] = CUBE_T.replace('\n', '\r\n')
    e = Gardeur('perte', dict(fichiers, **propres))
    for k, (quoi, _) in PERTES.items():
        nom = 'P_%s.OBJ' % k
        brut = fichiers[nom].encode('latin-1')
        v, f, c = lu_dix(fichiers[nom])
        e.ouvrir(nom)
        e.ctrl_s()
        e.attend('%s : Ctrl+S demande' % quoi, 'perte', PERTE)
        e.repondre('n')
        e.attend('%s, n' % quoi, None)
        ok('%s, n : rien ne change' % quoi, e.s.fichier(nom) == brut)
        e.ctrl_s()
        e.attend('%s : demande de nouveau' % quoi, 'perte', PERTE)
        e.repondre('echap')
        ok('%s, Échap : rien ne change' % quoi, e.s.fichier(nom) == brut)
        e.ctrl_s()
        e.repondre('o')
        e.msg('%s, o' % quoi, 'enregistré : ' + nom)
        e.verif_fichier('%s, o' % quoi, attendu_texte(v, f, c))
        e.ctrl_s()
        e.s.b.images(60)
        e.s.juger('%s : ensuite, plus de question' % quoi, e.question() is None, e.lignes())
    for nom, t in propres.items():
        quoi = 'CRLF (choix du banc)' if nom == 'CRLF.OBJ' else list(SANS_PERTE)[int(nom[1:-4])]
        e.ouvrir(nom)
        e.ctrl_s()
        e.msg('%s : sans question' % quoi, 'enregistré : ' + nom)
        e.verif_fichier(quoi, attendu_texte(*lu_dix(t)))
    e.propre('perte')
    # Ctrl+Maj+S
    perte = CUBE_T + 'o Cube\n'
    e = Gardeur('perte_sous', {'ORIG.OBJ': perte, 'VIEUX.OBJ': CUBE_T})
    e.ouvrir('ORIG.OBJ')
    e.ctrl_s(True)
    e.nommer('orig')
    e.attend('Ctrl+Maj+S, même nom : la même question', 'perte', PERTE)
    e.repondre('n')
    ok('n : original intact', e.s.fichier('ORIG.OBJ') == perte.encode())
    for _ in range(2):
        e.s.touche(ECHAP)
    e.titre_juste('nom inchangé')
    e.ctrl_s(True)
    e.nommer('vieux')
    e.attend('autre nom qui existe : Remplacer, pas la perte', 'remplacer', 'VIEUX.OBJ existe. Remplacer ?')
    e.repondre('o')
    e.msg('o', 'enregistré : VIEUX.OBJ')
    e.sauve_modele('VIEUX.OBJ')
    e.verif_fichier('sous un autre nom', attendu_texte(*lu_dix(perte)))
    ok('l\'original est gardé', e.s.fichier('ORIG.OBJ') == perte.encode())
    e.ctrl_s()
    e.msg('après un enregistrement sous un autre nom : Ctrl+S sans question', 'enregistré : VIEUX.OBJ')
    e.ouvrir('ORIG.OBJ')
    e.ctrl_s()
    e.attend('l\'original rouvert demande toujours', 'perte', PERTE)
    e.repondre('echap')
    e.ctrl_s(True)
    e.nommer('copie')
    e.msg('autre nom libre : aucune question', 'enregistré : COPIE.OBJ')
    ok('l\'original est gardé', e.s.fichier('ORIG.OBJ') == perte.encode())
    # venue du §6
    e = Gardeur('perte_q', {'ORIG.OBJ': perte, 'VIEUX.OBJ': CUBE_T})
    e.ouvrir('ORIG.OBJ')
    e.fil()
    e.salir()
    v, f = copie(e.verts, e.faces)
    for rep in ('n', 'echap'):
        e.s.cliquer_nom('VIEUX.OBJ')
        e.demande_change('choisir un autre : question')
        e.repondre('o')
        e.attend('o : puis la question de la perte', 'perte', PERTE)
        e.repondre(rep)
        e.attend('%s : vaut l\'Échap de la première question' % rep, None)
        e.s.juger('... retour à l\'objet', not e.s.liste_affichee())
        e.compte('... intact', 'ORIG.OBJ')
        e.titre_juste('... toujours modifié')
        ok('... fichier intact', e.s.fichier('ORIG.OBJ') == perte.encode())
    e.s.fermer_fenetre()
    e.repondre('o')
    e.attend('fermer, o : la question de la perte', 'perte', PERTE)
    e.repondre('n')
    e.s.b.images(60)
    e.s.juger('n : la fenêtre reste', not e.s.fenetre_fermee())
    e.s.cliquer_nom('VIEUX.OBJ')
    e.repondre('o')
    e.repondre('o')
    e.s.attendre(lambda: e.s.titre_est('VIEUX.OBJ'), 900, 30)
    r, d = meme_objet(e.s.fichier('ORIG.OBJ'), v, f)
    ok('o, o : enregistré', r, d)
    e.s.juger('puis VIEUX.OBJ ouvert', e.s.titre_est('VIEUX.OBJ'))


# ---------------------------------------------------------------- éteindre et quitter
def g_arret():
    def attend_toujours(e, titre):
        e.s.b.images(300)
        e.s.juger(titre + ' : l\'arrêt attend', not e.s.arretee() and not e.s.au_moniteur())
        e.demande_change(titre + ' : la question')

    def fini(e, titre, fin):
        fait = e.s.au_moniteur if fin == QUITTER else e.s.arretee
        e.s.attendre(fait, 1200, 10)
        r = fait()
        if not r:
            e.s.photo(titre)
        return ok(titre + (' : retour au moniteur' if fin == QUITTER else ' : écran d\'arrêt'), r)

    for k, fin in (('e', ETEINDRE), ('q', QUITTER)):
        t = 'Éteindre' if k == 'e' else 'Quitter'
        e = _ouvert_modifie('a_%s_n' % k)
        e.s.menu_fond(fin)
        attend_toujours(e, t)
        e.repondre('echap')
        e.s.b.images(300)
        e.s.juger(t + ', Échap : annulé', not e.s.arretee() and not e.s.au_moniteur() and not e.s.fenetre_fermee() and e.question() is None, e.lignes())
        e.compte(t + ', Échap : on travaille encore', 'CUBE.OBJ')
        e.s.menu_fond(fin)
        attend_toujours(e, t + ' de nouveau (la marque est restée)')
        e.repondre('n')
        fini(e, t + ', n', fin)
        ok(t + ', n : fichier inchangé', e.s.fichier('CUBE.OBJ') == CUBE_T.encode())
        e = _ouvert_modifie('a_%s_o' % k)
        v, f = copie(e.verts, e.faces)
        e.s.menu_fond(fin)
        attend_toujours(e, t)
        e.repondre('o')
        fini(e, t + ', o', fin)
        r, d = meme_objet(e.s.fichier('CUBE.OBJ'), v, f)
        ok(t + ', o : enregistré', r, d)
        e.propre(t + ', o')
    # SANS NOM
    e = _ouvert_modifie('a_sansnom', sans_nom=True)
    v, f = copie(e.verts, e.faces)
    base = e.s.racine()
    e.s.menu_fond(ETEINDRE)
    attend_toujours(e, 'SANS NOM')
    e.repondre('o')
    e.attend('SANS NOM, o : le nom', 'nom')
    e.s.b.images(200)
    e.s.juger('pendant la saisie : l\'arrêt attend', not e.s.arretee())
    e.s.touche(ECHAP)
    e.s.b.images(200)
    e.s.juger('abandonner la saisie annule l\'arrêt', not e.s.arretee() and e.question() is None and e.s.racine() == base, e.lignes())
    e.s.menu_fond(ETEINDRE)
    e.repondre('o')
    e.nommer('arret')
    fini(e, 'SANS NOM nommé', ETEINDRE)
    r, d = meme_objet(e.s.fichier('ARRET.OBJ'), v, f)
    ok('ARRET.OBJ juste', r, d)
    # rien à attendre
    for i, quoi in enumerate(('sans changement', 'après Ctrl+S', 'après Ctrl+Z', 'vide avec étoile', 'après N', 'sur la liste, rien d\'ouvert')):
        e = Gardeur('a_rien%d' % i, {'CUBE.OBJ': CUBE_T})
        if i < 5:
            e.ouvrir('CUBE.OBJ')
            e.fil()
        if i == 1:
            e.salir()
            e.enregistrer('avant d\'éteindre')
        elif i == 2:
            e.salir()
            e.annuler()
        elif i == 3:
            e.tout()
            e.oter()
        elif i == 4:
            e.neuf()
        e.s.menu_fond(ETEINDRE)
        e.s.attendre(e.s.arretee, 300)
        e.s.juger('Éteindre %s : n\'attend pas' % quoi, e.s.arretee())
    # liste ou outil à l'écran
    for quoi in ('liste', 'b', 'p'):
        e = _ouvert_modifie('a_dans_' + quoi)
        e.s.car('o' if quoi == 'liste' else quoi)
        e.s.b.images(20)
        e.s.menu_fond(ETEINDRE)
        attend_toujours(e, 'Éteindre, %s à l\'écran' % quoi.upper())
        e.repondre('n')
        fini(e, quoi.upper() + ', n', ETEINDRE)


# ---------------------------------------------------------------- carte pleine
def g_pleine():
    gros = texte_de(*L256)
    for libres in (0, 1, 3, 10):
        t = '%d cluster(s) libres' % libres
        e = Gardeur('pleine%d' % libres, {'GROS.OBJ': gros, 'AUTRE.OBJ': CUBE_T}, spc=1, size_mb=8, libres=libres)
        base = e.s.racine()
        e.ouvrir('GROS.OBJ')
        e.fil()
        def intact(quoi):
            img = e.s.image_finale()
            ok(t + ', %s : GROS.OBJ intact octet pour octet' % quoi, SD8.mtype(img, 'GROS.OBJ') == gros.encode())
            ok(t + ', %s : AUTRE.OBJ intact' % quoi, SD8.mtype(img, 'AUTRE.OBJ') == CUBE_T.encode())
            ok(t + ', %s : aucun fichier de plus ni de moins' % quoi, e.s.racine() == base, e.s.racine())
            code, sortie = SD8.fsck(img)
            ok(t + ', %s : fsck.fat -n propre' % quoi, code == 0, sortie[-300:])
            ok(t + ', %s : clusters libres inchangés' % quoi, SD8.fat_info(img)[0] == libres, SD8.fat_info(img)[0])
        e.tout()                                            # GROS a déjà 256 sommets : on le modifie en le déplaçant
        e.depart()
        e.valeur(2, '0,5', 0.5)
        e.vider()
        for essai in range(3):
            e.ctrl_s()
            e.msg(t + ', essai %d' % (essai + 1), 'erreur : carte pleine')
            e.titre_juste(t + ' : toujours modifié')
            e.s.car('x')
        intact('Ctrl+S')
        e.compte(t + ' : objet inchangé', 'GROS.OBJ')
        e.ctrl_s(True)
        e.nommer('neuf')
        e.msg(t + ', sous un nouveau nom', 'erreur : carte pleine')
        e.titre_juste(t + ' : l\'ancien nom reste')
        intact('Ctrl+Maj+S')
        e.ctrl_s(True)
        e.nommer('autre')
        e.repondre('o')
        e.msg(t + ', en remplaçant un autre', 'erreur : carte pleine')
        intact('Remplacer')
        e.s.cliquer_nom('AUTRE.OBJ')
        e.demande_change(t + ' : choisir un autre')
        e.repondre('o')
        e.msg(t + ', o raté', 'erreur : carte pleine')
        e.s.juger(t + ' : vaut Échap (retour à l\'objet)', not e.s.liste_affichee() and e.question() is None, e.lignes())
        e.titre_juste(t + ' : toujours GROS.OBJ *')
        e.s.fermer_fenetre()
        e.repondre('o')
        e.msg(t + ', fermer puis o', 'erreur : carte pleine')
        e.s.juger(t + ' : la fenêtre reste', not e.s.fenetre_fermee())
        e.s.menu_fond(ETEINDRE)
        e.repondre('o')
        e.s.b.images(600)
        e.s.juger(t + ', Éteindre puis o : pas d\'arrêt', not e.s.arretee() and 'erreur : carte pleine' in e.lignes()[1], e.lignes())
        intact('après les cinq ratés')
        e.s.menu_fond(ETEINDRE)
        e.demande_change(t + ' : la marque est restée')
        e.repondre('n')
        e.s.attendre(e.s.arretee, 600)
        e.s.juger(t + ', n : arrêt', e.s.arretee())


# ---------------------------------------------------------------- les limites
def g_limites():
    fichiers = {'L256.OBJ': texte_de(*L256), 'L512.OBJ': texte_de(*L512), 'L64.OBJ': texte_de(*L64)}
    v = grille()
    fichiers['SOM.OBJ'] = texte_de(v, [[0, 15, 255]])        # 253 sommets ne servent à aucune face
    e = Gardeur('limites', fichiers)
    for nom, (v, f, c) in (('L256.OBJ', L256), ('L512.OBJ', L512), ('L64.OBJ', L64), ('SOM.OBJ', (v, [[0, 15, 255]], ['vert']))):
        e.ouvrir(nom)
        e.fil()
        att = attendu_texte(v, f, c)
        e.enregistrer(nom + ' : aller', att)
        e.compte(nom + ' après écriture', nom)
        e.tout()
        e.depart()
        e.valeur(2, '-0,1', -0.1)
        e.vider()
        v2 = [[x, y, z - 1] if any(i in q for q in f) else [x, y, z] for i, (x, y, z) in enumerate(v)]
        e.verts = [list(q) for q in v2]                      # A ne choisit peut-être pas les sommets inutilisés : voir le rapport du banc
        data = None
        e.ctrl_s()
        e.msg(nom + ' déplacé', 'enregistré : ' + nom)
        e.sauve_modele(nom)
        data = e.s.fichier(nom)
        tout = [[x, y, z - 1] for x, y, z in v]
        ok(nom + ' déplacé : fichier juste (sommets inutilisés déplacés ou non par A)', data in (attendu_texte(v2, f, c), attendu_texte(tout, f, c)), diff(data, attendu_texte(tout, f, c)))
        e.ouvrir(nom, data)
        e.compte(nom + ' : retour', nom)
        e.enregistrer(nom + ' rouvert puis réécrit : identique', data)
    e.propre('limites')


# ---------------------------------------------------------------- la pièce, éteinte puis rouverte
def g_piece():
    pts = contour_piece()
    e = Gardeur('piece', {'CUBE.OBJ': CUBE_T})
    e.neuf()
    ok('contour de 16 points tapés', e.contour(pts, taper=True) is None)
    e.prendre([0])
    ok('extrusion de 14 mm', e.extrusion(140) is None)
    e.prendre([e.face_vers((0, 0, 1))])
    ok('chanfrein de 4 mm devant', e.chanfreiner(40) is None)
    ok('une face derrière', e.prendre([e.face_vers((0, 0, -1))]))
    ok('chanfrein de 4 mm derrière', e.chanfreiner(40) is None)
    ok('modèle : 64 sommets, 112 arêtes, 50 faces, fermé', (len(e.verts), len(aretes(e.faces)), len(e.faces)) == (64, 112, 50) and ferme(e.faces))
    e.etat('la pièce')
    pv, pf, _ = lu_dix(open(PIECE, encoding='latin-1').read())
    r, d = meme_objet(attendu_texte(e.verts, e.faces, ['gris'] * 50), [[x, y, z + 70] for x, y, z in pv], pf, None, 1)
    ok('modèle : les cotes de PIECE.OBJ à 0,1 près', r, d)
    e.ctrl_s()
    e.attend('Ctrl+S : un nom', 'nom')
    e.nommer('piece2')
    e.msg('la pièce', 'enregistré : PIECE2.OBJ')
    e.sauve_modele('PIECE2.OBJ')
    e.verif_fichier('la pièce (couleurs libres : extrusion et chanfrein)', None, None, 1)
    premier = e.s.fichier('PIECE2.OBJ')

    def images(g):
        res = []
        for mode in ('3', '1', '2'):
            g.s.car(mode)
            g.s.car('d')
            g.s.b.images(60)
            res.append(g.s.vue().copy())
        return res
    e.vider()
    avant, haut = images(e), e.lignes()[0]
    e.s.menu_fond(ETEINDRE)
    e.s.attendre(e.s.arretee, 600)
    e.s.juger('enregistrée : « Éteindre » ne demande rien', e.s.arretee())
    e.propre('pièce')
    image = e.s.image_finale()
    g = Gardeur.__new__(Gardeur)
    g.__dict__.update(e.__dict__)
    g.s = Sess('piece_redemarree', image=image)
    g.place = None
    ok('après redémarrage : PIECE2.OBJ identique sur la carte', g.s.fichier('PIECE2.OBJ') == premier)
    g.ouvrir('PIECE2.OBJ', premier or b'')
    apres, bas = images(g), g.lignes()[0]
    g.s.juger('rouverte : même bandeau', haut == bas, '« %s » puis « %s »' % (haut, bas))
    for nom, a, b in zip(('fil de fer', 'opaque', 'transparent'), avant, apres):
        g.s.juger('rouverte : même image en %s' % nom, (a == b).all(), B.boite(a != b))
    g.enregistrer('réécrite : octet pour octet', premier)
    g.propre('pièce rouverte')


# ---------------------------------------------------------------- le hasard
def g_hasard():
    rnd = random.Random(1926)
    e = Gardeur('hasard', {'DEPART.OBJ': CUBE_T})
    e.ouvrir('DEPART.OBJ')
    e.fil()
    faits, x = [], 300

    def note(t):
        faits.append('%d:%s' % (len(faits), t))
        return ' | '.join(faits[-8:])
    for n in range(45):
        quoi = rnd.choice(['boite', 'deplacer', 'deplacer', 'extruder', 'supprimer', 'annuler', 'annuler', 'annuler', 'refaire', 'refaire', 'garder', 'garder', 'garder', 'rouvrir'])
        if quoi in ('deplacer', 'extruder', 'supprimer') and not e.faces:
            quoi = 'boite'
        if quoi in ('boite', 'extruder') and (len(e.verts) > 100 or x > 3000):
            quoi = 'supprimer' if e.faces else 'annuler'
        suite = note(quoi)
        if quoi == 'boite':
            e.boite(*[rnd.choice([80, 100, 151]) for _ in range(3)])
            e.bouger_forme(0, x)
            x += 300
        elif quoi == 'deplacer':
            d = rnd.choice([-30, -4, -1, 5, 20])
            e.vider()
            e.tout()
            e.depart()
            e.valeur(rnd.choice([1, 2]), mm(d), d / 10)
        elif quoi == 'extruder':
            if e.prendre([rnd.randrange(len(e.faces))]):
                r = e.extrusion(rnd.choice([30, 50, -20]))
                if r:
                    e.message(suite, r)
                    e.s.touche(ECHAP)
        elif quoi == 'supprimer':
            if e.prendre([rnd.randrange(len(e.faces))]):
                e.oter()
        elif quoi in ('annuler', 'refaire'):
            e.annuler(quoi == 'refaire')
        elif quoi == 'garder':
            e.vider()
            e.ctrl_s()
            if not e.faces:
                e.msg(suite, 'rien à enregistrer')
            else:
                e.msg(suite, 'enregistré : ' + e.objet)
                e.sauve_modele(e.objet)
                if not e.verif_fichier('hasard %d' % n):
                    print('     suite : ' + suite)
                    break
        elif quoi == 'rouvrir':
            e.vider()
            if not e.s.cliquer_nom('DEPART.OBJ'):
                break
            if e.etoile() and e.faces:
                if not e.demande_change(suite):
                    break
                e.repondre('n')
            e.s.b.images(60)
            data = e.s.fichier('DEPART.OBJ')
            e.charger_modele('DEPART.OBJ', data.decode('latin-1'))
        e.vider()
        if not e.titre_juste('hasard %d (%s)' % (n, quoi)) or not e.compte('hasard %d (%s)' % (n, quoi), 'DEPART.OBJ'):
            print('     suite : ' + suite)
            break
    e.montre('hasard : image à la fin')
    e.propre('hasard')


GROUPES = dict(interne=g_interne, format=g_format, nom=g_nom, etoile=g_etoile, questions=g_questions, choisir=g_choisir, fermer=g_fermer,
               perte=g_perte, arret=g_arret, pleine=g_pleine, limites=g_limites, piece=g_piece, hasard=g_hasard)

if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] not in GROUPES:
        B.PROG = os.path.abspath(args.pop(0))
    inconnus = [a for a in args if a not in GROUPES]
    if inconnus:
        sys.exit('groupes inconnus : %s ; groupes : %s' % (inconnus, ' '.join(GROUPES)))
    for g in args or list(GROUPES):
        print('---- ' + g, flush=True)
        try:
            GROUPES[g]()
        except Exception as ex:          # noqa: BLE001  (un groupe qui casse n'arrête pas les autres)
            traceback.print_exc()
            ok('groupe %s interrompu' % g, False, ex)
    print('%d cas, ECHECS : %d' % (B.total, B.faux))
    sys.exit(1 if B.faux else 0)
