#!/usr/bin/env python3
"""faux8.py : un FAUX noyau Python (comme tests/apps/faux6.py) pour essayer API8 SANS le vrai noyau : la table 0x1040 pointe vers des mots réservés en 0x1100+i ;
un HALT là-dedans = un appel : Python lit les arguments, journalise, appelle la réponse prévue (`reponses[nom](cpu, args)`) et rend R1. Il vérifie seulement
qu'API8 appelle la bonne fonction avec les bons arguments et écrit ce qu'on attend ; ce n'est pas un second noyau."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, '/Users/shikosu/Documents/IM-1-irchystem/outils')
import faux as F                       # noqa: E402
from im1rapide import IM1Rapide, Halt  # noqa: E402

NOMS = F.NOMS + ['dossier', 'outil', 'heure', 'regler_heure', 'bureau', 'aller_bureau', 'fenetres', 'envoyer', 'tenue', 'souris', 'lancer_avec', 'lire_arguments',
                 'ma_place', 'info_place', 'terminer', 'memoire_libre', 'depuis_depart', 'vers_parent', 'lire_enfant', 'vers_enfant', 'lire_parent', 'fin_enfant',
                 'detacher', 'fichier_op', 'lister', 'renommer', 'place_carte', 'changer_dossier', 'dossier_courant', 'creer_dossier', 'enlever_dossier']
assert NOMS.index('enlever_dossier') == 56 and NOMS.index('lancer_avec') == 36


def ecrire_chaine(cpu, a, s):
    for i, c in enumerate(s.encode('latin-1') if isinstance(s, str) else s):
        cpu.write(a + i, c)
    cpu.write(a + len(s), 0)


def lancer(path, pas, reponses, max_appels=3000):
    """Joue le programme. pas : [(evt rendu par evenement(), octets de l'UART)] ; reponses : {nom: f(cpu, args) -> valeur rendue} ; rend (journal, UART) ;
    journal : [(nom, args)] avec les chaînes lues pour les arguments de type texte listés dans CHAINES."""
    CHAINES = dict(lancer_avec=(0, 1), renommer=(0, 1), fichier_op=(1,), lister=(0,), lancer=(0,), fenetre=(0,))
    cpu = IM1Rapide(None, timing='nouveau')
    adr, mots = F.lire_imx(path)
    cpu.write(0xF061, 70)
    for i, w in enumerate(mots):
        cpu.write(0xC000 + i, w)
    for i, n in enumerate(NOMS):
        cpu.mem[0x1040 + i] = 0x1100 + i
        cpu.mem[0x1100 + i] = 0xFFFF
    cpu.pc = 0xC000
    cpu.r[6] = 0xBFFF
    cpu.write(0xF060, 65)
    journal, pas = [], list(pas)
    while True:
        try:
            cpu.run(5_000_000)
        except Halt:
            pass
        else:
            continue
        nom = NOMS[cpu.pc - 0x1100]
        a = [cpu.r[1], cpu.r[2], cpu.r[3]] + [cpu.read((cpu.r[6] + k) & 0xFFFF) for k in range(4)]
        ret = 0
        sa = [F.chaine(cpu, a[i]) if i in CHAINES.get(nom, ()) else (a[i] - 65536 if a[i] > 32767 else a[i]) for i in range(len(a))]
        if nom == 'evenement':
            if not pas:
                return journal, bytes(cpu.uart_tx).decode('latin-1')
            e, cmd = pas.pop(0)
            cpu.uart_rx.extend(cmd)
            for j, v in enumerate(e):
                cpu.write(a[1] + j, v & 0xFFFF)
            ret = e[0]
        elif nom == 'quitter':
            journal.append((nom, [a[0]]))
            return journal, bytes(cpu.uart_tx).decode('latin-1')
        elif nom == 'fenetre':
            ret = len([1 for j in journal if j[0] == 'fenetre'])
            journal.append((nom, sa[:3]))
        elif nom in reponses:
            journal.append((nom, sa[:4]))
            ret = reponses[nom](cpu, a) or 0
        else:
            journal.append((nom, sa[:4]))
        cpu._cs.halted = 0
        cpu.r[1] = ret & 0xFFFF
        cpu.pc = cpu.r[7]
        if len(journal) > max_appels:
            return journal, bytes(cpu.uart_tx).decode('latin-1')
