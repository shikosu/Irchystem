#!/bin/sh
# faire.sh : fabrique le modeleur (rapport 14) dans build/modele/ : MODELE.IRX, PIECE.OBJ, CUBE.OBJ. Ne touche ni à build/os ni à build/carte_sd.
cd "$(dirname "$0")/../.." || exit 1
B=build/modele
mkdir -p $B || exit 1
python3 apps/modele/objets.py $B || exit 1
build/cc.mac -t 0xC000 -d 0xA000 -s irx0.s -I lib -I apps/modele -o $B/modele.s apps/modele/modele.c || exit 1
build/as.mac -s -I lib $B/modele.s $B/MODELE.IRX > $B/modele.sym || exit 1
echo "MODELE.IRX : $(head -1 $B/modele.sym)"
cd $B && shasum -a 256 MODELE.IRX PIECE.OBJ CUBE.OBJ > MODELE.sha256
