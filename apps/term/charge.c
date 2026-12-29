/* charge.c : lire TERMINAL.BK2, la deuxième banque de code (rapport 16 §2), dans banque(0) ; banque 1 : inclus par terminal.c après shell.c. */
extern int _ldata[];               /* __ldata : la fin de mon code et de mes constantes */

/* 0 : bon ; 1 : absent ; 2 : pas celui de ce TERMINAL.IRX : son premier mot n'est pas la somme de mon code, ou il est tronqué ou abîmé (ses trois
   derniers mots, écrits par relie.py : sa longueur et deux sommes de tout ce qui précède). À la racine, sinon dans le dossier courant. */
int somme_bk2(int n) {             /* les n premiers mots de la banque 2 sont-ils ceux que relie.py a comptés ? (sommes de Fletcher) */
    unsigned a, b;
    int i, k, m, t[3];
    bk_lire(t, n, 3);
    if (t[0] != n) return 0;
    a = b = 0;
    for (i = 0; i < n; i += m) {
        m = n - i < 1024 ? n - i : 1024;
        bk_lire(sortie, i, m);
        for (k = 0; k < m; k++) b += a += sortie[k];
    }
    return a == t[1] && b == t[2];
}

int charge_bk2(void) {
    int k, n, *p;
    if (fichier_op(1, "/TERMINAL.BK2", 0) && fichier_op(1, "TERMINAL.BK2", 0)) return 1;
    if (apific(7, &n, 0, 1) || !nbfic) return 1;                   /* son mot d'adresse */
    bk = banque(0);
    for (k = 0; !apific(7, sortie, 0, 1024) && nbfic; k += n) {    /* sortie[] ne sert pas encore */
        n = nbfic;
        if (n > 8192 - k) return 2;
        bk_ecrire(sortie, k, n);
    }
    if (k < 4 || !somme_bk2(k - 3)) return 2;
    bk_lire(&n, 0, 1);             /* son premier mot : la somme des miens */
    for (p = (int *)0xC000; p != _ldata; p++) n -= *p;
    return !n ? 0 : 2;
}

int sans_bk2(int i) {              /* rien ne peut marcher : le dire, et attendre « Fermer » */
    struct evt e;
    faute_txt("TERMINAL.BK2", i == 1 ? "absent de la carte" : "fait pour un autre TERMINAL.IRX");
    ecran_ecrit("Copie TERMINAL.IRX et TERMINAL.BK2 ensemble \xE0 la racine de la carte.\n");
    montrer(f);
    while (evenement(f, &e) != FERMER) ;
    return 1;
}
