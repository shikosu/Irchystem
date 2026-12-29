# 37. Le lecteur de musique : `MUSIQUE.IRX` (lot J1)

**v1.0, 29/12/2026.** Contrat. Un programme, sans changer le noyau (`version()` ≥ `0x0F01`). Lecture et son suivent la méthode de `VIDEO.IRX` ([rapport 26](26_video_en_fenetre.md) §4).

**Fini quand** un `.WAV` ordinaire du Mac, 44,1 kHz stéréo 16 bits, joue sans coupure pendant que Lune tourne.

## 1. Formats

- `.WAV` : PCM 8 ou 16 bits, mono ou stéréo, de 8 000 à 48 000 Hz. En-tête `fmt ` de 16, 18 ou 40 octets (extensible, sous-format PCM) ; les autres morceaux (`LIST`, `fact`...) sont sautés, où qu'ils soient. Autre codage : `format non reconnu`.
- La carte joue 15 750 échantillons par seconde, mono, sur 8 bits, deux par mot (rapport 09 d'IM-1 §3). Le programme mélange les deux voies et change la fréquence.
- **Le changement de fréquence ne doit pas siffler** : au-dessus de 15 750 Hz, chaque échantillon joué est la moyenne de ceux du fichier qu'il remplace ; en dessous, interpolation linéaire. Durée juste à 0,01 % près.
- Passage à 8 bits avec un tramage simple (l'erreur du précédent est ajoutée au suivant), pour que les passages faibles restent propres.

## 2. La fenêtre

- 400 × 260 à l'ouverture, étirable. En haut : titre, temps écoulé et total, barre où l'on clique pour aller ailleurs. Au milieu : la forme du son qui passe, 15 fois par seconde au moins (ou rien si la fenêtre est cachée). En bas : les `.WAV` du dossier, par ordre alphabétique, et les boutons.
- `musique [NOM.WAV]`. Clic ou Entrée : jouer. Espace : pause. ← → : 5 secondes. `N`, `P` : suivant, précédent. `+`, `−` ou molette : volume, 8 pas (`AUD_CTRL[6:4]`). `R` : répéter tout, un, rien. À la fin : le suivant.
- Le gestionnaire de fichiers et « Médias » ouvrent les `.WAV` avec lui.

## 3. Le son est à un seul programme

La file de son est unique. Le lecteur se déclare par `priorite()` comme la vidéo : si un autre programme l'a déjà (−9), message `le son est pris par un autre programme`. `VIDEO.IRX` et `MUSIQUE.IRX` ne jouent donc jamais ensemble. En pause, il rend sa place.

- Reste cachée, la musique continue (contrairement à la vidéo).
- Fermer, ou plantage évité : ampli éteint et file vidée.
- Pendant `cc` ou un programme en plein écran : un silence, puis la suite exacte.

## 4. Vérifications

- Le son émis, relevé dans l'émulateur, comparé à un modèle Python pour chaque format et fréquence, au mot près ; balayage de fréquences : rien d'audible au-dessus de −40 dB qui ne soit pas dans l'original, sous 7 kHz.
- 60 s à 44,1 kHz stéréo avec Lune, Vague et Horloge : 0 coupure, à 494 et à 663 Ko/s. Aller ailleurs 200 fois au hasard. Fichiers fragmentés, coupés, abîmés.
- Processeur pris : à mesurer, moins de 25 % visé.
