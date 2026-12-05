# Choosing the Right MCP Server

This repository provides **three MCP servers** for semantic documentation search, each optimized for different use cases. This guide helps you choose the right server for your needs.

---

## Quick Decision Tree

```
Need latest documentation (7,423 pages)?
├─ Yes → Have OpenAI API key?
│         ├─ Yes → Use platform_docs_server.py (best semantic search)
│         │        - Best for: Conceptual queries, semantic understanding
│         │        - Collection: platform-docs (OpenAI embeddings, 1536d)
│         │
│         └─ No → Use platform_docs_fastembed_server.py (free, local embeddings)
│                  - Best for: Literal/practical queries, no API costs
│                  - Collection: platform-docs-fastembed (FastEmbed, 384d)
│
└─ No → Use mcp_server.py (4,886 docs, older snapshot)
         - Best for: Cloud deployment, legacy compatibility
         - Collection: llms-full-silver (deployed to FastMCP Cloud)
```

---

## Detailed Comparison

| Feature | mcp_server.py | platform_docs_server.py | platform_docs_fastembed_server.py |
|---------|---------------|-------------------------|-----------------------------------|
| **Collection** | `llms-full-silver` | `platform-docs` | `platform-docs-fastembed` |
| **Documents** | 4,886 | 7,423 | 7,423 |
| **Embedding Model** | OpenAI text-embedding-3-small | OpenAI text-embedding-3-small | FastEmbed BAAI/bge-small-en-v1.5 |
| **Dimensions** | 1536 | 1536 | 384 |
| **API Key Required** | Yes (OpenAI) | Yes (OpenAI) | **No** |
| **Search Cost** | ~$0.0001/query | ~$0.0001/query | **$0 (free)** |
| **Cloud Deployment** | ✅ https://qdrant-docs.fastmcp.app/mcp | ❌ Local only | ❌ Local only |
| **Best For** | Production, cloud, legacy | Latest docs, conceptual queries | Cost-effective, offline, literal queries |
| **Semantic Understanding** | Good | **Best** (same model, more docs) | Good (different ranking) |
| **Literal Matching** | Good | Good | **Best** (optimized for practical tutorials) |
| **Offline Use** | ❌ Requires OpenAI API | ❌ Requires OpenAI API | ✅ **Fully offline** |

---

## When to Use Each Server

### Use `platform_docs_server.py` When:

✅ **You need the latest documentation**
- 7,423 pages vs 4,886 in original server
- Includes latest Temporal, Zep, and other frameworks

✅ **You prefer conceptual/semantic queries**
- Better at understanding abstract concepts
- Optimized for "how do I..." and "what is..." questions
- Example: *"How do I implement authentication in MCP?"* → Excellent semantic understanding

✅ **You have an OpenAI API key**
- Uses OpenAI text-embedding-3-small (1536d)
- Cost: ~$0.0001 per query (negligible)

✅ **Cost is not a primary concern**
- Small per-query cost is acceptable
- Better performance justifies API expense

**Example Queries**:
- "What are the best practices for building RAG agents?"
- "How does Anthropic recommend structuring prompts?"
- "Explain the difference between workflows and activities in Temporal"

---

### Use `platform_docs_fastembed_server.py` When:

✅ **You want to avoid OpenAI API costs**
- Completely free to run (no API keys required)
- No per-query charges
- FastEmbed runs locally

✅ **You need offline capability**
- Works without internet connection (after initial setup)
- No external API dependencies
- Perfect for air-gapped environments

✅ **You prefer literal/practical queries**
- Better at matching specific implementation details
- Optimized for code examples and tutorials
- Example: *"Show me code for connecting to Qdrant"* → Excellent literal matching

✅ **You're prototyping or experimenting**
- No cost barrier to experimentation
- Fast iteration without worrying about API usage
- Great for learning and exploration

**Example Queries**:
- "FastMCP server environment variable configuration"
- "LangChain document loader API reference"
- "Prefect flow decorator parameters"
- "Example code for Temporal workflow activities"

---

### Use `mcp_server.py` When:

✅ **You need cloud deployment**
- Already deployed to FastMCP Cloud: https://qdrant-docs.fastmcp.app/mcp
- No local setup required
- Production-ready endpoint

✅ **You're maintaining legacy integrations**
- Existing systems depend on `llms-full-silver` collection
- Compatibility with older documentation references
- Gradual migration path

✅ **The 4,886 document set is sufficient**
- Covers core frameworks: Anthropic, LangChain, Prefect, FastMCP, McpProtocol, PydanticAI, Zep
- Doesn't include Temporal (added in newer servers)
- Stable, well-tested snapshot

**Example Use Cases**:
- Production deployments requiring high availability
- Teams using FastMCP Cloud infrastructure
- Projects with established `qdrant-docs` integration

---

## Performance Comparison

### Search Latency

| Server | Local (stdio) | HTTP (local) | Cloud |
|--------|--------------|-------------|-------|
| `mcp_server.py` | ~200-500ms | ~2.4s avg | ~3-5s |
| `platform_docs_server.py` | ~200-500ms | ~2.4s avg | N/A |
| `platform_docs_fastembed_server.py` | **~150-400ms** | **~2.0s avg** | N/A |

**Note**: FastEmbed server is slightly faster due to smaller embedding dimensions (384d vs 1536d).

### Search Quality

**Conceptual Queries** (e.g., "How do authentication patterns work?"):
1. 🥇 `platform_docs_server.py` - Best semantic understanding
2. 🥈 `mcp_server.py` - Good semantic understanding
3. 🥉 `platform_docs_fastembed_server.py` - Good, different ranking

**Literal Queries** (e.g., "Show me the API for `create_flow`"):
1. 🥇 `platform_docs_fastembed_server.py` - Best literal matching
2. 🥈 `platform_docs_server.py` - Good literal matching
3. 🥉 `mcp_server.py` - Good literal matching (limited docs)

**See [NEXT_STEPS.md](../NEXT_STEPS.md) for detailed embedding model comparison analysis.**

---

## Cost Analysis

### Per-Query Cost

| Server | Embedding Cost | Total Cost/Query |
|--------|----------------|------------------|
| `mcp_server.py` | $0.0001 (OpenAI) | **$0.0001** |
| `platform_docs_server.py` | $0.0001 (OpenAI) | **$0.0001** |
| `platform_docs_fastembed_server.py` | $0 (local) | **$0** |

### Monthly Cost Projection

Assuming 1,000 queries/month:

| Server | Monthly Cost | Annual Cost |
|--------|-------------|-------------|
| OpenAI-based servers | ~$0.10 | ~$1.20 |
| FastEmbed server | **$0** | **$0** |

**Verdict**: For most use cases, OpenAI costs are **negligible**. Choose based on functionality, not cost.

### Data Pipeline Cost

| Server | Pipeline Cost | Frequency | Annual Cost |
|--------|--------------|-----------|-------------|
| `platform_docs_server.py` | $0.15 | Weekly | ~$7.80 |
| `platform_docs_fastembed_server.py` | **$0** | Weekly | **$0** |
| `mcp_server.py` | $0.15 | Monthly | ~$1.80 |

**Note**: Incremental pipeline can reduce costs by 95%+ when few changes occur.

---

## Migration Between Servers

### From `mcp_server.py` to `platform_docs_server.py`

**Steps**:
1. Run the data pipeline for new collection:
   ```bash
   uv run python scripts/refresh_pipeline.py --collection platform-docs --embedding-model openai
   ```

2. Update `~/.claude.json` to point to new server:
   ```json
   {
     "mcpServers": {
       "platform-docs": {
         "command": "uv",
         "args": [
           "run",
           "--directory",
           "/path/to/graphiti-qdrant",
           "python",
           "/path/to/graphiti-qdrant/platform_docs_server.py"
         ],
         "env": {
           "QDRANT_API_URL": "your_url",
           "QDRANT_API_KEY": "your_key",
           "OPENAI_API_KEY": "your_key"
         }
       }
     }
   }
   ```

3. Restart Claude Code to load new configuration

**Benefits**:
- 2,537 more documentation pages (52% increase)
- Latest framework updates
- Better semantic search (more training data)

---

### From `platform_docs_server.py` to `platform_docs_fastembed_server.py`

**Steps**:
1. Run the pipeline with FastEmbed:
   ```bash
   uv run python scripts/refresh_pipeline.py --collection platform-docs-fastembed --embedding-model fastembed
   ```

2. Update `~/.claude.json` to point to FastEmbed server:
   ```json
   {
     "mcpServers": {
       "platform-docs-free": {
         "command": "uv",
         "args": [
           "run",
           "--directory",
           "/path/to/graphiti-qdrant",
           "python",
           "/path/to/graphiti-qdrant/platform_docs_fastembed_server.py"
         ],
         "env": {
           "QDRANT_API_URL": "your_url",
           "QDRANT_API_KEY": "your_key"
         }
       }
     }
   }
   ```

3. **Remove** `OPENAI_API_KEY` from environment (not needed!)

**Benefits**:
- Zero API costs (completely free)
- Offline capability
- Better literal query matching
- Slightly faster (smaller embeddings)

**Trade-offs**:
- Different semantic ranking (not worse, just different)
- Collection size: ~40% smaller on disk (384d vs 1536d vectors)

---

## Server Selection Matrix

| Your Situation | Recommended Server | Reasoning |
|----------------|-------------------|-----------|
| **First-time setup** | `platform_docs_fastembed_server.py` | Latest docs, free, no API key required |
| **Cloud deployment needed** | `mcp_server.py` | Already deployed to FastMCP Cloud |
| **Maximum semantic accuracy** | `platform_docs_server.py` | OpenAI embeddings with largest doc set |
| **Cost-sensitive** | `platform_docs_fastembed_server.py` | Zero API costs |
| **Offline/air-gapped** | `platform_docs_fastembed_server.py` | No external API dependencies |
| **Literal code examples** | `platform_docs_fastembed_server.py` | Best at matching specific implementations |
| **Conceptual understanding** | `platform_docs_server.py` | Best semantic abstraction |
| **Legacy compatibility** | `mcp_server.py` | Maintain existing integrations |

---

## Running Multiple Servers

You can configure **all three servers** simultaneously in `~/.claude.json`:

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

**Benefits**:
- Compare results across different embedding models
- Fall back to cloud deployment if local fails
- Use free server for experimentation, paid for production

**Use in Claude Code**:
```
> Search platform-docs for "building agents"
> Search platform-docs-free for same query
> Compare results
```

---

## Frequently Asked Questions

### Q: Can I switch servers without losing data?
**A**: Yes! Each server uses a separate Qdrant collection. You can run the pipeline for multiple collections and switch between them freely.

### Q: Which server is "best"?
**A**: There's no single "best" - it depends on your use case:
- **Best for most users**: `platform_docs_fastembed_server.py` (latest + free)
- **Best for semantic understanding**: `platform_docs_server.py`
- **Best for cloud deployment**: `mcp_server.py`

### Q: Can I use FastEmbed for the older collection?
**A**: Yes, but you'd need to re-run the pipeline with `--collection llms-full-silver --embedding-model fastembed` to create a new collection with FastEmbed embeddings.

### Q: How do I test all three servers locally?
**A**: Use the HTTP test scripts:
```bash
# Test each server
uv run python run_http_server.py  # Update to point to desired server
uv run python tests/test_http_local.py
```

### Q: What if I want even newer documentation?
**A**: Re-run the data pipeline to fetch the latest:
```bash
uv run python scripts/refresh_pipeline.py --collection platform-docs --embedding-model openai
```

---

## Next Steps

1. **Review server features** in this guide
2. **Choose a server** based on your needs
3. **Run the data pipeline** to create your collection (if not using cloud)
4. **Configure `~/.claude.json`** with your selected server
5. **Test your setup** using example queries

**See also**:
- [ARCHITECTURE.md](ARCHITECTURE.md) - System architecture overview
- [MCP-SETUP.md](../MCP-SETUP.md) - Comprehensive MCP server reference
- [PIPELINE_COMPARISON.md](PIPELINE_COMPARISON.md) - Data pipeline comparison

---

## Support

Having trouble choosing a server? Check:
- [FAQ.md](FAQ.md) - Common questions and troubleshooting
- [NEXT_STEPS.md](../NEXT_STEPS.md) - Embedding model comparison research

---

**Recommendation for new users**: Start with `platform_docs_fastembed_server.py` (latest docs, free, no API key). Switch to `platform_docs_server.py` if you need better conceptual understanding and have an OpenAI API key.
