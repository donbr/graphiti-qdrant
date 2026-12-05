#!/usr/bin/env python3
"""
Quality assessment for platform-docs MCP servers.

Runs live queries against both Qdrant collections (platform-docs and
platform-docs-fastembed) and produces a quality report covering:

1. Completeness  - point counts per source match expected values
2. Source coverage - all 9 sources are queryable
3. Search quality  - known-good queries return relevant results
4. Cross-server consistency - same query returns same docs (different ranking OK)
5. Recency  - last pipeline run timestamp
6. Data integrity - sampled points have required metadata fields

Usage:
    uv run python scripts/assess_mcp_quality.py
    uv run python scripts/assess_mcp_quality.py --json   # JSON only
"""

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from qdrant_client import QdrantClient

load_dotenv()

DEFAULT_BASELINE = Path(__file__).resolve().parents[1] / "tests/fixtures/corpus-baseline-2026-02-26.v1.json"


def load_baseline(path: Path = DEFAULT_BASELINE) -> dict:
    baseline = json.loads(path.read_text())
    if baseline.get("schema_version") != 1 or not baseline.get("observed_at"):
        raise ValueError("Baseline needs schema_version=1 and observed_at")
    sources = baseline.get("sources")
    if not isinstance(sources, dict) or not sources or any(type(n) is not int or n < 0 for n in sources.values()):
        raise ValueError("Baseline needs nonnegative integer source counts")
    if baseline.get("total") != sum(sources.values()):
        raise ValueError("Baseline total does not match source counts")
    return baseline


COLLECTIONS = {
    "platform-docs": {
        "embedding_model": "text-embedding-3-small",
        "embedding_dim": 1536,
    },
    "platform-docs-fastembed": {
        "embedding_model": "BAAI/bge-small-en-v1.5",
        "embedding_dim": 384,
    },
}

REQUIRED_METADATA_FIELDS = [
    "title",
    "source_name",
    "doc_id",
    "content_length",
]

# source_url is optional — header-only sources (Temporal, PydanticAI, GoogleADK, Zep) don't have URLs
OPTIONAL_METADATA_FIELDS = ["source_url"]

# Known-good queries: (query, expected_source_in_top3)
QUALITY_QUERIES = [
    ("How to use Claude API for text generation", "Anthropic"),
    ("LangChain LCEL chain composition", "LangChain"),
    ("Prefect flow deployment", "Prefect"),
    ("FastMCP tool decorator", "FastMCP"),
    ("MCP protocol specification", "McpProtocol"),
    ("PydanticAI agent structured output", "PydanticAI"),
    ("Temporal workflow retry policy", "Temporal"),
    ("Zep memory management", "Zep"),
    ("Google ADK agent", "GoogleADK"),
]

PIPELINE_STATE_FILE = Path(__file__).parent.parent / "data" / "pipeline_state" / "last_successful_run.json"


def get_client() -> QdrantClient:
    url = os.getenv("QDRANT_API_URL")
    key = os.getenv("QDRANT_API_KEY")
    if not url or not key:
        print("ERROR: QDRANT_API_URL and QDRANT_API_KEY must be set", file=sys.stderr)
        sys.exit(1)
    return QdrantClient(url=url, api_key=key, prefer_grpc=True)


def check_completeness(client: QdrantClient, collection: str, baseline: dict | None = None) -> dict[str, Any]:
    """Count points per source and compare to expected values."""
    baseline = baseline or load_baseline()
    expected_sources = baseline["sources"]
    expected_total = baseline["total"]
    source_counts: dict[str, int] = {}
    offset = None

    while True:
        points, next_offset = client.scroll(
            collection_name=collection,
            limit=250,
            offset=offset,
            with_payload=["metadata.source_name"],
            with_vectors=False,
        )
        for pt in points:
            src = pt.payload.get("metadata", {}).get("source_name", "Unknown")
            source_counts[src] = source_counts.get(src, 0) + 1
        if next_offset is None:
            break
        offset = next_offset

    total = sum(source_counts.values())
    mismatches = {}
    for src, expected in expected_sources.items():
        actual = source_counts.get(src, 0)
        if actual != expected:
            mismatches[src] = {"expected": expected, "actual": actual}

    missing = set(expected_sources) - set(source_counts)

    return {
        "pass": total == expected_total and not mismatches and not missing and not (set(source_counts) - set(expected_sources)),
        "total_points": total,
        "expected_total": expected_total,
        "source_counts": dict(sorted(source_counts.items())),
        "mismatches": mismatches,
        "missing_sources": sorted(missing),
        "unexpected_sources": sorted(set(source_counts) - set(expected_sources)),
        "baseline_observed_at": baseline["observed_at"],
    }


def check_search_quality(client: QdrantClient, collection: str, embedding_model: str) -> dict[str, Any]:
    """Run known-good queries and check if expected source appears in top-3."""
    # We need embeddings to search
    if embedding_model == "text-embedding-3-small":
        from langchain_openai import OpenAIEmbeddings
        embeddings = OpenAIEmbeddings(
            model="text-embedding-3-small",
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            dimensions=1536,
        )
    else:
        from langchain_community.embeddings import FastEmbedEmbeddings
        embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")

    results = []
    for query, expected_source in QUALITY_QUERIES:
        start = time.time()
        query_vector = embeddings.embed_query(query)
        search_result = client.query_points(
            collection_name=collection,
            query=query_vector,
            limit=3,
            with_payload=True,
        )
        elapsed = time.time() - start

        top_sources = [
            pt.payload.get("metadata", {}).get("source_name", "Unknown")
            for pt in search_result.points
        ]
        top_titles = [
            pt.payload.get("metadata", {}).get("title", "Untitled")
            for pt in search_result.points
        ]

        hit = expected_source in top_sources
        results.append({
            "query": query,
            "expected_source": expected_source,
            "top_sources": top_sources,
            "top_titles": top_titles,
            "hit": hit,
            "latency_s": round(elapsed, 3),
        })

    hits = sum(1 for r in results if r["hit"])
    return {
        "pass": hits >= 7,  # at least 7/9 queries should hit the expected source
        "hits": hits,
        "total": len(results),
        "hit_rate": round(hits / len(results), 3),
        "details": results,
    }


def check_cross_server_consistency(client: QdrantClient) -> dict[str, Any]:
    """Same query to both collections should return overlapping doc_ids."""
    from langchain_openai import OpenAIEmbeddings
    from langchain_community.embeddings import FastEmbedEmbeddings

    openai_emb = OpenAIEmbeddings(
        model="text-embedding-3-small",
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        dimensions=1536,
    )
    fastembed_emb = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")

    test_query = "how to deploy an MCP server"
    k = 10

    vec_openai = openai_emb.embed_query(test_query)
    vec_fastembed = fastembed_emb.embed_query(test_query)

    res_openai = client.query_points(
        collection_name="platform-docs",
        query=vec_openai,
        limit=k,
        with_payload=True,
    )
    res_fastembed = client.query_points(
        collection_name="platform-docs-fastembed",
        query=vec_fastembed,
        limit=k,
        with_payload=True,
    )

    ids_openai = {
        pt.payload.get("metadata", {}).get("doc_id")
        for pt in res_openai.points if pt.payload.get("metadata", {}).get("doc_id")
    }
    ids_fastembed = {
        pt.payload.get("metadata", {}).get("doc_id")
        for pt in res_fastembed.points if pt.payload.get("metadata", {}).get("doc_id")
    }

    overlap = ids_openai & ids_fastembed
    return {
        "diagnostic": True,  # Different embedding spaces have no justified overlap threshold
        "query": test_query,
        "k": k,
        "openai_doc_ids": sorted(ids_openai),
        "fastembed_doc_ids": sorted(ids_fastembed),
        "overlap_count": len(overlap),
        "overlap_doc_ids": sorted(overlap),
    }


def reservoir_sample(client, collection: str, sample_size: int = 20, seed: int = 0):
    """Seeded uniform sampling over the entire paginated collection."""
    rng = random.Random(seed)
    sample = []
    seen = 0
    offset = None
    while True:
        points, next_offset = client.scroll(collection_name=collection, limit=250,
            offset=offset, with_payload=True, with_vectors=False)
        for point in points:
            seen += 1
            if len(sample) < sample_size:
                sample.append(point)
            else:
                index = rng.randrange(seen)
                if index < sample_size:
                    sample[index] = point
        if next_offset is None:
            return sample
        offset = next_offset


def check_data_integrity(client: QdrantClient, collection: str) -> dict[str, Any]:
    """Validate a reproducible sample; an empty collection fails."""
    points = reservoir_sample(client, collection)

    issues = []
    for pt in points:
        metadata = pt.payload.get("metadata", {})
        for field in REQUIRED_METADATA_FIELDS:
            if field not in metadata or metadata[field] is None:
                issues.append({
                    "point_id": str(pt.id),
                    "missing_field": field,
                    "doc_id": metadata.get("doc_id", "unknown"),
                })

    return {
        "pass": bool(points) and not issues,
        "points_sampled": len(points),
        "issues": issues,
    }


def check_recency(collection: str, state_dir: Path | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Use only successful records for this collection; legacy naive times mean UTC."""
    state_dir = state_dir or PIPELINE_STATE_FILE.parent
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    records = []
    for path in (state_dir / "last_successful_run.json", state_dir / "audit_trail.jsonl"):
        if not path.exists():
            continue
        for content in (path.read_text().splitlines() if path.suffix == ".jsonl" else [path.read_text()]):
            try:
                record = json.loads(content)
                if record.get("collection_name") != collection or record.get("status") not in {"success", "no_changes", "no_deltas"}:
                    continue
                timestamp = datetime.fromisoformat(record["timestamp"])
                timestamp = timestamp.replace(tzinfo=timezone.utc) if timestamp.tzinfo is None else timestamp.astimezone(timezone.utc)
                records.append((timestamp, record))
            except (ValueError, KeyError, TypeError):
                continue
    if not records:
        return {"pass": False, "collection": collection, "error": "No successful operational record for collection"}
    timestamp, record = max(records, key=lambda pair: pair[0])
    age_days = (now.astimezone(timezone.utc) - timestamp).total_seconds() / 86400
    return {"pass": 0 <= age_days <= 30, "collection": collection,
            "last_run": timestamp.isoformat(), "age_days": round(age_days, 2),
            "mode": record.get("mode", "unknown"), "status": record["status"]}


def main():
    parser = argparse.ArgumentParser(description="Quality assessment for platform-docs MCP servers")
    parser.add_argument("--json", action="store_true", help="Output JSON only")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE, help="Dated v1 corpus baseline JSON")
    args = parser.parse_args()
    baseline = load_baseline(args.baseline)

    client = get_client()
    report: dict[str, Any] = {
        "timestamp": datetime.now().isoformat(),
        "checks": {},
    }

    def log(msg: str):
        if not args.json:
            print(msg)

    log("=" * 70)
    log("Platform-Docs MCP Server Quality Assessment")
    log("=" * 70)

    # 1. Completeness (both collections)
    for coll_name in COLLECTIONS:
        log(f"\n[1] Completeness: {coll_name}")
        result = check_completeness(client, coll_name, baseline)
        report["checks"][f"completeness_{coll_name}"] = result
        status = "PASS" if result["pass"] else "FAIL"
        log(f"    {status} - {result['total_points']}/{result['expected_total']} points")
        if result["mismatches"]:
            for src, diff in result["mismatches"].items():
                log(f"    MISMATCH {src}: expected={diff['expected']}, actual={diff['actual']}")
        if result["missing_sources"]:
            log(f"    MISSING: {', '.join(result['missing_sources'])}")

    # 2. Search quality (both collections)
    for coll_name, coll_cfg in COLLECTIONS.items():
        log(f"\n[2] Search quality: {coll_name}")
        result = check_search_quality(client, coll_name, coll_cfg["embedding_model"])
        report["checks"][f"search_quality_{coll_name}"] = result
        status = "PASS" if result["pass"] else "FAIL"
        log(f"    {status} - {result['hits']}/{result['total']} queries hit expected source (rate={result['hit_rate']})")
        for detail in result["details"]:
            marker = "OK" if detail["hit"] else "MISS"
            log(f"    [{marker}] \"{detail['query'][:50]}\" -> {detail['top_sources']}")

    # 3. Cross-server consistency
    log("\n[3] Cross-server consistency")
    result = check_cross_server_consistency(client)
    report["checks"]["cross_server_consistency"] = result
    status = "DIAGNOSTIC"
    log(f"    {status} - {result['overlap_count']}/{result['k']} docs overlap between collections")

    # 4. Data integrity (both collections)
    for coll_name in COLLECTIONS:
        log(f"\n[4] Data integrity: {coll_name}")
        result = check_data_integrity(client, coll_name)
        report["checks"][f"data_integrity_{coll_name}"] = result
        status = "PASS" if result["pass"] else "FAIL"
        log(f"    {status} - {result['points_sampled']} points sampled, {len(result['issues'])} issues")

    # 5. Collection-specific recency
    for collection in COLLECTIONS:
        result = check_recency(collection)
        report["checks"][f"recency_{collection}"] = result
        log(f"\n[5] Recency {collection}: {result}")

    # Summary
    all_checks = {name: check for name, check in report["checks"].items() if not check.get("diagnostic")}
    passed = sum(1 for c in all_checks.values() if c.get("pass"))
    total = len(all_checks)
    report["summary"] = {
        "passed": passed,
        "total": total,
        "all_passed": passed == total,
    }

    log(f"\n{'=' * 70}")
    log(f"Summary: {passed}/{total} checks passed")
    log(f"{'=' * 70}")

    if args.json:
        print(json.dumps(report, indent=2, default=str))
    else:
        # Also dump JSON for programmatic use
        print(f"\nJSON report:")
        print(json.dumps(report["summary"], indent=2))

    sys.exit(0 if report["summary"]["all_passed"] else 1)


if __name__ == "__main__":
    main()
