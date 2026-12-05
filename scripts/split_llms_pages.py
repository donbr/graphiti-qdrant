#!/usr/bin/env python3
"""
Split llms-full.txt files into individual pages/documents.

Usage:
    uv run scripts-temp/split_llms_pages.py

Three splitting strategies:
1. Source URL pattern: ^# .*$\nSource: (for LangChain, Anthropic, etc.)
2. Header-only pattern: ^# (for PydanticAI, Zep - filters out code block false positives)
3. Multi-level pattern: ^#{1,2} (for Temporal - splits on # and ## headers)

Outputs to data/interim/pages/{source}/ directory.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

# Directories
RAW_DIR = Path(__file__).parent.parent / 'data' / 'raw'
OUTPUT_DIR = Path(__file__).parent.parent / 'data' / 'interim' / 'pages'

# Sources with Source: URL pattern
SOURCES_WITH_URL = [
    'LangChain',
    'Anthropic',
    'Prefect',
    'FastMCP',
    'McpProtocol',
]

# Sources with header-only pattern (no Source: line)
SOURCES_HEADER_ONLY = [
    'PydanticAI',
    'Zep',
    'GoogleADK',
]

# Sources with multi-level header pattern (split on # and ##)
SOURCES_MULTI_LEVEL = [
    'Temporal',
]

# Regex patterns
# Pattern 1: # Title followed by Source: URL (original format)
PAGE_PATTERN_WITH_URL = re.compile(r'^# (.+)$\nSource: (https?://[^\n]+)', re.MULTILINE)

# Pattern 1b: # Title followed by blank line then URL: (Anthropic new format)
PAGE_PATTERN_WITH_URL_ALT = re.compile(r'^# (.+)$\n\nURL: (https?://[^\n]+)', re.MULTILINE)

# Pattern 2: # Title at start of line (outside code blocks)
PAGE_PATTERN_HEADER_ONLY = re.compile(r'^# (.+)$', re.MULTILINE)

# Pattern 3: # Title OR ## Title at start of line (outside code blocks)
PAGE_PATTERN_MULTI_LEVEL = re.compile(r'^(#{1,2})\s+(.+)$', re.MULTILINE)


def compute_page_hash(content: str) -> str:
    """Compute SHA-256 hash of page content.

    Args:
        content: Page content string

    Returns:
        SHA-256 hex digest
    """
    return hashlib.sha256(content.encode('utf-8')).hexdigest()


def detect_page_deltas(
    pages: list[dict],
    source_name: str,
    output_dir: Path
) -> dict:
    """Detect NEW, MODIFIED, DELETED, UNCHANGED pages.

    Compares current pages with previous .content-hashes.json to classify changes.

    Args:
        pages: List of current pages with content
        source_name: Name of the source
        output_dir: Directory containing .content-hashes.json

    Returns:
        Dict with {new: [...], modified: [...], deleted: [...], unchanged: [...]}
    """
    # Load previous hashes
    hash_file = output_dir / '.content-hashes.json'
    if hash_file.exists():
        previous_hashes = json.loads(hash_file.read_text(encoding='utf-8'))
    else:
        previous_hashes = {}

    # Classify pages
    new_pages = []
    modified_pages = []
    unchanged_pages = []
    current_hashes = {}

    for i, page in enumerate(pages):
        # Generate doc_id (matches format from process_source)
        safe_title = re.sub(r'[^\w\s-]', '', page['title'])[:50].strip()
        safe_title = re.sub(r'\s+', '_', safe_title)
        doc_id = f'{source_name}_{i:04d}_{safe_title}'

        # Compute current hash
        content_hash = compute_page_hash(page['content'])
        current_hashes[doc_id] = content_hash

        # Compare with previous hash
        if doc_id not in previous_hashes:
            # New page
            new_pages.append({
                'doc_id': doc_id,
                'index': i,
                'title': page['title'],
                'content_hash': content_hash,
                'content_length': page['content_length'],
            })
        elif previous_hashes[doc_id] != content_hash:
            # Modified page
            modified_pages.append({
                'doc_id': doc_id,
                'index': i,
                'title': page['title'],
                'old_hash': previous_hashes[doc_id],
                'new_hash': content_hash,
                'content_length': page['content_length'],
            })
        else:
            # Unchanged page
            unchanged_pages.append({
                'doc_id': doc_id,
                'index': i,
                'title': page['title'],
                'content_hash': content_hash,
            })

    # Detect deleted pages (in previous but not in current)
    deleted_pages = []
    for doc_id, old_hash in previous_hashes.items():
        if doc_id not in current_hashes:
            deleted_pages.append({
                'doc_id': doc_id,
                'old_hash': old_hash,
            })

    return {
        'new': new_pages,
        'modified': modified_pages,
        'deleted': deleted_pages,
        'unchanged': unchanged_pages,
        'current_hashes': current_hashes,
    }


def neutralize_code_block_headers(content: str) -> str:
    """Convert # headers inside code blocks to ### to avoid false positive matches.

    This preserves the code block content while preventing ^# from matching
    Python comments or markdown headers inside code examples.
    """

    def replace_headers_in_block(match: re.Match) -> str:
        """Replace ^# with ^### inside a code block."""
        block = match.group(0)
        # Replace lines starting with "# " (Python comments) with "### "
        # This changes character count, so we can't use position-based extraction
        return re.sub(r'^# ', '### ', block, flags=re.MULTILINE)

    return re.sub(r'```[\s\S]*?```', replace_headers_in_block, content)


def split_with_url_pattern(content: str) -> list[dict]:
    """Split content using # Title + Source: URL pattern (tries multiple formats).

    Supports two formats:
    1. Original: # Title\\nSource: URL
    2. Anthropic new: # Title\\n\\nURL: URL

    Args:
        content: Full text content of llms-full.txt

    Returns:
        List of page dicts with title, source_url, and content
    """
    pages = []

    # Try original pattern first
    matches = list(PAGE_PATTERN_WITH_URL.finditer(content))

    # If no matches, try alternate pattern (Anthropic format)
    if not matches:
        matches = list(PAGE_PATTERN_WITH_URL_ALT.finditer(content))

    for i, match in enumerate(matches):
        content_start = match.end()
        content_end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
        page_content = content[content_start:content_end].strip()

        pages.append({
            'title': match.group(1).strip(),
            'source_url': match.group(2).strip(),
            'content': page_content,
            'content_length': len(page_content),
        })

    return pages


def split_with_header_pattern(content: str) -> list[dict]:
    """Split content using ^# Title pattern, filtering out code block headers.

    Strategy: Remove code blocks (preserving line count), find headers in cleaned
    content, then use those same positions in the original content since line
    counts are preserved.

    Args:
        content: Full text content of llms-full.txt

    Returns:
        List of page dicts with title, source_url (None), and content
    """
    # Neutralize headers inside code blocks to avoid false matches
    content_neutralized = neutralize_code_block_headers(content)

    pages = []
    matches = list(PAGE_PATTERN_HEADER_ONLY.finditer(content_neutralized))

    for i, match in enumerate(matches):
        # Extract from neutralized content (code blocks have ### instead of #)
        content_start = match.end()
        content_end = matches[i + 1].start() if i + 1 < len(matches) else len(content_neutralized)

        # Extract from neutralized content - code blocks will show ### for comments
        page_content = content_neutralized[content_start:content_end].strip()

        pages.append({
            'title': match.group(1).strip(),
            'source_url': None,  # No source URL in this format
            'content': page_content,
            'content_length': len(page_content),
        })

    return pages


def split_with_multi_level_pattern(content: str, levels: tuple = (1, 2)) -> list[dict]:
    """Split content using multiple header levels (# and ##), filtering out code blocks.

    Tracks parent-child hierarchy for multi-level documents.

    Args:
        content: Full text content of llms-full.txt
        levels: Tuple of header levels to split on (default: (1, 2) for # and ##)

    Returns:
        List of page dicts with title, header_level, section_path, parent_title,
        parent_index, source_url (None), and content
    """
    # Neutralize headers inside code blocks to avoid false matches
    content_neutralized = neutralize_code_block_headers(content)

    pages = []
    matches = list(PAGE_PATTERN_MULTI_LEVEL.finditer(content_neutralized))

    # Filter matches to only include specified levels
    level_matches = []
    for match in matches:
        header_marker = match.group(1)  # The # or ## part
        header_level = len(header_marker)
        if header_level in levels:
            level_matches.append((match, header_level))

    # Track current level 1 parent for hierarchy
    current_parent_title = None
    current_parent_index = None

    for i, (match, header_level) in enumerate(level_matches):
        title = match.group(2).strip()  # The title text

        # Extract content from neutralized version
        content_start = match.end()
        content_end = level_matches[i + 1][0].start() if i + 1 < len(level_matches) else len(content_neutralized)
        page_content = content_neutralized[content_start:content_end].strip()

        # Build hierarchy metadata
        if header_level == 1:
            # Level 1 headers are top-level sections (no parent)
            parent_title = None
            parent_index = None
            section_path = title

            # Update current parent for subsequent level 2 headers
            current_parent_title = title
            current_parent_index = i
        else:
            # Level 2+ headers are children of most recent level 1
            parent_title = current_parent_title
            parent_index = current_parent_index

            if parent_title:
                section_path = f"{parent_title} > {title}"
            else:
                # Edge case: level 2 header before any level 1 header
                section_path = title

        pages.append({
            'title': title,
            'header_level': header_level,
            'section_path': section_path,
            'parent_title': parent_title,
            'parent_index': parent_index,
            'source_url': None,  # No source URL in this format
            'content': page_content,
            'content_length': len(page_content),
        })

    return pages


def process_source(
    source_name: str,
    use_header_only: bool = False,
    use_multi_level: bool = False,
    with_deltas: bool = False,
    save_unchanged: bool = True,
    full: bool = False
) -> dict:
    """Process a single source's llms-full.txt file.

    Args:
        source_name: Name of the source (directory name)
        use_header_only: If True, use header-only pattern instead of URL pattern
        use_multi_level: If True, use multi-level header pattern (# and ##)
        with_deltas: If True, detect and classify page changes
        save_unchanged: If True, save JSON for all pages; if False, only save changed pages

    Returns:
        Dict with processing results and delta statistics
    """
    input_path = RAW_DIR / source_name / 'llms-full.txt'
    output_dir = OUTPUT_DIR / source_name

    if not input_path.exists():
        return {
            'status': 'skipped',
            'error': f'File not found: {input_path}',
            'page_count': 0,
        }

    # Read content
    content = input_path.read_text(encoding='utf-8')

    # Split into pages using appropriate pattern
    if use_multi_level:
        pages = split_with_multi_level_pattern(content)
        pattern_type = 'multi_level'
    elif use_header_only:
        pages = split_with_header_pattern(content)
        pattern_type = 'header_only'
    else:
        pages = split_with_url_pattern(content)
        pattern_type = 'with_url'

    if not pages:
        return {
            'status': 'failed',
            'error': 'No pages found - check regex pattern',
            'page_count': 0,
        }

    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)

    # Detect deltas if requested
    deltas = None
    if with_deltas:
        deltas = detect_page_deltas(pages, source_name, output_dir)
        if full:
            deltas['modified'].extend(deltas['unchanged'])
            deltas['unchanged'] = []

        # Save current hashes for next run
        hash_file = output_dir / '.content-hashes.json'
        hash_file.write_text(
            json.dumps(deltas['current_hashes'], indent=2),
            encoding='utf-8'
        )

    # Determine which pages to save
    if with_deltas and not save_unchanged:
        # Only save new and modified pages
        pages_to_save = set()
        for page_info in deltas['new'] + deltas['modified']:
            pages_to_save.add(page_info['index'])

        # Also delete files for deleted pages
        for deleted_info in deltas['deleted']:
            # Find and delete the old JSON file
            pattern = f"*{deleted_info['doc_id'].split('_', 2)[2]}.json"
            for old_file in output_dir.glob(pattern):
                old_file.unlink()
    else:
        # Save all pages
        pages_to_save = set(range(len(pages)))

    # Write individual page files as JSON
    for i, page in enumerate(pages):
        if i not in pages_to_save:
            continue

        # Create safe filename from title
        safe_title = re.sub(r'[^\w\s-]', '', page['title'])[:50].strip()
        safe_title = re.sub(r'\s+', '_', safe_title)
        filename = f'{i:04d}_{safe_title}.json'

        page_path = output_dir / filename
        page_path.write_text(json.dumps(page, indent=2, ensure_ascii=False), encoding='utf-8')

    # Write summary manifest
    manifest = {
        'source': source_name,
        'input_file': str(input_path),
        'pattern_type': pattern_type,
        'page_count': len(pages),
        'total_content_chars': sum(p['content_length'] for p in pages),
        'avg_page_size': sum(p['content_length'] for p in pages) / len(pages),
        'pages': [
            {
                'index': i,
                'title': p['title'],
                'header_level': p.get('header_level'),  # Include if present
                'section_path': p.get('section_path'),  # Include if present
                'parent_title': p.get('parent_title'),  # Include if present
                'parent_index': p.get('parent_index'),  # Include if present
                'source_url': p['source_url'],
                'content_length': p['content_length'],
            }
            for i, p in enumerate(pages)
        ],
    }

    manifest_path = output_dir / 'manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')

    result = {
        'status': 'success',
        'page_count': len(pages),
        'avg_size_chars': manifest['avg_page_size'],
        'output_dir': str(output_dir),
    }

    # Add delta statistics if available
    if deltas:
        result['delta_details'] = deltas
        result['deltas'] = {
            'new': len(deltas['new']),
            'modified': len(deltas['modified']),
            'deleted': len(deltas['deleted']),
            'unchanged': len(deltas['unchanged']),
            'total': len(pages),
        }

    return result


def generate_delta_manifest(all_deltas: dict, output_dir: Path, embedding_cost_per_page: float = 0.00002) -> dict:
    """Generate delta manifest aggregating changes across all sources.

    Args:
        all_deltas: Dict of source_name -> delta results
        output_dir: Base output directory (data/interim/pages)
        embedding_cost_per_page: Cost per page for embedding generation (default: $0.00002 for text-embedding-3-small)

    Returns:
        Dict with summary statistics, page details, and cost analysis
    """
    # Aggregate statistics
    total_new = 0
    total_modified = 0
    total_deleted = 0
    total_unchanged = 0
    total_pages = 0

    detailed_pages = {
        'new': [],
        'modified': [],
        'deleted': [],
    }

    for source_name, deltas in all_deltas.items():
        if not deltas:
            continue

        total_new += len(deltas['new'])
        total_modified += len(deltas['modified'])
        total_deleted += len(deltas['deleted'])
        total_unchanged += len(deltas['unchanged'])
        total_pages += len(deltas['new']) + len(deltas['modified']) + len(deltas['unchanged'])

        # Add source name to page details
        for page in deltas['new']:
            detailed_pages['new'].append({**page, 'source': source_name})
        for page in deltas['modified']:
            detailed_pages['modified'].append({**page, 'source': source_name})
        for page in deltas['deleted']:
            detailed_pages['deleted'].append({**page, 'source': source_name})

    # Calculate embeddings saved and cost analysis
    embeddings_needed = total_new + total_modified
    embeddings_saved = total_unchanged

    cost_incremental = embeddings_needed * embedding_cost_per_page
    cost_full = total_pages * embedding_cost_per_page
    cost_savings = cost_full - cost_incremental

    delta_manifest = {
        'generated_at': json.dumps(None),  # Will be replaced
        'summary': {
            'total_pages': total_pages,
            'new': total_new,
            'modified': total_modified,
            'deleted': total_deleted,
            'unchanged': total_unchanged,
            'embeddings_needed': embeddings_needed,
            'embeddings_saved': embeddings_saved,
        },
        'cost_analysis': {
            'incremental_cost_usd': round(cost_incremental, 6),
            'full_cost_usd': round(cost_full, 6),
            'savings_usd': round(cost_savings, 6),
            'savings_percent': round((cost_savings / cost_full * 100) if cost_full > 0 else 0, 2),
        },
        'pages': detailed_pages,
    }

    # Fix generated_at timestamp
    from datetime import datetime, timezone
    delta_manifest['generated_at'] = datetime.now(timezone.utc).isoformat()

    # Save to data/interim/delta/
    delta_dir = output_dir.parent / 'delta'
    delta_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = delta_dir / 'delta_pages.json'
    manifest_path.write_text(json.dumps(delta_manifest, indent=2, ensure_ascii=False), encoding='utf-8')

    return delta_manifest


def main():
    """Process all sources and split into pages."""
    # Parse CLI arguments
    parser = argparse.ArgumentParser(
        description='Split llms-full.txt files into individual pages with delta detection'
    )
    parser.add_argument(
        '--changed-only',
        action='store_true',
        help='Only process sources marked as changed in changed_sources.json'
    )
    parser.add_argument(
        '--with-deltas',
        action='store_true',
        help='Enable delta detection to classify NEW, MODIFIED, DELETED, UNCHANGED pages'
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help='Force processing all sources, ignore change detection'
    )
    parser.add_argument("--sources", nargs="+", help="Explicit usable sources from this run")
    args = parser.parse_args()

    # Load changed sources if --changed-only mode
    sources_to_process = None
    if args.changed_only and not args.force:
        change_manifest_path = RAW_DIR.parent / 'interim' / 'delta' / 'changed_sources.json'
        if change_manifest_path.exists():
            change_manifest = json.loads(change_manifest_path.read_text(encoding='utf-8'))
            sources_to_process = {s['source'] for s in change_manifest['changed_sources'] if s.get('source')}
            print(f'Processing {len(sources_to_process)} changed sources from {change_manifest_path}')
        else:
            raise ValueError(f'Missing change manifest: {change_manifest_path}')

    if args.sources:
        sources_to_process = set(args.sources)

    mode_desc = 'delta detection' if args.with_deltas else 'full'
    if args.changed_only and sources_to_process:
        mode_desc = f'{mode_desc} (changed sources only)'

    print(f'Splitting llms-full.txt files into pages ({mode_desc})')
    print(f'Raw directory: {RAW_DIR}')
    print(f'Output directory: {OUTPUT_DIR}')
    print()

    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results = {}
    total_pages = 0
    all_deltas = {}

    # Process sources with URL pattern
    print('=== Sources with Source: URL pattern ===')
    for source in SOURCES_WITH_URL:
        # Skip if filtering by changed sources
        if sources_to_process is not None and source not in sources_to_process:
            print(f'Skipping {source} (unchanged)')
            continue

        print(f'Processing {source}...', end=' ')
        result = process_source(
            source,
            use_header_only=False,
            with_deltas=args.with_deltas,
            save_unchanged=True,
            full=args.force
        )
        results[source] = result

        if result['status'] == 'success':
            if 'deltas' in result:
                delta_info = result['deltas']
                print(f'✓ {result["page_count"]} pages '
                      f'(+{delta_info["new"]} new, ~{delta_info["modified"]} mod, '
                      f'-{delta_info["deleted"]} del, ○{delta_info["unchanged"]} same)')
                all_deltas[source] = result['delta_details']
            else:
                print(f'✓ {result["page_count"]} pages ({result["avg_size_chars"]:.0f} chars avg)')
            total_pages += result['page_count']
        else:
            print(f'✗ {result.get("error", "unknown error")}')

    # Process sources with header-only pattern
    print()
    print('=== Sources with header-only pattern ===')
    for source in SOURCES_HEADER_ONLY:
        # Skip if filtering by changed sources
        if sources_to_process is not None and source not in sources_to_process:
            print(f'Skipping {source} (unchanged)')
            continue

        print(f'Processing {source}...', end=' ')
        result = process_source(
            source,
            use_header_only=True,
            with_deltas=args.with_deltas,
            save_unchanged=True,
            full=args.force
        )
        results[source] = result

        if result['status'] == 'success':
            if 'deltas' in result:
                delta_info = result['deltas']
                print(f'✓ {result["page_count"]} pages '
                      f'(+{delta_info["new"]} new, ~{delta_info["modified"]} mod, '
                      f'-{delta_info["deleted"]} del, ○{delta_info["unchanged"]} same)')
                all_deltas[source] = result['delta_details']
            else:
                print(f'✓ {result["page_count"]} pages ({result["avg_size_chars"]:.0f} chars avg)')
            total_pages += result['page_count']
        else:
            print(f'✗ {result.get("error", "unknown error")}')

    # Process sources with multi-level header pattern
    print()
    print('=== Sources with multi-level header pattern (# and ##) ===')
    for source in SOURCES_MULTI_LEVEL:
        # Skip if filtering by changed sources
        if sources_to_process is not None and source not in sources_to_process:
            print(f'Skipping {source} (unchanged)')
            continue

        print(f'Processing {source}...', end=' ')
        result = process_source(
            source,
            use_multi_level=True,
            with_deltas=args.with_deltas,
            save_unchanged=True,
            full=args.force
        )
        results[source] = result

        if result['status'] == 'success':
            if 'deltas' in result:
                delta_info = result['deltas']
                print(f'✓ {result["page_count"]} pages '
                      f'(+{delta_info["new"]} new, ~{delta_info["modified"]} mod, '
                      f'-{delta_info["deleted"]} del, ○{delta_info["unchanged"]} same)')
                all_deltas[source] = result['delta_details']
            else:
                print(f'✓ {result["page_count"]} pages ({result["avg_size_chars"]:.0f} chars avg)')
            total_pages += result['page_count']
        else:
            print(f'✗ {result.get("error", "unknown error")}')

    # Generate delta manifest if deltas were collected
    delta_manifest = None
    delta_manifest_path = None
    if args.with_deltas:
        delta_manifest = generate_delta_manifest(all_deltas, OUTPUT_DIR)
        delta_manifest['failed_sources'] = {
            name: result for name, result in results.items() if result['status'] != 'success'
        }
        delta_manifest_path = OUTPUT_DIR.parent / 'delta' / 'delta_pages.json'
        delta_manifest_path.write_text(json.dumps(delta_manifest, indent=2), encoding='utf-8')

    # Write overall manifest
    all_sources = SOURCES_WITH_URL + SOURCES_HEADER_ONLY + SOURCES_MULTI_LEVEL
    overall_manifest = {
        'sources_processed': len([r for r in results.values() if r['status'] == 'success']),
        'total_pages': total_pages,
        'results': results,
    }

    overall_manifest_path = OUTPUT_DIR / 'manifest.json'
    overall_manifest_path.write_text(
        json.dumps(overall_manifest, indent=2, ensure_ascii=False), encoding='utf-8'
    )

    # Summary output
    print()
    print(f'Summary: {total_pages} total pages from {len(all_sources)} sources')
    print(f'Manifest: {overall_manifest_path}')

    if delta_manifest:
        print(f'\nDelta Summary:')
        print(f'  New pages: {delta_manifest["summary"]["new"]}')
        print(f'  Modified pages: {delta_manifest["summary"]["modified"]}')
        print(f'  Deleted pages: {delta_manifest["summary"]["deleted"]}')
        print(f'  Unchanged pages: {delta_manifest["summary"]["unchanged"]}')
        print(f'  Embeddings needed: {delta_manifest["summary"]["embeddings_needed"]}')
        print(f'  Embeddings saved: {delta_manifest["summary"]["embeddings_saved"]}')
        print(f'\nCost Analysis:')
        print(f'  Incremental cost: ${delta_manifest["cost_analysis"]["incremental_cost_usd"]:.6f}')
        print(f'  Full pipeline cost: ${delta_manifest["cost_analysis"]["full_cost_usd"]:.6f}')
        print(f'  Savings: ${delta_manifest["cost_analysis"]["savings_usd"]:.6f} ({delta_manifest["cost_analysis"]["savings_percent"]:.1f}%)')
        print(f'\nDelta manifest: {delta_manifest_path}')


    return 0 if any(r['status'] == 'success' for r in results.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
