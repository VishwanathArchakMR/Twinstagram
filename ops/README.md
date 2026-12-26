# Phase 2 operations

The default `python -m uvicorn app:app` still uses SQLite and synchronous alerts. Server mode adds PostgreSQL, Redis and an independently supervised worker. The staging Compose stack is for controlled testing with synthetic records. Live identity checks, abuse-control evaluation and independent security review remain outstanding.

## Reproduce the checks

Use Python 3.12 and Node 22 or later. Install matching PostgreSQL 16 server and client tools and Redis 6.2+ on an isolated test network. Put matching PostgreSQL client programs, Bash and OpenSSL 3 on PATH. Use a disposable **empty** database, a separate disposable Redis instance and an account with permission to create the temporary recovery database. Never use a shared environment for these tests. The harness creates two users, sets short-lived rate counters, and leaves the migrated data in the test database.

```sh
python -m pip install -r requirements.txt -r requirements-ops.txt 'moto[s3]==5.2.7'
python check.py
python ops/media_check.py
# Set TWIN_DATABASE_URL and TWIN_REDIS_URL to disposable test services.
python ops/integration.py
# Set PGHOST, PGPORT, PGUSER, PGDATABASE and use a protected PGPASSFILE.
bash ops/recovery_check.sh
```

The harness runs a SQLite application, creates sample users, a circle, posts, an introduction, a chat, memory and watch settings, then rehearses and commits the import. It launches two separate API processes and checks shared authentication, logout, throttling, rollback after simulated delivery failure and successful retry. Ports 8220–8222 must be free. The recovery check generates a temporary certificate and key, restores an encrypted snapshot into a uniquely named database, compares table counts and removes that temporary database.

## Move a local installation

1. Stop writers and take a verified snapshot with `python storage.py twinstagram.sqlite frozen.sqlite`. Keep the original unchanged. The importer accepts version 1 through 13 snapshots. For older versions upgrade a separate copy via `storage.initialize` first.
2. Set TWIN_DATABASE_URL to a fresh PostgreSQL database using an account with schema creation permission. Use a separate, empty Redis instance for the target. Keep URLs in a secret manager. For remote databases require verified TLS and for remote Redis use rediss.
3. Run `python migrate.py frozen.sqlite`. It runs migrations and copies data inside a transaction, compares all imported values and duplicate counts, then rolls back. Memory usage grows with the largest table. Sessions and throttle counters are intentionally excluded. The import refuses nonempty targets.
4. Run `python migrate.py frozen.sqlite --commit` once. Compare counts and test sign-in, circle access, chat and memory with writes still fenced. Apply future migrations through application startup. Schema changes run under a database advisory lock.
5. Before opening writes, rollback consists of stopping the new processes, restoring the old routing and restarting the previous release against the untouched SQLite source. After new writes begin, freeze both sides and reconcile changes before switching. There is no automatic PostgreSQL-to-SQLite reverse sync.

## Stage the application

Use a dedicated Linux host with Docker Compose v2, a single DNS hostname pointing at that host, and reachable ports 80 and 443. The network 172.29.93.0/24 must be free. Keep this environment private using your network access controls. An unused PostgreSQL volume runs the role initialization script once. Existing volumes need matching credentials.

- Copy .env.example to .env with mode 0600. Inject separate random hex secrets for POSTGRES_PASSWORD, TWIN_APP_PASSWORD and REDIS_PASSWORD from your secret manager. Set TWIN_HOSTS to a single bare DNS name. Keep the file out of Git and logs. Docker administrators can inspect container environment variables. Rotate the database credentials at the server as well as in configuration.
- Run `bash ops/deploy.sh` in a clean checkout. The script tags the image with the checked-out commit, builds it, starts the database, Redis, two API instances, one worker and Caddy, then checks readiness. The API processes trust forwarded headers only from the configured Caddy address. Only Caddy publishes ports. It provisions TLS for the configured domain. Staging enables secure cookies, HSTS and structured request logs without payloads.
- Verify HTTPS /healthz, then register a disposable account and run the two-browser flow in the root README. Check `docker compose logs worker`. Configure optional media and model services separately. The default stack has neither an Ollama instance nor cloud credentials.
- To revert the application, check out the last compatible commit and run the deployment script again. Rehearse DB restoration separately for incompatible schema changes. Retain volumes during routine redeployments.
- The GitHub verification workflow runs on main pushes and pull requests. Deployment is a manual dispatch on main with deploy enabled, after checks pass. Configure a protected staging environment with reviewers, pinned STAGING_KNOWN_HOSTS, a restricted STAGING_SSH_KEY and STAGING_SSH_TARGET (user@host). The account needs access to a dedicated checkout at /opt/twinstagram, its local secrets and Docker. No deploy runs on normal pushes.

## Operations and limits

- Each API process opens a PostgreSQL pool of up to ten connections. Count the worker and maintenance connections when budgeting capacity. Redis is the sole session cache in shared mode. Restarting the nonpersistent cache signs everyone out. Staging requires Redis and PostgreSQL. A Redis failure cannot fall back to SQLite authentication.
- Registration and login share 30 attempts per source IP per minute. Authenticated API access shares 240 calls per account per minute. Static assets and readiness are outside this limit. Enforce ingress protection separately.
- Set TWIN_ASYNC=1 for asynchronous matching outside staging. Start `python worker.py` with identical DB configuration. Publication queues one job per eligible subscriber in the same commit. Workers recheck current subscriptions and use locked rows, a savepoint and unique alert keys. PostgreSQL workers skip already locked jobs. Retries wait 1, 2, 4 and 8 seconds. After five failures the job stays available for investigation. Inspect `SELECT attempts,count(*) FROM alert_jobs GROUP BY attempts`. After fixing the cause, reset attempts and due to zero for the specific failed owner and post. Pause, topic changes, unsubscribe and post deletion cancel queued work.
- /healthz checks DB connectivity and Redis when configured. Monitor API latency, error rates, worker restarts, queue depth, retry events, disk space and backup freshness. No hosted monitoring service is provisioned.

## Private media

Set TWIN_BUCKET and AWS_DEFAULT_REGION and provide an IAM workload role. Block public bucket access, enable encryption and expire abandoned quarantine objects. Allow only the required object reads, writes and deletes for quarantine/ and clean/. The API returns 503 on reservation when storage is disabled.

1. POST /api/uploads with JSON fields mime and size (PNG or JPEG, up to 5 MiB). Use the same session, origin and X-Twin header as the web client.
2. Submit the signed multipart fields and file to the returned S3 URL within five minutes. Grant the staging origin the necessary bucket CORS policy for direct browser uploads.
3. POST /api/uploads/{id}/finish within 15 minutes. The server validates metadata, decodes the image, limits pixel count, strips metadata and writes a new JPEG. This is image validation only. Add malware scanning and content moderation before public upload access.
4. GET /api/uploads/{id} as the owner to obtain a 60-second signed URL. For CloudFront, configure a private distribution with origin access control restricted to clean/, trusted key group and HTTPS. Supply TWIN_CDN_HOST, TWIN_CDN_KEY_ID and TWIN_CDN_KEY (mounted private RSA key path) via a private Compose override for both APIs. Without CDN settings, the service signs an S3 download. Never expose quarantine/ on the CDN. Clean uploads may be attached to posts and profiles through the authenticated photo routes. See RELEASE.md.

## Backup and recovery

Install ops/backup.service and ops/backup.timer on a systemd host with direct private access to PostgreSQL, the repo at /opt/twinstagram, and a dedicated twinbackup account. The Compose database has no published port. Use a private database endpoint or run the backup process within the database network. Configure /etc/twinstagram/backup.env with libpq variables, PGPASSFILE, BACKUP_DIR=/var/backups/twinstagram and BACKUP_CERT pointing at the public recovery certificate. Ensure the service account can write only the backup destination and read its private connection config.

Run the service once, verify a restore, then enable the timer with `systemctl enable --now backup.timer`. It runs daily at 02:00 UTC. The backup streams pg_dump through OpenSSL CMS with AES-256-GCM. Keep the private recovery key off the backup host. Configure off-site replication, retention and expiration separately. These snapshots cover PostgreSQL records, not S3 objects or Redis.

Restore with `bash ops/restore.sh snapshot.cms` on an isolated host using BACKUP_CERT, BACKUP_KEY, RESTORE_DB (a fresh empty database name) and protected libpq credentials. Use an encrypted temporary filesystem for the decrypted archive. Verify counts, relationships and access before traffic cutover. Use fresh Redis state after restoring. Run a scheduled recovery drill and record recovery time and data loss against your objectives.
