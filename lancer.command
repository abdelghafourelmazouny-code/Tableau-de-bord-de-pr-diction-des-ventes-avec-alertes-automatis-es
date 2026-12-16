#!/bin/bash
# Lancement du tableau de bord (Mac) : double-clic sur ce fichier.
cd "$(dirname "$0")"

# 1) Creer l'environnement virtuel s'il n'existe pas
if [ ! -d venv ]; then
    echo "Creation de l'environnement virtuel..."
    python3 -m venv venv
fi

# 2) Activer l'environnement et installer les dependances
source venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3) Generer les donnees si data/ventes.csv est absent
if [ ! -f data/ventes.csv ]; then
    echo "Generation des donnees..."
    python -m src.donnees
fi

# 4) Ouvrir le dashboard dans le navigateur (apres le demarrage du serveur)
(sleep 6 && open http://localhost:8501) &

# 5) Lancer le tableau de bord
python -m streamlit run app.py
