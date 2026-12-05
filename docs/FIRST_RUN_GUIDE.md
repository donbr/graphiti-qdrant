# First Run Guide: graphiti-qdrant

**Complete walkthrough from zero to working MCP server in Claude Code**

> **Estimated time:** 30-45 minutes

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [Choose Your Pipeline](#choose-your-pipeline)
4. [Run the Pipeline](#run-the-pipeline)
5. [Choose Your MCP Server](#choose-your-mcp-server)
6. [Configure Claude Code](#configure-claude-code)
7. [Test Your Setup](#test-your-setup)
8. [Troubleshooting](#troubleshooting)

---

## Prerequisites

**Required Tools:**
- Python 3.11+ (verify with `python --version` or `python3 --version`)
- `uv` package manager (install: `pip install uv`)
- Git (for repository cloning)

> **Note:** If `python` command is not found, use `python3` instead. The `uv` tool will automatically create a virtual environment with Python 3.11+ regardless of your system Python version.

**Required Services:**
- Qdrant Cloud account (or local Qdrant instance) - Sign up at https://cloud.qdrant.io/
- OpenAI API key (for OpenAI-based servers) OR use FastEmbed server (no API key required)

---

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

### Step-by-Step Setup

1. **Clone the repository**

```bash
# Replace 'yourusername' with the actual GitHub username or organization
git clone https://github.com/yourusername/graphiti-qdrant.git
cd graphiti-qdrant
```

2. **Install dependencies**

```bash
uv sync
```

3. **Configure environment variables**

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```bash
# Required for all servers
QDRANT_API_KEY=your_qdrant_api_key_here
QDRANT_API_URL=https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333

# Required for OpenAI-based servers (mcp_server.py, platform_docs_server.py)
OPENAI_API_KEY=your_openai_api_key_here

# Optional: Set globally for MCP server access
# Add to ~/.bashrc or ~/.zshrc:
export QDRANT_API_KEY="your_qdrant_api_key_here"
export QDRANT_API_URL="https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333"
export OPENAI_API_KEY="your_openai_api_key_here"
```

4. **Verify installation**

```bash
# Check Python version (use python3 if python command not found)
python --version  # Should be 3.11+ (or python3 --version)

# Check uv installation
uv --version

# Test environment loading
uv run python -c "from dotenv import load_dotenv; load_dotenv(); print('Environment OK')"
```

---

## Run the Documentation Pipeline

The documentation pipeline is orchestrated through the **docs-pipeline-orchestrator** skill, which coordinates three specialized agents to download, process, and sync documentation to Qdrant.

### Using the Orchestrator Skill

The pipeline runs through a simple skill invocation in Claude Code:

**In Claude Code, invoke the skill:**
```
/docs-pipeline-orchestrator
```

Or simply say:
```
"Run docs pipeline"
"Refresh documentation"
"Update docs"
```

### What the Pipeline Does

The orchestrator coordinates three agents in sequence:

**1. Agent 1: docs-change-detector**
- Downloads documentation from 8 configured sources
- Detects changes using HTTP headers and content hashing
- Output: `data/interim/delta/changed_sources.json`

**2. Agent 2: docs-incremental-processor**
- Splits documentation into individual pages
- Performs page-level delta detection
- Output: `data/interim/delta/delta_pages.json` (~7,423 pages)

**3. Agent 3: docs-qdrant-sync**
- Creates embeddings (OpenAI or FastEmbed)
- Uploads to Qdrant collection with batch operations
- Creates snapshots for rollback capability
- Output: `data/interim/delta/sync_report.json`

### Pipeline Modes

The orchestrator supports two modes:

**Full Refresh Mode (Default)**
- Re-processes all documentation from scratch
- Recommended for initial setup and regular refreshes
- Ensures complete, up-to-date documentation coverage
- Cost: ~$0.15 for 7,423 pages (OpenAI embeddings)

**Incremental Mode (Advanced)**
- Only processes changed documentation
- 95%+ cost savings on subsequent runs
- Requires prior successful run
- Best for frequent updates

> **Default Behavior:** The orchestrator runs in full refresh mode unless you explicitly force incremental mode.

### Expected Timeline

**First Run (Full Refresh):**
- Download: 2-5 minutes (network dependent)
- Processing: 3-5 minutes
- Upload to Qdrant: 5-10 minutes
- **Total: 10-20 minutes**

**Subsequent Runs:**
- Depends on mode and changes detected
- Full refresh: Same as first run
- Incremental (if changes): 2-5 minutes

### Configuration

**Choose Your Embedding Model:**

The pipeline supports two embedding options:

**Option 1: OpenAI Embeddings (Recommended)**
- Collection: `platform-docs`
- Model: text-embedding-3-small (1536 dimensions)
- Requires: `OPENAI_API_KEY` environment variable
- Best for: Semantic search quality

**Option 2: FastEmbed (Free Alternative)**
- Collection: `platform-docs-fastembed`
- Model: BAAI/bge-small-en-v1.5 (384 dimensions)
- Requires: No API key needed
- Best for: Cost-free operation, offline usage

> **Note:** Set your `OPENAI_API_KEY` in `.env` if using OpenAI embeddings. The orchestrator will auto-detect which model to use based on environment variables.


---

## Choose Your MCP Server

This repository provides **three MCP servers** with different capabilities:

### Server Comparison

| Server | Collection | Documents | Embedding | API Key Required | Status |
|--------|-----------|-----------|-----------|------------------|--------|
| **qdrant-docs** | `llms-full-silver` | 4,886 | OpenAI (1536d) | Yes | Cloud + Local |
| **platform-docs** | `platform-docs` | 7,423 | OpenAI (1536d) | Yes | Local Only |
| **platform-docs-free** | `platform-docs-fastembed` | 7,423 | FastEmbed (384d) | No | Local Only |

### Choosing a Server

**Use `platform-docs`** when:
- You need the latest documentation (7,423 pages)
- You want better conceptual/semantic abstraction
- You have an OpenAI API key
- Cost is not a primary concern

**Use `platform-docs-free`** when:
- You need the latest documentation (7,423 pages)
- You prefer literal/practical query matching
- You want to avoid OpenAI API costs
- You need to work offline or without API keys

**Use `qdrant-docs`** when:
- You need the cloud deployment for production
- You're maintaining compatibility with existing integrations
- You're using the older documentation snapshot (4,886 pages)

> **Recommendation:** Use **platform-docs-free** if you want zero API costs, or **platform-docs** for best semantic search quality.

See [MCP_SERVER_SELECTION.md](docs/MCP_SERVER_SELECTION.md) for detailed comparison.

---

## Configure Claude Code

Add your chosen MCP server to `~/.claude.json` (user scope, NOT project scope):

### Configuration: platform-docs (OpenAI)

```json
{
  "mcpServers": {
    "platform-docs": {
      "command": "uv",
      "args": [
        "run",
        "python",
        "/home/yourusername/graphiti-qdrant/platform_docs_server.py"
      ],
      "env": {
        "QDRANT_API_KEY": "your_qdrant_api_key",
        "QDRANT_API_URL": "https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333",
        "OPENAI_API_KEY": "your_openai_api_key"
      }
    }
  }
}
```

### Configuration: platform-docs-free (FastEmbed, no API key)

```json
{
  "mcpServers": {
    "platform-docs-free": {
      "command": "uv",
      "args": [
        "run",
        "python",
        "/home/yourusername/graphiti-qdrant/platform_docs_fastembed_server.py"
      ],
      "env": {
        "QDRANT_API_KEY": "your_qdrant_api_key",
        "QDRANT_API_URL": "https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333"
      }
    }
  }
}
```

### Configuration: qdrant-docs (Cloud)

```json
{
  "mcpServers": {
    "qdrant-docs": {
      "url": "https://qdrant-docs.fastmcp.app/mcp"
    }
  }
}
```

**Important Notes:**
- Replace `/home/yourusername/graphiti-qdrant/` with your actual repository path
- Environment variables must be accessible globally (add to `~/.bashrc` or `~/.zshrc`)
- Restart Claude Code after modifying `~/.claude.json`

---

## Test Your Setup

### Option 1: Test in Claude Code UI

1. Open Claude Code
2. Start a new conversation
3. Ask: "Search platform docs for 'MCP server setup'"
4. You should see results from your Qdrant collection

### Option 2: Test via Local HTTP Server

```bash
# Terminal 1: Start HTTP server
uv run python run_http_server.py

# Terminal 2: Run test script
uv run python tests/test_http_local.py
```

**Expected output:**
- All tests pass (7/7)
- Response time < 5.0s

### Option 3: Test via In-Memory Client

```bash
# Run in-memory tests (no HTTP server required)
uv run pytest tests/test_mcp_server.py -v
```

**Expected output:**
- All tests pass (11/11)
- Real Qdrant API calls execute successfully

### Verify Search Results

Try these example queries in Claude Code:

```
"How do I create an MCP server?"
"What is the Anthropic API rate limit?"
"LangChain agent examples"
"FastMCP tool definition syntax"
```

**Expected behavior:**
- Results returned in < 5 seconds
- Relevant documentation snippets
- Source URLs included in metadata

---

## Troubleshooting

### Environment Variables Not Found

**Problem:** MCP server fails with "QDRANT_API_KEY not set"

**Solution:**
1. Add variables to `~/.bashrc` or `~/.zshrc`:
   ```bash
   export QDRANT_API_KEY="your_key"
   export QDRANT_API_URL="https://xxxxx.aws.cloud.qdrant.io:6333"
   export OPENAI_API_KEY="your_key"  # If using OpenAI-based server
   ```
2. Reload shell: `source ~/.bashrc`
3. Restart Claude Code

### Collection Not Found

**Problem:** "Collection 'platform-docs' does not exist"

**Solution:**
Run the pipeline first to create the collection:
```bash
uv run python scripts/run_pipeline.py --mode full --collection platform-docs
```

### Import Errors

**Problem:** `ModuleNotFoundError: No module named 'fastmcp'`

**Solution:**
```bash
cd /path/to/graphiti-qdrant
uv sync
```

### Slow Response Times

**Problem:** Search queries take > 10 seconds

**Possible causes:**
- Network latency to Qdrant Cloud (check `QDRANT_API_URL`)
- Large result set (reduce `k` parameter)
- Cold start (first query after server restart)

**Solution:**
```bash
# Check Qdrant connection
uv run python -c "
from qdrant_client import QdrantClient
import os
client = QdrantClient(url=os.getenv('QDRANT_API_URL'), api_key=os.getenv('QDRANT_API_KEY'), prefer_grpc=True)
print('Collections:', client.get_collections())
"
```

### Pipeline Failures

**Problem:** Incremental pipeline fails with "No snapshot found for rollback"

**Solution:**
Run full pipeline first to establish baseline:
```bash
uv run python scripts/run_pipeline.py --mode full
```

**Problem:** Agent 3 fails to sync to Qdrant

**Solution:**
Check pre-sync snapshot and rollback:
```bash
# Find snapshot name in sync_report.json
cat data/interim/delta/sync_report.json | jq '.pre_snapshot'

# Rollback
uv run python scripts/sync_to_qdrant.py --rollback <snapshot_name>
```

### Claude Code Not Detecting Server

**Problem:** MCP server not visible in Claude Code

**Solutions:**
1. Verify `~/.claude.json` syntax (valid JSON)
2. Check file paths are absolute (not relative)
3. Restart Claude Code completely
4. Check Claude Code logs for errors

---

## Available Skills

**docs-change-detector**
- Monitor documentation sources for updates using HTTP headers and content hashing. Use when you need to check if documentation has changed, detect updates across multiple sources, or perform incremental documentation refresh. Trigger on 'check for doc updates', 'detect changed documentation', 'what docs changed', or 'run change detection'.
- Documentation: [`.claude/skills/docs-change-detector/SKILL.md`](.claude/skills/docs-change-detector/SKILL.md)

**docs-incremental-processor**
- Process only changed documentation pages using page-level delta detection and AI-driven deduplication. Use when you need to process documentation incrementally, generate page deltas, or deduplicate similar content. Trigger on 'process changed pages', 'generate page deltas', 'incremental doc processing', or 'deduplicate pages'.
- Documentation: [`.claude/skills/docs-incremental-processor/SKILL.md`](.claude/skills/docs-incremental-processor/SKILL.md)

**docs-pipeline-orchestrator**
- Coordinate the 3-agent incremental documentation pipeline with state tracking, error handling, and cost analytics. Use when you need to run the full pipeline, orchestrate incremental updates, or manage pipeline state. Trigger on 'run docs pipeline', 'incremental doc update', 'refresh documentation', or 'orchestrate pipeline'.
- Documentation: [`.claude/skills/docs-pipeline-orchestrator/SKILL.md`](.claude/skills/docs-pipeline-orchestrator/SKILL.md)

**docs-qdrant-sync**
- Sync documentation deltas to Qdrant using intelligent upsert/delete operations with snapshot-based rollback. Use when you need to sync pages to Qdrant incrementally, create snapshots, or perform safe database updates. Trigger on 'sync to qdrant', 'upsert pages', 'create snapshot', or 'incremental qdrant update'.
- Documentation: [`.claude/skills/docs-qdrant-sync/SKILL.md`](.claude/skills/docs-qdrant-sync/SKILL.md)

**docs-first-run-guide-generator**
- Generate consolidated first-run documentation from scattered sources. Use when you need to create FIRST_RUN_GUIDE.md, generate skill integration guides, or produce end-to-end walkthrough documentation. Trigger on 'generate first run guide', 'create documentation', 'consolidate docs', or 'generate walkthrough'.
- Documentation: [`.claude/skills/docs-first-run-guide-generator/SKILL.md`](.claude/skills/docs-first-run-guide-generator/SKILL.md)

For detailed skill documentation, see [SKILL_INTEGRATION_GUIDE.md](SKILL_INTEGRATION_GUIDE.md).

---

## Next Steps

- **Refresh Documentation:** Run incremental pipeline weekly: `uv run python scripts/run_pipeline.py`
- **Add Sources:** Edit `scripts/config.py` to add new documentation sources
- **Customize MCP Server:** Modify search logic in `platform_docs_server.py` or `platform_docs_fastembed_server.py`
- **Deploy to Cloud:** See [docs/DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for FastMCP Cloud deployment

---

## See Also

- **[CLAUDE.md](../CLAUDE.md)** - Comprehensive project documentation
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - System architecture and design
- **[SKILL_INTEGRATION_GUIDE.md](SKILL_INTEGRATION_GUIDE.md)** - How incremental pipeline skills work
- **[FAQ.md](FAQ.md)** - Frequently asked questions
- **[INCREMENTAL_PIPELINE_VALIDATION.md](INCREMENTAL_PIPELINE_VALIDATION.md)** - Pipeline validation guide

---

**Questions?** Open an issue on GitHub or see [FAQ.md](FAQ.md).
