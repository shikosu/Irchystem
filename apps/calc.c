/* calc.c : « Calculatrice » (rapport 32 §2) : entiers de 32 bits signés, en décimal, hexadécimal ou binaire, à la souris et au
   clavier. Calcul dans l'ordre des touches. Aucune IMAGE demandée : elle ne dessine qu'après une touche.

   DISPOSITION (zone utile de 396 x 248, fond GRIS)
   Écran : rect(8, 8, 380, 48), bord NOIR d'un pixel, fond BLANC. En haut (y = 12) : la base (« DEC », « HEX », « BIN ») à x = 16,
   « M » à x = 56 si la mémoire n'est pas nulle, l'opération en attente à x = 80. Le nombre (ou « Erreur ») à y = 34, aligné à
   droite : son dernier caractère finit à x = 380.
   Touches : 8 colonnes et 5 rangées, 44 x 32, la touche (colonne c, rangée r) a son coin en (8 + 48 c, 64 + 36 r).
       r\c   0    1    2    3    4    5    6    7
       0    DEC  HEX  BIN  MC   MR   M+   C    AC
       1    A    B    &    7    8    9    ÷    %
       2    C    D    |    4    5    6    ×    <<
       3    E    F    ^    1    2    3    -    >>
       4    ~    ±    <-   0    [ =    ]   [ +    ]          (= : colonnes 4 et 5 ; + : colonnes 6 et 7 ; 92 de large)
   Une touche : bord haut et gauche CLAIR, bord bas et droit SOMBRE (1 px), texte centré. Face BLANC pour les chiffres, GRIS pour
   les autres, BLEU (texte BLANC) pour la base choisie. Texte NOIR ; C et AC en rouge rvb(200, 0, 0) ; une touche sans effet dans
   la base choisie (A à F en décimal, 2 à F en binaire) : face GRIS, texte SOMBRE.

   CLAVIER : 0-9, a-f ; + - * (ou x) / % & | ^ ~ ; < pour <<, > pour >> ; = ou Entrée ; Retour arrière : effacer le dernier
   chiffre ; Suppr : C ; Maj + Suppr : AC ; F2, F3, F4 : décimal, hexadécimal, binaire ; F6 : M+ ; F7 : MR ; F8 : MC ; F9 : ± ;
   Échap : quitter.

   RÈGLES (ce que le contrat ne disait pas)
   - AC efface le calcul, pas la mémoire. C efface le nombre montré et garde l'opération en attente ; après « Erreur », C et AC
     font la même chose. Pendant « Erreur », seuls C, AC, MC et le changement de base agissent.
   - « 2 + = » : l'opérande est le nombre montré (donne 4). Une nouvelle opération juste après une autre la remplace.
   - ~, ±, MR, M+ après une opération : le nombre montré devient l'opérande.
   - Changer de base finit la saisie (le chiffre suivant commence un nouveau nombre).
   - « <- » n'agit que pendant une saisie ; en hexadécimal et en binaire il enlève un chiffre du motif de 32 bits.
   - << et >> sont des opérations sur les bits : les bits qui sortent sont perdus, sans « Erreur ». De 32 et plus : << donne 0,
     >> donne 0 ou -1. D'un nombre négatif : « Erreur ».
   - -2147483648 / -1 donne « Erreur » ; -2147483648 % -1 donne 0. M+ qui dépasse : « Erreur », la mémoire ne change pas.
   - En décimal la saisie va de -2147483648 à 2147483647 (le signe se met par ±) ; en hexadécimal et en binaire, on saisit les
     32 bits (FFFFFFFF vaut -1).

   La partie « règles » ne dépend pas de irx.h : un banc la compile avec ESSAI défini (cc ou clang). */

#ifndef ESSAI
#include "irx.h"
#endif

/* ================= les règles : 32 bits en deux mots ================= */

struct n32 { unsigned h, l; };

enum { O_RIEN, O_PLUS, O_MOINS, O_FOIS, O_DIV, O_RESTE, O_ET, O_OU, O_OUX, O_GAUCHE, O_DROITE };
enum {                             /* les actions ; les chiffres sont 0 à 15 */
    A_OP = 16,                     /* A_OP + O_PLUS ... A_OP + O_DROITE */
    A_EGAL = 32, A_NON, A_SIGNE, A_ARRIERE, A_C, A_AC, A_MC, A_MR, A_MPLUS, A_DEC, A_HEX, A_BIN
};

struct n32 cur, acc, dernier, mem;     /* le nombre montré, le premier opérande, l'opérande de « = » répété, la mémoire */
int attente, derniere_op;              /* l'opération en attente, celle que « = » refait */
int neuf = 1, vide, erreur, base = 10; /* neuf : le chiffre suivant commence un nombre ; vide : pas encore de second opérande */

void met(struct n32 *d, unsigned h, unsigned l) { d->h = h; d->l = l; }
void copier(struct n32 *d, struct n32 *s) { d->h = s->h; d->l = s->l; }
int nul(struct n32 *a) { return !a->h && !a->l; }
int negatif(struct n32 *a) { return a->h >> 15; }

void oppose(struct n32 *a) {
    a->l = 0 - a->l;
    a->h = ~a->h + !a->l;
}

/* r = a + b ; rend 1 si le résultat signé dépasse (r est alors faux) */
int plus(struct n32 *r, struct n32 *a, struct n32 *b) {
    unsigned l, h, sa, sb;
    sa = a->h >> 15; sb = b->h >> 15;
    l = a->l + b->l;
    h = a->h + b->h + (l < b->l);
    r->h = h; r->l = l;
    return sa == sb && (unsigned)(h >> 15) != sa;
}

int moins(struct n32 *r, struct n32 *a, struct n32 *b) {
    unsigned l, h, sa, sb;
    sa = a->h >> 15; sb = b->h >> 15;
    l = a->l - b->l;
    h = a->h - b->h - (a->l < b->l);
    r->h = h; r->l = l;
    return sa != sb && (unsigned)(h >> 15) != sa;
}

/* le signe sur une valeur absolue (0 à 0x80000000) : 1 si elle ne tient pas en 32 bits signés */
int signer(struct n32 *r, int neg) {
    if (r->h >> 15 && !(neg && r->h == 0x8000 && !r->l)) return 1;
    if (neg) oppose(r);
    return 0;
}

int fois(struct n32 *r, struct n32 *a, struct n32 *b) {
    struct n32 x, y;
    unsigned h, t;
    int neg, d;
    copier(&x, a); copier(&y, b);
    neg = negatif(a) != negatif(b);
    if (negatif(&x)) oppose(&x);
    if (negatif(&y)) oppose(&y);
    if (x.h && y.h) return 1;
    if (y.h) { copier(&x, b); copier(&y, a); if (negatif(&x)) oppose(&x); if (negatif(&y)) oppose(&y); }
    /* y tient sur 16 bits */
    d = mulhu(x.h, y.l) != 0;
    t = x.h * y.l;
    h = mulhu(x.l, y.l);
    r->l = x.l * y.l;
    h = h + t;
    if (h < t) d = 1;
    r->h = h;
    return d || signer(r, neg);
}

/* quotient (q) et reste (m) signés, vers zéro ; b n'est pas nul ; rend 1 si le quotient dépasse */
int diviser(struct n32 *q, struct n32 *m, struct n32 *a, struct n32 *b) {
    struct n32 x, y;
    unsigned rh, rl;
    int i, na, nb;
    copier(&x, a); copier(&y, b);
    na = negatif(a); nb = negatif(b);
    if (na) oppose(&x);
    if (nb) oppose(&y);
    rh = 0; rl = 0;
    for (i = 0; i < 32; i++) {             /* le reste reste sous y (2^31 au plus) : doublé, il tient sur 32 bits */
        rh = rh << 1 | rl >> 15;
        rl = rl << 1 | x.h >> 15;
        x.h = x.h << 1 | x.l >> 15;
        x.l = x.l << 1;
        if (rh > y.h || (rh == y.h && rl >= y.l)) {
            rh = rh - y.h - (rl < y.l);
            rl = rl - y.l;
            x.l = x.l | 1;
        }
    }
    met(m, rh, rl);
    if (na) oppose(m);
    copier(q, &x);
    return signer(q, na != nb);
}

/* a décalé de n (0 ou plus) : vers la gauche, ou vers la droite avec le signe */
void decaler(struct n32 *a, unsigned n, int droite) {
    unsigned s;
    s = droite && negatif(a) ? 0xFFFF : 0;
    if (n > 32) n = 32;
    while (n--) {
        if (droite) {
            a->l = a->l >> 1 | a->h << 15;
            a->h = a->h >> 1 | (s & 0x8000);
        } else {
            a->h = a->h << 1 | a->l >> 15;
            a->l = a->l << 1;
        }
    }
}

/* a = a (o) b ; rend 1 en cas d'erreur (dépassement, division par zéro, décalage négatif) */
int operer(struct n32 *a, int o, struct n32 *b) {
    struct n32 r, m;
    int e;
    e = 0;
    copier(&r, a);
    if (o == O_PLUS) e = plus(&r, a, b);
    else if (o == O_MOINS) e = moins(&r, a, b);
    else if (o == O_FOIS) e = fois(&r, a, b);
    else if (o == O_DIV || o == O_RESTE) {
        if (nul(b)) return 1;
        e = diviser(&r, &m, a, b);
        if (o == O_RESTE) { copier(&r, &m); e = 0; }
    }
    else if (o == O_ET) met(&r, a->h & b->h, a->l & b->l);
    else if (o == O_OU) met(&r, a->h | b->h, a->l | b->l);
    else if (o == O_OUX) met(&r, a->h ^ b->h, a->l ^ b->l);
    else {
        if (negatif(b)) return 1;
        decaler(&r, b->h ? 32 : b->l, o == O_DROITE);
    }
    if (!e) copier(a, &r);
    return e;
}

/* a = a * k + d, sans signe ; rend 1 si cela sort des 32 bits (k : 2, 10 ou 16) */
int empiler(struct n32 *a, unsigned k, unsigned d) {
    unsigned l, h, c, sort;
    l = a->l * k + d;
    c = mulhu(a->l, k) + (l < d);
    sort = mulhu(a->h, k);
    h = a->h * k + c;
    if (h < c) sort = 1;
    met(a, h, l);
    return sort != 0;
}

/* a = a / 10, sans signe ; rend le reste. Octet par octet : le reste par 256 plus un octet tient sur 16 bits. */
unsigned divise10(struct n32 *a) {
    unsigned r, x, h, l;
    x = a->h >> 8;                      h = x / 10 << 8; r = x % 10;
    x = r << 8 | (a->h & 255);          h = h | x / 10;  r = x % 10;
    x = r << 8 | a->l >> 8;             l = x / 10 << 8; r = x % 10;
    x = r << 8 | (a->l & 255);          l = l | x / 10;  r = x % 10;
    met(a, h, l);
    return r;
}

/* v écrit dans la base k (10 : avec le signe ; 2 et 16 : les 32 bits), sans zéros devant ; d : 34 caractères au moins */
void ecrire_nombre(char *d, struct n32 *v, int k) {
    struct n32 x;
    char t[34];
    int n, neg, c;
    copier(&x, v);
    neg = k == 10 && negatif(v);
    if (neg) oppose(&x);
    n = 0;
    do {
        if (k == 10) c = divise10(&x);
        else {
            c = x.l & (k - 1);
            decaler(&x, k == 16 ? 4 : 1, 1);
            if (k == 16) x.h = x.h & 0x0FFF;       /* sans signe */
            else x.h = x.h & 0x7FFF;
        }
        t[n++] = c < 10 ? '0' + c : 'A' + c - 10;
    } while (!nul(&x));
    if (neg) t[n++] = '-';
    while (n) *d++ = t[--n];
    *d = 0;
}

void chiffre(int d) {
    struct n32 v;
    int neg;
    if (d >= base) return;
    if (neuf) met(&v, 0, 0);
    else copier(&v, &cur);
    neg = base == 10 && negatif(&v);
    if (neg) oppose(&v);
    if (empiler(&v, base, d)) return;              /* refusé : la saisie ne change pas */
    if (base == 10 && signer(&v, neg)) return;
    copier(&cur, &v);
    neuf = 0;
    vide = 0;
}

void tout_effacer(void) {
    met(&cur, 0, 0);
    met(&acc, 0, 0);
    attente = O_RIEN; derniere_op = O_RIEN;
    neuf = 1; vide = 0; erreur = 0;
}

void operande(void) { neuf = 1; vide = 0; }        /* le nombre montré est complet */

void agir(int a) {
    struct n32 v;
    int o;
    if (a >= A_DEC) { base = a == A_DEC ? 10 : a == A_HEX ? 16 : 2; neuf = 1; return; }
    if (a == A_AC) { tout_effacer(); return; }
    if (a == A_MC) { met(&mem, 0, 0); return; }
    if (a == A_C) {
        if (erreur) tout_effacer();
        else { met(&cur, 0, 0); operande(); }
        return;
    }
    if (erreur) return;
    if (a < 16) chiffre(a);
    else if (a < A_EGAL) {
        o = a - A_OP;
        if (attente != O_RIEN && !vide) {
            if (operer(&acc, attente, &cur)) { erreur = 1; return; }
            copier(&cur, &acc);
        } else if (attente == O_RIEN) copier(&acc, &cur);
        attente = o;
        neuf = 1;
        vide = 1;
    } else if (a == A_EGAL) {
        if (attente != O_RIEN) {
            derniere_op = attente;
            copier(&dernier, &cur);
            if (operer(&acc, attente, &dernier)) { erreur = 1; return; }
            copier(&cur, &acc);
            attente = O_RIEN;
        } else if (derniere_op != O_RIEN) {
            copier(&v, &cur);
            if (operer(&v, derniere_op, &dernier)) { erreur = 1; return; }
            copier(&cur, &v);
        }
        operande();
    } else if (a == A_NON) {
        met(&cur, ~cur.h, ~cur.l);
        operande();
    } else if (a == A_SIGNE) {
        if (cur.h == 0x8000 && !cur.l) { erreur = 1; return; }
        oppose(&cur);
        if (vide) operande();                      /* sinon une saisie continue */
    } else if (a == A_ARRIERE) {
        if (neuf) return;
        if (base == 10) {
            o = negatif(&cur);
            if (o) oppose(&cur);
            divise10(&cur);
            if (o) oppose(&cur);
        } else {
            decaler(&cur, base == 16 ? 4 : 1, 1);
            if (base == 16) cur.h = cur.h & 0x0FFF;
            else cur.h = cur.h & 0x7FFF;
        }
    } else if (a == A_MR) {
        copier(&cur, &mem);
        operande();
    } else if (a == A_MPLUS) {
        if (plus(&v, &mem, &cur)) { erreur = 1; return; }
        copier(&mem, &v);
        operande();
    }
}

#ifndef ESSAI
/* ================= la fenêtre ================= */

enum { L = 396, H = 248, KX = 8, KY = 64, KL = 44, KH = 32, PX = 48, PY = 36, ROUGE = 0xC800 };
enum { NT = 38 };

char *nom_t[NT] = {
    "DEC", "HEX", "BIN", "MC", "MR", "M+", "C", "AC",
    "A", "B", "&", "7", "8", "9", "\xf7", "%",
    "C", "D", "|", "4", "5", "6", "\xd7", "<<",
    "E", "F", "^", "1", "2", "3", "-", ">>",
    "~", "\xb1", "<-", "0", "=", "+"
};
int act_t[NT] = {
    A_DEC, A_HEX, A_BIN, A_MC, A_MR, A_MPLUS, A_C, A_AC,
    10, 11, A_OP + O_ET, 7, 8, 9, A_OP + O_DIV, A_OP + O_RESTE,
    12, 13, A_OP + O_OU, 4, 5, 6, A_OP + O_FOIS, A_OP + O_GAUCHE,
    14, 15, A_OP + O_OUX, 1, 2, 3, A_OP + O_MOINS, A_OP + O_DROITE,
    A_NON, A_SIGNE, A_ARRIERE, 0, A_EGAL, A_OP + O_PLUS
};
char *nom_op[11] = { "", "+", "-", "\xd7", "\xf7", "%", "&", "|", "^", "<<", ">>" };
int f;

/* la place de la touche i : les 36 premières sont à leur case, « = » et « + » en prennent deux */
void place_touche(int i, int *x, int *y, int *l) {
    int c, r;
    r = i / 8; c = i % 8;
    if (i >= 36) c = 4 + 2 * (i - 36);
    *x = KX + PX * c;
    *y = KY + PY * r;
    *l = i >= 36 ? KL + PX : KL;
}

void dessine_touche(int i) {
    int x, y, l, a, face, encre;
    place_touche(i, &x, &y, &l);
    a = act_t[i];
    face = a < 16 ? BLANC : GRIS;
    encre = a == A_C || a == A_AC ? ROUGE : NOIR;
    if (a < 16 && a >= base) { face = GRIS; encre = SOMBRE; }
    if (a >= A_DEC && base == (a == A_DEC ? 10 : a == A_HEX ? 16 : 2)) { face = BLEU; encre = BLANC; }
    rect(f, x, y, l, KH, SOMBRE);
    rect(f, x, y, l - 1, KH - 1, CLAIR);
    rect(f, x + 1, y + 1, l - 2, KH - 2, face);
    texte(f, x + (l - 8 * strlen(nom_t[i])) / 2, y + 8, nom_t[i], encre, TRANSPARENT);
}

void dessine_ecran(void) {
    char s[34];
    rect(f, 8, 8, 380, 48, NOIR);
    rect(f, 9, 9, 378, 46, BLANC);
    texte(f, 16, 12, base == 10 ? "DEC" : base == 16 ? "HEX" : "BIN", SOMBRE, TRANSPARENT);
    if (!nul(&mem)) texte(f, 56, 12, "M", BLEU, TRANSPARENT);
    texte(f, 80, 12, nom_op[attente], BLEU, TRANSPARENT);
    if (erreur) strcpy(s, "Erreur");
    else ecrire_nombre(s, &cur, base);
    texte(f, 380 - 8 * strlen(s), 34, s, erreur ? ROUGE : NOIR, TRANSPARENT);
}

void appliquer(int a) {
    int i, avant;
    avant = base;
    agir(a);
    if (base != avant)
        for (i = 0; i < NT; i++) dessine_touche(i);
    dessine_ecran();
    montrer(f);
}

/* la touche du clavier : son action, ou -1 */
int action_clavier(int t, int mods) {
    if (t >= '0' && t <= '9') return t - '0';
    if (t >= 'a' && t <= 'f') return t - 'a' + 10;
    if (t >= 'A' && t <= 'F') return t - 'A' + 10;
    switch (t) {
    case '+': return A_OP + O_PLUS;
    case '-': return A_OP + O_MOINS;
    case '*': case 'x': return A_OP + O_FOIS;
    case '/': return A_OP + O_DIV;
    case '%': return A_OP + O_RESTE;
    case '&': return A_OP + O_ET;
    case '|': return A_OP + O_OU;
    case '^': return A_OP + O_OUX;
    case '<': return A_OP + O_GAUCHE;
    case '>': return A_OP + O_DROITE;
    case '~': return A_NON;
    case '=': case T_ENTREE: return A_EGAL;
    case T_ARRIERE: return A_ARRIERE;
    case T_SUPPR: return mods & 0x22 ? A_AC : A_C;
    case T_F1 + 1: return A_DEC;
    case T_F1 + 2: return A_HEX;
    case T_F1 + 3: return A_BIN;
    case T_F1 + 5: return A_MPLUS;
    case T_F1 + 6: return A_MR;
    case T_F1 + 7: return A_MC;
    case T_F1 + 8: return A_SIGNE;
    }
    return -1;
}

int main(void) {
    struct evt e;
    int i, x, y, l, a;
    f = fenetre("Calculatrice", L, H);
    if (f < 0) return 1;
    effacer(f, GRIS);
    for (i = 0; i < NT; i++) dessine_touche(i);
    dessine_ecran();
    montrer(f);
    while (evenement(f, &e) != FERMER) {
        if (e.type == TOUCHE) {
            if (e.touche == T_ECHAP) break;
            a = action_clavier(e.touche, e.mods);
            if (a >= 0) appliquer(a);
        } else if (e.type == APPUI && e.boutons == B_GAUCHE) {
            for (i = 0; i < NT; i++) {
                place_touche(i, &x, &y, &l);
                if (e.x >= x && e.x < x + l && e.y >= y && e.y < y + KH) { appliquer(act_t[i]); break; }
            }
        }
    }
    return 0;
}
#endif
