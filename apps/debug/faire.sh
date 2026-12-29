#!/bin/sh
# faire.sh DOSSIER : fabrique DEBUG.IRX et DEBUG.BK2, les deux banques de code du débogueur (rapport 16), à copier ensemble.
# Lancé par os/faire.sh (DOSSIER = build/os) ; il faut build/cc.mac et build/as.mac.
cd "$(dirname "$0")/../.." || exit 1
B=$1
CC="build/cc.mac -t 0xC000 -d 0xA000 -I lib -I apps"
R="python3 apps/debug/relie.py"
rm -f $B/DEBUG.IRX $B/DEBUG.BK2
assemble() {                       # as écrit ses erreurs dans le .sym et peut finir par 0
    build/as.mac -s -I lib -I apps/debug -I $B $B/$1.s $B/$2 > $B/$1.sym && [ -s $B/$2 ] || { cat $B/$1.sym; exit 1; }
}
$CC -s debug1.tete.s -o $B/debug.s apps/debug.c || exit 1
$CC -s debug2.tete.s -o $B/debug2.s apps/debug/banque2.c || exit 1
$R tete1 $B || exit 1
assemble debug DEBUG.IRX
$R tete2 $B || exit 1
assemble debug2 DEBUG.BK2
$R verifie $B || exit 1
