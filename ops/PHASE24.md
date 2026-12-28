# Phase 24 · Private daily briefs

## What the Twin does

From Memory, choose one saved goal, project or skill and one circle you belong to. Select Offers to find help or Requests to find people you can help. Confirm the seven-day watch. A scoped memory only works in its own circle. The earlier of the card expiry and seven days ends permission. A worker prepares the first brief and refreshes it 24 hours after each successful run. Refresh locally also works without a running worker.

Each run considers the 40 newest eligible topics from the last 30 days. Up to five results appear in Memory. The current account, blocks in either direction, hidden or moderated posts, prior introductions and revoked membership are excluded. Visibility is checked again on display. Open circle takes you to the original feed. A brief cannot send messages, apply for jobs, introduce people, publish posts or grant permissions.

Local ranking compares normalized terms and multilingual concepts with cosine similarity. The local threshold is 0.15. Helpful and hidden votes contribute signed similarity to eligible examples, averaged and weighted by 0.25. Feedback alone cannot make an unrelated post eligible. Hidden suggestions disappear immediately. A rating queues another local refresh. These are heuristic scores, not probabilities. Topic wording, generic terms and the candidate limit can affect relevance.

**Try semantic ranking** requires a separate confirmation each time. It reserves one model request under existing rate and simulated spending limits. Only the selected memory detail and eligible topic labels go to the API's loopback Ollama embedding service. The batch is capped at 3,360 characters. Topics from authors who disabled model requests are evaluated locally. No bodies, messages or account handles are added to the prompt. A similarity of at least 0.78 can qualify another match. A failed request retains the prior ranking. Revoking permission cannot recall input already processed by a model. Subsequent automatic refreshes use local ranking.

## Retention and controls

The database stores the permission, timing, ranking positions, short reason labels, post references and ratings. It reuses the original memory and posts. Stop brief clears the watch and ratings. Editing or forgetting the selected memory, leaving the circle, pausing memory, pausing or clearing Twin discovery, or disabling automation also cancels the watch. A moderator rollout switch can suspend access. The worker purges expired permissions. The account export contains brief state. Standard backups and SQLite imports omit the watch and feedback so restoration cannot restart it.

## Operating the feature

1. Keep registration paused and follow the [private release runbook](PHASE23.md). Back up and drain previous versions before migration 024. Deploy matching API and worker builds. Monitor twinstagram_oldest_brief_seconds. The beta gate fails above 300 seconds. Check worker health, rollout settings and database errors before retrying.
2. For model-free operation leave TWIN_EMBED_MODEL unset. For semantic ranking install the configured embedding model on the same network namespace as each API, listening on 127.0.0.1 port 11434. Use local weights and restrict network egress. Keep prompts and request bodies out of logs.
3. The Kubernetes renderer accepts --model-image, --model and --embed together. Provide an operator-built digest-pinned image with ollama on PATH and both model tags preloaded in /models, readable by UID 10001. Its only writable mount is /tmp. Every API replica gets its own sidecar. No application secrets are injected into it. Adjust CPU and memory limits to the chosen weights before deploying. The list probe checks the daemon. Test both actual models separately before admission.
4. Run python check.py and the mobile viewport flow in ops/beta_check.py. The PostgreSQL integration exercise covers worker execution, ratings and deletion. The Twin workflow uses disposable accounts, a real local embedding service and pgvector. Test the deployed model tags again using synthetic posts in a private circle. Confirm one semantic reservation, stop the brief and verify a subsequent run creates no results.
5. To roll back, stop workers, freeze admission and keep the schema-compatible API until an isolated restore is validated. Remove brief_items and twin_briefs records from provider snapshots before resuming workers. Never lower a schema marker to bypass compatibility checks.

This workflow is opt-in on the web. It has no native controls or push delivery. Real-world relevance, model capacity and latency need measurements in the intended beta environment.
