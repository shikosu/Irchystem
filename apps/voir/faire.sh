#!/bin/sh
# faire.sh : fabrique VOIR.IRX (rapport 25) dans build/voir/. Ne touche ni à build/os ni à build/carte_sd. Les .V3D : apps/voir/v3d.py.
cd "$(dirname "$0")/../.." || exit 1
B=build/voir
mkdir -p $B || exit 1
rm -f $B/VOIR.IRX
build/cc.mac -t 0xC000 -d 0xA000 -s irx0.s -I lib -I apps/modele -I apps/voir -o $B/voir.s apps/voir/voir.c || exit 1
build/as.mac -s -I lib $B/voir.s $B/VOIR.IRX > $B/voir.sym && [ -s $B/VOIR.IRX ] || { cat $B/voir.sym; exit 1; }
head -1 $B/voir.sym
