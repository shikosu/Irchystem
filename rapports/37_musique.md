# 37. Le lecteur de musique : `MUSIQUE.IRX` (lot J1)

**v1.2, 29/12/2026** (qualité et processeur ramenés à ce qui est possible, §4 et §5). Contrat. Un programme, sans changer le noyau (`version()` ≥ `0x0F01`). Lecture et son suivent la méthode de `VIDEO.IRX` ([rapport 26](26_video_en_fenetre.md) §4).

**Fini quand** un `.WAV` ordinaire du Mac, 44,1 kHz stéréo 16 bits, joue sans coupure pendant que Lune tourne.

## 1. Formats

- `.WAV` : PCM 8 ou 16 bits, mono ou stéréo, de 8 000 à 48 000 Hz. En-tête `fmt ` de 16, 18 ou 40 octets (extensible, sous-format PCM) ; les autres morceaux (`LIST`, `fact`...) sont sautés, où qu'ils soient. Autre codage : `format non reconnu`.
- La carte joue 15 750 échantillons par seconde, mono, sur 8 bits, deux par mot (rapport 09 d'IM-1 §3). Le programme mélange les deux voies et change la fréquence.
- **Changement de fréquence simple** : au-dessus de 15 750 Hz, chaque échantillon joué est la moyenne de ceux du fichier qu'il remplace ; en dessous, interpolation linéaire. Durée juste à 0,01 % près.
- Passage à 8 bits avec un tramage simple (l'erreur du précédent est ajoutée au suivant), pour que les passages faibles restent propres.

## 2. La fenêtre

- 400 × 260 à l'ouverture, étirable. En haut : titre, temps écoulé et total, barre où l'on clique pour aller ailleurs. Au milieu : la forme du son qui passe, 15 fois par seconde au moins (ou rien si la fenêtre est cachée). En bas : les `.WAV` du dossier, par ordre alphabétique, et les boutons.
- `musique [NOM.WAV]`. Clic ou Entrée : jouer. Espace : pause. ← → : 5 secondes. `N`, `P` : suivant, précédent. `+`, `−` ou molette : volume, 8 pas (`AUD_CTRL[6:4]`). `R` : répéter tout, un, rien. À la fin : le suivant.
- Le gestionnaire de fichiers et « Médias » ouvrent les `.WAV` avec lui.

## 3. Le son est à un seul programme

La file de son est unique. Le lecteur se déclare par `priorite()` comme la vidéo : si un autre programme l'a déjà (−9), message `le son est pris par un autre programme`. `VIDEO.IRX` et `MUSIQUE.IRX` ne jouent donc jamais ensemble. En pause, il rend sa place.

- Reste cachée, la musique continue (contrairement à la vidéo).
- Fermer, ou arrêt de force (`kill -9`, Système) : ampli éteint et file vidée ; dans le second cas, par le noyau, quand s'arrête le programme qui avait le son.
- Pendant `cc` ou un programme en plein écran : un silence, puis la suite exacte.

## 4. Vérifications

- Le son émis, relevé dans l'émulateur, comparé à un modèle Python pour chaque format et fréquence, au mot près . Balayage de fréquences à 44,1 kHz : tout ce qui n'est pas dans l'original reste sous −33 dB pour un son de 100 Hz à 5 kHz, et sous −28 dB jusqu'à 7 kHz.
- 60 s à 44,1 kHz stéréo avec Lune, Vague et Horloge : 0 coupure, à 494 et à 663 Ko/s. Aller ailleurs 200 fois au hasard. Fichiers fragmentés, coupés, abîmés.
- Processeur pris par la conversion : moins de 25 %.

## 5. Écarts et mesures (29/12/2026)

- **Repliement.** Moyenne exacte, pondérée, de 44 100 / 15 750 = 2,8 échantillons, chacun tenu constant pendant sa durée. Gain : sinc(*f* / 15 750) × sinc(*f* / 44 100), avec sinc(x) = sin(π x) / (π x) : −0,6 dB à 3 kHz, −5,9 dB à 9 kHz, −15,2 dB à 13 kHz (mesuré : −5,9 et −15,1). Un son de 9 kHz revient donc à 15,75 − 9 = 6,75 kHz, peu affaibli. Un vrai filtre coûterait plusieurs fois la conversion actuelle, pour une sortie de 8 bits : **choix gardé**. Pour le meilleur résultat, préparer le fichier sur le Mac en 15 750 Hz, mono.
- **Processeur**, à 44,1 kHz stéréo 16 bits : conversion 18 %, lecture de la microSD 23 à 27 %, dessin 3,5 %. La lecture attend chaque mot de la carte : il n'y a pas de transfert automatique dans le matériel.
- 62 s sans coupure avec Lune, Vague et Horloge, à 495, 535 et 646 Ko/s.
- Un saut va à une seconde entière et remet le tramage à zéro. Un fichier illisible arrête l'enchaînement. 160 `.WAV` au plus par dossier.
- Une vidéo finie mais encore ouverte garde le son : le lecteur le dit.
