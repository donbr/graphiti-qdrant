#!/usr/bin/env python3
"""
Download llms.txt and llms-full.txt files from documentation sources.

Usage:
    uv run scripts-temp/download_llms_raw.py

Downloads files to data/raw/{source}/ directory structure:
    data/raw/Cursor/llms.txt
    data/raw/Cursor/llms-full.txt
    ...
"""

import argparse
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

# Source definitions: name -> (llms.txt URL, llms-full.txt URL)
SOURCES = {
    'Cursor': (
        'https://docs.cursor.com/llms.txt',
        'https://docs.cursor.com/llms-full.txt',
    ),
    'PydanticAI': (
        'https://ai.pydantic.dev/llms.txt',
        'https://ai.pydantic.dev/llms-full.txt',
    ),
    'McpProtocol': (
        'https://modelcontextprotocol.io/llms.txt',
        'https://modelcontextprotocol.io/llms-full.txt',
    ),
    'FastMCP': (
        'https://gofastmcp.com/llms.txt',
        'https://gofastmcp.com/llms-full.txt',
    ),
    'LangChain': (
        'https://docs.langchain.com/llms.txt',
        'https://docs.langchain.com/llms-full.txt',
    ),
    'Prefect': (
        'https://docs.prefect.io/llms.txt',
        'https://docs.prefect.io/llms-full.txt',
    ),
    'Anthropic': (
        'https://platform.claude.com/llms.txt',
        'https://platform.claude.com/llms-full.txt',
    ),
    'OpenAI': (
        'https://cdn.openai.com/API/docs/txt/llms.txt',
        'https://cdn.openai.com/API/docs/txt/llms-full.txt',
    ),
    'Vue': (
        'https://vuejs.org/llms.txt',
        'https://vuejs.org/llms-full.txt',
    ),
    'Supabase': (
        'https://supabase.com/docs/llms.txt',
        'https://supabase.com/llms-full.txt',
    ),
    'Zep': (
        'https://help.getzep.com/llms.txt',
        'https://help.getzep.com/llms-full.txt',
    ),
    'Temporal': (
        'https://docs.temporal.io/llms.txt',
        'https://docs.temporal.io/llms-full.txt',
    ),
    'GoogleADK': (
        'https://google.github.io/adk-docs/llms.txt',
        'https://google.github.io/adk-docs/llms-full.txt',
    ),
}

# Output directory
OUTPUT_DIR = Path(__file__).parent.parent / 'data' / 'raw'


def compute_content_hash(file_path: Path) -> str:
    """Compute SHA-256 hash of file content.

    Args:
        file_path: Path to the file to hash

    Returns:
        SHA-256 hex digest
    """
    sha256 = hashlib.sha256()

    # Read file in 64KB chunks to handle large files efficiently
    with open(file_path, 'rb') as f:
        while chunk := f.read(65536):
            sha256.update(chunk)

    return sha256.hexdigest()


async def check_http_headers(
    client: httpx.AsyncClient,
    url: str,
    source_dir: Path
) -> dict:
    """Check HTTP headers for change detection (ETag, Last-Modified, Content-Length).

    Compares current headers with saved values to detect if download is needed.

    Args:
        client: HTTP client for making requests
        url: URL to check
        source_dir: Directory where header files are stored

    Returns:
        Dict with {changed: bool, etag: {old, new}, last_modified: {old, new},
                   content_length: {old, new}}
    """
    result = {
        'changed': False,
        'etag': {'old': None, 'new': None},
        'last_modified': {'old': None, 'new': None},
        'content_length': {'old': None, 'new': None},
    }

    try:
        # Perform HEAD request to get headers without downloading content
        response = await client.head(url, follow_redirects=True)
        response.raise_for_status()

        # Extract headers
        new_etag = response.headers.get('ETag')
        new_last_modified = response.headers.get('Last-Modified')
        new_content_length = response.headers.get('Content-Length')

        # Load previous header values
        etag_file = source_dir / '.etag'
        last_modified_file = source_dir / '.last-modified'
        content_length_file = source_dir / '.content-length'

        old_etag = etag_file.read_text().strip() if etag_file.exists() else None
        old_last_modified = last_modified_file.read_text().strip() if last_modified_file.exists() else None
        old_content_length = content_length_file.read_text().strip() if content_length_file.exists() else None

        # Update result
        result['etag'] = {'old': old_etag, 'new': new_etag}
        result['last_modified'] = {'old': old_last_modified, 'new': new_last_modified}
        result['content_length'] = {'old': old_content_length, 'new': new_content_length}

        # Detect changes
        if new_etag and old_etag and new_etag != old_etag:
            result['changed'] = True
        elif new_last_modified and old_last_modified and new_last_modified != old_last_modified:
            result['changed'] = True
        elif new_content_length and old_content_length and new_content_length != old_content_length:
            result['changed'] = True
        elif not old_etag and not old_last_modified:
            # First run - no previous headers
            result['changed'] = True

    except Exception as e:
        # If HEAD request fails, assume changed (fallback to GET)
        result['changed'] = True
        result['error'] = str(e)

    return result


async def download_file(
    client: httpx.AsyncClient,
    url: str,
    output_path: Path,
    check_changes: bool = False,
    force: bool = False
) -> dict:
    """Download a single file with optional change detection.

    Args:
        client: HTTP client for making requests
        url: URL to download
        output_path: Path to save the downloaded file
        check_changes: If True, check HTTP headers and content hash before downloading
        force: If True, ignore change detection and always download

    Returns:
        Dict with status, size_bytes, headers, content_hash, and error (if any)
    """
    source_dir = output_path.parent
    source_dir.mkdir(parents=True, exist_ok=True)

    result = {
        'status': 'unknown',
        'size_bytes': 0,
        'url': url,
        'headers': {},
        'content_hash': None,
    }

    try:
        # Check for changes if requested (and not forcing download)
        if check_changes and not force:
            header_check = await check_http_headers(client, url, source_dir)

            # If file exists and headers unchanged, check content hash
            if not header_check['changed'] and output_path.exists():
                # Compute hash of existing file
                old_hash_file = source_dir / f'.{output_path.name}.sha256'
                old_hash = old_hash_file.read_text().strip() if old_hash_file.exists() else None

                # Download to check hash (we need content for hash comparison)
                response = await client.get(url, follow_redirects=True)
                response.raise_for_status()

                # Compute new hash
                new_hash = hashlib.sha256(response.content).hexdigest()

                if old_hash and new_hash == old_hash:
                    # Content unchanged - skip download
                    result['status'] = 'skipped'
                    result['size_bytes'] = len(response.content)
                    result['content_hash'] = new_hash
                    result['headers'] = dict(header_check)
                    return result

                # Content changed - update file
                output_path.write_bytes(response.content)
                old_hash_file.write_text(new_hash, encoding='utf-8')

                result['status'] = 'success'
                result['size_bytes'] = len(response.content)
                result['content_hash'] = new_hash
                result['headers'] = dict(header_check)

                # Save headers
                if header_check['etag']['new']:
                    (source_dir / '.etag').write_text(header_check['etag']['new'], encoding='utf-8')
                if header_check['last_modified']['new']:
                    (source_dir / '.last-modified').write_text(header_check['last_modified']['new'], encoding='utf-8')
                if header_check['content_length']['new']:
                    (source_dir / '.content-length').write_text(header_check['content_length']['new'], encoding='utf-8')

                return result

        # Normal download (no change detection or headers changed)
        response = await client.get(url, follow_redirects=True)
        response.raise_for_status()

        output_path.write_bytes(response.content)

        # Compute and save content hash
        content_hash = hashlib.sha256(response.content).hexdigest()
        hash_file = source_dir / f'.{output_path.name}.sha256'
        hash_file.write_text(content_hash, encoding='utf-8')

        # Save HTTP headers if available
        if etag := response.headers.get('ETag'):
            (source_dir / '.etag').write_text(etag, encoding='utf-8')
        if last_modified := response.headers.get('Last-Modified'):
            (source_dir / '.last-modified').write_text(last_modified, encoding='utf-8')
        if content_length := response.headers.get('Content-Length'):
            (source_dir / '.content-length').write_text(content_length, encoding='utf-8')

        result['status'] = 'success'
        result['size_bytes'] = len(response.content)
        result['content_hash'] = content_hash
        result['headers'] = {
            'etag': response.headers.get('ETag'),
            'last_modified': response.headers.get('Last-Modified'),
            'content_length': response.headers.get('Content-Length'),
        }

        return result

    except httpx.HTTPStatusError as e:
        result['status'] = 'failed'
        result['error'] = f'HTTP {e.response.status_code}'
        return result
    except httpx.RequestError as e:
        result['status'] = 'failed'
        result['error'] = f'Request failed: {type(e).__name__}'
        return result
    except Exception as e:
        result['status'] = 'failed'
        result['error'] = str(e)
        return result


async def download_source(
    client: httpx.AsyncClient,
    name: str,
    urls: tuple[str, str],
    check_changes: bool = False,
    force: bool = False
) -> dict:
    """Download both llms.txt and llms-full.txt for a source.

    Args:
        client: HTTP client for making requests
        name: Source name
        urls: Tuple of (llms.txt URL, llms-full.txt URL)
        check_changes: If True, check for changes before downloading
        force: If True, force download regardless of changes

    Returns:
        Dict with results for both files
    """
    llms_url, llms_full_url = urls
    source_dir = OUTPUT_DIR / name

    # Download both files concurrently
    llms_result, llms_full_result = await asyncio.gather(
        download_file(client, llms_url, source_dir / 'llms.txt', check_changes, force),
        download_file(client, llms_full_url, source_dir / 'llms-full.txt', check_changes, force),
    )

    return {
        'llms.txt': llms_result,
        'llms-full.txt': llms_full_result,
    }


def generate_change_manifest(source_results: dict, output_dir: Path) -> dict:
    """Generate change detection manifest.

    Categorizes sources into changed vs unchanged based on download status.

    Args:
        source_results: Dict of source_name -> {llms.txt: result, llms-full.txt: result}
        output_dir: Directory to save change manifest

    Returns:
        Dict with changed_sources, unchanged_sources, and statistics
    """
    changed_sources = []
    unchanged_sources = []
    failed_sources = []

    for source_name, results in source_results.items():
        llms_full_result = results['llms-full.txt']

        # Check if source changed (status is 'success' not 'skipped')
        if llms_full_result['status'] == 'success':
            changed_sources.append({
                'source': source_name,
                'llms_full': {
                    'size_bytes': llms_full_result['size_bytes'],
                    'content_hash': llms_full_result.get('content_hash'),
                    'headers': llms_full_result.get('headers', {}),
                },
            })
        elif llms_full_result['status'] == 'skipped':
            unchanged_sources.append({
                'source': source_name,
                'reason': 'no_changes_detected',
            })
        elif llms_full_result['status'] == 'failed':
            failed_sources.append({
                'source': source_name,
                'status': 'failed',
                'error': llms_full_result.get('error'),
            })

    change_manifest = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'total_sources': len(source_results),
        'changed_sources': changed_sources,
        'unchanged_sources': unchanged_sources,
        'failed_sources': failed_sources,
        'summary': {
            'changed_count': len(changed_sources),
            'unchanged_count': len(unchanged_sources),
            'change_rate': len(changed_sources) / len(source_results) if source_results else 0,
        },
    }

    # Save to data/interim/delta/
    delta_dir = output_dir.parent / 'interim' / 'delta'
    delta_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = delta_dir / 'changed_sources.json'
    manifest_path.write_text(json.dumps(change_manifest, indent=2), encoding='utf-8')

    return change_manifest


async def main():
    """Download all llms.txt and llms-full.txt files."""
    # Parse CLI arguments
    parser = argparse.ArgumentParser(
        description='Download llms.txt and llms-full.txt files with change detection'
    )
    parser.add_argument(
        '--check-only',
        action='store_true',
        help='Check for changes but do not download (HTTP HEAD requests only)'
    )
    parser.add_argument(
        '--changed-only',
        action='store_true',
        help='Only download sources that have changed'
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help='Force download all sources, ignore change detection'
    )
    args = parser.parse_args()

    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    mode_desc = 'checking' if args.check_only else 'downloading'
    if args.force:
        mode_desc = 'force downloading'
    elif args.changed_only:
        mode_desc = 'downloading changed sources'

    print(f'{mode_desc.capitalize()} from {len(SOURCES)} sources to {OUTPUT_DIR}\n')

    start_time = datetime.now(timezone.utc)

    # Determine check_changes flag
    check_changes = args.changed_only or args.check_only

    async with httpx.AsyncClient(timeout=60.0) as client:
        # Download all sources concurrently
        tasks = [
            download_source(client, name, urls, check_changes, args.force)
            for name, urls in SOURCES.items()
        ]
        results = await asyncio.gather(*tasks)

    # Build results dict
    source_results = dict(zip(SOURCES.keys(), results))

    # Report results
    total_llms = 0
    total_llms_full = 0
    failed_llms = 0
    failed_llms_full = 0
    skipped_llms = 0
    skipped_llms_full = 0

    for name, result in sorted(source_results.items()):
        llms = result['llms.txt']
        llms_full = result['llms-full.txt']

        # Status symbols
        llms_status = '✓' if llms['status'] == 'success' else ('○' if llms['status'] == 'skipped' else '✗')
        llms_full_status = '✓' if llms_full['status'] == 'success' else ('○' if llms_full['status'] == 'skipped' else '✗')

        # Size or status message
        if llms['status'] == 'success':
            llms_size = f"{llms['size_bytes'] / 1024:.1f} KB"
        elif llms['status'] == 'skipped':
            llms_size = "skipped (unchanged)"
        else:
            llms_size = llms.get('error', 'failed')

        if llms_full['status'] == 'success':
            llms_full_size = f"{llms_full['size_bytes'] / 1024:.1f} KB"
        elif llms_full['status'] == 'skipped':
            llms_full_size = "skipped (unchanged)"
        else:
            llms_full_size = llms_full.get('error', 'failed')

        print(f'  {name}:')
        print(f'    {llms_status} llms.txt: {llms_size}')
        print(f'    {llms_full_status} llms-full.txt: {llms_full_size}')

        # Count statuses
        if llms['status'] == 'success':
            total_llms += 1
        elif llms['status'] == 'skipped':
            skipped_llms += 1
        else:
            failed_llms += 1

        if llms_full['status'] == 'success':
            total_llms_full += 1
        elif llms_full['status'] == 'skipped':
            skipped_llms_full += 1
        else:
            failed_llms_full += 1

    end_time = datetime.now(timezone.utc)

    # Every invocation publishes its own usable and failed source results.
    change_manifest = generate_change_manifest(source_results, OUTPUT_DIR)
    change_manifest_path = OUTPUT_DIR.parent / 'interim' / 'delta' / 'changed_sources.json'

    # Generate main manifest with version tracking
    manifest = {
        'version': '2.0',
        'created_at': end_time.isoformat(),
        'duration_seconds': (end_time - start_time).total_seconds(),
        'mode': 'check_only' if args.check_only else ('changed_only' if args.changed_only else ('force' if args.force else 'full')),
        'sources': source_results,
        'summary': {
            'total_sources': len(SOURCES),
            'llms_txt': {
                'success': total_llms,
                'skipped': skipped_llms,
                'failed': failed_llms
            },
            'llms_full_txt': {
                'success': total_llms_full,
                'skipped': skipped_llms_full,
                'failed': failed_llms_full
            },
        },
    }

    manifest_path = OUTPUT_DIR / 'manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')

    # Summary output
    print(f'\n  Summary:')
    print(f'    llms.txt: {total_llms} downloaded, {skipped_llms} skipped, {failed_llms} failed')
    print(f'    llms-full.txt: {total_llms_full} downloaded, {skipped_llms_full} skipped, {failed_llms_full} failed')
    print(f'    Duration: {manifest["duration_seconds"]:.1f}s')
    print(f'    Manifest: {manifest_path}')

    if change_manifest:
        print(f'    Change manifest: {change_manifest_path}')
        print(f'    Changed: {change_manifest["summary"]["changed_count"]}/{change_manifest["total_sources"]} sources')

    return 0 if (failed_llms == 0 and failed_llms_full == 0) else 1


if __name__ == '__main__':
    exit(asyncio.run(main()))
