@echo off
rem Lancement du tableau de bord (Windows) : double-clic sur ce fichier.
cd /d "%~dp0"

rem 1) Creer l'environnement virtuel s'il n'existe pas
if not exist venv (
    echo Creation de l'environnement virtuel...
    python -m venv venv
)

rem 2) Activer l'environnement et installer les dependances
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

rem 3) Generer les donnees si data\ventes.csv est absent
if not exist data\ventes.csv (
    echo Generation des donnees...
    python -m src.donnees
)

rem 4) Ouvrir le dashboard dans le navigateur (apres le demarrage du serveur)
start "" cmd /c "timeout /t 6 /nobreak >nul && start http://localhost:8501"

rem 5) Lancer le tableau de bord
python -m streamlit run app.py
