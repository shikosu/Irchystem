#!/bin/sh
# carte_mac.sh : prépare build/carte_sd/, les fichiers à copier sur la vraie microSD de l'IM-1 (fiches d'essai), et leurs empreintes
# build/carte_sd.sha256. À lancer après « sh os/faire.sh ». Le contenu d'avant est gardé dans build/carte_sd.ancien.
#   racine : IRCHYS.IMX, DEMARRE.TXT, AIDE.TXT, les .IRX de build/os (programmes à fenêtre, Terminal, éditeur), TERMINAL.BK2, EDIT.BK2, CC.IMX, AS.IMX,
#            GIF.IMX, PLAY.IMX, FILM.IMX (plein écran, rapport 09 ; il faut CE GIF.IMX-là : un plus vieux écraserait le noyau),
#            les fichiers de lib/ en majuscules (pour compiler sur la carte), SUIVRE.C (l'exemple des fiches) ;
#   BIN/   : les programmes texte de build/os/BIN (rapport 08, choix T21).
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
cp $B/*.IRX "$D/" || exit 1
cp $B/TERMINAL.BK2 "$D/" || exit 1                     # la 2e banque du Terminal (rapport 16)
cp $B/EDIT.BK2 "$D/" || exit 1                         # la 2e banque de l'éditeur
cp $B/BIN/*.IRX "$D/BIN/" || exit 1
cp build/cc_im1.imx "$D/CC.IMX" || exit 1
cp build/as_im1.imx "$D/AS.IMX" || exit 1
for n in GIF PLAY FILM; do cp "${IM1_MEDIAS:-$HOME/Documents/IM-1-irchystem/exemples}/$n.IMX" "$D/" || exit 1; done   # rapport 09
for f in lib/*.h lib/*.c lib/*.s; do cp "$f" "$D/$(basename "$f" | tr a-z A-Z)" || exit 1; done
cp apps/exemples/suivre.c "$D/SUIVRE.C" || exit 1
(cd "$D" && find . -type f | sed 's|^\./||' | sort | while read -r f; do shasum -a 256 "$f"; done) > build/carte_sd.sha256 || exit 1
echo "$D : $(find "$D" -maxdepth 1 -type f | wc -l | tr -d ' ') fichiers à la racine, $(ls "$D/BIN" | wc -l | tr -d ' ') dans BIN ; empreintes dans build/carte_sd.sha256"
