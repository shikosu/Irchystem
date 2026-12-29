/* ccexp.c : expressions -> arbre. Les constantes sont calculées ici, sur 16 bits. */

struct type *nvtype(int k, struct type *b, int n) {
    struct type *t;
    if (ntyp == NTYP) erreur("trop de types");
    t = types + ntyp++;
    t->k = k; t->b = b; t->n = n;
    t->p = 0; t->m = 0;
    return t;
}
struct type *ptr(struct type *t) {
    if (!t->p) t->p = nvtype(T_PTR, t, 1);
    return t->p;
}
int nonsigne(struct type *t) { return t->k >= T_UNS; }

struct node *nd(int op, struct type *t, struct node *l, struct node *r) {
    struct node *n;
    if (nnod == NNOD) erreur("expression trop longue");
    n = nods + nnod++;
    n->op = op; n->t = t; n->l = l; n->r = r;
    n->v = n->s = 0;
    return n;
}
struct node *con(int v, struct type *t) {
    struct node *n;
    n = nd(LI, t, 0, 0);
    n->v = w16(v);
    return n;
}
struct node *adrs(int s, int v, struct type *t) {  /* adresse symbolique */
    struct node *n;
    n = con(v, t);
    n->s = s;
    return n;
}
int estcst(struct node *n) { return n->op == LI && !n->s; }

int calc(int o, int a, int b) {
    unsigned ua, ub;
    ua = a & 0xFFFF; ub = b & 0xFFFF;
    switch (o) {
    case ADD: a += b; break;
    case SUB: a -= b; break;
    case AND: a &= b; break;
    case OR: a |= b; break;
    case XOR: a ^= b; break;
    case SLL: a = ua << (b & 15); break;
    case SRL: a = ua >> (b & 15); break;
    case SRA: a >>= b & 15; break;
    case MUL: a = ua * ub; break;
#ifdef IM1
    case MULHU: a = mulhu(a, b); break;
    case MULH: a = mulh(a, b); break;
#else
    case MULHU: a = ua * ub >> 16; break;
    case MULH: a = a * b >> 16; break;
#endif
    case DIVU: a = ub ? ua / ub : 0xFFFF; break;   /* division par 0 : comme le processeur */
    case REMU: a = ub ? ua % ub : ua; break;
    case DIV: a = b ? a / b : -1; break;
    case REM: a = b ? a % b : a; break;
    case SET + EQ: return a == b;
    case SET + NE: return a != b;
    case SET + LT: return a < b;
    case SET + GE: return a >= b;
    case SET + GT: return a > b;
    case SET + LE: return a <= b;
    case SET + LTU: return ua < ub;
    case SET + GEU: return ua >= ub;
    case SET + GTU: return ua > ub;
    case SET + LEU: return ua <= ub;
    }
    return w16(a);
}

int log2de(int v) {                /* n si v = 2^n, -1 sinon */
    int n;
    for (n = 0; n < 16; n++) if (((v ^ 1 << n) & 0xFFFF) == 0) return n;
    return -1;
}
int commut(int o) { return o == ADD || o >= AND && o <= XOR || o >= MUL && o <= MULH; }

/* x + constante, rangé x à gauche */
int pluscst(struct node *n) { return n->op == ADD && n->r->op == LI; }

/* Fabrique l'opération o, simplifiée. Une constante finit toujours à droite, et les
   constantes ajoutées remontent : tab[i + 1] devient (tab + i) + 1, donc LW 1(R). */
struct node *mk(int o, struct type *t, struct node *l, struct node *r) {
    struct node *x;
    int v;
    if (estcst(l) && estcst(r)) return con(calc(o, l->v, r->v), t);
    if (commut(o) && l->op == LI) { x = l; l = r; r = x; }
    if (o == SUB) {
        if (estcst(r)) { o = ADD; r = con(-r->v, tint); }
        else if (pluscst(l)) return mk(ADD, t, mk(SUB, t, l->l, r), l->r);
        else if (pluscst(r) && !r->r->s) return mk(ADD, t, mk(SUB, t, l, r->l), con(-r->r->v, tint));
        else if (l->op == LI && r->op == LI && l->s == r->s) return con(l->v - r->v, t);
    }
    if (o == ADD) {
        if (r->op == LI) {
            if (pluscst(l) && !(l->r->s && r->s)) {
                r = adrs(l->r->s + r->s, l->r->v + r->v, tint);
                l = l->l;
            }
            if (l->op == LI && !(l->s && r->s)) return adrs(l->s + r->s, l->v + r->v, t);
        } else if (pluscst(l)) return mk(ADD, t, mk(ADD, t, l->l, r), l->r);
        else if (pluscst(r)) return mk(ADD, t, mk(ADD, t, l, r->l), r->r);
    }
    if (estcst(r)) {
        v = r->v;
        if (o == MUL) {
            if (pluscst(l) && !l->r->s) return mk(ADD, t, mk(MUL, t, l->l, r), con(calc(MUL, l->r->v, v), tint));
            if (v == -1) return mk(SUB, t, con(0, tint), l);
            if (log2de(v) >= 0) { o = SLL; v = log2de(v); }
        } else if (o == DIVU && log2de(v) >= 0) { o = SRL; v = log2de(v); }
        else if (o == REMU && log2de(v) >= 0) { o = AND; v--; }
        else if (o == DIV && v == 1) o = ADD, v = 0;
        if (!v && (o == ADD || o >= OR && o <= SRA) || v == -1 && o == AND) { l->t = t; return l; }
        if (v != r->v) r = con(v, tint);
    }
    return nd(o, t, l, r);
}

/* ---- comparaisons ---- */
int retourne(int c) { return c < LT ? c : c < GT ? c + 4 : c - 4; }        /* a c b = b c' a */

struct node *cmp(int c, struct node *l, struct node *r) {
    struct node *x;
    int v;
    if (c >= LT && (nonsigne(l->t) || nonsigne(r->t))) c += 2;
    if (l->op == LI && r->op != LI) { x = l; l = r; r = x; c = retourne(c); }
    if (estcst(r)) {
        v = r->v;
        if (estcst(l)) return con(calc(SET + c, l->v, v), tint);
        if (c < LT) {
            if (pluscst(l) && !l->r->s) return cmp(c, l->l, con(v - l->r->v, tint));
            if (!v && l->op >= SET && l->op < SET + 10) {          /* (a < b) == 0 */
                if (c == EQ) l->op = ((l->op - SET) ^ 1) + SET;
                return l;
            }
            if (!v && l->op == AND && estcst(l->r) && l->r->v == w16(0x8000))
                return cmp(c == EQ ? GE : LT, mk(ADD, tint, l->l, con(0, tint)), r);
        }
        if (!v && (c == GTU || c == LEU)) c = c == GTU ? NE : EQ;
    }
    return nd(SET + c, tint, l, r);
}

struct node *non(struct node *n) {
    if (n->op == N_ET || n->op == N_OU) return nd(N_NON, tint, n, 0);
    if (n->op == N_NON) return n->l;
    return cmp(EQ, n, con(0, tint));
}

/* ---- vérifications ---- */
void scal(struct node *n) {        /* la valeur doit tenir dans un registre */
    if (n->t->k == T_VOID) erreur("valeur void inutilisable");
    if (n->t->k == T_STR) erreur("struct interdite ici");
}
void modif(struct node *n) {
    if (n->op != N_VAR && n->op != N_MEM) erreur("affectation impossible");
}
int taille(struct type *t) {
    if (!t->n || t->k == T_FUN || t->k == T_VOID) erreur("taille inconnue");
    return t->n;
}

struct node *decn;                 /* dernier tableau devenu pointeur, et son type */
struct type *dect;

/* La case d'adresse a et de type t. Un tableau devient l'adresse de sa première case. */
struct node *mem(struct node *a, struct type *t) {
    if (t->k == T_FUN) { a->t = t; return a; }
    if (t->k == T_ARR) {
        a->t = ptr(t->b);
        decn = a;
        dect = t;
        return a;
    }
    return nd(N_MEM, t, a, 0);
}

int pas(struct type *t) { return t->k == T_PTR ? taille(t->b) : 1; }

/* l + r ou l - r, pointeurs compris. */
struct node *plus(int o, struct node *l, struct node *r) {
    struct node *x;
    struct type *t;
    int n;
    if (o == ADD && r->t->k == T_PTR && l->t->k != T_PTR) { x = l; l = r; r = x; }
    t = nonsigne(l->t) || nonsigne(r->t) ? tuns : tint;
    if (l->t->k == T_PTR) {
        n = pas(l->t);
        if (r->t->k == T_PTR) {
            if (o == ADD) erreur("addition de deux pointeurs");
            l = mk(SUB, tint, l, r);               /* toujours un multiple de n */
            return log2de(n) >= 0 ? mk(SRA, tint, l, con(log2de(n), tint)) : mk(DIV, tint, l, con(n, tint));
        }
        r = mk(MUL, tint, r, con(n, tint));
        t = l->t;
    }
    return mk(o, t, l, r);
}

struct node *expr(void);
struct node *affect(void);
struct node *unaire(void);
struct type *spectype(void);
struct type *decl(struct type *t);
int esttype(void);
int chaine(int s);
void placevar(struct sym *s);

struct node *fbin(int j, struct node *l, struct node *r) {         /* opérateur du mot j */
    int u;
    scal(l); scal(r);
    u = nonsigne(l->t) || nonsigne(r->t);
    switch (j) {
    case '+': return plus(ADD, l, r);
    case '-': return plus(SUB, l, r);
    case '*': j = MUL; break;
    case '/': j = u ? DIVU : DIV; break;
    case '%': j = u ? REMU : REM; break;
    case '&': j = AND; break;
    case '|': j = OR; break;
    case '^': j = XOR; break;
    case J_DG: j = SLL; u = nonsigne(l->t); break;
    case J_DD: u = nonsigne(l->t); j = u ? SRL : SRA; break;
    case '<': return cmp(LT, l, r);
    case '>': return cmp(GT, l, r);
    case J_INF: return cmp(LE, l, r);
    case J_SUP: return cmp(GE, l, r);
    case J_EGA: return cmp(EQ, l, r);
    case J_DIF: return cmp(NE, l, r);
    default: return nd(j == J_ET ? N_ET : N_OU, tint, l, r);
    }
    return mk(j, u ? tuns : tint, l, r);
}

int prio(int j) {                  /* force d'un opérateur à deux opérandes, 0 = aucun */
    switch (j) {
    case '*': case '/': case '%': return 10;
    case '+': case '-': return 9;
    case J_DG: case J_DD: return 8;
    case '<': case '>': case J_INF: case J_SUP: return 7;
    case J_EGA: case J_DIF: return 6;
    case '&': return 5;
    case '^': return 4;
    case '|': return 3;
    case J_ET: return 2;
    case J_OU: return 1;
    }
    return 0;
}

/* Adresse d'une variable : si elle était dans un registre, elle va en mémoire. Les
   instructions déjà produites seront corrigées avant l'optimisation (enmem, ccopt.c). */
int nsca;
struct node *adresse(struct node *n) {
    int v;
    if (n->op == N_VAR) {
        v = n->v;
        if (!vk[v]) { vs[v] = Z_SCA; vv[v] = nsca++; }
        vk[v] |= 10;
        return adrs(vs[v], vv[v], ptr(n->t));
    }
    if (n->op == N_MEM) { n->l->t = ptr(n->t); return n->l; }
    if (n->t->k == T_FUN) { n->t = ptr(n->t); return n; }
    if (n == decn) { n->t = ptr(dect); return n; }
    erreur("adresse impossible");
    return n;
}

struct node *varloc(int v, struct type *t) {
    struct node *n;
    n = nd(N_VAR, t, 0, 0);
    n->v = v;
    return n;
}

struct node *champ(struct node *n) {               /* n->champ ou n.champ, sur l'adresse */
    struct sym *m;
    suiv();
    if (jt != J_ID) erreur("nom de champ attendu");
    if (n->t->k != T_PTR || n->t->b->k != T_STR) erreur("struct attendue");
    for (m = n->t->b->m; m && m->n != jn; m = m->x) ;
    if (!m) inconnu("champ inconnu", jn);
    suiv();
    return mem(mk(ADD, tuns, n, con(m->v, tint)), m->t);
}

struct node *appel(struct node *f) {               /* f suivi de ses arguments ; jt == '(' */
    struct node *n, *a, *q;
    struct type *t;
    int na;
    t = f->t;
    if (t->k == T_PTR) t = t->b;
    if (t->k != T_FUN) erreur("ce n'est pas une fonction");
    suiv();
    n = nd(N_CALL, t->b, f, 0);
    q = 0;
    for (na = 0; jt != ')'; na++) {
        if (na) attend(',');
        a = affect();
        scal(a);
        a = nd(0, tint, a, 0);
        if (q) q->r = a; else n->r = a;
        q = a;
    }
    suiv();
    n->v = na;
    if (t->n >= 0 && (t->n & 0xFF) != na && !(t->n & 256 && na >= (t->n & 0xFF)))
        erreur("mauvais nombre d'arguments");
    return n;
}

struct node *nommee(struct sym *s) {               /* valeur d'un nom */
    struct node *n;
    switch (s->k) {
    case S_CST: return con(s->v, s->t);
    case S_LOC: return varloc(s->v, s->t);
#ifdef DEBOG
    case S_TAB: return mem(adrs(s->a ? s->a : Z_TAB, s->v, tuns), s->t);
#else
    case S_TAB: return mem(adrs(Z_TAB, s->v, tuns), s->t);
#endif
    case S_VAR:
        if (!s->a) placevar(s);
        return mem(adrs(s->a, s->v, tuns), s->t);
    case S_FUN: return adrs(s - syms, 0, s->t);
    case S_INT:                    /* mulh, mulhu, gfx */
        n = adrs(s - syms, 0, s->t);
        if (jt != '(') erreur("'(' attendue");
        n = appel(n);
        if (s->v) return mk(s->v, s->t->b, n->r->l, n->r->r->l);
        n->op = N_GFX;
        return n;
    }
    inconnu("valeur attendue", s->n);
    return 0;
}

struct node *primaire(void) {
    struct node *n;
    struct sym *s;
    if (jt == J_NB) { n = con(jv, jty); suiv(); return n; }
    if (jt == J_CH) return adrs(-chaine(0), 0, ptr(tchr));
    if (jt == J_ID) {
        s = js;
        if (!s) inconnu("nom inconnu", jn);
        suiv();
        return nommee(s);
    }
    if (jt != '(') erreur("expression attendue");
    suiv();
    n = expr();
    attend(')');
    return n;
}

struct node *incr(struct node *n, int j, int apres) {
    struct node *r;
    modif(n); scal(n);
    r = con(j == J_PP ? pas(n->t) : -pas(n->t), tint);
    n = nd(apres ? N_POST : N_OPA, n->t, n, r);
    n->v = ADD;
    return n;
}

struct node *unaire(void) {
    struct node *n, *i;
    struct type *t;
    int j;
    j = jt;
    if (j == '-' || j == '!' || j == '~' || j == '*' || j == '&' || j == '+' || j == J_PP || j == J_MM) {
        suiv();
        n = unaire();
        if (j == '&') return adresse(n);
        scal(n);
        if (j == '*') {
            if (n->t->k == T_FUN) return n;
            if (n->t->k != T_PTR) erreur("pointeur attendu");
            return mem(n, n->t->b);
        }
        if (j == '!') return non(n);
        if (j == J_PP || j == J_MM) return incr(n, j, 0);
        t = nonsigne(n->t) ? tuns : tint;
        if (j == '-') return mk(SUB, t, con(0, tint), n);
        if (j == '~') return mk(XOR, t, n, con(-1, tint));
        return n;
    }
    if (j == J_SIZEOF) {
        suiv();
        j = nnod;
        if (jt == '(') {
            suiv();
            if (esttype()) t = decl(spectype());
            else { n = expr(); t = n == decn ? dect : n->t; }
            attend(')');
        } else { n = unaire(); t = n == decn ? dect : n->t; }
        nnod = j;
        return con(taille(t), tuns);
    }
    if (j == '(') {                /* conversion : rien à calculer, tout fait 16 bits */
        suiv();
        if (esttype()) {
            t = decl(spectype());
            attend(')');
            n = unaire();
            if (t->k != T_VOID) scal(n);
            n->t = t;
            return n;
        }
        n = expr();
        attend(')');
    } else n = primaire();
    while (1) {
        if (jt == '[') {
            suiv();
            i = expr();
            scal(n); scal(i);
            n = plus(ADD, n, i);
            if (n->t->k != T_PTR) erreur("tableau attendu");
            n = mem(n, n->t->b);
            attend(']');
        } else if (jt == '(') n = appel(n);
        else if (jt == J_FL) n = champ(n);
        else if (jt == '.') {
            if (n->op != N_MEM || n->t->k != T_STR) erreur("struct attendue");
            n->l->t = ptr(n->t);
            n = champ(n->l);
        } else if (jt == J_PP || jt == J_MM) { n = incr(n, jt, 1); suiv(); }
        else return n;
    }
}

struct node *binaire(int p) {
    struct node *n;
    int j, q;
    n = unaire();
    while ((q = prio(jt)) >= p) {
        j = jt;
        suiv();
        n = fbin(j, n, binaire(q + 1));
    }
    return n;
}

struct node *condit(void) {
    struct node *n, *a, *b;
    struct type *t;
    n = binaire(1);
    if (jt != '?') return n;
    suiv();
    scal(n);
    a = expr();
    attend(':');
    b = condit();
    if (a->t->k == T_STR || b->t->k == T_STR) scal(a), scal(b);
    t = a->t->k == T_PTR || a->t->k == T_VOID || !nonsigne(b->t) ? a->t : b->t;
    if (estcst(n)) {
        if (!n->v) a = b;
        a->t = t;
        return a;
    }
    return nd(N_COND, t, n, nd(0, tint, a, b));
}

struct node *affect(void) {
    struct node *n, *r;
    int o;
    n = condit();
    if (jt == '=') {
        suiv();
        modif(n);
        r = affect();
        if (n->t->k == T_STR) { if (r->t != n->t) erreur("struct differente"); }
        else scal(r);
        return nd(N_AFF, n->t, n, r);
    }
    if (jt == J_OPA) {
        o = jv;
        suiv();
        modif(n);
        r = affect();
        scal(n); scal(r);
        if (o == '-' || o == '+') {
            if (n->t->k == T_PTR) r = mk(MUL, tint, r, con(pas(n->t), tint));
            o = o == '-' ? SUB : ADD;
        } else o = fbin(o, varloc(8, n->t), varloc(9, r->t))->op;
        n = nd(N_OPA, n->t, n, r);
        n->v = o;
    }
    return n;
}

struct node *expr(void) {
    struct node *n;
    n = affect();
    while (jt == ',') {
        suiv();
        n = nd(N_VIRG, 0, n, affect());
        n->t = n->r->t;
    }
    return n;
}

int cste(void) {                   /* constante connue à la compilation */
    struct node *n;
    int v, m;
    m = nnod;
    n = condit();
    if (!estcst(n)) erreur("constante attendue");
    v = n->v;
    nnod = m;
    return v;
}
