# Next Steps - Platform Docs Research Insights

## Validation Summary (Jan 14, 2026)

All three MCP documentation servers validated successfully:

| Server | Documents | Embedding Model | Status |
|--------|-----------|-----------------|--------|
| `platform-docs` | 7,423 | OpenAI text-embedding-3-small (1536d) | Working |
| `platform-docs-free` | 7,423 | FastEmbed BAAI/bge-small-en-v1.5 (384d) | Working |
| `qdrant-docs` | 4,886 | OpenAI text-embedding-3-small (older data) | Working |

---

## Key Research Findings

### 1. Embedding Model Ranking Differences

When testing "RAG agent implementation" query across servers:

**OpenAI embeddings (platform-docs, qdrant-docs)**:
- Prioritize conceptual "Retrieval" documentation
- Actual tutorials rank lower (position 3-5)
- Better at semantic abstraction

**FastEmbed/BAAI (platform-docs-free)**:
- Prioritize practical tutorials ("Build a RAG agent")
- Better at matching literal query intent
- Free, no API key required

**Insight**: Different embedding models interpret queries differently. The free FastEmbed server actually returned more on-target results for implementation-focused queries.

---

### 2. PydanticAI Built-in Tools Discovery

PydanticAI has evolved their approach to RAG with built-in tools:

**FileSearchTool** - A built-in tool that:
- Enables vector search through uploaded files
- Executed by the model provider (not client-side)
- Similar architecture to Claude Code and Zep agents
- Returns pointers to content rather than full retrieval

**RAG Example** - Still maintained at `https://ai.pydantic.dev/examples/rag/`:
- Traditional RAG with pgvector
- Self-hosted vector database approach
- Good template for custom implementations

---

### 3. Provider-Side RAG Pattern (Zep, PydanticAI, Claude)

A common pattern emerging across frameworks:

| Framework | Approach |
|-----------|----------|
| **Zep** | Automatic memory wrapper - intercepts agent calls, handles memory transparently |
| **PydanticAI** | FileSearchTool - provider executes vector search server-side |
| **Claude Code** | Built-in retrieval tools, provider-managed context |

**Key Insight**: The industry is moving toward provider-managed RAG where:
1. Files are uploaded to provider infrastructure
2. Vector search happens server-side
3. Agents receive relevant chunks automatically
4. Reduces client-side complexity

**Trade-offs**:
- (+) Convenience - no vector DB management
- (+) Automatic optimization by providers
- (-) Less control over retrieval logic
- (-) Data must be uploaded to third-party

---

## Potential Next Steps

### Documentation Refresh
- [ ] Re-download documentation sources to get latest updates
- [ ] Check if PydanticAI has new content on FileSearchTool patterns
- [ ] Add any missing framework documentation

### Server Improvements
- [ ] Consider adding query expansion for better recall
- [ ] Test hybrid search (keyword + semantic) approaches
- [ ] Benchmark response times across all three servers

### Research Topics
- [ ] Deep dive into Zep's automatic memory wrapper architecture
- [ ] Compare provider-side vs client-side RAG performance
- [ ] Document the "return pointer" pattern vs "return content" pattern

---

## References

- Zep Memory Docs: Captured in `platform-docs` collection
- PydanticAI Built-in Tools: `https://ai.pydantic.dev/built-in-tools/`
- PydanticAI RAG Example: `https://ai.pydantic.dev/examples/rag/`
- NVIDIA NeMo Agent Toolkit + Zep: Integration for automatic memory

---

*Generated from MCP server validation session*
