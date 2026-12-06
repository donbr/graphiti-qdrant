# graphiti-qdrant

> [!WARNING]
> **Superseded by [`donbr/platform-docs`](https://github.com/donbr/platform-docs)** (local path: `/home/donbr/platform-docs`).
> This repository is archived/legacy. Do not make new ETL, Qdrant collection, or `platform-docs` / `platform-docs-free` MCP server changes here—apply all active development to `donbr/platform-docs`.

Semantic documentation search via Qdrant vector store and FastMCP server.

## Overview

This project provides a custom MCP server (`qdrant-docs`) for semantic search over 4,969+ documentation pages from 8 sources (Anthropic, LangChain, Prefect, FastMCP, PydanticAI, Zep, McpProtocol, Temporal).

**Key Features**:
- 🔍 Semantic search using OpenAI embeddings
- 📚 8 documentation sources (4,969 pages)
- 🚀 FastMCP 2.0 server with dual stdio/HTTP transport
- ✅ Comprehensive test suite (18 tests, 100% passing)

## Quick Start

> **New to graphiti-qdrant?** Start with [FIRST_RUN_GUIDE.md](docs/FIRST_RUN_GUIDE.md) for a complete walkthrough from zero to working MCP server.

### 1. Setup

```bash
# Install dependencies
uv sync

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

### 2. Use the MCP Server

**Two servers available** (configured at user scope):
- **qdrant-docs** - Cloud endpoint (https://qdrant-docs.fastmcp.app/mcp)
- **qdrant-docs-local** - Local stdio endpoint

**Via Claude Code**:
```
> Search qdrant-docs for "prompt engineering"
> List available documentation sources from qdrant-docs-local
```

**Run locally**:
```bash
# Stdio transport (default)
uv run python mcp_server.py

# HTTP transport (for testing)
uv run python run_http_server.py
```

### 3. Run Tests

```bash
# In-memory tests (11 tests)
uv run pytest tests/test_mcp_server.py -v

# HTTP transport tests (7 tests)
uv run python run_http_server.py  # Terminal 1
uv run python test_http_local.py  # Terminal 2
```

## Project Structure

```
├── mcp_server.py              # Main FastMCP server
├── run_http_server.py         # HTTP server runner
├── tests/
│   └── test_mcp_server.py     # In-memory tests
├── test_http_local.py         # HTTP transport tests
├── scripts/                   # Data pipeline scripts
├── docs/                      # Guides and architecture notes
└── data/                      # Documentation processing pipeline
    ├── raw/                   # Downloaded llms.txt files
    ├── interim/pages/         # Split pages (2,670 JSON files)
    └── processed/             # Ready for vector DB
```

## Documentation

- **[MCP-SETUP.md](MCP-SETUP.md)** - MCP server reference guide
- **[docs/VECTOR_DB_REFRESH_GUIDE.md](docs/VECTOR_DB_REFRESH_GUIDE.md)** - Best practices for dropping/replacing vector database content
- **[.env.example](.env.example)** - Environment variable template

## Environment Variables

Required for MCP server operation:
- `QDRANT_API_URL` - Qdrant Cloud instance URL
- `QDRANT_API_KEY` - Qdrant API key
- `OPENAI_API_KEY` - OpenAI API key (for embeddings)

See [.env.example](.env.example) for complete setup instructions.

## Data Pipeline

1. **Download** (`scripts/download_llms_raw.py`) - Fetch llms-full.txt from 12 sources
2. **Split** (`scripts/split_llms_pages.py`) - Parse into 4,969 individual pages
3. **Upload** (`scripts/upload_to_qdrant.py`) - Embed and load into Qdrant
4. **Search** (`mcp_server.py`) - Semantic search via MCP tools

## Testing Status

| Phase | Status | Coverage |
|-------|--------|----------|
| In-Memory Tests | ✅ 11/11 passing | 80% |
| HTTP Tests | ✅ 7/7 passing | 15% |
| Cloud Deployment | 🔄 Planned | 5% |

**Performance**: 2.4s avg response time (local HTTP)

## Tech Stack

- **FastMCP 2.0** - MCP server framework
- **LangChain** - LLM application framework
- **Qdrant** - Vector database (cloud)
- **OpenAI** - text-embedding-3-small (1536d)
- **Python 3.11+** with `uv` package manager

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
