/* ajouts.c : ajouter des sommets et des faces ; les banques 2 et 3 en ont chacune une copie. */

int tient(int s, int k, int c) {   /* s sommets, k faces et c coins de plus */
    char *m;
    m = ns + s > NSMAX ? "trop de sommets" : nf + k > NFMAX ? "trop de faces" : nc + c > NCMAX ? "trop de coins" : 0;
    if (m) dit(m);
    return !m;
}
void sommet_neuf(int x, int y, int z) {        /* il est choisi */
    int *p;
    p = S + ns * 3;
    p[0] = x; p[1] = y; p[2] = z;
    sel[ns++] = 1;
}
void coin(int s) { C[nc++] = s; }
void clot(int couleur) { ecris_mot(b4, ZFC + nf++, couleur); FD[nf] = nc; }        /* la face des derniers coins */
