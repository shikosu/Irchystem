/* arret.h : arret(), la fonction 59 du noyau (rapport 11 §2, version 0x0B01), à inclure après irx.h. À part, parce que le Terminal a déjà
   une variable « arret » (apps/term/shell.c) et que peu de programmes en ont besoin.
   Avant 0x0B01, la place 59 de la table est vide (un appel relancerait le moniteur) : regarder version() d'abord. */
enum { ARRET_ANNULE = 0, ARRET_ETEINT, ARRET_RETIENS, ARRET_LAISSE };
/* ARRET_ETEINT : demande d'éteindre et rend la main tout de suite (0 ; -9 : tout est déjà en train de se fermer) ;
   ARRET_ANNULE : annule la demande (0 ; -10 : rien à annuler) ;
   ARRET_RETIENS : j'ai un travail pas enregistré : l'arrêt m'enverra FERMER, et attendra que je finisse ou que j'appelle
   ARRET_LAISSE (0) ; autre valeur : -10. */
int arret(int quoi) { return NOYAU->arret(quoi); }
