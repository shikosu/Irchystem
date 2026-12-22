#!/usr/bin/env python3
"""progs8.py : les programmes d'essai du banc du Terminal (contrat 08 §8), écrits d'après le contrat seul : MA table (irx8.h, entrées 0 à 56), MON départ
(tests/os/irx_depart.s). Sources dans c/ ; compilés dans gen/ avec build/cc.mac et build/as.mac.

  API8     le pilote : appelle les fonctions 36 à 56 sur ordre reçu par l'UART (le protocole est décrit en tête de c/API8.c) ; il prend la libc (lib/libc.h : lire,
           ecrire, fermer, creer, ouvrir, supprimer : les flux du moniteur) pour les cas de fichiers ; si lib/libc.c ne compile pas (lot 1B en cours), on le refait
           SANS la libc : les commandes FR FW FX FS CR OU SU répondent alors @API8 INCONNU et les cas qui s'en servent échouent en le disant
  ECHO8    écrit ses arguments puis \\n dans sa sortie                 COMPTE   COMPTE n : les lignes 1, 2... n
  LIT      relit son entrée et la rend en majuscules                 CODE     CODE n : return n ; CODE qn : quitter(n)
  BOUCLE   écrit sans fin a, b, c... (attend quand sa sortie est pleine)   FENETRE  fenêtre de 600 × 340 puis attend FERMER (code 7)
  CALCUL   calcule 12 ms par image (temps de processeur)             PERE8    père qui part avant son enfant (f / w / sinon COMPTE 3000)
  ARGS8    écrit sur l'UART ce que lire_arguments rend               PRINTF8  le seul qui prend lib/irx.h : printf, puts, putchar, getchar (contrat §2.3)
"""
import os
import re
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
SRC = os.path.join(ICI, 'c')
GEN = os.path.join(ICI, 'gen')
OS = os.path.join(IRCH, 'tests', 'os')
CC = os.path.join(IRCH, 'build', 'cc.mac')
AS = os.path.join(IRCH, 'build', 'as.mac')

SIMPLES = ['ECHO8', 'COMPTE', 'LIT', 'CODE', 'BOUCLE', 'FENETRE', 'CALCUL', 'PERE8', 'ARGS8']


class ErreurCompilation(RuntimeError):
    pass


def _lancer(cmd, nom, etape):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=IRCH)
    t = (r.stdout or '') + (r.stderr or '')
    if r.returncode or 'rreur' in t:
        raise ErreurCompilation('%s %s : %s' % (etape, nom, t.strip()[:600]))
    return t


def compiler(nom, src_text, *, depart=None, avec_lib=False):
    """Compile `src_text` (le texte C) en gen/NOM.IRX ; depart : le fichier de départ (par défaut mon irx_depart.s) ; avec_lib : lib/ dans les -I (libc, irx.h)."""
    os.makedirs(GEN, exist_ok=True)
    c = os.path.join(GEN, nom + '.c')
    with open(c, 'w') as fh:
        fh.write(src_text)
    incl = ['-I', ICI, '-I', SRC, '-I', OS] + (['-I', os.path.join(IRCH, 'lib')] if avec_lib else [])
    depart = depart or os.path.join(OS, 'irx_depart.s')
    _lancer([CC, '-t', '0xC000', '-d', '0xA000', '-s', depart] + incl + [c], nom, 'cc')
    s = os.path.join(GEN, nom + '.s')
    _lancer([AS, '-I', ICI] + (['-I', os.path.join(IRCH, 'lib')] if avec_lib else []) + [s, os.path.join(GEN, nom + '.IRX')], nom, 'as')
    return os.path.join(GEN, nom + '.IRX')


def source_api8(avec_libc):
    t = open(os.path.join(SRC, 'API8.c')).read()
    if not avec_libc:
        t = re.sub(r'/\*LIBC\*/.*?/\*FINLIBC\*/', '', t, flags=re.S)
    return t


FLUX = {'ok': None, 'raison': ''}          # les commandes de flux (FR FW FX FS CR OU SU) sont-elles dans API8 ?


def tout_compiler():
    """Compile tous les programmes d'essai ; rend {NOM: chemin du .IRX}. Un échec de compilation d'un programme (sauf API8 avec libc, qui se replie) lève ErreurCompilation."""
    out = {}
    for n in SIMPLES:
        out[n] = compiler(n, open(os.path.join(SRC, n + '.c')).read())
    try:
        out['API8'] = compiler('API8', source_api8(True), avec_lib=True)
        FLUX['ok'], FLUX['raison'] = True, ''
    except ErreurCompilation as ex:
        FLUX['ok'], FLUX['raison'] = False, str(ex)
        out['API8'] = compiler('API8', source_api8(False))
    try:
        out['PRINTF8'] = compiler('PRINTF8', open(os.path.join(SRC, 'PRINTF8.c')).read(), depart=os.path.join(IRCH, 'lib', 'irx0.s'), avec_lib=True)
    except ErreurCompilation as ex:
        out['PRINTF8'] = None
        FLUX['printf8'] = str(ex)
    return out


if __name__ == '__main__':
    for n, p in tout_compiler().items():
        print(n, (os.path.getsize(p) // 2, 'mots') if p else 'ÉCHEC : %s' % FLUX.get('printf8'))
    print('API8 avec flux libc :', FLUX['ok'], FLUX['raison'])
