/* bureaux.c : la fenêtre « Bureaux » d'Irchystem (rapport 06 §6), comme bureaux() de maquettes/bureau.py : les quatre
   bureaux en 2 x 2 carrés (0 en haut à gauche, 1 en haut à droite, 2 en bas à gauche, 3 en bas à droite), le bureau
   affiché en GRIS, les autres en SOMBRE, et les fenêtres de chacun en petits rectangles blancs bordés de noir, du fond
   vers l'avant. Elle se met elle-même sur tous les bureaux (envoyer(f, -1)) : on peut toujours revenir.
   Clic dans un carré : aller_bureau() ; glisser un petit rectangle dans un autre carré : envoyer().
   Redessinée toutes les 30 images, et tout de suite après un clic ou un glisser. */
#include "irx.h"

enum { L = 200, H = 118, QX = L / 2, QY = H / 2, NF = 20 };

int f;
int t[6 * NF];
int rx[NF], ry[NF], rl[NF], rh[NF], rf[NF], rb[NF], nr;   /* les petits rectangles, dans l'ordre du dessin */

void dessine(void) {
    int n, k, i, a, b, c, d, *w;
    n = fenetres(t, NF);
    rect(f, 0, 0, L, H, SOMBRE);
    k = bureau();
    rect(f, k % 2 * QX, k / 2 * QY, QX, QY, GRIS);
    nr = 0;
    for (k = 0; k < 4; k++)
        for (i = 0; i < n; i++) {
            w = t + 6 * i;
            if (w[5] != k) continue;
            a = (w[1] * 5 >> 6) + k % 2 * QX;               /* x w / (2 W) = 5 x / 64, arrondi vers le bas */
            b = (unsigned)w[2] * 59 / 720 + k / 2 * QY;     /* y h / (2 H) = 59 y / 720 */
            c = w[3] * 5 >> 6;
            d = (unsigned)w[4] * 59 / 720;
            if (c < 3) c = 3;
            if (d < 3) d = 3;
            rect(f, a, b, c, d, NOIR);
            rect(f, a + 1, b + 1, c - 2, d - 2, BLANC);
            rx[nr] = a; ry[nr] = b; rl[nr] = c; rh[nr] = d; rf[nr] = w[0]; rb[nr] = k;
            nr++;
        }
    rect(f, QX, 0, 1, H, NOIR);
    rect(f, 0, QY, L, 1, NOIR);
    montrer(f);
}

int main(void) {
    struct evt e;
    int n, i, q, pris, appui;
    f = fenetre("Bureaux", L, H);
    if (f < 0) return 1;
    envoyer(f, -1);
    images(f, 1);
    dessine();
    n = 0;
    appui = 0;
    pris = -1;
    while (evenement(f, &e) != FERMER) {
        if (e.type == IMAGE) {
            if (++n >= 30) { n = 0; dessine(); }
        } else if (e.type == APPUI && !appui) {
            appui = 1;
            pris = -1;             /* le petit rectangle le plus en avant sous le pointeur */
            for (i = nr - 1; i >= 0 && pris < 0; i--)
                if (e.x >= rx[i] && e.x < rx[i] + rl[i] && e.y >= ry[i] && e.y < ry[i] + rh[i]) pris = i;
        } else if (e.type == LACHE && appui) {
            appui = 0;
            if (e.x < 0 || e.y < 0 || e.x >= L || e.y >= H) continue;
            q = (e.x >= QX) + 2 * (e.y >= QY);
            if (pris >= 0 && q != rb[pris]) envoyer(rf[pris], q);
            else aller_bureau(q);
            dessine();
            n = 0;
        }
    }
    return 0;
}
