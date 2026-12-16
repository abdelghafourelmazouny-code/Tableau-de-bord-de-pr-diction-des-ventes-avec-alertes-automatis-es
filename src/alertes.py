"""
Partie 5 : alertes automatisées par e-mail.

- Écart en % = (réel - prévu) / prévu × 100.
  Cas particuliers gérés :
  · prévu = 0 et réel = 0 -> écart = 0 (pas d'alerte) ;
  · prévu = 0 et réel > 0 -> écart infini -> alerte systématique,
    avec un message spécial (on ne divise pas par zéro).
- Alerte si |écart| dépasse un seuil réglable (30 % par défaut).
- Envoi par SMTP, identifiants lus dans le fichier .env (python-dotenv).
- Mode SIMULATION par défaut : tant que le .env n'est pas rempli (ou que la
  case simulation est cochée dans le dashboard), l'e-mail n'est pas envoyé,
  il est affiché dans le dashboard.
- Innovation 3 : l'e-mail contient un graphique (image kaleido), l'écart et
  une explication basée UNIQUEMENT sur les chiffres, sans inventer de cause.
"""

import os
import smtplib
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import pandas as pd
from dotenv import load_dotenv

# Lit le fichier .env s'il existe (sinon : rien ne casse, mode simulation).
load_dotenv()

SEUIL_PAR_DEFAUT = 30.0


def calculer_ecart_pct(reel, prevu):
    """Écart en % entre le réel et le prévu. Renvoie None si une valeur manque."""
    if pd.isna(reel) or pd.isna(prevu):
        return None
    if prevu == 0:
        # Convention : prévu = 0 et réel = 0 -> aucun écart.
        # prévu = 0 et réel non nul -> écart infini (alerte systématique).
        return 0.0 if reel == 0 else float("inf")
    return (reel - prevu) / prevu * 100.0


def formater_ecart(ecart_pct):
    """Met l'écart en forme pour l'affichage (gère le cas infini)."""
    if ecart_pct is None:
        return "indéterminé"
    if ecart_pct == float("inf"):
        return "+∞ (prévision à 0, réel non nul)"
    return f"{ecart_pct:+.1f} %"


def detecter_alertes(table_previsions, seuil=SEUIL_PAR_DEFAUT):
    """Détecte les alertes dans un tableau de prévisions.

    table_previsions : DataFrame avec les colonnes
    ['produit', 'date', 'réel', 'prévu'].
    Renvoie une liste de dictionnaires (une alerte par ligne qui dépasse).
    """
    alertes = []
    for _, ligne in table_previsions.iterrows():
        ecart = calculer_ecart_pct(ligne["réel"], ligne["prévu"])
        if ecart is None:
            continue
        depasse = (ecart == float("inf")) or (abs(ecart) > seuil)
        if depasse:
            alertes.append({
                "produit": ligne["produit"],
                "date": ligne["date"],
                "réel": float(ligne["réel"]),
                "prévu": float(ligne["prévu"]),
                "écart_pct": ecart,
                "seuil": seuil,
            })
    return alertes


def expliquer_alerte(alerte):
    """Innovation 3 : explication basée UNIQUEMENT sur les chiffres.

    On décrit l'écart observé, on ne suppose AUCUNE cause
    (pas de « c'est à cause du week-end » : on ne le sait pas).
    """
    ecart_txt = formater_ecart(alerte["écart_pct"])
    phrase = (
        f"Le {alerte['date'].date()}, le produit {alerte['produit']} a réalisé "
        f"un CA de {alerte['réel']:.2f} € alors que la prévision était de "
        f"{alerte['prévu']:.2f} € : écart de {ecart_txt}, au-delà du seuil "
        f"de {alerte['seuil']:.0f} %."
    )
    if alerte["écart_pct"] == float("inf"):
        phrase += (
            " La prévision valait 0 € : l'écart en % n'est pas calculable, "
            "l'alerte est déclenchée par précaution."
        )
    return phrase


def construire_corps_email(alertes, graphique_inclus=False):
    """Construit le corps HTML de l'e-mail d'alerte (liste + explications)."""
    items = "".join(f"<li>{expliquer_alerte(a)}</li>" for a in alertes)
    image_html = (
        '<p><img src="cid:graphique" alt="Graphique des ventes" width="850"></p>'
        if graphique_inclus else ""
    )
    return (
        "<html><body style='font-family: Arial, sans-serif;'>"
        "<h2>⚠️ Alerte écart ventes / prévisions</h2>"
        f"<p>{len(alertes)} alerte(s) détectée(s) :</p>"
        f"<ul>{items}</ul>"
        f"{image_html}"
        "<p style='color:#666;font-size:0.9em;'>Explication générée à partir des "
        "chiffres uniquement : aucune cause n'est supposée. "
        "E-mail automatique du tableau de bord de prévision des ventes.</p>"
        "</body></html>"
    )


def envoyer_email(sujet, corps_html, image_png=None, simulation=True):
    """Envoie l'e-mail en SMTP, ou le simule.

    Renvoie (mode, message) où mode vaut 'envoyé' ou 'simulation'.
    Le mode simulation est actif si :
    - l'utilisateur a coché la case simulation dans le dashboard, OU
    - le fichier .env est absent ou incomplet (aucune configuration requise
      pour que l'application fonctionne).
    """
    if simulation:
        return "simulation", (
            "Mode simulation : l'e-mail n'a PAS été envoyé. "
            "Décochez la case « Mode simulation » et remplissez le fichier .env "
            "pour un envoi réel."
        )

    hote = os.getenv("SMTP_HOST")
    utilisateur = os.getenv("SMTP_USER")
    mot_de_passe = os.getenv("SMTP_PASSWORD")
    destinataire = os.getenv("EMAIL_DESTINATAIRE")

    if not all([hote, utilisateur, mot_de_passe, destinataire]):
        return "simulation", (
            "Mode simulation forcé : le fichier .env est absent ou incomplet "
            "(variables SMTP_HOST, SMTP_USER, SMTP_PASSWORD, EMAIL_DESTINATAIRE). "
            "Aucun e-mail n'a été envoyé."
        )

    port = int(os.getenv("SMTP_PORT", "587"))

    message = MIMEMultipart("related")
    message["Subject"] = sujet
    message["From"] = utilisateur
    message["To"] = destinataire
    message.attach(MIMEText(corps_html, "html", "utf-8"))
    if image_png is not None:
        image = MIMEImage(image_png, name="graphique.png")
        image.add_header("Content-ID", "<graphique>")
        message.attach(image)

    with smtplib.SMTP(hote, port) as smtp:
        smtp.starttls()
        smtp.login(utilisateur, mot_de_passe)
        smtp.send_message(message)

    return "envoyé", f"E-mail envoyé à {destinataire}."
