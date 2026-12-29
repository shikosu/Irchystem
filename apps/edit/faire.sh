#!/bin/sh
# faire.sh DOSSIER : fabrique EDIT.IRX et EDIT.BK2, les deux banques de code de l'éditeur (rapport 16), à copier ensemble.
# Lancé par os/faire.sh (DOSSIER = build/os) ; il faut build/cc.mac et build/as.mac.
cd "$(dirname "$0")/../.." || exit 1
B=$1
CC="build/cc.mac -t 0xC000 -d 0xA000 -I lib -I apps"
R="python3 apps/edit/relie.py"
rm -f $B/EDIT.IRX $B/EDIT.BK2
assemble() {                       # as écrit ses erreurs dans le .sym et peut finir par 0
    build/as.mac -s -I lib -I apps/edit -I $B $B/$1.s $B/$2 > $B/$1.sym && [ -s $B/$2 ] || { cat $B/$1.sym; exit 1; }
}
$CC -s edit1.tete.s -o $B/edit.s apps/edit.c || exit 1
$CC -s edit2.tete.s -o $B/edit2.s apps/edit/banque2.c || exit 1
$R tete1 $B || exit 1
assemble edit EDIT.IRX
$R tete2 $B || exit 1
assemble edit2 EDIT.BK2
$R verifie $B || exit 1
