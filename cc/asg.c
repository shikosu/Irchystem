/* asg.c : l'as du débogueur (rapport 38 §2). Le même source que as.c, avec DEBOG : AS.IMX n'en porte pas un mot.

   Mêmes options et même programme que as ; en plus, à côté de NOM.IRX, il écrit NOM.SYM : le début des constantes (« HHHH! »), les
   étiquettes du code et les marques « ;! » de ccg. */
#define DEBOG 1
#include "as.c"
