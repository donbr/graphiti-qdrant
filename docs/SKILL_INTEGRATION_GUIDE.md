# Skill Integration Guide

**Generated:** 2026-02-13 11:32:50

This guide explains how the incremental documentation pipeline skills work together.

## Pipeline Skills Overview

The incremental pipeline consists of 3 processing agents coordinated by 1 orchestrator:


### **Agent 1**: docs-change-detector

**Description:** Monitor documentation sources for updates using HTTP headers and content hashing. Use when you need to check if documentation has changed, detect updates across multiple sources, or perform incremental documentation refresh. Trigger on 'check for doc updates', 'detect changed documentation', 'what docs changed', or 'run change detection'.

**Documentation:** [`.claude/skills/docs-change-detector/SKILL.md`](.claude/skills/docs-change-detector/SKILL.md)


### **Agent 2**: docs-incremental-processor

**Description:** Process only changed documentation pages using page-level delta detection and AI-driven deduplication. Use when you need to process documentation incrementally, generate page deltas, or deduplicate similar content. Trigger on 'process changed pages', 'generate page deltas', 'incremental doc processing', or 'deduplicate pages'.

**Documentation:** [`.claude/skills/docs-incremental-processor/SKILL.md`](.claude/skills/docs-incremental-processor/SKILL.md)


### **Agent 3**: docs-qdrant-sync

**Description:** Sync documentation deltas to Qdrant using intelligent upsert/delete operations with snapshot-based rollback. Use when you need to sync pages to Qdrant incrementally, create snapshots, or perform safe database updates. Trigger on 'sync to qdrant', 'upsert pages', 'create snapshot', or 'incremental qdrant update'.

**Documentation:** [`.claude/skills/docs-qdrant-sync/SKILL.md`](.claude/skills/docs-qdrant-sync/SKILL.md)


### **Orchestrator**: docs-pipeline-orchestrator

**Description:** Coordinate the 3-agent incremental documentation pipeline with state tracking, error handling, and cost analytics. Use when you need to run the full pipeline, orchestrate incremental updates, or manage pipeline state. Trigger on 'run docs pipeline', 'incremental doc update', 'refresh documentation', or 'orchestrate pipeline'.

**Documentation:** [`.claude/skills/docs-pipeline-orchestrator/SKILL.md`](.claude/skills/docs-pipeline-orchestrator/SKILL.md)


## 3-Agent Workflow

```mermaid
graph LR
    A[docs-change-detector] --> B[docs-incremental-processor]
    B --> C[docs-qdrant-sync]
    D[docs-pipeline-orchestrator] -.coordinates.-> A
    D -.coordinates.-> B
    D -.coordinates.-> C
```

### Data Flow

1. **Agent 1 Output:** `data/interim/delta/changed_sources.json`
   - Lists sources with HTTP header or content hash changes
   - Input for Agent 2

2. **Agent 2 Output:** `data/interim/delta/delta_pages.json`
   - Page-level deltas (new, updated, deleted)
   - Includes SHA-256 hashes and semantic deduplication results
   - Input for Agent 3

3. **Agent 3 Output:** `data/interim/delta/sync_report.json`
   - Qdrant sync results (upserted/deleted point counts)
   - Pre/post-sync snapshot names for rollback
   - Final pipeline state

### State Tracking

**Pipeline State Files:**
- `data/pipeline_state/last_successful_run.json` - Latest run metadata + cost analysis
- `data/pipeline_state/audit_trail.jsonl` - Append-only event log

**Rollback Support:**
- Pre-sync snapshots: `data/processed/snapshots/{collection}_{timestamp}_pre.json`
- Post-sync snapshots: `data/processed/snapshots/{collection}_{timestamp}_post.json`

## Manual Skill Invocation

### Run Individual Agents

```bash
# Agent 1: Detect changes
uv run python scripts/download_llms_raw.py --check-only

# Agent 2: Process deltas
uv run python scripts/split_llms_pages.py --changed-only --with-deltas

# Agent 3: Sync to Qdrant
uv run python scripts/sync_to_qdrant.py --delta-manifest data/interim/delta/delta_pages.json
```

### Run Full Orchestrated Pipeline

```bash
# Incremental mode (default)
uv run python scripts/run_pipeline.py

# Full mode (re-process everything)
uv run python scripts/run_pipeline.py --mode full

# Dry-run (check environment)
uv run python scripts/run_pipeline.py --dry-run
```

## Error Handling

**Agent 1 Failure:**
- Safe to retry (read-only operations)
- No Qdrant state modified

**Agent 2 Failure:**
- Delta manifest incomplete
- DO NOT run Agent 3 until fixed
- Check `data/interim/delta/delta_pages.json` for errors

**Agent 3 Failure:**
- Pre-sync snapshot created before any changes
- Rollback using: `uv run python scripts/sync_to_qdrant.py --rollback <snapshot_name>`
- Check `data/interim/delta/sync_report.json` for snapshot name

## Cost Analysis

View pipeline cost savings:

```bash
# Latest run cost analysis
jq '.cost_analysis' data/pipeline_state/last_successful_run.json

# Average savings across all runs
jq '.cost_analysis.savings_percent' data/pipeline_state/audit_trail.jsonl | \
  awk '{{sum+=$1; count++}} END {{print "Avg savings: " sum/count "%"}}'
```

**Typical Incremental Run** (3 sources changed, 20 pages):
- Full pipeline cost: 7,423 pages × $0.00002 = $0.148
- Incremental cost: 20 pages × $0.00002 = $0.0004
- **Savings: $0.1476 (99.7%)**

## See Also

- [CLAUDE.md](../CLAUDE.md) - Full project documentation
- [FIRST_RUN_GUIDE.md](FIRST_RUN_GUIDE.md) - Complete first-run walkthrough
- [INCREMENTAL_PIPELINE_VALIDATION.md](INCREMENTAL_PIPELINE_VALIDATION.md) - Pipeline validation guide
- [ARCHITECTURE.md](ARCHITECTURE.md) - System architecture details

---

*Generated by `scripts/skills/generate_first_run_guide.py`*
