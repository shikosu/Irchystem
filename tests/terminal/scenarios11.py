#!/usr/bin/env python3
"""scenarios11.py : les bancs S100 à S103 du rapport 11 (rapports/11_arret.md : éteindre Irchystem sans rien perdre), écrits d'après le CONTRAT seul.
    S100 « Éteindre » par le menu et par la commande, l'écran d'arrêt, la microSD qu'on ne touche plus, le redémarrage, le menu, l'aide, la microSD retirée puis remise
    S101 l'éditeur modifié : l'arrêt attend, Échap, n, o, autre bureau, deux éditeurs, carte pleine
    S102 « Quitter Irchystem » : même attente, puis le moniteur
    S103 les codes de retour d'arret(), les étapes, la marque, un flux d'écriture ouvert au moment de l'arrêt, un cp

    python3 scenarios11.py [--noyau IRCHYS.IMX] [--apps DIR] [S100 | S101c ...]

L'écran est lu par reconnaissance des caractères ; les accès à la microSD sont comptés octet par octet dans l'émulateur ; la carte est relue par mtools et fsck.fat -n."""
import argparse
import ctypes
import os
import sys
import traceback

sys.dont_write_bytecode = True

import numpy as np

import scenarios8t as T
import scenarios8e as E8
import scenarios8 as S8
import scenarios as S5
import banc8 as B8
import banc as BA
import ecran as E
import modeles8d as MD
import sdcard8 as SD8

FOND, NOIR = 0x4518, 0
ARRET1 = 'Irchystem est arr\xeat\xe9.'
ARRET2 = 'Tu peux d\xe9brancher l\'IM-1 ou retirer la microSD. S1 : red\xe9marrer.'
ETEINDRE, QUITTER = '\xc9teindre', 'Quitter Irchystem'
QUESTION = E8.QUESTION
MENU_XY = (1100, 20)                  # un point libre du fond : ni l'éditeur, ni le Terminal, ni les fenêtres d'essai
HID_ECHAP = 0x29


# ====================================================================================================== la microSD
def espionner(card):
    """Compte les octets échangés avec la carte pendant qu'elle est choisie (card.acces) ; les commandes (card.n_cmd) et les secteurs (card.log) sont déjà comptés."""
    if hasattr(card, 'acces'):
        return
    card.acces = 0
    vrai = card.exchange

    def exchange(b):
        if card.cs:
            card.acces += 1
        return vrai(b)
    card.exchange = exchange


def retirer(card):
    """La microSD sortie de son support : plus rien ne répond (0xFF)."""
    vrai = card.exchange
    card.retiree, card.dedans = True, vrai
    card.exchange = lambda b: 0xFF


def remettre(card):
    """La microSD remise : elle vient d'être mise sous tension. Elle n'écoute que CMD0 ; puis, tant qu'ACMD41 n'a pas réussi, elle refuse lectures et écritures
    (le modèle de l'émulateur ne sait refuser que ce qui vient avant CMD0 : le reste est ajouté ici, sur cette carte seulement)."""
    card.exchange = card.dedans
    card.retiree = False
    card.spi, card.idle, card.app, card.acmd = False, True, False, 0
    card.cmdbuf, card.out, card.wmode, card.stream = [], [], 0, None
    if not hasattr(card, 'refus'):
        card.refus = 0
        vrai = card.execute

        def execute(c):
            if card.spi and card.idle and c[0] & 0x3F in (17, 18, 24, 25):
                card.n_cmd += 1
                card.refus += 1
                card.app = False
                card.out = [0xFF, 0x05]        # R1 : « en démarrage » et « commande illégale »
                return
            vrai(c)
        card.execute = execute


def releve(card):
    return (card.acces, card.n_cmd, len(card.log))


def ecritures(card, depuis=0):
    return sum(1 for t, _ in card.log[depuis:] if t == 'w')


# ====================================================================================================== le banc
class E11(E8.EssaiE):
    """Le Terminal et EDIT.IRX sur une carte neuve (EssaiE), ESSARR.IRX, et de quoi éteindre, attendre l'écran d'arrêt et le vérifier."""
    faits = []                          # les essais créés par le scénario en cours (pour garder leurs résultats s'il est bloqué)

    def __init__(self, nom, noyau, fichiers=(), **kw):
        irx = os.path.join(T.P8.GEN, 'ESSARR.IRX')
        extra = [('f', 'ESSARR.IRX', open(irx, 'rb').read())] + list(fichiers)
        super().__init__(nom, noyau, fichiers=extra, **kw)
        E11.faits.append(self)
        espionner(self.banc.card)

    def jeter(self):
        for suffixe in ('', '.fin', '.plein'):
            try:
                os.remove(self.img + suffixe)
            except OSError:
                pass

    def recharger(self):
        """Après avoir changé l'image (remplissage) : la carte et la machine sont refaites."""
        self.banc = B8.Banc8(self.img)
        espionner(self.banc.card)

    # ---------------------------------------------------------------- l'UART d'ESSARR
    def um(self, *mots, depuis=0):
        """Les lignes « @ESSARR mot0 mot1 ... » : pour chacune, la liste des mots qui suivent ceux demandés."""
        r = []
        for x in self.banc.messages()[depuis:]:
            if x and x[0] == 'ESSARR' and x[1:1 + len(mots)] == list(mots):
                r.append(x[1 + len(mots):])
        return r

    def n_um(self, *mots, depuis=0):
        return len(self.um(*mots, depuis=depuis))

    def marque_uart(self):
        return len(self.banc.messages())

    def attendre_um(self, *mots, n=1, max_images=200, depuis=0):
        for _ in range(max_images // 2):
            if self.n_um(*mots, depuis=depuis) >= n:
                return True
            self.banc.images(2)
        return self.n_um(*mots, depuis=depuis) >= n

    def fen(self, mode, slot):
        """Lance « essarr MODE SLOT » (une fenêtre à droite de l'écran), attend son OUVERT, redonne le clavier au Terminal."""
        n = self.n_um('OUVERT', mode, str(slot))
        self.taper_t('essarr %s %d' % (mode, slot))
        self.entree_t()
        if not self.attendre_um('OUVERT', mode, str(slot), n=n + 1):
            l = self.lt()[0]
            self.ok('(préparation) « essarr %s %d » ouvre sa fenêtre' % (mode, slot), False, str(l[-5:]))
            raise S8.Bloque('ESSARR ne s\'ouvre pas')
        self.banc.images(6)
        self.activer_terminal()
        if mode == 'm' and self.um('RETIENS')[-1] == ['-999']:
            self.ok('la fonction 59 (arret) est dans la table du noyau', False, 'entrée 59 = 0')
            raise S8.Bloque('arret() absente')

    def vide_prog(self, args, max_images=200):
        """Lance « essarr ARGS » (sans fenêtre) depuis le Terminal et attend l'invite."""
        self.activer_terminal()
        return self.cmd('essarr ' + args, max_images=max_images)

    def rendu(self, mot, depuis=0):
        v = self.um(mot, depuis=depuis)
        if v and v[-1] == ['-999']:
            self.ok('la fonction 59 (arret) est dans la table du noyau', False, 'entrée 59 = 0')
            raise S8.Bloque('arret() absente')
        return int(v[-1][0]) if v else None

    # ---------------------------------------------------------------- le menu du fond
    def ouvrir_menu(self, xy=MENU_XY):
        self.vers(*xy)
        self.banc.images(2)
        self.banc.clic(2)
        self.banc.images(6)
        self.vers(700, 700)             # le pointeur ne doit pas cacher le texte du menu
        self.banc.images(6)

    def dans_menu(self, texte, xy=MENU_XY):
        """Position (x, y) sur l'écran de `texte` dans le menu ouvert en xy (le menu peut être décalé pour rester à l'écran) ; None."""
        x0 = min(xy[0], 1040)
        q = E.trouver_texte(self.banc.ecran565()[0:460, x0:1280], texte)
        return (q[0][0] + x0, q[0][1]) if q else None

    def menu(self, libelle):
        """Clic droit sur le fond puis clic sur la ligne `libelle`."""
        self.ouvrir_menu()
        p = self.dans_menu(libelle)
        if not p:
            autre = self.dans_menu(QUITTER)
            self.banc.touche(HID_ECHAP)
            self.ok('le menu du fond a la ligne « %s »' % libelle, False, 'introuvable (« %s » : %s)' % (QUITTER, autre))
            raise S8.Bloque('« %s » absent du menu' % libelle)
        self.vers(p[0] + 20, p[1] + 8)
        self.banc.images(2)
        self.banc.clic(1)
        self.vers(1270, 712)

    def commande_eteindre(self):
        """Tape « eteindre » au Terminal : la commande doit exister."""
        self.taper_t('eteindre')
        self.entree_t()
        for _ in range(12):
            self.banc.images(2)
            if self.banc.etat_affichage()['disp'] & 3 != 1 or self.forme_arret():
                break
            faute = [x for x in self.lt()[0] if 'eteindre' in x.lower() and ('inconnu' in x or 'introuvable' in x)]
            if faute:
                self.ok('la commande « eteindre » existe', False, str(faute))
                raise S8.Bloque('« eteindre » absente')

    # ---------------------------------------------------------------- l'écran d'arrêt
    def forme_arret(self):
        """L'image 1280 × 720 n'a que le fond et du noir ?"""
        if self.banc.etat_affichage()['disp'] & 3 != 1:
            return False
        img = self.banc.ecran565()
        if img.shape != (720, 1280):
            return False
        noir = int((img == NOIR).sum())
        return noir > 500 and int((img == FOND).sum()) + noir == img.size

    def attendre_arret(self, max_images=200, titre='l\'écran d\'arrêt apparaît'):
        """Avance image par image jusqu'à l'écran d'arrêt ; relève la microSD à cet instant. Rend le nombre d'images."""
        card = self.banc.card
        k = 0
        for k in range(1, max_images + 1):
            self.banc.images(1)
            if self.forme_arret():
                self.releve_arret = releve(card)
                occupee = card.wmode != 0 or card.stream is not None or 0x00 in card.out
                self.ok('l\'écran d\'arrêt ne s\'affiche qu\'une fois la dernière écriture finie (la carte ne répond plus « occupée »)', not occupee,
                        'wmode %d, stream %s, %d octets « occupée » pas encore lus' % (card.wmode, card.stream, card.out.count(0)))
                self.ok(titre, True)
                return k
            if self.banc.etat_affichage()['disp'] & 3 != 1:
                break
        os.makedirs(T.SORTIE, exist_ok=True)
        chemin = os.path.join(T.SORTIE, self.nom + '_sans_arret.png')
        S5.png(chemin, self.banc.ecran())
        self.ok(titre, False, 'pas d\'écran d\'arrêt en %d images (GFX_DISP %d) ; capture : %s' % (k, self.banc.etat_affichage()['disp'] & 3, chemin))
        raise S8.Bloque('pas d\'écran d\'arrêt')

    def verifier_texte_arret(self):
        img = self.banc.ecran565()
        ys, xs = np.nonzero(img == NOIR)
        y0, y1 = max(int(ys.min()) - 16, 0), min(int(ys.max()) + 17, 720)
        boites = []
        for texte in (ARRET1, ARRET2):
            pos, larg = [], 8 * len(texte)
            x0 = max((1280 - larg) // 2 - 24, 0)
            for gras in (False, True):
                q = E.trouver_texte(img[y0:y1, x0:x0 + larg + 49], texte, gras=gras)
                if q:
                    pos = [(x + x0, y + y0) for x, y in q]
                    larg += int(gras)
                    break
            if not self.ok('écran d\'arrêt : la ligne « %s » est écrite en noir, au milieu' % texte, len(pos) == 1, 'trouvée %d fois autour du centre' % len(pos)):
                continue
            x, y = pos[0]
            self.ok('...centrée à une colonne près', abs(x + larg / 2 - 640) <= 8, 'x = %d, largeur %d : milieu à %.0f au lieu de 640' % (x, larg, x + larg / 2))
            boites.append((x, y, larg))
        if len(boites) == 2:
            self.ok('écran d\'arrêt : « arrêté » au-dessus de « Tu peux débrancher »', boites[0][1] + 16 <= boites[1][1], str(boites))
            self.note('écran d\'arrêt : lignes en y = %d et %d' % (boites[0][1], boites[1][1]))
        reste = img == NOIR
        for x, y, larg in boites:
            reste[y:y + 16, x:x + larg] = False
        self.ok('écran d\'arrêt : rien d\'autre en noir (ni fenêtre, ni menu, ni pointeur)', len(boites) == 2 and not reste.any(), '%d pixels noirs hors des deux lignes' % reste.sum())

    def rien_apres(self, titre='après l\'écran d\'arrêt'):
        """On s'agite (souris, clics, touches, UART) pendant plus de 600 images : plus un octet avec la microSD, l'écran ne bouge pas, pas de retour au moniteur."""
        card = self.banc.card
        avant = self.banc.ecran565().copy()
        u = len(self.banc.uart())
        b = self.banc
        b.images(120)
        b.bouger(-500, -300)
        b.bouger(200, 100)
        for bouton in (1, 2, 1):
            b.clic(bouton)
        for c in 'ls':
            b.touche(T.hid_car(c)[0])
        for h in (T.HID_ENTREE, HID_ECHAP, 0x2B, 0x52):
            b.touche(h)
        b.touche(T.hid_car('s')[0], (0xE0,))
        b.cpu.uart_rx.extend(b'LS\r')
        b.images(420)
        self.ok('%s : plus aucun accès à la microSD (octets, commandes, secteurs) malgré souris, touches et UART' % titre, releve(card) == self.releve_arret,
                'à l\'écran : %s ; ensuite : %s (dont %d secteurs écrits)' % (self.releve_arret, releve(card), ecritures(card, self.releve_arret[2])))
        self.ok('%s : l\'écran ne change plus (pas de pointeur, pas de menu)' % titre, np.array_equal(avant, b.ecran565()), '%d pixels changés' % (avant != b.ecran565()).sum())
        neuf = b.uart()[u:]
        self.ok('%s : pas de retour au moniteur (GFX_DISP = 1, rien sur l\'UART)' % titre, b.etat_affichage()['disp'] & 3 == 1 and not neuf.strip(), repr(neuf[-80:]))

    def arret_complet(self, max_images=200, agiter=True):
        k = self.attendre_arret(max_images)
        self.verifier_texte_arret()
        if agiter:
            self.rien_apres()
        return k

    def sain(self, titre):
        self.banc.images(2)
        self.carte_finale_ok(titre)

    def redemarrer(self):
        """S1 : le processeur repart de zéro mais ses mémoires gardent leur contenu (comme sur la carte : les variables du moniteur, dont SD_OK et FS_OK, restent) ;
        la carte graphique repart de zéro, la microSD garde son contenu ; on ne tape RIEN : le moniteur lance IRCHYS.IMX tout seul."""
        b = self.banc
        card = b.card
        card.stream, card.out, card.wmode, card.cmdbuf, card.cs = None, [], 0, [], False
        b.gfx = BA.CA.fabriquer(B8.GfxCardRapide, None)
        ancien = b.cpu

        class Reset(B8.SessionRapide):
            def wait_prompt(self, *a, **kw):
                if not getattr(self, 'memoires', False):         # avant la première instruction du moniteur : les mémoires d'avant S1
                    self.memoires = True
                    self.cpu.mem[:] = ancien.mem[:]
                    self.cpu.vram[:] = ancien.vram[:]
                    ctypes.memmove(self.cpu._sdram, ancien._sdram, ctypes.sizeof(ancien._sdram))
                super().wait_prompt(*a, **kw)
        b.s = Reset(os.path.join(BA.IM1, 'monitor_uart.hex'), card, gfx=b.gfx, timing='nouveau')
        b.cpu = b.s.cpu
        b.cpu.sd_timing = True
        b.pos_uart = 0
        b.lignes_vues = 0
        self.zone = None
        b.souris(0, 0, 0)
        for _ in range(900):
            b.images(1)
            if b.etat_affichage()['disp'] & 3 == 1:
                break
        ok = b.etat_affichage()['disp'] & 3 == 1
        self.ok('reset (S1) : le moniteur relance IRCHYS.IMX', ok, 'pas d\'image F16 ; UART %r' % b.uart()[-200:])
        if not ok:
            raise S8.Bloque('pas de redémarrage')
        self.apres_demarrage('reset : Irchystem repart, le Terminal montre son invite')

    def apres_demarrage(self, titre):
        self.banc.images(60)
        self.p = self.pointeur_mesure()
        if self.p:
            self.vers(1270, 712)
        st = self.attendre_invite(400)
        self.ok(titre, st.ok and not self.forme_arret(), str(st.lignes[:4]))
        if not st.ok:
            raise S8.Bloque('pas d\'invite')

    def vers_moniteur(self, max_images=200):
        for k in range(1, max_images + 1):
            self.banc.images(1)
            if self.banc.etat_affichage()['disp'] & 3 == 0:
                return k
        return None

    def au_moniteur(self, max_images=200, titre='« Quitter Irchystem » : retour au moniteur'):
        u = len(self.banc.uart())
        k = self.vers_moniteur(max_images)
        self.ok(titre, k is not None, 'toujours l\'image F16 après %d images' % max_images)
        if k is None:
            raise S8.Bloque('pas de retour au moniteur')
        self.banc.images(60)
        self.ok('...l\'invite « > » du moniteur', self.banc.uart().rstrip().endswith('>'), repr(self.banc.uart()[u:][-80:]))
        return k

    def moniteur_repart(self):
        u = len(self.banc.uart())
        self.banc.cpu.uart_rx.extend(b'LS\r')
        self.banc.images(120)
        ls = self.banc.uart()[u:]
        self.ok('...la microSD répond au moniteur (LS)', 'IRCHYS.IMX' in ls, repr(ls[-200:]))
        self.banc.cpu.uart_rx.extend(b'RUN IRCHYS.IMX\r')
        self.banc.images(500)
        self.ok('...RUN IRCHYS.IMX repart', self.banc.etat_affichage()['disp'] & 3 == 1, repr(self.banc.uart()[-200:]))

    # ---------------------------------------------------------------- l'éditeur
    def editer(self, fichier, contenu, frappe='Z'):
        """Ouvre `fichier` (dont la première ligne est `contenu`) et, si `frappe`, tape au début : le texte est modifié. Rend la zone de sa fenêtre."""
        self.activer_terminal()
        self.taper_t('edit ' + fichier)
        self.entree_t()
        for _ in range(300):
            self.banc.images(3)
            o = self.editeur_devant()
            if o and o['lignes'][0].rstrip() == contenu:
                break
        else:
            self.ok('(préparation) « edit %s » ouvre l\'éditeur' % fichier, False, 'écran du Terminal : %s' % self.lt()[0][-4:])
            raise S8.Bloque('l\'éditeur ne s\'ouvre pas')
        self.banc.images(6)
        if frappe:
            for c in frappe:
                self.cle(c)
            self.banc.images(6)
            o = self.editeur_devant()
            self.ok('(préparation) %s est modifié' % fichier, o is not None and o['lignes'][0].rstrip() == frappe + contenu, o and repr(o['lignes'][0]))
        return self.zone

    def editeur_devant(self):
        """L'écran de l'éditeur dont la fenêtre est entière (celle de devant) ; None."""
        self.zone = None
        return self.lire()

    def question_de(self):
        """(la question est là ?, la première ligne du texte de l'éditeur de devant)"""
        o = self.editeur_devant()
        if o is None:
            return False, None
        return QUESTION in o['etat']['brut'] or QUESTION in o['etat']['msg'], o['lignes'][0].rstrip()

    def attendre_question(self, titre, contenu=None, max_images=120):
        for _ in range(max_images // 3):
            q, l = self.question_de()
            if q and (contenu is None or l == contenu):
                break
            self.banc.images(3)
        o = self.editeur_devant()
        self.ok(titre, q and (contenu is None or l == contenu),
                'pas d\'éditeur entier à l\'écran' if o is None else 'ligne d\'état %r, 1re ligne %r' % (o['etat']['brut'], l))
        if not q:
            raise S8.Bloque('l\'éditeur ne pose pas sa question')
        return l

    def toujours_en_attente(self, titre, images=300):
        """`images` images plus tard : toujours le bureau, la question, rien d'écrit sur la carte."""
        w = ecritures(self.banc.card)
        self.banc.images(images)
        dispo = self.banc.etat_affichage()['disp'] & 3 == 1 and not self.forme_arret()
        self.ok('%s : %d images plus tard, l\'arrêt attend toujours (ni écran d\'arrêt, ni moniteur)' % (titre, images), dispo, str(self.banc.etat_affichage()))
        if not dispo:
            raise S8.Bloque('l\'arrêt n\'a pas attendu')
        self.ok('%s : ...la question est toujours là' % titre, self.question_de()[0], '')
        self.ok('%s : ...rien n\'a été écrit sur la carte' % titre, ecritures(self.banc.card) == w, '%d secteurs' % (ecritures(self.banc.card) - w))

    def pas_d_arret(self, titre, images=200):
        self.banc.images(images)
        bon = self.banc.etat_affichage()['disp'] & 3 == 1 and not self.forme_arret()
        self.ok('%s : %d images plus tard, le bureau est là, aucun arrêt' % (titre, images), bon, str(self.banc.etat_affichage()))
        if not bon:
            raise S8.Bloque('arrêt non voulu')

    def terminal_marche(self, titre):
        self.activer_terminal()
        r = self.cmd('echo ici')
        self.ok('%s : le bureau marche normalement (le Terminal répond)' % titre, r.sortie == ['ici'], str(r.sortie))

    def contenu(self, nom):
        return SD8.mtype(self.banc.carte_finale(), nom)


def pret(e):
    e.boot_t()
    return e


# ====================================================================================================== S100
def _s100(e, lance):
    """Le tronc commun de S100a et S100b : un témoin, un sourd, une écriture, l'arrêt demandé par lance(e), l'écran, la carte, le reset."""
    e.fen('t', 0)
    e.fen('s', 1)
    e.cmd('echo garde > G.TXT')
    u = e.marque_uart()
    # le délai entre le FERMER vu par le sourd et l'écran d'arrêt : lance(e) fait lui-même avancer des images (clic, pointeur), on les compte toutes, une par une
    banc, vrai, t = e.banc, e.banc.images, dict(n=0, fermer=None, ecran=None)

    def images(n=1):
        for _ in range(n):
            vrai(1)
            t['n'] += 1
            if t['fermer'] is None and e.n_um('FERMER', 's', '1', depuis=u):
                t['fermer'] = t['n']
            if t['fermer'] is not None and t['ecran'] is None and e.forme_arret():
                t['ecran'] = t['n']
    banc.images = images
    try:
        lance(e)
        e.attendre_arret(200)
    finally:
        banc.images = vrai
    d = None if t['fermer'] is None or t['ecran'] is None else t['ecran'] - t['fermer']
    e.ok('le programme sourd reçoit FERMER puis est arrêté de force après 60 images (57 à 65 entre son FERMER et l\'écran)', d is not None and 57 <= d <= 65,
         'images entre FERMER et l\'écran : %s' % d)
    e.note('écran d\'arrêt %s images après le FERMER du sourd' % d)
    e.ok('le témoin reçoit FERMER et finit', e.n_um('FERMER', 't', '0', depuis=u) == 1 and e.n_um('FIN', 't', '0', depuis=u) == 1, str(e.banc.messages()[u:]))
    e.ok('le sourd n\'a pas fini de lui-même', not e.n_um('FIN', 's', '1'), '')
    e.verifier_texte_arret()
    e.rien_apres()
    e.sain(e.nom)
    e.egal('la carte garde G.TXT', e.contenu('G.TXT'), b'garde\n')
    e.redemarrer()
    e.egal('après le redémarrage, cat G.TXT', e.cmd('cat g.txt').sortie, ['garde'])
    e.sain(e.nom + ', après le redémarrage')


def S100a_menu(noyau):
    """S100 : « Éteindre » par le menu : écran d'arrêt exact, programmes finis, plus un accès à la microSD, fsck, reset."""
    e = pret(E11('S100a', noyau))
    _s100(e, lambda e: e.menu(ETEINDRE))
    return e


def S100b_commande(noyau):
    """S100 : la commande « eteindre » : mêmes vérifications."""
    e = pret(E11('S100b', noyau))
    _s100(e, lambda e: e.commande_eteindre())
    return e


def S100c_argument(noyau):
    """S100 : « eteindre x » : « trop d'arguments », code 2, rien ne s'éteint ; aucun programme ne reçoit FERMER."""
    e = pret(E11('S100c', noyau))
    e.fen('t', 0)
    u = e.marque_uart()
    r = e.cmd('eteindre x')
    e.ok('eteindre x : « trop d\'arguments »', len(r.sortie) == 1 and 'trop d\'arguments' in r.sortie[0], str(r.sortie))
    e.egal('...code 2', e.code(), 2)
    e.pas_d_arret('eteindre x')
    e.ok('...le témoin n\'a pas reçu FERMER', not e.n_um('FERMER', depuis=u), str(e.banc.messages()[u:]))
    return e


def S100d_aide(noyau):
    """S100 : « aide » cite eteindre dans la liste courte ; « aide eteindre » a sa section (l'AIDE.TXT de --apps)."""
    aide = open(os.path.join(T.CFG['apps'], 'AIDE.TXT'), 'rb').read()
    e = pret(E11('S100d', noyau, aide=False, fichiers=[('f', 'AIDE.TXT', aide)]))
    e.efface()
    e.taper_t('aide')
    e.entree_t()
    e.attendre_invite(600)
    l = e.lt()[0]
    e.ok('aide : la liste courte contient « eteindre »', any('eteindre' in x for x in l[1:]), str(l))
    e.ok('AIDE.TXT a une section « @eteindre »', b'@eteindre' in aide, '')
    r = e.cmd('aide eteindre', max_images=600)
    e.ok('aide eteindre : la section est affichée', r.sortie and 'eteindre' in ' '.join(r.sortie) and not any('inconnu' in x or 'pas d\'aide' in x for x in r.sortie), str(r.sortie))
    return e


def S100e_menu_plein(noyau):
    """S100 : DEMARRE.TXT de 30 lignes, et d'autres programmes sur la carte : 15 programmes et « Suite... » (rapport 33), puis « Quitter Irchystem », puis « Éteindre » ; le menu près du bas reste à l'écran."""
    e = E11('S100e', noyau)
    tmp = e.img + '.plein'
    with open(tmp, 'wb') as fh:
        fh.write(''.join('L%02d=ABSENT.IRX\r\n' % k for k in range(1, 31)).encode())
    SD8._mt('mcopy', '-D', 'o', '-i', e.img, tmp, '::DEMARRE.TXT')
    e.recharger()
    e.banc.souris(0, 0, 0)
    e.banc.images(1)
    e.banc.demarrer(max_images=900)
    e.banc.images(30)
    e.p = e.pointeur_mesure()
    for xy, nom in (((100, 40), 'en haut à gauche'), ((1270, 712), 'au coin bas droit')):
        e.ouvrir_menu(xy)
        img = e.banc.ecran565()
        pos = {t: E.trouver_texte(img, t) for t in ('L01', 'L15', 'L16', 'Suite...', QUITTER, ETEINDRE)}
        e.ok('menu %s : L01 à L15, « Suite... », pas L16' % nom, bool(pos['L01'] and pos['L15'] and pos['Suite...']) and not pos['L16'], str(pos))
        e.ok('menu %s : « Quitter Irchystem » après « Suite... »' % nom, bool(pos[QUITTER] and pos['Suite...']) and pos[QUITTER][0][1] == pos['Suite...'][0][1] + 18, str(pos))
        e.ok('menu %s : « Éteindre » sur une ligne de plus, après « Quitter Irchystem », entière à l\'écran' % nom,
             bool(pos[ETEINDRE] and pos[QUITTER]) and pos[ETEINDRE][0][1] == pos[QUITTER][0][1] + 18, str(pos))
        e.banc.touche(HID_ECHAP)
        e.banc.images(6)
    return e


def S100f_deux_fois(noyau):
    """S100 : « Éteindre » avec le seul Terminal ; reset ; puis « eteindre » : on peut éteindre et rallumer deux fois."""
    e = pret(E11('S100f', noyau))
    e.menu(ETEINDRE)
    e.arret_complet(agiter=False)
    e.redemarrer()
    e.commande_eteindre()
    e.arret_complet(agiter=False)
    e.sain('S100f')
    return e


def S100g_carte_retiree(noyau):
    """S100 : la microSD retirée puis remise pendant l'écran d'arrêt, puis S1 : Irchystem repart (le noyau a fait oublier au moniteur que la carte était prête)."""
    e = pret(E11('S100g', noyau))
    e.cmd('echo garde > G.TXT')
    e.menu(ETEINDRE)
    e.arret_complet(agiter=False)
    card = e.banc.card
    avant = releve(card)
    retirer(card)
    e.banc.images(60)
    remettre(card)
    e.banc.images(60)
    e.egal('carte retirée puis remise : le noyau arrêté n\'y touche pas', releve(card), avant)
    card.execute([0x51, 0, 0, 0, 0, 0xFF])
    e.ok('(préparation) la carte remise ne répond à aucune lecture avant CMD0', card.out == [], str(card.out[:4]))
    card.spi = True
    card.execute([0x51, 0, 0, 0, 0, 0xFF])
    e.ok('(préparation) ...et la refuse avant ACMD41', card.out == [0xFF, 0x05], str(card.out[:4]))
    card.spi, card.out, card.refus = False, [], 0
    e.redemarrer()
    e.ok('la carte a été initialisée de nouveau (CMD0, ACMD41), aucune lecture envoyée trop tôt', card.spi and not card.idle and card.refus == 0,
         'spi %s, idle %s, %d refus' % (card.spi, card.idle, card.refus))
    e.egal('après le redémarrage, cat G.TXT', e.cmd('cat g.txt').sortie, ['garde'])
    e.cmd('echo encore > H.TXT')
    e.egal('...et on peut de nouveau écrire', e.contenu('H.TXT'), b'encore\n')
    e.sain('S100g')
    return e


# ====================================================================================================== S101
A = b'fichier A\nfin A\n'
B = b'fichier B\nfin B\n'


def _editeur(nom, noyau, temoin=True):
    e = pret(E11(nom, noyau, fichiers=[('f', 'A.TXT', A), ('f', 'B.TXT', B)]))
    if temoin:
        e.fen('t', 0)
    return e


def S101a_attend_echap_n(noyau):
    """S101 : éditeur modifié : la question, l'arrêt attend ; les autres fenêtres restent ; Échap annule ; puis n : écran d'arrêt, fichier inchangé."""
    e = _editeur('S101a', noyau)
    z = e.editer('a.txt', 'fichier A')
    e.activer_terminal()                     # l'éditeur n'est pas devant quand on éteint
    u = e.marque_uart()
    e.menu(ETEINDRE)
    e.attendre_question('« Éteindre » : l\'éditeur passe devant et demande « Enregistrer ? o / n / Échap »', 'Zfichier A')
    e.toujours_en_attente('arrêt demandé', 400)
    e.ok('le témoin n\'a pas reçu FERMER', not e.n_um('FERMER', depuis=u), str(e.banc.messages()[u:]))
    e.ok('sa fenêtre est toujours à l\'écran', int((e.banc.ecran565() == 0xF800).sum()) > 2000, '')
    e.terminal_marche('pendant l\'attente')
    e.activer_zone(z)
    e.cle('ECHAP', attente=10)
    o = e.editeur_devant()
    e.ok('Échap : la question disparaît, on revient au texte, toujours modifié', o is not None and not e.question_de()[0] and o['lignes'][0].rstrip() == 'Zfichier A',
         o and o['etat']['brut'])
    e.pas_d_arret('après Échap', 200)
    e.cle('y', attente=8)
    o = e.editeur_devant()
    e.ok('...le texte se tape de nouveau', o is not None and o['lignes'][0].rstrip() == 'Zyfichier A', o and repr(o['lignes'][0]))
    e.ok('...aucun programme fermé', not e.n_um('FERMER', depuis=u), str(e.banc.messages()[u:]))
    e.menu(ETEINDRE)
    e.attendre_question('« Éteindre » de nouveau : la question revient (la marque est restée)', 'Zyfichier A')
    e.cle('n', attente=4)
    e.arret_complet(200)
    e.egal('n : A.TXT est inchangé', e.contenu('A.TXT'), A)
    e.ok('n : le témoin a reçu FERMER à l\'étape 2 et a fini', e.n_um('FIN', 't', '0') == 1, str(e.banc.messages()[u:]))
    e.sain('S101a')
    return e


def S101b_oui(noyau):
    """S101 : par la commande « eteindre » : elle rend 0 sans rien écrire, redemander renvoie la question ; o : enregistre puis éteint."""
    e = _editeur('S101b', noyau)
    e.editer('a.txt', 'fichier A')
    e.activer_terminal()
    e.efface()
    e.commande_eteindre()
    e.attendre_question('« eteindre » : l\'éditeur passe devant et demande', 'Zfichier A')
    e.toujours_en_attente('« eteindre »', 200)
    e.activer_terminal()
    r = e.cmd('echo $?', efface=False)
    e.egal('« eteindre » a rendu 0', r.sortie, ['0'])
    l = e.lt()[0]
    i = max((k for k, x in enumerate(l) if x == T.INVITE + ' eteindre'), default=None)
    e.egal('« eteindre » n\'écrit rien', None if i is None else l[i + 1], T.INVITE + ' echo $?')
    e.commande_eteindre()
    e.attendre_question('redemander pendant l\'attente : l\'éditeur revient devant avec la question', 'Zfichier A')
    e.cle('o', attente=4)
    e.arret_complet(300)
    e.egal('o : A.TXT est enregistré', e.contenu('A.TXT'), b'Z' + A)
    e.sain('S101b')
    return e


def S101c_autre_bureau(noyau):
    """S101 : l'éditeur est sur le bureau 1, on éteint depuis le bureau 2 (puis 4) : le noyau va sur son bureau et le met devant."""
    e = _editeur('S101c', noyau, temoin=False)
    e.editer('a.txt', 'fichier A')
    for bureau, reponse in (('2', 'ECHAP'), ('4', 'o')):
        e.activer_terminal()
        e.efface()
        e.taper_t('bureau ' + bureau)
        e.entree_t()
        e.banc.images(30)
        e.ok('(préparation) bureau %s : ni l\'éditeur ni le Terminal à l\'écran' % bureau, e.editeur_devant() is None and not e.lt()[1], '')
        e.menu(ETEINDRE)
        e.attendre_question('« Éteindre » depuis le bureau %s : on revient sur le bureau de l\'éditeur, devant, avec la question' % bureau, 'Zfichier A')
        if reponse == 'ECHAP':
            e.toujours_en_attente('bureau %s' % bureau, 200)
            e.cle('ECHAP', attente=10)
            e.pas_d_arret('Échap depuis le bureau %s' % bureau)
        else:
            e.cle(reponse, attente=4)
    e.arret_complet(300, agiter=False)
    e.egal('A.TXT est enregistré', e.contenu('A.TXT'), b'Z' + A)
    e.sain('S101c')
    return e


def S101d_deux_editeurs(noyau):
    """S101 : deux éditeurs modifiés : un à la fois ; o au premier, Échap au second : le premier reste fermé et enregistré ; puis n."""
    e = _editeur('S101d', noyau)
    za = e.editer('a.txt', 'fichier A')
    zb = e.editer('b.txt', 'fichier B', 'W')
    e.activer_terminal()
    u = e.marque_uart()
    e.menu(ETEINDRE)
    premier = e.attendre_question('« Éteindre » : un des deux éditeurs demande')
    nom1, zone_autre = ('A', zb) if premier == 'Zfichier A' else ('B', za)
    nom2 = 'B' if nom1 == 'A' else 'A'
    zone1 = e.zone
    attendu2 = 'Wfichier B' if nom2 == 'B' else 'Zfichier A'
    e.toujours_en_attente('deux éditeurs', 200)
    e.activer_zone(zone_autre, autres=[zone1])
    o = e.editeur_devant()
    e.ok('pendant ce temps, l\'autre éditeur n\'est pas interrogé', o is not None and o['lignes'][0].rstrip() == attendu2 and not e.question_de()[0],
         o and (o['lignes'][0], o['etat']['brut']))
    e.activer_zone(zone1, autres=[zone_autre])
    if not e.question_de()[0]:
        e.ok('retour au premier : sa question est toujours là', False, str(e.editeur_devant() and e.editeur_devant()['etat']))
        raise S8.Bloque('question perdue')
    e.cle('o', attente=4)
    e.attendre_question('o au premier : l\'autre éditeur demande à son tour', attendu2)
    contenu = {'A': b'Z' + A, 'B': b'W' + B}
    origine = {'A': A, 'B': B}
    e.egal('le premier (%s.TXT) est enregistré' % nom1, e.contenu(nom1 + '.TXT'), contenu[nom1])
    e.cle('ECHAP', attente=10)
    e.pas_d_arret('Échap au second')
    o = e.editeur_devant()
    e.ok('...le second reste ouvert, avec son texte', o is not None and o['lignes'][0].rstrip() == attendu2, o and repr(o['lignes'][0]))
    e.ok('...le témoin n\'a pas été fermé', not e.n_um('FERMER', depuis=u), str(e.banc.messages()[u:]))
    e.menu(ETEINDRE)
    e.attendre_question('« Éteindre » de nouveau : seul le second demande (le premier est resté fermé)', attendu2)
    e.cle('n', attente=4)
    e.arret_complet(300, agiter=False)
    e.egal('n : %s.TXT est inchangé' % nom2, e.contenu(nom2 + '.TXT'), origine[nom2])
    e.egal('%s.TXT reste enregistré' % nom1, e.contenu(nom1 + '.TXT'), contenu[nom1])
    e.sain('S101d')
    return e


def S101e_carte_pleine(noyau):
    """S101 : carte pleine : o échoue, l'éditeur reste, l'arrêt est annulé (arret(0)) ; le fichier est intact."""
    # Z.TXT : la 33e entrée de la racine. Avec 32 tout juste (TERMINAL.BK2, rapport 16), ses deux clusters de 512 octets sont pleins, et le mcopy de
    # remplir_jusqu_a() ne peut plus inscrire PLEIN.BIN : il laisse des clusters perdus, que fsck.fat trouve à la fin.
    e = E11('S101e', noyau, fichiers=[('f', 'A.TXT', A), ('f', 'Z.TXT', b'z')], spc=1, size_mb=8)
    MD.remplir_jusqu_a(e.img, 0)
    e.recharger()
    pret(e)
    e.fen('t', 0)
    e.editer('a.txt', 'fichier A')
    u = e.marque_uart()
    e.menu(ETEINDRE)
    e.attendre_question('« Éteindre » : la question', 'Zfichier A')
    e.cle('o', attente=4)
    msg = e.attendre_message('erreur', 1500)
    e.ok('o sur la carte pleine : « erreur : carte pleine », l\'éditeur reste ouvert', msg == 'erreur : carte pleine', 'message : %r' % (msg or getattr(e, 'dernier_msg', None)))
    e.pas_d_arret('enregistrement raté', 300)
    e.ok('...le témoin n\'a pas été fermé', not e.n_um('FERMER', depuis=u), str(e.banc.messages()[u:]))
    e.egal('...A.TXT est intact', e.contenu('A.TXT'), A)
    e.cle('q', True, attente=8)
    e.ok('Ctrl+Q ensuite : la question', e.question_de()[0], '')
    e.cle('n', attente=4)
    e.pas_d_arret('l\'arrêt avait été annulé par l\'éditeur : le fermer (n) n\'éteint pas', 250)
    e.ok('...le témoin est toujours là', not e.n_um('FERMER', depuis=u), str(e.banc.messages()[u:]))
    e.sain('S101e')
    return e


def S101f_marque_editeur(noyau):
    """S101 : texte pas modifié ou enregistré : pas de question ; fermé sans arrêt demandé : rien ; modifié, dans une recherche : la question."""
    e = _editeur('S101f', noyau, temoin=False)
    e.editer('a.txt', 'fichier A', '')
    e.editer('b.txt', 'fichier B', 'W')
    e.cle('s', True, attente=30)
    e.egal('(préparation) B enregistré', e.contenu('B.TXT'), b'W' + B)
    e.menu(ETEINDRE)
    k = e.attendre_arret(120, 'un éditeur pas modifié et un enregistré : écran d\'arrêt sans question')
    e.ok('...sans attendre de réponse', k <= 90, '%d images' % k)
    e.redemarrer()
    e.editer('a.txt', 'fichier A')
    e.cle('q', True, attente=8)
    e.cle('n', attente=4)
    e.fermee(120)
    e.pas_d_arret('éditeur modifié fermé par Ctrl+Q puis n, sans arrêt demandé', 150)
    e.editer('b.txt', 'Wfichier B', '')
    e.cle('x', attente=6)
    e.cle('f', True, attente=6)              # Ctrl+F : la ligne d'état attend le texte à chercher
    e.menu(ETEINDRE)
    e.attendre_question('« Éteindre » pendant une recherche dans un texte modifié : la question', 'xWfichier B')
    e.cle('n', attente=4)
    e.arret_complet(300, agiter=False)
    e.sain('S101f')
    return e


# ====================================================================================================== S102
def S102a_quitter(noyau):
    """S102 : « Quitter Irchystem » avec un texte modifié : attente, Échap ; puis o : enregistré et retour au moniteur."""
    e = _editeur('S102a', noyau)
    e.editer('a.txt', 'fichier A')
    u = e.marque_uart()
    e.menu(QUITTER)
    e.attendre_question('« Quitter » : la question', 'Zfichier A')
    e.toujours_en_attente('« Quitter »', 400)
    e.ok('le témoin n\'a pas reçu FERMER', not e.n_um('FERMER', depuis=u), str(e.banc.messages()[u:]))
    e.cle('ECHAP', attente=10)
    e.pas_d_arret('Échap annule « Quitter »')
    e.menu(QUITTER)
    e.attendre_question('« Quitter » de nouveau : la question', 'Zfichier A')
    e.cle('o', attente=2)
    e.au_moniteur(400)
    e.ok('le témoin a reçu FERMER et a fini', e.n_um('FIN', 't', '0') == 1, str(e.banc.messages()[u:]))
    e.egal('o : A.TXT est enregistré', e.contenu('A.TXT'), b'Z' + A)
    e.sain('S102a')
    e.moniteur_repart()
    return e


def S102b_la_derniere_compte(noyau):
    """S102 : « Éteindre » puis « Quitter » pendant l'attente : moniteur ; puis « Quitter » suivi d'« Éteindre » : écran d'arrêt."""
    e = _editeur('S102b', noyau, temoin=False)
    e.editer('a.txt', 'fichier A')
    e.menu(ETEINDRE)
    e.attendre_question('« Éteindre » : la question', 'Zfichier A')
    e.menu(QUITTER)
    e.attendre_question('« Quitter » pendant l\'attente : la question est toujours là', 'Zfichier A')
    e.cle('n', attente=2)
    e.au_moniteur(300, 'la dernière demande (« Quitter ») compte : moniteur')
    e.moniteur_repart()
    e.apres_demarrage('(préparation) Irchystem est reparti')
    e.editer('a.txt', 'fichier A')
    e.menu(QUITTER)
    e.attendre_question('« Quitter » : la question', 'Zfichier A')
    e.menu(ETEINDRE)
    e.attendre_question('« Éteindre » pendant l\'attente : la question est toujours là', 'Zfichier A')
    e.cle('n', attente=4)
    e.arret_complet(300, agiter=False)
    e.sain('S102b')
    return e


def S102c_quitter_sans_texte(noyau):
    """S102 : « Quitter » sans rien de marqué : comme avant : témoin fini, sourd arrêté après 60 images, moniteur."""
    e = pret(E11('S102c', noyau))
    e.fen('t', 0)
    e.fen('s', 1)
    e.menu(QUITTER)
    k = e.au_moniteur(150)
    e.ok('en 90 images au plus', k <= 90, '%d' % k)
    e.ok('témoin fini, sourd fermé de force', e.n_um('FIN', 't', '0') == 1 and e.n_um('FERMER', 's', '1') == 1 and not e.n_um('FIN', 's', '1'), str(e.um()))
    e.sain('S102c')
    e.moniteur_repart()
    return e


# ====================================================================================================== S103
def S103a_codes_sans_arret(noyau):
    """S103 : version() = 0x0F04 ; arret() sans arrêt demandé : -10 et 0 ; les codes seuls n'éteignent rien."""
    e = pret(E11('S103a', noyau))
    e.vide_prog('c')
    v = e.um('VERSION')
    e.egal('version() = 0x0F04', '0x%04X' % (int(v[-1][0]) & 0xFFFF) if v else None, '0x0F04')
    for mot, veut, quoi in (('ANNULE_RIEN', -10, 'arret(0) sans demande'), ('AUTRE4', -10, 'arret(4)'), ('AUTRE_M1', -10, 'arret(-1)'), ('AUTRE100', -10, 'arret(100)'),
                            ('LAISSE_SANS_MARQUE', 0, 'arret(3) sans marque'), ('RETIENS', 0, 'arret(2)'), ('RETIENS2', 0, 'arret(2) deux fois'), ('LAISSE', 0, 'arret(3)'),
                            ('ANNULE_RIEN2', -10, 'arret(0) après les marques')):
        e.egal('%s rend %d' % (quoi, veut), e.rendu(mot), veut)
    e.pas_d_arret('les codes seuls n\'éteignent rien', 60)
    return e


def S103b_etapes(noyau):
    """S103 : étape 1 : arret(1) rend 0 (deux fois : FERMER renvoyé), arret(0) 0 puis -10 ; deux marqués, un à la fois ; étape 2 : -9, -10, pas de lancement."""
    e = pret(E11('S103b', noyau))
    e.fen('m', 0)
    e.fen('x', 2)
    u = e.marque_uart()
    e.vide_prog('u')
    e.egal('arret(1) rend 0 et rend la main tout de suite', e.rendu('ETEINT', depuis=u), 0)
    e.ok('...le marqué reçoit FERMER', e.attendre_um('FERMER', 'm', '0', depuis=u), str(e.banc.messages()[u:]))
    mots = [x[1] for x in e.banc.messages()[u:] if x and x[0] == 'ESSARR']
    e.ok('...après que arret(1) a rendu la main (l\'arrêt commence à l\'image suivante)', 'ETEINT' in mots and 'FERMER' in mots and mots.index('ETEINT') < mots.index('FERMER'), str(mots))
    e.pas_d_arret('le marqué ne répond pas : on attend sans limite', 400)
    e.ok('...les autres programmes ne reçoivent pas FERMER', not e.n_um('FERMER', 'x', '2', depuis=u), str(e.banc.messages()[u:]))
    u2 = e.marque_uart()
    e.vide_prog('u')
    e.egal('arret(1) pendant l\'étape 1 rend 0', e.rendu('ETEINT', depuis=u2), 0)
    e.ok('...et renvoie FERMER au programme attendu', e.attendre_um('FERMER', 'm', '0', depuis=u2), str(e.banc.messages()[u2:]))
    u3 = e.marque_uart()
    e.vide_prog('a')
    e.egal('arret(0) à l\'étape 1 rend 0', e.rendu('ANNULE', depuis=u3), 0)
    u4 = e.marque_uart()
    e.vide_prog('a')
    e.egal('arret(0) de nouveau rend -10', e.rendu('ANNULE', depuis=u4), -10)
    e.pas_d_arret('annulé', 100)
    # deux marqués : un à la fois
    e.fen('m', 1)
    u = e.marque_uart()
    e.vide_prog('u')
    e.ok('deux marqués : l\'un reçoit FERMER', e.attendre_um('FERMER', depuis=u), str(e.banc.messages()[u:]))
    e.banc.images(150)
    f = e.um('FERMER', depuis=u)
    e.ok('...un seul des deux', len(f) == 1 and f[0][0] == 'm', str(f))
    if len(f) != 1 or f[0][0] != 'm':
        raise S8.Bloque('pas un seul FERMER à un marqué')
    premier = f[0][1]
    second = '1' if premier == '0' else '0'
    u2 = e.marque_uart()
    e.cle('l', attente=4)                    # les touches vont à la fenêtre active : ce doit être celle que le noyau attend
    e.ok('le programme attendu est la fenêtre active (il reçoit la touche « l ») et arret(3) rend 0', e.attendre_um('LAISSE', depuis=u2) and e.rendu('LAISSE', depuis=u2) == 0, str(e.banc.messages()[u2:]))
    e.ok('il n\'est plus marqué : le noyau passe au suivant', e.attendre_um('FERMER', 'm', second, depuis=u2), str(e.banc.messages()[u2:]))
    e.ok('...aucun autre programme fermé entre-temps', not e.n_um('FERMER', 'x', '2', depuis=u), '')
    u3 = e.marque_uart()
    e.cle('o', attente=4)
    e.ok('le second finit (marqué, fin normale) : étape 2', e.attendre_um('ETAPE2_ETEINT', depuis=u3), str(e.banc.messages()[u3:]))
    e.egal('étape 2 : arret(1) rend -9', e.rendu('ETAPE2_ETEINT', depuis=u3), -9)
    e.egal('étape 2 : arret(0) rend -10 (on ne peut plus annuler)', e.rendu('ETAPE2_ANNULE', depuis=u3), -10)
    e.attendre_um('ETAPE2_LANCER', depuis=u3)
    r = e.rendu('ETAPE2_LANCER', depuis=u3)
    e.ok('étape 2 : lancer() est refusé (valeur négative)', r is not None and r < 0, str(r))
    e.ok('étape 2 : FERMER à toutes les fenêtres (le premier aussi)', e.n_um('FERMER', 'm', premier, depuis=u3) == 1, str(e.banc.messages()[u3:]))
    e.arret_complet(200, agiter=False)
    e.ok('...le programme lancé pendant l\'étape 2 n\'a pas démarré', not e.n_um('RIEN', depuis=u3), '')
    e.sain('S103b')
    return e


def S103c_la_marque_disparait(noyau):
    """S103 : un programme qui finit sans enlever sa marque, puis un marqué arrêté de force : l'arrêt n'attend plus personne."""
    e = pret(E11('S103c', noyau))
    u = e.marque_uart()
    e.vide_prog('k')
    e.egal('(préparation) arret(2) rend 0', e.rendu('RETIENS', depuis=u), 0)
    e.fen('m', 0)
    place = e.um('PLACE')[-1][0]
    u = e.marque_uart()
    e.vide_prog('f ' + place)
    e.egal('(préparation) terminer(p, 1) sur le marqué rend 0', e.rendu('TUE', depuis=u), 0)
    e.banc.images(10)
    e.menu(ETEINDRE)
    k = e.attendre_arret(150, 'plus de marque : écran d\'arrêt sans attendre')
    e.ok('...en 90 images au plus', k <= 90, '%d' % k)
    e.sain('S103c')
    return e


def devant_essarr(e, slot):
    """Un clic dans la fenêtre d'ESSARR de la place `slot` : elle devient active."""
    e.vers(760 + 200 * (slot & 1) + 75, 420 + 100 * (slot >> 1) + 45)
    e.banc.images(2)
    e.banc.clic(1)
    e.banc.images(6)
    e.vers(1270, 712)
    e.banc.images(4)


def nouveau_terminal(e):
    """Après une annulation à l'étape 2 : le Terminal a été fermé, on en relance un par le menu du fond (sa place dans la cascade est cherchée)."""
    e.menu('Terminal')
    for _ in range(100):
        e.banc.images(4)
        for n in range(30):
            e.x0, e.y0 = 40 + 24 * n + 5, 40 + 24 * n + 22
            lignes, cur, _anom = e.lt()
            if e._invite(lignes, cur):
                e.ok('le menu relance un Terminal (lancer() est de nouveau permis)', True)
                e.sorties_vues = 0
                return
    e.ok('le menu relance un Terminal (lancer() est de nouveau permis)', False, 'pas d\'invite à l\'écran')
    raise S8.Bloque('pas de nouveau Terminal')


def S103h_marque_a_l_etape_2(noyau):
    """S103 : un programme qui se marque en recevant FERMER à l'étape 2 : attendu sans limite, arret(0) annule, puis « Éteindre » refait et il finit."""
    e = pret(E11('S103h', noyau))
    e.fen('y', 0)
    e.fen('t', 1)
    u = e.marque_uart()
    e.menu(ETEINDRE)
    e.ok('(préparation) étape 2 : le programme se marque en recevant FERMER', e.attendre_um('RETIENS_ETAPE2', depuis=u) and e.rendu('RETIENS_ETAPE2', depuis=u) == 0, str(e.um(depuis=u)))
    e.ok('...les autres programmes ont reçu FERMER', e.attendre_um('FIN', 't', '1', depuis=u), str(e.um(depuis=u)))
    e.pas_d_arret('marqué à l\'étape 2 : on l\'attend bien plus de 60 images', 600)
    devant_essarr(e, 0)
    u2 = e.marque_uart()
    e.cle('a', attente=4)
    e.ok('(préparation) il reçoit la touche « a »', e.attendre_um('ANNULE', depuis=u2), str(e.um(depuis=u2)))
    e.egal('arret(0) à l\'étape 2, un marqué la retient : rend 0', e.rendu('ANNULE', depuis=u2), 0)
    if e.rendu('ANNULE', depuis=u2) != 0:
        raise S8.Bloque('arret(0) refusé à l\'étape 2')
    e.pas_d_arret('annulé', 300)
    u2 = e.marque_uart()
    e.cle('a', attente=4)
    e.attendre_um('ANNULE', depuis=u2)
    e.egal('arret(0) de nouveau rend -10', e.rendu('ANNULE', depuis=u2), -10)
    nouveau_terminal(e)
    r = e.cmd('echo ici')
    e.ok('...le nouveau Terminal répond', r.sortie == ['ici'], str(r.sortie))
    u3 = e.marque_uart()
    e.fen('t', 1)
    e.ok('...un programme à fenêtre se relance', e.n_um('OUVERT', 't', '1', depuis=u3) == 1, '')
    devant_essarr(e, 0)
    u3 = e.marque_uart()
    e.cle('l', attente=4)
    e.attendre_um('LAISSE', depuis=u3)
    e.egal('(préparation) arret(3) : il n\'est plus marqué', e.rendu('LAISSE', depuis=u3), 0)
    e.pas_d_arret('enlever la marque après l\'annulation n\'éteint rien', 100)
    u = e.marque_uart()
    e.menu(ETEINDRE)
    e.ok('second essai : « Éteindre » marche de nouveau, il se marque encore à l\'étape 2', e.attendre_um('RETIENS_ETAPE2', depuis=u), str(e.um(depuis=u)))
    e.pas_d_arret('second essai, attendu', 300)
    devant_essarr(e, 0)
    u = e.marque_uart()
    e.cle('o', attente=0)
    k = e.attendre_arret(150, 'second essai : il finit, l\'écran d\'arrêt vient')
    e.ok('...en 90 images au plus', k <= 90, '%d' % k)
    e.ok('(préparation) il a bien fini de lui-même', e.n_um('FIN', 'y', '0', depuis=u) == 1, str(e.um(depuis=u)))
    e.verifier_texte_arret()
    e.rien_apres()
    e.sain('S103h')
    return e


def _editeur_etape_2(nom, noyau):
    """L'éditeur pas modifié ; la touche « Z » est tapée dans la même image que le clic sur « Éteindre » : il la lit avant FERMER, et se marque à l'étape 2."""
    e = pret(E11(nom, noyau, fichiers=[('f', 'NOTE.TXT', b'bonjour\n')]))
    e.editer('note.txt', 'bonjour', frappe='')
    e.ouvrir_menu()
    p = e.dans_menu(ETEINDRE)
    e.ok('(préparation) le menu a « Éteindre »', bool(p), '')
    if not p:
        raise S8.Bloque('pas de menu')
    e.vers(p[0] + 20, p[1] + 8)
    e.banc.images(4)
    h, maj = T.hid_car('Z')
    w = ecritures(e.banc.card)
    e.banc.cpu.souris(0, 0, 1)
    if maj:
        e.banc.cpu.touche(0xE1, True)
    e.banc.cpu.touche(h, True)
    e.banc.images(1)
    e.banc.cpu.touche(h, False)
    if maj:
        e.banc.cpu.touche(0xE1, False)
    e.banc.cpu.souris(0, 0, 0)
    e.banc.images(4)
    e.vers(1270, 712)
    e.attendre_question('étape 2 : l\'éditeur, modifié juste avant FERMER, pose sa question', contenu='Zbonjour')
    e.toujours_en_attente('marqué à l\'étape 2', 400)
    e.ok('...rien sur la carte depuis la demande', ecritures(e.banc.card) == w, '')
    return e


def S103h_editeur_echap(noyau):
    """S103 : le vrai éditeur, touche juste avant FERMER à l'étape 2 : Échap annule, le bureau remarche ; puis « Éteindre » redemande et « n » éteint."""
    e = _editeur_etape_2('S103hE', noyau)
    e.cle('ECHAP', attente=6)
    e.pas_d_arret('Échap : annulé', 300)
    e.ok('...le texte est gardé', e.question_de()[1] == 'Zbonjour', str(e.question_de()))
    z = e.zone
    nouveau_terminal(e)
    r = e.cmd('echo ici')
    e.ok('...le nouveau Terminal répond', r.sortie == ['ici'], str(r.sortie))
    e.menu(ETEINDRE)
    e.zone = z
    e.attendre_question('second essai : « Éteindre » redemande sa question à l\'éditeur', contenu='Zbonjour')
    e.toujours_en_attente('second essai', 200)
    e.cle('n', attente=0)
    k = e.attendre_arret(200, 'second essai : « n », l\'écran d\'arrêt vient')
    e.verifier_texte_arret()
    e.ok('...NOTE.TXT n\'a pas changé', e.contenu('NOTE.TXT') == b'bonjour\n', repr(e.contenu('NOTE.TXT')))
    e.sain('S103hE')
    return e


def S103h_editeur_oui(noyau):
    """S103 : le même, réponse « o » à l'étape 2 : le texte est enregistré puis l'écran d'arrêt vient."""
    e = _editeur_etape_2('S103hO', noyau)
    e.cle('o', attente=0)
    e.attendre_arret(400, '« o » : l\'écran d\'arrêt vient')
    e.verifier_texte_arret()
    e.ok('...NOTE.TXT est enregistré avec la frappe', (e.contenu('NOTE.TXT') or b'').startswith(b'Zbonjour'), repr(e.contenu('NOTE.TXT')))
    e.sain('S103hO')
    return e


def _abandonne(e, titre):
    """« Éteindre » : un programme encore en vie, marqué mais sans fenêtre, n'est pas attendu."""
    e.menu(ETEINDRE)
    k = e.attendre_arret(200, titre)
    e.ok('...en 90 images au plus', k <= 90, '%d' % k)


def S103i_sans_fenetre(noyau):
    """S103 : un programme sans fenêtre appelle arret(2) et continue de tourner : l'arrêt aboutit."""
    e = pret(E11('S103i1', noyau))
    u = e.marque_uart()
    e.taper_t('essarr z')
    e.entree_t()
    e.ok('(préparation) arret(2) sans fenêtre rend 0 et le programme reste', e.attendre_um('ATTEND', 'z', depuis=u) and e.rendu('RETIENS_SANS', depuis=u) == 0, str(e.um(depuis=u)))
    e.banc.images(30)
    _abandonne(e, 'sans fenêtre, arret(2) est sans effet : écran d\'arrêt')
    e.verifier_texte_arret()
    e.sain('S103i1')
    return e


def S103i_fenetre_fermee(noyau):
    """S103 : un programme marqué ferme sa fenêtre (avant la demande) et continue : l'arrêt aboutit."""
    e = pret(E11('S103i2', noyau))
    e.fen('v', 0)
    devant_essarr(e, 0)
    u = e.marque_uart()
    e.cle('c', attente=4)
    e.ok('(préparation) il ferme sa fenêtre et reste', e.attendre_um('FERMEE', 'v', '0', depuis=u), str(e.um(depuis=u)))
    e.banc.images(30)
    _abandonne(e, 'marqué sans fenêtre : il n\'est plus attendu, écran d\'arrêt')
    e.verifier_texte_arret()
    e.sain('S103i2')
    return e


def S103i_ferme_sur_fermer(noyau):
    """S103 : un programme marqué qui, en recevant FERMER à l'étape 1, ferme sa fenêtre sans enlever sa marque et continue : l'arrêt aboutit."""
    e = pret(E11('S103i3', noyau))
    e.fen('g', 0)
    u = e.marque_uart()
    e.menu(ETEINDRE)
    e.ok('(préparation) il reçoit FERMER, ferme sa fenêtre et reste', e.attendre_um('FERMEE', 'g', '0', depuis=u), str(e.um(depuis=u)))
    k = e.attendre_arret(200, 'marqué qui a fermé sa fenêtre en réponse à FERMER : plus attendu, écran d\'arrêt')
    e.ok('...en 90 images au plus', k <= 90, '%d' % k)
    e.verifier_texte_arret()
    e.sain('S103i3')
    return e


VIEUX = T.donnees(3000, 3)
GROS = T.donnees(300 * 1024, 7)


def compiler_essais_11():
    T.P8.compiler('ESSARR', open(os.path.join(T.P8.SRC, 'ESSARR.c')).read())
    T.P8.compiler('ESSFLUX', open(os.path.join(T.P8.SRC, 'ESSFLUX.c')).read(), avec_lib=True)


def _flux(nom, noyau, cible, fin):
    """ESSFLUX garde un flux d'écriture ouvert sur `cible` et ignore FERMER ; fin(e) éteint ; la carte doit être comme avant."""
    irx = os.path.join(T.P8.GEN, 'ESSFLUX.IRX')
    e = pret(E11(nom, noyau, fichiers=[('f', 'ESSFLUX.IRX', open(irx, 'rb').read()), ('f', 'OLD.BIN', VIEUX)]))
    libres = SD8.fat_info(e.img)[0]
    card = e.banc.card
    n0 = len(card.log)
    e.taper_t('essflux ' + cible.lower())
    e.entree_t()
    ok = e.attendre_um('FLUX', max_images=600)
    e.banc.images(30)
    e.ok('(préparation) creer("%s") réussit et des secteurs sont écrits, le flux reste ouvert' % cible, ok and e.um('FLUX')[-1][0] != '0' and ecritures(card, n0) >= 5,
         '%s ; %d secteurs' % (e.um('FLUX'), ecritures(card, n0)))
    u = e.marque_uart()
    fin(e)
    e.ok('le programme a reçu FERMER (étape 2) avant d\'être arrêté de force', e.n_um('FERMER', 'w', depuis=u) >= 1, str(e.um()))
    ch = e.banc.carte_finale()
    e.ok('OLD.BIN (%d octets) est intact octet pour octet' % len(VIEUX), SD8.mtype(ch, 'OLD.BIN') == VIEUX, '%s octets' % len(SD8.mtype(ch, 'OLD.BIN') or b''))
    if cible != 'OLD.BIN':
        e.ok('%s n\'existe pas (écriture abandonnée)' % cible, SD8.mtype(ch, cible) is None, '%d octets' % len(SD8.mtype(ch, cible) or b''))
    e.sain(nom)
    e.egal('aucun cluster perdu : autant de clusters libres qu\'avant', SD8.fat_info(ch)[0], libres)
    return e


def S103d_flux_eteindre(noyau):
    """S103 : « Éteindre » avec un flux d'écriture ouvert sur un fichier qui existe (programme arrêté de force) : ancien fichier intact, puis plus un accès."""
    def fin(e):
        e.menu(ETEINDRE)
        e.arret_complet(300)
    return _flux('S103d', noyau, 'OLD.BIN', fin)


def S103e_flux_neuf(noyau):
    """S103 : le même vers un fichier qui n'existe pas : rien n'est créé."""
    def fin(e):
        e.menu(ETEINDRE)
        e.arret_complet(300, agiter=False)
    return _flux('S103e', noyau, 'NEUF.BIN', fin)


def S103f_flux_quitter(noyau):
    """S103 : le même avec « Quitter » : ancien fichier intact, retour au moniteur, la carte lui répond."""
    def fin(e):
        e.menu(QUITTER)
        e.au_moniteur(300)
    e = _flux('S103f', noyau, 'OLD.BIN', fin)
    e.moniteur_repart()
    return e


def S103g_cp(noyau):
    """S103 : « Éteindre » demandé pendant un cp (qui garde la machine : le menu peut n'ouvrir qu'après) : OLD.BIN est tout l'ancien ou tout le nouveau, fsck propre."""
    e = pret(E11('S103g', noyau, fichiers=[('f', 'SRC.BIN', GROS), ('f', 'OLD.BIN', VIEUX)]))
    card = e.banc.card
    n0 = len(card.log)
    e.taper_t('cp src.bin old.bin')
    e.entree_t()
    for _ in range(600):
        if ecritures(card, n0) >= 40:
            break
        e.banc.images(2)
    e.ok('(préparation) cp écrit', ecritures(card, n0) >= 40, str(e.lt()[0][-3:]))
    p, essais = None, 0
    while not p and essais < 80:        # le clic droit est refait tant que le menu n'est pas là
        e.ouvrir_menu()
        p = e.dans_menu(QUITTER)
        essais += 1
        if not p:
            e.banc.images(20)
    e.ok('le menu du fond s\'ouvre (au plus tard après le cp)', bool(p), '%d essais' % essais)
    fait = ecritures(card, n0)
    e.note('menu ouvert au %de essai ; %d secteurs écrits depuis le début du cp (données : %d, plus la FAT et le dossier)' % (essais, fait, len(GROS) // 512))
    e.banc.touche(HID_ECHAP)
    e.banc.images(6)
    e.menu(ETEINDRE)
    e.arret_complet(400)
    ch = e.banc.carte_finale()
    got = SD8.mtype(ch, 'OLD.BIN')
    e.ok('OLD.BIN est tout l\'ancien ou tout le nouveau, jamais un morceau', got in (VIEUX, GROS), '%s octets' % len(got or b''))
    e.ok('SRC.BIN est intact', SD8.mtype(ch, 'SRC.BIN') == GROS, '')
    e.sain('S103g')
    return e


SCENARIOS = [S100a_menu, S100b_commande, S100c_argument, S100d_aide, S100e_menu_plein, S100f_deux_fois, S100g_carte_retiree,
             S101a_attend_echap_n, S101b_oui, S101c_autre_bureau, S101d_deux_editeurs, S101e_carte_pleine, S101f_marque_editeur,
             S102a_quitter, S102b_la_derniere_compte, S102c_quitter_sans_texte,
             S103a_codes_sans_arret, S103b_etapes, S103c_la_marque_disparait, S103d_flux_eteindre, S103e_flux_neuf, S103f_flux_quitter, S103g_cp,
             S103h_marque_a_l_etape_2, S103h_editeur_echap, S103h_editeur_oui, S103i_sans_fenetre, S103i_fenetre_fermee, S103i_ferme_sur_fermer]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(T.IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=T.CFG['apps'])
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    T.CFG['apps'] = os.path.abspath(a.apps)
    if not BA.CA.principal_verifie():
        return 2
    os.makedirs(T.SORTIE, exist_ok=True)
    T.compiler_essais()
    compiler_essais_11()
    ok = tot = 0
    echecs = []
    for f in SCENARIOS:
        if a.noms and not any(f.__name__.startswith(x) for x in a.noms):
            continue
        print('== %s : %s' % (f.__name__, f.__doc__.split('\n')[0]), flush=True)
        E11.faits = []
        bloque = []
        try:
            f(os.path.abspath(a.noyau))
        except S8.Bloque as ex:
            bloque = [(False, 'scénario bloqué', str(ex))]
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            bloque = [(False, 'exception', str(ex))]
        res = []
        for e in E11.faits:
            res += e.res
            e.fin()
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
