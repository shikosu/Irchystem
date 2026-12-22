#!/bin/sh
# faire.sh : compile les exemples de apps/exemples/ (comme os/faire.sh le fait pour apps/*.c) et fait une carte SD d'essai :
#   build/exemples/SUIVRE.IRX, CUBE3D.IRX   les programmes
#   build/exemples/exemples.img             le noyau (build/os/IRCHYS.IMX) et ces deux programmes, lancés au démarrage par DEMARRE.TXT
# Il faut build/cc.mac et build/as.mac (sh outils/faire.sh) et le noyau (sh os/faire.sh).
cd "$(dirname "$0")/../.." || exit 1
B=build/exemples
mkdir -p $B || exit 1
for c in apps/exemples/*.c; do
    n=$(basename $c .c)
    N=$(echo $n | tr a-z A-Z)
    build/cc.mac -t 0xC000 -d 0xA000 -s irx0.s -I lib -I apps -o $B/$n.s $c || exit 1
    build/as.mac -s -I lib $B/$n.s $B/$N.IRX > $B/$n.sym || exit 1
    echo "$N.IRX : $(head -1 $B/$n.sym)"
done
printf 'Suivre=SUIVRE.IRX\nCube=CUBE3D.IRX\n' > $B/DEMARRE.TXT
PY=${PYTHON:-/Users/shikosu/Documents/IM-1/.venv/bin/python}
PYTHONDONTWRITEBYTECODE=1 $PY os/carte_sd.py $B/exemples.img build/os/IRCHYS.IMX $B/DEMARRE.TXT $B/*.IRX
