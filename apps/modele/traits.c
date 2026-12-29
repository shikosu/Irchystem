/* traits.c : quels traits garder (rapport 24), dans la banque 4. Pour chaque coin i, sa marque parle de l'arête qui en part :
   la face voisine (VOISINE), puis BORD (pas exactement une voisine, en sens inverse ; SEULE : aucune), LIMITE (deux couleurs) et PLI (plus de 40°).
   Une de ces trois : le trait reste toujours. Sinon, face() le garde s'il est au contour, d'après la vue.
   Ces marques sont dans une banque à elles, b5, au début. */
int marq_de(int i) { return lis(b5, i); }
void marq(int i, int v) { ecris_mot(b5, i, v); }

int marque(int k, int v) {         /* les normales font 32 256 : à 40°, leur produit vaut 12 162 ; à 41°, 11 982 */
    int *p, *q;
    p = FN + k * 3; q = FN + v * 3;
    if (mulh(p[0], q[0]) + mulh(p[1], q[1]) + mulh(p[2], q[2]) < 12000) v |= PLI;
    return FC[k] == FC[v & VOISINE] ? v : v | LIMITE;
}
int suivant(int j) {               /* le sommet après le coin j ; tampon : le chaînage de compte_aretes() */
    if (tampon[j] < 0) while (j && tampon[j - 1] >= 0) j--;
    else j++;
    return C[j];
}
void voisines(void) {              /* juste après compte_aretes() : fond[s] et tampon enchaînent les coins de chaque sommet */
    int i, j, k, n, a, b, r;
    for (k = i = 0; k < nf; k++) for (; i < FD[k + 1]; i++) marq(i, k);      /* d'abord sa propre face */
    for (i = 0; i < nc; i++) {
        k = marq_de(i);
        if (k & FAIT) continue;
        a = C[i]; b = suivant(i);
        n = r = 0;
        for (j = fond[b]; j; j = tampon[j - 1] & 0x7FFF) if (suivant(j - 1) == a) { n++; r = j - 1; }
        if (!n) { marq(i, BORD | SEULE | FAIT); continue; }        /* personne en sens inverse */
        for (j = fond[a]; j; j = tampon[j - 1] & 0x7FFF) if (j - 1 != i && suivant(j - 1) == b) n = 2;
        if (n != 1 || r == i) { marq(i, BORD | FAIT); continue; }
        n = marque(k, marq_de(r)) | FAIT;             /* les deux côtés ensemble */
        marq(i, n);
        marq(r, n & ~VOISINE | k);
    }
}
void traits(int tout) {            /* comme refaire() : 2, les faces ont changé ; 1, normales ou couleurs ; 0, les faces à moitié choisies */
    int i, j, k, v, m, n, fin;
    if (tout == 2) { voisines(); return; }
    for (k = 0; k < nf; k++) {
        i = FD[k]; fin = FD[k + 1];
        if (!tout) {
            for (v = sel[C[i]], j = i; j < fin && sel[C[j]] == v; j++) ;
            if (j == fin) continue;
        }
        for (; i < fin; i++) {
            v = marq_de(i);
            if (v & BORD) continue;
            v &= VOISINE;
            m = marque(k, v);
            marq(i, m);
            if (tout) continue;
            m = m & ~VOISINE | k;      /* l'autre côté : dans v, le coin qui part de mon arrivée et dont la voisine est k */
            j = C[i + 1 < fin ? i + 1 : FD[k]];
            for (n = FD[v + 1], v = FD[v]; v < n; v++)
                if (C[v] == j && (marq_de(v) & (VOISINE | BORD)) == k) { marq(v, m); break; }
        }
    }
}
