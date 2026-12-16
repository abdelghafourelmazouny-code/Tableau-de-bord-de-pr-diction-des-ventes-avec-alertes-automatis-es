"""
Partie 1 : génération, chargement et contrôle qualité des données.

Conventions (documentées aussi dans le README) :
- Le fichier CSV contient une ligne par (date, produit) VENDU.
- Une ligne avec quantite = 0 signifie "magasin ouvert, aucune vente" :
  c'est un zéro JUSTIFIÉ, il compte comme 0.
- Une date absente du fichier est une journée NON RENSEIGNÉE : elle reste NaN.
- Chaque anomalie est signalée dans un rapport, jamais corrigée en silence.
"""

from pathlib import Path

import numpy as np
import pandas as pd

COLONNES = ["date", "produit", "quantite", "prix_unitaire"]
PRODUITS = ["Café", "Thé", "Chocolat"]
DONNEES_PAR_DEFAUT = "data/ventes.csv"


def est_entier(valeur):
    """Renvoie True si la valeur est un nombre entier (10 ou 10.0, mais pas 10.5)."""
    if pd.isna(valeur):
        return False
    return float(valeur) == int(float(valeur))


def date_lisible(valeur):
    """Met une date au format lisible pour les messages d'anomalie."""
    try:
        return pd.Timestamp(valeur).date()
    except Exception:
        return "?"


# ---------------------------------------------------------------------------
# Génération de données réalistes (si l'utilisateur ne fournit pas de fichier)
# ---------------------------------------------------------------------------

def generer_donnees(graine=42, nb_jours=90):
    """Génère des ventes réalistes sur 90 jours pour 3 produits.

    Modèle simple : quantité de base + tendance à la hausse
    + plus de ventes le week-end + un peu de bruit aléatoire (graine fixe
    pour que le résultat soit toujours le même).
    On y ajoute volontairement quelques anomalies pour tester les contrôles.
    """
    rng = np.random.default_rng(graine)
    dates = pd.date_range("2025-01-01", periods=nb_jours, freq="D")
    base_ventes = {"Café": (25, 2.50), "Thé": (18, 3.00), "Chocolat": (12, 3.50)}

    lignes = []
    for numero_jour, date in enumerate(dates):
        for produit, (quantite_base, prix) in base_ventes.items():
            tendance = 1.0 + 0.3 * numero_jour / nb_jours   # +30 % de demande sur 90 jours
            effet_weekend = 1.35 if date.day_of_week >= 5 else 1.0
            quantite = int(max(0, rng.normal(quantite_base * tendance * effet_weekend, 4)))
            # Le fichier ne liste que les produits réellement vendus ce jour-là :
            # si la quantité simulée vaut 0, on n'écrit pas de ligne (journée NaN).
            if quantite > 0:
                lignes.append({
                    "date": date.date().isoformat(),
                    "produit": produit,
                    "quantite": quantite,
                    "prix_unitaire": prix,
                })

    df = pd.DataFrame(lignes, columns=COLONNES)

    # ------- Anomalies VOLONTAIRES (pour que les contrôles aient quelque chose à voir) -------

    # 1) Zéro justifié : rupture de stock du café, mais magasin ouvert.
    #    -> ligne avec quantite = 0 : le CA de ce jour vaut 0 (pas NaN).
    masque = (df["date"] == dates[9].date().isoformat()) & (df["produit"] == "Café")
    df.loc[masque, "quantite"] = 0

    # 2) Quantité négative : erreur de saisie.
    masque = (df["date"] == dates[20].date().isoformat()) & (df["produit"] == "Thé")
    df.loc[masque, "quantite"] = -5

    # 3) Prix nul : prix oublié à la saisie.
    masque = (df["date"] == dates[40].date().isoformat()) & (df["produit"] == "Chocolat")
    df.loc[masque, "prix_unitaire"] = 0.0

    # 4) Ligne dupliquée : la même vente saisie deux fois.
    ligne_dupliquee = df[
        (df["date"] == dates[55].date().isoformat()) & (df["produit"] == "Café")
    ].copy()
    df = pd.concat([df, ligne_dupliquee], ignore_index=True)

    # 5) Journées absentes : aucune ligne pour le chocolat ces deux jours-là
    #    (fichier non mis à jour) -> la journée restera NaN, pas 0.
    jours_absents = [dates[30].date().isoformat(), dates[31].date().isoformat()]
    masque = df["date"].isin(jours_absents) & (df["produit"] == "Chocolat")
    df = df[~masque].reset_index(drop=True)

    # 6) Date au mauvais format.
    masque = (df["date"] == dates[60].date().isoformat()) & (df["produit"] == "Thé")
    df.loc[masque, "date"] = "60/01/2025"

    return df


def sauvegarder_donnees(chemin=DONNEES_PAR_DEFAUT, graine=42):
    """Génère les données et les écrit dans un CSV (crée le dossier data/ si besoin)."""
    df = generer_donnees(graine=graine)
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(chemin, index=False)
    return chemin


def charger_donnees(chemin=DONNEES_PAR_DEFAUT):
    """Charge le CSV ; s'il n'existe pas, on le génère (première exécution)."""
    if not Path(chemin).exists():
        sauvegarder_donnees(chemin)
    return pd.read_csv(chemin)


# ---------------------------------------------------------------------------
# Contrôle qualité : on SIGNALE chaque anomalie, on ne corrige rien en silence
# ---------------------------------------------------------------------------

def controler_donnees(df):
    """Vérifie les données et renvoie (df_enrichi, liste_d_anomalies).

    - dates illisibles, doublons, quantités invalides (non entières ou < 0),
      prix <= 0 : la ligne est marquée ca_valide = False (exclue du CA)
      et signalée dans la liste des anomalies ;
    - journées sans aucune ligne pour un produit : signalées "non renseignées"
      (elles deviendront NaN, pas 0) ;
    - les lignes valides gardent ca_valide = True.
    """
    df = df.copy()
    anomalies = []

    # 1) Format des dates
    dates_brutes = df["date"].astype(str)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    dates_invalides = df["date"].isna()
    for i in df.index[dates_invalides]:
        anomalies.append(
            f"Date illisible « {dates_brutes[i]} » (ligne {i + 2} du CSV) : ligne exclue du calcul."
        )

    # 2) Doublons : même date + même produit. On garde la première occurrence,
    #    les suivantes sont signalées (et exclues du CA pour ne pas compter 2 fois).
    dupliquees = df.duplicated(subset=["date", "produit"], keep="first") & df["date"].notna()
    for i in df.index[dupliquees]:
        anomalies.append(
            f"Ligne dupliquée le {date_lisible(df.loc[i, 'date'])} "
            f"pour {df.loc[i, 'produit']} : seule la première occurrence est gardée."
        )

    # 3) Quantités : doivent être entières et >= 0 (un zéro justifié est valide).
    def quantite_invalide(quantite):
        if pd.isna(quantite) or not est_entier(quantite):
            return True
        return float(quantite) < 0

    mauvaise_quantite = df["quantite"].apply(quantite_invalide)
    for i in df.index[mauvaise_quantite]:
        anomalies.append(
            f"Quantité invalide « {df.loc[i, 'quantite']} » le "
            f"{date_lisible(df.loc[i, 'date'])} pour {df.loc[i, 'produit']} : ligne exclue."
        )

    # 4) Prix : doivent être strictement positifs.
    mauvais_prix = df["prix_unitaire"].apply(lambda p: pd.isna(p) or float(p) <= 0)
    for i in df.index[mauvais_prix]:
        anomalies.append(
            f"Prix invalide « {df.loc[i, 'prix_unitaire']} » le "
            f"{date_lisible(df.loc[i, 'date'])} pour {df.loc[i, 'produit']} : ligne exclue."
        )

    # 5) Journées absentes : dates attendues (du min au max) moins dates présentes.
    dates_presentes = df["date"].dropna()
    if not dates_presentes.empty:
        toutes_dates = pd.date_range(dates_presentes.min(), dates_presentes.max(), freq="D")
        for produit in df["produit"].dropna().unique():
            presentes = set(df.loc[df["produit"] == produit, "date"].dropna())
            for date_attendue in toutes_dates:
                if date_attendue not in presentes:
                    anomalies.append(
                        f"Journée absente pour {produit} le {date_attendue.date()} : "
                        "comptée comme non renseignée (NaN, pas 0)."
                    )

    # Marquage final des lignes utilisables pour le calcul du CA
    df["ca_valide"] = ~(dates_invalides | dupliquees | mauvaise_quantite | mauvais_prix)
    return df, anomalies


def construire_ca_journalier(df):
    """Construit le CA journalier par produit (DataFrame : dates en index, produits en colonnes).

    CA journalier = somme (quantite × prix_unitaire) des lignes valides du jour.
    - journée avec une ligne quantite = 0  -> 0 (zéro justifié) ;
    - journée sans ligne                    -> NaN (non renseignée) ;
    - lignes invalides (anomalies)          -> exclues du CA.
    """
    valide = df[df["ca_valide"]].copy()
    valide["ca"] = valide["quantite"] * valide["prix_unitaire"]
    pivot = valide.pivot_table(index="date", columns="produit", values="ca", aggfunc="sum")
    # On réindexe sur toutes les dates pour faire apparaître les journées absentes en NaN.
    toutes_dates = pd.date_range(pivot.index.min(), pivot.index.max(), freq="D")
    return pivot.reindex(toutes_dates)


def score_qualite(df, anomalies):
    """Innovation 4 : score de qualité des données + liste des anomalies.

    Score simple : pourcentage de lignes sans aucun problème (ca_valide = True).
    """
    total = len(df)
    valides = int(df["ca_valide"].sum())
    score = 100.0 * valides / total if total else 100.0
    return score, anomalies


if __name__ == "__main__":
    # Permet de générer le fichier de données avec :  python -m src.donnees
    chemin_cree = sauvegarder_donnees()
    print(f"Données générées dans {chemin_cree}")
