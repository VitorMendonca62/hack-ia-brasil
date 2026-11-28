#!/bin/sh
set -eu

pacientes=/app/data/pacientes
if [ -n "${RAILWAY_ENVIRONMENT_ID:-}" ] && [ "${RAILWAY_VOLUME_MOUNT_PATH:-}" != "$pacientes" ]; then
    echo "Monte o volume persistente em $pacientes." >&2
    exit 1
fi

mkdir -p "$pacientes"
for original in /app/pacientes-iniciais/*.json; do
    destino="$pacientes/${original##*/}"
    if [ ! -e "$destino" ]; then
        cp "$original" "$destino"
    fi
done

exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
