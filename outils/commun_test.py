"""Chemins et outils partagés par les tests d'Irchystem."""
import os, sys
sys.dont_write_bytecode = True
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(RACINE, 'build')
# Copie figée d'IM-1 (git archive HEAD) ; IM1_DIR choisit un autre dossier.
IM1 = os.environ.get('IM1_DIR', os.path.join(BUILD, 'im1'))
sys.path.insert(0, os.path.join(IM1, 'outils'))
import im1emu
AS = os.path.join(BUILD, 'as.mac')
CC = os.path.join(BUILD, 'cc.mac')
EMU = os.path.join(BUILD, 'emu')
