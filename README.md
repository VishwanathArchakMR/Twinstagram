# Twinstagram

**[Run the private preview](ops/FINAL_BUILD.md)** · With Docker Compose and Bash, run `bash start-preview.sh` from this checkout. Open [the local app](http://127.0.0.1:8765). Use synthetic accounts only. The Android and iOS Simulator builds need a separate HTTPS test server for online features.

A mobile-first social web app for finding collaborators in private circles. Share a request, match it to an offer, and open a conversation when both people agree.

[Full 10-phase roadmap](ROADMAP.md) · [Phase 2 operations and recovery](ops/README.md)

Use SQLite for local development or PostgreSQL, Redis and the alert worker for staging. The staging configuration requires external infrastructure.

## Phase 1 — Private memory

1. Open **Memory**. Save a goal, skill or project for 7, 30 or 90 days. Limit it to one circle if needed. Up to 24 details can be saved per account.
2. Pick Neutral, Warm, Direct or Professional in **Writing preferences**. Template drafting works without a model. The optional local drafting model gets the tone, intent and text you type. The server appends selected details after generation. Only a separate per-draft grounding checkbox allows the selected details to reach the local model.
3. On **Canvas**, check Twin assistance and expand **Include saved details**. Choose up to three. By default none are selected. Read the preview before approving. Current and future members of that circle can see the included details after publication.
4. Edit or forget a memory to remove linked pending drafts. Pausing disables tone and memory use and removes pending drafts containing selected details. It leaves discovery settings alone. Editing restarts the selected retention period. Expiry blocks use immediately. Expired rows are purged when the memory dashboard loads or a card is saved.
5. Search locally by category, detail or circle. Filter for the next seven days to renew an active detail for 30 days from today. Renewal preserves the draft links. Check the linked draft counts before forgetting several details together. Filtering out a selected card removes it from the selection. Review duplicates keeps the earliest expiry for each exact match within a category and scope.
6. Export your dashboard as JSON or clear memories, learned tone, preferences and memory history. History contains action names and times for up to 25 actions over 30 days. Published posts and previously exported copies or backups are separate. Remove a published post using Canvas if needed.

Memory is explicit. The app does not learn a style or extract personal facts from chat. Opt-in note classification sends selected lines to the configured model. SQLite files and exports contain plaintext. Keep them private, use test data, and do not commit them. Login and registration share a local limit of 30 attempts per client IP per minute. Shared Redis mode also limits authenticated API requests.

### Upgrade and recovery

The server initializes the original schema and applies numbered migrations automatically. Before upgrading an existing local database, stop the server and create a backup. For example, from the repository root with the virtual environment active, run

```sh
python storage.py twinstagram.sqlite before-upgrade.sqlite
```

To restore into a fresh database, run

```sh
python storage.py before-upgrade.sqlite recovered.sqlite
```

The utility refuses to overwrite files, checks database integrity and foreign keys, and removes active sessions from the copy. Set `TWIN_DB` to the recovered file before restarting the server. For PowerShell use `$env:TWIN_DB="recovered.sqlite"`. Verify the restored data before retiring the original. Snapshots contain private records and require separate secure storage and retention controls.

## Run on your computer

Use Python 3.12. From the repository root in Windows PowerShell, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

On macOS or Linux use

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open [Twinstagram](http://localhost:8000) in a browser. No frontend build or cloud keys are required. Use local test credentials. The SQLite database persists across restarts.

## Try the full flow

1. Create an account and start a circle called Builders. Choose Request, enter Kannada as the topic and write a short request for caption feedback.
2. Check Twin assistance, preview the exact text and approve it. Go to Circles and copy the invitation.
3. Open that link in a private browser window on the same machine. Register a different account and join the circle.
4. Publish an Offer with the same topic. The matching request gets a badge. Request an introduction from that card.
5. In the first window, open Inbox and accept the request. Open chat and send a message. Open the accepted chat in the second window. New messages appear while the conversation is open.

## Twin discovery

Open **Twin** after joining a circle. Enter topics under “I’m looking for” to see offers, and “I can offer” to see requests. For the example above, enter Kannada under “I can offer” in the second account. Choose a single circle or all current and future circles. Save, then request an introduction from a suggestion. The author still has to accept before chat opens.

- Discovery reads up to 500 recent eligible posts from the past 30 days on opening or refreshing Twin. It skips unpublished posts, your posts, hidden posts and introductions you have already requested. It does not send messages automatically.
- Unicode-normalized matching checks topics and post text. Exact topics rank first, then direct matches, total matches and recency. Results show one post per person and up to five people. Regular results and alerts use a small shared vocabulary in related.py. For example, “machine learning” can match “ML” and “Kannada” can match “ಕನ್ನಡ”. Cards show the alternate wording. Abbreviations may be ambiguous and language coverage is limited.
- Your topics and hidden post IDs are stored in SQLite and scoped to your account. Hide dismisses one post. Restore brings all hidden posts back into consideration. Pausing persists through edits. Discovery stops 30 days after saving. Forget removes the preferences and hidden list. Expiry alone leaves the settings available to renew.
- Existing databases get the new tables when the server starts.

### Optional semantic search

For the local development server, install a local embedding model in Ollama. For example, run `ollama pull embeddinggemma` and set `$env:TWIN_EMBED_MODEL="embeddinggemma"` in PowerShell or `export TWIN_EMBED_MODEL=embeddinggemma` in a POSIX shell before starting the API. This setting is separate from TWIN_MODEL. Use only a locally served model.

Save topics and choose **Find related topics** on Twin. This sends saved preference labels and eligible post topics to the server’s loopback [Ollama embedding API](https://docs.ollama.com/api/embed). No post bodies, messages or user handles are included in the embedding request. Vectors are discarded after the request.

Each search considers up to 64 recent unmatched posts within the regular 500-post window. It compares requests with skills you offer and offers with topics you seek. Up to three additional authors appear separately. The initial cosine cutoff of 0.78 is heuristic and needs evaluation on the selected model. Treat suggestions as possibilities. Failed or malformed model responses leave regular results available. Model search never runs automatically during publication or alert generation. The automated suite uses synthetic embedding responses.

### Optional match alerts

Save your topics and choose **Enable alerts** on Twin. When another member approves a new matching post, the server records its ID for you even if your browser is closed. Reopen the app or refresh to see the unread badge. The five most recent unread posts appear first. **Mark seen** removes an alert while keeping the post eligible for regular discovery.

Alerts are in-app only. They do not send email, push notifications or introductions. Pause suspends new alerts and hides existing ones. Turning alerts off or saving topics clears unread alerts. Forgetting your topics also removes the subscription. The server checks circle membership, scope, expiry, hidden posts and requested introductions before displaying alerts. Only the last 30 days are shown.

Local mode matches immediately. Staging queues alert jobs in the publication transaction and processes them with a separate worker.

## How it works

- Semantic HTML, responsive CSS and browser JavaScript modules use same-origin JSON endpoints served by FastAPI. SQLite holds accounts, hashed sessions, memberships, posts, introductions and messages. See [schema.sql](schema.sql).
- The separate Canvas badge uses opposite Request and Offer intents with the same topic in one circle. SQLite lower() provides ASCII case folding. Optional model search is separate from the Canvas badge.
- Drafts are private until the author approves. Assistance uses a labeled question template by default. To use Ollama, start a local model server and set TWIN_MODEL to an installed local model tag before launching the API. The adapter sends the preferred tone, post type and typed text to the local generation endpoint. No chat context is included.
- The invite is a reusable bearer link until its owner rotates it. Future members see previous posts. Removing a post also removes its dependent introductions and chats.
- Canvas shows the latest 20 posts per circle. Chat opens with the last 100 messages and streams updates over a WebSocket.

## Verify

Install Node 22+ for frontend checks. Run `python check.py` inside the virtual environment with port 8123 free. This runs the API tests, checks JS syntax and exercises two clients against a disposable API using DOM substitutes. It does not test browser rendering. Run `python -m unittest -v` for just the Python tests.

## Phase 3 · Identity and moderation

Open **Safety** to manage authenticator codes, passkeys, linked sign-ins, devices, blocks, appeals and account data. See the [setup and verification guide](ops/TRUST.md) before enabling providers or assigning moderation rights.

## Scope

Use sample data for local and staging checks. Invitations point back to the current origin. Standard messages and attachments are readable on the server. Abandoned drafts remain in the database. Account recovery requires a previously saved recovery code. Reviewed end-to-end encryption remains pending. Before public hosting, complete the independent assessment, review authorization and storage retention, and validate HTTPS, backups, scaling and access controls on the target infrastructure.

## Phase 4 · Social feed and community events

1. Create an account and a circle. Share its private invitation with a second person. Joining grants access to prior circle posts.
2. Open **People** to edit your display name and bio, follow a member or request friendship. These relationships affect ranking and the Following view. Each person must still belong to the audience circle.
3. In **Feed**, choose **Event**, pick the audience and enter a future time in your local time zone. Publish and use **Copy link**. Members can RSVP until the start time. A post link never grants membership.
4. **For you** ranks pinned updates first, then scores tags, relationships and reposts by followed members. **Latest** orders by publication time. Within each score the first post from each author appears before their second. **Following** shows followed members in chronological order, newest first. **My events** lists upcoming RSVPs by start time. Choose one circle and a publication window to narrow the search. Combine terms such as `@alex #design Mysuru` to require all three, with exact handles and tags. Each page shows up to 15 results per batch of up to 300 eligible candidates. Use **Search next batch** to continue even if a batch has no matches. Trends weight each distinct contributor per tag by recency within the batch (six hours, one day and seven days). Counts show posts before keyword filtering.
5. Use **Collection** to file a post in one private collection at a time. Stories can include a described photo when storage is enabled. They expire after 24 hours, cannot be saved and are purged by the worker or the next social feed request. Existing screenshots and database backups can outlast expiry.
6. Select the language and theme in the header. Navigation, social controls and key onboarding fields support English, Kannada and Hindi. Some older screens, prompts and server errors remain in English. Theme and language preferences stay in the current browser.

Run `python check.py` locally. With Playwright installed, run `CHROMIUM=/path/to/chrome python ops/social_check.py` for a desktop and emulated 360px mobile Chromium flow. Test real iOS and Android devices and assistive technologies before public rollout.

## Phase 5 · Live conversations

Open **Inbox** in two signed-in windows. Choose a shared circle for group chat or accept an introduction for direct chat. Membership grants access to earlier group messages. Removing a member deletes that person's group messages and prevents subsequent access. Deleting the source post removes its direct thread. Copies already downloaded to a device remain there.

- The active room uses an authenticated, same-origin WebSocket. The server reads committed changes about once a second and checks the session and audience on each pass. Reconnect requests use the last displayed sequence number and fetch batches of 100. Repeating a send with the same client ID returns the original sequence. Reloading the whole page starts a new visit with the latest 100 items.
- A typing indication expires after four seconds. Read receipts are optional for each visit. The latest shared position remains until cleared. A receipt requires the conversation to be focused and scrolled to the end.
- Attach a PNG, JPEG, PDF, plain text, WebM, MP4 or Ogg file up to 2 MiB. Voice recording stops after one minute. Attachments are stored in the database and checked against room access on download. Shared staging and production require ClamAV for new uploads. Use trusted fixtures locally.
- **On-device help** uses up to 30 visible text messages for a recap or six for a reply draft. If a compatible browser model is already available, the browser runs it locally. Otherwise the tab selects excerpts or suggests a template. No chat text goes to a remote AI API. Review each suggestion before sending.

### Phase 14 · Communication pilot

- **Earlier messages** loads another 100 live messages at a time. Search by sender, text or filename in loaded history. Search runs inside the tab. While filtering, automatic read receipts pause. **Questions and plans** extracts recent questions, commitments and dates using English keywords. Suggested replies stay in the composer for review.
- **Record voice** starts a one-minute timer. Stop to listen, discard, replace or send the recording. Voice and file uploads require standard mode. The shared text key does not encrypt attachments. Production uploads still require scanning.
- **Join with audio** or **Join with video** enters a shared circle call. Everyone in the circle can join, including members joining after the call starts. Four seats are available, one per account. Check participant names before sharing. Use the microphone and camera controls or leave with **End call**. Ending a group call releases your own seat. A disconnected client’s seat expires after 30 seconds without a heartbeat.
- The browser uses a peer-to-peer WebRTC mesh. Network addresses can be visible to peers. Joining requires a secure context and device permissions. Blocked accounts cannot join the same call. Membership removal drops the affected seat. Push can alert opted-in devices when a call starts. Open Inbox to see active calls and choose one. Alerts can arrive late. No automatic answering.
- Run `python check.py` and `CHROMIUM=/path/to/chrome python ops/live_check.py`. The browser test uses virtual devices and three isolated sessions. Physical devices, relay operation, production push delivery and independent security review still need external verification.

### Private text preview

In a direct or circle chat, open **Private text**, create a random recovery key and save it privately. Give each intended participant the key through a separate trusted channel. All participants must paste it, unlock and compare fingerprints independently before use. To recover protected messages on a new device, reopen the conversation and unlock with the same key. Losing the only copy loses access. Never paste the key into a message.

The browser uses Web Crypto AES-GCM with a random IV per text and binds the conversation, author and client message ID. The key stays in tab memory while unlocked. Standard messages, files, calls, sender and timing metadata are outside this protection. Anyone holding the shared key can impersonate a participant. The fingerprint identifies the shared secret. Device identity remains unverified. This experiment lacks independent review, device identity verification, automatic rotation and forward secrecy. Use sample data only.

### Calls and notifications

Open the direct conversation to place or answer a call. Choose **Audio call** or **Video call**. The recipient must answer before granting microphone or camera access. Closing the chat stops capture. WebRTC uses direct connectivity by default. For calls across restrictive networks, set TWIN_ICE_SERVERS to a JSON array of browser ICE server settings. These settings are visible to participants. Use short-lived relay credentials. Signaling is stored for delivery with a 40-second lifetime and expired rows are purged by the worker or subsequent signaling.

Web Push is opt-in and requires HTTPS or localhost. Configure TWIN_VAPID_PUBLIC (base64url), TWIN_VAPID_PRIVATE (server-only VAPID key) and TWIN_VAPID_CONTACT (mailto URI) before enabling it in Inbox. Supported push hosts are listed in live.py. The service worker shows “New activity” or “Incoming call” without identity or content. Delivery is best effort and subscriptions expire with the session. SQLite to PostgreSQL transfer excludes temporary signaling and push endpoints.

Run `python check.py` and `CHROMIUM=/path/to/chrome python ops/live_check.py` with Playwright installed. The latter uses disposable accounts, virtual media devices and a network interface that permits WebRTC. Verify real push delivery, relay connectivity and cross-device media on staging before rollout.

## Phase 13 · Social networking pilot

- In **People**, add your creator focus and choose a profile accent. Your profile stays inside shared circles. In **Explore**, opt into a separate introduction to publish text updates for all signed-in members. Each update requires confirmation. Search updates and introductions together. Updates are ranked by matching interests within groups of 30. Removing your introduction deletes all your updates. Blocking and moderator hiding filter both surfaces.
- Under **Feed → Personalize my feed**, choose up to 12 interests and 12 muted tags. Your own posts, direct links and saved collections bypass tag muting. Access checks still apply. **Repost in circle** references the original post inside the same circle. Removing membership removes the member’s reposts. Owners can pin a post, write guidelines and pause invitation acceptance under **Circles**.
- Open **Studio**, render a poster, carousel or reel and review the preview. Choose **Publish as a 24-hour story** for immediate or scheduled publication. Upload limits remain 2 MiB per brief and up to 15 seconds of silent edited video. **Stories** and **Reels** show one item at a time with native playback and item selection. When a video ends, the viewer advances within the page. Expired story assets stop serving even before cleanup. Previously downloaded copies can persist.
- **Explore → My last 30 days** shows the top ten posts from your latest 100 visible circle posts by other members’ reactions, comments and reposts. Private collection saves stay private.
- Search uses a time and row cursor between batches. Rankings, trend counts and keyword filtering apply within each batch. Live changes can shift page contents. This pilot has no anonymous public feed, cross-circle reposts, large-scale search benchmark or external recommendation service.

Run `python check.py` and `python ops/social_check.py` with Chromium available. The integration harness also exercises the PostgreSQL migration and social actions across two API instances.

## Phase 12 · AI Twin pilot

See [model evidence, setup and limitations](ops/TWIN.md). Use **Twin → Opportunity shortlist** to rank current opportunities. **Twin → Plan a follow-up** supports two approved messages in an accepted direct chat. **Memory → Review similar details** compares only cards with a matching category and audience. Optional AI note classification suggests categories for review.

## Phase 6 · Twin controls

**Find context.** Save a skill, goal or project in Memory. On Canvas, enter a topic and choose **Suggest relevant memories**. Search ranks at most 24 active, eligible cards by cosine similarity using stored term and multilingual concept vectors. The first search builds the sparse index. Removing a memory also removes its vector. Choose **Include** on up to three results. Review the exact facts before publishing.

**Optional model grounding.** With TWIN_MODEL configured on the local Ollama server, a separate per-draft checkbox lets the model read only the selected facts. Unchecked drafts keep those details out of the prompt. The server appends selected facts verbatim, rechecks memory consent before storing the draft and checks eligibility again before publishing. Treat model output as a draft requiring human review. Generation and semantic lookup share a limit of ten model requests per account per minute. Generation requests allow 384 output tokens, a 4096-token context and a 15-second timeout. Semantic lookup limits a batch to 80 labels, 3360 characters and a 12-second timeout. These usage limits do not measure actual hardware costs.

**Writing style.** Under Twin controls, submit two to eight examples of your own writing and check the consent box. A heuristic classifies the tone from words, punctuation and sentence length. The service saves overall and optional intent-specific tones, example count, length and punctuation categories, and expiry. The inferred tone takes priority on assisted drafts for 30 days unless you forget it or pause memory. No training uses chat history. Kannada and Hindi fallback templates have fixed endings.

**Find opportunities.** Enable alerts to monitor matching requests, offers and future events. Opt into Twin matching separately for seven days. Both members must opt in, have active topics, share an eligible circle and have complementary interests. Each sees the other handle, a shared circle and the matching topics in their own wording. Editing your topics cancels your sharing permission. Blocking prevents matching.

**Approve a task.** Under Twin controls, choose one accepted direct conversation, enter exact outgoing text and review the confirmation. Leave the trigger empty to schedule one send. Otherwise an exact incoming standard text message can queue a reply. No model generates the outgoing message. Group chats, protected messages, attachments and automated replies cannot trigger another rule. These standard replies are server-readable.

- Each permission lasts up to 24 hours and allows at most three replies, one scheduled send or one conditional two-message plan. Each account may hold five active permissions with one per chat.
- Run `python worker.py` against the same database as the API for unattended execution. Compose includes this worker. **Run next due task** processes one due task for your own account manually.
- **Revoke** cancels one permission. **Stop all messages** cancels all pending permissions. Pause and forget also revoke messaging permissions. A committed send cannot be recalled. Review the latest 20 receipt entries in **Action history**.
- Migration preserves receipts but leaves active permissions, queued tasks and pairing consent behind. Stop the old worker before cutover. Obtain fresh permission on the destination.

**Evaluation.** Run `python check.py` for ownership, memory exclusion, disclosure sentinels, expiry, blocking, concurrent workers and queued cancellation. Run `python ops/evaluate.py` for 12 synthetic retrieval pairs, three tone examples and three template fact checks. English, Kannada and Hindi probes check script and numbers, not full translation quality or factual entailment. This is a regression set, not independent validation.

For live checks, configure TWIN_MODEL and TWIN_EMBED_MODEL locally and run `python ops/evaluate.py --live`. For an already trained candidate set TWIN_TUNED_MODEL and add `--comparison /private/held-out.jsonl`. Supply 1–50 approved examples with fields `consent` (true), `body`, `fact`, `required` and `forbidden`. Keep the file outside the repository. Compare base retrieval, tuned generation alone and tuned retrieval on the same held-out examples. The command reports aggregate exact-string hits, prohibited-string hits and mean response latency. It does not train a model.

## Phase 7 · Creative Studio

Choose **Studio** after joining a circle. Save a title, visual description, palette, audience and up to five lines of copy. The title and brief accompany the published media as readable text. Each project is immutable so its release and final approval refer to the same source and audience. Create a fresh brief for a revision.

- **Poster** creates one typographic design. With no source, the built-in renderer draws a landscape from the brief. With a JPEG or PNG, it crops the photo and adjusts contrast and color.
- **Carousel** uses two to five slides. Supply lines of copy, photos or both. When the counts differ, the shorter list repeats. Viewers can move through the slides using keyboard-accessible controls.
- **Reel** generates silent 540 × 960 MP4 slideshows at two to five seconds per scene. Alternatively, submit one MP4 or WebM clip to select a start time, crop, filter and mute up to 15 seconds. The feed has a Reels view, native playback controls, descriptions and range requests. The original soundtrack is omitted.
## Phase 15 · Advanced Creative Studio

**Build a reel.** In Studio, enter a title and an idea. **Build automatic reel** splits the idea into editable captions on the server without calling a model. Rearrange the lines with **Move up**. Files stay in upload order. Choose Still, Zoom or Drift and a pace of two to five seconds. The complete sequence must fit 15 seconds. For a video source, use Still, choose a trim point and optionally burn captions into the clip. Each line starts at its scene boundary. The final line stays until the clip ends. These are authored captions, not speech transcription.

**Optional models.** Configure only trusted services on the loopback interface of each process that needs them. In Docker this means the container network namespace. Model services and weights are supplied separately. Disabled features stay hidden. A failed model request leaves the project unpublished. Provider output needs human review.

- **Draft AI captions** uses `TWIN_MODEL` with the local Ollama server. Only the idea and planning instructions are sent. It proposes two to five editable lines, with 12 attempts per account per hour.
- **Image generation and editing** use `TWIN_STUDIO_AI=1` with a Stable Diffusion WebUI-compatible server on port 7860. The image option requests one background per scene through `/sdapi/v1/txt2img`. Photo editing sends one cleaned JPEG to `/sdapi/v1/img2img`. Provide visual direction separately to keep it out of the published text. A 20-render daily budget can represent up to 100 image requests.
- **Video generation and editing** use `TWIN_STUDIO_VIDEO=1` and require an operator-provided adapter. Twinstagram posts JSON to `http://127.0.0.1:7861/v1/render` with `prompt`, `width`, `height`, `seconds` and `audio=false`. Editing also supplies `mime` and `source`, the original base64 clip including any audio. The adapter must return raw MP4 up to 3,500,000 bytes. Studio scans under the configured policy, removes audio and metadata, applies the selected look and renders captions. The bundled renderer can make animated slides without this service.
- **Source consent.** Only select AI editing for an object or scenery with no people. Explicit permission is required before a source is sent. A declared subject prevents model edits. Standard source projects retain their existing approval and withdrawal rules.
- **Verification.** Run `python ops/studio_check.py` to encode and decode a synthetic reel. On a configured test host, add `--image` or `--video` to exercise actual model services without private uploads or publication. Automated contract tests use simulated inference and real rendering.

**Publishing calendar.** Times are displayed in the browser’s time zone. Review the preview and the audience, then schedule a post or a 24-hour story. **Change time** checks the prior due time to prevent overwriting a newer schedule. Expiry starts on actual publication. Worker backlog and rate limits can delay a post. Run a worker continuously for scheduled work.

Choose **Render preview** for an immediate render or **Queue render** to let the worker handle it. Review the actual output, accessible description and audience before publishing. To schedule, enter a local time within 30 days. Run `python worker.py` against the same database for unattended renders and publication. **Cancel schedule** keeps a private preview. **Delete project** removes the sources, renders, pending work and linked publication. Current and future circle members can see published posts. Previously downloaded copies can outlive deletion.

### Consent and safety

Use only material you have rights to use. For a depicted person, enter their handle before saving. The project supports one declared subject who must belong to the same circle. They see the original source and brief in Studio and confirm using their account password and any configured authenticator. Original video sources may include audio. The subject can withdraw before, during or after rendering and publication. A withdrawn project cannot store or publish a late render result. Blocking between creator and subject or removing either member withdraws the project.

This check establishes control of the named account. It cannot prove who appears in an upload or identify an undeclared subject. Face and voice cloning are disabled. AI and graphic outputs carry synthetic labels. Declare synthetic uploads explicitly. Use **Report rights or abuse** in Feed to file a moderation report.

Each account has 20 render attempts in a rolling day, 15 saved briefs per hour, 30 retained projects and a 2 MiB total source limit per project. Assets are database-backed for the private build. Use trusted test media until isolated transcoding, content scanning, durable object storage and real-device validation are available. The embedded raster font has limited script coverage. The original Unicode text remains available beside the media.

Run `python check.py` and the browser exercise in `ops/social_check.py`. The tests cover render quotas, simulated AI responses, approval, cancellation, source access, withdrawal, playback and seeking. PostgreSQL scheduling is exercised by `ops/integration.py` on a disposable database.

## Phase 16 · Personal wellbeing

**Wellbeing** is optional. Select a feeling to save one check-in per UTC day. Energy and what would help are optional. Choose a feeling again to replace today’s entry. The seven-day view shows gaps without guessing how you felt. Delete today’s entry directly, or open **Last 30 days** to remove a recent entry. Monthly counts cover the preceding year.

**Choose a plan** asks separately for permission to personalize suggestions. Pick a goal (Pause, Focus, Connect or Reflect) and 2, 5 or 10 available minutes. The server ranks a small set of activities using explicit choices. Today’s request takes priority over the standing goal. The ranking also considers today’s feeling and energy, repeated requests in the past seven UTC days and activities marked helpful. The dashboard shows up to three different categories with reasons. Hide any suggestion or restore it under **Manage feedback**. No chat, feed, Twin memory, career, wearable or external model data enters this ranking.

- Check **Adapt this page** to let today’s energy or feeling select a quieter or brighter Wellbeing layout. Explicit energy takes precedence. The manual calm display overrides adaptive styling. Other tabs never use mood to change their appearance.
- Optional reminders appear on the Wellbeing dashboard after 10, 20 or 30 visible minutes in this visit. The tab tracks this locally after opening Wellbeing. Restart the reminder when ready. It sends no push notification.
- **Help me respond** combines a chosen situation, tone and intent into a private, editable reply starter. Drafts stay in the page until you leave Wellbeing. Copying is manual. The app never sends these drafts automatically.
- **Turn off and erase plan** removes preferences and feedback while keeping check-ins. **Disable and erase wellbeing** also removes check-ins, imported steps and preset support posts from the active database. Account export includes saved plans and ratings. Existing backups may retain earlier data.

This pilot uses transparent rules and preset language. It provides no diagnosis, mental health monitoring or emergency support. Independent review and direct Apple Health and Health Connect sync remain pending.

## Phase 8 · Career and wellbeing

**Career** works independently of Wellbeing. Save a private profile and attach portfolio claims with HTTPS evidence links. Opt into sharing to show the profile and portfolio to members of shared circles. Returning to private cancels pending invitations. Existing collaborations and separately posted openings stay in place.

## Phase 17 · Professional networking pilot

- **Profile and Network.** Share your stage, weekly availability, interests and complementary skills only if you want other members of shared circles to see them. Zero hours leaves availability unspecified. If you choose Co-founder, others seeking co-founders appear first. The ranking considers skills needed in both directions, shared interests, similar hours, project stage and common skills. The directory shows up to 40 profiles from 500 shared membership matches. Reasons describe self-reported information.
- **Jobs.** Save private target terms, role type and work arrangement. The dashboard ranks up to 200 active circle listings by skill coverage and preferences. Select Reset preferences to erase the saved criteria. Missing skills are grouped by demand with example listings. Greenhouse matches use keywords in the title and location. The board receives no career profile. Employers and listing details are unverified. Tracking never submits an application.
- **Projects.** Invite one person from Network and optionally enter up to four more handles from that circle. The fixed roster, title and goal are visible to invitees. All must accept before work starts. Declining cancels the pending project for everyone. Any active member can create, assign and complete tasks. Due dates are calendar dates compared with UTC. After at least one completion, propose a shared outcome. Every other member must confirm the exact text before it becomes résumé evidence. A revision clears prior votes. Blocking between participants hides the project and its résumé entry for everyone. A participant leaving the circle deletes the workspace. Either member can delete a pair workspace. Only the creator can delete a larger active workspace.
- **Résumé drafts.** Build the full version from your headline, declared skills, portfolio claims and confirmed outcomes. Alternatively, choose **Tailor resume for role** in Jobs or enter a target in Profile. Exact skill matches appear first. Keyword ranking works offline from external services. With `TWIN_MODEL` configured and the AI checkbox selected, the local Ollama service receives target text and up to twelve candidate evidence texts. It selects up to six evidence indices. The server validates those indices, rechecks source records and builds the draft from original text. Invalid selections fail without inserting model-written claims. Review attribution before downloading or printing to PDF. Previously downloaded files stay on your device.

**Wellbeing** is off by default. Check in once per UTC day or replace today's entry. The dashboard shows 30 days. Calm display is user-selected. Opening the enabled dashboard starts a local visible-time counter for this visit. Edit supportive reply starters locally. Support topics show seven-day counts of preset notes to opted-in users without handles. Selections are stored by account.

Step imports need separate permission. Choose a daily JSON export such as `{"day":"2026-12-25","steps":3400}` using a date within the last 30 UTC days. There is no live device connection. Revoking step permission clears imports. Disabling Wellbeing erases all its stored entries from the active database. Entries otherwise persist beyond their dashboard display windows.

Run `python check.py` for the API suite and `python ops/growth_check.py` with Playwright Chromium for the three-account flow. Set CHROMIUM to use an installed browser. The PostgreSQL integration suite repeats collaboration and checks career visibility across two servers.

## Phase 9 · Pocket and beta rehearsals

Open **Pocket** from the signed-in navigation. The installable web app has a private draft editor with optional offline storage, manual sync and conflict review. Copy into Canvas to preview a post. A billing simulator exercises a spending cap, renewal and cancellation with no real charges.

The Expo project in [mobile](mobile/) is an Android and iOS companion for existing accounts, private draft sync and opt-in notifications. See the [private beta runbook](ops/BETA.md) for setup, measured local load, failover limits and remaining release gates. Public enrollment and live billing have not been launched.

## Phase 10 · Orbit

Open **Orbit** in the signed-in navigation and join a circle room. Move around the 5×5 board, change your avatar gesture and pin a short idea. The keyboard-accessible board works without WebGL. **Show 3D** adds a rotatable scene. Supported WebXR browsers can offer an immersive view. Headset and real-device validation remain open.

Try a two-member vote, sign an original text card, verify it from the other account and export it before archiving. A one-hour connection can read one signed card. Revoking access stops subsequent requests. See [Orbit setup, limits and acceptance checks](ops/ORBIT.md).

## Private beta expansion

- **People** supports circle-only profile photos and covers with object storage enabled. **Canvas** and **Feed** support described photos in updates, events and stories. Search older posts in batches.
- **Explore** is an optional directory and update board for signed-in members. It never republishes the circle profile or private content. Authors see their own 30-day post interactions. Blocking and moderator hiding apply to discovery.
- **Memory** extracts suggestions from pasted notes using local language rules. Review each before saving. Consolidation removes identical details within one category and scope and preserves the earliest expiry. **Canvas** can opt into hybrid local embedding retrieval.
- **Career** tracks a listing through application stages and includes private notes. Removing the listing deletes associated tracker entries. Build a resume and select Print or save PDF to use the browser print dialog. Wellbeing offers private check-in counts by month over the preceding year.
- **Support** provides member tickets, an incident queue and moderator controls. Orbit streams updates to authorized members with a polling fallback.
- **Mobile** now includes a paginated feed, photo selection, camera capture, post review, Twin topic editing, standard chat, Studio previews and job tracking. Chat refresh is manual. Protected conversations still require the web client. SecureStore can retain a short draft copy for recovery after signing in. Signing out locally clears that copy. Remote revocation cannot erase disconnected devices.

See [deployment and limitations](ops/RELEASE.md) and [the full release checklist](BACKLOG.md).

### Public career sources

In Career, look up a public GitHub repository before adding portfolio evidence, or enable a seven-day Greenhouse job search. Both are optional. The search can be stopped at any time. Combine title and location terms such as `Python remote`. If a board is temporarily unreachable, previous matches stay visible with a warning. The separate circle application tracker supports stage filters. **Export applications** downloads all accessible tracked entries including private notes in plaintext JSON. Keep the file private. See [provider access and local benchmarks](ops/RELEASE.md#career-provider-checks).

## Phase 18 · Navigation, languages and offline writing

The web app uses a side menu on wide screens. On smaller screens swipe through the sections or open **Menu** to show all destinations. Pocket shares the main language and theme settings. After the editor reports that it is ready, choose **Save on this device** to enable offline editing. Opening the home page offline takes you to Pocket. Reconnect and select **Sync draft** to compare changes. Browser copies are readable by anyone using that browser profile and survive sign-out. Remove them before sharing the device.

On Android and iOS, choose **Offline notebook** on the sign-in screen to write without a connection. Explicitly save up to 400 UTF-16 units in Expo SecureStore. The note is device-local, separate from account drafts, and accessible from the sign-in screen even after logout. Use **Erase note** to remove it. Account drafts still require sign-in and manual sync. Feed, messaging and publishing need connectivity.

English, Kannada and Hindi are available for mobile navigation, sign-in, key actions and offline writing. Some detail screens, errors and billing controls remain in English. Native-speaker review is pending.

Run `python ops/pocket_check.py` with Playwright Chromium or `WEBKIT=1` for WebKit. In `mobile/`, run `npm ci` and `npm run check` for both Expo exports. Before release, verify offline save, cold launch, note erasure, keyboard layout, large text and screen readers on physical Android and iOS devices. Signing, push credentials and store distribution are separate release steps.

## Phase 19 · Safety and privacy

Open **Safety** on the web to manage model use, automated replies, incoming requests and follows, or sign out other devices. **My reports** shows moderation outcomes. The [privacy and review guide](ops/TRUST.md#phase-19--account-controls-and-moderation) covers migration 020, worker behavior, data exports, appeal handling and remaining limitations.

## Phase 20 · Scaling and beta operations

[Cloud deployment and recovery runbook](ops/PHASE20.md) covers the Kubernetes generator, bounded PostgreSQL pools, liveness and readiness, private Prometheus metrics, account caps and a read-only beta check. Restored Studio schedules require fresh approval. Pocket adds simulated refunds and optional Plus request quotas. No payment processor or live public deployment is enabled.

## Phase 21 · Controlled beta admission

Read the [product audit and release decision](ops/PHASE21.md) before upgrading. Compose now starts with registration paused. Operators can issue expiring single-use invitations in Support, and staging and production Studio renders use the worker. Use `python ops/product_audit.py` to check all 181 inventory entries.

## Phase 22 · Pilot features and reliability

[Read the updated inventory and rollout guide](ops/PHASE22.md). Migration 022 adds optional verified email recovery, simulated renewal and usage settings, and creator credits. The web app adds Orbit circle audio, matching local copies against Studio outputs and experimental protected file downloads in local builds. Live payments remain disabled. Keep public registration paused.

## Phase 23 · Private beta operations

[Run the private cohort checks](ops/PHASE23.md) before issuing invitations. Migration 023 adds a shared moderator pause and an encrypted delivery queue for recovery codes. Staging and production email now require a shared TWIN_MAIL_KEY. Deploy matching API and worker versions together. Registration stays paused by default in both environments.

## Phase 24 · Private daily briefs

In **Memory**, open **Daily brief from this memory** on one saved card. Choose a circle and either offers or requests. Twin prepares up to five suggestions each day for up to seven days. Rate suggestions to change the next ranking or stop to clear the feedback. Optional semantic ranking uses one explicit model reservation. [Read the deployment and verification guide](ops/PHASE24.md) before enabling this feature.

## Phases 25–29 · Cross-platform beta

[Review the release guide](ops/CROSS_PLATFORM.md) before upgrading. The web client adds a Twin dashboard, searchable navigation and system appearance. The native client now supports private memory, brief controls, filtered feeds and discussion. Backends should be upgraded before clients. These changes require no migrations beyond 024.
