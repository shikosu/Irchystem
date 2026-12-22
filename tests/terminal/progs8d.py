#!/usr/bin/env python3
"""progs8d.py : les programmes d'essai du banc des sous-dossiers (S88). Ils sont compilés dans gen8d/ (jamais dans gen/ : les autres bancs n'y touchent pas) avec MA table
(irx8.h : entrées 0 à 56) et MON départ (tests/os/irx_depart.s), comme progs8.py dont ce fichier se sert (sans le modifier) :
  API8   = c/API8.c + c/API8D.c : le pilote de la phase 1 plus les fonctions 53 à 56 et des chemins longs (CD DC MK RD FL RL LX LB WF WN MF SL OL, voir c/API8D.c) ;
  CWD8   écrit son dossier courant (dossier_courant) ;
  les autres : ceux de progs8.py (ECHO8, COMPTE, LIT, CODE, BOUCLE, FENETRE, CALCUL, PERE8, ARGS8, PRINTF8) et FENETR2, BONJOUR (tests/apps/progs6.py)."""
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import progs8 as P8      # noqa: E402

GEN8D = os.path.join(ICI, 'gen8d_' + os.environ.get('IM1_CARTE', '10'))      # un dossier par carte émulée : deux lancements en parallèle ne compilent pas dans les mêmes fichiers
ANCRE_CMD = '    ok = c_prog(c, p);'
ANCRE_C_DIV = '        if (!ok) ok = c_div(c, p);'
ANCRE_INDICE = '    if (c == 0x5043) return 52;       /* PC */\n'
ANCRE_COMMANDE = 'void commande(void) {'


def source_api8d(avec_libc=True):
    """Le texte C d'API8 + API8D, ou ValueError si API8.c n'a plus les points d'attache (c/API8.c a changé : il faut refaire le collage)."""
    t = open(os.path.join(P8.SRC, 'API8.c')).read()
    add = open(os.path.join(P8.SRC, 'API8D.c')).read()
    for a in (ANCRE_C_DIV, ANCRE_INDICE, ANCRE_COMMANDE):
        if t.count(a) != 1:
            raise ValueError('c/API8.c : le point d\'attache %r n\'est pas là (une fois) : progs8d.py est à refaire' % a)
    t = t.replace(ANCRE_INDICE, ANCRE_INDICE + ('    if (c == 0x4344) return 53;       /* CD */\n    if (c == 0x4443) return 54;       /* DC */\n    if (c == 0x4D4B) return 55;       /* MK */\n'
                                                '    if (c == 0x5244) return 56;       /* RD */\n    if (c == 0x464C) return 49;       /* FL */\n    if (c == 0x524C) return 51;       /* RL */\n'))
    t = t.replace(ANCRE_C_DIV, '        if (!ok) ok = c_dos(c, p);\n' + ANCRE_C_DIV)
    t = t.replace(ANCRE_COMMANDE, add + '\n' + ANCRE_COMMANDE)
    if not avec_libc:
        t = re.sub(r'/\*LIBC\*/.*?/\*FINLIBC\*/', '', t, flags=re.S)
    return t


def choisir_gen():
    """Les programmes d'essai vont dans gen8d/ : progs8.GEN (et son compilateur) y pointent, API8 est celui d'API8 + API8D."""
    os.makedirs(GEN8D, exist_ok=True)
    P8.GEN = GEN8D
    P8.source_api8 = lambda avec_libc: source_api8d(avec_libc)


def tout_compiler():
    """Compile tout dans gen8d/ ; rend {NOM: chemin}. les opérations de la libc des .IRX (WF WN MF MZ SL OL) sont dans LIBC8D, pas dans API8."""
    choisir_gen()
    out = P8.tout_compiler()
    out['CWD8'] = P8.compiler('CWD8', open(os.path.join(P8.SRC, 'CWD8.c')).read())
    out['FENETR2'] = P8.compiler('FENETR2', open(os.path.join(P8.SRC, 'FENETR2.c')).read())
    # LIBC8D : le pilote de la libc DES .IRX (lib/irx.h + irx0.s comme PRINTF8) : API8 est compilé avec irx8.h puis libc.h (IRX_H absent : la libc des .IMX du moniteur)
    out['LIBC8D'] = P8.compiler('LIBC8D', open(os.path.join(P8.SRC, 'LIBC8D.c')).read(), depart=os.path.join(P8.IRCH, 'lib', 'irx0.s'), avec_lib=True)
    return out


if __name__ == '__main__':
    for n, p in tout_compiler().items():
        print(n, (os.path.getsize(p) // 2, 'mots') if p else 'ÉCHEC')
    print('API8 avec flux libc :', P8.FLUX['ok'], P8.FLUX['raison'])
