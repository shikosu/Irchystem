#!/usr/bin/env python3
"""modele_edit.py : le modèle Python du nouvel éditeur (contrat : rapport 35, et rapport 08 §5 pour ce qui ne change pas), écrit sans lire apps/edit.c.

Trois choses : un petit analyseur de C et d'assembleur (les couleurs), le dessin attendu de la fenêtre (au pixel près), et le texte avec son curseur, sa
sélection, son presse-papiers et son histoire (annuler, refaire, marque « * »).

Ce que le contrat ne fixe pas n'est pas deviné : un geste rend une LISTE d'issues permises (la préférée d'abord) et le banc retient celle que montre
l'écran. De même pour les frontières entre deux actions d'annulation : « dur » (l'éditeur ne doit pas les fondre) ou « mou » (les deux lectures passent)."""
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'terminal'))
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, ICI)
import numpy as np           # noqa: E402
import modeles6 as MO        # noqa: E402

MAX_LIGNES, MAX_COLS, PRESSE_MAX = 832, 255, 8192
NOIR, BLANC, GRIS, BLEU = 0x0000, 0xFFFF, 0xCE79, 0x29FB
GROUPE = 40

# ======================================================================================================
#  LA TABLE À COMPLÉTER quand l'auteur aura donné les couleurs et les textes. None : le banc apprend la couleur à l'écran (puis exige qu'elle soit
#  toujours la même, distincte des autres et de la bonne teinte), ou accepte tout message non vide.
# ======================================================================================================
COULEURS = {            # RGB565
    'N': NOIR,          # le reste
    'M': 0x0014,          # mots du langage : bleu foncé
    'C': 0xA000,          # chaînes et caractères : rouge sombre
    'K': 0x0320,          # commentaires : vert sombre
    'D': 0x8010,          # « # » et sa directive : violet
    'B': 0x8A20,          # nombres : brun
}
SEL_ENCRE, SEL_FOND = BLANC, BLEU
MESSAGES = {            # expressions régulières cherchées dans la ligne d'état ; None : un message quelconque, non vide
    'trop_annuler': 'trop gros pour \xeatre annul\xe9',                    # rapport 35 §2
    'trop_presse': 'trop long pour le presse-papiers',                     # rapport 35 §4
    'remplaces': r'(\d+) remplac\xe9',                                     # rapport 35 §5
    'colle_255': None,          # coller : une ligne dépasserait 255 caractères
    'colle_832': None,          # coller : plus de 832 lignes
    'remplace_255': None,       # remplacer : la ligne dépasserait 255 caractères
    'enregistre': r'enregistr\xe9 ?: (\d+) lignes?',                       # rapport 08 §5.3
    'carte_pleine': r'erreur : carte pleine',                              # rapport 08 §5.3
    'nouveau': r'nouveau fichier',
    'trop_grand': r'trop grand : ligne (\d+)',
}
INVITE_REMPLACER, INVITE_PAR = 'remplacer : ', 'par : '
CHOISIS = r'{n}(?!\d)'          # « la ligne d'état montre le nombre de caractères choisis » : le nombre, dans le message
RE_CHOISIS = r'^(\d+) choisi'    # la forme du message, quand on le reconnaît

MOTS = set('auto break case char const continue default do else enum extern for goto if int long register return short signed sizeof static struct switch '
           'typedef union unsigned void volatile while'.split())


# ====================================================================================================== l'analyseur
def genre(nom):
    ext = nom.upper().rsplit('.', 1)[-1] if '.' in nom else ''
    return 'c' if ext in ('C', 'H') else 'asm' if ext in ('S', 'ASM') else None


_cache = {}


def analyser_ligne(g, s, dans):
    """(classes, dans un commentaire à la fin). g : 'c', 'asm' ou None ; dans : la ligne commence dans un commentaire."""
    k = (g, s, dans)
    r = _cache.get(k)
    if r is not None:
        return r
    n = len(s)
    out = ['N'] * n
    i = 0
    if g == 'asm':
        while i < n:
            if s[i] == ';':
                out[i:] = 'K' * (n - i)
                break
            if s[i] == '"':
                j = i + 1
                while j < n and s[j] != '"':
                    j += 2 if s[j] == '\\' else 1
                j = min(j + 1, n)
                out[i:j] = 'C' * (j - i)
                i = j
            else:
                i += 1
    elif g == 'c':
        if dans:
            j = s.find('*/')
            if j < 0:
                out = ['K'] * n
                i = n
            else:
                out[:j + 2] = 'K' * (j + 2)
                i, dans = j + 2, False
        debut = True                 # rien que des blancs depuis le début de la ligne
        while i < n:
            c = s[i]
            if c == '#' and debut:
                m = re.compile(r'#[ \t]*[A-Za-z_]*').match(s, i)
                out[i:m.end()] = 'D' * (m.end() - i)
                i, debut = m.end(), False
                continue
            if c not in ' \t':
                debut = False
            if s.startswith('/*', i):
                j = s.find('*/', i + 2)
                if j < 0:
                    out[i:] = 'K' * (n - i)
                    dans, i = True, n
                else:
                    out[i:j + 2] = 'K' * (j + 2 - i)
                    i = j + 2
            elif s.startswith('//', i):
                out[i:] = 'K' * (n - i)
                break
            elif c in '"\'':
                j = i + 1
                while j < n and s[j] != c:
                    j += 2 if s[j] == '\\' else 1
                j = min(j + 1, n)
                out[i:j] = 'C' * (j - i)
                i = j
            elif c.isascii() and (c.isalpha() or c == '_'):
                m = re.compile(r'[A-Za-z0-9_]*').match(s, i)
                if m.group(0) in MOTS:
                    out[i:m.end()] = 'M' * (m.end() - i)
                i = m.end()
            elif c in '0123456789':
                m = re.compile(r'[0-9][A-Za-z0-9_]*').match(s, i)          # « 60int » : un seul mot, comme le préprocesseur du C
                out[i:m.end()] = 'B' * (m.end() - i)
                i = m.end()
            else:
                i += 1
    r = (''.join(out), dans)
    if len(_cache) > 200000:
        _cache.clear()
    _cache[k] = r
    return r


def classes(nom, lignes, jusqua):
    """Les classes des lignes 0 à jusqua - 1."""
    g, dans, out = genre(nom), False, []
    for s in lignes[:jusqua]:
        c, dans = analyser_ligne(g, s, dans)
        out.append(c)
    return out


# ====================================================================================================== le dessin attendu
def glyphes():
    return MO.glyphes()


def colonnes_rangees(w, h):
    """(colonnes, rangées) d'une zone utile w x h : 648 x 500 donne 80 x 30."""
    return (w - 8) // 8, (h - 18) // 16


def ordonner(a, b):
    return (a, b) if a <= b else (b, a)


def dessin(nom, lignes, cur, anc, top, hs, w, h, couleurs=True, curseur=True):
    """Le texte attendu : (image des h - 16 lignes de pixels du haut, masque des pixels à comparer)."""
    cols, rows = colonnes_rangees(w, h)
    codes = np.full((rows, cols), 32, np.int32)
    fg = np.zeros((rows, cols), np.uint16)
    bg = np.full((rows, cols), BLANC, np.uint16)
    cl = classes(nom, lignes, top + rows) if couleurs else None
    sel = ordonner(anc, cur) if anc is not None and anc != cur else None
    for r in range(rows):
        l = top + r
        if not 0 <= l < len(lignes):
            continue
        s = lignes[l]
        for k, ch in enumerate(s[hs:hs + cols]):
            codes[r, k] = ord(ch) & 255 if ch != '\t' else 32
            if couleurs:
                fg[r, k] = COULEURS[cl[l][hs + k]] if COULEURS[cl[l][hs + k]] is not None else NOIR
        if sel:
            (l0, c0), (l1, c1) = sel
            if l0 <= l <= l1:
                a = c0 if l == l0 else 0
                b = c1 if l == l1 else len(s) + 1          # la fin de ligne prise : une case de plus
                a, b = max(a - hs, 0), max(min(b - hs, cols), 0)
                fg[r, a:b] = SEL_ENCRE
                bg[r, a:b] = SEL_FOND
    G = glyphes()
    encre = G[codes].transpose(0, 2, 1, 3).reshape(rows * 16, cols * 8)
    plein = lambda a: np.repeat(np.repeat(a, 16, 0), 8, 1)     # noqa: E731
    texte = np.where(encre, plein(fg), plein(bg))
    img = np.full((h - 16, w), BLANC, np.uint16)
    img[2:2 + rows * 16, 4:4 + cols * 8] = texte
    masque = np.ones(img.shape, bool)
    if (w - 8) % 8:
        masque[:, 4 + cols * 8:] = False
    if (h - 18) % 16:
        masque[2 + rows * 16:, :] = False
    r, k = cur[0] - top, cur[1] - hs
    if curseur and 0 <= r < rows and 0 <= k < cols:
        s = lignes[cur[0]] if cur[0] < len(lignes) else ''
        ch = ord(s[cur[1]]) & 255 if cur[1] < len(s) and s[cur[1]] != '\t' else 32
        x, y = 4 + 8 * k, 2 + 16 * r
        img[y:y + 15, x:x + 8] = np.where(G[ch][:15], BLANC, NOIR)
        masque[y + 15, x:x + 8] = False                        # la 16e ligne de la case sous le curseur
    return img, masque


# ====================================================================================================== le texte
def lire_fichier(octets):
    t = octets.replace(b'\r', b'')
    L = t.split(b'\n')
    if L and L[-1] == b'':
        L.pop()
    return [x.decode('latin-1') for x in L] or ['']


def octets_de(lignes):
    return b''.join(x.encode('latin-1') + b'\n' for x in lignes)


def pos_texte(lignes, p):
    """Le décalage du caractère (l, c) dans le texte « lignes jointes »."""
    return sum(len(x) + 1 for x in lignes[:p[0]]) + p[1]


def morceau(lignes, a, b):
    """Le texte de a à b (a <= b)."""
    if a[0] == b[0]:
        return lignes[a[0]][a[1]:b[1]]
    return '\n'.join([lignes[a[0]][a[1]:]] + lignes[a[0] + 1:b[0]] + [lignes[b[0]][:b[1]]])


def sans(lignes, a, b):
    out = list(lignes)
    out[a[0]:b[0] + 1] = [out[a[0]][:a[1]] + out[b[0]][b[1]:]]
    return out


def inserer(lignes, p, texte):
    """(nouvelles lignes, position après le texte inséré)."""
    morc = texte.split('\n')
    s = lignes[p[0]]
    deb, fin = s[:p[1]], s[p[1]:]
    if len(morc) == 1:
        nv = [deb + texte + fin]
        apres = (p[0], p[1] + len(texte))
    else:
        nv = [deb + morc[0]] + morc[1:-1] + [morc[-1] + fin]
        apres = (p[0] + len(morc) - 1, len(morc[-1]))
    out = list(lignes)
    out[p[0]:p[0] + 1] = nv
    return out, apres


def trop(lignes):
    """None, 'colle_255' ou 'colle_832'."""
    if len(lignes) > MAX_LIGNES:
        return 'colle_832'
    if any(len(x) > MAX_COLS for x in lignes):
        return 'colle_255'
    return None


class Presse:
    """Le presse-papiers du système : un seul pour tous les éditeurs. `ligne` : une ligne entière copiée sans sélection, et qui l'a copiée."""

    def __init__(self):
        self.texte, self.ligne = '', None

    def poser(self, texte, ligne=None):
        self.texte, self.ligne = texte, ligne


class Issue:
    """Une issue permise d'un geste. etapes : [(nature, lignes, curseur, ancre)] à enregistrer dans l'histoire ; sans étape, seuls le curseur et l'ancre
    changent. cur = None : libre (le banc le lit dans la ligne d'état). msg : clé de MESSAGES attendue."""

    def __init__(self, cur, anc=None, etapes=(), pos=None, presse=None, msg=None, k=False, avant_libre=False):
        self.avant_libre = avant_libre          # remplacer : où était le curseur « avant l'action » n'est pas fixé
        self.cur, self.anc, self.etapes, self.pos, self.presse, self.msg, self.k = cur, anc, list(etapes), pos, presse, msg, k


class Ed:
    def __init__(self, nom, lignes, presse):
        self.nom, self.presse = nom, presse
        self.lignes = list(lignes)
        self.cur, self.anc = (0, 0), None
        self.hist = [(tuple(self.lignes), ((0, 0), None), ((0, 0), None))]      # (texte, curseur avant l'action, curseur après)
        self.bord = []               # bord[q] : entre l'état q et l'état q + 1 : 'dur' ou 'mou'
        self.pos, self.enreg = 0, 0
        self.rupture, self.dernier, self.compte = None, None, 0
        self.suite_k = False

    # ---- l'état
    @property
    def n(self):
        return len(self.lignes)

    def modif_a(self, pos):
        """« * » si l'on est à l'état `pos` de l'histoire."""
        return pos != self.enreg

    @property
    def modif(self):
        return self.modif_a(self.pos)

    def sel(self):
        if self.anc is None or self.anc == self.cur:
            return None
        return ordonner(self.anc, self.cur)

    def borner(self, p):
        l = max(0, min(p[0], self.n - 1))
        return (l, max(0, min(p[1], len(self.lignes[l]))))

    # ---- l'histoire
    def _rompre(self, force):
        if force == 'dur' or self.rupture is None:
            self.rupture = force

    def _noter(self, nature, lignes, avant, apres):
        if self.pos < len(self.hist) - 1:
            if self.enreg is not None and self.enreg > self.pos:
                self.enreg = None
            del self.hist[self.pos + 1:]
            del self.bord[self.pos:]
            self._rompre('dur')
        if self.rupture is None and self.pos and ((nature == 'frappe' and self.dernier == 'frappe' and self.compte < GROUPE) or (nature == 'efface' and self.dernier == 'efface')):
            self.hist[self.pos] = (tuple(lignes), self.hist[self.pos][1], apres)
            self.compte += 1
        else:
            if self.pos:
                if self.rupture == 'dur' or 'bloc' in (nature, self.dernier):
                    b = 'dur'
                elif self.rupture == 'mou' or 'mou' in (nature, self.dernier):
                    b = 'mou'
                else:
                    b = 'dur'
            else:
                b = 'dur'
            self.hist.append((tuple(lignes), avant, apres))
            self.bord.append(b)
            self.pos += 1
            self.compte = 1
        self.rupture, self.dernier = None, nature

    def adopter(self, issue, cur):
        """L'issue que l'écran a montrée devient l'état du modèle."""
        avant = (None, None) if issue.avant_libre else (self.cur, self.anc)
        if issue.presse is not None:
            self.presse.poser(*issue.presse)
        if issue.pos is not None:                      # annuler, refaire
            self.pos = issue.pos
            self.lignes = list(self.hist[self.pos][0])
            self.rupture = 'dur'
            self.cur, self.anc = cur, issue.anc
        elif issue.etapes:
            for i, (nature, lignes, c, a) in enumerate(issue.etapes):
                if i:
                    self._rompre('mou')
                self.lignes = list(lignes)
                self._noter(nature, lignes, avant, (cur if i == len(issue.etapes) - 1 else c, a))
                avant = (None, None) if issue.avant_libre else (c, a)
            self.cur, self.anc = cur, issue.anc
        else:
            if (cur, issue.anc) != (self.cur, self.anc):
                self._rompre('dur')
            else:
                self._rompre('mou')
            self.cur, self.anc = cur, issue.anc
        self.suite_k = issue.k

    def rien(self, msg=None, cur=None):
        return Issue(cur or self.cur, self.anc, msg=msg)

    def enregistre(self):
        self.enreg = self.pos
        self._rompre('mou')
        self.suite_k = False

    # ---- la saisie (chaque méthode rend la liste des issues permises)
    def _effacer_sel(self):
        a, b = self.sel()
        return sans(self.lignes, a, b), a

    def taper(self, ch):
        if self.sel():
            L, p = self._effacer_sel()
            pre = [('efface_sel', L, p, None)]
        else:
            L, p, pre = self.lignes, self.cur, []
        s = L[p[0]]
        nature = 'frappe'
        if ch == '}' and s[:p[1]].strip(' \t') == '' and p[1]:
            k = 0
            while k < 4 and p[1] - k > 0 and s[p[1] - k - 1] == ' ':
                k += 1
            s = s[:p[1] - k] + s[p[1]:]
            p = (p[0], p[1] - k)
            L = L[:p[0]] + [s] + L[p[0] + 1:]
            nature = 'mou' if k else 'frappe'
        if len(s) >= MAX_COLS:
            if pre:
                return [Issue(p, None, pre)]
            return [self.rien()]
        L, q = inserer(L, p, ch)
        return [Issue(q, None, pre + [(nature, L, q, None)])]

    def entree(self):
        if self.sel():
            L, p = self._effacer_sel()
            pre = [('efface_sel', L, p, None)]
        else:
            L, p, pre = self.lignes, self.cur, []
        if len(L) >= MAX_LIGNES:
            return [self.rien()]
        deb = L[p[0]][:p[1]]
        r = re.match(r'[ \t]*', deb).group(0)
        choix = [r]
        if deb.endswith('{'):
            choix = [r + '    ']
        elif deb.rstrip(' \t').endswith('{'):
            choix = [r + '    ', r]                  # « après { » avec des blancs derrière : le contrat ne tranche pas
        out = []
        for r2 in choix:
            L2, _ = inserer(L, p, '\n' + r2)
            q = (p[0] + 1, len(r2))
            out.append(Issue(q, None, pre + [('mou', L2, q, None)]))
        return out

    def _effacer_un(self, avant):
        if self.sel():
            L, p = self._effacer_sel()
            return [Issue(p, None, [('efface_sel', L, p, None)])]
        l, c = self.cur
        a = (l, c - 1) if avant and c else (l - 1, len(self.lignes[l - 1])) if avant and l else None if avant else (l, c)
        if a is None:
            return [self.rien()]
        b = (a[0], a[1] + 1) if a[1] < len(self.lignes[a[0]]) else (a[0] + 1, 0)
        if b[0] >= self.n:
            return [self.rien()]
        L = sans(self.lignes, a, b)
        if len(L[a[0]]) > MAX_COLS:
            return [self.rien()]
        return [Issue(a, None, [('efface', L, a, None)])]

    def retour(self):
        return self._effacer_un(True)

    def suppr(self):
        return self._effacer_un(False)

    def tab(self):
        if not self.sel():
            L, q = inserer(self.lignes, self.cur, '    ')
            if len(L[q[0]]) > MAX_COLS:
                return [self.rien()]
            return [Issue(q, None, [('mou', L, q, None)])]
        return self._decaler(True)

    def maj_tab(self):
        if not self.sel():
            return [self.rien()]
        return self._decaler(False)

    def _decaler(self, plus):
        a, b = self.sel()
        derniers = [b[0]]
        if b[1] == 0 and b[0] > a[0]:
            derniers = [b[0] - 1, b[0]]
        out = []
        for dl in derniers:
            vides = [True, False] if plus and any(not x for x in self.lignes[a[0]:dl + 1]) else [True]
            for avec_vides in vides:
                L, d = list(self.lignes), {}
                for l in range(a[0], dl + 1):
                    if plus:
                        k = 4 if L[l] or avec_vides else 0
                        L[l] = ' ' * k + L[l]
                        if len(L[l]) > MAX_COLS:
                            return [self.rien()]
                    else:
                        k = -(len(L[l]) - len(L[l].lstrip(' ')))
                        k = max(k, -4)
                        L[l] = L[l][-k:]
                    d[l] = k

                def depl(p, colle):
                    k = d.get(p[0], 0)
                    if colle and p[1] == 0:
                        return p
                    return (p[0], max(0, p[1] + k))
                envers = self.cur < self.anc
                paires = [(depl(a, False), depl(b, False)), (depl(a, True), depl(b, False)), (depl(a, True), depl(b, True)),
                          ((a[0], 0), (dl, len(L[dl])))]
                if dl + 1 < len(L):
                    paires.append(((a[0], 0), (dl + 1, 0)))
                vus = []
                for x, y in paires:
                    anc, cur = (y, x) if envers else (x, y)
                    if (cur, anc) not in vus:
                        vus.append((cur, anc))
                        if L == self.lignes:
                            out.append(Issue(cur, anc))
                        else:
                            out.append(Issue(cur, anc, [('bloc', L, cur, anc)]))
        return out

    # ---- les déplacements
    def aller(self, quoi, maj=False, page=30):
        l, c = self.cur
        s = self.sel()
        if not maj and s and quoi in ('gauche', 'droite'):
            p = s[0] if quoi == 'gauche' else s[1]
        else:
            if quoi == 'gauche':
                p = (l, c - 1) if c else (l - 1, len(self.lignes[l - 1])) if l else (l, c)
            elif quoi == 'droite':
                p = (l, c + 1) if c < len(self.lignes[l]) else (l + 1, 0) if l < self.n - 1 else (l, c)
            elif quoi in ('haut', 'bas', 'pghaut', 'pgbas'):
                d = {'haut': -1, 'bas': 1, 'pghaut': -page, 'pgbas': page}[quoi]
                p = self.borner((l + d, c))
            elif quoi == 'debut':
                p = (l, 0)
            elif quoi == 'fin':
                p = (l, len(self.lignes[l]))
            elif quoi == 'ctrl_debut':
                p = (0, 0)
            else:
                p = (self.n - 1, len(self.lignes[-1]))
        anc = (self.anc if self.anc is not None else self.cur) if maj else None
        out = [Issue(p, anc)]
        if maj and self.sel() and self.cur == self.sel()[0] and pos_texte(self.lignes, self.sel()[1]) - pos_texte(self.lignes, self.cur) == 1 and self.anc[1] == 0:
            # la seule fin de ligne choisie, sous le curseur : après un message, rien à l'écran ne dit si la sélection est encore là
            out.append(Issue(p, self.cur))
        return out

    def placer_en(self, p, maj=False):
        p = self.borner(p)
        return [Issue(p, (self.anc if self.anc is not None else self.cur) if maj else None)]

    def glisser(self, a, b):
        a, b = self.borner(a), self.borner(b)
        return [Issue(b, a if a != b else None)]

    def tout(self):
        fin = (self.n - 1, len(self.lignes[-1]))
        return [Issue(fin, (0, 0)), Issue((0, 0), fin)]

    # ---- le presse-papiers
    def _ligne_entiere(self, couper, ajoute=''):
        l, c = self.cur
        texte = ajoute + self.lignes[l] + '\n'
        if len(texte) > PRESSE_MAX:
            return [self.rien('trop_presse')]
        pr = (texte, self)
        if not couper:
            return [Issue(self.cur, None, presse=pr)]
        L = self.lignes[:l] + self.lignes[l + 1:]
        if not L:
            L = ['']
        choix = []
        if l < len(L):
            choix += [(L, (l, 0)), (L, (l, min(c, len(L[l]))))]
        else:
            choix += [(L, (len(L) - 1, min(c, len(L[-1])))), (L, (len(L) - 1, 0)), (L, (len(L) - 1, len(L[-1]))), (self.lignes[:l] + [''], (l, 0))]
        out = []
        for M, q in choix:
            if M != self.lignes:
                out.append(Issue(q, None, [('bloc', M, q, None)], presse=pr))
            else:                               # couper la ligne vide d'un texte vide : « modifié » ou non, les deux se défendent
                out += [Issue(q, None, presse=pr), Issue(q, None, [('bloc', M, q, None)], presse=pr)]
        return out

    def copier(self, couper=False):
        s = self.sel()
        if not s:
            return self._ligne_entiere(couper)
        texte = morceau(self.lignes, *s)
        if len(texte) > PRESSE_MAX:
            return [self.rien('trop_presse')]
        if not couper:
            return [Issue(self.cur, self.anc, presse=(texte, None))]
        L, p = self._effacer_sel()
        return [Issue(p, None, [('bloc', L, p, None)], presse=(texte, None))]

    def couper(self):
        return self.copier(True)

    def ctrl_k(self):
        iss = self._ligne_entiere(True, self.presse.texte if self.suite_k else '')
        for i in iss:
            i.k = i.msg is None
        return iss

    def coller(self):
        t = self.presse.texte
        if not t:
            return [self.rien()]
        ligne = self.presse.ligne is not None
        if ligne and not self.sel():
            morc = t[:-1].split('\n')
            L = self.lignes[:self.cur[0]] + morc + self.lignes[self.cur[0]:]
            if trop(L):
                return [self.rien(trop(L))]
            l = self.cur[0] + len(morc)
            qs = [(l, self.cur[1]), (l, 0)]
            if self.presse.ligne is not self:
                # copiée par un AUTRE éditeur : se souvient-il que c'était une ligne entière ? le contrat ne le dit pas
                L2, q2 = inserer(self.lignes, self.cur, t)
                return [Issue(q, None, [('bloc', L, q, None)]) for q in qs] + [Issue(q2, None, [('bloc', L2, q2, None)])]
            return [Issue(q, None, [('bloc', L, q, None)]) for q in qs]
        if self.sel():
            base, p = self._effacer_sel()
        else:
            base, p = self.lignes, self.cur
        L, q = inserer(base, p, t)
        if trop(L):
            return [self.rien(trop(L))]
        return [Issue(q, None, [('bloc', L, q, None)])]

    # ---- annuler, refaire
    def annuler(self):
        if self.pos == 0:
            return [Issue(self.cur, None), self.rien()]        # rien à faire : la sélection tombe ou reste (si le curseur la cache, on la suppose tombée)
        qs = [self.pos - 1]
        while qs[-1] > 0 and self.bord[qs[-1]] == 'mou':
            qs.append(qs[-1] - 1)
        out = []
        for q in qs:
            cur, anc = self.hist[q + 1][1]
            out.append(Issue(cur, None, pos=q))
            if anc is not None:
                out.append(Issue(cur, anc, pos=q))
        return out

    def refaire(self):
        fin = len(self.hist) - 1
        if self.pos >= fin:
            return [Issue(self.cur, None), self.rien()]        # rien à faire : la sélection tombe ou reste (si le curseur la cache, on la suppose tombée)
        qs = [self.pos + 1]
        while qs[-1] < fin and self.bord[qs[-1]] == 'mou':
            qs.append(qs[-1] + 1)
        out = []
        for q in qs:
            cur, anc = self.hist[q][2]
            out.append(Issue(cur, None, pos=q))
            if anc is not None:
                out.append(Issue(cur, anc, pos=q))
            out.append(Issue(None, None, pos=q))          # « le curseur après refaire » : le contrat ne le dit pas
        return out

    # ---- remplacer
    def occurrences(self, motif, depuis=(0, 0)):
        out = []
        for l in range(depuis[0], self.n):
            i = depuis[1] if l == depuis[0] else 0
            while True:
                i = self.lignes[l].find(motif, i)
                if i < 0:
                    break
                out.append((l, i))
                i += len(motif)
        return out

    def remplacer(self, motif, par, reponses):
        """Depuis le début du texte (le banc met le curseur en (0, 0) avant). reponses : suite de 'o', 'n', 't', 'e' (Échap).
        Rend (issues, nombre remplacé, cause) ; cause = 'remplace_255' si l'on s'arrête sur une ligne trop longue."""
        L = list(self.lignes)
        etapes, groupe, nb, cause = [], False, 0, None
        i, tout, stop = 0, False, False
        for l in range(self.n):
            c = 0
            while not stop:
                c = L[l].find(motif, c)
                if c < 0:
                    break
                rep = 'o'
                if not tout:
                    if i >= len(reponses):
                        raise ValueError('pas assez de réponses')
                    rep = reponses[i]
                    i += 1
                    if rep == 't':
                        tout, rep = True, 'o'
                if rep == 'e':
                    stop = True
                elif rep == 'n':
                    c += len(motif)
                else:
                    s = L[l][:c] + par + L[l][c + len(motif):]
                    if len(s) > MAX_COLS:
                        cause, stop = 'remplace_255', True
                        break
                    L = L[:l] + [s] + L[l + 1:]
                    c += len(par)
                    nb += 1
                    if tout and groupe:
                        etapes[-1] = ('mou', L, (l, c), None)
                    else:
                        etapes.append(('mou', L, (l, c), None))
                        groupe = tout
            if stop:
                break
        return [Issue(None, None, etapes, avant_libre=True)], nb, cause
