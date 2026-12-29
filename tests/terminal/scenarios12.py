#!/usr/bin/env python3
"""scenarios12.py : les bancs S104 à S111 du rapport 13 (rapports/13_molette.md : la molette), écrits d'après le CONTRAT seul (13 §2, §3, §5 ; 01 §1 ; 05 §7, §8).
    S104 la cible : sous le pointeur, sans activer ; bords, cadre, titre, fond ; les champs de l'événement
    S105 quand la molette ne doit rien faire : menus, glisser, autre bureau, outil(), plein écran
    S106 la file : cumul, somme nulle, file presque pleine
    S107 SOU_Z : valeur de départ, débordement, ancienne carte E/S ; ordre avec le déplacement et les appuis ; version() ; les programmes d'avant
    S108 l'éditeur
    S109 Médias
    S110 le Terminal
    S111 Lune (zoom)

    python3 scenarios12.py [--noyau IRCHYS.IMX] [--apps DIR] [S104 | S108a ...]

Les événements sont lus sur l'UART (c/MOLETTE.c les écrit tous), les écrans par reconnaissance des caractères ; « rien n'est redessiné » se compte dans le journal
des commandes de la carte graphique émulée. La molette est un rapport USB de 4 octets : IM1.souris(0, 0, boutons, dz) ; « ancienne carte E/S » : des rapports de
3 octets (dz=None), SOU_Z ne bouge jamais."""
import argparse
import inspect
import os
import sys
import traceback

sys.dont_write_bytecode = True

import numpy as np

import scenarios8t as T
import scenarios8e as E8
import scenarios8 as S8
import scenarios9 as S9
import banc as BA
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '3d'))
import lune as LU

# ----- les types d'événements (rapport 05 §8, rapport 13 §2)
FERMER, IMAGE, BOUGE, APPUI, LACHE, TOUCHE, ACTIVE, INACTIVE, MOLETTE = range(1, 10)
PARC = (1270, 712)                  # le pointeur au repos : le fond, sans fenêtre
FOND_LIBRE = (640, 600)
# c/MOLETTE.c : « molette a 700 40 » : cadre (700, 40), zone utile en (705, 62), 300 x 200 ; « molette b 850 150 » : zone en (855, 172), devant « a » qu'elle couvre en partie
AX, AY, BX, BY = 705, 62, 855, 172
W, H = 300, 200
SEUL_A = (750, 100)                 # zone de a, hors de b
COMMUN = (900, 200)                 # zone de a ET de b
SEUL_B = (1100, 300)
HID_ECHAP, HID_MAJ, HID_CTRL = 0x29, 0xE1, 0xE0


class Molette:
    """Les gestes communs à tous les essais (à mélanger avec un essai du Terminal)."""
    faits = []

    def noter(self):
        Molette.faits.append(self)

    def cran(self, n, b=0, attente=4):
        """n crans (+ : vers l'avant), en rapports de 127 au plus, tous avant le prochain relevé du noyau ; boutons b tenus."""
        while n:
            k = max(-127, min(127, n))
            self.banc.cpu.souris(0, 0, b, k)
            n -= k
        self.banc.images(attente)

    def rouler(self, x, y, n, attente=10, parc=PARC):
        """Le pointeur en (x, y), n crans, puis le pointeur au repos (le déplacement seul ne fait rien aux programmes essayés ici)."""
        self.vers(x, y)
        self.banc.images(3)
        self.cran(n, attente=attente)
        if parc:
            self.vers(*parc)
            self.banc.images(4)

    def cmds(self):
        return len(self.banc.gfx.cmd_log)

    def rien_redessine(self, titre, x, y, n, images=30):
        """Pointeur immobile en (x, y) : au repos la carte ne reçoit aucune commande ; après n crans, toujours aucune."""
        self.vers(x, y)
        self.banc.images(30)
        a = self.cmds()
        self.banc.images(images)
        repos = self.cmds() - a
        self.cran(n, attente=images)
        apres = self.cmds() - a - repos
        self.ok(titre, repos == 0 and apres == 0, 'mots envoyés à la carte : %d au repos en %d images, %d après les crans' % (repos, images, apres))
        self.vers(*PARC)
        self.banc.images(4)


class EMol(Molette, E8.EssaiE):
    """Le Terminal, MOLETTE.IRX et des fenêtres d'essai."""

    def __init__(self, nom, noyau, fichiers=(), **kw):
        irx = os.path.join(T.P8.GEN, 'MOLETTE.IRX')
        super().__init__(nom, noyau, fichiers=[('f', 'MOLETTE.IRX', open(irx, 'rb').read())] + list(fichiers), **kw)
        self.noter()

    # ---- les lignes « @MOL nom mot ... »
    def marque(self):
        return len(self.banc.messages())

    def mol(self, nom, mot, depuis=0):
        return [x[3:] for x in self.banc.messages()[depuis:] if x[:3] == ['MOL', nom, mot]]

    def evts(self, nom, depuis=0, types=None):
        """[(type, f, x, y, boutons, touche, mods)] de la fenêtre `nom`."""
        v = [tuple(int(a) for a in x) for x in self.mol(nom, 'E', depuis) if len(x) == 7]
        return v if types is None else [t for t in v if t[0] in types]

    def molettes(self, depuis=0, noms='ab'):
        """{nom: [(x, y, boutons, touche, mods)]} des MOLETTE reçus ; les fenêtres sans MOLETTE sont absentes."""
        r = {n: [t[2:] for t in self.evts(n, depuis, (MOLETTE,))] for n in noms}
        return {n: v for n, v in r.items() if v}

    def attendre_mol(self, nom, mot, depuis=0, max_images=900):
        for _ in range(max_images // 3):
            if self.mol(nom, mot, depuis):
                return True
            self.banc.images(3)
        return bool(self.mol(nom, mot, depuis))

    def fen(self, nom, x, y):
        u = self.marque()
        self.activer_terminal()
        self.taper_t('molette %s %d %d &' % (nom, x, y))
        self.entree_t()
        if not self.attendre_mol(nom, 'OUVERT', u):
            self.ok('(préparation) « molette %s » ouvre sa fenêtre' % nom, False, str(self.lt()[0][-4:]))
            raise S8.Bloque('MOLETTE ne s\'ouvre pas')
        self.banc.images(12)
        self.vers(*PARC)
        self.banc.images(6)

    def num(self, nom):
        return int(self.mol(nom, 'OUVERT')[0][0])

    def lettre(self, c):
        h, maj = T.hid_car(c)
        self.banc.touche(h, (HID_MAJ,) if maj else ())


def pret(e):
    e.boot_t()
    return e


def deux(nom, noyau, **kw):
    """a derrière, b devant et active."""
    e = pret(EMol(nom, noyau, **kw))
    e.fen('a', 700, 40)
    e.fen('b', 850, 150)
    return e


def vise(e, titre, point, n, attendu):
    """n crans avec le pointeur en `point` : les MOLETTE reçus doivent être exactement `attendu`."""
    u = e.marque()
    e.rouler(*point, n)
    e.egal(titre, e.molettes(u), attendu)


# ====================================================================================================== S104
def S104a_sous_le_pointeur(noyau):
    """S104 : la molette va à la fenêtre sous le pointeur, même derrière ; elle ne l'active pas et ne la met pas devant ; les champs f, x, y, boutons, touche, mods."""
    e = deux('S104a', noyau)
    e.egal('version() = 0x0F03', '0x%04X' % (int(e.mol('a', 'VERSION')[0][0]) & 0xFFFF), '0x0F03')
    x, y = SEUL_A
    u = e.marque()
    e.rouler(x, y, 1)
    e.egal('1 cran vers l\'avant sur « a » (derrière, inactive) : un MOLETTE, touche = +1', e.molettes(u), {'a': [(x - AX, y - AY, 0, 1, 0)]})
    v = e.evts('a', u, (MOLETTE,))
    e.egal('...le champ f est le numéro de la fenêtre', [t[1] for t in v], [e.num('a')])
    e.ok('...ni ACTIVE ni INACTIVE : la fenêtre n\'est pas activée', not e.evts('a', u, (ACTIVE, INACTIVE)) and not e.evts('b', u, (ACTIVE, INACTIVE)),
         'a %s, b %s' % (e.evts('a', u), e.evts('b', u)))
    ecran = e.banc.ecran565()
    e.ok('...ni mise devant : dans la partie commune on voit toujours « b »', int(ecran[COMMUN[1], COMMUN[0]]) == 0x07E0, hex(int(ecran[COMMUN[1], COMMUN[0]])))
    u2 = e.marque()
    e.lettre('k')
    e.banc.images(6)
    e.ok('...le clavier est toujours à « b »', [t[5] for t in e.evts('b', u2, (TOUCHE,))] == [ord('k')] and not e.evts('a', u2, (TOUCHE,)), 'a %s, b %s' % (e.evts('a', u2), e.evts('b', u2)))
    vise(e, '1 cran vers soi : touche = -1', SEUL_A, -1, {'a': [(x - AX, y - AY, 0, -1, 0)]})
    vise(e, 'dans la partie commune : la fenêtre de devant seule', COMMUN, 2, {'b': [(COMMUN[0] - BX, COMMUN[1] - BY, 0, 2, 0)]})
    vise(e, 'sur « b » seule', SEUL_B, -3, {'b': [(SEUL_B[0] - BX, SEUL_B[1] - BY, 0, -3, 0)]})
    for nom, code in (('Maj', HID_MAJ), ('Ctrl', HID_CTRL)):
        e.banc.cpu.touche(code, True)
        e.banc.images(3)
        vise(e, '%s tenue : mods = 0' % nom, SEUL_A, 1, {'a': [(x - AX, y - AY, 0, 1, 0)]})
        e.banc.cpu.touche(code, False)
        e.banc.images(3)
    # un bouton tenu après un appui dans la zone : boutons le dit
    for b, nom in ((1, 'gauche'), (4, 'du milieu')):
        e.vers(*SEUL_B)
        e.banc.images(3)
        u = e.marque()
        e.banc.bouton(b)
        e.banc.images(4)
        e.cran(1, b=b, attente=8)
        e.egal('bouton %s tenu : boutons = %d' % (nom, b), e.molettes(u), {'b': [(SEUL_B[0] - BX, SEUL_B[1] - BY, b, 1, 0)]})
        e.banc.bouton(0)
        e.banc.images(4)
    return e


def S104b_bords(noyau):
    """S104 : les bords de la zone utile au pixel près ; titre, cadre, bouton du menu, fond : rien, et les crans perdus ne ressortent pas."""
    e = deux('S104b', noyau)
    for titre, p, xy in (('coin haut gauche de la zone (0, 0)', (AX, AY), (0, 0)), ('coin haut droit (299, 0)', (AX + W - 1, AY), (W - 1, 0)),
                         ('coin bas gauche (0, 199)', (AX, AY + H - 1), (0, H - 1))):
        vise(e, 'un cran au %s : reçu' % titre, p, 1, {'a': [(xy[0], xy[1], 0, 1, 0)]})
    vise(e, 'un cran au coin bas droit de « b » (299, 199) : reçu', (BX + W - 1, BY + H - 1), 1, {'b': [(W - 1, H - 1, 0, 1, 0)]})
    for titre, p in (('un pixel à gauche de la zone', (AX - 1, 100)), ('un pixel au-dessus', (750, AY - 1)), ('un pixel à droite (au-dessus de b)', (AX + W, 100)),
                     ('un pixel sous la zone (à gauche de b)', (750, AY + H)), ('la barre de titre', (800, AY - 11)), ('le bouton du menu', (714, 51)),
                     ('le cadre gauche', (701, 150)), ('le cadre du bas', (750, 265)), ('le fond', FOND_LIBRE), ('le coin de l\'écran', (1279, 0))):
        vise(e, 'un cran sur %s : rien' % titre, p, 5, {})
    u = e.marque()
    e.rouler(*SEUL_A, 1)
    e.egal('après tous ces crans perdus, un cran sur « a » donne touche = 1 : rien ne ressort', e.molettes(u), {'a': [(SEUL_A[0] - AX, SEUL_A[1] - AY, 0, 1, 0)]})
    # le titre et le cadre de « b » posés sur la zone de « a » cachent « a »
    vise(e, 'sur le titre de « b », au-dessus de la zone de « a » : rien (ni à « a »)', (900, BY - 11), 1, {})
    vise(e, 'sur le cadre gauche de « b », au-dessus de la zone de « a » : rien', (BX - 3, 200), 1, {})
    return e


# ====================================================================================================== S105
def apres_un(e, titre):
    u = e.marque()
    e.rouler(*SEUL_A, 1)
    e.egal('%s : un cran ensuite donne touche = 1 (les crans perdus ne ressortent pas)' % titre, e.molettes(u), {'a': [(SEUL_A[0] - AX, SEUL_A[1] - AY, 0, 1, 0)]})


def S105a_menus(noyau):
    """S105 : menu du fond ouvert, menu d'une fenêtre ouvert : la molette ne fait rien."""
    e = deux('S105a', noyau)
    e.vers(100, 500)
    e.banc.images(2)
    avant = e.banc.ecran565().copy()
    e.banc.clic(2)
    e.banc.images(8)
    e.ok('(préparation) le menu du fond est ouvert', int((e.banc.ecran565() != avant).sum()) > 2000, '')
    vise_menu = [('sur la zone de « a »', SEUL_A), ('sur la zone de « b »', SEUL_B)]
    for quoi, p in vise_menu:
        u = e.marque()
        e.rouler(*p, 3, parc=None)
        e.egal('menu du fond ouvert, pointeur %s : rien' % quoi, e.molettes(u), {})
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    apres_un(e, 'menu du fond')
    e.vers(714, 51)
    e.banc.images(3)
    e.banc.clic(1)
    e.banc.images(8)
    e.ok('(préparation) le menu de la fenêtre « a » est ouvert', bool(e.dans_menu_fenetre()), '')
    u = e.marque()
    e.rouler(980, 240 - 100, 3, parc=None)                        # zone de « a » (passée devant), loin du menu
    e.egal('menu d\'une fenêtre ouvert, pointeur sur la zone de cette fenêtre : rien', e.molettes(u), {})
    u = e.marque()
    e.rouler(*SEUL_B, 3, parc=None)
    e.egal('menu d\'une fenêtre ouvert, pointeur sur une autre fenêtre : rien', e.molettes(u), {})
    e.banc.touche(HID_ECHAP)
    e.banc.images(8)
    apres_un(e, 'menu de fenêtre')
    return e


def dans_menu_fenetre(self):
    import ecran as E
    z = self.banc.ecran565()[40:200, 700:1010]
    return E.trouver_texte(z, 'Fermer')


EMol.dans_menu_fenetre = dans_menu_fenetre


def S105b_glisser(noyau):
    """S105 : pendant qu'on fait glisser une fenêtre par sa barre : rien, à personne ; les crans ne ressortent pas."""
    e = deux('S105b', noyau)
    u = e.marque()
    e.vers(800, AY - 11)
    e.banc.images(3)
    e.banc.bouton(1)
    e.banc.images(4)
    e.cran(2, b=1, attente=8)
    e.egal('titre tenu, sans bouger : rien', e.molettes(u), {})
    e.vers(900, 350, b=1)
    e.banc.images(4)
    e.cran(-4, b=1, attente=8)
    e.egal('pendant le glisser : rien', e.molettes(u), {})
    e.banc.cpu.souris(-100, -100, 1, 3)                           # un déplacement et des crans dans le même rapport, le bouton toujours tenu
    e.p = (800, 250)
    e.banc.images(8)
    e.egal('déplacement et crans dans le même rapport, pendant le glisser : rien', e.molettes(u), {})
    e.vers(800, AY - 11, b=1)                                     # la fenêtre revient à sa place
    e.banc.images(4)
    e.banc.bouton(0)
    e.banc.images(8)
    e.vers(*PARC)
    e.banc.images(4)
    e.egal('après avoir lâché : toujours rien', e.molettes(u), {})
    apres_un(e, 'glisser')
    return e


def S105c_bureau(noyau):
    """S105 : la fenêtre d'un autre bureau n'est pas sous le pointeur."""
    e = deux('S105c', noyau)
    u = e.marque()
    e.lettre('b')                                                 # « b » est active : elle part sur le bureau 1
    e.ok('(préparation) on passe sur le bureau 1', e.attendre_mol('b', 'PARTI', u, 90), '')
    e.banc.images(10)
    for p in (SEUL_A, SEUL_B):
        e.rouler(*p, 2, parc=None)
    e.vers(*PARC)
    e.ok('(préparation) le banc a fini avant le retour', not e.mol('b', 'REVENU', u), '')
    e.ok('(préparation) retour au bureau 0', e.attendre_mol('b', 'REVENU', u, 400), '')
    e.banc.images(10)
    e.egal('sur un autre bureau : aucun MOLETTE, ni maintenant ni au retour', e.molettes(u), {})
    apres_un(e, 'autre bureau')
    return e


def S105d_outil(noyau):
    """S105 : des crans pendant outil() ne produisent rien au retour (SOU_Z est relu sans événement)."""
    e = deux('S105d', noyau, cc=True)
    e.rouler(*SEUL_B, 1)
    e.vers(*SEUL_A)
    e.banc.images(6)
    u = e.marque()
    e.lettre('o')
    e.ok('(préparation) outil() commence', e.attendre_mol('b', 'OUTIL-DEBUT', u, 90), '')
    envoyes = 0
    for _ in range(10):
        if e.mol('b', 'OUTIL', u):
            break
        e.cran(3, attente=3)
        if not e.mol('b', 'OUTIL', u):
            envoyes += 3
    e.ok('(préparation) des crans sont arrivés pendant outil()', envoyes >= 6, '%d' % envoyes)
    e.ok('(préparation) outil() finit', e.attendre_mol('b', 'OUTIL', u, 4000), '')
    e.note('outil() a rendu %s ; %d crans envoyés pendant' % (e.mol('b', 'OUTIL', u), envoyes))
    e.banc.images(60)
    e.egal('au retour d\'outil() : aucun MOLETTE', e.molettes(u), {})
    u = e.marque()
    e.cran(1, attente=8)
    e.egal('...puis un cran donne touche = 1', e.molettes(u), {'a': [(SEUL_A[0] - AX, SEUL_A[1] - AY, 0, 1, 0)]})
    return e


def S105e_plein(noyau):
    """S105 : des crans pendant un plein écran (« gif femme.ima » au Terminal) ne produisent rien au retour du bureau."""
    ima = open(S9.FEMME, 'rb').read()
    gif = open(os.path.join(S9.MEDIAS[0], 'GIF.IMX'), 'rb').read()
    e = deux('S105e', noyau, fichiers=[('f', 'FEMME.IMA', ima), ('f', 'GIF.IMX', gif)])
    e.activer_terminal()
    e.vers(*SEUL_A)                                               # sur « a » pendant que le clavier est au Terminal
    e.banc.images(6)
    u = e.marque()
    e.taper_t('gif femme.ima')
    e.entree_t()
    for _ in range(300):
        e.banc.images(2)
        if e.banc.etat_affichage()['disp'] & 3 == 0:
            break
    e.ok('(préparation) le GIF a l\'écran', e.banc.etat_affichage()['disp'] & 3 == 0, str(e.banc.etat_affichage()))
    e.banc.images(40)
    for _ in range(4):
        e.cran(-5, attente=8)
    e.banc.touche(0x2C)                                          # Espace : le GIF s'arrête
    for _ in range(300):
        e.banc.images(2)
        if e.banc.etat_affichage()['disp'] & 3 == 1:
            break
    e.ok('(préparation) le bureau revient', e.banc.etat_affichage()['disp'] & 3 == 1, str(e.banc.etat_affichage()))
    e.banc.images(60)
    e.egal('au retour du plein écran : aucun MOLETTE', e.molettes(u), {})
    u = e.marque()
    e.cran(1, attente=8)
    e.egal('...puis un cran donne touche = 1', e.molettes(u), {'a': [(SEUL_A[0] - AX, SEUL_A[1] - AY, 0, 1, 0)]})
    return e


# ====================================================================================================== S106
def sourd(e, point=SEUL_B):
    """« b » (active) fait la sourde oreille ; le pointeur est posé en `point` AVANT (son BOUGE est lu avant le silence)."""
    e.vers(*point)
    e.banc.images(6)
    u = e.marque()
    e.lettre('D')
    if not e.attendre_mol('b', 'SOURD', u, 60):
        raise S8.Bloque('« b » ne se tait pas')
    e.banc.images(4)
    return e.marque()


def entend(e, u):
    """Attend la fin du silence ; rend les événements de « b » lus après."""
    if not e.ok('(préparation) rien n\'est lu pendant le silence', not e.evts('b', u), str(e.evts('b', u))):
        raise S8.Bloque('le silence est fini trop tôt')
    e.attendre_mol('b', 'ENTEND', u, 900)
    e.banc.images(20)
    return e.evts('b', u)


def S106a_cumul(noyau):
    """S106 : les crans d'un MOLETTE en attente s'ajoutent ; une somme nulle l'enlève ; un événement entre deux les sépare."""
    e = deux('S106a', noyau)
    x, y = SEUL_B[0] - BX, SEUL_B[1] - BY
    u = sourd(e)
    for n in (1, 1, 1, 2):
        e.cran(n, attente=5)
    v = entend(e, u)
    e.egal('programme en retard, +1 +1 +1 +2 : un seul MOLETTE de 5', [t for t in v if t[0] == MOLETTE], [(MOLETTE, e.num('b'), x, y, 0, 5, 0)])
    u = sourd(e)
    e.cran(2, attente=6)
    e.cran(-5, attente=6)
    v = entend(e, u)
    e.egal('+2 puis -5 : un seul MOLETTE de -3', [t[5] for t in v if t[0] == MOLETTE], [-3])
    u = sourd(e)
    e.cran(2, attente=6)
    e.cran(-2, attente=6)
    v = entend(e, u)
    e.egal('+2 puis -2 : somme nulle, l\'événement est retiré', v, [])
    u = sourd(e)
    e.cran(2, attente=6)
    e.cran(-2, attente=6)
    e.cran(3, attente=6)
    v = entend(e, u)
    e.egal('+2 -2 +3 : un MOLETTE de 3', [(t[0], t[5]) for t in v], [(MOLETTE, 3)])
    u = sourd(e)
    e.banc.cpu.souris(0, 0, 0, 4)
    e.banc.cpu.souris(0, 0, 0, -4)
    e.banc.images(8)
    v = entend(e, u)
    e.egal('+4 -4 dans le même relevé : jamais de MOLETTE à 0', v, [])
    u = sourd(e)
    for _ in range(3):
        e.banc.cpu.souris(0, 0, 0, 127)
    e.banc.images(8)
    e.cran(127, attente=8)
    v = entend(e, u)
    e.egal('4 rapports de +127 : touche = 508 (la différence de SOU_Z est sur 16 bits)', [(t[0], t[5]) for t in v], [(MOLETTE, 508)])
    u = sourd(e)
    e.cran(1, attente=6)
    e.lettre('z')
    e.banc.images(4)
    e.cran(1, attente=6)
    v = entend(e, u)
    e.egal('+1, une touche, +1 : deux MOLETTE, dans l\'ordre', [(t[0], t[5]) for t in v], [(MOLETTE, 1), (TOUCHE, ord('z')), (MOLETTE, 1)])
    return e


def S106b_file_pleine(noyau):
    """S106 : un MOLETTE neuf n'est ajouté que s'il reste au moins 17 places ; le cumul, lui, ne demande pas de place et remplace les coordonnées."""
    e = deux('S106b', noyau)
    num = e.num('b')
    x, y = SEUL_B[0] - BX, SEUL_B[1] - BY
    for n, ajoute in ((15, True), (16, False), (31, False), (32, False)):
        u = sourd(e)
        for _ in range(n):
            e.lettre('z')
        e.cran(1, attente=8)
        v = entend(e, u)
        e.ok('(préparation) %d touches en attente' % n, [t[0] for t in v[:n]] == [TOUCHE] * n, '%d événements : %s' % (len(v), [t[0] for t in v]))
        e.egal('%d places libres : le MOLETTE est %s' % (32 - n, 'ajouté' if ajoute else 'jeté'), [(t[0], t[5]) for t in v[n:]], [(MOLETTE, 1)] if ajoute else [])
    u = sourd(e)
    for _ in range(15):
        e.lettre('z')
    e.cran(1, attente=8)
    e.cran(1, attente=8)                                          # 16 places libres : il faut cumuler sans en demander
    e.vers(SEUL_B[0] + 40, SEUL_B[1] + 20)                        # BOUGE neuf jeté (16 places) : le MOLETTE reste le dernier
    e.banc.images(4)
    e.cran(1, attente=8)
    v = entend(e, u)
    e.egal('file à 16 places libres : les crans s\'ajoutent au MOLETTE déjà là et les coordonnées sont remplacées',
           v[15:], [(MOLETTE, num, x + 40, y + 20, 0, 3, 0)])
    vise(e, 'ensuite tout remarche', SEUL_A, 1, {'a': [(SEUL_A[0] - AX, SEUL_A[1] - AY, 0, 1, 0)]})
    return e


# ====================================================================================================== S107
def S107a_sou_z(noyau):
    """S107 : SOU_Z non nul au départ : rien ; le débordement de SOU_Z (0xFFFF <-> 0) ne change pas le signe ni le nombre."""
    e = EMol('S107a', noyau)
    e.banc.cpu.sou_z = 0xFFFE                                     # le compteur d'une souris qui a déjà beaucoup tourné avant « RUN IRCHYS.IMX »
    pret(e)
    e.fen('b', 850, 150)
    x, y = SEUL_B[0] - BX, SEUL_B[1] - BY
    e.ok('SOU_Z = 0xFFFE au départ : aucun MOLETTE', not e.molettes(), str(e.molettes()))
    for n, apres in ((3, 1), (-3, 0xFFFE), (1, 0xFFFF), (1, 0), (-1, 0xFFFF), (100, 99), (-127, 0xFFE4)):
        u = e.marque()
        e.rouler(*SEUL_B, n)
        e.egal('%+d crans, SOU_Z passe à 0x%04X : touche = %+d' % (n, apres, n), e.molettes(u), {'b': [(x, y, 0, n, 0)]})
        e.ok('(préparation) SOU_Z vaut bien 0x%04X' % apres, e.banc.cpu.sou_z == apres, hex(e.banc.cpu.sou_z))
    return e


def S107b_ordre(noyau):
    """S107 : un déplacement et des crans dans le même relevé : la molette vise la fenêtre sous la NOUVELLE position ; l'appui du même relevé passe avant."""
    e = deux('S107b', noyau)

    def saut(de, vers_, dz, b=0):
        e.vers(*de)
        e.banc.images(6)
        u = e.marque()
        e.banc.cpu.souris(vers_[0] - de[0], vers_[1] - de[1], b, dz)
        e.p = vers_
        e.banc.images(10)
        return u
    pa, pb = (850, 100), (1050, 300)
    u = saut((900, 180), pa, 2)
    e.egal('de « b » à « a » dans le rapport des crans : « a » les reçoit, à ses coordonnées', e.molettes(u), {'a': [(pa[0] - AX, pa[1] - AY, 0, 2, 0)]})
    e.ok('...après le BOUGE du même relevé', [t[0] for t in e.evts('a', u)] == [BOUGE, MOLETTE], str(e.evts('a', u)))
    u = saut((1050, 420), pb, -2)
    e.egal('du fond à « b » : « b » les reçoit', e.molettes(u), {'b': [(pb[0] - BX, pb[1] - BY, 0, -2, 0)]})
    u = saut(pb, (1050, 420), 2)
    e.egal('de « b » au fond : personne', e.molettes(u), {})
    u = saut((850, 100), (850, 30), 2)
    e.egal('de « a » à un point hors de toute zone : personne', e.molettes(u), {})
    e.vers(*SEUL_B)
    e.banc.images(6)
    u = e.marque()
    q = (SEUL_B[0] - 30, SEUL_B[1] - 10)
    e.banc.cpu.souris(-30, -10, 1, 1)
    e.p = q
    e.banc.images(10)
    v = e.evts('b', u)
    e.ok('appui, déplacement et cran dans le même rapport : APPUI, puis le déplacement, puis le MOLETTE',
         [t[0] for t in v] == [APPUI, BOUGE, MOLETTE] and v[-1][2:6] == (q[0] - BX, q[1] - BY, 1, 1), str(v))
    e.banc.bouton(0)
    e.banc.images(6)
    return e


def S107c_ancienne_carte(noyau):
    """S107 : l'ancienne carte E/S (SOU_Z reste à 0) : des rapports de 3 octets, des mouvements, des clics : aucun MOLETTE, le reste comme avant."""
    e = deux('S107c', noyau)
    u = e.marque()
    z0 = e.banc.cpu.sou_z
    for p in (SEUL_A, COMMUN, SEUL_B, FOND_LIBRE, SEUL_B):
        e.vers(*p)
        e.banc.images(6)
    e.banc.clic(1)
    e.banc.images(30)
    e.ok('(préparation) SOU_Z n\'a pas bougé et vaut 0', z0 == 0 and e.banc.cpu.sou_z == 0, hex(e.banc.cpu.sou_z))
    e.egal('aucun MOLETTE', e.molettes(u), {})
    types = [t[0] for t in e.evts('b', u)]
    e.ok('BOUGE, APPUI et LACHE arrivent comme avant', BOUGE in types and APPUI in types and LACHE in types, str(types))
    e.activer_terminal()
    e.egal('le Terminal répond', e.cmd('echo ici').sortie, ['ici'])
    return e


def S107d_programmes_d_avant(noyau):
    """S107 : un programme d'avant ignore le type 9 : Vague, Horloge, Compteur, Bureaux et Echo continuent."""
    e = pret(EMol('S107d', noyau))
    for p in ('vague', 'horloge', 'compteur'):
        e.activer_terminal()
        e.taper_t(p + ' &')
        e.entree_t()
        e.banc.images(40)
    e.activer_terminal()
    avant = e.cmd('ps').sortie
    e.ok('(préparation) trois programmes de plus', len([l for l in avant if '.IRX' in l]) == 4, str(avant))
    for x in range(75, 700, 90):
        for y in (90, 200, 330):
            e.vers(x, y)
            e.cran(1 if (x + y) & 2 else -2, attente=4)
    e.vers(*PARC)
    e.activer_terminal()
    apres = e.cmd('ps').sortie
    e.egal('les mêmes programmes tournent encore', [l.split()[:2] for l in apres if '.IRX' in l], [l.split()[:2] for l in avant if '.IRX' in l])
    e.ok('aucun message d\'erreur du noyau sur l\'UART', 'file pleine' not in e.banc.uart() and 'garde la main' not in e.banc.uart(), e.banc.uart()[-300:])
    return e


# ====================================================================================================== S108 : l'éditeur
def lignes_num(n):
    return ['L%03d %s' % (i + 1, 'abcdefghij'[i % 10] * 8) for i in range(n)]


class EEd(Molette, E8.EssaiE):
    def __init__(self, nom, noyau, fichiers):
        super().__init__(nom, noyau, fichiers=fichiers)
        self.noter()

    def point(self):
        """Un point au milieu du texte de l'éditeur."""
        return (self.zone[0] + 400, self.zone[1] + 200)

    def roule(self, n):
        self.rouler(*self.point(), n)

    def vue(self, titre, L, top, cur, hs=0, etoile=False, attente=30):
        """L'écran : les 30 lignes depuis `top` (colonnes depuis hs), le curseur (ligne, colonne) dessiné seulement s'il est dans la vue, la ligne d'état qui le dit."""
        veut = [(L[top + i][hs:hs + 80] if top + i < len(L) else '').rstrip() for i in range(30)]
        curs = [(cur[0] - top, cur[1] - hs)] if top <= cur[0] < top + 30 and hs <= cur[1] < hs + 80 else []
        det = 'pas d\'éditeur à l\'écran'
        for _ in range(attente // 3 + 1):
            o = self.lire()
            if o is not None:
                et = o['etat']
                if o['lignes'] != veut:
                    i = next(i for i in range(30) if o['lignes'][i] != veut[i])
                    det = 'ligne d\'écran %d : attendu %r, lu %r (1re ligne lue : %r)' % (i, veut[i][:30], o['lignes'][i][:30], o['lignes'][0][:30])
                elif o['curseurs'] != curs:
                    det = 'curseurs : attendu %s, lu %s' % (curs, o['curseurs'])
                elif (et['ligne'], et['total'], et['col']) != (cur[0] + 1, len(L), cur[1] + 1):
                    det = 'ligne d\'état %r : attendu « ligne %d/%d col %d »' % (et['brut'], cur[0] + 1, len(L), cur[1] + 1)
                elif o['anom']:
                    det = 'cases illisibles %s' % o['anom'][:3]
                else:
                    det = ''
                    break
            self.banc.images(3)
        if not det and etoile is not None:
            import ecran as E
            fx, fy = self.zone[0] - 5, self.zone[1] - 22
            barre = self.banc.ecran565()[fy + 3:fy + 19, fx:fx + 660]
            nom = o['etat']['nom']

            def dans_titre(t):
                return any(E.trouver_texte(barre, c, gras=g) for c in (t, t.upper(), t.lower()) for g in (True, False))
            vu = bool(dans_titre(nom + ' *'))
            if not vu and not dans_titre(nom):
                det = 'titre : « %s » introuvable dans la barre' % nom
            if not det and vu != etoile:
                det = 'titre : « * » %s' % ('présent' if vu else 'absent')
        self.ok(titre, not det, det)
        return not det

    def texte_ecran(self):
        o = self.lire()
        return None if o is None else (o['lignes'], o['curseurs'], o['etat']['brut'])


def editeur(nom, noyau, L, fichier='N.TXT', autres=()):
    e = EEd(nom, noyau, [('f', fichier, ('\n'.join(L) + '\n').encode('latin-1'))] + list(autres))
    pret(e)
    e.ouvrir(fichier)
    e.vers(*PARC)
    e.banc.images(10)
    e.lire()
    return e


def S108a_bornes(noyau):
    """S108 : la vue bouge de 3 lignes par cran, bornée entre la première ligne et la dernière page ; le curseur ne bouge pas ; rien redessiné au bord ; rien de modifié."""
    L = lignes_num(200)
    e = editeur('S108a', noyau, L)
    e.vue('(préparation) à l\'ouverture', L, 0, (0, 0))
    e.rien_redessine('en haut, vers l\'avant : rien n\'est redessiné', *e.point(), 1)
    e.roule(-1)
    e.vue('1 cran vers soi : la vue descend de 3 lignes ; le curseur, sorti de la vue, n\'est pas dessiné', L, 3, (0, 0))
    e.roule(1)
    e.vue('1 cran vers l\'avant : retour en haut, le curseur reparaît à sa place', L, 0, (0, 0))
    e.roule(-2)
    e.vue('2 crans d\'un coup : 6 lignes', L, 6, (0, 0))
    e.roule(-10)
    e.vue('10 crans de plus : 36', L, 36, (0, 0))
    e.roule(-127)
    e.vue('127 crans vers soi : la dernière page (lignes 171 à 200), pas plus loin', L, 170, (0, 0))
    e.rien_redessine('en bas, vers soi : rien n\'est redessiné', *e.point(), -3)
    e.roule(1)
    e.vue('depuis le bas, 1 cran vers l\'avant remonte de 3 (les crans au-delà du bord sont perdus)', L, 167, (0, 0))
    e.roule(127)
    e.vue('127 crans vers l\'avant : la première ligne', L, 0, (0, 0))
    e.cle('q', True)
    e.ok('la molette ne rend pas le texte « modifié » : Ctrl+Q ferme sans question', e.fermee(200), str(e.texte_ecran()))
    return e


def S108b_courts(noyau):
    """S108 : un texte de 10 lignes ou de 30 ne défile pas ; un texte de 31 défile d'une ligne."""
    L10, L30, L31 = lignes_num(10), lignes_num(30), lignes_num(31)
    e = editeur('S108b', noyau, L10, autres=[('f', 'T.TXT', ('\n'.join(L30) + '\n').encode()), ('f', 'U.TXT', ('\n'.join(L31) + '\n').encode())])
    for L, nom in ((L10, None), (L30, 'T.TXT'), (L31, 'U.TXT')):
        if nom:
            e.cle('q', True)
            e.fermee(200)
            e.retour_terminal()
            e.ouvrir(nom)
            e.vers(*PARC)
            e.banc.images(10)
            e.lire()
        if len(L) <= 30:
            e.rien_redessine('%d lignes : vers soi, rien n\'est redessiné' % len(L), *e.point(), -5)
            e.vue('%d lignes : la vue ne bouge pas' % len(L), L, 0, (0, 0))
        else:
            e.roule(-5)
            e.vue('31 lignes : la vue descend d\'une ligne, pas de 15', L, 1, (0, 0))
    return e


def S108c_touche_et_clic(noyau):
    """S108 : curseur hors de la vue, puis une touche (la vue revient sur lui, puis la touche agit), puis un clic (dans la vue affichée, sans saut)."""
    L = lignes_num(200)
    e = editeur('S108c', noyau, L)
    for _ in range(9):
        e.cle('BAS')
    for _ in range(3):
        e.cle('DROITE')
    e.vue('(préparation) curseur ligne 10, colonne 4', L, 0, (9, 3))
    e.roule(-1)
    e.vue('curseur encore dans la vue : dessiné 3 rangées plus haut', L, 3, (9, 3))
    e.roule(-19)
    e.vue('curseur au-dessus de la vue : pas dessiné, la ligne d\'état ne change pas', L, 60, (9, 3))
    e.cle('DROITE')
    e.banc.images(10)
    o = e.lire()
    top = int(o['lignes'][0][1:4]) - 1 if o and o['lignes'][0][:1] == 'L' else -1
    e.ok('→ : la vue revient sur le curseur', 0 <= top <= 9 < top + 30, 'première ligne : %r' % (o and o['lignes'][0]))
    e.vue('...puis la flèche agit : colonne 5', L, max(top, 0), (9, 4))
    e.roule(-30)
    e.cle('Z')
    L2 = L[:9] + [L[9][:4] + 'Z' + L[9][4:]] + L[10:]
    e.banc.images(10)
    o = e.lire()
    top = int(o['lignes'][0][1:4]) - 1 if o and o['lignes'][0][:1] == 'L' else -1
    e.ok('un caractère tapé : la vue revient sur le curseur', 0 <= top <= 9 < top + 30, 'première ligne : %r' % (o and o['lignes'][0]))
    e.vue('...et le caractère est écrit au curseur, pas dans la vue d\'avant', L2, max(top, 0), (9, 5), etoile=True)
    e.cle('HAUT')
    e.banc.images(10)
    o = e.lire()
    top = int(o['lignes'][0][1:4]) - 1 if o and o['lignes'][0][:1] == 'L' else -1
    e.ok('la vue suit de nouveau le curseur', 0 <= top <= 8 < top + 30, 'première ligne : %r' % (o and o['lignes'][0]))
    e.vue('...ligne 9, colonne 6', L2, max(top, 0), (8, 5), etoile=True)
    # le curseur sous la vue
    e.cle('FIN', True)
    e.banc.images(10)
    fin = (199, len(L2[199]))
    e.vue('(préparation) Ctrl+Fin', L2, 170, fin, etoile=True)
    e.roule(127)
    e.vue('curseur sous la vue : pas dessiné', L2, 0, fin, etoile=True)
    e.cle('DEBUT')
    e.banc.images(10)
    e.vue('Début : la vue revient sur la ligne du curseur (la dernière page), puis la touche agit', L2, 170, (199, 0), etoile=True)
    # un clic
    e.roule(36)
    e.vue('(préparation) la vue en ligne 63', L2, 62, (199, 0), etoile=True)
    e.vers(e.zone[0] + 4 + 8 * 3 + 3, e.zone[1] + 2 + 16 * 5 + 7)
    e.banc.images(3)
    e.banc.clic(1)
    e.banc.images(10)
    e.vers(*PARC)
    e.banc.images(6)
    e.vue('un clic place le curseur dans la vue affichée (ligne 68, colonne 4), sans saut', L2, 62, (67, 3), etoile=True)
    e.cle('Y')
    L3 = L2[:67] + [L2[67][:3] + 'Y' + L2[67][3:]] + L2[68:]
    e.banc.images(8)
    e.vue('...et on tape à cet endroit, la vue ne bouge pas', L3, 62, (67, 4), etoile=True)
    return e


def S108d_question(noyau):
    """S108 : pendant une question ou une saisie dans la barre d'état (Ctrl+Q, Ctrl+F, Ctrl+G), la molette est sans effet ; après, elle remarche."""
    L = lignes_num(200)
    e = editeur('S108d', noyau, L)
    e.cle('Z')
    L2 = ['Z' + L[0]] + L[1:]
    e.vue('(préparation) le texte est modifié', L2, 0, (0, 1), etoile=True)
    for nom, k in (('la question de Ctrl+Q', 'q'), ('la recherche Ctrl+F', 'f'), ('Ctrl+G', 'g')):
        e.cle(k, True)
        e.banc.images(20)
        avant = e.texte_ecran()
        e.ok('(préparation) %s est ouverte' % nom, avant is not None and (E8.QUESTION in avant[2] or k != 'q'), str(avant and avant[2]))
        e.rien_redessine('pendant %s : vers soi, rien n\'est redessiné' % nom, *e.point(), -4)
        apres = e.texte_ecran()
        e.ok('pendant %s : l\'écran de l\'éditeur ne change pas' % nom, apres == avant, 'avant %r, après %r' % (avant and avant[0][0], apres and apres[0][0]))
        e.cle('ECHAP')
        e.banc.images(10)
        e.vue('après Échap : la vue n\'a pas bougé (les crans ne ressortent pas)', L2, 0, (0, 1), etoile=True)
    e.roule(-2)
    e.vue('ensuite la molette remarche', L2, 6, (0, 1), etoile=True)
    return e


def S108e_inactif_colonnes(noyau):
    """S108 : la molette sur un éditeur qui n'a pas le clavier le fait défiler sans l'activer ; le décalage horizontal reste."""
    L = ['%03d ' % i + ('0123456789abcdefghij' * 9)[i % 10:][:166] for i in range(100)]
    L[0] = '0123456789' * 12
    e = editeur('S108e', noyau, L)
    e.cle('FIN')
    e.banc.images(10)
    e.vue('(préparation) Fin sur la ligne de 120 caractères : décalage de 80', L, 0, (0, 120), hs=80)
    z = e.zone
    # le Terminal (cadre en (40, 40)) dépasse à gauche de l'éditeur (cadre en (64, 64)) : un clic sur sa bande de gauche le met devant ET lui donne le clavier
    e.vers(50, 300)
    e.banc.images(3)
    e.banc.clic(1)
    e.banc.images(10)
    # le Terminal est devant : seul le bord droit de l'éditeur (x > 650) se voit encore
    px = (z[0] + 620, z[1] + 200)
    avant = e.banc.ecran565()[z[1]:z[1] + 500, 660:z[0] + 648].copy()
    e.rouler(*px, -3)
    apres = e.banc.ecran565()[z[1]:z[1] + 500, 660:z[0] + 648].copy()
    e.ok('éditeur derrière : la molette sur sa partie visible change son contenu', not np.array_equal(avant, apres), '')
    e.taper_t('echo moi')
    e.entree_t()
    r = e.attendre_invite(200, 'echo moi')
    e.egal('le clavier est resté au Terminal', r.sortie, ['moi'])
    # l'éditeur devant, sans toucher à son texte : un clic sur son cadre droit
    e.vers(z[0] + 648 + 2, z[1] + 100)
    e.banc.images(3)
    e.banc.clic(1)
    e.banc.images(10)
    e.vers(*PARC)
    e.banc.images(10)
    e.zone = z
    e.vue('vu de devant : la vue est en ligne 10, le même décalage, le curseur n\'a pas bougé', L, 9, (0, 120), hs=80)
    return e


# ====================================================================================================== S109 : Médias
class EMed(Molette, S9.EssaiM):
    def __init__(self, nom, noyau, fichiers):
        super().__init__(nom, noyau, fichiers)
        self.noter()

    def noms(self):
        return [l.split()[0] for l in self.lignes()]

    def choisie(self):
        """Les rangées de la liste au fond sombre."""
        z = self.zone(S9.MX + 15, S9.MY + 21, 37 * 8, 256).astype(int).sum(2)
        return [i for i in range(16) if (z[16 * i:16 * i + 16] > 700).mean() < 0.5]

    def liste(self, n):
        self.rouler(S9.MX + 150, S9.MY + 150, n, attente=15)


def S109a_medias(noyau):
    """S109 : Médias : la première ligne montrée bouge de 3 par cran, bornée ; la ligne choisie ne change pas ; rien redessiné au bord."""
    f = open(S9.FEMME, 'rb').read()
    petit = f[:10] + b'\0\2' + f[12:512 + 2 * 18432]
    e = EMed('S109a', noyau, [('f', 'G%02d.IMA' % k, petit) for k in range(40)])
    pret(e)
    e.ouvre_medias()
    e.vers(*PARC)
    e.banc.images(10)
    tous = ['BIN'] + ['G%02d.IMA' % k for k in range(40)]
    e.egal('(préparation) les 16 premières lignes', e.noms(), tous[:16])
    e.rien_redessine('en haut, vers l\'avant : rien n\'est redessiné', S9.MX + 150, S9.MY + 150, 1)
    e.liste(-1)
    e.egal('1 cran vers soi : 3 lignes plus bas', e.noms(), tous[3:19])
    e.liste(-2)
    e.egal('2 crans : 6 de plus', e.noms(), tous[9:25])
    e.liste(-127)
    e.egal('127 crans vers soi : les 16 dernières, pas plus loin', e.noms(), tous[-16:])
    e.rien_redessine('en bas, vers soi : rien n\'est redessiné', S9.MX + 150, S9.MY + 150, -2)
    e.liste(1)
    e.egal('1 cran vers l\'avant depuis le bas : 3 lignes plus haut', e.noms(), tous[-19:-3])
    e.liste(127)
    e.egal('127 crans vers l\'avant : les premières', e.noms(), tous[:16])
    # la ligne choisie
    e.banc.touche(0x51)
    e.banc.touche(0x51)
    e.banc.images(8)
    ch = e.choisie()
    e.ok('(préparation) deux flèches bas : une ligne choisie', len(ch) == 1, str(ch))
    i = ch[0]
    e.liste(-10)
    e.egal('10 crans : la vue s\'en va, jusqu\'au bas', e.noms(), tous[-16:])
    e.egal('...la ligne choisie, hors de la vue, n\'est pas remplacée : aucune ligne n\'est en sombre', e.choisie(), [])
    e.liste(10)
    e.egal('retour : la même ligne est choisie', (e.noms(), e.choisie()), (tous[:16], [i]))
    e.liste(-1)
    e.egal('3 lignes plus bas : la ligne choisie garde son nom (elle n\'est plus visible)', (e.noms(), e.choisie()), (tous[3:19], []))
    return e


def S109b_courte_et_gif(noyau):
    """S109 : une liste qui tient ne défile pas ; sur la fenêtre d'un GIF, la molette est sans effet."""
    f = open(S9.FEMME, 'rb').read()
    e = EMed('S109b', noyau, [('f', 'FEMME.IMA', f)])
    pret(e)
    e.ouvre_medias()
    e.vers(*PARC)
    e.banc.images(10)
    l0 = e.noms()
    e.egal('(préparation) la liste', l0, ['BIN', 'FEMME.IMA'])
    e.rien_redessine('liste courte, vers soi : rien n\'est redessiné', S9.MX + 150, S9.MY + 150, -5)
    e.liste(-5)
    e.egal('la liste ne bouge pas', e.noms(), l0)
    e.clic_ligne(1)
    e.banc.images(260)
    ima, refs = S9.refs16(S9.FEMME)
    e.rouler(S9.GX + 128, S9.GY + 70, -5)
    e.egal('5 crans sur la fenêtre du GIF : la liste ne bouge pas', e.noms(), l0)
    v = e.suivre_g(refs, 12, 3)
    e.ok('...et le GIF joue toujours, images du fichier au pixel près', -1 not in v and len(set(v)) > 3, str(v))
    return e


def S109c_gif_qui_joue(noyau):
    """S109 : pendant qu'un GIF joue, la liste défile ; le pointeur sur la fenêtre du GIF : sans effet (contrat v0.2)."""
    f = open(S9.FEMME, 'rb').read()
    petit = f[:10] + b'\0\2' + f[12:512 + 2 * 18432]
    e = EMed('S109c', noyau, [('f', 'A.IMA', f)] + [('f', 'G%02d.IMA' % k, petit) for k in range(30)])
    pret(e)
    e.ouvre_medias()
    e.vers(*PARC)
    e.banc.images(10)
    tous = ['BIN', 'A.IMA'] + ['G%02d.IMA' % k for k in range(30)]
    e.egal('(préparation) la liste', e.noms(), tous[:16])
    e.clic_ligne(1)
    e.banc.images(260)
    ima, refs = S9.refs16(S9.FEMME)
    v = e.suivre_g(refs, 8, 3)
    e.ok('(préparation) A.IMA joue', -1 not in v and len(set(v)) > 2, str(v))
    e.liste(-1)
    e.egal('1 cran sur la liste pendant que le GIF joue : 3 lignes plus bas', e.noms(), tous[3:19])
    e.rouler(S9.GX + 128, S9.GY + 70, -4, attente=15)
    e.egal('4 crans sur la fenêtre du GIF : la liste ne bouge pas', e.noms(), tous[3:19])
    e.liste(127)
    e.egal('...et remonte quand le pointeur est sur elle', e.noms(), tous[:16])
    v = e.suivre_g(refs, 12, 3)
    e.ok('le GIF joue toujours', -1 not in v and len(set(v)) > 3, str(v))
    return e


# ====================================================================================================== S110 : le Terminal
class ETerm(EMol):
    def pt(self):
        return (self.x0 + 300, self.y0 + 150)

    def roule(self, n):
        self.rouler(*self.pt(), n)

    def ecran(self):
        return self.lt()[0]


def S110a_terminal(noyau):
    """S110 : le Terminal : comme Page haut et Page bas, de 3 lignes par cran ; bornes ; la frappe ramène en bas ; sans le clavier aussi."""
    n60 = ['ligne %03d %s' % (i, 'fin' if i % 7 else 'abc' * 12) for i in range(60)]
    e = ETerm('S110a', noyau, fichiers=[('f', 'N.TXT', ('\n'.join(n60) + '\n').encode())])
    pret(e)
    e.rien_redessine('Terminal sans texte passé : vers l\'avant, rien n\'est redessiné', *e.pt(), 3)
    e.cmd('cat n.txt')
    tout = [T.INVITE + ' cat n.txt'] + n60 + [T.INVITE]
    haut = len(tout) - 21
    e.egal('(préparation) les 21 dernières lignes', e.ecran(), tout[-21:])
    p0 = e.banc.ecran().copy()
    e.rien_redessine('en bas, vers soi : rien n\'est redessiné', *e.pt(), -3)

    def voir(v):
        return tout[haut - v:haut - v + 21]
    e.roule(1)
    l, c, a = e.lt()
    e.egal('1 cran vers l\'avant : 3 lignes plus haut', l, voir(3))
    e.ok('...le curseur n\'est pas dessiné dans le texte passé', c is None, str(c))
    e.roule(2)
    e.egal('2 crans : 9 lignes en tout', e.ecran(), voir(9))
    e.roule(-1)
    e.egal('1 cran vers soi : 6', e.ecran(), voir(6))
    e.roule(127)
    e.egal('127 crans vers l\'avant : la première ligne, pas plus loin', e.ecran(), voir(haut))
    e.rien_redessine('en haut, vers l\'avant : rien n\'est redessiné', *e.pt(), 2)
    e.roule(-1)
    e.egal('1 cran vers soi depuis le haut : 3 lignes plus bas', e.ecran(), voir(haut - 3))
    e.roule(-127)
    e.ok('127 crans vers soi : en bas, au pixel près comme avant', np.array_equal(p0, e.banc.ecran()), str(e.ecran()[-3:]))
    # avec Page haut
    e.banc.touche(0x4B)
    e.banc.images(8)
    e.roule(-1)
    e.egal('Page haut (20 lignes) puis 1 cran vers soi : 17', e.ecran(), voir(17))
    e.roule(1)
    e.banc.touche(0x4E)
    e.banc.images(8)
    e.egal('...1 cran vers l\'avant puis Page bas : en bas', e.ecran(), voir(0))
    e.roule(2)
    e.taper_t('echo oui')
    e.banc.images(6)
    e.egal('une touche ramène en bas, et le caractère est pris', e.ecran(), (tout[:-1] + [T.INVITE + ' echo oui'])[-21:])
    e.entree_t()
    e.attendre_invite(200)
    tout = tout[:-1] + [T.INVITE + ' echo oui', 'oui', T.INVITE]
    haut = len(tout) - 21
    # sans le clavier
    e.fen('a', 700, 40)
    bas = e.ecran()
    i = max(k for k, x in enumerate(bas) if x.startswith(T.INVITE + ' molette'))
    tout = tout[:-1] + bas[i:]
    haut = len(tout) - 21
    e.egal('(préparation) la suite du texte', bas, voir(0))
    e.roule(2)
    e.egal('une autre fenêtre a le clavier : la molette sur le Terminal le fait défiler quand même', e.ecran(), voir(6))
    u = e.marque()
    e.lettre('k')
    e.banc.images(6)
    e.ok('...sans lui donner le clavier', [t[5] for t in e.evts('a', u, (TOUCHE,))] == [ord('k')] and not e.evts('a', u, (INACTIVE,)), str(e.evts('a', u)))
    e.egal('...la touche allée ailleurs ne ramène pas le Terminal en bas', e.ecran(), voir(6))
    return e


def S110b_programme_attache(noyau):
    """S110 : la molette marche aussi quand un programme attaché tourne ; il ne reçoit rien ; la ligne tapée reste entière ; l'anneau de 448 lignes."""
    n = ['n%04d' % i for i in range(500)]
    e = ETerm('S110b', noyau, fichiers=[('f', 'G.TXT', ('\n'.join(n) + '\n').encode())])
    pret(e)
    e.cmd('cat g.txt', max_images=3000)
    tout = ([T.INVITE + ' cat g.txt'] + n)[-448:] + [T.INVITE]
    e.roule(127)
    e.roule(127)
    e.egal('500 lignes, 254 crans : les plus anciennes des 448 lignes gardées', e.ecran(), tout[:21])
    e.roule(-127)
    e.roule(-127)
    e.egal('en bas', e.ecran(), tout[-21:])
    e.efface()
    e.taper_t('lit')
    e.entree_t()
    e.banc.images(20)
    a = e.ecran()
    e.taper_t('ab')
    e.banc.images(6)
    b = e.ecran()
    e.roule(1)
    c = e.ecran()
    e.ok('programme attaché qui attend : 1 cran remonte de 3 lignes, la page reste', c[3:] == b[:-3] and c != b, 'avant %s ; après %s' % (b[-4:], c[-4:]))
    e.taper_t('c')
    e.entree_t()
    e.banc.images(20)
    e.ok('la ligne tapée est entière : ABC', 'ABC' in e.ecran(), str(e.ecran()[-6:]))
    e.roule(2)
    e.ctrl_d()
    r = e.attendre_invite(200)
    e.ok('Ctrl+D depuis le texte passé finit le programme', r.ok, str(r.lignes[-4:]))
    del a
    return e


def S110c_repetition(noyau):
    """S110 : la molette arrête la répétition d'une touche tenue, comme Page haut (contrat v0.2 ; la répétition : rapport 10 §2 bis)."""
    e = ETerm('S110c', noyau, fichiers=[('f', 'N.TXT', ''.join('l%02d\n' % i for i in range(60)).encode())])
    pret(e)
    e.cmd('cat n.txt')
    mot = 'abcdefghij' * 5

    def reste():
        l = [x for x in e.ecran() if x.startswith(T.INVITE)]
        return len(l[-1]) - len(T.INVITE) - 1 if l else None
    for quoi, geste in (('Page haut (témoin)', lambda: (e.banc.cpu.touche(0x4B, True), e.banc.images(3), e.banc.cpu.touche(0x4B, False))),
                        ('1 cran de molette', lambda: e.cran(1))):
        e.vers(*e.pt())
        e.taper_t(mot)
        e.banc.images(4)
        e.banc.cpu.touche(T.HID_RETOUR, True)
        e.banc.images(50)
        n = reste()
        e.ok('%s (préparation) : Retour arrière tenu efface en répétant' % quoi, n is not None and 5 <= n <= 45, 'reste %s sur 50' % n)
        geste()
        e.banc.images(6)
        a = e.ecran()
        e.banc.images(60)
        e.ok('%s : la vue reste remontée, Retour arrière toujours tenu' % quoi, e.ecran() == a and not any(x.startswith(T.INVITE + ' a') for x in a[-1:]), str(a[-4:]))
        e.banc.cpu.touche(T.HID_RETOUR, False)
        e.banc.images(4)
        e.cran(-127)
        m = reste()
        e.ok('%s : la répétition s\'est arrêtée (la ligne a perdu 4 caractères au plus depuis le geste)' % quoi, None not in (m, n) and n - 4 <= m <= n, 'avant le geste %s, à la fin %s' % (n, m))
        for _ in range(m or 0):
            e.banc.touche(T.HID_RETOUR)
        e.banc.images(4)
    # au bord : la vue est en bas, la molette tirée vers soi (et Page bas, le témoin) ne la bouge pas
    for quoi, geste in (('au bord, Page bas (témoin)', lambda: (e.banc.cpu.touche(0x4E, True), e.banc.images(3), e.banc.cpu.touche(0x4E, False))),
                        ('au bord, 1 cran vers soi', lambda: e.cran(-1))):
        e.vers(*e.pt())
        e.taper_t(mot)
        e.banc.images(4)
        e.banc.cpu.touche(T.HID_RETOUR, True)
        e.banc.images(50)
        n = reste()
        geste()
        e.banc.images(60)
        m = reste()
        e.banc.cpu.touche(T.HID_RETOUR, False)
        e.banc.images(4)
        e.ok('%s : la répétition s\'arrête (« comme Page haut »)' % quoi, None not in (m, n) and n - 4 <= m <= n, 'avant le geste %s, 60 images après %s' % (n, m))
        for _ in range(reste() or 0):
            e.banc.touche(T.HID_RETOUR)
        e.banc.images(4)
    return e


def S108f_vue_sous_la_fin(noyau):
    """S108 : des lignes enlevées à la fin : la vue est plus bas que la dernière page ; tirer la molette ne fait rien (contrat v0.2)."""
    L = lignes_num(200)
    e = editeur('S108f', noyau, L)
    e.cle('FIN', True)
    for _ in range(29):
        e.cle('HAUT')
    for _ in range(20):
        e.cle('k', True)
    e.banc.images(20)
    o = e.lire()
    total = o['etat']['total']
    L2 = L[:170] + L[190:]                                        # ce qui doit rester : 29 lignes au-dessus de la 200e, puis 20 Ctrl+K
    top = L2.index(o['lignes'][0]) if o['lignes'][0] in L2 else -1
    e.note('après 20 Ctrl+K : %s lignes, première ligne montrée d\'indice %d, dernière page à %d' % (total, top, max(total - 30, 0)))
    if not e.ok('(préparation) la vue est plus bas que la dernière page', total == 180 and top > 150, 'total %s, haut %d' % (total, top)):
        return e
    avant = e.texte_ecran()
    e.rien_redessine('vue sous la dernière page, vers soi : rien n\'est redessiné', *e.point(), -2)
    e.ok('...ni le texte, ni le curseur, ni la ligne d\'état ne changent', e.texte_ecran() == avant, 'avant %r, après %r' % (avant[0][:2], e.texte_ecran()[0][:2]))
    e.roule(1)
    n = e.lire()['lignes'][0]
    t2 = L2.index(n) if n in L2 else None
    e.note('vers l\'avant depuis sous la dernière page : la vue passe de %d à %s (le contrat ne dit pas si elle est ramenée à la dernière page ou remonte de 3)' % (top, t2))
    e.ok('vers l\'avant : la vue remonte', t2 is not None and t2 < top, repr(n))
    return e


# ====================================================================================================== S111 : Lune
LW, LH, LVUE = 700, 356, 278        # la zone de Lune ; on compare au-dessus du tableau de bord (72 px)
CADRE_BANDE = (40, 68)              # la ligne du texte « Un bouton... » / « Écrasé » (y = 46), qui ne suit pas le zoom


def cy_de(f):
    """Le centre vertical qui garde l'aire (x = 0, y = 0, z = 0) au même endroit : rapport 07 §7 : caméra (0, 474, -816), focale 310, centre (350, 68)."""
    return 68.0 + (310 - f) * 474.0 / 816.0


def dilate(m, r=2):
    o = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            o |= np.roll(np.roll(m, dy, 0), dx, 1)
    return o


def accord(za, fa, zb, fb, cy=cy_de, haut=0):
    """La part des pixels allumés de za (focale fa) qui, mis à l'échelle fb / fa autour du centre de la vue, tombent à 2 px près sur un pixel allumé de zb."""
    k = fb / float(fa)
    lit = za[:LVUE] != 0
    lit[CADRE_BANDE[0]:CADRE_BANDE[1]] = False
    lit[:haut] = False
    ys, xs = np.nonzero(lit)
    X = np.floor(350 + k * (xs + 0.5 - 350)).astype(int)
    Y = np.floor(cy(fb) + k * (ys + 0.5 - cy(fa))).astype(int)
    ok = (X >= 2) & (X < LW - 2) & (Y >= max(2, haut)) & (Y < LVUE - 2) & ~((Y >= CADRE_BANDE[0] - 3) & (Y < CADRE_BANDE[1] + 3))
    if ok.sum() < 200:
        return 0.0, int(ok.sum())
    d = dilate(zb != 0)
    return float(d[Y[ok], X[ok]].mean()), int(ok.sum())


class ELune(Molette, E8.EssaiE):
    def __init__(self, nom, noyau):
        super().__init__(nom, noyau)
        self.noter()
        self.lx, self.ly = 69, 86

    def lancer_lune(self):
        self.taper_t('lune &')
        self.entree_t()
        for _ in range(200):
            self.banc.images(3)
            t = LU.chercher(BA.vers565(self.banc.ecran()), LU.TEXTE_DEPART)
            if t:
                break
        if not t:
            raise S8.Bloque('Lune ne s\'ouvre pas')
        self.lx, self.ly = t[0][0] - 202, t[0][1] - 46
        self.banc.images(20)
        self.vers(*PARC)
        self.banc.images(10)

    def pt(self):
        return (self.lx + 350, self.ly + 150)

    def z(self):
        return self.banc.ecran565()[self.ly:self.ly + LH, self.lx:self.lx + LW].copy()

    def set_view(self, depuis):
        """Le dernier SET_VIEW (code 0x12 : cx et cy en 1/16 de pixel, focale) envoyé depuis `depuis`."""
        log = self.banc.gfx.cmd_log
        for i in range(len(log) - 6, depuis - 1, -1):
            if log[i] >> 8 == 0x12 and 100 <= log[i + 3] <= 1023:
                s = lambda v: v - 65536 if v & 0x8000 else v
                return (s(log[i + 1]) / 16.0, s(log[i + 2]) / 16.0, log[i + 3])
        return None

    def zoom(self, n, attendu, avant, titre, haut=0):
        """n crans ; la focale doit être `attendu` : SET_VIEW (s'il y en a) et l'image, comparée à `avant` = (zone, focale) mise à l'échelle. Rend (zone, focale)."""
        deb = len(self.banc.gfx.cmd_log)
        self.rouler(*self.pt(), n, attente=20)
        self.banc.images(10)
        z = self.z()
        sv = self.set_view(deb)
        if self.banc.carte.ligne_v:
            self.ok('%s : SET_VIEW focale %d, centre (350, %.1f) à 1 px près' % (titre, attendu, cy_de(attendu)),
                    sv is not None and sv[2] == attendu and abs(sv[0] - 350) <= 1 and abs(sv[1] - cy_de(attendu)) <= 1, 'vu : %s' % (sv,))
        za, fa = avant
        a1, n1 = accord(za, fa, z, attendu, haut=haut)
        a2, n2 = accord(z, attendu, za, fa, haut=haut)
        faux = accord(za, fa, z, attendu, cy=lambda f: 68.0, haut=haut)[0]
        self.ok('%s : l\'image est celle d\'avant à l\'échelle %d / %d, l\'aire au même endroit' % (titre, attendu, fa), a1 >= 0.95 and a2 >= 0.95,
                'accord %.3f (%d px) et %.3f (%d px) ; avec un centre fixe : %.3f' % (a1, n1, a2, n2, faux))
        self.accords.append((round(min(a1, a2), 3), round(faux, 3)))
        return z, attendu


def S111a_lune_bornes(noyau):
    """S111 : Lune au départ : la focale change de 30 par cran, entre 220 et 400 ; l'aire reste au même endroit ; rien redessiné au bord ; la partie ne commence pas."""
    e = ELune('S111a', noyau)
    e.accords = []
    pret(e)
    e.carte_spec = e.banc.carte
    e.lancer_lune()
    z0 = (e.z(), 310)

    def visibles(z, f, titre):
        my = int(cy_de(f) + f * (474 - 448) / 816.0)
        m = int((z[max(my - 14, 0):my + 18, 325:376] != 0).sum())
        a = int((z[238:259, 300:401] != 0).sum())
        e.ok('%s : le module (vers y = %d) et l\'aire (y = 248) sont visibles (R5)' % (titre, my), m >= 10 and a >= 10, '%d et %d pixels allumés' % (m, a))
    z = e.zoom(1, 340, z0, '1 cran vers l\'avant rapproche : 340')
    z = e.zoom(-2, 280, z, '2 crans vers soi : 280')
    z = e.zoom(-2, 220, z, '2 crans de plus : 220, la borne')
    visibles(z[0], 220, 'à 220')
    e.rien_redessine('à 220, vers soi : rien n\'est redessiné', *e.pt(), -1)
    z = e.zoom(1, 250, z, 'de la borne, 1 cran : 250 (les crans au-delà sont perdus)')
    z = e.zoom(2, 310, z, '2 crans : 310')
    e.ok('revenu à 310 : la même image qu\'au départ', np.array_equal(z0[0][:LVUE], z[0][:LVUE]), '%d pixels différents' % int((z0[0][:LVUE] != z[0][:LVUE]).sum()))
    z = e.zoom(2, 370, z, '2 crans : 370')
    z = e.zoom(127, 400, z, '127 crans : 400, la borne')
    visibles(z[0], 400, 'à 400')
    e.rien_redessine('à 400, vers l\'avant : rien n\'est redessiné', *e.pt(), 3)
    z = e.zoom(-1, 370, z, 'de la borne, 1 cran vers soi : 370')
    z = e.zoom(-127, 220, z, '127 crans vers soi : 220')
    e.ok('la molette n\'a pas commencé la partie : le texte de départ est toujours là', bool(LU.chercher(e.z(), LU.TEXTE_DEPART)), '')
    e.note('accord des images (avec le bon centre, avec un centre fixe) : %s' % e.accords)
    return e


def S111b_lune_en_jeu(noyau):
    """S111 : le zoom marche pendant le jeu (qui continue, sans pousser), sans le clavier aussi, et reste d'une partie à l'autre."""
    e = ELune('S111b', noyau)
    e.accords = []
    pret(e)
    e.lancer_lune()
    e.rouler(*e.pt(), 1, attente=20)
    z = e.z()
    e.banc.touche(0x28)                                          # Entrée : la partie commence
    e.banc.images(30)

    def alt():
        t = LU.tableau(e.z())
        b = LU.barre_carburant(e.z())
        return t.get('altitude'), (b[1] if b else None)
    a0 = alt()
    deb = len(e.banc.gfx.cmd_log)
    e.zoom(-3, 250, (z, 340), 'en jeu, 3 crans vers soi : 250', haut=150)
    e.banc.images(120)
    a1 = alt()
    e.ok('le jeu continue : l\'altitude baisse, le carburant ne bouge pas', None not in a0 + a1 and a1[0] < a0[0] and a1[1] == a0[1], '%s puis %s' % (a0, a1))
    sv = e.set_view(deb)
    e.ok('en jeu la focale reste 250 aux images suivantes', not e.banc.carte.ligne_v or (sv is not None and sv[2] == 250), str(sv))
    za = e.z()
    # Lune derrière le Terminal : la molette sur sa partie visible (à droite du Terminal) zoome quand même
    e.vers(50, 250)
    e.banc.images(3)
    e.banc.clic(1)
    e.banc.images(10)
    deb = len(e.banc.gfx.cmd_log)
    e.rouler(e.lx + 650, e.ly + 250, 4, attente=30)
    sv = e.set_view(deb)
    droite = e.z()[150:LVUE, 582:700]              # la partie que le Terminal ne cache pas
    avant = za[150:LVUE, 582:700]
    e.ok('Lune sans le clavier : le zoom marche (250 -> 370)', (not e.banc.carte.ligne_v or (sv is not None and sv[2] == 370)) and int((droite != avant).sum()) > 50,
         'SET_VIEW %s, %d pixels changés' % (sv, int((droite != avant).sum())))
    e.taper_t('echo la')
    e.entree_t()
    r = e.attendre_invite(200, 'echo la')
    e.egal('...et le clavier est resté au Terminal', r.sortie, ['la'])
    e.vers(e.lx + 650, e.ly + 20)
    e.banc.images(3)
    e.banc.clic(1)                                               # Lune repasse devant : « Écrasé » est au milieu, sous le Terminal sinon
    e.banc.images(10)
    e.vers(*PARC)
    for _ in range(600):                                         # la chute libre dure 30 s
        e.banc.images(6)
        if LU.chercher(e.z(), '\xc9cras\xe9'):
            break
    e.ok('(préparation) « Écrasé »', bool(LU.chercher(e.z(), '\xc9cras\xe9')), '')
    e.banc.images(90)
    e.banc.touche(0x28)
    e.banc.images(30)
    if LU.chercher(e.z(), '\xc9cras\xe9'):
        e.banc.touche(0x28)
        e.banc.images(30)
    deb = len(e.banc.gfx.cmd_log)
    e.banc.images(30)
    sv = e.set_view(deb)
    zb = e.z()
    a, n = accord(za, 250, zb, 370, haut=150)
    e.ok('partie suivante : le zoom est resté (370)', (not e.banc.carte.ligne_v or (sv is not None and sv[2] == 370)) and a >= 0.95, 'SET_VIEW %s, accord %.3f (%d px)' % (sv, a, n))
    return e


SCENARIOS = [S104a_sous_le_pointeur, S104b_bords, S105a_menus, S105b_glisser, S105c_bureau, S105d_outil, S105e_plein, S106a_cumul, S106b_file_pleine,
             S107a_sou_z, S107b_ordre, S107c_ancienne_carte, S107d_programmes_d_avant, S108a_bornes, S108b_courts, S108c_touche_et_clic, S108d_question,
             S108e_inactif_colonnes, S108f_vue_sous_la_fin, S109a_medias, S109b_courte_et_gif, S109c_gif_qui_joue, S110a_terminal, S110b_programme_attache, S110c_repetition, S111a_lune_bornes, S111b_lune_en_jeu]


def emulateur_avec_molette():
    """Le im1emu chargé (celui de IM1_DIR/outils, rapport 01 §3) doit connaître souris(dx, dy, boutons, dz) : avec un ancien, SOU_Z n'existe pas et rien n'est essayable."""
    import im1emu
    cls = next((c for c in vars(im1emu).values() if inspect.isclass(c) and 'souris' in vars(c)), None)
    ok = cls is not None and 'dz' in inspect.signature(cls.souris).parameters
    print('émulateur : %s (molette : %s)' % (im1emu.__file__, 'oui' if ok else 'NON'))
    if not ok:
        print('Fais pointer IM1_DIR vers des outils à jour : ~/Documents/IM-1-irchystem, sa build/v2_lignev/im1k_v2, ou build/im1k de ce dépôt.')
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(T.IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=T.CFG['apps'])
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    T.CFG['apps'] = os.path.abspath(a.apps)
    if not BA.CA.principal_verifie() or not emulateur_avec_molette():
        return 2
    os.makedirs(T.SORTIE, exist_ok=True)
    T.compiler_essais()
    T.P8.compiler('MOLETTE', open(os.path.join(T.P8.SRC, 'MOLETTE.c')).read())
    ok = tot = 0
    echecs = []
    for f in SCENARIOS:
        if a.noms and not any(f.__name__.startswith(x) for x in a.noms):
            continue
        print('== %s : %s' % (f.__name__, f.__doc__.split('\n')[0]), flush=True)
        Molette.faits = []
        bloque = []
        try:
            f(os.path.abspath(a.noyau))
        except S8.Bloque as ex:
            bloque = [(False, 'scénario bloqué', str(ex))]
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            bloque = [(False, 'exception', str(ex))]
        res = []
        for e in Molette.faits:
            res += e.res
            E8.EssaiE.fin(e)
        res += bloque
        tot += len(res)
        ok += sum(1 for r in res if r[0])
        echecs += ['[%s] %s : %s' % (f.__name__, r[1], str(r[2])[:700]) for r in res if not r[0]]
    for t in echecs:
        print('   ECHEC %s' % t)
    print('== bilan : %d / %d cas OK' % (ok, tot))
    return 1 if echecs else 0


if __name__ == '__main__':
    sys.exit(main())
