/* ccg.c : le cc du débogueur (rapport 38 §2). Le même source que cc.c, avec DEBOG : CC.IMX n'en porte pas un mot.

   Mêmes options que cc. Ce qui change, dans les fonctions écrites par l'utilisateur (un .c inclus seulement par des .c) :
     - chaque variable locale est en mémoire, à la même place de la pile pendant toute la fonction ;
     - rien ne passe d'une ligne à l'autre dans un registre : pas de calcul sorti d'une boucle ni partagé ;
     - le texte .S porte des marques « ;! » (lignes, variables, types, fichiers), que ASG.IMX écrit dans le .SYM.
   Pour as, ce sont des commentaires. */
#define DEBOG 1
#include "cc.c"
