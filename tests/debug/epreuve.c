/* epreuve.c : un programme qui se sert du noyau de toutes les façons (rapport 38 §1). Ce qu'il voit va dans res[] : sous le débogueur, ce
   doit être ce qu'il voit sans lui. Ses deux fenêtres, ses fichiers, ses banques, son enfant, le presse-papiers, et la main rendue mille
   fois à d'autres programmes pendant que sa pile et ses variables doivent rester intactes. */
#include "irx.h"
#include "plus.h"
#include "banques.h"
int res[64], nr;
int bloc[300], relu[300];
char texte_lu[80];
struct evt e;

void note(int v) { if (nr < 64) res[nr++] = v; }

int profond(int n, int f) {        /* la main rendue au fond d'une récursion */
    int t[4], i;
    for (i = 0; i < 4; i++) t[i] = n * 10 + i;
    if (!n) { montrer(f); images(f, 1); while (evenement(f, &e) != IMAGE) ; images(f, 0); }
    else profond(n - 1, f);
    for (i = 0; i < 4; i++) if (t[i] != n * 10 + i) return -1;
    return n;
}

int main(void) {
    int f, g, i, n, s, t, c, p, code;
    char a[40];
    n = lire_arguments(a, 40);
    note(n); for (i = 0; i < n; i++) note(a[i]);
    f = fenetre("Une", 200, 80);
    g = fenetre("Deux", 120, 60);
    note(f >= 0 && g >= 0 && f != g);
    texte(f, 4, 4, "bonjour", NOIR, BLANC);
    rect(g, 10, 10, 30, 20, BLEU);
    montrer(f); montrer(g);
    /* les événements de l'une, pendant que l'autre en reçoit aussi */
    images(f, 1); images(g, 1);
    for (i = s = 0; i < 300; i++) { t = evenement(f, &e); if (t == IMAGE) s++; if (e.f != f) note(-1); }
    images(f, 0);
    note(s > 250);
    for (i = s = 0; i < 50; i++) { t = evenement(-1, &e); if (e.f == g && t == IMAGE) s++; }
    images(g, 0);
    note(s > 40);
    note(evenement(19, &e)); note(e.f);            /* une fenêtre qui n'est pas à lui : FERMER */
    for (i = 0; i < 200; i++) if (profond(8, f) != 8) note(-2);
    /* ses banques */
    for (i = 0; i < 300; i++) bloc[i] = i * 7;
    for (i = 0; i < 4; i++) { bloc[0] = i; ecrire_banque(banque(i), 100 * i, bloc, 300); }
    for (i = s = 0; i < 4; i++) { lire_banque(banque(i), 100 * i, relu, 300); s += relu[0]; for (c = 1; c < 300; c++) s += relu[c] == c * 7; }
    note(s); note(banque(1) - banque(0)); note(banque(-1)); note(banque(14));
    /* un fichier */
    note(creer("EPR.TXT"));
    for (i = 0; i < 1000; i++) ecrire('A' + i % 26);
    note(fermer());
    note(ouvrir("EPR.TXT"));
    for (n = s = 0; (c = lire()) >= 0; n++) s = s * 31 + c;
    note(n); note(s);
    note(supprimer("EPR.TXT"));
    /* le presse-papiers, l'heure, la place */
    presse(PRESSE_VIDE, 0, 0, 0);
    note(presse(PRESSE_AJOUTE, 0, (int *)"copie", 5));
    note(presse(PRESSE_LIT, 1, (int *)texte_lu, 80)); note(texte_lu[0]); note(texte_lu[3]);
    t = ms();
    for (i = 0; i < 20; i++) { images(f, 1); evenement(f, &e); }
    images(f, 0);
    note((unsigned)(ms() - t) > 100 && (unsigned)(ms() - t) < 2000);
    /* un enfant attaché, qui écrit et lit */
    p = lancer_avec("ENFANT.IRX", "7", 1);
    note(p >= 0);
    vers_enfant(p, "abc", 3);
    vers_enfant(p, "", -1);
    images(f, 1);
    for (n = 0; !fin_enfant(p, &code); ) {
        evenement(f, &e);
        c = lire_enfant(p, texte_lu + n, 80 - n);
        if (c > 0) n += c;
    }
    images(f, 0);
    texte_lu[n] = 0;
    note(n); for (i = s = 0; i < n; i++) s = s * 31 + texte_lu[i]; note(s); note(code);
    printf("sortie %d\n", n);
    fermer_fenetre(g);
    texte(f, 4, 24, "fini", NOIR, BLANC);
    montrer(f);
    note(12345);
    while (evenement(f, &e) != FERMER) ;
    return 3;
}
