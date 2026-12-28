#!/bin/sh
# lancer8r.sh NOYAU.IMX [CARTE ...] : S89, la régression COMPLÈTE de la phase 4 : chaque suite sur chaque carte demandée (défaut : « 10 v2lv » ; « 9 10 v2 v2lv » pour les quatre).
#   Pour chaque carte, l'une après l'autre :
#     tests/noyau/scenarios.py        le noyau (IM1_DIR = build/im1k pour les cartes 9 et 10, la v2 d'IM-1-irchystem pour v2 et v2lv)
#     tests/noyau/mac_essai.py 1 40   le compilateur et l'assembleur du Mac (une fois seulement, sur la première carte)
#     tests/os/scenarios.py           le système (fenêtres, menu, souris, clavier)
#     tests/apps/scenarios6.py        les programmes
#     tests/3d/test_mac.py, scenarios3d.py   la 3D
#     tests/terminal/lancer8.sh       S80 et S81 (les fonctions 36 à 48, 49 à 52)
#     tests/terminal/lancer8t.sh      S82 à S86 (le Terminal et ses commandes)
#     tests/terminal/lancer8e.sh      S87 (l'éditeur)
#     tests/terminal/lancer8d.sh      S88 (les sous-dossiers, /BIN, la carte pleine)
#     tests/terminal/scenarios9.py    S90 à S94 (gif, play, run, Médias ; il lui faut les médias de Téo et GIF, PLAY, FILM.IMX : voir son en-tête)
#     tests/terminal/scenarios10.py   S95 à S99 (Page haut, Tab, jokers, rm, cp et mv qui demandent, flèches)
#     tests/terminal/scenarios11.py   S100 à S103 (éteindre : écran d'arrêt, microSD plus touchée, éditeur modifié, « Quitter », flux d'écriture ouvert, arret())
#     tests/terminal/scenarios12.py   S104 à S111 (la molette : fenêtre sous le pointeur, file, SOU_Z, éditeur, Médias, Terminal, zoom de Lune)
#     tests/terminal/scenarios13.py   S112 à S126 (la carte pleine sans gel : temps, clusters rendus, jamais de refus à tort, microSD changée, montre ; longue : cartes de 7,9 Go)
#     tests/terminal/scenarios14.py   S120 à S129 (GIF.IMX en 65 536 couleurs, rapport 09 §10 ; le GIF.IMX essayé : IM1_GIF, sinon celui d'IM1_MEDIAS, sinon d'IM-1-irchystem)
#   puis un tableau : « 0 » = la suite passe. Les journaux de chaque suite : $LOGS (défaut : tests/terminal/sortie/regression/<carte>/).
#   Code de retour : 0 si toutes les suites passent.
# À lancer dans une COPIE de l'arbre (jamais dans le dépôt lui-même), après « sh os/faire.sh » (et « sh outils/faire.sh » pour build/im1k) :
#   sh tests/terminal/lancer8r.sh build/os/IRCHYS.IMX
#   CARTES="9 10 v2 v2lv" sh tests/terminal/lancer8r.sh build/os/IRCHYS.IMX     (ou : lancer8r.sh build/os/IRCHYS.IMX 9 10 v2 v2lv)
#   SUITES="noyau os apps 3d s8 s8t s8e s8d s9 s10 s11 s12 s13 s14" : ne lancer que certaines suites (défaut : toutes ; « mac » = mac_essai.py).
# Variables : PYTHON (défaut : le Python d'IM-1), IM1_V2 (défaut : build/v2_lignev/im1k_v2 d'IM-1-irchystem), IM1_K (défaut : build/im1k de la copie : les outils des cartes 9 et 10 pour tests/noyau),
#   IRCH_VERSION_ATTENDUE (défaut 0x0E01), IRCH_REF (le build/os d'avant 0x0D01, pour S112b et S125a ; sans lui, temps écrits dans scenarios13.py), FAIRE=1 (refaire outils/faire.sh et os/faire.sh avant), LOGS.
NOYAU=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shift
RACINE=$(cd "$(dirname "$0")/../.." && pwd)
PY=${PYTHON:-/Users/shikosu/Documents/IM-1/.venv/bin/python}
V2=${IM1_V2:-/Users/shikosu/Documents/IM-1-irchystem/build/v2_lignev/im1k_v2}
K=${IM1_K:-$RACINE/build/im1k}
APPS=$(dirname "$NOYAU")
CARTES=${*:-${CARTES:-10 v2lv}}
SUITES=${SUITES:-"mac noyau os apps 3d s8 s8t s8e s8d s9 s10 s11 s12 s13 s14"}
LOGS=${LOGS:-$RACINE/tests/terminal/sortie/regression}
export PYTHONDONTWRITEBYTECODE=1
export IRCH_VERSION_ATTENDUE=${IRCH_VERSION_ATTENDUE:-0x0E01}
rc=0
RESUME=""
PREMIERE=1

veut() { case " $SUITES " in *" $1 "*) return 0 ;; esac; return 1; }

# env_carte CARTE commande... : IM1_CARTE et IM1_DIR (v2, v2lv : la v2 ; 9, 10 : sans IM1_DIR)
env_carte() {
    c=$1
    shift
    case $c in
        v2 | v2lv) IM1_CARTE=$c IM1_DIR=$V2 "$@" ;;
        *) env -u IM1_DIR IM1_CARTE=$c "$@" ;;
    esac
}
# env_noyau CARTE commande... : comme env_carte, mais tests/noyau veut IM1_DIR = build/im1k pour les cartes 9 et 10
env_noyau() {
    c=$1
    shift
    case $c in
        v2 | v2lv) IM1_CARTE=$c IM1_DIR=$V2 "$@" ;;
        *) IM1_CARTE=$c IM1_DIR=$K "$@" ;;
    esac
}
if [ "$FAIRE" = 1 ]; then
    mkdir -p "$LOGS"
    (cd "$RACINE" && IM1_DIR=$K sh outils/faire.sh > "$LOGS/faire_outils.log" 2>&1; echo "outils/faire.sh : $?")
    (cd "$RACINE" && IM1_DIR=$K sh os/faire.sh > "$LOGS/faire_os.log" 2>&1; echo "os/faire.sh : $?")
fi

# Les suites, chacune comme une fonction (lancée dans un sous-shell par « suite »).
r_mac()   { cd "$RACINE" && IM1_DIR=$K "$PY" tests/noyau/mac_essai.py 1 40; }
r_noyau() { cd "$RACINE" && env_noyau $C "$PY" tests/noyau/scenarios.py; }
r_os()    { cd "$RACINE/tests/os" && env_carte $C "$PY" scenarios.py --noyau "$NOYAU"; }
r_apps()  { cd "$RACINE/tests/apps" && env_carte $C "$PY" scenarios6.py --noyau "$NOYAU" --apps "$APPS"; }
r_3dmac() { cd "$RACINE/tests/3d" && env_carte $C "$PY" test_mac.py; }
r_3d()    { cd "$RACINE/tests/3d" && env_carte $C "$PY" scenarios3d.py --noyau "$NOYAU" --apps "$APPS"; }
r_s8()    { cd "$RACINE/tests/terminal" && env_carte $C "$PY" scenarios8.py --noyau "$NOYAU"; }
r_s8t()   {                      # S82 à S86 ; sur les cartes 9 et v2 seulement S85c (la commande « carte »), comme lancer8t.sh
    cd "$RACINE/tests/terminal" || return 1
    case $C in 9 | v2) env_carte $C "$PY" scenarios8t.py --noyau "$NOYAU" --apps "$APPS" S85c ;; *) env_carte $C "$PY" scenarios8t.py --noyau "$NOYAU" --apps "$APPS" ;; esac
}
r_s8e()   { cd "$RACINE/tests/terminal" && env_carte $C "$PY" scenarios8e.py --noyau "$NOYAU" --apps "$APPS"; }
r_s8d()   { cd "$RACINE/tests/terminal" && env_carte $C "$PY" -W ignore scenarios8d.py --noyau "$NOYAU" --apps "$APPS"; }
r_s9()    { cd "$RACINE/tests/terminal" && env_carte $C "$PY" scenarios9.py --noyau "$NOYAU" --apps "$APPS"; }
r_s10()   { cd "$RACINE/tests/terminal" && env_carte $C "$PY" scenarios10.py --noyau "$NOYAU" --apps "$APPS"; }
r_s11()   { cd "$RACINE/tests/terminal" && env_carte $C "$PY" scenarios11.py --noyau "$NOYAU" --apps "$APPS"; }
r_s12()   { cd "$RACINE/tests/terminal" && env_carte $C "$PY" scenarios12.py --noyau "$NOYAU" --apps "$APPS"; }
r_s13()   { cd "$RACINE/tests/terminal" && env_carte $C "$PY" scenarios13.py --noyau "$NOYAU" --apps "$APPS"; }
r_s14()   { cd "$RACINE/tests/terminal" && env_carte $C "$PY" scenarios14.py --noyau "$NOYAU" --apps "$APPS"; }

# suite NOM CARTE JOURNAL fonction : lance (dans un sous-shell), garde le journal, ajoute une ligne au tableau
suite() {
    nom=$1; C=$2; j=$3; f=$4
    echo "######## S89, carte $C : $nom"
    ( "$f" ) > "$j" 2>&1
    r=$?
    tail -n 3 "$j"
    RESUME="$RESUME
$(printf '%-44s %-4s' "$nom, carte $C" "$r")  $(tail -n 1 "$j" | cut -c1-100)"
    [ "$r" = 0 ] || rc=1
}

for c in $CARTES; do
    L=$LOGS/$c
    mkdir -p "$L"
    if veut mac && [ "$PREMIERE" = 1 ]; then suite "tests/noyau/mac_essai.py 1 40" $c "$L/mac.log" r_mac; fi
    PREMIERE=0
    veut noyau && suite "tests/noyau/scenarios.py" $c "$L/noyau.log" r_noyau
    veut os && suite "tests/os/scenarios.py" $c "$L/os.log" r_os
    veut apps && suite "tests/apps/scenarios6.py" $c "$L/apps.log" r_apps
    veut 3d && suite "tests/3d/test_mac.py" $c "$L/3d_mac.log" r_3dmac
    veut 3d && suite "tests/3d/scenarios3d.py" $c "$L/3d.log" r_3d
    veut s8 && suite "S80, S81 (scenarios8.py)" $c "$L/s8.log" r_s8
    veut s8t && suite "S82 à S86 (scenarios8t.py)" $c "$L/s8t.log" r_s8t
    veut s8e && suite "S87 (scenarios8e.py)" $c "$L/s8e.log" r_s8e
    veut s8d && suite "S88 (scenarios8d.py)" $c "$L/s8d.log" r_s8d
    veut s9 && suite "S90 à S94 (scenarios9.py)" $c "$L/s9.log" r_s9
    veut s10 && suite "S95 à S99 (scenarios10.py)" $c "$L/s10.log" r_s10
    veut s11 && suite "S100 à S103 (scenarios11.py)" $c "$L/s11.log" r_s11
    veut s12 && suite "S104 à S111 (scenarios12.py)" $c "$L/s12.log" r_s12
    veut s13 && suite "S112 à S126 (scenarios13.py)" $c "$L/s13.log" r_s13
    veut s14 && suite "S120 à S129 (scenarios14.py)" $c "$L/s14.log" r_s14
done
echo
echo "######## S89, résumé (0 = la suite passe) :$RESUME"
exit $rc
