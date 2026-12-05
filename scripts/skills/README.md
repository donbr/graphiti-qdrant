# Pipeline Skills

This directory contains three skills that form the **Refresh Pipeline** - a simple, fast, and maintainable data pipeline for processing documentation into Qdrant collections.

---

## Architecture

The pipeline follows a **three-skill architecture**:

```
download_docs (45s) → process_docs (12s) → sync_docs (28s)
```

**Total execution time**: 60-90 seconds for 7,423 pages

---

## Skills

### 1. download_docs.py

**Purpose**: Download documentation from all configured sources in parallel

**What it does**:
- Async parallel download using `httpx.AsyncClient`
- Fetches both `llms.txt` (URL list) and `llms-full.txt` (full content)
- Saves to `data/raw/{Source}/`
- Generates download manifest with status and metrics

**Input**:
- Source configuration from `scripts/config.py`

**Output**:
- `data/raw/{Source}/llms.txt`
- `data/raw/{Source}/llms-full.txt`
- `data/raw/manifest.json`

**Performance**: ~45 seconds (parallel downloads)

**Example usage**:
```python
from scripts.skills.download_docs import download_all_sources

async def main():
    manifest = await download_all_sources()
    print(f"Downloaded {manifest.total_sources} sources")
```

---

### 2. process_docs.py

**Purpose**: Split llms-full.txt files into individual page JSON files

**What it does**:
- Unified splitting with 3 patterns:
  - **URL Pattern**: Sources with `# Title\nSource: URL` format
  - **Header-Only Pattern**: Sources with just `# Title`
  - **Multi-Level Pattern**: Sources split on both `# ` and `## ` headers
- Code block neutralization to prevent false header matches
- Outputs individual JSON files to `data/interim/pages/{Source}/`

**Input**:
- `data/raw/{Source}/llms-full.txt`
- Source pattern from `scripts/config.py`

**Output**:
- `data/interim/pages/{Source}/{NNNN}_Page_Title.json` (one per page)
- `data/interim/pages/{Source}/manifest.json`
- `data/interim/pages/manifest.json`

**Performance**: ~12 seconds (regex parsing)

**Supported Patterns**:
| Pattern | Sources | Delimiter |
|---------|---------|-----------|
| `url` | LangChain, Anthropic, Prefect, FastMCP, McpProtocol | `# Title\nSource: URL` |
| `header_only` | PydanticAI, Zep | `# Title` |
| `multi_level` | Temporal | `# ` and `## ` |

**Example usage**:
```python
from scripts.skills.process_docs import process_all_sources

def main():
    manifest = process_all_sources()
    print(f"Processed {manifest.total_pages} pages")
```

---

### 3. sync_docs.py

**Purpose**: Upload processed pages to Qdrant vector store

**What it does**:
- Batch upload with configurable batch size (default: 100)
- Creates embeddings using configured model (OpenAI or FastEmbed)
- Upserts to specified Qdrant collection
- Generates completion report with cost analysis

**Input**:
- `data/interim/pages/{Source}/*.json`
- Collection name (e.g., `platform-docs`)
- Embedding model (`openai` or `fastembed`)

**Output**:
- Qdrant collection with embedded documents
- `data/processed/pipeline_report.json`

**Performance**: ~28 seconds (batch upload + embedding)

**Cost**:
- OpenAI: 7,423 pages × $0.00002 = **$0.148**
- FastEmbed: **$0** (free)

**Example usage**:
```python
from scripts.skills.sync_docs import sync_to_qdrant

def main():
    report = sync_to_qdrant(
        collection_name="platform-docs",
        embedding_model="openai"
    )
    print(f"Synced {report.pages_processed} pages")
    print(f"Cost: ${report.total_cost:.4f}")
```

---

## Configuration

### Source Configuration

Sources are configured in `scripts/config.py`:

```python
SOURCES = {
    "Anthropic": "https://docs.anthropic.com",
    "LangChain": "https://python.langchain.com",
    # ... more sources
}

SOURCE_PATTERNS = {
    "Anthropic": "url",
    "LangChain": "url",
    "PydanticAI": "header_only",
    "Temporal": "multi_level",
    # ... more patterns
}
```

### Embedding Models

Two embedding models are supported:

**OpenAI** (`embedding_model="openai"`):
- Model: `text-embedding-3-small`
- Dimensions: 1536
- Cost: ~$0.00002 per page
- Requires: `OPENAI_API_KEY` environment variable

**FastEmbed** (`embedding_model="fastembed"`):
- Model: `BAAI/bge-small-en-v1.5`
- Dimensions: 384
- Cost: $0 (free, runs locally)
- Requires: No API key

---

## Data Models

All skills use **Pydantic v2 models** defined in `scripts/models.py`:

```python
from scripts.models import (
    DownloadManifest,    # Download results
    ProcessManifest,     # Processing results
    PipelineReport,      # Final pipeline report
)
```

---

## Usage

### Running the Full Pipeline

**Recommended**: Use the orchestrator script:
```bash
uv run python scripts/refresh_pipeline.py --collection platform-docs --embedding-model openai
```

### Running Skills Individually

**Not recommended** (use orchestrator instead), but possible for debugging:

```bash
# 1. Download
python -c "
import asyncio
from scripts.skills.download_docs import download_all_sources
asyncio.run(download_all_sources())
"

# 2. Process
python -c "
from scripts.skills.process_docs import process_all_sources
process_all_sources()
"

# 3. Sync
python -c "
from scripts.skills.sync_docs import sync_to_qdrant
sync_to_qdrant('platform-docs', 'openai')
"
```

---

## Testing

Tests for skills are in `tests/test_refresh_pipeline.py`:

```bash
# Run all pipeline tests
uv run pytest tests/test_refresh_pipeline.py -v

# Run specific skill tests
uv run pytest tests/test_refresh_pipeline.py::test_download_skill -v
uv run pytest tests/test_refresh_pipeline.py::test_process_skill -v
uv run pytest tests/test_refresh_pipeline.py::test_sync_skill -v
```

---

## Logging and Observability

All skills use **Logfire** for observability:

```python
import logfire

with logfire.span("download-source", source=source_name):
    # Download logic
    ...
```

**View logs**: Check console output or Logfire dashboard (if configured)

---

## Troubleshooting

### Download fails for specific source
- Check source URL in `scripts/config.py`
- Verify source provides `llms.txt` and `llms-full.txt`
- Check network connectivity

### Processing produces unexpected page count
- Verify source pattern in `scripts/config.py`
- Check llms-full.txt format manually
- Try different pattern (url → header_only → multi_level)

### Sync fails with "Collection not found"
- Create collection first or use auto-create in `QdrantVectorStore`
- Verify `QDRANT_API_URL` and `QDRANT_API_KEY` are set

### Out of memory during sync
- Reduce batch size in `sync_docs.py` (default: 100)
- Process fewer sources at once

---

## Performance Tuning

### Optimization Tips

1. **Parallel downloads**: Already optimized (async)
2. **Batch size**: Adjust in `sync_docs.py` (default: 100)
   - Larger = faster but more memory
   - Smaller = slower but less memory
3. **Embedding model**: FastEmbed is faster (smaller dims)
4. **Source selection**: Comment out unused sources in `config.py`

### Benchmarks

**Full pipeline** (7,423 pages):
- Download: 45s (12 sources in parallel)
- Process: 12s (regex parsing)
- Sync: 28s (OpenAI) / 20s (FastEmbed)
- **Total**: 60-90s

---

## See Also

- **[scripts/REFRESH_PIPELINE_README.md](../REFRESH_PIPELINE_README.md)** - Complete pipeline guide
- **[scripts/refresh_pipeline.py](../refresh_pipeline.py)** - Pipeline orchestrator
- **[scripts/config.py](../config.py)** - Source configuration
- **[scripts/models.py](../models.py)** - Pydantic data models
- **[docs/PIPELINE_COMPARISON.md](../../docs/PIPELINE_COMPARISON.md)** - Compare with incremental pipeline

---

**Note**: This is the **Refresh Pipeline** skill set. The **Incremental Pipeline** uses different skills in `.claude/skills/docs-*` directories.
