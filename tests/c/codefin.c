/* code rendu par exit dans une fonction */
#include "libc.h"
void fin(void) { puts("avant"); exit(3); }
int main(void) { fin(); puts("jamais"); return 0; }
