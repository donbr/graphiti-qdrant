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

{{PREREQUISITES}}

**Required Tools:**
- Python 3.11+ (verify with `python --version`)
- `uv` package manager (install: `pip install uv`)
- Git (for repository cloning)

**Required Services:**
- Qdrant Cloud account (or local Qdrant instance)
- OpenAI API key (for OpenAI-based servers) OR use FastEmbed server (no key required)

---

## Environment Setup

{{ENVIRONMENT_SETUP}}

### Step-by-Step Setup

1. **Clone the repository**

```bash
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
# Check Python version
python --version  # Should be 3.11+

# Check uv installation
uv --version

# Test environment loading
uv run python -c "import dotenv; dotenv.load_dotenv(); print('Environment OK')"
```

---

## Choose Your Pipeline

This project offers **two pipeline approaches**:

### Option A: Incremental Pipeline (Recommended)

**Benefits:**
- 95%+ cost savings on subsequent runs
- Only processes changed documentation
- State tracking and rollback support
- Production-ready with error handling

**When to use:**
- You plan to refresh documentation regularly
- You want minimal API costs
- You need audit trails and rollback capability

**Documentation:** See [INCREMENTAL_PIPELINE_VALIDATION.md](INCREMENTAL_PIPELINE_VALIDATION.md)

### Option B: Legacy Pipeline (Simple)

**Benefits:**
- Simpler scripts (4 separate stages)
- Full control over each stage
- Good for one-time setup or learning

**When to use:**
- First-time setup (no existing collection)
- Learning the pipeline flow
- Debugging or manual intervention needed

**Documentation:** See [CLAUDE.md](../CLAUDE.md) under "Data Pipeline Scripts (Legacy)"

> **Recommendation:** Start with **Option B (Legacy)** for your first run to create the initial collection. Then use **Option A (Incremental)** for future updates.

---

## Run the Pipeline

### First Run: Use Legacy Pipeline

For your first run, create the initial Qdrant collection using the legacy pipeline:

#### Step 1: Download Documentation

```bash
uv run python scripts/download_llms_raw.py
```

**Expected output:**
- `data/raw/{Source}/llms.txt` and `llms-full.txt` for 8 sources
- `data/raw/manifest.json` with download summary

#### Step 2: Split into Pages

```bash
uv run python scripts/split_llms_pages.py
```

**Expected output:**
- `data/interim/pages/{Source}/*.json` (individual page files)
- ~7,423 pages total across all sources

#### Step 3: Upload to Qdrant

**For OpenAI embeddings (platform-docs collection):**

```bash
uv run python scripts/upload_to_qdrant.py \
  --collection platform-docs \
  --embedding-model openai \
  --embedding-dim 1536
```

**For FastEmbed embeddings (platform-docs-fastembed collection):**

```bash
uv run python scripts/upload_to_qdrant.py \
  --collection platform-docs-fastembed \
  --embedding-model fastembed \
  --embedding-dim 384
```

**Expected output:**
- Collection created in Qdrant
- 7,423 vectors uploaded
- Upload summary with timing

**Cost estimate (OpenAI):** ~$0.15 for 7,423 pages

---

### Subsequent Runs: Use Incremental Pipeline

After your first run, use the incremental pipeline for updates:

```bash
# Incremental mode (default) - only process changes
uv run python scripts/run_pipeline.py

# Dry-run to check environment
uv run python scripts/run_pipeline.py --dry-run

# Full mode (re-process everything)
uv run python scripts/run_pipeline.py --mode full

# Specific collection
uv run python scripts/run_pipeline.py --collection platform-docs-fastembed --embedding-model fastembed
```

**Expected output:**
- `data/interim/delta/changed_sources.json` (Agent 1 output)
- `data/interim/delta/delta_pages.json` (Agent 2 output)
- `data/interim/delta/sync_report.json` (Agent 3 output)
- `data/pipeline_state/last_successful_run.json` (state + cost analysis)

**Cost savings:** If no documentation changed, cost is $0.00 (vs $0.15 full run)

{{REVIEW_SUMMARY}}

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

See [MCP_SERVER_SELECTION.md](MCP_SERVER_SELECTION.md) for detailed comparison.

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

{{AVAILABLE_SKILLS}}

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
