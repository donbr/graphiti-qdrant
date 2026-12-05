#!/usr/bin/env python3
"""
State-of-the-art 2026 documentation refresh pipeline.

Usage:
    uv run python scripts/refresh_pipeline.py
    uv run python scripts/refresh_pipeline.py --collection platform-docs --embedding-model openai
    uv run python scripts/refresh_pipeline.py --dry-run
"""

import asyncio
import time
import argparse
from pathlib import Path
import os
import sys
from dotenv import load_dotenv

# Add scripts directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from models import EmbeddingModelType, PipelineReport, DocumentSource
from config import log_phase_start, log_phase_complete, log_error, SOURCES, SOURCE_PATTERNS
from skills.download_docs import download_docs_skill
from skills.process_docs import process_docs_skill
from skills.sync_docs import sync_docs_skill

# Load environment variables
load_dotenv()


def validate_environment() -> None:
    """Validate environment variables and connectivity"""
    from qdrant_client import QdrantClient

    # Check Qdrant credentials
    qdrant_url = os.getenv("QDRANT_API_URL")
    qdrant_key = os.getenv("QDRANT_API_KEY")

    if not qdrant_url or not qdrant_key:
        raise ValueError("QDRANT_API_URL and QDRANT_API_KEY must be set in .env")

    # Test connectivity
    try:
        client = QdrantClient(url=qdrant_url, api_key=qdrant_key)
        client.get_collections()
        print("✓ Qdrant connectivity OK")
    except Exception as e:
        raise ValueError(f"Qdrant connectivity failed: {e}")

    print("✓ Environment validation complete")


def load_sources() -> list[DocumentSource]:
    """Load all documentation sources with configurations"""
    sources = []
    for name, (llms_url, llms_full_url) in SOURCES.items():
        sources.append(DocumentSource(
            name=name,
            llms_url=llms_url,
            llms_full_url=llms_full_url,
            pattern_type=SOURCE_PATTERNS[name]
        ))
    return sources


async def refresh_pipeline(
    collection: str,
    embedding_model: EmbeddingModelType,
    create_snapshot: bool = True
) -> PipelineReport:
    """Run the full refresh pipeline"""

    # Load sources
    sources = load_sources()
    print(f"Loaded {len(sources)} documentation sources")

    start_time = time.time()

    # Phase 1: Download
    log_phase_start("download-docs", source_count=len(sources))
    download_manifest = await download_docs_skill(sources, Path("data/raw"))
    log_phase_complete("download-docs", download_manifest.total_duration_seconds,
                      successful=download_manifest.successful, failed=download_manifest.failed)

    # Check for download failures
    if download_manifest.failed > 0:
        print(f"\nWarning: {download_manifest.failed} sources failed to download")
        for result in download_manifest.sources:
            if result.status == "failed":
                print(f"  ✗ {result.source}: {result.error}")

    # Phase 2: Process
    log_phase_start("process-docs", source_count=len(sources))
    usable = {result.source for result in download_manifest.sources if result.status == "success"}
    if not usable:
        raise ValueError("No usable downloaded sources; refusing stale local input")
    processing_manifest, pages = process_docs_skill(
        Path("data/raw"), [source for source in sources if source.name in usable]
    )
    log_phase_complete("process-docs", processing_manifest.total_duration_seconds,
                      total_pages=processing_manifest.total_pages)

    # Check for processing failures
    if processing_manifest.total_pages == 0:
        raise ValueError("No pages were processed - check download and splitting logic")

    # Phase 3: Sync
    log_phase_start("sync-docs", page_count=len(pages), collection=collection)
    sync_report = await sync_docs_skill(pages, collection, embedding_model, create_snapshot)
    log_phase_complete("sync-docs", sync_report.stats.duration_seconds,
                      synced=sync_report.stats.pages_synced)

    # Generate final report
    report = PipelineReport(
        collection_name=collection,
        embedding_model=embedding_model,
        download=download_manifest,
        processing=processing_manifest,
        sync=sync_report,
        total_duration_seconds=time.time() - start_time,
        total_cost_usd=sync_report.cost_usd
    )

    return report


def main():
    """Main entry point with CLI argument parsing"""
    parser = argparse.ArgumentParser(
        description='Refresh documentation collection from all sources'
    )
    parser.add_argument(
        '--collection',
        type=str,
        default='platform-docs',
        help='Qdrant collection name (default: platform-docs)'
    )
    parser.add_argument(
        '--embedding-model',
        type=str,
        choices=['openai', 'fastembed'],
        default='openai',
        help='Embedding model to use (default: openai)'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Validate environment without execution'
    )
    parser.add_argument(
        '--no-snapshot',
        action='store_true',
        help='Skip pre-sync snapshot creation'
    )
    args = parser.parse_args()

    # Phase 0: Validation
    if args.dry_run:
        validate_environment()
        print("✓ Dry-run complete - ready to execute")
        return

    try:
        # Convert embedding model string to enum
        embedding_model = EmbeddingModelType(args.embedding_model)

        # Run pipeline
        report = asyncio.run(refresh_pipeline(
            collection=args.collection,
            embedding_model=embedding_model,
            create_snapshot=(not args.no_snapshot)
        ))

        # Save report
        report_path = Path("data/reports")
        report_path.mkdir(parents=True, exist_ok=True)
        report_file = report_path / "pipeline_report.json"
        report_file.write_text(report.model_dump_json(indent=2))

        # Success output
        print("\n" + "="*60)
        print(f"✓ Pipeline complete!")
        print(f"  Collection: {args.collection}")
        print(f"  Pages: {report.processing.total_pages}")
        print(f"  Duration: {report.total_duration_seconds:.1f}s")
        print(f"  Cost: ${report.total_cost_usd:.6f}")
        print(f"  Report: {report_file}")
        print("="*60)

    except Exception as e:
        log_error("pipeline", e)
        print(f"\n✗ Pipeline failed: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
