#!/usr/bin/env bash
# Levanta en la computadora la web de GEMA con la bienvenida funcionando: http://localhost:8000/
# La primera vez crea el entorno de Python (tarda un par de minutos). Ctrl+C para cerrar.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3.14 python3.13 python3.12 /opt/homebrew/bin/python3 python3; do
    if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then PY="$c"; break; fi
  done
fi
[ -n "$PY" ] || { echo "Falta Python 3.12 o más nuevo (brew install python)."; exit 1; }
if [ ! -d .venv ]; then
  echo "→ Creando el entorno de Python (.venv)…"
  "$PY" -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
fi
[ -f .env ] || cp .env.example .env
.venv/bin/python manage.py migrate -v0

echo
echo "→ Web de GEMA:        http://localhost:8000/"
echo "→ Bienvenida:         http://localhost:8000/bienvenida/"
echo "→ Vista previa:       http://localhost:8000/dev/bienvenida/preview/"
echo "→ Correos de prueba:  http://localhost:8000/dev/correos/"
echo "  (Ctrl+C para cerrar)"
echo
.venv/bin/python manage.py runserver 8000
