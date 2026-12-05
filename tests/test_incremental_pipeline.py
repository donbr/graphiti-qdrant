#!/usr/bin/env python3
"""
Unit tests for incremental pipeline components.

Tests HTTP header detection, content hashing, page delta detection,
UUID5 point ID generation, and integration workflows.
"""

import hashlib
import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import pytest
import httpx

# Import functions from scripts
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / 'scripts'))

from download_llms_raw import (
    check_http_headers,
    compute_content_hash,
    download_file,
    generate_change_manifest,
)
from split_llms_pages import (
    compute_page_hash,
    detect_page_deltas,
    split_with_url_pattern,
    split_with_header_pattern,
)


# ==================== Fixtures ====================

@pytest.fixture
def temp_data_dir(tmp_path):
    """Create temporary data directory structure."""
    # Create subdirectories
    raw_dir = tmp_path / 'data' / 'raw' / 'TestSource'
    pages_dir = tmp_path / 'data' / 'interim' / 'pages' / 'TestSource'
    delta_dir = tmp_path / 'data' / 'interim' / 'delta'

    raw_dir.mkdir(parents=True, exist_ok=True)
    pages_dir.mkdir(parents=True, exist_ok=True)
    delta_dir.mkdir(parents=True, exist_ok=True)

    return {
        'raw': raw_dir,
        'pages': pages_dir,
        'delta': delta_dir,
        'root': tmp_path,
    }


@pytest.fixture
def mock_http_responses():
    """Mock httpx responses with ETags and headers."""
    return {
        'etag_changed': Mock(
            headers={
                'ETag': 'W/"new-etag-123"',
                'Last-Modified': 'Mon, 12 Feb 2026 10:00:00 GMT',
                'Content-Length': '12345',
            },
            status_code=200,
        ),
        'etag_unchanged': Mock(
            headers={
                'ETag': 'W/"old-etag-123"',
                'Last-Modified': 'Mon, 12 Feb 2026 09:00:00 GMT',
                'Content-Length': '12345',
            },
            status_code=200,
        ),
    }


@pytest.fixture
def sample_pages():
    """Sample page data for testing."""
    return [
        {
            'title': 'Introduction',
            'source_url': 'https://example.com/intro',
            'content': 'This is the introduction page content.',
            'content_length': 38,
        },
        {
            'title': 'Getting Started',
            'source_url': 'https://example.com/getting-started',
            'content': 'This is the getting started guide.',
            'content_length': 34,
        },
        {
            'title': 'API Reference',
            'source_url': 'https://example.com/api',
            'content': 'Complete API documentation here.',
            'content_length': 32,
        },
    ]


# ==================== HTTP Header Detection Tests ====================

@pytest.mark.asyncio
async def test_http_header_detection_changed(mock_http_responses, temp_data_dir):
    """Test ETag/Last-Modified change detection - changed case."""
    source_dir = temp_data_dir['raw']

    # Save old ETag
    (source_dir / '.etag').write_text('W/"old-etag-123"', encoding='utf-8')
    (source_dir / '.last-modified').write_text('Mon, 12 Feb 2026 09:00:00 GMT', encoding='utf-8')

    # Mock client
    client = AsyncMock(spec=httpx.AsyncClient)
    client.head = AsyncMock(return_value=mock_http_responses['etag_changed'])

    # Check headers
    result = await check_http_headers(client, 'https://example.com/test.txt', source_dir)

    # Assertions
    assert result['changed'] is True
    assert result['etag']['old'] == 'W/"old-etag-123"'
    assert result['etag']['new'] == 'W/"new-etag-123"'
    assert result['last_modified']['old'] == 'Mon, 12 Feb 2026 09:00:00 GMT'
    assert result['last_modified']['new'] == 'Mon, 12 Feb 2026 10:00:00 GMT'


@pytest.mark.asyncio
async def test_http_header_detection_unchanged(mock_http_responses, temp_data_dir):
    """Test ETag/Last-Modified change detection - unchanged case."""
    source_dir = temp_data_dir['raw']

    # Save matching ETag
    (source_dir / '.etag').write_text('W/"old-etag-123"', encoding='utf-8')
    (source_dir / '.last-modified').write_text('Mon, 12 Feb 2026 09:00:00 GMT', encoding='utf-8')

    # Mock client
    client = AsyncMock(spec=httpx.AsyncClient)
    client.head = AsyncMock(return_value=mock_http_responses['etag_unchanged'])

    # Check headers
    result = await check_http_headers(client, 'https://example.com/test.txt', source_dir)

    # Assertions
    assert result['changed'] is False
    assert result['etag']['old'] == 'W/"old-etag-123"'
    assert result['etag']['new'] == 'W/"old-etag-123"'


@pytest.mark.asyncio
async def test_http_header_detection_first_run(mock_http_responses, temp_data_dir):
    """Test header detection on first run (no previous headers)."""
    source_dir = temp_data_dir['raw']

    # No previous headers saved

    # Mock client
    client = AsyncMock(spec=httpx.AsyncClient)
    client.head = AsyncMock(return_value=mock_http_responses['etag_changed'])

    # Check headers
    result = await check_http_headers(client, 'https://example.com/test.txt', source_dir)

    # Assertions
    assert result['changed'] is True  # First run should be treated as changed
    assert result['etag']['old'] is None
    assert result['etag']['new'] == 'W/"new-etag-123"'


# ==================== Content Hash Tests ====================

def test_content_hash_computation(temp_data_dir):
    """Test SHA-256 content hashing."""
    test_file = temp_data_dir['raw'] / 'test.txt'
    test_content = 'Hello, world! This is test content.'

    # Write test file
    test_file.write_text(test_content, encoding='utf-8')

    # Compute hash
    hash1 = compute_content_hash(test_file)

    # Verify hash
    expected_hash = hashlib.sha256(test_content.encode('utf-8')).hexdigest()
    assert hash1 == expected_hash

    # Compute again - should be deterministic
    hash2 = compute_content_hash(test_file)
    assert hash1 == hash2


def test_content_hash_changes_with_content(temp_data_dir):
    """Test that hash changes when content changes."""
    test_file = temp_data_dir['raw'] / 'test.txt'

    # Original content
    test_file.write_text('Original content', encoding='utf-8')
    hash1 = compute_content_hash(test_file)

    # Modified content
    test_file.write_text('Modified content', encoding='utf-8')
    hash2 = compute_content_hash(test_file)

    # Hashes should differ
    assert hash1 != hash2


# ==================== Page Delta Detection Tests ====================

def test_page_delta_detection_new_page(sample_pages, temp_data_dir):
    """Test detection of NEW pages."""
    pages_dir = temp_data_dir['pages']

    # No previous .content-hashes.json (first run)
    deltas = detect_page_deltas(sample_pages, 'TestSource', pages_dir)

    # All pages should be NEW
    assert len(deltas['new']) == 3
    assert len(deltas['modified']) == 0
    assert len(deltas['deleted']) == 0
    assert len(deltas['unchanged']) == 0

    # Verify new page details
    assert deltas['new'][0]['title'] == 'Introduction'
    assert deltas['new'][1]['title'] == 'Getting Started'


def test_page_delta_detection_modified_page(sample_pages, temp_data_dir):
    """Test detection of MODIFIED pages."""
    pages_dir = temp_data_dir['pages']

    # Create previous hashes with one modified page
    previous_hashes = {
        'TestSource_0000_Introduction': compute_page_hash('This is the introduction page content.'),
        'TestSource_0001_Getting_Started': compute_page_hash('OLD CONTENT - different from current'),
        'TestSource_0002_API_Reference': compute_page_hash('Complete API documentation here.'),
    }
    hash_file = pages_dir / '.content-hashes.json'
    hash_file.write_text(json.dumps(previous_hashes, indent=2), encoding='utf-8')

    # Detect deltas
    deltas = detect_page_deltas(sample_pages, 'TestSource', pages_dir)

    # One page should be MODIFIED, two UNCHANGED
    assert len(deltas['new']) == 0
    assert len(deltas['modified']) == 1
    assert len(deltas['deleted']) == 0
    assert len(deltas['unchanged']) == 2

    # Verify modified page
    modified = deltas['modified'][0]
    assert modified['title'] == 'Getting Started'
    assert modified['old_hash'] == compute_page_hash('OLD CONTENT - different from current')
    assert modified['new_hash'] == compute_page_hash('This is the getting started guide.')


def test_page_delta_detection_deleted_page(sample_pages, temp_data_dir):
    """Test detection of DELETED pages."""
    pages_dir = temp_data_dir['pages']

    # Create previous hashes with an extra page that no longer exists
    previous_hashes = {
        'TestSource_0000_Introduction': compute_page_hash('This is the introduction page content.'),
        'TestSource_0001_Getting_Started': compute_page_hash('This is the getting started guide.'),
        'TestSource_0002_API_Reference': compute_page_hash('Complete API documentation here.'),
        'TestSource_0003_Deleted_Page': compute_page_hash('This page no longer exists.'),
    }
    hash_file = pages_dir / '.content-hashes.json'
    hash_file.write_text(json.dumps(previous_hashes, indent=2), encoding='utf-8')

    # Detect deltas
    deltas = detect_page_deltas(sample_pages, 'TestSource', pages_dir)

    # One page should be DELETED, three UNCHANGED
    assert len(deltas['new']) == 0
    assert len(deltas['modified']) == 0
    assert len(deltas['deleted']) == 1
    assert len(deltas['unchanged']) == 3

    # Verify deleted page
    deleted = deltas['deleted'][0]
    assert deleted['doc_id'] == 'TestSource_0003_Deleted_Page'


def test_compute_page_hash(sample_pages):
    """Test page content hashing."""
    content = sample_pages[0]['content']

    # Hash same content twice
    hash1 = compute_page_hash(content)
    hash2 = compute_page_hash(content)

    # Should be identical (deterministic)
    assert hash1 == hash2

    # Modify content slightly
    modified_content = content + " Extra text."
    hash3 = compute_page_hash(modified_content)

    # Should be different
    assert hash1 != hash3


# ==================== UUID5 Point ID Tests ====================

def test_generate_point_id_deterministic():
    """Test UUID5 point ID generation is deterministic."""
    # Import from sync_to_qdrant if it exists, otherwise define locally
    try:
        from sync_to_qdrant import generate_point_id
    except ImportError:
        # Define function locally for testing
        def generate_point_id(doc_id: str) -> str:
            namespace = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')  # DNS namespace
            return str(uuid.uuid5(namespace, doc_id))

    doc_id = "LangChain_0001"

    # Generate ID twice
    id1 = generate_point_id(doc_id)
    id2 = generate_point_id(doc_id)

    # Assert: Same UUID both times
    assert id1 == id2
    assert isinstance(uuid.UUID(id1), uuid.UUID)


def test_generate_point_id_unique():
    """Test different doc_ids generate different UUIDs."""
    # Import or define locally
    try:
        from sync_to_qdrant import generate_point_id
    except ImportError:
        def generate_point_id(doc_id: str) -> str:
            namespace = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')
            return str(uuid.uuid5(namespace, doc_id))

    id1 = generate_point_id("LangChain_0001")
    id2 = generate_point_id("LangChain_0002")

    # Assert: Different UUIDs
    assert id1 != id2


# ==================== Change Manifest Generation Tests ====================

def test_generate_change_manifest(temp_data_dir):
    """Test changed_sources.json generation."""
    output_dir = temp_data_dir['raw']

    # Mock source results
    source_results = {
        'LangChain': {
            'llms.txt': {'status': 'success', 'size_bytes': 1000},
            'llms-full.txt': {
                'status': 'success',
                'size_bytes': 100000,
                'content_hash': 'abc123',
                'headers': {'etag': 'W/"new"', 'last_modified': 'Mon, 12 Feb 2026 10:00:00 GMT'},
            },
        },
        'Anthropic': {
            'llms.txt': {'status': 'success', 'size_bytes': 800},
            'llms-full.txt': {
                'status': 'skipped',
                'size_bytes': 90000,
            },
        },
        'Prefect': {
            'llms.txt': {'status': 'success', 'size_bytes': 1200},
            'llms-full.txt': {
                'status': 'failed',
                'size_bytes': 0,
                'error': 'HTTP 404',
            },
        },
    }

    # Generate change manifest
    manifest = generate_change_manifest(source_results, output_dir)

    # Assertions
    assert manifest['total_sources'] == 3
    assert manifest['summary']['changed_count'] == 1
    assert manifest['summary']['unchanged_count'] == 1  # Anthropic (skipped)

    # Check changed sources
    changed_names = [s['source'] for s in manifest['changed_sources']]
    assert 'LangChain' in changed_names
    assert 'Prefect' not in changed_names
    assert manifest['failed_sources'][0]['source'] == 'Prefect'

    # Check unchanged sources
    unchanged_names = [s['source'] for s in manifest['unchanged_sources']]
    assert 'Anthropic' in unchanged_names


# ==================== Page Splitting Tests ====================

def test_split_with_url_pattern():
    """Test URL pattern splitting."""
    content = """# Introduction
Source: https://example.com/intro

This is the introduction content.

# Getting Started
Source: https://example.com/start

This is the getting started content.
"""

    pages = split_with_url_pattern(content)

    assert len(pages) == 2
    assert pages[0]['title'] == 'Introduction'
    assert pages[0]['source_url'] == 'https://example.com/intro'
    assert 'introduction content' in pages[0]['content']

    assert pages[1]['title'] == 'Getting Started'
    assert pages[1]['source_url'] == 'https://example.com/start'


def test_split_with_header_pattern():
    """Test header-only pattern splitting."""
    content = """# Introduction

This is the introduction content.

# Getting Started

This is the getting started content.

```python
# This is a Python comment, not a header
print("hello")
```
"""

    pages = split_with_header_pattern(content)

    # Should have 2 pages (Python comment should not create a page)
    assert len(pages) == 2
    assert pages[0]['title'] == 'Introduction'
    assert pages[1]['title'] == 'Getting Started'
    assert pages[1]['source_url'] is None


# ==================== Integration Tests ====================

@pytest.mark.integration
def test_change_manifest_file_creation(temp_data_dir):
    """Test that changed_sources.json is created in correct location."""
    # Pass data/raw directory, not data/raw/TestSource
    output_dir = temp_data_dir['raw'].parent

    source_results = {
        'TestSource': {
            'llms.txt': {'status': 'success', 'size_bytes': 1000},
            'llms-full.txt': {
                'status': 'success',
                'size_bytes': 10000,
                'content_hash': 'test123',
                'headers': {},
            },
        },
    }

    # Generate manifest
    manifest = generate_change_manifest(source_results, output_dir)

    # Check file exists
    manifest_path = output_dir.parent / 'interim' / 'delta' / 'changed_sources.json'
    assert manifest_path.exists()

    # Verify content
    loaded_manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    assert loaded_manifest['total_sources'] == 1


@pytest.mark.integration
def test_content_hashes_file_creation(sample_pages, temp_data_dir):
    """Test that .content-hashes.json is created during delta detection."""
    pages_dir = temp_data_dir['pages']

    # Detect deltas (first run)
    deltas = detect_page_deltas(sample_pages, 'TestSource', pages_dir)

    # Save the hashes (simulating what process_source does)
    hash_file = pages_dir / '.content-hashes.json'
    hash_file.write_text(
        json.dumps(deltas['current_hashes'], indent=2),
        encoding='utf-8'
    )

    # Check hash file exists
    assert hash_file.exists()

    # Verify content
    saved_hashes = json.loads(hash_file.read_text(encoding='utf-8'))
    assert len(saved_hashes) == 3
    assert 'TestSource_0000_Introduction' in saved_hashes


# ==================== Performance Tests ====================

def test_hash_computation_performance(temp_data_dir):
    """Test that hash computation is reasonably fast."""
    import time

    test_file = temp_data_dir['raw'] / 'large_file.txt'

    # Create a large file (1MB)
    large_content = 'a' * (1024 * 1024)
    test_file.write_text(large_content, encoding='utf-8')

    # Measure hash computation time
    start = time.time()
    hash_result = compute_content_hash(test_file)
    duration = time.time() - start

    # Should complete in under 1 second
    assert duration < 1.0
    assert len(hash_result) == 64  # SHA-256 hex digest length


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
