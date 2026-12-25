# Twinstagram · 10 development phases

The product goal is a useful connection that both people choose. Measure how many active members confirm at least one useful exchange each week, with counts for unanswered requests, unwanted contact, and privacy incidents. Do not infer mental health outcomes from engagement.

Each phase has an acceptance check. Later work can reuse the existing prototype. A completed local phase does not establish readiness for a public launch.

## 1 · Private Twin memory and local data protection — complete

- Save, edit, export and forget personal goals, skills and projects with optional circle restrictions and 7, 30 or 90 day validity. Set an explicit writing tone.
- Pick up to three details per assisted draft. Preview the exact wording and audience. Invalidate linked pending drafts on changes and record recent memory actions. No automatic learning from chats.
- Introduce versioned SQLite migrations, verified backup and restore, and a local sign-in and registration rate limit.

**Acceptance** — A second account cannot read or use another member’s memories. Expired or revoked details cannot be published from a linked pending draft. The original approval flow still works. Upgrade an existing database twice, restore its contents and invalidate previous sessions. Run `python check.py` to reproduce the automated checks. See [the user guide](README.md#phase-1--private-memory).

## 2 · Production backend and operations — implemented, external staging pending

[Operations guide](ops/README.md) · Disposable PostgreSQL and Redis checks passed for migration rehearsal, data reconciliation, two-instance revocation, rate limits, failed-job retry and encrypted recovery. Image storage was tested with Moto. Live S3, CloudFront, TLS and scheduled backups require configured infrastructure. The public beta remains in phase 9.

- Migrate SQLite accounts and content to PostgreSQL with versioned migrations, reconciliation, rollback, connection pooling and recovery drills. Add Redis caching, shared sessions, revocation and distributed API rate limits.
- Add asynchronous workers with retries, idempotency and a transactional outbox. Move alert processing off the publication transaction. Add object storage, quarantine, signed uploads and a CDN.
- Containerize the API and workers. Establish CI/CD, staging, TLS, secure cookies, secrets management, structured telemetry and encrypted scheduled backups.

**Acceptance** — Rehearse the migration and rollback with representative data. Verify two instances agree on session revocation. Replay a failed job without duplicate delivery and restore a staging backup.

## 3 · Identity, privacy and trust — implementation in place, external checks open

See [trust controls and outstanding review](ops/TRUST.md). Verify real provider callbacks, hardware passkeys, cloud deletion, abuse controls and independent assessment before signing off.

- Add Google and Apple sign-in, passkeys, two-factor authentication, device management and account recovery.
- Implement blocking, reporting, moderation queues, spam and fake-account controls, member removal, appeals and an administrator dashboard.
- Expand memory controls into full consent settings, account-wide export and deletion, retention rules and a reviewable AI action history. Add prompt-injection defenses and independent security assessment.

**Acceptance** — Exercise blocked users across search, chat, recommendations and notifications. Verify account recovery, deletion of derived records, access boundaries and remediation of serious review findings.

## 4 · Social network and redesigned web experience — implemented for private circles

[Social guide](README.md#phase-4--social-feed-and-community-events) · Desktop and emulated mobile Chromium coverage. Full translation of legacy screens, native-speaker review and real-device accessibility validation remain open.

- Build profiles, follows, unfollows, friend requests, personalized finite feeds, comments, reactions, sharing, saved collections, hashtags, search, trends, communities, events and disappearing stories.
- Redesign the responsive interface and Twin dashboard. Include light and dark themes, accessible navigation, reduced motion, smooth transitions and English, Kannada and Hindi localization.

**Acceptance** — Complete onboarding through a shared event on desktop and mobile browsers. Verify story expiry, audience changes, accessibility, language switching and the ability to follow a chronological feed.

## 5 · Live conversations and notifications — private test build

[Live chat guide](README.md#phase-5--live-conversations) · Shared-key direct text is experimental. Independent protocol review, verified device identities, protected group and file delivery, real push and relay validation remain open.

- Add authenticated WebSockets, reconnect and catch-up, group chats, typing indicators, optional read receipts, documents, media, voice notes and push delivery.
- Introduce reviewed end-to-end encryption, device verification and recovery. Add audio and video calls. Offer opt-in conversation summaries and intelligent reply suggestions with a documented on-device privacy boundary.

**Acceptance** — Two devices reconnect without missing or duplicating messages. Removed group members cannot access subsequent content. Verify call behavior, notification privacy and encrypted message recovery.

## 6 · Twin intelligence and bounded automation

[Phase 6 guide](README.md#phase-6--twin-controls) · Private test build. Live multilingual model checks, independent evaluation and a consented fine-tuning comparison remain outstanding.

- Add consent-based communication-style learning, context selection, retrieval-augmented generation and persistent vector search. Evaluate personalization and recommendation quality against the keyword baseline.
- Verify live generation and embedding models in supported languages. Implement model evaluation, cost and latency budgets, and compare fine-tuning against retrieval using consented examples.
- Expand discovery into autonomous opportunity monitoring, Twin-to-Twin matching, approved task execution and narrowly scoped automatic replies. Include expiration, limits, audit receipts and a stop control.

**Acceptance** — A reviewed test set measures factual fidelity, match relevance and unauthorized disclosures. Revoking a grant stops pending tasks. No outbound action occurs outside a current grant.

## 7 · Creative Studio and short-form media

[Studio guide](README.md#phase-7--creative-studio) · Private test build. Local image model validation and independent likeness verification remain open. Cloning is disabled.

- Add text-to-image and text-to-video tools, assisted photo and video editing, reels, short video playback, automatic reel creation, carousel generation and scheduled publishing.
- Require verified subject consent and revocation procedures for face or voice cloning. Label synthetic media, provide rights and abuse reporting, and enforce render budgets.

**Acceptance** — Complete a brief, accessible preview, review, schedule and cancellation. Confirm a revoked likeness cannot be used in a pending render or publication.

## 8 · Professional networking and wellbeing

[Career and wellbeing guide](README.md#phase-8--career-and-wellbeing) · Private test build with circle listings, two-person projects and manual step imports.

- Add professional profiles and portfolios, skill-based networking, team and co-founder matching, jobs and internships, evidence-backed resume drafting, career recommendations and collaboration workspaces.
- Add voluntary mood check-ins, user-selected interface adaptations, empathetic response assistance, wellness dashboards, healthy usage suggestions and support communities. Keep optional wearable data separately consented and outside employment matching.

**Acceptance** — Two people form a project and confirm a useful outcome. Resume facts trace to sources. Declining wellbeing features leaves career tools and visibility unchanged.

## 9 · Mobile clients and public beta

[Private beta runbook](ops/BETA.md) · Client bundles and rehearsal tools. Public release is gated on device testing, provider setup and independent review.

- Ship a progressive web app with offline draft editing and sync conflict handling. Build Android and iOS clients with platform push integration. Run real-device and cross-browser tests.
- Expand integration, load, stress, monitoring and alerting coverage. Rehearse disaster recovery and region failover. Add multi-region deployment where demand and data residency permit.
- Add subscriptions, billing and spend controls. Release a public beta after privacy, reliability, moderation and security review.

**Acceptance** — Demonstrate offline recovery, device revocation, payment cancellation, tested rollback, documented capacity limits and an operated incident drill before widening access.

## 10 · Spatial experiences and portable ownership

[Orbit pilot](ops/ORBIT.md) · Private circle implementation. Physical AR and VR validation and external integration review remain open.

- Pilot AR/VR social spaces, shared spatial collaboration and interactive 3D avatars with accessible 2D alternatives.
- Explore portable digital content ownership, decentralized identity, community governance and cross-platform integrations. Preserve revocation and keep private content off immutable public ledgers.

**Acceptance** — Users can join and leave a shared session, verify provenance, export and reimport supported content, revoke a connected service and participate in a documented community decision.

## Private beta follow-through

Track the [181 release items](BACKLOG.md) individually. The first expansion adds photo posts, opt-in member discovery, hybrid memory search, mobile features, moderation tools and operational checks. See the [operator guide](ops/RELEASE.md). Live rollout requires separate validation.
