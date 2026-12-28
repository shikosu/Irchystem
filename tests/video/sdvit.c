/* sdvit.c : SDVIT.IRX, la vitesse de la vraie carte microSD (rapport 26 §3). Au Terminal :  sdvit FICHIER
   Il LIT seulement : 4 096 secteurs de suite (2 Mo) à partir du début de FICHIER, d'abord d'un trait, puis par rafales.
   Le bureau est figé pendant chaque mesure (quelques secondes) : c'est voulu, rien d'autre ne doit prendre le CPU. */
#include "irx.h"
#include "im1.h"

#define FS_SH  (*(unsigned *)0x7EA1)      /* la géométrie de la carte, chez le moniteur (comme apps/medias.c) */
#define FS_DAT ((unsigned *)0x7EA7)
#define FS_CL  ((unsigned *)0x7EC8)
enum { NSUITE = 4096, NRAF = 1024, LIMITE = 500 };   /* secteurs lus d'un trait, par taille de rafale ; ms d'attente au plus */

unsigned dh, dl;                   /* premier secteur du fichier */
unsigned pmax;                     /* la plus longue attente d'un secteur, en octets lus */
unsigned phaut, pbas;              /* la somme des attentes, sur 32 bits */
unsigned seuil, nlong;             /* secteurs qui ont attendu plus que seuil */
char nom[64];
int faute;                         /* 0, ou 1 : commande refusée, 2 : pas de données, 3 : carte occupée sans fin */

int sd_x(int b) {
    SD_DATA = b;
    while (SD_STATUS) ;
    return SD_DATA;
}

int commande(int c, unsigned h, unsigned l) {      /* rend la réponse de la carte */
    int i, r;
    sd_x(0xFF);
    sd_x(0x40 | c);
    sd_x(h >> 8); sd_x(h & 255); sd_x(l >> 8); sd_x(l & 255);
    sd_x(0xFF);
    if (c == 12) sd_x(0xFF);       /* l'octet qui suit CMD12 est à jeter */
    for (i = 0; i < 16 && (r = sd_x(0xFF)) & 0x80; i++) ;
    return r;
}

/* a * b / c, sans déborder ; il faut c < 32768 et un résultat sur 16 bits */
unsigned muldiv(unsigned a, unsigned b, unsigned c) {
    unsigned q, r, bq, br;
    int i;
    bq = b / c; br = b % c;
    q = r = 0;
    for (i = 0; i < 16; i++) {
        q <<= 1; r <<= 1;
        if (r >= c) { r -= c; q++; }
        if (a & 0x8000) {
            q += bq; r += br;
            if (r >= c) { r -= c; q++; }
        }
        a <<= 1;
    }
    return q;
}

/* Lit n secteurs de suite à partir du secteur k du fichier (CMD18, puis CMD12) ; 1 si tout va bien */
int lit(unsigned k, unsigned n) {
    unsigned h, l, p, t;
    int i, r;
    l = dl + k;
    h = dh + (l < k);
    SD_CTRL = 2;
    sd_x(0xFF);
    SD_CTRL = 3;
    if (commande(18, h, l)) faute = 1;
    while (n && !faute) {
        t = TIMER_MS;
        for (p = 0; (r = sd_x(0xFF)) == 0xFF; ) {
            if (p < 65535) p++;
            if (TIMER_MS - t > LIMITE) break;
        }
        if (r != 0xFE) { faute = 2; break; }
        if (p > pmax) pmax = p;
        if (p > seuil) nlong++;
        pbas += p;
        phaut += pbas < p;
        SD_WORD = 0;
        for (i = 0; i < 256; i++) {
            while (SD_STATUS) ;
            r = SD_WORD;           /* le mot est jeté ; le suivant part aussitôt */
        }
        while (SD_STATUS) ;
        r = SD_WLAST;              /* le CRC */
        n--;
    }
    commande(12, 0, 0);
    t = TIMER_MS;
    while (sd_x(0xFF) != 0xFF)
        if (TIMER_MS - t > LIMITE) { if (!faute) faute = 3; break; }
    SD_CTRL = 2;
    sd_x(0xFF);
    return !faute;
}

int rate(void) {
    printf("sdvit : la carte ne repond pas comme prevu (faute %d)\n", faute);
    return 1;
}

int main(void) {
    unsigned h, l, t, d, k, m, us;
    int n, s;
    if (lire_arguments(nom, 64) < 1) { puts("usage : sdvit FICHIER"); return 2; }
    if (!ouvrir(nom)) { printf("sdvit : %s introuvable\n", nom); return 1; }
    l = FS_CL[0]; h = FS_CL[1];    /* (cluster - 2) << FS_SH, plus le début des données */
    h -= l < 2; l -= 2;
    for (s = FS_SH; s; s--) { h = h << 1 | l >> 15; l <<= 1; }
    dl = l + FS_DAT[0];
    dh = h + FS_DAT[1] + (dl < l);

    /* combien dure un essai de la boucle d'attente : 20 000 octets lus, carte non choisie */
    SD_CTRL = 2;
    t = TIMER_MS;
    for (k = 0; k < 20000; k++) {
        if (sd_x(0xFF) == 256) break;
        if (TIMER_MS - t > 30000) break;
    }
    us = (TIMER_MS - t) * 5;       /* en centièmes de microseconde par octet : ms * 100 000 / 20 000 */
    seuil = muldiv(650, 100, us);  /* 0,65 ms */

    t = TIMER_MS;
    if (!lit(0, NSUITE)) return rate();
    d = TIMER_MS - t;
    if (d > 32767) d = 32767;
    printf("D'un trait : 2048 Ko en %u ms, %u Ko/s\n", d, muldiv(2048, 1000, d));
    /* moyenne = somme / 4096 */
    m = phaut << 4 | pbas >> 12;
    printf("Attente par secteur : moyenne %u us, max %u us\n", muldiv(m, us, 100), muldiv(pmax, us, 100));
    printf("Secteurs a plus de 650 us : %u sur 4096\n", nlong);
    puts("Rafale   Ko/s   la plus longue");
    for (s = 32; s; s >>= 1) {
        m = 0;
        h = TIMER_MS;
        for (k = 0; k < NRAF; k += s) {
            t = TIMER_MS;
            if (!lit(k, s)) return rate();
            d = TIMER_MS - t;
            if (d > m) m = d;
        }
        d = TIMER_MS - h;
        if (d > 32767) d = 32767;
        printf("%6d %6u   %u ms\n", s, muldiv(512, 1000, d), m);
    }
    return 0;
}
