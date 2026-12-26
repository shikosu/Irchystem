/* ESSARR.c : le programme d'essai des bancs S100 à S103 (rapport 11 : la fonction 59, arret). Un seul programme, le premier argument choisit son rôle ; le
   deuxième (un nombre) : la place de sa fenêtre à droite de l'écran (hors du Terminal et de l'éditeur), ou, pour « f », la place du programme à arrêter.
     c   sans fenêtre : version() et les codes de retour d'arret() quand aucun arrêt n'est demandé
     t   témoin : FERMER : l'écrit et finit (code 0)
     s   sourd : FERMER : l'écrit et l'ignore
     x   FERMER : appelle arret(1), arret(0) et lancer(), écrit les trois résultats, finit
     m   marqué (arret(2)) : FERMER : l'écrit seulement. Touches : o finit ; l arret(3) ; a arret(0) ; e arret(1)
     k   sans fenêtre : se marque et finit sans enlever la marque
     u   sans fenêtre : arret(1)          a   sans fenêtre : arret(0)
     f P sans fenêtre : terminer(P, 1)
     y   FERMER : se marque (arret(2)) et continue. Touches : o finit ; l arret(3) ; a arret(0)
     z   sans fenêtre : arret(2), puis attend sans jamais finir
     v   marqué ; touche c : ferme sa fenêtre et continue (sans enlever la marque)
     g   marqué ; FERMER : ferme sa fenêtre et continue (sans enlever la marque)
   Sur l'UART : « @ESSARR MOT ... ». La fonction 59 n'est pas dans irx8.h : on lit son entrée dans la table (0x1040 + 59) ; 0 : on rend -999 sans appeler. */
#include "irx8.h"
struct fin { int pad[59]; int (*arret)(); };
#define TF ((struct fin *)0x1040)
int arr(int q) { if (!TF->arret) return -999; return TF->arret(q); }
void dit(char *mot, int n) { ps("@ESSARR "); ps(mot); pc(' '); pn(n); pc('\n'); }
char buf[32];
int main() {
    struct evt e;
    int f, m, n, i, x, y;
    NK->lire_arguments(buf, 32);
    for (i = 0; buf[i] == ' '; i++) ;
    m = buf[i];
    if (m) i++;
    while (buf[i] == ' ') i++;
    n = 0;
    while (buf[i] >= '0' && buf[i] <= '9') n = n * 10 + buf[i++] - '0';
    if (!m) { dit("RIEN", 0); return 0; }
    if (m == 'c') {
        dit("VERSION", NK->version());
        dit("ANNULE_RIEN", arr(0));
        dit("AUTRE4", arr(4));
        dit("AUTRE_M1", arr(-1));
        dit("AUTRE100", arr(100));
        dit("LAISSE_SANS_MARQUE", arr(3));
        dit("RETIENS", arr(2));
        dit("RETIENS2", arr(2));
        dit("LAISSE", arr(3));
        dit("ANNULE_RIEN2", arr(0));
        return 0;
    }
    if (m == 'u') { dit("ETEINT", arr(1)); return 0; }
    if (m == 'a') { dit("ANNULE", arr(0)); return 0; }
    if (m == 'k') { dit("RETIENS", arr(2)); dit("PARTI", 0); return 0; }
    if (m == 'z') { dit("RETIENS_SANS", arr(2)); ps("@ESSARR ATTEND z\n"); while (1) NK->evenement(-1, &e); }
    if (m == 'f') { dit("TUE", NK->terminer(n, 1)); return 0; }
    f = NK->fenetre("ESSARR", 150, 50);
    x = 760 + 200 * (n & 1);
    y = 420 + 100 * (n >> 1);
    NK->placer(f, x, y);
    NK->effacer(f, m == 'm' ? 0x07E0 : 0xF800);
    NK->montrer(f);
    if (m == 'm' || m == 'v' || m == 'g') dit("RETIENS", arr(2));
    dit("PLACE", NK->ma_place());
    ps("@ESSARR OUVERT "); pc(m); pc(' '); pn(n); pc('\n');
    while (1) {
        NK->evenement(f, &e);
        if (e.type == E_FERMER) {
            ps("@ESSARR FERMER "); pc(m); pc(' '); pn(n); pc('\n');
            if (m == 't') break;
            if (m == 'y') dit("RETIENS_ETAPE2", arr(2));
            if (m == 'g') break;
            if (m == 'x') {
                dit("ETAPE2_ETEINT", arr(1));
                dit("ETAPE2_ANNULE", arr(0));
                dit("ETAPE2_LANCER", NK->lancer("ESSARR.IRX"));
                break;
            }
        }
        if (e.type == E_TOUCHE && (m == 'm' || m == 'y')) {
            if (e.touche == 'o') break;
            if (e.touche == 'l') dit("LAISSE", arr(3));
            if (e.touche == 'a') dit("ANNULE", arr(0));
            if (e.touche == 'e') dit("ETEINT", arr(1));
        }
        if (e.type == E_TOUCHE && m == 'v' && e.touche == 'c') break;
    }
    if (m == 'v' || m == 'g') {             /* ferme sa fenêtre et continue, toujours marqué */
        NK->fermer_fenetre(f);
        ps("@ESSARR FERMEE "); pc(m); pc(' '); pn(n); pc('\n');
        while (1) NK->evenement(-1, &e);
    }
    ps("@ESSARR FIN "); pc(m); pc(' '); pn(n); pc('\n');
    return 0;
}
