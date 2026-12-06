@echo off
chcp 65001 >nul
echo Starting ShadowWins Studio Backend (Python FastAPI)...
start "ShadowWins Backend" cmd /k "cd /d %~dp0backend && python run.py"
echo Starting ShadowWins Studio Frontend (Vite + React + TS)...
start "ShadowWins Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"
echo Done! Open http://127.0.0.1:5173 or run 'cd desktop && npm run dev' for Electron.
