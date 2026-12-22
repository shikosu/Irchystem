#!/usr/bin/env python3
"""test_progs8.py : API8 sur le faux noyau (faux8.py) : chaque commande de l'UART appelle la bonne fonction (36 à 52) avec les bons arguments et écrit ce qu'on attend ;
et tous les programmes d'essai se compilent (le banc fait le reste, sur le vrai noyau)."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import progs8   # noqa: E402
import faux8    # noqa: E402

bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


chem = progs8.tout_compiler()
check('tous les programmes d\'essai se compilent (API8, ECHO8, COMPTE, LIT, CODE, BOUCLE, FENETRE, CALCUL, PERE8, ARGS8, PRINTF8)',
      all(chem.get(n) for n in progs8.SIMPLES + ['API8', 'PRINTF8']), str(chem))
check('API8 est compilé avec la libc (flux du moniteur : FR FW FX FS CR OU SU)', progs8.FLUX['ok'], progs8.FLUX['raison'][:200])
I = (2, 0, 0, 0, 0, 0, 0)
pas = [(I, c + b'\n') for c in (b'LA 1 ECHO8.IRX a b  c', b'LA 0 ECHO8.IRX', b'LE 5 100', b'VE 5 616263', b'VE 5 -1', b'FE 5', b'IP 5', b'TE 5 1', b'ML', b'MN 3', b'DD', b'MP',
                                  b'VP 4142', b'LP 10', b'DE 7', b'RN A.TXT B.TXT', b'FO 4 BIG.BIN', b'FO 4 -', b'LS -', b'LN SOUS 2', b'PC', b'RM 32425', b'VF 5 300', b'BIDON', b'Q')]
pas += [(I, b'')]


def ecrire_t(cpu, a, mots):
    for i, v in enumerate(mots):
        cpu.write(a + i, v)


def r_lire_enfant(cpu, a):
    faux8.ecrire_chaine(cpu, a[1], b'\x01\xffA')
    return 3


def r_info(cpu, a):
    faux8.ecrire_chaine(cpu, a[1], 'FENETRE.IRX')
    ecrire_t(cpu, a[2], [1, 2, 3, 65535, 4])
    return 1


ENTREES = [('A.TXT', 21, 0x20), ('SOUS', 0, 0x10), ('BIG.BIN', 70000, 0x20)]


def r_lister(cpu, a):
    n = a[1]
    if n >= len(ENTREES):
        return 0
    nom, t, at = ENTREES[n]
    faux8.ecrire_chaine(cpu, a[2], nom)
    ecrire_t(cpu, a[3], [t >> 16, t & 0xFFFF, at])
    return 1


compteur_pc = [0]


def r_place(cpu, a):
    compteur_pc[0] += 1
    if compteur_pc[0] < 3:
        return 1
    ecrire_t(cpu, a[0], [0, 40684, 0, 40864, 8])
    return 0


rep = dict(lancer_avec=lambda c, a: 5, lire_enfant=r_lire_enfant, vers_enfant=lambda c, a: 3 if a[2] < 32768 else -1, fin_enfant=lambda c, a: (c.write(a[1], 65535) or 1),
           info_place=r_info, terminer=lambda c, a: 0, memoire_libre=lambda c, a: (ecrire_t(c, a[0], [15, 19, 32429, 32000, 3167]) or 5),
           depuis_depart=lambda c, a: ecrire_t(c, a[0], [0, 1, 2, 3]), ma_place=lambda c, a: 4, vers_parent=lambda c, a: a[1], lire_parent=lambda c, a: 0,
           renommer=lambda c, a: -4, fichier_op=lambda c, a: (ecrire_t(c, a[2], [1, 4464, 0x20]) or 0), lister=r_lister, place_carte=r_place)
j, u = faux8.lancer(chem['API8'], pas, rep)
lines = u.split('\n')


def a8(*xs):
    return '@API8 ' + ' '.join(str(x) for x in xs)


def appels(nom, n=None):
    """Les arguments (les `n` premiers) de chaque appel de `nom` : texte pour les chaînes, entiers signés sinon."""
    return [x[1][:n] if n else x[1] for x in j if x[0] == nom]


check('OUVERT puis chaque commande finit par OK (24 commandes, Q sort sans OK)', lines[0].startswith('@API8 OUVERT') and lines.count('@API8 OK') == 24, str(lines.count('@API8 OK')))
check('LA 1 ECHO8.IRX « a b  c » : lancer_avec("ECHO8.IRX", "a b  c", 1) (deux espaces gardées) et la place 5 rendue', appels('lancer_avec', 3)[0] == ['ECHO8.IRX', 'a b  c', 1] and a8('LA', 5) in lines, str(appels('lancer_avec')))
check('LA 0 ECHO8.IRX (sans argument) : ligne vide, lien 0', appels('lancer_avec', 3)[1] == ['ECHO8.IRX', '', 0], str(appels('lancer_avec')))
check('LE 5 100 : lire_enfant(5, d, 100) et les octets en hexadécimal (« 01FF41 »)', [appels('lire_enfant')[0][0], appels('lire_enfant')[0][2]] == [5, 100] and a8('LE', 3, '01FF41') in lines, str([l for l in lines if 'LE' in l]))
check('VE 5 616263 : vers_enfant(5, s, 3) ; VE 5 -1 : n = −1', [(a[0], a[2]) for a in appels('vers_enfant')][:2] == [(5, 3), (5, -1)] and a8('VE', 3) in lines and a8('VE', -1) in lines, str(appels('vers_enfant')))
check('FE 5 : fin_enfant(5, &code), code rendu signé (65535 = −1) : « FE 1 -1 »', appels('fin_enfant')[0][0] == 5 and a8('FE', 1, -1) in lines, str([l for l in lines if 'FE' in l]))
check('IP 5 : nom et les cinq mots de t (65535 = −1)', appels('info_place')[0][0] == 5 and a8('IP', 1, 'FENETRE.IRX', 1, 2, 3, -1, 4) in lines, str([l for l in lines if 'IP' in l]))
check('TE 5 1 : terminer(5, 1) ; DE 7 : detacher(7) ; MP : ma_place()', appels('terminer', 2) == [[5, 1]] and appels('detacher', 1) == [[7]] and a8('MP', 4) in lines, str(j[-14:]))
check('ML : memoire_libre(t, 8) rend 5 et montre les 8 cases (les trois dernières à 30583)', appels('memoire_libre')[0][1] == 8 and a8('ML', 5, 15, 19, 32429, 32000, 3167, 30583, 30583, 30583) in lines, str([l for l in lines if 'ML' in l]))
check('MN 3 : memoire_libre(t, 3)', appels('memoire_libre')[1][1] == 3, str(appels('memoire_libre')))
check('DD : depuis_depart(t) : « DD 0 1 2 3 »', a8('DD', 0, 1, 2, 3) in lines, str([l for l in lines if 'DD' in l]))
check('VP 4142 : vers_parent(s, 2) rend 2 ; LP 10 : lire_parent(d, 10) rend 0, « - » pour rien', appels('vers_parent')[0][1] == 2 and a8('VP', 2) in lines and appels('lire_parent')[0][1] == 10 and a8('LP', 0, '-') in lines, str([l for l in lines if 'VP' in l or 'LP' in l]))
check('RN A.TXT B.TXT : renommer("A.TXT", "B.TXT") rend −4', appels('renommer', 2) == [['A.TXT', 'B.TXT']] and a8('RN', -4) in lines, str([l for l in lines if 'RN' in l]))
check('FO 4 BIG.BIN : fichier_op(4, "BIG.BIN", t), t en hexadécimal : 1 4464 0x20', appels('fichier_op', 2)[0] == [4, 'BIG.BIN'] and a8('FO', 0, '0001', '1170', '0020') in lines, str([l for l in lines if 'FO' in l]))
check('FO 4 - : chemin vide', appels('fichier_op', 2)[1] == [4, ''], str(appels('fichier_op')))
check('LS - : lister("", n) pour n = 0, 1, 2, 3 ; 3 lignes puis LSFIN 3 0 ; taille sur 32 bits', [a[1] for a in appels('lister')[:4]] == [0, 1, 2, 3] and a8('LS', 0, 'A.TXT', '0000', '0015', '0020') in lines
      and a8('LS', 1, 'SOUS', '0000', '0000', '0010') in lines and a8('LS', 2, 'BIG.BIN', '0001', '1170', '0020') in lines and a8('LSFIN', 3, 0) in lines, str([l for l in lines if 'LS' in l]))
check('LN SOUS 2 : un seul appel lister("SOUS", 2, ...)', appels('lister', 2)[4] == ['SOUS', 2] and a8('LN', 1, 'BIG.BIN', '0001', '1170', '0020') in lines, str([l for l in lines if 'LN' in l]))
check('PC : place_carte rappelée tant qu\'elle rend 1 : « PC 3 0 0000 9EEC 0000 9FA0 8 »', len(appels('place_carte')) == 3 and a8('PC', 3, 0, '0000', '9EEC', '0000', '9FA0', 8) in lines, str([l for l in lines if 'PC' in l]))
check('RM 32425 : lit la RAM (0x7EA9)', any(l.startswith('@API8 RM 32425 ') for l in lines), str([l for l in lines if 'RM' in l]))
check('VF 5 300 : vers_enfant(5, s, 300)', appels('vers_enfant')[2][0::2] == [5, 300], str(appels('vers_enfant')))
check('commande inconnue : « INCONNU BIDON » puis OK', a8('INCONNU', 'BIDON') in lines, str(lines[-6:]))
# l'indice des fonctions absentes de la table : API8 ne les appelle pas (adresse 0 = relance du moniteur)
sys.exit(1 if bad else 0)
