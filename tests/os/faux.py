#!/usr/bin/env python3
"""faux.py : un FAUX noyau en Python (pour essayer les programmes d'essai SANS le vrai noyau). La table 0x1040 pointe vers des mots
réservés en 0x1100+i ; un HALT là-dedans = un appel : Python lit les arguments, journalise, rend R1 et revient par R7.
Ce n'est pas un second noyau : il ne sert qu'à vérifier que progs.py fabrique des programmes qui font ce qu'ils disent."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, '/Users/shikosu/Documents/IM-1-irchystem/outils')
from im1rapide import IM1Rapide, Halt      # noqa: E402

NOMS = ['version', 'fenetre', 'fermer_fenetre', 'titre', 'placer', 'evenement', 'images', 'montrer', 'effacer', 'rect', 'ligne', 'texte',
        'copie', 'cible', 'place', 'ms', 'lancer', 'quitter', 'banque', 'ecran_large', 'ecran_haut', 'carte', 'sommets', 'matrice', 'sommet', 'lignes']
NARGS = dict(fenetre=3, fermer_fenetre=1, titre=2, placer=3, evenement=2, images=2, montrer=1, effacer=2, rect=6, ligne=6, texte=6, copie=7,
             lancer=1, quitter=1)


def chaine(cpu, a):
    s = ''
    while True:
        c = cpu.read(a)
        if not c:
            return s
        s += chr(c & 0xFFFF)
        a += 1


def lire_imx(path):
    d = open(path, 'rb').read()
    w = [(d[i] << 8) | d[i + 1] for i in range(0, len(d), 2)]
    return w[0], w[1:]


def lancer(path, evenements, max_appels=2000):
    """Joue le programme : `evenements` = liste de tuples evt (type, f, x, y, boutons, touche, mods) rendus par evenement(). Rend (journal, uart)."""
    cpu = IM1Rapide(None, timing='nouveau')
    adr, mots = lire_imx(path)
    assert adr == 0xC000, hex(adr)
    cpu.write(0xF061, 70)
    for i, w in enumerate(mots):
        cpu.write(0xC000 + i, w)
    for i, n in enumerate(NOMS):
        cpu.mem[0x1040 + i] = 0x1100 + i
        cpu.mem[0x1100 + i] = 0xFFFF
    cpu.pc = 0xC000
    cpu.r[6] = 0xBFFF
    cpu.write(0xF060, 65)
    journal, evs, nf = [], list(evenements), [0]
    sauf = 0
    while True:
        try:
            cpu.run(5_000_000)
        except Halt:
            pass
        else:
            continue
        pc = cpu.pc
        if not 0x1100 <= pc < 0x1100 + len(NOMS):
            raise RuntimeError('HALT inattendu à %04X' % pc)
        i = pc - 0x1100
        nom = NOMS[i]
        a = [cpu.r[1], cpu.r[2], cpu.r[3]] + [cpu.read((cpu.r[6] + k) & 0xFFFF) for k in range(4)]
        n = NARGS.get(nom, 0)
        a = a[:n]
        ret = 0
        if nom in ('titre', 'texte', 'lancer', 'fenetre'):
            k = {'titre': 1, 'texte': 3, 'lancer': 0, 'fenetre': 0}[nom]
            a[k] = chaine(cpu, a[k])
        if nom == 'fenetre':
            ret = nf[0]
            nf[0] += 1
        elif nom == 'evenement':
            if not evs:
                return journal, bytes(cpu.uart_tx).decode('latin-1')
            e = evs.pop(0)
            for j, v in enumerate(e):
                cpu.write(a[1] + j, v & 0xFFFF)
            ret = e[0]
        elif nom == 'quitter':
            journal.append((nom, a))
            return journal, bytes(cpu.uart_tx).decode('latin-1')
        journal.append((nom, a))
        cpu._cs.halted = 0
        cpu.r[1] = ret & 0xFFFF
        cpu.pc = cpu.r[7]
        if len(journal) > max_appels:
            return journal, bytes(cpu.uart_tx).decode('latin-1')


if __name__ == '__main__':
    import progs
    progs.tout_compiler()
    j, u = lancer(os.path.join(progs.GEN, 'ECHO.IRX'), [(4, 0, 10, 20, 1, 0, 0), (6, 0, 0, 0, 0, 97, 2), (6, 0, 0, 0, 0, 113, 0)])
    for x in j:
        print(x)
    print(repr(u))
