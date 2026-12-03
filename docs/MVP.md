# MVP scope

Goal: one keyword -> recent notes -> note details -> bounded top-level comment sample -> SQLite -> local inspection and export.

Acceptance criteria:
- Offline demo runs without network or credentials.
- Live collection uses explicit consent and a per-run request ceiling.
- Search uses App V2's one-week filter; dates, metrics and text are not fabricated when missing.
- Duplicate note/comment IDs are consolidated within a run.
- Partial runs remain inspectable and failures are visible.
- A dataset is labelled by source, keyword, collection time and run status.
- Real API smoke test: one keyword, five notes, ten comments each; compare payloads to the platform and verify pagination and dates.

Not in scope: video downloads, reply trees, user profiles, distributed tasks, embeddings, autonomous agents, AI analysis, automated hot-list discovery. A later TrendRadar adapter can pass keywords to the same collector. AI analysis should consume approved, redacted exports with evidence IDs.

Live readiness gate: confirm provider authorisation and retention terms, then validate real responses, pagination, costs, field mapping and sample quality. Never treat a synthetic fixture as real evidence.
