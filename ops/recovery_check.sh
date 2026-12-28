#!/bin/bash
set -euo pipefail
: "${PGDATABASE:?set disposable database}"
work=$(mktemp -d)
export BACKUP_DIR="$work" BACKUP_CERT="$work/cert" BACKUP_KEY="$work/key"
export RESTORE_DB="rehearsal_$(openssl rand -hex 8)"
trap 'rm -rf "$work"' EXIT
openssl req -new -x509 -newkey rsa:3072 -nodes -subj /CN=rehearsal -keyout "$BACKUP_KEY" -out "$BACKUP_CERT" -days 1 2>/dev/null
psql -X -v ON_ERROR_STOP=1 -c "CREATE DATABASE $RESTORE_DB"
trap 'psql -X -c "DROP DATABASE $RESTORE_DB"; rm -rf "$work"' EXIT
started=$SECONDS
backup=$(bash ops/backup.sh)
bash ops/restore.sh "$backup"
for table in users messages posts memories notebooks trials trial_receipts orbit_cards orbit_polls orbit_votes post_photos portraits applications visits tickets recovery_addresses creator_credits restrictions reports studio_projects studio_assets; do
  test "$(psql -XAt -c "SELECT count(*) FROM $table")" = "$(psql -XAt -d "$RESTORE_DB" -c "SELECT count(*) FROM $table")"
done
test "$(psql -XAt -d "$RESTORE_DB" -c 'SELECT count(*) FROM sessions')" = 0
for table in twin_briefs brief_items mail_dispatch mail_tokens trial_options beta_invites alert_jobs twin_tasks twin_grants twin_pairing native_push push_devices orbit_links orbit_presence semantic_cache job_watches pulse; do test "$(psql -XAt -d "$RESTORE_DB" -c "SELECT count(*) FROM $table")" = 0; done
test "$(psql -XAt -d "$RESTORE_DB" -c "SELECT count(*) FROM studio_projects WHERE state IN ('scheduled','queued','rendering')")" = 0
echo "Restored counts and replay protection verified in $((SECONDS-started)) seconds"
if [[ -n "${TWIN_DRILL_RECEIPT:-}" ]]; then
  umask 077
  receipt=$(mktemp "${TWIN_DRILL_RECEIPT}.XXXXXXXX")
  printf '{"verified":true,"finished":%s,"seconds":%s}\n' "$(date +%s)" "$((SECONDS-started))" >"$receipt"
  mv "$receipt" "$TWIN_DRILL_RECEIPT"
fi
