/* texte.h : le socle des programmes texte du lot 2B (rapport 08 §3.6 et §7) : HEXDUMP.IRX, GREP.IRX, WC.IRX, HEAD.IRX, TAIL.IRX, DF.IRX.
   Chaque programme fait « #include "term/texte.h" » (apps/ est dans les -I de os/faire.sh), puis sa commande c_NOM(n, a), puis
       int main(void) { int n; n = tx_args("nom"); return tx_fin(c_nom(n, tx_mots)); }

   Les noms sont ceux de l'interface du Terminal (§4.6) : ecrit, ecrit_n, ecrit_32, faute, faute_txt, erreur_arg, option ; une
   commande écrite pour le Terminal (fichiers.c) passe donc ici sans changer (cp et mv, si on doit les sortir à leur tour).
   Tout ce que le programme écrit va dans sa sortie (vers_parent), donc dans le Terminal, ou dans le fichier de la redirection :
   les messages d'erreur aussi (un programme n'a qu'une sortie). Échap : c'est le Terminal qui arrête le programme.

   Règle d'irx.h : vers_parent() peut rendre la main (sortie pleine : 512 caractères non lus), donc jamais avec un fichier ouvert.
   Ici, la sortie passe par un tampon de 400 caractères. Quand il se vide, le fichier lu est tenu pour FERMÉ : la lecture suivante
   (fx_bloc) le rouvre et saute les morceaux de 512 octets déjà lus. Un programme dont la sortie tient dans 400 caractères
   n'est jamais interrompu ; sinon chaque vidage coûte une relecture du début du fichier (jusqu'à un secteur par 512 octets lus). */
#include "irx.h"

enum { TXO = 400 };
char tx_o[TXO + 1];                /* la sortie en attente */
int tx_no;
char tx_arg[66];                   /* les arguments, coupés en mots sur place */
int tx_tube;                       /* la marque du Terminal (rapport 31 §4) : bit 0, mon entrée est un tube ; bit 1, ma sortie en est un */
char *tx_mots[18];
int tx_ferme;                      /* 1 : le flux du moniteur n'est plus à moi (sortie rendue) : fx_bloc rouvre */

char *tx_msg[12] = { "fichier introuvable", "c'est un dossier", "ce n'est pas un dossier", "existe d\xE9j\xE0", "dossier pas vide", "nom invalide",
                     "carte pleine", "erreur de la carte SD", "occup\xE9", "impossible", "pas encore", "dossier introuvable" };   /* -12 : -1 d'un dossier (lot 4B) */

/* ---- les arguments : mots séparés par des espaces, "..." garde les espaces ; tx_mots[0] = le nom de la commande ; rend le nombre de mots ---- */
int tx_args(char *cmd) {
    char *s, *d;
    int n;
    lire_arguments(tx_arg, 64);
    tx_mots[0] = cmd;
    n = 1;
    s = d = tx_arg;
    if (*s > 0 && *s < 4) { tx_tube = *s++; d = s; }
    while (n < 17) {
        while (*s == ' ') s++;
        if (!*s) break;
        tx_mots[n++] = d;
        if (*s == '"') {
            for (s++; *s && *s != '"'; ) *d++ = *s++;
            if (*s) s++;
        } else while (*s && *s != ' ') *d++ = *s++;
        if (*s) s++;
        *d++ = 0;
    }
    tx_mots[n] = 0;
    return n;
}

/* ---- la sortie ---- */
void tx_vide(void) {
    if (!tx_no) return;
    tx_ferme = 1;
    vers_parent(tx_o, tx_no);
    tx_no = 0;
}

void ecrit(char *s) {
    for (; *s; s++) {
        if (tx_no == TXO) tx_vide();
        tx_o[tx_no++] = *s;
    }
}

/* h:l sur 32 bits en décimal, à droite sur « largeur » colonnes (0 : sans espaces) */
void ecrit_32(unsigned h, unsigned l, int largeur) {
    char t[12], u[12];
    int k, i;
    unsigned x, q, r;
    k = 0;
    do {
        r = h % 10;
        h /= 10;
        x = r << 8 | l >> 8;
        q = x / 10;
        r = x % 10;
        x = r << 8 | (l & 255);
        l = q << 8 | x / 10;
        t[k++] = '0' + x % 10;
    } while (h || l);
    for (i = 0; i < largeur - k; i++) u[i] = ' ';
    while (k) u[i++] = t[--k];
    u[i] = 0;
    ecrit(u);
}

void ecrit_n(unsigned n, int largeur) { ecrit_32(0, n, largeur); }

/* le code de retour : la fin du programme */
int tx_fin(int code) {
    tx_vide();
    return code;
}

void faute_txt(char *nom, char *msg) {
    if (tx_tube & 2) ecrit("\x02");     /* dans un tube, le Terminal met à l'écran ce qui est entre 2 et 3 */
    ecrit(nom);
    ecrit(" : ");
    ecrit(msg);
    ecrit("\n");
    if (tx_tube & 2) ecrit("\x03");
}

int fx_maj(int c) { return c >= 'a' && c <= 'z' ? c - 32 : c; }

void faute(char *nom, int code) {
    char b[66];
    int i;
    for (i = 0; nom[i] && i < 64; i++) b[i] = fx_maj(nom[i]);
    b[i] = 0;
    faute_txt(b, code < 0 && code >= -12 ? tx_msg[-code - 1] : "erreur");
}

#include "term/joker.c"

/* k : 0 « il manque un argument », 1 « trop d'arguments », 2 « nombre invalide », 3 « il manque le nom du fichier » */
void erreur_arg(char *cmd, int k) {
    faute_txt(cmd, k == 0 ? "il manque un argument" : k == 1 ? "trop d'arguments" : k == 2 ? "nombre invalide" : "il manque le nom du fichier");
}

int fx_arg(char *c, int k) {
    erreur_arg(c, k);
    return 2;
}

/* -x -yz : le bit k de *dr pour permises[k] ; rend l'indice du premier mot qui n'est pas une option, -1 si option inconnue (message écrit) */
int option(char **a, int n, char *permises, int *dr) {
    int i, k;
    char *s, b[20];
    *dr = 0;
    for (i = 1; i < n; i++) {
        s = a[i];
        if (s[0] != '-' || !s[1]) break;
        for (s++; *s; s++) {
            for (k = 0; permises[k] && permises[k] != *s; k++) ;
            if (!permises[k]) {
                strcpy(b, "option inconnue -");
                b[17] = *s;
                b[18] = 0;
                faute_txt(a[0], b);
                return -1;
            }
            *dr |= 1 << k;
        }
    }
    return i;
}

/* ---- les nombres sur 32 bits : des paires {haut, bas} ---- */
void fx_inc(unsigned *p) {
    p[1]++;
    if (!p[1]) p[0]++;
}

void fx_add(unsigned *p, unsigned h, unsigned l) {
    p[1] += l;
    if (p[1] < l) p[0]++;
    p[0] += h;
}

int fx_zero(unsigned *p) { return !p[0] && !p[1]; }

/* ---- lire un fichier : le flux du moniteur en mode 0 (2 octets par mot, octet haut d'abord, CR gardés), par blocs de 512 octets dans tlire[] ---- */
char *fx_nom;                      /* le fichier ouvert */
unsigned fx_rh, fx_rl;             /* octets pas encore lus */
unsigned fx_ck[2];                 /* blocs de 512 octets déjà lus */
unsigned fx_sk[2];
int fx_pos, fx_nb;                 /* octet courant et octets du bloc */
int fx_err;                        /* 1 : la lecture a échoué */
int fx_cont;                       /* fx_ligne : 1 si la ligne continue au prochain appel */
char fx_l[204];                    /* une ligne */
int fx_t[3];

/* L'octet i du bloc */
int fx_o(int i) {
    int w;
    w = tlire[i >> 1];
    return (i & 1 ? w : w >> 8) & 255;
}

/* Ouvre NOM en lecture. Rend 0, ou écrit le message et rend 1 (un nom qui ne peut pas exister est « introuvable »). */
int fx_ouvre(char *nom) {
    int r;
    if (!nom) {                    /* pas de nom : mon entrée (le tube) */
        fx_nom = 0;
        fx_pos = fx_nb = fx_err = 0;
        return 0;
    }
    r = fichier_op(4, nom, fx_t);
    if (!r && fx_t[2] & 0x10) r = -2;
    if (!r) r = fichier_op(1, nom, 0);
    if (r) {
        faute(nom, r == -6 ? -1 : r);
        return 1;
    }
    fx_nom = nom;
    fx_rh = fx_t[0];
    fx_rl = fx_t[1];
    fx_ck[0] = fx_ck[1] = fx_pos = fx_nb = fx_err = tx_ferme = 0;
    return 0;
}

/* Échap (rapport 08 §3.8) : un programme attaché voit les touches de la fenêtre du Terminal (tenue() du noyau). Un programme
   qui n'écrit rien ne rend jamais la main au Terminal : c'est lui qui regarde Échap, à chaque bloc de 256 mots lus. */
int fx_arret;                      /* 1 : Échap tenue pendant une lecture ; le programme s'arrête par fx_stop() */
int interrompu(void) { return tenue(0x129); }

/* Le bloc suivant dans tlire[] (512 octets au plus, sans dépasser la taille) ; rend son nombre d'octets, 0 à la fin (ou Échap). */
char tx_in[256];
int tx_entree(void) {              /* un bloc de mon entrée dans tlire[], 2 caractères par mot comme un fichier ; 0 à la fin */
    int i, n;
    n = lire_parent(tx_in, 256);
    for (i = 0; i < n; i++) {
        if (i & 1) tlire[i >> 1] |= tx_in[i] & 255;
        else tlire[i >> 1] = tx_in[i] << 8;
    }
    return n < 0 ? 0 : n;
}

int fx_bloc(void) {
    unsigned c;
    if (!fx_nom) return tx_entree();
    if (fx_zero(&fx_rh)) return 0;
    if (interrompu()) {
        fx_arret = 1;
        return 0;
    }
    if (tx_ferme) {                /* la sortie a pu rendre la main : le flux n'est plus à moi. On rouvre et on saute ce qui est lu. */
        tx_ferme = 0;
        if (fichier_op(1, fx_nom, 0)) {
            fx_err = 1;
            return 0;
        }
        fx_sk[0] = fx_ck[0];
        fx_sk[1] = fx_ck[1];
        while (!fx_zero(fx_sk)) {
            if (apific(7, tlire, 0, TLIRE)) {
                fx_err = 1;
                return 0;
            }
            if (!fx_sk[1]) fx_sk[0]--;
            fx_sk[1]--;
        }
    }
    if (apific(7, tlire, 0, TLIRE)) c = 0; else c = nbfic << 1;
    if (!c) {
        fx_err = 1;                /* le fichier devait encore avoir des octets */
        return 0;
    }
    fx_inc(fx_ck);
    if (!fx_rh && fx_rl < c) c = fx_rl;
    if (fx_rl < c) fx_rh--;
    fx_rl -= c;
    return c;
}

/* La ligne suivante dans fx_l (sans LF ni CR). coupe = 1 : seulement ses 200 premiers caractères (le reste est jeté) ;
   coupe = 0 : par morceaux de 200 ; fx_cont = 1 si la ligne continue au prochain appel. Rend 0 à la fin du fichier. */
int fx_ligne(int coupe) {
    int c, k, vu;
    k = vu = fx_cont = 0;
    for (;;) {
        if (fx_pos >= fx_nb) {
            fx_nb = fx_bloc();
            fx_pos = 0;
            if (!fx_nb) break;
        }
        if (k == 200 && !coupe) {
            fx_cont = 1;
            break;
        }
        c = fx_o(fx_pos++);
        vu = 1;
        if (c == '\n') break;
        if (c != '\r' && c && k < 200) fx_l[k++] = c;
    }
    fx_l[k] = 0;
    return vu;
}

/* Rend 1 (et écrit le message) si la lecture a échoué */
int fx_fin(char *nom) {
    if (!fx_err) return 0;
    faute(nom, -8);
    return 1;
}

/* ---- ce qu'il faut pour sortir cp et mv du Terminal à leur tour (fichiers.c : c_cp, c_mv s'écrivent ici sans changer) ---- */
char fx_p[80];                     /* un chemin composé */

int fx_stop(char *c) {
    faute_txt(c, "arr\xEAt\xE9");
    return 130;
}

void fx_cat(char *d, char *s) { strcpy(d + strlen(d), s); }

int fx_meme(char *x, char *y) {     /* mêmes noms, majuscules et minuscules confondues */
    while (*x && fx_maj(*x) == fx_maj(*y)) {
        x++;
        y++;
    }
    return !*x && !*y;
}

/* fx_p = d/NOM, où NOM est le dernier morceau de src */
void fx_dans(char *d, char *src) {
    char *b, *s;
    strcpy(fx_p, d);
    if (*d && d[strlen(d) - 1] != '/') fx_cat(fx_p, "/");
    for (b = s = src; *s; s++) if (*s == '/') b = s + 1;
    fx_cat(fx_p, b);
}

/* ---- head, tail, hexdump : -n N ---- */
/* Après option() : le nombre qui suit -n, de 0 à 32767 ; -1 (message écrit) sinon. *i avance. */
int fx_nombre(char *cmd, int n, char **a, int *i) {
    char *s;
    int v, d;
    if (*i >= n) {
        erreur_arg(cmd, 0);
        return -1;
    }
    s = a[(*i)++];
    v = 0;
    for (d = 0; s[d]; d++) {
        if (s[d] < '0' || s[d] > '9' || v > 3276) break;
        v = v * 10 + s[d] - '0';
        if (v < 0) break;
    }
    if (s[d] || !d) {
        erreur_arg(cmd, 2);
        return -1;
    }
    return v;
}

/* head et tail : les options, le nombre N (10 par défaut) et le nom du fichier ; rend l'indice du fichier, ou -1 */
int fx_ht(int n, char **a, int *nn) {
    int dr, i;
    i = option(a, n, "n", &dr);
    if (i < 0) return -1;
    *nn = 10;
    if (dr & 1 && (*nn = fx_nombre(a[0], n, a, &i)) < 0) return -1;
    if (i >= n && tx_tube & 1) return i;      /* a[n] vaut 0 : l'entrée */
    if (i >= n || n - i > 1) {
        erreur_arg(a[0], i >= n ? 3 : 1);
        return -1;
    }
    return i;
}
