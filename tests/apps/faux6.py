#!/usr/bin/env python3
"""faux6.py : un FAUX noyau Python (comme tests/os/faux.py) qui comprend en plus les appels 26 à 33 du rapport 06, pour essayer API6 sans les vraies applications.
Un « pas » du script = (événement rendu par evenement(), octets à mettre dans la file de réception de l'UART avant de le rendre)."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'os'))
sys.path.insert(0, '/Users/shikosu/Documents/IM-1-irchystem/outils')
import faux as F                       # noqa: E402
from im1rapide import IM1Rapide, Halt  # noqa: E402

NOMS = F.NOMS + ['dossier', 'outil', 'heure', 'regler_heure', 'bureau', 'aller_bureau', 'fenetres', 'envoyer']


def ecrire_chaine(cpu, a, s):
    for i, c in enumerate(s.encode('latin-1')):
        cpu.write(a + i, c)
    cpu.write(a + len(s), 0)


def lancer(path, pas, fichiers=(), fenetres=(), sortie_outil='', code_outil=0, max_appels=3000):
    """Joue le programme sur le faux noyau. Rend (journal, texte UART)."""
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
    journal, pas, etat = [], list(pas), dict(h=0, m=0, s=0, bur=0)
    while True:
        try:
            cpu.run(5_000_000)
        except Halt:
            pass
        else:
            continue
        pc = cpu.pc
        nom = NOMS[pc - 0x1100]
        a = [cpu.r[1], cpu.r[2], cpu.r[3]] + [cpu.read((cpu.r[6] + k) & 0xFFFF) for k in range(4)]
        ret = 0
        if nom == 'fenetre':
            ret = len([1 for j in journal if j[0] == 'fenetre'])
            journal.append((nom, [F.chaine(cpu, a[0]), a[1], a[2]]))
        elif nom == 'evenement':
            if not pas:
                return journal, bytes(cpu.uart_tx).decode('latin-1')
            e, cmd = pas.pop(0)
            cpu.uart_rx.extend(cmd)
            for j, v in enumerate(e):
                cpu.write(a[1] + j, v & 0xFFFF)
            ret = e[0]
            journal.append((nom, [a[0] & 0xFFFF]))
        elif nom == 'quitter':
            journal.append((nom, [a[0]]))
            return journal, bytes(cpu.uart_tx).decode('latin-1')
        elif nom == 'dossier':
            n = a[0]
            ok = 0 <= n < len(fichiers)
            if ok:
                ecrire_chaine(cpu, a[1], fichiers[n][0])
                cpu.write(a[2], min(fichiers[n][1], 65535))
            ret = 1 if ok else 0
            journal.append((nom, [n]))
        elif nom == 'heure':
            for j, k in enumerate(('h', 'm', 's')):
                cpu.write(a[j], etat[k])
            journal.append((nom, []))
        elif nom == 'regler_heure':
            etat.update(h=a[0], m=a[1], s=a[2])
            journal.append((nom, a[:3]))
        elif nom == 'bureau':
            ret = etat['bur']
        elif nom == 'aller_bureau':
            etat['bur'] = a[0]
            journal.append((nom, [a[0]]))
        elif nom == 'fenetres':
            n = min(len(fenetres), a[1])
            for i, w in enumerate(fenetres[:n]):
                for j, v in enumerate(w):
                    cpu.write(a[0] + 6 * i + j, v & 0xFFFF)
            ret = n
        elif nom == 'envoyer':
            journal.append((nom, a[:2]))
        elif nom == 'outil':
            ligne = F.chaine(cpu, a[0])
            ecrire_chaine(cpu, a[1], sortie_outil)
            ret = code_outil
            journal.append((nom, [ligne]))
        elif nom == 'ms':
            ret = len(journal) * 17
        else:
            journal.append((nom, a[:3]))
        cpu._cs.halted = 0
        cpu.r[1] = ret & 0xFFFF
        cpu.pc = cpu.r[7]
        if len(journal) > max_appels:
            return journal, bytes(cpu.uart_tx).decode('latin-1')
