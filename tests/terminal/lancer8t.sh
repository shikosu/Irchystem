#!/bin/sh
# lancer8t.sh NOYAU.IMX [S82 | S83a | S85c ... | S89] : les bancs S82 à S86 du Terminal (contrat 08 §8) et la régression S89.
#   sans nom, ou des noms S82..S86 : scénarios8t.py sur la carte 10 puis sur la carte v2lv (celle qu'Irchystem vise) ; S85c (la commande « carte ») en plus sur les cartes 9 et v2,
#       pour avoir les QUATRE textes (§8 S85) ;
#   S89 : la régression, chaque suite sur les cartes de $CARTES (défaut « 10 v2lv » ; « 9 10 v2 v2lv » pour les quatre) :
#       tests/os/scenarios.py, tests/apps/scenarios6.py, tests/noyau/scenarios.py (les cartes de ce banc se règlent par IM1_CARTE), tests/terminal/scenarios8.py (S80 et S81),
#       et une fois tests/noyau/mac_essai.py ; un tableau à la fin (0 = la suite passe).
# À lancer dans une COPIE de l'arbre (jamais dans le dépôt lui-même : os/faire.sh et les bancs y écrivent), après « sh os/faire.sh » :
#   sh tests/terminal/lancer8t.sh build/os/IRCHYS.IMX
#   sh tests/terminal/lancer8t.sh build/os/IRCHYS.IMX S89
# Variables : PYTHON (défaut : le Python d'IM-1), IM1_V2 (défaut : build/v2_lignev/im1k_v2 d'IM-1-irchystem), CARTES (pour S89), IRCH_VERSION_ATTENDUE (S80, S81 : défaut 0x0D01),
#   IRCH_LIMITE_SORTIE (S82b : la limite de la sortie gardée en mémoire d'un programme lancé et redirigé, défaut 8000).
NOYAU=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shift
RACINE=$(cd "$(dirname "$0")/../.." && pwd)
PY=${PYTHON:-/Users/shikosu/Documents/IM-1/.venv/bin/python}
V2=${IM1_V2:-/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2}
export PYTHONDONTWRITEBYTECODE=1
rc=0

# env_carte CARTE commande... : IM1_CARTE et IM1_DIR comme les bancs les veulent (9 et 10 : sans IM1_DIR ; v2 et v2lv : la v2 d'IM-1-irchystem)
env_carte() {
    c=$1
    shift
    case $c in
        v2 | v2lv) IM1_CARTE=$c IM1_DIR=$V2 "$@" ;;
        *) env -u IM1_DIR IM1_CARTE=$c "$@" ;;
    esac
}

if [ "$1" = "S89" ]; then
    CARTES=${CARTES:-10 v2lv}
    RESUME=""
    note() { RESUME="$RESUME
$1 : $2"; [ "$2" = 0 ] || rc=1; }
    for c in $CARTES; do
        echo "######## S89, carte $c : tests/os"
        (cd "$RACINE/tests/os" && env_carte $c $PY scenarios.py --noyau "$NOYAU"); note "tests/os, carte $c" $?
        echo "######## S89, carte $c : tests/apps/scenarios6.py"
        (cd "$RACINE/tests/apps" && env_carte $c $PY scenarios6.py --noyau "$NOYAU" --apps "$(dirname "$NOYAU")"); note "tests/apps/scenarios6.py, carte $c" $?
        echo "######## S89, carte $c : tests/noyau/scenarios.py"
        (cd "$RACINE" && env_carte $c $PY tests/noyau/scenarios.py); note "tests/noyau/scenarios.py, carte $c" $?
        echo "######## S89, carte $c : S80 et S81 (tests/terminal/scenarios8.py)"
        (cd "$RACINE/tests/terminal" && env_carte $c $PY scenarios8.py --noyau "$NOYAU"); note "S80 et S81, carte $c" $?
    done
    echo "######## S89 : tests/noyau/mac_essai.py"
    (cd "$RACINE" && $PY tests/noyau/mac_essai.py); note "tests/noyau/mac_essai.py" $?
    echo
    echo "######## S89, résumé (0 = la suite passe) :$RESUME"
    exit $rc
fi

cd "$RACINE/tests/terminal" || exit 1
NOMS="$*"
echo "######## carte 10"
env_carte 10 $PY scenarios8t.py --noyau "$NOYAU" --apps "$(dirname "$NOYAU")" $NOMS || rc=1
echo "######## carte v2lv (IM1_DIR=$V2)"
env_carte v2lv $PY scenarios8t.py --noyau "$NOYAU" --apps "$(dirname "$NOYAU")" $NOMS || rc=1
if [ -z "$NOMS" ] || echo " $NOMS " | grep -q " S85"; then
    for c in 9 v2; do
        echo "######## carte $c : S85c (la commande carte)"
        env_carte $c $PY scenarios8t.py --noyau "$NOYAU" --apps "$(dirname "$NOYAU")" S85c || rc=1
    done
fi
exit $rc
