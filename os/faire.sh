#!/bin/sh
# faire.sh : fabrique Irchystem dans build/os/ (rapport 05 §11) :
#   IRCHYS.IMX     le noyau (os/noyau.c et ce qu'il inclut), en 0x1000
#   *.IRX          les programmes de apps/ (et ceux des essais, tests/noyau/progs/), en 0xC000 (code) et 0xA000 (données)
#   DEMARRE.TXT    os/demarre.txt, en Latin-1
#   irchys.img     une image de carte SD FAT32 avec tout cela (outils d'IM-1 : fs_test_util, fat_img)
# Il faut build/cc.mac et build/as.mac (sh outils/faire.sh). IM1_DIR : la copie d'IM-1 (défaut build/im1k).
cd "$(dirname "$0")/.." || exit 1
B=build/os
mkdir -p $B || exit 1
CC=build/cc.mac
AS=build/as.mac
$CC -t 0x1000 -s crt0_noyau.s -I os -I lib -o $B/noyau.s os/noyau.c || exit 1
$AS -s -I os -I lib $B/noyau.s $B/IRCHYS.IMX > $B/noyau.sym || exit 1
head -1 $B/noyau.sym
for c in apps/*.c tests/noyau/progs/*.c; do
    n=$(basename $c .c)
    N=$(echo $n | tr a-z A-Z)
    $CC -t 0xC000 -d 0xA000 -s irx0.s -I lib -o $B/$n.s $c || exit 1
    $AS -s -I lib $B/$n.s $B/$N.IRX > $B/$n.sym || exit 1
    echo "$N.IRX : $(head -1 $B/$n.sym)"
done
iconv -f UTF-8 -t LATIN1 os/demarre.txt > $B/DEMARRE.TXT || exit 1
PY=${PYTHON:-/Users/shikosu/Documents/IM-1/.venv/bin/python}
PYTHONDONTWRITEBYTECODE=1 $PY os/carte_sd.py $B/irchys.img $B/IRCHYS.IMX $B/DEMARRE.TXT $B/*.IRX
