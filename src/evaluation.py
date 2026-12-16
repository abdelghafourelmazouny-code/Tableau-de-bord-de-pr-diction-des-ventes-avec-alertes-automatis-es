"""
Partie 3 : évaluation chronologique (sans mélange).

Découpage des 90 jours, dans l'ordre chronologique :
- jours 63 à 76 : VALIDATION -> sert à CHOISIR la meilleure méthode ;
- jours 77 à 90 : TEST       -> sert à mesurer la MAE FINALE.

Prévision à un jour : pour prédire le jour J, chaque jour peut utiliser les
ventes réelles des jours précédents (< J). C'est exactement ce que garantit
le shift(1) de src/previsions.py : aucune fuite de données.

Les jours manquants (NaN au réel ou à la prévision) sont EXCLUS de la MAE,
et le nombre de jours réellement évalués est renvoyé à côté.
"""

import numpy as np
import pandas as pd

from src.previsions import PREVISIONS

JOUR_DEBUT_VALIDATION = 63   # premier jour de la validation (numérotation base 1)
JOUR_DEBUT_TEST = 77         # premier jour du test (numérotation base 1)


def mae(reel, prevu):
    """Renvoie (MAE, nombre de jours évalués). Les NaN sont exclus des deux."""
    comparaison = pd.DataFrame({"reel": reel, "prevu": prevu}).dropna()
    if comparaison.empty:
        return float("nan"), 0
    erreurs = (comparaison["reel"] - comparaison["prevu"]).abs()
    return float(erreurs.mean()), len(comparaison)


def evaluer_sur_periode(serie, nom_methode, jour_debut, jour_fin):
    """MAE d'une méthode sur les jours [jour_debut, jour_fin] (base 1, inclus).

    Les prévisions utilisées viennent de PREVISIONS[nom_methode], qui
    n'utilisent jamais le jour prédit ni un jour futur (shift(1)).
    """
    previsions = PREVISIONS[nom_methode](serie)
    reel = serie.iloc[jour_debut - 1: jour_fin]
    prevu = previsions.iloc[jour_debut - 1: jour_fin]
    return mae(reel, prevu)


def comparer_methodes(ca_par_produit):
    """Tableau comparatif par produit.

    Pour chaque produit et chaque méthode :
    - MAE sur la VALIDATION (jours 63-76) -> sert au choix de la méthode ;
    - MAE sur le TEST (jours 77-90)       -> MAE finale, jamais utilisée pour choisir ;
    - nombre de jours évalués au test (les jours manquants sont exclus).

    Innovation 1 : la « Méthode retenue » est décidée UNIQUEMENT sur la
    validation, jamais sur le test.
    """
    lignes = []
    for produit in ca_par_produit.columns:
        serie = ca_par_produit[produit]
        ligne = {"produit": produit}
        meilleure_methode = None
        meilleure_mae_validation = float("inf")

        for nom_methode in PREVISIONS:
            mae_validation, _ = evaluer_sur_periode(
                serie, nom_methode, JOUR_DEBUT_VALIDATION, JOUR_DEBUT_TEST - 1
            )
            mae_test, jours_test = evaluer_sur_periode(
                serie, nom_methode, JOUR_DEBUT_TEST, len(serie)
            )
            ligne[f"MAE validation ({nom_methode})"] = round(mae_validation, 2)
            ligne[f"MAE test ({nom_methode})"] = round(mae_test, 2)
            ligne[f"Jours évalués au test ({nom_methode})"] = jours_test
            if not np.isnan(mae_validation) and mae_validation < meilleure_mae_validation:
                meilleure_mae_validation = mae_validation
                meilleure_methode = nom_methode

        ligne["Méthode retenue"] = meilleure_methode
        lignes.append(ligne)

    return pd.DataFrame(lignes).set_index("produit")
