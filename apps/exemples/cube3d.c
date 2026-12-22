/* cube3d.c : un cube en fil de fer qui tourne (rapport 07, lib/trois_d.h).
   La carte graphique fait la rotation, la perspective et les lignes ; le programme ne fait que la liste des sommets et des arêtes. */
#include "irx.h"
#include "trois_d.h"

/* 8 sommets (x, y, z) : un cube de 200 de côté centré sur l'origine */
int cube_s[24] = { -100,-100,-100,  100,-100,-100,  100,100,-100,  -100,100,-100,
                   -100,-100, 100,  100,-100, 100,  100,100, 100,  -100,100, 100 };
/* 12 arêtes, deux numéros de sommets chacune, rangées en chemins (a-b, b-c, c-d...) : deux arêtes par commande de la carte */
int cube_a[24] = { 0,1, 1,2, 2,3, 3,0,   4,5, 5,6, 6,7, 7,4,   0,4, 1,5, 2,6, 3,7 };
struct objet cube = { 8, cube_s, 12, cube_a, BLANC };

int main(void) {
    struct evt e;
    struct camera cam;
    int m[9];
    int f, a;
    f = fenetre("Cube", 300, 300);
    if (f < 0) return 1;
    images(f, 1);
    cam.x = 0; cam.y = 0; cam.z = -600;     /* la caméra recule de 600 et regarde droit devant (vers +z) */
    cam.cap = 0; cam.site = 0;
    cam.focale = 400;                       /* en pixels */
    cam.cx = 150; cam.cy = 150;             /* le centre de l'image : le milieu de la zone */
    a = 0;
    for (;;) {
        if (evenement(f, &e) == FERMER) break;
        if (e.type != IMAGE) continue;
        a++;                                /* 256 pas = un tour */
        effacer(f, NOIR);
        voir(f, &cam);                      /* à refaire à chaque image : un autre programme a pu changer la vue */
        tourner(m, a, 2 * a, 0);            /* tourne de a pas autour de x, de 2a pas autour de y */
        dessiner(f, &cube, m, 0, 0, 0, &cam);
        montrer(f);
    }
    fermer_fenetre(f);
    return 0;
}
