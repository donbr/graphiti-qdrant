# CLAUDE.md

> **STOP — SUPERSEDED REPOSITORY**: This repository (`donbr/graphiti-qdrant`) has been **superseded by `donbr/platform-docs`** (local path: `/home/donbr/platform-docs`).
> Do **not** apply new features, ETL updates, or `platform-docs` / `platform-docs-free` MCP server changes here. Direct all active work to `/home/donbr/platform-docs`.

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Python project containing:

1. **Three MCP Servers** for semantic documentation search (counts vary by collection and refresh)
2. **Data Pipeline** - ETL pipeline for documentation processing

**Primary MCP Server Components**:
- **MCP Servers** (`mcp_server.py`, `platform_docs_server.py`, `platform_docs_fastembed_server.py`) - FastMCP 2.0 servers with different embedding strategies
- **Data Pipeline** (`scripts/`) - ETL pipeline for documentation processing
- **Test Suite** - 18 tests (11 in-memory, 7 HTTP) with 100% pass rate
- **Cloud Deployment** - FastMCP Cloud endpoint at https://qdrant-docs.fastmcp.app/mcp

## Multiple MCP Servers

This repository contains **three separate MCP servers** with different capabilities:

### qdrant-docs (mcp_server.py)
- **Collection**: `llms-full-silver`
- **Documents**: 4,886 documentation pages
- **Embedding**: OpenAI text-embedding-3-small (1536d)
- **Deployment**: Cloud at https://qdrant-docs.fastmcp.app/mcp + local stdio
- **Status**: Original implementation, older documentation snapshot

### platform-docs (platform_docs_server.py)
- **Collection**: `platform-docs`
- **Documents**: historical baseline: 5,083 pages on 2026-02-26; query list_sources for current counts
- **Embedding**: OpenAI text-embedding-3-small (1536d)
- **Sources**: Anthropic, LangChain, Prefect, FastMCP, McpProtocol, PydanticAI, Temporal, Zep
- **Key Feature**: Latest documentation with better conceptual abstraction
- **Performance**: Prioritizes semantic matching for conceptual queries

### platform-docs-free (platform_docs_fastembed_server.py)
- **Collection**: `platform-docs-fastembed`
- **Documents**: historical baseline: 5,083 pages on 2026-02-26; verify each collection independently
- **Embedding**: FastEmbed BAAI/bge-small-en-v1.5 (384d)
- **Key Feature**: No OpenAI API key required (free)
- **Performance**: Better at matching literal query intent for practical tutorials
- **Use Case**: Cost-effective alternative with different ranking characteristics

## Environment Setup

This project uses `uv` for dependency management and Python 3.11+.

### Initial Setup
```bash
# Install dependencies
uv sync

# Copy environment template and configure
cp .env.example .env
# Edit .env with your QDRANT_API_KEY and QDRANT_API_URL
```

### Required Environment Variables

**MCP Servers** (all three):
- `QDRANT_API_KEY`: Your Qdrant API key
- `QDRANT_API_URL`: Your Qdrant instance URL (e.g., https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333)

**For OpenAI-based servers** (`mcp_server.py`, `platform_docs_server.py`):
- `OPENAI_API_KEY`: OpenAI API key (for text-embedding-3-small)

## Common Commands

### MCP Servers (Multiple Options)

```bash
# Original qdrant-docs server (4,886 docs, OpenAI embeddings)
uv run python mcp_server.py

# Platform-docs server (OpenAI embeddings; counts vary)
uv run python platform_docs_server.py

# Platform-docs-free server (FastEmbed, no API key required)
uv run python platform_docs_fastembed_server.py

# HTTP server for local testing (works with any server)
uv run python run_http_server.py
```

### MCP Server Testing

```bash
# Test suite - in-memory validation (fast, no network server required)
uv run pytest tests/test_mcp_server.py -v

# Test suite - HTTP transport validation (requires run_http_server.py running)
uv run python test_http_local.py

# Run single test
uv run pytest tests/test_mcp_server.py::test_search_docs_basic -v

# Cloud deployment test (requires FastMCP Cloud endpoint)
uv run python test_cloud_deployment.py
```

### Data Pipeline Scripts (Legacy)

**Note**: The incremental pipeline below is the recommended approach. These individual scripts are still available for manual execution:

```bash
# Download llms.txt and llms-full.txt from all configured sources
uv run python scripts/download_llms_raw.py

# Analyze structure of downloaded documentation
uv run python scripts/analyze_llms_structure.py

# Split llms-full.txt files into individual pages/documents
uv run python scripts/split_llms_pages.py

# Upload split pages to Qdrant vector store
uv run python scripts/upload_to_qdrant.py
```

## Incremental Documentation Pipeline

### Overview

The incremental pipeline system provides **95%+ cost savings** by detecting and processing only changed documentation:

**Key Features**:
- HTTP header-based change detection (ETag, Last-Modified)
- Page-level SHA-256 delta tracking
- Deterministic UUID5 point IDs for idempotent Qdrant upserts
- Snapshot-based rollback for disaster recovery
- Complete audit trail in append-only log

**Pipeline Modes**:
- **Incremental** (default): Process only changed sources and pages
- **Full**: Re-process all sources (first run or major refresh)

### Running the Pipeline

```bash
# Incremental update (default) - 95%+ cost savings
uv run python scripts/run_pipeline.py

# Full pipeline - re-process everything
uv run python scripts/run_pipeline.py --mode full

# Dry-run - check environment without processing
uv run python scripts/run_pipeline.py --dry-run

# Specific collection (default: platform-docs)
uv run python scripts/run_pipeline.py --collection platform-docs-fastembed --embedding-model fastembed
```

### Pipeline Architecture

**3-Agent Sequence**:
1. **docs-change-detector** → `data/interim/delta/changed_sources.json`
2. **docs-incremental-processor** → `data/interim/delta/delta_pages.json`
3. **docs-qdrant-sync** → `data/interim/delta/sync_report.json`

**State Tracking**:
- `data/pipeline_state/last_successful_run.json` - Latest run results + cost analysis
- `data/pipeline_state/audit_trail.jsonl` - Append-only event log
- `data/processed/snapshots/` - Pre/post-sync Qdrant snapshots

### Individual Agent Commands

```bash
# Agent 1: Check for documentation changes
uv run python scripts/download_llms_raw.py --check-only

# Agent 2: Process changed pages with delta detection
uv run python scripts/split_llms_pages.py --changed-only --with-deltas

# Agent 3: Sync deltas to Qdrant
uv run python scripts/sync_to_qdrant.py --delta-manifest data/interim/delta/delta_pages.json

# Rollback to snapshot (disaster recovery)
uv run python scripts/sync_to_qdrant.py --rollback platform-docs-2026-02-12-11-55-00
```

### Cost Analysis

**Typical Incremental Run** (3 sources changed, 20 pages):
- Full pipeline cost: historical 5,083 pages × $0.00002 ≈ $0.102 (illustrative estimate)
- Incremental cost: 20 pages × $0.00002 = $0.0004
- **Savings: $0.1476 (99.7%)**

**View Cost Savings**:
```bash
# Latest run
jq '.cost_analysis' data/pipeline_state/last_successful_run.json

# Average savings across all runs
jq '.cost_analysis.savings_percent' data/pipeline_state/audit_trail.jsonl | \
  awk '{sum+=$1; count++} END {print "Avg savings: " sum/count "%"}'
```

### Troubleshooting

**Pipeline fails with "Collection not found"**:
- Run full pipeline first: `uv run python scripts/run_pipeline.py --mode full`

**Rollback after failed sync**:
- Check `data/interim/delta/sync_report.json` for pre_snapshot name
- Rollback: `uv run python scripts/sync_to_qdrant.py --rollback <snapshot_name>`

**Force re-processing of specific source**:
- Delete hash files: `rm data/raw/{Source}/.etag data/raw/{Source}/.content-hash.sha256`
- Run incremental pipeline: Source will be detected as changed

## Data Pipeline Architecture

### Directory Structure
```
data/
├── raw/                    # Downloaded llms.txt and llms-full.txt files
│   ├── {Source}/          # One directory per source (Cursor, LangChain, etc.)
│   │   ├── llms.txt
│   │   ├── llms-full.txt
│   └── manifest.json      # Download metadata and status
├── interim/               # Intermediate processing results
│   └── pages/            # Individual pages split from llms-full.txt
│       ├── {Source}/     # One directory per source
│       │   ├── 0000_Page_Title.json
│       │   ├── manifest.json
│       └── manifest.json  # Overall processing metadata
└── processed/            # Final processed data ready for vector DB
```

### Processing Pipeline

1. **Download Stage** (`download_llms_raw.py`)
   - Async download of llms.txt and llms-full.txt from 12 documentation sources
   - Sources: Cursor, PydanticAI, McpProtocol, FastMCP, LangChain, Prefect, Anthropic, OpenAI, Vue, Supabase, Zep, Temporal
   - Outputs to `data/raw/{Source}/`
   - Generates `data/raw/manifest.json` with download status and metrics

2. **Analysis Stage** (`analyze_llms_structure.py`)
   - Analyzes top 4 largest sources (Cursor, LangChain, Anthropic, Prefect)
   - Examines document delimiters, header structure, JSX components
   - Provides splitting strategy recommendations
   - Used for understanding documentation structure before processing

3. **Splitting Stage** (`split_llms_pages.py`)
   - Three splitting strategies based on source format:
     - **URL Pattern**: Sources with `# Title\nSource: URL` format (LangChain, Anthropic, Prefect, FastMCP, McpProtocol)
     - **Header-Only Pattern**: Sources with just `# Title` (PydanticAI, Zep)
     - **Multi-Level Pattern**: Sources split on both `# ` and `## ` headers (Temporal)
   - Handles code block neutralization to prevent false header matches
   - Outputs individual JSON files per page to `data/interim/pages/{Source}/`
   - Each page includes: title, source_url (if available), content, content_length, header_level (if multi-level)

4. **Upload Stage** (`upload_to_qdrant.py`)
   - Creates embeddings using configured embedding model
   - Uploads to specified Qdrant collection
   - Uses `QdrantVectorStore.from_documents()` with metadata

### Document Splitting Patterns

**URL Pattern** (most sources):
```
# Page Title
Source: https://example.com/page

[page content]
```

**Header-Only Pattern** (PydanticAI, Zep):
```
# Page Title

[page content]
```

The header-only pattern uses code block neutralization: converts `# ` inside code blocks to `### ` to prevent Python comments from being treated as page delimiters.

**Multi-Level Pattern** (Temporal):
```
# Level 1 Title

[content]

## Level 2 Title

[content]
```

The multi-level pattern splits on both `# ` (level 1) AND `## ` (level 2) headers, with code block neutralization applied. Each page includes a `header_level` field (1 or 2) for future filtering/ranking.

## Architecture

### MCP Server Design

All three MCP servers follow the same architectural pattern:

**Lazy Initialization Pattern**:
- `get_vector_store()` creates new `QdrantVectorStore` instance on each call
- `QdrantClient` initialized with `prefer_grpc=True` for performance
- Embeddings configured to match upload settings

**Two MCP Tools** (common across all servers):

1. `search_docs(query, k, source)` - Semantic search with optional source filtering
   - Falls back to client-side filtering when Qdrant payload index missing
   - Results truncated to 1000 chars preview (full content available on request)
   - Clamps `k` parameter between 1-20 to prevent excessive API costs

2. `list_sources()` - Returns hardcoded source counts (static data)
   - No Qdrant API calls required
   - Document counts vary by server/collection

**Server-Specific Differences**:

| Server | Collection | Embedding Model | Dimensions | API Key Required |
|--------|-----------|-----------------|------------|------------------|
| `mcp_server.py` | `llms-full-silver` | OpenAI text-embedding-3-small | 1536 | Yes (OpenAI) |
| `platform_docs_server.py` | `platform-docs` | OpenAI text-embedding-3-small | 1536 | Yes (OpenAI) |
| `platform_docs_fastembed_server.py` | `platform-docs-fastembed` | FastEmbed BAAI/bge-small-en-v1.5 | 384 | No |

### Data Pipeline Architecture

**Four-stage ETL pipeline** (`scripts/` directory):

1. **Download** (`download_llms_raw.py`)
   - Async downloads using `httpx.AsyncClient`
   - Fetches both `llms.txt` (URLs only) and `llms-full.txt` (full content)
   - Outputs to `data/raw/{Source}/`
   - Generates `manifest.json` with download metadata

2. **Analyze** (`analyze_llms_structure.py`)
   - Examines document structure and delimiters
   - Used for debugging and validating splitting strategies
   - Not required for normal pipeline operation

3. **Split** (`split_llms_pages.py`)
   - Parses `llms-full.txt` using regex patterns
   - Three strategies: URL Pattern, Header-Only Pattern, Multi-Level Pattern
   - Handles code block neutralization to prevent false header matches
   - Outputs individual JSON files to `data/interim/pages/{Source}/`

4. **Upload** (`upload_to_qdrant.py`)
   - Creates embeddings using configured model (OpenAI or FastEmbed)
   - Uploads to specified Qdrant collection
   - Uses `QdrantVectorStore.from_documents()` with metadata

### Key Dependencies

**MCP Servers**:
- `fastmcp` - FastMCP 2.0 framework (declarative tool definitions via decorators)
- `langchain-qdrant` - Qdrant vector store wrapper with LangChain interface
- `langchain-openai` - OpenAI embeddings integration (for OpenAI-based servers)
- `fastembed` - FastEmbed local embeddings (for FastEmbed-based server)
- `qdrant-client` - Direct Qdrant API client (used for gRPC and filtering)

**Data Pipeline**:
- `httpx` - Async HTTP client for parallel source downloads
- `python-dotenv` - Environment variable management

**Testing**:
- `pytest` + `pytest-asyncio` - Test framework with async support

**Repository Analyzer**:
- `claude-agent-sdk` - Claude Agent SDK for orchestration

## Development Notes

### MCP Server Configuration

**User scope deployment** in `~/.claude.json` (NOT project scope in `claude_mcp.json`):

Available server endpoints:
- `qdrant-docs` - Cloud endpoint at https://qdrant-docs.fastmcp.app/mcp
- `qdrant-docs-local` - Local stdio endpoint (`uv run python mcp_server.py`)
- `platform-docs` - Local stdio endpoint (`uv run python platform_docs_server.py`)
- `platform-docs-free` - Local stdio endpoint (`uv run python platform_docs_fastembed_server.py`)

**Configuration notes**:
- Environment variables must be accessible globally (set in `~/.bashrc` or `~/.zshrc`)
- Performance baseline: 2.4s avg response time (local HTTP), varies on cloud
- FastEmbed server has no OpenAI API key requirement

### Choosing Between MCP Servers

**Use `platform-docs`** (OpenAI embeddings) when:
- You need the documentation in the last successful collection refresh
- You want better conceptual/semantic abstraction
- You have an OpenAI API key available
- Cost is not a primary concern

**Use `platform-docs-free`** (FastEmbed) when:
- You need the documentation in the last successful collection refresh
- You prefer literal/practical query matching
- You want to avoid OpenAI API costs
- You need to work offline or without API keys

**Use `qdrant-docs`** (original) when:
- You need the cloud deployment for production use
- You're maintaining compatibility with existing integrations
- You're using the older documentation snapshot (4,886 pages)

### Data Pipeline

- Never commit `.env` files with real API keys - only commit `.env.example` with placeholders
- The `data/` directory structure supports a clear ETL pipeline: raw → interim → processed
- Async operations are used for efficient parallel downloads across multiple sources
- All scripts generate manifest.json files for tracking processing metadata and debugging

### Incremental Pipeline Development

**Key Design Patterns**:
- **Deterministic Point IDs**: UUID5 from doc_id enables idempotent upserts
- **Short-Circuit Logic**: Exit early if no changes detected (saves processing time)
- **Event Sourcing**: Append-only audit_trail.jsonl for complete history
- **Snapshot Isolation**: Pre-sync snapshots enable instant rollback on failures

**Testing**:
```bash
# Run unit tests
uv run pytest tests/test_incremental_pipeline.py -v

# Test incremental pipeline (no changes expected)
uv run python scripts/run_pipeline.py --mode incremental
# Expected: "No changes detected - pipeline complete"

# Simulate change and test
echo "# New Test Page\n\nTest content" >> data/raw/LangChain/llms-full.txt
uv run python scripts/run_pipeline.py --mode incremental
# Expected: Only LangChain processed, minimal cost
```

**State-of-the-Art Techniques**:
1. **ETag-Based Change Detection** (Google 2025 guidelines)
2. **AI-Driven Semantic Deduplication** (2026 RAG research: 0.79-0.82 faithfulness)
3. **Batch Qdrant Operations** (Qdrant 2025 update: 3x faster)
4. **Snapshot Management** (2026 disaster recovery best practice)
5. **Append-Only Audit Trails** (Event sourcing pattern)

### Testing Strategy

**Two-layer testing approach**:

1. **In-memory tests** (`tests/test_mcp_server.py`)
   - Uses FastMCP's built-in test client (no network server required)
   - Validates tool logic, parameter handling, error cases
   - Makes real Qdrant API calls (requires valid credentials in .env)
   - 11 tests covering: connectivity, tools, search, filtering, performance
   - Run time: ~24s (includes real vector search operations)

2. **HTTP transport tests** (`test_http_local.py`)
   - Validates actual HTTP/SSE transport layer
   - Requires `run_http_server.py` running in separate terminal
   - 7 tests covering: connectivity, tools, search, performance, errors
   - Performance target: < 5.0s response time

**Important**: Run tests before making changes to MCP server code.

## Related Documentation
- **[FIRST_RUN_GUIDE.md](docs/FIRST_RUN_GUIDE.md)** - Complete walkthrough from zero to working MCP server
- **[SKILL_INTEGRATION_GUIDE.md](docs/SKILL_INTEGRATION_GUIDE.md)** - How incremental pipeline skills work together

- **[README.md](README.md)** - Project overview and quick start
- **[MCP-SETUP.md](MCP-SETUP.md)** - Comprehensive MCP server reference
- **[docs/VECTOR_DB_REFRESH_GUIDE.md](docs/VECTOR_DB_REFRESH_GUIDE.md)** - Best practices for dropping/replacing vector database content
- **[.env.example](.env.example)** - Environment variable template with security guidance

**Incremental Pipeline Skills**:
- **[docs-change-detector skill](.claude/skills/docs-change-detector/SKILL.md)** - HTTP header & content hash change detection
- **[docs-incremental-processor skill](.claude/skills/docs-incremental-processor/SKILL.md)** - Page-level delta detection & deduplication
- **[docs-qdrant-sync skill](.claude/skills/docs-qdrant-sync/SKILL.md)** - Batch upsert/delete with snapshot management
- **[docs-pipeline-orchestrator skill](.claude/skills/docs-pipeline-orchestrator/SKILL.md)** - 3-agent pipeline orchestration


Quality checks: `uv run python scripts/assess_mcp_quality.py --baseline tests/fixtures/corpus-baseline-2026-02-26.v1.json` performs read-only live queries. The baseline is dated evidence, not a current service guarantee. Freshness uses successful collection-specific operational records in UTC (legacy naive timestamps are interpreted as UTC). Cross-model overlap is diagnostic. Ordinary `uv run python -m pytest` mocks service boundaries; live integration tests require `--live`.
