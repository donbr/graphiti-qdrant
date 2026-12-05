"""
Tests for documentation refresh pipeline.

Simple test suite covering download, processing, and sync skills.
"""

import pytest
from pathlib import Path
import sys

# Add scripts directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'scripts'))

from models import DocumentSource, DocumentPage
from skills.download_docs import download_docs_skill
from skills.process_docs import process_docs_skill


@pytest.fixture
def test_source():
    """Test source configuration"""
    return DocumentSource(
        name="TestSource",
        llms_url="https://docs.cursor.com/llms.txt",
        llms_full_url="https://docs.cursor.com/llms-full.txt",
        pattern_type="with_url"
    )


@pytest.mark.asyncio
@pytest.mark.live
async def test_download_skill(test_source, tmp_path):
    """Test download skill with single source"""
    manifest = await download_docs_skill([test_source], tmp_path)

    assert manifest.total_sources == 1
    assert manifest.successful >= 0
    assert manifest.failed >= 0
    assert manifest.successful + manifest.failed == 1

    # Check if file was downloaded on success
    if manifest.successful == 1:
        downloaded_file = tmp_path / test_source.name / "llms-full.txt"
        assert downloaded_file.exists()
        assert downloaded_file.stat().st_size > 0


def test_process_skill_with_url(tmp_path):
    """Test processing skill with URL pattern"""
    # Create test file
    test_content = """# Page 1
Source: https://example.com/page1

Content for page 1 here.

# Page 2
Source: https://example.com/page2

Content for page 2 here.
"""
    test_dir = tmp_path / "TestSource"
    test_dir.mkdir()
    (test_dir / "llms-full.txt").write_text(test_content)

    source = DocumentSource(
        name="TestSource",
        llms_url="https://example.com/llms.txt",
        llms_full_url="https://example.com/llms-full.txt",
        pattern_type="with_url"
    )

    manifest, pages = process_docs_skill(tmp_path, [source])

    assert manifest.total_sources == 1
    assert manifest.total_pages == 2
    assert len(pages) == 2

    # Verify page structure
    assert pages[0].title == "Page 1"
    assert str(pages[0].source_url) == "https://example.com/page1"
    assert "Content for page 1" in pages[0].content

    assert pages[1].title == "Page 2"
    assert str(pages[1].source_url) == "https://example.com/page2"
    assert "Content for page 2" in pages[1].content


def test_process_skill_header_only(tmp_path):
    """Test processing skill with header-only pattern"""
    # Create test file with code blocks
    test_content = """# Introduction

Welcome to the documentation.

# Installation

Run the following:

```python
# This is a Python comment
print("Hello")
```

# Usage

More content here.
"""
    test_dir = tmp_path / "TestSource"
    test_dir.mkdir()
    (test_dir / "llms-full.txt").write_text(test_content)

    source = DocumentSource(
        name="TestSource",
        llms_url="https://example.com/llms.txt",
        llms_full_url="https://example.com/llms-full.txt",
        pattern_type="header_only"
    )

    manifest, pages = process_docs_skill(tmp_path, [source])

    assert manifest.total_sources == 1
    assert manifest.total_pages == 3
    assert len(pages) == 3

    # Verify pages
    assert pages[0].title == "Introduction"
    assert pages[1].title == "Installation"
    assert pages[2].title == "Usage"

    # Verify code block headers were neutralized
    assert "### This is a Python comment" in pages[1].content


def test_process_skill_multi_level(tmp_path):
    """Test processing skill with multi-level pattern"""
    # Create test file with nested headers
    test_content = """# Getting Started

This is the introduction.

## Installation

Install steps here.

## Configuration

Config steps here.

# Advanced Topics

Advanced content.

## Performance

Performance tips.
"""
    test_dir = tmp_path / "TestSource"
    test_dir.mkdir()
    (test_dir / "llms-full.txt").write_text(test_content)

    source = DocumentSource(
        name="TestSource",
        llms_url="https://example.com/llms.txt",
        llms_full_url="https://example.com/llms-full.txt",
        pattern_type="multi_level"
    )

    manifest, pages = process_docs_skill(tmp_path, [source])

    assert manifest.total_sources == 1
    assert manifest.total_pages == 5
    assert len(pages) == 5

    # Verify hierarchy
    assert pages[0].title == "Getting Started"
    assert pages[0].header_level == 1
    assert pages[0].parent_title is None

    assert pages[1].title == "Installation"
    assert pages[1].header_level == 2
    assert pages[1].parent_title == "Getting Started"
    assert pages[1].section_path == "Getting Started > Installation"

    assert pages[3].title == "Advanced Topics"
    assert pages[3].header_level == 1
    assert pages[3].parent_title is None

    assert pages[4].title == "Performance"
    assert pages[4].header_level == 2
    assert pages[4].parent_title == "Advanced Topics"


@pytest.mark.asyncio
@pytest.mark.live
async def test_dry_run():
    """Test dry-run mode validates environment"""
    sys.path.insert(0, str(Path(__file__).parent.parent / 'scripts'))
    from refresh_pipeline import validate_environment

    # This will raise if environment is not configured
    try:
        validate_environment()
    except ValueError as e:
        # Expected if .env is not configured in test environment
        assert "QDRANT" in str(e)


def test_doc_id_generation(tmp_path):
    """Test that doc_id generation is consistent"""
    test_content = """# Test Page
Source: https://example.com

Content here.
"""
    test_dir = tmp_path / "TestSource"
    test_dir.mkdir()
    (test_dir / "llms-full.txt").write_text(test_content)

    source = DocumentSource(
        name="TestSource",
        llms_url="https://example.com/llms.txt",
        llms_full_url="https://example.com/llms-full.txt",
        pattern_type="with_url"
    )

    # Process twice
    _, pages1 = process_docs_skill(tmp_path, [source])
    _, pages2 = process_docs_skill(tmp_path, [source])

    # doc_id should be deterministic
    assert pages1[0].doc_id == pages2[0].doc_id
    assert pages1[0].doc_id.startswith("TestSource_0000_")
