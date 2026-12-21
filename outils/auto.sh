#!/bin/sh
# auto.sh : cc et as se recompilent eux-mêmes dans build/emu ; les fichiers doivent être identiques à
# ceux produits par les versions du Mac. (La preuve avec le vrai moniteur : outils/test_auto.py.)
cd "$(dirname "$0")/.." && mkdir -p build/auto && cd build/auto || exit 1
cp ../../cc/*.c ../../lib/* .
for p in as cc; do
    ../cc.mac $p.c $p.s && ../as.mac -s $p.s $p.imx > $p.sym || exit 1
    echo "$p : $(head -1 $p.sym)"
done
for p in as cc; do
    echo "--- $p.c -> $p.s"; ../emu -v -n 4000000000 -p cc.sym cc.imx $p.c $p.s2 2>&1 | head -${L:-1}; cmp $p.s $p.s2 && echo "texte identique"
    echo "--- $p.s -> $p.imx"; ../emu -v -n 4000000000 -p as.sym as.imx $p.s $p.im2 2>&1 | head -${L:-2}; cmp $p.imx $p.im2 && echo "programme identique"
done
# Les programmes de tests/c/ compilés par le cc de l'IM-1 (dans build/emu) : même texte que sur le Mac.
cp ../../tests/c/*.c ../../tests/c/*.h .
n=0; d=0
for f in ../../tests/c/*.c; do
    b=$(basename $f .c)
    cp $f t.c; rm -f t_mac.s t_im1.s           # noms 8.3 sur l'IM-1
    ../cc.mac t.c t_mac.s >/dev/null 2>&1; ../emu -n 400000000 cc.imx t.c t_im1.s >/dev/null 2>&1
    n=$((n + 1)); [ -s t_mac.s ] && cmp -s t_mac.s t_im1.s || { d=$((d + 1)); echo "DIFFERENT : $b"; }
done
echo "tests/c compilés par le cc de l'IM-1 : $n, différents : $d"
