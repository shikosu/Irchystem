/* ccdecl.c : types, déclarations, initialisations, instructions, fonctions. */

struct nom *dnom;                  /* nom déclaré par decl(), 0 = aucun */
int stoc;                          /* J_STATIC, J_EXTERN, J_TYPEDEF ou 0 */
int fige;                          /* « const » vu */

enum { NPAR = 12 };
struct nom *pnom[NPAR];            /* paramètres de la dernière fonction déclarée */
struct type *ptyp[NPAR];

struct sym *fsym;                  /* fonction en cours, 0 = hors d'une fonction */
int lbrk, lcont;                   /* où vont break et continue */
/* Valeurs et étiquettes des switch ouverts. Elles ne servent que pendant la lecture d'une fonction, et
   tc[], td[] seulement pendant son optimisation : elles prennent leur place (400 mots de RAM). */
#define casv tc
#define casl td
int ncas;
int cbase;                         /* celles du switch en cours commencent ici */
int defaut;                        /* étiquette de default, 0 = aucun */
int nsw;                           /* switch ouverts */
int sbloc;                         /* début des symboles du bloc en cours */
int tabmax;

int nvar;                          /* mots du bloc __v : petites variables globales */
struct sym *varp, *varq;           /* leur liste */

/* ---- types ---- */
struct type *partage(int k, struct type *b, int n) {               /* un seul type identique */
    struct type *t;
    for (t = types; t < types + ntyp; t++) if (t->k == k && t->b == b && t->n == n) return t;
    return nvtype(k, b, n);
}

int esttype(void) {
    if (jt == J_ID) return js && js->k == S_TYP;
    return jt >= J_INT && jt <= J_SIGNED;
}

struct type *spstruct(void) {      /* struct nom, struct nom { … }, struct { … } */
    struct type *t, *u, *w;
    struct sym *s, *m, *f;
    struct nom *n;
    int i, *p;
    suiv();
    t = 0;
    if (jt == J_ID) {
        /* les noms de struct vivent à part : « struct p p; » est permis */
        b0(B_NOM);
        p = txt + jn->tx;
        idl = *p++;
        for (i = 0; i < idl; i++) id[i] = i & 1 ? p[i >> 1] >> 8 : p[i >> 1] & 255;
        id[idl++] = '.';
        n = nomme();
        s = js;
        if (!s) s = nouv(S_TAG, nvtype(T_STR, 0, 0), n, 0);
        t = s->t;
        suiv();
        if (jt != '{') return t;
        if (t->n) erreur("struct deja definie");
    } else t = nvtype(T_STR, 0, 0);
    attend('{');
    i = 0;
    f = 0;
    while (jt != '}') {
        u = spectype();
        do {
            w = decl(u);
            if (!dnom) erreur("nom attendu");
            m = nouv(S_CHP, w, 0, i);
            m->n = dnom;
            i += taille(w);
            if (f) f->x = m; else t->m = m;
            f = m;
        } while (si(','));
        attend(';');
    }
    suiv();
    t->n = i;
    return t;
}

struct type *spenum(void) {
    struct nom *n;
    int v;
    suiv();
    if (jt == J_ID) suiv();
    if (si('{')) {
        v = 0;
        while (jt != '}') {
            if (jt != J_ID) erreur("nom attendu");
            n = jn;
            suiv();
            if (si('=')) v = cste();
            nouv(S_CST, tint, n, v);
            v = w16(v + 1);
            if (!si(',')) break;
        }
        attend('}');
    }
    return tint;
}

struct type *spectype(void) {
    struct type *t, *u;
    int st, f;
    st = f = 0;
    t = 0;
    while (esttype()) {
        u = 0;
        if (jt == J_ID) {
            if (t) break;
            u = js->t;
        } else if (jt == J_CONST) f = 1;
        else if (jt == J_STATIC || jt == J_EXTERN || jt == J_TYPEDEF) st = jt;
        else if (jt == J_VOID) u = tvoid;
        else if (jt == J_CHAR) u = tchr;
        else if (jt == J_UNSIGNED) u = tuns;
        else if (jt == J_INT || jt == J_SIGNED) { if (!t) u = tint; }
        else if (jt == J_STRUCT || jt == J_ENUM) {
            t = jt == J_ENUM ? spenum() : spstruct();
            continue;
        }
        if (u) t = u;
        suiv();
    }
    if (!t) erreur("type attendu");
    stoc = st;
    fige = f;
    return t;
}

/* Paramètres entre parenthèses : le nombre, + 256 si « ... », -1 si rien n'est dit. */
int params(void) {
    struct nom *nn[NPAR];
    struct type *tt[NPAR], *t;
    int n, i, st;
    suiv();
    if (si(')')) return -1;
    st = stoc;
    n = i = 0;
    do {
        if (jt == J_ETC) { suiv(); i = 256; break; }
        t = decl(spectype());
        if (t->k == T_VOID) { if (n) erreur("parametre void"); break; }
        if (t->k == T_ARR) t = ptr(t->b);
        if (t->k == T_FUN) t = ptr(t);
        if (t->k == T_STR) erreur("struct interdite ici");
        if (n == NPAR) erreur("trop de parametres");
        nn[n] = dnom;
        tt[n++] = t;
    } while (si(','));
    attend(')');
    stoc = st;
    for (st = 0; st < n; st++) { pnom[st] = nn[st]; ptyp[st] = tt[st]; }
    return n + i;
}

struct type *suffixe(struct type *t) {             /* [n]… ou (paramètres) */
    int n;
    if (jt == '(') {
        n = params();
        if (t->k == T_ARR || t->k == T_STR) erreur("struct interdite ici");
        return partage(T_FUN, t, n);
    }
    if (!si('[')) return t;
    n = 0;
    if (jt != ']') {
        n = cste();
        if (n < 1) erreur("taille invalide");
    }
    attend(']');
    t = suffixe(t);
    return partage(T_ARR, t, n * taille(t));
}

struct type *decl(struct type *t) {                /* étoiles, nom, suffixes */
    struct nom *n;
    int e, k;
    while (jt == '*' || jt == J_CONST || jt == J_VOLATILE) {
        if (jt == '*') { t = ptr(t); fige = 0; }
        suiv();
    }
    n = 0;
    if (jt == '(') {               /* (*nom)(…) : pointeur de fonction, ou tableau de pointeurs */
        suiv();
        for (e = 0; si('*'); e++) ;
        if (!e) erreur("'*' attendue");
        if (jt == J_ID) { n = jn; suiv(); }
        k = 0;
        if (si('[')) { k = cste(); attend(']'); }
        attend(')');
        t = suffixe(t);
        while (e--) t = ptr(t);
        if (k) t = partage(T_ARR, t, k);
    } else {
        if (jt == J_ID) { n = jn; suiv(); }
        t = suffixe(t);
    }
    dnom = n;
    return t;
}

/* ---- chaînes et données ---- */
int nmot;                          /* mots déjà mis sur la ligne .word en cours */
void finmots(void) { if (nmot) { nmot = 0; nl(); } }
void motd(int s, int v) {          /* un mot de donnée */
    if (nmot == 12) finmots();
    if (nmot++) ecrire(','); else sors(".word ");
    sorsym(s, v);
}

/* Écrit dans les constantes la chaîne en cours ; rend le numéro de son étiquette. */
int chaine(int s) {
    int c, n;
    finmots();
    s = sect;
    section('n');
    eetiq(++nlab);
    sors(".chars \"");
    n = 0;
    while ((c = carac()) >= 0) {
        if (++n == 64) { sors("\"\n.chars \""); n = 0; }
        if (c < 32 || c == '"' || c == 92 || c > 126) {
            sors("\\x");
            ecrire("0123456789ABCDEF"[c >> 4 & 15]);
            ecrire("0123456789ABCDEF"[c & 15]);
        } else ecrire(c);
    }
    sors("\"\n.word 0\n");
    if (s == 'a' || s == 's') section(s);
    suiv();
    return nlab;
}

/* Valeur initiale d'une variable de type t, rangée en v : dans la zone Z_TAB (g = 0) ou dans
   des .word (g = 1). Rend la taille, comptée si le type ne la donne pas. */
void pose(struct type *t, int v, struct node *n, int g) {
    if (g) {
        scal(n);
        if (n->op != LI) erreur("constante attendue");
        motd(n->s, n->v);
    } else gv(nd(N_AFF, t, nd(N_MEM, t, adrs(Z_TAB, v, tuns), 0), n));
    nnod = 0;
}
int initial(struct type *t, int v, int g) {
    struct sym *m;
    struct node *x;
    int k, c;
    nnod = 0;
    k = 0;
    if (t->k == T_ARR && jt == J_CH && t->b->k < T_PTR) {
        do {
            c = carac();
            if (c < 0) { if (t->n && k == t->n) break; c = 0; g |= 2; }
            pose(tint, v + k, con(c, tint), g & 1);
            k++;
        } while (!(g & 2));
        g &= 1;
        suiv();
    } else if (t->k == T_ARR || t->k == T_STR && jt == '{') {
        attend('{');
        m = t->m;
        while (jt != '}') {
            if (t->k == T_STR ? !m : t->n && k >= t->n) erreur("trop de valeurs");
            if (m) { k += initial(m->t, v + k, g); m = m->x; }
            else k += initial(t->b, v + k, g);
            if (!si(',')) break;
        }
        attend('}');
    } else {
        c = si('{');
        x = affect();
        if (t->k != T_STR) scal(x);
        else if (g || x->t != t) erreur("struct differente");
        pose(t, v, x, g);
        if (c) attend('}');
        return t->n;
    }
    if (t->n && k > t->n) erreur("trop de valeurs");
    if (k < t->n) {
        c = t->n - k;
        if (g) while (c--) motd(0, 0);
        else {
            ab = 6; as = Z_TAB; av = v + k;
            copie(c, -1);
        }
        k = t->n;
    }
    return k;
}

/* ---- variables globales ---- */

/* Une petite variable sans valeur de départ reçoit sa place dans __v à sa première
   utilisation : celles d'une même fonction se suivent, et partagent un registre d'adresse. */
void placevar(struct sym *s) {
    s->a = Z_VAR;
    s->v = nvar;
    nvar += taille(s->t);
    if (varq) varq->x = s; else varp = s;
    varq = s;
}

void place(struct sym *s) { sors(".space "); sorn(taille(s->t)); nl(); }
void morceau(struct sym *s) { sors(".func "); sornom(s->n); nl(); }

/* Écrit la variable s : son étiquette, puis sa valeur de départ (jt juste après le « = ») ou
   de la place. */
void definit(struct sym *s, int init) {
    struct type *t;
    int n;
    t = s->t;
    section(!init ? 's' : fige ? 'n' : 'a');
    if (fsym) { s->a = -++nlab; eetiq(nlab); }
    else { s->a = s - syms; morceau(s); }
    if (init) {
        n = initial(t, 0, 1);
        finmots();
        if (!t->n) s->t = partage(T_ARR, t->b, n);
    } else place(s);
    s->c = 1;
}

void globale(int st, struct type *t, struct nom *n) {
    struct sym *s;
    s = visible(n);
    if (!s) s = nouv(S_VAR, t, n, 0);
    else if (s->k != S_VAR || s->c && st != J_EXTERN || s->t->b != t->b || s->t->k != t->k)
        inconnu("deja declare", n);
    if (t->n) s->t = t;
    if (si('=')) definit(s, 1);
    else if (st == J_EXTERN) { if (!s->c) s->a = s - syms; }
    else if (taille(t) > 8 || s->a) definit(s, 0);
    else s->c = 1;                 /* placée dans __v quand elle servira */
}

struct sym *declfonc(struct type *t, struct nom *n) {
    struct sym *s;
    s = visible(n);
    if (!s) return nouv(S_FUN, t, n, 0);
    if (s->k != S_FUN || s->t != t && (s->t->b != t->b || s->t->n >= 0 && t->n >= 0)) inconnu("deja declare", n);
    if (t->n >= 0) s->t = t;
    return s;
}

#ifdef DEBOG
/* ---- marques pour le débogueur (ccg.c, rapport 38 §2) ----
   Une marque est un ASM dont s > 0 : 1 « la ligne v commence ici », 2 variable locale (a : son nom, b : son type, case v de la zone d),
   3 fin d'un bloc : v variables de moins, 4 variable static (étiquette L<v>). Elle ne détruit aucun registre, mais elle arrête les
   optimisations, et les variables sont en mémoire : rien ne reste dans un registre d'une ligne à l'autre. */
int suivi;                         /* 1 : la fonction est dans un fichier de l'utilisateur (un .c inclus seulement par des .c) ;
                                      0 : une bibliothèque, compilée sans marques, ses variables dans les registres */
struct ins *marque(int k, int v) {
    struct ins *i;
    if (!suivi) return tete;       /* DEB : ses champs ne servent à rien */
    i = em(ASM, 0, 0);
    i->s = k;
    i->v = v;
    /* D'une ligne à l'autre, aucun registre virtuel ne vit : dans une grande fonction, on redonne les premiers numéros. */
    if (nv > NV - 64) {
        while (nv < NV) vk[nv++] = 0;
        if (!rnv || rnv > NV - 64) rnv = 8;
    }
    return i;
}
void marquevar(struct sym *s, int k, int v) {
    struct ins *i;
    i = marque(k, v);
    i->d = s->a ? s->a : Z_TAB;
    i->a = s->n - noms;
    i->b = s->t - types;
}
void locale1(struct type *t, struct nom *n, int zone, int v) {     /* une variable simple : toujours en mémoire, à la même place */
    struct sym *s;
    s = nouv(S_TAB, t, n, v);
    s->a = zone;
    marquevar(s, 2, v);
}
void fichier(void) {               /* suivi, et le nom du fichier au début de la fonction */
    int i;
    char *p, *q;
    suivi = 1;
    for (i = 0; i <= fp; i++) {
        for (p = q = fnom[i]; *p; p++) if (*p == '/') q = p + 1;
        if ((p[-1] | 32) != 'c' || p[-2] != '.') suivi = 0;
    }
    if (suivi) { sors(";!\""); sors(q); nl(); }
}
#endif

/* ---- instructions ---- */
void instr(void);

/* Détache tout ce qui a été produit après a ; colle() le remet à la fin. */
struct ins *coupe(struct ins *a) {
    struct ins *f, *l;
    f = a->n;
    l = tete->p;
    pos = a;
    if (f == tete) return 0;
    a->n = tete;
    tete->p = a;
    f->p = l;
    return f;
}
void colle(struct ins *f) {
    struct ins *l;
    if (!f) return;
    l = f->p;
    pos->n = f;
    f->p = pos;
    l->n = tete;
    tete->p = l;
    pos = l;
}

void ferme(int n) {                /* fin d'un bloc : les noms cachés reparaissent */
    struct sym *s;
#ifdef DEBOG
    if (nlocs < n && suivi == 1) marque(3, n - nlocs);
#endif
    while (nlocs < n) {
        s = syms + nlocs++;
        lie(s->n, s->o);
    }
    if (jt == J_ID) js = visible(jn);              /* mot déjà lu */
}

struct node *parenth(void) {
    struct node *n;
    nnod = 0;
    attend('(');
    n = expr();
    scal(n);
    attend(')');
    return n;
}
void effet(void) {                 /* expression dont seul l'effet compte */
    nnod = 0;
    gv(expr());
    nnod = 0;
}

/* Le premier test d'une boucle « for (i = 0; i < 10; …) » est-il vrai à coup sûr ?
   a : dernière instruction avant la boucle, t : le test (étiquette, [LI], BR). */
int vrai(struct ins *a, struct ins *t) {
    int v;
    if (a->op != LI || a->s) return 0;
    t = t->n;
    v = 0;
    if (t->op == LI && !t->s) {
        v = t->v;
        t = t->n;
        if (t->b != t->p->d) return 0;
    } else if (t->b) return 0;
    return t->op >= BR && t->op < SET && t->a == a->d && t->n->op == LEND && calc(t->op - BR + SET, a->v, v + t->s);
}

void declloc(void);

/* while et for. Le test est écrit après le corps : un seul saut par tour. */
void boucle(int pour) {
    struct ins *a, *pas, *test;
    int lt, lc, sb, sc, n, sbl;
#ifdef DEBOG
    int l;
    l = lig;
#endif
    sb = lbrk; sc = lcont;
    lbrk = netiq();
    lcont = netiq();
    lt = pour ? netiq() : lcont;
    lc = netiq();
    test = pas = 0;
    suiv();
    n = nlocs; sbl = sbloc;
    sbloc = n;
    if (pour) {
        attend('(');
        nnod = 0;
        if (esttype()) declloc();
        else { if (jt != ';') effet(); attend(';'); }
    }
    a = pos;
    em(LBEG, 0, 0);
    ici(lt);
#ifdef DEBOG
    marque(1, l);
#endif
    if (pour) {
        if (jt != ';') { nnod = 0; br(expr(), 1, lc); } else saut(lc);
        attend(';');
    } else br(parenth(), 1, lc);
    em(LEND, 0, 0);
    test = coupe(a->n);
    if (pour) {
        ici(lcont);
#ifdef DEBOG
        marque(1, l);
#endif
        if (jt != ')') effet();
        attend(')');
        pas = coupe(a->n);
    }
    if (!vrai(a, test)) saut(lt);
    ici(lc);
    instr();
    colle(pas);
    colle(test);
    ici(lbrk);
    ferme(n);
    sbloc = sbl;
    lbrk = sb; lcont = sc;
}

/* Répartition d'un switch : cas a à b - 1, triés ; r = valeur. */
void brc(int c, int r, int v, int l) {             /* saute en l si r c v */
    int k;
    k = imm(c, v) ? 0 : charge(0, v);
    emv(BR + c, 0, r, l);
    if (k) pos->b = k; else pos->s = v;
}
void repartit(int r, int a, int b, int sinon) {
    int m, l, v, k, x;
    if (b - a <= 3) {
        for (; a < b; a++) brc(EQ, r, casv[a], casl[a]);
        saut(sinon);
        return;
    }
    v = casv[a];
    k = casv[b - 1] - v;           /* étendue ; négative si elle dépasse 32 767 */
    if (b - a > 6 && k > 0 && k < 3 * (b - a)) {
        if (v) {
            x = nreg();
            if (v > -32 && v < 33) emv(ADDI, x, r, -v); else em3(ADD, x, r, charge(0, -v));
            r = x;
        }
        brc(GTU, r, k, sinon);
        l = charge(-++nlab, 0);
        x = nreg();
        em3(ADD, x, l, r);
        em(LW, x, x);
        emv(JR, 0, x, nlab);
        for (; a < b; a++, v++) {
            while (v != casv[a]) { emv(JT, 0, 0, sinon); v++; }
            emv(JT, 0, 0, casl[a]);
        }
        return;
    }
    m = (a + b) >> 1;
    l = netiq();
    brc(LT, r, casv[m], l);
    repartit(r, m, b, sinon);
    ici(l);
    repartit(r, a, m, sinon);
}

void iswitch(void) {
    struct ins *a, *f;
    int sb, sd, base, r;
    nsw++;
    sb = lbrk; sd = defaut; base = cbase; cbase = ncas;
    lbrk = netiq();
    defaut = 0;
    suiv();
    r = gx(parenth(), 0);
#ifdef DEBOG
    int v;
    v = ntab++;                    /* la valeur attend dans la pile : son numéro a pu resservir */
    if (ntab > tabmax) tabmax = ntab;
    em(SW, 0, 6)->b = r;
    pos->s = Z_TAB; pos->v = v;
#endif
    a = pos;
    instr();
    f = coupe(a);
#ifdef DEBOG
    ntab = v;
    r = nreg();
    em(LW, r, 6);
    pos->s = Z_TAB; pos->v = v;
#endif
    repartit(r, cbase, ncas, defaut ? defaut : lbrk);
    colle(f);
    ici(lbrk);
    ncas = cbase; cbase = base; lbrk = sb; defaut = sd;
    nsw--;
}

void declloc(void) {               /* déclarations dans une fonction */
    struct type *t, *u;
    struct sym *s;
    struct nom *n;
    struct node *x;
    int st, v;
    t = spectype();
    st = stoc;
    if (si(';')) return;
    do {
        u = decl(t);
        n = dnom;
        if (!n) erreur("nom attendu");
        s = visible(n);
        if (s && s >= syms + nlocs && s < syms + sbloc) inconnu("deja declare", n);
        if (st == J_TYPEDEF) nouv(S_TYP, u, n, 0);
        else if (u->k == T_FUN) declfonc(u, n);
        else if (st == J_EXTERN) { if (!s) globale(st, u, n); }
        else if (st) {             /* static : une variable globale au nom local */
            s = nouv(S_LOC, u, n, 0);
            s->k = S_VAR;
            v = si('=');
            definit(s, v);
#ifdef DEBOG
            v = -s->a;
            s->a = 0;
            marquevar(s, 4, v);
            s->a = -v;
#endif
        } else if (u->k == T_ARR || u->k == T_STR) {
            s = nouv(S_TAB, u, n, ntab);
#ifdef DEBOG
            if (u->n) marquevar(s, 2, ntab);
#endif
            if (si('=')) {
                v = initial(u, ntab, 0);
                if (!u->n) s->t = partage(T_ARR, u->b, v);
            }
#ifdef DEBOG
            if (!u->n) marquevar(s, 2, ntab);
#endif
            ntab += taille(s->t);
            if (ntab > tabmax) tabmax = ntab;
        } else {
            taille(u);
#ifdef DEBOG
            if (suivi) {
                locale1(u, n, 0, v = ntab++);
                if (ntab > tabmax) tabmax = ntab;
                if (si('=')) {
                    nnod = 0;
                    x = affect();
                    scal(x);
                    gv(nd(N_AFF, u, mem(adrs(Z_TAB, v, tuns), u), x));
                }
                continue;
            }
#endif
            v = nreg();
            nouv(S_LOC, u, n, v);
            if (si('=')) {
                nnod = 0;
                x = affect();
                scal(x);
                gx(x, v);
            }
        }
    } while (si(','));
    attend(';');
}

void bloc(void) {                  /* jusqu'à l'accolade fermante, qui reste le mot en cours */
    int n, sb, t;
    n = nlocs; sb = sbloc; t = ntab;
    sbloc = n;
    suiv();
    while (jt != '}') {
        if (jt == J_FIN) erreur("'}' attendu");
        instr();
    }
    ferme(n);
    sbloc = sb;
    ntab = t;
}

void iasm(void) {                  /* asm("texte"); */
    int c;
    suiv();
    attend('(');
    if (jt != J_CH) erreur("'\"' attendu");
    if (fsym) {
        emv(ASM, 0, 0, ntxt);
        while ((c = carac()) >= 0) {
            if (ntxt >= MAXTXT - 2) erreur("trop de texte");
            b0(B_NOM);
            txt[ntxt++] = c;
            b0(B_SYM);
        }
        b0(B_NOM);
        txt[ntxt++] = 0;
        b0(B_SYM);
    } else {
        section('o');
        sors(".func\n");
        while ((c = carac()) >= 0) ecrire(c);
        nl();
        sect = 0;
    }
    suiv();
    attend(')');
}

void instr(void) {
    struct node *n;
    int x, y, sc, v, k;
    nnod = 0;
    x = jt;
#ifdef DEBOG
    if (x != '{' && x != ';' && x != J_CASE && x != J_DEFAULT) marque(1, lig);
#endif
    switch (x) {
    case '{': bloc(); suiv(); return;
    case ';': suiv(); return;
    case J_IF:
        suiv();
        x = netiq();
        br(parenth(), 0, x);
        instr();
        if (jt == J_ELSE) {
            suiv();
            y = netiq();
            saut(y);
            ici(x);
            instr();
            x = y;
        }
        ici(x);
        return;
    case J_WHILE: boucle(0); return;
    case J_FOR: boucle(1); return;
    case J_DO:
        suiv();
        y = lbrk; sc = lcont;
        lbrk = netiq(); lcont = netiq();
        em(LBEG, 0, 0);
        ici(x = netiq());
        instr();
        if (jt != J_WHILE) erreur("'while' attendu");
        suiv();
        ici(lcont);
#ifdef DEBOG
        marque(1, jlig);
#endif
        br(parenth(), 1, x);
        em(LEND, 0, 0);
        ici(lbrk);
        lbrk = y; lcont = sc;
        break;
    case J_SWITCH: iswitch(); return;
    case J_BREAK: case J_CONTINUE:
        x = x == J_BREAK ? lbrk : lcont;
        if (!x) erreur("break ou continue hors d'une boucle");
        suiv();
        saut(x);
        break;
    case J_CASE: case J_DEFAULT:
        if (!nsw) erreur("case hors d'un switch");
        suiv();
        ici(y = netiq());
        if (x == J_CASE) {
            if (ncas == NCAS) erreur("trop de case");
            v = cste();            /* rangé à sa place, les plus petits d'abord */
            for (k = ncas++; k > cbase && casv[k - 1] > v; k--) { casv[k] = casv[k - 1]; casl[k] = casl[k - 1]; }
            if (k > cbase && casv[k - 1] == v) { lig = jlig; erreur("case en double"); }
            casv[k] = v; casl[k] = y;
        } else {
            if (defaut) erreur("default en double");
            defaut = y;
        }
        attend(':');
        return;
    case J_RETURN:
        suiv();
        x = 0;
        if (jt != ';') {
            n = expr();
            if (fsym->t->b->k == T_VOID) erreur("valeur rendue par une fonction void");
            scal(n);
            gx(n, 1);
            x = 1;
        } else if (fsym->t->b->k != T_VOID) erreur("valeur attendue");
        emv(RET, 0, 0, x);
        break;
    case J_ASM: iasm(); break;
    default:
        if (esttype()) { declloc(); return; }
        effet();
    }
    attend(';');
}

/* ---- fonctions et programme ---- */
struct nom *nmain;

void fonction(struct sym *f) {     /* corps de la fonction f ; jt == '{' */
    int k, n, v;
    if (f->a) inconnu("deja declare", f->n);
    f->a = 1;
    fsym = f;
    section('o');
    morceau(f);
#ifdef DEBOG
    fichier();
#endif
    nins = nlabf = nent = nsca = ntab = tabmax = lbrk = lcont = nsw = ncas = 0;
    libres = 0;
    nlocs = sbloc = NSYM;
    nv = 8;
    for (k = 0; k < 8; k++) vk[k] = 0;
    pos = tete = neuf(DEB, 0, 0);
    tete->n = tete->p = tete;
    n = f->t->n;
    if (n < 0) n = 0;
    variad = n >> 8;
#ifdef DEBOG
    rnv = 0;
#endif
    n &= 255;
    if (variad) for (k = 0; k < 3; k++) {
        em(SW, 0, 6)->b = k + 1;
        pos->s = Z_ENT; pos->v = k - 3;
    }
    for (k = 0; k < n; k++) {
        if (!pnom[k]) erreur("nom de parametre attendu");
#ifdef DEBOG
        if (suivi) {               /* les trois premiers sont rangés d'abord, nommés ensuite */
            if (k < 3 && !variad) {
                em(SW, 0, 6)->b = k + 1;
                pos->s = Z_TAB; pos->v = k;
                ntab = tabmax = k + 1;
            }
            continue;
        }
#endif
        v = nreg();
        nouv(S_LOC, ptyp[k], pnom[k], v);
        if (k > 2 || variad) {     /* déjà en mémoire */
            vk[v] = 2; vs[v] = Z_ENT; vv[v] = k - 3;
            em(LW, v, 6);
            pos->s = Z_ENT; pos->v = k - 3;
        } else em(MOV, v, k + 1);
    }
#ifdef DEBOG
    if (suivi) for (k = 0; k < n; k++) {
        if (k > 2 || variad) locale1(ptyp[k], pnom[k], Z_ENT, k - 3); else locale1(ptyp[k], pnom[k], 0, k);
    }
#endif
    bloc();
#ifdef DEBOG
    marque(1, lig);                /* l'accolade fermante */
    suivi = suivi | 2;             /* ferme() ne marque plus rien */
    rnv = 0;                       /* le coloriage, lui, prend des numéros neufs */
#endif
    ferme(NSYM);
    k = f->n == nmain;
    if (k) emv(LI, 1, 0, 0);
    emv(RET, 0, 0, k);
    ntab = tabmax;

    for (k = 8; k < nv; k++) if (vk[k] & 8) vk[k] |= 16;
    rejette();
#ifndef DEBOG
    retdirect = 1;
    entre = 0;
    sauts();
    if (!(sans & 1)) local();
    if (!(sans & 2)) horsboucles();
    if (!(sans & 4)) local();
    if (!(sans & 8)) terminal();
#endif
    entre = 1;
    sauts();
    registres();
    emission();
    f->c = detruits;
    fsym = 0;
    suiv();
}

struct sym *interne(char *nom, struct type *t, int v) { return nouv(S_INT, t, nomde(nom), v); }

void debut(void) {
    char *s;
    int k;
    b0(B_SYM);                     /* les types sont dans la banque des symboles */
    tvoid = nvtype(T_VOID, 0, 0);
    tint = nvtype(T_INT, 0, 1);
    tuns = nvtype(T_UNS, 0, 1);
    tchr = nvtype(T_CHR, 0, 1);
    nsym = NZONE;
    nlocs = NSYM;
    k = J_INT;
    for (s = motscles; *s; s++) {
        nouv(S_CLE, 0, nomde(s), k++);
        while (*s != ' ') s++;
    }
    nouv(S_CST, tint, nomde("IM1"), 1);
    interne("mulh", partage(T_FUN, tint, 2), MULH);
    interne("mulhu", partage(T_FUN, tuns, 2), MULHU);
    interne("gfx", partage(T_FUN, tvoid, -1), 0);
    nmain = nomde("main");
    lp = ln;
}

void programme(void) {
    struct type *t, *u;
    struct sym *s;
    int st, f;
    suiv();
    while (jt != J_FIN) {
        if (jt == J_ASM) { iasm(); attend(';'); continue; }
        if (si(';')) continue;
        t = spectype();
        st = stoc;
        if (si(';')) continue;
        do {
            u = decl(t);
            if (!dnom) erreur("nom attendu");
            f = u->k == T_FUN && st != J_TYPEDEF;
            if (st == J_TYPEDEF) nouv(S_TYP, u, dnom, 0);
            else if (f) {
                s = declfonc(u, dnom);
                if (jt == '{') { fonction(s); f = 2; }
            } else globale(st, u, dnom);
        } while (f != 2 && si(','));
        if (f != 2) attend(';');
    }
    s = visible(nmain);
    if (!s || !s->a) erreur("main manquante");
    section('o');
    sors(".func\n.equ __start,");
    sors(s->t->n > 0 ? "__argmain\n" : "_main\n");
#ifdef DEBOG
    /* ici, dans un morceau que as garde toujours : plus bas, celui des variables part si le programme n'en cite aucune */
    for (s = syms + NZONE; s < syms + nsym; s++) if (s->k == S_VAR && s->n) {
        sors(";!#"); sornom(s->n);
        sors(" %"); sornom(s->n);
        ecrire(' '); stype(s->t); nl();
    }
    for (t = types; t < types + ntyp; t++) if (t->k == T_STR) for (s = t->m; s; s = s->x) {
        sors(";!."); sornom(s->n);
        ecrire(' '); sorn(t - types); ecrire(' '); sorn(s->v);
        ecrire(' '); stype(s->t); nl();
    }
#endif
    section('s');
    if (varp) sors(".func __v\n");
    for (s = varp; s; s = s->x) { sornom(s->n); sors(": "); place(s); }
    /* variables que le C n'utilise pas : l'assembleur, peut-être */
    for (st = NZONE; st < nsym; st++) {
        s = syms + st;
        if (s->k == S_VAR && s->c && !s->a) { morceau(s); place(s); }
    }
}
