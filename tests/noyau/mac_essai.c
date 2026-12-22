/* mac_essai.c : le noyau compilé sur le Mac (clang, sans IM1 : os/mac.h), piloté par des ordres lus sur l'entrée
   standard ; les commandes de la carte vont dans le journal (argv[1]) que mac_essai.py rejoue dans gfx_model.

   Ordres (un par ligne) :
     N place l h titre       nouvelle fenêtre (comme fenetre()) ; écrit « f <numéro> <adresse de la surface> <largeur> »
     R f x y l h c           rectangle dans la zone utile de f (comme rect()), puis montrer
     T f x y encre papier t  texte(f, x, y, t, encre, papier), puis montrer (couleurs en hexadécimal ; '_' = espace) ;
                             le journal l'entoure de deux lignes « T » et « t »
     X f                     ferme la fenêtre f (comme fermer_fenetre())
     D f x y                 placer(f, x, y)
     S dx dy b ap            un relevé de la souris (souris_releve)
     K code                  une touche (KBD_DATA)
     C                       compose (une image)
     E f type x y b          poste un événement (b : boutons)
     G place f               le plus ancien événement de la place (f = -1 : toutes ses fenêtres) : « e <f> <type> <x> <y> <b> » ou « e -1 »
     Q                       état : « q active nordre ordre... px py »
   « mac_essai JOURNAL v2 » : comme sur une carte v2 (carte() bit 1, rapport 05 §10.1) : texte par SET_TEXT et GLYPH. */
#include "../../os/noyau.c"

int main(int argc, char **argv) {
    char l[256], t[64];
    int a, b, c, d, e, f, g, k;
    gjournal = fopen(argv[1], "w");
    if (argc > 2 && !strcmp(argv[2], "v2")) gcarte = 2;     /* carte v2 (rapport 05 §10.1) : texte par SET_TEXT et GLYPH */
    gdebut();
    px = ECRAN_L / 2; py = ECRAN_H / 2;
    abime(0, 0, ECRAN_L, ECRAN_H);
    mnb = 1;
    mtextes[0] = "Quitter Irchystem";
    while (fgets(l, sizeof l, stdin)) {
        switch (l[0]) {
        case 'N':
            t[0] = 0;
            sscanf(l + 1, "%d %d %d %63s", &a, &b, &c, t);
            courante = a;
            f = n_fenetre(t, b, c);
            courante = -1;
            if (f < 0) printf("f -1 0 0\n");
            else printf("f %d %u %d\n", f, fens[f].s.h << 16 | fens[f].s.l, fens[f].s.large);
            break;
        case 'R':
            sscanf(l + 1, "%d %d %d %d %d %d", &f, &a, &b, &c, &d, &e);
            courante = fens[f].place;
            n_rect(f, a, b, c, d, e);
            n_montrer(f);
            courante = -1;
            break;
        case 'T':
            t[0] = 0;
            sscanf(l + 1, "%d %d %d %x %x %63s", &f, &a, &b, &c, &d, t);
            for (k = 0; t[k]; k++) if (t[k] == '_') t[k] = ' ';
            courante = fens[f].place;
            fprintf(gjournal, "T\n");                      /* les mots du texte seul, comptés par l'essai */
            n_texte(f, a, b, t, c, d);
            fprintf(gjournal, "t\n");
            n_montrer(f);
            courante = -1;
            break;
        case 'X':
            sscanf(l + 1, "%d", &f);
            courante = fens[f].place;
            n_fermer_fenetre(f);
            courante = -1;
            break;
        case 'D':
            sscanf(l + 1, "%d %d %d", &f, &a, &b);
            courante = fens[f].place;
            n_placer(f, a, b);
            courante = -1;
            break;
        case 'S':
            sscanf(l + 1, "%d %d %d %d", &a, &b, &c, &d);
            souris_releve(a, b, c, d);
            break;
        case 'K':
            sscanf(l + 1, "%x", &a);
            touche_lue(a);
            break;
        case 'C':
            compose();
            fprintf(gjournal, "C\n");
            fflush(gjournal);
            break;
        case 'E':
            d = 0;
            sscanf(l + 1, "%d %d %d %d %d", &f, &a, &b, &c, &d);
            poste(f, a, b, c, d, 0, 0);
            break;
        case 'G':
            sscanf(l + 1, "%d %d", &a, &f);
            k = cherche(a, f);
            if (k < 0) printf("e -1\n");
            else {
                struct evt *v = fens[k].ev;
                printf("e %d %d %d %d %d\n", k, v->type, v->x, v->y, v->boutons);
                retire(fens + k, 0);
            }
            break;
        case 'Q':
            printf("q %d %d", active, nordre);
            for (g = 0; g < nordre; g++) printf(" %d", ordre[g]);
            printf(" %d %d\n", px, py);
            break;
        }
        fflush(stdout);
    }
    fclose(gjournal);
    return 0;
}
