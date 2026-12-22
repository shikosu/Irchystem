#!/usr/bin/env python3
"""mesures3d.py : les mesures du rapport 07 §3, dans l'émulateur (nouveau cœur, carte de l'étape 10, puis de l'étape 9 pour « sans LINE_V ») :
  - instructions du CPU et mots envoyés à la carte par image, et images affichées par seconde (SWAP), pour Lune seule puis avec Vague à côté ;
  - le cube du banc (M3D) : mots envoyés par dessin avec et sans LINE_V.
    python3 mesures3d.py --noyau IRCHYS.IMX [--apps DIR] [--faux-lune] [--faux]
Ce sont des mesures (aucun seuil) : le résultat s'écrit dans sortie/mesures3d.txt."""
import argparse
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import scenarios3d as S   # noqa: E402
import progs3d as P3      # noqa: E402

S6 = S.S6


def mesurer(nom, noyau, demarre, apps, etape, images=120, avant=lambda e: None):
    S6.EXTRA_DIRS[:] = [P3.GEN]
    e = S6.Essai6(nom, noyau, demarre, apps, etape=etape)
    e.boot(0, 200)
    avant(e)
    b = e.banc
    cpu, gfx = b.cpu, b.gfx
    mots0, ins0, sw0, cy0 = len(gfx.cmd_log), cpu.instr, len(gfx.swap_log), cpu.cycles
    b.images(images)
    mots, ins, sw, cy = len(gfx.cmd_log) - mots0, cpu.instr - ins0, len(gfx.swap_log) - sw0, cpu.cycles - cy0
    sec = cy / 25.2e6
    e.fin()
    return dict(images=images, mots_par_image=mots / images, instr_par_image=ins / images, swaps_par_s=sw / sec, cycles_par_instr=cy / max(ins, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', required=True)
    ap.add_argument('--apps', default=S6.CFG['apps'])
    ap.add_argument('--faux-lune', action='store_true')
    ap.add_argument('--faux', action='store_true')
    a = ap.parse_args()
    S6.CFG.update(apps=a.apps, faux_lune=a.faux_lune)
    P3.compiler(a.faux)
    out = []

    def go(texte, *args, **kw):
        try:
            r = mesurer(*args, **kw)
        except S6.Saute:
            out.append('%-48s : application absente' % texte)
            return
        out.append('%-48s : %6.0f mots/image, %8.0f instr/image, %5.1f images affichées/s' % (texte, r['mots_par_image'], r['instr_par_image'], r['swaps_par_s']))
        print(out[-1])

    def jouer(e):
        e.vers(S.LX + 350, S.LY + 150)
        e.banc.souris(0, 0, 1)
        e.banc.images(3)
        e.banc.souris(0, 0, 0)
        e.banc.images(30)

    n = os.path.abspath(a.noyau)
    for etape, tag in ((10, 'avec LINE_V'), (9, 'sans LINE_V')):
        go('Lune seule, %s' % tag, 'm1', n, ['Lune=LUNE.IRX'], ['LUNE.IRX'], etape, avant=jouer)
        go('Lune + Vague, %s' % tag, 'm2', n, ['Lune=LUNE.IRX', 'Vague=VAGUE.IRX'], ['LUNE.IRX', 'VAGUE.IRX'], etape, avant=lambda e: None)
        go('M3D au repos (fenêtre immobile), %s' % tag, 'm3', n, ['M3D=M3D.IRX'], ['M3D.IRX'], etape)
    os.makedirs(S.SORTIE, exist_ok=True)
    open(os.path.join(S.SORTIE, 'mesures3d.txt'), 'w').write('\n'.join(out) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
