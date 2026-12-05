#!/usr/bin/env python3
"""
Orchestrate the 3-agent incremental documentation pipeline.

This script coordinates:
- Agent 1: docs-change-detector (HTTP headers + content hashing)
- Agent 2: docs-incremental-processor (page-level deltas + deduplication)
- Agent 3: docs-qdrant-sync (batch upsert/delete + snapshots)

Features:
- Pre-flight environment and connectivity checks
- Auto-detection of incremental vs full mode
- Short-circuit logic (exit early if no changes)
- State persistence (last_successful_run.json + audit_trail.jsonl)
- Error handling with snapshot-based rollback
- Cost savings analytics
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PYTHON = sys.executable

from dotenv import load_dotenv
from qdrant_client import QdrantClient

# Load environment variables
load_dotenv()

# Constants
DATA_DIR = Path(__file__).parent.parent / "data"
STATE_DIR = DATA_DIR / "pipeline_state"
DELTA_DIR = DATA_DIR / "interim" / "delta"


def preflight_checks() -> dict:
    """
    Verify environment and connectivity before pipeline execution.

    Returns:
        Preflight check results
    """
    print("=" * 70)
    print("PHASE 1: PRE-FLIGHT CHECKS")
    print("=" * 70)

    checks = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": {},
        "connectivity": {},
        "previous_run": None,
        "mode": "incremental",
        "status": "pass"
    }

    # Check environment variables
    print("\n[ENV] Checking environment variables...")
    required_vars = ["QDRANT_API_URL", "QDRANT_API_KEY", "OPENAI_API_KEY"]

    for var in required_vars:
        value = os.getenv(var)
        checks["environment"][var] = {
            "present": value is not None,
            "value_length": len(value) if value else 0
        }

        if not value:
            checks["status"] = "fail"
            print(f"  ✗ {var}: MISSING")
        else:
            print(f"  ✓ {var}: Present ({len(value)} chars)")

    if checks["status"] == "fail":
        print("\n[ERROR] Missing required environment variables")
        print("[ERROR] Please add them to your .env file")
        return checks

    # Test Qdrant connectivity
    print("\n[CONNECTIVITY] Testing Qdrant connection...")
    try:
        client = QdrantClient(
            url=os.getenv("QDRANT_API_URL"),
            api_key=os.getenv("QDRANT_API_KEY")
        )

        collections = client.get_collections()
        checks["connectivity"]["qdrant"] = {
            "status": "success",
            "collections_count": len(collections.collections),
            "collections": [c.name for c in collections.collections]
        }
        print(f"  ✓ Connected to Qdrant")
        print(f"  ✓ Found {len(collections.collections)} collections")

    except Exception as e:
        checks["connectivity"]["qdrant"] = {
            "status": "failed",
            "error": str(e)
        }
        checks["status"] = "fail"
        print(f"  ✗ Qdrant connectivity failed: {e}")
        return checks

    # Load previous state
    print("\n[STATE] Loading previous pipeline state...")
    state_file = STATE_DIR / "last_successful_run.json"

    if state_file.exists():
        with open(state_file) as f:
            previous_state = json.load(f)
            checks["previous_run"] = {
                "timestamp": previous_state["timestamp"],
                "mode": previous_state["mode"],
                "status": previous_state["status"]
            }

            if "results" in previous_state and "incremental_processor" in previous_state["results"]:
                checks["previous_run"]["pages_processed"] = previous_state["results"]["incremental_processor"].get("total_deltas")

        print(f"  ✓ Previous run: {previous_state['timestamp']}")
        print(f"  ✓ Previous mode: {previous_state['mode']}")

    else:
        checks["previous_run"] = None
        checks["mode"] = "full"  # Force full run on first execution
        print("  ⓘ No previous state found - will run FULL pipeline")

    print(f"\n[MODE] Pipeline mode: {checks['mode'].upper()}")

    return checks


def run_change_detector(force_download: bool = False) -> dict:
    """
    Run Agent 1: docs-change-detector.

    Args:
        force_download: Force full download instead of checking

    Returns:
        Change detection results
    """
    print("\n[AGENT 1] Running docs-change-detector...")

    path = DELTA_DIR / "changed_sources.json"
    path.unlink(missing_ok=True)
    cmd = [PYTHON, "scripts/download_llms_raw.py", "--force" if force_download else "--changed-only"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    manifest = {}
    try:
        manifest = json.loads(path.read_text())
        changed = manifest["changed_sources"]
        unchanged = manifest["unchanged_sources"]
        failed = manifest["failed_sources"]
        for entries in (changed, unchanged, failed):
            if not isinstance(entries, list) or any(not isinstance(e, dict) or not isinstance(e.get("source"), str) for e in entries):
                raise ValueError("Invalid source records")
        usable = [entry["source"] for entry in changed + unchanged]
        if not usable:
            raise ValueError("No usable source results")
        return {"exit_code": 0, "subprocess_exit_code": result.returncode,
                "changed_sources": [e["source"] for e in changed],
                "usable_sources": usable, "failed_sources": failed,
                "unchanged_sources": len(unchanged), "total_sources": manifest["total_sources"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"exit_code": 1, "error": str(error), "stderr": result.stderr,
                "failed_sources": manifest.get("failed_sources", []) if isinstance(manifest, dict) else [],
                "changed_sources": [], "total_sources": 0}


def run_incremental_processor(changed_sources: list, full: bool = False) -> dict:
    """
    Run Agent 2: docs-incremental-processor.

    Args:
        changed_sources: List of sources with changes

    Returns:
        Processing results
    """
    print("\n[AGENT 2] Running docs-incremental-processor...")

    delta_manifest_path = DELTA_DIR / "delta_pages.json"
    delta_manifest_path.unlink(missing_ok=True)
    cmd = [PYTHON, "scripts/split_llms_pages.py", "--with-deltas",
           "--force" if full else "--changed-only", "--sources", *changed_sources]

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"[ERROR] Processor failed: {result.stderr}")
        if result.stdout:
            print(result.stdout[-500:])
        return {
            "exit_code": result.returncode,
            "error": result.stderr or result.stdout,
            "total_deltas": 0
        }

    # Load delta manifest (if it exists)
    delta_manifest_path = DELTA_DIR / "delta_pages.json"

    if delta_manifest_path.exists():
        try:
            manifest = json.loads(delta_manifest_path.read_text())
            for key in ("new", "modified", "deleted", "unchanged", "embeddings_saved"):
                if type(manifest["summary"][key]) is not int or manifest["summary"][key] < 0:
                    raise ValueError("Invalid delta counts")
            for key in ("new", "modified", "deleted"):
                if not isinstance(manifest["pages"][key], list):
                    raise ValueError("Invalid page records")
        except (ValueError, KeyError, TypeError) as error:
            return {"exit_code": 1, "error": str(error), "total_deltas": 0}

        result_dict = {
            "exit_code": result.returncode,
            "total_deltas": manifest["summary"]["new"] + manifest["summary"]["modified"] + manifest["summary"]["deleted"],
            "new_pages": manifest["summary"]["new"],
            "modified_pages": manifest["summary"]["modified"],
            "deleted_pages": manifest["summary"]["deleted"],
            "unchanged_pages": manifest["summary"]["unchanged"],
            "embeddings_saved": manifest["summary"]["embeddings_saved"],
            "failed_sources": manifest.get("failed_sources", {}),
            "delta_manifest_path": str(delta_manifest_path)
        }

        print(f"  ✓ New: {result_dict['new_pages']} pages")
        print(f"  ✓ Modified: {result_dict['modified_pages']} pages")
        print(f"  ✓ Deleted: {result_dict['deleted_pages']} pages")
        print(f"  ✓ Embeddings saved: {result_dict['embeddings_saved']}")

        return result_dict

    # If no manifest, this is an error
    print("[ERROR] Delta manifest not found")
    return {
        "exit_code": 1,
        "error": "Delta manifest not generated",
        "total_deltas": 0
    }


def run_qdrant_sync(delta_manifest_path: str, collection_name: str, embedding_model: str) -> dict:
    """
    Run Agent 3: docs-qdrant-sync.

    Args:
        delta_manifest_path: Path to delta manifest
        collection_name: Qdrant collection name
        embedding_model: Embedding model to use

    Returns:
        Sync results
    """
    print("\n[AGENT 3] Running docs-qdrant-sync...")

    sync_report_path = DELTA_DIR / "sync_report.json"
    sync_report_path.unlink(missing_ok=True)
    cmd = [
        PYTHON, "scripts/sync_to_qdrant.py",
        "--delta-manifest", delta_manifest_path,
        "--collection", collection_name,
        "--embedding-model", embedding_model
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"[ERROR] Sync failed: {result.stderr}")
        return {
            "exit_code": result.returncode,
            "error": result.stderr
        }

    # Load sync report
    sync_report_path = DELTA_DIR / "sync_report.json"

    if sync_report_path.exists():
        try:
            report = json.loads(sync_report_path.read_text())
            assert type(report["upsert_stats"]["total_pages"]) is int
            assert type(report["delete_stats"]["total_pages"]) is int
            assert type(report["verification"]["actual_count"]) is int
            assert report["verification"]["count_match"] is True
        except (ValueError, KeyError, TypeError, AssertionError) as error:
            return {"exit_code": 1, "error": f"Invalid sync report: {error}"}

        result_dict = {
            "exit_code": result.returncode,
            "upserted_pages": report["upsert_stats"]["total_pages"],
            "deleted_pages": report["delete_stats"]["total_pages"],
            "collection_count": report["verification"]["actual_count"],
            "count_match": report["verification"]["count_match"],
            "snapshots": {
                "pre": report["pre_snapshot"]["snapshot_name"] if report.get("pre_snapshot") else None,
                "post": report["verification"].get("post_snapshot")
            }
        }

        print(f"  ✓ Upserted: {result_dict['upserted_pages']} pages")
        print(f"  ✓ Deleted: {result_dict['deleted_pages']} pages")
        print(f"  ✓ Final count: {result_dict['collection_count']} points")

        return result_dict

    print("[ERROR] Sync report not found")
    return {
        "exit_code": 1,
        "error": "Sync report not generated"
    }


def execute_agent_sequence(mode: str, collection_name: str, embedding_model: str) -> dict:
    """
    Execute the 3-agent pipeline with short-circuit logic.

    Args:
        mode: Pipeline mode ("incremental" or "full")
        collection_name: Qdrant collection name
        embedding_model: Embedding model to use

    Returns:
        Execution results
    """
    print("\n" + "=" * 70)
    print("PHASE 2: EXECUTE AGENT SEQUENCE")
    print("=" * 70)

    results = {
        "mode": mode,
        "agents": {},
        "status": "success"
    }

    # Agent 1: Change Detector
    change_result = run_change_detector(force_download=(mode == "full"))
    results["agents"]["change_detector"] = change_result

    if change_result.get("exit_code") != 0:
        results["status"] = "error"
        return results

    partial = bool(change_result.get("failed_sources"))

    # Short-circuit if no changes and incremental mode
    if mode == "incremental" and not change_result.get("changed_sources"):
        print("\n[SHORT-CIRCUIT] No changes detected - pipeline complete")
        results["status"] = "partial" if partial else "no_changes"
        return results

    # Agent 2: Incremental Processor
    processor_result = run_incremental_processor(
        changed_sources=change_result["usable_sources"] if mode == "full" else change_result["changed_sources"],
        full=(mode == "full")
    )
    results["agents"]["incremental_processor"] = processor_result

    if processor_result.get("exit_code") != 0:
        results["status"] = "error"
        return results

    # Short-circuit if no page deltas
    if processor_result.get("total_deltas", 0) == 0:
        print("\n[SHORT-CIRCUIT] No page deltas - pipeline complete")
        results["status"] = "partial" if partial or processor_result.get("failed_sources") else "no_deltas"
        return results

    # Agent 3: Qdrant Sync
    sync_result = run_qdrant_sync(
        delta_manifest_path=processor_result["delta_manifest_path"],
        collection_name=collection_name,
        embedding_model=embedding_model
    )
    results["agents"]["qdrant_sync"] = sync_result

    if sync_result.get("exit_code") != 0:
        results["status"] = "error"
        return results

    if partial or processor_result.get("failed_sources"):
        results["status"] = "partial"
    return results


def persist_pipeline_state(results: dict, collection_name: str):
    """
    Update pipeline state and calculate cost savings.

    Args:
        results: Pipeline execution results
        collection_name: Qdrant collection name
    """
    print("\n" + "=" * 70)
    print("PHASE 3: STATE PERSISTENCE")
    print("=" * 70)

    STATE_DIR.mkdir(parents=True, exist_ok=True)

    # Build state object
    timestamp = datetime.now(timezone.utc).isoformat()

    state = {
        "timestamp": timestamp,
        "mode": results["mode"],
        "status": results["status"],
        "collection_name": collection_name,
        "results": results["agents"]
    }

    # Calculate cost savings (if incremental and successful)
    if results["mode"] == "incremental" and results["status"] == "success":
        if "incremental_processor" in results["agents"]:
            processor = results["agents"]["incremental_processor"]

            # Assume 7423 pages in full pipeline (from CLAUDE.md)
            full_pipeline_pages = 7423
            full_pipeline_cost = full_pipeline_pages * 0.00002  # $0.00002 per embedding

            # Actual pages processed
            actual_pages = processor["new_pages"] + processor["modified_pages"]
            incremental_cost = actual_pages * 0.00002

            state["cost_analysis"] = {
                "full_pipeline_cost_usd": round(full_pipeline_cost, 5),
                "incremental_cost_usd": round(incremental_cost, 5),
                "savings_usd": round(full_pipeline_cost - incremental_cost, 5),
                "savings_percent": round(((full_pipeline_cost - incremental_cost) / full_pipeline_cost) * 100, 2) if full_pipeline_cost > 0 else 0
            }

            print(f"\n[COST] Full pipeline cost: ${state['cost_analysis']['full_pipeline_cost_usd']:.5f}")
            print(f"[COST] Incremental cost: ${state['cost_analysis']['incremental_cost_usd']:.5f}")
            print(f"[COST] Savings: ${state['cost_analysis']['savings_usd']:.5f} ({state['cost_analysis']['savings_percent']:.1f}%)")

    # Save last successful run
    if results["status"] in {"success", "no_changes", "no_deltas"}:
        with open(STATE_DIR / "last_successful_run.json", "w") as f:
            json.dump(state, f, indent=2)

    print(f"\n[STATE] Saved to {STATE_DIR / 'last_successful_run.json'}")

    # Append to audit trail
    with open(STATE_DIR / "audit_trail.jsonl", 'a') as f:
        f.write(json.dumps(state) + '\n')

    print(f"[STATE] Appended to audit trail")


def run_pipeline(
    mode: str = "incremental",
    dry_run: bool = False,
    collection_name: str = "platform-docs",
    embedding_model: str = "openai"
):
    """
    Main pipeline orchestrator.

    Args:
        mode: Pipeline mode ("incremental" or "full")
        dry_run: Only run pre-flight checks
        collection_name: Qdrant collection name
        embedding_model: Embedding model to use
    """
    # Phase 1: Pre-flight checks
    checks = preflight_checks()

    if checks["status"] == "fail":
        print("\n" + "=" * 70)
        print("PIPELINE ABORTED - PRE-FLIGHT CHECKS FAILED")
        print("=" * 70)
        sys.exit(1)

    # Override mode if first run
    if checks["mode"] == "full":
        mode = "full"
        print(f"\n[MODE] Overriding to FULL mode (first run)")

    if dry_run:
        print("\n" + "=" * 70)
        print("DRY-RUN COMPLETE - EXITING")
        print("=" * 70)
        return

    # Phase 2: Execute agent sequence
    try:
        results = execute_agent_sequence(mode, collection_name, embedding_model)

        # Phase 3: State persistence
        persist_pipeline_state(results, collection_name)
        if results["status"] == "error":
            raise RuntimeError("Pipeline stage failed; see audit trail")

        # Print summary
        print("\n" + "=" * 70)
        if results["status"] == "success":
            print("PIPELINE COMPLETED SUCCESSFULLY")
        elif results["status"] == "no_changes":
            print("PIPELINE COMPLETED - NO CHANGES DETECTED")
        elif results["status"] == "no_deltas":
            print("PIPELINE COMPLETED - NO PAGE DELTAS")
        else:
            print("PIPELINE COMPLETED WITH WARNINGS")
        print("=" * 70)

    except Exception as e:
        print("\n" + "=" * 70)
        print("PIPELINE FAILED")
        print("=" * 70)
        print(f"[ERROR] {e}")

        # Log error
        error_log = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error_type": type(e).__name__,
            "error_message": str(e)
        }

        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with open(STATE_DIR / "error_recovery.json", 'w') as f:
            json.dump(error_log, f, indent=2)

        # Append to audit trail
        with open(STATE_DIR / "audit_trail.jsonl", 'a') as f:
            f.write(json.dumps(error_log) + '\n')

        sys.exit(1)


def main():
    """Main entry point for CLI."""
    parser = argparse.ArgumentParser(
        description="Run incremental documentation pipeline"
    )
    parser.add_argument(
        "--mode",
        type=str,
        choices=["incremental", "full"],
        default="incremental",
        help="Pipeline mode (default: incremental)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only run pre-flight checks"
    )
    parser.add_argument(
        "--collection",
        type=str,
        default="platform-docs",
        help="Qdrant collection name (default: platform-docs)"
    )
    parser.add_argument(
        "--embedding-model",
        type=str,
        choices=["openai", "fastembed"],
        default="openai",
        help="Embedding model to use (default: openai)"
    )

    args = parser.parse_args()

    run_pipeline(
        mode=args.mode,
        dry_run=args.dry_run,
        collection_name=args.collection,
        embedding_model=args.embedding_model
    )


if __name__ == "__main__":
    main()
