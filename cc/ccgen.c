/* ccgen.c : arbre -> instructions, sur des registres virtuels en nombre illimité.
   Chaque variable locale simple a le sien ; ccreg.c les répartit ensuite. */

struct ins *tete;                  /* liste circulaire des instructions, à partir de DEB */
struct ins *pos;                   /* on ajoute après celle-ci */
struct ins *libres;
int nins;
int nv;                            /* registres virtuels déjà donnés */
#ifdef DEBOG
int rnv;                            /* 0, ou le prochain numéro à redonner quand nv == NV */
#endif
int nlabf;                         /* étiquettes de la fonction */
int nent;                          /* mots passés sur la pile aux fonctions appelées */

/* ---- liste ---- */
struct ins *neuf(int op, int d, int a) {
    struct ins *i;
    if ((i = libres)) libres = i->n;
    else {
        if (nins == NINS) erreur("fonction trop longue");
        i = inss + nins++;
    }
    i->op = op; i->d = d; i->a = a;
    i->b = i->s = i->v = 0;
    return i;
}
void insere(struct ins *i, struct ins *p) {        /* place i après p */
    i->p = p;
    i->n = p->n;
    p->n->p = i;
    p->n = i;
}
void retire(struct ins *i) { i->p->n = i->n; i->n->p = i->p; }
void ote(struct ins *i) {
    retire(i);
    i->n = libres;
    libres = i;
}
struct ins *em(int op, int d, int a) {
    struct ins *i;
    i = neuf(op, d, a);
    insere(i, pos);
    pos = i;
    return i;
}
void em3(int op, int d, int a, int b) { em(op, d, a)->b = b; }
void emv(int op, int d, int a, int v) { em(op, d, a)->v = v; }

int nreg(void) {
#ifdef DEBOG
    if (rnv) {                      /* les numéros resservent : voir marque() */
        if (rnv == NV) erreur("fonction trop grande");
        vk[rnv] = 0;
        return rnv++;
    }
#endif
    if (nv == NV) erreur("fonction trop grande");
    vk[nv] = 0;
    return nv++;
}
int netiq(void) {
    if (++nlabf == NLABF) erreur("fonction trop grande");
    return nlabf;
}
void saut(int l) { emv(B, 0, 0, l); }
void ici(int l) { emv(LAB, 0, 0, l); }

int charge(int s, int v) {         /* registre qui contient l'adresse ou la constante */
    struct ins *i;
    if (!s && !v) return 0;
    i = em(LI, nreg(), 0);
    i->s = s; i->v = w16(v);
    return i->d;
}

int gx(struct node *n, int d);
void gv(struct node *n);

/* Nombre de registres pour calculer n ; 100 et plus s'il contient un appel. */
int besoin(struct node *n) {
    int a, b;
    if (!n || n->op == N_VAR) return 0;
    if (n->op == LI) return n->s || n->v;
    if (n->op == N_CALL || n->op == N_GFX) return 100;
    a = besoin(n->l);
    b = besoin(n->r);
    return a == b ? a + 1 : a > b ? a : b;
}

/* ---- adresses ---- */
int ab, as, av;                    /* résultat d'adrm : registre, zone de pile, décalage */

/* Prépare l'accès à la case d'adresse n. Les adresses fixes sont coupées en tranches de 64
   mots : les variables et les registres d'E/S voisins partagent ainsi le même registre. */
void adrm(struct node *n) {
    int s, v, t;
    s = v = 0;
    if (n->op == ADD && estcst(n->r)) { v = n->r->v; n = n->l; }
    as = 0;
    if (n->op == LI) {
        s = n->s;
        v = w16(v + n->v);
        if (s > 0 && s < Z_VAR) { ab = 6; as = s; av = v; return; }
        t = (v + 32) & ~63;
        ab = charge(s, t);
        av = w16(v - t);
        return;
    }
    ab = gx(n, 0);
    if (v < -32 || v > 31) {
        t = (v + 32) & ~63;
        s = nreg();
        em3(ADD, s, ab, charge(0, t));
        ab = s;
        v -= t;
    }
    av = v;
}
int lism(int d) {                  /* lit la case préparée */
    struct ins *i;
    i = em(LW, d ? d : nreg(), ab);
    i->s = as; i->v = av;
    return i->d;
}
void ecrm(int r) {
    struct ins *i;
    i = em(SW, 0, ab);
    i->b = r; i->s = as; i->v = av;
}

/* ---- comparaisons et branchements ---- */

/* « a c v » peut-il se faire par ADDI R0,a,-v (compare() ajoute 1 à v pour LE, GTU et LEU) ?
   Un saut peut être inversé plus tard : GT et LE doivent marcher tous les deux. */
int imm(int c, int v) {
    if (c == GT || c == LE) return v >= -31 && v <= 31;
    if (c >= LE) {
        if (v == -1 && c >= GTU) return 0;
        v++;
    }
    return v >= -31 && v <= 32;
}

/* Émet op (BR ou SET) + condition c sur le résultat de n->l et n->r. */
struct ins *emcmp(int op, int d, struct node *n, int c) {
    struct ins *i;
    int a, b, s, v;
    b = s = 0;
    if (n->op >= SET && n->op < SET + 10) {
        v = n->r->v;
        /* petite constante : ADDI R0,Ra,-k fait la comparaison */
        if (estcst(n->r) && imm(c, v)) { a = gx(n->l, 0); s = v; }
        else if (besoin(n->r) > besoin(n->l)) { b = gx(n->r, 0); a = gx(n->l, 0); }
        else { a = gx(n->l, 0); b = gx(n->r, 0); }
    } else a = gx(n, 0);
    i = em(op + c, d, a);
    i->b = b; i->s = s;
    return i;
}

/* Saute à l'étiquette lab si n est vrai (sens 1) ou faux (sens 0). */
void br(struct node *n, int sens, int lab) {
    int o, c, x;
    o = n->op;
    if (o == N_NON) br(n->l, !sens, lab);
    else if (o == N_ET || o == N_OU) {
        x = lab;
        if ((o == N_OU) != sens) x = netiq();
        br(n->l, o == N_OU, x);
        br(n->r, sens, lab);
        if (x != lab) ici(x);
    } else if (o == LI) { if ((n->v || n->s) == sens) saut(lab); }
    else if (o == N_VIRG) { gv(n->l); br(n->r, sens, lab); }
    else {
        c = o >= SET && o < SET + 10 ? o - SET : NE;
        emcmp(BR, 0, n, sens ? c : c ^ 1)->v = lab;
    }
}

/* ---- divisions par une constante ---- */

/* n / c : le multiplicateur m et le décalage k tels que n * m >> 16 >> k soit exact.
   lim = 0 : n sur 16 bits sans signe ; 1 : avec signe. Rend 1 si m déborde de 16 bits. */
int dm, dk;
int magique(int c, int lim) {
    unsigned q, r, e, haut;
    int k;
    r = 1; q = 0; haut = 0;                        /* 2^(16 + k) = q * c + r */
    for (k = -16; ; k++) {
        if (k >= 0) {
            e = c - r;
            if (e < 1 << (k + lim) || !lim && e == 1 << k) break;
        }
        haut |= q >> 15 & 1;
        q = q * 2 & 0xFFFF;
        r *= 2;
        if (r >= c) { r -= c; q++; }
    }
    dm = w16(q + 1);
    dk = k;
    return haut || q == 0xFFFF;
}

int bin(int op, int a, int b) {    /* a op b dans un nouveau registre */
    int d;
    d = nreg();
    em3(op, d, a, b);
    return d;
}
int binc(int op, int a, int v) { return v ? bin(op, a, charge(0, v)) : a; }

int quotient(int a, int c, int signe) {            /* a / c, c > 0, pas une puissance de 2 */
    int t, u;
    if (!signe) {
        if (magique(c, 0)) {
            t = binc(MULHU, a, dm);
            u = binc(SRL, bin(SUB, a, t), 1);
            return binc(SRL, bin(ADD, u, t), dk - 1);
        }
        return binc(SRL, binc(MULHU, a, dm), dk);
    }
    magique(c, 1);
    t = binc(MULH, a, dm);
    if (dm < 0) t = bin(ADD, t, a);
    return bin(ADD, binc(SRA, t, dk), binc(SRL, a, 15));
}

/* Division ou reste par la constante c. Rend 0 s'il vaut mieux l'instruction. */
int divc(int op, struct node *l, int c, int d) {
    int a, t, k, x, m;
    if (!c || op < DIV && c < 0 || c == -32768) return 0;
    a = gx(l, 0);
    m = c < 0 ? -c : c;
    k = log2de(m);
    if (!d) d = nreg();
    if (k < 0) {
        t = quotient(a, m, op >= DIV);
        if (op == DIVU || op == DIV) em3(c < 0 ? SUB : ADD, d, 0, t);
        else em3(SUB, d, a, binc(MUL, t, m));
        return d;
    }
    /* avec signe, par 2^k : l'arrondi va vers 0 */
    x = netiq();
    t = nreg();
    m--;
    em(MOV, t, a);
    if (op == DIV) {
        if (k) {
            emv(BR + GE, 0, t, x);
            if (m < 32) emv(ADDI, t, t, m); else em3(ADD, t, t, charge(0, m));
            ici(x);
            t = binc(SRA, t, k);
        }
        em3(c < 0 ? SUB : ADD, d, 0, t);
    } else {
        a = charge(0, m);
        emv(BR + GE, 0, t, x);
        em3(SUB, t, 0, t);
        em3(AND, t, t, a);
        em3(SUB, t, 0, t);
        m = netiq();
        saut(m);
        ici(x);
        em3(AND, t, t, a);
        ici(m);
        em(MOV, d, t);
    }
    return d;
}

/* ---- appels ---- */
void copie(int n, int src) {       /* recopie n mots de (src) vers (ab), ou des zéros si src < 0 */
    int x, t, p, q;
    if (!as && av + n > 31) { p = nreg(); emv(ADDI, p, ab, av); ab = p; av = 0; }
    if (n <= 6) {
        for (x = 0; x < n; x++) {
            t = 0;
            if (src >= 0) { t = nreg(); emv(LW, t, src, x); }
            em(SW, 0, ab)->b = t;
            pos->s = as; pos->v = av + x;
        }
        return;
    }
    p = nreg(); q = nreg(); t = nreg();
    if (as) { em(LI, p, 0)->s = as; pos->v = av; }
    else emv(ADDI, p, ab, av);
    if (src >= 0) em(MOV, q, src);
    emv(LI, t, 0, n);
    em(LBEG, 0, 0);
    ici(x = netiq());
    n = 0;
    if (src >= 0) { n = nreg(); em(LW, n, q); emv(ADDI, q, q, 1); }
    em(SW, 0, p)->b = n;
    emv(ADDI, p, p, 1);
    emv(ADDI, t, t, -1);
    emv(BR + NE, 0, t, x);
    em(LEND, 0, 0);
}

int gappel(struct node *n, int d) {                /* d = -1 : résultat inutile */
    struct node *a, *f;
    struct ins *i;
    int k, r;
    f = n->l;
    /* d'abord les arguments qui appellent eux-mêmes une fonction */
    for (a = n->r; a; a = a->r) {
        a->s = besoin(a->l) >= 100;
        if (a->s) a->v = gx(a->l, 0);
    }
    k = 0;
    for (a = n->r; a; a = a->r) if (++k > 3) {
        r = a->s ? a->v : gx(a->l, 0);
        i = em(SW, 0, 6);
        i->b = r; i->s = Z_ARG4; i->v = k - 4;
        if (k - 3 > nent) nent = k - 3;
    }
    r = 0;
    if (f->op != LI) r = gx(f, 0);
    k = 0;
    for (a = n->r; a && k < 3; a = a->r) {
        k++;
        if (a->s) em(MOV, k, a->v); else gx(a->l, k);
    }
    i = em(CALL, 0, r);
    i->v = n->v;
    i->b = 0x8E;                   /* détruits : R1, R2, R3, R7 */
    if (!r) {
        i->s = f->s;
        if (f->s > 0 && syms[f->s].c) i->b = syms[f->s].c;
    }
    if (d < 0 || d == 1) return 1;
    if (!d) d = nreg();
    em(MOV, d, 1);
    return d;
}

void ggfx(struct node *a) {        /* gfx(m0, m1, …) : un SW par mot vers GFX_CMD */
    struct node *x;
    int r;
    for (x = a; x; x = x->r) {
        x->s = besoin(x->l) >= 100;
        if (x->s) x->v = gx(x->l, 0);
    }
    for (; a; a = a->r) {
        r = a->s ? a->v : gx(a->l, 0);
        ab = charge(0, 0xF0C0);
        as = 0;
        av = 0xF0A3 - 0xF0C0;
        ecrm(r);
    }
}

/* ---- valeur d'une expression ---- */
int contient(struct node *n, int v) {              /* n cite-t-il la variable v ? */
    if (!n) return 0;
    if (n->op == N_VAR) return n->v == v;
    return contient(n->l, v) || contient(n->r, v);
}
int simple(struct node *n) { return n->op == N_VAR || n->op == LI; }

struct node *enreg(struct node *n) {               /* valeur mise à l'abri dans un registre */
    int r;
    if (simple(n)) return n;
    r = gx(n, 0);
    return varloc(r, n->t);
}

/* Calcule n et rend le registre qui contient sa valeur : d si d != 0, sinon au choix. Une
   variable rend son propre registre, sans copie. d n'est écrit qu'à la fin du calcul. */
int gx(struct node *n, int d) {
    struct node *l, *r;
    int o, a, b, x, s;
    o = n->op; l = n->l; r = n->r;
    if (o < ADDI) {
        if (o >= DIVU && estcst(r)) {
            a = divc(o, l, r->v, d);
            if (a) return a;
        }
        if (o == ADD && estcst(r)) {
            a = gx(l, 0);
            b = r->v;
            if (!d) d = nreg();
            if (b >= -32 && b <= 31) emv(ADDI, d, a, b);
            else if (b < 0 && b >= -255 && !r->s) em3(SUB, d, a, charge(0, -b));
            else em3(ADD, d, a, charge(0, b));
            return d;
        }
        if (o == SLL && estcst(r) && r->v == 1) { o = ADD; a = b = gx(l, 0); }
        else if (besoin(r) > besoin(l)) { b = gx(r, 0); a = gx(l, 0); }
        else { a = gx(l, 0); b = gx(r, 0); }
        if (!d) d = nreg();
        em3(o, d, a, b);
        return d;
    }
    if (o >= SET && o < SET + 10) {
        if (!d) d = nreg();
        emcmp(SET, d, n, o - SET);
        return d;
    }
    switch (o) {
    case LI:
        if (!d) return charge(n->s, n->v);
        emv(LI, d, 0, n->v);
        pos->s = n->s;
        return d;
    case N_VAR:
        if (!d || d == n->v) return n->v;
        em(MOV, d, n->v);
        return d;
    case N_MEM:
        adrm(l);
        return lism(d);
    case N_AFF:
        if (l->t->k == T_STR) {
            if (r->op != N_MEM) erreur("struct interdite ici");
            a = gx(r->l, 0);
            adrm(l->l);
            copie(l->t->n, a);
            return 0;
        }
        if (l->op == N_VAR) { a = gx(r, l->v); break; }
        if (besoin(r) >= besoin(l->l)) { a = gx(r, 0); adrm(l->l); }
        else {
            adrm(l->l);
            b = ab; x = as; s = av;
            a = gx(r, 0);
            ab = b; as = x; av = s;
        }
        ecrm(a);
        break;
    case N_OPA:
        if (l->op == N_VAR) {
            a = gx(mk(n->v, l->t, varloc(l->v, l->t), r), l->v);
            /* mk a pu rendre la variable elle-même : x += 0 */
            break;
        }
        if (besoin(r) >= 100) r = enreg(r);
        adrm(l->l);
        b = ab; x = as; s = av;
        a = lism(0);
        a = gx(mk(n->v, l->t, varloc(a, l->t), r), 0);
        ab = b; as = x; av = s;
        ecrm(a);
        break;
    case N_POST:
        if (l->op == N_VAR) {
            a = d ? d : nreg();
            em(MOV, a, l->v);
            gx(mk(ADD, l->t, varloc(l->v, l->t), r), l->v);
            return a;
        }
        adrm(l->l);
        b = ab; x = as; s = av;
        a = lism(0);
        r = mk(ADD, l->t, varloc(a, l->t), r);
        o = gx(r, 0);
        ab = b; as = x; av = s;
        ecrm(o);
        break;
    case N_CALL:
        return gappel(n, d);
    case N_COND:
        if (!d) d = nreg();
        x = netiq();
        if (simple(r->r) && besoin(l) < 100 && !contient(l, d) && !contient(r->l, d)) {
            gx(r->r, d);
            br(l, 0, x);
            gx(r->l, d);
            ici(x);
            return d;
        }
        br(l, 0, x);
        gx(r->l, d);
        s = netiq();
        saut(s);
        ici(x);
        gx(r->r, d);
        ici(s);
        return d;
    case N_VIRG:
        gv(l);
        return gx(r, d);
    case N_ET: case N_OU: case N_NON:
        if (!d) d = nreg();
        x = netiq(); s = netiq();
        br(n, 0, x);
        emv(LI, d, 0, 1);
        saut(s);
        ici(x);
        em(LI, d, 0);
        ici(s);
        return d;
    default:
        ggfx(r);
        return 0;
    }
    if (d && d != a) { em(MOV, d, a); return d; }
    return a;
}

/* Expression dont la valeur ne sert pas. */
void gv(struct node *n) {
    struct node *l, *r;
    int o, x, y;
    o = n->op; l = n->l; r = n->r;
    if (o == N_POST) { n->op = N_OPA; gx(n, 0); }
    else if (o == N_CALL) gappel(n, -1);
    else if (o == N_VIRG) { gv(l); gv(r); }
    else if (o == N_ET || o == N_OU) {
        x = netiq();
        br(l, o == N_OU, x);
        gv(r);
        ici(x);
    } else if (o == N_COND) {
        x = netiq(); y = netiq();
        br(l, 0, x);
        gv(r->l);
        saut(y);
        ici(x);
        gv(r->r);
        ici(y);
    } else if (!simple(n)) gx(n, 0);
}
