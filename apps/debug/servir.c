/* servir.c : le programme essayé et le noyau (rapport 38 §1), banque 1.

   Presque toutes les fonctions du noyau sont appelées par l'interpréteur lui-même, avec la mémoire et la pile du programme en place. Celles
   qui rendraient la main à d'autres, ou qui parlent du débogueur au lieu du programme, sont faites ici, à sa place :
     evenement()       le débogueur attend pour deux : ses propres événements, et ceux des fenêtres du programme (F6 est toujours à lui) ;
     fenetre()         faite pour de bon, puis son numéro est noté ; fermer_fenetre() : jamais celle du débogueur ;
     quitter()         le programme est fini, le débogueur reste ;
     banque()          ses quatre banques à lui ;
     lire_arguments()  ceux du programme, sans son nom ;
     lire_parent()     attendre dans le noyau figerait le débogueur : il attend ici, une image à la fois, que entree_prete() change ;
     vers_parent()     sa sortie va au Terminal, et dans les messages ;
     outil(), plein()  refusées. */

int ma_fen_a_lui(int n) { int i; for (i = 0; i < nfen; i++) if (fens_p[i] == n) return 1; return 0; }

void enleve_garde(int i) {         /* l'événement i de la réserve s'en va */
    for (ngar--; i < ngar; i++) gar[i] = gar[i + 1];
}

void livre(struct evt *e) {        /* evenement() rend la main au programme avec cet événement */
    ecrire_banque(bk[B_D], ev_adr - 0xA000, (int *)e, 7);
    met_registre(1, e->type);
    attend_e = 0;
}

/* Un événement d'une de ses fenêtres : à lui tout de suite s'il l'attend, sinon gardé */
void pour_lui(struct evt *e) {
    int i;
    if (e->type == TOUCHE && e->touche == K_F6) {
        if (f6_vu) f6_vu = 0; else arrete(X_ARRET, 0);             /* (tenue() l'a peut-être déjà arrêté pour cette touche) */
        return;
    }
    if (attend_e == 1 && (ev_f < 0 || ev_f == e->f)) { livre(e); return; }
    for (i = ngar - 1; i >= 0; i--) if (gar[i].f == e->f) {        /* comme les files du noyau (rapport 05 §8) */
        if (e->type == IMAGE && gar[i].type == IMAGE) return;
        if (e->type == BOUGE && gar[i].type == BOUGE && gar[i].boutons == e->boutons) { gar[i] = *e; return; }
        if (e->type != IMAGE) break;
    }
    if (ngar < NGARDE) gar[ngar++] = *e;
}

void veut_evt(void) {              /* le programme appelle evenement(ev_f, ev_adr) */
    struct evt e;
    int i;
    ev_f = registre(1);
    ev_adr = registre(2);
    if ((unsigned)ev_adr < 0xA000 || (unsigned)ev_adr > 0xBFF9) { arrete(X_ACCES, ev_adr); return; }
    if (ev_f >= 0 && !ma_fen_a_lui(ev_f)) {                        /* pas (ou plus) à lui : FERMER, comme le noyau */
        lire_banque(bk[B_D], ev_adr - 0xA000, (int *)&e, 7);
        e.type = FERMER;
        e.f = ev_f;
        livre(&e);
        return;
    }
    for (i = 0; i < ngar; i++) if (ev_f < 0 || gar[i].f == ev_f) {
        livre(gar + i);
        enleve_garde(i);
        return;
    }
    attend_e = 1;
}

void ferme_sienne(int n) {
    int i;
    for (i = 0; i < nfen && fens_p[i] != n; i++) ;
    if (i == nfen) return;
    fermer_fenetre(n);
    fens_p[i] = fens_p[--nfen];
    for (i = 0; i < ngar; ) if (gar[i].f == n) enleve_garde(i); else i++;
}

void fin_prog(void) {              /* tout ce que le programme avait pris est rendu, comme à la fin d'une tâche */
    int i;
    while (nfen) ferme_sienne(fens_p[0]);
    for (i = 0; i < 16; i++) detacher(i);
    fichier_op(5, "", 0);          /* un fichier qu'il écrivait encore */
    arret(ARRET_LAISSE);
    images(f, 0);
    img = 0;
    ngar = attend_e = montre_ent = 0;
}

int sortie_prog(int a, int n) {    /* vers_parent(a, n) */
    int k, i, r;
    r = n;
    for (; n > 0; n -= k, a += k) {
        k = n < 32 ? n : 32;
        lire_banque(bk[(unsigned)a >> 13 == 6 ? B_P : B_D], a & 0x1FFF, tamp, k);
        vers_parent((char *)tamp, k);
        for (i = 0; i < k; i++) sort_car(tamp[i] & 255);
    }
    return r < 0 ? 0 : r;
}

/* lire_parent(ev_adr, ev_f) : 1 si elle est faite ; 0 : il n'y a encore rien à lire */
int sert_entree(void) {
    int n;
    if (ev_f > 0 && !entree_prete()) return 0;
    n = lire_parent((char *)tamp, ev_f < 256 ? ev_f : 256);        /* (l'entrée d'une place n'en garde pas plus) */
    if ((unsigned)ev_adr + n > 0xC000) { attend_e = 0; arrete(X_ACCES, 0xC000); return 1; }
    ecrire_banque(bk[B_D], ev_adr & 0x1FFF, tamp, n);
    met_registre(1, n);
    attend_e = 0;
    return 1;
}

/* La fonction n du noyau, que l'interpréteur laisse au débogueur (bit 15 de noyau.s) ; son résultat va dans R1 */
void fait_noyau(int n) {
    int a, b, r;
    a = registre(1);
    b = registre(2);
    r = 0;
    if (n == 5) { veut_evt(); return; }
    if (n == 46) {
        ev_adr = a;
        ev_f = b;
        if ((unsigned)a >> 13 != 5) arrete(X_ACCES, a);
        else if (!sert_entree()) attend_e = 2;
        return;
    }
    if (n == 2) { if (a != f) ferme_sienne(a); }
    else if (n == 17) {
        arrete(X_FIN, a);
        return;
    } else if (n == 18) {
        r = a < 0 || a > 13 ? -1 : bk[B_PROG] + a;
        if (r >= bk[B_PROG] + NBPROG) { met_registre(1, -1); arrete(X_BANQUES, a); return; }
    } else if (n == 37) {
        for (r = 0; r < b - 1 && args[r]; r++) met_mem(a + r, args[r]);
        if (b > 0) met_mem(a + r, 0);
    } else if (n == 43) r = sortie_prog(a, b);
    else { met_registre(1, -1); arrete(X_OUTIL, 0); return; }
    met_registre(1, r);
}

enum { TRANCHE = 28 };             /* ms : deux images de l'écran moins le temps du reste */

void voit_f6(void) {               /* même si la fenêtre active est celle du programme, ou le Terminal qui nous a lancés */
    if (tenue(K_F6) && etat == MARCHE) { f6_vu = 1; arrete(X_ARRET, 0); }
}

/* Le programme avance, une tranche au plus, puis la main est rendue aux autres */
void tranche(void) {
    int t, r;
    t = ms();
    while (etat == MARCHE && !attend_e && (unsigned)(ms() - t) < TRANCHE) {
        r = avance();
        if (r == X_NOYAU) fait_noyau(registre(36));
        else if (r == X_APRES) { if (registre(1) >= 0 && nfen < 20) fens_p[nfen++] = registre(1); }
        else if (r != X_TEMPS) arrete(r, registre(36));           /* et[36] : e_info (interp.s) */
        voit_f6();
    }
}
