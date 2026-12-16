"""
Partie 6 : tests pytest.

Lancement (depuis la racine du projet) :  pytest tests/ -v

Tests couverts :
1. zéro justifié (ligne avec quantite = 0 -> CA = 0, pas NaN) ;
2. journée manquante (pas de ligne -> NaN, et anomalie signalée) ;
3. absence de fuite de données (shift(1) : jamais le jour prédit lui-même) ;
4. MAE (exclusion des jours manquants + nombre de jours évalués) ;
5. prévision comparée à un calcul fait entièrement à la main.
"""

import numpy as np
import pandas as pd
import pytest

from src.donnees import construire_ca_journalier, controler_donnees
from src.evaluation import mae
from src.previsions import prevoir_derniere_valeur, prevoir_moyenne_mobile


def serie_cafe_depuis_lignes(lignes):
    """Construit le CA journalier du produit Café à partir de lignes CSV simulées."""
    df = pd.DataFrame(lignes, columns=["date", "produit", "quantite", "prix_unitaire"])
    df_controle, anomalies = controler_donnees(df)
    ca_journalier = construire_ca_journalier(df_controle)
    return ca_journalier["Café"], anomalies


# ---------------------------------------------------------------------------
# Test 1 : un zéro JUSTIFIÉ (ligne présente, quantite = 0) compte comme 0
# ---------------------------------------------------------------------------

def test_zero_justifie_compte_comme_zero():
    lignes = [
        ("2025-01-01", "Café", 10, 2.0),   # CA = 20
        ("2025-01-02", "Café", 0, 2.0),    # zéro justifié : magasin ouvert, 0 vente
        ("2025-01-03", "Café", 5, 2.0),    # CA = 10
    ]
    serie, anomalies = serie_cafe_depuis_lignes(lignes)

    valeur = serie.loc[pd.Timestamp("2025-01-02")]
    assert valeur == 0.0
    assert not pd.isna(valeur)          # ce n'est PAS une journée manquante
    # Le zéro justifié est une ligne valide : aucune anomalie de quantité signalée.
    assert not any("Quantité invalide" in a for a in anomalies)


# ---------------------------------------------------------------------------
# Test 2 : une journée ABSENTE du CSV reste NaN et est signalée
# ---------------------------------------------------------------------------

def test_journee_manquante_reste_nan():
    lignes = [
        ("2025-01-01", "Café", 10, 2.0),
        # pas de ligne du tout le 2 janvier : journée non renseignée
        ("2025-01-03", "Café", 5, 2.0),
    ]
    serie, anomalies = serie_cafe_depuis_lignes(lignes)

    assert pd.isna(serie.loc[pd.Timestamp("2025-01-02")])
    # L'anomalie doit être signalée (pas corrigée en silence).
    assert any("Journée absente" in a for a in anomalies)


# ---------------------------------------------------------------------------
# Test 3 : aucune fuite de données (shift(1) avant tout calcul)
# ---------------------------------------------------------------------------

def test_pas_de_fuite_de_donnees():
    serie = pd.Series([10.0, 20.0, 30.0, 40.0])

    derniere_valeur = prevoir_derniere_valeur(serie)
    assert pd.isna(derniere_valeur.iloc[0])    # jour 1 : rien n'existe avant lui
    assert derniere_valeur.iloc[1] == 10.0     # jour 2 prédit avec le jour 1
    assert derniere_valeur.iloc[2] == 20.0
    assert derniere_valeur.iloc[3] == 30.0     # jamais la valeur du jour lui-même

    moyenne_mobile = prevoir_moyenne_mobile(serie)
    assert pd.isna(moyenne_mobile.iloc[0])     # pas assez de valeurs (< 3)
    assert pd.isna(moyenne_mobile.iloc[1])
    assert pd.isna(moyenne_mobile.iloc[2])
    # jour 4 : moyenne des jours 1 à 3 UNIQUEMENT (jamais le jour 4)
    assert moyenne_mobile.iloc[3] == pytest.approx((10 + 20 + 30) / 3)

    # Preuve supplémentaire : changer la vente du jour 4 ne change PAS
    # sa propre prévision (donc aucune fuite du jour prédit).
    serie_modifiee = serie.copy()
    serie_modifiee.iloc[3] = 999.0
    assert prevoir_derniere_valeur(serie_modifiee).iloc[3] == derniere_valeur.iloc[3]
    assert prevoir_moyenne_mobile(serie_modifiee).iloc[3] == moyenne_mobile.iloc[3]


# ---------------------------------------------------------------------------
# Test 4 : la MAE exclut les jours manquants et compte les jours évalués
# ---------------------------------------------------------------------------

def test_mae_exclut_les_jours_manquants():
    reel = pd.Series([10.0, np.nan, 20.0])     # le jour 2 est manquant
    prevu = pd.Series([12.0, 15.0, 16.0])

    resultat, nb_jours = mae(reel, prevu)

    # Seuls les jours 1 et 3 comptent : (|10-12| + |20-16|) / 2 = (2 + 4) / 2 = 3
    assert resultat == pytest.approx(3.0)
    assert nb_jours == 2


# ---------------------------------------------------------------------------
# Test 5 : prévision comparée à un calcul fait entièrement à la main
# ---------------------------------------------------------------------------

def test_prevision_calcul_a_la_main():
    # 8 jours de ventes connues ; on vérifie la prévision du jour 8 à la main.
    serie = pd.Series([10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0])

    # Moyenne mobile 7 jours du jour 8 = moyenne des jours 1 à 7
    # = (10+12+14+16+18+20+22) / 7 = 112 / 7 = 16.0
    moyenne_mobile = prevoir_moyenne_mobile(serie)
    attendu = (10 + 12 + 14 + 16 + 18 + 20 + 22) / 7
    assert moyenne_mobile.iloc[7] == pytest.approx(attendu)
    assert attendu == pytest.approx(16.0)

    # Dernière valeur du jour 8 = valeur du jour 7 = 22
    derniere_valeur = prevoir_derniere_valeur(serie)
    assert derniere_valeur.iloc[7] == pytest.approx(22.0)
