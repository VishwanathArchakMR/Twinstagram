# Phase 12 · Twin pilot

## Try the features

On Canvas, enter a topic and choose **Find my earlier posts**. After confirmation, the app compares the draft against up to 80 of your own visible requests, offers and updates in this circle. It returns at most three sources with dates for review. This works across months without extending memory retention. Pausing memory disables recall. Nothing enters a prompt or a post automatically.

1. Save topics in **Twin**. Select **Find opportunities** to compare them and career skills against up to 200 active circle listings and a current Greenhouse watch. A circle filter excludes external results. The server excludes blocked authors and tracked roles. It returns up to eight matches with reasons. The existing seven-day watch runs independently. Stopping Twin discovery does not stop a watch. Stop the search under Career.
2. Save complementary topics with a second test account. Both people must opt into matching, share an eligible circle and accept an introduction. An exchange appears when both can help each other. The service compares matching topics, using each person's own wording. **Prepare a message** fills a form. It never authorizes a send.
3. Review both exact messages and the delay. The worker sends the first message at its next opportunity. It sends the second only if the conversation stays quiet for the chosen 5–720 minutes. A newer message from either side invalidates the next step. The entire permission expires after the chosen delay plus 30 minutes from approval. Stop it in Twin controls. An expired or revoked plan cannot send again. Standard chats are server-readable.
4. For a latest-question reply, use **Authorize a message** and select the latest-message checkbox. The whole question must match after Unicode, spacing and case normalization. Changing the conversation before dispatch skips the reply. No model controls outgoing text, recipients or authorization.
5. In **Memory**, review similar wording and decide whether to edit or forget cards. Exact duplicates keep the earliest expiry. Similarity alone never deletes anything. Memory remains capped at 24 cards and 90 days per save. Worker heartbeats purge expired memories and style records. Pausing prevents use in drafting. Previously published posts remain.
6. With a generator configured, approve up to eight lines for category suggestions. Clear first-person declarations use prefix rules. Only unresolved lines go to the model. Only category and index are accepted from the model. The browser uses the original text and requires a separate save. Use test notes only. Browser-only suggestions remain available.
7. In **Writing style**, supply 2–8 examples voluntarily. Overall and per-intent tones, length preference and punctuation pattern guide generation for 30 days. The examples are discarded. This estimates writing habits and makes no psychological diagnosis.

## Inference and storage

Back up before migrations 013 and 014. Upgrade all API processes and workers together. An older worker cannot interpret the new plan format. New SQLite snapshots and PostgreSQL backups omit grants, tasks and pairing. Keep workers offline when restoring older backups until stale permissions have been removed.

Set TWIN_MODEL and TWIN_EMBED_MODEL to models installed on an Ollama service on each API's loopback port 11434. Compose forwards the variables. Provision the model process separately in the same network namespace. The default database image does not bundle pgvector. On PostgreSQL with the vector extension installed and enabled by the operator, set TWIN_PGVECTOR=1. Leave it disabled for SQLite. PostgreSQL computes exact cosine over the eligible cached vectors. With 24 cards per user an approximate global index is unnecessary. Use a new model tag or clear the derived cache after replacing weights. No provider receives card data during ordinary lexical search.

A semantic request deduplicates uncached identical details, batches them and rechecks the active audience before caching. Removing a card cascades to its vectors. Ten model reservations per account per minute cover drafting, categorization, semantic search and discovery. A reservation may involve multiple inference calls. The benchmark measures latency. A live repeated single-card retrieval verifies the second search needs one embedding call instead of two. Financial cost depends on the deployment.

### Optional vector deployment

For a new isolated stack with its own empty PostgreSQL volume, set the staging environment described in [operations](README.md) and run `docker compose -p twin-vector -f compose.yaml -f compose.vector.yaml up -d --build db cache api api2 worker`. Keep the same project and override for subsequent operations. The initialization SQL creates the extension only for a fresh database. Existing deployments need a compatible image, a verified restore rehearsal and administrator installation of the extension in the target database. A missing extension blocks startup in vector mode. Keep the extension available on restore targets.

### Preferences and alerts

In Writing style, prefix two or more examples per category with `Request:`, `Offer:` or `Update:`. The matching tone overrides the overall tone for that intent. Saving new examples replaces the previous profile. In Twin matching, both people can select acceptable collaboration formats. Only a mutually allowed option appears in a reciprocal brief. Clearing choices, unpairing or editing topics withdraws those preferences. No meetings are booked.

The Career badge counts new links in a successful job watch. The worker compares the current results against the prior list. Marking a list seen affects only the links displayed at that moment. New arrivals persist until acknowledged, removed by the provider or expired. No applications are sent.

## Evidence and limits

[Model workflow](https://github.com/VishwanathArchakMR/Twinstagram/actions/workflows/twin.yml) runs with synthetic data in a disposable environment. [Reference run](https://github.com/VishwanathArchakMR/Twinstagram/actions/runs/51981683363) used Qwen 2.5 0.5B, all-minilm and PostgreSQL 16 with pgvector. The model ranked 8 of 12 retrieval targets first. Sparse concept matching ranked 12 of 12. Keep both signals. English passed the draft checks. Kannada and Hindi fell back to the original for language and numeric fidelity respectively. Review every draft. Regex checks detect a limited set of directives and changes to numbers, links, handles and scripts. They cannot establish semantic accuracy or prevent all injection attacks.

Run `python ops/evaluate.py --live` for retrieval and draft checks. Run `python ops/benchmark.py --live --samples 8` for timings. The optional held-out comparison accepts only explicitly consented cases. Never put private evaluation data in CI.

The CPU experiment in `ops/tune.py` trains small attention adapters and a classification head on a pinned SmolLM2 checkpoint. It uses 18 synthetic English notes. The pooled frozen baseline and tuned model both classified 9 of 9 validation notes correctly. A second set scored 8 of 9 after tuning. No accuracy gain has been demonstrated. Keep the adapter out of automatic decisions. The workflow retains its synthetic weights for seven days. With the workflow dependencies and base model cached, run `python ops/tune.py ./adapter` once in an environment with a new output directory. Use `echo "I built a robot" | HF_HUB_OFFLINE=1 python ops/tune.py ./adapter --classify` to test a single line.

Remaining work includes production database rollout, representative multilingual evaluation, broader longitudinal evaluation, richer opt-in personalization, broader opportunity sources, negotiated collaboration and production cost measurements. No infrastructure, paid inference or public release is enabled by this pilot.
