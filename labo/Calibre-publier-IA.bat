@echo off
chcp 65001 >nul
setlocal
title Calibre - mise en ligne de l IA
set PYTHONUTF8=1
set DOSSIER=%USERPROFILE%\projects\Calibre
echo.
echo ===== Calibre : conversion de l IA pour le navigateur et mise en ligne =====
echo.
if not exist "%DOSSIER%\labo\modele-calibre\config.json" (echo Aucun modele entraine trouve. Lance d abord Calibre-entrainer-IA.bat. & pause & exit /b 1)
cd /d "%DOSSIER%"
echo [1/4] Mise a jour du projet...
git pull
if errorlevel 1 goto :erreur
cd labo
echo.
echo [2/4] Outils de conversion...
.venv\Scripts\python.exe -m pip install onnx onnxruntime -q
if errorlevel 1 goto :erreur
echo.
echo [3/4] Conversion et compression du modele, environ 1 minute...
.venv\Scripts\python.exe exporter.py
if errorlevel 1 goto :erreur
cd ..
echo.
echo [4/4] Envoi sur GitHub. Si une fenetre de connexion GitHub s ouvre, connecte-toi.
git add ia
git -c user.name="ZeynZer" -c user.email="zeynzer1@gmail.com" commit -m "IA Calibre : modele entraine pour le navigateur"
git push
if errorlevel 1 goto :erreur
echo.
echo ===== Termine ! =====
echo Dans 2 minutes, ouvre ton site Calibre, importe un CV,
echo puis clique sur Mon CV, Remplir depuis mon CV importe.
pause
exit /b

:erreur
echo.
echo ===== Une etape a echoue. Fais une capture de cette fenetre et envoie-la a Claude. =====
pause
exit /b 1
