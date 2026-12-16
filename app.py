"""
Partie 4 : tableau de bord Streamlit (+ innovations 1 à 4).

Lancement :  streamlit run app.py
ou simplement un double-clic sur lancer.bat (Windows) / lancer.command (Mac).

Filtres : produit, période, méthode de prévision, seuil d'alerte.
Graphique Plotly : ventes réelles et les deux prévisions.
Indicateurs : CA total, MAE (test), nombre d'alertes, score qualité.
Export CSV du comparatif par produit.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import sympy as sp

from src.alertes import (
    SEUIL_PAR_DEFAUT,
    construire_corps_email,
    detecter_alertes,
    envoyer_email,
    formater_ecart,
)
from src.donnees import (
    DONNEES_PAR_DEFAUT,
    charger_donnees,
    construire_ca_journalier,
    controler_donnees,
    score_qualite,
)
from src.evaluation import (
    JOUR_DEBUT_TEST,
    JOUR_DEBUT_VALIDATION,
    comparer_methodes,
    evaluer_sur_periode,
)
from src.previsions import PREVISIONS

st.set_page_config(page_title="Prévision des ventes", page_icon="📈", layout="wide")

COULEURS = {"Café": "#8B4513", "Thé": "#2E8B57", "Chocolat": "#D2691E"}


# ---------------------------------------------------------------------------
# Chargement (mis en cache pour ne pas relire le CSV à chaque interaction)
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Chargement et contrôle des données...")
def charger_donnees_controlees(chemin=DONNEES_PAR_DEFAUT):
    df_brut = charger_donnees(chemin)          # génère le CSV s'il n'existe pas
    df_controle, anomalies = controler_donnees(df_brut)
    ca_journalier = construire_ca_journalier(df_controle)
    return df_controle, anomalies, ca_journalier


def construire_graphique(ca, produit_choisi, methodes_par_produit):
    """Graphique Plotly : ventes réelles (traits pleins) et prévisions (pointillés)."""
    fig = go.Figure()
    produits = list(ca.columns) if produit_choisi == "Tous les produits" else [produit_choisi]

    for produit in produits:
        serie = ca[produit]
        fig.add_trace(go.Scatter(
            x=serie.index, y=serie.values, mode="lines",
            name=f"{produit} — réel",
            line=dict(color=COULEURS.get(produit, "gray")),
        ))
        # Un seul produit : on montre les DEUX prévisions pour comparer.
        # Tous les produits : on montre la méthode retenue pour chacun.
        methodes = list(PREVISIONS) if produit_choisi != "Tous les produits" \
            else [methodes_par_produit[produit]]
        for nom_methode in methodes:
            previsions = PREVISIONS[nom_methode](serie)
            fig.add_trace(go.Scatter(
                x=previsions.index, y=previsions.values, mode="lines",
                name=f"{produit} — prévu ({nom_methode})",
                line=dict(color=COULEURS.get(produit, "gray"), dash="dot"),
            ))

    if len(ca.index) >= JOUR_DEBUT_TEST:
        fig.add_vline(x=ca.index[JOUR_DEBUT_VALIDATION - 1], line_dash="dash",
                      line_color="orange", annotation_text="validation (63-76)")
        fig.add_vline(x=ca.index[JOUR_DEBUT_TEST - 1], line_dash="dash",
                      line_color="red", annotation_text="test (77-90)")

    fig.update_layout(
        title="CA journalier : ventes réelles et prévisions (€)",
        xaxis_title="Date", yaxis_title="CA (€)",
        hovermode="x unified", height=480,
    )
    return fig


def image_graphique_png(fig):
    """Innovation 3 : le graphique en PNG pour l'e-mail (nécessite kaleido).

    Si kaleido n'est pas disponible, on renvoie None : l'e-mail partira
    sans image, mais il partira quand même.
    """
    try:
        return fig.to_image(format="png", width=900, height=450, scale=2)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Innovation 2 : « Montre-moi le calcul » avec SymPy
# ---------------------------------------------------------------------------

def afficher_calcul_ecart(reel, prevu):
    """Affiche la formule de l'écart % avec SymPy, puis les valeurs substituées."""
    R, P = sp.symbols("R P", real=True)
    formule = (R - P) / P * 100

    st.latex(r"\text{écart en \%} = \frac{R - P}{P} \times 100")
    st.caption("R = CA réel, P = CA prévu")

    reel_txt = f"{reel:.2f}".rstrip("0").rstrip(".")
    prevu_txt = f"{prevu:.2f}".rstrip("0").rstrip(".")
    st.markdown("On remplace R et P par les vraies valeurs :")
    st.latex(f"= \\frac{{{reel_txt} - ({prevu_txt})}}{{{prevu_txt}}} \\times 100")

    # SymPy calcule le résultat exact (fraction), puis on donne la valeur décimale.
    resultat = formule.subs({R: sp.Rational(str(round(reel, 2))),
                             P: sp.Rational(str(round(prevu, 2)))})
    st.latex(f"= {sp.latex(resultat)} \\;\\%")
    st.latex(f"\\approx {float(resultat):.2f} \\;\\%")


def afficher_calcul_prevision(serie, date_choisie, methode):
    """Montre d'où vient la prévision du jour choisi (aucun chiffre magique)."""
    position = serie.index.get_loc(date_choisie)
    jours_precedents = serie.iloc[max(0, position - 7):position]

    if methode == "Dernière valeur":
        derniere_connue = serie.iloc[:position].last_valid_index()
        if derniere_connue is None:
            st.info("Aucune valeur connue avant ce jour : prévision indisponible (NaN).")
        else:
            valeur = serie.loc[derniere_connue]
            st.markdown(
                f"**Dernière valeur** : on prend la dernière valeur connue avant le "
                f"{date_choisie.date()}, c'est-à-dire le **{derniere_connue.date()}** "
                f"→ prévision = **{valeur:.2f} €**."
            )
    else:
        st.markdown("**Moyenne mobile 7 jours** : on fait la moyenne des 7 jours "
                    "précédents (shift(1) : jamais le jour prédit lui-même).")
        detail = ", ".join(
            f"{d.date()} : {'NaN (absent)' if pd.isna(v) else f'{v:.2f} €'}"
            for d, v in jours_precedents.items()
        )
        st.markdown(f"Fenêtre : {detail}")
        connues = jours_precedents.dropna()
        if len(connues) < 3:
            st.info(f"Seules {len(connues)} valeurs connues dans la fenêtre "
                    f"(minimum 3 requis) → prévision = NaN (non calculée).")
        else:
            st.markdown(
                f"Moyenne des **{len(connues)}** valeurs connues : "
                f"({' + '.join(f'{v:.2f}' for v in connues)}) / {len(connues)} "
                f"= **{connues.mean():.2f} €**."
            )


# ===========================================================================
# Application
# ===========================================================================

st.title("📈 Tableau de bord — prévision des ventes")
st.caption("Données : data/ventes.csv (généré automatiquement à la première exécution).")

df_controle, anomalies, ca = charger_donnees_controlees()

# ----------------------------- Filtres (barre latérale) --------------------
with st.sidebar:
    st.header("🔎 Filtres")
    produit_choisi = st.selectbox("Produit", ["Tous les produits"] + list(ca.columns))

    date_min, date_max = ca.index.min().date(), ca.index.max().date()
    periode = st.date_input(
        "Période affichée",
        value=(date_min, min(date_max, date_min + pd.Timedelta(days=29))),
        min_value=date_min, max_value=date_max,
    )
    if isinstance(periode, tuple):
        debut_periode, fin_periode = periode[0], periode[-1]
    else:
        debut_periode = fin_periode = periode
    masque_periode = (ca.index.date >= debut_periode) & (ca.index.date <= fin_periode)

    methode_choisie = st.selectbox(
        "Méthode de prévision",
        list(PREVISIONS) + ["Automatique (choisie sur la validation)"],
    )

    st.divider()
    st.header("🚨 Alertes")
    seuil = st.number_input("Seuil d'écart (%)", min_value=1.0, max_value=200.0,
                            value=SEUIL_PAR_DEFAUT, step=5.0)
    mode_simulation = st.checkbox("Mode simulation (aucun e-mail envoyé)", value=True)
    st.caption("Pour un envoi réel : remplissez le fichier .env "
               "(voir .env.example) et décochez la simulation.")

# --------------------- Méthode par produit (innovation 1) ------------------
if methode_choisie.startswith("Automatique"):
    comparatif = comparer_methodes(ca)
    methodes_par_produit = comparatif["Méthode retenue"].to_dict()
else:
    comparatif = comparer_methodes(ca)
    methodes_par_produit = {produit: methode_choisie for produit in ca.columns}

produits_affiches = list(ca.columns) if produit_choisi == "Tous les produits" else [produit_choisi]

# ----------------------------- Indicateurs ---------------------------------
ca_filtre = ca.loc[masque_periode, produits_affiches]
ca_total = float(ca_filtre.sum(skipna=True).sum())

maes_test = []
for produit in produits_affiches:
    mae_produit, _ = evaluer_sur_periode(
        ca[produit], methodes_par_produit[produit], JOUR_DEBUT_TEST, len(ca)
    )
    if not np.isnan(mae_produit):
        maes_test.append(mae_produit)
mae_test = float(np.mean(maes_test)) if maes_test else float("nan")

score, anomalies = score_qualite(df_controle, anomalies)

col1, col2, col3, col4 = st.columns(4)
col1.metric("CA total (période)", f"{ca_total:,.2f} €".replace(",", " "))
col2.metric("MAE test (jours 77-90)",
            f"{mae_test:.2f} €" if not np.isnan(mae_test) else "—")
col3.metric("Score qualité des données", f"{score:.1f} %")
col4.metric("Nombre d'alertes (période)", "calculé plus bas ⬇️")

# ----------------------------- Graphique -----------------------------------
st.plotly_chart(
    construire_graphique(ca_filtre, produit_choisi, methodes_par_produit),
    use_container_width=True,
)

# ----------------------------- Alertes -------------------------------------
st.header("🚨 Alertes d'écart")

lignes_previsions = []
for produit in produits_affiches:
    serie = ca[produit]
    previsions = PREVISIONS[methodes_par_produit[produit]](serie)
    for date_jour in ca.index[masque_periode]:
        lignes_previsions.append({
            "produit": produit,
            "date": date_jour,
            "réel": serie.loc[date_jour],
            "prévu": previsions.loc[date_jour],
        })
table_previsions = pd.DataFrame(lignes_previsions)
alertes = detecter_alertes(table_previsions, seuil=seuil)

if not alertes:
    st.success(f"Aucune alerte : tous les écarts de la période sont ≤ {seuil:.0f} %.")
else:
    tableau_alertes = pd.DataFrame([{
        "Produit": a["produit"],
        "Date": a["date"].date(),
        "CA réel (€)": round(a["réel"], 2),
        "CA prévu (€)": round(a["prévu"], 2),
        "Écart": formater_ecart(a["écart_pct"]),
    } for a in alertes])
    st.dataframe(tableau_alertes, use_container_width=True, hide_index=True)

    with st.expander("✉️ Prévisualiser et envoyer l'e-mail d'alerte"):
        corps_email = construire_corps_email(
            alertes, graphique_inclus=(image_graphique_png is not None)
        )
        st.markdown(corps_email, unsafe_allow_html=True)

        if st.button("Envoyer l'e-mail d'alerte"):
            # Anti-doublon : on note en session les alertes déjà signalées,
            # pour ne jamais renvoyer le même e-mail au rechargement de la page.
            deja_envoyees = st.session_state.setdefault("alertes_envoyees", set())
            nouvelles = [
                a for a in alertes
                if f"{a['produit']}|{a['date'].date()}" not in deja_envoyees
            ]
            if not nouvelles:
                st.info("Aucune nouvelle alerte à envoyer : celles déjà signalées "
                        "pendant cette session ne sont pas renvoyées (anti-doublon).")
            else:
                image_png = image_graphique_png(
                    construire_graphique(ca_filtre, produit_choisi, methodes_par_produit)
                )
                corps = construire_corps_email(nouvelles, graphique_inclus=image_png is not None)
                mode, message = envoyer_email(
                    "Alerte ventes : écarts anormaux détectés",
                    corps, image_png, simulation=mode_simulation,
                )
                deja_envoyees.update(
                    f"{a['produit']}|{a['date'].date()}" for a in nouvelles
                )
                if mode == "envoyé":
                    st.success(message)
                else:
                    st.warning(message)

        if st.button("Réinitialiser la mémoire des alertes envoyées"):
            st.session_state.pop("alertes_envoyees", None)
            st.info("Mémoire réinitialisée : les alertes pourront être renvoyées.")

# ----------------------------- Comparatif par produit ----------------------
st.header("📊 Comparatif des méthodes par produit")
st.caption("La méthode retenue est choisie sur la VALIDATION (jours 63-76), "
           "jamais sur le test.")
st.dataframe(comparatif, use_container_width=True)

csv_comparatif = comparatif.to_csv().encode("utf-8-sig")
st.download_button(
    "⬇️ Exporter le comparatif en CSV",
    data=csv_comparatif,
    file_name="comparatif_par_produit.csv",
    mime="text/csv",
)

# ----------------------------- Innovation 2 : Montre-moi le calcul ---------
st.header("🧮 Montre-moi le calcul")
st.caption("La formule, les vraies valeurs substituées et le résultat détaillé.")

col_cal1, col_cal2, col_cal3 = st.columns(3)
with col_cal1:
    produit_calcul = st.selectbox("Produit", list(ca.columns), key="calcul_produit")
with col_cal2:
    date_calcul = st.selectbox("Date", [d.date() for d in ca.index], key="calcul_date")
with col_cal3:
    methode_calcul = st.selectbox("Méthode", list(PREVISIONS), key="calcul_methode")

serie_calcul = ca[produit_calcul]
date_index_calcul = pd.Timestamp(date_calcul)
reel_calcul = serie_calcul.loc[date_index_calcul]
prevu_calcul = PREVISIONS[methode_calcul](serie_calcul).loc[date_index_calcul]

with st.expander("1) D'où vient la prévision ?"):
    afficher_calcul_prevision(serie_calcul, date_index_calcul, methode_calcul)

with st.expander("2) Calcul de l'écart avec SymPy", expanded=True):
    if pd.isna(reel_calcul) or pd.isna(prevu_calcul):
        st.info("Calcul impossible : la valeur réelle ou la prévision est manquante "
                "(NaN) pour cette date (journée non renseignée).")
    else:
        afficher_calcul_ecart(float(reel_calcul), float(prevu_calcul))
        ecart_calcule = (
            (reel_calcul - prevu_calcul) / prevu_calcul * 100 if prevu_calcul != 0
            else (0.0 if reel_calcul == 0 else float("inf"))
        )
        st.markdown(f"Écart arrondi affiché dans les alertes : "
                    f"**{formater_ecart(ecart_calcule)}**")
        if abs(ecart_calcule) > seuil:
            st.error(f"Au-delà du seuil de {seuil:.0f} % → ce jour génère une alerte.")
        else:
            st.success(f"Sous le seuil de {seuil:.0f} % → pas d'alerte pour ce jour.")

# ----------------------------- Innovation 4 : qualité des données ----------
st.header("🧪 Qualité des données")
st.metric("Score de qualité", f"{score:.1f} %",
          help="Pourcentage de lignes du CSV sans aucun problème.")
with st.expander(f"Liste des anomalies détectées ({len(anomalies)}) — "
                 "signalées, jamais corrigées en silence"):
    for anomalie in anomalies:
        st.markdown(f"- {anomalie}")
