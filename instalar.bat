@echo off
rem ==========================================================================
rem  Instalador de la Plataforma MPC + LQR (Windows)
rem  Doble clic sobre este archivo. Crea el entorno ".venv" e instala todo.
rem  Se puede ejecutar de nuevo sin problema (por ejemplo, para actualizar).
rem ==========================================================================
setlocal
cd /d "%~dp0"
title Instalador - Plataforma MPC + LQR
echo.
echo  ==========================================================
echo   Plataforma de experimentacion MPC + LQR - Instalacion
echo  ==========================================================
echo.

rem --- 1. Buscar Python 3.10 a 3.13 --------------------------------------------
set "PY="
for %%V in (3.12 3.13 3.11 3.10) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo  [X] No se encontro Python 3.10, 3.11, 3.12 o 3.13 en este computador.
  echo.
  echo      1. Se abrira la pagina de descarga de Python para Windows.
  echo      2. Descargue el "Windows installer (64-bit)" de Python 3.13 o 3.12
  echo         e instalelo.
  echo      3. IMPORTANTE: marque la casilla "Add python.exe to PATH".
  echo      4. Cuando termine, vuelva a hacer doble clic en instalar.bat
  echo.
  start "" "https://www.python.org/downloads/windows/"
  pause
  exit /b 1
)
for /f "delims=" %%I in ('%PY% -c "import sys; print(sys.version.split()[0])"') do set "PYVER=%%I"
echo  [1/4] Python encontrado: %PYVER%

rem --- 2. Crear el entorno de trabajo ------------------------------------------
if exist ".venv\Scripts\python.exe" (
  echo  [2/4] El entorno .venv ya existe: se reutiliza.
) else (
  echo  [2/4] Creando el entorno .venv ...
  %PY% -m venv .venv
  if errorlevel 1 goto :error
)

rem --- 3. Instalar las librerias -----------------------------------------------
echo  [3/4] Instalando las librerias (la primera vez tarda de 3 a 10 minutos) ...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error

rem --- 4. Comprobar --------------------------------------------------------------
echo  [4/4] Comprobando la instalacion ...
".venv\Scripts\python.exe" -c "import src, mujoco, casadi, fastapi, fasthtml; print('       MuJoCo', mujoco.__version__, '- todo listo')"
if errorlevel 1 goto :error

echo.
echo  ==========================================================
echo   Instalacion terminada.
echo   Para abrir la plataforma, haga doble clic en iniciar.bat
echo  ==========================================================
echo.
pause
exit /b 0

:error
echo.
echo  [X] La instalacion se detuvo por un error (ver los mensajes de arriba).
echo      Revise la seccion "Solucion de problemas" del Manual de usuario.
echo.
pause
exit /b 1
