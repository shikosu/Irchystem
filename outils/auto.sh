#!/bin/sh
# auto.sh : cc et as se recompilent eux-mêmes dans build/emu ; les fichiers doivent être identiques à
# ceux produits par les versions du Mac. (La preuve avec le vrai moniteur : outils/test_auto.py.)
# p.imx : cc et as compilés pour le nouveau cœur (ISA v1.2) ; p_a.imx : compilés avec cc -a, pour l'ancien
# cœur (im1emu.py, test_auto.py). Les deux écrivent le même texte, en ISA v1.2 par défaut.
cd "$(dirname "$0")/.." && mkdir -p build/auto && cd build/auto || exit 1
cp ../../cc/*.c ../../lib/* .
for p in as cc; do
    ../cc.mac $p.c && ../as.mac -s $p.s $p.imx > $p.sym || exit 1
    ../cc.mac -a -o ${p}_a.s $p.c && ../as.mac -s ${p}_a.s ${p}_a.imx > ${p}_a.sym || exit 1
    echo "$p : $(head -1 $p.sym) ; avec -a : $(head -1 ${p}_a.sym)"
done
for p in as cc; do
    echo "--- $p.c -> $p.s"; ../emu -v -n 4000000000 -p cc.sym cc.imx -o $p.s2 $p.c 2>&1 | head -${L:-1}; cmp $p.s $p.s2 && echo "texte identique"
    echo "--- $p.s -> $p.imx"; ../emu -v -n 4000000000 -p as.sym as.imx $p.s $p.im2 2>&1 | head -${L:-2}; cmp $p.imx $p.im2 && echo "programme identique"
done
# Les versions -a sur l'ancien cœur (emu -a) : même texte, même programme.
for p in as cc; do
    echo "--- $p.c -> $p.s (cc_a, emu -a)"; ../emu -a -v -n 4000000000 cc_a.imx -o $p.s3 $p.c 2>&1 | head -${L:-1}; cmp $p.s $p.s3 && echo "texte identique"
    echo "--- $p.s -> $p.imx (as_a, emu -a)"; ../emu -a -v -n 4000000000 as_a.imx $p.s $p.im3 2>&1 | head -${L:-1}; cmp $p.imx $p.im3 && echo "programme identique"
done
# Les programmes de tests/c/ compilés par le cc de l'IM-1 (dans build/emu) : même texte que sur le Mac.
cp ../../tests/c/*.c ../../tests/c/*.h .
n=0; d=0
for f in ../../tests/c/*.c; do
    b=$(basename $f .c)
    cp $f t.c; rm -f t_mac.s t_im1.s           # noms 8.3 sur l'IM-1
    ../cc.mac -o t_mac.s t.c >/dev/null 2>&1; ../emu -n 400000000 cc.imx -o t_im1.s t.c >/dev/null 2>&1
    n=$((n + 1)); [ -s t_mac.s ] && cmp -s t_mac.s t_im1.s || { d=$((d + 1)); echo "DIFFERENT : $b"; }
done
echo "tests/c compilés par le cc de l'IM-1 : $n, différents : $d"
