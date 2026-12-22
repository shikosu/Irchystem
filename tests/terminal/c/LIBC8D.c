/* LIBC8D.c : le pilote de la libc des .IRX (contrat 08 §2.3, §6.3, T22), compilé avec lib/irx.h, comme PRINTF8 : ouvrir(), creer(), ecrire(), fermer(), supprimer() sont donc
   ceux des programmes lancés par le noyau (chemins, dossier courant du programme, fermer() qui abandonne après une erreur), pas ceux des .IMX du moniteur (API8 est compilé avec
   irx8.h puis libc.h : IRX_H n'y est pas défini, il prend l'autre libc).
   Un coup : API8 le lance (lancer_avec, sans lien) ; il hérite du dossier courant d'API8 ; il lit UNE commande dans ses arguments (63 caractères au plus), la fait, écrit
   « @LIBC8D TAG valeurs » puis « @LIBC8D FIN » sur l'UART et se termine (code 0).
     WF chemin hex       creer, ecrire chaque octet (jusqu'à 25), fermer              -> @LIBC8D WF code_creer dernier_code_ecrire code_fermer
     WN chemin n         creer + n octets 'a'..'z' (jusqu'à 30000), on s'arrête au premier ecrire qui rend 0 -> @LIBC8D WN code_creer octets_écrits premier_échec_ou_1 code_fermer
     MF dossier debut n taille   n fichiers F000.TXT (à partir de `debut`) de `taille` octets (x)                 -> @LIBC8D MF faits code_creer_du_dernier code_fermer_du_dernier
     MZ dossier debut n  supprimer F(debut).TXT ... n fichiers                                                    -> @LIBC8D MZ supprimés
     SL chemin           supprimer                                                                                -> @LIBC8D SL code
     OL chemin           ouvrir ; lit tout le fichier                                                             -> @LIBC8D OL code_ouvrir octets somme_a somme_b (Fletcher 16 bits, en hexa)
     CO chemin n         ouvrir + creer sans fermer entre les deux : ne sert pas (réservé)                       */
#include "irx.h"
#define LPUART (*(unsigned *)0xF040)
void l_c(int c) { while (!(LPUART & 2)) ; *(unsigned *)0xF041 = c; }
void l_s(char *s) { while (*s) l_c(*s++); }
void l_n(int n) {
    char b[8]; int i = 0;
    if (n < 0) { l_c('-'); n = 0 - n; }
    if (n == 0) { l_c('0'); return; }
    while (n) { b[i++] = '0' + n % 10; n = n / 10; }
    while (i) l_c(b[--i]);
}
void l_h(int n) {
    int i, d;
    for (i = 3; i >= 0; i--) { d = (n >> (4 * i)) & 15; l_c(d < 10 ? 48 + d : 55 + d); }
}
char l_arg[70]; char l_nom[70]; char l_nom2[70]; char l_buf[40];
int l_ent(char **p) {
    int v = 0;
    while (**p == 32) (*p)++;
    while (**p >= 48 && **p <= 57) { v = v * 10 + (**p - 48); (*p)++; }
    return v;
}
void l_mot(char **p, char *d) {
    int i = 0;
    while (**p == 32) (*p)++;
    while (**p && **p != 32 && i < 66) { d[i++] = **p; (*p)++; }
    d[i] = 0;
}
int l_hexv(int c) { if (c >= 48 && c <= 57) return c - 48; if (c >= 65 && c <= 70) return c - 55; if (c >= 97 && c <= 102) return c - 87; return 0 - 1; }
void l_rep(char *t) { l_s("@LIBC8D "); l_s(t); }
void l_nomnum(char *d, char *dossier, int num) {          /* DOSSIER/Fnnn.TXT */
    int k = 0;
    while (dossier[k]) { d[k] = dossier[k]; k++; }
    d[k++] = '/'; d[k++] = 'F'; d[k++] = 48 + num / 100 % 10; d[k++] = 48 + num / 10 % 10; d[k++] = 48 + num % 10;
    d[k++] = '.'; d[k++] = 'T'; d[k++] = 'X'; d[k++] = 'T'; d[k] = 0;
}
int main() {
    char *p; int c, r, a, b, k, i, n, d, j, t, m;
    lire_arguments(l_arg, 70);
    p = l_arg;
    l_mot(&p, l_nom);
    c = l_nom[0] * 256 + l_nom[1];
    if (c == 0x5746) {                                        /* WF */
        l_mot(&p, l_nom);
        while (*p == 32) p++;
        r = creer(l_nom); a = 0; i = 0;
        if (r == 1) { while (i < 25 && l_hexv(p[0]) >= 0 && l_hexv(p[1]) >= 0) { a = ecrire(l_hexv(p[0]) * 16 + l_hexv(p[1])); p += 2; i++; } }
        b = fermer();
        l_rep("WF "); l_n(r); l_c(' '); l_n(a); l_c(' '); l_n(b); l_c('\n');
    } else if (c == 0x574E) {                                 /* WN */
        l_mot(&p, l_nom); a = l_ent(&p);
        r = creer(l_nom); k = 1; i = 0;
        if (r == 1) { while (i < a) { j = ecrire(97 + i % 26); if (!j) { k = j; break; } i++; } }
        b = fermer();
        l_rep("WN "); l_n(r); l_c(' '); l_n(i); l_c(' '); l_n(k); l_c(' '); l_n(b); l_c('\n');
    } else if (c == 0x4D46) {                                 /* MF */
        l_mot(&p, l_nom2); d = l_ent(&p); a = l_ent(&p); n = l_ent(&p);
        r = 0; b = 0; i = 0;
        while (i < a) {
            l_nomnum(l_nom, l_nom2, d + i);
            r = creer(l_nom);
            if (r != 1) break;
            for (j = 0; j < n; j++) ecrire(120);
            b = fermer();
            if (b != 1) break;
            i++;
        }
        l_rep("MF "); l_n(i); l_c(' '); l_n(r); l_c(' '); l_n(b); l_c('\n');
    } else if (c == 0x4D5A) {                                 /* MZ */
        l_mot(&p, l_nom2); d = l_ent(&p); a = l_ent(&p);
        i = 0; n = 0;
        while (i < a) {
            l_nomnum(l_nom, l_nom2, d + i);
            if (supprimer(l_nom) == 1) n++;
            i++;
        }
        l_rep("MZ "); l_n(n); l_c('\n');
    } else if (c == 0x534C) {                                 /* SL */
        l_mot(&p, l_nom);
        l_rep("SL "); l_n(supprimer(l_nom)); l_c('\n');
    } else if (c == 0x4F4C) {                                 /* OL */
        l_mot(&p, l_nom); r = ouvrir(l_nom); a = 0; b = 0; n = 0;
        if (r == 1) { while ((i = lire()) >= 0) { a = (a + i) & 0xFFFF; b = (b + a) & 0xFFFF; n++; } }
        l_rep("OL "); l_n(r); l_c(' '); l_n(n); l_c(' '); l_h(a); l_c(' '); l_h(b); l_c('\n');
    } else {
        l_rep("INCONNU "); l_s(l_nom); l_c('\n');
    }
    l_s("@LIBC8D FIN\n");
    return 0;
}
