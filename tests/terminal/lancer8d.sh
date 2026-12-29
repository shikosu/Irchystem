#!/bin/sh
# lancer8d.sh NOYAU.IMX [S88 | S88a | S88m ...] : les bancs S88 de la phase 4 (contrat 08 : les sous-dossiers, les fonctions 53 à 56, /BIN, la carte pleine T22 ; scenarios8d.py),
#   sur la carte 10 puis sur la carte v2lv (celle qu'Irchystem vise).
#   sans nom : tous les scénarios S88a à S88p ; avec des noms : ceux dont le nom commence ainsi (S88h prend S88h et S88h2).
#   sh tests/terminal/lancer8d.sh --essais : sans émulateur : test_modeles8d.py (les oracles : lecture de la FAT, « . » et « .. », modèle du système de fichiers, carte presque pleine)
#       puis scenarios8d.py --images (chaque carte de départ est faite avec mtools et relue avec ces oracles ; toutes les touches tapées existent au clavier).
#   sh tests/terminal/lancer8d.sh --liste : la liste des scénarios.
# À lancer dans une COPIE de l'arbre (jamais dans le dépôt lui-même : os/faire.sh et les bancs y écrivent), après « sh os/faire.sh » (build/os : IRCHYS.IMX, TERMINAL.IRX,
#   les programmes de /BIN : WC HEAD TAIL GREP HEXDUMP DF CP MV HEURE AIDE, EDIT.IRX, AIDE.TXT ; CC.IMX et AS.IMX : build/cc_im1.imx, build/as_im1.imx) :
#   sh tests/terminal/lancer8d.sh build/os/IRCHYS.IMX
#   sh tests/terminal/lancer8d.sh build/os/IRCHYS.IMX S88a S88i
# Variables : PYTHON (défaut : le Python d'IM-1), IM1_V2 (défaut : build/v2_lignev/im1k_v2 d'IM-1-irchystem), APPS (le dossier des .IRX, défaut : le dossier du noyau),
#   CARTES (défaut « 10 v2lv »), IRCH_VERSION_ATTENDUE (défaut 0x0F02 : version() de la phase 4),
#   IRCH_ALEA (les graines de S88k, séparées par des virgules, défaut 11,12), IRCH_ALEA_N (le nombre d'opérations par graine, défaut 120).
# Les résultats : sortie/notes8d.txt (ce que le contrat ne tranche pas, les mesures), sortie/echecs8d.txt ; un code de retour 0 si tous les cas passent.
RACINE=$(cd "$(dirname "$0")/../.." && pwd)
PY=${PYTHON:-/Users/shikosu/Documents/IM-1/.venv/bin/python}
V2=${IM1_V2:-/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2}
export PYTHONDONTWRITEBYTECODE=1
export IRCH_VERSION_ATTENDUE=${IRCH_VERSION_ATTENDUE:-0x0F02}
rc=0

case "$1" in
    --essais)
        cd "$RACINE/tests/terminal" || exit 1
        $PY -W ignore test_modeles8d.py || rc=1
        $PY scenarios8d.py --images --apps "${APPS:-$RACINE/build/os}" || rc=1
        exit $rc ;;
    --liste)
        cd "$RACINE/tests/terminal" || exit 1
        exec $PY scenarios8d.py --liste ;;
esac

NOYAU=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shift
APPS=${APPS:-$(dirname "$NOYAU")}
CARTES=${CARTES:-10 v2lv}

# env_carte CARTE commande... : IM1_CARTE et IM1_DIR comme les bancs les veulent (9 et 10 : sans IM1_DIR ; v2 et v2lv : la v2 d'IM-1-irchystem)
env_carte() {
    c=$1
    shift
    case $c in
        v2 | v2lv) IM1_CARTE=$c IM1_DIR=$V2 "$@" ;;
        *) env -u IM1_DIR IM1_CARTE=$c "$@" ;;
    esac
}

cd "$RACINE/tests/terminal" || exit 1
for c in $CARTES; do
    echo "######## carte $c"
    env_carte $c $PY -W ignore scenarios8d.py --noyau "$NOYAU" --apps "$APPS" "$@" || rc=1
done
exit $rc
