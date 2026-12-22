#!/usr/bin/env python3
"""horloge_tables.py : écrit apps/horloge.h, les points des traits et des aiguilles de l'Horloge (rapport 06 §4).

Ils sont calculés ICI, avec les mêmes expressions en flottants que horloge() de maquettes/bureau.py (et l'arrondi de
Carte.ligne : int(round(v)), l'arrondi au pair) : l'Horloge de l'IM-1 trace ainsi exactement les mêmes traits, sans
flottants ni sinus à elle.
  TIC[2 i], TIC[2 i + 1]   trait i (0 à 59) : x0 << 8 | y0, x1 << 8 | y1
  PAT[3 k..3 k + 2]        motif k : 9 décalages (d = -4 à 4) de round(85 + d cos a) - 85 (ou sin), + 4, sur 4 bits
  HA[a]                    angle a (demi-degrés, 0 à 719) : motif du cos << 8 | motif du sin (pieds des aiguilles)
  HT[a]                    pointe de la petite aiguille (0,45 r) : x << 8 | y
  MT[m]                    pointe de la grande aiguille (0,72 r) à 6 m degrés
  ST[s]                    pointe de la trotteuse (0,80 r) à 6 s degrés
Lancer :  python3 apps/horloge_tables.py      (depuis Irchystem)"""
import math
import os

ICI = os.path.dirname(os.path.abspath(__file__))
W = H = 170
cx, cy, r = W / 2, H / 2, min(W, H) / 2 - 6


def rd(v):
    return int(round(v))


def main():
    tic = []
    for i in range(60):
        a = i * math.pi / 30
        k = 0.88 if i % 5 == 0 else 0.95
        x0, y0, x1, y1 = (rd(v) for v in (cx + r * math.sin(a), cy - r * math.cos(a), cx + k * r * math.sin(a), cy - k * r * math.cos(a)))
        tic += [x0 << 8 | y0, x1 << 8 | y1]
    motifs, idx = [], {}

    def motif(p):
        if p not in idx:
            idx[p] = len(motifs)
            motifs.append(p)
        return idx[p]

    ha, ht = [], []
    for k in range(720):
        a = math.radians(k / 2)
        pc = tuple(rd(cx + d * math.cos(a)) - 85 for d in range(-4, 5))
        ps = tuple(rd(cy + d * math.sin(a)) - 85 for d in range(-4, 5))
        ha.append(motif(pc) << 8 | motif(ps))
        l = 0.45
        ht.append(rd(cx + l * r * math.sin(a)) << 8 | rd(cy - l * r * math.cos(a)))
    assert len(motifs) < 256 and all(-4 <= v <= 4 for p in motifs for v in p)
    pat = []
    for p in motifs:
        n = [v + 4 for v in p] + [0, 0, 0]
        pat += [n[0] << 12 | n[1] << 8 | n[2] << 4 | n[3], n[4] << 12 | n[5] << 8 | n[6] << 4 | n[7], n[8] << 12]
    mt, st = [], []
    for m in range(60):
        a = math.radians(6 * m)
        l = 0.72
        mt.append(rd(cx + l * r * math.sin(a)) << 8 | rd(cy - l * r * math.cos(a)))
        st.append(rd(cx + 0.80 * r * math.sin(a)) << 8 | rd(cy - 0.80 * r * math.cos(a)))

    def tab(nom, v):
        lignes = [', '.join('0x%04X' % x for x in v[i:i + 12]) for i in range(0, len(v), 12)]
        return 'unsigned %s[%d] = {\n    %s\n};\n' % (nom, len(v), ',\n    '.join(lignes))

    with open(os.path.join(ICI, 'horloge.h'), 'w') as f:
        f.write('/* horloge.h : écrit par apps/horloge_tables.py (ne pas modifier à la main) : les traits et les aiguilles de\n'
                '   horloge() de maquettes/bureau.py, calculés en flottants et arrondis comme Carte.ligne. */\n')
        for nom, v in (('TIC', tic), ('PAT', pat), ('HA', ha), ('HT', ht), ('MT', mt), ('ST', st)):
            f.write(tab(nom, v))
    print('apps/horloge.h : %d motifs, %d mots' % (len(motifs), len(tic) + len(pat) + len(ha) + len(ht) + len(mt) + len(st)))


if __name__ == '__main__':
    main()
