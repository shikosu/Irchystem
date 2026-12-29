#!/bin/sh
# faire.sh : fabrique le gestionnaire de fichiers (rapport 34) dans le dossier $1 (défaut build/os) : FICHIERS.IRX et FICHIERS.BK2,
# ses deux banques de code (rapport 16), à copier ensemble à la racine de la carte. Appelé par os/faire.sh.
cd "$(dirname "$0")/../.." || exit 1
B=${1:-build/os}
CC="build/cc.mac -t 0xC000 -I lib -I apps/fichiers"
R="python3 apps/fichiers/relie.py"
mkdir -p $B || exit 1
rm -f $B/FICHIERS.IRX $B/FICHIERS.BK2
assemble() {                       # as écrit ses erreurs dans le .sym et peut finir par 0
    build/as.mac -s -I lib -I apps/modele -I $B $B/$1.s $B/$2 > $B/$1.sym && [ -s $B/$2 ] || { cat $B/$1.sym; exit 1; }
}
$R tetes $B || exit 1
$CC -d 0xA000 -s banque1.s -I $B -o $B/fichiers.s apps/fichiers.c || exit 1
assemble fichiers FICHIERS.IRX
$CC -d 0xBF00 -s banque2.s -I $B -o $B/fichiers2.s apps/fichiers/banque2.c || exit 1
$R adresses $B || exit 1
assemble fichiers2 FICHIERS.BK2
$R verifie $B || exit 1
