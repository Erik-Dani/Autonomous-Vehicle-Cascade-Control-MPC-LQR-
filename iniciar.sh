#!/usr/bin/env bash
# Inicia la Plataforma MPC + LQR (Linux y macOS) y abre el navegador.
# Uso:  bash iniciar.sh      (para apagarla: Ctrl + C)
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then echo "[X] Primero ejecute: bash instalar.sh"; exit 1; fi
URL="http://127.0.0.1:8000"
echo "== Plataforma MPC + LQR en $URL  (Ctrl + C para apagarla) =="
( sleep 6; if command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL"; elif command -v open >/dev/null 2>&1; then open "$URL"; fi ) >/dev/null 2>&1 &
exec .venv/bin/python -m app
