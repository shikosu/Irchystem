#!/bin/sh
# faire.sh : fabrique le modeleur (rapports 14 à 28) dans build/modele/ : MODELE.IRX, MODELE.BK2, .BK3 et .BK4 (ses quatre banques de code,
# à copier ensemble), PIECE.OBJ, CUBE.OBJ. Ne touche ni à build/os ni à build/carte_sd.
cd "$(dirname "$0")/../.." || exit 1
B=build/modele
CC="build/cc.mac -t 0xC000 -I lib -I apps/modele"
R="python3 apps/modele/relie.py"
mkdir -p $B || exit 1
rm -f $B/MODELE.IRX $B/MODELE.BK2 $B/MODELE.BK3 $B/MODELE.BK4
assemble() {                       # as écrit ses erreurs dans le .sym et peut finir par 0
    build/as.mac -s -I lib -I apps/modele -I $B $B/$1.s $B/$2 > $B/$1.sym && [ -s $B/$2 ] || { cat $B/$1.sym; exit 1; }
}
python3 apps/modele/objets.py $B || exit 1
$R tetes $B || exit 1
$CC -d 0xA000 -s banque1.s -o $B/modele.s apps/modele/modele.c || exit 1
assemble modele MODELE.IRX
for n in 2 3 4; do
    $CC -d 0xA000 -s banque$n.s -o $B/modele$n.s apps/modele/banque$n.c || exit 1
    Z=$($R adresses $B $n) || { echo "$Z"; exit 1; }
    $CC -d $Z -s banque$n.s -o $B/modele$n.s apps/modele/banque$n.c || exit 1
    assemble modele$n MODELE.BK$n
done
$R verifie $B || exit 1
cd $B && shasum -a 256 MODELE.IRX MODELE.BK2 MODELE.BK3 MODELE.BK4 PIECE.OBJ CUBE.OBJ > MODELE.sha256
