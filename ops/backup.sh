#!/bin/bash
set -euo pipefail
umask 077
: "${PGDATABASE:?set PGDATABASE}" "${BACKUP_CERT:?set BACKUP_CERT}" "${BACKUP_DIR:?set BACKUP_DIR}"
mkdir -p "$BACKUP_DIR"
tmp=$(mktemp "$BACKUP_DIR/.partial.XXXXXXXX")
trap 'rm -f "$tmp"' EXIT
pg_dump --format=custom --no-owner --exclude-table-data=public.twin_briefs --exclude-table-data=public.brief_items --exclude-table-data=public.mail_dispatch --exclude-table-data=public.mail_tokens --exclude-table-data=public.beta_invites --exclude-table-data=public.twin_tasks --exclude-table-data=public.twin_grants --exclude-table-data=public.twin_pairing --exclude-table-data=public.job_watches --exclude-table-data=public.pulse --exclude-table-data=public.semantic_cache --exclude-table-data=public.orbit_presence --exclude-table-data=public.orbit_links --exclude-table-data=public.native_push --exclude-table-data=public.push_devices --exclude-table-data=public.devices --exclude-table-data=public.challenges --exclude-table-data=public.sessions --exclude-table-data=public.request_limits |
  openssl cms -encrypt -binary -aes-256-gcm -outform DER -stream -out "$tmp" "$BACKUP_CERT"
dest="$BACKUP_DIR/twin-$(date -u +%Y%m%dT%H%M%SZ)-${tmp##*.}.cms"
mv "$tmp" "$dest"
echo "$dest"
