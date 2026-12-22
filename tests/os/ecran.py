#!/usr/bin/env python3
"""ecran.py : modèle INDÉPENDANT de l'écran attendu d'Irchystem (rapport 05 §1, §7), écrit d'après le contrat seul.

Les cadres sont ceux de fenetre() de maquettes/bureau.py (recopiée ici avec un paramètre `gras` : fenêtre active = titre en gras, les autres
simple) ; tout passe par de vraies commandes du modèle de la carte (gfx_model.Moteur), comme bureau.py. Le test `python3 ecran.py` compare ce
modèle à bureau.bureau() (même liste de fenêtres, toutes actives) pixel pour pixel.

Une fenêtre = dict(x, y, l, h, titre, ops, actif) ; ops = la suite des dessins du programme dans sa zone utile :
  ('effacer', c) ('rect', x, y, l, h, c) ('ligne', x0, y0, x1, y1, c) ('texte', x, y, s, encre, papier)  papier = 0xF81F (TRANSPARENT, contrat 05 v0.4) : transparent ; -1 = BLANC opaque
  ('copie', sx, sy, l, h, x, y)
"""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
sys.path.insert(0, os.path.join(IRCH, 'maquettes'))
import numpy as np                      # noqa: E402
import bureau as B                      # noqa: E402  (importe gfx_model d'IM-1, comme bureau.py)

gm = B.gm
# bureau.py a importé le gfx_model d'IM-1 (SANS LINE_V) : c'est celui du modèle d'écran. Le banc a besoin de celui d'IM-1-irchystem (la carte de
# l'étape 10) ; les deux portent le même nom : on range le premier pour que l'autre puisse s'importer ensuite sans le remplacer ici.
sys.modules.pop('gfx_model', None)
sys.path[:] = [p for p in sys.path if os.path.normpath(p) != os.path.normpath(os.path.join(B.IM1, 'outils'))]
FOND, GRIS, CLAIR, SOMBRE, NOIR, BLANC, CLE = B.FOND, B.GRIS, B.CLAIR, B.SOMBRE, B.NOIR, B.BLANC, B.CLE
BARRE, BORD = B.BARRE, B.BORD
CURSEUR = B.CURSEUR
LARGE, HAUT = 1280, 720


def taille_cadre(l, h):
    """(largeur, hauteur) du cadre d'une fenêtre de zone utile l x h (§7)."""
    return (l + 2 * BORD + 1) & ~1, h + BARRE + BORD


def contenu_ops(g, ops, l, h):
    """Le programme dessine ses ops dans la surface de la zone utile (largeur paire arrondie au-dessus) : rend la surface."""
    ci = g.surface((l + 1) & ~1, h)
    g.cible(ci)
    for op in ops:
        k = op[0]
        if k == 'effacer':
            g.rect(0, 0, l, h, op[1])
            if ci[1] != l:                                   # colonne de bourrage d'une largeur impaire : même couleur (indéterminé dans le contrat)
                g.rect(l, 0, ci[1] - l, h, op[1])
        elif k == 'rect':
            g.rect(*op[1:])
        elif k == 'ligne':
            g.ligne(*op[1:])
        elif k == 'texte':
            _, x, y, s, encre, papier = op
            g.cible(ci)
            g.texte(x, y, s, encre, None if (papier & 0xFFFF) == 0xF81F else papier & 0xFFFF)
        elif k == 'copie':
            g.copie(ci, *op[1:])
            g.cible(ci)
        else:
            raise ValueError(op)
    return ci


def cadre(g, l, h, titre, ci, gras):
    """Comme bureau.fenetre() : le cadre dans SA surface, titre en gras ou simple, zone utile `ci` copiée en (BORD, BARRE)."""
    W, H = taille_cadre(l, h)
    s = g.surface(W, H)
    g.cible(s)
    g.rect(0, 0, W, H, NOIR)
    g.rect(1, 1, W - 2, H - 2, GRIS)
    g.rect(1, 1, W - 2, 1, CLAIR)
    g.rect(1, 1, 1, H - 2, CLAIR)
    for x, y in ((1, 1), (W - 13, 1), (1, H - 13), (W - 13, H - 13)):
        g.rect(x, y, 12, 1, NOIR), g.rect(x, y + 11, 12, 1, NOIR)
        g.rect(x, y, 1, 12, NOIR), g.rect(x + 11, y, 1, 12, NOIR)
    g.rect(4, 4, W - 8, BARRE - 5, GRIS)
    g.rect(8, 5, 14, 13, SOMBRE), g.rect(8, 5, 13, 12, CLAIR), g.rect(9, 6, 12, 11, GRIS)
    for i in range(4):
        g.rect(11 + i, 9 + i, 8 - 2 * i, 1, SOMBRE)
    g.texte((W - 8 * len(titre)) // 2, 3, titre, NOIR, None, gras=gras)
    g.rect(BORD - 1, BARRE - 1, l + 2, h + 2, NOIR)
    g.copie(ci, 0, 0, ci[1], h, BORD, BARRE)
    return s


def copie_clip(g, s, x, y, large, haut, cle=None):
    """g.copie(s -> écran en x, y) découpée aux bords de l'écran (les fenêtres peuvent dépasser, §1 : 32 pixels de barre restent visibles)."""
    sw, sh = s[1], s[2]
    sx, sy = max(0, -x), max(0, -y)
    dx, dy = x + sx, y + sy
    w, h = min(sw - sx, large - dx), min(sh - sy, haut - dy)
    if w <= 0 or h <= 0:
        return
    if cle is None:
        g.copie(s, sx, sy, w, h, dx, dy)
    else:
        g.copie(s, sx, sy, w, h, dx, dy, cle=cle)


def image(fenetres, souris, large=LARGE, haut=HAUT, pointeur=True):
    """Écran attendu (tableau haut x large de mots RGB565) : fond, fenêtres du fond vers l'avant, pointeur. `souris` = (x, y) du coin haut gauche du sprite."""
    g = B.Carte()
    ecran = g.surface(large, haut)
    curs = g.surface(12, len(CURSEUR))
    for j, lg in enumerate(CURSEUR):
        for i, ch in enumerate(lg):
            g.mem[curs[0] + 12 * j + i] = {'X': BLANC, '.': NOIR, ' ': CLE}[ch]
    g.cmd(0x06, 0, CLE)
    surf = []
    for f in fenetres:
        ci = contenu_ops(g, f['ops'], f['l'], f['h'])
        surf.append(cadre(g, f['l'], f['h'], f['titre'], ci, bool(f.get('actif'))))
    g.cible(ecran)
    g.rect(0, 0, large, haut, FOND)
    for f, s in zip(fenetres, surf):
        copie_clip(g, s, f['x'], f['y'], large, haut)
    if pointeur:
        copie_clip(g, curs, souris[0], souris[1], large, haut, cle=1)
    return np.array(g.mem[:large * haut].reshape(haut, large))


def rgb(img):
    """RGB565 -> octets RGB (comme le fait la carte : R8 = {R5, R5[4:2]}…) pour comparer à gfx.screen()."""
    i = img.astype(np.uint32)
    r, v, b = i >> 11, (i >> 5) & 63, i & 31
    return ((r << 3 | r >> 2) << 16) | ((v << 2 | v >> 4) << 8) | (b << 3 | b >> 2)


def chercher_pointeur(img565):
    """Position du sprite du pointeur dans une image RGB565 (None si absent) : le coin haut gauche, d'après les pixels BLANC et NOIR du sprite."""
    pts = [(i, j, {'X': BLANC, '.': NOIR}[ch]) for j, lg in enumerate(CURSEUR) for i, ch in enumerate(lg) if ch in 'X.']
    H, W = img565.shape
    cand = np.argwhere(img565 == BLANC)
    trouves = []
    for y, x in cand:
        x0, y0 = x, y                       # le premier pixel du sprite (0,0) est 'X' = BLANC
        if x0 + 12 > W + 12 or y0 + len(CURSEUR) > H + 17:
            continue
        ok = True
        for i, j, c in pts:
            xx, yy = x0 + i, y0 + j
            if 0 <= xx < W and 0 <= yy < H:
                if img565[yy, xx] != c:
                    ok = False
                    break
        if ok:
            trouves.append((int(x0), int(y0)))
    return trouves


def trouver_gabarit(img565, gab, zone=None):
    """Toutes les positions (x, y) où le tableau `gab` apparaît exactement dans img565."""
    gh, gw = gab.shape
    H, W = img565.shape
    x0, y0, x1, y1 = zone or (0, 0, W, H)
    res = []
    prem = np.argwhere(img565[y0:y1 - gh + 1, x0:x1 - gw + 1] == gab[0, 0])
    for y, x in prem:
        y += y0
        x += x0
        if (img565[y:y + gh, x:x + gw] == gab).all():
            res.append((int(x), int(y)))
    return res


def trouver_texte(img565, s, hauteur=16, ignore=None, gras=False):
    """Positions (x, y) d'un texte de police 8 x 16 dans l'image : la zone de 8*len x 16 n'a que deux couleurs (ou une, si transparent sur un fond uni)
    et les pixels d'encre forment exactement les glyphes de s (encre = la couleur la moins fréquente de la zone). `ignore` : tableau booléen de même
    taille, vrai pour les pixels à ne pas regarder (le pointeur). `gras` : le texte en gras de gfx_model/bureau.py = le glyphe OU lui-même décalé de 1 pixel à droite
    (zone de 8*len + 1 pixels de large)."""
    police = gm.load_font(os.path.join(B.IM1, 'font_ref.hex'))
    n = len(s)
    mask = np.zeros((hauteur, 8 * n), dtype=bool)
    for k, ch in enumerate(s.encode('latin-1', 'replace')):
        for l in range(16):
            o = police[ch * 16 + l]
            for b in range(8):
                mask[l, 8 * k + b] = bool(o >> (7 - b) & 1)
    if gras:
        mask = np.concatenate([mask, np.zeros((hauteur, 1), dtype=bool)], axis=1)
        mask[:, 1:] |= mask[:, :-1].copy()
    lg = mask.shape[1]
    H, W = img565.shape
    res = []
    for y in range(0, H - hauteur + 1):
        for x in range(0, W - lg + 1):
            zone = img565[y:y + hauteur, x:x + lg]
            if ignore is not None:
                ig = ignore[y:y + hauteur, x:x + lg]
                vus = zone[~ig]
            else:
                ig, vus = None, zone
            cols = np.unique(vus)
            if len(cols) != 2:
                continue
            for encre in cols:
                eg = (zone == encre) == mask
                if (eg | ig).all() if ig is not None else eg.all():
                    res.append((x, y))
                    break
    return res


def _selftest():
    """Le modèle contre bureau.bureau() : mêmes fenêtres, toutes avec le titre en gras ; puis contre lui-même (active/inactive)."""
    places = [(8, 6, 200, 118), (742, 150, 520, 520), (30, 330, 700, 356), (16, 156, 170, 170), (226, 12, 600, 340)]
    g = B.Carte()
    contenus = [B.bureaux(places, 1280, 720), B.vague(28, 22), B.lune(18), B.horloge, B.terminal(B.LS)]
    titres = ['Bureaux', 'Vague', 'Lune', 'Horloge', 'Terminal']
    # 1. le cadre : notre cadre() (gras) = B.fenetre() pour chaque taille, zone utile identique
    ok = True
    for (x, y, l, h), c, t in zip(places, contenus, titres):
        g1 = B.Carte()
        s1, _ = B.fenetre(g1, l, h, t, c)
        g2 = B.Carte()
        ci = g2.surface((l + 1) & ~1, h)
        g2.cible(ci)
        c(g2, ci[1], h)
        s2 = cadre(g2, l, h, t, ci, True)
        a = g1.mem[s1[0]:s1[0] + s1[1] * s1[2]]
        b = g2.mem[s2[0]:s2[0] + s2[1] * s2[2]]
        if s1[1:] != s2[1:] or not (a == b).all():
            print('ECART cadre', t)
            ok = False
    print('OK    cadre() de bureau.py = cadre() du modèle (gras) pour 5 fenêtres' if ok else 'ECHEC cadre')
    # 2. le bureau complet : on réutilise bureau.bureau() avec son image PNG ? On reconstruit plutôt l'écran de bureau.bureau() ici
    g = B.Carte()
    ecran = g.surface(1280, 720)
    curs = g.surface(12, len(CURSEUR))
    for j, lg in enumerate(CURSEUR):
        for i, ch in enumerate(lg):
            g.mem[curs[0] + 12 * j + i] = {'X': BLANC, '.': NOIR, ' ': CLE}[ch]
    g.cmd(0x06, 0, CLE)
    fen = []
    for (x, y, l, h), c, t in zip(places, contenus, titres):
        s, _ = B.fenetre(g, l, h, t, c)
        fen.append((x, y, s))
    g.cible(ecran)
    g.rect(0, 0, 1280, 720, FOND)
    for x, y, s in fen:
        g.copie(s, 0, 0, s[1], s[2], x, y)
    g.copie(curs, 0, 0, 12, len(CURSEUR), 1010, 60, cle=1)
    ref = np.array(g.mem[:1280 * 720].reshape(720, 1280))
    # le même écran par notre modèle : les contenus de bureau.py sont des fonctions ; on les rejoue dans une surface de zone utile à part, puis on les
    # injecte comme « ops » équivalents via une fenêtre dont la zone utile est copiée telle quelle
    fens = []
    for (x, y, l, h), c, t in zip(places, contenus, titres):
        fens.append(dict(x=x, y=y, l=l, h=h, titre=t, ops=[('brut', c)], actif=True))
    img = image_brut(fens, (1010, 60))
    d = int((img != ref).sum())
    print('OK    écran du modèle = écran de bureau.py (5 fenêtres, pointeur) : %d pixels différents' % d if d == 0 else 'ECHEC écran : %d pixels différents' % d)
    # 3. la police coloriée du texte de contenu = celle de bureau.Carte.texte (même objet) : rien à vérifier ; fenêtre inactive : titre simple
    g = B.Carte()
    ci = g.surface(100, 40)
    s_a = cadre(g, 100, 40, 'Essai', ci, True)
    s_i = cadre(g, 100, 40, 'Essai', ci, False)
    a = g.mem[s_a[0]:s_a[0] + s_a[1] * s_a[2]].reshape(s_a[2], s_a[1])
    i = g.mem[s_i[0]:s_i[0] + s_i[1] * s_i[2]].reshape(s_i[2], s_i[1])
    dif = np.argwhere(a != i)
    print('OK    titre actif (gras) ≠ inactif (simple) : %d pixels, tous dans la barre de titre, lignes %d-%d' % (len(dif), dif[:, 0].min(), dif[:, 0].max())
          if len(dif) and dif[:, 0].max() < BARRE else 'ECHEC gras')
    return 0 if ok and d == 0 else 1


def image_brut(fenetres, souris):
    """comme image(), mais les ops 'brut' (une fonction de bureau.py) : sert au test contre bureau.py"""
    g = B.Carte()
    ecran = g.surface(LARGE, HAUT)
    curs = g.surface(12, len(CURSEUR))
    for j, lg in enumerate(CURSEUR):
        for i, ch in enumerate(lg):
            g.mem[curs[0] + 12 * j + i] = {'X': BLANC, '.': NOIR, ' ': CLE}[ch]
    g.cmd(0x06, 0, CLE)
    surf = []
    for f in fenetres:
        ci = g.surface((f['l'] + 1) & ~1, f['h'])
        g.cible(ci)
        f['ops'][0][1](g, ci[1], f['h'])
        surf.append(cadre(g, f['l'], f['h'], f['titre'], ci, bool(f.get('actif'))))
    g.cible(ecran)
    g.rect(0, 0, LARGE, HAUT, FOND)
    for f, s in zip(fenetres, surf):
        g.copie(s, 0, 0, s[1], s[2], f['x'], f['y'])
    g.copie(curs, 0, 0, 12, len(CURSEUR), souris[0], souris[1], cle=1)
    return np.array(g.mem[:LARGE * HAUT].reshape(HAUT, LARGE))


if __name__ == '__main__':
    sys.exit(_selftest())


def cadre_array(l, h, titre, ops, actif):
    """Le cadre seul d'une fenêtre (tableau RGB565 hauteur x largeur) : sert à chercher une fenêtre sur l'écran sans connaître sa place."""
    g = B.Carte()
    g.cmd(0x06, 0, CLE)                                      # clé de transparence du BLIT, comme dans image()
    ci = contenu_ops(g, ops, l, h)
    s = cadre(g, l, h, titre, ci, bool(actif))
    return np.array(g.mem[s[0]:s[0] + s[1] * s[2]].reshape(s[2], s[1]))


def pose_pointeur(img565, x, y):
    """Pose le sprite du pointeur sur une image déjà rendue (sans pointeur), découpé aux bords ; rend une copie."""
    out = img565.copy()
    H, W = out.shape
    for j, lg in enumerate(CURSEUR):
        for i, ch in enumerate(lg):
            if ch == ' ':
                continue
            xx, yy = x + i, y + j
            if 0 <= xx < W and 0 <= yy < H:
                out[yy, xx] = BLANC if ch == 'X' else NOIR
    return out
