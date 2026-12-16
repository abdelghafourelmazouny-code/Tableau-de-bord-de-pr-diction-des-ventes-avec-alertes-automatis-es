"""
Partie 2 : prévisions par produit.

Règle anti-fuite (la plus importante du projet) :
on ne JAMAIS utiliser la vente du jour prédit ni celle d'un jour futur.
Pour cela on décale la série d'un jour avec shift(1) AVANT tout calcul.

Règle en cas de NaN dans la fenêtre (choix simple, documenté dans le README) :
- Dernière valeur : on renvoie la dernière valeur connue AVANT le jour prédit
  (shift(1) puis ffill). S'il n'y en a aucune, la prévision est NaN.
- Moyenne mobile 7 jours : la moyenne est calculée sur les jours CONNUS de la
  fenêtre, à condition qu'il y en ait au moins 3 (min_periods = 3).
  Moins de 3 jours connus -> prévision NaN : on préfère ne rien prévoir
  plutôt qu'une moyenne basée sur trop peu de données.
"""

import pandas as pd

FENETRE = 7          # taille de la fenêtre de la moyenne mobile (en jours)
MIN_PERIODES = 3     # minimum de valeurs connues dans la fenêtre pour prévoir


def prevoir_derniere_valeur(serie):
    """Prévision = dernière valeur connue avant le jour prédit.

    serie.shift(1) : le jour J reçoit la valeur du jour J-1 (jamais la sienne).
    .ffill() : si le jour J-1 est NaN, on remonte à la dernière valeur connue.
    """
    return serie.shift(1).ffill()


def prevoir_moyenne_mobile(serie, fenetre=FENETRE, min_periodes=MIN_PERIODES):
    """Prévision = moyenne des `fenetre` jours précédents (shift(1) AVANT rolling).

    min_periods = min_periodes : si la fenêtre contient moins de 3 valeurs
    connues (les NaN ne comptent pas), le résultat est NaN.
    """
    return serie.shift(1).rolling(window=fenetre, min_periods=min_periodes).mean()


# Les deux méthodes disponibles, pour le dashboard et l'évaluation.
PREVISIONS = {
    "Dernière valeur": prevoir_derniere_valeur,
    "Moyenne mobile 7 jours": prevoir_moyenne_mobile,
}
