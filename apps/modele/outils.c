/* outils.c : créer (rapport 17), dans la banque 2 : boîte, cylindre, extruder, chanfrein, et la saisie des cotes.
   Un changement : tient() d'abord, puis commence(), les faces nouvelles, et finit(). */

/* ---- écrire des sommets et des faces ---- */
int tient(int s, int k, int c) {   /* s sommets, k faces et c coins de plus */
    char *m;
    m = ns + s > NSMAX ? "trop de sommets" : nf + k > NFMAX ? "trop de faces" : nc + c > NCMAX ? "trop de coins" : 0;
    if (m) dit(m);
    return !m;
}
int vide;                          /* l'objet était vide */
void commence(void) {
    int i;
    ancre();
    empile();
    vide = !nc;
    for (i = 0; i < 256; i++) sel[i] = 0;
}
void sommet_neuf(int x, int y, int z) {        /* il est choisi */
    int *p;
    p = S + ns * 3;
    p[0] = x; p[1] = y; p[2] = z;
    sel[ns++] = 1;
}
void coin(int s) { C[nc++] = s; }
void clot(int couleur) { FC[nf++] = couleur; FD[nf] = nc; }        /* la face des derniers coins */
void finit(void) {
    mode = 0;
    axe = -1;
    refaire(2);
    if (vide) depart();
}

void prisme(int n, int z0, int z1) {   /* sur le polygone à plat de tampon, dans le sens direct */
    int i, j, a, b;
    if (!tient(n * 2, n + 2, n * 6)) return;
    commence();
    a = ns; b = ns + n;
    for (i = 0; i < n * 2; i++) { j = i < n ? i : i - n; sommet_neuf(tampon[j], tampon[PY + j], i < n ? z0 : z1); }
    for (i = 0; i < n; i++) {
        j = i + 1 < n ? i + 1 : 0;
        coin(a + i); coin(a + j); coin(b + j); coin(b + i);
        clot(1);
    }
    for (i = n - 1; i >= 0; i--) coin(a + i);
    clot(1);
    for (i = 0; i < n; i++) coin(b + i);
    clot(1);
    finit();
}
int sin16(unsigned a) {            /* 65 536 pas par tour, Q14 : la table, corrigée par ses voisins (sin(a+b), b petit) */
    int k, b, s;
    k = a >> 8;
    b = (a & 255) * 201 + 64 >> 7;
    s = sinus(k);
    acl = 8192;
    ach = 0;
    ajoute(s, 16384 - mulh(b * 2, b));
    ajoute(sinus(k + 64), b);
    return ach << 2 | acl >> 14;
}
void cylindre(int n, int r, int h) {
    int i, a;
    for (i = 0; i < n; i++) {
        ach = i; acl = 0;
        a = divise(n);             /* 65 536 · i / n */
        tampon[i] = muldiv(r, sin16(a + 0x4000), 16384);
        tampon[PY + i] = muldiv(r, sin16(a), 16384);
    }
    if (croise(n)) { dit("rayon trop petit"); return; }            /* des coins confondus */
    prisme(n, -(h >> 1), h - (h >> 1));
}
void boite_neuve(int x, int y, int z) {
    int i, *p;
    p = tampon;
    for (i = 0; i < 4; i++) {
        p[i] = i == 1 || i == 2 ? x - (x >> 1) : -(x >> 1);
        p[PY + i] = i > 1 ? y - (y >> 1) : -(y >> 1);
    }
    prisme(4, -(z >> 1), z - (z >> 1));
}
void nouveau(void) {
    int i;
    if (!objet) { ns = nf = nc = pos = bas = haut = 0; FD[0] = 0; }
    if (nc) {
        commence();
        ns = nf = nc = 0;
    }
    for (i = 0; i < 256; i++) sel[i] = 0;
    objet = 1;
    liste = refus = nsais = 0;
    strcpy(nom, "SANS NOM");
    vide = 1;
    finit();
    enreg = pos;
    perte = 0;
    etat = -1;
}

/* ---- longueurs et directions ---- */
int lon;                           /* longueur, 1/10 de mm, du dernier vecteur passé à unite() */
int unite(int *v) {                /* v ramené à la longueur 16 384 ; 0 s'il est nul */
    int i, k, l;
    k = abs(v[0]) >= 0x4000 || abs(v[1]) >= 0x4000 || abs(v[2]) >= 0x4000;
    if (k) for (i = 0; i < 3; i++) v[i] >>= 1;                     /* la racine doit tenir dans 15 bits */
    for (k = -k; k < 14 && abs(v[0]) < 0x2000 && abs(v[1]) < 0x2000 && abs(v[2]) < 0x2000; k++) { v[0] <<= 1; v[1] <<= 1; v[2] <<= 1; }
    acl = ach = 0;
    for (i = 0; i < 3; i++) ajoute(v[i], v[i]);
    l = racine();
    lon = k < 0 ? (l > 16383 ? 32767 : l * 2) : l >> k;
    if (!l) return 0;
    for (i = 0; i < 3; i++) v[i] = muldiv(v[i], 16384, l);
    return 1;
}
void ecart(int *d, int a, int b) { /* du sommet a au sommet b */
    int i;
    for (i = 0; i < 3; i++) d[i] = S[b * 3 + i] - S[a * 3 + i];
}

/* ---- extruder ---- */
int interne(int a, int b, int n) { /* l'arête a -> b est-elle dans une des faces choisies, parmi les n premières ? */
    int k, i, fin;
    for (k = 0; k < n; k++) {
        if (!tampon[512 + k]) continue;
        fin = FD[k + 1];
        for (i = FD[k]; i < fin; i++) if (C[i] == a && C[i + 1 < fin ? i + 1 : FD[k]] == b) return 1;
    }
    return 0;
}
/* Les sommets choisis gardent leur numéro et avancent ; ce qui reste au départ reçoit des sommets neufs (dup). Marques d'un sommet :
   1 : son morceau touche une face pas choisie ; 2 : son morceau a un bord ; 4 : il est sur un bord ; 8 : une face pas choisie s'en sert.
   Un morceau à bord qui ne touche rien (2 sans 1) est isolé : il laisse sa copie retournée, et se retourne lui-même si t < 0. */
int construit(int neg) {
    int *dup, *mar, *reg, i, j, k, a, b, o, n, nb, nd, nk, ck, nf0, iso, ch;
    dup = tampon; mar = tampon + 256; reg = tampon + 512;
    nf0 = nf;
    for (i = 0; i < 256; i++) mar[i] = 0;
    for (k = 0; k < nf; k++) {
        reg[k] = face_choisie(k);
        if (!reg[k]) for (i = FD[k]; i < FD[k + 1]; i++) mar[C[i]] = 9;
    }
    nb = 0;
    for (k = 0; k < nf; k++) {
        if (!reg[k]) continue;
        for (i = FD[k]; i < FD[k + 1]; i++) {
            a = C[i];
            b = C[i + 1 < FD[k + 1] ? i + 1 : FD[k]];
            if (!interne(b, a, nf)) { nb++; mar[a] |= 6; mar[b] |= 6; }
        }
    }
    do {
        ch = 0;
        for (k = 0; k < nf; k++) {
            if (!reg[k]) continue;
            for (o = 0, i = FD[k]; i < FD[k + 1]; i++) o |= mar[C[i]] & 3;
            for (i = FD[k]; i < FD[k + 1]; i++) if ((mar[C[i]] & 3) != o) { mar[C[i]] |= o; ch = 1; }
        }
    } while (ch);
    nd = nk = ck = 0;
    for (i = 0; i < ns; i++) dup[i] = sel[i] && (mar[i] & 12 || (mar[i] & 3) == 2) ? ns + nd++ : i;
    for (k = 0; k < nf; k++) if (reg[k] && (mar[C[FD[k]]] & 3) == 2) { nk++; ck += FD[k + 1] - FD[k]; }
    if (!nb) { dit("tout l'objet est choisi"); return 0; }
    if (!tient(nd, nb + nk, nb * 4 + ck)) return 0;
    empile();
    n = ns;
    for (i = 0; i < n; i++) {
        if (dup[i] == i) continue;
        for (j = 0; j < 3; j++) S[ns * 3 + j] = S[i * 3 + j];
        sel[ns++] = 0;
    }
    for (k = 0; k < nf0; k++) if (!reg[k]) for (i = FD[k]; i < FD[k + 1]; i++) C[i] = dup[C[i]];
    for (k = 0; k < nf0; k++) {    /* les côtés */
        if (!reg[k]) continue;
        iso = neg && (mar[C[FD[k]]] & 3) == 2;
        for (i = FD[k]; i < FD[k + 1]; i++) {
            a = C[i];
            b = C[i + 1 < FD[k + 1] ? i + 1 : FD[k]];
            if (interne(b, a, nf0)) continue;
            if (iso) { coin(a); coin(b); coin(dup[b]); coin(dup[a]); }
            else { coin(dup[a]); coin(dup[b]); coin(b); coin(a); }
            clot(FC[k]);
        }
    }
    for (k = 0; k < nf0; k++) {    /* les copies */
        a = FD[k]; b = FD[k + 1] - 1;
        if (!reg[k] || (mar[C[a]] & 3) != 2) continue;
        if (neg) for (i = a; i <= b; i++) coin(dup[C[i]]);
        else for (i = b; i >= a; i--) coin(dup[C[i]]);
        clot(FC[k]);
        if (neg) for (; a < b; a++, b--) { i = C[a]; C[a] = C[b]; C[b] = i; }
    }
    refaire(2);
    for (i = 0; i < ns * 3; i++) tampon[i] = S[i];                 /* leur place à t = 0 */
    return 1;
}
int extrude(int t) {
    int i, j, v[3];
    if (t == fait) return 1;
    if (pousse && (!t || (t < 0) != (fait < 0))) {
        depile();
        pousse = fait = 0;
        refaire(2);
        if (!t) return 1;
    }
    if (!pousse) {
        if (!construit(t < 0)) { mode = 0; axe = -1; return 0; }
        pousse = 1;
    }
    for (j = 0; j < 3; j++) v[j] = muldiv(j < 2 ? dir[j] : -dir[j], t, 16384);
    for (i = 0; i < ns; i++) if (sel[i]) for (j = 0; j < 3; j++) S[i * 3 + j] = tampon[i * 3 + j] + v[j];
    fait = t;
    refaire(0);
    return 1;
}
int limite(int m, int d) {         /* le plus grand t tel que t · d / 16 384 <= m (m >= 0, d > 0) */
    int q;
    if (d <= m >> 1) return 20000;
    q = muldiv(m, 16384, d);
    while (muldiv(q, d, 16384) > m) q--;
    return q;
}
void extrude_debut(void) {
    int i, j, k, d, a, b, h[3];
    unsigned l[3];
    for (i = 0; i < ns; i++) tampon[i] = 0;
    for (i = 0; i < 3; i++) h[i] = l[i] = 0;
    for (j = k = 0; k < nf; k++) {
        if (!face_choisie(k)) continue;
        j++;
        for (i = FD[k]; i < FD[k + 1]; i++) tampon[C[i]] = 1;
        for (i = 0; i < 3; i++) { acl = l[i]; ach = h[i]; ajoute(FN[k * 3 + i], 1); l[i] = acl; h[i] = ach; }
    }
    if (!j) { dit("choisis d'abord une face"); return; }
    if (j == nf && ferme) { dit("tout l'objet est choisi"); return; }
    for (;;) {                     /* la somme, ramenée à 16 bits signés */
        for (i = d = 0; i < 3; i++) if (h[i] != (int)l[i] >> 15) d = 1;
        if (!d) break;
        for (i = 0; i < 3; i++) { l[i] = l[i] >> 1 | h[i] << 15; h[i] >>= 1; }
    }
    for (i = 0; i < 3; i++) dir[i] = l[i];
    if (abs(dir[0]) < 64 && abs(dir[1]) < 64 && abs(dir[2]) < 64 || !unite(dir)) { dit("faces de directions contraires"); return; }
    for (i = 0; i < ns; i++) sel[i] = tampon[i];   /* les faces entières seulement */
    compte();
    tmin = -20000; tmax = 20000;
    for (i = 0; i < 3; i++) {
        d = i < 2 ? dir[i] : -dir[i];
        if (!d) continue;
        a = limite(BORNE - smax[i], abs(d));       /* vers + */
        b = limite(BORNE + smin[i], abs(d));       /* vers - */
        if (d < 0) { j = a; a = b; b = j; }
        if (a < tmax) tmax = a;
        if (-b > tmin) tmin = -b;
    }
    mode = EXTRUDE;
    pousse = fait = 0;
    axe = 3;
}

/* ---- chanfrein du tour d'une face ---- */
int face_k;                        /* la face à chanfreiner */
void chanfrein_debut(void) {
    int k, n;
    for (n = k = 0; k < nf; k++) if (face_choisie(k)) { n++; face_k = k; }
    if (n != 1) { dit("choisis une seule face"); return; }
    mode = CHANFREIN;
    val[0] = 10;
    champ = 0;
    nchamps = 1;
}
int voisin(int s, int a, int b) {  /* l'autre bout de la seule arête qui part de s, à part a et b ; -1 : aucune ou plusieurs */
    int k, i, j, v, d, fin;
    v = -1;
    for (k = 0; k < nf; k++) {
        d = FD[k];
        fin = FD[k + 1];
        for (i = d; i < fin; i++) {
            if (C[i] != s) continue;
            j = C[i + 1 < fin ? i + 1 : d];
            if (j != a && j != b) { if (v >= 0 && v != j) return -1; v = j; }
            j = C[i > d ? i - 1 : fin - 1];
            if (j != a && j != b) { if (v >= 0 && v != j) return -1; v = j; }
        }
    }
    return v;
}
void impossible(void) { dit("ce chanfrein n'est pas possible ici"); }
void trop_large(void) { dit("largeur trop grande"); }
void chanfrein(int d) {
    int *q, *r, *c, i, j, k, n, a, b, s, u[3], v[3], w[3], e, au, av;
    q = tampon + 128;              /* les coins rentrés */
    r = tampon + 320;              /* les anciens, reculés */
    c = C + FD[face_k];
    n = FD[face_k + 1] - FD[face_k];
    if (!tient(n, n, n * 4)) return;
    for (i = 0; i < 3; i++) w[i] = FN[face_k * 3 + i];
    w[2] = -w[2];
    unite(w);
    for (i = 0; i < n; i++) {
        s = c[i];
        a = c[i ? i - 1 : n - 1];
        b = c[i + 1 < n ? i + 1 : 0];
        j = voisin(s, a, b);
        if (j < 0) { impossible(); return; }
        ecart(u, s, j);
        if (!unite(u) || abs(u[0] + w[0]) > 300 || abs(u[1] + w[1]) > 300 || abs(u[2] + w[2]) > 300) {
            impossible();
            return;
        }
        if (d >= lon) { trop_large(); return; }
        for (j = 0; j < 3; j++) r[i * 3 + j] = S[s * 3 + j] + muldiv(u[j], d, 16384);
        ecart(u, a, s);
        ecart(v, s, b);
        if (!unite(u) || !unite(v)) { impossible(); return; }
        e = (prod3(u, v) >> 1) + 8192;             /* (1 + cos) / 2, Q14 */
        for (j = 0; j < 3; j++) u[j] = (u[j] >> 1) + (v[j] >> 1);      /* la somme des deux directions, Q13 */
        if (e < 256 || d > 4000) { trop_large(); return; }
        for (j = 0; j < 3; j++) {                  /* + d · (w x u) / e : à d des deux côtés, vers l'intérieur */
            au = j == 2 ? 0 : j + 1;
            av = j ? j - 1 : 2;
            acl = 8192;
            ach = 0;
            ajoute(w[au], u[av]);
            ajoute(-w[av], u[au]);
            q[i * 3 + j] = S[s * 3 + j] + muldiv(d, ach << 2 | acl >> 14, e);
        }
    }
    /* le contour rentré, à plat : même sens arête par arête, et il ne se coupe pas */
    i = abs(w[0]) >= abs(w[1]) && abs(w[0]) >= abs(w[2]) ? 0 : abs(w[1]) >= abs(w[2]) ? 1 : 2;
    au = i == 2 ? 0 : i + 1;
    av = i ? i - 1 : 2;
    for (i = 0; i < n; i++) { tampon[i] = q[i * 3 + au]; tampon[PY + i] = q[i * 3 + av]; }
    for (i = 0; i < n; i++) {
        k = i + 1 < n ? i + 1 : 0;
        ecart(u, c[i], c[k]);
        for (j = 0; j < 3; j++) v[j] = q[k * 3 + j] - q[i * 3 + j];
        if (!unite(v) || !unite(u) || prod3(u, v) <= 0) { trop_large(); return; }
    }
    if (croise(n)) { trop_large(); return; }
    commence();
    a = ns;
    for (i = 0; i < n; i++) sommet_neuf(q[i * 3], q[i * 3 + 1], q[i * 3 + 2]);
    for (i = 0; i < n * 3; i++) S[c[i / 3] * 3 + i % 3] = r[i];
    for (i = 0; i < n; i++) {
        k = i + 1 < n ? i + 1 : 0;
        coin(c[i]); coin(c[k]); coin(a + k); coin(a + i);
        clot(FC[face_k]);
    }
    for (i = 0; i < n; i++) c[i] = a + i;
    finit();
}

/* ---- la saisie ---- */
void forme(int m, int a, int b) {  /* ouvre la saisie d'une forme : a et b, ses deux premières valeurs */
    if (!objet || liste) nouveau();
    mode = m;
    val[0] = a; val[1] = b; val[2] = 200;
    champ = 0;
    nchamps = 3;
}
#include "assembler.c"
int ouvre_outil(int t) {
    if (t >= 'a' && t <= 'z') t -= 32;
    if (t != 'N' && t != 'B' && t != 'C' && t != 'P' && (liste || t != 'E' && t != 'K' && t != 'X' && t != 'L' && t != 'T' && t != 'M' && t != T_SUPPR)) return 0;
    tourne = nsais = refus = 0;
    erreur[0] = 0;
    axe = -1;
    if (t == 'N') nouveau();
    else if (t == 'B') forme(BOITE, 200, 200);
    else if (t == 'C') forme(CYLINDRE, 16, 100);
    else if (t == 'P') {
        if (!objet || liste) nouveau();
        for (t = 0; t < 256; t++) sel[t] = 0;
        compte();
        contour_debut();
    }
    else if (t == 'E') extrude_debut();
    else if (t == 'K') chanfrein_debut();
    else if (t == 'L') morceau();
    else if (t == 'T' || t == 'M') { if (choisies()) mode = t == 'T' ? COULEUR : MIROIR; }
    else supprime();
    redessine();
    return 1;
}
int tape(int t, int signe, int entier) {       /* un caractère de plus dans sais, s'il y a sa place */
    int i, k, e;
    if (t == '.') t = ',';
    for (i = e = 0, k = -1; i < nsais; i++) {  /* e : chiffres avant la virgule ; k : sa place */
        if (sais[i] == ',') k = i;
        else if (sais[i] != '-' && k < 0) e++;
    }
    if (t == T_ARRIERE) { if (!nsais) return 0; nsais--; }
    else if (t >= '0' && t <= '9') { if (k < 0 ? e < 3 : nsais == k + 1) sais[nsais++] = t; }
    else if (t == ',') { if (e && k < 0 && !entier) sais[nsais++] = t; }
    else if (t == '-') { if (!nsais && signe) sais[nsais++] = t; }
    else return 0;
    return 1;
}
int tapee(int entier) {            /* la valeur de sais, et la vide */
    int i, n, v;
    n = v = 0;
    for (i = 0; i < nsais; i++) {
        if (sais[i] == ',') n = 1;
        else if (sais[i] != '-') { v = v * 10 + sais[i] - '0'; if (n) n = 2; }
    }
    if (n < 2 && !entier) v *= 10;
    if (nsais && sais[0] == '-') v = -v;
    nsais = 0;
    return v;
}
const int sans_maj[6] = { '&', 0xE9, '"', 39, '(', '-' };
void touche_outil(int t) {
    int i, cotes;
    redessine();
    if (t == T_ECHAP) {
        nsais = 0;
        if (mode == CONTOUR) vue_avant();
        mode = 0;
        axe = -1;
        return;
    }
    if (mode == CONTOUR) {
        if (t == 'g' || t == 'G') { grille = grille < 4 ? grille + 1 : 0; return; }
        if (t == T_ARRIERE && !nsais) { if (champ) champ = 0; else if (npt) npt--; return; }
        if (tape(t, 1, 0)) return;
        if (t != T_ENTREE && t != T_TAB) return;
        if (!nsais && !champ) { if (t == T_ENTREE) contour_fin(); return; }
        if (!nsais) return;
        val[champ] = tapee(0);
        champ = !champ;
        if (!champ) pose_point(val[0], val[1]);
        return;
    }
    if (mode == EXTRUDE) {
        if (t == 'g' || t == 'G') { grille = grille < 4 ? grille + 1 : 0; return; }
        if (tape(t, 1, 0) || t != T_ENTREE || !nsais) return;
        i = tapee(0);
        if (i < tmin || i > tmax) { dit("au-del\xE0 de 999,9 mm"); return; }
        if (!i) return;
        ancre();
        extrude(i);
        mode = pousse = fait = 0;
        axe = -1;
        return;
    }
    if (mode == COULEUR) {         /* avec ou sans Maj sur AZERTY */
        for (i = 0; i < 6; i++) if (t == '1' + i || t == sans_maj[i]) { colore(i); return; }
        return;
    }
    if (mode == MIROIR) {
        if (t >= 'a') t -= 32;
        if (t >= 'X' && t <= 'Z') symetrie(t - 'X');
        return;
    }
    cotes = mode == CYLINDRE && !champ;
    if (tape(t, 0, cotes) || t != T_ENTREE && t != T_TAB) return;
    if (nsais) {
        i = tapee(cotes);
        if (cotes && (i < 3 || i > 64)) { dit("de 3 \xE0 64 c\xF4t\xE9s"); return; }
        if (!cotes && (i < 1 || i > BORNE)) { dit("de 0,1 \xE0 999,9 mm"); return; }
        val[champ] = i;
    }
    if (t == T_TAB) { champ = champ + 1 < nchamps ? champ + 1 : 0; return; }
    if (mode == BOITE) boite_neuve(val[0], val[1], val[2]);
    else if (mode == CYLINDRE) cylindre(val[0], val[1], val[2]);
    else chanfrein(val[0]);
}

/* ---- le bandeau ---- */
char *mm(char *d, int v) {         /* 1/10 de mm : -12,5 */
    if (v < 0) { *d++ = '-'; v = -v; }
    d = nombre(d, v / 10);
    *d++ = ',';
    return nombre(d, v % 10);
}
char *valeur_de(char *d, char *nom_, int i, int v) {   /* la i-ième valeur ; celle qu'on tape si elle est active */
    int k;
    d = cat(d, nom_);
    if (i != champ || !nsais) d = i || mode != CYLINDRE ? mm(d, v) : nombre(d, v);
    else for (k = 0; k < nsais; k++) *d++ = sais[k];
    if (i == champ && (mode != CONTOUR || nsais)) *d++ = '_';
    *d = 0;
    return d;
}
char *la_grille(char *d) { return cat(pas[grille] < 10 ? mm(d, pas[grille]) : nombre(d, pas[grille] / 10), " mm"); }
void dessine_outil(void) {
    char *d, *aide;
    d = lig;
    aide = "Tab : valeur suivante   Entr\xE9e : cr\xE9er   \xC9chap : abandonner";
    if (mode == BOITE) {
        d = valeur_de(cat(d, "Bo\xEEte"), "   X ", 0, val[0]);
        d = valeur_de(valeur_de(d, "   Y ", 1, val[1]), "   Z ", 2, val[2]);
        cat(d, " mm");
    } else if (mode == CYLINDRE) {
        d = valeur_de(cat(d, "Cylindre"), "   c\xF4t\xE9s ", 0, val[0]);
        d = valeur_de(valeur_de(d, "   rayon ", 1, val[1]), "   hauteur ", 2, val[2]);
        cat(d, " mm");
    } else if (mode == CHANFREIN) {
        cat(valeur_de(d, "Chanfrein   largeur ", 0, val[0]), " mm");
        aide = "Entr\xE9e : chanfreiner   \xC9chap : abandonner";
    } else if (mode == COULEUR) {
        cat(d, palette);
        aide = "1 \xE0 6, ou clic sur un nom     \xC9chap : abandonner";
    } else if (mode == MIROIR) {
        cat(d, "Sym\xE9trie   miroir en X = 0, Y = 0 ou Z = 0");
        aide = "X, Y ou Z : l'axe     \xC9chap : abandonner";
    } else if (mode == EXTRUDE) {
        d = cat(d, "Extruder   ");
        if (nsais) { champ = 0; d = valeur_de(d, "", 0, 0); }
        else { if (fait >= 0) *d++ = '+'; d = mm(d, fait); }
        la_grille(cat(d, " mm   grille "));
        aide = "tirer la fl\xE8che jaune, ou valeur et Entr\xE9e   G grille   \xC9chap : abandonner";
    } else {
        contour_dessine();
        d = nombre(cat(d, "Contour   "), npt);
        d = cat(d, npt > 1 ? " points" : " point");
        d = valeur_de(d, "   X ", 0, champ ? val[0] : ptx);
        d = valeur_de(d, "   Y ", 1, pty);
        la_grille(cat(d, " mm   grille "));
        aide = "clic : un point   premier point : fermer   x Tab y Entr\xE9e   Retour : enlever";
    }
    bandeau(lig, refus ? erreur : aide);
    if (mode == COULEUR) dessine_couleurs();
}
