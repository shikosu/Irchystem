/* ccreg.c : répartition des registres virtuels dans R1 à R5 et R7.

   Deux registres virtuels vivants en même temps sont voisins dans le graphe ; il faut leur
   donner des vrais registres différents (« couleurs »). Quand il en manque, le moins coûteux
   part en mémoire : une constante est refabriquée, une variable reçoit une case de pile. On
   recommence jusqu'à ce que tout tienne. */

/* vk[v] : 1 constante (vs, vv), 2 case mémoire (vs, vv), 4 ne plus toucher,
   8 toujours en mémoire (adresse prise), 16 à mettre en mémoire maintenant, 32 valeur
   rechargée, partagée par plusieurs usages, 64 écrit juste avant son seul usage. */

int nrej;                          /* cases de pile pour les registres rejetés */
int *vifs, nvifs;                  /* registres vivants (dans ta) ; place dans tb */
int mva[NMOV], mvb[NMOV], nmov;    /* copies a <- b que le coloriage voudrait supprimer */
int lmot;                          /* mots par ensemble */
int appelle;                       /* 1 = la fonction en appelle une autre */
int sansr7;                        /* 1 = R7 réservé : fonction à longs sauts */
int pris7;                         /* masque des registres sauvés déjà utilisés */

#ifdef IM1
int *rang(int v) {                 /* ligne v du graphe : 512 bits */
    b0(B_GRA + (v >> 8));
    return (int *)(0xA000 + ((v & 255) << 5));
}
int *ens(int l) { b0(B_ENS); return (int *)0xA000 + l * lmot; }
#else
int gra[NV * 32], ensm[NENS];
int *rang(int v) { return gra + v * 32; }
int *ens(int l) { return ensm + l * lmot; }
#endif

/* ---- rejets ---- */

/* Registre qui reçoit la valeur du registre rejeté v, chargé juste avant i. Le même
   chargement sert jusqu'au prochain appel ou à la prochaine étiquette, sauf si v est
   lui-même un chargement partagé (4) ou une variable dont l'adresse est prise (8). */
int epo;
int recharge(struct ins *i, int v) {
    struct ins *q;
    int t;
    if (tb[v] == epo) return ta[v];
    t = nreg();
    vs[t] = vs[v]; vv[t] = vv[v];
    q = neuf(vk[v] & 1 ? LI : LW, t, vk[v] & 1 ? 0 : 6);
    q->s = vs[v]; q->v = vv[v];
    insere(q, i->p);
    if (vk[v] & 12) vk[t] = 4 | vk[v] & 3;
    else {
        vk[t] = 32 | vk[v] & 3;
        ta[v] = t;
        tb[v] = epo;
    }
    return t;
}
int rejete(int v) { return v >= 8 && vk[v] & 16; }

void rejette(void) {
    struct ins *i, *j, *q;
    int k, f, t, v, ancien;
    ancien = nv;
    epo = 1;
    for (k = 0; k < nv; k++) {
        tb[k] = 0;
        if (vk[k] & 16) {
            if (!(vk[k] & 3)) { vk[k] |= 2; vs[k] = Z_REJ; vv[k] = nrej++; }
            if (vk[k] & 32) vk[k] |= 4;            /* deuxième rejet : un chargement par usage */
        }
    }
    for (i = tete->n; i != tete; i = j) {
        j = i->n;
        f = pr[i->op];
        if (i->op == LAB || f & 32) epo++;
        if (f & 1 && rejete(v = i->d)) {
            /* la valeur est déjà dans sa case, ou se refabrique */
            if (vk[v] & 1 || i->op == LW && i->a == 6 && i->s == vs[v] && i->v == vv[v]) { ote(i); continue; }
            if (i->op == MOV && !rejete(i->a)) {
                i->op = SW; i->b = i->a; i->a = 6; i->d = 0;
                i->s = vs[v]; i->v = vv[v];
                tb[v] = 0;
                continue;
            }
        }
        if (i->op == SW && rejete(v = i->b) && i->a == 6 && i->s == vs[v] && i->v == vv[v] && !(vk[v] & 1)) { ote(i); continue; }
        if (f & 2 && rejete(i->a)) {
            t = recharge(i, v = i->a);
            i->a = t;
            if (f & 4 && i->b == v) i->b = t;
        }
        if (f & 4 && rejete(i->b)) i->b = recharge(i, i->b);
        if (f & 1 && rejete(v = i->d)) {
            t = nreg();
            vs[t] = vs[v]; vv[t] = vv[v];
            i->d = t;
            q = neuf(SW, 0, 6);
            q->b = t; q->s = vs[v]; q->v = vv[v];
            insere(q, i);
            vk[t] = 4;
            if (!(vk[v] & 12)) { vk[t] = 34; ta[v] = t; tb[v] = epo; }
        }
    }
    for (k = 8; k < ancien; k++) if (vk[k] & 16) vk[k] = 0;
}

/* ---- vie des registres ---- */

/* Renumérote les registres virtuels encore utilisés, sans trou. */
void renum(void) {
    struct ins *i;
    int k, n;
    for (k = 0; k < nv; k++) ta[k] = 0;
    for (i = tete->n; i != tete; i = i->n) {
        k = pr[i->op];
        if (k & 1) ta[i->d] = 1;
        if (k & 2) ta[i->a] = 1;
        if (k & 4) ta[i->b] = 1;
    }
    n = 8;
    for (k = 0; k < nv; k++) if (k < 8) ta[k] = k;
    else if (ta[k]) {
        ta[k] = n;
        vk[n] = vk[k]; vs[n] = vs[k]; vv[n++] = vv[k];
    }
    nv = n;
    for (i = tete->n; i != tete; i = i->n) {
        k = pr[i->op];
        if (k & 1) i->d = ta[i->d];
        if (k & 2) i->a = ta[i->a];
        if (k & 4) i->b = ta[i->b];
    }
}

void vit(int v) {
    if (v && v != 6 && !tb[v]) { vifs[nvifs++] = v; tb[v] = nvifs; }
}
void meurt(int v) {
    int k, w;
    if ((k = tb[v])) {
        w = vifs[--nvifs];
        vifs[k - 1] = w;
        tb[w] = k;
        tb[v] = 0;
    }
}
void vide(void) { while (nvifs) tb[vifs[--nvifs]] = 0; }

void lisens(int l) {               /* ajoute aux vivants ceux de l'étiquette l */
    int k, m, *p, v;
    p = ens(l);
    v = 0;
    for (k = 0; k < lmot; k++) {
        for (m = *p++; m; m = (m & 0xFFFF) >> 1) { if (m & 1) vit(v); v++; }
        v = (k + 1) << 4;
    }
}
int garde(int l) {                 /* range les vivants pour l'étiquette l ; 1 = il y en a de nouveaux */
    int k, *p, *q, b, ch;
    p = ens(l);
    ch = 0;
    for (k = 0; k < nvifs; k++) {
        q = p + (vifs[k] >> 4);
        b = 1 << (vifs[k] & 15);
        if (!(*q & b)) { *q |= b; ch = 1; }
    }
    return ch;
}

void arete(int a, int b) {
    int *p, m;
    p = rang(a) + (b >> 4);
    m = 1 << (b & 15);
    if (*p & m) return;
    *p |= m;
    p = rang(b) + (a >> 4);
    *p |= 1 << (a & 15);
    tc[a]++;
    tc[b]++;
}
void voisins(int d, int sauf) {    /* d est écrit : tous les vivants lui sont voisins */
    int k, v;
    for (k = 0; k < nvifs; k++) {
        v = vifs[k];
        if (v != d && v != sauf && (d > 7 || v > 7)) arete(d, v);
    }
}
void compte(int v, int c) {
    vc[v] += c;
    if (vc[v] > 30000) vc[v] = 30000;
}

/* Remonte le code en tenant la liste des registres vivants. graphe = 0 : remplit les
   ensembles des étiquettes, rend 1 s'ils ont grandi. graphe = 1 : construit le graphe, compte
   les coûts et retire les calculs dont personne ne lit le résultat. */
int remonte(int graphe) {
    struct ins *i, *j;
    int o, f, ch, poids, k, d;
    ch = 0;
    poids = 1;
    nvifs = 0;
    for (k = 0; k < nv; k++) tb[k] = 0;
    for (i = tete->p; i != tete; i = j) {
        j = i->p;
        o = i->op;
        f = pr[o];
        if (o == LAB) ch |= garde(i->v);
        else if (o == LEND) { if (poids < 512) poids <<= 3; else poids++; }
        else if (o == LBEG) { if (poids > 512) poids--; else poids >>= 3; }
        else if (o == JT) { if (i->n->op != JT) vide(); }
        else if (f & 16 && o != JR) {
            vide();
            if (o == RET && i->v) vit(1);
            if (o == TAIL) for (k = i->v; k; k--) vit(k);
        }
        if (estsaut(o)) lisens(i->v);
        if (f & 1) {
            d = i->d;
            if (graphe) {
                if ((d > 7 || nv == 8) && !tb[d] && (f & 8 || o == LW && i->a == 6)) { ote(i); continue; }
                /* écrit juste avant son seul usage : le mettre en mémoire ne libère rien */
                k = pr[i->n->op];
                if (d > 7 && td[d] == 1 && vc[d] == (vk[d] & 1 ? poids : 3 * poids) && (k & 2 && i->n->a == d || k & 4 && i->n->b == d))
                    vk[d] |= 64;
                voisins(d, o == MOV ? i->a : 0);
                compte(d, poids);
                if (o == MOV && nmov < NMOV && i->a) { mva[nmov] = d; mvb[nmov++] = i->a; }
            }
            meurt(d);
        }
#ifdef DEBOG
        if (o == ASM && i->s) continue;            /* une marque ne détruit rien */
#endif
        if (f & 32) {
            appelle = 1;
            for (k = 1; k < 8; k++) if (i->b >> k & 1 || o == ASM && 0x8E >> k & 1) {
                meurt(k);
                if (graphe) voisins(k, 0);
            }
            if (o == CALL) for (k = i->v > 3 ? 3 : i->v; k; k--) vit(k);
        }
        if (f & 2) { vit(i->a); if (graphe) compte(i->a, vk[i->a] & 1 ? poids : 3 * poids); }
        if (f & 4) { vit(i->b); if (graphe) compte(i->b, vk[i->b] & 1 ? poids : 3 * poids); }
    }
    return ch;
}

#ifdef TRACE
void trace(char *titre) {          /* mise au point sur le Mac : clang -DTRACE */
    static char *n[] = {"add","sub","and","or","xor","sll","srl","sra","mul","mulhu","mulh","?","divu","remu","div","rem",
        "addi","lw","sw","li","mov","breq","brne","brlt","brge","brltu","brgeu","brgt","brle","brgtu","brleu",
        "seq","sne","slt","sge","sltu","sgeu","sgt","sle","sgtu","sleu","b","LAB","call","ret","jr","jt","asm","LBEG","LEND","deb","tail"};
    struct ins *i;
    int k;
    fprintf(stderr, "--- %s : %s nv=%d\n", fnom[fp], titre, nv);
    for (i = tete->n; i != tete; i = i->n)
        fprintf(stderr, "%5s d%d a%d b%d s%d v%d\n", n[i->op], i->d, i->a, i->b, i->s, i->v);
    for (k = 8; k < nv; k++) if (vk[k]) fprintf(stderr, "v%d:%d(%d,%d) ", k, vk[k], vs[k], vv[k]);
    fprintf(stderr, "\n");
}
#endif

/* ---- coloriage ---- */

/* Donne un vrai registre à chacun, dans tc. Rend le nombre de rejets, marqués 16 dans vk. */
int colorie(void) {
    int *pile, np, v, w, k, m, b, best, r, rmin, deb, c, evite, nrejets, nc, *p, reste, avant;
    avant = pris7 & 0x30;
    nc = sansr7 ? 5 : 6;
    pile = ta; np = 0;
    for (v = 0; v < nv; v++) tb[v] = v < 8;        /* 1 = déjà empilé */
    deb = 8;
    /* on empile d'abord ceux qui auront toujours une couleur, sinon le moins coûteux */
    for (reste = nv - 8; reste; reste--) {
        best = rmin = 0;
        for (v = deb; v < nv; v++) if (!tb[v]) {
            if (!best) deb = v;
            if (tc[v] < nc) { best = v; break; }
            /* coût par voisin libéré, en seizièmes */
            r = vk[v] & 68 ? 32000 : vc[v] < 2000 ? (vc[v] << 4) / tc[v] : vc[v] / tc[v] < 1900 ? vc[v] / tc[v] << 4 : 30400;
            if (!best || r < rmin) { best = v; rmin = r; }
        }
        tb[best] = 1;
        pile[np++] = best;
        p = rang(best);
        for (k = 0; k < lmot; k++) {
            w = k << 4;
            for (m = *p++; m; m = (m & 0xFFFF) >> 1) {
                if (m & 1 && !tb[w]) { if (--tc[w] < nc && w < deb) deb = w; }
                w++;
            }
        }
    }
    for (v = 0; v < nv; v++) tc[v] = v < 8 ? v : 0;
    pris7 = appelle ? 0x80 : 0;
    nrejets = 0;
    while (np) {
        v = pile[--np];
        /* m : couleurs permises */
        m = sansr7 ? 0x3E : 0xBE;
        p = rang(v);
        for (k = 0; k < lmot; k++) {
            w = k << 4;
            for (b = *p++; b; b = (b & 0xFFFF) >> 1) { if (b & 1 && tc[w]) m &= ~(1 << tc[w]); w++; }
        }
        /* une copie disparaît si les deux côtés ont la même couleur */
        c = evite = 0;
        for (k = 0; k < nmov; k++) {
            w = mva[k] == v ? mvb[k] : mvb[k] == v ? mva[k] : 0;
            if (w) { if (m >> tc[w] & 1) c = tc[w]; }
            else {
                w = mva[k]; b = mvb[k];
                if (!tc[b]) { r = w; w = b; b = r; }
                if (!tc[w] && tc[b] && p[-lmot + (w >> 4)] >> (w & 15) & 1) evite |= 1 << tc[b];
            }
        }
        if (!c || c > 3 && !(pris7 >> c & 1)) {
            if (m & 0x0E) {        /* R3, R2, R1 : libres pour tous */
                k = m & ~evite & 0x0E;
                if (!k) k = m & 0x0E;
                c = k & 8 ? 3 : k & 4 ? 2 : 1;
            } else if ((k = m & pris7)) c = k & 0x80 ? 7 : k & 16 ? 4 : 5;
            else if (avant || vc[v] > 4 || vk[v] & 68) c = m & 16 ? 4 : m & 32 ? 5 : m & 0x80 ? 7 : 0;
            else c = 0;            /* sauver R4 coûterait plus cher */
        }
        if (c) {
            tc[v] = c;
            if (c > 3) pris7 |= 1 << c;
        } else {
            /* v doit rester : c'est le moins coûteux de ses voisins qui part */
            best = v;
            if (vk[v] & 68) {
                best = 0;
                for (w = 8; w < nv; w++)
                    if (tc[w] && !(vk[w] & 84) && p[-lmot + (w >> 4)] >> (w & 15) & 1 && (!best || vc[w] < vc[best])) best = w;
#ifdef TRACE
                if (!best && !nrejets) { fprintf(stderr, "v%d\n", v); trace("bloque"); }
#endif
                if (!best && !nrejets) erreur("expression trop complexe");
            }
            if (best) vk[best] |= 16;
            nrejets++;
        }
    }
    return nrejets;
}

int motsfn(void);                  /* taille du code, ccsor.c */


void registres(void) {
    struct ins *i;
    int k, n, tours;
    comptedef();
    for (i = tete->n; i != tete; i = i->n)
        if (i->op == LI && i->d > 7 && td[i->d] == 1 && !vk[i->d]) {
            vk[i->d] = 1; vs[i->d] = i->s; vv[i->d] = i->v;
        }
    nrej = pris7 = 0;
    sansr7 = 0;
    vifs = ta;
    for (tours = 0; ; tours++) {
        if (tours == 40) erreur("fonction trop complexe");
        renum();
        comptedef();
        lmot = (nv + 15) >> 4;
        if ((nlabf + 1) * lmot > NENS) erreur("fonction trop grande");
        n = (nlabf + 1) * lmot;
        for (k = 0; k < n; k++) *(ens(0) + k) = 0;
        while (remonte(0)) ;
        for (k = 0; k < nv; k++) {
            int *p;
            vc[k] = tc[k] = 0;
            vk[k] &= ~64;
            p = rang(k);
            for (n = 0; n < lmot; n++) *p++ = 0;
        }
        nmov = appelle = 0;
        remonte(1);
        n = colorie();
#ifdef TRACE
        fprintf(stderr, "tour %d : %d rejets, nv=%d :", tours, n, nv);
        for (k = 8; k < nv; k++) if (vk[k] & 16) fprintf(stderr, " v%d(%d,%d)", k, vk[k], vc[k]);
        fprintf(stderr, "\n");
        if (tours > 8) trace("tour");
#endif
        if (!n) {
            if (sansr7 || motsfn() < 250) break;
            sansr7 = 1;            /* longs sauts : as y détruit R7 ; il sera toujours sauvé */
            if (!(pris7 & 0x80)) break;
        } else { b0(B_SYM); rejette(); }
    }
    b0(B_SYM);
    for (i = tete->n; i != tete; i = i->n) {
        k = pr[i->op];
        if (k & 1) i->d = tc[i->d];
        if (k & 2) i->a = tc[i->a];
        if (k & 4) i->b = tc[i->b];
    }
}
