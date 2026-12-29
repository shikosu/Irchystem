/* ccopt.c : passes sur les instructions virtuelles d'une fonction. */

/* Ce que fait chaque instruction : 1 écrit d, 2 lit a, 4 lit b, 8 calcul pur (aucun effet,
   même résultat si on le refait), 16 ne continue pas à la suivante, 32 appel. */
int pr[] = {
    15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15,        /* ALU, MUL, DIV */
    11, 3, 6, 9, 11,                               /* ADDI LW SW LI MOV */
    6, 6, 6, 6, 6, 6, 6, 6, 6, 6,                  /* BR */
    15, 15, 15, 15, 15, 15, 15, 15, 15, 15,        /* SET */
    16, 0, 34, 16, 18, 0, 32, 0, 0, 0, 16,         /* B LAB CALL RET JR JT ASM LBEG LEND DEB TAIL */
    7, 6                                           /* LWX SWX (lit aussi d) */
};

/* Tableaux de travail, un mot par registre virtuel ou par étiquette. */
int vc[NV];                        /* coût s'il n'a pas de registre */
int ta[NV], tb[NV], tc[NV], td[NV];

int estsaut(int o) { return o >= BR && o < SET || o == B || o == JT; }

/* ---- sauts ---- */
int retdirect;                     /* 1 = un saut vers RET devient RET */
int entre;                         /* 1 = un saut peut entrer droit dans une boucle */

/* i, ou la suivante qui produit du code. Avant horsboucles() un saut n'entre pas droit
   dans une boucle : ce qui sera mis devant elle doit être exécuté. */
struct ins *utile(struct ins *i) {
    while (i->op == LAB || i->op == LEND || i->op == LBEG && entre) i = i->n;
    return i;
}

/* Saut vers un saut, saut vers la suite, code jamais atteint, étiquettes inutiles. */
void sauts(void) {
    struct ins *i, *j, *k;
    int ch, tours, l;
    tours = 8;
    do {
        ch = 0;
        for (l = 0; l <= nlabf; l++) tb[l] = 0;
        for (i = tete->n; i != tete; i = i->n) if (i->op == LAB) ta[i->v] = i - inss;
        for (i = tete->n; i != tete; i = i->n) if (estsaut(i->op)) {
            j = utile(inss + ta[i->v]);
            if (j->op == B && j->v != i->v) { i->v = j->v; ch = 1; }
            if (retdirect && i->op == B && j->op == RET) { i->op = RET; i->v = j->v; ch = 1; continue; }
            tb[i->v]++;
        }
        for (i = tete->n; i != tete; i = j) {
            j = i->n;
            if (i->op == LAB) {
                if (!tb[i->v]) { ote(i); ch = 1; }
                continue;
            }
            if (pr[i->op] & 16 && i->op != JR || i->op == JT && j->op != JT) {
                while (j->op != LAB && j != tete) {        /* jamais atteint */
                    k = j;
                    j = j->n;
#ifdef DEBOG
                    if (k->op == ASM && k->s) continue;            /* une marque reste, même là où l'on ne passe jamais */
#endif
                    if (k->op != LBEG && k->op != LEND) {
                        if (estsaut(k->op)) tb[k->v]--;
                        ote(k);
                        ch = 1;
                    }
                }
            }
            if (i->op == JT || !estsaut(i->op)) continue;
            /* if (c) saute L1 ; saute L2 ; L1:   ->   if (!c) saute L2 */
            k = utile(i->n);
            if (i->op != B && k->op == B && i->n == k) {
                l = i->v;
                for (k = k->n; k->op == LAB; k = k->n) if (k->v == l) {
                    k = i->n;
                    i->op = ((i->op - BR) ^ 1) + BR;
                    i->v = k->v;
                    tb[l]--;
                    j = k->n;
                    ote(k);
                    ch = 1;
                    break;
                }
            }
            for (k = i->n; k->op == LAB || k->op == LBEG || k->op == LEND; k = k->n)
                if (k->op == LAB && k->v == i->v) {
                    tb[i->v]--;
                    ote(i);
                    ch = 1;
                    break;
                }
        }
    } while (ch && --tours);
}

/* ---- calculs déjà faits ---- */

/* Table des calculs disponibles : le registre d contient déjà « a op b ». Une ligne ADDI
   dit d = a + v, et une copie est d = a + 0. */
struct ins dispo[NAV];
int ndis;

void oublie(int r) {               /* r change : tout ce qui en dépend est faux */
    struct ins *e;
    for (e = dispo; e < dispo + NAV; e++) if (e->d == r || e->a == r || e->b == r) e->op = -1;
}
struct ins *trouve(int op, int d) {
    struct ins *e;
    for (e = dispo; e < dispo + NAV; e++) if (e->op == op && e->d == d) return e;
    return 0;
}
void note(struct ins *i, int op) {
    struct ins *e;
    e = dispo + ndis;
    if (++ndis == NAV) ndis = 0;
    e->op = op; e->d = i->d; e->a = i->a; e->b = i->b; e->s = i->s; e->v = i->v;
}
int court(int v) { return v >= -32 && v <= 31; }
int cstde(int r) {                 /* 1 si r contient une constante connue, mise dans dm */
    struct ins *e;
    dm = 0;
    if (!r) return 1;
    e = trouve(LI, r);
    if (!e || e->s) return 0;
    dm = e->v;
    return 1;
}
int copie1(int r) {                /* r, ou le registre dont il est la copie */
    struct ins *e;
    if (r < 8) return r;
    if (cstde(r) && !dm) return 0;
    e = trouve(ADDI, r);
    return e && !e->v ? e->a : r;
}

/* Parcourt le code sans changer de bloc : remplace les copies, regroupe les décalages dans
   LW et SW, ne refait pas un calcul déjà fait. */
void local(void) {
    struct ins *i, *e;
    int o, f, v;
    ndis = 0;
    for (e = dispo; e < dispo + NAV; e++) e->op = -1;
    for (i = tete->n; i != tete; i = i->n) {
        o = i->op;
        f = pr[o];
        if (o == LAB) { for (e = dispo; e < dispo + NAV; e++) e->op = -1; continue; }
        if (f & 2) i->a = copie1(i->a);
        if (f & 4) i->b = copie1(i->b);
        if (f & 32) {              /* appel : on ne garde pas de calcul à travers */
            for (e = dispo; e < dispo + NAV; e++) if (e->op != ADDI) e->op = -1;
            continue;
        }
        if (o == ADD) {
            if (cstde(i->a)) { v = i->a; i->a = i->b; i->b = v; }
            if (cstde(i->b) && court(dm)) { o = ADDI; i->b = 0; i->v = dm; }
        }
        /* décalage par une constante : SLLI, SRLI, SRAI (b = 0, s = 1, v = n) */
        if (o >= SLL && o <= SRA && isa12 && !i->s && i->b && cstde(i->b)) { i->b = 0; i->s = 1; i->v = dm & 15; }
        if ((o == LW || o == SW || o == ADDI) && i->a >= 8 && (e = trouve(ADDI, i->a))) {
            v = w16(i->v + e->v);
            if (court(v)) { i->a = e->a; i->v = v; }
        }
        if (o >= BR && o < SET + 10 && !i->s && i->b && cstde(i->b) && imm((o - BR) % 10, dm)) { i->b = 0; i->s = dm; }
        if (!i->b && i->a >= 8 && (o == BR + EQ || o == BR + NE || o == SET + EQ || o == SET + NE)
            && (e = trouve(ADDI, i->a))) {
            v = w16(i->s - e->v);
            if (imm(EQ, v)) { i->a = e->a; i->s = v; }
        }
        /* bit 15 seul : c'est le signe */
        if (!i->b && !i->s && (o == BR + EQ || o == BR + NE || o == SET + EQ || o == SET + NE) && (e = trouve(AND, i->a))) {
            v = e->b;
            if (!cstde(e->a)) { v = e->a; cstde(e->b); }
            if (dm == -32768) { i->a = v; o = (o < SET ? BR + BR : SET + SET) + GE - o; }
        }
        if (o == ADDI && !i->v) o = MOV;
        i->op = o;
        if (f & 8 && o != MOV && o != LI || o == LI && i->d >= 8) {
            if (commut(o) && i->a < i->b) { v = i->a; i->a = i->b; i->b = v; }
            for (e = dispo; e < dispo + NAV; e++)
                if (e->op == o && e->a == i->a && e->b == i->b && e->s == i->s && e->v == i->v) {
                    i->op = o = MOV;
                    i->a = e->d;
                    i->b = i->s = i->v = 0;
                    break;
                }
        }
        if (!(f & 1)) continue;
        if (o == MOV && i->a == i->d) continue;
        if (o == ADDI && i->a == i->d) {           /* x = x + v : les liens « t = x + k » glissent */
            v = i->v;
            for (e = dispo; e < dispo + NAV; e++)
                if (e->op == ADDI && e->a == i->d) e->v = w16(e->v - v);
                else if (e->op == ADDI && e->d == i->d) e->v = w16(e->v + v);
                else if (e->d == i->d || e->a == i->d || e->b == i->d) e->op = -1;
            continue;
        }
        oublie(i->d);
        if (pr[o] & 8 && i->d >= 8 && i->a != i->d && i->b != i->d
            && (i->a >= 8 || !i->a) && (i->b >= 8 || !i->b)) note(i, o == MOV ? ADDI : o);
    }
}

/* ---- boucles ---- */

/* td[r] = nombre d'instructions qui écrivent r, dans toute la fonction ; vc[r] = nombre de lectures. */
void comptedef(void) {
    struct ins *i;
    int k, f;
    for (k = 0; k < nv; k++) td[k] = vc[k] = 0;
    for (i = tete->n; i != tete; i = i->n) {
        f = pr[i->op];
        if (f & 1) td[i->d]++;
        if (f & 2) vc[i->a]++;
        if (f & 4) vc[i->b]++;
    }
}

struct ins *deb;                   /* LBEG de la boucle en cours. ta[r] = écritures de r dedans */

/* i passe devant la boucle, sauf si le même calcul y est déjà. */
void monte(struct ins *i) {
    struct ins *q;
    int d;
    d = i->d;
    ta[d] = 0;
    retire(i);
    for (q = deb->p; pr[q->op] & 8 && q->op != MOV; q = q->p) {
        if (q->op == i->op && q->a == i->a && q->b == i->b && q->s == i->s && q->v == i->v && td[q->d] == 1) {
            tb[d] = q->d;
            vc[q->d] += vc[d];
            i->n = libres; libres = i;
            return;
        }
        if (q->d == i->a || q->d == i->b) break;
    }
    insere(i, deb->p);
}

/* L'instruction qui a calculé r, avant i dans le même bloc ; 0 si elle est ailleurs. */
struct ins *source(struct ins *i, int r) {
    do {
        i = i->p;
        if (i->op == LAB || estsaut(i->op) || i == tete) return 0;
    } while (!(pr[i->op] & 1) || i->d != r);
    return i;
}
int touche(struct ins *q, struct ins *i, int r) {  /* r change-t-il entre q et i ? */
    while ((q = q->n) != i) if (pr[q->op] & 1 && q->d == r) return 1;
    return 0;
}

/* Un opérande de i change dans la boucle, l'autre non : le premier dans sx, le second dans sy. */
int sx, sy;
int mixte(struct ins *i) {
    sx = i->a; sy = i->b;
    if (!ta[sx]) { sx = sy; sy = i->a; }
    return sx > 7 && sy > 7 && ta[sx] && !ta[sy];
}

/* (x + y) + b, où seul x change dans la boucle, devient (b + y) + x : b + y peut sortir. */
void regroupe(struct ins *i) {
    struct ins *q;
    int a, b;
    if (i->op != ADD || !mixte(i)) return;
    a = sx; b = sy;
    if (td[a] != 1 || vc[a] != 1 || !(q = source(i, a)) || q->op != ADD || !mixte(q) || touche(q, i, sx)) return;
    q->a = b; q->b = sy;
    i->b = sx;
    monte(q);
    i->a = tb[a];
}

/* Compteurs. Quand i avance d'un pas constant, base + i * facteur avance aussi d'un pas
   constant : un registre suit cette adresse, et la multiplication disparaît. */
struct ins *fin;                   /* LEND de la boucle en cours */
int sr[3], sf[3], sb[3], sp[3], ns;/* suivi : compteur, facteur, base, registre qui avance */
struct ins *avance;                /* l'instruction qui fait avancer le compteur */

int cste1(int r) {                 /* constante que r contient dans la boucle, 0 si on ne sait pas */
    struct ins *i;
    if (r && td[r] == 1 && !ta[r])
        for (i = deb; i != tete; i = i->p) if (i->d == r && i->op == LI) return i->s ? 0 : i->v;
    return 0;
}
int compteur(int r) {              /* r n'est changé que par r = r + pas ? */
    if (ta[r] != 1) return 0;
    for (avance = deb; !(pr[avance->op] & 1) || avance->d != r; avance = avance->n) ;
    return avance->op == ADDI && avance->a == r;
}
int depart(int r) {                /* r a-t-il une valeur connue en entrant ? elle va dans dm */
    struct ins *q;
    q = deb;
    do q = source(q, r); while (q && q->op == MOV && (r = q->a));
    dm = 0;
    if (q && q->op == LI) dm = q->v;
    return q && (!r || q->op == LI && !q->s);
}
/* Devant la boucle : r = a op b (ou a + v). */
void avant(int op, int r, int a, int b, int v) {
    struct ins *i;
    i = neuf(op, r, a);
    i->b = b; i->v = v;
    insere(i, deb->p);
    td[r]++;
}
/* i vaut b + r * f : il devient une copie du registre qui suit cette valeur. */
int suit(struct ins *i, int r, int f, int b) {
    struct ins *q;
    int k, p, t;
    for (k = 0; k < ns; k++) if (sr[k] == r && sf[k] == f && sb[k] == b) break;
    if (k == ns) {
        t = w16(avance->v * f);
        if (ns == 3 || !court(t) || nv > NV - 60) return 0;
        p = nreg();
        ta[p] = 1; td[p] = 1; vc[p] = 1; tb[p] = p;
        q = neuf(ADDI, p, p);
        q->v = t;
        insere(q, avance->p);
        if (depart(r) && court(t = w16(dm * f))) avant(ADDI, p, b, 0, t);
        else {
            t = nreg();
            ta[t] = td[t] = 0; vc[t] = 1; tb[t] = t;
            k = r;
            if (f != 1) { avant(LI, t, 0, 0, f); avant(MUL, t, r, t, 0); k = t; }
            avant(ADD, p, b, k, 0);
            vc[r]++;
            k = ns;
        }
        sr[k] = r; sf[k] = f; sb[k] = b; sp[k] = p;
        ns++;
        vc[b]++;                   /* lu devant la boucle */
    }
    i->op = MOV; i->a = sp[k]; i->b = 0;
    vc[b]--; vc[r]--; vc[sp[k]]++;
    return 1;
}
void marche(void) {
    struct ins *i, *j, *q;
    int r, f, b, x, n, c, u;
    ns = 0;
    for (i = deb; i != fin; i = i->n) {            /* b + (r << k) et b + r * f */
        if (i->op != ADD || i->d < 8 || td[i->d] != 1 || !mixte(i)) continue;
        x = sx; b = sy;
        if (td[x] != 1 || vc[x] != 1 || !(q = source(i, x))) continue;
        r = q->a;
        f = q->s ? q->v : cste1(q->b);
        if (q->op == SLL && f) f = w16(1 << (f & 15));
        else if (q->op != MUL) continue;
        else if (!f) { f = cste1(r); r = q->b; }
        if (!f || r < 8 || !compteur(r) || touche(q, i, r)) continue;
        vc[r]++;                                   /* suit() en enlève une */
        if (suit(i, r, f, b)) { ote(q); vc[r]--; } else vc[r]--;
    }
    /* for (r = c; r < n; r++) où r ne sert à rien d'autre : on compte vers 0 */
    j = fin->p;
    r = j->a;
    if (j->op < BR || j->op >= SET || r < 8 || !compteur(r) || avance != j->p || avance->v != 1) return;
    for (i = deb->n; i->op == LAB; i = i->n) if (i->v == j->v) break;
    if (i->op != LAB) return;
    c = j->op - BR;
    n = j->s;
    if (j->b && !(n = cste1(j->b))) return;
    if (c == LE) n = w16(n + 1);
    else if (c != LT && c != NE && c != LTU) return;
    if (!depart(r)) return;
    c = dm;
    if (n <= c || n - c < 0) return;
    u = 0;
    for (i = deb; i != avance; i = i->n) {         /* les autres usages : b + r seulement */
        f = pr[i->op];
        if (f & 2 && i->a == r || f & 4 && i->b == r) {
            if (i->op != ADD || i->d < 8 || td[i->d] != 1 || !mixte(i) || sx != r) return;
            u++;
        }
    }
    /* avec LWX, b + r ne coûte rien : le suivre coûterait un ADDI par tour */
    if (u + ns > 3 || u + 2 != vc[r] || u && isa12) return;
    for (i = deb; u; i = i->n) if (i->op == ADD && (i->a == r || i->b == r)) {
        mixte(i);
        if (!suit(i, r, 1, sy)) return;
        u--;
    }
    avant(LI, r, 0, 0, n - c);
    avance->v = -1;
    j->op = BR + NE;
    j->b = j->s = 0;
}

/* tb[r] = registre qui a la même valeur que r, r lui-même sinon. */
void remplace(struct ins *i) {
    int f;
    f = pr[i->op];
    if (f & 2) while (i->a != tb[i->a]) i->a = tb[i->a];
    if (f & 4) while (i->b != tb[i->b]) i->b = tb[i->b];
}

/* Un calcul pur dont rien ne change dans la boucle passe devant elle. S'il manque ensuite
   des registres, ccreg.c remet les constantes à l'intérieur. Une boucle où l'on entre par un autre chemin que son début (un case au
   milieu) reste comme elle est : tc[l] = nombre de sauts vers l'étiquette l venus d'ailleurs. */
void horsboucles(void) {
    struct ins *i, *j, *k, *debs[8], *der;
    int prof, r, appels, f, entree;
    comptedef();
    for (r = 0; r < nv; r++) tb[r] = r;
    for (r = 0; r <= nlabf; r++) tc[r] = 0;
    for (i = tete->n; i != tete; i = i->n) if (estsaut(i->op)) tc[i->v]++;
    prof = 0;
    for (k = tete->n; k != tete; k = k->n) {
        if (k->op == LBEG) { der = k; if (prof < 8) debs[prof] = k; prof++; }
        if (k->op != LEND || --prof >= 8) continue;
        deb = debs[prof];
        for (r = 0; r < nv; r++) ta[r] = 0;
        appels = entree = 0;
        for (i = deb; i != k; i = i->n) {
            f = pr[i->op];
            if (f & 1) ta[i->d]++;
            if (f & 32) appels = 1;
            if (estsaut(i->op)) tc[i->v]--;
        }
        for (i = deb; i != k; i = i->n) if (i->op == LAB && tc[i->v]) entree = 1;
        for (i = deb; i != k; i = i->n) if (estsaut(i->op)) tc[i->v]++;
        if (entree) continue;
        for (i = deb; i != k; i = j) {
            j = i->n;
            remplace(i);
            f = pr[i->op];
            if (!(f & 8) || i->d < 8 || td[i->d] != 1 || i->op != LI && appels || i->op == MOV) continue;
            if (!i->a || i->a > 7 && !ta[i->a]) if (!i->b || i->b > 7 && !ta[i->b]) { monte(i); continue; }
            regroupe(i);
        }
        fin = k;
        if (deb == der && !appels && !(sans & 32)) marche();
    }
    for (i = tete->n; i != tete; i = i->n) remplace(i);
}
