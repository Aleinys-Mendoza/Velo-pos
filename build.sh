#!/usr/bin/env bash
# build.sh - Script de build para Render

set -o errexit

# Instalar dependencias
pip install -r requirements.txt

# Recopilar archivos estáticos
python manage.py collectstatic --no-input

# Aplicar migraciones
python manage.py migrate --no-input

# Crear o actualizar superusuario (lee DJANGO_SUPERUSER_* del entorno)
python manage.py ensure_superuser@

echo "Build completado exitosamente."
