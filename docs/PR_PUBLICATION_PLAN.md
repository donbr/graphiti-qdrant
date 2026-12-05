# PR publication procedure and record

Approved execution date: 2026-12-05. Repository: `donbr/graphiti-qdrant`.

## Preservation and scope

Before assembly, remote main and all remote branches were fetched and open PRs checked. Only main existed, at `9a26fc9e60a72c2cd4b496ee303002a0771a6aab`; there were no open PRs. Original HEAD is preserved at `backup/publication-original-20261205` (`f950142e3b9ce0c5ceb4b69e5ecf21c7a69129b8`). The original checkout remains unchanged.

Local recovery files are under `/tmp/graphiti-publication/`: `working-tree.patch` (binary working-tree diff), `unpublished.patch` (complete tracked delta against remote main), `snapshot/` (nonignored changed and untracked files), and `manifest.json`. These backups are outside the assembly worktree. Ignored files and credentials were not copied. Backups under /tmp should be moved to durable storage by the owner if needed across machine cleanup.

Assembly uses `/tmp/graphiti-publication/worktree` and repartitions file/hunk changes instead of cherry-picking the mixed historical chain. [The manifest](publication/unpublished-manifest.json) accounts for every original changed file, original content hash, tracked hunk header, branch assignment, and resulting content hash. Untracked files are accounted for by their complete-file hash. Renames are represented as both deletion and addition. New correctness fixes, fixtures, and verification configuration are reviewed in their respective PR diffs.

## Procedure

1. Revalidate remote main, branch names, and open PRs; preserve original HEAD, patches, and nonignored untracked files before mutations.
2. Build each focused branch from its immediate predecessor in an isolated worktree; review its diff, including removals. Keep local operational output out of commits.
3. Fix correctness and add offline regression checks. Full mode must process usable results, incremental mode changed usable results, and deletion-only runs must reach sync. Require fresh valid subprocess manifests and preserve original deltas.
4. Validate uploader dimensions before initializing embeddings, including dry runs. Never recreate an incompatible collection.
5. Keep baseline counts explicitly dated; test MCP protocols against fixtures, paginated sampling, UTC collection-specific freshness, and diagnostic cross-model overlap.
6. Extract architecture from the final source tree; run freshness, deterministic repetition, and extractor tests. Review generated evidence and source discrepancies.
7. Push only the five publication branches without force and create non-draft PRs with the bases below. Do not merge, enable auto-merge, push main, refresh production data, or upload embeddings.
8. Monitor CI, repair failures introduced here, and report external service/configuration failures separately. Record URLs and heads here and in the final handoff.

## Stack and merge order

Always review against the immediate base. Merge in numeric order; retarget downstream PR bases as predecessors merge.

| Order | Branch | Base | PR | Implementation head |
|---|---|---|---|---|
| 1 | `fix/pipeline-reliability` | `main` | pending publication | `4cefe64091e2d7018bc601b0f9f6396a4b1cf169` |
| 2 | `feat/documentation-workflows` | `fix/pipeline-reliability` | pending publication | `24604dc6a96855c4be22278e8f8ac620786cf578` |
| 3 | `feat/fastembed-uploader` | `feat/documentation-workflows` | pending publication | `f31bcd555253ae80291e8c00283aaf6f7fb1df5e` |
| 4 | `test/platform-docs-quality` | `feat/fastembed-uploader` | pending publication | `56355ebc28378321546d53621181c1bb8e196462` |
| 5 | `feat/deterministic-architecture` | `test/platform-docs-quality` | pending publication | `f772a39efa6c56d0cb14b0e04272e2135bf611af` |

PR 5 implementation head identifies the source/evidence revision before this publication record is appended. Its final record commit is resolvable from the PR head and is included in the final handoff; a Git commit cannot embed its own hash.

## Verification

- PR 1: 37 passed, 2 live tests skipped; covers stale/missing/malformed manifests, usable/failed source separation, all-source failure, full/incremental selection, deletion-only sync, original delta preservation, and success-state preservation.
- PR 2: generator and reviewer CLI help/import smoke checks passed; inherited offline suite remains passing.
- PR 3: 49 passed, 2 skipped; both embedding choices, dimensions, unsupported vectors, dry-run ordering, hidden files and directories.
- PR 4: 93 passed, 2 skipped; both MCP servers, every returned source, count limits, fallback filters, explicit errors, baseline overrides, seeded paginated reservoir sampling, empty collections, and per-collection UTC recency.
- PR 5: 109 passed, 2 skipped, including all 16 extractor tests; freshness passed and all five artifacts were byte-identical on repeated extraction. Tests used the existing local Python 3.13 environment; extraction uses only the standard library.
- Ordinary verification: `uv run python -m pytest`. Live tests are excluded before collection or skipped unless `--live` is provided. Separate commands are documented in [tests/README.md](../tests/README.md). No production refresh, embeddings, live quality assessment, or upload was run.
- Architecture verification: `python3 scripts/document_architecture.py check` and `python3 -m unittest discover -s tests -p test_document_architecture.py -v`. Negative extractor tests intentionally print stale/syntax-error diagnostics.
- `git diff --check` is applied to each partition; generated architecture is checked against the assembled PR 5 tree.

## Exclusions and unresolved decisions

- `data/pipeline_state/audit_trail.jsonl` and `last_successful_run.json` are operational output. Their historical additions and current changes are excluded from all PRs, backed up locally, and ignored going forward.
- The existing `.vscode/settings.json` ignore rule is preserved. Ignored credentials, downloaded corpora, environments, and local outputs are never included.
- Unimplemented FastEmbed passage preprocessing, parallel embedding batching, and bulk `upload_collection` suggestions are removed from shipped-behavior guidance. Existing LangChain embedding behavior remains unchanged.
- Source membership and disputed URLs are unchanged. The extractor flags Cursor, OpenAI, Supabase, and Vue as downloader declarations without extraction strategies in `split_llms_pages.py`; both downloader dictionaries declare 13 sources but disagree on Supabase’s full-text URL. [Generated source scope](../architecture/generated/source_scope.md) preserves the discrepancy for a separate coverage/URL decision.
- Historical reports and older narrative timing/count claims remain historical evidence. The 2026-02-26 v1 corpus baseline is an observation, not a current service guarantee. MCP headers avoid asserting current live corpus counts.
- Current extraction is syntactic evidence, not proof of runtime behavior or narrative freshness; see [extraction instructions](../architecture/EXTRACTION.md).

## CI and publication status

Publication pending. Final CI observations and PR links are appended after branch publication.
