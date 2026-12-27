# Phase 20 · Private deployment and beta checks

## Render a private Kubernetes release

Build the existing Dockerfile from the reviewed commit. Supply a registry image pinned by digest, the exact DNS hostname and the approved total account limit. The renderer writes a Kubernetes List to standard output and never contacts a cluster.

```sh
python ops/cloud.py --image "$IMAGE_DIGEST" --host "$TWIN_HOSTS" --cap 100 > release.json
kubectl -n "$TEST_NAMESPACE" apply --dry-run=server -f release.json
```

Prepare a dedicated namespace and create the `twinstagram-runtime` Secret using your secret manager. It must contain `TWIN_DATABASE_URL`, `TWIN_REDIS_URL` and a dedicated random `TWIN_METRICS_TOKEN` at least 32 characters long. Use managed PostgreSQL and Redis with private endpoints, transport encryption and verified provider certificates. Supply a metrics server for CPU autoscaling. Use the same image and database schema across all pods. Test migrations on a copy first.

The service is cluster-internal. Configure a trusted gateway separately for TLS, body limits, WebSocket upgrades, client IP handling, and blocking public access to `/internal/`. Validate request source addresses before registration. The existing per-address rate limit can group users behind one proxy. Keep all untrusted traffic off the service until these checks pass. Limit namespace traffic with network policies appropriate to the cluster. The manifest does not provision external data services, routing, media storage or model servers.

The API starts with two replicas and targets 65% CPU utilization, up to six replicas. Each has five database connections. The single worker uses two. Allow headroom for rollout overlap, draining pods, migrations and administration beyond the 32 steady-state connections. Compose keeps its existing default of ten per process. `TWIN_POOL_SIZE` accepts 1–50 and the waiting queue is four times the pool size. Size memory for concurrent sign-ins and rendering using staging measurements.

Registration starts paused in the generated release. Existing logins still work. Before increasing exposure, verify the cap using synthetic simultaneous registrations. After review, render with `--open-registration` for a separately approved rollout. The cap covers all existing accounts. Pausing applies to new registrations after all replicas receive the change. An existing invitation key, if configured, is still required. Local and Compose installations retain their existing registration behavior unless `TWIN_REGISTRATION` or `TWIN_ACCOUNT_CAP` is set.

## Observe the service

Use `/livez` to check the process and `/healthz` for database and configured Redis readiness. Scrape `/internal/metrics` per API process over private TLS with bearer authentication. Missing or invalid credentials return 404. Sum counter rates across replicas. Use the maximum for replicated database gauges. Response timing ends at response headers and excludes requests rejected by the initial origin check.

Suggested alerts for the first rehearsal include a sustained 5xx ratio above 1%, p95 response latency above 1 second, missing scrapes, a missing worker pulse, exhausted jobs, and a growing render queue. Configure the alert destination separately. Confirm receipt during a drill. The worker heartbeat records the last successful maintenance pass.

## Check recovery and beta readiness

Use `ops/backup.sh` for the encrypted PostgreSQL archive. Keep the private key separate. Store an off-site copy under the approved retention policy. Verify media backups separately. Use an isolated copy of the database for the drill with a role allowed to create and drop the temporary rehearsal database. Never point the drill at production. The drill creates its own temporary certificate and archive.

```sh
TWIN_DRILL_RECEIPT="$EVIDENCE_DIR/drill.json" bash ops/recovery_check.sh
python ops/beta_gate.py "$PRIVATE_HTTPS_ORIGIN" "$LATEST_ENCRYPTED_BACKUP" "$EVIDENCE_DIR/drill.json"
```

Run the gate on a trusted host with `TWIN_METRICS_TOKEN` and read access to the evidence files. Nonzero exit means keep the beta closed. The initial thresholds are a 26-hour archive age, a seven-day drill age, a 30-minute rehearsal duration and a two-minute alert delay. The check also requires readiness, a recent worker pulse, no exhausted alerts, no open incidents and no simulated ledger mismatches. Archive freshness checks file size and modification time only. Rehearse restoring the actual off-site archive with the real key under operator supervision before launch.

Restore into a new isolated database. Allow space for both a decrypted archive and SQL in protected temporary storage. PostgreSQL imports and clears pending alert jobs and publication schedules in one transaction. SQLite snapshots apply the same replay precautions. Scheduled Studio projects return to ready, and queued or running renders become failed. Review each before rescheduling. Confirm account counts, representative content, permissions and media consistency before switching traffic. Keep old infrastructure isolated for rollback and handle writes made after the backup explicitly.

## Simulated billing

In Pocket, set a test cap and subscribe. A refund reverses the active unexpired test period and ends access immediately. Cancellation ends access without a refund. Revision checks reject repeated stale actions. Renewals remain manual. `TWIN_SIMULATE_PLUS=1` raises the shared model request limit from 10 to 20 per minute for current simulated subscriptions. It is disabled by default. Never use this self-service simulation to authorize paid production benefits.

The Support dashboard shows aggregate test gross, refunds, net and current memberships. The ledger check detects revision gaps, unexpected event amounts, negative net spend and inconsistent active state. It cannot verify provider settlement. Real payments, public admission, external security review, staffed moderation, regional failover and production traffic tests remain separate release decisions.
