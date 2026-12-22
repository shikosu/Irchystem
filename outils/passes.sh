#!/bin/sh
# passes.sh programme.c : cherche quelle optimisation de cc change le résultat (option -x de cc).
B="$(dirname "$0")/../build"
for x in 31 0 1 2 4 8 16 7; do
    "$B/cc.mac" -x $x -I "$B/../lib" -o "$B/passe.s" "$1" && "$B/as.mac" -I "$B/../lib" "$B/passe.s" "$B/passe.imx" >/dev/null && "$B/emu" -n 30000000 "$B/passe.imx" 2>&1 | md5 | sed "s/^/sans $x : /"
done
