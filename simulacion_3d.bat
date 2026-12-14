@echo off
rem ==========================================================================
rem  Abre una simulacion en la ventana 3D de MuJoCo (sin plataforma web).
rem  Doble clic: muestra un menu para elegir el controlador.
rem ==========================================================================
setlocal
cd /d "%~dp0"
title Simulacion 3D - MuJoCo
if not exist ".venv\Scripts\python.exe" (
  echo  [X] Primero haga doble clic en instalar.bat
  pause
  exit /b 1
)
echo.
echo  Elija el controlador:
echo    1. Cascada MPC + LQR (version final)
echo    2. LQR puro
echo    3. MPC puro
echo    4. Cascada en el gemelo digital (sensores reales)
echo.
set /p OPC="  Numero y Enter: "
set "CFG=configs\cascade.yaml"
if "%OPC%"=="2" set "CFG=configs\lqr.yaml"
if "%OPC%"=="3" set "CFG=configs\mpc.yaml"
if "%OPC%"=="4" set "CFG=configs\cascade_digital_twin.yaml"
echo.
echo  Abriendo %CFG% ... (cierre la ventana 3D para terminar)
".venv\Scripts\python.exe" run.py %CFG%
pause
