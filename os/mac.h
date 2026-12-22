/* mac.h : pour compiler le noyau sur le Mac avec clang (rapport 05 §11) et en essayer la logique
   (rectangles abîmés, ordre, découpage, files d'événements) sans émulateur.

   Les commandes de la carte vont dans un journal texte (gjournal), une commande par ligne, en
   hexadécimal ; deux lignes en plus pour ce que le noyau écrit lui-même dans la mémoire de la carte :
       P h l encre papier     police coloriée dans la surface (h, l), 128 x 256
       M h l                  le pointeur (CURSEUR de bureau.py) dans la surface (h, l)
   tests/noyau_mac/ rejoue ce journal. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

FILE *gjournal;
int gmots;                         /* mots envoyés à la carte */
int gtemps_ms;                     /* le temps, avancé par l'essai */
unsigned TOUCHES[8];               /* la carte des touches tenues (rapport 01), mise par l'essai */

static int glong(int code) {
    switch (code) {
    case 0x01: return 5; case 0x02: return 3; case 0x03: return 6; case 0x04: return 6;
    case 0x05: return 7; case 0x06: return 2; case 0x07: return 3; case 0x08: return 1;
    case 0x09: return 2; case 0x0A: return 5; case 0x0B: return 1; case 0x11: return 13; case 0x12: return 6; case 0x13: return 5;
    case 0x1F: return 2;
    }
    fprintf(stderr, "gfx : code inconnu 0x%02X\n", code);
    exit(2);
}

void gfx(int premier, ...) {
    va_list a;
    int i, n;
    n = glong(premier >> 8 & 0xFF);
    gmots += n;
    if (gjournal) fprintf(gjournal, "%04X", premier & 0xFFFF);
    va_start(a, premier);
    for (i = 1; i < n; i++) {
        int v = va_arg(a, int);
        if (gjournal) fprintf(gjournal, " %04X", v & 0xFFFF);
    }
    va_end(a);
    if (gjournal) fputc('\n', gjournal);
}

unsigned mulhu(unsigned a, unsigned b) { return (a & 0xFFFF) * (b & 0xFFFF) >> 16; }

void gplace(int n) { (void)n; }
void gattend(void) { }
int temps(void) { return gtemps_ms; }

struct surface;
void gcolorie(struct surface *p, int encre, int papier);
void gpointeur(void);
