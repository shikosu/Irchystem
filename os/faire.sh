#!/bin/sh
# faire.sh : fabrique Irchystem dans build/os/ (rapport 05 §11) :
#   IRCHYS.IMX     le noyau (os/noyau.c et ce qu'il inclut), en 0x1000
#   TERMINAL.BK2   la 2e banque de code du Terminal (rapport 16), à la racine à côté de TERMINAL.IRX
#   FICHIERS.BK2   la deuxième banque de code de FICHIERS.IRX (rapport 34)
#   DESSIN.BK2     la deuxième banque de code de DESSIN.IRX (rapport 36 §3)
#   EDIT.BK2       la 2e banque de code de l'éditeur, à la racine à côté de EDIT.IRX
#   DEBUG.BK2      la 2e banque de code du débogueur, à la racine à côté de DEBUG.IRX (rapport 38)
#   *.IRX          les programmes de apps/ (et ceux des essais, tests/noyau/progs/), en 0xC000 (code) et 0xA000 (données)
#   BIN/*.IRX      les programmes texte de apps/bin/ (wc, grep, cp, ps, mkdir...) : le dossier /BIN de la carte (rapport 08, choix T21). Le menu
#                  du fond ne les montre pas ; le Terminal cherche NOM.IRX dans le dossier courant, puis /BIN, puis la racine.
#   DEMARRE.TXT    os/demarre.txt, en Latin-1
#   AIDE.TXT       os/aide.txt, en Latin-1 (s'il existe) : l'aide détaillée du Terminal (rapport 08 §4.5)
#   irchys.img     une image de carte SD FAT32 avec tout cela, plus CC.IMX, AS.IMX, CCG.IMX, ASG.IMX (ceux du débogueur) et les fichiers de lib/ dont ils
#                  ont besoin pour faire un .IRX depuis le Terminal (rapport 06 §3) (outils d'IM-1 : fs_test_util, fat_img) ;
#                  des .IRX y sont dans /ESSAIS et /JEUX (os/ranger.sh, rapport 33 §2), mais tous à la même place dans build/os/
# Il faut build/cc.mac et build/as.mac (sh outils/faire.sh). build/cc_im1.imx et build/as_im1.imx (cc et as pour
# l'IM-1, ISA v1.2) sont refaits ici depuis cc/ quand une source est plus récente. IM1_DIR : la copie d'IM-1
# (défaut build/im1k).
cd "$(dirname "$0")/.." || exit 1
B=build/os
mkdir -p $B || exit 1
CC=build/cc.mac
AS=build/as.mac
for p in cc as ccg asg; do             # ccg et asg : ceux du débogueur (rapport 38 §2)
    if [ ! -f build/${p}_im1.imx ] || [ -n "$(find cc lib -newer build/${p}_im1.imx -type f | head -1)" ]; then
        $CC -I cc -I lib -o $B/${p}_im1.s cc/$p.c || exit 1
        $AS -s -I lib $B/${p}_im1.s build/${p}_im1.imx > $B/${p}_im1.sym || exit 1
        echo "${p}_im1.imx refait : $(head -1 $B/${p}_im1.sym)"
    fi
done
$CC -t 0x1000 -s crt0_noyau.s -I os -I lib -o $B/noyau.s os/noyau.c || exit 1
$AS -s -I os -I lib $B/noyau.s $B/IRCHYS.IMX > $B/noyau.sym || exit 1
head -1 $B/noyau.sym
for c in apps/*.c tests/noyau/progs/*.c; do
    n=$(basename $c .c)
    N=$(echo $n | tr a-z A-Z)
    [ $n = terminal ] && continue          # deux banques de code : apps/term/faire.sh, plus bas
    [ $n = fichiers ] && continue      # deux banques de code : apps/fichiers/faire.sh
    [ $n = dessin ] && continue        # deux banques de code : apps/dessin/faire.sh
    [ $n = edit ] && continue              # deux banques de code : apps/edit/faire.sh, plus bas
    [ $n = debug ] && continue             # deux banques de code : apps/debug/faire.sh, plus bas
    $CC -t 0xC000 -d 0xA000 -s irx0.s -I lib -I apps -o $B/$n.s $c || exit 1
    $AS -s -I lib $B/$n.s $B/$N.IRX > $B/$n.sym || exit 1
    echo "$N.IRX : $(head -1 $B/$n.sym)"
done
sh apps/term/faire.sh $B || exit 1     # TERMINAL.IRX et TERMINAL.BK2 (rapport 16)
# le gestionnaire de fichiers (rapport 34) : FICHIERS.IRX et sa deuxième banque de code FICHIERS.BK2
sh apps/fichiers/faire.sh $B || exit 1
# Dessin (rapport 36 §3) : DESSIN.IRX et sa deuxième banque de code DESSIN.BK2
sh apps/dessin/faire.sh $B || exit 1
sh apps/edit/faire.sh $B || exit 1     # EDIT.IRX et EDIT.BK2 (rapport 16)
sh apps/debug/faire.sh $B || exit 1    # DEBUG.IRX et DEBUG.BK2 (rapport 38)
# la visionneuse 3D et le modeleur (rapports 25, 14 à 24 et 28_modeleur_512), fabriqués à part, et deux objets d'exemple dans /OBJETS
sh apps/voir/faire.sh > /dev/null && cp build/voir/VOIR.IRX $B/ || exit 1
sh apps/modele/faire.sh > /dev/null && cp build/modele/MODELE.IRX build/modele/MODELE.BK2 build/modele/MODELE.BK3 build/modele/MODELE.BK4 $B/ || exit 1
# les programmes texte de apps/bin/ : build/os/BIN/N.IRX, mis dans /BIN de la carte (plus à la racine : on enlève ceux d'avant)
rm -rf $B/BIN
mkdir -p $B/BIN || exit 1
for c in apps/bin/*.c; do
    n=$(basename $c .c)
    N=$(echo $n | tr a-z A-Z)
    rm -f $B/$N.IRX
    $CC -t 0xC000 -d 0xA000 -s irx0.s -I lib -I apps -o $B/$n.s $c || exit 1
    $AS -s -I lib $B/$n.s $B/BIN/$N.IRX > $B/$n.sym || exit 1
    echo "BIN/$N.IRX : $(head -1 $B/$n.sym)"
done
iconv -f UTF-8 -t LATIN1 os/demarre.txt > $B/DEMARRE.TXT || exit 1
# AIDE.TXT : l'aide détaillée du Terminal (rapport 08 §4.5), en Latin-1 comme DEMARRE.TXT ; absente tant que le lot 2B ne l'a pas écrite
AIDE=
rm -f $B/AIDE.TXT
if [ -f os/aide.txt ]; then
    iconv -f UTF-8 -t LATIN1 os/aide.txt > $B/AIDE.TXT || exit 1
    AIDE=$B/AIDE.TXT
fi
PY=${PYTHON:-/Users/shikosu/Documents/IM-1/.venv/bin/python}
# les programmes du moniteur que le Terminal lance en plein écran (rapport 09) : GIF.IMX, PLAY.IMX, FILM.IMX d'IM-1 (branche irchystem)
MEDIAS=$(for n in GIF PLAY FILM; do echo ${IM1_MEDIAS:-$HOME/Documents/IM-1-irchystem/exemples}/$n.IMX; done)
LIB=$(for f in lib/*.h lib/*.c lib/*.s; do echo $f; done)
BIN=$(for f in $B/BIN/*.IRX; do echo BIN/$(basename $f)=$f; done)
. os/ranger.sh
IRX=$(for f in $B/*.IRX; do n=$(basename $f); echo $(range $n)$n=$f; done)
PYTHONDONTWRITEBYTECODE=1 $PY os/carte_sd.py $B/irchys.img $B/IRCHYS.IMX $B/DEMARRE.TXT $AIDE $IRX $B/*.BK[234] EXEMPLE.SH=apps/exemples/EXEMPLE.SH \
    OBJETS/PIECE.OBJ=build/modele/PIECE.OBJ OBJETS/CUBE.OBJ=build/modele/CUBE.OBJ \
    CC.IMX=build/cc_im1.imx AS.IMX=build/as_im1.imx CCG.IMX=build/ccg_im1.imx ASG.IMX=build/asg_im1.imx $MEDIAS $LIB $BIN
