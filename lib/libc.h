/* libc.h : la bibliothèque du C de l'IM-1. Rien de ce que le programme n'utilise pas n'est
   gardé dans le programme. */
#ifndef LIBC
#define LIBC

#define NULL 0

void putchar(int c);
int getchar(void);
int strlen(char *s);
char *strcpy(char *d, char *s);
int strcmp(char *a, char *b);
void *memset(void *d, int v, int n);
void *memcpy(void *d, void *s, int n);
void exit(int code);

void puts(char *s);
void printf(char *f, ...);         /* %d %u %x %c %s %%, avec largeur et 0 : %5d %04x */
int abs(int n);
int atoi(char *s);

/* Un fichier lu et un fichier écrit à la fois. Rendent 1 si tout va bien. */
int ouvrir(char *nom);
int lire(void);                    /* caractère suivant, sans les CR ; -1 = fin */
int creer(char *nom);
int ecrire(int c);
int fermer(void);                  /* finit le fichier écrit */
int supprimer(char *nom);

#include "libc.c"
#endif
