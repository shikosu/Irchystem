#!/bin/sh
# carte_mac.sh : prépare build/carte_sd/, les fichiers à copier sur la vraie microSD de l'IM-1 (fiches d'essai), et leurs empreintes
# build/carte_sd.sha256. À lancer après « sh os/faire.sh ». Le contenu d'avant est gardé dans build/carte_sd.ancien.
#   racine : IRCHYS.IMX, DEMARRE.TXT, AIDE.TXT, les .IRX de build/os (programmes à fenêtre, Terminal, éditeur), les .BK2 (leurs deuxièmes banques de code), CC.IMX, AS.IMX,
#            GIF.IMX, PLAY.IMX, FILM.IMX (plein écran, rapport 09 ; il faut CE GIF.IMX-là : un plus vieux écraserait le noyau),
#            les fichiers de lib/ en majuscules (pour compiler sur la carte), SUIVRE.C (l'exemple des fiches), EXEMPLE.SH ;
#   BIN/   : les programmes texte de build/os/BIN (rapport 08, choix T21) ;
#   ESSAIS/, JEUX/ : les .IRX que os/ranger.sh y met (rapport 33 §2). Ils étaient à la racine : sur une microSD déjà faite, il faut les en
#            enlever, sinon le menu du fond les montre deux fois (la liste est écrite à la fin). Eux seuls.
# Les noms sont en majuscules 8.3 : le Mac n'ajoute pas de nom long, que le moniteur ne lirait pas.
cd "$(dirname "$0")/.." || exit 1
B=build/os
D=build/carte_sd
if [ ! -f $B/IRCHYS.IMX ] || [ ! -d $B/BIN ]; then echo "il manque $B/IRCHYS.IMX ou $B/BIN : lance d'abord sh os/faire.sh"; exit 1; fi
if [ -d "$D" ]; then
    rm -rf "${D:?}.ancien"
    mv "$D" "$D.ancien" || exit 1
fi
mkdir -p "$D/BIN" || exit 1
cp $B/IRCHYS.IMX $B/DEMARRE.TXT "$D/" || exit 1
if [ -f $B/AIDE.TXT ]; then cp $B/AIDE.TXT "$D/" || exit 1; fi
. os/ranger.sh
DEPLACES=
for f in $B/*.IRX; do
    n=$(basename $f)
    r=$(range $n)
    if [ -n "$r" ]; then mkdir -p "$D/$r" || exit 1; DEPLACES="$DEPLACES $n"; fi
    cp $f "$D/$r" || exit 1
done
cp $B/*.BK[234] "$D/" || exit 1  # les 2es, 3es et 4es banques de code (rapport 16) : toujours avec leur .IRX
mkdir -p "$D/OBJETS" && cp build/modele/PIECE.OBJ build/modele/CUBE.OBJ "$D/OBJETS/" || exit 1      # deux objets d'exemple
cp $B/BIN/*.IRX "$D/BIN/" || exit 1
cp build/cc_im1.imx "$D/CC.IMX" || exit 1
cp build/as_im1.imx "$D/AS.IMX" || exit 1
cp build/ccg_im1.imx "$D/CCG.IMX" && cp build/asg_im1.imx "$D/ASG.IMX" || exit 1      # ceux du débogueur (rapport 38 §2)
for n in GIF PLAY FILM; do cp "${IM1_MEDIAS:-$HOME/Documents/IM-1-irchystem/exemples}/$n.IMX" "$D/" || exit 1; done   # rapport 09
for f in lib/*.h lib/*.c lib/*.s; do cp "$f" "$D/$(basename "$f" | tr a-z A-Z)" || exit 1; done
cp apps/exemples/suivre.c "$D/SUIVRE.C" || exit 1
cp apps/exemples/EXEMPLE.SH "$D/" || exit 1            # l'exemple de script (rapport 31 §7) : sh exemple.sh
(cd "$D" && find . -type f | sed 's|^\./||' | sort | while read -r f; do shasum -a 256 "$f"; done) > build/carte_sd.sha256 || exit 1
echo "$D : $(find "$D" -maxdepth 1 -type f | wc -l | tr -d ' ') fichiers à la racine, $(ls "$D/BIN" | wc -l | tr -d ' ') dans BIN ; empreintes dans build/carte_sd.sha256"
echo "à enlever de la racine d'une microSD déjà faite (rangés dans ESSAIS et JEUX) :$DEPLACES"
