#!/bin/bash
set -euo pipefail
umask 077
: "${RESTORE_DB:?use a new empty target}" "${BACKUP_KEY:?private key path}" "${BACKUP_CERT:?certificate path}"
export PGDATABASE="$RESTORE_DB"
test "$(psql -XAt -c "SELECT count(*) FROM pg_tables WHERE schemaname='public'")" = 0
# Verify authenticated decryption before handing any bytes to pg_restore.
work=$(mktemp -d)
tmp="$work/archive"
trap 'rm -rf "$work"' EXIT
openssl cms -decrypt -binary -inform DER -in "$1" -recip "$BACKUP_CERT" -inkey "$BACKUP_KEY" -out "$tmp"
pg_restore --no-owner --no-privileges --file="$work/restore.sql" "$tmp"
cat >>"$work/restore.sql" <<'SQL'
UPDATE public.studio_projects SET state='ready',due=NULL WHERE state='scheduled';
UPDATE public.studio_projects SET state='failed' WHERE state IN ('queued','rendering');
DELETE FROM public.alert_jobs;
DELETE FROM public.trial_options;
SQL
psql -X -q -1 -v ON_ERROR_STOP=1 -d "$RESTORE_DB" -f "$work/restore.sql"
psql -XAt -v ON_ERROR_STOP=1 -c 'SELECT count(*) AS restored_users FROM users'
