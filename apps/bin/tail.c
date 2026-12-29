/* tail.c : TAIL.IRX, la commande tail du Terminal (rapport 08 §4.1) sortie en programme texte (§7).
   tail [-n N] FICHIER : les N dernières lignes (10 par défaut). Le fichier est lu deux fois (compter, puis sauter), sans tampon de lignes.
   Une dernière ligne sans LF compte comme une ligne. */
#include "term/texte.h"

/* Dans un tube, l'entrée ne se relit pas : elle est gardée dans mes deux premières banques en plus (16 000 caractères au plus).
   Les deux copies sont celles de shell.c : pendant qu'une autre banque est en BANK0, ni pile ni variables. */
int tl_mab, tl_bk, tl_sp;
void tl_vers(char *src, int dst, int n);
void tl_de(char *dst, int src, int n);
asm(".func _tl_vers\n"
    "  ADDI R6,R6,-3\n  SW R4,0(R6)\n  SW R5,1(R6)\n  SW R7,2(R6)\n  LI R4,_tl_sp\n  SW R6,0(R4)\n"
    "  LI R4,_tl_mab\n  LW R4,0(R4)\n  LI R6,_tl_bk\n  LW R6,0(R6)\n  LI R5,0xF060\n  LI R7,0xA000\n  ADD R2,R2,R7\n  TST R3\n  BEQ tlef\n"
    "tlew: LW R7,0(R1)\n  SW R6,0(R5)\n  SW R7,0(R2)\n  SW R4,0(R5)\n"
    "  INC R1\n  INC R2\n  DEC R3\n  BNE tlew\n"
    "tlef: LI R6,_tl_sp\n  LW R6,0(R6)\n  LW R4,0(R6)\n  LW R5,1(R6)\n  LW R7,2(R6)\n  ADDI R6,R6,3\n  RET\n"
    ".func _tl_de\n"
    "  ADDI R6,R6,-3\n  SW R4,0(R6)\n  SW R5,1(R6)\n  SW R7,2(R6)\n  LI R4,_tl_sp\n  SW R6,0(R4)\n"
    "  LI R4,_tl_mab\n  LW R4,0(R4)\n  LI R6,_tl_bk\n  LW R6,0(R6)\n  LI R5,0xF060\n  LI R7,0xA000\n  ADD R2,R2,R7\n  TST R3\n  BEQ tllf\n"
    "tllw: SW R6,0(R5)\n  LW R7,0(R2)\n  SW R4,0(R5)\n  SW R7,0(R1)\n"
    "  INC R1\n  INC R2\n  DEC R3\n  BNE tllw\n"
    "tllf: LI R6,_tl_sp\n  LW R6,0(R6)\n  LW R4,0(R6)\n  LW R5,1(R6)\n  LW R7,2(R6)\n  ADDI R6,R6,3\n  RET\n");

/* n caractères à partir de p : vers la mémoire gardée (ecrire = 1) ou depuis elle, sans traverser une banque d'un coup */
void tl_copie(char *b, int p, int n, int ecrire_) {
    int m;
    while (n) {
        m = 8192 - p % 8192;
        if (m > n) m = n;
        tl_bk = banque(p / 8192);
        if (ecrire_) tl_vers(b, p % 8192, m); else tl_de(b, p % 8192, m);
        b += m;
        p += m;
        n -= m;
    }
}

int tail_tube(int k) {
    int fin, p, n, i, nl, der, saut;
    tl_mab = banque(0) - 1;
    fin = nl = 0;
    der = '\n';
    while ((n = lire_parent(tx_in, 256)) > 0 && fin <= 16000) {
        tl_copie(tx_in, fin, n, 1);
        for (i = 0; i < n; i++) if (tx_in[i] == '\n') nl++;
        der = tx_in[n - 1];
        fin += n;
    }
    if (der != '\n') nl++;
    saut = nl - k;                          /* les lignes à sauter */
    for (p = 0; p < fin; p += n) {
        n = fin - p < 200 ? fin - p : 200;
        tl_copie(fx_l, p, n, 0);
        for (i = 0; i < n && saut > 0; i++) if (fx_l[i] == '\n') saut--;
        if (saut > 0) continue;
        fx_l[n] = 0;
        ecrit(fx_l + i);
    }
    if (der != '\n' && k) ecrit("\n");
    return 0;
}

int c_tail(int n, char **a) {
    unsigned s[2];
    int i, k;
    i = fx_ht(n, a, &k);
    if (i < 0) return 2;
    if (!a[i]) return tail_tube(k);
    if (fx_ouvre(a[i])) return 1;
    s[0] = s[1] = 0;
    while (fx_ligne(1)) fx_inc(s);          /* première lecture : on compte les lignes */
    if (fx_arret) return fx_stop(a[0]);
    if (fx_fin(a[i]) || fx_ouvre(a[i])) return 1;
    if (!s[0] && s[1] < k) s[1] = 0; else {     /* à sauter : lignes - N */
        if (s[1] < k) s[0]--;
        s[1] -= k;
    }
    while (fx_ligne(0)) {                   /* seconde lecture : on saute, puis on écrit */
        if (!fx_zero(s)) {
            if (!fx_cont) {
                if (!s[1]) s[0]--;
                s[1]--;
            }
        } else {
            ecrit(fx_l);
            if (!fx_cont) ecrit("\n");
        }
    }
    if (fx_arret) return fx_stop(a[0]);
    return fx_fin(a[i]);
}

int main(void) {
    int n;
    n = tx_args("tail");
    return tx_fin(c_tail(n, tx_mots));
}
