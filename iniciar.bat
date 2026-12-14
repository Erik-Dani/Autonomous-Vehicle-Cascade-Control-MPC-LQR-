@echo off
rem ==========================================================================
rem  Inicia la Plataforma MPC + LQR (Windows) y abre el navegador.
rem  Doble clic sobre este archivo. Para apagarla, cierre esta ventana.
rem ==========================================================================
setlocal
cd /d "%~dp0"
title Plataforma MPC + LQR - NO CIERRE ESTA VENTANA mientras la usa
if not exist ".venv\Scripts\python.exe" (
  echo.
  echo  [X] La plataforma todavia no esta instalada.
  echo      Primero haga doble clic en instalar.bat
  echo.
  pause
  exit /b 1
)
echo.
echo  ==========================================================
echo   Plataforma MPC + LQR
echo   Direccion: http://127.0.0.1:8000
echo   El navegador se abrira en unos segundos.
echo   NO CIERRE ESTA VENTANA mientras use la plataforma.
echo   Para apagarla: cierre esta ventana o presione Ctrl + C.
echo  ==========================================================
echo.
rem abre el navegador cuando el servidor ya este escuchando
start "" /b cmd /c "ping -n 7 127.0.0.1 >nul & start "" http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m app
echo.
echo  La plataforma se apago.
pause
