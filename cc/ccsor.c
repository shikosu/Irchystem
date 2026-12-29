/* ccsor.c : dernières retouches, puis texte assembleur.

   Pile d'une fonction, depuis R6 : mots passés aux fonctions appelées, registres rejetés,
   variables dont on prend l'adresse, tableaux, registres sauvés, puis (« ... » seulement) R1
   à R3, et enfin les arguments 4 et suivants rangés par l'appelant. */

char *nomop[] = { "ADD", "SUB", "AND", "OR", "XOR", "SLL", "SRL", "SRA", "MUL", "MULHU", "MULH",
                  "", "DIVU", "REMU", "DIV", "REM" };
char *nomcond[] = { "EQ", "NE", "LT", "GE", "LTU", "GEU", "GT" };

int ntab;                          /* mots des tableaux et struct locaux */
int variad;                        /* 1 = fonction à « ... » */
int zn[NZONE];                     /* début de chaque zone, depuis R6 */
int cadre, bas;                    /* taille totale ; partie sous les registres sauvés */
int sauve;                         /* registres sauvés, un bit chacun */

/* ---- appels terminaux ---- */

/* Une fonction qui finit par « return f(x); » et n'appelle rien d'autre saute dans f sans
   garder son adresse de retour : f rend la main directement à l'appelant. */
void terminal(void) {
    struct ins *i;
    if (nsca || ntab || variad) return;
    for (i = tete->n; i != tete; i = i->n)
        if (i->op == ASM || i->op == CALL && (i->a || i->v > 2 || utile(i->n)->op != RET)) return;
    for (i = tete->n; i != tete; i = i->n) if (i->op == CALL) i->op = TAIL;
}

/* ---- contenu des registres ---- */

/* rk[r] : 0 inconnu, 1 l'adresse ou constante (rs, rv), 2 la même valeur que la case (rs, rv). */
int rk[8], rs[8], rv[8];

int connu(int k, int s, int v) {   /* registre qui a ce contenu, -1 sinon */
    int r;
    for (r = 1; r < 8; r++) if (rk[r] == k && rs[r] == s && rv[r] == v) return r;
    return -1;
}
void contient1(int r, int k, int s, int v) { rk[r] = k; rs[r] = s; rv[r] = v; }

void contenu(void) {
    struct ins *i, *j;
    int o, d, r, k;
    for (r = 0; r < 8; r++) rk[r] = 0;
    for (i = tete->n; i != tete; i = j) {
        j = i->n;
        o = i->op; d = i->d;
        if (o == LAB) { for (r = 0; r < 8; r++) rk[r] = 0; }
        else if (o == CALL || o == ASM) {
            k = o == ASM ? 0x8E : i->b;
            for (r = 1; r < 8; r++) if (k >> r & 1) rk[r] = 0;
        } else if (o == MOV) {
            r = i->a;
            if (d == r || r && rk[r] && rk[d] == rk[r] && rs[d] == rs[r] && rv[d] == rv[r]) { ote(i); continue; }
            if (r) contient1(d, rk[r], rs[r], rv[r]); else contient1(d, 1, 0, 0);
        } else if ((o == LW || o == SW) && i->a == 6 && i->s == Z_REJ) {
            r = connu(2, Z_REJ, i->v);
            if (o == LW) {
                if (r == d) { ote(i); continue; }
                if (r > 0) { i->op = MOV; i->a = r; }
                contient1(d, 2, Z_REJ, i->v);
                if (r > 0) i->s = i->v = 0;
            } else {
                if (r == i->b && r) { ote(i); continue; }
                for (k = 1; k < 8; k++) if (rk[k] == 2 && rv[k] == i->v) rk[k] = 0;
                if (i->b && !rk[i->b]) contient1(i->b, 2, Z_REJ, i->v);
            }
        } else if (o == LI) {
            r = connu(1, i->s, i->v);
            if (r > 0 && rk[d] == 1 && rs[d] == i->s && rv[d] == i->v) { ote(i); continue; }
            contient1(0, 0, i->s, i->v);
            if (i->s < 0 || i->s >= Z_VAR || !i->s && (i->v < -32 || i->v > 255)) {
                if (r > 0) { i->op = MOV; i->a = r; i->s = i->v = 0; }
                else for (r = 1; r < 8; r++) if (rk[r] == 1 && rs[r] == i->s && court(w16(i->v - rv[r]))) {
                    i->op = ADDI; i->a = r; i->s = 0; i->v = w16(i->v - rv[r]);
                    break;
                }
            }
            contient1(d, 1, rs[0], rv[0]);
            rk[0] = 0;
        } else if (o == ADDI && rk[i->a] == 1) contient1(d, 1, rs[i->a], w16(rv[i->a] + i->v));
        else if (pr[o] & 1) rk[d] = 0;
    }
}

/* ---- taille ---- */

/* Majorant de la taille de la fonction, en mots. Il doit rester un majorant : au-dessous de
   250 mots, R7 peut servir parce qu'aucun saut ne sera allongé. */
int motsfn(void) {
    struct ins *i;
    int n, o;
    n = 30;
    for (i = tete->n; i != tete; i = i->n) {
        o = i->op;
#ifdef DEBOG
        if (o == ASM && i->s) continue;
#endif
        if (o == LAB || o == LBEG || o == LEND) continue;
        n++;
        if (o == LI || o >= BR && o < SET) n += 1 + (i->s > 0);
        else if (o >= SET && o < B) n += 3;
        else if (o == RET || o == TAIL) n += 9;
        else if ((o == LW || o == SW) && i->a == 6) n += 5;
        else if (o == ASM) n += 250;
    }
    return n;
}

/* ---- texte ---- */
void reg(int r) { ecrire('R'); ecrire('0' + r); }
void deb1(char *nom, int d) { sors(nom); ecrire(' '); reg(d); }
void vreg(int r) { ecrire(','); reg(r); }
void nl(void) { ecrire('\n'); }

void e3(int o, int d, int a, int b) { deb1(nomop[o], d); vreg(a); vreg(b); nl(); }
void eaddi(int d, int a, int v) { deb1("ADDI", d); vreg(a); ecrire(','); sorn(v); nl(); }
void emem(char *nom, int r, int v, int a) {
    deb1(nom, r); ecrire(',');
    if (v) sorn(v);
    ecrire('('); reg(a); ecrire(')'); nl();
}
void eli(int d, int v) {           /* constante, au plus court */
    if (v >= 0 && v < 256) { deb1("LLI", d); ecrire(','); sorn(v); nl(); }
    else if (court(v)) eaddi(d, 0, v);
    else { deb1("LI", d); ecrire(','); sorn(v); nl(); }
}
void etiq(int l) { ecrire('L'); sorn(l); }
void eetiq(int l) { etiq(l); ecrire(':'); nl(); }

/* Ce que les drapeaux disent : 1 = comparaison de fa avec fb ou avec la constante fc,
   2 = fa est-il nul (fc = ce qu'on vient de lui ajouter), 3 = comparaison de fa avec 0. */
int fk, fa, fb, fc;
void change(int d) { if (fa == d || fb == d) fk = 0; }

/* Met les drapeaux pour « a c b » (ou a c s) ; rend la condition à tester. */
int compare(int c, int a, int b, int s) {
    int k;
    if (!b && s == -1 && fk == 2 && fa == a && fc == -1 && c < LT) {
        fk = 0;                    /* après « a = a - 1 », a == -1 : il n'y a pas eu de retenue */
        return c == EQ ? GEU : LTU;
    }
    if (!b) {
        if (c >= LE) { c = c == LE ? LT : c == GTU ? GEU : LTU; s++; }
        if (fk && fa == a && !fb && (fk == 1 ? fc == s : !s && (fk == 3 || c < LT))) k = 1;
        else k = 0;
        if (!k) {
            if (s) eaddi(0, a, -s); else { deb1("TST", a); nl(); }
        }
        if (s && (c == LTU || c == GEU)) c ^= 1;   /* a + (-s) : retenue si a >= s */
    } else {
        if (c >= LE) { c = c == LE ? GE : c == GTU ? LTU : GEU; k = a; a = b; b = k; }
        s = 0;
        if (fk != 1 || fc || fa != a || fb != b) { deb1("CMP", a); vreg(b); nl(); }
    }
    fk = 1; fa = a; fb = b; fc = s;
    return c;
}
void ebr(int c, int l) { ecrire('B'); sors(nomcond[c]); ecrire(' '); etiq(l); nl(); }

void pile(int n) {                 /* R6 += n */
    while (n > 31) { eaddi(6, 6, 31); n -= 31; }
    while (n < -32) { eaddi(6, 6, -32); n += 32; }
    if (n) eaddi(6, 6, n);
}
void sauves(char *op, int v) {     /* range ou reprend les registres sauvés, à partir de v(R6) */
    int r;
    for (r = 4; r < 8; r++) if (sauve >> r & 1) emem(op, r, v++, 6);
}
void prologue(void) {
    if (cadre > 31) {
        pile(bas - cadre);
        sauves("SW", 0);
        if (bas <= 64) pile(-bas);
        else { eli(7, -bas); e3(ADD, 6, 6, 7); }
    } else {
        pile(-cadre);
        sauves("SW", bas);
    }
}
void epilogue(void) {
    if (cadre > 31) {
        if (bas <= 64) pile(bas);
        else { eli(7, bas); e3(ADD, 6, 6, 7); }
        sauves("LW", 0);
        pile(cadre - bas);
    } else {
        sauves("LW", bas);
        pile(cadre);
    }
}

/* Accès à la pile trop loin pour imm6. */
void loinlw(int d, int v) {
    eli(d, v);
    e3(ADD, d, d, 6);
    emem("LW", d, 0, d);
}
void loinsw(int r, int v) {
    int x;
    if (v < 94) {                  /* aucune interruption : R6 peut bouger un instant */
        x = 0;
        while (v > 31) { eaddi(6, 6, 31); v -= 31; x++; }
        emem("SW", r, v, 6);
        while (x--) eaddi(6, 6, -31);
        return;
    }
    x = r == 1 ? 2 : 1;
    emem("SW", x, -1, 6);
    eli(x, v);
    e3(ADD, x, x, 6);
    emem("SW", r, 0, x);
    emem("LW", x, -1, 6);
}

#ifdef DEBOG
/* ---- marques pour le débogueur (ccdecl.c) : des commentaires « ;! », que seul ASG.IMX lit ----
   Un type : i int, u unsigned, c char, v void, f fonction, s<n> struct n° n, *T pointeur vers T, [n]T tableau de n cases T. */
void stype(struct type *t) {
    while (t->k == T_PTR || t->k == T_ARR) {
        if (t->k == T_PTR) ecrire('*');
        else { ecrire('['); sorn(t->b->n ? t->n / t->b->n : 0); ecrire(']'); }
        t = t->b;
    }
    if (t->k == T_STR) { ecrire('s'); sorn(t - types); }
    else ecrire(t->k == T_INT ? 'i' : t->k == T_UNS ? 'u' : t->k == T_CHR ? 'c' : t->k == T_FUN ? 'f' : 'v');
}
void emarque(struct ins *i) {
    int k;
    k = i->s;
    sors(";!");
    ecrire(":@}&"[k - 1]);
    if (k & 1) sorn(i->v);
    else {
        sornom(noms + i->a);
        sors(k == 2 ? " " : " %L");
        sorn(k == 2 ? zn[i->d] + i->v : i->v);
        ecrire(' '); stype(types + i->b);
    }
    nl();
}
#endif

void einstr(struct ins *i) {
    int o, d, a, v, s, *p;
    o = i->op; d = i->d; a = i->a; v = i->v; s = i->s;
    if (o <= ADDI || o == MOV) {
        if (o == MOV && d == a) return;
        if (o == ADDI) eaddi(d, a, v);
        else if (o == MOV) { deb1("MOV", d); vreg(a); nl(); }
        else if (s) { sors(nomop[o]); deb1("I", d); vreg(a); ecrire(','); sorn(v); nl(); }   /* SLLI… */
        else e3(o, d, a, i->b);
        change(d);
        if (o < MUL || o > REM) { fk = o <= SUB || o == ADDI ? 2 : 3; fa = d; fb = 0; fc = o == ADDI ? v : 0; }
        return;
    }
    if (o >= BR && o < SET) { ebr(compare(o - BR, a, i->b, s), ta[v]); return; }
    if (o >= SET && o < B) {
        o = compare(o - SET, a, i->b, s);
        eli(d, 1);
        ebr(o, ++nlab);
        eli(d, 0);
        eetiq(nlab);
        change(d);
        return;
    }
    switch (o) {
    case LWX: deb1("LWX", d); vreg(a); vreg(i->b); nl(); change(d); return;
    case SWX: deb1("SWX", d); vreg(a); vreg(i->b); nl(); return;
    case LW: case SW:
        if (a == 6) v += zn[s];
        if (v > 31) {
            fk = 0;
            if (o == LW) loinlw(d, v); else loinsw(i->b, v);
        } else if (o == LW) { emem("LW", d, v, a); change(d); }
        else emem("SW", i->b, v, a);
        return;
    case LI:
        if (s > 0 && s < Z_VAR) {
            fk = 0;
            v += zn[s];
            if (v > 31) { eli(d, v); e3(ADD, d, d, 6); }
            else eaddi(d, 6, v);
        } else if (s) { deb1("LI", d); ecrire(','); sorsym(s, v); nl(); change(d); }
        else { eli(d, v); if (v < 0 && court(v)) fk = 0; change(d); }
        return;
    case B: sors("B "); etiq(ta[v]); nl(); return;
    case JT: sors(".word "); etiq(ta[v]); nl(); return;
    case JR: deb1("JR", a); nl(); eetiq(v); return;
    case LAB: eetiq(ta[v]); break;
    case CALL:
        if (a) { deb1("JALR", 7); vreg(a); sors(",0\n"); }
        else { sors("CALL "); sorsym(s, v = 0); nl(); }
        break;
    case ASM:
#ifdef DEBOG
        if (s) { emarque(i); break; }
#endif
        b0(B_NOM);
        for (p = txt + v; *p; p++) ecrire(*p);
        b0(B_SYM);
        nl();
        break;
    case RET: if (!s) epilogue(); sors("RET\n"); break;
    case TAIL:
        epilogue();
        deb1("LI", 3); ecrire(','); sorsym(s, 0); sors("\nJR R3\n");
        break;
    }
    fk = 0;
}

/* ---- sortie rapide ----
   « if (n < 2) return n; » au début d'une fonction n'a pas besoin du cadre : le test et la
   sortie se font avant le prologue, sur les registres d'arguments. Les copies R4 = R1 du
   début sont retardées après le prologue ; carte[r] = argument que r recopie, -1 sinon. */
int carte[8];
struct ins *pro;                   /* le prologue se place devant cette instruction */

int arg(int r) { return r < 4 ? r : carte[r]; }
int simple1(struct ins *i) {       /* calcul dans R1 à R3 à partir des arguments */
    int o;
    o = i->op;
    if (i->d < 1 || i->d > 3 || o > MOV || o >= MUL && o < ADDI || o == SW || o == LW && i->s) return 0;
    return !(pr[o] & 2 && arg(i->a) < 0 || pr[o] & 4 && arg(i->b) < 0);
}
void args(struct ins *i) {
    if (pr[i->op] & 2) i->a = arg(i->a);
    if (pr[i->op] & 4) i->b = arg(i->b);
}
struct ins *rend(struct ins *i) {  /* i…RET rend tout de suite (au plus 3 calculs) ? le RET, sinon 0 */
    int k;
    for (k = 0; k < 4; k++, i = i->n) {
        if (i->op == RET) return i;
        if (!simple1(i)) return 0;
    }
    return 0;
}
void rapide(void) {
    struct ins *i, *j, *q, *f, *c, *g, *mv[4];
    int k, n, l;
    for (k = 0; k < 8; k++) carte[k] = k < 4 ? k : -1;
    for (i = tete->n; i != tete; i = i->n) if (i->op == LAB) ta[i->v] = i - inss;
    pro = tete->n;
    n = 0;
    for (i = tete->n; i != tete; i = j) {
        j = i->n;
        if (i->op == MOV && i->d > 3 && i->a && i->a < 4 && carte[i->d] < 0 && n < 4) {
            carte[i->d] = i->a;
            mv[n++] = i;
            continue;
        }
        if (simple1(i)) {          /* un calcul qui peut aussi se faire avant le prologue, */
            for (k = 4; k < 8; k++) if (carte[k] == i->d) break;
            if (k < 8) break;      /* s'il n'écrase pas un argument recopié plus tard */
            args(i);
            continue;
        }
        if (i->op < BR || i->op >= SET || arg(i->a) < 0 || arg(i->b) < 0) break;
        q = utile(inss + ta[i->v]);
        if ((f = rend(q))) {       /* if (c) saute vers « … RET » : ce bloc est recopié ici */
            l = netiq();
            i->op = ((i->op - BR) ^ 1) + BR;
            i->v = l;
            g = 0;
            for (; ; q = q->n) {
                c = neuf(q->op, q->d, q->a);
                c->b = q->b; c->s = q->s; c->v = q->v;
                insere(c, j->p);
                if (!g) g = c;
                if (q == f) break;
            }
            f = c;
            c = neuf(LAB, 0, 0);
            c->v = l;
            insere(c, j->p);
            j = g;
        } else {                   /* if (c) saute après « … RET » qui suit */
            f = rend(j);
            if (!f || f->n->op != LAB || f->n->v != i->v) break;
            k = 0;
            for (q = tete->n; q != tete; q = q->n) if (estsaut(q->op) && q->v == i->v) k++;
            if (k > 1) break;
        }
        i->a = arg(i->a); i->b = arg(i->b);
        for (q = j; q != f->n; q = q->n) args(q);
        f->s = 1;
        pro = j = f->n->n;
    }
    f = 0;
    for (k = 0; k < n; k++) {      /* les copies passent après le prologue */
        for (q = mv[k]; q != pro && q != tete; q = q->n) ;
        if (q == tete || mv[k] == pro) continue;   /* déjà après */
        retire(mv[k]);
        insere(mv[k], pro->p);
        if (!f) f = mv[k];
    }
    if (f) pro = f;
}

/* ---- LWX et SWX ----
   « t = x + y » suivi de LW et SW en 0(t) : ils deviennent LWX et SWX sur x et y, et l'addition
   disparaît, si t ne sert à rien d'autre avant d'être écrasé ou de mourir. ens(l) = registres
   vivants à l'étiquette l, recalculés ici. */
int seult(struct ins *j, int t) {  /* j lit-il t autrement que comme adresse en 0(t) ? */
    if ((j->op == LW || j->op == SW) && j->a == t && !j->s && !j->v) return j->op == SW && j->b == t;
    return pr[j->op] & 2 && j->a == t || pr[j->op] & 4 && j->b == t;
}
void indexe(void) {
    struct ins *i, *j, *k;
    int t, x, y, n, xy, f, o;
    for (o = 0; o <= nlabf; o++) *ens(o) = 0;
    while (remonte(0)) ;
    for (i = tete->n; i != tete; i = k) {
        k = i->n;
        t = i->d; x = i->a; y = i->b;
        if (i->op != ADD || t < 1 || t == 6 || !x || !y || x == t || y == t) continue;
        n = xy = 0;
        for (j = i->n; ; j = j->n) {
            o = j->op;
            f = pr[o];
            if (o == LAB || estsaut(o) && o != JT) {
                if (*ens(j->v) >> t & 1) { n = 0; break; } /* t vit encore là-bas */
                if (o >= BR && o < SET) continue;
                break;                                     /* étiquette ou saut sans condition */
            }
            if (o == RET || o == TAIL) {                   /* R1 (R1 à R3 pour TAIL) sort de la fonction */
                if (t == 1 || o == TAIL && t <= 3) n = 0;
                break;
            }
            if (j == tete || f & 48 || o == JT || o == ASM || seult(j, t)) { n = 0; break; }
            if ((o == LW || o == SW) && j->a == t) {
                if (xy) { n = 0; break; }
                n++;
            }
            if (f & 1 && j->d == t) break;                 /* t écrasé : c'est fini */
            if (f & 1 && (j->d == x || j->d == y)) xy = 1;
        }
        if (!n) continue;
        for (j = i->n; n; j = j->n) if ((j->op == LW || j->op == SW) && j->a == t) {
            if (j->op == SW) { j->op = SWX; j->d = j->b; } else j->op = LWX;
            j->a = x; j->b = y;
            n--;
        }
        ote(i);
    }
    b0(B_SYM);
}

int detruits;                      /* registres changés par la fonction qui vient d'être écrite */

void emission(void) {
    struct ins *i, *j;
    int k, m, nret;
    if (!(sans & 16)) contenu();
    retdirect = 0;
    sauts();
    /* les calculs devenus inutiles */
    nv = 8;
    lmot = 1;
    for (k = 0; k <= nlabf; k++) *ens(k) = 0;
    while (remonte(0)) ;
    remonte(1);
    b0(B_SYM);

    m = nret = 0;
    j = 0;
    for (i = tete->n; i != tete; i = i->n) {
        if (pr[i->op] & 1) m |= 1 << i->d;
        if (i->op == CALL) m |= i->b;
#ifdef DEBOG
        else if (i->op == ASM && i->s) ;
#endif
        else if (i->op == ASM) m |= 0x8E;
        else if (i->op == TAIL) m |= i->b & 14 | 8;
        else if (i->op == RET && !i->s) { nret++; j = i; }
    }
    detruits = m & 14 | 0x80;
    sauve = m & 0xB0;
    if (sansr7) sauve |= 0x80;
    k = 0;
    for (m = sauve; m; m >>= 1) k += m & 1;
    zn[Z_REJ] = nent;
    zn[Z_SCA] = nent + nrej;
    zn[Z_TAB] = zn[Z_SCA] + nsca;
    bas = zn[Z_TAB] + ntab;
    if (bas > 64 && !(sauve & 0x80)) { sauve |= 0x80; k++; }
    if (variad) variad = 3;
    cadre = bas + k + variad;
    zn[Z_ENT] = cadre;
    pro = tete->n;
    if (cadre && !variad) rapide();

    if (nret > 1 && k + (cadre > 0) > 3) {         /* une seule sortie */
        k = netiq();
        for (i = tete->n; i != tete; i = i->n) if (i->op == RET && i != j && !i->s) { i->op = B; i->v = k; }
        i = neuf(LAB, 0, 0);
        i->v = k;
        insere(i, j->p);
        sauts();
    }
    if (isa12) indexe();
    for (i = tete->n; i != tete; i = i->n) if (i->op == LAB) ta[i->v] = ++nlab;
    fk = 0;
    section('o');
    for (i = tete->n; i != tete; i = i->n) {
        if (i == pro) { prologue(); fk = 0; }
        einstr(i);
    }
}
