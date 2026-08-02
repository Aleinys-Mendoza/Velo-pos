#!/usr/bin/env bash
# build.sh - Script de build para Render

set -o errexit

# Instalar dependencias
pip install -r requirements.txt

# Recopilar archivos estáticos
python manage.py collectstatic --no-input

# Aplicar migraciones
python manage.py migrate --no-input

# Crear superusuario si no existe
python manage.py ensure_superuser --username admin --email admin@velospos.com --password admin123@

echo "Build completado exitosamente."
