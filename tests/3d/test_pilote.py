#!/usr/bin/env python3
"""test_pilote.py : le pilote de lune.py dans un petit monde aux chiffres du contrat 07 v0.2 §3 (g = 0,89 unité/s², poussée 2,5 g, 30 pas par seconde, 1 000 de
carburant, 1 par pas, départ à 400) : il doit se poser (vitesse de chute < 2 à l'arrivée) avec du carburant. Les nombres du tableau de bord sont des entiers :
essai avec trois façons de les arrondir, et une lecture par pas ou une lecture sur deux."""
import math
import os
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import lune as LU      # noqa: E402

bad = []


def check(nom, ok, det=''):
    print(('OK   ' if ok else 'ECHEC'), nom, '' if ok else det)
    if not ok:
        bad.append(nom)


def monde(arrondi, lire_tous=1, alt0=400.0, g=0.89, poussee=2.5, carb=1000):
    p = LU.Pilote()
    alt, v, fuel, pousse = alt0, 0.0, carb, False          # v : vitesse vers le haut (unités/s)
    dt = 1 / 30.0
    for k in range(5000):
        if k % lire_tous == 0:
            pousse = p.pousser(int(arrondi(max(alt, 0))), int(arrondi(v)) if arrondi is not math.floor else int(math.trunc(v)))
        a = -g
        if pousse and fuel > 0:
            a += poussee * g
            fuel -= 1
        v += a * dt
        alt += v * dt
        if alt <= 0:
            return v, k, fuel
    return None, 5000, fuel


for nom, arr in (('arrondi', lambda x: round(x)), ('tronqué', lambda x: math.trunc(x)), ('plancher', math.floor)):
    for lt in (1, 2):
        for alt0 in (400.0, 385.0, 410.0):
            v, k, f = monde(arr, lt, alt0)
            check('pilote : départ %d, affichage %s, une lecture sur %d : posé à la vitesse %.2f (> −2) en %.1f s, carburant restant %d' % (alt0, nom, lt, v if v is not None else 99, k / 30.0, f),
                  v is not None and v > -2 and f > 0, '%s %s' % (v, f))
sys.exit(1 if bad else 0)
