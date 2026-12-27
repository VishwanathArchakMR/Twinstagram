# Phase 23 · Private cohort runbook

**Decision — hold enrollment until the deployed checks pass.** This release changes recovery delivery and invitation management. The [Phase 22 inventory](PHASE22.md) remains the product baseline. Real charges, device push delivery, independent review and regional recovery still need separate evidence.

## Upgrade with admission paused

1. Set TWIN_REGISTRATION=paused on every API replica. Take a fresh encrypted backup and verify the restore on an isolated host. Drain old API and worker processes. Older clients of the database cannot start against schema 023. Retain a matching old image and pre-upgrade backup.
2. Apply the release by starting one new API instance. Startup applies migration 023. Start matching workers and the remaining API instances. Check readiness, worker heartbeat, internal metrics and the operator account. Keep the metrics endpoint private.
3. Set TWIN_ACCOUNT_CAP to the approved total across all existing accounts, staff and testers. Use an existing authorized moderator. Allow capacity for a synthetic tester. Keep the public mode disabled.

## Recovery delivery

This section supersedes the Phase 22 best-effort configuration. Set TWIN_MAIL_KEY on both API and worker using a secret manager. Generate one independent Fernet key with the installed cryptography package and persist it securely. Never commit the value. Use the same key throughout the deployment. To rotate, pause recovery requests at ingress and drain active jobs or allow 15 minutes for expiry before switching both roles.

Set TWIN_SMTP_FROM to a verified sender. Choose one transport.

- For [Resend](https://resend.com/docs/api-reference/emails/send-email), set TWIN_RESEND_KEY to a sending key. The worker sends plain text to the fixed HTTPS API with a stable [idempotency key](https://resend.com/docs/dashboard/emails/idempotency-keys) per job. Resend takes precedence if both transports are configured.
- For SMTP over TLS, supply TWIN_SMTP_HOST, TWIN_SMTP_USER and TWIN_SMTP_PASSWORD. The port is 465. A network failure after acceptance can result in a duplicate message with the same code.

The mail key, Resend key and SMTP password support mounted files through the corresponding _FILE variables. Compose passes direct values via its shared environment. For Kubernetes, add --resend to ops/cloud.py and provision the twinstagram-mail Secret with TWIN_MAIL_KEY, TWIN_RESEND_KEY and TWIN_SMTP_FROM. The manifest references the secret by name. Restrict access to the API and worker. Without a valid key, staged and production recovery stays disabled. Only local SMTP can use the old in-process delivery path.

Codes expire 15 minutes after issue. The worker leases each job for 90 seconds, with five attempts at most and retry delays of 15, 30, 60 and 120 seconds after reported failures. Retries preserve the code. Replacing or consuming it cancels pending work. An in-flight email may arrive with an invalidated code. Delivery receipts indicate provider acceptance only. The code is encrypted in the queue, while addresses remain private database fields. Standard backups exclude pending jobs and tokens. Clear both tables before reconnecting an independent provider snapshot.

## Admit one cohort

1. On an existing synthetic account, bind a controlled mailbox, verify receipt, request a password reset and complete it. Confirm that old sessions fail and the authenticator is retained. Record the date and environment without logging codes. A successful reset in the last 24 hours is an aggregate signal and may predate a provider change. Repeat the mailbox rehearsal after every change.
2. Run the baseline gate with TWIN_METRICS_TOKEN on the monitoring host. Use a fresh backup and the recovery drill JSON receipt. Investigate failed checks before proceeding. Confirm no unused invitations remain. On an upgraded deployment, use Support to pause and revoke old invitations first, then clear the moderator pause while the environment is still paused.
3. Configure TWIN_REGISTRATION=invite on all replicas. For Kubernetes use --invite-only. Verify each replica before distributing any codes. For an approved total of 20 accounts, use the following command with real paths and origin.

```sh
python ops/beta_gate.py https://beta.example.org /secure/backup.enc /secure/recovery.json --cohort-cap 20 --require-email
```

4. Require a zero exit status. The strict check verifies invite mode, the exact cap, spare capacity, email configuration and recent reset evidence. The baseline gate also rejects a moderator freeze, a queue older than two minutes, exhausted delivery jobs, stale workers, open incidents and failed backup or recovery checks. Scrape continuously because expired jobs are removed. Consider a missing metric a failed check.
5. Review account and pending counts in Support. Issue one invitation at a time and share privately through an approved channel. Codes expire after 48 hours and do not reserve seats. Confirm a successful login, a rejected replay and a working support ticket before expanding. Keep live payments off.

## Stop and recover

Use **Support → Pause registration** to revoke all pending invitations and pause new signups across replicas. Existing sessions stay active. Stale moderator changes are rejected. Reload to see the latest state. If the control is unavailable, set the environment to paused on every replica and block registration at ingress until rollout completes. For account compromise, separately revoke affected sessions.

Resolve the incident and inspect recovery_delivery_failed and recovery_key_error events. Restore a compatible release or recover into a clean isolated database and reconcile later writes before cutover. Confirm the environment is paused before clearing the moderator pause. Clearing it never restores revoked codes. Repeat the checks before issuing fresh invitations.
