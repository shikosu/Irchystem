#!/usr/bin/env python3
"""fauxlune.py : une FAUSSE Lune (LUNE.IRX) écrite par moi d'après le rapport 07 §2 et lune() de bureau.py, pour essayer les scénarios Lune du banc sur le vrai noyau :
tableau de bord de la maquette (carburant, altitude, vitesse, score), « Un bouton de la souris pour commencer », poussée par le bouton gauche ou ↑, chute libre d'environ
30 s, « Écrasé », atterrissage si vitesse < 2. Ni sol ni module (le banc ne les juge que par des comptes de pixels, voir lune.stats_haut)."""
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import progs3d as P3   # noqa: E402

FAUXLUNE_C = r'''#define K ((int (**)())0x1040)
#define GRIS 0xCE79
int f, etat, altq, acc, vq, fuel, score, pouss, bouton, tkey, img, jeu, versus, cx, cy, gain;
int xq, vxq, accx, angle, gauche, droite, lastms, tacc;
char tb[24], msg[24];
void num(char *d, int n, int signe, int larg) { int i; if (signe) { d[0] = n < 0 ? 45 : 43; if (n < 0) n = 0 - n; d++; } for (i = larg - 1; i >= 0; i--) { d[i] = 48 + n % 10; n = n / 10; } d[larg] = 0; }
void nn(char *d, int n) { int i = 0, j; char t[8]; if (n == 0) { d[0] = 48; d[1] = 0; return; } while (n) { t[i++] = 48 + n % 10; n = n / 10; } for (j = 0; j < i; j++) d[j] = t[i - 1 - j]; d[i] = 0; }
void texte(int x, int y, char *s, int enc, int pap) { K[11](f, x, y, s, enc, pap); }
void tableau() {
    int w = 700, hv = 284, n, v;
    K[9](f, 0, hv, w, 72, GRIS); K[9](f, 0, hv, w, 1, 0xFFFF);
    texte(14, hv + 8, "Carburant", 0, GRIS);
    K[9](f, 14, hv + 30, 160, 16, 0); n = (fuel / 8) * 158 / 125; if (n > 0) K[9](f, 15, hv + 31, n, 14, 0xFFFF);
    texte(w / 2 - 30, hv + 8, "Altitude  ", 0, GRIS);
    num(tb, altq / 32, 0, 4); texte(w / 2 - 30 + 80, hv + 8, tb, 0, GRIS);
    texte(w / 2 - 30, hv + 30, "Vitesse  ", 0, GRIS);
    v = vq / 1024; if (vq > 0 && v == 0) v = 0; num(tb, 0 - v, 1, 4); if (vq > 0 && v == 0) tb[0] = 45; texte(w / 2 - 30 + 72, hv + 30, tb, 0, GRIS);
    texte(w - 110, hv + 8, "Score  ", 0, GRIS);
    nn(tb, score); texte(w - 110 + 56, hv + 8, tb, 0, GRIS);
}
void ecran() {
    K[9](f, 0, 0, 700, 284, 0);
    if (etat == 0) texte(202, 46, "Un bouton de la souris pour commencer", 0xFFFF, 0);
    if (etat == 2) texte(326, 46, "\xC9" "cras\xE9", 0xFFFF, 0);
    if (etat == 3) { num(tb, gain, 0, 3); msg[0] = 80; msg[1] = 111; msg[2] = 115; msg[3] = 0xE9; msg[4] = 32; msg[5] = 33; msg[6] = 32; msg[7] = 43; msg[8] = tb[0]; msg[9] = tb[1]; msg[10] = tb[2]; msg[11] = 0; texte(306, 46, msg, 0xFFFF, 0); }
    { int yc = 12 + ((690 - altq / 32) * 37) / 100, xc = 350 + xq / 64; K[10](f, xc - 12, yc, xc, yc - 12, 0xFFFF); K[10](f, xc, yc - 12, xc + 12, yc, 0xFFFF); K[10](f, xc + 12, yc, xc, yc + 12, 0xFFFF); K[10](f, xc, yc + 12, xc - 12, yc, 0xFFFF); }
    tableau();
    K[7](f);
}
void nouvelle() { altq = 12800; acc = 0; vq = 0; fuel = 1000; xq = 0; vxq = 0; accx = 0; angle = 0; }
void pas() {
    int d;
    if (etat != 1) return;
    if (gauche && angle > 0 - 32) angle = angle - 8;
    if (droite && angle < 32) angle = angle + 8;
    vq = vq + 30;
    if (pouss && fuel > 0) { vq = vq - 75; fuel = fuel - 1; vxq = vxq + (angle * 5) / 3; }
    acc = acc + vq; d = acc / 960; acc = acc - d * 960; altq = altq - d;
    accx = accx + vxq; d = accx / 480; accx = accx - d * 480; xq = xq + d;
    if (xq > 330 * 64) { xq = 330 * 64; vxq = 0; }
    if (xq < 0 - 330 * 64) { xq = 0 - 330 * 64; vxq = 0; }
    if (altq > 690 * 32) { altq = 690 * 32; if (vq < 0) vq = 0; }
    if (altq <= 0) {
        altq = 0;
        if (vq < 2048 && jeu == 0) { gain = 100 + fuel / 10; score = score + gain; etat = 3; }
        else { etat = 2; }
    }
}
int main() {
    int e[7], x, y, b;
    f = K[1]("Lune", 700, 356);
    versus = K[0]();
    etat = 0; score = 0; jeu = 0; nouvelle(); pouss = 0; bouton = 0; tkey = 0; img = 0; gauche = 0; droite = 0; lastms = K[15](); tacc = 0;
    ecran(); K[6](f, 1);
    while (1) {
        K[5](-1, e);
        if (e[0] == 1) return 0;
        if (e[0] == 4) bouton = 1;
        if (e[0] == 5) bouton = 0;
        if (e[0] == 6 && e[5] == 0x152) tkey = 8;
        if (e[0] == 2) {
            img++;
            if (versus >= 0x0701) { b = K[35](f, &x, &y); pouss = ((b & 1) || K[34](0x152) || K[34](0x12C)) ? 1 : 0; gauche = K[34](0x150); droite = K[34](0x14F); }
            else { pouss = (bouton || tkey > 0) ? 1 : 0; if (tkey > 0) tkey--; }
            if ((etat == 0 || etat == 2 || etat == 3) && (bouton || (versus >= 0x0701 && (K[34](0x12C) || K[34](0x128))))) {
                if (etat != 0 && !pouss) { }
                if (etat == 2) score = 0;
                if (etat != 0) jeu = jeu + 1;
                nouvelle(); etat = 1; bouton = 0;
            }
            { int now = K[15](), dt = now - lastms, n = 0; lastms = now; if (dt < 0 || dt > 500) dt = 33; tacc = tacc + dt * 30; while (tacc >= 1000 && n < 4) { pas(); tacc = tacc - 1000; n++; } if (tacc >= 1000) tacc = 0; }
            ecran();
        }
    }
}
'''

if __name__ == '__main__':
    p = P3.compiler.__globals__['subprocess']
    P3.GEN and os.makedirs(P3.GEN, exist_ok=True)
    src = os.path.join(P3.GEN, 'FAUXLUNE.c')
    open(src, 'w').write(FAUXLUNE_C)
    cmd = [P3.CC, '-t', '0xC000', '-d', '0xA000', '-s', os.path.join(P3.OS, 'irx_depart.s'), '-I', P3.OS, src]
    r = p.run(cmd, capture_output=True, text=True, cwd=P3.IRCH)
    print(r.stdout[-500:], r.stderr[-500:])
    r = p.run([P3.AS, os.path.join(P3.GEN, 'FAUXLUNE.s'), os.path.join(P3.GEN, 'FAUXLUNE.IRX')], capture_output=True, text=True, cwd=P3.IRCH)
    print(r.stdout[-300:], r.stderr[-300:], os.path.getsize(os.path.join(P3.GEN, 'FAUXLUNE.IRX')) // 2, 'mots')
