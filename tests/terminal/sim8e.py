#!/usr/bin/env python3
"""sim8e.py : un éditeur SIMULÉ en Python, pour essayer les scénarios de scenarios8e.py (S87a à S87m) sans émulateur ni EDIT.IRX : « scenarios8e.py --sim ».
Il joue le rôle de l'éditeur ET de la carte (un dictionnaire de fichiers) ; l'écran qu'il « affiche » est dessiné avec le moteur du modèle de la carte (modeles8e.zone_editeur)
et relu par le même OCR que l'écran de l'émulateur. Il n'essaie donc PAS le contrat (il est écrit d'après la même lecture que modeles8e.py) : il attrape les fautes de script (une touche
de trop, une attente qui ne finit pas, un modèle qui ne suit pas les touches). Il ne sait ni compiler (F5, F6) ni lire la mémoire de l'émulateur : S87l, S87l2, S87n, S87o ne s'y essaient pas.
Une seule lecture du contrat est jouée (celle de modeles8e.Ed) : colonne en base 1, ← passe à la ligne d'avant, ↑ ↓ ne gardent pas la colonne, Ctrl+K qui ne suit pas remplace,
le curseur reste sur la ligne d'origine après un collage, la recherche place le curseur au début du mot, Ctrl+G au début de la ligne."""
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import modeles8e as M       # noqa: E402

QUESTION = 'Enregistrer ? o / n / \xc9chap'
VARIANTES = set(os.environ.get('SIM8E_VARIANTES', '').split(','))      # base0 nowrap sticky fin_motif colle_haut k_ajoute : d'autres lectures du contrat


class Stub:
    """Un faux banc : le temps ne passe pas."""
    def images(self, n=1):
        pass

    def carte_finale(self):
        return None

    def clic(self, *a, **k):
        pass

    def ecran565(self):
        raise RuntimeError('pas d\'écran en simulation')


class Fenetre:
    def __init__(self, nom, texte, zone, existe, plein):
        self.nom, self.zone = nom, zone
        self.fin = False
        self.msg = ''
        self.invite = None             # 'f' (chercher), 'g' (aller à), 'q' (Enregistrer ?) ou None
        self.saisie = ''
        self.top = 0
        self.dernier_motif = None
        self.refus = None              # message d'un fichier refusé : la première touche ferme
        self.clip_de_suite = False
        L = M.lire_fichier(texte) if texte is not None else []
        if nom == '':
            self.refus = 'il manque le nom du fichier'
            self.m = M.Ed('', [])
        elif texte is not None and M.trop_grand(texte):
            self.refus = 'trop grand : ligne %d' % M.trop_grand(texte)
            self.m = M.Ed(nom, [])
        else:
            self.m = M.Ed(nom, L)
            self.m.enroule = 'nowrap' not in VARIANTES
            self.m.collant = 'sticky' in VARIANTES
            self.m.remplace = 'k_ajoute' not in VARIANTES
            if not existe:
                self.msg = 'nouveau fichier'

    def vue(self):
        m = self.m
        if m.l < self.top:
            self.top = m.l
        if m.l >= self.top + M.LIGNES:
            self.top = m.l - M.LIGNES + 1
        return self.top

    def titre(self):
        return self.nom + (' *' if self.m.modif else '')


class Sim:
    """Mixin : à mettre devant EssaiE (SimE dans scenarios8e.py)."""
    sim = True

    def sim_init(self, fichiers):
        self.fs = {}
        for f in fichiers:
            if f[0] == 'f':
                self.fs[f[1].upper()] = f[2]
        self.fenetres = []
        self.saisie_t = ''
        self.banc = Stub()
        self.p = (1270, 712)
        self.pleine = False
        self._ferme = False
        self.libre_octets = 10 ** 7

    # ---- la carte
    def fichier(self, nom):
        return self.fs.get(nom.upper())

    def liste(self, dossier=''):
        return [(n, False, len(d)) for n, d in self.fs.items()]

    def noms(self, dossier=''):
        return [n for n in self.fs]

    def libre(self):
        return self.libre_octets - sum(len(d) for d in self.fs.values())

    def carte_finale_ok(self, titre):
        return None

    def bloc_fsck(self, titre):
        return None

    # ---- le Terminal
    def boot_t(self, attente=60):
        return True

    def activer_terminal(self):
        pass

    def attendre_invite(self, max_images=300, cmd=None):
        class R:
            ok, lignes = True, []
        return R()

    def lt(self):
        return [], None, []

    def taper_t(self, texte):
        self.saisie_t += texte

    def entree_t(self):
        t, self.saisie_t = self.saisie_t, ''
        mots = t.split()
        if mots and mots[0] == 'edit':
            self.sim_edit(mots[1].upper() if len(mots) > 1 else '')

    def sim_edit(self, nom):
        z = (100 + 24 * len(self.fenetres), 100 + 24 * len(self.fenetres))
        texte = self.fs.get(nom) if nom else None
        w = Fenetre(nom, texte, z, nom in self.fs, self.pleine)
        self.fenetres.append(w)

    def ouvrir(self, arg, modele=None, attente=900, nom=None, auto=True):
        self.zone = None
        self.sim_edit(arg.upper() if arg else '')
        self.zone = self.fenetres[-1].zone
        self.m = modele
        return True

    def attendre_fenetre(self, presente=True, max_images=900):
        return (len([w for w in self.fenetres if not w.fin]) > 0) == presente

    def fermee(self, max_images=200):
        """Vrai si la dernière touche (ou sim_fermer) a fermé une fenêtre."""
        ok = self._ferme
        self._ferme = False
        return ok

    def retour_terminal(self, titre=None):
        class R:
            ok, lignes = True, []
        if titre:
            self.ok(titre, True)
        return R()

    def activer_zone(self, z, autres=()):
        for w in self.fenetres:
            if w.zone == z:
                self.fenetres.remove(w)
                self.fenetres.append(w)
                break
        self.zone = z
        return True

    def place_de(self, nom):
        return [i for i, w in enumerate(self.fenetres) if not w.fin] if nom.upper() == 'EDIT.IRX' else []

    def n_programmes(self):
        return [(i, 'EDIT.IRX', []) for i, w in enumerate(self.fenetres)]

    def sim_fermer(self):
        w = self.fenetres[-1]
        self.sim_quitter(w)
        return True

    # ---- les touches
    def cle(self, nom, ctrl=False, attente=2):
        w = self.fenetres[-1] if self.fenetres else None
        if w is None or w.fin:
            return
        self.sim_touche(w, nom, ctrl)
        self.sim_fermer_si_fini()

    def sim_fermer_si_fini(self):
        for w in list(self.fenetres):
            if w.fin:
                self.fenetres.remove(w)
                self._ferme = True
        self.zone = self.fenetres[-1].zone if self.fenetres else None

    def sim_quitter(self, w):
        if w.m.modif:
            w.invite, w.msg = 'q', QUESTION
        else:
            w.fin = True
            self.sim_fermer_si_fini()

    def sim_enregistrer(self, w):
        m = w.m
        taille = len(m.octets())
        anc = len(self.fs.get(w.nom, b''))
        if self.pleine and taille > anc + 1024:
            w.msg = 'erreur : carte pleine'
            return
        self.fs[w.nom] = m.octets()
        m.modif = False
        w.msg = 'enregistr\xe9 : %d lignes' % m.n

    def sim_touche(self, w, nom, ctrl):
        m = w.m
        if w.refus:
            w.fin = True
            return
        if w.invite == 'q':
            if nom == 'o':
                self.sim_enregistrer(w)
                if not m.modif:
                    w.fin = True
                w.invite = None
            elif nom == 'n':
                w.fin = True
            elif nom == 'ECHAP':
                w.invite, w.msg = None, ''
            return
        if w.invite in ('f', 'g'):
            if nom == 'ENTREE':
                t, k, w.invite, w.saisie = w.saisie, w.invite, None, ''
                w.msg = ''
                if k == 'f':
                    self.sim_chercher(w, t)
                elif t.isdigit():
                    m.aller(int(t))
                w.clip_de_suite = False
            elif nom == 'ECHAP':
                w.invite, w.saisie, w.msg = None, '', ''
            elif len(nom) == 1:
                w.saisie += nom
            return
        w.msg = '' if not w.msg.startswith('enregistr') else w.msg
        if ctrl:
            if nom == 's':
                self.sim_enregistrer(w)
            elif nom == 'q':
                self.sim_quitter(w)
            elif nom == 'f':
                w.invite, w.saisie = 'f', ''
            elif nom == 'g':
                w.invite, w.saisie = 'g', ''
            elif nom == 'k':
                m.ctrl_k()
            elif nom == 'c':
                m.ctrl_c()
            elif nom == 'v':
                k = len(m.clip)
                m.ctrl_v()
                if 'colle_haut' in VARIANTES and k:
                    m.l -= k
                    m.maj()
            elif nom == 'DEBUT':
                m.ctrl_debut()
            elif nom == 'FIN':
                m.ctrl_fin()
            return
        if nom == 'F2':
            self.sim_enregistrer(w)
        elif nom == 'F10':
            self.sim_quitter(w)
        elif nom == 'F3':
            if w.dernier_motif:
                self.sim_chercher(w, w.dernier_motif)
        elif nom in ('F5', 'F6'):
            w.msg = 'pas dans la simulation'
        elif nom == 'GAUCHE':
            m.gauche()
        elif nom == 'DROITE':
            m.droite()
        elif nom == 'HAUT':
            m.haut()
        elif nom == 'BAS':
            m.bas()
        elif nom == 'DEBUT':
            m.debut()
        elif nom == 'FIN':
            m.fin()
        elif nom == 'PGHAUT':
            m.pghaut()
        elif nom == 'PGBAS':
            m.pgbas()
        elif nom == 'ENTREE':
            m.entree()
        elif nom == 'TAB':
            m.tab()
        elif nom == 'RETOUR':
            m.retour()
        elif nom == 'SUPPR':
            m.suppr()
        elif nom == 'ECHAP':
            pass
        elif len(nom) == 1:
            m.taper(nom)

    def sim_chercher(self, w, t):
        w.dernier_motif = t
        r = w.m.chercher_apres(t) if t else None
        if r:
            w.m.poser(r[0], r[1] + (len(t) if 'fin_motif' in VARIANTES else 0))
        else:
            w.msg = 'introuvable'

    # ---- la souris
    def clic(self, x, y, b=1):
        w = self.fenetres[-1] if self.fenetres else None
        if w is None:
            return
        zx, zy = w.zone
        c, l = (x - zx - M.X0) // 8, (y - zy - M.Y0) // 16
        if 0 <= l < M.LIGNES and 0 <= c < M.COLS:
            top = w.vue()
            L = min(w.m.n - 1, top + l)
            hs = w.m.hs
            w.m.poser(L, min(hs + c, len(w.m.lignes[L])))

    def vers(self, x, y, b=0, pas=1):
        self.p = (x, y)

    # ---- l'écran
    def lire(self):
        if not self.fenetres:
            return None
        w = self.fenetres[-1]
        z = w.zone
        self.zone = z
        m = w.m
        if w.refus:
            gauche, droite, cur = '', w.refus, None
            lignes = []
        else:
            top = w.vue()
            lignes = m.rangees(top, m.hs)
            gauche = m.etat_gauche(0 if 'base0' in VARIANTES else 1)
            droite = w.msg
            if w.invite in ('f', 'g'):
                droite = ('Chercher : ' if w.invite == 'f' else 'Aller \xe0 la ligne : ') + w.saisie
            cur = (m.l - top, m.c - m.hs)
        zone = M.zone_editeur(lignes, cur, gauche, droite, x_droite=None)
        o = M.lire_zone(zone)
        if w.refus:
            o['etat'] = dict(nom=None, ligne=None, total=None, col=None, msg=w.refus, brut=w.refus, anom=0)
        o['zone'], o['ecran'], o['img'] = zone, None, z
        return o

    def titre_fenetre(self, z=None, gras=True):
        w = self.fenetres[-1] if self.fenetres else None
        if w is None or self.m is None:
            return None
        exp = self.m.nom + (' *' if self.m.modif else '')
        return exp if w.titre().upper() == exp.upper() else None
