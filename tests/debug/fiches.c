/* fiches.c : un petit fichier d'élèves, avec une erreur : cherche() ne s'arrête pas à la fin de la liste (essai du débogueur) */
#include "irx.h"
struct note { int matiere, valeur; };
struct eleve { char nom[12]; int age; struct note n[3]; struct eleve *suivant; };
struct eleve classe[4], *premier;
unsigned total;
char *noms[] = { "Ada", "Blaise", "Emmy", "Alan" };

int moyenne(struct eleve *e) {
    int i, s;
    s = 0;
    for (i = 0; i < 3; i++) s += e->n[i].valeur;
    return s / 3;
}

void remplit(void) {
    int i, k;
    struct eleve *e;
    for (i = 0; i < 4; i++) {
        e = classe + i;
        strcpy(e->nom, noms[i]);
        e->age = 18 + i;
        for (k = 0; k < 3; k++) {
            e->n[k].matiere = k;
            e->n[k].valeur = (i * 7 + k * 5) % 21;
        }
        e->suivant = premier;
        premier = e;
    }
}

int cherche(char *nom) {
    struct eleve *e;
    static int appels;
    char c = nom[0];
    appels++;
    for (e = premier; strcmp(e->nom, nom); e = e->suivant) total += c;
    return e->age;
}

int main(void) {
    int m, i;
    remplit();
    for (i = 0; i < 4; i++) {
        m = moyenne(classe + i);
        printf("%s : %d\n", classe[i].nom, m);
    }
    printf("Ada a %d ans\n", cherche("Ada"));
    printf("Zoe a %d ans\n", cherche("Zoe"));
    return 0;
}
