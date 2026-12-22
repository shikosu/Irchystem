/* banques.h : copier des mots entre ma banque de données et mes autres banques de SDRAM (rapport 08 §5.4).
   Les banques en plus d'un programme .IRX sont celles que rend banque(0) à banque(13) (rapport 05 §6) ; elles ne se
   lisent pas avec un pointeur : il faudrait changer BANK0, donc perdre la pile et les variables. Ces deux fonctions
   le font à ta place, sans toucher à la pile pendant ce temps. */
#ifndef BANQUES
#define BANQUES

void lire_banque(int b, int adr, int *dst, int n);    /* n mots de la banque b (numéro absolu : banque(k)), à partir du mot adr,
                                                         vers dst (dans ma banque de données) */
void ecrire_banque(int b, int adr, int *src, int n);  /* l'inverse ; adr + n au plus 8 192 ; n <= 0 : rien */

asm(".include \"banques.s\"");
#endif
