#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"

echo "Deploy script starting..."

cd "$BACKEND"

if [ ! -f ".venv/bin/python" ]; then
  echo "Creating Python virtualenv..."
  python3 -m venv .venv
fi

echo "Activating venv and installing requirements..."
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

echo "Building frontend..."
if [ -d "$FRONTEND" ]; then
  cd "$FRONTEND"
  if command -v npm >/dev/null 2>&1; then
    npm ci
    npm run build
  else
    echo "npm not found; skipping frontend build"
  fi
  cd "$BACKEND"
fi

echo "Running migrations and collectstatic..."
python manage.py migrate
python manage.py collectstatic --noinput

echo "Ensuring admin user exists..."
python create_admin.py

echo "Starting Gunicorn..."
mkdir -p logs
.venv/bin/gunicorn --workers 3 --bind 0.0.0.0:8000 loan_system.wsgi:application --log-file logs/gunicorn.log --pid logs/gunicorn.pid --daemon

echo "Deployment complete. Gunicorn running on port 8000. Logs: $BACKEND/logs/gunicorn.log"
