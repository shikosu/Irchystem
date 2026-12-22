#!/usr/bin/env python3
"""progs3d.py : le programme d'essai du banc 3D (rapport 07) : M3D.IRX. Il appelle trois_d.h (la vraie, lib/, ou ma fausse, tests/3d/faux/) sur ordre reçu
par l'UART, une commande par ligne, et écrit ses résultats « @M3D ... » :
  S             sinus et cosinus de 0 à 255          -> @M3D S a s c
  T ax ay az    tourner                              -> @M3D T ax ay az m0..m8
  C a1 a2 a3 b1 b2 b3   composer(tourner(a), tourner(b))  -> @M3D C m0..m8
  D k           dessine le cube vu sous l'angle k (0 à 7), caméra immobile en (0, 0, -600), focale 400   (la fenêtre est 300 x 300)
  E k           comme D, mais caméra déplacée et tournée (k de 0 à 3)
  G             dessine une grille de 16 x 16 = 256 sommets (le maximum)      -> @M3D G arêtes retour
  H             une grille de 20 x 16 = 320 sommets (> 256 : dessiner() doit rendre -1) -> @M3D G arêtes retour
  V             version() -> @M3D V n (rapport 05 : 0x0701 avec tenue et souris)
  U code        tenue(code) -> @M3D U code 0|1
  P             souris(f, &x, &y) -> @M3D P boutons x y
  Q             quitter(0)
Chaque commande finie écrit @M3D OK. Le programme n'utilise le noyau que par la table en 0x1040 (ses indices du rapport 05 §6), sans irx.h."""
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
IRCH = os.path.normpath(os.path.join(ICI, '..', '..'))
OS = os.path.join(ICI, '..', 'os')
GEN = os.path.join(ICI, 'gen')
CC = os.path.join(IRCH, 'build', 'cc.mac')
AS = os.path.join(IRCH, 'build', 'as.mac')

VUES = [(0, 0, 0), (16, 0, 0), (0, 16, 0), (0, 0, 16), (20, 30, 10), (64, 32, 0), (100, 200, 30), (255, 17, 128)]
CAMS = [(200, 100, -700, -11, -6), (-300, 50, -500, 22, -3), (0, -200, -900, 0, 9), (100, 0, -600, -7, 0), (-50, 40, 700, 125, -3)]     # x, y, z, cap, site : toutes regardent le cube (en (0, 0, 0))
FOCALE = 400
CAM0 = (0, 0, -600)
LARGE = 300

M3D = r'''#include "trois_d.h"
#define K ((int (**)())0x1040)
#define UST (*(unsigned *)0xF040)
#define UDA (*(unsigned *)0xF041)
void u_c(int c) { while (!(UST & 2)) ; UDA = c; }
void u_s(char *s) { while (*s) u_c(*s++); }
void u_n(int n) { char b[8]; int i = 0; if (n < 0) { u_c('-'); n = 0 - n; } if (n == 0) { u_c('0'); return; } while (n) { b[i++] = '0' + n % 10; n = n / 10; } while (i) u_c(b[--i]); }
int cube_s[24] = {-100,-100,-100, 100,-100,-100, 100,100,-100, -100,100,-100, -100,-100,100, 100,-100,100, 100,100,100, -100,100,100};
int cube_a[24] = {0,1, 1,2, 2,3, 3,0, 4,5, 5,6, 6,7, 7,4, 0,4, 1,5, 2,6, 3,7};
struct objet cube = { 8, cube_s, 12, cube_a, 0xFFFF };
int gs[1000]; int ga[1300]; struct objet grille;
int vues[24] = {@VUES@};
int cams[25] = {@CAMS@};
char ligne[100]; int nl; int f;
void u_m(int *m) { int i; for (i = 0; i < 9; i++) { u_c(' '); u_n(m[i]); } u_c(10); }
int ent(char **p) { int v = 0, neg = 0; while (**p == 32) (*p)++; if (**p == 45) { neg = 1; (*p)++; } while (**p >= 48 && **p <= 57) { v = v * 10 + (**p - 48); (*p)++; } return neg ? 0 - v : v; }
void fond() { K[8](f, 0); }
void dessine(int k, int e) {
    struct camera cam; int m[9]; int *v;
    cam.cx = @CX@; cam.cy = @CX@;
    if (e) { cam.x = cams[5 * k]; cam.y = cams[5 * k + 1]; cam.z = cams[5 * k + 2]; cam.cap = cams[5 * k + 3]; cam.site = cams[5 * k + 4]; k = 0; }
    else { cam.x = 0; cam.y = 0; cam.z = 0 - 600; cam.cap = 0; cam.site = 0; }
    cam.focale = @FOCALE@;
    v = vues + 3 * k;
    fond();
    voir(f, &cam);
    tourner(m, v[0], v[1], v[2]);
    dessiner(f, &cube, m, 0, 0, 0, &cam);
    K[7](f);
}
void grand(int nv) {
    struct camera cam; int m[9]; int i, j, n, r, cote;
    cote = nv > 256 ? 20 : 16;
    for (j = 0; j < 16; j++) for (i = 0; i < cote; i++) { gs[3 * (j * cote + i)] = (i - cote / 2) * 15; gs[3 * (j * cote + i) + 1] = 0; gs[3 * (j * cote + i) + 2] = (j - 8) * 15; }
    n = 0;
    for (j = 0; j < 16; j++) for (i = 0; i < cote - 1; i++) { ga[2 * n] = j * cote + i; ga[2 * n + 1] = j * cote + i + 1; n++; }
    for (i = 0; i < cote; i++) for (j = 0; j < 15; j++) { ga[2 * n] = j * cote + i; ga[2 * n + 1] = (j + 1) * cote + i; n++; }
    grille.n = nv > 256 ? 320 : 256; grille.xyz = gs; grille.na = n; grille.aretes = ga; grille.couleur = 0xFFE0;
    cam.cx = @CX@; cam.cy = @CX@;
    cam.x = 0; cam.y = 0; cam.z = 0 - 500; cam.cap = 0; cam.site = 0; cam.focale = @FOCALE@;
    fond();
    voir(f, &cam);
    tourner(m, 20, 10, 0);
    r = dessiner(f, &grille, m, 0, 0, 0, &cam);
    K[7](f);
    u_s("@M3D G "); u_n(n); u_c(' '); u_n(r); u_c(10);
}
void commande() {
    char *p = ligne + 1; int k = ligne[0]; int a, b, c, i, m[9], m2[9], m3[9];
    if (k == 83) { for (i = 0; i < 256; i++) { u_s("@M3D S "); u_n(i); u_c(' '); u_n(sinus(i)); u_c(' '); u_n(cosinus(i)); u_c(10); } }
    else if (k == 84) { a = ent(&p); b = ent(&p); c = ent(&p); tourner(m, a, b, c); u_s("@M3D T "); u_n(a); u_c(' '); u_n(b); u_c(' '); u_n(c); u_m(m); }
    else if (k == 67) { a = ent(&p); b = ent(&p); c = ent(&p); tourner(m, a, b, c); a = ent(&p); b = ent(&p); c = ent(&p); tourner(m2, a, b, c); composer(m3, m, m2); u_s("@M3D C"); u_m(m3); }
    else if (k == 68) { dessine(ent(&p), 0); }
    else if (k == 69) { dessine(ent(&p), 1); }
    else if (k == 71) { grand(256); }
    else if (k == 72) { grand(300); }
    else if (k == 86) { u_s("@M3D V "); u_n(K[0]()); u_c(10); }
    else if (k == 85) { a = ent(&p); u_s("@M3D U "); u_n(a); u_c(' '); u_n(K[34](a)); u_c(10); }
    else if (k == 80) { a = 0 - 999; b = 0 - 999; c = K[35](f, &a, &b); u_s("@M3D P "); u_n(c); u_c(' '); u_n(a); u_c(' '); u_n(b); u_c(10); }
    else if (k == 81) { K[17](0); }
    u_s("@M3D OK\n");
}
int main() {
    int e[7], c;
    f = K[1]("M3D", @LARGE@, @LARGE@);
    u_s("@M3D OUVERT "); u_n(f); u_c(10);
    K[8](f, 0); K[7](f); K[6](f, 1);
    nl = 0;
    while (1) {
        K[5](-1, e);
        if (e[0] == 1) return 0;
        while (UST & 1) { c = UDA; if (c == 10 || c == 13) { if (nl) { ligne[nl] = 0; commande(); nl = 0; } } else if (nl < 98) ligne[nl++] = c; }
    }
}
'''


def source(faux):
    s = M3D
    s = s.replace('@CX@', str(LARGE // 2))
    s = s.replace('@VUES@', ','.join(str(x) for v in VUES for x in v))
    s = s.replace('@CAMS@', ','.join(str(x) for c in CAMS for x in c))
    s = s.replace('@FOCALE@', str(FOCALE)).replace('@LARGE@', str(LARGE))
    return s


def compiler(faux=False, nom='M3D'):
    """cc puis as, avec MON départ (tests/os/irx_depart.s) ; -I lib (la vraie trois_d.h) ou -I tests/3d/faux. Rend le chemin de gen/M3D.IRX."""
    os.makedirs(GEN, exist_ok=True)
    c = os.path.join(GEN, nom + '.c')
    open(c, 'w').write(source(faux))
    inc = [os.path.join(ICI, 'faux')] if faux else []
    cmd = [CC, '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(OS, 'irx_depart.s')] + sum([['-I', d] for d in inc + [os.path.join(IRCH, 'lib'), OS]], []) + [c]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=IRCH)
    if r.returncode or 'rreur' in r.stdout + r.stderr:
        raise RuntimeError('cc %s : %s%s' % (nom, r.stdout[-800:], r.stderr[-800:]))
    r = subprocess.run([AS, os.path.join(GEN, nom + '.s'), os.path.join(GEN, nom + '.IRX')], capture_output=True, text=True, cwd=IRCH)
    if r.returncode or 'rreur' in r.stdout + r.stderr:
        raise RuntimeError('as %s : %s%s' % (nom, r.stdout[-800:], r.stderr[-800:]))
    return os.path.join(GEN, nom + '.IRX')


if __name__ == '__main__':
    faux = '--faux' in sys.argv
    p = compiler(faux)
    print(p, os.path.getsize(p) // 2, 'mots')
