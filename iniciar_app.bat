@echo off
REM Abre o AppFLY neste computador (uso local). Dois cliques.
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" iniciar_app.py
if errorlevel 1 pause
