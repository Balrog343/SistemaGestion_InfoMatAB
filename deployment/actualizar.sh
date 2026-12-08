#!/usr/bin/env bash
# Actualiza el servidor con los últimos cambios de GitHub.
#
# Uso, como el usuario infomat:   bash /srv/infomat/deployment/actualizar.sh
set -euo pipefail

cd /srv/infomat
git pull --ff-only
venv/bin/pip install -q -r requirements.txt
FLASK_CONFIG=production venv/bin/flask --app run db upgrade
sudo systemctl restart infomat

echo "Actualización completa. Estado del servicio:"
systemctl --no-pager --lines=0 status infomat
