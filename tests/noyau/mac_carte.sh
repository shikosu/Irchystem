#!/bin/sh
# mac_carte.sh [GRAINES [OPERATIONS]] : os/fat.c sur le Mac (rapport 18) : mac_carte.c compilé, puis des suites au hasard sur sept géométries de
# carte ; à la fin de chacune, fsck.fat -n. Défaut : 5 graines de 1 500 opérations. Rend 0 si tout passe.
N=${2:-1500}
cd "$(dirname "$0")/../.." && mkdir -p build/os || exit 1
PATH=/opt/homebrew/sbin:/opt/homebrew/bin:$PATH
B=build/os
clang -std=gnu99 -O1 -g -fsanitize=address,undefined -Wall -Wno-parentheses -Wno-deprecated-declarations -I os -I lib -o $B/mac_carte tests/noyau/mac_carte.c || exit 1
rc=0
for g in $(seq 1 "${1:-5}"); do
    # taille en Ko, secteurs par cluster, copies de la FAT, clusters libres
    for c in "8192 1 2 60" "8192 1 1 25" "40960 8 2 40" "65536 8 2 3" "65536 64 2 12" "131072 128 2 9" "300000 1 2 200"; do
        set -- $c
        rm -f $B/mac_carte.img
        mkfs.fat -C -F 32 -s "$2" -f "$3" -R 32 $B/mac_carte.img "$1" > /dev/null 2>&1 || exit 1
        printf 'graine %s, %s Ko, %s secteur(s) par cluster, %s FAT : ' "$g" "$1" "$2" "$3"
        $B/mac_carte $B/mac_carte.img "$g" "${N:-1500}" "$4" || rc=1
        fsck.fat -n $B/mac_carte.img > $B/mac_carte.txt 2>&1 || { rc=1; echo "ECHEC fsck"; head -20 $B/mac_carte.txt; }
    done
done
rm -f $B/mac_carte.img
echo "ECHECS : $rc"
exit $rc
