#!/usr/bin/env bash
# Respaldo de la base de datos y de las imágenes subidas.
#
# Se ejecuta cada noche con cron, como el usuario infomat (ver la guía, paso 10).
# Las credenciales de MySQL se leen de ~/.my.cnf, no de este archivo.
# Guarda los respaldos en ~/respaldos y borra los de más de DIAS días.
set -euo pipefail
umask 077

PROYECTO=/srv/infomat
DESTINO="$HOME/respaldos"
DIAS=14
FECHA=$(date +%F_%H%M)

# El nombre de la base se toma del .env del proyecto.
BASE=$(grep -E '^DB_NAME=' "$PROYECTO/.env" | cut -d= -f2- | tr -d '\r"')

mkdir -p "$DESTINO"

mysqldump --single-transaction --no-tablespaces "$BASE" | gzip > "$DESTINO/bd_$FECHA.sql.gz"

if [ -d "$PROYECTO/instance/publicaciones" ]; then
    tar -czf "$DESTINO/imagenes_$FECHA.tar.gz" -C "$PROYECTO/instance" publicaciones
fi

find "$DESTINO" -type f \( -name 'bd_*.sql.gz' -o -name 'imagenes_*.tar.gz' \) -mtime +"$DIAS" -delete

echo "$(date '+%F %T') Respaldo correcto: bd_$FECHA.sql.gz"
