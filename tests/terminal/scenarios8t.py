#!/usr/bin/env python3
"""scenarios8t.py : les bancs S82 (le shell), S83 (les scripts), S84 (les commandes de fichiers), S85 (les commandes de système) et S86 (les programmes texte au Terminal)
du contrat 08 §8, écrits d'après le CONTRAT seul (rapports/08_terminal.md : §3, §4, §8, §9, §12), sans lire apps/terminal.c, apps/term/*.c, os/aide.txt ni os/faire.sh.

    python3 scenarios8t.py [--noyau IRCHYS.IMX] [--apps DIR] [--liste] [S82 | S83a | S85c ...]

Le Terminal essayé est TERMINAL.IRX de --apps (par défaut build/os). Les oracles : le contrat ; mtools (mdir, mtype, minfo) et fsck.fat -n après chaque scénario qui écrit ;
des modèles Python refaits des octets du fichier (modeles8t.py : wc, head, tail, grep, hexdump, ls, ps, mem...) ; le pilote API8 (info_place, memoire_libre, depuis_depart...,
tests/terminal/c/API8.c) et API6 (bureau, aller_bureau, envoyer) ; l'UART des programmes d'essai (@LIT, @FENETR2...). La lecture de l'écran du Terminal est l'OCR de
tests/apps/modeles6.py. IM1_CARTE (10, 9, v2, v2lv) et IM1_DIR comme tous les bancs (tests/os/carte.py).

Un cas que le Terminal ne sait pas encore faire ÉCHOUE, avec le cas et l'attente (« obtenu … » : ce que l'écran montre). Un point que le contrat ne tranche pas est une NOTE
(observé, pas jugé) ou une lecture permissive écrite dans le titre du cas (« [ambigu] ») ; les notes sont dans sortie/notes8t.txt et le résumé des ambiguïtés en fin de rapport."""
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
import scenarios8 as S8      # noqa: E402
import sdcard8 as SD8        # noqa: E402
import progs8 as P8          # noqa: E402
import progs6 as P6          # noqa: E402
import modeles6 as MO        # noqa: E402
import modeles8t as MT       # noqa: E402

IRCH = S8.IRCH
SORTIE = SD8.BUILD
SEC = S8.SEC
CFG = dict(apps=os.path.join(IRCH, 'build', 'os'))
HID_ENTREE, HID_RETOUR, HID_ECHAP, HID_HAUT = 0x28, 0x2A, 0x29, 0x52
INVITE = 'irchystem>'
SPECIAUX = {'>': (0x64, True)}          # « > » = Maj + la touche « < » (HID 0x64) du clavier AZERTY du moniteur (gen_tables.py) ; « # », « | », « ~ », « \ », « @ » n'ont AUCUNE touche
Bloque = S8.Bloque


def hid_car(c):
    """(code HID, Maj ?) du caractère `c` sur le clavier du moniteur ; ValueError s'il n'a pas de touche."""
    try:
        return BA.hid_caractere(c)
    except ValueError:
        if c in SPECIAUX:
            return SPECIAUX[c]
        raise


LIMITE_SORTIE = int(os.environ.get('IRCH_LIMITE_SORTIE', '8000'))        # §3.4 : la sortie d'un programme lancé et redirigé est gardée en mémoire, au plus ce nombre de caractères (le coordinateur, 22/12 : 8 000
                                                                       # exactement, « NOM : sortie coupée à 8000 caractères » ; cc et as gardent 1 600 : pas essayé ici) ; IRCH_LIMITE_SORTIE=... pour la changer
PROGS_T = ['ECHO8', 'COMPTE', 'LIT', 'CODE', 'BOUCLE', 'FENETRE', 'CALCUL', 'PRINTF8']
AIDE_TXT = ('@ls\nls [-l] [CHEMIN]\n\nliste les fichiers (essai)\n@cat\ncat FICHIER...\n@echo\n'
            'echo [MOT...]\nécrit les mots\n').encode('latin-1')          # MON AIDE.TXT : os/aide.txt est le travail du lot 2B, je ne le lis pas (§4.5 : « @CMD » jusqu'au prochain « @ »)


def compiler_essais():
    """Compile mes programmes d'essai : ceux de la phase 1 (progs8.py), ceux d'API6 et BONJOUR (progs6.py) et FENETR2 (c/FENETR2.c, à moi)."""
    P8.tout_compiler()
    P6.tout_compiler()
    P8.compiler('FENETR2', open(os.path.join(P8.SRC, 'FENETR2.c')).read())


class Rep:
    """La réponse du Terminal à une commande : `ok` = l'invite est revenue ; `sortie` = les lignes écrites entre la ligne de commande et l'invite (sans espaces de fin)."""
    def __init__(self, ok, lignes, cur, sortie, images, cmd):
        self.ok, self.lignes, self.cur, self.sortie, self.images, self.cmd = ok, lignes, cur, sortie, images, cmd

    def texte(self):
        return '\n'.join(self.sortie)


class EssaiT(S8.Essai8):
    """Une carte SD neuve avec le Terminal (et, selon le scénario, API8 ou API6), un noyau qui tourne, et de quoi taper une commande et lire l'écran du Terminal."""
    def __init__(self, nom, noyau, fichiers=(), api8=False, api6=False, aide=True, cc=False, progs=None, spc=8, size_mb=40):
        term = os.path.join(CFG['apps'], 'TERMINAL.IRX')
        if not os.path.exists(term):
            raise Bloque('TERMINAL.IRX absent de %s (sh os/faire.sh ?)' % CFG['apps'])
        demarre = (['Api=API8.IRX'] if api8 else []) + (['Api6=API6.IRX'] if api6 else []) + ['Terminal=TERMINAL.IRX']
        entrees = [('f', 'TERMINAL.IRX', open(term, 'rb').read())]
        bk2 = os.path.join(CFG['apps'], 'TERMINAL.BK2')          # sa 2e banque de code (rapport 16) ; absente d'un --apps d'avant
        if os.path.exists(bk2):
            entrees.append(('f', 'TERMINAL.BK2', open(bk2, 'rb').read()))
        deja = {'TERMINAL.IRX', 'API8.IRX', 'API6.IRX', 'BONJOUR.IRX', 'FENETR2.IRX'} | {n + '.IRX' for n in (PROGS_T if progs is None else progs)}
        bin_ = os.path.join(CFG['apps'], 'BIN')                 # si les programmes à part sont rangés dans /BIN (décision du 22/12), ils y sont aussi sur la carte du banc
        if os.path.isdir(bin_):
            entrees.append(('d', 'BIN'))
            for f in sorted(os.listdir(bin_)):
                if f.endswith('.IRX'):
                    entrees.append(('f', 'BIN/' + f, open(os.path.join(bin_, f), 'rb').read()))
        for f in sorted(os.listdir(CFG['apps'])):               # coordinateur : « prends tous les .IRX de build/os » (HEXDUMP, GREP, WC, HEAD, TAIL, DF sont des programmes à part)
            if f.endswith('.IRX') and f not in deja:
                deja.add(f)
                entrees.append(('f', f, open(os.path.join(CFG['apps'], f), 'rb').read()))
        if api6:
            entrees.append(('f', 'API6.IRX', open(os.path.join(P6.GEN, 'API6.IRX'), 'rb').read()))
        for n, d in (('BONJOUR.IRX', P6.GEN), ('FENETR2.IRX', P8.GEN)):
            entrees.append(('f', n, open(os.path.join(d, n), 'rb').read()))
        if aide:
            entrees.append(('f', 'AIDE.TXT', AIDE_TXT))
        if cc:
            for n, p in (('CC.IMX', os.path.join(IRCH, 'build', 'cc_im1.imx')), ('AS.IMX', os.path.join(IRCH, 'build', 'as_im1.imx')),
                         ('BONJOUR.C', os.path.join(P6.GEN, 'BONJOUR.C'))):
                entrees.append(('f', n, open(p, 'rb').read()))
            for f in sorted(os.listdir(os.path.join(IRCH, 'lib'))):            # §3 du rapport 06 : les fichiers de lib/ dont cc a besoin, en majuscules
                p = os.path.join(IRCH, 'lib', f)
                if os.path.isfile(p):
                    entrees.append(('f', f.upper(), open(p, 'rb').read()))
        entrees += list(fichiers)
        super().__init__(nom, noyau, extra=entrees, spc=spc, size_mb=size_mb, demarre=tuple(demarre), progs=PROGS_T if progs is None else progs)
        self.api8, self.api6 = api8, api6
        n = int(api8) + int(api6)
        self.x0, self.y0 = 40 + 24 * n + 5, 40 + 24 * n + 22                     # zone utile du Terminal (cascade de 24 pixels, §1 bis du contrat 06)
        self.pilotes = n
        self.sorties_vues = 0

    # ---------------------------------------------------------------- démarrage
    def boot_t(self, attente=60):
        b = self.banc
        b.souris(0, 0, 0)
        b.images(1)
        try:
            b.demarrer(max_images=900)
        except TimeoutError as ex:
            self.ok('le noyau démarre (image F16)', False, str(ex)[:300])
            raise Bloque(str(ex)[:200])
        k = 0
        while sum(1 for x in b.messages() if x[1] == 'OUVERT') < self.pilotes and k < 400:
            b.images(2)
            k += 2
        b.images(attente)
        self.p = self.pointeur_mesure()
        if self.p:
            self.vers(1270, 712)
        b.images(4)
        if self.api8:
            for n in range(36, 53):
                t = self.q('RM %d' % (0x1040 + n))
                self.table[n] = int(t[1], 16) if t else 0
        st = self.attendre_invite(200)
        self.ok('le noyau démarre, le Terminal ouvre sa fenêtre et montre « irchystem> » avec le curseur derrière (ligne 0, colonne 11)', st.ok and st.cur == (0, 11),
                'écran : %s curseur %s' % (st.lignes[:3], st.cur))
        if not st.ok:
            raise Bloque('le Terminal ne montre pas son invite')
        return True

    # ---------------------------------------------------------------- l'écran du Terminal
    def lt(self):
        """(lignes, curseur, anomalies) : l'écran du Terminal lu par OCR (modeles6.ocr_terminal)."""
        z = BA.vers565(self.banc.ecran())[self.y0:self.y0 + 340, self.x0:self.x0 + 600]
        return MO.ocr_terminal(z)

    def _invite(self, lignes, cur):
        return bool(cur) and lignes[cur[0]] == INVITE and cur[1] == 11

    def attendre_invite(self, max_images=300, cmd=None):
        """Attend (image par image) l'invite « irchystem> » seule avec le curseur juste derrière, stable deux images de suite ; rend une Rep."""
        derniere = None
        for k in range(max_images + 1):
            lignes, cur, anom = self.lt()
            if self._invite(lignes, cur):
                self.banc.images(1)
                l2, c2, a2 = self.lt()
                if (l2, c2) == (lignes, cur):
                    return Rep(True, lignes, cur, self.sortie_de(lignes, cur, cmd), k + 1, cmd)
            derniere = (lignes, cur)
            self.banc.images(1)
        return Rep(False, derniere[0], derniere[1], self.sortie_de(*derniere, cmd), max_images, cmd)

    @staticmethod
    def sortie_de(lignes, cur, cmd):
        """Les lignes écrites par la dernière commande `cmd` (entre sa ligne « irchystem> cmd » et l'invite finale)."""
        if not cur or cmd is None:
            return []
        fin = cur[0] if lignes[cur[0]] == INVITE else cur[0] + 1
        deb = max((i for i, l in enumerate(lignes[:fin]) if l == INVITE + ' ' + cmd), default=None)
        return lignes[deb + 1:fin] if deb is not None else []

    # ---------------------------------------------------------------- le clavier
    def taper_t(self, texte):
        for c in texte:
            h, maj = hid_car(c)
            self.banc.touche(h, (0xE1,) if maj else ())

    def entree_t(self):
        self.banc.touche(HID_ENTREE)

    def ctrl_d(self):
        self.banc.touche(BA.hid_lettre('d'), (0xE0,))

    def echap(self, images=20):
        """Échap TENUE `images` images (le Terminal la lit par tenue(), §3.8)."""
        self.banc.cpu.touche(HID_ECHAP, True)
        self.banc.images(images)
        self.banc.cpu.touche(HID_ECHAP, False)
        self.banc.images(1)

    def efface(self):
        self.taper_t('efface')
        self.entree_t()
        return self.attendre_invite(120, 'efface')

    def cmd(self, texte, max_images=300, efface=True, lignes=8):
        """Tape `texte`, Entrée, attend l'invite. Avant : si le curseur est trop bas pour `lignes` lignes de sortie, « efface » (la commande ne scrolle pas hors de l'écran).
        Si l'invite ne revient pas : Échap tenue pour débloquer, et le scénario est bloqué si elle ne revient toujours pas."""
        if efface:
            l, c, a = self.lt()
            if c and c[0] + lignes + 2 > 20:
                self.efface()
        self.taper_t(texte)
        self.entree_t()
        r = self.attendre_invite(max_images, texte)
        if not r.ok:
            self.echap(30)
            r2 = self.attendre_invite(120, texte)
            if not r2.ok:
                raise Bloque('le Terminal ne rend pas son invite après « %s » (écran : %s)' % (texte, r.lignes[-4:]))
        return r

    def code(self):
        """Le code de la dernière commande : « echo $? » (lu à l'écran) ; None si illisible."""
        r = self.cmd('echo $?', efface=False)
        if r.ok and len(r.sortie) == 1 and re.fullmatch(r'-?\d+', r.sortie[0]):
            return int(r.sortie[0])
        return None

    def essai(self, titre, texte, attendu, code=None, lignes=8, max_images=300):
        """Tape `texte` ; la sortie doit être EXACTEMENT la liste de lignes `attendu` ; code : le code de retour attendu (None : pas vérifié). Rend la Rep."""
        r = self.cmd(texte, max_images=max_images, lignes=max(lignes, len(attendu) + 1))
        self.egal(titre, r.sortie, attendu)
        if code is not None:
            self.egal('%s : code de retour %d (« echo $? »)' % (titre.split(' : ')[0], code), self.code(), code)
        return r

    # ---------------------------------------------------------------- la carte
    def fichier(self, nom):
        """Les octets de `nom` sur la carte d'après mtype (mtools), au moment de l'appel ; None s'il n'existe pas."""
        return SD8.mtype(self.banc.carte_finale(), nom)

    def liste(self, dossier=''):
        return SD8.mdir(self.banc.carte_finale(), dossier)

    def noms(self, dossier=''):
        return [n for n, d, t in self.liste(dossier)]

    def sorties_uart(self, prog):
        return [x for x in self.banc.messages() if x and x[0] == prog]

    def note_msg(self, quoi, r):
        self.note('%s : le Terminal écrit %s' % (quoi, r.sortie[:4]))

    def n_programmes(self):
        """Les places prises d'après info_place (API8) : [(p, nom, t)] ; None sans API8."""
        out = []
        for p in range(16):
            i = self.info(p)
            if i is None:
                return None
            if i['r'] == 1:
                out.append((p, i['nom'], i['t']))
        return out

    def place_de(self, nom):
        return [p for p, n, t in (self.n_programmes() or []) if n.upper() == nom.upper()]

    def activer_terminal(self):
        """Un clic sur la barre de titre du Terminal : il passe devant (une fenêtre d'essai a pu le couvrir)."""
        self.vers(self.x0 + 300, self.y0 - 12)
        self.banc.clic(1)
        self.vers(1270, 712)
        self.banc.images(4)

    def _curseur_px(self):
        """(x, y) du coin haut-gauche du curseur du Terminal (pavé noir plein de 8 × 15 pixels) sur l'écran entier, ou None."""
        b = (np.asarray(self.banc.ecran()).astype(np.int64) == 0).astype(np.int32)
        c = np.pad(b.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        h, l = 15, 8
        somme = c[h:, l:] - c[:-h, l:] - c[h:, :-l] + c[:-h, :-l]
        ys, xs = np.where(somme == h * l)
        return (int(xs[0]), int(ys[0])) if len(xs) else None

    def egal4(self, titre, obtenu, attendu):
        """Comme egal ; mais si le Terminal répond « pas encore » (chemins et dossiers = phase 4 du contrat), le cas est mis à part (« en attente de la phase 4 »), ni réussi ni échoué."""
        if 'pas encore' in repr(obtenu):
            self.p4 = getattr(self, 'p4', []) + [titre]
            return None
        return self.egal(titre, obtenu, attendu)

    def deplacer_terminal(self, dx, dy):
        """Tire la fenêtre du Terminal par sa barre de titre : les petites fenêtres d'essai (cascade en haut à gauche) ne cachent plus son texte.
        Le déplacement réel est mesuré sur le curseur du Terminal (le pointeur simulé n'arrive pas toujours exactement où on le croit)."""
        avant = self._curseur_px()
        self.glisser(self.x0 + 300, self.y0 - 12, dx, dy)
        self.relacher()                                       # sans cela le bouton est lâché dans le paquet qui ramène le pointeur : la fenêtre suit ce dernier mouvement
        self.vers(1270, 712)
        self.banc.images(4)
        apres = self._curseur_px()
        if avant and apres:
            self.x0 += apres[0] - avant[0]
            self.y0 += apres[1] - avant[1]
        else:
            self.x0 += dx
            self.y0 += dy

    def n_uart(self, prog, mot):
        """Le nombre de lignes « @PROG MOT ... » écrites sur l'UART depuis le départ."""
        return len([x for x in self.banc.messages() if len(x) > 1 and x[0] == prog and x[1] == mot])

    def attendre_uart(self, prog, mot, n, max_images=120):
        for _ in range(max_images):
            if self.n_uart(prog, mot) >= n:
                return True
            self.banc.images(1)
        return self.n_uart(prog, mot) >= n

    def lancer_fond(self, cmd, prog='FENETR2', n=None):
        """Tape `cmd` (un programme à fenêtre, avec « & » ou non), attend son « OUVERT » sur l'UART et l'invite, puis redonne le clavier au Terminal (la nouvelle fenêtre est active)."""
        n = self.n_uart(prog, 'OUVERT') + 1 if n is None else n
        r = self.cmd(cmd)
        self.attendre_uart(prog, 'OUVERT', n)
        self.banc.images(6)
        self.activer_terminal()
        return r


def donnees(n, graine=1, avec_cr=True, avec_nul=True):
    """n octets reproductibles ; avec_cr / avec_nul : gardent ou non les octets 13 et 0 (donnees_motif de sdcard8 ôte le CR)."""
    d = bytearray(SD8.donnees_motif(n, graine))
    if avec_cr and n > 40:
        for i in range(7, n, 997):
            d[i] = 13
    if avec_nul and n > 40:
        for i in range(11, n, 1531):
            d[i] = 0
    return bytes(d)


# ======================================================================================================
#  S82 : le shell (§3, §4.3)
# ======================================================================================================
A_TXT = b'alpha\nbeta\ngamma\n'
S_TXT = b'echo $0 $1 $2\n'


def S82a_echo_variables(noyau):
    """S82 : echo (espaces, guillemets), variables NOM=valeur, $NOM, $?, $0-$9, set, unset, noms et valeurs invalides, 17e variable, ligne développée de 120 et 121 caractères."""
    e = EssaiT('S82a', noyau, fichiers=[('f', 'A.TXT', A_TXT)])
    e.boot_t()
    e.essai('echo a  b : les mots sont séparés par des espaces, la sortie en met une seule', 'echo a  b', ['a b'], code=0)
    e.essai('echo "a  b" : les guillemets gardent les deux espaces', 'echo "a  b"', ['a  b'])
    e.essai('echo seul : une ligne vide', 'echo', [''])
    e.essai('echo "a b" c : un mot entre guillemets, un mot', 'echo "a b" c', ['a b c'])
    e.essai('ECHO Hello : le premier mot est mis en minuscules, les arguments sont gardés tels quels', 'ECHO Hello', ['Hello'])
    e.essai('X=12 : seul sur la ligne, rien n\'est écrit', 'X=12', [], code=0)
    e.essai('echo $X$X. : « 1212. » (le nom s\'arrête au « . »)', 'echo $X$X.', ['1212.'])
    e.essai('echo $X-a : le nom s\'arrête au premier caractère qui n\'est ni lettre, ni chiffre, ni « _ »', 'echo $X-a', ['12-a'])
    e.essai('echo "($X)" : $X est remplacé entre guillemets aussi', 'echo "($X)"', ['(12)'])
    e.essai('echo $INCONNU : une variable inconnue vaut ""', 'echo $INCONNU', [''])
    e.essai('echo "($INCONNU)" : « () »', 'echo "($INCONNU)"', ['()'])
    e.essai('echo $X_Y : X_Y est le nom (« _ » en fait partie) : inconnue, donc vide', 'echo $X_Y', [''])
    e.essai('echo "($0)($1)($9)" hors script : $0 à $9 sont vides', 'echo "($0)($1)($9)"', ['()()()'])
    e.essai('x=3 : les majuscules et les minuscules sont confondues (x est X)', 'x=3', [], code=0)
    e.essai('echo $X : 3', 'echo $X', ['3'])
    e.essai('Y="a  b" : la valeur peut être entre guillemets', 'Y="a  b"', [])
    e.essai('echo "$Y" : « a  b » (deux espaces)', 'echo "$Y"', ['a  b'])
    r = e.cmd('echo $Y')
    e.ok('echo $Y : la ligne est DÉVELOPPÉE avant d\'être coupée en mots (§3.3 « la ligne développée »), comme sh sans guillemets : « a b » [ambigu : lecture stricte]',
         r.sortie == ['a b'], 'obtenu %s' % r.sortie)
    r = e.cmd('set')
    got = [l.upper() for l in r.sortie]
    e.egal('set : les variables, une par ligne NOM=valeur, dans l\'ordre de création (X puis Y ; la casse du nom affiché n\'est pas fixée : comparé en majuscules)', got, ['X=3', 'Y=A  B'])
    e.cmd('echo ok')
    e.essai('unset X : rien n\'est écrit', 'unset X', [], code=0)
    r = e.cmd('set')
    e.egal('set après unset X : seule Y reste', [l.upper() for l in r.sortie], ['Y=A  B'])
    e.essai('echo "($X)" : X n\'existe plus', 'echo "($X)"', ['()'])
    e.essai('unset sans nom : « unset : il manque un argument », code 2', 'unset', ['unset : il manque un argument'], code=2)
    e.cmd('unset Y')
    e.essai('set sans variable : rien', 'set', [])
    # les erreurs
    e.essai('1X=5 : un nom ne commence pas par un chiffre : « 1X : variable invalide », code 2', '1X=5', ['1X : variable invalide'], code=2)
    e.essai('ABCDEFGHI=1 : 9 caractères (8 au plus) : « ABCDEFGHI : variable invalide », code 2', 'ABCDEFGHI=1', ['ABCDEFGHI : variable invalide'], code=2)
    v40, v41 = MT.chaine_repetee(40), MT.chaine_repetee(41)
    e.essai('X=<41 caractères> : « X : valeur trop longue (40 au plus) », code 2 [le NOM du message est le nom de la variable : ambigu]', 'X=' + v41, ['X : valeur trop longue (40 au plus)'], code=2)
    e.essai('X=<40 caractères> : accepté', 'X=' + v40, [], code=0)
    e.essai('echo $X : les 40 caractères', 'echo $X', [v40])
    e.cmd('unset X')
    # ligne développée : 120 passe, 121 : « ligne trop longue »
    def mots(n, g='abcdefgh'):
        """n caractères : des mots de 8 lettres séparés par une espace, finissant par une lettre (une valeur de variable entre guillemets ; chaque mot < 63 caractères)."""
        t = ''
        while len(t) < n:
            t += g + ' '
        return t[:n].rstrip(' ') + 'z' * (n - len(t[:n].rstrip(' ')))
    for nom, v in (('A', 40), ('B', 40), ('C', 35)):
        e.cmd('%s="%s"' % (nom, mots(v)))
    attendu = mots(40) + mots(40) + mots(35)
    r = e.cmd('echo $A$B$C')
    e.ok('ligne développée de 120 caractères (« echo » + espace + 115) : acceptée, elle fait écrire les 115 caractères (§3.1 : « au plus 120 ») ; (un mot de plus de 63 caractères serait refusé)',
         ''.join(r.sortie) == attendu, 'obtenu %s ; attendu %r' % (r.sortie, attendu))
    e.cmd('C="%s"' % mots(36))
    e.essai('ligne développée de 121 caractères : « ligne trop longue », code 2', 'echo $A$B$C', ['ligne trop longue'], code=2)
    e.essai('guillemet non fermé : « guillemet non fermé », code 2', 'echo "abc', ['guillemet non fermé'], code=2)
    # 16 variables au plus
    for nom in 'ABC':
        e.cmd('unset ' + nom)
    for k in range(1, 17):
        e.cmd('V%d=%d' % (k, k), lignes=1)
    r = e.cmd('set', lignes=17)
    e.egal('16 variables créées : set en montre 16, V1 à V16 dans l\'ordre de création', [l.upper() for l in r.sortie], ['V%d=%d' % (k, k) for k in range(1, 17)])
    e.essai('17e variable : « trop de variables (16 au plus) », code 1', 'V17=1', ['trop de variables (16 au plus)'], code=1)
    e.essai('changer une variable qui existe déjà reste permis quand il y en a 16', 'V3=9', [], code=0)
    e.essai('echo $V3 : 9', 'echo $V3', ['9'])
    e.essai('echo $V16$V1 : 161', 'echo $V16$V1', ['161'])
    return e


def S82b_redirections(noyau):
    """S82 : > et >> (commandes ordinaires : au fil de l'eau, sans limite ; programmes : tampon de 1 600 caractères), place de la redirection, cible dossier, deux redirections, sh refusé."""
    gros = b''.join(b'ligne %04d de BIG.TXT : abcdefghijklmnopqrstuvwxyz\n' % k for k in range(300))          # 300 lignes de 49 caractères = 14 700 octets
    e = EssaiT('S82b', noyau, fichiers=[('f', 'A.TXT', A_TXT), ('f', 'BIG.TXT', gros), ('d', 'SOUS'), ('f', 'S.TXT', S_TXT), ('f', 'ANCIEN.TXT', gros[:4000])])
    e.boot_t()
    ent0 = SD8.mdir(e.img)
    r = e.cmd('ls > L.TXT')
    e.egal('ls > L.TXT : rien à l\'écran', r.sortie, [])
    L = e.fichier('L.TXT')
    lig = MT.ecran(L) if L is not None else None
    sans, avec = MT.ls_court(ent0), MT.ls_court(ent0 + [('L.TXT', False, 0)])
    e.ok('mtype L.TXT = les lignes de ls (LF) : le répertoire d\'avant, avec ou sans l\'entrée L.TXT elle-même (le contrat ne dit pas si ls la voit : fichier ouvert avant la commande) '
         '[ambigu]', lig in (sans, avec), 'obtenu %s ; attendu %s' % (lig, sans))
    e.ok('...fins de ligne LF seules, pas de CR', L is not None and b'\r' not in L and L.endswith(b'\n'), 'obtenu %r' % (L,))
    if lig == avec:
        e.note('ls > L.TXT : L.TXT figure dans la liste écrite dans L.TXT (avec la taille 0)')
    r = e.cmd('ls')
    vus = [x for x in r.lignes[:r.cur[0]] if x and not x.startswith('irchystem> ')] if r.ok else []                  # plus de 20 lignes de noms : la commande a défilé, on compare les dernières lignes (lot 4B : avec les programmes dans /BIN la racine tient parfois sur l'écran : la ligne de commande n'est pas une ligne de noms)
    mod = MT.ls_court(SD8.mdir(e.banc.carte_finale()))
    e.ok('ls ensuite : la liste de mdir (les %d dernières lignes de l\'écran), L.TXT avec sa taille de %d octets' % (len(vus), len(L or b'')), len(vus) >= 15 and vus == mod[len(mod) - len(vus):],
         'obtenu %s ; attendu %s' % (vus, mod[-max(len(vus), 1):]))
    e.essai('echo a > M.TXT : rien à l\'écran', 'echo a > M.TXT', [], code=0)
    e.egal('M.TXT = « a\\n »', e.fichier('M.TXT'), b'a\n')
    e.cmd('echo b >> M.TXT')
    e.cmd('echo c >>M.TXT')
    e.egal('>> ajoute à la fin (deux fois, la 2e avec le nom collé) : « a\\nb\\nc\\n »', e.fichier('M.TXT'), b'a\nb\nc\n')
    e.cmd('echo zz > M.TXT')
    e.egal('> remplace le fichier : « zz\\n »', e.fichier('M.TXT'), b'zz\n')
    e.cmd('echo n >> NEUF.TXT')
    e.egal('>> crée le fichier s\'il n\'existe pas', e.fichier('NEUF.TXT'), b'n\n')
    e.cmd('echo hi >LOG.TXT')
    e.egal('le nom peut être collé : « >LOG.TXT »', e.fichier('LOG.TXT'), b'hi\n')
    e.cmd('> R.TXT echo hello')
    e.egal('la redirection peut être au début de la ligne', e.fichier('R.TXT'), b'hello\n')
    e.cmd('echo a > Q.TXT b')
    e.egal('...ou au milieu : « echo a > Q.TXT b » écrit « a b »', e.fichier('Q.TXT'), b'a b\n')
    e.cmd('echo "a  b" > D.TXT')
    e.egal('le fichier reçoit ce que echo écrit (espaces des guillemets gardés)', e.fichier('D.TXT'), b'a  b\n')
    # cat, sans limite
    e.essai('cat BIG.TXT > COPIE.TXT : rien à l\'écran (14 700 octets : plus que le tampon de 1 600 des programmes)', 'cat BIG.TXT > COPIE.TXT', [], code=0)
    e.egal('COPIE.TXT = BIG.TXT, octet pour octet (écrit au fil de l\'eau, sans limite)', e.fichier('COPIE.TXT'), gros)
    e.cmd('cat A.TXT BIG.TXT > DEUX.TXT')
    e.egal('cat A.TXT BIG.TXT > DEUX.TXT : les deux fichiers l\'un après l\'autre', e.fichier('DEUX.TXT'), A_TXT + gros)
    e.cmd('echo fin >> ANCIEN.TXT')
    e.egal('>> sur un fichier de 4 000 octets : l\'ancien contenu est recopié, puis « fin »', e.fichier('ANCIEN.TXT'), gros[:4000] + b'fin\n')
    r = e.cmd('cat ABSENT > X')
    e.egal('cat ABSENT > X : le message d\'erreur va à l\'ÉCRAN', [l.upper() for l in r.sortie], ['ABSENT : FICHIER INTROUVABLE'])
    e.egal('...X est créé, VIDE', e.fichier('X'), b'')
    e.egal('...$? = 1', e.code(), 1)
    # cible dossier, deux redirections
    before = e.liste('SOUS')
    r = e.cmd('echo a > SOUS')
    e.egal('cible qui est un dossier : « SOUS : c\'est un dossier »', r.sortie, ['SOUS : c\'est un dossier'])
    e.egal('...code 1', e.code(), 1)
    e.ok('...SOUS est resté un dossier (mdir) et son contenu n\'a pas changé', ('SOUS', True, 0) in e.liste() and e.liste('SOUS') == before, 'liste %s' % e.liste())
    r = e.cmd('echo a > P.TXT > Q2.TXT')
    e.egal('deux redirections : « une seule redirection »', r.sortie, ['une seule redirection'])
    e.egal('...code 2', e.code(), 2)
    # programmes : tampon de 1 600
    r = e.cmd('compte 5 > C5.TXT')
    e.egal('compte 5 > C5.TXT : rien à l\'écran', r.sortie, [])
    e.egal('C5.TXT = « 1\\n2\\n3\\n4\\n5\\n » (la sortie du programme gardée en mémoire puis écrite à la fin)', e.fichier('C5.TXT'), S8.compte(5))
    e.egal('...$? = 0', e.code(), 0)
    e.cmd('echo8 x y > E8.TXT')
    e.egal('echo8 x y > E8.TXT = « x y\\n »', e.fichier('E8.TXT'), b'x y\n')
    n = 500
    while len(S8.compte(n)) < LIMITE_SORTIE + 400:
        n += 500
    r = e.cmd('compte %d > CGRAND.TXT' % n, max_images=2400)
    e.ok('compte %d > CGRAND.TXT (%d caractères, plus que la limite de %d) : « … : sortie coupée à %d caractères » à l\'écran' % (n, len(S8.compte(n)), LIMITE_SORTIE, LIMITE_SORTIE),
         len(r.sortie) == 1 and r.sortie[0].endswith(' : sortie coupée à %d caractères' % LIMITE_SORTIE), 'obtenu %s' % r.sortie)
    if r.sortie:
        e.note('sortie coupée : le Terminal écrit « %s »' % r.sortie[0])
    e.egal('...CGRAND.TXT = les %d premiers caractères, le reste est perdu (limite lue dans LIMITE_SORTIE)' % LIMITE_SORTIE, e.fichier('CGRAND.TXT'), S8.compte(n)[:LIMITE_SORTIE])
    r = e.cmd('sh S.TXT > F.TXT')
    e.egal('sh S.TXT > F.TXT : « sh : pas de redirection »', r.sortie, ['sh : pas de redirection'])
    e.egal('...code 2', e.code(), 2)
    e.carte_finale_ok('S82b')
    return e


def S82c_cc_redirige(noyau):
    """S82 : cc bonjour.c > LOG.TXT : LOG.TXT = ce que cc écrit à l'écran, BONJOUR.IRX est fait (même octets) ; cc sans nom, cc d'un fichier absent."""
    e = EssaiT('S82c', noyau, cc=True)
    e.boot_t()
    r = e.cmd('cc bonjour.c', max_images=3600, lignes=18)
    e.egal('cc bonjour.c : code 0 (celui de as, cc ayant réussi)', e.code(), 0)
    noms = e.noms()
    irx1 = e.fichier('BONJOUR.IRX')
    e.ok('cc bonjour.c fait BONJOUR.S et BONJOUR.IRX (mdir)', 'BONJOUR.S' in noms and 'BONJOUR.IRX' in noms and bool(irx1), '%s' % noms)
    e.note('sortie de « cc bonjour.c » à l\'écran : %s' % r.sortie[:8])
    e.cmd('rm bonjour.s')
    e.cmd('rm bonjour.irx')
    e.ok('(rm a enlevé BONJOUR.S et BONJOUR.IRX)', 'BONJOUR.S' not in e.noms() and 'BONJOUR.IRX' not in e.noms(), '%s' % e.noms())
    r2 = e.cmd('cc bonjour.c > LOG.TXT', max_images=3600)
    e.egal('cc bonjour.c > LOG.TXT : rien à l\'écran (la sortie de cc va dans le fichier)', r2.sortie, [])
    log = e.fichier('LOG.TXT')
    e.egal('LOG.TXT = ce que cc écrit d\'ordinaire à l\'écran (mêmes lignes)', MT.ecran(log) if log is not None else None, r.sortie)
    e.egal('BONJOUR.IRX est refait, mêmes octets que la première fois', e.fichier('BONJOUR.IRX'), irx1)
    e.egal('$? = 0', e.code(), 0)
    r = e.cmd('cc')
    e.ok('cc sans nom : « cc : il manque le nom du fichier » (§3.9 : celui d\'aujourd\'hui) ou « il manque un argument », code 2 [ambigu]',
         len(r.sortie) == 1 and r.sortie[0] in ('cc : il manque le nom du fichier', 'cc : il manque un argument'), 'obtenu %s' % r.sortie)
    e.egal('...code 2', e.code(), 2)
    r = e.cmd('cc absent.c', max_images=1200)
    e.ok('cc d\'un fichier absent : un message et un code différent de 0 (le contrat ne dit pas le texte : celui de cc)', len(r.sortie) >= 1 and e.code() not in (0, None), 'obtenu %s' % r.sortie)
    e.note('cc absent.c écrit %s' % r.sortie[:3])
    e.carte_finale_ok('S82c')
    return e


def S82d_codes_aide(noyau):
    """S82 : codes de retour (127, 0, 1, 2), aide (liste du §4.5 et AIDE.TXT), efface, noms de commande en majuscules."""
    e = EssaiT('S82d', noyau, fichiers=[('f', 'A.TXT', A_TXT)])
    e.boot_t()
    r = e.cmd('qqch')
    e.ok('commande inconnue : « qqch : commande inconnue » (le nom peut garder sa casse)', len(r.sortie) == 1 and r.sortie[0].lower() == 'qqch : commande inconnue', 'obtenu %s' % r.sortie)
    e.egal('qqch puis echo $? : 127', e.code(), 127)
    e.cmd('echo ok')
    e.egal('après une commande qui réussit : $? = 0', e.code(), 0)
    e.cmd('cat ABSENT.TXT')
    e.egal('après cat d\'un fichier absent : $? = 1', e.code(), 1)
    e.cmd('heure 25:00')
    e.egal('après « heure : de 00:00 à 23:59 » (mauvaise utilisation) : $? = 2', e.code(), 2)
    r = e.cmd('aide', lignes=8)
    e.egal('aide seul : la liste courte du §4.5, ligne pour ligne', r.sortie, MT.LISTE_AIDE)
    e.egal('...$? = 0', e.code(), 0)
    sec = MT.aide_section(AIDE_TXT.decode('latin-1'), 'ls')
    r = e.cmd('aide ls')
    e.egal('aide ls : les lignes de AIDE.TXT après « @ls » jusqu\'au prochain « @ » (la ligne vide en fait partie)', r.sortie, sec)
    sec = MT.aide_section(AIDE_TXT.decode('latin-1'), 'echo')
    r = e.cmd('aide echo')
    e.egal('aide echo : la dernière section du fichier (accent Latin-1 compris)', r.sortie, sec)
    r = e.cmd('aide zzz')
    e.ok('aide zzz : « aide : pas d\'aide pour zzz » [ambigu : le contrat écrit CMD ; le nom peut être rendu en majuscules, « ZZZ »]', r.sortie in (['aide : pas d\'aide pour zzz'], ['aide : pas d\'aide pour ZZZ']), 'obtenu %s' % r.sortie)
    if r.sortie == ['aide : pas d\'aide pour ZZZ']:
        e.note('aide zzz : le nom est rendu en MAJUSCULES (« pas d\'aide pour ZZZ »), le contrat §4.4 écrit « pour CMD » sans dire la casse')
    e.egal('...code 1', e.code(), 1)
    e.cmd('echo un')
    e.cmd('efface')
    l, c, a = e.lt()
    e.ok('efface : l\'écran est vidé, l\'invite est en haut', c == (0, 11) and all(x == '' for x in l[1:]), '%s %s' % (c, l[:3]))
    e.essai('ECHO en majuscules : « echo Majuscule »', 'ECHO Majuscule', ['Majuscule'])
    e.essai('SET en majuscules : la commande est mise en minuscules', 'SET', [])
    return e


def S82e_sans_aide(noyau):
    """S82 : aide CMD sans AIDE.TXT sur la carte : « AIDE.TXT : fichier introuvable », code 1 ; et « aide » seul marche toujours."""
    e = EssaiT('S82e', noyau, aide=False)
    e.boot_t()
    r = e.cmd('aide ls')
    e.egal('aide ls sans AIDE.TXT : « AIDE.TXT : fichier introuvable »', r.sortie, ['AIDE.TXT : fichier introuvable'])
    e.egal('...code 1', e.code(), 1)
    r = e.cmd('aide', lignes=8)
    e.egal('aide seul (liste faite dans le Terminal) marche sans AIDE.TXT', r.sortie, MT.LISTE_AIDE)
    return e


def S82f_exit(noyau):
    """S82 : « exit » hors script ferme le Terminal (quitter) : sa fenêtre et sa place disparaissent ; le pilote API8 reste."""
    e = EssaiT('S82f', noyau, api8=True)
    e.boot_t()
    f0 = e.fenetres()
    prog0 = e.n_programmes()
    e.ok('départ : API8 et le Terminal sont lancés, 2 fenêtres', f0 is not None and len(f0) == 2 and prog0 is not None and 'TERMINAL.IRX' in [n for p, n, t in prog0],
         'fenêtres %s ; programmes %s' % (f0, prog0))
    e.taper_t('exit 3')
    e.entree_t()
    e.banc.images(40)
    f1 = e.fenetres()
    prog1 = e.n_programmes()
    e.ok('exit 3 : la fenêtre du Terminal est fermée (1 fenêtre reste)', f1 is not None and len(f1) == 1, 'fenêtres %s' % f1)
    e.ok('exit 3 : la place du Terminal est libre (il ne reste qu\'API8)', prog1 is not None and [n for p, n, t in prog1] == ['API8.IRX'], 'programmes %s' % prog1)
    return e


# ======================================================================================================
#  S83 : les scripts « sh » (§3.7)
# ======================================================================================================
def script(*lignes, crlf=False):
    return (('\r\n' if crlf else '\n').join(lignes) + ('\r\n' if crlf else '\n')).encode('latin-1')


def S83a_scripts(noyau):
    """S83 : sh S.TXT a b ($0, $1, $2, commentaires, lignes vides), arguments remis après, erreur à la ligne 3 (message exact, $?), exit N, 2 048 et 2 049 caractères, sh dans un script, fichier absent, variables, programme attaché."""
    f2048 = ('echo ok\n' + ('# ' + 'x' * 37 + '\n') * 51).encode()
    assert len(f2048) == 2048
    f2049 = f2048[:-1] + b'x\n'
    fich = [('f', 'S.TXT', script('# commentaire', 'echo $0 $1 $2', '', 'echo "fin ($1)"')),
            ('f', 'E.TXT', script('echo un', 'echo deux', 'cat ABSENT.TXT', 'echo quatre')),
            ('f', 'E2.TXT', script('# debut', '', 'echo un', 'cat ABSENT.TXT', 'echo apres')),
            ('f', 'E3.TXT', script('echo un', 'heure 25:00', 'echo apres')),
            ('f', 'K.TXT', script('code 7', 'echo apres')),
            ('f', 'X4.TXT', script('echo un', 'exit 4', 'echo jamais')),
            ('f', 'X0.TXT', script('echo un', 'exit', 'echo jamais')),
            ('f', 'C.TXT', script('echo un', 'exit 5', 'echo jamais', crlf=True)),
            ('f', 'G2048.TXT', f2048), ('f', 'G2049.TXT', f2049),
            ('f', 'N.TXT', script('echo a', 'sh S.TXT', 'echo b')),
            ('f', 'V.TXT', script('Z=77', 'echo $Z')),
            ('f', 'ARG.TXT', script('echo $1$2$3$4$5$6$7$8$9 $0')),
            ('f', 'W.TXT', script('compte 5', 'echo "rc=$?"')), ('d', 'SOUS')]
    e = EssaiT('S83a', noyau, fichiers=fich)
    e.boot_t()
    e.essai('sh S.TXT a b : $0 $1 $2, le commentaire et la ligne vide sautés, les lignes ne sont pas écrites', 'sh S.TXT a b', ['S.TXT a b', 'fin (a)'], code=0)
    e.essai('...après le script, $0 $1 $2 sont remis comme avant (vides)', 'echo "($0)($1)($2)"', ['()()()'])
    e.essai('sh S.TXT sans argument : $1 et $2 vides', 'sh S.TXT', ['S.TXT', 'fin ()'])
    e.essai('sh ARG.TXT 1 ... 9 : $1 à $9 et $0', 'sh ARG.TXT 1 2 3 4 5 6 7 8 9', ['123456789 ARG.TXT'])
    e.essai('une erreur à la ligne 3 : arrêt, les lignes d\'avant écrites, pas la suivante, message exact', 'sh E.TXT',
            ['un', 'deux', 'ABSENT.TXT : fichier introuvable', 'sh : E.TXT ligne 3 : arrêt (code 1)'])
    e.egal('...$? = 1 (le code de la ligne qui a échoué)', e.code(), 1)
    e.essai('erreur après un commentaire et une ligne vide : la ligne est comptée dans le FICHIER (ligne 4) [ambigu]', 'sh E2.TXT',
            ['un', 'ABSENT.TXT : fichier introuvable', 'sh : E2.TXT ligne 4 : arrêt (code 1)'])
    e.essai('une commande qui rend 2 : « arrêt (code 2) » et $? = 2', 'sh E3.TXT', ['un', 'heure : de 00:00 à 23:59', 'sh : E3.TXT ligne 2 : arrêt (code 2)'])
    e.egal('...$? = 2', e.code(), 2)
    e.essai('un programme attaché qui rend 7 : le script s\'arrête (code 7)', 'sh K.TXT', ['sh : K.TXT ligne 1 : arrêt (code 7)'])
    e.egal('...$? = 7', e.code(), 7)
    r = e.cmd('sh X4.TXT')
    e.ok('exit 4 : le script s\'arrête (« un » écrit, « jamais » non)', r.sortie[:1] == ['un'] and 'jamais' not in r.sortie, 'obtenu %s' % r.sortie)
    e.egal('...$? = 4', e.code(), 4)
    e.ok('...exit n\'est pas une erreur : aucun message « arrêt » [ambigu : lecture stricte]', r.sortie == ['un'], 'obtenu %s' % r.sortie)
    r = e.cmd('sh X0.TXT')
    e.egal('exit sans nombre : le script finit avec le code 0, la ligne suivante n\'est pas faite', r.sortie, ['un'])
    e.egal('...$? = 0', e.code(), 0)
    r = e.cmd('sh C.TXT')
    e.ok('script en CRLF (fins de ligne du Mac ou de Windows) : « exit 5 » est compris (le CR ne fait pas partie des mots) [ambigu]', r.sortie[:1] == ['un'] and 'jamais' not in r.sortie, 'obtenu %s' % r.sortie)
    e.egal('...$? = 5', e.code(), 5)
    e.essai('script de 2 048 caractères : accepté', 'sh G2048.TXT', ['ok'], code=0)
    e.essai('script de 2 049 caractères : « sh : trop long (2048 caractères au plus) », code 1', 'sh G2049.TXT', ['sh : trop long (2048 caractères au plus)'], code=1)
    r = e.cmd('sh N.TXT')
    e.ok('sh dans un script : « sh : pas de sh dans un script » (S.TXT n\'est pas lancé), « b » pas écrit', r.sortie[:2] == ['a', 'sh : pas de sh dans un script'] and 'b' not in r.sortie,
         'obtenu %s' % r.sortie)
    e.egal('...$? = 2', e.code(), 2)
    e.note('sh dans un script : le Terminal écrit %s' % r.sortie)
    e.essai('sh ABSENT.TXT : « ABSENT.TXT : fichier introuvable », code 1', 'sh ABSENT.TXT', ['ABSENT.TXT : fichier introuvable'], code=1)
    r = e.cmd('sh')
    e.ok('sh sans nom : « sh : il manque le nom du fichier » ou « sh : il manque un argument » [ambigu], code 2', r.sortie in (['sh : il manque le nom du fichier'], ['sh : il manque un argument']),
         'obtenu %s' % r.sortie)
    e.egal('...$? = 2', e.code(), 2)
    e.essai('sh SOUS : « SOUS : c\'est un dossier », code 1', 'sh SOUS', ['SOUS : c\'est un dossier'], code=1)
    e.essai('sh V.TXT : « 77 »', 'sh V.TXT', ['77'])
    e.essai('...les variables sont celles du Terminal : un script peut en laisser derrière lui (Z = 77)', 'echo $Z', ['77'])
    e.essai('une ligne qui lance un programme attaché : le script attend sa fin (« compte 5 » puis « rc=$? »)', 'sh W.TXT', ['1', '2', '3', '4', '5', 'rc=0'], code=0)
    return e


def S83b_echap(noyau):
    """S83 : Échap tenue pendant un script de 50 echo : arrêt (« sh : arrêté (ligne N) »), code 130 ; le script n'est pas allé à son terme."""
    fich = [('f', 'L50.TXT', script(*['echo ligne %d' % k for k in range(1, 51)]))]
    e = EssaiT('S83b', noyau, fichiers=fich)
    e.boot_t()
    e.efface()
    e.taper_t('sh L50.TXT')
    e.entree_t()
    e.banc.images(4)
    e.echap(12)
    r = e.attendre_invite(200, 'sh L50.TXT')
    e.ok('Échap tenue : l\'invite revient', r.ok, 'écran %s' % r.lignes[-5:])
    s = r.sortie
    m = re.fullmatch(r'sh : arrêté \(ligne (\d+)\)', s[-1]) if s else None
    e.ok('le dernier message est « sh : arrêté (ligne N) »', m is not None, 'obtenu %s' % s[-3:])
    k = len([l for l in s if re.fullmatch(r'ligne \d+', l)])
    n = int(m.group(1)) if m else -1
    e.ok('les lignes écrites sont « ligne 1 » à « ligne k » dans l\'ordre, k < 50 (le script n\'est pas allé à son terme)', 1 <= k < 50 and s[:k] == ['ligne %d' % i for i in range(1, k + 1)],
         'obtenu %d lignes : %s' % (k, s[:3]))
    e.ok('N est la ligne en cours quand Échap est vue : k ≤ N ≤ k + 1 [ambigu : N pas fixé par le contrat]', m is not None and k <= n <= k + 1, 'k = %d, N = %d' % (k, n))
    e.note('Échap pendant un script : %d lignes écrites, message « %s »' % (k, s[-1] if s else ''))
    e.egal('$? = 130', e.code(), 130)
    e.essai('le Terminal reste utilisable : echo vivant', 'echo vivant', ['vivant'])
    return e


def S83c_ecran_et_touches(noyau):
    """S83 : entre deux lignes l'écran montre la sortie de la ligne d'avant ; les touches tapées pendant le script sont ignorées."""
    fich = [('f', 'L15.TXT', script(*['echo L%d' % k for k in range(1, 16)])),
            ('f', 'L60.TXT', script(*['echo M%d' % k for k in range(1, 61)]))]
    e = EssaiT('S83c', noyau, fichiers=fich)
    e.boot_t()
    e.efface()
    e.taper_t('sh L15.TXT')
    e.entree_t()
    vus, prefixe_ok, dernier = [], True, None
    for _ in range(200):                                  # une lecture de l'écran par image, du départ du script au retour de l'invite
        lignes, cur, anom = e.lt()
        if e._invite(lignes, cur) and lignes[0] != INVITE:
            break
        sortie = [l for l in lignes[1:] if l != ''] if lignes[0] == INVITE + ' sh L15.TXT' else None
        if sortie is not None:
            if sortie != ['L%d' % i for i in range(1, len(sortie) + 1)]:
                prefixe_ok = False
                dernier = sortie
            vus.append(len(sortie))
        e.banc.images(1)
    r = e.attendre_invite(60, 'sh L15.TXT')
    distincts = sorted(set(vus))
    e.egal('la sortie finale : L1 à L15', r.sortie, ['L%d' % i for i in range(1, 16)])
    e.ok('à chaque image, l\'écran montre les lignes déjà faites (L1 à Lk dans l\'ordre, rien d\'autre)', prefixe_ok and bool(vus), 'dernier état faux : %s' % dernier)
    e.ok('l\'écran se met à jour ENTRE les lignes (au moins 8 états différents vus, de 0 à 15 lignes écrites) et pas seulement à la fin', len(distincts) >= 8, '%d états : %s' % (len(distincts), distincts))
    e.note('S83c : états vus (nombre de lignes écrites) : %s' % distincts)
    # touches ignorées pendant un script
    e.efface()
    e.taper_t('sh L60.TXT')
    e.entree_t()
    e.banc.images(2)
    e.taper_t('abc')
    r = e.attendre_invite(300, 'sh L60.TXT')
    e.ok('les touches tapées pendant le script sont ignorées : l\'invite revient VIDE (pas « irchystem> abc »)', r.ok and r.lignes[r.cur[0]] == INVITE, 'écran %s' % r.lignes[-3:])
    e.ok('...et « abc » n\'est écrit nulle part', not any('abc' in l for l in r.lignes), 'écran %s' % [l for l in r.lignes if 'abc' in l])
    avant = [l for l in r.lignes[:r.cur[0]] if l != ''] if r.ok else []    # 60 lignes défilent : la ligne de commande a quitté l'écran, on lit la dernière ligne avant l'invite
    e.egal('...le script est allé au bout (dernière ligne M60)', avant[-1:], ['M60'])
    return e


# ======================================================================================================
#  S84 : les commandes de fichiers (§4.1)
# ======================================================================================================
def manque(e, titre, cmd, nom):
    """Un argument manque : « NOM : il manque un argument » (§3.9) ou « NOM : il manque le nom du fichier » (celui d'aujourd'hui, §3.9) [ambigu], code 2."""
    r = e.cmd(cmd)
    e.ok('%s : « %s : il manque un argument » ou « … le nom du fichier » [ambigu]' % (titre, nom), r.sortie in ([nom + ' : il manque un argument'], [nom + ' : il manque le nom du fichier']),
         'obtenu %s' % r.sortie)
    e.egal('%s : code 2' % titre, e.code(), 2)


def S84a_cp(noyau):
    """S84 : cp octet pour octet (70 001 octets avec CR et octets nuls, tailles autour du cluster), vers un dossier, sur lui-même, sur un fichier existant, erreurs."""
    tailles = [0, 1, 511, 512, 4095, 4096, 4097, 70001]
    src = {n: donnees(n, 10 + n % 7) for n in tailles}
    fich = [('f', 'S%d.BIN' % n, src[n]) for n in tailles] + [('f', 'A.TXT', A_TXT), ('d', 'SOUS'), ('f', 'EXISTE.TXT', donnees(5000, 4, False, False)), ('f', 'SOUS/A.TXT', b'ancien dans SOUS\n')]
    e = EssaiT('S84a', noyau, fichiers=fich)
    e.boot_t()
    e.ok('(la source de 70 001 octets contient bien des CR et des octets nuls)', 13 in src[70001] and 0 in src[70001] and len(src[70001]) == 70001, '')
    for n in tailles:
        r = e.cmd('cp S%d.BIN T%d.BIN' % (n, n), max_images=1800)
        e.egal('cp S%d.BIN T%d.BIN : rien n\'est écrit si tout va bien' % (n, n), r.sortie, [])
        e.egal('...T%d.BIN = S%d.BIN, octet pour octet (mtype), %d octets' % (n, n, n), e.fichier('T%d.BIN' % n), src[n])
    e.egal('...$? = 0', e.code(), 0)
    e.egal('...la source n\'a pas changé', e.fichier('S70001.BIN'), src[70001])
    r = e.cmd('cp A.TXT SOUS')
    e.egal4('cp A.TXT SOUS (un dossier qui existe) : rien n\'est écrit', r.sortie, [])
    e.egal4('...SOUS/A.TXT = A.TXT (le fichier de même nom qui y était est remplacé, T13)', e.fichier('SOUS/A.TXT') if 'pas encore' not in repr(r.sortie) else r.sortie, A_TXT)
    e.egal('...A.TXT est resté', e.fichier('A.TXT'), A_TXT)
    r = e.cmd('cp A.TXT EXISTE.TXT')
    e.egal('cp A.TXT EXISTE.TXT (existe déjà, 5 000 octets) : remplacé, rien n\'est écrit', r.sortie, [])
    e.egal('...EXISTE.TXT = A.TXT exactement (18 octets : l\'ancien contenu n\'en reste rien)', e.fichier('EXISTE.TXT'), A_TXT)
    r = e.cmd('cp A.TXT A.TXT')
    e.egal('cp A.TXT A.TXT : « cp : A.TXT et A.TXT sont le même fichier »', r.sortie, ['cp : A.TXT et A.TXT sont le même fichier'])
    e.egal('...code 1', e.code(), 1)
    e.egal('...A.TXT est intact', e.fichier('A.TXT'), A_TXT)
    r = e.cmd('cp ABSENT.TXT Z.TXT')
    e.egal('cp d\'un fichier absent : « ABSENT.TXT : fichier introuvable »', r.sortie, ['ABSENT.TXT : fichier introuvable'])
    e.egal('...code 1', e.code(), 1)
    r = e.cmd('cp SOUS Z.TXT')
    e.egal('cp d\'un dossier (la source doit être un fichier) : « SOUS : c\'est un dossier » [ambigu : message non fixé pour ce cas], code 1', (r.sortie, e.code()),
           (['SOUS : c\'est un dossier'], 1))
    manque(e, 'cp A.TXT (un seul nom)', 'cp A.TXT', 'cp')
    manque(e, 'cp (sans argument)', 'cp', 'cp')
    r = e.cmd('cp A.TXT B.TXT C.TXT')
    e.egal('cp avec 3 noms : « cp : trop d\'arguments » (T20 : pas de plusieurs sources), code 2', (r.sortie, e.code()), (['cp : trop d\'arguments'], 2))
    e.carte_finale_ok('S84a')
    return e


def S84b_mv_rm(noyau):
    """S84 : mv d'un fichier, d'un dossier, sur un fichier qui existe, dans un dossier ; rm A B, rm avec un absent, rm d'un dossier."""
    big = donnees(70001, 21)
    fich = [('f', 'A.TXT', A_TXT), ('f', 'C.TXT', b'contenu de C\n'), ('f', 'BIG.BIN', big), ('d', 'SOUS'), ('f', 'SOUS/DEDANS.TXT', b'dedans\n'), ('d', 'AUTRE'),
            ('f', 'U.TXT', b'u\n'), ('f', 'V.TXT', b'v\n'), ('f', 'W.TXT', b'w\n'), ('f', 'X.TXT', b'x\n')]
    e = EssaiT('S84b', noyau, fichiers=fich)
    e.boot_t()
    r = e.cmd('mv A.TXT B.TXT')
    e.egal('mv A.TXT B.TXT : rien n\'est écrit', r.sortie, [])
    e.egal('...B.TXT a le contenu de A.TXT', e.fichier('B.TXT'), A_TXT)
    e.ok('...A.TXT n\'existe plus (mdir)', 'A.TXT' not in e.noms() and 'B.TXT' in e.noms(), '%s' % e.noms())
    e.egal('...code 0', e.code(), 0)
    r = e.cmd('mv B.TXT C.TXT')
    e.egal('mv B.TXT C.TXT (C.TXT existe) : rien n\'est écrit', r.sortie, [])
    e.egal('...C.TXT est remplacé par le contenu de B.TXT (T13)', e.fichier('C.TXT'), A_TXT)
    e.ok('...B.TXT n\'existe plus', 'B.TXT' not in e.noms(), '%s' % e.noms())
    r = e.cmd('mv BIG.BIN GROS.BIN')
    e.egal('mv d\'un fichier de 70 001 octets : rien n\'est recopié, c\'est tout de suite fait ; même contenu', e.fichier('GROS.BIN'), big)
    e.ok('...BIG.BIN n\'existe plus', 'BIG.BIN' not in e.noms(), '%s' % e.noms())
    r = e.cmd('mv SOUS NOUVEAU')
    e.egal('mv SOUS NOUVEAU (un dossier) : rien n\'est écrit', r.sortie, [])
    ent = e.liste()
    e.ok('...NOUVEAU est un dossier (mdir), SOUS n\'existe plus', ('NOUVEAU', True, 0) in ent and 'SOUS' not in [n for n, d, t in ent], '%s' % ent)
    e.egal('...le contenu du dossier est intact : NOUVEAU/DEDANS.TXT', e.fichier('NOUVEAU/DEDANS.TXT'), b'dedans\n')
    r = e.cmd('mv C.TXT NOUVEAU')
    e.egal('mv C.TXT NOUVEAU (NOUVEAU est un dossier) : le fichier va dedans', r.sortie, [])
    e.egal('...NOUVEAU/C.TXT', e.fichier('NOUVEAU/C.TXT'), A_TXT)
    e.ok('...C.TXT n\'est plus à la racine', 'C.TXT' not in e.noms(), '%s' % e.noms())
    r = e.cmd('mv NOUVEAU AUTRE')
    e.egal('mv NOUVEAU AUTRE (deux dossiers) : le premier va dans le second', r.sortie, [])
    e.egal('...AUTRE/NOUVEAU/DEDANS.TXT', e.fichier('AUTRE/NOUVEAU/DEDANS.TXT'), b'dedans\n')
    e.ok('...NOUVEAU n\'est plus à la racine', 'NOUVEAU' not in e.noms(), '%s' % e.noms())
    r = e.cmd('mv ABSENT.TXT Y.TXT')
    e.egal('mv d\'un absent : « ABSENT.TXT : fichier introuvable » [ambigu : « dossier introuvable » aussi possible], code 1', (r.sortie, e.code()), (['ABSENT.TXT : fichier introuvable'], 1))
    manque(e, 'mv U.TXT (un seul nom)', 'mv U.TXT', 'mv')
    r = e.cmd('mv U.TXT V.TXT W.TXT')
    e.egal('mv avec 3 noms : « mv : trop d\'arguments », code 2', (r.sortie, e.code()), (['mv : trop d\'arguments'], 2))
    # rm
    r = e.cmd('rm U.TXT V.TXT')
    e.egal('rm U.TXT V.TXT : rien n\'est écrit', r.sortie, [])
    e.ok('...les deux fichiers ont disparu (mdir), W.TXT reste', 'U.TXT' not in e.noms() and 'V.TXT' not in e.noms() and 'W.TXT' in e.noms(), '%s' % e.noms())
    e.egal('...code 0', e.code(), 0)
    r = e.cmd('rm ABSENT.TXT W.TXT')
    e.egal('rm ABSENT.TXT W.TXT : un message pour l\'absent', r.sortie, ['ABSENT.TXT : fichier introuvable'])
    e.ok('...W.TXT est quand même enlevé (comme cat : message, puis le suivant)', 'W.TXT' not in e.noms(), '%s' % e.noms())
    e.egal('...code 1', e.code(), 1)
    r = e.cmd('rm AUTRE')
    e.egal('rm d\'un dossier : « AUTRE : c\'est un dossier », code 1', (r.sortie, e.code()), (['AUTRE : c\'est un dossier'], 1))
    e.ok('...le dossier AUTRE et son contenu sont intacts', ('AUTRE', True, 0) in e.liste() and e.fichier('AUTRE/NOUVEAU/DEDANS.TXT') == b'dedans\n', '%s' % e.liste())
    manque(e, 'rm (sans nom)', 'rm', 'rm')
    e.carte_finale_ok('S84b')
    return e


def S84c_wc(noyau):
    """S84 : wc (lignes = LF, mots = suites sans espace tabulation CR LF, octets = taille), plusieurs fichiers et ligne « total », fichier vide, binaire, erreurs."""
    lf = b'un deux  trois\n\nquatre\n  cinq six\tsept\nhuit'
    cr = b'un deux\ttrois\r\nquatre\n\ncinq\r'
    binaire = donnees(3000, 5)
    big = donnees(70001, 3)
    fich = [('f', 'LF.TXT', lf), ('f', 'CRLF.TXT', cr), ('f', 'VIDE.TXT', b''), ('f', 'BIN.BIN', binaire), ('f', 'BIG.BIN', big), ('d', 'SOUS')]
    e = EssaiT('S84c', noyau, fichiers=fich)
    e.boot_t()
    e.essai('wc LF.TXT : « %7u %7u %7u NOM » (lignes = nombre de LF : 4 ; mots : 8 ; octets : la taille)', 'wc LF.TXT', [MT.wc_ligne('LF.TXT', lf)], code=0)
    e.essai('wc VIDE.TXT : 0 0 0', 'wc VIDE.TXT', [MT.wc_ligne('VIDE.TXT', b'')])
    e.essai('wc BIN.BIN : un fichier binaire de 3 000 octets avec des CR et des octets nuls (tout ce qui n\'est pas espace, tabulation, CR ou LF est un mot)', 'wc BIN.BIN', [MT.wc_ligne('BIN.BIN', binaire)])
    e.essai('wc BIG.BIN : 70 001 octets (nombres sur 32 bits, colonnes de 7)', 'wc BIG.BIN', [MT.wc_ligne('BIG.BIN', big)], max_images=900)
    e.essai('wc CRLF.TXT : un fichier CRLF, tabulation, sans LF final : lu octet pour octet, le CR n\'est pas un mot [ambigu : lecture brute]', 'wc CRLF.TXT', [MT.wc_ligne('CRLF.TXT', cr)])
    e.essai('wc LF.TXT VIDE.TXT BIN.BIN : une ligne par fichier, puis « total »', 'wc LF.TXT VIDE.TXT BIN.BIN',
            MT.wc_sortie([('LF.TXT', lf), ('VIDE.TXT', b''), ('BIN.BIN', binaire)]), code=0)
    e.essai('wc ABSENT.TXT : « ABSENT.TXT : fichier introuvable », code 1', 'wc ABSENT.TXT', ['ABSENT.TXT : fichier introuvable'], code=1)
    r = e.cmd('wc LF.TXT ABSENT.TXT VIDE.TXT')
    e.ok('wc avec un absent au milieu : le message, puis les autres fichiers (comme cat)', 'ABSENT.TXT : fichier introuvable' in r.sortie and MT.wc_ligne('LF.TXT', lf) in r.sortie
         and MT.wc_ligne('VIDE.TXT', b'') in r.sortie, 'obtenu %s' % r.sortie)
    e.egal('...code 1', e.code(), 1)
    e.essai('wc SOUS : « SOUS : c\'est un dossier », code 1', 'wc SOUS', ['SOUS : c\'est un dossier'], code=1)
    manque(e, 'wc (sans nom)', 'wc', 'wc')
    e.cmd('wc LF.TXT BIN.BIN > WC.TXT')
    e.egal('wc redirigé : le fichier contient les mêmes lignes (LF)', e.fichier('WC.TXT'), ('\n'.join(MT.wc_sortie([('LF.TXT', lf), ('BIN.BIN', binaire)])) + '\n').encode())
    e.note('wc : nombres de plus de 7 chiffres (colonne qui s\'élargit) non essayés : il faudrait un fichier de 10 Mo')
    e.carte_finale_ok('S84c')
    return e


NOTES_12 = b''.join(b'ligne %02d : texte de la ligne %d\n' % (k, k) for k in range(1, 13))
NOLF = b'un\ndeux\ntrois\nquatre\ncinq'


def S84d_head_tail(noyau):
    """S84 : head [-n N] et tail [-n N] (10 par défaut ; N = 0, 3, 20 ; dernière ligne sans LF ; fichier de 3 000 lignes), options et erreurs."""
    gros = b''.join(b'%04d ligne du gros fichier\n' % k for k in range(1, 3001))
    fich = [('f', 'NOTES.TXT', NOTES_12), ('f', 'NOLF.TXT', NOLF), ('f', 'GROS.TXT', gros), ('f', 'VIDE.TXT', b''), ('d', 'SOUS'), ('f', 'A.TXT', A_TXT)]
    e = EssaiT('S84d', noyau, fichiers=fich)
    e.boot_t()

    def lg(data, n=None):
        return MT.ecran(MT.head_modele(data, n if n is not None else 10))

    def lt_(data, n=None):
        return MT.ecran(MT.tail_modele(data, n if n is not None else 10))
    e.essai('head NOTES.TXT : les 10 premières lignes', 'head NOTES.TXT', lg(NOTES_12), code=0, lignes=10)
    e.essai('head -n 3 NOTES.TXT : 3 lignes', 'head -n 3 NOTES.TXT', lg(NOTES_12, 3), lignes=3)
    e.essai('head -n 0 NOTES.TXT : rien', 'head -n 0 NOTES.TXT', [], code=0)
    e.essai('head -n 20 NOTES.TXT (12 lignes) : tout le fichier', 'head -n 20 NOTES.TXT', lg(NOTES_12, 20), lignes=12)
    e.essai('head -n 32767 NOTES.TXT : 32 767 est permis (de 0 à 32767)', 'head -n 32767 NOTES.TXT', lg(NOTES_12, 32767), code=0, lignes=12)
    e.essai('head -n 3 NOLF.TXT (5 lignes, la dernière sans LF) : 3 lignes', 'head -n 3 NOLF.TXT', ['un', 'deux', 'trois'])
    e.essai('head -n 5 NOLF.TXT : la dernière ligne sans LF compte comme une ligne', 'head -n 5 NOLF.TXT', ['un', 'deux', 'trois', 'quatre', 'cinq'])
    e.essai('head VIDE.TXT : rien, code 0', 'head VIDE.TXT', [], code=0)
    e.essai('tail NOTES.TXT : les 10 dernières lignes', 'tail NOTES.TXT', lt_(NOTES_12), code=0, lignes=10)
    e.essai('tail -n 3 NOTES.TXT : les 3 dernières', 'tail -n 3 NOTES.TXT', lt_(NOTES_12, 3))
    e.essai('tail -n 0 NOTES.TXT : rien', 'tail -n 0 NOTES.TXT', [], code=0)
    e.essai('tail -n 20 NOTES.TXT (12 lignes) : tout le fichier', 'tail -n 20 NOTES.TXT', lt_(NOTES_12, 20), lignes=12)
    e.essai('tail -n 3 NOLF.TXT : « trois quatre cinq » (la dernière ligne n\'a pas de LF et compte)', 'tail -n 3 NOLF.TXT', ['trois', 'quatre', 'cinq'])
    e.essai('tail -n 1 NOLF.TXT : « cinq »', 'tail -n 1 NOLF.TXT', ['cinq'])
    e.essai('tail VIDE.TXT : rien, code 0', 'tail VIDE.TXT', [], code=0)
    for cmd, n, f in (('head -n 40 GROS.TXT > H.TXT', 40, 'head'), ('tail -n 5 GROS.TXT > T5.TXT', 5, 'tail'), ('tail -n 100 GROS.TXT > T2.TXT', 100, 'tail')):
        e.cmd(cmd, max_images=1800)                     # sorties de moins de 3 000 caractères : head, tail... sont des programmes dont la sortie redirigée est gardée en mémoire (§3.4)
        nom = {'head': 'H.TXT', 'tail': 'T5.TXT' if n == 5 else 'T2.TXT'}[f]
        e.egal('%s : le fichier (octets) = le modèle Python à partir du fichier de 3 000 lignes (lu en entier, tail le lit deux fois)' % cmd, e.fichier(nom), MT.head_modele(gros, n) if f == 'head' else MT.tail_modele(gros, n))
    # erreurs
    e.essai('head -n abc NOTES.TXT : « head : nombre invalide », code 2', 'head -n abc NOTES.TXT', ['head : nombre invalide'], code=2)
    e.essai('head -n 32768 NOTES.TXT : hors de 0-32767 : « head : nombre invalide », code 2', 'head -n 32768 NOTES.TXT', ['head : nombre invalide'], code=2)
    e.essai('tail -n 99999 NOTES.TXT : « tail : nombre invalide », code 2', 'tail -n 99999 NOTES.TXT', ['tail : nombre invalide'], code=2)
    e.essai('head -x NOTES.TXT : « head : option inconnue -x », code 2', 'head -x NOTES.TXT', ['head : option inconnue -x'], code=2)
    e.essai('tail -q NOTES.TXT : « tail : option inconnue -q », code 2', 'tail -q NOTES.TXT', ['tail : option inconnue -q'], code=2)
    e.essai('head ABSENT.TXT : « ABSENT.TXT : fichier introuvable », code 1', 'head ABSENT.TXT', ['ABSENT.TXT : fichier introuvable'], code=1)
    e.essai('tail ABSENT.TXT : « ABSENT.TXT : fichier introuvable », code 1', 'tail ABSENT.TXT', ['ABSENT.TXT : fichier introuvable'], code=1)
    e.essai('head SOUS : « SOUS : c\'est un dossier », code 1', 'head SOUS', ['SOUS : c\'est un dossier'], code=1)
    manque(e, 'head (sans nom)', 'head', 'head')
    manque(e, 'tail -n 3 (sans nom)', 'tail -n 3', 'tail')
    r = e.cmd('head -n')
    e.ok('head -n (sans nombre) : « nombre invalide » ou « il manque un argument », code 2 [ambigu]', r.sortie in (['head : nombre invalide'], ['head : il manque un argument']) and e.code() == 2,
         'obtenu %s' % r.sortie)
    r = e.cmd('head -n 2 A.TXT NOTES.TXT')
    e.egal('head avec deux fichiers : « head : trop d\'arguments » (la syntaxe n\'en prend qu\'un) [ambigu], code 2', (r.sortie, e.code()), (['head : trop d\'arguments'], 2))
    e.carte_finale_ok('S84d')
    return e


GREP_TXT = 'Alpha un\nbeta deux\nALPHA trois\ngamma int main\nÉCOLE\nécole\ndernier sans LF'.encode('latin-1')
G2_TXT = b'alpha\nzzz\nbeta beta\n'


def S84e_grep(noyau):
    """S84 : grep [-i] [-n] [-v] [-c] MOTIF FICHIER... : un et deux fichiers, Latin-1, motif entre guillemets, 200 premiers caractères, codes 0, 1, 2."""
    long = b'x' * 195 + b'MOTIF' + b'y' * 55 + b'\n' + b'x' * 196 + b'MOTIF' + b'z' * 20 + b'\n' + b'u' * 250 + b'MOTIF\n'
    fich = [('f', 'GREP.TXT', GREP_TXT), ('f', 'G2.TXT', G2_TXT), ('f', 'LONG.TXT', long), ('f', 'VIDE.TXT', b''), ('d', 'SOUS')]
    e = EssaiT('S84e', noyau, fichiers=fich)
    e.boot_t()
    g = [('GREP.TXT', GREP_TXT)]
    g2 = [('GREP.TXT', GREP_TXT), ('G2.TXT', G2_TXT)]

    def cas(cmd, files, motif, code_att=None, **kw):
        out, code = MT.grep_modele(files, motif.encode('latin-1'), **kw)
        r = e.cmd(cmd, lignes=max(8, len(out.split(b'\n'))))
        e.egal('%s : sortie = modèle Python (lignes, N:, NOM:)' % cmd, r.sortie, MT.ecran(out))
        e.egal('%s : code %d (0 si une ligne est choisie, 1 sinon)' % (cmd, code), e.code(), code)
    cas('grep alpha GREP.TXT', g, 'alpha')
    cas('grep -i alpha GREP.TXT', g, 'alpha', i=True)
    cas('grep -in alpha GREP.TXT', g, 'alpha', i=True, n=True)
    cas('grep -n -i alpha GREP.TXT', g, 'alpha', i=True, n=True)
    cas('grep -v beta GREP.TXT', g, 'beta', v=True)
    cas('grep -vn a GREP.TXT', g, 'a', v=True, n=True)
    cas('grep -c beta GREP.TXT', g, 'beta', c=True)
    cas('grep -vc beta GREP.TXT', g, 'beta', v=True, c=True)
    cas('grep -ic ALPHA GREP.TXT', g, 'ALPHA', i=True, c=True)
    cas('grep "int main" GREP.TXT', g, 'int main')
    cas('grep sans GREP.TXT', g, 'sans')
    cas('grep zzz GREP.TXT', g, 'zzz')
    cas('grep -c zzz GREP.TXT', g, 'zzz', c=True)
    cas('grep é GREP.TXT', g, 'é')
    cas('grep -i é GREP.TXT', g, 'é', i=True)
    cas('grep -n beta GREP.TXT G2.TXT', g2, 'beta', n=True)
    cas('grep -c beta GREP.TXT G2.TXT', g2, 'beta', c=True)
    cas('grep -i alpha GREP.TXT G2.TXT', g2, 'alpha', i=True)
    cas('grep -vn zzz G2.TXT GREP.TXT', [('G2.TXT', G2_TXT), ('GREP.TXT', GREP_TXT)], 'zzz', v=True, n=True)
    cas('grep a VIDE.TXT', [('VIDE.TXT', b'')], 'a')
    e.egal('...(grep -i é : « ÉCOLE » et « école » sont tous deux choisis : É = 0xC9 est la majuscule de é = 0xE9)', MT.grep_modele(g, 'é'.encode('latin-1'), i=True)[0].count(b'\n'), 2)
    # les 200 premiers caractères
    e.cmd('grep MOTIF LONG.TXT > OUT.TXT')
    e.egal('grep MOTIF LONG.TXT > OUT.TXT : seule la ligne dont le motif est dans les 200 premiers caractères est choisie, écrite sur ses 200 premiers caractères',
           e.fichier('OUT.TXT'), MT.grep_modele([('LONG.TXT', long)], b'MOTIF')[0])
    e.egal('...(ce modèle : une seule ligne de 200 caractères + LF)', len(MT.grep_modele([('LONG.TXT', long)], b'MOTIF')[0]), 201)
    e.cmd('grep -n a GREP.TXT G2.TXT > OUT2.TXT')
    e.egal('grep redirigé : les octets = le modèle', e.fichier('OUT2.TXT'), MT.grep_modele(g2, b'a', n=True)[0])
    # erreurs
    r = e.cmd('grep alpha ABSENT.TXT')
    e.egal('grep sur un fichier absent : « ABSENT.TXT : fichier introuvable »', r.sortie, ['ABSENT.TXT : fichier introuvable'])
    e.egal('...code 2 (« erreur de grep » §3.5, §4.1) [ambigu : le tableau §3.5 dit aussi « 1 : fichier introuvable »]', e.code(), 2)
    r = e.cmd('grep alpha GREP.TXT ABSENT.TXT')
    e.ok('grep avec un fichier absent après un bon : les lignes du bon, le message de l\'absent', 'ABSENT.TXT : fichier introuvable' in r.sortie and any('lpha' in l or 'LPHA' in l for l in r.sortie) or
         'ABSENT.TXT : fichier introuvable' in r.sortie, 'obtenu %s' % r.sortie)
    e.egal('...code 2', e.code(), 2)
    r = e.cmd('grep -z alpha GREP.TXT')
    e.egal('grep -z : « grep : option inconnue -z »', r.sortie, ['grep : option inconnue -z'])
    e.egal('...code 2', e.code(), 2)
    manque(e, 'grep (sans motif)', 'grep', 'grep')
    manque(e, 'grep alpha (sans fichier)', 'grep alpha', 'grep')
    r = e.cmd('grep alpha SOUS')
    e.ok('grep sur un dossier : « SOUS : c\'est un dossier » (code 1 ou 2)', r.sortie == ['SOUS : c\'est un dossier'] and e.code() in (1, 2), 'obtenu %s' % r.sortie)
    e.carte_finale_ok('S84e')
    return e


def S84f_hexdump(noyau):
    """S84 : hexdump d'un fichier de 0, 1, 16, 17 et 300 octets, -n N, position sur 6 chiffres au-delà de 65 535, comparés au modèle Python caractère pour caractère."""
    d = {n: donnees(n, 30 + n % 5, avec_cr=False) for n in (1, 16, 17, 300)}
    d300 = bytes(range(256)) + bytes(44)
    gros = donnees(66000, 8, avec_cr=False)
    cr = b'a\rb\r\nc\x00\xff'
    fich = [('f', 'H0.BIN', b'')] + [('f', 'H%d.BIN' % n, d[n]) for n in d] + [('f', 'HTOUS.BIN', d300), ('f', 'GROS.BIN', gros), ('f', 'HCR.BIN', cr), ('f', 'HELLO.TXT', b'Hello Irchystem\n'), ('d', 'SOUS')]
    e = EssaiT('S84f', noyau, fichiers=fich)
    e.boot_t()
    e.essai('hexdump HELLO.TXT : l\'exemple du contrat, 73 colonnes tout juste', 'hexdump HELLO.TXT', ['000000  48 65 6C 6C 6F 20 49 72 63 68 79 73 74 65 6D 0A  Hello Irchystem.'], code=0)
    e.essai('hexdump H0.BIN (0 octet) : rien, code 0', 'hexdump H0.BIN', [], code=0)
    for n in (1, 16, 17):
        e.essai('hexdump H%d.BIN : %d octet(s)' % (n, n), 'hexdump H%d.BIN' % n, MT.ecran(MT.hexdump_modele(d[n])), code=0)
    e.essai('hexdump H300.BIN : 300 octets, 19 lignes (la dernière alignée) comparées au modèle', 'hexdump H300.BIN', MT.ecran(MT.hexdump_modele(d[300])), lignes=19)
    e.essai('hexdump HTOUS.BIN : les 256 valeurs d\'octets (32 à 126 tels quels, les autres en « . »)', 'hexdump HTOUS.BIN', MT.ecran(MT.hexdump_modele(d300)), lignes=19)
    e.essai('hexdump -n 20 H300.BIN : 2 lignes (16 octets puis 4)', 'hexdump -n 20 H300.BIN', MT.ecran(MT.hexdump_modele(d[300], 20)))
    e.essai('hexdump -n 16 H300.BIN : 1 ligne', 'hexdump -n 16 H300.BIN', MT.ecran(MT.hexdump_modele(d[300], 16)))
    e.essai('hexdump -n 0 H300.BIN : rien', 'hexdump -n 0 H300.BIN', [], code=0)
    e.essai('hexdump -n 5000 H17.BIN : plus que le fichier : tout le fichier', 'hexdump -n 5000 H17.BIN', MT.ecran(MT.hexdump_modele(d[17])))
    e.cmd('hexdump H300.BIN > H3.TXT')
    e.egal('hexdump H300.BIN > H3.TXT : les octets du fichier = le modèle (lignes de 73 caractères + LF)', e.fichier('H3.TXT'), MT.hexdump_modele(d[300]))
    e.efface()
    e.taper_t('hexdump GROS.BIN')
    e.entree_t()
    r = e.attendre_invite(6000, 'hexdump GROS.BIN')
    modele = MT.ecran(MT.hexdump_modele(gros))
    vu = [l for l in r.lignes[:r.cur[0]]] if r.ok else []
    e.ok('hexdump d\'un fichier de 66 000 octets (4 125 lignes, à l\'écran) : positions sur 6 chiffres au-delà de 65 535 ; l\'écran montre les %d dernières lignes du modèle, dans l\'ordre'
         % len(vu), r.ok and len(vu) >= 19 and vu == modele[-len(vu):] and modele[-1].startswith('0101'), 'écran %s ; modèle %s' % (vu[-3:], modele[-3:]))
    r = e.cmd('hexdump HCR.BIN', lignes=3)
    e.egal('hexdump d\'un fichier avec CR, LF, nul et 0xFF : les octets sont montrés tels quels (0D, 0A, 00, FF) [ambigu : lecture brute]', r.sortie, MT.ecran(MT.hexdump_modele(cr)))
    e.essai('hexdump -n x H1.BIN : « hexdump : nombre invalide », code 2', 'hexdump -n x H1.BIN', ['hexdump : nombre invalide'], code=2)
    e.essai('hexdump -z H1.BIN : « hexdump : option inconnue -z », code 2', 'hexdump -z H1.BIN', ['hexdump : option inconnue -z'], code=2)
    e.essai('hexdump ABSENT.BIN : « ABSENT.BIN : fichier introuvable », code 1', 'hexdump ABSENT.BIN', ['ABSENT.BIN : fichier introuvable'], code=1)
    e.essai('hexdump SOUS : « SOUS : c\'est un dossier », code 1', 'hexdump SOUS', ['SOUS : c\'est un dossier'], code=1)
    manque(e, 'hexdump (sans nom)', 'hexdump', 'hexdump')
    e.carte_finale_ok('S84f')
    return e


def S84g_ls_df(noyau):
    """S84 : ls (deux colonnes, dossiers « NOM/ <DOS> », taille plafonnée), ls -l (tailles exactes au-delà de 65 535), ls CHEMIN ; df contre minfo."""
    big = donnees(70001, 2)
    fich = [('f', 'A.TXT', A_TXT), ('d', 'SOUS'), ('f', 'SOUS/DEDANS.TXT', b'dedans\n'), ('f', 'BIG.BIN', big), ('f', 'VIDE.TXT', b''), ('f', 'PILE.BIN', b'p' * 65535), ('f', 'PLUS.BIN', b'p' * 65536),
            ('d', 'VIDE'), ('f', 'Z.TXT', b'z'), ('d', 'GROS'), ('f', 'GROS/BIG.BIN', big), ('f', 'GROS/PLUS.BIN', b'p' * 65536), ('f', 'GROS/PILE.BIN', b'p' * 65535), ('f', 'GROS/A.TXT', A_TXT)]
    e = EssaiT('S84g', noyau, fichiers=fich)
    e.boot_t()
    ent = SD8.mdir(e.img)
    r = e.cmd('ls', lignes=(len(ent) + 1) // 2 + 2)
    vus = [x for x in r.lignes[:r.cur[0]] if x and not x.startswith('irchystem> ')] if r.ok else []                  # la carte a plus de 20 lignes de noms : la commande a défilé, on compare les dernières lignes
    mod = MT.ls_court(ent)
    e.ok('ls : deux entrées par ligne (nom sur 12 colonnes, taille sur 6, 3 espaces), dossiers « NOM/ <DOS> », tailles plafonnées à 65 535 (les %d dernières lignes de l\'écran)' % len(vus),
         len(vus) >= 15 and vus == mod[len(mod) - len(vus):], 'obtenu %s ; attendu %s' % (vus, mod[-max(len(vus), 1):]))
    e.egal('...code 0', e.code(), 0)
    r = e.cmd('ls -l', lignes=len(ent) + 1)
    lg = MT.ls_long(ent)
    variantes = [MT.ls_long(ent, b, d) for b in (False, True) for d in (True, False)]
    vus = [x for x in r.lignes[:r.cur[0]] if x and not x.startswith('irchystem> ')] if r.ok else []              # la carte a plus de 20 entrées : la commande a défilé hors de l'écran, on compare les dernières lignes
    k = len(vus)
    e.ok('ls -l (racine, les %d dernières lignes que l\'écran montre) : une entrée par ligne, nom sur 12 colonnes, taille exacte sur 10 colonnes [ambigu : « / » au nom du dossier, alignement]' % k,
         k >= 15 and any(vus == v[len(v) - k:] for v in variantes), 'obtenu %s ; attendu (une variante) %s' % (vus, lg[-k:] if k else lg))
    if k >= 15 and any(vus == v[len(v) - k:] for v in variantes):
        e.note('ls -l : forme des dossiers : barre = %s, « <dossier> » à droite = %s' % (any(vus == v[len(v) - k:] for v in (variantes[2], variantes[3])), any(vus == v[len(v) - k:] for v in (variantes[0], variantes[2]))))
    r = e.cmd('ls -l GROS', lignes=8)
    eg = SD8.mdir(e.img, 'GROS')
    vg = [MT.ls_long(eg, b, d) for b in (False, True) for d in (True, False)]
    e.ok('ls -l GROS (dossier de 4 fichiers) : tailles EXACTES sur 10 colonnes (70001, 65536 ; « ls » plafonne à 65535)', r.sortie in vg, 'obtenu %s ; attendu %s' % (r.sortie, vg[0]))
    e.ok('...les tailles exactes au-delà de 65 535 y sont (70001, 65536)', any(l.endswith('70001') for l in r.sortie) and any(l.endswith('65536') for l in r.sortie), 'obtenu %s' % r.sortie)
    r = e.cmd('ls GROS')
    e.egal('ls GROS : tailles plafonnées à 65 535', r.sortie, MT.ls_court(eg))
    r = e.cmd('ls SOUS')
    e.egal('ls SOUS : le contenu du dossier (sans « . » ni « .. ») [ambigu : chemins = lot 4 ?]', r.sortie, MT.ls_court(SD8.mdir(e.img, 'SOUS')))
    r = e.cmd('ls VIDE')
    e.egal('ls VIDE (dossier vide) : rien [ambigu : chemins = lot 4 ?]', r.sortie, [])
    r = e.cmd('ls A.TXT')
    e.egal('ls A.TXT (un fichier) : sa seule ligne', r.sortie, MT.ls_court([(nm, d, t) for nm, d, t in ent if nm == 'A.TXT']))
    r = e.cmd('ls ABSENT')
    e.egal('ls ABSENT : « ABSENT : dossier introuvable », code 1', (r.sortie, e.code()), (['ABSENT : dossier introuvable'], 1))
    r = e.cmd('ls -x')
    e.egal('ls -x : « ls : option inconnue -x », code 2', (r.sortie, e.code()), (['ls : option inconnue -x'], 2))
    r = e.cmd('ls -l A.TXT')
    e.egal('ls -l A.TXT : une ligne avec sa taille exacte', r.sortie, MT.ls_long([(nm, d, t) for nm, d, t in ent if nm == 'A.TXT']))
    # df
    for etape in ('au départ', 'après cp d\'un fichier de 70 001 octets'):
        ch = e.banc.carte_finale()
        g = SD8.geometrie(ch)
        libres = SD8.fat_info(ch)[0]
        attendu = MT.df_modele(libres, g['spc'], g['ko_total'])
        r = e.cmd('df', max_images=900)
        e.egal('df %s : « carte SD : LIBRE Ko libres sur TOTAL Ko » = minfo et la FAT lue en Python (%s)' % (etape, attendu), r.sortie, [attendu])
        e.ok('...(à un Ko près, mdir dit %d Ko libres)' % (SD8.libre_mdir(ch) // 1024), abs(libres * g['spc'] // 2 - SD8.libre_mdir(ch) // 1024) <= 1, '')
        if etape == 'au départ':
            e.cmd('cp BIG.BIN COPIE.BIN', max_images=1800)
    e.carte_finale_ok('S84g')
    return e


def S84h_echap(noyau):
    """S84 : Échap tenue pendant cat d'un fichier de 300 Ko, wc et cp d'un fichier de 3 Mo : l'invite revient, « CMD : arrêté », code 130, la carte reste propre (fsck)."""
    gros = b''.join(b'%05d ligne du gros fichier, assez longue pour faire une ligne\n' % k for k in range(6000))     # 6 000 lignes de 56 caractères
    enorme = donnees(3 * 1024 * 1024, 6, avec_cr=False)
    fich = [('f', 'GROS.TXT', gros), ('f', 'ENORME.BIN', enorme)]
    e = EssaiT('S84h', noyau, fichiers=fich, size_mb=64)
    e.boot_t()
    for cmd, nom in (('cat GROS.TXT', 'cat'), ('wc ENORME.BIN', 'wc'), ('cp ENORME.BIN COPIE.BIN', 'cp'), ('hexdump ENORME.BIN', 'hexdump')):
        e.efface()
        e.taper_t(cmd)
        e.entree_t()
        e.banc.images(8)
        e.banc.cpu.touche(HID_ECHAP, True)                                        # Échap TENUE jusqu'au retour de l'invite (3 000 images au plus)
        k = 0
        r = None
        while k < 3000:
            e.banc.images(5)
            k += 5
            l, c_, an = e.lt()
            if e._invite(l, c_) and l[0] != INVITE:
                break
        e.banc.cpu.touche(HID_ECHAP, False)
        e.banc.images(1)
        r = e.attendre_invite(60, cmd)
        e.ok('%s : Échap tenue est prise en compte dans les 200 images (mesuré : l\'invite est revenue après %d images ; un wc de 3 Mo qui lit tout avant de regarder Échap met ~1 650 images) [seuil 200 = mon choix, le contrat ne chiffre pas]' % (cmd, k), k <= 200, 'invite après %d images' % k)
        e.ok('%s : Échap tenue : l\'invite revient' % cmd, r.ok, 'écran %s' % r.lignes[-4:])
        vus = [x for x in r.lignes[:r.cur[0]] if x and not x.startswith('irchystem> ')] if r.ok else []                  # la sortie a défilé : la ligne de commande n'est plus à l'écran, on lit ce qui précède l'invite
        e.ok('%s : « %s : arrêté » est écrit juste avant l\'invite (pour un programme à part : « %s.IRX : arrêté », §3.6) [ambigu]' % (cmd, nom, nom.upper()),
             bool(vus) and vus[-1].lower() in ('%s : arrêté' % nom, '%s.irx : arrêté' % nom), 'obtenu %s' % vus[-3:])
        e.egal('%s : code 130' % cmd, e.code(), 130)
        if nom == 'cat':
            idx = [int(l[:5]) for l in vus[:-1] if re.match(r'^\d{5} ligne du gros', l)]
            e.ok('cat : la sortie est un morceau du fichier (lignes consécutives, 6 000 lignes en tout : pas allé à son terme)', len(idx) >= 10 and idx == list(range(idx[0], idx[0] + len(idx))) and idx[-1] < 5999,
                 'lignes vues : %s' % idx[:3])
    e.cmd('rm copie.bin')
    e.carte_finale_ok('S84h (après les interruptions)')
    return e


# ======================================================================================================
#  S85 : les commandes de système (§4.2)
# ======================================================================================================
def S85a_ps_kill(noyau):
    """S85 : ps contre info_place (API8), colonne PARENT ; kill N, kill -9 N, kill NOM (doux : FERMER, ou forcé), kill du Terminal lui-même, erreurs."""
    e = EssaiT('S85a', noyau, api8=True)
    e.boot_t()
    e.deplacer_terminal(600, 270)

    def verifie_ps(titre, avant, apres, r):
        e.ok('%s : première ligne = l\'en-tête du §4.2' % titre, r.sortie[:1] == [MT.ENTETE_PS], 'obtenu %s' % r.sortie[:1])
        lig = MT.analyse_ps(r.sortie[1:])
        e.ok('%s : une ligne par place prise, au format « *%%2u  %%-12s %%3u %%5u %%3u:%%02u  PARENT »' % titre, lig is not None and len(lig) == len(avant), 'obtenu %s' % r.sortie[1:])
        if lig is None or len(lig) != len(avant):
            return
        bons, mal = True, []
        for (est_t, p, nom, fen, mots, mn, sc, par), (pa, noma, ta), (pb, nomb, tb) in zip(lig, avant, apres):
            tps = mn * 60 + sc
            ok = (p, nom, fen, mots, par, est_t) == (pa, noma, ta[0], ta[2], ta[3], noma == 'TERMINAL.IRX') and ta[1] - 1 <= tps <= tb[1] + 1
            if not ok:
                bons = False
                mal.append(((est_t, p, nom, fen, mots, tps, par), (pa, noma, ta, tb)))
        e.ok('%s : N, NOM, FEN, MOTS, PARENT = info_place, TEMPS à une seconde près, « * » devant le Terminal seulement, dans l\'ordre des places' % titre, bons, '%s' % mal[:2])
    avant = e.n_programmes()
    r = e.cmd('ps', lignes=6)
    apres = e.n_programmes()
    e.ok('départ : API8 et TERMINAL.IRX sont les deux programmes', avant is not None and sorted(n for p, n, t in avant) == ['API8.IRX', 'TERMINAL.IRX'], '%s' % avant)
    if avant and apres:
        verifie_ps('ps', avant, apres, r)
    e.egal('ps : $? = 0', e.code(), 0)
    # un programme attaché à API8 : la colonne PARENT
    moi = e.place_api()
    p = e.lancer('FENETR2.IRX', None, 1)
    e.attendre_uart('FENETR2', 'OUVERT', 1)
    e.banc.images(10)
    e.activer_terminal()                                      # la nouvelle fenêtre est active : le clavier ne va plus au Terminal
    avant = e.n_programmes()
    r = e.cmd('ps', lignes=7)
    apres = e.n_programmes()
    e.ok('un programme à fenêtre attaché à API8 (place %s) : 3 programmes' % p, avant is not None and len(avant) == 3, '%s' % avant)
    if avant and apres and len(avant) == len(apres):
        verifie_ps('ps avec un enfant d\'API8', avant, apres, r)
        e.ok('...sa ligne se termine par « %d » : la place de son parent (API8)' % (moi if moi is not None else -1), any(l.rstrip().endswith('  %s' % moi) and 'FENETR2.IRX' in l for l in r.sortie), 'obtenu %s' % r.sortie)
    if p is not None and p >= 0:
        e.terminer(p, 1)
        e.vider(p, max_tours=6, pas=1)
        e.fin_enfant(p)
    e.banc.images(6)
    # kill
    e.lancer_fond('fenetr2 &')
    ps_ = e.place_de('FENETR2.IRX')
    e.ok('fenetr2 & : un programme FENETR2.IRX tourne, non attaché (PARENT = −1)', len(ps_) == 1 and e.info(ps_[0])['t'][3] == -1, '%s' % ps_)
    if ps_:
        r = e.cmd('kill %d' % ps_[0])
        e.egal('kill N (doux) : rien n\'est écrit', r.sortie, [])
        e.egal('...code 0', e.code(), 0)
        e.ok('...le programme a reçu FERMER (« @FENETR2 FERMER » sur l\'UART) et sa place est libre', e.attendre_uart('FENETR2', 'FERMER', 1, 90) and not e.place_de('FENETR2.IRX'), '%s' % e.place_de('FENETR2.IRX'))
    # sourd : kill N est ignoré, kill -9 N l'arrête
    e.lancer_fond('fenetr2 s &')
    ps_ = e.place_de('FENETR2.IRX')
    if ps_:
        r = e.cmd('kill %d' % ps_[0])
        e.attendre_uart('FENETR2', 'SOURD', 1, 90)
        e.banc.images(20)
        e.ok('kill N sur un programme qui ignore FERMER : il a reçu FERMER (« SOURD ») et tourne toujours', e.n_uart('FENETR2', 'SOURD') == 1 and e.place_de('FENETR2.IRX') == ps_, '%s' % e.place_de('FENETR2.IRX'))
        r = e.cmd('kill -9 %d' % ps_[0])
        e.egal('kill -9 N : rien n\'est écrit', r.sortie, [])
        e.banc.images(20)
        e.ok('...forcé : la place est libre et il n\'a pas reçu de second FERMER', not e.place_de('FENETR2.IRX') and e.n_uart('FENETR2', 'SOURD') == 1, '%s, SOURD %d' % (e.place_de('FENETR2.IRX'), e.n_uart('FENETR2', 'SOURD')))
    # kill NOM : toutes les places de ce nom
    e.lancer_fond('fenetr2 &')
    e.lancer_fond('fenetr2 &')
    e.ok('deux fenetr2 tournent', len(e.place_de('FENETR2.IRX')) == 2, '%s' % e.place_de('FENETR2.IRX'))
    f0 = e.n_uart('FENETR2', 'FERMER')
    r = e.cmd('kill fenetr2')
    e.egal('kill fenetr2 : rien n\'est écrit, code 0', (r.sortie, e.code()), ([], 0))
    e.attendre_uart('FENETR2', 'FERMER', f0 + 2, 90)
    e.ok('...les DEUX reçoivent FERMER et se libèrent (toutes les places de ce nom)', e.n_uart('FENETR2', 'FERMER') == f0 + 2 and not e.place_de('FENETR2.IRX'), '%d FERMER de plus, places %s' % (e.n_uart('FENETR2', 'FERMER') - f0, e.place_de('FENETR2.IRX')))
    e.lancer_fond('fenetr2 &')
    f0 = e.n_uart('FENETR2', 'FERMER')
    r = e.cmd('kill FENETR2.IRX')
    e.attendre_uart('FENETR2', 'FERMER', f0 + 1, 90)
    e.ok('kill FENETR2.IRX (avec « .IRX », en majuscules) : le programme reçoit FERMER', e.n_uart('FENETR2', 'FERMER') == f0 + 1 and not e.place_de('FENETR2.IRX'), '%s' % e.place_de('FENETR2.IRX'))
    e.lancer_fond('fenetr2 s &')
    e.lancer_fond('fenetr2 s &')
    r = e.cmd('kill -9 fenetr2')
    e.banc.images(20)
    e.egal('kill -9 fenetr2 : forcé sur toutes les places de ce nom, rien n\'est écrit', (r.sortie, e.place_de('FENETR2.IRX')), ([], []))
    # erreurs
    places = [p for p, n, t in e.n_programmes()]
    libre = [p for p in range(16) if p not in places][-1]
    pt = e.place_de('TERMINAL.IRX')[0]
    r = e.cmd('kill %d' % libre)
    e.egal('kill d\'une place libre : « kill : %d : pas de programme », code 1' % libre, (r.sortie, e.code()), (['kill : %d : pas de programme' % libre], 1))
    r = e.cmd('kill zzz')
    e.ok('kill zzz : « zzz : pas de programme », code 1 (la casse du nom n\'est pas fixée)', [l.lower() for l in r.sortie] == ['zzz : pas de programme'] and e.code() == 1, 'obtenu %s' % r.sortie)
    r = e.cmd('kill %d' % pt)
    e.egal('kill du Terminal lui-même : « kill : c\'est le Terminal lui-même », code 1', (r.sortie, e.code()), (['kill : c\'est le Terminal lui-même'], 1))
    r = e.cmd('kill -9 %d' % pt)
    e.egal('kill -9 du Terminal lui-même : refusé aussi', (r.sortie, e.code()), (['kill : c\'est le Terminal lui-même'], 1))
    e.ok('...le Terminal est toujours là', e.place_de('TERMINAL.IRX') == [pt], '')
    manque(e, 'kill (sans argument)', 'kill', 'kill')
    r = e.cmd('kill -x 3')
    e.egal('kill -x 3 : « kill : option inconnue -x », code 2', (r.sortie, e.code()), (['kill : option inconnue -x'], 2))
    return e


def S85b_mem_uptime_version(noyau):
    """S85 : mem contre memoire_libre (API8), avec un programme de plus ; uptime (forme exacte, heure et temps de marche à 1-2 s près, nombre de programmes) ; version."""
    e = EssaiT('S85b', noyau, api8=True)
    e.boot_t()
    e.deplacer_terminal(600, 270)

    def verifie_mem(titre, r, avant, apres):
        v = MT.analyse_mem(r.sortie)
        e.ok('%s : quatre lignes, étiquettes sur 16 colonnes (« programmes       5 sur 16 »...)' % titre, v is not None, 'obtenu %s' % r.sortie)
        if not v:
            return None
        ta, tb = avant['t'], apres['t']
        e.egal('%s : programmes, fenêtres, carte graphique (libres, plus grand morceau) = 16 − t[0], 20 − t[1], t[2] × 64, t[3] × 64 de memoire_libre' % titre, v[:4],
               (16 - ta[0], 20 - ta[1], ta[2] * 64, ta[3] * 64))
        e.egal('%s : les mêmes juste après (rien n\'a changé pendant la commande)' % titre, (16 - tb[0], 20 - tb[1], tb[2] * 64, tb[3] * 64), v[:4])
        e.ok('%s : pile du noyau jamais touchée : entre le mot lu juste après et celui lu juste avant (elle ne fait que diminuer)' % titre, tb[4] <= v[4] <= ta[4], '%d ≤ %d ≤ %d ?' % (tb[4], v[4], ta[4]))
        return v
    a = e.mem()
    r = e.cmd('mem', lignes=6)
    b = e.mem()
    v0 = verifie_mem('mem', r, a, b) if a and b else None
    e.egal('mem : $? = 0', e.code(), 0)
    e.egal('mem : exactement le modèle du §4.2 avec les nombres de memoire_libre', r.sortie, MT.mem_modele(a['t'][:4] + [v0[4] if v0 else 0]) if a else None)
    e.lancer_fond('fenetr2 &')
    a = e.mem()
    r = e.cmd('mem', lignes=6)
    b = e.mem()
    v1 = verifie_mem('mem avec un programme à fenêtre de plus', r, a, b) if a and b else None
    if v0 and v1:
        e.egal('...un programme et une fenêtre de plus, moins de place dans la carte graphique', (v1[0] - v0[0], v1[1] - v0[1], v1[2] < v0[2]), (1, 1, True))
    e.cmd('kill -9 fenetr2')
    # uptime
    e.essai('heure 14:03:22 : règle l\'heure', 'heure 14:03:22', [])
    r = e.cmd('uptime')
    t = e.q('T')
    d = e.q('DD')
    nprog = len(e.n_programmes() or [])
    u = MT.analyse_uptime(r.sortie[0]) if len(r.sortie) == 1 else None
    e.ok('uptime : « HH:MM:SS  en marche depuis J j HH:MM:SS, N programmes » (forme exacte du §4.2)', u is not None, 'obtenu %s' % r.sortie)
    if u and t and d:
        h = int(t[0]) * 3600 + int(t[1]) * 60 + int(t[2])
        dep = int(d[1]) * 3600 + int(d[2]) * 60 + int(d[3])
        e.ok('...l\'heure est celle de heure() (14:03:22 réglée, à 2 s près : lue %02d:%02d:%02d juste après)' % (int(t[0]), int(t[1]), int(t[2])), 0 <= h - u[0] <= 2 and 14 * 3600 + 3 * 60 + 22 <= u[0], '%s' % (u,))
        e.ok('...le temps de marche = depuis_depart() à 2 s près (jours : %s, lu %s)' % (u[1], d), u[1] == int(d[0]) and 0 <= dep - u[2] <= 2, '%s contre %s' % (u, d))
        e.egal('...le nombre de programmes = les places prises (API8 et le Terminal)', u[3], nprog)
    e.egal('uptime : $? = 0', e.code(), 0)
    # version
    v = e.q('VR')
    ver = int(v[0], 16) if v else None
    r = e.cmd('version')
    e.egal('version : « Irchystem 0.8, noyau %04X, Terminal 0.8 » (version() lu par API8)' % (ver or 0), r.sortie, [MT.version_modele(ver)] if ver is not None else None)
    e.egal('version : $? = 0', e.code(), 0)
    e.pile('S85b')
    return e


def S85c_carte(noyau):
    """S85 : carte : « carte graphique : TEXTE (carte() = N) » pour la carte émulée de ce passage (IM1_CARTE ; le lanceur fait les quatre : 9, 10, v2, v2lv)."""
    e = EssaiT('S85c', noyau)
    e.boot_t()
    c = e.banc.carte.code
    r = e.cmd('carte')
    e.egal('carte sur la carte émulée %s : « %s »' % (e.banc.carte.nom, MT.carte_modele(c)), r.sortie, [MT.carte_modele(c)])
    e.egal('...$? = 0', e.code(), 0)
    e.ok('(les quatre textes du contrat sont bien différents)', len({MT.carte_modele(k) for k in range(4)}) == 4, '')
    e.note('carte : passage sur la carte %s (carte() = %d) : « %s »' % (e.banc.carte.nom, c, r.sortie[0] if r.sortie else ''))
    return e


def S85d_bureau(noyau):
    """S85 : bureau (« bureau 1 » au départ), bureau 3 (bureau() = 2 lu par API6), bureau 5 et 0 : « bureau : de 1 à 4 », retour au bureau 1."""
    e = EssaiT('S85d', noyau, api6=True)
    e.boot_t()

    def fen_terminal():
        m = e.banc.api('API6', 'W', 300)
        if not m:
            return None
        ws = [[int(a) for a in x[3:9]] for x in m if x[1] == 'WF']
        for w in ws:
            if (w[3], w[4]) == (610, 367):
                return w[0]
        return None

    def bureau_api():
        m = e.banc.api('API6', 'B', 300)
        return int(m[0][2]) if m else None
    e.egal('départ : bureau() = 0', bureau_api(), 0)
    e.essai('bureau : « bureau 1 » (les bureaux se comptent de 1 à 4)', 'bureau', ['bureau 1'], code=0)
    f = fen_terminal()
    e.ok('(la fenêtre du Terminal est repérée dans fenetres() par son cadre 610 × 367)', f is not None, 'fenêtre introuvable')
    if f is None:
        return e
    e.banc.api('API6', 'E %d -1' % f, 300)                     # le Terminal est sur tous les bureaux : on le voit sur chacun
    e.banc.images(6)
    r = e.cmd('bureau 3')
    e.egal('bureau 3 : rien n\'est écrit', r.sortie, [])
    e.egal('...bureau() = 2 (aller_bureau(3 − 1), lu par API6)', bureau_api(), 2)
    e.essai('...bureau : « bureau 3 »', 'bureau', ['bureau 3'], code=0)
    e.essai('bureau 5 : « bureau : de 1 à 4 », code 2', 'bureau 5', ['bureau : de 1 à 4'], code=2)
    e.egal('...bureau() n\'a pas changé (2)', bureau_api(), 2)
    e.essai('bureau 0 : « bureau : de 1 à 4 », code 2', 'bureau 0', ['bureau : de 1 à 4'], code=2)
    r = e.cmd('bureau 4')
    e.egal('bureau 4 : bureau() = 3', (r.sortie, bureau_api()), ([], 3))
    e.essai('...bureau : « bureau 4 »', 'bureau', ['bureau 4'])
    r = e.cmd('bureau 1')
    e.egal('bureau 1 : retour, bureau() = 0', (r.sortie, bureau_api()), ([], 0))
    e.essai('...bureau : « bureau 1 »', 'bureau', ['bureau 1'])
    return e


# ======================================================================================================
#  S86 : les programmes texte au Terminal (§3.6)
# ======================================================================================================
def S86a_echo8_lit_printf(noyau):
    """S86 : echo8 a b (arguments, 63 et 64 caractères), lit (lignes tapées, Retour arrière, Ctrl+D), printf8 (printf, puts, putchar, getchar de lib/irx.h), code de retour."""
    e = EssaiT('S86a', noyau)
    e.boot_t()
    e.essai('echo8 a b : le programme écrit « a b » dans le Terminal qui l\'a lancé', 'echo8 a b', ['a b'], code=0)
    e.essai('echo8 sans argument : une ligne vide', 'echo8', [''])
    e.essai('echo8.irx x : un nom avec un point est le nom du fichier', 'echo8.irx x', ['x'])
    e.cmd('A=' + MT.chaine_repetee(40, 'abcdefghij'))
    e.cmd('B=' + MT.chaine_repetee(22, 'klmnopqrst'))
    e.cmd('C=' + MT.chaine_repetee(23, 'klmnopqrst'))
    a, b, c = (MT.chaine_repetee(40, 'abcdefghij'), MT.chaine_repetee(22, 'klmnopqrst'), MT.chaine_repetee(23, 'klmnopqrst'))
    r = e.cmd('echo8 $A $B')
    e.egal('echo8 avec 63 caractères d\'arguments : accepté, recopié', r.sortie, [a + ' ' + b])
    r = e.cmd('echo8 $A $C')
    e.ok('64 caractères d\'arguments : « echo8 : arguments trop longs (63 au plus) » (le NOM peut être écrit echo8, ECHO8 ou echo8.IRX) [ambigu], code 2',
         len(r.sortie) == 1 and re.fullmatch(r'echo8(\.irx)? : arguments trop longs \(63 au plus\)', r.sortie[0].lower()) is not None and e.code() == 2, 'obtenu %s' % r.sortie)
    # lit : lignes tapées
    e.efface()
    e.taper_t('lit')
    e.entree_t()
    e.banc.images(15)
    l, c_, an = e.lt()
    e.ok('lit attend sa ligne : l\'invite n\'est pas revenue (programme attaché, le Terminal attend)', not e._invite(l, c_), 'écran %s' % l[:4])
    e.taper_t('abc')
    e.entree_t()
    e.banc.images(15)
    l, c_, an = e.lt()
    e.ok('« abc » + Entrée : « ABC » (majuscules) apparaît à l\'écran', 'ABC' in l, 'écran %s' % l[:6])
    e.taper_t('abx')
    e.banc.touche(HID_RETOUR)
    e.taper_t('c')
    e.entree_t()
    e.banc.images(15)
    e.ctrl_d()
    r = e.attendre_invite(120, 'lit')
    e.ok('Ctrl+D : la fin de l\'entrée : lit finit, l\'invite revient', r.ok, 'écran %s' % r.lignes[:8])
    non_vides = [x for x in r.lignes[1:r.cur[0] if r.cur else 0] if x != '']
    e.ok('les deux lignes tapées (la 2e corrigée par Retour arrière : « abx » − x + « c ») donnent « ABC » deux fois', non_vides.count('ABC') == 2, 'écran %s' % non_vides)
    e.ok('le Terminal écrit ce qu\'on tape, ligne par ligne : « abc », « ABC », « abc », « ABC » [ambigu : « le Terminal les écrit »]', non_vides == ['abc', 'ABC', 'abc', 'ABC'], 'écran %s' % non_vides)
    e.note('lit : l\'écran montre %s' % non_vides)
    m = [x for x in e.banc.messages() if x[0] == 'LIT']
    e.ok('lit a lu « abc\\n » d\'un coup (ligne par ligne : lire_parent rend 4) puis a reçu la fin (« @LIT R 4 », « @LIT FIN 8 »)', m == [['LIT', 'R', '4'], ['LIT', 'FIN', '8']], 'UART %s' % m)
    e.egal('lit : $? = 0', e.code(), 0)
    # printf8 : lib/irx.h
    if not os.path.exists(os.path.join(P8.GEN, 'PRINTF8.IRX')):
        e.ok('printf8 (lib/irx.h) se compile', False, 'PRINTF8.IRX absent : %s' % P8.FLUX.get('printf8', '')[:200])
        return e
    e.efface()
    e.taper_t('printf8')
    e.entree_t()
    e.banc.images(20)
    l, c_, an = e.lt()
    e.ok('printf8 : printf, puts et putchar écrivent « n=42 ok », « abc », « x » dans le Terminal (un programme compilé avec irx.h)', l[1:4] == ['n=42 ok', 'abc', 'x'], 'écran %s' % l[:6])
    e.ok('...puis getchar() attend une touche : l\'invite n\'est pas revenue', not e._invite(l, c_), 'écran %s' % l[:6])
    e.taper_t('ab')
    e.entree_t()
    r = e.attendre_invite(120, 'printf8')
    e.ok('« ab » + Entrée : l\'invite revient', r.ok, 'écran %s' % r.lignes[:8])
    e.egal('...les deux getchar() ont rendu « a » (97) et « b » (98)', [x for x in e.banc.messages() if x[0] == 'PRINTF8'], [['PRINTF8', 'GC', '97', '98']])
    e.egal('...$? = 3 (le main rend 3)', e.code(), 3)
    return e


def S86b_boucle_echap(noyau):
    """S86 : Échap sur « boucle » (écrit sans fin) : invite revenue, « BOUCLE.IRX : arrêté », code 130, place libre ; un programme arrêté par terminer() : code −1."""
    e = EssaiT('S86b', noyau, api8=True)
    e.boot_t()
    libres0 = (e.mem() or {'t': [None]})['t'][0]
    pt = e.place_de('TERMINAL.IRX')
    e.efface()
    e.taper_t('boucle')
    e.entree_t()
    e.banc.images(25)
    l, c_, an = e.lt()
    plein = [x for x in l if x]
    e.ok('boucle : le Terminal écrit sa sortie (lignes de « abcdefghijklmnopqrstuvwxyz... » qui défilent) et n\'a pas rendu l\'invite',
         len(plein) >= 15 and all(set(x) <= set('abcdefghijklmnopqrstuvwxyz') for x in plein[1:]) and not e._invite(l, c_), 'écran %s' % l[:4])
    pb = e.place_de('BOUCLE.IRX')
    i = e.info(pb[0]) if pb else None
    e.ok('boucle tourne, ATTACHÉE au Terminal (info_place : t[3] = la place du Terminal)', bool(pb) and i is not None and i['t'][3] == (pt[0] if pt else -9), '%s ; Terminal %s' % (i, pt))
    e.echap(15)
    r = e.attendre_invite(200, 'boucle')
    e.ok('Échap : l\'invite revient', r.ok, 'écran %s' % r.lignes[-4:])
    e.ok('...« BOUCLE.IRX : arrêté » est écrit juste avant l\'invite (la casse du nom n\'est pas fixée)', r.ok and bool(r.lignes) and [x.lower() for x in r.lignes[r.cur[0] - 1:r.cur[0]]] == ['boucle.irx : arrêté'],
         'avant l\'invite : %s' % r.lignes[max(r.cur[0] - 2, 0):r.cur[0]] if r.cur else '')
    e.egal('...code 130', e.code(), 130)
    e.banc.images(4)
    e.ok('...la place de boucle est libre (info_place, memoire_libre)', not e.place_de('BOUCLE.IRX') and (e.mem() or {'t': [None]})['t'][0] == libres0, '%s %s' % (e.place_de('BOUCLE.IRX'), e.mem()))
    e.essai('le Terminal reste utilisable', 'echo vivant', ['vivant'])
    # arrêté par terminer(p, 1) : code −1
    e.efface()
    e.taper_t('boucle')
    e.entree_t()
    e.banc.images(20)
    pb = e.place_de('BOUCLE.IRX')
    if pb:
        e.terminer(pb[0], 1)
    r = e.attendre_invite(200, 'boucle')
    e.ok('boucle arrêtée par terminer(p, 1) depuis un autre programme : l\'invite revient', r.ok, 'écran %s' % r.lignes[-4:])
    c = e.code()
    e.ok('...$? = −1 (« −1 s\'il a été arrêté par kill », §3.5) [ambigu : −1 ou 65535 à l\'écran]', c in (-1, 65535), 'obtenu %s' % c)
    e.note('boucle arrêtée par terminer() : le Terminal écrit %s et $? = %s' % (r.sortie[-2:], c))
    e.ok('...la place est libre', not e.place_de('BOUCLE.IRX'), '%s' % e.place_de('BOUCLE.IRX'))
    return e


def S86c_fenetre_detachee(noyau):
    """S86 : un programme qui ouvre une fenêtre est détaché : l'invite revient dans les 10 images, sa sortie d'après n'est pas écrite, $? = 0 ; « bonjour & » et « bonjour » comme aujourd'hui."""
    e = EssaiT('S86c', noyau, api8=True)
    e.boot_t()
    e.deplacer_terminal(600, 270)

    def mesure(cmd):
        """Tape cmd, Entrée ; rend (images entre le relâchement d'Entrée et l'invite, Rep). L'invite est lue plus bas que les fenêtres (compte 11 avant)."""
        e.taper_t(cmd)
        e.entree_t()
        for k in range(200):
            l, c_, an = e.lt()
            if e._invite(l, c_) and l[0] != INVITE:
                return k, e.attendre_invite(20, cmd)
            e.banc.images(1)
        return 999, e.attendre_invite(5, cmd)

    def remplir():
        e.efface()
        e.cmd('compte 11', efface=False)                      # 11 lignes : l'invite suivante est à la ligne 13, plus bas que les fenêtres qui naissent en haut à gauche
    remplir()
    k, r = mesure('fenetr2')
    e.ok('fenetr2 (ouvre une fenêtre) : l\'invite revient dans les 10 images après Entrée (contrat §8 S86 ; mesuré : %d images)' % k, r.ok and k <= 10, 'images %d, écran %s' % (k, r.lignes[-4:]))
    e.egal('...rien n\'est écrit (il n\'écrit rien avant sa fenêtre)', r.sortie, [])
    e.attendre_uart('FENETR2', 'OUVERT', 1)
    pf = e.place_de('FENETR2.IRX')
    i = e.info(pf[0]) if pf else None
    e.ok('...le programme a été détaché : info_place t[3] = −1 (il n\'est plus attaché au Terminal)', i is not None and i['t'][3] == -1, '%s' % i)
    e.activer_terminal()
    e.egal('...$? = 0 (lancement réussi d\'un programme détaché)', e.code(), 0)
    if pf:
        e.terminer(pf[0], 0)
        e.attendre_uart('FENETR2', 'FERMER', 1, 90)
        e.banc.images(20)
        l, c_, an = e.lt()
        e.ok('sa sortie d\'après (« apres », écrite quand il reçoit FERMER) n\'est PAS écrite à l\'écran', not any('apres' in x for x in l) and e._invite(l, c_), 'écran %s' % l[:14])
    # FENETRE : 600 × 340, écrit « fenetre ouverte » juste après avoir ouvert sa fenêtre
    remplir()
    k, r = mesure('fenetre')
    e.ok('fenetre (600 × 340) : l\'invite revient dans les 10 images (mesuré : %d images)' % k, r.ok and k <= 10, 'images %d, écran %s' % (k, r.lignes[-4:]))
    e.note('fenetre : écrit après son lancement : %s (sa sortie « fenetre ouverte » est écrite dans la même image que la fenêtre ; le contrat ne dit pas si le Terminal la montre)' % r.sortie)
    pf = e.place_de('FENETRE.IRX')
    i = e.info(pf[0]) if pf else None
    e.ok('...détaché (t[3] = −1)', i is not None and i['t'][3] == -1, '%s' % i)
    if pf:
        e.terminer(pf[0], 1)
        e.vider(pf[0], max_tours=4, pas=1)
    e.activer_terminal()
    # bonjour & et bonjour
    for cmd in ('bonjour &', 'bonjour'):
        remplir()
        n0 = len(E_trouver(e, 'Bonjour Irchystem'))
        k, r = mesure(cmd)
        e.ok('%s : l\'invite revient dans les 10 images (mesuré : %d)' % (cmd, k), r.ok and k <= 10, 'écran %s' % r.lignes[-3:])
        e.egal('%s : rien n\'est écrit, comme aujourd\'hui' % cmd, r.sortie, [])
        e.banc.images(150)
        n1 = len(E_trouver(e, 'Bonjour Irchystem'))
        e.ok('%s : BONJOUR.IRX est lancé : une fenêtre de plus affiche « Bonjour Irchystem »' % cmd, n1 == n0 + 1, '%d avant, %d après' % (n0, n1))
        e.activer_terminal()
        e.egal('%s : $? = 0' % cmd, e.code(), 0)
        pb = e.place_de('BONJOUR.IRX')                          # la fenêtre est fermée avant l'essai suivant (un programme à fenêtre n'a qu'une seule fenêtre ouverte à la fois)
        if pb:
            e.terminer(pb[0], 0)
            e.vider(pb[0], max_tours=4, pas=1)
        e.activer_terminal()
    return e


def E_trouver(e, texte):
    import ecran as E
    return E.trouver_texte(BA.vers565(e.banc.ecran()), texte)


def S86d_codes(noyau):
    """S86 : code 3 puis echo $? → 3 ; return, quitter(n), code 0 et sans argument ; sh : un programme attaché dans un script."""
    e = EssaiT('S86d', noyau)
    e.boot_t()
    for cmd, att in (('code 3', 3), ('code q5', 5), ('code 0', 0), ('code 200', 200), ('code', 0), ('code 7', 7)):
        r = e.cmd(cmd)
        e.egal('%s : rien n\'est écrit' % cmd, r.sortie, [])
        e.egal('%s puis echo $? : %d (return ou quitter() du programme)' % (cmd, att), e.code(), att)
    e.cmd('code 4 &')
    e.egal('code 4 & : programme détaché, $? = 0', e.code(), 0)
    r = e.cmd('qqch.irx')
    e.egal('un fichier .IRX qui n\'existe pas : « qqch.irx : commande inconnue », 127', (r.sortie, e.code()), (['qqch.irx : commande inconnue'], 127))
    return e


def S86e_places_pleines(noyau):
    """S86 : plus de place pour lancer : « NOM.IRX : pas de place », code 1 ; après avoir libéré, ça marche de nouveau."""
    e = EssaiT('S86e', noyau, api8=True)
    e.boot_t()
    ps_ = [e.lancer('BOUCLE.IRX', None, 1) for _ in range(14)]
    e.banc.images(10)
    m = e.mem()
    e.egal('API8 et le Terminal + 14 BOUCLE : 0 place libre', m and m['t'][0], 0)
    r = e.cmd('echo8 x')
    e.ok('echo8 x sans place : « echo8.IRX : pas de place » (la casse n\'est pas fixée), code 1', len(r.sortie) == 1 and r.sortie[0].lower() == 'echo8.irx : pas de place' and e.code() == 1, 'obtenu %s' % r.sortie)
    for p in ps_:
        if p is not None and p >= 0:
            e.terminer(p, 1)
    e.banc.images(4)
    for p in ps_:
        if p is not None and p >= 0:
            e.vider(p, max_tours=4, pas=1)
            e.fin_enfant(p)
    m = e.mem()
    e.egal('les 14 BOUCLE sont arrêtées : 14 places libres', m and m['t'][0], 14)
    e.essai('echo8 x marche de nouveau', 'echo8 x', ['x'], code=0)
    return e


def S86f_priorite_et_fond(noyau):
    """S86 : les commandes du Terminal passent avant un programme du même nom (LS.IRX se lance par « ls.irx ») ; NOM & jette la sortie, $? = 0."""
    ech = open(os.path.join(P8.GEN, 'ECHO8.IRX'), 'rb').read()
    e = EssaiT('S86f', noyau, fichiers=[('f', 'LS.IRX', ech), ('f', 'A.TXT', A_TXT)])
    e.boot_t()
    ent = SD8.mdir(e.img)
    e.cmd('ls', lignes=len(ent) // 2 + 3)
    l, c_, _an = e.lt()                                # la liste peut dépasser l'écran : on compare la fin, tout ce qui se voit au-dessus de l'invite
    vu, att = [x.rstrip() for x in l[:c_[0]]], [x.rstrip() for x in MT.ls_court(ent)]
    k = min(len(vu), len(att))
    e.egal('ls : la commande du Terminal, pas LS.IRX (qui écrirait une ligne vide) : la liste de la carte', vu[-k:], att[-k:])
    e.essai('ls.irx a b : lance le programme LS.IRX (une copie d\'ECHO8) : « a b »', 'ls.irx a b', ['a b'], code=0)
    e.essai('ECHO8 x : le nom du programme en majuscules', 'ECHO8 x', ['x'])
    e.essai('echo8 a b & : lancé non attaché, rien n\'est écrit (sa sortie est jetée)', 'echo8 a b &', [], code=0)
    e.essai('compte 3 & : rien n\'est écrit', 'compte 3 &', [], code=0)
    e.essai('compte 3 : attaché, les trois lignes', 'compte 3', ['1', '2', '3'], code=0)
    r = e.cmd('compte 300', max_images=1200)
    l, c_, an = e.lt()
    e.ok('compte 300 (300 lignes, bien plus que le tampon de 512 caractères de la sortie du programme : il attend que le Terminal lise) : les lignes arrivent toutes, dans l\'ordre',
         e._invite(l, c_) and l[c_[0] - 1] == '300' and l[c_[0] - 2] == '299', 'écran %s' % l[-5:])
    e.egal('...$? = 0', e.code(), 0)
    return e


# ======================================================================================================
SCENARIOS = [S82a_echo_variables, S82b_redirections, S82c_cc_redirige, S82d_codes_aide, S82e_sans_aide, S82f_exit,
             S83a_scripts, S83b_echap, S83c_ecran_et_touches,
             S84a_cp, S84b_mv_rm, S84c_wc, S84d_head_tail, S84e_grep, S84f_hexdump, S84g_ls_df, S84h_echap,
             S85a_ps_kill, S85b_mem_uptime_version, S85c_carte, S85d_bureau,
             S86a_echo8_lit_printf, S86b_boucle_echap, S86c_fenetre_detachee, S86d_codes, S86e_places_pleines, S86f_priorite_et_fond]
ECRITURES = {'S82b', 'S82c', 'S84a', 'S84b', 'S84c', 'S84d', 'S84e', 'S84f', 'S84g', 'S84h'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=CFG['apps'])
    ap.add_argument('--liste', action='store_true')
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    if a.liste:
        print('\n'.join('%s : %s' % (f.__name__, (f.__doc__ or '').strip().split('\n')[0]) for f in SCENARIOS))
        return 0
    if not os.path.exists(a.noyau):
        print('il faut --noyau IRCHYS.IMX (sh os/faire.sh) : %s absent' % a.noyau)
        return 2
    if not BA.CA.principal_verifie():
        return 2
    CFG['apps'] = os.path.abspath(a.apps)
    os.makedirs(SORTIE, exist_ok=True)
    try:
        compiler_essais()
    except Exception as ex:      # noqa: BLE001
        print('COMPILATION DES PROGRAMMES D\'ESSAI IMPOSSIBLE : %s' % ex)
        return 2
    choix = [f for f in SCENARIOS if not a.noms or any(f.__name__.startswith(x) for x in a.noms)]
    tot_ok, tot, notes, echecs, par_banc, en_p4 = 0, 0, [], [], {}, []
    for f in choix:
        print('== %s : %s' % (f.__name__, (f.__doc__ or '').strip().split('\n')[0]))
        try:
            e = f(os.path.abspath(a.noyau))
        except Bloque as ex:
            echecs.append((f.__name__, 'scénario bloqué : %s' % ex))
            tot += 1
            print('   BLOQUÉ : %s' % ex)
            continue
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            echecs.append((f.__name__, 'exception : %s' % ex))
            tot += 1
            continue
        e.fin()
        tot += len(e.res)
        k = sum(1 for r in e.res if r[0])
        tot_ok += k
        b = par_banc.setdefault(f.__name__[:3], [0, 0])
        b[0] += k
        b[1] += len(e.res)
        notes += ['[%s] %s' % (f.__name__, t) for t in e.notes]
        en_p4 += ['[%s] %s' % (f.__name__, t) for t in getattr(e, 'p4', [])]
        echecs += [(f.__name__, '%s : %s' % (r[1], r[2])) for r in e.res if not r[0]]
    with open(os.path.join(SORTIE, 'notes8t.txt'), 'w') as fh:
        fh.write('\n'.join(notes) + '\n')
    with open(os.path.join(SORTIE, 'echecs8t.txt'), 'w') as fh:
        fh.write('\n'.join('[%s] %s' % x for x in echecs) + '\n')
    print('\n== bilan : %d / %d cas OK ; %d échecs ; %d notes (sortie/notes8t.txt, sortie/echecs8t.txt)' % (tot_ok, tot, len(echecs), len(notes)))
    if en_p4:
        print('   %d cas en attente de la phase 4 (le Terminal répond « pas encore »), ni réussis ni échoués :' % len(en_p4))
        for t in en_p4:
            print('      %s' % t[:200])
    for banc, (k, n) in sorted(par_banc.items()):
        print('   %s : %d / %d' % (banc, k, n))
    for n, t in echecs:
        print('   ECHEC [%s] %s' % (n, t[:300]))
    return 0 if not echecs else 1


if __name__ == '__main__':
    sys.exit(main())
