#!/bin/sh
# faire.sh : fabrique le prototype 3D du rapport 12 dans build/proto3d/MODELE.IRX. Ne touche ni à build/os ni à build/carte_sd.
# attendu.h (les sommes de contrôle) vient de l'émulateur : essai.py le refait quand le dessin change.
cd "$(dirname "$0")/../.." || exit 1
B=build/proto3d
mkdir -p $B || exit 1
python3 apps/proto3d/forme.py $B/forme.h || exit 1
build/cc.mac -t 0xC000 -d 0xA000 -s irx0.s -I lib -I $B -I apps/proto3d -o $B/modele.s apps/proto3d/modele.c || exit 1
build/as.mac -s -I lib $B/modele.s $B/MODELE.IRX > $B/modele.sym || exit 1
echo "MODELE.IRX : $(head -1 $B/modele.sym)"
