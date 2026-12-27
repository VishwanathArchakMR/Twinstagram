# Phase 3 · Identity, privacy and trust

Use test accounts until live verification and independent review are complete. Both databases apply migration 003 on startup. Back up before upgrading. Existing Redis-only sessions require a fresh login. Update every API and worker together.

## Sign-in

- Start with a password account. In Safety choose Set up authenticator, enter the displayed secret in an authenticator app, then Confirm code with the password and current six-digit code. Store the one-time recovery code offline. Each 30-second code is accepted once. Activation revokes other devices. A recovery reset requires the handle, saved recovery code and new password. It clears sessions, passkeys, linked identities and authenticator settings. Re-enroll after recovery. There is no email recovery.
- Add a passkey from Safety on HTTPS or localhost using a browser with WebAuthn JSON support. Registration and sign-in require user verification. Keep the hostname stable. Enter your authenticator code first when enabled. The device list shows the user agent and allows remote session revocation. The server checks database revocation even when Redis still has a session cached.
- Set TWIN_GOOGLE_CLIENT_ID and TWIN_GOOGLE_CLIENT_SECRET or TWIN_APPLE_CLIENT_ID and TWIN_APPLE_CLIENT_SECRET using deployment secrets. Apple requires a Services ID and a signed client secret with rotation managed by the operator. Register the exact HTTPS origin with trailing slash as the callback. Configure reverse proxy logs to omit query strings. The client uses an authorization code, state and nonce. Google additionally uses PKCE. Apple uses a code-only request without email or name scope. Linking requires existing credentials. Identification uses provider and subject, never an email match.
- Automated checks simulate token exchange and provider key retrieval. Live Google and Apple redirects, physical passkey registration and sign-in, and real authenticator interoperability still require manual confirmation. Test denial, replay, revoked credentials and a second device on each supported platform.

## Moderation

Block from a Canvas post. Blocks hide posts, suggestions and alerts in both directions and close mutual introductions. Unblocking does not reopen old chats. Circle membership metadata may still be visible. Owners can remove a member by handle. Removal deletes that member’s circle posts and associated chats, rotates the invitation and prevents rejoining. Those deletions cannot be undone from the UI.

Report a published post with a reason. Only trusted database operators should grant moderator status to a verified existing account by inserting its handle into the moderators table. Roles are never granted at signup. A moderator sees reports in Safety and can dismiss or hide a post. Authors can appeal a hidden post. A moderator can restore it or uphold the decision. A moderator cannot adjudicate their own posts or reports. Multiple active decisions can keep a post hidden. Reports are linked to live records and are removed if the reporter or post is deleted. This is not an immutable evidence archive.

Shared mode limits registrations by source IP. Per-author publication and duplicate limits reduce bursts. Sophisticated fake-account detection and human staffing are outstanding. Model inputs separate typed content from instructions. Generated text has no direct tool access and still requires human approval. These controls do not guarantee resistance to prompt injection.

## Data and retention

Safety exports account records, authored content, membership, discovery preferences, memory, recent actions, report records and upload metadata as JSON. Media files and server secrets are excluded. Deletion requires reauthentication and removes the account, authored posts, their chats, participation records, active sessions and linked data. Shared circles transfer to the alphabetically first remaining handle and receive a new invitation. Empty circles are removed. If a storage deletion fails, inspect the object store and reconcile before retrying. Previously exported copies, versioned storage, caches, short-lived signed URLs and backups require separate lifecycle policies. Use fresh Redis state after disaster recovery.

Activity displays up to 50 actions over 30 days. Older entries are purged on subsequent audit writes. Database contents including messages and authenticator seeds need protected storage. Verify encrypted volume and key management, quarantine lifecycle rules, permission boundaries, backup expiration and deletion from derived stores before processing live data. Independent assessment and remediation sign-off remain open.

Browser check — Run `python ops/passkey_check.py` from the repository root with Playwright and Chromium installed. Set CHROMIUM to override the executable. This uses a disposable account and Chromium virtual authenticator on localhost port 8356. Use localhost instead of the numeric loopback address for local passkeys.

## Phase 19 · Account controls and moderation

Back up before applying migration 020 to SQLite or PostgreSQL. Upgrade the API and workers together. Existing accounts keep their current behavior. Each disabled capability creates one row in `restrictions`. The transfer tool copies these rows and deletion removes them through the account foreign key.

In **Safety → AI and privacy controls**, members can disable any of the following independently.

- **AI model requests** blocks new account-initiated model calls for assisted writing, semantic memory retrieval, related matches, note classification, résumé selection, storyboard planning and AI rendering. It cancels queued AI renders and invalidates results still rendering. Inference already dispatched can finish. The switch leaves existing vectors, previously approved publishing schedules, other members’ searches, templates and keyword ranking unchanged.
- **Automated messages** revokes active grants, deletes pending jobs and clears stored reply text. The worker checks the restriction before sending. Enabling again requires fresh approvals. Delivered messages remain in chat.
- **Friend requests** and **New followers** affect incoming connections. They leave pending invitations, current relationships and visibility within shared circles unchanged.

Use **Sign out all other devices** with the account password and enrolled second factor to revoke other sessions. The current session stays active. This does not change credentials. Review linked sign-in methods separately.

### Review procedure

Members can track up to 100 recent reports by case reference in **My reports**. Earlier cases have no recorded submission time. A moderator sees up to 100 actionable cases, appeals first, excluding their own posts and reports. Select a policy reason to hide a post or uphold a decision. Dismissal and restoration record “No violation”. Older clients omitting a reason record “Other” for adverse actions. A separate unresolved decision on the same post may still restrict visibility. A moderator may review an appeal of their earlier decision. Assign another reviewer operationally when independence is required.

The reporter receives the case state and reason codes. Only the author and eligible moderators can read appeal text through the review and export flows. An author receives their own appeal text in their export. The activity log stores case references and policy outcomes without copying report or appeal text. It retains the existing 30-day window.

Repeated comments are compared per account over 60 seconds, with whitespace, case, formatting characters and Unicode compatibility variants normalized for comparison only. A fourth matching submission is rejected. No automatic account penalty is applied. This rule is limited to comments.
