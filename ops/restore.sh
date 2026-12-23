#!/bin/bash
set -euo pipefail
umask 077
: "${RESTORE_DB:?use a new empty target}" "${BACKUP_KEY:?private key path}" "${BACKUP_CERT:?certificate path}"
export PGDATABASE="$RESTORE_DB"
test "$(psql -XAt -c "SELECT count(*) FROM pg_tables WHERE schemaname='public'")" = 0
# Verify authenticated decryption before handing any bytes to pg_restore.
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
openssl cms -decrypt -binary -inform DER -in "$1" -recip "$BACKUP_CERT" -inkey "$BACKUP_KEY" -out "$tmp"
pg_restore --single-transaction --no-owner --no-privileges -d "$RESTORE_DB" "$tmp"
psql -XAt -v ON_ERROR_STOP=1 -c 'SELECT count(*) AS restored_users FROM users'
