/* affiche.c : dessiner l'objet, et choisir au clic, dans la banque 4 (rapports 14, 15, 23, 24, 28). */

void pose(void) {
    angle();
    place(19);
    gfx(0x1200, CX + dx << 4, CY + dy << 4, foc, 20000, 1);
    gfx(0x1100, m[0], m[1], m[2], m[3], m[4], m[5], 0, 0, 0, 0, 0, tz);
}
int regard(int *v) { return mulh(m[6], v[0]) + mulh(m[7], v[1]) + mulh(m[8], v[2]); }   /* v le long du regard : > 0 vers le fond */

/* Du fond vers l'avant, d'après le coin le plus PROCHE de chaque face : aucune erreur sur la pièce et quatre prismes concaves, alors que
   la moyenne des coins se trompait dans une vue sur onze (rapport 14 §7). Rangées par tranches de profondeur, puis en ordre exact dans chaque tranche.
   Objet ouvert : on voit aussi l'intérieur. Une face vue de dos passe d'après son coin le plus LOIN : elle est alors toujours dessinée avant
   une face de devant qui la cache (rapport 17 §12). */
void trier(void) {                 /* prof[0 .. nvu - 1] : les faces à dessiner, du fond vers l'avant ; ordre : les listes des tranches, numéro + 1 ;
                                      à la fin, le regard sur la face : < 0 si elle est tournée vers nous */
    int i, k, p, *v, *c, *fin, *q, d, x, y, z, r, tout;
    d = dec;
    x = bm[0]; y = bm[1]; z = bm[2];
    v = S;
    for (i = 0; i < ns; i++, v += 3)
        fond[i] = mulh(m[6], (v[0] * 2 - x) << d >> 1) + mulh(m[7], (v[1] * 2 - y) << d >> 1) + mulh(m[8], (z - v[2] * 2) << d >> 1);
    tout = !ferme || rendu != OPAQUE;
    v = FN;
    for (i = 0; i < nf; i++, v += 3) {
        r = mulh(m[6], v[0]) + mulh(m[7], v[1]) + mulh(m[8], v[2]);
        if (r >= 0 && !tout) { prof[i] = -32768; ordre[i] = 1; continue; }
        c = C + FD[i]; fin = C + FD[i + 1];
        p = fond[*c++];
        if (ferme || r < 0) { for (; c != fin; c++) if (fond[*c] < p) p = fond[*c]; }
        else for (; c != fin; c++) if (fond[*c] > p) p = fond[*c];
        prof[i] = p;
    }
    for (i = 0; i < 144; i++) fond[i] = 0;
    for (i = 0; i < nf; i++) {
        p = prof[i];
        if (p == -32768) continue;
        for (q = fond + (p + 4608 >> 6); (k = *q) && prof[k - 1] > p; q = ordre + k - 1) ;
        ordre[i] = k;
        *q = i + 1;
    }
    nvu = 0;
    for (i = 143; i >= 0; i--) for (k = fond[i]; k; k = p) {
        p = ordre[--k];
        ordre[k] = regard(FN + k * 3);
        prof[nvu++] = k;
    }

}

/* Les faces, de l'avant vers le fond, jusqu'à celle qui est sous le pointeur : ce qui est derrière elle est caché. En transparent et en
   fil de fer, on continue pour les sommets et les arêtes. */
void choisit_ici(int x, int y, int maj) {
    int *px, *py, i, j, k, n, a, b, *c, d, ds, da, s[1], ar[2], touchee, dedans, devant;
    px = tampon; py = tampon + NSMAX;
    for (i = 0; i < ns; i++) sommet_ecran(i, px + i, py + i);
    trier();
    ds = 7; da = 6;
    touchee = -1;
    for (i = nvu - 1; i >= 0; i--) {
        k = prof[i];
        devant = !ferme || regard(FN + k * 3) < 0;      /* ouvert : l'intérieur se voit, donc se choisit */
        if (rendu == OPAQUE && !devant) continue;
        c = C + FD[k];
        n = FD[k + 1] - FD[k];
        dedans = 0;
        for (j = 0; j < n; j++) {
            a = c[j];
            b = c[j + 1 < n ? j + 1 : 0];
            if (abs(px[a] - x) < 7 && abs(py[a] - y) < 7) {
                acl = ach = 0;
                ajoute(px[a] - x, px[a] - x); ajoute(py[a] - y, py[a] - y);
                d = racine();
                if (d < ds) { ds = d; s[0] = a; }
            }
            if ((py[a] > y) != (py[b] > y)) {      /* l'arête coupe la ligne du pointeur : est-ce à sa droite ? */
                acl = ach = 0;
                ajoute(px[b] - px[a], y - py[a]); ajoute(px[a] - x, py[b] - py[a]);
                if (ach < 0 != py[b] > py[a]) dedans = !dedans;
            }
            d = segment(x, y, px[a], py[a], px[b] - px[a], py[b] - py[a]);
            if (d < da && trop <= 0) { da = d; ar[0] = a; ar[1] = b; }
        }
        if (dedans && devant && touchee < 0) { touchee = k; if (rendu == OPAQUE) break; }
    }
    if (ds < 7) change_choix(s, 1, maj);
    else if (da < 6) change_choix(ar, 2, maj);
    else if (touchee >= 0) change_choix(C + FD[touchee], FD[touchee + 1] - FD[touchee], maj);
    else if (!maj) change_choix(ar, 0, 0);
}

/* Les sommets sont en noir dans la carte (choisis : en orange). Jusqu'à 255, ils y sont tous, sous leur numéro. Au-delà (gros), un sommet
   n'est envoyé que lorsqu'une face s'en sert ; fond dit alors sa place dans la carte, 1 à 254, ou 0. Quand il n'y a plus de place, on
   recommence. Un triangle a la couleur de son premier sommet : le sommet 255 est ce coin, répété en couleur. */
int place_libre;                   /* la prochaine, si gros */
int num[NCF], marques_[NCF];       /* pour une face : la place de ses coins, les marques de ses arêtes */
void oublie(void) { int i; for (i = 0; i < ns; i++) fond[i] = 0; place_libre = 1; }
int gros;
void envoie(int e, int s, int o) {
    int *v, d;
    v = S + s * 3;
    d = dec;
    gfx(0x1300 | e, (v[0] * 2 - bm[0]) << d >> 1, (v[1] * 2 - bm[1]) << d >> 1, (bm[2] - v[2] * 2) << d >> 1, o);
}
void face(int k, int plein, int teinte, int aretes) {   /* plein : ses triangles, de cette teinte ; aretes : 1 toutes, 2 les utiles */
    int i, n, t, j, *c, *q, *r, a, b, d;   /* r : les coins, par leur numéro dans la carte */
    c = C + FD[k];
    n = FD[k + 1] - FD[k];
    r = c;
    if (gros) {
        r = num;
        if (place_libre + n > 255) oublie();
        place(n * 5);
        d = dec;
        for (i = 0; i < n; i++) {  /* envoie(j, c[i], ...), sans l'appel */
            t = c[i];
            if (num[i] = fond[t]) continue;
            num[i] = fond[t] = j = place_libre++;
            q = S + t * 3;
            gfx(0x1300 | j, (q[0] * 2 - bm[0]) << d >> 1, (q[1] * 2 - bm[1]) << d >> 1, (bm[2] - q[2] * 2) << d >> 1, -sel[t] & CHOISI);
        }
    }
    if (plein) {
        place(n * 7);
        t = FT[k];
        j = t == -2;
        if (t < 0) {
            envoie(255, c[j], teinte);
            q = r + j + 1;
            a = *q++;
            for (i = n - 2; i; i--) {
                b = i == j ? *r : *q++;        /* j = 1 : un quadrilatère, son dernier triangle revient au coin 0 */
                gfx(0x14FF, a << 8 | b);
                a = b;
            }
        } else for (q = T + t, i = n - 2; i; i--) {
            envoie(255, c[*q++], teinte);
            gfx(0x14FF, r[*q >> 8] << 8 | r[*q & 255]);
            q++;
        }
    }
    if (aretes) {
        place(n * 2 + 2);
        if (aretes > 1) {          /* les utiles ; t : la marque de l'arête (traits.c) */
            lire_banque(b5, FD[k], marques_, n);
            j = ordre[k];
            a = *r;
            q = marques_;
            if (!nsel) for (; n; r++) {
                t = *q++;
                n--;
                if (t & (BORD | LIMITE | PLI) || (ordre[t & VOISINE] ^ j) < 0) { b = n ? r[1] : a; gfx(0x1F00 | *r, b << 8 | b); }
            } else for (; n; r++, c++) {
                t = *q++;
                b = --n ? r[1] : a;
                i = sel[*c];
                if (!(t & (BORD | LIMITE | PLI)) && (ordre[t & VOISINE] ^ j) >= 0 && !(i && sel[n ? c[1] : C[FD[k]]])) continue;
                t = *r;
                if (i) gfx(0x1F00 | b, t << 8 | t);      /* orange si les deux bouts sont choisis : la couleur du départ */
                else gfx(0x1F00 | t, b << 8 | b);
            }
        } else if (nsel) for (i = 0; i < n; i++) {
            a = r[i]; b = r[i + 1 < n ? i + 1 : 0];
            if (sel[c[i]]) gfx(0x1F00 | b, a << 8 | a);
            else gfx(0x1F00 | a, b << 8 | b);
        } else for (i = 0; i < n; i += 2) gfx(0x1F00 | r[i], r[i + 1 < n ? i + 1 : 0] << 8 | r[i + 2 < n ? i + 2 : i + 2 - n]);
    }
}
void scene(void) {
    int i, k, v;
    angle();
    if (rendu != FIL) trier();
    effacer(f, 0xE73C);
    cible(f);
    pose();
    place(2);
    gfx(0x0900, rendu == VERRE ? 0x0020 : 0);
    if (gros = ns > 255) oublie();
    else for (i = 0; i < ns; i++) {
        if ((i & 31) == 0) place(160);
        envoie(i, i, sel[i] ? CHOISI : 0);
    }
    if (rendu != FIL) {
        for (i = 0; i < nvu; i++) {
            k = prof[i];
            v = ordre[k];
            if (rendu == OPAQUE && v >= 0) {
                v >>= 1;           /* l'intérieur, plus sombre */
            }
            v = abs(v) >> 8;
            face(k, 1, face_choisie(k) ? 0xFDEC : ramp[FC[k] * 32 + (v > 31 ? 31 : v)], rendu != OPAQUE ? 0 : tous ? 1 : 2);
        }
    }
    if (rendu != OPAQUE) for (i = 0; i < nf; i++) face(i, 0, 0, 1);
    place(2);
    gfx(0x0900, 3);
}
