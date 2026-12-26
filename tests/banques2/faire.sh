#!/bin/sh
# faire.sh : fabrique l'essai à deux banques de code (rapport 16) dans build/banques2/ : DEUXB.IRX et DEUXB.BK2. passage.s vient de apps/modele/.
cd "$(dirname "$0")/../.." || exit 1
S=tests/banques2; B=build/banques2
PARTAGE="f tours"                  # variables de la banque 1 que la banque 2 connaît
mkdir -p $B || exit 1
OPT="-t 0xC000 -d 0xA000 -I lib -I $S -I apps/modele -I $B"
build/cc.mac $OPT -s banque1.s -o $B/b1.s $S/deuxb.c || exit 1
build/as.mac -s -I lib -I $S -I apps/modele $B/b1.s $B/DEUXB.IRX > $B/b1.sym || { cat $B/b1.sym; exit 1; }
: > $B/vars.s
for v in $PARTAGE; do
    a=$(awk -v n=_$v '$2 == n { print $1 }' $B/b1.sym)
    [ -n "$a" ] || { echo "variable $v absente de la banque 1"; exit 1; }
    echo ".equ _$v,0x$a" >> $B/vars.s
done
rm -f $B/DEUXB.BK2
build/cc.mac $OPT -s banque2.s -o $B/b2.s $S/deuxb2.c || exit 1
build/as.mac -s -I lib -I $S -I apps/modele -I $B $B/b2.s $B/DEUXB.BK2 > $B/b2.sym || { cat $B/b2.sym; exit 1; }
[ -s $B/DEUXB.BK2 ] || { echo "banque 2 : erreur d'as"; cat $B/b2.sym; exit 1; }
head -1 $B/b2.sym | grep -q ' 0 de variables' || { echo "la banque 2 a des variables à elle : interdit (rapport 16)"; head -1 $B/b2.sym; exit 1; }
python3 - $B <<'P' || exit 1
import sys
B = sys.argv[1]
t = [[int(l.split()[0], 16) for l in open(f'{B}/b{i}.sym') if l.split()[1:] == ['tab']][0] - 0xC000 for i in (1, 2)]
a, b = (open(f'{B}/DEUXB.{e}', 'rb').read() for e in ('IRX', 'BK2'))
if t[0] != t[1] or a[4:2 + 2 * t[0]] != b[4:2 + 2 * t[0]]:
    sys.exit('les passages des deux banques sont différents')
print('passages identiques :', t[0] - 1, 'mots')
P
echo "banque 1 : $(head -1 $B/b1.sym)"; echo "banque 2 : $(head -1 $B/b2.sym)"
cd $B && shasum -a 256 DEUXB.IRX DEUXB.BK2 > DEUXB.sha256
