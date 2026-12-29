/* entrees.c : souris, clavier et files d'événements des fenêtres (rapport 05 §8), et ce que fait le
   gestionnaire de fenêtres d'un appui : activer, passer devant, glisser par le cadre, bouton du menu
   (menu de la fenêtre, v0.7), menu du fond. */

enum { BOUGE_LIBRES = 17 };       /* un BOUGE (ou un MOLETTE) qui ne remplace pas le dernier n'entre que s'il reste 17 places (§8) */
enum { TAILLE = 10 };              /* l'événement (rapport 30 §2) ; pour les programmes, dans lib/plus.h */
enum { SEUIL_GLISSE = 3 };        /* un cadre ne suit le pointeur qu'après 3 px de glissement, bouton tenu (§8 v0.9, choix de Téo du 23/12) */

/* ---- files d'événements : une par fenêtre, 32 places dans la banque 46 (fenetres.c, rapport 29) ; seq numérote dans l'ordre ---- */
unsigned seqg;

struct fev *rang(struct fen *w, int i) {   /* la place du i-ième événement de w (0 : le plus ancien) */
    struct fev *d;
    d = FILES + NEVT * (w - fens);
    return d + ((struct fev *)w->ev - d + i & NEVT - 1);
}

int a_type(struct fen *w, int type) {      /* 1 : un événement de ce type attend dans la file de w */
    int i, r, b1;
    r = 0;
    b1 = BANK1;
    BANK1 = B_FILES;
    for (i = 0; i < w->nev; i++) if (rang(w, i)->e.type == type) r = 1;
    BANK1 = b1;
    return r;
}

void retire(struct fen *w, int i) {        /* i : le plus ancien (0) ou le dernier (nev - 1) */
    int b1;
    if (!i) w->ev = &rang(w, 1)->e;
    if (!--w->nev) w->plein = 0;
    else if (!i) {
        b1 = BANK1;
        BANK1 = B_FILES;
        w->seq = ((struct fev *)w->ev)->seq;
        BANK1 = b1;
    }
}

void sort_evt(struct fen *w, struct evt *e) { /* le plus ancien sort de la file ; e : par BANK0 (la banque du programme) ou en RAM */
    int b1;
    b1 = BANK1;
    BANK1 = B_FILES;
    *e = *w->ev;
    BANK1 = b1;
    retire(w, 0);
}

void file_pleine(int place);      /* noyau.c : le message sur l'UART */

void poste(int f, int type, int x, int y, int b, int t, int m) {
    struct fen *w;
    struct fev *q;
    int n, b1;
    w = fens + f;
    if (f < 0 || !w->prise) return;
    n = w->nev;
    if (n && (type == BOUGE || type == MOLETTE)) {
        b1 = BANK1;
        BANK1 = B_FILES;
        q = rang(w, n - 1);
        if (q->e.type == type && q->e.boutons == b) {
            q->e.x = x; q->e.y = y;    /* remplace le BOUGE en dernier dans la file */
            q->e.touche += t;          /* rapport 13 §2 : les crans s'ajoutent au MOLETTE en dernier dans la file */
            t = q->e.touche;
            q->seq = seqg;             /* et prend sa place dans l'ordre */
            BANK1 = b1;
            if (n == 1) w->seq = seqg;
            seqg++;
            if (type == MOLETTE && !t) retire(w, n - 1);   /* somme nulle : il n'y a plus rien à dire */
            return;
        }
        BANK1 = b1;
    }
    if (type == IMAGE) {
        if (n == NEVT || a_type(w, IMAGE)) return;         /* un seul en attente */
    } else if (type == BOUGE || type == MOLETTE) {
        if (NEVT - n < BOUGE_LIBRES) return;
    } else if (n == NEVT) {        /* file pleine : perdu */
        if (!w->plein) {
            w->plein = 1;
            file_pleine(w->place);
        }
        return;
    }
    if (!n) w->seq = seqg;
    w->nev = n + 1;
    b1 = BANK1;
    BANK1 = B_FILES;
    q = rang(w, n);
    q->e.type = type; q->e.f = f; q->e.x = x; q->e.y = y; q->e.boutons = b; q->e.touche = t; q->e.mods = m;
    q->seq = seqg++;
    BANK1 = b1;
}

/* Le plus ancien événement de la place p pour la fenêtre f (-1 : toutes ses fenêtres) ; rend sa fenêtre, ou -1. */
int cherche(int p, int f) {
    int i, k;
    struct fen *w;
    if (f >= 0) return fens[f].prise && fens[f].place == p && fens[f].nev ? f : -1;
    k = -1;
    for (i = 0; i < NFEN; i++) {
        w = fens + i;
        if (w->prise && w->place == p && w->nev && (k < 0 || (int)(w->seq - fens[k].seq) < 0)) k = i;
    }
    return k;
}

/* ---- l'état de la souris ---- */
int sx, sy, sz, sb;                /* derniers SOU_X, SOU_Y, SOU_Z, boutons */
int prise_f = -1;                  /* fenêtre qui a reçu un APPUI : BOUGE et LACHE vont à elle tant qu'un bouton est tenu */
int glisse_f = -1, glisse_b, gox, goy;   /* fenêtre que l'on glisse par son cadre */
int glisse_ok, gpx, gpy;           /* 1 : le glisser a commencé (seuil franchi) ; (gpx, gpy) : où était le pointeur à l'appui */
int etire, etl, eth;               /* 1, jusqu'au lâcher : on étire glisse_f au lieu de la déplacer (-1 : geste arrêté, rapport 30 §2) ; la zone utile proposée */
int vsouris = 16, resx, resy;      /* vitesse du pointeur, en seizièmes (réglage 1) ; les seizièmes de pixel pas encore comptés */
int menu_appui, mpx, mpy;          /* le menu vient de s'ouvrir par un appui en (mpx, mpy) */

void menu_ferme(void) {            /* ferme le menu ouvert, sans rien choisir */
    if (!menu_ouvert) return;
    abime(mx, my, ml, mh);
    menu_ouvert = 0;
    menu_appui = 0;
}

/* La mesure v, sans descendre sous min ; room : ce qui tient à l'écran, max : la limite de fenetre(), ici : la taille actuelle. */
int mesure(int v, int min, int room, int max, int ici) {
    if (room > max) room = max;
    if (room < ici) room = ici;    /* elle dépasse déjà de l'écran */
    if (v > room) v = room;
    return v < min ? min : v;
}

/* Le contour suit le geste en cours (ou disparaît) ; (etl, eth) : la zone utile qu'il propose. */
void etire_suit(void) {
    struct fen *w;
    if (glisse_f < 0 || !etire || !glisse_ok) {
        contour(0, 0, 0, 0);
        return;
    }
    w = fens + glisse_f;
    etl = mesure(px - w->x + gox, lmin[glisse_f], (ECRAN_L - w->x & -2) - 2 * BORD, LMAX, w->w);
    eth = mesure(py - w->y + goy, hmin[glisse_f], ECRAN_H - w->y - BARRE - BORD, HMAX, w->h);
    contour(w->x, w->y, (etl + 2 * BORD + 1) & -2, eth + BARRE + BORD);
}

void activer(int f) {
    if (f == active) return;
    if (active >= 0) {
        poste(active, INACTIVE, 0, 0, 0, 0, 0);
        abime_barre(fens + active);
    }
    active = f;
    if (f >= 0) {
        poste(f, ACTIVE, 0, 0, 0, 0, 0);
        abime_barre(fens + f);
    }
}

/* Ferme la fenêtre f : la plus en avant des autres prend le clavier. */
void ferme(int f) {
    if (menu_ouvert && mfen == f) menu_ferme();   /* son menu part avec elle */
    enleve(f);
    if (prise_f == f) prise_f = -1;
    if (glisse_f == f) glisse_f = -1;
    if (active == f) {
        active = -1;
        activer(devant_vue());
    }
}

void menu_fond(char *dos, int deb);   /* noyau.c : ouvre une page du menu du fond, relue à chaque fois */

void menu_montre(void) {           /* le menu dont les lignes sont prêtes s'ouvre en (mx, my), décalé pour rester à l'écran */
    menu_ouvert = 1;
    menu_place();
    mchoix = menu_ligne(px, py);
    abime(mx, my, ml, mh);
}

/* Ouvre, par un appui, le menu de la fenêtre f (-1 : celui du fond), coin haut gauche en (x, y). */
void menu_ouvre(int f, int x, int y) {
    menu_ferme();
    mfen = f;
    mx = x; my = y;
    if (f < 0) menu_fond("", 0);
    else {
        mtextes[0] = "Mettre en arri\xe8re";
        mtextes[1] = "Fermer";
        mnb = 2;
        mdossiers = 0;
        menu_montre();
    }
    menu_appui = 1;
#ifdef IM1
    if (!(SOU_ETAT & 7)) menu_appui = 0;       /* lâché pendant que la carte se lisait : c'était un clic, même si le pointeur a bougé depuis */
#endif
    mpx = px; mpy = py;
}

/* « Mettre en arrière » (v0.7) : f (affichée : son menu se ferme sinon) passe derrière toutes les autres, et la plus
   en avant de celles qu'on voit prend le clavier. Seule sur le bureau affiché : rien ne change. */
void arriere(int f) {
    int i, k, n;
    k = n = 0;
    for (i = 0; i < nordre; i++) {
        if (ordre[i] == f) k = i;
        else n += vue(fens + ordre[i]);
    }
    if (!n) return;
    for (; k > 0; k--) ordre[k] = ordre[k - 1];
    ordre[0] = f;
    abime_cadre(fens + f);
    activer(devant_vue());
}

void menu_choisit(int i);          /* noyau.c : lancer, une autre page, quitter, ou la ligne du menu d'une fenêtre */

void appui(int bit) {
    int f, x, y;
    struct fen *w;
    if (menu_ouvert) {             /* menu resté ouvert : un appui choisit, ou le ferme sans rien faire (et rien d'autre) */
        f = menu_ligne(px, py);
        menu_ferme();
        if (f >= 0) menu_choisit(f);
        return;
    }
    f = fen_sous(px, py);
    if (f < 0) {                   /* sur le fond : le bouton droit ouvre le menu des programmes */
        if (bit == 2) menu_ouvre(-1, px, py);
        return;
    }
    w = fens + f;
    activer(f);
    devant(f);
    x = px - w->x; y = py - w->y;
    if (bit == 1 && glisse_f < 0 && lmin[f] && x >= w->W - 13 && x < w->W - 1 && y >= w->H - 13 && y < w->H - 1) {
        glisse_f = f; glisse_b = etire = 1;    /* le coin bas droit d'une fenêtre étirable, zone utile comprise */
        gox = w->w - x; goy = w->h - y;
        gpx = px; gpy = py;
        glisse_ok = 0;
    } else if (dans_zone(w, px, py)) {
        poste(f, APPUI, x - BORD, y - BARRE, bit, 0, 0);
        prise_f = f;
    } else if (x >= 8 && x < 22 && y >= 5 && y < 18) menu_ouvre(f, w->x + 8, w->y + 18);   /* bouton du menu : son menu, sous lui (C2, v0.7) */
    else if (glisse_f < 0) {
        glisse_f = f; glisse_b = bit;
        etire = 0;
        gox = x; goy = y;
        gpx = px; gpy = py;
        glisse_ok = 0;
    }
}

void lache(int bit, int boutons) {
    int i;
    struct fen *w;
    if (etire && bit == 1) {       /* la fin du geste, même arrêté : ni LACHE, ni choix dans un menu ouvert entre-temps par le bouton droit */
        if (glisse_f >= 0 && glisse_ok) {
            w = fens + glisse_f;
            etire_suit();
            if (etl != w->w || eth != w->h) poste(glisse_f, TAILLE, etl, eth, 0, 0, 0);
        }
        glisse_f = -1;
        etire = 0;
        if (!boutons) prise_f = -1;
        return;
    }
    if (glisse_f >= 0 && bit == glisse_b && menu_ouvert) {     /* le menu s'est ouvert par un autre bouton pendant qu'on déplaçait un cadre : */
        glisse_f = -1;             /* ce lâcher finit le geste, et n'est pas pour le menu */
        return;
    }
    if (menu_ouvert && menu_appui) {
        menu_appui = 0;
        if (abs(px - mpx) <= 4 && abs(py - mpy) <= 4) return;     /* un clic : il reste ouvert */
        i = menu_ligne(px, py);    /* appuyé, glissé, lâché sur une ligne : elle est choisie */
        menu_ferme();
        if (i >= 0) menu_choisit(i);
        return;
    }
    if (glisse_f >= 0 && bit == glisse_b) glisse_f = -1;
    if (prise_f >= 0) {
        w = fens + prise_f;
        poste(prise_f, LACHE, px - w->x - BORD, py - w->y - BARRE, bit, 0, 0);
        if (!boutons) prise_f = -1;
    }
}

void bouge(int boutons) {
    int f, i;
    struct fen *w;
    /* Seuil (v0.9) : le cadre ne part qu'une fois le pointeur à SEUIL_GLISSE px ou plus de l'appui, en x ou en y, bouton encore
       tenu. Un déplacement lu dans le même relevé que le lâcher ne le fait pas partir : on ne sait pas s'il est venu avant ou
       après (un clic suivi tout de suite d'un geste ne décale plus la fenêtre). Une fois parti, le cadre suit le pointeur au
       pixel près : le point saisi reste sous le pointeur. */
    if (glisse_f >= 0) {
        if (!glisse_ok && boutons & glisse_b && (abs(px - gpx) >= SEUIL_GLISSE || abs(py - gpy) >= SEUIL_GLISSE)) glisse_ok = 1;
        if (glisse_ok && !etire) deplace(glisse_f, px - gox, py - goy);
    }
    if (menu_ouvert) {
        i = menu_ligne(px, py);
        if (i != mchoix) { mchoix = i; abime(mx, my, ml, mh); }
        return;
    }
    f = prise_f;
    if (f < 0) {
        f = fen_sous(px, py);
        if (f >= 0 && !dans_zone(fens + f, px, py)) f = -1;
    }
    if (f >= 0) {
        w = fens + f;
        poste(f, BOUGE, px - w->x - BORD, py - w->y - BARRE, boutons, 0, 0);
    }
}

/* d pas de la souris à la vitesse réglée (rapport 30 §3) ; *r : le reste, de 0 à 15 seizièmes. L'arrondi est toujours vers le bas :
   la place du pointeur ne dépend que de la somme des pas, et un aller-retour le ramène au même endroit. */
int pas(int d, int *r) {
    *r += (d & 15) * vsouris;
    d = (d >> 4) * vsouris + (*r >> 4);
    *r &= 15;
    return d;
}

/* Un relevé de la souris : déplacement, boutons tenus, appuis vus depuis le relevé d'avant
   (SOU_ETAT[6:4] : un bouton appuyé puis lâché entre deux images compte). §8 v0.5 : les appuis lus avec un
   déplacement sont placés à la position d'avant lui, puis le déplacement suit (un glisser rapide reste un glisser). */
void souris_releve(int dx, int dy, int b, int ap) {
    int bit;
    dx = pas(dx, &resx);
    dy = pas(dy, &resy);
    /* §8 : un APPUI par bouton (gauche, droit, milieu), puis un LACHE par bouton relâché, dans le même ordre */
    for (bit = 1; bit < 8; bit <<= 1)
        if (sb & ap & bit) { sb &= ~bit; lache(bit, sb); }   /* tenu, lâché puis appuyé de nouveau : l'ancien appui finit */
    for (bit = 1; bit < 8; bit <<= 1)
        if (!(sb & bit) && (b | ap) & bit) { sb |= bit; appui(bit); }
    if (dx || dy) {
        abime(px, py, CURS_L, CURS_H);
        px += dx; py += dy;
        if (px < 0) px = 0;
        if (py < 0) py = 0;
        if (px > ECRAN_L - 1) px = ECRAN_L - 1;
        if (py > ECRAN_H - 1) py = ECRAN_H - 1;
        abime(px, py, CURS_L, CURS_H);
        bouge(b);
    }
    for (bit = 1; bit < 8; bit <<= 1)
        if (sb & ~b & bit) { sb &= ~bit; lache(bit, sb); }   /* (un clic plus court qu'une image : APPUI puis LACHE) */
}

/* n crans de molette (rapport 13 §2), après souris_releve() du même relevé : à la fenêtre dont la zone utile est sous le pointeur,
   qui ne devient ni active ni première. Ailleurs, menu ouvert ou fenêtre que l'on glisse : perdus. */
void molette(int n, int b) {
    int f;
    struct fen *w;
    if (!n || menu_ouvert || glisse_f >= 0) return;
    f = fen_sous(px, py);
    if (f < 0) return;
    w = fens + f;
    if (dans_zone(w, px, py)) poste(f, MOLETTE, px - w->x - BORD, py - w->y - BARRE, b, n, 0);
}

/* ---- clavier : la table du moniteur (TAB_N et TAB_S, deux caractères par mot) ---- */
#ifdef IM1
#define TAB_N ((unsigned *)0x0E9A)
#define TAB_S ((unsigned *)0x0ECD)
#else
unsigned TAB_N[51], TAB_S[51];     /* sur le Mac : remplies par l'essai s'il en a besoin */
#endif
/* Le caractère de la touche c (code HID) avec les modificateurs m : la table du moniteur, Maj (bits 1 et 5) pour
   la seconde ; Ctrl, Alt ne changent rien (§8). AltGr (bit 6) : la rangée des chiffres d'un clavier AZERTY de PC, de « 2 » à « = »
   (codes 0x1F à 0x2E ; le moniteur n'a pas cette colonne) ; ailleurs, il ne change rien. Touches spéciales : 0x100 + code HID. */
char *altgr = "~#{[|`\\^@\0\0\0\0\0]}";
int car(int c, int m) {
    unsigned v;
    if (m & 0x40 && c >= 0x1F && c <= 0x2E && altgr[c - 0x1F]) return altgr[c - 0x1F];
    if (c >= 0x66 || (c >= 0x39 && c <= 0x53)) return 0x100 + c;   /* F1-F12, flèches, Inser, Suppr... */
    v = (m & 0x22 ? TAB_S : TAB_N)[c >> 1];
    v = c & 1 ? v & 255 : v >> 8;
    return v ? v : 0x100 + c;
}

enum { REP_ATTENTE = 24, REP_PAS = 2, T_ARR = 8 };       /* en images : 0,4 s avant la première répétition, puis 30 par seconde */
int tc, tf = -1, ti;               /* la touche qui peut se répéter, sa fenêtre (-1 : aucune), les images à attendre */

void touche_lue(int d) {
    if (menu_ouvert && (d & 255) == 0x29) {    /* Échap ferme le menu (et ne va à personne) */
        menu_ferme();
        return;
    }
    if (active >= 0) poste(active, TOUCHE, 0, 0, 0, car(d & 255, d >> 8 & 255), d >> 8 & 255);
    tc = d & 255;                  /* la dernière touche appuyée : la seule qui se répète */
    tf = active;
    ti = REP_ATTENTE;
}

/* Une fois par image : la touche tenue se répète si sa fenêtre l'a demandé, est toujours active et a pris la précédente : au lâcher, rien
   ne reste dans la file. Caractères, flèches, Début, Fin, Page, Suppr et Retour arrière ; ni Entrée, ni Échap, ni les raccourcis. */
void touche_repete(void) {
    int c, m;
    if (tf < 0) return;
    if (tf != active || !rept[tf] || menu_ouvert || !(TOUCHES[tc >> 4 & 7] >> (tc & 15) & 1)) { tf = -1; return; }
    if (--ti > 0) return;
    ti = REP_PAS;
    m = TOUCHES[7] & 255;
    c = car(tc, m);
    if (c >= 32 && c < 256 ? m & 0x9D : c != T_ARR && (c < 0x14A || c > 0x152)) return;
    if (!a_type(fens + tf, TOUCHE)) poste(tf, TOUCHE, 0, 0, 0, c, m);
}

#ifdef IM1
void entrees_debut(void) {
    int b;
    if (etire) glisse_f = -1;      /* le lâcher a pu se perdre pendant outil() */
    etire = 0;
    menu_appui = 0;                /* un menu ouvert le reste : ce lâcher ne choisit rien */
    for (b = 1; b < 8; b <<= 1)    /* les autres boutons relâchés entre-temps : leur geste finit ici */
        if (sb & ~SOU_ETAT & b) { sb &= ~b; lache(b, sb); }
    sb = SOU_ETAT & 7;
    sx = SOU_X; sy = SOU_Y; sz = SOU_Z;
    while (KBD_STATUS & 1) KBD_DATA;
}

void lire_entrees(void) {
    int e, x, y, z;
    x = SOU_X; y = SOU_Y; z = SOU_Z;   /* la place AVANT les boutons : un rapport qui arrive entre les lectures donne alors l'appui, puis */
    e = SOU_ETAT;                  /* le déplacement au relevé suivant. Dans l'autre sens, le pointeur partait avant son appui (§8) */
    if (e & SOU_PRETE) {
        souris_releve(x - sx, y - sy, e & 7, e >> 4 & 7);
        molette(z - sz, e & 7);
        sx = x; sy = y; sz = z;
    }
    while (KBD_STATUS & 1) touche_lue(KBD_DATA);
}
#endif
