#!/usr/bin/env python3
"""modeles8d.py : les oracles et les modèles du banc des sous-dossiers (S88 : contrat 08 §2.4, §3, §4.4, §6, §8, T21, T22), refaits d'après le CONTRAT seul.
Rien n'est lu dans os/*.c, lib/libc.c, apps/terminal.c ni apps/term/*. Ils ne se servent ni du code de l'OS ni de mtools pour LIRE une carte (mtools sert à la FAIRE) :

  Image          lit directement une image FAT32 (secteur de boot, FAT, chaînes de clusters, entrées de dossier de 32 octets, noms longs sautés) ;
  verifier_*     « . » et « .. » justes dans chaque dossier, chaînes sans croisement ni cycle, taille = longueur de la chaîne, clusters PERDUS (alloués mais atteints
                 par aucun dossier), deux FAT égales : un second avis, plus strict sur ce point que fsck.fat -n (le §8 demande « aucun cluster perdu ») ;
  chemins        normaliser() : les règles du §6.2 (8.3, « . », « .. », « // », 63 caractères, 8 niveaux) ;
  ModeleFS       un système de fichiers en mémoire avec les codes du §2.4 : mkdir, rmdir, renommer, creer, supprimer, cd ; sert au scénario aléatoire (S88l) ;
  invite         l'invite du Terminal (T3) : « irchystem> », « irchystem /A/B> » ;
  presque_pleine une carte dont il reste exactement N clusters libres (T22)."""
import os
import random
import re
import struct

import sdcard8 as SD8

ATTR_DOSSIER = 0x10
INTERDITS = set('"*+,/:;<=>?[\\]|')          # fs_pname du moniteur (§6.2) ; l'espace et les caractères < 32 aussi


# ====================================================================================================== lecture directe d'une image FAT32
class Image:
    """Une image FAT32 lue en Python. `src` : un chemin ou des octets."""
    def __init__(self, src):
        if isinstance(src, str):
            with open(src, 'rb') as fh:
                d = fh.read()
        else:
            d = bytes(src)
        self.d = d
        (self.bps,) = struct.unpack_from('<H', d, 11)
        self.spc = d[13]
        (self.reserves,) = struct.unpack_from('<H', d, 14)
        self.nfat = d[16]
        (t16,) = struct.unpack_from('<H', d, 19)
        (t32,) = struct.unpack_from('<I', d, 32)
        self.total = t16 or t32
        (self.fatlen,) = struct.unpack_from('<I', d, 36)
        (self.racine,) = struct.unpack_from('<I', d, 44)
        (self.fsinfo,) = struct.unpack_from('<H', d, 48)
        self.cl = self.spc * self.bps                                  # octets par cluster
        self.debut_donnees = self.reserves + self.nfat * self.fatlen
        self.nclusters = (self.total - self.debut_donnees) // self.spc
        self._fat = [self._lire_fat(n) for n in range(self.nfat)]

    def _lire_fat(self, n):
        o = (self.reserves + n * self.fatlen) * self.bps
        return struct.unpack_from('<%dI' % (self.fatlen * self.bps // 4), self.d, o)

    def fat(self, c, n=0):
        return self._fat[n][c] & 0x0FFFFFFF

    def chaine(self, c):
        """La liste des clusters qui suivent `c` ; ValueError si la chaîne boucle ou sort de la carte."""
        out, vus = [], set()
        while 2 <= c < self.nclusters + 2:
            if c in vus:
                raise ValueError('chaîne en boucle au cluster %d' % c)
            vus.add(c)
            out.append(c)
            c = self.fat(c)
            if c >= 0x0FFFFFF8:
                return out
        raise ValueError('chaîne qui sort de la carte (cluster suivant %#x)' % c)

    def octets_cluster(self, c):
        o = (self.debut_donnees + (c - 2) * self.spc) * self.bps
        return self.d[o:o + self.cl]

    def entrees(self, c):
        """Les entrées de 32 octets du dossier qui commence au cluster `c`, brutes : [(nom11 (octets), attr, cluster, taille, octets32)], jusqu'au marqueur de fin (0x00) ;
        les entrées effacées (0xE5) et les morceaux de noms longs (attr 0x0F) sont gardés avec leur marque : nom11[0] == 0xE5 ou attr == 0x0F."""
        out = []
        for cc in self.chaine(c):
            b = self.octets_cluster(cc)
            for i in range(0, len(b), 32):
                e = b[i:i + 32]
                if e[0] == 0:
                    return out
                hi, = struct.unpack_from('<H', e, 20)
                lo, = struct.unpack_from('<H', e, 26)
                (taille,) = struct.unpack_from('<I', e, 28)
                out.append((bytes(e[0:11]), e[11], (hi << 16) | lo, taille, bytes(e)))
        return out

    def vraies(self, c):
        """Les entrées d'un dossier qui sont de vrais fichiers ou dossiers, sans « . » ni « .. » : [(nom 'NOM.EXT', est_dossier, cluster, taille)]."""
        out = []
        for n, a, cl, t, _ in self.entrees(c):
            if n[0] == 0xE5 or a == 0x0F or a & 0x08:
                continue
            if n[:1] == b'.':
                continue
            out.append((nom83(n), bool(a & ATTR_DOSSIER), cl, t))
        return out

    def chaine_sure(self, c):
        """Comme chaine(), mais [] si la chaîne est abîmée (le banc juge, il ne plante pas)."""
        try:
            return self.chaine(c)
        except ValueError:
            return []

    def arbre(self):
        """{chemin: ('d', cluster) | ('f', taille, cluster)} depuis la racine ('/' = la racine). Un dossier dont la chaîne est abîmée est noté dans self.erreurs (et sauté)."""
        res = {'/': ('d', self.racine)}
        self.erreurs = []

        def descendre(c, pref):
            try:
                ent = self.vraies(c)
            except ValueError as ex:
                self.erreurs.append('%s : %s' % (pref, ex))
                return
            for nom, d, cl, t in ent:
                ch = (pref.rstrip('/') + '/' + nom)
                if d:
                    res[ch] = ('d', cl)
                    descendre(cl, ch)
                else:
                    res[ch] = ('f', t, cl)
        descendre(self.racine, '/')
        return res

    def contenu(self, chemin):
        """Les octets du fichier `chemin` (« /A/X.C »), lus par les chaînes de clusters ; None s'il n'existe pas."""
        t = self.arbre().get(chemin.upper())
        if not t or t[0] != 'f':
            return None
        taille, cl = t[1], t[2]
        if taille == 0:
            return b''
        try:
            return b''.join(self.octets_cluster(c) for c in self.chaine(cl))[:taille]
        except ValueError:
            return None

    def libres(self):
        return sum(1 for c in range(2, self.nclusters + 2) if self.fat(c) == 0)

    def entree_brute(self, chemin):
        """L'entrée de 32 octets du fichier ou dossier `chemin` (octets), ou None."""
        chemin = chemin.upper().rstrip('/')
        parent, _, nom = chemin.rpartition('/')
        a = self.arbre()
        p = a.get(parent or '/')
        if not p or p[0] != 'd':
            return None
        try:
            for n, at, cl, t, brut in self.entrees(p[1]):
                if n[0] != 0xE5 and at != 0x0F and not at & 0x08 and nom83(n) == nom:
                    return brut
        except ValueError:
            pass
        return None


def nom83(n11):
    """Le nom 8.3 « BASE.EXT » d'un nom de 11 octets d'entrée de dossier."""
    b = n11[:8].decode('latin-1').rstrip(' ')
    e = n11[8:11].decode('latin-1').rstrip(' ')
    return b + ('.' + e if e else '')


def verifier_points(img):
    """« . » et « .. » JUSTES dans chaque dossier (§6.4 : « . » = lui-même, « .. » = le parent, 0 si le parent est la racine) : la liste des fautes (vide : tout est juste)."""
    fautes = []
    arbre = img.arbre()
    for ch, v in arbre.items():
        if v[0] != 'd' or ch == '/':
            continue
        parent = ch.rsplit('/', 1)[0] or '/'
        cp = arbre[parent][1]
        try:
            e = img.entrees(v[1])
        except ValueError as ex:
            fautes.append('%s : %s' % (ch, ex))
            continue
        if len(e) < 2:
            fautes.append('%s : moins de deux entrées' % ch)
            continue
        (n0, a0, c0, t0, _), (n1, a1, c1, t1, _) = e[0], e[1]
        if n0 != b'.          ' or not a0 & ATTR_DOSSIER or c0 != v[1]:
            fautes.append('%s : « . » faux : nom %r attr %#x cluster %d (attendu %d)' % (ch, n0, a0, c0, v[1]))
        if n1 != b'..         ' or not a1 & ATTR_DOSSIER or c1 != (0 if parent == '/' else cp):
            fautes.append('%s : « .. » faux : nom %r attr %#x cluster %d (attendu %d)' % (ch, n1, a1, c1, 0 if parent == '/' else cp))
        if t0 or t1:
            fautes.append('%s : « . » ou « .. » avec une taille (%d, %d)' % (ch, t0, t1))
    return fautes


def verifier_chaines(img):
    """Les chaînes de clusters : pas de boucle, pas de croisement (un cluster dans deux fichiers), taille d'un fichier = longueur de sa chaîne (au cluster près), les deux FAT égales,
    PAS DE CLUSTER PERDU (alloué dans la FAT mais atteint par aucun dossier ni fichier). Rend la liste des fautes."""
    fautes = []
    if img.nfat > 1 and img._fat[0] != img._fat[1]:
        fautes.append('FAT 1 et FAT 2 diffèrent')
    pris = {}                                                  # cluster -> chemin qui le possède

    def poser(ch, c0):
        try:
            cs = img.chaine(c0)
        except ValueError as ex:
            fautes.append('%s : %s' % (ch, ex))
            return []
        for c in cs:
            if c in pris:
                fautes.append('croisement : le cluster %d est à %s et à %s' % (c, pris[c], ch))
            pris[c] = ch
        return cs
    poser('/', img.racine)
    arbre = img.arbre()
    fautes += img.erreurs
    for ch, v in arbre.items():
        if ch == '/':
            continue
        if v[0] == 'd':
            poser(ch, v[1])
        else:
            if v[1] == 0:
                if v[2] != 0:
                    fautes.append('%s : fichier vide avec le cluster %d' % (ch, v[2]))
                continue
            cs = poser(ch, v[2])
            attendu = -(-v[1] // img.cl)
            if cs and len(cs) != attendu:
                fautes.append('%s : %d octets, chaîne de %d clusters (attendu %d)' % (ch, v[1], len(cs), attendu))
    perdus = [c for c in range(2, img.nclusters + 2) if img.fat(c) != 0 and c not in pris]
    if perdus:
        fautes.append('%d cluster(s) PERDU(S) (alloués, atteints par aucun dossier) : %s' % (len(perdus), perdus[:8]))
    return fautes


def verifier(img_chemin):
    """Tout : (fautes de mon lecteur, code et texte de fsck.fat -n). Vide et 0 : la carte est saine."""
    img = Image(img_chemin)
    f = verifier_points(img) + verifier_chaines(img)
    rc, txt = SD8.fsck(img_chemin)
    return f, rc, txt


# ====================================================================================================== les chemins (§6.2)
def piece_valide(p):
    """Un morceau de chemin : « . », « .. » ou un nom 8.3 (base de 8 caractères au plus, extension de 3 au plus, rien d'interdit)."""
    if p in ('.', '..'):
        return True
    if not p or any(c in INTERDITS or ord(c) < 32 or c == ' ' for c in p):
        return False
    base, _, ext = p.partition('.')
    if '.' in ext:
        return False
    return 0 < len(base) <= 8 and len(ext) <= 3


def normaliser(chemin, cwd='/'):
    """§6.2 : (0, chemin propre) ou (−6, None). Propre : « / » ou « /A/B », en majuscules, sans « . » ni « .. ». « .. » à la racine reste à la racine ; « // » compte pour un ;
    63 caractères au plus ; 8 niveaux au plus (comptés sur les morceaux écrits, « . » et « .. » compris : une lecture stricte). Le chemin vide est le dossier courant."""
    if len(chemin) > 63:
        return -6, None
    pieces = [p for p in chemin.split('/') if p != '']
    if len(pieces) > 8:
        return -6, None
    if not all(piece_valide(p) for p in pieces):
        return -6, None
    pile = [] if chemin.startswith('/') else [p for p in cwd.split('/') if p]
    for p in pieces:
        if p == '.':
            continue
        if p == '..':
            if pile:
                pile.pop()
            continue
        pile.append(p.upper())
    return 0, '/' + '/'.join(pile)


def invite(cwd):
    """L'invite du Terminal (T3), sans l'espace de fin (l'OCR ne la voit pas) : « irchystem> » à la racine, « irchystem /A/B> » ailleurs."""
    return 'irchystem>' if cwd == '/' else 'irchystem %s>' % cwd


def longueur_ligne_permise(cwd):
    """§3.1 : au plus 72 − longueur de l'invite (avec son espace de fin) caractères, et 60 au plus."""
    return min(60, 72 - (len(invite(cwd)) + 1))


# ====================================================================================================== un système de fichiers en mémoire (codes du §2.4)
class ModeleFS:
    """Un arbre {NOM: dict (dossier) | int (taille d'un fichier)} et les codes du §2.4. Les cas où le contrat laisse le choix entre deux codes rendent un ENSEMBLE de codes permis ;
    `occupes` : les chemins qui sont le dossier courant d'un programme qui tourne (§6.3 : rmdir les refuse, ainsi que ceux qui les contiennent)."""
    def __init__(self):
        self.racine = {}
        self.occupes = set()

    # ---- navigation
    def noeud(self, chemin):
        """Le nœud de `chemin` propre (« /A/B ») ou None ; ValueError('fichier') si un fichier barre la route."""
        n = self.racine
        for p in [x for x in chemin.split('/') if x]:
            if not isinstance(n, dict):
                raise ValueError('fichier')
            if p not in n:
                return None
            n = n[p]
        return n

    def _cible(self, chemin, cwd):
        """(code, parent propre, nom, nœud) : code != 0 si le chemin est invalide ou si un parent manque ; nom = le dernier morceau ; nœud = ce qui existe (ou None)."""
        c, prop = normaliser(chemin, cwd)
        if c:
            return {-6}, None, None, None
        if prop == '/':
            return 0, None, '', self.racine
        parent, _, nom = prop.rpartition('/')
        parent = parent or '/'
        try:
            p = self.noeud(parent)
        except ValueError:
            return {-3, -1}, None, None, None
        if p is None:
            return {-1}, None, None, None
        if not isinstance(p, dict):
            return {-3, -1}, None, None, None
        return 0, parent, nom, p.get(nom)

    def ambigu(self, chemin, cwd='/'):
        """Vrai si le chemin PASSE PAR un fichier ou par un dossier qui n'existe pas avant un « .. » qui l'annule (« X.TXT/.. », « ABSENT/../A ») : le contrat (§6.2) ne dit pas si « .. » annule
        ce morceau (lecture par le texte) ou si le noyau résout morceau par morceau (−1 ou −3) : le banc n'envoie pas ces chemins au hasard, il les note."""
        c, prop = normaliser(chemin, cwd)
        if c:
            return False
        pieces = [x for x in chemin.split('/') if x != '']
        pile = [x for x in cwd.split('/') if x] if not chemin.startswith('/') else []
        mauvais = False
        for i, x in enumerate(pieces):
            if x == '.':
                continue
            if x == '..':
                if mauvais:
                    return True
                if pile:
                    pile.pop()
                continue
            pile.append(x.upper())
            if i < len(pieces) - 1 and not mauvais:
                try:
                    n = self.noeud('/' + '/'.join(pile))
                except ValueError:
                    n = None
                if n is None or not isinstance(n, dict):
                    mauvais = True
        return False

    def existe(self, chemin, cwd='/'):
        c, parent, nom, n = self._cible(chemin, cwd)
        return n is not None if c == 0 else None

    # ---- les opérations : (codes permis, action à faire si le code vaut 0)
    def cd(self, chemin, cwd='/'):
        c, parent, nom, n = self._cible(chemin, cwd)
        if c:
            return c, None
        if n is None:
            return {-1}, None
        if not isinstance(n, dict):
            return {-3}, None
        return {0}, normaliser(chemin, cwd)[1]

    def mkdir(self, chemin, cwd='/'):
        c, parent, nom, n = self._cible(chemin, cwd)
        if c:
            return c
        if nom == '':
            return {-4, -10}
        if n is not None:
            return {-4}
        self.noeud(parent)[nom] = {}
        return {0}

    def rmdir(self, chemin, cwd='/'):
        c, parent, nom, n = self._cible(chemin, cwd)
        if c:
            return c
        if nom == '':
            return {-10}
        if n is None:
            return {-1}
        if not isinstance(n, dict):
            return {-3}
        prop = normaliser(chemin, cwd)[1]
        occupe = any(o == prop or o.startswith(prop + '/') for o in self.occupes)
        if n and occupe:
            return {-5, -9}
        if n:
            return {-5}
        if occupe:
            return {-9}
        del self.noeud(parent)[nom]
        return {0}

    def creer(self, chemin, taille, cwd='/'):
        """Créer (ou remplacer) un fichier : 0, ou −1 (dossier parent absent), −2 (c'est un dossier), −6."""
        c, parent, nom, n = self._cible(chemin, cwd)
        if c:
            return {-6} if c == {-6} else {-1, -3, -8}
        if nom == '' or isinstance(n, dict):
            return {-2, -8}
        self.noeud(parent)[nom] = taille
        return {0}

    def supprimer(self, chemin, cwd='/'):
        c, parent, nom, n = self._cible(chemin, cwd)
        if c:
            return c
        if n is None:
            return {-1}
        if isinstance(n, dict):
            return {-2}
        del self.noeud(parent)[nom]
        return {0}

    def renommer(self, de, vers, cwd='/'):
        """§2.4 : « si vers est un dossier qui existe, de va dedans sous son nom. Si vers existe et est un fichier : −4. Le dossier de vers doit exister. » ;
        un dossier dans lui-même : −10 ; « / » : −10 ; renommer(f, f) : 0 pour un fichier, −10 pour un dossier (§12)."""
        c1, p1, n1, x1 = self._cible(de, cwd)
        if c1:
            return c1
        if n1 == '':
            return {-10}
        if x1 is None:
            return {-1}
        c2, p2, n2, x2 = self._cible(vers, cwd)
        if c2:
            return c2
        pde, pvers = normaliser(de, cwd)[1], normaliser(vers, cwd)[1]
        if isinstance(x1, dict) and (pvers == pde or pvers.startswith(pde + '/')):
            return {-10}
        if n2 == '':
            dest_parent, dest_nom, existant = self.racine, n1, self.racine.get(n1)
            dest_chemin = '/' + n1
        elif isinstance(x2, dict):
            dest_parent, dest_nom, existant = x2, n1, x2.get(n1)
            dest_chemin = pvers + '/' + n1
        else:
            dest_parent, dest_nom, existant = self.noeud(p2), n2, x2
            dest_chemin = pvers
        if dest_chemin == pde:
            return {-10, -4} if isinstance(x1, dict) else {0, -4}
        if existant is not None:
            return {-4}
        if isinstance(x1, dict) and (dest_chemin == pde or dest_chemin.startswith(pde + '/')):
            return {-10}
        del self.noeud(p1)[n1]
        dest_parent[dest_nom] = x1
        return {0}

    # ---- vues
    def liste(self, chemin='/'):
        """[(NOM, est_dossier, taille)] sans ordre fixe, du dossier `chemin`."""
        n = self.noeud(chemin)
        return [(k, isinstance(v, dict), 0 if isinstance(v, dict) else v) for k, v in n.items()]

    def plat(self):
        """{chemin: 'd' | taille} de tout l'arbre (sans « / »)."""
        out = {}

        def f(n, pref):
            for k, v in n.items():
                ch = pref + '/' + k
                if isinstance(v, dict):
                    out[ch] = 'd'
                    f(v, ch)
                else:
                    out[ch] = v
        f(self.racine, '')
        return out


def plat_image(img):
    """Comme ModeleFS.plat(), lu dans une Image : {chemin: 'd' | taille}."""
    return {ch: ('d' if v[0] == 'd' else v[1]) for ch, v in img.arbre().items() if ch != '/'}


NOMS_ALEA = ['A', 'B', 'C', 'D', 'E', 'X.TXT', 'Y.TXT', 'Z.C']


def suite_alea(graine, n, profondeur=3):
    """n opérations au hasard sur de petits noms (beaucoup de collisions) : [(op, args)] ; op : mkdir, rmdir, mv, cd, creer, rm. Les chemins sont absolus, ou relatifs (selon le « cd » en cours)."""
    r = random.Random(graine)

    def chemin():
        k = r.choices(range(1, profondeur + 1), [50, 35, 15][:profondeur])[0]
        p = '/'.join(r.choice(NOMS_ALEA) for _ in range(k))
        if r.random() < 0.15:
            p = p + '/..'
        elif r.random() < 0.1:
            p = '../' + p
        return ('/' + p) if r.random() < 0.7 else p
    out = []
    for _ in range(n):
        op = r.choices(['mkdir', 'rmdir', 'mv', 'cd', 'creer', 'rm'], [30, 15, 15, 10, 20, 10])[0]
        if op == 'mv':
            out.append((op, (chemin(), chemin())))
        elif op == 'creer':
            out.append((op, (chemin(), r.choice([1, 5, 700, 4100, 9000]))))
        else:
            out.append((op, (chemin(),)))
    return out


def appliquer_mtools(img, op, args, cwd):
    """Rejoue une opération du modèle sur une image avec mtools (l'oracle des tests unitaires : le modèle et mtools doivent donner le même arbre). Rend True si mtools l'a faite."""
    def mt(*a):
        r = SD8._run(list(a))
        return r.returncode == 0
    p = [normaliser(x, cwd)[1] if isinstance(x, str) else x for x in args]
    if op == 'mkdir':
        return mt('mmd', '-i', img, '::' + p[0])
    if op == 'rmdir':
        return mt('mrd', '-i', img, '::' + p[0])
    if op == 'rm':
        return mt('mdel', '-i', img, '::' + p[0])
    if op == 'creer':
        import tempfile
        v = Image(img).arbre().get(p[0])
        if v and v[0] == 'd':                                  # mcopy copierait DANS le dossier : ce n'est pas « créer le fichier »
            return False
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(SD8.donnees_motif(args[1]))
            nom = fh.name
        try:
            return mt('mcopy', '-D', 'o', '-i', img, nom, '::' + p[0])
        finally:
            os.remove(nom)
    if op == 'mv':
        return mt('mmove', '-i', img, '::' + p[0], '::' + p[1])
    raise ValueError(op)


# ====================================================================================================== une carte presque pleine (T22)
def presque_pleine(chemin, entrees, libres, spc=1, size_mb=8, nom_remplissage='PLEIN.BIN'):
    """Fabrique `chemin` (sdcard8.creer) avec `entrees`, puis un fichier `nom_remplissage` tel qu'il reste EXACTEMENT `libres` clusters libres (d'après la FAT lue en Python).
    Rend le nombre de clusters libres final (== libres, sinon RuntimeError)."""
    SD8.creer(chemin, entrees, spc=spc, size_mb=size_mb)
    return remplir_jusqu_a(chemin, libres, nom_remplissage)


def remplir_jusqu_a(chemin, libres, nom_remplissage='PLEIN.BIN'):
    """Sur une image qui existe : un fichier `nom_remplissage` (mcopy) tel qu'il reste EXACTEMENT `libres` clusters libres."""
    img = Image(chemin)
    cl = img.cl
    reste = img.libres()
    if reste < libres:
        raise RuntimeError('la carte n\'a que %d clusters libres avant remplissage (%d demandés)' % (reste, libres))
    a_remplir = reste - libres
    if a_remplir:
        tmp = chemin + '.plein'
        with open(tmp, 'wb') as fh:
            fh.write(b'\x01' * (a_remplir * cl - (cl // 2 if cl > 1 else 0)))
        try:
            SD8._mt('mcopy', '-i', chemin, tmp, '::' + nom_remplissage)
        finally:
            os.remove(tmp)
    final = Image(chemin).libres()
    if final != libres:
        raise RuntimeError('clusters libres : %d, voulus : %d' % (final, libres))
    return final


def remplir_octets(n, graine=7):
    """n octets reproductibles pour le CONTENU des fichiers du banc : lettres et fins de ligne (lisibles par cat, sans octet 13 ni 0)."""
    r = random.Random(graine)
    out = bytearray()
    while len(out) < n:
        ligne = ''.join(r.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(r.randint(8, 40)))
        out += ligne.encode() + b'\n'
    return bytes(out[:n - 1]) + b'\n' if n else b''


# ====================================================================================================== les écrans
MESSAGES = {-1: 'fichier introuvable', -2: "c'est un dossier", -3: "ce n'est pas un dossier", -4: 'existe déjà', -5: 'dossier pas vide', -6: 'nom invalide',
            -7: 'carte pleine', -8: 'erreur de la carte SD', -9: 'occupé', -10: 'impossible', -11: 'pas encore'}


def message(nom, code, dossier=False):
    """§2.4 : « NOM : message » ; −1 dit « dossier introuvable » quand c'est un dossier qu'on cherchait."""
    m = MESSAGES[code]
    if code == -1 and dossier:
        m = 'dossier introuvable'
    return '%s : %s' % (nom, m)
