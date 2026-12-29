/* charge.c : lire TERMINAL.BK2, la deuxième banque de code (rapport 16 §2), dans banque(0) ; banque 1 : inclus par terminal.c après shell.c. */
extern int _ldata[];               /* __ldata : la fin de mon code et de mes constantes */

/* La banque 2 (8 000 mots) prend plus de 100 ms à lire : d'un seul tour, le noyau écrirait « TERMINAL.IRX a garde la main », et l'invite se ferait
   attendre. La fenêtre et l'invite sont donc montrées d'abord ; la banque est lue ensuite, un morceau à chaque IMAGE, et d'un trait seulement si
   Entrée ou Tab arrivent avant la fin. Le fichier reste ouvert d'un tour à l'autre : si un autre programme a lu la carte entre-temps, les sommes
   ne sont plus bonnes, et on relit tout d'une traite. */
enum { MORCEAU = 4 };              /* paquets de 1 024 mots par tour */
int ck;                            /* mots lus (charge, dans terminal.c : la banque 2 n'est pas encore là) */

/* Ouvre TERMINAL.BK2, à la racine, sinon dans le dossier courant ; rend 1 s'il est absent */
int ouvre_bk2(void) {
    int n;
    if (fichier_op(1, "/TERMINAL.BK2", 0) && fichier_op(1, "TERMINAL.BK2", 0)) return 1;
    if (apific(7, &n, 0, 1) || !nbfic) return 1;                   /* son mot d'adresse */
    charge = 1;
    ck = 0;
    return 0;
}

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

/* Au plus m paquets de plus. 0 : il en reste (ou la banque est bonne : charge vaut alors 0) ; 2 : pas celui de ce TERMINAL.IRX (son premier
   mot n'est pas la somme de mon code), tronqué ou abîmé (ses trois derniers mots, écrits par relie.py : sa longueur et deux sommes). */
int lit_bk2(int m) {
    int n, b, r, *p;
    b = bk;
    bk = banque(0);
    r = 0;
    while (m-- && charge) {
        if (!apific(7, sortie, 0, 1024) && nbfic) {                /* sortie[] ne sert pas encore */
            n = nbfic;
            if (n > 8192 - ck) r = 2, charge = 0;
            else {
                bk_ecrire(sortie, ck, n);
                ck += n;
            }
        } else {                                                   /* la fin du fichier */
            charge = 0;
            r = 2;
            if (ck >= 4 && somme_bk2(ck - 3)) {
                bk_lire(&n, 0, 1);
                for (p = (int *)0xC000; p != _ldata; p++) n -= *p;
                if (!n) r = 0;
            }
        }
    }
    bk = b;
    return r;
}

/* La banque jusqu'au bout. morceaux : elle a déjà été lue en plusieurs tours, on peut la relire. 0, ou 1 (absente), ou 2. */
int finit_bk2(int morceaux) {
    int r;
    r = lit_bk2(16);
    if (r == 2 && morceaux) {
        if (ouvre_bk2()) return 1;
        r = lit_bk2(16);
    }
    return r;
}

int sans_bk2(int i) {              /* rien ne peut marcher : le dire, et attendre « Fermer » */
    struct evt e;
    fond();                        /* l'invite était déjà là */
    lig = col = 0;
    faute_txt("TERMINAL.BK2", i == 1 ? "absent de la carte" : "fait pour un autre TERMINAL.IRX");
    ecran_ecrit("Copie TERMINAL.IRX et TERMINAL.BK2 ensemble \xE0 la racine de la carte.\n");
    montrer(f);
    while (evenement(f, &e) != FERMER) ;
    return 1;
}
