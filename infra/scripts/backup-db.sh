#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/nexus-trader}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
mkdir -p "$BACKUP_DIR"

echo "[$(date -u +%FT%TZ)] Starting MySQL backup..."
mysqldump --single-transaction --routines --triggers \
  -h "${DB_HOST:-127.0.0.1}" \
  -P "${DB_PORT:-3306}" \
  -u "${DB_USERNAME:-nexus}" \
  -p"${DB_PASSWORD}" \
  "${DB_DATABASE:-nexus_trader}" | gzip > "${BACKUP_DIR}/nexus_trader_${TIMESTAMP}.sql.gz"

echo "[$(date -u +%FT%TZ)] Backup saved to ${BACKUP_DIR}/nexus_trader_${TIMESTAMP}.sql.gz"
find "$BACKUP_DIR" -name "nexus_trader_*.sql.gz" -mtime +14 -delete
