# ranger.sh : la place des programmes sur la carte (rapport 33 §2), lue par faire.sh et carte_mac.sh : les essais du noyau dans /ESSAIS,
# les jeux dans /JEUX, le reste à la racine (LUNE aussi : DEMARRE.TXT la lance). range NOM.IRX écrit « ESSAIS/ », « JEUX/ » ou rien.
range() {
    case $1 in
        CARRE.IRX|COMPTEUR.IRX|ECHO.IRX|FIL.IRX|GRAND.IRX) echo ESSAIS/ ;;
        BRIQUES.IRX|SERPENT.IRX|MINES.IRX) echo JEUX/ ;;
    esac
}
