# Private beta operator guide

This build is for controlled evaluation. The [release checklist](../BACKLOG.md) distinguishes implemented functions from the remaining work. Existing deployments should back up, rehearse migrations 011 and 012 on a disposable copy, and update API processes and the worker together. The release does not start a public service or collect payments.

## Provisioning

- For a restricted invitation test set TWIN_ENROLLMENT_KEY on all APIs to the same high-entropy value of at most 128 characters. Existing accounts can sign in without this key. Rotate it after each cohort. Leaving it unset preserves registration behavior. A shared key cannot identify individual invitees.
- In operator-managed environments mount secrets outside the checkout. Append _FILE to a supported setting to read a mounted UTF-8 file at startup. See settings_secrets.py for the allowlist. Avoid supplying an inline value too. For Compose overrides remove conflicting defaults, mount the files in each target service and pass the file paths explicitly. Rotate by restarting all affected services. Infrastructure provisioning and key custody remain operator tasks.
- Point TWIN_CLAMD_HOST at a trusted private ClamAV daemon on TCP 3310 with up-to-date signatures. Allow only API and worker traffic on this network. The daemon receives raw attachment bytes. Staging and production reject new files if scanning is unavailable. Local mode without a configured scanner is for trusted fixtures only. Test clean, detected and unavailable responses before enrollment. Existing stored attachments need a separate rescan.
- Set TWIN_BUCKET and supply an IAM role per the [media guide](README.md). The same-origin photo endpoint accepts JPEG and PNG up to 2 MiB. It re-encodes before writing to clean/. Direct staged uploads can also be attached by ID. The owner must supply an accessible description for post photos. An authenticated API read checks current membership, post visibility, story expiry and blocks. Portraits remain restricted to shared circles. Profile and post removal detach references. The original upload record can remain until account deletion. Reconcile orphans, configure lifecycle rules and test live cloud deletion before real data.
- Set TWIN_EMBED_MODEL to a model available to Ollama on the API's loopback interface to enable dense search. In containers a local service must share that network namespace. The user must choose semantic lookup on each request. It sends the current query and uncached eligible memories to the configured model, caches vectors by memory and model, then rechecks eligibility. Standard lookup remains available without a model. The hybrid search scores at most 24 private records per account. It uses SQL storage and application-side similarity. No external vector cluster is provisioned.

## Support and controls

Support lets a signed-in user submit up to six tickets per hour. Verified moderators assigned through the [trust procedure](TRUST.md) get a queue prioritizing incidents, account activity, a worker heartbeat, moderation counts and rollout controls. The queue shows up to 100 unresolved tickets. Members see their own latest 30. Responses are visible to the submitter. Tickets are plaintext. Do not include secrets or sensitive records. Define a staffing rota, escalation process and retention policy before public use.

Daily activity means opening the authenticated home API at least once per UTC day. The rolling retention measure is the intersection of two consecutive 30-day periods divided by the earlier period's active accounts. Allow 60 days after the migration for complete cohorts. The visit table is pruned on new account-day events. Model counts reflect reserved requests, not actual token charges.

Rollout percentages use a stable per-account bucket. The photos, studio and automation switches gate new uploads and attachments, new briefs and new grants respectively. A zero percentage does not cancel work already approved. The default is 100%. Verify both access and rollback with synthetic accounts. Heartbeats reflect the most recent worker loop, not individual replica availability.

## Checks and observed limits

Run the repository tests and the following checks from its root with Python dependencies installed.

- `python check.py` runs the integration and handler tests.
- `python ops/media_check.py` uses Moto for photo audience and storage checks.
- `python ops/beta_check.py` uses Playwright Chromium for directory visibility, career tracking, note extraction and ticket submission.
- `python ops/socket_drill.py --clients 32 --rounds 25` starts a disposable loopback service on port 8431. In one local run, 32 sockets for one account received 800 ordered deliveries. p95 was 1,055 ms and the maximum was 1,074 ms. This does not predict capacity for distinct users, media calls or multiple regions.
- Follow [the staging guide](README.md) for PostgreSQL, Redis, TLS and recovery checks. Run the [release gates](BETA.md) on actual infrastructure before widening access.

## Career provider checks

Career → Profile can request public repository metadata from api.github.com. The member reviews the returned name and link, describes their contribution and submits it separately. The lookup cannot verify identity or ownership.

Career → Jobs supports one seven-day Greenhouse watch per member. The server requests a public board from boards-api.greenhouse.io over HTTPS, filters titles and locations locally, and keeps at most 25 matches. Only the board token goes to Greenhouse. Each successful setup replaces the previous watch. The worker polls one due watch per heartbeat, with an hour between attempts for a watch. A backlog can delay refreshes. A manual check uses the same seven-day consent window. Allow five minutes after any check. A successful reservation shares the ten-per-hour account limit with repository lookups and watch creation. A failed provider call still consumes its reservation. Early refreshes and missing or expired watches do not. Previous results and their timestamp survive provider failures. A successful empty response clears them. Stop removes the stored search and results. Responses from a superseded or cancelled search are discarded. Expired searches are hidden and the worker removes them. Watches are omitted from the supplied backup and migration procedures. No application is sent.

Test both providers with public sample data and outbound DNS and HTTPS available before enabling a pilot. Confirm the preview, a background refresh, expiry and cancellation. Automated checks use simulated responses. Neither provider is required for manual entry.

## Benchmarking

Run python ops/benchmark.py for serial timings of local sparse vector construction and JPEG poster rendering. Add --live with TWIN_EMBED_MODEL and TWIN_MODEL configured for two additional workloads against local Ollama. Use --samples 50 for a longer run. The inputs are synthetic. Results include the first request and report median, 95th percentile and maximum latency. Measure concurrent production traffic separately.
