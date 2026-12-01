#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path-to-backup.sql.gz>"
  exit 1
fi

BACKUP_FILE="$1"
if [[ ! -f "$BACKUP_FILE" ]]; then
  echo "Backup file not found: $BACKUP_FILE"
  exit 1
fi

echo "[$(date -u +%FT%TZ)] Restoring MySQL database from $BACKUP_FILE..."
gunzip -c "$BACKUP_FILE" | mysql \
  -h "${DB_HOST:-127.0.0.1}" \
  -P "${DB_PORT:-3306}" \
  -u "${DB_USERNAME:-nexus}" \
  -p"${DB_PASSWORD}" \
  "${DB_DATABASE:-nexus_trader}"

echo "[$(date -u +%FT%TZ)] Restore completed. Run 'php artisan migrate --force' if needed."
