# Irchystem — Rapport 01 : souris et état des touches (carte E/S)

> Contrat de l'étape 1. Le Verilog, les bancs, l'émulateur et la démo le suivent tous ; en cas de doute, c'est ce texte qui fait foi.
> Statut : **v1.2 — 26/12/2026** (molette : `SOU_Z` et `SOU_RAP`, pas encore essayée sur la carte ; v1.1 du 21/12 : appuis de [6:4] et cas limites précisés). Code dans la branche `irchystem` d'IM-1 (`~/Documents/IM-1-irchystem`).

---

## 1. Ce que voit un programme

Nouveaux registres, tous en **lecture seule**, sur la carte E/S. Le groupe `0xF00x` passe déjà par le pont : la carte CPU ne change pas. `KBD_STATUS`, `KBD_DATA` et `KBD_LEDS` (`0xF000`–`0xF002`) gardent exactement leur comportement.

| Adresse | Nom | Bits |
|---|---|---|
| `0xF003` | `SOU_ETAT` | [2:0] boutons enfoncés **maintenant** (0 gauche, 1 droit, 2 milieu) ; [6:4] **appuis** (passage relâché → enfoncé) arrivés depuis la dernière lecture de `SOU_ETAT` (même ordre ; la lecture les remet à 0) ; [8] souris prête ; les autres bits à 0 |
| `0xF004` | `SOU_X` | compteur 16 bits qui **ajoute** chaque déplacement horizontal, vers la droite = + ; il déborde (modulo 65 536) et n'est jamais remis à 0 par une lecture |
| `0xF005` | `SOU_Y` | pareil, vers le **bas** = + |
| `0xF006` | `SOU_Z` | molette : compteur 16 bits qui **ajoute** l'octet 3 (signé) de chaque rapport de la souris, un cran vers l'avant (loin de soi) = +1 ; il déborde comme `SOU_X` |
| `0xF007` | `SOU_RAP` | dernier rapport de la souris, pour le diagnostic : [3:0] sa longueur en octets (0 : aucun rapport accepté ; 15 : 15 octets ou plus ; un rapport de moins de 3 octets est ignoré ici aussi), [15:8] son octet 3 tel quel (0 s'il manque) ; les autres bits à 0 |
| `0xF008`–`0xF00F` | `TOUCHES` | carte de 128 bits : la touche de code HID *c* (0 à 0x7F) est enfoncée si le bit `c & 15` du mot `0xF008 + (c >> 4)` vaut 1 |

**Modificateurs** : le mot `0xF00F` (codes 0x70 à 0x7F, absents des claviers courants) donne dans ses bits [7:0] l'octet des modificateurs du rapport USB : Ctrl g., Maj g., Alt g., Cmd g., Ctrl d., Maj d., AltGr, Cmd d. Les codes HID 0x70 à 0x7F du clavier sont donc ignorés dans cette carte ; ses bits [15:8] valent 0. Les codes 0 à 3 (« pas de touche » et codes d'erreur) ne mettent jamais de bit à 1.

**Pourquoi des compteurs pour X et Y ?** Le programme calcule `d = SOU_X - ancien` : aucun mouvement perdu, même lu rarement, et aucune lecture destructive. **Pourquoi [6:4] ?** Un clic court entre deux lectures ne doit pas être perdu.

**Précisions sur [6:4]** : un bouton tenu ne compte qu'un appui. Bouton gauche tenu, deux lectures de suite : `0x0111`, puis `0x0101`, même si la souris bouge entre les deux. Un appui qui arrive au même cycle que la lecture n'est pas perdu. Au débranchement, ces bits sont effacés : un vieux clic ne revient pas au rebranchement.

Sans souris prête : `SOU_ETAT` et `SOU_RAP` = 0 ; `SOU_X`, `SOU_Y` et `SOU_Z` gardent leur valeur. Sans clavier prêt : `TOUCHES` = 0. Au reset du bus : tout à 0. Sans carte E/S : tout lit 0 (`REMOTE_SAFE`).

`USB_PORTS` (`0xF080`) : dans l'octet de chaque port, nouveau bit **[5] = souris**. Une souris prête se lit type 3, prêt, souris : `0x3D` en low-speed, `0x3F` en full-speed. Pendant sa configuration (quelques ms) : `0x2D` ou `0x2F`. Un appareil non géré, 2e souris comprise, garde [5] = 0 et [4] = 0 (`0x0D`, `0x0F`).

---

## 2. Côté USB

- **Reconnaître** : interface 0 de classe 3, sous-classe 1, **protocole 2**. Low-speed ou full-speed, sur n'importe quel port.
- **Une seule souris** pour les deux ports ; la 2e est « non gérée », comme pour les claviers. Clavier et souris marchent ensemble, dans les deux ordres.
- **Endpoint** : lu dans le descripteur de configuration (premier endpoint *interrupt* d'entrée), pas supposé égal à 1. ⚠️ La configuration d'une souris fait 34 octets (9 + 9 + 9 + 7) et le tampon `dbuf` 32.
- **Suite** : `SET_CONFIGURATION`, `SET_PROTOCOL(boot)`, `SET_IDLE(0)`, puis scrutation toutes les `POLL_MS`. Pour une souris, un `STALL` à `SET_PROTOCOL` ou à `SET_IDLE` est toléré.
- **Rapport** : octet 0 = boutons, octet 1 = dx, octet 2 = dy (signés, 8 bits). Octet 3, s'il existe : la molette (signé) ; les suivants sont ignorés. Un rapport de moins de 3 octets est ignoré. ⚠️ En protocole *boot*, la norme HID n'impose que 3 octets : une souris a le droit de ne pas envoyer sa molette. `SOU_RAP` le montre (longueur 3).
- Bascules DATA0/DATA1, doublons, erreurs et débranchement : mêmes règles que le clavier. Un doublon ne doit pas compter deux fois.

⚠️ **Pièges connus**
- `kbr_u` (`es_ref.v`) déduit « clavier prêt » de l'étape 8 : une souris seule ne doit **pas** mettre `KBD_STATUS[1]` à 1.
- Passage 48 MHz → 25,2 MHz : même poignée de main à bascule que le clavier ; aucun rapport perdu ni compté deux fois.
- Un rapport clavier « trop de touches » (code 1) ne change aucun des huit mots `TOUCHES`, modificateurs compris.
- La marge à 48 MHz est de 1,1 ns (rapport 15 §20.7) : pas de longue chaîne logique dans ce domaine. Tout ce qui peut se calculer côté bus (accumulateurs, carte des touches) y va.

---

## 3. Émulateur (`outils/im1emu.py`)

Mêmes registres. Deux méthodes de `IM1` pour les piloter :

| Méthode | Effet |
|---|---|
| `souris(dx, dy, boutons, dz=None)` | un rapport USB de 3 octets, ou de 4 si `dz` est donné : ajoute dx, dy et dz (−128 à 127), fixe les boutons ; la première rend la souris « prête » |
| `touche(code, enfoncee)` | code HID 4 à 0x6F, ou 0xE0 à 0xE7 pour un modificateur ; met à jour `TOUCHES` **et** ajoute l'événement `KBD_DATA` quand une touche normale s'enfonce, comme le matériel |

---

## 4. La démo `exemples/souris.asm`

Elle sert aussi de premier essai du **1280 × 720 sans doublage** sur la vraie carte. Voir §5 pour ce que Téo doit regarder.

- Image 1280 × 720 affichée ×1, fond bleu d'Irchystem (`FOND` de `maquettes/bureau.py`), titre et mode d'emploi.
- Un pointeur (le `CURSEUR` de `bureau.py`) suit la souris, borné à l'écran, sans traînée : ce qu'il cachait est sauvé puis remis.
- Bouton gauche : dessine un trait continu en blanc. Bouton droit : efface l'écran.
- En bas : `SOU_ETAT`, `SOU_X`, `SOU_Y`, `USB_PORTS` et les huit mots `TOUCHES` en hexadécimal, à jour.
- Sans souris, la démo l'écrit à l'écran et attend qu'on la branche. Elle marche avec la souris sur le port 1 et sans clavier : **Échap** (clavier USB) ou n'importe quel octet reçu par l'UART rend la main au moniteur. Carte graphique absente : message et retour.

---

## 5. Essai sur les cartes

Seule la **carte E/S** change. État au 21/12/2026 : 27 bancs de la souris et 59 anciens contrôles de la carte E/S réussis en simulation ; synthèse à 38 % de logique, 3 BSRAM, 4,2 ns de marge à 48 MHz. **Premier essai sur les cartes le 21/12/2026 : la souris marche** (relevé de Téo : « la souris marche parfaitement »). Bitstream `es_souris.fs` chargé en SRAM (pas encore en flash), carte CPU `cpu_vid1.fs`, programme lancé par `RUN SOURIS.IMX` depuis la microSD, parce que le port série de la carte CPU ne répondait plus ce soir-là (voir plus bas). Avec un clavier branché, la LED 4 de la carte E/S s'allume : le clavier est toujours reconnu à côté de la souris.

1. Numéro de la carte E/S : débrancher son USB, lancer `openFPGALoader --scan-usb` ; le numéro qui manque est le sien. La rebrancher.
2. Chargement temporaire (perdu si on débranche) :
   ```bash
   cd ~/Documents/IM-1-irchystem
   openFPGALoader -b tangnano20k --ftdi-serial NUMERO -m build/es/es_souris.fs
   ```
3. Souris filaire sur un port de la carte E/S, clavier sur l'autre, **S1 de la carte CPU**, puis :
   ```bash
   python3 outils/im1send.py exemples/souris.asm --follow
   ```
4. Si tout marche, écriture en flash : même commande avec `-f --verify` au lieu de `-m`. Retour en arrière : `build/es/es_avant.fs`.

| À regarder | Attendu | Résultat |
|---|---|---|
| Image 1280 × 720 sans doublage | fond bleu, net, sans parasite ni saut | |
| Message du haut | « Souris prete. » | |
| Pointeur | suit la souris, bon sens, aucune traînée | OK (21/12) |
| Boutons | gauche dessine, droit efface | OK (21/12) |
| `USB_PORTS` | contient `3D` ou `3F` | |
| Débrancher puis rebrancher la souris | « Pas de souris », puis « Souris prete. » | |
| `TOUCHES` | plusieurs touches tenues ensemble allument plusieurs bits | |
| Échap | retour au moniteur | |

Bitstream refait par : `sh es/gw_build.sh build/es/synthese`. Dans l'IDE Gowin : *Place Option* et *Route Option* à 1.

**Port série muet (21/12/2026, à diagnostiquer)** : après un bitstream E/S chargé par erreur sur la carte graphique, `im1send.py` répond « le moniteur ne répond pas » et `screen` sur `/dev/cu.usbserial-7488A869497B1` reste vide, alors que la carte CPU est saine (LED 0 à 4 allumées, terminal affiché à l'écran) et que le lien avec la carte E/S marche (LED 0-1 clignotent, 2-3 allumées, 5 éteinte). Ce n'est pas le Verilog de la souris : l'ancien `es_avant.fs` donne la même chose. Contournement : `python3 outils/mkimx.py exemples/souris.asm build/SOURIS.IMX`, copie sur la microSD, puis `FS` et `RUN SOURIS.IMX` au clavier. Test : `W F041 0041` au clavier doit faire apparaître « A » dans `screen`.

**Limites** : un récepteur sans fil dont la 1re interface est un clavier est pris pour un clavier. Sur 2 souris, la 2e reste non gérée.
