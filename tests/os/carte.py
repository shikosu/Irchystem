#!/usr/bin/env python3
"""carte.py : quelle carte graphique émulent les bancs (contrat 05 v0.8 §10.1 et §12 point 5).

La variable IM1_CARTE choisit la carte des bancs qui ne demandent pas eux-mêmes une étape :
    10    (défaut) étape 10 : avec LINE_V                      carte() = 1
    9     étape 9 : sans LINE_V                                carte() = 0
    v2    carte v2 (rapport 18 d'IM-1-gfx), sans LINE_V        carte() = 2    GfxCardRapide(etape=12, ligne_v=False)
    v2lv  carte v2 avec LINE_V reporté                         carte() = 3    GfxCardRapide(etape=12, ligne_v=True)
Un banc qui choisit déjà son étape (étape 9 de tests/noyau/scenarios.py, de scenarios3d.py, de mesures3d.py...) la GARDE : `spec(9)` est toujours l'étape 9.
Les outils (im1rapide, gfx_card, gfx_model, fat_img...) sont pris dans IM1_DIR/outils si IM1_DIR est donnée (même disposition que build/im1k), sinon dans
/Users/shikosu/Documents/IM-1-irchystem. Pour v2 et v2lv, IM1_DIR doit désigner des outils qui connaissent la v2 : sinon `verifier()` le dit et les bancs s'arrêtent
(CarteIndisponible), au lieu d'échouer au hasard."""
import inspect
import os
import sys

IM1_DEFAUT = '/Users/shikosu/Documents/IM-1-irchystem'
NOMS = ('10', '9', 'v2', 'v2lv')


class CarteIndisponible(RuntimeError):
    pass


def dossier_im1():
    d = os.environ.get('IM1_DIR')
    return os.path.abspath(os.path.expanduser(d)) if d else IM1_DEFAUT


def dossier_outils():
    return os.path.join(dossier_im1(), 'outils')


class Carte:
    def __init__(self, nom):
        self.nom = nom
        self.etape = {'10': 10, '9': 9, 'v2': 12, 'v2lv': 12}[nom]
        self.ligne_v = nom in ('10', 'v2lv')
        self.v2 = nom in ('v2', 'v2lv')
        self.code = {'9': 0, '10': 1, 'v2': 2, 'v2lv': 3}[nom]         # ce que carte() doit rendre (contrat 05 §10.1)

    def __repr__(self):
        return 'carte %s (carte() = %d)' % (self.nom, self.code)


def choix():
    v = os.environ.get('IM1_CARTE', '10').strip().lower()
    if v not in NOMS:
        raise CarteIndisponible('IM1_CARTE = %r : valeurs permises : %s' % (v, ', '.join(NOMS)))
    return v


def spec(etape=None):
    """La carte à émuler : `etape` None = celle de IM1_CARTE ; 9 ou 10 = ce que le banc exige ; une Carte = elle-même."""
    if isinstance(etape, Carte):
        return etape
    if etape is None:
        return Carte(choix())
    if etape in (9, 10):
        return Carte(str(etape))
    if etape == 12:                                  # (ancien nom interne de la v2 : GfxCardRapide(etape=12))
        return Carte('v2')
    raise CarteIndisponible('étape %r : seules 9 et 10 se demandent explicitement (v2 par IM1_CARTE)' % (etape,))


def verifier(im1=None):
    """Rien à faire pour 9 et 10. Pour v2 et v2lv : les outils (IM1_DIR, ou `im1` si le banc a son propre défaut) doivent connaître la v2 : GfxCardRapide(etape=12,
    ligne_v=...) doit pouvoir se construire ; sinon CarteIndisponible avec un message qui dit quoi faire."""
    c = Carte(choix())
    if not c.v2:
        return c
    outils = os.path.join(im1, 'outils') if im1 else dossier_outils()
    if outils not in sys.path:
        sys.path.insert(0, outils)
    try:
        import gfx_card
        import im1rapide
    except ImportError as ex:
        raise CarteIndisponible('IM1_CARTE=%s : outils introuvables dans %s (%s). Fais pointer IM1_DIR vers un dossier d\'outils v2 (même disposition que '
                                'build/im1k : IM1_DIR/outils/gfx_card.py, im1rapide.py...).' % (c.nom, outils, ex))
    ou = os.path.dirname(os.path.abspath(im1rapide.__file__))
    if 'ligne_v' not in inspect.signature(im1rapide.GfxCardRapide.__init__).parameters and 'ligne_v' not in inspect.signature(gfx_card.GfxCard.__init__).parameters:
        raise CarteIndisponible('IM1_CARTE=%s : les outils chargés (%s) ne connaissent pas la carte v2 (GfxCardRapide n\'a pas de paramètre `ligne_v`). '
                                'Fais pointer IM1_DIR vers un dossier d\'outils v2 préparé par l\'agent du processeur (même disposition que build/im1k).'
                                % (c.nom, ou))
    try:
        im1rapide.GfxCardRapide(etape=12, ligne_v=c.ligne_v)
    except Exception as ex:                                                      # noqa: BLE001
        raise CarteIndisponible('IM1_CARTE=%s : GfxCardRapide(etape=12, ligne_v=%s) ne se construit pas avec les outils de %s : %s: %s'
                                % (c.nom, c.ligne_v, ou, type(ex).__name__, ex))
    return c


def fabriquer(classe, etape=None, **kw):
    """Une instance de GfxCardRapide (`classe`) pour la carte voulue."""
    c = spec(etape)
    if c.v2:
        verifier()
        return classe(etape=12, ligne_v=c.ligne_v, **kw)
    return classe(etape=c.etape, **kw)


def principal_verifie(im1=None):
    """Pour les main() des bancs : affiche la carte choisie ; rend True si on peut continuer, sinon écrit pourquoi et rend False."""
    try:
        c = verifier(im1)
    except CarteIndisponible as ex:
        print('CARTE INDISPONIBLE : %s' % ex)
        return False
    print('carte émulée par défaut : %s (IM1_CARTE=%s)' % (c, c.nom))
    return True


# ---- les commandes de la v2 pour le décodage du journal GFX_CMD ----
V2_LONGUEURS = {0x0A: 5, 0x0B: 1, 0x17: 4, 0x18: 7, 0x19: 2, 0x1C: 2}


def decoder(mots):
    """Le journal des mots écrits dans GFX_CMD (banc.gfx.cmd_log) -> [(décalage, code, p, [arguments])], avec les longueurs de la carte de l'étape 10 (0x1F = 2 mots)
    et celles de la v2 en plus (0x0A SET_TEXT 5, 0x0B GLYPH 1, ...)."""
    import gfx_model as G
    lon = dict(V2_LONGUEURS)
    lon.update(G.LONGUEURS_LV)
    out, i, n = [], 0, len(mots)
    while i < n:
        h = mots[i]
        code, p = h >> 8, h & 255
        k = lon.get(code)
        if k is None:
            i += 1
            continue
        if i + k > n:
            break
        out.append((i, code, p, [int(x) for x in mots[i + 1:i + k]]))
        i += k
    return out


def runs_texte(cmds):
    """Les chaînes de texte du journal décodé, deux écritures possibles :
      - ancien chemin : des BLIT de 8 x 16 qui se suivent, à x qui avance de 8, même y ; coût = 7 mots par caractère ;
      - v2 : un SET_TEXT (5 mots) suivi de ses GLYPH (1 mot chacun) ; coût = 5 + n.
    Rend des dicts : v2 (bool), x, y, n, mots, texte, papier_transparent (v2 seulement), encre, papier (v2 seulement), debut (décalage dans le journal)."""
    out, i, n = [], 0, len(cmds)
    while i < n:
        off, code, p, a = cmds[i]
        if code == 0x0A and len(a) == 4:                                   # SET_TEXT x, y, encre, papier
            j = i + 1
            ch = []
            while j < n and cmds[j][1] == 0x0B:
                ch.append(cmds[j][2])
                j += 1
            out.append(dict(v2=True, x=a[0], y=a[1], n=len(ch), mots=5 + len(ch), texte=bytes(ch).decode('latin-1'), papier_transparent=bool(p & 1),
                            encre=a[2], papier=a[3], debut=off))
            i = j
        elif code == 0x05 and len(a) == 6 and a[2] == 8 and a[3] == 16:   # BLIT 8 x 16 : un caractère de l'ancien chemin
            ch = [(a[1] // 16) * 16 + a[0] // 8]
            x, y, j = a[4], a[5], i + 1
            while j < n and cmds[j][1] == 0x05 and len(cmds[j][3]) == 6 and cmds[j][3][2:4] == [8, 16] and cmds[j][3][5] == y and cmds[j][3][4] == x + 8 * len(ch):
                b = cmds[j][3]
                ch.append((b[1] // 16) * 16 + b[0] // 8)
                j += 1
            out.append(dict(v2=False, x=x, y=y, n=len(ch), mots=7 * len(ch), texte=bytes(c & 255 for c in ch).decode('latin-1'), debut=off))
            i = j
        else:
            i += 1
    return out
