"""
Sync documentation to Qdrant skill.

Batch upload with deterministic point IDs, optional snapshots, and cost tracking.
"""

import time
import uuid
from pathlib import Path
import sys
import os
from qdrant_client import QdrantClient
from langchain_qdrant import QdrantVectorStore
from langchain_core.documents import Document

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from models import DocumentPage, SyncReport, SyncStats, EmbeddingModelType
from embedding_config import get_embeddings


def generate_point_id(doc_id: str) -> str:
    """Generate deterministic UUID5 from doc_id for idempotent upserts"""
    namespace = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')
    return str(uuid.uuid5(namespace, doc_id))


async def sync_docs_skill(
    pages: list[DocumentPage],
    collection_name: str,
    embedding_model: EmbeddingModelType,
    create_snapshot: bool = True
) -> SyncReport:
    """Sync pages to Qdrant with batch operations"""
    start_time = time.time()

    # Initialize clients
    client = QdrantClient(
        url=os.getenv("QDRANT_API_URL"),
        api_key=os.getenv("QDRANT_API_KEY"),
        prefer_grpc=True
    )
    embeddings = get_embeddings(embedding_model.value)

    # Optional snapshot
    snapshot_name = None
    if create_snapshot:
        try:
            # Create snapshot before sync
            snapshot_result = client.create_snapshot(collection_name)
            if snapshot_result:
                snapshot_name = snapshot_result.name
        except Exception as e:
            # Collection might not exist yet - that's okay
            print(f"Note: Could not create snapshot (collection may not exist): {e}")

    # Convert to LangChain documents
    documents = []
    ids = []

    for page in pages:
        doc = Document(
            page_content=page.content,
            metadata={
                "doc_id": page.doc_id,
                "title": page.title,
                "source_name": page.source_name,
                "source_url": str(page.source_url) if page.source_url else None,
                "content_length": page.content_length,
                "header_level": page.header_level,
                "section_path": page.section_path,
                "parent_title": page.parent_title,
                "parent_index": page.parent_index,
            }
        )
        documents.append(doc)
        ids.append(generate_point_id(page.doc_id))

    # Batch upsert using from_documents (handles both create and update)
    vector_store = QdrantVectorStore.from_documents(
        documents=documents,
        embedding=embeddings,
        collection_name=collection_name,
        url=os.getenv("QDRANT_API_URL"),
        api_key=os.getenv("QDRANT_API_KEY"),
        prefer_grpc=True,
        ids=ids,
    )

    # Get final count
    final_count = client.get_collection(collection_name).points_count

    # Calculate cost (OpenAI only)
    cost_usd = 0.0
    if embedding_model == EmbeddingModelType.OPENAI:
        cost_per_page = 0.00002  # text-embedding-3-small cost
        cost_usd = len(pages) * cost_per_page

    # Calculate number of batches (QdrantVectorStore batches internally)
    batch_size = 1000
    batches_processed = (len(pages) + batch_size - 1) // batch_size

    return SyncReport(
        collection_name=collection_name,
        embedding_model=embedding_model,
        stats=SyncStats(
            pages_synced=len(pages),
            batches_processed=batches_processed,
            duration_seconds=time.time() - start_time,
            snapshot_created=(snapshot_name is not None),
            snapshot_name=snapshot_name
        ),
        final_count=final_count,
        cost_usd=cost_usd,
        status="success"
    )
