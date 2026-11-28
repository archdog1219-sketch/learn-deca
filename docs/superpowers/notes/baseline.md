# Baseline (before pruning), 2026-11-23

Upstream commit: 1284116 (HKUDS/DeepTutor main). Python 3.14.5, Node 26.0.0.

- Python: `pytest tests deeptutor/learning/tests --continue-on-collection-errors` →
  154 failed, 12877 passed, 213 skipped, 43 errors (27 collection errors).
  Collection errors come from optional deps not installed (llama_index, dateutil,
  pymupdf, telegram, slack_sdk, numpy) in features that are pruned in Tasks 2–3
  (rag, calendar, partners channels, research). Failing-test list kept locally.
- Web: `npm run typecheck` exit 0; `npm run test:unit` exit 0.

## Prune rule (Tasks 2–3)
Delete a feature package if fewer than 10 import sites outside it reference it;
otherwise unregister its router and nav entry (hide) and note it for later.
