#!/usr/bin/env python3
"""scenarios8e.py : le banc S87 (l'éditeur EDIT.IRX) du contrat 08 §8, écrit d'après le CONTRAT seul (rapports/08_terminal.md : §5, §8, §3.6, §11), sans lire apps/edit.c,
lib/banques.s ni lib/banques.h (on n'inclut banques.h que dans BANQ8 : l'interface est celle du §5.4).

    python3 scenarios8e.py [--noyau IRCHYS.IMX] [--apps DIR] [--faux] [--liste] [S87 | S87a | S87h ...]

L'éditeur essayé est EDIT.IRX de --apps (par défaut build/os). Absent : le banc le dit (« EDIT.IRX absent ») et les scénarios qui en dépendent sont BLOQUÉS (pas d'exception).
--faux : un FAUX éditeur (c/EDITFX.c) prend la place d'EDIT.IRX ; il ne sert qu'à essayer la lecture de l'écran, les touches et la souris du banc (S87a, S87x), pas le contenu de l'éditeur.

Oracles, tous indépendants du code de l'éditeur : l'écran lu par OCR (modeles8e.py : police 8 × 16, grille de x = 4 + 8 c, y = 2 + 16 l, curseur, bande d'état, titre de la fenêtre) contre un modèle
du texte refait d'après les octets du fichier ; mtools (mdir, mtype, minfo) et fsck.fat -n après chaque scénario qui écrit ; la sortie de cc.mac et as.mac du Mac pour F5 ; la mémoire de l'émulateur
pour lire_banque / ecrire_banque (BANQ8.c).

Ce que le contrat ne tranche pas est accepté sous toutes ses formes et NOTÉ (sortie/notes8e.txt) : la colonne de la ligne d'état en base 0 ou 1 ; où l'écran défile en hauteur ; où va le curseur après un
collage, une recherche, Ctrl+G ; ← en début de ligne ; ↑ ↓ à travers des lignes courtes ; Ctrl+K qui ne suit pas un Ctrl+K ; quel fichier de 32 lignes reste dans le presse-papiers ; la casse du nom dans le titre ;
« 1 lignes » ou « 1 ligne » ; la ligne 0 ou 1 de « trop grand : ligne N »."""
import argparse
import os
import re
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, os.path.join(ICI, '..', 'apps'))
import numpy as np           # noqa: E402
import banc as BA            # noqa: E402
import ecran as E            # noqa: E402
import scenarios as S5       # noqa: E402
import scenarios8 as S8      # noqa: E402
import scenarios8t as T      # noqa: E402
import sdcard8 as SD8        # noqa: E402
import progs8 as P8          # noqa: E402
import progs6 as P6          # noqa: E402
import modeles8e as M        # noqa: E402
import sim8e                # noqa: E402

IRCH = S8.IRCH
SORTIE = SD8.BUILD
SEC = S8.SEC
Bloque = S8.Bloque
CFG = T.CFG                                  # CFG['apps'] : le dossier d'EDIT.IRX
FAUX = {'oui': False}
HID = dict(ENTREE=0x28, ECHAP=0x29, RETOUR=0x2A, TAB=0x2B, ESPACE=0x2C, F1=0x3A, F2=0x3B, F3=0x3C, F4=0x3D, F5=0x3E, F6=0x3F, F10=0x43,
           DEBUT=0x4A, PGHAUT=0x4B, SUPPR=0x4C, FIN=0x4D, PGBAS=0x4E, DROITE=0x4F, GAUCHE=0x50, BAS=0x51, HAUT=0x52)
CTRL = 0xE0
BANDE_BAS = BA.vers565                       # (pour les imports de style)
# les opérations du modèle : nom -> (touche, Ctrl ?)
OPS = dict(gauche=('GAUCHE', 0), droite=('DROITE', 0), haut=('HAUT', 0), bas=('BAS', 0), debut=('DEBUT', 0), fin=('FIN', 0), pghaut=('PGHAUT', 0), pgbas=('PGBAS', 0),
           ctrl_debut=('DEBUT', 1), ctrl_fin=('FIN', 1), retour=('RETOUR', 0), suppr=('SUPPR', 0), entree=('ENTREE', 0), tab=('TAB', 0),
           ctrl_k=('k', 1), ctrl_c=('c', 1), ctrl_v=('v', 1))
QUESTION = 'Enregistrer ? o / n / \xc9chap'
BANC_B, BANC_H = 650, 502                    # le cadre noir autour de la zone utile de 648 × 500
CADRE_X, CADRE_Y = 5, 22                     # BORD et BARRE (tests/os/ecran.py)


def png(nom, img24):
    os.makedirs(SORTIE, exist_ok=True)
    chemin = os.path.join(SORTIE, nom)
    S5.png(chemin, img24)
    return chemin


# ====================================================================================================== les fenêtres d'éditeur sur l'écran
def trouver_anneaux(img565):
    """Les zones utiles (x, y) dont le cadre noir de 650 × 502 est ENTIER sur l'écran : celle de la fenêtre de devant (une fenêtre cachée en partie n'a pas son cadre entier)."""
    noir = (img565 == 0)
    cs = np.zeros((noir.shape[0], noir.shape[1] + 1), np.int32)
    cs[:, 1:] = noir.cumsum(1)
    run = cs[:, BANC_B:] - cs[:, :-BANC_B]
    ys, xs = np.where(run == BANC_B)
    res = []
    for y, x in zip(ys, xs):
        if y + BANC_H > noir.shape[0] or not noir[y + BANC_H - 1, x:x + BANC_B].all():
            continue
        if not noir[y:y + BANC_H, x].all() or not noir[y:y + BANC_H, x + BANC_B - 1].all():
            continue
        res.append((int(x) + 1, int(y) + 1))
    return res


def anneau_ok(img565, z):
    x, y = z[0] - 1, z[1] - 1
    if y < 0 or x < 0 or y + BANC_H > img565.shape[0] or x + BANC_B > img565.shape[1]:
        return False
    return bool((img565[y, x:x + BANC_B] == 0).all() and (img565[y + BANC_H - 1, x:x + BANC_B] == 0).all()
                and (img565[y:y + BANC_H, x] == 0).all() and (img565[y:y + BANC_H, x + BANC_B - 1] == 0).all())


class EssaiE(T.EssaiT):
    """Le Terminal sur une carte neuve avec EDIT.IRX, et de quoi ouvrir un fichier, taper, lire l'écran de l'éditeur et le comparer à un modèle."""

    def __init__(self, nom, noyau, fichiers=(), api8=False, cc=False, spc=8, size_mb=40, **kw):
        prog_ed = None
        if FAUX['oui']:
            prog_ed = P8.compiler('EDITFX', open(os.path.join(P8.SRC, 'EDITFX.c')).read())
        else:
            if not os.path.exists(os.path.join(CFG['apps'], 'EDIT.IRX')):
                raise Bloque('EDIT.IRX absent de %s (le lot 3A ne l\'a pas livré : sh os/faire.sh, ou --apps DIR)' % CFG['apps'])
        extra = list(fichiers)
        progs = list(T.PROGS_T)
        bk2 = os.path.join(CFG['apps'], 'EDIT.BK2')          # la 2e banque de code de l'éditeur (rapports 35 §8 et 16)
        if not prog_ed and os.path.exists(bk2):
            extra.append(('f', 'EDIT.BK2', open(bk2, 'rb').read()))
        if prog_ed:
            extra.append(('f', 'EDIT.IRX', open(prog_ed, 'rb').read()))
            progs.append('EDIT')                         # le EDIT.IRX de --apps ne doit pas être copié en plus
        super().__init__(nom, noyau, fichiers=extra, api8=api8, cc=cc, progs=progs, spc=spc, size_mb=size_mb, **kw)
        self.m = None                  # le modèle de l'éditeur de devant
        self.zone = None               # (x, y) de sa zone utile
        self.base = None               # colonne de la ligne d'état : 1 (« col 1 » au début) ou 0 ; appris
        self.casse_nom = None
        self.dernier = None
        self.vus = set()

    # ---------------------------------------------------------------- notes sans doublon
    def note1(self, cle, texte):
        if cle not in self.vus:
            self.vus.add(cle)
            self.note(texte)

    # ---------------------------------------------------------------- l'écran de l'éditeur
    def lire(self):
        """L'écran de l'éditeur de devant : dict(lignes, curseurs, anom, etat, zone, ecran) ; None s'il n'y a pas de fenêtre d'éditeur entière à l'écran."""
        img = self.banc.ecran565()
        z = self.zone
        if z is None or not anneau_ok(img, z):
            zs = trouver_anneaux(img)
            z = zs[0] if zs else None
            if z is None:
                return None
            self.zone = z
        sub = img[z[1]:z[1] + M.HAUT, z[0]:z[0] + M.LARGE]
        o = M.lire_zone(sub)
        o['zone'], o['ecran'], o['img'] = sub, img, z
        return o

    def attendre_fenetre(self, presente=True, max_images=900):
        """Attend que l'anneau d'une fenêtre d'éditeur apparaisse (presente) ou disparaisse ; rend True si c'est fait."""
        for k in range(max_images):
            img = self.banc.ecran565()
            vue = bool(trouver_anneaux(img))
            if vue == presente:
                self.banc.images(3)
                return True
            self.banc.images(2)
        return False

    def ouvrir(self, arg, modele=None, attente=900, nom=None, auto=True):
        """Tape « edit ARG » dans le Terminal et attend la fenêtre de l'éditeur ; `modele` : le modèle attendu du texte (None : pas de modèle). Rend True si la fenêtre est là."""
        self.zone = None
        self.taper_t('edit' + (' ' + arg if arg else ''))
        self.entree_t()
        ok = self.attendre_fenetre(True, attente)
        if not ok:
            l, c, a = self.lt()
            self.ok('« edit %s » ouvre la fenêtre de l\'éditeur' % arg, False, 'pas de fenêtre en %d images ; écran du Terminal : %s' % (attente, l[-4:]))
            raise Bloque('l\'éditeur ne s\'ouvre pas (« edit %s » : %s)' % (arg, l[-3:]))
        self.banc.images(6)
        self.m = modele
        return True

    def fermee(self, max_images=200):
        """Attend que la fenêtre de l'éditeur disparaisse ; rend True si c'est fait."""
        self.zone = None
        return self.attendre_fenetre(False, max_images)

    def retour_terminal(self, titre=None):
        """L'éditeur est fermé : redonne le clavier au Terminal et attend son invite. Rend la Rep (ok si l'invite est revenue)."""
        self.activer_terminal()
        r = self.attendre_invite(200)
        if titre:
            self.ok(titre, r.ok, 'écran du Terminal : %s' % r.lignes[-4:])
        return r

    def clic(self, x, y, b=1):
        """Comme le banc d'IM-1, mais le pointeur attend un peu avant de repartir : sur la carte v2lv, un clic suivi tout de suite d'un déplacement tire la fenêtre cliquée (le Terminal se décale de 12 pixels vers la gauche et la lecture de son écran échoue)."""
        super().clic(x, y, b)
        self.banc.images(6)

    def activer_terminal(self):
        """Un clic sur la barre de titre du Terminal (T.EssaiT.activer_terminal, avec l'attente avant de repartir : voir clic)."""
        self.vers(self.x0 + 300, self.y0 - 12)
        self.banc.images(3)
        self.banc.clic(1)
        self.banc.images(6)
        self.vers(1270, 712)
        self.banc.images(4)

    def activer_zone(self, z, autres=()):
        """Un clic sur le cadre gris de la fenêtre dont la zone est `z` : elle passe devant ; rend True. Le point cliqué : un des bords (gauche, droit, bas) qu'aucune fenêtre des zones `autres`
        ne cache (les fenêtres sont en cascade : un bord de la fenêtre de derrière est caché par celle de devant)."""
        def cache(x, y):
            return any(o[0] - 6 <= x <= o[0] + 654 and o[1] - 30 <= y <= o[1] + 507 for o in autres if o != z)
        essais = [(z[0] - 3, z[1] + 470), (z[0] + 648 + 3, z[1] + 470), (z[0] + 300, z[1] + 500 + 3), (z[0] - 3, z[1] + 100), (z[0] + 648 + 3, z[1] + 100)]
        x, y = next(((a, b) for a, b in essais if not cache(a, b) and 0 <= a < 1280 and 0 <= b < 720), essais[0])
        self.vers(x, y)
        self.banc.images(2)
        self.banc.clic(1)
        self.banc.images(6)                           # sans cette attente, le pointeur qui s'éloigne tire la fenêtre (v2lv : elle se décale de 12 pixels)
        self.vers(1270, 712)
        self.banc.images(6)
        self.zone = z
        return True

    # ---------------------------------------------------------------- le clavier
    def cle(self, nom, ctrl=False, attente=2):
        """Une touche : HID[nom] ou une lettre/caractère ; ctrl : Ctrl tenu."""
        if nom in HID:
            h, maj = HID[nom], False
        else:
            h, maj = T.hid_car(nom)
        mods = ((CTRL,) if ctrl else ()) + ((0xE1,) if maj else ())
        self.banc.touche(h, mods)
        if attente:
            self.banc.images(attente)

    def op(self, nom, n=1):
        """n fois l'opération `nom` (OPS) : la touche à l'éditeur, l'opération au modèle."""
        k, c = OPS[nom]
        for _ in range(n):
            self.cle(k, bool(c))
            getattr(self.m, nom)()

    def frappe(self, texte):
        """Tape `texte` (« \\n » = Entrée) à l'éditeur et au modèle."""
        for ch in texte:
            if ch == '\n':
                self.op('entree')
            else:
                self.cle(ch)
                self.m.taper(ch)

    def sauver(self, touche='s'):
        if touche in ('F2', 'F5', 'F6', 'F10', 'F3'):
            self.cle(touche)
        else:
            self.cle(touche, True)

    def frappe_invite(self, texte):
        """Tape `texte` dans une question de la ligne d'état (Ctrl+F, Ctrl+G) : les touches seules, le modèle du texte n'est pas touché."""
        for ch in texte:
            self.cle(ch)

    def fermer_sans_enregistrer(self):
        """Ctrl+Q ; si l'éditeur pose sa question (texte modifié), « n » ; attend la fermeture et redonne le Terminal."""
        self.cle('q', True)
        if not self.fermee(40):
            self.cle('n')
            self.fermee(240)
        self.retour_terminal()

    # ---------------------------------------------------------------- le titre de la fenêtre
    def titre_fenetre(self, z=None, gras=True):
        """Le titre de la fenêtre de zone `z` d'après le dessin de la barre de titre (comme tests/os/ecran.cadre) : rend la chaîne trouvée parmi les candidats du modèle, ou None."""
        z = z or self.zone
        img = self.banc.ecran565()
        fx, fy = z[0] - CADRE_X, z[1] - CADRE_Y
        W = (M.LARGE + 2 * CADRE_X + 1) & ~1
        barre = img[fy + 3:fy + 19, fx:fx + W]
        n = self.m.nom if self.m else ''
        cands = []
        for base in (n, n.upper(), n.lower()):
            for s in (base + (' *' if self.m and self.m.modif else ''), ):
                if s not in cands:
                    cands.append(s)
        for s in cands:
            pos = E.trouver_texte(barre, s, gras=gras)
            if (( W - 8 * len(s)) // 2, 0) in pos:
                return s
        return None

    # ---------------------------------------------------------------- la comparaison de l'écran au modèle
    def verif(self, titre, permis=(), hs_strict=False, top=None, attente=90, variantes=(), titre_fen=True, msg=None, base=None):
        """Attend (jusqu'à `attente` images) que l'écran de l'éditeur soit celui du modèle self.m : texte, curseur, ligne d'état, titre de la fenêtre. `permis` : d'autres positions du curseur
        que le contrat permet ; `variantes` : d'autres modèles possibles (le premier qui colle devient self.m) ; msg : le message exact de la ligne d'état (None : pas regardé).
        Le modèle prend la position vue (curseur, décalage). Rend l'indice du modèle qui colle (0 : le principal), ou -1."""
        modeles = [self.m] + list(variantes)
        k = 0
        det, o = '', None
        while True:
            o = self.lire()
            idx, vu = -1, None
            if o is None:
                det = 'pas de fenêtre d\'éditeur entière à l\'écran'
            elif o['anom']:
                det = '%d cases illisibles à l\'écran (premières : %s)' % (len(o['anom']), o['anom'][:4])
            else:
                for i, m in enumerate(modeles):
                    ok, d, v = M.comparer(o, m, self.base if base is None else base, permis, hs_strict, top)
                    if ok:
                        idx, vu = i, v
                        break
                    if i == 0:
                        det = d
                if idx >= 0:
                    m = modeles[idx]
                    nom = o['etat']['nom']
                    if nom is not None and nom.upper() != m.nom.upper():
                        idx, det = -1, 'nom dans la ligne d\'état : %r (attendu %r)' % (nom, m.nom)
                    elif msg is not None and o['etat']['msg'] != msg:
                        idx, det = -1, 'message de la ligne d\'état : %r (attendu %r)' % (o['etat']['msg'], msg)
                    elif titre_fen:
                        m_old, self.m = self.m, m
                        t = self.titre_fenetre(o['img'])
                        self.m = m_old
                        if t is None:
                            idx, det = -1, 'titre de la fenêtre : « %s%s » attendu, introuvable dans la barre de titre' % (m.nom, ' *' if m.modif else '')
                        elif nom is not None and nom != m.nom and self.casse_nom is None:
                            self.casse_nom = nom
                            self.note1('casse', 'le nom du fichier est écrit « %s » dans la ligne d\'état (tapé « %s » : le contrat ne fixe pas la casse)' % (nom, m.nom))
            if idx >= 0 or k >= attente:
                break
            self.banc.images(2)
            k += 2
        if idx >= 0:
            m = modeles[idx]
            if self.base is None and base is None:
                self.base = vu['base']
                self.note1('base', 'ligne d\'état : la première colonne est « col %d » (le contrat ne dit pas si la colonne commence à 0 ou à 1 ; la lecture « 1 » est la plus naturelle avec « ligne 1 »)' % self.base)
            if vu['base'] != self.base and base is None:
                self.ok(titre, False, 'la colonne de la ligne d\'état change de base (%s puis %s)' % (self.base, vu['base']))
                return -1
            if idx > 0:
                self.m = m
            m.adopter(vu)
            self.dernier = vu
            if vu['top'] > 0:
                self.note1('top%d' % (vu['top'] // 10), 'défilement en hauteur : la ligne du haut est la %d (le contrat ne dit pas comment l\'écran défile ; accepté : le curseur reste visible)' % (vu['top'] + 1))
            self.ok(titre, True)
            return idx
        self.echec_ecran(titre, det, o)
        return -1

    def echec_ecran(self, titre, det, o):
        chemin = ''
        try:
            chemin = png('S87_%s_%s.png' % (self.nom, ''.join(c if c.isalnum() else '_' for c in titre)[:40]), self.banc.ecran())
        except Exception:      # noqa: BLE001
            pass
        extra = ''
        if o is not None:
            extra = ' ; curseurs %s, état %r, lignes lues : %s' % (o['curseurs'], o['etat']['brut'][:70], [x for x in o['lignes'] if x][:4])
        self.ok(titre, False, det + extra + (' ; image : ' + chemin if chemin else ''))

    def etat(self):
        """La ligne d'état maintenant (dict de lire_etat) ; None sans fenêtre."""
        o = self.lire()
        return None if o is None else o['etat']

    def message(self, attente=30):
        """Le message de la ligne d'état (à droite) au bout de `attente` images."""
        self.banc.images(attente)
        s = self.etat()
        return None if s is None else s['msg']

    def attendre_message(self, motif, max_images=300, pas=3):
        """Attend un message de la ligne d'état qui contient `motif` (chaîne ou regex) ; rend le message ou None."""
        r = re.compile(motif) if not hasattr(motif, 'search') else motif
        dernier = None
        for k in range(0, max_images, pas):
            s = self.etat()
            if s is not None:
                dernier = s['msg'] + ('' if s['nom'] else '')
                if r.search(s['brut']):
                    return s['msg'] or s['brut']
            self.banc.images(pas)
        self.dernier_msg = dernier
        return None

    # ---------------------------------------------------------------- la carte
    def octets(self, nom):
        return self.fichier(nom)

    def sauvegarde_ok(self, titre, nom, attendu, attente=60):
        """Le fichier `nom` de la carte (mtype) est exactement `attendu` (on attend un peu : l'écriture peut finir après l'écran)."""
        got = None
        for _ in range(max(1, attente // 6)):
            got = self.fichier(nom)
            if got == attendu:
                break
            self.banc.images(6)
        self.ok(titre, got == attendu, 'octets lus par mtype : %s ; attendus : %s' % (_court(got), _court(attendu)))
        return got == attendu

    def bloc_fsck(self, titre):
        return self.carte_finale_ok(titre)

    def libre(self):
        """Les octets libres de la carte d'après mdir."""
        return SD8.libre_mdir(self.banc.carte_finale())


def fsck_mesure(e, titre):
    """fsck.fat -n sur la carte finale ; le résultat est une MESURE (noté mot pour mot), pas un cas : sur une carte pleine, le noyau (pas l'éditeur) peut laisser des clusters perdus."""
    ch = e.banc.carte_finale()
    rc, txt = SD8.fsck(ch)
    e.note('MESURE (fsck.fat -n, %s) : code %d : %s' % (titre, rc, ' | '.join(l for l in txt.split('\n') if l.strip())[:600]))
    return rc


def _court(b, n=80):
    if b is None:
        return 'fichier absent'
    r = repr(b)
    return r if len(r) <= n else r[:n] + '...(%d octets)' % len(b)


def quitter_editeur(e, touche='q', titre=None):
    """Ctrl+Q (ou F10) sans modification : la fenêtre disparaît ; redonne le Terminal."""
    if touche == 'F10':
        e.cle('F10')
    else:
        e.cle('q', True)
    ok = e.fermee(240)
    if titre:
        e.ok(titre, ok, 'la fenêtre de l\'éditeur est toujours là')
    if ok:
        e.retour_terminal()
    return ok


def modele_de(nom, octets):
    return M.Ed(nom, M.lire_fichier(octets))


# ====================================================================================================== les fichiers d'essai
def texte_aff():
    """AFF.TXT : 45 lignes dont une avec tabulation, des accents Latin-1, une ligne de 100 caractères, une ligne vide et une ligne d'espaces."""
    L = ['Premiere ligne de AFF.TXT', '\tune tabulation au debut', 'milieu\tde ligne', 'Accents : \xe9 \xe8 \xe0 \xe7 \xf9 \xca \xc9', '', '   ',
         ''.join('%d' % (i % 10) for i in range(100))]
    L += ['ligne %02d : le texte de remplissage' % i for i in range(len(L) + 1, 46)]
    return L


def octets_de(lignes, fin='\n', sep='\n'):
    return (sep.join(lignes) + (fin if lignes else '')).encode('latin-1')


def uniformes(n, prefixe='L', largeur=20):
    """n lignes toutes de la même longueur (pour que ↑ et ↓ gardent la colonne)."""
    return [(prefixe + '%03d ' % (i + 1) + 'abcdefghijklmnopqrstuvwxyz'[:largeur])[:largeur].ljust(largeur, '.') for i in range(n)]


def motif_colonnes(n):
    """Une ligne de n caractères où la colonne c montre un repère : le chiffre des unités, un « : » toutes les dizaines…"""
    return ''.join((':' if c % 10 == 9 else str(c % 10)) for c in range(n))


# ======================================================================================================
#  S87a : ce qu'on voit (§5.1)
# ======================================================================================================
def S87a_affichage(noyau):
    """S87a : l'écran de l'éditeur (§5.1) : zone de 648 × 500, 80 × 30 cases, ligne d'état, curseur, titre, tabulation, ligne longue, Latin-1."""
    L = texte_aff()
    e = EssaiE('S87a', noyau, fichiers=[('f', 'AFF.TXT', octets_de(L))])
    e.boot_t()
    e.ouvrir('AFF.TXT', modele_de('AFF.TXT', octets_de(L)))
    o = e.lire()
    e.ok('§5.1 : la fenêtre a une zone utile de 648 × 500 (cadre noir de 650 × 502 autour d\'une zone blanche)', o is not None and o['img'] is not None, 'aucun cadre de 650 × 502 sur l\'écran')
    if o is None:
        return e
    z = o['zone']
    e.ok('§5.1 : fond BLANC : un coin de la zone (0, 0) et (647, 100) est blanc', z[0, 0] == M.BLANC and z[100, 647] == M.BLANC, 'pixels %x %x' % (z[0, 0], z[100, 647]))
    ok, det = M.bande_ok(z)
    e.ok('§5.1 : la ligne d\'état est une bande GRIS de y = 484 à 500 sur toute la largeur, le texte en noir, y = 483 blanc', ok, det)
    e.verif('§5.1 : à l\'ouverture, l\'écran = le modèle : 30 lignes de 80 colonnes depuis la case (4, 2), la tabulation dessinée comme UNE espace, la ligne de 100 caractères coupée à 80, le curseur en (0, 0), '
            '« NOM  ligne 1/45  col C » en bas, titre « AFF.TXT » sans « * »', top=0, hs_strict=True)
    s = e.etat()
    e.ok('§5.1 : la ligne d\'état dit « AFF.TXT  ligne 1/45  col %s » (deux espaces entre les parties)' % e.base,
         s is not None and s['brut'].startswith('%s  ligne 1/45  col %s' % (s['nom'], e.base)), 'lu : %r' % (s and s['brut']))
    # le curseur : pavé noir de 8 × 15, caractère en blanc
    cx, cy = M.X0, M.Y0
    pave = z[cy:cy + 15, cx:cx + 8]
    e.ok('§5.1 : le curseur est un pavé noir de 8 × 15 en (4, 2), le caractère dessous en blanc (la case du « P » : des pixels noirs ET des pixels blancs dans les 15 lignes, la 16e ligne blanche)',
         int((pave == M.NOIR).sum()) >= 70 and int((pave == M.BLANC).sum()) >= 8 and (z[cy + 15, cx:cx + 8] == M.BLANC).all(),
         'noirs %d, blancs %d, ligne 16 : %s' % (int((pave == M.NOIR).sum()), int((pave == M.BLANC).sum()), [hex(x) for x in z[cy + 15, cx:cx + 8]]))
    # N lignes dans la ligne d'état : 45
    e.ok('§5.1 : le nombre total de lignes de la ligne d\'état est celui du fichier (45)', s and s['total'] == 45, 'lu : %r' % (s and s['total']))
    # modifié : le titre prend ' *'
    e.frappe('x')
    e.verif('§5.1 : après une frappe, le titre devient « AFF.TXT * » et la ligne 1 « xPremiere... »', hs_strict=True)
    # la lecture ne coûte rien : l'éditeur ne change rien à la carte sans enregistrer
    e.ok('rien n\'est écrit sur la carte avant l\'enregistrement : AFF.TXT est inchangé', e.fichier('AFF.TXT') == octets_de(L), _court(e.fichier('AFF.TXT')))
    # fin : le Terminal est de retour après Ctrl+Q n
    return e


def pointeurs_ignores(img):
    ig = np.zeros(img.shape, dtype=bool)
    for (px, py) in E.chercher_pointeur(img):
        ig[max(py, 0):py + 17, max(px, 0):px + 12] = True
    return ig


def fermer_par_menu(e, z=None):
    """FERMER comme le fait un joueur (menu de la fenêtre, §5.2 « FERMER (menu de la fenêtre) ») : clic sur le bouton du menu en haut à gauche du cadre, puis sur « Fermer ». Rend True si les deux clics ont pu se faire."""
    if getattr(e, 'sim', False):
        return e.sim_fermer()
    z = z or e.zone
    fx, fy = z[0] - CADRE_X, z[1] - CADRE_Y
    e.vers(fx + 14, fy + 11)
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(8)
    img = BA.vers565(e.banc.ecran())
    ig = pointeurs_ignores(img)
    x0, y0, x1, y1 = fx, fy, min(fx + 320, img.shape[1]), min(fy + 160, img.shape[0])
    pos = E.trouver_texte(img[y0:y1, x0:x1], 'Fermer', ignore=ig[y0:y1, x0:x1])
    if not pos:
        e.ok('le menu de la fenêtre a une ligne « Fermer »', False, 'texte introuvable près du bouton du menu')
        e.vers(1270, 712)
        return False
    e.vers(x0 + pos[0][0] + 24, y0 + pos[0][1] + 8)
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(6)
    e.vers(1270, 712)
    e.banc.images(6)
    return True


def ouvre(e, nom, octets, titre=None, **kw):
    """Ouvre `nom` (octets déjà sur la carte) et vérifie l'écran de départ contre le modèle refait des octets."""
    m = modele_de(nom, octets)
    e.ouvrir(nom, m)
    e.verif(titre or '« edit %s » : l\'écran de départ = le modèle (le texte du fichier, curseur en (0, 0), « %s  ligne 1/%d  col C », titre « %s »)' % (nom, nom, m.n, nom), top=0, hs_strict=True, **kw)
    return m


def clic_case(e, l, c):
    """Un clic gauche au milieu de la case (ligne d'écran l, colonne d'écran c) de la fenêtre de devant ; le pointeur est ramené dans le coin."""
    z = e.zone
    e.clic(z[0] + M.X0 + 8 * c + 3, z[1] + M.Y0 + 16 * l + 8)
    e.vers(1270, 712)
    e.banc.images(6)


def message_fichier(n):
    return 'enregistr\xe9 : %d lignes' % n


def enregistre(e, titre, nom, touche='s', octets=None, attendu_msg=True):
    """Enregistre (Ctrl+S ou F2), attend « enregistré : N lignes », contrôle l'écran (plus de « * ») et les octets de la carte (mtype) = `octets` (par défaut : ceux du modèle)."""
    n = e.m.n
    e.sauver(touche)
    e.m.modif = False
    if attendu_msg:
        msg = e.attendre_message(re.compile('enregistr\xe9 : (\\d+) lignes?'), 400)
        e.ok('%s : le message « enregistré : %d lignes » apparaît dans la ligne d\'état' % (titre, n), msg is not None and (msg == message_fichier(n) or (n == 1 and msg == 'enregistr\xe9 : 1 ligne')),
             'message lu : %r' % (msg or getattr(e, 'dernier_msg', None)))
        if n == 1 and msg == 'enregistr\xe9 : 1 lignes':
            e.note1('une_ligne', '« enregistré : 1 lignes » : le contrat écrit « N lignes » sans dire le singulier')
    e.verif('%s : l\'écran est inchangé et le titre n\'a plus de « * »' % titre, hs_strict=False)
    e.sauvegarde_ok('%s : %s sur la carte (mtype) = les lignes du modèle, chacune suivie de LF, octet pour octet' % (titre, nom), nom, e.m.octets() if octets is None else octets)


# ======================================================================================================
#  S87b : déplacements et défilement (§5.1, §5.2)
# ======================================================================================================
def S87b_deplacements(noyau):
    """S87b : flèches, Début, Fin, PgHaut, PgBas, Ctrl+Début, Ctrl+Fin, défilement horizontal par 40 colonnes, défilement vertical, limites du fichier."""
    U = uniformes(70)
    H = [motif_colonnes(200), 'fin', motif_colonnes(130), 'x']
    e = EssaiE('S87b', noyau, fichiers=[('f', 'DEP.TXT', octets_de(U)), ('f', 'H.TXT', octets_de(H))])
    e.boot_t()
    m = ouvre(e, 'DEP.TXT', octets_de(U))
    e.op('droite', 3)
    e.op('gauche')
    e.op('bas', 2)
    e.op('haut')
    e.verif('→ ×3, ←, ↓ ×2, ↑ : ligne 2, colonne 3', top=0, hs_strict=True)
    e.op('fin')
    e.verif('Fin : le curseur va au bout de la ligne (colonne 20)', top=0, hs_strict=True)
    e.op('debut')
    e.verif('Début : le curseur revient à la colonne 0 de la ligne (« dans la ligne »)', top=0, hs_strict=True)
    e.op('ctrl_debut')
    e.op('droite')
    e.op('debut')
    e.op('gauche')
    e.op('haut', 3)
    e.verif('limites : ← au début d\'une ligne et ↑ en première ligne : le curseur reste en (0, 0) [la ligne 1 n\'a pas de ligne avant elle]', top=0, hs_strict=True)
    # les cas que le contrat ne tranche pas : ← en début de ligne, → en fin de ligne
    e.op('bas')
    m.enroule = True
    e.op('gauche')
    i = e.verif('← en début de ligne [ambigu : passer à la fin de la ligne d\'avant, ou rester]', permis=[(1, 0)], top=0)
    if i >= 0:
        m.enroule = e.dernier['l'] == 0
        e.note1('enroule', '← au début d\'une ligne : le curseur %s' % ('passe à la fin de la ligne d\'avant' if m.enroule else 'reste en place'))
    e.op('ctrl_debut')
    e.op('fin')
    e.op('droite')
    e.verif('→ en fin de ligne [ambigu : début de la ligne suivante, ou rester]', permis=[(0, 20)], top=0)
    e.op('ctrl_debut')
    e.verif('Ctrl+Début : (0, 0)', top=0, hs_strict=True)
    # défilement vertical
    e.op('bas', 29)
    e.verif('↓ ×29 : ligne 30, la dernière ligne de l\'écran', hs_strict=True)
    e.ok('le texte ne défile pas tant que le curseur est sur l\'écran (ligne 30 sur 30 : la ligne du haut est toujours la 1)', e.dernier and e.dernier['top'] == 0, 'ligne du haut : %s' % (e.dernier and e.dernier['top'] + 1))
    e.op('bas')
    e.verif('↓ : ligne 31, le texte défile et le curseur reste visible', hs_strict=True)
    e.ok('...la ligne du haut n\'est plus la 1', e.dernier and e.dernier['top'] >= 1, 'ligne du haut : %s' % (e.dernier and e.dernier['top'] + 1))
    e.op('pgbas')
    e.verif('PgBas : 30 lignes plus bas (ligne 61)')
    e.op('pgbas')
    e.verif('PgBas à moins de 30 lignes de la fin : la dernière ligne (70)')
    e.op('pghaut')
    e.verif('PgHaut : 30 lignes plus haut (ligne 40)')
    e.op('pghaut')
    e.op('pghaut')
    e.verif('PgHaut ×2 : la première ligne (ligne 1 : 40 - 60 < 1)', top=0)
    e.op('pgbas')
    e.verif('PgBas depuis la ligne 1 : la ligne 31')
    e.op('ctrl_fin')
    e.verif('Ctrl+Fin : le bout du fichier (ligne 70, après le dernier caractère)')
    e.op('droite')
    e.op('bas')
    e.verif('→ et ↓ au bout du fichier : rien ne bouge')
    e.op('ctrl_debut')
    e.verif('Ctrl+Début : (0, 0) et la ligne du haut est la 1', top=0, hs_strict=True)
    # lignes longues : le décalage de 40 colonnes
    e.op('ctrl_debut')
    e.fermer_sans_enregistrer()
    m = ouvre(e, 'H.TXT', octets_de(H))
    e.op('droite', 79)
    e.verif('→ ×79 sur une ligne de 200 colonnes : colonne 79, le texte n\'a pas bougé (les colonnes 0 à 79 sont à l\'écran)', top=0, hs_strict=True)
    e.op('droite')
    e.verif('→ : le curseur sort à droite (colonne 80) : TOUT le texte se décale de 40 colonnes (colonnes 40 à 119 à l\'écran, curseur en colonne d\'écran 40)', top=0, hs_strict=True)
    e.ok('...le décalage est bien de 40 colonnes', e.dernier['hs'] == 40, 'décalage lu : %s' % e.dernier['hs'])
    e.op('droite', 39)
    e.verif('→ ×39 : colonne 119, toujours décalé de 40', top=0, hs_strict=True)
    e.op('droite')
    e.verif('→ : colonne 120, nouveau décalage de 40 (80 en tout)', top=0, hs_strict=True)
    e.op('gauche', 40)
    e.verif('← ×40 : colonne 80, le décalage reste 80 (le curseur est à gauche de l\'écran, il n\'en sort pas)', top=0, hs_strict=True)
    e.op('gauche')
    e.verif('← : le curseur sort à gauche (colonne 79) : le texte revient de 40 colonnes (décalage 40)', top=0, hs_strict=True)
    e.op('gauche', 40)
    e.verif('← ×40 : colonne 39, le décalage revient à 0', top=0, hs_strict=True)
    e.op('fin')
    e.verif('Fin sur la ligne de 200 colonnes : le curseur est visible, décalage multiple de 40, la fin de ligne à l\'écran', top=0)
    e.ok('...le décalage est un multiple de 40 et 200 colonnes sont atteintes par la règle (160 par la règle pas à pas ; un autre multiple de 40 est accepté)', e.dernier['hs'] % 40 == 0 and e.dernier['hs'] >= 120, 'décalage lu : %s' % e.dernier['hs'])
    if e.dernier['hs'] != 160:
        e.note1('hs_fin', 'Fin sur 200 colonnes : décalage %d (la règle pas à pas donne 160)' % e.dernier['hs'])
    e.op('debut')
    e.verif('Début : colonne 0, le décalage revient à 0', top=0, hs_strict=True)
    e.op('bas')
    e.op('bas')
    e.op('fin')
    e.verif('ligne 3 (130 colonnes) : Fin', top=0)
    e.op('haut')
    e.verif('↑ vers la ligne « fin » (3 colonnes) : la colonne est ramenée à 3 et le texte revient à gauche (décalage 0)', top=0, hs_strict=True)
    m.collant = False
    e.op('bas')
    i = e.verif('↓ vers la ligne de 130 colonnes [ambigu : la colonne 3, ou la colonne d\'avant (130)]', permis=[(2, 130)], top=0)
    if i >= 0:
        e.note1('collant', '↑ ↓ à travers une ligne plus courte : %s' % ('la colonne voulue est gardée' if e.dernier['c'] == 130 else 'la colonne est celle de la ligne courte'))
    e.op('ctrl_fin')
    e.verif('Ctrl+Fin : dernière ligne (« x »), après le dernier caractère', top=0)
    e.op('ctrl_debut')
    e.verif('Ctrl+Début : (0, 0)', top=0, hs_strict=True)
    e.frappe('A')
    e.verif('une frappe sur la ligne longue : le texte garde sa place (colonne 1)', top=0, hs_strict=True)
    e.cle('F10')
    e.banc.images(10)
    e.cle('o')
    e.fermee(300)
    e.retour_terminal()
    e.sauvegarde_ok('Ctrl+Début, une frappe, F10 puis « o » : H.TXT est enregistré avec le « A » devant', 'H.TXT', octets_de(['A' + H[0]] + H[1:]))
    e.bloc_fsck('S87b')
    return e


# ======================================================================================================
#  S87c : taper, effacer, Entrée avec retrait (§5.1, §5.2)
# ======================================================================================================
def S87c_edition(noyau):
    """S87c : taper (accents, ponctuation), Tab = 4 espaces, Entrée avec retrait (espaces et tabulations), Retour arrière et Suppr (collent deux lignes), ligne de plus de 80 colonnes."""
    T0 = ['    indent4', '\ttabindent', 'plain', 'zzz']
    orig = octets_de(T0)
    e = EssaiE('S87c', noyau, fichiers=[('f', 'ED.TXT', orig)])
    e.boot_t()
    m = ouvre(e, 'ED.TXT', orig)
    e.op('bas', 2)
    e.op('tab')
    e.verif('Tab sur « plain » : quatre espaces tapés (« ' + '    plain'.replace(' ', '·') + ' »), le curseur en colonne 4, le titre prend « * »', hs_strict=True)
    e.ok('...ce sont des espaces, pas une tabulation : la ligne a 9 caractères et le curseur est en colonne 4', m.courante() == '    plain' and e.dernier['c'] == 4, 'colonne lue %s' % e.dernier['c'])
    e.frappe('xy')
    e.verif('taper « xy » : le texte s\'insère au curseur (colonne 6)', hs_strict=True)
    e.op('entree')
    e.verif('Entrée au milieu de « ····xyplain » : la ligne est coupée, la deuxième garde le RETRAIT (4 espaces), le curseur est en colonne 4 de la nouvelle ligne', hs_strict=True)
    e.op('ctrl_debut')
    e.op('fin')
    e.op('entree')
    e.frappe('ok')
    e.verif('Entrée en fin de « ····indent4 » : la nouvelle ligne commence par 4 espaces ; on tape « ok » derrière', hs_strict=True)
    e.op('bas')
    e.op('fin')
    e.op('entree')
    e.verif('Entrée en fin de « <tab>tabindent » : le retrait est une TABULATION (une seule case, dessinée comme une espace), le curseur en colonne 1', hs_strict=True)
    e.ok('...la nouvelle ligne est une tabulation (une case)', m.courante() == '\t' and e.dernier['c'] == 1, 'colonne %s' % e.dernier['c'])
    e.op('retour')
    e.verif('Retour arrière sur la tabulation : une seule frappe l\'efface (la tabulation est UN caractère), la ligne est vide', hs_strict=True)
    e.op('retour')
    e.verif('Retour arrière au début d\'une ligne : elle est collée à la précédente (« <tab>tabindent »), le curseur au point de collage', hs_strict=True)
    e.op('bas')
    e.op('debut')
    e.op('suppr', 2)
    e.verif('Suppr ×2 au début d\'une ligne : efface les deux caractères sous le curseur', hs_strict=True)
    e.op('fin')
    e.op('suppr')
    e.verif('Suppr en fin de ligne : la ligne suivante est collée à celle-ci', hs_strict=True)
    e.op('ctrl_fin')
    e.op('suppr')
    e.verif('Suppr au bout du fichier : rien ne change', hs_strict=True)
    e.op('ctrl_debut')
    e.op('retour')
    e.verif('Retour arrière au tout début du fichier : rien ne change', hs_strict=True)
    e.op('ctrl_fin')
    e.op('entree')
    e.frappe('\xe9t\xe9 \xe0 l\'\xe8re : ca (1+2)=3; "ok"? 50% - x*y/z <a_b> $^&')
    e.verif('taper des caractères accentués et de la ponctuation (é à è ç ù " ( ) ; = < % $ ^ &) : l\'écran les montre tels quels (Latin-1)', hs_strict=True)
    e.op('entree')
    e.frappe('0123456789' * 8 + '01234')
    e.verif('85 caractères tapés sur une ligne : le curseur sort à droite en colonne 80, le texte se décale de 40 colonnes, le curseur est en colonne 85', hs_strict=True)
    e.ok('...décalage de 40', e.dernier['hs'] == 40, 'décalage lu %s' % e.dernier['hs'])
    e.op('debut')
    e.verif('Début : le texte revient à gauche (décalage 0)', hs_strict=True)
    e.op('ctrl_debut')
    e.op('droite', 2)
    e.op('entree')
    e.verif('Entrée au milieu du retrait (curseur en colonne 2 de « ····indent4 ») : la nouvelle ligne ne copie que les 2 espaces qui précèdent le curseur (lecture retenue par le lot 3A), puis « ··indent4 »', hs_strict=True)
    e.ok('...la ligne du haut ne garde que ses 2 espaces, la suivante fait 4 espaces + « indent4 »', m.lignes[0] == '  ' and m.lignes[1] == '    indent4', '%r %r' % (m.lignes[0], m.lignes[1]))
    e.ok('rien n\'est écrit sur la carte tant qu\'on n\'enregistre pas : ED.TXT est inchangé', e.fichier('ED.TXT') == orig, _court(e.fichier('ED.TXT')))
    e.cle('s', True)
    e.m.modif = False
    e.attendre_message(re.compile('enregistr'), 300)
    e.sauvegarde_ok('Ctrl+S : ED.TXT = le texte du modèle (la tabulation du retrait reste une tabulation, les accents sont des octets Latin-1)', 'ED.TXT', e.m.octets())
    e.bloc_fsck('S87c')
    return e


# ======================================================================================================
#  S87d : enregistrer (§5.3)
# ======================================================================================================
def S87d_enregistrer(noyau):
    """S87d : Ctrl+S et F2, LF partout, CRLF convertis, LF final ajouté, tabulations gardées, fichier qui rétrécit, ligne de 255 caractères, enregistrer sans modification."""
    LF = b'un\ndeux\ntrois\n'
    CRLF = b'a\r\nb\r\n\r\nc\r\n'
    CR_MILIEU = b'x\ry\r\nz\n'
    SANS = b'x\ny'
    BIG = octets_de(uniformes(100))
    L255 = ['a' * 255, 'b\tc', '\xe9\xe8\xe0']
    e = EssaiE('S87d', noyau, fichiers=[('f', 'LF.TXT', LF), ('f', 'CRLF.TXT', CRLF), ('f', 'CRMIL.TXT', CR_MILIEU), ('f', 'SANS.TXT', SANS), ('f', 'SANS2.TXT', SANS), ('f', 'BIG.TXT', BIG),
                                  ('f', 'L255.TXT', octets_de(L255))])
    e.boot_t()
    noms0 = sorted(e.noms())
    ouvre(e, 'LF.TXT', LF)
    e.frappe('X')
    enregistre(e, 'Ctrl+S', 'LF.TXT')
    e.frappe('Y')
    enregistre(e, 'F2 (même effet que Ctrl+S)', 'LF.TXT', touche='F2')
    enregistre(e, 'Ctrl+S sans rien changer', 'LF.TXT')
    e.op('ctrl_fin')
    e.op('entree')
    e.op('entree')
    enregistre(e, 'deux lignes vides ajoutées à la fin, puis F2', 'LF.TXT', touche='F2')
    ok = quitter_editeur(e, 'q', 'Ctrl+Q sur un texte enregistré : la fenêtre se ferme sans poser de question')
    # CRLF
    ouvre(e, 'CRLF.TXT', CRLF, titre='« edit CRLF.TXT » : les CR sont enlevés à la lecture : 4 lignes (a, b, une vide, c)')
    e.ok('...le fichier est lu en 4 lignes', e.m.n == 4, '')
    e.frappe('z')
    enregistre(e, 'fichier CRLF enregistré', 'CRLF.TXT')
    e.ok('...aucun CR (octet 13) dans le fichier enregistré', b'\r' not in (e.fichier('CRLF.TXT') or b'\r'), _court(e.fichier('CRLF.TXT')))
    quitter_editeur(e)
    ouvre(e, 'CRMIL.TXT', CR_MILIEU, titre='« edit CRMIL.TXT » : un CR au milieu d\'une ligne est enlevé aussi (lire() les retire tous)')
    e.op('fin')
    e.frappe('!')
    enregistre(e, 'fichier avec un CR isolé', 'CRMIL.TXT')
    quitter_editeur(e)
    # LF final
    ouvre(e, 'SANS.TXT', SANS, titre='« edit SANS.TXT » : un fichier sans LF final : la dernière ligne compte (2 lignes)')
    e.frappe('z')
    e.op('retour')
    enregistre(e, 'fichier sans LF final, texte modifié puis remis comme avant : il reçoit un LF final (choix T18)', 'SANS.TXT')
    quitter_editeur(e)
    ouvre(e, 'SANS2.TXT', SANS, titre='« edit SANS2.TXT » : le même fichier sans LF final, qu\'on enregistre SANS l\'avoir modifié')
    e.sauver('s')
    e.banc.images(60)
    got = e.fichier('SANS2.TXT')
    e.ok('Ctrl+S sans modification : le fichier est réécrit avec son LF final, ou laissé tel quel [ambigu : le contrat ne dit pas si Ctrl+S écrit un texte qui n\'a pas changé]', got in (SANS + b'\n', SANS), _court(got))
    e.note('Ctrl+S sur un texte non modifié : %s' % ('le fichier est réécrit (LF final ajouté)' if got == SANS + b'\n' else 'le fichier est laissé tel quel'))
    quitter_editeur(e)
    # un texte qui rétrécit
    ouvre(e, 'BIG.TXT', BIG)
    libre0 = e.libre()
    e.op('ctrl_k', 30)                                # le presse-papiers tient 32 lignes : on coupe par lots de 30, une autre touche entre les lots
    e.op('debut')
    e.op('ctrl_k', 30)
    enregistre(e, 'BIG.TXT réduit de 100 à 40 lignes (Ctrl+K ×30, Début, Ctrl+K ×30)', 'BIG.TXT')
    e.ok('...la taille du fichier sur la carte a diminué de 60 lignes (mdir) et la place libre a augmenté', dict((n, t) for n, d, t in e.liste()).get('BIG.TXT') == len(e.m.octets()) and e.libre() >= libre0,
         'mdir : %s ; libre %d -> %d' % ([x for x in e.liste() if x[0] == 'BIG.TXT'], libre0, e.libre()))
    quitter_editeur(e)
    # les cas limites : ligne de 255 caractères, tabulation, Latin-1
    ouvre(e, 'L255.TXT', octets_de(L255))
    e.op('ctrl_fin')
    e.frappe('!')
    enregistre(e, 'ligne de 255 caractères, tabulation au milieu d\'une ligne, caractères Latin-1', 'L255.TXT')
    e.ok('...la tabulation est restée une tabulation (octet 9) et les accents des octets Latin-1', b'b\tc\n' in (e.fichier('L255.TXT') or b'') and b'\xe9\xe8\xe0!' in (e.fichier('L255.TXT') or b''), _court(e.fichier('L255.TXT')))
    e.ok('mdir : les noms des fichiers de la carte n\'ont pas changé (pas de doublon, pas de fichier perdu ni créé)', sorted(e.noms()) == noms0, '%s -> %s' % (noms0, sorted(e.noms())))
    e.bloc_fsck('S87d')
    return e


# ======================================================================================================
#  S87e : quitter (§5.2)
# ======================================================================================================
def S87e_quitter(noyau):
    """S87e : Ctrl+Q et F10 (modifié ou non : « Enregistrer ? o / n / Échap »), FERMER du menu, « Quitter Irchystem » avec un texte non enregistré (il demande : rapport 11) ; les places se libèrent."""
    T0 = b'un\ndeux\ntrois\n'
    e = EssaiE('S87e', noyau, api8=True, fichiers=[('f', 'Q%d.TXT' % i, T0) for i in range(1, 8)])
    e.boot_t()
    ouvre(e, 'Q1.TXT', T0)
    e.ok('l\'éditeur occupe une place (info_place : un « EDIT.IRX »)', len(e.place_de('EDIT.IRX')) == 1, str(e.n_programmes()))
    quitter_editeur(e, 'q', 'Ctrl+Q sans modification : la fenêtre se ferme tout de suite, sans question')
    e.banc.images(10)
    e.ok('...la place est libre', not e.place_de('EDIT.IRX'), str(e.n_programmes()))
    ouvre(e, 'Q2.TXT', T0)
    quitter_editeur(e, 'F10', 'F10 sans modification : la fenêtre se ferme tout de suite')
    # modifié : la question
    ouvre(e, 'Q3.TXT', T0)
    e.frappe('x')
    e.verif('un caractère tapé : le titre est « Q3.TXT * »')
    e.cle('q', True)
    msg = e.attendre_message(re.compile('Enregistrer'), 200)
    e.ok('Ctrl+Q sur un texte modifié : la ligne d\'état pose « Enregistrer ? o / n / Échap »', msg == QUESTION, 'message lu : %r' % msg)
    e.verif('...la fenêtre reste ouverte, le texte est le même (modifié)', msg=QUESTION)
    e.cle('ECHAP')
    e.banc.images(20)
    s = e.etat()
    e.ok('Échap : la question disparaît, la fenêtre reste, le texte reste marqué modifié (« * »)', s is not None and 'Enregistrer' not in s['brut'], 'ligne d\'état : %r' % (s and s['brut']))
    e.verif('...l\'écran est celui du modèle (titre avec « * »)')
    e.frappe('y')
    e.verif('...et on peut continuer à taper')
    e.cle('F10')
    msg = e.attendre_message(re.compile('Enregistrer'), 200)
    e.ok('F10 sur un texte modifié : la même question', msg == QUESTION, 'message lu : %r' % msg)
    e.cle('n')
    e.ok('« n » : l\'éditeur se ferme', e.fermee(240), '')
    e.retour_terminal()
    e.ok('...sans enregistrer : Q3.TXT est inchangé sur la carte', e.fichier('Q3.TXT') == T0, _court(e.fichier('Q3.TXT')))
    e.banc.images(10)
    e.ok('...la place est libre', not e.place_de('EDIT.IRX'), str(e.n_programmes()))
    ouvre(e, 'Q4.TXT', T0)
    e.op('ctrl_fin')
    e.frappe('fin')
    e.cle('q', True)
    msg = e.attendre_message(re.compile('Enregistrer'), 200)
    e.ok('Ctrl+Q, texte modifié : la question', msg == QUESTION, 'message lu : %r' % msg)
    e.cle('o')
    e.ok('« o » : l\'éditeur se ferme', e.fermee(300), '')
    e.retour_terminal()
    e.sauvegarde_ok('...après avoir enregistré : Q4.TXT = le texte du modèle', 'Q4.TXT', e.m.octets())
    # FERMER du menu
    ouvre(e, 'Q5.TXT', T0)
    f_ok = fermer_par_menu(e)
    e.ok('FERMER du menu de la fenêtre, texte non modifié : l\'éditeur se ferme', f_ok and e.fermee(240), '')
    e.retour_terminal()
    ouvre(e, 'Q6.TXT', T0)
    e.frappe('z')
    f_ok = fermer_par_menu(e)
    msg = e.attendre_message(re.compile('Enregistrer'), 200)
    e.ok('FERMER du menu de la fenêtre, texte modifié : la même question qu\'avec Ctrl+Q', f_ok and msg == QUESTION, 'message lu : %r' % msg)
    e.cle('o')
    e.ok('...« o » : il enregistre et se ferme', e.fermee(300), '')
    e.retour_terminal()
    e.sauvegarde_ok('...Q6.TXT enregistré', 'Q6.TXT', e.m.octets())
    # « Quitter Irchystem » avec un texte non enregistré (rapport 11, choix E2) : l'éditeur demande, le noyau attend la réponse ; « n » : retour au moniteur
    if getattr(e, 'sim', False):
        return e
    ouvre(e, 'Q7.TXT', T0)
    e.frappe('perdu')
    e.vers(900, 500)
    e.banc.images(2)
    e.banc.clic(2)
    e.banc.images(8)
    img = BA.vers565(e.banc.ecran())
    ig = pointeurs_ignores(img)
    dx, dy = 880, 480
    pos = E.trouver_texte(img[dy:720, dx:1280], 'Quitter Irchystem', ignore=ig[dy:720, dx:1280])
    e.ok('le menu du fond a une ligne « Quitter Irchystem »', bool(pos), 'texte introuvable')
    if pos:
        e.vers(dx + pos[0][0] + 30, dy + pos[0][1] + 8)
        e.banc.images(2)
        e.banc.souris(0, 0, 1)
        e.banc.images(1)
        e.banc.souris(0, 0, 0)
        msg = e.attendre_message(re.compile('Enregistrer'), 200)
        e.ok('« Quitter Irchystem » avec un éditeur à texte modifié : il pose « Enregistrer ? o / n / Échap »', msg == QUESTION, 'message lu : %r' % msg)
        e.banc.images(300)
        d = e.banc.etat_affichage()
        s = e.etat()
        e.ok('...et le noyau attend la réponse : 300 images plus tard, toujours l\'éditeur et sa question', d['disp'] & 3 == 1 and s is not None and QUESTION in s['brut'],
             '%s ; ligne d\'état : %r' % (d, s and s['brut']))
        e.ok('...rien n\'est écrit pendant l\'attente : Q7.TXT est inchangé', e.fichier('Q7.TXT') == T0, _court(e.fichier('Q7.TXT')))
        e.cle('n')
        k, _ = S5._images_jusqu_au_moniteur(e, None, 400)
        e.ok('« n » : le noyau rend la main au moniteur', k is not None, 'jamais en 400 images ; UART %r' % e.banc.uart()[-120:])
        e.banc.images(30)
        e.ok('...sans enregistrer : Q7.TXT est inchangé sur la carte', e.fichier('Q7.TXT') == T0, _court(e.fichier('Q7.TXT')))
    e.bloc_fsck('S87e')
    return e


# ======================================================================================================
#  S87f : chercher (§5.2)
# ======================================================================================================
def texte_recherche():
    L = ['ligne %02d : du texte sans rien de special' % i for i in range(1, 41)]
    L[2] = 'xx alpha yy'
    L[9] = 'alpha beta gamma'
    L[19] = 'milieu Alpha seulement'
    L[34] = 'fin de ligne alpha'
    return L


def S87f_chercher(noyau):
    """S87f : Ctrl+F (le texte se tape dans la ligne d'état, Entrée cherche après le curseur), F3 (suivant), casse respectée, retour au début, texte absent."""
    L = texte_recherche()
    octs = octets_de(L)
    e = EssaiE('S87f', noyau, fichiers=[('f', 'CH.TXT', octs), ('f', 'CH2.TXT', octs), ('f', 'CH3.TXT', octs)])
    e.boot_t()
    m = ouvre(e, 'CH.TXT', octs)
    e.cle('f', True)
    e.banc.images(10)
    e.frappe_invite('alp')
    s = e.etat()
    e.ok('Ctrl+F : le texte tapé (« alp ») apparaît dans la ligne d\'état', s is not None and 'alp' in s['brut'][len(s['nom'] or ''):], 'ligne d\'état lue : %r' % (s and s['brut']))
    e.frappe_invite('ha')
    e.cle('ENTREE')
    occ = [(l, L[l].index('alpha')) for l in range(len(L)) if 'alpha' in L[l]]          # (2, 3), (9, 0), (34, 13) : « Alpha » (ligne 20) n'en est pas une
    m.poser(*occ[0])
    i = e.verif('Entrée : le curseur va à la première occurrence de « alpha » après le curseur : ligne 3, colonne 4 [ambigu : au début du mot, ou derrière lui]', permis=[(occ[0][0], occ[0][1] + 5)])
    fin_motif = i >= 0 and e.dernier['c'] == occ[0][1] + 5
    if i >= 0:
        e.note1('fin_motif', 'chercher : le curseur se place %s de l\'occurrence' % ('derrière la fin' if fin_motif else 'au début'))
    k = 5 if fin_motif else 0

    def suivant(l, c, titre):
        m.poser(l, c + k)
        e.cle('F3')
        return e.verif(titre, permis=[(l, c + (0 if k else 5))])
    suivant(occ[1][0], occ[1][1], 'F3 : l\'occurrence suivante (ligne 10, « alpha beta gamma »)')
    suivant(occ[2][0], occ[2][1], 'F3 : l\'occurrence suivante (ligne 35, « fin de ligne alpha ») ; « Alpha » (A majuscule, ligne 20) est sautée : la casse est respectée')
    suivant(occ[0][0], occ[0][1], 'F3 : plus d\'occurrence après le curseur : on repart du début du fichier (ligne 3)')
    suivant(occ[1][0], occ[1][1], 'F3 : et l\'occurrence suivante (ligne 10)')
    e.fermer_sans_enregistrer()
    # la casse : « Alpha » seul
    m = ouvre(e, 'CH2.TXT', octs)
    e.cle('f', True)
    e.banc.images(6)
    e.frappe_invite('Alpha')
    e.cle('ENTREE')
    m.poser(19, 7)
    i = e.verif('Ctrl+F « Alpha » : trouve la seule occurrence en majuscule (ligne 20, colonne 8), pas « alpha » des lignes 3 et 10 [casse respectée]', permis=[(19, 12)])
    e.fermer_sans_enregistrer()
    # texte absent
    m = ouvre(e, 'CH3.TXT', octs)
    e.op('bas', 5)
    e.verif('cinq lignes plus bas', hs_strict=True)
    e.cle('f', True)
    e.banc.images(6)
    e.frappe_invite('zzzzz')
    e.cle('ENTREE')
    e.banc.images(30)
    s = e.etat()
    e.verif('un texte absent : le curseur ne bouge pas, le texte non plus (pas de modification)')
    e.note('chercher un texte absent : la ligne d\'état dit %r' % (s and s['msg']))
    e.cle('F3')
    e.banc.images(20)
    e.verif('F3 sur le même texte absent : toujours rien de changé')
    # la touche F3 sans recherche, puis Ctrl+F une deuxième fois : observés
    e.cle('f', True)
    e.banc.images(6)
    s = e.etat()
    e.note('un deuxième Ctrl+F : la ligne d\'état montre %r (le texte précédent est %s)' % (s and s['brut'][len(s['nom'] or ''):].strip(), 'gardé' if s and 'zzzzz' in s['brut'] else 'effacé'))
    e.cle('ECHAP')
    e.banc.images(12)
    e.cle('x')
    e.banc.images(12)
    s = e.etat()
    e.note('Échap dans la question de recherche, puis une frappe (« x ») : la ligne d\'état montre %r' % (s and s['brut'][:60]))
    e.fermer_sans_enregistrer()
    return e


# ======================================================================================================
#  S87g : aller à la ligne N (§5.2)
# ======================================================================================================
def S87g_aller_ligne(noyau):
    """S87g : Ctrl+G N (le nombre se tape dans la ligne d'état), première, dernière et ligne du milieu ; N hors du fichier : observé."""
    U = uniformes(100)
    octs = octets_de(U)
    e = EssaiE('S87g', noyau, fichiers=[('f', 'GO.TXT', octs)])
    e.boot_t()
    m = ouvre(e, 'GO.TXT', octs)
    e.cle('g', True)
    e.banc.images(8)
    e.frappe_invite('57')
    s = e.etat()
    e.ok('Ctrl+G : le nombre tapé (57) apparaît dans la ligne d\'état', s is not None and '57' in s['brut'][len(s['nom'] or ''):], 'ligne d\'état lue : %r' % (s and s['brut']))
    e.cle('ENTREE')
    m.poser(56, 0)
    i = e.verif('Entrée : le curseur est sur la ligne 57 (la colonne n\'est pas fixée par le contrat : début de ligne, ou la colonne d\'avant)', permis=[(56, 0)])
    e.ok('...la ligne d\'état dit « ligne 57/100 »', e.etat()['ligne'] == 57 and e.etat()['total'] == 100, '%r' % e.etat()['brut'])
    e.ok('...le texte n\'est pas modifié (pas de « * »)', not m.modif, '')
    for n in (100, 1, 31, 30, 75):
        e.cle('g', True)
        e.banc.images(6)
        e.frappe_invite(str(n))
        e.cle('ENTREE')
        m.poser(n - 1, 0)
        e.verif('Ctrl+G %d : la ligne %d est sous le curseur et à l\'écran' % (n, n), permis=[(n - 1, 0)])
        e.ok('...la ligne d\'état dit « ligne %d/100 »' % n, e.etat()['ligne'] == n, '%r' % e.etat()['brut'])
    # hors du fichier : observé
    for n in (0, 101, 9999):
        e.cle('g', True)
        e.banc.images(6)
        e.frappe_invite(str(n))
        e.cle('ENTREE')
        e.banc.images(20)
        s = e.etat()
        o = e.lire()
        e.note('Ctrl+G %d (hors du fichier, 1 à 100) : ligne d\'état %r' % (n, s and s['brut'][:50]))
        e.ok('Ctrl+G %d : l\'éditeur répond toujours (le curseur est sur l\'écran, une ligne valide)' % n, o is not None and len(o['curseurs']) == 1 and s['ligne'] is not None and 1 <= s['ligne'] <= 100, '%r' % (s and s['brut']))
        if s and s['ligne']:
            m.poser(s['ligne'] - 1, 0)
    e.cle('F10')
    e.banc.images(10)
    return e


# ======================================================================================================
#  S87h : Ctrl+K, Ctrl+C, Ctrl+V (§5.2)
# ======================================================================================================
def S87h_presse_papiers(noyau):
    """S87h : couper (Ctrl+K, plusieurs de suite ; rapport 35 : plus de limite de 32 lignes), copier (Ctrl+C), coller avant la ligne du curseur (Ctrl+V)."""
    P = ['p%02d' % i for i in range(1, 21)]
    Q = ['q%02d' % i for i in range(1, 41)]
    e = EssaiE('S87h', noyau, fichiers=[('f', 'PP.TXT', octets_de(P)), ('f', 'QQ.TXT', octets_de(Q)), ('f', 'V.TXT', octets_de(P[:5]))])
    e.boot_t()
    m = ouvre(e, 'PP.TXT', octets_de(P))
    e.op('ctrl_v')
    e.verif('Ctrl+V avec un presse-papiers vide : rien ne change, le texte n\'est pas modifié', hs_strict=True)
    e.op('bas', 2)
    e.op('ctrl_c')
    e.verif('Ctrl+C sur la ligne 3 : le texte n\'est pas modifié (pas de « * »), le curseur ne bouge pas', hs_strict=True)
    e.op('bas', 5)
    k0 = m.l
    e.op('ctrl_v')
    i = e.verif('Ctrl+V sur la ligne 8 : « p03 » est collée AVANT la ligne du curseur (la liste devient p01 ... p07 p03 p08 ...) [ambigu : où va le curseur : sur la ligne d\'avant, ou sur la ligne collée]', permis=[(k0, 0), (k0, m.c)])
    if i >= 0:
        e.note1('curseur_colle', 'Ctrl+V : le curseur est %s' % ('sur la ligne d\'origine, descendue d\'une ligne' if e.dernier['l'] == k0 + 1 else 'sur la première ligne collée'))
    e.op('ctrl_debut')
    e.op('ctrl_k')
    perm = [(0, 0), (0, m.c)]
    e.verif('Ctrl+K sur la ligne 1 : « p01 » disparaît du texte (le texte est modifié : « * »)', permis=perm)
    e.op('ctrl_v')
    e.verif('Ctrl+V : « p01 » revient avant la ligne du curseur (le texte est de nouveau p01 p02 ...)', permis=[(0, 0), (1, 0), (0, m.c)])
    # Ctrl+K plusieurs de suite
    e.op('ctrl_debut')
    e.op('ctrl_k', 3)
    e.verif('Ctrl+K ×3 de suite sur le début : trois lignes disparaissent (p01, p02, p03)', permis=[(0, 0)])
    e.ok('...le texte est maintenant sans p01 à p03 (17 lignes + la ligne collée plus haut)', e.m.n == 18, 'lignes du modèle : %d' % e.m.n)
    e.op('bas', 4)
    e.op('ctrl_v')
    e.verif('Ctrl+V : les TROIS lignes coupées sont collées d\'un coup, dans leur ordre, avant la ligne du curseur', permis=[(m.l - 3, 0), (m.l - 3, m.c)])
    # Ctrl+C remplace
    e.op('ctrl_c')
    e.op('ctrl_debut')
    e.op('ctrl_v')
    e.verif('Ctrl+C puis Ctrl+V : une seule ligne est collée (Ctrl+C remplace le presse-papiers : les trois lignes de Ctrl+K ne sont plus là)', permis=[(0, 0), (0, m.c), (1, 0)])
    # Ctrl+K non consécutifs : ambigu
    e.op('ctrl_debut')
    la = m.courante()
    e.op('ctrl_k')
    e.op('bas', 2)
    lb = m.courante()
    e.op('ctrl_k')
    e.verif('Ctrl+K, ↓ ×2, Ctrl+K : deux lignes coupées', permis=[(m.l, 0), (m.l, m.c)])
    # le presse-papiers : la dernière seule (remplace) ou les deux (ajoute) ?
    e.op('ctrl_debut')
    n_avant = m.n
    v_remplace = [lb]
    v_ajoute = [la, lb]
    e.cle('v', True)
    o = None
    for _ in range(40):
        o = e.etat()
        if o and o['total'] in (n_avant + 1, n_avant + 2):
            break
        e.banc.images(3)
    ajoute = bool(o and o['total'] == n_avant + 2)
    e.ok('Ctrl+V après deux Ctrl+K qui ne se suivent pas [ambigu : le deuxième remplace le presse-papiers (1 ligne collée), ou s\'y ajoute (2 lignes)]', bool(o and o['total'] in (n_avant + 1, n_avant + 2)), 'total lu : %r (avant : %d)' % (o and o['total'], n_avant))
    e.note1('k_non_consecutifs', 'Ctrl+K qui ne suit pas un Ctrl+K : le presse-papiers %s' % ('reçoit la ligne en plus des précédentes' if ajoute else 'est remplacé par la ligne coupée'))
    m.remplace = not ajoute
    m.clip = v_ajoute if ajoute else v_remplace
    m.ctrl_v()
    e.verif('...les lignes collées sont celles de la forme observée (dans l\'ordre de la coupe)', permis=[(m.l - len(m.clip), 0), (m.l - len(m.clip), m.c), (0, 0), (0, m.c)])
    e.cle('F10')
    e.cle('n')
    e.fermee(200)
    e.retour_terminal()
    # rapport 35 §4 : le presse-papiers du système n'a plus de limite de 32 lignes
    m = ouvre(e, 'QQ.TXT', octets_de(Q))
    for _ in range(33):
        e.cle('k', True, attente=3)
        m.ctrl_k()
    e.verif('Ctrl+K ×33 de suite : le texte perd 33 lignes (7 restent)', permis=[(0, 0)])
    e.op('ctrl_v')
    e.verif('Ctrl+V : les 33 lignes collées (le texte a de nouveau 40 lignes)', permis=[(0, 0), (0, m.c)])
    e.ok('...33 lignes collées', len(m.clip) == 33 and m.n == 40, 'presse-papiers du modèle : %d, texte : %d' % (len(m.clip), m.n))
    enregistre(e, 'Ctrl+S après les coupes et les collages', 'QQ.TXT')
    e.bloc_fsck('S87h')
    return e


# ======================================================================================================
#  S87i : la souris (§5.2)
# ======================================================================================================
def S87i_souris(noyau):
    """S87i : un clic gauche dans le texte place le curseur (milieu, fin de ligne trop courte, ligne du bas, texte défilé, décalage de 40 colonnes) sans modifier le texte."""
    L = ['abcdefghij' * 3, 'court', '', 'x' * 120, 'mmmmmmmmmmmmmmmmmmmmmmmmmmm'] + uniformes(60, 'S')
    octs = octets_de(L)
    e = EssaiE('S87i', noyau, fichiers=[('f', 'CLIC.TXT', octs)])
    e.boot_t()
    m = ouvre(e, 'CLIC.TXT', octs)
    clic_case(e, 4, 12)
    m.poser(4, 12)
    e.verif('clic gauche sur la case (ligne 5, colonne 13) : le curseur y va', top=0, hs_strict=False)
    e.ok('...un clic ne modifie pas le texte (pas de « * » dans le titre)', not m.modif and e.titre_fenetre() is not None, '')
    clic_case(e, 0, 0)
    m.poser(0, 0)
    e.verif('clic sur la case (1, 1) : le curseur va en haut à gauche', top=0, hs_strict=True)
    clic_case(e, 1, 30)
    m.poser(1, len(L[1]))
    e.verif('clic à droite de la fin d\'une ligne courte (« court », case 31) : le curseur va à la fin de la ligne (colonne 6)', top=0, hs_strict=True)
    clic_case(e, 2, 20)
    m.poser(2, 0)
    e.verif('clic sur une ligne vide : le curseur va en colonne 1', top=0, hs_strict=True)
    clic_case(e, 29, 5)
    m.poser(29, 5)
    e.verif('clic sur la dernière ligne de l\'écran (ligne 30, colonne 6)', top=0, hs_strict=True)
    e.frappe('Z')
    e.verif('une frappe après un clic s\'insère à la case cliquée (« Z » en ligne 30 colonne 6)', top=0, hs_strict=True)
    # décalage de 40 colonnes
    clic_case(e, 3, 79)
    m.poser(3, 79)
    e.verif('clic sur la case (4, 80) de la ligne de 120 colonnes : colonne 79', top=0, hs_strict=True)
    e.op('droite', 2)
    e.verif('→ ×2 : colonne 81 : décalage de 40', top=0, hs_strict=True)
    z = e.dernier
    clic_case(e, 3, 10)
    m.poser(3, z['hs'] + 10)
    e.verif('clic sur la case (4, 11) alors que le texte est décalé de 40 : c\'est la colonne 50 du texte', top=0)
    # texte défilé en hauteur
    e.op('ctrl_fin')
    e.verif('Ctrl+Fin : la fin du fichier est à l\'écran')
    top = e.dernier['top']
    clic_case(e, 4, 3)
    m.poser(top + 4, 3)
    e.verif('texte défilé (la ligne du haut est la %d) : un clic sur la ligne d\'écran 5 va à la ligne %d du fichier' % (top + 1, top + 5), top=top)
    clic_case(e, 10, 2)
    m.poser(top + 10, 2)
    e.verif('un autre clic (ligne d\'écran 11, colonne 3)', top=top)
    # clics hors du texte : observés
    z = e.zone
    avant = (m.l, m.c)
    e.clic(z[0] + 300, z[1] + 492)
    e.vers(1270, 712)
    e.banc.images(10)
    o = e.lire()
    e.note('clic dans la ligne d\'état : le curseur %s' % ('n\'a pas bougé' if o and o['curseurs'] and (top + o['curseurs'][0][0], o['curseurs'][0][1]) == avant else 'a bougé : %s' % (o and o['curseurs'])))
    e.verif('...l\'éditeur répond toujours et le texte n\'est pas modifié', permis=[(m.l, m.c)])
    e.cle('F10')
    e.banc.images(10)
    return e


# ======================================================================================================
#  S87j : ouvrir (§5.3) : fichier absent, sans nom, trop grand, limites 832 × 255
# ======================================================================================================
def S87j_ouvrir(noyau):
    """S87j : fichier absent (« nouveau fichier »), « edit » sans nom, fichier trop grand (833 lignes, ligne de 256 caractères : « trop grand : ligne N », rien changé), limites 832 lignes et 255 caractères."""
    G833 = octets_de(['ligne %d' % i for i in range(1, 834)])
    G832 = octets_de(['ligne %d' % i for i in range(1, 833)])
    L256 = octets_de(['court', 'x' * 100, 'y' * 256, 'z'])
    L255C = (b'a' * 255 + b'\r\n') * 3 + b'fin\r\n'
    VIDE = b''
    e = EssaiE('S87j', noyau, api8=True, fichiers=[('f', 'G833.TXT', G833), ('f', 'G832.TXT', G832), ('f', 'L256.TXT', L256), ('f', 'L255C.TXT', L255C), ('f', 'VIDE.TXT', VIDE), ('f', 'MINUS.TXT', b'min\n')])
    e.boot_t()
    # fichier absent
    m = M.Ed('NOUVEAU.TXT', [])
    e.ouvrir('NOUVEAU.TXT', m)
    s = None
    for _ in range(40):
        s = e.etat()
        if s and s['msg']:
            break
        e.banc.images(3)
    e.ok('fichier absent : la ligne d\'état dit « nouveau fichier »', s is not None and s['msg'] == 'nouveau fichier', 'message lu : %r' % (s and s['msg']))
    e.verif('fichier absent : un texte vide (une ligne vide, curseur en (0, 0), titre « NOUVEAU.TXT »)', top=0, hs_strict=True, msg='nouveau fichier')
    e.ok('...le fichier n\'existe pas encore sur la carte (il est créé au premier enregistrement)', 'NOUVEAU.TXT' not in e.noms(), str(e.noms()))
    e.frappe('premiere\nsecondes')
    e.verif('taper deux lignes dans le nouveau fichier', hs_strict=True)
    e.cle('s', True)
    m.modif = False
    e.attendre_message(re.compile('enregistr'), 300)
    e.sauvegarde_ok('Ctrl+S : le fichier est créé : « premiere\\nsecondes\\n »', 'NOUVEAU.TXT', b'premiere\nsecondes\n')
    e.cle('q', True)
    e.fermee(200)
    e.retour_terminal()
    # edit sans nom
    avant = e.noms()
    e.zone = None
    e.taper_t('edit')
    e.entree_t()
    ok = e.attendre_fenetre(True, 600)
    e.ok('« edit » sans nom : une fenêtre s\'ouvre', ok, 'pas de fenêtre')
    if ok:
        e.banc.images(8)
        s = e.etat()
        e.ok('...elle dit « il manque le nom du fichier »', s is not None and s['msg'] == 'il manque le nom du fichier', 'message lu : %r' % (s and s['brut']))
        e.cle('x')
        e.ok('...et se ferme à la première touche', e.fermee(200), 'la fenêtre est toujours là')
        e.retour_terminal()
        e.ok('...rien n\'est créé sur la carte', e.noms() == avant, '%s -> %s' % (avant, e.noms()))
        e.banc.images(10)
        e.ok('...la place est libre', not e.place_de('EDIT.IRX'), str(e.n_programmes()))
    # trop grand
    for nom, octs, k in (('G833.TXT', G833, 833), ('L256.TXT', L256, 3)):
        e.zone = None
        e.taper_t('edit ' + nom)
        e.entree_t()
        ok = e.attendre_fenetre(True, 900)
        e.ok('« edit %s » : une fenêtre s\'ouvre' % nom, ok, 'pas de fenêtre')
        if not ok:
            continue
        e.banc.images(10)
        s = e.etat()
        msg = s['msg'] if s else None
        e.ok('%s (%s) : la ligne d\'état dit « trop grand : ligne %d »' % (nom, 'plus de 832 lignes' if k == 833 else 'une ligne de 256 caractères', k),
             msg == 'trop grand : ligne %d' % k or msg == 'trop grand : ligne %d' % (k - 1), 'message lu : %r' % msg)
        if msg == 'trop grand : ligne %d' % (k - 1):
            e.note1('numerotation', '« trop grand : ligne N » : N compte à partir de 0 (le contrat ne dit pas)')
        e.cle('x')
        e.ok('...la fenêtre se ferme à la première touche', e.fermee(200), '')
        e.retour_terminal()
        e.ok('...rien n\'est changé : %s est identique à l\'original' % nom, e.fichier(nom) == octs, _court(e.fichier(nom)))
        e.banc.images(10)
        e.ok('...la place est libre', not e.place_de('EDIT.IRX'), str(e.n_programmes()))
    # 832 lignes : s'ouvre
    m = ouvre(e, 'G832.TXT', G832, titre='832 lignes (le maximum) : le fichier s\'ouvre, « ligne 1/832 »')
    e.op('ctrl_fin')
    e.verif('Ctrl+Fin sur 832 lignes : la ligne 832, après « ligne 832 »')
    e.ok('...la ligne d\'état dit « ligne 832/832 »', e.etat()['ligne'] == 832 and e.etat()['total'] == 832, '%r' % e.etat()['brut'])
    e.cle('q', True)
    e.fermee(200)
    e.retour_terminal()
    # 255 caractères avec des CRLF : s'ouvre
    m = ouvre(e, 'L255C.TXT', L255C, titre='trois lignes de 255 caractères en CRLF (les CR ne comptent pas) : le fichier s\'ouvre')
    e.op('fin')
    e.verif('Fin sur une ligne de 255 caractères : le curseur est après le dernier caractère (colonne 255), le texte décalé')
    e.cle('q', True)
    e.fermee(200)
    e.retour_terminal()
    # fichier vide
    e.zone = None
    e.taper_t('edit VIDE.TXT')
    e.entree_t()
    ok = e.attendre_fenetre(True, 600)
    e.ok('fichier vide (0 octet) : une fenêtre s\'ouvre', ok, '')
    if ok:
        e.banc.images(8)
        s = e.etat()
        o = e.lire()
        e.note('fichier vide : la ligne d\'état dit %r' % (s and s['brut'][:60]))
        e.ok('...un texte vide (« ligne 1/1 » ou « ligne 1/0 », aucun caractère, un curseur)', o is not None and len(o['curseurs']) == 1 and not any(o['lignes']) and s['ligne'] in (0, 1) and s['total'] in (0, 1), '%r' % (s and s['brut']))
        e.cle('q', True)
        e.fermee(200)
        e.retour_terminal()
    # nom en minuscules
    e.zone = None
    e.taper_t('edit minus.txt')
    e.entree_t()
    ok = e.attendre_fenetre(True, 600)
    e.ok('« edit minus.txt » (minuscules) : MINUS.TXT s\'ouvre (le noyau met les noms en majuscules)', ok, '')
    if ok:
        e.banc.images(8)
        o = e.lire()
        s = o['etat']
        e.ok('...le texte du fichier est affiché (« min »)', o['lignes'][0] == 'min', '%r' % o['lignes'][:2])
        e.note('« edit minus.txt » : la ligne d\'état écrit le nom « %s »' % s['nom'])
        e.cle('q', True)
        e.fermee(200)
        e.retour_terminal()
    e.bloc_fsck('S87j')
    return e


# ======================================================================================================
#  S87k : de vrais gros fichiers du dépôt (§5.4, §8)
# ======================================================================================================
def fichiers_du_depot():
    """[(chemin relatif, octets)] : les .c et .h de apps/, apps/term/, lib/ du dépôt (la copie sur laquelle on lance le banc)."""
    out = []
    for d in ('apps', 'apps/term', 'lib'):
        p = os.path.join(IRCH, d)
        if not os.path.isdir(p):
            continue
        for f in sorted(os.listdir(p)):
            if f.endswith('.c') or f.endswith('.h'):
                out.append((d + '/' + f, open(os.path.join(p, f), 'rb').read()))
    return out


def S87k_gros_fichiers(noyau):
    """S87k : apps/lune.c (376 lignes) et lib/irx.h : ouverture, fin du fichier, ligne la plus longue, réenregistrement à l'identique ; mesure des fichiers du dépôt que l'éditeur refuserait."""
    d = dict(fichiers_du_depot())
    refus = [(n, M.trop_grand(o)) for n, o in d.items() if M.trop_grand(o)]
    gros = [(n, len(M.lire_fichier(o)), max((len(x) for x in M.lire_fichier(o)), default=0)) for n, o in d.items()]
    lune, irx = d['apps/lune.c'], d['lib/irx.h']
    e = EssaiE('S87k', noyau, fichiers=[('f', 'LUNE.C', lune), ('f', 'IRXH.H', irx)])
    for n, k in refus:
        e.note('MESURE : %s ne s\'ouvrirait pas dans l\'éditeur (rapport 35 §1 : 832 lignes de 255 caractères au plus) : la ligne %d est la première à dépasser' % (n, k))
    e.note('MESURE : les fichiers du dépôt (lignes, plus longue ligne) : %s' % ', '.join('%s %d/%d' % x for x in sorted(gros, key=lambda x: -x[1])[:8]))
    e.boot_t()
    for nom, octs, nl in (('LUNE.C', lune, None), ('IRXH.H', irx, None)):
        m = ouvre(e, nom, octs, titre='« edit %s » (fichier du dépôt, %d lignes) : le début du fichier à l\'écran, « ligne 1/%d »' % (nom, len(M.lire_fichier(octs)), len(M.lire_fichier(octs))), )
        e.op('ctrl_fin')
        e.verif('Ctrl+Fin sur %s : la fin du fichier à l\'écran, « ligne %d/%d »' % (nom, m.n, m.n))
        e.op('ctrl_debut')
        # la ligne la plus longue
        L = M.lire_fichier(octs)
        k = max(range(len(L)), key=lambda i: len(L[i]))
        e.cle('g', True)
        e.banc.images(6)
        e.frappe_invite(str(k + 1))
        e.cle('ENTREE')
        m.poser(k, 0)
        e.verif('Ctrl+G %d : la ligne la plus longue du fichier (%d caractères)' % (k + 1, len(L[k])), permis=[(k, 0)])
        e.op('fin')
        e.verif('Fin sur la ligne la plus longue (%d caractères) : le texte est décalé par pas de 40 colonnes, le bout de la ligne à l\'écran' % len(L[k]))
        e.ok('...décalage multiple de 40', e.dernier['hs'] % 40 == 0, 'décalage lu %s' % e.dernier['hs'])
        for l in (len(L) // 2, len(L) // 3):
            e.cle('g', True)
            e.banc.images(6)
            e.frappe_invite(str(l + 1))
            e.cle('ENTREE')
            m.poser(l, 0)
            e.verif('Ctrl+G %d : l\'écran montre les lignes autour de la ligne %d' % (l + 1, l + 1), permis=[(l, 0)])
        e.sauver('s')
        e.m.modif = False
        e.attendre_message(re.compile('enregistr'), 600)
        norm = M.octets_enregistres(L)
        got = None
        for _ in range(20):
            got = e.fichier(nom)
            if got == norm:
                break
            e.banc.images(6)
        e.ok('Ctrl+S sans rien changer : %s est réenregistré à l\'identique (aux CR et au LF final près : %s)' % (nom, 'ici le fichier n\'a ni CR ni LF manquant' if norm == octs else 'ici : CR ôtés et LF final ajouté'),
             got == norm or got == octs, 'octets : %s ; attendus : %s' % (_court(got), _court(norm)))
        if got != norm:
            e.note('Ctrl+S sur un texte non modifié : le fichier est laissé tel quel (le contrat ne dit pas si l\'enregistrement écrit un texte inchangé)')
        e.cle('q', True)
        e.fermee(200)
        e.retour_terminal()
    e.bloc_fsck('S87k')
    return e


# ======================================================================================================
#  S87l : F5 (compiler), F6 (lancer) (§5.5)
# ======================================================================================================
OK6_C = r'''struct evt { int type, f, x, y, boutons, touche, mods; };
struct noyau { int (*version)(); int (*fenetre)(); int (*fermer_fenetre)(); int (*titre)(); int (*placer)(); int (*evenement)(); int (*images)();
    int (*montrer)(); int (*effacer)(); int (*rect)(); int (*ligne)(); int (*texte)(); };
int main() {
    struct noyau *nk; struct evt e; int f;
    nk = (struct noyau *)0x1040;
    f = nk->fenetre("Essai F6", 180, 40);
    nk->effacer(f, 0xFFFF);
    nk->montrer(f);
    while (1) { nk->evenement(f, &e); if (e.type == 1) return 0; }
}
'''
ERR_C = OK6_C.replace('nk = (struct noyau *)0x1040;', 'nk = (struct noyau *)0x1040')          # il manque le « ; » à la ligne 6
ASM_C = 'int main() {\n    asm("bogus r1, r2");\n    return 0;\n}\n'                              # cc l'accepte, as dit « instruction inconnue »
COMPILE = ['-t', '0xC000', '-d', '0xA000', '-s', 'IRX0.S']


def gros_c(n):
    """Un programme C d'une centaine de lignes (n instructions simples), pour mesurer le temps de cc depuis l'éditeur."""
    L = ['int t[16];', 'int main() {', '    int i, s;', '    s = 0;']
    for k in range(n):
        L.append('    t[%d] = s + %d; s = s + t[%d];' % (k % 16, k, k % 16))
    L += ['    return s;', '}']
    return '\n'.join(L) + '\n'


def oracle_cc(nom, texte):
    """Compile `texte` (NOM.C) avec cc.mac puis as.mac du Mac, dans un dossier à part : rend (code de cc, première ligne écrite par cc ou None, code de as, première ligne écrite par as, octets du .IRX ou None, octets du .S ou None).
    Les lignes d'erreur de l'oracle sont celles que F5 doit montrer (« NOM.C:5: ';' attendu »)."""
    import shutil
    import subprocess
    import tempfile
    d = tempfile.mkdtemp(prefix='o8e_')
    try:
        for f in os.listdir(os.path.join(IRCH, 'lib')):
            p = os.path.join(IRCH, 'lib', f)
            if os.path.isfile(p):
                shutil.copy(p, os.path.join(d, f.upper()))
        base = nom.rsplit('.', 1)[0]
        open(os.path.join(d, nom), 'w', encoding='latin-1', newline='').write(texte)
        r = subprocess.run([os.path.join(IRCH, 'build', 'cc.mac')] + COMPILE + [nom], capture_output=True, text=True, cwd=d)
        t = (r.stdout + r.stderr).strip()
        cc_l = t.split('\n')[0] if t else None
        if r.returncode:
            return r.returncode, cc_l, None, None, None, None
        s = None
        for cand in (base + '.S', base + '.s'):
            if os.path.exists(os.path.join(d, cand)):
                s = open(os.path.join(d, cand), 'rb').read()
                open(os.path.join(d, base + '.S'), 'wb').write(s)      # sous Linux, cc.mac écrit NOM.s, que as.mac ne trouve pas sous le nom NOM.S
                break
        r2 = subprocess.run([os.path.join(IRCH, 'build', 'as.mac'), base + '.S', base + '.IRX'], capture_output=True, text=True, cwd=d)
        t2 = (r2.stdout + r2.stderr).strip()
        irx = open(os.path.join(d, base + '.IRX'), 'rb').read() if r2.returncode == 0 and os.path.exists(os.path.join(d, base + '.IRX')) else None
        return 0, cc_l, r2.returncode, (t2.split('\n')[0] if t2 else None), irx, s
    finally:
        shutil.rmtree(d, ignore_errors=True)


def attendre_message_ou_fin(e, motif, max_images=4000):
    """Attend un message de la ligne d'état qui correspond à `motif` ; rend (message, images attendues)."""
    r = re.compile(motif)
    for k in range(0, max_images, 4):
        s = e.etat()
        if s is not None and r.search(s['msg'] or s['brut']):
            return s['msg'], k
        e.banc.images(4)
    return None, max_images


def S87l_compiler(noyau):
    """S87l : F5 (enregistre puis cc et as : « NOM.IRX fait » ; erreur de cc : message et curseur sur la ligne ; erreur de as : message, curseur inchangé), F5 sur un fichier qui n'est pas .C, F6, le tout depuis le Terminal."""
    ok6 = OK6_C
    c_err = oracle_cc('ERR.C', ERR_C)
    c_asm = oracle_cc('ASM.C', ASM_C)
    c_ok = oracle_cc('OK6.C', '\n' + ok6)                       # la ligne vide ajoutée par Entrée en haut du fichier
    c_gros = oracle_cc('GROS.C', gros_c(100))
    gros_texte = gros_c(100)
    e = EssaiE('S87l', noyau, api8=True, cc=True, fichiers=[('f', 'OK6.C', ok6.encode('latin-1')), ('f', 'ERR.C', ERR_C.encode('latin-1')), ('f', 'ASM.C', ASM_C.encode('latin-1')),
                                                          ('f', 'GROS.C', gros_texte.encode('latin-1')), ('f', 'NOTES.TXT', b'pas du C\n')])
    e.note('oracle (cc.mac et as.mac du Mac) : ERR.C -> %r ; ASM.C -> cc %r puis as %r ; OK6.C -> .IRX de %s octets' % (c_err[1], c_asm[1], c_asm[3], len(c_ok[4]) if c_ok[4] else None))
    e.ok('l\'oracle (cc.mac) refuse ERR.C à la ligne 6 : « ERR.C:6: ... »', c_err[0] != 0 and c_err[1] and c_err[1].startswith('ERR.C:6:'), '%r' % (c_err,))
    e.ok('l\'oracle accepte ASM.C avec cc et le refuse avec as (« ASM.S:N: ... »)', c_asm[0] == 0 and c_asm[2] not in (0, None) and c_asm[3] and c_asm[3].startswith('ASM.S:'), '%r' % (c_asm[:4],))
    e.boot_t()
    # --- F5 réussi, avec un texte modifié (F5 enregistre d'abord)
    m = ouvre(e, 'OK6.C', ok6.encode('latin-1'))
    e.op('entree')
    e.op('ctrl_debut')
    e.verif('une ligne vide ajoutée en haut du programme', hs_strict=True)
    e.cle('F5')
    msg, k = attendre_message_ou_fin(e, r'fait|\.C:\d+:|erreur|S:\d+:', 6000)
    e.ok('F5 : la ligne d\'état dit « OK6.IRX fait »', msg == 'OK6.IRX fait', 'message lu : %r (après %d images)' % (msg, k))
    e.note('MESURE : F5 sur OK6.C (%d lignes) : %.1f s émulées jusqu\'à « fait »' % (m.n, k / 60.0))
    m.modif = False
    e.verif('F5 : le texte a été enregistré avant de compiler (plus de « * » dans le titre), l\'écran est celui du modèle', msg='OK6.IRX fait')
    e.sauvegarde_ok('...OK6.C sur la carte = le texte du modèle (la ligne vide en haut)', 'OK6.C', m.octets())
    irx, s = e.fichier('OK6.IRX'), e.fichier('OK6.S')
    e.ok('...OK6.S et OK6.IRX existent sur la carte', irx is not None and s is not None, 'noms : %s' % e.noms())
    if c_ok[4] is not None:
        e.ok('...OK6.IRX = ce que cc.mac puis as.mac font du même texte (octet pour octet, %d octets)' % len(c_ok[4]), irx == c_ok[4], 'carte : %s octets, oracle : %s octets' % (irx and len(irx), len(c_ok[4])))
    d1 = ''
    if s is not None and c_ok[5] is not None and s != c_ok[5]:
        k = next((i for i in range(min(len(s), len(c_ok[5]))) if s[i] != c_ok[5][i]), min(len(s), len(c_ok[5])))
        d1 = ' ; 1er octet différent : %d, carte %r, oracle %r' % (k, s[max(0, k - 20):k + 30], c_ok[5][max(0, k - 20):k + 30])
    e.ok('...OK6.S = le .S de cc.mac', c_ok[5] is None or s == c_ok[5], 'carte : %s octets, oracle : %s octets%s' % (s and len(s), c_ok[5] and len(c_ok[5]), d1))
    # --- F6 : lance OK6.IRX (non attaché)
    avant = len(e.place_de('OK6.IRX'))
    e.cle('F6')
    for _ in range(100):
        if e.place_de('OK6.IRX'):
            break
        e.banc.images(3)
    pl = e.place_de('OK6.IRX')
    e.ok('F6 : OK6.IRX est lancé (une place « OK6.IRX » dans info_place)', len(pl) == avant + 1, 'places : %s' % e.n_programmes())
    # elle ouvre sa fenêtre « Essai F6 » : le cadre de l'éditeur n'est plus devant
    e.banc.images(20)
    img = e.banc.ecran565()
    pos = E.trouver_texte(img, 'Essai F6', gras=True) or E.trouver_texte(img, 'Essai F6')
    e.ok('...son programme ouvre sa fenêtre « Essai F6 » (le titre est à l\'écran)', bool(pos), 'titre introuvable')
    for p in pl:
        e.terminer(p, 1)
    e.banc.images(10)
    e.ok('...(arrêté de force pour la suite) : la place est libre', not e.place_de('OK6.IRX'), str(e.n_programmes()))
    e.activer_zone(e.zone) if e.zone else None
    # --- erreur de cc : le curseur va à la ligne de l'erreur
    e.cle('q', True)
    e.fermee(200)
    e.retour_terminal()
    m = ouvre(e, 'ERR.C', ERR_C.encode('latin-1'))
    e.op('bas', 2)
    e.cle('F5')
    msg, k = attendre_message_ou_fin(e, r'\.C:\d+:|fait|erreur', 6000)
    e.ok('F5 sur ERR.C (il manque un « ; » à la ligne 6) : la ligne d\'état montre la première ligne écrite par cc : « %s »' % c_err[1], msg == c_err[1], 'message lu : %r' % msg)
    m.poser(5, 0)
    e.verif('...et le curseur est au début de la ligne 6 (celle que cc nomme)', permis=[(5, 0)], msg=c_err[1])
    e.ok('...ERR.IRX n\'a pas été fait', 'ERR.IRX' not in e.noms(), str(e.noms()))
    # corriger et recompiler
    e.op('fin')
    e.frappe(';')
    e.cle('F5')
    msg, k = attendre_message_ou_fin(e, r'fait|\.C:\d+:|erreur', 6000)
    e.ok('on corrige (« ; » en fin de ligne 6) et F5 : « ERR.IRX fait »', msg == 'ERR.IRX fait', 'message lu : %r' % msg)
    m.modif = False
    e.verif('...écran = modèle (texte corrigé, enregistré)', msg='ERR.IRX fait')
    e.cle('q', True)
    e.fermee(200)
    e.retour_terminal()
    # --- erreur de as : le message est montré sans déplacer le curseur
    m = ouvre(e, 'ASM.C', ASM_C.encode('latin-1'))
    e.op('bas')
    e.op('fin')
    e.cle('F5')
    msg, k = attendre_message_ou_fin(e, r'\.S:\d+:|\.C:\d+:|fait|erreur', 6000)
    e.ok('F5 sur ASM.C (cc l\'accepte, as refuse l\'instruction) : la ligne d\'état montre l\'erreur de as : « %s »' % c_asm[3], msg == c_asm[3], 'message lu : %r' % msg)
    e.verif('...le curseur n\'a pas bougé (une erreur de as n\'a pas de ligne du .C)', permis=[(1, len(m.lignes[1]))], msg=c_asm[3])
    e.ok('...ASM.IRX n\'a pas été fait', 'ASM.IRX' not in e.noms(), str(e.noms()))
    e.cle('q', True)
    e.fermee(200)
    e.retour_terminal()
    # --- F5 hors .C
    m = ouvre(e, 'NOTES.TXT', b'pas du C\n')
    noms0 = e.noms()
    e.cle('F5')
    e.banc.images(60)
    s = e.etat()
    e.note('F5 sur NOTES.TXT (« seulement pour un nom en .C ») : la ligne d\'état dit %r' % (s and s['brut'][:70]))
    e.ok('F5 sur un fichier qui n\'est pas en .C : rien n\'est compilé (aucun .S ni .IRX nouveau)', e.noms() == noms0 or sorted(set(e.noms()) - set(noms0)) == [], '%s -> %s' % (noms0, e.noms()))
    e.verif('...l\'éditeur répond toujours, le texte est le même', permis=[(m.l, m.c)])
    # F6 sans programme
    n_av = len(e.n_programmes() or [])
    e.cle('F6')
    e.banc.images(40)
    e.note('F6 sur NOTES.TXT (pas de NOTES.IRX) : la ligne d\'état dit %r' % ((e.etat() or {}).get('brut', '')[:70]))
    e.ok('...F6 sans .IRX ne lance rien', len(e.n_programmes() or []) == n_av, '%s' % e.n_programmes())
    e.cle('q', True)
    e.fermee(200)
    e.retour_terminal()
    # --- mesure : cc d'un programme de 100 lignes
    m = ouvre(e, 'GROS.C', gros_texte.encode('latin-1'))
    e.cle('F5')
    msg, k = attendre_message_ou_fin(e, r'fait|\.C:\d+:|\.S:\d+:|erreur', 12000)
    e.ok('F5 sur GROS.C (%d lignes) : « GROS.IRX fait »' % m.n, msg == 'GROS.IRX fait', 'message lu : %r' % msg)
    e.note('MESURE : cc + as d\'un fichier de %d lignes depuis l\'éditeur (F5) : %.1f s émulées' % (m.n, k / 60.0))
    if c_gros[4] is not None:
        e.ok('...GROS.IRX = celui de cc.mac et as.mac (octet pour octet)', e.fichier('GROS.IRX') == c_gros[4], 'carte : %s octets, oracle %s' % (len(e.fichier('GROS.IRX') or b''), len(c_gros[4])))
    e.cle('q', True)
    e.fermee(200)
    e.retour_terminal()
    e.bloc_fsck('S87l')
    return e


def S87l2_enchainement(noyau):
    """S87l2 : l'enchaînement du contrat §5.5 : « edit bonjour.c », Ctrl+S, Ctrl+Q, « cc bonjour.c », « bonjour » depuis le Terminal."""
    src = open(os.path.join(P6.GEN, 'BONJOUR.C'), 'rb').read() if os.path.exists(os.path.join(P6.GEN, 'BONJOUR.C')) else None
    if src is None:
        P6.tout_compiler()
        src = open(os.path.join(P6.GEN, 'BONJOUR.C'), 'rb').read()
    e = EssaiE('S87l2', noyau, api8=True, cc=True)
    e.boot_t()
    # BONJOUR.C est déjà sur la carte (cc=True) : on le modifie : « Bonjour Irchystem » devient « Salut Irchystem »
    L = M.lire_fichier(src)
    k = next(i for i, x in enumerate(L) if 'Bonjour Irchystem' in x)
    ouvre(e, 'BONJOUR.C', src)
    e.cle('g', True)
    e.banc.images(6)
    e.frappe_invite(str(k + 1))
    e.cle('ENTREE')
    e.m.poser(k, 0)
    e.verif('Ctrl+G : la ligne du texte « Bonjour Irchystem »', permis=[(k, 0)])
    i = L[k].index('Bonjour')
    e.op('debut')
    e.op('droite', i)
    e.op('suppr', len('Bonjour'))
    e.frappe('Salut')
    e.verif('« Bonjour » remplacé par « Salut » dans le texte', hs_strict=False)
    e.cle('s', True)
    e.m.modif = False
    e.attendre_message(re.compile('enregistr'), 400)
    e.cle('q', True)
    ok = e.fermee(240)
    e.ok('Ctrl+Q après Ctrl+S : l\'éditeur se ferme', ok, '')
    e.retour_terminal()
    e.sauvegarde_ok('BONJOUR.C sur la carte = le texte modifié', 'BONJOUR.C', e.m.octets())
    r = e.cmd('cc bonjour.c', max_images=6000, lignes=18)
    e.ok('« cc bonjour.c » : compile le fichier écrit par l\'éditeur', r.ok, 'écran : %s' % r.lignes[-4:])
    e.egal('...code de retour 0', e.code(), 0)
    t = e.fichier('BONJOUR.S')
    e.ok('...le .S produit contient « Salut Irchystem » (le texte de l\'éditeur est bien celui qui a été compilé)', t is not None and b'Salut Irchystem' in t, _court(t))
    e.taper_t('bonjour')                      # le programme attend la fermeture de sa fenêtre : le Terminal ne rend pas l'invite avant
    e.entree_t()
    pos = None
    for _ in range(40):
        e.banc.images(15)
        pos = E.trouver_texte(e.banc.ecran565(), 'Salut Irchystem')
        if pos:
            break
    e.ok('« bonjour » : le programme compilé ouvre sa fenêtre et montre « Salut Irchystem »', bool(pos), 'texte introuvable à l\'écran')
    e.echap(30)
    e.attendre_invite(300, 'bonjour')
    e.bloc_fsck('S87l2')
    return e


TAPE_C = r"""#include "irx.h"
int t[3] = { 5 | 2, 1 ^ 3, ~0 };
int main(void) {
    printf("%d %d %d\n", t[0], t[1], t[2] & 9);
    return 0;
}
"""


def S87p_tout_au_clavier(noyau):
    """S87p : un programme C entier tapé au clavier de l'IM-1, signes d'AltGr compris (rapport 05 §8, 0x0F01), puis enregistré, compilé et lancé."""
    e = EssaiE('S87p', noyau, api8=True, cc=True)
    e.boot_t()
    ouvre(e, 'TAPE.C', b'')
    retrait = 0                                        # rapport 35 §7 : Entrée garde le retrait, 4 de plus après « { », et « } » l'enlève : le banc ne le
    for i, ch in enumerate(TAPE_C):                    # tape pas, le modèle si
        if retrait:                                    # un espace du retrait : l'éditeur l'a déjà mis
            retrait -= 1
            continue
        if ch == '\n':
            e.op('entree')
            suite, avant = TAPE_C[i + 1:], TAPE_C[:i].rsplit('\n', 1)[-1]
            retrait = len(suite) - len(suite.lstrip(' '))
            garde = len(avant) - len(avant.lstrip(' '))       # ce que le modèle a gardé
            for _ in range(retrait - garde):
                e.m.taper(' ')
            for _ in range(garde - retrait):           # la ligne commence par « } » : il ôtera ce retrait
                e.m.retour()
        elif ch in BA.ALTGR:
            e.banc.touche(BA.ALTGR[ch], (0xE6,))
            e.m.taper(ch)
        else:
            e.frappe(ch)
    e.verif('le programme tapé, avec # [ ] { } | ^ ~ et \\, est à l\'écran', hs_strict=False)
    e.cle('s', True)
    e.m.modif = False
    e.attendre_message(re.compile('enregistr'), 400)
    e.cle('q', True)
    e.ok('Ctrl+Q : l\'éditeur se ferme', e.fermee(240), '')
    e.retour_terminal()
    e.sauvegarde_ok('TAPE.C sur la carte = le texte tapé', 'TAPE.C', e.m.octets())
    r = e.cmd('cc tape.c', max_images=6000, lignes=18)
    e.egal('« cc tape.c » : code de retour 0', e.code(), 0)
    r = e.cmd('tape', max_images=600)
    e.ok('« tape » écrit « 7 2 9 »', '7 2 9' in [x.strip() for x in r.lignes], 'écran : %s' % r.lignes[-4:])
    e.bloc_fsck('S87p')
    return e


# ======================================================================================================
#  S87m : deux éditeurs à la fois (§5)
# ======================================================================================================
def S87m_deux_editeurs(noyau):
    """S87m : deux éditeurs ouverts ensemble (un par place) : textes indépendants, la fenêtre de devant reçoit les touches, enregistrement de chacun, les deux places se libèrent."""
    A = octets_de(['alpha %02d' % i for i in range(1, 41)])
    B = octets_de(['beta %02d' % i for i in range(1, 11)])
    e = EssaiE('S87m', noyau, api8=True, fichiers=[('f', 'A.TXT', A), ('f', 'B.TXT', B)])
    e.boot_t()
    ma = ouvre(e, 'A.TXT', A)
    za = e.zone
    e.op('bas', 3)
    e.frappe('A')
    e.verif('éditeur 1 (A.TXT) : trois lignes plus bas, une frappe')
    e.ok('une place « EDIT.IRX » est prise', len(e.place_de('EDIT.IRX')) == 1, str(e.n_programmes()))
    e.activer_terminal()
    e.banc.images(4)
    mb = modele_de('B.TXT', B)
    e.ouvrir('B.TXT', mb)
    e.verif('éditeur 2 (B.TXT) : l\'écran de départ = le modèle de B.TXT (le texte de A n\'y est pas)', top=0, hs_strict=True)
    zb = e.zone
    e.ok('le deuxième éditeur ouvre sa propre fenêtre, ailleurs que la première', zb is not None and zb != za, 'zones %s et %s' % (za, zb))
    e.ok('deux places « EDIT.IRX » sont prises (un éditeur par place)', len(e.place_de('EDIT.IRX')) == 2, str(e.n_programmes()))
    e.op('bas', 2)
    e.frappe('B')
    e.verif('éditeur 2 : deux lignes plus bas, une frappe (les touches vont à la fenêtre de devant)')
    e.activer_zone(za, [zb])
    e.m = ma
    e.verif('éditeur 1 : sa fenêtre repasse devant ; son texte (« A » tapé) et son curseur n\'ont pas bougé', top=0)
    e.op('bas')
    e.frappe('1')
    e.verif('éditeur 1 : une ligne plus bas, une frappe')
    e.op('ctrl_k', 2)
    e.verif('éditeur 1 : Ctrl+K ×2 : deux lignes coupées')
    enregistre(e, 'éditeur 1 : Ctrl+S', 'A.TXT')
    e.activer_zone(zb, [za])
    e.m = mb
    e.verif('éditeur 2 : son texte n\'a pas changé (seulement son « B ») et il est toujours marqué modifié', top=0)
    e.ok('...B.TXT n\'est pas encore enregistré (seul A.TXT l\'est)', e.fichier('B.TXT') == B, _court(e.fichier('B.TXT')))
    e.op('ctrl_k')
    e.frappe('fin')
    e.verif('éditeur 2 : une ligne coupée, du texte tapé')
    enregistre(e, 'éditeur 2 : F2', 'B.TXT', touche='F2')
    e.ok('A.TXT est resté tel que l\'éditeur 1 l\'a enregistré', e.fichier('A.TXT') == ma.octets(), _court(e.fichier('A.TXT')))
    # fermer les deux
    e.cle('q', True)
    for _ in range(80):                               # l'éditeur 1 reste : on attend que sa place EDIT.IRX soit la seule (une fenêtre complète de moins ne se voit pas : l'autre passe devant)
        e.banc.images(3)
        if len(e.place_de('EDIT.IRX')) == 1:
            break
    e.ok('éditeur 2 : Ctrl+Q (enregistré) : sa fenêtre disparaît, sa place est libre', len(e.place_de('EDIT.IRX')) == 1, str(e.n_programmes()))
    e.banc.images(10)
    e.ok('...une seule place « EDIT.IRX » reste', len(e.place_de('EDIT.IRX')) == 1, str(e.n_programmes()))
    e.zone = None
    o = e.lire()
    e.ok('...l\'éditeur 1 est de nouveau entier à l\'écran, dans son état', o is not None, '')
    if o is not None:
        e.m = ma
        e.verif('éditeur 1 : l\'écran est celui de son modèle')
        e.cle('q', True)
        e.ok('éditeur 1 : Ctrl+Q : sa fenêtre disparaît', e.fermee(240), '')
    e.retour_terminal()
    e.banc.images(10)
    e.ok('les deux places sont libres', not e.place_de('EDIT.IRX'), str(e.n_programmes()))
    e.bloc_fsck('S87m')
    return e


# ======================================================================================================
#  S87n : lire_banque / ecrire_banque (§5.4, §8)
# ======================================================================================================
def suite_alea(graine, n):
    out, s = [], graine
    for _ in range(n):
        s = (s * 25173 + 13849) & 0xFFFF
        out.append(s)
    return out


def S87n_banques(noyau):
    """S87n : lire_banque / ecrire_banque (lib/banques.s) : 8 192 mots au hasard dans deux banques, aller et retour égaux, BANK0 remis ; contrôlé aussi dans la SDRAM de l'émulateur."""
    try:
        chemin = P8.compiler('BANQ8', open(os.path.join(P8.SRC, 'BANQ8.c')).read(), avec_lib=True)
    except P8.ErreurCompilation as ex:
        raise Bloque('BANQ8 ne compile pas (lib/banques.h livré par le lot 3A ?) : %s' % str(ex)[:300])
    e = S8.Essai8('S87n', noyau, demarre=('Banq=BANQ8.IRX',), progs=['BANQ8'])
    b = e.banc
    b.souris(0, 0, 0)
    b.images(1)
    try:
        b.demarrer(max_images=900)
    except TimeoutError as ex:
        raise Bloque('le noyau ne démarre pas : %s' % str(ex)[:200])
    fin = None
    for k in range(0, 3000, 4):
        m = [x for x in b.messages() if x[0] == 'BANQ8']
        fin = [x for x in m if x[1] == 'FIN']
        if fin:
            break
        b.images(4)
    m = [x for x in b.messages() if x[0] == 'BANQ8']
    e.ok('BANQ8 va jusqu\'au bout (« @BANQ8 FIN » sur l\'UART)', bool(fin), 'messages : %s' % m[-5:])
    if not fin:
        return e
    g = {x[1]: x[2:] for x in m}
    b0, b1, bk = int(g['DEBUT'][0]), int(g['DEBUT'][1]), int(g['DEBUT'][2])
    e.ok('banque(0) et banque(1) sont deux banques différentes, autres que celle des données', len({b0, b1, bk}) == 3 and min(b0, b1) >= 0, 'banques %d %d, données %d' % (b0, b1, bk))
    e.egal('8 192 mots au hasard écrits dans la banque 0 par blocs de 256 puis relus par lire_banque : aucun mot faux', int(g['R0'][0]), 0)
    e.egal('8 192 autres mots dans la banque 1 (écrite après la banque 0) : aucun mot faux', int(g['R1'][0]), 0)
    e.ok('un mot seul à l\'adresse 8191 : relu égal (0x1234), son voisin (8190) inchangé, un appel de 0 mot ne change rien',
         [int(x, 16) for x in g['EDGE']] == [0x1234, suite_alea(1234, 8192)[8190], suite_alea(1234, 8192)[0]], 'lu : %s ; attendu : %s' % (g['EDGE'], ['1234', '%04X' % suite_alea(1234, 8192)[8190], '%04X' % suite_alea(1234, 8192)[0]]))
    for n in range(1, 8):
        o = [x for x in m if x[1] == 'ODD' and x[2] == str(n)]
        e.ok('%d mot(s) à l\'adresse %d de la banque 1 : relus égaux, les mots d\'après intacts dans le tampon' % (n, 100 * n + 1), len(o) == 1 and o[0][3] == '0', '%s' % o)
    e.egal('un bloc de 2 048 mots en 3000 de la banque 0 : relu égal', int(g['BIG'][0]), 0)
    e.egal('BANK0 est remis à sa valeur après chacun des appels (aucun appel ne l\'a laissé changé)', int(g['B'][0]), 0)
    # la SDRAM : les mêmes suites, calculées en Python, sans passer par lire_banque
    sd = b.cpu
    s0, s1 = suite_alea(1234, 8192), suite_alea(777, 8192)
    s0[8191] = 0x1234
    big = suite_alea(4242, 2048)
    s0[3000:5048] = big
    for n in range(1, 8):
        s1[100 * n + 1:100 * n + 1 + n] = suite_alea(n * 100, n)
    r0 = [sd.sdram_get((b0 << 13) | i) for i in range(8192)]
    r1 = [sd.sdram_get((b1 << 13) | i) for i in range(8192)]
    mal0 = [i for i in range(8192) if r0[i] != s0[i]]
    mal1 = [i for i in range(8192) if r1[i] != s1[i]]
    e.ok('SDRAM de l\'émulateur : les 8 192 mots de la banque %d sont ceux de la suite (écrits au bon endroit par ecrire_banque)' % b0, not mal0, '%d mots faux, le premier au mot %s : %s attendu %s' % (len(mal0), mal0[:1], [hex(r0[i]) for i in mal0[:1]], [hex(s0[i]) for i in mal0[:1]]))
    e.ok('SDRAM de l\'émulateur : les 8 192 mots de la banque %d sont ceux de la suite (avec les écritures de 1 à 7 mots)' % b1, not mal1, '%d mots faux, le premier au mot %s : %s attendu %s' % (len(mal1), mal1[:1], [hex(r1[i]) for i in mal1[:1]], [hex(s1[i]) for i in mal1[:1]]))
    return e
# ======================================================================================================
#  S87o : la carte est pleine (§5.3)
# ======================================================================================================
def S87o_carte_pleine(noyau):
    """S87o : carte pleine : « erreur : carte pleine » dans la ligne d'état, le texte reste marqué modifié, l'ancien fichier reste intact (T22), la carte reste saine (fsck), l'enregistrement réussit une fois le texte assez court pour la place libre."""
    L = ['ligne %03d : de quoi remplir quelques secteurs de la carte' % i for i in range(1, 201)]
    octs = octets_de(L)
    e = EssaiE('S87o', noyau, spc=1, size_mb=8, fichiers=[('f', 'PL.TXT', octs), ('f', 'PLEIN.BIN', b'x' * 512)])
    img = e.img
    SD8._mt('mdel', '-i', img, '::PLEIN.BIN')
    libre = SD8.libre_mdir(img)
    tmp = os.path.join(SORTIE, 'plein8e.bin')
    with open(tmp, 'wb') as fh:
        fh.write(b'\x01' * max(0, libre - 1024))
    SD8._mt('mcopy', '-i', img, tmp, '::PLEIN.BIN')
    os.remove(tmp)
    libre2 = SD8.libre_mdir(img)
    e.banc = S8.B8.Banc8(img)                       # la carte refaite (avec PLEIN.BIN qui ne laisse que 1 Ko libre)
    e.note('carte pleine : %d octets libres avant PLEIN.BIN, %d après (clusters de 512 octets)' % (libre, libre2))
    e.boot_t()
    m = ouvre(e, 'PL.TXT', octs)
    e.op('ctrl_k', 32)
    e.op('ctrl_v', 3)
    e.verif('Ctrl+K ×32 puis Ctrl+V ×3 : le texte grossit de 64 lignes (264 lignes)', permis=[(m.l, 0), (m.l - 32, 0), (m.l - 32, m.c)])
    taille = len(m.octets())
    e.cle('s', True)
    msg = e.attendre_message(re.compile('erreur|enregistr'), 4000)
    if msg is None or not msg.startswith('erreur'):
        vus = []
        for _ in range(10):
            s0 = e.etat()
            vus.append(s0 and s0['brut'].strip())
            e.banc.images(120)
        e.note('MESURE : Ctrl+S sur la carte pleine : message %r ; la ligne d\'état au fil de 1200 images : %s' % (msg, sorted(set(x for x in vus if x))))
    e.ok('Ctrl+S sur une carte pleine (le texte fait %d octets, plus que l\'ancien fichier et la place libre) : la ligne d\'état dit « erreur : carte pleine »' % taille, msg == 'erreur : carte pleine', 'message lu : %r' % (msg or getattr(e, 'dernier_msg', None)))
    e.verif('...le texte reste marqué modifié (« * » dans le titre) et l\'écran est celui du modèle', msg='erreur : carte pleine')
    got = e.fichier('PL.TXT')
    e.ok('...choix T22 (phase 4) : l\'ancien PL.TXT est intact sur la carte, octet pour octet', got == octs, 'PL.TXT : %s' % ('absent' if got is None else '%d octets (ancien : %d)' % (len(got), len(octs))))
    fsck_mesure(e, 'S87o : après l\'échec de l\'enregistrement')
    # un texte assez court pour la place libre : le moniteur écrit la nouvelle version AVANT de libérer l'ancienne (T22 la garde
    # intacte), il faut donc qu'elle tienne dans les 2 clusters libres (1 Ko). Par lots de 32 : le presse-papiers n'en tient pas plus.
    e.op('ctrl_debut')
    for k in range(8):
        e.op('ctrl_k', 32)
        e.op('debut')
    e.verif('on coupe 256 lignes (Ctrl+K ×32, Début, huit fois) : il en reste 8, moins de 1 Ko (la place libre)', permis=[(0, 0)])
    e.cle('s', True)
    e.m.modif = False
    msg = e.attendre_message(re.compile('enregistr|erreur'), 4000)
    e.ok('Ctrl+S : cette fois l\'enregistrement réussit : « %s »' % message_fichier(e.m.n), msg == message_fichier(e.m.n), 'message lu : %r' % (msg or getattr(e, 'dernier_msg', None)))
    e.verif('...le titre n\'a plus de « * »')
    e.sauvegarde_ok('...PL.TXT = le texte du modèle', 'PL.TXT', e.m.octets())
    fsck_mesure(e, 'S87o : à la fin')
    ch = e.banc.carte_finale()
    libres, egales, fsi, sig = SD8.fat_info(ch)
    e.ok('S87o : à la fin : les deux FAT sont égales', egales, 'FAT 1 et FAT 2 diffèrent')
    bon, d = SD8.fsinfo_juste(ch)
    e.ok('S87o : à la fin : FSInfo vaut 0xFFFFFFFF ou le vrai nombre de clusters libres', bon, d)
    return e


class SimE(sim8e.Sim, EssaiE):
    """EssaiE sans émulateur (sim8e.py) : « --sim »."""
    def __init__(self, nom, noyau, fichiers=(), **kw):
        self.nom = nom
        self.res, self.notes = [], []
        self.t0 = time.time()
        self.m = self.zone = self.base = self.casse_nom = self.dernier = None
        self.vus = set()
        self.sim_init(fichiers)

    def fin(self):
        ok = sum(1 for r in self.res if r[0])
        print('   -> %s : %d/%d cas OK (simulation)' % (self.nom, ok, len(self.res)))
        return ok == len(self.res)


# ======================================================================================================
#  S87x : essai du banc lui-même contre le FAUX éditeur (--faux seulement) : touches, souris, FERMER
# ======================================================================================================
def S87x_banc_faux(noyau):
    """S87x (--faux) : le banc contre c/EDITFX.c : codes des touches (Ctrl+lettre, F2 F3 F5 F6 F10, Tab...), clic, FERMER du menu."""
    if not FAUX['oui']:
        raise Bloque('S87x ne s\'essaie qu\'avec --faux (il juge le banc, pas l\'éditeur)')
    e = EssaiE('S87x', noyau)
    e.boot_t()
    e.ouvrir('X', M.Ed('FX.C', ['int main() {', '\t   return 0;', '}']))
    e.verif('l\'écran du faux éditeur = son modèle (OCR, curseur, ligne d\'état, titre)', top=0)

    def k_uart():
        return [x for x in e.banc.messages() if x[0] == 'EDITFX' and len(x) > 1 and x[1] == 'K']
    essais = [('s', True), ('q', True), ('f', True), ('g', True), ('k', True), ('c', True), ('v', True), ('F2', False), ('F3', False), ('F5', False), ('F6', False), ('F10', False),
              ('TAB', False), ('ENTREE', False), ('RETOUR', False), ('SUPPR', False), ('ECHAP', False), ('PGBAS', False), ('PGHAUT', False), ('DEBUT', False), ('FIN', False), ('FIN', True), ('DEBUT', True), ('e', False)]
    attendu = {'s': 115, 'q': 113, 'f': 102, 'g': 103, 'k': 107, 'c': 99, 'v': 118, 'F2': 0x13B, 'F3': 0x13C, 'F5': 0x13E, 'F6': 0x13F, 'F10': 0x143, 'TAB': 9, 'ENTREE': 13, 'RETOUR': 8,
               'SUPPR': 0x14C, 'ECHAP': 27, 'PGBAS': 0x14E, 'PGHAUT': 0x14B, 'DEBUT': 0x14A, 'FIN': 0x14D, 'e': 101}
    for nom, ctrl in essais:
        n0 = len(k_uart())
        e.cle(nom, ctrl)
        e.banc.images(4)
        v = k_uart()[n0:]
        ok = len(v) == 1 and int(v[0][2]) == attendu[nom] and (bool(int(v[0][3]) & 0x11) == ctrl)
        e.ok('la touche %s%s arrive à l\'éditeur comme touche %d, mods avec Ctrl (bit 0 ou 4) = %s' % ('Ctrl+' if ctrl else '', nom, attendu[nom], ctrl), ok, 'événements : %s' % v)
    # la souris : un clic sur la case (ligne 1, colonne 6) (au milieu de la case)
    z = e.zone
    n0 = len([x for x in e.banc.messages() if x[0] == 'EDITFX' and x[1] == 'A'])
    e.clic(z[0] + M.X0 + 8 * 6 + 3, z[1] + M.Y0 + 16 * 1 + 8)
    e.vers(1270, 712)
    e.banc.images(8)
    a = [x for x in e.banc.messages() if x[0] == 'EDITFX' and x[1] == 'A'][n0:]
    e.ok('un clic au milieu de la case (6, 1) donne un APPUI en (x, y) = (4 + 8 × 6 + 3, 2 + 16 + 8) de la zone utile', len(a) == 1 and (int(a[0][2]), int(a[0][3])) == (4 + 48 + 3, 2 + 16 + 8), '%s' % a)
    e.m.poser(1, 6)
    e.verif('le curseur est à l\'écran sur la case cliquée (1, 6)', top=0)
    e.op('haut')
    e.verif('flèche haut : (0, 6)', top=0)
    # FERMER par le menu
    f0 = len([x for x in e.banc.messages() if x[0] == 'EDITFX' and x[1] == 'FERMER'])
    fermer_par_menu(e)
    e.banc.images(10)
    e.ok('FERMER du menu de la fenêtre : l\'éditeur reçoit FERMER et la fenêtre disparaît', len([x for x in e.banc.messages() if x[0] == 'EDITFX' and x[1] == 'FERMER']) == f0 + 1 and e.fermee(60), '')
    e.retour_terminal('le Terminal rend son invite après la fermeture')
    return e


# ======================================================================================================
SCENARIOS = [S87a_affichage, S87b_deplacements, S87c_edition, S87d_enregistrer, S87e_quitter, S87f_chercher, S87g_aller_ligne, S87h_presse_papiers, S87i_souris, S87j_ouvrir,
             S87k_gros_fichiers, S87l_compiler, S87l2_enchainement, S87p_tout_au_clavier, S87m_deux_editeurs, S87n_banques, S87o_carte_pleine]
SCENARIOS_FAUX = [S87x_banc_faux]
ECRITURES = set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=CFG['apps'])
    ap.add_argument('--faux', action='store_true', help='un faux éditeur (c/EDITFX.c) à la place d\'EDIT.IRX : essai du banc lui-même')
    ap.add_argument('--sim', action='store_true', help='un éditeur simulé en Python (sim8e.py) : essai des scénarios eux-mêmes, sans émulateur')
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join('%s : %s' % (f.__name__, (f.__doc__ or '').strip().split('\n')[0]) for f in SCENARIOS))
        return 0
    if a.sim:
        globals()['EssaiE'] = SimE
        choix = [f for f in SCENARIOS if not f.__name__.startswith(('S87l', 'S87n', 'S87o')) and (not a.noms or any(f.__name__.startswith(x) for x in a.noms))]
        return boucle(choix, a)
    if not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX (sh os/faire.sh) : %s absent' % a.noyau)
        return 2
    if not BA.CA.principal_verifie():
        return 2
    CFG['apps'] = os.path.abspath(a.apps)
    FAUX['oui'] = a.faux
    os.makedirs(SORTIE, exist_ok=True)
    if a.faux:
        print('NOTE : --faux : le « éditeur » essayé est c/EDITFX.c ; les cas qui jugent le contenu de l\'éditeur échouent, c\'est normal')
    elif not os.path.exists(os.path.join(CFG['apps'], 'EDIT.IRX')):
        print('EDIT.IRX absent de %s : l\'éditeur n\'est pas encore livré (lot 3A). Les scénarios qui l\'ouvrent sont BLOQUÉS ; S87n (lire_banque / ecrire_banque) ne le demande pas.' % CFG['apps'])
    try:
        T.compiler_essais()
    except Exception as ex:      # noqa: BLE001
        print('COMPILATION DES PROGRAMMES D\'ESSAI IMPOSSIBLE : %s' % ex)
        return 2
    choix = [f for f in SCENARIOS + (SCENARIOS_FAUX if a.faux else []) if not a.noms or any(f.__name__.startswith(x) for x in a.noms)]
    return boucle(choix, a)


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
        notes += ['[%s] %s' % (f.__name__, t) for t in e.notes]
        echecs += [(f.__name__, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
    os.makedirs(SORTIE, exist_ok=True)
    with open(os.path.join(SORTIE, 'notes8e.txt'), 'w') as fh:
        fh.write('\n'.join(notes) + '\n')
    with open(os.path.join(SORTIE, 'echecs8e.txt'), 'w') as fh:
        fh.write('\n'.join('[%s] %s' % x for x in echecs) + '\n')
    print('\n== bilan : %d / %d cas OK ; %d échecs ; %d scénarios bloqués ; %d notes (sortie/notes8e.txt, sortie/echecs8e.txt)' % (tot_ok, tot, len(echecs), len(bloques), len(notes)))
    for n, t in bloques:
        print('   BLOQUÉ [%s] %s' % (n, t[:200]))
    for banc, (k, n) in sorted(par_banc.items()):
        print('   %s : %d / %d' % (banc, k, n))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:400]))
    return 0 if not echecs and not bloques else 1


if __name__ == '__main__':
    sys.exit(main())
