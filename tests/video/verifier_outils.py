#!/usr/bin/env python3
"""verifier_outils.py : essaie l'OUTILLAGE de bancs_video.py, sans le produit (ni VIDEO.IRX ni le noyau 0x0E01).

    python3 verifier_outils.py [--sans-emulateur] [--ancien DIR]

1. les films, relus par mkfilm.lire ;
2. le comparateur d'images, le masque, la recherche de fenêtre, le son : sur des captures fabriquées JUSTES et FAUSSES ;
3. dans l'émulateur, avec un noyau et des programmes d'AVANT la vidéo en fenêtre (--ancien, défaut build/carte_sd) : lecture rapide de l'écran, lecture des
   titres, programmes d'essai des bancs, premier cluster, et les films fabriqués joués par FILM.IMX (le son capturé doit être celui du fichier)."""
import argparse
import os
import subprocess
import sys

sys.dont_write_bytecode = True

import bancs_video as B                   # noqa: E402
import numpy as np                        # noqa: E402

FI = B.FI
RES = []


def ok(texte, cond, detail=''):
    RES.append(bool(cond))
    print('   %s %s%s' % ('OK   ' if cond else 'ECHEC', texte, '' if cond else '  -> %s' % detail), flush=True)


class FauxCpu:
    def __init__(self, out):
        self.audio_out = out

    def audio_update(self):
        pass


def captures_fabriquees():
    f = FI.fabriquer('A.IMV', 30)
    im = B.Images(f)
    tout = np.ones((360, 640), bool)
    juste = B.double(f.refs[7]).copy()
    ok('comparateur : image 7 juste -> 7', im.numero(juste, tout) == 7, im.numero(juste, tout))
    un = juste.copy()
    un[201, 333] ^= 1
    ok('comparateur : un seul pixel changé -> refusé', im.numero(un, tout) == -1)
    quatre = juste.copy()
    quatre[200:202, 332:334] ^= 0x0800
    ok('comparateur : un pixel du film changé (2 x 2 respecté) -> refusé', im.numero(quatre, tout) == -1)
    ok('comparateur : décalée d\'un pixel -> refusée', im.numero(np.roll(juste, 1, 1), tout) == -1)
    ok('comparateur : décalée de deux pixels -> refusée', im.numero(np.roll(juste, 2, 1), tout) == -1)
    lisse = juste.copy()
    lisse[:, 1:-1:2] = (juste[:, 1:-1:2] >> 1) + (juste[:, 2::2] >> 1)
    ok('comparateur : image lissée (pas 2 x 2 exact) -> refusée', im.numero(lisse, tout) == -1)
    melange = juste.copy()
    melange[180:] = B.double(f.refs[8])[180:]
    ok('comparateur : moitié image 7, moitié image 8 -> refusée', im.numero(melange, tout) == -1)
    lignes = np.vstack([juste[4:], juste[-4:]])
    ok('comparateur : 4 lignes trop haut -> refusée', im.numero(lignes, tout) == -1)
    m = tout.copy()
    B.cacher_rect(m, 100, 50, 0, 0, 500, 2000)          # fenêtre en (100, 50), cachée jusqu'à x = 500 de l'écran
    ok('masque : 400 colonnes cachées', int((~m).sum()) == 400 * 360 and not m[0, 399] and m[0, 400], int((~m).sum()))
    partiel = juste.copy()
    partiel[~m] = 0x1234
    ok('comparateur masqué : partie visible juste -> 7', im.numero(partiel, m) == 7, im.numero(partiel, m))
    partiel[100, 500] ^= 1
    ok('comparateur masqué : un pixel visible faux -> refusé', im.numero(partiel, m) == -1)
    petit = np.zeros_like(tout)
    petit[:, 633:] = True
    ok('comparateur masqué : bande de 7 pixels -> 7', im.numero(np.where(petit, juste, 0), petit) == 7)
    ok('comparateur masqué : bande de 7 pixels d\'une autre image -> pas 7', im.numero(np.where(petit, B.double(f.refs[9]), 0), petit) != 7)
    ecran = np.full((720, 1280), 0x4518, np.uint16)
    ecran[85:85 + 362, 68:68 + 642] = 0
    ecran[86:446, 69:709] = juste
    ok('recherche de fenêtre : contour à sa place -> (69, 86)', B.localiser(ecran) == (69, 86), B.localiser(ecran))
    z, mm = B.zone(ecran, 69, 86)
    ok('zone : la zone utile lue est l\'image 7', mm.all() and im.numero(z, mm) == 7)
    trou = ecran.copy()
    trou[85, 300] = 1
    ok('recherche de fenêtre : contour interrompu -> rien', B.localiser(trou) is None, B.localiser(trou))
    ok('recherche de fenêtre : écran sans fenêtre -> rien', B.localiser(np.full((720, 1280), 0x4518, np.uint16)) is None)
    z, mm = B.zone(ecran, 1000, 500)
    ok('zone : hors de l\'écran en partie', int(mm.sum()) == 280 * 220, int(mm.sum()))

    att = f.echantillons[:4000]

    def son(out):
        s = B.Son(FauxCpu([]))
        s.cpu.audio_out += [(1600 * i, v) for i, v in enumerate(out)]
        s.lire()
        return s
    s = son([None] * 5 + list(att) + [None] * 7)
    ok('son : juste, les None du début et de la fin ne comptent pas', B.diff_octets(s.ech, att) == '' and s.trous == 0, (B.diff_octets(s.ech, att), s.trous))
    s = son(list(att[:1000]) + [None] * 300 + list(att[1000:]))
    ok('son : un silence au milieu est compté (300)', B.diff_octets(s.ech, att) == '' and s.trous == 300, s.trous)
    for quoi, faux in (('un mot perdu', att[:100] + att[102:]), ('un mot en double', att[:102] + att[100:]), ('coupé avant la fin', att[:-2]),
                       ('un mot de trop', att + b'\x80\x80'), ('octets d\'un mot inversés', att[:10] + att[11:12] + att[10:11] + att[12:])):
        d = B.diff_octets(son(list(faux)).ech, att)
        ok('son : %s -> signalé' % quoi, d != '', 'non vu')
    print('      exemple de message : %s' % B.diff_octets(son(list(att[:100] + att[102:])).ech, att))
    ok('film : image due (premier mot joué)', (f.due(0), f.due(1), f.due(f.debuts[5]), f.due(f.debuts[5] + 1)) == (0, 0, 4, 5),
       (f.due(0), f.due(1), f.due(f.debuts[5]), f.due(f.debuts[5] + 1)))


def _rendu(im, f, k, cote_y, cote_x):
    """La zone utile qu'un lecteur montrerait pour l'image k : à chaque frontière, le pixel d'avant (0) ou d'après (1) ; (2) au hasard."""
    r = np.random.default_rng(7)
    ys = [im.y0, im.y1, np.where(r.integers(0, 2, len(im.y0)) == 1, im.y1, im.y0)][cote_y]
    xs = [im.x0, im.x1, np.where(r.integers(0, 2, len(im.x0)) == 1, im.x1, im.x0)][cote_x]
    z = np.zeros((360, 640), np.uint16)
    z[:, im.gauche:im.gauche + im.larg] = f.refs[k][ys[:, None], xs[None, :]]
    return z


def captures_imv1():
    tout = np.ones((360, 640), bool)
    for cas in B.F1.CAS:
        f = B.F1.fabriquer('X.IMV', cas, 30)
        im = B.images_de(f)
        ok('IMV1 %s : comparateur choisi, %d colonnes en (x = %d)' % (cas, im.larg, im.gauche),
           isinstance(im, B.Images1) and (im.larg, im.gauche) == ((640, 0) if f.h == 144 else (480, 80)))
        # le sens du « plus proche voisin », recalculé à part, en fractions
        from fractions import Fraction
        ech = Fraction(5, 2) if f.h == 144 else Fraction(15, 8)
        bon = all(im.x0[x] <= (x + Fraction(1, 2)) / ech <= im.x1[x] + 1 and im.x1[x] == min(int((x + Fraction(1, 2)) / ech), 255)
                  and (im.x0[x] != im.x1[x]) == (((x + Fraction(1, 2)) / ech).denominator == 1) for x in range(im.larg))
        ok('IMV1 %s : table des colonnes juste, frontières comprises' % cas, bon)
        vus = [im.numero(_rendu(im, f, 12, a, b), tout, 12) for a in range(3) for b in range(3)]
        ok('IMV1 %s : image 12, les deux choix aux frontières -> 12' % cas, vus == [12] * 9, vus)
        juste = _rendu(im, f, 12, 1, 1)
        un = juste.copy()
        un[101, 333] ^= 0x0841
        ok('IMV1 %s : un seul pixel faux -> refusé' % cas, im.numero(un, tout) == -1)
        for quoi, z in (('décalée d\'un pixel', np.roll(juste, 1, 1)), ('décalée d\'une ligne', np.roll(juste, 1, 0)),
                        ('moitié 12, moitié 13', np.vstack([juste[:180], _rendu(im, f, 13, 1, 1)[180:]]))):
            if quoi.startswith('moitié') and np.array_equal(z, juste):
                continue
            ok('IMV1 %s : %s -> pas 12' % (cas, quoi), im.numero(z, tout) != 12)
        if f.h == 192:
            b = juste.copy()
            b[10, 40] = 0x0020
            ok('IMV1 %s : un pixel dans la bande noire -> refusé' % cas, im.numero(b, tout) == -1)
        m = tout.copy()
        m[:, :500] = False
        p = juste.copy()
        p[~m] = 0x1234
        ok('IMV1 %s : masqué, partie visible -> 12' % cas, im.numero(p, m, 12) == 12, im.numero(p, m, 12))
    f = B.F1.fabriquer('X.IMV', 'mono', 30)
    ok('IMV1 : image due (le son des images précédentes moins une image)',
       (f.due(0), f.due(1), f.due(f.debuts[2]), f.due(f.debuts[2] + 1)) == (0, 0, 1, 2) and abs(f.debuts[10] - 10 * 525) <= 2,
       (f.due(0), f.due(1), f.debuts[:4], f.debuts[10]))
    ok('IMV1 : images identiques, même numéro de contenu', len(set(B.Images1(f).ids)) < f.n)


class Ancien(B.EV):
    def fin_propre(self):
        self.jeter()


def emulateur(ancien):
    B.regler_sorties(B.SORTIE)
    B.T.CFG['apps'] = os.path.abspath(ancien)
    B.compiler_programmes()
    noyau = os.path.join(os.path.abspath(ancien), 'IRCHYS.IMX')
    films = [FI.fabriquer('A.IMV', 90), FI.fabriquer('C24.IMV', 96, fps=24, graine=3), FI.fabriquer('LOURD.IMV', 60, graine=5, charge=4)]
    jami = FI.reel('JAMI44.IMV')
    e = Ancien('outils', noyau, films + [jami], fichiers=[('f', 'CIBLE.BIN', b'cible\n' * 2000), ('d', 'SOUS'), ('f', 'SOUS/X.BIN', b'x')])
    e.demarrer_v()
    ok('le Terminal déplacé à droite', (e.x0, e.y0) == (673, 62), (e.x0, e.y0))
    a, b = e.montre(), B.BA.vers565(e.banc.ecran())
    ok('lecture rapide de l\'écran = rendu complet de la carte', np.array_equal(a, b), '%d pixels différents' % np.count_nonzero(a != b))
    t = e.police.lire(e.montre(), e.x0, e.y0, 600)
    ok('lecture d\'un titre du noyau (fenêtre active) : « Terminal »', t == 'Terminal', repr(t))
    faux = e.montre().copy()
    faux[e.y0 - 22 + 8, e.x0 + 100] = 0
    ok('lecture d\'un titre : un pixel changé dans la barre -> refusé', e.police.lire(faux, e.x0, e.y0, 600) is None)
    cache = e.montre().copy()
    cache[e.y0 - 22:e.y0, e.x0 + 450:e.x0 + 605] = 0              # la droite de la barre recouverte
    ok('titre recouvert à droite : illisible sans xmax, lu avec', e.police.lire(cache, e.x0, e.y0, 600) is None
       and e.police.lire(cache, e.x0, e.y0, 600, xmax=e.x0 + 450) == 'Terminal')
    cache[e.y0 - 22 + 8, e.x0 + 100] = 0
    ok('titre recouvert à droite : un pixel faux dans la partie visible -> refusé', e.police.lire(cache, e.x0, e.y0, 600, xmax=e.x0 + 450) is None)

    # premier cluster, contre mshowfat de mtools
    for nom in ('CIBLE.BIN', 'SOUS/X.BIN'):
        r = subprocess.run(['mshowfat', '-i', e.img, '::' + nom], capture_output=True, text=True).stdout
        att = int(r.split('<')[1].split('>')[0].split('-')[0].split(',')[0])
        h, low = B.premier_cluster(e.img, nom)
        ok('premier cluster de %s (mshowfat : %d)' % (nom, att), h << 16 | low == att, (h, low))

    # la fenêtre de 640 x 360 : sa place par le contour, son titre, sa zone
    B._couvrir(e, 64, 64, 640, 360)
    p = B.localiser(e.montre())
    ok('recherche d\'une vraie fenêtre de 640 x 360 : (69, 86)', p == (69, 86), p)
    if p:
        e.vx, e.vy = p
        z, m = B.zone(e.montre(), *p)
        ok('sa zone utile est toute verte', bool((z == 0x07E0).all()), '%d pixels autres' % np.count_nonzero(z != 0x07E0))
        t = e.titre_lu()
        ok('son titre : « COUVRE »', t == 'COUVRE', repr(t))
        e.glisser_video(-40, 100)
        p2 = B.localiser(e.montre())
        ok('glissée : elle est bien où le banc la croit', p2 == (e.vx, e.vy), (p2, e.vx, e.vy))
    B._decouvrir(e)
    ok('fermée : plus de contour', B.localiser(e.montre()) is None)

    # les programmes d'essai
    B._lancer_prog(e, 'tick TICK 900 440 p &', 'TICK')
    ok('TICK lance son enfant FILS', e.attendre_uart('FILS', 'OUVERT', 1, 120))
    e.activer_terminal()
    for tag in ('TICK', 'FILS'):
        n = B._tours(e, tag)
        ok('%s compte un tour par image (bureau calme) : %d en 120' % (tag, n), 100 <= n <= 121, n)
    B._lancer_prog(e, 'prio 0 3 &', 'PRIO')
    v = [m[2] for m in e.sorties_uart('PRIO') if m[1] == 'V']
    ok('PRIO dit la version du noyau (%s)' % v, len(v) == 1 and int(v[0]) >= 0x0D01, v)
    if v and int(v[0]) < 0x0E01:
        r = B._prio(e, '1')
        ok('PRIO reçoit ses touches et n\'appelle pas la fonction 61 d\'un ancien noyau (999)', r == 999, r)
    e.cliquer_titre(950, 451)
    n = len(e.sorties_uart('TICK'))
    e.banc.taper('abc')
    e.attendre(20)
    vus = [m[2] for m in e.sorties_uart('TICK')[n:] if m[1] == 'T']
    ok('TICK dit les touches reçues', vus == ['97', '98', '99'], vus)
    e.vers(914, 451)
    e.banc.clic(1)
    e.banc.images(6)
    e.vers(945, 484)
    e.banc.clic(1)
    e.vers(1270, 712)
    ok('« Fermer » par le menu de TICK : TICK reçoit FERMER', e.attendre_uart('TICK', 'FERMER', 1, 60))
    for op, att in ((2, 0), (3, 0)):
        k = len(e.sorties_uart('OPS'))
        e.taper_cmd('ops %d /CIBLE.BIN' % op, remise_son=False)
        e.attendre(60)
        r = [int(m[2]) for m in e.sorties_uart('OPS')[k:]]
        ok('OPS %d sans lecteur : rend %d' % (op, att), r == [att], r)
        if op == 2:
            ok('...et CIBLE.BIN est intact après l\'abandon', e.fichier('CIBLE.BIN') == b'cible\n' * 2000)
    B._lancer_prog(e, 'bur &', 'BUR')
    e.cliquer_titre(1150, 611)
    e.banc.taper('1')
    e.attendre(10)
    e.banc.taper('0')
    e.attendre(10)
    vus = [m[2] for m in e.sorties_uart('BUR') if m[1] == 'B']
    ok('BUR change de bureau et revient, avec le clavier', vus == ['1', '0'], vus)
    m = e.mem()
    ok('« mem » se lit (%s)' % m, len(m) >= 4, m)
    p = e.ps()
    ok('« ps » se lit (%s)' % p, 'TERMINAL' in p and 'PRIO' in p, p)
    e.jeter()

    # les films fabriqués, sur le lecteur plein écran d'avant : ils se lisent, et le son capturé est celui du fichier
    e = Ancien('outils_film', noyau, films + [jami])
    e.demarrer_v()
    for f in films + [jami]:
        e.taper_cmd('play %s' % f.nom.lower())
        vu = False
        for _ in range(int(f.duree * 90) + 600):
            e.attendre(1)
            w = e.banc.etat_affichage()['w']
            vu = vu or w == 640
            if vu and w == 1280:
                break
        e.attendre(10)
        d = B.diff_octets(e.son.ech, f.echantillons)
        ok('FILM.IMX joue %s : son capturé = son du fichier (%d échantillons)' % (f.nom, len(f.echantillons)), vu and not d, d or 'pas de plein écran')
        r = e.attendre_invite(200, 'play %s' % f.nom.lower())
        bilan = [l for l in r.sortie if 'images' in l]
        ok('FILM.IMX lit les %d images de %s sans erreur' % (f.n, f.nom), bool(bilan) and (' : %d images, ' % f.n) in bilan[0], r.sortie)
        print('      %s ; silence au milieu : %d échantillons' % (r.sortie[:2], e.son.trous))
    e.jeter()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sans-emulateur', action='store_true')
    ap.add_argument('--ancien', default=os.path.join(B.IRCH, 'build', 'carte_sd'))
    a = ap.parse_args()
    print('== 1. les films')
    ok('films.py : relus par mkfilm.lire', FI.principal(os.path.join(B.SORTIE, 'films')) == 0)
    ok('films1.py : relus par mkimv.read_imv', B.F1.principal(os.path.join(B.SORTIE, 'films1')) == 0)
    captures_imv1()
    print('== 2. captures fabriquées')
    captures_fabriquees()
    if not a.sans_emulateur:
        print('== 3. dans l\'émulateur, avec %s' % a.ancien)
        try:
            emulateur(a.ancien)
        except Exception as ex:          # noqa: BLE001
            import traceback
            traceback.print_exc()
            ok('émulateur : pas d\'exception', False, ex)
    print('%d/%d, ECHECS : %d' % (sum(RES), len(RES), len(RES) - sum(RES)))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
