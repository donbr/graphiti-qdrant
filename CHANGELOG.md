# Changelog

## 2026-12-05 — Pipeline reliability

- Require fresh, valid invocation manifests and keep failed sources separate.
- Process usable sources in full mode, retain detected deltas, synchronize deletions.
- Preserve successful state on failure and record partial results in the audit trail.
- Keep operational state local and ordinary verification offline.
