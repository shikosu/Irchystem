# Fiche d'essai : éteindre Irchystem, et les nouvelles touches du Terminal

Compte dix minutes. Mets d'abord les fichiers sur la microSD (mêmes commandes que [fiche_essai_terminal.md](fiche_essai_terminal.md) §0). Les bitstreams ne changent pas.

## 1. Les touches

Dans le Terminal, sans Entrée, tape `echo abcdef`.

| Fais | Attendu |
|---|---|
| Début, puis Fin | le curseur va juste après `irchystem>`, puis au bout |
| ← trois fois, puis Suppr | `echo abcef` : le `d`, sous le curseur, est parti |
| Fin, puis reste sur Retour arrière | un caractère, puis ça file, et ça s'arrête à `irchystem>` |

## 2. Éteindre par la commande

1. Tape `version`. **Attendu** : `noyau 0b01`. Sinon, les anciens fichiers sont encore sur la carte.
2. Tape `eteindre`. **Attendu** : tout se ferme, puis un écran bleu avec `Irchystem est arrêté.` et `Tu peux débrancher l'IM-1 ou retirer la microSD. S1 : redémarrer.`
3. Appuie sur S1. **Attendu** : Irchystem repart tout seul.

## 3. Éteindre avec un texte pas enregistré

1. Tape `edit essai.txt`, écris un mot, n'enregistre pas.
2. Clic droit sur le fond, `Éteindre` (tout en bas). **Attendu** : l'éditeur passe devant et demande `Enregistrer ? o / n / Échap`. Les autres fenêtres restent ouvertes.
3. Échap. **Attendu** : l'arrêt est annulé, tu peux continuer à écrire.
4. Refais `Éteindre` et réponds `o`. **Attendu** : l'écran d'arrêt.

## 4. Retirer la microSD

1. À l'écran d'arrêt, retire la microSD. Attends deux secondes et remets-la.
2. Appuie sur S1. **Attendu** : Irchystem repart.
3. Tape `cat essai.txt`. **Attendu** : ton mot est là. Puis `rm essai.txt`.

## 5. À me renvoyer

```
1) touches :
2) eteindre :            S1 repart :
3) l'éditeur demande :   Échap annule :     o puis arrêt :
4) microSD remise, S1 :  cat essai.txt :
5) quelque chose de lent ou de bizarre :
```

**Résultat du 26/12/2026** (Téo) : « tout marche, l'arrêt et les touches sont ok ».
