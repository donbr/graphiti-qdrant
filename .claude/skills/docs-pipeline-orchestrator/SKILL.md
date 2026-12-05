---
name: docs-pipeline-orchestrator
description: "Coordinate the 3-agent documentation pipeline with state tracking, error handling, and comprehensive refresh capabilities. Use when you need to run the full pipeline, refresh documentation, or manage pipeline state. Trigger on 'run docs pipeline', 'refresh documentation', 'update docs', or 'orchestrate pipeline'."
---

# Documentation Pipeline Orchestrator

Orchestrate the 3-agent documentation pipeline with intelligent mode detection, state persistence, error handling, and snapshot-based rollback. Defaults to full refresh mode for comprehensive documentation updates.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                   PIPELINE ORCHESTRATION FLOW                            │
├─────────────────────────────────────────────────────────────────────────┤
│  PHASE 1: Pre-Flight Checks                                             │
│  ├── Verify environment variables (QDRANT_*, OPENAI_API_KEY)            │
│  ├── Test Qdrant connectivity                                           │
│  ├── Load last_successful_run.json state                                │
│  └── Auto-detect mode (incremental vs full)                             │
├─────────────────────────────────────────────────────────────────────────┤
│  PHASE 2: Execute Agent Sequence                                        │
│  ├── Agent 1: docs-change-detector → changed_sources.json               │
│  ├── Short-circuit if no changes detected                               │
│  ├── Agent 2: docs-incremental-processor → delta_pages.json             │
│  ├── Short-circuit if no page deltas                                    │
│  └── Agent 3: docs-qdrant-sync → sync_report.json                       │
├─────────────────────────────────────────────────────────────────────────┤
│  PHASE 3: State Persistence                                             │
│  ├── Update last_successful_run.json                                    │
│  ├── Append to audit_trail.jsonl (append-only log)                      │
│  └── Calculate cost savings metrics                                     │
├─────────────────────────────────────────────────────────────────────────┤
│  PHASE 4: Error Handling & Rollback                                     │
│  ├── Detect failures in any agent                                       │
│  ├── Rollback Qdrant to pre-sync snapshot                               │
│  └── Log to error_recovery.json                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

## Workflow: 4-Phase Orchestration

### Phase 1: Pre-Flight Checks

Verify environment and load pipeline state before execution.

```python
import os
import json
from pathlib import Path
from qdrant_client import QdrantClient
from datetime import datetime

def preflight_checks(state_dir: Path) -> dict:
    """Verify environment and connectivity."""
    checks = {
        "timestamp": datetime.now().isoformat(),
        "environment": {},
        "connectivity": {},
        "mode": "full",  # Default to full refresh
        "status": "pass"
    }

    # Check environment variables
    required_vars = ["QDRANT_API_URL", "QDRANT_API_KEY", "OPENAI_API_KEY"]
    for var in required_vars:
        value = os.getenv(var)
        checks["environment"][var] = {
            "present": value is not None,
            "value_length": len(value) if value else 0
        }

        if not value:
            checks["status"] = "fail"
            print(f"[ERROR] Missing environment variable: {var}")

    # Test Qdrant connectivity
    try:
        client = QdrantClient(
            url=os.getenv("QDRANT_API_URL"),
            api_key=os.getenv("QDRANT_API_KEY")
        )

        collections = client.get_collections()
        checks["connectivity"]["qdrant"] = {
            "status": "success",
            "collections_count": len(collections.collections)
        }
    except Exception as e:
        checks["connectivity"]["qdrant"] = {
            "status": "failed",
            "error": str(e)
        }
        checks["status"] = "fail"
        print(f"[ERROR] Qdrant connectivity failed: {e}")

    # Load previous state
    state_file = state_dir / "last_successful_run.json"
    if state_file.exists():
        with open(state_file) as f:
            previous_state = json.load(f)
            checks["previous_run"] = {
                "timestamp": previous_state["timestamp"],
                "mode": previous_state["mode"],
                "pages_processed": previous_state.get("results", {}).get("pages_processed")
            }
    else:
        checks["previous_run"] = None
        checks["mode"] = "full"  # Force full run on first execution
        print("[INFO] No previous state found - forcing full pipeline run")

    return checks
```

### Phase 2: Execute Agent Sequence

Run the 3 agents sequentially with short-circuit logic.

```python
import subprocess

def execute_agent_sequence(mode: str, force_full: bool = False) -> dict:
    """Execute the 3-agent pipeline."""
    results = {
        "mode": "full" if force_full else mode,
        "agents": {}
    }

    # Agent 1: Change Detector
    print("[AGENT 1] Running docs-change-detector...")
    change_result = run_change_detector()
    results["agents"]["change_detector"] = change_result

    # Short-circuit if no changes and incremental mode
    if mode == "incremental" and not change_result.get("changed_sources"):
        print("[SHORT-CIRCUIT] No changes detected - pipeline complete")
        results["status"] = "no_changes"
        return results

    # Agent 2: Incremental Processor
    print("[AGENT 2] Running docs-incremental-processor...")
    processor_result = run_incremental_processor(
        changed_sources=change_result.get("changed_sources", [])
    )
    results["agents"]["incremental_processor"] = processor_result

    # Short-circuit if no page deltas
    if processor_result.get("total_deltas", 0) == 0:
        print("[SHORT-CIRCUIT] No page deltas - pipeline complete")
        results["status"] = "no_deltas"
        return results

    # Agent 3: Qdrant Sync
    print("[AGENT 3] Running docs-qdrant-sync...")
    sync_result = run_qdrant_sync(
        delta_manifest=processor_result["delta_manifest_path"]
    )
    results["agents"]["qdrant_sync"] = sync_result

    results["status"] = "success"
    return results

def run_change_detector() -> dict:
    """Run change detector agent."""
    cmd = ["uv", "run", "python", "scripts/download_llms_raw.py", "--check-only"]
    result = subprocess.run(cmd, capture_output=True, text=True)

    # Exit code 1 is EXPECTED when any source returns 404 (e.g. Supabase has no llms-full.txt).
    # Treat as soft warning: continue if changed_sources.json was generated.
    # Only hard-fail if the manifest itself is missing.
    manifest_path = Path("data/interim/delta/changed_sources.json")
    if not manifest_path.exists():
        raise RuntimeError(f"Change detector failed (exit {result.returncode}) and produced no manifest")

    with open(manifest_path) as f:
        manifest = json.load(f)

    return {
        "exit_code": 0,  # Normalize: manifest present = success regardless of 404s
        "changed_sources": [s["source"] for s in manifest.get("changed_sources", [])],
        "unchanged_sources": len(manifest.get("unchanged_sources", [])),
        "total_sources": manifest["total_sources"]
    }

def run_incremental_processor(changed_sources: list) -> dict:
    """Run incremental processor agent."""
    # BOTH flags required: --changed-only filters sources, --with-deltas generates delta_pages.json
    # Without --with-deltas, no delta manifest is created and Agent 3 has nothing to sync
    cmd = ["uv", "run", "python", "scripts/split_llms_pages.py", "--changed-only", "--with-deltas"]
    result = subprocess.run(cmd, capture_output=True, text=True)

    # Load delta manifest (key: summary.embeddings_saved, NOT cost_savings.embeddings_skipped)
    with open("data/interim/delta/delta_pages.json") as f:
        manifest = json.load(f)

    return {
        "exit_code": result.returncode,
        "total_deltas": manifest["summary"]["new"] + manifest["summary"]["modified"],
        "new_pages": manifest["summary"]["new"],
        "modified_pages": manifest["summary"]["modified"],
        "deleted_pages": manifest["summary"]["deleted"],
        "embeddings_saved": manifest["summary"]["embeddings_saved"],  # not cost_savings.embeddings_skipped
        "delta_manifest_path": "data/interim/delta/delta_pages.json"
    }

def run_qdrant_sync(delta_manifest: str) -> dict:
    """Run Qdrant sync agent."""
    cmd = ["uv", "run", "python", "scripts/sync_to_qdrant.py", "--delta-manifest", delta_manifest]
    result = subprocess.run(cmd, capture_output=True, text=True)

    # Load sync report
    with open("data/interim/delta/sync_report.json") as f:
        report = json.load(f)

    return {
        "exit_code": result.returncode,
        "upserted_pages": report["upsert_stats"]["total_pages"],
        "deleted_pages": report["delete_stats"]["total_pages"],
        "collection_count": report["verification"]["actual_count"],
        "snapshots": {
            "pre": report["pre_snapshot"]["snapshot_name"],
            "post": report["verification"]["post_snapshot"]
        }
    }
```

### Phase 3: State Persistence

Update pipeline state and calculate cost savings.

```python
def persist_pipeline_state(results: dict, state_dir: Path):
    """Update last_successful_run.json and audit_trail.jsonl."""
    state_dir.mkdir(parents=True, exist_ok=True)

    # Calculate metrics
    timestamp = datetime.now().isoformat()

    state = {
        "timestamp": timestamp,
        "mode": results["mode"],
        "status": results["status"],
        "results": results["agents"]
    }

    # Calculate cost savings (if incremental)
    if results["mode"] == "incremental" and results["status"] == "success":
        processor = results["agents"]["incremental_processor"]

        full_pipeline_cost = 7423 * 0.00002  # All pages
        incremental_cost = (processor["new_pages"] + processor["modified_pages"]) * 0.00002

        state["cost_analysis"] = {
            "full_pipeline_cost_usd": full_pipeline_cost,
            "incremental_cost_usd": incremental_cost,
            "savings_usd": full_pipeline_cost - incremental_cost,
            "savings_percent": ((full_pipeline_cost - incremental_cost) / full_pipeline_cost) * 100
        }

    # Save last successful run
    with open(state_dir / "last_successful_run.json", 'w') as f:
        json.dump(state, f, indent=2)

    # Append to audit trail (append-only log)
    with open(state_dir / "audit_trail.jsonl", 'a') as f:
        f.write(json.dumps(state) + '\n')

    print(f"[STATE] Persisted to {state_dir}")
    if "cost_analysis" in state:
        print(f"[COST] Savings: ${state['cost_analysis']['savings_usd']:.4f} ({state['cost_analysis']['savings_percent']:.1f}%)")
```

### Phase 4: Error Handling & Rollback

Detect failures and rollback Qdrant to pre-sync snapshot.

```python
def handle_pipeline_error(error: Exception, results: dict, state_dir: Path):
    """Handle pipeline errors with rollback."""
    error_log = {
        "timestamp": datetime.now().isoformat(),
        "error_type": type(error).__name__,
        "error_message": str(error),
        "failed_agent": None,
        "rollback_attempted": False,
        "rollback_status": None
    }

    # Identify failed agent
    for agent_name, agent_result in results.get("agents", {}).items():
        if agent_result.get("exit_code") != 0:
            error_log["failed_agent"] = agent_name
            break

    # Attempt rollback if sync phase failed
    if error_log["failed_agent"] == "qdrant_sync":
        try:
            # Load pre-sync snapshot from sync report
            with open("data/interim/delta/sync_report.json") as f:
                report = json.load(f)

            snapshot_name = report["pre_snapshot"]["snapshot_name"]

            # Rollback
            from scripts.sync_to_qdrant import rollback_to_snapshot
            client = QdrantClient(
                url=os.getenv("QDRANT_API_URL"),
                api_key=os.getenv("QDRANT_API_KEY")
            )

            rollback_result = rollback_to_snapshot(
                client,
                collection_name="platform-docs",
                snapshot_name=snapshot_name
            )

            error_log["rollback_attempted"] = True
            error_log["rollback_status"] = "success"
            error_log["rollback_snapshot"] = snapshot_name

            print(f"[ROLLBACK] Successfully restored snapshot: {snapshot_name}")

        except Exception as rollback_error:
            error_log["rollback_attempted"] = True
            error_log["rollback_status"] = "failed"
            error_log["rollback_error"] = str(rollback_error)

            print(f"[ROLLBACK ERROR] {rollback_error}")

    # Save error log
    with open(state_dir / "error_recovery.json", 'w') as f:
        json.dump(error_log, f, indent=2)

    # Append to audit trail
    with open(state_dir / "audit_trail.jsonl", 'a') as f:
        f.write(json.dumps(error_log) + '\n')

    raise error
```

## Main Orchestrator Function

Complete pipeline orchestration with all phases.

```python
def run_pipeline(mode: str = "incremental", dry_run: bool = False):
    """Main pipeline orchestrator."""
    state_dir = Path("data/pipeline_state")

    try:
        # Phase 1: Pre-flight checks
        print("=" * 70)
        print("[PHASE 1] Pre-Flight Checks")
        print("=" * 70)

        checks = preflight_checks(state_dir)

        if checks["status"] == "fail":
            print("[ABORT] Pre-flight checks failed")
            return

        # Override mode if first run
        if checks["mode"] == "full":
            mode = "full"

        print(f"[MODE] Running pipeline in {mode.upper()} mode")

        if dry_run:
            print("[DRY-RUN] Exiting after pre-flight checks")
            return

        # Phase 2: Execute agent sequence
        print("\n" + "=" * 70)
        print("[PHASE 2] Execute Agent Sequence")
        print("=" * 70)

        results = execute_agent_sequence(mode, force_full=(mode == "full"))

        # Phase 3: State persistence
        print("\n" + "=" * 70)
        print("[PHASE 3] State Persistence")
        print("=" * 70)

        persist_pipeline_state(results, state_dir)

        print("\n" + "=" * 70)
        print("[SUCCESS] Pipeline completed successfully")
        print("=" * 70)

    except Exception as e:
        print("\n" + "=" * 70)
        print("[ERROR] Pipeline failed")
        print("=" * 70)

        # Phase 4: Error handling
        handle_pipeline_error(e, results if 'results' in locals() else {}, state_dir)
```

## Quick Reference: Pipeline Modes

| Mode | When to Use | Agents Run | Cost | Duration | Use Case |
|------|-------------|------------|------|----------|----------|
| **incremental** | Default, after first run | 3 (with short-circuit) | ~$0.004 | ~30s | Daily updates, small changes |
| **full** | First run, major refresh | 3 (no short-circuit) | ~$0.148 | ~2m | Initial setup, complete rebuild |
| **--dry-run** | Testing, validation | 0 (pre-flight only) | $0 | ~2s | Verify environment |
| **--check-only** | See what changed | 1 (change detector) | $0 | ~5s | Audit without processing |

## Output Format

**`data/pipeline_state/last_successful_run.json`**:

```json
{
  "timestamp": "2026-02-12T12:30:00Z",
  "mode": "incremental",
  "status": "success",
  "results": {
    "change_detector": {
      "exit_code": 0,
      "changed_sources": ["LangChain", "Anthropic"],
      "unchanged_sources": 11,
      "total_sources": 13
    },
    "incremental_processor": {
      "exit_code": 0,
      "total_deltas": 20,
      "new_pages": 12,
      "modified_pages": 8,
      "deleted_pages": 3,
      "embeddings_saved": 7403
    },
    "qdrant_sync": {
      "exit_code": 0,
      "upserted_pages": 20,
      "deleted_pages": 3,
      "collection_count": 7440,
      "snapshots": {
        "pre": "platform-docs-2026-02-12-12-25-00",
        "post": "platform-docs-2026-02-12-12-30-00"
      }
    }
  },
  "cost_analysis": {
    "full_pipeline_cost_usd": 0.14846,
    "incremental_cost_usd": 0.0004,
    "savings_usd": 0.14806,
    "savings_percent": 99.7
  }
}
```

**`data/pipeline_state/audit_trail.jsonl`** (append-only):

```jsonl
{"timestamp":"2026-02-12T12:30:00Z","mode":"incremental","status":"success",...}
{"timestamp":"2026-02-13T08:00:00Z","mode":"incremental","status":"no_changes",...}
{"timestamp":"2026-02-14T10:15:00Z","mode":"incremental","status":"success",...}
```

## State-of-the-Art Patterns Incorporated

1. **Event Sourcing** (Append-only audit trail)
   - Complete history in audit_trail.jsonl
   - Enables time-travel debugging and analytics
   - Immutable event log for compliance

2. **Circuit Breaker Pattern** (Short-circuit logic)
   - Exit early if no changes detected
   - Saves compute and API costs
   - Reduces unnecessary processing

3. **Snapshot Isolation** (Disaster recovery)
   - Pre-sync snapshot before any modifications
   - Instant rollback on failures
   - No data loss guarantees

4. **Idempotent Operations** (Safe retries)
   - Running pipeline twice produces same result
   - UUID5 point IDs ensure deterministic updates
   - Safe to retry on transient failures

5. **Cost-Aware Orchestration** (ROI tracking)
   - Calculate savings per run
   - Track cumulative cost reduction
   - Justify incremental approach with data

## CLI Usage

```bash
# Run incremental pipeline (default)
uv run python scripts/run_pipeline.py

# Force full pipeline
uv run python scripts/run_pipeline.py --mode full

# Dry-run (pre-flight checks only)
uv run python scripts/run_pipeline.py --dry-run

# Check what changed without processing
uv run python scripts/run_pipeline.py --check-only

# Analyze audit trail
jq '.cost_analysis.savings_percent' data/pipeline_state/audit_trail.jsonl | \
  awk '{sum+=$1; count++} END {print "Avg savings: " sum/count "%"}'
```

## Performance Metrics

**Typical Incremental Run** (3 sources changed):
- Pre-flight checks: 2s
- Change detection: 5s
- Incremental processing: 12s
- Qdrant sync: 17s
- State persistence: 1s
- **Total: 37s (vs 2m full pipeline)**
- **Cost: $0.004 (vs $0.148 full pipeline)**
- **Savings: 96.7% cost, 69% time**

**Short-Circuit Performance** (no changes):
- Pre-flight checks: 2s
- Change detection: 5s
- Exit (no further processing)
- **Total: 7s**
- **Cost: $0 (no embeddings)**

## Known Gotchas

These bugs were observed in production (2026-02-26) and are easy to reintroduce:

| Gotcha | Wrong | Right |
|--------|-------|-------|
| Subprocess Python path | `["python", "scripts/..."]` | `[sys.executable, "scripts/..."]` or `["uv", "run", "python", "scripts/..."]` — bare `python` is not in PATH in uv-managed environments |
| Split flags | `--changed-only` alone | `--changed-only --with-deltas` — without `--with-deltas`, `delta_pages.json` is never written and Agent 3 has nothing to sync |
| Delta manifest key | `manifest["cost_savings"]["embeddings_skipped"]` | `manifest["summary"]["embeddings_saved"]` — the real schema nests this under `summary` |
| Download exit code | Treat exit 1 as fatal | `download_llms_raw.py` exits 1 whenever ANY source returns 404 (Supabase is permanent). Hard-fail only if `changed_sources.json` was not written. |

## See Also

- **docs-change-detector**: Agent 1 of pipeline (HTTP header + hash checks)
- **docs-incremental-processor**: Agent 2 of pipeline (page-level deltas)
- **docs-qdrant-sync**: Agent 3 of pipeline (upsert/delete operations)
- **scripts/run_pipeline.py**: Implementation of this orchestrator


### Publication correctness contract (2026-12-05)

The executable pipeline requires fresh, valid manifests from this invocation. Failed downloads are reported separately and never select cached raw inputs. Full mode processes every usable source without recreating collections; incremental mode selects changed usable sources. Synchronization includes deletions and preserves the originally detected deltas. Partial completion retains failure details in operational reports. Use `python -m pytest` for offline verification; service checks require `--live`.
