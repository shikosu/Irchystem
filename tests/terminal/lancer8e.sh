#!/bin/sh
# lancer8e.sh NOYAU.IMX [S87 | S87a | S87h ...] : le banc S87 de l'éditeur EDIT.IRX (contrat 08 §8, scenarios8e.py), sur la carte 10 puis sur la carte v2lv (celle qu'Irchystem vise).
#   sans nom : tous les scénarios S87a à S87o (S87l : F5 et F6, S87l2 : « edit bonjour.c, cc, bonjour », S87n : lire_banque / ecrire_banque, S87o : carte pleine) ;
#   EDIT.IRX absent de build/os : le banc le dit (« EDIT.IRX absent ») et BLOQUE les scénarios qui l'ouvrent ; S87n ne le demande pas (il demande lib/banques.h).
#   sh tests/terminal/lancer8e.sh --essais : sans émulateur : test_modeles8e.py (l'OCR et les modèles) puis scenarios8e.py --sim (les scénarios contre un éditeur simulé en Python, sim8e.py).
#   sh tests/terminal/lancer8e.sh NOYAU.IMX --faux : le FAUX éditeur (c/EDITFX.c) à la place d'EDIT.IRX : essai de la lecture de l'écran, des touches et de la souris du banc (S87x).
# À lancer dans une COPIE de l'arbre (jamais dans le dépôt lui-même : os/faire.sh et les bancs y écrivent), après « sh os/faire.sh » (qui fait build/os/EDIT.IRX) :
#   sh tests/terminal/lancer8e.sh build/os/IRCHYS.IMX
#   sh tests/terminal/lancer8e.sh build/os/IRCHYS.IMX S87h S87i
# Variables : PYTHON (défaut : le Python d'IM-1), IM1_V2 (défaut : build/v2_lignev/im1k_v2 d'IM-1-irchystem), APPS (le dossier d'EDIT.IRX, défaut : le dossier du noyau),
#   CARTES (défaut « 10 v2lv »), SIM8E_VARIANTES (avec --essais : base0,nowrap,sticky,fin_motif,colle_haut : d'autres lectures du contrat jouées par le simulateur).
# Les résultats : sortie/notes8e.txt (ce que le contrat ne tranche pas, les mesures), sortie/echecs8e.txt ; un code de retour 0 si tous les cas passent.
RACINE=$(cd "$(dirname "$0")/../.." && pwd)
PY=${PYTHON:-/Users/shikosu/Documents/IM-1/.venv/bin/python}
V2=${IM1_V2:-/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2}
export PYTHONDONTWRITEBYTECODE=1
rc=0

if [ "$1" = "--essais" ]; then
    cd "$RACINE/tests/terminal" || exit 1
    $PY test_modeles8e.py || rc=1
    $PY scenarios8e.py --sim || rc=1
    exit $rc
fi

NOYAU=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shift
APPS=${APPS:-$(dirname "$NOYAU")}
OPT=""
NOMS=""
for a in "$@"; do
    case $a in
        --faux) OPT="$OPT --faux" ;;
        *) NOMS="$NOMS $a" ;;
    esac
done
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
    env_carte $c $PY scenarios8e.py --noyau "$NOYAU" --apps "$APPS" $OPT $NOMS || rc=1
done
exit $rc
