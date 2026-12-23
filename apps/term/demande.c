/* demande.c : la question « o/n » des commandes qui prennent un joker (rapport 10 §3) : rm, cp et mv. À inclure après texte.h. */

/* « VERBE 12 fichiers ? o/n », puis une ligne du clavier. Rend 1 si elle commence par « o » ; sinon écrit « rien n'est FAIT » et rend 0.
   Lancée avec « & », la commande n'a pas d'entrée (getchar() < 0) : c'est non. */
int demande(char *verbe, int nb, char *fait) {
    int k, r;
    ecrit(verbe);
    ecrit_n(nb, 0);
    ecrit(nb > 1 ? " fichiers ? o/n " : " fichier ? o/n ");
    tx_vide();
    k = getchar();
    for (r = k; r >= 0 && r != '\n'; r = getchar()) ;
    if (k == 'o' || k == 'O') return 1;
    if (k < 0) ecrit("\n");
    ecrit("rien n'est ");
    ecrit(fait);
    ecrit("\n");
    return 0;
}
