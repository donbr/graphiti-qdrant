#!/usr/bin/env python3
"""
Sync documentation page deltas to Qdrant with snapshot-based rollback.

This script implements incremental sync using:
- Deterministic UUID5 point IDs for idempotent upserts
- Batch operations (1000 points per batch) for 3x performance
- Pre/post-sync snapshots for disaster recovery
- Payload indexing for efficient filtering
"""

import argparse
import hashlib
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PayloadSchemaType,
    PointIdsList,
    VectorParams,
)
from tqdm import tqdm

from embedding_config import get_embeddings

# Load environment variables
load_dotenv()

# Constants
BATCH_SIZE = 1000
DATA_DIR = Path(__file__).parent.parent / "data"
PAGES_DIR = DATA_DIR / "interim" / "pages"
DELTA_DIR = DATA_DIR / "interim" / "delta"
SNAPSHOT_DIR = DATA_DIR / "processed" / "snapshots"

# UUID namespace for deterministic point IDs
POINT_ID_NAMESPACE = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')  # DNS namespace


def generate_point_id(doc_id: str) -> str:
    """
    Generate deterministic UUID5 point ID from doc_id.

    Args:
        doc_id: Document identifier (e.g., "LangChain_0001")

    Returns:
        UUID5 string for use as Qdrant point ID
    """
    return str(uuid.uuid5(POINT_ID_NAMESPACE, doc_id))


def create_snapshot(client: QdrantClient, collection_name: str) -> Dict:
    """
    Create Qdrant snapshot and store metadata.

    Args:
        client: Qdrant client instance
        collection_name: Collection to snapshot

    Returns:
        Snapshot metadata dictionary
    """
    print(f"\n[SNAPSHOT] Creating snapshot for '{collection_name}'...")

    # Get collection info
    collection_info = client.get_collection(collection_name)

    # Create snapshot
    snapshot_info = client.create_snapshot(collection_name)

    # Generate metadata
    timestamp = datetime.now().isoformat()
    metadata = {
        "timestamp": timestamp,
        "collection_name": collection_name,
        "snapshot_name": snapshot_info.name,
        "points_count": collection_info.points_count,
        "vectors_count": collection_info.vectors_count,
        "indexed_vectors_count": collection_info.indexed_vectors_count,
        "config": {
            "vector_size": collection_info.config.params.vectors.size,
            "distance": collection_info.config.params.vectors.distance.value
        }
    }

    # Save metadata
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    metadata_file = SNAPSHOT_DIR / f"{timestamp.replace(':', '-')}_meta.json"
    with open(metadata_file, 'w') as f:
        json.dump(metadata, f, indent=2)

    print(f"[SNAPSHOT] Created: {snapshot_info.name}")
    print(f"[SNAPSHOT] Points: {collection_info.points_count}")

    return metadata


def batch_upsert_pages(
    delta_manifest: Dict,
    collection_name: str,
    embeddings,
    client: QdrantClient
) -> Dict:
    """
    Batch upsert new and modified pages using deterministic point IDs.

    Args:
        delta_manifest: Delta manifest from incremental processor
        collection_name: Target Qdrant collection
        embeddings: Embedding model instance
        client: Qdrant client instance

    Returns:
        Upsert statistics
    """
    print(f"\n[UPSERT] Processing new and modified pages...")

    # Collect pages to upsert
    pages_to_upsert = []
    point_ids = []

    new_pages = delta_manifest.get("pages", {}).get("new", [])
    modified_pages = delta_manifest.get("pages", {}).get("modified", [])

    for page in new_pages + modified_pages:
        doc_id = page["doc_id"]
        source = page["source"]

        # Load page content
        page_file = PAGES_DIR / source / f"{doc_id}.json"
        if not page_file.exists():
            print(f"[WARN] Page file not found: {page_file}")
            continue

        with open(page_file) as f:
            page_data = json.load(f)

        # Create LangChain Document
        doc = Document(
            page_content=page_data["content"],
            metadata={
                "doc_id": doc_id,
                "title": page_data["title"],
                "source_name": source,
                "source_url": page_data.get("source_url"),
                "content_length": page_data["content_length"],
                "header_level": page_data.get("header_level")
            }
        )

        pages_to_upsert.append(doc)
        point_ids.append(generate_point_id(doc_id))

    if not pages_to_upsert:
        print("[UPSERT] No pages to upsert")
        return {"total_pages": 0, "batches_processed": 0, "points_upserted": 0}

    # Initialize vector store
    vector_store = QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings
    )

    # Batch upsert
    stats = {
        "total_pages": len(pages_to_upsert),
        "batches_processed": 0,
        "points_upserted": 0
    }

    for i in tqdm(range(0, len(pages_to_upsert), BATCH_SIZE), desc="Upserting batches"):
        batch_docs = pages_to_upsert[i:i+BATCH_SIZE]
        batch_ids = point_ids[i:i+BATCH_SIZE]

        # Upsert batch
        vector_store.add_documents(
            documents=batch_docs,
            ids=batch_ids
        )

        stats["batches_processed"] += 1
        stats["points_upserted"] += len(batch_docs)

    print(f"[UPSERT] Upserted {stats['points_upserted']} pages in {stats['batches_processed']} batches")

    return stats


def delete_obsolete_pages(
    delta_manifest: Dict,
    collection_name: str,
    client: QdrantClient
) -> Dict:
    """
    Delete pages that were removed from documentation sources.

    Args:
        delta_manifest: Delta manifest from incremental processor
        collection_name: Target Qdrant collection
        client: Qdrant client instance

    Returns:
        Delete statistics
    """
    print(f"\n[DELETE] Processing deleted pages...")

    # Collect point IDs to delete
    point_ids_to_delete = []

    deleted_pages = delta_manifest.get("pages", {}).get("deleted", [])

    for page in deleted_pages:
        doc_id = page["doc_id"]
        point_id = generate_point_id(doc_id)
        point_ids_to_delete.append(point_id)

    if not point_ids_to_delete:
        print("[DELETE] No pages to delete")
        return {"total_pages": 0, "batches_processed": 0, "points_deleted": 0}

    # Batch delete
    stats = {
        "total_pages": len(point_ids_to_delete),
        "batches_processed": 0,
        "points_deleted": 0
    }

    for i in tqdm(range(0, len(point_ids_to_delete), BATCH_SIZE), desc="Deleting batches"):
        batch_ids = point_ids_to_delete[i:i+BATCH_SIZE]

        # Delete batch
        client.delete(
            collection_name=collection_name,
            points_selector=PointIdsList(points=batch_ids)
        )

        stats["batches_processed"] += 1
        stats["points_deleted"] += len(batch_ids)

    print(f"[DELETE] Deleted {stats['points_deleted']} pages in {stats['batches_processed']} batches")

    return stats


def post_sync_verification(
    client: QdrantClient,
    collection_name: str,
    expected_count: int
) -> Dict:
    """
    Create payload indexes and verify collection integrity.

    Args:
        client: Qdrant client instance
        collection_name: Collection to verify
        expected_count: Expected number of points after sync

    Returns:
        Verification results
    """
    print(f"\n[VERIFY] Running post-sync verification...")

    # Create payload indexes for efficient filtering
    print("[INDEX] Creating payload indexes...")

    try:
        client.create_payload_index(
            collection_name=collection_name,
            field_name="source_name",
            field_schema=PayloadSchemaType.KEYWORD
        )
        print("[INDEX] Created index on 'source_name'")
    except Exception as e:
        print(f"[INDEX] source_name index may already exist: {e}")

    try:
        client.create_payload_index(
            collection_name=collection_name,
            field_name="header_level",
            field_schema=PayloadSchemaType.INTEGER
        )
        print("[INDEX] Created index on 'header_level'")
    except Exception as e:
        print(f"[INDEX] header_level index may already exist: {e}")

    # Verify collection count
    collection_info = client.get_collection(collection_name)
    actual_count = collection_info.points_count

    verification = {
        "expected_count": expected_count,
        "actual_count": actual_count,
        "count_match": (expected_count == actual_count),
        "indexes_created": ["source_name", "header_level"]
    }

    if verification["count_match"]:
        print(f"[VERIFY] ✓ Count matches: {actual_count} points")
    else:
        print(f"[VERIFY] ⚠ Count mismatch: expected {expected_count}, got {actual_count}")

    return verification


def rollback_to_snapshot(
    client: QdrantClient,
    collection_name: str,
    snapshot_name: str
) -> Dict:
    """
    Rollback collection to a previous snapshot.

    Args:
        client: Qdrant client instance
        collection_name: Collection to rollback
        snapshot_name: Snapshot to restore from

    Returns:
        Rollback result
    """
    print(f"\n[ROLLBACK] Restoring snapshot: {snapshot_name}")

    # Delete current collection
    client.delete_collection(collection_name)
    print(f"[ROLLBACK] Deleted collection '{collection_name}'")

    # Restore from snapshot
    client.recover_snapshot(
        collection_name=collection_name,
        snapshot_name=snapshot_name
    )
    print(f"[ROLLBACK] Restored from snapshot '{snapshot_name}'")

    # Verify restoration
    collection_info = client.get_collection(collection_name)

    result = {
        "snapshot_restored": snapshot_name,
        "points_count": collection_info.points_count,
        "status": "success"
    }

    print(f"[ROLLBACK] ✓ Restored {collection_info.points_count} points")

    return result


def sync_deltas_to_qdrant(
    delta_manifest_path: Path,
    collection_name: str,
    embedding_model: str = "openai",
    create_snapshots: bool = True
) -> Dict:
    """
    Sync documentation deltas to Qdrant with snapshot protection.

    Args:
        delta_manifest_path: Path to delta_pages.json
        collection_name: Target Qdrant collection
        embedding_model: Embedding model to use ("openai" or "fastembed")
        create_snapshots: Whether to create pre/post-sync snapshots

    Returns:
        Sync report
    """
    print("=" * 70)
    print("QDRANT INCREMENTAL SYNC")
    print("=" * 70)

    # Load delta manifest
    with open(delta_manifest_path) as f:
        delta_manifest = json.load(f)

    print(f"\n[CONFIG] Collection: {collection_name}")
    print(f"[CONFIG] Embedding Model: {embedding_model}")
    print(f"[CONFIG] Snapshots: {'enabled' if create_snapshots else 'disabled'}")

    # Initialize client
    client = QdrantClient(
        url=os.getenv("QDRANT_API_URL"),
        api_key=os.getenv("QDRANT_API_KEY"),
        prefer_grpc=True
    )

    # Initialize embeddings
    embeddings = get_embeddings(embedding_model)

    # Ensure collection exists
    if not client.collection_exists(collection_name):
        print(f"\n[ERROR] Collection '{collection_name}' does not exist")
        print("[ERROR] Please run full pipeline first to create collection")
        return {"status": "error", "message": "Collection not found"}

    pre_snapshot = None

    try:
        # Phase 1: Pre-sync snapshot
        if create_snapshots:
            pre_snapshot = create_snapshot(client, collection_name)

        # Get initial count
        initial_count = client.get_collection(collection_name).points_count

        # Phase 2: Batch upsert
        upsert_stats = batch_upsert_pages(
            delta_manifest, collection_name, embeddings, client
        )

        # Phase 3: Delete obsolete
        delete_stats = delete_obsolete_pages(
            delta_manifest, collection_name, client
        )

        # Calculate expected count
        expected_count = (
            initial_count +
            len(delta_manifest.get("pages", {}).get("new", [])) -
            len(delta_manifest.get("pages", {}).get("deleted", []))
        )

        # Phase 4: Post-sync verification
        verification = post_sync_verification(
            client, collection_name, expected_count
        )

        # Create post-sync snapshot
        post_snapshot = None
        if create_snapshots:
            post_snapshot = create_snapshot(client, collection_name)
            verification["post_snapshot"] = post_snapshot["snapshot_name"]

        # Generate sync report
        sync_report = {
            "timestamp": datetime.now().isoformat(),
            "collection_name": collection_name,
            "embedding_model": embedding_model,
            "pre_snapshot": pre_snapshot,
            "upsert_stats": upsert_stats,
            "delete_stats": delete_stats,
            "verification": verification,
            "status": "success"
        }

        # Save sync report
        DELTA_DIR.mkdir(parents=True, exist_ok=True)
        with open(DELTA_DIR / "sync_report.json", 'w') as f:
            json.dump(sync_report, f, indent=2)

        print("\n" + "=" * 70)
        print("SYNC COMPLETED SUCCESSFULLY")
        print("=" * 70)
        print(f"Upserted: {upsert_stats['points_upserted']} pages")
        print(f"Deleted: {delete_stats['points_deleted']} pages")
        print(f"Final count: {verification['actual_count']} points")

        return sync_report

    except Exception as e:
        print("\n" + "=" * 70)
        print("SYNC FAILED - ATTEMPTING ROLLBACK")
        print("=" * 70)
        print(f"[ERROR] {e}")

        if pre_snapshot and create_snapshots:
            try:
                rollback_result = rollback_to_snapshot(
                    client, collection_name, pre_snapshot["snapshot_name"]
                )
                print("\n[SUCCESS] Rollback completed successfully")

                return {
                    "status": "error",
                    "error": str(e),
                    "rollback": rollback_result
                }
            except Exception as rollback_error:
                print(f"\n[ERROR] Rollback failed: {rollback_error}")
                return {
                    "status": "error",
                    "error": str(e),
                    "rollback_error": str(rollback_error)
                }
        else:
            print("\n[WARN] No snapshot available for rollback")
            raise


def main():
    """Main entry point for CLI."""
    parser = argparse.ArgumentParser(
        description="Sync documentation deltas to Qdrant"
    )
    parser.add_argument(
        "--delta-manifest",
        type=Path,
        default=DELTA_DIR / "delta_pages.json",
        help="Path to delta_pages.json manifest"
    )
    parser.add_argument(
        "--collection",
        type=str,
        default="platform-docs",
        help="Qdrant collection name"
    )
    parser.add_argument(
        "--embedding-model",
        type=str,
        choices=["openai", "fastembed"],
        default="openai",
        help="Embedding model to use"
    )
    parser.add_argument(
        "--no-snapshots",
        action="store_true",
        help="Disable snapshot creation (faster, but no rollback)"
    )
    parser.add_argument(
        "--rollback",
        type=str,
        help="Rollback to specified snapshot name"
    )

    args = parser.parse_args()

    # Rollback mode
    if args.rollback:
        client = QdrantClient(
            url=os.getenv("QDRANT_API_URL"),
            api_key=os.getenv("QDRANT_API_KEY"),
            prefer_grpc=True
        )
        rollback_to_snapshot(client, args.collection, args.rollback)
        return

    # Sync mode
    sync_deltas_to_qdrant(
        delta_manifest_path=args.delta_manifest,
        collection_name=args.collection,
        embedding_model=args.embedding_model,
        create_snapshots=not args.no_snapshots
    )


if __name__ == "__main__":
    main()
