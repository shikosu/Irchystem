#!/bin/sh
# faire.sh DOSSIER : fabrique TERMINAL.IRX et TERMINAL.BK2, les deux banques de code du Terminal (rapport 16), à copier ensemble.
# Lancé par os/faire.sh (DOSSIER = build/os) ; il faut build/cc.mac et build/as.mac.
cd "$(dirname "$0")/../.." || exit 1
B=$1
CC="build/cc.mac -t 0xC000 -d 0xA000 -I lib -I apps"
R="python3 apps/term/relie.py"
rm -f $B/TERMINAL.IRX $B/TERMINAL.BK2
assemble() {                       # as écrit ses erreurs dans le .sym et peut finir par 0
    build/as.mac -s -I lib -I apps/term -I $B $B/$1.s $B/$2 > $B/$1.sym && [ -s $B/$2 ] || { cat $B/$1.sym; exit 1; }
}
$CC -s term1.tete.s -o $B/terminal.s apps/terminal.c || exit 1
$CC -s term2.tete.s -o $B/terminal2.s apps/term/banque2.c || exit 1
$R tete1 $B || exit 1
assemble terminal TERMINAL.IRX
$R tete2 $B || exit 1
assemble terminal2 TERMINAL.BK2
$R verifie $B || exit 1
