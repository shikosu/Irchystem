/* API8D.c : l'AJOUT du banc des sous-dossiers (S88) au pilote API8 (c/API8.c, que je ne modifie pas) : progs8d.py colle ce texte dans API8.c avant « void commande(void) »
   et ajoute « c_dos » à la chaîne des commandes. Le pilote reste « API8 » (mêmes messages @API8, même fenêtre).
   Les chemins sont longs (98 caractères) : on essaie le chemin de 64 caractères et les 9 niveaux du §6.2.
     CD chemin           changer_dossier (53)                      -> @API8 CD code
     DC max              dossier_courant (54)                      -> @API8 DC rendu hex-de-la-chaine ; la case max-1 et la suivante sont lues (@API8 DC rendu hex octet_max octet_après) : « - » : chaîne vide
     MK chemin           creer_dossier (55)                        -> @API8 MK code
     RD chemin           enlever_dossier (56)                      -> @API8 RD code
     FL op chemin        fichier_op (49) avec un chemin long       -> @API8 FL code t0 t1 t2
     RL de vers          renommer (51) avec des chemins longs      -> @API8 RL code
     LX chemin           lancer (16) avec un chemin long           -> @API8 LX code
     LB lien chemin ligne  lancer_avec (36) avec un chemin long    -> @API8 LB code
     (libc : creer, ouvrir, fermer, supprimer rendent 1 si tout va bien, 0 sinon ; ecrire rend 0 en cas d'échec ; les opérations de la libc des .IRX sont dans LIBC8D.c, API8 n'a que l'autre libc) */
char nomL[100]; char nomL2[100]; char bufL[100]; char nomT[100];
void motL(char **p, char *d) {            /* le mot suivant, jusqu'à 98 caractères */
    int i = 0;
    while (**p == 32) (*p)++;
    while (**p && **p != 32 && i < 98) { d[i++] = **p; (*p)++; }
    d[i] = 0;
}
int c_dos(int c, char *p) {
    int a, b, r, i, n, k, j, d;
    if (c == 0x4344) { motL(&p, nomL); vide3(nomL); pf("CD", NK->changer_dossier(nomL)); }
    else if (c == 0x4D4B) { motL(&p, nomL); vide3(nomL); pf("MK", NK->creer_dossier(nomL)); }
    else if (c == 0x5244) { motL(&p, nomL); vide3(nomL); pf("RD", NK->enlever_dossier(nomL)); }
    else if (c == 0x4443) {                                       /* DC max */
        a = ent(&p);
        if (a > 98) a = 98;
        for (i = 0; i < 100; i++) bufL[i] = 1;
        r = NK->dossier_courant(bufL, a);
        i = 0; while (i < 98 && bufL[i] != 1 && bufL[i]) i++;
        rep("DC "); pn(r); pc(' '); enhex(bufL, i); pc(' '); pn(bufL[a > 0 ? a - 1 : 0]); pc(' '); pn(bufL[a]); pc('\n');
    } else if (c == 0x464C) {                                     /* FL op chemin */
        a = ent(&p); motL(&p, nomL); vide3(nomL);
        for (i = 0; i < 3; i++) tab[i] = 30583;
        r = NK->fichier_op(a, nomL, tab);
        rep("FL "); pn(r);
        for (i = 0; i < 3; i++) { pc(' '); ph(tab[i]); }
        pc('\n');
    } else if (c == 0x524C) { motL(&p, nomL); motL(&p, nomL2); pf("RL", NK->renommer(nomL, nomL2)); }
    else if (c == 0x4C58) { motL(&p, nomL); pf("LX", NK->lancer(nomL)); }
    else if (c == 0x4C42) { a = ent(&p); motL(&p, nomL); if (*p == 32) p++; pf("LB", NK->lancer_avec(nomL, p, a)); }
    else return 0;
    return 1;
}
