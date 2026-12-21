/* cclex.c : lecture du source, préprocesseur, mots du langage. */

enum {
    J_NB = 128, J_CH, J_ID, J_FIN,
    J_EGA, J_DIF, J_INF, J_SUP, J_ET, J_OU, J_DG, J_DD, J_PP, J_MM, J_FL, J_ETC, J_OPA,
    /* mots-clés, dans l'ordre de motscles */
    J_INT, J_UNSIGNED, J_CHAR, J_VOID, J_STRUCT, J_ENUM, J_TYPEDEF, J_STATIC, J_EXTERN,
    J_CONST, J_VOLATILE, J_REGISTER, J_AUTO, J_SIGNED, J_IF, J_ELSE, J_WHILE, J_DO, J_FOR,
    J_BREAK, J_CONTINUE, J_RETURN, J_SWITCH, J_CASE, J_DEFAULT, J_SIZEOF, J_ASM
};
char *motscles = "int unsigned char void struct enum typedef static extern const volatile register auto signed if else while do for break continue return switch case default sizeof asm ";

int jt, jv;                        /* mot en cours, valeur du nombre */
struct type *jty;                  /* type du nombre */
struct nom *jn;                    /* nom, et le symbole visible sous ce nom */
struct sym *js;
int jlig;                          /* ligne du mot précédent */
int *lp;                           /* caractère en cours */
int comment;                       /* option -c */

int mbuf[NMB], mtop;               /* textes des macros en cours */
int *mret[8], mdeb[8], mp;         /* où reprendre après chacune */
int nif;                           /* #ifdef ouverts */

void finmots(void);

/* ---- noms et symboles ---- */
struct nom *nomme(void) {          /* nom qui est dans id[] ; js = son symbole */
    struct nom *n;
    b0(B_NOM);
    n = cherche();
    js = n->s;
    b0(B_SYM);
    return n;
}
void lie(struct nom *n, struct sym *s) {
    b0(B_NOM);
    n->s = s;
    b0(B_SYM);
}
struct sym *visible(struct nom *n) {
    struct sym *s;
    b0(B_NOM);
    s = n->s;
    b0(B_SYM);
    return s;
}

/* Nouveau symbole. Ceux d'une fonction (S_LOC, S_TAB) partent du haut de la table et sont
   rendus à la fin de la fonction. */
struct sym *nouv(int k, struct type *t, struct nom *n, int v) {
    struct sym *s;
    if (nsym >= nlocs) erreur("trop de symboles");
    if (k == S_LOC || k == S_TAB) s = syms + --nlocs;
    else s = syms + nsym++;
    s->k = k; s->t = t; s->v = v; s->n = n;
    s->x = 0; s->a = s->c = 0;
    s->o = 0;
    if (n) {
        s->o = visible(n);
        lie(n, s);
    }
    return s;
}

struct nom *nomde(char *s) {
    for (idl = 0; *s && *s != ' '; s++) id[idl++] = *s;
    return nomme();
}

/* ---- préprocesseur ---- */
int *blancs(int *p) { while (*p == ' ' || *p == 9) p++; return p; }

int fini(int *p) {                 /* plus rien d'utile sur la ligne */
    p = blancs(p);
    return !*p || *p == '/' && (p[1] == '/' || p[1] == '*');
}

int echap(void);

void define(void) {
    int *p, *q, v, c, g;
    struct nom *n;
    struct sym *s;
    lp = lirenom(blancs(lp));
    if (!idl) erreur("nom attendu");
    if (*lp == '(') erreur("macro a parametres : non geree");
    n = nomme();
    s = js;
    if (s && s->k <= S_CST) s->k = 0; else s = nouv(0, tint, n, 0);
    p = q = lp = blancs(lp);
    /* un simple nombre devient une constante, sans texte à relire */
    c = *p == '-';
    p += c;
    if (chiffre(*p)) {
        p = nombre(p);
        v = c ? -nbv : nbv;
    } else if (*p == 39) {
        lp++;
        v = echap();
        p = lp + 1;
    } else c = 2;
    if (c < 2 && fini(p)) {
        s->k = S_CST;
        s->v = w16(v);
        s->t = !c && v & 0x8000 ? tuns : tint;
        lp = p;
        return;
    }
    p = q;
    s->k = S_MAC;
    s->v = ntxt;
    b0(B_NOM);
    g = 0;
    while (*p && (g || !fini(p) || *p == ' ')) {
        if (ntxt >= MAXTXT - 2) erreur("trop de texte de macros");
        if (*p == '"' || *p == 39) g ^= 1;
        txt[ntxt++] = *p++;
    }
    txt[ntxt++] = 0;
    b0(B_SYM);
    lp = p;                        /* la suite ne peut être qu'un commentaire */
}

int cond(void) {                   /* genre de la ligne : 1 #ifdef, 2 #else, 3 #endif, 0 autre */
    int *p;
    p = blancs(ln);
    if (*p++ != '#') return 0;
    p = blancs(p);
    if (p[0] == 'i' && p[1] == 'f') return 1;
    if (p[0] == 'e') return p[1] == 'l' ? 2 : 3;
    return 0;
}

void passe(int sinon) {            /* saute jusqu'au #endif, ou au #else si sinon */
    int n, k;
    n = 0;
    while (1) {
        if (!ligne()) erreur("#endif attendu");
        k = cond();
        if (k == 1) n++;
        if (n) { if (k == 3) n--; }
        else if (k == 3 || k == 2 && sinon) {
            if (k == 3) nif--;
            return;
        }
    }
}

void directive(void) {
    char nf[NFIC];
    int i, k;
    lp = lirenom(blancs(lp));
    k = id[0];
    if (k == 'i' && id[1] == 'f' && idl > 2) {
        i = id[2];
        nif++;
        lirenom(blancs(lp));
        nomme();
        if ((js != 0) == (i == 'n')) passe(1);
    } else if (k == 'e' && nif) {
        if (id[1] == 'l') passe(0); else nif--;
    } else if (k == 'd') { define(); return; }
    else if (k == 'u') {
        lirenom(blancs(lp));
        lie(nomme(), 0);
    } else if (k == 'i' && id[1] == 'n') {
        lp = blancs(lp);
        if (*lp++ != '"') erreur("'\"' attendu");
        for (i = 0; *lp && *lp != '"' && i < NFIC - 1; i++) nf[i] = *lp++;
        nf[i] = 0;
        inclure(nf);
    } else erreur("directive # inconnue");
    lp = ln;
    *lp = 0;
}

int nligne(void) {                 /* ligne suivante du source, 0 = fin */
    int *p;
    if (!ligne()) return 0;
    lp = ln;
    if (comment) {
        finmots();
        sors("; ");
        for (p = ln; *p; p++) ecrire(*p);
        ecrire('\n');
    }
    return 1;
}

/* ---- mots ---- */
int blanc(void) {                  /* avance au prochain caractère utile ; 0 = fin du source */
    int c, l, f;
    while (1) {
        c = *lp;
        if (c == ' ' || c == 9) lp++;
        else if (!c) {
            if (mp) { lp = mret[--mp]; mtop = mdeb[mp]; }
            else {
                if (!nligne()) return 0;
                lp = blancs(lp);
                if (*lp == '#') { lp++; directive(); }
            }
        } else if (c == '/' && lp[1] == '/') { while (*lp) lp++; }
        else if (c == '/' && lp[1] == '*') {
            lp += 2;
            l = lig; f = fp;
            while (*lp != '*' || lp[1] != '/') {
                if (*lp) lp++;
                else if (!nligne()) { lig = l; fp = f; erreur("commentaire non ferme"); }
            }
            lp += 2;
        } else return c;
    }
}

int hexa(void) {
    int c;
    c = *lp++ | 32;
    if (c >= '0' && c <= '9') return c - '0';
    if (c < 'a' || c > 'f') erreur("chiffre hexa attendu");
    return c - 'a' + 10;
}

int echap(void) {                  /* un caractère d'une chaîne, \ compris */
    int c;
    c = *lp++;
    if (!c) { lp--; erreur("guillemet non ferme"); }
    if (c == 92) {
        c = *lp++;
        if (c == 'n') return 10;
        if (c == 't') return 9;
        if (c == 'r') return 13;
        if (c == '0') return 0;
        if (c == 'b') return 8;
        if (c == 'e') return 27;
        if (c == 'x') { c = hexa(); return c * 16 + hexa(); }
        if (c != 92 && c != 39 && c != '"') erreur("caractere \\ inconnu");
    } else if ((c | 1) == 0xC3 && *lp >= 0x80 && *lp < 0xC0)
        return (c & 3) << 6 | *lp++ & 63;          /* UTF-8 du Mac : é, à… en un caractère */
    return c;
}

int carac(void) {                  /* caractère suivant d'une chaîne, -1 = fin */
    while (*lp == '"') {           /* "ab" "cd" : une seule chaîne */
        lp++;
        if (blanc() != '"') return -1;
        lp++;
    }
    return echap();
}

int mot(void) {                    /* un nom vient d'être lu ; 0 = c'était une macro */
    int *p;
    jn = nomme();
    jt = J_ID;
    if (!js || js->k > S_MAC) return 1;
    if (js->k == S_CLE) { jt = js->v; return 1; }
    if (mp == 8) erreur("macros trop imbriquees");
    mret[mp] = lp;
    mdeb[mp++] = mtop;
    lp = mbuf + mtop;
    p = txt + js->v;
    b0(B_NOM);
    do {
        if (mtop == NMB) erreur("macro trop longue");
        mbuf[mtop++] = *p;
    } while (*p++);
    b0(B_SYM);
    return 0;
}

void suiv(void) {                  /* mot suivant */
    int c, d;
    jlig = lig;
    do {
        c = blanc();
        if (!c) { jt = J_FIN; return; }
        if (!lettre(c)) break;
        lp = lirenom(lp);
    } while (!mot());
    if (lettre(c)) return;
    if (chiffre(c)) {
        lp = nombre(lp);
        jt = J_NB;
        jv = w16(nbv);
        jty = nbv & 0x8000 ? tuns : tint;
        if ((*lp | 32) == 'u') { lp++; jty = tuns; }
        return;
    }
    lp++;
    if (c == '"') { jt = J_CH; return; }
    if (c == 39) {
        jt = J_NB;
        jty = tint;
        jv = echap();
        if (*lp++ != 39) erreur("apostrophe attendue");
        return;
    }
    d = *lp;
    jt = 0;
    if (d == '=') {
        if (c == '=') jt = J_EGA;
        else if (c == '!') jt = J_DIF;
        else if (c == '<') jt = J_INF;
        else if (c == '>') jt = J_SUP;
    } else if (d == c) {
        if (c == '&') jt = J_ET;
        else if (c == '|') jt = J_OU;
        else if (c == '+') jt = J_PP;
        else if (c == '-') jt = J_MM;
        else if (c == '<') jt = J_DG;
        else if (c == '>') jt = J_DD;
        else if (c == '.' && lp[1] == c) { jt = J_ETC; lp++; }
        if (jt) d = lp[1];
    } else if (c == '-' && d == '>') jt = J_FL;
    if (jt) {
        lp++;
        c = jt;
        if (c != J_DG && c != J_DD) return;
    }
    jt = c;
    if (d == '=' && (c == J_DG || c == J_DD || c == '+' || c == '-' || c == '*' || c == '/' || c == '%'
                     || c == '&' || c == '|' || c == '^')) {
        lp++;
        jt = J_OPA;
        jv = c;
    }
    if (c < 33 || c == '#' || c == '$' || c == '@' || c == 92 || c == 96 || c == 127)
        erreur("caractere invalide");
}

char *msgatt = "' attendu";
void attend(int c) {               /* exige le mot c et passe au suivant */
    if (jt != c) {
        lig = jlig;
        ou(); putchar(39); putchar(c); aff(msgatt); putchar('\n');
        abandon();
    }
    suiv();
}
int si(int c) {                    /* passe le mot c s'il est là */
    if (jt != c) return 0;
    suiv();
    return 1;
}
void inconnu(char *m, struct nom *n) {             /* erreur sur un nom : "m : nom" */
    int i, *p;
    ou(); aff(m); aff(" : ");
    b0(B_NOM);
    p = txt + n->tx;
    for (i = 0; i < p[0]; i++) putchar(i & 1 ? p[1 + (i >> 1)] >> 8 : p[1 + (i >> 1)] & 255);
    putchar('\n');
    abandon();
}
