/* mac_test.c : le test de trois_d sur le Mac (clang) : écrit toutes les valeurs, le banc Python (test_mac.py) les compare au calcul exact du contrat 07 v0.2.
   mulh() est l'instruction MULH de l'IM-1 (rapport 02) : ici on la redéfinit pour des int de 32 bits.
   Les quatre fonctions du noyau que trois_d.c appelle (sommets, matrice, sommet, lignes : rapport 07 §1.4) sont fournies ici : elles écrivent ce qu'elles reçoivent. */
#include <stdio.h>
#define MAC_TEST 1
#define mulh(a, b) ((int)(((int)(a) * (int)(b)) >> 16))
#include "trois_d.h"

void sommets(int f, int vx, int vy, int focale) { printf("V %d %d %d %d\n", f, vx, vy, focale); }
void matrice(int *m9, int *t3) { int i; printf("M"); for (i = 0; i < 9; i++) printf(" %d", m9[i]); for (i = 0; i < 3; i++) printf(" %d", t3[i]); printf("\n"); }
void sommet(int i, int x, int y, int z, int c) { printf("P %d %d %d %d %d\n", i, x, y, z, c); }
void lignes(int i0, int i1, int i2) { printf("L %d %d %d\n", i0, i1, i2); }

int cube_s[24] = {-100,-100,-100, 100,-100,-100, 100,100,-100, -100,100,-100, -100,-100,100, 100,-100,100, 100,100,100, -100,100,100};
int cube_a[24] = {0,1, 1,2, 2,3, 3,0, 4,5, 5,6, 6,7, 7,4, 0,4, 1,5, 2,6, 3,7};
int chaine_s[12] = {0,0,0, 10,0,0, 10,10,0, 0,10,0};
int chaine_a[10] = {0,1, 1,2, 2,3, 0,2, 3,1};      /* (0,1)(1,2) -> LINE_V(0,1,2) ; (2,3)(0,2) ne se touchent pas : LINE_V(2,3,3) puis (0,2)(3,1) : LINE_V(0,2,2), LINE_V(3,1,1) */
int gros_s[900];

int main(void) {
    int a, i, m[9], p[9], q[9], r[9], t, ret;
    struct camera cam;
    struct objet cube = { 8, cube_s, 12, cube_a, 65535 };
    struct objet chaine = { 4, chaine_s, 5, chaine_a, 1234 };
    struct objet gros = { 300, gros_s, 0, cube_a, 7 };
    int tri[][3] = {{0,0,0},{64,0,0},{0,64,0},{0,0,64},{32,0,0},{0,32,0},{0,0,32},{10,20,30},{37,200,91},{255,1,128},{128,128,128},{-20,15,7},{300,-77,513},{1,2,3},{200,100,50}};
    int nt = sizeof(tri) / sizeof(tri[0]);
    int cams[][5] = {{0,0,-600,0,0},{200,100,-700,10,5},{-300,50,-500,250,3},{0,-200,-900,0,8},{100,0,-600,20,250},{-50,40,300,128,-20}};
    for (a = -300; a < 600; a++) printf("S %d %d %d\n", a, sinus(a), cosinus(a));
    for (i = 0; i < nt; i++) {
        tourner(m, tri[i][0], tri[i][1], tri[i][2]);
        printf("T %d %d %d", tri[i][0], tri[i][1], tri[i][2]);
        for (a = 0; a < 9; a++) printf(" %d", m[a]);
        printf("\n");
    }
    for (i = 0; i + 1 < nt; i++) {
        tourner(p, tri[i][0], tri[i][1], tri[i][2]);
        tourner(q, tri[i + 1][0], tri[i + 1][1], tri[i + 1][2]);
        composer(r, p, q);
        printf("C %d %d", i, i + 1);
        for (a = 0; a < 9; a++) printf(" %d", r[a]);
        printf("\n");
        for (a = 0; a < 9; a++) m[a] = p[a];
        composer(m, m, q);                       /* m9 = a9 : le résultat dans la source (permis, §1) */
        printf("CA %d %d", i, i + 1);
        for (a = 0; a < 9; a++) printf(" %d", m[a]);
        printf("\n");
        for (a = 0; a < 9; a++) m[a] = q[a];
        composer(m, p, m);                       /* m9 = b9 */
        printf("CB %d %d", i, i + 1);
        for (a = 0; a < 9; a++) printf(" %d", m[a]);
        printf("\n");
    }
    for (a = 0; a < 6; a++) {                    /* dessiner : le cube sous 8 angles en tout, avec 6 caméras ; D k angles ... puis les commandes reçues puis R retour */
        cam.x = cams[a][0]; cam.y = cams[a][1]; cam.z = cams[a][2]; cam.cap = cams[a][3]; cam.site = cams[a][4]; cam.focale = 400; cam.cx = 150 + a; cam.cy = 140 + a;
        i = a + 2;
        tourner(m, tri[i][0], tri[i][1], tri[i][2]);
        printf("D %d %d %d %d %d %d %d %d %d %d\n", a, tri[i][0], tri[i][1], tri[i][2], 10 * a, 20 - a, 30, cam.cap, cam.site, cam.focale);
        voir(3 + a, &cam);
        ret = dessiner(3 + a, &cube, m, 10 * a, 20 - a, 30, &cam);
        printf("R %d\n", ret);
    }
    cam.x = 0; cam.y = 0; cam.z = -600; cam.cap = 0; cam.site = 0; cam.focale = 400; cam.cx = 150; cam.cy = 150;
    tourner(m, 0, 0, 0);
    printf("D 10 0 0 0 0 0 0 0 0 400\n");
    ret = dessiner(1, &chaine, m, 0, 0, 0, &cam);
    printf("R %d\n", ret);
    printf("D 11 0 0 0 0 0 0 0 0 400\n");
    ret = dessiner(1, &gros, m, 0, 0, 0, &cam);          /* 300 sommets : −1 */
    printf("R %d\n", ret);
    return 0;
}
