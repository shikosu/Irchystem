#!/usr/bin/env python3
"""modele.py : la logique du bureau telle que le CONTRAT la décrit (rapport 05 §1, §7), écrite sans le noyau : liste des fenêtres du fond vers l'avant,
une seule active, placement en cascade, clic = devant + active, déplacement, fermeture. Donne à ecran.image() ce qu'il faut pour refaire l'écran."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import ecran as E   # noqa: E402

BARRE, BORD = E.BARRE, E.BORD


class Fen:
    def __init__(self, prog, f, x, y, l, h, titre, ops):
        self.prog, self.f, self.x, self.y, self.l, self.h, self.titre = prog, f, x, y, l, h, titre
        self.ops = list(ops)            # ce qui est MONTRÉ à l'écran
        self.en_cours = list(ops)       # ce que le programme a dessiné (montré ou non)
        self.actif = False

    @property
    def cadre(self):
        return E.taille_cadre(self.l, self.h)

    def rect(self):
        w, h = self.cadre
        return (self.x, self.y, w, h)

    def zone0(self):
        return (self.x + BORD, self.y + BARRE)

    def bouton_menu(self):
        return (self.x + 14, self.y + 11)

    def point_barre(self):
        w, _ = self.cadre
        return (self.x + 56, self.y + 11)

    def contient(self, px, py):
        w, h = self.cadre
        return self.x <= px < self.x + w and self.y <= py < self.y + h

    def dans_zone(self, px, py):
        return self.x + BORD <= px < self.x + BORD + self.l and self.y + BARRE <= py < self.y + BARRE + self.h

    def dict(self):
        return dict(x=self.x, y=self.y, l=self.l, h=self.h, titre=self.titre, ops=self.ops, actif=self.actif)


class Bureau:
    def __init__(self, large=1280, haut=720):
        self.large, self.haut = large, haut
        self.fen = []                   # du fond vers l'avant
        self.suivant = (40, 40)
        self.souris = (0, 0)

    # ---- création : cascade §7 ----
    def creer(self, prog, f, titre, l, h, ops, activer=True):
        w, hh = E.taille_cadre(l, h)
        x, y = self.suivant
        if x + w > self.large or y + hh > self.haut:
            x, y = 40, 40
        self.suivant = (x + 24, y + 24)
        fen = Fen(prog, f, x, y, l, h, titre, ops)
        self.fen.append(fen)
        if activer:
            self.activer(fen)
        return fen

    def activer(self, fen):
        for g in self.fen:
            g.actif = False
        self.fen.remove(fen)
        self.fen.append(fen)
        fen.actif = True

    def fermer(self, fen, reactiver=True):
        self.fen.remove(fen)
        fen.actif = False
        if reactiver and self.fen:
            self.activer(self.fen[-1])

    def arriere(self, fen):
        """v0.7 « Mettre en arrière » : `fen` passe derrière toutes les autres ; la fenêtre la plus en avant devient active (si `fen` est seule, rien ne change)."""
        self.fen.remove(fen)
        self.fen.insert(0, fen)
        self.activer(self.fen[-1])

    def active(self):
        return next((g for g in self.fen if g.actif), None)

    def dessus(self, px, py):
        for g in reversed(self.fen):
            if g.contient(px, py):
                return g
        return None

    def par_prog(self, prog):
        return [g for g in self.fen if g.prog == prog]

    # ---- l'écran attendu ----
    def image(self, pointeur=True):
        return E.image([g.dict() for g in self.fen], self.souris, self.large, self.haut, pointeur)

    def image24(self, pointeur=True):
        return E.rgb(self.image(pointeur))
