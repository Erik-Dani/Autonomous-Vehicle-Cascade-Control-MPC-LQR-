#!/usr/bin/env bash
# Instalador de la Plataforma MPC + LQR (Linux y macOS).
# Uso:  bash instalar.sh
set -e
cd "$(dirname "$0")"
echo "== Plataforma de experimentación MPC + LQR - Instalación =="
PY=""
for v in 3.12 3.13 3.11 3.10; do
  if command -v "python$v" >/dev/null 2>&1; then PY="python$v"; break; fi
done
if [ -z "$PY" ] && command -v python3 >/dev/null 2>&1; then
  if python3 -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)'; then PY=python3; fi
fi
if [ -z "$PY" ]; then
  echo "[X] No se encontró Python 3.10 a 3.13. Instálelo (https://www.python.org/downloads/ o el gestor"
  echo "    de paquetes del sistema, por ejemplo: sudo apt install python3.12 python3.12-venv) y repita."
  exit 1
fi
echo "[1/4] Python: $($PY --version)"
if [ -x .venv/bin/python ]; then echo "[2/4] El entorno .venv ya existe: se reutiliza."
else echo "[2/4] Creando el entorno .venv ..."; "$PY" -m venv .venv; fi
echo "[3/4] Instalando las librerías (la primera vez tarda de 3 a 10 minutos) ..."
.venv/bin/python -m pip install --upgrade pip --quiet
.venv/bin/python -m pip install -r requirements.txt
echo "[4/4] Comprobando ..."
.venv/bin/python -c "import src, mujoco, casadi, fastapi, fasthtml; print('      MuJoCo', mujoco.__version__, '- todo listo')"
echo
echo "Instalación terminada. Para abrir la plataforma:  bash iniciar.sh"
