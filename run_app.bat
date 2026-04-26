@echo off
echo Lancement de l'application Atlantem SAV Classifier v2 avec Gemini...
echo.

REM Vérifier si .env existe
if not exist ".env" (
    echo Fichier .env non trouvé!
    echo Copiez .env.example vers .env et configurez votre clé API Gemini.
    copy .env.example .env
    echo.
    echo Veuillez configurer .env avec votre clé API Gemini.
    echo Obtenez une clé gratuite sur: https://makersuite.google.com/app/apikey
    pause
    exit /b 1
)

REM Installer les dépendances si nécessaire
echo Installation des dépendances...
pip install -r requirements.txt

REM Lancer l'application Streamlit
echo.
echo Lancement de l'interface Streamlit...
python -m streamlit run app.py

pause