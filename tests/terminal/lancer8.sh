#!/bin/sh
# lancer8.sh NOYAU.IMX [S80 | S81 | S80c ...] : les bancs S80 et S81 sur les deux cartes émulées (contrat 08 §8), l'une après l'autre.
#   carte 10  : IM1_CARTE=10, sans IM1_DIR (outils d'IM-1-irchystem)
#   carte v2lv: IM1_CARTE=v2lv, IM1_DIR = la v2 avec LINE_V (la carte qu'Irchystem vise)
# À lancer dans une COPIE de l'arbre (jamais dans le dépôt lui-même : os/faire.sh et les bancs y écrivent), après « sh os/faire.sh » :
#   sh tests/terminal/lancer8.sh build/os/IRCHYS.IMX
# Variables : PYTHON (défaut : le Python d'IM-1), IM1_V2 (défaut : build/v2_lignev/im1k_v2 d'IM-1-irchystem), IRCH_VERSION_ATTENDUE (défaut 0x0C01).
NOYAU=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shift
cd "$(dirname "$0")" || exit 1
PY=${PYTHON:-/Users/shikosu/Documents/IM-1/.venv/bin/python}
V2=${IM1_V2:-/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2}
rc=0
echo "######## carte 10"
env -u IM1_DIR IM1_CARTE=10 PYTHONDONTWRITEBYTECODE=1 $PY scenarios8.py --noyau "$NOYAU" "$@" || rc=1
echo "######## carte v2lv (IM1_DIR=$V2)"
IM1_CARTE=v2lv IM1_DIR=$V2 PYTHONDONTWRITEBYTECODE=1 $PY scenarios8.py --noyau "$NOYAU" "$@" || rc=1
exit $rc
