/* traits.c : quels traits garder (rapport 24), dans la banque 3. Pour chaque coin i, MARQ[i] parle de l'arête qui en part :
   la face voisine (bits 0 à 7), puis BORD (pas exactement une voisine, en sens inverse), LIMITE (deux couleurs) et PLI (plus de 40°).
   Une de ces trois marques : le trait reste toujours. Sinon, face() le garde s'il est au contour, d'après la vue.
   Cette table est au bout de la banque de code 3 ; la banque 1 la lit par lire_banque(). */
#define MARQ ((int *)(0xE000 - TRAITS))

int marque(int k, int v) {         /* les normales font 32 256 : à 40°, leur produit vaut 12 162 ; à 41°, 11 982 */
    int *p, *q;
    p = FN + k * 3; q = FN + v * 3;
    if (mulh(p[0], q[0]) + mulh(p[1], q[1]) + mulh(p[2], q[2]) < 12000) v |= PLI;
    return FC[k] == FC[v & 255] ? v : v | LIMITE;
}
int suivant(int j) {               /* le sommet après le coin j ; tampon : le chaînage de compte_aretes() */
    if (tampon[j] < 0) while (j && tampon[j - 1] >= 0) j--;
    else j++;
    return C[j];
}
void voisines(void) {              /* juste après compte_aretes() : fond[s] et tampon enchaînent les coins de chaque sommet */
    int i, j, k, n, a, b, r;
    for (k = i = 0; k < nf; k++) for (; i < FD[k + 1]; i++) MARQ[i] = k;      /* d'abord sa propre face */
    for (i = 0; i < nc; i++) {
        if (MARQ[i] & FAIT) continue;
        a = C[i]; b = suivant(i);
        n = r = 0;
        for (j = fond[b]; j; j = tampon[j - 1] & 0x7FFF) if (suivant(j - 1) == a) { n++; r = j - 1; }
        for (j = fond[a]; j; j = tampon[j - 1] & 0x7FFF) if (j - 1 != i && suivant(j - 1) == b) n = 2;
        if (n != 1 || r == i) { MARQ[i] = BORD | FAIT; continue; }
        k = MARQ[i];
        MARQ[i] = marque(k, MARQ[r]) | FAIT;       /* les deux côtés ensemble */
        MARQ[r] = MARQ[i] & ~255 | k;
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
            if (MARQ[i] & BORD) continue;
            v = MARQ[i] & 255;
            MARQ[i] = m = marque(k, v);
            if (tout) continue;
            m = m & ~255 | k;      /* l'autre côté : dans v, le coin qui part de mon arrivée et dont la voisine est k */
            j = C[i + 1 < fin ? i + 1 : FD[k]];
            for (n = FD[v + 1], v = FD[v]; v < n; v++)
                if (C[v] == j && (MARQ[v] & 255) == k && !(MARQ[v] & BORD)) { MARQ[v] = m; break; }
        }
    }
}
