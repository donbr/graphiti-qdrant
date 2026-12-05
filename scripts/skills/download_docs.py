"""
Download documentation sources skill.

Async parallel download of all documentation sources using httpx.
"""

import asyncio
import time
from pathlib import Path
import httpx
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from models import DocumentSource, DownloadResult, DownloadManifest
from config import log_progress


async def download_source(
    client: httpx.AsyncClient,
    source: DocumentSource,
    output_dir: Path
) -> DownloadResult:
    """Download a single documentation source"""
    source_dir = output_dir / source.name
    source_dir.mkdir(parents=True, exist_ok=True)

    start_time = time.time()

    try:
        # Download llms-full.txt (we only need this one for full refresh)
        response = await client.get(str(source.llms_full_url), timeout=60.0)
        response.raise_for_status()

        # Save to disk
        file_path = source_dir / "llms-full.txt"
        file_path.write_bytes(response.content)

        return DownloadResult(
            source=source.name,
            status="success",
            size_bytes=len(response.content),
            duration_seconds=time.time() - start_time
        )
    except Exception as e:
        return DownloadResult(
            source=source.name,
            status="failed",
            error=str(e),
            duration_seconds=time.time() - start_time
        )


async def download_docs_skill(
    sources: list[DocumentSource],
    output_dir: Path
) -> DownloadManifest:
    """Download all documentation sources in parallel"""
    start_time = time.time()

    async with httpx.AsyncClient() as client:
        tasks = [download_source(client, src, output_dir) for src in sources]
        results = await asyncio.gather(*tasks)

    manifest = DownloadManifest(
        total_sources=len(sources),
        successful=sum(1 for r in results if r.status == "success"),
        failed=sum(1 for r in results if r.status == "failed"),
        total_bytes=sum(r.size_bytes for r in results),
        total_duration_seconds=time.time() - start_time,
        sources=list(results)
    )

    return manifest
