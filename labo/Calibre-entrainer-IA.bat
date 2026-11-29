@echo off
chcp 65001 >nul
setlocal
title Calibre - entrainement de l IA
set PYTHONUTF8=1
set DOSSIER=%USERPROFILE%\projects\Calibre
echo.
echo ===== Calibre : entrainement de l IA qui decoupe les CV =====
echo.
echo [1/6] Verification de Git et Python...
git --version >nul 2>nul
if errorlevel 1 goto :installer_git
set "PY="
for %%V in (3.12 3.11 3.13 3.10) do if not defined PY (py -%%V -c "print(1)" >nul 2>nul && set "PY=py -%%V")
if not defined PY (python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>nul && set "PY=python")
if not defined PY goto :installer_python
echo Python utilise :
%PY% --version
echo.
echo [2/6] Recuperation du projet dans %DOSSIER% ...
if exist "%DOSSIER%\.git" (git -C "%DOSSIER%" pull) else (git clone https://github.com/ZeynZer/Calibre "%DOSSIER%")
if errorlevel 1 goto :erreur
cd /d "%DOSSIER%\labo"
echo.
echo [3/6] Environnement Python du labo...
if exist .venv\Scripts\python.exe (.venv\Scripts\python.exe -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" || rmdir /s /q .venv)
if not exist .venv %PY% -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip -q
echo.
echo [4/6] Installation de PyTorch pour la RTX 5060 - environ 3 Go, patience...
pip install torch --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto :erreur
pip install -r requirements.txt -q
if errorlevel 1 goto :erreur
python -c "import torch; print(\"Carte graphique detectee :\", torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"AUCUNE\")"
echo.
echo [5/6] Creation de 20 000 faux CV...
python generer_cv.py --nombre 20000
if errorlevel 1 goto :erreur
echo.
echo [6/6] Entrainement : 15 a 30 minutes. Laisse le PC branche et ne ferme pas cette fenetre.
python entrainer.py
if errorlevel 1 goto :erreur
echo.
echo ===== Termine ! =====
echo Resultats : %DOSSIER%\labo\resultats-entrainement.txt
echo Envoie ce fichier a Claude.
start "" notepad "%DOSSIER%\labo\resultats-entrainement.txt"
pause
exit /b

:installer_git
echo Git manque : installation...
winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements
echo Git installe. Ferme cette fenetre et relance ce fichier.
pause
exit /b

:installer_python
echo Python 3.10 a 3.13 manque : installation de Python 3.12...
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
echo Python installe. Ferme cette fenetre et relance ce fichier. Si ce message revient, redemarre le PC puis relance.
pause
exit /b

:erreur
echo.
echo ===== Une etape a echoue. Fais une capture de cette fenetre et envoie-la a Claude. =====
pause
exit /b 1
