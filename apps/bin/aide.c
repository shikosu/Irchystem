/* aide.c : AIDE.IRX, « aide CMD » du Terminal (rapport 08 §4.5) sorti en programme texte (§7) : les lignes de AIDE.TXT qui suivent @CMD
   jusqu'au prochain @. « aide » seul : la liste courte (dans le Terminal jusqu'au rapport 10 : elle y prenait 450 mots). Pas de section : « aide : pas d'aide pour CMD », code 1.
   Pas de fichier : « AIDE.TXT : fichier introuvable », code 1. AIDE.TXT est à la racine : le programme le lit par « /AIDE.TXT », car il prend le
   dossier courant du Terminal qui l'a lancé (lot 4B). */
#include "irx.h"

char a[64], l[120], sor[2000];
int ns;

int lit(void) {                  /* une ligne de AIDE.TXT dans l ; 0 à la fin */
    int c, n;
    n = 0;
    while ((c = lire()) >= 0 && c != '\n') if (n < 119) l[n++] = c;
    l[n] = 0;
    return c >= 0 || n;
}

int main(void) {
    int ok, i, j;
    if (!lire_arguments(a, 64)) {  /* « aide » seul : la liste courte ; elle marche sans AIDE.TXT */
        puts("fichiers   : ls cat rm cp mv wc head tail grep hexdump df");
        puts("dossiers   : cd pwd mkdir rmdir");
        puts("programmes : ps kill mem uptime version carte bureau heure eteindre");
        puts("             cc as edit ccd debug ; NOM [ARG...] [&] lance NOM.IRX");
        puts("m\xE9dias     : gif play ; run PROG.IMX [ARG...]");
        puts("shell      : echo set unset sh exit efface aide ; NOM=valeur ; > >>");
        puts("scripts    : if while for break continue test [ ] true false let read");
        puts("encha\xEEner  : ; && || | (aide enchainer, aide tubes) ; more");
        puts("noms       : * et ? (aide jokers) ; Tab, Page haut (aide touches)");
        puts("aide CMD   : la syntaxe d'une commande");
        return 0;
    }
    for (i = 0; a[i]; i++) if (a[i] >= 'a' && a[i] <= 'z') a[i] -= 32;
    if (!ouvrir("/AIDE.TXT")) {
        puts("AIDE.TXT : fichier introuvable");
        return 1;
    }
    ok = 0;                        /* 0 : cherche @CMD ; 1 : dans la section ; 2 : après */
    while (lit()) {
        if (l[0] == '@') {
            if (ok == 1) ok = 2;
            else if (!ok) {
                for (j = 0; a[j] && (l[j + 1] >= 'a' && l[j + 1] <= 'z' ? l[j + 1] - 32 : l[j + 1]) == a[j]; j++) ;
                for (i = j + 1; l[i] == ' '; i++) ;
                if (!a[j] && !l[i]) ok = 1;
            }
        } else if (ok == 1) { for (i = 0; l[i]; i++) sor[ns++] = l[i]; sor[ns++] = '\n'; }
    }
    sor[ns] = 0;
    if (ok) { for (i = 0; i < ns; i++) putchar(sor[i]); return 0; }
    printf("aide : pas d'aide pour %s\n", a);
    return 1;
}
