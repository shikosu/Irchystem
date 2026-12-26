/* im1.h : les registres d'entrées-sorties de l'IM-1, comme des variables. Chaque lecture et
   chaque écriture se fait vraiment. Détails : rapports 03, 09 et 16 d'IM-1, 01 d'Irchystem. */
#ifndef IM1_H
#define IM1_H

/* ---- clavier et souris (carte E/S) ---- */
#define KBD_STATUS (*(unsigned *)0xF000)   /* [0] touche en attente, [1] clavier prêt */
#define KBD_DATA   (*(unsigned *)0xF001)   /* [7:0] code HID, [15:8] modificateurs ; lire retire */
#define KBD_LEDS   (*(unsigned *)0xF002)
#define SOU_ETAT   (*(unsigned *)0xF003)   /* [2:0] boutons, [6:4] appuis (lire efface), [8] prête */
#define SOU_X      (*(int *)0xF004)        /* compteurs : seule la différence compte */
#define SOU_Y      (*(int *)0xF005)
#define SOU_Z      (*(int *)0xF006)        /* molette : + = vers l'avant ; toujours 0 sur l'ancienne carte E/S */
#define TOUCHES    ((unsigned *)0xF008)    /* 128 bits : une touche enfoncée = un bit */
enum { SOU_GAUCHE = 1, SOU_DROIT = 2, SOU_MILIEU = 4, SOU_PRETE = 256 };

/* ---- écran texte ---- */
#define VRAM        ((unsigned *)0x8000)   /* 80 x 30 : {fond, encre, caractère} */
#define CURSOR_POS  (*(unsigned *)0xF010)
#define CURSOR_CTRL (*(unsigned *)0xF011)  /* [0] visible, [1] clignotant */
#define VID_MODE    (*(unsigned *)0xF012)
#define VID_COLORS  (*(unsigned *)0xF013)
#define VID_FRAME   (*(unsigned *)0xF014)
#define FB_SHOW     (*(unsigned *)0xF015)
#define PAL_ADDR    (*(unsigned *)0xF016)
#define PAL_DATA    (*(unsigned *)0xF017)

/* ---- divers ---- */
#define TIMER_MS    (*(unsigned *)0xF020)
#define LEDS        (*(unsigned *)0xF030)
#define BUTTONS     (*(unsigned *)0xF031)
#define UART_STATUS (*(unsigned *)0xF040)  /* [0] octet reçu, [1] émetteur libre */
#define UART_DATA   (*(unsigned *)0xF041)
#define SD_CTRL     (*(unsigned *)0xF050)
#define SD_DATA     (*(unsigned *)0xF051)
#define SD_STATUS   (*(unsigned *)0xF052)
#define SD_WORD     (*(unsigned *)0xF053)
#define SD_WLAST    (*(unsigned *)0xF055)
#define AUD_CTRL    (*(unsigned *)0xF070)
#define AUD_DATA    (*(unsigned *)0xF071)
#define AUD_STAT    (*(unsigned *)0xF072)
#define USB_PORTS   (*(unsigned *)0xF080)

/* ---- SDRAM : 512 banques de 8 192 mots, vues par deux fenêtres ---- */
#define BANK0       (*(unsigned *)0xF060)  /* pour 0xA000 à 0xBFFF */
#define BANK1       (*(unsigned *)0xF061)  /* pour 0xC000 à 0xDFFF */
#define SDRAM_STAT  (*(unsigned *)0xF062)
#define FENETRE0    ((int *)0xA000)
#define FENETRE1    ((int *)0xC000)

/* ---- carte graphique ---- */
#define GFX_ID      (*(unsigned *)0xF0A0)  /* 0x6F01 */
#define GFX_STAT    (*(unsigned *)0xF0A1)  /* [1] occupée, [2] FIFO vide, [3] SWAP en attente */
#define GFX_FREE    (*(unsigned *)0xF0A2)  /* places dans la FIFO de commandes, 1024 au plus */
#define GFX_CMD     (*(unsigned *)0xF0A3)
#define GFX_VFRAME  (*(unsigned *)0xF0A4)
#define GWIN_BANK   (*(unsigned *)0xF0A8)  /* page de 4 096 mots vue en 0xE000 */
#define GFX_DISP    (*(unsigned *)0xF0A9)  /* [1:0] 1 = image F16, [2] x 2, [3] texte par-dessus */
#define DISP_BASE_H (*(unsigned *)0xF0AA)
#define DISP_BASE_L (*(unsigned *)0xF0AB)
#define DISP_W      (*(unsigned *)0xF0AC)
#define DISP_H      (*(unsigned *)0xF0AD)
#define GFX_FENETRE ((unsigned *)0xE000)
#define LINK_STAT   (*(unsigned *)0xF0F0)
#endif
