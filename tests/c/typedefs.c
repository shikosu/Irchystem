/* typedef, enum, const, static, sizeof */
#include "libc.h"
typedef int entier;
typedef struct noeud { entier k; struct noeud *g, *d; } Noeud, *PNoeud;
typedef int (*fonction)(int);
enum couleur { ROUGE, VERT = 5, BLEU, NOIR = -1, GRIS };
const int limite = 12;
static int compteur;
static int suivant(void) { static int n = 100; compteur++; return n++; }
Noeud tas[10];
int nt;
PNoeud ajoute(PNoeud n, entier k) {
    if (!n) { n = tas + nt++; n->k = k; n->g = n->d = 0; }
    else if (k < n->k) n->g = ajoute(n->g, k);
    else n->d = ajoute(n->d, k);
    return n;
}
void affiche(PNoeud n) { if (n) { affiche(n->g); printf("%d ", n->k); affiche(n->d); } }
int main(void) {
    PNoeud r = 0;
    enum couleur c = BLEU;
    printf("%d %d %d %d %d\n", ROUGE, VERT, c, NOIR, GRIS);
    r = ajoute(r, 50); ajoute(r, 20); ajoute(r, 70); ajoute(r, 10); ajoute(r, 60); ajoute(r, limite);
    affiche(r);
    printf("%d\n", sizeof(Noeud));
    suivant(); suivant();
    printf("%d %d\n", suivant(), compteur);
    return 0;
}
