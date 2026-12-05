"""
Process documentation sources skill.

Unified splitting logic handling three patterns:
1. with_url: # Title + Source: URL
2. header_only: # Title (with code block neutralization)
3. multi_level: # and ## headers (with hierarchy tracking)
"""

import re
import time
from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from models import DocumentSource, DocumentPage, ProcessingResult, ProcessingManifest


# Regex patterns (from existing split_llms_pages.py)
PAGE_PATTERN_WITH_URL = re.compile(r'^# (.+)$\nSource: (https?://[^\n]+)', re.MULTILINE)
PAGE_PATTERN_WITH_URL_ALT = re.compile(r'^# (.+)$\n\nURL: (https?://[^\n]+)', re.MULTILINE)
PAGE_PATTERN_HEADER_ONLY = re.compile(r'^# (.+)$', re.MULTILINE)
PAGE_PATTERN_MULTI_LEVEL = re.compile(r'^(#{1,2})\s+(.+)$', re.MULTILINE)


def neutralize_code_block_headers(content: str) -> str:
    """Convert # headers inside code blocks to ### to avoid false positive matches.

    This preserves the code block content while preventing ^# from matching
    Python comments or markdown headers inside code examples.
    """

    def replace_headers_in_block(match: re.Match) -> str:
        """Replace ^# with ^### inside a code block."""
        block = match.group(0)
        # Replace lines starting with "# " (Python comments) with "### "
        return re.sub(r'^# ', '### ', block, flags=re.MULTILINE)

    return re.sub(r'```[\s\S]*?```', replace_headers_in_block, content)


def split_with_url_pattern(content: str, source_name: str) -> list[DocumentPage]:
    """Split content using # Title + Source: URL pattern (tries multiple formats).

    Supports two formats:
    1. Original: # Title\\nSource: URL
    2. Anthropic new: # Title\\n\\nURL: URL

    Args:
        content: Full text content of llms-full.txt
        source_name: Name of the source

    Returns:
        List of DocumentPage objects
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

        title = match.group(1).strip()
        source_url = match.group(2).strip()

        # Generate doc_id
        safe_title = re.sub(r'[^\w\s-]', '', title)[:50].strip()
        safe_title = re.sub(r'\s+', '_', safe_title)
        doc_id = f'{source_name}_{i:04d}_{safe_title}'

        pages.append(DocumentPage(
            doc_id=doc_id,
            title=title,
            content=page_content,
            source_name=source_name,
            source_url=source_url,
            content_length=len(page_content)
        ))

    return pages


def split_with_header_pattern(content: str, source_name: str) -> list[DocumentPage]:
    """Split content using ^# Title pattern, filtering out code block headers.

    Strategy: Remove code blocks (preserving line count), find headers in cleaned
    content, then use those same positions in the original content since line
    counts are preserved.

    Args:
        content: Full text content of llms-full.txt
        source_name: Name of the source

    Returns:
        List of DocumentPage objects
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

        title = match.group(1).strip()

        # Generate doc_id
        safe_title = re.sub(r'[^\w\s-]', '', title)[:50].strip()
        safe_title = re.sub(r'\s+', '_', safe_title)
        doc_id = f'{source_name}_{i:04d}_{safe_title}'

        pages.append(DocumentPage(
            doc_id=doc_id,
            title=title,
            content=page_content,
            source_name=source_name,
            source_url=None,  # No source URL in this format
            content_length=len(page_content)
        ))

    return pages


def split_with_multi_level_pattern(content: str, source_name: str, levels: tuple = (1, 2)) -> list[DocumentPage]:
    """Split content using multiple header levels (# and ##), filtering out code blocks.

    Tracks parent-child hierarchy for multi-level documents.

    Args:
        content: Full text content of llms-full.txt
        source_name: Name of the source
        levels: Tuple of header levels to split on (default: (1, 2) for # and ##)

    Returns:
        List of DocumentPage objects with hierarchy metadata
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

        # Generate doc_id
        safe_title = re.sub(r'[^\w\s-]', '', title)[:50].strip()
        safe_title = re.sub(r'\s+', '_', safe_title)
        doc_id = f'{source_name}_{i:04d}_{safe_title}'

        pages.append(DocumentPage(
            doc_id=doc_id,
            title=title,
            content=page_content,
            source_name=source_name,
            source_url=None,  # No source URL in this format
            content_length=len(page_content),
            header_level=header_level,
            section_path=section_path,
            parent_title=parent_title,
            parent_index=parent_index
        ))

    return pages


def split_source(
    file_path: Path,
    source_name: str,
    pattern_type: str
) -> list[DocumentPage]:
    """Split a source file into pages based on pattern type"""
    content = file_path.read_text(encoding='utf-8', errors='ignore')
    pages = []

    if pattern_type == "with_url":
        pages = split_with_url_pattern(content, source_name)
    elif pattern_type == "header_only":
        pages = split_with_header_pattern(content, source_name)
    elif pattern_type == "multi_level":
        pages = split_with_multi_level_pattern(content, source_name)
    else:
        raise ValueError(f"Unknown pattern_type: {pattern_type}")

    return pages


def process_docs_skill(
    raw_dir: Path,
    sources: list[DocumentSource]
) -> tuple[ProcessingManifest, list[DocumentPage]]:
    """Process all sources into pages"""
    start_time = time.time()
    all_pages = []
    results = []

    for source in sources:
        source_start = time.time()
        try:
            file_path = raw_dir / source.name / "llms-full.txt"
            if not file_path.exists():
                raise FileNotFoundError(f"Missing: {file_path}")

            pages = split_source(file_path, source.name, source.pattern_type)
            all_pages.extend(pages)

            results.append(ProcessingResult(
                source=source.name,
                status="success",
                pages_count=len(pages),
                duration_seconds=time.time() - source_start
            ))
        except Exception as e:
            results.append(ProcessingResult(
                source=source.name,
                status="failed",
                error=str(e),
                duration_seconds=time.time() - source_start
            ))

    manifest = ProcessingManifest(
        total_sources=len(sources),
        total_pages=len(all_pages),
        total_duration_seconds=time.time() - start_time,
        sources=results
    )

    return manifest, all_pages
