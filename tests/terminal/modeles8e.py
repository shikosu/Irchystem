#!/usr/bin/env python3
"""modeles8e.py : les modèles Python du banc de l'éditeur (S87, contrat 08 §5 et §8), refaits d'après le CONTRAT seul (rapports/08_terminal.md §5) : aucun n'est lu dans
apps/edit.c ni dans lib/banques.* (un banc qui recopie le code ne prouve rien).

  - la lecture de l'écran de l'éditeur (OCR par la police 8 x 16, comme modeles6.ocr_terminal pour le Terminal) : 80 colonnes × 30 lignes en (4 + 8 c, 2 + 16 l), curseur =
    pavé NOIR de 8 × 15 avec le caractère dessous en BLANC, bande d'état GRIS de y = 484 à 500 (§5.1) ;
  - un modèle de l'éditeur (`Ed`) : le texte, le curseur, le décalage de 40 colonnes, le presse-papiers, les opérations des §5.1 à §5.3, ce qui s'enregistre ;
  - `comparer` : l'écran lu contre le modèle ; ce que le contrat ne fixe pas (la colonne de la ligne d'état en base 0 ou 1, où l'écran défile en hauteur, où va le curseur après
    un collage) est accepté sous toutes ses formes et rendu à l'appelant, qui le NOTE ;
  - de quoi dessiner un faux écran d'éditeur (pour essayer l'OCR sans éditeur).
Les essais : test_modeles8e.py."""
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, os.path.join(ICI, '..', 'apps'))
import numpy as np           # noqa: E402
import modeles6 as MO        # noqa: E402

COLS, LIGNES = 80, 30
LARGE, HAUT = 648, 500                 # §5.1 : la zone utile
X0, Y0 = 4, 2                          # le caractère (c, l) est en x = 4 + 8 c, y = 2 + 16 l
BANDE_Y, BANDE_H = 484, 16             # la ligne d'état : de y = 484 à 500
NOIR, BLANC, GRIS = MO.NOIR, MO.BLANC, MO.GRIS
PAS_H = 40                             # le décalage horizontal
MAX_LIGNES, MAX_COLS, CLIP_MAX = 832, 255, 832         # rapport 35 §1 (832 lignes) et §4 (presse-papiers du système : plus de limite de 32 lignes)


# ====================================================================================================== OCR
_T = {}


def tables():
    """(plein, canon, curseur) : plein[16 octets de la case] = code du caractère ; canon[c] = le premier code qui a le même dessin que c (les caractères sans dessin sont
    tous « l'espace ») ; curseur[15 octets] = code (la case sous le curseur : encre = ce que le caractère n'encre PAS, sur les 15 premières lignes)."""
    if not _T:
        G = MO.glyphes()
        plein, curs, canon = {bytes(16): 32}, {}, {}
        for c in range(256):
            k = np.packbits(G[c], axis=1).tobytes()
            plein.setdefault(k, c)
            canon[c] = plein[k]
            curs.setdefault(np.packbits(~G[c][:15], axis=1).tobytes(), c)
        _T.update(plein=plein, canon=canon, curs=curs, G=G)
    return _T['plein'], _T['canon'], _T['curs']


def canon(texte):
    """Le texte tel que l'écran le montre : chaque caractère remplacé par le premier de même dessin, la tabulation par une espace."""
    _, cn, _ = tables()
    return ''.join(chr(cn[ord(c) & 255]) for c in texte)


def _decoder(ink, plein):
    """ink : (n, 16, 8) booléens ; rend la liste de codes (-1 : dessin inconnu)."""
    pk = np.packbits(ink, axis=2).reshape(len(ink), 16)
    return [plein.get(bytes(r), -1) for r in pk]


def ocr_texte(zone):
    """Lit les 80 × 30 cases de texte de la zone utile (tableau 500 × 648 de RGB565) : rend (lignes, curseurs, anomalies).
    lignes : 30 chaînes sans espace à droite (la case sous le curseur est lue comme son caractère) ; curseurs : [(ligne, colonne)] ; anomalies : [(ligne, colonne)]."""
    plein, _, curs = tables()
    t = zone[Y0:Y0 + 16 * LIGNES, X0:X0 + 8 * COLS]
    ink = (t == NOIR).reshape(LIGNES, 16, COLS, 8).transpose(0, 2, 1, 3)
    hors = ~((t == NOIR) | (t == BLANC))
    bad = np.argwhere(hors.reshape(LIGNES, 16, COLS, 8).transpose(0, 2, 1, 3).any(axis=(2, 3)))
    anom = [(int(a), int(b)) for a, b in bad]
    lignes, curseurs = [], []
    for l in range(LIGNES):
        codes = _decoder(ink[l], plein)
        pk15 = np.packbits(ink[l][:, :15, :], axis=2).reshape(COLS, 15)
        txt = ''
        for c in range(COLS):
            k = codes[c]
            if k < 0 or (ink[l, c, :15].sum() >= 100):                 # un pavé noir : le curseur (le plus petit dessin de 15 lignes du caractère inversé laisse ≥ 100 pixels noirs)
                kc = curs.get(bytes(pk15[c]), -1)
                if kc >= 0 and ink[l, c, :15].sum() >= 60:
                    curseurs.append((l, c))
                    k = _T['canon'][kc]
            if k < 0:
                txt += '?'
                if (l, c) not in anom:
                    anom.append((l, c))
            else:
                txt += chr(k)
        lignes.append(txt.rstrip())
    return lignes, curseurs, anom


def ocr_bande(zone, phases=(4, 0, 1, 2, 3, 5, 6, 7)):
    """Lit la ligne d'état (y = 484 à 500). Rend (brut, gauche, droite, anomalies) :
    brut : toute la bande en une chaîne si une même grille de 8 pixels la lit sans erreur (la grille de x = 4 + 8 c d'abord), sinon None ;
    gauche, droite : les deux moitiés (la plus grande plage blanche coupe), chacune lue avec sa meilleure grille ; anomalies : pixels ni GRIS ni NOIR."""
    plein, _, _ = tables()
    b = zone[BANDE_Y:BANDE_Y + BANDE_H, :]
    encre = (b == NOIR)
    anom = int((~(encre | (b == GRIS))).sum())

    def lire(x_deb, x_fin, ph):
        n = (x_fin - ph) // 8
        if n <= 0:
            return ''
        cases = encre[:, ph:ph + 8 * n].reshape(16, n, 8).transpose(1, 0, 2)
        return ''.join('?' if k < 0 else chr(k) for k in _decoder(cases, plein))
    L = encre.shape[1]
    for ph in phases:
        s = lire(0, L, ph)
        if '?' not in s:
            return s, None, None, anom
    cols = np.flatnonzero(encre.any(axis=0))
    if not len(cols):
        return '', '', '', anom
    ecarts = np.diff(cols)
    k = int(np.argmax(ecarts)) if len(ecarts) else 0
    coupe = int(cols[k]) + 1 + int(ecarts[k]) // 2 if len(ecarts) else int(cols[-1]) + 1

    def meilleur(x_deb, x_fin):
        # la grille de la partie : on décale la bande pour que la partie commence à x_deb
        sub = encre[:, x_deb:x_fin]
        res = None
        for ph in range(8):
            n = (sub.shape[1] - ph) // 8
            if n <= 0:
                continue
            cases = sub[:, ph:ph + 8 * n].reshape(16, n, 8).transpose(1, 0, 2)
            s = ''.join('?' if k2 < 0 else chr(k2) for k2 in _decoder(cases, plein))
            if res is None or s.count('?') < res.count('?') or (s.count('?') == res.count('?') and len(s.strip()) > len(res.strip())):
                res = s
        return res if res is not None else ''
    return None, meilleur(0, coupe).rstrip(), meilleur(coupe, L).strip(), anom


RE_ETAT = re.compile(r'^(\S+)  ligne (\d+)/(\d+)  col (\d+)(?: |$)')


def lire_etat(zone):
    """La ligne d'état en une structure : dict(nom, ligne, total, col, msg, brut). Si le début n'est pas « NOM  ligne L/N  col C » : nom = None et msg = tout le texte."""
    brut, gauche, droite, anom = ocr_bande(zone)
    if brut is not None:
        m = RE_ETAT.match(brut)
        if m:
            return dict(nom=m.group(1), ligne=int(m.group(2)), total=int(m.group(3)), col=int(m.group(4)), msg=brut[m.end():].strip(), brut=brut.rstrip(), anom=anom)
        return dict(nom=None, ligne=None, total=None, col=None, msg=brut.strip(), brut=brut.rstrip(), anom=anom)
    m = RE_ETAT.match(gauche + ' ')
    if m:
        return dict(nom=m.group(1), ligne=int(m.group(2)), total=int(m.group(3)), col=int(m.group(4)), msg=(gauche[m.end() - 1:] + ' ' + droite).strip(),
                    brut=(gauche + '  ' + droite).rstrip(), anom=anom)
    return dict(nom=None, ligne=None, total=None, col=None, msg=(gauche + ' ' + droite).strip(), brut=(gauche + '  ' + droite).rstrip(), anom=anom)


def bande_ok(zone):
    """§5.1 : « bande GRIS de y = 484 à 500 » : tous les pixels de la bande sont GRIS ou NOIR (le texte), les quatre coins sont GRIS, la ligne juste au-dessus (y = 483) est BLANC.
    Rend (ok, détail)."""
    b = zone[BANDE_Y:BANDE_Y + BANDE_H, :LARGE]
    if b.shape != (BANDE_H, LARGE):
        return False, 'bande de forme %s' % (b.shape,)
    hors = int((~((b == GRIS) | (b == NOIR))).sum())
    coins = [int(b[0, 0]), int(b[0, -1]), int(b[-1, 0]), int(b[-1, -1])]
    dessus = zone[BANDE_Y - 1, :LARGE]
    det = '%d pixels ni gris ni noirs, coins %s, ligne 483 : %d pixels non blancs' % (hors, [hex(c) for c in coins], int((dessus != BLANC).sum()))
    return hors == 0 and all(c == GRIS for c in coins) and (dessus == BLANC).all(), det


# ====================================================================================================== le fichier
def lire_fichier(octets):
    """Les lignes que l'éditeur lit d'un fichier (§5.3 : lire() enlève les CR ; une dernière ligne sans LF compte) : liste de chaînes Latin-1.
    Fichier vide : [] (l'éditeur en fait une ligne vide : voir Ed)."""
    t = octets.replace(b'\r', b'')
    L = t.split(b'\n')
    if L and L[-1] == b'':
        L.pop()
    return [x.decode('latin-1') for x in L]


def trop_grand(octets):
    """§5.3, §5.4 : None si le fichier s'ouvre ; sinon le numéro (à partir de 1) de la première ligne qui dépasse : la 833e, ou la première de plus de 255 caractères."""
    L = lire_fichier(octets)
    for i, x in enumerate(L):
        if len(x) > MAX_COLS:
            return i + 1
        if i + 1 > MAX_LIGNES:
            return i + 1
    return None


def octets_enregistres(lignes):
    """§5.3 : chaque ligne suivie d'un LF, la dernière aussi."""
    return b''.join(x.encode('latin-1') + b'\n' for x in lignes)


# ====================================================================================================== le modèle de l'éditeur
class Ed:
    """Le texte, le curseur et le presse-papiers d'un éditeur, d'après le §5. Les points que le contrat ne tranche pas sont des réglages que le banc apprend de l'écran :
        enroule : ← au début d'une ligne passe à la fin de la précédente (et → en fin de ligne au début de la suivante) ;
        collant : ↑ et ↓ gardent la colonne voulue à travers des lignes plus courtes ;
        cumul   : un Ctrl+K qui ne suit pas un Ctrl+K REMPLACE le presse-papiers (True) ou s'y AJOUTE (False)."""

    def __init__(self, nom, lignes):
        self.nom = nom
        self.lignes = list(lignes) if lignes else ['']
        self.l = self.c = 0
        self.hs = 0
        self.modif = False
        self.clip = []
        self.de_suite = False
        self.enroule, self.collant, self.remplace = True, False, True
        self.voulu = 0
        self.cherche = None

    # ---- l'état
    @property
    def n(self):
        return len(self.lignes)

    def courante(self):
        return self.lignes[self.l]

    def _fin(self, garde_clip=False):
        if not garde_clip:
            self.de_suite = False

    def adopter(self, vu):
        """Reprend la position lue à l'écran (curseur, décalage) : le contrat ne fixe pas tout (où va le curseur après un collage, le décalage après un saut)."""
        self.l, self.c, self.hs = vu['l'], vu['c'], vu['hs']
        self.voulu = self.c

    def regle_hs(self, hs=None, l=None, c=None):
        """§5.1 : « tout le texte se décale de 40 colonnes quand le curseur sort à droite, et revient quand il sort à gauche » : la règle pas à pas."""
        hs = self.hs if hs is None else hs
        c = self.c if c is None else c
        while c >= hs + COLS:
            hs += PAS_H
        while c < hs:
            hs -= PAS_H
        return hs

    def maj(self, voulu=True):
        self.c = max(0, min(self.c, len(self.courante())))
        self.l = max(0, min(self.l, self.n - 1))
        self.hs = self.regle_hs()
        if voulu:
            self.voulu = self.c

    def poser(self, l, c):
        """Place le curseur (le décalage horizontal est recalculé par la règle pas à pas, l'appelant le remplace s'il l'a lu à l'écran)."""
        self.l, self.c = l, c
        self.maj()

    # ---- le texte
    def taper(self, s):
        for ch in s:
            x = self.courante()
            if len(x) >= MAX_COLS:
                continue
            self.lignes[self.l] = x[:self.c] + ch + x[self.c:]
            self.c += 1
        self.modif = True
        self._fin()
        self.maj()

    def tab(self):
        self.taper('    ')

    def retrait(self, x=None):
        x = self.courante() if x is None else x
        m = re.match(r'[ \t]*', x)
        return m.group(0)

    def entree(self):
        x = self.courante()
        r = self.retrait(x)[:self.c]   # lecture retenue par le lot 3A : le retrait copié est limité à la colonne du curseur
        self.lignes[self.l] = x[:self.c]
        self.lignes.insert(self.l + 1, r + x[self.c:])
        self.l += 1
        self.c = len(r)
        self.modif = True
        self._fin()
        self.maj()

    def retour(self):
        if self.c > 0:
            x = self.courante()
            self.lignes[self.l] = x[:self.c - 1] + x[self.c:]
            self.c -= 1
        elif self.l > 0:
            p = self.lignes[self.l - 1]
            self.lignes[self.l - 1] = p + self.courante()
            del self.lignes[self.l]
            self.l -= 1
            self.c = len(p)
        else:
            self._fin()
            return
        self.modif = True
        self._fin()
        self.maj()

    def suppr(self):
        x = self.courante()
        if self.c < len(x):
            self.lignes[self.l] = x[:self.c] + x[self.c + 1:]
        elif self.l < self.n - 1:
            self.lignes[self.l] = x + self.lignes[self.l + 1]
            del self.lignes[self.l + 1]
        else:
            self._fin()
            return
        self.modif = True
        self._fin()
        self.maj()

    # ---- les déplacements
    def gauche(self):
        if self.c > 0:
            self.c -= 1
        elif self.enroule and self.l > 0:
            self.l -= 1
            self.c = len(self.courante())
        self._fin()
        self.maj()

    def droite(self):
        if self.c < len(self.courante()):
            self.c += 1
        elif self.enroule and self.l < self.n - 1:
            self.l += 1
            self.c = 0
        self._fin()
        self.maj()

    def _vertical(self, d):
        self.l = max(0, min(self.n - 1, self.l + d))
        self.c = (self.voulu if self.collant else self.c)
        self.c = min(self.c, len(self.courante()))
        self._fin()
        self.maj(voulu=not self.collant)

    def haut(self):
        self._vertical(-1)

    def bas(self):
        self._vertical(1)

    def pghaut(self):
        self._vertical(-LIGNES)

    def pgbas(self):
        self._vertical(LIGNES)

    def debut(self):
        self.c = 0
        self._fin()
        self.maj()

    def fin(self):
        self.c = len(self.courante())
        self._fin()
        self.maj()

    def ctrl_debut(self):
        self.l = self.c = 0
        self._fin()
        self.maj()

    def ctrl_fin(self):
        self.l = self.n - 1
        self.c = len(self.courante())
        self._fin()
        self.maj()

    def aller(self, ligne):
        """Ctrl+G N : la ligne N (à partir de 1) ; la colonne n'est pas fixée par le contrat (début de ligne dans le modèle)."""
        self.l = max(0, min(self.n - 1, ligne - 1))
        self.c = 0
        self._fin()
        self.maj()

    # ---- le presse-papiers
    def ctrl_k(self):
        x = self.courante()
        if not self.de_suite and self.remplace:
            self.clip = []
        if len(self.clip) < CLIP_MAX:
            self.clip.append(x)
        del self.lignes[self.l]
        if not self.lignes:
            self.lignes = ['']
        self.l = min(self.l, self.n - 1)
        self.c = 0
        self.modif = True
        self.de_suite = True
        self.maj()

    def ctrl_c(self):
        self.clip = [self.courante()]
        self._fin()

    def ctrl_v(self):
        """Colle avant la ligne du curseur. Le curseur : la ligne d'origine (descendue de k lignes) dans le modèle ; `autres_positions_collage` donne l'autre forme permise."""
        k = len(self.clip)
        if not k:
            self._fin()
            return
        self.lignes[self.l:self.l] = list(self.clip)
        self.l += k
        self.modif = True
        self._fin()
        self.maj()

    def autres_positions_collage(self, k):
        return [(self.l - k, self.c), (self.l - k, 0)]

    # ---- chercher (§5.2 : après le curseur, casse respectée, on repart du début)
    def chercher_apres(self, motif, fin_motif=False):
        """Le (ligne, colonne de début) du premier `motif` strictement après le curseur ; puis depuis le début. `fin_motif` : le curseur est à la FIN du dernier trouvé (la recherche
        reprend à la colonne du curseur) ; sinon il est au DÉBUT (elle reprend une colonne plus loin)."""
        dep = self.c if fin_motif else self.c + 1
        x = self.courante()
        i = x.find(motif, dep)
        if i >= 0:
            return self.l, i
        for l in range(self.l + 1, self.n):
            i = self.lignes[l].find(motif)
            if i >= 0:
                return l, i
        for l in range(0, self.l + 1):
            i = self.lignes[l].find(motif)
            if i >= 0:
                return l, i
        return None

    # ---- ce qu'on voit
    def etat_gauche(self, base=1, nom=None):
        return '%s  ligne %d/%d  col %d' % (nom or self.nom, self.l + 1, self.n, self.c + base)

    def rangees(self, top, hs):
        """Les 30 lignes de l'écran (sans espace à droite) pour la ligne du haut `top` et le décalage `hs`."""
        out = []
        for i in range(LIGNES):
            l = top + i
            x = self.lignes[l] if 0 <= l < self.n else ''
            out.append(canon(x[hs:hs + COLS]).rstrip())
        return out

    def octets(self):
        return octets_enregistres(self.lignes)


# ====================================================================================================== écran lu contre le modèle
def comparer(ocr, m, base=None, permis=(), hs_strict=False, top=None):
    """Compare l'écran lu (dict : lignes, curseurs, etat) au modèle `m`.
    base : 0 ou 1 (la colonne de la ligne d'état), None : les deux sont acceptées ; permis : d'autres positions (l, c) du curseur que le contrat laisse libres ;
    hs_strict : le décalage doit être celui de la règle pas à pas, à partir de m.hs (le décalage d'avant ; après un saut, l'appelant le remplace par celui qu'il a lu : adopter) ; top : la ligne du haut imposée (sinon : celle que montre l'écran, ce que le contrat ne fixe pas).
    Rend (ok, détail, vu) ; vu = dict(l, c, top, hs, base) lu à l'écran quand c'est cohérent."""
    cur = ocr['curseurs']
    if len(cur) != 1:
        return False, '%d curseurs sur l\'écran (un attendu)' % len(cur), None
    r, cc = cur[0]
    etat = ocr['etat']
    cands = [(m.l, m.c)] + [p for p in permis if tuple(p) != (m.l, m.c)]
    premier = None
    for (l, c) in cands:
        det = []
        tp = l - r
        hs = c - cc
        if top is not None and tp != top:
            det.append('la ligne du haut est %d (attendu %d)' % (tp, top))
        if tp < 0 or (tp > 0 and m.n <= LIGNES):
            det.append('la ligne du haut est %d : le texte de %d lignes tient dans l\'écran, il ne doit pas défiler' % (tp, m.n))
        if hs < 0 or hs % PAS_H:
            det.append('le décalage horizontal serait %d (un multiple de 40 attendu)' % hs)
        elif hs_strict and hs != m.regle_hs(m.hs, l, c):
            det.append('décalage horizontal %d, la règle pas à pas donne %d' % (hs, m.regle_hs(m.hs, l, c)))
        if not det:
            save = (m.l, m.c)
            att = m.rangees(tp, hs)
            if att != ocr['lignes']:
                i = next(i for i, (a, b) in enumerate(zip(att, ocr['lignes'])) if a != b)
                det.append('ligne d\'écran %d : attendu %r, lu %r' % (i, att[i], ocr['lignes'][i]))
            m.l, m.c = save
        if not det:
            bases = (0, 1) if base is None else (base,)
            vide = m.lignes == ['']                                    # un texte vide : une ligne vide, ou aucune ligne (« ligne 1/0 » ?) : le contrat ne dit pas
            bon = [b for b in bases if etat['ligne'] in ((l + 1, 0) if vide else (l + 1,)) and etat['total'] in ((m.n, 0) if vide else (m.n,)) and etat['col'] == c + b]
            if etat['nom'] is None:
                det.append('la ligne d\'état ne commence pas par « NOM  ligne L/N  col C » : %r' % etat['brut'])
            elif not bon:
                det.append('ligne d\'état %r : attendu « ligne %d/%d  col %s »' % (etat['brut'][:40], l + 1, m.n, ' ou '.join(str(c + b) for b in bases)))
            else:
                return True, '', dict(l=l, c=c, top=tp, hs=hs, base=bon[0])
        if premier is None:
            premier = '; '.join(det)
    return False, premier, None


# ====================================================================================================== un faux écran d'éditeur (pour essayer l'OCR)
def zone_editeur(lignes, curseur=None, gauche='', droite='', hs=0, x_gauche=4, x_droite=None):
    """Une zone utile de 648 × 500 dessinée avec le moteur du modèle de la carte : fond BLANC, `lignes` (30 au plus, déjà décalées), le curseur (ligne, colonne) en pavé NOIR avec le
    caractère en BLANC, la bande d'état GRIS avec `gauche` en x_gauche et `droite` à x_droite (None : collée à droite par 4 pixels)."""
    def dessin(g, w, h):
        g.rect(0, 0, w, h, BLANC)
        for l, t in enumerate(lignes[:LIGNES]):
            t = t.replace('\t', ' ')
            if t.strip():
                g.texte(X0, Y0 + 16 * l, t[:COLS], NOIR, None)
        if curseur:
            l, c = curseur
            ch = (lignes[l] if l < len(lignes) else '')
            ch = ch[c] if c < len(ch) else ' '
            g.rect(X0 + 8 * c, Y0 + 16 * l, 8, 15, NOIR)
            if ch != ' ':
                g.texte(X0 + 8 * c, Y0 + 16 * l, ch, BLANC, None)
        g.rect(0, BANDE_Y, LARGE, BANDE_H, GRIS)
        if gauche:
            g.texte(x_gauche, BANDE_Y, gauche, NOIR, None)
        if droite:
            g.texte(x_droite if x_droite is not None else LARGE - 4 - 8 * len(droite), BANDE_Y, droite, NOIR, None)
    return MO._zone(LARGE, HAUT, dessin)


def lire_zone(zone):
    """L'OCR complet d'une zone : dict(lignes, curseurs, anom, etat). Les couleurs du C et des .S (rapport 35 §6) sont lues comme du noir ; elles sont
    jugées par tests/apps/scenarios_edit.py."""
    zone = zone.copy()
    t = zone[2:482, 4:644]
    for c in (0x0014, 0xA000, 0x0320, 0x8010, 0x8A20):
        t[t == c] = 0
    lignes, curseurs, anom = ocr_texte(zone)
    return dict(lignes=lignes, curseurs=curseurs, anom=anom, etat=lire_etat(zone))
