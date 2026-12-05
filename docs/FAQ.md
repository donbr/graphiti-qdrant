# Frequently Asked Questions (FAQ)

Quick answers to common questions about graphiti-qdrant MCP servers and data pipelines.

---

## Table of Contents

- [MCP Servers](#mcp-servers)
- [Data Pipeline](#data-pipeline)
- [Testing](#testing)
- [Performance & Costs](#performance--costs)
- [Troubleshooting](#troubleshooting)

---

## MCP Servers

### Q: Which MCP server should I use?

**A**: It depends on your needs:

- **Most users**: `platform_docs_fastembed_server.py` (latest docs, free, no API key)
- **Best semantic search**: `platform_docs_server.py` (latest docs, OpenAI embeddings)
- **Cloud deployment**: `mcp_server.py` (deployed to FastMCP Cloud)

**See [MCP_SERVER_SELECTION.md](MCP_SERVER_SELECTION.md) for detailed comparison.**

---

### Q: Why do I get "Collection not found" errors?

**A**: You need to run the data pipeline first to create the Qdrant collection:

```bash
# For platform-docs collection (OpenAI embeddings)
uv run python scripts/refresh_pipeline.py --collection platform-docs --embedding-model openai

# For platform-docs-fastembed collection (free)
uv run python scripts/refresh_pipeline.py --collection platform-docs-fastembed --embedding-model fastembed

# For llms-full-silver collection (original)
uv run python scripts/refresh_pipeline.py --collection llms-full-silver --embedding-model openai
```

---

### Q: How do I deploy to FastMCP Cloud?

**A**: Deploy using the FastMCP CLI:

```bash
# Install FastMCP CLI
pip install fastmcp

# Deploy your server
fastmcp deploy mcp_server.py

# Test cloud deployment
uv run python tests/test_cloud_deployment.py
```

**See [docs/fastmcp-promotion/DEPLOYMENT_GUIDE.md](fastmcp-promotion/DEPLOYMENT_GUIDE.md) for detailed instructions.**

---

### Q: Can I run multiple MCP servers at the same time?

**A**: Yes! Configure all three in `~/.claude.json`:

```json
{
  "mcpServers": {
    "qdrant-docs": {
      "url": "https://qdrant-docs.fastmcp.app/mcp"
    },
    "platform-docs": {
      "command": "uv",
      "args": ["run", "python", "/path/to/platform_docs_server.py"],
      "env": { ... }
    },
    "platform-docs-free": {
      "command": "uv",
      "args": ["run", "python", "/path/to/platform_docs_fastembed_server.py"],
      "env": { ... }
    }
  }
}
```

**Use in Claude Code**:
```
> Search platform-docs for "building agents"
> Search platform-docs-free for "building agents"
> Compare results
```

---

### Q: How do I update the MCP server configuration?

**A**: Edit `~/.claude.json` and restart Claude Code:

```bash
# Edit configuration
nano ~/.claude.json

# Restart Claude Code (or just reload the session)
```

**Important**: Environment variables must be accessible globally (set in `~/.bashrc` or `~/.zshrc`), not just in project `.env` file.

---

### Q: What's the difference between OpenAI and FastEmbed embeddings?

**A**:

| Feature | OpenAI (text-embedding-3-small) | FastEmbed (BAAI/bge-small-en-v1.5) |
|---------|----------------------------------|-----------------------------------|
| **Dimensions** | 1536 | 384 |
| **Cost** | ~$0.0001/query | $0 (free) |
| **API Key** | Required | None |
| **Best For** | Conceptual queries | Literal/practical queries |
| **Quality** | Excellent semantic understanding | Good, different ranking |

**See [NEXT_STEPS.md](../NEXT_STEPS.md) for detailed embedding model comparison.**

---

## Data Pipeline

### Q: Incremental vs Refresh pipeline - which should I use?

**A**:

**Use Refresh Pipeline** (recommended for 90% of users):
- ✅ Simple, predictable, fast (60-90s)
- ✅ 73% less code to maintain
- ✅ Fixed cost ($0.15 per run)
- ✅ Best for weekly/monthly updates

**Use Incremental Pipeline** (advanced):
- ✅ 95%+ cost savings when few changes occur
- ✅ Complete audit trail
- ✅ Snapshot-based rollback
- ✅ Best for daily updates with low change rate

**See [PIPELINE_COMPARISON.md](PIPELINE_COMPARISON.md) for detailed comparison.**

---

### Q: Why is my pipeline run so expensive?

**A**: Check these factors:

1. **Embedding model**:
   - OpenAI: ~$0.00002 per page
   - FastEmbed: $0 (free)

2. **Number of pages**:
   - platform-docs: 7,423 pages = $0.148 (OpenAI)
   - llms-full-silver: 4,886 pages = $0.098 (OpenAI)

3. **Pipeline type**:
   - Refresh: Always processes all pages
   - Incremental: Only processes changed pages (95% savings)

**Cost reduction tips**:
```bash
# Use FastEmbed (free)
uv run python scripts/refresh_pipeline.py --embedding-model fastembed

# Use incremental pipeline for frequent updates
uv run python scripts/run_pipeline.py
```

---

### Q: Can I add custom documentation sources?

**A**: Yes! Edit `scripts/config.py`:

```python
SOURCES = {
    "MySource": "https://example.com",
    # ... existing sources
}

SOURCE_PATTERNS = {
    "MySource": "url",  # or "header_only" or "multi_level"
    # ... existing patterns
}
```

Then run the pipeline:
```bash
uv run python scripts/refresh_pipeline.py
```

**Note**: The source must provide `llms.txt` and `llms-full.txt` files (or you'll need to adapt the download logic).

---

### Q: How do I refresh the documentation to get the latest version?

**A**: Re-run the pipeline:

```bash
# Full refresh (recommended)
uv run python scripts/refresh_pipeline.py

# Incremental update (checks for changes first)
uv run python scripts/run_pipeline.py
```

**Frequency recommendations**:
- **Weekly**: Good balance of freshness and cost
- **Daily**: Use incremental pipeline to minimize costs
- **Monthly**: Acceptable for most use cases

---

### Q: What if my pipeline fails halfway through?

**A**:

**Refresh Pipeline**:
- Simply re-run it. It's idempotent.
- Partial uploads to Qdrant are safe (upsert operation)

**Incremental Pipeline**:
- Check `data/interim/delta/sync_report.json` for pre-snapshot name
- Rollback to snapshot if needed:
  ```bash
  uv run python scripts/sync_to_qdrant.py --rollback <snapshot_name>
  ```

---

### Q: How do I force re-processing of a specific source?

**A**: Delete the source's hash files:

```bash
# For a specific source (e.g., LangChain)
rm data/raw/LangChain/.etag
rm data/raw/LangChain/.content-hash.sha256

# Run pipeline (source will be detected as changed)
uv run python scripts/run_pipeline.py
```

---

## Testing

### Q: How do I run all tests?

**A**:

```bash
# All tests
uv run pytest tests/ -v

# Specific test file
uv run pytest tests/test_mcp_server.py -v

# Single test
uv run pytest tests/test_mcp_server.py::test_search_docs_basic -v

# With coverage
uv run pytest tests/ --cov=scripts --cov-report=html
```

---

### Q: Why do HTTP tests fail?

**A**: HTTP tests require the HTTP server to be running:

```bash
# Terminal 1: Start HTTP server
uv run python run_http_server.py

# Terminal 2: Run HTTP tests
uv run python tests/test_http_local.py
```

**Note**: HTTP tests depend on the server being available at `http://localhost:8000`.

---

### Q: Some tests fail - is this normal?

**A**: It depends:

**Normal failures**:
- **HTTP tests** without `run_http_server.py` running
- **Cloud tests** without FastMCP deployment
- **Tests requiring API keys** if `.env` is not configured

**Unexpected failures**:
- **In-memory tests** should always pass (if `.env` is configured)
- **Unit tests** should always pass

**Fix**: Check `.env` configuration and ensure all required services are running.

---

## Performance & Costs

### Q: How fast are MCP server searches?

**A**:

| Server | Local (stdio) | HTTP (local) | Cloud |
|--------|--------------|-------------|-------|
| `mcp_server.py` | ~200-500ms | ~2.4s avg | ~3-5s |
| `platform_docs_server.py` | ~200-500ms | ~2.4s avg | N/A |
| `platform_docs_fastembed_server.py` | ~150-400ms | ~2.0s avg | N/A |

**Factors affecting performance**:
- **Embedding generation**: ~100-200ms (OpenAI), ~50-100ms (FastEmbed)
- **Qdrant search**: ~50-150ms
- **Network latency**: 0ms (local), 100-500ms (cloud)

---

### Q: How can I reduce search costs?

**A**:

1. **Use FastEmbed**: Zero cost, no API key required
   ```bash
   # Switch to FastEmbed server
   uv run python platform_docs_fastembed_server.py
   ```

2. **Clamp k parameter**: Already limited to max 20 results
   - Prevents expensive queries with k=100+

3. **Use source filters**: Reduces search space
   ```python
   search_docs("query", source="Anthropic", k=5)
   ```

4. **Cache common queries**: (Not yet implemented, future feature)

---

### Q: What are the typical costs for running this project?

**A**:

**Monthly costs** (assuming 1,000 searches/month, weekly pipeline updates):

| Component | OpenAI-based | FastEmbed-based |
|-----------|-------------|-----------------|
| **Search queries** | ~$0.10 | $0 |
| **Pipeline runs** | ~$0.60 | $0 |
| **Total** | **~$0.70** | **$0** |

**Annual costs**:
- **OpenAI-based**: ~$8.40
- **FastEmbed-based**: $0

**Verdict**: Costs are negligible for most users. Choose based on functionality, not cost.

---

## Troubleshooting

### Q: MCP server not appearing in Claude Code

**A**:

1. **Check configuration**:
   ```bash
   cat ~/.claude.json
   ```

2. **Verify environment variables** are accessible globally:
   ```bash
   # Add to ~/.bashrc or ~/.zshrc
   export QDRANT_API_URL="your_url"
   export QDRANT_API_KEY="your_key"
   export OPENAI_API_KEY="your_key"

   # Reload shell
   source ~/.bashrc  # or source ~/.zshrc
   ```

3. **Restart Claude Code**

4. **Test server locally**:
   ```bash
   uv run python mcp_server.py
   ```

---

### Q: Search returns no results

**A**:

1. **Verify collection exists**:
   ```bash
   # Check Qdrant dashboard or run pipeline
   uv run python scripts/refresh_pipeline.py
   ```

2. **Check query**:
   - Try broader query terms
   - Remove source filter to search all docs
   - Verify source name is correct (e.g., "Anthropic", not "anthropic")

3. **Test locally**:
   ```bash
   uv run python tests/test_mcp_server.py -v -k test_search_docs_basic
   ```

---

### Q: Environment variables not loading

**A**:

1. **Verify `.env` file exists**:
   ```bash
   ls -la .env
   ```

2. **Check `.env` format**:
   ```bash
   QDRANT_API_URL=https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333
   QDRANT_API_KEY=your_key
   OPENAI_API_KEY=sk-proj-...
   ```

   **Important**: No quotes, no spaces around `=`

3. **For MCP servers** (user scope), set environment variables globally:
   ```bash
   # Add to ~/.bashrc or ~/.zshrc
   export QDRANT_API_URL="your_url"
   export QDRANT_API_KEY="your_key"
   export OPENAI_API_KEY="your_key"
   ```

---

### Q: Qdrant connection timeouts

**A**:

1. **Check Qdrant instance status** (Qdrant Cloud dashboard)

2. **Verify API URL format**:
   ```
   https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333
   ```

   **Common mistakes**:
   - Missing `https://`
   - Missing port `:6333`
   - Extra trailing `/`

3. **Check API key permissions** (needs read/write access)

4. **Test connection**:
   ```python
   from qdrant_client import QdrantClient

   client = QdrantClient(
       url="your_url",
       api_key="your_key",
       prefer_grpc=True
   )

   print(client.get_collections())
   ```

---

### Q: Pipeline fails with "Out of Memory" error

**A**:

1. **Reduce batch size** in `scripts/skills/sync_docs.py`:
   ```python
   BATCH_SIZE = 50  # Reduce from default 100
   ```

2. **Process sources incrementally**:
   ```bash
   # Process one source at a time (manual workaround)
   # Edit scripts/config.py to comment out all but one source
   ```

3. **Use incremental pipeline** (processes fewer pages):
   ```bash
   uv run python scripts/run_pipeline.py
   ```

---

### Q: Tests fail with "Permission denied" errors

**A**:

1. **Check file permissions**:
   ```bash
   ls -la data/
   chmod -R u+w data/
   ```

2. **Verify you own the files**:
   ```bash
   chown -R $USER:$USER data/
   ```

3. **Check disk space**:
   ```bash
   df -h
   ```

---

### Q: How do I get help if my issue isn't listed here?

**A**:

1. **Check existing documentation**:
   - [ARCHITECTURE.md](ARCHITECTURE.md) - System overview
   - [MCP-SETUP.md](../MCP-SETUP.md) - MCP configuration
   - [CONTRIBUTING.md](../CONTRIBUTING.md) - Development guide

2. **Search existing issues**:
   - https://github.com/donbr/graphiti-qdrant/issues

3. **Create a new issue**:
   - Provide clear description
   - Include steps to reproduce
   - Share error messages and logs
   - Mention your environment (OS, Python version, uv version)

4. **For urgent issues**, include:
   - What you were trying to do
   - What you expected to happen
   - What actually happened
   - Relevant configuration (with secrets redacted)

---

## Additional Resources

- **[README.md](../README.md)** - Project overview and quick start
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - System architecture
- **[MCP_SERVER_SELECTION.md](MCP_SERVER_SELECTION.md)** - Choose the right server
- **[PIPELINE_COMPARISON.md](PIPELINE_COMPARISON.md)** - Choose the right pipeline
- **[CONTRIBUTING.md](../CONTRIBUTING.md)** - How to contribute
- **[CHANGELOG.md](../CHANGELOG.md)** - Version history

---

**Still have questions?** Open an issue: https://github.com/donbr/graphiti-qdrant/issues
