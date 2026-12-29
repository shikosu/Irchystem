#!/bin/sh
# Construit cc et as (et ccg et asg, ceux du débogueur, rapport 38) pour le Mac, et l'émulateur rapide des tests, dans build/.
#   sh outils/faire.sh          avec les vérifications de clang (débordements de tableaux…)
#   sh outils/faire.sh vite     optimisé
cd "$(dirname "$0")/.." && mkdir -p build || exit 1
if [ "$1" = vite ]; then O="-O2"; else O="-O1 -g -fsanitize=address,undefined"; fi
clang -std=gnu99 $O -Wall -Wno-parentheses -o build/cc.mac cc/cc.c &&
clang -std=gnu99 $O -Wall -Wno-parentheses -o build/as.mac cc/as.c &&
clang -std=gnu99 $O -Wall -Wno-parentheses -o build/ccg.mac cc/ccg.c &&
clang -std=gnu99 $O -Wall -Wno-parentheses -o build/asg.mac cc/asg.c &&
clang -std=gnu99 -O2 -Wall -Wno-parentheses -o build/emu outils/emu.c
