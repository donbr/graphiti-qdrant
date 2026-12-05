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
| 1 | `fix/pipeline-reliability` | `main` | [#9](https://github.com/donbr/graphiti-qdrant/pull/9) | `a2edf0fe45c320bd4db24d23fc413e9d54412f2b` |
| 2 | `feat/documentation-workflows` | `fix/pipeline-reliability` | [#10](https://github.com/donbr/graphiti-qdrant/pull/10) | `7198be412dbaca4acba196b2b6c359b12ee7791a` |
| 3 | `feat/fastembed-uploader` | `feat/documentation-workflows` | [#11](https://github.com/donbr/graphiti-qdrant/pull/11) | `355b6c5046ede7e936cdd5d901654bcf0855f5e1` |
| 4 | `test/platform-docs-quality` | `feat/fastembed-uploader` | [#12](https://github.com/donbr/graphiti-qdrant/pull/12) | `9d48e2c634e994d01ea2ab20fcd197727b5805fc` |
| 5 | `feat/deterministic-architecture` | `test/platform-docs-quality` | [#13](https://github.com/donbr/graphiti-qdrant/pull/13) | `f6a5e1dcb8d755e45f9aaef37aa8c1cea1f2c6b5` |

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

All five PRs are open and non-draft with the explicit bases above. Branches were pushed without force; main was not pushed, merged, or changed. Follow-up fixes were propagated through the stack with ordinary merges so published history was never rewritten.

Architecture CI passed on PR 13: [run 47570022519](https://github.com/donbr/graphiti-qdrant/actions/runs/47570022519). The final source/evidence revision `f6a5e1dcb8d755e45f9aaef37aa8c1cea1f2c6b5` also passed [run 47570388800](https://github.com/donbr/graphiti-qdrant/actions/runs/47570388800) (duplicate triggered run 47570388152 passed too). The concluding record commit changes only publication documentation; its final SHA is in the PR description and handoff.

The existing **Claude Code Review** workflow failed on all five initial PR runs, independently of the passing architecture job. Job logs show Claude initializing, returning `is_error:true` with one turn and zero recorded model usage, then `Claude execution failed: result is_error:true`; they expose no code-specific findings or detailed service error. The underlying authentication/service cause cannot be determined from the available logs, and no execution-output artifact was uploaded. This is recorded separately as an external review-service failure; credentials and the existing review workflow were not modified.

Initial failed review runs: [PR 9](https://github.com/donbr/graphiti-qdrant/actions/runs/47569936670), [PR 10](https://github.com/donbr/graphiti-qdrant/actions/runs/47569975742), [PR 11](https://github.com/donbr/graphiti-qdrant/actions/runs/47569978851), [PR 12](https://github.com/donbr/graphiti-qdrant/actions/runs/47569981507), [PR 13](https://github.com/donbr/graphiti-qdrant/actions/runs/47570022450).

Final recovery audit: the original checkout's binary working-tree patch is byte-identical to the saved patch, and its original untracked file set/content remains intact. Every original nonexcluded changed path occurs in the published stack. Source failures from all-source download failure remain in operational results. All five immediate-base diffs pass whitespace checks, including generated files and deletions.

Final observed workflow results and exact PR heads before this documentation-only receipt commit are saved in [ci-observations.json](publication/ci-observations.json). All initial and final Claude review runs failed with the same execution-service symptom; the architecture checks passed. The receipt preserves full SHAs and run links.
