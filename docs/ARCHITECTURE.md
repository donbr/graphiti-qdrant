# Architecture Overview

This document provides a high-level overview of the repository structure and core components.

## System Diagram

```mermaid
graph TD
    A[Documentation Sources] -->|llms.txt/llms-full.txt| B[Data Pipeline]
    B -->|Embeddings| C[Qdrant Vector Store]
    C <-->|Search| D1[mcp_server.py]
    C <-->|Search| D2[platform_docs_server.py]
    C <-->|Search| D3[platform_docs_fastembed_server.py]
    D1 -->|MCP Tools| E[Claude Code / AI Agents]
    D2 -->|MCP Tools| E
    D3 -->|MCP Tools| E

    style C fill:#f9f,stroke:#333,stroke-width:2px
    style E fill:#bbf,stroke:#333,stroke-width:2px
```

## Core Components

### 1. MCP Servers (3 Implementations)

The repository provides **three separate MCP servers** for semantic documentation search, each optimized for different use cases:

#### qdrant-docs (mcp_server.py)
- **Collection**: `llms-full-silver`
- **Documents**: 4,886 documentation pages
- **Embedding**: OpenAI text-embedding-3-small (1536d)
- **Deployment**: Cloud at https://qdrant-docs.fastmcp.app/mcp + local stdio
- **Status**: Original implementation, older documentation snapshot
- **Best For**: Production use, cloud deployment, legacy compatibility

#### platform-docs (platform_docs_server.py)
- **Collection**: `platform-docs`
- **Documents**: 7,423 pages (latest documentation)
- **Embedding**: OpenAI text-embedding-3-small (1536d)
- **Sources**: Anthropic, LangChain, Prefect, FastMCP, McpProtocol, PydanticAI, Temporal, Zep
- **Key Feature**: Latest documentation with better conceptual abstraction
- **Performance**: Prioritizes semantic matching for conceptual queries
- **Best For**: Latest documentation, conceptual queries, semantic understanding

#### platform-docs-free (platform_docs_fastembed_server.py)
- **Collection**: `platform-docs-fastembed`
- **Documents**: 7,423 pages (same corpus as platform-docs)
- **Embedding**: FastEmbed BAAI/bge-small-en-v1.5 (384d)
- **Key Feature**: No OpenAI API key required (free)
- **Performance**: Better at matching literal query intent for practical tutorials
- **Use Case**: Cost-effective alternative, offline use, no API dependencies

**See [MCP_SERVER_SELECTION.md](MCP_SERVER_SELECTION.md) for detailed comparison and selection guide.**

---

### 2. Data Pipeline (Two Implementations)

The repository includes two pipeline implementations for processing documentation:

#### Refresh Pipeline (Recommended)
- **Script**: `scripts/refresh_pipeline.py`
- **Approach**: Simple, fast full refresh
- **Complexity**: 1,200 lines of code
- **Duration**: 60-90 seconds
- **Cost**: Fixed $0.15 per run
- **Use Case**: Weekly/monthly updates, predictable cost, simplicity preferred
- **Architecture**:
  ```
  download_docs (45s) → process_docs (12s) → sync_docs (28s)
  ```

#### Incremental Pipeline
- **Script**: `scripts/run_pipeline.py`
- **Approach**: Cost-optimized delta processing
- **Complexity**: 4,628 lines of code with state machines
- **Duration**: 60-120 seconds (variable)
- **Cost**: $0.0004-$0.15 per run (95%+ savings when few changes)
- **Use Case**: Daily updates, large-scale deployments, change tracking needed
- **Architecture**:
  ```
  docs-change-detector → docs-incremental-processor → docs-qdrant-sync
       ↓                      ↓                            ↓
  changed_sources.json → delta_pages.json → sync_report.json → audit_trail.jsonl
  ```

**See [PIPELINE_COMPARISON.md](PIPELINE_COMPARISON.md) for detailed comparison and migration guide.**

---

## Data Flow

### Documentation Processing Pipeline

```mermaid
graph TD
    A[Documentation Sources] -->|HTTP Download| B[data/raw/]
    B -->|Parse & Split| C[data/interim/pages/]
    C -->|Embed + Upload| D[data/processed/]
    D -->|Sync| E[Qdrant Collections]
    E -->|Search| F[MCP Servers]

    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#ffe1e1
    style D fill:#e1ffe1
    style E fill:#f9f
    style F fill:#bbf
```

### Directory Structure

```
data/
├── raw/                    # Downloaded llms.txt and llms-full.txt files
│   ├── {Source}/          # One directory per source (e.g., Anthropic, LangChain)
│   │   ├── llms.txt       # URL list
│   │   └── llms-full.txt  # Full documentation content
│   └── manifest.json      # Download metadata
├── interim/               # Intermediate processing results
│   ├── pages/            # Individual pages split from llms-full.txt
│   │   ├── {Source}/     # One directory per source
│   │   │   ├── 0000_Page_Title.json
│   │   │   └── manifest.json
│   │   └── manifest.json
│   └── delta/            # Incremental pipeline state (if used)
│       ├── changed_sources.json
│       ├── delta_pages.json
│       └── sync_report.json
└── processed/            # Final processed data ready for vector DB
    └── snapshots/        # Qdrant collection snapshots (backup/rollback)
```

---

## Technology Stack

### Core Dependencies

**MCP Servers**:
- `fastmcp` (2.14.0+) - FastMCP 2.0 framework with decorators
- `langchain-qdrant` - Qdrant vector store wrapper
- `langchain-openai` - OpenAI embeddings (for OpenAI-based servers)
- `fastembed` - Local embeddings (for FastEmbed-based server)
- `qdrant-client` - Direct Qdrant API client (gRPC support)

**Data Pipeline**:
- `httpx` - Async HTTP client for parallel downloads
- `python-dotenv` - Environment variable management
- `pydantic` (v2) - Data validation and settings

**Testing**:
- `pytest` + `pytest-asyncio` - Test framework with async support

---

## Deployment Scenarios

### Local Development
```bash
# 1. Setup environment
uv sync
cp .env.example .env

# 2. Run data pipeline (choose one)
uv run python scripts/refresh_pipeline.py          # Recommended
uv run python scripts/run_pipeline.py              # Incremental

# 3. Start MCP server (choose one)
uv run python mcp_server.py                        # Original (4,886 docs)
uv run python platform_docs_server.py              # Latest (7,423 docs, OpenAI)
uv run python platform_docs_fastembed_server.py    # Latest (7,423 docs, free)

# 4. Run tests
uv run pytest tests/ -v
```

### Production (FastMCP Cloud)
```bash
# Deploy to FastMCP Cloud
fastmcp deploy mcp_server.py

# Test cloud deployment
uv run python tests/test_cloud_deployment.py
```

---

## Configuration

### Environment Variables

**MCP Servers** (all three):
- `QDRANT_API_KEY` - Qdrant API key
- `QDRANT_API_URL` - Qdrant instance URL

**For OpenAI-based servers**:
- `OPENAI_API_KEY` - OpenAI API key (for text-embedding-3-small)

**See [.env.example](../.env.example) for complete configuration template.**

---

## Quick Links

### Getting Started
- **[README.md](../README.md)** - Project overview and quick start
- **[CONTRIBUTING.md](../CONTRIBUTING.md)** - Contribution guide

### MCP Servers
- **[MCP-SETUP.md](../MCP-SETUP.md)** - Comprehensive MCP server reference
- **[MCP_SERVER_SELECTION.md](MCP_SERVER_SELECTION.md)** - Server comparison and selection guide

### Data Pipeline
- **[PIPELINE_COMPARISON.md](PIPELINE_COMPARISON.md)** - Pipeline comparison guide
- **[scripts/REFRESH_PIPELINE_README.md](../scripts/REFRESH_PIPELINE_README.md)** - Refresh pipeline usage guide
- **[INCREMENTAL_PIPELINE_VALIDATION.md](INCREMENTAL_PIPELINE_VALIDATION.md)** - Incremental pipeline details

### Additional Resources
- **[VECTOR_DB_REFRESH_GUIDE.md](VECTOR_DB_REFRESH_GUIDE.md)** - Best practices for vector database refresh
- **[FAQ.md](FAQ.md)** - Frequently asked questions
- **[CHANGELOG.md](../CHANGELOG.md)** - Version history

---

## Testing Strategy

### In-Memory Tests (Fast)
```bash
# MCP server validation (11 tests, ~24s)
uv run pytest tests/test_mcp_server.py -v

# Incremental pipeline unit tests
uv run pytest tests/test_incremental_pipeline.py -v

# Refresh pipeline tests
uv run pytest tests/test_refresh_pipeline.py -v
```

### HTTP Transport Tests (Requires Server)
```bash
# Terminal 1: Start HTTP server
uv run python run_http_server.py

# Terminal 2: Run HTTP tests (7 tests)
uv run python tests/test_http_local.py
```

### Cloud Deployment Tests
```bash
# Test FastMCP Cloud endpoint
uv run python tests/test_cloud_deployment.py
```

---

## Performance Characteristics

### MCP Servers
- **Search Latency**: ~200-500ms (local), ~2.4s avg (HTTP)
- **Cost per Query**: ~$0.0001 (OpenAI embeddings), $0 (FastEmbed)
- **Results**: Default 5, max 20 per query (clamped to prevent excessive costs)

### Data Pipeline
- **Refresh Pipeline**: 60-90s for full refresh (~7,423 pages)
- **Incremental Pipeline**: 60-120s (variable, 95%+ cost savings when few changes)
- **Embedding Cost**: ~$0.15 per full run (OpenAI), $0 (FastEmbed)

---

## Support and Troubleshooting

### Common Issues
- **"Collection not found"**: Run pipeline first to create collection
- **MCP server not appearing**: Check `~/.claude.json` configuration
- **Search not working**: Verify environment variables in `.env`

**See [FAQ.md](FAQ.md) for comprehensive troubleshooting guide.**

---

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](../CONTRIBUTING.md) for guidelines on:
- Setting up development environment
- Running tests
- Code style and conventions
- Pull request process

---

## License

See repository root for license information.
