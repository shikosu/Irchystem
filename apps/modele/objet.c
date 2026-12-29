/* objet.c : l'objet entier (banque 1) : sa boîte, ses arêtes. Ses faces : faces.c, dans la banque 4. */

/* ---- l'objet entier ---- */
void boite(void) {                 /* bm, dec, rayon : sur les sommets dont une face se sert */
    int i, j, v, bas, haut, e, *p;
    unsigned u, h, l, ph, pl;
    if (!nc) {                     /* objet vide : comme une sphère de 60 mm de rayon */
        bm[0] = bm[1] = bm[2] = 0;
        dec = 3;
        rayon = 4800;
        return;
    }
    for (j = 0; j < ns; j++) fond[j] = 0;          /* les sommets dont une face se sert */
    for (j = 0; j < nc; j++) fond[C[j]] = 1;
    e = 1;
    for (i = 0; i < 3; i++) {
        bas = BORNE; haut = -BORNE;
        for (j = 0, p = S + i; j < ns; j++, p += 3) if (fond[j]) { v = *p; if (v < bas) bas = v; if (v > haut) haut = v; }
        bm[i] = bas + haut;
        if (haut - bas > e) e = haut - bas;
    }
    for (dec = 0; e < 8192; dec++) e <<= 1;
    ph = pl = 0;
    for (j = 0, p = S; j < ns; j++, p += 3) {      /* le plus grand carré, puis une seule racine */
        if (!fond[j]) continue;
        h = l = 0;
        for (i = 0; i < 3; i++) { v = (p[i] * 2 - bm[i]) << dec >> 1; u = v * v; h += mulh(v, v); l += u; if (l < u) h++; }
        if (h > ph || h == ph && l > pl) { ph = h; pl = l; }
    }
    ach = ph; acl = pl;
    rayon = racine();
    if (!rayon) rayon = 1;
}
int bout(int i) {                  /* le sommet qui suit le coin i dans sa face ; tampon[i] < 0 : dernier coin */
    if (tampon[i] >= 0) return C[i + 1];
    while (i && tampon[i - 1] >= 0) i--;
    return C[i];
}
int cherche(int a, int b, int fin) {   /* une arete a -> b parmi les coins 0 a fin - 1 ? Les coins d'un meme sommet sont chaines */
    int j;
    for (j = fond[a]; j; j = tampon[j - 1] & 0x7FFF) if (j <= fin && bout(j - 1) == b) return 1;
    return 0;
}
void compte_aretes(void) {
    int i, k, a, b, h;
    for (i = 0; i < ns; i++) fond[i] = 0;
    for (k = i = 0; k < nf; k++)
        for (; i < FD[k + 1]; i++) { tampon[i] = fond[C[i]] | (i + 1 == FD[k + 1] ? 0x8000 : 0); fond[C[i]] = i + 1; }
    na = 0;
    ferme = 1;
    for (i = 0; i < nc; i++) {
        a = C[i]; b = bout(i);
        if (cherche(a, b, i)) { ferme = 0; continue; }
        h = cherche(b, a, nc);
        if (!h || a == b) ferme = 0;
        if (!h || a <= b) na++;
    }
}
